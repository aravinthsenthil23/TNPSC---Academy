"""Role-Based Access Control (RBAC) ORM models."""

from datetime import datetime
from enum import StrEnum
import uuid

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin, utc_now


class RoleName(StrEnum):
    """Canonical RBAC role names."""

    SUPER_ADMIN = "SUPER_ADMIN"
    ADMIN = "ADMIN"
    CONTENT_MANAGER = "CONTENT_MANAGER"
    STUDENT = "STUDENT"


class PermissionKey(StrEnum):
    """Granular permission keys enforced by backend authorization dependencies."""

    SYSTEM_CONFIG = "system:config"
    MANAGE_ADMINS = "admin:manage_roles"
    VIEW_AUDIT_LOGS = "audit:read"
    VIEW_REPORTS = "reports:read"
    APPROVE_USERS = "users:approve"
    MANAGE_USERS = "users:manage"
    SUSPEND_USERS = "users:suspend"
    MANAGE_EXAMS = "exams:manage"
    VIEW_TEST_RESULTS = "results:read"
    MANAGE_CONTENT = "content:manage"
    MANAGE_QUESTION_BANK = "question_bank:manage"
    MANAGE_PYQ = "pyq:manage"
    REVIEW_AI_CONTENT = "ai_content:review"
    ACCESS_STUDENT_LEARNING = "student:learning"
    ATTEND_MOCK_TESTS = "student:mock_tests"
    ACCESS_AI_COPILOT = "student:ai_copilot"
    MANAGE_OWN_PROFILE = "profile:manage_own"


ROLE_PERMISSION_MAP: dict[RoleName, tuple[str, list[PermissionKey]]] = {
    RoleName.SUPER_ADMIN: (
        "Complete platform administration, role governance, system config, and audit access",
        list(PermissionKey),
    ),
    RoleName.ADMIN: (
        "Student approval, user management, exam management, and educational content oversight",
        [
            PermissionKey.VIEW_AUDIT_LOGS,
            PermissionKey.VIEW_REPORTS,
            PermissionKey.APPROVE_USERS,
            PermissionKey.MANAGE_USERS,
            PermissionKey.SUSPEND_USERS,
            PermissionKey.MANAGE_EXAMS,
            PermissionKey.VIEW_TEST_RESULTS,
            PermissionKey.MANAGE_CONTENT,
            PermissionKey.MANAGE_QUESTION_BANK,
            PermissionKey.MANAGE_PYQ,
            PermissionKey.REVIEW_AI_CONTENT,
            PermissionKey.MANAGE_OWN_PROFILE,
        ],
    ),
    RoleName.CONTENT_MANAGER: (
        "Study materials, question banks, previous year papers, and AI content review",
        [
            PermissionKey.MANAGE_CONTENT,
            PermissionKey.MANAGE_QUESTION_BANK,
            PermissionKey.MANAGE_PYQ,
            PermissionKey.REVIEW_AI_CONTENT,
            PermissionKey.MANAGE_OWN_PROFILE,
        ],
    ),
    RoleName.STUDENT: (
        "Approved aspirant learning access, mock tests, AI copilot, and personal profile",
        [
            PermissionKey.ACCESS_STUDENT_LEARNING,
            PermissionKey.ATTEND_MOCK_TESTS,
            PermissionKey.ACCESS_AI_COPILOT,
            PermissionKey.MANAGE_OWN_PROFILE,
        ],
    ),
}


class Role(UUIDPrimaryKeyMixin, Base):
    """RBAC Role entity."""

    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    role_permissions: Mapped[list["RolePermission"]] = relationship(
        back_populates="role", cascade="all, delete-orphan"
    )


class Permission(UUIDPrimaryKeyMixin, Base):
    """Granular RBAC permission entity."""

    __tablename__ = "permissions"

    permission_key: Mapped[str] = mapped_column(
        String(100), unique=True, index=True, nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class RolePermission(Base):
    """Many-to-many mapping between roles and permissions."""

    __tablename__ = "role_permissions"

    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    )
    permission_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
    )

    role: Mapped[Role] = relationship(back_populates="role_permissions")
    permission: Mapped[Permission] = relationship()


class UserRoleAssignment(UUIDPrimaryKeyMixin, Base):
    """User-to-role assignment with assigner audit metadata."""

    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_user_roles_user_role"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("roles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    role: Mapped[Role] = relationship()
