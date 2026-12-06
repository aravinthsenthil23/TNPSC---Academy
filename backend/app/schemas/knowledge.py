"""Pydantic schemas for Phase 3 Examination Catalog, Syllabus, Ingestion, and RAG Search."""

from datetime import date, datetime
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, Field


# --- Examination Catalog & Posts ---
class ExamPostRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exam_category_id: uuid.UUID
    post_name_en: str
    post_name_ta: str
    notification_reference: str | None = None
    description: str | None = None
    created_at: datetime


class ExamPostCreate(BaseModel):
    post_name_en: str = Field(min_length=2, max_length=200)
    post_name_ta: str = Field(min_length=2, max_length=200)
    notification_reference: str | None = None
    description: str | None = None


class ExamCategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name_en: str
    name_ta: str
    classification: str
    description_en: str | None = None
    description_ta: str | None = None
    applicable_posts_summary: str | None = None
    eligibility_summary: str | None = None
    educational_qualification: str | None = None
    age_criteria: str | None = None
    official_source_url: str | None = None
    status: str
    last_verified_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    posts: list[ExamPostRead] = Field(default_factory=list)


class ExamCategoryCreate(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    name_en: str = Field(min_length=2, max_length=200)
    name_ta: str = Field(min_length=2, max_length=200)
    classification: str = Field(min_length=2, max_length=120)
    description_en: str | None = None
    description_ta: str | None = None
    applicable_posts_summary: str | None = None
    eligibility_summary: str | None = None
    educational_qualification: str | None = None
    age_criteria: str | None = None
    official_source_url: str | None = None
    status: str = "DRAFT"


class ExamCategoryUpdate(BaseModel):
    name_en: str | None = None
    name_ta: str | None = None
    classification: str | None = None
    description_en: str | None = None
    description_ta: str | None = None
    applicable_posts_summary: str | None = None
    eligibility_summary: str | None = None
    educational_qualification: str | None = None
    age_criteria: str | None = None
    official_source_url: str | None = None
    status: str | None = None


# --- Syllabus Hierarchy & Patterns ---
class SubtopicRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    topic_id: uuid.UUID
    title_en: str
    title_ta: str
    description_en: str | None = None
    description_ta: str | None = None
    display_order: int
    original_language: str
    translation_status: str
    translation_source: str
    translation_verified: bool


class SubtopicCreate(BaseModel):
    title_en: str = Field(min_length=2, max_length=300)
    title_ta: str = Field(min_length=2, max_length=300)
    description_en: str | None = None
    description_ta: str | None = None
    display_order: int = 1


class TopicRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    unit_id: uuid.UUID
    title_en: str
    title_ta: str
    description_en: str | None = None
    description_ta: str | None = None
    display_order: int
    original_language: str
    translation_status: str
    translation_source: str
    translation_verified: bool
    subtopics: list[SubtopicRead] = Field(default_factory=list)


class TopicCreate(BaseModel):
    title_en: str = Field(min_length=2, max_length=300)
    title_ta: str = Field(min_length=2, max_length=300)
    description_en: str | None = None
    description_ta: str | None = None
    display_order: int = 1


class UnitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject_id: uuid.UUID
    unit_number: int
    title_en: str
    title_ta: str
    description_en: str | None = None
    description_ta: str | None = None
    topics: list[TopicRead] = Field(default_factory=list)


class UnitCreate(BaseModel):
    unit_number: int = Field(ge=1)
    title_en: str = Field(min_length=2, max_length=250)
    title_ta: str = Field(min_length=2, max_length=250)
    description_en: str | None = None
    description_ta: str | None = None


class SubjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject_code: str
    name_en: str
    name_ta: str
    description_en: str | None = None
    description_ta: str | None = None
    status: str
    units: list[UnitRead] = Field(default_factory=list)


class SubjectCreate(BaseModel):
    subject_code: str = Field(min_length=2, max_length=60)
    name_en: str = Field(min_length=2, max_length=200)
    name_ta: str = Field(min_length=2, max_length=200)
    description_en: str | None = None
    description_ta: str | None = None


class ExamPaperRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exam_stage_id: uuid.UUID
    paper_code: str
    paper_name_en: str
    paper_name_ta: str
    paper_type: str
    question_count: int | None = None
    total_marks: int | None = None
    duration_minutes: int | None = None
    qualifying_marks: int | None = None
    category_qualifying_rules: dict[str, Any] | None = None
    negative_marking_rules: dict[str, Any] | None = None
    merit_ranking_rules: str | None = None
    is_eligibility_paper: bool
    evaluation_conditions: dict[str, Any] | None = None
    examination_standard: str | None = None
    examination_rules: str | None = None
    language_options: list[str] | None = None
    source_reference: str | None = None


class ExamPaperCreate(BaseModel):
    paper_code: str = Field(min_length=2, max_length=50)
    paper_name_en: str = Field(min_length=2, max_length=200)
    paper_name_ta: str = Field(min_length=2, max_length=200)
    paper_type: str = "OBJECTIVE"
    question_count: int | None = None
    total_marks: int | None = None
    duration_minutes: int | None = None
    qualifying_marks: int | None = None
    category_qualifying_rules: dict[str, Any] | None = None
    negative_marking_rules: dict[str, Any] | None = None
    merit_ranking_rules: str | None = None
    is_eligibility_paper: bool = False
    evaluation_conditions: dict[str, Any] | None = None
    examination_standard: str | None = None
    examination_rules: str | None = None
    language_options: list[str] | None = None
    source_reference: str | None = None


class ExamStageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    syllabus_version_id: uuid.UUID
    stage_type: str
    name_en: str
    name_ta: str
    stage_order: int
    description: str | None = None
    papers: list[ExamPaperRead] = Field(default_factory=list)


class ExamStageCreate(BaseModel):
    stage_type: str = "PRELIMINARY"
    name_en: str = Field(min_length=2, max_length=150)
    name_ta: str = Field(min_length=2, max_length=150)
    stage_order: int = 1
    description: str | None = None


class SyllabusMappingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    syllabus_version_id: uuid.UUID
    exam_paper_id: uuid.UUID | None = None
    subject_id: uuid.UUID
    unit_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    subtopic_id: uuid.UUID | None = None
    indicative_question_count: int | None = None
    is_mandatory_rule: bool
    coverage_notes_en: str | None = None
    coverage_notes_ta: str | None = None
    snapshot_title_en: str | None = None
    snapshot_title_ta: str | None = None
    source_document_id: uuid.UUID | None = None
    source_page_number: int | None = None
    display_order: int


class SyllabusMappingCreate(BaseModel):
    exam_paper_id: uuid.UUID | None = None
    subject_id: uuid.UUID
    unit_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    subtopic_id: uuid.UUID | None = None
    indicative_question_count: int | None = None
    is_mandatory_rule: bool = False
    coverage_notes_en: str | None = None
    coverage_notes_ta: str | None = None
    snapshot_title_en: str | None = None
    snapshot_title_ta: str | None = None
    source_document_id: uuid.UUID | None = None
    source_page_number: int | None = None
    display_order: int = 1


class SyllabusVersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exam_category_id: uuid.UUID
    version_number: str
    title_en: str
    title_ta: str
    notification_reference: str | None = None
    official_publication_date: date | None = None
    effective_date: date | None = None
    applicable_year: int | None = None
    source_url: str | None = None
    verification_status: str
    status: str
    published_at: datetime | None = None
    created_at: datetime


class SyllabusVersionCreate(BaseModel):
    exam_category_id: uuid.UUID
    version_number: str = Field(min_length=1, max_length=40)
    title_en: str = Field(min_length=2, max_length=250)
    title_ta: str = Field(min_length=2, max_length=250)
    notification_reference: str | None = None
    official_publication_date: date | None = None
    effective_date: date | None = None
    applicable_year: int | None = None
    source_document_id: uuid.UUID | None = None
    source_url: str | None = None
    supersedes_version_id: uuid.UUID | None = None


class SyllabusVersionUpdate(BaseModel):
    title_en: str | None = None
    title_ta: str | None = None
    notification_reference: str | None = None
    effective_date: date | None = None
    applicable_year: int | None = None
    source_url: str | None = None
    status: str | None = None


# --- Knowledge Sources, Documents, Ingestion Jobs & Search ---
class KnowledgeSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source_name: str
    source_url: str
    allowed_domain: str
    source_authority: str
    synchronization_enabled: bool
    synchronization_schedule: str | None = None
    last_synced_at: datetime | None = None
    last_sync_summary: dict[str, Any] | None = None
    status: str


class KnowledgeSourceCreate(BaseModel):
    source_name: str = Field(min_length=2, max_length=200)
    source_url: str = Field(min_length=8)
    allowed_domain: str = Field(min_length=3, max_length=255)
    source_authority: str = "OFFICIAL_TNPSC"
    synchronization_enabled: bool = True
    synchronization_schedule: str | None = None


class KnowledgeSourceUpdate(BaseModel):
    source_name: str | None = None
    synchronization_enabled: bool | None = None
    synchronization_schedule: str | None = None
    status: str | None = None


class SourceDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source_id: uuid.UUID | None = None
    exam_category_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    title: str
    title_ta: str | None = None
    description: str | None = None
    document_type: str
    original_language: str
    source_authority: str
    source_url: str | None = None
    notification_number: str | None = None
    publication_date: date | None = None
    examination_year: int | None = None
    file_size: int
    mime_type: str
    checksum: str
    processing_status: str
    verification_status: str
    publication_status: str
    translation_status: str
    translation_source: str
    ocr_avg_confidence: float | None = None
    ai_structured_data: dict[str, Any] | None = None
    ai_classification_uncertain: bool
    review_notes: str | None = None
    created_at: datetime
    updated_at: datetime


class SourceDocumentUpdate(BaseModel):
    title: str | None = None
    title_ta: str | None = None
    description: str | None = None
    document_type: str | None = None
    exam_category_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    original_language: str | None = None
    examination_year: int | None = None
    notification_number: str | None = None
    review_notes: str | None = None
    ai_structured_data: dict[str, Any] | None = None


class ImportUrlRequest(BaseModel):
    url: str = Field(min_length=8)
    title: str = Field(min_length=2, max_length=300)
    document_type: str = "OFFICIAL_SYLLABUS"
    exam_category_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    examination_year: int | None = None
    notification_number: str | None = None
    process_immediately: bool = True


class DocumentReviewRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)


class DocumentPageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    page_number: int
    extracted_text: str
    extraction_method: str
    ocr_confidence: float | None = None
    low_confidence_flag: bool
    has_tables: bool
    has_images: bool
    extraction_status: str


class DocumentChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    chunk_index: int
    content: str
    start_page: int | None = None
    end_page: int | None = None
    section_title: str | None = None
    language: str
    token_count: int
    content_checksum: str


class IngestionJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_version_id: uuid.UUID
    job_type: str
    status: str
    progress_percentage: int
    current_step: str
    total_pages: int
    processed_pages: int
    generated_chunks: int
    generated_embeddings: int
    retry_count: int
    cancel_requested: bool
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    language: str | None = None
    exam_category_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    document_type: str | None = None
    examination_year: int | None = None
    source_authority: str | None = None
    top_k: int | None = Field(default=8, ge=1, le=25)
    mode: str = "hybrid"
    include_unpublished: bool = False
    generate_grounded_answer: bool = False


class RagEvalCaseCreate(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    language: str = "en"
    expected_document_id: uuid.UUID | None = None
    expected_topic_id: uuid.UUID | None = None
    expected_keywords: list[str] = Field(default_factory=list)
