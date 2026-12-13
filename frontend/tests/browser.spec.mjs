import { test, expect } from "@playwright/test";
test.beforeEach(async ({ request }) => {
  const resp = await request.get("http://127.0.0.1:8000/fixture-health");
  expect(await resp.json()).toEqual({ offline: true });
});
test("Mocked provider to SSE progress, review and report", async ({ page }) => {
  const button = (name) => page.getByRole("button", { name, exact: true });
  await page.goto("/");
  await button("OpenAI").click();
  await page.getByLabel("API key", { exact: true }).fill("offline-fixture");
  await button("Connect provider").click();
  await page
    .getByRole("checkbox", { name: /^gpt-4.1-mini / })
    .first()
    .check();
  await button("Done").click();
  await button("Run benchmark").click();
  await button("Confirm and run").click();
  await expect(page.getByText("Overall progress")).toBeVisible();
  await expect(page.getByText("Benchmark results")).toBeVisible({
    timeout: 15000,
  });
  await page
    .getByRole("button", { name: /Trial 1/ })
    .first()
    .click();
  await page.getByLabel("Manual score (0 to 1)").fill("0.5");
  await page.getByLabel("Reason", { exact: true }).fill("Fixture review");
  await button("Save review").click();
  await expect(page.getByText(/Reviewed · Partially correct/)).toBeVisible();
  await button("Export").click();
  let pending = page.waitForEvent("download");
  await button("JSON").click();
  expect((await pending).suggestedFilename()).toMatch(/json$/);
  await button("Session active").click();
  await button("End session").click();
  await button("End session and clear results").click();
  await expect(page.getByText("Session ended", { exact: true })).toBeVisible();
});
test("Samples, cancellation, navigation and filters", async ({ page }) => {
  await page.goto("/");
  await page.getByText("Try a sample run").click();
  await page.getByText("Start sample").click();
  await page.getByText("Cancel run").click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Cancel run" })
    .click();
  await expect(page.getByText("Partial results")).toBeVisible();
  await page.getByText("Question bank", { exact: true }).click();
  await page.getByPlaceholder("Question title or ID").fill("math-01");
  await expect(page.getByText("Synchronizing two cycles")).toBeVisible();
});
