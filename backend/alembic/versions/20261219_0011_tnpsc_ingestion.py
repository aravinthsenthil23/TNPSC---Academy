"""Resumable TNPSC question ingestion tables."""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0011_tnpsc_ingestion"
down_revision: Union[str, None] = "0010_scan_question_practice"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table("tnpsc_papers",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True), sa.Column("canonical_url", sa.Text(), nullable=False, unique=True),
        sa.Column("pdf_sha256", sa.String(64), unique=True), sa.Column("exam", sa.String(80), nullable=False, server_default="Other"),
        sa.Column("year", sa.Integer()), sa.Column("paper_name", sa.String(300), nullable=False), sa.Column("subject_code", sa.String(80)),
        sa.Column("key_status", sa.String(20), nullable=False, server_default="tentative"), sa.Column("source_type", sa.String(40), nullable=False, server_default="official_tnpsc_pdf"),
        sa.Column("license_attribution", sa.Text()), sa.Column("page_count", sa.Integer()), sa.Column("ingestion_status", sa.String(20), nullable=False, server_default="discovered"),
        sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_tnpsc_papers_exam", "tnpsc_papers", ["exam"])
    op.create_index("ix_tnpsc_papers_year", "tnpsc_papers", ["year"])
    op.create_index("ix_tnpsc_papers_key_status", "tnpsc_papers", ["key_status"])
    op.create_index("ix_tnpsc_papers_ingestion_status", "tnpsc_papers", ["ingestion_status"])
    op.create_index("ix_tnpsc_papers_exam_year", "tnpsc_papers", ["exam", "year"])
    op.create_table("tnpsc_ingestion_chunks",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True), sa.Column("paper_id", sa.Uuid(as_uuid=True), sa.ForeignKey("tnpsc_papers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("page_start", sa.Integer(), nullable=False), sa.Column("page_end", sa.Integer(), nullable=False), sa.Column("is_scanned", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("detected_symbol_fonts", sa.JSON(), nullable=False, server_default=sa.text("'[]'")), sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"), sa.Column("last_error", sa.Text()), sa.Column("raw_checkpoint_path", sa.Text()), sa.Column("model_used", sa.String(120)),
        sa.UniqueConstraint("paper_id", "page_start", "page_end", name="uq_tnpsc_chunk_pages"))
    op.create_index("ix_tnpsc_ingestion_chunks_paper_id", "tnpsc_ingestion_chunks", ["paper_id"])
    op.create_index("ix_tnpsc_ingestion_chunks_status", "tnpsc_ingestion_chunks", ["status"])
    op.create_table("tnpsc_questions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True), sa.Column("slug", sa.String(100), nullable=False, unique=True), sa.Column("normalized_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("question_en", sa.Text()), sa.Column("question_ta", sa.Text()), sa.Column("options", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("correct_option", sa.String(1)), sa.Column("explanation_en", sa.Text()), sa.Column("explanation_ta", sa.Text()), sa.Column("subject_unit", sa.String(200)),
        sa.Column("key_status", sa.String(20), nullable=False, server_default="tentative"), sa.Column("needs_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("review_reasons", sa.JSON(), nullable=False, server_default=sa.text("'[]'")), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))
    for column in ("subject_unit", "key_status", "needs_review"):
        op.create_index(f"ix_tnpsc_questions_{column}", "tnpsc_questions", [column])
    op.create_index("ix_tnpsc_questions_review_status", "tnpsc_questions", ["needs_review", "key_status"])
    op.create_table("tnpsc_question_appearances",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True), sa.Column("question_id", sa.Uuid(as_uuid=True), sa.ForeignKey("tnpsc_questions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("paper_id", sa.Uuid(as_uuid=True), sa.ForeignKey("tnpsc_papers.id", ondelete="CASCADE"), nullable=False), sa.Column("q_no", sa.Integer()),
        sa.Column("paper_section", sa.String(120)), sa.Column("answer_in_paper", sa.String(1)), sa.UniqueConstraint("paper_id", "q_no", name="uq_tnpsc_appearance_paper_qno"))
    op.create_index("ix_tnpsc_appearance_question", "tnpsc_question_appearances", ["question_id"])


def downgrade() -> None:
    op.drop_table("tnpsc_question_appearances")
    op.drop_table("tnpsc_questions")
    op.drop_table("tnpsc_ingestion_chunks")
    op.drop_table("tnpsc_papers")
