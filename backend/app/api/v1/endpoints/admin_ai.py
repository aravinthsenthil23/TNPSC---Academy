"""Admin AI Management, Usage Telemetry, Settings & Prompt Registry Endpoints (Phase 6)."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_permissions, require_roles
from app.db.session import get_db
from app.models.copilot import AIFeedback
from app.models.knowledge import AIUsageLog, KnowledgeSearchLog
from app.models.rbac import PermissionKey, RoleName
from app.models.user import User
from app.schemas.copilot import (
    AdminAISettingsUpdateRequest,
    AdminPromptActivateRequest,
    AdminPromptCreateRequest,
    AdminPromptTestRequest,
)
from app.services.ai_service import AIService
from app.services.copilot_service import CopilotService

router = APIRouter(
    prefix="/admin/ai",
    tags=["Admin AI Management"],
    dependencies=[Depends(require_roles(RoleName.SUPER_ADMIN, RoleName.ADMIN))],
)


@router.get("/dashboard")
async def get_admin_ai_dashboard(session: AsyncSession = Depends(get_db)) -> dict:
    return await CopilotService(session).get_admin_ai_dashboard()


@router.get("/usage")
async def get_admin_ai_usage(
    limit: int = Query(default=100, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await session.execute(
            select(AIUsageLog).order_by(AIUsageLog.created_at.desc()).limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "user_id": str(r.user_id) if r.user_id else None,
            "operation_type": r.operation_type,
            "model_name": r.model_name,
            "input_tokens": r.input_tokens,
            "output_tokens": r.output_tokens,
            "request_status": r.request_status,
            "latency_ms": r.latency_ms,
            "first_token_latency_ms": r.first_token_latency_ms,
            "estimated_cost": r.estimated_cost,
            "provider_error_code": r.provider_error_code,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/models")
async def get_admin_ai_models(session: AsyncSession = Depends(get_db)) -> dict:
    return AIService(session).validate_model_availability()


@router.get("/settings")
async def get_admin_ai_settings(session: AsyncSession = Depends(get_db)) -> dict:
    cfg = await CopilotService(session).get_or_init_platform_settings()
    return {
        "copilot_enabled": cfg.copilot_enabled,
        "enabled_modes": cfg.enabled_modes,
        "default_model": cfg.default_model,
        "reasoning_model": cfg.reasoning_model,
        "daily_request_limit": cfg.daily_request_limit,
        "monthly_request_limit": cfg.monthly_request_limit,
        "global_monthly_token_budget": cfg.global_monthly_token_budget,
        "max_upload_size_mb": cfg.max_upload_size_mb,
        "allowed_file_types": cfg.allowed_file_types,
        "search_grounding_enabled": cfg.search_grounding_enabled,
        "retention_days": cfg.retention_days,
        "fallback_enabled": cfg.fallback_enabled,
        "feedback_enabled": cfg.feedback_enabled,
        "updated_at": cfg.updated_at.isoformat(),
    }


@router.patch(
    "/settings",
    dependencies=[Depends(require_permissions(PermissionKey.SYSTEM_CONFIG))],
)
async def update_admin_ai_settings(
    body: AdminAISettingsUpdateRequest,
    admin: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    cfg = await CopilotService(session).update_platform_settings(
        updates=body.model_dump(exclude_none=True), actor_id=admin.id
    )
    return {
        "copilot_enabled": cfg.copilot_enabled,
        "default_model": cfg.default_model,
        "reasoning_model": cfg.reasoning_model,
        "daily_request_limit": cfg.daily_request_limit,
        "global_monthly_token_budget": cfg.global_monthly_token_budget,
        "search_grounding_enabled": cfg.search_grounding_enabled,
        "updated_at": cfg.updated_at.isoformat(),
    }


@router.get("/feedback")
async def get_admin_ai_feedback(
    limit: int = Query(default=100, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await session.execute(
            select(AIFeedback).order_by(AIFeedback.created_at.desc()).limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "message_id": str(r.message_id),
            "feedback_type": r.feedback_type,
            "feedback_category": r.feedback_category,
            "feedback_comment": r.feedback_comment,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/errors")
async def get_admin_ai_errors(
    limit: int = Query(default=100, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await session.execute(
            select(AIUsageLog)
            .where(AIUsageLog.request_status == "FAILED")
            .order_by(AIUsageLog.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "operation_type": r.operation_type,
            "model_name": r.model_name,
            "provider_error_code": r.provider_error_code,
            "error_message": r.error_message,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/retrieval-metrics")
async def get_admin_retrieval_metrics(session: AsyncSession = Depends(get_db)) -> dict:
    logs = (
        await session.execute(
            select(KnowledgeSearchLog).order_by(KnowledgeSearchLog.created_at.desc()).limit(200)
        )
    ).scalars().all()
    total = len(logs)
    zero_hits = sum(1 for l in logs if l.result_count == 0)
    avg_ms = round(sum(l.response_time_ms for l in logs) / total, 2) if total else 0.0
    return {
        "total_searches": total,
        "zero_hit_count": zero_hits,
        "hit_rate_pct": round(((total - zero_hits) / total) * 100, 2) if total else 0.0,
        "avg_response_time_ms": avg_ms,
    }


@router.get("/prompts")
async def list_admin_prompts(session: AsyncSession = Depends(get_db)) -> list[dict]:
    tpls = await CopilotService(session).list_prompts()
    return [
        {
            "id": str(t.id),
            "prompt_key": t.prompt_key,
            "prompt_name": t.prompt_name,
            "description": t.description,
            "active_version_id": str(t.active_version_id) if t.active_version_id else None,
            "versions": [
                {
                    "id": str(v.id),
                    "version_number": v.version_number,
                    "status": v.status,
                    "prompt_content": v.prompt_content,
                    "created_at": v.created_at.isoformat(),
                }
                for v in sorted(t.versions, key=lambda x: x.version_number, reverse=True)
            ],
        }
        for t in tpls
    ]


@router.post(
    "/prompts",
    status_code=201,
    dependencies=[Depends(require_permissions(PermissionKey.SYSTEM_CONFIG))],
)
async def create_admin_prompt(
    body: AdminPromptCreateRequest,
    admin: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    t = await CopilotService(session).create_prompt_version(
        prompt_key=body.prompt_key,
        prompt_name=body.prompt_name,
        prompt_content=body.prompt_content,
        description=body.description,
        actor_id=admin.id,
        activate=body.activate,
    )
    return {
        "id": str(t.id),
        "prompt_key": t.prompt_key,
        "active_version_id": str(t.active_version_id) if t.active_version_id else None,
        "versions_count": len(t.versions),
    }


@router.post("/prompts/{prompt_id}/test")
async def test_admin_prompt(
    prompt_id: uuid.UUID,
    body: AdminPromptTestRequest,
    admin: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    tpls = await CopilotService(session).list_prompts()
    tpl = next((t for t in tpls if t.id == prompt_id), None)
    if tpl is None:
        return {"output": "Prompt template not found."}
    ver = next(
        (v for v in tpl.versions if (body.version_id and v.id == body.version_id) or v.id == tpl.active_version_id),
        tpl.versions[0] if tpl.versions else None,
    )
    sys_prompt = ver.prompt_content if ver else "You are TNPSC AI Academy Copilot."
    out = await AIService(session).generate_text(
        body.test_input,
        system_instruction=sys_prompt,
        operation_type="ADMIN_PROMPT_TEST",
        user_id=admin.id,
    )
    return {"prompt_key": tpl.prompt_key, "output": out}


@router.post(
    "/prompts/{prompt_id}/activate",
    dependencies=[Depends(require_permissions(PermissionKey.SYSTEM_CONFIG))],
)
async def activate_admin_prompt(
    prompt_id: uuid.UUID,
    body: AdminPromptActivateRequest,
    admin: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    t = await CopilotService(session).activate_prompt_version(
        prompt_id=prompt_id, version_id=body.version_id, actor_id=admin.id
    )
    return {"id": str(t.id), "active_version_id": str(t.active_version_id)}
