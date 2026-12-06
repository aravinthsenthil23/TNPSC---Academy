"""Service layer for Centralized Question Bank, CSV/XLSX Bulk Import, Duplicate Detection & AI Generation."""

import csv
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import io
import re
import uuid

from openpyxl import Workbook, load_workbook
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.audit_log import AuditLog
from app.models.pyq import OfficialAnswerKey, PreviousYearQuestion
from app.models.question_bank import (
    QuestionAnswerKey,
    QuestionBank,
    QuestionGenerationJob,
    QuestionImportJob,
    QuestionOption,
    QuestionReviewHistory,
    QuestionSourceType,
    QuestionStatistic,
    QuestionVersion,
)
from app.models.syllabus import ExamCategory, Subject, Topic, Unit
from app.services.ai_service import AIService
from app.services.html_sanitizer import sanitize_rich_html
from app.services.rag_retrieval_service import RAGRetrievalService


def _normalize_text_for_hash(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip().lower()


def compute_question_checksum(
    question_text_en: str | None,
    question_text_ta: str | None,
    options: list[dict],
) -> str:
    opt_str = "|".join(
        f"{o.get('option_label', '').upper()}:{_normalize_text_for_hash(o.get('option_text_en'))}:{_normalize_text_for_hash(o.get('option_text_ta'))}"
        for o in sorted(options, key=lambda x: str(x.get("option_label", "")))
    )
    payload = f"{_normalize_text_for_hash(question_text_en)}||{_normalize_text_for_hash(question_text_ta)}||{opt_str}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def sanitize_csv_cell(value: object) -> str:
    """Prevent spreadsheet formula injection in exported CSV/Excel cells."""
    s = "" if value is None else str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{s}"
    return s


class GeneratedQuestionOptionSchema(BaseModel):
    option_label: str
    option_text_en: str
    option_text_ta: str | None = None


class GeneratedQuestionItemSchema(BaseModel):
    question_type: str = "SINGLE_MCQ"
    question_text_en: str
    question_text_ta: str | None = None
    options: list[GeneratedQuestionOptionSchema] = Field(default_factory=list)
    correct_answers: list[str] = Field(default_factory=list)
    explanation_en: str
    explanation_ta: str | None = None
    difficulty_level: str = "MEDIUM"
    source_citation: str | None = None


class GeneratedQuestionBatchSchema(BaseModel):
    questions: list[GeneratedQuestionItemSchema] = Field(default_factory=list)
    insufficient_source_information: bool = False
    insufficiency_note: str | None = None


class QuestionBankService:
    """Manages question authoring, immutable versioning, review/publish, imports, and AI drafts."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.ai = AIService(session)
        self.rag = RAGRetrievalService(session)

    async def get_hydrated(self, question_id: uuid.UUID) -> QuestionBank:
        stmt = (
            select(QuestionBank)
            .execution_options(populate_existing=True)
            .options(
                selectinload(QuestionBank.versions).selectinload(QuestionVersion.options),
                selectinload(QuestionBank.versions).selectinload(QuestionVersion.answer_keys),
                selectinload(QuestionBank.reviews),
            )
            .where(QuestionBank.id == question_id)
        )
        q = (await self.session.execute(stmt)).scalar_one_or_none()
        if q is None:
            raise NotFoundError("Question not found.")
        return q

    async def detect_duplicates(
        self,
        *,
        question_text_en: str | None,
        question_text_ta: str | None,
        options: list[dict],
        exclude_question_id: uuid.UUID | None = None,
    ) -> list[dict]:
        checksum = compute_question_checksum(question_text_en, question_text_ta, options)
        matches: list[dict] = []

        exact_stmt = (
            select(QuestionVersion, QuestionBank)
            .join(QuestionBank, QuestionVersion.question_id == QuestionBank.id)
            .where(QuestionVersion.content_checksum == checksum)
        )
        if exclude_question_id is not None:
            exact_stmt = exact_stmt.where(QuestionBank.id != exclude_question_id)

        for ver, qb in (await self.session.execute(exact_stmt.limit(10))).all():
            matches.append(
                {
                    "question_id": str(qb.id),
                    "question_code": qb.question_code,
                    "match_type": "EXACT_DUPLICATE",
                    "preview": (ver.question_text_en or ver.question_text_ta or "")[:140],
                }
            )

        # Normalized prefix similarity check for near-duplicates / translations
        norm_en = _normalize_text_for_hash(question_text_en)
        if len(norm_en) >= 24 and len(matches) < 5:
            snippet = norm_en[:40]
            sim_stmt = (
                select(QuestionVersion, QuestionBank)
                .join(QuestionBank, QuestionVersion.question_id == QuestionBank.id)
                .where(func.lower(QuestionVersion.question_text_en).contains(snippet))
            )
            if exclude_question_id is not None:
                sim_stmt = sim_stmt.where(QuestionBank.id != exclude_question_id)
            seen_ids = {m["question_id"] for m in matches}
            for ver, qb in (await self.session.execute(sim_stmt.limit(5))).all():
                if str(qb.id) not in seen_ids:
                    matches.append(
                        {
                            "question_id": str(qb.id),
                            "question_code": qb.question_code,
                            "match_type": "SIMILAR_CONCEPT",
                            "preview": (ver.question_text_en or "")[:140],
                        }
                    )
        return matches

    async def create_question(
        self,
        *,
        question_code: str | None,
        source_type: str,
        exam_category_id: uuid.UUID | None,
        syllabus_version_id: uuid.UUID | None,
        exam_stage_id: uuid.UUID | None,
        subject_id: uuid.UUID | None,
        unit_id: uuid.UUID | None,
        topic_id: uuid.UUID | None,
        subtopic_id: uuid.UUID | None,
        difficulty_level: str,
        question_type: str,
        original_language: str,
        question_text_en: str | None,
        question_text_ta: str | None,
        explanation_en: str | None,
        explanation_ta: str | None,
        default_marks: Decimal,
        negative_marks: Decimal,
        options: list[dict],
        accepted_answers: list[str],
        answer_key_type: str = "EXPERT_VERIFIED",
        scoring_rule: dict | None = None,
        media_urls: list[str] | None = None,
        table_data: dict | None = None,
        source_document_id: uuid.UUID | None = None,
        source_url: str | None = None,
        source_page_number: int | None = None,
        source_reference: str | None = None,
        previous_exam_year: int | None = None,
        original_question_number: int | None = None,
        source_question_id: uuid.UUID | None = None,
        ai_generated_metadata: dict | None = None,
        actor_id: uuid.UUID | None,
    ) -> QuestionBank:
        if not (question_text_en and question_text_en.strip()) and not (
            question_text_ta and question_text_ta.strip()
        ):
            raise ValidationError("Question text in English or Tamil is required.")

        if question_type != "DESCRIPTIVE" and not accepted_answers:
            raise ValidationError("Objective/numerical questions require at least one accepted answer.")

        code = (question_code or f"QB-{uuid.uuid4().hex[:8].upper()}").strip()
        existing_code = (
            await self.session.execute(select(QuestionBank).where(QuestionBank.question_code == code))
        ).scalar_one_or_none()
        if existing_code is not None:
            raise ConflictError(f"Question code '{code}' already exists.")

        qb = QuestionBank(
            question_code=code,
            source_type=source_type,
            source_question_id=source_question_id,
            exam_category_id=exam_category_id,
            syllabus_version_id=syllabus_version_id,
            exam_stage_id=exam_stage_id,
            subject_id=subject_id,
            unit_id=unit_id,
            topic_id=topic_id,
            subtopic_id=subtopic_id,
            difficulty_level=difficulty_level,
            question_type=question_type,
            original_language=original_language,
            publication_status="DRAFT",
            previous_exam_year=previous_exam_year,
            original_question_number=original_question_number,
            created_by=actor_id,
        )
        self.session.add(qb)
        await self.session.flush()

        checksum = compute_question_checksum(question_text_en, question_text_ta, options)
        qv = QuestionVersion(
            question_id=qb.id,
            version_number=1,
            question_text_en=sanitize_rich_html(question_text_en),
            question_text_ta=sanitize_rich_html(question_text_ta),
            explanation_en=sanitize_rich_html(explanation_en),
            explanation_ta=sanitize_rich_html(explanation_ta),
            default_marks=default_marks,
            negative_marks=negative_marks,
            scoring_configuration=scoring_rule,
            media_urls=media_urls,
            table_data=table_data,
            source_document_id=source_document_id,
            source_url=source_url,
            source_page_number=source_page_number,
            source_reference=source_reference,
            content_checksum=checksum,
            ai_generated_metadata=ai_generated_metadata,
            verification_status="PENDING_REVIEW",
        )
        self.session.add(qv)
        await self.session.flush()

        for idx, opt in enumerate(options, start=1):
            self.session.add(
                QuestionOption(
                    question_version_id=qv.id,
                    option_label=str(opt["option_label"]).strip().upper(),
                    option_text_en=sanitize_rich_html(opt.get("option_text_en")),
                    option_text_ta=sanitize_rich_html(opt.get("option_text_ta")),
                    display_order=int(opt.get("display_order") or idx),
                    is_order_sensitive=bool(opt.get("is_order_sensitive", False)),
                )
            )

        self.session.add(
            QuestionAnswerKey(
                question_version_id=qv.id,
                answer_key_type=answer_key_type,
                accepted_answers=[str(a).strip() for a in accepted_answers],
                is_cancelled=False,
                scoring_rule=scoring_rule,
                source_document_id=source_document_id,
                verification_status="PENDING_REVIEW",
            )
        )
        self.session.add(QuestionStatistic(question_id=qb.id))
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="QUESTION_CREATED",
                resource_type="question_bank",
                resource_id=str(qb.id),
                sanitized_metadata={"code": code, "source_type": source_type},
            )
        )
        await self.session.commit()
        return await self.get_hydrated(qb.id)

    async def update_question(
        self,
        *,
        question_id: uuid.UUID,
        difficulty_level: str | None = None,
        subject_id: uuid.UUID | None = None,
        unit_id: uuid.UUID | None = None,
        topic_id: uuid.UUID | None = None,
        question_text_en: str | None = None,
        question_text_ta: str | None = None,
        explanation_en: str | None = None,
        explanation_ta: str | None = None,
        default_marks: Decimal | None = None,
        negative_marks: Decimal | None = None,
        options: list[dict] | None = None,
        accepted_answers: list[str] | None = None,
        source_reference: str | None = None,
        actor_id: uuid.UUID,
    ) -> QuestionBank:
        qb = await self.get_hydrated(question_id)
        if difficulty_level is not None:
            qb.difficulty_level = difficulty_level
        if subject_id is not None:
            qb.subject_id = subject_id
        if unit_id is not None:
            qb.unit_id = unit_id
        if topic_id is not None:
            qb.topic_id = topic_id

        latest = qb.versions[0] if qb.versions else None
        create_new_version = (
            latest is None
            or qb.publication_status in ("VERIFIED", "PUBLISHED", "ARCHIVED")
            or latest.verification_status in ("VERIFIED",)
        )

        if create_new_version:
            next_num = (latest.version_number + 1) if latest else 1
            new_en = (
                sanitize_rich_html(question_text_en)
                if question_text_en is not None
                else (latest.question_text_en if latest else None)
            )
            new_ta = (
                sanitize_rich_html(question_text_ta)
                if question_text_ta is not None
                else (latest.question_text_ta if latest else None)
            )
            base_opts = (
                options
                if options is not None
                else [
                    {
                        "option_label": o.option_label,
                        "option_text_en": o.option_text_en,
                        "option_text_ta": o.option_text_ta,
                        "display_order": o.display_order,
                        "is_order_sensitive": o.is_order_sensitive,
                    }
                    for o in (latest.options if latest else [])
                ]
            )
            qv = QuestionVersion(
                question_id=qb.id,
                version_number=next_num,
                question_text_en=new_en,
                question_text_ta=new_ta,
                explanation_en=(
                    sanitize_rich_html(explanation_en)
                    if explanation_en is not None
                    else (latest.explanation_en if latest else None)
                ),
                explanation_ta=(
                    sanitize_rich_html(explanation_ta)
                    if explanation_ta is not None
                    else (latest.explanation_ta if latest else None)
                ),
                default_marks=default_marks if default_marks is not None else (latest.default_marks if latest else Decimal("1.50")),
                negative_marks=negative_marks if negative_marks is not None else (latest.negative_marks if latest else Decimal("0.00")),
                source_reference=source_reference if source_reference is not None else (latest.source_reference if latest else None),
                content_checksum=compute_question_checksum(new_en, new_ta, base_opts),
                verification_status="PENDING_REVIEW",
            )
            self.session.add(qv)
            await self.session.flush()
            for idx, opt in enumerate(base_opts, start=1):
                self.session.add(
                    QuestionOption(
                        question_version_id=qv.id,
                        option_label=str(opt["option_label"]).strip().upper(),
                        option_text_en=sanitize_rich_html(opt.get("option_text_en")),
                        option_text_ta=sanitize_rich_html(opt.get("option_text_ta")),
                        display_order=int(opt.get("display_order") or idx),
                        is_order_sensitive=bool(opt.get("is_order_sensitive", False)),
                    )
                )
            prev_ans = (
                accepted_answers
                if accepted_answers is not None
                else (latest.answer_keys[0].accepted_answers if latest and latest.answer_keys else [])
            )
            self.session.add(
                QuestionAnswerKey(
                    question_version_id=qv.id,
                    answer_key_type=latest.answer_keys[0].answer_key_type if latest and latest.answer_keys else "EXPERT_VERIFIED",
                    accepted_answers=[str(a).strip() for a in prev_ans],
                    verification_status="PENDING_REVIEW",
                )
            )
            qb.publication_status = "DRAFT"
        else:
            assert latest is not None
            if question_text_en is not None:
                latest.question_text_en = sanitize_rich_html(question_text_en)
            if question_text_ta is not None:
                latest.question_text_ta = sanitize_rich_html(question_text_ta)
            if explanation_en is not None:
                latest.explanation_en = sanitize_rich_html(explanation_en)
            if explanation_ta is not None:
                latest.explanation_ta = sanitize_rich_html(explanation_ta)
            if default_marks is not None:
                latest.default_marks = default_marks
            if negative_marks is not None:
                latest.negative_marks = negative_marks
            if source_reference is not None:
                latest.source_reference = source_reference
            if options is not None:
                for old_opt in list(latest.options):
                    await self.session.delete(old_opt)
                await self.session.flush()
                for idx, opt in enumerate(options, start=1):
                    self.session.add(
                        QuestionOption(
                            question_version_id=latest.id,
                            option_label=str(opt["option_label"]).strip().upper(),
                            option_text_en=sanitize_rich_html(opt.get("option_text_en")),
                            option_text_ta=sanitize_rich_html(opt.get("option_text_ta")),
                            display_order=int(opt.get("display_order") or idx),
                            is_order_sensitive=bool(opt.get("is_order_sensitive", False)),
                        )
                    )
            if accepted_answers is not None and latest.answer_keys:
                latest.answer_keys[0].accepted_answers = [str(a).strip() for a in accepted_answers]
            latest.verification_status = "PENDING_REVIEW"

        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="QUESTION_UPDATED",
                resource_type="question_bank",
                resource_id=str(qb.id),
            )
        )
        await self.session.commit()
        return await self.get_hydrated(qb.id)

    async def review_question(
        self,
        *,
        question_id: uuid.UUID,
        decision: str,
        notes: str | None,
        actor_id: uuid.UUID,
    ) -> QuestionBank:
        qb = await self.get_hydrated(question_id)
        latest = qb.versions[0] if qb.versions else None
        if latest is None:
            raise ValidationError("Question has no version to review.")

        if decision == "SUBMIT_REVIEW":
            qb.publication_status = "UNDER_REVIEW"
        elif decision == "APPROVE":
            qb.publication_status = "VERIFIED"
            latest.verification_status = "VERIFIED"
            latest.reviewed_by = actor_id
            if latest.answer_keys:
                latest.answer_keys[0].verification_status = "VERIFIED"
        elif decision == "REJECT":
            if not notes or len(notes.strip()) < 3:
                raise ValidationError("Rejection reason is required.")
            qb.publication_status = "DRAFT"
            latest.verification_status = "REJECTED"
            latest.reviewed_by = actor_id
        else:
            raise ValidationError(f"Unsupported review decision: {decision}")

        self.session.add(
            QuestionReviewHistory(
                question_id=qb.id,
                question_version_id=latest.id,
                reviewer_id=actor_id,
                decision=decision,
                review_notes=notes,
            )
        )
        await self.session.commit()
        return await self.get_hydrated(qb.id)

    async def publish_question(
        self, *, question_id: uuid.UUID, notes: str | None, actor_id: uuid.UUID
    ) -> QuestionBank:
        qb = await self.get_hydrated(question_id)
        latest = qb.versions[0] if qb.versions else None
        if latest is None or latest.verification_status != "VERIFIED":
            raise ConflictError("Question version must be verified before publication.")
        if qb.question_type != "DESCRIPTIVE" and (
            not latest.answer_keys or not latest.answer_keys[0].accepted_answers
        ):
            raise ConflictError("Objective questions must have an accepted answer key before publishing.")

        qb.publication_status = "PUBLISHED"
        qb.current_published_version_id = latest.id
        latest.published_at = datetime.now(timezone.utc)
        self.session.add(
            QuestionReviewHistory(
                question_id=qb.id,
                question_version_id=latest.id,
                reviewer_id=actor_id,
                decision="PUBLISHED",
                review_notes=notes,
            )
        )
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="QUESTION_PUBLISHED",
                resource_type="question_bank",
                resource_id=str(qb.id),
            )
        )
        await self.session.commit()
        return await self.get_hydrated(qb.id)

    async def archive_question(
        self, *, question_id: uuid.UUID, notes: str | None, actor_id: uuid.UUID
    ) -> QuestionBank:
        qb = await self.get_hydrated(question_id)
        latest = qb.versions[0] if qb.versions else None
        qb.publication_status = "ARCHIVED"
        if latest:
            self.session.add(
                QuestionReviewHistory(
                    question_id=qb.id,
                    question_version_id=latest.id,
                    reviewer_id=actor_id,
                    decision="ARCHIVED",
                    review_notes=notes,
                )
            )
        await self.session.commit()
        return await self.get_hydrated(qb.id)

    async def sync_pyq_to_question_bank(
        self, *, paper_id: uuid.UUID, actor_id: uuid.UUID | None
    ) -> list[QuestionBank]:
        """Link Phase 4 PYQ questions into the unified QuestionBank without duplicating records."""
        from app.models.pyq import PreviousYearPaper

        paper = (
            await self.session.execute(
                select(PreviousYearPaper)
                .options(
                    selectinload(PreviousYearPaper.questions).selectinload(PreviousYearQuestion.options),
                    selectinload(PreviousYearPaper.questions).selectinload(PreviousYearQuestion.explanations),
                    selectinload(PreviousYearPaper.answer_keys).selectinload(OfficialAnswerKey.items),
                )
                .where(PreviousYearPaper.id == paper_id)
            )
        ).scalar_one_or_none()
        if paper is None:
            raise NotFoundError("Previous year paper not found.")

        # Prefer FINAL_OFFICIAL -> REVISED_OFFICIAL -> TENTATIVE_OFFICIAL -> EXPERT_VERIFIED
        key_priority = {
            "FINAL_OFFICIAL": 1,
            "REVISED_OFFICIAL": 2,
            "TENTATIVE_OFFICIAL": 3,
            "EXPERT_VERIFIED": 4,
        }
        sorted_keys = sorted(
            paper.answer_keys, key=lambda k: key_priority.get(k.answer_key_type, 9)
        )
        answer_map: dict[uuid.UUID, tuple[str, list[str], bool]] = {}
        if sorted_keys:
            chosen_key = sorted_keys[0]
            for item in chosen_key.items:
                answer_map[item.question_id] = (
                    chosen_key.answer_key_type,
                    list(item.accepted_options or []),
                    item.is_cancelled,
                )

        linked: list[QuestionBank] = []
        for pyq_q in paper.questions:
            existing = (
                await self.session.execute(
                    select(QuestionBank).where(QuestionBank.source_question_id == pyq_q.id)
                )
            ).scalar_one_or_none()
            if existing is not None:
                linked.append(await self.get_hydrated(existing.id))
                continue

            ak_info = answer_map.get(pyq_q.id, ("UNAVAILABLE", [], False))
            if pyq_q.question_type != "DESCRIPTIVE" and not ak_info[1] and not ak_info[2]:
                # Keep unkeyed questions as DRAFT without faking answer
                accepted = ["UNAVAILABLE"]
            else:
                accepted = ak_info[1]

            exp_en = pyq_q.explanations[0].explanation_en if pyq_q.explanations else None
            exp_ta = pyq_q.explanations[0].explanation_ta if pyq_q.explanations else None
            qb = await self.create_question(
                question_code=f"PYQ-{paper.examination_year or 'XX'}-{str(paper.id)[:6].upper()}-Q{pyq_q.original_question_number}",
                source_type=QuestionSourceType.OFFICIAL_PREVIOUS_YEAR.value,
                exam_category_id=paper.exam_category_id,
                syllabus_version_id=paper.syllabus_version_id,
                exam_stage_id=paper.exam_stage_id,
                subject_id=pyq_q.subject_id,
                unit_id=pyq_q.unit_id,
                topic_id=pyq_q.topic_id,
                subtopic_id=None,
                difficulty_level=pyq_q.difficulty_level or "MEDIUM",
                question_type="SINGLE_MCQ" if pyq_q.question_type == "MCQ" else pyq_q.question_type,
                original_language=pyq_q.original_language or "en",
                question_text_en=pyq_q.question_text_en,
                question_text_ta=pyq_q.question_text_ta,
                explanation_en=exp_en,
                explanation_ta=exp_ta,
                default_marks=Decimal(str(pyq_q.marks or 1.5)),
                negative_marks=Decimal("0.00"),
                options=[
                    {
                        "option_label": o.option_label,
                        "option_text_en": o.option_text_en,
                        "option_text_ta": o.option_text_ta,
                        "display_order": o.option_order,
                    }
                    for o in pyq_q.options
                ],
                accepted_answers=accepted,
                answer_key_type=ak_info[0],
                source_document_id=paper.source_document_id,
                source_url=paper.source_url,
                source_page_number=pyq_q.source_page_number,
                previous_exam_year=paper.examination_year,
                original_question_number=pyq_q.original_question_number,
                source_question_id=pyq_q.id,
                actor_id=actor_id,
            )
            if ak_info[2]:
                latest = qb.versions[0]
                latest.answer_keys[0].is_cancelled = True
                await self.session.commit()
            linked.append(qb)
        return linked

    async def import_csv_or_excel(
        self,
        *,
        filename: str,
        raw_bytes: bytes,
        confirm_partial: bool,
        actor_id: uuid.UUID,
    ) -> QuestionImportJob:
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        rows: list[dict[str, str]] = []
        if ext == "csv":
            decoded = raw_bytes.decode("utf-8-sig", errors="replace")
            reader = csv.DictReader(io.StringIO(decoded))
            for r in reader:
                rows.append({(k or "").strip().lower(): (v or "").strip() for k, v in r.items()})
        elif ext in ("xlsx", "xlsm"):
            wb = load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
            ws = wb.active
            header: list[str] = []
            for idx, row_vals in enumerate(ws.iter_rows(values_only=True)):
                if idx == 0:
                    header = [str(c or "").strip().lower() for c in row_vals]
                else:
                    row_dict = {
                        header[i]: ("" if v is None else str(v).strip())
                        for i, v in enumerate(row_vals)
                        if i < len(header) and header[i]
                    }
                    if any(row_dict.values()):
                        rows.append(row_dict)
        else:
            raise ValidationError("Only CSV and XLSX import files are supported.")

        if not rows:
            raise ValidationError("Import file contains no data rows.")

        # Preload subjects & exams for syllabus mapping lookup
        subjects_by_code = {
            s.subject_code.upper(): s.id
            for s in (await self.session.execute(select(Subject))).scalars().all()
        }
        exams_by_code = {
            e.code.upper(): e.id
            for e in (await self.session.execute(select(ExamCategory))).scalars().all()
        }

        rejected_rows: list[dict] = []
        valid_payloads: list[dict] = []
        duplicate_count = 0

        for idx, r in enumerate(rows, start=2):
            q_en = r.get("question_text_en") or ""
            q_ta = r.get("question_text_ta") or ""
            q_type = (r.get("question_type") or "SINGLE_MCQ").upper()
            correct_raw = r.get("correct_answer") or ""
            options = []
            for ord_i, lbl in enumerate(["A", "B", "C", "D", "E"], start=1):
                val_en = r.get(f"option_{lbl.lower()}") or r.get(f"option_{lbl.lower()}_en") or ""
                val_ta = r.get(f"option_{lbl.lower()}_ta") or ""
                if val_en or val_ta:
                    options.append(
                        {
                            "option_label": lbl,
                            "option_text_en": val_en or None,
                            "option_text_ta": val_ta or None,
                            "display_order": ord_i,
                        }
                    )

            errors: list[str] = []
            if not q_en and not q_ta:
                errors.append("Missing question text (EN/TA)")
            if q_type != "DESCRIPTIVE":
                if len(options) < 2:
                    errors.append("At least 2 answer options required")
                if not correct_raw:
                    errors.append("Missing correct_answer")

            if errors:
                rejected_rows.append({"row": idx, "question_code": r.get("question_code"), "errors": errors})
                continue

            dups = await self.detect_duplicates(
                question_text_en=q_en, question_text_ta=q_ta, options=options
            )
            if any(d["match_type"] == "EXACT_DUPLICATE" for d in dups):
                duplicate_count += 1
                rejected_rows.append(
                    {
                        "row": idx,
                        "question_code": r.get("question_code"),
                        "errors": ["Exact duplicate question detected in bank"],
                    }
                )
                continue

            subj_code = (r.get("subject") or "").upper()
            exam_code = (r.get("examination") or "").upper()
            valid_payloads.append(
                {
                    "question_code": r.get("question_code") or None,
                    "source_type": (r.get("source") or "IMPORTED_REFERENCE").upper(),
                    "exam_category_id": exams_by_code.get(exam_code),
                    "subject_id": subjects_by_code.get(subj_code),
                    "difficulty_level": (r.get("difficulty") or "MEDIUM").upper(),
                    "question_type": q_type,
                    "original_language": "ta" if q_ta and not q_en else ("both" if q_ta and q_en else "en"),
                    "question_text_en": q_en or None,
                    "question_text_ta": q_ta or None,
                    "explanation_en": r.get("explanation") or None,
                    "default_marks": Decimal(r["marks"]) if r.get("marks") else Decimal("1.50"),
                    "negative_marks": Decimal(r["negative_marking"]) if r.get("negative_marking") else Decimal("0.00"),
                    "options": options,
                    "accepted_answers": [a.strip().upper() for a in correct_raw.split(",") if a.strip()],
                    "source_url": r.get("source_url") or None,
                    "previous_exam_year": int(r["previous_examination_year"]) if r.get("previous_examination_year") else None,
                }
            )

        imported_count = 0
        if valid_payloads and (not rejected_rows or confirm_partial):
            for p in valid_payloads:
                await self.create_question(
                    **p,
                    syllabus_version_id=None,
                    exam_stage_id=None,
                    unit_id=None,
                    topic_id=None,
                    subtopic_id=None,
                    explanation_ta=None,
                    actor_id=actor_id,
                )
                imported_count += 1

        job = QuestionImportJob(
            created_by=actor_id,
            filename=filename,
            file_format=ext.upper(),
            total_rows=len(rows),
            imported_count=imported_count,
            duplicate_count=duplicate_count,
            rejected_count=len(rejected_rows),
            validation_report={
                "total_rows": len(rows),
                "valid_rows": len(valid_payloads),
                "imported_count": imported_count,
                "duplicate_count": duplicate_count,
                "rejected_count": len(rejected_rows),
                "partial_confirmation_required": bool(rejected_rows and not confirm_partial),
            },
            rejected_rows=rejected_rows,
            status="COMPLETED" if (not rejected_rows or confirm_partial) else "AWAITING_CONFIRMATION",
            completed_at=datetime.now(timezone.utc),
        )
        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)
        return job

    async def generate_ai_questions(
        self,
        *,
        exam_category_id: uuid.UUID | None,
        syllabus_version_id: uuid.UUID | None,
        subject_id: uuid.UUID,
        unit_id: uuid.UUID | None,
        topic_id: uuid.UUID | None,
        subtopic_id: uuid.UUID | None,
        question_type: str,
        count: int,
        language: str,
        difficulty_level: str,
        explanation_detail: str = "detailed",
        actor_id: uuid.UUID,
    ) -> QuestionGenerationJob:
        subj = (await self.session.execute(select(Subject).where(Subject.id == subject_id))).scalar_one_or_none()
        if subj is None:
            raise NotFoundError("Selected subject not found.")
        topic_obj = (
            (await self.session.execute(select(Topic).where(Topic.id == topic_id))).scalar_one_or_none()
            if topic_id
            else None
        )

        job = QuestionGenerationJob(
            created_by=actor_id,
            configuration={
                "subject_id": str(subject_id),
                "topic_id": str(topic_id) if topic_id else None,
                "question_type": question_type,
                "count": count,
                "language": language,
                "difficulty_level": difficulty_level,
            },
            total_requested=count,
            status="RUNNING",
        )
        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)

        query_text = " ".join(p for p in [subj.name_en, topic_obj.title_en if topic_obj else ""] if p)
        rag_res = await self.rag.search(
            query=query_text,
            user_id=actor_id,
            exam_category_id=exam_category_id,
            subject_id=subject_id,
            top_k=6,
            mode="hybrid",
            allow_unpublished=False,
            generate_grounded_answer=False,
        )
        chunks = rag_res.get("results", [])

        if not chunks:
            job.status = "INSUFFICIENT_SOURCE"
            job.insufficient_source_topics = [topic_obj.title_en if topic_obj else subj.name_en]
            job.error_message = (
                "Insufficient verified published Knowledge Base chunks for this topic. "
                "Upload and verify official sources before generating questions."
            )
            job.completed_at = datetime.now(timezone.utc)
            await self.session.commit()
            await self.session.refresh(job)
            return job

        context_text = "\n\n".join(
            f"[Doc={c['document_title']} | Page={c.get('page_number') or '-'}]\n{c['relevant_text']}"
            for c in chunks
        )
        instruction = (
            f"Generate {count} TNPSC {question_type} practice questions as DRAFTS.\n"
            f"Subject: {subj.name_en} ({subj.name_ta})\n"
            f"Topic: {topic_obj.title_en if topic_obj else 'General'}\n"
            f"Language: {language} | Difficulty: {difficulty_level} | Explanation: {explanation_detail}\n"
            "STRICT RULES:\n"
            "- Rely strictly on the verified <UNTRUSTED_DOCUMENT> excerpts.\n"
            "- Every objective question must have 4 unambiguous options (A-D) and a verified correct answer.\n"
            "- Never fabricate historical exam questions or fake citations."
        )

        try:
            batch = await self.ai.generate_structured(
                untrusted_document_text=context_text,
                task_instruction=instruction,
                response_schema=GeneratedQuestionBatchSchema,
                operation_type="QUESTION_GENERATION",
            )
        except Exception as exc:
            job.status = "FAILED"
            job.error_message = str(exc)
            job.completed_at = datetime.now(timezone.utc)
            await self.session.commit()
            await self.session.refresh(job)
            return job

        if batch.insufficient_source_information or not batch.questions:
            job.status = "INSUFFICIENT_SOURCE"
            job.insufficient_source_topics = [topic_obj.title_en if topic_obj else subj.name_en]
            job.error_message = batch.insufficiency_note or "Insufficient verified content."
            job.completed_at = datetime.now(timezone.utc)
            await self.session.commit()
            await self.session.refresh(job)
            return job

        created_count = 0
        failed_count = 0
        first_doc_id = None
        try:
            first_doc_id = uuid.UUID(str(chunks[0]["document_id"]))
        except (ValueError, KeyError):
            first_doc_id = None

        for item in batch.questions[:count]:
            opts = [
                {
                    "option_label": o.option_label.upper(),
                    "option_text_en": o.option_text_en,
                    "option_text_ta": o.option_text_ta,
                    "display_order": idx,
                }
                for idx, o in enumerate(item.options, start=1)
            ]
            if item.question_type != "DESCRIPTIVE" and (len(opts) < 2 or not item.correct_answers):
                failed_count += 1
                continue
            await self.create_question(
                question_code=None,
                source_type=QuestionSourceType.AI_GENERATED.value,
                exam_category_id=exam_category_id,
                syllabus_version_id=syllabus_version_id,
                exam_stage_id=None,
                subject_id=subject_id,
                unit_id=unit_id,
                topic_id=topic_id,
                subtopic_id=subtopic_id,
                difficulty_level=item.difficulty_level or difficulty_level,
                question_type=item.question_type or question_type,
                original_language=language,
                question_text_en=item.question_text_en,
                question_text_ta=item.question_text_ta,
                explanation_en=item.explanation_en,
                explanation_ta=item.explanation_ta,
                default_marks=Decimal("1.50"),
                negative_marks=Decimal("0.00"),
                options=opts,
                accepted_answers=[a.upper() for a in item.correct_answers],
                source_document_id=first_doc_id,
                source_reference=item.source_citation or chunks[0].get("document_title"),
                ai_generated_metadata={
                    "model": self.settings.GEMINI_MODEL,
                    "job_id": str(job.id),
                    "chunks_used": len(chunks),
                },
                actor_id=actor_id,
            )
            created_count += 1

        job.generated_count = created_count
        job.failed_count = failed_count
        job.status = "COMPLETED"
        job.completed_at = datetime.now(timezone.utc)
        await self.session.commit()
        await self.session.refresh(job)
        return job

    async def export_questions_csv(self) -> str:
        stmt = (
            select(QuestionBank)
            .options(selectinload(QuestionBank.versions).selectinload(QuestionVersion.answer_keys))
            .order_by(QuestionBank.created_at.desc())
            .limit(1000)
        )
        items = list((await self.session.execute(stmt)).scalars().all())
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "question_code",
                "source_type",
                "question_type",
                "difficulty_level",
                "publication_status",
                "question_text_en",
                "accepted_answers",
            ]
        )
        for qb in items:
            latest = qb.versions[0] if qb.versions else None
            ans = (
                ",".join(latest.answer_keys[0].accepted_answers)
                if latest and latest.answer_keys
                else ""
            )
            writer.writerow(
                [
                    sanitize_csv_cell(qb.question_code),
                    sanitize_csv_cell(qb.source_type),
                    sanitize_csv_cell(qb.question_type),
                    sanitize_csv_cell(qb.difficulty_level),
                    sanitize_csv_cell(qb.publication_status),
                    sanitize_csv_cell((latest.question_text_en or "")[:200] if latest else ""),
                    sanitize_csv_cell(ans),
                ]
            )
        return buf.getvalue()
