# TNPSC AI Academy — AI Cost Optimization & Governance (Phase 6)

## 1. Cost & Quota Controls
- **Global Budget:** `GEMINI_MONTHLY_TOKEN_LIMIT` (default `5,000,000` tokens/month) enforced in `AIService._check_monthly_budget` and configurable in `ai_platform_settings`.
- **Per-User Quotas:** `AIUsageLimit` + `AIPlatformSetting` enforce `daily_request_limit`, `monthly_request_limit`, `daily_token_limit`, and `monthly_token_limit` before each Copilot call.
- **Intelligent Model Tiering:** Standard chat, summaries, and translations route to `GEMINI_MODEL` (`gemini-4-hydrogen`), reserving `GEMINI_REASONING_MODEL` (`gemini-2.5-pro`) for math, deep learning, and exam analysis.
- **Bounded Context & Rolling Summarization:** Prevents quadratic token growth on long conversations by capping recent history to `45%` of `AI_MAX_CONTEXT_TOKENS` and maintaining `ai_conversation_summaries`.
- **Embedding Reuse:** Existing 768-dim `pgvector` embeddings (`gemini-embedding-001`) are reused across Phases 3–6 without re-indexing.
- **Stream Retry & Cancellation Safety:** `stream_copilot_response` never retries after emitting the first token and supports immediate cancellation via `POST /api/v1/copilot/requests/{request_id}/cancel`.
