import React, { useState, useEffect, useRef } from "react";
import { create } from "zustand";
import {
  ChevronDown,
  X,
  LoaderCircle,
  Check,
  ShieldCheck,
  LockKeyhole,
  Download,
  Plug,
  Eye,
  EyeOff,
  Search,
  Plus,
} from "lucide-react";
import {
  labels,
  apiBase,
  preview,
  request,
  id,
  usd,
  presets,
  defaultCfg,
} from "./service.mjs";
import openai from "@lobehub/icons-static-svg/icons/openai.svg";
import gemini from "@lobehub/icons-static-svg/icons/gemini.svg";
import anthropic from "@lobehub/icons-static-svg/icons/claude.svg";
import groq from "@lobehub/icons-static-svg/icons/groq.svg";
export const logos = { openai, gemini, anthropic, groq };
export function Logo({ name }) {
  return (
    <span
      aria-hidden
      className="logo"
      style={{ maskImage: 'url("' + logos[name] + '")' }}
    />
  );
}
export const useApp = create((set, get) => ({
  meta: null,
  cfg: defaultCfg,
  providers: {},
  modal: null,
  preset: "Quick",
  runs: {},
  alert: "",
  notice: "",
  ended: false,
  patch: (data) => set(data),
  configure: (data) => set((s) => ({ cfg: { ...s.cfg, ...data } })),
  open: (modal, data = {}) => set({ modal, data, alert: "" }),
  close: () => set({ modal: null, data: {}, alert: "" }),
  warn: (err) =>
    set(get().modal ? { alert: err.message } : { notice: err.message }),
  updateRun: (r) =>
    set((s) => ({ runs: { ...s.runs, [r.id]: { ...s.runs[r.id], ...r } } })),
  reset: () =>
    set((s) => ({
      cfg: {
        ...defaultCfg,
        categories: Object.keys(s.meta.categories),
        difficulties: s.meta.levels,
      },
      preset: "Quick",
      notice: "",
    })),
}));
export function Button({ icon: Icon, busy, children, kind = "", ...rest }) {
  return (
    <button
      type="button"
      {...rest}
      className={"btn " + kind}
      disabled={busy || rest.disabled}
    >
      {busy ? <LoaderCircle className="spin" /> : Icon && <Icon />}
      {children}
    </button>
  );
}
export function Field({ label, children, ...attrs }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children || <input {...attrs} />}
    </label>
  );
}
export function Select({ label, value, onChange, options, disabled = false }) {
  return (
    <Field label={label}>
      <span className="select">
        <select
          value={value}
          onChange={(e) => onChange(e.target.value)}
          disabled={disabled}
        >
          {Object.entries(options).map(([v, n]) => (
            <option value={v} key={v}>
              {n}
            </option>
          ))}
        </select>
        <ChevronDown />
      </span>
    </Field>
  );
}
export function Modal({ title, children, wide = false }) {
  const { close, alert } = useApp(),
    ref = useRef();
  useEffect(() => {
    const d = ref.current;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      className={wide ? "wide" : ""}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <section>
        <header className="row">
          <h2>{title}</h2>
          <Button kind="icon" icon={X} aria-label="Close" onClick={close} />
        </header>
        <div className="body flow">
          {children}
          {alert && (
            <p className="warning" role="alert">
              {alert}
            </p>
          )}
        </div>
      </section>
    </dialog>
  );
}
export const Info = ({ children }) => (
  <div className="info">
    <ShieldCheck />
    <span>{children}</span>
  </div>
);
export const Pairs = ({ items }) => (
  <dl>
    {Object.entries(items).map(([k, v]) => (
      <div className="row" key={k}>
        <dt>{k}</dt>
        <dd>{v}</dd>
      </div>
    ))}
  </dl>
);
export function ChartInfo({ q }) {
  return (
    <>
      <p className="pre">{q.prompt}</p>
      {q.image && (
        <img
          src={"data:image/png;base64," + q.image}
          alt={"Input plot for " + q.title}
        />
      )}
      <p className="dim pre">{q.contract}</p>
    </>
  );
}
export const toggle = (list, x) =>
  list.includes(x) ? list.filter((t) => t !== x) : [...list, x];
export function Filters() {
  const { data, meta, cfg, configure, close } = useApp();
  const key = data.key,
    all =
      key === "categories"
        ? Object.fromEntries(
            Object.entries(meta.categories).map(([k, v]) => [k, v.name]),
          )
        : Object.fromEntries(meta.levels.map((l) => [l, l]));
  const [picks, set] = useState(cfg[key]);
  return (
    <Modal title={data.title}>
      <div className="row">
        <span>{picks.length} selected</span>
        <Button
          kind="text"
          onClick={() =>
            set(
              picks.length === Object.keys(all).length ? [] : Object.keys(all),
            )
          }
        >
          {picks.length === Object.keys(all).length
            ? "Clear all"
            : "Select all"}
        </Button>
      </div>
      <div className="checks">
        {Object.entries(all).map(([k, n]) => (
          <label key={k}>
            <input
              type="checkbox"
              checked={picks.includes(k)}
              onChange={() => set(toggle(picks, k))}
            />
            {n}
            {key === "categories" && <small>{meta.categories[k].count}</small>}
          </label>
        ))}
      </div>
      <Button
        kind="primary full"
        disabled={!picks.length}
        onClick={() => {
          configure({ [key]: picks });
          close();
        }}
      >
        Apply selection
      </Button>
    </Modal>
  );
}
const links = {
  openai: "https://platform.openai.com/api-keys",
  gemini: "https://aistudio.google.com/apikey",
  anthropic: "https://console.anthropic.com/settings/keys",
  groq: "https://console.groq.com/keys",
};
export function Connect() {
  const { data, close, providers, patch, configure, cfg, warn, open } =
    useApp();
  let p = data.p,
    label = labels[p],
    base = "providers/" + p;
  const [replace, setReplace] = useState(!providers[p]),
    [busy, setBusy] = useState(false),
    [show, visible] = useState(false),
    [manualOnly, manualMode] = useState(false);
  const [query, setQuery] = useState(""),
    [feature, filter] = useState("all"),
    [models, setModels] = useState([]),
    [total, setTotal] = useState(0),
    [manual, enter] = useState(""),
    [note, setNote] = useState(""),
    [probe, verify] = useState(null);
  const key = useRef(null);
  function saveModels(m) {
    configure({ models: m, judge: null });
  }
  function choose(m) {
    let old = cfg.models,
      exists = old.some((t) => id(t) === id(m));
    if (!exists && old.length >= 6) {
      warn(Error("Select up to six models."));
      return;
    }
    saveModels(
      exists
        ? old.filter((t) => id(t) !== id(m))
        : [...old, { provider: p, id: m.id }],
    );
  }
  async function load(offset = 0, signal) {
    try {
      let r = await request(
        base + "/models/search",
        { q: query, feature, offset, limit: 50 },
        { signal },
      );
      setModels((m) => (offset ? [...m, ...r.items] : r.items));
      setTotal(r.total);
    } catch (e) {
      if (!signal?.aborted) warn(e);
    }
  }
  useEffect(() => {
    if (preview || replace) return;
    const c = new AbortController();
    let t = setTimeout(() => load(0, c.signal), 150);
    return () => {
      clearTimeout(t);
      c.abort();
    };
  }, [query, feature, replace]);
  async function act(fn) {
    setBusy(true);
    patch({ alert: "" });
    try {
      await fn();
    } catch (e) {
      warn(e);
    } finally {
      setBusy(false);
    }
  }
  function connect(e) {
    e.preventDefault();
    if (busy) return;
    let secret = key.current.value.trim();
    key.current.value = "";
    visible(false);
    if (!/^[!-~]{8,512}$/.test(secret))
      return warn(Error("Check for spaces or missing characters in the key."));
    act(async () => {
      const response = await request("providers/connect", {
        provider: p,
        key: secret,
        allow_manual: manualOnly,
      });
      patch({ providers: { ...providers, [p]: true } });
      saveModels(cfg.models.filter((m) => m.provider !== p));
      setModels(response.items.slice(0, 50));
      setTotal(response.total);
      setNote(
        response.manual_only
          ? "Discovery unavailable. Credentials are unverified. Use a probe before running."
          : "",
      );
      setReplace(false);
    });
  }
  if (preview)
    return (
      <Modal title={label}>
        <div className="brandline">
          <Logo name={p} /> {label}{" "}
          {p === "anthropic" ? "Claude" : p === "gemini" ? "by Google" : ""}
        </div>
        <p>
          This private preview uses precomputed examples. To connect {label} and
          discover live models, start the full app on your machine.
        </p>
        <Info>
          API key entry is disabled in the preview. No provider requests or
          charges are made here.
        </Info>
        <Button
          kind="primary full"
          icon={Check}
          onClick={() => {
            choose({ provider: p, id: label + " sample" });
            close();
          }}
        >
          {cfg.models.some((m) => m.provider === p) ? "Remove" : "Add"} {label}{" "}
          sample
        </Button>
        <a
          className="btn full"
          href="https://github.com/Soham-Lodh/AI-Benchmark-Platform"
          target="_blank"
          rel="noreferrer"
        >
          <Download />
          Get full app on GitHub
        </a>
      </Modal>
    );
  return (
    <Modal
      title={
        (replace
          ? providers[p]
            ? "Replace key · "
            : "Connect "
          : "Models · ") + label
      }
    >
      {replace ? (
        <form className="flow" onSubmit={connect} autoComplete="off">
          <div className="brandline">
            <Logo name={p} />
            {label}{" "}
            {p === "anthropic" ? "Claude" : p === "gemini" ? "by Google" : ""}
          </div>
          <div>
            <div className="row mb-2">
              <label htmlFor="key">API key</label>
              <a target="_blank" rel="noreferrer" href={links[p]}>
                Get key
              </a>
            </div>
            <div className="inline">
              <input
                id="key"
                ref={key}
                autoCapitalize="none"
                autoCorrect="off"
                data-1p-ignore=""
                data-lpignore="true"
                autoComplete="off"
                spellCheck={false}
                required
                minLength={8}
                maxLength={512}
                type={show ? "text" : "password"}
                placeholder="Paste your API key"
              />
              <Button
                kind="icon"
                icon={show ? EyeOff : Eye}
                aria-label={show ? "Hide key" : "Show key"}
                onClick={() => visible(!show)}
              />
            </div>
          </div>
          <Info>
            Keys go directly to {apiBase}. The server removes them when the live
            run finishes, you stop it or the session expires. Each new
            simulation needs a new connection.
          </Info>
          <label className="check">
            <input
              type="checkbox"
              checked={manualOnly}
              onChange={(e) => manualMode(e.target.checked)}
            />
            Allow manual setup if model listing is unavailable
          </label>
          <Button type="submit" kind="primary full" busy={busy} icon={Plug}>
            {busy ? "Checking access…" : "Connect provider"}
          </Button>
        </form>
      ) : (
        <>
          <div className="row">
            <Button
              kind="text"
              icon={LockKeyhole}
              onClick={() => setReplace(true)}
            >
              Replace key
            </Button>
            <Button
              kind="text"
              busy={busy}
              onClick={() =>
                act(async () => {
                  await request(base, null, { method: "DELETE" });
                  let next = { ...providers };
                  delete next[p];
                  patch({ providers: next });
                  saveModels(cfg.models.filter((m) => m.provider !== p));
                  close();
                })
              }
            >
              Disconnect
            </Button>
          </div>
          <div className="cols">
            <Field
              label="Search models"
              maxLength={140}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Model ID"
            />
            <Select
              label="Capability"
              value={feature}
              onChange={filter}
              options={{
                all: "All models",
                text: "Text",
                image: "Image input",
                tools: "Tools",
                structured: "Structured output",
              }}
            />
          </div>
          <div className="checks">
            {models.map((m) => (
              <div key={m.id} className="choice">
                <label>
                  <input
                    type="checkbox"
                    disabled={m.state === "unsupported"}
                    checked={cfg.models.some((t) => id(t) === id(m))}
                    onChange={() => choose(m)}
                  />
                  <span>
                    {m.id}
                    <small>
                      {m.state} ·{" "}
                      {["text", "image", "tools"]
                        .filter((k) => m.cap[k])
                        .join(" · ")}
                    </small>
                  </span>
                </label>
                <Button
                  kind="text"
                  disabled={m.state === "unsupported"}
                  onClick={() => verify(m)}
                >
                  Test
                </Button>
              </div>
            ))}
            {models.length < total && (
              <Button kind="full" onClick={() => load(models.length)}>
                More models
              </Button>
            )}
            {!models.length && (
              <p>No matching models. Enter an exact ID below.</p>
            )}
          </div>
          <div className="inline">
            <input
              aria-label="Manual model ID"
              maxLength={140}
              autoComplete="off"
              spellCheck={false}
              value={manual}
              onChange={(e) => enter(e.target.value)}
              placeholder="Exact model ID"
            />
            <Button
              icon={Plus}
              busy={busy}
              disabled={
                !/^[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,139}$/.test(manual.trim()) ||
                manual.includes("..")
              }
              onClick={() =>
                act(async () => {
                  let m = await request(base + "/models/search", {
                    manual: manual.trim(),
                  });
                  if (m.state === "unsupported")
                    throw Error("Unsupported model.");
                  setModels((a) => [m, ...a.filter((x) => x.id !== m.id)]);
                  if (!cfg.models.some((x) => id(x) === id(m))) choose(m);
                  enter("");
                })
              }
            >
              Add
            </Button>
          </div>
          {probe && (
            <div className="inset flow">
              <p>
                Test {probe.id} with one billable request of up to 64 output
                tokens.{" "}
                {cfg.policy === "uncapped"
                  ? "No dollar limit applies."
                  : "Probe limit $0.05. Unknown rates are blocked."}{" "}
                This is separate from your benchmark budget.
              </p>
              <Button
                busy={busy}
                disabled={cfg.policy === "free"}
                onClick={() =>
                  act(async () => {
                    const r = await request(base + "/models/test", {
                      id: probe.id,
                      confirmed: true,
                      budget: 0.05,
                      uncapped: cfg.policy === "uncapped",
                    });
                    setNote(probe.id + " verified · " + usd(r.billing.cost));
                    verify(null);
                    load();
                  })
                }
              >
                Confirm test
              </Button>
            </div>
          )}
          {note && <p>{note}</p>}
          <Button kind="primary full" onClick={close}>
            Done
          </Button>
        </>
      )}
    </Modal>
  );
}
