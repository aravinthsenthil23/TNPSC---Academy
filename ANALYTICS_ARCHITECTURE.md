# TNPSC AI Academy — Phase 7 Analytics Architecture

## 1. Overview
Phase 7 introduces an enterprise-grade, deterministic-first **Learning Intelligence & Performance Analytics** layer on top of Phases 1–6. All core metrics, mastery scores, streaks, readiness indicators, leaderboards, and administrative diagnostics are computed deterministically in `AnalyticsService` (`backend/app/services/analytics_service.py`) from PostgreSQL source-of-truth records (`exam_results`, `result_question_breakdowns`, `exam_attempts`, `learning_sessions`, `reading_progress`, `flashcard_reviews`, `student_mistakes`).

## 2. Core Architectural Principles
1. **Single Source of Truth:** All student and admin KPIs query the same `AnalyticsService` formulas rather than duplicating calculations in frontend components or separate endpoints.
2. **Deterministic Metrics Before AI:** Gemini AI (`AIPerformanceInsight`) never invents numbers; it receives a grounded deterministic payload and caches insights keyed by `metric_checksum` (SHA-256). When Gemini is unavailable, a deterministic fallback insight is returned and stored.
3. **Versioned Algorithms & Metric Registry:** Metric definitions (`analytics_metric_definitions`), topic mastery (`mastery_v1`), readiness (`readiness_v1`), and streaks (`streak_v1`) carry explicit version identifiers and inclusion/exclusion rules.
4. **Honest Empty & Insufficient-Data States:** Students with `0` completed tests or `< 3` assessed questions receive `INSUFFICIENT_DATA` rather than fabricated scores or synthetic charts.
5. **Async Background Recalculation:** Celery task `recalculate_student_analytics_task` (`backend/app/workers/celery_app.py`) supports asynchronous recalculation triggered via `POST /api/v1/admin/analytics/recalculate`, tracked via `analytics_jobs`.

## 3. Data Flow
```
Mock Exam Engine (ExamAttempt, ExamResult, ResultQuestionBreakdown)
Learning Library (ReadingProgress, FlashcardReview, LearningSession)
Mistake Notebook (StudentMistake)
        │
        ▼
AnalyticsService (backend/app/services/analytics_service.py)
  ├─ Deterministic Aggregations (Performance, Subjects, Syllabus Dual-Denominator, Streaks)
  ├─ Mastery Engine (mastery_v1 -> topic_mastery + topic_mastery_history)
  ├─ Readiness & Achievements (readiness_v1 -> student_readiness_snapshots, student_achievements)
  ├─ Grounded AI Insights (Gemini / deterministic fallback -> ai_performance_insights)
  └─ Enterprise Leaderboards & Admin Intelligence (cohorts, content effectiveness, question quality, data quality)
        │
        ├─► REST APIs (/api/v1/analytics/*, /api/v1/learning/sessions/*, /api/v1/admin/analytics/*)
        ├─► CopilotService (authorized student analytics context injection)
        └─► AnalyticsReportService (PyMuPDF PDF + openpyxl Excel with CSV formula-injection protection)
```

## 4. Key Components
- **ORM Models (`backend/app/models/analytics.py`):** 16 Phase 7 tables migrated via `backend/alembic/versions/20261206_0007_phase7_analytics.py`.
- **Services:** `AnalyticsService` (`backend/app/services/analytics_service.py`) and `AnalyticsReportService` (`backend/app/services/analytics_report_service.py`).
- **API Routers:** `backend/app/api/v1/endpoints/analytics.py` and `backend/app/api/v1/endpoints/admin_analytics.py` mounted in `backend/app/api/v1/router.py`.
- **Frontend Workspaces:**
  - `frontend/src/pages/student/StudentOverviewPage.tsx` (Upgraded Student Dashboard)
  - `frontend/src/pages/student/PerformanceAnalyticsPage.tsx` (`/dashboard/analytics`)
  - `frontend/src/pages/admin/AdminAnalyticsPage.tsx` (`/admin/analytics`)
