# TNPSC AI Academy — Analytics Data Quality & Governance

## 1. Automated Data Quality Checks (`GET /api/v1/admin/analytics/data-quality`)
Administrators (`ADMIN`, `SUPER_ADMIN`) can inspect real-time data quality indicators computed by `AnalyticsService`:
- **Unmapped Questions:** Published `QuestionBank` items missing `subject_id` or `topic_id` (which would otherwise be excluded from subject/topic mastery).
- **Orphaned / Unmapped Study Materials:** Published `StudyMaterial` items without a `topic_id` link (impacting the `available_content_completion` denominator).
- **Invalidated Attempts:** Count of `ExamAttempt` records marked `INVALIDATED` and excluded from analytics.
- **Pending / Failed Analytics Jobs:** Status counts from `analytics_jobs`.

## 2. Safeguards Against Misleading Analytics
- **Dual-Denominator Syllabus Progress:** Reports both `overall_syllabus_completion` (against all published syllabus topics) and `available_content_completion` (against topics that actually have published content).
- **Evidence Minimum (`MIN_TOPIC_EVIDENCE = 3`):** Prevents 1-question luck from classifying a topic as `MASTERED` or `PROFICIENT`.
- **CSV / Excel Formula Injection Protection:** `AnalyticsReportService` (`backend/app/services/analytics_report_service.py`) uses `sanitize_csv_cell()` to neutralize leading `=`, `+`, `-`, `@`, `\t`, `\r` characters before writing `.xlsx` cells.
- **Cross-Student Isolation:** Student endpoints (`/api/v1/analytics/me/*`) always bind to `ctx.user.id`; admin endpoints (`/api/v1/admin/analytics/*`) enforce `ADMIN`/`SUPER_ADMIN` RBAC.
