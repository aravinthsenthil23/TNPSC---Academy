"""Phase 7 Centralized Deterministic Learning Analytics, Mastery, Activity, Insights & Admin Intelligence Service."""

from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import statistics
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationError
from app.models.analytics import (
    AIPerformanceInsight,
    AnalyticsJob,
    AnalyticsMetricDefinition,
    LearningRecommendation,
    LearningSession,
    MasteryStatus,
    ReadinessLevel,
    StudentAchievement,
    StudentAnalyticsSnapshot,
    StudentDailyActivity,
    StudentMistakePattern,
    StudentReadinessSnapshot,
    StudentStreak,
    StudentSubjectMetric,
    StudentTopicMetric,
    SubjectPerformanceStatus,
    TopicMastery,
    TopicMasteryHistory,
)
from app.models.exam_attempt import (
    AttemptStatus,
    ExamAttempt,
    ExamResult,
    LeaderboardEntry,
    ResultQuestionBreakdown,
    StudentMistake,
)
from app.models.learning import MaterialPublicationStatus, StudyMaterial, StudyMaterialExamMapping
from app.models.mock_exam import TestTemplate, TestVersion
from app.models.question_bank import QuestionBank, QuestionStatistic, QuestionVersion
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.student_learning import ContentFeedback, FlashcardReview, ReadingProgress
from app.models.syllabus import ExamCategory, ExamPaper, ExamStage, Subject, SyllabusVersion, Topic, Unit
from app.models.user import AccountStatus, User
from app.services.ai_service import AIService

IST_TZ = ZoneInfo("Asia/Kolkata")
MIN_SUBJECT_EVIDENCE = 5
MIN_TOPIC_EVIDENCE = 3
MAX_HEARTBEAT_GAP_SECONDS = 300
QUALIFYING_DAY_SECONDS = 300

METRIC_DEFINITIONS_SEED = [
    {
        "metric_key": "average_score",
        "metric_name": "Average Score Percentage",
        "description": "Sum of normalized eligible examination score percentages divided by included examination attempts.",
        "calculation_version": "v1.0",
        "inclusion_rules": "Latest effective, published ExamResult where attempt status != INVALIDATED.",
        "exclusion_rules": "Invalidated attempts, unreleased results, superseded result revisions.",
    },
    {
        "metric_key": "accuracy",
        "metric_name": "Objective Question Accuracy",
        "description": "Correctly answered eligible objective questions divided by eligible attempted objective questions, multiplied by 100.",
        "calculation_version": "v1.0",
        "inclusion_rules": "Evaluated objective questions with non-empty responses.",
        "exclusion_rules": "Unanswered questions, invalidated attempts.",
    },
    {
        "metric_key": "syllabus_coverage",
        "metric_name": "Syllabus Coverage Percentage",
        "description": "Completed required syllabus topics divided by applicable required topics, multiplied by 100.",
        "calculation_version": "v1.0",
        "inclusion_rules": "Published syllabus version topics; separately reports available-content denominator.",
        "exclusion_rules": "Archived syllabus versions.",
    },
    {
        "metric_key": "study_duration",
        "metric_name": "Validated Active Study Duration",
        "description": "Heartbeat-validated active learning duration excluding idle gaps > 300s and overlapping sessions.",
        "calculation_version": "v1.0",
        "inclusion_rules": "LearningSession heartbeats within active visibility windows.",
        "exclusion_rules": "Raw login events or idle tab time beyond timeout.",
    },
    {
        "metric_key": "topic_mastery",
        "metric_name": "Evidence-Based Topic Mastery",
        "description": "Weighted mastery score (70% verified assessment accuracy, 20% difficulty-aware exposure, 10% recency/consistency) requiring >= 3 assessed questions.",
        "calculation_version": "mastery_v1",
        "inclusion_rules": "Published assessment breakdowns mapped to syllabus topics.",
        "exclusion_rules": "Reading completion alone without assessment evidence.",
    },
]


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _to_ist_date(dt: datetime) -> date:
    utc_dt = _as_utc(dt)
    assert utc_dt is not None
    return utc_dt.astimezone(IST_TZ).date()


class AnalyticsService:
    """Centralized deterministic analytics, mastery, activity, insights, and admin intelligence."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    async def ensure_metric_definitions(self) -> list[AnalyticsMetricDefinition]:
        existing_rows = (await self.session.execute(select(AnalyticsMetricDefinition))).scalars().all()
        existing_keys = {r.metric_key for r in existing_rows}
        missing = [item for item in METRIC_DEFINITIONS_SEED if item["metric_key"] not in existing_keys]
        if missing:
            stmt = (
                pg_insert(AnalyticsMetricDefinition)
                .values([{**item, "id": uuid.uuid4()} for item in missing])
                .on_conflict_do_nothing(index_elements=["metric_key"])
            )
            await self.session.execute(stmt)
            await self.session.commit()
            existing_rows = (await self.session.execute(select(AnalyticsMetricDefinition))).scalars().all()
        return list(existing_rows)

    # ------------------------------------------------------------------
    # Eligible Results & Examination Performance
    # ------------------------------------------------------------------
    async def _fetch_eligible_results(
        self,
        *,
        student_id: uuid.UUID,
        exam_category_id: uuid.UUID | None = None,
        test_type: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        latest_attempt_only: bool = False,
    ) -> list[tuple[ExamResult, ExamAttempt, TestVersion, TestTemplate]]:
        stmt = (
            select(ExamResult, ExamAttempt, TestVersion, TestTemplate)
            .join(ExamAttempt, ExamResult.attempt_id == ExamAttempt.id)
            .join(TestVersion, ExamAttempt.test_version_id == TestVersion.id)
            .join(TestTemplate, TestVersion.test_id == TestTemplate.id)
            .options(selectinload(ExamResult.question_breakdowns))
            .where(
                ExamAttempt.student_id == student_id,
                ExamResult.is_latest.is_(True),
                ExamResult.published_at.is_not(None),
                ExamAttempt.status != AttemptStatus.INVALIDATED.value,
            )
            .order_by(ExamAttempt.submitted_at.asc().nullslast(), ExamResult.created_at.asc())
        )
        if exam_category_id:
            stmt = stmt.where(TestTemplate.exam_category_id == exam_category_id)
        if test_type:
            stmt = stmt.where(TestTemplate.test_type == test_type)

        rows = list((await self.session.execute(stmt)).all())
        filtered: list[tuple[ExamResult, ExamAttempt, TestVersion, TestTemplate]] = []
        for res, att, tv, tpl in rows:
            ref_dt = _as_utc(att.submitted_at or res.created_at)
            if ref_dt:
                d = _to_ist_date(ref_dt)
                if date_from and d < date_from:
                    continue
                if date_to and d > date_to:
                    continue
            filtered.append((res, att, tv, tpl))

        if latest_attempt_only:
            latest_by_test: dict[uuid.UUID, tuple[ExamResult, ExamAttempt, TestVersion, TestTemplate]] = {}
            for row in filtered:
                latest_by_test[row[3].id] = row
            filtered = list(latest_by_test.values())

        return filtered

    async def get_examination_performance(
        self,
        *,
        student_id: uuid.UUID,
        exam_category_id: uuid.UUID | None = None,
        test_type: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        latest_attempt_only: bool = False,
    ) -> dict:
        rows = await self._fetch_eligible_results(
            student_id=student_id,
            exam_category_id=exam_category_id,
            test_type=test_type,
            date_from=date_from,
            date_to=date_to,
            latest_attempt_only=latest_attempt_only,
        )
        total_tests = len(rows)
        if total_tests == 0:
            return {
                "insufficient_data": True,
                "total_completed_tests": 0,
                "total_eligible_questions": 0,
                "correct_answers": 0,
                "incorrect_answers": 0,
                "unanswered_questions": 0,
                "average_score": 0.0,
                "highest_score": 0.0,
                "lowest_score": 0.0,
                "overall_accuracy": 0.0,
                "average_time_seconds": 0.0,
                "completion_rate": 0.0,
                "score_improvement": None,
                "performance_consistency": None,
                "score_trend": [],
                "examination_history": [],
                "time_vs_accuracy": [],
            }

        pcts = [float(r.percentage) for r, _, _, _ in rows]
        accs = [float(r.accuracy) for r, _, _, _ in rows]
        correct = sum(r.correct_count for r, _, _, _ in rows)
        incorrect = sum(r.incorrect_count for r, _, _, _ in rows)
        unanswered = sum(r.unanswered_count for r, _, _, _ in rows)
        total_q = correct + incorrect + unanswered
        attempted = correct + incorrect
        overall_acc = round((correct / attempted) * 100, 2) if attempted > 0 else 0.0
        completion_rate = round((attempted / total_q) * 100, 2) if total_q > 0 else 0.0
        avg_time = round(sum(r.time_taken_seconds for r, _, _, _ in rows) / total_tests, 2)
        consistency = round(max(0.0, 100.0 - statistics.pstdev(pcts)), 2) if total_tests >= 2 else None
        improvement = round(pcts[-1] - pcts[0], 2) if total_tests >= 2 else None

        trend = []
        history = []
        time_vs_acc = []
        for res, att, tv, tpl in rows:
            dt = _as_utc(att.submitted_at or res.created_at)
            date_str = _to_ist_date(dt).isoformat() if dt else ""
            trend.append(
                {
                    "date": date_str,
                    "test_title": tpl.title_en,
                    "score_percentage": float(res.percentage),
                    "accuracy": float(res.accuracy),
                }
            )
            history.append(
                {
                    "result_id": str(res.id),
                    "attempt_id": str(att.id),
                    "test_id": str(tpl.id),
                    "test_title": tpl.title_en,
                    "test_type": tpl.test_type,
                    "attempt_number": att.attempt_number,
                    "result_version": res.result_version,
                    "total_marks": float(res.total_marks),
                    "maximum_marks": float(res.maximum_marks),
                    "percentage": float(res.percentage),
                    "accuracy": float(res.accuracy),
                    "correct_count": res.correct_count,
                    "incorrect_count": res.incorrect_count,
                    "unanswered_count": res.unanswered_count,
                    "time_taken_seconds": res.time_taken_seconds,
                    "submitted_at": dt.isoformat() if dt else None,
                }
            )
            time_vs_acc.append(
                {
                    "test_title": tpl.title_en,
                    "minutes": round(res.time_taken_seconds / 60.0, 2),
                    "accuracy": float(res.accuracy),
                    "inferred_timing": True,
                }
            )

        return {
            "insufficient_data": False,
            "total_completed_tests": total_tests,
            "total_eligible_questions": total_q,
            "correct_answers": correct,
            "incorrect_answers": incorrect,
            "unanswered_questions": unanswered,
            "average_score": round(sum(pcts) / total_tests, 2),
            "highest_score": round(max(pcts), 2),
            "lowest_score": round(min(pcts), 2),
            "overall_accuracy": overall_acc,
            "average_time_seconds": avg_time,
            "completion_rate": completion_rate,
            "score_improvement": improvement,
            "performance_consistency": consistency,
            "score_trend": trend,
            "examination_history": list(reversed(history)),
            "time_vs_accuracy": time_vs_acc,
        }

    # ------------------------------------------------------------------
    # Subject Analytics & Evidence-Based Topic Mastery Engine
    # ------------------------------------------------------------------
    async def recalculate_subject_and_topic_mastery(self, *, student_id: uuid.UUID) -> dict:
        rows = await self._fetch_eligible_results(student_id=student_id)
        # Map question_version_id -> QuestionBank (subject_id, topic_id, difficulty_level)
        qv_ids: set[uuid.UUID] = set()
        for res, att, _, _ in rows:
            for qb in res.question_breakdowns:
                pass
        # Fetch snapshots for all eligible attempts
        att_ids = [att.id for _, att, _, _ in rows]
        subj_agg: dict[uuid.UUID, dict] = {}
        topic_agg: dict[uuid.UUID, dict] = {}

        if att_ids:
            from app.models.exam_attempt import AttemptQuestionSnapshot

            snaps = (
                await self.session.execute(
                    select(AttemptQuestionSnapshot).where(
                        AttemptQuestionSnapshot.attempt_id.in_(att_ids)
                    )
                )
            ).scalars().all()
            snap_by_id = {s.id: s for s in snaps}
            qv_ids = {s.question_version_id for s in snaps if s.question_version_id}

            qb_by_qv: dict[uuid.UUID, QuestionBank] = {}
            if qv_ids:
                qv_rows = (
                    await self.session.execute(
                        select(QuestionVersion, QuestionBank)
                        .join(QuestionBank, QuestionVersion.question_id == QuestionBank.id)
                        .where(QuestionVersion.id.in_(qv_ids))
                    )
                ).all()
                for qv, qb in qv_rows:
                    qb_by_qv[qv.id] = qb

            for res, att, _, _ in rows:
                assessed_dt = _as_utc(att.submitted_at or res.created_at)
                for b in res.question_breakdowns:
                    snap = snap_by_id.get(b.attempt_question_id)
                    if not snap or not snap.question_version_id:
                        continue
                    qbank = qb_by_qv.get(snap.question_version_id)
                    if not qbank:
                        continue
                    is_corr = b.evaluation_status == "CORRECT"
                    is_inc = b.evaluation_status == "INCORRECT"
                    is_unans = b.evaluation_status == "UNANSWERED"

                    if qbank.subject_id:
                        sa = subj_agg.setdefault(
                            qbank.subject_id,
                            {"eligible": 0, "attempted": 0, "correct": 0, "incorrect": 0, "unanswered": 0, "marks": 0.0, "max": 0.0},
                        )
                        sa["eligible"] += 1
                        if not is_unans:
                            sa["attempted"] += 1
                        if is_corr:
                            sa["correct"] += 1
                        elif is_inc:
                            sa["incorrect"] += 1
                        else:
                            sa["unanswered"] += 1
                        sa["marks"] += float(b.marks_awarded)
                        sa["max"] += float(b.maximum_marks)

                    if qbank.topic_id:
                        ta = topic_agg.setdefault(
                            qbank.topic_id,
                            {"eligible": 0, "attempted": 0, "correct": 0, "incorrect": 0, "last_assessed": assessed_dt, "diff_weights": []},
                        )
                        ta["eligible"] += 1
                        if not is_unans:
                            ta["attempted"] += 1
                        if is_corr:
                            ta["correct"] += 1
                        elif is_inc:
                            ta["incorrect"] += 1
                        if assessed_dt and (ta["last_assessed"] is None or assessed_dt > ta["last_assessed"]):
                            ta["last_assessed"] = assessed_dt
                        diff_w = {"EASY": 0.85, "MEDIUM": 1.0, "HARD": 1.15}.get(qbank.difficulty_level, 1.0)
                        ta["diff_weights"].append((1.0 if is_corr else 0.0) * diff_w)

        now = datetime.now(timezone.utc)
        # Upsert StudentSubjectMetric
        existing_subj = {
            r.subject_id: r
            for r in (
                await self.session.execute(
                    select(StudentSubjectMetric).where(StudentSubjectMetric.student_id == student_id)
                )
            )
            .scalars()
            .all()
        }
        for sid, data in subj_agg.items():
            acc = round((data["correct"] / data["attempted"]) * 100, 2) if data["attempted"] > 0 else 0.0
            if data["attempted"] < MIN_SUBJECT_EVIDENCE:
                status = SubjectPerformanceStatus.INSUFFICIENT_DATA.value
            elif acc >= 80.0:
                status = SubjectPerformanceStatus.STRONG.value
            elif acc >= 65.0:
                status = SubjectPerformanceStatus.PROFICIENT.value
            elif acc >= 45.0:
                status = SubjectPerformanceStatus.DEVELOPING.value
            else:
                status = SubjectPerformanceStatus.NEEDS_IMPROVEMENT.value

            row = existing_subj.get(sid)
            if row is None:
                row = StudentSubjectMetric(student_id=student_id, subject_id=sid)
                self.session.add(row)
            row.eligible_question_count = data["eligible"]
            row.attempted_question_count = data["attempted"]
            row.correct_count = data["correct"]
            row.incorrect_count = data["incorrect"]
            row.unanswered_count = data["unanswered"]
            row.marks_obtained = round(data["marks"], 2)
            row.maximum_marks = round(data["max"], 2)
            row.accuracy = acc
            row.performance_status = status
            row.calculated_at = now

        # Upsert StudentTopicMetric & TopicMastery + TopicMasteryHistory
        existing_topic = {
            r.topic_id: r
            for r in (
                await self.session.execute(
                    select(StudentTopicMetric).where(StudentTopicMetric.student_id == student_id)
                )
            )
            .scalars()
            .all()
        }
        existing_mastery = {
            r.topic_id: r
            for r in (
                await self.session.execute(
                    select(TopicMastery).where(TopicMastery.student_id == student_id)
                )
            )
            .scalars()
            .all()
        }

        for tid, data in topic_agg.items():
            acc = round((data["correct"] / data["attempted"]) * 100, 2) if data["attempted"] > 0 else 0.0
            tm_row = existing_topic.get(tid)
            if tm_row is None:
                tm_row = StudentTopicMetric(student_id=student_id, topic_id=tid)
                self.session.add(tm_row)
            tm_row.eligible_question_count = data["eligible"]
            tm_row.attempted_question_count = data["attempted"]
            tm_row.correct_count = data["correct"]
            tm_row.incorrect_count = data["incorrect"]
            tm_row.accuracy = acc
            tm_row.last_assessed_at = data["last_assessed"]
            tm_row.calculated_at = now

            # Transparent mastery_v1 calculation
            sample_size = data["attempted"]
            exposure_score = min(100.0, (sample_size / 10.0) * 100.0)
            diff_avg = (
                (sum(data["diff_weights"]) / len(data["diff_weights"])) * 100.0
                if data["diff_weights"]
                else 0.0
            )
            mastery_score = round((acc * 0.70) + (exposure_score * 0.20) + (min(100.0, diff_avg) * 0.10), 2)

            if sample_size == 0:
                m_status = MasteryStatus.NOT_ASSESSED.value
            elif sample_size < MIN_TOPIC_EVIDENCE:
                m_status = MasteryStatus.BEGINNER.value
            elif mastery_score >= 82.0 and sample_size >= 6:
                m_status = MasteryStatus.MASTERED.value
            elif mastery_score >= 65.0:
                m_status = MasteryStatus.PROFICIENT.value
            elif mastery_score >= 45.0:
                m_status = MasteryStatus.DEVELOPING.value
            else:
                m_status = MasteryStatus.NEEDS_REVISION.value

            m_row = existing_mastery.get(tid)
            if m_row is None:
                m_row = TopicMastery(
                    student_id=student_id,
                    topic_id=tid,
                    mastery_score=mastery_score,
                    mastery_status=m_status,
                    evidence_sample_size=sample_size,
                    supporting_metrics={"accuracy": acc, "exposure_score": round(exposure_score, 2)},
                    algorithm_version="mastery_v1",
                    assessed_at=data["last_assessed"],
                    calculated_at=now,
                )
                self.session.add(m_row)
            else:
                if m_row.mastery_status != m_status or abs(m_row.mastery_score - mastery_score) >= 0.5:
                    self.session.add(
                        TopicMasteryHistory(
                            mastery_id=m_row.id,
                            previous_status=m_row.mastery_status,
                            new_status=m_status,
                            previous_score=m_row.mastery_score,
                            new_score=mastery_score,
                            supporting_evidence={"sample_size": sample_size, "accuracy": acc},
                            algorithm_version="mastery_v1",
                        )
                    )
                m_row.mastery_score = mastery_score
                m_row.mastery_status = m_status
                m_row.evidence_sample_size = sample_size
                m_row.supporting_metrics = {"accuracy": acc, "exposure_score": round(exposure_score, 2)}
                m_row.assessed_at = data["last_assessed"]
                m_row.calculated_at = now

        await self.session.flush()
        return {"subjects_updated": len(subj_agg), "topics_updated": len(topic_agg)}

    async def get_subject_analytics(self, *, student_id: uuid.UUID) -> list[dict]:
        await self.recalculate_subject_and_topic_mastery(student_id=student_id)
        rows = (
            await self.session.execute(
                select(StudentSubjectMetric, Subject)
                .join(Subject, StudentSubjectMetric.subject_id == Subject.id)
                .where(StudentSubjectMetric.student_id == student_id)
                .order_by(StudentSubjectMetric.accuracy.desc())
            )
        ).all()
        return [
            {
                "subject_id": str(s.id),
                "subject_code": s.subject_code,
                "subject_name_en": s.name_en,
                "subject_name_ta": s.name_ta,
                "eligible_question_count": m.eligible_question_count,
                "attempted_question_count": m.attempted_question_count,
                "correct_count": m.correct_count,
                "incorrect_count": m.incorrect_count,
                "unanswered_count": m.unanswered_count,
                "marks_obtained": m.marks_obtained,
                "maximum_marks": m.maximum_marks,
                "accuracy": m.accuracy,
                "performance_status": m.performance_status,
                "min_evidence_required": MIN_SUBJECT_EVIDENCE,
            }
            for m, s in rows
        ]

    async def get_topic_mastery(self, *, student_id: uuid.UUID, subject_id: uuid.UUID | None = None) -> list[dict]:
        await self.recalculate_subject_and_topic_mastery(student_id=student_id)
        stmt = (
            select(TopicMastery, Topic, Unit, Subject)
            .join(Topic, TopicMastery.topic_id == Topic.id)
            .join(Unit, Topic.unit_id == Unit.id)
            .join(Subject, Unit.subject_id == Subject.id)
            .where(TopicMastery.student_id == student_id)
            .order_by(TopicMastery.mastery_score.asc())
        )
        if subject_id:
            stmt = stmt.where(Subject.id == subject_id)
        rows = (await self.session.execute(stmt)).all()
        return [
            {
                "topic_id": str(t.id),
                "topic_name_en": t.title_en,
                "topic_name_ta": t.title_ta,
                "unit_name_en": u.title_en,
                "subject_id": str(s.id),
                "subject_name_en": s.name_en,
                "mastery_score": tm.mastery_score,
                "mastery_status": tm.mastery_status,
                "evidence_sample_size": tm.evidence_sample_size,
                "algorithm_version": tm.algorithm_version,
                "assessed_at": tm.assessed_at.isoformat() if tm.assessed_at else None,
            }
            for tm, t, u, s in rows
        ]

    # ------------------------------------------------------------------
    # Syllabus Coverage (Full Syllabus vs Published Content Denominators)
    # ------------------------------------------------------------------
    async def get_syllabus_progress(
        self, *, student_id: uuid.UUID, exam_category_id: uuid.UUID | None = None
    ) -> dict:
        subjects = (await self.session.execute(select(Subject).order_by(Subject.name_en.asc()))).scalars().all()
        units = (await self.session.execute(select(Unit))).scalars().all()
        topics = (await self.session.execute(select(Topic))).scalars().all()

        # Published study material topic links
        pub_mats = (
            await self.session.execute(
                select(StudyMaterial.id, StudyMaterial.topic_id).where(
                    StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value
                )
            )
        ).all()
        topics_with_content = {tid for _, tid in pub_mats if tid is not None}

        # Completed reading progress
        completed_mats = {
            r.resource_id
            for r in (
                await self.session.execute(
                    select(ReadingProgress).where(
                        ReadingProgress.student_id == student_id,
                        ReadingProgress.progress_status == "COMPLETED",
                    )
                )
            )
            .scalars()
            .all()
        }
        completed_topics_from_reading = {
            str(tid) for mid, tid in pub_mats if tid is not None and str(mid) in completed_mats
        }
        # Also topics with assessed mastery >= DEVELOPING
        assessed_topics = {
            str(r.topic_id)
            for r in (
                await self.session.execute(
                    select(TopicMastery).where(
                        TopicMastery.student_id == student_id,
                        TopicMastery.evidence_sample_size > 0,
                    )
                )
            )
            .scalars()
            .all()
        }

        unit_by_subj: dict[uuid.UUID, list[Unit]] = {}
        for u in units:
            unit_by_subj.setdefault(u.subject_id, []).append(u)
        topics_by_unit: dict[uuid.UUID, list[Topic]] = {}
        for t in topics:
            topics_by_unit.setdefault(t.unit_id, []).append(t)

        total_topics = len(topics)
        completed_count = 0
        started_count = 0
        available_topics_count = 0
        available_completed_count = 0

        subject_items = []
        for s in subjects:
            s_units = unit_by_subj.get(s.id, [])
            s_topics = [t for u in s_units for t in topics_by_unit.get(u.id, [])]
            s_comp = 0
            unit_items = []
            for u in s_units:
                u_topics = topics_by_unit.get(u.id, [])
                u_comp = 0
                topic_items = []
                for t in u_topics:
                    has_content = t.id in topics_with_content
                    if has_content:
                        available_topics_count += 1
                    is_comp = str(t.id) in completed_topics_from_reading
                    is_started = is_comp or (str(t.id) in assessed_topics)
                    if is_comp:
                        completed_count += 1
                        s_comp += 1
                        u_comp += 1
                        if has_content:
                            available_completed_count += 1
                    elif is_started:
                        started_count += 1
                    topic_items.append(
                        {
                            "topic_id": str(t.id),
                            "name_en": t.title_en,
                            "name_ta": t.title_ta,
                            "completion_status": "COMPLETED" if is_comp else ("IN_PROGRESS" if is_started else "NOT_STARTED"),
                            "has_published_content": has_content,
                        }
                    )
                unit_items.append(
                    {
                        "unit_id": str(u.id),
                        "title_en": u.title_en,
                        "total_topics": len(u_topics),
                        "completed_topics": u_comp,
                        "topics": topic_items,
                    }
                )
            subject_items.append(
                {
                    "subject_id": str(s.id),
                    "name_en": s.name_en,
                    "name_ta": s.name_ta,
                    "total_topics": len(s_topics),
                    "completed_topics": s_comp,
                    "completion_percentage": round((s_comp / len(s_topics)) * 100, 2) if s_topics else 0.0,
                    "units": unit_items,
                }
            )

        return {
            "total_subjects": len(subjects),
            "total_units": len(units),
            "total_topics": total_topics,
            "topics_started": started_count,
            "topics_completed": completed_count,
            "remaining_topics": max(0, total_topics - completed_count),
            "overall_syllabus_completion": round((completed_count / total_topics) * 100, 2) if total_topics else 0.0,
            "available_content_topics": available_topics_count,
            "available_content_completion": round((available_completed_count / available_topics_count) * 100, 2) if available_topics_count else 0.0,
            "topics_without_published_materials": max(0, total_topics - available_topics_count),
            "subjects": subject_items,
        }

    # ------------------------------------------------------------------
    # Active Learning Sessions & Study Streak Engine (Asia/Kolkata)
    # ------------------------------------------------------------------
    async def start_learning_session(
        self, *, student_id: uuid.UUID, resource_type: str, resource_id: str | None = None
    ) -> LearningSession:
        now = datetime.now(timezone.utc)
        # Close any overlapping ACTIVE sessions cleanly to prevent double counting
        active_rows = (
            await self.session.execute(
                select(LearningSession).where(
                    LearningSession.student_id == student_id,
                    LearningSession.session_status == "ACTIVE",
                )
            )
        ).scalars().all()
        for old in active_rows:
            gap = min(MAX_HEARTBEAT_GAP_SECONDS, max(0, int((now - _as_utc(old.last_heartbeat_at)).total_seconds())))
            old.active_duration_seconds += gap
            old.ended_at = now
            old.session_status = "ENDED"

        sess = LearningSession(
            student_id=student_id,
            resource_type=resource_type,
            resource_id=resource_id,
            started_at=now,
            last_heartbeat_at=now,
            active_duration_seconds=0,
            session_status="ACTIVE",
        )
        self.session.add(sess)
        await self.session.commit()
        await self.session.refresh(sess)
        return sess

    async def heartbeat_learning_session(
        self, *, session_id: uuid.UUID, student_id: uuid.UUID, is_visible: bool = True
    ) -> LearningSession:
        sess = (
            await self.session.execute(
                select(LearningSession).where(
                    LearningSession.id == session_id, LearningSession.student_id == student_id
                )
            )
        ).scalar_one_or_none()
        if sess is None:
            raise NotFoundError("Learning session not found.")
        if sess.session_status != "ACTIVE":
            return sess
        now = datetime.now(timezone.utc)
        if is_visible:
            delta = int((now - _as_utc(sess.last_heartbeat_at)).total_seconds())
            # Reject idle gaps beyond timeout
            if 0 < delta <= MAX_HEARTBEAT_GAP_SECONDS:
                sess.active_duration_seconds += delta
        sess.last_heartbeat_at = now
        await self.session.commit()
        await self.session.refresh(sess)
        return sess

    async def end_learning_session(self, *, session_id: uuid.UUID, student_id: uuid.UUID) -> LearningSession:
        sess = await self.heartbeat_learning_session(session_id=session_id, student_id=student_id, is_visible=True)
        if sess.session_status == "ACTIVE":
            sess.ended_at = datetime.now(timezone.utc)
            sess.session_status = "ENDED"
            await self.session.commit()
        await self.recompute_daily_activity_and_streak(student_id=student_id)
        await self.session.refresh(sess)
        return sess

    async def recompute_daily_activity_and_streak(self, *, student_id: uuid.UUID) -> dict:
        sessions = (
            await self.session.execute(
                select(LearningSession).where(LearningSession.student_id == student_id)
            )
        ).scalars().all()
        by_day: dict[date, dict] = {}
        for s in sessions:
            d = _to_ist_date(s.started_at)
            rec = by_day.setdefault(d, {"secs": 0, "mats": 0, "tests": 0, "fc": 0})
            rec["secs"] += s.active_duration_seconds

        # Add completed reading materials, eligible tests, and flashcard reviews
        rp_rows = (
            await self.session.execute(
                select(ReadingProgress).where(
                    ReadingProgress.student_id == student_id,
                    ReadingProgress.progress_status == "COMPLETED",
                )
            )
        ).scalars().all()
        for rp in rp_rows:
            d = _to_ist_date(rp.completed_at or rp.updated_at)
            by_day.setdefault(d, {"secs": 0, "mats": 0, "tests": 0, "fc": 0})["mats"] += 1

        res_rows = await self._fetch_eligible_results(student_id=student_id)
        for res, att, _, _ in res_rows:
            d = _to_ist_date(att.submitted_at or res.created_at)
            by_day.setdefault(d, {"secs": 0, "mats": 0, "tests": 0, "fc": 0})["tests"] += 1

        fc_rows = (
            await self.session.execute(
                select(FlashcardReview).where(FlashcardReview.student_id == student_id)
            )
        ).scalars().all()
        for fc in fc_rows:
            d = _to_ist_date(fc.reviewed_at)
            by_day.setdefault(d, {"secs": 0, "mats": 0, "tests": 0, "fc": 0})["fc"] += 1

        existing = {
            r.activity_date: r
            for r in (
                await self.session.execute(
                    select(StudentDailyActivity).where(StudentDailyActivity.student_id == student_id)
                )
            )
            .scalars()
            .all()
        }
        now = datetime.now(timezone.utc)
        qualifying_dates: list[date] = []
        for d, vals in by_day.items():
            qual = (
                vals["secs"] >= QUALIFYING_DAY_SECONDS
                or vals["mats"] >= 1
                or vals["tests"] >= 1
                or vals["fc"] >= 5
            )
            if qual:
                qualifying_dates.append(d)
            row = existing.get(d)
            if row is None:
                row = StudentDailyActivity(student_id=student_id, activity_date=d, timezone="Asia/Kolkata")
                self.session.add(row)
            row.active_study_seconds = vals["secs"]
            row.completed_materials = vals["mats"]
            row.completed_tests = vals["tests"]
            row.flashcard_reviews = vals["fc"]
            row.qualifying_learning_day = qual
            row.calculated_at = now

        qualifying_dates.sort()
        longest = 0
        cur_run = 0
        prev_d: date | None = None
        for d in qualifying_dates:
            if prev_d and (d - prev_d).days == 1:
                cur_run += 1
            else:
                cur_run = 1
            longest = max(longest, cur_run)
            prev_d = d

        today_ist = _to_ist_date(now)
        current_streak = 0
        if qualifying_dates and (today_ist - qualifying_dates[-1]).days <= 1:
            current_streak = 1
            idx = len(qualifying_dates) - 1
            while idx > 0 and (qualifying_dates[idx] - qualifying_dates[idx - 1]).days == 1:
                current_streak += 1
                idx -= 1

        streak_row = (
            await self.session.execute(
                select(StudentStreak).where(StudentStreak.student_id == student_id)
            )
        ).scalar_one_or_none()
        if streak_row is None:
            streak_row = StudentStreak(student_id=student_id)
            self.session.add(streak_row)
        streak_row.current_streak = current_streak
        streak_row.longest_streak = max(longest, current_streak)
        streak_row.last_qualifying_date = qualifying_dates[-1] if qualifying_dates else None
        streak_row.calculated_at = now
        await self.session.commit()

        return {
            "current_streak": streak_row.current_streak,
            "longest_streak": streak_row.longest_streak,
            "last_qualifying_date": streak_row.last_qualifying_date.isoformat() if streak_row.last_qualifying_date else None,
            "total_active_study_seconds": sum(v["secs"] for v in by_day.values()),
        }

    async def get_activity_calendar(self, *, student_id: uuid.UUID) -> dict:
        streak_info = await self.recompute_daily_activity_and_streak(student_id=student_id)
        days = (
            await self.session.execute(
                select(StudentDailyActivity)
                .where(StudentDailyActivity.student_id == student_id)
                .order_by(StudentDailyActivity.activity_date.desc())
                .limit(90)
            )
        ).scalars().all()
        return {
            "timezone": "Asia/Kolkata",
            "streak": streak_info,
            "days": [
                {
                    "date": d.activity_date.isoformat(),
                    "active_study_seconds": d.active_study_seconds,
                    "completed_materials": d.completed_materials,
                    "completed_tests": d.completed_tests,
                    "flashcard_reviews": d.flashcard_reviews,
                    "qualifying_learning_day": d.qualifying_learning_day,
                }
                for d in reversed(days)
            ],
        }

    # ------------------------------------------------------------------
    # Mistake Patterns, Readiness, Achievements & Recommendations
    # ------------------------------------------------------------------
    async def get_mistake_patterns(self, *, student_id: uuid.UUID) -> list[dict]:
        mistakes = (
            await self.session.execute(
                select(StudentMistake)
                .where(StudentMistake.student_id == student_id)
                .order_by(StudentMistake.created_at.desc())
            )
        ).scalars().all()
        return [
            {
                "mistake_id": str(m.id),
                "question_id": str(m.question_id),
                "attempt_id": str(m.attempt_id) if m.attempt_id else None,
                "mistake_count": 1,
                "mastery_status": "RESOLVED" if m.is_resolved else "OPEN",
                "is_resolved": m.is_resolved,
                "notes": m.notes,
                "classification": "UNKNOWN",
                "classification_note": "Self-tag or review explanation to confirm root cause.",
                "last_wrong_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in mistakes
        ]

    async def get_readiness_indicator(self, *, student_id: uuid.UUID) -> dict:
        perf = await self.get_examination_performance(student_id=student_id)
        syl = await self.get_syllabus_progress(student_id=student_id)
        topics = await self.get_topic_mastery(student_id=student_id)
        streak = await self.recompute_daily_activity_and_streak(student_id=student_id)

        tests_count = perf["total_completed_tests"]
        q_count = perf["total_eligible_questions"]
        if tests_count == 0 or q_count < 3:
            level = ReadinessLevel.INSUFFICIENT_DATA.value
            score = 0.0
            limitations = "Complete at least 1 mock test (3+ questions) for an educational readiness estimate."
        else:
            mastered_ratio = (
                (sum(1 for t in topics if t["mastery_status"] in {"PROFICIENT", "MASTERED"}) / len(topics)) * 100.0
                if topics
                else 0.0
            )
            consistency_score = min(100.0, streak["current_streak"] * 15.0)
            score = round(
                (syl["overall_syllabus_completion"] * 0.25)
                + (perf["overall_accuracy"] * 0.35)
                + (mastered_ratio * 0.25)
                + (consistency_score * 0.15),
                2,
            )
            if score >= 80:
                level = ReadinessLevel.MOCK_TEST_READY.value
            elif score >= 65:
                level = ReadinessLevel.ADVANCED_PREPARATION.value
            elif score >= 45:
                level = ReadinessLevel.DEVELOPING_READINESS.value
            elif score >= 25:
                level = ReadinessLevel.BUILDING_FOUNDATION.value
            else:
                level = ReadinessLevel.EARLY_PREPARATION.value
            limitations = "Educational guidance metric only — not a statistical prediction of TNPSC selection or rank."

        snap = StudentReadinessSnapshot(
            student_id=student_id,
            readiness_score=score,
            readiness_level=level,
            component_metrics={
                "syllabus_completion": syl["overall_syllabus_completion"],
                "overall_accuracy": perf["overall_accuracy"],
                "current_streak": streak["current_streak"],
                "tests_completed": tests_count,
            },
            evidence_limitations=limitations,
            algorithm_version="readiness_v1",
        )
        self.session.add(snap)
        await self.session.commit()
        return {
            "readiness_score": score,
            "readiness_level": level,
            "component_metrics": snap.component_metrics,
            "evidence_limitations": limitations,
            "algorithm_version": "readiness_v1",
        }

    async def evaluate_achievements(self, *, student_id: uuid.UUID) -> list[dict]:
        perf = await self.get_examination_performance(student_id=student_id)
        streak = await self.recompute_daily_activity_and_streak(student_id=student_id)
        topics = await self.get_topic_mastery(student_id=student_id)

        qualified: list[tuple[str, str, dict]] = []
        if perf["total_completed_tests"] >= 1:
            qualified.append(("FIRST_MOCK_TEST", "First Completed Mock Examination", {"tests": perf["total_completed_tests"]}))
        if perf["total_completed_tests"] >= 10:
            qualified.append(("TEN_MOCK_TESTS", "10 Mock Examinations Completed", {"tests": perf["total_completed_tests"]}))
        if streak["longest_streak"] >= 7:
            qualified.append(("CONSISTENT_WEEK", "7-Day Consistent Study Streak", {"longest_streak": streak["longest_streak"]}))
        if any(t["mastery_status"] == MasteryStatus.MASTERED.value for t in topics):
            qualified.append(("FIRST_MASTERED_TOPIC", "Verified Topic Mastery Achieved", {"mastered_topics": sum(1 for t in topics if t["mastery_status"] == MasteryStatus.MASTERED.value)}))

        existing = {
            r.achievement_type: r
            for r in (
                await self.session.execute(
                    select(StudentAchievement).where(StudentAchievement.student_id == student_id)
                )
            )
            .scalars()
            .all()
        }
        for a_type, a_name, ev in qualified:
            if a_type not in existing:
                row = StudentAchievement(
                    student_id=student_id,
                    achievement_type=a_type,
                    achievement_name=a_name,
                    qualification_evidence=ev,
                )
                self.session.add(row)
                existing[a_type] = row
        await self.session.commit()
        return [
            {
                "achievement_type": r.achievement_type,
                "achievement_name": r.achievement_name,
                "qualification_evidence": r.qualification_evidence,
                "awarded_at": r.awarded_at.isoformat(),
            }
            for r in existing.values()
            if r.revoked_at is None
        ]

    async def get_recommendations(self, *, student_id: uuid.UUID) -> list[dict]:
        topics = await self.get_topic_mastery(student_id=student_id)
        mistakes = await self.get_mistake_patterns(student_id=student_id)
        recs: list[dict] = []

        weak_topics = [t for t in topics if t["mastery_status"] in {MasteryStatus.NEEDS_REVISION.value, MasteryStatus.DEVELOPING.value}]
        for idx, wt in enumerate(weak_topics[:3], start=1):
            recs.append(
                {
                    "id": f"rec-topic-{wt['topic_id']}",
                    "recommendation_type": "REVISE_WEAK_TOPIC",
                    "priority": idx,
                    "title": f"Revise {wt['topic_name_en']}",
                    "reason": f"Current topic accuracy/mastery is {wt['mastery_score']}% across {wt['evidence_sample_size']} assessed questions.",
                    "action_path": "/dashboard/study-materials",
                    "status": "ACTIVE",
                }
            )
        if mistakes:
            recs.append(
                {
                    "id": "rec-mistakes",
                    "recommendation_type": "REVIEW_INCORRECT_ANSWERS",
                    "priority": len(recs) + 1,
                    "title": f"Review {len(mistakes)} Recurring Mistake(s)",
                    "reason": "Revisit questions missed in previous mock tests to strengthen recall.",
                    "action_path": "/dashboard/question-bank",
                    "status": "ACTIVE",
                }
            )
        if not recs:
            recs.append(
                {
                    "id": "rec-start-mock",
                    "recommendation_type": "ATTEND_MOCK_TEST",
                    "priority": 1,
                    "title": "Take a Baseline Mock Test",
                    "reason": "Complete at least one mock examination to unlock subject mastery and gap diagnostics.",
                    "action_path": "/dashboard/mock-tests",
                    "status": "ACTIVE",
                }
            )
        return recs

    # ------------------------------------------------------------------
    # Student Dashboard & Grounded Gemini Performance Insights
    # ------------------------------------------------------------------
    async def get_student_dashboard(self, *, user: User) -> dict:
        await self.ensure_metric_definitions()
        perf = await self.get_examination_performance(student_id=user.id)
        subjects = await self.get_subject_analytics(student_id=user.id)
        topics = await self.get_topic_mastery(student_id=user.id)
        syl = await self.get_syllabus_progress(student_id=user.id)
        activity = await self.get_activity_calendar(student_id=user.id)
        readiness = await self.get_readiness_indicator(student_id=user.id)
        achievements = await self.evaluate_achievements(student_id=user.id)
        recommendations = await self.get_recommendations(student_id=user.id)
        insights = (
            await self.session.execute(
                select(AIPerformanceInsight)
                .where(AIPerformanceInsight.student_id == user.id)
                .order_by(AIPerformanceInsight.generated_at.desc())
                .limit(5)
            )
        ).scalars().all()

        return {
            "student": {
                "id": str(user.id),
                "full_name": user.full_name,
                "preferred_language": user.preferred_language,
                "target_examination_id": str(user.target_examination_id) if user.target_examination_id else None,
            },
            "kpis": {
                "tests_completed": perf["total_completed_tests"],
                "average_score": perf["average_score"],
                "highest_score": perf["highest_score"],
                "overall_accuracy": perf["overall_accuracy"],
                "questions_attempted": perf["correct_answers"] + perf["incorrect_answers"],
                "total_active_study_seconds": activity["streak"]["total_active_study_seconds"],
                "syllabus_completion": syl["overall_syllabus_completion"],
                "current_streak": activity["streak"]["current_streak"],
            },
            "performance": perf,
            "subjects": subjects,
            "weak_topics": [t for t in topics if t["mastery_status"] in {"NEEDS_REVISION", "DEVELOPING"}][:5],
            "syllabus_summary": {
                "overall_syllabus_completion": syl["overall_syllabus_completion"],
                "available_content_completion": syl["available_content_completion"],
                "topics_completed": syl["topics_completed"],
                "total_topics": syl["total_topics"],
            },
            "activity": activity,
            "readiness": readiness,
            "achievements": achievements,
            "recommendations": recommendations,
            "ai_insights": [
                {
                    "id": str(i.id),
                    "insight_type": i.insight_type,
                    "title": i.title,
                    "description": i.description,
                    "evidence_limitations": i.evidence_limitations,
                    "model_name": i.model_name,
                    "generated_at": i.generated_at.isoformat(),
                }
                for i in insights
            ],
        }

    async def generate_ai_insights(self, *, user: User) -> list[dict]:
        perf = await self.get_examination_performance(student_id=user.id)
        subjects = await self.get_subject_analytics(student_id=user.id)
        syl = await self.get_syllabus_progress(student_id=user.id)

        payload = {
            "tests_completed": perf["total_completed_tests"],
            "average_score": perf["average_score"],
            "overall_accuracy": perf["overall_accuracy"],
            "score_improvement": perf["score_improvement"],
            "syllabus_completion": syl["overall_syllabus_completion"],
            "subjects": [
                {"name": s["subject_name_en"], "accuracy": s["accuracy"], "status": s["performance_status"]}
                for s in subjects[:8]
            ],
        }
        checksum = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

        # Reuse valid insight if underlying metrics are unchanged
        existing = (
            await self.session.execute(
                select(AIPerformanceInsight)
                .where(
                    AIPerformanceInsight.student_id == user.id,
                    AIPerformanceInsight.metric_checksum == checksum,
                )
                .order_by(AIPerformanceInsight.generated_at.desc())
            )
        ).scalars().all()
        if existing:
            return [
                {
                    "id": str(i.id),
                    "insight_type": i.insight_type,
                    "title": i.title,
                    "description": i.description,
                    "evidence_limitations": i.evidence_limitations,
                    "model_name": i.model_name,
                    "cached": True,
                }
                for i in existing
            ]

        if perf["total_completed_tests"] == 0:
            insight = AIPerformanceInsight(
                student_id=user.id,
                insight_type="INSUFFICIENT_DATA",
                title="Baseline Assessment Needed",
                description="Complete your first mock test so TNPSC AI Academy can analyze your subject accuracy and recommend targeted revision.",
                supporting_metrics=payload,
                evidence_limitations="No completed eligible mock examinations recorded yet.",
                metric_checksum=checksum,
                model_name="deterministic-fallback",
                prompt_version="v1.0",
            )
            self.session.add(insight)
            await self.session.commit()
            return [
                {
                    "id": str(insight.id),
                    "insight_type": insight.insight_type,
                    "title": insight.title,
                    "description": insight.description,
                    "evidence_limitations": insight.evidence_limitations,
                    "model_name": insight.model_name,
                    "cached": False,
                }
            ]

        model_used = self.settings.GEMINI_MODEL
        desc_text = ""
        try:
            if self.settings.is_gemini_configured:
                lang_note = "Respond in Tamil (தமிழ்)." if user.preferred_language == "ta" else "Respond in clear English."
                desc_text = await AIService(self.session).generate_text(
                    f"Interpret these deterministic TNPSC student analytics metrics without inventing any new scores or promising exam ranks.\n"
                    f"Metrics: {json.dumps(payload)}\n{lang_note}\nProvide 3 concise actionable insights.",
                    operation_type="PHASE7_PERFORMANCE_INSIGHTS",
                    user_id=user.id,
                )
        except Exception:
            desc_text = ""

        if not desc_text:
            model_used = "deterministic-fallback"
            desc_text = (
                f"Across {perf['total_completed_tests']} completed test(s), your average score is "
                f"{perf['average_score']}% with {perf['overall_accuracy']}% objective accuracy. "
                f"Syllabus completion stands at {syl['overall_syllabus_completion']}%."
            )

        insight = AIPerformanceInsight(
            student_id=user.id,
            insight_type="PERFORMANCE_SUMMARY",
            title="Performance & Revision Summary",
            description=desc_text[:3000],
            supporting_metrics=payload,
            evidence_limitations="Based strictly on released eligible results; does not predict TNPSC rank.",
            metric_checksum=checksum,
            model_name=model_used,
            prompt_version="v1.0",
        )
        self.session.add(insight)
        await self.session.commit()
        return [
            {
                "id": str(insight.id),
                "insight_type": insight.insight_type,
                "title": insight.title,
                "description": insight.description,
                "evidence_limitations": insight.evidence_limitations,
                "model_name": insight.model_name,
                "cached": False,
            }
        ]

    # ------------------------------------------------------------------
    # Comparable Attempts & Enterprise Leaderboards
    # ------------------------------------------------------------------
    async def compare_attempts(
        self, *, student_id: uuid.UUID, attempt_ids: list[uuid.UUID]
    ) -> dict:
        if len(attempt_ids) < 2:
            raise ValidationError("Select at least two attempts to compare.")
        rows = await self._fetch_eligible_results(student_id=student_id)
        selected = [r for r in rows if r[1].id in set(attempt_ids)]
        if len(selected) < 2:
            raise NotFoundError("Selected eligible attempts not found.")
        test_ids = {r[3].id for r in selected}
        comparable = len(test_ids) == 1
        disclosure = (
            "Attempts belong to the same examination template and are directly comparable."
            if comparable
            else "Attempts span different examinations/patterns; treat score deltas as indicative only."
        )
        return {
            "comparable": comparable,
            "disclosure": disclosure,
            "attempts": [
                {
                    "attempt_id": str(att.id),
                    "test_title": tpl.title_en,
                    "attempt_number": att.attempt_number,
                    "percentage": float(res.percentage),
                    "accuracy": float(res.accuracy),
                    "correct_count": res.correct_count,
                    "incorrect_count": res.incorrect_count,
                    "unanswered_count": res.unanswered_count,
                    "time_taken_seconds": res.time_taken_seconds,
                }
                for res, att, _, tpl in selected
            ],
        }

    async def get_enterprise_leaderboard(
        self, *, current_user_id: uuid.UUID, test_id: uuid.UUID | None = None
    ) -> dict:
        stmt = (
            select(LeaderboardEntry, User, TestVersion, TestTemplate)
            .join(User, LeaderboardEntry.student_id == User.id)
            .join(TestVersion, LeaderboardEntry.test_version_id == TestVersion.id)
            .join(TestTemplate, TestVersion.test_id == TestTemplate.id)
            .order_by(LeaderboardEntry.rank_position.asc())
            .limit(100)
        )
        if test_id:
            stmt = stmt.where(TestTemplate.id == test_id)
        rows = (await self.session.execute(stmt)).all()
        entries = []
        my_rank = None
        for lb, u, tv, tpl in rows:
            is_me = u.id == current_user_id
            if is_me:
                my_rank = lb.rank_position
            # Privacy-preserving display name (no email or mobile)
            display = u.full_name if lb.is_public_opt_in or is_me else f"Aspirant #{str(u.id)[:6].upper()}"
            entries.append(
                {
                    "rank": lb.rank_position,
                    "display_name": display,
                    "test_title": tpl.title_en,
                    "total_marks": float(lb.total_marks),
                    "accuracy": float(lb.accuracy),
                    "time_taken_seconds": lb.time_taken_seconds,
                    "is_current_user": is_me,
                }
            )
        return {
            "participant_count": len(entries),
            "my_rank": my_rank,
            "entries": entries,
        }

    # ------------------------------------------------------------------
    # Administrator Student Intelligence, Cohorts, Content & Data Quality
    # ------------------------------------------------------------------
    async def get_admin_analytics_dashboard(self) -> dict:
        stu_role = (
            await self.session.execute(select(Role).where(Role.name == RoleName.STUDENT.value))
        ).scalar_one_or_none()
        approved_students = 0
        if stu_role:
            approved_students = int(
                (
                    await self.session.execute(
                        select(func.count(User.id))
                        .join(UserRoleAssignment, User.id == UserRoleAssignment.user_id)
                        .where(
                            UserRoleAssignment.role_id == stu_role.id,
                            User.account_status == AccountStatus.APPROVED.value,
                        )
                    )
                ).scalar_one()
            )

        res_rows = (
            await self.session.execute(
                select(ExamResult, ExamAttempt)
                .join(ExamAttempt, ExamResult.attempt_id == ExamAttempt.id)
                .where(
                    ExamResult.is_latest.is_(True),
                    ExamResult.published_at.is_not(None),
                    ExamAttempt.status != AttemptStatus.INVALIDATED.value,
                )
            )
        ).all()
        total_attempts = len(res_rows)
        students_with_exams = len({att.student_id for _, att in res_rows})
        avg_score = (
            round(sum(float(r.percentage) for r, _ in res_rows) / total_attempts, 2)
            if total_attempts
            else 0.0
        )
        avg_acc = (
            round(sum(float(r.accuracy) for r, _ in res_rows) / total_attempts, 2)
            if total_attempts
            else 0.0
        )

        # Published content coverage
        total_topics = int((await self.session.execute(select(func.count(Topic.id)))).scalar_one())
        pub_mats = int(
            (
                await self.session.execute(
                    select(func.count(StudyMaterial.id)).where(
                        StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value
                    )
                )
            ).scalar_one()
        )
        total_study_secs = int(
            (
                await self.session.execute(
                    select(func.coalesce(func.sum(LearningSession.active_duration_seconds), 0))
                )
            ).scalar_one()
        )

        return {
            "kpis": {
                "total_approved_students": approved_students,
                "students_with_completed_examinations": students_with_exams,
                "students_with_insufficient_data": max(0, approved_students - students_with_exams),
                "total_examination_attempts": total_attempts,
                "average_normalized_score": avg_score,
                "average_objective_accuracy": avg_acc,
                "total_active_study_seconds": total_study_secs,
                "total_syllabus_topics": total_topics,
                "published_study_materials": pub_mats,
            },
            "sample_size": total_attempts,
        }

    async def get_admin_cohorts(self) -> list[dict]:
        rows = (
            await self.session.execute(
                select(User.target_examination_id, func.count(User.id))
                .where(User.account_status == AccountStatus.APPROVED.value)
                .group_by(User.target_examination_id)
            )
        ).all()
        return [
            {
                "exam_category_id": str(eid) if eid else "UNASSIGNED",
                "student_count": int(cnt),
                "privacy_threshold_met": int(cnt) >= 3,
            }
            for eid, cnt in rows
        ]

    async def get_content_effectiveness(self) -> list[dict]:
        mats = (
            await self.session.execute(
                select(StudyMaterial).where(
                    StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value
                )
            )
        ).scalars().all()
        out = []
        for m in mats[:50]:
            readers = int(
                (
                    await self.session.execute(
                        select(func.count(ReadingProgress.id)).where(
                            ReadingProgress.resource_id == str(m.id)
                        )
                    )
                ).scalar_one()
            )
            completed = int(
                (
                    await self.session.execute(
                        select(func.count(ReadingProgress.id)).where(
                            ReadingProgress.resource_id == str(m.id),
                            ReadingProgress.progress_status == "COMPLETED",
                        )
                    )
                ).scalar_one()
            )
            fb_count = int(
                (
                    await self.session.execute(
                        select(func.count(ContentFeedback.id)).where(
                            ContentFeedback.resource_id == str(m.id)
                        )
                    )
                ).scalar_one()
            )
            out.append(
                {
                    "material_id": str(m.id),
                    "title": m.title_en,
                    "unique_readers": readers,
                    "completed_count": completed,
                    "feedback_count": fb_count,
                    "causal_note": "Engagement metrics only; does not establish standalone causation.",
                }
            )
        return out

    async def get_question_quality(self) -> list[dict]:
        stats = (
            await self.session.execute(
                select(QuestionStatistic, QuestionBank)
                .join(QuestionBank, QuestionStatistic.question_id == QuestionBank.id)
                .order_by(QuestionStatistic.total_attempts.desc())
                .limit(50)
            )
        ).all()
        return [
            {
                "question_id": str(qb.id),
                "question_code": qb.question_code,
                "difficulty_level": qb.difficulty_level,
                "total_attempts": st.total_attempts,
                "correct_count": st.correct_count,
                "accuracy_pct": round((st.correct_count / st.total_attempts) * 100, 2) if st.total_attempts else 0.0,
                "sufficient_sample": st.total_attempts >= 10,
                "review_flag": st.total_attempts >= 10 and (st.correct_count / st.total_attempts) < 0.25,
            }
            for st, qb in stats
        ]

    async def get_data_quality_report(self) -> dict:
        unmapped_qs = int(
            (
                await self.session.execute(
                    select(func.count(QuestionBank.id)).where(QuestionBank.topic_id.is_(None))
                )
            ).scalar_one()
        )
        invalidated_attempts = int(
            (
                await self.session.execute(
                    select(func.count(ExamAttempt.id)).where(
                        ExamAttempt.status == AttemptStatus.INVALIDATED.value
                    )
                )
            ).scalar_one()
        )
        stale_sessions = int(
            (
                await self.session.execute(
                    select(func.count(LearningSession.id)).where(
                        LearningSession.session_status == "ACTIVE"
                    )
                )
            ).scalar_one()
        )
        return {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "checks": [
                {
                    "check": "questions_missing_topic_mapping",
                    "count": unmapped_qs,
                    "status": "WARNING" if unmapped_qs > 0 else "OK",
                },
                {
                    "check": "invalidated_attempts_excluded",
                    "count": invalidated_attempts,
                    "status": "OK",
                },
                {
                    "check": "active_unclosed_learning_sessions",
                    "count": stale_sessions,
                    "status": "INFO",
                },
            ],
        }
