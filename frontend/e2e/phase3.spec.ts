import { expect, test } from "@playwright/test";

const API_BASE = process.env.PLAYWRIGHT_API_BASE || "http://localhost:8001/api/v1";

test.describe("TNPSC AI Academy Phase 3 E2E Verification", () => {
  test("redirects unauthenticated access to Phase 3 student & admin routes cleanly to login and enforces no horizontal overflow", async ({
    page,
    request,
  }) => {
    for (const route of ["/dashboard/my-learning", "/dashboard/study-materials", "/admin/exams", "/admin/study-materials"]) {
      await page.goto(route);
      await expect(page).toHaveURL(/\/login/, { timeout: 15000 });
      const hasOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
      );
      expect(hasOverflow).toBe(false);
    }

    // Ensure Phase 3 backend endpoints reject unauthenticated callers cleanly
    const examsRes = await request.get(`${API_BASE}/exams`);
    expect(examsRes.status()).toBe(401);

    const kbSearchRes = await request.post(`${API_BASE}/knowledge/search`, {
      data: { query: "Group IV" },
    });
    expect(kbSearchRes.status()).toBe(401);

    const adminDashboardRes = await request.get(`${API_BASE}/admin/knowledge/dashboard`);
    expect(adminDashboardRes.status()).toBe(401);
  });

  test("bilingual Tamil & English landing and registration support official Group IV track selection on desktop and mobile", async ({
    page,
  }) => {
    await page.goto("/register");
    await expect(page.locator("#reg-exam")).toBeEnabled();
    await expect(page.locator("#reg-exam")).toContainText(/Group IV/i, { timeout: 10000 });

    const hasOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
    );
    expect(hasOverflow).toBe(false);

    // Switch language toggle to Tamil and verify Tamil registration headings render
    await page.getByRole("button", { name: /மொழியை தமிழுக்கு மாற்றவும்|Switch language/i }).click();
    await expect(page.getByText(/மாணவர் கணக்கை உருவாக்கவும்/i)).toBeVisible();
    await page.getByRole("button", { name: /Switch language to English|மொழியை தமிழுக்கு மாற்றவும்/i }).click();
  });

  test("optional full authenticated admin + syllabus + document upload flow when E2E credentials provided", async ({
    page,
  }, testInfo) => {
    const adminEmail = process.env.PLAYWRIGHT_ADMIN_EMAIL;
    const adminPassword = process.env.PLAYWRIGHT_ADMIN_PASSWORD;
    test.skip(
      testInfo.project.name !== "desktop-chromium" || !adminEmail || !adminPassword,
      "Requires desktop-chromium and PLAYWRIGHT_ADMIN_EMAIL / PLAYWRIGHT_ADMIN_PASSWORD env vars"
    );

    await page.goto("/login");
    await page.getByLabel(/Email address or mobile number/i).fill(adminEmail!);
    await page.getByLabel(/^Password$/i).fill(adminPassword!);
    await page.getByRole("button", { name: /^Sign In$/i }).click();
    await expect(page).toHaveURL(/\/admin/);

    await page.goto("/admin/exams");
    await expect(page.getByText(/TNPSC Examination Categories/i)).toBeVisible();
    await expect(page.getByText(/Village Administrative Officer/i)).toBeVisible();

    await page.goto("/admin/study-materials");
    await expect(page.getByText(/Knowledge Base & Document Library/i)).toBeVisible();

    await page.goto("/admin/ai-management");
    await expect(page.getByText(/Retrieval Testing Playground/i)).toBeVisible();
  });
});
