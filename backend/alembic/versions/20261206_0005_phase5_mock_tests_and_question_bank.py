"""Phase 5 database schema: Question Bank, Mock Examination Engine, Attempts, Results & Regrading."""

from alembic import op
import sqlalchemy as sa

revision = "0005_phase5_mock_exams_qb"
down_revision = "0004_phase4_learning_library"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "question_bank",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("question_code", sa.String(length=80), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column(
            "source_question_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("previous_year_questions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "exam_category_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_categories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "syllabus_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "exam_stage_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_stages.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "subject_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("subjects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "unit_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("units.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "topic_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("topics.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "subtopic_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("subtopics.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("difficulty_level", sa.String(length=24), nullable=False),
        sa.Column("question_type", sa.String(length=32), nullable=False),
        sa.Column("original_language", sa.String(length=16), nullable=False),
        sa.Column("publication_status", sa.String(length=32), nullable=False),
        sa.Column("current_published_version_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("previous_exam_year", sa.Integer(), nullable=True),
        sa.Column("original_question_number", sa.Integer(), nullable=True),
        sa.Column(
            "created_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("question_code"),
        sa.UniqueConstraint("source_question_id"),
    )
    op.create_index("ix_question_bank_source_type", "question_bank", ["source_type"])
    op.create_index("ix_question_bank_exam_category_id", "question_bank", ["exam_category_id"])
    op.create_index("ix_question_bank_subject_id", "question_bank", ["subject_id"])
    op.create_index("ix_question_bank_topic_id", "question_bank", ["topic_id"])
    op.create_index("ix_question_bank_difficulty_level", "question_bank", ["difficulty_level"])
    op.create_index("ix_question_bank_question_type", "question_bank", ["question_type"])
    op.create_index("ix_question_bank_publication_status", "question_bank", ["publication_status"])

    op.create_table(
        "question_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "question_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("question_bank.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("question_text_en", sa.Text(), nullable=True),
        sa.Column("question_text_ta", sa.Text(), nullable=True),
        sa.Column("explanation_en", sa.Text(), nullable=True),
        sa.Column("explanation_ta", sa.Text(), nullable=True),
        sa.Column("default_marks", sa.Numeric(8, 2), nullable=False),
        sa.Column("negative_marks", sa.Numeric(8, 2), nullable=False),
        sa.Column("scoring_configuration", sa.JSON(), nullable=True),
        sa.Column("media_urls", sa.JSON(), nullable=True),
        sa.Column("table_data", sa.JSON(), nullable=True),
        sa.Column(
            "source_document_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("source_documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("source_page_number", sa.Integer(), nullable=True),
        sa.Column("source_reference", sa.Text(), nullable=True),
        sa.Column("content_checksum", sa.String(length=64), nullable=True),
        sa.Column("ai_generated_metadata", sa.JSON(), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column(
            "reviewed_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("question_id", "version_number", name="uq_question_version"),
    )
    op.create_index("ix_question_versions_question_id", "question_versions", ["question_id"])
    op.create_index("ix_question_versions_content_checksum", "question_versions", ["content_checksum"])
    op.create_index("ix_question_versions_verification_status", "question_versions", ["verification_status"])

    op.create_table(
        "question_options",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "question_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("question_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("option_label", sa.String(length=16), nullable=False),
        sa.Column("option_text_en", sa.Text(), nullable=True),
        sa.Column("option_text_ta", sa.Text(), nullable=True),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("is_order_sensitive", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("question_version_id", "option_label", name="uq_qv_option_label"),
    )
    op.create_index("ix_question_options_question_version_id", "question_options", ["question_version_id"])

    op.create_table(
        "question_answer_keys",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "question_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("question_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("answer_key_type", sa.String(length=40), nullable=False),
        sa.Column("accepted_answers", sa.JSON(), nullable=False),
        sa.Column("is_cancelled", sa.Boolean(), nullable=False),
        sa.Column("scoring_rule", sa.JSON(), nullable=True),
        sa.Column(
            "source_document_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("source_documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_question_answer_keys_question_version_id", "question_answer_keys", ["question_version_id"])

    op.create_table(
        "question_review_history",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "question_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("question_bank.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("question_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reviewer_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("decision", sa.String(length=40), nullable=False),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_question_review_history_question_id", "question_review_history", ["question_id"])

    op.create_table(
        "question_generation_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "created_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("configuration", sa.JSON(), nullable=False),
        sa.Column("total_requested", sa.Integer(), nullable=False),
        sa.Column("generated_count", sa.Integer(), nullable=False),
        sa.Column("failed_count", sa.Integer(), nullable=False),
        sa.Column("insufficient_source_topics", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("token_usage", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "question_import_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "created_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_format", sa.String(length=16), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False),
        sa.Column("imported_count", sa.Integer(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("rejected_count", sa.Integer(), nullable=False),
        sa.Column("validation_report", sa.JSON(), nullable=True),
        sa.Column("rejected_rows", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "question_statistics",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "question_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("question_bank.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("attempts_count", sa.Integer(), nullable=False),
        sa.Column("correct_count", sa.Integer(), nullable=False),
        sa.Column("incorrect_count", sa.Integer(), nullable=False),
        sa.Column("unanswered_count", sa.Integer(), nullable=False),
        sa.Column("avg_response_seconds", sa.Float(), nullable=False),
        sa.Column("option_distribution", sa.JSON(), nullable=True),
        sa.Column("feedback_count", sa.Integer(), nullable=False),
        sa.Column("observed_difficulty", sa.String(length=24), nullable=True),
        sa.Column("discrimination_index", sa.Float(), nullable=True),
        sa.Column("needs_review_flag", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("question_id"),
    )

    op.create_table(
        "test_templates",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title_en", sa.String(length=300), nullable=False),
        sa.Column("title_ta", sa.String(length=300), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "exam_category_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_categories.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "syllabus_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("syllabus_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "exam_stage_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_stages.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "subject_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("subjects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "source_pyq_paper_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("previous_year_papers.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("test_type", sa.String(length=40), nullable=False),
        sa.Column("difficulty_level", sa.String(length=24), nullable=False),
        sa.Column("visibility", sa.String(length=32), nullable=False),
        sa.Column("is_official_pattern_simulation", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("current_published_version_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "created_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_test_templates_status", "test_templates", ["status"])
    op.create_index("ix_test_templates_test_type", "test_templates", ["test_type"])
    op.create_index("ix_test_templates_exam_category_id", "test_templates", ["exam_category_id"])

    op.create_table(
        "test_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "test_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_templates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("total_questions", sa.Integer(), nullable=False),
        sa.Column("total_marks", sa.Numeric(10, 2), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("instructions_en", sa.Text(), nullable=True),
        sa.Column("instructions_ta", sa.Text(), nullable=True),
        sa.Column("scoring_configuration", sa.JSON(), nullable=False),
        sa.Column("access_configuration", sa.JSON(), nullable=False),
        sa.Column("result_release_policy", sa.String(length=32), nullable=False),
        sa.Column(
            "published_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("test_id", "version_number", name="uq_test_version"),
    )
    op.create_index("ix_test_versions_test_id", "test_versions", ["test_id"])

    op.create_table(
        "test_sections",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "test_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("section_name_en", sa.String(length=200), nullable=False),
        sa.Column("section_name_ta", sa.String(length=200), nullable=True),
        sa.Column("section_order", sa.Integer(), nullable=False),
        sa.Column("question_count", sa.Integer(), nullable=False),
        sa.Column("maximum_marks", sa.Numeric(10, 2), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("evaluation_rules", sa.JSON(), nullable=True),
    )
    op.create_index("ix_test_sections_test_version_id", "test_sections", ["test_version_id"])

    op.create_table(
        "test_questions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "test_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "section_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_sections.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "question_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("question_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "answer_key_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("question_answer_keys.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("question_order", sa.Integer(), nullable=False),
        sa.Column("marks", sa.Numeric(8, 2), nullable=False),
        sa.Column("negative_marks", sa.Numeric(8, 2), nullable=False),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False),
        sa.Column("scoring_configuration", sa.JSON(), nullable=True),
        sa.UniqueConstraint("test_version_id", "question_order", name="uq_test_ver_q_order"),
    )
    op.create_index("ix_test_questions_test_version_id", "test_questions", ["test_version_id"])

    op.create_table(
        "test_schedules",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "test_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("result_release_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_test_schedules_test_version_id", "test_schedules", ["test_version_id"])

    op.create_table(
        "test_assignments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "test_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_templates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "assigned_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("test_id", "student_id", name="uq_test_student_assign"),
    )

    op.create_table(
        "exam_attempts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "student_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "schedule_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_schedules.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=36), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submission_type", sa.String(length=32), nullable=True),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("current_question_index", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "student_id", "test_version_id", "attempt_number", name="uq_student_test_attempt_num"
        ),
    )
    op.create_index("ix_exam_attempts_student_id", "exam_attempts", ["student_id"])
    op.create_index("ix_exam_attempts_test_version_id", "exam_attempts", ["test_version_id"])
    op.create_index("ix_exam_attempts_status", "exam_attempts", ["status"])
    op.create_index("ix_exam_attempts_expires_at", "exam_attempts", ["expires_at"])

    op.create_table(
        "attempt_question_snapshots",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "attempt_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_attempts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_question_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_questions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "section_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_sections.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "question_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("question_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("option_order", sa.JSON(), nullable=True),
        sa.Column("scoring_snapshot", sa.JSON(), nullable=False),
    )
    op.create_index(
        "ix_attempt_question_snapshots_attempt_id", "attempt_question_snapshots", ["attempt_id"]
    )

    op.create_table(
        "attempt_answers",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "attempt_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_attempts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "attempt_question_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("attempt_question_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("response_data", sa.JSON(), nullable=True),
        sa.Column("is_marked_for_review", sa.Boolean(), nullable=False),
        sa.Column("is_visited", sa.Boolean(), nullable=False),
        sa.Column("response_version", sa.Integer(), nullable=False),
        sa.Column("time_spent_seconds", sa.Integer(), nullable=False),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("attempt_id", "attempt_question_id", name="uq_attempt_question_ans"),
    )
    op.create_index("ix_attempt_answers_attempt_id", "attempt_answers", ["attempt_id"])

    op.create_table(
        "attempt_activity_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "attempt_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_attempts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("event_metadata", sa.JSON(), nullable=True),
        sa.Column("is_integrity_signal", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_attempt_activity_logs_attempt_id", "attempt_activity_logs", ["attempt_id"])

    op.create_table(
        "exam_results",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "attempt_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_attempts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("result_version", sa.Integer(), nullable=False),
        sa.Column("is_latest", sa.Boolean(), nullable=False),
        sa.Column("total_marks", sa.Numeric(10, 2), nullable=False),
        sa.Column("maximum_marks", sa.Numeric(10, 2), nullable=False),
        sa.Column("percentage", sa.Numeric(6, 2), nullable=False),
        sa.Column("correct_count", sa.Integer(), nullable=False),
        sa.Column("incorrect_count", sa.Integer(), nullable=False),
        sa.Column("unanswered_count", sa.Integer(), nullable=False),
        sa.Column("accuracy", sa.Numeric(6, 2), nullable=False),
        sa.Column("time_taken_seconds", sa.Integer(), nullable=False),
        sa.Column("qualification_status", sa.String(length=32), nullable=False),
        sa.Column("evaluation_status", sa.String(length=36), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("attempt_id", "result_version", name="uq_attempt_result_ver"),
    )
    op.create_index("ix_exam_results_attempt_id", "exam_results", ["attempt_id"])

    op.create_table(
        "result_question_breakdowns",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "result_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_results.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "attempt_question_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("attempt_question_snapshots.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("response_snapshot", sa.JSON(), nullable=True),
        sa.Column("answer_key_reference", sa.JSON(), nullable=True),
        sa.Column("evaluation_status", sa.String(length=32), nullable=False),
        sa.Column("marks_awarded", sa.Numeric(8, 2), nullable=False),
        sa.Column("maximum_marks", sa.Numeric(8, 2), nullable=False),
        sa.Column("scoring_details", sa.JSON(), nullable=True),
    )
    op.create_index(
        "ix_result_question_breakdowns_result_id", "result_question_breakdowns", ["result_id"]
    )

    op.create_table(
        "result_section_breakdowns",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "result_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_results.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "section_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_sections.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("marks_awarded", sa.Numeric(10, 2), nullable=False),
        sa.Column("maximum_marks", sa.Numeric(10, 2), nullable=False),
        sa.Column("accuracy", sa.Numeric(6, 2), nullable=False),
        sa.Column("qualification_status", sa.String(length=32), nullable=False),
    )
    op.create_index(
        "ix_result_section_breakdowns_result_id", "result_section_breakdowns", ["result_id"]
    )

    op.create_table(
        "descriptive_submissions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "attempt_answer_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("attempt_answers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("answer_text", sa.Text(), nullable=True),
        sa.Column("attachment_reference", sa.Text(), nullable=True),
        sa.Column("evaluation_status", sa.String(length=32), nullable=False),
        sa.Column(
            "evaluated_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("marks_awarded", sa.Numeric(8, 2), nullable=True),
        sa.Column("evaluator_comments", sa.Text(), nullable=True),
        sa.Column("ai_feedback", sa.JSON(), nullable=True),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("attempt_answer_id"),
    )

    op.create_table(
        "result_revision_history",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "attempt_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_attempts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "previous_result_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_results.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "revised_result_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_results.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision_reason", sa.Text(), nullable=False),
        sa.Column(
            "approved_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "student_mistakes",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "student_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("question_bank.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "attempt_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_attempts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_resolved", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("student_id", "question_id", name="uq_student_mistake_q"),
    )
    op.create_index("ix_student_mistakes_student_id", "student_mistakes", ["student_id"])

    op.create_table(
        "examination_regrading_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "test_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("affected_attempts_count", sa.Integer(), nullable=False),
        sa.Column("regraded_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "leaderboard_entries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "test_version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("test_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "attempt_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_attempts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "result_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("exam_results.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("rank_position", sa.Integer(), nullable=False),
        sa.Column("total_marks", sa.Numeric(10, 2), nullable=False),
        sa.Column("accuracy", sa.Numeric(6, 2), nullable=False),
        sa.Column("time_taken_seconds", sa.Integer(), nullable=False),
        sa.Column("is_public_opt_in", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("test_version_id", "student_id", name="uq_leaderboard_test_student"),
    )
    op.create_index("ix_leaderboard_entries_test_version_id", "leaderboard_entries", ["test_version_id"])


def downgrade() -> None:
    for tbl in (
        "leaderboard_entries",
        "examination_regrading_jobs",
        "student_mistakes",
        "result_revision_history",
        "descriptive_submissions",
        "result_section_breakdowns",
        "result_question_breakdowns",
        "exam_results",
        "attempt_activity_logs",
        "attempt_answers",
        "attempt_question_snapshots",
        "exam_attempts",
        "test_assignments",
        "test_schedules",
        "test_questions",
        "test_sections",
        "test_versions",
        "test_templates",
        "question_statistics",
        "question_import_jobs",
        "question_generation_jobs",
        "question_review_history",
        "question_answer_keys",
        "question_options",
        "question_versions",
        "question_bank",
    ):
        op.drop_table(tbl)
