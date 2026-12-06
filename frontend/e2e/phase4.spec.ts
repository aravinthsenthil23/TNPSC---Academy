import { expect, test } from "@playwright/test";

const API_BASE = process.env.PLAYWRIGHT_API_BASE || "http://localhost:8001/api/v1";

test.describe("TNPSC AI Academy Phase 4 E2E Verification", () => {
  test("guards Phase 4 student & admin learning library routes and rejects unauthenticated API calls", async ({
    page,
    request,
  }) => {
    for (const route of [
      "/dashboard/study-materials",
      "/dashboard/previous-year-papers",
      "/dashboard/bookmarks",
      "/admin/previous-year-papers",
      "/content-studio/previous-year-papers",
    ]) {
      await page.goto(route);
      await expect(page).toHaveURL(/\/login/, { timeout: 15000 });
      const hasOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
      );
      expect(hasOverflow).toBe(false);
    }

    for (const endpoint of [
      "/learning/dashboard",
      "/study-materials",
      "/previous-papers",
      "/previous-questions/trends",
      "/flashcards/decks",
      "/bookmarks",
      "/personal-notes",
      "/admin/content/dashboard",
      "/admin/study-materials",
      "/admin/previous-papers",
    ]) {
      const res = await request.get(`${API_BASE}${endpoint}`);
      expect(res.status()).toBe(401);
    }
  });

  test("optional authenticated admin & content verification across Phase 4 Study Materials and PYQs", async ({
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

    await page.goto("/admin/study-materials");
    await expect(page.getByText(/Study Materials Studio/i)).toBeVisible();
    await expect(page.getByText(/Knowledge Base & Document Library/i)).toBeVisible();

    await page.goto("/admin/previous-year-papers");
    await expect(page.getByText(/Previous Year Question Papers & Answer Keys/i)).toBeVisible();

    await page.goto("/dashboard/study-materials");
    await expect(page.getByText(/Learning Library/i)).toBeVisible();

    await page.goto("/dashboard/previous-year-papers");
    await expect(page.getByText(/Previous Year Question Papers/i)).toBeVisible();
  });
});

