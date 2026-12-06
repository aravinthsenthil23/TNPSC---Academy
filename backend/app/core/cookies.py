"""HttpOnly cookie and double-submit CSRF helpers."""

import secrets

from fastapi import Request, Response

from app.core.config import get_settings
from app.core.exceptions import ForbiddenError

ACCESS_COOKIE_NAME = "tnpsc_access_token"
REFRESH_COOKIE_NAME = "tnpsc_refresh_token"
CSRF_COOKIE_NAME = "tnpsc_csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"

CSRF_EXEMPT_PATHS = {
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/verify-email",
    "/api/v1/auth/forgot-password",
    "/api/v1/auth/reset-password",
    "/api/v1/auth/resend-verification",
}


def set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    remember_me: bool,
) -> str:
    """Set HttpOnly access & refresh cookies plus readable double-submit CSRF token cookie."""
    settings = get_settings()
    csrf_token = secrets.token_urlsafe(24)

    access_max_age = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    refresh_max_age = (
        settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400 if remember_me else 86400
    )

    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
        max_age=access_max_age,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
        max_age=refresh_max_age,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
        max_age=refresh_max_age,
        path="/",
    )
    return csrf_token


def clear_auth_cookies(response: Response) -> None:
    """Expire all authentication and CSRF cookies on logout."""
    settings = get_settings()
    response.delete_cookie(
        key=ACCESS_COOKIE_NAME,
        path="/",
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path="/",
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )


def enforce_csrf_for_cookie_auth(request: Request) -> None:
    """Verify X-CSRF-Token header matches CSRF cookie on unsafe cookie-authenticated requests."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    if request.url.path in CSRF_EXEMPT_PATHS:
        return
    # Explicit Bearer header clients are not vulnerable to ambient browser cookies
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return

    has_auth_cookie = bool(
        request.cookies.get(ACCESS_COOKIE_NAME) or request.cookies.get(REFRESH_COOKIE_NAME)
    )
    if not has_auth_cookie:
        return

    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
    csrf_header = request.headers.get(CSRF_HEADER_NAME)
    if not csrf_cookie or not csrf_header or not secrets.compare_digest(csrf_cookie, csrf_header):
        raise ForbiddenError("CSRF token validation failed.")
