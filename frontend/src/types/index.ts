export type RoleName = "SUPER_ADMIN" | "ADMIN" | "CONTENT_MANAGER" | "STUDENT";
export type AccountStatus = "PENDING_APPROVAL" | "APPROVED" | "REJECTED" | "SUSPENDED";
export type PreferredLanguage = "en" | "ta" | "both";

export interface TargetExamination {
  id: string;
  code: string;
  name_en: string;
  name_ta: string;
  description_en: string | null;
  description_ta: string | null;
  is_active: boolean;
  display_order: number;
}

export interface NotificationPreferences {
  email: boolean;
  in_app: boolean;
  security_alerts: boolean;
}

export interface User {
  id: string;
  application_reference: string | null;
  full_name: string;
  email: string;
  mobile_number: string | null;
  profile_photo_url: string | null;
  district: string | null;
  target_examination_id: string | null;
  target_examination: TargetExamination | null;
  preferred_language: PreferredLanguage;
  account_status: AccountStatus;
  is_email_verified: boolean;
  email_verified_at: string | null;
  last_login_at: string | null;
  rejection_reason: string | null;
  mfa_enabled: boolean;
  notification_preferences: NotificationPreferences;
  roles: RoleName[];
  permissions: string[];
  created_at: string;
  updated_at: string;
}

export interface AuthSessionPayload {
  user: User;
  session_id: string;
  expires_in_minutes: number;
  mfa_required: boolean;
  mfa_setup_required: boolean;
}

export interface AccountStatusReport {
  application_reference: string | null;
  full_name: string;
  email: string;
  account_status: AccountStatus;
  is_email_verified: boolean;
  rejection_reason: string | null;
  registered_at: string;
  estimated_approval_time: string | null;
}

export interface ActiveSession {
  id: string;
  device_information: string | null;
  ip_address: string | null;
  remember_me: boolean;
  expires_at: string;
  last_used_at: string | null;
  created_at: string;
  is_current: boolean;
}

export interface ApprovalHistoryItem {
  id: string;
  user_id: string;
  previous_status: string;
  new_status: string;
  action_by: string | null;
  reason: string | null;
  created_at: string;
}

export interface AuditLogItem {
  id: string;
  actor_user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string;
  sanitized_metadata: Record<string, unknown> | null;
  created_at: string;
}

export interface AdminUserDetail {
  user: User;
  approval_history: ApprovalHistoryItem[];
  active_sessions: ActiveSession[];
}

export interface TrendPoint {
  label: string;
  registrations: number;
}

export interface DistributionPoint {
  name: string;
  value: number;
}

export interface AdminDashboardMetrics {
  total_registered_users: number;
  pending_approvals: number;
  approved_students: number;
  rejected_registrations: number;
  suspended_users: number;
  active_sessions: number;
  todays_registrations: number;
  daily_registration_trends: TrendPoint[];
  weekly_registration_trends: TrendPoint[];
  monthly_registration_trends: TrendPoint[];
  status_distribution: DistributionPoint[];
  exam_preference_distribution: DistributionPoint[];
  language_preference_distribution: DistributionPoint[];
}

export interface ApiSuccessResponse<T> {
  success: true;
  data: T;
  message?: string | null;
}

export interface ApiErrorDetail {
  field?: string;
  message: string;
  type?: string;
}

export interface ApiErrorResponse {
  success: false;
  error: {
    code: string;
    message: string;
    status_code: number;
    details?: ApiErrorDetail[] | unknown;
    request_id?: string | null;
  };
}

export interface PaginatedData<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface NotificationItem {
  id: string;
  notification_type: string;
  title: string;
  message: string;
  title_en: string | null;
  title_ta: string | null;
  body_en: string | null;
  body_ta: string | null;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total: number;
  unread_count: number;
}

export interface MfaSetupResponse {
  secret: string;
  provisioning_uri: string;
}

export interface DependencyHealth {
  status: string;
  detail: string;
}

export interface ReadinessReport {
  status: string;
  service: string;
  version: string;
  dependencies: Record<string, DependencyHealth>;
  timestamp: string;
}

// --- Phase 3: Examination Catalog, Syllabus & AI Knowledge Base ---
export interface ExamPost {
  id: string;
  exam_category_id: string;
  post_name_en: string;
  post_name_ta: string;
  notification_reference: string | null;
  description: string | null;
  created_at: string;
}

export interface ExamCategory {
  id: string;
  code: string;
  name_en: string;
  name_ta: string;
  classification: string;
  description_en: string | null;
  description_ta: string | null;
  applicable_posts_summary: string | null;
  eligibility_summary: string | null;
  educational_qualification: string | null;
  age_criteria: string | null;
  official_source_url: string | null;
  status: string;
  last_verified_at: string | null;
  created_at: string;
  updated_at: string;
  posts: ExamPost[];
}

export interface SyllabusVersionSummary {
  id: string;
  exam_category_id: string;
  version_number: string;
  title_en: string;
  title_ta: string;
  notification_reference: string | null;
  official_publication_date: string | null;
  effective_date: string | null;
  applicable_year: number | null;
  source_url: string | null;
  verification_status: string;
  status: string;
  published_at: string | null;
  created_at: string;
}

export interface ExamPaper {
  id: string;
  exam_stage_id: string;
  paper_code: string;
  paper_name_en: string;
  paper_name_ta: string;
  paper_type: string;
  question_count: number | null;
  total_marks: number | null;
  duration_minutes: number | null;
  qualifying_marks: number | null;
  category_qualifying_rules: Record<string, unknown> | null;
  negative_marking_rules: Record<string, unknown> | null;
  merit_ranking_rules: string | null;
  is_eligibility_paper: boolean;
  evaluation_conditions: Record<string, unknown> | null;
  examination_standard: string | null;
  examination_rules: string | null;
  language_options: string[] | null;
  source_reference: string | null;
}

export interface ExamStage {
  id: string;
  syllabus_version_id: string;
  stage_type: string;
  name_en: string;
  name_ta: string;
  stage_order: number;
  description: string | null;
  papers: ExamPaper[];
}

export interface SubtopicItem {
  id: string;
  topic_id?: string;
  title_en: string;
  title_ta: string;
  description_en?: string | null;
  description_ta?: string | null;
  display_order?: number;
  original_language?: string;
  translation_status?: string;
  translation_source?: string;
  translation_verified?: boolean;
}

export interface TopicItem {
  id: string;
  unit_id?: string;
  title_en: string;
  title_ta: string;
  description_en: string | null;
  description_ta: string | null;
  display_order?: number;
  indicative_question_count?: number | null;
  source_page_number?: number | null;
  original_language?: string;
  translation_status?: string;
  translation_source?: string;
  translation_verified?: boolean;
  subtopics: SubtopicItem[];
}

export interface UnitItem {
  id: string;
  subject_id?: string;
  unit_number: number;
  title_en: string;
  title_ta: string;
  description_en: string | null;
  description_ta: string | null;
  topics: TopicItem[];
}

export interface SubjectItem {
  id: string;
  subject_code: string;
  name_en: string;
  name_ta: string;
  description_en: string | null;
  description_ta: string | null;
  status?: string;
  units: UnitItem[];
}

export interface SyllabusMappingItem {
  id: string;
  syllabus_version_id: string;
  exam_paper_id: string | null;
  subject_id: string;
  unit_id: string | null;
  topic_id: string | null;
  subtopic_id: string | null;
  indicative_question_count: number | null;
  is_mandatory_rule: boolean;
  coverage_notes_en: string | null;
  coverage_notes_ta: string | null;
  snapshot_title_en: string | null;
  snapshot_title_ta: string | null;
  source_document_id: string | null;
  source_page_number: number | null;
  display_order: number;
}

export interface ExamSyllabusPayload {
  version: SyllabusVersionSummary | null;
  stages: ExamStage[];
  subjects: SubjectItem[];
}

export interface AdminSyllabusVersionDetail {
  version: SyllabusVersionSummary;
  stages: ExamStage[];
  mappings: SyllabusMappingItem[];
}

export interface SyllabusDiffResponse {
  base_version: { id: string; version_number: string };
  target_version: { id: string; version_number: string };
  added: Array<{ key: string[]; label: string }>;
  removed: Array<{ key: string[]; label: string }>;
  modified: Array<{
    key: string[];
    label: string;
    previous_question_count: number | null;
    new_question_count: number | null;
  }>;
}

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

// --- Phase 4: Structured Study Materials, PYQ Papers, Flashcards & Student Learning Library ---
export interface LearningContentCategory {
  id: string;
  code: string;
  name_en: string;
  name_ta: string;
  description_en: string | null;
  description_ta: string | null;
  default_sections: string[] | null;
  is_system_default: boolean;
  is_active: boolean;
  display_order: number;
}

export interface StudyMaterialSource {
  id: string;
  source_document_id: string | null;
  document_version_id: string | null;
  document_chunk_id: string | null;
  source_page_number: number | null;
  source_url: string | null;
  citation_label: string | null;
}

export interface StudyMaterialVersion {
  id: string;
  study_material_id: string;
  version_number: number;
  content_en: string | null;
  content_ta: string | null;
  structured_sections: Record<string, unknown> | null;
  content_format: string;
  generation_method: string;
  generation_mode: string | null;
  ai_model: string | null;
  ai_metadata: Record<string, unknown> | null;
  insufficient_source_flag: boolean;
  coverage_verified: boolean;
  review_status: string;
  review_notes: string | null;
  published_at: string | null;
  supersedes_version_id: string | null;
  change_description: string | null;
  created_at: string;
  sources: StudyMaterialSource[];
}

export interface StudyMaterialSummary {
  id: string;
  title_en: string;
  title_ta: string | null;
  subject_id: string;
  unit_id: string | null;
  topic_id: string | null;
  subtopic_id: string | null;
  content_type: string;
  difficulty_level: string;
  language: string;
  publication_status: string;
  is_downloadable: boolean;
  current_published_version_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface StudyMaterialDetail extends StudyMaterialSummary {
  versions: StudyMaterialVersion[];
}

export interface PYQOption {
  id: string;
  option_label: string;
  option_text_en: string | null;
  option_text_ta: string | null;
  option_order: number;
}

export interface PYQQuestion {
  id: string;
  previous_year_paper_id: string;
  original_question_number: number;
  question_type: string;
  question_text_en: string | null;
  question_text_ta: string | null;
  original_language: string;
  associated_formula: string | null;
  associated_table: Record<string, unknown> | null;
  source_page_number: number | null;
  subject_id: string | null;
  unit_id: string | null;
  topic_id: string | null;
  difficulty_level: string;
  marks: number | null;
  needs_review_flag: boolean;
  verification_status: string;
  options: PYQOption[];
}

export interface OfficialAnswerKeyItem {
  id: string;
  question_id: string;
  accepted_options: string[];
  is_cancelled: boolean;
  scoring_instructions: string | null;
}

export interface OfficialAnswerKey {
  id: string;
  previous_year_paper_id: string;
  answer_key_type: string;
  version_number: number;
  paper_code_reference: string | null;
  examination_date: string | null;
  source_url: string | null;
  publication_date: string | null;
  scoring_instructions: string | null;
  verification_status: string;
  created_at: string;
  items: OfficialAnswerKeyItem[];
}

export interface QuestionExplanation {
  id: string;
  question_id: string;
  answer_key_id: string | null;
  version_number: number;
  explanation_en: string | null;
  explanation_ta: string | null;
  structured_explanation: Record<string, unknown> | null;
  is_official_model_answer: boolean;
  contradicts_official_key: boolean;
  generation_method: string;
  ai_model: string | null;
  verification_status: string;
  publication_status: string;
  created_at: string;
}

export interface PreviousYearPaper {
  id: string;
  exam_category_id: string;
  exam_stage_id: string | null;
  exam_paper_id: string | null;
  syllabus_version_id: string | null;
  title: string;
  title_ta: string | null;
  examination_year: number | null;
  examination_date: string | null;
  notification_number: string | null;
  paper_code: string | null;
  paper_type: string;
  language: string;
  question_count: number | null;
  total_marks: number | null;
  duration_minutes: number | null;
  source_document_id: string | null;
  source_url: string | null;
  source_authority: string;
  validation_report: Record<string, unknown> | null;
  verification_status: string;
  publication_status: string;
  published_at: string | null;
  created_at: string;
}

export interface PYQTrendsReport {
  total_indexed_papers: number;
  total_verified_questions: number;
  year_range: { min: number; max: number } | null;
  by_year: Array<{ year: string; count: number }>;
  by_subject: Array<{ subject: string; count: number }>;
  topic_frequency: Array<{
    topic_id: string;
    topic_title: string;
    question_count: number;
    paper_appearances: number;
    total_indexed_papers: number;
    insight: string;
  }>;
  repeated_questions: Array<{
    similarity_key: string;
    occurrences: Array<{
      question_id: string;
      paper_title: string;
      year: number | null;
      question_number: number;
      preview: string;
    }>;
  }>;
  methodology_note: string;
}

export interface Flashcard {
  id: string;
  deck_id: string;
  question_en: string;
  question_ta: string | null;
  answer_en: string;
  answer_ta: string | null;
  explanation: string | null;
  difficulty: string;
  source_reference: string | null;
  verification_status: string;
}

export interface FlashcardDeck {
  id: string;
  title: string;
  title_ta: string | null;
  category: string;
  exam_category_id: string | null;
  subject_id: string | null;
  topic_id: string | null;
  language: string;
  publication_status: string;
  verification_status: string;
  created_at: string;
  cards: Flashcard[];
}

export interface BookmarkItem {
  id: string;
  resource_type: string;
  resource_id: string;
  title_snapshot: string | null;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

export interface PersonalNote {
  id: string;
  resource_type: string | null;
  resource_id: string | null;
  topic_id: string | null;
  collection_name: string;
  title: string;
  content: string;
  selected_excerpt: string | null;
  tags: string[] | null;
  is_pinned: boolean;
  created_at: string;
  updated_at: string;
}

export interface StudentHighlight {
  id: string;
  study_material_version_id: string;
  selected_text: string;
  anchor_metadata: Record<string, unknown> | null;
  highlight_color: string;
  annotation: string | null;
  anchor_valid: boolean;
  created_at: string;
}

export interface ReadingProgressItem {
  id: string;
  resource_type: string;
  resource_id: string;
  last_position: Record<string, unknown> | null;
  progress_status: "NOT_STARTED" | "IN_PROGRESS" | "COMPLETED";
  active_reading_seconds: number;
  last_accessed_at: string;
  completed_at: string | null;
}

export interface ContentFeedbackItem {
  id: string;
  student_id: string;
  resource_type: string;
  resource_id: string;
  resource_version: number | null;
  feedback_category: string;
  description: string;
  supporting_reference: string | null;
  resolution_status: string;
  resolution_notes: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface BulkGenerationJob {
  id: string;
  generation_type: string;
  generation_configuration: Record<string, unknown>;
  total_items: number;
  completed_items: number;
  failed_items: number;
  skipped_duplicates: number;
  cancel_requested: boolean;
  status: string;
  token_usage: number;
  estimated_cost: number;
  results_summary: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface StudentLearningDashboard {
  subject_cards: Array<{
    subject_id: string;
    subject_code: string;
    name_en: string;
    name_ta: string;
    total_units: number;
    total_topics: number;
    published_materials: number;
    completed_topics: number;
    progress_percentage: number;
  }>;
  continue_learning: Array<{
    resource_type: string;
    resource_id: string;
    title_en: string;
    progress_status: string;
    last_accessed_at: string;
    active_reading_seconds: number;
  }>;
  recently_added: Array<{
    id: string;
    title_en: string;
    title_ta: string | null;
    content_type: string;
    difficulty_level: string;
    language: string;
  }>;
  quick_revision: Array<{
    id: string;
    title_en: string;
    title_ta: string | null;
    content_type: string;
    language: string;
  }>;
  saved_bookmarks_count: number;
  reading_history_count: number;
  published_pyq_papers_count: number;
  published_flashcard_decks_count: number;
}

export interface AdminContentDashboard {
  kpis: {
    total_study_materials: number;
    published_materials: number;
    draft_materials: number;
    pending_review_materials: number;
    total_previous_year_papers: number;
    verified_question_papers: number;
    available_final_answer_keys: number;
    published_explanations: number;
    total_flashcards: number;
    total_flashcard_decks: number;
    subjects_with_content: number;
    topics_without_materials: number;
    ai_generation_jobs: number;
  };
  charts: {
    materials_by_subject: Array<{ name: string; value: number }>;
    materials_by_language: Array<{ name: string; value: number }>;
    materials_by_status: Array<{ name: string; value: number }>;
    papers_by_year: Array<{ year: string; count: number }>;
  };
}

export interface SyllabusCoverageRow {
  topic_id: string;
  subject_id: string | null;
  subject_name: string;
  unit_title: string;
  topic_title_en: string;
  topic_title_ta: string;
  study_notes_count: number;
  revision_notes_count: number;
  historical_questions_count: number;
  flashcards_decks_count: number;
  has_tamil_content: boolean;
  has_english_content: boolean;
  verification_status: string;
}

export interface UnifiedLearningSearchResult {
  query: string;
  study_materials: Array<{
    id: string;
    title_en: string;
    title_ta: string | null;
    content_type: string;
    language: string;
  }>;
  previous_year_papers: Array<{
    id: string;
    title: string;
    examination_year: number | null;
    paper_code: string | null;
  }>;
  previous_year_questions: Array<{
    id: string;
    paper_id: string;
    question_number: number;
    snippet: string;
  }>;
  flashcard_decks: Array<{
    id: string;
    title: string;
    category: string;
  }>;
  reference_documents: KnowledgeSearchResultItem[];
}

// --- Phase 5: Centralized Question Bank, Mock Examinations, Attempts & Results ---
export interface QuestionOptionItem {
  id?: string;
  option_label: string;
  option_text_en: string | null;
  option_text_ta: string | null;
  display_order?: number;
}

export interface QuestionAnswerKeyItem {
  id: string;
  answer_key_type: string;
  accepted_answers: string[];
  is_cancelled: boolean;
  verification_status: string;
}

export interface QuestionVersionItem {
  id: string;
  question_id: string;
  version_number: number;
  question_text_en: string | null;
  question_text_ta: string | null;
  explanation_en: string | null;
  explanation_ta: string | null;
  default_marks: number;
  negative_marks: number;
  source_reference: string | null;
  verification_status: string;
  published_at: string | null;
  created_at: string;
  options: QuestionOptionItem[];
  answer_keys: QuestionAnswerKeyItem[];
}

export interface QuestionBankItem {
  id: string;
  question_code: string;
  source_type: string;
  exam_category_id: string | null;
  subject_id: string | null;
  topic_id: string | null;
  difficulty_level: string;
  question_type: string;
  original_language: string;
  publication_status: string;
  previous_exam_year: number | null;
  created_at: string;
  updated_at: string;
  versions: QuestionVersionItem[];
}

export interface StudentMockTestSummary {
  id: string;
  test_version_id: string;
  title_en: string;
  title_ta: string | null;
  description: string | null;
  exam_category_id: string | null;
  subject_id: string | null;
  test_type: string;
  difficulty_level: string;
  status: string;
  total_questions: number;
  total_marks: number;
  duration_minutes: number;
  max_attempts: number;
  attempts_used: number;
  active_attempt_id: string | null;
  latest_result: {
    result_id: string;
    total_marks: number;
    maximum_marks: number;
    percentage: number;
  } | null;
  schedules: Array<{
    id: string;
    starts_at: string;
    ends_at: string;
    status: string;
  }>;
}

export interface TestInstructionsPayload {
  test_id: string;
  title_en: string;
  title_ta: string | null;
  test_type: string;
  total_questions: number;
  total_marks: number;
  duration_minutes: number;
  instructions_en: string | null;
  instructions_ta: string | null;
  scoring_configuration: Record<string, unknown>;
  access_configuration: Record<string, unknown>;
  result_release_policy: string;
  sections: Array<{
    id: string;
    section_name_en: string;
    section_name_ta: string | null;
    question_count: number;
    maximum_marks: number;
  }>;
}

export interface AttemptQuestionItem {
  attempt_question_id: string;
  section_id: string | null;
  display_order: number;
  question_type: string;
  marks: number;
  negative_marks: number;
  question_text_en: string | null;
  question_text_ta: string | null;
  media_urls: string[] | null;
  table_data: Record<string, unknown> | null;
  options: QuestionOptionItem[];
  saved_response: {
    selected_options?: string[];
    numerical_value?: string;
    descriptive_text?: string;
  } | null;
  is_marked_for_review: boolean;
  is_visited: boolean;
  response_version: number;
}

export interface AttemptRunnerPayload {
  attempt_id: string;
  test_id: string;
  test_title_en: string;
  test_title_ta: string | null;
  status: string;
  remaining_seconds: number;
  expires_at: string;
  access_configuration: Record<string, unknown>;
  sections: Array<{
    id: string;
    section_name_en: string;
    section_name_ta: string | null;
    section_order: number;
    question_count: number;
  }>;
  questions: AttemptQuestionItem[];
}

export interface ExamResultSummary {
  result_id: string;
  attempt_id: string;
  test_id: string;
  test_title_en: string;
  test_type?: string;
  attempt_number?: number;
  result_version: number;
  total_marks: number | null;
  maximum_marks: number;
  percentage: number | null;
  accuracy: number | null;
  correct_count: number;
  incorrect_count: number;
  unanswered_count: number;
  time_taken_seconds: number;
  qualification_status: string;
  evaluation_status: string;
  published: boolean;
  rank?: number | null;
  sections?: Array<{
    section_id: string;
    section_name: string;
    marks_awarded: number;
    maximum_marks: number;
    accuracy: number;
    qualification_status: string;
  }>;
  created_at?: string;
}

export interface ResultQuestionReviewItem {
  question_number: number;
  question_id: string | null;
  topic_id: string | null;
  subject_id: string | null;
  question_text_en: string | null;
  question_text_ta: string | null;
  options: QuestionOptionItem[];
  student_response: Record<string, unknown> | null;
  correct_answers: string[];
  is_cancelled: boolean;
  evaluation_status: string;
  marks_awarded: number;
  maximum_marks: number;
  explanation_en: string | null;
  explanation_ta: string | null;
  source_reference: string | null;
}

export interface AdminExaminationDashboard {
  kpis: {
    total_examinations: number;
    published_examinations: number;
    scheduled_examinations: number;
    total_questions: number;
    verified_published_questions: number;
    questions_pending_review: number;
    total_attempts: number;
    active_attempts: number;
    completed_attempts: number;
    pending_manual_evaluations: number;
    average_percentage: number;
  };
  charts: {
    questions_by_type: Array<{ name: string; value: number }>;
    questions_by_difficulty: Array<{ name: string; value: number }>;
    tests_by_status: Array<{ name: string; value: number }>;
  };
}
