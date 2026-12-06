"""Phase 10: Consolidated Enterprise Admin Executive Dashboard, Roles, Results, AI & Settings Service."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.audit_log import AuditLog
from app.models.current_affairs import CurrentAffairsArticle
from app.models.exam_attempt import AttemptStatus, ExamAttempt, ExamResult
from app.models.knowledge import AIUsageLog, SourceDocument
from app.models.learning import StudyMaterial
from app.models.mock_exam import TestTemplate
from app.models.pyq import PreviousYearPaper
from app.models.question_bank import QuestionBank
from app.models.rbac import ROLE_PERMISSION_MAP, Role, RoleName
from app.models.syllabus import ExamCategory, SyllabusVersion
from app.models.user import AccountStatus, User
from app.services.health_service import HealthService


class AdminPortalService:
    """Consolidated enterprise administration telemetry, governance & settings."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    async def get_executive_dashboard(self) -> dict:
        # User metrics
        total_users = (await self.session.execute(select(func.count(User.id)))).scalar_one() or 0
        pending_users = (
            await self.session.execute(
                select(func.count(User.id)).where(User.account_status == AccountStatus.PENDING_APPROVAL.value)
            )
        ).scalar_one() or 0
        approved_users = (
            await self.session.execute(
                select(func.count(User.id)).where(User.account_status == AccountStatus.APPROVED.value)
            )
        ).scalar_one() or 0
        suspended_users = (
            await self.session.execute(
                select(func.count(User.id)).where(User.account_status == AccountStatus.SUSPENDED.value)
            )
        ).scalar_one() or 0

        # Education metrics
        exam_cats = (await self.session.execute(select(func.count(ExamCategory.id)))).scalar_one() or 0
        pub_syllabi = (
            await self.session.execute(
                select(func.count(SyllabusVersion.id)).where(SyllabusVersion.status == "PUBLISHED")
            )
        ).scalar_one() or 0
        pub_materials = (
            await self.session.execute(
                select(func.count(StudyMaterial.id)).where(StudyMaterial.publication_status == "PUBLISHED")
            )
        ).scalar_one() or 0
        pyq_papers = (await self.session.execute(select(func.count(PreviousYearPaper.id)))).scalar_one() or 0
        verified_questions = (
            await self.session.execute(
                select(func.count(QuestionBank.id)).where(QuestionBank.publication_status == "PUBLISHED")
            )
        ).scalar_one() or 0
        ca_published = (
            await self.session.execute(
                select(func.count(CurrentAffairsArticle.id)).where(CurrentAffairsArticle.publication_status == "PUBLISHED")
            )
        ).scalar_one() or 0
        docs_count = (await self.session.execute(select(func.count(SourceDocument.id)))).scalar_one() or 0

        # Examination metrics
        pub_tests = (
            await self.session.execute(
                select(func.count(TestTemplate.id)).where(TestTemplate.status == "PUBLISHED")
            )
        ).scalar_one() or 0
        total_attempts = (await self.session.execute(select(func.count(ExamAttempt.id)))).scalar_one() or 0
        submitted_attempts = (
            await self.session.execute(
                select(func.count(ExamAttempt.id)).where(
                    ExamAttempt.status.in_([AttemptStatus.SUBMITTED.value, AttemptStatus.EVALUATED.value])
                )
            )
        ).scalar_one() or 0
        published_results = (
            await self.session.execute(
                select(func.count(ExamResult.id)).where(ExamResult.published_at.isnot(None))
            )
        ).scalar_one() or 0

        # AI metrics
        ai_requests = (await self.session.execute(select(func.count(AIUsageLog.id)))).scalar_one() or 0
        ai_input_tokens = (
            await self.session.execute(select(func.coalesce(func.sum(AIUsageLog.input_tokens), 0)))
        ).scalar_one() or 0
        ai_output_tokens = (
            await self.session.execute(select(func.coalesce(func.sum(AIUsageLog.output_tokens), 0)))
        ).scalar_one() or 0

        # Operational health
        readiness = await HealthService().get_readiness()

        return {
            "users": {
                "total": total_users,
                "pending_approvals": pending_users,
                "approved": approved_users,
                "suspended": suspended_users,
            },
            "education": {
                "examination_categories": exam_cats,
                "published_syllabus_versions": pub_syllabi,
                "published_study_materials": pub_materials,
                "previous_year_papers": pyq_papers,
                "verified_questions": verified_questions,
                "published_current_affairs": ca_published,
                "source_documents": docs_count,
            },
            "examinations": {
                "published_mock_tests": pub_tests,
                "total_attempts": total_attempts,
                "submitted_attempts": submitted_attempts,
                "published_results": published_results,
            },
            "ai": {
                "total_requests": ai_requests,
                "input_tokens": int(ai_input_tokens),
                "output_tokens": int(ai_output_tokens),
                "gemini_configured": self.settings.is_gemini_configured,
                "active_model": self.settings.GEMINI_MODEL,
                "reasoning_model": self.settings.GEMINI_REASONING_MODEL,
            },
            "operations": {
                "status": readiness.status,
                "app_version": self.settings.APP_VERSION,
                "environment": self.settings.APP_ENV,
                "dependencies": {k: v.model_dump() for k, v in readiness.dependencies.items()},
                "checked_at": datetime.now(timezone.utc).isoformat(),
            },
        }

    async def get_roles_and_permissions(self) -> list[dict]:
        db_roles = (await self.session.execute(select(Role))).scalars().all()
        by_name = {r.name: r for r in db_roles}
        out = []
        for rn, (desc, perms) in ROLE_PERMISSION_MAP.items():
            db_r = by_name.get(rn.value)
            out.append(
                {
                    "id": str(db_r.id) if db_r else rn.value,
                    "role_name": rn.value,
                    "description": desc,
                    "permissions": [p.value for p in perms],
                }
            )
        return out

    async def list_audit_logs(self, *, limit: int = 100) -> list[dict]:
        rows = (
            await self.session.execute(
                select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
            )
        ).scalars().all()
        return [
            {
                "id": str(a.id),
                "actor_user_id": str(a.actor_user_id) if a.actor_user_id else None,
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "sanitized_metadata": a.sanitized_metadata,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ]
