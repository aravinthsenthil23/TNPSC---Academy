"""Phase 7: Student Performance Analytics, Topic Mastery, Activity, Insights & Reports."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_phase7_analytics"
down_revision: Union[str, None] = "0006_phase6_ai_copilot"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "student_analytics_snapshots",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exam_category_id", sa.Uuid(as_uuid=True), sa.ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("syllabus_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reporting_period_start", sa.Date(), nullable=False),
        sa.Column("reporting_period_end", sa.Date(), nullable=False),
        sa.Column("total_tests_completed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("average_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("highest_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("overall_accuracy", sa.Float(), nullable=False, server_default="0"),
        sa.Column("total_questions_attempted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("active_study_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("syllabus_completion_percentage", sa.Float(), nullable=False, server_default="0"),
        sa.Column("calculation_version", sa.String(length=32), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_student_analytics_snapshots_student_id", "student_analytics_snapshots", ["student_id"])
    op.create_index("ix_student_analytics_snapshots_calculated_at", "student_analytics_snapshots", ["calculated_at"])

    op.create_table(
        "student_subject_metrics",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exam_category_id", sa.Uuid(as_uuid=True), sa.ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("syllabus_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("subject_id", sa.Uuid(as_uuid=True), sa.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eligible_question_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attempted_question_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("correct_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("incorrect_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unanswered_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("marks_obtained", sa.Float(), nullable=False, server_default="0"),
        sa.Column("maximum_marks", sa.Float(), nullable=False, server_default="0"),
        sa.Column("accuracy", sa.Float(), nullable=False, server_default="0"),
        sa.Column("performance_status", sa.String(length=32), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("student_id", "subject_id", name="uq_student_subject_metric"),
    )
    op.create_index("ix_student_subject_metrics_student_id", "student_subject_metrics", ["student_id"])
    op.create_index("ix_student_subject_metrics_subject_id", "student_subject_metrics", ["subject_id"])

    op.create_table(
        "student_topic_metrics",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="CASCADE"), nullable=False),
        sa.Column("syllabus_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("eligible_question_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attempted_question_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("correct_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("incorrect_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accuracy", sa.Float(), nullable=False, server_default="0"),
        sa.Column("average_response_seconds", sa.Float(), nullable=True),
        sa.Column("last_assessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("student_id", "topic_id", name="uq_student_topic_metric"),
    )
    op.create_index("ix_student_topic_metrics_student_id", "student_topic_metrics", ["student_id"])
    op.create_index("ix_student_topic_metrics_topic_id", "student_topic_metrics", ["topic_id"])

    op.create_table(
        "topic_mastery",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="CASCADE"), nullable=False),
        sa.Column("syllabus_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("mastery_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("mastery_status", sa.String(length=32), nullable=False),
        sa.Column("evidence_sample_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("supporting_metrics", sa.JSON(), nullable=True),
        sa.Column("algorithm_version", sa.String(length=32), nullable=False),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("student_id", "topic_id", name="uq_student_topic_mastery"),
    )
    op.create_index("ix_topic_mastery_student_id", "topic_mastery", ["student_id"])
    op.create_index("ix_topic_mastery_topic_id", "topic_mastery", ["topic_id"])

    op.create_table(
        "topic_mastery_history",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("mastery_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topic_mastery.id", ondelete="CASCADE"), nullable=False),
        sa.Column("previous_status", sa.String(length=32), nullable=False),
        sa.Column("new_status", sa.String(length=32), nullable=False),
        sa.Column("previous_score", sa.Float(), nullable=False),
        sa.Column("new_score", sa.Float(), nullable=False),
        sa.Column("supporting_evidence", sa.JSON(), nullable=True),
        sa.Column("algorithm_version", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_topic_mastery_history_mastery_id", "topic_mastery_history", ["mastery_id"])

    op.create_table(
        "learning_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("active_duration_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("session_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_learning_sessions_student_id", "learning_sessions", ["student_id"])

    op.create_table(
        "student_daily_activity",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("activity_date", sa.Date(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("active_study_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_materials", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_tests", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_topics", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("flashcard_reviews", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("qualifying_learning_day", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("student_id", "activity_date", name="uq_student_daily_activity"),
    )
    op.create_index("ix_student_daily_activity_student_id", "student_daily_activity", ["student_id"])
    op.create_index("ix_student_daily_activity_activity_date", "student_daily_activity", ["activity_date"])

    op.create_table(
        "student_streaks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("current_streak", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("longest_streak", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_qualifying_date", sa.Date(), nullable=True),
        sa.Column("calculation_version", sa.String(length=32), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "student_mistake_patterns",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subject_id", sa.Uuid(as_uuid=True), sa.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("mistake_type", sa.String(length=48), nullable=False),
        sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("evidence_references", sa.JSON(), nullable=True),
        sa.Column("classification_method", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("last_occurrence_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolution_status", sa.String(length=32), nullable=False),
    )
    op.create_index("ix_student_mistake_patterns_student_id", "student_mistake_patterns", ["student_id"])

    op.create_table(
        "learning_recommendations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recommendation_type", sa.String(length=48), nullable=False),
        sa.Column("subject_id", sa.Uuid(as_uuid=True), sa.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("resource_type", sa.String(length=48), nullable=True),
        sa.Column("resource_id", sa.String(length=120), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("recommendation_reason", sa.Text(), nullable=False),
        sa.Column("supporting_metrics", sa.JSON(), nullable=True),
        sa.Column("recommendation_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_learning_recommendations_student_id", "learning_recommendations", ["student_id"])

    op.create_table(
        "ai_performance_insights",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("insight_type", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("supporting_metrics", sa.JSON(), nullable=True),
        sa.Column("evidence_limitations", sa.Text(), nullable=True),
        sa.Column("recommendation_reference", sa.String(length=120), nullable=True),
        sa.Column("metric_checksum", sa.String(length=64), nullable=True),
        sa.Column("model_name", sa.String(length=80), nullable=False),
        sa.Column("prompt_version", sa.String(length=40), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_performance_insights_student_id", "ai_performance_insights", ["student_id"])
    op.create_index("ix_ai_performance_insights_metric_checksum", "ai_performance_insights", ["metric_checksum"])

    op.create_table(
        "student_readiness_snapshots",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exam_category_id", sa.Uuid(as_uuid=True), sa.ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("syllabus_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("readiness_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("readiness_level", sa.String(length=40), nullable=False),
        sa.Column("component_metrics", sa.JSON(), nullable=True),
        sa.Column("evidence_limitations", sa.Text(), nullable=True),
        sa.Column("algorithm_version", sa.String(length=32), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_student_readiness_snapshots_student_id", "student_readiness_snapshots", ["student_id"])

    op.create_table(
        "student_achievements",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("achievement_type", sa.String(length=64), nullable=False),
        sa.Column("achievement_name", sa.String(length=200), nullable=False),
        sa.Column("qualification_evidence", sa.JSON(), nullable=True),
        sa.Column("criteria_version", sa.String(length=32), nullable=False),
        sa.Column("awarded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("student_id", "achievement_type", name="uq_student_achievement_type"),
    )
    op.create_index("ix_student_achievements_student_id", "student_achievements", ["student_id"])

    op.create_table(
        "analytics_metric_definitions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("metric_key", sa.String(length=80), nullable=False, unique=True),
        sa.Column("metric_name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("calculation_version", sa.String(length=32), nullable=False),
        sa.Column("calculation_configuration", sa.JSON(), nullable=True),
        sa.Column("inclusion_rules", sa.Text(), nullable=True),
        sa.Column("exclusion_rules", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_analytics_metric_definitions_metric_key", "analytics_metric_definitions", ["metric_key"])

    op.create_table(
        "analytics_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("job_type", sa.String(length=64), nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_analytics_jobs_job_type", "analytics_jobs", ["job_type"])
    op.create_index("ix_analytics_jobs_student_id", "analytics_jobs", ["student_id"])

    op.create_table(
        "generated_learning_reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("generated_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("report_type", sa.String(length=48), nullable=False),
        sa.Column("report_format", sa.String(length=16), nullable=False),
        sa.Column("reporting_period_start", sa.Date(), nullable=False),
        sa.Column("reporting_period_end", sa.Date(), nullable=False),
        sa.Column("report_filters", sa.JSON(), nullable=True),
        sa.Column("metric_version", sa.String(length=32), nullable=False),
        sa.Column("data_snapshot", sa.JSON(), nullable=True),
        sa.Column("storage_path", sa.String(length=512), nullable=True),
        sa.Column("report_status", sa.String(length=32), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_generated_learning_reports_student_id", "generated_learning_reports", ["student_id"])


def downgrade() -> None:
    op.drop_table("generated_learning_reports")
    op.drop_table("analytics_jobs")
    op.drop_table("analytics_metric_definitions")
    op.drop_table("student_achievements")
    op.drop_table("student_readiness_snapshots")
    op.drop_table("ai_performance_insights")
    op.drop_table("learning_recommendations")
    op.drop_table("student_mistake_patterns")
    op.drop_table("student_streaks")
    op.drop_table("student_daily_activity")
    op.drop_table("learning_sessions")
    op.drop_table("topic_mastery_history")
    op.drop_table("topic_mastery")
    op.drop_table("student_topic_metrics")
    op.drop_table("student_subject_metrics")
    op.drop_table("student_analytics_snapshots")
