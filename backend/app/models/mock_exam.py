"""Phase 5 ORM models for Mock Tests, Immutable Test Versions, Sections, Schedules & Assignments."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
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


class TestType(StrEnum):
    """Mock examination categories supported by the platform."""

    FULL_LENGTH = "FULL_LENGTH"
    SUBJECT_WISE = "SUBJECT_WISE"
    TOPIC_WISE = "TOPIC_WISE"
    PREVIOUS_YEAR_PAPER = "PREVIOUS_YEAR_PAPER"
    DAILY_QUIZ = "DAILY_QUIZ"
    WEEKLY_ASSESSMENT = "WEEKLY_ASSESSMENT"
    GRAND_MOCK = "GRAND_MOCK"
    CUSTOM_PRACTICE = "CUSTOM_PRACTICE"
    AI_PRACTICE = "AI_PRACTICE"


class TestLifecycleStatus(StrEnum):
    """Examination template & schedule lifecycle states."""

    DRAFT = "DRAFT"
    UNDER_REVIEW = "UNDER_REVIEW"
    PUBLISHED = "PUBLISHED"
    SCHEDULED = "SCHEDULED"
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"
    ARCHIVED = "ARCHIVED"
    CANCELLED = "CANCELLED"


class ResultReleasePolicy(StrEnum):
    """Controls when student scores and protected answer keys are revealed."""

    IMMEDIATE = "IMMEDIATE"
    AFTER_DEADLINE = "AFTER_DEADLINE"
    MANUAL_ADMIN = "MANUAL_ADMIN"


class TestTemplate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Top-level examination metadata container."""

    __tablename__ = "test_templates"

    title_en: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    title_ta: Mapped[str | None] = mapped_column(String(300), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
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
    source_pyq_paper_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("previous_year_papers.id", ondelete="SET NULL"),
        nullable=True,
    )
    test_type: Mapped[str] = mapped_column(
        String(40), default=TestType.SUBJECT_WISE.value, nullable=False, index=True
    )
    difficulty_level: Mapped[str] = mapped_column(String(24), default="MEDIUM", nullable=False)
    visibility: Mapped[str] = mapped_column(
        String(32), default="ALL_APPROVED", nullable=False, index=True
    )
    is_official_pattern_simulation: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default=TestLifecycleStatus.DRAFT.value, nullable=False, index=True
    )
    current_published_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    versions: Mapped[list["TestVersion"]] = relationship(
        back_populates="test",
        cascade="all, delete-orphan",
        order_by="TestVersion.version_number.desc()",
    )
    assignments: Mapped[list["TestAssignment"]] = relationship(
        back_populates="test", cascade="all, delete-orphan"
    )


class TestVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable examination snapshot binding sections, questions, timing, and scoring rules."""

    __tablename__ = "test_versions"
    __table_args__ = (UniqueConstraint("test_id", "version_number", name="uq_test_version"),)

    test_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_marks: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    duration_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    instructions_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    instructions_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    scoring_configuration: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    access_configuration: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    result_release_policy: Mapped[str] = mapped_column(
        String(32), default=ResultReleasePolicy.IMMEDIATE.value, nullable=False
    )
    published_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    test: Mapped["TestTemplate"] = relationship(back_populates="versions")
    sections: Mapped[list["TestSection"]] = relationship(
        back_populates="test_version",
        cascade="all, delete-orphan",
        order_by="TestSection.section_order.asc()",
    )
    test_questions: Mapped[list["TestQuestion"]] = relationship(
        back_populates="test_version",
        cascade="all, delete-orphan",
        order_by="TestQuestion.question_order.asc()",
    )
    schedules: Mapped[list["TestSchedule"]] = relationship(
        back_populates="test_version",
        cascade="all, delete-orphan",
        order_by="TestSchedule.starts_at.desc()",
    )


class TestSection(UUIDPrimaryKeyMixin, Base):
    """Section configuration within a TestVersion (e.g., General Tamil, General Studies)."""

    __tablename__ = "test_sections"

    test_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    section_name_ta: Mapped[str | None] = mapped_column(String(200), nullable=True)
    section_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    question_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    maximum_marks: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evaluation_rules: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    test_version: Mapped["TestVersion"] = relationship(back_populates="sections")


class TestQuestion(UUIDPrimaryKeyMixin, Base):
    """Pinned question version & scoring rule inside an immutable TestVersion."""

    __tablename__ = "test_questions"
    __table_args__ = (
        UniqueConstraint("test_version_id", "question_order", name="uq_test_ver_q_order"),
    )

    test_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_sections.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    question_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("question_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    answer_key_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("question_answer_keys.id", ondelete="SET NULL"),
        nullable=True,
    )
    question_order: Mapped[int] = mapped_column(Integer, nullable=False)
    marks: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("1.50"), nullable=False)
    negative_marks: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), default=Decimal("0.00"), nullable=False
    )
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scoring_configuration: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    test_version: Mapped["TestVersion"] = relationship(back_populates="test_questions")


class TestSchedule(UUIDPrimaryKeyMixin, Base):
    """Scheduled availability window and release policy for a TestVersion."""

    __tablename__ = "test_schedules"

    test_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    result_release_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="SCHEDULED", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    test_version: Mapped["TestVersion"] = relationship(back_populates="schedules")


class TestAssignment(UUIDPrimaryKeyMixin, Base):
    """Explicit student assignment for targeted tests."""

    __tablename__ = "test_assignments"
    __table_args__ = (
        UniqueConstraint("test_id", "student_id", name="uq_test_student_assign"),
    )

    test_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    test: Mapped["TestTemplate"] = relationship(back_populates="assignments")
