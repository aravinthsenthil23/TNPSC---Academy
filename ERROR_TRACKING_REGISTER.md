# TNPSC AI Academy — Error Tracking Register

| Issue ID | Module | Severity | Error Description | Root Cause | Affected Files | Status | Verification |
|---|---|---|---|---|---|---|---|
| ERR-001 | Health Probes | LOW | Root `/health`, `/health/live`, `/health/ready` paths not mounted. | Health router only mounted under `/api/v1`. | `backend/app/main.py` | FIXED | `test_phase9_10_enterprise.py` (`200 OK`) |
| ERR-002 | Exception Handling | LOW | `StarletteDeprecationWarning` for `HTTP_422_UNPROCESSABLE_ENTITY`. | Starlette deprecated `HTTP_422_UNPROCESSABLE_ENTITY`. | `backend/app/core/exceptions.py` | FIXED | Pytest `0` 422 warnings |
| ERR-003 | Student Settings | MEDIUM | `/dashboard/settings` rendered `ModuleWorkspacePage` placeholder. | Phase 1 placeholder. | `frontend/src/App.tsx`, `StudentSettingsPage.tsx` | FIXED | `Phase9_10.test.tsx`, `phase9_10.spec.ts` |
| ERR-004 | Current Affairs | HIGH | `/dashboard/current-affairs` and `/admin/current-affairs` disabled placeholders. | Phase 9 unimplemented. | Phase 9 backend/frontend modules | FIXED | `test_phase9_10_enterprise.py`, `Phase9_10.test.tsx`, `phase9_10.spec.ts` |
| ERR-005 | CI/CD & Backups | MEDIUM | `.github/workflows` and tested backup/restore scripts missing. | Phase 12 unimplemented. | `.github/workflows/ci-cd.yml`, `scripts/backup_postgres.sh`, `scripts/restore_postgres.sh` | FIXED | Isolated restore test (`144` tables, `0` errors) |
| ERR-006 | Enterprise Admin | HIGH | `AdminPortalService` referenced `TestTemplate.lifecycle_status` and `AuditLog.actor_id`. | Column names are `TestTemplate.status` and `AuditLog.actor_user_id`. | `backend/app/services/admin_portal_service.py` | FIXED | `test_phase9_10_enterprise.py` PASSED |
