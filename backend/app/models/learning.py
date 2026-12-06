"""Phase 4 ORM models for Structured Study Materials, Versioning, Categories, and Citations."""

from datetime import datetime
from enum import StrEnum
import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class MaterialPublicationStatus(StrEnum):
    """Strict 5-stage study material lifecycle."""

    DRAFT = "DRAFT"
    UNDER_REVIEW = "UNDER_REVIEW"
    VERIFIED = "VERIFIED"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class LearningContentCategory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Admin-configurable categories and subject-specific templates for learning materials."""

    __tablename__ = "learning_content_categories"

    code: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    name_en: Mapped[str] = mapped_column(String(150), nullable=False)
    name_ta: Mapped[str] = mapped_column(String(150), nullable=False)
    description_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    description_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_sections: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    is_system_default: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class StudyMaterial(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Topic-aligned structured study material entity anchored to Phase 3 syllabus hierarchy."""

    __tablename__ = "study_materials"

    title_en: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    title_ta: Mapped[str | None] = mapped_column(String(300), nullable=True)
    subject_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("units.id", ondelete="SET NULL"), nullable=True, index=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True
    )
    subtopic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subtopics.id", ondelete="SET NULL"), nullable=True
    )
    content_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    difficulty_level: Mapped[str] = mapped_column(
        String(32), default="STANDARD", nullable=False, index=True
    )
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False, index=True)
    publication_status: Mapped[str] = mapped_column(
        String(32), default=MaterialPublicationStatus.DRAFT.value, nullable=False, index=True
    )
    is_downloadable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    attachment_storage_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    attachment_mime_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    current_published_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    versions: Mapped[list["StudyMaterialVersion"]] = relationship(
        back_populates="study_material",
        cascade="all, delete-orphan",
        order_by="StudyMaterialVersion.version_number.desc()",
    )
    exam_mappings: Mapped[list["StudyMaterialExamMapping"]] = relationship(
        back_populates="study_material", cascade="all, delete-orphan"
    )


class StudyMaterialVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable versioned snapshots of bilingual structured study material content."""

    __tablename__ = "study_material_versions"
    __table_args__ = (
        UniqueConstraint("study_material_id", "version_number", name="uq_study_material_ver"),
    )

    study_material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("study_materials.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    content_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    structured_sections: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    content_format: Mapped[str] = mapped_column(String(32), default="html", nullable=False)
    generation_method: Mapped[str] = mapped_column(String(40), default="MANUAL", nullable=False)
    generation_mode: Mapped[str | None] = mapped_column(String(40), nullable=True)
    ai_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ai_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    insufficient_source_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    coverage_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(32), default=MaterialPublicationStatus.DRAFT.value, nullable=False, index=True
    )
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    supersedes_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    change_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    study_material: Mapped["StudyMaterial"] = relationship(back_populates="versions")
    sources: Mapped[list["StudyMaterialSource"]] = relationship(
        back_populates="material_version", cascade="all, delete-orphan"
    )


class StudyMaterialExamMapping(UUIDPrimaryKeyMixin, Base):
    """Associates a study material with verified TNPSC syllabus versions and papers."""

    __tablename__ = "study_material_exam_mappings"
    __table_args__ = (
        UniqueConstraint(
            "study_material_id",
            "syllabus_version_id",
            "exam_paper_id",
            name="uq_study_material_syllabus_map",
        ),
    )

    study_material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("study_materials.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    syllabus_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("syllabus_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    exam_paper_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_papers.id", ondelete="SET NULL"), nullable=True
    )

    study_material: Mapped["StudyMaterial"] = relationship(back_populates="exam_mappings")


class StudyMaterialSource(UUIDPrimaryKeyMixin, Base):
    """Provenance citation linking a study material version to verified Phase 3 source chunks."""

    __tablename__ = "study_material_sources"

    study_material_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("study_material_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_documents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    document_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_versions.id", ondelete="SET NULL"), nullable=True
    )
    document_chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_chunks.id", ondelete="SET NULL"), nullable=True
    )
    source_page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    citation_label: Mapped[str | None] = mapped_column(String(255), nullable=True)

    material_version: Mapped["StudyMaterialVersion"] = relationship(back_populates="sources")

