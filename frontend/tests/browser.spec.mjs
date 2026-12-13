import { test, expect } from "@playwright/test";
test.beforeEach(async ({ request }) => {
  const resp = await request.get("http://127.0.0.1:8000/fixture-health");
  expect(await resp.json()).toEqual({ offline: true });
});
test("Mocked provider to SSE progress, review and report", async ({ page }) => {
  const button = (name) => page.getByRole("button", { name, exact: true });
  await page.goto("/workspace/");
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
  await expect(
    page.getByRole("region", { name: "Benchmark overview" }),
  ).toBeVisible();
  await expect(page.locator(".histogram button").first()).toBeVisible();
  await expect(page.locator(".accuracy-donut strong")).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  expect(
    await page.evaluate(
      () =>
        document.fonts.check('400 16px "Fira Sans"') &&
        getComputedStyle(document.querySelector("h1")).fontFamily.includes(
          "Fira Sans",
        ),
    ),
  ).toBeTruthy();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  if (process.env.MB_CAPTURE) {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({
      path:
        process.env.MB_CAPTURE +
        "/report-" +
        page.viewportSize().width +
        ".png",
    });
  }
  await page
    .locator(".outcome-key button")
    .filter({ hasText: "Partial" })
    .click();
  await expect(
    page.getByRole("heading", { name: "Task inspector" }),
  ).toBeFocused();
  await expect(page.getByText(/Reviewed · Partially correct/)).toBeVisible();
  await button("Report access").click();
  await button("End session").click();
  await button("End session and keep reports").click();
  await expect(page.getByText(/Reports are read-only/)).toBeVisible();
  await expect(page.getByText(/Reviewed · Partially correct/)).toBeVisible();
  await button("Clear reports").click();
  await button("Clear all reports").click();
  await expect(page.getByText("Session ended", { exact: true })).toBeVisible();
});
test("Samples, cancellation, navigation and filters", async ({ page }) => {
  await page.goto("/workspace/");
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

test("Manual model pricing and explicit free tier", async ({ page }) => {
  const button = (name) => page.getByRole("button", { name, exact: true });
  await page.goto("/workspace/");
  await button("OpenAI").click();
  await page.getByLabel("API key", { exact: true }).fill("offline-fixture");
  await button("Connect provider").click();
  await page.getByLabel("Manual model ID").fill("new-model");
  await button("Add").click();
  await button("Done").click();
  await expect(page.getByText(/No selected model has a price/)).toBeVisible();
  await expect(button("Run benchmark")).toBeDisabled();
  await page.getByLabel("Input USD per million").fill("2");
  await page.getByLabel("Output USD per million").fill("4");
  await button("Apply rates").click();
  await button("Run benchmark").click();
  await expect(page.getByText(/user-supplied rates/)).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByLabel("Spending policy").selectOption("free");
  await expect(button("Run benchmark")).toBeDisabled();
  await page.getByRole("checkbox", { name: /I confirmed/ }).check();
  await button("Run benchmark").click();
  await expect(page.getByText(/user-confirmed free tier/)).toBeVisible();
  await expect(
    page.getByRole("dialog").getByText("$0.00").first(),
  ).toBeVisible();
});

test("Public documentation is separate from the private workspace", async ({
  page,
}) => {
  const calls = [];
  page.on("request", (r) => {
    if (r.url().includes("/api/")) calls.push(r.url());
  });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Same questions.",
  );
  await page
    .getByRole("link", { name: "How scoring works", exact: false })
    .click();
  await expect(page).toHaveTitle(/Methodology/);
  expect(calls).toEqual([]);
  await page
    .getByRole("link", { name: /Open workspace/ })
    .first()
    .click();
  await expect(page.locator("meta[name=robots]")).toHaveAttribute(
    "content",
    /noindex/,
  );
  await expect(page.getByText("New benchmark", { exact: true })).toBeVisible();
});

test("Matched insights, cost filter and privacy checks", async ({ page }) => {
  const button = (name) => page.getByRole("button", { name, exact: true });
  await page.goto("/workspace/");
  await button("OpenAI").click();
  await page.getByLabel("API key", { exact: true }).fill("offline-fixture");
  await button("Connect provider").click();
  await page
    .getByRole("checkbox", { name: /^gpt-4.1-mini / })
    .first()
    .check();
  await page.getByRole("checkbox", { name: /^gpt-4.1-mini-2025/ }).check();
  await button("Done").click();
  await button("Run benchmark").click();
  await button("Confirm and run").click();
  await expect(page.getByText("Paired accuracy differences")).toBeVisible({
    timeout: 20000,
  });
  await expect(page.getByText(/jointly graded trials/)).toBeVisible();
  await page.getByLabel("Compare accuracy against").selectOption("median");
  await page.getByLabel("Maximum matched spend per model (USD)").fill("0");
  await expect(page.getByText(/No model with known cost/)).toBeVisible();
  expect(
    await page.evaluate(() =>
      [
        document.body.innerText,
        document.cookie,
        JSON.stringify(localStorage),
        JSON.stringify(sessionStorage),
        location.href,
      ].join(""),
    ),
  ).not.toContain("offline-fixture");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    ),
  ).toBeLessThanOrEqual(1);
});

test("Mountain draws only in view, while active and with motion enabled", async ({
  page,
}) => {
  await page.addInitScript(() => {
    const clear = CanvasRenderingContext2D.prototype.clearRect;
    window.paints = 0;
    CanvasRenderingContext2D.prototype.clearRect = function (...args) {
      if (this.canvas.closest(".mountain")) window.paints++;
      return clear.apply(this, args);
    };
  });
  const paints = () => page.evaluate(() => window.paints);
  const verifyStopped = async () => {
    // Allow the browser to deliver intersection/media changes before sampling.
    await page.waitForTimeout(150);
    const count = await paints();
    await page.waitForTimeout(250);
    expect(await paints()).toBe(count);
    return count;
  };
  await page.goto("/");
  await expect.poll(paints).toBeGreaterThan(2);
  const control = page.locator(".mountain button");
  await control.click();
  await expect(control).toHaveAccessibleName("Resume mountain animation");
  let count = await verifyStopped();
  await control.click();
  await expect.poll(paints).toBeGreaterThan(count);
  await page.addStyleTag({ content: "body{padding-bottom:160vh}" });
  await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
  await expect(page.locator(".mountain")).not.toBeInViewport();
  count = await verifyStopped();
  await page.evaluate(() => scrollTo(0, 0));
  await expect.poll(paints).toBeGreaterThan(count);
  const setHidden = (hidden) =>
    page.evaluate((hidden) => {
      Object.defineProperty(document, "hidden", {
        configurable: true,
        value: hidden,
      });
      document.dispatchEvent(new Event("visibilitychange"));
    }, hidden);
  await setHidden(true);
  count = await verifyStopped();
  await setHidden(false);
  await expect.poll(paints).toBeGreaterThan(count);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(control).toBeHidden();
  await expect(page.locator(".mountain img")).toHaveCSS("opacity", "1");
  await verifyStopped();
});

test("Workspace orb covers pending startup and clears on success or failure", async ({
  page,
}) => {
  let release;
  const pending = new Promise((resolve) => {
    release = resolve;
  });
  await page.route("**/api/sessions", async (route) => {
    await pending;
    await route.continue();
  });
  await page.goto("/workspace/");
  const status = page.locator(".workspace-start");
  await expect(status).toBeVisible();
  await expect(status).toHaveText("Creating workspace");
  const animations = () =>
    status.evaluate((el) =>
      el
        .getAnimations({ subtree: true })
        .filter((a) => a.playState === "running")
        .map((a) => a.animationName),
    );
  await expect.poll(animations).toContain("orbit");
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect.poll(animations).toEqual([]);
  release();
  await expect(
    page.getByRole("heading", { name: "New benchmark" }),
  ).toBeVisible();
  await expect(status).toBeHidden();
  await page.route("**/api/sessions", (route) =>
    route.fulfill({ status: 503, json: { detail: "Unavailable" } }),
  );
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Start a new session" }),
  ).toBeVisible();
  await expect(status).toBeHidden();
});

test("Terminal report survives server teardown before the results page loads", async ({
  page,
}) => {
  // Capture the real heartbeat callback so this test needn't sleep for 15s.
  await page.addInitScript(() => {
    const interval = window.setInterval;
    window.setInterval = (fn, delay, ...args) => {
      if (delay === 15000) window.heartbeat = fn;
      return interval(fn, delay, ...args);
    };
  });
  const button = (name) => page.getByRole("button", { name, exact: true });
  // Hold the terminal event until the fixture has destroyed the server session.
  await page.route("**/events?include_report=true", async (route) => {
    const res = await route.fetch();
    const removed = await page.request.delete(
      "http://127.0.0.1:8000/api/sessions/current",
      {
        headers: {
          Authorization: await route.request().headerValue("authorization"),
        },
      },
    );
    expect(removed.ok()).toBeTruthy();
    await route.fulfill({ response: res });
  });
  await page.goto("/workspace/");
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
  await expect(page.getByText("Benchmark results")).toBeVisible({
    timeout: 15000,
  });
  await page.evaluate(() => window.heartbeat());
  await expect(page.getByText(/Reports are read-only/)).toBeVisible();
  await expect(page.getByText("Model comparison")).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Home", exact: true }),
  ).toHaveAttribute("href", "/");
  await expect(
    page.getByRole("link", { name: "New simulation" }),
  ).toHaveAttribute("href", "/workspace/");
  const calls = [];
  page.on("request", (r) => {
    if (r.url().includes("/api/")) calls.push(r.url());
  });
  await button("Run history").click();
  await page.getByRole("button", { name: /gpt-4.1-mini.*tasks/ }).click();
  await page
    .getByRole("button", { name: /Trial 1/ })
    .first()
    .click();
  await expect(
    page.getByText("Final answer: 42", { exact: true }),
  ).toBeVisible();
  await expect(button("Save review")).toHaveCount(0);
  await page.keyboard.press("Escape");
  for (const type of ["JSON", "CSV", "HTML"]) {
    await button("Export").click();
    await expect(button("Print to PDF")).toBeVisible();
    const pending = page.waitForEvent("download");
    await button(type).click();
    const file = await pending;
    const chunks = [];
    for await (const chunk of await file.createReadStream()) chunks.push(chunk);
    const data = Buffer.concat(chunks).toString();
    expect(data).toContain("Final answer: 42");
    expect(data).not.toContain("offline-fixture");
    if (type === "JSON")
      expect(JSON.parse(data).rows.length).toBeGreaterThan(0);
  }
  expect(calls).toEqual([]);
  await button("Clear reports").click();
  await button("Clear all reports").click();
  await expect(page.getByText("Session ended", { exact: true })).toBeVisible();
  await expect(page.getByText("Model comparison")).toHaveCount(0);
});

test("Ending during active provider work keeps a partial report and opens an independent workspace", async ({
  page,
}) => {
  const button = (name) => page.getByRole("button", { name, exact: true });
  await page.goto("/workspace/");
  await button("OpenAI").click();
  await page.getByLabel("API key", { exact: true }).fill("offline-stalled");
  await button("Connect provider").click();
  await page
    .getByRole("checkbox", { name: /^gpt-4.1-mini / })
    .first()
    .check();
  await button("Done").click();
  await button("Run benchmark").click();
  await button("Confirm and run").click();
  await expect(page.getByText("Overall progress")).toBeVisible();
  await button("Session active").click();
  await button("End session").click();
  await button("End session and keep reports").click();
  await expect(
    page.getByText("Partial results", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText(/Stopped manually/)).toBeVisible();
  await expect(page.getByText(/Reports are read-only/)).toBeVisible();
  await expect(
    page.locator(".outcome-key button").filter({ hasText: "Not run" }),
  ).toBeVisible();
  for (const [action, headline] of [
    ["Home", /Same questions/],
    ["New simulation", /New benchmark/],
  ]) {
    const pending = page.waitForEvent("popup");
    await page.getByRole("link", { name: action, exact: true }).click();
    const tab = await pending;
    await expect(tab.getByRole("heading", { name: headline })).toBeVisible();
    if (action === "New simulation") {
      await expect(
        tab.getByRole("button", { name: "OpenAI", exact: true }),
      ).toBeVisible();
      await tab.getByRole("button", { name: "Run history" }).click();
      await expect(tab.getByText("No runs in this session")).toBeVisible();
    }
    await tab.close();
  }
  await expect(
    page.getByText("Partial results", { exact: true }),
  ).toBeVisible();
  await page.reload();
  await expect(page.getByText("No runs in this session")).toBeVisible();
});

test("Provider failure has no accuracy or latency and remains inspectable", async ({
  page,
}) => {
  const button = (name) => page.getByRole("button", { name, exact: true });
  await page.goto("/workspace/");
  await button("OpenAI").click();
  await page.getByLabel("API key", { exact: true }).fill("offline-rejection");
  await button("Connect provider").click();
  await page
    .getByRole("checkbox", { name: /^gpt-4.1-mini / })
    .first()
    .check();
  await button("Done").click();
  await button("Run benchmark").click();
  await button("Confirm and run").click();
  await expect(page.getByText("Benchmark results")).toBeVisible({
    timeout: 15000,
  });
  await expect(page.locator(".accuracy-donut strong")).toHaveText("0%");
  await expect(page.getByText(/Graded accuracy unavailable/)).toBeVisible();
  await expect(page.getByText(/No measured completion times/)).toBeVisible();
  await page
    .locator(".outcome-key button")
    .filter({ hasText: "Failed" })
    .click();
  await page
    .getByRole("button", { name: /Trial 1/ })
    .first()
    .click();
  await expect(
    page.getByRole("dialog").locator("p.warning").first(),
  ).toBeVisible();
  await expect(button("Save review")).toHaveCount(0);
});

test("Report separates scheduled success from graded accuracy and keeps navigation above focused content", async ({
  page,
}) => {
  const button = (name) => page.getByRole("button", { name, exact: true });
  await page.route("**/events?include_report=true", async (route) => {
    const res = await route.fetch();
    // Reproduce a mixed report with two grades, nine unresolved answers and four execution failures.
    const data = (await res.text())
      .split("\n")
      .filter((s) => s.startsWith("data: "))
      .at(-1);
    const frame = JSON.parse(data.slice(6));
    const { rows, metrics } = frame.archive;
    expect(rows).toHaveLength(15);
    rows.forEach((r, i) => {
      r.status = i < 11 ? "completed" : "failed";
      r.grade = {
        ...r.grade,
        score: i < 2 ? 1 : null,
        verdict: i < 2 ? "Correct" : "Not evaluated",
      };
    });
    Object.assign(metrics[rows[0].model], {
      n: 15,
      completed: 11,
      correct: 2,
      graded: 2,
      accuracy: 1,
      success: 2 / 15,
      coverage: 2 / 11,
      completion: 11 / 15,
    });
    await route.fulfill({
      response: res,
      body: "data: " + JSON.stringify(frame) + "\n\n",
    });
  });
  await page.goto("/workspace/");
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
  await expect(page.locator(".accuracy-donut strong")).toHaveText("13.3%", {
    timeout: 15000,
  });
  await expect(page.getByText("2 of 15 scheduled tasks correct")).toBeVisible();
  await expect(
    page.getByText("Graded accuracy 100% (2 of 2 graded)"),
  ).toBeVisible();
  await expect(
    page
      .locator(".outcome-key button")
      .filter({ hasText: "Failed" })
      .locator("b"),
  ).toHaveText("4");
  if (process.env.MB_CAPTURE)
    await page.screenshot({
      path:
        process.env.MB_CAPTURE + "/mixed-" + page.viewportSize().width + ".png",
    });
  await page
    .locator(".outcome-key button")
    .filter({ hasText: "Ungraded" })
    .click();
  const heading = page.getByRole("heading", { name: "Task inspector" });
  await expect(heading).toBeFocused();
  await expect(page.getByText("9 matching tasks")).toBeVisible();
  const nav = await page.getByRole("navigation").boundingBox();
  expect(nav.y).toBe(0);
  expect((await heading.boundingBox()).y).toBeGreaterThanOrEqual(nav.height);
});

test("Small layouts keep header controls and presets inside their boxes", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 680 });
  await page.goto("/");
  await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
  expect((await page.locator("header").boundingBox()).y).toBe(0);
  await page.getByRole("link", { name: /Open workspace/ }).click();
  await page.getByRole("button", { name: /Comprehensive/ }).waitFor();
  await page.evaluate(() => document.fonts.ready);
  for (const width of [320, 375, 420, 550, 768, 960, 1101, 1440]) {
    await page.setViewportSize({ width, height: 740 });
    const overflow = await page.evaluate(() =>
      [
        ...document.querySelectorAll(
          "html,nav,.nav,.links,.presets button,.provider,.summary,.panel",
        ),
      ]
        .filter((el) => el.scrollWidth > el.clientWidth + 1)
        .map((el) => el.className || el.tagName),
    );
    expect(overflow, "Width " + width).toEqual([]);
  }
});
