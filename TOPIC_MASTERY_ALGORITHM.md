# TNPSC AI Academy — Topic Mastery Algorithm (`mastery_v1`)

## 1. Evidence Foundation
Topic mastery is strictly **assessment-evidence-based** and computed by `AnalyticsService.recalculate_subject_and_topic_mastery()` (`backend/app/services/analytics_service.py`). Reading a study material alone does **not** mark a topic as `PROFICIENT` or `MASTERED`.

## 2. Inputs
For each eligible `ExamResult` (`is_latest=True`, `published_at IS NOT NULL`, `ExamAttempt.status != 'INVALIDATED'`):
- `ResultQuestionBreakdown` rows are joined to `AttemptQuestionSnapshot` and `QuestionBank` (`subject_id`, `topic_id`, `difficulty_level`).
- Each answered question contributes to `attempted`, `correct` (if `is_correct == True`), and `diff_weights`.

## 3. Score Formula (`mastery_v1`)
Let:
- `acc = (correct / attempted) * 100.0` (if `attempted > 0`, else `0.0`)
- `exposure_score = min(100.0, (sample_size / 10.0) * 100.0)` where `sample_size = attempted`
- `diff_avg = (sum(diff_weights) / len(diff_weights)) * 100.0` (if `diff_weights`, else `0.0`)

Then:
```text
mastery_score = round((acc * 0.70) + (exposure_score * 0.20) + (min(100.0, diff_avg) * 0.10), 2)
```

## 4. Mastery Status Classification
- `NOT_ASSESSED`: `sample_size == 0`
- `BEGINNER`: `0 < sample_size < MIN_TOPIC_EVIDENCE` (`3` questions)
- `MASTERED`: `mastery_score >= 82.0` and `sample_size >= 6`
- `PROFICIENT`: `mastery_score >= 65.0`
- `DEVELOPING`: `mastery_score >= 45.0`
- `NEEDS_REVISION`: `mastery_score < 45.0`

## 5. Audit History (`topic_mastery_history`)
Whenever a topic's `mastery_status` changes or `abs(previous_score - mastery_score) >= 0.5`, a row is appended to `topic_mastery_history` with `previous_status`, `new_status`, `previous_score`, `new_score`, `supporting_evidence`, and `algorithm_version="mastery_v1"`.
