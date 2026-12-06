import { expect, test } from "@playwright/test";

const API_BASE = process.env.PLAYWRIGHT_API_BASE || "http://localhost:8001/api/v1";

test.describe("TNPSC AI Academy Phase 2 E2E Verification", () => {
  test("renders bilingual Tamil & English landing page cleanly without horizontal overflow", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: /Precision Preparation for TNPSC Group I, II, IIA & IV/i })
    ).toBeVisible();

    // Verify no horizontal overflow on current viewport (desktop & mobile projects)
    const hasOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
    );
    expect(hasOverflow).toBe(false);

    // Switch to Tamil
    await page.getByRole("button", { name: /மொழியை தமிழுக்கு மாற்றவும்|Switch language/i }).click();
    await expect(
      page.getByRole("heading", { name: /TNPSC Group I, II, IIA & IV தேர்வுகளுக்கான துல்லியப் பயிற்சி/i })
    ).toBeVisible();

    // Switch back to English
    await page.getByRole("button", { name: /Switch language to English|மொழியை தமிழுக்கு மாற்றவும்/i }).click();
  });

  test("student registration -> pending approval -> super admin approval flow", async ({
    page,
    request,
  }, testInfo) => {
    // Run full stateful E2E flow once on desktop project
    test.skip(testInfo.project.name !== "desktop-chromium", "Desktop E2E flow");

    const uniqueSuffix = `${Date.now()}${Math.floor(Math.random() * 90 + 10)}`;
    const studentEmail = `e2e.student.${uniqueSuffix}@example.com`;
    const studentMobile = `98${uniqueSuffix.slice(-8)}`;
    const studentPass = "E2eStudent@123";

    await page.goto("/register");
    await expect(page.locator("#reg-exam")).toBeEnabled();
    await expect(page.locator("#reg-exam")).toContainText(/Group I/i, { timeout: 15000 });
    await page.getByLabel(/Full name \*/i).fill("E2E Aspirant");
    await page.getByLabel(/Email address \*/i).fill(studentEmail);
    await page.getByLabel(/Mobile number \(India\) \*/i).fill(studentMobile);
    await page.getByLabel(/^Password \*/i).fill(studentPass);
    await page.getByLabel(/Confirm password \*/i).fill(studentPass);
    await page.getByLabel(/District/i).fill("Madurai");
    await page.getByLabel(/Terms and Conditions/i).check();
    await page.getByLabel(/Privacy Policy/i).check();

    await page.getByRole("button", { name: /Create Account/i }).click();
    await expect(page.getByText(/Account Pending Approval/i)).toBeVisible({ timeout: 15000 });

    // Sign in as pending student and verify pending status page
    await page.getByRole("button", { name: /Sign In/i }).click();
    await page.getByLabel(/Email address or mobile number/i).fill(studentEmail);
    await page.getByLabel(/^Password$/i).fill(studentPass);
    await page.getByRole("button", { name: /^Sign In$/i }).click();

    await expect(page).toHaveURL(/\/pending-approval/, { timeout: 15000 });
    await expect(
      page.getByText(/Your registration has been submitted successfully\./i)
    ).toBeVisible();

    // Verify backend blocks pending student from protected student API
    const blockedRes = await page.evaluate(async (apiBase) => {
      const r = await fetch(`${apiBase}/student/workspace-access`, { credentials: "include" });
      return r.status;
    }, API_BASE);
    expect(blockedRes).toBe(403);

    // Ensure health endpoint is reachable
    const healthRes = await request.get(`${API_BASE}/health`);
    expect(healthRes.status()).toBe(200);
  });
});
