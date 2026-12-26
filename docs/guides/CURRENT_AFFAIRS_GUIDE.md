# TNPSC AI Academy — Current Affairs & Notifications Guide

## 1. Current Affairs Intelligence (`current_affairs_service.py`)
- **Official Source Registry:** Administrators register official sources (`PIB`, `TN_GOV`, `OFFICIAL_TNPSC`, `RBI`, `ISRO`, etc.) in `current_affairs_sources` and trigger manual or Celery-scheduled RSS synchronization (`sync_current_affairs_sources_task`).
- **Duplicate & Date Integrity:** Every article stores a SHA-256 `content_checksum` and separates `original_published_date` from `event_date`.
- **Human-Reviewed Gemini Drafts:** `POST /api/v1/admin/current-affairs/articles/{id}/generate-draft` generates bilingual summaries, explanations, key facts, and revision points; articles remain `DRAFT`/`PENDING_REVIEW` until explicitly verified and published via `POST /api/v1/admin/current-affairs/articles/{id}/review`.
- **Monthly Compilation PDF:** `GET /api/v1/current-affairs/compilations/{year}/{month}/pdf` renders verified published articles into a downloadable PDF via PyMuPDF.

## 2. Enterprise Notification Center (`notifications.py`)
- **In-App & Preferences:** Supports unread counts, `PATCH /api/v1/notifications/{id}/read`, `POST /api/v1/notifications/read-all`, `GET/PUT /api/v1/notifications/preferences` (in-app/email toggles, `Asia/Kolkata` quiet hours, disabled categories), and admin broadcasts (`POST /api/v1/notifications/announcements`).
