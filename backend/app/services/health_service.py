"""Infrastructure readiness checks for PostgreSQL, Redis, MinIO, and Gemini configuration."""

import asyncio
from datetime import datetime, timezone

from redis.asyncio import Redis

from app.core.config import get_settings
from app.db.session import check_database_connection
from app.schemas.common import DependencyStatus, HealthResponse, ReadinessResponse
from app.services.storage_service import StorageService


class HealthService:
    """Service responsible for liveness and dependency readiness probes."""

    def __init__(self, storage_service: StorageService | None = None) -> None:
        self.settings = get_settings()
        self.storage_service = storage_service or StorageService()

    def get_liveness(self) -> HealthResponse:
        """Return lightweight liveness payload."""
        return HealthResponse(
            status="healthy",
            service=self.settings.APP_NAME,
            version=self.settings.APP_VERSION,
            environment=self.settings.APP_ENV,
            timestamp=datetime.now(timezone.utc),
        )

    async def _check_redis(self) -> DependencyStatus:
        client = Redis.from_url(self.settings.effective_redis_url, socket_connect_timeout=2)
        try:
            pong = await client.ping()
            return DependencyStatus(
                status="up" if pong else "degraded",
                detail="ok" if pong else "ping returned false",
            )
        except Exception as exc:
            return DependencyStatus(status="down", detail=str(exc))
        finally:
            await client.aclose()

    async def _check_minio(self) -> DependencyStatus:
        ok, detail = await asyncio.to_thread(self.storage_service.check_health)
        return DependencyStatus(status="up" if ok else "down", detail=detail)

    async def get_readiness(self) -> ReadinessResponse:
        """Check all critical and optional infrastructure dependencies."""
        db_ok, db_detail = await check_database_connection()
        redis_status, minio_status = await asyncio.gather(
            self._check_redis(),
            self._check_minio(),
        )

        dependencies: dict[str, DependencyStatus] = {
            "database": DependencyStatus(status="up" if db_ok else "down", detail=db_detail),
            "redis": redis_status,
            "storage": minio_status,
            "ai_gateway": DependencyStatus(
                status="configured" if self.settings.is_gemini_configured else "not_configured",
                detail=f"model={self.settings.GEMINI_MODEL}",
            ),
        }

        core_ready = db_ok and redis_status.status == "up"
        return ReadinessResponse(
            status="ready" if core_ready else "degraded",
            service=self.settings.APP_NAME,
            version=self.settings.APP_VERSION,
            dependencies=dependencies,
            timestamp=datetime.now(timezone.utc),
        )
