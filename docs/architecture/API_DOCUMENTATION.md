
## Phases 9–12 — Current Affairs, Notifications, Enterprise Admin & Health APIs

- **Health Probes:** `GET /health`, `GET /health/live`, `GET /health/ready`, `GET /api/v1/health`, `GET /api/v1/ready`.
- **Current Affairs (Student, `ACCESS_STUDENT_LEARNING`):** `GET /api/v1/current-affairs/articles`, `GET /api/v1/current-affairs/quizzes`, `GET /api/v1/current-affairs/compilations/{year}/{month}/pdf`.
- **Current Affairs (Admin/Content Manager):** `GET / POST /api/v1/admin/current-affairs/sources`, `POST /api/v1/admin/current-affairs/sources/{source_id}/sync`, `GET / POST /api/v1/admin/current-affairs/articles`, `POST /api/v1/admin/current-affairs/articles/{article_id}/generate-draft`, `POST /api/v1/admin/current-affairs/articles/{article_id}/review`, `POST /api/v1/admin/current-affairs/quizzes`.
- **Notification Preferences & Broadcasts:** `GET / PUT /api/v1/notifications/preferences`, `POST /api/v1/notifications/announcements`.
- **Enterprise Admin (`ADMIN`/`SUPER_ADMIN`):** `GET /api/v1/admin/enterprise/executive-dashboard`, `GET /api/v1/admin/enterprise/roles-permissions`, `GET /api/v1/admin/enterprise/audit-logs`.

