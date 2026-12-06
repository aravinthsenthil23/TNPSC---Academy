"""Tests for liveness and readiness probe endpoints."""

from unittest.mock import AsyncMock, patch

from httpx import AsyncClient
import pytest

from app.schemas.common import DependencyStatus


@pytest.mark.asyncio
async def test_health_endpoint_returns_healthy(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["service"] == "TNPSC AI Academy"
    assert "X-Request-ID" in response.headers


@pytest.mark.asyncio
async def test_readiness_endpoint_reports_ready_when_dependencies_up(client: AsyncClient) -> None:
    with (
        patch(
            "app.services.health_service.check_database_connection",
            new=AsyncMock(return_value=(True, "ok (pgvector enabled)")),
        ),
        patch(
            "app.services.health_service.HealthService._check_redis",
            new=AsyncMock(return_value=DependencyStatus(status="up", detail="ok")),
        ),
        patch(
            "app.services.health_service.HealthService._check_minio",
            new=AsyncMock(return_value=DependencyStatus(status="up", detail="ok")),
        ),
    ):
        response = await client.get("/api/v1/ready")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["dependencies"]["database"]["status"] == "up"
    assert body["dependencies"]["redis"]["status"] == "up"


@pytest.mark.asyncio
async def test_readiness_endpoint_returns_503_when_database_down(client: AsyncClient) -> None:
    with (
        patch(
            "app.services.health_service.check_database_connection",
            new=AsyncMock(return_value=(False, "connection refused")),
        ),
        patch(
            "app.services.health_service.HealthService._check_redis",
            new=AsyncMock(return_value=DependencyStatus(status="up", detail="ok")),
        ),
        patch(
            "app.services.health_service.HealthService._check_minio",
            new=AsyncMock(return_value=DependencyStatus(status="down", detail="offline")),
        ),
    ):
        response = await client.get("/api/v1/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["dependencies"]["database"]["status"] == "down"
