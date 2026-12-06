# TNPSC AI Academy — Adaptive Practice Guide (`adaptive_practice_v1`)

## 1. Isolation from Formal Mock Exams
`AdaptivePracticeService` (`backend/app/services/adaptive_practice_service.py`) uses `adaptive_practice_sessions` and `adaptive_practice_responses`, keeping practice results completely separate from formal `ExamAttempt` / `LeaderboardEntry` rankings. It is a deterministic difficulty-stepping practice mode, not a calibrated psychometric CAT.

## 2. Question Selection & Difficulty Progression
- Selects only `PUBLISHED` `QuestionBank` items with `current_published_version_id`.
- Prevents duplicate questions within the same session via `exclude_ids` and `UniqueConstraint("session_id", "question_version_id")`.
- Difficulty ladder: `EASY` -> `MEDIUM` -> `HARD` -> `ADVANCED`.
- After `min_questions_before_shift` (default `2`) consecutive `CORRECT` responses, difficulty steps up; after `2` consecutive `INCORRECT` responses, difficulty steps down, recording an `AdaptiveLearningDecision` audit entry.
- Incorrect responses link to published `StudyMaterial` for that topic (if available) and record an entry in `StudentMistake`.
