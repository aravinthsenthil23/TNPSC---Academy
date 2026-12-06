"""Administrative dashboard, approval queue, user management, export, and audit endpoints."""

from datetime import datetime
import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permissions
from app.db.session import get_db
from app.models.rbac import PermissionKey
from app.models.user import AccountStatus
from app.repositories.audit_repository import AuditLogRepository
from app.repositories.user_repository import UserRepository
from app.schemas.admin import (
    AdminDashboardMetrics,
    AdminUserDetailResponse,
    AdminUserUpdateRequest,
    ApprovalActionRequest,
    ApprovalHistoryRead,
    AuditLogRead,
    BulkApproveRequest,
    BulkApproveResult,
    RejectionActionRequest,
    SuspendActionRequest,
)
from app.schemas.auth import UserRead
from app.schemas.common import ApiResponse, PaginatedData
from app.services.admin_service import AdminService
from app.services.auth_service import serialize_user

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/dashboard", response_model=ApiResponse[AdminDashboardMetrics])
async def get_admin_dashboard(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.USERS_MANAGE if hasattr(PermissionKey, "USERS_MANAGE") else PermissionKey.MANAGE_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[AdminDashboardMetrics]:
    """Return real database-driven KPI counts and registration/distribution charts."""
    metrics = await AdminService(session).get_dashboard_metrics()
    return ApiResponse(data=metrics)


@router.get("/users", response_model=ApiResponse[PaginatedData[UserRead]])
async def list_users(
    search: str | None = Query(default=None),
    status_filter: AccountStatus | None = Query(default=None, alias="status"),
    role: str | None = Query(default=None),
    target_examination_id: uuid.UUID | None = Query(default=None),
    registered_from: datetime | None = Query(default=None),
    registered_to: datetime | None = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PaginatedData[UserRead]]:
    """List users with search, multi-filters, sorting, and pagination."""
    users, total = await UserRepository(session).list_users_filtered(
        search=search,
        status=status_filter,
        role_name=role,
        target_examination_id=target_examination_id,
        registered_from=registered_from,
        registered_to=registered_to,
        sort_by=sort_by,
        sort_dir=sort_dir,
        limit=limit,
        offset=offset,
    )
    items = [serialize_user(u) for u in users]
    return ApiResponse(data=PaginatedData(items=items, total=total, limit=limit, offset=offset))


@router.get("/users/pending", response_model=ApiResponse[PaginatedData[UserRead]])
async def list_pending_users(
    search: str | None = Query(default=None),
    target_examination_id: uuid.UUID | None = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.APPROVE_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PaginatedData[UserRead]]:
    """List registrations awaiting administrator approval."""
    users, total = await UserRepository(session).list_users_filtered(
        search=search,
        status=AccountStatus.PENDING_APPROVAL,
        target_examination_id=target_examination_id,
        sort_by=sort_by,
        sort_dir=sort_dir,
        limit=limit,
        offset=offset,
    )
    items = [serialize_user(u) for u in users]
    return ApiResponse(data=PaginatedData(items=items, total=total, limit=limit, offset=offset))


@router.get("/users/export")
async def export_users(
    status_filter: AccountStatus | None = Query(default=None, alias="status"),
    role: str | None = Query(default=None),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.VIEW_REPORTS)),
    session: AsyncSession = Depends(get_db),
) -> Response:
    """Export permitted user metadata as downloadable CSV."""
    csv_text = await AdminService(session).export_users_csv(
        status=status_filter, role_name=role
    )
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="tnpsc_users_export.csv"'},
    )


@router.get("/users/{user_id}", response_model=ApiResponse[AdminUserDetailResponse])
async def get_user_detail(
    user_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[AdminUserDetailResponse]:
    """Retrieve complete user details, approval history, and active sessions."""
    detail = await AdminService(session).get_user_detail(user_id)
    return ApiResponse(data=detail)


@router.patch("/users/{user_id}", response_model=ApiResponse[UserRead])
async def update_user(
    user_id: uuid.UUID,
    payload: AdminUserUpdateRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[UserRead]:
    """Update permitted user fields and role assignments."""
    updated = await AdminService(session).update_user(
        user_id=user_id, actor=ctx.user, payload=payload
    )
    return ApiResponse(data=updated, message="User account updated.")


@router.post("/users/{user_id}/approve", response_model=ApiResponse[UserRead])
async def approve_user(
    user_id: uuid.UUID,
    payload: ApprovalActionRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.APPROVE_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[UserRead]:
    """Approve a pending registration transactionally."""
    updated = await AdminService(session).approve_user(
        user_id=user_id, actor=ctx.user, note=payload.note if payload else None
    )
    return ApiResponse(data=updated, message="Registration approved.")


@router.post("/users/{user_id}/reject", response_model=ApiResponse[UserRead])
async def reject_user(
    user_id: uuid.UUID,
    payload: RejectionActionRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.APPROVE_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[UserRead]:
    """Reject a pending registration with a mandatory reason."""
    updated = await AdminService(session).reject_user(
        user_id=user_id, actor=ctx.user, reason=payload.reason
    )
    return ApiResponse(data=updated, message="Registration rejected.")


@router.post("/users/bulk-approve", response_model=ApiResponse[BulkApproveResult])
async def bulk_approve_users(
    payload: BulkApproveRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.APPROVE_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[BulkApproveResult]:
    """Bulk approve selected pending registrations."""
    result = await AdminService(session).bulk_approve_users(
        user_ids=payload.user_ids, actor=ctx.user
    )
    return ApiResponse(
        data=result,
        message=f"Approved {len(result.approved_ids)} account(s); skipped {len(result.skipped_ids)}.",
    )


@router.post("/users/{user_id}/suspend", response_model=ApiResponse[UserRead])
async def suspend_user(
    user_id: uuid.UUID,
    payload: SuspendActionRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.SUSPEND_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[UserRead]:
    """Suspend a user account and revoke active sessions immediately."""
    updated = await AdminService(session).suspend_user(
        user_id=user_id, actor=ctx.user, reason=payload.reason
    )
    return ApiResponse(data=updated, message="User account suspended.")


@router.post("/users/{user_id}/reactivate", response_model=ApiResponse[UserRead])
async def reactivate_user(
    user_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.SUSPEND_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[UserRead]:
    """Reactivate a suspended or rejected user account."""
    updated = await AdminService(session).reactivate_user(user_id=user_id, actor=ctx.user)
    return ApiResponse(data=updated, message="User account reactivated.")


@router.delete("/users/{user_id}/sessions/{session_id}", response_model=ApiResponse[dict[str, bool]])
async def revoke_user_session(
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.SUSPEND_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, bool]]:
    """Revoke a specific user's active session."""
    await AdminService(session).revoke_user_session(
        user_id=user_id, session_id=session_id, actor=ctx.user
    )
    return ApiResponse(data={"revoked": True}, message="Session revoked.")


@router.get("/users/{user_id}/approval-history", response_model=ApiResponse[list[ApprovalHistoryRead]])
async def get_user_approval_history(
    user_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_USERS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ApprovalHistoryRead]]:
    """Retrieve status transition history for a user."""
    items = await UserRepository(session).list_approval_history(user_id)
    return ApiResponse(data=[ApprovalHistoryRead.model_validate(i) for i in items])


@router.get("/users/{user_id}/activity", response_model=ApiResponse[PaginatedData[AuditLogRead]])
async def get_user_activity(
    user_id: uuid.UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.VIEW_AUDIT_LOGS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PaginatedData[AuditLogRead]]:
    """Retrieve audit events triggered by a specific user."""
    logs, total = await AuditLogRepository(session).list_logs(
        actor_user_id=user_id, limit=limit, offset=offset
    )
    return ApiResponse(
        data=PaginatedData(
            items=[AuditLogRead.model_validate(l) for l in logs],
            total=total,
            limit=limit,
            offset=offset,
        )
    )


@router.get("/audit-logs", response_model=ApiResponse[PaginatedData[AuditLogRead]])
async def list_audit_logs(
    action: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.VIEW_AUDIT_LOGS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PaginatedData[AuditLogRead]]:
    """List platform audit logs with action filter and pagination."""
    logs, total = await AuditLogRepository(session).list_logs(
        action=action, limit=limit, offset=offset
    )
    return ApiResponse(
        data=PaginatedData(
            items=[AuditLogRead.model_validate(l) for l in logs],
            total=total,
            limit=limit,
            offset=offset,
        )
    )
