"""Phase 9 & 10 Integration Tests: Current Affairs, Notifications, Enterprise Admin & Health Probes."""

from datetime import date
import uuid

from httpx import AsyncClient
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cookies import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from app.core.security import hash_password
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.user import AccountStatus, User
from app.services.ai_service import AIService


async def _create_user(
    session: AsyncSession, *, email: str, mobile: str, role_name: RoleName, ref: str
) -> User:
    u = User(
        application_reference=ref,
        full_name=f"P9 {role_name.value}",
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
async def test_phase9_10_current_affairs_notifications_enterprise_admin_and_health(
    client: AsyncClient, db_session: AsyncSession, monkeypatch
):
    monkeypatch.setattr(AIService, "_get_client", lambda self: (_ for _ in ()).throw(RuntimeError("offline")))

    suffix = uuid.uuid4().hex[:6]
    admin = await _create_user(
        db_session,
        email=f"p9_admin_{suffix}@tnpsc.ai",
        mobile=f"96000{suffix[:5]}",
        role_name=RoleName.ADMIN,
        ref=f"P9ADM-{suffix}",
    )
    student = await _create_user(
        db_session,
        email=f"p9_stu_{suffix}@tnpsc.ai",
        mobile=f"96001{suffix[:5]}",
        role_name=RoleName.STUDENT,
        ref=f"P9STU-{suffix}",
    )

    # 1. Health Probes (/health, /health/live, /health/ready)
    assert (await client.get("/health")).status_code == 200
    assert (await client.get("/health/live")).status_code == 200
    assert (await client.get("/health/ready")).status_code == 200

    # 2. Admin Current Affairs Source, Draft, Gemini Fallback, Review & Publish
    csrf_adm = await _login(client, admin.email)
    src = await client.post(
        "/api/v1/admin/current-affairs/sources",
        headers={CSRF_HEADER_NAME: csrf_adm},
        json={"name": f"PIB {suffix}", "base_url": "https://pib.gov.in", "authority_level": "PIB"},
    )
    assert src.status_code == 201

    today = date.today()
    art = await client.post(
        "/api/v1/admin/current-affairs/articles",
        headers={CSRF_HEADER_NAME: csrf_adm},
        json={
            "source_id": src.json()["id"],
            "title_en": f"TN Solar Mission Update {suffix}",
            "title_ta": "தமிழ்நாடு சூரிய சக்தி திட்டம்",
            "category": "TAMIL_NADU",
            "source_name": "PIB India",
            "source_url": f"https://pib.gov.in/test-{suffix}",
            "original_published_date": today.isoformat(),
            "event_date": today.isoformat(),
            "summary_en": "Tamil Nadu expands solar capacity for rural feeders.",
        },
    )
    assert art.status_code == 201
    art_id = art.json()["id"]

    # Draft cannot be seen by students before verification & publication
    csrf_stu = await _login(client, student.email)
    pub0 = await client.get("/api/v1/current-affairs/articles")
    assert pub0.status_code == 200
    assert all(a["id"] != art_id for a in pub0.json())

    # Admin generates draft & verifies+publishes
    csrf_adm = await _login(client, admin.email)
    draft = await client.post(
        f"/api/v1/admin/current-affairs/articles/{art_id}/generate-draft",
        headers={CSRF_HEADER_NAME: csrf_adm},
    )
    assert draft.status_code == 200
    rev = await client.post(
        f"/api/v1/admin/current-affairs/articles/{art_id}/review",
        headers={CSRF_HEADER_NAME: csrf_adm},
        json={"decision": "VERIFIED", "publish": True},
    )
    assert rev.status_code == 200
    assert rev.json()["publication_status"] == "PUBLISHED"

    # Admin broadcasts announcement
    ann = await client.post(
        "/api/v1/notifications/announcements",
        headers={CSRF_HEADER_NAME: csrf_adm},
        json={"title_en": f"Notice {suffix}", "body_en": "New CA digest published."},
    )
    assert ann.status_code == 201

    # Phase 10 Enterprise Admin Endpoints
    exec_d = await client.get("/api/v1/admin/enterprise/executive-dashboard")
    assert exec_d.status_code == 200
    assert "users" in exec_d.json() and "operations" in exec_d.json()
    assert (await client.get("/api/v1/admin/enterprise/roles-permissions")).status_code == 200
    assert (await client.get("/api/v1/admin/enterprise/audit-logs")).status_code == 200

    # 3. Student reads CA, downloads monthly PDF, updates notification preferences
    csrf_stu = await _login(client, student.email)
    pub1 = await client.get("/api/v1/current-affairs/articles")
    assert any(a["id"] == art_id for a in pub1.json())

    pdf = await client.get(f"/api/v1/current-affairs/compilations/{today.year}/{today.month}/pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")

    pref_put = await client.put(
        "/api/v1/notifications/preferences",
        headers={CSRF_HEADER_NAME: csrf_stu},
        json={"in_app_enabled": True, "email_enabled": False, "quiet_hours_start": "22:00", "quiet_hours_end": "06:00"},
    )
    assert pref_put.status_code == 200
    assert pref_put.json()["email_enabled"] is False

    # Student blocked from Admin Enterprise endpoints
    assert (await client.get("/api/v1/admin/enterprise/executive-dashboard")).status_code == 403
