import React, { useState, useEffect } from "react";
import { useLocation } from "wouter";
import {
  Boxes,
  Layers,
  Infinity as InfinityIcon,
  Zap,
  Activity,
  Settings2,
  SlidersHorizontal,
  Plus,
  Check,
  ChevronDown,
  Play,
  RotateCcw,
  FlaskConical,
  LockKeyhole,
  ChevronRight,
  GraduationCap,
  BookOpen,
  Database,
  ShieldCheck,
  X,
  Cpu,
  Download,
  LayoutGrid,
  TriangleAlert,
  Layers3,
  BrainCircuit,
  Trophy,
  ChartNoAxesColumn,
  SquareStack,
} from "lucide-react";
import {
  Button,
  Modal,
  Field,
  Select,
  Info,
  Pairs,
  useApp,
  Logo,
} from "./ui.jsx";
import {
  labels,
  id,
  preview,
  presets,
  filterBank,
  request,
  usd,
  defaultCfg,
} from "./service.mjs";
import { simulate, runLive, active, repo } from "./runs.mjs";
import { Wave } from "./Wave.jsx";
function Advanced() {
  const { cfg, configure, providers, meta, open } = useApp();
  const n = (k, label, min, max, step = 1, optional = false) => (
    <Field
      type="number"
      label={label}
      min={min}
      max={max}
      value={cfg[k] ?? ""}
      placeholder={optional ? "Optional" : ""}
      step={step}
      required={!optional}
      onChange={(e) =>
        configure({
          [k]: e.target.value === "" ? null : Number(e.target.value),
        })
      }
    />
  );
  const [judge, setJudge] = useState(cfg.judge?.provider || "");
  return (
    <div className="flow advanced">
      <div className="cols">
        <Select
          label="Benchmark mode"
          value={cfg.mode}
          options={{
            mixed: "Models and agents",
            models: "Models only",
            agents: "Agent simulation",
            ...(!preview
              ? {
                  rubric: "Rubric review",
                  context: "Long context & confidence",
                }
              : {}),
          }}
          onChange={(mode) => {
            let categories = Object.keys(meta.categories).filter((c) =>
              mode === "context"
                ? c === "evidence"
                : mode === "agents"
                  ? c === "agents"
                  : mode === "rubric"
                    ? !["agents", "sql", "coding", "data"].includes(c)
                    : mode !== "models" || c !== "agents",
            );
            configure({
              mode,
              judge: null,
              categories,
              ...(mode === "agents" || mode === "context" ? { count: 10 } : {}),
            });
            if (mode === "agents" || mode === "context")
              useApp.setState({ preset: "Custom" });
          }}
        />
        {n("seed", "Question seed", 0, 2147483647)}
        {n("repetitions", "Repetitions", 1, 5)}
        {!preview && (
          <>
            {n("max_output", "Max output tokens", 64, 8192)}
            {n("timeout", "Timeout (seconds)", 5, 300)}
            {n("temperature", "Temperature", 0, 1, 0.1, true)}
            {n("max_requests", "Request limit", 1, 5000)}
            {n("turns", "Agent turn limit", 1, 10)}
          </>
        )}
      </div>
      {preview ? (
        <Info>
          Samples use base questions. The seed changes their order. Live
          generation and spending controls are available in the full app.
        </Info>
      ) : (
        <>
          <p className="dim">
            Temperature applies only where supported. Use seed 0 for base
            questions.
          </p>
          {cfg.mode === "context" && (
            <Info>
              Each evidence task adds 90–480 distractor records. The model
              chooses a verdict and reports confidence. Long prompts can cost
              more. Check your budget before running.
            </Info>
          )}
          {cfg.mode === "rubric" && (
            <div className="flow">
              <h3>Optional AI judge</h3>
              <Select
                label="Review method"
                value={judge}
                options={{
                  "": "Manual review",
                  ...Object.fromEntries(
                    Object.keys(providers).map((p) => [p, labels[p]]),
                  ),
                }}
                onChange={(provider) => {
                  setJudge(provider);
                  configure({ judge: provider ? { provider, id: "" } : null });
                }}
              />
              {judge && (
                <>
                  <Field
                    label="Independent judge model ID"
                    required
                    value={cfg.judge?.id || ""}
                    onChange={(e) =>
                      configure({
                        judge: { provider: judge, id: e.target.value },
                      })
                    }
                  />
                  <p className="dim">
                    An anonymized response and reference rubric go to this
                    model. Judge requests count toward your budget.
                  </p>
                </>
              )}
            </div>
          )}
          <p className="dim">
            Coding tasks use tracing and debugging. Generated code execution is
            disabled.
          </p>
        </>
      )}
    </div>
  );
}
function RateEditor({ model, change }) {
  const [input, setInput] = useState(model.rates?.input ?? "");
  const [output, setOutput] = useState(model.rates?.output ?? "");
  const valid = [input, output].every(
    (x) => Number(x) > 0 && Number(x) <= 1000000,
  );
  return (
    <div className="flow">
      <strong>{id(model)}</strong>
      <div className="cols">
        <Field
          readOnly={!!model.rates}
          label="Input USD per million"
          type="number"
          min="0"
          step="any"
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <Field
          readOnly={!!model.rates}
          label="Output USD per million"
          type="number"
          min="0"
          step="any"
          value={output}
          onChange={(e) => setOutput(e.target.value)}
        />
      </div>
      {model.rates ? (
        <Button onClick={() => change({ ...model, rates: null })}>
          Remove rates
        </Button>
      ) : (
        <Button
          disabled={!valid}
          onClick={() =>
            change({
              ...model,
              rates: { input: Number(input), output: Number(output) },
            })
          }
        >
          Apply rates
        </Button>
      )}
    </div>
  );
}
function Spending({ estimate }) {
  const { cfg, configure } = useApp();
  const targets = [...cfg.models, ...(cfg.judge?.id ? [cfg.judge] : [])];
  const change = (m, next) =>
    configure(
      m === cfg.judge
        ? { judge: next }
        : { models: cfg.models.map((x) => (x === m ? next : x)) },
    );
  const missing = targets.filter(
    (m) =>
      m.rates ||
      [...(estimate?.models || []), estimate?.judge].some(
        (x) => x?.key === id(m) && x.price.status === "unknown",
      ),
  );
  const amount = (key, label) => (
    <Field
      type="number"
      min={0}
      max={100000}
      step="any"
      label={label}
      value={cfg[key] ?? ""}
      placeholder={key === "budget" ? "Required" : "Optional"}
      required={key === "budget"}
      onChange={(e) =>
        configure({
          [key]: e.target.value === "" ? null : Number(e.target.value),
        })
      }
    />
  );
  return (
    <section className="panel">
      <header className="row">
        <h2>
          <ShieldCheck />
          Spending limits
        </h2>
        <small className="dim">USD</small>
      </header>
      <div className="flow">
        <div className="cols">
          <Select
            label="Spending policy"
            value={cfg.policy}
            options={{
              strict: "Strict budget",
              free: "Confirmed free only",
              uncapped: "Uncapped spending",
            }}
            onChange={(policy) => configure({ policy })}
          />
          {cfg.policy === "strict" && (
            <>
              {amount("budget", "Maximum total")}
              {amount("minimum", "Preferred minimum")}
              {amount("per_model", "Maximum per model")}
            </>
          )}
        </div>
        <p className={cfg.policy === "uncapped" ? "warning" : "dim small"}>
          {cfg.policy === "strict"
            ? "Unknown rates are blocked. The minimum is advisory and never triggers extra requests."
            : cfg.policy === "free"
              ? "Only models you confirm below can run."
              : "Dollar limits are disabled, including for models with unknown pricing."}
        </p>
        {cfg.policy === "strict" && missing.length > 0 && (
          <details open>
            <summary>Pricing for models outside the catalog</summary>
            <div className="flow advanced">
              <p className="dim">
                Use the highest applicable rates on your provider’s pricing
                page. Unpriced calls stay blocked until you apply rates or
                confirm a free tier.
              </p>
              {missing.map((m) => (
                <RateEditor
                  key={id(m)}
                  model={m}
                  change={(next) => change(m, next)}
                />
              ))}
            </div>
          </details>
        )}
        <details
          open={
            cfg.policy === "free" ||
            cfg.models.some((m) => m.free_tier_confirmed) ||
            !!cfg.judge?.free_tier_confirmed
          }
        >
          <summary>Free tier settings</summary>
          <p className="warning">
            Check your account in the provider dashboard first. Selected models
            bypass dollar limits. ModelBench cannot verify your plan.
          </p>
          <div className="checks">
            {targets.map((m) => (
              <label key={(m === cfg.judge ? "judge:" : "") + id(m)}>
                <input
                  type="checkbox"
                  checked={!!m.free_tier_confirmed}
                  onChange={(e) => {
                    change(m, {
                      ...m,
                      rates: null,
                      free_tier_confirmed: e.target.checked,
                    });
                  }}
                />
                <span>
                  I confirmed that {id(m)}
                  {m === cfg.judge ? " (judge)" : ""} cannot incur charges on
                  this account.
                </span>
              </label>
            ))}
          </div>
        </details>
      </div>
    </section>
  );
}
export function Setup() {
  const { cfg, configure, open, meta, providers, patch, preset, runs, reset } =
    useApp();
  const [expand, show] = useState(false),
    [estimate, update] = useState(null),
    [error, err] = useState("");
  const [, navigate] = useLocation();
  const count = filterBank(meta.items, cfg).length,
    models = cfg.models.length,
    connected = Object.keys(providers).length;
  const bad =
    !preview &&
    models &&
    cfg.policy === "strict" &&
    (cfg.budget == null || cfg.minimum > cfg.budget)
      ? "Set a maximum total at least as high as your preferred minimum."
      : !preview &&
          models &&
          cfg.policy === "free" &&
          [...cfg.models, ...(cfg.judge ? [cfg.judge] : [])].some(
            (m) => !m.free_tier_confirmed,
          )
        ? "Confirm each free tier or change the spending policy."
        : cfg.count > count
          ? "Only " +
            count +
            " questions match. Reduce the count or expand your filters."
          : !cfg.count || !cfg.repetitions
            ? "Enter valid question and repetition counts."
            : cfg.count * Math.max(2, models) * cfg.repetitions > 1800
              ? "Reduce the run to 1,800 tasks or fewer."
              : "";
  useEffect(() => {
    let ctrl = new AbortController();
    err("");
    update(null);
    if (preview || !models || bad) return;
    const t = setTimeout(
      () =>
        request("benchmarks/estimate", cfg, { signal: ctrl.signal })
          .then(update)
          .catch((e) => {
            if (!ctrl.signal.aborted) err(e.message);
          }),
      350,
    );
    return () => {
      clearTimeout(t);
      ctrl.abort();
    };
  }, [cfg, bad, models]);
  const blocked =
    !preview &&
    cfg.policy === "strict" &&
    estimate?.models.every((m) => m.price.status === "unknown");
  const changing = Object.values(runs).find(active);
  function submit(e) {
    e.preventDefault();
    if (changing) return navigate("/runs/" + changing.id);
    if (!models && !preview) return open("pick");
    if (!preview && (!estimate || blocked || bad || error)) return;
    open("confirm", { sample: preview, estimate, nonce: crypto.randomUUID() });
  }
  return (
    <>
      <div className="hero">
        <Wave />
        <div>
          <h1>New benchmark</h1>
          <p>Compare AI models across reasoning, accuracy, and cost.</p>
        </div>
      </div>
      <form className="layout" onSubmit={submit}>
        <div className="stack">
          <section className="panel">
            <header className="row">
              <h2>
                <Boxes />
                Model providers
              </h2>
              <span className="dim small">
                {preview ? models + " selected" : connected + " connected"}
              </span>
            </header>
            <div className="providers">
              {Object.entries(labels).map(([p, label]) => {
                const yes = preview
                  ? cfg.models.some((m) => m.provider === p)
                  : providers[p];
                return (
                  <button
                    className={"provider " + (yes ? "on" : "")}
                    key={p}
                    type="button"
                    onClick={() => open("connect", { p })}
                  >
                    <span className="add">{yes ? <Check /> : <Plus />}</span>
                    <Logo name={p} />
                    <span>{label}</span>
                  </button>
                );
              })}
            </div>
            {models > 0 && (
              <div className="tags">
                {cfg.models.map((m) => (
                  <Button
                    key={id(m)}
                    kind="tag"
                    onClick={() =>
                      configure({
                        models: cfg.models.filter((x) => id(m) !== id(x)),
                      })
                    }
                  >
                    <Logo name={m.provider} />
                    {m.id}
                    <X />
                  </Button>
                ))}
              </div>
            )}
          </section>
          {!preview && models > 0 && <Spending estimate={estimate} />}
          <section className="panel">
            <header className="row">
              <h2>
                <SlidersHorizontal />
                Benchmark setup
              </h2>
              <Button
                kind="text"
                icon={RotateCcw}
                onClick={() => {
                  configure({
                    ...defaultCfg,
                    models: cfg.models.map(({ provider, id }) => ({
                      provider,
                      id,
                    })),
                    categories: Object.keys(meta.categories),
                    difficulties: meta.levels,
                  });
                  patch({ preset: "Quick" });
                  show(false);
                }}
              >
                Reset
              </Button>
            </header>
            <div className="field group">
              <span>Preset</span>
              <div className="presets">
                {Object.entries(presets).map(([k, n], i) => {
                  const Icon = [
                    Zap,
                    Layers3,
                    BrainCircuit,
                    InfinityIcon,
                    Settings2,
                  ][i];
                  return (
                    <button
                      key={k}
                      type="button"
                      aria-pressed={preset === k}
                      onClick={() => {
                        patch({ preset: k });
                        configure({ count: n || cfg.count });
                      }}
                    >
                      <Icon />
                      <strong>{k}</strong>
                      <small>{n ? n + " questions" : "Set count"}</small>
                    </button>
                  );
                })}
              </div>
            </div>
            {preset === "Custom" && (
              <Field
                label="Question count"
                type="number"
                min="1"
                max="300"
                value={cfg.count || ""}
                onChange={(e) => configure({ count: +e.target.value })}
                required
              />
            )}
            <div className="cols group">
              {[
                ["categories", "Categories", "All categories", LayoutGrid],
                ["difficulties", "Difficulty", "All levels", ChartNoAxesColumn],
              ].map(([key, name, all, Icon]) => {
                let total =
                  key === "categories"
                    ? Object.keys(meta.categories).length
                    : meta.levels.length;
                return (
                  <div key={key} className="field">
                    <span>{name}</span>
                    <button
                      type="button"
                      className="picker"
                      disabled={
                        key === "categories" &&
                        ["agents", "context"].includes(cfg.mode)
                      }
                      onClick={() => open("filters", { title: name, key })}
                    >
                      <Icon />
                      {cfg[key].length === total
                        ? all
                        : cfg[key].length === 1
                          ? key === "categories"
                            ? meta.categories[cfg[key][0]].name
                            : cfg[key][0]
                          : cfg[key].length + " selected"}
                      <ChevronDown />
                    </button>
                  </div>
                );
              })}
            </div>
            <button
              type="button"
              className="expand row"
              aria-expanded={expand}
              onClick={() => show(!expand)}
            >
              <span>
                <Settings2 />
                Advanced settings
              </span>
              <ChevronDown />
            </button>
            {expand && <Advanced />}
          </section>
        </div>
        <aside>
          <section className="panel summary">
            <header>
              <h2>
                <Activity />
                Run summary
              </h2>
            </header>
            <Pairs
              items={{
                Models: models || "None selected",
                Questions: cfg.count || "—",
                Repetitions: (cfg.repetitions || 0) + "×",
                "Total requests": preview
                  ? models
                    ? cfg.count * cfg.repetitions * models + " sample"
                    : "—"
                  : estimate
                    ? estimate.requests
                    : models
                      ? "…"
                      : "—",
              }}
            />
            <div className="cost">
              <div className="row">
                <span>Estimated cost</span>
                <strong>
                  {preview ? "$0.00" : estimate ? usd(estimate.estimate) : "—"}
                </strong>
              </div>
              {!preview && (
                <span className="dim small">
                  {cfg.policy === "strict"
                    ? "Budget limit " + usd(cfg.budget)
                    : cfg.policy === "free"
                      ? "Confirmed free only"
                      : "No dollar limit"}
                </span>
              )}
            </div>
            {(bad || error) && (
              <p role="alert" className="warning">
                {bad || error}
              </p>
            )}
            {blocked && (
              <p className="warning">
                No selected model has a price. Set rates under Spending limits
                to run within your budget.
              </p>
            )}
            {!blocked && estimate?.warnings?.length > 0 && (
              <p className="warning">{estimate.warnings[0]}</p>
            )}
            <Button
              type="submit"
              kind="primary full run"
              icon={Play}
              disabled={
                !changing &&
                !!(blocked || bad || error || (!preview && models && !estimate))
              }
            >
              {changing
                ? "View active run"
                : preview
                  ? "Run sample"
                  : "Run benchmark"}
            </Button>
            {preview ? (
              <a
                className="btn full secondary"
                href={repo}
                rel="noreferrer"
                target="_blank"
              >
                <Download />
                Get full app
              </a>
            ) : (
              <Button
                kind="full secondary"
                icon={FlaskConical}
                disabled={
                  !!bad || cfg.mode === "context" || cfg.mode === "rubric"
                }
                onClick={() => open("confirm", { sample: true })}
              >
                Try a sample run
              </Button>
            )}
          </section>
          <div className="privacy">
            <LockKeyhole />
            <div>
              <strong>{preview ? "Private preview" : "Session privacy"}</strong>
              <p>
                {preview
                  ? "Explore with sample responses. Connect your own API keys in the full app."
                  : "Keys stay in server memory until the live run finishes, you stop it or the session expires."}
              </p>
            </div>
          </div>
        </aside>
      </form>
    </>
  );
}
export function Confirm() {
  const { data, cfg, warn, close } = useApp(),
    [busy, wait] = useState(false);
  const [, navigate] = useLocation();
  const { estimate, sample } = data;
  const names =
    sample && (!preview || !cfg.models.length)
      ? ["Atlas sample", "Nova sample"]
      : cfg.models.map((m) => m.id);
  async function start() {
    wait(true);
    try {
      const key = sample ? await simulate(cfg) : await runLive(cfg, data.nonce);
      close();
      navigate("/runs/" + key);
    } catch (e) {
      warn(e);
      wait(false);
    }
  }
  return (
    <Modal title={sample ? "Run a sample benchmark" : "Review benchmark"}>
      <p>{names.join(" · ")}</p>
      <Pairs
        items={{
          Questions: cfg.count,
          Repetitions: cfg.repetitions,
          Tasks: cfg.count * cfg.repetitions * names.length,
          ...(!sample
            ? {
                "Planned calls (up to)": estimate.requests,
                "Estimated cost": usd(estimate.estimate),
                "Conservative estimate": usd(estimate.high),
                Budget: cfg.policy === "strict" ? usd(cfg.budget) : cfg.policy,
              }
            : { "Provider charges": "$0.00" }),
        }}
      />
      {sample ? (
        <Info>
          This plays back precomputed grading examples. It uses no API keys and
          provides no evidence about real model performance.
        </Info>
      ) : (
        <>
          {estimate.models.map((m) => (
            <details key={m.key}>
              <summary>
                {m.id} · {m.state} · {m.price.status}
              </summary>
              <p className="dim">
                {m.price.usd_per_million
                  ? "USD per million input, output and cache tokens " +
                    m.price.usd_per_million.join(" / ")
                  : "No verified prices"}
              </p>
              <pre>{JSON.stringify(m.cap, null, 2)}</pre>
            </details>
          ))}
          {estimate.warnings.map((x) => (
            <p className="warning" key={x}>
              {x}
            </p>
          ))}
          <p>
            Provider usage can incur charges. Estimates assume 300 output tokens
            per call and exclude retries. Cancellation can’t reverse accepted
            requests.
          </p>
          {cfg.judge && (
            <p>
              Judge responses with {id(cfg.judge)}. This shares model output
              with the judge provider.
            </p>
          )}
        </>
      )}
      <Button kind="primary full" busy={busy} onClick={start} icon={Play}>
        {sample ? "Start sample" : "Confirm and run"}
      </Button>
    </Modal>
  );
}
