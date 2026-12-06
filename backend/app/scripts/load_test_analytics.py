"""Controlled concurrency benchmark for Phase 7 Student Analytics Dashboard (100 concurrent users)."""

import asyncio
import json
import statistics
import time
import uuid

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.security import hash_password
from app.core.seed import ensure_rbac_and_examinations
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.user import AccountStatus, User


async def run_scenario(concurrency: int) -> dict:
    base_url = make_url(get_settings().DATABASE_URL)
    temp_db_name = f"tnpsc_p7_load_{uuid.uuid4().hex[:8]}"
    admin_url = base_url.set(database="postgres")
    load_url = base_url.set(database=temp_db_name)

    admin_engine = create_async_engine(admin_url, isolation_level="AUTOCOMMIT", echo=False)
    async with admin_engine.connect() as conn:
        await conn.execute(text(f'CREATE DATABASE "{temp_db_name}"'))

    engine = create_async_engine(load_url, echo=False, pool_size=20, max_overflow=30, pool_timeout=60)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as s:
            yield s

    app.dependency_overrides[get_db] = override_get_db

    try:
        async with session_factory() as s:
            await ensure_rbac_and_examinations(s)
            stu_role = (
                await s.execute(select(Role).where(Role.name == RoleName.STUDENT.value))
            ).scalar_one()
            for idx in range(concurrency):
                u = User(
                    application_reference=f"TNPSC-A7-{idx:04d}",
                    full_name=f"Analytics Student {idx}",
                    email=f"an{idx}@load.example.com",
                    mobile_number=f"+91950000{idx:04d}",
                    password_hash=hash_password("StrongPass@123"),
                    account_status=AccountStatus.APPROVED.value,
                    is_email_verified=True,
                )
                s.add(u)
                await s.flush()
                s.add(UserRoleAssignment(user_id=u.id, role_id=stu_role.id))
            await s.commit()

        latencies: list[float] = []
        errors = 0

        async def _student_flow(idx: int) -> None:
            nonlocal errors
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as cli:
                lr = await cli.post(
                    "/api/v1/auth/login",
                    json={"identifier": f"an{idx}@load.example.com", "password": "StrongPass@123"},
                )
                if lr.status_code != 200:
                    errors += 1
                    return
                t0 = time.perf_counter()
                dr = await cli.get("/api/v1/analytics/me/dashboard")
                latencies.append((time.perf_counter() - t0) * 1000)
                if dr.status_code != 200:
                    errors += 1

        wall_t0 = time.perf_counter()
        await asyncio.gather(*(_student_flow(i) for i in range(concurrency)))
        wall_ms = round((time.perf_counter() - wall_t0) * 1000, 2)
        s_vals = sorted(latencies) or [0.0]
        p95_idx = min(len(s_vals) - 1, int(0.95 * len(s_vals)))
        return {
            "concurrent_analytics_users": concurrency,
            "wall_time_ms": wall_ms,
            "errors": errors,
            "avg_ms": round(statistics.mean(s_vals), 2),
            "p95_ms": round(s_vals[p95_idx], 2),
            "max_ms": round(max(s_vals), 2),
        }
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()
        async with admin_engine.connect() as conn:
            await conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    f"WHERE datname = '{temp_db_name}' AND pid <> pg_backend_pid()"
                )
            )
            await conn.execute(text(f'DROP DATABASE IF EXISTS "{temp_db_name}"'))
        await admin_engine.dispose()


async def main() -> None:
    results = [await run_scenario(100)]
    print(json.dumps({"scenarios": results}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
