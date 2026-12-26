"""Idempotent 10-step asynchronous document ingestion, review, publication, and reindexing service."""

from datetime import date, datetime, timezone
import uuid

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.models.audit_log import AuditLog
from app.models.knowledge import (
    ContentReviewHistory,
    ContentReviewStatus,
    DocumentChunk,
    DocumentEmbedding,
    DocumentPage,
    DocumentVersion,
    IngestionJob,
    ProcessingStatus,
    SourceAuthority,
    SourceDocument,
)
from app.models.syllabus import ExamCategory
from app.services.ai_service import (
    AIService,
    ClassifiedDocumentOutput,
    ExtractedSyllabusOutput,
)
from app.services.document_extraction_service import (
    chunk_extracted_pages,
    detect_tamil_or_english,
    extract_document_pages,
    validate_uploaded_document,
)
from app.services.storage_service import StorageService

logger = get_logger(__name__)


class IngestionPipelineService:
    """Manages document registration, idempotent ingestion execution, review, and publication."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.storage = StorageService()
        self.ai = AIService(session)

    async def register_uploaded_document(
        self,
        *,
        filename: str,
        content: bytes,
        title: str,
        document_type: str,
        source_authority: str = SourceAuthority.OFFICIAL_TNPSC.value,
        exam_category_id: uuid.UUID | None = None,
        subject_id: uuid.UUID | None = None,
        original_language: str = "en",
        source_url: str | None = None,
        notification_number: str | None = None,
        publication_date: date | None = None,
        examination_year: int | None = None,
        description: str | None = None,
        source_id: uuid.UUID | None = None,
        uploaded_by: uuid.UUID | None = None,
    ) -> tuple[SourceDocument, DocumentVersion, IngestionJob]:
        """Step 1: Validate, checksum-deduplicate, store privately in MinIO, and queue ingestion job."""
        ext, mime_type, checksum = validate_uploaded_document(filename, content)

        existing = (
            await self.session.execute(
                select(SourceDocument).where(SourceDocument.checksum == checksum)
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError(
                f"Duplicate document detected (checksum matches '{existing.title}')."
            )

        doc_id = uuid.uuid4()
        storage_path = self.storage.upload_knowledge_document(
            document_id=doc_id,
            version_number=1,
            ext=ext,
            mime_type=mime_type,
            content=content,
        )

        doc = SourceDocument(
            id=doc_id,
            source_id=source_id,
            exam_category_id=exam_category_id,
            subject_id=subject_id,
            title=title.strip(),
            description=description,
            document_type=document_type,
            original_language=original_language,
            source_authority=source_authority,
            source_url=source_url,
            notification_number=notification_number,
            publication_date=publication_date,
            examination_year=examination_year,
            storage_path=storage_path,
            file_size=len(content),
            mime_type=mime_type,
            checksum=checksum,
            uploaded_by=uploaded_by,
            processing_status=ProcessingStatus.QUEUED.value,
            verification_status=ContentReviewStatus.PENDING_REVIEW.value,
            publication_status=ContentReviewStatus.DRAFT.value,
        )
        self.session.add(doc)
        await self.session.flush()

        doc_version = DocumentVersion(
            document_id=doc.id,
            version_number=1,
            storage_path=storage_path,
            checksum=checksum,
            change_description="Initial upload",
        )
        self.session.add(doc_version)
        await self.session.flush()

        job = IngestionJob(
            document_version_id=doc_version.id,
            job_type="FULL_INGESTION",
            status=ProcessingStatus.QUEUED.value,
            progress_percentage=5,
            current_step="QUEUED",
        )
        self.session.add(job)
        self.session.add(
            AuditLog(
                actor_user_id=uploaded_by,
                action="KNOWLEDGE_DOCUMENT_UPLOADED",
                resource_type="source_document",
                resource_id=str(doc.id),
                sanitized_metadata={"title": doc.title, "document_type": doc.document_type},
            )
        )
        await self.session.commit()
        await self.session.refresh(doc)
        await self.session.refresh(doc_version)
        await self.session.refresh(job)
        return doc, doc_version, job

    async def process_document_version(
        self,
        *,
        job_id: uuid.UUID,
        run_ai_enrichment: bool = True,
    ) -> IngestionJob:
        """Execute Steps 2–9 idempotently for a queued/retried ingestion job."""
        job = (
            await self.session.execute(select(IngestionJob).where(IngestionJob.id == job_id))
        ).scalar_one_or_none()
        if job is None:
            raise NotFoundError("Ingestion job not found.")

        if job.cancel_requested:
            job.status = ProcessingStatus.FAILED.value
            job.error_message = "Cancelled by administrator."
            job.completed_at = datetime.now(timezone.utc)
            await self.session.commit()
            return job

        doc_version = (
            await self.session.execute(
                select(DocumentVersion).where(DocumentVersion.id == job.document_version_id)
            )
        ).scalar_one()
        doc = (
            await self.session.execute(
                select(SourceDocument).where(SourceDocument.id == doc_version.document_id)
            )
        ).scalar_one()

        job.started_at = datetime.now(timezone.utc)
        job.error_message = None

        try:
            # Read private stored bytes
            stored = self.storage.read_knowledge_document(doc_version.storage_path)
            if stored is None:
                raise RuntimeError("Stored document bytes could not be retrieved from storage.")
            raw_bytes, _ = stored
            ext = doc_version.storage_path.rsplit(".", 1)[-1].lower()

            # Step 2 & 3: Extraction + conditional OCR
            doc.processing_status = ProcessingStatus.EXTRACTING_TEXT.value
            job.status = ProcessingStatus.EXTRACTING_TEXT.value
            job.current_step = "EXTRACTING_TEXT"
            job.progress_percentage = 20
            await self.session.commit()

            pages = extract_document_pages(ext, raw_bytes)
            has_ocr = any(p.extraction_method in {"PADDLEOCR", "TESSERACT_OCR"} for p in pages)
            if has_ocr:
                doc.processing_status = ProcessingStatus.OCR_PROCESSING.value
                job.status = ProcessingStatus.OCR_PROCESSING.value
                job.current_step = "OCR_PROCESSING"
                job.progress_percentage = 40

            # Idempotent replacement of pages
            await self.session.execute(
                delete(DocumentPage).where(DocumentPage.document_version_id == doc_version.id)
            )
            ocr_scores: list[float] = []
            for p in pages:
                if p.ocr_confidence is not None:
                    ocr_scores.append(p.ocr_confidence)
                self.session.add(
                    DocumentPage(
                        document_version_id=doc_version.id,
                        page_number=p.page_number,
                        extracted_text=p.text,
                        extraction_method=p.extraction_method,
                        ocr_confidence=p.ocr_confidence,
                        low_confidence_flag=p.low_confidence_flag,
                        has_tables=p.has_tables,
                        has_images=p.has_images,
                    )
                )

            job.total_pages = len(pages)
            job.processed_pages = len(pages)
            if ocr_scores:
                doc.ocr_avg_confidence = round(sum(ocr_scores) / len(ocr_scores), 2)

            combined_text = "\n\n".join(p.text for p in pages if p.text.strip())
            if combined_text:
                doc.original_language = detect_tamil_or_english(combined_text)

            # Step 5 & 6: Deterministic + Gemini Classification & Structured Extraction
            ai_notes: list[str] = []
            if run_ai_enrichment and self.settings.is_gemini_configured and combined_text:
                try:
                    doc.processing_status = ProcessingStatus.CLASSIFYING.value
                    job.status = ProcessingStatus.CLASSIFYING.value
                    job.current_step = "CLASSIFYING"
                    job.progress_percentage = 55
                    await self.session.commit()

                    classified = await self.ai.generate_structured(
                        untrusted_document_text=combined_text[:12000],
                        task_instruction=(
                            "Classify this TNPSC educational document. Identify examination_code, "
                            "document_type, examination_year, stage_name, subject_code, language, "
                            "notification_number, and uncertain=true if any field cannot be verified."
                        ),
                        response_schema=ClassifiedDocumentOutput,
                        operation_type="DOCUMENT_CLASSIFICATION",
                        content_checksum=doc.checksum,
                    )
                    doc.ai_classification_uncertain = classified.uncertain
                    if not doc.exam_category_id and classified.examination_code:
                        cat = (
                            await self.session.execute(
                                select(ExamCategory).where(
                                    ExamCategory.code == classified.examination_code
                                )
                            )
                        ).scalar_one_or_none()
                        if cat is not None:
                            doc.exam_category_id = cat.id
                    if not doc.examination_year and classified.examination_year:
                        doc.examination_year = classified.examination_year
                    if not doc.notification_number and classified.notification_number:
                        doc.notification_number = classified.notification_number

                    doc.processing_status = ProcessingStatus.STRUCTURING.value
                    job.status = ProcessingStatus.STRUCTURING.value
                    job.current_step = "STRUCTURING"
                    job.progress_percentage = 65
                    await self.session.commit()

                    if doc.document_type in ("OFFICIAL_SYLLABUS", "EXAM_NOTIFICATION", "EXAM_PATTERN"):
                        structured = await self.ai.generate_structured(
                            untrusted_document_text=combined_text[:24000],
                            task_instruction=(
                                "Extract structured TNPSC syllabus details from this document. "
                                "Preserve exact Tamil/English text; return null for undetermined fields."
                            ),
                            response_schema=ExtractedSyllabusOutput,
                            operation_type="SYLLABUS_STRUCTURING",
                            content_checksum=doc.checksum,
                        )
                        doc.ai_structured_data = structured.model_dump()
                except Exception as ai_exc:
                    # Preserve extracted pages & chunks when Gemini is unavailable or quota-limited
                    logger.warning(
                        "Gemini enrichment skipped/deferred; preserving extracted text",
                        extra={"extra_fields": {"error": str(ai_exc)}},
                    )
                    doc.ai_classification_uncertain = True
                    ai_notes.append(f"AI enrichment deferred: {str(ai_exc)[:200]}")
            elif not self.settings.is_gemini_configured:
                doc.ai_classification_uncertain = True
                ai_notes.append("Gemini API key not configured; AI classification/embeddings deferred.")

            # Step 7: Content Chunking (Idempotent replacement)
            doc.processing_status = ProcessingStatus.CHUNKING.value
            job.status = ProcessingStatus.CHUNKING.value
            job.current_step = "CHUNKING"
            job.progress_percentage = 78
            await self.session.commit()

            # Remove prior chunks (cascades prior embeddings cleanly)
            await self.session.execute(
                delete(DocumentChunk).where(DocumentChunk.document_version_id == doc_version.id)
            )
            generated_chunks = chunk_extracted_pages(pages)
            chunk_rows: list[DocumentChunk] = []
            for ch in generated_chunks:
                row = DocumentChunk(
                    document_version_id=doc_version.id,
                    chunk_index=ch.chunk_index,
                    content=ch.content,
                    start_page=ch.start_page,
                    end_page=ch.end_page,
                    section_title=ch.section_title,
                    language=ch.language,
                    token_count=ch.token_count,
                    content_checksum=ch.content_checksum,
                    chunk_metadata={
                        "document_title": doc.title,
                        "document_type": doc.document_type,
                        "source_authority": doc.source_authority,
                    },
                )
                self.session.add(row)
                chunk_rows.append(row)
            await self.session.flush()
            job.generated_chunks = len(chunk_rows)

            # Step 8: Gemini Embeddings (if API key configured)
            if run_ai_enrichment and self.settings.is_gemini_configured and chunk_rows:
                try:
                    doc.processing_status = ProcessingStatus.GENERATING_EMBEDDINGS.value
                    job.status = ProcessingStatus.GENERATING_EMBEDDINGS.value
                    job.current_step = "GENERATING_EMBEDDINGS"
                    job.progress_percentage = 90
                    await self.session.commit()

                    vectors = await self.ai.embed_texts(
                        [c.content for c in chunk_rows],
                        task_type="RETRIEVAL_DOCUMENT",
                        operation_type="CHUNK_EMBEDDING",
                    )
                    for c_row, vec in zip(chunk_rows, vectors):
                        self.session.add(
                            DocumentEmbedding(
                                chunk_id=c_row.id,
                                embedding=vec,
                                embedding_provider="google-gemini",
                                embedding_model=self.settings.GEMINI_EMBEDDING_MODEL,
                                embedding_dimensions=self.settings.GEMINI_EMBEDDING_DIMENSIONS,
                                content_checksum=c_row.content_checksum,
                                index_version=1,
                                is_active=True,
                            )
                        )
                    job.generated_embeddings = len(vectors)
                except Exception as emb_exc:
                    logger.warning(
                        "Embedding generation deferred; chunks preserved",
                        extra={"extra_fields": {"error": str(emb_exc)}},
                    )
                    ai_notes.append(f"Embeddings deferred: {str(emb_exc)[:200]}")

            # Step 9 & 10: Ready for human review (never auto-publish)
            doc.processing_status = ProcessingStatus.READY_FOR_REVIEW.value
            job.status = ProcessingStatus.READY_FOR_REVIEW.value
            job.current_step = "READY_FOR_REVIEW"
            job.progress_percentage = 100
            job.completed_at = datetime.now(timezone.utc)
            if ai_notes:
                job.error_message = " | ".join(ai_notes)
            await self.session.commit()
            return job
        except Exception as exc:
            logger.exception("Ingestion job failed", exc_info=exc)
            doc.processing_status = ProcessingStatus.FAILED.value
            job.status = ProcessingStatus.FAILED.value
            job.current_step = "FAILED"
            job.error_message = str(exc)[:500]
            job.completed_at = datetime.now(timezone.utc)
            await self.session.commit()
            return job

    async def review_document(
        self,
        *,
        document_id: uuid.UUID,
        actor_id: uuid.UUID,
        decision: str,
        notes: str | None = None,
    ) -> SourceDocument:
        """Approve, reject, publish, or archive a document with immutable review audit trail."""
        doc = (
            await self.session.execute(
                select(SourceDocument).where(SourceDocument.id == document_id)
            )
        ).scalar_one_or_none()
        if doc is None:
            raise NotFoundError("Document not found.")

        prev_ver = doc.verification_status
        prev_pub = doc.publication_status

        if decision == "APPROVE":
            doc.verification_status = ContentReviewStatus.VERIFIED.value
        elif decision == "REJECT":
            doc.verification_status = ContentReviewStatus.REJECTED.value
            doc.publication_status = ContentReviewStatus.DRAFT.value
        elif decision == "PUBLISH":
            if doc.verification_status != ContentReviewStatus.VERIFIED.value:
                doc.verification_status = ContentReviewStatus.VERIFIED.value
            doc.publication_status = ContentReviewStatus.PUBLISHED.value
            doc.processing_status = ProcessingStatus.PUBLISHED.value
        elif decision == "ARCHIVE":
            doc.publication_status = ContentReviewStatus.ARCHIVED.value
            doc.processing_status = ProcessingStatus.ARCHIVED.value
            # Prevent stale embeddings from being retrieved after archival
            ver_ids = [
                v
                for v in (
                    await self.session.execute(
                        select(DocumentVersion.id).where(DocumentVersion.document_id == doc.id)
                    )
                )
                .scalars()
                .all()
            ]
            if ver_ids:
                chunk_ids = [
                    c
                    for c in (
                        await self.session.execute(
                            select(DocumentChunk.id).where(
                                DocumentChunk.document_version_id.in_(ver_ids)
                            )
                        )
                    )
                    .scalars()
                    .all()
                ]
                if chunk_ids:
                    await self.session.execute(
                        update(DocumentEmbedding)
                        .where(DocumentEmbedding.chunk_id.in_(chunk_ids))
                        .values(is_active=False)
                    )
        else:
            raise ConflictError(f"Unsupported review decision: {decision}")

        if notes:
            doc.review_notes = notes.strip()

        self.session.add(
            ContentReviewHistory(
                resource_type="source_document",
                resource_id=str(doc.id),
                previous_status=f"{prev_ver}/{prev_pub}",
                new_status=f"{doc.verification_status}/{doc.publication_status}",
                reviewed_by=actor_id,
                review_notes=notes,
            )
        )
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action=f"KNOWLEDGE_DOCUMENT_{decision}",
                resource_type="source_document",
                resource_id=str(doc.id),
                sanitized_metadata={"notes": notes} if notes else None,
            )
        )
        await self.session.commit()
        await self.session.refresh(doc)
        return doc

    async def reindex_document(self, *, document_id: uuid.UUID, actor_id: uuid.UUID) -> IngestionJob:
        """Safely re-generate embeddings for latest document version with zero-downtime activation."""
        doc = (
            await self.session.execute(
                select(SourceDocument).where(SourceDocument.id == document_id)
            )
        ).scalar_one_or_none()
        if doc is None:
            raise NotFoundError("Document not found.")

        latest_ver = (
            await self.session.execute(
                select(DocumentVersion)
                .where(DocumentVersion.document_id == doc.id)
                .order_by(DocumentVersion.version_number.desc())
            )
        ).scalars().first()
        if latest_ver is None:
            raise NotFoundError("Document version not found.")

        chunks = list(
            (
                await self.session.execute(
                    select(DocumentChunk)
                    .where(DocumentChunk.document_version_id == latest_ver.id)
                    .order_by(DocumentChunk.chunk_index.asc())
                )
            )
            .scalars()
            .all()
        )

        job = IngestionJob(
            document_version_id=latest_ver.id,
            job_type="REINDEX",
            status=ProcessingStatus.GENERATING_EMBEDDINGS.value,
            progress_percentage=50,
            current_step="REINDEXING",
            generated_chunks=len(chunks),
            started_at=datetime.now(timezone.utc),
        )
        self.session.add(job)
        await self.session.flush()

        if chunks and self.settings.is_gemini_configured:
            try:
                vectors = await self.ai.embed_texts(
                    [c.content for c in chunks],
                    task_type="RETRIEVAL_DOCUMENT",
                    operation_type="REINDEX_EMBEDDING",
                )
                chunk_ids = [c.id for c in chunks]
                # Find next index_version and activate new embeddings atomically before retiring old
                max_ver = int(
                    (
                        await self.session.execute(
                            select(DocumentEmbedding.index_version)
                            .where(DocumentEmbedding.chunk_id.in_(chunk_ids))
                            .order_by(DocumentEmbedding.index_version.desc())
                        )
                    )
                    .scalars()
                    .first()
                    or 0
                )
                next_ver = max_ver + 1

                for c_row, vec in zip(chunks, vectors):
                    self.session.add(
                        DocumentEmbedding(
                            chunk_id=c_row.id,
                            embedding=vec,
                            embedding_provider="google-gemini",
                            embedding_model=self.settings.GEMINI_EMBEDDING_MODEL,
                            embedding_dimensions=self.settings.GEMINI_EMBEDDING_DIMENSIONS,
                            content_checksum=c_row.content_checksum,
                            index_version=next_ver,
                            is_active=True,
                        )
                    )
                await self.session.flush()
                await self.session.execute(
                    update(DocumentEmbedding)
                    .where(
                        DocumentEmbedding.chunk_id.in_(chunk_ids),
                        DocumentEmbedding.index_version < next_ver,
                    )
                    .values(is_active=False)
                )
                job.generated_embeddings = len(vectors)
                job.status = ProcessingStatus.READY_FOR_REVIEW.value
                job.current_step = "COMPLETED"
                job.progress_percentage = 100
            except Exception as exc:
                job.status = ProcessingStatus.FAILED.value
                job.error_message = str(exc)[:500]
        else:
            job.status = ProcessingStatus.READY_FOR_REVIEW.value
            job.progress_percentage = 100
            job.current_step = "DEFERRED_NO_GEMINI_KEY"
            job.error_message = "Gemini API key not configured; existing chunks preserved."

        job.completed_at = datetime.now(timezone.utc)
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="KNOWLEDGE_DOCUMENT_REINDEXED",
                resource_type="source_document",
                resource_id=str(doc.id),
            )
        )
        await self.session.commit()
        await self.session.refresh(job)
        return job
