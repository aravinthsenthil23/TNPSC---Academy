"""Eligibility and transparent selection rules for scored previous-year practice."""

from collections import defaultdict

from app.models.question_bank import QuestionBank, QuestionVersion


def eligible_version(question: QuestionBank) -> QuestionVersion | None:
    version = next(
        (v for v in question.versions if v.id == question.current_published_version_id), None
    )
    if question.publication_status != "PUBLISHED" or version is None:
        return None
    return verified_scoring_version(question.question_type, version)


def verified_scoring_version(question_type: str, version: QuestionVersion) -> QuestionVersion | None:
    """Check an immutable version before admitting it to a new scored attempt."""
    if (
        version.verification_status != "VERIFIED"
        or version.published_at is None
        or not (version.question_text_en or version.question_text_ta)
        or not version.answer_keys
    ):
        return None
    # The scoring engine uses the latest key, so a pending replacement must block selection.
    key = version.answer_keys[0]
    if key.verification_status != "VERIFIED" or key.is_cancelled or not key.accepted_answers:
        return None
    if question_type not in {"SINGLE_MCQ", "MULTIPLE_ANSWER", "ASSERTION_REASON", "STATEMENT_BASED", "MATCH_FOLLOWING", "TRUE_FALSE"}:
        return None
    labels = {o.option_label for o in version.options if o.option_text_en or o.option_text_ta}
    minimum_options = 2 if question_type == "TRUE_FALSE" else 4
    if len(labels) < minimum_options or len(labels) != len(version.options):
        return None
    if not set(key.accepted_answers).issubset(labels):
        return None
    if question_type != "MULTIPLE_ANSWER" and len(key.accepted_answers) != 1:
        return None
    return version


def select_previous_year_questions(pool: list[QuestionBank], count: int) -> list[QuestionBank]:
    """Balance represented topics, taking the most recent reviewed PYQs within each topic."""
    buckets: dict[str, list[QuestionBank]] = defaultdict(list)
    for question in sorted(pool, key=lambda q: (-(q.previous_exam_year or 0), q.question_code)):
        buckets[str(question.topic_id or question.subject_id or "unclassified")].append(question)
    chosen: list[QuestionBank] = []
    while buckets and len(chosen) < count:
        for topic in list(buckets):
            chosen.append(buckets[topic].pop(0))
            if not buckets[topic]:
                del buckets[topic]
            if len(chosen) == count:
                break
    return chosen
