"""Authentication, registration, MFA, and notification schemas."""

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import AccountStatus, PreferredLanguage
from app.schemas.examination import TargetExaminationRead


class NotificationPreferences(BaseModel):
    """Per-user notification channel preferences."""

    email: bool = True
    in_app: bool = True
    security_alerts: bool = True


class UserRead(BaseModel):
    """Public/authenticated user representation (never includes password hash or MFA secret)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application_reference: str | None = None
    full_name: str
    email: EmailStr
    mobile_number: str | None = None
    profile_photo_url: str | None = None
    district: str | None = None
    target_examination_id: uuid.UUID | None = None
    target_examination: TargetExaminationRead | None = None
    preferred_language: PreferredLanguage
    account_status: AccountStatus
    is_email_verified: bool
    email_verified_at: datetime | None = None
    last_login_at: datetime | None = None
    rejection_reason: str | None = None
    mfa_enabled: bool = False
    notification_preferences: dict[str, bool] = Field(
        default_factory=lambda: {"email": True, "in_app": True, "security_alerts": True}
    )
    roles: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class RegisterRequest(BaseModel):
    """Student registration payload (role/status cannot be chosen by registrant)."""

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    mobile_number: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)
    district: str | None = Field(default=None, max_length=100)
    target_examination_id: uuid.UUID
    preferred_language: PreferredLanguage = PreferredLanguage.EN
    accept_terms: bool
    accept_privacy: bool


class LoginRequest(BaseModel):
    """Email or mobile number login payload."""

    identifier: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False
    mfa_code: str | None = Field(default=None, max_length=12)


class AuthSessionPayload(BaseModel):
    """Session summary returned on login/refresh (tokens placed in HttpOnly cookies)."""

    user: UserRead
    session_id: uuid.UUID
    expires_in_minutes: int
    mfa_required: bool = False
    mfa_setup_required: bool = False


class VerifyEmailRequest(BaseModel):
    """Email verification token submission."""

    token: str = Field(min_length=10, max_length=256)


class ResendVerificationRequest(BaseModel):
    """Resend verification email payload (optional when authenticated)."""

    email: EmailStr | None = None


class ForgotPasswordRequest(BaseModel):
    """Forgot password request payload."""

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Reset password using one-time token."""

    token: str = Field(min_length=10, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    """Authenticated password change payload."""

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class AccountStatusResponse(BaseModel):
    """Detailed status payload for Pending Approval / Rejected / Suspended views."""

    application_reference: str | None = None
    full_name: str
    email: EmailStr
    account_status: AccountStatus
    is_email_verified: bool
    rejection_reason: str | None = None
    registered_at: datetime
    estimated_approval_time: str | None = None


class MfaSetupResponse(BaseModel):
    """TOTP MFA enrollment data."""

    secret: str
    provisioning_uri: str


class MfaVerifyRequest(BaseModel):
    """Verify TOTP code to activate or pass MFA."""

    code: str = Field(min_length=6, max_length=12)


class NotificationRead(BaseModel):
    """Notification item returned to client."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    notification_type: str
    title: str
    message: str
    title_en: str | None = None
    title_ta: str | None = None
    body_en: str | None = None
    body_ta: str | None = None
    is_read: bool
    created_at: datetime
    read_at: datetime | None = None


class NotificationListResponse(BaseModel):
    """Paginated notification list with unread count."""

    items: list[NotificationRead]
    total: int
    unread_count: int
