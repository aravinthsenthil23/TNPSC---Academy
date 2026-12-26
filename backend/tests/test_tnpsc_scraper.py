"""Comprehensive unit tests for app.tnpsc_scraper (Apify replacement)."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.main import app
from app.tnpsc_scraper.adapters import DegoogAdapter, SearXNGAdapter, SearXNGAdapterError, discover_from_search
from app.tnpsc_scraper.classifier import classify_link
from app.tnpsc_scraper.crawler import TnpscBfsCrawler
from app.tnpsc_scraper.exporter import download_pdf, serialize_csv, serialize_json, write_exports
from app.tnpsc_scraper.repository import SqlAlchemyScraperRepository, SqliteScraperRepository
from app.tnpsc_scraper.schemas import DiscoveredLink
from app.tnpsc_scraper.service import run_scraper_pipeline
from app.tnpsc_scraper.url_utils import is_official_tnpsc_url, normalize_canonical_url

ANSWERKEYS_HTML = """
<html><body>
  <table>
    <tr>
      <td>Combined Civil Services Exam - IV (Group IV)</td>
      <td>09/06/2024</td>
      <td>General Studies (Code: 003)</td>
      <td>
        <a href="Tentativesubjects.aspx?key=GRP4_2024&amp;utm_source=test#top">Tentative Answer Key</a>
        <a href="/Document/Answerkeyfinalresult/GRP4_2024_Final.pdf#page=1">Final Answer Key</a>
        <a href="https://evil.example.com/steal.pdf">External PDF</a>
      </td>
    </tr>
    <tr>
      <td>Combined Civil Services Exam - II (Group II/IIA)</td>
      <td>14-09-2024</td>
      <td>General Tamil</td>
      <td>
        <a href="Tentativesubjects.aspx?key=GRP2_2024">Tentative Subjects</a>
      </td>
    </tr>
  </table>
</body></html>
"""

SUBPAGE_HTML_GRP4 = """
<html><body>
  <table>
    <tr>
      <td>General Studies &amp; Aptitude</td>
      <td>09/06/2024</td>
      <td>General Studies (Code: 003)</td>
      <td><a href="/Document/Tentative/GRP4_2024_GS_Tentative.pdf">Download Tentative PDF</a></td>
    </tr>
  </table>
  <a href="https://www.tnpsc.gov.in/english/answerkeys.aspx">Back to Index</a>
</body></html>
"""

SUBPAGE_HTML_GRP2 = """
<html><body>
  <table>
    <tr>
      <td>General Tamil</td>
      <td>14/09/2024</td>
      <td>General Tamil (Code: 001)</td>
      <td><a href="/Document/Tentative/GRP2_2024_Tamil.pdf">Question Paper PDF</a></td>
    </tr>
  </table>
</body></html>
"""


@pytest.mark.asyncio
async def test_searxng_adapter_parses_results_and_handles_disabled_json() -> None:
    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params.get("format") == "json"
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={
                "results": [
                    {
                        "url": "https://www.tnpsc.gov.in/Document/Answerkeyfinalresult/g4.pdf?utm_source=x#p1",
                        "title": "Group IV Final Answer Key 2024",
                        "content": "Official final key",
                    },
                    {
                        "url": "https://other.example.org/fake.pdf",
                        "title": "External Fake",
                        "content": "Should be ignored",
                    },
                ]
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(ok_handler)) as client:
        adapter = SearXNGAdapter("http://searx.local:8080", client=client)
        links = await adapter.search("tnpsc group 4")
    assert len(links) == 1
    assert links[0].url == "https://www.tnpsc.gov.in/Document/Answerkeyfinalresult/g4.pdf"
    assert links[0].discovery_source == "searxng"

    def disabled_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"}, text="<html>html only</html>")

    async with httpx.AsyncClient(transport=httpx.MockTransport(disabled_handler)) as client:
        adapter = SearXNGAdapter("http://searx.local:8080", client=client)
        with pytest.raises(SearXNGAdapterError, match="formats: \\[html, json\\]"):
            await adapter.search("tnpsc")


@pytest.mark.asyncio
async def test_degoog_fallback_handles_alternate_payload_keys() -> None:
    def searx_fail(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="Forbidden")

    def degoog_web_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("authorization") == "Bearer secret-key"
        return httpx.Response(
            200,
            json={
                "web": [
                    {
                        "link": "https://www.tnpsc.gov.in/Document/Answerkeyfinalresult/g2.pdf",
                        "name": "Group II Final Key",
                        "description": "Official TNPSC PDF",
                    }
                ]
            },
        )

    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(searx_fail)) as s_client,
        httpx.AsyncClient(transport=httpx.MockTransport(degoog_web_handler)) as d_client,
    ):
        searx = SearXNGAdapter("http://searx.local:8080", client=s_client)
        degoog = DegoogAdapter("http://degoog.local:4444", api_key="secret-key", client=d_client)
        links, sources, errors = await discover_from_search(
            queries=("tnpsc group 2",),
            searxng=searx,
            degoog=degoog,
        )

    assert len(links) == 1
    assert links[0].discovery_source == "degoog"
    assert "degoog" in sources
    assert any(err["source"] == "searxng" for err in errors)


def test_canonical_url_normalizer_preserves_key_and_strips_tracking() -> None:
    base = "https://www.tnpsc.gov.in/english/answerkeys.aspx"
    normalized = normalize_canonical_url(
        "Tentativesubjects.aspx?key=GRP4_2024&utm_source=email&utm_medium=cpc#section1",
        base_url=base,
    )
    assert normalized == "https://www.tnpsc.gov.in/english/Tentativesubjects.aspx?key=GRP4_2024"
    assert normalize_canonical_url("https://HTTPS://TNPSC.GOV.IN/x.pdf") is None  # malformed
    assert normalize_canonical_url("https://WWW.TNPSC.GOV.IN/doc/test.pdf#top") == "https://www.tnpsc.gov.in/doc/test.pdf"


def test_host_allowlist_blocks_external_and_non_http_schemes() -> None:
    assert is_official_tnpsc_url("https://www.tnpsc.gov.in/english/answerkeys.aspx") is True
    assert is_official_tnpsc_url("https://sub.tnpsc.gov.in/file.pdf") is True
    assert is_official_tnpsc_url("https://not-tnpsc.gov.in/file.pdf") is False
    assert is_official_tnpsc_url("https://tnpsc.gov.in.evil.com/file.pdf") is False
    assert is_official_tnpsc_url("javascript:alert(1)") is False
    assert is_official_tnpsc_url("ftp://www.tnpsc.gov.in/file.pdf") is False


@pytest.mark.asyncio
async def test_bfs_crawler_follows_one_hop_and_respects_limits() -> None:
    pages = {
        "https://www.tnpsc.gov.in/english/answerkeys.aspx": ANSWERKEYS_HTML,
        "https://www.tnpsc.gov.in/english/Tentativesubjects.aspx?key=GRP4_2024": SUBPAGE_HTML_GRP4,
        "https://www.tnpsc.gov.in/english/Tentativesubjects.aspx?key=GRP2_2024": SUBPAGE_HTML_GRP2,
    }
    calls: list[str] = []

    async def fake_fetch(url: str) -> str:
        calls.append(url)
        return pages[url]

    crawler = TnpscBfsCrawler(concurrency=2, delay_sec=0.0, max_depth=1, max_pages=10, fetcher=fake_fetch)
    links, pages_crawled, errors = await crawler.crawl(
        seed_urls=("https://www.tnpsc.gov.in/english/answerkeys.aspx",)
    )
    assert errors == []
    assert pages_crawled == 3
    urls = {link.url for link in links}
    assert "https://www.tnpsc.gov.in/Document/Answerkeyfinalresult/GRP4_2024_Final.pdf" in urls
    assert "https://www.tnpsc.gov.in/Document/Tentative/GRP4_2024_GS_Tentative.pdf" in urls
    assert "https://www.tnpsc.gov.in/Document/Tentative/GRP2_2024_Tamil.pdf" in urls
    assert all("evil.example.com" not in u for u in urls)

    # max_pages cap stops crawl cleanly
    capped = TnpscBfsCrawler(concurrency=1, delay_sec=0.0, max_depth=1, max_pages=1, fetcher=fake_fetch)
    _, capped_pages, _ = await capped.crawl(seed_urls=("https://www.tnpsc.gov.in/english/answerkeys.aspx",))
    assert capped_pages == 1


def test_metadata_classifier_labels_doc_type_group_date_and_code() -> None:
    final_doc = classify_link(
        DiscoveredLink(
            url="https://www.tnpsc.gov.in/Document/Answerkeyfinalresult/GRP4_2024_Final.pdf",
            title="Combined Civil Services Examination - IV (Group IV) Final Answer Key",
            source_page_url="https://www.tnpsc.gov.in/english/answerkeys.aspx",
            discovery_source="crawl4ai",
            exam_date_raw="09/06/2024",
            context_text="General Studies (Code: 003)",
        )
    )
    assert final_doc.doc_type == "final_key"
    assert final_doc.exam_group == "Group IV"
    assert final_doc.exam_date == date(2024, 6, 9)
    assert final_doc.exam_year == 2024
    assert final_doc.subject_code == "003"
    assert final_doc.key_priority == 3

    tent_doc = classify_link(
        DiscoveredLink(
            url="https://www.tnpsc.gov.in/Document/Tentative/GRP2_2024.pdf",
            title="Group II/IIA Tentative Answer Key 2024",
            source_page_url="https://www.tnpsc.gov.in/english/Tentativesubjects.aspx?key=GRP2_2024",
            discovery_source="crawl4ai",
        )
    )
    assert tent_doc.doc_type == "tentative_key"
    assert tent_doc.exam_group == "Group II/IIA"
    assert tent_doc.key_priority == 2


@pytest.mark.asyncio
async def test_idempotent_runs_and_new_item_diff_sqlite(tmp_path: Path) -> None:
    repo = SqliteScraperRepository(tmp_path / "scraper.db")
    html_v1 = ANSWERKEYS_HTML
    html_v2 = ANSWERKEYS_HTML + '<a href="/Document/Answerkeyfinalresult/VAO_2025_Final.pdf">VAO Final Answer Key 2025</a>'

    current_html = {"body": html_v1}

    async def fetch(url: str) -> str:
        if "GRP4_2024" in url:
            return SUBPAGE_HTML_GRP4
        if "GRP2_2024" in url:
            return SUBPAGE_HTML_GRP2
        return current_html["body"]

    crawler = TnpscBfsCrawler(concurrency=1, delay_sec=0.0, max_depth=1, max_pages=10, fetcher=fetch)

    run1, _ = await run_scraper_pipeline(
        repo,
        skip_search=True,
        crawler=crawler,
        seed_urls=("https://www.tnpsc.gov.in/english/answerkeys.aspx",),
        export_dir=tmp_path / "exports",
    )
    assert run1.new_found == 3

    # Identical second run => new_found == 0
    run2, _ = await run_scraper_pipeline(
        repo,
        skip_search=True,
        crawler=crawler,
        seed_urls=("https://www.tnpsc.gov.in/english/answerkeys.aspx",),
        export_dir=tmp_path / "exports",
    )
    assert run2.new_found == 0

    # Third run with newly added PDF => flags new item with is_new=True
    current_html["body"] = html_v2
    run3, _ = await run_scraper_pipeline(
        repo,
        skip_search=True,
        crawler=crawler,
        seed_urls=("https://www.tnpsc.gov.in/english/answerkeys.aspx",),
        export_dir=tmp_path / "exports",
    )
    assert run3.new_found == 1
    new_docs, total_new, _ = repo.list_documents(only_new=True)
    assert total_new == 1
    assert "VAO_2025_Final.pdf" in new_docs[0].canonical_url


@pytest.mark.asyncio
async def test_pdf_downloader_rejects_oversized_and_non_pdf(tmp_path: Path) -> None:
    def html_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"}, content=b"<html>not a pdf</html>")

    async with httpx.AsyncClient(transport=httpx.MockTransport(html_handler)) as client:
        with pytest.raises(ValueError, match="magic byte"):
            await download_pdf("https://www.tnpsc.gov.in/Document/bad.pdf", tmp_path, max_pdf_mb=5, client=client)

    def huge_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/pdf", "content-length": str(10 * 1024 * 1024)},
            content=b"%PDF-1.4 tiny",
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(huge_handler)) as client:
        with pytest.raises(ValueError, match="max size limit"):
            await download_pdf("https://www.tnpsc.gov.in/Document/huge.pdf", tmp_path, max_pdf_mb=1, client=client)

    def valid_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/pdf", "etag": '"abc123"'},
            content=b"%PDF-1.4\nhello world",
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(valid_handler)) as client:
        saved, etag, _, size = await download_pdf(
            "https://www.tnpsc.gov.in/Document/good.pdf", tmp_path, max_pdf_mb=5, client=client
        )
    assert saved.exists()
    assert etag == '"abc123"'
    assert size == len(b"%PDF-1.4\nhello world")


@pytest.mark.asyncio
async def test_exports_and_fastapi_endpoints_and_admin_auth(
    db_session: AsyncSession,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = SqlAlchemyScraperRepository(db_session)
    run_id = await repo.start_run()
    doc_final = classify_link(
        DiscoveredLink(
            url="https://www.tnpsc.gov.in/Document/Answerkeyfinalresult/GRP4_2024_Final.pdf",
            title="Group IV General Studies Final Key",
            source_page_url="https://www.tnpsc.gov.in/english/answerkeys.aspx",
            discovery_source="crawl4ai",
            exam_date_raw="09/06/2024",
            subject_code="003",
        )
    )
    doc_tent = classify_link(
        DiscoveredLink(
            url="https://www.tnpsc.gov.in/Document/Tentative/GRP4_2024_Tent.pdf",
            title="Group IV General Studies Tentative Key",
            source_page_url="https://www.tnpsc.gov.in/english/Tentativesubjects.aspx?key=GRP4",
            discovery_source="crawl4ai",
            exam_date_raw="09/06/2024",
            subject_code="003",
        )
    )
    await repo.upsert_documents(run_id, [doc_final, doc_tent])
    await repo.finish_run(
        run_id,
        status="completed",
        sources_used=["crawl4ai"],
        pages_crawled=2,
        total_found=2,
        new_found=2,
        updated_found=0,
        errors=[],
    )

    latest_json, latest_csv = write_exports([doc_final, doc_tent], tmp_path / "exp")
    assert len(json.loads(latest_json.read_text(encoding="utf-8"))) == 2
    assert "canonical_url" in latest_csv.read_text(encoding="utf-8")
    assert "GRP4_2024_Final.pdf" in serialize_json([doc_final])
    assert "GRP4_2024_Final.pdf" in serialize_csv([doc_final])

    # Override DB dependency with test session and test endpoints.
    from app.db.session import get_db

    async def _override_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            res = await client.get("/api/v1/tnpsc-scraper/documents", params={"prefer_final": "true"})
            assert res.status_code == 200
            body = res.json()
            assert body["total"] == 1
            assert body["items"][0]["doc_type"] == "final_key"

            runs_res = await client.get("/api/v1/tnpsc-scraper/runs")
            assert runs_res.status_code == 200
            assert runs_res.json()["total"] == 1

            csv_res = await client.get("/api/v1/tnpsc-scraper/export", params={"format": "csv"})
            assert csv_res.status_code == 200
            assert "text/csv" in csv_res.headers["content-type"]

            # Admin trigger disabled when TNPSC_ADMIN_TOKEN unset
            monkeypatch.setattr(get_settings(), "TNPSC_ADMIN_TOKEN", "")
            r_disabled = await client.post("/api/v1/tnpsc-scraper/admin/run")
            assert r_disabled.status_code == 404

            # Admin trigger rejects missing / invalid token when set
            monkeypatch.setattr(get_settings(), "TNPSC_ADMIN_TOKEN", "top-secret-token")
            r_missing = await client.post("/api/v1/tnpsc-scraper/admin/run")
            assert r_missing.status_code == 401
            r_wrong = await client.post(
                "/api/v1/tnpsc-scraper/admin/run",
                headers={"Authorization": "Bearer wrong-token"},
            )
            assert r_wrong.status_code == 403
    finally:
        app.dependency_overrides.pop(get_db, None)
