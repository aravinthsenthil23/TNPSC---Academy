"""User notification center endpoints."""

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.exceptions import ForbiddenError, NotFoundError
from app.db.session import get_db
from app.models.user import User
from app.repositories.notification_repository import NotificationRepository
from app.schemas.auth import NotificationListResponse, NotificationRead
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=ApiResponse[NotificationListResponse])
async def list_notifications(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[NotificationListResponse]:
    """Return notification history and unread count for the authenticated user."""
    items, total, unread = await NotificationRepository(session).list_for_user(
        current_user.id, limit=limit, offset=offset
    )
    return ApiResponse(
        data=NotificationListResponse(
            items=[NotificationRead.model_validate(i) for i in items],
            total=total,
            unread_count=unread,
        )
    )


@router.patch("/{notification_id}/read", response_model=ApiResponse[NotificationRead])
async def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[NotificationRead]:
    """Mark a specific notification owned by the current user as read."""
    repo = NotificationRepository(session)
    notification = await repo.get_by_id(notification_id)
    if notification is None:
        raise NotFoundError("Notification not found.")
    if notification.user_id != current_user.id:
        raise ForbiddenError("Cannot modify another user's notification.")

    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(notification)
    return ApiResponse(data=NotificationRead.model_validate(notification))


@router.post("/read-all", response_model=ApiResponse[dict[str, int]])
async def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, int]]:
    """Mark all unread notifications for the authenticated user as read."""
    updated_count = await NotificationRepository(session).mark_all_read(current_user.id)
    await session.commit()
    return ApiResponse(
        data={"updated_count": updated_count},
        message="All notifications marked as read.",
    )


from pydantic import BaseModel as _NotifBase
from sqlalchemy import select as _select
from app.api.deps import AuthContext as _AuthCtx, require_roles as _require_roles
from app.models.current_affairs import NotificationPreference as _NotifPref
from app.models.notification import Notification as _Notif
from app.models.rbac import RoleName as _RoleName


class _NotifPrefUpdate(_NotifBase):
    in_app_enabled: bool = True
    email_enabled: bool = True
    quiet_hours_start: str | None = None
    quiet_hours_end: str | None = None
    timezone: str = "Asia/Kolkata"
    disabled_categories: list[str] = []


class _AnnouncementRequest(_NotifBase):
    title_en: str
    title_ta: str | None = None
    body_en: str
    body_ta: str | None = None
    notification_type: str = "ANNOUNCEMENT"


@router.get("/preferences")
async def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    pref = (
        await session.execute(_select(_NotifPref).where(_NotifPref.user_id == current_user.id))
    ).scalar_one_or_none()
    if pref is None:
        return {
            "in_app_enabled": True,
            "email_enabled": True,
            "quiet_hours_start": None,
            "quiet_hours_end": None,
            "timezone": "Asia/Kolkata",
            "disabled_categories": [],
        }
    return {
        "in_app_enabled": pref.in_app_enabled,
        "email_enabled": pref.email_enabled,
        "quiet_hours_start": pref.quiet_hours_start,
        "quiet_hours_end": pref.quiet_hours_end,
        "timezone": pref.timezone,
        "disabled_categories": pref.disabled_categories or [],
    }


@router.put("/preferences")
async def update_notification_preferences(
    payload: _NotifPrefUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    pref = (
        await session.execute(_select(_NotifPref).where(_NotifPref.user_id == current_user.id))
    ).scalar_one_or_none()
    if pref is None:
        pref = _NotifPref(user_id=current_user.id)
        session.add(pref)
    pref.in_app_enabled = payload.in_app_enabled
    pref.email_enabled = payload.email_enabled
    pref.quiet_hours_start = payload.quiet_hours_start
    pref.quiet_hours_end = payload.quiet_hours_end
    pref.timezone = payload.timezone
    pref.disabled_categories = payload.disabled_categories
    await session.commit()
    return await get_notification_preferences(current_user=current_user, session=session)


@router.post("/announcements", status_code=201)
async def broadcast_announcement(
    payload: _AnnouncementRequest,
    _ctx: _AuthCtx = Depends(_require_roles(_RoleName.ADMIN, _RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
) -> dict:
    users = (await session.execute(_select(User.id).where(User.account_status == "APPROVED"))).scalars().all()
    for uid in users:
        session.add(
            _Notif(
                user_id=uid,
                notification_type=payload.notification_type,
                title=payload.title_en,
                message=payload.body_en,
                title_en=payload.title_en,
                title_ta=payload.title_ta,
                body_en=payload.body_en,
                body_ta=payload.body_ta,
            )
        )
    await session.commit()
    return {"recipients": len(users), "status": "SENT_IN_APP"}
