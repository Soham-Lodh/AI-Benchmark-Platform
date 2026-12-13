import React, { useState, useEffect, useMemo } from "react";
import { useLocation } from "wouter";
import { scaleLinear } from "d3-scale";
import {
  Timer,
  Activity,
  ChartNoAxesColumn,
  FileDown,
  RefreshCw,
  X,
  MonitorCheck,
  Plus,
  BookOpen,
  ChevronRight,
  ChevronDown,
  Clock3,
  History,
  Boxes,
  Filter,
  Check,
  FlaskConical,
  Search,
  LoaderCircle,
  House,
  Square,
  BarChart3,
} from "lucide-react";
import {
  Button,
  Modal,
  Info,
  Pairs,
  useApp,
  ChartInfo,
  Select,
  Field,
} from "./ui.jsx";
import {
  score,
  fmtTime,
  title,
  id,
  pct,
  usd,
  request,
  save,
  samples,
  localReport,
  localMetrics,
  preview,
} from "./service.mjs";
import { active, loadReport, stop } from "./runs.mjs";
import { exportArchive } from "./archive.mjs";
import Overview from "./Overview.jsx";
import { outcome } from "./distribution.mjs";
import Insights from "./Insights.jsx";
import { Wave } from "./Wave.jsx";
const seconds = (x) => (x == null ? "—" : x.toFixed(2) + " s");
const short = (x) => (x.includes("/") ? x.slice(x.indexOf("/") + 1) : x);
const str = (x) =>
  x == null ? "—" : typeof x === "string" ? x : JSON.stringify(x, null, 2);
const options = (xs, all) => ({
  "": all,
  ...Object.fromEntries(xs.map((k) => [k, k])),
});
const bar = scaleLinear().domain([0, 1]).range([0, 100]).clamp(true);
const mnames = {
  success: "Overall success",
  accuracy: "Graded accuracy",
  score: "Partial credit",
  completion: "Completion",
  coverage: "Grading coverage",
};
function Track({ label, value }) {
  return (
    <div
      className="track"
      role="progressbar"
      aria-label={label}
      aria-valuenow={Math.round(value * 100)}
    >
      <div style={{ width: bar(value) + "%" }} />
    </div>
  );
}
function ReportActions({ children }) {
  return (
    <div className="inline flex-wrap report-actions">
      <a
        className="btn"
        href="/"
        target="_blank"
        rel="noreferrer"
        title="Open the home page in a new tab"
      >
        <House />
        Home
      </a>
      {children}
      <a
        href="/workspace/"
        target="_blank"
        rel="noreferrer"
        className="btn primary"
        title="Start in a new tab"
      >
        <Plus />
        New simulation
      </a>
    </div>
  );
}
export function HistoryPage() {
  const { runs, meta, open } = useApp(),
    [, go] = useLocation();
  const list = Object.values(runs).reverse();
  return (
    <>
      <div className="pageTitle row">
        <h1>Run history</h1>
        <ReportActions />
      </div>
      <section className="panel">
        {!list.length ? (
          <div className="empty">
            <History />
            <h2>No runs in this session</h2>
            <p>Start a benchmark or explore a key-free sample.</p>
            <Button onClick={() => go("/")}>Open workspace</Button>
          </div>
        ) : (
          list.map((r) => (
            <button
              className="listing row"
              key={r.id}
              onClick={() => go("/runs/" + r.id)}
            >
              <div>
                <strong>{Object.keys(r.models).map(short).join(" · ")}</strong>
                <small>
                  {new Date(r.created).toLocaleString()} · {r.estimate.tasks}{" "}
                  tasks
                </small>
              </div>
              <span>
                {title(r.state)} <ChevronRight />
              </span>
            </button>
          ))
        )}
      </section>
    </>
  );
}
export function Bank() {
  const { meta, open, warn } = useApp(),
    [q, search] = useState(""),
    [cat, choose] = useState(""),
    [level, filter] = useState("");
  let items = meta.items.filter(
    (i) =>
      (!cat || i.category === cat) &&
      (!level || i.difficulty === level) &&
      (i.title + " " + i.base).toLowerCase().includes(q.toLowerCase()),
  );
  const categories = Object.fromEntries(
    Object.entries(meta.categories).map(([k, c]) => [k, c.name]),
  );
  return (
    <>
      <div className="pageTitle">
        <h1>Question bank</h1>
        <p>
          {meta.items.length} base questions across{" "}
          {Object.keys(meta.categories).length} categories, each with 10
          reproducible variants.
        </p>
      </div>
      <section className="panel flow">
        <div className="filters">
          <Field
            label="Search"
            placeholder="Question title or ID"
            value={q}
            onChange={(e) => search(e.target.value)}
          />
          <Select
            label="Category"
            options={{ "": "All categories", ...categories }}
            value={cat}
            onChange={choose}
          />
          <Select
            label="Difficulty"
            options={options(meta.levels, "All levels")}
            value={level}
            onChange={filter}
          />
        </div>
        <div className="row">
          <span>{items.length} questions</span>
          <span className="dim">Bank v{meta.version}</span>
        </div>
        <div>
          {items.map((i) => (
            <button
              key={i.base}
              className="listing row"
              onClick={async () => {
                try {
                  const q = preview
                    ? (await samples()).find((x) => x.id === i.base + ".0")
                    : await request("questions/" + encodeURIComponent(i.base));
                  open("question", { q });
                } catch (error) {
                  warn(error);
                }
              }}
            >
              <div>
                <strong>{i.title}</strong>
                <small>
                  {categories[i.category]} · {i.base}
                </small>
              </div>
              <span>
                {i.difficulty}
                <ChevronRight />
              </span>
            </button>
          ))}
        </div>
      </section>
    </>
  );
}
function Running({ r }) {
  const totals = Object.values(r.models),
    sum = (k) => totals.reduce((x, y) => x + (y[k] || 0), 0);
  let done = sum("done"),
    fraction = done / r.estimate.tasks;
  const { open } = useApp(),
    [delta, inc] = useState(0);
  useEffect(() => {
    inc(0);
    const timer = setInterval(() => inc((d) => d + 1), 1000);
    return () => clearInterval(timer);
  }, [r.elapsed]);
  return (
    <>
      <div className="hero">
        <Wave active />
        <div>
          <h1>{r.sample ? "Sample in progress" : "Benchmark in progress"}</h1>
          <p className="inline" aria-live="polite">
            <LoaderCircle className="spin" />
            {r.stage || "Preparing questions"}…
          </p>
        </div>
      </div>
      <div className="layout">
        <div className="stack">
          <section className="panel flow">
            <div className="row">
              <h2>
                <Activity />
                Overall progress
              </h2>
              <strong className="big">{pct(fraction)}</strong>
            </div>
            <Track label="Tasks processed" value={fraction} />
            <div className="row dim">
              <span>
                {done} of {r.estimate.tasks} tasks processed
              </span>
              <span>
                <Clock3 /> {fmtTime(r.elapsed + delta)}
              </span>
            </div>
            {Object.entries(r.models).map(([k, v]) => (
              <div key={k} className="inset">
                <div className="row mb-3">
                  <strong>{short(k)}</strong>
                  <span>
                    {v.done} / {v.total}
                  </span>
                </div>
                <Track label={k} value={v.done / v.total} />
                <small>
                  {v.correct} correct · {v.graded} graded · {v.failed} failed ·{" "}
                  {v.skipped} skipped
                </small>
              </div>
            ))}
          </section>
          <section className="panel flow">
            <h2>
              <History />
              Recent activity
            </h2>
            <div>
              {[...(r.events || [])]
                .reverse()
                .slice(0, 5)
                .map((e, i) => (
                  <div key={e.seq} className="listing row">
                    <div>
                      {e.title}
                      <small>{e.model || "Grader"}</small>
                    </div>
                    <span>
                      {e.verdict ||
                        e.status ||
                        {
                          "task.started": r.sample
                            ? "Sample response"
                            : "Request sent",
                          "provider.waiting": "Rate limit wait",
                          "evaluation.started": "Grading",
                        }[e.event] ||
                        "Queued"}
                    </span>
                  </div>
                ))}
            </div>
          </section>
        </div>
        <aside>
          <section className="panel flow">
            <h2>Live results</h2>
            <Pairs
              items={{
                Completed: sum("completed"),
                Remaining: r.estimate.tasks - done,
                "Graded accuracy": pct(
                  sum("graded") ? sum("correct") / sum("graded") : null,
                ),
                "Latest category":
                  [...(r.events || [])].reverse().find((e) => e.category)
                    ?.category || "—",
                "Est. remaining":
                  !r.sample &&
                  done >= 8 &&
                  done < r.estimate.tasks &&
                  r.elapsed > 4 &&
                  !sum("failed") &&
                  !sum("skipped")
                    ? "~" +
                      fmtTime((r.elapsed * (r.estimate.tasks - done)) / done)
                    : "—",
                Failed: sum("failed"),
                Correct: sum("correct"),
                Graded: sum("graded"),
                Tokens: sum("tokens") || "—",
                "Estimated cost": usd(r.budget.cost),
                Reserved: usd(r.budget.reserved || 0),
              }}
            />
            <Button
              kind="secondary full"
              icon={Square}
              onClick={() => open("cancel", { r })}
            >
              Cancel run
            </Button>
          </section>
          {r.sample && (
            <Info>
              Sample playback uses precomputed responses. No provider calls.
            </Info>
          )}
        </aside>
      </div>
    </>
  );
}
export function Cancel() {
  const { data, warn, close } = useApp();
  return (
    <Modal title="Cancel this run?">
      <p>
        Completed results stay available. Requests already accepted by a
        provider may still incur charges.
      </p>
      <Button
        kind="primary full"
        onClick={() => stop(data.r).then(close).catch(warn)}
      >
        Cancel run
      </Button>
      <Button kind="full" onClick={close}>
        Keep running
      </Button>
    </Modal>
  );
}
export function RunPage({ run }) {
  const { runs } = useApp(),
    r = runs[run];
  if (!r) return <HistoryPage />;
  if (active(r)) return <Running r={r} />;
  return <Results run={r} key={run} />;
}
function Results({ run }) {
  const { open, meta, ended } = useApp();
  const all = useMemo(() => {
    if (run.sample) return { ...run, metrics: localMetrics(run.rows) };
    if (!run.archive) return null;
    const { metrics, analysis, rows, manifest } = run.archive;
    return {
      metrics,
      analysis,
      rows,
      models: manifest.models,
      config: manifest.config,
      questions: Object.fromEntries(manifest.questions.map((q) => [q.id, q])),
    };
  }, [run]);
  const inspector = React.useRef(null);
  const [taskSort, sortTasks] = useState("");
  const [group, groupBy] = useState("category"),
    [metric, measure] = useState("success"),
    [filter, select] = useState(""),
    [model, choose] = useState(""),
    [cat, category] = useState(""),
    [q, search] = useState(""),
    [difficulty, level] = useState(""),
    [slow, latency] = useState(""),
    [price, cost] = useState(""),
    [pageIndex, more] = useState(0),
    [sort, order] = useState("success"),
    [asc, reverse] = useState(false);
  const inspect = React.useCallback((label) => {
    search("");
    choose("");
    category("");
    level("");
    latency("");
    cost("");
    select("@" + label);
    more(0);
    inspector.current?.focus({ preventScroll: true });
    inspector.current?.scrollIntoView({ block: "start" });
  }, []);
  useEffect(
    () => more(0),
    [q, cat, filter, model, difficulty, slow, price, taskSort],
  );
  if (run.reportError && !all)
    return (
      <section role="alert" className="panel mt-10">
        <p>Could not refresh this report. {run.reportError}</p>
        <Button onClick={() => loadReport(run.id)}>Try again</Button>
      </section>
    );
  if (!all)
    return (
      <div className="empty skeleton" role="status">
        <LoaderCircle className="spin" />
        Calculating results…
      </div>
    );
  const { rows, metrics, questions, config, models } = all;
  const keys = Object.keys(metrics).sort(
    (a, b) =>
      ((metrics[b][sort] ?? -1) - (metrics[a][sort] ?? -1)) * (asc ? -1 : 1),
  );
  const verdict = (r) =>
    r.status === "completed" ? score(r).verdict : title(r.status);
  const choices = [...new Set(rows.map(verdict))];
  const filtered = rows.filter(
    (x) =>
      (!model || x.model === model) &&
      (!filter || verdict(x) === filter || "@" + outcome(x) === filter) &&
      (!cat || x.category === cat) &&
      (!difficulty || x.difficulty === difficulty) &&
      (!slow || (x.latency != null && x.latency >= Number(slow))) &&
      (!price || (x.cost != null && x.cost <= Number(price))) &&
      (!q ||
        (
          questions[x.question].title +
          " " +
          questions[x.question].prompt +
          " " +
          x.response +
          " " +
          x.question
        )
          .toLowerCase()
          .includes(q.toLowerCase())),
  );
  if (taskSort)
    filtered.sort((a, b) => (b[taskSort] ?? -1) - (a[taskSort] ?? -1));
  const lastPage = Math.max(0, Math.ceil(filtered.length / 30) - 1),
    page = Math.min(pageIndex, lastPage);
  const groups = [...new Set(rows.map((x) => x[group]))];
  const names = Object.fromEntries(
    Object.entries(meta.categories).map(([k, c]) => [k, c.name]),
  );
  const columns = {
    ...mnames,
    median: "Median",
    p90: "P90",
    p95: "P95",
    cost: "Est. cost",
    per_correct: "Cost / correct",
  };
  return (
    <>
      <div className="pageTitle row">
        <div>
          <h1>
            {run.state === "cancelled"
              ? "Partial results"
              : "Benchmark results"}
          </h1>
          <p>
            {run.sample ? "Sample run · " : ""}
            {keys.length} {keys.length === 1 ? "model" : "models"} ·{" "}
            {run.estimate.tasks} tasks ·{" "}
            {new Date(run.created).toLocaleString(undefined, {
              month: "short",
              day: "numeric",
              hour: "numeric",
              minute: "2-digit",
            })}
          </p>
        </div>
        <ReportActions>
          <Button
            kind="secondary"
            icon={FileDown}
            onClick={() => open("export", { run })}
          >
            Export
          </Button>
        </ReportActions>
      </div>
      <div className="stack">
        {run.sample && (
          <Info>
            These are sample answers with precomputed grades. They do not
            measure any provider’s performance.
          </Info>
        )}
        {run.reportError && !ended && (
          <div className="warning" role="alert">
            Showing the last available report. {run.reportError}
            <Button onClick={() => loadReport(run.id)}>Refresh report</Button>
          </div>
        )}
        {run.state === "cancelled" && (
          <div className="info" role="status">
            Stopped manually. Overall success includes all scheduled tasks.
            Unfinished tasks have no score.
          </div>
        )}
        {!run.sample && !ended && (
          <p className="dim small">
            Keys disconnected. Export before refreshing this tab.
          </p>
        )}
        <Overview rows={rows} run={run} inspect={inspect} />
        {keys.length > 0 && (
          <>
            <section className="panel flow">
              <h2>
                <TrophyIcon />
                Model comparison
              </h2>
              <div className="tablewrap">
                <table>
                  <thead>
                    <tr>
                      <th>Model</th>
                      <th>Graded / total</th>
                      {Object.entries(columns).map(([k, v]) => (
                        <th key={k}>
                          <button
                            onClick={() => {
                              reverse(k === sort ? !asc : false);
                              order(k);
                            }}
                          >
                            {v}
                            {sort === k ? (asc ? " ↑" : " ↓") : ""}
                          </button>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {keys.map((k) => {
                      let m = metrics[k];
                      return (
                        <tr key={k}>
                          <td>{short(k)}</td>
                          <td>
                            {m.graded} / {m.n}
                          </td>
                          {Object.keys(columns).map((c) => (
                            <td key={c}>
                              {mnames[c]
                                ? pct(m[c])
                                : ["cost", "per_correct"].includes(c)
                                  ? m[c] == null
                                    ? "—"
                                    : usd(m[c])
                                  : seconds(m[c])}
                            </td>
                          ))}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <p className="dim small">
                Overall success counts correct answers across all scheduled
                tasks. Graded accuracy includes only scored answers. Coverage
                shows how many completed responses were graded. Failed requests
                have no score.
              </p>
              {keys.map((key) => {
                let m = metrics[key];
                return (
                  <details key={key}>
                    <summary>{short(key)} · Usage and reliability</summary>
                    <Pairs
                      items={{
                        "95% Wilson interval":
                          m.interval?.map(pct).join(" – ") || "—",
                        "Common-subset accuracy":
                          pct(m.common?.accuracy) +
                          " · " +
                          (m.common?.n ?? "—") +
                          " tasks",
                        "Input / output tokens":
                          (m.usage.input ?? "—") +
                          " / " +
                          (m.usage.output ?? "—"),
                        "Reasoning tokens": m.usage.reasoning ?? "—",
                        "Mean task time": seconds(m.mean),
                        "Output tokens / round-trip second":
                          m.output_per_second?.toFixed(1) ?? "—",
                        "First token": "Unavailable",
                        "Usage coverage": pct(m.usage_coverage),
                        "Mean provider time": seconds(m.mean_provider_seconds),
                        "Mean grading time":
                          m.mean_grading_seconds != null
                            ? (m.mean_grading_seconds * 1000).toFixed(2) + " ms"
                            : "—",
                        "Accuracy per dollar":
                          m.accuracy_per_dollar?.toFixed(2) ?? "—",
                        "Score std. deviation": m.score_sd?.toFixed(3) ?? "—",
                        "Score variance": m.score_variance?.toFixed(3) ?? "—",
                        "Timeout rate": pct(m.timeout_rate),
                        "Execution failures": pct(m.failure_rate),
                        "Detected format errors": pct(m.invalid_rate),
                        "Needs review": pct(m.review_rate),
                        "Instruction accuracy": pct(m.instruction_accuracy),
                        Consistency: pct(m.consistency),
                        Refusals: pct(m.refusal_rate),
                        "Format compliance": pct(m.format_compliance),
                        "Agent success": pct(m.agent_success),
                        "Tool efficiency": pct(m.agent_efficiency),
                        Recovery: pct(m.agent_recovered),
                        "Judge cost":
                          m.judge_cost == null ? "—" : usd(m.judge_cost),
                      }}
                    />
                    <pre>{str(m.statuses)}</pre>
                  </details>
                );
              })}
              <details>
                <summary>Configuration and pricing</summary>
                <pre>
                  {str({
                    config,
                    models,
                    budget: run.budget,
                    manifest: run.digest,
                  })}
                </pre>
              </details>
            </section>
            {all.analysis && (
              <Insights
                analysis={all.analysis}
                metrics={metrics}
                names={names}
              />
            )}
            <section className="panel flow">
              <div className="row">
                <h2>
                  <BarChart3 />
                  Performance
                </h2>
                <div className="inline chart-controls">
                  <Select
                    label="Group by"
                    options={{ category: "Category", difficulty: "Difficulty" }}
                    value={group}
                    onChange={groupBy}
                  />
                  <Select
                    label="Measure"
                    options={mnames}
                    value={metric}
                    onChange={measure}
                  />
                </div>
              </div>
              <div className="cols charts">
                {groups.map((g) => (
                  <div className="inset" key={g}>
                    <h3>{names[g] || g}</h3>
                    {keys.map((k) => {
                      let v = metrics[k][group][g];
                      return (
                        <div key={k} className="chartrow">
                          <div className="row">
                            <span>
                              {short(k)} · n={v?.n || 0}
                            </span>
                            <b>{pct(v?.[metric])}</b>
                          </div>
                          <Track label={g + " " + k} value={v?.[metric] || 0} />
                        </div>
                      );
                    })}
                  </div>
                ))}
              </div>
            </section>
          </>
        )}
        <section className="panel flow">
          <h2 ref={inspector} tabIndex={-1}>
            <BookOpen />
            Task inspector
          </h2>
          <div className="filters">
            <Field
              label="Search"
              value={q}
              onChange={(e) => search(e.target.value)}
              placeholder="Question or response"
            />
            <Select
              label="Model"
              options={options(keys, "All models")}
              value={model}
              onChange={choose}
            />
            <Select
              label="Outcome"
              options={{
                ...options(choices, "All outcomes"),
                ...(filter.startsWith("@") && {
                  [filter]: filter.slice(1) + " · overview",
                }),
              }}
              value={filter}
              onChange={select}
            />
            <Select
              label="Category"
              options={{ "": "All categories", ...names }}
              value={cat}
              onChange={category}
            />
            <Select
              label="Difficulty"
              options={options(meta.levels, "All levels")}
              value={difficulty}
              onChange={level}
            />
            {!run.sample && (
              <>
                <Select
                  label="Sort tasks"
                  options={{
                    "": "Run order",
                    latency: "Slowest first",
                    tokens: "Most tokens",
                    cost: "Highest cost",
                  }}
                  value={taskSort}
                  onChange={sortTasks}
                />
                <Field
                  type="number"
                  label="Min latency (s)"
                  min="0"
                  step="any"
                  placeholder="Any"
                  value={slow}
                  onChange={(e) => latency(e.target.value)}
                />
                <Field
                  type="number"
                  label="Max cost (USD)"
                  min="0"
                  step="any"
                  placeholder="Any"
                  value={price}
                  onChange={(e) => cost(e.target.value)}
                />
              </>
            )}
          </div>
          <div className="row">
            <small aria-live="polite">{filtered.length} matching tasks</small>
            {filter && (
              <Button kind="text" onClick={() => select("")}>
                Clear outcome
              </Button>
            )}
          </div>
          <div>
            {filtered.slice(page * 30, page * 30 + 30).map((r) => (
              <button
                key={r.id}
                className="row listing"
                onClick={() =>
                  open("inspect", {
                    r,
                    run,
                    all,
                  })
                }
              >
                <div>
                  <strong>{questions[r.question].title}</strong>
                  <small>
                    {short(r.model)} · {r.difficulty} · Trial {r.trial}
                  </small>
                </div>
                <span>
                  {r.reviews.length ? "Reviewed · " : ""}
                  {verdict(r)}
                  <ChevronRight />
                </span>
              </button>
            ))}
          </div>
          {lastPage > 0 && (
            <div className="row">
              <Button disabled={page === 0} onClick={() => more(page - 1)}>
                Previous
              </Button>
              <span>
                Page {page + 1} of {lastPage + 1}
              </span>
              <Button
                disabled={page === lastPage}
                onClick={() => more(page + 1)}
              >
                Next
              </Button>
            </div>
          )}
        </section>
      </div>
    </>
  );
}
function TrophyIcon() {
  return <ChartNoAxesColumn />;
}
export function Inspector() {
  const { data, close, warn, updateRun, ended } = useApp(),
    { r, all, run } = data;
  let q = all.questions[r.question];
  const peers = all.rows.filter(
    (x) => x.question === r.question && x.trial === r.trial,
  );
  const [notes, note] = useState(""),
    [grade, setGrade] = useState(score(r).score ?? 1),
    [side, compare] = useState(false),
    [busy, wait] = useState(false);
  async function submit(e) {
    e.preventDefault();
    wait(true);
    try {
      if (run.sample) {
        const entry = {
          score: +grade,
          manual: true,
          reason: notes,
          time: new Date().toISOString(),
          verdict:
            +grade === 1
              ? "Correct"
              : +grade === 0
                ? "Incorrect"
                : "Partially correct",
        };
        updateRun({
          id: run.id,
          rows: run.rows.map((x) =>
            x.id === r.id ? { ...x, reviews: [...x.reviews, entry] } : x,
          ),
        });
      } else
        await request("benchmarks/" + run.id + "/reviews", {
          task: r.id,
          score: +grade,
          reason: notes,
        });
      if (!run.sample) await loadReport(run.id);
      close();
    } catch (e) {
      warn(e);
    } finally {
      wait(false);
    }
  }
  return (
    <Modal title={q.title} wide>
      <small>
        {q.id} · {q.category} · {q.difficulty} · {q.method}
      </small>
      <ChartInfo q={q} />
      {q.provenance && (
        <small>
          {q.provenance} · {q.subcategory} · ~{q.estimated_input_tokens} text
          tokens
        </small>
      )}
      {peers.length > 1 && (
        <label className="check">
          <input
            type="checkbox"
            checked={side}
            onChange={() => compare(!side)}
          />
          Compare all responses for this trial
        </label>
      )}
      <div className={side ? "cols" : ""}>
        {(side ? peers : [r]).map((x) => (
          <div className="inset flow" key={x.id}>
            <h3>{x.model}</h3>
            <p>
              {x.status} · Trial {x.trial} · {seconds(x.latency)} ·{" "}
              {usd(x.cost)} · {x.tokens?.toLocaleString() ?? "—"} tokens
            </p>
            {x.error && <p className="warning">{x.error}</p>}
            <h4>Response</h4>
            <pre>{x.response || "—"}</pre>
            <h4>Extracted answer</h4>
            <pre>{str(x.grade.extracted)}</pre>
            <h4>
              Automated grade · {x.grade.verdict} · {pct(x.grade.score)}
            </h4>
            <p>{x.grade.evidence}</p>
            {x.reviews.map((v, i) => (
              <div key={i}>
                <h4>Manual review · {pct(v.score)}</h4>
                <p>{v.reason}</p>
                <small>{v.time}</small>
              </div>
            ))}
            <details>
              <summary>Usage, grading and attempts</summary>
              <pre>{str(x)}</pre>
            </details>
          </div>
        ))}
      </div>
      <h3>Reference answer</h3>
      <pre>
        {str(q.expected)} {q.unit || ""}
      </pre>
      <p>{q.solver}</p>
      <details>
        <summary>Acceptance conditions and configuration</summary>
        <pre>{str({ ...q, image: undefined })}</pre>
        <pre>{str({ config: all.config, models: all.models })}</pre>
      </details>
      {!ended && r.status === "completed" && (
        <form onSubmit={submit} className="flow">
          <h3>Review {short(r.model)}</h3>
          <Field
            label="Manual score (0 to 1)"
            type="number"
            min="0"
            max="1"
            step=".01"
            required
            value={grade}
            onChange={(e) => setGrade(e.target.value)}
          />
          <Field label="Reason">
            <textarea
              required
              minLength={2}
              maxLength={500}
              value={notes}
              onChange={(e) => note(e.target.value)}
            />
          </Field>
          <Button kind="primary full" type="submit" busy={busy}>
            Save review
          </Button>
        </form>
      )}
    </Modal>
  );
}
export function Export() {
  const { data, warn, close, ended } = useApp(),
    { run } = data,
    [busy, wait] = useState(""),
    [scope, setScope] = useState(""),
    [fallback, setFallback] = useState(false);
  const names = Object.keys(run.models);
  const name = scope ? "-" + scope.replace(/[^a-zA-Z0-9_.-]/g, "-") : "";
  return (
    <Modal title="Export report">
      <Select
        label="Report scope"
        options={options(names, "All models")}
        value={scope}
        onChange={setScope}
      />
      <p>
        Includes questions, responses, grading evidence, manual reviews and run
        settings.
      </p>
      {["pdf", "csv", "json", "html"].map((f) => (
        <Button
          icon={FileDown}
          key={f}
          busy={busy === f}
          disabled={!!busy}
          onClick={async () => {
            wait(f);
            try {
              if (run.sample) localReport(run, f, scope);
              else if (ended || fallback) exportArchive(run.archive, f, scope);
              else {
                let res = await request(
                  "benchmarks/" +
                    run.id +
                    "/report?format=" +
                    f +
                    (scope ? "&model=" + encodeURIComponent(scope) : ""),
                  null,
                  { raw: true },
                );
                save(
                  await res.blob(),
                  "modelbench-" + run.id.slice(0, 8) + name + "." + f,
                );
              }
              close();
            } catch (e) {
              // The first sign of expiration may be an export request itself.
              if (
                !ended &&
                useApp.getState().ended &&
                run.archive &&
                f !== "pdf"
              ) {
                exportArchive(run.archive, f, scope);
                close();
              } else if (run.archive && !ended && !fallback) {
                setFallback(true);
                warn(
                  Error(
                    "Server export unavailable. Select a format to export the copy in this tab.",
                  ),
                );
              } else warn(e);
            } finally {
              wait("");
            }
          }}
        >
          {f === "pdf" && (run.sample || ended || fallback)
            ? "Print to PDF"
            : f.toUpperCase()}
        </Button>
      ))}
    </Modal>
  );
}
