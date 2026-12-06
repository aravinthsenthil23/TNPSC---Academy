"""Phase 8: Personalized AI Learning, Adaptive Study Planner, Spaced Repetition & Adaptive Practice."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008_phase8_adaptive_learning"
down_revision: Union[str, None] = "0007_phase7_analytics"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "student_learning_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("target_exam_id", sa.Uuid(as_uuid=True), sa.ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("syllabus_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("target_exam_date", sa.Date(), nullable=True),
        sa.Column("exam_date_source", sa.String(length=32), nullable=False, server_default="OPEN_ENDED"),
        sa.Column("preparation_start_date", sa.Date(), nullable=True),
        sa.Column("preparation_level", sa.String(length=32), nullable=False, server_default="BEGINNER"),
        sa.Column("preferred_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("preferred_explanation_style", sa.String(length=48), nullable=False, server_default="STRUCTURED"),
        sa.Column("learning_preferences", sa.JSON(), nullable=True),
        sa.Column("daily_available_minutes", sa.Integer(), nullable=False, server_default="120"),
        sa.Column("weekly_available_minutes", sa.Integer(), nullable=False, server_default="840"),
        sa.Column("max_daily_workload_minutes", sa.Integer(), nullable=False, server_default="240"),
        sa.Column("preferred_sessions", sa.JSON(), nullable=True),
        sa.Column("rest_days", sa.JSON(), nullable=True),
        sa.Column("notification_preferences", sa.JSON(), nullable=True),
        sa.Column("personalization_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("diagnostic_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="Asia/Kolkata"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_student_learning_profiles_student_id", "student_learning_profiles", ["student_id"])

    op.create_table(
        "student_study_availability",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("day_of_week", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_rest_day", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="Asia/Kolkata"),
    )
    op.create_index("ix_student_study_availability_student_id", "student_study_availability", ["student_id"])

    op.create_table(
        "learning_goals",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exam_category_id", sa.Uuid(as_uuid=True), sa.ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("goal_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("target_value", sa.Float(), nullable=False, server_default="100"),
        sa.Column("current_value", sa.Float(), nullable=False, server_default="0"),
        sa.Column("subject_id", sa.Uuid(as_uuid=True), sa.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("starts_at", sa.Date(), nullable=True),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("completion_criteria", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="ACTIVE"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_learning_goals_student_id", "learning_goals", ["student_id"])
    op.create_index("ix_learning_goals_status", "learning_goals", ["status"])

    op.create_table(
        "study_plan_templates",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("title_ta", sa.String(length=250), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("exam_category_id", sa.Uuid(as_uuid=True), sa.ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("syllabus_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("recommended_duration_days", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("configuration", sa.JSON(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("publication_status", sa.String(length=32), nullable=False, server_default="PUBLISHED"),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "study_plans",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exam_category_id", sa.Uuid(as_uuid=True), sa.ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("syllabus_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("template_id", sa.Uuid(as_uuid=True), sa.ForeignKey("study_plan_templates.id", ondelete="SET NULL"), nullable=True),
        sa.Column("plan_type", sa.String(length=48), nullable=False, server_default="WEEKLY"),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING_APPROVAL"),
        sa.Column("starts_at", sa.Date(), nullable=False),
        sa.Column("ends_at", sa.Date(), nullable=False),
        sa.Column("active_version_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_study_plans_student_id", "study_plans", ["student_id"])
    op.create_index("ix_study_plans_status", "study_plans", ["status"])

    op.create_table(
        "study_plan_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("study_plan_id", sa.Uuid(as_uuid=True), sa.ForeignKey("study_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("parent_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("study_plan_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("generation_method", sa.String(length=48), nullable=False, server_default="DETERMINISTIC"),
        sa.Column("generation_configuration", sa.JSON(), nullable=True),
        sa.Column("algorithm_version", sa.String(length=32), nullable=False, server_default="scheduler_v1"),
        sa.Column("available_study_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("scheduled_study_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unscheduled_requirements", sa.JSON(), nullable=True),
        sa.Column("capacity_warning", sa.Text(), nullable=True),
        sa.Column("strategy_summary", sa.Text(), nullable=True),
        sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="PROPOSED"),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("study_plan_id", "version_number", name="uq_study_plan_version_num"),
    )
    op.create_index("ix_study_plan_versions_study_plan_id", "study_plan_versions", ["study_plan_id"])

    op.create_table(
        "study_plan_tasks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("study_plan_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("study_plan_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_type", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("subject_id", sa.Uuid(as_uuid=True), sa.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("resource_type", sa.String(length=48), nullable=True),
        sa.Column("resource_id", sa.String(length=120), nullable=True),
        sa.Column("priority", sa.String(length=24), nullable=False, server_default="MEDIUM"),
        sa.Column("estimated_duration_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduled_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actual_duration_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_custom", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_rest_day_event", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("completion_reference", sa.String(length=120), nullable=True),
        sa.Column("personal_note", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_study_plan_tasks_version_id", "study_plan_tasks", ["study_plan_version_id"])
    op.create_index("ix_study_plan_tasks_student_id", "study_plan_tasks", ["student_id"])
    op.create_index("ix_study_plan_tasks_scheduled_start", "study_plan_tasks", ["scheduled_start"])
    op.create_index("ix_study_plan_tasks_status", "study_plan_tasks", ["status"])

    op.create_table(
        "study_task_dependencies",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("task_id", sa.Uuid(as_uuid=True), sa.ForeignKey("study_plan_tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("prerequisite_task_id", sa.Uuid(as_uuid=True), sa.ForeignKey("study_plan_tasks.id", ondelete="CASCADE"), nullable=False),
        sa.UniqueConstraint("task_id", "prerequisite_task_id", name="uq_study_task_dependency"),
    )

    op.create_table(
        "learning_priority_scores",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="CASCADE"), nullable=False),
        sa.Column("syllabus_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("priority_score", sa.Float(), nullable=False),
        sa.Column("priority_level", sa.String(length=24), nullable=False),
        sa.Column("component_scores", sa.JSON(), nullable=False),
        sa.Column("supporting_evidence", sa.JSON(), nullable=False),
        sa.Column("algorithm_version", sa.String(length=32), nullable=False, server_default="priority_v1"),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_learning_priority_scores_student_id", "learning_priority_scores", ["student_id"])
    op.create_index("ix_learning_priority_scores_topic_id", "learning_priority_scores", ["topic_id"])

    op.create_table(
        "student_knowledge_gaps",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exam_category_id", sa.Uuid(as_uuid=True), sa.ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("subject_id", sa.Uuid(as_uuid=True), sa.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("gap_type", sa.String(length=48), nullable=False),
        sa.Column("supporting_evidence", sa.JSON(), nullable=False),
        sa.Column("evidence_sample_size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_assessment_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recommended_intervention", sa.Text(), nullable=False),
        sa.Column("priority", sa.String(length=24), nullable=False, server_default="MEDIUM"),
        sa.Column("resolution_status", sa.String(length=24), nullable=False, server_default="OPEN"),
        sa.Column("identified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_student_knowledge_gaps_student_id", "student_knowledge_gaps", ["student_id"])

    op.create_table(
        "adaptive_learning_decisions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("trigger_type", sa.String(length=48), nullable=False),
        sa.Column("trigger_reference", sa.String(length=120), nullable=True),
        sa.Column("decision_type", sa.String(length=64), nullable=False),
        sa.Column("previous_configuration", sa.JSON(), nullable=True),
        sa.Column("proposed_configuration", sa.JSON(), nullable=True),
        sa.Column("supporting_evidence", sa.JSON(), nullable=True),
        sa.Column("decision_reason", sa.Text(), nullable=False),
        sa.Column("algorithm_version", sa.String(length=32), nullable=False, server_default="adaptive_v1"),
        sa.Column("overridden_by_student", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_adaptive_learning_decisions_student_id", "adaptive_learning_decisions", ["student_id"])

    op.create_table(
        "adaptive_practice_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("exam_category_id", sa.Uuid(as_uuid=True), sa.ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("subject_id", sa.Uuid(as_uuid=True), sa.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("preferred_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("initial_difficulty", sa.String(length=24), nullable=False, server_default="MEDIUM"),
        sa.Column("current_difficulty", sa.String(length=24), nullable=False, server_default="MEDIUM"),
        sa.Column("selection_configuration", sa.JSON(), nullable=True),
        sa.Column("algorithm_version", sa.String(length=32), nullable=False, server_default="adaptive_practice_v1"),
        sa.Column("question_count", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("completed_questions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("correct_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_marks", sa.Float(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="IN_PROGRESS"),
        sa.Column("difficulty_history", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_adaptive_practice_sessions_student_id", "adaptive_practice_sessions", ["student_id"])

    op.create_table(
        "adaptive_practice_responses",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("session_id", sa.Uuid(as_uuid=True), sa.ForeignKey("adaptive_practice_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("question_versions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_id", sa.Uuid(as_uuid=True), sa.ForeignKey("question_bank.id", ondelete="CASCADE"), nullable=False),
        sa.Column("response_data", sa.JSON(), nullable=True),
        sa.Column("difficulty_level", sa.String(length=24), nullable=False),
        sa.Column("evaluation_status", sa.String(length=24), nullable=False),
        sa.Column("marks_awarded", sa.Float(), nullable=False, server_default="0"),
        sa.Column("time_spent_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("session_id", "question_version_id", name="uq_adaptive_session_qver"),
    )
    op.create_index("ix_adaptive_practice_responses_session_id", "adaptive_practice_responses", ["session_id"])

    op.create_table(
        "revision_schedules",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=False),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("current_interval_days", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("ease_factor", sa.Float(), nullable=False, server_default="2.5"),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_review_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("review_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("lapse_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_recall_rating", sa.String(length=16), nullable=True),
        sa.Column("algorithm_version", sa.String(length=32), nullable=False, server_default="sr_interval_v1"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="NEW"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("student_id", "resource_type", "resource_id", name="uq_revision_student_res"),
    )
    op.create_index("ix_revision_schedules_student_id", "revision_schedules", ["student_id"])
    op.create_index("ix_revision_schedules_next_review_at", "revision_schedules", ["next_review_at"])
    op.create_index("ix_revision_schedules_status", "revision_schedules", ["status"])

    op.create_table(
        "revision_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_type", sa.String(length=48), nullable=False, server_default="DAILY_DUE"),
        sa.Column("total_items", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_items", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="ACTIVE"),
    )
    op.create_index("ix_revision_sessions_student_id", "revision_sessions", ["student_id"])

    op.create_table(
        "revision_review_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("revision_schedule_id", sa.Uuid(as_uuid=True), sa.ForeignKey("revision_schedules.id", ondelete="CASCADE"), nullable=False),
        sa.Column("revision_session_id", sa.Uuid(as_uuid=True), sa.ForeignKey("revision_sessions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("student_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recall_rating", sa.String(length=16), nullable=False),
        sa.Column("previous_interval_days", sa.Integer(), nullable=False),
        sa.Column("next_interval_days", sa.Integer(), nullable=False),
        sa.Column("previous_due_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("next_due_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("revision_schedule_id", "idempotency_key", name="uq_revision_idempotency"),
    )
    op.create_index("ix_revision_review_events_schedule_id", "revision_review_events", ["revision_schedule_id"])
    op.create_index("ix_revision_review_events_student_id", "revision_review_events", ["student_id"])

    op.create_table(
        "study_plan_adjustments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("study_plan_id", sa.Uuid(as_uuid=True), sa.ForeignKey("study_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("previous_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("study_plan_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("proposed_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("study_plan_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("adjustment_reason", sa.Text(), nullable=False),
        sa.Column("supporting_evidence", sa.JSON(), nullable=True),
        sa.Column("approval_status", sa.String(length=24), nullable=False, server_default="PROPOSED"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_study_plan_adjustments_study_plan_id", "study_plan_adjustments", ["study_plan_id"])

    op.create_table(
        "adaptive_learning_configurations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("configuration_type", sa.String(length=64), nullable=False),
        sa.Column("configuration_values", sa.JSON(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_adaptive_learning_configurations_type", "adaptive_learning_configurations", ["configuration_type"])
    op.create_index("ix_adaptive_learning_configurations_active", "adaptive_learning_configurations", ["is_active"])


def downgrade() -> None:
    for tbl in [
        "adaptive_learning_configurations",
        "study_plan_adjustments",
        "revision_review_events",
        "revision_sessions",
        "revision_schedules",
        "adaptive_practice_responses",
        "adaptive_practice_sessions",
        "adaptive_learning_decisions",
        "student_knowledge_gaps",
        "learning_priority_scores",
        "study_task_dependencies",
        "study_plan_tasks",
        "study_plan_versions",
        "study_plans",
        "study_plan_templates",
        "learning_goals",
        "student_study_availability",
        "student_learning_profiles",
    ]:
        op.drop_table(tbl)
