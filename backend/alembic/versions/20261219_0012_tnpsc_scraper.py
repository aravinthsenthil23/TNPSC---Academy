"""Self-hosted TNPSC updates & PYQ link scraper tables."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012_tnpsc_scraper"
down_revision: Union[str, None] = "0011_tnpsc_ingestion"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tnpsc_scrape_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="running"),
        sa.Column("sources_used", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("pages_crawled", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("new_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_summary", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )
    op.create_index("ix_tnpsc_scrape_runs_status", "tnpsc_scrape_runs", ["status"])

    op.create_table(
        "tnpsc_scraped_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("canonical_url", sa.Text(), nullable=False, unique=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("doc_type", sa.String(32), nullable=False, server_default="other"),
        sa.Column("exam_group", sa.String(48), nullable=False, server_default="Other"),
        sa.Column("exam_date", sa.Date(), nullable=True),
        sa.Column("exam_year", sa.Integer(), nullable=True),
        sa.Column("subject_code", sa.String(64), nullable=True),
        sa.Column("subject_name", sa.String(240), nullable=True),
        sa.Column("source_page_url", sa.Text(), nullable=False),
        sa.Column("discovery_source", sa.String(24), nullable=False, server_default="crawl4ai"),
        sa.Column("key_priority", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("first_seen_run_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("last_seen_run_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("is_new", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("http_etag", sa.String(256), nullable=True),
        sa.Column("http_last_modified", sa.String(128), nullable=True),
        sa.Column("content_length_bytes", sa.BigInteger(), nullable=True),
        sa.Column("local_pdf_path", sa.Text(), nullable=True),
    )
    op.create_index("ix_tnpsc_scraped_docs_doc_type", "tnpsc_scraped_documents", ["doc_type"])
    op.create_index("ix_tnpsc_scraped_docs_exam_group", "tnpsc_scraped_documents", ["exam_group"])
    op.create_index("ix_tnpsc_scraped_docs_exam_year", "tnpsc_scraped_documents", ["exam_year"])
    op.create_index("ix_tnpsc_scraped_docs_exam_date", "tnpsc_scraped_documents", ["exam_date"])
    op.create_index("ix_tnpsc_scraped_docs_first_seen_at", "tnpsc_scraped_documents", ["first_seen_at"])
    op.create_index("ix_tnpsc_scraped_docs_first_seen_run", "tnpsc_scraped_documents", ["first_seen_run_id"])


def downgrade() -> None:
    op.drop_index("ix_tnpsc_scraped_docs_first_seen_run", table_name="tnpsc_scraped_documents")
    op.drop_index("ix_tnpsc_scraped_docs_first_seen_at", table_name="tnpsc_scraped_documents")
    op.drop_index("ix_tnpsc_scraped_docs_exam_date", table_name="tnpsc_scraped_documents")
    op.drop_index("ix_tnpsc_scraped_docs_exam_year", table_name="tnpsc_scraped_documents")
    op.drop_index("ix_tnpsc_scraped_docs_exam_group", table_name="tnpsc_scraped_documents")
    op.drop_index("ix_tnpsc_scraped_docs_doc_type", table_name="tnpsc_scraped_documents")
    op.drop_table("tnpsc_scraped_documents")
    op.drop_index("ix_tnpsc_scrape_runs_status", table_name="tnpsc_scrape_runs")
    op.drop_table("tnpsc_scrape_runs")
