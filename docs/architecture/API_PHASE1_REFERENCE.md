# TNPSC AI Academy — Phase 1 API Reference (`/api/v1`)

## Health & Readiness
- `GET /api/v1/health` — Process liveness check (`200 OK`).
- `GET /api/v1/ready` — Dependency readiness probe covering PostgreSQL (+ `pgvector`), Redis, MinIO, and Gemini configuration (`200 OK` when ready, `503 Service Unavailable` if core dependencies are down).

## Authentication & Registration
- `POST /api/v1/auth/register` — Registers a student account in `pending_approval` status.
- `POST /api/v1/auth/login` — Authenticates email/password and returns a JWT Bearer token (`TokenResponse`).
- `GET /api/v1/auth/me` — Returns current authenticated user profile (`Authorization: Bearer <token>`).

## Administrator Approval Queue (RBAC: `admin`)
- `GET /api/v1/admin/users?status=pending_approval` — Paginated user list with optional status filter.
- `POST /api/v1/admin/users/{user_id}/approve` — Activates a pending account and emits a bilingual notification + audit log.
- `POST /api/v1/admin/users/{user_id}/reject` — Marks a pending account as `rejected` with optional reason.

## Notifications
- `GET /api/v1/notifications` — Lists latest bilingual notifications for the authenticated user.
- `POST /api/v1/notifications/{notification_id}/read` — Marks a notification as read.
