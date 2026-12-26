import { request } from "@/services/api/http";

export interface ScanOption {
  label: string;
  text: string;
}

export interface ScanQuestion {
  question_number: number;
  question_text: string;
  options: ScanOption[];
  page_number: number | null;
  extraction_confidence: number | null;
}

export interface ScanExtraction {
  filename: string;
  page_count: number;
  question_count: number;
  ocr_average_confidence: number | null;
  questions: ScanQuestion[];
}

export interface AnswerCheck {
  selected_option: string;
  correct_option: string | null;
  is_correct: boolean | null;
  answer_verified: boolean;
  confidence: number;
  explanation: string;
  sources: Array<{ title: string; url: string; page: number | null; authority: string }>;
  search_providers: string[];
}

export interface ScanPracticeStats {
  questions_attempted: number;
  correct_answers: number;
  accuracy_percentage: number;
  average_ai_confidence: number;
  recent_activity: Array<{ date: string; attempted: number; correct: number }>;
}

export const practiceApi = {
  async extractQuestions(file: File): Promise<ScanExtraction> {
    const form = new FormData();
    form.append("file", file);
    const response = await request<{ data: ScanExtraction }>("/practice-scan/extract", {
      method: "POST",
      body: form,
    });
    return response.data;
  },

  async validateAnswer(question: ScanQuestion, selectedOption: string): Promise<AnswerCheck> {
    const response = await request<{ data: AnswerCheck }>("/practice-scan/answer", {
      method: "POST",
      body: JSON.stringify({
        question_text: question.question_text,
        options: question.options,
        selected_option: selectedOption,
      }),
    });
    return response.data;
  },

  async getStats(): Promise<ScanPracticeStats> {
    const response = await request<{ data: ScanPracticeStats }>("/practice-scan/stats");
    return response.data;
  },
};
