# TNPSC AI Academy — Google Gemini Integration Guide (Phase 6)

## 1. SDK & Environment Configuration
The backend uses the official `google-genai` Python SDK (`3.7.0`) wrapped centrally in `backend/app/services/ai_service.py` and configured in `backend/app/core/config.py`:
- `GEMINI_API_KEY`: Backend-only credential (never exposed to frontend or logs).
- `GEMINI_MODEL`: Flash-class default (`gemini-4-hydrogen`) for general chat, summarization, translation, and flashcards.
- `GEMINI_REASONING_MODEL`: Higher-capability model (`gemini-2.5-pro`) for complex reasoning, math, deep learning, and mock test analysis.
- `GEMINI_EMBEDDING_MODEL`: `gemini-embedding-001` (768 dimensions matching `pgvector` HNSW index).
- `GEMINI_SEARCH_ENABLED`: Optional Google Search grounding toggle (`false` by default).
- `GEMINI_REQUEST_TIMEOUT_SECONDS`, `GEMINI_MAX_RETRIES`, `GEMINI_MAX_CONCURRENT_REQUESTS`, `GEMINI_MAX_OUTPUT_TOKENS`, `GEMINI_MONTHLY_TOKEN_LIMIT`, `AI_DAILY_REQUEST_LIMIT`, `AI_DAILY_TOKEN_LIMIT`, `AI_STREAMING_ENABLED`.

## 2. Reliability & Streaming Guarantees
- **Bounded Concurrency & Retries:** `_call_with_retry` uses a `threading.BoundedSemaphore` and exponential backoff only for transient errors (`429`, `500`, `503`, timeout, connection); permanent errors such as invalid API keys fail fast.
- **Stream Safety:** `stream_copilot_response` never retries after emitting the first token (`emitted_any=True`), preventing duplicate responses or double billing.
- **Controlled Fallback:** If `GEMINI_REASONING_MODEL` fails prior to first token and `fallback_enabled=True`, it falls back cleanly to `GEMINI_MODEL`.
- **Cancellation:** `POST /api/v1/copilot/requests/{request_id}/cancel` triggers an `asyncio.Event` checked on every streamed delta.
