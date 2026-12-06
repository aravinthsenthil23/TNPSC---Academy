"""Phase 7 Student Performance Analytics, Topic Mastery, Activity, Insights & Reports ORM models."""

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

from app.db.base import Base, UUIDPrimaryKeyMixin, utc_now


class MasteryStatus(StrEnum):
    NOT_ASSESSED = "NOT_ASSESSED"
    BEGINNER = "BEGINNER"
    DEVELOPING = "DEVELOPING"
    PROFICIENT = "PROFICIENT"
    MASTERED = "MASTERED"
    NEEDS_REVISION = "NEEDS_REVISION"


class SubjectPerformanceStatus(StrEnum):
    STRONG = "STRONG"
    PROFICIENT = "PROFICIENT"
    DEVELOPING = "DEVELOPING"
    NEEDS_IMPROVEMENT = "NEEDS_IMPROVEMENT"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class ReadinessLevel(StrEnum):
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    EARLY_PREPARATION = "EARLY_PREPARATION"
    BUILDING_FOUNDATION = "BUILDING_FOUNDATION"
    DEVELOPING_READINESS = "DEVELOPING_READINESS"
    ADVANCED_PREPARATION = "ADVANCED_PREPARATION"
    MOCK_TEST_READY = "MOCK_TEST_READY"


class StudentAnalyticsSnapshot(UUIDPrimaryKeyMixin, Base):
    """Aggregated student performance snapshot for a reporting period & exam track."""

    __tablename__ = "student_analytics_snapshots"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exam_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True
    )
    syllabus_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True
    )
    reporting_period_start: Mapped[date] = mapped_column(Date, nullable=False)
    reporting_period_end: Mapped[date] = mapped_column(Date, nullable=False)
    total_tests_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    average_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    highest_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    overall_accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_questions_attempted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    active_study_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    syllabus_completion_percentage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    calculation_version: Mapped[str] = mapped_column(String(32), default="v1.0", nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )


class StudentSubjectMetric(UUIDPrimaryKeyMixin, Base):
    """Deterministic per-subject student assessment aggregation."""

    __tablename__ = "student_subject_metrics"
    __table_args__ = (
        UniqueConstraint("student_id", "subject_id", name="uq_student_subject_metric"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exam_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True
    )
    syllabus_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    eligible_question_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attempted_question_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incorrect_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unanswered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    marks_obtained: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    maximum_marks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    performance_status: Mapped[str] = mapped_column(
        String(32), default=SubjectPerformanceStatus.INSUFFICIENT_DATA.value, nullable=False
    )
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudentTopicMetric(UUIDPrimaryKeyMixin, Base):
    """Deterministic per-topic student assessment aggregation."""

    __tablename__ = "student_topic_metrics"
    __table_args__ = (
        UniqueConstraint("student_id", "topic_id", name="uq_student_topic_metric"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    syllabus_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True
    )
    eligible_question_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attempted_question_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    incorrect_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accuracy: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    average_response_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class TopicMastery(UUIDPrimaryKeyMixin, Base):
    """Evidence-based topic mastery state with algorithm version tracking."""

    __tablename__ = "topic_mastery"
    __table_args__ = (
        UniqueConstraint("student_id", "topic_id", name="uq_student_topic_mastery"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    syllabus_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True
    )
    mastery_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    mastery_status: Mapped[str] = mapped_column(
        String(32), default=MasteryStatus.NOT_ASSESSED.value, nullable=False
    )
    evidence_sample_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    supporting_metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String(32), default="mastery_v1", nullable=False)
    assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    history: Mapped[list["TopicMasteryHistory"]] = relationship(
        back_populates="mastery", cascade="all, delete-orphan"
    )


class TopicMasteryHistory(UUIDPrimaryKeyMixin, Base):
    """Audit trail of topic mastery transitions across recalculations."""

    __tablename__ = "topic_mastery_history"

    mastery_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topic_mastery.id", ondelete="CASCADE"), nullable=False, index=True
    )
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    previous_score: Mapped[float] = mapped_column(Float, nullable=False)
    new_score: Mapped[float] = mapped_column(Float, nullable=False)
    supporting_evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    mastery: Mapped[TopicMastery] = relationship(back_populates="history")


class LearningSession(UUIDPrimaryKeyMixin, Base):
    """Validated active learning session with heartbeat & inactivity reconciliation."""

    __tablename__ = "learning_sessions"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    active_duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    session_status: Mapped[str] = mapped_column(
        String(32), default="ACTIVE", nullable=False
    )  # ACTIVE | ENDED | TIMED_OUT
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudentDailyActivity(UUIDPrimaryKeyMixin, Base):
    """Timezone-aware (Asia/Kolkata) daily learning summary."""

    __tablename__ = "student_daily_activity"
    __table_args__ = (
        UniqueConstraint("student_id", "activity_date", name="uq_student_daily_activity"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    activity_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)
    active_study_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_materials: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_topics: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    flashcard_reviews: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    qualifying_learning_day: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudentStreak(UUIDPrimaryKeyMixin, Base):
    """Current and longest qualifying study streak per student."""

    __tablename__ = "student_streaks"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    current_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    longest_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_qualifying_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    calculation_version: Mapped[str] = mapped_column(String(32), default="streak_v1", nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudentMistakePattern(UUIDPrimaryKeyMixin, Base):
    """Recurring mistake pattern intelligence across attempts."""

    __tablename__ = "student_mistake_patterns"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    mistake_type: Mapped[str] = mapped_column(
        String(48), default="UNKNOWN", nullable=False
    )  # CONCEPTUAL_MISUNDERSTANDING | FORMULA_ERROR | CALCULATION_ERROR | REPEATED_FACTUAL | TIME_MANAGEMENT | UNANSWERED | UNKNOWN
    occurrence_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    evidence_references: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    classification_method: Mapped[str] = mapped_column(String(32), default="DETERMINISTIC", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="HYPOTHESIS", nullable=False)
    last_occurrence_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(32), default="OPEN", nullable=False)


class LearningRecommendation(UUIDPrimaryKeyMixin, Base):
    """Actionable deterministic + AI-explained learning recommendations."""

    __tablename__ = "learning_recommendations"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recommendation_type: Mapped[str] = mapped_column(String(48), nullable=False)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    resource_type: Mapped[str | None] = mapped_column(String(48), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    recommendation_reason: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    recommendation_status: Mapped[str] = mapped_column(
        String(32), default="ACTIVE", nullable=False
    )  # ACTIVE | VIEWED | ACCEPTED | COMPLETED | DISMISSED | EXPIRED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AIPerformanceInsight(UUIDPrimaryKeyMixin, Base):
    """Structured Gemini performance insight grounded in deterministic metrics."""

    __tablename__ = "ai_performance_insights"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    insight_type: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    evidence_limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommendation_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    metric_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), default="v1.0", nullable=False)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudentReadinessSnapshot(UUIDPrimaryKeyMixin, Base):
    """Educational preparation readiness guidance indicator (not a pass/rank prediction)."""

    __tablename__ = "student_readiness_snapshots"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exam_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True
    )
    syllabus_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True
    )
    readiness_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    readiness_level: Mapped[str] = mapped_column(
        String(40), default=ReadinessLevel.INSUFFICIENT_DATA.value, nullable=False
    )
    component_metrics: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    evidence_limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String(32), default="readiness_v1", nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StudentAchievement(UUIDPrimaryKeyMixin, Base):
    """Deterministic educational milestone achievement."""

    __tablename__ = "student_achievements"
    __table_args__ = (
        UniqueConstraint("student_id", "achievement_type", name="uq_student_achievement_type"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    achievement_type: Mapped[str] = mapped_column(String(64), nullable=False)
    achievement_name: Mapped[str] = mapped_column(String(200), nullable=False)
    qualification_evidence: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    criteria_version: Mapped[str] = mapped_column(String(32), default="v1.0", nullable=False)
    awarded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AnalyticsMetricDefinition(UUIDPrimaryKeyMixin, Base):
    """Centralized metric registry preserving definitions and inclusion/exclusion rules."""

    __tablename__ = "analytics_metric_definitions"

    metric_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    metric_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    calculation_version: Mapped[str] = mapped_column(String(32), default="v1.0", nullable=False)
    calculation_configuration: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    inclusion_rules: Mapped[str | None] = mapped_column(Text, nullable=True)
    exclusion_rules: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AnalyticsJob(UUIDPrimaryKeyMixin, Base):
    """Idempotent background analytics aggregation/recalculation job record."""

    __tablename__ = "analytics_jobs"

    job_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    student_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class GeneratedLearningReport(UUIDPrimaryKeyMixin, Base):
    """Weekly/Monthly/Custom PDF & Excel learning report metadata and snapshot."""

    __tablename__ = "generated_learning_reports"

    student_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    generated_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    report_type: Mapped[str] = mapped_column(String(48), nullable=False)  # STUDENT_WEEKLY | STUDENT_MONTHLY | ADMIN_COHORT | ...
    report_format: Mapped[str] = mapped_column(String(16), default="pdf", nullable=False)  # pdf | xlsx
    reporting_period_start: Mapped[date] = mapped_column(Date, nullable=False)
    reporting_period_end: Mapped[date] = mapped_column(Date, nullable=False)
    report_filters: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    metric_version: Mapped[str] = mapped_column(String(32), default="v1.0", nullable=False)
    data_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    storage_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    report_status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
