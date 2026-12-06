"""Phase 9 & 10 REST API Endpoints: Current Affairs Intelligence & Consolidated Enterprise Admin."""

from datetime import date
import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permissions, require_roles
from app.db.session import get_db
from app.models.rbac import PermissionKey, RoleName
from app.services.admin_portal_service import AdminPortalService
from app.services.current_affairs_service import CurrentAffairsService

router = APIRouter(tags=["Phase 9 & 10 - Current Affairs & Enterprise Admin"])


# ------------------------------------------------------------------
# Schemas
# ------------------------------------------------------------------
class SourceCreateRequest(BaseModel):
    name: str
    source_type: str = "RSS"
    base_url: str
    feed_url: str | None = None
    authority_level: str = "OFFICIAL_GOV"
    is_active: bool = True
    sync_interval_hours: int = 24


class ArticleCreateRequest(BaseModel):
    source_id: uuid.UUID | None = None
    title_en: str
    title_ta: str | None = None
    category: str = "TAMIL_NADU"
    source_name: str
    source_url: str
    original_published_date: date | None = None
    event_date: date | None = None
    original_language: str = "en"
    summary_en: str
    summary_ta: str | None = None
    explanation_en: str | None = None
    explanation_ta: str | None = None
    key_facts: list[str] = Field(default_factory=list)
    revision_points: list[str] = Field(default_factory=list)


class ArticleReviewRequest(BaseModel):
    decision: str  # VERIFIED | REJECTED
    publish: bool = False


class QuizCreateRequest(BaseModel):
    title: str
    quiz_type: str = "DAILY"
    category: str | None = None
    exam_category_id: uuid.UUID | None = None
    quiz_date: date | None = None
    publication_status: str = "PUBLISHED"
    questions: list[dict] = Field(default_factory=list)


# ------------------------------------------------------------------
# Student Current Affairs Endpoints
# ------------------------------------------------------------------
@router.get("/current-affairs/articles")
async def list_published_current_affairs(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await CurrentAffairsService(session).list_articles(
        published_only=True,
        category=category,
        search=search,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/current-affairs/quizzes")
async def list_published_ca_quizzes(
    _ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await CurrentAffairsService(session).list_quizzes(published_only=True)


@router.get("/current-affairs/compilations/{year}/{month}/pdf")
async def download_monthly_ca_pdf(
    year: int,
    month: int,
    language: str = Query(default="en"),
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    pdf_bytes = await CurrentAffairsService(session).generate_monthly_pdf(
        year=year, month=month, language=language, actor_id=ctx.user.id
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="tnpsc_ca_{year}_{month:02d}_{language}.pdf"'},
    )


# ------------------------------------------------------------------
# Admin Current Affairs Management Endpoints
# ------------------------------------------------------------------
@router.get("/admin/current-affairs/sources")
async def admin_list_ca_sources(
    _ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN, RoleName.CONTENT_MANAGER)),
    session: AsyncSession = Depends(get_db),
):
    return await CurrentAffairsService(session).list_sources()


@router.post("/admin/current-affairs/sources", status_code=201)
async def admin_create_ca_source(
    payload: SourceCreateRequest,
    ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN, RoleName.CONTENT_MANAGER)),
    session: AsyncSession = Depends(get_db),
):
    return await CurrentAffairsService(session).create_source(
        admin_id=ctx.user.id, data=payload.model_dump()
    )


@router.post("/admin/current-affairs/sources/{source_id}/sync")
async def admin_sync_ca_source(
    source_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN, RoleName.CONTENT_MANAGER)),
    session: AsyncSession = Depends(get_db),
):
    return await CurrentAffairsService(session).sync_source(source_id=source_id)


@router.get("/admin/current-affairs/articles")
async def admin_list_ca_articles(
    category: str | None = Query(default=None),
    _ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN, RoleName.CONTENT_MANAGER)),
    session: AsyncSession = Depends(get_db),
):
    return await CurrentAffairsService(session).list_articles(published_only=False, category=category)


@router.post("/admin/current-affairs/articles", status_code=201)
async def admin_create_ca_article(
    payload: ArticleCreateRequest,
    _ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN, RoleName.CONTENT_MANAGER)),
    session: AsyncSession = Depends(get_db),
):
    return await CurrentAffairsService(session).create_article(data=payload.model_dump())


@router.post("/admin/current-affairs/articles/{article_id}/generate-draft")
async def admin_generate_ca_draft(
    article_id: uuid.UUID,
    _ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN, RoleName.CONTENT_MANAGER)),
    session: AsyncSession = Depends(get_db),
):
    return await CurrentAffairsService(session).generate_gemini_draft(article_id=article_id)


@router.post("/admin/current-affairs/articles/{article_id}/review")
async def admin_review_ca_article(
    article_id: uuid.UUID,
    payload: ArticleReviewRequest,
    ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN, RoleName.CONTENT_MANAGER)),
    session: AsyncSession = Depends(get_db),
):
    return await CurrentAffairsService(session).review_and_publish_article(
        article_id=article_id,
        actor_id=ctx.user.id,
        decision=payload.decision,
        publish=payload.publish,
    )


@router.post("/admin/current-affairs/quizzes", status_code=201)
async def admin_create_ca_quiz(
    payload: QuizCreateRequest,
    ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN, RoleName.CONTENT_MANAGER)),
    session: AsyncSession = Depends(get_db),
):
    return await CurrentAffairsService(session).create_quiz(
        admin_id=ctx.user.id, data=payload.model_dump()
    )


# ------------------------------------------------------------------
# Phase 10: Consolidated Enterprise Admin Endpoints
# ------------------------------------------------------------------
@router.get("/admin/enterprise/executive-dashboard")
async def get_enterprise_executive_dashboard(
    _ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
):
    return await AdminPortalService(session).get_executive_dashboard()


@router.get("/admin/enterprise/roles-permissions")
async def get_enterprise_roles_permissions(
    _ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
):
    return await AdminPortalService(session).get_roles_and_permissions()


@router.get("/admin/enterprise/audit-logs")
async def get_enterprise_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _ctx: AuthContext = Depends(require_roles(RoleName.ADMIN, RoleName.SUPER_ADMIN)),
    session: AsyncSession = Depends(get_db),
):
    return await AdminPortalService(session).list_audit_logs(limit=limit)
