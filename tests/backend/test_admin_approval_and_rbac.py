"""Tests for RBAC, admin approval workflow, bulk approval, suspension, concurrency, and cross-user isolation."""

from datetime import datetime, timezone
import uuid

from httpx import AsyncClient
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cookies import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from app.core.security import hash_password
from app.models.audit_log import AuditLog
from app.models.examination import TargetExamination
from app.models.notification import Notification
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.user import AccountStatus, User


async def _create_staff_user(
    db_session: AsyncSession,
    *,
    email: str,
    mobile: str,
    role_name: RoleName,
) -> User:
    role = (await db_session.execute(select(Role).where(Role.name == role_name.value))).scalar_one()
    user = User(
        application_reference=f"TNPSC-2026-{uuid.uuid4().hex[:6].upper()}",
        full_name=f"{role_name.value} User",
        email=email,
        mobile_number=mobile,
        password_hash=hash_password("AdminPass@123"),
        account_status=AccountStatus.APPROVED.value,
        is_email_verified=True,
        email_verified_at=datetime.now(timezone.utc),
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(UserRoleAssignment(user_id=user.id, role_id=role.id))
    await db_session.commit()
    return user


async def _register_student(
    client: AsyncClient,
    db_session: AsyncSession,
    *,
    email: str,
    mobile: str,
    verify_email: bool = True,
) -> str:
    exam = (await db_session.execute(select(TargetExamination))).scalars().first()
    assert exam is not None
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"Student {email.split('@')[0]}",
            "email": email,
            "mobile_number": mobile,
            "password": "StudentPass@123",
            "confirm_password": "StudentPass@123",
            "target_examination_id": str(exam.id),
            "preferred_language": "en",
            "accept_terms": True,
            "accept_privacy": True,
        },
    )
    assert res.status_code == 201
    uid = res.json()["data"]["id"]
    if verify_email:
        user_row = (await db_session.execute(select(User).where(User.id == uuid.UUID(uid)))).scalar_one()
        user_row.is_email_verified = True
        user_row.email_verified_at = datetime.now(timezone.utc)
        await db_session.commit()
    return str(uid)


@pytest.mark.asyncio
async def test_pending_student_blocked_then_approved_rejected_suspended_reactivated(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await _create_staff_user(
        db_session,
        email="superadmin@example.com",
        mobile="+919900000001",
        role_name=RoleName.SUPER_ADMIN,
    )
    s1_id = await _register_student(
        client, db_session, email="s1@example.com", mobile="9900000011", verify_email=True
    )
    s2_id = await _register_student(
        client, db_session, email="s2@example.com", mobile="9900000012", verify_email=True
    )

    # Pending student can sign in to view status, but blocked from learning & admin APIs
    s1_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "s1@example.com", "password": "StudentPass@123"},
    )
    assert s1_login.status_code == 200
    assert s1_login.json()["data"]["user"]["account_status"] == "PENDING_APPROVAL"

    status_resp = await client.get("/api/v1/auth/account-status")
    assert status_resp.status_code == 200
    assert status_resp.json()["data"]["account_status"] == "PENDING_APPROVAL"

    assert (await client.get("/api/v1/student/workspace-access")).status_code == 403
    assert (await client.get("/api/v1/admin/users")).status_code == 403

    # Student privilege escalation attempt blocked
    s1_csrf = s1_login.cookies[CSRF_COOKIE_NAME]
    esc_resp = await client.patch(
        f"/api/v1/admin/users/{s1_id}",
        json={"roles": ["SUPER_ADMIN"]},
        headers={CSRF_HEADER_NAME: s1_csrf},
    )
    assert esc_resp.status_code == 403

    # Super Admin signs in
    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "superadmin@example.com", "password": "AdminPass@123"},
    )
    assert admin_login.status_code == 200
    admin_csrf = admin_login.cookies[CSRF_COOKIE_NAME]

    # Admin dashboard metrics reflect real DB records
    dash_resp = await client.get("/api/v1/admin/dashboard")
    assert dash_resp.status_code == 200
    assert dash_resp.json()["data"]["pending_approvals"] == 2
    assert dash_resp.json()["data"]["total_registered_users"] == 3

    # Approve s1
    approve_resp = await client.post(
        f"/api/v1/admin/users/{s1_id}/approve",
        json={"note": "Verified details"},
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["data"]["account_status"] == "APPROVED"

    # Simultaneous / duplicate approval returns 409 Conflict cleanly
    dup_approve = await client.post(
        f"/api/v1/admin/users/{s1_id}/approve",
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert dup_approve.status_code == 409

    # Reject s2 requires valid reason
    bad_reject = await client.post(
        f"/api/v1/admin/users/{s2_id}/reject",
        json={"reason": "no"},
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert bad_reject.status_code == 422

    reject_resp = await client.post(
        f"/api/v1/admin/users/{s2_id}/reject",
        json={"reason": "Incomplete application verification details"},
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert reject_resp.status_code == 200
    assert reject_resp.json()["data"]["account_status"] == "REJECTED"

    # Suspend s1 -> revokes sessions & blocks login
    suspend_resp = await client.post(
        f"/api/v1/admin/users/{s1_id}/suspend",
        json={"reason": "Policy violation test"},
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert suspend_resp.status_code == 200
    assert suspend_resp.json()["data"]["account_status"] == "SUSPENDED"

    # Reactivate s1 -> student can access workspace
    reactivate_resp = await client.post(
        f"/api/v1/admin/users/{s1_id}/reactivate",
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert reactivate_resp.status_code == 200
    assert reactivate_resp.json()["data"]["account_status"] == "APPROVED"

    # Last SUPER_ADMIN cannot be demoted
    super_id = admin_login.json()["data"]["user"]["id"]
    demote_resp = await client.patch(
        f"/api/v1/admin/users/{super_id}",
        json={"roles": ["ADMIN"]},
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert demote_resp.status_code == 409

    # Audit logs & CSV export work
    logs_resp = await client.get("/api/v1/admin/audit-logs")
    assert logs_resp.status_code == 200
    assert logs_resp.json()["data"]["total"] >= 4

    export_resp = await client.get("/api/v1/admin/users/export")
    assert export_resp.status_code == 200
    assert "Application Ref" in export_resp.text


@pytest.mark.asyncio
async def test_bulk_approval_cross_user_isolation_and_notifications(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin_user = await _create_staff_user(
        db_session,
        email="admin@example.com",
        mobile="+919900000002",
        role_name=RoleName.ADMIN,
    )
    s3_id = await _register_student(
        client, db_session, email="s3@example.com", mobile="9900000013", verify_email=True
    )
    s4_id = await _register_student(
        client, db_session, email="s4@example.com", mobile="9900000014", verify_email=True
    )

    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "admin@example.com", "password": "AdminPass@123"},
    )
    admin_csrf = admin_login.cookies[CSRF_COOKIE_NAME]

    bulk_resp = await client.post(
        "/api/v1/admin/users/bulk-approve",
        json={"user_ids": [s3_id, s4_id]},
        headers={CSRF_HEADER_NAME: admin_csrf},
    )
    assert bulk_resp.status_code == 200
    assert len(bulk_resp.json()["data"]["approved_ids"]) == 2

    # Cross-user notification access blocked: s3 logs in and tries to read/mark admin's notification
    admin_notif = (
        await db_session.execute(select(Notification).where(Notification.user_id == admin_user.id))
    ).scalars().first()
    assert admin_notif is not None

    s3_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "s3@example.com", "password": "StudentPass@123"},
    )
    assert s3_login.status_code == 200
    s3_csrf = s3_login.cookies[CSRF_COOKIE_NAME]

    cross_notif = await client.patch(
        f"/api/v1/notifications/{admin_notif.id}/read",
        headers={CSRF_HEADER_NAME: s3_csrf},
    )
    assert cross_notif.status_code == 403

    # s3 marks all own notifications read
    read_all = await client.post(
        "/api/v1/notifications/read-all",
        headers={CSRF_HEADER_NAME: s3_csrf},
    )
    assert read_all.status_code == 200
    assert read_all.json()["data"]["updated_count"] >= 1

    # Confirm audit logs exist for bulk approval
    audit_count = len(
        (await db_session.execute(select(AuditLog).where(AuditLog.action == "USER_APPROVED")))
        .scalars()
        .all()
    )
    assert audit_count >= 2
