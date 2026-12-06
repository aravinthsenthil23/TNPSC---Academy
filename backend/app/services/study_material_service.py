"""Service layer for Structured Study Materials, Gemini Grounded Generation & Version Governance."""

from datetime import datetime, timezone
import html
import uuid

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.audit_log import AuditLog
from app.models.knowledge import ContentReviewHistory
from app.models.learning import (
    LearningContentCategory,
    MaterialPublicationStatus,
    StudyMaterial,
    StudyMaterialExamMapping,
    StudyMaterialSource,
    StudyMaterialVersion,
)
from app.models.syllabus import Subject, Subtopic, Topic, Unit
from app.services.ai_service import AIService
from app.services.html_sanitizer import sanitize_rich_html
from app.services.rag_retrieval_service import RAGRetrievalService


class GeneratedStudyMaterialOutput(BaseModel):
    """Pydantic schema validating structured Gemini-generated study notes."""

    title_en: str
    title_ta: str | None = None
    learning_objectives: list[str] = Field(default_factory=list)
    introduction: str = ""
    detailed_explanation: str = ""
    important_concepts: list[str] = Field(default_factory=list)
    key_definitions: list[dict[str, str]] = Field(default_factory=list)
    important_facts: list[str] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list)
    tables_comparisons: list[dict] = Field(default_factory=list)
    diagrams_description: str | None = None
    exam_focused_points: list[str] = Field(default_factory=list)
    common_mistakes: list[str] = Field(default_factory=list)
    memory_techniques: list[str] = Field(default_factory=list)
    related_pyq_refs: list[str] = Field(default_factory=list)
    practice_questions: list[dict] = Field(default_factory=list)
    quick_revision_summary: list[str] = Field(default_factory=list)
    subject_specific_sections: dict[str, list[str]] = Field(default_factory=dict)
    content_ta_summary: str | None = None
    insufficient_source_information: bool = False
    insufficiency_note: str | None = None


def render_structured_sections_to_html(
    sections: dict,
    *,
    is_tamil: bool = False,
) -> str:
    """Compile structured study material sections into sanitized rich HTML for reading & editing."""
    parts: list[str] = []

    def _add_list(heading: str, items: list[str] | None) -> None:
        if not items:
            return
        parts.append(f"<h3>{html.escape(heading)}</h3><ul>")
        for item in items:
            parts.append(f"<li>{html.escape(str(item))}</li>")
        parts.append("</ul>")

    if is_tamil:
        ta_summary = sections.get("content_ta_summary")
        if ta_summary:
            parts.append(f"<p>{html.escape(str(ta_summary))}</p>")
        return sanitize_rich_html("".join(parts)) or ""

    if sections.get("introduction"):
        parts.append(f"<h3>Introduction</h3><p>{html.escape(str(sections['introduction']))}</p>")
    _add_list("Learning Objectives", sections.get("learning_objectives"))
    if sections.get("detailed_explanation"):
        parts.append(
            f"<h3>Detailed Explanation</h3><p>{html.escape(str(sections['detailed_explanation']))}</p>"
        )
    _add_list("Important Concepts", sections.get("important_concepts"))

    defs = sections.get("key_definitions") or []
    if defs:
        parts.append("<h3>Key Definitions</h3><ul>")
        for d in defs:
            if isinstance(d, dict):
                term = html.escape(str(d.get("term", "")))
                meaning = html.escape(str(d.get("definition", "")))
                parts.append(f"<li><strong>{term}:</strong> {meaning}</li>")
        parts.append("</ul>")

    _add_list("Important Facts", sections.get("important_facts"))
    _add_list("Examples", sections.get("examples"))
    _add_list("Examination-Focused Points", sections.get("exam_focused_points"))
    _add_list("Common Mistakes", sections.get("common_mistakes"))
    _add_list("Memory Techniques", sections.get("memory_techniques"))
    _add_list("Quick Revision Summary", sections.get("quick_revision_summary"))

    subj_extra = sections.get("subject_specific_sections") or {}
    if isinstance(subj_extra, dict):
        for sec_name, sec_items in subj_extra.items():
            if isinstance(sec_items, list):
                _add_list(sec_name, [str(x) for x in sec_items])

    return sanitize_rich_html("".join(parts)) or ""


class StudyMaterialService:
    """Manages Study Materials, Grounded Gemini Drafts, Editorial Reviews & Immutable Versioning."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.ai = AIService(session)
        self.rag = RAGRetrievalService(session)

    async def get_hydrated(self, material_id: uuid.UUID) -> StudyMaterial:
        stmt = (
            select(StudyMaterial)
            .execution_options(populate_existing=True)
            .options(
                selectinload(StudyMaterial.versions).selectinload(StudyMaterialVersion.sources),
                selectinload(StudyMaterial.exam_mappings),
            )
            .where(StudyMaterial.id == material_id)
        )
        mat = (await self.session.execute(stmt)).scalar_one_or_none()
        if mat is None:
            raise NotFoundError("Study material not found.")
        return mat

    async def create_material(
        self,
        *,
        title_en: str,
        title_ta: str | None,
        subject_id: uuid.UUID,
        unit_id: uuid.UUID | None,
        topic_id: uuid.UUID | None,
        subtopic_id: uuid.UUID | None,
        content_type: str,
        difficulty_level: str,
        language: str,
        content_en: str | None,
        content_ta: str | None,
        structured_sections: dict | None,
        syllabus_version_id: uuid.UUID | None,
        exam_paper_id: uuid.UUID | None,
        is_downloadable: bool,
        actor_id: uuid.UUID,
    ) -> StudyMaterial:
        subj = (
            await self.session.execute(select(Subject).where(Subject.id == subject_id))
        ).scalar_one_or_none()
        if subj is None:
            raise NotFoundError("Selected subject not found.")

        mat = StudyMaterial(
            title_en=title_en.strip(),
            title_ta=title_ta.strip() if title_ta else None,
            subject_id=subject_id,
            unit_id=unit_id,
            topic_id=topic_id,
            subtopic_id=subtopic_id,
            content_type=content_type,
            difficulty_level=difficulty_level,
            language=language,
            publication_status=MaterialPublicationStatus.DRAFT.value,
            is_downloadable=is_downloadable,
            created_by=actor_id,
        )
        self.session.add(mat)
        await self.session.flush()

        ver = StudyMaterialVersion(
            study_material_id=mat.id,
            version_number=1,
            content_en=sanitize_rich_html(content_en),
            content_ta=sanitize_rich_html(content_ta),
            structured_sections=structured_sections,
            content_format="html",
            generation_method="MANUAL",
            review_status=MaterialPublicationStatus.DRAFT.value,
            change_description="Initial draft created",
        )
        self.session.add(ver)

        if syllabus_version_id is not None:
            self.session.add(
                StudyMaterialExamMapping(
                    study_material_id=mat.id,
                    syllabus_version_id=syllabus_version_id,
                    exam_paper_id=exam_paper_id,
                )
            )

        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="STUDY_MATERIAL_CREATED",
                resource_type="study_material",
                resource_id=str(mat.id),
                sanitized_metadata={"content_type": content_type},
            )
        )
        await self.session.commit()
        return await self.get_hydrated(mat.id)

    async def save_revision(
        self,
        *,
        material_id: uuid.UUID,
        title_en: str | None,
        title_ta: str | None,
        content_type: str | None,
        difficulty_level: str | None,
        language: str | None,
        content_en: str | None,
        content_ta: str | None,
        structured_sections: dict | None,
        change_description: str | None,
        is_downloadable: bool | None,
        actor_id: uuid.UUID,
    ) -> StudyMaterial:
        mat = await self.get_hydrated(material_id)
        if title_en is not None:
            mat.title_en = title_en.strip()
        if title_ta is not None:
            mat.title_ta = title_ta.strip() or None
        if content_type is not None:
            mat.content_type = content_type
        if difficulty_level is not None:
            mat.difficulty_level = difficulty_level
        if language is not None:
            mat.language = language
        if is_downloadable is not None:
            mat.is_downloadable = is_downloadable

        latest_ver = mat.versions[0] if mat.versions else None
        # Immutable published snapshots: editing a verified/published/archived version creates a new DRAFT version
        if latest_ver is None or latest_ver.review_status in (
            MaterialPublicationStatus.PUBLISHED.value,
            MaterialPublicationStatus.VERIFIED.value,
            MaterialPublicationStatus.ARCHIVED.value,
        ):
            next_num = (latest_ver.version_number + 1) if latest_ver else 1
            new_ver = StudyMaterialVersion(
                study_material_id=mat.id,
                version_number=next_num,
                content_en=sanitize_rich_html(
                    content_en if content_en is not None else (latest_ver.content_en if latest_ver else None)
                ),
                content_ta=sanitize_rich_html(
                    content_ta if content_ta is not None else (latest_ver.content_ta if latest_ver else None)
                ),
                structured_sections=(
                    structured_sections
                    if structured_sections is not None
                    else (latest_ver.structured_sections if latest_ver else None)
                ),
                generation_method=latest_ver.generation_method if latest_ver else "MANUAL",
                generation_mode=latest_ver.generation_mode if latest_ver else None,
                review_status=MaterialPublicationStatus.DRAFT.value,
                supersedes_version_id=latest_ver.id if latest_ver else None,
                change_description=change_description or f"Revised draft v{next_num}",
            )
            self.session.add(new_ver)
        else:
            if content_en is not None:
                latest_ver.content_en = sanitize_rich_html(content_en)
            if content_ta is not None:
                latest_ver.content_ta = sanitize_rich_html(content_ta)
            if structured_sections is not None:
                latest_ver.structured_sections = structured_sections
            if change_description:
                latest_ver.change_description = change_description
            latest_ver.review_status = MaterialPublicationStatus.DRAFT.value

        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="STUDY_MATERIAL_UPDATED",
                resource_type="study_material",
                resource_id=str(mat.id),
            )
        )
        await self.session.commit()
        return await self.get_hydrated(mat.id)

    async def generate_ai_draft(
        self,
        *,
        material_id: uuid.UUID,
        mode: str = "STANDARD",
        language: str = "en",
        difficulty_level: str = "STANDARD",
        preferred_length: str = "MEDIUM",
        exam_category_id: uuid.UUID | None = None,
        actor_id: uuid.UUID,
    ) -> StudyMaterialVersion:
        """Retrieve verified KB chunks via RAG and generate a grounded DRAFT version."""
        mat = await self.get_hydrated(material_id)

        subj = (
            await self.session.execute(select(Subject).where(Subject.id == mat.subject_id))
        ).scalar_one()
        unit = (
            await self.session.execute(select(Unit).where(Unit.id == mat.unit_id))
            if mat.unit_id
            else None
        )
        unit_obj = unit.scalar_one_or_none() if unit else None
        topic = (
            await self.session.execute(select(Topic).where(Topic.id == mat.topic_id))
            if mat.topic_id
            else None
        )
        topic_obj = topic.scalar_one_or_none() if topic else None
        subtopic = (
            await self.session.execute(select(Subtopic).where(Subtopic.id == mat.subtopic_id))
            if mat.subtopic_id
            else None
        )
        subtopic_obj = subtopic.scalar_one_or_none() if subtopic else None

        query_parts = [mat.title_en, subj.name_en]
        if unit_obj:
            query_parts.append(unit_obj.title_en)
        if topic_obj:
            query_parts.append(topic_obj.title_en)
        if subtopic_obj:
            query_parts.append(subtopic_obj.title_en)
        search_query = " ".join(p for p in query_parts if p)

        # Grounded RAG strictly over published & verified knowledge documents
        rag_res = await self.rag.search(
            query=search_query,
            user_id=actor_id,
            exam_category_id=exam_category_id,
            subject_id=mat.subject_id,
            top_k=6,
            mode="hybrid",
            allow_unpublished=False,
            generate_grounded_answer=False,
        )
        chunks = rag_res.get("results", [])

        insufficient = len(chunks) == 0
        latest_ver = mat.versions[0] if mat.versions else None
        next_num = (latest_ver.version_number + 1) if latest_ver else 1

        if insufficient:
            sections = GeneratedStudyMaterialOutput(
                title_en=mat.title_en,
                title_ta=mat.title_ta,
                insufficient_source_information=True,
                insufficiency_note=(
                    "Insufficient verified published knowledge base sources exist for this topic. "
                    "Upload and verify official TNPSC / Samacheer sources before AI generation."
                ),
            ).model_dump()
            ver = StudyMaterialVersion(
                study_material_id=mat.id,
                version_number=next_num,
                content_en=render_structured_sections_to_html(sections),
                content_ta=sanitize_rich_html(
                    "<p>இந்தத் தலைப்பிற்குச் சரிபார்க்கப்பட்ட ஆதாரங்கள் போதுமானதாக இல்லை.</p>"
                ),
                structured_sections=sections,
                generation_method="GEMINI_GROUNDED",
                generation_mode=mode,
                ai_model=self.settings.GEMINI_MODEL,
                ai_metadata={"chunks_found": 0, "rag_mode": rag_res.get("mode_used")},
                insufficient_source_flag=True,
                coverage_verified=False,
                review_status=MaterialPublicationStatus.DRAFT.value,
                supersedes_version_id=latest_ver.id if latest_ver else None,
                change_description=f"AI generation flagged insufficient sources ({mode})",
            )
            self.session.add(ver)
            await self.session.commit()
            return (
                await self.session.execute(
                    select(StudyMaterialVersion)
                    .options(selectinload(StudyMaterialVersion.sources))
                    .where(StudyMaterialVersion.id == ver.id)
                )
            ).scalar_one()

        context_text = "\n\n".join(
            f"[DocID={c['document_id']} | Title={c['document_title']} | Page={c['page_number'] or '-'}]\n{c['relevant_text']}"
            for c in chunks
        )

        subject_guidance = {
            "IND_HISTORY": "Include Historical background, Timeline, Important events & personalities.",
            "TN_HISTORY": "Include Sangam/Tamil cultural context, Chronology, Personalities, and Reform movements.",
            "APTITUDE": "Include Formula, Step-by-step solved examples, Alternative shortcut, and Common mistakes.",
            "IND_POLITY": "Include Constitutional provisions, Relevant Articles, Amendments, and Institutions.",
            "GEN_TAMIL": "Include இலக்கணம், இலக்கியம், சொற்பொருள், எடுத்துக்காட்டுகள் and Tamil examples.",
        }.get(subj.subject_code, "Follow structured TNPSC exam-oriented points and definitions.")

        mode_instruction = {
            "BEGINNER": "Use simple language, foundational definitions, and approachable examples.",
            "STANDARD": "Provide syllabus-aligned explanations, exam-focused points, and clear examples.",
            "ADVANCED": "Provide deep analytical comparisons, multi-dimensional exam facts, and nuanced edge cases.",
            "QUICK_REVISION": "Produce concise high-yield revision bullets, key dates, definitions, and formulas.",
            "BILINGUAL": "Provide rich parallel Tamil and English explanations with consistent official terminology.",
        }.get(mode, "Provide syllabus-aligned structured educational content.")

        instruction = (
            f"Generate structured TNPSC {mat.content_type} study material as a DRAFT.\n"
            f"Subject: {subj.name_en} ({subj.name_ta})\n"
            f"Topic: {topic_obj.title_en if topic_obj else mat.title_en}\n"
            f"Mode: {mode} | Language: {language} | Difficulty: {difficulty_level} | Length: {preferred_length}\n"
            f"{mode_instruction}\n{subject_guidance}\n"
            "STRICT RULES:\n"
            "- Rely ONLY on the provided <UNTRUSTED_DOCUMENT> verified knowledge excerpts.\n"
            "- Preserve exact dates, Constitutional articles, formulas, names, and facts.\n"
            "- NEVER invent historical events, statistics, articles, or exam predictions.\n"
            "- If excerpts lack depth for any section, set insufficient_source_information=true and state why."
        )

        generated = await self.ai.generate_structured(
            untrusted_document_text=context_text,
            task_instruction=instruction,
            response_schema=GeneratedStudyMaterialOutput,
            operation_type="STUDY_MATERIAL_GENERATION",
        )
        sections = generated.model_dump()
        en_html = render_structured_sections_to_html(sections, is_tamil=False)
        ta_html = render_structured_sections_to_html(sections, is_tamil=True)

        ver = StudyMaterialVersion(
            study_material_id=mat.id,
            version_number=next_num,
            content_en=en_html,
            content_ta=ta_html or sanitize_rich_html(generated.content_ta_summary),
            structured_sections=sections,
            generation_method="GEMINI_GROUNDED",
            generation_mode=mode,
            ai_model=self.settings.GEMINI_MODEL,
            ai_metadata={
                "chunks_used": len(chunks),
                "rag_mode": rag_res.get("mode_used"),
                "language": language,
                "difficulty": difficulty_level,
                "length": preferred_length,
            },
            insufficient_source_flag=generated.insufficient_source_information,
            coverage_verified=False,
            review_status=MaterialPublicationStatus.DRAFT.value,
            supersedes_version_id=latest_ver.id if latest_ver else None,
            change_description=f"Gemini {mode} draft generated from {len(chunks)} verified chunks",
        )
        self.session.add(ver)
        await self.session.flush()

        for c in chunks:
            try:
                doc_uuid = uuid.UUID(str(c["document_id"]))
                chunk_uuid = uuid.UUID(str(c["chunk_id"]))
            except ValueError:
                doc_uuid = None
                chunk_uuid = None
            self.session.add(
                StudyMaterialSource(
                    study_material_version_id=ver.id,
                    source_document_id=doc_uuid,
                    document_chunk_id=chunk_uuid,
                    source_page_number=c.get("page_number"),
                    citation_label=c.get("document_title"),
                )
            )

        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="STUDY_MATERIAL_AI_DRAFT_GENERATED",
                resource_type="study_material",
                resource_id=str(mat.id),
                sanitized_metadata={"version_number": next_num, "mode": mode},
            )
        )
        await self.session.commit()
        return (
            await self.session.execute(
                select(StudyMaterialVersion)
                .options(selectinload(StudyMaterialVersion.sources))
                .where(StudyMaterialVersion.id == ver.id)
            )
        ).scalar_one()

    async def transition_workflow(
        self,
        *,
        material_id: uuid.UUID,
        action: str,
        notes: str | None,
        coverage_verified: bool | None,
        actor_id: uuid.UUID,
    ) -> StudyMaterial:
        """Enforce DRAFT -> UNDER_REVIEW -> VERIFIED -> PUBLISHED -> ARCHIVED transitions."""
        mat = await self.get_hydrated(material_id)
        latest_ver = mat.versions[0] if mat.versions else None
        if latest_ver is None:
            raise ValidationError("Study material has no content version.")

        prev_status = mat.publication_status
        now = datetime.now(timezone.utc)

        if action == "SUBMIT_REVIEW":
            mat.publication_status = MaterialPublicationStatus.UNDER_REVIEW.value
            latest_ver.review_status = MaterialPublicationStatus.UNDER_REVIEW.value
        elif action == "APPROVE":
            mat.publication_status = MaterialPublicationStatus.VERIFIED.value
            latest_ver.review_status = MaterialPublicationStatus.VERIFIED.value
            latest_ver.reviewed_by = actor_id
            latest_ver.review_notes = notes
            if coverage_verified is not None:
                latest_ver.coverage_verified = coverage_verified
        elif action == "REJECT":
            if not notes or len(notes.strip()) < 3:
                raise ValidationError("Rejection reason is required.")
            mat.publication_status = MaterialPublicationStatus.DRAFT.value
            latest_ver.review_status = "REJECTED"
            latest_ver.reviewed_by = actor_id
            latest_ver.review_notes = notes.strip()
        elif action == "PUBLISH":
            if latest_ver.review_status not in (
                MaterialPublicationStatus.VERIFIED.value,
                MaterialPublicationStatus.PUBLISHED.value,
            ):
                raise ConflictError("Study material version must be verified before publishing.")
            mat.publication_status = MaterialPublicationStatus.PUBLISHED.value
            mat.current_published_version_id = latest_ver.id
            latest_ver.review_status = MaterialPublicationStatus.PUBLISHED.value
            latest_ver.published_by = actor_id
            latest_ver.published_at = now
            if coverage_verified is not None:
                latest_ver.coverage_verified = coverage_verified
        elif action == "ARCHIVE":
            mat.publication_status = MaterialPublicationStatus.ARCHIVED.value
            latest_ver.review_status = MaterialPublicationStatus.ARCHIVED.value
            latest_ver.review_notes = notes
        else:
            raise ValidationError(f"Unsupported workflow action: {action}")

        self.session.add(
            ContentReviewHistory(
                resource_type="study_material",
                resource_id=str(mat.id),
                previous_status=prev_status,
                new_status=mat.publication_status,
                reviewed_by=actor_id,
                review_notes=notes,
            )
        )
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action=f"STUDY_MATERIAL_{action}",
                resource_type="study_material",
                resource_id=str(mat.id),
                sanitized_metadata={"version_id": str(latest_ver.id)},
            )
        )
        await self.session.commit()
        return await self.get_hydrated(mat.id)

    async def restore_version(
        self,
        *,
        material_id: uuid.UUID,
        version_id: uuid.UUID,
        change_description: str | None,
        actor_id: uuid.UUID,
    ) -> StudyMaterial:
        """Restore a historical version cleanly as a new DRAFT version without overwriting history."""
        mat = await self.get_hydrated(material_id)
        target = next((v for v in mat.versions if v.id == version_id), None)
        if target is None:
            raise NotFoundError("Target study material version not found.")

        next_num = (mat.versions[0].version_number + 1) if mat.versions else 1
        restored = StudyMaterialVersion(
            study_material_id=mat.id,
            version_number=next_num,
            content_en=target.content_en,
            content_ta=target.content_ta,
            structured_sections=target.structured_sections,
            content_format=target.content_format,
            generation_method=target.generation_method,
            generation_mode=target.generation_mode,
            ai_model=target.ai_model,
            review_status=MaterialPublicationStatus.DRAFT.value,
            supersedes_version_id=mat.versions[0].id if mat.versions else None,
            change_description=change_description
            or f"Restored from version v{target.version_number}",
        )
        self.session.add(restored)
        mat.publication_status = MaterialPublicationStatus.DRAFT.value
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="STUDY_MATERIAL_VERSION_RESTORED",
                resource_type="study_material",
                resource_id=str(mat.id),
                sanitized_metadata={"restored_from": target.version_number, "new_version": next_num},
            )
        )
        await self.session.commit()
        return await self.get_hydrated(mat.id)

    async def list_categories(self) -> list[LearningContentCategory]:
        return list(
            (
                await self.session.execute(
                    select(LearningContentCategory)
                    .where(LearningContentCategory.is_active.is_(True))
                    .order_by(LearningContentCategory.display_order.asc())
                )
            )
            .scalars()
            .all()
        )

