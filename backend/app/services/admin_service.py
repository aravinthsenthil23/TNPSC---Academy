"""Administrative dashboard metrics, approval workflow, user management, and exports."""

import csv
from datetime import datetime, timedelta, timezone
import io
import uuid

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppException, ConflictError, ForbiddenError, NotFoundError
from app.models.audit_log import AuditLog
from app.models.auth_tokens import RefreshSession
from app.models.examination import TargetExamination
from app.models.rbac import RoleName, UserRoleAssignment
from app.models.user import AccountStatus, User, UserApprovalHistory
from app.repositories.audit_repository import RoleRepository
from app.repositories.user_repository import UserRepository
from app.schemas.admin import (
    AdminDashboardMetrics,
    AdminUserDetailResponse,
    AdminUserUpdateRequest,
    ApprovalHistoryRead,
    BulkApproveResult,
    DistributionPoint,
    TrendPoint,
)
from app.schemas.auth import UserRead
from app.schemas.user import ActiveSessionRead
from app.services.auth_service import serialize_user
from app.services.notification_service import NotificationService


class AdminService:
    """Service enforcing RBAC hierarchy, transactional approvals, and audit trails."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.roles = RoleRepository(session)
        self.notifications = NotificationService(session)

    def _actor_is_super_admin(self, actor: User) -> bool:
        return any(
            a.role and a.role.name == RoleName.SUPER_ADMIN.value
            for a in (actor.role_assignments or [])
        )

    def _target_is_super_admin(self, target: User) -> bool:
        return any(
            a.role and a.role.name == RoleName.SUPER_ADMIN.value
            for a in (target.role_assignments or [])
        )

    def _assert_can_modify_target(self, actor: User, target: User) -> None:
        """Prevent standard ADMINs from modifying SUPER_ADMIN or peer ADMIN privilege boundaries."""
        if self._actor_is_super_admin(actor):
            return
        target_roles = {a.role.name for a in (target.role_assignments or []) if a.role}
        if RoleName.SUPER_ADMIN.value in target_roles or RoleName.ADMIN.value in target_roles:
            raise ForbiddenError(
                "Only a Super Administrator can modify administrator accounts."
            )

    async def get_dashboard_metrics(self) -> AdminDashboardMetrics:
        """Compute real-time database metrics and chart distributions (no hardcoded metrics)."""
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

        all_users = list((await self.session.execute(select(User))).scalars().all())
        exams = {
            e.id: e.name_en
            for e in (await self.session.execute(select(TargetExamination))).scalars().all()
        }
        active_sessions = int(
            (
                await self.session.execute(
                    select(func.count(RefreshSession.id)).where(
                        RefreshSession.revoked_at.is_(None),
                        RefreshSession.expires_at > now,
                    )
                )
            ).scalar_one()
        )

        status_counts = {s.value: 0 for s in AccountStatus}
        exam_counts: dict[str, int] = {}
        lang_counts: dict[str, int] = {"English": 0, "Tamil": 0, "Bilingual (TA+EN)": 0}
        todays_count = 0

        for u in all_users:
            status_counts[u.account_status] = status_counts.get(u.account_status, 0) + 1
            created = (
                u.created_at
                if u.created_at.tzinfo is not None
                else u.created_at.replace(tzinfo=timezone.utc)
            )
            if created >= today_start:
                todays_count += 1

            exam_label = exams.get(u.target_examination_id, "Unassigned") if u.target_examination_id else "Unassigned"
            exam_counts[exam_label] = exam_counts.get(exam_label, 0) + 1

            if u.preferred_language == "ta":
                lang_counts["Tamil"] += 1
            elif u.preferred_language == "both":
                lang_counts["Bilingual (TA+EN)"] += 1
            else:
                lang_counts["English"] += 1

        # Daily trend (last 7 days)
        daily_trends: list[TrendPoint] = []
        for offset in range(6, -1, -1):
            day_start = today_start - timedelta(days=offset)
            day_end = day_start + timedelta(days=1)
            count = sum(
                1
                for u in all_users
                if day_start
                <= (
                    u.created_at
                    if u.created_at.tzinfo is not None
                    else u.created_at.replace(tzinfo=timezone.utc)
                )
                < day_end
            )
            daily_trends.append(TrendPoint(label=day_start.strftime("%b %d"), registrations=count))

        # Weekly trend (last 4 weeks)
        weekly_trends: list[TrendPoint] = []
        for week_idx in range(3, -1, -1):
            w_end = today_start + timedelta(days=1) - timedelta(weeks=week_idx)
            w_start = w_end - timedelta(weeks=1)
            count = sum(
                1
                for u in all_users
                if w_start
                <= (
                    u.created_at
                    if u.created_at.tzinfo is not None
                    else u.created_at.replace(tzinfo=timezone.utc)
                )
                < w_end
            )
            weekly_trends.append(TrendPoint(label=f"Wk {w_start.strftime('%d %b')}", registrations=count))

        # Monthly trend (last 6 months)
        monthly_trends: list[TrendPoint] = []
        for m_offset in range(5, -1, -1):
            month_num = (today_start.month - m_offset - 1) % 12 + 1
            year_num = today_start.year + ((today_start.month - m_offset - 1) // 12)
            label = datetime(year_num, month_num, 1, tzinfo=timezone.utc).strftime("%b %Y")
            count = sum(
                1
                for u in all_users
                if u.created_at.year == year_num and u.created_at.month == month_num
            )
            monthly_trends.append(TrendPoint(label=label, registrations=count))

        return AdminDashboardMetrics(
            total_registered_users=len(all_users),
            pending_approvals=status_counts[AccountStatus.PENDING_APPROVAL.value],
            approved_students=status_counts[AccountStatus.APPROVED.value],
            rejected_registrations=status_counts[AccountStatus.REJECTED.value],
            suspended_users=status_counts[AccountStatus.SUSPENDED.value],
            active_sessions=active_sessions,
            todays_registrations=todays_count,
            daily_registration_trends=daily_trends,
            weekly_registration_trends=weekly_trends,
            monthly_registration_trends=monthly_trends,
            status_distribution=[
                DistributionPoint(name=k, value=v) for k, v in status_counts.items()
            ],
            exam_preference_distribution=[
                DistributionPoint(name=k, value=v) for k, v in exam_counts.items()
            ],
            language_preference_distribution=[
                DistributionPoint(name=k, value=v) for k, v in lang_counts.items()
            ],
        )

    async def approve_user(
        self, *, user_id: uuid.UUID, actor: User, note: str | None = None
    ) -> UserRead:
        """Transactionally approve a PENDING_APPROVAL user with row-level lock."""
        # Atomic conditional update prevents concurrent conflicting approvals/rejections
        stmt = (
            update(User)
            .where(
                User.id == user_id,
                User.account_status == AccountStatus.PENDING_APPROVAL.value,
            )
            .values(
                account_status=AccountStatus.APPROVED.value,
                rejection_reason=None,
                updated_at=datetime.now(timezone.utc),
            )
        )
        res = await self.session.execute(stmt)
        if (res.rowcount or 0) == 0:
            existing = await self.users.get_hydrated(user_id)
            if existing is None:
                raise NotFoundError("User account not found.")
            raise ConflictError(
                f"Cannot approve user because current status is {existing.account_status}."
            )

        user = await self.users.get_hydrated(user_id)
        assert user is not None

        self.session.add(
            UserApprovalHistory(
                user_id=user.id,
                previous_status=AccountStatus.PENDING_APPROVAL.value,
                new_status=AccountStatus.APPROVED.value,
                action_by=actor.id,
                reason=note,
            )
        )
        await self.notifications.notify_user(
            user=user,
            notification_type="account_approved",
            title_en="Account Approved",
            title_ta="கணக்கு அங்கீகரிக்கப்பட்டது",
            body_en="Your TNPSC AI Academy account has been approved. Verify your email if pending to enter your workspace.",
            body_ta="உங்கள் TNPSC AI Academy கணக்கு அங்கீகரிக்கப்பட்டது. பணியிடத்தை அணுக மின்னஞ்சல் சரிபார்ப்பை உறுதிசெய்யவும்.",
            email_template="account_approved",
            email_context={
                "app_ref": user.application_reference or "-",
                "action_url": "/login",
            },
            send_email=True,
        )
        self.session.add(
            AuditLog(
                actor_user_id=actor.id,
                action="USER_APPROVED",
                resource_type="user",
                resource_id=str(user.id),
                sanitized_metadata={"note": note} if note else None,
            )
        )
        await self.session.commit()
        hydrated = await self.users.get_hydrated(user.id)
        assert hydrated is not None
        return serialize_user(hydrated)

    async def reject_user(
        self, *, user_id: uuid.UUID, actor: User, reason: str
    ) -> UserRead:
        """Transactionally reject a PENDING_APPROVAL user with mandatory reason."""
        stmt = (
            update(User)
            .where(
                User.id == user_id,
                User.account_status == AccountStatus.PENDING_APPROVAL.value,
            )
            .values(
                account_status=AccountStatus.REJECTED.value,
                rejection_reason=reason.strip(),
                updated_at=datetime.now(timezone.utc),
            )
        )
        res = await self.session.execute(stmt)
        if (res.rowcount or 0) == 0:
            existing = await self.users.get_hydrated(user_id)
            if existing is None:
                raise NotFoundError("User account not found.")
            raise ConflictError(
                f"Cannot reject user because current status is {existing.account_status}."
            )

        user = await self.users.get_hydrated(user_id)
        assert user is not None

        self.session.add(
            UserApprovalHistory(
                user_id=user.id,
                previous_status=AccountStatus.PENDING_APPROVAL.value,
                new_status=AccountStatus.REJECTED.value,
                action_by=actor.id,
                reason=reason.strip(),
            )
        )
        await self.notifications.notify_user(
            user=user,
            notification_type="account_rejected",
            title_en="Registration Not Approved",
            title_ta="பதிவு அங்கீகரிக்கப்படவில்லை",
            body_en=f"Your registration was rejected. Reason: {reason.strip()}",
            body_ta=f"உங்கள் பதிவு நிராகரிக்கப்பட்டது. காரணம்: {reason.strip()}",
            email_template="account_rejected",
            email_context={
                "app_ref": user.application_reference or "-",
                "reason": reason.strip(),
            },
            send_email=True,
        )
        self.session.add(
            AuditLog(
                actor_user_id=actor.id,
                action="USER_REJECTED",
                resource_type="user",
                resource_id=str(user.id),
                sanitized_metadata={"reason": reason.strip()},
            )
        )
        await self.session.commit()
        hydrated = await self.users.get_hydrated(user.id)
        assert hydrated is not None
        return serialize_user(hydrated)

    async def bulk_approve_users(
        self, *, user_ids: list[uuid.UUID], actor: User
    ) -> BulkApproveResult:
        """Approve multiple pending students safely in one batch."""
        approved_ids: list[uuid.UUID] = []
        skipped_ids: list[uuid.UUID] = []

        for uid in user_ids:
            try:
                await self.approve_user(user_id=uid, actor=actor, note="Bulk approval")
                approved_ids.append(uid)
            except (NotFoundError, ConflictError):
                await self.session.rollback()
                skipped_ids.append(uid)

        return BulkApproveResult(approved_ids=approved_ids, skipped_ids=skipped_ids)

    async def suspend_user(
        self, *, user_id: uuid.UUID, actor: User, reason: str
    ) -> UserRead:
        """Suspend a user, revoke all active sessions immediately, and protect last SUPER_ADMIN."""
        target = await self.users.get_hydrated(user_id, for_update=True)
        if target is None:
            raise NotFoundError("User account not found.")
        self._assert_can_modify_target(actor, target)

        if target.id == actor.id:
            raise ConflictError("Administrators cannot suspend their own account.")

        if self._target_is_super_admin(target):
            active_super_admins = await self.users.count_active_users_with_role(
                RoleName.SUPER_ADMIN.value
            )
            if active_super_admins <= 1:
                raise ConflictError("Cannot suspend the last active Super Administrator.")

        prev_status = target.account_status
        now = datetime.now(timezone.utc)
        target.account_status = AccountStatus.SUSPENDED.value
        target.rejection_reason = reason.strip()

        await self.session.execute(
            update(RefreshSession)
            .where(RefreshSession.user_id == target.id, RefreshSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        self.session.add(
            UserApprovalHistory(
                user_id=target.id,
                previous_status=prev_status,
                new_status=AccountStatus.SUSPENDED.value,
                action_by=actor.id,
                reason=reason.strip(),
            )
        )
        await self.notifications.notify_user(
            user=target,
            notification_type="account_suspended",
            title_en="Account Suspended",
            title_ta="கணக்கு இடைநிறுத்தப்பட்டது",
            body_en=f"Your account has been suspended. Reason: {reason.strip()}",
            body_ta=f"உங்கள் கணக்கு இடைநிறுத்தப்பட்டுள்ளது. காரணம்: {reason.strip()}",
            email_template="account_suspended",
            email_context={"reason": reason.strip()},
            send_email=True,
        )
        self.session.add(
            AuditLog(
                actor_user_id=actor.id,
                action="USER_SUSPENDED",
                resource_type="user",
                resource_id=str(target.id),
                sanitized_metadata={"previous_status": prev_status, "reason": reason.strip()},
            )
        )
        await self.session.commit()
        hydrated = await self.users.get_hydrated(target.id)
        assert hydrated is not None
        return serialize_user(hydrated)

    async def reactivate_user(self, *, user_id: uuid.UUID, actor: User) -> UserRead:
        """Reactivate a suspended or rejected user back to APPROVED."""
        target = await self.users.get_hydrated(user_id, for_update=True)
        if target is None:
            raise NotFoundError("User account not found.")
        self._assert_can_modify_target(actor, target)

        prev_status = target.account_status
        if prev_status == AccountStatus.APPROVED.value:
            raise ConflictError("User account is already approved and active.")

        target.account_status = AccountStatus.APPROVED.value
        target.rejection_reason = None

        self.session.add(
            UserApprovalHistory(
                user_id=target.id,
                previous_status=prev_status,
                new_status=AccountStatus.APPROVED.value,
                action_by=actor.id,
                reason="Reactivated by administrator",
            )
        )
        await self.notifications.notify_user(
            user=target,
            notification_type="account_reactivated",
            title_en="Account Reactivated",
            title_ta="கணக்கு மீண்டும் இயக்கப்பட்டது",
            body_en="Your TNPSC AI Academy account has been reactivated.",
            body_ta="உங்கள் TNPSC AI Academy கணக்கு மீண்டும் இயக்கப்பட்டது.",
            email_template="account_reactivated",
            email_context={"action_url": "/login"},
            send_email=True,
        )
        self.session.add(
            AuditLog(
                actor_user_id=actor.id,
                action="USER_REACTIVATED",
                resource_type="user",
                resource_id=str(target.id),
                sanitized_metadata={"previous_status": prev_status},
            )
        )
        await self.session.commit()
        hydrated = await self.users.get_hydrated(target.id)
        assert hydrated is not None
        return serialize_user(hydrated)

    async def update_user(
        self, *, user_id: uuid.UUID, actor: User, payload: AdminUserUpdateRequest
    ) -> UserRead:
        """Update permitted profile metadata and role assignments (SUPER_ADMIN only for roles)."""
        target = await self.users.get_hydrated(user_id, for_update=True)
        if target is None:
            raise NotFoundError("User account not found.")
        self._assert_can_modify_target(actor, target)

        if payload.full_name is not None:
            target.full_name = payload.full_name.strip()
        if payload.district is not None:
            target.district = payload.district.strip() or None
        if payload.preferred_language is not None:
            target.preferred_language = payload.preferred_language.value
        if payload.target_examination_id is not None:
            exam = (
                await self.session.execute(
                    select(TargetExamination).where(
                        TargetExamination.id == payload.target_examination_id
                    )
                )
            ).scalar_one_or_none()
            if exam is None:
                raise AppException("Invalid examination ID.", status_code=422, error_code="INVALID_EXAMINATION")
            target.target_examination_id = exam.id

        if payload.roles is not None:
            if not self._actor_is_super_admin(actor):
                raise ForbiddenError("Only Super Administrators may modify role assignments.")
            desired_roles = set(payload.roles)
            if not desired_roles:
                raise AppException("User must retain at least one role.", status_code=422, error_code="EMPTY_ROLES")

            if (
                self._target_is_super_admin(target)
                and RoleName.SUPER_ADMIN.value not in desired_roles
            ):
                active_super_admins = await self.users.count_active_users_with_role(
                    RoleName.SUPER_ADMIN.value
                )
                if active_super_admins <= 1:
                    raise ConflictError("Cannot remove the last active Super Administrator role.")

            await self.session.execute(
                delete(UserRoleAssignment).where(UserRoleAssignment.user_id == target.id)
            )
            for rname in desired_roles:
                role_obj = await self.roles.get_by_name(rname)
                if role_obj is None:
                    raise AppException(f"Unknown role: {rname}", status_code=422, error_code="INVALID_ROLE")
                self.session.add(
                    UserRoleAssignment(user_id=target.id, role_id=role_obj.id, assigned_by=actor.id)
                )

            # Revoke sessions so permission changes take effect immediately
            await self.session.execute(
                update(RefreshSession)
                .where(RefreshSession.user_id == target.id, RefreshSession.revoked_at.is_(None))
                .values(revoked_at=datetime.now(timezone.utc))
            )

        self.session.add(
            AuditLog(
                actor_user_id=actor.id,
                action="USER_UPDATED_BY_ADMIN",
                resource_type="user",
                resource_id=str(target.id),
                sanitized_metadata={"roles_updated": payload.roles is not None},
            )
        )
        await self.session.commit()
        hydrated = await self.users.get_hydrated(target.id)
        assert hydrated is not None
        return serialize_user(hydrated)

    async def get_user_detail(self, user_id: uuid.UUID) -> AdminUserDetailResponse:
        """Fetch full profile, approval history, and active sessions for admin drawer."""
        user = await self.users.get_hydrated(user_id)
        if user is None:
            raise NotFoundError("User account not found.")
        history = await self.users.list_approval_history(user_id)
        sessions = await self.users.list_active_sessions(user_id, datetime.now(timezone.utc))
        return AdminUserDetailResponse(
            user=serialize_user(user),
            approval_history=[ApprovalHistoryRead.model_validate(h) for h in history],
            active_sessions=[ActiveSessionRead.model_validate(s) for s in sessions],
        )

    async def revoke_user_session(
        self, *, user_id: uuid.UUID, session_id: uuid.UUID, actor: User
    ) -> None:
        """Allow administrator to revoke a specific user's active session."""
        target = await self.users.get_hydrated(user_id)
        if target is None:
            raise NotFoundError("User account not found.")
        self._assert_can_modify_target(actor, target)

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
                actor_user_id=actor.id,
                action="ADMIN_REVOKED_USER_SESSION",
                resource_type="session",
                resource_id=str(session_id),
                sanitized_metadata={"target_user_id": str(user_id)},
            )
        )
        await self.session.commit()

    async def export_users_csv(
        self,
        *,
        status: AccountStatus | None = None,
        role_name: str | None = None,
    ) -> str:
        """Export permitted user metadata as CSV (excludes secrets/hashes)."""
        users, _ = await self.users.list_users_filtered(
            status=status,
            role_name=role_name,
            limit=2000,
            offset=0,
        )
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "Application Ref",
                "Full Name",
                "Email",
                "Mobile Number",
                "District",
                "Target Examination",
                "Language",
                "Roles",
                "Account Status",
                "Email Verified",
                "Registered At",
                "Last Login At",
            ]
        )
        for u in users:
            ur = serialize_user(u)
            writer.writerow(
                [
                    ur.application_reference or "",
                    ur.full_name,
                    ur.email,
                    ur.mobile_number or "",
                    ur.district or "",
                    ur.target_examination.name_en if ur.target_examination else "",
                    ur.preferred_language.value,
                    ",".join(ur.roles),
                    ur.account_status.value,
                    "Yes" if ur.is_email_verified else "No",
                    ur.created_at.isoformat(),
                    ur.last_login_at.isoformat() if ur.last_login_at else "",
                ]
            )
        return buffer.getvalue()
