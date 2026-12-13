/** @typedef {{score: number|null}} Grade */
/** @typedef {{status:string, question:string, grade:Grade, reviews:Grade[], latency:number|null, tokens:number|null, attempts: Array<{usage?:unknown}>}} Task */

/** @param {Task} row */
export function outcome(row) {
  if (row.status !== "completed") {
    if (["failed", "timed out"].includes(row.status)) return "Failed";
    return row.status === "cancelled" ? "Cancelled" : "Not run";
  }
  const score = (row.reviews.at(-1) ?? row.grade).score;
  if (score == null) return "Ungraded";
  return score === 1 ? "Correct" : score === 0 ? "Incorrect" : "Partial";
}

/** @param {Task[]} rows @param {number} scheduled */
export function distribution(rows, scheduled) {
  const counts = {
    Correct: 0,
    Partial: 0,
    Incorrect: 0,
    Ungraded: 0,
    Failed: 0,
    Cancelled: 0,
    "Not run": Math.max(0, scheduled - rows.length),
  };
  const times = [];
  let tokens = 0,
    measured = 0,
    missing = false;
  const questions = new Set();
  for (const row of rows) {
    counts[outcome(row)]++;
    if (row.status === "completed") {
      questions.add(row.question);
      if (row.latency != null && Number.isFinite(row.latency))
        times.push(row.latency);
    }
    if (row.tokens != null) {
      tokens += row.tokens;
      measured++;
    }
    if (row.attempts.some((a) => !a.usage)) missing = true;
  }
  times.sort((a, b) => a - b);
  const n = times.length;
  const median = n
    ? (times[Math.floor((n - 1) / 2)] + times[Math.floor(n / 2)]) / 2
    : null;
  const mean = n ? times.reduce((a, b) => a + b, 0) / n : null;
  const p95 = n ? times[Math.ceil(n * 0.95) - 1] : null;
  const max = times.at(-1) ?? 0;
  const min = times[0] ?? 0;
  const bucketCount = max === min ? 1 : Math.min(16, Math.ceil(Math.sqrt(n)));
  const step = (max - min) / bucketCount;
  const bins = Array.from({ length: n ? bucketCount : 0 }, (_, i) => ({
    low: min + i * step,
    high: i === bucketCount - 1 ? max : min + (i + 1) * step,
    count: 0,
  }));
  for (const t of times)
    bins[step ? Math.min(bucketCount - 1, Math.floor((t - min) / step)) : 0]
      .count++;
  const graded = counts.Correct + counts.Partial + counts.Incorrect;
  return {
    counts,
    graded,
    // The ring includes every scheduled task. Keep that denominator in its centre.
    success: scheduled ? counts.Correct / scheduled : null,
    accuracy: graded ? counts.Correct / graded : null,
    completed: graded + counts.Ungraded,
    questions: questions.size,
    tokens: measured ? tokens : null,
    missing,
    median,
    mean,
    p95,
    bins,
    n,
  };
}
