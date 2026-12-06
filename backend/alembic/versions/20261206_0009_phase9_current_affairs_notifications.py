"""Phase 9: Current Affairs Intelligence, Quizzes, Monthly Compilations & Notification Preferences."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009_phase9_current_affairs"
down_revision: Union[str, None] = "0008_phase8_adaptive_learning"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "current_affairs_sources",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False, server_default="RSS"),
        sa.Column("base_url", sa.Text(), nullable=False),
        sa.Column("feed_url", sa.Text(), nullable=True),
        sa.Column("authority_level", sa.String(length=64), nullable=False, server_default="OFFICIAL_GOV"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sync_interval_hours", sa.Integer(), nullable=False, server_default="24"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(length=32), nullable=True),
        sa.Column("last_sync_error", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "current_affairs_articles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("source_id", sa.Uuid(as_uuid=True), sa.ForeignKey("current_affairs_sources.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title_en", sa.String(length=350), nullable=False),
        sa.Column("title_ta", sa.String(length=350), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False, server_default="TAMIL_NADU"),
        sa.Column("source_name", sa.String(length=200), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("original_published_date", sa.Date(), nullable=True),
        sa.Column("event_date", sa.Date(), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("original_language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("summary_en", sa.Text(), nullable=False),
        sa.Column("summary_ta", sa.Text(), nullable=True),
        sa.Column("explanation_en", sa.Text(), nullable=True),
        sa.Column("explanation_ta", sa.Text(), nullable=True),
        sa.Column("key_facts", sa.JSON(), nullable=True),
        sa.Column("revision_points", sa.JSON(), nullable=True),
        sa.Column("syllabus_topic_ids", sa.JSON(), nullable=True),
        sa.Column("exam_category_ids", sa.JSON(), nullable=True),
        sa.Column("content_checksum", sa.String(length=64), nullable=False, unique=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
        sa.Column("publication_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("reviewed_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("published_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ca_articles_category", "current_affairs_articles", ["category"])
    op.create_index("ix_ca_articles_pub_status", "current_affairs_articles", ["publication_status"])
    op.create_index("ix_ca_articles_event_date", "current_affairs_articles", ["event_date"])

    op.create_table(
        "current_affairs_quizzes",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("quiz_type", sa.String(length=32), nullable=False, server_default="DAILY"),
        sa.Column("category", sa.String(length=64), nullable=True),
        sa.Column("exam_category_id", sa.Uuid(as_uuid=True), sa.ForeignKey("exam_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("quiz_date", sa.Date(), nullable=False),
        sa.Column("publication_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "current_affairs_quiz_questions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("quiz_id", sa.Uuid(as_uuid=True), sa.ForeignKey("current_affairs_quizzes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("article_id", sa.Uuid(as_uuid=True), sa.ForeignKey("current_affairs_articles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("question_text_en", sa.Text(), nullable=False),
        sa.Column("question_text_ta", sa.Text(), nullable=True),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("accepted_answers", sa.JSON(), nullable=False),
        sa.Column("explanation_en", sa.Text(), nullable=True),
        sa.Column("explanation_ta", sa.Text(), nullable=True),
        sa.Column("event_date", sa.Date(), nullable=True),
        sa.Column("source_reference", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="PENDING_REVIEW"),
    )

    op.create_table(
        "current_affairs_compilations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("month", sa.Integer(), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="en"),
        sa.Column("title", sa.String(length=250), nullable=False),
        sa.Column("article_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("storage_path", sa.Text(), nullable=True),
        sa.Column("generated_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("year", "month", "language", name="uq_ca_compilation_yml"),
    )

    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("in_app_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("email_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("quiet_hours_start", sa.String(length=8), nullable=True),
        sa.Column("quiet_hours_end", sa.String(length=8), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="Asia/Kolkata"),
        sa.Column("disabled_categories", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    for tbl in [
        "notification_preferences",
        "current_affairs_compilations",
        "current_affairs_quiz_questions",
        "current_affairs_quizzes",
        "current_affairs_articles",
        "current_affairs_sources",
    ]:
        op.drop_table(tbl)
