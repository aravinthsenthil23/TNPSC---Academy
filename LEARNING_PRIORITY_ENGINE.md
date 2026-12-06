# TNPSC AI Academy — Learning Priority Engine (`priority_v1`)

## 1. Configurable Scoring Formula
Implemented in `AdaptiveEngineService.calculate_topic_priorities()` (`backend/app/services/adaptive_engine_service.py`):
```text
Priority Score =
  (knowledge_gap * W_gap)
+ (syllabus_relevance * W_syl)
+ (revision_urgency * W_rev)
+ (exam_deadline_pressure * W_dl)
+ (recurring_mistakes * W_mis)
+ (prerequisite_importance * W_pre)
```
Default weights (`DEFAULT_PRIORITY_WEIGHTS`): `25%` Knowledge Gap, `20%` Syllabus Relevance, `20%` Revision Urgency, `15%` Examination Deadline Pressure, `10%` Recurring Mistakes, `10%` Prerequisite Importance.
Administrators can version and activate custom weights via `POST /api/v1/admin/adaptive-learning/configurations`, which enforces `sum(weights) == 100%`.

## 2. Priority Levels & Missing Evidence Handling
- Unassessed topics (`evidence_sample_size == 0`) are assigned `NOT_ASSESSED` (neutral `knowledge_gap=50.0`) so they are **never** misclassified as weak solely due to missing evidence.
- Assessed topics map to: `CRITICAL` (`>= 75`), `HIGH` (`>= 60`), `MEDIUM` (`>= 40`), `LOW` (`< 40`).
- Every score stores `component_scores`, `supporting_evidence`, and `algorithm_version="priority_v1"` in `learning_priority_scores`.
