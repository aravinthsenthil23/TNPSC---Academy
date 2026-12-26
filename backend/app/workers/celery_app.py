"""Background workers entrypoint re-exporting Celery app and all registered tasks."""

from app.workers.app import celery_app, ping_worker
from app.workers.tasks import (
    generate_bulk_content_task,
    ingest_document_task,
    process_due_revisions_and_missed_tasks,
    recalculate_adaptive_learning_task,
    recalculate_student_analytics_task,
    reconcile_expired_attempts_task,
    regrade_test_version_task,
    send_email_notification_task,
    sync_current_affairs_sources_task,
    sync_knowledge_source_task,
)

__all__ = [
    "celery_app",
    "generate_bulk_content_task",
    "ingest_document_task",
    "ping_worker",
    "process_due_revisions_and_missed_tasks",
    "recalculate_adaptive_learning_task",
    "recalculate_student_analytics_task",
    "reconcile_expired_attempts_task",
    "regrade_test_version_task",
    "send_email_notification_task",
    "sync_current_affairs_sources_task",
    "sync_knowledge_source_task",
]
