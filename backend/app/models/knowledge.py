"""Phase 3 Knowledge Sources, Documents, Chunks, Embeddings, Ingestion Jobs & RAG Logs."""

from datetime import date, datetime
from enum import StrEnum
import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.db.types import EmbeddingVector


class SourceAuthority(StrEnum):
    OFFICIAL_TNPSC = "OFFICIAL_TNPSC"
    OFFICIAL_GOVERNMENT = "OFFICIAL_GOVERNMENT"
    VERIFIED_EDUCATIONAL = "VERIFIED_EDUCATIONAL"
    THIRD_PARTY_REFERENCE = "THIRD_PARTY_REFERENCE"
    AI_GENERATED = "AI_GENERATED"
    UNVERIFIED = "UNVERIFIED"


class ProcessingStatus(StrEnum):
    UPLOADED = "UPLOADED"
    VALIDATING = "VALIDATING"
    QUEUED = "QUEUED"
    EXTRACTING_TEXT = "EXTRACTING_TEXT"
    OCR_PROCESSING = "OCR_PROCESSING"
    CLASSIFYING = "CLASSIFYING"
    STRUCTURING = "STRUCTURING"
    CHUNKING = "CHUNKING"
    GENERATING_EMBEDDINGS = "GENERATING_EMBEDDINGS"
    READY_FOR_REVIEW = "READY_FOR_REVIEW"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    QUARANTINED = "QUARANTINED"
    ARCHIVED = "ARCHIVED"


class ContentReviewStatus(StrEnum):
    DRAFT = "DRAFT"
    PENDING_REVIEW = "PENDING_REVIEW"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class KnowledgeSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Administrator-managed registry of approved official & educational sources."""

    __tablename__ = "knowledge_sources"

    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    allowed_domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    source_authority: Mapped[str] = mapped_column(
        String(40), default=SourceAuthority.OFFICIAL_TNPSC.value, nullable=False
    )
    synchronization_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    synchronization_schedule: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)


class SourceSyncLog(UUIDPrimaryKeyMixin, Base):
    """Audit log of automated official source discovery runs."""

    __tablename__ = "source_sync_logs"

    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    discovered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    downloaded_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class SourceDocument(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Master knowledge document metadata with checksum deduplication & lifecycle status."""

    __tablename__ = "source_documents"

    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_sources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    exam_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("subjects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    title_ta: Mapped[str | None] = mapped_column(String(300), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    original_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    source_authority: Mapped[str] = mapped_column(
        String(40), default=SourceAuthority.OFFICIAL_TNPSC.value, nullable=False
    )
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    notification_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    examination_year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    processing_status: Mapped[str] = mapped_column(
        String(32), default=ProcessingStatus.UPLOADED.value, nullable=False, index=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default=ContentReviewStatus.PENDING_REVIEW.value, nullable=False, index=True
    )
    publication_status: Mapped[str] = mapped_column(
        String(32), default=ContentReviewStatus.DRAFT.value, nullable=False, index=True
    )
    translation_status: Mapped[str] = mapped_column(String(32), default="NOT_REQUIRED", nullable=False)
    translation_source: Mapped[str] = mapped_column(String(32), default="ORIGINAL", nullable=False)
    ocr_avg_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    ai_structured_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ai_classification_uncertain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    versions: Mapped[list["DocumentVersion"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentVersion.version_number.desc()",
    )


class DocumentVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable version snapshot of a stored document."""

    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "version_number", name="uq_doc_version_num"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_documents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    change_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    document: Mapped[SourceDocument] = relationship(back_populates="versions")
    pages: Mapped[list["DocumentPage"]] = relationship(
        back_populates="document_version",
        cascade="all, delete-orphan",
        order_by="DocumentPage.page_number",
    )
    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="document_version",
        cascade="all, delete-orphan",
        order_by="DocumentChunk.chunk_index",
    )


class DocumentPage(UUIDPrimaryKeyMixin, Base):
    """Page-level extracted text and OCR confidence record."""

    __tablename__ = "document_pages"
    __table_args__ = (
        UniqueConstraint("document_version_id", "page_number", name="uq_doc_page_num"),
    )

    document_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    extraction_method: Mapped[str] = mapped_column(String(32), default="PYMUPDF", nullable=False)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    low_confidence_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_tables: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_images: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extraction_status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)

    document_version: Mapped[DocumentVersion] = relationship(back_populates="pages")


class DocumentChunk(UUIDPrimaryKeyMixin, Base):
    """Semantic/heading-aware knowledge chunk preserving page and section citations."""

    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("document_version_id", "chunk_index", name="uq_doc_chunk_idx"),
    )

    document_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    start_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section_title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_checksum: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    chunk_metadata: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    document_version: Mapped[DocumentVersion] = relationship(back_populates="chunks")
    embeddings: Mapped[list["DocumentEmbedding"]] = relationship(
        back_populates="chunk", cascade="all, delete-orphan"
    )


class DocumentEmbedding(UUIDPrimaryKeyMixin, Base):
    """pgvector embedding tied to model version, dimensions, and transactional index activation."""

    __tablename__ = "document_embeddings"

    chunk_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document_chunks.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    embedding: Mapped[list[float]] = mapped_column(EmbeddingVector(768), nullable=False)
    embedding_provider: Mapped[str] = mapped_column(String(32), default="google-gemini", nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(80), nullable=False)
    embedding_dimensions: Mapped[int] = mapped_column(Integer, default=768, nullable=False)
    content_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    index_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    chunk: Mapped[DocumentChunk] = relationship(back_populates="embeddings")


class DocumentTopicMapping(UUIDPrimaryKeyMixin, Base):
    """Links source documents to syllabus hierarchy nodes."""

    __tablename__ = "document_topic_mappings"

    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_documents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("units.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    subtopic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subtopics.id", ondelete="SET NULL"), nullable=True
    )
    classification_method: Mapped[str] = mapped_column(String(32), default="MANUAL", nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_REVIEW", nullable=False
    )


class IngestionJob(UUIDPrimaryKeyMixin, Base):
    """Idempotent asynchronous document ingestion job progress record."""

    __tablename__ = "ingestion_jobs"

    document_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    job_type: Mapped[str] = mapped_column(String(40), default="FULL_INGESTION", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=ProcessingStatus.QUEUED.value, nullable=False, index=True
    )
    progress_percentage: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_step: Mapped[str] = mapped_column(String(64), default="QUEUED", nullable=False)
    total_pages: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    processed_pages: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    generated_chunks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    generated_embeddings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ContentReviewHistory(UUIDPrimaryKeyMixin, Base):
    """Audit trail of content verification & publication decisions."""

    __tablename__ = "content_review_history"

    resource_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class KnowledgeSearchLog(UUIDPrimaryKeyMixin, Base):
    """Tracks student and admin retrieval queries, filters, and latency."""

    __tablename__ = "knowledge_search_logs"

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    search_query: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    search_filters: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    result_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    response_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_admin_test: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class AIUsageLog(UUIDPrimaryKeyMixin, Base):
    """Tracks Gemini API calls, token counts, latency, errors, and estimated cost."""

    __tablename__ = "ai_usage_logs"

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    operation_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cached_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    request_status: Mapped[str] = mapped_column(String(32), nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    first_token_latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimated_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    provider_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    content_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )


class RagEvalCase(UUIDPrimaryKeyMixin, Base):
    """Reviewed Tamil & English evaluation dataset for Recall@K and MRR tracking."""

    __tablename__ = "rag_eval_cases"

    question: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    expected_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True
    )
    expected_topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    expected_keywords: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
