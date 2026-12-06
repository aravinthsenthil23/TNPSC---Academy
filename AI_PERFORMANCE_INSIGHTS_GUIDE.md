# TNPSC AI Academy — AI Performance Insights Guide

## 1. Grounded Architecture
AI-generated performance insights (`ai_performance_insights` table) are strictly grounded in deterministic metrics computed by `AnalyticsService`:
- KPIs (`tests_completed`, `average_score`, `overall_accuracy`, `syllabus_completion`, `current_streak`)
- Subject breakdown (`subjects`)
- Weak topics (`weak_topics`)
- Readiness indicator (`readiness`)

## 2. Checksum Caching & Cost Control
Before invoking Gemini (`google-genai`), `AnalyticsService` computes a deterministic SHA-256 `metric_checksum` over the student's current metric snapshot:
- If an `AIPerformanceInsight` already exists for `(student_id, insight_type, metric_checksum)`, the cached insight is returned immediately unless `force_regenerate=True`.
- This prevents redundant Gemini API calls when underlying metrics have not changed.

## 3. Deterministic Fallback
If `GEMINI_API_KEY` is unconfigured or the Gemini API call fails/times out, `AnalyticsService` generates a structured, deterministic insight (`model_used="deterministic-fallback"`) derived directly from the student's actual weak subjects, weak topics, accuracy, and syllabus completion—never failing the dashboard or fabricating numbers.

## 4. Copilot Analytics Integration
`CopilotService.chat()` (`backend/app/services/copilot_service.py`) detects preparation/weakest-subject/syllabus/improvement queries and injects the authenticated student's deterministic analytics summary into the Copilot prompt context, scoped strictly to `user.id`.
