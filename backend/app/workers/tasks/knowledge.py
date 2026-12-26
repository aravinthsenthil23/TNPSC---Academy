"""Knowledge base ingestion, source sync, and bulk content generation tasks."""

import uuid

from app.workers.app import celery_app, run_with_async_session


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

    async def _run(session) -> str:
        job = await IngestionPipelineService(session).process_document_version(
            job_id=uuid.UUID(job_id)
        )
        return job.status

    final_status = run_with_async_session(_run)
    return {"job_id": job_id, "status": final_status}


@celery_app.task(
    bind=True,
    name="tnpsc.knowledge.sync_source",
    max_retries=1,
    time_limit=300,
)
def sync_knowledge_source_task(
    self, source_id: str, actor_id: str | None = None
) -> dict[str, str]:
    """Run controlled official source discovery & import asynchronously."""
    from app.services.source_discovery_service import SourceDiscoveryService

    async def _run(session) -> str:
        log = await SourceDiscoveryService(session).sync_source(
            source_id=uuid.UUID(source_id),
            actor_id=uuid.UUID(actor_id) if actor_id else None,
        )
        return log.status

    status = run_with_async_session(_run)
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

    async def _run(session) -> str:
        job = await StudentLearningService(session).run_bulk_generation_job(
            job_id=uuid.UUID(job_id)
        )
        return job.status

    status = run_with_async_session(_run)
    return {"job_id": job_id, "status": status}
