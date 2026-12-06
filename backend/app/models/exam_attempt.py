"""Phase 5 ORM models for Server-Controlled Attempts, Answers, Results, Regrading & Leaderboards."""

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

from app.db.base import Base, UUIDPrimaryKeyMixin, utc_now


class AttemptStatus(StrEnum):
    """Authorized student examination attempt lifecycle."""

    CREATED = "CREATED"
    IN_PROGRESS = "IN_PROGRESS"
    SUBMITTED = "SUBMITTED"
    AUTO_SUBMITTED = "AUTO_SUBMITTED"
    EVALUATING = "EVALUATING"
    AWAITING_MANUAL_EVALUATION = "AWAITING_MANUAL_EVALUATION"
    EVALUATED = "EVALUATED"
    EXPIRED = "EXPIRED"
    INVALIDATED = "INVALIDATED"


class ExamAttempt(UUIDPrimaryKeyMixin, Base):
    """Server-authoritative examination attempt with UTC deadline."""

    __tablename__ = "exam_attempts"
    __table_args__ = (
        UniqueConstraint(
            "student_id", "test_version_id", "attempt_number", name="uq_student_test_attempt_num"
        ),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    test_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_versions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    schedule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("test_schedules.id", ondelete="SET NULL"), nullable=True
    )
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(36), default=AttemptStatus.IN_PROGRESS.value, nullable=False, index=True
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submission_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    current_question_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    snapshots: Mapped[list["AttemptQuestionSnapshot"]] = relationship(
        back_populates="attempt",
        cascade="all, delete-orphan",
        order_by="AttemptQuestionSnapshot.display_order.asc()",
    )
    answers: Mapped[list["AttemptAnswer"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )
    results: Mapped[list["ExamResult"]] = relationship(
        back_populates="attempt",
        cascade="all, delete-orphan",
        order_by="ExamResult.result_version.desc()",
    )


class AttemptQuestionSnapshot(UUIDPrimaryKeyMixin, Base):
    """Per-attempt question order, option order, and scoring snapshot."""

    __tablename__ = "attempt_question_snapshots"

    attempt_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    test_question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("test_questions.id", ondelete="RESTRICT"), nullable=False
    )
    section_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("test_sections.id", ondelete="SET NULL"), nullable=True
    )
    question_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("question_versions.id", ondelete="RESTRICT"), nullable=False
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False)
    option_order: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    scoring_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    attempt: Mapped["ExamAttempt"] = relationship(back_populates="snapshots")


class AttemptAnswer(UUIDPrimaryKeyMixin, Base):
    """Idempotent, version-guarded student response row."""

    __tablename__ = "attempt_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "attempt_question_id", name="uq_attempt_question_ans"),
    )

    attempt_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attempt_question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("attempt_question_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    response_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_marked_for_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_visited: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    response_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    time_spent_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    attempt: Mapped["ExamAttempt"] = relationship(back_populates="answers")


class AttemptActivityLog(UUIDPrimaryKeyMixin, Base):
    """Examination session telemetry and integrity review signals."""

    __tablename__ = "attempt_activity_logs"

    attempt_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    event_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_integrity_signal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ExamResult(UUIDPrimaryKeyMixin, Base):
    """Versioned, exact Decimal examination evaluation result."""

    __tablename__ = "exam_results"
    __table_args__ = (
        UniqueConstraint("attempt_id", "result_version", name="uq_attempt_result_ver"),
    )

    attempt_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    result_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_latest: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    total_marks: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    maximum_marks: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    percentage: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), default=Decimal("0.00"), nullable=False
    )
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incorrect_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unanswered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accuracy: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), default=Decimal("0.00"), nullable=False
    )
    time_taken_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    qualification_status: Mapped[str] = mapped_column(String(32), default="NA", nullable=False)
    evaluation_status: Mapped[str] = mapped_column(String(36), default="EVALUATED", nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    attempt: Mapped["ExamAttempt"] = relationship(back_populates="results")
    question_breakdowns: Mapped[list["ResultQuestionBreakdown"]] = relationship(
        back_populates="result", cascade="all, delete-orphan"
    )
    section_breakdowns: Mapped[list["ResultSectionBreakdown"]] = relationship(
        back_populates="result", cascade="all, delete-orphan"
    )


class ResultQuestionBreakdown(UUIDPrimaryKeyMixin, Base):
    """Per-question evaluation trace inside an ExamResult."""

    __tablename__ = "result_question_breakdowns"

    result_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attempt_question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("attempt_question_snapshots.id", ondelete="CASCADE"),
        nullable=False,
    )
    response_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    answer_key_reference: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    evaluation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    marks_awarded: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), default=Decimal("0.00"), nullable=False
    )
    maximum_marks: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), default=Decimal("0.00"), nullable=False
    )
    scoring_details: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    result: Mapped["ExamResult"] = relationship(back_populates="question_breakdowns")


class ResultSectionBreakdown(UUIDPrimaryKeyMixin, Base):
    """Per-section marks and qualification summary."""

    __tablename__ = "result_section_breakdowns"

    result_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("test_sections.id", ondelete="CASCADE"), nullable=False
    )
    marks_awarded: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    maximum_marks: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    accuracy: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), default=Decimal("0.00"), nullable=False
    )
    qualification_status: Mapped[str] = mapped_column(String(32), default="NA", nullable=False)

    result: Mapped["ExamResult"] = relationship(back_populates="section_breakdowns")


class DescriptiveSubmission(UUIDPrimaryKeyMixin, Base):
    """Descriptive text/attachment submission with manual evaluator rubric & optional AI feedback."""

    __tablename__ = "descriptive_submissions"

    attempt_answer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("attempt_answers.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    answer_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    attachment_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluation_status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    evaluated_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    marks_awarded: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    evaluator_comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_feedback: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ResultRevisionHistory(UUIDPrimaryKeyMixin, Base):
    """Preserves immutable audit link whenever an exam is regraded."""

    __tablename__ = "result_revision_history"

    attempt_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_result_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_results.id", ondelete="CASCADE"), nullable=False
    )
    revised_result_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_results.id", ondelete="CASCADE"), nullable=False
    )
    revision_reason: Mapped[str] = mapped_column(Text, nullable=False)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudentMistake(UUIDPrimaryKeyMixin, Base):
    """Student mistake notebook entry linked from result review."""

    __tablename__ = "student_mistakes"
    __table_args__ = (UniqueConstraint("student_id", "question_id", name="uq_student_mistake_q"),)

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("question_bank.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_attempts.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class ExaminationRegradingJob(UUIDPrimaryKeyMixin, Base):
    """Idempotent background re-evaluation job record."""

    __tablename__ = "examination_regrading_jobs"

    test_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("test_versions.id", ondelete="CASCADE"), nullable=False
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    affected_attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    regraded_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="QUEUED", nullable=False)
    summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LeaderboardEntry(UUIDPrimaryKeyMixin, Base):
    """Comparable examination-specific ranking entry."""

    __tablename__ = "leaderboard_entries"
    __table_args__ = (
        UniqueConstraint("test_version_id", "student_id", name="uq_leaderboard_test_student"),
    )

    test_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_attempts.id", ondelete="CASCADE"), nullable=False
    )
    result_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_results.id", ondelete="CASCADE"), nullable=False
    )
    rank_position: Mapped[int] = mapped_column(Integer, nullable=False)
    total_marks: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    accuracy: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    time_taken_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    is_public_opt_in: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
