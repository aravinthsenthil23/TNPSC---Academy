"""Enterprise authentication, session rotation, verification, and password reset service."""

from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppException, ConflictError, ForbiddenError, UnauthorizedError
from app.core.rate_limit import LoginRateLimiter
from app.core.security import (
    create_access_token,
    generate_application_reference,
    generate_opaque_token,
    generate_totp_secret,
    get_totp_provisioning_uri,
    hash_password,
    hash_token,
    normalize_indian_mobile,
    validate_password_strength,
    verify_password,
    verify_totp_code,
)
from app.models.audit_log import AuditLog
from app.models.auth_tokens import EmailVerificationToken, PasswordResetToken, RefreshSession
from app.models.examination import PlatformSetting, TargetExamination
from app.models.rbac import RoleName, UserRoleAssignment
from app.models.user import AccountStatus, User, UserApprovalHistory
from app.repositories.audit_repository import RoleRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    AccountStatusResponse,
    ChangePasswordRequest,
    LoginRequest,
    MfaSetupResponse,
    RegisterRequest,
    UserRead,
)
from app.schemas.examination import TargetExaminationRead
from app.services.notification_service import NotificationService


def serialize_user(user: User) -> UserRead:
    """Convert hydrated User ORM entity into safe UserRead schema."""
    role_names: list[str] = []
    perm_set: set[str] = set()
    for assignment in user.role_assignments or []:
        if assignment.role:
            role_names.append(assignment.role.name)
            for rp in assignment.role.role_permissions or []:
                if rp.permission:
                    perm_set.add(rp.permission.permission_key)

    exam_read = (
        TargetExaminationRead.model_validate(user.target_examination)
        if user.target_examination is not None
        else None
    )

    return UserRead(
        id=user.id,
        application_reference=user.application_reference,
        full_name=user.full_name,
        email=user.email,
        mobile_number=user.mobile_number,
        profile_photo_url=user.profile_photo_url,
        district=user.district,
        target_examination_id=user.target_examination_id,
        target_examination=exam_read,
        preferred_language=user.preferred_language,  # type: ignore[arg-type]
        account_status=AccountStatus(user.account_status),
        is_email_verified=user.is_email_verified,
        email_verified_at=user.email_verified_at,
        last_login_at=user.last_login_at,
        rejection_reason=user.rejection_reason,
        mfa_enabled=user.mfa_enabled,
        notification_preferences=user.notification_preferences or {
            "email": True,
            "in_app": True,
            "security_alerts": True,
        },
        roles=sorted(set(role_names)),
        permissions=sorted(perm_set),
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


class AuthService:
    """Orchestrates registration, login, session rotation, MFA, verification, and password resets."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.roles = RoleRepository(session)
        self.notifications = NotificationService(session)
        self.rate_limiter = LoginRateLimiter()
        self.settings = get_settings()

    async def register_student(self, payload: RegisterRequest) -> tuple[UserRead, str]:
        """Validate and register a student in PENDING_APPROVAL state; returns (user, raw_verify_token)."""
        if not payload.accept_terms or not payload.accept_privacy:
            raise AppException(
                "You must accept both the Terms & Conditions and Privacy Policy.",
                status_code=422,
                error_code="POLICY_ACCEPTANCE_REQUIRED",
            )
        if payload.password != payload.confirm_password:
            raise AppException(
                "Password and confirmation password do not match.",
                status_code=422,
                error_code="PASSWORD_MISMATCH",
            )
        validate_password_strength(payload.password)

        normalized_email = payload.email.strip().lower()
        normalized_mobile = normalize_indian_mobile(payload.mobile_number)

        if await self.users.get_by_email(normalized_email) is not None:
            raise ConflictError("An account with this email address already exists.")
        if await self.users.get_by_mobile(normalized_mobile) is not None:
            raise ConflictError("An account with this mobile number already exists.")

        exam = (
            await self.session.execute(
                select(TargetExamination).where(
                    TargetExamination.id == payload.target_examination_id,
                    TargetExamination.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if exam is None:
            raise AppException(
                "Selected target examination is invalid or inactive.",
                status_code=422,
                error_code="INVALID_EXAMINATION",
            )

        student_role = await self.roles.get_by_name(RoleName.STUDENT.value)
        if student_role is None:
            raise AppException(
                "Student role is not initialized. Run database migrations.",
                status_code=500,
                error_code="RBAC_NOT_INITIALIZED",
            )

        now = datetime.now(timezone.utc)
        app_ref = generate_application_reference()

        user = User(
            application_reference=app_ref,
            full_name=payload.full_name.strip(),
            email=normalized_email,
            mobile_number=normalized_mobile,
            password_hash=hash_password(payload.password),
            district=payload.district.strip() if payload.district else None,
            target_examination_id=exam.id,
            preferred_language=payload.preferred_language.value,
            account_status=AccountStatus.PENDING_APPROVAL.value,
            is_email_verified=False,
            terms_accepted_at=now,
            privacy_accepted_at=now,
        )
        self.session.add(user)
        await self.session.flush()

        self.session.add(UserRoleAssignment(user_id=user.id, role_id=student_role.id))
        self.session.add(
            UserApprovalHistory(
                user_id=user.id,
                previous_status="NEW",
                new_status=AccountStatus.PENDING_APPROVAL.value,
                action_by=user.id,
                reason="Initial student registration",
            )
        )

        raw_verify_token = generate_opaque_token()
        self.session.add(
            EmailVerificationToken(
                user_id=user.id,
                token_hash=hash_token(raw_verify_token),
                target_email=user.email,
                expires_at=now + timedelta(hours=self.settings.EMAIL_VERIFICATION_EXPIRE_HOURS),
            )
        )

        verify_url = f"{self.settings.FRONTEND_URL.rstrip('/')}/verify-email?token={raw_verify_token}"
        await self.notifications.notify_user(
            user=user,
            notification_type="welcome_verification",
            title_en="Registration Submitted — Verify Your Email",
            title_ta="பதிவு சமர்ப்பிக்கப்பட்டது — மின்னஞ்சலைச் சரிபார்க்கவும்",
            body_en=(
                f"Application {app_ref} received. Please verify your email and wait for administrator approval."
            ),
            body_ta=(
                f"விண்ணப்ப எண் {app_ref} பெறப்பட்டது. உங்கள் மின்னஞ்சலைச் சரிபார்த்து நிர்வாகி ஒப்புதலுக்காகக் காத்திருக்கவும்."
            ),
            email_template="welcome_verification",
            email_context={"app_ref": app_ref, "action_url": verify_url},
            send_email=True,
        )

        # Notify active administrators of new pending registration
        admins = await self.users.list_users_with_role(RoleName.SUPER_ADMIN.value)
        admins += await self.users.list_users_with_role(RoleName.ADMIN.value)
        seen_admin_ids: set[uuid.UUID] = set()
        for admin in admins:
            if admin.id in seen_admin_ids:
                continue
            seen_admin_ids.add(admin.id)
            await self.notifications.notify_user(
                user=admin,
                notification_type="admin_approval_queue",
                title_en="New Student Registration Pending Review",
                title_ta="புதிய மாணவர் பதிவு ஆய்விற்காகக் காத்திருக்கிறது",
                body_en=f"{user.full_name} ({app_ref}) registered for {exam.name_en}.",
                body_ta=f"{user.full_name} ({app_ref}) {exam.name_ta} தேர்வுக்காகப் பதிவு செய்துள்ளார்.",
                send_email=False,
            )

        self.session.add(
            AuditLog(
                actor_user_id=user.id,
                action="USER_REGISTERED",
                resource_type="user",
                resource_id=str(user.id),
                sanitized_metadata={
                    "application_reference": app_ref,
                    "target_exam": exam.code,
                    "preferred_language": user.preferred_language,
                },
            )
        )
        await self.session.commit()
        hydrated = await self.users.get_hydrated(user.id)
        assert hydrated is not None
        return serialize_user(hydrated), raw_verify_token

    async def authenticate(
        self,
        payload: LoginRequest,
        *,
        device_information: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[UserRead, str, str, uuid.UUID, bool, bool]:
        """Authenticate email/mobile + password; returns (user, access_jwt, refresh_tok, sid, mfa_req, mfa_setup_req)."""
        raw_identifier = payload.identifier.strip()
        lookup_identifier = raw_identifier
        if "@" not in raw_identifier:
            try:
                lookup_identifier = normalize_indian_mobile(raw_identifier)
            except AppException:
                # Keep generic auth error below to prevent enumeration
                lookup_identifier = raw_identifier

        rate_key = f"{lookup_identifier.lower()}:{ip_address or 'unknown'}"
        await self.rate_limiter.check_allowed(rate_key)

        user = await self.users.get_by_identifier(lookup_identifier)
        now = datetime.now(timezone.utc)

        if user is not None and user.locked_until is not None:
            locked_until = (
                user.locked_until
                if user.locked_until.tzinfo is not None
                else user.locked_until.replace(tzinfo=timezone.utc)
            )
            if locked_until > now:
                raise AppException(
                    "Account temporarily locked due to repeated failed login attempts.",
                    status_code=429,
                    error_code="ACCOUNT_LOCKED",
                )

        if user is None or not verify_password(payload.password, user.password_hash):
            await self.rate_limiter.record_failure(rate_key)
            if user is not None:
                user.failed_login_attempts += 1
                if user.failed_login_attempts >= self.settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS:
                    user.locked_until = now + timedelta(
                        seconds=self.settings.LOGIN_LOCKOUT_SECONDS
                    )
                    await self.notifications.notify_user(
                        user=user,
                        notification_type="security_alert",
                        title_en="Temporary Account Lockout",
                        title_ta="தற்காலிக கணக்கு பூட்டு",
                        body_en="Multiple failed sign-in attempts triggered a temporary lockout.",
                        body_ta="பல தோல்வியடைந்த உள்நுழைவு முயற்சிகள் காரணமாக கணக்கு தற்காலிகமாகப் பூட்டப்பட்டது.",
                        email_template="security_alert",
                        email_context={"reason": "Multiple failed sign-in attempts"},
                        send_email=True,
                    )
                self.session.add(
                    AuditLog(
                        actor_user_id=user.id,
                        action="AUTH_LOGIN_FAILED",
                        resource_type="user",
                        resource_id=str(user.id),
                        sanitized_metadata={"ip_address": ip_address},
                    )
                )
                await self.session.commit()
            raise UnauthorizedError("Invalid credentials.")

        await self.rate_limiter.reset(rate_key)
        user_read = serialize_user(user)
        is_admin_role = bool(
            {RoleName.SUPER_ADMIN.value, RoleName.ADMIN.value}.intersection(user_read.roles)
        )

        # Enforce MFA for production admin accounts
        mfa_verified = True
        mfa_required = False
        mfa_setup_required = False
        if (
            self.settings.APP_ENV == "production"
            and self.settings.REQUIRE_ADMIN_MFA_IN_PRODUCTION
            and is_admin_role
        ):
            if not user.mfa_enabled or not user.mfa_secret:
                mfa_verified = False
                mfa_setup_required = True
            elif not payload.mfa_code or not verify_totp_code(user.mfa_secret, payload.mfa_code):
                mfa_verified = False
                mfa_required = True

        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = now

        raw_refresh = generate_opaque_token(48)
        ttl_days = self.settings.REFRESH_TOKEN_EXPIRE_DAYS if payload.remember_me else 1
        session_row = RefreshSession(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            device_information=(device_information or "Web Client")[:250],
            ip_address=ip_address,
            remember_me=payload.remember_me,
            expires_at=now + timedelta(days=ttl_days),
            last_used_at=now,
            # Do not leave an active refresh session when MFA verification is still pending
            revoked_at=now if mfa_required else None,
        )
        self.session.add(session_row)
        await self.session.flush()

        access_jwt = create_access_token(
            str(user.id),
            session_id=str(session_row.id),
            roles=user_read.roles,
            permissions=user_read.permissions,
            account_status=user.account_status,
            email_verified=user.is_email_verified,
            mfa_verified=mfa_verified,
        )

        self.session.add(
            AuditLog(
                actor_user_id=user.id,
                action="AUTH_LOGIN_SUCCESS",
                resource_type="session",
                resource_id=str(session_row.id),
                sanitized_metadata={"ip_address": ip_address, "mfa_verified": mfa_verified},
            )
        )
        await self.session.commit()
        return user_read, access_jwt, raw_refresh, session_row.id, mfa_required, mfa_setup_required

    async def refresh_session(
        self, raw_refresh_token: str, *, ip_address: str | None = None
    ) -> tuple[UserRead, str, str, uuid.UUID, bool]:
        """Rotate refresh token and issue a fresh short-lived access JWT."""
        token_digest = hash_token(raw_refresh_token)
        session_row = (
            await self.session.execute(
                select(RefreshSession).where(RefreshSession.token_hash == token_digest)
            )
        ).scalar_one_or_none()

        now = datetime.now(timezone.utc)
        if session_row is None:
            raise UnauthorizedError("Invalid or expired refresh session.")

        if session_row.revoked_at is not None:
            # Refresh token reuse detected — revoke all active sessions for the account
            await self.session.execute(
                update(RefreshSession)
                .where(
                    RefreshSession.user_id == session_row.user_id,
                    RefreshSession.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
            self.session.add(
                AuditLog(
                    actor_user_id=session_row.user_id,
                    action="SECURITY_REFRESH_REUSE_DETECTED",
                    resource_type="session",
                    resource_id=str(session_row.id),
                    sanitized_metadata={"ip_address": ip_address},
                )
            )
            await self.session.commit()
            raise UnauthorizedError("Session has been revoked due to token reuse.")

        expires_at = (
            session_row.expires_at
            if session_row.expires_at.tzinfo is not None
            else session_row.expires_at.replace(tzinfo=timezone.utc)
        )
        if expires_at <= now:
            raise UnauthorizedError("Refresh session expired. Please sign in again.")

        user = await self.users.get_hydrated(session_row.user_id)
        if user is None or user.account_status == AccountStatus.SUSPENDED.value:
            session_row.revoked_at = now
            await self.session.commit()
            raise ForbiddenError("Account is suspended or unavailable.")

        new_raw_refresh = generate_opaque_token(48)
        session_row.token_hash = hash_token(new_raw_refresh)
        session_row.last_used_at = now

        user_read = serialize_user(user)
        is_admin_role = bool(
            {RoleName.SUPER_ADMIN.value, RoleName.ADMIN.value}.intersection(user_read.roles)
        )
        mfa_verified = not (
            self.settings.APP_ENV == "production"
            and self.settings.REQUIRE_ADMIN_MFA_IN_PRODUCTION
            and is_admin_role
            and (not user.mfa_enabled or not user.mfa_secret)
        )
        access_jwt = create_access_token(
            str(user.id),
            session_id=str(session_row.id),
            roles=user_read.roles,
            permissions=user_read.permissions,
            account_status=user.account_status,
            email_verified=user.is_email_verified,
            mfa_verified=mfa_verified,
        )
        await self.session.commit()
        return user_read, access_jwt, new_raw_refresh, session_row.id, session_row.remember_me

    async def logout_session(self, session_id: uuid.UUID, actor_id: uuid.UUID) -> None:
        """Revoke the current refresh session server-side."""
        now = datetime.now(timezone.utc)
        await self.session.execute(
            update(RefreshSession)
            .where(RefreshSession.id == session_id, RefreshSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="AUTH_LOGOUT",
                resource_type="session",
                resource_id=str(session_id),
            )
        )
        await self.session.commit()

    async def verify_email(self, raw_token: str) -> UserRead:
        """Validate a single-use email verification token and mark user email verified."""
        token_digest = hash_token(raw_token.strip())
        record = (
            await self.session.execute(
                select(EmailVerificationToken).where(
                    EmailVerificationToken.token_hash == token_digest
                )
            )
        ).scalar_one_or_none()

        now = datetime.now(timezone.utc)
        if record is None or record.used_at is not None:
            raise AppException(
                "Invalid or already used email verification token.",
                status_code=400,
                error_code="INVALID_VERIFICATION_TOKEN",
            )
        exp = (
            record.expires_at
            if record.expires_at.tzinfo is not None
            else record.expires_at.replace(tzinfo=timezone.utc)
        )
        if exp <= now:
            raise AppException(
                "Email verification token has expired. Request a new verification link.",
                status_code=400,
                error_code="EXPIRED_VERIFICATION_TOKEN",
            )

        user = await self.users.get_hydrated(record.user_id)
        if user is None:
            raise AppException("User account not found.", status_code=404, error_code="NOT_FOUND")

        record.used_at = now
        if record.target_email and record.target_email != user.email:
            user.email = record.target_email
        user.is_email_verified = True
        user.email_verified_at = now

        self.session.add(
            AuditLog(
                actor_user_id=user.id,
                action="EMAIL_VERIFIED",
                resource_type="user",
                resource_id=str(user.id),
            )
        )
        await self.session.commit()
        hydrated = await self.users.get_hydrated(user.id)
        assert hydrated is not None
        return serialize_user(hydrated)

    async def resend_verification(
        self, *, user: User | None = None, email: str | None = None
    ) -> str | None:
        """Issue a fresh email verification token without revealing missing accounts."""
        target = user
        if target is None and email:
            target = await self.users.get_by_email(email)
        if target is None or target.is_email_verified:
            return None

        now = datetime.now(timezone.utc)
        raw_token = generate_opaque_token()
        self.session.add(
            EmailVerificationToken(
                user_id=target.id,
                token_hash=hash_token(raw_token),
                target_email=target.email,
                expires_at=now + timedelta(hours=self.settings.EMAIL_VERIFICATION_EXPIRE_HOURS),
            )
        )
        verify_url = f"{self.settings.FRONTEND_URL.rstrip('/')}/verify-email?token={raw_token}"
        await self.notifications.notify_user(
            user=target,
            notification_type="email_verification",
            title_en="Verify Your Email Address",
            title_ta="உங்கள் மின்னஞ்சல் முகவரியைச் சரிபார்க்கவும்",
            body_en="A new email verification link has been sent to your email address.",
            body_ta="புதிய மின்னஞ்சல் சரிபார்ப்பு இணைப்பு உங்கள் மின்னஞ்சலுக்கு அனுப்பப்பட்டுள்ளது.",
            email_template="welcome_verification",
            email_context={
                "app_ref": target.application_reference or "-",
                "action_url": verify_url,
            },
            send_email=True,
        )
        await self.session.commit()
        return raw_token

    async def forgot_password(self, email: str) -> str | None:
        """Create a single-use password reset token if account exists (always generic response)."""
        user = await self.users.get_by_email(email)
        if user is None:
            return None

        now = datetime.now(timezone.utc)
        raw_token = generate_opaque_token()
        self.session.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_token),
                expires_at=now + timedelta(minutes=self.settings.PASSWORD_RESET_EXPIRE_MINUTES),
            )
        )
        reset_url = f"{self.settings.FRONTEND_URL.rstrip('/')}/reset-password?token={raw_token}"
        await self.notifications.notify_user(
            user=user,
            notification_type="password_reset",
            title_en="Password Reset Requested",
            title_ta="கடவுச்சொல் மீட்டமைப்பு கோரப்பட்டது",
            body_en="Use the link sent to your email to reset your password within 30 minutes.",
            body_ta="30 நிமிடங்களுக்குள் கடவுச்சொல்லை மீட்டமைக்க உங்கள் மின்னஞ்சலில் உள்ள இணைப்பைப் பயன்படுத்தவும்.",
            email_template="password_reset",
            email_context={"action_url": reset_url},
            send_email=True,
        )
        self.session.add(
            AuditLog(
                actor_user_id=user.id,
                action="PASSWORD_RESET_REQUESTED",
                resource_type="user",
                resource_id=str(user.id),
            )
        )
        await self.session.commit()
        return raw_token

    async def reset_password(self, raw_token: str, new_password: str, confirm_password: str) -> None:
        """Reset password using one-time token and revoke all active sessions."""
        if new_password != confirm_password:
            raise AppException(
                "New password and confirmation do not match.",
                status_code=422,
                error_code="PASSWORD_MISMATCH",
            )
        validate_password_strength(new_password)

        token_digest = hash_token(raw_token.strip())
        record = (
            await self.session.execute(
                select(PasswordResetToken).where(PasswordResetToken.token_hash == token_digest)
            )
        ).scalar_one_or_none()

        now = datetime.now(timezone.utc)
        if record is None or record.used_at is not None:
            raise AppException(
                "Invalid or already used password reset token.",
                status_code=400,
                error_code="INVALID_RESET_TOKEN",
            )
        exp = (
            record.expires_at
            if record.expires_at.tzinfo is not None
            else record.expires_at.replace(tzinfo=timezone.utc)
        )
        if exp <= now:
            raise AppException(
                "Password reset token has expired.",
                status_code=400,
                error_code="EXPIRED_RESET_TOKEN",
            )

        user = await self.users.get_hydrated(record.user_id)
        if user is None:
            raise AppException("User not found.", status_code=404, error_code="NOT_FOUND")

        record.used_at = now
        user.password_hash = hash_password(new_password)
        user.failed_login_attempts = 0
        user.locked_until = None

        await self.session.execute(
            update(RefreshSession)
            .where(RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )

        await self.notifications.notify_user(
            user=user,
            notification_type="password_changed",
            title_en="Password Changed",
            title_ta="கடவுச்சொல் மாற்றப்பட்டது",
            body_en="Your password was reset successfully and all active sessions were signed out.",
            body_ta="உங்கள் கடவுச்சொல் வெற்றிகரமாக மாற்றப்பட்டு அனைத்து அமர்வுகளும் வெளியேற்றப்பட்டன.",
            email_template="password_changed",
            send_email=True,
        )
        self.session.add(
            AuditLog(
                actor_user_id=user.id,
                action="PASSWORD_RESET_COMPLETED",
                resource_type="user",
                resource_id=str(user.id),
            )
        )
        await self.session.commit()

    async def change_password(
        self,
        *,
        user: User,
        current_session_id: uuid.UUID,
        payload: ChangePasswordRequest,
    ) -> None:
        """Change password for an authenticated user and revoke other device sessions."""
        if not verify_password(payload.current_password, user.password_hash):
            raise UnauthorizedError("Current password is incorrect.")
        if payload.new_password != payload.confirm_password:
            raise AppException(
                "New password and confirmation do not match.",
                status_code=422,
                error_code="PASSWORD_MISMATCH",
            )
        validate_password_strength(payload.new_password)

        now = datetime.now(timezone.utc)
        user.password_hash = hash_password(payload.new_password)

        await self.session.execute(
            update(RefreshSession)
            .where(
                RefreshSession.user_id == user.id,
                RefreshSession.id != current_session_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await self.notifications.notify_user(
            user=user,
            notification_type="password_changed",
            title_en="Password Updated",
            title_ta="கடவுச்சொல் புதுப்பிக்கப்பட்டது",
            body_en="Your account password was changed and other sessions were signed out.",
            body_ta="உங்கள் கணக்கு கடவுச்சொல் மாற்றப்பட்டு பிற சாதன அமர்வுகள் வெளியேற்றப்பட்டன.",
            email_template="password_changed",
            send_email=True,
        )
        self.session.add(
            AuditLog(
                actor_user_id=user.id,
                action="PASSWORD_CHANGED",
                resource_type="user",
                resource_id=str(user.id),
            )
        )
        await self.session.commit()

    async def get_account_status(self, user: User) -> AccountStatusResponse:
        """Return status view payload including optional admin-configured estimated wait text."""
        setting = (
            await self.session.execute(
                select(PlatformSetting).where(PlatformSetting.key == "approval_estimated_time_text")
            )
        ).scalar_one_or_none()
        est_text = (
            setting.value.strip()
            if setting and setting.value.strip()
            else self.settings.APPROVAL_ESTIMATED_TIME_TEXT.strip() or None
        )
        return AccountStatusResponse(
            application_reference=user.application_reference,
            full_name=user.full_name,
            email=user.email,
            account_status=AccountStatus(user.account_status),
            is_email_verified=user.is_email_verified,
            rejection_reason=user.rejection_reason,
            registered_at=user.created_at,
            estimated_approval_time=est_text,
        )

    async def setup_mfa(self, user: User) -> MfaSetupResponse:
        """Generate and store a pending TOTP secret for an administrator."""
        secret = generate_totp_secret()
        user.mfa_secret = secret
        await self.session.commit()
        return MfaSetupResponse(
            secret=secret,
            provisioning_uri=get_totp_provisioning_uri(secret, user.email),
        )

    async def verify_and_enable_mfa(self, user: User, code: str, session_id: uuid.UUID) -> str:
        """Verify TOTP code, enable MFA, and issue fresh MFA-verified access token."""
        if not user.mfa_secret or not verify_totp_code(user.mfa_secret, code):
            raise UnauthorizedError("Invalid authentication code.")
        user.mfa_enabled = True
        self.session.add(
            AuditLog(
                actor_user_id=user.id,
                action="MFA_VERIFIED_ENABLED",
                resource_type="user",
                resource_id=str(user.id),
            )
        )
        await self.session.commit()
        hydrated = await self.users.get_hydrated(user.id)
        assert hydrated is not None
        user_read = serialize_user(hydrated)
        return create_access_token(
            str(hydrated.id),
            session_id=str(session_id),
            roles=user_read.roles,
            permissions=user_read.permissions,
            account_status=hydrated.account_status,
            email_verified=hydrated.is_email_verified,
            mfa_verified=True,
        )
