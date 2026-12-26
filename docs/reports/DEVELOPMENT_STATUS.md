
## Phases 9–12 — Current Affairs, Enterprise Admin, Security & Production Readiness (Completed)
- [x] **Phase 9:** `current_affairs_sources`, `current_affairs_articles`, `current_affairs_quizzes`, `current_affairs_quiz_questions`, `current_affairs_compilations`, `notification_preferences` (`0009_phase9_current_affairs`), Celery sync task, PyMuPDF monthly PDF, `CurrentAffairsPage`, `StudentSettingsPage`, `AdminCurrentAffairsPage`.
- [x] **Phase 10:** `AdminPortalService` + `/api/v1/admin/enterprise/*` (Executive Dashboard telemetry, Roles & Permissions, Audit Logs) integrated into `AdminOverviewPage`.
- [x] **Phase 11 & 12:** Root `/health`, `/health/live`, `/health/ready` probes, `HTTP_422_UNPROCESSABLE_CONTENT` warning fix, `docker-compose.prod.yml`, `nginx.prod.conf`, `.github/workflows/ci-cd.yml`, `backup_postgres.sh`/`restore_postgres.sh` verified (`144` tables restored cleanly), Vitest (`8` files, `26` passed), Vite build (`2184` modules), Playwright E2E (`19` passed, `5` skipped).

