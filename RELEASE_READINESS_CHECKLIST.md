# TNPSC AI Academy — Release Readiness Checklist

- [x] Phases 1–10 implemented across Frontend, Backend, PostgreSQL (`0009_phase9_current_affairs (head)`), Redis, Celery, and MinIO.
- [x] Production `docker-compose.prod.yml` and `infrastructure/nginx/nginx.prod.conf` validated (`docker compose -f docker-compose.prod.yml config -q`).
- [x] GitHub Actions CI/CD workflow created (`.github/workflows/ci-cd.yml`) with PR checks and manual production approval gate.
- [x] Health probes (`/health`, `/health/live`, `/health/ready`, `/api/v1/health`, `/api/v1/ready`) verified.
- [x] Isolated PostgreSQL backup & restore verified (`144` tables restored cleanly).
- [x] Frontend `tsc -b --noEmit`, Vitest (`8` files, `26` tests), Vite production build (`2184` modules), and Playwright E2E (`19` passed, `5` skipped) passed.
- [x] `npm audit --omit=dev` shows `0` critical/high vulnerabilities (`1` moderate in `i18next`).
- [ ] **External Production Gate:** Authorized production domain/TLS certificates, SMTP relay credentials, and explicit release sign-off required prior to public launch.
