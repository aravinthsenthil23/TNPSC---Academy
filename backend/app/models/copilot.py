"""Phase 6 AI Copilot, Conversational Memory, Prompt Registry & Quiz ORM models."""

from datetime import datetime
from enum import StrEnum
import uuid

from sqlalchemy import (
    JSON,
    Boolean,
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

from app.db.base import Base, UUIDPrimaryKeyMixin, utc_now


class CopilotMode(StrEnum):
    """Supported Copilot response modes."""

    AUTO = "AUTO"
    GENERAL_ASSISTANT = "GENERAL_ASSISTANT"
    TNPSC_TUTOR = "TNPSC_TUTOR"
    EXPLAIN_SIMPLY = "EXPLAIN_SIMPLY"
    DEEP_LEARNING = "DEEP_LEARNING"
    MATHEMATICS_TUTOR = "MATHEMATICS_TUTOR"
    QUICK_REVISION = "QUICK_REVISION"
    QUIZ_MODE = "QUIZ_MODE"
    DOCUMENT_ASSISTANT = "DOCUMENT_ASSISTANT"
    EXAM_REVIEW = "EXAM_REVIEW"


class AIConversation(UUIDPrimaryKeyMixin, Base):
    """User-owned Copilot conversation thread."""

    __tablename__ = "ai_conversations"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), default="New Conversation", nullable=False)
    conversation_type: Mapped[str] = mapped_column(String(48), default="GENERAL", nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    selected_mode: Mapped[str] = mapped_column(
        String(48), default=CopilotMode.AUTO.value, nullable=False
    )
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False, index=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    messages: Mapped[list["AIMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="AIMessage.created_at"
    )
    summaries: Mapped[list["AIConversationSummary"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )
    attachments: Mapped[list["AIAttachment"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )


class AIMessage(UUIDPrimaryKeyMixin, Base):
    """Persisted message supporting parent-child branching and token telemetry."""

    __tablename__ = "ai_messages"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_messages.id", ondelete="SET NULL"), nullable=True
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False)  # user | assistant | system
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_format: Mapped[str] = mapped_column(String(24), default="markdown", nullable=False)
    message_status: Mapped[str] = mapped_column(
        String(32), default="COMPLETED", nullable=False
    )  # COMPLETED | PARTIAL | CANCELLED | FAILED
    model_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    prompt_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_prompt_versions.id", ondelete="SET NULL"), nullable=True
    )
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    follow_up_suggestions: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )

    conversation: Mapped[AIConversation] = relationship(back_populates="messages")
    sources: Mapped[list["AIMessageSource"]] = relationship(
        back_populates="message", cascade="all, delete-orphan"
    )


class AIMessageSource(UUIDPrimaryKeyMixin, Base):
    """Traceable citation attached to an assistant response."""

    __tablename__ = "ai_message_sources"

    message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True
    )
    document_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_versions.id", ondelete="SET NULL"), nullable=True
    )
    document_chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_chunks.id", ondelete="SET NULL"), nullable=True
    )
    source_title: Mapped[str] = mapped_column(String(500), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    source_page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    supporting_passage: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_authority: Mapped[str | None] = mapped_column(String(120), nullable=True)
    relevance_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    message: Mapped[AIMessage] = relationship(back_populates="sources")


class AIConversationSummary(UUIDPrimaryKeyMixin, Base):
    """Rolling conversation summary preserving original messages untouched."""

    __tablename__ = "ai_conversation_summaries"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    summarized_through_message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_messages.id", ondelete="SET NULL"), nullable=True
    )
    summary_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    conversation: Mapped[AIConversation] = relationship(back_populates="summaries")


class AIAttachment(UUIDPrimaryKeyMixin, Base):
    """Private student-uploaded document or image scoped to user & conversation."""

    __tablename__ = "ai_attachments"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_conversations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_messages.id", ondelete="SET NULL"), nullable=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    processing_status: Mapped[str] = mapped_column(
        String(32), default="PROCESSED", nullable=False
    )  # PENDING | PROCESSED | FAILED | QUARANTINED
    extracted_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    conversation: Mapped[AIConversation | None] = relationship(back_populates="attachments")
    chunks: Mapped[list["AIAttachmentChunk"]] = relationship(
        back_populates="attachment", cascade="all, delete-orphan"
    )


class AIAttachmentChunk(UUIDPrimaryKeyMixin, Base):
    """Extracted text chunks from private student attachments."""

    __tablename__ = "ai_attachment_chunks"

    attachment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_attachments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source_page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    embedding_reference: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    attachment: Mapped[AIAttachment] = relationship(back_populates="chunks")


class AIStudentMemory(UUIDPrimaryKeyMixin, Base):
    """Student-controlled learning preferences and explicit study goals."""

    __tablename__ = "ai_student_memory"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    memory_type: Mapped[str] = mapped_column(
        String(48), nullable=False
    )  # PREFERRED_LANGUAGE | EXPLANATION_STYLE | TARGET_EXAM | LEARNING_PREFERENCE | STUDY_GOAL
    memory_value: Mapped[str] = mapped_column(Text, nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    user_confirmed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AIUsageLimit(UUIDPrimaryKeyMixin, Base):
    """Configurable per-user or per-role AI request & token quotas."""

    __tablename__ = "ai_usage_limits"

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    role_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    daily_request_limit: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    monthly_request_limit: Mapped[int] = mapped_column(Integer, default=2000, nullable=False)
    daily_token_limit: Mapped[int] = mapped_column(Integer, default=250000, nullable=False)
    monthly_token_limit: Mapped[int] = mapped_column(Integer, default=3000000, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class AIFeedback(UUIDPrimaryKeyMixin, Base):
    """Student helpful/unhelpful/issue feedback on Copilot responses."""

    __tablename__ = "ai_feedback"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_messages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feedback_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # HELPFUL | UNHELPFUL | REPORT_ISSUE
    feedback_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    feedback_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class AIPromptTemplate(UUIDPrimaryKeyMixin, Base):
    """Version-controlled prompt template registry for Copilot categories."""

    __tablename__ = "ai_prompt_templates"

    prompt_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    prompt_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    active_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    versions: Mapped[list["AIPromptVersion"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )


class AIPromptVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable version of an AI prompt template."""

    __tablename__ = "ai_prompt_versions"
    __table_args__ = (
        UniqueConstraint("prompt_template_id", "version_number", name="uq_prompt_template_version"),
    )

    prompt_template_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_prompt_templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    prompt_content: Mapped[str] = mapped_column(Text, nullable=False)
    configuration: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default="DRAFT", nullable=False
    )  # DRAFT | APPROVED | ACTIVE | ARCHIVED
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    template: Mapped[AIPromptTemplate] = relationship(back_populates="versions")


class AISavedResource(UUIDPrimaryKeyMixin, Base):
    """Links Copilot messages to private student notes, bookmarks, or flashcard decks."""

    __tablename__ = "ai_saved_resources"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    message_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_messages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # PERSONAL_NOTE | BOOKMARK | FLASHCARD_DECK | REVISION_GUIDE
    resource_reference: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class AIQuizSession(UUIDPrimaryKeyMixin, Base):
    """Interactive conversational quiz session (separate from formal mock exams)."""

    __tablename__ = "ai_quiz_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_conversations.id", ondelete="SET NULL"), nullable=True
    )
    exam_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True
    )
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    difficulty_level: Mapped[str] = mapped_column(String(24), default="MEDIUM", nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    completed_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    practice_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="IN_PROGRESS", nullable=False)
    questions_payload: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    responses: Mapped[list["AIQuizResponse"]] = relationship(
        back_populates="quiz_session", cascade="all, delete-orphan"
    )


class AIQuizResponse(UUIDPrimaryKeyMixin, Base):
    """Individual question response inside an interactive Copilot quiz session."""

    __tablename__ = "ai_quiz_responses"

    quiz_session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_quiz_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_reference: Mapped[str] = mapped_column(String(128), nullable=False)
    user_answer: Mapped[str] = mapped_column(Text, nullable=False)
    evaluation_status: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # CORRECT | INCORRECT | HINT_REQUESTED
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    quiz_session: Mapped[AIQuizSession] = relationship(back_populates="responses")


class AIRequestTrace(UUIDPrimaryKeyMixin, Base):
    """Operational trace of Copilot orchestrator routing (never stores hidden chain-of-thought)."""

    __tablename__ = "ai_request_traces"

    request_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ai_conversations.id", ondelete="SET NULL"), nullable=True
    )
    selected_intent: Mapped[str] = mapped_column(String(64), nullable=False)
    selected_strategy: Mapped[str] = mapped_column(String(64), nullable=False)
    selected_model: Mapped[str] = mapped_column(String(80), nullable=False)
    retrieval_result_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tool_call_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    execution_status: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )


class AIPlatformSetting(UUIDPrimaryKeyMixin, Base):
    """Admin-configurable AI Copilot platform controls."""

    __tablename__ = "ai_platform_settings"

    setting_key: Mapped[str] = mapped_column(String(64), unique=True, default="default", nullable=False)
    copilot_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    enabled_modes: Mapped[list[str]] = mapped_column(
        JSON, default=lambda: [m.value for m in CopilotMode], nullable=False
    )
    default_model: Mapped[str] = mapped_column(String(80), default="gemini-4-hydrogen", nullable=False)
    reasoning_model: Mapped[str] = mapped_column(String(80), default="gemini-2.5-pro", nullable=False)
    daily_request_limit: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    monthly_request_limit: Mapped[int] = mapped_column(Integer, default=2000, nullable=False)
    global_monthly_token_budget: Mapped[int] = mapped_column(Integer, default=5000000, nullable=False)
    max_upload_size_mb: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    allowed_file_types: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: ["pdf", "docx", "txt", "md", "csv", "xlsx", "png", "jpg", "jpeg"],
        nullable=False,
    )
    search_grounding_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, default=180, nullable=False)
    fallback_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    feedback_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
