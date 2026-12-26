# TNPSC AI Academy — AI Learning Coach Guide

## 1. Typed Context & Security Boundaries
`LearningCoachService` (`backend/app/services/learning_coach_service.py`) exposes coach endpoints under `/api/v1/copilot/*`:
- `POST /api/v1/copilot/learning-coach`
- `POST /api/v1/copilot/study-plan-preview`
- `POST /api/v1/copilot/replanning-preview`

Before calling Gemini (`AIService.generate_structured` with `StructuredCoachOutput`), the service:
1. Enforces `PermissionKey.ACCESS_AI_COPILOT` and blocks access (`403 Forbidden`) when a formal `ExamAttempt` is `IN_PROGRESS`.
2. Gathers deterministic typed context (`gather_typed_context`) scoped strictly to `student_id`, excluding PII (no email, mobile number, or private notes).
3. Requires explicit student approval for any plan or replanning preview—Gemini cannot directly modify active schedules.

## 2. Deterministic Fallback
When `GEMINI_API_KEY` is unconfigured or the Gemini call fails, `LearningCoachService.coach()` returns a structured `deterministic-fallback` response grounded in the student's actual `today_summary`, `revision_queue`, `top_priorities`, and `next_best_action`.
