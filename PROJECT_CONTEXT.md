# PROJECT_CONTEXT.md — TNPSC AI Academy

## Vision & Domain
**TNPSC AI Academy** is an enterprise-grade, bilingual (Tamil & English) AI-powered examination preparation platform designed for Tamil Nadu Public Service Commission (TNPSC) Group I, Group II, Group IIA, and Group IV aspirants.

## Design System & UX Principles
- **Aesthetic:** Clean, structured educational SaaS inspired by Coursera, Notion, and Linear (no excessive gradients, decorative cards, or emojis).
- **Palette:**
  - Primary: Deep Navy (`#0F172A`)
  - Accent: Indigo (`#4F46E5`)
  - Background: Soft Neutral (`#F8FAFC`)
  - Success: Emerald (`#059669`)
  - Warning: Amber (`#D97706`)
  - Error: Red (`#DC2626`)
- **Typography:** `Inter` (English) and `Noto Sans Tamil` (Tamil), dynamically bound to `<html lang="en|ta">`.
- **Themes:** Light and Dark modes persisted in `localStorage` (theme preference only — zero auth tokens in `localStorage`).

## Architecture Decisions (Phase 1 & Phase 2)
1. **Authentication & Security (`backend/app/core/`):**
   - **Argon2id** password hashing (`argon2-cffi`) with strict complexity enforcement.
   - **HttpOnly Cookies + Refresh Token Rotation:** Short-lived JWT access tokens (`15m` default) and opaque hashed refresh tokens (`refresh_sessions` table, SHA-256) with reuse detection and double-submit `X-CSRF-Token` validation.
   - **Server-Side Session Revocation:** Every authenticated request validates `sid` against `refresh_sessions.revoked_at`, ensuring instant invalidation on logout, suspension, password reset, or role changes.
   - **Rate Limiting & Lockout:** Redis sliding-window rate limiter + DB lockout (`failed_login_attempts`, `locked_until`).
   - **Admin MFA:** TOTP MFA (`pyotp`) enforced for `ADMIN`/`SUPER_ADMIN` accounts in `APP_ENV=production`.
2. **RBAC & Governance (`backend/app/models/rbac.py`, `backend/app/api/deps.py`):**
   - Roles: `SUPER_ADMIN`, `ADMIN`, `CONTENT_MANAGER`, `STUDENT` mapped to 17 granular permission keys.
   - Account statuses: `PENDING_APPROVAL`, `APPROVED`, `REJECTED`, `SUSPENDED`, decoupled from `is_email_verified`.
   - Protected student/admin/content APIs require `APPROVED` status + `is_email_verified=True` + role/permission checks.
   - Atomic conditional updates (`WHERE account_status = 'PENDING_APPROVAL'`) prevent conflicting concurrent approvals/rejections; last active `SUPER_ADMIN` cannot be suspended or demoted.
3. **Database-Driven Operations (Zero Hardcoded Metrics):**
   - `target_examinations` is database-configurable and exposed at `GET /api/v1/examinations`.
   - `GET /api/v1/admin/dashboard` computes real-time KPI counts and daily/weekly/monthly/status/exam/language charts directly from PostgreSQL.
4. **Bilingual Notifications & Celery Email (`backend/app/services/email_service.py`):**
   - Tamil & English email templates for 9 lifecycle/security events, dispatched asynchronously via Celery + Redis with `notification_deliveries` retry/status tracking.

## Architecture Decisions (Phase 3 — Examination Catalog, Syllabus & AI Knowledge Base)
1. **Configurable TNPSC Examination Catalog (`backend/app/models/syllabus.py`):**
   - `exam_categories` supports Group I, Group II, Group IIA, Group IV, CTSE, Group I-B & I-C, Group VII, Group VIII, and Departmental Examinations, plus Admin-created categories (`DRAFT`/`PUBLISHED`/`ARCHIVED`).
   - Official posts (`exam_posts`) normalize post classifications—specifically mapping Village Administrative Officer (`VAO`) under `GROUP_4` rather than splitting VAO into an unapproved standalone exam category.
2. **Versioned Hierarchical Syllabus & Immutable Snapshots (`backend/app/services/syllabus_service.py`):**
   - Hierarchy spans `ExamCategory` -> `SyllabusVersion` -> `ExamStage` -> `ExamPaper` -> `Subject` -> `Unit` -> `Topic` -> `Subtopic` -> `SyllabusContentMapping`.
   - `PUBLISHED` and `SUPERSEDED` syllabus versions are protected as immutable audit snapshots (`409` conflict on mutation), with `compare_versions` computing added, removed, and modified mappings across versions.
3. **SSRF-Safe Knowledge Ingestion & Bilingual OCR (`backend/app/services/`):**
   - `url_security.py` validates HTTP/HTTPS scheme, allowlisted official domains (`tnpsc.gov.in`, `tnschools.gov.in`, `ncert.nic.in`, `pib.gov.in`, `rbi.org.in`, `isro.gov.in`), and resolves DNS blocking private/loopback/link-local/reserved IPs while unwrapping IPv4-mapped and NAT64 (`64:ff9b::/96`) prefixes safely.
   - Uploads enforce size limits, extension/MIME checks, magic-byte signature verification, ZIP bomb caps, SHA-256 deduplication, and private MinIO object storage (`knowledge-documents/...`).
   - Extraction uses PyMuPDF (`import pymupdf`) with conditional Tamil + English `pytesseract` (`tam+eng`) OCR, Unicode NFC normalization, bilingual Tamil/English detection, and structured chunking (`KNOWLEDGE_CHUNK_SIZE=700`, `KNOWLEDGE_CHUNK_OVERLAP=100`).
4. **Server-Side Gemini Integration & Hybrid `pgvector` RAG (`ai_service.py`, `rag_retrieval_service.py`):**
   - Uses official `google-genai` SDK (`gemini-4-hydrogen` / configured `GEMINI_MODEL` via `client.interactions.create` with JSON schema + `<UNTRUSTED_DOCUMENT>` boundary, and `gemini-embedding-001` 768-dim via `client.models.embed_content` with `EmbedContentConfig`), concurrency semaphore, retries, monthly token quota (`GEMINI_MONTHLY_TOKEN_LIMIT`), and `ai_usage_logs`.
   - Hybrid retrieval combines `pgvector` HNSW cosine similarity (on PostgreSQL) and `pg_trgm` / bilingual token overlap, strictly gating student `/knowledge/search` and `/knowledge/documents/{id}` endpoints to `VERIFIED` + `PUBLISHED` documents with active embeddings.
   - Archiving a document automatically deactivates `document_embeddings.is_active=False`.

## Architecture Decisions (Phase 4 — Structured Study Materials, PYQ Archive & Digital Learning Library)
1. **Unified Syllabus Hierarchy Anchor (`backend/app/models/learning.py`):**
   - Study materials (`study_materials`) link directly to Phase 3 `subjects`, `units`, `topics`, and `subtopics` (`study_material_exam_mappings`), never creating a duplicate subject hierarchy.
   - Seeds 17 configurable categories in `learning_content_categories` (Detailed Notes, Quick Revision, Key Facts, Important Dates, Historical Timelines, Formulas, Tables & Comparisons, Diagrams, FAQs, PYQs, Flashcards, etc.).
   - Enforces immutable version history (`study_material_versions`) with a 5-stage governance workflow (`DRAFT` → `UNDER_REVIEW` → `VERIFIED` → `PUBLISHED` → `ARCHIVED`) and full restore capability.
2. **Defense-in-Depth Rich Text & LaTeX Security:**
   - Server-side sanitization via `nh3` (`backend/app/services/html_sanitizer.py`), Tiptap authoring (`RichTextEditor.tsx`), and client-side sanitization via `DOMPurify` + KaTeX rendering (`SafeRichHtml.tsx`).
3. **Official Previous Year Papers, Separate Answer Keys & Contradiction Checks (`backend/app/models/pyq.py`):**
   - `previous_year_papers`, `previous_year_questions`, `previous_year_question_options` preserve original question numbering and options alongside `validation_report` diagnostics.
   - `official_answer_keys` / `official_answer_key_items` separate `TENTATIVE_OFFICIAL`, `FINAL_OFFICIAL`, `REVISED_OFFICIAL`, `EXPERT_VERIFIED`, `AI_GENERATED_UNVERIFIED`, and `UNAVAILABLE`, validating `paper_code_reference`, multi-option answers, and `is_cancelled`.
   - `question_explanations` require human review before student release and flag `contradicts_official_key=True` whenever Gemini conflicts with official keys.
4. **Student Learning Library & Personalization Foundation (`backend/app/models/student_learning.py`):**
   - Supports student-isolated `bookmarks`, `personal_notes`, version-aware `student_highlights`, explicit completion `reading_progress`, `flashcard_decks`/`flashcards`/`flashcard_reviews`, `content_feedback`, `content_generation_jobs` (Celery), and deterministic `PYQTrendsReport` analytics.

## Architecture Decisions (Phase 5 — Examination Engine, Question Bank & Test Results)
1. **Centralized Question Bank (`backend/app/models/question_bank.py`, `question_bank_service.py`):**
   - Supports 12 question types (`SINGLE_MCQ` through `DESCRIPTIVE`), 5 source types, Phase 4 PYQ linkage (`source_question_id`), immutable `QuestionVersion` snapshots on edit after verification/publication, duplicate detection, CSV/XLSX bulk import with partial-import confirmation, grounded Gemini generation with `INSUFFICIENT_SOURCE` cutoff, and `sanitize_csv_cell` formula-injection-safe CSV exports.
2. **Server-Authoritative CBT Engine & Deterministic Scoring (`mock_exam_service.py`, `exam_engine_service.py`):**
   - `TestQuestion` pins immutable `question_version_id`; `ExamAttempt` snapshots questions/options/scoring into `attempt_question_snapshots`.
   - `ExamAttempt.expires_at` is server-UTC authoritative; `save_answer` enforces monotonic `response_version` idempotency; `ExamRunnerPage.tsx` buffers offline answers in `localStorage` and syncs on reconnect.
   - `evaluate_attempt` scores all objective types purely via Python `Decimal` (`ROUND_HALF_UP`) without AI dependency; descriptive submissions support human rubric grading and optional labeled AI formative feedback (`is_ai_formative_only=True`).
   - Regrading (`regrade_test_version`) preserves prior `ExamResult` rows (`is_latest=False`) and records `ResultRevisionHistory`.
   - `CONTENT_MANAGER` is blocked (`403 Forbidden`) from `VIEW_TEST_RESULTS` and `MANAGE_EXAMS`.


## Architecture Decisions (Phase 6 — Gemini AI Copilot, Memory & Personalized AI Tutor)
1. **Single Centralized Orchestrator (`backend/app/services/copilot_service.py`):**
   - Deterministic intent/strategy routing across 10 Copilot modes (`AUTO`, `GENERAL_ASSISTANT`, `TNPSC_TUTOR`, `EXPLAIN_SIMPLY`, `DEEP_LEARNING`, `MATHEMATICS_TUTOR`, `QUICK_REVISION`, `QUIZ_MODE`, `DOCUMENT_ASSISTANT`, `EXAM_REVIEW`), avoiding brittle multi-agent loops.
   - Model tiering (`AIService.select_model`): `GEMINI_MODEL` (`gemini-4-hydrogen`) for standard chat/translation/summaries and `GEMINI_REASONING_MODEL` (`gemini-2.5-pro`) for math, deep learning, and exam analysis, with safe fallback and cancellation support (`_ACTIVE_CANCELLATIONS`).
2. **Bounded Memory, Private Attachments & Deterministic Verification:**
   - `_build_bounded_context` combines `ai_conversation_summaries`, recent `ai_messages`, student-controlled `ai_student_memory`, and user-isolated `ai_attachment_chunks` (reusing `extract_document_pages` + `tam+eng` OCR).
   - `MathSolverService` (`backend/app/services/math_solver_service.py`) verifies arithmetic and aptitude formulas via strict AST whitelisting without arbitrary `eval()`.
3. **Examination Integrity & Quota Governance:**
   - `check_active_exam_restriction` blocks Copilot (`403`) while a formal `ExamAttempt` is `IN_PROGRESS`, re-checking during active SSE streaming.
   - `ai_platform_settings`, `ai_usage_limits`, `ai_prompt_templates`/`ai_prompt_versions`, and `ai_usage_logs` enforce per-user and global token/request budgets.

## Architecture Decisions (Phase 7 — Student Performance Analytics & Learning Intelligence)
1. **Centralized Deterministic Analytics (`backend/app/services/analytics_service.py`):**
   - `AnalyticsService` serves as the single source of truth for student KPIs, examination trends, subject classification, evidence-based `mastery_v1` topic mastery, dual-denominator syllabus coverage, `Asia/Kolkata` daily activity & `streak_v1`, `readiness_v1`, deterministic achievements, and enterprise leaderboards.
   - Metric definitions (`analytics_metric_definitions`) use concurrency-safe PostgreSQL `INSERT ... ON CONFLICT (metric_key) DO NOTHING`.
2. **Grounded AI Insights & Copilot Context:**
   - `AIPerformanceInsight` caches Gemini insights by SHA-256 `metric_checksum` and falls back to `deterministic-fallback` when Gemini is unavailable.
   - `CopilotService.chat` injects authorized student analytics summaries for preparation/weakness/syllabus/improvement queries.
3. **Heartbeat-Validated Learning Sessions & Exports:**
   - `LearningSession` heartbeats cap idle gaps at `300s`; `AnalyticsReportService` exports PDF (PyMuPDF) and multi-sheet Excel (`openpyxl` with `sanitize_csv_cell`).
   - Celery task `recalculate_student_analytics_task` handles async recalculation tracked in `analytics_jobs`.

## Architecture Decisions (Phase 8 — Personalized AI Learning & Adaptive Study Planner)
1. **Deterministic Scheduling & Priority Engine (`study_planner_service.py`, `adaptive_engine_service.py`):**
   - Python controls all calendar dates, `Asia/Kolkata` timezone boundaries, daily workload caps, anti-overlap buffers, rest-day protection, exam deadline bounds, locked/completed task preservation, and capacity warnings (`scheduler_v1`).
   - `priority_v1` combines configurable weights (Knowledge Gap, Syllabus Relevance, Revision Urgency, Exam Deadline Pressure, Recurring Mistakes, Prerequisite Importance; validated to sum to 100%) and tags unassessed topics `NOT_ASSESSED` rather than weak.
2. **Spaced Repetition & Isolated Adaptive Practice (`spaced_repetition_service.py`, `adaptive_practice_service.py`):**
   - `sr_interval_v1` schedules `[1, 3, 7, 14, 30]`-day intervals with `uq_revision_idempotency` preventing duplicate review advances.
   - `adaptive_practice_v1` steps difficulty across published `QuestionBank` items while remaining isolated from formal mock exam rankings.
3. **Typed-Tool Gemini Learning Coach (`learning_coach_service.py`):**
   - Exposes `POST /api/v1/copilot/learning-coach`, `study-plan-preview`, and `replanning-preview` with active-exam blocking, PII-free prompts, Pydantic validation, explicit student approval before schedule activation, and `deterministic-fallback` when Gemini is offline.
