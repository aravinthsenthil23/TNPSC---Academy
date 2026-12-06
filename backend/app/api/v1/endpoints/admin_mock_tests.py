"""Admin & Content Manager APIs for Question Bank, Mock Tests, Scheduling, Results & Regrading."""

import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import AuthContext, require_permissions
from app.db.session import get_db
from app.models.exam_attempt import (
    AttemptActivityLog,
    DescriptiveSubmission,
    ExamAttempt,
    ExamResult,
)
from app.models.mock_exam import TestTemplate, TestVersion
from app.models.question_bank import (
    QuestionBank,
    QuestionGenerationJob,
    QuestionImportJob,
    QuestionStatistic,
)
from app.models.rbac import PermissionKey
from app.models.user import User
from app.schemas.common import ApiResponse, PaginatedData
from app.schemas.mock_exam import (
    BulkQuestionActionRequest,
    ManualEvalRequest,
    QuestionBankRead,
    QuestionCreateRequest,
    QuestionGenerateRequest,
    QuestionGenerationJobRead,
    QuestionImportJobRead,
    QuestionPublishRequest,
    QuestionReviewRequest,
    QuestionUpdateRequest,
    RegradeRequest,
    TestAssignRequest,
    TestCreateRequest,
    TestScheduleRequest,
)
from app.services.exam_engine_service import ExamEngineService
from app.services.mock_exam_service import MockExamService
from app.services.question_bank_service import QuestionBankService

router = APIRouter(prefix="/admin", tags=["Admin Question Bank & Mock Examinations"])


# --- Admin Question Bank (Static routes before /{question_id}) ---
@router.get("/questions", response_model=ApiResponse[PaginatedData[QuestionBankRead]])
async def admin_list_questions(
    subject_id: uuid.UUID | None = Query(default=None),
    topic_id: uuid.UUID | None = Query(default=None),
    question_type: str | None = Query(default=None),
    difficulty_level: str | None = Query(default=None),
    publication_status: str | None = Query(default=None),
    source_type: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PaginatedData[QuestionBankRead]]:
    stmt = select(QuestionBank).options(
        selectinload(QuestionBank.versions)
    )
    count_stmt = select(func.count(QuestionBank.id))

    for col, val in [
        (QuestionBank.subject_id, subject_id),
        (QuestionBank.topic_id, topic_id),
        (QuestionBank.question_type, question_type),
        (QuestionBank.difficulty_level, difficulty_level),
        (QuestionBank.publication_status, publication_status),
        (QuestionBank.source_type, source_type),
    ]:
        if val is not None and val != "":
            stmt = stmt.where(col == val)
            count_stmt = count_stmt.where(col == val)

    if search and search.strip():
        pat = f"%{search.strip()}%"
        stmt = stmt.where(QuestionBank.question_code.ilike(pat))
        count_stmt = count_stmt.where(QuestionBank.question_code.ilike(pat))

    items = list(
        (
            await session.execute(
                stmt.order_by(QuestionBank.updated_at.desc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    # Hydrate options & answer_keys for returned questions
    hydrated = []
    svc = QuestionBankService(session)
    for item in items:
        hydrated.append(QuestionBankRead.model_validate(await svc.get_hydrated(item.id)))
    total = int((await session.execute(count_stmt)).scalar_one())
    return ApiResponse(
        data=PaginatedData(items=hydrated, total=total, limit=limit, offset=offset)
    )


@router.get("/questions/template")
async def admin_download_question_import_template(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
) -> Response:
    csv_header = (
        "question_code,examination,subject,question_type,question_text_en,question_text_ta,"
        "option_a,option_b,option_c,option_d,correct_answer,explanation,difficulty,marks,"
        "negative_marking,source,source_url,previous_examination_year\n"
        "SAMPLE-001,GROUP_4,IND_POLITY,SINGLE_MCQ,Which Article guarantees Right to Equality?,,"
        "Article 14,Article 19,Article 21,Article 32,A,Article 14 ensures equality before law.,"
        "EASY,1.50,0.00,MANUALLY_CREATED,,\n"
    )
    return Response(
        content=csv_header,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="question_import_template.csv"'},
    )


@router.get("/questions/export")
async def admin_export_questions(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
    session: AsyncSession = Depends(get_db),
) -> Response:
    csv_data = await QuestionBankService(session).export_questions_csv()
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="question_bank_export.csv"'},
    )


@router.post("/questions/import", response_model=ApiResponse[QuestionImportJobRead])
async def admin_import_questions(
    file: UploadFile = File(...),
    confirm_partial: bool = Form(default=False),
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[QuestionImportJobRead]:
    raw = await file.read()
    job = await QuestionBankService(session).import_csv_or_excel(
        filename=file.filename or "import.csv",
        raw_bytes=raw,
        confirm_partial=confirm_partial,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=QuestionImportJobRead.model_validate(job))


@router.post("/questions/generate", response_model=ApiResponse[QuestionGenerationJobRead])
async def admin_generate_ai_questions(
    payload: QuestionGenerateRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[QuestionGenerationJobRead]:
    job = await QuestionBankService(session).generate_ai_questions(
        exam_category_id=payload.exam_category_id,
        syllabus_version_id=payload.syllabus_version_id,
        subject_id=payload.subject_id,
        unit_id=payload.unit_id,
        topic_id=payload.topic_id,
        subtopic_id=payload.subtopic_id,
        question_type=payload.question_type,
        count=payload.count,
        language=payload.language,
        difficulty_level=payload.difficulty_level,
        explanation_detail=payload.explanation_detail,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=QuestionGenerationJobRead.model_validate(job))


@router.get("/questions/generation-jobs", response_model=ApiResponse[list[QuestionGenerationJobRead]])
async def admin_list_question_generation_jobs(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[QuestionGenerationJobRead]]:
    jobs = list(
        (
            await session.execute(
                select(QuestionGenerationJob).order_by(QuestionGenerationJob.created_at.desc()).limit(50)
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(data=[QuestionGenerationJobRead.model_validate(j) for j in jobs])


@router.post("/questions/sync-pyq/{paper_id}", response_model=ApiResponse[dict])
async def admin_sync_pyq_to_question_bank(
    paper_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    linked = await QuestionBankService(session).sync_pyq_to_question_bank(
        paper_id=paper_id, actor_id=ctx.user.id
    )
    return ApiResponse(data={"synced_count": len(linked)})


@router.post("/questions/bulk-approve", response_model=ApiResponse[dict])
async def admin_bulk_approve_questions(
    payload: BulkQuestionActionRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.REVIEW_AI_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    svc = QuestionBankService(session)
    approved = 0
    for qid in payload.question_ids:
        await svc.review_question(
            question_id=qid, decision="APPROVE", notes=payload.notes, actor_id=ctx.user.id
        )
        approved += 1
    return ApiResponse(data={"approved_count": approved})


@router.post("/questions", response_model=ApiResponse[QuestionBankRead], status_code=status.HTTP_201_CREATED)
async def admin_create_question(
    payload: QuestionCreateRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[QuestionBankRead]:
    qb = await QuestionBankService(session).create_question(
        question_code=payload.question_code,
        source_type=payload.source_type,
        exam_category_id=payload.exam_category_id,
        syllabus_version_id=payload.syllabus_version_id,
        exam_stage_id=payload.exam_stage_id,
        subject_id=payload.subject_id,
        unit_id=payload.unit_id,
        topic_id=payload.topic_id,
        subtopic_id=payload.subtopic_id,
        difficulty_level=payload.difficulty_level,
        question_type=payload.question_type,
        original_language=payload.original_language,
        question_text_en=payload.question_text_en,
        question_text_ta=payload.question_text_ta,
        explanation_en=payload.explanation_en,
        explanation_ta=payload.explanation_ta,
        default_marks=payload.default_marks,
        negative_marks=payload.negative_marks,
        options=[o.model_dump() for o in payload.options],
        accepted_answers=payload.accepted_answers,
        answer_key_type=payload.answer_key_type,
        source_url=payload.source_url,
        source_reference=payload.source_reference,
        previous_exam_year=payload.previous_exam_year,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=QuestionBankRead.model_validate(qb))


@router.get("/questions/{question_id}", response_model=ApiResponse[QuestionBankRead])
async def admin_get_question(
    question_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[QuestionBankRead]:
    qb = await QuestionBankService(session).get_hydrated(question_id)
    return ApiResponse(data=QuestionBankRead.model_validate(qb))


@router.patch("/questions/{question_id}", response_model=ApiResponse[QuestionBankRead])
async def admin_update_question(
    question_id: uuid.UUID,
    payload: QuestionUpdateRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[QuestionBankRead]:
    qb = await QuestionBankService(session).update_question(
        question_id=question_id,
        difficulty_level=payload.difficulty_level,
        subject_id=payload.subject_id,
        unit_id=payload.unit_id,
        topic_id=payload.topic_id,
        question_text_en=payload.question_text_en,
        question_text_ta=payload.question_text_ta,
        explanation_en=payload.explanation_en,
        explanation_ta=payload.explanation_ta,
        default_marks=payload.default_marks,
        negative_marks=payload.negative_marks,
        options=[o.model_dump() for o in payload.options] if payload.options is not None else None,
        accepted_answers=payload.accepted_answers,
        source_reference=payload.source_reference,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=QuestionBankRead.model_validate(qb))


@router.post("/questions/{question_id}/review", response_model=ApiResponse[QuestionBankRead])
async def admin_review_question(
    question_id: uuid.UUID,
    payload: QuestionReviewRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.REVIEW_AI_CONTENT)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[QuestionBankRead]:
    qb = await QuestionBankService(session).review_question(
        question_id=question_id,
        decision=payload.decision,
        notes=payload.notes,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=QuestionBankRead.model_validate(qb))


@router.post("/questions/{question_id}/publish", response_model=ApiResponse[QuestionBankRead])
async def admin_publish_question(
    question_id: uuid.UUID,
    payload: QuestionPublishRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[QuestionBankRead]:
    qb = await QuestionBankService(session).publish_question(
        question_id=question_id,
        notes=payload.notes if payload else None,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=QuestionBankRead.model_validate(qb))


@router.post("/questions/{question_id}/archive", response_model=ApiResponse[QuestionBankRead])
async def admin_archive_question(
    question_id: uuid.UUID,
    payload: QuestionPublishRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[QuestionBankRead]:
    qb = await QuestionBankService(session).archive_question(
        question_id=question_id,
        notes=payload.notes if payload else None,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data=QuestionBankRead.model_validate(qb))


@router.get("/questions/{question_id}/versions", response_model=ApiResponse[list[dict]])
async def admin_get_question_versions(
    question_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    qb = await QuestionBankService(session).get_hydrated(question_id)
    return ApiResponse(
        data=[
            {
                "id": str(v.id),
                "version_number": v.version_number,
                "verification_status": v.verification_status,
                "question_text_en": v.question_text_en,
                "published_at": v.published_at.isoformat() if v.published_at else None,
                "created_at": v.created_at.isoformat(),
            }
            for v in qb.versions
        ]
    )


@router.get("/questions/{question_id}/statistics", response_model=ApiResponse[dict])
async def admin_get_question_statistics(
    question_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_QUESTION_BANK)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    stat = (
        await session.execute(
            select(QuestionStatistic).where(QuestionStatistic.question_id == question_id)
        )
    ).scalar_one_or_none()
    if stat is None:
        return ApiResponse(data={"attempts_count": 0, "insufficient_data": True})
    pct = (stat.correct_count / stat.attempts_count * 100.0) if stat.attempts_count > 0 else 0.0
    return ApiResponse(
        data={
            "attempts_count": stat.attempts_count,
            "correct_count": stat.correct_count,
            "incorrect_count": stat.incorrect_count,
            "unanswered_count": stat.unanswered_count,
            "correct_percentage": round(pct, 2),
            "insufficient_data": stat.attempts_count < 10,
            "needs_review_flag": stat.needs_review_flag,
        }
    )


# --- Admin Mock Examinations ---
@router.get("/tests", response_model=ApiResponse[list[dict]])
async def admin_list_tests(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    rows = list(
        (
            await session.execute(
                select(TestTemplate)
                .options(selectinload(TestTemplate.versions))
                .order_by(TestTemplate.updated_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(
        data=[
            {
                "id": str(t.id),
                "title_en": t.title_en,
                "title_ta": t.title_ta,
                "test_type": t.test_type,
                "difficulty_level": t.difficulty_level,
                "status": t.status,
                "visibility": t.visibility,
                "total_questions": t.versions[0].total_questions if t.versions else 0,
                "total_marks": float(t.versions[0].total_marks) if t.versions else 0.0,
                "duration_minutes": t.versions[0].duration_minutes if t.versions else 0,
                "updated_at": t.updated_at.isoformat(),
            }
            for t in rows
        ]
    )


@router.post("/tests", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
async def admin_create_test(
    payload: TestCreateRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    tpl = await MockExamService(session).create_test(
        title_en=payload.title_en,
        title_ta=payload.title_ta,
        description=payload.description,
        exam_category_id=payload.exam_category_id,
        syllabus_version_id=payload.syllabus_version_id,
        exam_stage_id=payload.exam_stage_id,
        subject_id=payload.subject_id,
        test_type=payload.test_type,
        difficulty_level=payload.difficulty_level,
        visibility=payload.visibility,
        is_official_pattern_simulation=payload.is_official_pattern_simulation,
        duration_minutes=payload.duration_minutes,
        instructions_en=payload.instructions_en,
        instructions_ta=payload.instructions_ta,
        scoring_configuration=payload.scoring_configuration,
        access_configuration=payload.access_configuration,
        result_release_policy=payload.result_release_policy,
        sections=[s.model_dump() for s in payload.sections],
        question_ids=payload.question_ids,
        auto_select_count=payload.auto_select_count,
        topic_ids=payload.topic_ids,
        actor_id=ctx.user.id,
    )
    tv = tpl.versions[0]
    return ApiResponse(
        data={
            "id": str(tpl.id),
            "title_en": tpl.title_en,
            "status": tpl.status,
            "total_questions": tv.total_questions,
            "total_marks": float(tv.total_marks),
        }
    )


@router.post("/tests/from-pyq/{paper_id}", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
async def admin_create_test_from_pyq(
    paper_id: uuid.UUID,
    duration_minutes: int | None = Query(default=None),
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    tpl = await MockExamService(session).create_from_pyq_paper(
        paper_id=paper_id, duration_minutes=duration_minutes, actor_id=ctx.user.id
    )
    return ApiResponse(
        data={
            "id": str(tpl.id),
            "title_en": tpl.title_en,
            "total_questions": tpl.versions[0].total_questions,
        }
    )


@router.get("/tests/{test_id}", response_model=ApiResponse[dict])
async def admin_get_test_detail(
    test_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    tpl = await MockExamService(session).get_hydrated_test(test_id)
    tv = tpl.versions[0] if tpl.versions else None
    return ApiResponse(
        data={
            "id": str(tpl.id),
            "title_en": tpl.title_en,
            "status": tpl.status,
            "test_type": tpl.test_type,
            "total_questions": tv.total_questions if tv else 0,
            "total_marks": float(tv.total_marks) if tv else 0.0,
            "duration_minutes": tv.duration_minutes if tv else 0,
            "version_number": tv.version_number if tv else 1,
        }
    )


@router.post("/tests/{test_id}/validate", response_model=ApiResponse[dict])
async def admin_validate_test(
    test_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    return ApiResponse(data=await MockExamService(session).validate_test_version(test_id))


@router.post("/tests/{test_id}/publish", response_model=ApiResponse[dict])
async def admin_publish_test(
    test_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    tpl = await MockExamService(session).publish_test(test_id=test_id, actor_id=ctx.user.id)
    return ApiResponse(data={"id": str(tpl.id), "status": tpl.status})


@router.post("/tests/{test_id}/schedule", response_model=ApiResponse[dict])
async def admin_schedule_test(
    test_id: uuid.UUID,
    payload: TestScheduleRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    sched = await MockExamService(session).schedule_test(
        test_id=test_id,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        result_release_at=payload.result_release_at,
        actor_id=ctx.user.id,
    )
    return ApiResponse(data={"id": str(sched.id), "status": sched.status})


@router.post("/tests/{test_id}/assign", response_model=ApiResponse[dict])
async def admin_assign_test_students(
    test_id: uuid.UUID,
    payload: TestAssignRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    added = await MockExamService(session).assign_students(
        test_id=test_id, student_ids=payload.student_ids, actor_id=ctx.user.id
    )
    return ApiResponse(data={"assigned_count": added})


@router.post("/tests/{test_id}/cancel", response_model=ApiResponse[dict])
async def admin_cancel_test(
    test_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    tpl = await MockExamService(session).transition_test_status(
        test_id=test_id, target_status="CANCELLED", actor_id=ctx.user.id
    )
    return ApiResponse(data={"id": str(tpl.id), "status": tpl.status})


@router.post("/tests/{test_id}/archive", response_model=ApiResponse[dict])
async def admin_archive_test(
    test_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    tpl = await MockExamService(session).transition_test_status(
        test_id=test_id, target_status="ARCHIVED", actor_id=ctx.user.id
    )
    return ApiResponse(data={"id": str(tpl.id), "status": tpl.status})


@router.post("/tests/{test_id}/regrade", response_model=ApiResponse[dict])
async def admin_regrade_test(
    test_id: uuid.UUID,
    payload: RegradeRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    job = await ExamEngineService(session).regrade_test_version(
        test_id=test_id, reason=payload.reason, actor_id=ctx.user.id
    )
    return ApiResponse(
        data={
            "job_id": str(job.id),
            "status": job.status,
            "regraded_count": job.regraded_count,
        }
    )


# --- Admin Test Results & Dashboard (Strictly gated on VIEW_TEST_RESULTS — Content Managers blocked) ---
@router.get("/results", response_model=ApiResponse[list[dict]])
async def admin_list_results(
    test_id: uuid.UUID | None = Query(default=None),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.VIEW_TEST_RESULTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    stmt = (
        select(ExamResult, ExamAttempt, User, TestVersion, TestTemplate)
        .join(ExamAttempt, ExamResult.attempt_id == ExamAttempt.id)
        .join(User, ExamAttempt.student_id == User.id)
        .join(TestVersion, ExamAttempt.test_version_id == TestVersion.id)
        .join(TestTemplate, TestVersion.test_id == TestTemplate.id)
        .where(ExamResult.is_latest.is_(True))
        .order_by(ExamResult.created_at.desc())
        .limit(200)
    )
    if test_id:
        stmt = stmt.where(TestTemplate.id == test_id)
    rows = (await session.execute(stmt)).all()
    return ApiResponse(
        data=[
            {
                "result_id": str(r.id),
                "attempt_id": str(a.id),
                "student_id": str(u.id),
                "student_ref": u.application_reference,
                "student_name": u.full_name,
                "test_id": str(tpl.id),
                "test_title": tpl.title_en,
                "attempt_number": a.attempt_number,
                "result_version": r.result_version,
                "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
                "total_marks": float(r.total_marks),
                "maximum_marks": float(r.maximum_marks),
                "percentage": float(r.percentage),
                "accuracy": float(r.accuracy),
                "evaluation_status": r.evaluation_status,
                "qualification_status": r.qualification_status,
                "published": r.published_at is not None,
            }
            for r, a, u, _tv, tpl in rows
        ]
    )


@router.get("/results/export")
async def admin_export_results(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.VIEW_TEST_RESULTS)),
    session: AsyncSession = Depends(get_db),
) -> Response:
    csv_data = await ExamEngineService(session).export_results_csv()
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="exam_results_register.csv"'},
    )


@router.get("/results/{result_id}", response_model=ApiResponse[dict])
async def admin_get_result_detail(
    result_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.VIEW_TEST_RESULTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    res = (
        await session.execute(
            select(ExamResult)
            .options(selectinload(ExamResult.attempt), selectinload(ExamResult.question_breakdowns))
            .where(ExamResult.id == result_id)
        )
    ).scalar_one_or_none()
    if res is None:
        return ApiResponse(data={})
    signals = list(
        (
            await session.execute(
                select(AttemptActivityLog).where(
                    AttemptActivityLog.attempt_id == res.attempt_id,
                    AttemptActivityLog.is_integrity_signal.is_(True),
                )
            )
        )
        .scalars()
        .all()
    )
    return ApiResponse(
        data={
            "result_id": str(res.id),
            "attempt_id": str(res.attempt_id),
            "total_marks": float(res.total_marks),
            "maximum_marks": float(res.maximum_marks),
            "percentage": float(res.percentage),
            "result_version": res.result_version,
            "integrity_signals": [
                {"event_type": s.event_type, "created_at": s.created_at.isoformat()} for s in signals
            ],
        }
    )


@router.post("/results/{result_id}/publish", response_model=ApiResponse[dict])
async def admin_publish_result(
    result_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.VIEW_TEST_RESULTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    res = await ExamEngineService(session).publish_result(
        result_id=result_id, actor_id=ctx.user.id
    )
    return ApiResponse(
        data={"result_id": str(res.id), "published_at": res.published_at.isoformat() if res.published_at else None}
    )


@router.post("/results/{result_id}/manual-evaluation", response_model=ApiResponse[dict])
async def admin_manual_evaluate_descriptive(
    result_id: uuid.UUID,
    payload: ManualEvalRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.VIEW_TEST_RESULTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    res = await ExamEngineService(session).manual_evaluate_descriptive(
        result_id=result_id,
        attempt_answer_id=payload.attempt_answer_id,
        marks_awarded=payload.marks_awarded,
        comments=payload.comments,
        generate_ai_feedback=payload.generate_ai_feedback,
        actor_id=ctx.user.id,
    )
    return ApiResponse(
        data={
            "result_id": str(res.id),
            "result_version": res.result_version,
            "total_marks": float(res.total_marks),
            "evaluation_status": res.evaluation_status,
        }
    )


@router.get("/examinations/dashboard", response_model=ApiResponse[dict])
async def admin_examinations_dashboard(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    return ApiResponse(data=await ExamEngineService(session).get_admin_dashboard())
