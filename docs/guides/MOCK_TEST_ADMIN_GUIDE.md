# TNPSC AI Academy — Mock Test Administrator Guide (Phase 5)

## 1. Roles & Permissions

- `SUPER_ADMIN` & `ADMIN`: Full access to Question Bank, Mock Exam Builder, Scheduling, Student Assignments, Results Management, Descriptive Evaluation, Regrading, and CSV/PDF Exports (`MANAGE_EXAMS`, `VIEW_TEST_RESULTS`).
- `CONTENT_MANAGER`: Access to Question Bank authoring, bulk import, AI generation review, and PYQ sync (`MANAGE_QUESTION_BANK`, `REVIEW_AI_CONTENT`), **blocked** from sensitive student exam results and regrading (`403 Forbidden`).

## 2. Creating Examinations

1. **Custom Exam Builder (`POST /api/v1/admin/mock-tests`):**
   - Select `test_type` (`FULL_LENGTH_MOCK`, `PRELIMS_SIMULATION`, `MAINS_DESCRIPTIVE`, `SUBJECT_TEST`, `TOPIC_TEST`, `PREVIOUS_YEAR_PAPER`, `DAILY_QUIZ`, `CHAPTER_TEST`, `CUSTOM_PRACTICE`, `ADAPTIVE_QUIZ`).
   - Configure `duration_minutes`, `scoring_configuration` (`default_marks`, `negative_marks`, `qualifying_marks`), `access_configuration` (`max_attempts`, `shuffle_questions`, `shuffle_options`, `leaderboard_eligible`), and `result_release_policy` (`IMMEDIATE`, `AFTER_EXAM_WINDOW`, `MANUAL_APPROVAL`).
   - Add `sections` (`TestSection`) and `question_ids` (`TestQuestion`).
2. **PYQ-to-Mock Conversion (`POST /api/v1/admin/mock-tests/from-pyq/{paper_id}`):**
   - Automatically syncs linked Phase 4 `pyq_questions` into `QuestionBank` (`sync_pyq_to_question_bank`) and constructs a `PREVIOUS_YEAR_PAPER` simulation preserving official paper order.

## 3. Validation, Publishing & Scheduling

- **Validate (`POST /api/v1/admin/mock-tests/{test_id}/validate`):** Checks non-empty questions, positive duration, published question versions, and objective answer keys.
- **Publish (`POST /api/v1/admin/mock-tests/{test_id}/publish`):** Transitions `DRAFT` → `PUBLISHED` and sets `current_published_version_id`.
- **Schedule (`POST /api/v1/admin/mock-tests/{test_id}/schedule`):** Sets UTC `starts_at`, `ends_at`, and optional `result_release_at`.
- **Assign (`POST /api/v1/admin/mock-tests/{test_id}/assign`):** Assigns specific student IDs when `visibility="ASSIGNED_ONLY"`.

## 4. Results Management, Descriptive Grading & Regrading

- **Dashboard (`GET /api/v1/admin/test-results/dashboard`):** Aggregated KPIs (total attempts, average accuracy, pass rate, top/bottom performers, hardest questions).
- **Publish Held Results (`POST /api/v1/admin/results/{result_id}/publish`):** Releases `MANUAL_APPROVAL` results and triggers student notification + leaderboard refresh.
- **Manual Descriptive Evaluation (`POST /api/v1/admin/descriptive/{submission_id}/evaluate`):** Records human marks, rubric breakdown, and feedback; optionally generates clearly labeled AI formative feedback (`POST /api/v1/admin/descriptive/{submission_id}/ai-feedback`).
- **Auditable Regrading (`POST /api/v1/admin/mock-tests/{test_id}/regrade`):** Recalculates all submitted attempts for the test version, creates new `ExamResult` versions (`is_latest=True`), logs `ResultRevisionHistory`, and sends `EXAM_RESULT_CORRECTED` notifications.
