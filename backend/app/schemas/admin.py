"""Administrative dashboard, user management, approval, and audit schemas."""

from datetime import datetime
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.user import PreferredLanguage
from app.schemas.auth import UserRead
from app.schemas.user import ActiveSessionRead


class ApprovalActionRequest(BaseModel):
    """Optional note on approval."""

    note: str | None = Field(default=None, max_length=500)


class RejectionActionRequest(BaseModel):
    """Mandatory rejection reason when rejecting a registration."""

    reason: str = Field(min_length=5, max_length=500)


class SuspendActionRequest(BaseModel):
    """Mandatory reason when suspending an account."""

    reason: str = Field(min_length=5, max_length=500)


class BulkApproveRequest(BaseModel):
    """Bulk approval payload."""

    user_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)


class BulkApproveResult(BaseModel):
    """Outcome summary for bulk approval."""

    approved_ids: list[uuid.UUID]
    skipped_ids: list[uuid.UUID]


class AdminUserUpdateRequest(BaseModel):
    """Permitted admin updates on a user account."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    district: str | None = Field(default=None, max_length=100)
    target_examination_id: uuid.UUID | None = None
    preferred_language: PreferredLanguage | None = None
    roles: list[str] | None = None


class ApprovalHistoryRead(BaseModel):
    """Status transition history item."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    previous_status: str
    new_status: str
    action_by: uuid.UUID | None = None
    reason: str | None = None
    created_at: datetime


class AuditLogRead(BaseModel):
    """Audit trail entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    action: str
    resource_type: str
    resource_id: str
    sanitized_metadata: dict[str, Any] | None = None
    created_at: datetime


class AdminUserDetailResponse(BaseModel):
    """Comprehensive admin user detail view."""

    user: UserRead
    approval_history: list[ApprovalHistoryRead]
    active_sessions: list[ActiveSessionRead]


class TrendPoint(BaseModel):
    """Time-series registration count point."""

    label: str
    registrations: int


class DistributionPoint(BaseModel):
    """Breakdown count point for status/exam/language charts."""

    name: str
    value: int


class AdminDashboardMetrics(BaseModel):
    """Real database-driven KPIs and chart series for Admin Overview."""

    total_registered_users: int
    pending_approvals: int
    approved_students: int
    rejected_registrations: int
    suspended_users: int
    active_sessions: int
    todays_registrations: int
    daily_registration_trends: list[TrendPoint]
    weekly_registration_trends: list[TrendPoint]
    monthly_registration_trends: list[TrendPoint]
    status_distribution: list[DistributionPoint]
    exam_preference_distribution: list[DistributionPoint]
    language_preference_distribution: list[DistributionPoint]
