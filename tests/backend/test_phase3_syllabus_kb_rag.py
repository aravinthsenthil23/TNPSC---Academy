"""Phase 3 tests: Exam catalog, syllabus versioning, document ingestion, OCR, RAG, and security."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch
import uuid

import fitz  # PyMuPDF
from httpx import AsyncClient
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cookies import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from app.core.security import hash_password
from app.models.knowledge import (
    DocumentChunk,
    DocumentEmbedding,
    DocumentPage,
    DocumentVersion,
    IngestionJob,
    SourceDocument,
)
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.syllabus import ExamCategory, ExamPost
from app.models.user import AccountStatus, User
from app.services.ai_service import ClassifiedDocumentOutput, ExtractedSyllabusOutput
from app.services.document_extraction_service import (
    ExtractedPageData,
    chunk_extracted_pages,
    detect_tamil_or_english,
)


async def _seed_user(
    db_session: AsyncSession,
    *,
    email: str,
    mobile: str,
    role_name: RoleName,
    status: AccountStatus = AccountStatus.APPROVED,
    verified: bool = True,
) -> User:
    role = (await db_session.execute(select(Role).where(Role.name == role_name.value))).scalar_one()
    user = User(
        application_reference=f"TNPSC-2026-{uuid.uuid4().hex[:6].upper()}",
        full_name=f"{role_name.value} Tester",
        email=email,
        mobile_number=mobile,
        password_hash=hash_password("TestPass@123"),
        account_status=status.value,
        is_email_verified=verified,
        email_verified_at=datetime.now(timezone.utc) if verified else None,
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(UserRoleAssignment(user_id=user.id, role_id=role.id))
    await db_session.commit()
    return user


async def _login(client: AsyncClient, identifier: str) -> str:
    res = await client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": "TestPass@123"},
    )
    assert res.status_code == 200
    return str(res.cookies[CSRF_COOKIE_NAME])


def _make_sample_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.mark.asyncio
async def test_exam_catalog_vao_classification_and_syllabus_version_protection(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _seed_user(
        db_session, email="admin.syl@example.com", mobile="+919800000001", role_name=RoleName.ADMIN
    )
    await _seed_user(
        db_session, email="stu.syl@example.com", mobile="+919800000002", role_name=RoleName.STUDENT
    )
    await _seed_user(
        db_session,
        email="pend.syl@example.com",
        mobile="+919800000003",
        role_name=RoleName.STUDENT,
        status=AccountStatus.PENDING_APPROVAL,
    )

    # Pending student blocked from student exam/knowledge APIs
    await _login(client, "pend.syl@example.com")
    assert (await client.get("/api/v1/exams")).status_code == 403

    # Verify VAO is mapped as a post under Group IV
    g4 = (
        await db_session.execute(select(ExamCategory).where(ExamCategory.code == "GROUP_4"))
    ).scalar_one()
    vao = (
        await db_session.execute(
            select(ExamPost).where(ExamPost.exam_category_id == g4.id)
        )
    ).scalars().first()
    assert vao is not None and "VAO" in vao.post_name_en

    # Admin creates v1 syllabus, stages, paper, unit, topic, mapping, and publishes
    csrf = await _login(client, "admin.syl@example.com")
    headers = {CSRF_HEADER_NAME: csrf}

    v1 = (
        await client.post(
            "/api/v1/admin/syllabus/versions",
            json={
                "exam_category_id": str(g4.id),
                "version_number": "2024.1",
                "title_en": "Group IV Official Syllabus 2024",
                "title_ta": "குரூப் IV அதிகாரப்பூர்வ பாடத்திட்டம் 2024",
                "applicable_year": 2024,
            },
            headers=headers,
        )
    ).json()["data"]

    stage = (
        await client.post(
            f"/api/v1/admin/syllabus/versions/{v1['id']}/stages",
            json={
                "stage_type": "PRELIMINARY",
                "name_en": "Single Stage Written Examination",
                "name_ta": "ஒற்றை நிலை எழுத்துத் தேர்வு",
                "stage_order": 1,
            },
            headers=headers,
        )
    ).json()["data"]

    paper = (
        await client.post(
            f"/api/v1/admin/syllabus/stages/{stage['id']}/papers",
            json={
                "paper_code": "G4-P1",
                "paper_name_en": "General Tamil & General Studies",
                "paper_name_ta": "பொதுத் தமிழ் மற்றும் பொது அறிவு",
                "paper_type": "OBJECTIVE",
                "question_count": 200,
                "total_marks": 300,
                "duration_minutes": 180,
                "qualifying_marks": 90,
            },
            headers=headers,
        )
    ).json()["data"]
    assert paper["question_count"] == 200

    subjects = (await client.get("/api/v1/admin/subjects")).json()["data"]
    polity = next(s for s in subjects if s["subject_code"] == "IND_POLITY")
    unit = (
        await client.post(
            f"/api/v1/admin/subjects/{polity['id']}/units",
            json={
                "unit_number": 5,
                "title_en": "Indian Polity",
                "title_ta": "இந்திய ஆட்சியியல்",
            },
            headers=headers,
        )
    ).json()["data"]
    topic = (
        await client.post(
            f"/api/v1/admin/units/{unit['id']}/topics",
            json={
                "title_en": "Constitution of India & Fundamental Rights",
                "title_ta": "இந்திய அரசியலமைப்பு மற்றும் அடிப்படை உரிமைகள்",
            },
            headers=headers,
        )
    ).json()["data"]

    await client.post(
        f"/api/v1/admin/syllabus/versions/{v1['id']}/mappings",
        json={
            "exam_paper_id": paper["id"],
            "subject_id": polity["id"],
            "unit_id": unit["id"],
            "topic_id": topic["id"],
            "indicative_question_count": 15,
        },
        headers=headers,
    )

    pub_res = await client.post(
        f"/api/v1/admin/syllabus/versions/{v1['id']}/publish", headers=headers
    )
    assert pub_res.status_code == 200
    assert pub_res.json()["data"]["status"] == "PUBLISHED"

    # Attempting to silently mutate published version must return 409 Conflict
    mut_res = await client.patch(
        f"/api/v1/admin/syllabus/versions/{v1['id']}",
        json={"title_en": "Tampered"},
        headers=headers,
    )
    assert mut_res.status_code == 409

    # Create v2 and compare versions
    v2 = (
        await client.post(
            "/api/v1/admin/syllabus/versions",
            json={
                "exam_category_id": str(g4.id),
                "version_number": "2026.1",
                "title_en": "Group IV Revised Syllabus 2026",
                "title_ta": "குரூப் IV திருத்தப்பட்ட பாடத்திட்டம் 2026",
                "applicable_year": 2026,
                "supersedes_version_id": v1["id"],
            },
            headers=headers,
        )
    ).json()["data"]

    cmp_res = await client.get(
        f"/api/v1/admin/syllabus/versions/compare?base_version_id={v1['id']}&target_version_id={v2['id']}"
    )
    assert cmp_res.status_code == 200
    assert len(cmp_res.json()["data"]["removed"]) == 1

    # Approved student can browse published syllabus & pattern
    await _login(client, "stu.syl@example.com")
    stu_syl = await client.get(f"/api/v1/exams/{g4.id}/syllabus")
    assert stu_syl.status_code == 200
    assert len(stu_syl.json()["data"]["subjects"]) == 1


@pytest.mark.asyncio
async def test_document_upload_validation_ingestion_ocr_and_hybrid_rag_security(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.api.v1.endpoints.admin_knowledge._enqueue_ingestion_or_inline",
        lambda _job_id: False,
    )
    monkeypatch.setattr("app.core.config.Settings.is_gemini_configured", False)
    await _seed_user(
        db_session, email="admin.kb@example.com", mobile="+919800000011", role_name=RoleName.ADMIN
    )
    await _seed_user(
        db_session,
        email="cm.kb@example.com",
        mobile="+919800000012",
        role_name=RoleName.CONTENT_MANAGER,
    )
    await _seed_user(
        db_session, email="stu.kb@example.com", mobile="+919800000013", role_name=RoleName.STUDENT
    )

    # Student cannot upload documents
    stu_csrf = await _login(client, "stu.kb@example.com")
    unauth_upload = await client.post(
        "/api/v1/admin/knowledge/documents/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        data={"title": "Unauthorized"},
        headers={CSRF_HEADER_NAME: stu_csrf},
    )
    assert unauth_upload.status_code == 403

    # Content manager uploads invalid file signature (spoofed .pdf) -> rejected 422
    cm_csrf = await _login(client, "cm.kb@example.com")
    bad_pdf = await client.post(
        "/api/v1/admin/knowledge/documents/upload",
        files={"file": ("fake.pdf", b"not-a-pdf-header", "application/pdf")},
        data={"title": "Spoofed PDF"},
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert bad_pdf.status_code == 422

    # SSRF unsafe URL import blocked
    ssrf_res = await client.post(
        "/api/v1/admin/knowledge/documents/import-url",
        json={"url": "http://169.254.169.254/latest/meta-data", "title": "Metadata Attack"},
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert ssrf_res.status_code == 422

    # Valid PDF upload + mocked Gemini structured classification & embeddings
    g1 = (
        await db_session.execute(select(ExamCategory).where(ExamCategory.code == "GROUP_1"))
    ).scalar_one()
    pdf_bytes = _make_sample_pdf(
        "Unit V: Indian Polity - Fundamental Rights (Articles 12 to 35) and Directive Principles.\n\n"
        "The Preamble of the Indian Constitution declares India a Sovereign Socialist Secular Democratic Republic."
    )

    with (
        patch("app.core.config.Settings.is_gemini_configured", True),
        patch(
            "app.services.ai_service.AIService.generate_structured",
            new=AsyncMock(
                side_effect=[
                    ClassifiedDocumentOutput(
                        examination_code="GROUP_1",
                        document_type="OFFICIAL_SYLLABUS",
                        examination_year=2025,
                        language="en",
                        uncertain=False,
                    ),
                    ExtractedSyllabusOutput(
                        examination_name="TNPSC Group I",
                        subject="Indian Polity",
                        units=[],
                    ),
                ]
            ),
        ),
        patch(
            "app.services.ai_service.AIService.embed_texts",
            new=AsyncMock(return_value=[[0.1] * 768]),
        ),
    ):
        up_res = await client.post(
            "/api/v1/admin/knowledge/documents/upload",
            files={"file": ("group1_polity.pdf", pdf_bytes, "application/pdf")},
            data={
                "title": "Group I Indian Polity Syllabus",
                "document_type": "OFFICIAL_SYLLABUS",
                "source_authority": "OFFICIAL_TNPSC",
                "exam_category_id": str(g1.id),
                "examination_year": "2025",
                "process_immediately": "true",
            },
            headers={CSRF_HEADER_NAME: cm_csrf},
        )
    assert up_res.status_code == 201
    doc_id = up_res.json()["data"]["document"]["id"]
    job_id = up_res.json()["data"]["job"]["id"]
    assert up_res.json()["data"]["job"]["status"] == "READY_FOR_REVIEW"
    assert up_res.json()["data"]["job"]["generated_chunks"] >= 1
    assert up_res.json()["data"]["job"]["generated_embeddings"] >= 1

    # Duplicate checksum upload blocked
    dup_res = await client.post(
        "/api/v1/admin/knowledge/documents/upload",
        files={"file": ("dup.pdf", pdf_bytes, "application/pdf")},
        data={"title": "Duplicate PDF", "document_type": "OFFICIAL_SYLLABUS"},
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert dup_res.status_code == 409

    # Content Manager can approve/review, but CANNOT publish official documents (requires ADMIN/MANAGE_EXAMS)
    app_res = await client.post(
        f"/api/v1/admin/knowledge/documents/{doc_id}/approve",
        json={"notes": "Verified page text"},
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert app_res.status_code == 200
    assert (
        await client.post(
            f"/api/v1/admin/knowledge/documents/{doc_id}/publish",
            headers={CSRF_HEADER_NAME: cm_csrf},
        )
    ).status_code == 403

    # Upload Tamil UTF-8 markdown document to verify Tamil search & Unicode preservation
    tamil_md = (
        "# அலகு VIII: தமிழக வரலாறு மற்றும் பண்பாடு\n\n"
        "சங்க இலக்கியம், திருக்குறள் மற்றும் தமிழகத்தின் சமூக சீர்திருத்த இயக்கங்கள்."
    ).encode("utf-8")
    ta_res = await client.post(
        "/api/v1/admin/knowledge/documents/upload",
        files={"file": ("unit8_tamil.md", tamil_md, "text/markdown")},
        data={
            "title": "தமிழக வரலாறு (அலகு VIII)",
            "document_type": "OFFICIAL_SYLLABUS",
            "original_language": "ta",
            "process_immediately": "true",
        },
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert ta_res.status_code == 201
    ta_doc_id = ta_res.json()["data"]["document"]["id"]
    assert detect_tamil_or_english(tamil_md.decode("utf-8")) == "ta"

    # Unpublished docs MUST NOT appear in student knowledge search
    stu_csrf = await _login(client, "stu.kb@example.com")
    pre_pub_search = await client.post(
        "/api/v1/knowledge/search",
        json={"query": "Fundamental Rights"},
        headers={CSRF_HEADER_NAME: stu_csrf},
    )
    assert pre_pub_search.status_code == 200
    assert pre_pub_search.json()["data"]["result_count"] == 0

    # Admin publishes both documents
    admin_csrf = await _login(client, "admin.kb@example.com")
    pub1 = await client.post(
        f"/api/v1/admin/knowledge/documents/{doc_id}/publish",
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert pub1.status_code == 200
    pub2 = await client.post(
        f"/api/v1/admin/knowledge/documents/{ta_doc_id}/publish",
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert pub2.status_code == 200

    # Student search now returns English & Tamil results with citations and page numbers
    stu_csrf = await _login(client, "stu.kb@example.com")
    en_search = await client.post(
        "/api/v1/knowledge/search",
        json={"query": "Fundamental Rights", "mode": "keyword"},
        headers={CSRF_HEADER_NAME: stu_csrf},
    )
    assert en_search.status_code == 200
    assert en_search.json()["data"]["result_count"] == 1
    assert en_search.json()["data"]["results"][0]["page_number"] == 1

    ta_search = await client.post(
        "/api/v1/knowledge/search",
        json={"query": "திருக்குறள்", "language": "ta", "mode": "keyword"},
        headers={CSRF_HEADER_NAME: stu_csrf},
    )
    assert ta_search.status_code == 200
    assert ta_search.json()["data"]["result_count"] == 1

    # RAG evaluation computes Recall@K and MRR
    admin_csrf = await _login(client, "admin.kb@example.com")
    await client.post(
        "/api/v1/admin/knowledge/eval/cases",
        json={
            "question": "Fundamental Rights",
            "language": "en",
            "expected_document_id": doc_id,
        },
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    eval_res = await client.get("/api/v1/admin/knowledge/eval?k=5")
    assert eval_res.status_code == 200
    assert eval_res.json()["data"]["recall_at_k"] == 1.0
    assert eval_res.json()["data"]["mrr"] == 1.0

    # Archiving disables embeddings & excludes document from student search
    arch_res = await client.post(
        f"/api/v1/admin/knowledge/documents/{doc_id}/archive",
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert arch_res.status_code == 200
    active_embs = (
        await db_session.execute(
            select(DocumentEmbedding)
            .join(DocumentChunk, DocumentEmbedding.chunk_id == DocumentChunk.id)
            .join(DocumentVersion, DocumentChunk.document_version_id == DocumentVersion.id)
            .where(
                DocumentVersion.document_id == uuid.UUID(doc_id),
                DocumentEmbedding.is_active.is_(True),
            )
        )
    ).scalars().all()
    assert len(active_embs) == 0

    # Idempotent retry does not duplicate pages or chunks
    retry_res = await client.post(
        f"/api/v1/admin/knowledge/jobs/{job_id}/retry",
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert retry_res.status_code == 200
    doc_row = (
        await db_session.execute(select(SourceDocument).where(SourceDocument.id == uuid.UUID(doc_id)))
    ).scalar_one()
    pages = (
        await db_session.execute(
            select(DocumentPage).where(
                DocumentPage.document_version_id == uuid.UUID(retry_res.json()["data"]["document_version_id"])
            )
        )
    ).scalars().all()
    chunks = (
        await db_session.execute(
            select(DocumentChunk).where(
                DocumentChunk.document_version_id == uuid.UUID(retry_res.json()["data"]["document_version_id"])
            )
        )
    ).scalars().all()
    assert doc_row is not None
    assert len(pages) == 1
    assert len(chunks) >= 1

    # Admin knowledge dashboard returns real DB metrics
    kb_dash = await client.get("/api/v1/admin/knowledge/dashboard")
    assert kb_dash.status_code == 200
    assert kb_dash.json()["data"]["kpis"]["total_source_documents"] == 2


def test_chunking_and_low_confidence_ocr_flag_behavior() -> None:
    pages = [
        ExtractedPageData(
            page_number=1,
            text="Unit I: General Science\n\n" + ("Physics mechanics thermodynamics optics. " * 60),
            extraction_method="TESSERACT_OCR",
            ocr_confidence=42.5,
            low_confidence_flag=True,
            has_tables=False,
            has_images=True,
        )
    ]
    chunks = chunk_extracted_pages(pages, target_tokens=120, overlap_tokens=20)
    assert len(chunks) >= 2
    assert chunks[0].start_page == 1
    assert chunks[0].section_title == "Unit I: General Science"
