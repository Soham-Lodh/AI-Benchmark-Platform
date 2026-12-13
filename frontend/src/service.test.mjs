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
import {apiOrigin,selectedSample} from './service.mjs'
test('Independent API origins require HTTPS outside the local computer',()=>{
  assert.equal(apiOrigin('https://api.example.org/'),'https://api.example.org')
  assert.equal(apiOrigin('http://localhost:8000'),'http://localhost:8000')
  for (const invalid of ['http://api.example.org','https://api.example.org/bad','https://token@api.example.org','https://api.example.org/?token=1']) assert.throws(()=>apiOrigin(invalid))
})
test('Individual reports isolate the selected candidate',()=>{
  const run={models:{A:{},B:{}},rows:[{model:'A'},{model:'B'}],config:{models:['A','B']},events:[{model:'B'}]}
  const scoped=selectedSample(run,'A')
  assert.equal(scoped.rows.length,1)
  assert.deepEqual(Object.keys(scoped.models),['A'])
  assert.equal(scoped.events.length,0)
  assert.equal(run.rows.length,2)
})
