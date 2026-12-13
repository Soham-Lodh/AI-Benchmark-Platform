import { test } from "node:test";
import assert from "node:assert/strict";
import { createSurface, side, summit } from "../public/surface-model.js";
import { guides } from "../site.mjs";
test("Static public guides have distinct metadata and omit the workspace from discovery", () => {
  const production = guides("https://example.org");
  const titles = new Set();
  for (const [path, html] of production) {
    if (!path.endsWith(".html")) continue;
    assert.ok(
      html.includes(
        'rel="canonical" href="https://example.org/' +
          path.replace("index.html", "") +
          '"',
      ),
    );
    assert.ok(!html.includes("noindex"));
    assert.ok(html.includes('href="/chrome.css"'));
    assert.deepEqual(
      Array.from(html.matchAll(/<script\b[^>]*\bsrc="([^"]+)"/g), (m) => m[1]),
      path === "index.html" ? ["/mountain.js"] : [],
    );
    assert.match(html, /property="og:title"/);
    assert.ok(
      JSON.parse(html.match(/ld\+json">(.*?)<\/script>/)[1]).description,
    );
    titles.add(html.match(/<title>(.*?)<\/title>/)[1]);
  }
  assert.equal(titles.size, 8);
  assert.equal(production.get("sitemap.xml").match(/<loc>/g).length, 8);
  assert.ok(!production.get("sitemap.xml").includes("workspace"));
  assert.ok(guides("").get("index.html").includes("noindex"));
});

test("Mountain matches the static frame, moves continuously and keeps its edges anchored", () => {
  const { y, advance } = createSurface();
  const initial = y.slice();
  advance(0);
  assert.deepEqual(y, initial);
  advance(2);
  assert.notEqual(y[summit], initial[summit]);
  for (const t of [2, 8, 60, 3600]) {
    advance(t);
    const prior = y.slice();
    advance(t + 1 / 24);
    for (let i = 0; i < y.length; i++) {
      assert.ok(Math.abs(y[i] - prior[i]) < 1);
      if (
        i < side ||
        i >= y.length - side ||
        i % side === 0 ||
        i % side === side - 1
      )
        assert.equal(y[i], initial[i]);
    }
  }
});
