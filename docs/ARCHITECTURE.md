# TNPSC AI Academy — Architecture Overview

## 1. Clean Architecture & Layer Boundaries

The platform follows a modular monorepo with strict separation of concerns:

- **API Layer (`backend/app/api/`)**: HTTP routing under `/api/v1`, request/response schema validation, JWT/RBAC dependencies (`get_current_user`, `require_roles`).
- **Service Layer (`backend/app/services/`)**: Business logic orchestration (`AuthService`, `HealthService`, `AIService`, `StorageService`). No raw SQL or HTTP framework coupling inside business rules.
- **Repository Layer (`backend/app/repositories/`)**: Asynchronous SQLAlchemy persistence abstractions (`BaseRepository`, `UserRepository`, `NotificationRepository`).
- **Domain/ORM Layer (`backend/app/models/`)**: Typed SQLAlchemy 2.0 models (`User`, `UserProfile`, `Notification`, `AuditLog`).
- **Workers (`backend/app/workers/`)**: Celery task queue connected to Redis for asynchronous jobs (document ingestion, mock test grading, AI batch tasks in Phase 2+).

## 2. Security & Configuration Boundaries

- All sensitive credentials (`SECRET_KEY`, database passwords, MinIO credentials, `GEMINI_API_KEY`) live exclusively in environment variables loaded by Pydantic `Settings` (`backend/app/core/config.py`).
- `GEMINI_API_KEY` is never exposed to the frontend; all Gemini Interactions API calls (`google-genai`) execute server-side in `AIService`.
- Passwords are hashed with `bcrypt` and never serialized in Pydantic read schemas (`UserRead`).
- All requests carry an `X-Request-ID` correlation header logged in structured JSON format.

## 3. Infrastructure Stack

- **PostgreSQL 16 + pgvector**: Primary relational store + vector similarity index support (`vector`, `pg_trgm`, `uuid-ossp` extensions).
- **Redis 7**: Health-checked cache + Celery broker/result backend.
- **MinIO**: S3-compatible object storage for study materials and question paper assets.
- **React + Vite + Tailwind CSS + i18next**: Bilingual (`en` / `ta`) client with light/dark theme support.
