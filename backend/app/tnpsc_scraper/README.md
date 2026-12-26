# Self-Hosted TNPSC Updates & PYQ Link Scraper

LLM-free, zero-credit replacement for Apify's `anishks1989/tnpsc-updates-scraper`.
Reuses **SearXNG**, **Degoog**, and **Crawl4AI** (`unclecode/crawl4ai:0.9.6` in `docker-compose.yml`).

## Important Setup Checks
- **SearXNG JSON format**: ensure `infrastructure/searxng/settings.yml` includes:
  ```yaml
  search:
    formats:
      - html
      - json
  ```
- **Crawl4AI version**: `docker-compose.yml` pins `unclecode/crawl4ai:0.9.6` (>= `0.9.3`, safe against `CVE-2026-91941`). The local Python `.venv` does not require `crawl4ai` installed to run unit tests or standalone HTML parsing.
- **No LLM / OCR / PyMuPDF**: Strictly discovers official `tnpsc.gov.in` links, classifies metadata with rules, deduplicates, diffs new items across runs, exports JSON/CSV, and optionally downloads verified PDFs.

## First Safe Rollout
```bash
cd backend
alembic upgrade head
python -m app.tnpsc_scraper.cli scrape --dry-run
python -m app.tnpsc_scraper.cli scrape --max-pages 10
python -m app.tnpsc_scraper.cli diff
python -m app.tnpsc_scraper.cli export --format json --out data/tnpsc-scraper/latest.json
python -m app.tnpsc_scraper.cli status
```

## Optional Weekly Schedule (Cron / Docker)
Run every Sunday at 03:00 IST (never auto-installed by the app):
```cron
0 3 * * 0 cd /app && docker compose exec -T backend python -m app.tnpsc_scraper.cli scrape --check-headers >> /var/log/tnpsc-scraper.log 2>&1
```

## FastAPI Endpoints (`/api/v1/tnpsc-scraper`)
- `GET /documents` — filter by `doc_type`, `exam_group`, `exam_year`, `q`, `only_new_since_run`, `prefer_final`, `page`, `limit` (max 100)
- `GET /runs` — recent scrape run summaries
- `GET /export?format=json|csv` — stream filtered records as downloadable JSON or CSV
- `POST /admin/run` — protected by `TNPSC_ADMIN_TOKEN` Bearer token (returns `404` when unset, `401`/`403` when invalid)
