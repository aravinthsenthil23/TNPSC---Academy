"""Persist question-paper scan practice results."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0010_scan_question_practice"
down_revision: Union[str, None] = "0009_phase9_current_affairs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "scan_practice_attempts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("student_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("selected_option", sa.String(length=16), nullable=False),
        sa.Column("correct_option", sa.String(length=16), nullable=True),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column("answer_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("evidence_sources", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_scan_practice_student_created",
        "scan_practice_attempts",
        ["student_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_scan_practice_student_created", table_name="scan_practice_attempts")
    op.drop_table("scan_practice_attempts")
