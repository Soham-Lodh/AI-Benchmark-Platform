import json
from app.bank.context import extend
from app.catalog import INDEX, materialize, select
from app.models import Config
from app.grading import assess


def test_archive():
    unique = set()
    for row in INDEX:
        if row["category"] != "evidence":
            continue
        for variant in range(11):
            original = materialize(row, variant)
            expected = tuple(original["expected"][k] for k in "ABCD")
            q = extend(original)
            unique.add(q["prompt"])
            assert q["choices"][q["expected"]] == expected
            assert len(set(q["choices"].values())) == 4
            for label in q["choices"]:
                grade = assess(
                    q, json.dumps(dict(answer=label.lower(), confidence=0.7))
                )
                assert grade["score"] == int(label == q["expected"])
            for raw in [
                "{}",
                '{"answer":"X","confidence":2}',
                '{"answer":"X","confidence":true}',
            ]:
                assert assess(q, raw)["score"] is None
    assert len(unique) == 165


def test_context_metadata():
    cfg = Config(
        mode="context",
        categories=["evidence"],
        models=[dict(provider="openai", id="gpt-4.1-mini")],
    )
    assert all(
        q["estimated_input_tokens"] > 1000 and q["method"] == "calibration"
        for q in select(cfg)
    )


def test_explicit_aliases():
    q = dict(
        expected="New York", method="exact", normalize_text=True, alternatives=["NYC"]
    )
    assert assess(q, "nyc")["score"] == 1 and assess(q, "new   YORK")["score"] == 1
    assert assess(dict(expected="YES", method="exact"), "yes")["score"] == 0


def test_cache_isolation():
    row = next(q for q in INDEX if q["category"] == "evidence")
    a = materialize(row, 1)
    a["expected"]["A"] = "changed"
    a["prompt"] = "changed"
    b = materialize(row, 1)
    assert b["expected"]["A"] != "changed" and b["prompt"] != "changed"
