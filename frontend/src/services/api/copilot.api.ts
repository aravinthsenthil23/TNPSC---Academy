import {
  API_BASE_URL,
  ApiClientError,
  parseJsonSafely,
  request,
  toQueryString,
} from "@/services/api/http";
import type { ApiErrorResponse } from "@/types";

export const copilotApi = {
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
    const qs = toQueryString({
      search: params?.search,
      archived: params?.archived !== undefined ? String(params.archived) : undefined,
      pinned_only: params?.pinned_only ? "true" : undefined,
    });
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
    const res = await fetch(`${API_BASE_URL}/copilot/chat/stream`, {
      method: "POST",
      credentials: "omit",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal,
    });
    if (!res.ok || !res.body) {
      const errText = await res.text().catch(() => "");
      const errBody = parseJsonSafely(errText) as ApiErrorResponse | null;
      throw new ApiClientError(
        errBody?.error?.message || `Streaming failed (${res.status})`,
        res.status,
        errBody?.error?.code || "STREAM_ERROR",
        errBody?.error?.details
      );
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
};
