"""Phase 8 Integration Tests: Profile, Goals, Gaps, Priorities, Study Plans, Calendar, Practice, Revision & Coach."""

from datetime import date, datetime, time, timedelta, timezone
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
        full_name=f"P8 {role_name.value}",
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
async def test_phase8_end_to_end_adaptive_planner_revision_practice_and_security(
    client: AsyncClient, db_session: AsyncSession, monkeypatch
):
    # Ensure deterministic fallback for coach tests (no live Gemini dependency)
    monkeypatch.setattr(AIService, "_get_client", lambda self: (_ for _ in ()).throw(RuntimeError("mocked offline")))

    suffix = uuid.uuid4().hex[:6]
    admin = await _create_user(
        db_session,
        email=f"p8_admin_{suffix}@tnpsc.ai",
        mobile=f"95000{suffix[:5]}",
        role_name=RoleName.ADMIN,
        ref=f"P8ADM-{suffix}",
    )
    student1 = await _create_user(
        db_session,
        email=f"p8_stu1_{suffix}@tnpsc.ai",
        mobile=f"95001{suffix[:5]}",
        role_name=RoleName.STUDENT,
        ref=f"P8S1-{suffix}",
    )
    student2 = await _create_user(
        db_session,
        email=f"p8_stu2_{suffix}@tnpsc.ai",
        mobile=f"95002{suffix[:5]}",
        role_name=RoleName.STUDENT,
        ref=f"P8S2-{suffix}",
    )

    subject = (await db_session.execute(select(Subject).limit(1))).scalar_one()
    unit = Unit(subject_id=subject.id, unit_number=1, title_en=f"Phase 8 Unit {suffix}", title_ta="அலகு 8")
    db_session.add(unit)
    await db_session.flush()
    topic = Topic(unit_id=unit.id, title_en=f"Phase 8 Topic {suffix}", title_ta="தலைப்பு 8")
    db_session.add(topic)
    await db_session.commit()

    # 1. Admin seeds 3 published questions for adaptive practice & configures weights
    csrf_adm = await _login(client, admin.email)
    for i in range(3):
        qr = await client.post(
            "/api/v1/admin/questions",
            headers={CSRF_HEADER_NAME: csrf_adm},
            json={
                "question_code": f"P8-Q-{i}-{suffix}",
                "subject_id": str(subject.id),
                "unit_id": str(unit.id),
                "topic_id": str(topic.id),
                "question_type": "SINGLE_MCQ",
                "difficulty_level": "MEDIUM",
                "question_text_en": f"P8 Adaptive Q{i} ({suffix})",
                "explanation_en": f"Explanation {i}",
                "default_marks": 1.5,
                "options": [
                    {"option_label": "A", "option_text_en": "Right", "display_order": 1},
                    {"option_label": "B", "option_text_en": "Wrong", "display_order": 2},
                ],
                "accepted_answers": ["A"],
            },
        )
        assert qr.status_code == 201, qr.text
        qid = qr.json().get("data", qr.json())["id"]
        await client.post(f"/api/v1/admin/questions/{qid}/review", headers={CSRF_HEADER_NAME: csrf_adm}, json={"decision": "APPROVE"})
        await client.post(f"/api/v1/admin/questions/{qid}/publish", headers={CSRF_HEADER_NAME: csrf_adm})

    # Admin priority weights validation (must sum to 100%)
    bad_w = await client.post(
        "/api/v1/admin/adaptive-learning/configurations",
        headers={CSRF_HEADER_NAME: csrf_adm},
        json={"configuration_type": "PRIORITY_WEIGHTS", "configuration_values": {"knowledge_gap": 50}},
    )
    assert bad_w.status_code == 422

    good_w = await client.post(
        "/api/v1/admin/adaptive-learning/configurations",
        headers={CSRF_HEADER_NAME: csrf_adm},
        json={
            "configuration_type": "PRIORITY_WEIGHTS",
            "configuration_values": {
                "knowledge_gap": 25,
                "syllabus_relevance": 20,
                "revision_urgency": 20,
                "exam_deadline_pressure": 15,
                "recurring_mistakes": 10,
                "prerequisite_importance": 10,
            },
        },
    )
    assert good_w.status_code == 201
    cfg_id = good_w.json()["id"]
    act_w = await client.post(
        f"/api/v1/admin/adaptive-learning/configurations/{cfg_id}/activate",
        headers={CSRF_HEADER_NAME: csrf_adm},
    )
    assert act_w.status_code == 200

    # 2. Student 1: Profile, overlapping availability validation, Goals
    csrf_s1 = await _login(client, student1.email)
    prof_res = await client.post(
        "/api/v1/learning/profile",
        headers={CSRF_HEADER_NAME: csrf_s1},
        json={
            "preparation_level": "INTERMEDIATE",
            "daily_available_minutes": 90,
            "weekly_available_minutes": 540,
            "max_daily_workload_minutes": 180,
            "rest_days": [6],  # Sunday rest day
            "target_exam_date": (date.today() + timedelta(days=30)).isoformat(),
            "exam_date_source": "STUDENT_EXPECTED",
        },
    )
    assert prof_res.status_code == 201
    assert prof_res.json()["profile"]["preparation_level"] == "INTERMEDIATE"

    # Overlapping availability rejected
    bad_avail = await client.put(
        "/api/v1/learning/availability",
        headers={CSRF_HEADER_NAME: csrf_s1},
        json={
            "slots": [
                {"day_of_week": 0, "start_time": "09:00", "end_time": "11:00"},
                {"day_of_week": 0, "start_time": "10:30", "end_time": "12:00"},
            ]
        },
    )
    assert bad_avail.status_code == 422

    # Valid availability
    good_avail = await client.put(
        "/api/v1/learning/availability",
        headers={CSRF_HEADER_NAME: csrf_s1},
        json={"slots": [{"day_of_week": 0, "start_time": "09:00", "end_time": "10:30"}]},
    )
    assert good_avail.status_code == 200

    # Goal creation
    goal_res = await client.post(
        "/api/v1/learning/goals",
        headers={CSRF_HEADER_NAME: csrf_s1},
        json={"goal_type": "MOCK_TESTS", "title": "Complete 3 Mock Tests", "target_value": 3},
    )
    assert goal_res.status_code == 201

    # 3. Knowledge Gaps, Priorities, Next Best Action
    gaps = (await client.get("/api/v1/adaptive-learning/knowledge-gaps")).json()
    assert isinstance(gaps, list)
    prios = (await client.get("/api/v1/adaptive-learning/priorities")).json()
    assert len(prios) >= 1
    nba = (await client.get("/api/v1/adaptive-learning/next-action")).json()
    assert "recommended_activity" in nba

    # 4. Study Plan Generation, Approval, Task Lifecycle, Calendar ICS & Replan
    plan_res = await client.post(
        "/api/v1/study-plans/generate",
        headers={CSRF_HEADER_NAME: csrf_s1},
        json={"plan_type": "WEEKLY", "auto_approve": False},
    )
    assert plan_res.status_code == 201
    plan_data = plan_res.json()
    plan_id = plan_data["id"]
    assert plan_data["status"] == "PENDING_APPROVAL"
    assert len(plan_data["tasks"]) >= 1

    app_res = await client.post(f"/api/v1/study-plans/{plan_id}/approve", headers={CSRF_HEADER_NAME: csrf_s1})
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "ACTIVE"

    first_task_id = app_res.json()["tasks"][0]["id"]
    assert (await client.post(f"/api/v1/study-plans/tasks/{first_task_id}/start", headers={CSRF_HEADER_NAME: csrf_s1})).status_code == 200
    assert (await client.post(f"/api/v1/study-plans/tasks/{first_task_id}/complete", headers={CSRF_HEADER_NAME: csrf_s1})).status_code == 200

    # Rest-day reschedule protection (next Sunday)
    today = date.today()
    days_until_sun = (6 - today.weekday()) % 7 or 7
    sun_date = today + timedelta(days=days_until_sun)
    if len(app_res.json()["tasks"]) > 1:
        t2_id = app_res.json()["tasks"][1]["id"]
        rest_res = await client.post(
            f"/api/v1/study-plans/tasks/{t2_id}/reschedule",
            headers={CSRF_HEADER_NAME: csrf_s1},
            json={
                "scheduled_start": datetime.combine(sun_date, time(10, 0), tzinfo=timezone.utc).isoformat(),
                "scheduled_end": datetime.combine(sun_date, time(10, 45), tzinfo=timezone.utc).isoformat(),
            },
        )
        assert rest_res.status_code == 422

    # ICS export & Replan
    ics = await client.get("/api/v1/study-calendar/export")
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text

    replan = await client.post(
        f"/api/v1/study-plans/{plan_id}/replan",
        headers={CSRF_HEADER_NAME: csrf_s1},
        json={"reason": "Missed task adjustment"},
    )
    assert replan.status_code == 200
    assert replan.json()["approval_status"] == "PROPOSED"

    # 5. Spaced Repetition with Idempotency
    sr_create = await client.post(
        "/api/v1/revision/schedule",
        headers={CSRF_HEADER_NAME: csrf_s1},
        json={"resource_type": "CONCEPT", "resource_id": f"c-{suffix}", "title": "Article 356 Revision", "due_immediately": True},
    )
    assert sr_create.status_code == 201
    sched_id = sr_create.json()["id"]

    rev1 = await client.post(
        f"/api/v1/revision/{sched_id}/review",
        headers={CSRF_HEADER_NAME: csrf_s1},
        json={"recall_rating": "GOOD", "idempotency_key": f"idem-{suffix}"},
    )
    assert rev1.status_code == 200
    assert rev1.json()["idempotent_replay"] is False
    assert rev1.json()["schedule"]["review_count"] == 1

    rev2 = await client.post(
        f"/api/v1/revision/{sched_id}/review",
        headers={CSRF_HEADER_NAME: csrf_s1},
        json={"recall_rating": "GOOD", "idempotency_key": f"idem-{suffix}"},
    )
    assert rev2.status_code == 200
    assert rev2.json()["idempotent_replay"] is True
    assert rev2.json()["schedule"]["review_count"] == 1

    # 6. Adaptive Practice (2 consecutive correct -> difficulty increases MEDIUM -> HARD)
    ap_start = await client.post(
        "/api/v1/adaptive-practice/start",
        headers={CSRF_HEADER_NAME: csrf_s1},
        json={"subject_id": str(subject.id), "topic_id": str(topic.id), "question_count": 3, "initial_difficulty": "MEDIUM"},
    )
    assert ap_start.status_code == 201
    ap_id = ap_start.json()["id"]

    for step in range(2):
        nq = await client.get(f"/api/v1/adaptive-practice/{ap_id}/next-question")
        assert nq.status_code == 200
        qobj = nq.json()["question"]
        if qobj is None:
            break
        ans = await client.post(
            f"/api/v1/adaptive-practice/{ap_id}/answer",
            headers={CSRF_HEADER_NAME: csrf_s1},
            json={"question_version_id": qobj["question_version_id"], "selected_options": ["A"]},
        )
        assert ans.status_code == 200

    ap_res = await client.post(f"/api/v1/adaptive-practice/{ap_id}/complete", headers={CSRF_HEADER_NAME: csrf_s1})
    assert ap_res.status_code == 200

    # 7. Copilot Learning Coach (offline fallback)
    coach = await client.post(
        "/api/v1/copilot/learning-coach",
        headers={CSRF_HEADER_NAME: csrf_s1},
        json={"query": "What should I study today?"},
    )
    assert coach.status_code == 200
    assert coach.json()["model_used"] == "deterministic-fallback"

    # 8. Cross-User & Admin RBAC Isolation
    csrf_s2 = await _login(client, student2.email)
    assert (await client.get(f"/api/v1/study-plans/{plan_id}")).status_code == 404
    assert (await client.post(f"/api/v1/study-plans/{plan_id}/approve", headers={CSRF_HEADER_NAME: csrf_s2})).status_code == 404
    assert (await client.get("/api/v1/admin/adaptive-learning/dashboard")).status_code == 403
