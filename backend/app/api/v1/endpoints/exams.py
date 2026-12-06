"""Student Examination Catalog and Published Syllabus Explorer endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import AuthContext, get_approved_verified_user
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.knowledge import ContentReviewStatus, DocumentTopicMapping, SourceDocument
from app.models.syllabus import (
    ExamCategory,
    ExamStage,
    Subject,
    SyllabusContentMapping,
    SyllabusVersion,
    Topic,
    Unit,
)
from app.schemas.common import ApiResponse
from app.schemas.knowledge import (
    ExamCategoryRead,
    ExamStageRead,
    SourceDocumentRead,
    SubjectRead,
    SyllabusVersionSummary,
    TopicRead,
    UnitRead,
)

router = APIRouter(tags=["Student Examination & Syllabus Catalog"])


@router.get("/exams", response_model=ApiResponse[list[ExamCategoryRead]])
async def list_published_exams(
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ExamCategoryRead]]:
    """List published TNPSC examination categories for approved & verified students."""
    stmt = (
        select(ExamCategory)
        .options(selectinload(ExamCategory.posts))
        .where(ExamCategory.status == "PUBLISHED")
        .order_by(ExamCategory.code.asc())
    )
    items = list((await session.execute(stmt)).scalars().all())
    return ApiResponse(data=[ExamCategoryRead.model_validate(i) for i in items])


@router.get("/exams/{exam_id}", response_model=ApiResponse[ExamCategoryRead])
async def get_published_exam(
    exam_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ExamCategoryRead]:
    stmt = (
        select(ExamCategory)
        .options(selectinload(ExamCategory.posts))
        .where(ExamCategory.id == exam_id, ExamCategory.status == "PUBLISHED")
    )
    exam = (await session.execute(stmt)).scalar_one_or_none()
    if exam is None:
        raise NotFoundError("Examination category not found.")
    return ApiResponse(data=ExamCategoryRead.model_validate(exam))


@router.get("/exams/{exam_id}/syllabus/versions", response_model=ApiResponse[list[SyllabusVersionSummary]])
async def list_exam_syllabus_versions(
    exam_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[SyllabusVersionSummary]]:
    """List applicable published and historical superseded syllabus versions."""
    stmt = (
        select(SyllabusVersion)
        .where(
            SyllabusVersion.exam_category_id == exam_id,
            SyllabusVersion.status.in_(["PUBLISHED", "SUPERSEDED"]),
        )
        .order_by(SyllabusVersion.applicable_year.desc(), SyllabusVersion.created_at.desc())
    )
    rows = list((await session.execute(stmt)).scalars().all())
    return ApiResponse(data=[SyllabusVersionSummary.model_validate(r) for r in rows])


@router.get("/exams/{exam_id}/syllabus", response_model=ApiResponse[dict])
async def get_exam_syllabus(
    exam_id: uuid.UUID,
    version_id: uuid.UUID | None = Query(default=None),
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    """Return applicable published (or selected historical) hierarchical syllabus."""
    stmt = (
        select(SyllabusVersion)
        .options(
            selectinload(SyllabusVersion.stages).selectinload(ExamStage.papers),
            selectinload(SyllabusVersion.mappings).selectinload(SyllabusContentMapping.subject),
            selectinload(SyllabusVersion.mappings).selectinload(SyllabusContentMapping.unit),
            selectinload(SyllabusVersion.mappings).selectinload(SyllabusContentMapping.topic).selectinload(Topic.subtopics),
            selectinload(SyllabusVersion.mappings).selectinload(SyllabusContentMapping.subtopic),
        )
        .where(
            SyllabusVersion.exam_category_id == exam_id,
            SyllabusVersion.status.in_(["PUBLISHED", "SUPERSEDED"]),
        )
    )
    if version_id is not None:
        stmt = stmt.where(SyllabusVersion.id == version_id)
    else:
        stmt = stmt.order_by(
            (SyllabusVersion.status == "PUBLISHED").desc(),
            SyllabusVersion.published_at.desc(),
            SyllabusVersion.created_at.desc(),
        )

    ver = (await session.execute(stmt)).scalars().first()
    if ver is None:
        return ApiResponse(
            data={
                "version": None,
                "stages": [],
                "subjects": [],
            },
            message="No published syllabus version is available for this examination yet.",
        )

    # Assemble clean nested subject -> unit -> topic -> subtopic tree preserving snapshots
    subjects_map: dict[str, dict] = {}
    for m in sorted(ver.mappings, key=lambda x: x.display_order):
        sid = str(m.subject_id)
        if sid not in subjects_map:
            subjects_map[sid] = {
                "id": sid,
                "subject_code": m.subject.subject_code,
                "name_en": m.subject.name_en,
                "name_ta": m.subject.name_ta,
                "description_en": m.subject.description_en,
                "description_ta": m.subject.description_ta,
                "units": {},
            }
        if m.unit is not None:
            uid = str(m.unit.id)
            units_dict = subjects_map[sid]["units"]
            if uid not in units_dict:
                units_dict[uid] = {
                    "id": uid,
                    "unit_number": m.unit.unit_number,
                    "title_en": m.unit.title_en,
                    "title_ta": m.unit.title_ta,
                    "description_en": m.unit.description_en,
                    "description_ta": m.unit.description_ta,
                    "topics": {},
                }
            if m.topic is not None:
                tid = str(m.topic.id)
                topics_dict = units_dict[uid]["topics"]
                if tid not in topics_dict:
                    topics_dict[tid] = {
                        "id": tid,
                        "title_en": m.snapshot_title_en or m.topic.title_en,
                        "title_ta": m.snapshot_title_ta or m.topic.title_ta,
                        "description_en": m.topic.description_en,
                        "description_ta": m.topic.description_ta,
                        "indicative_question_count": m.indicative_question_count,
                        "source_page_number": m.source_page_number,
                        "subtopics": [
                            {
                                "id": str(st.id),
                                "title_en": st.title_en,
                                "title_ta": st.title_ta,
                            }
                            for st in m.topic.subtopics
                        ],
                    }

    subjects_list = []
    for s in subjects_map.values():
        units_list = []
        for u in sorted(s["units"].values(), key=lambda x: x["unit_number"]):
            u["topics"] = list(u["topics"].values())
            units_list.append(u)
        s["units"] = units_list
        subjects_list.append(s)

    return ApiResponse(
        data={
            "version": SyllabusVersionSummary.model_validate(ver).model_dump(mode="json"),
            "stages": [ExamStageRead.model_validate(st).model_dump(mode="json") for st in ver.stages],
            "subjects": subjects_list,
        }
    )


@router.get("/exams/{exam_id}/pattern", response_model=ApiResponse[list[ExamStageRead]])
async def get_exam_pattern(
    exam_id: uuid.UUID,
    version_id: uuid.UUID | None = Query(default=None),
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ExamStageRead]]:
    """Return configured stages and paper pattern rules for the applicable syllabus version."""
    stmt = (
        select(SyllabusVersion)
        .options(selectinload(SyllabusVersion.stages).selectinload(ExamStage.papers))
        .where(
            SyllabusVersion.exam_category_id == exam_id,
            SyllabusVersion.status.in_(["PUBLISHED", "SUPERSEDED"]),
        )
    )
    if version_id is not None:
        stmt = stmt.where(SyllabusVersion.id == version_id)
    else:
        stmt = stmt.order_by((SyllabusVersion.status == "PUBLISHED").desc(), SyllabusVersion.created_at.desc())

    ver = (await session.execute(stmt)).scalars().first()
    if ver is None:
        return ApiResponse(data=[])
    return ApiResponse(data=[ExamStageRead.model_validate(s) for s in ver.stages])


@router.get("/exams/{exam_id}/subjects", response_model=ApiResponse[list[SubjectRead]])
async def list_exam_subjects(
    exam_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[SubjectRead]]:
    ver = (
        await session.execute(
            select(SyllabusVersion)
            .where(
                SyllabusVersion.exam_category_id == exam_id,
                SyllabusVersion.status == "PUBLISHED",
            )
            .order_by(SyllabusVersion.created_at.desc())
        )
    ).scalars().first()
    if ver is None:
        return ApiResponse(data=[])

    subject_ids = list(
        (
            await session.execute(
                select(SyllabusContentMapping.subject_id)
                .where(SyllabusContentMapping.syllabus_version_id == ver.id)
                .distinct()
            )
        )
        .scalars()
        .all()
    )
    if not subject_ids:
        return ApiResponse(data=[])

    subjects = list(
        (
            await session.execute(
                select(Subject)
                .options(
                    selectinload(Subject.units)
                    .selectinload(Unit.topics)
                    .selectinload(Topic.subtopics)
                )
                .where(Subject.id.in_(subject_ids))
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[SubjectRead.model_validate(s) for s in subjects])


@router.get("/subjects/{subject_id}/units", response_model=ApiResponse[list[UnitRead]])
async def list_subject_units(
    subject_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[UnitRead]]:
    units = list(
        (
            await session.execute(
                select(Unit)
                .options(selectinload(Unit.topics).selectinload(Topic.subtopics))
                .where(Unit.subject_id == subject_id)
                .order_by(Unit.unit_number.asc())
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[UnitRead.model_validate(u) for u in units])


@router.get("/units/{unit_id}/topics", response_model=ApiResponse[list[TopicRead]])
async def list_unit_topics(
    unit_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[TopicRead]]:
    topics = list(
        (
            await session.execute(
                select(Topic)
                .options(selectinload(Topic.subtopics))
                .where(Topic.unit_id == unit_id)
                .order_by(Topic.display_order.asc())
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[TopicRead.model_validate(tp) for tp in topics])


@router.get("/topics/{topic_id}", response_model=ApiResponse[TopicRead])
async def get_topic_detail(
    topic_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[TopicRead]:
    topic = (
        await session.execute(
            select(Topic).options(selectinload(Topic.subtopics)).where(Topic.id == topic_id)
        )
    ).scalar_one_or_none()
    if topic is None:
        raise NotFoundError("Topic not found.")
    return ApiResponse(data=TopicRead.model_validate(topic))


@router.get("/topics/{topic_id}/resources", response_model=ApiResponse[list[SourceDocumentRead]])
async def get_topic_published_resources(
    topic_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[SourceDocumentRead]]:
    """Return ONLY verified & published source documents linked to this topic."""
    stmt = (
        select(SourceDocument)
        .join(DocumentTopicMapping, DocumentTopicMapping.document_id == SourceDocument.id)
        .where(
            DocumentTopicMapping.topic_id == topic_id,
            SourceDocument.publication_status == ContentReviewStatus.PUBLISHED.value,
            SourceDocument.verification_status == ContentReviewStatus.VERIFIED.value,
        )
    )
    docs = list((await session.execute(stmt)).scalars().unique().all())
    return ApiResponse(data=[SourceDocumentRead.model_validate(d) for d in docs])
