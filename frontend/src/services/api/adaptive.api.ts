import { API_BASE_URL, request, toQueryString } from "@/services/api/http";

export const adaptiveApi = {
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
    return request(`/study-calendar${toQueryString({ start_date: startDate, end_date: endDate })}`);
  },
  async studyCalendarCreateEvent(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    return request("/study-calendar/events", { method: "POST", body: JSON.stringify(payload) });
  },
  studyCalendarExportUrl(): string {
    return `${API_BASE_URL}/study-calendar/export`;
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

  async adminAdaptiveDashboard(): Promise<Record<string, unknown>> {
    return request("/admin/adaptive-learning/dashboard");
  },
  async adminAdaptiveConfigs(): Promise<Array<Record<string, unknown>>> {
    return request("/admin/adaptive-learning/configurations");
  },
  async adminAdaptiveCreateConfig(
    configurationType: string,
    configurationValues: Record<string, unknown>
  ): Promise<Record<string, unknown>> {
    return request("/admin/adaptive-learning/configurations", {
      method: "POST",
      body: JSON.stringify({
        configuration_type: configurationType,
        configuration_values: configurationValues,
      }),
    });
  },
  async adminAdaptiveActivateConfig(configId: string): Promise<Record<string, unknown>> {
    return request(`/admin/adaptive-learning/configurations/${configId}/activate`, {
      method: "POST",
    });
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
};
