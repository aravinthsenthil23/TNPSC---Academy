# TNPSC AI Academy — AI Prompt Management Guide (Phase 6)

## 1. Version-Controlled Prompt Registry
Prompt templates and immutable versions are stored in `ai_prompt_templates` and `ai_prompt_versions`:
- **Supported Categories (`prompt_key`):** `general_assistant`, `tnpsc_tutor`, `mathematics_tutor`, `explain_simply`, `deep_learning`, `quick_revision`, `quiz_mode`, `document_assistant`, `exam_review`.
- **RBAC Protection:** Only `SUPER_ADMIN` / `ADMIN` with `PermissionKey.SYSTEM_CONFIG` can create, approve, or activate prompt versions (`POST /api/v1/admin/ai/prompts`, `POST /api/v1/admin/ai/prompts/{id}/activate`).
- **Telemetry Attribution:** Every `AIMessage` records `prompt_version_id` used during generation.
- **Testing & Rollback:** Admins can preview/test prompts via `POST /api/v1/admin/ai/prompts/{id}/test` and activate any prior version for instant rollback.
