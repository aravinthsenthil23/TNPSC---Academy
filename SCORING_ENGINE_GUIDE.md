# TNPSC AI Academy — Deterministic Scoring Engine Guide (Phase 5)

## 1. Zero AI Dependency

`ExamEngineService.evaluate_attempt` in `backend/app/services/exam_engine_service.py` executes **100% deterministically** using Python `decimal.Decimal` (`ROUND_HALF_UP`, 2 decimal places via `_q2()`) without calling any external AI service.

## 2. Objective Question Evaluation Rules

| Question Type | Evaluation Logic |
| --- | --- |
| `SINGLE_MCQ`, `TRUE_FALSE`, `ASSERTION_REASON`, `STATEMENT_BASED`, `PASSAGE_BASED` | Exact match of `selected_option` against `correct_option_labels[0]` (case-insensitive trimmed). |
| `MULTIPLE_SELECT` | Exact set match (`selected_set == correct_set`); supports optional `partial_marking` (`correct_marks * (len(matched) / len(correct_set))` when no wrong option selected). |
| `CHRONOLOGICAL_ORDER`, `MATCH_THE_FOLLOWING` | Ordered sequence / pair-map comparison (`selected_order == expected_sequence` or `selected_pairs == match_pairs`). |
| `FILL_IN_THE_BLANK`, `SHORT_ANSWER` | Case-insensitive trimmed match against `accepted_answers` list. |
| `NUMERICAL` | `abs(Decimal(selected_numeric) - Decimal(numeric_answer)) <= Decimal(numeric_tolerance)`. |
| `DESCRIPTIVE` | Deferred to human evaluation (`DescriptiveSubmission.evaluation_status="PENDING"`), setting `ExamResult.evaluation_status="AWAITING_MANUAL_EVALUATION"` until graded. |

## 3. Negative Marking & Unanswered Handling

- Unanswered (`response_data` empty / no `AttemptAnswer`): `0.00` marks, `unanswered_count += 1`.
- Correct: `+marks_per_question`, `correct_count += 1`.
- Incorrect: `-negative_marks` (subtracted cleanly via `Decimal`), `incorrect_count += 1`.
- Percentage: `(total_marks / maximum_marks) * 100` (clamped at `Decimal("0.00")` floor if negative total).
- Accuracy: `(correct_count / (correct_count + incorrect_count)) * 100` (if attempted > 0).

## 4. Section & Question Breakdowns + Mistake Notebook

- Generates `ResultSectionBreakdown` per `TestSection` (marks, max, accuracy, qualification status).
- Generates `ResultQuestionBreakdown` per question snapshot.
- Automatically records/updates `StudentMistake` rows for incorrect/skipped questions (`mistake_count`, `mastery_status`) so students can review weaknesses in `StudentLeaderboardAndMistakesPage.tsx`.

## 5. Auditable Regrading

- Updating an answer key or scoring rule and invoking `regrade_test_version` marks previous `ExamResult.is_latest = False`, creates a new `ExamResult` with incremented `version_number`, and records `ResultRevisionHistory` (`previous_result_id`, `revised_result_id`, `revision_reason`, `approved_by`).
