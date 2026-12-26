"""Orchestration service for the self-hosted TNPSC updates & PYQ link scraper."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any

import httpx

from app.core.config import get_settings
from app.tnpsc_scraper.adapters import (
    DEFAULT_DISCOVERY_QUERIES,
    DegoogAdapter,
    SearXNGAdapter,
    discover_from_search,
)
from app.tnpsc_scraper.classifier import classify_link
from app.tnpsc_scraper.crawler import SEED_URLS, TnpscBfsCrawler
from app.tnpsc_scraper.exporter import check_head_metadata, download_pdf, write_exports
from app.tnpsc_scraper.repository import SqlAlchemyScraperRepository, SqliteScraperRepository
from app.tnpsc_scraper.schemas import DiscoveredLink, ScrapedDocument, ScrapeRunSummary

logger = logging.getLogger(__name__)


async def run_scraper_pipeline(
    repo: SqlAlchemyScraperRepository | SqliteScraperRepository,
    *,
    dry_run: bool = False,
    skip_crawl4ai: bool = False,
    skip_search: bool = False,
    max_pages: int | None = None,
    max_depth: int | None = None,
    exam_group_filter: str | None = None,
    doc_type_filter: str | None = None,
    check_headers: bool = False,
    download_pdfs: bool = False,
    seed_urls: tuple[str, ...] = SEED_URLS,
    queries: tuple[str, ...] = DEFAULT_DISCOVERY_QUERIES,
    crawler: TnpscBfsCrawler | None = None,
    searxng: SearXNGAdapter | None = None,
    degoog: DegoogAdapter | None = None,
    export_dir: str | Path | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> tuple[ScrapeRunSummary, list[ScrapedDocument]]:
    """Execute one idempotent discovery + BFS crawl + classify + persist + export run."""
    settings = get_settings()
    eff_max_pages = max_pages if max_pages is not None else settings.TNPSC_SCRAPER_MAX_PAGES
    eff_max_depth = max_depth if max_depth is not None else settings.TNPSC_SCRAPER_MAX_DEPTH
    eff_export_dir = Path(export_dir or settings.TNPSC_SCRAPER_EXPORT_DIR)

    is_async_repo = isinstance(repo, SqlAlchemyScraperRepository)
    run_id = await repo.start_run() if is_async_repo else repo.start_run()

    sources_used: list[str] = []
    errors: list[dict[str, str]] = []
    pages_crawled = 0
    raw_links: dict[str, DiscoveredLink] = {}

    # 1. Search discovery (SearXNG primary -> Degoog fallback).
    if not skip_search:
        search_links, search_sources, search_errors = await discover_from_search(
            queries=queries,
            searxng=searxng,
            degoog=degoog,
        )
        sources_used.extend(search_sources)
        errors.extend(search_errors)
        for link in search_links:
            raw_links.setdefault(link.url, link)

    # 2. Crawl4AI / BFS index + 1-hop sub-page extraction.
    if not skip_crawl4ai:
        bfs = crawler or TnpscBfsCrawler(
            concurrency=settings.TNPSC_SCRAPER_CONCURRENCY,
            delay_sec=settings.TNPSC_SCRAPER_DELAY_SEC,
            max_depth=eff_max_depth,
            max_pages=eff_max_pages,
            timeout_sec=settings.TNPSC_SCRAPER_TIMEOUT_SECONDS,
        )
        crawl_links, pages_crawled, crawl_errors = await bfs.crawl(seed_urls=seed_urls)
        sources_used.append("crawl4ai")
        errors.extend(crawl_errors)
        for link in crawl_links:
            # Prefer crawl4ai entry with richer parent row context over bare search link.
            raw_links[link.url] = link

    # 3. Rule-based classification & optional filters.
    classified: list[ScrapedDocument] = []
    for link in raw_links.values():
        doc = classify_link(link)
        if exam_group_filter and doc.exam_group.lower() != exam_group_filter.strip().lower():
            continue
        if doc_type_filter and doc.doc_type.lower() != doc_type_filter.strip().lower():
            continue
        classified.append(doc)

    # 4. Optional polite HEAD check & streaming PDF download.
    if (check_headers or download_pdfs) and classified:
        owns_client = http_client is None
        client = http_client or httpx.AsyncClient(
            timeout=settings.TNPSC_SCRAPER_TIMEOUT_SECONDS,
            follow_redirects=False,
        )
        try:
            pdf_dir = eff_export_dir / "pdfs"
            for doc in classified:
                if check_headers:
                    etag, last_mod, size = await check_head_metadata(doc, client=client)
                    doc.http_etag = etag
                    doc.http_last_modified = last_mod
                    doc.content_length_bytes = size
                    if settings.TNPSC_SCRAPER_DELAY_SEC > 0:
                        await asyncio.sleep(settings.TNPSC_SCRAPER_DELAY_SEC)
                if download_pdfs and not dry_run:
                    try:
                        path, etag, last_mod, size = await download_pdf(
                            doc.canonical_url,
                            pdf_dir,
                            max_pdf_mb=settings.TNPSC_SCRAPER_MAX_PDF_MB,
                            client=client,
                        )
                        doc.local_pdf_path = str(path)
                        doc.http_etag = etag or doc.http_etag
                        doc.http_last_modified = last_mod or doc.http_last_modified
                        doc.content_length_bytes = size
                    except Exception as exc:
                        errors.append({"source": "pdf_download", "url": doc.canonical_url, "error": str(exc)})
        finally:
            if owns_client:
                await client.aclose()

    # 5. Persist & diff (skip DB upsert on dry-run).
    new_found = 0
    updated_found = 0
    persisted: list[ScrapedDocument] = classified
    if not dry_run:
        if is_async_repo:
            new_found, updated_found, persisted = await repo.upsert_documents(run_id, classified)  # type: ignore[arg-type]
        else:
            new_found, updated_found, persisted = repo.upsert_documents(run_id, classified)  # type: ignore[arg-type]
        tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        write_exports(persisted, eff_export_dir, timestamp_tag=tag)

    status = "dry_run" if dry_run else ("completed_with_errors" if errors else "completed")
    finish_kwargs: dict[str, Any] = {
        "status": status,
        "sources_used": sorted(set(sources_used)),
        "pages_crawled": pages_crawled,
        "total_found": len(classified),
        "new_found": new_found,
        "updated_found": updated_found,
        "errors": errors,
    }
    summary = (
        await repo.finish_run(run_id, **finish_kwargs)  # type: ignore[arg-type]
        if is_async_repo
        else repo.finish_run(run_id, **finish_kwargs)  # type: ignore[arg-type]
    )
    return summary, persisted
