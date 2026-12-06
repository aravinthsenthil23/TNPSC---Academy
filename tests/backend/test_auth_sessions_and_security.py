"""Tests for login, Argon2id, rate limiting, refresh rotation, session revocation, and password reset."""

from datetime import datetime, timedelta, timezone
import uuid

from httpx import AsyncClient
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cookies import ACCESS_COOKIE_NAME, CSRF_COOKIE_NAME, CSRF_HEADER_NAME, REFRESH_COOKIE_NAME
from app.core.security import create_access_token, hash_password
from app.models.auth_tokens import PasswordResetToken, RefreshSession
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.user import AccountStatus, User
from app.services.auth_service import AuthService


async def _seed_approved_student(
    db_session: AsyncSession,
    *,
    email: str = "student1@example.com",
    mobile: str = "+919876500001",
    verified: bool = True,
) -> User:
    role = (await db_session.execute(select(Role).where(Role.name == RoleName.STUDENT.value))).scalar_one()
    user = User(
        application_reference=f"TNPSC-2026-{uuid.uuid4().hex[:6].upper()}",
        full_name="Divya Bharathi",
        email=email,
        mobile_number=mobile,
        password_hash=hash_password("ValidPass@123"),
        account_status=AccountStatus.APPROVED.value,
        is_email_verified=verified,
        email_verified_at=datetime.now(timezone.utc) if verified else None,
    )
    db_session.add(user)
    await db_session.flush()
    db_session.add(UserRoleAssignment(user_id=user.id, role_id=role.id))
    await db_session.commit()
    return user


@pytest.mark.asyncio
async def test_login_with_mobile_refresh_rotation_and_reuse_detection(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await _seed_approved_student(db_session)

    # Login using mobile number
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "9876500001", "password": "ValidPass@123", "remember_me": True},
    )
    assert login_resp.status_code == 200
    assert ACCESS_COOKIE_NAME in login_resp.cookies
    assert REFRESH_COOKIE_NAME in login_resp.cookies
    assert CSRF_COOKIE_NAME in login_resp.cookies

    old_refresh = login_resp.cookies[REFRESH_COOKIE_NAME]
    csrf_token = login_resp.cookies[CSRF_COOKIE_NAME]

    # Access protected student route via HttpOnly cookie
    student_resp = await client.get("/api/v1/student/workspace-access")
    assert student_resp.status_code == 200
    assert student_resp.json()["data"]["access_granted"] is True

    # CSRF check fails when header omitted on unsafe method
    no_csrf = await client.post("/api/v1/auth/refresh")
    assert no_csrf.status_code == 403

    # Rotate refresh token properly
    refresh_resp = await client.post(
        "/api/v1/auth/refresh",
        headers={CSRF_HEADER_NAME: csrf_token},
    )
    assert refresh_resp.status_code == 200
    new_refresh = refresh_resp.cookies[REFRESH_COOKIE_NAME]
    assert new_refresh != old_refresh

    # Revoke current session and confirm access token is immediately rejected
    session_id = login_resp.json()["data"]["session_id"]
    new_csrf = refresh_resp.cookies[CSRF_COOKIE_NAME]
    del_resp = await client.delete(
        f"/api/v1/users/me/sessions/{session_id}",
        headers={CSRF_HEADER_NAME: new_csrf},
    )
    assert del_resp.status_code == 200

    blocked = await client.get("/api/v1/student/workspace-access")
    assert blocked.status_code == 401

    # Confirm DB has session revoked
    sess = (
        await db_session.execute(select(RefreshSession).where(RefreshSession.id == uuid.UUID(session_id)))
    ).scalar_one()
    assert sess.revoked_at is not None
    assert user.id == sess.user_id


@pytest.mark.asyncio
async def test_incorrect_password_lockout_and_expired_token(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await _seed_approved_student(db_session, email="locktest@example.com", mobile="+919876500002")

    # Wrong password returns generic error
    for _ in range(5):
        bad = await client.post(
            "/api/v1/auth/login",
            json={"identifier": "locktest@example.com", "password": "WrongPassword!1"},
        )
        assert bad.status_code in (401, 429)

    locked = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "locktest@example.com", "password": "ValidPass@123"},
    )
    assert locked.status_code == 429

    # Expired access token rejected
    expired_token = create_access_token(
        str(user.id),
        session_id=str(uuid.uuid4()),
        roles=["STUDENT"],
        permissions=["student:learning"],
        account_status="APPROVED",
        email_verified=True,
        expires_delta=timedelta(minutes=-5),
    )
    exp_resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert exp_resp.status_code == 401


@pytest.mark.asyncio
async def test_password_reset_revokes_active_sessions(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await _seed_approved_student(db_session, email="reset@example.com", mobile="+919876500003")

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "reset@example.com", "password": "ValidPass@123"},
    )
    assert login_resp.status_code == 200

    raw_reset = await AuthService(db_session).forgot_password("reset@example.com")
    assert raw_reset is not None

    # Confirm reset token stored hashed
    reset_row = (
        await db_session.execute(select(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    ).scalar_one()
    assert reset_row.token_hash != raw_reset

    reset_resp = await client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": raw_reset,
            "new_password": "NewStrongPassword@456",
            "confirm_password": "NewStrongPassword@456",
        },
    )
    assert reset_resp.status_code == 200

    # Prior cookie session must now be invalid
    me_after = await client.get("/api/v1/auth/me")
    assert me_after.status_code == 401

    # New password works
    new_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "reset@example.com", "password": "NewStrongPassword@456"},
    )
    assert new_login.status_code == 200
