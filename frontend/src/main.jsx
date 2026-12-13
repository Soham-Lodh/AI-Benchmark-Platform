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
import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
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
import { active, retry } from "./runs.mjs";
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
              : "Credentials and results live in server memory until you end the session, miss heartbeats for two minutes, are idle for 30 minutes, or reach eight hours. Refreshing loses access."}
          </Info>
          <Button icon={Power} onClick={() => open("end")}>
            End session
          </Button>
        </Modal>
      );
    case "end":
      return (
        <Modal title="End this session?">
          <p>
            Any running benchmarks will stop. Unsaved results and connected keys
            will be removed. Export your reports first.
          </p>
          <Button
            kind="danger"
            busy={busy}
            onClick={async () => {
              wait(true);
              try {
                if (!preview)
                  await request("sessions/current", null, { method: "DELETE" });
                window.dispatchEvent(new Event("expired"));
              } catch (e) {
                warn(e);
              } finally {
                wait(false);
              }
            }}
          >
            End session and clear results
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
    case "retry":
      return (
        <Modal title="Retry failed tasks?">
          <p>
            Resubmitting timed-out requests can incur duplicate charges. The
            existing spending and request limits still apply.
          </p>
          <Button
            kind="primary"
            busy={busy}
            onClick={async () => {
              wait(true);
              try {
                await retry(data.run);
                close();
              } catch (e) {
                warn(e);
              } finally {
                wait(false);
              }
            }}
          >
            Confirm retry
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
          <a
            href="/docs/"
            target="_blank"
            rel="noreferrer"
            className="btn"
          >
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
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [loc]);
  useEffect(() => {
    let disposed = false,
      timer;
    const end = () => {
      disposed = true;
      clearInterval(timer);
      Object.values(useApp.getState().runs).forEach((r) => r.control?.abort());
      clear();
      reset();
      patch({ providers: {}, runs: {}, modal: null, ended: true, data: {} });
    };
    window.addEventListener("expired", end);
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
    };
  }, []);
  // Keep the initial HTML orb running until we have content or an error.
  if (!meta && !ended && !notice) return null;
  if (!meta || ended)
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
          <button className="brand" onClick={() => go("/")}>
            <img src="/mark.svg" alt="" />
            ModelBench
          </button>
          <div className="links">
            {[
              ["/", "Workspace", LayoutGrid],
              ["/runs", "Run history", History],
              ["/bank", "Question bank", BookOpen],
            ].map(([path, label, Icon]) => (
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
              {preview ? "Preview session" : "Session active"}
              <ChevronDown />
            </button>
          </div>
        </div>
      </nav>
      <main className="shell">
        {notice && (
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
        {seconds != null && seconds < 120 && (
          <div className="warning row">
            Session expiring in under two minutes. Export your results.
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
            <Route path="/bank">
              <Bank />
            </Route>
            <Route path="/runs/:run">{(p) => <RunPage run={p.run} />}</Route>
            <Route path="/runs">
              <HistoryPage />
            </Route>
            <Route>
              <Setup />
            </Route>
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
