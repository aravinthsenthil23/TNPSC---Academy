"""Service layer for Bookmarks, Private Notes, Highlights, Reading Progress, Flashcards, Search, Feedback & Bulk AI Jobs."""

from datetime import datetime, timezone
import uuid

from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.models.audit_log import AuditLog
from app.models.learning import MaterialPublicationStatus, StudyMaterial, StudyMaterialVersion
from app.models.pyq import OfficialAnswerKey, PreviousYearPaper, PreviousYearQuestion, QuestionExplanation
from app.models.student_learning import (
    Bookmark,
    ContentFeedback,
    ContentGenerationJob,
    Flashcard,
    FlashcardDeck,
    FlashcardReview,
    PersonalNote,
    ReadingProgress,
    StudentHighlight,
    StudyActivityLog,
)
from app.models.syllabus import ExamCategory, Subject, SyllabusContentMapping, Topic, Unit
from app.services.ai_service import AIService
from app.services.rag_retrieval_service import RAGRetrievalService
from app.services.study_material_service import StudyMaterialService


class GeneratedFlashcardItem(BaseModel):
    question_en: str
    question_ta: str | None = None
    answer_en: str
    answer_ta: str | None = None
    explanation: str | None = None
    difficulty: str = "STANDARD"


class GeneratedFlashcardDeckOutput(BaseModel):
    cards: list[GeneratedFlashcardItem] = Field(default_factory=list)


class StudentLearningService:
    """Manages private student workspaces, global search, coverage analytics & bulk AI generation."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.rag = RAGRetrievalService(session)

    # --- Student Bookmarks ---
    async def list_bookmarks(self, student_id: uuid.UUID) -> list[Bookmark]:
        return list(
            (
                await self.session.execute(
                    select(Bookmark)
                    .where(Bookmark.student_id == student_id)
                    .order_by(Bookmark.created_at.desc())
                )
            )
            .scalars()
            .all()
        )

    async def create_bookmark(
        self,
        *,
        student_id: uuid.UUID,
        resource_type: str,
        resource_id: str,
        title_snapshot: str | None,
        metadata_json: dict | None,
    ) -> Bookmark:
        existing = (
            await self.session.execute(
                select(Bookmark).where(
                    Bookmark.student_id == student_id,
                    Bookmark.resource_type == resource_type,
                    Bookmark.resource_id == resource_id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("Resource is already bookmarked.")

        bm = Bookmark(
            student_id=student_id,
            resource_type=resource_type,
            resource_id=resource_id,
            title_snapshot=title_snapshot,
            metadata_json=metadata_json,
        )
        self.session.add(bm)
        await self.session.commit()
        await self.session.refresh(bm)
        return bm

    async def delete_bookmark(self, *, student_id: uuid.UUID, bookmark_id: uuid.UUID) -> None:
        bm = (
            await self.session.execute(select(Bookmark).where(Bookmark.id == bookmark_id))
        ).scalar_one_or_none()
        if bm is None:
            raise NotFoundError("Bookmark not found.")
        if bm.student_id != student_id:
            raise ForbiddenError("Cannot delete another student's bookmark.")
        await self.session.delete(bm)
        await self.session.commit()

    # --- Private Personal Notes ---
    async def list_notes(
        self,
        *,
        student_id: uuid.UUID,
        search: str | None = None,
        collection_name: str | None = None,
    ) -> list[PersonalNote]:
        stmt = select(PersonalNote).where(PersonalNote.student_id == student_id)
        if collection_name:
            stmt = stmt.where(PersonalNote.collection_name == collection_name)
        if search:
            pat = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(PersonalNote.title.ilike(pat), PersonalNote.content.ilike(pat))
            )
        stmt = stmt.order_by(PersonalNote.is_pinned.desc(), PersonalNote.updated_at.desc())
        return list((await self.session.execute(stmt)).scalars().all())

    async def create_note(
        self,
        *,
        student_id: uuid.UUID,
        title: str,
        content: str,
        collection_name: str,
        topic_id: uuid.UUID | None,
        resource_type: str | None,
        resource_id: str | None,
        selected_excerpt: str | None,
        tags: list[str] | None,
        is_pinned: bool,
    ) -> PersonalNote:
        note = PersonalNote(
            student_id=student_id,
            title=title.strip(),
            content=content,
            collection_name=collection_name.strip() or "General",
            topic_id=topic_id,
            resource_type=resource_type,
            resource_id=resource_id,
            selected_excerpt=selected_excerpt,
            tags=tags or [],
            is_pinned=is_pinned,
        )
        self.session.add(note)
        await self.session.commit()
        await self.session.refresh(note)
        return note

    async def update_note(
        self,
        *,
        student_id: uuid.UUID,
        note_id: uuid.UUID,
        updates: dict,
    ) -> PersonalNote:
        note = (
            await self.session.execute(select(PersonalNote).where(PersonalNote.id == note_id))
        ).scalar_one_or_none()
        if note is None:
            raise NotFoundError("Personal note not found.")
        if note.student_id != student_id:
            raise ForbiddenError("Cannot edit another student's personal note.")
        for k, v in updates.items():
            if v is not None:
                setattr(note, k, v)
        await self.session.commit()
        await self.session.refresh(note)
        return note

    async def delete_note(self, *, student_id: uuid.UUID, note_id: uuid.UUID) -> None:
        note = (
            await self.session.execute(select(PersonalNote).where(PersonalNote.id == note_id))
        ).scalar_one_or_none()
        if note is None:
            raise NotFoundError("Personal note not found.")
        if note.student_id != student_id:
            raise ForbiddenError("Cannot delete another student's personal note.")
        await self.session.delete(note)
        await self.session.commit()

    # --- Student Highlights ---
    async def list_highlights(
        self, *, student_id: uuid.UUID, material_id: uuid.UUID | None = None
    ) -> list[StudentHighlight]:
        stmt = select(StudentHighlight).where(StudentHighlight.student_id == student_id)
        if material_id:
            ver_ids = list(
                (
                    await self.session.execute(
                        select(StudyMaterialVersion.id).where(
                            StudyMaterialVersion.study_material_id == material_id
                        )
                    )
                )
                .scalars()
                .all()
            )
            if not ver_ids:
                return []
            stmt = stmt.where(StudentHighlight.study_material_version_id.in_(ver_ids))
        return list(
            (await self.session.execute(stmt.order_by(StudentHighlight.created_at.desc())))
            .scalars()
            .all()
        )

    async def create_highlight(
        self,
        *,
        student_id: uuid.UUID,
        study_material_version_id: uuid.UUID,
        selected_text: str,
        anchor_metadata: dict | None,
        highlight_color: str,
        annotation: str | None,
    ) -> StudentHighlight:
        ver = (
            await self.session.execute(
                select(StudyMaterialVersion).where(
                    StudyMaterialVersion.id == study_material_version_id
                )
            )
        ).scalar_one_or_none()
        if ver is None or ver.review_status != MaterialPublicationStatus.PUBLISHED.value:
            raise NotFoundError("Published study material version not found.")

        hl = StudentHighlight(
            student_id=student_id,
            study_material_version_id=study_material_version_id,
            selected_text=selected_text.strip(),
            anchor_metadata=anchor_metadata,
            highlight_color=highlight_color,
            annotation=annotation,
            anchor_valid=True,
        )
        self.session.add(hl)
        await self.session.commit()
        await self.session.refresh(hl)
        return hl

    async def update_highlight(
        self,
        *,
        student_id: uuid.UUID,
        highlight_id: uuid.UUID,
        highlight_color: str | None,
        annotation: str | None,
    ) -> StudentHighlight:
        hl = (
            await self.session.execute(
                select(StudentHighlight).where(StudentHighlight.id == highlight_id)
            )
        ).scalar_one_or_none()
        if hl is None:
            raise NotFoundError("Highlight not found.")
        if hl.student_id != student_id:
            raise ForbiddenError("Cannot modify another student's highlight.")
        if highlight_color:
            hl.highlight_color = highlight_color
        if annotation is not None:
            hl.annotation = annotation
        await self.session.commit()
        await self.session.refresh(hl)
        return hl

    async def delete_highlight(self, *, student_id: uuid.UUID, highlight_id: uuid.UUID) -> None:
        hl = (
            await self.session.execute(
                select(StudentHighlight).where(StudentHighlight.id == highlight_id)
            )
        ).scalar_one_or_none()
        if hl is None:
            raise NotFoundError("Highlight not found.")
        if hl.student_id != student_id:
            raise ForbiddenError("Cannot delete another student's highlight.")
        await self.session.delete(hl)
        await self.session.commit()

    # --- Reading Progress (Never auto-completes on open) ---
    async def upsert_progress(
        self,
        *,
        student_id: uuid.UUID,
        resource_type: str,
        resource_id: str,
        last_position: dict | None,
        active_seconds_delta: int,
        mark_completed: bool = False,
    ) -> ReadingProgress:
        now = datetime.now(timezone.utc)
        bounded_delta = max(0, min(active_seconds_delta, 600))
        row = (
            await self.session.execute(
                select(ReadingProgress).where(
                    ReadingProgress.student_id == student_id,
                    ReadingProgress.resource_type == resource_type,
                    ReadingProgress.resource_id == resource_id,
                )
            )
        ).scalar_one_or_none()

        if row is None:
            row = ReadingProgress(
                student_id=student_id,
                resource_type=resource_type,
                resource_id=resource_id,
                last_position=last_position,
                progress_status="COMPLETED" if mark_completed else "IN_PROGRESS",
                active_reading_seconds=bounded_delta,
                last_accessed_at=now,
                completed_at=now if mark_completed else None,
            )
            self.session.add(row)
        else:
            if last_position is not None:
                row.last_position = last_position
            row.active_reading_seconds += bounded_delta
            row.last_accessed_at = now
            if mark_completed:
                row.progress_status = "COMPLETED"
                row.completed_at = row.completed_at or now
            elif row.progress_status == "NOT_STARTED":
                row.progress_status = "IN_PROGRESS"

        self.session.add(
            StudyActivityLog(
                student_id=student_id,
                resource_type=resource_type,
                resource_id=resource_id,
                activity_type="COMPLETE" if mark_completed else "READ",
                active_duration_seconds=bounded_delta,
            )
        )
        await self.session.commit()
        await self.session.refresh(row)
        return row

    # --- Student Learning Dashboard (100% Real DB Records) ---
    async def get_student_learning_dashboard(self, *, student_id: uuid.UUID) -> dict:
        published_mats = list(
            (
                await self.session.execute(
                    select(StudyMaterial)
                    .where(StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value)
                    .order_by(StudyMaterial.updated_at.desc())
                )
            )
            .scalars()
            .all()
        )
        subjects = list(
            (await self.session.execute(select(Subject).order_by(Subject.name_en.asc())))
            .scalars()
            .all()
        )
        units = list((await self.session.execute(select(Unit))).scalars().all())
        topics = list((await self.session.execute(select(Topic))).scalars().all())
        progress_rows = list(
            (
                await self.session.execute(
                    select(ReadingProgress)
                    .where(ReadingProgress.student_id == student_id)
                    .order_by(ReadingProgress.last_accessed_at.desc())
                )
            )
            .scalars()
            .all()
        )
        bookmarks = await self.list_bookmarks(student_id)
        completed_ids = {
            p.resource_id for p in progress_rows if p.progress_status == "COMPLETED"
        }

        unit_to_subj = {u.id: u.subject_id for u in units}
        units_per_subj: dict[uuid.UUID, int] = {}
        for u in units:
            units_per_subj[u.subject_id] = units_per_subj.get(u.subject_id, 0) + 1
        topics_per_subj: dict[uuid.UUID, int] = {}
        for t in topics:
            sid = unit_to_subj.get(t.unit_id)
            if sid:
                topics_per_subj[sid] = topics_per_subj.get(sid, 0) + 1

        mats_per_subj: dict[uuid.UUID, int] = {}
        completed_topics_per_subj: dict[uuid.UUID, set[uuid.UUID]] = {}
        for m in published_mats:
            mats_per_subj[m.subject_id] = mats_per_subj.get(m.subject_id, 0) + 1
            if str(m.id) in completed_ids and m.topic_id:
                completed_topics_per_subj.setdefault(m.subject_id, set()).add(m.topic_id)

        subject_cards = []
        for s in subjects:
            tot_topics = topics_per_subj.get(s.id, 0)
            comp_topics = len(completed_topics_per_subj.get(s.id, set()))
            pct = round((comp_topics / tot_topics) * 100, 1) if tot_topics > 0 else 0.0
            subject_cards.append(
                {
                    "subject_id": str(s.id),
                    "subject_code": s.subject_code,
                    "name_en": s.name_en,
                    "name_ta": s.name_ta,
                    "total_units": units_per_subj.get(s.id, 0),
                    "total_topics": tot_topics,
                    "published_materials": mats_per_subj.get(s.id, 0),
                    "completed_topics": comp_topics,
                    "progress_percentage": pct,
                }
            )

        mat_lookup = {str(m.id): m for m in published_mats}
        continue_learning = [
            {
                "resource_type": p.resource_type,
                "resource_id": p.resource_id,
                "title_en": mat_lookup[p.resource_id].title_en
                if p.resource_id in mat_lookup
                else "Learning Resource",
                "progress_status": p.progress_status,
                "last_accessed_at": p.last_accessed_at.isoformat(),
                "active_reading_seconds": p.active_reading_seconds,
            }
            for p in progress_rows
            if p.progress_status == "IN_PROGRESS"
        ][:6]

        quick_revision = [
            {
                "id": str(m.id),
                "title_en": m.title_en,
                "title_ta": m.title_ta,
                "content_type": m.content_type,
                "language": m.language,
            }
            for m in published_mats
            if m.content_type in ("QUICK_REVISION", "DEFINITIONS", "MATH_FORMULAS", "SHORT_NOTES")
        ][:8]

        pyq_count = int(
            (
                await self.session.execute(
                    select(func.count(PreviousYearPaper.id)).where(
                        PreviousYearPaper.publication_status == "PUBLISHED"
                    )
                )
            ).scalar_one()
        )
        flashcard_deck_count = int(
            (
                await self.session.execute(
                    select(func.count(FlashcardDeck.id)).where(
                        FlashcardDeck.publication_status == "PUBLISHED"
                    )
                )
            ).scalar_one()
        )

        return {
            "subject_cards": subject_cards,
            "continue_learning": continue_learning,
            "recently_added": [
                {
                    "id": str(m.id),
                    "title_en": m.title_en,
                    "title_ta": m.title_ta,
                    "content_type": m.content_type,
                    "difficulty_level": m.difficulty_level,
                    "language": m.language,
                }
                for m in published_mats[:8]
            ],
            "quick_revision": quick_revision,
            "saved_bookmarks_count": len(bookmarks),
            "reading_history_count": len(progress_rows),
            "published_pyq_papers_count": pyq_count,
            "published_flashcard_decks_count": flashcard_deck_count,
        }

    # --- Global Unified Learning Search (Published Only + Student Isolation) ---
    async def unified_search(
        self,
        *,
        query: str,
        student_id: uuid.UUID,
        exam_category_id: uuid.UUID | None = None,
        subject_id: uuid.UUID | None = None,
        content_type: str | None = None,
        year: int | None = None,
        language: str | None = None,
    ) -> dict:
        pat = f"%{query.strip()}%"

        mat_stmt = select(StudyMaterial).where(
            StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value,
            or_(StudyMaterial.title_en.ilike(pat), StudyMaterial.title_ta.ilike(pat)),
        )
        if subject_id:
            mat_stmt = mat_stmt.where(StudyMaterial.subject_id == subject_id)
        if content_type:
            mat_stmt = mat_stmt.where(StudyMaterial.content_type == content_type)
        if language:
            mat_stmt = mat_stmt.where(StudyMaterial.language.in_([language, "both"]))
        materials = list((await self.session.execute(mat_stmt.limit(12))).scalars().all())

        pyp_stmt = select(PreviousYearPaper).where(
            PreviousYearPaper.publication_status == "PUBLISHED",
            or_(
                PreviousYearPaper.title.ilike(pat),
                PreviousYearPaper.title_ta.ilike(pat),
                PreviousYearPaper.paper_code.ilike(pat),
            ),
        )
        if exam_category_id:
            pyp_stmt = pyp_stmt.where(PreviousYearPaper.exam_category_id == exam_category_id)
        if year:
            pyp_stmt = pyp_stmt.where(PreviousYearPaper.examination_year == year)
        papers = list((await self.session.execute(pyp_stmt.limit(12))).scalars().all())

        pq_stmt = (
            select(PreviousYearQuestion)
            .join(PreviousYearPaper, PreviousYearQuestion.previous_year_paper_id == PreviousYearPaper.id)
            .where(
                PreviousYearPaper.publication_status == "PUBLISHED",
                or_(
                    PreviousYearQuestion.question_text_en.ilike(pat),
                    PreviousYearQuestion.question_text_ta.ilike(pat),
                ),
            )
        )
        if subject_id:
            pq_stmt = pq_stmt.where(PreviousYearQuestion.subject_id == subject_id)
        questions = list((await self.session.execute(pq_stmt.limit(12))).scalars().all())

        deck_stmt = select(FlashcardDeck).where(
            FlashcardDeck.publication_status == "PUBLISHED",
            or_(FlashcardDeck.title.ilike(pat), FlashcardDeck.title_ta.ilike(pat)),
        )
        if subject_id:
            deck_stmt = deck_stmt.where(FlashcardDeck.subject_id == subject_id)
        decks = list((await self.session.execute(deck_stmt.limit(12))).scalars().all())

        kb_res = await self.rag.search(
            query=query,
            user_id=student_id,
            exam_category_id=exam_category_id,
            subject_id=subject_id,
            examination_year=year,
            language=language,
            top_k=6,
            mode="hybrid",
            allow_unpublished=False,
            generate_grounded_answer=False,
        )

        return {
            "query": query.strip(),
            "study_materials": [
                {
                    "id": str(m.id),
                    "title_en": m.title_en,
                    "title_ta": m.title_ta,
                    "content_type": m.content_type,
                    "language": m.language,
                }
                for m in materials
            ],
            "previous_year_papers": [
                {
                    "id": str(p.id),
                    "title": p.title,
                    "examination_year": p.examination_year,
                    "paper_code": p.paper_code,
                }
                for p in papers
            ],
            "previous_year_questions": [
                {
                    "id": str(q.id),
                    "paper_id": str(q.previous_year_paper_id),
                    "question_number": q.original_question_number,
                    "snippet": (q.question_text_en or q.question_text_ta or "")[:180],
                }
                for q in questions
            ],
            "flashcard_decks": [
                {"id": str(d.id), "title": d.title, "category": d.category} for d in decks
            ],
            "reference_documents": kb_res.get("results", []),
        }

    # --- Flashcards ---
    async def create_flashcard_deck(
        self,
        *,
        title: str,
        title_ta: str | None,
        category: str,
        exam_category_id: uuid.UUID | None,
        subject_id: uuid.UUID | None,
        topic_id: uuid.UUID | None,
        language: str,
        cards: list[dict],
        actor_id: uuid.UUID,
        publish_immediately: bool = False,
    ) -> FlashcardDeck:
        deck = FlashcardDeck(
            title=title.strip(),
            title_ta=title_ta.strip() if title_ta else None,
            category=category,
            exam_category_id=exam_category_id,
            subject_id=subject_id,
            topic_id=topic_id,
            language=language,
            publication_status="PUBLISHED" if publish_immediately else "DRAFT",
            verification_status="VERIFIED" if publish_immediately else "PENDING_REVIEW",
            created_by=actor_id,
        )
        self.session.add(deck)
        await self.session.flush()
        for c in cards:
            self.session.add(
                Flashcard(
                    deck_id=deck.id,
                    question_en=c["question_en"],
                    question_ta=c.get("question_ta"),
                    answer_en=c["answer_en"],
                    answer_ta=c.get("answer_ta"),
                    explanation=c.get("explanation"),
                    difficulty=c.get("difficulty", "STANDARD"),
                    source_reference=c.get("source_reference"),
                    verification_status="VERIFIED" if publish_immediately else "PENDING_REVIEW",
                )
            )
        await self.session.commit()
        return (
            await self.session.execute(
                select(FlashcardDeck)
                .options(selectinload(FlashcardDeck.cards))
                .where(FlashcardDeck.id == deck.id)
            )
        ).scalar_one()

    async def record_flashcard_review(
        self,
        *,
        student_id: uuid.UUID,
        flashcard_id: uuid.UUID,
        review_result: str,
    ) -> FlashcardReview:
        card = (
            await self.session.execute(
                select(Flashcard)
                .join(FlashcardDeck, Flashcard.deck_id == FlashcardDeck.id)
                .where(
                    Flashcard.id == flashcard_id,
                    FlashcardDeck.publication_status == "PUBLISHED",
                )
            )
        ).scalar_one_or_none()
        if card is None:
            raise NotFoundError("Published flashcard not found.")
        rev = FlashcardReview(
            student_id=student_id,
            flashcard_id=flashcard_id,
            review_result=review_result,
        )
        self.session.add(rev)
        await self.session.commit()
        await self.session.refresh(rev)
        return rev

    # --- Content Feedback ---
    async def submit_feedback(
        self,
        *,
        student_id: uuid.UUID,
        resource_type: str,
        resource_id: str,
        resource_version: int | None,
        feedback_category: str,
        description: str,
        supporting_reference: str | None,
    ) -> ContentFeedback:
        fb = ContentFeedback(
            student_id=student_id,
            resource_type=resource_type,
            resource_id=resource_id,
            resource_version=resource_version,
            feedback_category=feedback_category,
            description=description.strip(),
            supporting_reference=supporting_reference,
            resolution_status="OPEN",
            resolution_history=[],
        )
        self.session.add(fb)
        await self.session.commit()
        await self.session.refresh(fb)
        return fb

    async def resolve_feedback(
        self,
        *,
        feedback_id: uuid.UUID,
        resolution_status: str,
        resolution_notes: str,
        actor_id: uuid.UUID,
    ) -> ContentFeedback:
        fb = (
            await self.session.execute(
                select(ContentFeedback).where(ContentFeedback.id == feedback_id)
            )
        ).scalar_one_or_none()
        if fb is None:
            raise NotFoundError("Content feedback item not found.")
        now = datetime.now(timezone.utc)
        history = list(fb.resolution_history or [])
        history.append(
            {
                "from": fb.resolution_status,
                "to": resolution_status,
                "notes": resolution_notes,
                "by": str(actor_id),
                "at": now.isoformat(),
            }
        )
        fb.resolution_status = resolution_status
        fb.resolution_notes = resolution_notes
        fb.resolution_history = history
        fb.resolved_by = actor_id
        if resolution_status in ("RESOLVED", "REJECTED", "DUPLICATE"):
            fb.resolved_at = now
        await self.session.commit()
        await self.session.refresh(fb)
        return fb

    # --- Admin Content Dashboard & Syllabus Coverage Matrix ---
    async def get_admin_content_dashboard(self) -> dict:
        mats = list((await self.session.execute(select(StudyMaterial))).scalars().all())
        papers = list((await self.session.execute(select(PreviousYearPaper))).scalars().all())
        decks = list((await self.session.execute(select(FlashcardDeck))).scalars().all())
        keys = list((await self.session.execute(select(OfficialAnswerKey))).scalars().all())
        explanations = list((await self.session.execute(select(QuestionExplanation))).scalars().all())
        topics = list((await self.session.execute(select(Topic))).scalars().all())
        subjects = {
            s.id: s.name_en for s in (await self.session.execute(select(Subject))).scalars().all()
        }

        pub_mats = sum(1 for m in mats if m.publication_status == "PUBLISHED")
        draft_mats = sum(1 for m in mats if m.publication_status == "DRAFT")
        review_mats = sum(1 for m in mats if m.publication_status == "UNDER_REVIEW")
        verified_papers = sum(1 for p in papers if p.verification_status == "VERIFIED")
        final_keys = sum(1 for k in keys if k.answer_key_type in ("FINAL_OFFICIAL", "REVISED_OFFICIAL"))
        pub_explanations = sum(1 for e in explanations if e.publication_status == "PUBLISHED")
        covered_topic_ids = {m.topic_id for m in mats if m.topic_id is not None}
        subjects_with_content = {m.subject_id for m in mats if m.publication_status == "PUBLISHED"}

        total_flashcards = int((await self.session.execute(select(func.count(Flashcard.id)))).scalar_one())
        ai_gen_jobs = int((await self.session.execute(select(func.count(ContentGenerationJob.id)))).scalar_one())

        by_subj: dict[str, int] = {}
        by_lang: dict[str, int] = {}
        by_verif: dict[str, int] = {}
        for m in mats:
            sname = subjects.get(m.subject_id, "Other")
            by_subj[sname] = by_subj.get(sname, 0) + 1
            by_lang[m.language] = by_lang.get(m.language, 0) + 1
            by_verif[m.publication_status] = by_verif.get(m.publication_status, 0) + 1

        by_year: dict[str, int] = {}
        for p in papers:
            y = str(p.examination_year or "Unknown")
            by_year[y] = by_year.get(y, 0) + 1

        return {
            "kpis": {
                "total_study_materials": len(mats),
                "published_materials": pub_mats,
                "draft_materials": draft_mats,
                "pending_review_materials": review_mats,
                "total_previous_year_papers": len(papers),
                "verified_question_papers": verified_papers,
                "available_final_answer_keys": final_keys,
                "published_explanations": pub_explanations,
                "total_flashcards": total_flashcards,
                "total_flashcard_decks": len(decks),
                "subjects_with_content": len(subjects_with_content),
                "topics_without_materials": max(0, len(topics) - len(covered_topic_ids)),
                "ai_generation_jobs": ai_gen_jobs,
            },
            "charts": {
                "materials_by_subject": [{"name": k, "value": v} for k, v in by_subj.items()],
                "materials_by_language": [{"name": k, "value": v} for k, v in by_lang.items()],
                "materials_by_status": [{"name": k, "value": v} for k, v in by_verif.items()],
                "papers_by_year": [{"year": k, "count": v} for k, v in sorted(by_year.items())],
            },
        }

    async def compute_syllabus_coverage(
        self,
        *,
        exam_category_id: uuid.UUID | None = None,
        subject_id: uuid.UUID | None = None,
    ) -> list[dict]:
        """Compute topic-level coverage gaps across notes, revision, PYQs, flashcards & bilingual readiness."""
        subjects = {
            s.id: s for s in (await self.session.execute(select(Subject))).scalars().all()
        }
        units = {
            u.id: u for u in (await self.session.execute(select(Unit))).scalars().all()
        }
        topics = list((await self.session.execute(select(Topic))).scalars().all())
        mats = list((await self.session.execute(select(StudyMaterial))).scalars().all())
        pyqs = list((await self.session.execute(select(PreviousYearQuestion))).scalars().all())
        decks = list((await self.session.execute(select(FlashcardDeck))).scalars().all())

        allowed_topic_ids: set[uuid.UUID] | None = None
        if exam_category_id:
            maps = list(
                (
                    await self.session.execute(
                        select(SyllabusContentMapping).where(
                            SyllabusContentMapping.topic_id.is_not(None)
                        )
                    )
                )
                .scalars()
                .all()
            )
            allowed_topic_ids = {m.topic_id for m in maps if m.topic_id}

        rows = []
        for t in topics:
            u = units.get(t.unit_id)
            s = subjects.get(u.subject_id) if u else None
            if subject_id and (s is None or s.id != subject_id):
                continue
            if allowed_topic_ids is not None and allowed_topic_ids and t.id not in allowed_topic_ids:
                continue

            t_mats = [m for m in mats if m.topic_id == t.id]
            notes_cnt = sum(
                1 for m in t_mats if m.content_type not in ("QUICK_REVISION", "FLASHCARDS")
            )
            rev_cnt = sum(1 for m in t_mats if m.content_type == "QUICK_REVISION")
            has_ta = any(m.language in ("ta", "both") for m in t_mats)
            has_en = any(m.language in ("en", "both") for m in t_mats)
            q_cnt = sum(1 for q in pyqs if q.topic_id == t.id)
            fc_cnt = sum(1 for d in decks if d.topic_id == t.id)
            all_verified = bool(t_mats) and all(
                m.publication_status == "PUBLISHED" for m in t_mats
            )

            rows.append(
                {
                    "topic_id": str(t.id),
                    "subject_id": str(s.id) if s else None,
                    "subject_name": s.name_en if s else "Subject",
                    "unit_title": f"Unit {u.unit_number}: {u.title_en}" if u else "-",
                    "topic_title_en": t.title_en,
                    "topic_title_ta": t.title_ta,
                    "study_notes_count": notes_cnt,
                    "revision_notes_count": rev_cnt,
                    "historical_questions_count": q_cnt,
                    "flashcards_decks_count": fc_cnt,
                    "has_tamil_content": has_ta,
                    "has_english_content": has_en,
                    "verification_status": (
                        "COMPLETE_PUBLISHED"
                        if (notes_cnt > 0 and rev_cnt > 0 and has_ta and has_en and all_verified)
                        else ("PARTIAL_DRAFT" if t_mats else "MISSING_CONTENT")
                    ),
                }
            )
        return rows

    # --- Bulk AI Generation Jobs ---
    async def run_bulk_generation_job(self, *, job_id: uuid.UUID) -> ContentGenerationJob:
        job = (
            await self.session.execute(
                select(ContentGenerationJob).where(ContentGenerationJob.id == job_id)
            )
        ).scalar_one_or_none()
        if job is None:
            raise NotFoundError("Bulk generation job not found.")

        if job.cancel_requested:
            job.status = "CANCELLED"
            job.completed_at = datetime.now(timezone.utc)
            await self.session.commit()
            return job

        job.status = "RUNNING"
        await self.session.commit()

        cfg = job.generation_configuration or {}
        topic_ids = [uuid.UUID(tid) for tid in cfg.get("topic_ids", [])]
        content_type = cfg.get("content_type", "DETAILED_NOTES")
        mode = cfg.get("mode", "STANDARD")
        language = cfg.get("language", "en")
        difficulty = cfg.get("difficulty_level", "STANDARD")
        length = cfg.get("preferred_length", "MEDIUM")
        exam_cat_id = (
            uuid.UUID(cfg["exam_category_id"]) if cfg.get("exam_category_id") else None
        )

        mat_svc = StudyMaterialService(self.session)
        results_log: list[dict] = []

        for tid in topic_ids:
            await self.session.refresh(job)
            if job.cancel_requested:
                job.status = "CANCELLED"
                break

            topic = (
                await self.session.execute(select(Topic).where(Topic.id == tid))
            ).scalar_one_or_none()
            if topic is None:
                job.failed_items += 1
                continue
            unit = (
                await self.session.execute(select(Unit).where(Unit.id == topic.unit_id))
            ).scalar_one()

            # Duplicate guard for unchanged existing topic/content_type/language
            existing = (
                await self.session.execute(
                    select(StudyMaterial).where(
                        StudyMaterial.topic_id == tid,
                        StudyMaterial.content_type == content_type,
                        StudyMaterial.language == language,
                    )
                )
            ).scalar_one_or_none()
            if existing is not None:
                job.skipped_duplicates += 1
                results_log.append({"topic_id": str(tid), "status": "SKIPPED_DUPLICATE"})
                await self.session.commit()
                continue

            try:
                created_mat = await mat_svc.create_material(
                    title_en=f"{topic.title_en} ({content_type.replace('_', ' ').title()})",
                    title_ta=topic.title_ta,
                    subject_id=unit.subject_id,
                    unit_id=unit.id,
                    topic_id=topic.id,
                    subtopic_id=None,
                    content_type=content_type,
                    difficulty_level=difficulty,
                    language=language,
                    content_en=None,
                    content_ta=None,
                    structured_sections=None,
                    syllabus_version_id=None,
                    exam_paper_id=None,
                    is_downloadable=False,
                    actor_id=job.created_by or uuid.UUID(int=0),
                )
                ver = await mat_svc.generate_ai_draft(
                    material_id=created_mat.id,
                    mode=mode,
                    language=language,
                    difficulty_level=difficulty,
                    preferred_length=length,
                    exam_category_id=exam_cat_id,
                    actor_id=job.created_by or uuid.UUID(int=0),
                )
                job.completed_items += 1
                results_log.append(
                    {
                        "topic_id": str(tid),
                        "material_id": str(created_mat.id),
                        "version": ver.version_number,
                        "insufficient_sources": ver.insufficient_source_flag,
                        "status": "DRAFT_CREATED",
                    }
                )
            except Exception as exc:
                job.failed_items += 1
                results_log.append(
                    {"topic_id": str(tid), "status": "FAILED", "error": str(exc)[:200]}
                )
            await self.session.commit()

        if job.status != "CANCELLED":
            if job.failed_items > 0 and job.completed_items > 0:
                job.status = "PARTIAL"
            elif job.failed_items > 0 and job.completed_items == 0:
                job.status = "FAILED"
            else:
                job.status = "COMPLETED"
        job.results_summary = {"items": results_log}
        job.completed_at = datetime.now(timezone.utc)
        await self.session.commit()
        await self.session.refresh(job)
        return job

