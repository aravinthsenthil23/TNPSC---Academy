"""HTTP contract for the single document-to-test workspace."""

import asyncio
import hashlib
import logging
import math
from datetime import timedelta
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

import pymupdf
from PIL import Image
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db
from app.paper_tests.extraction import recover_tamil_question
from app.paper_tests.figures import figure_reference, render_question_figure
from app.paper_tests.models import Document, MockTest, Question, TestResponse, now
from app.paper_tests.research import VERIFIED_STATUSES
from app.paper_tests.schemas import QuestionEdit, RenameHistoryItem, SaveResponse, StartTest, strip_question_prefix
from app.paper_tests.text_quality import DAMAGED_CONFIDENCE, TAMIL, clean_extracted_options, clean_extracted_text, missing_option_labels

router = APIRouter()
logger = logging.getLogger(__name__)
DB = Annotated[AsyncSession, Depends(get_db)]
MAX_BYTES = 50 * 1024 * 1024
MAX_PAGES = 150


def storage_root() -> Path:
    settings = get_settings()
    if settings.MOCK_TEST_STORAGE_DIR:
        return Path(settings.MOCK_TEST_STORAGE_DIR).resolve()
    return (Path(settings.TNPSC_PDF_STAGING_DIR) / "mock-test-papers").resolve()


def inspect_upload(path: Path, mime: str) -> int:
    if mime == "application/pdf":
        with pymupdf.open(path) as pdf:
            if pdf.is_encrypted or not pdf.is_pdf:
                raise ValueError("The PDF must be readable and unencrypted.")
            return pdf.page_count
    with Image.open(path) as image:
        if image.width * image.height > 40_000_000:
            raise ValueError("Images must be at most 40 megapixels.")
        image.verify()
    return 1


def question_view(question: Question) -> dict:
    cleaned, damaged_text = clean_extracted_text(question.question_text)
    options, damaged_options = clean_extracted_options(question.options_json)
    missing_labels = missing_option_labels(option["label"] for option in options)
    damaged = damaged_text or damaged_options
    confidence = question.extraction_confidence
    if damaged:
        confidence = min(DAMAGED_CONFIDENCE, confidence if confidence is not None else DAMAGED_CONFIDENCE)
    return {
        "id": question.id, "question_number": question.question_number,
        "question_text": strip_question_prefix(cleaned, question.question_number) or "Question text is unreadable. See the original page.",
        "section_title": question.section_title,
        "options": options, "page_number": question.page_number,
        "extraction_confidence": confidence, "needs_review": question.needs_review or damaged or bool(missing_labels),
        "missing_option_labels": missing_labels,
        "references_figure": figure_reference(cleaned) or figure_reference(question.section_title),
    }


@router.get("/documents/{document_id}/pages/{page_number}")
async def original_page(document_id: UUID, page_number: int, db: DB):
    document = await get_row(db, Document, document_id)
    if not 1 <= page_number <= document.page_count:
        raise HTTPException(404, "Page not found.")
    path = storage_root() / document.storage_path
    if not path.is_file():
        raise HTTPException(404, "The original paper is unavailable.")

    def render() -> bytes:
        with pymupdf.open(path) as paper:
            page = paper[page_number - 1]
            scale = min(2.5, 2200 / max(page.rect.width, page.rect.height))
            return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes("png")

    return Response(await asyncio.to_thread(render), media_type="image/png")


@router.get("/documents/{document_id}/questions/{question_id}/figure")
async def original_question_figure(document_id: UUID, question_id: UUID, db: DB):
    document = await get_row(db, Document, document_id)
    question = await get_row(db, Question, question_id)
    page_number = question.page_number
    if question.document_id != document_id or not page_number or not 1 <= page_number <= document.page_count:
        raise HTTPException(404, "No original page is recorded for this question.")
    path = storage_root() / document.storage_path
    if not path.is_file():
        raise HTTPException(404, "The original paper is unavailable.")
    referenced = figure_reference(question.question_text) or figure_reference(question.section_title)
    try:
        image = await asyncio.to_thread(render_question_figure, path, page_number, question.question_number, referenced)
    except (OSError, RuntimeError, ValueError):
        image = None
    if image is None:
        raise HTTPException(404, "No figure could be isolated on this page.")
    return Response(image, media_type="image/png", headers={"Cache-Control": "private, max-age=600"})


def document_view(document: Document) -> dict:
    return {
        "document_id": document.id, "filename": document.filename, "page_count": document.page_count,
        "extraction_status": document.extraction_status, "processed_pages": document.processed_pages,
        "total_pages": document.total_pages, "extracted_count": document.extracted_count,
        "missing_numbers": document.missing_numbers_json, "warnings": document.warnings_json,
        "error_message": document.error_message,
    }


def test_view(test: MockTest) -> dict:
    remaining = test.paused_seconds
    if test.deadline_at is not None:
        remaining = max(0, math.ceil((test.deadline_at - now()).total_seconds()))
    return {
        "mock_test_id": test.id, "document_id": test.document_id, "title": test.title,
        "status": test.status, "total_questions": test.total_questions, "duration_seconds": test.duration_seconds,
        "remaining_seconds": remaining, "paused": test.paused_seconds is not None,
        "started_at": test.started_at, "submitted_at": test.submitted_at, "evaluated_count": test.evaluated_count,
        "verification_retry_at": test.verification_retry_at.isoformat() + "Z" if test.verification_retry_at else None,
        "verification_retry_count": test.verification_retry_count,
    }


async def get_row(db: AsyncSession, model, id: UUID, *, lock: bool = False):
    query = select(model).where(model.id == id)
    row = await db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "Record not found.")
    return row


async def question_rows(db: AsyncSession, test_id: UUID):
    query = (
        select(Question, TestResponse).join(TestResponse, TestResponse.question_id == Question.id)
        .where(TestResponse.mock_test_id == test_id).order_by(Question.question_number)
    )
    return (await db.execute(query)).all()


def queue_evaluation(test: MockTest) -> None:
    test.status = "EVALUATING"
    test.submitted_at = test.submitted_at or now()
    test.verification_retry_at = None
    test.verification_retry_count = 0
    test.deadline_at = None
    test.paused_seconds = None


@router.post("/documents/upload", status_code=202)
async def upload_document(db: DB, file: Annotated[UploadFile, File()]):
    header = await file.read(16)
    if not header:
        raise HTTPException(422, "This file is empty (0 bytes). Download or export a new copy, then upload it again.")
    signatures = ((b"%PDF-", "application/pdf", ".pdf"), (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
                  (b"\xff\xd8\xff", "image/jpeg", ".jpg"))
    match = next(((mime, extension) for signature, mime, extension in signatures if header.startswith(signature)), None)
    if match is None or file.content_type not in {match[0], "application/octet-stream"}:
        raise HTTPException(415, "Upload a valid PDF, PNG, or JPEG.")
    mime, extension = match
    if file.size is not None and file.size > MAX_BYTES:
        raise HTTPException(413, "The file exceeds 50 MB.")
    root = storage_root()
    root.mkdir(parents=True, exist_ok=True)
    document_id = uuid4()
    path = root / f"{document_id}{extension}"
    digest = hashlib.sha256()
    size = 0
    try:
        with path.open("xb") as destination:
            chunk = header
            while chunk:
                size += len(chunk)
                if size > MAX_BYTES:
                    raise HTTPException(413, "The file exceeds 50 MB.")
                digest.update(chunk)
                await asyncio.to_thread(destination.write, chunk)
                chunk = await file.read(1024 * 1024)
        try:
            count = await asyncio.to_thread(inspect_upload, path, mime)
        except Exception as exc:
            raise HTTPException(422, "The file is damaged, encrypted, or too large to decode.") from exc
        if not 1 <= count <= MAX_PAGES:
            raise HTTPException(422, "Upload a paper containing 1 to 150 pages.")
        document = Document(
            id=document_id, filename=(file.filename or "Question paper").replace("\\", "/").split("/")[-1][:255],
            sha256=digest.hexdigest(), mime_type=mime, file_size_bytes=size,
            storage_path=path.name, page_count=count, total_pages=count,
        )
        db.add(document)
        await db.commit()
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return {"document_id": document_id, "status": "PENDING"}


@router.get("/documents/{document_id}")
async def get_document(document_id: UUID, db: DB):
    document = await get_row(db, Document, document_id)
    questions = await db.scalars(
        select(Question).where(Question.document_id == document_id).order_by(Question.question_number)
    )
    return {**document_view(document), "questions": [question_view(question) for question in questions]}


@router.post("/documents/{document_id}/retry-extraction", status_code=202)
async def retry_extraction(document_id: UUID, db: DB, repair_alignment: bool = False):
    document = await get_row(db, Document, document_id, lock=True)
    if document.extraction_status in {"PENDING", "EXTRACTING"}:
        return {"document_id": document.id, "status": document.extraction_status}
    repairing = repair_alignment and document.extraction_status == "COMPLETED"
    if repairing and await db.scalar(select(MockTest.id).where(MockTest.document_id == document_id).limit(1)):
        raise HTTPException(409, "This paper already has a mock test. Upload a new copy to repair its question list.")
    if document.extraction_status != "FAILED" and not repairing:
        raise HTTPException(409, "Only failed extractions can be retried.")
    if not (storage_root() / document.storage_path).is_file():
        raise HTTPException(404, "The original paper is unavailable. Upload the PDF again.")
    if not repairing and document.processed_pages >= document.total_pages:
        document.processed_pages = 0
        document.warnings_json = []
    document.error_message = None
    document.extraction_status = "PENDING"
    await db.commit()
    return {"document_id": document.id, "status": document.extraction_status}


@router.patch("/documents/{document_id}/questions/{question_id}")
async def edit_question(document_id: UUID, question_id: UUID, body: QuestionEdit, db: DB):
    document = await get_row(db, Document, document_id, lock=True)
    question = await get_row(db, Question, question_id)
    if question.document_id != document_id:
        raise HTTPException(404, "Question is not in this paper.")
    if document.extraction_status != "COMPLETED" or await db.scalar(
        select(MockTest.id).where(MockTest.document_id == document_id).limit(1)
    ):
        raise HTTPException(409, "Questions can be edited before this paper's first mock test.")
    text, damaged_text = clean_extracted_text(body.question_text)
    options, damaged_options = clean_extracted_options([option.model_dump() for option in body.options])
    if not text.strip():
        raise HTTPException(422, "Enter readable question text.")
    question.question_text = text
    question.options_json = options
    question.needs_review = damaged_text or damaged_options or bool(missing_option_labels(option["label"] for option in options))
    await db.commit()
    return question_view(question)


@router.post("/documents/{document_id}/questions/{question_id}/recover-tamil")
async def recover_question_tamil(document_id: UUID, question_id: UUID, db: DB):
    document = await get_row(db, Document, document_id)
    question = await get_row(db, Question, question_id)
    if question.document_id != document_id:
        raise HTTPException(404, "Question is not in this paper.")
    if document.extraction_status != "COMPLETED":
        raise HTTPException(409, "Wait for extraction to finish before recovering Tamil text.")
    if TAMIL.search(question_view(question)["question_text"]):
        return question_view(question)
    page_number, question_number = question.page_number, question.question_number
    if not page_number or not 1 <= page_number <= document.page_count:
        raise HTTPException(422, "The page for this question is unknown.")
    path, mime = storage_root() / document.storage_path, document.mime_type
    await db.rollback()
    if not path.is_file():
        raise HTTPException(404, "The original paper is unavailable.")
    try:
        tamil = await recover_tamil_question(path, mime, page_number, question_number)
    except (OSError, RuntimeError, ValueError):
        raise HTTPException(422, "Could not read the original page. Open it to check the printed question.")
    if not tamil:
        raise HTTPException(422, "No readable Tamil version of this question was found. Check the original page.")

    await get_row(db, Document, document_id, lock=True)
    question = await get_row(db, Question, question_id, lock=True)
    if (question.page_number, question.question_number) != (page_number, question_number):
        raise HTTPException(409, "The question changed during recovery. Please try again.")
    cleaned, _ = clean_extracted_text(question.question_text)
    if not TAMIL.search(cleaned):
        question.question_text = "\n\n".join(part for part in (cleaned.strip(), tamil) if part)
        question.extraction_confidence = min(question.extraction_confidence or 55, 69)
        question.needs_review = True
        await db.commit()
    return question_view(question)


@router.patch("/documents/{document_id}")
async def rename_document(document_id: UUID, body: RenameHistoryItem, db: DB):
    document = await get_row(db, Document, document_id, lock=True)
    document.filename = body.name
    await db.commit()
    return document_view(document)


@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(document_id: UUID, db: DB):
    document = await get_row(db, Document, document_id, lock=True)
    if document.extraction_status in {"PENDING", "EXTRACTING"}:
        raise HTTPException(409, "Wait for extraction to finish before deleting this paper.")
    related_tests = await db.scalars(
        select(MockTest).where(MockTest.document_id == document.id).with_for_update()
    )
    if any(test.status in {"SUBMITTED", "EVALUATING"} for test in related_tests):
        raise HTTPException(409, "Wait for verification to finish before deleting this paper.")
    path = storage_root() / document.storage_path
    await db.delete(document)
    await db.commit()
    try:
        await asyncio.to_thread(path.unlink, missing_ok=True)
    except OSError:
        logger.warning("Could not remove file for deleted paper %s", document_id, exc_info=True)
    return Response(status_code=204)


@router.post("/mock-tests", status_code=201)
async def create_test(body: StartTest, db: DB):
    document = await get_row(db, Document, body.document_id, lock=True)
    if document.extraction_status != "COMPLETED":
        raise HTTPException(409, "Wait for extraction to complete.")
    question_ids = list(await db.scalars(
        select(Question.id).where(Question.document_id == document.id).order_by(Question.question_number)
    ))
    if not question_ids:
        raise HTTPException(409, "This paper has no extracted questions.")
    minutes = body.duration_minutes
    if minutes is None:
        minutes = len(question_ids)
    duration = minutes * 60
    test = MockTest(
        document_id=document.id, title=body.title or document.filename,
        total_questions=len(question_ids), duration_seconds=duration,
        deadline_at=now() + timedelta(seconds=duration) if duration else None,
    )
    db.add(test)
    await db.flush()
    db.add_all([TestResponse(mock_test_id=test.id, question_id=id) for id in question_ids])
    await db.commit()
    return {"mock_test_id": test.id}


@router.get("/mock-tests")
async def list_tests(db: DB):
    documents = list(await db.scalars(select(Document).order_by(Document.created_at.desc()).limit(50)))
    tests = list(await db.scalars(select(MockTest).order_by(MockTest.started_at.desc()).limit(50)))
    return {"documents": [document_view(doc) for doc in documents], "mock_tests": [test_view(test) for test in tests]}


@router.get("/mock-tests/{mock_test_id}")
async def get_test(mock_test_id: UUID, db: DB):
    test = await get_row(db, MockTest, mock_test_id)
    return {
        **test_view(test),
        "questions": [
            {**question_view(question), "selected_option": response.selected_option,
             "marked_for_review": response.marked_for_review}
            for question, response in await question_rows(db, test.id)
        ],
    }


@router.patch("/mock-tests/{mock_test_id}")
async def rename_test(mock_test_id: UUID, body: RenameHistoryItem, db: DB):
    test = await get_row(db, MockTest, mock_test_id, lock=True)
    test.title = body.name
    await db.commit()
    return test_view(test)


@router.delete("/mock-tests/{mock_test_id}", status_code=204)
async def delete_test(mock_test_id: UUID, db: DB):
    test = await get_row(db, MockTest, mock_test_id, lock=True)
    if test.status in {"SUBMITTED", "EVALUATING"}:
        raise HTTPException(409, "Wait for verification to finish before deleting this test.")
    await db.delete(test)
    await db.commit()
    return Response(status_code=204)

@router.put("/mock-tests/{mock_test_id}/responses/{question_id}")
async def save_response(mock_test_id: UUID, question_id: UUID, body: SaveResponse, db: DB):
    test = await get_row(db, MockTest, mock_test_id, lock=True)
    if test.status != "IN_PROGRESS" or test.paused_seconds is not None or (
        test.deadline_at is not None and test.deadline_at <= now()
    ):
        raise HTTPException(409, "The test is paused, expired, or submitted.")
    response = await db.scalar(select(TestResponse).where(
        TestResponse.mock_test_id == test.id, TestResponse.question_id == question_id,
    ))
    if response is None:
        raise HTTPException(404, "Question is not in this test.")
    question = await get_row(db, Question, question_id)
    if body.selected_option and body.selected_option not in {option["label"] for option in question.options_json}:
        raise HTTPException(422, "Select an option in the question.")
    response.selected_option = body.selected_option
    response.marked_for_review = body.marked_for_review
    await db.commit()
    return body


@router.patch("/mock-tests/{mock_test_id}/timer")
async def timer(mock_test_id: UUID, paused: bool, db: DB):
    test = await get_row(db, MockTest, mock_test_id, lock=True)
    if test.status != "IN_PROGRESS" or not test.duration_seconds:
        raise HTTPException(409, "This timer cannot be changed.")
    if paused and test.deadline_at is not None:
        remaining = math.ceil((test.deadline_at - now()).total_seconds())
        if remaining <= 0:
            raise HTTPException(409, "This test has expired.")
        test.paused_seconds = remaining
        test.deadline_at = None
    elif not paused and test.paused_seconds is not None:
        test.deadline_at = now() + timedelta(seconds=test.paused_seconds)
        test.paused_seconds = None
    await db.commit()
    return test_view(test)


@router.post("/mock-tests/{mock_test_id}/submit", status_code=202)
async def submit_test(mock_test_id: UUID, db: DB):
    test = await get_row(db, MockTest, mock_test_id, lock=True)
    if test.status == "IN_PROGRESS":
        queue_evaluation(test)
        await db.commit()
    return {"status": test.status}


@router.get("/mock-tests/{mock_test_id}/results")
async def results(mock_test_id: UUID, db: DB):
    test = await get_row(db, MockTest, mock_test_id)
    if test.status == "IN_PROGRESS":
        raise HTTPException(409, "Submit this test before viewing results.")
    rows = await question_rows(db, test.id)
    return {
        **test_view(test),
        "score_correct": test.score_correct, "score_incorrect": test.score_incorrect,
        "score_unanswered": test.score_unanswered, "score_unverified": test.score_unverified,
        "accuracy_percentage": test.accuracy_percentage,
        "questions": [
            {**question_view(question), "user_option": response.selected_option,
             "correct_option": response.correct_option, "is_correct": response.is_correct,
             "verification_status": response.verification_status, "confidence": response.confidence,
             "explanation": response.explanation, "sources": response.sources_json,
             "search_query": response.search_query}
            for question, response in rows
        ],
    }


@router.post("/mock-tests/{mock_test_id}/retry-evaluation", status_code=202)
async def retry_evaluation(mock_test_id: UUID, db: DB):
    test = await get_row(db, MockTest, mock_test_id, lock=True)
    if test.status not in {"EVALUATED", "EVALUATION_FAILED"}:
        raise HTTPException(409, "Wait for the current evaluation to finish.")
    reset = 0
    for _, response in await question_rows(db, test.id):
        if response.verification_status not in VERIFIED_STATUSES:
            response.verification_status = "PENDING"
            reset += 1
    if reset:
        test.evaluated_count = test.total_questions - reset
        test.score_unverified = 0
        queue_evaluation(test)
        await db.commit()
    return {"status": test.status}
