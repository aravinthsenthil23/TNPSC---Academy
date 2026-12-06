"""Controlled concurrency benchmark for the Phase 5 Examination Engine.

Measures start, answer-save, and submit latencies across 50 and 100 concurrent simulated
students using FastAPI ASGI + SQLAlchemy async sessions without polluting live production tables.
"""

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

from app.core.cookies import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from app.core.security import hash_password
from app.core.seed import ensure_rbac_and_examinations
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.rbac import Role, RoleName, UserRoleAssignment
from app.models.syllabus import Subject
from app.models.user import AccountStatus, User


async def run_scenario(concurrency: int) -> dict:
    base_url = make_url(get_settings().DATABASE_URL)
    temp_db_name = f"tnpsc_load_{uuid.uuid4().hex[:8]}"
    admin_url = base_url.set(database="postgres")
    load_url = base_url.set(database=temp_db_name)

    admin_engine = create_async_engine(admin_url, isolation_level="AUTOCOMMIT", echo=False)
    async with admin_engine.connect() as conn:
        await conn.execute(text(f'CREATE DATABASE "{temp_db_name}"'))

    engine = create_async_engine(load_url, echo=False, pool_size=30, max_overflow=75)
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
            admin = User(
                application_reference="TNPSC-LOAD-ADMIN",
                full_name="Load Admin",
                email="load.admin@example.com",
                mobile_number="+919890000000",
                password_hash=hash_password("StrongPass@123"),
                account_status=AccountStatus.APPROVED.value,
                is_email_verified=True,
            )
            s.add(admin)
            await s.flush()
            admin_role = (
                await s.execute(select(Role).where(Role.name == RoleName.ADMIN.value))
            ).scalar_one()
            s.add(UserRoleAssignment(user_id=admin.id, role_id=admin_role.id))

            stu_role = (
                await s.execute(select(Role).where(Role.name == RoleName.STUDENT.value))
            ).scalar_one()
            for idx in range(concurrency):
                u = User(
                    application_reference=f"TNPSC-LD-{idx:04d}",
                    full_name=f"Student {idx}",
                    email=f"stu{idx}@load.example.com",
                    mobile_number=f"+91970000{idx:04d}",
                    password_hash=hash_password("StrongPass@123"),
                    account_status=AccountStatus.APPROVED.value,
                    is_email_verified=True,
                )
                s.add(u)
                await s.flush()
                s.add(UserRoleAssignment(user_id=u.id, role_id=stu_role.id))
            subj = (
                await s.execute(select(Subject).where(Subject.subject_code == "IND_POLITY"))
            ).scalar_one()
            await s.commit()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as admin_client:
            login_res = await admin_client.post(
                "/api/v1/auth/login",
                json={"identifier": "load.admin@example.com", "password": "StrongPass@123"},
            )
            csrf = login_res.cookies[CSRF_COOKIE_NAME]
            q_ids = []
            for q_i in range(5):
                qr = await admin_client.post(
                    "/api/v1/admin/questions",
                    json={
                        "question_code": f"LD-Q-{q_i}-{uuid.uuid4().hex[:4]}",
                        "subject_id": str(subj.id),
                        "difficulty_level": "MEDIUM",
                        "question_type": "SINGLE_MCQ",
                        "question_text_en": f"Load test question {q_i}?",
                        "options": [
                            {"option_label": "A", "option_text_en": "Opt A"},
                            {"option_label": "B", "option_text_en": "Opt B"},
                        ],
                        "accepted_answers": ["A"],
                    },
                    headers={CSRF_HEADER_NAME: csrf},
                )
                qid = qr.json()["data"]["id"]
                await admin_client.post(
                    f"/api/v1/admin/questions/{qid}/review",
                    json={"decision": "APPROVE"},
                    headers={CSRF_HEADER_NAME: csrf},
                )
                await admin_client.post(
                    f"/api/v1/admin/questions/{qid}/publish",
                    headers={CSRF_HEADER_NAME: csrf},
                )
                q_ids.append(qid)

            tr = await admin_client.post(
                "/api/v1/admin/tests",
                json={
                    "title_en": f"Load Benchmark {concurrency}",
                    "test_type": "SUBJECT_WISE",
                    "difficulty_level": "MEDIUM",
                    "duration_minutes": 30,
                    "question_ids": q_ids,
                },
                headers={CSRF_HEADER_NAME: csrf},
            )
            test_id = tr.json()["data"]["id"]
            await admin_client.post(
                f"/api/v1/admin/tests/{test_id}/publish",
                headers={CSRF_HEADER_NAME: csrf},
            )

        start_latencies: list[float] = []
        save_latencies: list[float] = []
        submit_latencies: list[float] = []
        errors = 0

        sem = asyncio.Semaphore(25)

        async def student_flow(idx: int) -> None:
            nonlocal errors
            async with sem:
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as c:
                    lr = await c.post(
                        "/api/v1/auth/login",
                        json={"identifier": f"stu{idx}@load.example.com", "password": "StrongPass@123"},
                    )
                    if lr.status_code != 200:
                        errors += 1
                        return
                    s_csrf = lr.cookies[CSRF_COOKIE_NAME]

                    t0 = time.perf_counter()
                    sr = await c.post(f"/api/v1/tests/{test_id}/start", headers={CSRF_HEADER_NAME: s_csrf})
                    start_latencies.append((time.perf_counter() - t0) * 1000)
                    if sr.status_code != 201:
                        errors += 1
                        return
                    att_id = sr.json()["data"]["attempt_id"]
                    qr = await c.get(f"/api/v1/attempts/{att_id}/questions")
                    qs = qr.json()["data"]["questions"]

                    for q in qs:
                        t1 = time.perf_counter()
                        ans_r = await c.put(
                            f"/api/v1/attempts/{att_id}/answers/{q['attempt_question_id']}",
                            json={"response_data": {"selected_options": ["A"]}, "response_version": 1},
                            headers={CSRF_HEADER_NAME: s_csrf},
                        )
                        save_latencies.append((time.perf_counter() - t1) * 1000)
                        if ans_r.status_code != 200:
                            errors += 1

                    t2 = time.perf_counter()
                    sub_r = await c.post(
                        f"/api/v1/attempts/{att_id}/submit",
                        headers={CSRF_HEADER_NAME: s_csrf},
                    )
                    submit_latencies.append((time.perf_counter() - t2) * 1000)
                    if sub_r.status_code != 200:
                        errors += 1

        wall_start = time.perf_counter()
        await asyncio.gather(*(student_flow(i) for i in range(concurrency)))
        wall_ms = (time.perf_counter() - wall_start) * 1000

        def _stats(vals: list[float]) -> dict:
            if not vals:
                return {"avg_ms": 0, "p95_ms": 0, "max_ms": 0}
            s_vals = sorted(vals)
            p95_idx = min(len(s_vals) - 1, int(0.95 * len(s_vals)))
            return {
                "avg_ms": round(statistics.mean(s_vals), 2),
                "p95_ms": round(s_vals[p95_idx], 2),
                "max_ms": round(max(s_vals), 2),
            }

        return {
            "concurrent_students": concurrency,
            "wall_time_ms": round(wall_ms, 2),
            "errors": errors,
            "start_latency": _stats(start_latencies),
            "answer_save_latency": _stats(save_latencies),
            "submit_and_eval_latency": _stats(submit_latencies),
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
    results = [await run_scenario(50), await run_scenario(100)]
    print(json.dumps({"scenarios": results}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
