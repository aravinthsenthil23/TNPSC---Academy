"""User, approval history, and security token/session ORM models."""

from datetime import datetime
from enum import StrEnum
import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.examination import TargetExamination
from app.models.rbac import UserRoleAssignment


class AccountStatus(StrEnum):
    """Account approval lifecycle states."""

    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


class PreferredLanguage(StrEnum):
    """Supported user language preferences."""

    EN = "en"
    TA = "ta"
    BOTH = "both"


def default_notification_preferences() -> dict[str, bool]:
    """Default per-user notification channel preferences."""
    return {"email": True, "in_app": True, "security_alerts": True}


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Core user account entity for TNPSC AI Academy."""

    __tablename__ = "users"

    application_reference: Mapped[str | None] = mapped_column(
        String(32), unique=True, index=True, nullable=True
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    mobile_number: Mapped[str | None] = mapped_column(
        String(20), unique=True, index=True, nullable=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    profile_photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    target_examination_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("target_examinations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    preferred_language: Mapped[str] = mapped_column(
        String(16), default=PreferredLanguage.EN.value, nullable=False
    )
    account_status: Mapped[str] = mapped_column(
        String(32), default=AccountStatus.PENDING_APPROVAL.value, nullable=False, index=True
    )
    is_email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notification_preferences: Mapped[dict[str, bool]] = mapped_column(
        JSON, default=default_notification_preferences, nullable=False
    )
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mfa_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    terms_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    privacy_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    target_examination: Mapped[TargetExamination | None] = relationship()
    role_assignments: Mapped[list[UserRoleAssignment]] = relationship(
        foreign_keys=[UserRoleAssignment.user_id],
        cascade="all, delete-orphan",
    )
    approval_history: Mapped[list["UserApprovalHistory"]] = relationship(
        foreign_keys="UserApprovalHistory.user_id",
        cascade="all, delete-orphan",
        order_by="UserApprovalHistory.created_at.desc()",
    )


class UserApprovalHistory(UUIDPrimaryKeyMixin, Base):
    """Immutable log of account approval/rejection/suspension transitions."""

    __tablename__ = "user_approval_history"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    action_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
