"""Admin Examination Catalog, Syllabus Version, Pattern, and Hierarchy CRUD endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import AuthContext, require_permissions
from app.core.exceptions import ConflictError, NotFoundError
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.rbac import PermissionKey
from app.models.syllabus import (
    ExamCategory,
    ExamPaper,
    ExamPost,
    ExamStage,
    Subject,
    Subtopic,
    SyllabusContentMapping,
    SyllabusVersion,
    Topic,
    Unit,
)
from app.schemas.common import ApiResponse
from app.schemas.knowledge import (
    ExamCategoryCreate,
    ExamCategoryRead,
    ExamCategoryUpdate,
    ExamPaperCreate,
    ExamPaperRead,
    ExamPostCreate,
    ExamPostRead,
    ExamStageCreate,
    ExamStageRead,
    SubjectCreate,
    SubjectRead,
    SubtopicCreate,
    SubtopicRead,
    SyllabusMappingCreate,
    SyllabusMappingRead,
    SyllabusVersionCreate,
    SyllabusVersionSummary,
    SyllabusVersionUpdate,
    TopicCreate,
    TopicRead,
    UnitCreate,
    UnitRead,
)
from app.services.syllabus_service import SyllabusService

router = APIRouter(prefix="/admin", tags=["Admin Examination & Syllabus Management"])


# --- Exam Categories & Posts ---
@router.get("/exams", response_model=ApiResponse[list[ExamCategoryRead]])
async def admin_list_exams(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ExamCategoryRead]]:
    stmt = (
        select(ExamCategory)
        .options(selectinload(ExamCategory.posts))
        .order_by(ExamCategory.code.asc())
    )
    items = list((await session.execute(stmt)).scalars().all())
    return ApiResponse(data=[ExamCategoryRead.model_validate(i) for i in items])


@router.post("/exams", response_model=ApiResponse[ExamCategoryRead], status_code=status.HTTP_201_CREATED)
async def admin_create_exam(
    payload: ExamCategoryCreate,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ExamCategoryRead]:
    code = payload.code.strip().upper()
    existing = (
        await session.execute(select(ExamCategory).where(ExamCategory.code == code))
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("An examination category with this code already exists.")

    exam = ExamCategory(
        code=code,
        name_en=payload.name_en.strip(),
        name_ta=payload.name_ta.strip(),
        classification=payload.classification.strip(),
        description_en=payload.description_en,
        description_ta=payload.description_ta,
        applicable_posts_summary=payload.applicable_posts_summary,
        eligibility_summary=payload.eligibility_summary,
        educational_qualification=payload.educational_qualification,
        age_criteria=payload.age_criteria,
        official_source_url=payload.official_source_url,
        status=payload.status,
    )
    session.add(exam)
    session.add(
        AuditLog(
            actor_user_id=ctx.user.id,
            action="EXAM_CATEGORY_CREATED",
            resource_type="exam_category",
            resource_id=code,
        )
    )
    await session.commit()
    hydrated = (
        await session.execute(
            select(ExamCategory)
            .options(selectinload(ExamCategory.posts))
            .where(ExamCategory.id == exam.id)
        )
    ).scalar_one()
    return ApiResponse(data=ExamCategoryRead.model_validate(hydrated))


@router.patch("/exams/{exam_id}", response_model=ApiResponse[ExamCategoryRead])
async def admin_update_exam(
    exam_id: uuid.UUID,
    payload: ExamCategoryUpdate,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ExamCategoryRead]:
    exam = (
        await session.execute(
            select(ExamCategory)
            .options(selectinload(ExamCategory.posts))
            .where(ExamCategory.id == exam_id)
        )
    ).scalar_one_or_none()
    if exam is None:
        raise NotFoundError("Examination category not found.")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(exam, field, val)

    session.add(
        AuditLog(
            actor_user_id=ctx.user.id,
            action="EXAM_CATEGORY_UPDATED",
            resource_type="exam_category",
            resource_id=str(exam.id),
        )
    )
    await session.commit()
    await session.refresh(exam)
    return ApiResponse(data=ExamCategoryRead.model_validate(exam))


@router.post("/exams/{exam_id}/archive", response_model=ApiResponse[ExamCategoryRead])
async def admin_archive_exam(
    exam_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ExamCategoryRead]:
    exam = (
        await session.execute(
            select(ExamCategory)
            .options(selectinload(ExamCategory.posts))
            .where(ExamCategory.id == exam_id)
        )
    ).scalar_one_or_none()
    if exam is None:
        raise NotFoundError("Examination category not found.")
    exam.status = "ARCHIVED"
    session.add(
        AuditLog(
            actor_user_id=ctx.user.id,
            action="EXAM_CATEGORY_ARCHIVED",
            resource_type="exam_category",
            resource_id=str(exam.id),
        )
    )
    await session.commit()
    return ApiResponse(data=ExamCategoryRead.model_validate(exam))


@router.post("/exams/{exam_id}/posts", response_model=ApiResponse[ExamPostRead], status_code=status.HTTP_201_CREATED)
async def admin_add_exam_post(
    exam_id: uuid.UUID,
    payload: ExamPostCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ExamPostRead]:
    post = ExamPost(
        exam_category_id=exam_id,
        post_name_en=payload.post_name_en.strip(),
        post_name_ta=payload.post_name_ta.strip(),
        notification_reference=payload.notification_reference,
        description=payload.description,
    )
    session.add(post)
    await session.commit()
    await session.refresh(post)
    return ApiResponse(data=ExamPostRead.model_validate(post))


# --- Syllabus Versions & Comparison ---
@router.get("/syllabus/versions", response_model=ApiResponse[list[SyllabusVersionSummary]])
async def admin_list_syllabus_versions(
    exam_category_id: uuid.UUID | None = Query(default=None),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[SyllabusVersionSummary]]:
    stmt = select(SyllabusVersion)
    if exam_category_id is not None:
        stmt = stmt.where(SyllabusVersion.exam_category_id == exam_category_id)
    stmt = stmt.order_by(SyllabusVersion.created_at.desc())
    items = list((await session.execute(stmt)).scalars().all())
    return ApiResponse(data=[SyllabusVersionSummary.model_validate(i) for i in items])


@router.post("/syllabus/versions", response_model=ApiResponse[SyllabusVersionSummary], status_code=status.HTTP_201_CREATED)
async def admin_create_syllabus_version(
    payload: SyllabusVersionCreate,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SyllabusVersionSummary]:
    ver = SyllabusVersion(
        exam_category_id=payload.exam_category_id,
        version_number=payload.version_number.strip(),
        title_en=payload.title_en.strip(),
        title_ta=payload.title_ta.strip(),
        notification_reference=payload.notification_reference,
        official_publication_date=payload.official_publication_date,
        effective_date=payload.effective_date,
        applicable_year=payload.applicable_year,
        source_document_id=payload.source_document_id,
        source_url=payload.source_url,
        supersedes_version_id=payload.supersedes_version_id,
        status="DRAFT",
        verification_status="PENDING_REVIEW",
        created_by=ctx.user.id,
    )
    session.add(ver)
    await session.commit()
    await session.refresh(ver)
    return ApiResponse(data=SyllabusVersionSummary.model_validate(ver))


@router.get("/syllabus/versions/compare", response_model=ApiResponse[dict])
async def admin_compare_syllabus_versions(
    base_version_id: uuid.UUID = Query(...),
    target_version_id: uuid.UUID = Query(...),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    diff = await SyllabusService(session).compare_versions(
        base_version_id=base_version_id, target_version_id=target_version_id
    )
    return ApiResponse(data=diff)


@router.get("/syllabus/versions/{version_id}", response_model=ApiResponse[dict])
async def admin_get_syllabus_version(
    version_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    ver = await SyllabusService(session).get_hydrated_version(version_id)
    return ApiResponse(
        data={
            "version": SyllabusVersionSummary.model_validate(ver).model_dump(mode="json"),
            "stages": [ExamStageRead.model_validate(s).model_dump(mode="json") for s in ver.stages],
            "mappings": [
                SyllabusMappingRead.model_validate(m).model_dump(mode="json")
                for m in ver.mappings
            ],
        }
    )


@router.patch("/syllabus/versions/{version_id}", response_model=ApiResponse[SyllabusVersionSummary])
async def admin_update_syllabus_version(
    version_id: uuid.UUID,
    payload: SyllabusVersionUpdate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SyllabusVersionSummary]:
    svc = SyllabusService(session)
    ver = await svc.get_hydrated_version(version_id)
    svc._assert_mutable_version(ver)

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(ver, field, val)
    await session.commit()
    await session.refresh(ver)
    return ApiResponse(data=SyllabusVersionSummary.model_validate(ver))


@router.post("/syllabus/versions/{version_id}/review", response_model=ApiResponse[SyllabusVersionSummary])
async def admin_review_syllabus_version(
    version_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.REVIEW_AI_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SyllabusVersionSummary]:
    ver = await SyllabusService(session).get_hydrated_version(version_id)
    ver.verification_status = "VERIFIED"
    if ver.status == "DRAFT":
        ver.status = "VERIFIED"
    ver.verified_by = ctx.user.id
    await session.commit()
    await session.refresh(ver)
    return ApiResponse(data=SyllabusVersionSummary.model_validate(ver))


@router.post("/syllabus/versions/{version_id}/publish", response_model=ApiResponse[SyllabusVersionSummary])
async def admin_publish_syllabus_version(
    version_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SyllabusVersionSummary]:
    published = await SyllabusService(session).publish_version(
        version_id=version_id, actor_id=ctx.user.id
    )
    return ApiResponse(data=SyllabusVersionSummary.model_validate(published))


# --- Stages, Papers, Subjects, Units, Topics, Subtopics, Mappings ---
@router.post("/syllabus/versions/{version_id}/stages", response_model=ApiResponse[ExamStageRead], status_code=status.HTTP_201_CREATED)
async def admin_create_stage(
    version_id: uuid.UUID,
    payload: ExamStageCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ExamStageRead]:
    svc = SyllabusService(session)
    ver = await svc.get_hydrated_version(version_id)
    svc._assert_mutable_version(ver)

    stage = ExamStage(
        syllabus_version_id=version_id,
        stage_type=payload.stage_type,
        name_en=payload.name_en.strip(),
        name_ta=payload.name_ta.strip(),
        stage_order=payload.stage_order,
        description=payload.description,
    )
    session.add(stage)
    await session.commit()
    hydrated = (
        await session.execute(
            select(ExamStage).options(selectinload(ExamStage.papers)).where(ExamStage.id == stage.id)
        )
    ).scalar_one()
    return ApiResponse(data=ExamStageRead.model_validate(hydrated))


@router.post("/syllabus/stages/{stage_id}/papers", response_model=ApiResponse[ExamPaperRead], status_code=status.HTTP_201_CREATED)
async def admin_create_paper(
    stage_id: uuid.UUID,
    payload: ExamPaperCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ExamPaperRead]:
    stage = (await session.execute(select(ExamStage).where(ExamStage.id == stage_id))).scalar_one_or_none()
    if stage is None:
        raise NotFoundError("Examination stage not found.")
    svc = SyllabusService(session)
    ver = await svc.get_hydrated_version(stage.syllabus_version_id)
    svc._assert_mutable_version(ver)

    paper = ExamPaper(exam_stage_id=stage_id, **payload.model_dump())
    session.add(paper)
    await session.commit()
    await session.refresh(paper)
    return ApiResponse(data=ExamPaperRead.model_validate(paper))


@router.get("/subjects", response_model=ApiResponse[list[SubjectRead]])
async def admin_list_subjects(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[SubjectRead]]:
    stmt = (
        select(Subject)
        .options(
            selectinload(Subject.units).selectinload(Unit.topics).selectinload(Topic.subtopics)
        )
        .order_by(Subject.name_en.asc())
    )
    items = list((await session.execute(stmt)).scalars().all())
    return ApiResponse(data=[SubjectRead.model_validate(s) for s in items])


@router.post("/subjects", response_model=ApiResponse[SubjectRead], status_code=status.HTTP_201_CREATED)
async def admin_create_subject(
    payload: SubjectCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SubjectRead]:
    code = payload.subject_code.strip().upper()
    existing = (
        await session.execute(select(Subject).where(Subject.subject_code == code))
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("Subject code already exists.")
    subj = Subject(
        subject_code=code,
        name_en=payload.name_en.strip(),
        name_ta=payload.name_ta.strip(),
        description_en=payload.description_en,
        description_ta=payload.description_ta,
    )
    session.add(subj)
    await session.commit()
    hydrated = (
        await session.execute(
            select(Subject)
            .options(selectinload(Subject.units).selectinload(Unit.topics).selectinload(Topic.subtopics))
            .where(Subject.id == subj.id)
        )
    ).scalar_one()
    return ApiResponse(data=SubjectRead.model_validate(hydrated))


@router.post("/subjects/{subject_id}/units", response_model=ApiResponse[UnitRead], status_code=status.HTTP_201_CREATED)
async def admin_create_unit(
    subject_id: uuid.UUID,
    payload: UnitCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[UnitRead]:
    unit = Unit(
        subject_id=subject_id,
        unit_number=payload.unit_number,
        title_en=payload.title_en.strip(),
        title_ta=payload.title_ta.strip(),
        description_en=payload.description_en,
        description_ta=payload.description_ta,
    )
    session.add(unit)
    await session.commit()
    hydrated = (
        await session.execute(
            select(Unit).options(selectinload(Unit.topics).selectinload(Topic.subtopics)).where(Unit.id == unit.id)
        )
    ).scalar_one()
    return ApiResponse(data=UnitRead.model_validate(hydrated))


@router.post("/units/{unit_id}/topics", response_model=ApiResponse[TopicRead], status_code=status.HTTP_201_CREATED)
async def admin_create_topic(
    unit_id: uuid.UUID,
    payload: TopicCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[TopicRead]:
    topic = Topic(
        unit_id=unit_id,
        title_en=payload.title_en.strip(),
        title_ta=payload.title_ta.strip(),
        description_en=payload.description_en,
        description_ta=payload.description_ta,
        display_order=payload.display_order,
    )
    session.add(topic)
    await session.commit()
    hydrated = (
        await session.execute(
            select(Topic).options(selectinload(Topic.subtopics)).where(Topic.id == topic.id)
        )
    ).scalar_one()
    return ApiResponse(data=TopicRead.model_validate(hydrated))


@router.post("/topics/{topic_id}/subtopics", response_model=ApiResponse[SubtopicRead], status_code=status.HTTP_201_CREATED)
async def admin_create_subtopic(
    topic_id: uuid.UUID,
    payload: SubtopicCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SubtopicRead]:
    sub = Subtopic(
        topic_id=topic_id,
        title_en=payload.title_en.strip(),
        title_ta=payload.title_ta.strip(),
        description_en=payload.description_en,
        description_ta=payload.description_ta,
        display_order=payload.display_order,
    )
    session.add(sub)
    await session.commit()
    await session.refresh(sub)
    return ApiResponse(data=SubtopicRead.model_validate(sub))


@router.post("/syllabus/versions/{version_id}/mappings", response_model=ApiResponse[SyllabusMappingRead], status_code=status.HTTP_201_CREATED)
async def admin_create_syllabus_mapping(
    version_id: uuid.UUID,
    payload: SyllabusMappingCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SyllabusMappingRead]:
    svc = SyllabusService(session)
    ver = await svc.get_hydrated_version(version_id)
    svc._assert_mutable_version(ver)

    snap_en = payload.snapshot_title_en
    snap_ta = payload.snapshot_title_ta
    if payload.topic_id and not snap_en:
        tp = (await session.execute(select(Topic).where(Topic.id == payload.topic_id))).scalar_one_or_none()
        if tp:
            snap_en = tp.title_en
            snap_ta = snap_ta or tp.title_ta

    mapping = SyllabusContentMapping(
        syllabus_version_id=version_id,
        exam_paper_id=payload.exam_paper_id,
        subject_id=payload.subject_id,
        unit_id=payload.unit_id,
        topic_id=payload.topic_id,
        subtopic_id=payload.subtopic_id,
        indicative_question_count=payload.indicative_question_count,
        is_mandatory_rule=payload.is_mandatory_rule,
        coverage_notes_en=payload.coverage_notes_en,
        coverage_notes_ta=payload.coverage_notes_ta,
        snapshot_title_en=snap_en,
        snapshot_title_ta=snap_ta,
        source_document_id=payload.source_document_id,
        source_page_number=payload.source_page_number,
        display_order=payload.display_order,
    )
    session.add(mapping)
    await session.commit()
    await session.refresh(mapping)
    return ApiResponse(data=SyllabusMappingRead.model_validate(mapping))
