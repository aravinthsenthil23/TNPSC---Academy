# RAG_EVALUATION_REPORT.md — TNPSC AI Academy

## 1. Evaluation Scope & Live Environment Status

- **Live Gemini API Verification:** With `GEMINI_API_KEY` configured in `.env`, live connectivity was verified via `/api/v1/ready` (`status: "ready"`, `ai_gateway` status `"verified"` for `models/gemini-4-hydrogen` and `models/gemini-embedding-001` at 768 dimensions).
- **Automated Integration Benchmarks (`test_phase3_syllabus_kb_rag.py`):** Hybrid vector + keyword retrieval, Recall@5, and MRR assertions also run deterministically in pytest using mocked 768-dimensional vectors.

## 2. Live PostgreSQL + `pgvector` Retrieval Benchmarks (Official TNPSC PDFs)

Executed on PostgreSQL 16 over the ingested official TNPSC documents (quarantined in `PENDING_REVIEW` / `DRAFT` so queried via admin inspection mode `allow_unpublished=True`):

| Query | Retrieval Mode | Results Returned | Top Ranked Document | Latency |
|---|---|---|---|---|
| `Allowed books for TNPSC departmental examination` | `hybrid_semantic` (live 768-dim `gemini-embedding-001` + keyword) | 5 | `List of Allowed Books` (score `0.8379`) | `2559.48 ms` |
| `Which reference books are allowed for TNPSC departmental examination?` (+ grounded Gemini answer) | `hybrid_semantic` + `gemini-4-hydrogen` | 5 | `evidence_supported: true` | `215139.43 ms` (incl. reasoning synthesis) |
| `TNPSC Regulations age limit qualification` | `keyword_trigram` | 8 | `TNPSC Regulations` | `765.73 ms` |
| `Rules of Procedure departmental examination` | `keyword_trigram` | 8 | `Rules of Procedure` | `176.04 ms` |

> **Note on Baseline Corpus Vectors:** `List of Allowed Books` (`9` chunks, `9` active 768-dim embeddings) was re-indexed end-to-end with live Gemini embeddings; the remaining 5 official TNPSC PDFs (`170` chunks) hold extracted text & chunks and can be embedded on demand via **Re-index** in Document Library.

## 3. Automated Integration Retrieval & Security Results (`test_phase3_syllabus_kb_rag.py`)

Verified assertions passing in pytest:
1. **Unpublished Quarantine:** Searching `/api/v1/knowledge/search` as an approved & verified student prior to Admin publication returned `result_count == 0`.
2. **Bilingual English + Tamil Retrieval:** After Admin `PUBLISH` transitions, `/api/v1/knowledge/search` returned both the uploaded Group I Indian Polity PDF (with `page_number == 1` citation) and the Tamil UTF-8 Unit VIII document (`திருக்குறள்`) accurately.
3. **Recall@5 & MRR:** Running `/api/v1/admin/knowledge/eval?k=5` over the evaluation test case returned `recall_at_k == 1.0` and `mrr == 1.0`.
4. **Archive Vector Deactivation:** Calling `POST /api/v1/admin/knowledge/documents/{id}/archive` set `DocumentEmbedding.is_active = False` across every chunk of all versions of the archived document.
