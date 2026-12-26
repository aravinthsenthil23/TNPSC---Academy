"""SearXNG/Degoog discovery and Crawl4AI extraction with strict public-source boundaries."""

import asyncio
from collections.abc import Iterable
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError
from app.services.url_security import validate_safe_external_url

# Research is specifically for TNPSC source material. Generic ``gov.in`` and
# ``nic.in`` suffixes are too broad: they would let unrelated government sites
# appear as TNPSC-verified evidence.
OFFICIAL_DOMAIN_SUFFIXES = ("tnpsc.gov.in", "tn.gov.in")


def _is_official_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").lower().rstrip(".")
    return any(host == suffix or host.endswith(f".{suffix}") for suffix in OFFICIAL_DOMAIN_SUFFIXES)


def _result_url_key(url: str) -> str:
    parsed = urlparse(url)
    return f"{(parsed.hostname or '').lower()}:{parsed.path.rstrip('/')}".lower()


def _text(value: object, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit]


class WebResearchService:
    """Query local search engines and crawl only official public TNPSC/Government domains."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.timeout = httpx.Timeout(self.settings.WEB_RESEARCH_TIMEOUT_SECONDS, connect=4.0)

    async def discover(self, query: str, *, limit: int = 12, official_only: bool = True) -> dict:
        clean_query = " ".join(query.split())[:300]
        if len(clean_query) < 3:
            return {"results": [], "providers": [], "official_only": official_only}

        results, provider_status = await asyncio.gather(
            self._search_searxng(clean_query, limit=limit),
            self._search_degoog(clean_query, limit=limit),
            return_exceptions=True,
        )
        normalized: list[dict] = []
        errors: list[str] = []
        available: list[str] = []
        for provider, result in zip(("SearXNG", "Degoog"), (results, provider_status)):
            if isinstance(result, BaseException):
                errors.append(provider)
                continue
            available.append(provider)
            normalized.extend(result)

        deduped: dict[str, dict] = {}
        for item in normalized:
            url = item["url"]
            if not url or (official_only and not _is_official_url(url)):
                continue
            key = _result_url_key(url)
            if key not in deduped:
                deduped[key] = item
            else:
                sources = set(deduped[key].get("engines", []))
                sources.update(item.get("engines", []))
                deduped[key]["engines"] = sorted(sources)

        sorted_results = sorted(
            deduped.values(), key=lambda item: (not _is_official_url(item["url"]), not (urlparse(item["url"]).hostname or "").endswith(".gov.in"), not item["pdf_candidate"], item["title"].lower())
        )[: max(1, min(limit, 30))]
        return {
            "results": sorted_results,
            "providers": available,
            "unavailable_providers": errors,
            "official_only": official_only,
        }

    async def _search_searxng(self, query: str, *, limit: int) -> list[dict]:
        base_url = self.settings.SEARXNG_BASE_URL.strip().rstrip("/")
        if not base_url:
            return []
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
            response = await client.get(
                f"{base_url}/search",
                params={"q": query, "format": "json", "engines": "google,duckduckgo,bing", "safesearch": 1},
            )
            try:
                response.raise_for_status()
                payload = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                raise ServiceUnavailableError("SearXNG JSON search failed; enable 'json' in settings.yml formats: [html, json].") from exc
        rows = payload.get("results", []) if isinstance(payload, dict) else []
        return [self._normalize_result(row, source="SearXNG") for row in rows[:limit] if isinstance(row, dict)]

    async def _search_degoog(self, query: str, *, limit: int) -> list[dict]:
        base_url = self.settings.DEGOOG_BASE_URL.strip().rstrip("/")
        if not base_url:
            return []
        headers = {}
        api_key = getattr(self.settings, "DEGOOG_API_KEY", "").strip()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=False) as client:
            response = await client.get(f"{base_url}/api/search", params={"q": query, "type": "web"}, headers=headers)
            response.raise_for_status()
            payload = response.json()
        rows = (payload.get("results") or payload.get("web") or []) if isinstance(payload, dict) else []
        return [self._normalize_result(row, source="Degoog") for row in rows[:limit] if isinstance(row, dict)]

    @staticmethod
    def _normalize_result(row: dict, *, source: str) -> dict:
        url = _text(row.get("url"), 2048)
        return {
            "title": _text(row.get("title"), 300) or url,
            "url": url,
            "snippet": _text(row.get("content") or row.get("snippet"), 1200),
            "engines": [source],
            "pdf_candidate": urlparse(url).path.lower().endswith(".pdf"),
        }

    async def crawl_official(self, urls: Iterable[str], *, max_pages: int = 3) -> list[dict]:
        base_url = self.settings.CRAWL4AI_BASE_URL.strip().rstrip("/")
        if not base_url:
            return []
        safe_urls: list[str] = []
        for raw_url in list(urls)[:max_pages]:
            if not _is_official_url(raw_url):
                continue
            try:
                safe = await asyncio.to_thread(
                    validate_safe_external_url,
                    raw_url,
                    allowed_domains=set(OFFICIAL_DOMAIN_SUFFIXES),
                )
            except Exception:
                continue
            safe_urls.append(safe)
        if not safe_urls:
            return []

        headers = {}
        if self.settings.CRAWL4AI_API_TOKEN.strip():
            headers["Authorization"] = f"Bearer {self.settings.CRAWL4AI_API_TOKEN.strip()}"
        body = {
            "urls": safe_urls,
            "crawler_config": {
                "type": "CrawlerRunConfig",
                "params": {"word_count_threshold": 80, "cache_mode": "bypass"},
            },
        }
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=4.0)) as client:
                response = await client.post(f"{base_url}/crawl", json=body, headers=headers)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ServiceUnavailableError("The official-source crawler is unavailable.") from exc

        rows = payload.get("results", []) if isinstance(payload, dict) else []
        output: list[dict] = []
        for row in rows:
            if not isinstance(row, dict) or not row.get("success"):
                continue
            url = _text(row.get("url"), 2048)
            if not url or (official_only and not _is_official_url(url)):
                continue
            markdown = row.get("markdown")
            content = markdown.get("raw_markdown") if isinstance(markdown, dict) else markdown
            output.append({"url": url, "content": _text(content, 7000)})
        return output
