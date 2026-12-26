"""Student AI Copilot REST & SSE Streaming Endpoints (Phase 6)."""

import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_permissions
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.copilot import AIMessage, AIQuizSession, CopilotMode
from app.models.rbac import PermissionKey
from app.models.user import User
from app.schemas.copilot import (
    AnalyzeResultRequest,
    BranchRequest,
    ChatRequest,
    ConversationCreateRequest,
    ConversationUpdateRequest,
    ExplainQuestionRequest,
    ExplainTopicRequest,
    FeedbackRequest,
    GenerateFlashcardsRequest,
    GenerateNotesRequest,
    MemoryCreateRequest,
    MemoryUpdateRequest,
    QuizAnswerRequest,
    QuizStartRequest,
    SaveNoteRequest,
)
from app.services.copilot_service import CopilotService

router = APIRouter(
    prefix="/copilot",
    tags=["AI Copilot"],
    dependencies=[Depends(require_permissions(PermissionKey.ACCESS_AI_COPILOT))],
)


def _serialize_message(m: AIMessage) -> dict:
    return {
        "id": str(m.id),
        "conversation_id": str(m.conversation_id),
        "parent_message_id": str(m.parent_message_id) if m.parent_message_id else None,
        "role": m.role,
        "content": m.content,
        "content_format": m.content_format,
        "message_status": m.message_status,
        "model_name": m.model_name,
        "input_tokens": m.input_tokens,
        "output_tokens": m.output_tokens,
        "latency_ms": m.latency_ms,
        "follow_up_suggestions": m.follow_up_suggestions or [],
        "created_at": m.created_at.isoformat(),
        "sources": [
            {
                "id": str(s.id),
                "source_document_id": str(s.source_document_id) if s.source_document_id else None,
                "document_version_id": str(s.document_version_id) if s.document_version_id else None,
                "document_chunk_id": str(s.document_chunk_id) if s.document_chunk_id else None,
                "source_title": s.source_title,
                "source_url": s.source_url,
                "source_page_number": s.source_page_number,
                "supporting_passage": s.supporting_passage,
                "source_authority": s.source_authority,
                "relevance_score": s.relevance_score,
            }
            for s in (m.sources or [])
        ],
    }


def _serialize_conv(c) -> dict:
    return {
        "id": str(c.id),
        "title": c.title,
        "conversation_type": c.conversation_type,
        "preferred_language": c.preferred_language,
        "selected_mode": c.selected_mode,
        "is_pinned": c.is_pinned,
        "is_archived": c.is_archived,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat(),
    }


@router.get("/modes")
async def get_copilot_modes(session: AsyncSession = Depends(get_db)) -> dict:
    cfg = await CopilotService(session).get_or_init_platform_settings()
    descriptions = {
        CopilotMode.AUTO.value: "Automatically selects the best tutor strategy and model",
        CopilotMode.GENERAL_ASSISTANT.value: "General knowledge, science, technology, and academic help",
        CopilotMode.TNPSC_TUTOR.value: "Verified syllabus-grounded TNPSC Group I/II/IIA/IV explanations",
        CopilotMode.EXPLAIN_SIMPLY.value: "Simple language, everyday analogies, and clear examples",
        CopilotMode.DEEP_LEARNING.value: "In-depth comparative analysis and supporting evidence",
        CopilotMode.MATHEMATICS_TUTOR.value: "Worked aptitude solutions with KaTeX & Python verification",
        CopilotMode.QUICK_REVISION.value: "Concise revision bullets, timelines, formulas, and memory hooks",
        CopilotMode.QUIZ_MODE.value: "Interactive one-question-at-a-time practice",
        CopilotMode.DOCUMENT_ASSISTANT.value: "Grounded Q&A from your uploaded PDFs and images",
        CopilotMode.EXAM_REVIEW.value: "Analyze released mock test results and incorrect answers",
    }
    return {
        "copilot_enabled": cfg.copilot_enabled,
        "modes": [
            {"id": m, "description": descriptions.get(m, m)}
            for m in (cfg.enabled_modes or [mode.value for mode in CopilotMode])
        ],
    }


@router.get("/suggestions")
async def get_copilot_suggestions(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    exam = "TNPSC Group IV"
    if user.target_examination_id:
        from app.models.examination import TargetExamination

        te = (
            await session.execute(
                select(TargetExamination).where(TargetExamination.id == user.target_examination_id)
            )
        ).scalar_one_or_none()
        if te is not None:
            exam = te.name_en
    return {
        "target_examination": exam,
        "suggestions": [
            f"Explain the Indian Constitution Fundamental Rights for {exam} in simple Tamil",
            "Teach me percentage and compound interest shortcuts with worked examples",
            f"Give me 5 {exam} practice questions on Indian National Movement",
            "Explain the differences between Lok Sabha and Rajya Sabha in a comparison table",
            "What is quantum computing and how does it differ from classical computing?",
            "Help me analyse my latest mock test mistakes",
        ],
    }


@router.get("/usage/me")
async def get_my_copilot_usage(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await CopilotService(session).get_user_usage_summary(user.id)


@router.post("/chat")
async def copilot_chat(
    body: ChatRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    res = await CopilotService(session).chat(
        user=user,
        message=body.message,
        conversation_id=body.conversation_id,
        selected_mode=body.selected_mode,
        preferred_language=body.preferred_language,
        attachment_ids=body.attachment_ids,
        attempt_id=body.attempt_id,
        parent_message_id=body.parent_message_id,
    )
    msg = res["assistant_message"]
    # Reload sources safely
    msg_full = (
        await session.execute(
            select(AIMessage).options(selectinload(AIMessage.sources)).where(AIMessage.id == msg.id)
        )
    ).scalar_one()
    return {
        "request_id": res["request_id"],
        "conversation_id": res["conversation_id"],
        "conversation_title": res["conversation_title"],
        "user_message_id": res["user_message_id"],
        "effective_mode": res["effective_mode"],
        "follow_up_suggestions": res["follow_up_suggestions"],
        "assistant_message": _serialize_message(msg_full),
    }


@router.post("/chat/stream")
async def copilot_chat_stream(
    body: ChatRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    svc = CopilotService(session)
    return StreamingResponse(
        svc.stream_chat(
            user=user,
            message=body.message,
            conversation_id=body.conversation_id,
            selected_mode=body.selected_mode,
            preferred_language=body.preferred_language,
            attachment_ids=body.attachment_ids,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/requests/{request_id}/cancel")
async def cancel_copilot_request(
    request_id: str,
    user: User = Depends(get_current_user),
) -> dict:
    cancelled = CopilotService.cancel_request(request_id, user_id=user.id)
    return {"request_id": request_id, "cancelled": cancelled}


# ---- Conversations ----
@router.get("/conversations")
async def list_conversations(
    search: str | None = Query(default=None),
    archived: bool = Query(default=False),
    pinned_only: bool = Query(default=False),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    convs = await CopilotService(session).list_conversations(
        user_id=user.id, search=search, archived=archived, pinned_only=pinned_only
    )
    return [_serialize_conv(c) for c in convs]


@router.post("/conversations", status_code=201)
async def create_conversation(
    body: ConversationCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    c = await CopilotService(session).create_conversation(
        user_id=user.id,
        title=body.title,
        conversation_type=body.conversation_type,
        preferred_language=body.preferred_language,
        selected_mode=body.selected_mode,
    )
    return _serialize_conv(c)


@router.delete("/conversations")
async def delete_all_conversations(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    count = await CopilotService(session).delete_all_conversations(user_id=user.id)
    return {"deleted_count": count}


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    svc = CopilotService(session)
    conv = await svc._get_owned_conversation(conversation_id, user.id)
    msgs = await svc.list_messages(conversation_id=conversation_id, user_id=user.id)
    return {**_serialize_conv(conv), "messages": [_serialize_message(m) for m in msgs]}


@router.patch("/conversations/{conversation_id}")
async def update_conversation(
    conversation_id: uuid.UUID,
    body: ConversationUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    c = await CopilotService(session).update_conversation(
        conversation_id=conversation_id,
        user_id=user.id,
        title=body.title,
        preferred_language=body.preferred_language,
        selected_mode=body.selected_mode,
        is_pinned=body.is_pinned,
        is_archived=body.is_archived,
    )
    return _serialize_conv(c)


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    await CopilotService(session).delete_conversation(conversation_id=conversation_id, user_id=user.id)
    return {"status": "deleted"}


@router.get("/conversations/{conversation_id}/messages")
async def get_conversation_messages(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    msgs = await CopilotService(session).list_messages(conversation_id=conversation_id, user_id=user.id)
    return [_serialize_message(m) for m in msgs]


@router.post("/conversations/{conversation_id}/archive")
async def archive_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    c = await CopilotService(session).update_conversation(
        conversation_id=conversation_id, user_id=user.id, is_archived=True
    )
    return _serialize_conv(c)


@router.post("/conversations/{conversation_id}/restore")
async def restore_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    c = await CopilotService(session).update_conversation(
        conversation_id=conversation_id, user_id=user.id, is_archived=False
    )
    return _serialize_conv(c)


@router.post("/conversations/{conversation_id}/pin")
async def toggle_pin_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    svc = CopilotService(session)
    conv = await svc._get_owned_conversation(conversation_id, user.id)
    updated = await svc.update_conversation(
        conversation_id=conversation_id, user_id=user.id, is_pinned=not conv.is_pinned
    )
    return _serialize_conv(updated)


@router.get("/conversations/{conversation_id}/export")
async def export_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await CopilotService(session).export_conversation(
        conversation_id=conversation_id, user_id=user.id
    )


# ---- Message Actions ----
@router.post("/messages/{message_id}/regenerate")
async def regenerate_message(
    message_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    res = await CopilotService(session).regenerate_message(message_id=message_id, user=user)
    msg_full = (
        await session.execute(
            select(AIMessage)
            .options(selectinload(AIMessage.sources))
            .where(AIMessage.id == res["assistant_message"].id)
        )
    ).scalar_one()
    return {**res, "assistant_message": _serialize_message(msg_full)}


@router.post("/messages/{message_id}/branch")
async def branch_message(
    message_id: uuid.UUID,
    body: BranchRequest | None = None,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    branch = await CopilotService(session).branch_conversation(
        message_id=message_id, user=user, new_prompt=body.new_prompt if body else None
    )
    return _serialize_conv(branch)


@router.post("/messages/{message_id}/feedback")
async def feedback_message(
    message_id: uuid.UUID,
    body: FeedbackRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    fb = await CopilotService(session).submit_feedback(
        message_id=message_id,
        user_id=user.id,
        feedback_type=body.feedback_type,
        feedback_category=body.feedback_category,
        feedback_comment=body.feedback_comment,
    )
    return {"id": str(fb.id), "feedback_type": fb.feedback_type}


@router.post("/messages/{message_id}/save-note")
async def save_message_note(
    message_id: uuid.UUID,
    body: SaveNoteRequest | None = None,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await CopilotService(session).save_message_as_note(
        message_id=message_id, user_id=user.id, title=body.title if body else None
    )


@router.post("/messages/{message_id}/bookmark")
async def bookmark_message(
    message_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await CopilotService(session).bookmark_message(message_id=message_id, user_id=user.id)


@router.get("/messages/{message_id}/sources")
async def get_message_sources(
    message_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    msg = (
        await session.execute(
            select(AIMessage)
            .options(selectinload(AIMessage.conversation), selectinload(AIMessage.sources))
            .where(AIMessage.id == message_id)
        )
    ).scalar_one_or_none()
    if msg is None or msg.conversation.user_id != user.id:
        raise NotFoundError("Message not found.")
    return _serialize_message(msg)["sources"]


# ---- Attachments ----
@router.post("/attachments/upload", status_code=201)
async def upload_attachment(
    file: UploadFile = File(...),
    conversation_id: uuid.UUID | None = Form(default=None),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    content = await file.read()
    att = await CopilotService(session).upload_attachment(
        user_id=user.id,
        filename=file.filename or "upload.txt",
        content_bytes=content,
        mime_type=file.content_type or "application/octet-stream",
        conversation_id=conversation_id,
    )
    return {
        "id": str(att.id),
        "original_filename": att.original_filename,
        "mime_type": att.mime_type,
        "file_size": att.file_size,
        "processing_status": att.processing_status,
        "extracted_summary": att.extracted_summary,
    }


@router.get("/attachments/{attachment_id}")
async def get_attachment(
    attachment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    att = await CopilotService(session).get_attachment(attachment_id=attachment_id, user_id=user.id)
    return {
        "id": str(att.id),
        "original_filename": att.original_filename,
        "mime_type": att.mime_type,
        "file_size": att.file_size,
        "processing_status": att.processing_status,
        "chunks": [{"index": c.chunk_index, "content": c.content} for c in att.chunks],
    }


@router.delete("/attachments/{attachment_id}")
async def delete_attachment(
    attachment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    await CopilotService(session).delete_attachment(attachment_id=attachment_id, user_id=user.id)
    return {"status": "deleted"}


# ---- Student Memory ----
@router.get("/memory")
async def list_memory(
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db)
) -> list[dict]:
    items = await CopilotService(session).list_memory(user_id=user.id)
    return [
        {
            "id": str(m.id),
            "memory_type": m.memory_type,
            "memory_value": m.memory_value,
            "is_enabled": m.is_enabled,
            "updated_at": m.updated_at.isoformat(),
        }
        for m in items
    ]


@router.post("/memory", status_code=201)
async def create_memory(
    body: MemoryCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    m = await CopilotService(session).create_memory(
        user_id=user.id,
        memory_type=body.memory_type,
        memory_value=body.memory_value,
        is_enabled=body.is_enabled,
    )
    return {"id": str(m.id), "memory_type": m.memory_type, "memory_value": m.memory_value, "is_enabled": m.is_enabled}


@router.patch("/memory/{memory_id}")
async def update_memory(
    memory_id: uuid.UUID,
    body: MemoryUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    m = await CopilotService(session).update_memory(
        memory_id=memory_id,
        user_id=user.id,
        memory_value=body.memory_value,
        is_enabled=body.is_enabled,
    )
    return {"id": str(m.id), "memory_type": m.memory_type, "memory_value": m.memory_value, "is_enabled": m.is_enabled}


@router.delete("/memory/{memory_id}")
async def delete_memory(
    memory_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    await CopilotService(session).delete_memory(memory_id=memory_id, user_id=user.id)
    return {"status": "deleted"}


# ---- Learning Assistance & Interactive Quiz ----
@router.post("/explain-topic")
async def explain_topic(
    body: ExplainTopicRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    res = await CopilotService(session).chat(
        user=user,
        message=f"Explain the topic: {body.topic}",
        selected_mode=body.mode,
        preferred_language=body.language,
    )
    return {"conversation_id": res["conversation_id"], "content": res["assistant_message"].content}


@router.post("/explain-question")
async def explain_question(
    body: ExplainQuestionRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    res = await CopilotService(session).chat(
        user=user,
        message=f"Explain this question and its correct reasoning:\n{body.question_text}",
        selected_mode=CopilotMode.TNPSC_TUTOR.value,
        preferred_language=body.language,
    )
    return {"conversation_id": res["conversation_id"], "content": res["assistant_message"].content}


@router.post("/analyze-result")
async def analyze_result(
    body: AnalyzeResultRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await CopilotService(session).analyze_mock_result(
        user=user, result_id=body.result_id, focus_question=body.focus_question
    )


@router.post("/generate-notes")
async def generate_notes(
    body: GenerateNotesRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    res = await CopilotService(session).chat(
        user=user,
        message=f"Create structured personal revision notes on: {body.topic}",
        selected_mode=body.style,
        preferred_language=body.language,
    )
    return {"conversation_id": res["conversation_id"], "content": res["assistant_message"].content}


@router.post("/generate-flashcards")
async def generate_flashcards(
    body: GenerateFlashcardsRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    res = await CopilotService(session).chat(
        user=user,
        message=f"Generate {body.count} concise Q&A flashcards for personal revision on: {body.topic}",
        selected_mode=CopilotMode.QUICK_REVISION.value,
        preferred_language=body.language,
    )
    return {"conversation_id": res["conversation_id"], "content": res["assistant_message"].content}


@router.post("/quiz/start", status_code=201)
async def start_quiz(
    body: QuizStartRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    qz = await CopilotService(session).start_quiz(
        user=user,
        exam_category_id=body.exam_category_id,
        subject_id=body.subject_id,
        topic_id=body.topic_id,
        difficulty_level=body.difficulty_level,
        language=body.language,
        total_questions=body.total_questions,
    )
    first_q = (qz.questions_payload or [None])[0]
    return {
        "quiz_id": str(qz.id),
        "total_questions": qz.total_questions,
        "status": qz.status,
        "current_question": {
            "index": 0,
            "source": first_q["source"],
            "question_text": first_q["question_text"],
            "options": first_q["options"],
        }
        if first_q
        else None,
    }


@router.post("/quiz/{quiz_id}/answer")
async def answer_quiz(
    quiz_id: uuid.UUID,
    body: QuizAnswerRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await CopilotService(session).answer_quiz(
        quiz_id=quiz_id,
        user=user,
        user_answer=body.user_answer,
        request_hint=body.request_hint,
    )


@router.get("/quiz/{quiz_id}/summary")
async def get_quiz_summary(
    quiz_id: uuid.UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    qz = (
        await session.execute(
            select(AIQuizSession)
            .options(selectinload(AIQuizSession.responses))
            .where(AIQuizSession.id == quiz_id, AIQuizSession.user_id == user.id)
        )
    ).scalar_one_or_none()
    if qz is None:
        raise NotFoundError("Quiz session not found.")
    return {
        "quiz_id": str(qz.id),
        "status": qz.status,
        "practice_score": qz.practice_score,
        "completed_questions": qz.completed_questions,
        "total_questions": qz.total_questions,
        "responses": [
            {
                "question_reference": r.question_reference,
                "user_answer": r.user_answer,
                "evaluation_status": r.evaluation_status,
                "explanation": r.explanation,
            }
            for r in qz.responses
        ],
    }


from pydantic import BaseModel as _CoachBaseModel
from app.services.learning_coach_service import LearningCoachService as _LearningCoachService


class _LearningCoachRequest(_CoachBaseModel):
    query: str
    language: str = "en"


class _StudyPlanPreviewRequest(_CoachBaseModel):
    plan_type: str = "WEEKLY"
    duration_days: int | None = None
    daily_available_minutes: int | None = None
    title: str | None = None


class _ReplanningPreviewRequest(_CoachBaseModel):
    plan_id: uuid.UUID
    reason: str = "Missed task recovery and schedule rebalance"


@router.post(
    "/learning-coach",
    dependencies=[Depends(require_permissions(PermissionKey.ACCESS_AI_COPILOT))],
)
async def copilot_learning_coach(
    payload: _LearningCoachRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await _LearningCoachService(session).coach(
        student_id=user.id, query=payload.query, language=payload.language
    )


@router.post(
    "/study-plan-preview",
    dependencies=[Depends(require_permissions(PermissionKey.ACCESS_AI_COPILOT))],
)
async def copilot_study_plan_preview(
    payload: _StudyPlanPreviewRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await _LearningCoachService(session).preview_study_plan(
        student_id=user.id, data=payload.model_dump()
    )


@router.post(
    "/replanning-preview",
    dependencies=[Depends(require_permissions(PermissionKey.ACCESS_AI_COPILOT))],
)
async def copilot_replanning_preview(
    payload: _ReplanningPreviewRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    return await _LearningCoachService(session).preview_replanning(
        student_id=user.id, plan_id=payload.plan_id, reason=payload.reason
    )
