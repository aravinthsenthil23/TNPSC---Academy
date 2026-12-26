# TNPSC AI Academy — Documentation Index

All architectural specifications, operational guides, and engineering audit reports are organized here by domain.

Current implementation references:

- [Project structure and boundaries](architecture/PROJECT_STRUCTURE.md)
- [Mock test implementation review](reports/MOCK_TEST_PROJECT_REVIEW.md)

## Architecture Specifications (`docs/architecture/`)

- [ARCHITECTURE_OVERVIEW.md](./architecture/ARCHITECTURE_OVERVIEW.md) — Core monorepo layers, security boundaries, and infrastructure stack
- [API_DOCUMENTATION.md](./architecture/API_DOCUMENTATION.md) — API conventions and endpoint overview
- [API_PHASE1_REFERENCE.md](./architecture/API_PHASE1_REFERENCE.md) — Initial Phase 1 `/api/v1` API reference
- [DATABASE_SCHEMA.md](./architecture/DATABASE_SCHEMA.md) — Database schema conventions & Alembic migrations
- [KNOWLEDGE_BASE_ARCHITECTURE.md](./architecture/KNOWLEDGE_BASE_ARCHITECTURE.md) — Document ingestion, OCR, and hybrid `pgvector` RAG
- [STUDY_MATERIAL_ARCHITECTURE.md](./architecture/STUDY_MATERIAL_ARCHITECTURE.md) — Versioned study material hierarchy and governance
- [EXAMINATION_ENGINE_ARCHITECTURE.md](./architecture/EXAMINATION_ENGINE_ARCHITECTURE.md) — Server-authoritative CBT runner and scoring engine
- [AI_COPILOT_ARCHITECTURE.md](./architecture/AI_COPILOT_ARCHITECTURE.md) — Gemini AI Copilot orchestrator, streaming, and memory
- [ANALYTICS_ARCHITECTURE.md](./architecture/ANALYTICS_ARCHITECTURE.md) — Deterministic analytics, mastery, and readiness tracking
- [ADAPTIVE_LEARNING_ARCHITECTURE.md](./architecture/ADAPTIVE_LEARNING_ARCHITECTURE.md) — Adaptive planner, priority engine, and spaced repetition

## Engineering & Operations Guides (`docs/guides/`)

- **AI & RAG:** [GEMINI_INTEGRATION_GUIDE.md](./guides/GEMINI_INTEGRATION_GUIDE.md), [RAG_RETRIEVAL_GUIDE.md](./guides/RAG_RETRIEVAL_GUIDE.md), [AI_PROMPT_MANAGEMENT_GUIDE.md](./guides/AI_PROMPT_MANAGEMENT_GUIDE.md), [AI_SECURITY_GUIDE.md](./guides/AI_SECURITY_GUIDE.md), [AI_COST_OPTIMIZATION.md](./guides/AI_COST_OPTIMIZATION.md), [AI_LEARNING_COACH_GUIDE.md](./guides/AI_LEARNING_COACH_GUIDE.md), [AI_PERFORMANCE_INSIGHTS_GUIDE.md](./guides/AI_PERFORMANCE_INSIGHTS_GUIDE.md), [CONVERSATION_MEMORY_GUIDE.md](./guides/CONVERSATION_MEMORY_GUIDE.md)
- **Content & Ingestion:** [DOCUMENT_INGESTION_GUIDE.md](./guides/DOCUMENT_INGESTION_GUIDE.md), [KNOWLEDGE_SOURCE_REGISTRY.md](./guides/KNOWLEDGE_SOURCE_REGISTRY.md), [CONTENT_GENERATION_GUIDE.md](./guides/CONTENT_GENERATION_GUIDE.md), [CONTENT_REVIEW_GUIDE.md](./guides/CONTENT_REVIEW_GUIDE.md), [CURRENT_AFFAIRS_GUIDE.md](./guides/CURRENT_AFFAIRS_GUIDE.md), [PREVIOUS_YEAR_PAPER_GUIDE.md](./guides/PREVIOUS_YEAR_PAPER_GUIDE.md)
- **Exams & Analytics:** [QUESTION_BANK_GUIDE.md](./guides/QUESTION_BANK_GUIDE.md), [MOCK_TEST_ADMIN_GUIDE.md](./guides/MOCK_TEST_ADMIN_GUIDE.md), [SCORING_ENGINE_GUIDE.md](./guides/SCORING_ENGINE_GUIDE.md), [EXAMINATION_SECURITY.md](./guides/EXAMINATION_SECURITY.md), [LEADERBOARD_RULES.md](./guides/LEADERBOARD_RULES.md), [ANALYTICS_METRIC_DEFINITIONS.md](./guides/ANALYTICS_METRIC_DEFINITIONS.md), [ANALYTICS_DATA_QUALITY.md](./guides/ANALYTICS_DATA_QUALITY.md), [LEARNING_ACTIVITY_TRACKING.md](./guides/LEARNING_ACTIVITY_TRACKING.md)
- **Adaptive Learning:** [STUDY_PLANNER_GUIDE.md](./guides/STUDY_PLANNER_GUIDE.md), [STUDY_SCHEDULING_ALGORITHM.md](./guides/STUDY_SCHEDULING_ALGORITHM.md), [LEARNING_PRIORITY_ENGINE.md](./guides/LEARNING_PRIORITY_ENGINE.md), [SPACED_REPETITION_GUIDE.md](./guides/SPACED_REPETITION_GUIDE.md), [ADAPTIVE_PRACTICE_GUIDE.md](./guides/ADAPTIVE_PRACTICE_GUIDE.md), [TOPIC_MASTERY_ALGORITHM.md](./guides/TOPIC_MASTERY_ALGORITHM.md)
- **Operations & Deployment:** [PRODUCTION_DEPLOYMENT_GUIDE.md](./guides/PRODUCTION_DEPLOYMENT_GUIDE.md), [BACKUP_RESTORE_GUIDE.md](./guides/BACKUP_RESTORE_GUIDE.md)

## Reports & Audits (`docs/reports/`)

- **Project Context & Status:** [PROJECT_CONTEXT.md](./reports/PROJECT_CONTEXT.md), [DEVELOPMENT_STATUS.md](./reports/DEVELOPMENT_STATUS.md), [FINAL_APPLICATION_AUDIT.md](./reports/FINAL_APPLICATION_AUDIT.md), [FINAL_IMPLEMENTATION_REPORT.md](./reports/FINAL_IMPLEMENTATION_REPORT.md), [RELEASE_READINESS_CHECKLIST.md](./reports/RELEASE_READINESS_CHECKLIST.md), [ERROR_TRACKING_REGISTER.md](./reports/ERROR_TRACKING_REGISTER.md), [REMAINING_IMPLEMENTATION_PLAN.md](./reports/REMAINING_IMPLEMENTATION_PLAN.md)
- **Phase Reports:** [PHASE_3_IMPLEMENTATION_REPORT.md](./reports/PHASE_3_IMPLEMENTATION_REPORT.md) through [PHASE_8_IMPLEMENTATION_REPORT.md](./reports/PHASE_8_IMPLEMENTATION_REPORT.md)
- **Evaluations & Load Tests:** [AI_EVALUATION_REPORT.md](./reports/AI_EVALUATION_REPORT.md), [RAG_EVALUATION_REPORT.md](./reports/RAG_EVALUATION_REPORT.md), [ANALYTICS_PERFORMANCE_REPORT.md](./reports/ANALYTICS_PERFORMANCE_REPORT.md), [EXAMINATION_LOAD_TEST_REPORT.md](./reports/EXAMINATION_LOAD_TEST_REPORT.md), [LEARNING_EFFECTIVENESS_REPORT.md](./reports/LEARNING_EFFECTIVENESS_REPORT.md)
