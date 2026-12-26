# KNOWLEDGE_SOURCE_REGISTRY.md — TNPSC AI Academy

## 1. Seeded Official Knowledge Sources (`knowledge_sources`)

Seeded idempotently by Alembic `0003_phase3_syllabus_kb_rag` and `backend/app/core/seed.py`:

| Source Name | URL | Allowed Domain | Authority |
|---|---|---|---|
| TNPSC Official Portal | `https://www.tnpsc.gov.in/` | `www.tnpsc.gov.in` | `OFFICIAL_TNPSC` |
| TNPSC Official Syllabus | `https://www.tnpsc.gov.in/english/syllabus.html` | `www.tnpsc.gov.in` | `OFFICIAL_TNPSC` |
| TNPSC Previous Year Question Papers | `https://tnpsc.gov.in/English/previous-questions.html` | `tnpsc.gov.in` | `OFFICIAL_TNPSC` |
| TNPSC Answer Keys | `https://www.tnpsc.gov.in/English/answerkeys.aspx` | `www.tnpsc.gov.in` | `OFFICIAL_TNPSC` |
| TNPSC Tamil Portal | `https://www.tnpsc.gov.in/tamil/Home.aspx` | `www.tnpsc.gov.in` | `OFFICIAL_TNPSC` |
| TN School Education / Samacheer Kalvi | `https://tnschools.gov.in/` | `tnschools.gov.in` | `OFFICIAL_GOVERNMENT` |
| NCERT Textbooks Portal | `https://ncert.nic.in/textbook.php` | `ncert.nic.in` | `OFFICIAL_GOVERNMENT` |
| Press Information Bureau (PIB) | `https://pib.gov.in/` | `pib.gov.in` | `OFFICIAL_GOVERNMENT` |
| Reserve Bank of India (RBI) | `https://www.rbi.org.in/` | `rbi.org.in` | `OFFICIAL_GOVERNMENT` |
| ISRO Official Portal | `https://www.isro.gov.in/` | `isro.gov.in` | `OFFICIAL_GOVERNMENT` |

## 2. SSRF & Controlled Crawl Protections (`url_security.py`, `source_discovery_service.py`)

- Every initial URL and HTTP redirect hop (up to 5 hops) is validated by `validate_safe_external_url`.
- Rejects non-HTTP/HTTPS schemes, `localhost`/`169.254.169.254`/private/loopback/link-local/multicast IPs, unallowlisted domains, and non-public IPv4 targets inside IPv4-mapped or NAT64 (`64:ff9b::/96`) IPv6 responses.
- Performs polite HTML link extraction (`.pdf`, `.docx`, `.xlsx`, `.csv`, `.txt`, `.md`) with explicit bot `User-Agent`, size cap (`40 MB`), and SHA-256 checksum deduplication.

## 3. Observed Official Sync Run (`python -m app.scripts.populate_official_kb`)

Tested live against the 5 `OFFICIAL_TNPSC` endpoints in Docker:
- **TNPSC Official Portal (`https://www.tnpsc.gov.in/`):** `SUCCESS` — 20 document links discovered.
- **TNPSC Official Syllabus (`https://www.tnpsc.gov.in/english/syllabus.html`):** 260–273 document links discovered across runs; 5 official PDFs initially downloaded cleanly (`TNPSC Regulations`, `Rules of Procedure`, `Fees Details`, and 2 `Instructions to Candidates` / `List of Allowed Books` departmental documents). A subsequent duplicate-check pass observed `PARTIAL` on 4 large PDFs from `syllabus.html` with empty timeout exceptions.
- **TNPSC Previous Year Question Papers (`https://tnpsc.gov.in/English/previous-questions.html`):** `SUCCESS` — 97 links discovered.
- **TNPSC Answer Keys (`https://www.tnpsc.gov.in/English/answerkeys.aspx`):** `SUCCESS` — 260 links discovered.
- **TNPSC Tamil Portal (`https://www.tnpsc.gov.in/tamil/Home.aspx`):** `SUCCESS` — 16 links discovered.

All 6 downloaded official PDFs (`187` total pages, `179` chunks) completed asynchronous Celery ingestion into `READY_FOR_REVIEW` (`verification_status=PENDING_REVIEW`, `publication_status=DRAFT`) stored privately in MinIO and PostgreSQL pending human administrator verification.
