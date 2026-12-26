import { request } from "@/services/api/http";
import type {
  AdminSyllabusVersionDetail,
  ApiSuccessResponse,
  ExamCategory,
  ExamPaper,
  ExamPost,
  ExamStage,
  ExamSyllabusPayload,
  SourceDocument,
  SubjectItem,
  SubtopicItem,
  SyllabusDiffResponse,
  SyllabusMappingItem,
  SyllabusVersionSummary,
  TopicItem,
  UnitItem,
} from "@/types";

export const syllabusApi = {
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
};
