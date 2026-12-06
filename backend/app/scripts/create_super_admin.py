"""Secure CLI command to provision the initial SUPER_ADMIN account.

Usage:
    python -m app.scripts.create_super_admin
"""

import asyncio
from datetime import datetime, timezone
from getpass import getpass
import sys

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select

from app.core.config import get_settings
from app.core.seed import ensure_rbac_and_examinations
from app.core.security import (
    generate_application_reference,
    hash_password,
    validate_password_strength,
)
from app.db.session import get_engine, get_session_factory
from app.models.audit_log import AuditLog
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.user import AccountStatus, PreferredLanguage, User
from app.repositories.user_repository import UserRepository

email_validator = TypeAdapter(EmailStr)


async def create_initial_super_admin(
    *,
    full_name: str,
    email: str,
    password: str,
) -> None:
    """Validate inputs, prevent duplicate super admin creation, and persist account + audit log."""
    validate_password_strength(password)
    normalized_email = str(email_validator.validate_python(email.strip().lower()))

    session_factory = get_session_factory()
    async with session_factory() as session:
        await ensure_rbac_and_examinations(session)
        repo = UserRepository(session)

        existing_super_admins = await repo.count_active_users_with_role(
            RoleName.SUPER_ADMIN.value
        )
        if existing_super_admins > 0:
            raise RuntimeError(
                "An active SUPER_ADMIN account already exists. Duplicate super administrator creation is blocked."
            )

        if await repo.get_by_email(normalized_email) is not None:
            raise RuntimeError("An account with this email address already exists.")

        super_role = (
            await session.execute(select(Role).where(Role.name == RoleName.SUPER_ADMIN.value))
        ).scalar_one()

        now = datetime.now(timezone.utc)
        user = User(
            application_reference=generate_application_reference(),
            full_name=full_name.strip(),
            email=normalized_email,
            password_hash=hash_password(password),
            preferred_language=PreferredLanguage.EN.value,
            account_status=AccountStatus.APPROVED.value,
            is_email_verified=True,
            email_verified_at=now,
            terms_accepted_at=now,
            privacy_accepted_at=now,
        )
        session.add(user)
        await session.flush()

        session.add(
            UserRoleAssignment(
                user_id=user.id,
                role_id=super_role.id,
                assigned_by=user.id,
            )
        )
        session.add(
            AuditLog(
                actor_user_id=user.id,
                action="SUPER_ADMIN_CREATED",
                resource_type="user",
                resource_id=str(user.id),
                sanitized_metadata={"email": normalized_email, "via": "cli"},
            )
        )
        await session.commit()

        settings = get_settings()
        print(f"\nSuper Administrator created successfully: {normalized_email}")
        print(f"Application Ref: {user.application_reference}")
        if settings.APP_ENV == "production" and settings.REQUIRE_ADMIN_MFA_IN_PRODUCTION:
            print("Note: MFA enrollment will be required upon first production sign-in.")


def main() -> int:
    print("=== TNPSC AI Academy: Create Initial Super Administrator ===")
    try:
        full_name = input("Full Name: ").strip()
        if len(full_name) < 2:
            print("Error: Full name must be at least 2 characters.", file=sys.stderr)
            return 1

        email = input("Email Address: ").strip()
        try:
            email_validator.validate_python(email)
        except ValidationError:
            print("Error: Enter a valid email address.", file=sys.stderr)
            return 1

        password = getpass("Password (min 8 chars, upper/lower/digit/symbol): ")
        confirm = getpass("Confirm Password: ")
        if password != confirm:
            print("Error: Passwords do not match.", file=sys.stderr)
            return 1

        async def _runner() -> None:
            try:
                await create_initial_super_admin(
                    full_name=full_name,
                    email=email,
                    password=password,
                )
            finally:
                await get_engine().dispose()

        asyncio.run(_runner())
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
