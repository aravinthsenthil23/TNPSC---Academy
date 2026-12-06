"""Phase 8 Load Test: 100 concurrent student planner & adaptive recommendation requests."""

import asyncio
import json
import statistics
import time
import uuid

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.security import hash_password
from app.main import app
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.user import AccountStatus, User


async def run_load_test() -> dict:
    settings = get_settings()
    engine = create_async_engine(
        settings.DATABASE_URL, pool_size=20, max_overflow=30, pool_timeout=60
    )
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    suffix = uuid.uuid4().hex[:6]
    emails: list[str] = []
    async with session_factory() as session:
        role = (await session.execute(select(Role).where(Role.name == RoleName.STUDENT.value))).scalar_one()
        for i in range(100):
            email = f"p8_load_{suffix}_{i}@tnpsc.ai"
            u = User(
                application_reference=f"P8LD-{suffix}-{i}",
                full_name=f"P8 Load {i}",
                email=email,
                mobile_number=f"94{(i % 90) + 10}{suffix[:4]}",
                password_hash=hash_password("StrongPass@123"),
                account_status=AccountStatus.APPROVED.value,
                is_email_verified=True,
            )
            # Ensure unique mobile
            u.mobile_number = f"94{10000000 + i + int(suffix[:4], 16) % 80000000}"[:10]
            session.add(u)
            await session.flush()
            session.add(UserRoleAssignment(user_id=u.id, role_id=role.id))
            emails.append(email)
        await session.commit()

    transport = ASGITransport(app=app)
    latencies: list[float] = []
    errors = 0

    async def worker(email: str) -> None:
        nonlocal errors
        async with AsyncClient(transport=transport, base_url="http://testserver", timeout=60.0) as client:
            lr = await client.post("/api/v1/auth/login", json={"identifier": email, "password": "StrongPass@123"})
            if lr.status_code != 200:
                errors += 1
                return
            t0 = time.perf_counter()
            r1 = await client.get("/api/v1/study-plans/tasks/today")
            r2 = await client.get("/api/v1/adaptive-learning/next-action")
            latencies.append((time.perf_counter() - t0) * 1000.0)
            if r1.status_code != 200 or r2.status_code != 200:
                errors += 1

    t_wall0 = time.perf_counter()
    await asyncio.gather(*(worker(e) for e in emails))
    wall_ms = round((time.perf_counter() - t_wall0) * 1000.0, 2)

    await engine.dispose()
    latencies_sorted = sorted(latencies)
    p95 = latencies_sorted[int(0.95 * len(latencies_sorted)) - 1] if latencies_sorted else 0.0
    return {
        "scenarios": [
            {
                "concurrent_planner_users": 100,
                "wall_time_ms": wall_ms,
                "errors": errors,
                "avg_ms": round(statistics.mean(latencies), 2) if latencies else 0.0,
                "p95_ms": round(p95, 2),
                "max_ms": round(max(latencies), 2) if latencies else 0.0,
            }
        ]
    }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run_load_test()), indent=2))
