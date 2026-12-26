"""Self-hosted, LLM-free TNPSC updates & PYQ link scraper (Apify replacement)."""

from app.tnpsc_scraper.schemas import (
    DiscoverySource,
    DocType,
    ExamGroup,
    ScrapedDocument,
    ScrapeRunSummary,
    key_priority_for,
)

__all__ = [
    "DiscoverySource",
    "DocType",
    "ExamGroup",
    "ScrapedDocument",
    "ScrapeRunSummary",
    "key_priority_for",
]
