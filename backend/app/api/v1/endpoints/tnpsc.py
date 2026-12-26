"""Read-only public API for the canonical TNPSC PYQ bank."""

import hmac
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, get_approved_verified_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.tnpsc import TNPSCIngestionChunk, TNPSCPaper, TNPSCQuestion, TNPSCQuestionAppearance
from app.tnpsc.exam_json_import import _question_and_options

router = APIRouter(prefix="/tnpsc", tags=["TNPSC PYQ Bank"])


def _display_question_content(question: TNPSCQuestion) -> tuple[str | None, dict]:
    """Render a safe OCR-cleaned preview without changing the imported source record."""
    raw_record = (question.raw_import_data or {}).get("record")
    if question.needs_review and isinstance(raw_record, dict):
        cleaned_text, cleaned_options, _recovered = _question_and_options(raw_record)
        return cleaned_text, cleaned_options
    return question.question_en, question.options


@router.get("/questions")
async def list_questions(exam: str | None = None, year: int | None = Query(default=None, ge=1900, le=2100), paper_id: uuid.UUID | None = None, paper_section: str | None = None, subject_unit: str | None = None, key_status: str | None = None, lang: str = Query("both", pattern="^(en|ta|both)$"), q: str | None = Query(default=None, max_length=200), needs_review: bool | None = None, page: int = Query(1, ge=1), limit: int = Query(30, ge=1, le=100), session: AsyncSession = Depends(get_db), _ctx: AuthContext = Depends(get_approved_verified_user)):
    stmt = select(TNPSCQuestion)
    count_stmt = select(func.count(func.distinct(TNPSCQuestion.id)))
    if paper_section:
        section_filter = select(TNPSCQuestionAppearance.question_id).where(
            TNPSCQuestionAppearance.paper_section == paper_section
        )
        stmt = stmt.where(TNPSCQuestion.id.in_(section_filter))
        count_stmt = count_stmt.where(TNPSCQuestion.id.in_(section_filter))
    if exam or year is not None:
        paper_filter = select(TNPSCQuestionAppearance.question_id).join(TNPSCQuestionAppearance.paper)
        if exam:
            paper_filter = paper_filter.where(TNPSCPaper.exam == exam)
        if year is not None:
            paper_filter = paper_filter.where(TNPSCPaper.year == year)
        stmt = stmt.where(TNPSCQuestion.id.in_(paper_filter))
        count_stmt = count_stmt.where(TNPSCQuestion.id.in_(paper_filter))
    if paper_id is not None:
        stmt = stmt.where(TNPSCQuestion.id.in_(select(TNPSCQuestionAppearance.question_id).where(TNPSCQuestionAppearance.paper_id == paper_id)))
        count_stmt = count_stmt.where(TNPSCQuestion.id.in_(select(TNPSCQuestionAppearance.question_id).where(TNPSCQuestionAppearance.paper_id == paper_id)))
    for column, value in ((TNPSCQuestion.subject_unit, subject_unit), (TNPSCQuestion.key_status, key_status)):
        if value:
            stmt = stmt.where(column == value); count_stmt = count_stmt.where(column == value)
    if needs_review is not None:
        stmt = stmt.where(TNPSCQuestion.needs_review == needs_review); count_stmt = count_stmt.where(TNPSCQuestion.needs_review == needs_review)
    if q:
        search = f"%{q.strip()}%"
        criteria = or_(TNPSCQuestion.question_en.ilike(search), TNPSCQuestion.question_ta.ilike(search))
        stmt = stmt.where(criteria); count_stmt = count_stmt.where(criteria)
    total = int((await session.execute(count_stmt)).scalar_one())
    rows = (await session.execute(stmt.order_by(TNPSCQuestion.created_at.desc(), TNPSCQuestion.id).offset((page - 1) * limit).limit(limit))).scalars().all()
    appearance_sources: dict[uuid.UUID, list[dict]] = {}
    if rows:
        source_rows = (await session.execute(select(TNPSCQuestionAppearance, TNPSCPaper).join(TNPSCPaper).where(TNPSCQuestionAppearance.question_id.in_([row.id for row in rows])))).all()
        for appearance, paper in source_rows:
            sources = appearance_sources.setdefault(appearance.question_id, [])
            source = {"exam": paper.exam, "year": paper.year, "paper_name": paper.paper_name, "license_attribution": paper.license_attribution, "canonical_url": paper.canonical_url}
            if source not in sources: sources.append(source)
    items = []
    for row in rows:
        question_en, options = _display_question_content(row)
        items.append({"id": str(row.id), "slug": row.slug, "question_en": question_en if lang in {"en", "both"} else None, "question_ta": row.question_ta if lang in {"ta", "both"} else None, "options": options, "correct_option": row.correct_option, "subject_unit": row.subject_unit, "key_status": row.key_status, "needs_review": row.needs_review, "review_reasons": row.review_reasons, "attributions": appearance_sources.get(row.id, [])})
    return {"items": items, "total": total, "page": page, "limit": limit, "pages": (total + limit - 1) // limit}


@router.get("/questions/{id_or_slug}")
async def question_detail(id_or_slug: str, session: AsyncSession = Depends(get_db), _ctx: AuthContext = Depends(get_approved_verified_user)):
    conditions = [TNPSCQuestion.slug == id_or_slug]
    try:
        conditions.append(TNPSCQuestion.id == uuid.UUID(id_or_slug))
    except ValueError:
        pass
    question = (await session.execute(select(TNPSCQuestion).where(or_(*conditions)))).scalars().first()
    if not question:
        raise HTTPException(404, "Question not found")
    appearances = (await session.execute(select(TNPSCQuestionAppearance, TNPSCPaper).join(TNPSCPaper).where(TNPSCQuestionAppearance.question_id == question.id))).all()
    question_en, options = _display_question_content(question)
    return {"id": str(question.id), "slug": question.slug, "question_en": question_en, "question_ta": question.question_ta, "options": options, "correct_option": question.correct_option, "explanation_en": question.explanation_en, "explanation_ta": question.explanation_ta, "key_status": question.key_status, "needs_review": question.needs_review, "review_reasons": question.review_reasons, "appearances": [{"exam": paper.exam, "year": paper.year, "paper_name": paper.paper_name, "paper_section": appearance.paper_section, "q_no": appearance.q_no, "answer_in_paper": appearance.answer_in_paper, "canonical_url": paper.canonical_url, "license_attribution": paper.license_attribution} for appearance, paper in appearances]}


@router.get("/papers")
async def list_papers(exam: str | None = None, year: int | None = None, session: AsyncSession = Depends(get_db), _ctx: AuthContext = Depends(get_approved_verified_user)):
    stmt = select(TNPSCPaper).order_by(TNPSCPaper.year.desc().nullslast(), TNPSCPaper.exam, TNPSCPaper.paper_name)
    if exam: stmt = stmt.where(TNPSCPaper.exam == exam)
    if year is not None: stmt = stmt.where(TNPSCPaper.year == year)
    papers = (await session.execute(stmt)).scalars().all()
    output = []
    for paper in papers:
        counts = (await session.execute(select(TNPSCIngestionChunk.status, func.count()).where(TNPSCIngestionChunk.paper_id == paper.id).group_by(TNPSCIngestionChunk.status))).all()
        chunk_counts = {status: 0 for status in ("pending", "done", "failed", "needs_review")}
        chunk_counts.update(dict(counts))
        output.append({"id": str(paper.id), "exam": paper.exam, "year": paper.year, "paper_name": paper.paper_name, "subject_code": paper.subject_code, "key_status": paper.key_status, "source_type": paper.source_type, "license_attribution": paper.license_attribution, "canonical_url": paper.canonical_url, "ingestion_status": paper.ingestion_status, "chunks": chunk_counts})
    return {"items": output, "total": len(output)}


@router.get("/stats")
async def stats(session: AsyncSession = Depends(get_db), _ctx: AuthContext = Depends(get_approved_verified_user)):
    async def grouped(model, column):
        return {str(key or "unknown"): int(count) for key, count in (await session.execute(select(column, func.count()).select_from(model).group_by(column))).all()}
    return {"papers": await grouped(TNPSCPaper, TNPSCPaper.exam), "papers_by_year": await grouped(TNPSCPaper, TNPSCPaper.year), "papers_by_key_status": await grouped(TNPSCPaper, TNPSCPaper.key_status), "questions_by_key_status": await grouped(TNPSCQuestion, TNPSCQuestion.key_status), "questions_by_review_status": await grouped(TNPSCQuestion, TNPSCQuestion.needs_review)}


def _run_cli(command: str) -> None:
    import subprocess, sys
    from pathlib import Path
    backend_root = Path(__file__).resolve().parents[4]
    subprocess.run([sys.executable, "-m", "app.tnpsc.cli", command], cwd=backend_root, check=False)


def _run_ingest() -> None:
    import subprocess, sys
    from pathlib import Path
    backend_root = Path(__file__).resolve().parents[4]
    subprocess.run([sys.executable, "-m", "app.tnpsc.cli", "chunk"], cwd=backend_root, check=False)
    subprocess.run([sys.executable, "-m", "app.tnpsc.cli", "extract"], cwd=backend_root, check=False)


async def _admin_trigger(command: str, authorization: str | None) -> dict:
    token = get_settings().TNPSC_ADMIN_TOKEN.strip()
    if not token:
        raise HTTPException(404, "Ingestion trigger is disabled")
    supplied = (authorization or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(token, supplied):
        raise HTTPException(403, "Invalid ingestion token")
    return {"status": "accepted", "command": command}


@router.post("/admin/discover", status_code=202)
async def admin_discover(background: BackgroundTasks, authorization: str | None = Header(default=None)):
    result = await _admin_trigger("discover", authorization); background.add_task(_run_cli, "discover"); return result


@router.post("/admin/ingest", status_code=202)
async def admin_ingest(background: BackgroundTasks, authorization: str | None = Header(default=None)):
    result = await _admin_trigger("ingest", authorization); background.add_task(_run_ingest); return result
