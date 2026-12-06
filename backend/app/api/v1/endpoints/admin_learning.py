"""Admin & Content Manager Phase 4 Endpoints: Study Materials, PYQ Papers, Answer Keys, Flashcards, Bulk AI & Coverage."""

import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import AuthContext, require_permissions
from app.core.exceptions import ConflictError, NotFoundError
from app.db.session import get_db
from app.models.learning import LearningContentCategory, StudyMaterial
from app.models.pyq import PreviousYearPaper, QuestionExplanation
from app.models.rbac import PermissionKey
from app.models.student_learning import ContentFeedback, ContentGenerationJob, FlashcardDeck
from app.schemas.common import ApiResponse, PaginatedData
from app.schemas.learning import (
    BulkGenerationJobCreate,
    BulkGenerationJobRead,
    ContentFeedbackRead,
    ContentFeedbackResolve,
    FlashcardDeckCreate,
    FlashcardDeckRead,
    GenerateExplanationsRequest,
    LearningCategoryCreate,
    LearningCategoryRead,
    MaterialRestoreRequest,
    MaterialWorkflowActionRequest,
    OfficialAnswerKeyCreateRequest,
    OfficialAnswerKeyRead,
    PreviousYearPaperRead,
    PYQManualQuestionCreate,
    PYQPaperImportRequest,
    PYQPaperUpdateRequest,
    PYQQuestionRead,
    StudyMaterialCreate,
    StudyMaterialDetailRead,
    StudyMaterialGenerateRequest,
    StudyMaterialSummaryRead,
    StudyMaterialUpdate,
    StudyMaterialVersionRead,
)
from app.services.pyq_service import PYQService
from app.services.student_learning_service import StudentLearningService
from app.services.study_material_service import StudyMaterialService
from app.workers.celery_app import generate_bulk_content_task

router = APIRouter(prefix="/admin", tags=["Admin Study Materials, PYQ & Coverage"])


def _enqueue_bulk_or_inline(job_id: uuid.UUID) -> bool:
    try:
        generate_bulk_content_task.delay(str(job_id))
        return True
    except Exception:
        return False


# --- Configurable Learning Content Categories ---
@router.get("/content-categories", response_model=ApiResponse[list[LearningCategoryRead]])
async def admin_list_content_categories(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[LearningCategoryRead]]:
    cats = await StudyMaterialService(session).list_categories()
    return ApiResponse(data=[LearningCategoryRead.model_validate(c) for c in cats])


@router.post("/content-categories", response_model=ApiResponse[LearningCategoryRead], status_code=status.HTTP_201_CREATED)
async def admin_create_content_category(
    payload: LearningCategoryCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[LearningCategoryRead]:
    code = payload.code.strip().upper()
    existing = (
        await session.execute(
            select(LearningContentCategory).where(LearningContentCategory.code == code)
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(f"Category '{code}' already exists.")
    cat = LearningContentCategory(
        code=code,
        name_en=payload.name_en.strip(),
        name_ta=payload.name_ta.strip(),
        description_en=payload.description_en,
        default_sections=payload.default_sections,
        is_system_default=False,
        is_active=True,
        display_order=payload.display_order,
    )
    session.add(cat)
    await session.commit()
    await session.refresh(cat)
    return ApiResponse(data=LearningCategoryRead.model_validate(cat))


# --- Admin Study Materials & Editorial Lifecycle ---
@router.get("/study-materials", response_model=ApiResponse[PaginatedData[StudyMaterialSummaryRead]])
async def admin_list_study_materials(
    subject_id: uuid.UUID | None = Query(default=None),
    topic_id: uuid.UUID | None = Query(default=None),
    publication_status: str | None = Query(default=None),
    content_type: str | None = Query(default=None),
    language: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PaginatedData[StudyMaterialSummaryRead]]:
    stmt = select(StudyMaterial)
    count_stmt = select(func.count(StudyMaterial.id))
    filters = []
    if subject_id:
        filters.append(StudyMaterial.subject_id == subject_id)
    if topic_id:
        filters.append(StudyMaterial.topic_id == topic_id)
    if publication_status:
        filters.append(StudyMaterial.publication_status == publication_status)
    if content_type:
        filters.append(StudyMaterial.content_type == content_type)
    if language:
        filters.append(StudyMaterial.language == language)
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


@router.post("/study-materials", response_model=ApiResponse[StudyMaterialDetailRead], status_code=status.HTTP_201_CREATED)
async def admin_create_study_material(
    payload: StudyMaterialCreate,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialDetailRead]:
    mat = await StudyMaterialService(session).create_material(
        title_en=payload.title_en,
        title_ta=payload.title_ta,
        subject_id=payload.subject_id,
        unit_id=payload.unit_id,
        topic_id=payload.topic_id,
        subtopic_id=payload.subtopic_id,
        content_type=payload.content_type,
        difficulty_level=payload.difficulty_level,
        language=payload.language,
        content_en=payload.content_en,
        content_ta=payload.content_ta,
        structured_sections=payload.structured_sections,
        syllabus_version_id=payload.syllabus_version_id,
        exam_paper_id=payload.exam_paper_id,
        is_downloadable=payload.is_downloadable,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=StudyMaterialDetailRead.model_validate(mat))


@router.get("/study-materials/{material_id}", response_model=ApiResponse[StudyMaterialDetailRead])
async def admin_get_study_material(
    material_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialDetailRead]:
    mat = await StudyMaterialService(session).get_hydrated(material_id)
    return ApiResponse(data=StudyMaterialDetailRead.model_validate(mat))


@router.patch("/study-materials/{material_id}", response_model=ApiResponse[StudyMaterialDetailRead])
async def admin_update_study_material(
    material_id: uuid.UUID,
    payload: StudyMaterialUpdate,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialDetailRead]:
    mat = await StudyMaterialService(session).save_revision(
        material_id=material_id,
        title_en=payload.title_en,
        title_ta=payload.title_ta,
        content_type=payload.content_type,
        difficulty_level=payload.difficulty_level,
        language=payload.language,
        content_en=payload.content_en,
        content_ta=payload.content_ta,
        structured_sections=payload.structured_sections,
        change_description=payload.change_description,
        is_downloadable=payload.is_downloadable,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=StudyMaterialDetailRead.model_validate(mat))


@router.post("/study-materials/{material_id}/generate", response_model=ApiResponse[StudyMaterialVersionRead])
async def admin_generate_study_material_draft(
    material_id: uuid.UUID,
    payload: StudyMaterialGenerateRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialVersionRead]:
    ver = await StudyMaterialService(session).generate_ai_draft(
        material_id=material_id,
        mode=payload.mode,
        language=payload.language,
        difficulty_level=payload.difficulty_level,
        preferred_length=payload.preferred_length,
        exam_category_id=payload.exam_category_id,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=StudyMaterialVersionRead.model_validate(ver))


@router.post("/study-materials/{material_id}/submit-review", response_model=ApiResponse[StudyMaterialDetailRead])
async def admin_submit_study_material_review(
    material_id: uuid.UUID,
    payload: MaterialWorkflowActionRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialDetailRead]:
    mat = await StudyMaterialService(session).transition_workflow(
        material_id=material_id,
        action="SUBMIT_REVIEW",
        notes=payload.notes if payload else None,
        coverage_verified=None,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=StudyMaterialDetailRead.model_validate(mat))


@router.post("/study-materials/{material_id}/approve", response_model=ApiResponse[StudyMaterialDetailRead])
async def admin_approve_study_material(
    material_id: uuid.UUID,
    payload: MaterialWorkflowActionRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.REVIEW_AI_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialDetailRead]:
    mat = await StudyMaterialService(session).transition_workflow(
        material_id=material_id,
        action="APPROVE",
        notes=payload.notes if payload else None,
        coverage_verified=payload.coverage_verified if payload else None,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=StudyMaterialDetailRead.model_validate(mat))


@router.post("/study-materials/{material_id}/reject", response_model=ApiResponse[StudyMaterialDetailRead])
async def admin_reject_study_material(
    material_id: uuid.UUID,
    payload: MaterialWorkflowActionRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.REVIEW_AI_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialDetailRead]:
    mat = await StudyMaterialService(session).transition_workflow(
        material_id=material_id,
        action="REJECT",
        notes=payload.notes,
        coverage_verified=False,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=StudyMaterialDetailRead.model_validate(mat))


@router.post("/study-materials/{material_id}/publish", response_model=ApiResponse[StudyMaterialDetailRead])
async def admin_publish_study_material(
    material_id: uuid.UUID,
    payload: MaterialWorkflowActionRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialDetailRead]:
    mat = await StudyMaterialService(session).transition_workflow(
        material_id=material_id,
        action="PUBLISH",
        notes=payload.notes if payload else None,
        coverage_verified=payload.coverage_verified if payload else None,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=StudyMaterialDetailRead.model_validate(mat))


@router.post("/study-materials/{material_id}/archive", response_model=ApiResponse[StudyMaterialDetailRead])
async def admin_archive_study_material(
    material_id: uuid.UUID,
    payload: MaterialWorkflowActionRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialDetailRead]:
    mat = await StudyMaterialService(session).transition_workflow(
        material_id=material_id,
        action="ARCHIVE",
        notes=payload.notes if payload else None,
        coverage_verified=None,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=StudyMaterialDetailRead.model_validate(mat))


@router.post("/study-materials/{material_id}/restore", response_model=ApiResponse[StudyMaterialDetailRead])
async def admin_restore_study_material_version(
    material_id: uuid.UUID,
    payload: MaterialRestoreRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[StudyMaterialDetailRead]:
    mat = await StudyMaterialService(session).restore_version(
        material_id=material_id,
        version_id=payload.version_id,
        change_description=payload.change_description,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=StudyMaterialDetailRead.model_validate(mat))


@router.get("/study-materials/{material_id}/versions", response_model=ApiResponse[list[StudyMaterialVersionRead]])
async def admin_list_study_material_versions(
    material_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[StudyMaterialVersionRead]]:
    mat = await StudyMaterialService(session).get_hydrated(material_id)
    return ApiResponse(data=[StudyMaterialVersionRead.model_validate(v) for v in mat.versions])


# --- Admin Previous Year Papers, Questions, Answer Keys & Explanations ---
@router.get("/previous-papers", response_model=ApiResponse[PaginatedData[PreviousYearPaperRead]])
async def admin_list_previous_papers(
    exam_category_id: uuid.UUID | None = Query(default=None),
    publication_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_PYQ)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PaginatedData[PreviousYearPaperRead]]:
    stmt = select(PreviousYearPaper)
    count_stmt = select(func.count(PreviousYearPaper.id))
    if exam_category_id:
        stmt = stmt.where(PreviousYearPaper.exam_category_id == exam_category_id)
        count_stmt = count_stmt.where(PreviousYearPaper.exam_category_id == exam_category_id)
    if publication_status:
        stmt = stmt.where(PreviousYearPaper.publication_status == publication_status)
        count_stmt = count_stmt.where(PreviousYearPaper.publication_status == publication_status)

    items = list(
        (
            await session.execute(
                stmt.order_by(PreviousYearPaper.examination_year.desc().nullslast(), PreviousYearPaper.created_at.desc())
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


@router.post("/previous-papers/import", response_model=ApiResponse[PreviousYearPaperRead], status_code=status.HTTP_201_CREATED)
async def admin_import_pyq_paper(
    payload: PYQPaperImportRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_PYQ)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PreviousYearPaperRead]:
    paper = await PYQService(session).create_or_import_paper(
        exam_category_id=payload.exam_category_id,
        exam_stage_id=payload.exam_stage_id,
        exam_paper_id=payload.exam_paper_id,
        syllabus_version_id=payload.syllabus_version_id,
        title=payload.title,
        title_ta=payload.title_ta,
        examination_year=payload.examination_year,
        examination_date=payload.examination_date,
        notification_number=payload.notification_number,
        paper_code=payload.paper_code,
        paper_type=payload.paper_type,
        language=payload.language,
        question_count=payload.question_count,
        total_marks=payload.total_marks,
        duration_minutes=payload.duration_minutes,
        source_url=payload.source_url,
        source_document_id=payload.source_document_id,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=PreviousYearPaperRead.model_validate(paper))


@router.post("/previous-papers/upload", response_model=ApiResponse[PreviousYearPaperRead], status_code=status.HTTP_201_CREATED)
async def admin_upload_pyq_paper(
    file: UploadFile = File(...),
    exam_category_id: uuid.UUID = Form(...),
    title: str = Form(...),
    examination_year: int | None = Form(None),
    paper_code: str | None = Form(None),
    paper_type: str = Form("OBJECTIVE"),
    language: str = Form("both"),
    question_count: int | None = Form(None),
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_PYQ)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PreviousYearPaperRead]:
    raw = await file.read()
    paper = await PYQService(session).upload_paper_document(
        filename=file.filename or "paper.pdf",
        content=raw,
        exam_category_id=exam_category_id,
        title=title,
        examination_year=examination_year,
        paper_code=paper_code,
        paper_type=paper_type,
        language=language,
        question_count=question_count,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=PreviousYearPaperRead.model_validate(paper))


@router.patch("/previous-papers/{paper_id}", response_model=ApiResponse[PreviousYearPaperRead])
async def admin_update_pyq_paper(
    paper_id: uuid.UUID,
    payload: PYQPaperUpdateRequest,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_PYQ)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PreviousYearPaperRead]:
    paper = await PYQService(session).get_hydrated_paper(paper_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(paper, k, v)
    await session.commit()
    await session.refresh(paper)
    return ApiResponse(data=PreviousYearPaperRead.model_validate(paper))


@router.post("/previous-papers/{paper_id}/extract", response_model=ApiResponse[dict])
async def admin_extract_pyq_questions(
    paper_id: uuid.UUID,
    use_gemini_fallback: bool = Query(default=True),
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_PYQ)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    res = await PYQService(session).extract_questions(
        paper_id=paper_id, use_gemini_fallback=use_gemini_fallback, actor_id=ctx.user.id
    )
    return ApiResponse(data=res)


@router.post("/previous-papers/{paper_id}/questions", response_model=ApiResponse[PYQQuestionRead], status_code=status.HTTP_201_CREATED)
async def admin_add_pyq_manual_question(
    paper_id: uuid.UUID,
    payload: PYQManualQuestionCreate,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_PYQ)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PYQQuestionRead]:
    q = await PYQService(session).add_manual_question(
        paper_id=paper_id,
        original_question_number=payload.original_question_number,
        question_type=payload.question_type,
        question_text_en=payload.question_text_en,
        question_text_ta=payload.question_text_ta,
        subject_id=payload.subject_id,
        unit_id=payload.unit_id,
        topic_id=payload.topic_id,
        options=payload.options,
        marks=payload.marks,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=PYQQuestionRead.model_validate(q))


@router.get("/previous-papers/{paper_id}/questions", response_model=ApiResponse[list[PYQQuestionRead]])
async def admin_list_pyq_questions(
    paper_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_PYQ)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[PYQQuestionRead]]:
    paper = await PYQService(session).get_hydrated_paper(paper_id)
    return ApiResponse(data=[PYQQuestionRead.model_validate(q) for q in paper.questions])


@router.post("/previous-papers/{paper_id}/answer-keys", response_model=ApiResponse[OfficialAnswerKeyRead], status_code=status.HTTP_201_CREATED)
async def admin_upsert_answer_key(
    paper_id: uuid.UUID,
    payload: OfficialAnswerKeyCreateRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_PYQ)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[OfficialAnswerKeyRead]:
    ak = await PYQService(session).upsert_answer_key(
        paper_id=paper_id,
        answer_key_type=payload.answer_key_type,
        paper_code_reference=payload.paper_code_reference,
        source_url=payload.source_url,
        publication_date=payload.publication_date,
        scoring_instructions=payload.scoring_instructions,
        items=[i.model_dump() for i in payload.items],
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=OfficialAnswerKeyRead.model_validate(ak))


@router.post("/previous-papers/{paper_id}/generate-explanations", response_model=ApiResponse[dict])
async def admin_generate_pyq_explanations(
    paper_id: uuid.UUID,
    payload: GenerateExplanationsRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_PYQ)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    res = await PYQService(session).generate_explanations(
        paper_id=paper_id,
        question_ids=payload.question_ids if payload else None,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=res)


@router.post("/previous-explanations/{explanation_id}/publish", response_model=ApiResponse[dict])
async def admin_publish_question_explanation(
    explanation_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    exp = (
        await session.execute(
            select(QuestionExplanation).where(QuestionExplanation.id == explanation_id)
        )
    ).scalar_one_or_none()
    if exp is None:
        raise NotFoundError("Question explanation not found.")
    exp.verification_status = "VERIFIED"
    exp.publication_status = "PUBLISHED"
    exp.reviewed_by = ctx.user.id
    await session.commit()
    return ApiResponse(data={"id": str(exp.id), "publication_status": exp.publication_status})


@router.post("/previous-papers/{paper_id}/publish", response_model=ApiResponse[PreviousYearPaperRead])
async def admin_publish_pyq_paper(
    paper_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PreviousYearPaperRead]:
    paper = await PYQService(session).publish_paper(paper_id=paper_id, actor_id=ctx.user.id)
    return ApiResponse(data=PreviousYearPaperRead.model_validate(paper))


# --- Admin Flashcard Decks ---
@router.get("/flashcards/decks", response_model=ApiResponse[list[FlashcardDeckRead]])
async def admin_list_flashcard_decks(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[FlashcardDeckRead]]:
    decks = list(
        (
            await session.execute(
                select(FlashcardDeck)
                .options(selectinload(FlashcardDeck.cards))
                .order_by(FlashcardDeck.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[FlashcardDeckRead.model_validate(d) for d in decks])


@router.post("/flashcards/decks", response_model=ApiResponse[FlashcardDeckRead], status_code=status.HTTP_201_CREATED)
async def admin_create_flashcard_deck(
    payload: FlashcardDeckCreate,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[FlashcardDeckRead]:
    deck = await StudentLearningService(session).create_flashcard_deck(
        title=payload.title,
        title_ta=payload.title_ta,
        category=payload.category,
        exam_category_id=payload.exam_category_id,
        subject_id=payload.subject_id,
        topic_id=payload.topic_id,
        language=payload.language,
        cards=payload.cards,
        actor_id=ctx.user.id,
        publish_immediately=False,
    )
    return ApiResponse(data=FlashcardDeckRead.model_validate(deck))


@router.post("/flashcards/decks/{deck_id}/publish", response_model=ApiResponse[FlashcardDeckRead])
async def admin_publish_flashcard_deck(
    deck_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[FlashcardDeckRead]:
    deck = (
        await session.execute(
            select(FlashcardDeck)
            .options(selectinload(FlashcardDeck.cards))
            .where(FlashcardDeck.id == deck_id)
        )
    ).scalar_one_or_none()
    if deck is None:
        raise NotFoundError("Flashcard deck not found.")
    deck.verification_status = "VERIFIED"
    deck.publication_status = "PUBLISHED"
    for c in deck.cards:
        c.verification_status = "VERIFIED"
    await session.commit()
    return ApiResponse(data=FlashcardDeckRead.model_validate(deck))


# --- Bulk AI Generation Jobs ---
@router.post("/content-generation/jobs", response_model=ApiResponse[BulkGenerationJobRead], status_code=status.HTTP_201_CREATED)
async def admin_create_bulk_generation_job(
    payload: BulkGenerationJobCreate,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[BulkGenerationJobRead]:
    cfg = {
        "topic_ids": [str(t) for t in payload.topic_ids],
        "content_type": payload.content_type,
        "mode": payload.mode,
        "language": payload.language,
        "difficulty_level": payload.difficulty_level,
        "preferred_length": payload.preferred_length,
        "exam_category_id": str(payload.exam_category_id) if payload.exam_category_id else None,
    }
    job = ContentGenerationJob(
        created_by=ctx.user.id,
        generation_type=payload.generation_type,
        generation_configuration=cfg,
        total_items=len(payload.topic_ids),
        status="QUEUED",
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)

    if not _enqueue_bulk_or_inline(job.id):
        job = await StudentLearningService(session).run_bulk_generation_job(job_id=job.id)
    return ApiResponse(data=BulkGenerationJobRead.model_validate(job))


@router.get("/content-generation/jobs", response_model=ApiResponse[list[BulkGenerationJobRead]])
async def admin_list_bulk_generation_jobs(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[BulkGenerationJobRead]]:
    jobs = list(
        (
            await session.execute(
                select(ContentGenerationJob).order_by(ContentGenerationJob.created_at.desc()).limit(50)
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[BulkGenerationJobRead.model_validate(j) for j in jobs])


@router.get("/content-generation/jobs/{job_id}", response_model=ApiResponse[BulkGenerationJobRead])
async def admin_get_bulk_generation_job(
    job_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[BulkGenerationJobRead]:
    job = (
        await session.execute(
            select(ContentGenerationJob).where(ContentGenerationJob.id == job_id)
        )
    ).scalar_one_or_none()
    if job is None:
        raise NotFoundError("Content generation job not found.")
    return ApiResponse(data=BulkGenerationJobRead.model_validate(job))


@router.post("/content-generation/jobs/{job_id}/retry", response_model=ApiResponse[BulkGenerationJobRead])
async def admin_retry_bulk_generation_job(
    job_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[BulkGenerationJobRead]:
    job = (
        await session.execute(
            select(ContentGenerationJob).where(ContentGenerationJob.id == job_id)
        )
    ).scalar_one_or_none()
    if job is None:
        raise NotFoundError("Content generation job not found.")
    job.cancel_requested = False
    job.status = "QUEUED"
    await session.commit()
    job = await StudentLearningService(session).run_bulk_generation_job(job_id=job.id)
    return ApiResponse(data=BulkGenerationJobRead.model_validate(job))


@router.post("/content-generation/jobs/{job_id}/cancel", response_model=ApiResponse[BulkGenerationJobRead])
async def admin_cancel_bulk_generation_job(
    job_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[BulkGenerationJobRead]:
    job = (
        await session.execute(
            select(ContentGenerationJob).where(ContentGenerationJob.id == job_id)
        )
    ).scalar_one_or_none()
    if job is None:
        raise NotFoundError("Content generation job not found.")
    job.cancel_requested = True
    if job.status == "QUEUED":
        job.status = "CANCELLED"
    await session.commit()
    await session.refresh(job)
    return ApiResponse(data=BulkGenerationJobRead.model_validate(job))


# --- Admin Content Analytics, Syllabus Coverage & Student Feedback ---
@router.get("/content/dashboard", response_model=ApiResponse[dict])
async def admin_get_content_dashboard(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    data = await StudentLearningService(session).get_admin_content_dashboard()
    return ApiResponse(data=data)


@router.get("/content/coverage", response_model=ApiResponse[list[dict]])
async def admin_get_syllabus_coverage(
    exam_category_id: uuid.UUID | None = Query(default=None),
    subject_id: uuid.UUID | None = Query(default=None),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    rows = await StudentLearningService(session).compute_syllabus_coverage(
        exam_category_id=exam_category_id, subject_id=subject_id
    )
    return ApiResponse(data=rows)


@router.get("/content/feedback", response_model=ApiResponse[list[ContentFeedbackRead]])
async def admin_list_content_feedback(
    status_filter: str | None = Query(default=None, alias="status"),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ContentFeedbackRead]]:
    stmt = select(ContentFeedback)
    if status_filter:
        stmt = stmt.where(ContentFeedback.resolution_status == status_filter)
    rows = list((await session.execute(stmt.order_by(ContentFeedback.created_at.desc()))).scalars().all())
    return ApiResponse(data=[ContentFeedbackRead.model_validate(r) for r in rows])


@router.post("/content/feedback/{feedback_id}/resolve", response_model=ApiResponse[ContentFeedbackRead])
async def admin_resolve_content_feedback(
    feedback_id: uuid.UUID,
    payload: ContentFeedbackResolve,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.REVIEW_AI_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ContentFeedbackRead]:
    fb = await StudentLearningService(session).resolve_feedback(
        feedback_id=feedback_id,
        resolution_status=payload.resolution_status,
        resolution_notes=payload.resolution_notes,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=ContentFeedbackRead.model_validate(fb))

