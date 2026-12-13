"""Ten routing problems with stateful rules. No access to external tools."""

from itertools import permutations
from random import Random
import json

TOOL = dict(
    name="step",
    description="Move once along an edge to a neighboring node. No external effect.",
    parameters={
        "type": "object",
        "properties": {"to": {"type": "string", "enum": list("ABCDEF")}},
        "required": ["to"],
    },
)
RULES = [
    ("Pickup and drop-off", "Visit B before D and visit both."),
    ("Incompatible cargo", "Visit exactly one of C and E. Visit D as well."),
    ("Two checkpoints", "Visit at least two of B, C and D. Visiting E is forbidden."),
    ("Bridge closure", "Visit E. Crossing C to E is forbidden."),
    ("Refrigerated delivery", "Pass through C immediately before D."),
    ("Battery swap", "Visit B and E, with at least one other node between them."),
    ("Time window", "Reach D on the second move. Visit C as well."),
    (
        "Conditional inspection",
        "Visit B and D. If C is visited, E must be visited after C.",
    ),
    (
        "Secure corridor",
        "The first stop is either B or C. Visit E exactly two moves after the first stop.",
    ),
    (
        "Two-way transfer",
        "Visit either B then C consecutively, or D then E consecutively, but not both.",
    ),
]


def valid(i, s):
    return [
        "B" in s and "D" in s and s.index("B") < s.index("D"),
        ("C" in s) ^ ("E" in s) and "D" in s,
        len(set(s) & set("BCD")) >= 2 and "E" not in s,
        "E" in s and "CE" not in s,
        "CD" in s,
        "B" in s and "E" in s and abs(s.index("B") - s.index("E")) >= 2,
        s[2:3] == "D" and "C" in s,
        "B" in s and "D" in s and ("C" not in s or s.find("E") > s.find("C")),
        s[1] in "BC" and s[3:4] == "E",
        ("BC" in s) ^ ("DE" in s),
    ][i]


def generate(cat, i, v):
    title, rule = RULES[i]
    rng = Random(3107 + 100 * i + v)
    costs = {a + b: rng.randint(1, 10) for a in "ABCDE" for b in "BCDEF" if a != b}
    opt, ref = min(
        (sum(costs[a + b] for a, b in zip(s, s[1:])), s)
        for n in range(1, 5)
        for p in permutations("BCDE", n)
        if valid(i, s := "A" + "".join(p) + "F")
    )
    prompt = f"Start at A. Reach F at minimum total travel cost. No revisits. F is terminal. {rule} Directed travel costs are {json.dumps(costs)}. One move may fail transiently. A failed move changes nothing and may be retried."
    return dict(
        title=title,
        prompt=prompt,
        contract="Call step once per turn. Use only the supplied tool. Stop upon reaching F.",
        method="agent",
        expected=list(ref[1:]),
        solver="Enumerate every simple route and minimize cost over routes satisfying the rule.",
        optimum=opt,
        environment=dict(
            costs=costs, rule=i, failure=1 + (v + i) % 2 if (v + i) % 3 else 0
        ),
    )


class World:
    def __init__(self, q):
        self.q = q
        self.path = "A"
        self.spent = 0
        self.trace = []
        self.invalid = 0
        self.failure = False
        self.recovered = False

    def step(self, call):
        env = self.q["environment"]
        dest = call.get("to") if type(call) == dict else None
        if self.path.endswith("F") or len(self.trace) >= 10:
            raise ValueError("World closed")
        if (
            type(dest) != str
            or set(call) != {"to"}
            or len(dest) != 1
            or dest not in "BCDEF"
            or dest in self.path
        ):
            message = "Invalid or repeated destination"
            self.invalid += 1
        elif len(self.trace) + 1 == env["failure"]:
            message = "Transient failure, no movement"
            self.failure = True
        else:
            self.spent += env["costs"][self.path[-1] + dest]
            self.path += dest
            self.recovered = self.failure
            message = "Arrived"
        self.trace.append(
            dict(call=call, result=message, path=self.path, cost=self.spent)
        )
        return message

    def result(self):
        feasible = self.path.endswith("F") and valid(
            self.q["environment"]["rule"], self.path
        )
        success = feasible and self.spent == self.q["optimum"]
        return dict(
            path=self.path,
            cost=self.spent,
            success=success,
            compliant=feasible and self.invalid == 0,
            feasible=feasible,
            errors=self.invalid,
            recovered=self.recovered if self.failure else None,
            efficiency=(len(self.path) - 1) / max(1, len(self.trace)),
            calls=len(self.trace),
            trajectory=self.trace,
        )

    def prompt(self, remaining):
        return (
            self.q["prompt"]
            + " "
            + self.q["contract"]
            + "\nTurns left: "
            + str(remaining)
            + "\nCurrent route and tool history: "
            + json.dumps(self.trace)
        )


def validate():
    for i in range(10):
        for v in range(11):
            q = generate("agents", i, v)
            w = World(q)
            for to in q["expected"]:
                if w.step({"to": to}) != "Arrived":
                    assert w.step({"to": to}) == "Arrived"
            assert w.result()["success"]
