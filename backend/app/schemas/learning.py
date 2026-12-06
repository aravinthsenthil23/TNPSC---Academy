"""Pydantic schemas for Phase 4 Digital Learning Library, PYQ Archive & Student Workspaces."""

from datetime import date, datetime
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, Field


# --- Categories & Study Materials ---
class LearningCategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name_en: str
    name_ta: str
    description_en: str | None = None
    description_ta: str | None = None
    default_sections: list[str] | None = None
    is_system_default: bool
    is_active: bool
    display_order: int


class LearningCategoryCreate(BaseModel):
    code: str = Field(min_length=2, max_length=60)
    name_en: str = Field(min_length=2, max_length=150)
    name_ta: str = Field(min_length=2, max_length=150)
    description_en: str | None = None
    default_sections: list[str] | None = None
    display_order: int = 20


class StudyMaterialSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source_document_id: uuid.UUID | None = None
    document_version_id: uuid.UUID | None = None
    document_chunk_id: uuid.UUID | None = None
    source_page_number: int | None = None
    source_url: str | None = None
    citation_label: str | None = None


class StudyMaterialVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    study_material_id: uuid.UUID
    version_number: int
    content_en: str | None = None
    content_ta: str | None = None
    structured_sections: dict[str, Any] | None = None
    content_format: str
    generation_method: str
    generation_mode: str | None = None
    ai_model: str | None = None
    ai_metadata: dict[str, Any] | None = None
    insufficient_source_flag: bool
    coverage_verified: bool
    review_status: str
    review_notes: str | None = None
    published_at: datetime | None = None
    supersedes_version_id: uuid.UUID | None = None
    change_description: str | None = None
    created_at: datetime
    sources: list[StudyMaterialSourceRead] = Field(default_factory=list)


class StudyMaterialSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title_en: str
    title_ta: str | None = None
    subject_id: uuid.UUID
    unit_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    subtopic_id: uuid.UUID | None = None
    content_type: str
    difficulty_level: str
    language: str
    publication_status: str
    is_downloadable: bool
    current_published_version_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class StudyMaterialDetailRead(StudyMaterialSummaryRead):
    versions: list[StudyMaterialVersionRead] = Field(default_factory=list)


class StudyMaterialCreate(BaseModel):
    title_en: str = Field(min_length=2, max_length=300)
    title_ta: str | None = Field(default=None, max_length=300)
    subject_id: uuid.UUID
    unit_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    subtopic_id: uuid.UUID | None = None
    content_type: str = "DETAILED_NOTES"
    difficulty_level: str = "STANDARD"
    language: str = "en"
    content_en: str | None = None
    content_ta: str | None = None
    structured_sections: dict[str, Any] | None = None
    syllabus_version_id: uuid.UUID | None = None
    exam_paper_id: uuid.UUID | None = None
    is_downloadable: bool = False


class StudyMaterialUpdate(BaseModel):
    title_en: str | None = None
    title_ta: str | None = None
    content_type: str | None = None
    difficulty_level: str | None = None
    language: str | None = None
    content_en: str | None = None
    content_ta: str | None = None
    structured_sections: dict[str, Any] | None = None
    change_description: str | None = None
    is_downloadable: bool | None = None


class StudyMaterialGenerateRequest(BaseModel):
    mode: str = "STANDARD"
    language: str = "en"
    difficulty_level: str = "STANDARD"
    preferred_length: str = "MEDIUM"
    exam_category_id: uuid.UUID | None = None


class MaterialWorkflowActionRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)
    coverage_verified: bool | None = None


class MaterialRestoreRequest(BaseModel):
    version_id: uuid.UUID
    change_description: str | None = Field(default=None, max_length=400)


# --- Previous Year Papers, Questions & Answer Keys ---
class PYQOptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    option_label: str
    option_text_en: str | None = None
    option_text_ta: str | None = None
    option_order: int


class QuestionExplanationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_id: uuid.UUID
    answer_key_id: uuid.UUID | None = None
    version_number: int
    explanation_en: str | None = None
    explanation_ta: str | None = None
    structured_explanation: dict[str, Any] | None = None
    is_official_model_answer: bool
    contradicts_official_key: bool
    generation_method: str
    ai_model: str | None = None
    verification_status: str
    publication_status: str
    created_at: datetime


class PYQQuestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    previous_year_paper_id: uuid.UUID
    original_question_number: int
    question_type: str
    question_text_en: str | None = None
    question_text_ta: str | None = None
    original_language: str
    associated_formula: str | None = None
    associated_table: dict[str, Any] | None = None
    source_page_number: int | None = None
    subject_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    difficulty_level: str
    marks: float | None = None
    needs_review_flag: bool
    verification_status: str
    options: list[PYQOptionRead] = Field(default_factory=list)


class OfficialAnswerKeyItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_id: uuid.UUID
    accepted_options: list[str]
    is_cancelled: bool
    scoring_instructions: str | None = None


class OfficialAnswerKeyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    previous_year_paper_id: uuid.UUID
    answer_key_type: str
    version_number: int
    paper_code_reference: str | None = None
    examination_date: date | None = None
    source_url: str | None = None
    publication_date: date | None = None
    scoring_instructions: str | None = None
    verification_status: str
    created_at: datetime
    items: list[OfficialAnswerKeyItemRead] = Field(default_factory=list)


class PreviousYearPaperRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exam_category_id: uuid.UUID
    exam_stage_id: uuid.UUID | None = None
    exam_paper_id: uuid.UUID | None = None
    syllabus_version_id: uuid.UUID | None = None
    title: str
    title_ta: str | None = None
    examination_year: int | None = None
    examination_date: date | None = None
    notification_number: str | None = None
    paper_code: str | None = None
    paper_type: str
    language: str
    question_count: int | None = None
    total_marks: int | None = None
    duration_minutes: int | None = None
    source_document_id: uuid.UUID | None = None
    source_url: str | None = None
    source_authority: str
    validation_report: dict[str, Any] | None = None
    verification_status: str
    publication_status: str
    published_at: datetime | None = None
    created_at: datetime


class PYQPaperImportRequest(BaseModel):
    exam_category_id: uuid.UUID
    exam_stage_id: uuid.UUID | None = None
    exam_paper_id: uuid.UUID | None = None
    syllabus_version_id: uuid.UUID | None = None
    title: str = Field(min_length=2, max_length=300)
    title_ta: str | None = None
    examination_year: int | None = None
    examination_date: date | None = None
    notification_number: str | None = None
    paper_code: str | None = None
    paper_type: str = "OBJECTIVE"
    language: str = "both"
    question_count: int | None = None
    total_marks: int | None = None
    duration_minutes: int | None = None
    source_url: str | None = None
    source_document_id: uuid.UUID | None = None


class PYQPaperUpdateRequest(BaseModel):
    title: str | None = None
    title_ta: str | None = None
    examination_year: int | None = None
    paper_code: str | None = None
    question_count: int | None = None
    total_marks: int | None = None
    duration_minutes: int | None = None


class PYQManualQuestionCreate(BaseModel):
    original_question_number: int = Field(ge=1, le=500)
    question_type: str = "MCQ"
    question_text_en: str | None = None
    question_text_ta: str | None = None
    subject_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    marks: float | None = None
    options: list[dict[str, str | None]] = Field(default_factory=list)


class AnswerKeyItemInput(BaseModel):
    question_number: int = Field(ge=1)
    accepted_options: list[str] = Field(default_factory=list)
    is_cancelled: bool = False
    scoring_instructions: str | None = None


class OfficialAnswerKeyCreateRequest(BaseModel):
    answer_key_type: str = "TENTATIVE_OFFICIAL"
    paper_code_reference: str | None = None
    source_url: str | None = None
    publication_date: date | None = None
    scoring_instructions: str | None = None
    items: list[AnswerKeyItemInput] = Field(default_factory=list)


class GenerateExplanationsRequest(BaseModel):
    question_ids: list[uuid.UUID] | None = None


# --- Flashcards, Notes, Bookmarks, Highlights, Progress, Feedback & Bulk AI ---
class FlashcardRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    deck_id: uuid.UUID
    question_en: str
    question_ta: str | None = None
    answer_en: str
    answer_ta: str | None = None
    explanation: str | None = None
    difficulty: str
    source_reference: str | None = None
    verification_status: str


class FlashcardDeckRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    title_ta: str | None = None
    category: str
    exam_category_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    language: str
    publication_status: str
    verification_status: str
    created_at: datetime
    cards: list[FlashcardRead] = Field(default_factory=list)


class FlashcardDeckCreate(BaseModel):
    title: str = Field(min_length=2, max_length=250)
    title_ta: str | None = None
    category: str = "DEFINITIONS"
    exam_category_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    language: str = "both"
    cards: list[dict[str, Any]] = Field(default_factory=list)


class FlashcardReviewRequest(BaseModel):
    review_result: str = Field(pattern="^(KNOWN|NEEDS_REVISION)$")


class BookmarkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    resource_type: str
    resource_id: str
    title_snapshot: str | None = None
    metadata_json: dict[str, Any] | None = None
    created_at: datetime


class BookmarkCreate(BaseModel):
    resource_type: str = Field(min_length=2, max_length=48)
    resource_id: str = Field(min_length=1, max_length=120)
    title_snapshot: str | None = Field(default=None, max_length=300)
    metadata_json: dict[str, Any] | None = None


class PersonalNoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    resource_type: str | None = None
    resource_id: str | None = None
    topic_id: uuid.UUID | None = None
    collection_name: str
    title: str
    content: str
    selected_excerpt: str | None = None
    tags: list[str] | None = None
    is_pinned: bool
    created_at: datetime
    updated_at: datetime


class PersonalNoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=250)
    content: str = Field(min_length=1)
    collection_name: str = "General"
    topic_id: uuid.UUID | None = None
    resource_type: str | None = None
    resource_id: str | None = None
    selected_excerpt: str | None = None
    tags: list[str] = Field(default_factory=list)
    is_pinned: bool = False


class PersonalNoteUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    collection_name: str | None = None
    tags: list[str] | None = None
    is_pinned: bool | None = None


class HighlightRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    study_material_version_id: uuid.UUID
    selected_text: str
    anchor_metadata: dict[str, Any] | None = None
    highlight_color: str
    annotation: str | None = None
    anchor_valid: bool
    created_at: datetime


class HighlightCreate(BaseModel):
    study_material_version_id: uuid.UUID
    selected_text: str = Field(min_length=1, max_length=2000)
    anchor_metadata: dict[str, Any] | None = None
    highlight_color: str = "yellow"
    annotation: str | None = None


class HighlightUpdate(BaseModel):
    highlight_color: str | None = None
    annotation: str | None = None


class ReadingProgressRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    resource_type: str
    resource_id: str
    last_position: dict[str, Any] | None = None
    progress_status: str
    active_reading_seconds: int
    last_accessed_at: datetime
    completed_at: datetime | None = None


class ReadingProgressUpsert(BaseModel):
    resource_type: str = Field(min_length=2, max_length=48)
    resource_id: str = Field(min_length=1, max_length=120)
    last_position: dict[str, Any] | None = None
    active_seconds_delta: int = Field(default=0, ge=0, le=600)


class LearningSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=300)
    exam_category_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    content_type: str | None = None
    year: int | None = None
    language: str | None = None


class ContentFeedbackRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID
    resource_type: str
    resource_id: str
    resource_version: int | None = None
    feedback_category: str
    description: str
    supporting_reference: str | None = None
    resolution_status: str
    resolution_notes: str | None = None
    resolution_history: list[dict[str, Any]] | None = None
    created_at: datetime
    resolved_at: datetime | None = None


class ContentFeedbackCreate(BaseModel):
    resource_type: str = Field(min_length=2, max_length=48)
    resource_id: str = Field(min_length=1, max_length=120)
    resource_version: int | None = None
    feedback_category: str = Field(min_length=2, max_length=60)
    description: str = Field(min_length=5, max_length=2000)
    supporting_reference: str | None = None


class ContentFeedbackResolve(BaseModel):
    resolution_status: str = Field(pattern="^(UNDER_REVIEW|RESOLVED|REJECTED|DUPLICATE)$")
    resolution_notes: str = Field(min_length=3, max_length=1000)


class BulkGenerationJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    generation_type: str
    generation_configuration: dict[str, Any]
    total_items: int
    completed_items: int
    failed_items: int
    skipped_duplicates: int
    cancel_requested: bool
    status: str
    token_usage: int
    estimated_cost: float
    results_summary: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None


class BulkGenerationJobCreate(BaseModel):
    generation_type: str = "STUDY_NOTES_BATCH"
    topic_ids: list[uuid.UUID] = Field(min_length=1)
    content_type: str = "DETAILED_NOTES"
    mode: str = "STANDARD"
    language: str = "en"
    difficulty_level: str = "STANDARD"
    preferred_length: str = "MEDIUM"
    exam_category_id: uuid.UUID | None = None

