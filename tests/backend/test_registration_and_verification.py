"""Tests for student registration validation, phone normalization, and email verification."""

from httpx import AsyncClient
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_token
from app.models.audit_log import AuditLog
from app.models.auth_tokens import EmailVerificationToken
from app.models.user import AccountStatus
from app.services.auth_service import AuthService


async def _get_first_exam_id(client: AsyncClient) -> str:
    res = await client.get("/api/v1/examinations")
    assert res.status_code == 200
    exams = res.json()["data"]
    assert len(exams) >= 5
    return str(exams[0]["id"])


@pytest.mark.asyncio
async def test_successful_registration_and_duplicate_checks(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    exam_id = await _get_first_exam_id(client)
    payload = {
        "full_name": "Karthik Sundaram",
        "email": "karthik@example.com",
        "mobile_number": "9876543210",
        "password": "StrongPassword@123",
        "confirm_password": "StrongPassword@123",
        "district": "Chennai",
        "target_examination_id": exam_id,
        "preferred_language": "both",
        "accept_terms": True,
        "accept_privacy": True,
    }

    resp = await client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["account_status"] == AccountStatus.PENDING_APPROVAL.value
    assert data["mobile_number"] == "+919876543210"
    assert data["is_email_verified"] is False
    assert data["roles"] == ["STUDENT"]
    assert data["application_reference"].startswith("TNPSC-")
    assert "password_hash" not in data

    # Duplicate email blocked
    dup_email = await client.post(
        "/api/v1/auth/register",
        json={**payload, "mobile_number": "9876543211"},
    )
    assert dup_email.status_code == 409

    # Duplicate normalized mobile (+91 prefix) blocked
    dup_mobile = await client.post(
        "/api/v1/auth/register",
        json={**payload, "email": "other@example.com", "mobile_number": "+91 98765-43210"},
    )
    assert dup_mobile.status_code == 409

    # Audit log created
    audit = (
        await db_session.execute(select(AuditLog).where(AuditLog.action == "USER_REGISTERED"))
    ).scalar_one_or_none()
    assert audit is not None


@pytest.mark.asyncio
async def test_invalid_registration_details_rejected(client: AsyncClient) -> None:
    exam_id = await _get_first_exam_id(client)

    # Weak password
    weak_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Meenakshi R",
            "email": "meenakshi@example.com",
            "mobile_number": "9876543212",
            "password": "password",
            "confirm_password": "password",
            "target_examination_id": exam_id,
            "preferred_language": "en",
            "accept_terms": True,
            "accept_privacy": True,
        },
    )
    assert weak_resp.status_code == 422

    # Invalid Indian mobile
    bad_mobile = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Meenakshi R",
            "email": "meenakshi@example.com",
            "mobile_number": "1234567890",
            "password": "StrongPassword@123",
            "confirm_password": "StrongPassword@123",
            "target_examination_id": exam_id,
            "preferred_language": "en",
            "accept_terms": True,
            "accept_privacy": True,
        },
    )
    assert bad_mobile.status_code == 422

    # Missing terms acceptance
    no_terms = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Meenakshi R",
            "email": "meenakshi@example.com",
            "mobile_number": "9876543212",
            "password": "StrongPassword@123",
            "confirm_password": "StrongPassword@123",
            "target_examination_id": exam_id,
            "preferred_language": "en",
            "accept_terms": False,
            "accept_privacy": True,
        },
    )
    assert no_terms.status_code == 422


@pytest.mark.asyncio
async def test_email_verification_flow(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    exam_id = await _get_first_exam_id(client)
    from app.schemas.auth import RegisterRequest
    from app.models.user import PreferredLanguage
    import uuid

    user_read, raw_token = await AuthService(db_session).register_student(
        RegisterRequest(
            full_name="Arun Kumar",
            email="arun@example.com",
            mobile_number="9876543222",
            password="StrongPassword@123",
            confirm_password="StrongPassword@123",
            target_examination_id=uuid.UUID(exam_id),
            preferred_language=PreferredLanguage.TA,
            accept_terms=True,
            accept_privacy=True,
        )
    )
    assert user_read.is_email_verified is False

    # Token stored hashed, never plaintext
    tok_row = (
        await db_session.execute(
            select(EmailVerificationToken).where(
                EmailVerificationToken.user_id == user_read.id
            )
        )
    ).scalar_one()
    assert tok_row.token_hash == hash_token(raw_token)
    assert tok_row.token_hash != raw_token

    verify_resp = await client.post("/api/v1/auth/verify-email", json={"token": raw_token})
    assert verify_resp.status_code == 200
    assert verify_resp.json()["data"]["is_email_verified"] is True

    # Replay fails
    replay_resp = await client.post("/api/v1/auth/verify-email", json={"token": raw_token})
    assert replay_resp.status_code == 400
