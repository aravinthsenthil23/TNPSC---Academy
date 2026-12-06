"""User, approval history, and session persistence repository."""

from datetime import datetime
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.auth_tokens import RefreshSession
from app.models.rbac import Role, RolePermission, UserRoleAssignment
from app.models.user import AccountStatus, User, UserApprovalHistory
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """Data access methods for User entities, roles, and sessions."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(User, session)

    def _base_hydrated_query(self):
        return select(User).options(
            selectinload(User.target_examination),
            selectinload(User.role_assignments)
            .selectinload(UserRoleAssignment.role)
            .selectinload(Role.role_permissions)
            .selectinload(RolePermission.permission),
        )

    async def get_hydrated(self, user_id: uuid.UUID, *, for_update: bool = False) -> User | None:
        """Fetch a user with examination, roles, and permissions."""
        stmt = self._base_hydrated_query().where(User.id == user_id)
        if for_update:
            stmt = stmt.with_for_update()
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        """Retrieve user by normalized lowercase email."""
        stmt = self._base_hydrated_query().where(func.lower(User.email) == email.strip().lower())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_mobile(self, normalized_mobile: str) -> User | None:
        """Retrieve user by normalized +91XXXXXXXXXX mobile number."""
        stmt = self._base_hydrated_query().where(User.mobile_number == normalized_mobile)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_identifier(self, identifier: str) -> User | None:
        """Retrieve user by email or normalized mobile number."""
        cleaned = identifier.strip()
        if "@" in cleaned:
            return await self.get_by_email(cleaned)
        return await self.get_by_mobile(cleaned)

    async def list_users_filtered(
        self,
        *,
        search: str | None = None,
        status: AccountStatus | None = None,
        role_name: str | None = None,
        target_examination_id: uuid.UUID | None = None,
        registered_from: datetime | None = None,
        registered_to: datetime | None = None,
        sort_by: str = "created_at",
        sort_dir: str = "desc",
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[User], int]:
        """Search, filter, sort, and paginate users."""
        stmt = self._base_hydrated_query()
        count_stmt = select(func.count(func.distinct(User.id)))

        filters = []
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    User.full_name.ilike(pattern),
                    User.email.ilike(pattern),
                    User.mobile_number.ilike(pattern),
                    User.application_reference.ilike(pattern),
                    User.district.ilike(pattern),
                )
            )
        if status is not None:
            filters.append(User.account_status == status.value)
        if target_examination_id is not None:
            filters.append(User.target_examination_id == target_examination_id)
        if registered_from is not None:
            filters.append(User.created_at >= registered_from)
        if registered_to is not None:
            filters.append(User.created_at <= registered_to)

        if role_name:
            stmt = stmt.join(User.role_assignments).join(UserRoleAssignment.role)
            count_stmt = count_stmt.join(User.role_assignments).join(UserRoleAssignment.role)
            filters.append(Role.name == role_name)

        for cond in filters:
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)

        sort_column_map = {
            "created_at": User.created_at,
            "full_name": User.full_name,
            "email": User.email,
            "account_status": User.account_status,
            "last_login_at": User.last_login_at,
        }
        sort_col = sort_column_map.get(sort_by, User.created_at)
        order_expr = sort_col.asc() if sort_dir.lower() == "asc" else sort_col.desc()

        stmt = stmt.distinct().order_by(order_expr).limit(limit).offset(offset)
        items_result = await self.session.execute(stmt)
        total_result = await self.session.execute(count_stmt)
        return list(items_result.scalars().unique().all()), int(total_result.scalar_one())

    async def count_active_users_with_role(self, role_name: str) -> int:
        """Count approved/active users possessing the given role."""
        stmt = (
            select(func.count(func.distinct(User.id)))
            .join(User.role_assignments)
            .join(UserRoleAssignment.role)
            .where(Role.name == role_name, User.account_status == AccountStatus.APPROVED.value)
        )
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def list_users_with_role(self, role_name: str) -> list[User]:
        """List all approved users assigned a given role (e.g. for admin notifications)."""
        stmt = (
            self._base_hydrated_query()
            .join(User.role_assignments)
            .join(UserRoleAssignment.role)
            .where(Role.name == role_name, User.account_status == AccountStatus.APPROVED.value)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().unique().all())

    async def list_approval_history(self, user_id: uuid.UUID) -> list[UserApprovalHistory]:
        """Fetch chronological approval history for a user."""
        stmt = (
            select(UserApprovalHistory)
            .where(UserApprovalHistory.user_id == user_id)
            .order_by(UserApprovalHistory.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_active_sessions(self, user_id: uuid.UUID, now: datetime) -> list[RefreshSession]:
        """Fetch non-revoked, unexpired sessions for a user."""
        stmt = (
            select(RefreshSession)
            .where(
                RefreshSession.user_id == user_id,
                RefreshSession.revoked_at.is_(None),
                RefreshSession.expires_at > now,
            )
            .order_by(RefreshSession.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
