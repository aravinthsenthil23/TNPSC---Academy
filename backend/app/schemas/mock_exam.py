"""Pydantic v2 schemas for Phase 5 Question Bank, Mock Examinations, Attempts, Results & Regrading."""

from datetime import datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, ConfigDict, Field


class QuestionOptionIn(BaseModel):
    option_label: str = Field(min_length=1, max_length=16)
    option_text_en: str | None = None
    option_text_ta: str | None = None
    display_order: int = 1
    is_order_sensitive: bool = False


class QuestionOptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    option_label: str
    option_text_en: str | None = None
    option_text_ta: str | None = None
    display_order: int
    is_order_sensitive: bool


class QuestionAnswerKeyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    answer_key_type: str
    accepted_answers: list[str]
    is_cancelled: bool
    verification_status: str
    created_at: datetime


class QuestionVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_id: uuid.UUID
    version_number: int
    question_text_en: str | None = None
    question_text_ta: str | None = None
    explanation_en: str | None = None
    explanation_ta: str | None = None
    default_marks: Decimal
    negative_marks: Decimal
    media_urls: list[str] | None = None
    table_data: dict | None = None
    source_reference: str | None = None
    verification_status: str
    published_at: datetime | None = None
    created_at: datetime
    options: list[QuestionOptionRead] = Field(default_factory=list)
    answer_keys: list[QuestionAnswerKeyRead] = Field(default_factory=list)


class QuestionBankRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_code: str
    source_type: str
    source_question_id: uuid.UUID | None = None
    exam_category_id: uuid.UUID | None = None
    syllabus_version_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    difficulty_level: str
    question_type: str
    original_language: str
    publication_status: str
    current_published_version_id: uuid.UUID | None = None
    previous_exam_year: int | None = None
    original_question_number: int | None = None
    created_at: datetime
    updated_at: datetime
    versions: list[QuestionVersionRead] = Field(default_factory=list)


class QuestionCreateRequest(BaseModel):
    question_code: str | None = None
    source_type: str = "MANUALLY_CREATED"
    exam_category_id: uuid.UUID | None = None
    syllabus_version_id: uuid.UUID | None = None
    exam_stage_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    subtopic_id: uuid.UUID | None = None
    difficulty_level: str = "MEDIUM"
    question_type: str = "SINGLE_MCQ"
    original_language: str = "en"
    question_text_en: str | None = None
    question_text_ta: str | None = None
    explanation_en: str | None = None
    explanation_ta: str | None = None
    default_marks: Decimal = Decimal("1.50")
    negative_marks: Decimal = Decimal("0.00")
    options: list[QuestionOptionIn] = Field(default_factory=list)
    accepted_answers: list[str] = Field(default_factory=list)
    answer_key_type: str = "EXPERT_VERIFIED"
    source_url: str | None = None
    source_reference: str | None = None
    previous_exam_year: int | None = None


class QuestionUpdateRequest(BaseModel):
    difficulty_level: str | None = None
    subject_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    question_text_en: str | None = None
    question_text_ta: str | None = None
    explanation_en: str | None = None
    explanation_ta: str | None = None
    default_marks: Decimal | None = None
    negative_marks: Decimal | None = None
    options: list[QuestionOptionIn] | None = None
    accepted_answers: list[str] | None = None
    source_reference: str | None = None


class QuestionReviewRequest(BaseModel):
    decision: str = Field(pattern="^(SUBMIT_REVIEW|APPROVE|REJECT)$")
    notes: str | None = None


class QuestionPublishRequest(BaseModel):
    notes: str | None = None


class BulkQuestionActionRequest(BaseModel):
    question_ids: list[uuid.UUID] = Field(min_length=1)
    notes: str | None = None


class QuestionGenerateRequest(BaseModel):
    exam_category_id: uuid.UUID | None = None
    syllabus_version_id: uuid.UUID | None = None
    subject_id: uuid.UUID
    unit_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    subtopic_id: uuid.UUID | None = None
    question_type: str = "SINGLE_MCQ"
    count: int = Field(default=5, ge=1, le=25)
    language: str = "BILINGUAL"
    difficulty_level: str = "MEDIUM"
    explanation_detail: str = "detailed"


class QuestionGenerationJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    configuration: dict
    total_requested: int
    generated_count: int
    failed_count: int
    insufficient_source_topics: list[str] | None = None
    status: str
    token_usage: int
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None


class QuestionImportJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    file_format: str
    total_rows: int
    imported_count: int
    duplicate_count: int
    rejected_count: int
    validation_report: dict | None = None
    rejected_rows: list[dict] | None = None
    status: str
    created_at: datetime


class TestSectionIn(BaseModel):
    section_name_en: str
    section_name_ta: str | None = None
    section_order: int = 1
    question_count: int = 0
    maximum_marks: Decimal = Decimal("0.00")
    duration_minutes: int | None = None
    evaluation_rules: dict | None = None


class TestCreateRequest(BaseModel):
    title_en: str = Field(min_length=3, max_length=300)
    title_ta: str | None = None
    description: str | None = None
    exam_category_id: uuid.UUID | None = None
    syllabus_version_id: uuid.UUID | None = None
    exam_stage_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    test_type: str = "SUBJECT_WISE"
    difficulty_level: str = "MEDIUM"
    visibility: str = "ALL_APPROVED"
    is_official_pattern_simulation: bool = False
    duration_minutes: int = Field(default=60, ge=1, le=600)
    instructions_en: str | None = None
    instructions_ta: str | None = None
    scoring_configuration: dict | None = None
    access_configuration: dict | None = None
    result_release_policy: str = "IMMEDIATE"
    sections: list[TestSectionIn] = Field(default_factory=list)
    question_ids: list[uuid.UUID] = Field(default_factory=list)
    auto_select_count: int = Field(default=0, ge=0, le=300)
    topic_ids: list[uuid.UUID] | None = None


class CustomPracticeRequest(BaseModel):
    previous_year_only: bool = False
    exam_category_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    topic_ids: list[uuid.UUID] = Field(default_factory=list)
    question_count: int = Field(default=10, ge=1, le=100)
    difficulty_level: str | None = None
    duration_minutes: int = Field(default=20, ge=5, le=180)


class TestScheduleRequest(BaseModel):
    starts_at: datetime
    ends_at: datetime
    result_release_at: datetime | None = None


class TestAssignRequest(BaseModel):
    student_ids: list[uuid.UUID] = Field(min_length=1)


class AnswerSaveRequest(BaseModel):
    response_data: dict | None = None
    is_marked_for_review: bool | None = None
    response_version: int = Field(default=1, ge=0)
    time_spent_delta: int = Field(default=0, ge=0, le=3600)


class MarkReviewRequest(BaseModel):
    attempt_question_id: uuid.UUID
    is_marked_for_review: bool


class ActivityLogRequest(BaseModel):
    event_type: str = Field(min_length=2, max_length=48)
    event_metadata: dict | None = None


class ManualEvalRequest(BaseModel):
    attempt_answer_id: uuid.UUID
    marks_awarded: Decimal
    comments: str | None = None
    generate_ai_feedback: bool = False


class RegradeRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class StudentMistakeIn(BaseModel):
    question_id: uuid.UUID
    attempt_id: uuid.UUID | None = None
    notes: str | None = None
