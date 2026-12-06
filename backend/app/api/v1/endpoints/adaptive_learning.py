"""Phase 8 Student REST API Endpoints: Profile, Goals, Study Plans, Calendar, Adaptive Practice & Revision."""

from datetime import date, datetime
import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_permissions
from app.db.session import get_db
from app.models.rbac import PermissionKey
from app.services.adaptive_engine_service import AdaptiveEngineService
from app.services.adaptive_practice_service import AdaptivePracticeService
from app.services.learning_profile_service import LearningProfileService
from app.services.spaced_repetition_service import SpacedRepetitionService
from app.services.study_planner_service import StudyPlannerService

router = APIRouter(tags=["Phase 8 - Adaptive Learning & Study Planner"])


# ------------------------------------------------------------------
# Request Schemas
# ------------------------------------------------------------------
class ProfileUpsertRequest(BaseModel):
    target_exam_id: uuid.UUID | None = None
    syllabus_version_id: uuid.UUID | None = None
    target_exam_date: date | None = None
    exam_date_source: str | None = None
    preparation_start_date: date | None = None
    preparation_level: str = "BEGINNER"
    preferred_language: str = "en"
    preferred_explanation_style: str = "STRUCTURED"
    learning_preferences: dict | None = None
    daily_available_minutes: int = 120
    weekly_available_minutes: int = 720
    max_daily_workload_minutes: int = 240
    preferred_sessions: list[str] | None = None
    rest_days: list[int] = Field(default_factory=list)
    notification_preferences: dict | None = None
    personalization_enabled: bool = True
    diagnostic_completed: bool = False
    timezone: str = "Asia/Kolkata"


class AvailabilitySlotItem(BaseModel):
    day_of_week: int
    start_time: str
    end_time: str
    is_available: bool = True
    is_rest_day: bool = False
    timezone: str = "Asia/Kolkata"


class AvailabilityPutRequest(BaseModel):
    slots: list[AvailabilitySlotItem]


class GoalCreateRequest(BaseModel):
    goal_type: str
    title: str
    exam_category_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    target_value: float = 100.0
    starts_at: date | None = None
    target_date: date | None = None
    priority: int = 1
    completion_criteria: str | None = None


class GoalUpdateRequest(BaseModel):
    title: str | None = None
    target_value: float | None = None
    target_date: date | None = None
    priority: int | None = None
    completion_criteria: str | None = None
    status: str | None = None


class StudyPlanGenerateRequest(BaseModel):
    plan_type: str = "WEEKLY"
    title: str | None = None
    exam_category_id: uuid.UUID | None = None
    syllabus_version_id: uuid.UUID | None = None
    starts_at: date | None = None
    ends_at: date | None = None
    duration_days: int | None = None
    daily_available_minutes: int | None = None
    auto_approve: bool = False


class ReplanRequest(BaseModel):
    reason: str = "Missed task recovery and capacity rebalance"


class TaskCompleteRequest(BaseModel):
    actual_duration_minutes: int | None = None
    completion_reference: str | None = None


class TaskRescheduleRequest(BaseModel):
    scheduled_start: datetime
    scheduled_end: datetime


class CustomCalendarEventRequest(BaseModel):
    title: str
    description: str | None = None
    task_type: str = "CUSTOM_STUDY"
    priority: str = "MEDIUM"
    scheduled_start: datetime
    scheduled_end: datetime
    is_locked: bool = False


class AdaptivePracticeStartRequest(BaseModel):
    exam_category_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    topic_id: uuid.UUID | None = None
    question_count: int = 10
    preferred_language: str = "en"
    initial_difficulty: str | None = None
    min_questions_before_shift: int = 2


class AdaptivePracticeAnswerRequest(BaseModel):
    question_version_id: uuid.UUID
    selected_options: list[str]
    time_spent_seconds: int = 0


class RevisionSessionStartRequest(BaseModel):
    session_type: str = "DAILY_DUE"
    limit: int = 20


class RevisionReviewRequest(BaseModel):
    recall_rating: str
    revision_session_id: uuid.UUID | None = None
    idempotency_key: str | None = None


class RevisionScheduleCreateRequest(BaseModel):
    resource_type: str
    resource_id: str
    title: str
    topic_id: uuid.UUID | None = None
    due_immediately: bool = False


# ------------------------------------------------------------------
# Learning Profile & Availability
# ------------------------------------------------------------------
@router.get("/learning/profile")
async def get_learning_profile(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await LearningProfileService(session).get_profile(student_id=ctx.user.id)


@router.post("/learning/profile", status_code=201)
@router.patch("/learning/profile")
async def upsert_learning_profile(
    payload: ProfileUpsertRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await LearningProfileService(session).upsert_profile(
        student_id=ctx.user.id, data=payload.model_dump()
    )


@router.get("/learning/availability")
async def get_study_availability(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await LearningProfileService(session).get_availability(student_id=ctx.user.id)


@router.put("/learning/availability")
async def put_study_availability(
    payload: AvailabilityPutRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await LearningProfileService(session).put_availability(
        student_id=ctx.user.id, slots=[s.model_dump() for s in payload.slots]
    )


# ------------------------------------------------------------------
# Learning Goals
# ------------------------------------------------------------------
@router.get("/learning/goals")
async def list_learning_goals(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await LearningProfileService(session).list_goals(student_id=ctx.user.id)


@router.post("/learning/goals", status_code=201)
async def create_learning_goal(
    payload: GoalCreateRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await LearningProfileService(session).create_goal(
        student_id=ctx.user.id, data=payload.model_dump()
    )


@router.patch("/learning/goals/{goal_id}")
async def update_learning_goal(
    goal_id: uuid.UUID,
    payload: GoalUpdateRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await LearningProfileService(session).update_goal(
        student_id=ctx.user.id, goal_id=goal_id, data=payload.model_dump(exclude_unset=True)
    )


@router.delete("/learning/goals/{goal_id}")
async def delete_learning_goal(
    goal_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    await LearningProfileService(session).delete_goal(student_id=ctx.user.id, goal_id=goal_id)
    return {"deleted": True}


# ------------------------------------------------------------------
# Study Plans & Tasks (static routes ordered before {plan_id})
# ------------------------------------------------------------------
@router.get("/study-plans")
async def list_study_plans(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).list_plans(student_id=ctx.user.id)


@router.get("/study-plans/active")
async def get_active_study_plan(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).get_active_plan(student_id=ctx.user.id)


@router.post("/study-plans/generate", status_code=201)
async def generate_study_plan(
    payload: StudyPlanGenerateRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).generate_study_plan(
        student_id=ctx.user.id, data=payload.model_dump()
    )


@router.get("/study-plans/tasks/today")
async def get_today_tasks(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).get_today_tasks(student_id=ctx.user.id)


@router.get("/study-plans/tasks/week")
async def get_week_tasks(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).get_week_tasks(student_id=ctx.user.id)


@router.get("/study-plans/tasks/{task_id}")
async def get_study_task(
    task_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    svc = StudyPlannerService(session)
    task = await svc._load_task(student_id=ctx.user.id, task_id=task_id)
    return svc._serialize_task(task)


@router.post("/study-plans/tasks/{task_id}/start")
async def start_study_task(
    task_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).start_task(student_id=ctx.user.id, task_id=task_id)


@router.post("/study-plans/tasks/{task_id}/complete")
async def complete_study_task(
    task_id: uuid.UUID,
    payload: TaskCompleteRequest | None = None,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).complete_task(
        student_id=ctx.user.id,
        task_id=task_id,
        actual_duration_minutes=payload.actual_duration_minutes if payload else None,
        completion_reference=payload.completion_reference if payload else None,
    )


@router.post("/study-plans/tasks/{task_id}/skip")
async def skip_study_task(
    task_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).skip_task(student_id=ctx.user.id, task_id=task_id)


@router.post("/study-plans/tasks/{task_id}/reschedule")
async def reschedule_study_task(
    task_id: uuid.UUID,
    payload: TaskRescheduleRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).reschedule_task(
        student_id=ctx.user.id,
        task_id=task_id,
        new_start=payload.scheduled_start,
        new_end=payload.scheduled_end,
    )


@router.get("/study-plans/{plan_id}")
async def get_study_plan(
    plan_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).get_plan(student_id=ctx.user.id, plan_id=plan_id)


@router.get("/study-plans/{plan_id}/versions")
async def get_study_plan_versions(
    plan_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).get_plan_versions(student_id=ctx.user.id, plan_id=plan_id)


@router.post("/study-plans/{plan_id}/approve")
async def approve_study_plan(
    plan_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).approve_plan(student_id=ctx.user.id, plan_id=plan_id)


@router.post("/study-plans/{plan_id}/pause")
async def pause_study_plan(
    plan_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).pause_plan(student_id=ctx.user.id, plan_id=plan_id)


@router.post("/study-plans/{plan_id}/resume")
async def resume_study_plan(
    plan_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).resume_plan(student_id=ctx.user.id, plan_id=plan_id)


@router.post("/study-plans/{plan_id}/replan")
async def replan_study_plan(
    plan_id: uuid.UUID,
    payload: ReplanRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).replan_study_plan(
        student_id=ctx.user.id, plan_id=plan_id, reason=payload.reason
    )


# ------------------------------------------------------------------
# Study Calendar & ICS Export
# ------------------------------------------------------------------
@router.get("/study-calendar")
async def get_study_calendar(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).get_calendar_events(
        student_id=ctx.user.id, start_date=start_date, end_date=end_date
    )


@router.post("/study-calendar/events", status_code=201)
async def create_calendar_event(
    payload: CustomCalendarEventRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).create_custom_event(
        student_id=ctx.user.id, data=payload.model_dump()
    )


@router.patch("/study-calendar/events/{event_id}")
async def update_calendar_event(
    event_id: uuid.UUID,
    payload: TaskRescheduleRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).reschedule_task(
        student_id=ctx.user.id,
        task_id=event_id,
        new_start=payload.scheduled_start,
        new_end=payload.scheduled_end,
    )


@router.delete("/study-calendar/events/{event_id}")
async def delete_calendar_event(
    event_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await StudyPlannerService(session).skip_task(student_id=ctx.user.id, task_id=event_id)


@router.get("/study-calendar/export")
async def export_study_calendar_ics(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    ics_body = await StudyPlannerService(session).export_ics(student_id=ctx.user.id)
    return Response(
        content=ics_body,
        media_type="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="tnpsc_study_calendar.ics"'},
    )


# ------------------------------------------------------------------
# Adaptive Learning Intelligence
# ------------------------------------------------------------------
@router.get("/adaptive-learning/next-action")
async def get_next_best_action(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveEngineService(session).get_next_best_action(student_id=ctx.user.id)


@router.get("/adaptive-learning/priorities")
async def get_topic_priorities(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveEngineService(session).calculate_topic_priorities(student_id=ctx.user.id)


@router.get("/adaptive-learning/knowledge-gaps")
async def get_knowledge_gaps(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveEngineService(session).identify_knowledge_gaps(student_id=ctx.user.id)


@router.get("/adaptive-learning/decision-history")
async def get_decision_history(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptiveEngineService(session).list_decision_history(student_id=ctx.user.id)


# ------------------------------------------------------------------
# Adaptive Practice
# ------------------------------------------------------------------
@router.post("/adaptive-practice/start", status_code=201)
async def start_adaptive_practice(
    payload: AdaptivePracticeStartRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptivePracticeService(session).start_session(
        student_id=ctx.user.id, data=payload.model_dump()
    )


@router.get("/adaptive-practice/{session_id}")
async def get_adaptive_practice_session(
    session_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptivePracticeService(session).get_session(
        student_id=ctx.user.id, session_id=session_id
    )


@router.get("/adaptive-practice/{session_id}/next-question")
async def get_adaptive_next_question(
    session_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptivePracticeService(session).get_next_question(
        student_id=ctx.user.id, session_id=session_id
    )


@router.post("/adaptive-practice/{session_id}/answer")
async def submit_adaptive_answer(
    session_id: uuid.UUID,
    payload: AdaptivePracticeAnswerRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptivePracticeService(session).submit_answer(
        student_id=ctx.user.id,
        session_id=session_id,
        question_version_id=payload.question_version_id,
        selected_options=payload.selected_options,
        time_spent_seconds=payload.time_spent_seconds,
    )


@router.post("/adaptive-practice/{session_id}/complete")
async def complete_adaptive_practice(
    session_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptivePracticeService(session).complete_session(
        student_id=ctx.user.id, session_id=session_id
    )


@router.get("/adaptive-practice/{session_id}/results")
async def get_adaptive_practice_results(
    session_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await AdaptivePracticeService(session).get_results(
        student_id=ctx.user.id, session_id=session_id
    )


# ------------------------------------------------------------------
# Spaced Repetition & Revision Engine
# ------------------------------------------------------------------
@router.get("/revision/dashboard")
async def get_revision_dashboard(
    daily_limit: int = Query(default=25, ge=1, le=100),
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await SpacedRepetitionService(session).get_revision_dashboard(
        student_id=ctx.user.id, daily_limit=daily_limit
    )


@router.get("/revision/due")
async def get_revision_due(
    daily_limit: int = Query(default=25, ge=1, le=100),
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    dash = await SpacedRepetitionService(session).get_revision_dashboard(
        student_id=ctx.user.id, daily_limit=daily_limit
    )
    return dash["due_today"]


@router.get("/revision/upcoming")
async def get_revision_upcoming(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    dash = await SpacedRepetitionService(session).get_revision_dashboard(student_id=ctx.user.id)
    return dash["upcoming"]


@router.get("/revision/overdue")
async def get_revision_overdue(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    dash = await SpacedRepetitionService(session).get_revision_dashboard(student_id=ctx.user.id)
    return dash["overdue"]


@router.post("/revision/schedule", status_code=201)
async def create_revision_schedule(
    payload: RevisionScheduleCreateRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    sched = await SpacedRepetitionService(session).schedule_resource(
        student_id=ctx.user.id,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        title=payload.title,
        topic_id=payload.topic_id,
        due_immediately=payload.due_immediately,
    )
    return SpacedRepetitionService._serialize(sched)


@router.post("/revision/sessions/start", status_code=201)
async def start_revision_session(
    payload: RevisionSessionStartRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await SpacedRepetitionService(session).start_revision_session(
        student_id=ctx.user.id, session_type=payload.session_type, limit=payload.limit
    )


@router.get("/revision/sessions/{session_id}")
async def get_revision_session(
    session_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await SpacedRepetitionService(session).get_revision_session(
        student_id=ctx.user.id, session_id=session_id
    )


@router.get("/revision/history")
async def get_revision_history(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await SpacedRepetitionService(session).get_history(student_id=ctx.user.id)


@router.post("/revision/{schedule_id}/review")
async def record_revision_review(
    schedule_id: uuid.UUID,
    payload: RevisionReviewRequest,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await SpacedRepetitionService(session).record_review(
        student_id=ctx.user.id,
        schedule_id=schedule_id,
        recall_rating=payload.recall_rating,
        revision_session_id=payload.revision_session_id,
        idempotency_key=payload.idempotency_key,
    )


@router.post("/revision/{schedule_id}/pause")
async def pause_revision_schedule(
    schedule_id: uuid.UUID,
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
    session: AsyncSession = Depends(get_db),
):
    return await SpacedRepetitionService(session).pause_schedule(
        student_id=ctx.user.id, schedule_id=schedule_id
    )
