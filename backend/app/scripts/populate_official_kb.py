"""Controlled official TNPSC knowledge source discovery and verification runner."""

import asyncio
import json

from sqlalchemy import select

from app.core.seed import ensure_rbac_and_examinations
from app.db.session import get_session_factory
from app.models.knowledge import DocumentVersion, IngestionJob, KnowledgeSource, SourceDocument
from app.services.ingestion_pipeline_service import IngestionPipelineService
from app.services.source_discovery_service import SourceDiscoveryService


async def main() -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        await ensure_rbac_and_examinations(session)
        await session.commit()

        sources = list(
            (
                await session.execute(
                    select(KnowledgeSource)
                    .where(KnowledgeSource.source_authority == "OFFICIAL_TNPSC")
                    .order_by(KnowledgeSource.source_name.asc())
                )
            )
            .scalars()
            .all()
        )

        discovery = SourceDiscoveryService(session)
        pipeline = IngestionPipelineService(session)

        sync_reports = []
        for src in sources:
            log = await discovery.sync_source(source_id=src.id)
            sync_reports.append(
                {
                    "source_name": src.source_name,
                    "source_url": src.source_url,
                    "status": log.status,
                    "discovered_count": log.discovered_count,
                    "downloaded_count": log.downloaded_count,
                    "skipped_duplicate_count": log.skipped_duplicate_count,
                    "failed_count": log.failed_count,
                    "details": log.details,
                }
            )

        # Process any newly queued documents synchronously for baseline verification
        queued_docs = list(
            (
                await session.execute(
                    select(SourceDocument).where(SourceDocument.processing_status == "QUEUED")
                )
            )
            .scalars()
            .all()
        )
        processed_docs = []
        for doc in queued_docs[:10]:
            ver = (
                await session.execute(
                    select(DocumentVersion)
                    .where(DocumentVersion.document_id == doc.id)
                    .order_by(DocumentVersion.version_number.desc())
                )
            ).scalars().first()
            job_row = None
            if ver is not None:
                job_row = (
                    await session.execute(
                        select(IngestionJob)
                        .where(IngestionJob.document_version_id == ver.id)
                        .order_by(IngestionJob.created_at.desc())
                    )
                ).scalars().first()
            if job_row is None:
                continue

            try:
                job = await pipeline.process_document_version(job_id=job_row.id)
                processed_docs.append(
                    {
                        "document_id": str(doc.id),
                        "title": doc.title,
                        "source_url": doc.source_url,
                        "job_status": job.status,
                        "total_pages": job.total_pages,
                        "generated_chunks": job.generated_chunks,
                        "generated_embeddings": job.generated_embeddings,
                        "error_message": job.error_message,
                    }
                )
            except Exception as exc:
                processed_docs.append(
                    {
                        "document_id": str(doc.id),
                        "title": doc.title,
                        "source_url": doc.source_url,
                        "job_status": "ERROR",
                        "error_message": str(exc),
                    }
                )

        print(
            json.dumps(
                {
                    "official_sources_tested": len(sources),
                    "sync_reports": sync_reports,
                    "documents_processed": processed_docs,
                },
                indent=2,
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
