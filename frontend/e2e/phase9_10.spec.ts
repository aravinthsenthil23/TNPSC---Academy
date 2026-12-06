import { expect, test } from "@playwright/test";

const API_BASE = process.env.PLAYWRIGHT_API_BASE || "http://localhost:8001/api/v1";

test.describe("TNPSC AI Academy Phase 9 & 10 E2E Verification", () => {
  test("guards Phase 9 & 10 routes and rejects unauthenticated API calls", async ({ page, request }) => {
    test.setTimeout(60000);
    for (const route of ["/dashboard/current-affairs", "/dashboard/settings", "/admin/current-affairs"]) {
      await page.goto(route);
      await expect(page).toHaveURL(/\/login/, { timeout: 25000 });
      const hasOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
      );
      expect(hasOverflow).toBe(false);
    }

    const r1 = await request.get(`${API_BASE}/current-affairs/articles`);
    expect([401, 403]).toContain(r1.status());

    const r2 = await request.get(`${API_BASE}/admin/enterprise/executive-dashboard`);
    expect([401, 403]).toContain(r2.status());
  });
});
