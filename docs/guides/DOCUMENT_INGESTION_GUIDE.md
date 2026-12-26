# DOCUMENT_INGESTION_GUIDE.md — TNPSC AI Academy

## 1. Supported Formats & Validation Guards

Implemented in `backend/app/services/document_extraction_service.py` (`validate_uploaded_document`):

| Extension | Signature Validation | Additional Guards | Extractor |
|---|---|---|---|
| `.pdf` | Must start with `%PDF-` | `KNOWLEDGE_MAX_UPLOAD_MB` (default `50 MB`) | PyMuPDF + conditional `tam+eng` Tesseract OCR |
| `.docx` | `PK\x03\x04` ZIP archive | Uncompressed size cap (`MAX_ZIP_UNCOMPRESSED_BYTES = 150 MB`) | `python-docx` paragraphs & tables |
| `.xlsx` | `PK\x03\x04` ZIP archive | Uncompressed size cap (`150 MB`) | `openpyxl` (`read_only=True`, `data_only=True`) |
| `.csv` | Valid UTF-8 | Size cap | Python `csv.reader` row serialization |
| `.txt`, `.md` | Valid UTF-8 | Size cap | Unicode NFC line cleaner |
| `.png`, `.jpg`, `.jpeg` | Valid image magic bytes (`\x89PNG...` / `\xff\xd8\xff`) | Size cap | `Pillow` + `pytesseract` (`tam+eng`) |

Every upload computes a SHA-256 checksum; duplicate documents return `409 Conflict` (`DUPLICATE_DOCUMENT`).

## 2. 10-Step Idempotent Processing Flow

1. **Register & Store:** Upload bytes privately to MinIO (`knowledge-documents/{doc_id}/v{ver}_{checksum[:8]}.{ext}`), create `SourceDocument`, `DocumentVersion`, and `IngestionJob` (`QUEUED`).
2. **Extract Embedded Text:** Extract text per page cleanly using `pymupdf`.
3. **Conditional Tamil + English OCR:** Only pages whose extracted text length is under 40 characters are rasterized (`dpi=200`), grayscale-contrast-normalized via Pillow, and OCRed with `tesseract-ocr` (`lang="tam+eng"`). Mean OCR word confidence `< 65%` sets `low_confidence_flag=True`.
4. **Unicode & Language Normalization:** Normalize all extracted Tamil and English strings to Unicode NFC (`unicodedata.normalize("NFC", ...)`), strip zero-width clutter, and classify page language (`en`, `ta`, or `both`).
5. **AI Classification & Syllabus Structuring:** If `GEMINI_API_KEY` is configured, classify exam/type/year/subject and extract syllabus JSON strictly inside `<UNTRUSTED_DOCUMENT>` delimiters. If unconfigured or rate-limited, defer AI enrichment without losing extracted text or chunks (`ai_classification_uncertain=True`).
6. **Chunking:** Clear prior chunks for the `document_version_id` (guaranteeing safe retry idempotency) and build overlapping chunks (`KNOWLEDGE_CHUNK_SIZE=700`, `KNOWLEDGE_CHUNK_OVERLAP=100`).
7. **Embedding Generation:** Batch-generate 768-dimensional vectors using `gemini-embedding-001` (`GEMINI_EMBEDDING_BATCH_SIZE=32`, `task_type="RETRIEVAL_DOCUMENT"`) when `GEMINI_API_KEY` is configured.
8. **Ready for Human Review:** Mark `processing_status = READY_FOR_REVIEW` with `verification_status = PENDING_REVIEW` and `publication_status = DRAFT`.

## 3. Operations & Zero-Downtime Re-Indexing

- **Queue Dispatch:** Uploads enqueue `ingest_document_task` on Celery + Redis (falling back cleanly to inline async execution if the broker is unreachable or `POST /admin/knowledge/documents/{id}/process` is invoked).
- **Retry / Cancel:** `POST /admin/knowledge/jobs/{job_id}/retry` increments `retry_count` and re-runs idempotently without duplicating pages or chunks; `/cancel` sets `cancel_requested=True`.
- **Zero-Downtime Re-index:** `POST /admin/knowledge/documents/{document_id}/reindex` creates a fresh `DocumentVersion` (`version_number + 1`) and processes it cleanly; existing active vectors remain intact until administrators verify & publish the re-indexed version.
