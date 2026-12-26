import { request, toQueryString } from "@/services/api/http";
import type {
  ApiSuccessResponse,
  DocumentChunk,
  DocumentDetailResponse,
  DocumentPage,
  IngestionJob,
  KnowledgeDashboardMetrics,
  KnowledgeSearchResponse,
  KnowledgeSource,
  PaginatedData,
  RagEvaluationReport,
  SourceDocument,
  SourceSyncResult,
} from "@/types";

export const knowledgeApi = {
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
    const res = await request<ApiSuccessResponse<PaginatedData<SourceDocument>>>(
      `/admin/knowledge/documents${toQueryString(params)}`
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
};
