"""Regression checks for exclusion of unreviewed or unscoreable practice items."""

from datetime import datetime, timezone
from types import SimpleNamespace as Row
import uuid

import pytest

from app.services.practice_selection import eligible_version, select_previous_year_questions


def question():
    version = Row(
        id=uuid.uuid4(), verification_status="VERIFIED", published_at=datetime.now(timezone.utc),
        question_text_en="Reviewed question", question_text_ta=None,
        options=[Row(option_label=x, option_text_en=x, option_text_ta=None) for x in "ABCD"],
        answer_keys=[Row(verification_status="VERIFIED", is_cancelled=False, accepted_answers=["A"])],
    )
    return Row(
        publication_status="PUBLISHED", current_published_version_id=version.id,
        versions=[version], question_type="SINGLE_MCQ", previous_exam_year=2025,
        question_code="Q1", topic_id="topic-a", subject_id=None,
    )


def test_only_current_published_version_is_used():
    q = question()
    published = q.versions[0]
    q.versions.insert(0, Row(id=uuid.uuid4(), verification_status="PENDING_REVIEW"))
    assert eligible_version(q) is published
    q.current_published_version_id = None
    assert eligible_version(q) is None


@pytest.mark.parametrize("change", ["pending", "cancelled", "missing", "unknown", "multi", "blank_option"])
def test_invalid_answer_keys_and_options_are_excluded(change):
    q = question()
    v = q.versions[0]
    key = v.answer_keys[0]
    if change == "pending":
        key.verification_status = "PENDING_REVIEW"
    elif change == "cancelled":
        key.is_cancelled = True
    elif change == "missing":
        key.accepted_answers = []
    elif change == "unknown":
        key.accepted_answers = ["UNAVAILABLE"]
    elif change == "multi":
        key.accepted_answers = ["A", "B"]
    else:
        v.options[0].option_text_en = None
    assert eligible_version(q) is None


def test_pending_key_replacement_blocks_otherwise_verified_question():
    q = question()
    q.versions[0].answer_keys.insert(0, Row(verification_status="PENDING_REVIEW"))
    assert eligible_version(q) is None


def test_selection_balances_topics_and_prefers_recent_papers():
    older, newer, other = question(), question(), question()
    older.previous_exam_year = 2020
    older.question_code = "OLD"
    other.topic_id = "topic-b"
    assert select_previous_year_questions([older, newer, other], 2) == [newer, other]
    assert len(select_previous_year_questions([older, newer, other], 10)) == 3


@pytest.mark.asyncio
async def test_previous_year_practice_uses_verified_versions_and_exact_count(db_session):
    from app.core.exceptions import ValidationError
    from app.models.question_bank import QuestionBank, QuestionVersion, QuestionOption, QuestionAnswerKey
    from app.models.user import User
    from app.services.mock_exam_service import MockExamService

    student = User(full_name="Practice tester", email="practice@example.test", password_hash="test-only")
    db_session.add(student)
    await db_session.flush()
    bank = QuestionBank(question_code="REVIEWED-PYQ", source_type="OFFICIAL_PREVIOUS_YEAR",
                        previous_exam_year=2025, publication_status="PUBLISHED", question_type="SINGLE_MCQ")
    db_session.add(bank)
    await db_session.flush()
    version = QuestionVersion(question_id=bank.id, version_number=1, question_text_en="Reviewed example",
                              verification_status="VERIFIED", published_at=datetime.now(timezone.utc))
    db_session.add(version)
    await db_session.flush()
    bank.current_published_version_id = version.id
    db_session.add_all([QuestionOption(question_version_id=version.id, option_label=x, option_text_en=x) for x in "ABCD"])
    db_session.add(QuestionAnswerKey(question_version_id=version.id, accepted_answers=["A"], verification_status="VERIFIED"))
    await db_session.commit()
    service = MockExamService(db_session)
    args = dict(student_id=student.id, exam_category_id=None, subject_id=None, topic_ids=[],
                difficulty_level=None, duration_minutes=10, previous_year_only=True)
    with pytest.raises(ValidationError, match="Only 1 reviewed"):
        await service.create_custom_practice(question_count=2, **args)
    test = await service.create_custom_practice(question_count=1, **args)
    assert test.status == "PUBLISHED"
    assert test.visibility == "CUSTOM_PRIVATE"
    assert test.versions[0].total_questions == 1
    assert test.versions[0].test_questions[0].question_version_id == version.id
    from app.core.exceptions import ConflictError
    from app.services.exam_engine_service import ExamEngineService

    key = bank.versions[0].answer_keys[0]
    key.verification_status = "PENDING_REVIEW"
    await db_session.commit()
    engine = ExamEngineService(db_session)
    with pytest.raises(ConflictError, match="answer-key review"):
        await engine.start_or_resume_attempt(test_id=test.id, student=student)
    key.verification_status = "VERIFIED"
    await db_session.commit()
    attempt = await engine.start_or_resume_attempt(test_id=test.id, student=student)
    assert attempt.status == "IN_PROGRESS"
