# TNPSC AI Academy — Examination Engine Architecture (Phase 5)

## 1. Overview

The Phase 5 Examination Engine is a server-authoritative, deterministic Computer-Based Test (CBT) platform built on FastAPI, PostgreSQL (`asyncpg`), SQLAlchemy 2.0, Celery/Redis, and React/TypeScript. It is **completely independent of live AI availability** for exam delivery, answer saving, timer enforcement, and objective scoring.

## 2. Core Architectural Principles

1. **Immutable Exam & Question Snapshots:**
   - Editing a published question in `question_bank` creates a new `QuestionVersion` (`v2+`) without mutating `v1`.
   - `TestQuestion` pins a specific `question_version_id`.
   - Starting an `ExamAttempt` copies the question text, bilingual options, and marking configuration into `attempt_question_snapshots` (`question_snapshot`, `options_snapshot`, `scoring_snapshot`) in exact deterministic or shuffled order.
2. **Server-Authoritative UTC Timing:**
   - `ExamAttempt.started_at` and `ExamAttempt.expires_at` are computed exclusively on the server using `datetime.now(timezone.utc)`.
   - Client countdown timers sync against `server_now` and `remaining_seconds` returned by `GET /api/v1/attempts/{attempt_id}/questions`.
   - `save_answer` and `submit_attempt` reject or auto-finalize expired attempts (`now > expires_at + grace_seconds`).
   - Background Celery task `reconcile_expired_attempts_task` sweeps orphaned `IN_PROGRESS` attempts past `expires_at`.
3. **Idempotent Monotonic Answer Persistence:**
   - Every `PUT /api/v1/attempts/{attempt_id}/answers/{attempt_question_id}` carries a `response_version` integer.
   - Stale out-of-order requests (`response_version < ans.response_version`) are rejected with `409 Conflict` so older network retries never overwrite newer answers.
   - The frontend CBT runner (`ExamRunnerPage.tsx`) buffers unsaved answers in `localStorage` (`tnpsc_offline_queue_<attemptId>`) during network drops and replays them on `online` events.
4. **Deterministic Evaluation Pipeline:**
   - Objective evaluation (`evaluate_attempt`) runs purely in Python using `Decimal` arithmetic (`ROUND_HALF_UP`) against `QuestionAnswerKey` and `scoring_snapshot`.
   - `ExamResult` supports immutable revision history (`is_latest`, `version_number`, `ResultRevisionHistory`) for auditable regrading (`ExaminationRegradingJob`).
   - Descriptive answers (`DescriptiveSubmission`) support manual evaluator rubrics and optional clearly labeled AI formative feedback (`is_ai_formative_only=True`).

## 3. Component Map

| Layer | File | Responsibility |
| --- | --- | --- |
| ORM Models | `backend/app/models/question_bank.py` | `QuestionBank`, `QuestionVersion`, `QuestionOption`, `QuestionAnswerKey`, `QuestionReviewHistory`, `QuestionImportJob`, `QuestionGenerationJob`, `QuestionStatistic` |
| ORM Models | `backend/app/models/mock_exam.py` | `TestTemplate`, `TestVersion`, `TestSection`, `TestQuestion`, `TestSchedule`, `TestAssignment` |
| ORM Models | `backend/app/models/exam_attempt.py` | `ExamAttempt`, `AttemptQuestionSnapshot`, `AttemptAnswer`, `AttemptActivityLog`, `ExamResult`, `ResultQuestionBreakdown`, `ResultSectionBreakdown`, `DescriptiveSubmission`, `ResultRevisionHistory`, `StudentMistake`, `ExaminationRegradingJob`, `LeaderboardEntry` |
| Services | `backend/app/services/question_bank_service.py` | Question CRUD, versioning, duplicate detection, CSV/XLSX bulk import, grounded Gemini generation, CSV export |
| Services | `backend/app/services/mock_exam_service.py` | Test template/version builder, PYQ-to-Mock conversion, custom practice, validation, publishing, scheduling, assignments |
| Services | `backend/app/services/exam_engine_service.py` | Attempt lifecycle, server timer, answer persistence, deterministic `Decimal` scoring, descriptive grading, regrading, PDF/CSV exports, admin analytics |
| Workers | `backend/app/workers/celery_app.py` | `reconcile_expired_attempts_task`, `regrade_test_version_task` |
| Student APIs | `backend/app/api/v1/endpoints/mock_tests.py` | Student mock test catalog, custom practice, attempt start/resume/save/submit/activity, results, descriptive upload, mistakes, leaderboard |
| Admin APIs | `backend/app/api/v1/endpoints/admin_mock_tests.py` | Admin/Content Manager Question Bank CRUD/import/AI-gen/review/publish, Test builder/schedule/assign, Admin Results/regrade/export/dashboard |
| Frontend Pages | `frontend/src/pages/student/` | `MockTestsDashboardPage.tsx`, `ExamInstructionsPage.tsx`, `ExamRunnerPage.tsx`, `ExamResultAndReviewPage.tsx`, `StudentLeaderboardAndMistakesPage.tsx` |
| Frontend Pages | `frontend/src/pages/admin/` | `AdminQuestionBankPage.tsx`, `AdminExamBuilderAndResultsPage.tsx` |
