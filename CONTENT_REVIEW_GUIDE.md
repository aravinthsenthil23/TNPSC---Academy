# Content Review & Governance Guide — TNPSC AI Academy (Phase 4)

## Editorial Governance Policy

1. **Mandatory Human Gate:** Neither AI-generated study materials nor AI-generated PYQ explanations can reach students automatically. All AI outputs enter `DRAFT` / `PENDING_REVIEW`.
2. **RBAC Enforcement (`backend/app/models/rbac.py` & `backend/app/api/v1/endpoints/admin_learning.py`):**
   - `CONTENT_MANAGER` (`content:manage`, `ai_content:review`, `pyq:manage`): Create drafts, edit bilingual content, trigger AI drafts, submit for review, approve (`VERIFIED`), or reject (with required reviewer notes), extract PYQs, and attach official answer keys.
   - `ADMIN` / `SUPER_ADMIN` (`exams:manage`): Required for `PUBLISH` and `ARCHIVE` transitions across study materials, PYQ papers, official explanations, and flashcard decks.

---

## Study Material Verification Checklist

Before approving or publishing a `StudyMaterialVersion`:
- Check `insufficient_source_flag`: ensure verified KB sources (`StudyMaterialSource`) back all factual/constitutional claims.
- Verify KaTeX math expressions (`$...$`, `$$...$$`) and comparison tables in Live KaTeX Preview.
- Confirm bilingual parity (`content_en` and `content_ta`) when `language="BILINGUAL"`.
- Ensure `coverage_verified` is confirmed upon approval.

---

## Version Immutability & Rollback

- Saving edits on an already `VERIFIED`, `PUBLISHED`, or `ARCHIVED` material automatically allocates a new `DRAFT` version (`version_number + 1`) linked via `supersedes_version_id`.
- Reviewers can restore any historical version cleanly via `POST /api/v1/admin/study-materials/{material_id}/restore`, creating a new immutable draft snapshot from the selected historical version.

---

## Student Feedback Resolution Queue

Students can flag inaccuracies, Tamil translation errors, broken tables/formulas, or official answer key discrepancies from the reader (`POST /api/v1/content-feedback`).
Reviewers manage reported items in **Study Materials Studio → Feedback Queue** (`POST /api/v1/admin/content/feedback/{feedback_id}/resolve`), transitioning items through `OPEN` → `IN_REVIEW` → `RESOLVED` or `REJECTED` with auditable notes and timestamps.

