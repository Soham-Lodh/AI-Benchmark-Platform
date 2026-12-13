"""Result snapshots, common-subset metrics and in-memory exports."""

import math, statistics, collections, json, io, csv, html, textwrap, os
from .engine import value
from .analysis import analyze
from .catalog import prompt
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab import __file__ as rl

FONT = os.getenv("MB_FONT", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
if not os.path.isfile(FONT):
    FONT = os.path.join(os.path.dirname(rl), "fonts", "Vera.ttf")
pdfmetrics.registerFont(TTFont("MB", FONT))
NOTES = [
    "Confidence is the stated probability of a correct choice. Brier score is mean squared probability error for binary graded answers only. Lower is better. Misled rate counts adoption of an incorrect suggestion among misleading items.",
    "P90 and P95 use nearest rank. Output tokens per second includes model round-trip time and provider-reported reasoning tokens where included. Time to first token is unavailable.",
    "Invalid format is detected noncompliance divided by completions. Timeouts and execution failures divide by scheduled tasks. Accuracy per dollar uses accuracy on a 0 to 1 scale and estimated total USD.",
    "Accuracy is fully correct / graded. Score is mean fractional credit among graded attempts. Review overrides are displayed alongside the original.",
    "Coverage is graded / completed. Completion and end-to-end success divide completed and fully correct by scheduled tasks, including skips.",
    "Common accuracy uses only matched question and trial pairs graded by every candidate. Consistency is the share of repeated graded groups with identical scores.",
    "Wilson 95% intervals describe graded trials only. Repetitions can be correlated. Difficulty bands are editorial estimates, not empirical calibration.",
    "Wall time includes queueing inside each task, retries and grading. p95 uses nearest rank. Streaming time to first token is unavailable.",
    "USD estimates use a dated rate snapshot, not provider invoices. Missing usage or rates can make totals unknown. Agent and judge calls count toward the run.",
    "Benchmark scores describe this sample only. They cannot establish general intelligence or private reasoning. Generated code execution is disabled.",
]


def ratio(a, b):
    return a / b if b else None


def wilson(k, n):
    if not n:
        return None
    z = 1.96
    p = k / n
    center = p + z * z / (2 * n)
    span = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return [
        max(0, (center - span) / (1 + z * z / n)),
        min(1, (center + span) / (1 + z * z / n)),
    ]


def summary(rows):
    rated = [value(r)["score"] for r in rows if value(r)["score"] is not None]
    done = sum(r["status"] == "completed" for r in rows)
    n = len(rated)
    correct = rated.count(1)
    return dict(
        n=len(rows),
        completed=done,
        graded=n,
        correct=correct,
        accuracy=ratio(correct, n),
        score=ratio(sum(rated), n),
        coverage=ratio(n, done),
        success=ratio(correct, len(rows)),
        completion=ratio(done, len(rows)),
        interval=wilson(correct, n),
    )


def metrics(rows):
    models = collections.defaultdict(list)
    for r in rows:
        models[r["model"]].append(r)
    common = (
        set.intersection(
            *[
                {
                    (r["question"], r["trial"])
                    for r in sample
                    if value(r)["score"] != None
                }
                for sample in models.values()
            ]
        )
        if rows
        else set()
    )
    out = {}
    for model, sample in models.items():
        a = summary(sample)
        for field in ["category", "difficulty"]:
            a[field] = {
                k: summary([r for r in sample if r[field] == k])
                for k in sorted(set(r[field] for r in sample))
            }
        a["common"] = summary(
            [r for r in sample if (r["question"], r["trial"]) in common]
        )
        times = sorted(
            r["latency"]
            for r in sample
            if r["status"] == "completed" and r["latency"] != None
        )
        a.update(
            median=statistics.median(times) if times else None,
            mean=statistics.mean(times) if times else None,
            p95=times[math.ceil(0.95 * len(times)) - 1] if times else None,
            ttft=None,
        )
        a["p90"] = times[math.ceil(0.90 * len(times)) - 1] if times else None
        scores = [value(r)["score"] for r in sample if value(r)["score"] is not None]
        a["score_sd"] = statistics.stdev(scores) if len(scores) > 1 else None
        a["score_variance"] = statistics.variance(scores) if len(scores) > 1 else None
        a["statuses"] = dict(collections.Counter(r["status"] for r in sample))
        attempts = [t for r in sample for t in r["attempts"]]
        a["timeout_rate"] = a["statuses"].get("timed out", 0) / len(sample)
        a["failure_rate"] = a["statuses"].get("failed", 0) / len(sample)
        a["invalid_rate"] = ratio(
            sum(r["grade"]["format_ok"] is False for r in sample), a["completed"]
        )
        a["review_rate"] = ratio(
            sum(r["grade"]["review"] and not r["reviews"] for r in sample),
            a["completed"],
        )
        a["instruction_accuracy"] = (
            a["category"].get("instructions", {}).get("accuracy")
        )
        calibrated = [
            r
            for r in sample
            if "confidence" in r["grade"] and value(r)["score"] in (0, 1)
        ]
        a["calibration_n"] = len(calibrated)
        a["brier"] = (
            statistics.mean(
                (r["grade"]["confidence"] - value(r)["score"]) ** 2 for r in calibrated
            )
            if calibrated
            else None
        )
        a["confidence"] = (
            statistics.mean(r["grade"]["confidence"] for r in calibrated)
            if calibrated
            else None
        )
        a["calibration_accuracy"] = (
            statistics.mean(value(r)["score"] for r in calibrated)
            if calibrated
            else None
        )
        traps = [r for r in calibrated if r["grade"]["misleading"]]
        a["misled_rate"] = ratio(sum(r["grade"]["misled"] for r in traps), len(traps))
        a["misleading_n"] = len(traps)
        measured = [
            t
            for t in attempts
            if t["role"] == "model"
            and t.get("seconds")
            and t.get("usage")
            and t["status"] == "received"
        ]
        a["output_per_second"] = ratio(
            sum(t["usage"]["output"] for t in measured),
            sum(t["seconds"] for t in measured),
        )
        a["mean_provider_seconds"] = (
            statistics.mean(t["seconds"] for t in measured) if measured else None
        )
        grading_times = [
            r["grading_seconds"] for r in sample if r.get("grading_seconds") is not None
        ]
        a["mean_grading_seconds"] = (
            statistics.mean(grading_times) if grading_times else None
        )
        uses = [t["usage"] for t in attempts if t["usage"]]
        a["usage"] = {
            k: sum(t[k] for t in uses if t.get(k) != None)
            if any(t.get(k) != None for t in uses)
            else None
            for k in ["input", "output", "reasoning", "cached"]
        }
        a["usage_coverage"] = ratio(len(uses), len(attempts))
        billing = [r["cost"] for r in sample]
        a["cost"] = sum(billing) if None not in billing and attempts else None
        a["judge_cost"] = (
            sum(t["cost"] for t in attempts if t["role"] == "judge")
            if a["cost"] != None
            else None
        )
        a["per_correct"] = ratio(a["cost"], a["correct"]) if a["cost"] != None else None
        a["accuracy_per_dollar"] = (
            ratio(a["accuracy"], a["cost"]) if a["accuracy"] is not None else None
        )
        groups = collections.defaultdict(list)
        for r in sample:
            if value(r)["score"] != None:
                groups[r["question"]].append(value(r)["score"])
        repeats = [len(set(g)) == 1 for g in groups.values() if len(g) > 1]
        a["consistency"] = ratio(sum(repeats), len(repeats))
        a["refusal_rate"] = ratio(
            sum(r["grade"]["verdict"] == "Refused" for r in sample), a["completed"]
        )
        formats = [
            r["grade"]["format_ok"] for r in sample if r["grade"]["format_ok"] != None
        ]
        a["format_compliance"] = ratio(sum(formats), len(formats))
        agents = [r["agent"] for r in sample if r["agent"]]
        for key in ["success", "efficiency", "recovered", "compliant"]:
            data = [g[key] for g in agents if g[key] is not None]
            a["agent_" + key] = ratio(sum(data), len(data))
        out[model] = a
    return out


def single_model(snap, key):
    """Scope a copied snapshot before rendering any format. Preserve judge costs."""
    manifest = snap["manifest"]
    info = snap["report"]
    rows = [r for r in snap["rows"] if r["model"] == key]
    snap["rows"] = rows
    snap["previous_attempts"] = [
        [r for r in rs if r["model"] == key] for rs in snap["previous_attempts"]
    ]
    snap["session_probes_separate"] = [
        r for r in snap["session_probes_separate"] if r["model"] == key
    ]
    manifest["models"] = [m for m in manifest["models"] if m["key"] == key]
    config = manifest["config"]
    config["models"] = [
        m for m in config["models"] if m["provider"] + "/" + m["id"] == key
    ]
    summary = info["models"][key]
    info["models"] = {key: summary}
    info["scope"] = (
        "Single candidate. Limits, elapsed time and original digest refer to the full run."
    )
    info["original_digest"] = info.pop("digest")
    attempts = [a for r in rows for a in r["attempts"]]
    known = sum(a["cost"] or 0 for a in attempts)
    missing = any(a["cost"] is None for a in attempts)
    info["budget"] = dict(
        requests=len(attempts),
        known=known,
        cost=None if missing else known,
        unknown=missing,
        reserved=sum((a["reserved"] or 0) for a in attempts if a["cost"] is None),
    )
    info["estimate"] = manifest["estimate"] = {
        "tasks": len(rows),
        "scope": "Per-model actual attempts shown in budget",
    }
    return snap


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def entries(snap):
    yield (
        "Run details",
        {k: v for k, v in snap.items() if k not in ["rows", "manifest", "metrics"]},
    )
    yield (
        "Configuration",
        {k: v for k, v in snap["manifest"].items() if k != "questions"},
    )
    for name, m in snap["metrics"].items():
        yield name, m
    for q in snap["manifest"]["questions"]:
        yield q["id"] + " · " + q["title"], q
    for r in snap["rows"]:
        yield r["model"] + " · " + r["question"] + " · Trial " + str(r["trial"]), r


def summarize(snap):
    snap["metrics"] = metrics(snap["rows"])
    snap["analysis"] = analyze(snap["rows"])
    snap["methodology"] = NOTES
    return snap


def render(snap, fmt):
    summarize(snap)
    if fmt == "json":
        return json.dumps(
            snap, indent=2, ensure_ascii=False
        ).encode(), "application/json"
    if fmt == "csv":
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(
            [
                "section",
                "model",
                "question",
                "trial",
                "status",
                "verdict",
                "score",
                "seconds",
                "USD",
                "response",
                "record_json",
                "part",
            ]
        )

        def safe(txt):
            return (
                "'" + txt
                if isinstance(txt, str)
                and txt.lstrip()[:1] in ["=", "+", "-", "@"]
                or isinstance(txt, str)
                and txt.startswith(("\t", "\r", "\n"))
                else txt
            )

        for title, rec in entries(snap):
            r = rec if "grade" in rec else {}
            v = value(r) if r else {}
            content = compact(rec)
            for start in range(0, len(content), 30000):
                writer.writerow(
                    [
                        safe(x)
                        for x in [
                            title,
                            r.get("model"),
                            r.get("question"),
                            r.get("trial"),
                            r.get("status"),
                            v.get("verdict"),
                            v.get("score"),
                            r.get("latency"),
                            r.get("cost"),
                            r.get("response", "")[:30000] if not start else "",
                            content[start : start + 30000],
                            1 + start // 30000,
                        ]
                    ]
                )
        return stream.getvalue().encode("utf-8-sig"), "text/csv"
    if fmt == "html":
        result = [
            '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>ModelBench report</title><style>body{background:#0a0908;color:#f2f4f3;font:16px "Fira Sans",system-ui;max-width:1000px;margin:auto;padding:4vw}summary,h2{color:#a9927d;font-weight:600;cursor:pointer}details{padding:16px 0;border-bottom:1px solid #5e503f}pre{white-space:pre-wrap;overflow-wrap:anywhere}img{max-width:100%}</style><h1>ModelBench</h1>'
        ]
        for title, rec in entries(snap):
            result.append(
                "<details "
                + ("open" if title == "Run details" else "")
                + "><summary>"
                + html.escape(title)
                + "</summary>"
            )
            if rec.get("image"):
                result.append(
                    '<img alt="Question plot" src="data:image/png;base64,'
                    + html.escape(rec["image"])
                    + '">'
                )
            result.append(
                "<pre>"
                + html.escape(
                    json.dumps(
                        {k: v for k, v in rec.items() if k != "image"},
                        indent=2,
                        ensure_ascii=False,
                    )
                )
                + "</pre></details>"
            )
        return "".join(result).encode(), "text/html"
    stream = io.BytesIO()
    p = canvas.Canvas(stream, pagesize=(595, 842))
    p.setTitle("ModelBench report")

    def new():
        p.setFillColor("#49111c")
        p.rect(0, 792, 595, 50, fill=1, stroke=0)
        p.setFillColor("#f2f4f3")
        p.setFont("MB", 14)
        p.drawString(32, 812, "ModelBench    /    Evaluation report")
        p.drawRightString(560, 812, str(p.getPageNumber()))
        return 765

    y = new()
    for title, rec in entries(snap):
        if y < 110:
            p.showPage()
            y = new()
        p.setFillColor("#49111c")
        p.setFont("MB", 12)
        for line in textwrap.wrap(title, 65):
            p.drawString(32, y, line)
            y -= 18
        if rec.get("image"):
            from reportlab.lib.utils import ImageReader
            import base64

            if y < 290:
                p.showPage()
                y = new()
            p.drawImage(
                ImageReader(io.BytesIO(base64.b64decode(rec["image"]))),
                32,
                y - 230,
                430,
                225,
                preserveAspectRatio=True,
            )
            y -= 240
        for k, v in rec.items():
            if k == "image":
                continue
            content = k + "  " + (v if isinstance(v, str) else compact(v))
            for frag in content.splitlines():
                for line in textwrap.wrap(
                    frag, 92, replace_whitespace=False, drop_whitespace=False
                ) or [""]:
                    if y < 40:
                        p.showPage()
                        y = new()
                    p.setFillColor("#0a0908")
                    p.setFont(
                        "MB",
                        min(9, 525 / max(1, pdfmetrics.stringWidth(line, "MB", 1))),
                    )
                    p.drawString(32, y, line)
                    y -= 12
        y -= 12
    p.save()
    return stream.getvalue(), "application/pdf"
