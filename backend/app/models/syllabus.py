"""Phase 3 TNPSC Examination Catalog, Syllabus Hierarchy, and Pattern ORM models."""

from datetime import date, datetime
import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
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


class ExamCategory(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Official TNPSC examination classification catalog."""

    __tablename__ = "exam_categories"

    code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_ta: Mapped[str] = mapped_column(String(200), nullable=False)
    classification: Mapped[str] = mapped_column(String(120), nullable=False)
    description_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    description_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    applicable_posts_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    eligibility_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    educational_qualification: Mapped[str | None] = mapped_column(Text, nullable=True)
    age_criteria: Mapped[str | None] = mapped_column(Text, nullable=True)
    official_source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False, index=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    posts: Mapped[list["ExamPost"]] = relationship(
        back_populates="exam_category", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["ExamNotification"]] = relationship(
        back_populates="exam_category", cascade="all, delete-orphan"
    )
    syllabus_versions: Mapped[list["SyllabusVersion"]] = relationship(
        back_populates="exam_category", cascade="all, delete-orphan"
    )


class ExamPost(UUIDPrimaryKeyMixin, Base):
    """Official posts under an examination classification (e.g., VAO under Group IV)."""

    __tablename__ = "exam_posts"

    exam_category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_categories.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    post_name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    post_name_ta: Mapped[str] = mapped_column(String(200), nullable=False)
    notification_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    exam_category: Mapped[ExamCategory] = relationship(back_populates="posts")


class ExamNotification(UUIDPrimaryKeyMixin, Base):
    """Official TNPSC examination notification reference."""

    __tablename__ = "exam_notifications"

    notification_number: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    notification_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    exam_category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_categories.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    examination_year: Mapped[int] = mapped_column(Integer, nullable=False)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="PENDING_REVIEW", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    exam_category: Mapped[ExamCategory] = relationship(back_populates="notifications")


class SyllabusVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Versioned TNPSC examination syllabus preserving historical records."""

    __tablename__ = "syllabus_versions"
    __table_args__ = (
        UniqueConstraint("exam_category_id", "version_number", name="uq_syllabus_exam_version"),
    )

    exam_category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_categories.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    notification_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_notifications.id", ondelete="SET NULL"),
        nullable=True,
    )
    version_number: Mapped[str] = mapped_column(String(40), nullable=False)
    title_en: Mapped[str] = mapped_column(String(250), nullable=False)
    title_ta: Mapped[str] = mapped_column(String(250), nullable=False)
    notification_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    official_publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    applicable_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    supersedes_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("syllabus_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_REVIEW", nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False, index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    exam_category: Mapped[ExamCategory] = relationship(back_populates="syllabus_versions")
    stages: Mapped[list["ExamStage"]] = relationship(
        back_populates="syllabus_version",
        cascade="all, delete-orphan",
        order_by="ExamStage.stage_order",
    )
    mappings: Mapped[list["SyllabusContentMapping"]] = relationship(
        back_populates="syllabus_version",
        cascade="all, delete-orphan",
        order_by="SyllabusContentMapping.display_order",
    )


class ExamStage(UUIDPrimaryKeyMixin, Base):
    """Configurable examination selection stage (Prelims, Mains, Interview, etc.)."""

    __tablename__ = "exam_stages"

    syllabus_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("syllabus_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    stage_type: Mapped[str] = mapped_column(String(50), default="PRELIMINARY", nullable=False)
    name_en: Mapped[str] = mapped_column(String(150), nullable=False)
    name_ta: Mapped[str] = mapped_column(String(150), nullable=False)
    stage_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    syllabus_version: Mapped[SyllabusVersion] = relationship(back_populates="stages")
    papers: Mapped[list["ExamPaper"]] = relationship(
        back_populates="exam_stage", cascade="all, delete-orphan"
    )


class ExamPaper(UUIDPrimaryKeyMixin, Base):
    """Configurable examination paper and evaluation rules."""

    __tablename__ = "exam_papers"

    exam_stage_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_stages.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    paper_code: Mapped[str] = mapped_column(String(50), nullable=False)
    paper_name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    paper_name_ta: Mapped[str] = mapped_column(String(200), nullable=False)
    paper_type: Mapped[str] = mapped_column(String(60), default="OBJECTIVE", nullable=False)
    question_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_marks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    qualifying_marks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    category_qualifying_rules: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    negative_marking_rules: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    merit_ranking_rules: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_eligibility_paper: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evaluation_conditions: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    examination_standard: Mapped[str | None] = mapped_column(String(120), nullable=True)
    examination_rules: Mapped[str | None] = mapped_column(Text, nullable=True)
    language_options: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    source_reference: Mapped[str | None] = mapped_column(Text, nullable=True)

    exam_stage: Mapped[ExamStage] = relationship(back_populates="papers")


class Subject(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Reusable subject entity mappable across multiple TNPSC examinations."""

    __tablename__ = "subjects"

    subject_code: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_ta: Mapped[str] = mapped_column(String(200), nullable=False)
    description_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    description_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    translation_status: Mapped[str] = mapped_column(String(32), default="VERIFIED", nullable=False)
    translation_source: Mapped[str] = mapped_column(String(32), default="HUMAN", nullable=False)
    translation_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)

    units: Mapped[list["Unit"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan", order_by="Unit.unit_number"
    )


class Unit(UUIDPrimaryKeyMixin, Base):
    """Subject unit entity."""

    __tablename__ = "units"

    subject_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("subjects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    unit_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title_en: Mapped[str] = mapped_column(String(250), nullable=False)
    title_ta: Mapped[str] = mapped_column(String(250), nullable=False)
    description_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    description_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    translation_status: Mapped[str] = mapped_column(String(32), default="VERIFIED", nullable=False)
    translation_source: Mapped[str] = mapped_column(String(32), default="HUMAN", nullable=False)
    translation_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    subject: Mapped[Subject] = relationship(back_populates="units")
    topics: Mapped[list["Topic"]] = relationship(
        back_populates="unit", cascade="all, delete-orphan", order_by="Topic.display_order"
    )


class Topic(UUIDPrimaryKeyMixin, Base):
    """Unit topic entity."""

    __tablename__ = "topics"

    unit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title_en: Mapped[str] = mapped_column(String(300), nullable=False)
    title_ta: Mapped[str] = mapped_column(String(300), nullable=False)
    description_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    description_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    original_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    translation_status: Mapped[str] = mapped_column(String(32), default="VERIFIED", nullable=False)
    translation_source: Mapped[str] = mapped_column(String(32), default="HUMAN", nullable=False)
    translation_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    unit: Mapped[Unit] = relationship(back_populates="topics")
    subtopics: Mapped[list["Subtopic"]] = relationship(
        back_populates="topic", cascade="all, delete-orphan", order_by="Subtopic.display_order"
    )


class Subtopic(UUIDPrimaryKeyMixin, Base):
    """Topic subtopic entity."""

    __tablename__ = "subtopics"

    topic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("topics.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title_en: Mapped[str] = mapped_column(String(300), nullable=False)
    title_ta: Mapped[str] = mapped_column(String(300), nullable=False)
    description_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    description_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    original_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    translation_status: Mapped[str] = mapped_column(String(32), default="VERIFIED", nullable=False)
    translation_source: Mapped[str] = mapped_column(String(32), default="HUMAN", nullable=False)
    translation_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    topic: Mapped[Topic] = relationship(back_populates="subtopics")


class SyllabusContentMapping(UUIDPrimaryKeyMixin, Base):
    """Maps reusable subjects/units/topics/subtopics into versioned exam syllabi with snapshots."""

    __tablename__ = "syllabus_content_mappings"

    syllabus_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("syllabus_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    exam_paper_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_papers.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("subjects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("units.id", ondelete="SET NULL"),
        nullable=True,
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("topics.id", ondelete="SET NULL"),
        nullable=True,
    )
    subtopic_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("subtopics.id", ondelete="SET NULL"),
        nullable=True,
    )
    indicative_question_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_mandatory_rule: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    coverage_notes_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    coverage_notes_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot_title_en: Mapped[str | None] = mapped_column(String(300), nullable=True)
    snapshot_title_ta: Mapped[str | None] = mapped_column(String(300), nullable=True)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    syllabus_version: Mapped[SyllabusVersion] = relationship(back_populates="mappings")
    subject: Mapped[Subject] = relationship()
    unit: Mapped[Unit | None] = relationship()
    topic: Mapped[Topic | None] = relationship()
    subtopic: Mapped[Subtopic | None] = relationship()
