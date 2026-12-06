import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ThemeProvider } from "@/contexts/ThemeContext";
import { AdminCurrentAffairsPage } from "@/pages/admin/AdminCurrentAffairsPage";
import { CurrentAffairsPage } from "@/pages/student/CurrentAffairsPage";
import { StudentSettingsPage } from "@/pages/student/StudentSettingsPage";
import { apiClient } from "@/lib/api-client";

vi.mock("@/lib/api-client", async (importOriginal) => {
  const mod = await importOriginal<typeof import("@/lib/api-client")>();
  return {
    ...mod,
    apiClient: {
      ...mod.apiClient,
      currentAffairsList: vi.fn(),
      currentAffairsQuizzes: vi.fn(),
      notificationPreferencesGet: vi.fn(),
      adminCurrentAffairsSources: vi.fn(),
      adminCurrentAffairsArticles: vi.fn(),
    },
  };
});

describe("TNPSC AI Academy Phase 9 & 10 UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders CurrentAffairsPage, StudentSettingsPage, and AdminCurrentAffairsPage", async () => {
    vi.mocked(apiClient.currentAffairsList).mockResolvedValue([
      {
        id: "ca-1",
        title_en: "Tamil Nadu Green Energy Update",
        category: "TAMIL_NADU",
        source_name: "PIB India",
        source_url: "https://pib.gov.in",
        summary_en: "Verified summary.",
        key_facts: [],
        revision_points: [],
      },
    ]);
    vi.mocked(apiClient.currentAffairsQuizzes).mockResolvedValue([]);
    vi.mocked(apiClient.notificationPreferencesGet).mockResolvedValue({
      in_app_enabled: true,
      email_enabled: true,
      quiet_hours_start: "22:00",
      quiet_hours_end: "06:00",
    });
    vi.mocked(apiClient.adminCurrentAffairsSources).mockResolvedValue([]);
    vi.mocked(apiClient.adminCurrentAffairsArticles).mockResolvedValue([]);

    render(
      <ThemeProvider>
        <MemoryRouter>
          <CurrentAffairsPage />
          <StudentSettingsPage />
          <AdminCurrentAffairsPage />
        </MemoryRouter>
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Tamil Nadu Green Energy Update")).toBeInTheDocument();
      expect(screen.getByText("Account & Preferences")).toBeInTheDocument();
      expect(screen.getByText("Current Affairs & Announcements Studio")).toBeInTheDocument();
    });
  });
});
