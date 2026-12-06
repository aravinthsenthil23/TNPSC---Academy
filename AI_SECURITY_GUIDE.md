# TNPSC AI Academy — AI Security & Privacy Guide (Phase 6)

## 1. Threat Mitigations
1. **Prompt Injection & Indirect Document Injection:** All retrieved excerpts and private student uploads are wrapped in `<UNTRUSTED_DOCUMENT>` boundaries with explicit system instructions to treat document text strictly as passive data.
2. **Cross-User Isolation:** Every conversation, message, attachment, memory, and quiz endpoint filters strictly by `user_id == current_user.id`, returning `404 Not Found` on unauthorized IDs.
3. **Active Examination Integrity:** `CopilotService.check_active_exam_restriction` enforces `403 Forbidden` on both synchronous and streaming Copilot endpoints (and re-checks during active streaming) whenever the student has an `IN_PROGRESS` formal `ExamAttempt` (`expires_at > now`).
4. **Unreleased Result & Key Protection:** `analyze_mock_result` requires `ExamAttempt.student_id == user.id` and `ExamResult.published_at is not None`.
5. **Safe Math Verification (No Arbitrary `eval`):** `MathSolverService` uses strict Python `ast` whitelisting (`BinOp`, `UnaryOp`, numeric constants) and rejects any non-numeric or code-injection payload.
6. **XSS & Output Sanitization:** `SafeMarkdownHtml.tsx` sanitizes rendered HTML/KaTeX through `DOMPurify` with a strict tag/attribute allowlist.
7. **Secret Protection:** `GEMINI_API_KEY` is never returned by `/api/v1/admin/ai/settings` or any frontend payload.
8. **No Hidden Chain-of-Thought Persistence:** `ai_request_traces` records only routing intent, strategy, model name, retrieval counts, and latency.
