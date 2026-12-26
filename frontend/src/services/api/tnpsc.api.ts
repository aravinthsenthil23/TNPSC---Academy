import { request, toQueryString } from "@/services/api/http";

export interface TnpscPaperItem {
  id: string;
  exam: string;
  year: number | null;
  paper_name: string;
  subject_code: string | null;
  key_status: string;
  source_type: string | null;
  license_attribution: string | null;
  canonical_url: string | null;
  ingestion_status: string;
  chunks: {
    pending: number;
    done: number;
    failed: number;
    needs_review: number;
  };
}

export interface TnpscQuestionOption {
  label?: string;
  option_label?: string;
  text?: string | Record<string, unknown>;
  text_en?: string | Record<string, unknown>;
  text_ta?: string | Record<string, unknown>;
}

export type TnpscOptionValue = string | Record<string, unknown>;

export interface TnpscQuestionItem {
  id: string;
  slug: string;
  question_en: string | null;
  question_ta: string | null;
  options: Record<string, TnpscOptionValue> | TnpscQuestionOption[] | null;
  correct_option: string | null;
  subject_unit: string | null;
  key_status: string;
  needs_review: boolean;
  review_reasons: string[];
  attributions: Array<{
    exam: string;
    year: number | null;
    paper_name: string;
    license_attribution: string | null;
    canonical_url: string | null;
  }>;
}

export interface TnpscPapersResponse {
  items: TnpscPaperItem[];
  total: number;
}

export interface TnpscQuestionsResponse {
  items: TnpscQuestionItem[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export const tnpscApi = {
  async listTnpscPapers(params: { exam?: string; year?: number } = {}): Promise<TnpscPapersResponse> {
    return request<TnpscPapersResponse>(`/tnpsc/papers${toQueryString(params)}`);
  },

  async listTnpscQuestions(params: {
    exam?: string;
    year?: number;
    paper_id?: string;
    q?: string;
    lang?: "en" | "ta" | "both";
    page?: number;
    limit?: number;
  } = {}): Promise<TnpscQuestionsResponse> {
    return request<TnpscQuestionsResponse>(`/tnpsc/questions${toQueryString(params)}`);
  },

  async getTnpscStats(): Promise<Record<string, unknown>> {
    return request<Record<string, unknown>>("/tnpsc/stats");
  },
};
