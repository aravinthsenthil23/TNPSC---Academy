import { API_BASE_URL, request, toQueryString } from "@/services/api/http";

export const analyticsApi = {
  async analyticsMeDashboard(): Promise<Record<string, unknown>> {
    return request("/analytics/me/dashboard");
  },

  async analyticsMeSummary(params?: {
    test_type?: string;
    date_from?: string;
    date_to?: string;
    latest_attempt_only?: boolean;
  }): Promise<Record<string, unknown>> {
    const qs = toQueryString({
      test_type: params?.test_type,
      date_from: params?.date_from,
      date_to: params?.date_to,
      latest_attempt_only: params?.latest_attempt_only ? "true" : undefined,
    });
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

  analyticsReportDownloadUrl(reportId: string): string {
    return `${API_BASE_URL}/analytics/me/reports/${encodeURIComponent(reportId)}/download`;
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
};
