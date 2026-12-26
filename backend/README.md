# Document mock-test backend

The active FastAPI router is `app/api/v1/router.py`. The workspace models, endpoints, OCR/research orchestration and persistent job loop live in `app/paper_tests/`.

From this directory, run `alembic upgrade head` before starting `uvicorn app.main:app`. PostgreSQL is used for the application; the pipeline tests use SQLite and mocked providers. Run `python -m pytest` for the active backend suite.

See the [root README](../README.md) for environment configuration, OCR fallback behavior, and deployment instructions.
