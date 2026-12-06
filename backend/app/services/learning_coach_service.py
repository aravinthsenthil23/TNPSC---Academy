"""Phase 8G: Gemini Personal Learning Coach (with Typed Tools & Deterministic Fallback) & Admin Config."""

from datetime import datetime, timezone
import uuid

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.models.adaptive_learning import (
    AdaptiveLearningConfiguration,
    AdaptivePracticeSession,
    RevisionSchedule,
    RevisionStatus,
    StudentKnowledgeGap,
    StudentLearningProfile,
    StudyPlan,
    StudyPlanStatus,
    StudyPlanTask,
    StudyPlanTemplate,
    StudyTaskStatus,
)
from app.models.analytics import AnalyticsJob, TopicMastery
from app.models.exam_attempt import AttemptStatus, ExamAttempt
from app.models.knowledge import AIUsageLog
from app.models.student_learning import FlashcardReview
from app.services.adaptive_engine_service import AdaptiveEngineService, DEFAULT_PRIORITY_WEIGHTS
from app.services.ai_service import AIService
from app.services.learning_profile_service import LearningProfileService
from app.services.spaced_repetition_service import SpacedRepetitionService
from app.services.study_planner_service import StudyPlannerService


class CoachRecommendationItem(BaseModel):
    activity: str
    topic: str | None = None
    estimated_duration_minutes: int = 30
    rationale: str


class StructuredCoachOutput(BaseModel):
    student_goal: str
    preparation_summary: str
    priority_topics: list[str] = Field(default_factory=list)
    recommended_activities: list[CoachRecommendationItem] = Field(default_factory=list)
    revision_suggestions: list[str] = Field(default_factory=list)
    evidence_limitations: str
    rationale: str


class LearningCoachService:
    """Personalized AI Learning Coach grounded in typed deterministic backend tools."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _check_active_exam(self, *, student_id: uuid.UUID) -> None:
        active = (
            await self.session.execute(
                select(ExamAttempt.id)
                .where(
                    ExamAttempt.student_id == student_id,
                    ExamAttempt.status == AttemptStatus.IN_PROGRESS.value,
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if active is not None:
            raise ForbiddenError("AI Learning Coach is unavailable while a formal mock examination is in progress.")

    async def gather_typed_context(self, *, student_id: uuid.UUID) -> dict:
        """Typed backend tool aggregator (strictly scoped to student_id, no PII sent to Gemini)."""
        profile_res = await LearningProfileService(self.session).get_profile(student_id=student_id)
        today_tasks = await StudyPlannerService(self.session).get_today_tasks(student_id=student_id)
        week_tasks = await StudyPlannerService(self.session).get_week_tasks(student_id=student_id)
        priorities = await AdaptiveEngineService(self.session).calculate_topic_priorities(student_id=student_id)
        next_action = await AdaptiveEngineService(self.session).get_next_best_action(student_id=student_id)
        rev_dash = await SpacedRepetitionService(self.session).get_revision_dashboard(student_id=student_id, daily_limit=10)

        p = profile_res.get("profile") or {}
        return {
            "learning_profile": {
                "target_exam_name": p.get("target_exam_name"),
                "preparation_level": p.get("preparation_level", "BEGINNER"),
                "daily_available_minutes": p.get("daily_available_minutes", 120),
                "remaining_calendar_days": p.get("remaining_calendar_days"),
                "exam_date_source": p.get("exam_date_source", "OPEN_ENDED"),
                "preferred_language": p.get("preferred_language", "en"),
            },
            "today_summary": {
                "total_tasks": today_tasks["total_tasks"],
                "completed_tasks": today_tasks["completed_tasks"],
                "scheduled_minutes": today_tasks["scheduled_minutes"],
            },
            "week_summary": {
                "total_tasks": week_tasks["total_tasks"],
                "completed_tasks": week_tasks["completed_tasks"],
            },
            "top_priorities": [
                {
                    "topic_title": pr["topic_title"],
                    "subject_name": pr["subject_name"],
                    "priority_level": pr["priority_level"],
                    "priority_score": pr["priority_score"],
                }
                for pr in priorities[:5]
            ],
            "revision_queue": {
                "due_today_count": rev_dash["due_today_count"],
                "overdue_count": rev_dash["overdue_count"],
            },
            "next_best_action": next_action,
        }

    async def coach(self, *, student_id: uuid.UUID, query: str, language: str = "en") -> dict:
        await self._check_active_exam(student_id=student_id)
        ctx = await self.gather_typed_context(student_id=student_id)

        ai = AIService(self.session)
        used_model = "deterministic-fallback"
        gemini_available = False

        if ai.settings.is_gemini_configured:
            try:
                structured = await ai.generate_structured(
                    untrusted_document_text=f"STUDENT_QUERY: {query[:1000]}\nLANGUAGE: {language}\nCONTEXT: {ctx}",
                    task_instruction=(
                        "Provide structured TNPSC study coaching strictly grounded in CONTEXT. "
                        "Do not invent scores, exam dates, or resource IDs. Acknowledge evidence limitations honestly."
                    ),
                    response_schema=StructuredCoachOutput,
                    operation_type="LEARNING_COACH",
                )
                used_model = ai.settings.GEMINI_MODEL
                gemini_available = True
                return {
                    "model_used": used_model,
                    "gemini_available": gemini_available,
                    "guidance": structured.model_dump(),
                    "typed_context": ctx,
                }
            except Exception:
                pass

        # Deterministic educational fallback when Gemini is unavailable
        lp = ctx["learning_profile"]
        nba = ctx["next_best_action"]
        top_names = [t["topic_title"] for t in ctx["top_priorities"]]
        fallback = StructuredCoachOutput(
            student_goal=f"{lp.get('target_exam_name') or 'TNPSC Preparation'} ({lp.get('preparation_level')})",
            preparation_summary=(
                f"You have {ctx['today_summary']['completed_tasks']}/{ctx['today_summary']['total_tasks']} tasks completed today "
                f"and {ctx['revision_queue']['overdue_count']} overdue + {ctx['revision_queue']['due_today_count']} due revisions."
            ),
            priority_topics=top_names,
            recommended_activities=[
                CoachRecommendationItem(
                    activity=nba["title"],
                    topic=top_names[0] if top_names else None,
                    estimated_duration_minutes=nba["estimated_duration_minutes"],
                    rationale=nba["reason"],
                )
            ],
            revision_suggestions=[
                f"Clear {ctx['revision_queue']['due_today_count'] + ctx['revision_queue']['overdue_count']} scheduled spaced-repetition items before starting new topics."
            ],
            evidence_limitations=(
                "Generated deterministically from your recorded learning profile, mastery, and revision data. "
                "Live Gemini coaching is currently unavailable or bypassed."
            ),
            rationale="Prioritizes due revisions, unresolved mistakes, and highest-ranked syllabus topics.",
        )
        return {
            "model_used": used_model,
            "gemini_available": gemini_available,
            "guidance": fallback.model_dump(),
            "typed_context": ctx,
        }

    async def preview_study_plan(self, *, student_id: uuid.UUID, data: dict) -> dict:
        await self._check_active_exam(student_id=student_id)
        # Generate as PENDING_APPROVAL so student explicitly previews & approves
        payload = {**data, "auto_approve": False}
        return await StudyPlannerService(self.session).generate_study_plan(student_id=student_id, data=payload)

    async def preview_replanning(self, *, student_id: uuid.UUID, plan_id: uuid.UUID, reason: str) -> dict:
        await self._check_active_exam(student_id=student_id)
        return await StudyPlannerService(self.session).replan_study_plan(
            student_id=student_id, plan_id=plan_id, reason=reason
        )


class AdaptiveAdminService:
    """Administrator adaptive learning configuration, templates, jobs & aggregate metrics."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_dashboard(self) -> dict:
        profiles = (await self.session.execute(select(func.count(StudentLearningProfile.id)))).scalar_one() or 0
        active_plans = (
            await self.session.execute(
                select(func.count(StudyPlan.id)).where(StudyPlan.status == StudyPlanStatus.ACTIVE.value)
            )
        ).scalar_one() or 0
        total_tasks = (await self.session.execute(select(func.count(StudyPlanTask.id)))).scalar_one() or 0
        completed_tasks = (
            await self.session.execute(
                select(func.count(StudyPlanTask.id)).where(StudyPlanTask.status == StudyTaskStatus.COMPLETED.value)
            )
        ).scalar_one() or 0
        overdue_revisions = (
            await self.session.execute(
                select(func.count(RevisionSchedule.id)).where(
                    RevisionSchedule.next_review_at < datetime.now(timezone.utc),
                    RevisionSchedule.status != RevisionStatus.PAUSED.value,
                )
            )
        ).scalar_one() or 0
        insufficient_evidence = (
            await self.session.execute(
                select(func.count(StudentKnowledgeGap.id)).where(
                    StudentKnowledgeGap.gap_type == "INSUFFICIENT_EVIDENCE"
                )
            )
        ).scalar_one() or 0
        adaptive_sessions = (
            await self.session.execute(select(func.count(AdaptivePracticeSession.id)))
        ).scalar_one() or 0
        flashcard_reviews = (await self.session.execute(select(func.count(FlashcardReview.id)))).scalar_one() or 0
        coach_calls = (
            await self.session.execute(
                select(func.count(AIUsageLog.id)).where(AIUsageLog.operation_type == "LEARNING_COACH")
            )
        ).scalar_one() or 0

        return {
            "students_with_profiles": profiles,
            "active_study_plans": active_plans,
            "total_scheduled_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "average_plan_completion_rate": round((completed_tasks / total_tasks) * 100.0, 2) if total_tasks else 0.0,
            "overdue_revision_items": overdue_revisions,
            "insufficient_evidence_gaps": insufficient_evidence,
            "adaptive_practice_sessions": adaptive_sessions,
            "flashcard_reviews": flashcard_reviews,
            "ai_coaching_requests": coach_calls,
        }

    async def list_configurations(self) -> list[dict]:
        rows = (
            await self.session.execute(
                select(AdaptiveLearningConfiguration).order_by(
                    AdaptiveLearningConfiguration.configuration_type.asc(),
                    AdaptiveLearningConfiguration.version_number.desc(),
                )
            )
        ).scalars().all()
        if not rows:
            return [
                {
                    "id": "default-priority-weights",
                    "configuration_type": "PRIORITY_WEIGHTS",
                    "configuration_values": DEFAULT_PRIORITY_WEIGHTS,
                    "version_number": 1,
                    "is_active": True,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
            ]
        return [
            {
                "id": str(r.id),
                "configuration_type": r.configuration_type,
                "configuration_values": r.configuration_values,
                "version_number": r.version_number,
                "is_active": r.is_active,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]

    async def create_configuration(
        self, *, admin_id: uuid.UUID, configuration_type: str, configuration_values: dict
    ) -> dict:
        if configuration_type == "PRIORITY_WEIGHTS":
            total = sum(float(v) for v in configuration_values.values())
            if abs(total - 100.0) > 0.01:
                raise ValidationError(f"Priority weights must sum to 100% (got {total}%).")

        latest_ver = (
            await self.session.execute(
                select(func.coalesce(func.max(AdaptiveLearningConfiguration.version_number), 0)).where(
                    AdaptiveLearningConfiguration.configuration_type == configuration_type
                )
            )
        ).scalar_one()
        row = AdaptiveLearningConfiguration(
            configuration_type=configuration_type,
            configuration_values=configuration_values,
            version_number=int(latest_ver) + 1,
            is_active=False,
            created_by=admin_id,
        )
        self.session.add(row)
        await self.session.commit()
        await self.session.refresh(row)
        return {
            "id": str(row.id),
            "configuration_type": row.configuration_type,
            "configuration_values": row.configuration_values,
            "version_number": row.version_number,
            "is_active": row.is_active,
            "created_at": row.created_at.isoformat(),
        }

    async def activate_configuration(self, *, configuration_id: uuid.UUID) -> dict:
        row = (
            await self.session.execute(
                select(AdaptiveLearningConfiguration).where(AdaptiveLearningConfiguration.id == configuration_id)
            )
        ).scalar_one_or_none()
        if row is None:
            raise NotFoundError("Configuration not found.")
        others = (
            await self.session.execute(
                select(AdaptiveLearningConfiguration).where(
                    AdaptiveLearningConfiguration.configuration_type == row.configuration_type
                )
            )
        ).scalars().all()
        for o in others:
            o.is_active = o.id == row.id
        await self.session.commit()
        return {
            "id": str(row.id),
            "configuration_type": row.configuration_type,
            "version_number": row.version_number,
            "is_active": row.is_active,
        }

    async def list_templates(self) -> list[dict]:
        rows = (
            await self.session.execute(
                select(StudyPlanTemplate).order_by(StudyPlanTemplate.created_at.desc())
            )
        ).scalars().all()
        return [
            {
                "id": str(t.id),
                "title": t.title,
                "title_ta": t.title_ta,
                "description": t.description,
                "exam_category_id": str(t.exam_category_id) if t.exam_category_id else None,
                "recommended_duration_days": t.recommended_duration_days,
                "configuration": t.configuration,
                "version_number": t.version_number,
                "publication_status": t.publication_status,
            }
            for t in rows
        ]

    async def create_template(self, *, admin_id: uuid.UUID, data: dict) -> dict:
        row = StudyPlanTemplate(
            title=data["title"],
            title_ta=data.get("title_ta"),
            description=data.get("description"),
            exam_category_id=data.get("exam_category_id"),
            syllabus_version_id=data.get("syllabus_version_id"),
            recommended_duration_days=int(data.get("recommended_duration_days", 30)),
            configuration=data.get("configuration") or {},
            publication_status=data.get("publication_status", "PUBLISHED"),
            created_by=admin_id,
        )
        self.session.add(row)
        await self.session.commit()
        await self.session.refresh(row)
        return {
            "id": str(row.id),
            "title": row.title,
            "recommended_duration_days": row.recommended_duration_days,
            "publication_status": row.publication_status,
        }

    async def update_template(self, *, template_id: uuid.UUID, data: dict) -> dict:
        row = (
            await self.session.execute(
                select(StudyPlanTemplate).where(StudyPlanTemplate.id == template_id)
            )
        ).scalar_one_or_none()
        if row is None:
            raise NotFoundError("Study plan template not found.")
        for f in ("title", "title_ta", "description", "recommended_duration_days", "configuration", "publication_status"):
            if f in data and data[f] is not None:
                setattr(row, f, data[f])
        row.version_number += 1
        await self.session.commit()
        return {
            "id": str(row.id),
            "title": row.title,
            "version_number": row.version_number,
            "publication_status": row.publication_status,
        }

    async def list_jobs(self) -> list[dict]:
        rows = (
            await self.session.execute(
                select(AnalyticsJob).order_by(AnalyticsJob.created_at.desc()).limit(50)
            )
        ).scalars().all()
        return [
            {
                "id": str(j.id),
                "job_type": j.job_type,
                "status": j.status,
                "summary": j.summary,
                "created_at": j.created_at.isoformat(),
            }
            for j in rows
        ]
