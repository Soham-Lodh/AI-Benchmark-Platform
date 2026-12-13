import test from "node:test";
import assert from "node:assert/strict";
import { request, subscribe, startSession, clear } from "../src/service.mjs";

test(
  "React service talks to a separate offline API, isolates executions and exports one model",
  { timeout: 30000 },
  async (t) => {
    const base = "http://127.0.0.1:8000";
    const origin = "http://localhost:5173";
    assert.deepEqual(
      await (await fetch(base + "/fixture-health")).json(),
      { offline: true },
      "Start the offline fixture API first",
    );
    const preflight = await fetch(base + "/api/benchmarks", {
      method: "OPTIONS",
      headers: {
        origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers":
          "authorization,content-type,idempotency-key,last-event-id",
      },
    });
    assert.equal(preflight.status, 200);
    assert.equal(preflight.headers.get("access-control-allow-origin"), origin);
    const send = globalThis.fetch;
    t.mock.method(globalThis, "fetch", async (url, options) => {
      const res = await send(url, {
        ...options,
        headers: { ...options.headers, origin },
      });
      assert.equal(res.headers.get("access-control-allow-origin"), origin);
      return res;
    });
    await startSession();
    try {
      const provider = "openai";
      const { items } = await request("providers/connect", {
        provider,
        key: "offline-fixture",
      });
      assert.ok(
        items.find((m) => m.id === "text-embedding-3-small").state ===
          "unsupported",
      );
      const manual = await request(
        "providers/openai/models?manual=gpt-4.1-mini-2025-04-14",
      );
      const models = [
        { provider, id: "gpt-4.1-mini" },
        { provider, id: manual.id },
      ];
      const cfg = {
        models,
        categories: ["math"],
        count: 3,
        minimum: 0.0001,
        budget: 1,
      };
      const estimate = await request("benchmarks/estimate", cfg);
      assert.equal(estimate.tasks, 6);
      assert.ok(estimate.estimate > 0);
      async function launch(options) {
        const { id } = await request("benchmarks", options, {
          headers: { "Idempotency-Key": crypto.randomUUID() },
        });
        await request("benchmarks/" + id + "/start", {});
        return id;
      }
      const run = await launch(cfg);
      const url = "benchmarks/" + run;
      const frames = [];
      await subscribe(run, (v) => frames.push(v), AbortSignal.timeout(10000));
      assert.ok(frames.some((f) => f.snapshot.state === "running"));
      assert.equal(frames.at(-1).snapshot.state, "completed");
      assert.ok(frames.slice(0, -1).every((frame) => !frame.archive));
      const archive = frames.at(-1).archive;
      assert.equal(archive.report.id, run);
      assert.equal(archive.rows.length, 6);
      assert.ok(!JSON.stringify(archive).includes("offline-fixture"));
      assert.deepEqual(archive, await request(url + "/report?format=json"));
      const results = await request(url + "/results");
      assert.equal(results.rows.length, 6);
      assert.equal(Object.keys(results.questions).length, 3);
      assert.ok(
        results.rows.every(
          (r) => r.status === "completed" && r.response === "Final answer: 42",
        ),
      );
      const row = results.rows[0];
      await request(url + "/reviews", {
        task: row.id,
        score: 0.5,
        reason: "Integration review",
      });
      for (const format of ["pdf", "csv", "html", "json"]) {
        const res = await request(
          url +
            "/report?model=" +
            encodeURIComponent(row.model) +
            "&format=" +
            format,
          null,
          { raw: true },
        );
        assert.ok(
          res.headers.get("content-disposition").includes("." + format),
        );
        const data = Buffer.from(await res.arrayBuffer());
        assert.ok(data.length > 500);
        assert.ok(!data.includes("offline-fixture"));
        if (format === "pdf")
          assert.equal(data.subarray(0, 4).toString(), "%PDF");
        if (format === "json") {
          const { rows } = JSON.parse(data);
          assert.equal(rows.length, 3);
          assert.ok(rows.every((r) => r.model === row.model));
          const reviewed = rows.find((r) => r.id === row.id);
          assert.deepEqual(reviewed.grade, row.grade);
          assert.equal(reviewed.reviews[0].score, 0.5);
        }
      }
      await assert.rejects(launch(cfg), /Execution finished/);
      await request("sessions/current",null,{method:"DELETE"});
      clear();
      await startSession();
      await request("providers/connect", {provider,key:"offline-fixture"});
      const second = await launch(cfg);
      await request("benchmarks/" + second + "/cancel", {});
      assert.equal((await request("benchmarks/" + second)).state, "cancelled");
    } finally {
      assert.ok(
        (await request("sessions/current", null, { method: "DELETE" })).ended,
      );
      clear();
    }
  },
);
