"""LLM-free breadth-first Crawl4AI index & 1-hop sub-page link crawler.

Uses Crawl4AI's `AsyncWebCrawler` + `JsonCssExtractionStrategy` (`CacheMode.BYPASS`)
when the `crawl4ai` package is installed in the runtime environment, and parses
HTML using the exact same isolated `SELECTORS` mapping via BeautifulSoup when
running unit tests against fixtures or without a local browser runtime.
Never uses `LLMExtractionStrategy` or `NaivePDFProcessorStrategy`.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Awaitable, Callable
import json
import logging
import random
from typing import Any

from bs4 import BeautifulSoup
import httpx

from app.tnpsc_scraper.schemas import DiscoveredLink
from app.tnpsc_scraper.url_utils import is_official_tnpsc_url, is_pdf_url, is_tnpsc_detail_page, normalize_canonical_url

logger = logging.getLogger(__name__)

QUESTION_PAPER_SEED_URLS: tuple[str, ...] = (
    "https://www.tnpsc.gov.in/English/question_paper_withoutkey.html",
    "https://www.tnpsc.gov.in/English/descriptive-questions.html",
    "https://www.tnpsc.gov.in/English/previous-questions.html",
)

ANSWER_KEY_SEED_URLS: tuple[str, ...] = (
    "https://www.tnpsc.gov.in/english/answerkeys.aspx",
)

SEED_URLS: tuple[str, ...] = QUESTION_PAPER_SEED_URLS + ANSWER_KEY_SEED_URLS

# Isolated selector dictionary so live DOM changes are trivial to adjust.
SELECTORS: dict[str, Any] = {
    "name": "tnpsc_index_rows",
    "baseSelector": "table tr",
    "fields": [
        {"name": "cells", "selector": "td", "type": "list", "fields": [{"name": "text", "type": "text"}]},
        {
            "name": "links",
            "selector": "a[href]",
            "type": "list",
            "fields": [
                {"name": "label", "type": "text"},
                {"name": "href", "type": "attribute", "attribute": "href"},
            ],
        },
    ],
}

PageFetcher = Callable[[str], Awaitable[str]]


def _extract_rows_from_html(html: str, page_url: str, parent_context: str = "") -> tuple[list[DiscoveredLink], list[str]]:
    """Extract PDF links (with parent row context) and 1-hop detail page URLs."""
    soup = BeautifulSoup(html, "html.parser")
    pdf_links: list[DiscoveredLink] = []
    sub_pages: list[str] = []
    seen_local_sub: set[str] = set()

    # 1. Table row extraction matching SELECTORS["baseSelector"] ("table tr").
    rows = soup.select(SELECTORS["baseSelector"])
    matched_hrefs: set[str] = set()
    for row in rows:
        cells = [" ".join(td.get_text(" ", strip=True).split()) for td in row.select("td")]
        row_text = " | ".join(c for c in cells if c)
        combined_context = " | ".join(part for part in (parent_context, row_text) if part)
        date_hint = cells[1] if len(cells) >= 2 else None
        subject_name = cells[2] if len(cells) >= 3 else None

        for anchor in row.select("a[href]"):
            href = str(anchor.get("href") or "").strip()
            label = " ".join(anchor.get_text(" ", strip=True).split())
            canonical = normalize_canonical_url(href, base_url=page_url)
            if not canonical:
                continue
            matched_hrefs.add(canonical)
            if is_pdf_url(canonical):
                # On live TNPSC answerkeys.aspx tables the clickable <a> label is often just a date
                # (e.g. "17/11/2025") while the exam name is in the row's descriptive cell.
                is_date_only_label = bool(label and all(ch.isdigit() or ch in "/.- " for ch in label))
                row_title_candidates = [c for c in cells if len(c) > 6 and not all(ch.isdigit() or ch in "/.- " for ch in c)]
                if label and not is_date_only_label and label.lower() not in {"click here", "download", "view", "pdf", "final", "tentative"}:
                    title = label
                elif row_title_candidates:
                    title = max(row_title_candidates, key=len)[:300]
                else:
                    title = label or (cells[0] if cells else "") or canonical
                pdf_links.append(
                    DiscoveredLink(
                        url=canonical,
                        title=title,
                        source_page_url=page_url,
                        discovery_source="crawl4ai",
                        context_text=combined_context,
                        exam_date_raw=date_hint,
                        subject_name=subject_name,
                        key_hint=label,
                    )
                )
            elif is_tnpsc_detail_page(canonical) and canonical not in seen_local_sub:
                seen_local_sub.add(canonical)
                sub_pages.append(canonical)

    # 2. Catch any standalone links outside tables (e.g., archive list items).
    for anchor in soup.select("a[href]"):
        href = str(anchor.get("href") or "").strip()
        canonical = normalize_canonical_url(href, base_url=page_url)
        if not canonical or canonical in matched_hrefs:
            continue
        label = " ".join(anchor.get_text(" ", strip=True).split())
        if is_pdf_url(canonical):
            pdf_links.append(
                DiscoveredLink(
                    url=canonical,
                    title=label or canonical,
                    source_page_url=page_url,
                    discovery_source="crawl4ai",
                    context_text=parent_context or label,
                    key_hint=label,
                )
            )
        elif is_tnpsc_detail_page(canonical) and canonical not in seen_local_sub:
            seen_local_sub.add(canonical)
            sub_pages.append(canonical)

    return pdf_links, sub_pages


def _extract_links_from_css_json(
    extracted_json: str,
    page_url: str,
    parent_context: str = "",
) -> tuple[list[DiscoveredLink], list[str]]:
    """Parse output produced by Crawl4AI's `JsonCssExtractionStrategy`."""
    try:
        rows = json.loads(extracted_json) if extracted_json else []
    except ValueError:
        return [], []
    if not isinstance(rows, list):
        return [], []

    pdf_links: list[DiscoveredLink] = []
    sub_pages: list[str] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        cells = [
            " ".join(str(cell.get("text") or "").split())
            for cell in (row.get("cells") or [])
            if isinstance(cell, dict)
        ]
        row_text = " | ".join(c for c in cells if c)
        combined_context = " | ".join(part for part in (parent_context, row_text) if part)
        date_hint = cells[1] if len(cells) >= 2 else None
        subject_name = cells[2] if len(cells) >= 3 else None

        for link in row.get("links") or []:
            if not isinstance(link, dict):
                continue
            canonical = normalize_canonical_url(str(link.get("href") or ""), base_url=page_url)
            if not canonical:
                continue
            label = " ".join(str(link.get("label") or "").split())
            if is_pdf_url(canonical):
                pdf_links.append(
                    DiscoveredLink(
                        url=canonical,
                        title=label or (cells[0] if cells else "") or canonical,
                        source_page_url=page_url,
                        discovery_source="crawl4ai",
                        context_text=combined_context,
                        exam_date_raw=date_hint,
                        subject_name=subject_name,
                        key_hint=label,
                    )
                )
            elif is_tnpsc_detail_page(canonical):
                sub_pages.append(canonical)
    return pdf_links, sub_pages


class TnpscBfsCrawler:
    """Polite, bounded BFS crawler enforcing official host allowlist & loop guards."""

    def __init__(
        self,
        *,
        concurrency: int = 2,
        delay_sec: float = 1.0,
        max_depth: int = 1,
        max_pages: int = 150,
        timeout_sec: float = 25.0,
        max_retries: int = 2,
        fetcher: PageFetcher | None = None,
    ) -> None:
        self.concurrency = max(1, min(concurrency, 3))
        self.delay_sec = max(0.0, delay_sec)
        self.max_depth = max(0, max_depth)
        self.max_pages = max(1, max_pages)
        self.timeout_sec = timeout_sec
        self.max_retries = max(0, max_retries)
        self._fetcher = fetcher

    async def crawl(
        self,
        seed_urls: tuple[str, ...] = SEED_URLS,
    ) -> tuple[list[DiscoveredLink], int, list[dict[str, str]]]:
        """Run BFS crawl up to `max_depth` and `max_pages`.

        Returns (pdf_links, pages_crawled, errors).
        """
        visited: set[str] = set()
        queue: deque[tuple[str, int, str]] = deque()
        for raw_seed in seed_urls:
            canonical = normalize_canonical_url(raw_seed)
            if canonical and canonical not in visited:
                visited.add(canonical)
                queue.append((canonical, 0, ""))

        found_pdfs: dict[str, DiscoveredLink] = {}
        errors: list[dict[str, str]] = []
        pages_crawled = 0
        semaphore = asyncio.Semaphore(self.concurrency)

        # Prefer Crawl4AI AsyncWebCrawler + JsonCssExtractionStrategy if installed and no custom fetcher supplied.
        use_crawl4ai_sdk = False
        if self._fetcher is None:
            try:
                from crawl4ai import AsyncWebCrawler, CacheMode, CrawlerRunConfig  # noqa: F401
                from crawl4ai.extraction_strategy import JsonCssExtractionStrategy  # noqa: F401
                use_crawl4ai_sdk = True
            except ImportError:
                use_crawl4ai_sdk = False

        if use_crawl4ai_sdk:
            from crawl4ai import AsyncWebCrawler, CacheMode, CrawlerRunConfig
            from crawl4ai.extraction_strategy import JsonCssExtractionStrategy

            strategy = JsonCssExtractionStrategy(SELECTORS, verbose=False)
            run_config = CrawlerRunConfig(
                cache_mode=CacheMode.BYPASS,
                extraction_strategy=strategy,
                word_count_threshold=1,
            )
            async with AsyncWebCrawler() as crawler:
                while queue and pages_crawled < self.max_pages:
                    batch: list[tuple[str, int, str]] = []
                    while queue and len(batch) < self.concurrency and pages_crawled + len(batch) < self.max_pages:
                        batch.append(queue.popleft())

                    async def _fetch_sdk(item: tuple[str, int, str]) -> tuple[tuple[str, int, str], list[DiscoveredLink], list[str], str | None]:
                        url, depth, ctx = item
                        async with semaphore:
                            if self.delay_sec > 0 and pages_crawled > 0:
                                await asyncio.sleep(self.delay_sec)
                            try:
                                res = await crawler.arun(url=url, config=run_config)
                                if not res.success:
                                    return item, [], [], getattr(res, "error_message", "crawl failed")
                                pdfs, subs = _extract_links_from_css_json(res.extracted_content or "", url, ctx)
                                if not pdfs and not subs and getattr(res, "html", ""):
                                    pdfs, subs = _extract_rows_from_html(res.html, url, ctx)
                                return item, pdfs, subs, None
                            except Exception as exc:
                                return item, [], [], str(exc)

                    results = await asyncio.gather(*(_fetch_sdk(item) for item in batch))
                    for (url, depth, _ctx), pdfs, subs, err in results:
                        pages_crawled += 1
                        if err:
                            errors.append({"source": "crawl4ai", "url": url, "error": err})
                            continue
                        for pdf in pdfs:
                            found_pdfs.setdefault(pdf.url, pdf)
                        if depth < self.max_depth:
                            for sub in subs:
                                if sub not in visited and is_official_tnpsc_url(sub):
                                    visited.add(sub)
                                    sub_ctx = pdfs[0].context_text if pdfs else ""
                                    queue.append((sub, depth + 1, sub_ctx))
            return list(found_pdfs.values()), pages_crawled, errors

        # Fixture / standalone polite HTTP fetcher using the same SELECTORS mapping.
        async with httpx.AsyncClient(
            timeout=self.timeout_sec,
            follow_redirects=False,
            headers={"User-Agent": "TNPSC-AI-Academy-Scraper/1.0 (+official-public-index)"},
        ) as client:

            async def _default_fetch(url: str) -> str:
                if not is_official_tnpsc_url(url):
                    raise ValueError(f"Blocked non-TNPSC host: {url}")
                last_exc: Exception | None = None
                for attempt in range(self.max_retries + 1):
                    try:
                        resp = await client.get(url)
                        if resp.status_code in {301, 302, 303, 307, 308}:
                            loc = resp.headers.get("location") or ""
                            redirect_url = normalize_canonical_url(loc, base_url=url)
                            if not redirect_url:
                                raise ValueError(f"Blocked redirect off tnpsc.gov.in: {loc}")
                            resp = await client.get(redirect_url)
                        resp.raise_for_status()
                        return resp.text
                    except Exception as exc:
                        last_exc = exc
                        if attempt < self.max_retries:
                            backoff = (0.5 * (2**attempt)) + random.uniform(0.05, 0.25)
                            await asyncio.sleep(backoff)
                assert last_exc is not None
                raise last_exc

            fetch = self._fetcher or _default_fetch

            while queue and pages_crawled < self.max_pages:
                batch = []
                while queue and len(batch) < self.concurrency and pages_crawled + len(batch) < self.max_pages:
                    batch.append(queue.popleft())

                async def _process(item: tuple[str, int, str]) -> tuple[tuple[str, int, str], list[DiscoveredLink], list[str], str | None]:
                    url, depth, ctx = item
                    async with semaphore:
                        if self.delay_sec > 0 and pages_crawled > 0:
                            await asyncio.sleep(self.delay_sec)
                        try:
                            html = await fetch(url)
                            pdfs, subs = _extract_rows_from_html(html, url, ctx)
                            return item, pdfs, subs, None
                        except Exception as exc:
                            return item, [], [], str(exc)

                results = await asyncio.gather(*(_process(item) for item in batch))
                for (url, depth, _ctx), pdfs, subs, err in results:
                    pages_crawled += 1
                    if err:
                        errors.append({"source": "crawl4ai", "url": url, "error": err})
                        continue
                    for pdf in pdfs:
                        found_pdfs.setdefault(pdf.url, pdf)
                    if depth < self.max_depth:
                        for sub in subs:
                            if sub not in visited and is_official_tnpsc_url(sub):
                                visited.add(sub)
                                queue.append((sub, depth + 1, f"Parent: {url}"))

        return list(found_pdfs.values()), pages_crawled, errors
