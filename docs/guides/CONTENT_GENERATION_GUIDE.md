# AI Content Generation Guide — TNPSC AI Academy (Phase 4)

## Grounded Gemini Architecture

All AI-assisted drafting in Phase 4 uses the centralized Phase 3 `AIService` (`backend/app/services/ai_service.py` built on the official `google-genai` SDK) paired with `RAGRetrievalService` (`pgvector` hybrid retrieval).

- **No Direct Frontend AI Calls:** All Gemini requests occur server-side within `StudyMaterialService.generate_ai_draft` and `PYQService.generate_explanations`.
- **Published Knowledge Grounding (`allow_unpublished=False`):** Gemini prompts are strictly grounded on top-ranked verified, published KB chunks (`document_chunks`). If zero verified chunks match the target topic, `insufficient_source_flag=True` is set and a clear warning notice is stored rather than fabricating facts.
- **Structured Pydantic Output:** AI responses are validated through `GeneratedStudyMaterialOutput` (study notes) and `GeneratedExplanationOutput` (PYQ explanations), compiled into HTML, and sanitized via `nh3`.

---

## Single-Topic Generation Modes

Supported modes selectable in Admin Study Materials Studio and `POST /api/v1/admin/study-materials/{material_id}/generate`:
- `STANDARD_STUDY_NOTES`
- `BEGINNER_EXPLANATION`
- `ADVANCED_TNPSC_PREP`
- `QUICK_REVISION`
- `BILINGUAL`

Supported languages: `ENGLISH`, `TAMIL`, `BILINGUAL`.
Every generated version is stored in `study_material_versions` with `review_status="DRAFT"`, `generation_method="GEMINI_GROUNDED"`, attached `StudyMaterialSource` citations, and AI model metadata.

---

## Bulk AI Generation Queue (`ContentGenerationJob`)

- Triggered via `POST /api/v1/admin/content-generation/jobs` and executed asynchronously via Celery worker task `generate_bulk_content_task` (`backend/app/workers/celery_app.py`).
- **Duplicate Guard:** Topics that already have a `StudyMaterial` with the requested `content_type` are skipped (`skipped_duplicates += 1`) instead of overwriting human work.
- **Progress, Cancellation & Retries:** Supports real-time tracking (`total_items`, `completed_items`, `failed_items`, `skipped_duplicates`, `token_usage`, `estimated_cost`), graceful cancellation (`POST /api/v1/admin/content-generation/jobs/{job_id}/cancel`), and retry (`POST /api/v1/admin/content-generation/jobs/{job_id}/retry`).

