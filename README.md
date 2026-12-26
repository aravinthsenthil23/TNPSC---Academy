# Her Victory | TNPSC Prep

Upload a Tamil, English, or bilingual PDF or image. Review the extracted questions, take a timed or untimed mock test, then review the answer evidence. The workspace has no sign-in and is intended for local use or access through a private gateway.

## Run locally

1. Keep your existing root `.env` or copy `.env.example` to `.env`. Set `GEMINI_API_KEY` and a `GEMINI_MODEL` that supports PDF input and Google Search grounding.
2. From this project folder, run `docker compose --profile research up -d --build`. Open [TNPSC Prep](http://localhost:5173). Vane searches through the bundled SearXNG service. Its local interface is at [localhost:3000](http://localhost:3000), and Degoog setup is at [localhost:4444](http://localhost:4444).
3. For Academy without the research services, run `docker compose up -d --build`.

## Project layout

| Directory | Responsibility |
| --- | --- |
| `frontend/` | TNPSC Prep web application |
| `backend/` | Academy API, storage and verification workflow |
| `infrastructure/vane/` | Vane source, container build and Academy evidence adapter |
| `infrastructure/searxng/` | Search service configuration |
| `infrastructure/nginx/`, `infrastructure/postgres/` | Reverse proxy and database configuration |

Vane's source and license are included under `infrastructure/vane/upstream/`. The source comes from Vane commit `81b04e803e4b286f5be6b4a937d4d5904542b298` with the local dependency updates. The adjoining evidence adapter supplies the Academy integration.

The full local stack uses this repository's Compose file, root environment and Docker volumes. Existing Docker volumes retain their data when restarted from this same Academy folder. A standalone Vane checkout's local database and settings are separate from the Compose volume. On Windows, `scripts/dev-up.ps1` starts the full stack, and `scripts/dev-up.ps1 -AcademyOnly` starts Academy alone.

The development Compose ports bind to loopback. Production Compose uses a static frontend and a local TLS reverse proxy. Configure the reverse proxy certificates and restrict any gateway that exposes the workspace to other users. The Render blueprint is a historical deployment configuration and was not used for this rollout.

| Setting | Use |
| --- | --- |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Backend-only Vision and Google Search grounding. Without a working provider, results can remain unverified. |
| `OCR_ENGINE`, `PADDLEOCR_LANG` | Defaults to `paddleocr` and `ta`. Install PaddleOCR and its compatible Paddle runtime separately if needed. The supplied Docker image includes Tamil and English Tesseract as a fallback. |
| `VANE_BASE_URL`, `VANE_CHAT_MODEL`, `VANE_EMBEDDING_MODEL` | Vane search integration. Leave the URL unset to use the Compose default, `http://vane:3000`. |
| `GEMINI_EVALUATION_MODEL` | Model used by the direct Gemini evaluation fallback independently of the extraction model. |
| `SEARXNG_BASE_URL`, `DEGOOG_BASE_URL` | Optional secondary search. Gemini can use snippets as provisional evidence. |
| `MOCK_TEST_STORAGE_DIR` | Persistent upload directory. Docker Compose mounts this at `/app/data/mock-test-papers`. Back it up alongside PostgreSQL. |

Uploaded papers are limited to 50 MiB, 150 pages and 300 extracted questions. When Gemini is configured, unreadable or complex page batches may be sent to Gemini for transcription. Extraction reports suspected gaps and low-confidence items before the test begins. A detected sequence cannot establish how many questions were printed after the last readable number, so compare the preview with the original for difficult scans.

Test responses and timer state are saved server-side. Evaluation also checks unanswered questions. An answer contributes to the score when it has supporting citations from Vane, Google grounding, or the web-search fallback. The results name the verification provider. Provisional answers and failed lookups can be retried. Duplicate verified research is cached for 14 days. Filter the review or use **Print / Save PDF** to export it.

## Verification

Run `python -m pytest` from `backend/` and `npm run typecheck`, `npm test -- --run`, and `npm run build` from `frontend/`. The configured suites cover the active product and use mocked external providers.

The previous academy routes, pages, account flows, and Celery services are outside the running product. Historical source and migrations remain in the checkout, and the additive migration preserves existing records. The active API is described at [localhost:8000/docs](http://localhost:8000/docs) in development.
