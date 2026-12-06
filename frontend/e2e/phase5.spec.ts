import { expect, test } from "@playwright/test";

const API_BASE = process.env.PLAYWRIGHT_API_BASE || "http://localhost:8001/api/v1";

test.describe("TNPSC AI Academy Phase 5 E2E Verification", () => {
  test("guards Phase 5 student & admin examination routes and rejects unauthenticated API calls", async ({
    page,
    request,
  }) => {
    for (const route of [
      "/dashboard/mock-tests",
      "/dashboard/question-bank",
      "/dashboard/leaderboard",
      "/admin/question-bank",
      "/admin/test-results",
      "/content-studio/question-bank",
    ]) {
      await page.goto(route);
      await expect(page).toHaveURL(/\/login/, { timeout: 15000 });
      const hasOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
      );
      expect(hasOverflow).toBe(false);
    }

    for (const endpoint of [
      "/tests",
      "/tests/recommended",
      "/results/me",
      "/mistakes",
      "/admin/questions",
      "/admin/tests",
      "/admin/results",
      "/admin/examinations/dashboard",
    ]) {
      const res = await request.get(`${API_BASE}${endpoint}`);
      expect(res.status()).toBe(401);
    }
  });
});
