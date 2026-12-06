"""Phase 8F: Adaptive Practice Test Engine (separate from comparable formal mock exams)."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError, ValidationError
from app.models.adaptive_learning import (
    AdaptiveLearningDecision,
    AdaptivePracticeResponse,
    AdaptivePracticeSession,
)
from app.models.analytics import TopicMastery
from app.models.exam_attempt import StudentMistake
from app.models.learning import MaterialPublicationStatus, StudyMaterial
from app.models.question_bank import QuestionBank, QuestionVersion

DIFFICULTY_LADDER = ["EASY", "MEDIUM", "HARD", "ADVANCED"]


class AdaptivePracticeService:
    """Adaptive question selection and difficulty progression using verified published questions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def start_session(self, *, student_id: uuid.UUID, data: dict) -> dict:
        subject_id = data.get("subject_id")
        topic_id = data.get("topic_id")
        exam_category_id = data.get("exam_category_id")
        question_count = max(1, min(50, int(data.get("question_count", 10))))
        preferred_language = data.get("preferred_language", "en")

        initial_diff = data.get("initial_difficulty")
        if not initial_diff:
            initial_diff = "MEDIUM"
            if topic_id:
                tm = (
                    await self.session.execute(
                        select(TopicMastery).where(
                            TopicMastery.student_id == student_id,
                            TopicMastery.topic_id == topic_id,
                        )
                    )
                ).scalar_one_or_none()
                if tm and tm.evidence_sample_size >= 3:
                    if tm.mastery_score < 45:
                        initial_diff = "EASY"
                    elif tm.mastery_score >= 78:
                        initial_diff = "HARD"

        if initial_diff not in DIFFICULTY_LADDER:
            initial_diff = "MEDIUM"

        sess = AdaptivePracticeSession(
            student_id=student_id,
            exam_category_id=exam_category_id,
            subject_id=subject_id,
            topic_id=topic_id,
            preferred_language=preferred_language,
            initial_difficulty=initial_diff,
            current_difficulty=initial_diff,
            selection_configuration={
                "min_questions_before_shift": int(data.get("min_questions_before_shift", 2)),
                "note": "Adaptive practice is separate from formal mock test rankings and is not a psychometric CAT.",
            },
            question_count=question_count,
            difficulty_history=[{"step": 0, "difficulty": initial_diff, "reason": "Initial difficulty"}],
        )
        self.session.add(sess)
        await self.session.commit()
        await self.session.refresh(sess)
        return self._serialize_session(sess)

    async def get_session(self, *, student_id: uuid.UUID, session_id: uuid.UUID) -> dict:
        sess = await self._load_session(student_id=student_id, session_id=session_id)
        return self._serialize_session(sess)

    async def get_next_question(self, *, student_id: uuid.UUID, session_id: uuid.UUID) -> dict:
        sess = await self._load_session(student_id=student_id, session_id=session_id)
        if sess.status != "IN_PROGRESS" or sess.completed_questions >= sess.question_count:
            return {"completed": True, "question": None, "session": self._serialize_session(sess)}

        seen_q_ids = set(
            (
                await self.session.execute(
                    select(AdaptivePracticeResponse.question_id).where(
                        AdaptivePracticeResponse.session_id == sess.id
                    )
                )
            ).scalars().all()
        )

        # Try current difficulty first, then fall back to any difficulty in scope
        q_row = await self._pick_question(sess=sess, difficulty=sess.current_difficulty, exclude_ids=seen_q_ids)
        if q_row is None:
            q_row = await self._pick_question(sess=sess, difficulty=None, exclude_ids=seen_q_ids)

        if q_row is None or not q_row.current_published_version_id:
            return {
                "completed": True,
                "no_more_questions": True,
                "question": None,
                "session": self._serialize_session(sess),
            }

        qv = (
            await self.session.execute(
                select(QuestionVersion)
                .options(selectinload(QuestionVersion.options))
                .where(QuestionVersion.id == q_row.current_published_version_id)
            )
        ).scalar_one_or_none()
        if qv is None:
            raise NotFoundError("Published question version not found.")

        return {
            "completed": False,
            "session": self._serialize_session(sess),
            "question": {
                "question_id": str(q_row.id),
                "question_version_id": str(qv.id),
                "difficulty_level": q_row.difficulty_level,
                "question_type": q_row.question_type,
                "question_text_en": qv.question_text_en,
                "question_text_ta": qv.question_text_ta,
                "options": [
                    {
                        "option_label": o.option_label,
                        "option_text_en": o.option_text_en,
                        "option_text_ta": o.option_text_ta,
                    }
                    for o in qv.options
                ],
            },
        }

    async def submit_answer(
        self,
        *,
        student_id: uuid.UUID,
        session_id: uuid.UUID,
        question_version_id: uuid.UUID,
        selected_options: list[str],
        time_spent_seconds: int = 0,
    ) -> dict:
        sess = await self._load_session(student_id=student_id, session_id=session_id)
        if sess.status != "IN_PROGRESS":
            raise ValidationError("Adaptive practice session is already completed.")

        dup = (
            await self.session.execute(
                select(AdaptivePracticeResponse).where(
                    AdaptivePracticeResponse.session_id == sess.id,
                    AdaptivePracticeResponse.question_version_id == question_version_id,
                )
            )
        ).scalar_one_or_none()
        if dup is not None:
            raise ValidationError("Question already answered in this adaptive practice session.")

        qv = (
            await self.session.execute(
                select(QuestionVersion)
                .options(selectinload(QuestionVersion.answer_keys), selectinload(QuestionVersion.question))
                .where(QuestionVersion.id == question_version_id)
            )
        ).scalar_one_or_none()
        if qv is None:
            raise NotFoundError("Question version not found.")

        key = qv.answer_keys[0] if qv.answer_keys else None
        accepted = [str(x).strip().upper() for x in (key.accepted_answers if key else [])]
        chosen = [str(x).strip().upper() for x in selected_options if str(x).strip()]

        if not chosen:
            eval_status = "UNANSWERED"
            marks = 0.0
        elif accepted and set(chosen) == set(accepted):
            eval_status = "CORRECT"
            marks = float(qv.default_marks)
        else:
            eval_status = "INCORRECT"
            marks = -float(qv.negative_marks or 0.0)

        resp = AdaptivePracticeResponse(
            session_id=sess.id,
            question_version_id=qv.id,
            question_id=qv.question_id,
            response_data={"selected_options": chosen},
            difficulty_level=qv.question.difficulty_level,
            evaluation_status=eval_status,
            marks_awarded=marks,
            time_spent_seconds=max(0, time_spent_seconds),
        )
        self.session.add(resp)
        sess.completed_questions += 1
        if eval_status == "CORRECT":
            sess.correct_count += 1
        sess.total_marks = round(sess.total_marks + marks, 2)

        # Link incorrect answers to Mistake Notebook & study material
        related_material_id = None
        if eval_status == "INCORRECT":
            existing_m = (
                await self.session.execute(
                    select(StudentMistake).where(
                        StudentMistake.student_id == student_id,
                        StudentMistake.question_id == qv.question_id,
                    )
                )
            ).scalar_one_or_none()
            if existing_m is None:
                self.session.add(
                    StudentMistake(
                        student_id=student_id,
                        question_id=qv.question_id,
                        notes="Recorded during adaptive practice",
                        is_resolved=False,
                    )
                )
            if qv.question.topic_id:
                mat = (
                    await self.session.execute(
                        select(StudyMaterial.id)
                        .where(
                            StudyMaterial.topic_id == qv.question.topic_id,
                            StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value,
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if mat:
                    related_material_id = str(mat)

        # Difficulty progression check after min_questions_before_shift
        await self.session.flush()
        min_shift = int((sess.selection_configuration or {}).get("min_questions_before_shift", 2))
        recent = (
            await self.session.execute(
                select(AdaptivePracticeResponse)
                .where(AdaptivePracticeResponse.session_id == sess.id)
                .order_by(AdaptivePracticeResponse.answered_at.desc())
                .limit(min_shift)
            )
        ).scalars().all()
        if len(recent) >= min_shift:
            idx = DIFFICULTY_LADDER.index(sess.current_difficulty)
            if all(r.evaluation_status == "CORRECT" for r in recent) and idx < len(DIFFICULTY_LADDER) - 1:
                prev_d = sess.current_difficulty
                sess.current_difficulty = DIFFICULTY_LADDER[idx + 1]
                hist = list(sess.difficulty_history or [])
                hist.append({"step": sess.completed_questions, "difficulty": sess.current_difficulty, "reason": f"{min_shift} consecutive correct answers"})
                sess.difficulty_history = hist
                self.session.add(
                    AdaptiveLearningDecision(
                        student_id=student_id,
                        trigger_type="ADAPTIVE_PRACTICE",
                        trigger_reference=str(sess.id),
                        decision_type="DIFFICULTY_INCREASED",
                        previous_configuration={"difficulty": prev_d},
                        proposed_configuration={"difficulty": sess.current_difficulty},
                        decision_reason=f"Increased adaptive practice difficulty from {prev_d} to {sess.current_difficulty} after {min_shift} correct answers.",
                        algorithm_version="adaptive_practice_v1",
                    )
                )
            elif all(r.evaluation_status == "INCORRECT" for r in recent) and idx > 0:
                prev_d = sess.current_difficulty
                sess.current_difficulty = DIFFICULTY_LADDER[idx - 1]
                hist = list(sess.difficulty_history or [])
                hist.append({"step": sess.completed_questions, "difficulty": sess.current_difficulty, "reason": f"{min_shift} consecutive incorrect answers"})
                sess.difficulty_history = hist
                self.session.add(
                    AdaptiveLearningDecision(
                        student_id=student_id,
                        trigger_type="ADAPTIVE_PRACTICE",
                        trigger_reference=str(sess.id),
                        decision_type="DIFFICULTY_DECREASED",
                        previous_configuration={"difficulty": prev_d},
                        proposed_configuration={"difficulty": sess.current_difficulty},
                        decision_reason=f"Reduced adaptive practice difficulty from {prev_d} to {sess.current_difficulty} to reinforce foundational concepts.",
                        algorithm_version="adaptive_practice_v1",
                    )
                )

        if sess.completed_questions >= sess.question_count:
            sess.status = "COMPLETED"
            sess.completed_at = datetime.now(timezone.utc)

        await self.session.commit()
        return {
            "evaluation_status": eval_status,
            "marks_awarded": marks,
            "accepted_answers": accepted,
            "explanation_en": qv.explanation_en,
            "explanation_ta": qv.explanation_ta,
            "related_study_material_id": related_material_id,
            "current_difficulty": sess.current_difficulty,
            "session": self._serialize_session(sess),
        }

    async def complete_session(self, *, student_id: uuid.UUID, session_id: uuid.UUID) -> dict:
        sess = await self._load_session(student_id=student_id, session_id=session_id)
        sess.status = "COMPLETED"
        if sess.completed_at is None:
            sess.completed_at = datetime.now(timezone.utc)
        await self.session.commit()
        return await self.get_results(student_id=student_id, session_id=session_id)

    async def get_results(self, *, student_id: uuid.UUID, session_id: uuid.UUID) -> dict:
        sess = await self._load_session(student_id=student_id, session_id=session_id)
        resps = (
            await self.session.execute(
                select(AdaptivePracticeResponse)
                .where(AdaptivePracticeResponse.session_id == sess.id)
                .order_by(AdaptivePracticeResponse.answered_at.asc())
            )
        ).scalars().all()
        acc = round((sess.correct_count / sess.completed_questions) * 100.0, 2) if sess.completed_questions > 0 else 0.0
        return {
            "session": self._serialize_session(sess),
            "accuracy_percentage": acc,
            "responses": [
                {
                    "id": str(r.id),
                    "question_id": str(r.question_id),
                    "difficulty_level": r.difficulty_level,
                    "evaluation_status": r.evaluation_status,
                    "marks_awarded": r.marks_awarded,
                    "time_spent_seconds": r.time_spent_seconds,
                }
                for r in resps
            ],
        }

    async def _pick_question(
        self,
        *,
        sess: AdaptivePracticeSession,
        difficulty: str | None,
        exclude_ids: set[uuid.UUID],
    ) -> QuestionBank | None:
        stmt = select(QuestionBank).where(
            QuestionBank.publication_status == "PUBLISHED",
            QuestionBank.current_published_version_id.isnot(None),
        )
        if sess.subject_id:
            stmt = stmt.where(QuestionBank.subject_id == sess.subject_id)
        if sess.topic_id:
            stmt = stmt.where(QuestionBank.topic_id == sess.topic_id)
        if difficulty:
            stmt = stmt.where(QuestionBank.difficulty_level == difficulty)
        if exclude_ids:
            stmt = stmt.where(~QuestionBank.id.in_(exclude_ids))
        return (await self.session.execute(stmt.limit(1))).scalar_one_or_none()

    async def _load_session(self, *, student_id: uuid.UUID, session_id: uuid.UUID) -> AdaptivePracticeSession:
        sess = (
            await self.session.execute(
                select(AdaptivePracticeSession).where(
                    AdaptivePracticeSession.id == session_id,
                    AdaptivePracticeSession.student_id == student_id,
                )
            )
        ).scalar_one_or_none()
        if sess is None:
            raise NotFoundError("Adaptive practice session not found.")
        return sess

    @staticmethod
    def _serialize_session(s: AdaptivePracticeSession) -> dict:
        return {
            "id": str(s.id),
            "exam_category_id": str(s.exam_category_id) if s.exam_category_id else None,
            "subject_id": str(s.subject_id) if s.subject_id else None,
            "topic_id": str(s.topic_id) if s.topic_id else None,
            "preferred_language": s.preferred_language,
            "initial_difficulty": s.initial_difficulty,
            "current_difficulty": s.current_difficulty,
            "question_count": s.question_count,
            "completed_questions": s.completed_questions,
            "correct_count": s.correct_count,
            "total_marks": s.total_marks,
            "status": s.status,
            "difficulty_history": s.difficulty_history or [],
            "started_at": s.started_at.isoformat(),
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
        }
