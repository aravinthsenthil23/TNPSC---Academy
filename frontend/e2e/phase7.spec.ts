import { expect, test } from "@playwright/test";

const API_BASE = process.env.PLAYWRIGHT_API_BASE || "http://localhost:8001/api/v1";

test.describe("TNPSC AI Academy Phase 7 E2E Verification", () => {
  test("guards Phase 7 Student & Admin Analytics routes and rejects unauthenticated API calls", async ({
    page,
    request,
  }) => {
    for (const route of ["/dashboard/analytics", "/admin/analytics"]) {
      await page.goto(route);
      await expect(page).toHaveURL(/\/login/, { timeout: 25000 });
      const hasOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
      );
      expect(hasOverflow).toBe(false);
    }

    const meRes = await request.get(`${API_BASE}/analytics/me/dashboard`);
    expect(meRes.status()).toBe(401);

    const adminRes = await request.get(`${API_BASE}/admin/analytics/dashboard`);
    expect(adminRes.status()).toBe(401);
  });
});
