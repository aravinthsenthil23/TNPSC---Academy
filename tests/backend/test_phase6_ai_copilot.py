"""Phase 6 Integration Tests: Gemini AI Copilot, Memory, Attachments, Math, Quiz, Exam Guard & Admin AI."""

from datetime import datetime, timedelta, timezone
import uuid

from httpx import AsyncClient
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cookies import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from app.core.security import hash_password
from app.models.knowledge import (
    ContentReviewStatus,
    DocumentChunk,
    DocumentVersion,
    KnowledgeSource,
    ProcessingStatus,
    SourceAuthority,
    SourceDocument,
)
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.syllabus import Subject
from app.models.user import AccountStatus, User
from app.services.ai_service import AIService
from app.services.math_solver_service import MathSolverService, safe_evaluate_arithmetic


async def _create_user(
    session: AsyncSession,
    *,
    email: str,
    mobile: str,
    role_name: RoleName,
    ref: str,
) -> User:
    u = User(
        application_reference=ref,
        full_name=f"Test {role_name.value}",
        email=email,
        mobile_number=mobile,
        password_hash=hash_password("StrongPass@123"),
        account_status=AccountStatus.APPROVED.value,
        is_email_verified=True,
    )
    session.add(u)
    await session.flush()
    role = (await session.execute(select(Role).where(Role.name == role_name.value))).scalar_one()
    session.add(UserRoleAssignment(user_id=u.id, role_id=role.id))
    await session.commit()
    return u


async def _login(client: AsyncClient, identifier: str) -> str:
    res = await client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": "StrongPass@123"},
    )
    assert res.status_code == 200, res.text
    return res.cookies[CSRF_COOKIE_NAME]


@pytest.mark.asyncio
async def test_phase6_math_solver_security_and_determinism() -> None:
    assert float(safe_evaluate_arithmetic("(15 + 25) * 2 / 4")) == 20.0
    assert MathSolverService.solve_percentage(whole=200, pct=15)["result"] == 30.0
    assert MathSolverService.solve_simple_interest(1000, 5, 2)["simple_interest"] == 100.0
    assert MathSolverService.solve_time_and_work([10, 15])["combined_days"] == 6.0
    with pytest.raises(ValueError):
        safe_evaluate_arithmetic("__import__('os').system('echo pwned')")


@pytest.mark.asyncio
async def test_phase6_copilot_lifecycle_rag_isolation_exam_guard_and_admin_ai(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Seed users
    admin = await _create_user(
        db_session,
        email="p6.admin@example.com",
        mobile="+919860000001",
        role_name=RoleName.SUPER_ADMIN,
        ref="TNPSC-P6-ADM",
    )
    student_a = await _create_user(
        db_session,
        email="p6.studenta@example.com",
        mobile="+919860000002",
        role_name=RoleName.STUDENT,
        ref="TNPSC-P6-STA",
    )
    student_b = await _create_user(
        db_session,
        email="p6.studentb@example.com",
        mobile="+919860000003",
        role_name=RoleName.STUDENT,
        ref="TNPSC-P6-STB",
    )

    # Seed published vs draft KB document for RAG citation gating
    src = KnowledgeSource(
        source_name="TNPSC Official Portal",
        source_url="https://www.tnpsc.gov.in",
        allowed_domain="www.tnpsc.gov.in",
        source_authority=SourceAuthority.OFFICIAL_TNPSC.value,
    )
    db_session.add(src)
    await db_session.flush()

    pub_doc = SourceDocument(
        source_id=src.id,
        title="Indian Constitution Fundamental Rights Notes",
        source_url="https://www.tnpsc.gov.in/constitution.pdf",
        source_authority=SourceAuthority.OFFICIAL_TNPSC.value,
        document_type="SYLLABUS",
        original_language="en",
        checksum=uuid.uuid4().hex,
        mime_type="application/pdf",
        file_size=1024,
        storage_path="kb/pub.pdf",
        processing_status=ProcessingStatus.PUBLISHED.value,
        verification_status=ContentReviewStatus.VERIFIED.value,
        publication_status=ContentReviewStatus.PUBLISHED.value,
    )
    draft_doc = SourceDocument(
        source_id=src.id,
        title="SECRET DRAFT UNPUBLISHED DOC",
        source_url="https://www.tnpsc.gov.in/draft.pdf",
        source_authority=SourceAuthority.OFFICIAL_TNPSC.value,
        document_type="SYLLABUS",
        original_language="en",
        checksum=uuid.uuid4().hex,
        mime_type="application/pdf",
        file_size=1024,
        storage_path="kb/draft.pdf",
        processing_status=ProcessingStatus.READY_FOR_REVIEW.value,
        verification_status=ContentReviewStatus.PENDING_REVIEW.value,
        publication_status=ContentReviewStatus.DRAFT.value,
    )
    db_session.add_all([pub_doc, draft_doc])
    await db_session.flush()

    pub_ver = DocumentVersion(
        document_id=pub_doc.id,
        version_number=1,
        storage_path="kb/pub.pdf",
        checksum=uuid.uuid4().hex,
    )
    draft_ver = DocumentVersion(
        document_id=draft_doc.id,
        version_number=1,
        storage_path="kb/draft.pdf",
        checksum=uuid.uuid4().hex,
    )
    db_session.add_all([pub_ver, draft_ver])
    await db_session.flush()

    db_session.add_all(
        [
            DocumentChunk(
                document_version_id=pub_ver.id,
                chunk_index=0,
                start_page=4,
                end_page=4,
                language="en",
                content="Article 14 to 18 of the Indian Constitution guarantee Right to Equality.",
                token_count=15,
                content_checksum=uuid.uuid4().hex,
            ),
            DocumentChunk(
                document_version_id=draft_ver.id,
                chunk_index=0,
                start_page=1,
                end_page=1,
                language="en",
                content="Unpublished secret draft fundamental rights leak.",
                token_count=10,
                content_checksum=uuid.uuid4().hex,
            ),
        ]
    )
    await db_session.commit()

    # Mock Gemini calls so standard automated test runs deterministically without external quota
    async def _fake_generate_text(self, prompt: str, **kwargs) -> str:
        await self._log_usage(
            operation_type=kwargs.get("operation_type", "COPILOT_TEST"),
            model_name=kwargs.get("model_override") or self.settings.GEMINI_MODEL,
            input_tokens=120,
            output_tokens=60,
            request_status="SUCCESS",
            latency_ms=42.0,
            user_id=kwargs.get("user_id"),
            conversation_id=kwargs.get("conversation_id"),
            request_id=kwargs.get("request_id"),
        )
        return "Articles 14-18 guarantee Right to Equality [1]. Final Answer verified."

    async def _fake_stream(self, **kwargs):
        await self._log_usage(
            operation_type="COPILOT_STREAM",
            model_name=kwargs["model_name"],
            input_tokens=100,
            output_tokens=40,
            request_status="SUCCESS",
            latency_ms=35.0,
            first_token_latency_ms=12.0,
            user_id=kwargs["user_id"],
            conversation_id=kwargs["conversation_id"],
            request_id=kwargs["request_id"],
        )
        yield {"type": "text_delta", "delta": "Right to Equality "}
        yield {"type": "text_delta", "delta": "is covered under Articles 14-18 [1]."}
        yield {
            "type": "usage",
            "model_name": kwargs["model_name"],
            "input_tokens": 100,
            "output_tokens": 40,
            "latency_ms": 35.0,
            "first_token_latency_ms": 12.0,
        }

    async def _fake_embed(self, texts: list[str], **kwargs) -> list[list[float]]:
        return [[0.1] * 768 for _ in texts]

    monkeypatch.setattr(AIService, "generate_text", _fake_generate_text)
    monkeypatch.setattr(AIService, "stream_copilot_response", _fake_stream)
    monkeypatch.setattr(AIService, "embed_texts", _fake_embed)

    # 1. Student A logs in & checks modes/suggestions/usage
    csrf_a = await _login(client, student_a.email)
    modes_res = await client.get("/api/v1/copilot/modes")
    assert modes_res.status_code == 200
    assert any(m["id"] == "TNPSC_TUTOR" for m in modes_res.json()["modes"])

    # 2. Chat with RAG citation verification (published doc cited, draft excluded)
    chat_res = await client.post(
        "/api/v1/copilot/chat",
        headers={CSRF_HEADER_NAME: csrf_a},
        json={
            "message": "Explain fundamental rights Right to Equality in Indian Constitution",
            "selected_mode": "TNPSC_TUTOR",
            "preferred_language": "en",
        },
    )
    assert chat_res.status_code == 200, chat_res.text
    chat_data = chat_res.json()
    conv_id = chat_data["conversation_id"]
    asst_msg_id = chat_data["assistant_message"]["id"]
    src_titles = [s["source_title"] for s in chat_data["assistant_message"]["sources"]]
    assert "Indian Constitution Fundamental Rights Notes" in src_titles
    assert "SECRET DRAFT UNPUBLISHED DOC" not in src_titles

    # 3. SSE Streaming endpoint
    stream_res = await client.post(
        "/api/v1/copilot/chat/stream",
        headers={CSRF_HEADER_NAME: csrf_a},
        json={"message": "Explain the second one in Tamil", "conversation_id": conv_id},
    )
    assert stream_res.status_code == 200
    assert "event: text_delta" in stream_res.text
    assert "event: completed" in stream_res.text

    # 4. Message actions: regenerate, branch, feedback, save-note, bookmark
    regen_res = await client.post(
        f"/api/v1/copilot/messages/{asst_msg_id}/regenerate",
        headers={CSRF_HEADER_NAME: csrf_a},
    )
    assert regen_res.status_code == 200

    branch_res = await client.post(
        f"/api/v1/copilot/messages/{asst_msg_id}/branch",
        headers={CSRF_HEADER_NAME: csrf_a},
        json={},
    )
    assert branch_res.status_code == 200

    fb_res = await client.post(
        f"/api/v1/copilot/messages/{asst_msg_id}/feedback",
        headers={CSRF_HEADER_NAME: csrf_a},
        json={"feedback_type": "HELPFUL"},
    )
    assert fb_res.status_code == 200

    note_res = await client.post(
        f"/api/v1/copilot/messages/{asst_msg_id}/save-note",
        headers={CSRF_HEADER_NAME: csrf_a},
        json={"title": "Polity Note"},
    )
    assert note_res.status_code == 200

    # 5. Private attachment upload & Student B cross-user isolation
    att_res = await client.post(
        "/api/v1/copilot/attachments/upload",
        headers={CSRF_HEADER_NAME: csrf_a},
        files={"file": ("study.txt", b"TNPSC Group IV Unit 8 Heritage notes", "text/plain")},
    )
    assert att_res.status_code == 201
    att_id = att_res.json()["id"]

    # Student memory CRUD
    mem_res = await client.post(
        "/api/v1/copilot/memory",
        headers={CSRF_HEADER_NAME: csrf_a},
        json={"memory_type": "STUDY_GOAL", "memory_value": "Crack Group IV 2026"},
    )
    assert mem_res.status_code == 201

    # Switch to Student B and verify strict isolation
    csrf_b = await _login(client, student_b.email)
    iso_conv = await client.get(f"/api/v1/copilot/conversations/{conv_id}")
    assert iso_conv.status_code == 404
    iso_att = await client.get(f"/api/v1/copilot/attachments/{att_id}")
    assert iso_att.status_code == 404

    # 6. Active formal exam restriction blocks Student A from Copilot
    csrf_adm = await _login(client, admin.email)
    subj = (await db_session.execute(select(Subject).limit(1))).scalar_one()
    q_res = await client.post(
        "/api/v1/admin/questions",
        headers={CSRF_HEADER_NAME: csrf_adm},
        json={
            "question_code": f"P6-EX-{uuid.uuid4().hex[:5]}",
            "subject_id": str(subj.id),
            "difficulty_level": "EASY",
            "question_type": "SINGLE_MCQ",
            "question_text_en": "Capital of Tamil Nadu?",
            "options": [
                {"option_label": "A", "option_text_en": "Chennai"},
                {"option_label": "B", "option_text_en": "Madurai"},
            ],
            "accepted_answers": ["A"],
        },
    )
    assert q_res.status_code == 201, q_res.text
    qid = q_res.json().get("data", q_res.json())["id"]
    rev_q = await client.post(
        f"/api/v1/admin/questions/{qid}/review",
        headers={CSRF_HEADER_NAME: csrf_adm},
        json={"decision": "APPROVE"},
    )
    assert rev_q.status_code == 200, rev_q.text
    pub_q = await client.post(
        f"/api/v1/admin/questions/{qid}/publish", headers={CSRF_HEADER_NAME: csrf_adm}
    )
    assert pub_q.status_code == 200, pub_q.text
    t_res = await client.post(
        "/api/v1/admin/tests",
        headers={CSRF_HEADER_NAME: csrf_adm},
        json={
            "title_en": "Formal Exam Restriction Test",
            "test_type": "TOPIC_TEST",
            "duration_minutes": 30,
            "question_ids": [qid],
        },
    )
    assert t_res.status_code == 201, t_res.text
    tid = t_res.json().get("data", t_res.json())["id"]
    await client.post(f"/api/v1/admin/tests/{tid}/publish", headers={CSRF_HEADER_NAME: csrf_adm})

    csrf_a = await _login(client, student_a.email)
    start_res = await client.post(f"/api/v1/tests/{tid}/start", headers={CSRF_HEADER_NAME: csrf_a})
    assert start_res.status_code in (200, 201), start_res.text
    attempt_id = start_res.json().get("data", start_res.json())["attempt_id"]

    blocked_res = await client.post(
        "/api/v1/copilot/chat",
        headers={CSRF_HEADER_NAME: csrf_a},
        json={"message": "Help me cheat on this test"},
    )
    assert blocked_res.status_code == 403

    # Submit exam -> Copilot restored + Analyze released result works!
    sub_res = await client.post(f"/api/v1/attempts/{attempt_id}/submit", headers={CSRF_HEADER_NAME: csrf_a})
    assert sub_res.status_code == 200, sub_res.text
    result_id = sub_res.json().get("data", sub_res.json())["result_id"]

    restored_res = await client.post(
        "/api/v1/copilot/chat",
        headers={CSRF_HEADER_NAME: csrf_a},
        json={"message": "Explain Article 14", "conversation_id": conv_id},
    )
    assert restored_res.status_code == 200

    analyze_res = await client.post(
        "/api/v1/copilot/analyze-result",
        headers={CSRF_HEADER_NAME: csrf_a},
        json={"result_id": result_id},
    )
    assert analyze_res.status_code == 200
    assert "deterministic_metrics" in analyze_res.json()

    # 7. Admin AI Dashboard, Settings & Prompt Registry
    csrf_adm = await _login(client, admin.email)
    dash_res = await client.get("/api/v1/admin/ai/dashboard")
    assert dash_res.status_code == 200
    assert dash_res.json()["kpis"]["total_requests"] >= 1

    prm_res = await client.post(
        "/api/v1/admin/ai/prompts",
        headers={CSRF_HEADER_NAME: csrf_adm},
        json={
            "prompt_key": "tnpsc_tutor",
            "prompt_name": "TNPSC Tutor v1",
            "prompt_content": "Be a strict TNPSC syllabus tutor.",
            "activate": True,
        },
    )
    assert prm_res.status_code == 201
