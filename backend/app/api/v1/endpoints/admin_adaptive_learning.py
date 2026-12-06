"""Phase 8 Administrator Adaptive Learning Configuration, Templates & Monitoring Endpoints."""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_roles
from app.db.session import get_db
from app.models.rbac import RoleName
from app.services.learning_coach_service import AdaptiveAdminService

router = APIRouter(tags=["Phase 8 - Admin Adaptive Learning"])


class AdminConfigCreateRequest(BaseModel):
    configuration_type: str
    configuration_values: dict


class TemplateCreateRequest(BaseModel):
    title: str
    title_ta: str | None = None
    description: str | None = None
    exam_category_id: uuid.UUID | None = None
    syllabus_version_id: uuid.UUID | None = None
    recommended_duration_days: int = 30
    configuration: dict = Field(default_factory=dict)
    publication_status: str = "PUBLISHED"


class TemplateUpdateRequest(BaseModel):
    title: str | None = None
    title_ta: str | None = None
    description: str | None = None
    recommended_duration_days: int | None = None
    configuration: dict | None = None
    publication_status: str | None = None


@router.get("/admin/adaptive-learning/dashboard")
@router.get("/admin/adaptive-learning/analytics")
async def get_admin_adaptive_dashboard(
    ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveAdminService(session).get_dashboard()


@router.get("/admin/adaptive-learning/configurations")
async def list_admin_adaptive_configs(
    ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveAdminService(session).list_configurations()


@router.post("/admin/adaptive-learning/configurations", status_code=201)
async def create_admin_adaptive_config(
    payload: AdminConfigCreateRequest,
    ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveAdminService(session).create_configuration(
        admin_id=ctx.user.id,
        configuration_type=payload.configuration_type,
        configuration_values=payload.configuration_values,
    )


@router.post("/admin/adaptive-learning/configurations/{configuration_id}/activate")
async def activate_admin_adaptive_config(
    configuration_id: uuid.UUID,
    ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveAdminService(session).activate_configuration(configuration_id=configuration_id)


@router.get("/admin/adaptive-learning/jobs")
async def list_admin_adaptive_jobs(
    ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveAdminService(session).list_jobs()


@router.get("/admin/study-plan-templates")
async def list_study_plan_templates(
    ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveAdminService(session).list_templates()


@router.post("/admin/study-plan-templates", status_code=201)
async def create_study_plan_template(
    payload: TemplateCreateRequest,
    ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveAdminService(session).create_template(
        admin_id=ctx.user.id, data=payload.model_dump()
    )


@router.patch("/admin/study-plan-templates/{template_id}")
async def update_study_plan_template(
    template_id: uuid.UUID,
    payload: TemplateUpdateRequest,
    ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveAdminService(session).update_template(
        template_id=template_id, data=payload.model_dump(exclude_unset=True)
    )
