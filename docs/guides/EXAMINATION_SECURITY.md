# TNPSC AI Academy — Examination Security & Integrity Controls (Phase 5)

## 1. Access Control & RBAC Enforcement

- Backend authorization is enforced on every Phase 5 endpoint via `require_permissions(...)` and `require_roles(...)`:
  - `CONTENT_MANAGER` has `MANAGE_QUESTION_BANK` and `REVIEW_AI_CONTENT` for authoring/importing/reviewing questions, and is **blocked** (`403 Forbidden`) from `MANAGE_EXAMS` and `VIEW_TEST_RESULTS` (student exam results, regrading, exports, and admin results dashboard).
  - `STUDENT` can access only `PUBLISHED` / `SCHEDULED` tests visible to them (`ALL_APPROVED` or `ASSIGNED_ONLY`) and only their own `ExamAttempt` / `ExamResult` (`student_id == current_user.id`), enforced in `_get_owned_attempt` and result queries.
  - Answer keys (`QuestionAnswerKey`, `correct_option_labels`, `expected_sequence`, `match_pairs`, `accepted_answers`, `numeric_answer`) are **never** serialized in `GET /api/v1/attempts/{attempt_id}/questions` during an active exam.

## 2. Server-Authoritative Timing & Attempt Integrity

- `ExamAttempt.expires_at` is calculated server-side in UTC (`started_at + timedelta(minutes=duration_minutes)`).
- Client timers are display-only; `save_answer` and `submit_attempt` validate server UTC time (`now > expires_at + grace_seconds`) and automatically finalize expired attempts as `AUTO_TIMEOUT`.
- `max_attempts` in `TestVersion.access_configuration` is enforced server-side before creating a new `ExamAttempt`.
- Reopening an already-submitted attempt returns `409 Conflict` / resumes only if `IN_PROGRESS`.

## 3. Idempotency & Monotonic Version Protection

- `PUT /api/v1/attempts/{attempt_id}/answers/{attempt_question_id}` enforces `response_version >= ans.response_version`, rejecting stale out-of-order retries with `409 Conflict`.
- `POST /api/v1/attempts/{attempt_id}/submit` is idempotent: repeated clicks return the existing `ExamResult` without duplicate scoring or duplicate `StudentMistake` rows.

## 4. Activity & Proctoring Audit Trail

- `AttemptActivityLog` records `TAB_HIDDEN`, `FULLSCREEN_EXIT`, `COPY_ATTEMPT`, `MULTIPLE_SESSION`, `OFFLINE_DETECTED`, `RECONNECTED`, and `NAVIGATION` events with timestamps and increments `tab_switch_count` / `integrity_warning_count` on `ExamAttempt`.

## 5. Export & Input Security

- All CSV exports (`export_questions_csv`, `export_results_csv`) pass string cells through `sanitize_csv_cell()`, neutralizing spreadsheet formula injection (`=`, `+`, `-`, `@`, `\t`, `\r`).
- All HTML/rich text rendered on the frontend passes through `SafeRichHtml` (DOMPurify + KaTeX).
- State-changing endpoints enforce `X-CSRF-Token` double-submit cookie protection and HttpOnly JWT cookies.
