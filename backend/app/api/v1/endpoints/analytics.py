"""Student Learning Analytics, Mastery, Activity Sessions, Insights & Reports Endpoints (Phase 7)."""

from datetime import date
import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_permissions
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.analytics import AIPerformanceInsight, GeneratedLearningReport
from app.models.rbac import PermissionKey
from app.models.user import User
from app.services.analytics_report_service import AnalyticsReportService
from app.services.analytics_service import AnalyticsService

router = APIRouter(
    tags=["Student Analytics"],
    dependencies=[Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING))],
)


class SessionStartBody(BaseModel):
    resource_type: str = Field(default="STUDY_MATERIAL", max_length=48)
    resource_id: str | None = Field(default=None, max_length=120)


class SessionHeartbeatBody(BaseModel):
    is_visible: bool = True


class CompareAttemptsBody(BaseModel):
    attempt_ids: list[uuid.UUID] = Field(..., min_length=2, max_length=6)


class ReportGenerateBody(BaseModel):
    report_type: str = "STUDENT_MONTHLY"
    report_format: str = Field(default="pdf", pattern="^(pdf|xlsx)$")
    period_days: int = Field(default=30, ge=1, le=365)


@router.get("/analytics/me/dashboard")
async def get_my_analytics_dashboard(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await AnalyticsService(session).get_student_dashboard(user=user)


@router.get("/analytics/me/summary")
async def get_my_analytics_summary(
    exam_category_id: uuid.UUID | None = Query(default=None),
    test_type: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    latest_attempt_only: bool = Query(default=False),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await AnalyticsService(session).get_examination_performance(
        student_id=user.id,
        exam_category_id=exam_category_id,
        test_type=test_type,
        date_from=date_from,
        date_to=date_to,
        latest_attempt_only=latest_attempt_only,
    )


@router.get("/analytics/me/performance-trends")
async def get_my_performance_trends(
    exam_category_id: uuid.UUID | None = Query(default=None),
    test_type: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    perf = await AnalyticsService(session).get_examination_performance(
        student_id=user.id, exam_category_id=exam_category_id, test_type=test_type
    )
    return {"score_trend": perf["score_trend"], "time_vs_accuracy": perf["time_vs_accuracy"]}


@router.get("/analytics/me/examination-history")
async def get_my_exam_history(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    perf = await AnalyticsService(session).get_examination_performance(student_id=user.id)
    return perf["examination_history"]


@router.get("/analytics/me/subjects")
async def get_my_subject_analytics(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    return await AnalyticsService(session).get_subject_analytics(student_id=user.id)


@router.get("/analytics/me/topics")
@router.get("/analytics/me/mastery")
async def get_my_topic_mastery(
    subject_id: uuid.UUID | None = Query(default=None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    return await AnalyticsService(session).get_topic_mastery(
        student_id=user.id, subject_id=subject_id
    )


@router.get("/analytics/me/syllabus-progress")
async def get_my_syllabus_progress(
    exam_category_id: uuid.UUID | None = Query(default=None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await AnalyticsService(session).get_syllabus_progress(
        student_id=user.id, exam_category_id=exam_category_id
    )


@router.get("/analytics/me/activity")
@router.get("/analytics/me/activity/calendar")
async def get_my_activity_calendar(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await AnalyticsService(session).get_activity_calendar(student_id=user.id)


@router.get("/analytics/me/streaks")
async def get_my_streaks(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await AnalyticsService(session).recompute_daily_activity_and_streak(student_id=user.id)


@router.post("/learning/sessions/start", status_code=201)
async def start_learning_session(
    body: SessionStartBody,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    s = await AnalyticsService(session).start_learning_session(
        student_id=user.id, resource_type=body.resource_type, resource_id=body.resource_id
    )
    return {"id": str(s.id), "session_status": s.session_status, "started_at": s.started_at.isoformat()}


@router.post("/learning/sessions/{session_id}/heartbeat")
async def heartbeat_learning_session(
    session_id: uuid.UUID,
    body: SessionHeartbeatBody,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    s = await AnalyticsService(session).heartbeat_learning_session(
        session_id=session_id, student_id=user.id, is_visible=body.is_visible
    )
    return {"id": str(s.id), "active_duration_seconds": s.active_duration_seconds}


@router.post("/learning/sessions/{session_id}/end")
async def end_learning_session(
    session_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    s = await AnalyticsService(session).end_learning_session(
        session_id=session_id, student_id=user.id
    )
    return {
        "id": str(s.id),
        "session_status": s.session_status,
        "active_duration_seconds": s.active_duration_seconds,
    }


@router.get("/analytics/me/mistakes/patterns")
async def get_my_mistake_patterns(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    return await AnalyticsService(session).get_mistake_patterns(student_id=user.id)


@router.post("/analytics/me/compare-attempts")
async def compare_my_attempts(
    body: CompareAttemptsBody,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await AnalyticsService(session).compare_attempts(
        student_id=user.id, attempt_ids=body.attempt_ids
    )


@router.get("/analytics/me/readiness")
async def get_my_readiness(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await AnalyticsService(session).get_readiness_indicator(student_id=user.id)


@router.get("/analytics/me/insights")
async def list_my_insights(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await session.execute(
            select(AIPerformanceInsight)
            .where(AIPerformanceInsight.student_id == user.id)
            .order_by(AIPerformanceInsight.generated_at.desc())
            .limit(10)
        )
    ).scalars().all()
    return [
        {
            "id": str(i.id),
            "insight_type": i.insight_type,
            "title": i.title,
            "description": i.description,
            "evidence_limitations": i.evidence_limitations,
            "model_name": i.model_name,
            "generated_at": i.generated_at.isoformat(),
        }
        for i in rows
    ]


@router.post("/analytics/me/insights/generate")
async def generate_my_insights(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    return await AnalyticsService(session).generate_ai_insights(user=user)


@router.get("/analytics/me/recommendations")
async def get_my_recommendations(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    return await AnalyticsService(session).get_recommendations(student_id=user.id)


@router.get("/analytics/me/achievements")
async def get_my_achievements(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    return await AnalyticsService(session).evaluate_achievements(student_id=user.id)


@router.get("/analytics/leaderboards")
async def get_enterprise_leaderboards(
    test_id: uuid.UUID | None = Query(default=None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await AnalyticsService(session).get_enterprise_leaderboard(
        current_user_id=user.id, test_id=test_id
    )


@router.get("/analytics/me/reports")
async def list_my_reports(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await session.execute(
            select(GeneratedLearningReport)
            .where(GeneratedLearningReport.student_id == user.id)
            .order_by(GeneratedLearningReport.generated_at.desc())
            .limit(20)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "report_type": r.report_type,
            "report_format": r.report_format,
            "reporting_period_start": r.reporting_period_start.isoformat(),
            "reporting_period_end": r.reporting_period_end.isoformat(),
            "generated_at": r.generated_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/analytics/me/reports/generate", status_code=201)
async def generate_my_report(
    body: ReportGenerateBody,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    rec, _, _ = await AnalyticsReportService(session).generate_student_report(
        student=user,
        report_type=body.report_type,
        report_format=body.report_format,
        period_days=body.period_days,
    )
    return {
        "id": str(rec.id),
        "report_type": rec.report_type,
        "report_format": rec.report_format,
        "generated_at": rec.generated_at.isoformat(),
    }


@router.get("/analytics/me/reports/{report_id}/download")
async def download_my_report(
    report_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    rec = (
        await session.execute(
            select(GeneratedLearningReport).where(
                GeneratedLearningReport.id == report_id,
                GeneratedLearningReport.student_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if rec is None:
        raise NotFoundError("Report not found.")
    _, content, mime = await AnalyticsReportService(session).generate_student_report(
        student=user,
        report_type=rec.report_type,
        report_format=rec.report_format,
    )
    ext = rec.report_format
    return Response(
        content=content,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="tnpsc-report-{rec.id}.{ext}"'},
    )
