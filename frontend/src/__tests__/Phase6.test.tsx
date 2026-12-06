import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SafeMarkdownHtml } from "../components/common/SafeMarkdownHtml";
import { AdminAIManagementPage } from "../pages/admin/AdminAIManagementPage";
import { AICopilotPage } from "../pages/student/AICopilotPage";

vi.mock("../lib/api-client", () => ({
  apiClient: {
    copilotListConversations: vi.fn().mockResolvedValue([]),
    copilotGetModes: vi.fn().mockResolvedValue({
      copilot_enabled: true,
      modes: [
        { id: "AUTO", description: "Auto" },
        { id: "TNPSC_TUTOR", description: "TNPSC Tutor" },
      ],
    }),
    copilotGetSuggestions: vi.fn().mockResolvedValue({
      target_examination: "TNPSC Group IV",
      suggestions: ["Explain Fundamental Rights in simple Tamil"],
    }),
    copilotGetUsage: vi.fn().mockResolvedValue({
      requests_today: 2,
      daily_request_limit: 100,
      tokens_today: 500,
      daily_token_limit: 250000,
    }),
    adminAiGetDashboard: vi.fn().mockResolvedValue({
      kpis: {
        total_requests: 12,
        successful_requests: 11,
        failed_requests: 1,
        total_input_tokens: 1500,
        total_output_tokens: 900,
        estimated_cost_usd: 0.0021,
        requests_today: 4,
        active_ai_users: 3,
        avg_latency_ms: 120.5,
        helpful_feedback: 5,
        unhelpful_feedback: 0,
      },
      charts: {
        requests_by_model: [{ model: "gemini-4-hydrogen", count: 12 }],
        requests_by_operation: [],
        errors_by_code: [],
      },
      model_status: { status: "verified" },
    }),
    adminAiGetSettings: vi.fn().mockResolvedValue({
      copilot_enabled: true,
      daily_request_limit: 100,
      global_monthly_token_budget: 5000000,
      search_grounding_enabled: false,
      fallback_enabled: true,
    }),
    adminAiListPrompts: vi.fn().mockResolvedValue([]),
  },
}));

describe("TNPSC AI Academy Phase 6 UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders SafeMarkdownHtml with KaTeX math, citation badge, and XSS sanitization", () => {
    const { container } = render(
      <SafeMarkdownHtml markdown={'**Article 14** [1] and $x^2 + y^2$\n<script>alert(1)</script>'} />
    );
    expect(screen.getByText("Article 14")).toBeInTheDocument();
    expect(screen.getByText("[1]")).toBeInTheDocument();
    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector(".katex")).not.toBeNull();
  });

  it("renders AICopilotPage welcome screen, mode selector, and suggestions", async () => {
    render(
      <MemoryRouter>
        <AICopilotPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("How can I help you prepare today?")).toBeInTheDocument();
      expect(screen.getByText("Explain Fundamental Rights in simple Tamil")).toBeInTheDocument();
      expect(screen.getByLabelText("AI Mode")).toBeInTheDocument();
    });
  });

  it("renders AdminAIManagementPage with telemetry KPIs", async () => {
    render(
      <MemoryRouter>
        <AdminAIManagementPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("AI Copilot & Gemini Management")).toBeInTheDocument();
      expect(screen.getByText("Total AI Requests")).toBeInTheDocument();
      expect(screen.getByText("12")).toBeInTheDocument();
    });
  });
});
