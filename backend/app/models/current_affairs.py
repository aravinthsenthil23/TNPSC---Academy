"""Phase 9 ORM models: Current Affairs Intelligence, Quizzes, Monthly Compilations & Notification Preferences."""

from datetime import date, datetime
from enum import StrEnum
import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class CurrentAffairsCategory(StrEnum):
    TAMIL_NADU = "TAMIL_NADU"
    NATIONAL = "NATIONAL"
    INTERNATIONAL = "INTERNATIONAL"
    INDIAN_POLITY = "INDIAN_POLITY"
    ECONOMY = "ECONOMY"
    SCIENCE_TECH = "SCIENCE_TECH"
    ENVIRONMENT = "ENVIRONMENT"
    GOVERNMENT_SCHEMES = "GOVERNMENT_SCHEMES"
    EDUCATION = "EDUCATION"
    HEALTHCARE = "HEALTHCARE"
    AGRICULTURE = "AGRICULTURE"
    AWARDS_HONOURS = "AWARDS_HONOURS"
    SPORTS = "SPORTS"
    APPOINTMENTS = "APPOINTMENTS"
    IMPORTANT_DAYS = "IMPORTANT_DAYS"
    REPORTS_INDEXES = "REPORTS_INDEXES"
    GOVERNMENT_POLICIES = "GOVERNMENT_POLICIES"
    BUDGET_ECONOMY = "BUDGET_ECONOMY"


class CurrentAffairsSource(UUIDPrimaryKeyMixin, Base):
    """Verified official current affairs source registry."""

    __tablename__ = "current_affairs_sources"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="RSS", nullable=False)
    base_url: Mapped[str] = mapped_column(Text, nullable=False)
    feed_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    authority_level: Mapped[str] = mapped_column(String(64), default="OFFICIAL_GOV", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sync_interval_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class CurrentAffairsArticle(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured, human-reviewed bilingual TNPSC current affairs article."""

    __tablename__ = "current_affairs_articles"

    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("current_affairs_sources.id", ondelete="SET NULL"), nullable=True
    )
    title_en: Mapped[str] = mapped_column(String(350), nullable=False, index=True)
    title_ta: Mapped[str | None] = mapped_column(String(350), nullable=True)
    category: Mapped[str] = mapped_column(String(64), default="TAMIL_NADU", nullable=False, index=True)
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    original_published_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    event_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    original_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    summary_en: Mapped[str] = mapped_column(Text, nullable=False)
    summary_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_facts: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    revision_points: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    syllabus_topic_ids: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    exam_category_ids: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    content_checksum: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_REVIEW", nullable=False, index=True
    )
    publication_status: Mapped[str] = mapped_column(
        String(32), default="DRAFT", nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CurrentAffairsQuiz(UUIDPrimaryKeyMixin, Base):
    """Daily, weekly, or monthly current affairs quiz configuration."""

    __tablename__ = "current_affairs_quizzes"

    title: Mapped[str] = mapped_column(String(250), nullable=False)
    quiz_type: Mapped[str] = mapped_column(String(32), default="DAILY", nullable=False)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    exam_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True
    )
    quiz_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    publication_status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class CurrentAffairsQuizQuestion(UUIDPrimaryKeyMixin, Base):
    """Verified current affairs MCQ linked to an article and event date."""

    __tablename__ = "current_affairs_quiz_questions"

    quiz_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("current_affairs_quizzes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    article_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("current_affairs_articles.id", ondelete="SET NULL"), nullable=True
    )
    question_text_en: Mapped[str] = mapped_column(Text, nullable=False)
    question_text_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    options: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    accepted_answers: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    explanation_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="PENDING_REVIEW", nullable=False)


class CurrentAffairsCompilation(UUIDPrimaryKeyMixin, Base):
    """Generated monthly current affairs PDF compilation."""

    __tablename__ = "current_affairs_compilations"
    __table_args__ = (UniqueConstraint("year", "month", "language", name="uq_ca_compilation_yml"),)

    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    article_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    storage_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    generated_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class NotificationPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-user notification channel, quiet hours & category opt-out preferences."""

    __tablename__ = "notification_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    quiet_hours_start: Mapped[str | None] = mapped_column(String(8), nullable=True)
    quiet_hours_end: Mapped[str | None] = mapped_column(String(8), nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)
    disabled_categories: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
