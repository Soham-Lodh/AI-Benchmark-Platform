"""Release fixtures for the explicitly labeled offline sample workspace. No real model outputs."""

import json
from pathlib import Path
from app.catalog import INDEX, materialize, public_metadata
from app.grading import assess
from app.bank.agents import World
from scripts.validate_bank import reference


def sample(q):
    result = []
    for ok in [True, False, None]:
        text = (
            reference(q)
            if ok
            else "No unique answer could be determined."
            if ok is None
            else (
                "SELECT 0"
                if q["method"] == "sql"
                else "0"
                if q["method"] in ("numeric", "visual")
                else "[]"
            )
        )
        world = None
        if q["method"] == "agent":
            w = World(q)
            for to in q["expected"] if ok else ["F"]:
                if w.step({"to": to}) != "Arrived":
                    w.step({"to": to})
            world = w.result()
            text = json.dumps(world["trajectory"])
        result.append(
            dict(response=text, grade=assess(q, text, world=world), agent=world)
        )
    return {
        k: v
        for k, v in q.items()
        if k not in ("environment", "feasible", "fixtures", "chart")
    } | dict(examples=result)


if __name__ == "__main__":
    data = public_metadata()
    Path("sample-output").mkdir(exist_ok=True)
    data["items"] = [dict(**r, title=materialize(r, 0)["title"]) for r in INDEX]
    Path("sample-output/catalog.json").write_text(json.dumps(data, ensure_ascii=False))
    Path("sample-output/samples.json").write_text(
        json.dumps([sample(materialize(r, 0)) for r in INDEX], ensure_ascii=False)
    )
