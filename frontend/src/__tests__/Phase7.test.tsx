import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AdminAnalyticsPage } from "../pages/admin/AdminAnalyticsPage";
import { PerformanceAnalyticsPage } from "../pages/student/PerformanceAnalyticsPage";

vi.mock("../lib/api-client", () => ({
  apiClient: {
    analyticsMeSummary: vi.fn().mockResolvedValue({
      insufficient_data: false,
      total_completed_tests: 3,
      average_score: 76.5,
      overall_accuracy: 81.2,
      score_improvement: 8.5,
      score_trend: [{ date: "2026-12-01", test_title: "Group IV Mock 1", score_percentage: 76.5, accuracy: 81.2 }],
      time_vs_accuracy: [{ test_title: "Group IV Mock 1", minutes: 42, accuracy: 81.2 }],
      examination_history: [],
    }),
    analyticsMeSubjects: vi.fn().mockResolvedValue([]),
    analyticsMeTopicMastery: vi.fn().mockResolvedValue([]),
    analyticsMeSyllabusProgress: vi.fn().mockResolvedValue({
      overall_syllabus_completion: 40,
      available_content_completion: 60,
      topics_completed: 4,
      total_topics: 10,
      available_content_topics: 6,
      subjects: [],
    }),
    analyticsMeActivityCalendar: vi.fn().mockResolvedValue({ streak: { current_streak: 4, longest_streak: 7 }, days: [] }),
    analyticsMeReports: vi.fn().mockResolvedValue([]),
    adminAnalyticsDashboard: vi.fn().mockResolvedValue({
      kpis: {
        total_approved_students: 25,
        students_with_completed_examinations: 12,
        average_normalized_score: 72.4,
        average_objective_accuracy: 78.1,
      },
    }),
    adminAnalyticsStudents: vi.fn().mockResolvedValue([]),
    adminAnalyticsCohorts: vi.fn().mockResolvedValue([]),
    adminAnalyticsContentEffectiveness: vi.fn().mockResolvedValue([]),
    adminAnalyticsQuestionQuality: vi.fn().mockResolvedValue([]),
    adminAnalyticsDataQuality: vi.fn().mockResolvedValue({ checks: [] }),
  },
}));

describe("TNPSC AI Academy Phase 7 UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders PerformanceAnalyticsPage with real KPIs and filters", async () => {
    render(
      <MemoryRouter>
        <PerformanceAnalyticsPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("Performance Analytics & Learning Intelligence")).toBeInTheDocument();
      expect(screen.getByText("76.5%")).toBeInTheDocument();
      expect(screen.getByText("81.2%")).toBeInTheDocument();
    });
  });

  it("renders AdminAnalyticsPage executive intelligence KPIs", async () => {
    render(
      <MemoryRouter>
        <AdminAnalyticsPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("Administrator Student & Learning Intelligence")).toBeInTheDocument();
      expect(screen.getByText("25")).toBeInTheDocument();
      expect(screen.getByText("72.4%")).toBeInTheDocument();
    });
  });
});
