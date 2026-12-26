"""Offline unit coverage for official-source TNPSC ingestion helpers."""

from pathlib import Path
from types import SimpleNamespace
import uuid

import httpx
import pymupdf
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models.tnpsc import TNPSCIngestionChunk, TNPSCPaper, TNPSCQuestion, TNPSCQuestionAppearance
from app.tnpsc.discovery import canonical_official_pdf, extract_index_rows
from app.tnpsc.normalize import normalize_text, normalized_question_hash, review_reasons
from app.tnpsc.pdf_worker import chunk_paper, download_pdf, inspect_and_split
from app.tnpsc.schemas import ExtractedQuestion
from app.tnpsc.extractor import persist_extraction
from app.tnpsc.schemas import ChunkExtractionResult
from app.services.web_research_service import WebResearchService
from app.tnpsc.exam_json_import import _question_and_options


def test_official_pdf_allowlist_and_index_final_priority():
    from app.services.web_research_service import _is_official_url

    assert canonical_official_pdf("https://evil.example/paper.pdf") is None
    assert canonical_official_pdf("/Document/paper.pdf", "https://www.tnpsc.gov.in/english/answerkeys.aspx") == "https://www.tnpsc.gov.in/Document/paper.pdf"
    assert _is_official_url("https://www.tnpsc.gov.in/Document/paper.pdf")
    assert _is_official_url("https://department.tn.gov.in/notice.pdf")
    assert not _is_official_url("https://unrelated.gov.in/tnpsc/paper.pdf")
    assert not _is_official_url("https://tnpsc.gov.in.evil.example/paper.pdf")
    html = """<table><tr><td>Group IV 2024 Final Answer Key</td><td>09.06.2024</td><td><a href='/Document/final.pdf'>PDF</a></td></tr>
    <tr><td>Group IV 2024 Tentative Answer Key</td><td>09.06.2024</td><td><a href='/Document/tentative.pdf'>PDF</a></td></tr></table>"""
    rows = extract_index_rows(html, "https://www.tnpsc.gov.in/english/answerkeys.aspx")
    assert [row["key_status"] for row in rows] == ["final", "tentative"]
    assert all(row["exam"] == "Group IV" for row in rows)


@pytest.mark.asyncio
async def test_search_adapters_accept_distinct_payload_shapes(monkeypatch):
    from app.services import web_research_service
    monkeypatch.setattr(web_research_service, "get_settings", lambda: SimpleNamespace(SEARXNG_BASE_URL="http://searx", DEGOOG_BASE_URL="http://degoog", DEGOOG_API_KEY="key", WEB_RESEARCH_TIMEOUT_SECONDS=5))

    class Response:
        def __init__(self, payload): self.payload = payload
        def raise_for_status(self): pass
        def json(self): return self.payload

    class Client:
        def __init__(self, *args, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, url, **kwargs):
            if "searx" in url: return Response({"results": [{"url": "https://www.tnpsc.gov.in/paper.pdf", "title": "paper"}]})
            assert kwargs["headers"]["Authorization"] == "Bearer key"
            return Response({"web": [{"url": "https://www.tnpsc.gov.in/key.pdf", "title": "key"}]})

    monkeypatch.setattr(web_research_service.httpx, "AsyncClient", Client)
    service = WebResearchService()
    assert (await service._search_searxng("TNPSC", limit=5))[0]["url"].endswith("paper.pdf")
    assert (await service._search_degoog("TNPSC", limit=5))[0]["url"].endswith("key.pdf")


def test_tamil_sanitizer_and_review_validation():
    assert normalize_text("தமிழ்\u0bcd\u200c சொல்") == "தமிழ்\u0bcd சொல்"
    assert normalize_text("நல்ல தமிழ்") == "நல்ல தமிழ்"
    row = ExtractedQuestion.model_validate({"question": {"en": "", "ta": ""}, "options": {"A": {"en": "one"}}, "ticked_option": None})
    reasons = review_reasons(row)
    assert "empty_question" in reasons and "missing_tick_mark" in reasons
    assert all(f"missing_option_{x}" in reasons for x in "BCD")
    assert len(normalized_question_hash("Same? 12", None)) == 64


def test_ocr_import_recovers_a_labelled_option_from_question_text():
    question, options, recovered = _question_and_options(
        {
            "question": "Who is the Architect of the Constitution of India?\nA Dr. BR. Ambedkar",
            "options": [
                {"label": "B", "text": "Dr. Rajendra Prasad"},
                {"label": "C", "text": "H.C. Mukherjee"},
            ],
        }
    )

    assert question == "Who is the Architect of the Constitution of India?"
    assert options["A"]["en"] == "Dr. BR. Ambedkar"
    assert options["B"]["en"] == "Dr. Rajendra Prasad"
    assert recovered is True


def test_ocr_preview_drops_page_noise_after_a_complete_question():
    question, options, recovered = _question_and_options(
        {
            "question": (
                "If Sunday = 2, Tuesday = 8, Thursday = 2. What is the value of Monday?\n"
                "(E) Answer not known\nTamil translation and OCR page artifacts"
            ),
            "options": [],
        }
    )

    assert question == "If Sunday = 2, Tuesday = 8, Thursday = 2. What is the value of Monday?"
    assert options == {}
    assert recovered is False


def test_pdf_chunker_splits_five_pages_and_flags_scanned(tmp_path: Path):
    pdf = pymupdf.open()
    for index in range(7):
        page = pdf.new_page()
        if index % 2 == 0:
            page.insert_text((50, 50), "Digital TNPSC page with sufficient text " * 4)
    path = tmp_path / "paper.pdf"
    pdf.save(path); pdf.close()
    rows = inspect_and_split(path, chunk_pages=5)
    assert [(row["page_start"], row["page_end"]) for row in rows] == [(1, 5), (6, 7)]
    assert rows[0]["is_scanned"] and rows[1]["is_scanned"]
    assert all(Path(row["path"]).exists() for row in rows)


@pytest.mark.asyncio
async def test_downloader_enforces_size_before_saving(monkeypatch, tmp_path: Path):
    from app.tnpsc import pdf_worker
    monkeypatch.setattr(pdf_worker, "get_settings", lambda: SimpleNamespace(TNPSC_MAX_PDF_MB=0))

    class Response:
        headers = {"content-type": "application/pdf", "content-length": "20"}
        def raise_for_status(self): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def aiter_bytes(self, size):
            yield b"%PDF-123456789"

    class Client:
        def __init__(self, *args, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        def stream(self, *args, **kwargs): return Response()

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    with pytest.raises(ValueError, match="exceeds configured"):
        await download_pdf("https://www.tnpsc.gov.in/paper.pdf", staging=tmp_path)
    assert not list(tmp_path.glob("*.pdf"))


@pytest.mark.asyncio
async def test_dedup_keeps_appearances_and_upgrades_answer():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(TNPSCPaper.__table__.create)
        await conn.run_sync(TNPSCQuestion.__table__.create)
        await conn.run_sync(TNPSCIngestionChunk.__table__.create)
        await conn.run_sync(TNPSCQuestionAppearance.__table__.create)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        paper = TNPSCPaper(canonical_url="https://www.tnpsc.gov.in/final.pdf", paper_name="Final", exam="Group IV", year=2024, key_status="final")
        question = TNPSCQuestion(slug="TNPSC-G4-2022-x", normalized_hash=normalized_question_hash("Which?", None), question_en="Which?", question_ta=None, options={}, correct_option="B", key_status="tentative", needs_review=False, review_reasons=[])
        session.add_all([paper, question]); await session.flush()
        session.add(TNPSCQuestionAppearance(question_id=question.id, paper_id=paper.id, q_no=1, answer_in_paper="B")); await session.commit()
        result = ChunkExtractionResult(questions=[ExtractedQuestion(q_no=1, question={"en": "Which?"}, options={"A": {"en": "one"}, "B": {"en": "two"}, "C": {"en": "three"}, "D": {"en": "four"}}, ticked_option="C")])
        chunk = TNPSCIngestionChunk(paper_id=paper.id, page_start=1, page_end=5)
        session.add(chunk); await session.flush()
        await persist_extraction(session, paper, chunk, result)
        assert question.correct_option == "C" and question.key_status == "final"
        appearances = await session.execute(__import__("sqlalchemy").select(TNPSCQuestionAppearance).where(TNPSCQuestionAppearance.question_id == question.id))
        assert len(appearances.scalars().all()) == 1
    await engine.dispose()


@pytest.mark.asyncio
async def test_chunk_resume_preserves_done_chunks(monkeypatch, tmp_path: Path):
    from app.tnpsc import pdf_worker
    pdf = pymupdf.open(); pdf.new_page(); path = tmp_path / "same.pdf"; pdf.save(path); pdf.close()
    monkeypatch.setattr(pdf_worker, "get_settings", lambda: SimpleNamespace(TNPSC_CHUNK_PAGES=5))
    async def fake_download(*args, **kwargs): return path, "a" * 64
    monkeypatch.setattr(pdf_worker, "download_pdf", fake_download)
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(TNPSCPaper.__table__.create); await conn.run_sync(TNPSCIngestionChunk.__table__.create)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        paper = TNPSCPaper(canonical_url="https://www.tnpsc.gov.in/p.pdf", paper_name="P", exam="Group IV")
        session.add(paper); await session.flush()
        chunk = TNPSCIngestionChunk(paper_id=paper.id, page_start=1, page_end=1, status="done")
        session.add(chunk); await session.commit()
        added = await chunk_paper(session, paper)
        assert added == 0 and chunk.status == "done"
    await engine.dispose()


@pytest.mark.asyncio
async def test_admin_trigger_disabled_and_token_guarded(monkeypatch):
    from fastapi import HTTPException
    from app.api.v1.endpoints import tnpsc as routes
    monkeypatch.setattr(routes, "get_settings", lambda: SimpleNamespace(TNPSC_ADMIN_TOKEN=""))
    with pytest.raises(HTTPException) as disabled:
        await routes._admin_trigger("discover", "Bearer x")
    assert disabled.value.status_code == 404
    monkeypatch.setattr(routes, "get_settings", lambda: SimpleNamespace(TNPSC_ADMIN_TOKEN="secret-token"))
    with pytest.raises(HTTPException) as rejected:
        await routes._admin_trigger("discover", "Bearer wrong")
    assert rejected.value.status_code == 403
    assert (await routes._admin_trigger("discover", "Bearer secret-token"))["status"] == "accepted"


@pytest.mark.asyncio
async def test_question_api_filter_and_page_limit(db_session):
    from app.api.v1.endpoints.tnpsc import list_questions
    paper = TNPSCPaper(canonical_url="https://www.tnpsc.gov.in/q-api.pdf", paper_name="API paper", exam="Group IV", year=2024, key_status="final")
    db_session.add(paper); await db_session.flush()
    for index in range(3):
        question = TNPSCQuestion(slug=f"API-{index}", normalized_hash=f"{index:064d}", question_en=f"Question {index}", question_ta=f"வினா {index}", options={}, key_status="final", needs_review=False, review_reasons=[])
        db_session.add(question); await db_session.flush()
        db_session.add(TNPSCQuestionAppearance(question_id=question.id, paper_id=paper.id, q_no=index + 1))
    await db_session.commit()
    result = await list_questions(exam="Group IV", year=2024, paper_section=None, subject_unit=None, key_status="final", lang="en", q="Question", needs_review=False, page=2, limit=1, session=db_session, _ctx=None)
    assert result["total"] == 3 and result["page"] == 2 and len(result["items"]) == 1
    assert result["items"][0]["question_ta"] is None
