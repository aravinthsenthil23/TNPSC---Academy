import { expect, test } from "@playwright/test";

const API_BASE = process.env.PLAYWRIGHT_API_BASE || "http://localhost:8001/api/v1";

test.describe("TNPSC AI Academy Phase 8 E2E Verification", () => {
  test("guards Phase 8 student & admin adaptive learning routes and rejects unauthenticated API calls", async ({
    page,
    request,
  }) => {
    test.setTimeout(60000);
    const protectedRoutes = [
      "/dashboard/my-learning",
      "/dashboard/study-planner",
      "/dashboard/study-calendar",
      "/dashboard/adaptive-practice",
      "/dashboard/revision",
      "/admin/adaptive-learning",
    ];

    for (const route of protectedRoutes) {
      await page.goto(route);
      await expect(page).toHaveURL(/\/login/, { timeout: 25000 });
      const hasOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
      );
      expect(hasOverflow).toBe(false);
    }

    const r1 = await request.get(`${API_BASE}/learning/profile`);
    expect([401, 403]).toContain(r1.status());

    const r2 = await request.get(`${API_BASE}/study-plans/tasks/today`);
    expect([401, 403]).toContain(r2.status());

    const r3 = await request.get(`${API_BASE}/admin/adaptive-learning/dashboard`);
    expect([401, 403]).toContain(r3.status());
  });
});
