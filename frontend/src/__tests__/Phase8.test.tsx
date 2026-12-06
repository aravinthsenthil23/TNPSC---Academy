import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AdminAdaptiveLearningPage } from "@/pages/admin/AdminAdaptiveLearningPage";
import { MyLearningPage } from "@/pages/student/MyLearningPage";
import { RevisionCenterPage } from "@/pages/student/RevisionCenterPage";
import { StudyPlannerPage } from "@/pages/student/StudyPlannerPage";
import { apiClient } from "@/lib/api-client";

vi.mock("@/lib/api-client", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/lib/api-client")>();
  return {
    ...mod,
    apiClient: {
      ...mod.apiClient,
      learningProfileGet: vi.fn(),
      adaptiveNextAction: vi.fn(),
      studyTasksToday: vi.fn(),
      studyTasksWeek: vi.fn(),
      learningGoalsList: vi.fn(),
      adaptivePriorities: vi.fn(),
      listExaminations: vi.fn(),
      studyPlansActive: vi.fn(),
      studyPlansList: vi.fn(),
      revisionDashboard: vi.fn(),
      adminAdaptiveDashboard: vi.fn(),
      adminAdaptiveConfigs: vi.fn(),
      adminStudyPlanTemplates: vi.fn(),
    },
  };
});

describe("TNPSC AI Academy Phase 8 UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders MyLearningPage with Next Best Action and Learning Goals", async () => {
    vi.mocked(apiClient.learningProfileGet).mockResolvedValue({
      configured: true,
      profile: {
        target_exam_name: "TNPSC Group IV",
        preparation_level: "INTERMEDIATE",
        daily_available_minutes: 120,
        remaining_calendar_days: 45,
        exam_date_source: "STUDENT_EXPECTED",
      },
    });
    vi.mocked(apiClient.adaptiveNextAction).mockResolvedValue({
      title: "Revise Indian Polity Fundamental Rights",
      reason: "Due spaced repetition item.",
      priority: "HIGH",
      estimated_duration_minutes: 15,
      resource_link: "/dashboard/revision",
    });
    vi.mocked(apiClient.studyTasksToday).mockResolvedValue({
      total_tasks: 2,
      completed_tasks: 1,
      scheduled_minutes: 60,
      tasks: [],
    });
    vi.mocked(apiClient.learningGoalsList).mockResolvedValue([
      {
        id: "g-1",
        goal_type: "MOCK_TESTS",
        title: "Complete 5 Mock Tests",
        target_value: 5,
        current_value: 2,
        progress_percentage: 40,
        status: "ACTIVE",
      },
    ]);
    vi.mocked(apiClient.adaptivePriorities).mockResolvedValue([]);
    vi.mocked(apiClient.listExaminations).mockResolvedValue([]);

    render(
      <MemoryRouter>
        <MyLearningPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("My Learning Academy")).toBeInTheDocument();
      expect(screen.getByText("Revise Indian Polity Fundamental Rights")).toBeInTheDocument();
      expect(screen.getByText("Complete 5 Mock Tests")).toBeInTheDocument();
    });
  });

  it("renders StudyPlannerPage, RevisionCenterPage, and AdminAdaptiveLearningPage", async () => {
    vi.mocked(apiClient.studyTasksToday).mockResolvedValue({
      date: "2026-12-06",
      total_tasks: 1,
      completed_tasks: 0,
      completion_percentage: 0,
      tasks: [
        {
          id: "t-1",
          task_type: "LEARN_TOPIC",
          title: "Study: Constitutional Amendments",
          priority: "HIGH",
          estimated_duration_minutes: 45,
          scheduled_start: "2026-12-06T03:30:00Z",
          scheduled_end: "2026-12-06T04:15:00Z",
          status: "PENDING",
          is_locked: false,
        },
      ],
    });
    vi.mocked(apiClient.studyTasksWeek).mockResolvedValue({ week_start: "2026-12-01", week_end: "2026-12-07", tasks: [] });
    vi.mocked(apiClient.studyPlansActive).mockResolvedValue(null);
    vi.mocked(apiClient.studyPlansList).mockResolvedValue([]);
    vi.mocked(apiClient.revisionDashboard).mockResolvedValue({
      due_today_count: 1,
      overdue_count: 0,
      upcoming_count: 2,
      queue: [
        {
          id: "rev-1",
          resource_type: "CONCEPT",
          resource_id: "c-1",
          title: "Article 356",
          current_interval_days: 1,
          review_count: 0,
          next_review_at: "2026-12-06T00:00:00Z",
          status: "DUE",
        },
      ],
    });
    vi.mocked(apiClient.adminAdaptiveDashboard).mockResolvedValue({
      students_with_profiles: 12,
      active_study_plans: 8,
      average_plan_completion_rate: 64.5,
      adaptive_practice_sessions: 19,
    });
    vi.mocked(apiClient.adminAdaptiveConfigs).mockResolvedValue([]);
    vi.mocked(apiClient.adminStudyPlanTemplates).mockResolvedValue([]);

    render(
      <MemoryRouter>
        <StudyPlannerPage />
        <RevisionCenterPage />
        <AdminAdaptiveLearningPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Study: Constitutional Amendments")).toBeInTheDocument();
      expect(screen.getByText("Article 356")).toBeInTheDocument();
      expect(screen.getByText("Admin Adaptive Learning Governance")).toBeInTheDocument();
    });
  });
});
