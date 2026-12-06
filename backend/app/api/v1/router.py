"""API v1 router aggregator."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    adaptive_learning,
    admin,
    admin_adaptive_learning,
    admin_ai,
    admin_analytics,
    admin_knowledge,
    admin_learning,
    admin_mock_tests,
    admin_syllabus,
    analytics,
    auth,
    copilot,
    current_affairs,
    examinations,
    exams,
    health,
    knowledge,
    learning,
    mock_tests,
    notifications,
    student,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(examinations.router)
api_router.include_router(exams.router)
api_router.include_router(knowledge.router)
api_router.include_router(learning.router)
api_router.include_router(student.router)
api_router.include_router(admin.router)
api_router.include_router(admin_syllabus.router)
api_router.include_router(admin_knowledge.router)
api_router.include_router(admin_learning.router)
api_router.include_router(mock_tests.router)
api_router.include_router(admin_mock_tests.router)
api_router.include_router(copilot.router)
api_router.include_router(admin_ai.router)
api_router.include_router(analytics.router)
api_router.include_router(admin_analytics.router)
api_router.include_router(adaptive_learning.router)
api_router.include_router(admin_adaptive_learning.router)
api_router.include_router(current_affairs.router)
api_router.include_router(notifications.router)
