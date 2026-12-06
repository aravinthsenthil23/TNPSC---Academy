"""Student-facing Phase 4 Digital Learning Library, Study Reader, PYQ Papers, Flashcards & Personal Tools."""

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import AuthContext, get_approved_verified_user
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.knowledge import SourceDocument
from app.models.learning import MaterialPublicationStatus, StudyMaterial, StudyMaterialVersion
from app.models.pyq import (
    OfficialAnswerKey,
    PreviousYearPaper,
    PreviousYearQuestion,
    QuestionExplanation,
)
from app.models.student_learning import (
    Bookmark,
    ContentFeedback,
    Flashcard,
    FlashcardDeck,
    FlashcardReview,
    PersonalNote,
    ReadingProgress,
    StudentHighlight,
)
from app.schemas.common import ApiResponse, PaginatedData
from app.schemas.learning import (
    BookmarkCreate,
    BookmarkRead,
    ContentFeedbackCreate,
    ContentFeedbackRead,
    FlashcardDeckRead,
    FlashcardReviewRequest,
    HighlightCreate,
    HighlightRead,
    HighlightUpdate,
    LearningCategoryRead,
    LearningSearchRequest,
    OfficialAnswerKeyRead,
    PersonalNoteCreate,
    PersonalNoteRead,
    PersonalNoteUpdate,
    PreviousYearPaperRead,
    PYQQuestionRead,
    QuestionExplanationRead,
    ReadingProgressRead,
    ReadingProgressUpsert,
    StudyMaterialDetailRead,
    StudyMaterialSourceRead,
    StudyMaterialSummaryRead,
)
from app.services.pyq_service import PYQService
from app.services.storage_service import StorageService
from app.services.student_learning_service import StudentLearningService
from app.services.study_material_service import StudyMaterialService

router = APIRouter(tags=["Student Learning Library & PYQs"])


# --- Learning Categories & Student Dashboard ---
@router.get("/learning/categories", response_model=ApiResponse[list[LearningCategoryRead]])
async def list_learning_categories(
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[LearningCategoryRead]]:
    cats = await StudyMaterialService(session).list_categories()
    return ApiResponse(data=[LearningCategoryRead.model_validate(c) for c in cats])


@router.get("/learning/dashboard", response_model=ApiResponse[dict])
async def get_student_learning_dashboard(
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    data = await StudentLearningService(session).get_student_learning_dashboard(
        student_id=ctx.user.id
    )
    return ApiResponse(data=data)


@router.post("/learning/search", response_model=ApiResponse[dict])
async def unified_learning_search(
    payload: LearningSearchRequest,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    data = await StudentLearningService(session).unified_search(
        query=payload.query,
        student_id=ctx.user.id,
        exam_category_id=payload.exam_category_id,
        subject_id=payload.subject_id,
        content_type=payload.content_type,
        year=payload.year,
        language=payload.language,
    )
    return ApiResponse(data=data)


# --- Student Study Materials (Static routes BEFORE /{material_id}) ---
@router.get("/study-materials", response_model=ApiResponse[PaginatedData[StudyMaterialSummaryRead]])
async def list_published_study_materials(
    subject_id: uuid.UUID | None = Query(default=None),
    unit_id: uuid.UUID | None = Query(default=None),
    topic_id: uuid.UUID | None = Query(default=None),
    content_type: str | None = Query(default=None),
    difficulty_level: str | None = Query(default=None),
    language: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PaginatedData[StudyMaterialSummaryRead]]:
    stmt = select(StudyMaterial).where(
        StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value
    )
    count_stmt = select(func.count(StudyMaterial.id)).where(
        StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value
    )
    filters = []
    if subject_id:
        filters.append(StudyMaterial.subject_id == subject_id)
    if unit_id:
        filters.append(StudyMaterial.unit_id == unit_id)
    if topic_id:
        filters.append(StudyMaterial.topic_id == topic_id)
    if content_type:
        filters.append(StudyMaterial.content_type == content_type)
    if difficulty_level:
        filters.append(StudyMaterial.difficulty_level == difficulty_level)
    if language:
        filters.append(StudyMaterial.language.in_([language, "both"]))
    if search:
        pat = f"%{search.strip()}%"
        filters.append(or_(StudyMaterial.title_en.ilike(pat), StudyMaterial.title_ta.ilike(pat)))
    for f in filters:
        stmt = stmt.where(f)
        count_stmt = count_stmt.where(f)

    items = list(
        (
            await session.execute(
                stmt.order_by(StudyMaterial.updated_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    total = int((await session.execute(count_stmt)).scalar_one())
    return ApiResponse(
        data=PaginatedData(
            items=[StudyMaterialSummaryRead.model_validate(i) for i in items],
            total=total,
            limit=limit,
            offset=offset,
        )
    )


@router.get("/study-materials/recommended", response_model=ApiResponse[list[StudyMaterialSummaryRead]])
async def get_recommended_study_materials(
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[StudyMaterialSummaryRead]]:
    items = list(
        (
            await session.execute(
                select(StudyMaterial)
                .where(StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value)
                .order_by(StudyMaterial.updated_at.desc())
                .limit(10)
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[StudyMaterialSummaryRead.model_validate(i) for i in items])


@router.get("/study-materials/continue-learning", response_model=ApiResponse[list[ReadingProgressRead]])
async def get_continue_learning(
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ReadingProgressRead]]:
    rows = list(
        (
            await session.execute(
                select(ReadingProgress)
                .where(
                    ReadingProgress.student_id == ctx.user.id,
                    ReadingProgress.progress_status == "IN_PROGRESS",
                )
                .order_by(ReadingProgress.last_accessed_at.desc())
                .limit(10)
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[ReadingProgressRead.model_validate(r) for r in rows])


@router.get("/study-materials/{material_id}", response_model=ApiResponse[StudyMaterialDetailRead])
async def get_published_study_material(
    material_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialDetailRead]:
    stmt = (
        select(StudyMaterial)
        .options(selectinload(StudyMaterial.versions).selectinload(StudyMaterialVersion.sources))
        .where(
            StudyMaterial.id == material_id,
            StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value,
        )
    )
    mat = (await session.execute(stmt)).scalar_one_or_none()
    if mat is None:
        raise NotFoundError("Published study material not found.")
    # Restrict student visibility strictly to published version(s) without mutating ORM collection
    dto = StudyMaterialDetailRead.model_validate(mat)
    dto.versions = [
        v for v in dto.versions if v.review_status == MaterialPublicationStatus.PUBLISHED.value
    ]
    return ApiResponse(data=dto)


@router.get("/study-materials/{material_id}/related", response_model=ApiResponse[list[StudyMaterialSummaryRead]])
async def get_related_study_materials(
    material_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[StudyMaterialSummaryRead]]:
    current = (
        await session.execute(
            select(StudyMaterial).where(
                StudyMaterial.id == material_id,
                StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value,
            )
        )
    ).scalar_one_or_none()
    if current is None:
        raise NotFoundError("Published study material not found.")

    items = list(
        (
            await session.execute(
                select(StudyMaterial)
                .where(
                    StudyMaterial.id != current.id,
                    StudyMaterial.subject_id == current.subject_id,
                    StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value,
                )
                .order_by(StudyMaterial.updated_at.desc())
                .limit(6)
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[StudyMaterialSummaryRead.model_validate(i) for i in items])


@router.get("/study-materials/{material_id}/sources", response_model=ApiResponse[list[StudyMaterialSourceRead]])
async def get_study_material_sources(
    material_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[StudyMaterialSourceRead]]:
    mat = (
        await session.execute(
            select(StudyMaterial)
            .options(selectinload(StudyMaterial.versions).selectinload(StudyMaterialVersion.sources))
            .where(
                StudyMaterial.id == material_id,
                StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value,
            )
        )
    ).scalar_one_or_none()
    if mat is None:
        raise NotFoundError("Published study material not found.")
    pub_ver = next(
        (v for v in mat.versions if v.review_status == MaterialPublicationStatus.PUBLISHED.value),
        None,
    )
    sources = pub_ver.sources if pub_ver else []
    return ApiResponse(data=[StudyMaterialSourceRead.model_validate(s) for s in sources])


# --- Quick Revision Materials ---
@router.get("/revision-materials", response_model=ApiResponse[list[StudyMaterialSummaryRead]])
async def list_revision_materials(
    subject_id: uuid.UUID | None = Query(default=None),
    topic_id: uuid.UUID | None = Query(default=None),
    language: str | None = Query(default=None),
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[StudyMaterialSummaryRead]]:
    revision_types = [
        "QUICK_REVISION",
        "SHORT_NOTES",
        "DEFINITIONS",
        "KEY_FACTS",
        "IMPORTANT_DATES",
        "HISTORICAL_TIMELINES",
        "MATH_FORMULAS",
        "TABLES_COMPARISONS",
    ]
    stmt = select(StudyMaterial).where(
        StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value,
        StudyMaterial.content_type.in_(revision_types),
    )
    if subject_id:
        stmt = stmt.where(StudyMaterial.subject_id == subject_id)
    if topic_id:
        stmt = stmt.where(StudyMaterial.topic_id == topic_id)
    if language:
        stmt = stmt.where(StudyMaterial.language.in_([language, "both"]))
    items = list((await session.execute(stmt.order_by(StudyMaterial.updated_at.desc()))).scalars().all())
    return ApiResponse(data=[StudyMaterialSummaryRead.model_validate(i) for i in items])


@router.get("/revision-materials/{material_id}", response_model=ApiResponse[StudyMaterialDetailRead])
async def get_revision_material(
    material_id: uuid.UUID,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialDetailRead]:
    return await get_published_study_material(material_id=material_id, _ctx=ctx, session=session)


# --- Previous Year Question Papers & Trends ---
@router.get("/previous-papers", response_model=ApiResponse[PaginatedData[PreviousYearPaperRead]])
async def list_published_pyq_papers(
    exam_category_id: uuid.UUID | None = Query(default=None),
    examination_year: int | None = Query(default=None),
    paper_type: str | None = Query(default=None),
    language: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PaginatedData[PreviousYearPaperRead]]:
    stmt = select(PreviousYearPaper).where(PreviousYearPaper.publication_status == "PUBLISHED")
    count_stmt = select(func.count(PreviousYearPaper.id)).where(
        PreviousYearPaper.publication_status == "PUBLISHED"
    )
    filters = []
    if exam_category_id:
        filters.append(PreviousYearPaper.exam_category_id == exam_category_id)
    if examination_year:
        filters.append(PreviousYearPaper.examination_year == examination_year)
    if paper_type:
        filters.append(PreviousYearPaper.paper_type == paper_type)
    if language:
        filters.append(PreviousYearPaper.language.in_([language, "both"]))
    if search:
        pat = f"%{search.strip()}%"
        filters.append(
            or_(
                PreviousYearPaper.title.ilike(pat),
                PreviousYearPaper.title_ta.ilike(pat),
                PreviousYearPaper.paper_code.ilike(pat),
            )
        )
    for f in filters:
        stmt = stmt.where(f)
        count_stmt = count_stmt.where(f)

    items = list(
        (
            await session.execute(
                stmt.order_by(PreviousYearPaper.examination_year.desc().nullslast())
                .limit(limit)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )
    total = int((await session.execute(count_stmt)).scalar_one())
    return ApiResponse(
        data=PaginatedData(
            items=[PreviousYearPaperRead.model_validate(i) for i in items],
            total=total,
            limit=limit,
            offset=offset,
        )
    )


@router.get("/previous-papers/{paper_id}", response_model=ApiResponse[PreviousYearPaperRead])
async def get_published_pyq_paper(
    paper_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PreviousYearPaperRead]:
    paper = (
        await session.execute(
            select(PreviousYearPaper).where(
                PreviousYearPaper.id == paper_id,
                PreviousYearPaper.publication_status == "PUBLISHED",
            )
        )
    ).scalar_one_or_none()
    if paper is None:
        raise NotFoundError("Published previous year paper not found.")
    return ApiResponse(data=PreviousYearPaperRead.model_validate(paper))


@router.get("/previous-papers/{paper_id}/questions", response_model=ApiResponse[list[PYQQuestionRead]])
async def get_published_pyq_questions(
    paper_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[PYQQuestionRead]]:
    paper = (
        await session.execute(
            select(PreviousYearPaper).where(
                PreviousYearPaper.id == paper_id,
                PreviousYearPaper.publication_status == "PUBLISHED",
            )
        )
    ).scalar_one_or_none()
    if paper is None:
        raise NotFoundError("Published previous year paper not found.")

    questions = list(
        (
            await session.execute(
                select(PreviousYearQuestion)
                .options(selectinload(PreviousYearQuestion.options))
                .where(PreviousYearQuestion.previous_year_paper_id == paper_id)
                .order_by(PreviousYearQuestion.original_question_number.asc())
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[PYQQuestionRead.model_validate(q) for q in questions])


@router.get("/previous-papers/{paper_id}/answer-keys", response_model=ApiResponse[list[OfficialAnswerKeyRead]])
async def get_published_paper_answer_keys(
    paper_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[OfficialAnswerKeyRead]]:
    paper = (
        await session.execute(
            select(PreviousYearPaper).where(
                PreviousYearPaper.id == paper_id,
                PreviousYearPaper.publication_status == "PUBLISHED",
            )
        )
    ).scalar_one_or_none()
    if paper is None:
        raise NotFoundError("Published previous year paper not found.")
    keys = list(
        (
            await session.execute(
                select(OfficialAnswerKey)
                .options(selectinload(OfficialAnswerKey.items))
                .where(OfficialAnswerKey.previous_year_paper_id == paper_id)
                .order_by(OfficialAnswerKey.version_number.desc())
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[OfficialAnswerKeyRead.model_validate(k) for k in keys])


@router.get("/previous-papers/{paper_id}/preview")
async def preview_published_pyq_pdf(
    paper_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    paper = (
        await session.execute(
            select(PreviousYearPaper).where(
                PreviousYearPaper.id == paper_id,
                PreviousYearPaper.publication_status == "PUBLISHED",
            )
        )
    ).scalar_one_or_none()
    if paper is None or paper.source_document_id is None:
        raise NotFoundError("Published PDF not available for this paper.")
    doc = (
        await session.execute(
            select(SourceDocument).where(SourceDocument.id == paper.source_document_id)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Linked paper document not found.")
    stored = StorageService().read_knowledge_document(doc.storage_path)
    if stored is None:
        raise NotFoundError("Paper PDF bytes could not be retrieved.")
    data, _ = stored
    return Response(
        content=data,
        media_type=doc.mime_type,
        headers={"Content-Disposition": f'inline; filename="{paper.title[:60]}.pdf"'},
    )


@router.get("/previous-papers/{paper_id}/download")
async def download_published_pyq_pdf(
    paper_id: uuid.UUID,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    resp = await preview_published_pyq_pdf(paper_id=paper_id, _ctx=ctx, session=session)
    resp.headers["Content-Disposition"] = resp.headers["Content-Disposition"].replace(
        "inline;", "attachment;"
    )
    return resp


@router.get("/previous-questions/trends", response_model=ApiResponse[dict])
async def get_pyq_trends(
    exam_category_id: uuid.UUID | None = Query(default=None),
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    data = await PYQService(session).compute_trends(exam_category_id=exam_category_id)
    return ApiResponse(data=data)


@router.get("/previous-questions/{question_id}", response_model=ApiResponse[PYQQuestionRead])
async def get_published_question_detail(
    question_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PYQQuestionRead]:
    q = (
        await session.execute(
            select(PreviousYearQuestion)
            .options(selectinload(PreviousYearQuestion.options))
            .join(PreviousYearPaper, PreviousYearQuestion.previous_year_paper_id == PreviousYearPaper.id)
            .where(
                PreviousYearQuestion.id == question_id,
                PreviousYearPaper.publication_status == "PUBLISHED",
            )
        )
    ).scalar_one_or_none()
    if q is None:
        raise NotFoundError("Published previous year question not found.")
    return ApiResponse(data=PYQQuestionRead.model_validate(q))


@router.get("/previous-questions/{question_id}/explanation", response_model=ApiResponse[QuestionExplanationRead | None])
async def get_published_question_explanation(
    question_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[QuestionExplanationRead | None]:
    exp = (
        await session.execute(
            select(QuestionExplanation)
            .where(
                QuestionExplanation.question_id == question_id,
                QuestionExplanation.publication_status == "PUBLISHED",
            )
            .order_by(QuestionExplanation.version_number.desc())
        )
    ).scalars().first()
    return ApiResponse(data=QuestionExplanationRead.model_validate(exp) if exp else None)


# --- Flashcards ---
@router.get("/flashcards/decks", response_model=ApiResponse[list[FlashcardDeckRead]])
async def list_published_flashcard_decks(
    subject_id: uuid.UUID | None = Query(default=None),
    topic_id: uuid.UUID | None = Query(default=None),
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[FlashcardDeckRead]]:
    stmt = (
        select(FlashcardDeck)
        .options(selectinload(FlashcardDeck.cards))
        .where(FlashcardDeck.publication_status == "PUBLISHED")
    )
    if subject_id:
        stmt = stmt.where(FlashcardDeck.subject_id == subject_id)
    if topic_id:
        stmt = stmt.where(FlashcardDeck.topic_id == topic_id)
    decks = list((await session.execute(stmt.order_by(FlashcardDeck.updated_at.desc()))).scalars().all())
    return ApiResponse(data=[FlashcardDeckRead.model_validate(d) for d in decks])


@router.get("/flashcards/review-history", response_model=ApiResponse[list[dict]])
async def get_my_flashcard_review_history(
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    rows = list(
        (
            await session.execute(
                select(FlashcardReview)
                .where(FlashcardReview.student_id == ctx.user.id)
                .order_by(FlashcardReview.reviewed_at.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(
        data=[
            {
                "id": str(r.id),
                "flashcard_id": str(r.flashcard_id),
                "review_result": r.review_result,
                "reviewed_at": r.reviewed_at.isoformat(),
            }
            for r in rows
        ]
    )


@router.get("/flashcards/decks/{deck_id}", response_model=ApiResponse[FlashcardDeckRead])
async def get_published_flashcard_deck(
    deck_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[FlashcardDeckRead]:
    deck = (
        await session.execute(
            select(FlashcardDeck)
            .options(selectinload(FlashcardDeck.cards))
            .where(FlashcardDeck.id == deck_id, FlashcardDeck.publication_status == "PUBLISHED")
        )
    ).scalar_one_or_none()
    if deck is None:
        raise NotFoundError("Published flashcard deck not found.")
    return ApiResponse(data=FlashcardDeckRead.model_validate(deck))


@router.post("/flashcards/{flashcard_id}/review", response_model=ApiResponse[dict])
async def submit_flashcard_review(
    flashcard_id: uuid.UUID,
    payload: FlashcardReviewRequest,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    rev = await StudentLearningService(session).record_flashcard_review(
        student_id=ctx.user.id,
        flashcard_id=flashcard_id,
        review_result=payload.review_result,
    )
    return ApiResponse(
        data={
            "id": str(rev.id),
            "flashcard_id": str(rev.flashcard_id),
            "review_result": rev.review_result,
        }
    )


# --- Bookmarks, Private Notes, Highlights & Reading Progress ---
@router.get("/bookmarks", response_model=ApiResponse[list[BookmarkRead]])
async def list_my_bookmarks(
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[BookmarkRead]]:
    items = await StudentLearningService(session).list_bookmarks(ctx.user.id)
    return ApiResponse(data=[BookmarkRead.model_validate(b) for b in items])


@router.post("/bookmarks", response_model=ApiResponse[BookmarkRead], status_code=status.HTTP_201_CREATED)
async def create_my_bookmark(
    payload: BookmarkCreate,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[BookmarkRead]:
    bm = await StudentLearningService(session).create_bookmark(
        student_id=ctx.user.id,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        title_snapshot=payload.title_snapshot,
        metadata_json=payload.metadata_json,
    )
    return ApiResponse(data=BookmarkRead.model_validate(bm))


@router.delete("/bookmarks/{bookmark_id}", response_model=ApiResponse[dict])
async def delete_my_bookmark(
    bookmark_id: uuid.UUID,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    await StudentLearningService(session).delete_bookmark(
        student_id=ctx.user.id, bookmark_id=bookmark_id
    )
    return ApiResponse(data={"deleted": True})


@router.get("/personal-notes", response_model=ApiResponse[list[PersonalNoteRead]])
async def list_my_notes(
    search: str | None = Query(default=None),
    collection_name: str | None = Query(default=None),
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[PersonalNoteRead]]:
    notes = await StudentLearningService(session).list_notes(
        student_id=ctx.user.id, search=search, collection_name=collection_name
    )
    return ApiResponse(data=[PersonalNoteRead.model_validate(n) for n in notes])


@router.post("/personal-notes", response_model=ApiResponse[PersonalNoteRead], status_code=status.HTTP_201_CREATED)
async def create_my_note(
    payload: PersonalNoteCreate,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PersonalNoteRead]:
    note = await StudentLearningService(session).create_note(
        student_id=ctx.user.id,
        title=payload.title,
        content=payload.content,
        collection_name=payload.collection_name,
        topic_id=payload.topic_id,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        selected_excerpt=payload.selected_excerpt,
        tags=payload.tags,
        is_pinned=payload.is_pinned,
    )
    return ApiResponse(data=PersonalNoteRead.model_validate(note))


@router.patch("/personal-notes/{note_id}", response_model=ApiResponse[PersonalNoteRead])
async def update_my_note(
    note_id: uuid.UUID,
    payload: PersonalNoteUpdate,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PersonalNoteRead]:
    note = await StudentLearningService(session).update_note(
        student_id=ctx.user.id,
        note_id=note_id,
        updates=payload.model_dump(exclude_unset=True),
    )
    return ApiResponse(data=PersonalNoteRead.model_validate(note))


@router.delete("/personal-notes/{note_id}", response_model=ApiResponse[dict])
async def delete_my_note(
    note_id: uuid.UUID,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    await StudentLearningService(session).delete_note(student_id=ctx.user.id, note_id=note_id)
    return ApiResponse(data={"deleted": True})


@router.get("/highlights", response_model=ApiResponse[list[HighlightRead]])
async def list_my_highlights(
    material_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[HighlightRead]]:
    items = await StudentLearningService(session).list_highlights(
        student_id=ctx.user.id, material_id=material_id
    )
    return ApiResponse(data=[HighlightRead.model_validate(h) for h in items])


@router.post("/highlights", response_model=ApiResponse[HighlightRead], status_code=status.HTTP_201_CREATED)
async def create_my_highlight(
    payload: HighlightCreate,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[HighlightRead]:
    hl = await StudentLearningService(session).create_highlight(
        student_id=ctx.user.id,
        study_material_version_id=payload.study_material_version_id,
        selected_text=payload.selected_text,
        anchor_metadata=payload.anchor_metadata,
        highlight_color=payload.highlight_color,
        annotation=payload.annotation,
    )
    return ApiResponse(data=HighlightRead.model_validate(hl))


@router.patch("/highlights/{highlight_id}", response_model=ApiResponse[HighlightRead])
async def update_my_highlight(
    highlight_id: uuid.UUID,
    payload: HighlightUpdate,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[HighlightRead]:
    hl = await StudentLearningService(session).update_highlight(
        student_id=ctx.user.id,
        highlight_id=highlight_id,
        highlight_color=payload.highlight_color,
        annotation=payload.annotation,
    )
    return ApiResponse(data=HighlightRead.model_validate(hl))


@router.delete("/highlights/{highlight_id}", response_model=ApiResponse[dict])
async def delete_my_highlight(
    highlight_id: uuid.UUID,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    await StudentLearningService(session).delete_highlight(
        student_id=ctx.user.id, highlight_id=highlight_id
    )
    return ApiResponse(data={"deleted": True})


@router.get("/learning/progress", response_model=ApiResponse[list[ReadingProgressRead]])
async def get_my_learning_progress(
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ReadingProgressRead]]:
    rows = list(
        (
            await session.execute(
                select(ReadingProgress)
                .where(ReadingProgress.student_id == ctx.user.id)
                .order_by(ReadingProgress.last_accessed_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[ReadingProgressRead.model_validate(r) for r in rows])


@router.post("/learning/progress", response_model=ApiResponse[ReadingProgressRead])
async def upsert_my_learning_progress(
    payload: ReadingProgressUpsert,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ReadingProgressRead]:
    row = await StudentLearningService(session).upsert_progress(
        student_id=ctx.user.id,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        last_position=payload.last_position,
        active_seconds_delta=payload.active_seconds_delta,
        mark_completed=False,
    )
    return ApiResponse(data=ReadingProgressRead.model_validate(row))


@router.post("/learning/complete", response_model=ApiResponse[ReadingProgressRead])
async def mark_my_learning_completed(
    payload: ReadingProgressUpsert,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ReadingProgressRead]:
    row = await StudentLearningService(session).upsert_progress(
        student_id=ctx.user.id,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        last_position=payload.last_position,
        active_seconds_delta=payload.active_seconds_delta,
        mark_completed=True,
    )
    return ApiResponse(data=ReadingProgressRead.model_validate(row))


@router.get("/learning/history", response_model=ApiResponse[list[ReadingProgressRead]])
async def get_my_learning_history(
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ReadingProgressRead]]:
    return await get_my_learning_progress(ctx=ctx, session=session)


# --- Content Feedback ---
@router.post("/content-feedback", response_model=ApiResponse[ContentFeedbackRead], status_code=status.HTTP_201_CREATED)
async def submit_content_feedback(
    payload: ContentFeedbackCreate,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ContentFeedbackRead]:
    fb = await StudentLearningService(session).submit_feedback(
        student_id=ctx.user.id,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        resource_version=payload.resource_version,
        feedback_category=payload.feedback_category,
        description=payload.description,
        supporting_reference=payload.supporting_reference,
    )
    return ApiResponse(data=ContentFeedbackRead.model_validate(fb))


@router.get("/content-feedback/me", response_model=ApiResponse[list[ContentFeedbackRead]])
async def list_my_content_feedback(
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ContentFeedbackRead]]:
    rows = list(
        (
            await session.execute(
                select(ContentFeedback)
                .where(ContentFeedback.student_id == ctx.user.id)
                .order_by(ContentFeedback.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[ContentFeedbackRead.model_validate(r) for r in rows])

