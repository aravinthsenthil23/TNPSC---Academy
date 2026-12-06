# TNPSC AI Academy — Phase 5 Implementation Report

## 1. Executive Summary
Phase 5 delivers a complete, server-authoritative, bilingual (English/Tamil) Computer-Based Examination Platform, Centralized Question Bank, Deterministic `Decimal` Scoring Engine, Descriptive Evaluation Workflow, Auditable Regrading, Leaderboards, Mistake Notebook, and Administrator Results Management on top of Phases 1–4.

## 2. Phase 1–4 Preservation Verification
All existing Phase 1–4 database tables, authentication/RBAC flows, syllabus hierarchy, RAG knowledge base, Study Materials, and PYQ workflows remain intact and verified by the full 20-test backend Pytest suite, 18-test frontend Vitest suite, and Playwright E2E suite.

## 3. Database Schema & Migrations (26 New Tables)
Implemented across `backend/app/models/question_bank.py`, `backend/app/models/mock_exam.py`, and `backend/app/models/exam_attempt.py`, migrated via Alembic revision `0005_phase5_mock_exams_qb` (`down_revision = 0004_phase4_learning_library`):
- **Question Bank (8 tables):** `question_bank`, `question_versions`, `question_options`, `question_answer_keys`, `question_review_history`, `question_generation_jobs`, `question_import_jobs`, `question_statistics`.
- **Mock Exam Definition (6 tables):** `test_templates`, `test_versions`, `test_sections`, `test_questions`, `test_schedules`, `test_assignments`.
- **Execution & Results (12 tables):** `exam_attempts`, `attempt_question_snapshots`, `attempt_answers`, `attempt_activity_logs`, `exam_results`, `result_question_breakdowns`, `result_section_breakdowns`, `descriptive_submissions`, `result_revision_history`, `student_mistakes`, `examination_regrading_jobs`, `leaderboard_entries`.

## 4. Question Bank Architecture
Supports 12 question types, 5 source types, immutable `QuestionVersion` snapshots on published edits, duplicate detection, Phase 4 PYQ sync (`source_question_id`), CSV/XLSX bulk import with partial-import confirmation and rejected-row reports, grounded Gemini AI generation with `INSUFFICIENT_SOURCE` cutoff, and `DRAFT -> UNDER_REVIEW -> VERIFIED -> PUBLISHED -> ARCHIVED` workflow.

## 5. Mock Test Builder & Scheduling
Supports 10 examination categories (`FULL_LENGTH_MOCK`, `PRELIMS_SIMULATION`, `MAINS_DESCRIPTIVE`, `SUBJECT_TEST`, `TOPIC_TEST`, `PREVIOUS_YEAR_PAPER`, `DAILY_QUIZ`, `CHAPTER_TEST`, `CUSTOM_PRACTICE`, `ADAPTIVE_QUIZ`), PYQ-to-Mock conversion, student custom practice builder, pre-publish validation, UTC schedules, and student assignments.

## 6. CBT Examination Runner & Offline Resilience
`ExamRunnerPage.tsx` provides a bilingual (EN/TA) split-pane CBT interface with server-synced countdown timer, question palette (`Answered`, `Marked for Review`, `Answered & Marked`, `Not Answered`, `Not Visited`), keyboard navigation, activity/tab-switch logging, and `localStorage` offline queue sync on reconnect.

## 7. Deterministic Scoring Engine
`ExamEngineService.evaluate_attempt` scores all objective question types deterministically using Python `Decimal` (`ROUND_HALF_UP`) without any AI dependency, supporting negative marking, partial marking for `MULTIPLE_SELECT`, numeric tolerances, and section-wise qualification checks.

## 8. Descriptive Evaluation & AI Formative Feedback
Mains `DESCRIPTIVE` answers create `DescriptiveSubmission` records graded manually by administrators/evaluators (`manual_evaluate_descriptive`), with optional clearly labeled AI formative feedback (`is_ai_formative_only=True`).

## 9. Auditable Regrading & Result Versioning
`regrade_test_version` re-evaluates submitted attempts against updated keys, preserves prior `ExamResult` rows (`is_latest=False`), writes `ResultRevisionHistory`, and dispatches `EXAM_RESULT_CORRECTED` notifications.

## 10. Leaderboards, Mistake Notebook & Exports
Provides comparable `LeaderboardEntry` rankings for `leaderboard_eligible` tests, automatic `StudentMistake` tracking, formula-injection-safe CSV exports (`sanitize_csv_cell`), and PyMuPDF PDF scorecards.

## 11. Background Workers (Celery)
Added `reconcile_expired_attempts_task` and `regrade_test_version_task` in `backend/app/workers/celery_app.py`.

## 12. Security & RBAC Boundaries
Enforces `VIEW_TEST_RESULTS` / `MANAGE_EXAMS` on all student result, regrading, and export endpoints (`CONTENT_MANAGER` blocked with `403 Forbidden`), strips answer keys from active attempt payloads, enforces monotonic `response_version`, and protects all mutating routes with CSRF + HttpOnly JWT cookies.

## 13. Frontend Routes & UI Components
Added 7 Phase 5 pages across Student (`/dashboard/mock-tests`, `/dashboard/mock-tests/:testId/instructions`, `/dashboard/exam-runner/:attemptId`, `/dashboard/results/:resultId`, `/dashboard/question-bank`, `/dashboard/leaderboard`), Admin (`/admin/question-bank`, `/admin/test-results`), and Content Studio (`/content-studio/question-bank`).

## 14. Seed & Live Database Inspection
`backend/app/scripts/populate_phase5_exams.py` verified live PostgreSQL schema `0005_phase5_mock_exams_qb` with `9` exam categories, `13` subjects, and `0` published PYQ papers (`shortage_notes` emitted without fabricating official papers).

## 15. Concurrency & Load Benchmark Summary
`backend/app/scripts/load_test_exam_engine.py` executed against temporary PostgreSQL (`asyncpg`, `pool_size=30, max_overflow=75`) completed **50 concurrent students** (`0` errors, `127.39 s` wall time) and **100 concurrent students** (`0` errors, `202.88 s` wall time). See `EXAMINATION_LOAD_TEST_REPORT.md`.

## 16. Automated Verification Results
- Backend Pytest (`tests/backend`): Verified after final backend edit (see `task-1725` / final check).
- Frontend Typecheck (`tsc -b --noEmit`), Vitest (`4` files, `18` tests), and Vite production build (`npm run build`): Passed (`exit code 0`).
- Playwright E2E (`desktop-chromium` + `mobile-chromium`): `11` passed, `5` optional env-credentialed tests skipped, `0` failures.

## 17. Known Limitations & Honest Gaps
1. Inline `_refresh_leaderboard` serialization during `submit_attempt` increases `submit_and_eval_latency` p95 under high concurrency; moving it to Celery/Redis is recommended for 500–1,000+ concurrent candidates.
2. Live PostgreSQL currently holds `0` published TNPSC PYQs/questions until administrators upload/import verified content.

## 18. Next Phase Readiness (Phase 6+)
Phase 5 is complete and verified; Phase 6 (AI Copilot), Phase 7 (Cross-Exam Analytics), and Phase 8 (Adaptive Study Planner) were intentionally left out of scope.
