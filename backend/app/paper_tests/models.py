"""Persistence for the document-to-test workspace."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

def now() -> datetime:
    from datetime import timezone
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    filename: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(String(64))
    mime_type: Mapped[str] = mapped_column(String(32))
    file_size_bytes: Mapped[int]
    page_count: Mapped[int] = mapped_column(default=0)
    storage_path: Mapped[str] = mapped_column(Text)
    extraction_status: Mapped[str] = mapped_column(String(16), default="PENDING", index=True)
    processed_pages: Mapped[int] = mapped_column(default=0)
    total_pages: Mapped[int] = mapped_column(default=0)
    extracted_count: Mapped[int] = mapped_column(default=0)
    missing_numbers_json: Mapped[list] = mapped_column(JSON, default=list)
    warnings_json: Mapped[list] = mapped_column(JSON, default=list)
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=now)
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)


class Question(Base):
    __tablename__ = "extracted_questions"
    __table_args__ = (UniqueConstraint("document_id", "question_number"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    question_number: Mapped[int]
    section_title: Mapped[str | None] = mapped_column(Text)
    question_text: Mapped[str] = mapped_column(Text)
    options_json: Mapped[list] = mapped_column(JSON)
    page_number: Mapped[int | None]
    extraction_confidence: Mapped[float | None]
    needs_review: Mapped[bool]


class MockTest(Base):
    __tablename__ = "mock_tests"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    total_questions: Mapped[int]
    duration_seconds: Mapped[int]
    deadline_at: Mapped[datetime | None] = mapped_column(index=True)
    paused_seconds: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(24), default="IN_PROGRESS", index=True)
    started_at: Mapped[datetime] = mapped_column(default=now)
    submitted_at: Mapped[datetime | None]
    verification_retry_at: Mapped[datetime | None]
    verification_retry_count: Mapped[int] = mapped_column(default=0)
    evaluated_count: Mapped[int] = mapped_column(default=0)
    score_correct: Mapped[int] = mapped_column(default=0)
    score_incorrect: Mapped[int] = mapped_column(default=0)
    score_unanswered: Mapped[int] = mapped_column(default=0)
    score_unverified: Mapped[int] = mapped_column(default=0)
    accuracy_percentage: Mapped[float] = mapped_column(default=0)


class TestResponse(Base):
    __tablename__ = "mock_test_responses"
    __table_args__ = (UniqueConstraint("mock_test_id", "question_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    mock_test_id: Mapped[UUID] = mapped_column(ForeignKey("mock_tests.id", ondelete="CASCADE"))
    question_id: Mapped[UUID] = mapped_column(ForeignKey("extracted_questions.id", ondelete="CASCADE"))
    selected_option: Mapped[str | None] = mapped_column(String(1))
    marked_for_review: Mapped[bool] = mapped_column(default=False)
    correct_option: Mapped[str | None] = mapped_column(String(1))
    is_correct: Mapped[bool | None]
    verification_status: Mapped[str] = mapped_column(String(24), default="PENDING")
    confidence: Mapped[float | None]
    explanation: Mapped[str | None] = mapped_column(Text)
    sources_json: Mapped[list] = mapped_column(JSON, default=list)
    search_query: Mapped[str | None] = mapped_column(Text)


class ResearchCache(Base):
    __tablename__ = "mock_test_research_cache"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    result: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=now)
