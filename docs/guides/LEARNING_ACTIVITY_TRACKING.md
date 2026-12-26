# TNPSC AI Academy — Learning Activity & Streak Tracking

## 1. Heartbeat-Validated Learning Sessions (`learning_sessions`)
Raw login timestamps or idle browser tabs are **excluded** from study duration metrics. Instead, clients use three endpoints in `backend/app/api/v1/endpoints/analytics.py`:
1. `POST /api/v1/learning/sessions/start` — Creates a `LearningSession` (`resource_type`, optional `resource_id`, `started_at`, `last_heartbeat_at`, `status="ACTIVE"`).
2. `POST /api/v1/learning/sessions/{session_id}/heartbeat` — Updates `last_heartbeat_at`. When `is_visible=True`, adds `min(elapsed_seconds, 300)` to `active_seconds`, capping idle gaps at `300s` (5 minutes).
3. `POST /api/v1/learning/sessions/{session_id}/end` — Marks session `COMPLETED`, sets `ended_at`, and triggers `recompute_daily_activity_and_streak()`.

## 2. IST Timezone Daily Aggregation (`student_daily_activity`)
All activity dates are normalized to **`Asia/Kolkata` (IST)** (`_to_ist_date(dt)`).
For each student and date, `AnalyticsService.recompute_daily_activity_and_streak()` aggregates:
- `active_study_seconds`: sum of validated `LearningSession.active_seconds`
- `completed_materials`: count of `ReadingProgress` completions on that IST date
- `completed_tests`: count of eligible submitted `ExamAttempt`s on that IST date
- `flashcard_reviews`: count of `FlashcardReview` events on that IST date

## 3. Qualifying Learning Day & Streak (`streak_v1`)
A calendar day in `Asia/Kolkata` is marked `qualifying_learning_day = True` when the student meets any qualifying learning threshold on that date (e.g., validated active study time, completed test, completed material, or flashcard review).
`StudentStreak` (`student_streaks`) stores `current_streak`, `longest_streak`, `last_qualifying_date`, and `calculation_version="streak_v1"`.
