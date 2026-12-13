// Local test instrumentation only. No script is added to the published site.
import { chromium } from "@playwright/test";
import { preview } from "vite";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
const script = readFileSync(
  "node_modules/web-vitals/dist/web-vitals.iife.js",
  "utf8",
);
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH,
});
const server = await preview({
  preview: { host: "127.0.0.1", port: 5185, strictPort: true },
});
try {
  for (const [width, height] of [
    [1366, 900],
    [390, 844],
  ]) {
    for (const path of ["/", "/faq/"]) {
      const page = await browser.newPage({ viewport: { width, height } });
      await page.addInitScript({
        content:
          script +
          ';window.measurements={};for(const method of ["onLCP","onCLS","onINP"])webVitals[method](m=>{window.measurements[m.name]=m.value},{reportAllChanges:true});',
      });
      await page.goto("http://127.0.0.1:5185" + path);
      assert.equal(
        await page.evaluate(
          () => document.documentElement.scrollWidth > innerWidth,
        ),
        false,
      );
      await page.waitForTimeout(450);
      if (process.env.MB_CAPTURE && path === "/")
        await page.screenshot({
          path: process.env.MB_CAPTURE + "/guide-" + width + ".png",
        });
      await (
        path === "/" ? page.locator("h1") : page.locator("summary").first()
      ).click();
      await page.waitForTimeout(550);
      const data = await page.evaluate(() => window.measurements);
      console.log(
        JSON.stringify({
          browser: browser.version(),
          width,
          height,
          path,
          LCP_ms: data.LCP ?? null,
          INP_ms: data.INP ?? null,
          CLS: data.CLS ?? null,
        }),
      );
      await page.close();
    }
  }
} finally {
  await browser.close();
  server.httpServer.close();
}
