# TNPSC AI Academy — Deterministic Study Scheduling Algorithm (`scheduler_v1`)

## 1. Separation of Concerns
The Python backend (`StudyPlannerService` in `backend/app/services/study_planner_service.py`) owns all calendar dates, capacity limits, overlap checks, and rest-day enforcement. Gemini never writes directly to active schedules.

## 2. Hard Constraints Enforced
1. **Daily Capacity:** Scheduled tasks never exceed `daily_available_minutes` on any day.
2. **No Overlapping Tasks:** Every scheduled slot includes a 10-minute buffer during generation, and `reschedule_task()` rejects overlapping `[scheduled_start, scheduled_end)` intervals (`409 Conflict`).
3. **Rest Day Protection:** Days in `StudentLearningProfile.rest_days` (`0=Mon`..`6=Sun`) are excluded during generation and rejected during rescheduling (`422 ValidationError`).
4. **Examination Deadline:** Plans and rescheduled tasks cannot extend past `target_exam_date` when configured.
5. **Locked & Completed Task Preservation:** Locked tasks (`is_locked=True`) and `COMPLETED` tasks cannot be moved or overwritten during rescheduling or replanning.
6. **Capacity Honesty:** When required topic tasks exceed `available_study_minutes`, `StudyPlanVersion.capacity_warning` and `unscheduled_requirements` explicitly disclose the shortfall.
