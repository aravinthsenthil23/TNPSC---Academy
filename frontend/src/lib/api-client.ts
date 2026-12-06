import type {
  AccountStatusReport,
  ActiveSession,
  AdminContentDashboard,
  AdminDashboardMetrics,
  AdminExaminationDashboard,
  AdminSyllabusVersionDetail,
  AdminUserDetail,
  ApiErrorResponse,
  ApiSuccessResponse,
  AttemptRunnerPayload,
  AuditLogItem,
  AuthSessionPayload,
  BookmarkItem,
  BulkGenerationJob,
  ContentFeedbackItem,
  DocumentChunk,
  DocumentDetailResponse,
  DocumentPage,
  ExamCategory,
  ExamPaper,
  ExamPost,
  ExamResultSummary,
  ExamStage,
  ExamSyllabusPayload,
  FlashcardDeck,
  IngestionJob,
  KnowledgeDashboardMetrics,
  KnowledgeSearchResponse,
  KnowledgeSource,
  LearningContentCategory,
  MfaSetupResponse,
  NotificationItem,
  NotificationListResponse,
  NotificationPreferences,
  OfficialAnswerKey,
  PaginatedData,
  PersonalNote,
  PreferredLanguage,
  PreviousYearPaper,
  PYQQuestion,
  PYQTrendsReport,
  QuestionBankItem,
  QuestionExplanation,
  RagEvaluationReport,
  ReadinessReport,
  ReadingProgressItem,
  ResultQuestionReviewItem,
  SourceDocument,
  StudentMockTestSummary,
  SourceSyncResult,
  StudentHighlight,
  StudentLearningDashboard,
  StudyMaterialDetail,
  StudyMaterialSummary,
  StudyMaterialVersion,
  SubjectItem,
  SubtopicItem,
  SyllabusCoverageRow,
  SyllabusDiffResponse,
  SyllabusMappingItem,
  SyllabusVersionSummary,
  TargetExamination,
  TestInstructionsPayload,
  TopicItem,
  UnifiedLearningSearchResult,
  UnitItem,
  User,
} from "@/types";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") || "http://localhost:8000/api/v1";

export class ApiClientError extends Error {
  public readonly statusCode: number;
  public readonly code: string;
  public readonly details?: unknown;

  constructor(message: string, statusCode: number, code = "API_ERROR", details?: unknown) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = statusCode;
    this.code = code;
    this.details = details;
  }
}

function getCsrfTokenFromCookie(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith("tnpsc_csrf_token="));
  return match ? decodeURIComponent(match.split("=")[1] ?? "") : null;
}

let refreshInFlight: Promise<boolean> | null = null;

async function attemptTokenRefresh(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    try {
      const csrf = getCsrfTokenFromCookie();
      const headers = new Headers();
      if (csrf) headers.set("X-CSRF-Token", csrf);
      const res = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers,
      });
      return res.ok;
    } catch {
      return false;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  allowRetry = true
): Promise<T> {
  const headers = new Headers(init.headers);
  const method = (init.method || "GET").toUpperCase();
  const isFormData = typeof FormData !== "undefined" && init.body instanceof FormData;

  if (!isFormData && !headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = getCsrfTokenFromCookie();
    if (csrf && !headers.has("X-CSRF-Token")) {
      headers.set("X-CSRF-Token", csrf);
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      credentials: "include",
      headers,
    });
  } catch {
    throw new ApiClientError(
      "Unable to reach the TNPSC AI Academy server. Verify backend connectivity.",
      0,
      "NETWORK_ERROR"
    );
  }

  if (
    response.status === 401 &&
    allowRetry &&
    !path.startsWith("/auth/login") &&
    !path.startsWith("/auth/refresh") &&
    !path.startsWith("/auth/register")
  ) {
    const refreshed = await attemptTokenRefresh();
    if (refreshed) {
      return request<T>(path, init, false);
    }
  }

  const text = await response.text();
  const parsed = text ? (JSON.parse(text) as Record<string, unknown>) : null;

  if (!response.ok) {
    const errBody = parsed as ApiErrorResponse | null;
    throw new ApiClientError(
      errBody?.error?.message || `Request failed with status ${response.status}`,
      response.status,
      errBody?.error?.code || "HTTP_ERROR",
      errBody?.error?.details
    );
  }

  return parsed as T;
}

export const apiClient = {
  async listExaminations(): Promise<TargetExamination[]> {
    const res = await request<ApiSuccessResponse<TargetExamination[]>>("/examinations", {}, false);
    return res.data;
  },

  async register(payload: {
    full_name: string;
    email: string;
    mobile_number: string;
    password: string;
    confirm_password: string;
    district?: string;
    target_examination_id: string;
    preferred_language: PreferredLanguage;
    accept_terms: boolean;
    accept_privacy: boolean;
  }): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async login(payload: {
    identifier: string;
    password: string;
    remember_me: boolean;
    mfa_code?: string;
  }): Promise<AuthSessionPayload> {
    const res = await request<ApiSuccessResponse<AuthSessionPayload>>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async logout(): Promise<void> {
    await request<ApiSuccessResponse<{ logged_out: boolean }>>("/auth/logout", {
      method: "POST",
    });
  },

  async getMe(): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>("/auth/me");
    return res.data;
  },

  async getAccountStatus(): Promise<AccountStatusReport> {
    const res = await request<ApiSuccessResponse<AccountStatusReport>>("/auth/account-status");
    return res.data;
  },

  async verifyEmail(token: string): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>("/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    });
    return res.data;
  },

  async resendVerification(email?: string): Promise<void> {
    await request<ApiSuccessResponse<{ sent: boolean }>>("/auth/resend-verification", {
      method: "POST",
      body: JSON.stringify(email ? { email } : {}),
    });
  },

  async forgotPassword(email: string): Promise<void> {
    await request<ApiSuccessResponse<{ accepted: boolean }>>("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },

  async resetPassword(payload: {
    token: string;
    new_password: string;
    confirm_password: string;
  }): Promise<void> {
    await request<ApiSuccessResponse<{ reset: boolean }>>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async changePassword(payload: {
    current_password: string;
    new_password: string;
    confirm_password: string;
  }): Promise<void> {
    await request<ApiSuccessResponse<{ changed: boolean }>>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async setupMfa(): Promise<MfaSetupResponse> {
    const res = await request<ApiSuccessResponse<MfaSetupResponse>>("/auth/mfa/setup", {
      method: "POST",
    });
    return res.data;
  },

  async verifyMfa(code: string): Promise<void> {
    await request<ApiSuccessResponse<{ mfa_verified: boolean }>>("/auth/mfa/verify", {
      method: "POST",
      body: JSON.stringify({ code }),
    });
  },

  async updateOwnProfile(payload: {
    full_name?: string;
    email?: string;
    mobile_number?: string;
    district?: string;
    target_examination_id?: string;
    preferred_language?: PreferredLanguage;
    notification_preferences?: NotificationPreferences;
  }): Promise<{ user: User; message?: string | null }> {
    const res = await request<ApiSuccessResponse<User>>("/users/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    return { user: res.data, message: res.message };
  },

  async uploadProfilePhoto(file: File): Promise<User> {
    const form = new FormData();
    form.append("file", file);
    const res = await request<ApiSuccessResponse<User>>("/users/me/profile-photo", {
      method: "POST",
      body: form,
    });
    return res.data;
  },

  async listMySessions(): Promise<ActiveSession[]> {
    const res = await request<ApiSuccessResponse<ActiveSession[]>>("/users/me/sessions");
    return res.data;
  },

  async revokeMySession(sessionId: string): Promise<void> {
    await request<ApiSuccessResponse<{ revoked: boolean }>>(`/users/me/sessions/${sessionId}`, {
      method: "DELETE",
    });
  },

  async logoutOtherDevices(): Promise<number> {
    const res = await request<ApiSuccessResponse<{ revoked_count: number }>>(
      "/users/me/sessions/logout-others",
      { method: "POST" }
    );
    return res.data.revoked_count;
  },

  // Admin endpoints
  async getAdminDashboard(): Promise<AdminDashboardMetrics> {
    const res = await request<ApiSuccessResponse<AdminDashboardMetrics>>("/admin/dashboard");
    return res.data;
  },

  async listUsers(params: {
    search?: string;
    status?: string;
    role?: string;
    target_examination_id?: string;
    registered_from?: string;
    registered_to?: string;
    sort_by?: string;
    sort_dir?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<PaginatedData<User>> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<PaginatedData<User>>>(`/admin/users${suffix}`);
    return res.data;
  },

  async listPendingUsers(params: {
    search?: string;
    target_examination_id?: string;
    sort_by?: string;
    sort_dir?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<PaginatedData<User>> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<PaginatedData<User>>>(
      `/admin/users/pending${suffix}`
    );
    return res.data;
  },

  async getAdminUserDetail(userId: string): Promise<AdminUserDetail> {
    const res = await request<ApiSuccessResponse<AdminUserDetail>>(`/admin/users/${userId}`);
    return res.data;
  },

  async updateAdminUser(
    userId: string,
    payload: {
      full_name?: string;
      district?: string;
      target_examination_id?: string;
      preferred_language?: PreferredLanguage;
      roles?: string[];
    }
  ): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>(`/admin/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async approveUser(userId: string, note?: string): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>(`/admin/users/${userId}/approve`, {
      method: "POST",
      body: JSON.stringify({ note: note || null }),
    });
    return res.data;
  },

  async rejectUser(userId: string, reason: string): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>(`/admin/users/${userId}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
    return res.data;
  },

  async bulkApproveUsers(userIds: string[]): Promise<{ approved_ids: string[]; skipped_ids: string[] }> {
    const res = await request<
      ApiSuccessResponse<{ approved_ids: string[]; skipped_ids: string[] }>
    >("/admin/users/bulk-approve", {
      method: "POST",
      body: JSON.stringify({ user_ids: userIds }),
    });
    return res.data;
  },

  async suspendUser(userId: string, reason: string): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>(`/admin/users/${userId}/suspend`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
    return res.data;
  },

  async reactivateUser(userId: string): Promise<User> {
    const res = await request<ApiSuccessResponse<User>>(`/admin/users/${userId}/reactivate`, {
      method: "POST",
    });
    return res.data;
  },

  async revokeUserSession(userId: string, sessionId: string): Promise<void> {
    await request<ApiSuccessResponse<{ revoked: boolean }>>(
      `/admin/users/${userId}/sessions/${sessionId}`,
      { method: "DELETE" }
    );
  },

  async listUserActivity(userId: string): Promise<PaginatedData<AuditLogItem>> {
    const res = await request<ApiSuccessResponse<PaginatedData<AuditLogItem>>>(
      `/admin/users/${userId}/activity`
    );
    return res.data;
  },

  async listAuditLogs(params: { action?: string; limit?: number; offset?: number } = {}): Promise<
    PaginatedData<AuditLogItem>
  > {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<PaginatedData<AuditLogItem>>>(
      `/admin/audit-logs${suffix}`
    );
    return res.data;
  },

  async createExamination(payload: {
    code: string;
    name_en: string;
    name_ta: string;
    description_en?: string;
    display_order?: number;
  }): Promise<TargetExamination> {
    const res = await request<ApiSuccessResponse<TargetExamination>>("/admin/examinations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async getPlatformSetting(key: string): Promise<{ key: string; value: string }> {
    const res = await request<ApiSuccessResponse<{ key: string; value: string }>>(
      `/admin/settings/${key}`
    );
    return res.data;
  },

  async updatePlatformSetting(key: string, value: string): Promise<{ key: string; value: string }> {
    const res = await request<ApiSuccessResponse<{ key: string; value: string }>>(
      `/admin/settings/${key}`,
      { method: "PATCH", body: JSON.stringify({ value }) }
    );
    return res.data;
  },

  // Notifications
  async listNotifications(): Promise<NotificationListResponse> {
    const res = await request<ApiSuccessResponse<NotificationListResponse>>("/notifications");
    return res.data;
  },

  async markNotificationRead(id: string): Promise<NotificationItem> {
    const res = await request<ApiSuccessResponse<NotificationItem>>(`/notifications/${id}/read`, {
      method: "PATCH",
    });
    return res.data;
  },

  async markAllNotificationsRead(): Promise<number> {
    const res = await request<ApiSuccessResponse<{ updated_count: number }>>(
      "/notifications/read-all",
      { method: "POST" }
    );
    return res.data.updated_count;
  },

  async getReadiness(): Promise<ReadinessReport> {
    return request<ReadinessReport>("/ready", {}, false);
  },

  // --- Phase 3: Student Exam Catalog, Syllabus Explorer & Published Knowledge Search ---
  async listPublishedExams(): Promise<ExamCategory[]> {
    const res = await request<ApiSuccessResponse<ExamCategory[]>>("/exams");
    return res.data;
  },

  async getPublishedExam(examId: string): Promise<ExamCategory> {
    const res = await request<ApiSuccessResponse<ExamCategory>>(`/exams/${examId}`);
    return res.data;
  },

  async listExamSyllabusVersions(examId: string): Promise<SyllabusVersionSummary[]> {
    const res = await request<ApiSuccessResponse<SyllabusVersionSummary[]>>(
      `/exams/${examId}/syllabus/versions`
    );
    return res.data;
  },

  async getExamSyllabus(examId: string, versionId?: string): Promise<ExamSyllabusPayload> {
    const qs = versionId ? `?version_id=${encodeURIComponent(versionId)}` : "";
    const res = await request<ApiSuccessResponse<ExamSyllabusPayload>>(`/exams/${examId}/syllabus${qs}`);
    return res.data;
  },

  async getTopicDetail(topicId: string): Promise<TopicItem> {
    const res = await request<ApiSuccessResponse<TopicItem>>(`/topics/${topicId}`);
    return res.data;
  },

  async getTopicResources(topicId: string): Promise<SourceDocument[]> {
    const res = await request<ApiSuccessResponse<SourceDocument[]>>(`/topics/${topicId}/resources`);
    return res.data;
  },

  async searchPublishedKnowledge(payload: {
    query: string;
    language?: string;
    exam_category_id?: string;
    subject_id?: string;
    document_type?: string;
    examination_year?: number;
    source_authority?: string;
    top_k?: number;
    mode?: string;
  }): Promise<KnowledgeSearchResponse> {
    const res = await request<ApiSuccessResponse<KnowledgeSearchResponse>>("/knowledge/search", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  // --- Phase 3: Admin Exam & Syllabus Management ---
  async adminListExams(): Promise<ExamCategory[]> {
    const res = await request<ApiSuccessResponse<ExamCategory[]>>("/admin/exams");
    return res.data;
  },

  async adminCreateExam(payload: {
    code: string;
    name_en: string;
    name_ta: string;
    classification: string;
    description_en?: string;
    description_ta?: string;
    applicable_posts_summary?: string;
    eligibility_summary?: string;
    educational_qualification?: string;
    age_criteria?: string;
    official_source_url?: string;
    status?: string;
  }): Promise<ExamCategory> {
    const res = await request<ApiSuccessResponse<ExamCategory>>("/admin/exams", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminUpdateExam(
    examId: string,
    payload: Partial<ExamCategory>
  ): Promise<ExamCategory> {
    const res = await request<ApiSuccessResponse<ExamCategory>>(`/admin/exams/${examId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminArchiveExam(examId: string): Promise<ExamCategory> {
    const res = await request<ApiSuccessResponse<ExamCategory>>(`/admin/exams/${examId}/archive`, {
      method: "POST",
    });
    return res.data;
  },

  async adminAddExamPost(
    examId: string,
    payload: { post_name_en: string; post_name_ta: string; notification_reference?: string; description?: string }
  ): Promise<ExamPost> {
    const res = await request<ApiSuccessResponse<ExamPost>>(`/admin/exams/${examId}/posts`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminListSyllabusVersions(examCategoryId?: string): Promise<SyllabusVersionSummary[]> {
    const qs = examCategoryId ? `?exam_category_id=${encodeURIComponent(examCategoryId)}` : "";
    const res = await request<ApiSuccessResponse<SyllabusVersionSummary[]>>(
      `/admin/syllabus/versions${qs}`
    );
    return res.data;
  },

  async adminGetSyllabusVersion(versionId: string): Promise<AdminSyllabusVersionDetail> {
    const res = await request<ApiSuccessResponse<AdminSyllabusVersionDetail>>(
      `/admin/syllabus/versions/${versionId}`
    );
    return res.data;
  },

  async adminCreateSyllabusVersion(payload: {
    exam_category_id: string;
    version_number: string;
    title_en: string;
    title_ta: string;
    notification_reference?: string;
    applicable_year?: number;
    source_url?: string;
    supersedes_version_id?: string;
  }): Promise<SyllabusVersionSummary> {
    const res = await request<ApiSuccessResponse<SyllabusVersionSummary>>("/admin/syllabus/versions", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminReviewSyllabusVersion(versionId: string): Promise<SyllabusVersionSummary> {
    const res = await request<ApiSuccessResponse<SyllabusVersionSummary>>(
      `/admin/syllabus/versions/${versionId}/review`,
      { method: "POST" }
    );
    return res.data;
  },

  async adminPublishSyllabusVersion(versionId: string): Promise<SyllabusVersionSummary> {
    const res = await request<ApiSuccessResponse<SyllabusVersionSummary>>(
      `/admin/syllabus/versions/${versionId}/publish`,
      { method: "POST" }
    );
    return res.data;
  },

  async adminCompareSyllabusVersions(
    baseVersionId: string,
    targetVersionId: string
  ): Promise<SyllabusDiffResponse> {
    const res = await request<ApiSuccessResponse<SyllabusDiffResponse>>(
      `/admin/syllabus/versions/compare?base_version_id=${encodeURIComponent(
        baseVersionId
      )}&target_version_id=${encodeURIComponent(targetVersionId)}`
    );
    return res.data;
  },

  async adminCreateStage(
    versionId: string,
    payload: { stage_type: string; name_en: string; name_ta: string; stage_order?: number; description?: string }
  ): Promise<ExamStage> {
    const res = await request<ApiSuccessResponse<ExamStage>>(
      `/admin/syllabus/versions/${versionId}/stages`,
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminCreatePaper(
    stageId: string,
    payload: {
      paper_code: string;
      paper_name_en: string;
      paper_name_ta: string;
      paper_type?: string;
      question_count?: number;
      total_marks?: number;
      duration_minutes?: number;
      qualifying_marks?: number;
      is_eligibility_paper?: boolean;
      examination_standard?: string;
    }
  ): Promise<ExamPaper> {
    const res = await request<ApiSuccessResponse<ExamPaper>>(
      `/admin/syllabus/stages/${stageId}/papers`,
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminListSubjects(): Promise<SubjectItem[]> {
    const res = await request<ApiSuccessResponse<SubjectItem[]>>("/admin/subjects");
    return res.data;
  },

  async adminCreateSubject(payload: {
    subject_code: string;
    name_en: string;
    name_ta: string;
    description_en?: string;
  }): Promise<SubjectItem> {
    const res = await request<ApiSuccessResponse<SubjectItem>>("/admin/subjects", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminCreateUnit(
    subjectId: string,
    payload: { unit_number: number; title_en: string; title_ta: string; description_en?: string }
  ): Promise<UnitItem> {
    const res = await request<ApiSuccessResponse<UnitItem>>(`/admin/subjects/${subjectId}/units`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminCreateTopic(
    unitId: string,
    payload: { title_en: string; title_ta: string; display_order?: number }
  ): Promise<TopicItem> {
    const res = await request<ApiSuccessResponse<TopicItem>>(`/admin/units/${unitId}/topics`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminCreateSubtopic(
    topicId: string,
    payload: { title_en: string; title_ta: string; display_order?: number }
  ): Promise<SubtopicItem> {
    const res = await request<ApiSuccessResponse<SubtopicItem>>(`/admin/topics/${topicId}/subtopics`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminAddSyllabusMapping(
    versionId: string,
    payload: {
      subject_id: string;
      unit_id?: string;
      topic_id?: string;
      subtopic_id?: string;
      exam_paper_id?: string;
      indicative_question_count?: number;
      snapshot_title_en?: string;
      snapshot_title_ta?: string;
      source_page_number?: number;
      display_order?: number;
    }
  ): Promise<SyllabusMappingItem> {
    const res = await request<ApiSuccessResponse<SyllabusMappingItem>>(
      `/admin/syllabus/versions/${versionId}/mappings`,
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  // --- Phase 3: Admin Knowledge Base, Document Library, Review & RAG Playground ---
  async getKnowledgeDashboard(): Promise<KnowledgeDashboardMetrics> {
    const res = await request<ApiSuccessResponse<KnowledgeDashboardMetrics>>(
      "/admin/knowledge/dashboard"
    );
    return res.data;
  },

  async adminListDocuments(params: {
    search?: string;
    document_type?: string;
    exam_category_id?: string;
    language?: string;
    processing_status?: string;
    verification_status?: string;
    publication_status?: string;
    sort_by?: string;
    sort_dir?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<PaginatedData<SourceDocument>> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<PaginatedData<SourceDocument>>>(
      `/admin/knowledge/documents${suffix}`
    );
    return res.data;
  },

  async adminUploadDocument(formData: FormData): Promise<{
    document: SourceDocument;
    version_id: string;
    job: IngestionJob;
  }> {
    const res = await request<
      ApiSuccessResponse<{ document: SourceDocument; version_id: string; job: IngestionJob }>
    >("/admin/knowledge/documents/upload", {
      method: "POST",
      body: formData,
    });
    return res.data;
  },

  async adminImportDocumentUrl(payload: {
    url: string;
    title: string;
    document_type: string;
    exam_category_id?: string;
    subject_id?: string;
    examination_year?: number;
    notification_number?: string;
    process_immediately?: boolean;
  }): Promise<{ document: SourceDocument; job_id: string }> {
    const res = await request<ApiSuccessResponse<{ document: SourceDocument; job_id: string }>>(
      "/admin/knowledge/documents/import-url",
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminGetDocumentDetail(documentId: string): Promise<DocumentDetailResponse> {
    const res = await request<ApiSuccessResponse<DocumentDetailResponse>>(
      `/admin/knowledge/documents/${documentId}`
    );
    return res.data;
  },

  async adminUpdateDocument(
    documentId: string,
    payload: {
      title?: string;
      title_ta?: string;
      description?: string;
      document_type?: string;
      exam_category_id?: string;
      subject_id?: string;
      original_language?: string;
      examination_year?: number;
      notification_number?: string;
      review_notes?: string;
    }
  ): Promise<SourceDocument> {
    const res = await request<ApiSuccessResponse<SourceDocument>>(
      `/admin/knowledge/documents/${documentId}`,
      { method: "PATCH", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminGetDocumentPages(documentId: string): Promise<DocumentPage[]> {
    const res = await request<ApiSuccessResponse<DocumentPage[]>>(
      `/admin/knowledge/documents/${documentId}/pages`
    );
    return res.data;
  },

  async adminGetDocumentChunks(documentId: string): Promise<DocumentChunk[]> {
    const res = await request<ApiSuccessResponse<DocumentChunk[]>>(
      `/admin/knowledge/documents/${documentId}/chunks`
    );
    return res.data;
  },

  async adminProcessDocument(documentId: string): Promise<IngestionJob> {
    const res = await request<ApiSuccessResponse<IngestionJob>>(
      `/admin/knowledge/documents/${documentId}/process`,
      { method: "POST" }
    );
    return res.data;
  },

  async adminReindexDocument(documentId: string): Promise<IngestionJob> {
    const res = await request<ApiSuccessResponse<IngestionJob>>(
      `/admin/knowledge/documents/${documentId}/reindex`,
      { method: "POST" }
    );
    return res.data;
  },

  async adminApproveDocument(documentId: string, notes?: string): Promise<SourceDocument> {
    const res = await request<ApiSuccessResponse<SourceDocument>>(
      `/admin/knowledge/documents/${documentId}/approve`,
      { method: "POST", body: JSON.stringify({ notes }) }
    );
    return res.data;
  },

  async adminRejectDocument(documentId: string, notes: string): Promise<SourceDocument> {
    const res = await request<ApiSuccessResponse<SourceDocument>>(
      `/admin/knowledge/documents/${documentId}/reject`,
      { method: "POST", body: JSON.stringify({ notes }) }
    );
    return res.data;
  },

  async adminPublishDocument(documentId: string, notes?: string): Promise<SourceDocument> {
    const res = await request<ApiSuccessResponse<SourceDocument>>(
      `/admin/knowledge/documents/${documentId}/publish`,
      { method: "POST", body: JSON.stringify({ notes }) }
    );
    return res.data;
  },

  async adminArchiveDocument(documentId: string, notes?: string): Promise<SourceDocument> {
    const res = await request<ApiSuccessResponse<SourceDocument>>(
      `/admin/knowledge/documents/${documentId}/archive`,
      { method: "POST", body: JSON.stringify({ notes }) }
    );
    return res.data;
  },

  async adminSearchPlayground(payload: {
    query: string;
    language?: string;
    exam_category_id?: string;
    subject_id?: string;
    document_type?: string;
    examination_year?: number;
    source_authority?: string;
    top_k?: number;
    mode?: string;
    include_unpublished?: boolean;
    generate_grounded_answer?: boolean;
  }): Promise<KnowledgeSearchResponse> {
    const res = await request<ApiSuccessResponse<KnowledgeSearchResponse>>(
      "/admin/knowledge/search",
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminCreateRagEvalCase(payload: {
    question: string;
    language: string;
    expected_document_id?: string;
    expected_keywords?: string[];
  }): Promise<{ id: string; question: string; language: string }> {
    const res = await request<ApiSuccessResponse<{ id: string; question: string; language: string }>>(
      "/admin/knowledge/eval/cases",
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminRunRagEval(k = 5): Promise<RagEvaluationReport> {
    const res = await request<ApiSuccessResponse<RagEvaluationReport>>(
      `/admin/knowledge/eval?k=${k}`
    );
    return res.data;
  },

  async adminListSources(): Promise<KnowledgeSource[]> {
    const res = await request<ApiSuccessResponse<KnowledgeSource[]>>("/admin/knowledge/sources");
    return res.data;
  },

  async adminCreateSource(payload: {
    source_name: string;
    source_url: string;
    allowed_domain: string;
    source_authority?: string;
    synchronization_enabled?: boolean;
  }): Promise<KnowledgeSource> {
    const res = await request<ApiSuccessResponse<KnowledgeSource>>("/admin/knowledge/sources", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminSyncSource(sourceId: string): Promise<SourceSyncResult> {
    const res = await request<ApiSuccessResponse<SourceSyncResult>>(
      `/admin/knowledge/sources/${sourceId}/sync`,
      { method: "POST" }
    );
    return res.data;
  },

  async adminListJobs(statusFilter?: string): Promise<IngestionJob[]> {
    const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
    const res = await request<ApiSuccessResponse<IngestionJob[]>>(`/admin/knowledge/jobs${qs}`);
    return res.data;
  },

  async adminRetryJob(jobId: string): Promise<IngestionJob> {
    const res = await request<ApiSuccessResponse<IngestionJob>>(
      `/admin/knowledge/jobs/${jobId}/retry`,
      { method: "POST" }
    );
    return res.data;
  },

  async adminCancelJob(jobId: string): Promise<IngestionJob> {
    const res = await request<ApiSuccessResponse<IngestionJob>>(
      `/admin/knowledge/jobs/${jobId}/cancel`,
      { method: "POST" }
    );
    return res.data;
  },

  // --- Phase 4: Student Learning Library, Study Reader, PYQ Papers, Flashcards & Notes ---
  async listLearningCategories(): Promise<LearningContentCategory[]> {
    const res = await request<ApiSuccessResponse<LearningContentCategory[]>>(
      "/learning/categories"
    );
    return res.data;
  },

  async getStudentLearningDashboard(): Promise<StudentLearningDashboard> {
    const res = await request<ApiSuccessResponse<StudentLearningDashboard>>("/learning/dashboard");
    return res.data;
  },

  async unifiedLearningSearch(payload: {
    query: string;
    exam_category_id?: string;
    subject_id?: string;
    content_type?: string;
    year?: number;
    language?: string;
  }): Promise<UnifiedLearningSearchResult> {
    const res = await request<ApiSuccessResponse<UnifiedLearningSearchResult>>(
      "/learning/search",
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async listPublishedStudyMaterials(params: {
    subject_id?: string;
    topic_id?: string;
    content_type?: string;
    difficulty_level?: string;
    language?: string;
    search?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<PaginatedData<StudyMaterialSummary>> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<PaginatedData<StudyMaterialSummary>>>(
      `/study-materials${suffix}`
    );
    return res.data;
  },

  async getPublishedStudyMaterial(materialId: string): Promise<StudyMaterialDetail> {
    const res = await request<ApiSuccessResponse<StudyMaterialDetail>>(
      `/study-materials/${materialId}`
    );
    return res.data;
  },

  async getRelatedStudyMaterials(materialId: string): Promise<StudyMaterialSummary[]> {
    const res = await request<ApiSuccessResponse<StudyMaterialSummary[]>>(
      `/study-materials/${materialId}/related`
    );
    return res.data;
  },

  async listRevisionMaterials(params: {
    subject_id?: string;
    topic_id?: string;
    language?: string;
  } = {}): Promise<StudyMaterialSummary[]> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<StudyMaterialSummary[]>>(
      `/revision-materials${suffix}`
    );
    return res.data;
  },

  async listPublishedPyqPapers(params: {
    exam_category_id?: string;
    examination_year?: number;
    paper_type?: string;
    language?: string;
    search?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<PaginatedData<PreviousYearPaper>> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<PaginatedData<PreviousYearPaper>>>(
      `/previous-papers${suffix}`
    );
    return res.data;
  },

  async getPublishedPyqPaper(paperId: string): Promise<PreviousYearPaper> {
    const res = await request<ApiSuccessResponse<PreviousYearPaper>>(
      `/previous-papers/${paperId}`
    );
    return res.data;
  },

  async getPublishedPyqQuestions(paperId: string): Promise<PYQQuestion[]> {
    const res = await request<ApiSuccessResponse<PYQQuestion[]>>(
      `/previous-papers/${paperId}/questions`
    );
    return res.data;
  },

  async getPublishedPaperAnswerKeys(paperId: string): Promise<OfficialAnswerKey[]> {
    const res = await request<ApiSuccessResponse<OfficialAnswerKey[]>>(
      `/previous-papers/${paperId}/answer-keys`
    );
    return res.data;
  },

  async getPublishedQuestionExplanation(questionId: string): Promise<QuestionExplanation | null> {
    const res = await request<ApiSuccessResponse<QuestionExplanation | null>>(
      `/previous-questions/${questionId}/explanation`
    );
    return res.data;
  },

  async getPyqTrends(examCategoryId?: string): Promise<PYQTrendsReport> {
    const qs = examCategoryId ? `?exam_category_id=${encodeURIComponent(examCategoryId)}` : "";
    const res = await request<ApiSuccessResponse<PYQTrendsReport>>(
      `/previous-questions/trends${qs}`
    );
    return res.data;
  },

  async listPublishedFlashcardDecks(): Promise<FlashcardDeck[]> {
    const res = await request<ApiSuccessResponse<FlashcardDeck[]>>("/flashcards/decks");
    return res.data;
  },

  async submitFlashcardReview(
    flashcardId: string,
    reviewResult: "KNOWN" | "NEEDS_REVISION"
  ): Promise<{ id: string; flashcard_id: string; review_result: string }> {
    const res = await request<
      ApiSuccessResponse<{ id: string; flashcard_id: string; review_result: string }>
    >(`/flashcards/${flashcardId}/review`, {
      method: "POST",
      body: JSON.stringify({ review_result: reviewResult }),
    });
    return res.data;
  },

  async listBookmarks(): Promise<BookmarkItem[]> {
    const res = await request<ApiSuccessResponse<BookmarkItem[]>>("/bookmarks");
    return res.data;
  },

  async createBookmark(payload: {
    resource_type: string;
    resource_id: string;
    title_snapshot?: string;
    metadata_json?: Record<string, unknown>;
  }): Promise<BookmarkItem> {
    const res = await request<ApiSuccessResponse<BookmarkItem>>("/bookmarks", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async deleteBookmark(bookmarkId: string): Promise<void> {
    await request<ApiSuccessResponse<{ deleted: boolean }>>(`/bookmarks/${bookmarkId}`, {
      method: "DELETE",
    });
  },

  async listPersonalNotes(search?: string): Promise<PersonalNote[]> {
    const qs = search ? `?search=${encodeURIComponent(search)}` : "";
    const res = await request<ApiSuccessResponse<PersonalNote[]>>(`/personal-notes${qs}`);
    return res.data;
  },

  async createPersonalNote(payload: {
    title: string;
    content: string;
    collection_name?: string;
    topic_id?: string;
    resource_type?: string;
    resource_id?: string;
    selected_excerpt?: string;
    tags?: string[];
    is_pinned?: boolean;
  }): Promise<PersonalNote> {
    const res = await request<ApiSuccessResponse<PersonalNote>>("/personal-notes", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async updatePersonalNote(
    noteId: string,
    payload: { title?: string; content?: string; collection_name?: string; is_pinned?: boolean }
  ): Promise<PersonalNote> {
    const res = await request<ApiSuccessResponse<PersonalNote>>(`/personal-notes/${noteId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async deletePersonalNote(noteId: string): Promise<void> {
    await request<ApiSuccessResponse<{ deleted: boolean }>>(`/personal-notes/${noteId}`, {
      method: "DELETE",
    });
  },

  async listHighlights(materialId?: string): Promise<StudentHighlight[]> {
    const qs = materialId ? `?material_id=${encodeURIComponent(materialId)}` : "";
    const res = await request<ApiSuccessResponse<StudentHighlight[]>>(`/highlights${qs}`);
    return res.data;
  },

  async createHighlight(payload: {
    study_material_version_id: string;
    selected_text: string;
    highlight_color?: string;
    annotation?: string;
  }): Promise<StudentHighlight> {
    const res = await request<ApiSuccessResponse<StudentHighlight>>("/highlights", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async deleteHighlight(highlightId: string): Promise<void> {
    await request<ApiSuccessResponse<{ deleted: boolean }>>(`/highlights/${highlightId}`, {
      method: "DELETE",
    });
  },

  async listReadingProgress(): Promise<ReadingProgressItem[]> {
    const res = await request<ApiSuccessResponse<ReadingProgressItem[]>>("/learning/progress");
    return res.data;
  },

  async upsertReadingProgress(payload: {
    resource_type: string;
    resource_id: string;
    last_position?: Record<string, unknown>;
    active_seconds_delta?: number;
  }): Promise<ReadingProgressItem> {
    const res = await request<ApiSuccessResponse<ReadingProgressItem>>("/learning/progress", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async markLearningCompleted(payload: {
    resource_type: string;
    resource_id: string;
    last_position?: Record<string, unknown>;
    active_seconds_delta?: number;
  }): Promise<ReadingProgressItem> {
    const res = await request<ApiSuccessResponse<ReadingProgressItem>>("/learning/complete", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async submitContentFeedback(payload: {
    resource_type: string;
    resource_id: string;
    resource_version?: number;
    feedback_category: string;
    description: string;
    supporting_reference?: string;
  }): Promise<ContentFeedbackItem> {
    const res = await request<ApiSuccessResponse<ContentFeedbackItem>>("/content-feedback", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  // --- Phase 4: Admin Study Materials, PYQ Papers, Flashcards, Coverage & Bulk AI ---
  async adminGetContentDashboard(): Promise<AdminContentDashboard> {
    const res = await request<ApiSuccessResponse<AdminContentDashboard>>("/admin/content/dashboard");
    return res.data;
  },

  async adminGetSyllabusCoverage(params: {
    exam_category_id?: string;
    subject_id?: string;
  } = {}): Promise<SyllabusCoverageRow[]> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<SyllabusCoverageRow[]>>(
      `/admin/content/coverage${suffix}`
    );
    return res.data;
  },

  async adminListStudyMaterials(params: {
    subject_id?: string;
    publication_status?: string;
    content_type?: string;
    search?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<PaginatedData<StudyMaterialSummary>> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<PaginatedData<StudyMaterialSummary>>>(
      `/admin/study-materials${suffix}`
    );
    return res.data;
  },

  async adminGetStudyMaterial(materialId: string): Promise<StudyMaterialDetail> {
    const res = await request<ApiSuccessResponse<StudyMaterialDetail>>(
      `/admin/study-materials/${materialId}`
    );
    return res.data;
  },

  async adminCreateStudyMaterial(payload: {
    title_en: string;
    title_ta?: string;
    subject_id: string;
    unit_id?: string;
    topic_id?: string;
    content_type: string;
    difficulty_level?: string;
    language?: string;
    content_en?: string;
    content_ta?: string;
    is_downloadable?: boolean;
  }): Promise<StudyMaterialDetail> {
    const res = await request<ApiSuccessResponse<StudyMaterialDetail>>("/admin/study-materials", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminUpdateStudyMaterial(
    materialId: string,
    payload: {
      title_en?: string;
      title_ta?: string;
      content_type?: string;
      difficulty_level?: string;
      language?: string;
      content_en?: string;
      content_ta?: string;
      change_description?: string;
    }
  ): Promise<StudyMaterialDetail> {
    const res = await request<ApiSuccessResponse<StudyMaterialDetail>>(
      `/admin/study-materials/${materialId}`,
      { method: "PATCH", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminGenerateStudyMaterialDraft(
    materialId: string,
    payload: {
      mode: string;
      language: string;
      difficulty_level?: string;
      preferred_length?: string;
      exam_category_id?: string;
    }
  ): Promise<StudyMaterialVersion> {
    const res = await request<ApiSuccessResponse<StudyMaterialVersion>>(
      `/admin/study-materials/${materialId}/generate`,
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminSubmitStudyMaterialReview(materialId: string, notes?: string): Promise<StudyMaterialDetail> {
    const res = await request<ApiSuccessResponse<StudyMaterialDetail>>(
      `/admin/study-materials/${materialId}/submit-review`,
      { method: "POST", body: JSON.stringify({ notes }) }
    );
    return res.data;
  },

  async adminApproveStudyMaterial(
    materialId: string,
    notes?: string,
    coverageVerified = true
  ): Promise<StudyMaterialDetail> {
    const res = await request<ApiSuccessResponse<StudyMaterialDetail>>(
      `/admin/study-materials/${materialId}/approve`,
      { method: "POST", body: JSON.stringify({ notes, coverage_verified: coverageVerified }) }
    );
    return res.data;
  },

  async adminRejectStudyMaterial(materialId: string, notes: string): Promise<StudyMaterialDetail> {
    const res = await request<ApiSuccessResponse<StudyMaterialDetail>>(
      `/admin/study-materials/${materialId}/reject`,
      { method: "POST", body: JSON.stringify({ notes }) }
    );
    return res.data;
  },

  async adminPublishStudyMaterial(materialId: string, notes?: string): Promise<StudyMaterialDetail> {
    const res = await request<ApiSuccessResponse<StudyMaterialDetail>>(
      `/admin/study-materials/${materialId}/publish`,
      { method: "POST", body: JSON.stringify({ notes }) }
    );
    return res.data;
  },

  async adminArchiveStudyMaterial(materialId: string, notes?: string): Promise<StudyMaterialDetail> {
    const res = await request<ApiSuccessResponse<StudyMaterialDetail>>(
      `/admin/study-materials/${materialId}/archive`,
      { method: "POST", body: JSON.stringify({ notes }) }
    );
    return res.data;
  },

  async adminRestoreStudyMaterialVersion(
    materialId: string,
    versionId: string
  ): Promise<StudyMaterialDetail> {
    const res = await request<ApiSuccessResponse<StudyMaterialDetail>>(
      `/admin/study-materials/${materialId}/restore`,
      { method: "POST", body: JSON.stringify({ version_id: versionId }) }
    );
    return res.data;
  },

  async adminListPyqPapers(params: { limit?: number; offset?: number } = {}): Promise<
    PaginatedData<PreviousYearPaper>
  > {
    const qs = new URLSearchParams();
    if (params.limit) qs.set("limit", String(params.limit));
    if (params.offset) qs.set("offset", String(params.offset));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<PaginatedData<PreviousYearPaper>>>(
      `/admin/previous-papers${suffix}`
    );
    return res.data;
  },

  async adminUploadPyqPaper(formData: FormData): Promise<PreviousYearPaper> {
    const res = await request<ApiSuccessResponse<PreviousYearPaper>>(
      "/admin/previous-papers/upload",
      { method: "POST", body: formData }
    );
    return res.data;
  },

  async adminImportPyqPaper(payload: {
    exam_category_id: string;
    title: string;
    examination_year?: number;
    paper_code?: string;
    paper_type?: string;
    language?: string;
    question_count?: number;
    source_url?: string;
  }): Promise<PreviousYearPaper> {
    const res = await request<ApiSuccessResponse<PreviousYearPaper>>(
      "/admin/previous-papers/import",
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminExtractPyqQuestions(paperId: string): Promise<{
    inserted: number;
    validation_report: Record<string, unknown>;
  }> {
    const res = await request<
      ApiSuccessResponse<{ inserted: number; validation_report: Record<string, unknown> }>
    >(`/admin/previous-papers/${paperId}/extract`, { method: "POST" });
    return res.data;
  },

  async adminListPyqQuestions(paperId: string): Promise<PYQQuestion[]> {
    const res = await request<ApiSuccessResponse<PYQQuestion[]>>(
      `/admin/previous-papers/${paperId}/questions`
    );
    return res.data;
  },

  async adminUpsertAnswerKey(
    paperId: string,
    payload: {
      answer_key_type: string;
      paper_code_reference?: string;
      items: Array<{ question_number: number; accepted_options: string[]; is_cancelled?: boolean }>;
    }
  ): Promise<OfficialAnswerKey> {
    const res = await request<ApiSuccessResponse<OfficialAnswerKey>>(
      `/admin/previous-papers/${paperId}/answer-keys`,
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminGeneratePyqExplanations(paperId: string): Promise<{
    generated_explanations: number;
    flagged_contradictions: number;
  }> {
    const res = await request<
      ApiSuccessResponse<{ generated_explanations: number; flagged_contradictions: number }>
    >(`/admin/previous-papers/${paperId}/generate-explanations`, { method: "POST" });
    return res.data;
  },

  async adminPublishPyqPaper(paperId: string): Promise<PreviousYearPaper> {
    const res = await request<ApiSuccessResponse<PreviousYearPaper>>(
      `/admin/previous-papers/${paperId}/publish`,
      { method: "POST" }
    );
    return res.data;
  },

  async adminAddPyqQuestion(
    paperId: string,
    payload: {
      original_question_number: number;
      question_type?: string;
      question_text_en?: string;
      question_text_ta?: string;
      subject_id?: string;
      unit_id?: string;
      topic_id?: string;
      marks?: number;
      options: Array<{ option_label: string; option_text_en?: string; option_text_ta?: string }>;
    }
  ): Promise<PYQQuestion> {
    const res = await request<ApiSuccessResponse<PYQQuestion>>(
      `/admin/previous-papers/${paperId}/questions`,
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminPublishQuestionExplanation(explanationId: string): Promise<{
    id: string;
    publication_status: string;
  }> {
    const res = await request<ApiSuccessResponse<{ id: string; publication_status: string }>>(
      `/admin/previous-explanations/${explanationId}/publish`,
      { method: "POST" }
    );
    return res.data;
  },

  async adminListFlashcardDecks(): Promise<FlashcardDeck[]> {
    const res = await request<ApiSuccessResponse<FlashcardDeck[]>>("/admin/flashcards/decks");
    return res.data;
  },

  async adminCreateFlashcardDeck(payload: {
    title: string;
    title_ta?: string;
    category: string;
    subject_id?: string;
    topic_id?: string;
    language?: string;
    cards: Array<{ question_en: string; answer_en: string; question_ta?: string; answer_ta?: string }>;
  }): Promise<FlashcardDeck> {
    const res = await request<ApiSuccessResponse<FlashcardDeck>>("/admin/flashcards/decks", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res.data;
  },

  async adminPublishFlashcardDeck(deckId: string): Promise<FlashcardDeck> {
    const res = await request<ApiSuccessResponse<FlashcardDeck>>(
      `/admin/flashcards/decks/${deckId}/publish`,
      { method: "POST" }
    );
    return res.data;
  },

  async adminListBulkGenerationJobs(): Promise<BulkGenerationJob[]> {
    const res = await request<ApiSuccessResponse<BulkGenerationJob[]>>(
      "/admin/content-generation/jobs"
    );
    return res.data;
  },

  async adminCreateBulkGenerationJob(payload: {
    generation_type: string;
    topic_ids: string[];
    content_type: string;
    mode: string;
    language: string;
    difficulty_level?: string;
    preferred_length?: string;
    exam_category_id?: string;
  }): Promise<BulkGenerationJob> {
    const res = await request<ApiSuccessResponse<BulkGenerationJob>>(
      "/admin/content-generation/jobs",
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  async adminCancelBulkGenerationJob(jobId: string): Promise<BulkGenerationJob> {
    const res = await request<ApiSuccessResponse<BulkGenerationJob>>(
      `/admin/content-generation/jobs/${jobId}/cancel`,
      { method: "POST" }
    );
    return res.data;
  },

  async adminListContentFeedback(statusFilter?: string): Promise<ContentFeedbackItem[]> {
    const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
    const res = await request<ApiSuccessResponse<ContentFeedbackItem[]>>(
      `/admin/content/feedback${qs}`
    );
    return res.data;
  },

  async adminResolveContentFeedback(
    feedbackId: string,
    payload: { resolution_status: string; resolution_notes: string }
  ): Promise<ContentFeedbackItem> {
    const res = await request<ApiSuccessResponse<ContentFeedbackItem>>(
      `/admin/content/feedback/${feedbackId}/resolve`,
      { method: "POST", body: JSON.stringify(payload) }
    );
    return res.data;
  },

  // --- Phase 5: Student Mock Tests, CBT Runner, Results & Leaderboards ---
  async listStudentTests(params: {
    test_type?: string;
    exam_category_id?: string;
    search?: string;
  } = {}): Promise<StudentMockTestSummary[]> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<StudentMockTestSummary[]>>(`/tests${suffix}`);
    return res.data;
  },

  async createCustomPracticeTest(payload: {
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

  // --- Phase 5: Admin Question Bank, Mock Tests & Results Management ---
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
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await request<ApiSuccessResponse<PaginatedData<QuestionBankItem>>>(
      `/admin/questions${suffix}`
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

  // ---- Phase 6: AI Copilot & Admin AI Management ----
  async copilotGetModes(): Promise<{
    copilot_enabled: boolean;
    modes: Array<{ id: string; description: string }>;
  }> {
    return request("/copilot/modes");
  },

  async copilotGetSuggestions(): Promise<{
    target_examination: string;
    suggestions: string[];
  }> {
    return request("/copilot/suggestions");
  },

  async copilotGetUsage(): Promise<{
    requests_today: number;
    daily_request_limit: number;
    requests_this_month: number;
    monthly_request_limit: number;
    tokens_today: number;
    daily_token_limit: number;
    tokens_this_month: number;
    monthly_token_limit: number;
  }> {
    return request("/copilot/usage/me");
  },

  async copilotListConversations(params?: {
    search?: string;
    archived?: boolean;
    pinned_only?: boolean;
  }): Promise<
    Array<{
      id: string;
      title: string;
      conversation_type: string;
      preferred_language: string;
      selected_mode: string;
      is_pinned: boolean;
      is_archived: boolean;
      created_at: string;
      updated_at: string;
    }>
  > {
    const q = new URLSearchParams();
    if (params?.search) q.set("search", params.search);
    if (params?.archived !== undefined) q.set("archived", String(params.archived));
    if (params?.pinned_only) q.set("pinned_only", "true");
    const qs = q.toString() ? `?${q.toString()}` : "";
    return request(`/copilot/conversations${qs}`);
  },

  async copilotCreateConversation(payload: {
    title?: string;
    preferred_language?: string;
    selected_mode?: string;
  }): Promise<{
    id: string;
    title: string;
    preferred_language: string;
    selected_mode: string;
    is_pinned: boolean;
    is_archived: boolean;
    created_at: string;
    updated_at: string;
  }> {
    return request("/copilot/conversations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async copilotGetConversation(conversationId: string): Promise<{
    id: string;
    title: string;
    preferred_language: string;
    selected_mode: string;
    is_pinned: boolean;
    is_archived: boolean;
    messages: Array<{
      id: string;
      conversation_id: string;
      parent_message_id: string | null;
      role: string;
      content: string;
      message_status: string;
      model_name: string | null;
      input_tokens: number;
      output_tokens: number;
      latency_ms: number;
      follow_up_suggestions: string[];
      created_at: string;
      sources: Array<{
        id?: string;
        source_title: string;
        source_url?: string | null;
        source_page_number?: number | null;
        supporting_passage?: string | null;
        source_authority?: string | null;
        relevance_score?: number | null;
      }>;
    }>;
  }> {
    return request(`/copilot/conversations/${conversationId}`);
  },

  async copilotUpdateConversation(
    conversationId: string,
    payload: {
      title?: string;
      preferred_language?: string;
      selected_mode?: string;
      is_pinned?: boolean;
      is_archived?: boolean;
    }
  ): Promise<{ id: string; title: string; is_pinned: boolean; is_archived: boolean }> {
    return request(`/copilot/conversations/${conversationId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  async copilotDeleteConversation(conversationId: string): Promise<{ status: string }> {
    return request(`/copilot/conversations/${conversationId}`, { method: "DELETE" });
  },

  async copilotExportConversation(conversationId: string): Promise<Record<string, unknown>> {
    return request(`/copilot/conversations/${conversationId}/export`);
  },

  async copilotChat(payload: {
    message: string;
    conversation_id?: string | null;
    selected_mode?: string;
    preferred_language?: string;
    attachment_ids?: string[];
  }): Promise<{
    request_id: string;
    conversation_id: string;
    conversation_title: string;
    effective_mode: string;
    follow_up_suggestions: string[];
    assistant_message: {
      id: string;
      role: string;
      content: string;
      model_name: string | null;
      sources: Array<{
        source_title: string;
        source_url?: string | null;
        source_page_number?: number | null;
        supporting_passage?: string | null;
        source_authority?: string | null;
      }>;
    };
  }> {
    return request("/copilot/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async copilotStreamChat(
    payload: {
      message: string;
      conversation_id?: string | null;
      selected_mode?: string;
      preferred_language?: string;
      attachment_ids?: string[];
    },
    onEvent: (event: Record<string, unknown>) => void,
    signal?: AbortSignal
  ): Promise<void> {
    const csrf = getCsrfTokenFromCookie();
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (csrf) headers["X-CSRF-Token"] = csrf;
    const res = await fetch(`${API_BASE_URL}/copilot/chat/stream`, {
      method: "POST",
      credentials: "include",
      headers,
      body: JSON.stringify(payload),
      signal,
    });
    if (!res.ok || !res.body) {
      throw new ApiClientError(`Streaming failed (${res.status})`, res.status);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() ?? "";
      for (const block of parts) {
        const dataLine = block
          .split("\n")
          .find((l) => l.startsWith("data: "));
        if (dataLine) {
          try {
            onEvent(JSON.parse(dataLine.slice(6)));
          } catch {
            // ignore partial chunk parse
          }
        }
      }
    }
  },

  async copilotCancelRequest(requestId: string): Promise<{ cancelled: boolean }> {
    return request(`/copilot/requests/${requestId}/cancel`, { method: "POST" });
  },

  async copilotRegenerateMessage(messageId: string): Promise<Record<string, unknown>> {
    return request(`/copilot/messages/${messageId}/regenerate`, { method: "POST" });
  },

  async copilotBranchMessage(messageId: string, newPrompt?: string): Promise<{ id: string; title: string }> {
    return request(`/copilot/messages/${messageId}/branch`, {
      method: "POST",
      body: JSON.stringify({ new_prompt: newPrompt }),
    });
  },

  async copilotFeedbackMessage(
    messageId: string,
    payload: { feedback_type: "HELPFUL" | "UNHELPFUL" | "REPORT_ISSUE"; feedback_comment?: string }
  ): Promise<{ id: string }> {
    return request(`/copilot/messages/${messageId}/feedback`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async copilotSaveNote(messageId: string, title?: string): Promise<{ note_id: string; title: string }> {
    return request(`/copilot/messages/${messageId}/save-note`, {
      method: "POST",
      body: JSON.stringify({ title }),
    });
  },

  async copilotBookmark(messageId: string): Promise<{ bookmark_id: string }> {
    return request(`/copilot/messages/${messageId}/bookmark`, { method: "POST" });
  },

  async copilotUploadAttachment(
    file: File,
    conversationId?: string | null
  ): Promise<{
    id: string;
    original_filename: string;
    mime_type: string;
    file_size: number;
    processing_status: string;
  }> {
    const fd = new FormData();
    fd.append("file", file);
    if (conversationId) fd.append("conversation_id", conversationId);
    return request("/copilot/attachments/upload", { method: "POST", body: fd });
  },

  async copilotListMemory(): Promise<
    Array<{ id: string; memory_type: string; memory_value: string; is_enabled: boolean }>
  > {
    return request("/copilot/memory");
  },

  async copilotCreateMemory(payload: {
    memory_type: string;
    memory_value: string;
  }): Promise<{ id: string; memory_type: string; memory_value: string; is_enabled: boolean }> {
    return request("/copilot/memory", { method: "POST", body: JSON.stringify(payload) });
  },

  async copilotUpdateMemory(
    memoryId: string,
    payload: { memory_value?: string; is_enabled?: boolean }
  ): Promise<{ id: string; is_enabled: boolean }> {
    return request(`/copilot/memory/${memoryId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  async copilotDeleteMemory(memoryId: string): Promise<{ status: string }> {
    return request(`/copilot/memory/${memoryId}`, { method: "DELETE" });
  },

  async copilotStartQuiz(payload: {
    difficulty_level?: string;
    language?: string;
    total_questions?: number;
  }): Promise<{
    quiz_id: string;
    total_questions: number;
    status: string;
    current_question: {
      index: number;
      source: string;
      question_text: string;
      options: Array<{ label: string; text: string }>;
    } | null;
  }> {
    return request("/copilot/quiz/start", { method: "POST", body: JSON.stringify(payload) });
  },

  async copilotAnswerQuiz(
    quizId: string,
    payload: { user_answer: string; request_hint?: boolean }
  ): Promise<Record<string, unknown>> {
    return request(`/copilot/quiz/${quizId}/answer`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async adminAiGetDashboard(): Promise<{
    kpis: Record<string, number>;
    charts: {
      requests_by_model: Array<{ model: string; count: number }>;
      requests_by_operation: Array<{ operation: string; count: number }>;
      errors_by_code: Array<{ error: string; count: number }>;
    };
    model_status: Record<string, unknown>;
  }> {
    return request("/admin/ai/dashboard");
  },

  async adminAiGetSettings(): Promise<Record<string, unknown>> {
    return request("/admin/ai/settings");
  },

  async adminAiUpdateSettings(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/admin/ai/settings", { method: "PATCH", body: JSON.stringify(payload) });
  },

  async adminAiListPrompts(): Promise<
    Array<{
      id: string;
      prompt_key: string;
      prompt_name: string;
      description: string | null;
      active_version_id: string | null;
      versions: Array<{
        id: string;
        version_number: number;
        status: string;
        prompt_content: string;
        created_at: string;
      }>;
    }>
  > {
    return request("/admin/ai/prompts");
  },

  async adminAiCreatePrompt(payload: {
    prompt_key: string;
    prompt_name: string;
    prompt_content: string;
    activate?: boolean;
  }): Promise<{ id: string; prompt_key: string }> {
    return request("/admin/ai/prompts", { method: "POST", body: JSON.stringify(payload) });
  },

  async adminAiActivatePrompt(promptId: string, versionId: string): Promise<{ id: string }> {
    return request(`/admin/ai/prompts/${promptId}/activate`, {
      method: "POST",
      body: JSON.stringify({ version_id: versionId }),
    });
  },

  async adminAiTestPrompt(promptId: string, testInput: string): Promise<{ output: string }> {
    return request(`/admin/ai/prompts/${promptId}/test`, {
      method: "POST",
      body: JSON.stringify({ test_input: testInput }),
    });
  },

  // ---- Phase 7: Student & Admin Performance Analytics ----
  async analyticsMeDashboard(): Promise<Record<string, unknown>> {
    return request("/analytics/me/dashboard");
  },

  async analyticsMeSummary(params?: {
    test_type?: string;
    date_from?: string;
    date_to?: string;
    latest_attempt_only?: boolean;
  }): Promise<Record<string, unknown>> {
    const q = new URLSearchParams();
    if (params?.test_type) q.set("test_type", params.test_type);
    if (params?.date_from) q.set("date_from", params.date_from);
    if (params?.date_to) q.set("date_to", params.date_to);
    if (params?.latest_attempt_only) q.set("latest_attempt_only", "true");
    const qs = q.toString() ? `?${q.toString()}` : "";
    return request(`/analytics/me/summary${qs}`);
  },

  async analyticsMeSubjects(): Promise<Array<Record<string, unknown>>> {
    return request("/analytics/me/subjects");
  },

  async analyticsMeTopicMastery(subjectId?: string): Promise<Array<Record<string, unknown>>> {
    const qs = subjectId ? `?subject_id=${encodeURIComponent(subjectId)}` : "";
    return request(`/analytics/me/mastery${qs}`);
  },

  async analyticsMeSyllabusProgress(): Promise<Record<string, unknown>> {
    return request("/analytics/me/syllabus-progress");
  },

  async analyticsMeActivityCalendar(): Promise<Record<string, unknown>> {
    return request("/analytics/me/activity/calendar");
  },

  async analyticsMeGenerateInsights(): Promise<Array<Record<string, unknown>>> {
    return request("/analytics/me/insights/generate", { method: "POST" });
  },

  async analyticsMeReports(): Promise<Array<Record<string, unknown>>> {
    return request("/analytics/me/reports");
  },

  async analyticsMeGenerateReport(payload: {
    report_type?: string;
    report_format: "pdf" | "xlsx";
    period_days?: number;
  }): Promise<{ id: string; report_type: string; report_format: string }> {
    return request("/analytics/me/reports/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async analyticsMeCompareAttempts(attemptIds: string[]): Promise<Record<string, unknown>> {
    return request("/analytics/me/compare-attempts", {
      method: "POST",
      body: JSON.stringify({ attempt_ids: attemptIds }),
    });
  },

  async adminAnalyticsDashboard(): Promise<Record<string, unknown>> {
    return request("/admin/analytics/dashboard");
  },

  async adminAnalyticsStudents(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/analytics/students");
  },

  async adminAnalyticsCohorts(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/analytics/cohorts");
  },

  async adminAnalyticsContentEffectiveness(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/analytics/content-effectiveness");
  },

  async adminAnalyticsQuestionQuality(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/analytics/question-quality");
  },

  async adminAnalyticsDataQuality(): Promise<Record<string, unknown>> {
    return request("/admin/analytics/data-quality");
  },

  async adminAnalyticsRecalculate(): Promise<{ recalculated_students: number }> {
    return request("/admin/analytics/recalculate", { method: "POST" });
  },

  // ------------------------------------------------------------------
  // Phase 8 — Adaptive Learning, Study Planner, Calendar, Practice & Revision
  // ------------------------------------------------------------------
  async learningProfileGet(): Promise<Record<string, unknown>> {
    return request("/learning/profile");
  },
  async learningProfileSave(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/learning/profile", { method: "POST", body: JSON.stringify(payload) });
  },
  async learningAvailabilityGet(): Promise<Array<Record<string, unknown>>> {
    return request("/learning/availability");
  },
  async learningAvailabilityPut(slots: Array<Record<string, unknown>>): Promise<Array<Record<string, unknown>>> {
    return request("/learning/availability", { method: "PUT", body: JSON.stringify({ slots }) });
  },
  async learningGoalsList(): Promise<Array<Record<string, unknown>>> {
    return request("/learning/goals");
  },
  async learningGoalsCreate(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/learning/goals", { method: "POST", body: JSON.stringify(payload) });
  },
  async learningGoalsUpdate(goalId: string, payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request(`/learning/goals/${goalId}`, { method: "PATCH", body: JSON.stringify(payload) });
  },
  async learningGoalsDelete(goalId: string): Promise<{ deleted: boolean }> {
    return request(`/learning/goals/${goalId}`, { method: "DELETE" });
  },

  async studyPlansList(): Promise<Array<Record<string, unknown>>> {
    return request("/study-plans");
  },
  async studyPlansActive(): Promise<Record<string, unknown> | null> {
    return request("/study-plans/active");
  },
  async studyPlansGenerate(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/study-plans/generate", { method: "POST", body: JSON.stringify(payload) });
  },
  async studyPlansApprove(planId: string): Promise<Record<string, unknown>> {
    return request(`/study-plans/${planId}/approve`, { method: "POST" });
  },
  async studyPlansPause(planId: string): Promise<Record<string, unknown>> {
    return request(`/study-plans/${planId}/pause`, { method: "POST" });
  },
  async studyPlansResume(planId: string): Promise<Record<string, unknown>> {
    return request(`/study-plans/${planId}/resume`, { method: "POST" });
  },
  async studyPlansReplan(planId: string, reason: string): Promise<Record<string, unknown>> {
    return request(`/study-plans/${planId}/replan`, { method: "POST", body: JSON.stringify({ reason }) });
  },
  async studyPlanVersions(planId: string): Promise<Array<Record<string, unknown>>> {
    return request(`/study-plans/${planId}/versions`);
  },
  async studyTasksToday(): Promise<Record<string, unknown>> {
    return request("/study-plans/tasks/today");
  },
  async studyTasksWeek(): Promise<Record<string, unknown>> {
    return request("/study-plans/tasks/week");
  },
  async studyTaskStart(taskId: string): Promise<Record<string, unknown>> {
    return request(`/study-plans/tasks/${taskId}/start`, { method: "POST" });
  },
  async studyTaskComplete(taskId: string, actualDurationMinutes?: number): Promise<Record<string, unknown>> {
    return request(`/study-plans/tasks/${taskId}/complete`, {
      method: "POST",
      body: JSON.stringify({ actual_duration_minutes: actualDurationMinutes ?? null }),
    });
  },
  async studyTaskSkip(taskId: string): Promise<Record<string, unknown>> {
    return request(`/study-plans/tasks/${taskId}/skip`, { method: "POST" });
  },
  async studyTaskReschedule(taskId: string, scheduledStart: string, scheduledEnd: string): Promise<Record<string, unknown>> {
    return request(`/study-plans/tasks/${taskId}/reschedule`, {
      method: "POST",
      body: JSON.stringify({ scheduled_start: scheduledStart, scheduled_end: scheduledEnd }),
    });
  },

  async studyCalendarEvents(startDate?: string, endDate?: string): Promise<Array<Record<string, unknown>>> {
    const qs = new URLSearchParams();
    if (startDate) qs.set("start_date", startDate);
    if (endDate) qs.set("end_date", endDate);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request(`/study-calendar${suffix}`);
  },
  async studyCalendarCreateEvent(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/study-calendar/events", { method: "POST", body: JSON.stringify(payload) });
  },
  studyCalendarExportUrl(): string {
    return "/api/v1/study-calendar/export";
  },

  async adaptiveNextAction(): Promise<Record<string, unknown>> {
    return request("/adaptive-learning/next-action");
  },
  async adaptivePriorities(): Promise<Array<Record<string, unknown>>> {
    return request("/adaptive-learning/priorities");
  },
  async adaptiveKnowledgeGaps(): Promise<Array<Record<string, unknown>>> {
    return request("/adaptive-learning/knowledge-gaps");
  },
  async adaptiveDecisions(): Promise<Array<Record<string, unknown>>> {
    return request("/adaptive-learning/decision-history");
  },

  async adaptivePracticeStart(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/adaptive-practice/start", { method: "POST", body: JSON.stringify(payload) });
  },
  async adaptivePracticeNextQuestion(sessionId: string): Promise<Record<string, unknown>> {
    return request(`/adaptive-practice/${sessionId}/next-question`);
  },
  async adaptivePracticeSubmitAnswer(
    sessionId: string,
    questionVersionId: string,
    selectedOptions: string[],
    timeSpentSeconds = 0
  ): Promise<Record<string, unknown>> {
    return request(`/adaptive-practice/${sessionId}/answer`, {
      method: "POST",
      body: JSON.stringify({
        question_version_id: questionVersionId,
        selected_options: selectedOptions,
        time_spent_seconds: timeSpentSeconds,
      }),
    });
  },
  async adaptivePracticeComplete(sessionId: string): Promise<Record<string, unknown>> {
    return request(`/adaptive-practice/${sessionId}/complete`, { method: "POST" });
  },
  async adaptivePracticeResults(sessionId: string): Promise<Record<string, unknown>> {
    return request(`/adaptive-practice/${sessionId}/results`);
  },

  async revisionDashboard(dailyLimit = 25): Promise<Record<string, unknown>> {
    return request(`/revision/dashboard?daily_limit=${dailyLimit}`);
  },
  async revisionStartSession(limit = 20): Promise<Record<string, unknown>> {
    return request("/revision/sessions/start", {
      method: "POST",
      body: JSON.stringify({ session_type: "DAILY_DUE", limit }),
    });
  },
  async revisionRecordReview(
    scheduleId: string,
    recallRating: "AGAIN" | "HARD" | "GOOD" | "EASY",
    revisionSessionId?: string,
    idempotencyKey?: string
  ): Promise<Record<string, unknown>> {
    return request(`/revision/${scheduleId}/review`, {
      method: "POST",
      body: JSON.stringify({
        recall_rating: recallRating,
        revision_session_id: revisionSessionId ?? null,
        idempotency_key: idempotencyKey ?? null,
      }),
    });
  },
  async revisionPause(scheduleId: string): Promise<Record<string, unknown>> {
    return request(`/revision/${scheduleId}/pause`, { method: "POST" });
  },
  async revisionHistory(): Promise<Array<Record<string, unknown>>> {
    return request("/revision/history");
  },

  async copilotLearningCoach(query: string, language = "en"): Promise<Record<string, unknown>> {
    return request("/copilot/learning-coach", {
      method: "POST",
      body: JSON.stringify({ query, language }),
    });
  },
  async copilotStudyPlanPreview(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/copilot/study-plan-preview", { method: "POST", body: JSON.stringify(payload) });
  },
  async copilotReplanningPreview(planId: string, reason: string): Promise<Record<string, unknown>> {
    return request("/copilot/replanning-preview", {
      method: "POST",
      body: JSON.stringify({ plan_id: planId, reason }),
    });
  },

  async adminAdaptiveDashboard(): Promise<Record<string, unknown>> {
    return request("/admin/adaptive-learning/dashboard");
  },
  async adminAdaptiveConfigs(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/adaptive-learning/configurations");
  },
  async adminAdaptiveCreateConfig(configurationType: string, configurationValues: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/admin/adaptive-learning/configurations", {
      method: "POST",
      body: JSON.stringify({ configuration_type: configurationType, configuration_values: configurationValues }),
    });
  },
  async adminAdaptiveActivateConfig(configId: string): Promise<Record<string, unknown>> {
    return request(`/admin/adaptive-learning/configurations/${configId}/activate`, { method: "POST" });
  },
  async adminStudyPlanTemplates(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/study-plan-templates");
  },
  async adminCreateStudyPlanTemplate(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/admin/study-plan-templates", { method: "POST", body: JSON.stringify(payload) });
  },
  async adminAdaptiveJobs(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/adaptive-learning/jobs");
  },

  // ------------------------------------------------------------------
  // Phase 9 & 10 — Current Affairs, Notification Preferences & Enterprise Admin
  // ------------------------------------------------------------------
  async currentAffairsList(category?: string, search?: string): Promise<Array<Record<string, unknown>>> {
    const qs = new URLSearchParams();
    if (category) qs.set("category", category);
    if (search) qs.set("search", search);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request(`/current-affairs/articles${suffix}`);
  },
  async currentAffairsQuizzes(): Promise<Array<Record<string, unknown>>> {
    return request("/current-affairs/quizzes");
  },
  currentAffairsMonthlyPdfUrl(year: number, month: number, language = "en"): string {
    return `/api/v1/current-affairs/compilations/${year}/${month}/pdf?language=${language}`;
  },
  async adminCurrentAffairsSources(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/current-affairs/sources");
  },
  async adminCurrentAffairsCreateSource(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/admin/current-affairs/sources", { method: "POST", body: JSON.stringify(payload) });
  },
  async adminCurrentAffairsSyncSource(sourceId: string): Promise<Record<string, unknown>> {
    return request(`/admin/current-affairs/sources/${sourceId}/sync`, { method: "POST" });
  },
  async adminCurrentAffairsArticles(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/current-affairs/articles");
  },
  async adminCurrentAffairsCreateArticle(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/admin/current-affairs/articles", { method: "POST", body: JSON.stringify(payload) });
  },
  async adminCurrentAffairsGenerateDraft(articleId: string): Promise<Record<string, unknown>> {
    return request(`/admin/current-affairs/articles/${articleId}/generate-draft`, { method: "POST" });
  },
  async adminCurrentAffairsReviewArticle(articleId: string, decision: string, publish: boolean): Promise<Record<string, unknown>> {
    return request(`/admin/current-affairs/articles/${articleId}/review`, {
      method: "POST",
      body: JSON.stringify({ decision, publish }),
    });
  },
  async notificationPreferencesGet(): Promise<Record<string, unknown>> {
    return request("/notifications/preferences");
  },
  async notificationPreferencesPut(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/notifications/preferences", { method: "PUT", body: JSON.stringify(payload) });
  },
  async adminBroadcastAnnouncement(titleEn: string, bodyEn: string): Promise<Record<string, unknown>> {
    return request("/notifications/announcements", {
      method: "POST",
      body: JSON.stringify({ title_en: titleEn, body_en: bodyEn }),
    });
  },
  async adminEnterpriseExecutiveDashboard(): Promise<Record<string, unknown>> {
    return request("/admin/enterprise/executive-dashboard");
  },
  async adminEnterpriseRolesPermissions(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/enterprise/roles-permissions");
  },
  async adminEnterpriseAuditLogs(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/enterprise/audit-logs");
  },
};
