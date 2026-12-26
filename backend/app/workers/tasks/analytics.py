"""Analytics and adaptive learning recalculation background tasks."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import update

from app.workers.app import celery_app, run_with_async_session


@celery_app.task(
    bind=True,
    name="tnpsc.analytics.recalculate_student",
    max_retries=2,
    time_limit=300,
)
def recalculate_student_analytics_task(self, student_id: str) -> dict[str, str]:
    """Idempotent background recalculation of student subject/topic mastery & streaks."""
    from app.services.analytics_service import AnalyticsService

    async def _run(session) -> dict:
        svc = AnalyticsService(session)
        sid = uuid.UUID(student_id)
        res = await svc.recalculate_subject_and_topic_mastery(student_id=sid)
        await svc.recompute_daily_activity_and_streak(student_id=sid)
        await session.commit()
        return res

    run_with_async_session(_run)
    return {"student_id": student_id, "status": "COMPLETED"}


@celery_app.task(
    bind=True,
    name="tnpsc.adaptive.recalculate_student",
    max_retries=2,
    time_limit=300,
)
def recalculate_adaptive_learning_task(self, student_id: str) -> dict[str, str]:
    """Idempotent background recalculation of knowledge gaps & topic priorities."""
    from app.services.adaptive_engine_service import AdaptiveEngineService

    async def _run(session) -> None:
        svc = AdaptiveEngineService(session)
        sid = uuid.UUID(student_id)
        await svc.identify_knowledge_gaps(student_id=sid)
        await svc.calculate_topic_priorities(student_id=sid)

    run_with_async_session(_run)
    return {"student_id": student_id, "status": "COMPLETED"}


@celery_app.task(
    bind=True,
    name="tnpsc.adaptive.process_due_revisions_and_missed_tasks",
    max_retries=1,
    time_limit=300,
)
def process_due_revisions_and_missed_tasks(self) -> dict[str, int]:
    """Mark expired revision schedules OVERDUE and past-due pending tasks MISSED idempotently."""
    from app.models.adaptive_learning import (
        RevisionSchedule,
        RevisionStatus,
        StudyPlanTask,
        StudyTaskStatus,
    )

    async def _run(session) -> tuple[int, int]:
        now = datetime.now(timezone.utc)
        r1 = await session.execute(
            update(RevisionSchedule)
            .where(
                RevisionSchedule.next_review_at <= now,
                RevisionSchedule.status.in_(
                    [RevisionStatus.NEW.value, RevisionStatus.REVIEWED.value]
                ),
            )
            .values(status=RevisionStatus.DUE.value)
        )
        r2 = await session.execute(
            update(StudyPlanTask)
            .where(
                StudyPlanTask.scheduled_end < now,
                StudyPlanTask.status == StudyTaskStatus.PENDING.value,
            )
            .values(status=StudyTaskStatus.MISSED.value)
        )
        await session.commit()
        return int(r1.rowcount or 0), int(r2.rowcount or 0)

    due_cnt, missed_cnt = run_with_async_session(_run)
    return {"marked_due": due_cnt, "marked_missed": missed_cnt}
