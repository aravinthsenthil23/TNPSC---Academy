"""Document-to-mock-test API."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.db.session import get_engine
from app.paper_tests.api import MAX_BYTES
from app.paper_tests.jobs import worker_loop
from app.paper_tests.models import Document


@asynccontextmanager
async def lifespan(app: FastAPI):
    worker = asyncio.create_task(worker_loop())
    try:
        yield
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)
        await get_engine().dispose()


def create_application() -> FastAPI:
    settings = get_settings()
    configure_logging(level=settings.LOG_LEVEL, log_format=settings.LOG_FORMAT)
    app = FastAPI(
        title="TNPSC Document Mock Tests",
        lifespan=lifespan,
        docs_url="/docs" if settings.APP_ENV != "production" else None,
        redoc_url=None,
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    )
    app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS,
                       allow_methods=["GET", "POST", "PATCH", "PUT"], allow_headers=["Content-Type"])
    @app.middleware("http")
    async def enforce_upload_length(request: Request, call_next):
        if request.url.path == f"{settings.API_V1_PREFIX}/documents/upload":
            length = request.headers.get("content-length", "")
            if length.isdigit() and int(length) > MAX_BYTES + 64 * 1024:
                return JSONResponse({"detail": "The file exceeds 50 MB."}, status_code=413)
        return await call_next(request)

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/health/live", include_in_schema=False)
    @app.get("/health")
    @app.get(f"{settings.API_V1_PREFIX}/health")
    async def health():
        return {"status": "healthy"}

    @app.get("/health/ready")
    @app.get(f"{settings.API_V1_PREFIX}/ready")
    async def readiness():
        try:
            async with get_engine().connect() as connection:
                await connection.execute(select(Document.id).limit(1))
        except Exception:
            return JSONResponse({"status": "degraded"}, status_code=503)
        return {"status": "ready"}

    return app


app = create_application()
