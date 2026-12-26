import { request, toQueryString } from "@/services/api/http";
import type {
  AdminContentDashboard,
  ApiSuccessResponse,
  BookmarkItem,
  BulkGenerationJob,
  ContentFeedbackItem,
  FlashcardDeck,
  LearningContentCategory,
  OfficialAnswerKey,
  PaginatedData,
  PersonalNote,
  PreviousYearPaper,
  PYQQuestion,
  PYQTrendsReport,
  QuestionExplanation,
  ReadingProgressItem,
  StudentHighlight,
  StudentLearningDashboard,
  StudyMaterialDetail,
  StudyMaterialSummary,
  StudyMaterialVersion,
  SyllabusCoverageRow,
  UnifiedLearningSearchResult,
} from "@/types";

export const learningApi = {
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
    const res = await request<ApiSuccessResponse<PaginatedData<StudyMaterialSummary>>>(
      `/study-materials${toQueryString(params)}`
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
    const res = await request<ApiSuccessResponse<StudyMaterialSummary[]>>(
      `/revision-materials${toQueryString(params)}`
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
    const res = await request<ApiSuccessResponse<PaginatedData<PreviousYearPaper>>>(
      `/previous-papers${toQueryString(params)}`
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

  async adminGetContentDashboard(): Promise<AdminContentDashboard> {
    const res = await request<ApiSuccessResponse<AdminContentDashboard>>("/admin/content/dashboard");
    return res.data;
  },

  async adminGetSyllabusCoverage(params: {
    exam_category_id?: string;
    subject_id?: string;
  } = {}): Promise<SyllabusCoverageRow[]> {
    const res = await request<ApiSuccessResponse<SyllabusCoverageRow[]>>(
      `/admin/content/coverage${toQueryString(params)}`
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
    const res = await request<ApiSuccessResponse<PaginatedData<StudyMaterialSummary>>>(
      `/admin/study-materials${toQueryString(params)}`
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
    const res = await request<ApiSuccessResponse<PaginatedData<PreviousYearPaper>>>(
      `/admin/previous-papers${toQueryString(params)}`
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
};
