import collections, json, time
from pathlib import Path
from backend.catalog import *
from backend.grading import assess


def reference(q):
    x = q["expected"]
    if isinstance(x, (list, dict)):
        return json.dumps(x)
    return str(x) + (" " + q["unit"] if q.get("unit") else "")


def validate():
    start = time.perf_counter()
    seen = set()
    rows = []
    failed = []
    for row in INDEX:
        try:
            for v in range(11):
                q = materialize(row, v)
                key = fingerprint([prompt(q), q.get("image")])
                if key in seen:
                    raise ValueError("Duplicate task")
                seen.add(key)
                w = None
                if q["method"] == "agent":
                    w = agents.World(q)
                    for dest in q["expected"]:
                        if w.step({"to": dest}) != "Arrived":
                            w.step({"to": dest})
                    w = w.result()
                score = assess(q, reference(q), world=w)
                if score["score"] != 1:
                    raise ValueError(str((reference(q), score))[:400])
                if v == 0:
                    base = {
                        **row,
                        "title": q["title"],
                        "method": q["method"],
                        "reference": q["solver"],
                        "hash": fingerprint(q),
                    }
            rows.append(base)
        except Exception as e:
            if isinstance(e, AttributeError):
                print(str(e))
                raise
            failed.append([row["base"], v, str(e)[:550]])
            print(failed[-1], flush=True)
    summary = dict(
        version=VERSION,
        bases=len(rows),
        rejected=len(failed),
        variants=10 * len(rows),
        unique_instances=len(seen),
        elapsed_seconds=round(time.perf_counter() - start, 3),
        **{
            k: collections.Counter(b[k] for b in rows)
            for k in ["category", "difficulty", "method"]
        },
    )
    print(json.dumps(summary, indent=2))
    Path("docs/bank-validation.json").write_text(
        json.dumps(dict(summary=summary, errors=failed, catalog=rows), indent=2)
    )
    assert len(rows) == 300 and len(seen) == 3300


if __name__ == "__main__":
    validate()
