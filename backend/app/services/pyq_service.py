"""Service layer for Previous Year Question Papers, Extraction, Official Answer Keys, Explanations & Trends."""

from datetime import date, datetime, timezone
import hashlib
import re
import uuid

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.audit_log import AuditLog
from app.models.knowledge import DocumentPage, DocumentVersion, SourceDocument
from app.models.pyq import (
    AnswerKeyType,
    OfficialAnswerKey,
    OfficialAnswerKeyItem,
    PreviousYearPaper,
    PreviousYearQuestion,
    PreviousYearQuestionOption,
    QuestionExplanation,
    QuestionExplanationSource,
)
from app.models.syllabus import Subject, Topic
from app.services.ai_service import AIService
from app.services.ingestion_pipeline_service import IngestionPipelineService
from app.services.rag_retrieval_service import RAGRetrievalService
from app.services.source_discovery_service import SourceDiscoveryService


class ExtractedOptionOutput(BaseModel):
    label: str
    text_en: str | None = None
    text_ta: str | None = None


class ExtractedQuestionOutput(BaseModel):
    question_number: int
    question_type: str = "MCQ"
    question_text_en: str | None = None
    question_text_ta: str | None = None
    original_language: str = "en"
    options: list[ExtractedOptionOutput] = Field(default_factory=list)
    page_number: int | None = None
    incomplete: bool = False


class ExtractedPaperQuestionsOutput(BaseModel):
    questions: list[ExtractedQuestionOutput] = Field(default_factory=list)


class GeneratedExplanationOutput(BaseModel):
    explanation_en: str
    explanation_ta: str | None = None
    correct_option_cited: str | None = None
    key_concept: str | None = None
    exam_facts: list[str] = Field(default_factory=list)
    math_steps: list[str] = Field(default_factory=list)
    descriptive_outline: list[str] = Field(default_factory=list)
    quick_revision_point: str | None = None
    contradicts_provided_key: bool = False


_Q_HEADER_RE = re.compile(
    r"(?:^|\n)\s*(?:Q\.?\s*|Question\s+)?(\d{1,3})\s*[\.\)]\s+(.+?)(?=(?:\n\s*(?:Q\.?\s*|Question\s+)?\d{1,3}\s*[\.\)]\s+)|\Z)",
    re.DOTALL,
)
_OPT_RE = re.compile(
    r"(?:^|\n|\s+)\(([A-Ea-e])\)\s*([^\n(]+)|(?:^|\n)\s*([A-Ea-e])[\.\)]\s+([^\n]+)"
)


def deterministic_parse_questions_from_pages(
    pages: list[DocumentPage],
) -> tuple[list[ExtractedQuestionOutput], dict]:
    """Deterministically parse numbered MCQ blocks while preserving exact original wording & order."""
    extracted: list[ExtractedQuestionOutput] = []
    seen_numbers: set[int] = set()
    duplicate_numbers: list[int] = []
    low_conf_pages: list[int] = []
    missing_options: list[int] = []

    for page in sorted(pages, key=lambda p: p.page_number):
        if page.low_confidence_flag:
            low_conf_pages.append(page.page_number)
        text = page.extracted_text or ""
        for match in _Q_HEADER_RE.finditer(text):
            q_num = int(match.group(1))
            if q_num < 1 or q_num > 300:
                continue
            if q_num in seen_numbers:
                duplicate_numbers.append(q_num)
                continue
            seen_numbers.add(q_num)

            block = match.group(2).strip()
            opts: list[ExtractedOptionOutput] = []
            first_opt_pos = len(block)
            for om in _OPT_RE.finditer(block):
                if om.start() < first_opt_pos:
                    first_opt_pos = om.start()
                lbl = (om.group(1) or om.group(3) or "").upper()
                val = (om.group(2) or om.group(4) or "").strip()
                if lbl and val:
                    opts.append(ExtractedOptionOutput(label=lbl, text_en=val))

            stem = block[:first_opt_pos].strip()
            incomplete = len(stem) < 5
            if not opts:
                missing_options.append(q_num)

            has_tamil = any("\u0b80" <= ch <= "\u0bff" for ch in stem)
            extracted.append(
                ExtractedQuestionOutput(
                    question_number=q_num,
                    question_type="MCQ" if opts else "DESCRIPTIVE",
                    question_text_ta=stem if has_tamil else None,
                    question_text_en=stem if not has_tamil else None,
                    original_language="ta" if has_tamil else "en",
                    options=opts,
                    page_number=page.page_number,
                    incomplete=incomplete,
                )
            )

    missing_numbers: list[int] = []
    if seen_numbers:
        max_q = max(seen_numbers)
        missing_numbers = [n for n in range(1, max_q + 1) if n not in seen_numbers]

    report = {
        "extracted_count": len(extracted),
        "missing_question_numbers": missing_numbers[:100],
        "duplicate_question_numbers": duplicate_numbers,
        "questions_without_options": missing_options,
        "low_confidence_ocr_pages": low_conf_pages,
    }
    return extracted, report


class PYQService:
    """Manages Previous Year Question Papers, Official Answer Keys, Explanations, and Historical Trends."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.ai = AIService(session)
        self.rag = RAGRetrievalService(session)

    async def get_hydrated_paper(self, paper_id: uuid.UUID) -> PreviousYearPaper:
        stmt = (
            select(PreviousYearPaper)
            .options(
                selectinload(PreviousYearPaper.questions).selectinload(
                    PreviousYearQuestion.options
                ),
                selectinload(PreviousYearPaper.questions).selectinload(
                    PreviousYearQuestion.explanations
                ).selectinload(QuestionExplanation.sources),
                selectinload(PreviousYearPaper.answer_keys).selectinload(
                    OfficialAnswerKey.items
                ),
            )
            .where(PreviousYearPaper.id == paper_id)
        )
        paper = (await self.session.execute(stmt)).scalar_one_or_none()
        if paper is None:
            raise NotFoundError("Previous year question paper not found.")
        return paper

    async def create_or_import_paper(
        self,
        *,
        exam_category_id: uuid.UUID,
        exam_stage_id: uuid.UUID | None,
        exam_paper_id: uuid.UUID | None,
        syllabus_version_id: uuid.UUID | None,
        title: str,
        title_ta: str | None,
        examination_year: int | None,
        examination_date: date | None,
        notification_number: str | None,
        paper_code: str | None,
        paper_type: str,
        language: str,
        question_count: int | None,
        total_marks: int | None,
        duration_minutes: int | None,
        source_url: str | None,
        source_document_id: uuid.UUID | None,
        actor_id: uuid.UUID,
    ) -> PreviousYearPaper:
        if source_url and source_document_id is None:
            doc, job_id = await SourceDiscoveryService(self.session).import_from_approved_url(
                url=source_url,
                title=title,
                document_type="PREVIOUS_YEAR_QUESTION_PAPER",
                exam_category_id=exam_category_id,
                examination_year=examination_year,
                notification_number=notification_number,
                actor_id=actor_id,
            )
            await IngestionPipelineService(self.session).process_document_version(
                job_id=job_id, run_ai_enrichment=False
            )
            source_document_id = doc.id

        if source_document_id is not None:
            existing = (
                await self.session.execute(
                    select(PreviousYearPaper).where(
                        PreviousYearPaper.source_document_id == source_document_id
                    )
                )
            ).scalar_one_or_none()
            if existing is not None:
                raise ConflictError("A previous year paper is already registered for this source document.")

        paper = PreviousYearPaper(
            exam_category_id=exam_category_id,
            exam_stage_id=exam_stage_id,
            exam_paper_id=exam_paper_id,
            syllabus_version_id=syllabus_version_id,
            title=title.strip(),
            title_ta=title_ta.strip() if title_ta else None,
            examination_year=examination_year,
            examination_date=examination_date,
            notification_number=notification_number,
            paper_code=paper_code,
            paper_type=paper_type,
            language=language,
            question_count=question_count,
            total_marks=total_marks,
            duration_minutes=duration_minutes,
            source_document_id=source_document_id,
            source_url=source_url,
            verification_status="PENDING_REVIEW",
            publication_status="DRAFT",
            created_by=actor_id,
        )
        self.session.add(paper)
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="PYQ_PAPER_CREATED",
                resource_type="previous_year_paper",
                resource_id=str(paper.id),
                sanitized_metadata={"year": examination_year, "paper_code": paper_code},
            )
        )
        await self.session.commit()
        return await self.get_hydrated_paper(paper.id)

    async def upload_paper_document(
        self,
        *,
        filename: str,
        content: bytes,
        exam_category_id: uuid.UUID,
        title: str,
        examination_year: int | None,
        paper_code: str | None,
        paper_type: str,
        language: str,
        question_count: int | None,
        actor_id: uuid.UUID,
    ) -> PreviousYearPaper:
        pipeline = IngestionPipelineService(self.session)
        doc, _ver, job = await pipeline.register_uploaded_document(
            filename=filename,
            content=content,
            title=title,
            document_type="PREVIOUS_YEAR_QUESTION_PAPER",
            source_authority="OFFICIAL_TNPSC",
            exam_category_id=exam_category_id,
            original_language=language,
            examination_year=examination_year,
            uploaded_by=actor_id,
        )
        await pipeline.process_document_version(job_id=job.id, run_ai_enrichment=False)
        return await self.create_or_import_paper(
            exam_category_id=exam_category_id,
            exam_stage_id=None,
            exam_paper_id=None,
            syllabus_version_id=None,
            title=title,
            title_ta=None,
            examination_year=examination_year,
            examination_date=None,
            notification_number=None,
            paper_code=paper_code,
            paper_type=paper_type,
            language=language,
            question_count=question_count,
            total_marks=None,
            duration_minutes=None,
            source_url=None,
            source_document_id=doc.id,
            actor_id=actor_id,
        )

    async def extract_questions(
        self,
        *,
        paper_id: uuid.UUID,
        use_gemini_fallback: bool = True,
        actor_id: uuid.UUID,
    ) -> dict:
        """Extract structured numbered questions & generate validation report."""
        paper = await self.get_hydrated_paper(paper_id)
        if paper.source_document_id is None:
            raise ValidationError("Paper has no linked source PDF/document to extract from.")

        doc_ver = (
            await self.session.execute(
                select(DocumentVersion)
                .where(DocumentVersion.document_id == paper.source_document_id)
                .order_by(DocumentVersion.version_number.desc())
            )
        ).scalars().first()
        if doc_ver is None:
            raise ValidationError("Source document has no processed version yet.")

        pages = list(
            (
                await self.session.execute(
                    select(DocumentPage)
                    .where(DocumentPage.document_version_id == doc_ver.id)
                    .order_by(DocumentPage.page_number.asc())
                )
            )
            .scalars()
            .all()
        )
        extracted, report = deterministic_parse_questions_from_pages(pages)

        if not extracted and use_gemini_fallback and self.settings.is_gemini_configured and pages:
            combined = "\n\n".join(
                f"[Page {p.page_number}]\n{p.extracted_text}" for p in pages[:12]
            )
            ai_parsed = await self.ai.generate_structured(
                untrusted_document_text=combined,
                task_instruction=(
                    "Extract numbered TNPSC examination questions and exact option labels (A, B, C, D) "
                    "without altering original wording or fabricating missing options."
                ),
                response_schema=ExtractedPaperQuestionsOutput,
                operation_type="PYQ_QUESTION_EXTRACTION",
            )
            extracted = ai_parsed.questions
            report["extracted_count"] = len(extracted)
            report["extraction_method"] = "GEMINI_ASSISTED"
        else:
            report["extraction_method"] = "DETERMINISTIC"

        if paper.question_count is not None and paper.question_count != len(extracted):
            report["question_count_mismatch"] = {
                "expected": paper.question_count,
                "extracted": len(extracted),
            }

        existing_by_num = {q.original_question_number: q for q in paper.questions}
        inserted = 0
        for item in extracted:
            if item.question_number in existing_by_num:
                continue
            stem_for_sim = (item.question_text_en or item.question_text_ta or "").strip().lower()
            sim_key = hashlib.sha256(
                re.sub(r"\s+", " ", stem_for_sim).encode("utf-8")
            ).hexdigest()[:16]
            q_row = PreviousYearQuestion(
                previous_year_paper_id=paper.id,
                original_question_number=item.question_number,
                question_type=item.question_type,
                question_text_en=item.question_text_en,
                question_text_ta=item.question_text_ta,
                original_language=item.original_language,
                source_page_number=item.page_number,
                similarity_group_key=sim_key,
                needs_review_flag=item.incomplete or not item.options,
                verification_status="PENDING_REVIEW",
            )
            self.session.add(q_row)
            await self.session.flush()
            for idx, opt in enumerate(item.options, start=1):
                self.session.add(
                    PreviousYearQuestionOption(
                        question_id=q_row.id,
                        option_label=opt.label.upper(),
                        option_text_en=opt.text_en,
                        option_text_ta=opt.text_ta,
                        option_order=idx,
                    )
                )
            inserted += 1

        paper.validation_report = report
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="PYQ_QUESTIONS_EXTRACTED",
                resource_type="previous_year_paper",
                resource_id=str(paper.id),
                sanitized_metadata={"inserted": inserted, **report},
            )
        )
        await self.session.commit()
        return {"inserted": inserted, "validation_report": report}

    async def add_manual_question(
        self,
        *,
        paper_id: uuid.UUID,
        original_question_number: int,
        question_type: str,
        question_text_en: str | None,
        question_text_ta: str | None,
        subject_id: uuid.UUID | None,
        unit_id: uuid.UUID | None,
        topic_id: uuid.UUID | None,
        options: list[dict],
        marks: float | None,
        actor_id: uuid.UUID,
    ) -> PreviousYearQuestion:
        paper = await self.get_hydrated_paper(paper_id)
        if any(q.original_question_number == original_question_number for q in paper.questions):
            raise ConflictError(
                f"Question #{original_question_number} already exists on this question paper."
            )

        stem = (question_text_en or question_text_ta or "").strip().lower()
        sim_key = hashlib.sha256(re.sub(r"\s+", " ", stem).encode("utf-8")).hexdigest()[:16]
        q_row = PreviousYearQuestion(
            previous_year_paper_id=paper.id,
            original_question_number=original_question_number,
            question_type=question_type,
            question_text_en=question_text_en,
            question_text_ta=question_text_ta,
            original_language="both" if (question_text_en and question_text_ta) else ("ta" if question_text_ta else "en"),
            subject_id=subject_id,
            unit_id=unit_id,
            topic_id=topic_id,
            marks=marks,
            similarity_group_key=sim_key,
            needs_review_flag=False,
            verification_status="PENDING_REVIEW",
        )
        self.session.add(q_row)
        await self.session.flush()
        for idx, opt in enumerate(options, start=1):
            self.session.add(
                PreviousYearQuestionOption(
                    question_id=q_row.id,
                    option_label=str(opt["label"]).upper(),
                    option_text_en=opt.get("text_en"),
                    option_text_ta=opt.get("text_ta"),
                    option_order=idx,
                )
            )
        await self.session.commit()
        q_hydrated = (
            await self.session.execute(
                select(PreviousYearQuestion)
                .options(selectinload(PreviousYearQuestion.options))
                .where(PreviousYearQuestion.id == q_row.id)
            )
        ).scalar_one()
        return q_hydrated

    async def upsert_answer_key(
        self,
        *,
        paper_id: uuid.UUID,
        answer_key_type: str,
        paper_code_reference: str | None,
        source_url: str | None,
        publication_date: date | None,
        scoring_instructions: str | None,
        items: list[dict],
        actor_id: uuid.UUID,
    ) -> OfficialAnswerKey:
        """Create versioned tentative/final/revised answer key with paper-code validation."""
        paper = await self.get_hydrated_paper(paper_id)
        if (
            paper.paper_code
            and paper_code_reference
            and paper.paper_code.strip().upper() != paper_code_reference.strip().upper()
        ):
            raise ValidationError(
                f"Answer key paper code '{paper_code_reference}' does not match paper code '{paper.paper_code}'."
            )

        existing_of_type = [ak for ak in paper.answer_keys if ak.answer_key_type == answer_key_type]
        next_ver = (max(ak.version_number for ak in existing_of_type) + 1) if existing_of_type else 1

        q_by_num = {q.original_question_number: q for q in paper.questions}
        ak = OfficialAnswerKey(
            previous_year_paper_id=paper.id,
            answer_key_type=answer_key_type,
            version_number=next_ver,
            paper_code_reference=paper_code_reference or paper.paper_code,
            examination_date=paper.examination_date,
            source_url=source_url,
            publication_date=publication_date,
            scoring_instructions=scoring_instructions,
            verification_status=(
                "VERIFIED"
                if answer_key_type
                in (
                    AnswerKeyType.FINAL_OFFICIAL.value,
                    AnswerKeyType.REVISED_OFFICIAL.value,
                    AnswerKeyType.EXPERT_VERIFIED.value,
                )
                else "PENDING_REVIEW"
            ),
        )
        self.session.add(ak)
        await self.session.flush()

        for entry in items:
            q_num = int(entry["question_number"])
            q_row = q_by_num.get(q_num)
            if q_row is None:
                raise ValidationError(
                    f"Question number {q_num} does not exist on paper '{paper.title}'."
                )
            accepted = [str(o).strip().upper() for o in (entry.get("accepted_options") or [])]
            self.session.add(
                OfficialAnswerKeyItem(
                    answer_key_id=ak.id,
                    question_id=q_row.id,
                    accepted_options=accepted,
                    is_cancelled=bool(entry.get("is_cancelled", False)),
                    scoring_instructions=entry.get("scoring_instructions"),
                )
            )

        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="PYQ_ANSWER_KEY_UPSERTED",
                resource_type="previous_year_paper",
                resource_id=str(paper.id),
                sanitized_metadata={"type": answer_key_type, "version": next_ver},
            )
        )
        await self.session.commit()
        return (
            await self.session.execute(
                select(OfficialAnswerKey)
                .options(selectinload(OfficialAnswerKey.items))
                .where(OfficialAnswerKey.id == ak.id)
            )
        ).scalar_one()

    async def generate_explanations(
        self,
        *,
        paper_id: uuid.UUID,
        question_ids: list[uuid.UUID] | None = None,
        actor_id: uuid.UUID,
    ) -> dict:
        """Generate grounded DRAFT explanations respecting verified official answer keys."""
        paper = await self.get_hydrated_paper(paper_id)
        # Prefer FINAL_OFFICIAL -> REVISED_OFFICIAL -> TENTATIVE_OFFICIAL -> EXPERT_VERIFIED
        priority_order = {
            AnswerKeyType.FINAL_OFFICIAL.value: 1,
            AnswerKeyType.REVISED_OFFICIAL.value: 2,
            AnswerKeyType.EXPERT_VERIFIED.value: 3,
            AnswerKeyType.TENTATIVE_OFFICIAL.value: 4,
        }
        sorted_keys = sorted(
            paper.answer_keys, key=lambda k: (priority_order.get(k.answer_key_type, 99), -k.version_number)
        )
        active_key = sorted_keys[0] if sorted_keys else None
        key_items = {it.question_id: it for it in active_key.items} if active_key else {}

        targets = [
            q for q in paper.questions if not question_ids or q.id in set(question_ids)
        ]
        created_count = 0
        flagged_contradictions = 0

        for q in targets:
            q_text = q.question_text_en or q.question_text_ta or ""
            opts_text = "\n".join(
                f"({o.option_label}) {o.option_text_en or o.option_text_ta or ''}"
                for o in q.options
            )
            ak_item = key_items.get(q.id)
            official_ans_str = (
                "CANCELLED BY OFFICIAL KEY"
                if (ak_item and ak_item.is_cancelled)
                else (", ".join(ak_item.accepted_options) if ak_item else "UNAVAILABLE")
            )

            rag_res = await self.rag.search(
                query=q_text[:300],
                user_id=actor_id,
                exam_category_id=paper.exam_category_id,
                subject_id=q.subject_id,
                top_k=4,
                mode="hybrid",
                allow_unpublished=False,
                generate_grounded_answer=False,
            )
            chunks = rag_res.get("results", [])
            context_str = (
                "\n\n".join(
                    f"[Page {c.get('page_number') or '-'} | {c.get('document_title')}]\n{c.get('relevant_text')}"
                    for c in chunks
                )
                or "No published reference excerpts matched directly."
            )

            next_ver = (max((e.version_number for e in q.explanations), default=0)) + 1

            prompt = (
                f"Question #{q.original_question_number} ({q.question_type}):\n{q_text}\n"
                f"Options:\n{opts_text}\n"
                f"Verified Official Answer Key ({active_key.answer_key_type if active_key else 'NONE'}): {official_ans_str}\n"
                "Provide a factual TNPSC educational explanation in English and Tamil summary using ONLY verified excerpts. "
                "Do NOT override the official answer key; if evidence conflicts, set contradicts_provided_key=true."
            )

            gen = await self.ai.generate_structured(
                untrusted_document_text=context_str,
                task_instruction=prompt,
                response_schema=GeneratedExplanationOutput,
                operation_type="PYQ_EXPLANATION_GENERATION",
            )

            contradicts = bool(gen.contradicts_provided_key)
            if (
                ak_item
                and not ak_item.is_cancelled
                and ak_item.accepted_options
                and gen.correct_option_cited
                and gen.correct_option_cited.strip().upper() not in ak_item.accepted_options
            ):
                contradicts = True
            if contradicts:
                flagged_contradictions += 1

            exp = QuestionExplanation(
                question_id=q.id,
                answer_key_id=active_key.id if active_key else None,
                version_number=next_ver,
                explanation_en=gen.explanation_en,
                explanation_ta=gen.explanation_ta,
                structured_explanation=gen.model_dump(),
                is_official_model_answer=False,
                contradicts_official_key=contradicts,
                generation_method="GEMINI_GROUNDED",
                ai_model=self.settings.GEMINI_MODEL,
                verification_status="PENDING_REVIEW",
                publication_status="DRAFT",
            )
            self.session.add(exp)
            await self.session.flush()

            for c in chunks:
                try:
                    d_uuid = uuid.UUID(str(c["document_id"]))
                    c_uuid = uuid.UUID(str(c["chunk_id"]))
                except ValueError:
                    d_uuid = None
                    c_uuid = None
                self.session.add(
                    QuestionExplanationSource(
                        explanation_id=exp.id,
                        document_chunk_id=c_uuid,
                        source_document_id=d_uuid,
                        source_page_number=c.get("page_number"),
                    )
                )
            created_count += 1

        await self.session.commit()
        return {
            "generated_explanations": created_count,
            "flagged_contradictions": flagged_contradictions,
        }

    async def publish_paper(self, *, paper_id: uuid.UUID, actor_id: uuid.UUID) -> PreviousYearPaper:
        paper = await self.get_hydrated_paper(paper_id)
        paper.verification_status = "VERIFIED"
        paper.publication_status = "PUBLISHED"
        paper.published_by = actor_id
        paper.published_at = datetime.now(timezone.utc)
        for q in paper.questions:
            q.verification_status = "VERIFIED"
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="PYQ_PAPER_PUBLISHED",
                resource_type="previous_year_paper",
                resource_id=str(paper.id),
            )
        )
        await self.session.commit()
        return await self.get_hydrated_paper(paper.id)

    async def compute_trends(self, *, exam_category_id: uuid.UUID | None = None) -> dict:
        """Compute deterministic historical PYQ distributions (never future predictions)."""
        stmt = select(PreviousYearPaper).options(selectinload(PreviousYearPaper.questions)).where(
            PreviousYearPaper.publication_status == "PUBLISHED"
        )
        if exam_category_id:
            stmt = stmt.where(PreviousYearPaper.exam_category_id == exam_category_id)
        papers = list((await self.session.execute(stmt)).scalars().all())

        subjects = {
            s.id: s.name_en for s in (await self.session.execute(select(Subject))).scalars().all()
        }
        topics = {
            t.id: t.title_en for t in (await self.session.execute(select(Topic))).scalars().all()
        }

        by_year: dict[str, int] = {}
        by_subject: dict[str, int] = {}
        topic_papers: dict[uuid.UUID, set[uuid.UUID]] = {}
        topic_counts: dict[uuid.UUID, int] = {}
        sim_groups: dict[str, list[dict]] = {}

        total_questions = 0
        years: list[int] = []
        for p in papers:
            if p.examination_year:
                years.append(p.examination_year)
                y_key = str(p.examination_year)
                by_year[y_key] = by_year.get(y_key, 0) + len(p.questions)
            for q in p.questions:
                total_questions += 1
                sname = subjects.get(q.subject_id, "Unmapped") if q.subject_id else "Unmapped"
                by_subject[sname] = by_subject.get(sname, 0) + 1
                if q.topic_id:
                    topic_counts[q.topic_id] = topic_counts.get(q.topic_id, 0) + 1
                    topic_papers.setdefault(q.topic_id, set()).add(p.id)
                if q.similarity_group_key:
                    sim_groups.setdefault(q.similarity_group_key, []).append(
                        {
                            "question_id": str(q.id),
                            "paper_title": p.title,
                            "year": p.examination_year,
                            "question_number": q.original_question_number,
                            "preview": (q.question_text_en or q.question_text_ta or "")[:120],
                        }
                    )

        topic_frequency = [
            {
                "topic_id": str(tid),
                "topic_title": topics.get(tid, "Topic"),
                "question_count": cnt,
                "paper_appearances": len(topic_papers.get(tid, set())),
                "total_indexed_papers": len(papers),
                "insight": (
                    f"{topics.get(tid, 'This topic')} appeared in "
                    f"{len(topic_papers.get(tid, set()))} of {len(papers)} indexed papers "
                    f"({cnt} verified questions)."
                ),
            }
            for tid, cnt in sorted(topic_counts.items(), key=lambda kv: kv[1], reverse=True)
        ]

        repeated_concepts = [
            {"similarity_key": k, "occurrences": items}
            for k, items in sim_groups.items()
            if len(items) > 1
        ]

        return {
            "total_indexed_papers": len(papers),
            "total_verified_questions": total_questions,
            "year_range": {"min": min(years), "max": max(years)} if years else None,
            "by_year": [{"year": k, "count": v} for k, v in sorted(by_year.items())],
            "by_subject": [{"subject": k, "count": v} for k, v in sorted(by_subject.items(), key=lambda kv: kv[1], reverse=True)],
            "topic_frequency": topic_frequency[:20],
            "repeated_questions": repeated_concepts[:20],
            "methodology_note": "Historical frequencies summarize indexed official TNPSC papers only and are not future exam predictions.",
        }

