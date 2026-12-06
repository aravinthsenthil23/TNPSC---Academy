"""Administrator Student Intelligence, Cohort, Content & Data Quality Analytics Endpoints (Phase 7)."""

import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_permissions, require_roles
from app.core.exceptions import NotFoundError
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.rbac import PermissionKey, Role, RoleName, UserRoleAssignment
from app.models.user import AccountStatus, User
from app.services.analytics_report_service import AnalyticsReportService
from app.services.analytics_service import AnalyticsService

router = APIRouter(
    prefix="/admin/analytics",
    tags=["Admin Analytics"],
    dependencies=[
        Depends(require_roles(RoleName.SUPER_ADMIN, RoleName.ADMIN)),
        Depends(require_permissions(PermissionKey.VIEW_REPORTS)),
    ],
)


@router.get("/dashboard")
async def get_admin_analytics_dashboard(session: AsyncSession = Depends(get_db)) -> dict:
    return await AnalyticsService(session).get_admin_analytics_dashboard()


@router.get("/students")
async def list_admin_analytics_students(
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
) -> list[dict]:
    stu_role = (
        await session.execute(select(Role).where(Role.name == RoleName.STUDENT.value))
    ).scalar_one_or_none()
    if not stu_role:
        return []
    students = (
        await session.execute(
            select(User)
            .join(UserRoleAssignment, User.id == UserRoleAssignment.user_id)
            .where(
                UserRoleAssignment.role_id == stu_role.id,
                User.account_status == AccountStatus.APPROVED.value,
            )
            .order_by(User.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    svc = AnalyticsService(session)
    out = []
    for st in students:
        perf = await svc.get_examination_performance(student_id=st.id)
        out.append(
            {
                "student_id": str(st.id),
                "application_reference": st.application_reference,
                "full_name": st.full_name,
                "tests_completed": perf["total_completed_tests"],
                "average_score": perf["average_score"],
                "overall_accuracy": perf["overall_accuracy"],
            }
        )
    return out


@router.get("/students/{student_id}")
async def get_admin_student_profile(
    student_id: uuid.UUID,
    admin: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    st = (await session.execute(select(User).where(User.id == student_id))).scalar_one_or_none()
    if st is None:
        raise NotFoundError("Student not found.")
    session.add(
        AuditLog(
            actor_user_id=admin.id,
            action="ADMIN_VIEWED_STUDENT_ANALYTICS_PROFILE",
            resource_type="user",
            resource_id=str(student_id),
        )
    )
    await session.commit()
    return await AnalyticsService(session).get_student_dashboard(user=st)


@router.get("/cohorts")
async def get_admin_cohorts(session: AsyncSession = Depends(get_db)) -> list[dict]:
    return await AnalyticsService(session).get_admin_cohorts()


@router.get("/content-effectiveness")
async def get_admin_content_effectiveness(session: AsyncSession = Depends(get_db)) -> list[dict]:
    return await AnalyticsService(session).get_content_effectiveness()


@router.get("/question-quality")
async def get_admin_question_quality(session: AsyncSession = Depends(get_db)) -> list[dict]:
    return await AnalyticsService(session).get_question_quality()


@router.get("/data-quality")
async def get_admin_data_quality(session: AsyncSession = Depends(get_db)) -> dict:
    return await AnalyticsService(session).get_data_quality_report()


@router.post("/recalculate")
async def admin_recalculate_analytics(
    student_id: uuid.UUID | None = Query(default=None),
    admin: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    svc = AnalyticsService(session)
    if student_id:
        res = await svc.recalculate_subject_and_topic_mastery(student_id=student_id)
        await svc.recompute_daily_activity_and_streak(student_id=student_id)
        await session.commit()
        return {"recalculated_students": 1, **res}

    stu_role = (
        await session.execute(select(Role).where(Role.name == RoleName.STUDENT.value))
    ).scalar_one_or_none()
    count = 0
    if stu_role:
        ids = (
            await session.execute(
                select(User.id)
                .join(UserRoleAssignment, User.id == UserRoleAssignment.user_id)
                .where(UserRoleAssignment.role_id == stu_role.id)
            )
        ).scalars().all()
        for sid in ids:
            await svc.recalculate_subject_and_topic_mastery(student_id=sid)
            await svc.recompute_daily_activity_and_streak(student_id=sid)
            count += 1
        await session.commit()
    return {"recalculated_students": count}


@router.post("/reports/generate")
async def admin_generate_analytics_report(
    admin: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    rec, content = await AnalyticsReportService(session).generate_admin_report(actor_id=admin.id)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="tnpsc-admin-analytics-{rec.id}.xlsx"'},
    )
