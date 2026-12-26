"""Durable jobs backed by workspace rows and resumed at application start."""

import asyncio
from datetime import timedelta

from sqlalchemy import select, text

from app.core.logging import get_logger
from app.db.session import get_engine, get_session_factory
from app.paper_tests.api import queue_evaluation, question_rows, storage_root
from app.paper_tests.extraction import extract_batch, question_layout_reference
from app.paper_tests.models import Document, MockTest, Question, ResearchCache, TestResponse, now
from app.paper_tests.research import VERIFIED_STATUSES, cache_key, research

logger = get_logger(__name__)
WORKER_LOCK = 62153918032


async def extract_document(factory, document_id) -> None:
    async with factory() as db:
        document = await db.get(Document, document_id)
        document.extraction_status = "EXTRACTING"
        await db.commit()
        existing = list(await db.scalars(select(Question).where(Question.document_id == document.id)))
        by_number = {item.question_number: item for item in existing}
        for start in range(document.processed_pages + 1, document.total_pages + 1, 4):
            end = min(start + 3, document.total_pages)
            batch, mode = await extract_batch(
                storage_root() / document.storage_path, document.mime_type, max(1, start - 1), end
            )
            for item in batch:
                if item.page_number is not None and not max(1, start - 1) <= item.page_number <= end:
                    item.page_number = None
                if item.question_number not in by_number and len(by_number) >= 300:
                    raise ValueError("This paper exceeds the 300-question limit.")
                values = dict(
                    section_title=item.section_title, question_text=item.question_text,
                    options_json=[option.model_dump() for option in item.options],
                    page_number=item.page_number, extraction_confidence=item.extraction_confidence,
                    needs_review=item.extraction_confidence < 70 or len(item.options) < 4,
                )
                previous = by_number.get(item.question_number)
                if previous is None:
                    previous = Question(
                        document_id=document.id, question_number=item.question_number, **values
                    )
                    by_number[item.question_number] = previous
                    db.add(previous)
                elif len(item.options) > len(previous.options_json) or (
                    len(item.options) == len(previous.options_json)
                    and item.extraction_confidence >= (previous.extraction_confidence or 0)
                    and len(item.question_text) > len(previous.question_text)
                ):
                    for key, value in values.items():
                        setattr(previous, key, value)
            document.processed_pages = end
            document.extracted_count = len(by_number)
            last_number = max(by_number, default=0)
            document.missing_numbers_json = sorted(set(range(1, last_number + 1)) - by_number.keys())
            document.warnings_json = [
                *document.warnings_json,
                f"Pages {start}–{end} · {mode} · " + (
                    "Tamil detected" if any(
                        any("\u0b80" <= char <= "\u0bff" for char in item.question_text) for item in batch
                    ) else "English or other script"
                ) + ("" if batch else " · No numbered questions detected"),
            ]
            await db.commit()
        document.extraction_status = "COMPLETED" if by_number else "FAILED"
        if not by_number:
            document.error_message = "No numbered questions were readable. Try a clearer scan or configure Gemini Vision."
        await db.commit()


def summarize(test: MockTest, responses: list[TestResponse]) -> None:
    test.evaluated_count = sum(row.verification_status != "PENDING" for row in responses)
    test.score_correct = sum(row.is_correct is True for row in responses)
    test.score_incorrect = sum(row.is_correct is False for row in responses)
    test.score_unanswered = sum(row.selected_option is None for row in responses)
    test.score_unverified = sum(
        row.verification_status in {"UNVERIFIED", "PROVISIONAL_AI"} for row in responses
    )
    scored = test.score_correct + test.score_incorrect
    test.accuracy_percentage = round(test.score_correct * 100 / scored, 2) if scored else 0


async def evaluate_test(factory, test_id) -> None:
    # Keep provider calls from a 25-question paper below the Gemini burst limit.
    semaphore = asyncio.Semaphore(2)
    research_jobs = {}

    async def lookup(key, question, options, page_number, question_number):
        async with semaphore:
            async with factory() as db:
                cached = await db.get(ResearchCache, key)
                if cached is not None and cached.created_at >= now() - timedelta(days=14):
                    return dict(cached.result)
            try:
                source_context = ""
                if page_number is not None and any(
                    term in question.casefold() for term in ("simplify", "solve", "value of")
                ):
                    source_context = await asyncio.to_thread(
                        question_layout_reference, source_path, page_number, question_number
                    )
                result = await research(question, options, source_context=source_context)
            except Exception:
                logger.warning("Question research failed", exc_info=False)
                result = {
                    "correct_option": None, "verification_status": "UNVERIFIED", "confidence": None,
                    "explanation": "Research could not complete. Retry verification.",
                    "sources": [], "search_query": " ".join(question.split())[:300],
                }
            if result["verification_status"] in VERIFIED_STATUSES:
                async with factory() as db:
                    await db.merge(ResearchCache(key=key, result=result, created_at=now()))
                    await db.commit()
            return result

    async def evaluate(question, response):
        key = cache_key(question.question_text, question.options_json)
        if key not in research_jobs:
            research_jobs[key] = asyncio.create_task(lookup(
                key, question.question_text, question.options_json,
                question.page_number, question.question_number,
            ))
        return response, await research_jobs[key]

    async with factory() as db:
        test = await db.get(MockTest, test_id)
        document = await db.get(Document, test.document_id)
        source_path = storage_root() / document.storage_path
        rows = await question_rows(db, test_id)
        responses = [response for _, response in rows]
        tasks = [asyncio.create_task(evaluate(question, response)) for question, response in rows
                 if response.verification_status == "PENDING"]
        try:
            for task in asyncio.as_completed(tasks):
                response, result = await task
                if result["verification_status"] == "UNVERIFIED" and response.correct_option is not None:
                    # Preserve an earlier answer if a retry hits a provider outage.
                    result = dict(
                        result,
                        correct_option=response.correct_option,
                        verification_status="PROVISIONAL_AI",
                        confidence=response.confidence,
                        explanation=response.explanation or result["explanation"],
                        sources=response.sources_json or [],
                    )
                response.correct_option = result["correct_option"]
                response.verification_status = result["verification_status"]
                response.confidence = result["confidence"]
                response.explanation = result["explanation"]
                response.sources_json = result["sources"]
                response.search_query = result["search_query"]
                if response.selected_option is not None and response.verification_status in VERIFIED_STATUSES:
                    response.is_correct = response.selected_option == response.correct_option
                summarize(test, responses)
                await db.commit()
        finally:
            for task in (*tasks, *research_jobs.values()):
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, *research_jobs.values(), return_exceptions=True)
        summarize(test, responses)
        test.status = "EVALUATED"
        await db.commit()


async def run_one(factory) -> bool:
    async with factory() as db:
        expired = await db.scalars(
            select(MockTest).where(MockTest.status == "IN_PROGRESS", MockTest.deadline_at <= now()).with_for_update()
        )
        for test in expired:
            queue_evaluation(test)
        queued = await db.scalar(select(MockTest.id).where(MockTest.status.in_(["SUBMITTED", "EVALUATING"]))
                                 .order_by(MockTest.submitted_at).limit(1))
        document = await db.scalar(select(Document.id).where(Document.extraction_status.in_(["PENDING", "EXTRACTING"]))
                                   .order_by(Document.created_at).limit(1))
        await db.commit()
    if not queued and not document:
        return False
    try:
        if queued:
            await evaluate_test(factory, queued)
        else:
            await extract_document(factory, document)
    except Exception:
        logger.exception("Workspace job failed")
        async with factory() as db:
            if queued:
                test = await db.get(MockTest, queued)
                test.status = "EVALUATION_FAILED"
            else:
                paper = await db.get(Document, document)
                paper.extraction_status = "FAILED"
                paper.error_message = "Extraction failed. Check the paper or try again with a readable copy."
            await db.commit()
    return True


async def worker_loop() -> None:
    engine = get_engine()
    factory = get_session_factory()
    while True:
        try:
            async with engine.connect() as connection:
                is_postgres = connection.dialect.name == "postgresql"
                acquired = not is_postgres or await connection.scalar(
                    text("SELECT pg_try_advisory_lock(:key)"), {"key": WORKER_LOCK}
                )
                await connection.commit()
                if acquired:
                    try:
                        if await run_one(factory):
                            continue
                    finally:
                        if is_postgres:
                            await connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": WORKER_LOCK})
                            await connection.commit()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Workspace worker could not poll jobs")
        await asyncio.sleep(1)
