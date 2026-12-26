"""FastAPI authentication, session validation, CSRF, and RBAC dependencies."""

from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
import uuid

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.cookies import ACCESS_COOKIE_NAME, enforce_csrf_for_cookie_auth
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.auth_tokens import RefreshSession
from app.models.rbac import PermissionKey, RoleName
from app.models.user import AccountStatus, User
from app.repositories.user_repository import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)
WORKSPACE_USER_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")


@dataclass
class AuthContext:
    """Resolved authenticated user, session ID, and decoded token claims."""

    user: User
    session_id: uuid.UUID
    claims: dict[str, Any]
    role_names: set[str]
    permission_keys: set[str]


async def get_auth_context(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db),
) -> AuthContext:
    """Validate JWT from Bearer header or HttpOnly cookie + CSRF + active server-side session."""
    enforce_csrf_for_cookie_auth(request)

    raw_token: str | None = None
    if credentials is not None and credentials.credentials:
        raw_token = credentials.credentials
    else:
        raw_token = request.cookies.get(ACCESS_COOKIE_NAME)

    if not raw_token and get_settings().APP_ENV == "development":
        user = await UserRepository(session).get_hydrated(WORKSPACE_USER_ID)
        if user is not None and user.account_status == AccountStatus.APPROVED.value and user.is_email_verified:
            return AuthContext(
                user=user,
                session_id=uuid.UUID("00000000-0000-4000-8000-000000000002"),
                claims={},
                role_names={RoleName.STUDENT.value},
                permission_keys={
                    PermissionKey.ACCESS_STUDENT_LEARNING.value,
                    PermissionKey.ATTEND_MOCK_TESTS.value,
                    PermissionKey.ACCESS_AI_COPILOT.value,
                    PermissionKey.MANAGE_OWN_PROFILE.value,
                },
            )

    if not raw_token:
        raise UnauthorizedError("Authentication required.")

    payload = decode_access_token(raw_token)
    try:
        user_id = uuid.UUID(str(payload["sub"]))
        session_id = uuid.UUID(str(payload["sid"]))
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("Malformed authentication token claims.") from exc

    now = datetime.now(timezone.utc)
    refresh_row = (
        await session.execute(
            select(RefreshSession).where(
                RefreshSession.id == session_id,
                RefreshSession.user_id == user_id,
            )
        )
    ).scalar_one_or_none()

    if refresh_row is None or refresh_row.revoked_at is not None:
        raise UnauthorizedError("Session has been revoked. Please sign in again.")

    expires_at = (
        refresh_row.expires_at
        if refresh_row.expires_at.tzinfo is not None
        else refresh_row.expires_at.replace(tzinfo=timezone.utc)
    )
    if expires_at <= now:
        raise UnauthorizedError("Session has expired. Please sign in again.")

    user = await UserRepository(session).get_hydrated(user_id)
    if user is None:
        raise UnauthorizedError("User account no longer exists.")
    if user.account_status == AccountStatus.SUSPENDED.value:
        raise ForbiddenError("Your account has been suspended. Access is restricted.")

    role_names = {
        assignment.role.name
        for assignment in (user.role_assignments or [])
        if assignment.role is not None
    }
    permission_keys = {
        role_permission.permission.permission_key
        for assignment in (user.role_assignments or [])
        if assignment.role is not None
        for role_permission in (assignment.role.role_permissions or [])
        if role_permission.permission is not None
    }
    return AuthContext(
        user=user,
        session_id=session_id,
        claims=payload,
        role_names=role_names,
        permission_keys=permission_keys,
    )


async def get_current_user(ctx: AuthContext = Depends(get_auth_context)) -> User:
    """Return authenticated non-suspended user, including account-status workflows."""
    return ctx.user


async def get_approved_verified_user(
    ctx: AuthContext = Depends(get_auth_context),
) -> AuthContext:
    """Enforce approved status, email verification, and production administrator MFA."""
    user = ctx.user
    if user.account_status == AccountStatus.PENDING_APPROVAL.value:
        raise ForbiddenError("Your account is pending administrator approval.")
    if user.account_status == AccountStatus.REJECTED.value:
        raise ForbiddenError("Your registration was rejected. Access is not permitted.")
    if user.account_status != AccountStatus.APPROVED.value:
        raise ForbiddenError("Account is not active.")
    if not user.is_email_verified:
        raise ForbiddenError("Email verification is required before accessing protected resources.")

    settings = get_settings()
    is_admin = bool({RoleName.SUPER_ADMIN.value, RoleName.ADMIN.value}.intersection(ctx.role_names))
    if (
        settings.APP_ENV == "production"
        and settings.REQUIRE_ADMIN_MFA_IN_PRODUCTION
        and is_admin
        and not ctx.claims.get("mfa_verified", False)
    ):
        raise ForbiddenError("Administrator MFA verification is required in production.")
    return ctx


def require_roles(
    *allowed_roles: RoleName,
) -> Callable[[AuthContext], Coroutine[Any, Any, AuthContext]]:
    """Dependency factory enforcing approved status and role membership."""
    allowed_set = {role.value for role in allowed_roles}

    async def _guard(ctx: AuthContext = Depends(get_approved_verified_user)) -> AuthContext:
        if not ctx.role_names.intersection(allowed_set):
            raise ForbiddenError("You do not have permission to access this resource.")
        return ctx

    return _guard


def require_permissions(
    *required_perms: PermissionKey,
) -> Callable[[AuthContext], Coroutine[Any, Any, AuthContext]]:
    """Dependency factory enforcing granular RBAC permission keys."""
    required_set = {permission.value for permission in required_perms}

    async def _guard(ctx: AuthContext = Depends(get_approved_verified_user)) -> AuthContext:
        if not required_set.issubset(ctx.permission_keys):
            raise ForbiddenError("Required permission missing for this operation.")
        return ctx

    return _guard
