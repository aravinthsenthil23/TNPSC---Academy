"""Search official previous-year question papers & answer keys with direct TNPSC fallback."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, get_approved_verified_user
from app.core.exceptions import ServiceUnavailableError
from app.db.session import get_db
from app.schemas.common import ApiResponse
from app.services.web_research_service import WebResearchService
from app.tnpsc_scraper.classifier import classify_link
from app.tnpsc_scraper.crawler import (
    ANSWER_KEY_SEED_URLS,
    QUESTION_PAPER_SEED_URLS,
    SEED_URLS,
    TnpscBfsCrawler,
)
from app.tnpsc_scraper.repository import SqlAlchemyScraperRepository
from app.tnpsc_scraper.url_utils import is_pdf_url

router = APIRouter(prefix="/research", tags=["Official Paper Discovery"])

ALLOWED_DOC_TYPES = {"question_paper", "final_key", "tentative_key", "all"}


def _matches_query(text: str, query: str, year: int | None) -> bool:
    haystack = text.lower()
    if year is not None and str(year) not in haystack:
        return False
    q_norm = " ".join(query.lower().split())
    if q_norm in {"all", "tnpsc", "question paper", "question papers", "previous year"}:
        return True
    # Strict group matching so "Group 4" does not match "Group I" via the generic word "group".
    if "group 4" in q_norm or "group iv" in q_norm or "grp 4" in q_norm or "ccse iv" in q_norm:
        return any(tok in haystack for tok in ("group iv", "group 4", "group-iv", "gr_iv", "gr iv", "ccse_iv", "ccse-iv", "grp4"))
    if "group 2" in q_norm or "group ii" in q_norm or "grp 2" in q_norm or "ccse ii" in q_norm:
        return any(tok in haystack for tok in ("group ii", "group 2", "group-ii", "gr_ii", "gr ii", "ccse_ii", "grp2", "group_ii"))
    if "group 1" in q_norm or "group i" in q_norm or "grp 1" in q_norm or "ccse i" in q_norm:
        return any(tok in haystack for tok in ("group i", "group 1", "group-i", "gr_i", "gr i", "ccse_i", "grp1"))
    tokens = [tok for tok in q_norm.split() if len(tok) >= 2 and tok not in {"tnpsc", "paper", "question", "previous", "year", "group"}]
    if not tokens:
        return True
    return all(tok in haystack for tok in tokens)


def _seed_urls_for(doc_type: str) -> tuple[str, ...]:
    if doc_type == "question_paper":
        return QUESTION_PAPER_SEED_URLS
    if doc_type in {"final_key", "tentative_key"}:
        return ANSWER_KEY_SEED_URLS
    return SEED_URLS


def _looks_like_answer_key_url(url: str) -> bool:
    u = url.lower()
    return "answerkeyfinalresult" in u or "/tentative/" in u or "ans_key" in u or "final_key" in u or "fin_ans" in u


async def _fallback_direct_tnpsc(
    session: AsyncSession,
    clean_query: str,
    year: int | None,
    doc_type: str,
    *,
    limit: int = 20,
) -> tuple[list[dict], list[str]]:
    """Fallback when SearXNG/Degoog are offline: query DB cache, else crawl tnpsc.gov.in directly."""
    results: list[dict] = []
    providers: list[str] = []

    # 1. Check already-scraped documents in DB (instant when populated).
    try:
        repo = SqlAlchemyScraperRepository(session)
        docs, _total, _ = await repo.list_documents(
            doc_type=None if doc_type == "all" else doc_type,
            exam_year=year,
            q=clean_query,
            page=1,
            limit=limit,
        )
        if docs:
            providers.append("TNPSC Scraper DB")
            for doc in docs:
                results.append(
                    {
                        "title": doc.title,
                        "url": doc.canonical_url,
                        "snippet": (
                            f"{doc.exam_group} · {doc.doc_type.replace('_', ' ').title()}"
                            + (f" · {doc.exam_year}" if doc.exam_year else "")
                            + (f" · Code {doc.subject_code}" if doc.subject_code else "")
                        ),
                        "engines": ["TNPSC Scraper DB"],
                        "pdf_candidate": is_pdf_url(doc.canonical_url),
                        "scraped_excerpt": None,
                        "source_verified_by_domain": True,
                    }
                )
            return results, providers
    except Exception:
        pass

    # 2. Direct bounded crawl of the right official tnpsc.gov.in index pages (depth=0 for speed & precision).
    try:
        crawler = TnpscBfsCrawler(
            concurrency=3,
            delay_sec=0.1,
            max_depth=0,
            max_pages=4,
            timeout_sec=15.0,
            max_retries=1,
        )
        links, _pages, _errors = await crawler.crawl(seed_urls=_seed_urls_for(doc_type))
    except Exception:
        return [], providers

    if links:
        providers.append("tnpsc.gov.in direct")
        matched: list[dict] = []
        for link in links:
            doc = classify_link(link)
            if doc_type != "all" and doc.doc_type != doc_type:
                continue
            if doc_type == "question_paper" and _looks_like_answer_key_url(doc.canonical_url):
                continue
            is_group_query = any(tok in clean_query.lower() for tok in ("group", "grp", "ccse", "vao"))
            searchable = (
                f"{doc.title} {doc.exam_group} {doc.doc_type} {doc.exam_year or ''} {doc.canonical_url} {link.context_text}"
                if is_group_query
                else f"{doc.title} {doc.exam_group} {doc.doc_type} {doc.exam_year or ''} {doc.canonical_url}"
            )
            if not _matches_query(searchable, clean_query, year):
                continue
            matched.append(
                {
                    "title": doc.title,
                    "url": doc.canonical_url,
                    "snippet": (
                        f"{doc.exam_group} · {doc.doc_type.replace('_', ' ').title()}"
                        + (f" · {doc.exam_year}" if doc.exam_year else "")
                        + (f" · Code {doc.subject_code}" if doc.subject_code else "")
                    ),
                    "engines": ["tnpsc.gov.in direct"],
                    "pdf_candidate": is_pdf_url(doc.canonical_url),
                    "scraped_excerpt": None,
                    "source_verified_by_domain": True,
                }
            )
            if len(matched) >= limit:
                break
        results.extend(matched)
    return results, providers


@router.get("/previous-papers", response_model=ApiResponse[dict])
async def discover_official_previous_papers(
    query: str = Query(min_length=2, max_length=220),
    year: int | None = Query(default=None, ge=1990, le=2100),
    doc_type: str = Query(default="question_paper"),
    _ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    """Search official TNPSC question papers (default) or answer keys restricted to gov domains."""
    normalized_type = doc_type.strip().lower()
    if normalized_type not in ALLOWED_DOC_TYPES:
        normalized_type = "question_paper"

    clean_query = " ".join(query.split())
    type_phrase = (
        "question paper"
        if normalized_type == "question_paper"
        else "final answer key"
        if normalized_type == "final_key"
        else "tentative answer key"
        if normalized_type == "tentative_key"
        else "question paper OR answer key"
    )
    search_query = f"TNPSC {type_phrase} {clean_query}"
    if year:
        search_query += f" {year}"
    search_query += " site:tnpsc.gov.in OR site:tn.gov.in"

    research = WebResearchService()
    discovery = await research.discover(search_query, limit=20)
    results = discovery.get("results", [])
    providers = list(discovery.get("providers", []))
    unavailable_providers = list(discovery.get("unavailable_providers", []))
    crawled: list[dict] = []
    scrape_status = "not_needed"

    if results:
        if normalized_type == "question_paper":
            results = [item for item in results if not _looks_like_answer_key_url(str(item.get("url") or ""))]
        try:
            crawled = await research.crawl_official(
                [item["url"] for item in results if item.get("url")],
                max_pages=3,
            )
            scrape_status = "complete" if crawled else "no_page_content"
        except ServiceUnavailableError:
            scrape_status = "crawler_unavailable"

        excerpts = {row["url"]: row["content"][:1800] for row in crawled}
        enriched = [
            {
                **item,
                "scraped_excerpt": excerpts.get(item["url"]),
                "source_verified_by_domain": True,
            }
            for item in results
        ]
    elif not providers:
        enriched, fallback_providers = await _fallback_direct_tnpsc(
            session, clean_query, year, normalized_type, limit=20
        )
        providers.extend(fallback_providers)
        scrape_status = "complete" if enriched else "not_needed"
    else:
        enriched = []

    return ApiResponse(
        data={
            **discovery,
            "doc_type": normalized_type,
            "providers": providers,
            "unavailable_providers": unavailable_providers,
            "query": search_query,
            "scrape_status": scrape_status,
            "scraped_count": len(crawled),
            "results": enriched,
        }
    )
