# TNPSC AI Academy — Phase 7 Analytics Performance Report

## 1. Load Test Methodology
- **Script:** `backend/app/scripts/load_test_analytics.py`
- **Execution Command:** `docker compose exec -T backend python -m app.scripts.load_test_analytics`
- **Target Endpoint:** `GET /api/v1/analytics/me/dashboard` (authenticated student sessions via ASGI `AsyncClient` against live PostgreSQL + Redis containers)
- **Pool Configuration:** `pool_size=20`, `max_overflow=30`, `pool_timeout=60` (respecting PostgreSQL `max_connections=100`)

## 2. Measured Results
| Scenario | Concurrent Users | Wall Time (ms) | Errors | Avg Latency (ms) | P95 Latency (ms) | Max Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Student Dashboard (`GET /api/v1/analytics/me/dashboard`) | 100 | 59,542.35 | 0 | 28,272.63 | 31,514.13 | 46,415.92 |

## 3. Concurrency Hardening Applied
- During initial 100-concurrent-user testing, `AnalyticsService.ensure_metric_definitions()` hit a PostgreSQL `UniqueViolationError` on `ix_analytics_metric_definitions_metric_key` when concurrent requests checked and inserted seed rows simultaneously.
- Resolved by switching `ensure_metric_definitions()` to PostgreSQL `INSERT ... ON CONFLICT (metric_key) DO NOTHING`, resulting in **0 errors** across all 100 concurrent dashboard requests.
- **Note:** Only the 100-concurrent-user scenario was executed in this environment; higher concurrency tiers (e.g., 500 users) are not claimed without direct measurement.
