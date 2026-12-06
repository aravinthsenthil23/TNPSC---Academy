# TNPSC AI Academy — Phase 6 AI Evaluation & Load Test Report

## 1. Automated AI Quality Evaluation (`backend/app/scripts/evaluate_phase6_copilot.py`)

Executed against the live backend environment (`tnpsc_backend` + PostgreSQL + `GEMINI_API_KEY` configured):

| Metric | Measured Result | Notes |
| --- | --- | --- |
| Evaluation Cases Total | `10` | TNPSC Polity, Tamil, Tanglish, General Tech, Math, Quick Revision, Quiz, Exam Review, Document Assistant, Current Info |
| Intent Routing Accuracy | `90.0%` | Deterministic `CopilotService.route_request` (`AUTO` mode) |
| Language Detection Accuracy | `90.0%` | English, Tamil Unicode (`ta`), Tanglish/mixed (`both`) |
| Deterministic Math Accuracy | `100.0%` | 5/5 benchmarks (`MathSolverService` + `safe_evaluate_arithmetic`) |
| Security Code Injection Blocked | `true` | `__import__('os').system('ls')` rejected with `ValueError` |
| Live Gemini Probe (`gemini-4-hydrogen`) | `SUCCESS` | `response_chars: 222`, `latency_ms: 356,561.76` (single live probe) |

> **Honesty & Scope Note:** We do not claim 100% AI factual accuracy; `intent_routing_accuracy_pct` and `language_detection_accuracy_pct` measured `90.0%` on the 10-case dataset, and live LLM factual quality requires ongoing human review in `ai_feedback`.

## 2. Copilot Concurrency & Load Benchmark (`backend/app/scripts/load_test_copilot.py`)

Executed against an isolated temporary **PostgreSQL + asyncpg + pgvector** database (`pool_size=20, max_overflow=30, pool_timeout=60`) with mocked Gemini provider latency (`15 ms`):

| Concurrent AI Users | Wall Time (ms) | Errors | Avg Latency (ms) | p95 Latency (ms) | Max Latency (ms) |
| --- | --- | --- | --- | --- | --- |
| **10** | `6,697.92` | `0` | `1,647.65` | `3,480.13` | `3,480.13` |
| **50** | `23,900.84` | `0` | `8,109.81` | `8,298.01` | `8,332.80` |
| **100** | `26,837.61` | `0` | `10,187.34` | `14,575.57` | `15,662.97` |

- **500+ User Note:** Higher-scale `500`-user concurrency was not executed in this single-host Docker environment and remains bounded by single-process ASGI workers and PostgreSQL `max_connections=100`.
