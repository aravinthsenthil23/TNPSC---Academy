"""Celery application configuration and shared async execution helper."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

from celery import Celery
from celery.schedules import crontab
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_session_factory

T = TypeVar("T")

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
    beat_schedule={
        "reconcile-expired-exam-attempts": {
            "task": "tnpsc.exams.reconcile_expired_attempts",
            "schedule": 60.0,
        },
        "process-due-revisions-and-missed-tasks": {
            "task": "tnpsc.adaptive.process_due_revisions_and_missed_tasks",
            "schedule": crontab(minute="*/15"),
        },
        "sync-current-affairs-sources": {
            "task": "tnpsc.current_affairs.sync_all_sources",
            "schedule": crontab(minute=0, hour="*/6"),
        },
    },
)


def run_with_async_session(fn: Callable[[AsyncSession], Awaitable[T]]) -> T:
    """Execute an async worker coroutine inside an isolated AsyncSession."""

    async def _runner() -> T:
        session_factory = get_session_factory()
        async with session_factory() as session:
            return await fn(session)

    return asyncio.run(_runner())


@celery_app.task(name="tnpsc.system.ping")
def ping_worker() -> dict[str, str]:
    """Lightweight worker health verification task."""
    return {"status": "pong", "service": settings.APP_NAME}
