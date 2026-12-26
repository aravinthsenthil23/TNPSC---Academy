# Mock test and project review

Review date: 2026-12-19. This is a targeted code and integration review, not a full security,
accessibility, concurrency or load certification.

## Delivered

- Restored the learner mock test route and the instructions, runner and results routes.
- Consolidated the four exam screens under `frontend/src/features/mock-tests/pages/`.
- Added previous-year practice setup, pool availability, loading/error/empty states, input
  validation, retry and in-progress submission handling.
- Previous-year selection requires official previous-year classification and an exam year.
  Questions must have a current published, verified version and a verified latest answer key.
  Cancelled keys, placeholder answers, missing options and inconsistent option labels are excluded.
- Selection balances represented topics (falling back to subject), with newer papers first
  within each topic. It does not measure historical recurrence or predict exam importance.
  Full official exam-pattern simulations need an independently reviewed blueprint.
- Requests fail explicitly when the matching pool is smaller than the requested count.
- New custom practice attempts recheck their pinned question versions before starting, so a
  pending replacement key blocks a new attempt even if the test was created earlier.
- Removed the unreferenced liquid glass demonstration component. The dock's shared glass
  component remains in use. Removed misplaced root Vite cache and backend pytest cache.

## Evidence

- Production frontend build passed, including TypeScript compilation.
- Focused frontend tests passed: 12 tests covering navigation, test discovery, empty pool,
  instructions, runner, results and dock.
- Backend selection tests passed: 10 tests including database-backed custom practice creation,
  exact count enforcement, published-version selection and answer-key rejection cases.
- Running API `/api/v1/tests/practice-pool` returned `eligible_questions: 0`.
- Test output includes an existing Recharts zero-size warning in jsdom and a PyMuPDF
  deprecation warning. Neither failed these checks. The entire legacy test suite was not run.

## Findings requiring further work before public enterprise deployment

1. **Content readiness.** The imported OCR collection requires editorial review and official
   answer keys. It lives in `tnpsc_questions`, separate from the published `question_bank`.
   A reviewed promotion workflow is needed; imported content must not be treated as verified
   simply because an import finished successfully. Source questions and answers must be checked
   against the original paper and its authoritative key.
2. **Identity isolation.** `app/api/deps.py` resolves a fixed shared identity and the frontend
   workspace provider has no active sign-in flow. This is a single-workspace application.
   Restore authenticated identities, authorization boundaries and account lifecycle tests
   before allowing multiple unrelated learners to use it.
3. **Ingestion deduplication.** The existing normalized question hash removes digits and ignores
   options. Different numerical questions can collide. Preserve each source occurrence and
   compare full content and options before consolidating records; audit existing merges.
4. **Scoring history.** The scoring engine reads the latest answer key of a version. Answer-key
   changes need an explicit immutable revision policy, regrade audit and concurrency tests.
5. **Scale.** Discovery performs per-test attempt queries, and pool eligibility loads candidate
   versions and options. Add pagination, batched counts and measured query limits before
   operating a large catalogue. Duplicate-click protection is client-side; server idempotency
   should be added for retrying test creation across unreliable networks.
6. **Legacy surface.** Existing account/admin tests and screens describe capabilities absent
   from current routing. Retaining them avoids destroying code still referenced by tests;
   decide whether to restore or formally retire each module before further deletion.
7. **Localization.** The newly connected exam screens mostly use English strings; full Tamil
   interface localization and a human review of bilingual question rendering remain necessary.

## Content release procedure

Check the original question, all options and official answer key; attach the source reference;
assign exam, year and topic; approve the question version and key; publish that exact version.
Then create practice, review its instructions and exercise an isolated attempt through scoring.
Never guess answer keys or label a question important without a stated selection rationale.
