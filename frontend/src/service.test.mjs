import test from "node:test";
import assert from "node:assert/strict";
import {
  filterBank,
  score,
  localMetrics,
  usd,
  pct,
  fmtTime,
} from "./service.mjs";
import { readFileSync } from "node:fs";
test("Preset coverage, filters and stable IDs", () => {
  const data = JSON.parse(readFileSync("public/catalog.json", "utf8"));
  let cfg = {
    categories: Object.keys(data.categories),
    difficulties: data.levels,
    mode: "mixed",
  };
  assert.equal(filterBank(data.items, cfg).length, 300);
  assert.equal(filterBank(data.items, { ...cfg, mode: "agents" }).length, 10);
  assert.equal(filterBank(data.items, { ...cfg, mode: "models" }).length, 290);
  assert.equal(new Set(data.items.map((r) => r.base)).size, 300);
});
test("Unknown billing and grades stay unknown", () => {
  assert.equal(usd(null), "Unknown");
  assert.equal(pct(null), "—");
  assert.equal(usd(0), "$0.00");
  assert.equal(fmtTime(61.5), "01:01");
});
test("Audit trail supersedes score without rewriting grade", () => {
  let r = { model: "fixture", grade: { score: 0 }, reviews: [{ score: 1 }] };
  assert.equal(score(r).score, 1);
  assert.equal(r.grade.score, 0);
  let data = localMetrics([r, { ...r, reviews: [], grade: { score: null } }]);
  assert.equal(data.fixture.accuracy, 1);
  assert.equal(data.fixture.coverage, 0.5);
});
test("Sample records never include real identities, keys, fixture seeds or provider configuration", () => {
  const samples = JSON.parse(readFileSync("public/samples.json", "utf8"));
  assert.equal(samples.length, 300);
  for (const q of samples) {
    assert.ok(!q.environment && !q.fixtures && !q.feasible);
    assert.equal(q.examples[0].grade.score, 1);
  }
});
import { apiOrigin, selectedSample } from "./service.mjs";
test("Independent API origins require HTTPS outside the local computer", () => {
  assert.equal(
    apiOrigin("https://api.example.org/"),
    "https://api.example.org",
  );
  assert.equal(apiOrigin("http://localhost:8000"), "http://localhost:8000");
  for (const invalid of [
    "http://api.example.org",
    "https://api.example.org/bad",
    "https://token@api.example.org",
    "https://api.example.org/?token=1",
  ])
    assert.throws(() => apiOrigin(invalid));
});
test("Individual reports isolate the selected candidate", () => {
  const run = {
    models: { A: {}, B: {} },
    rows: [{ model: "A" }, { model: "B" }],
    config: { models: ["A", "B"] },
    events: [{ model: "B" }],
  };
  const scoped = selectedSample(run, "A");
  assert.equal(scoped.rows.length, 1);
  assert.deepEqual(Object.keys(scoped.models), ["A"]);
  assert.equal(scoped.events.length, 0);
  assert.equal(run.rows.length, 2);
});

import { distribution } from "./distribution.mjs";
import { scopeArchive, csvReport, htmlReport } from "./archive.mjs";
test("Partial reports separate outcomes, unknown usage and measured latency", () => {
  const row = {
    status: "completed",
    question: "1",
    reviews: [],
    attempts: [],
    tokens: null,
    latency: 0,
    grade: { score: 1 },
  };
  const rows = [
    row,
    { ...row, latency: 2, reviews: [{ score: 0.5 }] },
    { ...row, status: "failed" },
    { ...row, status: "cancelled" },
    { ...row, status: "not run" },
  ];
  const stats = distribution(rows, 5);
  assert.equal(stats.accuracy, 0.5);
  assert.equal(stats.graded, 2);
  assert.equal(stats.completed, 2);
  assert.equal(stats.median, 1);
  assert.equal(stats.p95, 2);
  assert.equal(stats.tokens, null);
  assert.equal(stats.counts.Cancelled, 1);
  assert.equal(stats.counts.Failed, 1);
  assert.equal(stats.counts["Not run"], 1);
  assert.equal(distribution([], 0).accuracy, null);
  assert.equal(distribution([row], 1).median, 0);
  const large = distribution(
    Array.from({ length: 1800 }, (_, i) => ({ ...row, latency: i })),
    1800,
  );
  assert.equal(large.bins.length, 16);
  assert.equal(
    large.bins.reduce((a, b) => a + b.count, 0),
    1800,
  );
});
test("Scoped offline exports omit peers and escape provider text", () => {
  const rows = ["a", "b"].map((id) => ({
    model: "p/" + id,
    question: "1",
    reviews: [],
    attempts: [],
    grade: { score: 0, verdict: "Incorrect" },
    response: id === "a" ? "=2+3<script>" : "other-answer",
  }));
  const archive = {
    rows,
    report: { models: { "p/a": {}, "p/b": {} } },
    manifest: {
      models: rows.map((r) => ({ key: r.model })),
      config: { models: ["a", "b"].map((id) => ({ provider: "p", id })) },
      questions: [{ id: "1", title: "Task" }],
    },
    previous_attempts: [rows],
    session_probes_separate: rows,
    metrics: { "p/a": { graded: 1, n: 1, accuracy: 0 } },
    analysis: { label: "other-answer" },
  };
  const selected = scopeArchive(archive, "p/a");
  assert.equal(selected.rows.length, 1);
  assert.equal(JSON.stringify(selected).includes("other-answer"), false);
  assert.ok(!htmlReport(selected).includes("<script>"));
  assert.ok(csvReport(selected).includes("'=2+3"));
});

test("Overall success and graded accuracy use different denominators", () => {
  const task = (status, score = null) => ({
    status,
    question: "q",
    grade: { score },
    reviews: [],
    latency: null,
    tokens: null,
    attempts: [],
  });
  const rows = [
    ...Array(2).fill(task("completed", 1)),
    ...Array(9).fill(task("completed")),
    ...Array(4).fill(task("failed")),
  ];
  const stats = distribution(rows, 15);
  assert.equal(pct(stats.success), "13.3%");
  assert.equal(pct(stats.accuracy), "100%");
  assert.equal(stats.graded, 2);
  assert.equal(stats.completed, 11);
  assert.equal(stats.counts.Incorrect, 0);
  assert.equal(stats.counts.Failed, 4);
  const reviewed = distribution(
    [...rows.slice(0, 11), ...Array(4).fill(task("completed", 0))],
    15,
  );
  assert.equal(pct(reviewed.success), "13.3%");
  assert.equal(pct(reviewed.accuracy), "33.3%");
  assert.equal(pct(distribution([], 0).success), "—");
  assert.equal(pct(1799 / 1800), "99.9%");
});
