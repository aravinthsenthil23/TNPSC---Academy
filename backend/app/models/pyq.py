"""Phase 4 ORM models for Previous Year Question Papers, Questions, Official Answer Keys & Explanations."""

from datetime import date, datetime
from enum import StrEnum
import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class AnswerKeyType(StrEnum):
    """Official vs non-official answer key provenance tiers."""

    TENTATIVE_OFFICIAL = "TENTATIVE_OFFICIAL"
    FINAL_OFFICIAL = "FINAL_OFFICIAL"
    REVISED_OFFICIAL = "REVISED_OFFICIAL"
    EXPERT_VERIFIED = "EXPERT_VERIFIED"
    AI_GENERATED_UNVERIFIED = "AI_GENERATED_UNVERIFIED"
    UNAVAILABLE = "UNAVAILABLE"


class PreviousYearPaper(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Official TNPSC Previous Year Question Paper catalog entry."""

    __tablename__ = "previous_year_papers"

    exam_category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("exam_categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    exam_stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_stages.id", ondelete="SET NULL"), nullable=True
    )
    exam_paper_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("exam_papers.id", ondelete="SET NULL"), nullable=True
    )
    syllabus_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("syllabus_versions.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    title_ta: Mapped[str | None] = mapped_column(String(300), nullable=True)
    examination_year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    examination_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notification_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    paper_code: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    paper_type: Mapped[str] = mapped_column(String(40), default="OBJECTIVE", nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="both", nullable=False, index=True)
    question_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_marks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_documents.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
    )
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_authority: Mapped[str] = mapped_column(
        String(60), default="OFFICIAL_TNPSC", nullable=False
    )
    validation_report: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_REVIEW", nullable=False, index=True
    )
    publication_status: Mapped[str] = mapped_column(
        String(32), default="DRAFT", nullable=False, index=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    questions: Mapped[list["PreviousYearQuestion"]] = relationship(
        back_populates="paper",
        cascade="all, delete-orphan",
        order_by="PreviousYearQuestion.original_question_number.asc()",
    )
    answer_keys: Mapped[list["OfficialAnswerKey"]] = relationship(
        back_populates="paper",
        cascade="all, delete-orphan",
        order_by="OfficialAnswerKey.version_number.desc()",
    )


class PreviousYearQuestion(UUIDPrimaryKeyMixin, Base):
    """Structured extracted question reusable by Phase 5 Unified Question Bank."""

    __tablename__ = "previous_year_questions"
    __table_args__ = (
        UniqueConstraint(
            "previous_year_paper_id",
            "original_question_number",
            name="uq_pyq_paper_question_num",
        ),
    )

    previous_year_paper_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("previous_year_papers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_question_number: Mapped[int] = mapped_column(Integer, nullable=False)
    question_type: Mapped[str] = mapped_column(String(40), default="MCQ", nullable=False)
    question_text_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    question_text_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    associated_formula: Mapped[str | None] = mapped_column(Text, nullable=True)
    associated_table: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    source_page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True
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
    difficulty_level: Mapped[str] = mapped_column(String(32), default="STANDARD", nullable=False)
    marks: Mapped[float | None] = mapped_column(Float, nullable=True)
    similarity_group_key: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    needs_review_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_REVIEW", nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    paper: Mapped["PreviousYearPaper"] = relationship(back_populates="questions")
    options: Mapped[list["PreviousYearQuestionOption"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="PreviousYearQuestionOption.option_order.asc()",
    )
    media: Mapped[list["QuestionMedia"]] = relationship(
        back_populates="question", cascade="all, delete-orphan"
    )
    explanations: Mapped[list["QuestionExplanation"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="QuestionExplanation.version_number.desc()",
    )


class PreviousYearQuestionOption(UUIDPrimaryKeyMixin, Base):
    """Preserved original answer options for extracted questions."""

    __tablename__ = "previous_year_question_options"
    __table_args__ = (
        UniqueConstraint("question_id", "option_label", name="uq_pyq_option_label"),
    )

    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("previous_year_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    option_label: Mapped[str] = mapped_column(String(16), nullable=False)
    option_text_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    option_text_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    option_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    question: Mapped["PreviousYearQuestion"] = relationship(back_populates="options")


class QuestionMedia(UUIDPrimaryKeyMixin, Base):
    """Diagrams, charts, or embedded tables referenced by a PYQ."""

    __tablename__ = "question_media"

    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("previous_year_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    media_type: Mapped[str] = mapped_column(String(32), default="IMAGE", nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)

    question: Mapped["PreviousYearQuestion"] = relationship(back_populates="media")


class OfficialAnswerKey(UUIDPrimaryKeyMixin, Base):
    """Versioned tentative, final, revised, or expert-verified answer keys."""

    __tablename__ = "official_answer_keys"
    __table_args__ = (
        UniqueConstraint(
            "previous_year_paper_id",
            "answer_key_type",
            "version_number",
            name="uq_paper_answer_key_ver",
        ),
    )

    previous_year_paper_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("previous_year_papers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    answer_key_type: Mapped[str] = mapped_column(
        String(40), default=AnswerKeyType.TENTATIVE_OFFICIAL.value, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    paper_code_reference: Mapped[str | None] = mapped_column(String(80), nullable=True)
    examination_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True
    )
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    scoring_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_REVIEW", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    paper: Mapped["PreviousYearPaper"] = relationship(back_populates="answer_keys")
    items: Mapped[list["OfficialAnswerKeyItem"]] = relationship(
        back_populates="answer_key", cascade="all, delete-orphan"
    )


class OfficialAnswerKeyItem(UUIDPrimaryKeyMixin, Base):
    """Individual question answer mapping supporting multiple options and cancelled items."""

    __tablename__ = "official_answer_key_items"
    __table_args__ = (
        UniqueConstraint("answer_key_id", "question_id", name="uq_ak_item_question"),
    )

    answer_key_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("official_answer_keys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("previous_year_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    accepted_options: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_cancelled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    scoring_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)

    answer_key: Mapped["OfficialAnswerKey"] = relationship(back_populates="items")


class QuestionExplanation(UUIDPrimaryKeyMixin, Base):
    """Human-reviewed bilingual explanation linked to verified answer keys and sources."""

    __tablename__ = "question_explanations"

    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("previous_year_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    answer_key_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("official_answer_keys.id", ondelete="SET NULL"), nullable=True
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    explanation_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation_ta: Mapped[str | None] = mapped_column(Text, nullable=True)
    structured_explanation: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_official_model_answer: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    contradicts_official_key: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    generation_method: Mapped[str] = mapped_column(
        String(40), default="GEMINI_GROUNDED", nullable=False
    )
    ai_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="PENDING_REVIEW", nullable=False
    )
    publication_status: Mapped[str] = mapped_column(
        String(32), default="DRAFT", nullable=False, index=True
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    question: Mapped["PreviousYearQuestion"] = relationship(back_populates="explanations")
    sources: Mapped[list["QuestionExplanationSource"]] = relationship(
        back_populates="explanation", cascade="all, delete-orphan"
    )


class QuestionExplanationSource(UUIDPrimaryKeyMixin, Base):
    """Citation anchor proving which KB chunks supported a question explanation."""

    __tablename__ = "question_explanation_sources"

    explanation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("question_explanations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("document_chunks.id", ondelete="SET NULL"), nullable=True
    )
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True
    )
    source_page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    explanation: Mapped["QuestionExplanation"] = relationship(back_populates="sources")

