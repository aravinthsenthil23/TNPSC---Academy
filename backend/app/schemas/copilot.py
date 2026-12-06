"""Pydantic schemas for Phase 6 AI Copilot & Admin AI Management."""

from datetime import datetime
import uuid

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=12000)
    conversation_id: uuid.UUID | None = None
    selected_mode: str = "AUTO"
    preferred_language: str | None = None
    attachment_ids: list[uuid.UUID] = Field(default_factory=list)
    attempt_id: uuid.UUID | None = None
    parent_message_id: uuid.UUID | None = None


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New Conversation", max_length=255)
    conversation_type: str = "GENERAL"
    preferred_language: str = "en"
    selected_mode: str = "AUTO"


class ConversationUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    preferred_language: str | None = None
    selected_mode: str | None = None
    is_pinned: bool | None = None
    is_archived: bool | None = None


class BranchRequest(BaseModel):
    new_prompt: str | None = Field(default=None, max_length=12000)


class FeedbackRequest(BaseModel):
    feedback_type: str = Field(..., pattern="^(HELPFUL|UNHELPFUL|REPORT_ISSUE)$")
    feedback_category: str | None = None
    feedback_comment: str | None = Field(default=None, max_length=2000)


class SaveNoteRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)


class MemoryCreateRequest(BaseModel):
    memory_type: str = Field(..., max_length=48)
    memory_value: str = Field(..., min_length=1, max_length=1000)
    is_enabled: bool = True


class MemoryUpdateRequest(BaseModel):
    memory_value: str | None = Field(default=None, max_length=1000)
    is_enabled: bool | None = None


class ExplainTopicRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=500)
    language: str = "en"
    mode: str = "TNPSC_TUTOR"


class ExplainQuestionRequest(BaseModel):
    question_text: str = Field(..., min_length=5, max_length=4000)
    language: str = "en"


class AnalyzeResultRequest(BaseModel):
    result_id: uuid.UUID
    focus_question: str | None = Field(default=None, max_length=1000)


class GenerateNotesRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=500)
    language: str = "en"
    style: str = "QUICK_REVISION"


class GenerateFlashcardsRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=500)
    count: int = Field(default=5, ge=1, le=15)
    language: str = "en"


class QuizStartRequest(BaseModel):
    exam_category_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    difficulty_level: str = "MEDIUM"
    language: str = "en"
    total_questions: int = Field(default=5, ge=1, le=15)


class QuizAnswerRequest(BaseModel):
    user_answer: str = Field(default="", max_length=2000)
    request_hint: bool = False


class AdminAISettingsUpdateRequest(BaseModel):
    copilot_enabled: bool | None = None
    enabled_modes: list[str] | None = None
    default_model: str | None = None
    reasoning_model: str | None = None
    daily_request_limit: int | None = Field(default=None, ge=1, le=5000)
    monthly_request_limit: int | None = Field(default=None, ge=1, le=100000)
    global_monthly_token_budget: int | None = Field(default=None, ge=1000)
    max_upload_size_mb: int | None = Field(default=None, ge=1, le=50)
    allowed_file_types: list[str] | None = None
    search_grounding_enabled: bool | None = None
    retention_days: int | None = Field(default=None, ge=7, le=1825)
    fallback_enabled: bool | None = None
    feedback_enabled: bool | None = None


class AdminPromptCreateRequest(BaseModel):
    prompt_key: str = Field(..., min_length=2, max_length=80)
    prompt_name: str = Field(..., min_length=2, max_length=200)
    prompt_content: str = Field(..., min_length=5, max_length=16000)
    description: str | None = None
    activate: bool = False


class AdminPromptTestRequest(BaseModel):
    test_input: str = Field(..., min_length=2, max_length=2000)
    version_id: uuid.UUID | None = None


class AdminPromptActivateRequest(BaseModel):
    version_id: uuid.UUID


class MessageSourceOut(BaseModel):
    id: uuid.UUID | None = None
    source_document_id: uuid.UUID | None = None
    document_version_id: uuid.UUID | None = None
    document_chunk_id: uuid.UUID | None = None
    source_title: str
    source_url: str | None = None
    source_page_number: int | None = None
    supporting_passage: str | None = None
    source_authority: str | None = None
    relevance_score: float | None = None


class AIMessageOut(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    parent_message_id: uuid.UUID | None = None
    role: str
    content: str
    content_format: str
    message_status: str
    model_name: str | None = None
    input_tokens: int
    output_tokens: int
    latency_ms: float
    follow_up_suggestions: list[str] | None = None
    created_at: datetime
    sources: list[MessageSourceOut] = Field(default_factory=list)
