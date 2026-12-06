"""Background workers for email delivery, document ingestion, reindexing, and source sync."""

import asyncio
from datetime import datetime, timezone
import uuid

from celery import Celery
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.models.notification import NotificationDelivery
from app.services.email_service import send_smtp_email_sync

settings = get_settings()

celery_app = Celery(
    "tnpsc_ai_academy",
    broker=settings.effective_celery_broker_url,
    backend=settings.effective_celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    broker_connection_timeout=2,
    broker_transport_options={"socket_connect_timeout": 2, "socket_timeout": 2},
)


@celery_app.task(name="tnpsc.system.ping")
def ping_worker() -> dict[str, str]:
    """Lightweight worker health verification task."""
    return {"status": "pong", "service": settings.APP_NAME}


@celery_app.task(
    bind=True,
    name="tnpsc.notifications.send_email",
    max_retries=3,
    default_retry_delay=30,
)
def send_email_notification_task(
    self,
    delivery_id: str,
    to_email: str,
    subject: str,
    body_text: str,
) -> dict[str, str]:
    """Deliver email via SMTP and persist delivery status with retries."""
    status, error_message, delivered_at = send_smtp_email_sync(
        to_email=to_email,
        subject=subject,
        body_text=body_text,
    )

    engine = create_engine(settings.sync_database_url, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine)
    try:
        with SessionLocal() as session:
            delivery = session.execute(
                select(NotificationDelivery).where(
                    NotificationDelivery.id == uuid.UUID(delivery_id)
                )
            ).scalar_one_or_none()
            if delivery is not None:
                delivery.delivery_status = status
                delivery.error_message = error_message
                delivery.delivered_at = delivered_at or (
                    datetime.now(timezone.utc) if status == "sent" else None
                )
                if status == "failed":
                    delivery.retry_count += 1
                session.commit()
    finally:
        engine.dispose()

    if status == "failed" and self.request.retries < self.max_retries:
        raise self.retry(exc=RuntimeError(error_message or "SMTP delivery failure"))

    return {"delivery_id": delivery_id, "status": status}


@celery_app.task(
    bind=True,
    name="tnpsc.knowledge.ingest_document",
    max_retries=2,
    default_retry_delay=20,
    time_limit=600,
)
def ingest_document_task(self, job_id: str) -> dict[str, str]:
    """Run the 10-step document ingestion pipeline asynchronously in Celery."""
    from app.services.ingestion_pipeline_service import IngestionPipelineService

    async def _run() -> str:
        session_factory = get_session_factory()
        async with session_factory() as session:
            job = await IngestionPipelineService(session).process_document_version(
                job_id=uuid.UUID(job_id)
            )
            return job.status

    final_status = asyncio.run(_run())
    return {"job_id": job_id, "status": final_status}


@celery_app.task(
    bind=True,
    name="tnpsc.knowledge.sync_source",
    max_retries=1,
    time_limit=300,
)
def sync_knowledge_source_task(self, source_id: str, actor_id: str | None = None) -> dict[str, str]:
    """Run controlled official source discovery & import asynchronously."""
    from app.services.source_discovery_service import SourceDiscoveryService

    async def _run() -> str:
        session_factory = get_session_factory()
        async with session_factory() as session:
            log = await SourceDiscoveryService(session).sync_source(
                source_id=uuid.UUID(source_id),
                actor_id=uuid.UUID(actor_id) if actor_id else None,
            )
            return log.status

    status = asyncio.run(_run())
    return {"source_id": source_id, "status": status}


@celery_app.task(
    bind=True,
    name="tnpsc.learning.generate_bulk_content",
    max_retries=1,
    time_limit=900,
)
def generate_bulk_content_task(self, job_id: str) -> dict[str, str]:
    """Execute bulk study material draft generation job asynchronously via Celery."""
    from app.services.student_learning_service import StudentLearningService

    async def _run() -> str:
        session_factory = get_session_factory()
        async with session_factory() as session:
            job = await StudentLearningService(session).run_bulk_generation_job(
                job_id=uuid.UUID(job_id)
            )
            return job.status

    status = asyncio.run(_run())
    return {"job_id": job_id, "status": status}


@celery_app.task(
    bind=True,
    name="tnpsc.exams.reconcile_expired_attempts",
    max_retries=1,
    time_limit=300,
)
def reconcile_expired_attempts_task(self) -> dict[str, int]:
    """Auto-submit any IN_PROGRESS examination attempts whose server deadline has passed."""
    from datetime import datetime, timezone
    from sqlalchemy import select
    from app.models.exam_attempt import AttemptStatus, ExamAttempt
    from app.services.exam_engine_service import ExamEngineService

    async def _run() -> int:
        session_factory = get_session_factory()
        async with session_factory() as session:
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

    submitted_count = asyncio.run(_run())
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

    async def _run() -> str:
        session_factory = get_session_factory()
        async with session_factory() as session:
            job = await ExamEngineService(session).regrade_test_version(
                test_id=uuid.UUID(test_id),
                reason=reason,
                actor_id=uuid.UUID(actor_id),
            )
            return job.status

    status = asyncio.run(_run())
    return {"test_id": test_id, "status": status}


@celery_app.task(
    bind=True,
    name="tnpsc.analytics.recalculate_student",
    max_retries=2,
    time_limit=300,
)
def recalculate_student_analytics_task(self, student_id: str) -> dict[str, str]:
    """Idempotent background recalculation of student subject/topic mastery & streaks."""
    from app.services.analytics_service import AnalyticsService

    async def _run() -> dict:
        session_factory = get_session_factory()
        async with session_factory() as session:
            svc = AnalyticsService(session)
            res = await svc.recalculate_subject_and_topic_mastery(student_id=uuid.UUID(student_id))
            await svc.recompute_daily_activity_and_streak(student_id=uuid.UUID(student_id))
            await session.commit()
            return res

    asyncio.run(_run())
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

    async def _run() -> None:
        session_factory = get_session_factory()
        async with session_factory() as session:
            svc = AdaptiveEngineService(session)
            sid = uuid.UUID(student_id)
            await svc.identify_knowledge_gaps(student_id=sid)
            await svc.calculate_topic_priorities(student_id=sid)

    asyncio.run(_run())
    return {"student_id": student_id, "status": "COMPLETED"}


@celery_app.task(
    bind=True,
    name="tnpsc.adaptive.process_due_revisions_and_missed_tasks",
    max_retries=1,
    time_limit=300,
)
def process_due_revisions_and_missed_tasks(self) -> dict[str, int]:
    """Mark expired revision schedules OVERDUE and past-due pending tasks MISSED idempotently."""
    from datetime import datetime, timezone
    from sqlalchemy import update
    from app.models.adaptive_learning import (
        RevisionSchedule,
        RevisionStatus,
        StudyPlanTask,
        StudyTaskStatus,
    )

    async def _run() -> tuple[int, int]:
        session_factory = get_session_factory()
        async with session_factory() as session:
            now = datetime.now(timezone.utc)
            r1 = await session.execute(
                update(RevisionSchedule)
                .where(
                    RevisionSchedule.next_review_at <= now,
                    RevisionSchedule.status.in_([RevisionStatus.NEW.value, RevisionStatus.REVIEWED.value]),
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

    due_cnt, missed_cnt = asyncio.run(_run())
    return {"marked_due": due_cnt, "marked_missed": missed_cnt}


@celery_app.task(
    bind=True,
    name="tnpsc.current_affairs.sync_all_sources",
    max_retries=1,
    time_limit=300,
)
def sync_current_affairs_sources_task(self) -> dict[str, int]:
    """Scheduled ingestion of active official current affairs RSS/API sources."""
    from sqlalchemy import select
    from app.models.current_affairs import CurrentAffairsSource
    from app.services.current_affairs_service import CurrentAffairsService

    async def _run() -> int:
        session_factory = get_session_factory()
        async with session_factory() as session:
            sources = (
                await session.execute(
                    select(CurrentAffairsSource).where(CurrentAffairsSource.is_active.is_(True))
                )
            ).scalars().all()
            svc = CurrentAffairsService(session)
            total = 0
            for s in sources:
                res = await svc.sync_source(source_id=s.id)
                total += int(res.get("imported", 0))
            return total

    imported = asyncio.run(_run())
    return {"imported_articles": imported}
