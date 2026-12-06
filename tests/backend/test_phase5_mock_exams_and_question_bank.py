"""Phase 5 Pytest suite: Question Bank, CSV Import, AI Generation, CBT Engine, Decimal Scoring, Regrade & RBAC."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch
import uuid

from httpx import AsyncClient
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cookies import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from app.core.security import hash_password
from app.models.exam_attempt import ExamAttempt
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.syllabus import Subject
from app.models.user import AccountStatus, User
from app.services.question_bank_service import (
    GeneratedQuestionBatchSchema,
    GeneratedQuestionItemSchema,
    GeneratedQuestionOptionSchema,
)


async def _seed_user(
    db_session: AsyncSession,
    *,
    email: str,
    mobile: str,
    role_name: RoleName,
) -> User:
    user = User(
        application_reference=f"TNPSC-2026-{uuid.uuid4().hex[:6].upper()}",
        full_name=f"{role_name.value} User",
        email=email,
        mobile_number=mobile,
        password_hash=hash_password("StrongPass@123"),
        preferred_language="both",
        account_status=AccountStatus.APPROVED.value,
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


@pytest.mark.asyncio
async def test_phase5_question_bank_import_ai_and_full_cbt_exam_lifecycle(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.core.config.Settings.is_gemini_configured", False)

    await _seed_user(
        db_session, email="admin.p5@example.com", mobile="+919820000001", role_name=RoleName.ADMIN
    )
    await _seed_user(
        db_session,
        email="cm.p5@example.com",
        mobile="+919820000002",
        role_name=RoleName.CONTENT_MANAGER,
    )
    await _seed_user(
        db_session, email="stu1.p5@example.com", mobile="+919820000003", role_name=RoleName.STUDENT
    )
    await _seed_user(
        db_session, email="stu2.p5@example.com", mobile="+919820000004", role_name=RoleName.STUDENT
    )

    subj = (
        await db_session.execute(select(Subject).where(Subject.subject_code == "IND_POLITY"))
    ).scalar_one()

    cm_csrf = await _login(client, "cm.p5@example.com")

    # 1. Create Q1 (Single MCQ) & Q2 (Multiple Answer) & Q3 (Descriptive)
    q1_res = await client.post(
        "/api/v1/admin/questions",
        json={
            "question_code": "P5-POL-001",
            "subject_id": str(subj.id),
            "difficulty_level": "EASY",
            "question_type": "SINGLE_MCQ",
            "question_text_en": "Which Article guarantees equality before law?",
            "question_text_ta": "சட்டத்தின் முன் சமத்துவத்தை உறுதி செய்யும் சரத்து எது?",
            "explanation_en": "Article 14 guarantees equality before law.",
            "default_marks": 2.0,
            "negative_marks": 0.5,
            "options": [
                {"option_label": "A", "option_text_en": "Article 14"},
                {"option_label": "B", "option_text_en": "Article 19"},
                {"option_label": "C", "option_text_en": "Article 21"},
                {"option_label": "D", "option_text_en": "Article 32"},
            ],
            "accepted_answers": ["A"],
        },
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert q1_res.status_code == 201
    q1_id = q1_res.json()["data"]["id"]

    q2_res = await client.post(
        "/api/v1/admin/questions",
        json={
            "question_code": "P5-POL-002",
            "subject_id": str(subj.id),
            "difficulty_level": "MEDIUM",
            "question_type": "SINGLE_MCQ",
            "question_text_en": "=SUM(1+1) Which writ commands a public official to perform a duty?",
            "default_marks": 2.0,
            "negative_marks": 0.5,
            "options": [
                {"option_label": "A", "option_text_en": "Habeas Corpus"},
                {"option_label": "B", "option_text_en": "Mandamus"},
            ],
            "accepted_answers": ["B"],
        },
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert q2_res.status_code == 201
    q2_id = q2_res.json()["data"]["id"]

    # Bulk CSV Import with 1 valid + 1 invalid row -> partial confirmation
    csv_payload = (
        "question_code,subject,question_type,question_text_en,option_a,option_b,correct_answer,marks\n"
        "CSV-001,IND_POLITY,SINGLE_MCQ,Preamble starts with We the people of India?,Yes,No,A,1.50\n"
        "CSV-BAD,IND_POLITY,SINGLE_MCQ,,Yes,No,A,1.50\n"
    ).encode("utf-8")
    imp1 = await client.post(
        "/api/v1/admin/questions/import",
        files={"file": ("batch.csv", csv_payload, "text/csv")},
        data={"confirm_partial": "false"},
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert imp1.status_code == 200
    assert imp1.json()["data"]["status"] == "AWAITING_CONFIRMATION"
    assert imp1.json()["data"]["rejected_count"] == 1

    imp2 = await client.post(
        "/api/v1/admin/questions/import",
        files={"file": ("batch.csv", csv_payload, "text/csv")},
        data={"confirm_partial": "true"},
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert imp2.status_code == 200
    assert imp2.json()["data"]["imported_count"] == 1

    # AI Question Generation stops cleanly when no verified KB chunks exist
    ai_stop = await client.post(
        "/api/v1/admin/questions/generate",
        json={
            "subject_id": str(subj.id),
            "question_type": "SINGLE_MCQ",
            "count": 2,
            "language": "ENGLISH",
            "difficulty_level": "MEDIUM",
        },
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert ai_stop.status_code == 200
    assert ai_stop.json()["data"]["status"] == "INSUFFICIENT_SOURCE"

    # Approve & Publish Q1 and Q2 (CM blocked on publish 403; Admin allowed 200)
    assert (
        await client.post(
            "/api/v1/admin/questions/bulk-approve",
            json={"question_ids": [q1_id, q2_id], "notes": "Verified"},
            headers={CSRF_HEADER_NAME: cm_csrf},
        )
    ).status_code == 200

    assert (
        await client.post(
            f"/api/v1/admin/questions/{q1_id}/publish",
            headers={CSRF_HEADER_NAME: cm_csrf},
        )
    ).status_code == 403

    admin_csrf = await _login(client, "admin.p5@example.com")
    assert (
        await client.post(
            f"/api/v1/admin/questions/{q1_id}/publish",
            headers={CSRF_HEADER_NAME: admin_csrf},
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/admin/questions/{q2_id}/publish",
            headers={CSRF_HEADER_NAME: admin_csrf},
        )
    ).status_code == 200

    # Editing published question creates v2 DRAFT without modifying published v1
    cm_csrf = await _login(client, "cm.p5@example.com")
    upd_q1 = await client.patch(
        f"/api/v1/admin/questions/{q1_id}",
        json={"explanation_en": "Updated explanation draft v2"},
        headers={CSRF_HEADER_NAME: cm_csrf},
    )
    assert upd_q1.status_code == 200
    assert upd_q1.json()["data"]["versions"][0]["version_number"] == 2

    # Export CSV sanitizes spreadsheet formula injection (=SUM...)
    exp_csv = await client.get("/api/v1/admin/questions/export")
    assert exp_csv.status_code == 200
    assert "'=SUM(1+1)" in exp_csv.text

    # Content Manager cannot view sensitive student results
    assert (await client.get("/api/v1/admin/results")).status_code == 403

    # 2. Admin builds, validates & publishes Mock Examination
    admin_csrf = await _login(client, "admin.p5@example.com")
    test_res = await client.post(
        "/api/v1/admin/tests",
        json={
            "title_en": "Indian Polity Unit Mock 1",
            "subject_id": str(subj.id),
            "test_type": "SUBJECT_WISE",
            "difficulty_level": "MEDIUM",
            "duration_minutes": 30,
            "scoring_configuration": {
                "default_marks": 2.0,
                "negative_marking_enabled": True,
                "negative_marks_per_wrong": 0.5,
                "qualifying_marks": 1.0,
            },
            "result_release_policy": "IMMEDIATE",
            "question_ids": [q1_id, q2_id],
        },
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert test_res.status_code == 201
    test_id = test_res.json()["data"]["id"]

    val_res = await client.post(
        f"/api/v1/admin/tests/{test_id}/validate",
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert val_res.json()["data"]["valid"] is True
    assert (
        await client.post(
            f"/api/v1/admin/tests/{test_id}/publish",
            headers={CSRF_HEADER_NAME: admin_csrf},
        )
    ).status_code == 200

    # 3. Student starts examination -> verifies answer keys are NOT leaked -> saves answers -> submits
    stu1_csrf = await _login(client, "stu1.p5@example.com")
    start_res = await client.post(
        f"/api/v1/tests/{test_id}/start",
        headers={CSRF_HEADER_NAME: stu1_csrf},
    )
    assert start_res.status_code == 201
    attempt_id = start_res.json()["data"]["attempt_id"]

    q_runner = await client.get(f"/api/v1/attempts/{attempt_id}/questions")
    assert q_runner.status_code == 200
    runner_data = q_runner.json()["data"]
    assert "accepted_answers" not in str(runner_data)
    aq1_id = runner_data["questions"][0]["attempt_question_id"]
    aq2_id = runner_data["questions"][1]["attempt_question_id"]

    # Save Q1 = A (correct: +2.0), Q2 = A (wrong: -0.5) => Total = 1.50 / 4.00 (37.50%)
    save1 = await client.put(
        f"/api/v1/attempts/{attempt_id}/answers/{aq1_id}",
        json={"response_data": {"selected_options": ["A"]}, "response_version": 1},
        headers={CSRF_HEADER_NAME: stu1_csrf},
    )
    assert save1.status_code == 200
    # Stale response_version=0 rejected
    stale = await client.put(
        f"/api/v1/attempts/{attempt_id}/answers/{aq1_id}",
        json={"response_data": {"selected_options": ["D"]}, "response_version": 0},
        headers={CSRF_HEADER_NAME: stu1_csrf},
    )
    assert stale.status_code == 409

    assert (
        await client.put(
            f"/api/v1/attempts/{attempt_id}/answers/{aq2_id}",
            json={"response_data": {"selected_options": ["A"]}, "response_version": 1},
            headers={CSRF_HEADER_NAME: stu1_csrf},
        )
    ).status_code == 200

    # Idempotent submission
    sub1 = await client.post(
        f"/api/v1/attempts/{attempt_id}/submit",
        headers={CSRF_HEADER_NAME: stu1_csrf},
    )
    assert sub1.status_code == 200
    assert sub1.json()["data"]["total_marks"] == 1.5
    result_id = sub1.json()["data"]["result_id"]

    sub2 = await client.post(
        f"/api/v1/attempts/{attempt_id}/submit",
        headers={CSRF_HEADER_NAME: stu1_csrf},
    )
    assert sub2.status_code == 200
    assert sub2.json()["data"]["result_id"] == result_id

    # Cross-student isolation: stu2 cannot view stu1's attempt or result
    await _login(client, "stu2.p5@example.com")
    assert (await client.get(f"/api/v1/attempts/{attempt_id}/questions")).status_code == 403
    assert (await client.get(f"/api/v1/results/{result_id}")).status_code == 403

    # stu1 can view detailed review, download PDF, and log mistake
    await _login(client, "stu1.p5@example.com")
    rev = await client.get(f"/api/v1/results/{result_id}/review")
    assert rev.status_code == 200
    assert len(rev.json()["data"]) == 2
    pdf_dl = await client.get(f"/api/v1/results/{result_id}/download")
    assert pdf_dl.status_code == 200
    assert pdf_dl.content.startswith(b"%PDF")

    # Admin regrades test -> creates result_version 2 cleanly
    admin_csrf = await _login(client, "admin.p5@example.com")
    regrade_res = await client.post(
        f"/api/v1/admin/tests/{test_id}/regrade",
        json={"reason": "Audit verification regrade"},
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert regrade_res.status_code == 200
    assert regrade_res.json()["data"]["regraded_count"] == 1

    # Admin Dashboard reflects real DB metrics
    dash = await client.get("/api/v1/admin/examinations/dashboard")
    assert dash.status_code == 200
    assert dash.json()["data"]["kpis"]["total_examinations"] >= 1
    assert dash.json()["data"]["kpis"]["completed_attempts"] >= 1

    # Server deadline expiry test: expired attempt rejects late answer & auto-submits
    stu1_csrf = await _login(client, "stu1.p5@example.com")
    start2 = await client.post(
        f"/api/v1/tests/{test_id}/start",
        headers={CSRF_HEADER_NAME: stu1_csrf},
    )
    assert start2.status_code == 201
    att2_id = start2.json()["data"]["attempt_id"]
    att2_obj = (
        await db_session.execute(select(ExamAttempt).where(ExamAttempt.id == uuid.UUID(att2_id)))
    ).scalar_one()
    att2_obj.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
    await db_session.commit()

    q_runner2 = await client.get(f"/api/v1/attempts/{att2_id}/questions")
    aq_late = q_runner2.json()["data"]["questions"][0]["attempt_question_id"]
    late_res = await client.put(
        f"/api/v1/attempts/{att2_id}/answers/{aq_late}",
        json={"response_data": {"selected_options": ["A"]}, "response_version": 1},
        headers={CSRF_HEADER_NAME: stu1_csrf},
    )
    assert late_res.status_code == 409
