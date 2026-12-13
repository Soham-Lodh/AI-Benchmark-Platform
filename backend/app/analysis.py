"""Paired comparisons for the observed, jointly graded question set."""

from collections import defaultdict
from itertools import combinations
from statistics import mean, median
from math import comb
import numpy as np
from .engine import value


def pair(a, b, left, right):
    # Cluster trials by question. Keep only fully matched, fully graded clusters.
    byq = defaultdict(list)
    for question, trial in sorted(left.keys() | right.keys()):
        x, y = left.get((question, trial)), right.get((question, trial))
        scores = [
            value(r)["score"] if r and r["status"] == "completed" else None
            for r in (x, y)
        ]
        byq[question].append(
            None if None in scores else int(scores[0] == 1) - int(scores[1] == 1)
        )
    differences = [mean(v) for v in byq.values() if None not in v]
    n = len(differences)
    wins = sum(d > 0 for d in differences)
    losses = sum(d < 0 for d in differences)
    discord = wins + losses
    p = ci = None
    if n >= 20 and len(set(differences)) > 1:
        rng = np.random.default_rng(461)
        means = rng.choice(differences, (2000, n)).mean(axis=1)
        ci = np.quantile(means, [0.025, 0.975]).tolist()
    if n >= 20 and discord >= 6:
        p = min(
            1.0,
            2
            * sum(comb(discord, k) for k in range(min(wins, losses) + 1))
            / 2**discord,
        )
    return dict(
        left=a,
        right=b,
        questions=n,
        excluded=len(byq) - n,
        wins=wins,
        losses=losses,
        ties=n - discord,
        delta=mean(differences) if n else None,
        interval=ci,
        p=p,
        adjusted=None,
    )


def analyze(rows):
    candidates = defaultdict(dict)
    for r in rows:
        candidates[r["model"]][(r["question"], r["trial"])] = r
    names = sorted(candidates)
    pairs = [
        pair(a, b, candidates[a], candidates[b]) for a, b in combinations(names, 2)
    ]
    adjusted = 0
    for i, item in enumerate(
        sorted([p for p in pairs if p["p"] is not None], key=lambda x: x["p"])
    ):
        adjusted = max(adjusted, min(1, item["p"] * (len(pairs) - i)))
        item["adjusted"] = adjusted
    matched = (
        set.intersection(
            *[
                {
                    k
                    for k, r in rs.items()
                    if r["status"] == "completed" and value(r)["score"] is not None
                }
                for rs in candidates.values()
            ]
        )
        if names
        else set()
    )
    points = []
    for name in names:
        shared = [candidates[name][k] for k in sorted(matched)]
        if not shared:
            continue
        costs = [r["cost"] for r in shared]
        times = [r["latency"] for r in shared]
        points.append(
            dict(
                model=name,
                accuracy=mean(value(r)["score"] == 1 for r in shared),
                cost=sum(costs)
                if None not in costs and all(r["attempts"] for r in shared)
                else None,
                median=median(times) if None not in times else None,
                categories={
                    c: mean(
                        value(r)["score"] == 1 for r in shared if r["category"] == c
                    )
                    for c in sorted({r["category"] for r in shared})
                },
                frontier=None,
            )
        )

    def objectives(point):
        return (-point["accuracy"], point["cost"], point["median"])

    available = [p for p in points if None not in objectives(p)]
    if len(available) >= 2:
        for p in available:
            p["frontier"] = not any(
                objectives(p) != objectives(q)
                and all(x <= y for x, y in zip(objectives(q), objectives(p)))
                for q in available
            )
    return dict(
        pairs=pairs,
        matched=len(matched),
        unique_questions=len({q for q, t in matched}),
        points=points,
        methodology="Paired gaps use complete question clusters, equally weighted after averaging binary correctness over trials. 95% percentile intervals use 2,000 seeded question resamples for 20+ questions with variable differences. Exact two-sided sign tests use 20+ questions and 6+ non-ties. Holm correction covers all pairs. Tests concern direction, not gap size. Exploratory only. Missing grades can bias the comparison. Frontier uses all-candidate matched graded trials with known USD and latency, minimizing cost and median time and maximizing accuracy.",
    )
