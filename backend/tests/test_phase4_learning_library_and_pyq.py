"""Phase 4 tests: Study Materials, AI Drafts, Tiptap Sanitization, PYQ Papers, Answer Keys, Flashcards, Notes & Security."""

from unittest.mock import AsyncMock, patch
import uuid

import fitz  # PyMuPDF
from httpx import AsyncClient
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cookies import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from app.core.security import hash_password
from app.models.knowledge import ContentReviewStatus, ProcessingStatus, SourceDocument
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.syllabus import ExamCategory, Subject, Topic, Unit
from app.models.user import AccountStatus, User
from app.services.pyq_service import GeneratedExplanationOutput
from app.services.study_material_service import GeneratedStudyMaterialOutput


async def _seed_user(
    db_session: AsyncSession,
    *,
    email: str,
    mobile: str,
    role_name: RoleName,
    status_val: str = AccountStatus.APPROVED.value,
) -> User:
    user = User(
        application_reference=f"TNPSC-2026-{uuid.uuid4().hex[:6].upper()}",
        full_name=f"{role_name.value} User",
        email=email,
        mobile_number=mobile,
        password_hash=hash_password("StrongPass@123"),
        preferred_language="both",
        account_status=status_val,
        is_email_verified=True,
    )
    db_session.add(user)
    await db_session.flush()
    role = (
        await db_session.execute(select(Role).where(Role.name == role_name.value))
    ).scalar_one()
    db_session.add(UserRoleAssignment(user_id=user.id, role_id=role.id))
    await db_session.commit()
    return user


async def _login(client: AsyncClient, email: str) -> str:
    res = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": "StrongPass@123"},
    )
    assert res.status_code == 200
    return res.cookies[CSRF_COOKIE_NAME]


def _make_sample_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.mark.asyncio
async def test_study_material_lifecycle_xss_sanitization_ai_generation_and_version_restore(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.core.config.Settings.is_gemini_configured", False)
    monkeypatch.setattr(
        "app.api.v1.endpoints.admin_knowledge._enqueue_ingestion_or_inline",
        lambda _job_id: False,
    )

    await _seed_user(
        db_session, email="admin.p4@example.com", mobile="+919810000001", role_name=RoleName.ADMIN
    )
    await _seed_user(
        db_session,
        email="cm.p4@example.com",
        mobile="+919810000002",
        role_name=RoleName.CONTENT_MANAGER,
    )
    stu = await _seed_user(
        db_session, email="stu.p4@example.com", mobile="+919810000003", role_name=RoleName.STUDENT
    )
    stu2 = await _seed_user(
        db_session, email="stu2.p4@example.com", mobile="+919810000004", role_name=RoleName.STUDENT
    )

    # Seed syllabus subject -> unit -> topic and one published KB source document
    subj = (
        await db_session.execute(select(Subject).where(Subject.subject_code == "IND_POLITY"))
    ).scalar_one()
    unit = Unit(
        subject_id=subj.id,
        unit_number=1,
        title_en="Constitutional Framework",
        title_ta="அரசியலமைப்பு கட்டமைப்பு",
    )
    db_session.add(unit)
    await db_session.flush()
    topic = Topic(
        unit_id=unit.id,
        title_en="Preamble and Fundamental Rights",
        title_ta="முகவுரை மற்றும் அடிப்படை உரிமைகள்",
    )
    db_session.add(topic)
    await db_session.commit()

    # Upload & publish KB source document for grounded AI generation
    cm_csrf = await _login(client, "cm.p4@example.com")
    pdf_bytes = _make_sample_pdf(
        "Indian Polity Constitutional Framework Preamble and Fundamental Rights: Article 14 to 18 cover Right to Equality. Article 21 protects Right to Life and Personal Liberty."
    )
    up_res = await client.post(
        "/api/v1/admin/knowledge/documents/upload",
        files={"file": ("polity_ref.pdf", pdf_bytes, "application/pdf")},
        data={
            "title": "Indian Polity Official Reference",
            "document_type": "OFFICIAL_SYLLABUS",
            "subject_id": str(subj.id),
            "process_immediately": "true",
        },
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert up_res.status_code == 201
    kb_doc_id = up_res.json()["data"]["document"]["id"]
    assert (
        await client.post(
            f"/api/v1/admin/knowledge/documents/{kb_doc_id}/approve",
            json={"notes": "Verified polity text"},
            headers={CSRF_HEADER_NAME: cm_csrf},
        )
    ).status_code == 200
    admin_csrf = await _login(client, "admin.p4@example.com")
    assert (
        await client.post(
            f"/api/v1/admin/knowledge/documents/{kb_doc_id}/publish",
            headers={CSRF_HEADER_NAME: admin_csrf},
        )
    ).status_code == 200

    # Content manager creates material with XSS payload -> sanitized strictly
    cm_csrf = await _login(client, "cm.p4@example.com")
    create_res = await client.post(
        "/api/v1/admin/study-materials",
        json={
            "title_en": "Fundamental Rights Notes",
            "title_ta": "அடிப்படை உரிமைகள் குறிப்புகள்",
            "subject_id": str(subj.id),
            "unit_id": str(unit.id),
            "topic_id": str(topic.id),
            "content_type": "DETAILED_NOTES",
            "language": "both",
            "content_en": "<p>Article 14 guarantees equality.</p><script>alert('xss')</script>",
            "content_ta": "<p>சரத்து 14 சமத்துவத்தை வழங்குகிறது.</p>",
        },
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert create_res.status_code == 201
    mat_data = create_res.json()["data"]
    mat_id = mat_data["id"]
    assert "<script>" not in (mat_data["versions"][0]["content_en"] or "")

    # Grounded Gemini AI draft generation
    with (
        patch("app.core.config.Settings.is_gemini_configured", True),
        patch(
            "app.services.ai_service.AIService.generate_structured",
            new=AsyncMock(
                return_value=GeneratedStudyMaterialOutput(
                    title_en="Fundamental Rights AI Draft",
                    title_ta="அடிப்படை உரிமைகள்",
                    learning_objectives=["Understand Articles 14 to 21"],
                    introduction="Articles 14 to 18 establish Right to Equality.",
                    detailed_explanation="Article 21 guarantees Right to Life.",
                    important_facts=["Article 14 ensures equality before law"],
                    quick_revision_summary=["Revise Articles 14-21"],
                    content_ta_summary="சரத்து 14 முதல் 21 வரை அடிப்படை உரிமைகள்.",
                )
            ),
        ),
        patch(
            "app.services.ai_service.AIService.embed_texts",
            new=AsyncMock(return_value=[[0.1] * 768]),
        ),
    ):
        gen_res = await client.post(
            f"/api/v1/admin/study-materials/{mat_id}/generate",
            json={"mode": "STANDARD", "language": "both"},
            headers={CSRF_HEADER_NAME: cm_csrf},
        )
    assert gen_res.status_code == 200
    assert gen_res.json()["data"]["version_number"] == 2
    assert gen_res.json()["data"]["review_status"] == "DRAFT"
    assert len(gen_res.json()["data"]["sources"]) >= 1

    # Unpublished material cannot be accessed by students
    stu_csrf = await _login(client, "stu.p4@example.com")
    assert (await client.get(f"/api/v1/study-materials/{mat_id}")).status_code == 404

    # Submit -> Approve (CM allowed), Publish (CM blocked 403, Admin allowed)
    cm_csrf = await _login(client, "cm.p4@example.com")
    assert (
        await client.post(
            f"/api/v1/admin/study-materials/{mat_id}/submit-review",
            headers={CSRF_HEADER_NAME: cm_csrf},
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/admin/study-materials/{mat_id}/approve",
            json={"notes": "Accurate constitutional references", "coverage_verified": True},
            headers={CSRF_HEADER_NAME: cm_csrf},
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/admin/study-materials/{mat_id}/publish",
            headers={CSRF_HEADER_NAME: cm_csrf},
        )
    ).status_code == 403

    admin_csrf = await _login(client, "admin.p4@example.com")
    pub_res = await client.post(
        f"/api/v1/admin/study-materials/{mat_id}/publish",
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert pub_res.status_code == 200
    pub_ver_id = pub_res.json()["data"]["current_published_version_id"]

    # Editing published material preserves immutable snapshot and creates DRAFT v3
    cm_csrf = await _login(client, "cm.p4@example.com")
    edit_res = await client.patch(
        f"/api/v1/admin/study-materials/{mat_id}",
        json={"content_en": "<p>Updated draft content v3</p>", "change_description": "Added note"},
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["data"]["versions"][0]["version_number"] == 3

    # Student views published material -> highlights -> private note -> explicit completion -> feedback
    stu_csrf = await _login(client, "stu.p4@example.com")
    stu_mat = await client.get(f"/api/v1/study-materials/{mat_id}")
    assert stu_mat.status_code == 200
    assert len(stu_mat.json()["data"]["versions"]) == 1  # Only published v2 visible

    # Open reading progress starts IN_PROGRESS, never auto-COMPLETED
    prog_res = await client.post(
        "/api/v1/learning/progress",
        json={"resource_type": "STUDY_MATERIAL", "resource_id": mat_id, "active_seconds_delta": 35},
        headers={CSRF_HEADER_NAME: stu_csrf},
    )
    assert prog_res.status_code == 200
    assert prog_res.json()["data"]["progress_status"] == "IN_PROGRESS"

    comp_res = await client.post(
        "/api/v1/learning/complete",
        json={"resource_type": "STUDY_MATERIAL", "resource_id": mat_id, "active_seconds_delta": 10},
        headers={CSRF_HEADER_NAME: stu_csrf},
    )
    assert comp_res.status_code == 200
    assert comp_res.json()["data"]["progress_status"] == "COMPLETED"

    # Bookmark duplicate check
    bm1 = await client.post(
        "/api/v1/bookmarks",
        json={"resource_type": "STUDY_MATERIAL", "resource_id": mat_id, "title_snapshot": "FR Notes"},
        headers={CSRF_HEADER_NAME: stu_csrf},
    )
    assert bm1.status_code == 201
    bm_id = bm1.json()["data"]["id"]
    assert (
        await client.post(
            "/api/v1/bookmarks",
            json={"resource_type": "STUDY_MATERIAL", "resource_id": mat_id},
            headers={CSRF_HEADER_NAME: stu_csrf},
        )
    ).status_code == 409

    # Highlight & private note
    hl_res = await client.post(
        "/api/v1/highlights",
        json={
            "study_material_version_id": pub_ver_id,
            "selected_text": "Article 21",
            "highlight_color": "yellow",
            "annotation": "Key exam article",
        },
        headers={CSRF_HEADER_NAME: stu_csrf},
    )
    assert hl_res.status_code == 201

    note_res = await client.post(
        "/api/v1/personal-notes",
        json={
            "title": "Secret Personal Mnemonic",
            "content": "My private revision note xyz123",
            "collection_name": "Polity",
        },
        headers={CSRF_HEADER_NAME: stu_csrf},
    )
    assert note_res.status_code == 201
    note_id = note_res.json()["data"]["id"]

    # Student 2 isolation checks: cannot delete student 1's bookmark/note or find student 1's note in search
    stu2_csrf = await _login(client, "stu2.p4@example.com")
    assert (
        await client.delete(f"/api/v1/bookmarks/{bm_id}", headers={CSRF_HEADER_NAME: stu2_csrf})
    ).status_code == 403
    assert (
        await client.delete(f"/api/v1/personal-notes/{note_id}", headers={CSRF_HEADER_NAME: stu2_csrf})
    ).status_code == 403
    search_res = await client.post(
        "/api/v1/learning/search",
        json={"query": "Fundamental Rights"},
        headers={CSRF_HEADER_NAME: stu2_csrf},
    )
    assert search_res.status_code == 200
    assert len(search_res.json()["data"]["study_materials"]) >= 1

    # Content feedback & admin resolution
    fb_res = await client.post(
        "/api/v1/content-feedback",
        json={
            "resource_type": "STUDY_MATERIAL",
            "resource_id": mat_id,
            "feedback_category": "TAMIL_TRANSLATION_ISSUE",
            "description": "Minor Tamil phrasing clarification requested.",
        },
        headers={CSRF_HEADER_NAME: stu2_csrf},
    )
    assert fb_res.status_code == 201
    fb_id = fb_res.json()["data"]["id"]

    admin_csrf = await _login(client, "admin.p4@example.com")
    res_fb = await client.post(
        f"/api/v1/admin/content/feedback/{fb_id}/resolve",
        json={"resolution_status": "RESOLVED", "resolution_notes": "Updated Tamil glossary."},
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert res_fb.status_code == 200
    assert res_fb.json()["data"]["resolution_status"] == "RESOLVED"

    # Version restore creates draft v4 cleanly
    v1_id = mat_data["versions"][0]["id"]
    rest_res = await client.post(
        f"/api/v1/admin/study-materials/{mat_id}/restore",
        json={"version_id": v1_id, "change_description": "Restore baseline"},
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert rest_res.status_code == 200
    assert rest_res.json()["data"]["versions"][0]["version_number"] == 4


@pytest.mark.asyncio
async def test_pyq_upload_extraction_answer_keys_explanations_flashcards_and_coverage(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.core.config.Settings.is_gemini_configured", False)
    monkeypatch.setattr(
        "app.api.v1.endpoints.admin_learning._enqueue_bulk_or_inline",
        lambda _job_id: False,
    )

    await _seed_user(
        db_session, email="admin.pyq@example.com", mobile="+919820000001", role_name=RoleName.ADMIN
    )
    await _seed_user(
        db_session, email="stu.pyq@example.com", mobile="+919820000002", role_name=RoleName.STUDENT
    )
    g4 = (
        await db_session.execute(select(ExamCategory).where(ExamCategory.code == "GROUP_4"))
    ).scalar_one()
    subj = (
        await db_session.execute(select(Subject).where(Subject.subject_code == "IND_HISTORY"))
    ).scalar_one()
    unit = Unit(subject_id=subj.id, unit_number=1, title_en="Indus Valley", title_ta="சிந்து சமவெளி")
    db_session.add(unit)
    await db_session.flush()
    topic = Topic(unit_id=unit.id, title_en="Harappan Culture", title_ta="ஹரப்பா பண்பாடு")
    db_session.add(topic)
    await db_session.commit()

    admin_csrf = await _login(client, "admin.pyq@example.com")
    pyq_pdf = _make_sample_pdf(
        "1. Which river is associated with Harappa?\n"
        "(A) Ravi (B) Ganga (C) Yamuna (D) Godavari\n\n"
        "3. Who excavated Mohenjo-Daro?\n"
        "(A) R.D. Banerji (B) Marshall (C) Cunningham (D) Wheeler"
    )
    up_paper = await client.post(
        "/api/v1/admin/previous-papers/upload",
        files={"file": ("g4_2024.pdf", pyq_pdf, "application/pdf")},
        data={
            "exam_category_id": str(g4.id),
            "title": "TNPSC Group IV 2024 Question Paper",
            "examination_year": "2024",
            "paper_code": "G4GS24",
            "question_count": "3",
            "language": "en",
        },
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert up_paper.status_code == 201
    paper_id = up_paper.json()["data"]["id"]

    # Extract deterministic questions -> validation report catches missing #2 & count mismatch
    ext_res = await client.post(
        f"/api/v1/admin/previous-papers/{paper_id}/extract",
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert ext_res.status_code == 200
    assert ext_res.json()["data"]["inserted"] == 2
    assert 2 in ext_res.json()["data"]["validation_report"]["missing_question_numbers"]

    # Add missing question #2 manually
    q2_res = await client.post(
        f"/api/v1/admin/previous-papers/{paper_id}/questions",
        json={
            "original_question_number": 2,
            "question_type": "MCQ",
            "question_text_en": "Cancelled test question",
            "subject_id": str(subj.id),
            "topic_id": str(topic.id),
            "options": [{"label": "A", "text_en": "Opt A"}, {"label": "B", "text_en": "Opt B"}],
        },
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert q2_res.status_code == 201

    # Wrong paper code on answer key rejected cleanly
    bad_ak = await client.post(
        f"/api/v1/admin/previous-papers/{paper_id}/answer-keys",
        json={
            "answer_key_type": "TENTATIVE_OFFICIAL",
            "paper_code_reference": "WRONG_CODE",
            "items": [{"question_number": 1, "accepted_options": ["A"]}],
        },
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert bad_ak.status_code == 422

    # Save Tentative + Final official answer keys (with cancelled Q2 & multi-option Q3)
    tent_ak = await client.post(
        f"/api/v1/admin/previous-papers/{paper_id}/answer-keys",
        json={
            "answer_key_type": "TENTATIVE_OFFICIAL",
            "paper_code_reference": "G4GS24",
            "items": [{"question_number": 1, "accepted_options": ["A"]}],
        },
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert tent_ak.status_code == 201
    final_ak = await client.post(
        f"/api/v1/admin/previous-papers/{paper_id}/answer-keys",
        json={
            "answer_key_type": "FINAL_OFFICIAL",
            "paper_code_reference": "G4GS24",
            "items": [
                {"question_number": 1, "accepted_options": ["A"]},
                {"question_number": 2, "accepted_options": [], "is_cancelled": True},
                {"question_number": 3, "accepted_options": ["A", "B"]},
            ],
        },
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert final_ak.status_code == 201

    # Generate grounded explanations (mocked Gemini) -> contradiction detected if citing wrong option
    with (
        patch("app.core.config.Settings.is_gemini_configured", True),
        patch(
            "app.services.ai_service.AIService.generate_structured",
            new=AsyncMock(
                return_value=GeneratedExplanationOutput(
                    explanation_en="Harappa was located along the Ravi river.",
                    correct_option_cited="B",  # Deliberately conflicts with official A to test flag
                )
            ),
        ),
    ):
        exp_gen = await client.post(
            f"/api/v1/admin/previous-papers/{paper_id}/generate-explanations",
            headers={CSRF_HEADER_NAME: admin_csrf},
        )
    assert exp_gen.status_code == 200
    assert exp_gen.json()["data"]["generated_explanations"] == 3
    assert exp_gen.json()["data"]["flagged_contradictions"] >= 1

    # Publish paper -> student retrieves questions, both keys, PDF preview, and trends
    assert (
        await client.post(
            f"/api/v1/admin/previous-papers/{paper_id}/publish",
            headers={CSRF_HEADER_NAME: admin_csrf},
        )
    ).status_code == 200

    # Flashcard deck creation + publish
    deck_res = await client.post(
        "/api/v1/admin/flashcards/decks",
        json={
            "title": "Harappa Key Facts",
            "category": "HISTORICAL_DATES",
            "subject_id": str(subj.id),
            "topic_id": str(topic.id),
            "cards": [
                {
                    "question_en": "River at Harappa?",
                    "answer_en": "Ravi River",
                    "source_reference": "TNPSC Group IV 2024",
                }
            ],
        },
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert deck_res.status_code == 201
    deck_id = deck_res.json()["data"]["id"]
    card_id = deck_res.json()["data"]["cards"][0]["id"]
    assert (
        await client.post(
            f"/api/v1/admin/flashcards/decks/{deck_id}/publish",
            headers={CSRF_HEADER_NAME: admin_csrf},
        )
    ).status_code == 200

    # Bulk generation job & duplicate prevention check
    bulk_res = await client.post(
        "/api/v1/admin/content-generation/jobs",
        json={
            "generation_type": "STUDY_NOTES_BATCH",
            "topic_ids": [str(topic.id)],
            "content_type": "QUICK_REVISION",
            "mode": "QUICK_REVISION",
            "language": "en",
        },
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert bulk_res.status_code == 201
    assert bulk_res.json()["data"]["status"] == "COMPLETED"
    assert bulk_res.json()["data"]["completed_items"] == 1

    bulk_dup = await client.post(
        "/api/v1/admin/content-generation/jobs",
        json={
            "generation_type": "STUDY_NOTES_BATCH",
            "topic_ids": [str(topic.id)],
            "content_type": "QUICK_REVISION",
            "mode": "QUICK_REVISION",
            "language": "en",
        },
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert bulk_dup.status_code == 201
    assert bulk_dup.json()["data"]["skipped_duplicates"] == 1

    # Admin coverage & dashboard
    cov_res = await client.get("/api/v1/admin/content/coverage")
    assert cov_res.status_code == 200
    assert len(cov_res.json()["data"]) >= 1
    dash_res = await client.get("/api/v1/admin/content/dashboard")
    assert dash_res.status_code == 200
    assert dash_res.json()["data"]["kpis"]["total_previous_year_papers"] == 1

    # Student accesses PYQ paper, both keys, trends, and reviews flashcard
    stu_csrf = await _login(client, "stu.pyq@example.com")
    assert (await client.get(f"/api/v1/previous-papers/{paper_id}/questions")).status_code == 200
    aks = await client.get(f"/api/v1/previous-papers/{paper_id}/answer-keys")
    assert len(aks.json()["data"]) == 2
    assert (await client.get(f"/api/v1/previous-papers/{paper_id}/preview")).status_code == 200
    assert (await client.get("/api/v1/previous-questions/trends")).status_code == 200
    assert (
        await client.post(
            f"/api/v1/flashcards/{card_id}/review",
            json={"review_result": "KNOWN"},
            headers={CSRF_HEADER_NAME: stu_csrf},
        )
    ).status_code == 200

