"""End-to-end document pipeline using SQLite and mocked provider boundaries."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import pymupdf
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.session import get_db
from app.main import create_application
from app.paper_tests import extraction, jobs
from app.paper_tests.models import Base

TAMIL = "தமிழ்நாட்டின் தலைநகரம் எது?"
OPTIONS = "\n(A) Chennai\n(B) Madurai\n(C) Salem\n(D) Erode"


@pytest.fixture
async def workspace(monkeypatch):
    with TemporaryDirectory(prefix="tnpsc-paper-test-") as directory:
        database = "sqlite+aiosqlite:///" + (Path(directory) / "workspace.db").as_posix()
        engine = create_async_engine(database)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        monkeypatch.setattr("app.paper_tests.api.get_settings", lambda: type("Settings", (), {
            "MOCK_TEST_STORAGE_DIR": directory,
        })())
        app = create_application()

        async def session():
            async with sessions() as db:
                yield db

        app.dependency_overrides[get_db] = session
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                yield client, sessions
        finally:
            await engine.dispose()


def paper_bytes():
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((48, 60), "1. What is the capital of Tamil Nadu?" + OPTIONS)
        pdf.new_page()
        pdf.new_page().insert_text((48, 60), "3. Which city is the largest among these options?" + OPTIONS)
        return pdf.tobytes()


@pytest.mark.asyncio
async def test_full_paper_workspace(workspace, monkeypatch):
    client, sessions = workspace

    async def vision(content, mime, start, end):
        assert mime == "application/pdf"
        assert (start, end) == (1, 3)
        with pymupdf.open(stream=content, filetype="pdf") as pdf:
            assert pdf.page_count == 3
            assert not pdf[1].get_text().strip()
        return extraction.parse_pages([(2, f"2. {TAMIL}{OPTIONS}")], 91)

    # Simulate a scanned/legacy page while preserving both born-digital questions.
    monkeypatch.setattr(extraction, "vision", vision)
    monkeypatch.setattr(extraction, "get_settings", lambda: type("Settings", (), {"is_gemini_configured": True})())
    # Return a complete Vision transcription for this unreliable chunk.
    async def bilingual_vision(*args):
        scanned = await vision(*args)
        return [*extraction.parse_pages([(1, "1. What is the capital of Tamil Nadu?" + OPTIONS)]),
                *scanned, *extraction.parse_pages([(3, "3. Which city is the largest among these options?" + OPTIONS)])]

    monkeypatch.setattr(extraction, "vision", bilingual_vision)
    uploaded = await client.post("/api/v1/documents/upload", files={"file": ("paper.pdf", paper_bytes(), "application/pdf")})
    assert uploaded.status_code == 202, uploaded.text
    path = f"/api/v1/documents/{uploaded.json()['document_id']}"
    assert (await client.get(path)).json()["extraction_status"] == "PENDING"
    assert await jobs.run_one(sessions)
    paper = (await client.get(path)).json()
    assert paper["processed_pages"] == paper["total_pages"] == 3
    assert paper["missing_numbers"] == []
    assert [question["question_number"] for question in paper["questions"]] == [1, 2, 3]
    assert paper["questions"][1]["question_text"] == TAMIL
    assert all(len(question["options"]) == 4 for question in paper["questions"])
    original = await client.get(f"{path}/pages/2")
    assert original.status_code == 200
    assert original.headers["content-type"] == "image/png"
    assert original.content.startswith(b"\x89PNG")

    question_id = paper["questions"][0]["id"]
    edited = await client.patch(f"{path}/questions/{question_id}", json={
        "question_text": "1st question: What is the capital of Tamil Nadu?",
        "options": paper["questions"][0]["options"],
    })
    assert edited.status_code == 200
    created = await client.post("/api/v1/mock-tests", json={"document_id": paper["document_id"], "duration_minutes": 5})
    assert created.status_code == 201
    test_path = f"/api/v1/mock-tests/{created.json()['mock_test_id']}"
    test = (await client.get(test_path)).json()
    assert test["total_questions"] == len(test["questions"]) == 3
    assert all("correct_option" not in question for question in test["questions"])
    assert (await client.get(f"{test_path}/results")).status_code == 409

    assert (await client.patch(f"{test_path}/timer?paused=true")).json()["paused"]
    response_path = f"{test_path}/responses"
    assert (await client.put(f"{response_path}/{question_id}", json={
        "selected_option": "A", "marked_for_review": True,
    })).status_code == 409
    assert not (await client.patch(f"{test_path}/timer?paused=false")).json()["paused"]

    for index, label in [(0, "B"), (0, "A"), (1, "D")]:
        response = await client.put(f"{response_path}/{test['questions'][index]['id']}", json={
            "selected_option": label, "marked_for_review": index == 0,
        })
        assert response.status_code == 200
    saved = (await client.get(test_path)).json()["questions"]
    assert [row["selected_option"] for row in saved] == ["A", "D", None]
    assert saved[0]["marked_for_review"]

    calls = []
    active = 0
    peak = 0
    retry = False

    async def lookup(question, options, *, source_context=""):
        nonlocal active, peak
        calls.append(question)
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0.01)
            if question.startswith("Which") and not retry:
                raise RuntimeError("Simulated provider outage")
            return {
                "correct_option": "A", "verification_status": "VERIFIED_BY_GOOGLE", "confidence": 95,
                "explanation": "Chennai is the capital.", "search_query": question,
                "sources": [{"title": "Tamil Nadu Government", "url": "https://www.tn.gov.in/", "snippet": "Chennai"}],
            }
        finally:
            active -= 1

    monkeypatch.setattr(jobs, "research", lookup)
    assert (await client.post(f"{test_path}/submit")).status_code == 202
    assert (await client.get(f"{test_path}/results")).json()["evaluated_count"] == 0
    assert (await client.put(f"{response_path}/{question_id}", json={
        "selected_option": None, "marked_for_review": False,
    })).status_code == 409
    assert await jobs.run_one(sessions)
    result = (await client.get(f"{test_path}/results")).json()
    assert result["status"] == "EVALUATED"
    assert 1 < peak <= 4
    assert (result["score_correct"], result["score_incorrect"], result["score_unanswered"], result["score_unverified"]) == (1, 1, 1, 1)
    assert result["accuracy_percentage"] == 50
    assert result["questions"][0]["sources"][0]["url"] == "https://www.tn.gov.in/"
    assert result["questions"][2]["verification_status"] == "UNVERIFIED"
    retry = True
    assert (await client.post(f"{test_path}/retry-evaluation")).status_code == 202
    assert await jobs.run_one(sessions)
    result = (await client.get(f"{test_path}/results")).json()
    assert result["score_unverified"] == 0
    assert len(calls) == 4
    assert result["questions"][2]["is_correct"] is None
    assert (await client.get("/api/v1/auth/me")).status_code == 404


@pytest.mark.asyncio
async def test_120_page_paper_preserves_all_questions(workspace):
    client, sessions = workspace
    with pymupdf.open() as pdf:
        for number in range(1, 121):
            pdf.new_page().insert_text((48, 60), f"{number}. Choose a city in Tamil Nadu." + OPTIONS)
        data = pdf.tobytes()
    response = await client.post("/api/v1/documents/upload", files={"file": ("long.pdf", data, "application/pdf")})
    assert response.status_code == 202
    assert await jobs.run_one(sessions)
    paper = (await client.get(f"/api/v1/documents/{response.json()['document_id']}")).json()
    assert paper["missing_numbers"] == []
    assert [question["question_number"] for question in paper["questions"]] == list(range(1, 121))
    assert paper["processed_pages"] == 120


@pytest.mark.asyncio
async def test_empty_pdf_explains_problem_without_creating_document(workspace):
    client, _ = workspace
    response = await client.post("/api/v1/documents/upload", files={
        "file": ("2022_EO_Grade_IV_Tamil_Unmarked.pdf", b"", "application/pdf"),
    })
    assert response.status_code == 422
    assert "empty (0 bytes)" in response.json()["error"]["message"]
    assert (await client.get("/api/v1/mock-tests")).json()["documents"] == []


@pytest.mark.asyncio
async def test_upload_rejects_invalid_magic(workspace):
    client, _ = workspace
    response = await client.post("/api/v1/documents/upload", files={"file": ("fake.pdf", b"html", "application/pdf")})
    assert response.status_code == 415


def test_multiline_and_inline_options_keep_unicode():
    question, = extraction.parse_pages([(1, f"1. {TAMIL}\nI. Assertion\nII. Reason\n(A) Line one\nsecond line (B) Beta (C) Gamma (D) Delta (E) None")])
    assert question.question_text == f"{TAMIL}\nI. Assertion\nII. Reason"
    assert question.options[0].text == "Line one\nsecond line"
    assert [option.label for option in question.options] == list("ABCDE")


def test_legacy_bilingual_fallback_keeps_readable_questions_for_review():
    text = (
        "1.\nSimplify the expression.\n(A) \uf0b12 (B) 2\n(C) -2 (D) 3\n"
        "(E) Answer not known\n\uf0dd\uf0c2\uf07a\n(A) \uf0b12 (B) 2\n(C) -2 (D) 3\n"
        "2. Pick a value.\n(A) 11 (B) 12\n(B) 13 (D) 14\n(E) Answer not known"
    )
    first, second = extraction.readable_legacy_questions([(1, text, True)])
    assert first.question_text == "Simplify the expression."
    assert [option.text for option in first.options] == ["±2", "2", "-2", "3", "Answer not known"]
    assert first.extraction_confidence == 50
    assert [option.label for option in second.options] == list("ABCDE")
    assert second.options[2].text == "13 [printed as B in the original]"
