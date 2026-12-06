# Study Material Architecture — TNPSC AI Academy (Phase 4)

## Overview

Phase 4 establishes the structured study material authoring, grounded AI generation, version governance, rich-text sanitization, and bilingual delivery architecture on top of the Phase 3 TNPSC Syllabus Catalog (`exam_categories`, `syllabus_versions`, `exam_stages`, `exam_papers`, `subjects`, `units`, `topics`, `subtopics`) and verified Knowledge Base (`source_documents`, `document_versions`, `document_chunks`).

---

## Domain Model (`backend/app/models/learning.py`)

1. **`learning_content_categories`**
   - Seeds 17 official categories idempotently via Alembic (`0004_phase4_learning_library`) and startup seed (`DEFAULT_LEARNING_CATEGORIES`): Detailed Study Notes, Short Notes, Quick Revision Notes, Important Definitions, Key Facts, Important Dates, Historical Timelines, Mathematical Formulas, Tables & Comparisons, Diagrams, FAQs, Previous Year Questions, Practice Questions, Flashcards, Chapter Summaries, Reference Explanations, Exam Strategy Notes.
   - Configurable by administrators (`POST /api/v1/admin/content-categories`) with bilingual names (`name_en`, `name_ta`) and `default_sections`.

2. **`study_materials`**
   - Anchored strictly via foreign keys to `subjects.id`, optional `units.id`, `topics.id`, `subtopics.id`. Never duplicates the Phase 3 syllabus tree.
   - Stores `content_type`, `difficulty_level` (`BEGINNER` / `STANDARD` / `ADVANCED`), `language` (`ENGLISH` / `TAMIL` / `BILINGUAL`), `publication_status`, `is_downloadable`, and `current_published_version_id`.

3. **`study_material_versions`**
   - Immutable content snapshots enforcing monotonic `version_number` (`uq_study_material_ver`).
   - Editing an approved, published, or archived material automatically creates a new `DRAFT` version linked via `supersedes_version_id`, keeping live student views intact until explicit Admin re-publication.
   - Tracks `generation_method` (`MANUAL`, `GEMINI_GROUNDED`), `generation_mode`, `ai_model`, `ai_metadata`, `insufficient_source_flag`, and `coverage_verified`.

4. **`study_material_sources` & `study_material_exam_mappings`**
   - Associates each version with verified Phase 3 `source_documents`, `document_versions`, and `document_chunks` (`source_page_number`, `citation_label`) and maps materials to `syllabus_versions` / `exam_papers`.

---

## 5-Stage Editorial Governance Workflow

`DRAFT` → `UNDER_REVIEW` → `VERIFIED` → `PUBLISHED` → `ARCHIVED`

- **Content Managers (`content:manage`, `ai_content:review`):** Create materials, edit drafts, run grounded Gemini draft generation, restore historical versions, submit for review, and verify/reject with mandatory rejection notes.
- **Administrators (`exams:manage`):** Required for `publish` and `archive` transitions. Students only query materials where `publication_status == "PUBLISHED"` and `current_published_version_id` is set.

---

## Rich Text Security, Tamil Typography & Rendering

- **Backend Sanitization (`backend/app/services/html_sanitizer.py`):** Every write (`create_material`, `save_revision`, `generate_ai_draft`) passes HTML through `nh3.clean(...)` with a strict allowlist of safe structural tags (`h1`–`h4`, `p`, `ul`, `ol`, `li`, `table`, `thead`, `tbody`, `tr`, `th`, `td`, `blockquote`, `pre`, `code`, `mark`, `details`, `summary`, `img`, `a`), stripping `<script>`, `<iframe>`, inline `on*` handlers, and `javascript:` URLs.
- **Frontend Authoring (`RichTextEditor.tsx`):** Tiptap v3 editor with StarterKit, Tables, Highlight, Image URLs, Undo/Redo, LaTeX formula insertion, live KaTeX preview, and bilingual English/Tamil (`Noto Sans Tamil`) tabs.
- **Frontend Rendering (`SafeRichHtml.tsx` & `StudyReaderPage.tsx`):** Sanitizes HTML client-side via `DOMPurify.sanitize(...)`, renders inline `$...$` and display `$$...$$` formulas via KaTeX, and provides Focus Mode, EN/TA/Bilingual toggle, font/width adjustments, version-pinned highlights (`student_highlights`), private notes (`personal_notes`), bookmarks (`bookmarks`), explicit completion tracking (`reading_progress`), and student feedback reporting (`content_feedback`).

