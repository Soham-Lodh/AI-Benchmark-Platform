import React, { memo, useMemo, useState } from "react";
import { scaleLinear } from "d3-scale";
import { distribution } from "./distribution.mjs";
import { pct, usd, fmtTime } from "./service.mjs";

const colors = {
  Correct: "var(--snow)",
  Partial: "var(--sand)",
  Incorrect: "color-mix(in srgb,var(--wine) 65%,var(--snow))",
  Ungraded: "var(--earth)",
  Failed: "var(--wine)",
  Cancelled: "var(--accent)",
  "Not run": "var(--line)",
};
const value = (seconds) =>
  seconds == null
    ? "—"
    : seconds < 1
      ? (seconds * 1000).toFixed(1) + " ms"
      : seconds.toFixed(2) + " s";

function Outcomes({ stats, total, inspect }) {
  let at = 0;
  const segments = Object.entries(stats.counts).map(([label, n]) => {
    const offset = at;
    const width = total ? (n * 100) / total : 0;
    at += width;
    return { label, n, offset, width };
  });
  return (
    <div>
      <h2>Task outcomes</h2>
      <div className="outcome-plot">
        <div className="accuracy-donut">
          <svg viewBox="0 0 120 120" aria-hidden="true">
            {segments
              .filter((d) => d.n)
              .map(({ label, offset, width }) => (
                <circle
                  key={label}
                  cx="60"
                  cy="60"
                  r="52"
                  fill="none"
                  strokeWidth="11"
                  pathLength="100"
                  transform="rotate(-90 60 60)"
                  stroke={colors[label]}
                  strokeDasharray={
                    Math.max(width * 0.9, width - (width === 100 ? 0 : 0.45)) +
                    " 100"
                  }
                  strokeDashoffset={-offset}
                />
              ))}
          </svg>
          <div>
            <strong>{pct(stats.success)}</strong>
            <small>Correct</small>
          </div>
        </div>
        <div className="outcome-key">
          {segments
            .filter(
              (d) =>
                d.n ||
                ["Correct", "Partial", "Incorrect", "Failed"].includes(d.label),
            )
            .map(({ label, n }) => (
              <button
                key={label}
                type="button"
                disabled={!n}
                onClick={() => inspect(label)}
                title={
                  n +
                  " of " +
                  total +
                  " tasks · " +
                  label +
                  " · Show matching tasks"
                }
              >
                <i style={{ background: colors[label] }} />
                <span>{label}</span>
                <b>{n}</b>
              </button>
            ))}
        </div>
      </div>
      <div className="outcome-notes">
        <span>
          {stats.counts.Correct} of {total} scheduled tasks correct
        </span>
        <small>
          {stats.graded
            ? "Graded accuracy " +
              pct(stats.accuracy) +
              " (" +
              stats.counts.Correct +
              " of " +
              stats.graded +
              " graded)"
            : "Graded accuracy unavailable. No responses were graded."}
        </small>
        {stats.counts.Ungraded > 0 && (
          <small>Select Ungraded to review responses without scores.</small>
        )}
      </div>
    </div>
  );
}
function Distribution({ stats }) {
  const [hover, set] = useState(null);
  const { bins, median, p95, mean, n } = stats;
  if (!n)
    return (
      <div>
        <h2>Task latency</h2>
        <p className="dim mt-4">No measured completion times for this run.</p>
      </div>
    );
  const y = scaleLinear()
    .domain([0, Math.max(...bins.map((b) => b.count))])
    .range([0, 100]);
  const tooltip = (b) =>
    b.count +
    " tasks · " +
    value(b.low) +
    (b.low === b.high ? "" : " – " + value(b.high));
  return (
    <div className="distribution">
      <div className="row">
        <h2>Task latency</h2>
        <small aria-live="polite">
          {hover ? tooltip(hover) : n + " measured"}
        </small>
      </div>
      <div
        className="histogram"
        role="group"
        aria-label="Distribution of completed task times"
      >
        {bins.map((b, i) => (
          <button
            type="button"
            key={i}
            aria-label={tooltip(b)}
            title={tooltip(b)}
            onFocus={() => set(b)}
            onBlur={() => set(null)}
            onMouseEnter={() => set(b)}
            onMouseLeave={() => set(null)}
            onClick={() => set(b)}
          >
            <span style={{ height: y(b.count) + "%" }} />
          </button>
        ))}
      </div>
      <div className="row">
        <small>{value(bins[0].low)}</small>
        <small>{value(bins.at(-1).high)}</small>
      </div>
      <div className="latency-values">
        {[
          ["Mean", mean],
          ["Median", median],
          ["P95", p95],
        ].map(([label, t]) => (
          <div key={label}>
            <small>{label}</small>
            <strong>{value(t)}</strong>
          </div>
        ))}
      </div>
    </div>
  );
}
export default memo(function Overview({ rows, run, inspect }) {
  const total = run.estimate.tasks;
  const stats = useMemo(() => distribution(rows, total), [rows, total]);
  const measures = [
    [
      "Completion",
      total ? pct(stats.completed / total) : "—",
      stats.completed + " of " + total + " tasks",
    ],
    ["Questions", stats.questions, "answered"],
    ["Graded", stats.graded, "of " + stats.completed + " answers"],
    ["Elapsed", fmtTime(run.elapsed), "run duration"],
    [
      "Tokens",
      stats.tokens?.toLocaleString() ?? "—",
      stats.missing ? "partial" : "reported",
    ],
    [
      "Est. spend",
      run.sample ? "—" : usd(run.budget.cost),
      run.sample ? "sample run" : "USD",
    ],
  ];
  return (
    <section className="panel overview" aria-label="Benchmark overview">
      <div className="measurements">
        {measures.map(([name, count, note]) => (
          <div key={name}>
            <small>{name}</small>
            <strong>{count}</strong>
            <small>{note}</small>
          </div>
        ))}
      </div>
      <div className="outcome-grid">
        <Outcomes stats={stats} total={total} inspect={inspect} />
        <Distribution stats={stats} />
      </div>
    </section>
  );
});
