"""CBT examination reconciliation and regrading background tasks."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import select

from app.workers.app import celery_app, run_with_async_session


@celery_app.task(
    bind=True,
    name="tnpsc.exams.reconcile_expired_attempts",
    max_retries=1,
    time_limit=300,
)
def reconcile_expired_attempts_task(self) -> dict[str, int]:
    """Auto-submit any IN_PROGRESS examination attempts whose server deadline has passed."""
    from app.models.exam_attempt import AttemptStatus, ExamAttempt
    from app.services.exam_engine_service import ExamEngineService

    async def _run(session) -> int:
        now = datetime.now(timezone.utc)
        expired = list(
            (
                await session.execute(
                    select(ExamAttempt).where(
                        ExamAttempt.status == AttemptStatus.IN_PROGRESS.value,
                        ExamAttempt.expires_at <= now,
                    )
                )
            )
            .scalars()
            .all()
        )
        engine = ExamEngineService(session)
        count = 0
        for att in expired:
            await engine.submit_attempt(
                attempt_id=att.id,
                student_id=att.student_id,
                submission_type="AUTO_TIMEOUT",
            )
            count += 1
        return count

    submitted_count = run_with_async_session(_run)
    return {"auto_submitted": submitted_count}


@celery_app.task(
    bind=True,
    name="tnpsc.exams.regrade_test_version",
    max_retries=1,
    time_limit=600,
)
def regrade_test_version_task(self, test_id: str, reason: str, actor_id: str) -> dict[str, str]:
    """Run controlled idempotent re-evaluation across completed attempts for a test."""
    from app.services.exam_engine_service import ExamEngineService

    async def _run(session) -> str:
        job = await ExamEngineService(session).regrade_test_version(
            test_id=uuid.UUID(test_id),
            reason=reason,
            actor_id=uuid.UUID(actor_id),
        )
        return job.status

    status = run_with_async_session(_run)
    return {"test_id": test_id, "status": status}
