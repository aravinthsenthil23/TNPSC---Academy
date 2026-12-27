import { expect, test } from "@playwright/test";

const browserPath = process.env.PAPER_TEST_BROWSER;
if (browserPath) test.use({ launchOptions: { executablePath: browserPath } });

test("opens an original graph and restores the same question after minimizing", async ({ page }) => {
  await page.route("**/api/v1/mock-tests", (route) => route.fulfill({
    json: { documents: [], mock_tests: [] },
  }));
  await page.route("**/api/v1/mock-tests/graph-test", (route) => route.fulfill({
    json: {
      mock_test_id: "graph-test", document_id: "paper", title: "Graph practice",
      total_questions: 1, duration_seconds: 0, remaining_seconds: null, paused: false,
      status: "IN_PROGRESS", evaluated_count: 0,
      questions: [{
        id: "question", question_number: 1, page_number: 3, references_figure: true,
        question_text: "Which year has the highest value?", needs_review: false,
        options: [{ label: "A", text: "1999" }, { label: "B", text: "2000" }],
        selected_option: "A", marked_for_review: false,
      }],
    },
  }));
  await page.route("**/api/v1/documents/paper/questions/question/figure", (route) => route.fulfill({
    contentType: "image/svg+xml",
    body: '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="500" viewBox="0 0 1200 500"><path d="M50 50V450H1150M60 420L400 230L720 110L1100 190" fill="none" stroke="#172554" stroke-width="5"/></svg>',
  }));

  await page.goto("/?test=graph-test", { waitUntil: "domcontentloaded" });
  const heading = page.getByRole("heading", { name: "Which year has the highest value?" });
  await expect(heading).toBeVisible();
  const expand = page.getByRole("button", { name: "Expand source figure" });
  await expand.click();
  const figure = page.getByRole("dialog", { name: "Original figure for question 1" });
  await expect(figure).toBeVisible();
  await figure.getByRole("button", { name: "Full size", exact: true }).click();
  await expect(figure.getByRole("button", { name: "Fit to window" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(figure).toBeHidden();
  await expect(expand).toBeFocused();

  const toggle = page.getByRole("button", { name: "Toggle sidebar" });
  if (await toggle.getAttribute("aria-expanded") === "false") await toggle.click();
  await page.getByRole("button", { name: "Minimize window" }).click();
  await expect(heading).toBeHidden();
  await expect(page).toHaveURL(/\?test=graph-test$/);
  await page.getByRole("button", { name: "Open Her Victory" }).click();
  const closeSidebar = page.getByRole("button", { name: "Close sidebar", exact: true });
  if (await closeSidebar.isVisible()) await closeSidebar.click();
  await expect(heading).toBeVisible();
  await expect(page.getByRole("radio", { name: "(A) 1999" })).toBeChecked();
});
