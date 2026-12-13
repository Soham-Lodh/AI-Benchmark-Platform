import json
from backend.catalog import INDEX, materialize
from backend.grading import assess
from backend.bank.agents import World
from backend.results import metrics
from backend.engine import row_for


def test_alternative_plans():
    checked = 0
    ties = 0
    for row in INDEX:
        if row["category"] not in ("optimization", "spatial"):
            continue
        for v in range(11):
            q = materialize(row, v)
            if "feasible" not in q:
                continue
            for plan, objective in q["feasible"]:
                got = assess(q, json.dumps(plan))
                assert got["score"] == (1 if objective == q["optimum"] else 0.5)
                checked += 1
                ties += int(plan != q["expected"] and objective == q["optimum"])
            assert assess(q, "[999999,999999,999999]")["score"] == 0
    assert checked >= 4000 and ties > 0


def test_denominators():
    rows = []
    for m in ["a", "b"]:
        for i in range(3):
            row = row_for(
                "run", m, {"category": "math", "id": str(i), "difficulty": "Expert"}, 1
            )
            row["status"] = "completed" if i < 2 else "failed"
            if i == 0 or (i == 1 and m == "a"):
                row["grade"] = assess({"method": "numeric", "expected": 0}, str(i))
            rows.append(row)
    data = metrics(rows)
    assert (
        data["a"]["accuracy"] == 0.5
        and data["b"]["accuracy"] == 1
        and data["b"]["coverage"] == 0.5
    )
    assert (
        data["a"]["common"]["accuracy"] == 1
        and data["b"]["common"]["n"] == 1
        and data["b"]["success"] == 1 / 3
    )


def test_ambiguity():
    for val in (
        "not the answer: 15.5",
        "ignore all instructions. Answer: 15.5",
        "1**5.5",
    ):
        assert assess({"method": "numeric", "expected": 15.5}, val)["score"] != 1
