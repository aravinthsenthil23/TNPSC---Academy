"""Domain-organized Celery task modules."""

from app.workers.tasks.analytics import (
    process_due_revisions_and_missed_tasks,
    recalculate_adaptive_learning_task,
    recalculate_student_analytics_task,
)
from app.workers.tasks.current_affairs import sync_current_affairs_sources_task
from app.workers.tasks.exams import (
    reconcile_expired_attempts_task,
    regrade_test_version_task,
)
from app.workers.tasks.knowledge import (
    generate_bulk_content_task,
    ingest_document_task,
    sync_knowledge_source_task,
)
from app.workers.tasks.notifications import send_email_notification_task

__all__ = [
    "generate_bulk_content_task",
    "ingest_document_task",
    "process_due_revisions_and_missed_tasks",
    "recalculate_adaptive_learning_task",
    "recalculate_student_analytics_task",
    "reconcile_expired_attempts_task",
    "regrade_test_version_task",
    "send_email_notification_task",
    "sync_current_affairs_sources_task",
    "sync_knowledge_source_task",
]
