# TNPSC AI Academy — Phase 8 Learning Effectiveness & Performance Evaluation

## 1. Evaluation Framework
Phase 8 tracks objective operational and learning indicators via `AdaptiveAdminService.get_dashboard()` (`GET /api/v1/admin/adaptive-learning/dashboard`) and `AdaptiveLearningDecision` audit records:
- **Plan Adoption & Completion:** `students_with_profiles`, `active_study_plans`, `total_scheduled_tasks`, `completed_tasks`, `average_plan_completion_rate`.
- **Evidence & Revision Health:** `overdue_revision_items`, `insufficient_evidence_gaps`, `adaptive_practice_sessions`, `flashcard_reviews`, `ai_coaching_requests`.

## 2. Measured Load & Reliability Performance
Executed via `docker compose exec -T backend python -m app.scripts.load_test_adaptive_learning` (`pool_size=20`, `max_overflow=30`):
| Scenario | Concurrent Users | Wall Time (ms) | Errors | Avg Latency (ms) | P95 Latency (ms) | Max Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `GET /api/v1/study-plans/tasks/today` + `GET /api/v1/adaptive-learning/next-action` | 100 | 33,337.32 | 0 | 15,049.06 | 23,911.88 | 26,188.35 |

## 3. Methodological Limitations
- Controlled longitudinal effectiveness (e.g., whether adaptive planning causes higher TNPSC mock test scores) cannot be concluded from observational or synthetic test data alone and requires prospective cohort evaluation once real student cohorts accumulate sufficient assessment history.
- Only the 100-concurrent-user scenario was measured in this environment; 500-user concurrency is not claimed without direct execution.
