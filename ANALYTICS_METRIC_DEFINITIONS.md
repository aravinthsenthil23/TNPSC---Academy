# TNPSC AI Academy — Analytics Metric Definitions

All metric definitions are persisted in `analytics_metric_definitions` via `AnalyticsService.ensure_metric_definitions()` using concurrency-safe PostgreSQL `ON CONFLICT (metric_key) DO NOTHING`.

| Metric Key | Metric Name | Version | Formula / Definition | Inclusion Rules | Exclusion Rules |
|---|---|---|---|---|---|
| `average_score` | Average Score Percentage | `v1.0` | Sum of normalized `ExamResult.percentage` divided by included tests | Latest effective (`is_latest=True`), published (`published_at IS NOT NULL`) `ExamResult` where `ExamAttempt.status != 'INVALIDATED'` | Invalidated attempts, unreleased results, superseded result revisions |
| `accuracy` | Objective Question Accuracy | `v1.0` | `(correct_count / (correct_count + incorrect_count)) * 100` | Evaluated objective questions with non-empty responses | Unanswered questions, invalidated attempts |
| `syllabus_coverage` | Syllabus Coverage Percentage | `v1.0` | `(completed_topics / applicable_topics) * 100` | Published syllabus version topics; separately reports `available_content_completion` denominator | Archived syllabus versions |
| `study_duration` | Validated Active Study Duration | `v1.0` | Sum of heartbeat-validated `active_seconds` across `LearningSession` records | `LearningSession` heartbeats within active visibility windows (`> 0` and capped per heartbeat gap at `300s`) | Raw login events or idle tab time beyond `300s` timeout |
| `topic_mastery` | Evidence-Based Topic Mastery | `mastery_v1` | `(accuracy * 0.70) + (exposure_score * 0.20) + (min(100, diff_avg) * 0.10)` | Published assessment breakdowns (`ResultQuestionBreakdown`) mapped to syllabus topics | Reading completion alone without assessment evidence |

## Subject Performance Classification Thresholds
- `INSUFFICIENT_DATA`: `< 3` assessed questions in the subject
- `STRONG`: Accuracy `>= 80%`
- `PROFICIENT`: Accuracy `>= 65%` and `< 80%`
- `DEVELOPING`: Accuracy `>= 45%` and `< 65%`
- `NEEDS_IMPROVEMENT`: Accuracy `< 45%`

## Educational Readiness Indicator (`readiness_v1`)
- **Insufficient Data Gate:** Requires `total_completed_tests >= 1` and `total_eligible_questions >= 3`; otherwise returns `INSUFFICIENT_DATA` (`0.0`).
- **Formula:**
  `readiness_score = round((overall_syllabus_completion * 0.25) + (overall_accuracy * 0.35) + (mastered_topic_ratio * 0.25) + (min(100.0, current_streak * 15.0) * 0.15), 2)`
- **Bands:**
  - `>= 80`: `MOCK_TEST_READY`
  - `>= 65`: `ADVANCED_PREPARATION`
  - `>= 45`: `DEVELOPING_READINESS`
  - `>= 25`: `BUILDING_FOUNDATION`
  - `< 25`: `EARLY_PREPARATION`
- **Disclaimer:** Educational guidance metric only — not a statistical prediction of TNPSC selection or rank.
