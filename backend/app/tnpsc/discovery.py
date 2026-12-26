"""Adapters for the existing local SearXNG, Degoog, and Crawl4AI services."""

import asyncio
import re
from urllib.parse import urljoin, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup

from app.core.config import get_settings
from app.services.web_research_service import WebResearchService

OFFICIAL_HOSTS = {"tnpsc.gov.in"}
INDEXES = (
    "https://www.tnpsc.gov.in/english/answerkeys.aspx",
    "https://www.tnpsc.gov.in/English/previous-questions.html",
)
QUERIES = (
    'site:tnpsc.gov.in/Document/Answerkeyfinalresult filetype:pdf TNPSC Group I answer key',
    'site:tnpsc.gov.in/Document/Answerkeyfinalresult filetype:pdf TNPSC Group II IIA final tentative answer key',
    'site:tnpsc.gov.in/Document/Answerkeyfinalresult filetype:pdf TNPSC Group IV VAO answer key',
    'site:tnpsc.gov.in/Document/Answerkeyfinalresult filetype:pdf TNPSC Combined Technical answer key',
)


def canonical_official_pdf(raw_url: str, base_url: str | None = None) -> str | None:
    url = urljoin(base_url or "https://www.tnpsc.gov.in/", raw_url.strip())
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme not in {"https", "http"} or not (host == "tnpsc.gov.in" or host.endswith(".tnpsc.gov.in")):
        return None
    if not parsed.path.lower().endswith(".pdf"):
        return None
    return urlunparse(("https", parsed.netloc.lower(), parsed.path, "", parsed.query, ""))


def infer_metadata(title: str, url: str, key_status: str = "tentative") -> dict:
    text = f"{title} {url}".lower()
    exam = next((label for pattern, label in ((r"group\s*iia?\b", "Group II"), (r"group\s*iv\b|vao", "Group IV"), (r"group\s*i\b", "Group I"), (r"combined\s+technical", "Combined Technical")) if re.search(pattern, text)), "Other")
    year_match = re.search(r"\b(20\d{2})\b", text)
    status = "final" if "final" in text else "tentative" if "tentative" in text else key_status
    code = re.search(r"\b\d{2,5}\b", title)
    return {"exam": exam, "year": int(year_match.group(1)) if year_match else None, "paper_name": title[:300] or url.rsplit("/", 1)[-1], "subject_code": code.group(0) if code else None, "key_status": status}


def extract_index_rows(html: str, base_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    output = []
    for tr in soup.select("tr"):
        cells = [" ".join(td.stripped_strings) for td in tr.select("td")]
        for anchor in tr.select("a[href]"):
            url = canonical_official_pdf(anchor.get("href", ""), base_url)
            if not url:
                continue
            title = " ".join([*cells, anchor.get_text(" ", strip=True)])
            low = title.lower()
            status = "final" if "final" in low else "tentative" if "tentative" in low else "tentative"
            meta = infer_metadata(title, url, status)
            exam_date = next((value for value in cells if re.search(r"\b\d{1,2}[./-]\d{1,2}[./-]\d{4}\b", value)), None)
            output.append({"canonical_url": url, **meta, "exam_date": exam_date})
    return output


class SearXNGAdapter:
    """TNPSC-specific adapter over the shared SearXNG HTTP wrapper."""
    def __init__(self, service: WebResearchService) -> None:
        self.service = service

    async def search(self, query: str, *, limit: int) -> list[dict]:
        return await self.service._search_searxng(query, limit=limit)


class DegoogAdapter:
    """Separate defensive adapter over the existing Degoog search client."""
    def __init__(self, service: WebResearchService) -> None:
        self.service = service

    async def search(self, query: str, *, limit: int) -> list[dict]:
        return await self.service._search_degoog(query, limit=limit)


class TNPSCDiscovery:
    """Use shared wrappers, restrict discovered/downloadable documents to TNPSC hosts."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.research = WebResearchService()
        self.searxng = SearXNGAdapter(self.research)
        self.degoog = DegoogAdapter(self.research)
        self.sem = asyncio.Semaphore(max(1, min(3, self.settings.TNPSC_CRAWL_CONCURRENCY)))

    async def search(self, *, skip_search: bool = False) -> list[dict]:
        if skip_search:
            return []
        results: dict[str, dict] = {}
        for query in QUERIES:
            providers = await asyncio.gather(self.searxng.search(query, limit=30), self.degoog.search(query, limit=30), return_exceptions=True)
            if all(isinstance(result, BaseException) for result in providers):
                raise RuntimeError("Both SearXNG and Degoog searches failed. Check SearXNG settings.yml formats: [html, json] and initialize a Degoog engine.")
            for result in providers:
                if isinstance(result, BaseException): continue
                for row in result:
                    url = canonical_official_pdf(row.get("url", ""))
                    if url:
                        meta = infer_metadata(row.get("title", ""), url)
                        previous = results.get(url)
                        if previous is None or (meta["key_status"] == "final" and previous["key_status"] != "final"):
                            results[url] = {"canonical_url": url, **meta}
            await asyncio.sleep(max(0.0, self.settings.TNPSC_CRAWL_DELAY_SECONDS))
        if not results:
            raise RuntimeError("Search returned no official TNPSC PDFs. Confirm SearXNG settings.yml has formats: [html, json].")
        return sorted(results.values(), key=lambda row: (row["key_status"] != "final", row["exam"], -(row["year"] or 0), row["paper_name"]))

    async def crawl_indexes(self, *, skip_crawl4ai: bool = False) -> list[dict]:
        if skip_crawl4ai:
            return []
        found: dict[str, dict] = {}
        timeout = httpx.Timeout(45, connect=8)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            for index_url in INDEXES:
                # Reuse the configured self-hosted Crawl4AI service and its REST wrapper.
                css_schema = {"name": "TNPSC paper index", "baseSelector": "tr", "fields": [
                    {"name": "exam_name", "selector": "td", "type": "text"},
                    {"name": "exam_date", "selector": "td", "type": "text"},
                    {"name": "pdf_url", "selector": "a[href$='.pdf']", "type": "attribute", "attribute": "href"},
                ]}
                body = {"urls": [index_url], "crawler_config": {"type": "CrawlerRunConfig", "params": {
                    "word_count_threshold": 0,
                    "cache_mode": "bypass",
                    "extraction_strategy": {"type": "JsonCssExtractionStrategy", "params": {"schema": css_schema}},
                }}}
                headers = {"Authorization": f"Bearer {self.settings.CRAWL4AI_API_TOKEN}"} if self.settings.CRAWL4AI_API_TOKEN.strip() else {}
                async with self.sem:
                    try:
                        response = await client.post(f"{self.settings.CRAWL4AI_BASE_URL.rstrip('/')}/crawl", json=body, headers=headers)
                        response.raise_for_status()
                        payload = response.json()
                    except (httpx.HTTPError, ValueError):
                        continue
                rows = payload.get("results", []) if isinstance(payload, dict) else []
                for page in rows:
                    extracted = page.get("extracted_content")
                    if isinstance(extracted, str):
                        try: extracted = __import__("json").loads(extracted)
                        except ValueError: extracted = None
                    if isinstance(extracted, list):
                        for entry in extracted:
                            if not isinstance(entry, dict): continue
                            url = canonical_official_pdf(str(entry.get("pdf_url") or entry.get("url") or ""), index_url)
                            if not url: continue
                            title = str(entry.get("exam_name") or entry.get("title") or "")
                            status = "final" if "final" in title.lower() else "tentative"
                            candidate = {"canonical_url": url, **infer_metadata(title, url, status)}
                            previous = found.get(url)
                            if previous is None or (candidate["key_status"] == "final" and previous["key_status"] != "final"):
                                found[url] = candidate
                    for row in extract_index_rows(page.get("html", "") or "", index_url):
                        candidate = {key: value for key, value in row.items() if key != "exam_date"}
                        previous = found.get(row["canonical_url"])
                        if previous is None or (candidate["key_status"] == "final" and previous["key_status"] != "final"):
                            found[row["canonical_url"]] = candidate
                await asyncio.sleep(max(0.0, self.settings.TNPSC_CRAWL_DELAY_SECONDS))
        return list(found.values())
