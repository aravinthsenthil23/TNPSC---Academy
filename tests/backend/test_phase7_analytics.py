"""Phase 7 Integration Tests: Student Analytics, Mastery, Activity, Insights, Reports & Admin Intelligence."""

import uuid

from httpx import AsyncClient
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cookies import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from app.core.security import hash_password
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.syllabus import Subject, Topic, Unit
from app.models.user import AccountStatus, User
from app.services.ai_service import AIService


async def _create_user(
    session: AsyncSession, *, email: str, mobile: str, role_name: RoleName, ref: str
) -> User:
    u = User(
        application_reference=ref,
        full_name=f"P7 {role_name.value}",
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
async def test_phase7_analytics_mastery_sessions_reports_and_rbac(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin = await _create_user(
        db_session,
        email="p7.admin@example.com",
        mobile="+919870000001",
        role_name=RoleName.SUPER_ADMIN,
        ref="TNPSC-P7-ADM",
    )
    cm = await _create_user(
        db_session,
        email="p7.cm@example.com",
        mobile="+919870000002",
        role_name=RoleName.CONTENT_MANAGER,
        ref="TNPSC-P7-CM",
    )
    student = await _create_user(
        db_session,
        email="p7.student@example.com",
        mobile="+919870000003",
        role_name=RoleName.STUDENT,
        ref="TNPSC-P7-STU",
    )
    student2 = await _create_user(
        db_session,
        email="p7.student2@example.com",
        mobile="+919870000004",
        role_name=RoleName.STUDENT,
        ref="TNPSC-P7-ST2",
    )

    async def _fake_gen(self, prompt: str, **kwargs) -> str:
        return "Grounded insight: Focus on Indian Polity and maintain your study streak."

    monkeypatch.setattr(AIService, "generate_text", _fake_gen)

    # 1. Seed subject/unit/topic + 3 verified questions -> published test
    subj = (await db_session.execute(select(Subject).limit(1))).scalar_one()
    unit = Unit(subject_id=subj.id, unit_number=1, title_en="Phase 7 Unit", title_ta="அலகு 7")
    db_session.add(unit)
    await db_session.flush()
    topic = Topic(unit_id=unit.id, title_en="Fundamental Rights P7", title_ta="அடிப்படை உரிமைகள்")
    db_session.add(topic)
    await db_session.commit()

    csrf_adm = await _login(client, admin.email)
    qids = []
    for idx in range(3):
        qr = await client.post(
            "/api/v1/admin/questions",
            headers={CSRF_HEADER_NAME: csrf_adm},
            json={
                "question_code": f"P7-Q-{idx}-{uuid.uuid4().hex[:5]}",
                "subject_id": str(subj.id),
                "topic_id": str(topic.id),
                "difficulty_level": "MEDIUM",
                "question_type": "SINGLE_MCQ",
                "question_text_en": f"P7 Sample Question {idx}?",
                "options": [
                    {"option_label": "A", "option_text_en": "Correct"},
                    {"option_label": "B", "option_text_en": "Wrong"},
                ],
                "accepted_answers": ["A"],
            },
        )
        assert qr.status_code == 201, qr.text
        qid = qr.json().get("data", qr.json())["id"]
        await client.post(
            f"/api/v1/admin/questions/{qid}/review",
            headers={CSRF_HEADER_NAME: csrf_adm},
            json={"decision": "APPROVE"},
        )
        await client.post(
            f"/api/v1/admin/questions/{qid}/publish", headers={CSRF_HEADER_NAME: csrf_adm}
        )
        qids.append(qid)

    tr = await client.post(
        "/api/v1/admin/tests",
        headers={CSRF_HEADER_NAME: csrf_adm},
        json={
            "title_en": "Phase 7 Analytics Mock",
            "test_type": "TOPIC_TEST",
            "duration_minutes": 30,
            "question_ids": qids,
        },
    )
    assert tr.status_code == 201, tr.text
    tid = tr.json().get("data", tr.json())["id"]
    await client.post(f"/api/v1/admin/tests/{tid}/publish", headers={CSRF_HEADER_NAME: csrf_adm})

    # 2. Student completes mock test + learning session
    csrf_stu = await _login(client, student.email)

    # Check insufficient-data onboarding before test
    dash0 = await client.get("/api/v1/analytics/me/dashboard")
    assert dash0.status_code == 200
    assert dash0.json()["kpis"]["tests_completed"] == 0
    assert dash0.json()["readiness"]["readiness_level"] == "INSUFFICIENT_DATA"

    # Start & submit test
    start_res = await client.post(f"/api/v1/tests/{tid}/start", headers={CSRF_HEADER_NAME: csrf_stu})
    assert start_res.status_code in (200, 201)
    att_id = start_res.json().get("data", start_res.json())["attempt_id"]
    q_res = await client.get(f"/api/v1/attempts/{att_id}/questions")
    assert q_res.status_code == 200, q_res.text
    q_list = q_res.json().get("data", q_res.json())["questions"]

    # Answer 2 correct (A), 1 incorrect (B)
    for i, qsnap in enumerate(q_list):
        ans_label = "A" if i < 2 else "B"
        await client.put(
            f"/api/v1/attempts/{att_id}/answers/{qsnap['attempt_question_id']}",
            headers={CSRF_HEADER_NAME: csrf_stu},
            json={"response_data": {"selected_options": [ans_label]}, "response_version": 1},
        )
    sub_res = await client.post(f"/api/v1/attempts/{att_id}/submit", headers={CSRF_HEADER_NAME: csrf_stu})
    assert sub_res.status_code == 200

    # Learning session heartbeat & end
    s_start = await client.post(
        "/api/v1/learning/sessions/start",
        headers={CSRF_HEADER_NAME: csrf_stu},
        json={"resource_type": "STUDY_MATERIAL", "resource_id": "mat-1"},
    )
    assert s_start.status_code == 201
    sess_id = s_start.json()["id"]
    await client.post(
        f"/api/v1/learning/sessions/{sess_id}/heartbeat",
        headers={CSRF_HEADER_NAME: csrf_stu},
        json={"is_visible": True},
    )
    s_end = await client.post(
        f"/api/v1/learning/sessions/{sess_id}/end", headers={CSRF_HEADER_NAME: csrf_stu}
    )
    assert s_end.status_code == 200

    # 3. Verify deterministic analytics, mastery, syllabus, AI insights, PDF & XLSX reports
    dash = await client.get("/api/v1/analytics/me/dashboard")
    assert dash.status_code == 200
    d = dash.json()
    assert d["kpis"]["tests_completed"] == 1
    assert d["kpis"]["questions_attempted"] == 3
    assert d["kpis"]["overall_accuracy"] == pytest.approx(66.67, abs=0.1)
    assert any(a["achievement_type"] == "FIRST_MOCK_TEST" for a in d["achievements"])

    mastery = (await client.get("/api/v1/analytics/me/mastery")).json()
    assert any(m["topic_id"] == str(topic.id) and m["evidence_sample_size"] == 3 for m in mastery)

    ins = await client.post(
        "/api/v1/analytics/me/insights/generate", headers={CSRF_HEADER_NAME: csrf_stu}
    )
    assert ins.status_code == 200
    assert len(ins.json()) >= 1

    # PDF & Excel report generation + download
    rep_pdf = await client.post(
        "/api/v1/analytics/me/reports/generate",
        headers={CSRF_HEADER_NAME: csrf_stu},
        json={"report_format": "pdf"},
    )
    assert rep_pdf.status_code == 201
    dl_pdf = await client.get(f"/api/v1/analytics/me/reports/{rep_pdf.json()['id']}/download")
    assert dl_pdf.status_code == 200
    assert dl_pdf.content.startswith(b"%PDF")

    rep_xlsx = await client.post(
        "/api/v1/analytics/me/reports/generate",
        headers={CSRF_HEADER_NAME: csrf_stu},
        json={"report_format": "xlsx"},
    )
    assert rep_xlsx.status_code == 201
    dl_xlsx = await client.get(f"/api/v1/analytics/me/reports/{rep_xlsx.json()['id']}/download")
    assert dl_xlsx.status_code == 200

    # 4. Cross-user report isolation
    await _login(client, student2.email)
    iso_dl = await client.get(f"/api/v1/analytics/me/reports/{rep_pdf.json()['id']}/download")
    assert iso_dl.status_code == 404

    # 5. Content Manager blocked from Admin Student Analytics (403)
    await _login(client, cm.email)
    cm_blk = await client.get("/api/v1/admin/analytics/dashboard")
    assert cm_blk.status_code == 403

    # 6. Admin Analytics Dashboard, Student Profile, Cohorts, Data Quality, Export
    csrf_adm = await _login(client, admin.email)
    adm_dash = await client.get("/api/v1/admin/analytics/dashboard")
    assert adm_dash.status_code == 200
    assert adm_dash.json()["kpis"]["total_examination_attempts"] >= 1

    adm_stu = await client.get(f"/api/v1/admin/analytics/students/{student.id}")
    assert adm_stu.status_code == 200
    assert adm_stu.json()["kpis"]["tests_completed"] == 1

    dq = await client.get("/api/v1/admin/analytics/data-quality")
    assert dq.status_code == 200
    assert len(dq.json()["checks"]) >= 3

    adm_exp = await client.post(
        "/api/v1/admin/analytics/reports/generate", headers={CSRF_HEADER_NAME: csrf_adm}
    )
    assert adm_exp.status_code == 200
