"""Pydantic dataset schemas matching Apify-style TNPSC document records."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

DocType = Literal[
    "final_key",
    "tentative_key",
    "question_paper",
    "notification",
    "addendum",
    "result",
    "other",
]

ExamGroup = Literal[
    "Group I",
    "Group II/IIA",
    "Group IV",
    "VAO",
    "Combined Technical",
    "Other",
]

DiscoverySource = Literal["crawl4ai", "searxng", "degoog"]

KEY_PRIORITY: dict[str, int] = {
    "final_key": 3,
    "tentative_key": 2,
    "question_paper": 1,
    "addendum": 1,
    "result": 1,
    "notification": 1,
    "other": 0,
}


def key_priority_for(doc_type: str) -> int:
    """Return numeric preference score so final_key always outranks tentative_key."""
    return KEY_PRIORITY.get(doc_type, 0)


class DiscoveredLink(BaseModel):
    """Raw extracted link plus parent row context before full classification."""

    url: str
    title: str
    source_page_url: str
    discovery_source: DiscoverySource
    context_text: str = ""
    exam_date_raw: str | None = None
    subject_code: str | None = None
    subject_name: str | None = None
    key_hint: str | None = None


class ScrapedDocument(BaseModel):
    """Normalized canonical TNPSC document record."""

    canonical_url: str
    title: str
    doc_type: DocType = "other"
    exam_group: ExamGroup = "Other"
    exam_date: date | None = None
    exam_year: int | None = None
    subject_code: str | None = None
    subject_name: str | None = None
    source_page_url: str
    discovery_source: DiscoverySource = "crawl4ai"
    key_priority: int = 0
    first_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_new: bool = False
    http_etag: str | None = None
    http_last_modified: str | None = None
    content_length_bytes: int | None = None
    local_pdf_path: str | None = None

    def to_export_dict(self) -> dict[str, object]:
        """Serialize cleanly to flat JSON/CSV-friendly dictionary."""
        return {
            "canonical_url": self.canonical_url,
            "title": self.title,
            "doc_type": self.doc_type,
            "exam_group": self.exam_group,
            "exam_date": self.exam_date.isoformat() if self.exam_date else None,
            "exam_year": self.exam_year,
            "subject_code": self.subject_code,
            "subject_name": self.subject_name,
            "source_page_url": self.source_page_url,
            "discovery_source": self.discovery_source,
            "key_priority": self.key_priority,
            "first_seen_at": self.first_seen_at.isoformat(),
            "last_seen_at": self.last_seen_at.isoformat(),
            "is_new": self.is_new,
            "http_etag": self.http_etag,
            "http_last_modified": self.http_last_modified,
            "content_length_bytes": self.content_length_bytes,
            "local_pdf_path": self.local_pdf_path,
        }


class ScrapeRunSummary(BaseModel):
    """Summary metrics for a single scraper execution."""

    id: str
    started_at: datetime
    finished_at: datetime | None = None
    status: str = "running"
    sources_used: list[str] = Field(default_factory=list)
    pages_crawled: int = 0
    total_found: int = 0
    new_found: int = 0
    updated_found: int = 0
    error_count: int = 0
    error_summary: list[dict[str, str]] = Field(default_factory=list)
