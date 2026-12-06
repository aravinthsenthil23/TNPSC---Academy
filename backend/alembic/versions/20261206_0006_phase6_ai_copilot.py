"""Phase 6: Gemini AI Copilot, Conversational Memory, Prompt Registry & Quiz tables."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_phase6_ai_copilot"
down_revision: Union[str, None] = "0005_phase5_mock_exams_qb"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Extend ai_usage_logs with Phase 6 attribution & telemetry columns
    op.add_column("ai_usage_logs", sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=True))
    op.add_column("ai_usage_logs", sa.Column("conversation_id", sa.Uuid(as_uuid=True), nullable=True))
    op.add_column("ai_usage_logs", sa.Column("request_id", sa.String(length=64), nullable=True))
    op.add_column(
        "ai_usage_logs", sa.Column("cached_tokens", sa.Integer(), server_default="0", nullable=False)
    )
    op.add_column("ai_usage_logs", sa.Column("first_token_latency_ms", sa.Float(), nullable=True))
    op.add_column("ai_usage_logs", sa.Column("provider_error_code", sa.String(length=64), nullable=True))
    op.create_foreign_key(
        "fk_ai_usage_logs_user_id",
        "ai_usage_logs",
        "users",
        ["user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_ai_usage_logs_user_id", "ai_usage_logs", ["user_id"])
    op.create_index("ix_ai_usage_logs_conversation_id", "ai_usage_logs", ["conversation_id"])
    op.create_index("ix_ai_usage_logs_request_id", "ai_usage_logs", ["request_id"])

    op.create_table(
        "ai_conversations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("conversation_type", sa.String(length=48), nullable=False),
        sa.Column("preferred_language", sa.String(length=16), nullable=False),
        sa.Column("selected_mode", sa.String(length=48), nullable=False),
        sa.Column("is_pinned", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_ai_conversations_user_id", "ai_conversations", ["user_id"])
    op.create_index("ix_ai_conversations_is_pinned", "ai_conversations", ["is_pinned"])
    op.create_index("ix_ai_conversations_is_archived", "ai_conversations", ["is_archived"])
    op.create_index("ix_ai_conversations_updated_at", "ai_conversations", ["updated_at"])

    op.create_table(
        "ai_prompt_templates",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("prompt_key", sa.String(length=80), nullable=False, unique=True),
        sa.Column("prompt_name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("active_version_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_prompt_templates_prompt_key", "ai_prompt_templates", ["prompt_key"])

    op.create_table(
        "ai_prompt_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("prompt_template_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_prompt_templates.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("prompt_content", sa.Text(), nullable=False),
        sa.Column("configuration", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approved_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("prompt_template_id", "version_number", name="uq_prompt_template_version"),
    )
    op.create_index("ix_ai_prompt_versions_prompt_template_id", "ai_prompt_versions", ["prompt_template_id"])

    op.create_table(
        "ai_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("conversation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("parent_message_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_messages.id", ondelete="SET NULL"), nullable=True),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_format", sa.String(length=24), nullable=False),
        sa.Column("message_status", sa.String(length=32), nullable=False),
        sa.Column("model_name", sa.String(length=80), nullable=True),
        sa.Column("prompt_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_prompt_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("follow_up_suggestions", sa.JSON(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_messages_conversation_id", "ai_messages", ["conversation_id"])
    op.create_index("ix_ai_messages_created_at", "ai_messages", ["created_at"])

    op.create_table(
        "ai_message_sources",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("message_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_messages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_document_id", sa.Uuid(as_uuid=True), sa.ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("document_version_id", sa.Uuid(as_uuid=True), sa.ForeignKey("document_versions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("document_chunk_id", sa.Uuid(as_uuid=True), sa.ForeignKey("document_chunks.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_title", sa.String(length=500), nullable=False),
        sa.Column("source_url", sa.String(length=1000), nullable=True),
        sa.Column("source_page_number", sa.Integer(), nullable=True),
        sa.Column("supporting_passage", sa.Text(), nullable=True),
        sa.Column("source_authority", sa.String(length=120), nullable=True),
        sa.Column("relevance_score", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_message_sources_message_id", "ai_message_sources", ["message_id"])

    op.create_table(
        "ai_conversation_summaries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("conversation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("summarized_through_message_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_messages.id", ondelete="SET NULL"), nullable=True),
        sa.Column("summary_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_conversation_summaries_conversation_id", "ai_conversation_summaries", ["conversation_id"])

    op.create_table(
        "ai_attachments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("conversation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("message_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_messages.id", ondelete="SET NULL"), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_path", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("processing_status", sa.String(length=32), nullable=False),
        sa.Column("extracted_summary", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_attachments_user_id", "ai_attachments", ["user_id"])
    op.create_index("ix_ai_attachments_conversation_id", "ai_attachments", ["conversation_id"])
    op.create_index("ix_ai_attachments_checksum", "ai_attachments", ["checksum"])

    op.create_table(
        "ai_attachment_chunks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("attachment_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_attachments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source_page_number", sa.Integer(), nullable=True),
        sa.Column("embedding_reference", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_attachment_chunks_attachment_id", "ai_attachment_chunks", ["attachment_id"])

    op.create_table(
        "ai_student_memory",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("memory_type", sa.String(length=48), nullable=False),
        sa.Column("memory_value", sa.Text(), nullable=False),
        sa.Column("source_reference", sa.String(length=255), nullable=True),
        sa.Column("user_confirmed", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_ai_student_memory_user_id", "ai_student_memory", ["user_id"])

    op.create_table(
        "ai_usage_limits",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("role_id", sa.Uuid(as_uuid=True), sa.ForeignKey("roles.id", ondelete="CASCADE"), nullable=True),
        sa.Column("daily_request_limit", sa.Integer(), nullable=False),
        sa.Column("monthly_request_limit", sa.Integer(), nullable=False),
        sa.Column("daily_token_limit", sa.Integer(), nullable=False),
        sa.Column("monthly_token_limit", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_usage_limits_user_id", "ai_usage_limits", ["user_id"])
    op.create_index("ix_ai_usage_limits_role_id", "ai_usage_limits", ["role_id"])

    op.create_table(
        "ai_feedback",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("message_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_messages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("feedback_type", sa.String(length=32), nullable=False),
        sa.Column("feedback_category", sa.String(length=64), nullable=True),
        sa.Column("feedback_comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_feedback_user_id", "ai_feedback", ["user_id"])
    op.create_index("ix_ai_feedback_message_id", "ai_feedback", ["message_id"])

    op.create_table(
        "ai_saved_resources",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("message_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_messages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("resource_type", sa.String(length=32), nullable=False),
        sa.Column("resource_reference", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_saved_resources_user_id", "ai_saved_resources", ["user_id"])
    op.create_index("ix_ai_saved_resources_message_id", "ai_saved_resources", ["message_id"])

    op.create_table(
        "ai_quiz_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("conversation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_conversations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("exam_category_id", sa.Uuid(as_uuid=True), sa.ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("subject_id", sa.Uuid(as_uuid=True), sa.ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("topic_id", sa.Uuid(as_uuid=True), sa.ForeignKey("topics.id", ondelete="SET NULL"), nullable=True),
        sa.Column("difficulty_level", sa.String(length=24), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False),
        sa.Column("total_questions", sa.Integer(), nullable=False),
        sa.Column("completed_questions", sa.Integer(), nullable=False),
        sa.Column("practice_score", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("questions_payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_quiz_sessions_user_id", "ai_quiz_sessions", ["user_id"])

    op.create_table(
        "ai_quiz_responses",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("quiz_session_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_quiz_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_reference", sa.String(length=128), nullable=False),
        sa.Column("user_answer", sa.Text(), nullable=False),
        sa.Column("evaluation_status", sa.String(length=32), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_quiz_responses_quiz_session_id", "ai_quiz_responses", ["quiz_session_id"])

    op.create_table(
        "ai_request_traces",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=False, unique=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("conversation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("ai_conversations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("selected_intent", sa.String(length=64), nullable=False),
        sa.Column("selected_strategy", sa.String(length=64), nullable=False),
        sa.Column("selected_model", sa.String(length=80), nullable=False),
        sa.Column("retrieval_result_count", sa.Integer(), nullable=False),
        sa.Column("tool_call_count", sa.Integer(), nullable=False),
        sa.Column("execution_status", sa.String(length=32), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_request_traces_request_id", "ai_request_traces", ["request_id"])
    op.create_index("ix_ai_request_traces_user_id", "ai_request_traces", ["user_id"])
    op.create_index("ix_ai_request_traces_created_at", "ai_request_traces", ["created_at"])

    op.create_table(
        "ai_platform_settings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("setting_key", sa.String(length=64), nullable=False, unique=True),
        sa.Column("copilot_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("enabled_modes", sa.JSON(), nullable=False),
        sa.Column("default_model", sa.String(length=80), nullable=False),
        sa.Column("reasoning_model", sa.String(length=80), nullable=False),
        sa.Column("daily_request_limit", sa.Integer(), nullable=False),
        sa.Column("monthly_request_limit", sa.Integer(), nullable=False),
        sa.Column("global_monthly_token_budget", sa.Integer(), nullable=False),
        sa.Column("max_upload_size_mb", sa.Integer(), nullable=False),
        sa.Column("allowed_file_types", sa.JSON(), nullable=False),
        sa.Column("search_grounding_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("retention_days", sa.Integer(), nullable=False),
        sa.Column("fallback_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("feedback_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("updated_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("ai_platform_settings")
    op.drop_table("ai_request_traces")
    op.drop_table("ai_quiz_responses")
    op.drop_table("ai_quiz_sessions")
    op.drop_table("ai_saved_resources")
    op.drop_table("ai_feedback")
    op.drop_table("ai_usage_limits")
    op.drop_table("ai_student_memory")
    op.drop_table("ai_attachment_chunks")
    op.drop_table("ai_attachments")
    op.drop_table("ai_conversation_summaries")
    op.drop_table("ai_message_sources")
    op.drop_table("ai_messages")
    op.drop_table("ai_prompt_versions")
    op.drop_table("ai_prompt_templates")
    op.drop_table("ai_conversations")
    op.drop_index("ix_ai_usage_logs_request_id", table_name="ai_usage_logs")
    op.drop_index("ix_ai_usage_logs_conversation_id", table_name="ai_usage_logs")
    op.drop_index("ix_ai_usage_logs_user_id", table_name="ai_usage_logs")
    op.drop_constraint("fk_ai_usage_logs_user_id", "ai_usage_logs", type_="foreignkey")
    op.drop_column("ai_usage_logs", "provider_error_code")
    op.drop_column("ai_usage_logs", "first_token_latency_ms")
    op.drop_column("ai_usage_logs", "cached_tokens")
    op.drop_column("ai_usage_logs", "request_id")
    op.drop_column("ai_usage_logs", "conversation_id")
    op.drop_column("ai_usage_logs", "user_id")
