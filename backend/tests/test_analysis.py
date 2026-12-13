from app.analysis import analyze
from app.engine import row_for
from app.grading import verdict
from app.results import metrics


def cohort():
    out = []
    for model in "abc":
        for i in range(24):
            for t in [1, 2]:
                r = row_for(
                    "run",
                    model,
                    dict(id=str(i), category="math", difficulty="Expert"),
                    t,
                )
                r.update(
                    status="completed",
                    grade=verdict(
                        "numeric", int(i < {"a": 22, "b": 4, "c": 15}[model])
                    ),
                    cost={"a": 1, "b": 2, "c": 0.5}[model],
                    latency=1,
                    attempts=[dict(role="model", usage=None)],
                )
                out.append(r)
    return out


def test_paired():
    rows = cohort()
    a = analyze(rows)
    assert a == analyze(rows[::-1])
    pair = a["pairs"][0]
    assert pair["wins"] == 18 and pair["questions"] == 24 and pair["delta"] == 0.75
    assert pair["interval"][0] > 0 and pair["adjusted"] == 3 * (2 / 2**18)
    assert [p["frontier"] for p in a["points"]] == [True, False, True]
    rows[0]["grade"] = verdict("numeric")
    a = analyze(rows)
    assert a["matched"] == 47 and a["pairs"][0]["questions"] == 23
    a = analyze([r for r in rows if int(r["question"]) < 8])
    assert a["pairs"][0]["adjusted"] is None and a["pairs"][0]["interval"] is None


def test_calibration():
    x, y = cohort()[:2]
    for r, score in [(x, 1), (y, 0)]:
        r["grade"] = verdict("calibration", score) | dict(
            confidence=0.75, misled=not score, misleading=True
        )
    m = metrics([x, y])["a"]
    assert m["brier"] == 0.3125 and m["misled_rate"] == 0.5
    assert (
        m["score_variance"] == 0.5 and m["p90"] == 1 and m["output_per_second"] is None
    )
