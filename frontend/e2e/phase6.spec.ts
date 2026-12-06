import { expect, test } from "@playwright/test";

const API_BASE = process.env.PLAYWRIGHT_API_BASE || "http://localhost:8001/api/v1";

test.describe("TNPSC AI Academy Phase 6 E2E Verification", () => {
  test("guards Phase 6 Copilot and Admin AI routes and rejects unauthenticated API calls", async ({
    page,
    request,
  }) => {
    for (const route of ["/dashboard/ai-copilot", "/admin/ai-management"]) {
      await page.goto(route);
      await expect(page).toHaveURL(/\/login/, { timeout: 15000 });
      const hasOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
      );
      expect(hasOverflow).toBe(false);
    }

    const copilotRes = await request.get(`${API_BASE}/copilot/conversations`);
    expect(copilotRes.status()).toBe(401);

    const adminAiRes = await request.get(`${API_BASE}/admin/ai/dashboard`);
    expect(adminAiRes.status()).toBe(401);
  });
});
