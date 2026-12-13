import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Router, Route, Switch, useLocation } from "wouter";
import { useHashLocation } from "wouter/use-hash-location";
import {
  ChevronDown,
  CircleHelp,
  ShieldCheck,
  History,
  BookOpen,
  LayoutGrid,
  Power,
  LoaderCircle,
  Play,
  Activity,
  FlaskConical,
  Check,
  X,
  RefreshCw,
  ChevronRight,
} from "lucide-react";
import "./style.css";
import {
  useApp,
  Logo,
  Modal,
  Button,
  Connect,
  Filters,
  Info,
  Pairs,
  ChartInfo,
} from "./ui.jsx";
import { request, labels, clear, startSession, preview } from "./service.mjs";
import { active, stop } from "./runs.mjs";
import { Setup, Confirm } from "./setup.jsx";
const dashboard = (name) =>
  React.lazy(() =>
    import("./results.jsx").then((module) => ({ default: module[name] })),
  );
const HistoryPage = dashboard("HistoryPage"),
  Bank = dashboard("Bank"),
  RunPage = dashboard("RunPage"),
  Inspector = dashboard("Inspector"),
  Cancel = dashboard("Cancel"),
  Export = dashboard("Export");
function Skeleton() {
  return (
    <div className="stack mt-10" role="status">
      <div className="panel skeleton">Loading workspace…</div>
      <div className="panel skeleton" />
    </div>
  );
}
function Dialogs() {
  const { open, close, data, providers, modal, patch, warn, runs } = useApp();
  const [, go] = useLocation();
  const [busy, wait] = useState(false);
  const component = {
    connect: <Connect />,
    filters: <Filters />,
    confirm: <Confirm />,
    inspect: <Inspector />,
    cancel: <Cancel />,
    export: <Export />,
  }[modal];
  if (component) return component;
  switch (modal) {
    case "question":
      return (
        <Modal title={data.q.title}>
          <ChartInfo q={data.q} />
          <Info>
            {data.q.difficulty} · {data.q.method} grading
          </Info>
        </Modal>
      );
    case "pick":
      return (
        <Modal title="Choose a model provider">
          <p>Connect a provider to discover and select models.</p>
          {Object.keys(labels).map((p) => (
            <Button key={p} kind="full" onClick={() => open("connect", { p })}>
              <Logo name={p} />
              {labels[p]}
              {providers[p] && <Check />}
            </Button>
          ))}
          <Button
            icon={FlaskConical}
            kind="text"
            onClick={() => open("confirm", { sample: true })}
          >
            Try a sample run
          </Button>
        </Modal>
      );
    case "session":
      return (
        <Modal title={preview ? "Preview session" : "Session details"}>
          <Pairs
            items={{
              "Connected providers":
                Object.keys(providers)
                  .map((x) => labels[x])
                  .join(", ") || "None",
              Runs: Object.keys(runs).length,
            }}
          />
          <Info>
            {preview
              ? "Samples stay in this tab. No provider credentials are collected."
              : "Provider keys are removed when a live benchmark ends. Report tools expire after two minutes without a heartbeat, 30 minutes idle or eight hours total. The report stays readable in this tab until you clear it, refresh or leave."}
          </Info>
          <Button icon={Power} onClick={() => open("end")}>
            End session
          </Button>
        </Modal>
      );
    case "clear":
      return (
        <Modal title="Clear reports?">
          <p>
            This removes all reports from this tab. Export any you want to keep
            first.
          </p>
          <Button
            kind="danger"
            onClick={() => window.dispatchEvent(new Event("cleared"))}
          >
            Clear all reports
          </Button>
          <Button onClick={close}>Keep reports</Button>
        </Modal>
      );
    case "end":
      return (
        <Modal title="End this session?">
          <p>
            Active work will stop and provider keys will be removed. Completed
            and partial reports stay in this tab until you clear them, refresh
            or leave.
          </p>
          <Button
            kind="danger"
            busy={busy}
            onClick={async () => {
              wait(true);
              try {
                const running = Object.values(runs).find(active);
                if (running) {
                  await stop(running);
                  go("/runs/" + running.id);
                }
                if (!preview)
                  await request("sessions/current", null, { method: "DELETE" });
                window.dispatchEvent(new Event("disconnected"));
              } catch (e) {
                warn(e);
              } finally {
                wait(false);
              }
            }}
          >
            End session and keep reports
          </Button>
          <Button
            onClick={() => {
              close();
              go("/runs");
            }}
          >
            Review runs
          </Button>
        </Modal>
      );
    case "help":
      return (
        <Modal title="How ModelBench works">
          <p>
            Compare models on identical questions. Choose a preset, adjust the
            settings, then inspect each answer and the evidence behind its
            grade.
          </p>
          <h3>Live benchmarks</h3>
          <p>
            Use your own OpenAI, Gemini, Anthropic or Groq key. Each provider
            bills your account. Strict mode blocks calls without verified rates.
          </p>
          <h3>Sample runs</h3>
          <p>
            Explore the dashboard with precomputed examples. They don’t call a
            provider. Real results require the full app.
          </p>
          <Info>
            Only visible responses and simulated actions are evaluated.
            Generated code execution is disabled. Export before refreshing or
            leaving.
          </Info>
          <a href="/docs/" target="_blank" rel="noreferrer" className="btn">
            Setup and documentation
          </a>
        </Modal>
      );
    default:
      return null;
  }
}
function App() {
  const { meta, modal, open, patch, reset, runs, notice, ended, warn } =
    useApp();
  const [loc, go] = useLocation(),
    [seconds, setSeconds] = useState(null);
  const live = Object.values(runs).find(active);
  const finished = Object.values(runs).find((run) => run.archive);
  const locked = ended || !!finished;
  // Navigate once at delivery. Later history navigation and review updates
  // must not pull a reader away from the page they chose.
  const delivered = React.useRef(null);
  useEffect(() => {
    if (!finished || delivered.current === finished.id) return;
    delivered.current = finished.id;
    patch({ providers: {}, modal: null, data: {}, notice: "" });
    if (loc !== "/runs/" + finished.id) go("/runs/" + finished.id);
    window.scrollTo(0, 0);
  }, [finished?.id]);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [loc]);
  useEffect(() => {
    let disposed = false,
      timer;
    const end = (event) => {
      const manual = event.type === "cleared";
      if (disposed && !manual) return;
      disposed = true;
      clearInterval(timer);
      const reports = {};
      const state = useApp.getState();
      for (const run of Object.values(state.runs)) {
        run.control?.abort();
        if (!manual && (run.archive || (run.sample && !active(run)))) {
          const { control, ticket, events, ...report } = run;
          reports[run.id] = { ...report, reportError: "" };
        }
      }
      clear();
      if (state.meta) reset();
      const reading =
        ["inspect", "export"].includes(state.modal) &&
        reports[state.data?.run?.id];
      patch({
        providers: {},
        runs: reports,
        ended: true,
        alert: "",
        notice: "",
        ...(!reading && { modal: null, data: {} }),
      });
    };
    window.addEventListener("expired", end);
    window.addEventListener("cleared", end);
    window.addEventListener("disconnected", end);
    (async () => {
      await startSession();
      const meta = preview
        ? await fetch("/catalog.json").then((r) => r.json())
        : await request("questions/metadata");
      if (disposed) return;
      patch({ meta });
      reset();
      if (!preview)
        timer = setInterval(async () => {
          try {
            const data = await request("sessions/heartbeat", {});
            setSeconds(data.seconds);
            if (useApp.getState().notice.startsWith("Heartbeat"))
              patch({ notice: "" });
          } catch (e) {
            if (!disposed)
              patch({
                notice: "Heartbeat interrupted. Check your connection.",
              });
          }
        }, 15000);
    })().catch(warn);
    return () => {
      clearInterval(timer);
      window.removeEventListener("expired", end);
      window.removeEventListener("cleared", end);
      window.removeEventListener("disconnected", end);
    };
  }, []);
  // Keep the initial HTML orb running until we have content or an error.
  if (!meta && !ended && !notice) return null;
  if (!meta || (ended && !Object.keys(runs).length))
    return (
      <div className="empty min-h-screen">
        <img src="/mark.svg" width="48" alt="ModelBench" />
        <h2>{ended ? "Session ended" : notice}</h2>
        {(ended || notice) && (
          <Button
            kind="primary"
            onClick={() =>
              location.replace(location.pathname + "?new=" + Date.now())
            }
          >
            Start a new session
          </Button>
        )}
      </div>
    );
  return (
    <>
      <nav>
        <div className="shell nav">
          <button className="brand" onClick={() => go(locked ? "/runs" : "/")}>
            <img src="/mark.svg" alt="" />
            ModelBench
          </button>
          <div className="links">
            {[
              ["/", "Workspace", LayoutGrid],
              ["/runs", "Run history", History],
              ["/bank", "Question bank", BookOpen],
            ]
              .filter(([path]) => !locked || path !== "/")
              .map(([path, label, Icon]) => (
                <button
                  key={path}
                  aria-current={
                    (path === "/" ? loc === "/" : loc.startsWith(path))
                      ? "page"
                      : undefined
                  }
                  onClick={() => go(path)}
                >
                  <Icon />
                  {label}
                </button>
              ))}
          </div>
          {ended ? (
            <Button icon={Power} onClick={() => open("clear")}>
              Clear reports
            </Button>
          ) : (
            <div className="actions">
              <Button
                kind="icon help"
                aria-label="Help"
                icon={CircleHelp}
                onClick={() => open("help")}
              />
              <span className="divider" />
              <button className="session" onClick={() => open("session")}>
                <span className="dot" />
                {preview
                  ? "Preview session"
                  : finished
                    ? "Report access"
                    : "Session active"}
                <ChevronDown />
              </button>
            </div>
          )}
        </div>
      </nav>
      <main className="shell">
        {ended && (
          <div className="info mt-4" role="status">
            Session closed. Reports are read-only in this tab. Export before
            refreshing or closing it.
          </div>
        )}
        {!ended && notice && (
          <div className="row warning" role="alert">
            {notice}
            <Button
              kind="icon"
              icon={X}
              aria-label="Dismiss"
              onClick={() => patch({ notice: "" })}
            />
          </div>
        )}
        {!ended && seconds != null && seconds < 120 && (
          <div className="warning row">
            {finished
              ? "Online review access expires soon. Your report stays open."
              : "Session expiring in under two minutes."}
            <Button
              onClick={() =>
                request("questions/categories")
                  .then(() => setSeconds(null))
                  .catch(warn)
              }
            >
              Stay active
            </Button>
          </div>
        )}
        {live && !loc.endsWith(live.id) && (
          <Button
            kind="full mt-4"
            icon={Activity}
            onClick={() => go("/runs/" + live.id)}
          >
            Benchmark running · View progress
          </Button>
        )}
        <React.Suspense fallback={<Skeleton />}>
          <Switch>
            <Route path="/bank">{ended ? <HistoryPage /> : <Bank />}</Route>
            <Route path="/runs/:run">{(p) => <RunPage run={p.run} />}</Route>
            <Route path="/runs">
              <HistoryPage />
            </Route>
            <Route>{locked ? <HistoryPage /> : <Setup />}</Route>
          </Switch>
        </React.Suspense>
      </main>
      <React.Suspense fallback={<Skeleton />}>
        {modal && <Dialogs key={modal} />}
      </React.Suspense>
    </>
  );
}
createRoot(document.getElementById("root")).render(
  <Router hook={useHashLocation}>
    <App />
  </Router>,
);
