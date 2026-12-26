# KNOWLEDGE_BASE_ARCHITECTURE.md — TNPSC AI Academy

## 1. End-to-End Pipeline Architecture

The Phase 3 knowledge base separates untrusted external/uploaded files from student-visible verified study data via private MinIO storage, deterministic processing stages, and mandatory administrator governance:

```text
Official Sources / Admin Upload
  │
  ▼ (SSRF + Domain Allowlist + Magic-Byte + Size + Zip-Bomb + SHA-256 Deduplication)
Private MinIO Object Store (bucket: tnpsc-private-assets, key: knowledge-documents/<id>/vN_<hash>.<ext>)
  │
  ▼ (Celery Task Queue via Redis / Synchronous Fallback)
10-Step Idempotent Ingestion Pipeline (IngestionPipelineService)
  ├─ PyMuPDF (import pymupdf) text extraction + layout metadata
  ├─ Conditional Tesseract OCR (pytesseract, lang="tam+eng") when page text < 40 chars
  ├─ Unicode NFC normalization + bilingual language detection (Tamil Unicode U+0B80–U+0BFF vs English)
  ├─ Server-side Gemini classification & structured JSON extraction (deferred if GEMINI_API_KEY unset)
  ├─ Token-bounded chunking (KNOWLEDGE_CHUNK_SIZE=700, KNOWLEDGE_CHUNK_OVERLAP=100)
  └─ 768-dim pgvector embeddings (gemini-embedding-001, HNSW cosine index ix_document_embeddings_hnsw)
  │
  ▼ Status: READY_FOR_REVIEW (verification_status=PENDING_REVIEW, publication_status=DRAFT)
Split-Screen Admin & Content Manager Review Workspace
  ├─ Content Manager: Edit metadata, inspect OCR confidence flags, Verify/Approve, Reject
  └─ Admin / Super Admin (MANAGE_EXAMS): Publish to Student Portal or Archive (deactivates embeddings)
  │
  ▼ Hard Publication Gate
Student Syllabus Explorer & Hybrid Knowledge Search (VERIFIED + PUBLISHED + is_active=True only)
```

## 2. Database & Vector Indexing Design

- **PostgreSQL 16 Extensions (`infrastructure/postgres/init.sql`):** `vector` (`pgvector`), `pg_trgm`, `uuid-ossp`.
- **Cross-DB Vector Abstraction (`backend/app/db/types.py`):** `EmbeddingVector(768)` compiles to `pgvector.sqlalchemy.Vector(768)` in PostgreSQL and `JSON` in SQLite (allowing isolated fast pytest integration tests while exercising full HNSW indexing in Docker PostgreSQL).
- **Hybrid Retrieval (`backend/app/services/rag_retrieval_service.py`):**
  - Semantic candidate ranking via cosine distance (`document_embeddings.embedding <=> query_vector`).
  - Lexical / Tamil-safe trigram + substring matching via `document_chunks.content` + `ix_document_chunks_content_trgm`.
  - Combined hybrid scoring with metadata filters (`exam_category_id`, `subject_id`, `document_type`, `examination_year`, `source_authority`, `language`).

## 3. Role Separation & Security Controls

- **Student Quarantine:** Unapproved, rejected, queued, failed, and archived documents are never returned by `POST /api/v1/knowledge/search`, `GET /api/v1/knowledge/documents/{id}`, or `GET /api/v1/topics/{id}/resources`.
- **Zero Public Bucket Exposure:** Document previews stream through authenticated API routes (`GET /api/v1/knowledge/documents/{id}/preview` and `/admin/knowledge/documents/{id}/preview`) directly from private MinIO storage.
- **Role Governance:** `CONTENT_MANAGER` (`MANAGE_CONTENT`, `REVIEW_AI_CONTENT`) can ingest, inspect, edit, approve, and reject content, whereas `ADMIN` / `SUPER_ADMIN` (`MANAGE_EXAMS`) authorize public `PUBLISH` transitions and exam/source configuration.
