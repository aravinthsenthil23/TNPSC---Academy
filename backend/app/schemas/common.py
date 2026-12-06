"""Shared API envelope, pagination, and health schemas."""

from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """Consistent success envelope."""

    success: bool = True
    data: T
    message: str | None = None


class PaginatedData(BaseModel, Generic[T]):
    """Paginated collection payload."""

    items: list[T]
    total: int
    limit: int
    offset: int


class DependencyStatus(BaseModel):
    """Health status for an individual infrastructure dependency."""

    status: str
    detail: str


class HealthResponse(BaseModel):
    """Liveness endpoint response."""

    status: str = "healthy"
    service: str
    version: str
    environment: str
    timestamp: datetime


class ReadinessResponse(BaseModel):
    """Readiness endpoint response reporting dependency checks."""

    status: str
    service: str
    version: str
    dependencies: dict[str, DependencyStatus] = Field(default_factory=dict)
    timestamp: datetime
