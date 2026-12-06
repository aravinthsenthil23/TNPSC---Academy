"""Examination Catalog, Syllabus Versioning, Pattern Rules, and Version Diff Service."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ConflictError, NotFoundError
from app.models.audit_log import AuditLog
from app.models.knowledge import ContentReviewHistory
from app.models.syllabus import (
    ExamCategory,
    ExamPaper,
    ExamStage,
    Subject,
    Subtopic,
    SyllabusContentMapping,
    SyllabusVersion,
    Topic,
    Unit,
)


class SyllabusService:
    """Manages hierarchical TNPSC syllabi while protecting published historical versions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_hydrated_version(self, version_id: uuid.UUID) -> SyllabusVersion:
        stmt = (
            select(SyllabusVersion)
            .options(
                selectinload(SyllabusVersion.exam_category),
                selectinload(SyllabusVersion.stages).selectinload(ExamStage.papers),
                selectinload(SyllabusVersion.mappings).selectinload(SyllabusContentMapping.subject),
                selectinload(SyllabusVersion.mappings).selectinload(SyllabusContentMapping.unit),
                selectinload(SyllabusVersion.mappings).selectinload(SyllabusContentMapping.topic),
                selectinload(SyllabusVersion.mappings).selectinload(SyllabusContentMapping.subtopic),
            )
            .where(SyllabusVersion.id == version_id)
        )
        ver = (await self.session.execute(stmt)).scalar_one_or_none()
        if ver is None:
            raise NotFoundError("Syllabus version not found.")
        return ver

    def _assert_mutable_version(self, version: SyllabusVersion) -> None:
        """Prevent silent modification of published or superseded syllabus versions."""
        if version.status in ("PUBLISHED", "SUPERSEDED", "ARCHIVED"):
            raise ConflictError(
                f"Cannot modify syllabus version in '{version.status}' status. Create a new syllabus version instead."
            )

    async def publish_version(
        self, *, version_id: uuid.UUID, actor_id: uuid.UUID
    ) -> SyllabusVersion:
        """Verify and publish a syllabus version, marking prior published versions SUPERSEDED."""
        version = await self.get_hydrated_version(version_id)
        if version.status == "PUBLISHED":
            raise ConflictError("Syllabus version is already published.")

        now = datetime.now(timezone.utc)
        prev_status = version.status

        # Mark previously published versions for this exam as SUPERSEDED
        prior_published = (
            await self.session.execute(
                select(SyllabusVersion).where(
                    SyllabusVersion.exam_category_id == version.exam_category_id,
                    SyllabusVersion.status == "PUBLISHED",
                    SyllabusVersion.id != version.id,
                )
            )
        ).scalars().all()
        for prior in prior_published:
            prior.status = "SUPERSEDED"

        version.verification_status = "VERIFIED"
        version.status = "PUBLISHED"
        version.verified_by = version.verified_by or actor_id
        version.published_by = actor_id
        version.published_at = now

        self.session.add(
            ContentReviewHistory(
                resource_type="syllabus_version",
                resource_id=str(version.id),
                previous_status=prev_status,
                new_status="PUBLISHED",
                reviewed_by=actor_id,
                review_notes="Published official syllabus version",
            )
        )
        self.session.add(
            AuditLog(
                actor_user_id=actor_id,
                action="SYLLABUS_VERSION_PUBLISHED",
                resource_type="syllabus_version",
                resource_id=str(version.id),
                sanitized_metadata={"version_number": version.version_number},
            )
        )
        await self.session.commit()
        return await self.get_hydrated_version(version.id)

    async def compare_versions(
        self, *, base_version_id: uuid.UUID, target_version_id: uuid.UUID
    ) -> dict:
        """Compare two syllabus versions and highlight added, removed, and modified mappings."""
        base_ver = await self.get_hydrated_version(base_version_id)
        target_ver = await self.get_hydrated_version(target_version_id)

        def _mapping_key(m: SyllabusContentMapping) -> tuple:
            return (str(m.subject_id), str(m.unit_id or ""), str(m.topic_id or ""), str(m.subtopic_id or ""))

        def _mapping_label(m: SyllabusContentMapping) -> str:
            parts = [m.subject.name_en if m.subject else "Subject"]
            if m.unit:
                parts.append(f"Unit {m.unit.unit_number}: {m.unit.title_en}")
            if m.topic:
                parts.append(m.snapshot_title_en or m.topic.title_en)
            if m.subtopic:
                parts.append(m.subtopic.title_en)
            return " > ".join(parts)

        base_map = {_mapping_key(m): m for m in base_ver.mappings}
        target_map = {_mapping_key(m): m for m in target_ver.mappings}

        added = [
            {"key": k, "label": _mapping_label(m)}
            for k, m in target_map.items()
            if k not in base_map
        ]
        removed = [
            {"key": k, "label": _mapping_label(m)}
            for k, m in base_map.items()
            if k not in target_map
        ]
        modified = []
        for k, t_m in target_map.items():
            if k in base_map:
                b_m = base_map[k]
                if (
                    b_m.indicative_question_count != t_m.indicative_question_count
                    or (b_m.snapshot_title_en or "") != (t_m.snapshot_title_en or "")
                    or (b_m.coverage_notes_en or "") != (t_m.coverage_notes_en or "")
                ):
                    modified.append(
                        {
                            "key": k,
                            "label": _mapping_label(t_m),
                            "previous_question_count": b_m.indicative_question_count,
                            "new_question_count": t_m.indicative_question_count,
                        }
                    )

        return {
            "base_version": {"id": str(base_ver.id), "version_number": base_ver.version_number},
            "target_version": {"id": str(target_ver.id), "version_number": target_ver.version_number},
            "added": added,
            "removed": removed,
            "modified": modified,
        }
