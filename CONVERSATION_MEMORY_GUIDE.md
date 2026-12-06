# TNPSC AI Academy — Conversation Context & Memory Guide (Phase 6)

## 1. Bounded Context Window
`CopilotService._build_bounded_context` avoids sending unbounded chat histories to Gemini:
1. Loads the latest `AIConversationSummary` (generated every 10 messages past 14 messages, preserving all original `ai_messages` untouched).
2. Appends recent `AIMessage` records up to `45%` of `AI_MAX_CONTEXT_TOKENS`.
3. Injects enabled `AIStudentMemory` items and `user.target_examination_id` when present.
4. Injects private `AIAttachmentChunk`s wrapped inside `<UNTRUSTED_DOCUMENT>` boundaries.

## 2. Conversation Lifecycle & Branching
- **Manage:** Create, search, rename, pin/unpin, archive/restore, soft-delete, delete-all, and JSON export (`/api/v1/copilot/conversations/{id}/export`).
- **Regenerate & Branch:** `POST /messages/{id}/regenerate` creates a sibling assistant response without overwriting earlier answers; `POST /messages/{id}/branch` clones messages up to that point into a new conversation thread.

## 3. Student-Controlled Long-Term Memory
Students can view, create, enable/disable, and delete `AIStudentMemory` entries (`STUDY_GOAL`, `PREFERRED_LANGUAGE`, `EXPLANATION_STYLE`, `TARGET_EXAM`) via `GET/POST/PATCH/DELETE /api/v1/copilot/memory`. Another student's memory or conversation is never accessible (`404 Not Found`).
