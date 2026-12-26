"""Tests for centralized exception handling and request-ID structured logging."""

from httpx import AsyncClient
import pytest


@pytest.mark.asyncio
async def test_validation_error_returns_structured_envelope(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={"full_name": "A", "email": "not-an-email", "password": "123"},
        headers={"X-Request-ID": "req-validation-test"},
    )
    assert response.status_code == 422
    assert response.headers["X-Request-ID"] == "req-validation-test"
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["request_id"] == "req-validation-test"
    assert isinstance(body["error"]["details"], list)


@pytest.mark.asyncio
async def test_unauthenticated_request_returns_structured_401(client: AsyncClient) -> None:
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "UNAUTHORIZED"
