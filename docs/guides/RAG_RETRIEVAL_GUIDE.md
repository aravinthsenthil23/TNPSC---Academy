# TNPSC AI Academy — RAG Retrieval & Citation Guide (Phase 6)

## 1. Hybrid Retrieval Pipeline
Phase 6 reuses and extends `RAGRetrievalService` (`backend/app/services/rag_retrieval_service.py`):
1. **Unicode Normalization:** All Tamil and English queries are NFC-normalized.
2. **Published-Only Enforcement:** Student Copilot queries always pass `allow_unpublished=False`, restricting `SourceDocument` to `verification_status='VERIFIED'` and `publication_status='PUBLISHED'` with active `DocumentEmbedding` rows.
3. **Hybrid Scoring:** Combines `pgvector` cosine similarity (`0.65`) and Tamil/English keyword + phrase matching (`0.35`), deduplicating by `content_checksum`.
4. **Study Material Fallback:** If KB hits `< 3`, `_retrieve_evidence` supplements with published `StudyMaterial` / `StudyMaterialVersion` excerpts.
5. **Private Attachment Isolation:** User-uploaded files (`AIAttachment` / `AIAttachmentChunk`) are retrieved strictly where `AIAttachment.user_id == current_user.id` and are never promoted to the shared knowledge base.

## 2. Citation Reliability
Every retrieved passage is persisted in `ai_message_sources` (`source_document_id`, `document_version_id`, `document_chunk_id`, `source_title`, `source_url`, `source_page_number`, `supporting_passage`, `source_authority`, `relevance_score`) and rendered in `AICopilotPage.tsx` as inline `[1]` badges and expandable cards in the collapsible right panel.
