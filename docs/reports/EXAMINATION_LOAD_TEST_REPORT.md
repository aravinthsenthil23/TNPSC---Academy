# TNPSC AI Academy — Examination Load & Concurrency Test Report (Phase 5)

## 1. Test Methodology & Environment

- **Script:** `backend/app/scripts/load_test_exam_engine.py`
- **Execution Target:** FastAPI ASGI application (`app.main:app`) backed by an isolated temporary **PostgreSQL + asyncpg + pgvector** database (`pool_size=30`, `max_overflow=75`) inside the `tnpsc_backend` Docker container.
- **Simulated Student Flow (per concurrent user):**
  1. Authenticate (`POST /api/v1/auth/login`)
  2. Start examination (`POST /api/v1/mock-tests/{test_id}/start`)
  3. Fetch question snapshots (`GET /api/v1/attempts/{attempt_id}/questions`)
  4. Save 5 answers sequentially with monotonic `response_version` (`PUT /api/v1/attempts/{attempt_id}/answers/{qid}`)
  5. Submit & deterministically score attempt (`POST /api/v1/attempts/{attempt_id}/submit`)

## 2. Measured Results

| Concurrent Students | Wall Time (ms) | Errors | Start Avg / p95 / Max (ms) | Answer Save Avg / p95 / Max (ms) | Submit & Eval Avg / p95 / Max (ms) |
| --- | --- | --- | --- | --- | --- |
| **50** | `127,389.40` | `0` | `6,026.36` / `14,316.97` / `15,643.92` | `3,271.92` / `9,697.64` / `13,151.03` | `27,673.51` / `83,259.70` / `94,028.00` |
| **100** | `202,878.15` | `0` | `4,768.64` / `9,682.32` / `9,956.29` | `2,798.89` / `5,163.47` / `6,252.53` | `18,686.10` / `52,204.18` / `90,080.40` |

## 3. Observations & Bottleneck Analysis

- **Zero Failures:** Both `50` and `100` concurrent student scenarios completed with **`0` errors** (`200 OK` across all start, save, and submit calls) and zero database constraint or session errors.
- **Identified Bottleneck:** `submit_and_eval_latency` p95 (`83.26 s` at 50, `52.20 s` at 100) is dominated by synchronous inline execution of `_refresh_leaderboard(test_version_id)` inside `evaluate_attempt`, which is serialized per `test_version_id` via `asyncio.Lock` to prevent concurrent upsert collisions.
- **Scope Boundary:** This benchmark was executed at `50` and `100` concurrent users in a single-process ASGI Docker container. Higher-scale loads (`500`–`1,000+` concurrent exam takers) were **not** executed in this local environment.

## 4. Recommended Production Scaling Path

1. Offload `_refresh_leaderboard` from the synchronous `POST /submit` request path to a Celery worker / Redis Sorted Set (`ZADD`) to reduce `submit_and_eval_latency` p95 to sub-second deterministic scoring times.
2. Run multiple Uvicorn/Gunicorn workers behind Nginx with PgBouncer connection pooling for `500+` concurrent candidates.
