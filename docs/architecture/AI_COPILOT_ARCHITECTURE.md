# TNPSC AI Academy — AI Copilot Architecture (Phase 6)

## 1. Overview
The Phase 6 AI Copilot is a centralized, single-orchestrator conversational intelligence and tutoring platform built on FastAPI, PostgreSQL + `pgvector`, Google Gemini (`google-genai` SDK), Redis/Celery, MinIO, and React/TypeScript.

## 2. Centralized Orchestration Pipeline (`CopilotService`)
Located in `backend/app/services/copilot_service.py`, every Copilot request passes through a deterministic 17-step pipeline:
1. **Authentication & RBAC:** Enforces `PermissionKey.ACCESS_AI_COPILOT` (`APPROVED` + `is_email_verified=True`).
2. **Active Exam Restriction Guard:** `check_active_exam_restriction` blocks Copilot (`403 Forbidden`) whenever the student has an active `IN_PROGRESS` formal `ExamAttempt` (`expires_at > now`).
3. **Quota Reservation:** `check_and_reserve_quota` validates global `AIPlatformSetting` (`copilot_enabled`, `global_monthly_token_budget`) and per-user `AIUsageLimit` (`daily_request_limit`, `monthly_request_limit`, `daily_token_limit`).
4. **Language Detection:** `_detect_preferred_language` supports English (`en`), Tamil Unicode (`ta`), Tanglish/mixed (`both`), and explicit user selection.
5. **Deterministic Intent & Strategy Routing:** `route_request` resolves `AUTO` or explicit modes (`GENERAL_ASSISTANT`, `TNPSC_TUTOR`, `EXPLAIN_SIMPLY`, `DEEP_LEARNING`, `MATHEMATICS_TUTOR`, `QUICK_REVISION`, `QUIZ_MODE`, `DOCUMENT_ASSISTANT`, `EXAM_REVIEW`) into `(effective_mode, intent, strategy, complexity, use_rag, use_search)`.
6. **Bounded Context Assembly:** `_build_bounded_context` combines the latest `AIConversationSummary`, recent `AIMessage` history within `AI_MAX_CONTEXT_TOKENS`, enabled `AIStudentMemory`, and user-owned `AIAttachmentChunk`s.
7. **Authorized Knowledge Retrieval:** `_retrieve_evidence` queries `RAGRetrievalService.search(..., allow_unpublished=False)` and published `StudyMaterialVersion`s.
8. **Deterministic Math Verification:** `MathSolverService.try_extract_and_verify` verifies numeric/aptitude expressions via AST whitelisting before Gemini generation.
9. **Model Selection & Streaming:** `AIService.select_model` routes standard tasks to `GEMINI_MODEL` and reasoning/math/exam-review tasks to `GEMINI_REASONING_MODEL`, streaming SSE events (`started`, `retrieving`, `generating`, `text_delta`, `citation`, `usage`, `completed`, `cancelled`, `error`).
10. **Transactional Persistence & Telemetry:** Persists `AIMessage`, `AIMessageSource`, `AIRequestTrace` (no hidden chain-of-thought), and `AIUsageLog`.
