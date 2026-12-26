import { request, toQueryString } from "@/services/api/http";
import type {
  AdminExaminationDashboard,
  ApiSuccessResponse,
  AttemptRunnerPayload,
  ExamResultSummary,
  PaginatedData,
  QuestionBankItem,
  ResultQuestionReviewItem,
  StudentMockTestSummary,
  TestInstructionsPayload,
} from "@/types";

export const examsApi = {
  async getPracticePool(): Promise<{ eligible_questions: number }> {
    const res = await request<ApiSuccessResponse<{ eligible_questions: number }>>("/tests/practice-pool");
    return res.data;
  },
  async listStudentTests(params: {
    test_type?: string;
    exam_category_id?: string;
    search?: string;
  } = {}): Promise<StudentMockTestSummary[]> {
    const res = await request<ApiSuccessResponse<StudentMockTestSummary[]>>(
      `/tests${toQueryString(params)}`
    );
    return res.data;
  },

  async createCustomPracticeTest(payload: {
    previous_year_only?: boolean;
    exam_category_id?: string;
    subject_id?: string;
    topic_ids?: string[];
    question_count: number;
    difficulty_level?: string;
    duration_minutes: number;
  }): Promise<{ id: string; title_en: string; total_questions: number; total_marks: number; duration_minutes: number }> {
    const res = await request<
      ApiSuccessResponse<{ id: string; title_en: string; total_questions: number; total_marks: number; duration_minutes: number }>
    >("/tests/custom", { method: "POST", body: JSON.stringify(payload) });
    return res.data;
  },

  async getTestInstructions(testId: string): Promise<TestInstructionsPayload> {
    const res = await request<ApiSuccessResponse<TestInstructionsPayload>>(
      `/tests/${testId}/instructions`
    );
    return res.data;
  },

  async startTestAttempt(testId: string): Promise<{
    attempt_id: string;
    status: string;
    attempt_number: number;
    started_at: string;
    expires_at: string;
  }> {
    const res = await request<
      ApiSuccessResponse<{
        attempt_id: string;
        status: string;
        attempt_number: number;
        started_at: string;
        expires_at: string;
      }>
    >(`/tests/${testId}/start`, { method: "POST" });
    return res.data;
  },

  async getAttemptQuestions(attemptId: string): Promise<AttemptRunnerPayload> {
    const res = await request<ApiSuccessResponse<AttemptRunnerPayload>>(
      `/attempts/${attemptId}/questions`
    );
    return res.data;
  },

  async getAttemptTimer(attemptId: string): Promise<{
    attempt_id: string;
    status: string;
    remaining_seconds: number;
    expires_at: string;
  }> {
    const res = await request<
      ApiSuccessResponse<{
        attempt_id: string;
        status: string;
        remaining_seconds: number;
        expires_at: string;
      }>
    >(`/attempts/${attemptId}/timer`);
    return res.data;
  },

  async saveAttemptAnswer(
    attemptId: string,
    attemptQuestionId: string,
    payload: {
      response_data?: Record<string, unknown>;
      is_marked_for_review?: boolean;
      response_version: number;
      time_spent_delta?: number;
    }
  ): Promise<{ id: string; response_version: number; is_marked_for_review: boolean; saved_at: string }> {
    const res = await request<
      ApiSuccessResponse<{
        id: string;
        response_version: number;
        is_marked_for_review: boolean;
        saved_at: string;
      }>
    >(`/attempts/${attemptId}/answers/${attemptQuestionId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async logAttemptActivity(
    attemptId: string,
    eventType: string,
    eventMetadata?: Record<string, unknown>
  ): Promise<void> {
    await request<ApiSuccessResponse<{ logged: boolean }>>(`/attempts/${attemptId}/activity`, {
      method: "POST",
      body: JSON.stringify({ event_type: eventType, event_metadata: eventMetadata }),
    });
  },

  async submitAttempt(attemptId: string): Promise<{
    result_id: string;
    attempt_id: string;
    evaluation_status: string;
    published: boolean;
    total_marks: number | null;
    maximum_marks: number;
  }> {
    const res = await request<
      ApiSuccessResponse<{
        result_id: string;
        attempt_id: string;
        evaluation_status: string;
        published: boolean;
        total_marks: number | null;
        maximum_marks: number;
      }>
    >(`/attempts/${attemptId}/submit`, { method: "POST" });
    return res.data;
  },

  async listMyResults(): Promise<ExamResultSummary[]> {
    const res = await request<ApiSuccessResponse<ExamResultSummary[]>>("/results/me");
    return res.data;
  },

  async getMyResultDetail(resultId: string): Promise<ExamResultSummary> {
    const res = await request<ApiSuccessResponse<ExamResultSummary>>(`/results/${resultId}`);
    return res.data;
  },

  async getMyResultReview(resultId: string): Promise<ResultQuestionReviewItem[]> {
    const res = await request<ApiSuccessResponse<ResultQuestionReviewItem[]>>(
      `/results/${resultId}/review`
    );
    return res.data;
  },

  async getTestLeaderboard(testId: string): Promise<
    Array<{
      rank: number;
      display_name: string;
      total_marks: number;
      accuracy: number;
      time_taken_seconds: number;
    }>
  > {
    const res = await request<
      ApiSuccessResponse<
        Array<{
          rank: number;
          display_name: string;
          total_marks: number;
          accuracy: number;
          time_taken_seconds: number;
        }>
      >
    >(`/tests/${testId}/leaderboard`);
    return res.data;
  },

  async listMistakes(): Promise<
    Array<{ id: string; question_id: string; question_code: string; notes: string | null; is_resolved: boolean; created_at: string }>
  > {
    const res = await request<
      ApiSuccessResponse<
        Array<{ id: string; question_id: string; question_code: string; notes: string | null; is_resolved: boolean; created_at: string }>
      >
    >("/mistakes");
    return res.data;
  },

  async addMistake(payload: { question_id: string; attempt_id?: string; notes?: string }): Promise<void> {
    await request<ApiSuccessResponse<{ id: string }>>("/mistakes", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async adminListQuestions(params: {
    subject_id?: string;
    question_type?: string;
    difficulty_level?: string;
    publication_status?: string;
    source_type?: string;
    search?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<PaginatedData<QuestionBankItem>> {
    const res = await request<ApiSuccessResponse<PaginatedData<QuestionBankItem>>>(
      `/admin/questions${toQueryString(params)}`
    );
    return res.data;
  },

  async adminCreateQuestion(payload: {
    question_code?: string;
    source_type?: string;
    exam_category_id?: string;
    subject_id?: string;
    topic_id?: string;
    difficulty_level: string;
    question_type: string;
    question_text_en?: string;
    question_text_ta?: string;
    explanation_en?: string;
    explanation_ta?: string;
    default_marks?: number;
    negative_marks?: number;
    options: Array<{ option_label: string; option_text_en?: string; option_text_ta?: string }>;
    accepted_answers: string[];
    source_reference?: string;
  }): Promise<QuestionBankItem> {
    const res = await request<ApiSuccessResponse<QuestionBankItem>>("/admin/questions", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminReviewQuestion(
    questionId: string,
    decision: "SUBMIT_REVIEW" | "APPROVE" | "REJECT",
    notes?: string
  ): Promise<QuestionBankItem> {
    const res = await request<ApiSuccessResponse<QuestionBankItem>>(
      `/admin/questions/${questionId}/review`,
      { method: "POST", body: JSON.stringify({ decision, notes }) }
    );
    return res.data;
  },

  async adminPublishQuestion(questionId: string, notes?: string): Promise<QuestionBankItem> {
    const res = await request<ApiSuccessResponse<QuestionBankItem>>(
      `/admin/questions/${questionId}/publish`,
      { method: "POST", body: JSON.stringify({ notes }) }
    );
    return res.data;
  },

  async adminImportQuestions(formData: FormData): Promise<{
    id: string;
    total_rows: number;
    imported_count: number;
    duplicate_count: number;
    rejected_count: number;
    status: string;
    validation_report: Record<string, unknown> | null;
    rejected_rows: Array<Record<string, unknown>> | null;
  }> {
    const res = await request<
      ApiSuccessResponse<{
        id: string;
        total_rows: number;
        imported_count: number;
        duplicate_count: number;
        rejected_count: number;
        status: string;
        validation_report: Record<string, unknown> | null;
        rejected_rows: Array<Record<string, unknown>> | null;
      }>
    >("/admin/questions/import", { method: "POST", body: formData });
    return res.data;
  },

  async adminGenerateQuestions(payload: {
    exam_category_id?: string;
    subject_id: string;
    topic_id?: string;
    question_type: string;
    count: number;
    language: string;
    difficulty_level: string;
  }): Promise<{
    id: string;
    generated_count: number;
    failed_count: number;
    status: string;
    error_message: string | null;
  }> {
    const res = await request<
      ApiSuccessResponse<{
        id: string;
        generated_count: number;
        failed_count: number;
        status: string;
        error_message: string | null;
      }>
    >("/admin/questions/generate", { method: "POST", body: JSON.stringify(payload) });
    return res.data;
  },

  async adminBulkApproveQuestions(questionIds: string[], notes?: string): Promise<{ approved_count: number }> {
    const res = await request<ApiSuccessResponse<{ approved_count: number }>>(
      "/admin/questions/bulk-approve",
      { method: "POST", body: JSON.stringify({ question_ids: questionIds, notes }) }
    );
    return res.data;
  },

  async adminGetExaminationsDashboard(): Promise<AdminExaminationDashboard> {
    const res = await request<ApiSuccessResponse<AdminExaminationDashboard>>(
      "/admin/examinations/dashboard"
    );
    return res.data;
  },

  async adminListTests(): Promise<
    Array<{
      id: string;
      title_en: string;
      title_ta: string | null;
      test_type: string;
      difficulty_level: string;
      status: string;
      visibility: string;
      total_questions: number;
      total_marks: number;
      duration_minutes: number;
      updated_at: string;
    }>
  > {
    const res = await request<
      ApiSuccessResponse<
        Array<{
          id: string;
          title_en: string;
          title_ta: string | null;
          test_type: string;
          difficulty_level: string;
          status: string;
          visibility: string;
          total_questions: number;
          total_marks: number;
          duration_minutes: number;
          updated_at: string;
        }>
      >
    >("/admin/tests");
    return res.data;
  },

  async adminCreateTest(payload: {
    title_en: string;
    title_ta?: string;
    description?: string;
    exam_category_id?: string;
    subject_id?: string;
    test_type: string;
    difficulty_level: string;
    visibility?: string;
    is_official_pattern_simulation?: boolean;
    duration_minutes: number;
    instructions_en?: string;
    instructions_ta?: string;
    scoring_configuration?: Record<string, unknown>;
    access_configuration?: Record<string, unknown>;
    result_release_policy?: string;
    question_ids?: string[];
    auto_select_count?: number;
  }): Promise<{ id: string; title_en: string; status: string; total_questions: number; total_marks: number }> {
    const res = await request<
      ApiSuccessResponse<{
        id: string;
        title_en: string;
        status: string;
        total_questions: number;
        total_marks: number;
      }>
    >("/admin/tests", { method: "POST", body: JSON.stringify(payload) });
    return res.data;
  },

  async adminValidateTest(testId: string): Promise<{
    valid: boolean;
    total_questions: number;
    total_marks: number;
    errors: string[];
  }> {
    const res = await request<
      ApiSuccessResponse<{ valid: boolean; total_questions: number; total_marks: number; errors: string[] }>
    >(`/admin/tests/${testId}/validate`, { method: "POST" });
    return res.data;
  },

  async adminPublishTest(testId: string): Promise<{ id: string; status: string }> {
    const res = await request<ApiSuccessResponse<{ id: string; status: string }>>(
      `/admin/tests/${testId}/publish`,
      { method: "POST" }
    );
    return res.data;
  },

  async adminScheduleTest(
    testId: string,
    payload: { starts_at: string; ends_at: string; result_release_at?: string }
  ): Promise<{ id: string; status: string }> {
    const res = await request<ApiSuccessResponse<{ id: string; status: string }>>(
      `/admin/tests/${testId}/schedule`,
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminRegradeTest(testId: string, reason: string): Promise<{ job_id: string; regraded_count: number }> {
    const res = await request<ApiSuccessResponse<{ job_id: string; regraded_count: number }>>(
      `/admin/tests/${testId}/regrade`,
      { method: "POST", body: JSON.stringify({ reason }) }
    );
    return res.data;
  },

  async adminListResults(testId?: string): Promise<
    Array<{
      result_id: string;
      attempt_id: string;
      student_id: string;
      student_ref: string | null;
      student_name: string;
      test_id: string;
      test_title: string;
      attempt_number: number;
      result_version: number;
      submitted_at: string | null;
      total_marks: number;
      maximum_marks: number;
      percentage: number;
      accuracy: number;
      evaluation_status: string;
      qualification_status: string;
      published: boolean;
    }>
  > {
    const qs = testId ? `?test_id=${encodeURIComponent(testId)}` : "";
    const res = await request<
      ApiSuccessResponse<
        Array<{
          result_id: string;
          attempt_id: string;
          student_id: string;
          student_ref: string | null;
          student_name: string;
          test_id: string;
          test_title: string;
          attempt_number: number;
          result_version: number;
          submitted_at: string | null;
          total_marks: number;
          maximum_marks: number;
          percentage: number;
          accuracy: number;
          evaluation_status: string;
          qualification_status: string;
          published: boolean;
        }>
      >
    >(`/admin/results${qs}`);
    return res.data;
  },

  async adminPublishResult(resultId: string): Promise<{ result_id: string }> {
    const res = await request<ApiSuccessResponse<{ result_id: string }>>(
      `/admin/results/${resultId}/publish`,
      { method: "POST" }
    );
    return res.data;
  },
};
