"""Authentication, registration, email verification, password reset, and MFA endpoints."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, get_auth_context, get_current_user
from app.core.config import get_settings
from app.core.cookies import (
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    enforce_csrf_for_cookie_auth,
    set_auth_cookies,
)
from app.core.exceptions import UnauthorizedError
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AccountStatusResponse,
    AuthSessionPayload,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    MfaSetupResponse,
    MfaVerifyRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    UserRead,
    VerifyEmailRequest,
)
from app.schemas.common import ApiResponse
from app.services.auth_service import AuthService, serialize_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=ApiResponse[UserRead],
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: RegisterRequest,
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[UserRead]:
    """Register a new student account in PENDING_APPROVAL state."""
    user, _raw_token = await AuthService(session).register_student(payload)
    return ApiResponse(
        data=user,
        message=(
            "Your registration has been submitted successfully. "
            "Please verify your email while your account awaits administrator review."
        ),
    )


@router.post("/login", response_model=ApiResponse[AuthSessionPayload])
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[AuthSessionPayload]:
    """Authenticate via email or mobile number and issue HttpOnly access + refresh cookies."""
    settings = get_settings()
    device_info = request.headers.get("User-Agent", "Web Client")
    ip_addr = request.client.host if request.client else None

    (
        user_read,
        access_jwt,
        raw_refresh,
        session_id,
        mfa_required,
        mfa_setup_required,
    ) = await AuthService(session).authenticate(
        payload,
        device_information=device_info,
        ip_address=ip_addr,
    )

    if not mfa_required:
        set_auth_cookies(
            response,
            access_token=access_jwt,
            refresh_token=raw_refresh,
            remember_me=payload.remember_me,
        )

    return ApiResponse(
        data=AuthSessionPayload(
            user=user_read,
            session_id=session_id,
            expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
            mfa_required=mfa_required,
            mfa_setup_required=mfa_setup_required,
        ),
        message="Authenticated successfully.",
    )


@router.post("/refresh", response_model=ApiResponse[AuthSessionPayload])
async def refresh(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[AuthSessionPayload]:
    """Rotate HttpOnly refresh token cookie and issue a fresh access cookie."""
    enforce_csrf_for_cookie_auth(request)
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise UnauthorizedError("Missing refresh session cookie.")

    settings = get_settings()
    ip_addr = request.client.host if request.client else None
    user_read, access_jwt, new_refresh, session_id, remember_me = await AuthService(
        session
    ).refresh_session(raw_refresh, ip_address=ip_addr)

    set_auth_cookies(
        response,
        access_token=access_jwt,
        refresh_token=new_refresh,
        remember_me=remember_me,
    )
    return ApiResponse(
        data=AuthSessionPayload(
            user=user_read,
            session_id=session_id,
            expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        ),
        message="Session refreshed.",
    )


@router.post("/logout", response_model=ApiResponse[dict[str, bool]])
async def logout(
    response: Response,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, bool]]:
    """Revoke active server-side session and clear HttpOnly cookies."""
    await AuthService(session).logout_session(ctx.session_id, ctx.user.id)
    clear_auth_cookies(response)
    return ApiResponse(data={"logged_out": True}, message="Signed out successfully.")


@router.get("/me", response_model=ApiResponse[UserRead])
async def get_me(current_user: User = Depends(get_current_user)) -> ApiResponse[UserRead]:
    """Return authenticated user's profile, roles, permissions, and verification status."""
    return ApiResponse(data=serialize_user(current_user))


@router.get("/account-status", response_model=ApiResponse[AccountStatusResponse])
async def account_status(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[AccountStatusResponse]:
    """Return detailed approval/verification status for Pending Approval and Restricted views."""
    report = await AuthService(session).get_account_status(current_user)
    return ApiResponse(data=report)


@router.post("/verify-email", response_model=ApiResponse[UserRead])
async def verify_email(
    payload: VerifyEmailRequest,
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[UserRead]:
    """Verify user email address using single-use token."""
    user = await AuthService(session).verify_email(payload.token)
    return ApiResponse(data=user, message="Email verified successfully.")


@router.post("/resend-verification", response_model=ApiResponse[dict[str, bool]])
async def resend_verification(
    request: Request,
    payload: ResendVerificationRequest | None = None,
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, bool]]:
    """Resend email verification link without leaking account existence."""
    email = payload.email if payload else None
    current: User | None = None
    if email is None:
        # Attempt optional cookie/header user resolution if already logged in on pending page
        try:
            from app.api.deps import bearer_scheme
            creds = await bearer_scheme(request)
            ctx = await get_auth_context(request=request, credentials=creds, session=session)
            current = ctx.user
        except Exception:
            current = None

    await AuthService(session).resend_verification(user=current, email=email)
    return ApiResponse(
        data={"sent": True},
        message="If an unverified account matches this request, a verification link has been queued.",
    )


@router.post("/forgot-password", response_model=ApiResponse[dict[str, bool]])
async def forgot_password(
    payload: ForgotPasswordRequest,
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, bool]]:
    """Initiate password reset flow with generic response to prevent account enumeration."""
    await AuthService(session).forgot_password(payload.email)
    return ApiResponse(
        data={"accepted": True},
        message="If an account exists for that email address, password reset instructions have been sent.",
    )


@router.post("/reset-password", response_model=ApiResponse[dict[str, bool]])
async def reset_password(
    payload: ResetPasswordRequest,
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, bool]]:
    """Reset password via one-time token and revoke active sessions."""
    await AuthService(session).reset_password(
        payload.token, payload.new_password, payload.confirm_password
    )
    return ApiResponse(data={"reset": True}, message="Password has been reset. Please sign in.")


@router.post("/change-password", response_model=ApiResponse[dict[str, bool]])
async def change_password(
    payload: ChangePasswordRequest,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, bool]]:
    """Change authenticated user's password and sign out other devices."""
    await AuthService(session).change_password(
        user=ctx.user,
        current_session_id=ctx.session_id,
        payload=payload,
    )
    return ApiResponse(
        data={"changed": True},
        message="Password updated. Other device sessions have been signed out.",
    )


@router.post("/mfa/setup", response_model=ApiResponse[MfaSetupResponse])
async def setup_mfa(
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[MfaSetupResponse]:
    """Generate TOTP secret for administrator MFA enrollment."""
    setup_data = await AuthService(session).setup_mfa(ctx.user)
    return ApiResponse(data=setup_data)


@router.post("/mfa/verify", response_model=ApiResponse[dict[str, bool]])
async def verify_mfa(
    payload: MfaVerifyRequest,
    response: Response,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, bool]]:
    """Verify TOTP code and upgrade access cookie to mfa_verified=true."""
    new_access = await AuthService(session).verify_and_enable_mfa(
        ctx.user, payload.code, ctx.session_id
    )
    settings = get_settings()
    response.set_cookie(
        key="tnpsc_access_token",
        value=new_access,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    return ApiResponse(data={"mfa_verified": True}, message="MFA verified.")
