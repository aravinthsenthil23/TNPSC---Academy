"""Phase 8 ORM models: Adaptive Learning, Study Planner, Spaced Repetition & Adaptive Practice."""

from datetime import date, datetime, time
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
    Time,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class PreparationLevel(StrEnum):
    BEGINNER = "BEGINNER"
    INTERMEDIATE = "INTERMEDIATE"
    ADVANCED = "ADVANCED"
    REVISION_STAGE = "REVISION_STAGE"


class ExamDateSource(StrEnum):
    OFFICIAL_CONFIRMED = "OFFICIAL_CONFIRMED"
    STUDENT_EXPECTED = "STUDENT_EXPECTED"
    OPEN_ENDED = "OPEN_ENDED"


class LearningGoalStatus(StrEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    PAUSED = "PAUSED"
    CANCELLED = "CANCELLED"
    OVERDUE = "OVERDUE"


class KnowledgeGapType(StrEnum):
    FOUNDATIONAL_GAP = "FOUNDATIONAL_GAP"
    CONCEPTUAL_GAP = "CONCEPTUAL_GAP"
    PRACTICE_GAP = "PRACTICE_GAP"
    REVISION_REQUIRED = "REVISION_REQUIRED"
    SYLLABUS_INCOMPLETE = "SYLLABUS_INCOMPLETE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class PriorityLevel(StrEnum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    NOT_ASSESSED = "NOT_ASSESSED"


class StudyPlanStatus(StrEnum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    ARCHIVED = "ARCHIVED"


class PlanApprovalStatus(StrEnum):
    PROPOSED = "PROPOSED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"


class StudyTaskStatus(StrEnum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    SKIPPED = "SKIPPED"
    MISSED = "MISSED"
    CANCELLED = "CANCELLED"


class RecallRating(StrEnum):
    AGAIN = "AGAIN"
    HARD = "HARD"
    GOOD = "GOOD"
    EASY = "EASY"


class RevisionStatus(StrEnum):
    NEW = "NEW"
    LEARNING = "LEARNING"
    DUE = "DUE"
    REVIEWED = "REVIEWED"
    OVERDUE = "OVERDUE"
    PAUSED = "PAUSED"


class StudentLearningProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Comprehensive personalized learning profile per student."""

    __tablename__ = "student_learning_profiles"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    target_exam_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True
    )
    syllabus_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True
    )
    target_exam_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    exam_date_source: Mapped[str] = mapped_column(
        String(32), default=ExamDateSource.OPEN_ENDED.value, nullable=False
    )
    preparation_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    preparation_level: Mapped[str] = mapped_column(
        String(32), default=PreparationLevel.BEGINNER.value, nullable=False
    )
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    preferred_explanation_style: Mapped[str] = mapped_column(
        String(48), default="STRUCTURED", nullable=False
    )
    learning_preferences: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    daily_available_minutes: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    weekly_available_minutes: Mapped[int] = mapped_column(Integer, default=840, nullable=False)
    max_daily_workload_minutes: Mapped[int] = mapped_column(Integer, default=240, nullable=False)
    preferred_sessions: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    rest_days: Mapped[list[int] | None] = mapped_column(JSON, nullable=True)  # 0=Mon .. 6=Sun
    notification_preferences: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    personalization_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    diagnostic_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)


class StudentStudyAvailability(UUIDPrimaryKeyMixin, Base):
    """Per-day time slots and rest day configuration."""

    __tablename__ = "student_study_availability"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)  # 0=Monday .. 6=Sunday
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_rest_day: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)


class LearningGoal(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Student configurable learning goals backed by deterministic progress."""

    __tablename__ = "learning_goals"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exam_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True
    )
    goal_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    target_value: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    current_value: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    starts_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    completion_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default=LearningGoalStatus.ACTIVE.value, nullable=False, index=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StudyPlanTemplate(UUIDPrimaryKeyMixin, Base):
    """Admin-configurable reusable study plan templates."""

    __tablename__ = "study_plan_templates"

    title: Mapped[str] = mapped_column(String(250), nullable=False)
    title_ta: Mapped[str | None] = mapped_column(String(250), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    exam_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True
    )
    syllabus_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True
    )
    recommended_duration_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    configuration: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    publication_status: Mapped[str] = mapped_column(String(32), default="PUBLISHED", nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudyPlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Student personalized study plan header."""

    __tablename__ = "study_plans"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exam_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True
    )
    syllabus_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True
    )
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("study_plan_templates.id", ondelete="SET NULL"), nullable=True
    )
    plan_type: Mapped[str] = mapped_column(String(48), default="WEEKLY", nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=StudyPlanStatus.PENDING_APPROVAL.value, nullable=False, index=True
    )
    starts_at: Mapped[date] = mapped_column(Date, nullable=False)
    ends_at: Mapped[date] = mapped_column(Date, nullable=False)
    active_version_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class StudyPlanVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable versioned schedule snapshot preserving plan history and approval state."""

    __tablename__ = "study_plan_versions"
    __table_args__ = (
        UniqueConstraint("study_plan_id", "version_number", name="uq_study_plan_version_num"),
    )

    study_plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("study_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    parent_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("study_plan_versions.id", ondelete="SET NULL"), nullable=True
    )
    generation_method: Mapped[str] = mapped_column(String(48), default="DETERMINISTIC", nullable=False)
    generation_configuration: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String(32), default="scheduler_v1", nullable=False)
    available_study_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    scheduled_study_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unscheduled_requirements: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    capacity_warning: Mapped[str | None] = mapped_column(Text, nullable=True)
    strategy_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval_status: Mapped[str] = mapped_column(
        String(32), default=PlanApprovalStatus.PROPOSED.value, nullable=False
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudyPlanTask(UUIDPrimaryKeyMixin, Base):
    """Scheduled learning task / calendar event inside a StudyPlanVersion."""

    __tablename__ = "study_plan_tasks"

    study_plan_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("study_plan_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_type: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    resource_type: Mapped[str | None] = mapped_column(String(48), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    priority: Mapped[str] = mapped_column(
        String(24), default=PriorityLevel.MEDIUM.value, nullable=False
    )
    estimated_duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actual_duration_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_rest_day_event: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=StudyTaskStatus.PENDING.value, nullable=False, index=True
    )
    completion_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    personal_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudyTaskDependency(UUIDPrimaryKeyMixin, Base):
    """Prerequisite ordering constraint between study tasks."""

    __tablename__ = "study_task_dependencies"
    __table_args__ = (
        UniqueConstraint("task_id", "prerequisite_task_id", name="uq_study_task_dependency"),
    )

    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("study_plan_tasks.id", ondelete="CASCADE"), nullable=False
    )
    prerequisite_task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("study_plan_tasks.id", ondelete="CASCADE"), nullable=False
    )


class LearningPriorityScore(UUIDPrimaryKeyMixin, Base):
    """Explainable deterministic topic priority score."""

    __tablename__ = "learning_priority_scores"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    syllabus_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True
    )
    priority_score: Mapped[float] = mapped_column(Float, nullable=False)
    priority_level: Mapped[str] = mapped_column(String(24), nullable=False)
    component_scores: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    supporting_evidence: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    algorithm_version: Mapped[str] = mapped_column(String(32), default="priority_v1", nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudentKnowledgeGap(UUIDPrimaryKeyMixin, Base):
    """Evidence-backed knowledge gap record."""

    __tablename__ = "student_knowledge_gaps"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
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
    gap_type: Mapped[str] = mapped_column(String(48), nullable=False)
    supporting_evidence: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    evidence_sample_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_assessment_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recommended_intervention: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(24), default=PriorityLevel.MEDIUM.value, nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(24), default="OPEN", nullable=False)
    identified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AdaptiveLearningDecision(UUIDPrimaryKeyMixin, Base):
    """Audit trail of adaptive recommendations & difficulty/schedule adjustments."""

    __tablename__ = "adaptive_learning_decisions"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    trigger_type: Mapped[str] = mapped_column(String(48), nullable=False)
    trigger_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    decision_type: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_configuration: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    proposed_configuration: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    supporting_evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    decision_reason: Mapped[str] = mapped_column(Text, nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(32), default="adaptive_v1", nullable=False)
    overridden_by_student: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class AdaptivePracticeSession(UUIDPrimaryKeyMixin, Base):
    """Adaptive practice test session (isolated from comparable mock exam rankings)."""

    __tablename__ = "adaptive_practice_sessions"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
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
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    initial_difficulty: Mapped[str] = mapped_column(String(24), default="MEDIUM", nullable=False)
    current_difficulty: Mapped[str] = mapped_column(String(24), default="MEDIUM", nullable=False)
    selection_configuration: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    algorithm_version: Mapped[str] = mapped_column(
        String(32), default="adaptive_practice_v1", nullable=False
    )
    question_count: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    completed_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="IN_PROGRESS", nullable=False)
    difficulty_history: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AdaptivePracticeResponse(UUIDPrimaryKeyMixin, Base):
    """Individual deterministic response in an adaptive practice session."""

    __tablename__ = "adaptive_practice_responses"
    __table_args__ = (
        UniqueConstraint("session_id", "question_version_id", name="uq_adaptive_session_qver"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("adaptive_practice_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("question_versions.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("question_bank.id", ondelete="CASCADE"), nullable=False
    )
    response_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    difficulty_level: Mapped[str] = mapped_column(String(24), nullable=False)
    evaluation_status: Mapped[str] = mapped_column(String(24), nullable=False)
    marks_awarded: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    time_spent_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class RevisionSchedule(UUIDPrimaryKeyMixin, Base):
    """Spaced repetition schedule per student & revision resource."""

    __tablename__ = "revision_schedules"
    __table_args__ = (
        UniqueConstraint("student_id", "resource_type", "resource_id", name="uq_revision_student_res"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(120), nullable=False)
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    current_interval_days: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    ease_factor: Mapped[float] = mapped_column(Float, default=2.5, nullable=False)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_review_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lapse_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_recall_rating: Mapped[str | None] = mapped_column(String(16), nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String(32), default="sr_interval_v1", nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=RevisionStatus.NEW.value, nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class RevisionSession(UUIDPrimaryKeyMixin, Base):
    """Batch revision session."""

    __tablename__ = "revision_sessions"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_type: Mapped[str] = mapped_column(String(48), default="DAILY_DUE", nullable=False)
    total_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False)


class RevisionReviewEvent(UUIDPrimaryKeyMixin, Base):
    """Immutable audit log of spaced repetition reviews with idempotency protection."""

    __tablename__ = "revision_review_events"
    __table_args__ = (
        UniqueConstraint("revision_schedule_id", "idempotency_key", name="uq_revision_idempotency"),
    )

    revision_schedule_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("revision_schedules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    revision_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("revision_sessions.id", ondelete="SET NULL"), nullable=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recall_rating: Mapped[str] = mapped_column(String(16), nullable=False)
    previous_interval_days: Mapped[int] = mapped_column(Integer, nullable=False)
    next_interval_days: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    next_due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudyPlanAdjustment(UUIDPrimaryKeyMixin, Base):
    """Explainable proposed adjustment / replanning record."""

    __tablename__ = "study_plan_adjustments"

    study_plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("study_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    previous_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("study_plan_versions.id", ondelete="SET NULL"), nullable=True
    )
    proposed_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("study_plan_versions.id", ondelete="SET NULL"), nullable=True
    )
    adjustment_reason: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    approval_status: Mapped[str] = mapped_column(
        String(24), default=PlanApprovalStatus.PROPOSED.value, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AdaptiveLearningConfiguration(UUIDPrimaryKeyMixin, Base):
    """Versioned administrator configuration for priority weights, thresholds & intervals."""

    __tablename__ = "adaptive_learning_configurations"

    configuration_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    configuration_values: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
