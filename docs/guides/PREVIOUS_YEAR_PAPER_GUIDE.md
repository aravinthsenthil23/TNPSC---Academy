# Previous Year Question Paper & Answer Key Guide — TNPSC AI Academy

## Architecture (`backend/app/models/pyq.py` & `backend/app/services/pyq_service.py`)

TNPSC previous year question papers (PYQs), extracted questions, official answer keys, and pedagogical explanations are intentionally decoupled so official papers retain exact exam authenticity while supporting multiple answer key revisions.

---

## Core Entities

1. **`previous_year_papers`**
   - Linked to `exam_categories`, optional `exam_stages`, `exam_papers`, and `syllabus_versions`.
   - Captures official metadata: `examination_year`, `examination_date`, `notification_number`, `paper_code`, `paper_type` (`PRELIMS`, `MAINS`, `GENERAL_TAMIL`, `GENERAL_ENGLISH`, `GENERAL_STUDIES`), `language`, `question_count`, `total_marks`, `duration_minutes`, `source_document_id`, `source_url`, `source_authority`.

2. **`previous_year_questions` & `previous_year_question_options`**
   - Preserves `original_question_number` and original bilingual/Tamil/English text (`question_text_en`, `question_text_ta`).
   - Supports Objective MCQs (`A`, `B`, `C`, `D`, `E` option rows), Comprehension/Tabular stems, and Mains Descriptive prompts.

3. **`official_answer_keys` & `official_answer_key_items`**
   - Strictly separates official key statuses via `AnswerKeyType`:
     - `TENTATIVE_OFFICIAL`
     - `FINAL_OFFICIAL`
     - `REVISED_OFFICIAL`
     - `EXPERT_VERIFIED`
     - `AI_GENERATED_UNVERIFIED`
     - `UNAVAILABLE`
   - Enforces `paper_code_reference` validation against the parent paper's `paper_code` to prevent attaching an answer key from the wrong booklet series.
   - Supports multi-option accepted answers (`accepted_options: ["A", "C"]`) and cancelled/deleted questions (`is_cancelled: true`).

4. **`question_explanations`**
   - Grounded AI or human explanations remain in `PENDING_REVIEW` / `DRAFT` until approved and published (`exams:manage`).
   - **Contradiction Detection:** When Gemini cites an answer option that conflicts with the attached Official Answer Key, `contradicts_official_key` is automatically set to `True` so reviewers inspect discrepancies before publication.

---

## Intake, Extraction & Validation Report

- **Official Import (`POST /api/v1/admin/previous-papers/import`)** and **Direct PDF Upload (`POST /api/v1/admin/previous-papers/upload`)**.
- **Extraction (`POST /api/v1/admin/previous-papers/{paper_id}/extract`):** Runs deterministic regex/structure extraction (`deterministic_parse_questions_from_pages`) first, preserving exact numbering and options without rewriting stems, and invokes Gemini only when scanned/complex layout fallback is required. Produces a persisted `validation_report` highlighting:
  - `extracted_count` vs expected `question_count`
  - `missing_question_numbers`
  - `duplicate_question_numbers`
  - `questions_without_options`
  - `low_confidence_ocr_pages`

---

## Student Experience & Trends Analytics

- **PDF.js Split-Screen Viewer (`EnterprisePdfViewer.tsx`):** Displays official source PDFs with canvas rendering, zoom, fit width/page, thumbnail navigation, text search, fullscreen, page bookmarking, and iframe fallback.
- **Deterministic Historical Trends (`GET /api/v1/previous-questions/trends`):** Computes real year-over-year, subject-wise, and topic-frequency counts alongside exact duplicate question previews across verified papers — never inventing synthetic probabilities or fake frequency percentages.

