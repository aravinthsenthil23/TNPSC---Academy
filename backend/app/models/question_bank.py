"""Phase 5 ORM models for the Centralized Question Bank, Versioning, Answer Keys, Imports & Statistics."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class QuestionSourceType(StrEnum):
    """Provenance classification for every question."""

    OFFICIAL_PREVIOUS_YEAR = "OFFICIAL_PREVIOUS_YEAR"
    MANUALLY_CREATED = "MANUALLY_CREATED"
    AI_GENERATED = "AI_GENERATED"
    VERIFIED_EDUCATIONAL = "VERIFIED_EDUCATIONAL"
    IMPORTED_REFERENCE = "IMPORTED_REFERENCE"


class QuestionType(StrEnum):
    """Supported question formats and grading strategies."""

    SINGLE_MCQ = "SINGLE_MCQ"
    MULTIPLE_ANSWER = "MULTIPLE_ANSWER"
    TRUE_FALSE = "TRUE_FALSE"
    ASSERTION_REASON = "ASSERTION_REASON"
    STATEMENT_BASED = "STATEMENT_BASED"
    MATCH_FOLLOWING = "MATCH_FOLLOWING"
    NUMERICAL = "NUMERICAL"
    COMPREHENSION = "COMPREHENSION"
    IMAGE_BASED = "IMAGE_BASED"
    TABLE_BASED = "TABLE_BASED"
    MATH_APTITUDE = "MATH_APTITUDE"
    DESCRIPTIVE = "DESCRIPTIVE"


class QuestionDifficulty(StrEnum):
    """Standardized difficulty levels."""

    EASY = "EASY"
    MEDIUM = "MEDIUM"
    HARD = "HARD"
    ADVANCED = "ADVANCED"


class QuestionBank(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Centralized question entity integrated with Phase 3 syllabus and Phase 4 PYQs."""

    __tablename__ = "question_bank"

    question_code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(40), default=QuestionSourceType.MANUALLY_CREATED.value, nullable=False, index=True
    )
    source_question_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("previous_year_questions.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )
    exam_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    syllabus_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("syllabus_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    exam_stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_stages.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("subjects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("topics.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    subtopic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("subtopics.id", ondelete="SET NULL"),
        nullable=True,
    )
    difficulty_level: Mapped[str] = mapped_column(
        String(24), default=QuestionDifficulty.MEDIUM.value, nullable=False, index=True
    )
    question_type: Mapped[str] = mapped_column(
        String(32), default=QuestionType.SINGLE_MCQ.value, nullable=False, index=True
    )
    original_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    publication_status: Mapped[str] = mapped_column(
        String(32), default="DRAFT", nullable=False, index=True
    )
    current_published_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    previous_exam_year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    original_question_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    versions: Mapped[list["QuestionVersion"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuestionVersion.version_number.desc()",
    )
    reviews: Mapped[list["QuestionReviewHistory"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuestionReviewHistory.created_at.desc()",
    )


class QuestionVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable versioned content snapshot of a question in the bank."""

    __tablename__ = "question_versions"
    __table_args__ = (
        UniqueConstraint("question_id", "version_number", name="uq_question_version"),
    )

    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("question_bank.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    question_text_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    question_text_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_marks: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), default=Decimal("1.50"), nullable=False
    )
    negative_marks: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), default=Decimal("0.00"), nullable=False
    )
    scoring_configuration: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    media_urls: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    table_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True
    )
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    ai_generated_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_REVIEW", nullable=False, index=True
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    question: Mapped["QuestionBank"] = relationship(back_populates="versions")
    options: Mapped[list["QuestionOption"]] = relationship(
        back_populates="question_version",
        cascade="all, delete-orphan",
        order_by="QuestionOption.display_order.asc()",
    )
    answer_keys: Mapped[list["QuestionAnswerKey"]] = relationship(
        back_populates="question_version",
        cascade="all, delete-orphan",
        order_by="QuestionAnswerKey.created_at.desc()",
    )


class QuestionOption(UUIDPrimaryKeyMixin, Base):
    """Answer option bound to a specific QuestionVersion."""

    __tablename__ = "question_options"
    __table_args__ = (
        UniqueConstraint("question_version_id", "option_label", name="uq_qv_option_label"),
    )

    question_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("question_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    option_label: Mapped[str] = mapped_column(String(16), nullable=False)
    option_text_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    option_text_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_order_sensitive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    question_version: Mapped["QuestionVersion"] = relationship(back_populates="options")


class QuestionAnswerKey(UUIDPrimaryKeyMixin, Base):
    """Authorized scoring key for a QuestionVersion supporting multi-answer, partial, and cancelled."""

    __tablename__ = "question_answer_keys"

    question_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("question_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    answer_key_type: Mapped[str] = mapped_column(String(40), default="EXPERT_VERIFIED", nullable=False)
    accepted_answers: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_cancelled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    scoring_rule: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_REVIEW", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    question_version: Mapped["QuestionVersion"] = relationship(back_populates="answer_keys")


class QuestionReviewHistory(UUIDPrimaryKeyMixin, Base):
    """Auditable editorial decision log for question reviews and publications."""

    __tablename__ = "question_review_history"

    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("question_bank.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("question_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decision: Mapped[str] = mapped_column(String(40), nullable=False)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    question: Mapped["QuestionBank"] = relationship(back_populates="reviews")


class QuestionGenerationJob(UUIDPrimaryKeyMixin, Base):
    """Tracks Gemini AI question draft generation jobs."""

    __tablename__ = "question_generation_jobs"

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    configuration: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    total_requested: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    generated_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    insufficient_source_topics: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="QUEUED", nullable=False, index=True)
    token_usage: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class QuestionImportJob(UUIDPrimaryKeyMixin, Base):
    """Tracks CSV/Excel bulk question import batches and rejected row reports."""

    __tablename__ = "question_import_jobs"

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), nullable=False)
    total_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    imported_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    validation_report: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    rejected_rows: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class QuestionStatistic(UUIDPrimaryKeyMixin, Base):
    """Observed item quality analytics computed strictly from evaluated attempts."""

    __tablename__ = "question_statistics"

    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("question_bank.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incorrect_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unanswered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_response_seconds: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    option_distribution: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    feedback_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    observed_difficulty: Mapped[str | None] = mapped_column(String(24), nullable=True)
    discrimination_index: Mapped[float | None] = mapped_column(Float, nullable=True)
    needs_review_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
