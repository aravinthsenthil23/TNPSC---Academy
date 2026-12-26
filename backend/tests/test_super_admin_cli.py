"""Tests for the initial Super Administrator CLI provisioning logic."""

from unittest.mock import patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog
from app.models.user import AccountStatus, User
from app.scripts.create_super_admin import create_initial_super_admin


@pytest.mark.asyncio
async def test_create_initial_super_admin_and_prevent_duplicate(
    db_session: AsyncSession,
) -> None:
    class _Ctx:
        async def __aenter__(self) -> AsyncSession:
            return db_session

        async def __aexit__(self, *_args: object) -> None:
            return None

    with patch("app.scripts.create_super_admin.get_session_factory", return_value=lambda: _Ctx()):
        await create_initial_super_admin(
            full_name="Chief Academy Admin",
            email="chief.admin@example.com",
            password="SuperStrongPassword@123",
        )

        created = (
            await db_session.execute(select(User).where(User.email == "chief.admin@example.com"))
        ).scalar_one()
        assert created.account_status == AccountStatus.APPROVED.value
        assert created.is_email_verified is True

        audit = (
            await db_session.execute(
                select(AuditLog).where(AuditLog.action == "SUPER_ADMIN_CREATED")
            )
        ).scalar_one_or_none()
        assert audit is not None

        # Second invocation must block duplicate SUPER_ADMIN creation
        with pytest.raises(RuntimeError, match="already exists"):
            await create_initial_super_admin(
                full_name="Second Admin",
                email="second.admin@example.com",
                password="SuperStrongPassword@123",
            )
