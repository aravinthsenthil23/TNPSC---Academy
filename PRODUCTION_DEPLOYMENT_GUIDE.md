# TNPSC AI Academy — Production Deployment Guide

## 1. Production Architecture
`Internet -> Nginx HTTPS/TLS (443, SSE buffering off) -> React Frontend + FastAPI Backend (4 Uvicorn workers) -> PostgreSQL 16 + pgvector, Redis 7, MinIO, Celery Worker + Celery Beat (internal_net)`

## 2. Configuration
1. Copy `.env.example` to `.env` and populate strong production secrets (`JWT_SECRET_KEY`, `SECRET_KEY`, `POSTGRES_PASSWORD`, `MINIO_ROOT_PASSWORD`, `GEMINI_API_KEY`, SMTP credentials).
2. Set `APP_ENV=production`, `APP_DEBUG=false`, `COOKIE_SECURE=true`.
3. Place TLS certificates at `./infrastructure/nginx/certs/fullchain.pem` and `privkey.pem`.

## 3. Startup & Migration
```bash
docker compose -f docker-compose.prod.yml config -q
docker compose -f docker-compose.prod.yml up -d --build
```
Verify probes: `GET /health`, `GET /health/live`, `GET /health/ready`, and `GET /api/v1/ready`.
