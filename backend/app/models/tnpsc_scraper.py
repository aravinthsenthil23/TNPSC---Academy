"""ORM models for the self-hosted TNPSC updates & PYQ link scraper."""

from __future__ import annotations

from datetime import date, datetime, timezone
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TNPSCScrapeRun(Base):
    """Execution audit row for one scraper run (enables diffing and health checks)."""

    __tablename__ = "tnpsc_scrape_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="running", nullable=False, index=True)
    sources_used: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    pages_crawled: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_summary: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)


class TNPSCScrapedDocument(Base):
    """Canonical discovered TNPSC PDF/document record (Apify dataset replacement)."""

    __tablename__ = "tnpsc_scraped_documents"
    __table_args__ = (
        Index("ix_tnpsc_scraped_docs_doc_type", "doc_type"),
        Index("ix_tnpsc_scraped_docs_exam_group", "exam_group"),
        Index("ix_tnpsc_scraped_docs_exam_year", "exam_year"),
        Index("ix_tnpsc_scraped_docs_exam_date", "exam_date"),
        Index("ix_tnpsc_scraped_docs_first_seen_at", "first_seen_at"),
        Index("ix_tnpsc_scraped_docs_first_seen_run", "first_seen_run_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    canonical_url: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(32), default="other", nullable=False)
    exam_group: Mapped[str] = mapped_column(String(48), default="Other", nullable=False)
    exam_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    exam_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subject_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    subject_name: Mapped[str | None] = mapped_column(String(240), nullable=True)
    source_page_url: Mapped[str] = mapped_column(Text, nullable=False)
    discovery_source: Mapped[str] = mapped_column(String(24), default="crawl4ai", nullable=False)
    key_priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    first_seen_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    last_seen_run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    is_new: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    http_etag: Mapped[str | None] = mapped_column(String(256), nullable=True)
    http_last_modified: Mapped[str | None] = mapped_column(String(128), nullable=True)
    content_length_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    local_pdf_path: Mapped[str | None] = mapped_column(Text, nullable=True)
