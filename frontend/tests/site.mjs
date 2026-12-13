import { test } from "node:test";
import assert from "node:assert/strict";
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
    assert.ok(!html.includes("noindex") && !html.includes("script src="));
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
