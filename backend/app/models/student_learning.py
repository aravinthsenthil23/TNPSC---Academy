"""Phase 4 ORM models for Flashcards, Bookmarks, Personal Notes, Highlights, Progress, Feedback & Bulk AI Jobs."""

from datetime import datetime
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

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class FlashcardDeck(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Topic-aligned collection of revision flashcards."""

    __tablename__ = "flashcard_decks"

    title: Mapped[str] = mapped_column(String(250), nullable=False, index=True)
    title_ta: Mapped[str | None] = mapped_column(String(250), nullable=True)
    category: Mapped[str] = mapped_column(String(60), default="DEFINITIONS", nullable=False)
    exam_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True
    )
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True
    )
    language: Mapped[str] = mapped_column(String(16), default="both", nullable=False)
    publication_status: Mapped[str] = mapped_column(
        String(32), default="DRAFT", nullable=False, index=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_REVIEW", nullable=False
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    cards: Mapped[list["Flashcard"]] = relationship(
        back_populates="deck", cascade="all, delete-orphan"
    )


class Flashcard(UUIDPrimaryKeyMixin, Base):
    """Individual bilingual flashcard item."""

    __tablename__ = "flashcards"

    deck_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("flashcard_decks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_en: Mapped[str] = mapped_column(Text, nullable=False)
    question_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    answer_en: Mapped[str] = mapped_column(Text, nullable=False)
    answer_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty: Mapped[str] = mapped_column(String(32), default="STANDARD", nullable=False)
    source_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_REVIEW", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    deck: Mapped["FlashcardDeck"] = relationship(back_populates="cards")


class FlashcardReview(UUIDPrimaryKeyMixin, Base):
    """Student flashcard review telemetry for Phase 8 spaced-repetition foundation."""

    __tablename__ = "flashcard_reviews"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    flashcard_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("flashcards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    review_result: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class Bookmark(UUIDPrimaryKeyMixin, Base):
    """Unified student bookmark strictly isolated per student."""

    __tablename__ = "bookmarks"
    __table_args__ = (
        UniqueConstraint("student_id", "resource_type", "resource_id", name="uq_student_bookmark"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    resource_id: Mapped[str] = mapped_column(String(120), nullable=False)
    title_snapshot: Mapped[str | None] = mapped_column(String(300), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class PersonalNote(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Private student notes organized by collection and tags."""

    __tablename__ = "personal_notes"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_type: Mapped[str | None] = mapped_column(String(48), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    collection_name: Mapped[str] = mapped_column(String(120), default="General", nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    selected_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class StudentHighlight(UUIDPrimaryKeyMixin, Base):
    """Private highlights anchored to immutable published study material versions."""

    __tablename__ = "student_highlights"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    study_material_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("study_material_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    selected_text: Mapped[str] = mapped_column(Text, nullable=False)
    anchor_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    highlight_color: Mapped[str] = mapped_column(String(24), default="yellow", nullable=False)
    annotation: Mapped[str | None] = mapped_column(Text, nullable=True)
    anchor_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ReadingProgress(UUIDPrimaryKeyMixin, Base):
    """Explicit reading progress tracking (never auto-completes on open)."""

    __tablename__ = "reading_progress"
    __table_args__ = (
        UniqueConstraint("student_id", "resource_type", "resource_id", name="uq_student_progress"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    resource_id: Mapped[str] = mapped_column(String(120), nullable=False)
    last_position: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    progress_status: Mapped[str] = mapped_column(
        String(32), default="IN_PROGRESS", nullable=False, index=True
    )
    active_reading_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_accessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StudyActivityLog(UUIDPrimaryKeyMixin, Base):
    """Append-only student learning activity log for Phase 7 analytics."""

    __tablename__ = "study_activity_logs"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(120), nullable=False)
    activity_type: Mapped[str] = mapped_column(String(48), default="READ", nullable=False)
    active_duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ContentFeedback(UUIDPrimaryKeyMixin, Base):
    """Student-reported educational content accuracy/translation/formatting issues."""

    __tablename__ = "content_feedback"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(120), nullable=False)
    resource_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    feedback_category: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_status: Mapped[str] = mapped_column(
        String(32), default="OPEN", nullable=False, index=True
    )
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_history: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ContentGenerationJob(UUIDPrimaryKeyMixin, Base):
    """Tracks bulk AI study material, revision, flashcard, and PYQ explanation generation jobs."""

    __tablename__ = "content_generation_jobs"

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    generation_type: Mapped[str] = mapped_column(String(60), nullable=False)
    generation_configuration: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    total_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_duplicates: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="QUEUED", nullable=False, index=True)
    token_usage: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    results_summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

