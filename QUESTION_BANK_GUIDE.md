# TNPSC AI Academy — Question Bank Guide (Phase 5)

## 1. Supported Question Types (12 Types)

`QuestionType` in `backend/app/models/question_bank.py` supports:
1. `SINGLE_MCQ` — Standard 4-option single-choice MCQ
2. `MULTIPLE_SELECT` — Multi-select MCQ (all-or-nothing or partial scoring)
3. `TRUE_FALSE` — Binary statement verification
4. `ASSERTION_REASON` — TNPSC Statement/Assertion & Reason format
5. `STATEMENT_BASED` — Multi-statement I, II, III evaluation
6. `MATCH_THE_FOLLOWING` — Column A / Column B matching (`match_pairs`)
7. `CHRONOLOGICAL_ORDER` — Historical/constitutional sequence ordering
8. `FILL_IN_THE_BLANK` — Exact/case-insensitive blank matching (`accepted_answers`)
9. `NUMERICAL` — Numeric answer with configurable tolerance (`numeric_answer`, `numeric_tolerance`)
10. `PASSAGE_BASED` — Comprehension-linked questions
11. `SHORT_ANSWER` — Concise written response
12. `DESCRIPTIVE` — Long-form Mains descriptive question (`DescriptiveSubmission`)

## 2. Supported Source Types (5 Types)

- `PREVIOUS_YEAR_QUESTION` (linked via `source_question_id` to Phase 4 `pyq_questions`)
- `ADMIN_AUTHORED`
- `SUBJECT_EXPERT_IMPORT`
- `AI_GENERATED_REVIEWED`
- `SYLLABUS_PRACTICE`

## 3. Lifecycle & Immutability

`DRAFT` → `UNDER_REVIEW` → `VERIFIED` → `PUBLISHED` → `ARCHIVED`

- Editing a `VERIFIED` or `PUBLISHED` question automatically creates a new `QuestionVersion` (`v2`, `v3`, ...) with `verification_status="PENDING_REVIEW"`.
- Existing `TestQuestion` rows remain pinned to their published `question_version_id` snapshot, so live or past exams never shift unexpectedly.

## 4. Bulk Import (CSV / XLSX)

- Endpoint: `POST /api/v1/admin/questions/import`
- Supports `.csv` and `.xlsx` files.
- Validates every row for required `question_text_en`, `question_type`, valid options, and answer keys.
- **Partial-Import Confirmation:** If any rows fail validation, the importer creates a `QuestionImportJob` (`AWAITING_CONFIRMATION`), returns structured row-level `rejected_rows_report`, and waits for `confirm_partial=true` before committing valid rows.
- Every imported question enters `DRAFT` / `PENDING_REVIEW` and requires reviewer sign-off before `PUBLISHED`.

## 5. Grounded AI Question Generation

- Endpoint: `POST /api/v1/admin/questions/generate-ai`
- Uses Phase 3 Hybrid RAG (`RagService`) + `AIService` (`google-genai`).
- **Insufficient-Source Cutoff:** If verified syllabus chunks (`similarity >= 0.45`) are insufficient, the generator refuses to fabricate questions and returns `INSUFFICIENT_SOURCE` (`QuestionGenerationJob`).
- Every generated question carries `is_ai_generated=True`, `source_type="AI_GENERATED_REVIEWED"`, `source_citations` (chunk IDs & document titles), and enters `DRAFT` (`PENDING_REVIEW`).

## 6. CSV Export Security

- `GET /api/v1/admin/questions/export` uses `sanitize_csv_cell()` to prefix leading `=`, `+`, `-`, `@`, `\t`, `\r` characters with `'` to prevent spreadsheet formula injection.
