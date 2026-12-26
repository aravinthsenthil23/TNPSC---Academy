"""FastAPI read & admin endpoints for the self-hosted TNPSC updates scraper."""

from __future__ import annotations

import hmac
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db, get_session_factory
from app.tnpsc_scraper.exporter import serialize_csv, serialize_json
from app.tnpsc_scraper.repository import SqlAlchemyScraperRepository
from app.tnpsc_scraper.service import run_scraper_pipeline

router = APIRouter(prefix="/tnpsc-scraper", tags=["TNPSC Updates Scraper"])


async def _run_scraper_in_background() -> None:
    async with get_session_factory()() as session:
        repo = SqlAlchemyScraperRepository(session)
        await run_scraper_pipeline(repo)


@router.get("/documents")
async def list_scraped_documents(
    doc_type: str | None = Query(default=None),
    exam_group: str | None = Query(default=None),
    exam_year: int | None = Query(default=None, ge=1990, le=2100),
    q: str | None = Query(default=None, max_length=200),
    only_new_since_run: str | None = Query(default=None),
    prefer_final: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=30, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
) -> dict:
    repo = SqlAlchemyScraperRepository(session)
    items, total, last_run_at = await repo.list_documents(
        doc_type=doc_type,
        exam_group=exam_group,
        exam_year=exam_year,
        q=q,
        only_new_since_run=only_new_since_run,
        prefer_final=prefer_final,
        page=page,
        limit=limit,
    )
    return {
        "items": [item.to_export_dict() for item in items],
        "total": total,
        "page": page,
        "limit": limit,
        "last_run_at": last_run_at.isoformat() if last_run_at else None,
    }


@router.get("/runs")
async def list_scrape_runs(
    limit: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
) -> dict:
    repo = SqlAlchemyScraperRepository(session)
    runs = await repo.list_runs(limit=limit)
    return {"items": [run.model_dump(mode="json") for run in runs], "total": len(runs)}


@router.get("/export")
async def export_scraped_documents(
    format: Literal["json", "csv"] = Query(default="json"),
    doc_type: str | None = Query(default=None),
    exam_group: str | None = Query(default=None),
    exam_year: int | None = Query(default=None, ge=1990, le=2100),
    q: str | None = Query(default=None, max_length=200),
    only_new_since_run: str | None = Query(default=None),
    prefer_final: bool = Query(default=False),
    session: AsyncSession = Depends(get_db),
) -> Response:
    repo = SqlAlchemyScraperRepository(session)
    items, _total, _ = await repo.list_documents(
        doc_type=doc_type,
        exam_group=exam_group,
        exam_year=exam_year,
        q=q,
        only_new_since_run=only_new_since_run,
        prefer_final=prefer_final,
        page=1,
        limit=100000,
    )
    if format == "csv":
        return Response(
            content=serialize_csv(items),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="tnpsc_scraped_documents.csv"'},
        )
    return Response(
        content=serialize_json(items),
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="tnpsc_scraped_documents.json"'},
    )


@router.post("/admin/run", status_code=202)
async def trigger_scrape_run(
    background: BackgroundTasks,
    authorization: str | None = Header(default=None),
) -> dict:
    token = get_settings().TNPSC_ADMIN_TOKEN.strip()
    if not token:
        raise HTTPException(status_code=404, detail="Admin scrape trigger is disabled")
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")
    supplied = authorization.removeprefix("Bearer ").strip()
    if not supplied or not hmac.compare_digest(token, supplied):
        raise HTTPException(status_code=403, detail="Invalid admin token")
    background.add_task(_run_scraper_in_background)
    return {"status": "accepted"}
