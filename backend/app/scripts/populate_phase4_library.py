"""Controlled Phase 4 initial learning library & official PYQ inspection runner.

Respects all Phase 4 data integrity constraints:
- Never fabricates previous year question papers or official answer keys.
- Never skips mandatory human review (AI-generated drafts remain DRAFT).
- Flags insufficient verified Knowledge Base backing honestly.
"""

import asyncio
import json

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.core.seed import ensure_rbac_and_examinations
from app.db.session import get_session_factory
from app.models.knowledge import KnowledgeSource, SourceDocument
from app.models.learning import LearningContentCategory, StudyMaterial, StudyMaterialVersion
from app.models.pyq import PreviousYearPaper
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.syllabus import ExamCategory, SyllabusVersion, Subject, Topic, Unit
from app.models.user import User
from app.services.source_discovery_service import SourceDiscoveryService
from app.services.study_material_service import StudyMaterialService


async def main() -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        await ensure_rbac_and_examinations(session)
        await session.commit()

        # Resolve an actor user if already bootstrapped (create_super_admin.py)
        actor = (
            await session.execute(
                select(User)
                .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
                .join(Role, Role.id == UserRoleAssignment.role_id)
                .where(Role.name.in_([RoleName.SUPER_ADMIN.value, RoleName.ADMIN.value]))
                .limit(1)
            )
        ).scalar_one_or_none()
        actor_id = actor.id if actor is not None else None

        # 1. Inspect Phase 3 Syllabus Versions, Exam Categories, Categories & Subjects/Topics
        exam_categories_count = int((await session.execute(select(func.count(ExamCategory.id)))).scalar_one())
        learning_categories_count = int(
            (await session.execute(select(func.count(LearningContentCategory.id)))).scalar_one()
        )
        syllabus_versions = list(
            (await session.execute(select(SyllabusVersion))).scalars().all()
        )
        subjects = list(
            (
                await session.execute(
                    select(Subject).options(selectinload(Subject.units).selectinload(Unit.topics))
                )
            )
            .scalars()
            .all()
        )
        kb_docs = list((await session.execute(select(SourceDocument))).scalars().all())
        published_kb_docs = [d for d in kb_docs if d.publication_status == "PUBLISHED"]

        # 2. Check official TNPSC sources for accessible PYQ / Answer Key URLs
        official_sources = list(
            (
                await session.execute(
                    select(KnowledgeSource).where(
                        KnowledgeSource.source_authority == "OFFICIAL_TNPSC"
                    )
                )
            )
            .scalars()
            .all()
        )
        discovery = SourceDiscoveryService(session)
        discovered_pyq_candidates: list[dict] = []
        unavailable_sources: list[dict] = []
        for src in official_sources:
            url_lower = src.source_url.lower()
            if "question" in url_lower or "answer" in url_lower or "key" in url_lower:
                try:
                    log = await discovery.sync_source(source_id=src.id)
                    discovered_pyq_candidates.append(
                        {
                            "source_name": src.source_name,
                            "source_url": src.source_url,
                            "status": log.status,
                            "discovered_count": log.discovered_count,
                            "downloaded_count": log.downloaded_count,
                            "failed_count": log.failed_count,
                        }
                    )
                except Exception as exc:
                    unavailable_sources.append(
                        {
                            "source_name": src.source_name,
                            "source_url": src.source_url,
                            "reason": str(exc),
                        }
                    )

        # 3. Controlled sample study material generation across verified topics (idempotent)
        material_svc = StudyMaterialService(session)
        created_or_existing = []
        insufficient_source_topics = []
        sample_topics: list[tuple[Subject, Unit, Topic]] = []
        for s in subjects:
            for u in s.units:
                for t in u.topics:
                    sample_topics.append((s, u, t))
                    if len(sample_topics) >= 5:
                        break
                if len(sample_topics) >= 5:
                    break
            if len(sample_topics) >= 5:
                break

        for subj, unit, topic in sample_topics:
            existing = (
                await session.execute(
                    select(StudyMaterial).where(
                        StudyMaterial.topic_id == topic.id,
                        StudyMaterial.content_type == "DETAILED_NOTES",
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                mat = await material_svc.create_material(
                    title_en=f"{topic.title_en} — Study Notes",
                    title_ta=f"{topic.title_ta} — பாடக் குறிப்புகள்" if topic.title_ta else None,
                    subject_id=subj.id,
                    unit_id=unit.id,
                    topic_id=topic.id,
                    subtopic_id=None,
                    content_type="DETAILED_NOTES",
                    difficulty_level="STANDARD",
                    language="BILINGUAL",
                    content_en=f"<p>Draft placeholder for {topic.title_en}.</p>",
                    content_ta=None,
                    structured_sections=None,
                    is_downloadable=True,
                    syllabus_version_id=None,
                    exam_paper_id=None,
                    actor_id=actor_id,  # type: ignore[arg-type]
                )
            else:
                mat = await material_svc.get_hydrated(existing.id)

            latest_ver = mat.versions[0] if mat.versions else None
            if latest_ver is None or latest_ver.generation_method != "GEMINI_GROUNDED":
                ver = await material_svc.generate_ai_draft(
                    material_id=mat.id,
                    mode="STANDARD_STUDY_NOTES",
                    language="BILINGUAL",
                    difficulty_level="STANDARD",
                    preferred_length="MEDIUM",
                    actor_id=actor_id,  # type: ignore[arg-type]
                )
            else:
                ver = latest_ver

            if ver.insufficient_source_flag:
                insufficient_source_topics.append(
                    {"topic_id": str(topic.id), "topic_title": topic.title_en}
                )
            created_or_existing.append(
                {
                    "material_id": str(mat.id),
                    "title_en": mat.title_en,
                    "publication_status": mat.publication_status,
                    "version": ver.version_number,
                    "generation_method": ver.generation_method,
                    "insufficient_source_flag": ver.insufficient_source_flag,
                }
            )

        # 4. Compute DB totals
        total_materials = int((await session.execute(select(func.count(StudyMaterial.id)))).scalar_one())
        total_versions = int((await session.execute(select(func.count(StudyMaterialVersion.id)))).scalar_one())
        total_pyq = int((await session.execute(select(func.count(PreviousYearPaper.id)))).scalar_one())
        total_topics = sum(len(u.topics) for s in subjects for u in s.units)

        print(
            json.dumps(
                {
                    "actor_found": actor is not None,
                    "exam_categories_count": exam_categories_count,
                    "learning_content_categories_count": learning_categories_count,
                    "syllabus_versions": len(syllabus_versions),
                    "subjects_count": len(subjects),
                    "topics_count": total_topics,
                    "kb_documents_total": len(kb_docs),
                    "kb_documents_published": len(published_kb_docs),
                    "official_pyq_sync_reports": discovered_pyq_candidates,
                    "unavailable_pyq_sources": unavailable_sources,
                    "sample_materials": created_or_existing,
                    "insufficient_source_flagged_count": len(insufficient_source_topics),
                    "db_totals": {
                        "study_materials": total_materials,
                        "study_material_versions": total_versions,
                        "previous_year_papers": total_pyq,
                    },
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    asyncio.run(main())

