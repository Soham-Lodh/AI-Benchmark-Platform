import json, random, hashlib, copy
from functools import lru_cache
from pydantic import BaseModel, ConfigDict
from .bank import algo, quant, planning, database, evidence, reason, agents

CATEGORIES = {
    "math": ("Mathematical reasoning", 30, quant),
    "logic": ("Logical deduction", 25, reason),
    "algorithms": ("Algorithms & complexity", 25, algo),
    "coding": ("Coding & debugging", 25, algo),
    "optimization": ("Constraint optimization", 25, planning),
    "probability": ("Probability & statistics", 20, quant),
    "data": ("Data interpretation", 20, evidence),
    "science": ("Scientific reasoning", 20, quant),
    "analytical": ("Multi-step analysis", 20, reason),
    "spatial": ("Graph & spatial reasoning", 20, planning),
    "instructions": ("Instruction following", 15, evidence),
    "sql": ("SQL & databases", 15, database),
    "causal": ("Causal reasoning", 15, reason),
    "evidence": ("Evidence & uncertainty", 15, evidence),
    "agents": ("Agentic planning", 10, agents),
}
DIFFICULTY = ["Intermediate", "Advanced", "Expert", "Challenge"]
PRESETS = {"Quick": 15, "Standard": 50, "Advanced": 100, "Comprehensive": 300}
VERSION = "1.1.0"


class Question(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    title: str
    category: str
    difficulty: str
    prompt: str
    method: str
    contract: str
    expected: object
    solver: str
    version: str = VERSION
    required: list[str]
    variant: int
    unit: str | None = None
    atol: float = 0
    rtol: float = 0
    max_score: int = 1
    partial: str
    validation: str = "Programmatic reference checks"


def index():
    rows = []
    for category, (_, n, _) in CATEGORIES.items():
        for i in range(n):
            rows.append((category, i, (i + 0.5) / n))
    order = sorted(rows, key=lambda t: t[2])
    return [
        dict(
            category=c,
            i=i,
            difficulty=DIFFICULTY[int(k >= 45) + int(k >= 150) + int(k >= 255)],
            base=f"{c}-{i + 1:02}",
        )
        for k, (c, i, _) in enumerate(order)
    ]


INDEX = index()


def materialize(row, v):
    # Cache only public deterministic generator output. Never share mutable job state.
    return copy.deepcopy(
        _template(row["category"], row["i"], row["difficulty"], row["base"], v)
    )


@lru_cache(maxsize=384)
def _template(category, index, difficulty, base, v):
    row = dict(category=category, i=index, difficulty=difficulty, base=base)
    c = row["category"]
    q = CATEGORIES[c][2].generate(c, row["i"], v)
    m = q["method"]
    if not q.get("contract"):
        q["contract"] = {
            "numeric": "Return one number or fraction.",
            "sequence": "Return a JSON array in order.",
            "set": "Return a JSON array in any order.",
            "matrix": "Return a JSON array of rows.",
            "exact": "Return the requested value only.",
            "composite": "Return one JSON object.",
        }.get(m, "Return only the requested answer.")
    q.update(
        id=row["base"] + f".{v}",
        variant=v,
        category=c,
        difficulty=row["difficulty"],
        required=["text"]
        + (["image"] if q.get("image") else [])
        + (["tools"] if m == "agent" else []),
        partial="Half for feasible suboptimal or noncompliant success"
        if m in ("path", "optimization", "agent")
        else "Equal weight per field"
        if isinstance(q["expected"], dict)
        else "All or nothing",
    )
    q.update(
        provenance="ModelBench original synthetic task · " + row["base"],
        subcategory=q.get("subcategory", q["title"]),
        estimated_input_tokens=(len(prompt(q).encode()) + 3) // 4,
    )
    return Question.model_validate(q).model_dump(mode="json")


def select(cfg):
    rng = random.Random(cfg.seed)
    groups = []
    for c in CATEGORIES:
        if (
            c not in cfg.categories
            or cfg.mode == "agents"
            and c != "agents"
            or cfg.mode == "models"
            and c == "agents"
        ):
            continue
        pool = [
            r
            for r in INDEX
            if r["category"] == c and r["difficulty"] in cfg.difficulties
        ]
        rng.shuffle(pool)
        groups.append(pool)
    chosen = []
    while any(groups) and len(chosen) < cfg.count:
        rng.shuffle(groups)
        for pool in groups:
            if pool and len(chosen) < cfg.count:
                chosen.append(pool.pop())
    if len(chosen) < cfg.count:
        raise ValueError(
            f"Only {len(chosen)} base questions match these filters. Reduce the question count."
        )
    items = [
        materialize(r, 0 if cfg.seed == 0 else rng.randrange(1, 11)) for r in chosen
    ]
    if cfg.mode == "context":
        from .bank.context import extend

        for q in items:
            extend(q)
    if cfg.mode == "rubric":
        for q in items:
            q.update(
                method="rubric",
                rubric=[
                    "Reach the correct conclusion or a proven equivalent. Reference: "
                    + json.dumps(q["expected"]),
                    "Provide a concise, valid supporting calculation or citation without unsupported claims. Reference: "
                    + q["solver"],
                ],
                partial="Equal weights. Give half credit per criterion for a correct but incomplete claim, zero for missing or contrary evidence.",
                contract="Give the requested answer and a short justification using only verifiable facts or calculations.",
            )
    for q in items:
        q["estimated_input_tokens"] = (len(prompt(q).encode()) + 3) // 4
    return items


def public_metadata():
    return dict(
        categories={
            k: dict(name=name, count=n) for k, (name, n, _) in CATEGORIES.items()
        },
        levels=DIFFICULTY,
        presets=PRESETS,
        version=VERSION,
        items=INDEX,
    )


def described_metadata():
    data = public_metadata()
    data["items"] = [dict(**row, title=materialize(row, 0)["title"]) for row in INDEX]
    return data


def prompt(q):
    return q["prompt"] + "\n\n" + q["contract"]


def fingerprint(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
