# TNPSC AI Academy — Spaced Repetition & Revision Guide (`sr_interval_v1`)

## 1. Transparent Interval Scheduler
Implemented in `SpacedRepetitionService` (`backend/app/services/spaced_repetition_service.py`) with configurable default intervals `[1, 3, 7, 14, 30]` days:
- `AGAIN`: Resets interval to `1` day, increments `lapse_count`, reduces `ease_factor` (floor `1.3`), sets status `LEARNING`.
- `HARD`: Modest `1.2x` interval growth, reduces `ease_factor` by `0.1`, sets status `REVIEWED`.
- `GOOD`: Advances to the next higher default interval (or `interval * ease_factor`).
- `EASY`: Advances two steps (or `interval * (ease_factor + 0.3)`), increases `ease_factor` (cap `3.0`).

## 2. Reliability & Integrity Controls
- **Idempotency:** `RevisionReviewEvent` enforces `UniqueConstraint("revision_schedule_id", "idempotency_key", name="uq_revision_idempotency")` so duplicate clicks or retries never advance the schedule twice.
- **Overdue Backlog Management:** `get_revision_dashboard(daily_limit=25)` prioritizes `overdue` then `due_today` items and surfaces `backlog_overflow` + `backlog_note` without deleting overdue items.
- **Mistake Notebook Sync:** Open `StudentMistake` entries are automatically synced into `revision_schedules` and are not auto-resolved merely by viewing explanations.
