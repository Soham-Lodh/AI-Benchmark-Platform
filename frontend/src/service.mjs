export const preview = import.meta.env?.MODE === "preview";
export const presets = {
  Quick: 15,
  Standard: 50,
  Advanced: 100,
  Comprehensive: 300,
  Custom: 0,
};
export const labels = {
  openai: "OpenAI",
  gemini: "Gemini",
  anthropic: "Anthropic",
  groq: "Groq",
};
export const defaultCfg = {
  mode: "mixed",
  count: 15,
  repetitions: 1,
  seed: 42,
  max_output: 1024,
  turns: 7,
  policy: "strict",
  budget: 1,
  timeout: 60,
  max_requests: 600,
  minimum: null,
  temperature: null,
  per_model: null,
  judge: null,
  models: [],
};
export const pct = (x) => (x == null ? "—" : Math.round(1000 * x) / 10 + "%");
export const usd = (x) =>
  x == null
    ? "Unknown"
    : "$" +
      (x === 0
        ? "0.00"
        : x.toFixed(Number.isInteger(x * 100) ? 2 : x < 0.01 ? 6 : 4));
export const title = (x) => x[0].toUpperCase() + x.slice(1);
export const score = (r) => r.reviews.at(-1) || r.grade;
export const id = (m) => m.provider + "/" + m.id;
export const fmtTime = (x) =>
  [Math.floor(x / 60), Math.floor(x % 60)]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
export function filterBank(items, cfg) {
  return items.filter(
    (r) =>
      cfg.categories.includes(r.category) &&
      cfg.difficulties.includes(r.difficulty) &&
      (cfg.mode === "mixed" ||
        (cfg.mode === "agents") === (r.category === "agents")),
  );
}
export function apiOrigin(input) {
  const url = new URL(input);
  const loopback = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  if (
    (url.protocol !== "https:" && !(loopback && url.protocol === "http:")) ||
    url.username ||
    url.password ||
    url.pathname !== "/" ||
    url.hash ||
    url.search
  ) {
    throw Error(
      "VITE_API_ORIGIN must be a trusted HTTPS origin or a local development server.",
    );
  }
  return url.origin;
}
export const apiBase = apiOrigin(
  import.meta.env?.VITE_API_ORIGIN || "http://127.0.0.1:8000",
);
let token = "",
  sampleData;
export async function request(path, body, options = {}) {
  const { raw, headers, ...extra } = options;
  const res = await fetch(apiBase + "/api/" + path, {
    cache: "no-store",
    credentials: "omit",
    redirect: "error",
    referrerPolicy: "no-referrer",
    method: body ? "POST" : "GET",
    ...extra,
    headers: {
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(body ? { "Content-Type": "application/json" } : {}),
      ...headers,
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    if (res.status === 401) window.dispatchEvent(new Event("expired"));
    throw Error(
      (await res.json().catch(() => null))?.error ||
        "Unable to reach ModelBench.",
    );
  }
  return raw ? res : res.json();
}
export async function startSession() {
  if (!preview) {
    if (
      typeof location !== "undefined" &&
      !["localhost", "127.0.0.1", "[::1]"].includes(location.hostname) &&
      (location.protocol !== "https:" || !apiBase.startsWith("https://"))
    )
      throw Error(
        "Use an HTTPS website and set VITE_API_ORIGIN to your HTTPS API.",
      );
    try {
      token = (await request("sessions", {})).token;
    } catch (e) {
      if (e instanceof TypeError)
        throw Error(
          "Cannot reach the API at " +
            apiBase +
            ". Check the backend and its allowed web origins.",
        );
      throw e;
    }
  }
}
export function clear() {
  token = "";
}
export async function subscribe(run, update, signal) {
  let seq = 0;
  while (!signal.aborted) {
    try {
      let res = await request(
        "benchmarks/" + run + "/events?include_report=true",
        null,
        {
          raw: true,
          signal,
          headers: { "Last-Event-ID": String(seq) },
        },
      );
      let reader = res.body.pipeThrough(new TextDecoderStream()).getReader(),
        buf = "";
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        const start = Math.max(0, buf.length - 1);
        buf += value;
        // Only scan new bytes when a large terminal frame spans many chunks.
        if (!buf.includes("\n\n", start)) continue;
        let frames = buf.split("\n\n");
        buf = frames.pop();
        for (const frame of frames) {
          const data = frame.split("\n").find((x) => x.startsWith("data: "));
          if (data) {
            let v = JSON.parse(data.slice(6));
            seq = v.snapshot.seq;
            update(v);
            if (!["running", "cancelling"].includes(v.snapshot.state)) return;
          }
        }
      }
    } catch {
      if (signal.aborted) return;
    }
    await new Promise((r) => setTimeout(r, 1200));
  }
}
export async function samples() {
  if (!sampleData)
    sampleData = fetch("/samples.json")
      .then((r) => r.json())
      .catch((err) => {
        sampleData = null;
        throw err;
      });
  return sampleData;
}
export function localMetrics(rows) {
  const group = (arr) => {
    const completed = arr.filter(
      (r) => !r.status || r.status === "completed",
    ).length;
    let graded = arr.filter((r) => score(r).score != null),
      correct = graded.filter((r) => score(r).score === 1).length;
    return {
      n: arr.length,
      completed,
      graded: graded.length,
      accuracy: graded.length ? correct / graded.length : null,
      correct,
      score: graded.length
        ? graded.reduce((s, r) => s + score(r).score, 0) / graded.length
        : null,
      coverage: completed ? graded.length / completed : null,
      completion: completed / arr.length,
      success: correct / arr.length,
    };
  };
  return Object.fromEntries(
    [...new Set(rows.map((x) => x.model))].map((m) => {
      const rs = rows.filter((r) => r.model === m);
      const stats = { ...group(rs), cost: 0, usage: {}, sample: true };
      for (let k of ["category", "difficulty"])
        stats[k] = Object.fromEntries(
          [...new Set(rs.map((x) => x[k]))].map((x) => [
            x,
            group(rs.filter((r) => r[k] === x)),
          ]),
        );
      return [m, stats];
    }),
  );
}
export function save(blob, name) {
  let a = document.createElement("a");
  a.download = name;
  a.href = URL.createObjectURL(blob);
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}
export function selectedSample(run, scope) {
  if (!scope) return run;
  const rows = run.rows.filter((row) => row.model === scope);
  return {
    ...run,
    rows,
    models: { [scope]: run.models[scope] },
    config: { ...run.config, models: [scope] },
    estimate: { tasks: rows.length, requests: 0, estimate: 0 },
    events: run.events?.filter((event) => event.model === scope),
  };
}
export function localReport(source, format, scope = "") {
  const run = selectedSample(source, scope);
  const report = {
    sample: true,
    notice: "Precomputed grading fixtures. No live model measurements.",
    ...run,
    metrics: localMetrics(run.rows),
  };
  let content = JSON.stringify(report, null, 2);
  if (format === "csv") {
    const cell = (x) =>
      '"' +
      String(x ?? "")
        .replace(/^[\s]*[+=@-]/, (v) => "'" + v)
        .replaceAll('"', '""') +
      '"';
    content = [
      "Sample model,Question,Trial,Verdict,Score,Response,Data",
      ...run.rows.map((r) =>
        [
          r.model,
          r.question,
          r.trial,
          score(r).verdict,
          score(r).score,
          r.response,
          JSON.stringify({
            question: run.questions[r.question],
            record: r,
            metrics: report.metrics[r.model],
            config: run.config,
          }),
        ]
          .map(cell)
          .join(","),
      ),
    ].join("\r\n");
  }
  if (format === "html" || format === "pdf") {
    content =
      "<!doctype html><meta charset=utf-8><title>ModelBench sample</title><style>body{font:16px 'Fira Sans',system-ui;padding:20px}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>ModelBench sample</h1><pre>" +
      JSON.stringify(
        report,
        (k, v) => (k === "image" ? "Chart in application" : v),
        2,
      )
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;") +
      "</pre>";
    if (format === "pdf") {
      const w = window.open("", "_blank");
      if (!w) throw Error("Allow popups to print a sample PDF.");
      w.document.write(content);
      w.document.close();
      w.print();
      return;
    }
  }
  save(
    new Blob([content], { type: "text/plain" }),
    "modelbench-sample." + format,
  );
}
