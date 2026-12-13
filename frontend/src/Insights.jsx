import React, { useState } from "react";
import { Field, Select } from "./ui.jsx";
import { pct, usd } from "./service.mjs";
import { ChartScatter, Scale } from "lucide-react";

const pp = (n) =>
  n == null ? "—" : (n > 0 ? "+" : "") + (n * 100).toFixed(1) + " pp";
const secs = (n) => (n == null ? "—" : n.toFixed(2) + " s");
const fixed = (n) => (n == null ? "—" : n.toFixed(3));
function Scatter({ points, axis }) {
  const data = points.filter((p) => p[axis] != null);
  if (data.length < 2)
    return <p className="dim">Two measured models are needed for this plot.</p>;
  const high = Math.max(...data.map((p) => p[axis])) || 1;
  const label = axis === "cost" ? "Estimated USD" : "Median seconds";
  const fmt = axis === "cost" ? usd : secs;
  return (
    <figure>
      <svg
        viewBox="0 0 460 240"
        className="scatter"
        role="img"
        aria-label={
          "Matched accuracy versus " + label + ". Values in the table below."
        }
      >
        {[0, 0.25, 0.5, 0.75, 1].map((x) => (
          <g key={x}>
            <line x1="56" x2="430" y1={200 - x * 174} y2={200 - x * 174} />
            <text x="46" y={204 - x * 174} textAnchor="end">
              {pct(x)}
            </text>
          </g>
        ))}
        <text x="54" y="224">
          {fmt(0)}
        </text>
        <text x="243" y="224" textAnchor="middle">
          {label}
        </text>
        <text x="430" y="224" textAnchor="end">
          {fmt(high)}
        </text>
        {data.map((p) => (
          <g
            key={p.model}
            transform={
              "translate(" +
              (56 + (374 * p[axis]) / high) +
              " " +
              (200 - 174 * p.accuracy) +
              ")"
            }
          >
            <title>
              {p.model} · {pct(p.accuracy)} · {fmt(p[axis])}
            </title>
            <circle
              r="10"
              fill={p.frontier ? "var(--sand)" : "var(--wine)"}
              stroke="var(--snow)"
            />
            <text
              textAnchor="middle"
              y="4"
              style={{ fill: p.frontier ? "var(--ink)" : "var(--snow)" }}
            >
              {points.indexOf(p) + 1}
            </text>
          </g>
        ))}
      </svg>
      <figcaption className="small dim">
        Accuracy rises upward. Lower {axis === "cost" ? "cost" : "latency"} is
        to the left. Sand marks the three-metric frontier. Equal points can
        overlap.
      </figcaption>
    </figure>
  );
}

export default function Insights({ analysis, metrics, names }) {
  const [axis, setAxis] = useState("cost"),
    [cap, setCap] = useState(""),
    [category, setCategory] = useState("");
  const { points, unique_questions: n, pairs, matched } = analysis;
  const usable = points.filter(
    (p) => cap === "" || (p.cost !== null && p.cost <= Number(cap)),
  );
  const rank = (p) => (category ? p.categories[category] : p.accuracy);
  const leaders = usable.filter(
    (p) => rank(p) === Math.max(...usable.map(rank)),
  );
  const population = Object.keys(metrics);
  return (
    <>
      {population.length>1 && <section className="panel flow">
        <h2>
          <ChartScatter />
          Matched performance
        </h2>
        <p>
          {matched} jointly graded trials across {n} distinct questions.{" "}
          {n < 20
            ? "Too few questions to draw a reliable conclusion."
            : "These estimates describe this run only."}
        </p>
        {points.length > 0 ? (
          <>
            <div className="cols">
              <div className="inset flow">
                <Select
                  label="Compare accuracy against"
                  value={axis}
                  onChange={setAxis}
                  options={{
                    cost: "Estimated cost",
                    median: "Median task latency",
                  }}
                />
                <Scatter points={points} axis={axis} />
              </div>
              <div className="flow">
                <h3>Highest observed accuracy</h3>
                <Select
                  label="Scoring subset"
                  value={category}
                  onChange={setCategory}
                  options={{
                    "": "All matched tasks",
                    ...Object.fromEntries(
                      Object.keys(points[0].categories).map((k) => [
                        k,
                        names[k] || k,
                      ]),
                    ),
                  }}
                />
                <Field
                  label="Maximum matched spend per model (USD)"
                  value={cap}
                  type="number"
                  min="0"
                  placeholder="No cost filter"
                  step="any"
                  onChange={(e) => setCap(e.target.value)}
                />
                <div className="inset flow" aria-live="polite">
                  {leaders.length
                    ? leaders.map((p) => (
                        <div key={p.model}>
                          <strong>
                            {p.model} · {pct(rank(p))}
                          </strong>
                          <p className="small dim">
                            {usd(p.cost)} matched cost · {secs(p.median)} median
                          </p>
                        </div>
                      ))
                    : "No model with known cost fits this cap."}
                </div>
                <small className="dim">
                  The cost filter covers all matched tasks. Excluded or failed
                  calls can still be billed. Rankings are descriptive.
                </small>
              </div>
            </div>
            <div className="tablewrap">
              <table>
                <thead>
                  <tr>
                    {[
                      "Candidate",
                      "Matched accuracy",
                      "Matched cost",
                      "Median",
                      "Frontier",
                    ].map((t) => (
                      <th key={t}>{t}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {points.map((p, i) => (
                    <tr key={p.model}>
                      <td>
                        {i + 1} · {p.model}
                      </td>
                      <td>{pct(p.accuracy)}</td>
                      <td>{usd(p.cost)}</td>
                      <td>{secs(p.median)}</td>
                      <td>
                        {p.frontier == null ? "—" : p.frontier ? "Yes" : "No"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="small dim">
              A model is on the frontier if no other measured model is at least
              as accurate, cheap and fast while improving one of those measures.
              Unknown costs or latencies exclude a model from this calculation.
            </p>
          </>
        ) : (
          <p>
            No jointly graded trials. Inspect outcomes and grading coverage
            below.
          </p>
        )}
        {pairs.length > 0 && (
          <>
            <h3>Paired accuracy differences</h3>
            <div className="tablewrap">
              <table>
                <thead>
                  <tr>
                    {[
                      "First vs second",
                      "Questions",
                      "Excluded",
                      "Win / tie / loss",
                      "Gap",
                      "95% bootstrap",
                      "Adjusted p",
                    ].map((t) => (
                      <th key={t}>{t}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {pairs.map((p) => (
                    <tr key={p.left + " " + p.right}>
                      <td>
                        {p.left}
                        <br />
                        {p.right}
                      </td>
                      <td>{p.questions}</td>
                      <td>{p.excluded}</td>
                      <td>
                        {p.wins} / {p.ties} / {p.losses}
                      </td>
                      <td>{pp(p.delta)}</td>
                      <td>{p.interval?.map(pp).join(" to ") || "—"}</td>
                      <td>
                        {p.adjusted != null && p.adjusted < 0.001
                          ? "<0.001"
                          : fixed(p.adjusted)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="dim small">
              Positive percentage points favor the first model.{" "}
              {analysis.methodology}
            </p>
          </>
        )}
      </section>}
      <section className="panel flow">
        <h2>
          <Scale />
          Reliability and uncertainty
        </h2>
        <div className="cols">
          {population.map((k) => {
            let m = metrics[k],
              high = Math.max(
                1,
                ...population.map(
                  (key) =>
                    (metrics[key].usage.input || 0) +
                    (metrics[key].usage.output || 0),
                ),
              );
            return (
              <div key={k} className="inset flow">
                <h3>{k}</h3>
                <div>
                  <div className="row">
                    <span>Graded accuracy · {m.graded} of {m.n} tasks</span>
                    <strong>{pct(m.accuracy)}</strong>
                  </div>
                  <div className="track range">
                    {m.interval && (
                      <div
                        style={{
                          marginLeft: pct(m.interval[0]),
                          width: pct(m.interval[1] - m.interval[0]),
                        }}
                      />
                    )}
                  </div>
                  <small>
                    95% Wilson range {m.interval?.map(pct).join(" to ") || "—"}
                  </small>
                </div>
                <div>
                  Reported tokens · {m.usage.input ?? "—"} in /{" "}
                  {m.usage.output ?? "—"} out
                  <div className="track segments">
                    <div style={{ width: pct((m.usage.input || 0) / high) }} />
                    <div style={{ width: pct((m.usage.output || 0) / high) }} />
                  </div>
                </div>
                <div>
                  Execution outcomes
                  <div className="track segments">
                    {Object.entries(m.statuses).map(([name, num]) => (
                      <div
                        key={name}
                        title={name}
                        style={{
                          width: pct(num / m.n),
                          background:
                            name === "completed"
                              ? "var(--sand)"
                              : ["failed","timed out"].includes(name)
                                ? "var(--wine)"
                                : name === "cancelled" ? "var(--accent)" : "var(--line)",
                        }}
                      />
                    ))}
                  </div>
                  <small>
                    {Object.entries(m.statuses)
                      .map(([name, num]) => num + " " + name)
                      .join(" · ")}
                  </small>
                </div>
                {!!m.calibration_n && (
                  <div>
                    <h3>Confidence calibration</h3>
                    <p>
                      Mean confidence {pct(m.confidence)} · accuracy{" "}
                      {pct(m.calibration_accuracy)} across {m.calibration_n}{" "}
                      valid predictions.
                    </p>
                    <small>
                      Brier score {fixed(m.brier)} (lower is better) · followed
                      a false suggestion {pct(m.misled_rate)} of{" "}
                      {m.misleading_n} cases.
                    </small>
                  </div>
                )}
              </div>
            );
          })}
        </div>
        <small className="dim">
          Wilson ranges treat trials as independent. Repeated questions can make
          them too narrow. Token bars show reported input in sand and output in
          off-white.
        </small>
      </section>
    </>
  );
}
