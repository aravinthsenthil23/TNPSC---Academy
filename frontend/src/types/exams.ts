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
