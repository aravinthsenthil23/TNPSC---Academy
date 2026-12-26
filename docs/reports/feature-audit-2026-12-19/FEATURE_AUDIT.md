# Feature audit

Audit date: 2026-12-19. Scope: current learner-facing workspace, its connected APIs, stored PYQ
records, build and automated checks. This is not a security penetration test or load certification.

## Results

| Feature | Observed result | Status |
| --- | --- | --- |
| Learner overview | Live browser rendered KPIs and empty-study states; analytics dashboard API returns 200 | Working with no learner history |
| Question scan | Upload/review UI and extraction/answer endpoints exist; invalid PDFs are rejected with 422. Valid synthetic PDF/image extraction checks did not finish, so OCR operation is unverified | Partial / AI configuration dependent |
| Previous-year archive | Live page renders eight imported papers | Renders, but import labels needed correction |
| Imported paper viewer | Initially failed with PostgreSQL HTTP 500: `DISTINCT` could not compare JSON columns. Query now uses ID subqueries, and live endpoint returns 200 with questions | Bug fixed; display refresh still to verify |
| Paper attribution | User supplied import URNs were labelled “Official Source” and opened as links | Corrected to show “User supplied · OCR review” without an external link |
| Mock test discovery | Live API returns 200, zero published tests; UI correctly exposes empty state | Working, no content |
| Scored PYQ practice | Live eligible pool is zero; tests require reviewed versions and verified answer keys | Safely unavailable until editorial approval |
| Attempt, result, history | Routes and client workflow exist; no live published tests or attempts to exercise them | Code covered by mocked frontend tests and backend unit tests; live lifecycle unverified |
| Analytics | Live browser rendered completed-test zero state; related APIs returned 200 | Working, no history |
| Authentication/admin | Current API route inventory omits login, registration and admin APIs; UI is explicitly a shared learner workspace | Not a public multi-user enterprise deployment |
| Study material, bookmarks, notes | APIs respond; live catalog and saved items are empty | APIs working, content/user scope limited |
| Scraper | API responds, zero documents and zero runs | Empty; scraper integration outcome unverified |
| Readiness | Live `/ready` reports ready; Celery worker ping responds | Working in current Docker deployment |

## Verification evidence

- Frontend production build passed after the fixes.
- All 30 frontend tests passed in a 2-worker run. Under resource contention, the same suite
  produced one flaky App test; a focused serial App + Phase 5 run passed 9/9.
- Backend targeted ingestion and question-selection tests passed 19/19.
- The full backend suite produced 38 passes and 19 failures. Most failures expect intentionally
  omitted authentication/admin routes (18 failures); one readiness fixture runs outside Docker
  and cannot resolve the Docker-only `minio` service. The running container reports ready.
- Database/API verification confirmed 8 imported papers, 1,094 stored question rows, all tentative
  and flagged for review, zero published tests, zero attempts, zero eligible scored PYQs.
- Source-data integrity analysis found three hash collision groups across distinct source
  questions. Existing import deduplication drops digits and ignores options. The importer now
  builds an occurrence-specific content hash for future imports, but the database needs a
  reviewed repair plan to restore the six lost source occurrences without retaining stale
  duplicates. The current 1,094 records must not be represented as all 1,100 source records.
- Ruff is unavailable in the backend virtual environment, so Python lint was not checked.

## Recommended follow-up

Repair the three collision groups using source file, printed number, page, raw question and
options as identity. Audit every imported question against the original paper and authoritative
answer key, then publish verified versions. Choose whether to restore account/admin routes or keep
the product single-user; add integration coverage for the chosen scope. Finally, exercise a real
test through start, answer save, timeout/submit, score and result review with a known approved
question fixture, and test OCR with supported credentials and representative scans.
