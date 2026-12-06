"""Phase 8A: Student Learning Profile, Study Availability & Deterministic Learning Goal Service."""

from datetime import date, datetime, time, timedelta, timezone
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.models.adaptive_learning import (
    ExamDateSource,
    LearningGoal,
    LearningGoalStatus,
    PreparationLevel,
    StudentLearningProfile,
    StudentStudyAvailability,
)
from app.models.analytics import LearningSession, StudentSubjectMetric, TopicMastery
from app.models.exam_attempt import AttemptStatus, ExamAttempt, ExamResult
from app.models.learning import StudyMaterial
from app.models.student_learning import FlashcardReview, ReadingProgress
from app.models.syllabus import ExamCategory, Subject, SyllabusVersion, Topic, Unit
from app.models.user import User

IST_TZ = ZoneInfo("Asia/Kolkata")


class LearningProfileService:
    """Manages student learning profiles, study availability, and real-data-driven learning goals."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_profile(self, *, student_id: uuid.UUID) -> dict:
        profile = (
            await self.session.execute(
                select(StudentLearningProfile).where(StudentLearningProfile.student_id == student_id)
            )
        ).scalar_one_or_none()
        slots = (
            await self.session.execute(
                select(StudentStudyAvailability)
                .where(StudentStudyAvailability.student_id == student_id)
                .order_by(StudentStudyAvailability.day_of_week.asc(), StudentStudyAvailability.start_time.asc())
            )
        ).scalars().all()

        if profile is None:
            return {
                "configured": False,
                "profile": None,
                "availability": [self._serialize_slot(s) for s in slots],
            }

        exam_name = None
        if profile.target_exam_id:
            ex = (
                await self.session.execute(
                    select(ExamCategory).where(ExamCategory.id == profile.target_exam_id)
                )
            ).scalar_one_or_none()
            exam_name = ex.name_en if ex else None

        remaining_days = None
        if profile.target_exam_date:
            today_ist = datetime.now(IST_TZ).date()
            remaining_days = max(0, (profile.target_exam_date - today_ist).days)

        return {
            "configured": True,
            "profile": {
                "id": str(profile.id),
                "student_id": str(profile.student_id),
                "target_exam_id": str(profile.target_exam_id) if profile.target_exam_id else None,
                "target_exam_name": exam_name,
                "syllabus_version_id": str(profile.syllabus_version_id) if profile.syllabus_version_id else None,
                "target_exam_date": profile.target_exam_date.isoformat() if profile.target_exam_date else None,
                "exam_date_source": profile.exam_date_source,
                "remaining_calendar_days": remaining_days,
                "preparation_start_date": profile.preparation_start_date.isoformat() if profile.preparation_start_date else None,
                "preparation_level": profile.preparation_level,
                "preferred_language": profile.preferred_language,
                "preferred_explanation_style": profile.preferred_explanation_style,
                "learning_preferences": profile.learning_preferences or {},
                "daily_available_minutes": profile.daily_available_minutes,
                "weekly_available_minutes": profile.weekly_available_minutes,
                "max_daily_workload_minutes": profile.max_daily_workload_minutes,
                "preferred_sessions": profile.preferred_sessions or [],
                "rest_days": profile.rest_days or [],
                "notification_preferences": profile.notification_preferences or {},
                "personalization_enabled": profile.personalization_enabled,
                "diagnostic_completed": profile.diagnostic_completed,
                "timezone": profile.timezone,
            },
            "availability": [self._serialize_slot(s) for s in slots],
        }

    async def upsert_profile(self, *, student_id: uuid.UUID, data: dict) -> dict:
        target_exam_id = data.get("target_exam_id")
        syllabus_version_id = data.get("syllabus_version_id")
        if target_exam_id:
            ex = (
                await self.session.execute(
                    select(ExamCategory).where(ExamCategory.id == target_exam_id)
                )
            ).scalar_one_or_none()
            if ex is None:
                raise NotFoundError("Target examination category not found.")
        if syllabus_version_id:
            sv = (
                await self.session.execute(
                    select(SyllabusVersion).where(SyllabusVersion.id == syllabus_version_id)
                )
            ).scalar_one_or_none()
            if sv is None:
                raise NotFoundError("Syllabus version not found.")

        prep_level = data.get("preparation_level", PreparationLevel.BEGINNER.value)
        if prep_level not in {e.value for e in PreparationLevel}:
            raise ValidationError("Invalid preparation_level.")

        exam_date_source = data.get("exam_date_source")
        target_exam_date = data.get("target_exam_date")
        if target_exam_date and not exam_date_source:
            exam_date_source = ExamDateSource.STUDENT_EXPECTED.value
        elif not target_exam_date and not exam_date_source:
            exam_date_source = ExamDateSource.OPEN_ENDED.value

        if exam_date_source not in {e.value for e in ExamDateSource}:
            raise ValidationError("Invalid exam_date_source.")

        daily_min = int(data.get("daily_available_minutes", 120))
        weekly_min = int(data.get("weekly_available_minutes", daily_min * 6))
        max_daily = int(data.get("max_daily_workload_minutes", max(daily_min, 180)))
        if daily_min < 15 or daily_min > 720:
            raise ValidationError("daily_available_minutes must be between 15 and 720.")
        if weekly_min < daily_min or weekly_min > 5040:
            raise ValidationError("weekly_available_minutes must be >= daily_available_minutes and <= 5040.")
        if max_daily < daily_min or max_daily > 960:
            raise ValidationError("max_daily_workload_minutes must be >= daily_available_minutes and <= 960.")

        rest_days = data.get("rest_days", [])
        if any(not isinstance(d, int) or d < 0 or d > 6 for d in rest_days):
            raise ValidationError("rest_days must contain integers from 0 (Monday) to 6 (Sunday).")

        profile = (
            await self.session.execute(
                select(StudentLearningProfile).where(StudentLearningProfile.student_id == student_id)
            )
        ).scalar_one_or_none()

        if profile is None:
            profile = StudentLearningProfile(
                student_id=student_id,
                preparation_start_date=data.get("preparation_start_date") or datetime.now(IST_TZ).date(),
            )
            self.session.add(profile)

        for field in (
            "target_exam_id",
            "syllabus_version_id",
            "target_exam_date",
            "preferred_language",
            "preferred_explanation_style",
            "learning_preferences",
            "preferred_sessions",
            "notification_preferences",
            "personalization_enabled",
            "diagnostic_completed",
            "timezone",
        ):
            if field in data and data[field] is not None:
                setattr(profile, field, data[field])

        profile.exam_date_source = exam_date_source
        profile.preparation_level = prep_level
        profile.daily_available_minutes = daily_min
        profile.weekly_available_minutes = weekly_min
        profile.max_daily_workload_minutes = max_daily
        profile.rest_days = sorted(set(rest_days))

        if target_exam_id:
            user = (await self.session.execute(select(User).where(User.id == student_id))).scalar_one_or_none()
            if user is not None:
                user.target_examination_id = target_exam_id

        await self.session.commit()
        return await self.get_profile(student_id=student_id)

    async def get_availability(self, *, student_id: uuid.UUID) -> list[dict]:
        slots = (
            await self.session.execute(
                select(StudentStudyAvailability)
                .where(StudentStudyAvailability.student_id == student_id)
                .order_by(StudentStudyAvailability.day_of_week.asc(), StudentStudyAvailability.start_time.asc())
            )
        ).scalars().all()
        return [self._serialize_slot(s) for s in slots]

    async def put_availability(self, *, student_id: uuid.UUID, slots: list[dict]) -> list[dict]:
        by_day: dict[int, list[tuple[time, time, bool]]] = {}
        parsed_rows: list[StudentStudyAvailability] = []
        total_weekly_minutes = 0
        rest_days: set[int] = set()

        for slot in slots:
            dow = int(slot["day_of_week"])
            if dow < 0 or dow > 6:
                raise ValidationError("day_of_week must be between 0 (Monday) and 6 (Sunday).")
            st = slot["start_time"] if isinstance(slot["start_time"], time) else time.fromisoformat(str(slot["start_time"]))
            et = slot["end_time"] if isinstance(slot["end_time"], time) else time.fromisoformat(str(slot["end_time"]))
            if et <= st:
                raise ValidationError(f"end_time must be after start_time for day {dow}.")
            is_rest = bool(slot.get("is_rest_day", False))
            is_avail = False if is_rest else bool(slot.get("is_available", True))
            if is_rest:
                rest_days.add(dow)

            for prev_st, prev_et, _ in by_day.get(dow, []):
                if st < prev_et and et > prev_st:
                    raise ValidationError(f"Overlapping availability slot detected on day {dow}.")
            by_day.setdefault(dow, []).append((st, et, is_avail))

            if is_avail and not is_rest:
                mins = int((datetime.combine(date.today(), et) - datetime.combine(date.today(), st)).total_seconds() // 60)
                total_weekly_minutes += mins

            parsed_rows.append(
                StudentStudyAvailability(
                    student_id=student_id,
                    day_of_week=dow,
                    start_time=st,
                    end_time=et,
                    is_available=is_avail,
                    is_rest_day=is_rest,
                    timezone=slot.get("timezone", "Asia/Kolkata"),
                )
            )

        await self.session.execute(
            delete(StudentStudyAvailability).where(StudentStudyAvailability.student_id == student_id)
        )
        for row in parsed_rows:
            self.session.add(row)

        profile = (
            await self.session.execute(
                select(StudentLearningProfile).where(StudentLearningProfile.student_id == student_id)
            )
        ).scalar_one_or_none()
        if profile is not None:
            if total_weekly_minutes > 0:
                profile.weekly_available_minutes = total_weekly_minutes
            if rest_days:
                profile.rest_days = sorted(rest_days)

        await self.session.commit()
        return await self.get_availability(student_id=student_id)

    @staticmethod
    def _serialize_slot(s: StudentStudyAvailability) -> dict:
        return {
            "id": str(s.id),
            "day_of_week": s.day_of_week,
            "start_time": s.start_time.strftime("%H:%M"),
            "end_time": s.end_time.strftime("%H:%M"),
            "is_available": s.is_available,
            "is_rest_day": s.is_rest_day,
            "timezone": s.timezone,
        }

    # ------------------------------------------------------------------
    # Learning Goals (real deterministic progress)
    # ------------------------------------------------------------------
    async def list_goals(self, *, student_id: uuid.UUID) -> list[dict]:
        goals = (
            await self.session.execute(
                select(LearningGoal)
                .where(LearningGoal.student_id == student_id)
                .order_by(LearningGoal.priority.asc(), LearningGoal.created_at.desc())
            )
        ).scalars().all()
        today_ist = datetime.now(IST_TZ).date()
        dirty = False
        for g in goals:
            if g.status in {LearningGoalStatus.ACTIVE.value, LearningGoalStatus.OVERDUE.value}:
                actual = await self._compute_goal_progress(student_id=student_id, goal=g)
                if abs(g.current_value - actual) >= 0.01:
                    g.current_value = actual
                    dirty = True
                if g.current_value >= g.target_value and g.status != LearningGoalStatus.COMPLETED.value:
                    g.status = LearningGoalStatus.COMPLETED.value
                    g.completed_at = datetime.now(timezone.utc)
                    dirty = True
                elif g.target_date and g.target_date < today_ist and g.status == LearningGoalStatus.ACTIVE.value:
                    g.status = LearningGoalStatus.OVERDUE.value
                    dirty = True
        if dirty:
            await self.session.commit()
        return [self._serialize_goal(g) for g in goals]

    async def create_goal(self, *, student_id: uuid.UUID, data: dict) -> dict:
        target_val = float(data.get("target_value", 100.0))
        if target_val <= 0:
            raise ValidationError("target_value must be positive.")
        goal = LearningGoal(
            student_id=student_id,
            exam_category_id=data.get("exam_category_id"),
            goal_type=data["goal_type"],
            title=data["title"].strip(),
            target_value=target_val,
            current_value=0.0,
            subject_id=data.get("subject_id"),
            topic_id=data.get("topic_id"),
            starts_at=data.get("starts_at") or datetime.now(IST_TZ).date(),
            target_date=data.get("target_date"),
            priority=int(data.get("priority", 1)),
            completion_criteria=data.get("completion_criteria"),
            status=data.get("status", LearningGoalStatus.ACTIVE.value),
        )
        self.session.add(goal)
        await self.session.flush()
        goal.current_value = await self._compute_goal_progress(student_id=student_id, goal=goal)
        await self.session.commit()
        await self.session.refresh(goal)
        return self._serialize_goal(goal)

    async def update_goal(self, *, student_id: uuid.UUID, goal_id: uuid.UUID, data: dict) -> dict:
        goal = (
            await self.session.execute(
                select(LearningGoal).where(LearningGoal.id == goal_id, LearningGoal.student_id == student_id)
            )
        ).scalar_one_or_none()
        if goal is None:
            raise NotFoundError("Learning goal not found.")
        for field in ("title", "target_value", "target_date", "priority", "completion_criteria", "status"):
            if field in data and data[field] is not None:
                if field == "status" and data[field] not in {e.value for e in LearningGoalStatus}:
                    raise ValidationError("Invalid learning goal status.")
                setattr(goal, field, data[field])
        await self.session.commit()
        await self.session.refresh(goal)
        return self._serialize_goal(goal)

    async def delete_goal(self, *, student_id: uuid.UUID, goal_id: uuid.UUID) -> None:
        goal = (
            await self.session.execute(
                select(LearningGoal).where(LearningGoal.id == goal_id, LearningGoal.student_id == student_id)
            )
        ).scalar_one_or_none()
        if goal is None:
            raise NotFoundError("Learning goal not found.")
        await self.session.delete(goal)
        await self.session.commit()

    async def _compute_goal_progress(self, *, student_id: uuid.UUID, goal: LearningGoal) -> float:
        gtype = goal.goal_type.upper()
        if gtype == "MOCK_TESTS":
            cnt = (
                await self.session.execute(
                    select(func.count(ExamResult.id))
                    .join(ExamAttempt, ExamResult.attempt_id == ExamAttempt.id)
                    .where(
                        ExamAttempt.student_id == student_id,
                        ExamAttempt.status != AttemptStatus.INVALIDATED.value,
                        ExamResult.is_latest.is_(True),
                        ExamResult.published_at.isnot(None),
                    )
                )
            ).scalar_one()
            return float(cnt or 0)
        if gtype == "FLASHCARD_REVIEWS":
            cnt = (
                await self.session.execute(
                    select(func.count(FlashcardReview.id)).where(FlashcardReview.student_id == student_id)
                )
            ).scalar_one()
            return float(cnt or 0)
        if gtype == "WEEKLY_STUDY_MINUTES":
            since = datetime.now(timezone.utc) - timedelta(days=7)
            secs = (
                await self.session.execute(
                    select(func.coalesce(func.sum(LearningSession.active_seconds), 0)).where(
                        LearningSession.student_id == student_id,
                        LearningSession.started_at >= since,
                    )
                )
            ).scalar_one()
            return round(float(secs or 0) / 60.0, 2)
        if gtype == "SUBJECT_ACCURACY" and goal.subject_id:
            metric = (
                await self.session.execute(
                    select(StudentSubjectMetric).where(
                        StudentSubjectMetric.student_id == student_id,
                        StudentSubjectMetric.subject_id == goal.subject_id,
                    )
                )
            ).scalar_one_or_none()
            return round(float(metric.accuracy), 2) if metric else 0.0
        if gtype == "COMPLETE_TOPIC" and goal.topic_id:
            tm = (
                await self.session.execute(
                    select(TopicMastery).where(
                        TopicMastery.student_id == student_id,
                        TopicMastery.topic_id == goal.topic_id,
                    )
                )
            ).scalar_one_or_none()
            return round(float(tm.mastery_score), 2) if tm else 0.0
        if gtype == "COMPLETE_SUBJECT" and goal.subject_id:
            total_topics = (
                await self.session.execute(
                    select(func.count(Topic.id))
                    .join(Unit, Topic.unit_id == Unit.id)
                    .where(Unit.subject_id == goal.subject_id)
                )
            ).scalar_one() or 0
            if total_topics == 0:
                return 0.0
            done_mats = (
                await self.session.execute(
                    select(func.count(func.distinct(StudyMaterial.topic_id)))
                    .join(
                        ReadingProgress,
                        (ReadingProgress.resource_id == func.cast(StudyMaterial.id, StudyMaterial.title_en.type))
                        & (ReadingProgress.student_id == student_id),
                    )
                    .where(
                        StudyMaterial.subject_id == goal.subject_id,
                        ReadingProgress.progress_status == "COMPLETED",
                        StudyMaterial.topic_id.isnot(None),
                    )
                )
            ).scalar_one() or 0
            return round((done_mats / total_topics) * 100.0, 2)
        return float(goal.current_value)

    @staticmethod
    def _serialize_goal(g: LearningGoal) -> dict:
        pct = round(min(100.0, (g.current_value / g.target_value) * 100.0), 2) if g.target_value > 0 else 0.0
        return {
            "id": str(g.id),
            "goal_type": g.goal_type,
            "title": g.title,
            "exam_category_id": str(g.exam_category_id) if g.exam_category_id else None,
            "subject_id": str(g.subject_id) if g.subject_id else None,
            "topic_id": str(g.topic_id) if g.topic_id else None,
            "target_value": g.target_value,
            "current_value": g.current_value,
            "progress_percentage": pct,
            "starts_at": g.starts_at.isoformat() if g.starts_at else None,
            "target_date": g.target_date.isoformat() if g.target_date else None,
            "priority": g.priority,
            "completion_criteria": g.completion_criteria,
            "status": g.status,
            "completed_at": g.completed_at.isoformat() if g.completed_at else None,
        }
