"""End-to-end document pipeline using SQLite and mocked provider boundaries."""

import asyncio
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import pymupdf
import pytest
from PIL import Image, ImageDraw
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.session import get_db
from app.main import create_application
from app.paper_tests import extraction, jobs
from app.paper_tests.api import question_view
from app.paper_tests.models import Base, Document, MockTest, Question, TestResponse as StoredResponse
from app.paper_tests.question_filter import is_answer_only_page
from app.paper_tests.schemas import Extracted
from app.paper_tests.text_quality import clean_extracted_text, missing_option_labels
from app.services.document_extraction_service import _parse_paddle_output

TAMIL = "தமிழ்நாட்டின் தலைநகரம் எது?"
OPTIONS = "\n(A) Chennai\n(B) Madurai\n(C) Salem\n(D) Erode"
OMR_TEXT = "Student's Name\nRoll No.\nExam Code\nMobile Number\nQ No. ANSWERS\n" + "\n".join(
    f"{number} Ⓐ Ⓑ Ⓒ Ⓓ Ⓔ" for number in range(1, 13)
)


def test_detects_answer_sheets_and_keys_but_keeps_a_real_question_about_omr():
    assert is_answer_only_page(OMR_TEXT)
    assert is_answer_only_page("ANSWER KEY\n1. A\n2. D\n3. C")
    assert not is_answer_only_page("1. What does OMR stand for?" + OPTIONS)


def test_noisy_omr_headers_and_printed_footer_do_not_enter_final_choice():
    noisy_omr = (
        "Student's Name |\nRoll No. / Reg. No. Exam Code Test No. Mobile Number\n"
        "0 ODOMODOOOOOOO ; OOD\n[0 No. ANSWERS QNo. ANSWERS ] 01. ANSWERS QNo. ANSWERS"
    )
    assert is_answer_only_page(noisy_omr)
    stem = "100. Select the missing word.\n(A) First (B) Second (C) Third (D) Fourth (E) Answer not known"
    footer = "\n31 TAMIL ELIGIBILITY TEST &\nGENERAL STUDIES\n[Turn over"
    question, = extraction.parse_pages([(31, stem + footer)])
    assert question.options[-1].text == "Answer not known"
    question.options[-1].text += footer + "\n" + noisy_omr
    cleaned = extraction.check_candidate(question)
    assert cleaned.options[-1].text == "Answer not known"
    assert cleaned.extraction_confidence < 70


def test_isolated_question_recovers_zero_read_as_option_c(monkeypatch):
    from PIL import Image
    monkeypatch.setattr(extraction, "_run_ocr", lambda _image, **_: (
        "விடுபட்ட சொல்லை எழுதுக.\n(A) வெகுளி (B) ஆக்கம்\n(0) அறம் (D) மறம்\n(E) விடை தெரியவில்லை",
        55, True, "TEST",
    ))
    question, = extraction.parse_question_crop(Image.new("RGB", (100, 100)), 31, 100)
    assert question.page_number == 31 and question.question_number == 100
    assert [option.label for option in question.options] == list("ABCDE")
    assert question.options[2].text == "அறம்"


def test_vision_copy_blanks_the_sheet_without_renumbering_pages():
    with pymupdf.open() as source:
        source.new_page().insert_text((40, 60), "Student's Name")
        source.new_page().insert_text((40, 60), "5. What is the capital of Tamil Nadu?")
        filtered = extraction.blank_ignored_pdf_pages(source.tobytes(), 7, {7})
    with pymupdf.open(stream=filtered, filetype="pdf") as result:
        assert result.page_count == 2
        assert not result[0].get_text().strip()
        assert "5. What is the capital" in result[1].get_text()


@pytest.mark.asyncio
async def test_mixed_batch_ignores_answer_sheet_and_rejects_placeholder_rows(monkeypatch):
    legitimate = "5. What is the capital of Tamil Nadu?" + OPTIONS
    monkeypatch.setattr(extraction, "read_batch", lambda *_: (b"", [(1, OMR_TEXT, False), (2, legitimate, False)], True))
    monkeypatch.setattr(extraction, "get_settings", lambda: type("Settings", (), {"is_gemini_configured": True})())

    async def vision(_content, _mime, start, end, *, ignored_pages):
        assert (start, end, ignored_pages) == (1, 2, {1})
        return [
            Extracted(question_number=1, page_number=1, question_text="Invented question from the sheet",
                      options=[{"label": "A", "text": "First"}, {"label": "B", "text": "Second"}]),
            Extracted(question_number=40, page_number=2, question_text="Q No. Answers",
                      options=[{"label": "A", "text": "A"}, {"label": "B", "text": "B"}]),
        ]

    monkeypatch.setattr(extraction, "vision", vision)
    questions, mode = await extraction.extract_batch(Path("mixed.pdf"), "application/pdf", 1, 2)
    assert [(question.question_number, question.page_number) for question in questions] == [(5, 2)]
    assert [choice.text for choice in questions[0].options] == ["Chennai", "Madurai", "Salem", "Erode"]
    assert "Skipped answer sheets or keys on pages 1" in mode


@pytest.mark.asyncio
async def test_scanned_answer_sheet_is_skipped_before_vision(monkeypatch):
    monkeypatch.setattr(extraction, "read_batch", lambda *_: (b"", [(1, "", True)], True))
    monkeypatch.setattr(extraction, "ocr_pages", lambda *_: [(1, OMR_TEXT)])

    async def vision(*_, **_kwargs):
        pytest.fail("An identified answer sheet should not go to Vision")

    monkeypatch.setattr(extraction, "vision", vision)
    questions, mode = await extraction.extract_batch(Path("scan.pdf"), "application/pdf", 1, 1)
    assert questions == []
    assert "Skipped answer sheets or keys on pages 1" in mode


@pytest.mark.parametrize(("number", "source", "expected"), [
    (1, "1. 1. Find the answer.\n" + TAMIL, "Find the answer.\n" + TAMIL),
    (4, " 04)\n4. 4.25 × 2", "4.25 × 2"),
    (4, "4.25 × 2", "4.25 × 2"),
    (4, "2. Read the following statement.", "2. Read the following statement."),
    (1, "Find the answer.\n1. First statement", "Find the answer.\n1. First statement"),
    (1, "(1) + (2)", "(1) + (2)"),
])
def test_question_number_prefixes_in_new_and_existing_papers(number, source, expected):
    extracted = Extracted(question_number=number, question_text=source, options=[])
    assert extracted.question_text == expected
    stored = Question(question_number=number, question_text=source, options_json=[], needs_review=False)
    assert question_view(stored)["question_text"] == expected


def test_saved_corrupt_glyphs_are_flagged_and_hidden_from_question_views():
    stored = Question(
        question_number=7,
        question_text="By selling a bicycle for ` 4,275, a shopkeeper loses 5%.\n\uf0dd\uf0c2\uf07a 4,275 □□□",
        options_json=[{"label": "A", "text": "` 4,625"}, {"label": "B", "text": "Answer not known\n□□□"}],
        extraction_confidence=98,
        needs_review=False,
    )
    view = question_view(stored)
    assert view["question_text"] == "By selling a bicycle for ₹4,275, a shopkeeper loses 5%."
    assert [option["text"] for option in view["options"]] == ["₹4,625", "Answer not known"]
    assert view["needs_review"]
    assert view["extraction_confidence"] == 45


@pytest.mark.asyncio
@pytest.mark.parametrize("ocr_succeeds", [True, False])
async def test_corrupt_vision_output_uses_image_ocr_or_flags_readable_fallback(monkeypatch, ocr_succeeds):
    damaged = "7. Find the selling price.\n\uf0dd\uf0c2\uf07a □□□" + OPTIONS
    monkeypatch.setattr(extraction, "read_batch", lambda *_: (b"", [(4, damaged, True)], True))
    monkeypatch.setattr(extraction, "get_settings", lambda: type("Settings", (), {"is_gemini_configured": True})())

    async def vision(*_):
        return extraction.parse_pages([(4, damaged)], 98)

    def ocr(_content, _mime, _start, pages):
        assert pages == [(4, damaged, True)]
        return [(4, f"7. Find the selling price.\n{TAMIL}" + OPTIONS)] if ocr_succeeds else [(4, "")]

    monkeypatch.setattr(extraction, "vision", vision)
    monkeypatch.setattr(extraction, "ocr_pages", ocr)
    question_list, _ = await extraction.extract_batch(Path("paper.pdf"), "application/pdf", 4, 4)
    question, = question_list
    assert question.question_text == ("Find the selling price.\n" + TAMIL if ocr_succeeds else "Find the selling price.")
    assert question.extraction_confidence == (55 if ocr_succeeds else 45)


def test_embedded_text_preserves_stacked_fraction(tmp_path):
    path = tmp_path / "fraction.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((48, 50), "1. Simplify the following expression:")
        page.insert_text((65, 72), "8.94 * 8.94 * 8.94 - 3.56 * 3.56 * 3.56")
        page.draw_line((62, 77), (268, 77))
        page.insert_text((65, 92), "8.94 * 8.94 + 8.94 * 3.56 + 3.56 * 3.56")
        page.insert_text((48, 115), "(A) 5.38 (B) 12.50 (C) 1 (D) 0")
        pdf.save(path)
    _, pages, _ = extraction.read_batch(path, "application/pdf", 1, 1)
    question, = extraction.parse_pages([(number, text) for number, text, _ in pages])
    assert r"$\dfrac{8.94 * 8.94 * 8.94 - 3.56 * 3.56 * 3.56}{8.94 * 8.94 + 8.94 * 3.56 + 3.56 * 3.56}$" in question.question_text
    assert len(question.options) == 4


def test_embedded_text_preserves_adjacent_variable_fractions(tmp_path):
    path = tmp_path / "ratio.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for x, y, text in [
            (40, 60, "1."), (59, 50, "x"), (59, 72, "5"),
            (73, 60, "="), (92, 50, "y"), (92, 72, "8"),
            (111, 60, "then (x + 5) : (y + 8)."),
            (40, 100, "(A) 5:8 (B) 8:5 (C) 1:1 (D) 2:3"),
        ]:
            page.insert_text((x, y), text)
        page.draw_line((57, 56), (68, 56))
        page.draw_rect(pymupdf.Rect(90, 56, 101, 56.5), color=None, fill=(0, 0, 0))
        pdf.save(path)
    _, pages, _ = extraction.read_batch(path, "application/pdf", 1, 1)
    question, = extraction.parse_pages([(number, text) for number, text, _ in pages])
    assert question.question_text == r"$\dfrac{x}{5} = \dfrac{y}{8}$ then (x + 5) : (y + 8)."
    assert len(question.options) == 4


@pytest.fixture
async def workspace(monkeypatch):
    with TemporaryDirectory(prefix="tnpsc-paper-test-") as directory:
        database = "sqlite+aiosqlite:///" + (Path(directory) / "workspace.db").as_posix()
        engine = create_async_engine(database)
        @event.listens_for(engine.sync_engine, "connect")
        def enable_foreign_keys(connection, _):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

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
async def test_question_figure_serves_vector_crop_and_original_fallback(workspace):
    client, sessions = workspace
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((45, 90), "1. Read the following graph.")
        page.draw_line((95, 280), (295, 280))
        page.draw_line((95, 120), (95, 280))
        page.draw_polyline([(105, 260), (155, 220), (190, 240), (235, 165), (280, 150)])
        page.insert_text((110, 296), "Years")
        pdf.new_page().insert_text((45, 90), "2. Study the diagram.")
        scan = Image.new("RGB", (600, 840), "white")
        draw = ImageDraw.Draw(scan)
        draw.line([(90, 120), (90, 500), (550, 500)], fill="black", width=3)
        draw.line([(120, 460), (200, 370), (300, 400), (390, 270), (510, 300)], fill="black", width=3)
        buffer = BytesIO()
        scan.save(buffer, format="PNG")
        scan_page = pdf.new_page(width=600, height=840)
        scan_page.insert_image(scan_page.rect, stream=buffer.getvalue())
        source = pdf.tobytes()
    uploaded = await client.post("/api/v1/documents/upload", files={"file": ("figures.pdf", source, "application/pdf")})
    assert uploaded.status_code == 202
    document_id = uploaded.json()["document_id"]
    async with sessions() as db:
        document = await db.scalar(select(Document))
        first = Question(document_id=document.id, question_number=1, page_number=1,
                         question_text="Read the following graph.", options_json=[], needs_review=False)
        second = Question(document_id=document.id, question_number=2, page_number=2,
                          question_text="Study the diagram.", options_json=[], needs_review=False)
        third = Question(document_id=document.id, question_number=3, page_number=3,
                         question_text="Read the following graph.", options_json=[], needs_review=False)
        db.add_all([first, second, third])
        await db.commit()
        ids = first.id, second.id, third.id
    base = f"/api/v1/documents/{document_id}"
    assert (await client.get(base)).json()["questions"][0]["references_figure"]
    crop = await client.get(f"{base}/questions/{ids[0]}/figure")
    fallback = await client.get(f"{base}/questions/{ids[1]}/figure")
    scan_crop = await client.get(f"{base}/questions/{ids[2]}/figure")
    assert crop.status_code == fallback.status_code == scan_crop.status_code == 200
    assert crop.headers["content-type"] == "image/png"
    with Image.open(BytesIO(crop.content)) as figure, Image.open(BytesIO(fallback.content)) as original:
        assert figure.width > figure.height
        assert original.height > original.width
    with Image.open(BytesIO(scan_crop.content)) as figure:
        assert figure.width > figure.height


@pytest.mark.asyncio
async def test_figure_requires_question_to_belong_to_requested_paper(workspace):
    client, sessions = workspace
    papers = []
    for filename in ("first.pdf", "second.pdf"):
        uploaded = await client.post("/api/v1/documents/upload", files={"file": (filename, paper_bytes(), "application/pdf")})
        assert uploaded.status_code == 202
        papers.append(uploaded.json()["document_id"])
    async with sessions() as db:
        owner = await db.scalar(select(Document).where(Document.filename == "first.pdf"))
        question = Question(document_id=owner.id, question_number=1, page_number=1,
                            question_text="Read the following graph.", options_json=[], needs_review=False)
        db.add(question)
        await db.commit()
        question_id = question.id

    allowed = await client.get(f"/api/v1/documents/{papers[0]}/questions/{question_id}/figure")
    wrong_paper = await client.get(f"/api/v1/documents/{papers[1]}/questions/{question_id}/figure")
    assert allowed.status_code == 200
    assert allowed.headers["content-type"] == "image/png"
    assert wrong_paper.status_code == 404
    assert wrong_paper.headers["content-type"] == "application/json"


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
    assert (await client.delete(path)).status_code == 409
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

    async def lookup(question, options, *, source_context="", fast=False):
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
    assert (await client.delete(test_path)).status_code == 409
    assert (await client.delete(path)).status_code == 409
    assert (await client.get(f"{test_path}/results")).json()["evaluated_count"] == 0
    assert (await client.put(f"{response_path}/{question_id}", json={
        "selected_option": None, "marked_for_review": False,
    })).status_code == 409
    assert await jobs.run_one(sessions)
    result = (await client.get(f"{test_path}/results")).json()
    assert result["status"] == "EVALUATING"
    assert result["verification_retry_count"] == 1
    assert result["verification_retry_at"]
    assert result["evaluated_count"] == 2
    assert 1 < peak <= 4
    assert (result["score_correct"], result["score_incorrect"], result["score_unanswered"], result["score_unverified"]) == (1, 1, 1, 0)
    assert result["accuracy_percentage"] == 50
    assert result["questions"][0]["sources"][0]["url"] == "https://www.tn.gov.in/"
    assert result["questions"][2]["verification_status"] == "PENDING"
    assert not await jobs.run_one(sessions, "evaluation")
    retry = True
    async with sessions() as db:
        test_row = await db.scalar(select(MockTest))
        test_row.verification_retry_at = jobs.now()
        await db.commit()
    assert await jobs.run_one(sessions)
    result = (await client.get(f"{test_path}/results")).json()
    assert result["score_unverified"] == 0
    assert result["status"] == "EVALUATED"
    assert result["verification_retry_at"] is None
    assert result["evaluated_count"] == 3
    assert len(calls) == 4
    assert result["questions"][2]["is_correct"] is None
    assert (await client.get("/api/v1/auth/me")).status_code == 404

    recovered_calls = []

    async def recover(source, mime, page_number, question_number):
        assert source.is_file()
        assert (mime, page_number, question_number) == ("application/pdf", 3, 3)
        recovered_calls.append(question_number)
        return "கொடுக்கப்பட்ட நகரங்களில் மிகப்பெரிய நகரம் எது?"

    monkeypatch.setattr("app.paper_tests.api.recover_tamil_question", recover)
    third = paper["questions"][2]
    recovery_path = f"{path}/questions/{third['id']}/recover-tamil"
    recovered = await client.post(recovery_path)
    assert recovered.status_code == 200, recovered.text
    updated = recovered.json()
    assert updated["question_text"] == third["question_text"] + "\n\nகொடுக்கப்பட்ட நகரங்களில் மிகப்பெரிய நகரம் எது?"
    assert updated["options"] == third["options"]
    assert updated["needs_review"]
    assert (await client.post(recovery_path)).json() == updated
    assert recovered_calls == [3]
    updated_results = (await client.get(f"{test_path}/results")).json()
    assert updated_results["questions"][2]["question_text"] == updated["question_text"]
    assert updated_results["score_correct"] == result["score_correct"]
    assert (await client.patch(path, json={"name": "  "})).status_code == 422
    assert (await client.patch(path, json={"name": "  Revised paper  "})).json()["filename"] == "Revised paper"
    assert (await client.patch(test_path, json={"name": "Practice attempt"})).json()["title"] == "Practice attempt"
    assert (await client.get(f"{test_path}/results")).json()["title"] == "Practice attempt"
    assert (await client.delete(test_path)).status_code == 204
    assert (await client.get(path)).status_code == 200
    second = await client.post("/api/v1/mock-tests", json={"document_id": paper["document_id"]})
    assert second.status_code == 201
    assert (await client.delete(path)).status_code == 204
    assert (await client.get(f"/api/v1/mock-tests/{second.json()['mock_test_id']}")).status_code == 404
    assert (await client.get("/api/v1/mock-tests")).json() == {"documents": [], "mock_tests": []}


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


def test_malformed_ocr_entries_do_not_abort_the_batch():
    text = "0. Stray OCR row\n(A) Noise (B) Noise\n1. " + "noise " * 5000 + "\n" + (
        "5. What is the capital of Tamil Nadu?" + OPTIONS
    )
    question, = extraction.parse_pages([(1, text)])
    assert question.question_number == 5
    assert len(question.options) == 4


@pytest.mark.asyncio
async def test_retry_requeues_saved_paper_without_losing_completed_pages(workspace):
    client, sessions = workspace
    upload = await client.post("/api/v1/documents/upload", files={"file": ("paper.pdf", paper_bytes(), "application/pdf")})
    assert upload.status_code == 202
    path = f"/api/v1/documents/{upload.json()['document_id']}"
    async with sessions() as db:
        document = await db.scalar(select(Document))
        document.processed_pages = 1
        document.extraction_status = "FAILED"
        document.error_message = "Extraction failed."
        await db.commit()
    for _ in range(2):
        retry = await client.post(f"{path}/retry-extraction")
        assert retry.status_code == 202
        assert retry.json()["status"] == "PENDING"
    paper = (await client.get(path)).json()
    assert paper["processed_pages"] == 1
    assert paper["error_message"] is None


@pytest.mark.asyncio
async def test_alignment_repair_preserves_processed_pages_and_protects_saved_tests(workspace):
    client, sessions = workspace
    upload = await client.post("/api/v1/documents/upload", files={"file": ("paper.pdf", paper_bytes(), "application/pdf")})
    path = f"/api/v1/documents/{upload.json()['document_id']}"
    async with sessions() as db:
        document = await db.scalar(select(Document))
        document.processed_pages = document.total_pages
        document.extraction_status = "COMPLETED"
        await db.commit()
    result = await client.post(f"{path}/retry-extraction?repair_alignment=true")
    assert result.status_code == 202
    paper = (await client.get(path)).json()
    assert paper["processed_pages"] == paper["total_pages"]
    async with sessions() as db:
        document = await db.scalar(select(Document))
        document.extraction_status = "COMPLETED"
        db.add(MockTest(document_id=document.id, title="Saved attempt", total_questions=1, duration_seconds=0))
        await db.commit()
    protected = await client.post(f"{path}/retry-extraction?repair_alignment=true")
    assert protected.status_code == 409


@pytest.mark.asyncio
async def test_unavailable_verification_exhausts_retries_without_changing_answers_or_score(workspace, monkeypatch):
    client, sessions = workspace
    uploaded = await client.post("/api/v1/documents/upload", files={"file": ("paper.pdf", paper_bytes(), "application/pdf")})
    assert uploaded.status_code == 202
    async with sessions() as db:
        paper = await db.scalar(select(Document))
        options = [{"label": "A", "text": "North"}, {"label": "B", "text": "South"}]
        first = Question(document_id=paper.id, question_number=1, question_text="Choose the first direction.",
                         options_json=options, needs_review=False)
        second = Question(document_id=paper.id, question_number=2, question_text="Choose the other direction.",
                          options_json=options, needs_review=False)
        test = MockTest(document_id=paper.id, title="Retries", status="EVALUATING", total_questions=2, duration_seconds=0)
        db.add_all([first, second, test])
        await db.flush()
        db.add_all([
            StoredResponse(mock_test_id=test.id, question_id=first.id, selected_option="A", correct_option="A",
                           is_correct=True, verification_status="VERIFIED_BY_CALCULATION"),
            StoredResponse(mock_test_id=test.id, question_id=second.id, selected_option="B", marked_for_review=True),
        ])
        await db.commit()
        test_id = test.id
    calls = []

    async def unavailable(question, _options, **_kwargs):
        calls.append(question)
        return jobs.verification_unavailable(question)

    monkeypatch.setattr(jobs, "research", unavailable)
    monkeypatch.setattr(jobs, "VERIFICATION_RETRY_DELAYS", (0,))
    path = f"/api/v1/mock-tests/{test_id}/results"
    assert await jobs.run_one(sessions, "evaluation")
    pending = (await client.get(path)).json()
    assert pending["status"] == "EVALUATING"
    assert pending["verification_retry_count"] == 1
    assert pending["verification_retry_at"] is not None
    assert pending["evaluated_count"] == 1

    assert await jobs.run_one(sessions, "evaluation")
    result = (await client.get(path)).json()
    assert result["status"] == "EVALUATION_FAILED"
    assert result["verification_retry_at"] is None
    assert result["score_correct"] == result["score_unverified"] == 1
    assert [question["user_option"] for question in result["questions"]] == ["A", "B"]
    assert [question["is_correct"] for question in result["questions"]] == [True, None]
    assert calls == ["Choose the other direction."] * 2
    assert not await jobs.run_one(sessions, "evaluation")


@pytest.mark.asyncio
async def test_extraction_worker_does_not_wait_for_active_verification(workspace, monkeypatch):
    client, sessions = workspace
    upload = await client.post("/api/v1/documents/upload", files={"file": ("queued.pdf", paper_bytes(), "application/pdf")})
    assert upload.status_code == 202
    async with sessions() as db:
        document = await db.scalar(select(Document))
        db.add(MockTest(document_id=document.id, title="Long verification", total_questions=88,
                        duration_seconds=0, status="EVALUATING"))
        await db.commit()

    verifying = asyncio.Event()
    release = asyncio.Event()
    extracted = []

    async def slow_evaluation(_factory, _test_id):
        verifying.set()
        await release.wait()

    async def extract(_factory, document_id):
        extracted.append(str(document_id))

    monkeypatch.setattr(jobs, "evaluate_test", slow_evaluation)
    monkeypatch.setattr(jobs, "extract_document", extract)
    verification = asyncio.create_task(jobs.run_one(sessions, "evaluation"))
    try:
        await asyncio.wait_for(verifying.wait(), timeout=2)
        assert await asyncio.wait_for(jobs.run_one(sessions, "extraction"), timeout=2)
        assert extracted == [upload.json()["document_id"]]
        assert not verification.done()
    finally:
        release.set()
        await verification


def test_separately_numbered_translations_keep_both_stems_and_choice_labels():
    text = (
        "1. What is the capital of Tamil Nadu?\n"
        "(A) Chennai (B) Madurai (C) Salem (D) 42\n"
        f"1. {TAMIL}\n"
        "(A) சென்னை (B) மதுரை (C) சேலம் (D) 42"
    )
    question, = extraction.parse_pages([(1, text)])
    assert question.question_text == f"What is the capital of Tamil Nadu?\n\n{TAMIL}"
    assert [(option.label, option.text) for option in question.options] == [
        ("A", "Chennai\nசென்னை"), ("B", "Madurai\nமதுரை"), ("C", "Salem\nசேலம்"), ("D", "42"),
    ]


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


def test_targeted_tamil_recovery_requires_matching_question_and_page():
    tamil = "இரு எண்களின் கூட்டுத்தொகை என்ன?"
    extracted = Extracted(
        question_number=5, page_number=5, question_text=f"Find the sum of the numbers.\n{tamil}", options=[],
    )
    assert extraction.printed_tamil(extracted, 5, 5) == tamil
    assert extraction.printed_tamil(extracted, 6, 5) is None
    assert extraction.printed_tamil(extracted, 5, 4) is None
    assert extraction.printed_tamil(extracted.model_copy(update={"question_text": "\ufffd" + tamil}), 5, 5) is None


def test_numbered_statements_and_match_list_do_not_become_questions_or_options():
    paper = (
        "Q.No. 45 Consider the following statements and match the lists.\n"
        "1. First statement\n2. Second statement\n3. Third statement\n"
        "List I\n(a) First member\n(b) Second member\n(c) Third member\n(d) Fourth member\n"
        "( A ) 3 2 1 4\n[B] 4 3 2 1\nC) 1 4 3 2\n(ஈ) 2 1 4 3\n"
        "Q46. Which option is correct?\n(A) Alpha\n(B) Beta\n(D) Delta"
    )
    first, second = extraction.parse_pages([(8, paper)])
    assert (first.question_number, second.question_number) == (45, 46)
    assert "3. Third statement" in first.question_text
    assert "(d) Fourth member" in first.question_text
    assert [(option.label, option.text) for option in first.options] == [
        ("A", "3 2 1 4"), ("B", "4 3 2 1"), ("C", "1 4 3 2"), ("D", "2 1 4 3"),
    ]
    assert missing_option_labels(option.label for option in second.options) == ["C"]
    assert second.extraction_confidence < 70


def test_cross_page_options_and_ocr_question_prefixes_do_not_swallow_successor():
    first, second = extraction.parse_pages([
        (5, "Q. 11 Choose the correct city.\n(A) Chennai\n(B) Madurai"),
        (6, "C) Salem\nD) Erode\nQ12. Which city is the capital?" + OPTIONS),
    ])
    assert first.page_number == 5
    assert first.options[-1].text == "Erode"
    assert (second.question_number, second.page_number) == (12, 6)


def test_provider_option_cannot_swallow_a_complete_successor_question():
    first = Extracted(
        question_number=31, page_number=9, question_text="Choose the correct city.", options=[
            {"label": "A", "text": "Chennai"}, {"label": "B", "text": "Madurai"},
            {"label": "C", "text": "Salem"},
            {"label": "D", "text": "Erode\nQ.No. 32 What is the capital of Tamil Nadu?" + OPTIONS},
        ],
    )
    cleaned, successors = extraction.split_swallowed_choices(first)
    assert cleaned.options[-1].text == "Erode"
    assert [(item.question_number, item.page_number) for item in successors] == [(32, 9)]
    assert [option.label for option in successors[0].options] == list("ABCD")


def test_adjacent_bilingual_pages_keep_acronyms_and_tamil_combining_marks():
    tamil = "GDP மற்றும் UNESCO பற்றிய கூற்றுகளில் சரியானதைத் தேர்ந்தெடுக்கவும்."
    item, = extraction.parse_pages([
        (7, "1. Choose the correct statement about GDP and UNESCO." + OPTIONS),
        (8, f"1. {tamil}\n(அ) சென்னை (ஆ) மதுரை (இ) சேலம் (ஈ) ஈரோடு"),
    ])
    assert item.page_number == 7
    assert item.question_text.endswith(tamil)
    assert item.options[0].text == "Chennai\nசென்னை"
    cleaned, damaged = clean_extracted_text(f"{tamil} \ufffd valid words after the bad glyph")
    assert damaged and cleaned.startswith(tamil) and cleaned.endswith("valid words after the bad glyph")


@pytest.mark.parametrize("bilingual", [False, True])
def test_two_column_pdf_reads_columns_in_order(tmp_path, bilingual):
    path = tmp_path / "columns.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        for x, numbers, font in [(45, (1, 2), "helv"), (330, (1, 2) if bilingual else (3, 4), "cour")]:
            for row, number in enumerate(numbers):
                stem = "tuvwx tuvwx?" if bilingual and x == 330 else "Choose a city."
                page.insert_text((x, 60 + 80 * row), f"{number}. {stem}\n(A) 10 (B) 20 (C) 30 (D) 40", fontname=font)
        if bilingual:
            # A portable synthetic ToUnicode map exercises Tamil across actual PDF columns.
            font_id = next(font[0] for font in page.get_fonts() if font[3] == "Courier")
            stream = pdf.get_new_xref()
            pdf.update_object(stream, "<<>>")
            tamil_codes = dict(zip("tuvwx", "தமிழ்"))
            pairs = "\n".join(f"<{code:02x}> <{ord(tamil_codes.get(chr(code), chr(code))):04x}>" for code in range(32, 127))
            cmap = ("/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
                    "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
                    "/CMapName /SyntheticTamil def\n/CMapType 2 def\n1 begincodespacerange\n<00> <ff>\n"
                    "endcodespacerange\n95 beginbfchar\n" + pairs +
                    "\nendbfchar\nendcmap\nCMapName currentdict /CMap defineresource pop\nend\nend")
            pdf.update_stream(stream, cmap.encode("ascii"))
            pdf.xref_set_key(font_id, "ToUnicode", f"{stream} 0 R")
        pdf.save(path)
    _, pages, _ = extraction.read_batch(path, "application/pdf", 1, 1)
    questions = extraction.parse_pages([(number, text) for number, text, _ in pages])
    assert [item.question_number for item in questions] == ([1, 2] if bilingual else [1, 2, 3, 4])
    assert all(len(item.options) == 4 for item in questions)
    if bilingual:
        assert all(item.question_text.split() == ["Choose", "a", "city.", "தமிழ்", "தமிழ்?"] for item in questions)


def test_paddle_layout_keeps_reading_lines_instead_of_flattening_them():
    def box(x, y):
        return [[x, y], [x + 12, y], [x + 12, y + 10], [x, y + 10]]
    output = [{
        "rec_texts": ["(A) Chennai", "1.", "Select a city", "(B) Madurai"],
        "rec_scores": [0.99] * 4,
        "rec_polys": [box(10, 20), box(10, 0), box(25, 0), box(10, 40)],
    }]
    text, _, _ = _parse_paddle_output(output, preserve_lines=True)
    assert text == "1. Select a city\n(A) Chennai\n(B) Madurai"


def test_suspicious_legacy_ascii_marks_the_embedded_layer_unreliable(tmp_path):
    path = tmp_path / "legacy-ascii.pdf"
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((45, 60), "1. mfh;fg nfh;Ls mgf;Ls vgf;lh mfj;ls agh;fr?\n(A) First (B) Second (C) Third (D) Fourth")
        pdf.save(path)
    _, pages, complex_layout = extraction.read_batch(path, "application/pdf", 1, 1)
    assert complex_layout and pages[0][2]


def test_vision_page_positions_are_translated_past_the_first_batch():
    def question(number, page):
        return Extracted(question_number=number, question_text="Which city is the capital?", options=[], page_number=page)
    translated = extraction.vision_page_numbers([question(30, 1), question(31, 3), question(32, None)], 8, 11)
    assert [item.page_number for item in translated] == [8, 10, None]
    absolute = extraction.vision_page_numbers([question(33, 8), question(34, 11)], 8, 11)
    assert [item.page_number for item in absolute] == [8, 11]


@pytest.mark.asyncio
async def test_vision_splits_truncated_batches_and_preserves_source_page_numbers(tmp_path, monkeypatch):
    source = tmp_path / "scan.pdf"
    with pymupdf.open() as pdf:
        for _ in range(8):
            pdf.new_page()
        pdf.save(source)
    content, _, _ = extraction.read_batch(source, "application/pdf", 5, 8)
    calls = []

    async def partial(_content, mime, start, end, **_kwargs):
        calls.append((mime, start, end))
        if end > start:
            raise ValueError("truncated")
        return [Extracted(question_number=start, page_number=start, question_text="Which city is the capital?",
                          options=[{"label": label, "text": name} for label, name in zip("ABCD", ["Chennai", "Madurai", "Salem", "Erode"])])]

    monkeypatch.setattr(extraction, "vision", partial)
    recovered = await extraction.vision_with_recovery(source, content, "application/pdf", 5, 8, set(), {})
    assert [item.page_number for item in recovered] == [5, 6, 7, 8]
    assert calls[0] == ("application/pdf", 5, 8)
    assert len(calls) == 7
    assert sum(mime == "image/png" for mime, _, _ in calls) == 4


@pytest.mark.asyncio
async def test_hundred_question_pdf_recovers_missing_middle_and_tail(workspace, monkeypatch):
    client, sessions = workspace
    with pymupdf.open() as pdf:
        for page_index in range(10):
            page = pdf.new_page()
            for row in range(10):
                number = page_index * 10 + row + 1
                page.insert_text((45, 50 + row * 62), f"{number}. Which city is the capital of Tamil Nadu?\n"
                                 "(A) Chennai (B) Madurai (C) Salem (D) Erode")
        content = pdf.tobytes()

    async def lose_two(*args):
        items, mode = await extraction.extract_batch(*args)
        return [item for item in items if item.question_number not in {14, 100}], mode

    monkeypatch.setattr("app.paper_tests.jobs.extract_batch", lose_two)
    upload = await client.post("/api/v1/documents/upload", files={"file": ("100.pdf", content, "application/pdf")})
    assert upload.status_code == 202
    assert await jobs.run_one(sessions)
    paper = (await client.get(f"/api/v1/documents/{upload.json()['document_id']}")).json()
    assert paper["extraction_status"] == "COMPLETED"
    assert paper["extracted_count"] == 100
    assert paper["missing_numbers"] == []
    assert [item["question_number"] for item in paper["questions"]] == list(range(1, 101))
    assert all([option["label"] for option in item["options"]] == list("ABCD") for item in paper["questions"])
    assert paper["questions"][13]["page_number"] == 2
    assert paper["questions"][99]["page_number"] == 10
    assert any("2 additional question(s) recovered" in warning for warning in paper["warnings"])
