"""Self-service user profile, photo upload, and session management service."""

from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.core.security import generate_opaque_token, hash_token, normalize_indian_mobile
from app.models.audit_log import AuditLog
from app.models.auth_tokens import EmailVerificationToken, RefreshSession
from app.models.examination import TargetExamination
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import UserRead
from app.schemas.user import ActiveSessionRead, UserSelfUpdateRequest
from app.services.auth_service import serialize_user
from app.services.notification_service import NotificationService
from app.services.storage_service import StorageService


class UserService:
    """Service for authenticated student/staff profile and session operations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.notifications = NotificationService(session)
        self.storage = StorageService()
        self.settings = get_settings()

    async def update_own_profile(
        self, *, user: User, payload: UserSelfUpdateRequest
    ) -> tuple[UserRead, bool]:
        """Update permitted self-profile fields; email changes require re-verification."""
        verification_triggered = False

        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()
        if payload.district is not None:
            user.district = payload.district.strip() or None
        if payload.preferred_language is not None:
            user.preferred_language = payload.preferred_language.value
        if payload.notification_preferences is not None:
            user.notification_preferences = payload.notification_preferences.model_dump()

        if payload.target_examination_id is not None:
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
                    "Invalid examination track.",
                    status_code=422,
                    error_code="INVALID_EXAMINATION",
                )
            user.target_examination_id = exam.id

        if payload.mobile_number is not None:
            normalized = normalize_indian_mobile(payload.mobile_number)
            if normalized != user.mobile_number:
                existing_phone = await self.users.get_by_mobile(normalized)
                if existing_phone is not None and existing_phone.id != user.id:
                    raise ConflictError("This mobile number is already registered.")
                user.mobile_number = normalized

        if payload.email is not None:
            new_email = payload.email.strip().lower()
            if new_email != user.email:
                existing_email = await self.users.get_by_email(new_email)
                if existing_email is not None and existing_email.id != user.id:
                    raise ConflictError("This email address is already registered.")

                user.email = new_email
                user.is_email_verified = False
                user.email_verified_at = None
                raw_token = generate_opaque_token()
                now = datetime.now(timezone.utc)
                self.session.add(
                    EmailVerificationToken(
                        user_id=user.id,
                        token_hash=hash_token(raw_token),
                        target_email=new_email,
                        expires_at=now
                        + timedelta(hours=self.settings.EMAIL_VERIFICATION_EXPIRE_HOURS),
                    )
                )
                verify_url = (
                    f"{self.settings.FRONTEND_URL.rstrip('/')}/verify-email?token={raw_token}"
                )
                await self.notifications.notify_user(
                    user=user,
                    notification_type="email_verification",
                    title_en="Verify Your Updated Email",
                    title_ta="உங்கள் புதிய மின்னஞ்சலைச் சரிபார்க்கவும்",
                    body_en="Email address updated. Verify your new address to retain full access.",
                    body_ta="மின்னஞ்சல் மாற்றப்பட்டது. முழு அணுகலைப் பெற புதிய மின்னஞ்சலைச் சரிபார்க்கவும்.",
                    email_template="welcome_verification",
                    email_context={
                        "app_ref": user.application_reference or "-",
                        "action_url": verify_url,
                    },
                    send_email=True,
                )
                verification_triggered = True

        self.session.add(
            AuditLog(
                actor_user_id=user.id,
                action="PROFILE_UPDATED",
                resource_type="user",
                resource_id=str(user.id),
                sanitized_metadata={"email_reverification_triggered": verification_triggered},
            )
        )
        await self.session.commit()
        hydrated = await self.users.get_hydrated(user.id)
        assert hydrated is not None
        return serialize_user(hydrated), verification_triggered

    async def upload_profile_photo(self, *, user: User, content: bytes) -> UserRead:
        """Validate image bytes and persist profile photo path."""
        photo_url = self.storage.upload_profile_photo(user.id, content)
        user.profile_photo_url = photo_url
        self.session.add(
            AuditLog(
                actor_user_id=user.id,
                action="PROFILE_PHOTO_UPDATED",
                resource_type="user",
                resource_id=str(user.id),
            )
        )
        await self.session.commit()
        hydrated = await self.users.get_hydrated(user.id)
        assert hydrated is not None
        return serialize_user(hydrated)

    async def list_sessions(
        self, *, user_id: uuid.UUID, current_session_id: uuid.UUID
    ) -> list[ActiveSessionRead]:
        """List active sessions for the current user."""
        rows = await self.users.list_active_sessions(user_id, datetime.now(timezone.utc))
        items: list[ActiveSessionRead] = []
        for row in rows:
            item = ActiveSessionRead.model_validate(row)
            item.is_current = row.id == current_session_id
            items.append(item)
        return items

    async def revoke_own_session(
        self, *, user_id: uuid.UUID, session_id: uuid.UUID
    ) -> None:
        """Revoke a session belonging strictly to the authenticated user."""
        now = datetime.now(timezone.utc)
        res = await self.session.execute(
            update(RefreshSession)
            .where(
                RefreshSession.id == session_id,
                RefreshSession.user_id == user_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        if (res.rowcount or 0) == 0:
            raise NotFoundError("Active session not found.")

        self.session.add(
            AuditLog(
                actor_user_id=user_id,
                action="SESSION_REVOKED",
                resource_type="session",
                resource_id=str(session_id),
            )
        )
        await self.session.commit()

    async def revoke_other_sessions(
        self, *, user_id: uuid.UUID, current_session_id: uuid.UUID
    ) -> int:
        """Logout from all other devices except the current session."""
        now = datetime.now(timezone.utc)
        res = await self.session.execute(
            update(RefreshSession)
            .where(
                RefreshSession.user_id == user_id,
                RefreshSession.id != current_session_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        count = int(res.rowcount or 0)
        self.session.add(
            AuditLog(
                actor_user_id=user_id,
                action="OTHER_SESSIONS_REVOKED",
                resource_type="user",
                resource_id=str(user_id),
                sanitized_metadata={"revoked_count": count},
            )
        )
        await self.session.commit()
        return count
