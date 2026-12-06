"""Authenticated user self-service profile, photo, and session endpoints."""

import uuid

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, get_approved_verified_user, get_auth_context
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.schemas.auth import UserRead
from app.schemas.common import ApiResponse
from app.schemas.user import ActiveSessionRead, UserSelfUpdateRequest
from app.services.auth_service import serialize_user
from app.services.storage_service import StorageService
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=ApiResponse[UserRead])
async def get_my_profile(
    ctx: AuthContext = Depends(get_auth_context),
) -> ApiResponse[UserRead]:
    """Return authenticated user's profile."""
    return ApiResponse(data=serialize_user(ctx.user))


@router.patch("/me", response_model=ApiResponse[UserRead])
async def update_my_profile(
    payload: UserSelfUpdateRequest,
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[UserRead]:
    """Update permitted profile fields; email change triggers re-verification."""
    updated, reverified = await UserService(session).update_own_profile(
        user=ctx.user, payload=payload
    )
    msg = (
        "Profile updated. Please verify your new email address."
        if reverified
        else "Profile updated successfully."
    )
    return ApiResponse(data=updated, message=msg)


@router.post("/me/profile-photo", response_model=ApiResponse[UserRead])
async def upload_profile_photo(
    file: UploadFile = File(...),
    ctx: AuthContext = Depends(get_approved_verified_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[UserRead]:
    """Validate and upload profile photo to MinIO."""
    content = await file.read()
    updated = await UserService(session).upload_profile_photo(user=ctx.user, content=content)
    return ApiResponse(data=updated, message="Profile photo updated.")


@router.get("/me/profile-photo/{object_path:path}", include_in_schema=False)
async def fetch_profile_photo(
    object_path: str,
    _ctx: AuthContext = Depends(get_auth_context),
) -> Response:
    """Serve stored profile photo bytes securely to authenticated users."""
    result = StorageService().read_profile_photo(object_path)
    if result is None:
        raise NotFoundError("Profile photo not found.")
    data, content_type = result
    return Response(content=data, media_type=content_type)


@router.get("/me/sessions", response_model=ApiResponse[list[ActiveSessionRead]])
async def list_my_sessions(
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ActiveSessionRead]]:
    """List active refresh sessions for the current user."""
    sessions = await UserService(session).list_sessions(
        user_id=ctx.user.id, current_session_id=ctx.session_id
    )
    return ApiResponse(data=sessions)


@router.delete("/me/sessions/{session_id}", response_model=ApiResponse[dict[str, bool]])
async def revoke_my_session(
    session_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, bool]]:
    """Revoke a specific active session owned by the current user."""
    await UserService(session).revoke_own_session(user_id=ctx.user.id, session_id=session_id)
    return ApiResponse(data={"revoked": True}, message="Session revoked.")


@router.post("/me/sessions/logout-others", response_model=ApiResponse[dict[str, int]])
async def logout_other_devices(
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, int]]:
    """Revoke all other active sessions except the current device."""
    count = await UserService(session).revoke_other_sessions(
        user_id=ctx.user.id, current_session_id=ctx.session_id
    )
    return ApiResponse(data={"revoked_count": count}, message="Other device sessions signed out.")
