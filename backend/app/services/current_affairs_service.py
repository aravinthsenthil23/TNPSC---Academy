"""Phase 9: Current Affairs Intelligence, Ingestion, Grounded Gemini Drafts, Quizzes & Monthly PDF."""

from datetime import date, datetime, timezone
import hashlib
import uuid
import xml.etree.ElementTree as ET

import fitz
import httpx
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.current_affairs import (
    CurrentAffairsArticle,
    CurrentAffairsCategory,
    CurrentAffairsCompilation,
    CurrentAffairsQuiz,
    CurrentAffairsQuizQuestion,
    CurrentAffairsSource,
)
from app.services.ai_service import AIService


class GeminiCurrentAffairsDraft(BaseModel):
    summary_en: str
    summary_ta: str | None = None
    explanation_en: str
    explanation_ta: str | None = None
    key_facts: list[str] = Field(default_factory=list)
    revision_points: list[str] = Field(default_factory=list)


class CurrentAffairsService:
    """Manages official CA sources, ingestion, human-reviewed articles, quizzes, and PDF compilations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ------------------------------------------------------------------
    # Sources & Controlled Ingestion
    # ------------------------------------------------------------------
    async def list_sources(self) -> list[dict]:
        rows = (
            await self.session.execute(
                select(CurrentAffairsSource).order_by(CurrentAffairsSource.created_at.desc())
            )
        ).scalars().all()
        return [
            {
                "id": str(s.id),
                "name": s.name,
                "source_type": s.source_type,
                "base_url": s.base_url,
                "feed_url": s.feed_url,
                "authority_level": s.authority_level,
                "is_active": s.is_active,
                "last_synced_at": s.last_synced_at.isoformat() if s.last_synced_at else None,
                "last_sync_status": s.last_sync_status,
                "last_sync_error": s.last_sync_error,
            }
            for s in rows
        ]

    async def create_source(self, *, admin_id: uuid.UUID, data: dict) -> dict:
        src = CurrentAffairsSource(
            name=data["name"].strip(),
            source_type=data.get("source_type", "RSS"),
            base_url=data["base_url"].strip(),
            feed_url=data.get("feed_url"),
            authority_level=data.get("authority_level", "OFFICIAL_GOV"),
            is_active=bool(data.get("is_active", True)),
            sync_interval_hours=int(data.get("sync_interval_hours", 24)),
            created_by=admin_id,
        )
        self.session.add(src)
        await self.session.commit()
        await self.session.refresh(src)
        return {"id": str(src.id), "name": src.name, "authority_level": src.authority_level}

    async def sync_source(self, *, source_id: uuid.UUID) -> dict:
        src = (
            await self.session.execute(
                select(CurrentAffairsSource).where(CurrentAffairsSource.id == source_id)
            )
        ).scalar_one_or_none()
        if src is None:
            raise NotFoundError("Current affairs source not found.")
        if not src.feed_url:
            src.last_synced_at = datetime.now(timezone.utc)
            src.last_sync_status = "SKIPPED_NO_FEED"
            await self.session.commit()
            return {"source_id": str(src.id), "imported": 0, "status": src.last_sync_status}

        imported = 0
        try:
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=False) as client:
                resp = await client.get(src.feed_url)
                resp.raise_for_status()
            root = ET.fromstring(resp.text)
            for item in root.findall(".//item")[:15]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or src.base_url).strip()
                desc = (item.findtext("description") or title).strip()
                if not title:
                    continue
                chk = hashlib.sha256(f"{src.id}:{title}:{link}".encode()).hexdigest()
                exists = (
                    await self.session.execute(
                        select(CurrentAffairsArticle.id).where(CurrentAffairsArticle.content_checksum == chk)
                    )
                ).scalar_one_or_none()
                if exists is not None:
                    continue
                self.session.add(
                    CurrentAffairsArticle(
                        source_id=src.id,
                        title_en=title[:350],
                        category=CurrentAffairsCategory.NATIONAL.value,
                        source_name=src.name,
                        source_url=link,
                        original_published_date=datetime.now(timezone.utc).date(),
                        summary_en=desc[:2000],
                        content_checksum=chk,
                        verification_status="PENDING_REVIEW",
                        publication_status="DRAFT",
                    )
                )
                imported += 1
            src.last_synced_at = datetime.now(timezone.utc)
            src.last_sync_status = "SUCCESS"
            src.last_sync_error = None
        except Exception as exc:
            src.last_synced_at = datetime.now(timezone.utc)
            src.last_sync_status = "FAILED"
            src.last_sync_error = str(exc)[:500]
        await self.session.commit()
        return {
            "source_id": str(src.id),
            "imported": imported,
            "status": src.last_sync_status,
            "error": src.last_sync_error,
        }

    # ------------------------------------------------------------------
    # Articles (Human Review Required Before Publication)
    # ------------------------------------------------------------------
    async def create_article(self, *, data: dict) -> dict:
        title = data["title_en"].strip()
        src_url = data["source_url"].strip()
        chk = hashlib.sha256(f"{title}:{src_url}".encode()).hexdigest()
        dup = (
            await self.session.execute(
                select(CurrentAffairsArticle.id).where(CurrentAffairsArticle.content_checksum == chk)
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise ConflictError("Duplicate current affairs article detected.")

        art = CurrentAffairsArticle(
            source_id=data.get("source_id"),
            title_en=title,
            title_ta=data.get("title_ta"),
            category=data.get("category", CurrentAffairsCategory.TAMIL_NADU.value),
            source_name=data["source_name"].strip(),
            source_url=src_url,
            original_published_date=data.get("original_published_date"),
            event_date=data.get("event_date"),
            original_language=data.get("original_language", "en"),
            summary_en=data["summary_en"].strip(),
            summary_ta=data.get("summary_ta"),
            explanation_en=data.get("explanation_en"),
            explanation_ta=data.get("explanation_ta"),
            key_facts=data.get("key_facts") or [],
            revision_points=data.get("revision_points") or [],
            syllabus_topic_ids=data.get("syllabus_topic_ids") or [],
            exam_category_ids=data.get("exam_category_ids") or [],
            content_checksum=chk,
            verification_status="PENDING_REVIEW",
            publication_status="DRAFT",
        )
        self.session.add(art)
        await self.session.commit()
        await self.session.refresh(art)
        return self._serialize_article(art)

    async def generate_gemini_draft(self, *, article_id: uuid.UUID) -> dict:
        art = await self._load_article(article_id=article_id)
        ai = AIService(self.session)
        if ai.settings.is_gemini_configured:
            try:
                draft = await ai.generate_structured(
                    untrusted_document_text=f"TITLE: {art.title_en}\nSOURCE: {art.source_name}\nSUMMARY: {art.summary_en}",
                    task_instruction=(
                        "Generate a concise TNPSC-oriented educational summary, explanation, Tamil summary/explanation, "
                        "key facts, and revision points strictly from the provided source text. Do not invent facts or dates."
                    ),
                    response_schema=GeminiCurrentAffairsDraft,
                    operation_type="CURRENT_AFFAIRS_DRAFT",
                )
                art.summary_en = draft.summary_en
                art.summary_ta = draft.summary_ta or art.summary_ta
                art.explanation_en = draft.explanation_en
                art.explanation_ta = draft.explanation_ta or art.explanation_ta
                art.key_facts = draft.key_facts
                art.revision_points = draft.revision_points
                art.verification_status = "PENDING_REVIEW"
                await self.session.commit()
                return self._serialize_article(art)
            except Exception:
                pass

        # Grounded deterministic draft fallback
        art.explanation_en = art.explanation_en or f"Verified summary from {art.source_name}: {art.summary_en}"
        art.revision_points = art.revision_points or [art.title_en]
        art.verification_status = "PENDING_REVIEW"
        await self.session.commit()
        return self._serialize_article(art)

    async def review_and_publish_article(
        self,
        *,
        article_id: uuid.UUID,
        actor_id: uuid.UUID,
        decision: str,
        publish: bool = False,
    ) -> dict:
        art = await self._load_article(article_id=article_id)
        if decision not in {"VERIFIED", "REJECTED"}:
            raise ValidationError("decision must be VERIFIED or REJECTED.")
        art.verification_status = decision
        art.reviewed_by = actor_id
        if publish:
            if decision != "VERIFIED":
                raise ValidationError("Only VERIFIED current affairs articles can be published.")
            art.publication_status = "PUBLISHED"
            art.published_by = actor_id
            art.published_at = datetime.now(timezone.utc)
        await self.session.commit()
        await self.session.refresh(art)
        return self._serialize_article(art)

    async def list_articles(
        self,
        *,
        published_only: bool = True,
        category: str | None = None,
        search: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[dict]:
        stmt = select(CurrentAffairsArticle).order_by(
            CurrentAffairsArticle.event_date.desc().nullslast(),
            CurrentAffairsArticle.created_at.desc(),
        )
        if published_only:
            stmt = stmt.where(
                CurrentAffairsArticle.publication_status == "PUBLISHED",
                CurrentAffairsArticle.verification_status == "VERIFIED",
            )
        if category:
            stmt = stmt.where(CurrentAffairsArticle.category == category)
        if search:
            like = f"%{search.strip()}%"
            stmt = stmt.where(
                CurrentAffairsArticle.title_en.ilike(like)
                | CurrentAffairsArticle.summary_en.ilike(like)
            )
        if date_from:
            stmt = stmt.where(CurrentAffairsArticle.original_published_date >= date_from)
        if date_to:
            stmt = stmt.where(CurrentAffairsArticle.original_published_date <= date_to)
        rows = (await self.session.execute(stmt.limit(100))).scalars().all()
        return [self._serialize_article(a) for a in rows]

    # ------------------------------------------------------------------
    # Current Affairs Quizzes (Verified Only)
    # ------------------------------------------------------------------
    async def create_quiz(self, *, admin_id: uuid.UUID, data: dict) -> dict:
        quiz = CurrentAffairsQuiz(
            title=data["title"].strip(),
            quiz_type=data.get("quiz_type", "DAILY"),
            category=data.get("category"),
            exam_category_id=data.get("exam_category_id"),
            quiz_date=data.get("quiz_date") or datetime.now(timezone.utc).date(),
            publication_status=data.get("publication_status", "DRAFT"),
            created_by=admin_id,
        )
        self.session.add(quiz)
        await self.session.flush()
        for q in data.get("questions", []):
            self.session.add(
                CurrentAffairsQuizQuestion(
                    quiz_id=quiz.id,
                    article_id=q.get("article_id"),
                    question_text_en=q["question_text_en"],
                    question_text_ta=q.get("question_text_ta"),
                    options=q.get("options", []),
                    accepted_answers=q.get("accepted_answers", ["A"]),
                    explanation_en=q.get("explanation_en"),
                    explanation_ta=q.get("explanation_ta"),
                    event_date=q.get("event_date"),
                    source_reference=q.get("source_reference"),
                    verification_status=q.get("verification_status", "VERIFIED"),
                )
            )
        await self.session.commit()
        return {"id": str(quiz.id), "title": quiz.title, "publication_status": quiz.publication_status}

    async def list_quizzes(self, *, published_only: bool = True) -> list[dict]:
        stmt = select(CurrentAffairsQuiz).order_by(CurrentAffairsQuiz.quiz_date.desc())
        if published_only:
            stmt = stmt.where(CurrentAffairsQuiz.publication_status == "PUBLISHED")
        quizzes = (await self.session.execute(stmt.limit(50))).scalars().all()
        out = []
        for qz in quizzes:
            qs = (
                await self.session.execute(
                    select(CurrentAffairsQuizQuestion).where(CurrentAffairsQuizQuestion.quiz_id == qz.id)
                )
            ).scalars().all()
            out.append(
                {
                    "id": str(qz.id),
                    "title": qz.title,
                    "quiz_type": qz.quiz_type,
                    "category": qz.category,
                    "quiz_date": qz.quiz_date.isoformat(),
                    "publication_status": qz.publication_status,
                    "questions": [
                        {
                            "id": str(q.id),
                            "question_text_en": q.question_text_en,
                            "question_text_ta": q.question_text_ta,
                            "options": q.options,
                            "accepted_answers": q.accepted_answers,
                            "explanation_en": q.explanation_en,
                            "source_reference": q.source_reference,
                        }
                        for q in qs
                    ],
                }
            )
        return out

    # ------------------------------------------------------------------
    # Monthly Current Affairs Compilation PDF (PyMuPDF)
    # ------------------------------------------------------------------
    async def generate_monthly_pdf(self, *, year: int, month: int, language: str = "en", actor_id: uuid.UUID | None = None) -> bytes:
        articles = (
            await self.session.execute(
                select(CurrentAffairsArticle)
                .where(
                    CurrentAffairsArticle.publication_status == "PUBLISHED",
                    CurrentAffairsArticle.verification_status == "VERIFIED",
                    func.extract("year", CurrentAffairsArticle.original_published_date) == year,
                    func.extract("month", CurrentAffairsArticle.original_published_date) == month,
                )
                .order_by(CurrentAffairsArticle.category.asc(), CurrentAffairsArticle.original_published_date.asc())
            )
        ).scalars().all()

        doc = fitz.open()
        page = doc.new_page()
        y = 50
        page.insert_text((50, y), f"TNPSC AI Academy — Current Affairs ({year}-{month:02d})", fontsize=16)
        y += 28
        page.insert_text((50, y), f"Verified Articles: {len(articles)} | Language: {language}", fontsize=10)
        y += 24
        for idx, a in enumerate(articles, start=1):
            if y > 740:
                page = doc.new_page()
                y = 50
            title = (a.title_ta if language == "ta" and a.title_ta else a.title_en)[:100]
            summary = (a.summary_ta if language == "ta" and a.summary_ta else a.summary_en)[:220]
            page.insert_text((50, y), f"{idx}. [{a.category}] {title}", fontsize=11)
            y += 16
            page.insert_text((60, y), f"Source: {a.source_name} | Event: {a.event_date or a.original_published_date}", fontsize=8)
            y += 14
            page.insert_text((60, y), summary, fontsize=9)
            y += 22

        pdf_bytes = doc.tobytes()
        doc.close()

        existing = (
            await self.session.execute(
                select(CurrentAffairsCompilation).where(
                    CurrentAffairsCompilation.year == year,
                    CurrentAffairsCompilation.month == month,
                    CurrentAffairsCompilation.language == language,
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            self.session.add(
                CurrentAffairsCompilation(
                    year=year,
                    month=month,
                    language=language,
                    title=f"Current Affairs Compilation {year}-{month:02d}",
                    article_count=len(articles),
                    generated_by=actor_id,
                )
            )
        else:
            existing.article_count = len(articles)
            existing.generated_at = datetime.now(timezone.utc)
        await self.session.commit()
        return pdf_bytes

    async def _load_article(self, *, article_id: uuid.UUID) -> CurrentAffairsArticle:
        art = (
            await self.session.execute(
                select(CurrentAffairsArticle).where(CurrentAffairsArticle.id == article_id)
            )
        ).scalar_one_or_none()
        if art is None:
            raise NotFoundError("Current affairs article not found.")
        return art

    @staticmethod
    def _serialize_article(a: CurrentAffairsArticle) -> dict:
        return {
            "id": str(a.id),
            "title_en": a.title_en,
            "title_ta": a.title_ta,
            "category": a.category,
            "source_name": a.source_name,
            "source_url": a.source_url,
            "original_published_date": a.original_published_date.isoformat() if a.original_published_date else None,
            "event_date": a.event_date.isoformat() if a.event_date else None,
            "retrieved_at": a.retrieved_at.isoformat(),
            "original_language": a.original_language,
            "summary_en": a.summary_en,
            "summary_ta": a.summary_ta,
            "explanation_en": a.explanation_en,
            "explanation_ta": a.explanation_ta,
            "key_facts": a.key_facts or [],
            "revision_points": a.revision_points or [],
            "verification_status": a.verification_status,
            "publication_status": a.publication_status,
            "version_number": a.version_number,
            "published_at": a.published_at.isoformat() if a.published_at else None,
        }
