"""Separate SearXNG and Degoog discovery adapters (no shared JSON assumptions)."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import get_settings
from app.tnpsc_scraper.schemas import DiscoveredLink
from app.tnpsc_scraper.url_utils import is_pdf_url, is_tnpsc_detail_page, normalize_canonical_url

logger = logging.getLogger(__name__)

DEFAULT_DISCOVERY_QUERIES: tuple[str, ...] = (
    "site:tnpsc.gov.in/Document/Answerkeyfinalresult filetype:pdf",
    'site:tnpsc.gov.in "Answer Key" filetype:pdf',
    'site:tnpsc.gov.in "Group IV" OR "Group II" OR "Group I" "Question" filetype:pdf',
)


def _clean_text(value: Any, limit: int = 400) -> str:
    return " ".join(str(value or "").split())[:limit]


class SearXNGAdapterError(RuntimeError):
    """Raised when SearXNG fails or JSON output format is disabled."""


class SearXNGAdapter:
    """Queries SearXNG `GET /search?q=...&format=json&pageno=...`."""

    def __init__(
        self,
        base_url: str | None = None,
        *,
        timeout: float = 12.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url if base_url is not None else settings.SEARXNG_BASE_URL).strip().rstrip("/")
        self.timeout = timeout
        self._client = client

    async def search(self, query: str, *, pageno: int = 1) -> list[DiscoveredLink]:
        if not self.base_url:
            return []
        url = f"{self.base_url}/search"
        params = {"q": query, "format": "json", "pageno": pageno}
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self.timeout, follow_redirects=False)
        try:
            response = await client.get(url, params=params)
        finally:
            if owns_client:
                await client.aclose()

        content_type = (response.headers.get("content-type") or "").lower()
        if response.status_code == 403 or (
            response.status_code == 200 and "json" not in content_type
        ):
            msg = (
                "SearXNG returned non-JSON or 403. Enable JSON output under "
                "`search: formats: [html, json]` in SearXNG's settings.yml."
            )
            logger.warning(msg)
            raise SearXNGAdapterError(msg)

        response.raise_for_status()
        try:
            payload = response.json()
        except ValueError as exc:
            msg = (
                "SearXNG response was not valid JSON. Enable JSON output under "
                "`search: formats: [html, json]` in SearXNG's settings.yml."
            )
            logger.warning(msg)
            raise SearXNGAdapterError(msg) from exc

        rows = payload.get("results", []) if isinstance(payload, dict) else []
        links: list[DiscoveredLink] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            canonical = normalize_canonical_url(str(row.get("url") or ""))
            if not canonical or not (is_pdf_url(canonical) or is_tnpsc_detail_page(canonical)):
                continue
            links.append(
                DiscoveredLink(
                    url=canonical,
                    title=_clean_text(row.get("title")) or canonical,
                    source_page_url=canonical,
                    discovery_source="searxng",
                    context_text=_clean_text(row.get("content") or row.get("snippet"), 600),
                )
            )
        return links


class DegoogAdapter:
    """Queries Degoog `GET /api/search?q=...` with defensive schema parsing."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        *,
        timeout: float = 12.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url if base_url is not None else settings.DEGOOG_BASE_URL).strip().rstrip("/")
        self.api_key = (api_key if api_key is not None else getattr(settings, "DEGOOG_API_KEY", "")).strip()
        self.timeout = timeout
        self._client = client

    async def search(self, query: str) -> list[DiscoveredLink]:
        if not self.base_url:
            return []
        url = f"{self.base_url}/api/search"
        headers: dict[str, str] = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=self.timeout, follow_redirects=False)
        try:
            response = await client.get(url, params={"q": query}, headers=headers)
        finally:
            if owns_client:
                await client.aclose()

        response.raise_for_status()
        payload = response.json()
        rows: list[Any] = []
        if isinstance(payload, dict):
            if isinstance(payload.get("results"), list):
                rows = payload["results"]
            elif isinstance(payload.get("web"), list):
                rows = payload["web"]
            elif isinstance(payload.get("items"), list):
                rows = payload["items"]

        links: list[DiscoveredLink] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            raw_url = row.get("url") or row.get("link") or row.get("href") or ""
            canonical = normalize_canonical_url(str(raw_url))
            if not canonical or not (is_pdf_url(canonical) or is_tnpsc_detail_page(canonical)):
                continue
            title = _clean_text(row.get("title") or row.get("name")) or canonical
            snippet = _clean_text(row.get("snippet") or row.get("content") or row.get("description"), 600)
            links.append(
                DiscoveredLink(
                    url=canonical,
                    title=title,
                    source_page_url=canonical,
                    discovery_source="degoog",
                    context_text=snippet,
                )
            )
        return links


async def discover_from_search(
    queries: tuple[str, ...] = DEFAULT_DISCOVERY_QUERIES,
    *,
    searxng: SearXNGAdapter | None = None,
    degoog: DegoogAdapter | None = None,
) -> tuple[list[DiscoveredLink], list[str], list[dict[str, str]]]:
    """Run SearXNG primary discovery with automatic Degoog fallback/supplement.

    Returns (links, sources_used, errors).
    """
    primary = searxng or SearXNGAdapter()
    fallback = degoog or DegoogAdapter()

    deduped: dict[str, DiscoveredLink] = {}
    sources_used: list[str] = []
    errors: list[dict[str, str]] = []
    searxng_ok = False
    degoog_ok = False

    for query in queries:
        query_links: list[DiscoveredLink] = []
        try:
            query_links = await primary.search(query, pageno=1)
            searxng_ok = True
        except Exception as exc:
            errors.append({"source": "searxng", "query": query, "error": str(exc)})
            logger.warning("SearXNG query failed (%s): %s", query, exc)

        if not query_links:
            try:
                fb_links = await fallback.search(query)
                if fb_links:
                    degoog_ok = True
                    query_links.extend(fb_links)
                else:
                    degoog_ok = True
            except Exception as exc:
                errors.append({"source": "degoog", "query": query, "error": str(exc)})
                logger.warning("Degoog fallback failed (%s): %s", query, exc)

        for link in query_links:
            deduped.setdefault(link.url, link)

    if searxng_ok:
        sources_used.append("searxng")
    if degoog_ok:
        sources_used.append("degoog")
    return list(deduped.values()), sources_used, errors
