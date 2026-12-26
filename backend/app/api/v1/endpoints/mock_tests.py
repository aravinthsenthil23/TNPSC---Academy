"""Student-facing Mock Test Discovery, CBT Execution Engine, Results, Review & Leaderboards."""

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import AuthContext, get_approved_verified_user, require_permissions
from app.core.exceptions import ForbiddenError, NotFoundError
from app.db.session import get_db
from app.models.exam_attempt import (
    AttemptQuestionSnapshot,
    ExamAttempt,
    ExamResult,
    LeaderboardEntry,
    StudentMistake,
)
from app.models.mock_exam import TestTemplate, TestVersion
from app.models.question_bank import QuestionBank, QuestionVersion
from app.models.rbac import PermissionKey
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.mock_exam import (
    ActivityLogRequest,
    AnswerSaveRequest,
    CustomPracticeRequest,
    MarkReviewRequest,
    StudentMistakeIn,
)
from app.services.exam_engine_service import ExamEngineService
from app.services.mock_exam_service import MockExamService
from app.services.practice_selection import eligible_version

router = APIRouter(tags=["Student Mock Tests & Results"])


# --- Student Mock Test Discovery ---
@router.get("/tests", response_model=ApiResponse[list[dict]])
async def list_student_mock_tests(
    test_type: str | None = Query(default=None),
    exam_category_id: uuid.UUID | None = Query(default=None),
    search: str | None = Query(default=None),
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    data = await MockExamService(session).list_student_tests(
        student=ctx.user,
        test_type=test_type,
        exam_category_id=exam_category_id,
        search=search,
    )
    return ApiResponse(data=data)


@router.get("/tests/recommended", response_model=ApiResponse[list[dict]])
async def list_recommended_tests(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    all_tests = await MockExamService(session).list_student_tests(
        student=ctx.user,
        exam_category_id=None,
    )
    return ApiResponse(data=all_tests[:8])


@router.get("/tests/upcoming", response_model=ApiResponse[list[dict]])
async def list_upcoming_tests(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    all_tests = await MockExamService(session).list_student_tests(student=ctx.user)
    upcoming = [t for t in all_tests if t["status"] == "SCHEDULED" or t["schedules"]]
    return ApiResponse(data=upcoming)


@router.post("/tests/custom", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
async def create_custom_practice_test(
    payload: CustomPracticeRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    tpl = await MockExamService(session).create_custom_practice(
        student_id=ctx.user.id,
        exam_category_id=payload.exam_category_id,
        subject_id=payload.subject_id,
        topic_ids=payload.topic_ids,
        question_count=payload.question_count,
        difficulty_level=payload.difficulty_level,
        duration_minutes=payload.duration_minutes,
        previous_year_only=payload.previous_year_only,
    )
    tv = tpl.versions[0]
    return ApiResponse(
        data={
            "id": str(tpl.id),
            "title_en": tpl.title_en,
            "total_questions": tv.total_questions,
            "total_marks": float(tv.total_marks),
            "duration_minutes": tv.duration_minutes,
        }
    )


@router.get("/tests/practice-pool", response_model=ApiResponse[dict])
async def get_practice_pool(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    rows = (await session.execute(
        select(QuestionBank).where(
            QuestionBank.publication_status == "PUBLISHED",
            QuestionBank.source_type == "OFFICIAL_PREVIOUS_YEAR",
            QuestionBank.previous_exam_year.is_not(None),
        ).options(
            selectinload(QuestionBank.versions).selectinload(QuestionVersion.answer_keys),
            selectinload(QuestionBank.versions).selectinload(QuestionVersion.options),
        )
    )).scalars().all()
    return ApiResponse(data={"eligible_questions": sum(eligible_version(q) is not None for q in rows)})


@router.get("/tests/{test_id}", response_model=ApiResponse[dict])
async def get_student_test_detail(
    test_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    tests = await MockExamService(session).list_student_tests(student=ctx.user)
    match = next((t for t in tests if t["id"] == str(test_id)), None)
    if match is None:
        raise NotFoundError("Authorized mock test not found.")
    return ApiResponse(data=match)


@router.get("/tests/{test_id}/instructions", response_model=ApiResponse[dict])
async def get_test_instructions(
    test_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    tpl = await MockExamService(session).get_hydrated_test(test_id)
    if tpl.visibility == "CUSTOM_PRIVATE" and tpl.created_by != ctx.user.id:
        raise ForbiddenError("Not authorized for this private test.")
    tv = next(
        (v for v in tpl.versions if v.id == tpl.current_published_version_id),
        None,
    )
    if tv is None:
        raise NotFoundError("Published test version not found.")
    return ApiResponse(
        data={
            "test_id": str(tpl.id),
            "title_en": tpl.title_en,
            "title_ta": tpl.title_ta,
            "test_type": tpl.test_type,
            "total_questions": tv.total_questions,
            "total_marks": float(tv.total_marks),
            "duration_minutes": tv.duration_minutes,
            "instructions_en": tv.instructions_en,
            "instructions_ta": tv.instructions_ta,
            "scoring_configuration": tv.scoring_configuration,
            "access_configuration": tv.access_configuration,
            "result_release_policy": tv.result_release_policy,
            "sections": [
                {
                    "id": str(s.id),
                    "section_name_en": s.section_name_en,
                    "section_name_ta": s.section_name_ta,
                    "question_count": s.question_count,
                    "maximum_marks": float(s.maximum_marks),
                }
                for s in tv.sections
            ],
        }
    )


@router.post("/tests/{test_id}/start", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
async def start_mock_test(
    test_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    att = await ExamEngineService(session).start_or_resume_attempt(
        test_id=test_id, student=ctx.user
    )
    return ApiResponse(
        data={
            "attempt_id": str(att.id),
            "status": att.status,
            "attempt_number": att.attempt_number,
            "started_at": att.started_at.isoformat(),
            "expires_at": att.expires_at.isoformat(),
        }
    )


# --- Server-Controlled Attempt Runner ---
@router.get("/attempts/{attempt_id}", response_model=ApiResponse[dict])
async def get_attempt_summary(
    attempt_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    return ApiResponse(
        data=await ExamEngineService(session).get_attempt_questions(
            attempt_id=attempt_id, student_id=ctx.user.id
        )
    )


@router.get("/attempts/{attempt_id}/questions", response_model=ApiResponse[dict])
async def get_attempt_questions(
    attempt_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    return ApiResponse(
        data=await ExamEngineService(session).get_attempt_questions(
            attempt_id=attempt_id, student_id=ctx.user.id
        )
    )


@router.get("/attempts/{attempt_id}/status", response_model=ApiResponse[dict])
async def get_attempt_status(
    attempt_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    return ApiResponse(
        data=await ExamEngineService(session).get_attempt_timer(
            attempt_id=attempt_id, student_id=ctx.user.id
        )
    )


@router.get("/attempts/{attempt_id}/timer", response_model=ApiResponse[dict])
async def get_attempt_timer(
    attempt_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    return ApiResponse(
        data=await ExamEngineService(session).get_attempt_timer(
            attempt_id=attempt_id, student_id=ctx.user.id
        )
    )


@router.put("/attempts/{attempt_id}/answers/{question_id}", response_model=ApiResponse[dict])
async def save_attempt_answer(
    attempt_id: uuid.UUID,
    question_id: uuid.UUID,
    payload: AnswerSaveRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    ans = await ExamEngineService(session).save_answer(
        attempt_id=attempt_id,
        attempt_question_id=question_id,
        student_id=ctx.user.id,
        response_data=payload.response_data,
        is_marked_for_review=payload.is_marked_for_review,
        response_version=payload.response_version,
        time_spent_delta=payload.time_spent_delta,
    )
    return ApiResponse(
        data={
            "id": str(ans.id),
            "attempt_question_id": str(ans.attempt_question_id),
            "response_version": ans.response_version,
            "is_marked_for_review": ans.is_marked_for_review,
            "saved_at": ans.saved_at.isoformat(),
        }
    )


@router.post("/attempts/{attempt_id}/mark-review", response_model=ApiResponse[dict])
async def mark_question_for_review(
    attempt_id: uuid.UUID,
    payload: MarkReviewRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    ans = await ExamEngineService(session).save_answer(
        attempt_id=attempt_id,
        attempt_question_id=payload.attempt_question_id,
        student_id=ctx.user.id,
        response_data=None,
        is_marked_for_review=payload.is_marked_for_review,
        response_version=999999,
    )
    return ApiResponse(
        data={
            "attempt_question_id": str(ans.attempt_question_id),
            "is_marked_for_review": ans.is_marked_for_review,
        }
    )


@router.post("/attempts/{attempt_id}/activity", response_model=ApiResponse[dict])
async def record_attempt_activity(
    attempt_id: uuid.UUID,
    payload: ActivityLogRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    await ExamEngineService(session).log_activity(
        attempt_id=attempt_id,
        student_id=ctx.user.id,
        event_type=payload.event_type,
        event_metadata=payload.event_metadata,
    )
    return ApiResponse(data={"logged": True})


@router.post("/attempts/{attempt_id}/submit", response_model=ApiResponse[dict])
async def submit_mock_test(
    attempt_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ATTEND_MOCK_TESTS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    res = await ExamEngineService(session).submit_attempt(
        attempt_id=attempt_id, student_id=ctx.user.id, submission_type="VOLUNTARY"
    )
    return ApiResponse(
        data={
            "result_id": str(res.id),
            "attempt_id": str(res.attempt_id),
            "evaluation_status": res.evaluation_status,
            "published": res.published_at is not None,
            "total_marks": float(res.total_marks) if res.published_at else None,
            "maximum_marks": float(res.maximum_marks),
        }
    )


# --- Student Results, Review, Mistake Notebook & Leaderboard ---
@router.get("/results/me", response_model=ApiResponse[list[dict]])
async def list_my_results(
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    rows = (
        await session.execute(
            select(ExamResult, ExamAttempt, TestVersion, TestTemplate)
            .join(ExamAttempt, ExamResult.attempt_id == ExamAttempt.id)
            .join(TestVersion, ExamAttempt.test_version_id == TestVersion.id)
            .join(TestTemplate, TestVersion.test_id == TestTemplate.id)
            .where(
                ExamAttempt.student_id == ctx.user.id,
                ExamResult.is_latest.is_(True),
            )
            .order_by(ExamResult.created_at.desc())
        )
    ).all()
    return ApiResponse(
        data=[
            {
                "result_id": str(r.id),
                "attempt_id": str(a.id),
                "test_id": str(tpl.id),
                "test_title_en": tpl.title_en,
                "test_type": tpl.test_type,
                "attempt_number": a.attempt_number,
                "result_version": r.result_version,
                "total_marks": float(r.total_marks) if r.published_at else None,
                "maximum_marks": float(r.maximum_marks),
                "percentage": float(r.percentage) if r.published_at else None,
                "accuracy": float(r.accuracy) if r.published_at else None,
                "correct_count": r.correct_count,
                "incorrect_count": r.incorrect_count,
                "unanswered_count": r.unanswered_count,
                "time_taken_seconds": r.time_taken_seconds,
                "qualification_status": r.qualification_status,
                "evaluation_status": r.evaluation_status,
                "published": r.published_at is not None,
                "created_at": r.created_at.isoformat(),
            }
            for r, a, _tv, tpl in rows
        ]
    )


@router.get("/results/{result_id}", response_model=ApiResponse[dict])
async def get_my_result_detail(
    result_id: uuid.UUID,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    res = (
        await session.execute(
            select(ExamResult)
            .options(
                selectinload(ExamResult.attempt),
                selectinload(ExamResult.section_breakdowns),
            )
            .where(ExamResult.id == result_id)
        )
    ).scalar_one_or_none()
    if res is None:
        raise NotFoundError("Examination result not found.")
    if res.attempt.student_id != ctx.user.id:
        raise ForbiddenError("Cannot access another student's result.")
    if res.published_at is None:
        return ApiResponse(
            data={
                "result_id": str(res.id),
                "published": False,
                "evaluation_status": res.evaluation_status,
                "message": "Results and answer keys are not released yet per examination policy.",
            }
        )

    tv = (
        await session.execute(
            select(TestVersion)
            .options(selectinload(TestVersion.test), selectinload(TestVersion.sections))
            .where(TestVersion.id == res.attempt.test_version_id)
        )
    ).scalar_one()
    sec_names = {s.id: s.section_name_en for s in tv.sections}

    lb_entry = (
        await session.execute(
            select(LeaderboardEntry).where(
                LeaderboardEntry.test_version_id == tv.id,
                LeaderboardEntry.student_id == ctx.user.id,
            )
        )
    ).scalar_one_or_none()

    return ApiResponse(
        data={
            "result_id": str(res.id),
            "attempt_id": str(res.attempt_id),
            "test_id": str(tv.test_id),
            "test_title_en": tv.test.title_en if tv.test else "Mock Test",
            "published": True,
            "result_version": res.result_version,
            "total_marks": float(res.total_marks),
            "maximum_marks": float(res.maximum_marks),
            "percentage": float(res.percentage),
            "accuracy": float(res.accuracy),
            "correct_count": res.correct_count,
            "incorrect_count": res.incorrect_count,
            "unanswered_count": res.unanswered_count,
            "time_taken_seconds": res.time_taken_seconds,
            "qualification_status": res.qualification_status,
            "evaluation_status": res.evaluation_status,
            "rank": lb_entry.rank_position if lb_entry else None,
            "sections": [
                {
                    "section_id": str(sb.section_id),
                    "section_name": sec_names.get(sb.section_id, "Section"),
                    "marks_awarded": float(sb.marks_awarded),
                    "maximum_marks": float(sb.maximum_marks),
                    "accuracy": float(sb.accuracy),
                    "qualification_status": sb.qualification_status,
                }
                for sb in res.section_breakdowns
            ],
        }
    )


@router.get("/results/{result_id}/breakdown", response_model=ApiResponse[list[dict]])
@router.get("/results/{result_id}/review", response_model=ApiResponse[list[dict]])
async def get_my_result_review(
    result_id: uuid.UUID,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    res = (
        await session.execute(
            select(ExamResult)
            .options(
                selectinload(ExamResult.attempt),
                selectinload(ExamResult.question_breakdowns),
            )
            .where(ExamResult.id == result_id)
        )
    ).scalar_one_or_none()
    if res is None:
        raise NotFoundError("Result not found.")
    if res.attempt.student_id != ctx.user.id:
        raise ForbiddenError("Cannot view another student's answer review.")
    if res.published_at is None:
        raise ForbiddenError("Answer keys and explanations cannot be viewed before result publication.")

    snap_ids = [qb.attempt_question_id for qb in res.question_breakdowns]
    snaps = {}
    qvs = {}
    if snap_ids:
        snap_rows = (
            await session.execute(
                select(AttemptQuestionSnapshot).where(AttemptQuestionSnapshot.id.in_(snap_ids))
            )
        ).scalars().all()
        snaps = {s.id: s for s in snap_rows}
        qv_ids = [s.question_version_id for s in snap_rows]
        qv_rows = (
            await session.execute(
                select(QuestionVersion)
                .options(selectinload(QuestionVersion.options), selectinload(QuestionVersion.question))
                .where(QuestionVersion.id.in_(qv_ids))
            )
        ).scalars().all()
        qvs = {q.id: q for q in qv_rows}

    out = []
    for bd in sorted(
        res.question_breakdowns,
        key=lambda x: snaps[x.attempt_question_id].display_order if x.attempt_question_id in snaps else 0,
    ):
        snap = snaps.get(bd.attempt_question_id)
        qv = qvs.get(snap.question_version_id) if snap else None
        out.append(
            {
                "question_number": snap.display_order if snap else 0,
                "question_id": str(qv.question_id) if qv else None,
                "topic_id": str(qv.question.topic_id) if qv and qv.question and qv.question.topic_id else None,
                "subject_id": str(qv.question.subject_id) if qv and qv.question and qv.question.subject_id else None,
                "question_text_en": qv.question_text_en if qv else None,
                "question_text_ta": qv.question_text_ta if qv else None,
                "options": [
                    {
                        "option_label": o.option_label,
                        "option_text_en": o.option_text_en,
                        "option_text_ta": o.option_text_ta,
                    }
                    for o in (qv.options if qv else [])
                ],
                "student_response": bd.response_snapshot,
                "correct_answers": (bd.answer_key_reference or {}).get("accepted_answers", []),
                "is_cancelled": (bd.answer_key_reference or {}).get("is_cancelled", False),
                "evaluation_status": bd.evaluation_status,
                "marks_awarded": float(bd.marks_awarded),
                "maximum_marks": float(bd.maximum_marks),
                "explanation_en": qv.explanation_en if qv else None,
                "explanation_ta": qv.explanation_ta if qv else None,
                "source_reference": qv.source_reference if qv else None,
            }
        )
    return ApiResponse(data=out)


@router.get("/results/{result_id}/download")
async def download_my_result_pdf(
    result_id: uuid.UUID,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    pdf_bytes = await ExamEngineService(session).export_result_pdf(
        result_id=result_id, student_id=ctx.user.id
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="result-{result_id}.pdf"'},
    )


@router.get("/tests/{test_id}/leaderboard", response_model=ApiResponse[list[dict]])
async def get_test_leaderboard(
    test_id: uuid.UUID,
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    tpl = (
        await session.execute(select(TestTemplate).where(TestTemplate.id == test_id))
    ).scalar_one_or_none()
    if tpl is None or not tpl.current_published_version_id:
        raise NotFoundError("Published test not found.")

    rows = (
        await session.execute(
            select(LeaderboardEntry, User)
            .join(User, LeaderboardEntry.student_id == User.id)
            .where(
                LeaderboardEntry.test_version_id == tpl.current_published_version_id,
                LeaderboardEntry.is_public_opt_in.is_(True),
            )
            .order_by(LeaderboardEntry.rank_position.asc())
            .limit(100)
        )
    ).all()
    return ApiResponse(
        data=[
            {
                "rank": lb.rank_position,
                "display_name": f"{u.full_name.split()[0]} ({u.application_reference or 'Aspirant'})",
                "total_marks": float(lb.total_marks),
                "accuracy": float(lb.accuracy),
                "time_taken_seconds": lb.time_taken_seconds,
            }
            for lb, u in rows
        ]
    )


@router.get("/mistakes", response_model=ApiResponse[list[dict]])
async def list_my_mistakes(
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[dict]]:
    rows = (
        await session.execute(
            select(StudentMistake, QuestionBank)
            .join(QuestionBank, StudentMistake.question_id == QuestionBank.id)
            .where(StudentMistake.student_id == ctx.user.id)
            .order_by(StudentMistake.created_at.desc())
        )
    ).all()
    return ApiResponse(
        data=[
            {
                "id": str(m.id),
                "question_id": str(qb.id),
                "question_code": qb.question_code,
                "notes": m.notes,
                "is_resolved": m.is_resolved,
                "created_at": m.created_at.isoformat(),
            }
            for m, qb in rows
        ]
    )


@router.post("/mistakes", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
async def add_mistake_notebook_entry(
    payload: StudentMistakeIn,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    existing = (
        await session.execute(
            select(StudentMistake).where(
                StudentMistake.student_id == ctx.user.id,
                StudentMistake.question_id == payload.question_id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        existing = StudentMistake(
            student_id=ctx.user.id,
            question_id=payload.question_id,
            attempt_id=payload.attempt_id,
            notes=payload.notes,
        )
        session.add(existing)
    else:
        existing.notes = payload.notes or existing.notes
    await session.commit()
    await session.refresh(existing)
    return ApiResponse(data={"id": str(existing.id), "question_id": str(existing.question_id)})
