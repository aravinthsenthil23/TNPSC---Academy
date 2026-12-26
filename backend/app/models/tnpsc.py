"""Canonical, resumable TNPSC question ingestion records."""

from datetime import datetime
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now


class TNPSCPaper(Base):
    __tablename__ = "tnpsc_papers"
    __table_args__ = (Index("ix_tnpsc_papers_exam_year", "exam", "year"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    canonical_url: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    pdf_sha256: Mapped[str | None] = mapped_column(String(64), unique=True)
    exam: Mapped[str] = mapped_column(String(80), nullable=False, default="Other", index=True)
    year: Mapped[int | None] = mapped_column(Integer, index=True)
    paper_name: Mapped[str] = mapped_column(String(300), nullable=False)
    subject_code: Mapped[str | None] = mapped_column(String(80))
    key_status: Mapped[str] = mapped_column(String(20), nullable=False, default="tentative", index=True)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False, default="official_tnpsc_pdf")
    license_attribution: Mapped[str | None] = mapped_column(Text)
    page_count: Mapped[int | None] = mapped_column(Integer)
    ingestion_status: Mapped[str] = mapped_column(String(20), nullable=False, default="discovered", index=True)
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    chunks: Mapped[list["TNPSCIngestionChunk"]] = relationship(back_populates="paper", cascade="all, delete-orphan")
    appearances: Mapped[list["TNPSCQuestionAppearance"]] = relationship(back_populates="paper", cascade="all, delete-orphan")


class TNPSCIngestionChunk(Base):
    __tablename__ = "tnpsc_ingestion_chunks"
    __table_args__ = (UniqueConstraint("paper_id", "page_start", "page_end", name="uq_tnpsc_chunk_pages"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    paper_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("tnpsc_papers.id", ondelete="CASCADE"), nullable=False, index=True)
    page_start: Mapped[int] = mapped_column(Integer, nullable=False)
    page_end: Mapped[int] = mapped_column(Integer, nullable=False)
    is_scanned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    detected_symbol_fonts: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text)
    raw_checkpoint_path: Mapped[str | None] = mapped_column(Text)
    model_used: Mapped[str | None] = mapped_column(String(120))
    paper: Mapped[TNPSCPaper] = relationship(back_populates="chunks")


class TNPSCQuestion(Base):
    __tablename__ = "tnpsc_questions"
    __table_args__ = (Index("ix_tnpsc_questions_review_status", "needs_review", "key_status"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    normalized_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    question_en: Mapped[str | None] = mapped_column(Text)
    question_ta: Mapped[str | None] = mapped_column(Text)
    options: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    raw_import_data: Mapped[dict | None] = mapped_column(JSON)
    correct_option: Mapped[str | None] = mapped_column(String(1))
    explanation_en: Mapped[str | None] = mapped_column(Text)
    explanation_ta: Mapped[str | None] = mapped_column(Text)
    subject_unit: Mapped[str | None] = mapped_column(String(200), index=True)
    key_status: Mapped[str] = mapped_column(String(20), nullable=False, default="tentative", index=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    review_reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    appearances: Mapped[list["TNPSCQuestionAppearance"]] = relationship(back_populates="question", cascade="all, delete-orphan")


class TNPSCQuestionAppearance(Base):
    __tablename__ = "tnpsc_question_appearances"
    __table_args__ = (UniqueConstraint("paper_id", "q_no", name="uq_tnpsc_appearance_paper_qno"), Index("ix_tnpsc_appearance_question", "question_id"))

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("tnpsc_questions.id", ondelete="CASCADE"), nullable=False)
    paper_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("tnpsc_papers.id", ondelete="CASCADE"), nullable=False)
    q_no: Mapped[int | None] = mapped_column(Integer)
    paper_section: Mapped[str | None] = mapped_column(String(120))
    answer_in_paper: Mapped[str | None] = mapped_column(String(1))
    question: Mapped[TNPSCQuestion] = relationship(back_populates="appearances")
    paper: Mapped[TNPSCPaper] = relationship(back_populates="appearances")
