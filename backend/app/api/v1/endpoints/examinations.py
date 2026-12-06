"""Target examination configuration and public lookup endpoints."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permissions
from app.core.exceptions import ConflictError
from app.db.session import get_db
from app.models.examination import PlatformSetting, TargetExamination
from app.models.rbac import PermissionKey
from app.schemas.common import ApiResponse
from app.schemas.examination import (
    PlatformSettingRead,
    PlatformSettingUpdate,
    TargetExaminationCreate,
    TargetExaminationRead,
)

router = APIRouter(tags=["Examinations & Settings"])


@router.get("/examinations", response_model=ApiResponse[list[TargetExaminationRead]])
async def list_target_examinations(
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[TargetExaminationRead]]:
    """Return active database-configured TNPSC target examinations."""
    stmt = (
        select(TargetExamination)
        .where(TargetExamination.is_active.is_(True))
        .order_by(TargetExamination.display_order.asc())
    )
    items = list((await session.execute(stmt)).scalars().all())
    return ApiResponse(data=[TargetExaminationRead.model_validate(item) for item in items])


@router.post(
    "/admin/examinations",
    response_model=ApiResponse[TargetExaminationRead],
    status_code=status.HTTP_201_CREATED,
)
async def create_target_examination(
    payload: TargetExaminationCreate,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.MANAGE_EXAMS)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[TargetExaminationRead]:
    """Allow authorized administrators to add a new configurable target examination."""
    existing = (
        await session.execute(
            select(TargetExamination).where(TargetExamination.code == payload.code.strip().upper())
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("An examination track with this code already exists.")

    exam = TargetExamination(
        code=payload.code.strip().upper(),
        name_en=payload.name_en.strip(),
        name_ta=payload.name_ta.strip(),
        description_en=payload.description_en,
        description_ta=payload.description_ta,
        display_order=payload.display_order,
    )
    session.add(exam)
    await session.commit()
    await session.refresh(exam)
    return ApiResponse(data=TargetExaminationRead.model_validate(exam))


@router.patch(
    "/admin/settings/{setting_key}",
    response_model=ApiResponse[PlatformSettingRead],
)
async def upsert_platform_setting(
    setting_key: str,
    payload: PlatformSettingUpdate,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.SYSTEM_CONFIG)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PlatformSettingRead]:
    """Configure platform-wide settings such as optional approval wait notice."""
    row = (
        await session.execute(select(PlatformSetting).where(PlatformSetting.key == setting_key))
    ).scalar_one_or_none()
    if row is None:
        row = PlatformSetting(key=setting_key, value=payload.value.strip(), updated_by=ctx.user.id)
        session.add(row)
    else:
        row.value = payload.value.strip()
        row.updated_by = ctx.user.id
    await session.commit()
    return ApiResponse(data=PlatformSettingRead(key=row.key, value=row.value))


@router.get("/admin/settings/{setting_key}", response_model=ApiResponse[PlatformSettingRead])
async def get_platform_setting(
    setting_key: str,
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.SYSTEM_CONFIG)),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PlatformSettingRead]:
    """Read a configurable platform setting."""
    row = (
        await session.execute(select(PlatformSetting).where(PlatformSetting.key == setting_key))
    ).scalar_one_or_none()
    return ApiResponse(data=PlatformSettingRead(key=setting_key, value=row.value if row else ""))
