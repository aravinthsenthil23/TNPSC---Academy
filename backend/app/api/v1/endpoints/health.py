"""Liveness and readiness health probe endpoints."""

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.schemas.common import HealthResponse, ReadinessResponse
from app.services.health_service import HealthService

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def health_check() -> HealthResponse:
    """Return process liveness status."""
    return HealthService().get_liveness()


@router.get("/ready", response_model=ReadinessResponse)
async def readiness_check() -> JSONResponse:
    """Verify PostgreSQL, pgvector, Redis, and MinIO readiness."""
    report = await HealthService().get_readiness()
    http_status = (
        status.HTTP_200_OK if report.status == "ready" else status.HTTP_503_SERVICE_UNAVAILABLE
    )
    return JSONResponse(status_code=http_status, content=report.model_dump(mode="json"))
