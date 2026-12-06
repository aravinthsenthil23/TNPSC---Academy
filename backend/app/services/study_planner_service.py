"""Phase 8C/8D/8F: Deterministic Study Plan Generator, Scheduler, Calendar & Replanning Engine."""

from datetime import date, datetime, time, timedelta, timezone
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.adaptive_learning import (
    PlanApprovalStatus,
    PriorityLevel,
    StudentLearningProfile,
    StudyPlan,
    StudyPlanAdjustment,
    StudyPlanStatus,
    StudyPlanTask,
    StudyPlanVersion,
    StudyTaskStatus,
)
from app.models.exam_attempt import AttemptStatus, ExamAttempt
from app.models.learning import MaterialPublicationStatus, StudyMaterial
from app.services.adaptive_engine_service import AdaptiveEngineService

IST_TZ = ZoneInfo("Asia/Kolkata")


class StudyPlannerService:
    """Deterministic study plan generator, constraint validator, calendar & replanning service."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def generate_study_plan(self, *, student_id: uuid.UUID, data: dict) -> dict:
        profile = (
            await self.session.execute(
                select(StudentLearningProfile).where(StudentLearningProfile.student_id == student_id)
            )
        ).scalar_one_or_none()

        tz_name = (profile.timezone if profile else None) or "Asia/Kolkata"
        tz = ZoneInfo(tz_name)
        today_local = datetime.now(tz).date()

        plan_type = data.get("plan_type", "WEEKLY")
        starts_at: date = data.get("starts_at") or today_local
        duration_days = int(data.get("duration_days") or (7 if plan_type == "WEEKLY" else 30 if plan_type == "MONTHLY" else 1 if plan_type == "DAILY" else 14))
        ends_at: date = data.get("ends_at") or (starts_at + timedelta(days=max(0, duration_days - 1)))

        if profile and profile.target_exam_date and ends_at > profile.target_exam_date:
            ends_at = profile.target_exam_date
        if ends_at < starts_at:
            raise ValidationError("Study plan end date cannot be before start date or target examination date.")

        daily_cap = int(data.get("daily_available_minutes") or (profile.daily_available_minutes if profile else 120))
        rest_days = set(profile.rest_days or []) if profile else set()
        exam_id = data.get("exam_category_id") or (profile.target_exam_id if profile else None)
        syllabus_version_id = data.get("syllabus_version_id") or (profile.syllabus_version_id if profile else None)

        # Rank topic priorities deterministically
        priorities = await AdaptiveEngineService(self.session).calculate_topic_priorities(student_id=student_id)

        # Build candidate tasks (45-min study / 30-min practice / 20-min revision)
        candidate_tasks: list[dict] = []
        for idx, p in enumerate(priorities[:20]):
            tid = uuid.UUID(p["topic_id"])
            sid = uuid.UUID(p["subject_id"])
            mat = (
                await self.session.execute(
                    select(StudyMaterial)
                    .where(
                        StudyMaterial.topic_id == tid,
                        StudyMaterial.publication_status == MaterialPublicationStatus.PUBLISHED.value,
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()

            candidate_tasks.append(
                {
                    "task_type": "LEARN_TOPIC" if mat else "PRACTICE_QUESTIONS",
                    "title": f"Study: {p['topic_title']}" if mat else f"Practice: {p['topic_title']}",
                    "description": f"Priority {p['priority_level']} ({p['priority_score']}). Subject: {p['subject_name']}.",
                    "subject_id": sid,
                    "topic_id": tid,
                    "resource_type": "STUDY_MATERIAL" if mat else "ADAPTIVE_PRACTICE",
                    "resource_id": str(mat.id) if mat else str(tid),
                    "priority": p["priority_level"],
                    "estimated_duration_minutes": 45 if mat else 30,
                }
            )
            if idx % 3 == 2:
                candidate_tasks.append(
                    {
                        "task_type": "REVISE_TOPIC",
                        "title": f"Spaced Revision: {p['topic_title']}",
                        "description": "Consolidate key definitions and formulas.",
                        "subject_id": sid,
                        "topic_id": tid,
                        "resource_type": "REVISION",
                        "resource_id": str(tid),
                        "priority": PriorityLevel.HIGH.value,
                        "estimated_duration_minutes": 20,
                    }
                )

        if not candidate_tasks:
            candidate_tasks.append(
                {
                    "task_type": "DIAGNOSTIC_ASSESSMENT",
                    "title": "Complete Baseline Diagnostic Practice",
                    "description": "Gather initial topic mastery evidence across TNPSC subjects.",
                    "subject_id": None,
                    "topic_id": None,
                    "resource_type": "ADAPTIVE_PRACTICE",
                    "resource_id": "diagnostic",
                    "priority": PriorityLevel.HIGH.value,
                    "estimated_duration_minutes": min(30, daily_cap),
                }
            )

        # Deterministic slot allocation obeying hard constraints
        available_study_minutes = 0
        scheduled_study_minutes = 0
        scheduled_tasks: list[StudyPlanTask] = []
        unscheduled: list[dict] = []

        cursor_day = starts_at
        day_windows: list[tuple[date, int]] = []
        while cursor_day <= ends_at:
            if cursor_day.weekday() not in rest_days:
                day_windows.append((cursor_day, daily_cap))
                available_study_minutes += daily_cap
            cursor_day += timedelta(days=1)

        day_idx = 0
        day_used_minutes = 0
        day_cursor_time = time(9, 0)

        for cand in candidate_tasks:
            dur = cand["estimated_duration_minutes"]
            placed = False
            while day_idx < len(day_windows):
                d_date, d_cap = day_windows[day_idx]
                if day_used_minutes + dur <= d_cap:
                    start_local = datetime.combine(d_date, day_cursor_time, tzinfo=tz) + timedelta(minutes=day_used_minutes)
                    end_local = start_local + timedelta(minutes=dur)
                    scheduled_tasks.append(
                        StudyPlanTask(
                            study_plan_version_id=uuid.uuid4(),  # replaced below
                            student_id=student_id,
                            task_type=cand["task_type"],
                            title=cand["title"][:250],
                            description=cand["description"],
                            subject_id=cand["subject_id"],
                            topic_id=cand["topic_id"],
                            resource_type=cand["resource_type"],
                            resource_id=cand["resource_id"],
                            priority=cand["priority"],
                            estimated_duration_minutes=dur,
                            scheduled_start=start_local.astimezone(timezone.utc),
                            scheduled_end=end_local.astimezone(timezone.utc),
                            status=StudyTaskStatus.PENDING.value,
                        )
                    )
                    day_used_minutes += dur + 10  # 10 min break buffer, prevents overlap
                    scheduled_study_minutes += dur
                    placed = True
                    break
                day_idx += 1
                day_used_minutes = 0
            if not placed:
                unscheduled.append({"title": cand["title"], "estimated_duration_minutes": dur, "priority": cand["priority"]})

        capacity_warning = None
        if unscheduled:
            capacity_warning = (
                f"Available study capacity ({available_study_minutes} mins) cannot accommodate "
                f"{len(unscheduled)} lower-priority topic tasks within {starts_at.isoformat()} to {ends_at.isoformat()}. "
                "Consider extending your target date or increasing daily availability."
            )

        plan = StudyPlan(
            student_id=student_id,
            exam_category_id=exam_id,
            syllabus_version_id=syllabus_version_id,
            plan_type=plan_type,
            title=data.get("title") or f"{plan_type.title()} TNPSC Study Plan ({starts_at.isoformat()})",
            status=StudyPlanStatus.PENDING_APPROVAL.value,
            starts_at=starts_at,
            ends_at=ends_at,
        )
        self.session.add(plan)
        await self.session.flush()

        ver = StudyPlanVersion(
            study_plan_id=plan.id,
            version_number=1,
            generation_method="DETERMINISTIC",
            generation_configuration={"daily_capacity_minutes": daily_cap, "rest_days": sorted(rest_days)},
            algorithm_version="scheduler_v1",
            available_study_minutes=available_study_minutes,
            scheduled_study_minutes=scheduled_study_minutes,
            unscheduled_requirements=unscheduled,
            capacity_warning=capacity_warning,
            strategy_summary=f"Prioritized {len(scheduled_tasks)} deterministic tasks across {len(day_windows)} study days.",
            approval_status=PlanApprovalStatus.PROPOSED.value,
        )
        self.session.add(ver)
        await self.session.flush()

        for t in scheduled_tasks:
            t.study_plan_version_id = ver.id
            self.session.add(t)

        # Auto-approve if explicitly requested in onboarding, otherwise keep PENDING_APPROVAL
        if data.get("auto_approve"):
            ver.approval_status = PlanApprovalStatus.APPROVED.value
            ver.approved_at = datetime.now(timezone.utc)
            plan.status = StudyPlanStatus.ACTIVE.value
            plan.active_version_id = ver.id

        await self.session.commit()
        return await self.get_plan(student_id=student_id, plan_id=plan.id)

    async def approve_plan(self, *, student_id: uuid.UUID, plan_id: uuid.UUID) -> dict:
        plan = await self._load_plan(student_id=student_id, plan_id=plan_id)
        latest_ver = (
            await self.session.execute(
                select(StudyPlanVersion)
                .where(StudyPlanVersion.study_plan_id == plan.id)
                .order_by(StudyPlanVersion.version_number.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if latest_ver is None:
            raise NotFoundError("Study plan version not found.")

        now = datetime.now(timezone.utc)
        if plan.active_version_id and plan.active_version_id != latest_ver.id:
            prev_ver = (
                await self.session.execute(
                    select(StudyPlanVersion).where(StudyPlanVersion.id == plan.active_version_id)
                )
            ).scalar_one_or_none()
            if prev_ver:
                prev_ver.approval_status = PlanApprovalStatus.SUPERSEDED.value

        latest_ver.approval_status = PlanApprovalStatus.APPROVED.value
        latest_ver.approved_at = now
        plan.active_version_id = latest_ver.id
        plan.status = StudyPlanStatus.ACTIVE.value

        # Approve any pending adjustments
        adjs = (
            await self.session.execute(
                select(StudyPlanAdjustment).where(
                    StudyPlanAdjustment.study_plan_id == plan.id,
                    StudyPlanAdjustment.approval_status == PlanApprovalStatus.PROPOSED.value,
                )
            )
        ).scalars().all()
        for a in adjs:
            a.approval_status = PlanApprovalStatus.APPROVED.value
            a.approved_at = now

        await self.session.commit()
        return await self.get_plan(student_id=student_id, plan_id=plan.id)

    async def pause_plan(self, *, student_id: uuid.UUID, plan_id: uuid.UUID) -> dict:
        plan = await self._load_plan(student_id=student_id, plan_id=plan_id)
        plan.status = StudyPlanStatus.PAUSED.value
        await self.session.commit()
        return await self.get_plan(student_id=student_id, plan_id=plan.id)

    async def resume_plan(self, *, student_id: uuid.UUID, plan_id: uuid.UUID) -> dict:
        plan = await self._load_plan(student_id=student_id, plan_id=plan_id)
        plan.status = StudyPlanStatus.ACTIVE.value
        await self.session.commit()
        return await self.get_plan(student_id=student_id, plan_id=plan.id)

    async def list_plans(self, *, student_id: uuid.UUID) -> list[dict]:
        plans = (
            await self.session.execute(
                select(StudyPlan)
                .where(StudyPlan.student_id == student_id)
                .order_by(StudyPlan.created_at.desc())
            )
        ).scalars().all()
        return [
            {
                "id": str(p.id),
                "title": p.title,
                "plan_type": p.plan_type,
                "status": p.status,
                "starts_at": p.starts_at.isoformat(),
                "ends_at": p.ends_at.isoformat(),
                "active_version_id": str(p.active_version_id) if p.active_version_id else None,
            }
            for p in plans
        ]

    async def get_active_plan(self, *, student_id: uuid.UUID) -> dict | None:
        plan = (
            await self.session.execute(
                select(StudyPlan)
                .where(StudyPlan.student_id == student_id, StudyPlan.status == StudyPlanStatus.ACTIVE.value)
                .order_by(StudyPlan.updated_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if plan is None:
            return None
        return await self.get_plan(student_id=student_id, plan_id=plan.id)

    async def get_plan(self, *, student_id: uuid.UUID, plan_id: uuid.UUID) -> dict:
        plan = await self._load_plan(student_id=student_id, plan_id=plan_id)
        ver_id = plan.active_version_id
        if ver_id is None:
            latest = (
                await self.session.execute(
                    select(StudyPlanVersion)
                    .where(StudyPlanVersion.study_plan_id == plan.id)
                    .order_by(StudyPlanVersion.version_number.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            ver = latest
        else:
            ver = (
                await self.session.execute(
                    select(StudyPlanVersion).where(StudyPlanVersion.id == ver_id)
                )
            ).scalar_one_or_none()

        tasks = []
        if ver:
            t_rows = (
                await self.session.execute(
                    select(StudyPlanTask)
                    .where(StudyPlanTask.study_plan_version_id == ver.id)
                    .order_by(StudyPlanTask.scheduled_start.asc())
                )
            ).scalars().all()
            tasks = [self._serialize_task(t) for t in t_rows]

        return {
            "id": str(plan.id),
            "title": plan.title,
            "plan_type": plan.plan_type,
            "status": plan.status,
            "starts_at": plan.starts_at.isoformat(),
            "ends_at": plan.ends_at.isoformat(),
            "active_version": {
                "id": str(ver.id),
                "version_number": ver.version_number,
                "approval_status": ver.approval_status,
                "available_study_minutes": ver.available_study_minutes,
                "scheduled_study_minutes": ver.scheduled_study_minutes,
                "unscheduled_requirements": ver.unscheduled_requirements or [],
                "capacity_warning": ver.capacity_warning,
                "strategy_summary": ver.strategy_summary,
                "algorithm_version": ver.algorithm_version,
            } if ver else None,
            "tasks": tasks,
        }

    async def get_plan_versions(self, *, student_id: uuid.UUID, plan_id: uuid.UUID) -> list[dict]:
        await self._load_plan(student_id=student_id, plan_id=plan_id)
        vers = (
            await self.session.execute(
                select(StudyPlanVersion)
                .where(StudyPlanVersion.study_plan_id == plan_id)
                .order_by(StudyPlanVersion.version_number.desc())
            )
        ).scalars().all()
        return [
            {
                "id": str(v.id),
                "version_number": v.version_number,
                "generation_method": v.generation_method,
                "approval_status": v.approval_status,
                "available_study_minutes": v.available_study_minutes,
                "scheduled_study_minutes": v.scheduled_study_minutes,
                "capacity_warning": v.capacity_warning,
                "created_at": v.created_at.isoformat(),
            }
            for v in vers
        ]

    # ------------------------------------------------------------------
    # Tasks, Daily & Weekly Views, Calendar & Replanning
    # ------------------------------------------------------------------
    async def get_today_tasks(self, *, student_id: uuid.UUID) -> dict:
        today_ist = datetime.now(IST_TZ).date()
        start_utc = datetime.combine(today_ist, time.min, tzinfo=IST_TZ).astimezone(timezone.utc)
        end_utc = datetime.combine(today_ist, time.max, tzinfo=IST_TZ).astimezone(timezone.utc)
        tasks = await self._tasks_in_window(student_id=student_id, start_utc=start_utc, end_utc=end_utc)
        sched_mins = sum(t.estimated_duration_minutes for t in tasks)
        done_mins = sum(t.actual_duration_minutes or t.estimated_duration_minutes for t in tasks if t.status == StudyTaskStatus.COMPLETED.value)
        done_cnt = sum(1 for t in tasks if t.status == StudyTaskStatus.COMPLETED.value)
        return {
            "date": today_ist.isoformat(),
            "timezone": "Asia/Kolkata",
            "scheduled_minutes": sched_mins,
            "completed_minutes": done_mins,
            "total_tasks": len(tasks),
            "completed_tasks": done_cnt,
            "completion_percentage": round((done_cnt / len(tasks)) * 100.0, 2) if tasks else 0.0,
            "tasks": [self._serialize_task(t) for t in tasks],
        }

    async def get_week_tasks(self, *, student_id: uuid.UUID) -> dict:
        today_ist = datetime.now(IST_TZ).date()
        week_start = today_ist - timedelta(days=today_ist.weekday())
        week_end = week_start + timedelta(days=6)
        start_utc = datetime.combine(week_start, time.min, tzinfo=IST_TZ).astimezone(timezone.utc)
        end_utc = datetime.combine(week_end, time.max, tzinfo=IST_TZ).astimezone(timezone.utc)
        tasks = await self._tasks_in_window(student_id=student_id, start_utc=start_utc, end_utc=end_utc)
        return {
            "week_start": week_start.isoformat(),
            "week_end": week_end.isoformat(),
            "timezone": "Asia/Kolkata",
            "total_tasks": len(tasks),
            "completed_tasks": sum(1 for t in tasks if t.status == StudyTaskStatus.COMPLETED.value),
            "tasks": [self._serialize_task(t) for t in tasks],
        }

    async def start_task(self, *, student_id: uuid.UUID, task_id: uuid.UUID) -> dict:
        task = await self._load_task(student_id=student_id, task_id=task_id)
        if task.status in {StudyTaskStatus.COMPLETED.value, StudyTaskStatus.CANCELLED.value}:
            raise ValidationError("Cannot start a completed or cancelled task.")
        task.status = StudyTaskStatus.IN_PROGRESS.value
        await self.session.commit()
        return self._serialize_task(task)

    async def complete_task(
        self,
        *,
        student_id: uuid.UUID,
        task_id: uuid.UUID,
        actual_duration_minutes: int | None = None,
        completion_reference: str | None = None,
    ) -> dict:
        task = await self._load_task(student_id=student_id, task_id=task_id)
        if task.task_type == "MOCK_TEST":
            # Formal mock test tasks require an actual submitted ExamAttempt
            submitted_cnt = (
                await self.session.execute(
                    select(func.count(ExamAttempt.id)).where(
                        ExamAttempt.student_id == student_id,
                        ExamAttempt.status.in_([AttemptStatus.SUBMITTED.value, AttemptStatus.EVALUATED.value]),
                    )
                )
            ).scalar_one()
            if not submitted_cnt and not completion_reference:
                raise ValidationError("Mock test tasks require a valid submitted examination attempt.")

        task.status = StudyTaskStatus.COMPLETED.value
        task.completed_at = datetime.now(timezone.utc)
        task.actual_duration_minutes = actual_duration_minutes or task.estimated_duration_minutes
        if completion_reference:
            task.completion_reference = completion_reference
        await self.session.commit()
        return self._serialize_task(task)

    async def skip_task(self, *, student_id: uuid.UUID, task_id: uuid.UUID) -> dict:
        task = await self._load_task(student_id=student_id, task_id=task_id)
        if task.status == StudyTaskStatus.COMPLETED.value:
            raise ValidationError("Completed task history cannot be overwritten.")
        task.status = StudyTaskStatus.SKIPPED.value
        await self.session.commit()
        return self._serialize_task(task)

    async def reschedule_task(
        self,
        *,
        student_id: uuid.UUID,
        task_id: uuid.UUID,
        new_start: datetime,
        new_end: datetime,
    ) -> dict:
        task = await self._load_task(student_id=student_id, task_id=task_id)
        if task.is_locked:
            raise ValidationError("Locked tasks cannot be rescheduled.")
        if task.status == StudyTaskStatus.COMPLETED.value:
            raise ValidationError("Completed tasks cannot be rescheduled.")
        if new_end <= new_start:
            raise ValidationError("scheduled_end must be after scheduled_start.")

        profile = (
            await self.session.execute(
                select(StudentLearningProfile).where(StudentLearningProfile.student_id == student_id)
            )
        ).scalar_one_or_none()
        local_date = new_start.astimezone(IST_TZ).date()
        if profile and profile.rest_days and local_date.weekday() in set(profile.rest_days):
            raise ValidationError("Cannot schedule mandatory study tasks on a protected rest day.")
        if profile and profile.target_exam_date and local_date > profile.target_exam_date:
            raise ValidationError("Cannot schedule preparation tasks after the target examination date.")

        # Overlap check
        overlapping = (
            await self.session.execute(
                select(StudyPlanTask).where(
                    StudyPlanTask.student_id == student_id,
                    StudyPlanTask.id != task.id,
                    StudyPlanTask.study_plan_version_id == task.study_plan_version_id,
                    StudyPlanTask.status != StudyTaskStatus.CANCELLED.value,
                    StudyPlanTask.scheduled_start < new_end,
                    StudyPlanTask.scheduled_end > new_start,
                )
            )
        ).scalar_one_or_none()
        if overlapping is not None:
            raise ConflictError("Task time slot overlaps with an existing scheduled activity.")

        task.scheduled_start = new_start
        task.scheduled_end = new_end
        task.estimated_duration_minutes = int((new_end - new_start).total_seconds() // 60)
        await self.session.commit()
        return self._serialize_task(task)

    async def replan_study_plan(self, *, student_id: uuid.UUID, plan_id: uuid.UUID, reason: str) -> dict:
        plan = await self._load_plan(student_id=student_id, plan_id=plan_id)
        if not plan.active_version_id:
            raise ValidationError("No active plan version to replan.")

        prev_ver = (
            await self.session.execute(
                select(StudyPlanVersion).where(StudyPlanVersion.id == plan.active_version_id)
            )
        ).scalar_one_or_none()
        if prev_ver is None:
            raise NotFoundError("Active version not found.")

        old_tasks = (
            await self.session.execute(
                select(StudyPlanTask)
                .where(StudyPlanTask.study_plan_version_id == prev_ver.id)
                .order_by(StudyPlanTask.scheduled_start.asc())
            )
        ).scalars().all()

        new_ver = StudyPlanVersion(
            study_plan_id=plan.id,
            version_number=prev_ver.version_number + 1,
            parent_version_id=prev_ver.id,
            generation_method="DYNAMIC_REPLAN",
            generation_configuration=prev_ver.generation_configuration,
            algorithm_version="scheduler_v1",
            available_study_minutes=prev_ver.available_study_minutes,
            scheduled_study_minutes=prev_ver.scheduled_study_minutes,
            strategy_summary=f"Proposed recovery replan: {reason}",
            approval_status=PlanApprovalStatus.PROPOSED.value,
        )
        self.session.add(new_ver)
        await self.session.flush()

        now = datetime.now(timezone.utc)
        tomorrow_start = datetime.combine(datetime.now(IST_TZ).date() + timedelta(days=1), time(9, 0), tzinfo=IST_TZ).astimezone(timezone.utc)
        shift_offset = timedelta(0)

        for t in old_tasks:
            # Preserve completed & locked tasks untouched in time; defer overdue pending tasks gently
            if t.status == StudyTaskStatus.COMPLETED.value or t.is_locked or t.scheduled_start >= now:
                s_start, s_end = t.scheduled_start, t.scheduled_end
                new_status = t.status
            else:
                s_start = tomorrow_start + shift_offset
                s_end = s_start + timedelta(minutes=t.estimated_duration_minutes)
                shift_offset += timedelta(minutes=t.estimated_duration_minutes + 15)
                new_status = StudyTaskStatus.PENDING.value

            self.session.add(
                StudyPlanTask(
                    study_plan_version_id=new_ver.id,
                    student_id=student_id,
                    task_type=t.task_type,
                    title=t.title,
                    description=t.description,
                    subject_id=t.subject_id,
                    topic_id=t.topic_id,
                    resource_type=t.resource_type,
                    resource_id=t.resource_id,
                    priority=t.priority,
                    estimated_duration_minutes=t.estimated_duration_minutes,
                    scheduled_start=s_start,
                    scheduled_end=s_end,
                    actual_duration_minutes=t.actual_duration_minutes,
                    is_locked=t.is_locked,
                    is_custom=t.is_custom,
                    status=new_status,
                    completed_at=t.completed_at,
                )
            )

        adj = StudyPlanAdjustment(
            study_plan_id=plan.id,
            previous_version_id=prev_ver.id,
            proposed_version_id=new_ver.id,
            adjustment_reason=reason,
            supporting_evidence={"preserved_completed": sum(1 for t in old_tasks if t.status == StudyTaskStatus.COMPLETED.value)},
            approval_status=PlanApprovalStatus.PROPOSED.value,
        )
        self.session.add(adj)
        await self.session.commit()
        return {
            "adjustment_id": str(adj.id),
            "study_plan_id": str(plan.id),
            "proposed_version_id": str(new_ver.id),
            "version_number": new_ver.version_number,
            "approval_status": adj.approval_status,
            "adjustment_reason": reason,
        }

    async def get_calendar_events(self, *, student_id: uuid.UUID, start_date: date | None, end_date: date | None) -> list[dict]:
        s_date = start_date or (datetime.now(IST_TZ).date() - timedelta(days=7))
        e_date = end_date or (s_date + timedelta(days=30))
        start_utc = datetime.combine(s_date, time.min, tzinfo=IST_TZ).astimezone(timezone.utc)
        end_utc = datetime.combine(e_date, time.max, tzinfo=IST_TZ).astimezone(timezone.utc)
        tasks = await self._tasks_in_window(student_id=student_id, start_utc=start_utc, end_utc=end_utc)
        return [self._serialize_task(t) for t in tasks]

    async def create_custom_event(self, *, student_id: uuid.UUID, data: dict) -> dict:
        plan = await self.get_active_plan(student_id=student_id)
        if not plan or not plan.get("active_version"):
            plan = await self.generate_study_plan(student_id=student_id, data={"auto_approve": True, "plan_type": "WEEKLY"})
        ver_id = uuid.UUID(plan["active_version"]["id"])
        s_start = data["scheduled_start"]
        s_end = data["scheduled_end"]
        if s_end <= s_start:
            raise ValidationError("scheduled_end must be after scheduled_start.")

        task = StudyPlanTask(
            study_plan_version_id=ver_id,
            student_id=student_id,
            task_type=data.get("task_type", "CUSTOM_STUDY"),
            title=data["title"][:250],
            description=data.get("description"),
            priority=data.get("priority", PriorityLevel.MEDIUM.value),
            estimated_duration_minutes=int((s_end - s_start).total_seconds() // 60),
            scheduled_start=s_start,
            scheduled_end=s_end,
            is_locked=bool(data.get("is_locked", False)),
            is_custom=True,
            status=StudyTaskStatus.PENDING.value,
        )
        self.session.add(task)
        await self.session.commit()
        await self.session.refresh(task)
        return self._serialize_task(task)

    async def export_ics(self, *, student_id: uuid.UUID) -> str:
        events = await self.get_calendar_events(student_id=student_id, start_date=None, end_date=None)
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//TNPSC AI Academy//Study Planner//EN",
        ]
        for ev in events:
            dt_s = datetime.fromisoformat(ev["scheduled_start"]).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            dt_e = datetime.fromisoformat(ev["scheduled_end"]).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            lines.extend([
                "BEGIN:VEVENT",
                f"UID:{ev['id']}@tnpsc-ai-academy",
                f"DTSTART:{dt_s}",
                f"DTEND:{dt_e}",
                f"SUMMARY:{ev['title']}",
                f"STATUS:{ev['status']}",
                "END:VEVENT",
            ])
        lines.append("END:VCALENDAR")
        return "\r\n".join(lines) + "\r\n"

    async def _tasks_in_window(self, *, student_id: uuid.UUID, start_utc: datetime, end_utc: datetime) -> list[StudyPlanTask]:
        active_ver_ids = (
            await self.session.execute(
                select(StudyPlan.active_version_id).where(
                    StudyPlan.student_id == student_id,
                    StudyPlan.status == StudyPlanStatus.ACTIVE.value,
                    StudyPlan.active_version_id.isnot(None),
                )
            )
        ).scalars().all()
        if not active_ver_ids:
            return []
        return (
            await self.session.execute(
                select(StudyPlanTask)
                .where(
                    StudyPlanTask.student_id == student_id,
                    StudyPlanTask.study_plan_version_id.in_(active_ver_ids),
                    StudyPlanTask.scheduled_start >= start_utc,
                    StudyPlanTask.scheduled_start <= end_utc,
                )
                .order_by(StudyPlanTask.scheduled_start.asc())
            )
        ).scalars().all()

    async def _load_plan(self, *, student_id: uuid.UUID, plan_id: uuid.UUID) -> StudyPlan:
        plan = (
            await self.session.execute(
                select(StudyPlan).where(StudyPlan.id == plan_id, StudyPlan.student_id == student_id)
            )
        ).scalar_one_or_none()
        if plan is None:
            raise NotFoundError("Study plan not found.")
        return plan

    async def _load_task(self, *, student_id: uuid.UUID, task_id: uuid.UUID) -> StudyPlanTask:
        task = (
            await self.session.execute(
                select(StudyPlanTask).where(
                    StudyPlanTask.id == task_id, StudyPlanTask.student_id == student_id
                )
            )
        ).scalar_one_or_none()
        if task is None:
            raise NotFoundError("Study plan task not found.")
        return task

    @staticmethod
    def _serialize_task(t: StudyPlanTask) -> dict:
        return {
            "id": str(t.id),
            "study_plan_version_id": str(t.study_plan_version_id),
            "task_type": t.task_type,
            "title": t.title,
            "description": t.description,
            "subject_id": str(t.subject_id) if t.subject_id else None,
            "topic_id": str(t.topic_id) if t.topic_id else None,
            "resource_type": t.resource_type,
            "resource_id": t.resource_id,
            "priority": t.priority,
            "estimated_duration_minutes": t.estimated_duration_minutes,
            "actual_duration_minutes": t.actual_duration_minutes,
            "scheduled_start": t.scheduled_start.isoformat(),
            "scheduled_end": t.scheduled_end.isoformat(),
            "is_locked": t.is_locked,
            "is_custom": t.is_custom,
            "status": t.status,
            "completed_at": t.completed_at.isoformat() if t.completed_at else None,
        }
