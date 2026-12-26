import type { KnowledgeSearchResultItem } from "@/types/knowledge";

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
