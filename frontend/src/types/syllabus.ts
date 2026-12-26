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
