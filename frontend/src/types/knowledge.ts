export interface SourceDocument {
  id: string;
  source_id: string | null;
  exam_category_id: string | null;
  subject_id: string | null;
  title: string;
  title_ta: string | null;
  description: string | null;
  document_type: string;
  original_language: string;
  source_authority: string;
  source_url: string | null;
  notification_number: string | null;
  publication_date: string | null;
  examination_year: number | null;
  file_size: number;
  mime_type: string;
  checksum: string;
  processing_status: string;
  verification_status: string;
  publication_status: string;
  translation_status: string;
  translation_source: string;
  ocr_avg_confidence: number | null;
  ai_structured_data: Record<string, unknown> | null;
  ai_classification_uncertain: boolean;
  review_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentPage {
  id: string;
  page_number: number;
  extracted_text: string;
  extraction_method: string;
  ocr_confidence: number | null;
  low_confidence_flag: boolean;
  has_tables: boolean;
  has_images: boolean;
  extraction_status: string;
}

export interface DocumentChunk {
  id: string;
  chunk_index: number;
  content: string;
  start_page: number | null;
  end_page: number | null;
  section_title: string | null;
  language: string;
  token_count: number;
  content_checksum: string;
}

export interface IngestionJob {
  id: string;
  document_version_id: string;
  job_type: string;
  status: string;
  progress_percentage: number;
  current_step: string;
  total_pages: number;
  processed_pages: number;
  generated_chunks: number;
  generated_embeddings: number;
  retry_count: number;
  cancel_requested: boolean;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface DocumentReviewHistoryItem {
  id: string;
  previous_status: string;
  new_status: string;
  review_notes: string | null;
  created_at: string;
}

export interface DocumentDetailResponse {
  document: SourceDocument;
  latest_version_number: number;
  latest_job: IngestionJob | null;
  review_history: DocumentReviewHistoryItem[];
}

export interface KnowledgeSource {
  id: string;
  source_name: string;
  source_url: string;
  allowed_domain: string;
  source_authority: string;
  synchronization_enabled: boolean;
  synchronization_schedule: string | null;
  last_synced_at: string | null;
  last_sync_summary: Record<string, unknown> | null;
  status: string;
}

export interface SourceSyncResult {
  id: string;
  status: string;
  discovered_count: number;
  downloaded_count: number;
  skipped_duplicate_count: number;
  failed_count: number;
  details: Record<string, unknown> | null;
}

export interface KnowledgeDashboardMetrics {
  kpis: {
    total_source_documents: number;
    official_tnpsc_documents: number;
    published_documents: number;
    pending_review_documents: number;
    processing_documents: number;
    failed_documents: number;
    total_syllabus_versions: number;
    total_subjects: number;
    total_topics: number;
    total_knowledge_chunks: number;
    active_vector_embeddings: number;
    gemini_requests: number;
    gemini_token_usage: number;
  };
  gemini_status: {
    status: string;
    detail?: string;
    configured?: boolean;
    model?: string;
    embedding_model?: string;
  };
  charts: {
    documents_by_examination: Array<{ name: string; value: number }>;
    documents_by_category: Array<{ name: string; value: number }>;
    documents_by_language: Array<{ name: string; value: number }>;
    processing_status_distribution: Array<{ name: string; value: number }>;
    content_verification_distribution: Array<{ name: string; value: number }>;
    document_ingestion_trends: Array<{ label: string; count: number }>;
    ai_request_trends: Array<{ label: string; count: number }>;
    embedding_generation_trends: Array<{ label: string; count: number }>;
  };
}

export interface KnowledgeSearchResultItem {
  chunk_id: string;
  document_id: string;
  document_title: string;
  relevant_text: string;
  page_number: number | null;
  section_title: string | null;
  examination_category: string | null;
  subject: string | null;
  language: string;
  document_version: number;
  relevance_score: number;
  verification_status: string;
  publication_status: string;
  source_authority: string;
}

export interface KnowledgeSearchResponse {
  query: string;
  detected_language: string;
  mode_used: string;
  result_count: number;
  response_time_ms: number;
  results: KnowledgeSearchResultItem[];
  grounded_answer: string | null;
  evidence_supported: boolean;
}

export interface RagEvaluationReport {
  total_cases: number;
  recall_at_k: number;
  mrr: number;
  k: number;
  details: Array<{
    case_id: string;
    question: string;
    language: string;
    rank_found: number | null;
    hit: boolean;
  }>;
}
