import {
  filterBank,
  id,
  preview,
  request,
  samples,
  score,
  subscribe,
} from "./service.mjs";
import { useApp } from "./ui.jsx";
const store = useApp.getState;
const repo = "https://github.com/Soham-Lodh/AI-Benchmark-Platform";
export { repo };
export const active = (r) => ["running", "cancelling"].includes(r?.state);
const phases = { model: "Awaiting response", judge: "Checking rubric" };
// Older API deployments may still send a summary-only terminal event.
// Keep report loading independent of the current route and ignore stale responses.
export async function loadReport(id) {
  const run = store().runs[id];
  if (!run || active(run) || store().ended) return;
  const ticket = Symbol();
  store().updateRun({ id, ticket, reportError: "" });
  const commit = (patch) => {
    if (store().runs[id]?.ticket === ticket && !store().ended)
      store().updateRun({ id, ...patch });
  };
  try {
    const archive = await request("benchmarks/" + id + "/report?format=json");
    commit({ archive });
  } catch (e) {
    commit({ reportError: e.message });
  }
}

export async function watch(run) {
  const control = new AbortController();
  if (store().ended) return;
  store().runs[run.id]?.control?.abort();
  store().updateRun({
    ...run,
    control,
    ticket: null,
    archive: null,
    reportError: "",
  });
  await subscribe(
    run.id,
    ({ snapshot, events, archive }) => {
      let current = store().runs[run.id];
      if (current?.control !== control || control.signal.aborted) return;
      let history = [
        ...(current.events || []),
        ...events.filter((x) => x.title),
      ].slice(-10);
      let event = history.at(-1);
      store().updateRun({
        ...snapshot,
        archive,
        events: history,
        stage:
          event?.event === "provider.waiting"
            ? "Waiting for rate limit reset"
            : event?.event === "task.started"
              ? phases[event.role]
              : event?.event === "evaluation.started"
                ? "Grading response"
                : "Updating analytics",
      });
      if (!active(snapshot) && !archive) loadReport(run.id);
    },
    control.signal,
  );
}
export async function runLive(cfg, key) {
  const created = await request("benchmarks", cfg, {
    headers: { "Idempotency-Key": key },
  });
  const run = await request("benchmarks/" + created.id + "/start", {});
  watch(run);
  return created.id;
}
export async function stop(run) {
  if (!run.sample) {
    const snapshot = await request("benchmarks/" + run.id + "/cancel", {});
    const current = store().runs[run.id];
    if (!current || store().ended || current.archive) return;
    // An explicit stop may be followed immediately by server-session deletion.
    // Await a complete snapshot before allowing that deletion.
    const archive = await request(
      "benchmarks/" + run.id + "/report?format=json",
    );
    if (!store().ended && !store().runs[run.id]?.archive) {
      current.control.abort();
      store().updateRun({ ...snapshot, archive });
    }
    return;
  }
  run.control.abort();
  run.finishPartial();
}
export async function simulate(cfg) {
  const all = await samples();
  let seed = cfg.seed || 1,
    random = () => (seed = Math.imul(48271, seed) >>> 0) / 4294967296;
  const pool = filterBank(all, cfg)
    .map((q) => [random(), q])
    .sort((a, b) => a[0] - b[0])
    .map((x) => x[1])
    .slice(0, cfg.count);
  const chosen =
    preview && cfg.models.length
      ? cfg.models.map((m) => m.id)
      : ["Atlas sample", "Nova sample"];
  const models = Object.fromEntries(
    chosen.map((m) => [
      m,
      {
        total: pool.length * cfg.repetitions,
        done: 0,
        completed: 0,
        failed: 0,
        graded: 0,
        correct: 0,
        skipped: 0,
      },
    ]),
  );
  const key = crypto.randomUUID(),
    start = performance.now(),
    rows = [],
    questions = {},
    events = [],
    queue = [],
    control = new AbortController();
  for (let trial = 1; trial <= cfg.repetitions; trial++)
    for (const { examples, ...q } of pool) {
      questions[q.id] = q;
      for (const m of chosen) {
        let k = random();
        const idx = k < 0.66 ? 0 : k < 0.88 ? 1 : 2;
        const result = examples[idx];
        queue.push({
          ...result,
          id: crypto.randomUUID(),
          question: q.id,
          model: m,
          trial,
          category: q.category,
          difficulty: q.difficulty,
          status: "completed",
          attempts: [],
          reviews: [],
          cost: 0,
          tokens: null,
          latency: null,
        });
      }
    }
  const estimate = { tasks: queue.length, requests: 0, estimate: 0 };
  const report = {
    id: key,
    config: { ...cfg, models: chosen },
    models,
    estimate,
    sample: true,
    budget: { cost: 0, requests: 0 },
    questions,
    rows,
    state: "running",
    elapsed: 0,
    created: new Date().toISOString(),
    stage: "Preparing questions",
    control,
  };
  report.finishPartial = () => {
    const pending = queue
      .slice(p)
      .map(({ id, question, model, trial, category, difficulty }) => ({
        id,
        question,
        model,
        trial,
        category,
        difficulty,
        status: "not run",
        attempts: [],
        reviews: [],
        tokens: null,
        latency: null,
        cost: null,
        grade: {
          score: null,
          verdict: "Not evaluated",
          evidence: "Sample playback stopped before this task.",
        },
      }));
    store().updateRun({
      id: key,
      state: "cancelled",
      rows: [...rows, ...pending],
      finishPartial: null,
    });
  };
  store().updateRun(report);
  let p = 0,
    step = 0;
  const tick = () => {
    if (control.signal.aborted) return;
    const chunk = Math.max(1, Math.ceil(queue.length / 38));
    if (step % 2 === 1) {
      for (let j = 0; j < chunk && p < queue.length; j++, p++) {
        let r = queue[p],
          m = models[r.model];
        rows.push(r);
        m.done++;
        m.completed++;
        m.graded += Number(r.grade.score != null);
        m.correct += Number(r.grade.score === 1);
        events.push({
          event: "evaluation.completed",
          model: r.model,
          title: questions[r.question].title,
          verdict: r.grade.verdict,
          seq: p,
        });
      }
    }
    let stage = step % 2 ? "Updating analytics" : "Reading sample responses";
    if (step % 2 === 0 && p < queue.length)
      events.push({
        event: "task.started",
        title: questions[queue[p].question].title,
        model: queue[p].model,
        seq: "r" + p,
      });
    step++;
    store().updateRun({
      id: key,
      models: { ...models },
      rows: [...rows],
      events: events.slice(-10),
      elapsed: (performance.now() - start) / 1000,
      stage,
      state: p === queue.length ? "completed" : "running",
      ...(p === queue.length && { finishPartial: null }),
    });
    if (p < queue.length) setTimeout(tick, 145);
  };
  setTimeout(tick, 200);
  return key;
}
