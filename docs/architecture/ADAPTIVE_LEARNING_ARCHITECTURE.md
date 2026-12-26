# TNPSC AI Academy — Phase 8 Adaptive Learning Architecture

## 1. Overview
Phase 8 transforms TNPSC AI Academy into an adaptive personal training academy answering five core student questions:
1. What should I study today?
2. Which topics should I prioritize?
3. When should I revise previously studied topics?
4. How can I improve my weak subjects?
5. How should I organize my preparation before the examination?

## 2. Modular Service Layers (`backend/app/services/`)
- `learning_profile_service.py` (`LearningProfileService`): Student learning profile, availability slot validation, rest days, and real-data-driven `LearningGoal` progress.
- `adaptive_engine_service.py` (`AdaptiveEngineService`): Knowledge gap identification, configurable topic priority scoring (`priority_v1`), Next Best Action engine, and adaptation decision audit trail (`adaptive_v1`).
- `study_planner_service.py` (`StudyPlannerService`): Deterministic study plan generation (`scheduler_v1`), capacity validation, hard-constraint scheduling, task lifecycle, `Asia/Kolkata` calendar, `.ics` export, and missed-task dynamic replanning.
- `spaced_repetition_service.py` (`SpacedRepetitionService`): Interval-based spaced repetition (`sr_interval_v1`), idempotent review events, flashcard review integration, and mistake notebook recovery.
- `adaptive_practice_service.py` (`AdaptivePracticeService`): Difficulty-adaptive practice (`adaptive_practice_v1`) strictly isolated from comparable formal mock exam rankings.
- `learning_coach_service.py` (`LearningCoachService`, `AdaptiveAdminService`): Typed-tool Gemini Personal Learning Coach with deterministic fallback, plus versioned admin configurations and study plan templates.
- `backend/app/workers/celery_app.py`: Idempotent background tasks `recalculate_adaptive_learning_task` and `process_due_revisions_and_missed_tasks`.
