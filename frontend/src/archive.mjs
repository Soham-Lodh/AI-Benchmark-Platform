// Archive data is the server's credential-free JSON report, held only in this
// tab. Never serialize the application store or recompute grades in the client.
import { save, score, pct } from "./service.mjs";

export function scopeArchive(archive, model) {
  if (!model) return archive;
  const {
    report,
    manifest,
    metrics,
    rows,
    previous_attempts,
    session_probes_separate,
    methodology,
  } = archive;
  const selected = (r) => r.model === model;
  const subset = rows.filter(selected);
  const attempts = subset.flatMap((r) => r.attempts);
  const known = attempts.reduce((sum, a) => sum + (a.cost ?? 0), 0);
  const unknown = attempts.some((a) => a.cost == null);
  const estimate = { tasks: subset.length };
  const { digest, ...info } = report;
  return {
    report: {
      ...info,
      original_digest: digest,
      scope:
        "Selected candidate only. Time, limits and common-subset metrics refer to the original comparison.",
      models: { [model]: report.models[model] },
      estimate,
      budget: {
        known,
        unknown,
        cost: unknown ? null : known,
        requests: attempts.length,
      },
    },
    manifest: {
      ...manifest,
      estimate,
      models: manifest.models.filter((m) => m.key === model),
      config: {
        ...manifest.config,
        models: manifest.config.models.filter(
          (m) => m.provider + "/" + m.id === model,
        ),
      },
    },
    rows: subset,
    metrics: { [model]: metrics[model] },
    methodology,
    previous_attempts: previous_attempts.map((group) => group.filter(selected)),
    session_probes_separate: session_probes_separate.filter(selected),
  };
}

const escape = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
function cell(value) {
  const text = String(value ?? "");
  return (
    '"' +
    (/^\s*[=+\-@]|^[\t\r\n]/.test(text) ? "'" : "") +
    text.replaceAll('"', '""') +
    '"'
  );
}
export function csvReport({ rows, manifest, ...other }) {
  const lines = [
    "Section,Model,Question,Trial,Status,Verdict,Score,Seconds,USD,Response,Part,Record JSON",
  ];
  const record = (section, obj, columns = Array(9).fill("")) => {
    const data = JSON.stringify(obj);
    for (let i = 0; i < data.length;) {
      let end = Math.min(data.length, i + 30000);
      if (/[\uD800-\uDBFF]/.test(data[end - 1])) end--;
      lines.push(
        [section, ...columns, lines.length, data.slice(i, end)]
          .map(cell)
          .join(","),
      );
      i = end;
    }
  };
  const { questions, ...settings } = manifest;
  record("Report", other);
  record("Configuration", settings);
  for (const q of questions)
    record("Question", q, ["", q.id, ...Array(7).fill("")]);
  for (const r of rows)
    record("Task", r, [
      r.model,
      r.question,
      r.trial,
      r.status,
      score(r).verdict,
      score(r).score,
      r.latency,
      r.cost,
      r.response?.slice(0, 30000),
    ]);
  return lines.join("\r\n");
}
export function htmlReport({ rows, manifest, metrics, ...other }) {
  const pre = (value) =>
    "<pre>" + escape(JSON.stringify(value, null, 2)) + "</pre>";
  const questions = new Map(manifest.questions.map((q) => [q.id, q]));
  const { questions: bank, ...settings } = manifest;
  return (
    '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ModelBench report</title><style>body{margin:3em auto;padding:0 5%;max-width:56rem;font:16px/1.55 "Fira Sans",system-ui;overflow-wrap:anywhere}pre{white-space:pre-wrap;font-size:.85em}h2{border-top:1px solid #a9927d;padding-top:1em;break-after:avoid} @media print{details>*{display:block}}</style><h1>ModelBench report</h1>' +
    Object.entries(metrics)
      .map(
        ([name, m]) =>
          "<h2>" +
          escape(name) +
          "</h2><p>Overall success " +
          escape(pct(m.success)) +
          " · Graded accuracy " +
          escape(pct(m.accuracy)) +
          " · Graded " +
          escape(m.graded) +
          " / " +
          escape(m.n) +
          "</p>",
      )
      .join("") +
    rows
      .map(
        (r) =>
          "<h2>" +
          escape(questions.get(r.question)?.title) +
          "</h2><p>" +
          escape(r.model) +
          " · Trial " +
          escape(r.trial) +
          " · " +
          escape(score(r).verdict) +
          "</p><p>" +
          escape(questions.get(r.question)?.prompt) +
          "</p><pre>" +
          escape(r.response || "—") +
          "</pre><h3>Grade and evidence</h3>" +
          pre({ ...r, response: undefined }),
      )
      .join("") +
    "<h2>Run details and methodology</h2>" +
    pre(other) +
    "<h2>Configuration and metrics</h2>" +
    pre(settings) +
    pre(metrics) +
    "<h2>Question bank and reference answers</h2>" +
    bank.map((q) => pre(q)).join("") +
    "</html>"
  );
}
export function exportArchive(archive, format, model) {
  const data = scopeArchive(archive, model);
  if (format === "pdf") {
    const w = window.open("", "_blank");
    if (!w) throw Error("Allow popups to print this report.");
    w.opener = null;
    w.document.write(htmlReport(data));
    w.document.close();
    w.print();
    return;
  }
  const mime = { csv: "text/csv", json: "application/json", html: "text/html" }[
    format
  ];
  const content =
    format === "csv"
      ? csvReport(data)
      : format === "html"
        ? htmlReport(data)
        : JSON.stringify(data, null, 2);
  const suffix = model ? "-" + model.replace(/[^a-zA-Z0-9_.-]/g, "-") : "";
  save(
    new Blob([content], { type: mime + ";charset=utf-8" }),
    "modelbench-" + data.report.id.slice(0, 8) + suffix + "." + format,
  );
}
