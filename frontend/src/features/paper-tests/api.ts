export type Option = { label: string; text: string };
export type Question = {
  id: string;
  question_number: number;
  question_text: string;
  options: Option[];
  section_title?: string;
  page_number?: number;
  extraction_confidence?: number;
  needs_review: boolean;
  missing_option_labels?: string[];
  references_figure?: boolean;
};
export type Paper = {
  document_id: string;
  filename: string;
  page_count: number;
  extraction_status: "PENDING" | "EXTRACTING" | "COMPLETED" | "FAILED";
  processed_pages: number;
  total_pages: number;
  extracted_count: number;
  missing_numbers: number[];
  warnings: string[];
  error_message?: string;
  questions: Question[];
};
export type Answer = { selected_option: string | null; marked_for_review: boolean };
export type Test = {
  mock_test_id: string;
  document_id: string;
  title: string;
  total_questions: number;
  duration_seconds: number;
  remaining_seconds: number | null;
  paused: boolean;
  status: "IN_PROGRESS" | "SUBMITTED" | "EVALUATING" | "EVALUATED" | "EVALUATION_FAILED";
  evaluated_count: number;
  verification_retry_at?: string | null;
  verification_retry_count?: number;
  started_at?: string;
  submitted_at?: string | null;
  questions: (Question & Answer)[];
};
export type ResultQuestion = Question & {
  user_option: string | null;
  correct_option: string | null;
  is_correct: boolean | null;
  verification_status: "PENDING" | "VERIFIED_BY_GOOGLE" | "VERIFIED_BY_VANE" | "VERIFIED_BY_WEB" | "VERIFIED_BY_CALCULATION" | "PROVISIONAL_AI" | "UNVERIFIED";
  confidence: number | null;
  explanation: string | null;
  sources: { title: string; url: string; snippet: string }[];
};
export type Results = Omit<Test, "questions"> & {
  score_correct: number;
  score_incorrect: number;
  score_unanswered: number;
  score_unverified: number;
  accuracy_percentage: number;
  questions: ResultQuestion[];
};

const base = import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") || "/api/v1";

export function originalPageUrl(documentId: string, pageNumber: number) {
  return `${base}/documents/${encodeURIComponent(documentId)}/pages/${pageNumber}`;
}

export function questionFigureUrl(documentId: string, questionId: string) {
  return `${base}/documents/${encodeURIComponent(documentId)}/questions/${encodeURIComponent(questionId)}/figure`;
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(base + path, {
    method,
    headers: body === undefined || body instanceof FormData ? undefined : { "Content-Type": "application/json" },
    body: body instanceof FormData ? body : body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : data.error?.message;
    throw new Error(detail || `Request failed (${response.status}).`);
  }
  return data as T;
}
