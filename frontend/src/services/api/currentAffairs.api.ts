import { API_BASE_URL, request, toQueryString } from "@/services/api/http";
import type {
  ApiSuccessResponse,
  NotificationItem,
  NotificationListResponse,
} from "@/types";

export const currentAffairsApi = {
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

  async currentAffairsList(category?: string, search?: string): Promise<Array<Record<string, unknown>>> {
    return request(`/current-affairs/articles${toQueryString({ category, search })}`);
  },

  async currentAffairsQuizzes(): Promise<Array<Record<string, unknown>>> {
    return request("/current-affairs/quizzes");
  },

  currentAffairsMonthlyPdfUrl(year: number, month: number, language = "en"): string {
    return `${API_BASE_URL}/current-affairs/compilations/${year}/${month}/pdf?language=${encodeURIComponent(language)}`;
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

  async adminCurrentAffairsReviewArticle(
    articleId: string,
    decision: string,
    publish: boolean
  ): Promise<Record<string, unknown>> {
    return request(`/admin/current-affairs/articles/${articleId}/review`, {
      method: "POST",
      body: JSON.stringify({ decision, publish }),
    });
  },
};
