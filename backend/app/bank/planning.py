"""Discrete optimization and spatial tasks, v1.0.

Each family checks a finite search or geometric identity against a different
formulation. Candidate-facing prompts contain no solutions or check data.
"""

from collections import deque
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations as choose
from itertools import pairwise, product
from itertools import permutations as perm
from math import comb, gcd, prod
from random import Random


def _answer(title, prompt, value, check, solver, method="numeric", **kwargs):
    assert value == check, (title, value, check)
    return dict(
        title=title,
        prompt=prompt,
        method=method,
        expected=value,
        solver=solver,
        **kwargs,
    )


def _plan(title, prompt, plans, check, solver, best=min, method="optimization"):
    pairs = [[list(plan), score] for plan, score in plans]
    target = best(s for _, s in pairs)
    assert 1 < len(pairs) <= 80 and len({tuple(p) for p, s in pairs}) == len(pairs)
    assert target == check, (title, target, check)
    return {
        "title": title,
        "prompt": prompt,
        "method": method,
        "feasible": pairs,
        "optimum": target,
        "direction": "min" if best is min else "max",
        "solver": solver,
        "expected": next(p for p, s in pairs if s == target),
        "contract": "Return only the requested plan as a JSON array. Any optimal plan in the requested order is accepted.",
    }


def _subsets(n):
    for size in range(n + 1):
        yield from choose(range(n), size)


def _opt(i, v, r):
    rand = r.randint

    def row(n, a=2, b=12):
        return [rand(a, b) for _ in range(n)]

    if i == 0:
        h, k, a, b = 18 + v, rand(18, 29), rand(5, 11), rand(4, 10)
        cases = [
            ((x, y), a * x + b * y)
            for x in range(1, h)
            for y in range(1, k)
            if 3 * x + 2 * y <= h and x + 4 * y <= k and (y < 4 or x >= 3)
        ]
        bound = max(
            a * x + b * min((h - 3 * x) // 2, (k - x) // 4, 3 if x < 3 else k)
            for x in range(1, (h - 2) // 3 + 1)
        )
        return _plan(
            "Two-line production",
            f"Choose counts x and y, both positive integers, maximizing {a}x+{b}y, with 3x+2y≤{h}, "
            f"x+4y≤{k}. Producing at least 4 of y also requires at least 3 of x. Return [x,y].",
            cases,
            bound,
            "For each admissible x, cap y by both resource limits and the conditional rule. Profit increases with y.",
            max,
        )
    if i == 1:
        c = [row(4, 1, 21) for _ in range(4)]
        cases = [
            (p, sum(c[j][p[j]] for j in range(4)))
            for p in perm(range(4))
            if p[0] != 2 and p[3] != 1
        ]

        @lru_cache(None)
        def assign(j, mask):
            if j == 4:
                return 0
            return min(
                [10**5]
                + [
                    c[j][k] + assign(j + 1, mask | 1 << k)
                    for k in range(4)
                    if not mask >> k & 1 and (j, k) not in {(0, 2), (3, 1)}
                ]
            )

        return _plan(
            "Restricted assignment",
            f"Assign workers 0–3 to distinct jobs 0–3. Minimize total cost from this matrix "
            f"(rows are workers): {c}. Worker 0 cannot do job 2, and 3 cannot do job 1. "
            "Return job indices in worker order.",
            cases,
            assign(0, 0),
            "Assign workers successively, carrying a bitmask of jobs already taken. Discard forbidden pairs.",
        )
    if i == 2:
        slots = [(0, 3), (1, 4), (3, 7), (4, 6), (5, 8), (7, 9), (9, 11)]
        value = row(7, 4, 19)
        cases = [
            (s, sum(value[j] for j in s))
            for s in _subsets(7)
            if all(slots[j][1] + 1 <= slots[k][0] for j, k in pairwise(s))
        ]

        @lru_cache(None)
        def future(t):
            return max(
                [0]
                + [value[j] + future(b + 1) for j, (a, b) in enumerate(slots) if a >= t]
            )

        return _plan(
            "Shift handover",
            f"One machine, jobs 0–6 with (start,finish) times {slots} and profits {value}. "
            "At least one time unit must elapse between a job's finish and the next start. "
            "Return a maximum-profit selection in increasing job index order.",
            cases,
            future(0),
            "At each next available time, optimize over the first job and recurse from its finish plus one.",
            max,
        )
    if i == 3:
        kits = [
            [0, 1, 2],
            [3, 4, 5],
            [0, 4],
            [1, 3],
            [2, 5],
            [2, 3, 4],
            [0, 1],
            [5],
            [0, 2],
            [1, 5],
            [3, 4],
        ]
        costs = row(len(kits), 2, 18)
        cases = [
            (s, sum(costs[j] for j in s))
            for s in _subsets(len(kits))
            if sorted(x for j in s for x in kits[j]) == list(range(6))
        ]

        @lru_cache(None)
        def fill(left):
            if not left:
                return 0
            return min(
                [999]
                + [
                    c + fill(left.difference(k))
                    for c, k in zip(costs, kits)
                    if min(left) in k and left.issuperset(k)
                ]
            )

        return _plan(
            "No-duplicate procurement",
            f"Supplier bundles indexed from 0 contain items {kits} and cost {costs} respectively. "
            "Buy each item 0 through 5 exactly once at minimum total cost using whole bundles. "
            "Return the chosen bundle indices in increasing order.",
            cases,
            fill(frozenset(range(6))),
            "Branch on the bundle covering the smallest uncovered item. Discard any bundle overlapping a previous order.",
        )
    if i == 4:
        w, gain, cap = row(7, 3, 9), row(7, 4, 18), 15 + v % 5
        cases = [
            (s, sum(gain[j] for j in s))
            for s in _subsets(7)
            if sum(w[j] for j in s) <= cap
            and (5 not in s or 1 in s)
            and not {2, 4} <= set(s)
        ]

        @lru_cache(None)
        def pack(j, left, prereq, conflict):
            if j == 7:
                return 0
            skip = pack(j + 1, left, prereq, conflict)
            if left < w[j] or (j == 5 and not prereq) or (j == 4 and conflict):
                return skip
            return max(
                skip,
                gain[j]
                + pack(j + 1, left - w[j], prereq or j == 1, conflict or j == 2),
            )

        return _plan(
            "Dependent upgrades",
            f"Upgrades 0–6 cost {w} and yield benefits {gain}. Spend at most {cap}. "
            "Upgrade 5 needs 1, and 2 conflicts with 4. Choose each at most once. "
            "Maximize total benefit and return increasing upgrade indices.",
            cases,
            pack(0, cap, False, False),
            "Knapsack DP stores budget remaining, ownership of prerequisite 1 and the exclusion flag from 2.",
            max,
        )
    if i == 5:
        d = [row(6, 1, 24) for _ in range(5)]
        cases = [
            (s, max(min(d[j][k] for j in s) for k in range(6)))
            for s in choose(range(5), 2)
        ]

        def possible(t):
            cover = [{k for k, x in enumerate(a) if x <= t} for a in d]
            return any(len(a | b) == 6 for a, b in choose(cover, 2))

        return _plan(
            "Emergency depots",
            f"Distances from 5 possible depots to 6 sites, one row per depot: {d}. "
            "Open exactly two distinct depots. Each site uses the nearer open depot. "
            "Minimize the worst site distance and return the two zero-based depot indices in increasing order.",
            cases,
            next(t for t in range(25) if possible(t)),
            "Increase a distance threshold until two depot coverage sets span every site.",
        )
    if i == 6:
        rewards = [row(4, 0, 30) for _ in range(5)]
        cases = [
            (s, [sum(rewards[j][k] for j in s) for k in range(4)])
            for s in choose(range(5), 2)
        ]
        top = [max(col) for col in zip(*(p for _, p in cases))]
        plans = [(s, max(x - y for x, y in zip(top, p))) for s, p in cases]

        def worst_regret(a, b):
            total = 0
            for j, k in choose(range(5), 2):
                for col in range(4):
                    total = max(
                        total,
                        rewards[j][col]
                        + rewards[k][col]
                        - rewards[a][col]
                        - rewards[b][col],
                    )
            return total

        check = min(worst_regret(a, b) for a, b in choose(range(5), 2))
        return _plan(
            "Minimax regret",
            f"Choose two distinct investments among rows 0–4 with scenario payoffs {rewards}. "
            "Pair payoffs add. For each column, regret equals the highest possible pair payoff "
            "in that column minus yours. Minimize maximum regret. Return increasing row indices.",
            plans,
            check,
            "Compute the best pair separately in each scenario, then compare each fixed pair against those four benchmarks.",
        )
    if i == 7:
        d, w = row(4, 2, 8), row(4, 1, 10)
        cases = [
            (p, sum(w[p[j]] * sum(d[k] for k in p[: j + 1]) for j in range(4)))
            for p in perm(range(4))
            if p.index(1) < p.index(3)
        ]

        @lru_cache(None)
        def last(jobs):
            if not jobs:
                return 0
            end = sum(d[j] for j in jobs)
            return min(
                end * w[j] + last(jobs - {j}) for j in jobs if j != 1 or 3 not in jobs
            )

        return _plan(
            "Priority completion",
            f"Four jobs indexed 0–3 have durations {d} and weights {w}. A serial processor runs "
            "them without gaps or preemption from time zero. Job 1 must precede job 3. "
            "Minimize the sum of weight times completion time over jobs. Return the execution order.",
            cases,
            last(frozenset(range(4))),
            "Pick a legal last job. Its completion time is the sum of all remaining durations. Recurse on the prefix.",
        )
    if i == 8:
        prices = row(4, 2, 9)
        need = [2, 2, 3, 2]

        @lru_cache(None)
        def fuel(j, stock):
            if j == 4:
                return 0 if stock == 0 else 1000
            return min(
                (depart - stock) * prices[j] + fuel(j + 1, depart - need[j])
                for depart in range(max(stock, need[j]), 5)
            )

        cases = []
        for p in product(range(5), repeat=4):
            levels = [1 + sum(p[: j + 1]) - sum(need[:j]) for j in range(4)]
            if sum(p) == 8 and all(n <= s <= 4 for n, s in zip(need, levels)):
                cases.append((p, sum(x * y for x, y in zip(prices, p))))
        return _plan(
            "Limited tank",
            f"A vehicle starts with 1 unit in a 4-unit tank. At the start of four successive legs "
            f"it can buy whole units at prices {prices}. Legs consume {need} units respectively. "
            "Never exceed capacity, never run dry before a leg ends, finish empty. Minimize spend and "
            "return amounts bought in order.",
            cases,
            fuel(0, 1),
            "At each stop, examine departures from the larger of current stock and leg demand up through capacity. Charge only the amount bought.",
        )
    if i == 9:
        edges = [
            (j, k, rand(1, 10)) for j, k in r.sample(list(choose(range(6), 2)), 12)
        ]
        cases = [
            (s, sum(w for a, b, w in edges if (a in s) != (b in s)))
            for s in choose(range(6), 3)
            if 0 in s
        ]

        def inside(s):
            return sum(w for a, b, w in edges if a in s and b in s)

        check = sum(w for a, b, w in edges) - min(
            inside(s) + inside(set(range(6)) - set(s)) for s in choose(range(6), 3)
        )
        return _plan(
            "Balanced graph cut",
            f"Undirected weighted edges (u,v,w): {edges}. Divide vertices 0–5 into two triples "
            "to maximize the weight crossing the split. Return the triple containing 0 in increasing order.",
            cases,
            check,
            "Subtract minimum within-group weight from total edge weight. Fix vertex 0 to break partition symmetry.",
            max,
        )
    if i == 10:
        d = row(3, 5, 10)
        rates = row(3, 1, 3)
        cases = [
            (
                (a, b, 9 - a - b),
                max(x - y * z for x, y, z in zip(d, rates, [a, b, 9 - a - b])),
            )
            for a in range(10)
            for b in range(10 - a)
        ]
        target = next(
            t
            for t in range(-9, 11)
            if sum(max(0, (x - t + y - 1) // y) for x, y in zip(d, rates)) <= 9
        )
        return _plan(
            "Peak residual load",
            f"Exactly 9 indistinguishable machines are to be divided among three queues with initial loads {d}. "
            f"Each machine at queue i reduces its load by the corresponding rate in {rates}. Negative residuals "
            "mean spare capacity and are allowed. Minimize the largest signed residual. Return three nonnegative integer counts in queue order.",
            cases,
            target,
            "For a proposed peak, round each required machine count up, floored at zero. Find the lowest peak whose total requirement fits.",
        )
    if i == 11:
        c = [row(5, 1, 16) for _ in range(2)]
        change = row(4, 2, 7)
        cases = [
            (
                p,
                sum(c[j][k] for k, j in enumerate(p))
                + sum(change[k] for k in range(4) if p[k] != p[k + 1]),
            )
            for p in product(range(2), repeat=5)
            if sum(p) == 3
        ]

        @lru_cache(None)
        def route(k, last, left):
            if k == 5:
                return 0 if left == 0 else 999
            return min(
                c[j][k]
                + (change[k - 1] if k and j != last else 0)
                + route(k + 1, j, left - j)
                for j in range(2)
            )

        return _plan(
            "Switching penalties",
            f"At each of 5 stages choose line 0 or 1. Cost matrix by line then stage: {c}. "
            f"Changing lines across the four successive boundaries adds {change}. Use line 1 exactly three times. "
            "Return a minimum-cost sequence of five line indices.",
            cases,
            route(0, 0, 3),
            "Dynamic programming tracks last line, stage, and remaining line-1 quota.",
        )
    if i == 12:
        dims = r.sample(
            [(x, y) for x in range(2, 10) for y in range(2, 10) if x != y], 4
        )
        cases = []
        for flags in product(range(2), repeat=4):
            x, y = zip(*(a[::-1] if f else a for f, a in zip(flags, dims)))
            cases.append((flags, sum(x) * max(y)))
        # For a fixed ceiling each rectangle independently chooses its narrowest orientation.
        floors = []
        for h in sorted({a for rect in dims for a in rect}):
            if h >= max(min(rect) for rect in dims):
                floors.append(
                    h * sum(min(w for w, t in (a, a[::-1]) if t <= h) for a in dims)
                )
        return _plan(
            "Shelf packing",
            f"Four axis-aligned rectangles (width,height) {dims} are placed edge to edge along "
            "one baseline in a single horizontal row. Each may be rotated by 90 degrees. "
            "Minimize area of the bounding rectangle. Return four flags in input order, "
            "0 for unchanged, 1 for rotated.",
            cases,
            min(floors),
            "Try every attainable shelf height, choosing the narrowest fitting orientation independently at that height.",
        )
    if i == 13:
        loads = row(8, 4, 12)
        cap = 14 + v % 4

        @lru_cache(None)
        def trips(left):
            if not left:
                return 0
            first = min(left)
            rest = left - {first}
            return 1 + min(
                trips(rest - set(s))
                for k in range(3)
                for s in choose(rest, k)
                if sum(loads[j] for j in s) + loads[first] <= cap
            )

        def feasible(n):
            free = [(cap, 3)] * n
            items = sorted(loads, reverse=True)

            def place(j):
                if j == len(items):
                    return True
                seen = set()
                for k, (room, count) in enumerate(free):
                    if count and room >= items[j] and (room, count) not in seen:
                        seen.add((room, count))
                        free[k] = (room - items[j], count - 1)
                        if place(j + 1):
                            return True
                        free[k] = (room, count)
                return False

            return place(0)

        return _answer(
            "Indivisible deliveries",
            f"A van carries at most {cap} kg and at most three parcels per trip. Parcel masses in kg "
            f"are {loads}. Every parcel must travel once and is indivisible. What is the minimum number of trips?",
            trips(frozenset(range(8))),
            next(n for n in range(1, 9) if feasible(n)),
            "Anchor the first remaining parcel in a trip, enumerate compatible companions and solve the smaller partition.",
        )
    if i == 14:
        dims = row(6, 2, 15)

        @lru_cache(None)
        def chain(a, b):
            if b == a + 1:
                return 0
            return min(
                chain(a, j) + chain(j, b) + dims[a] * dims[j] * dims[b]
                for j in range(a + 1, b)
            )

        def reduce(xs):
            if len(xs) == 2:
                return 0
            return min(
                prod(xs[j - 1 : j + 2]) + reduce(xs[:j] + xs[j + 1 :])
                for j in range(1, len(xs) - 1)
            )

        return _answer(
            "Parenthesization cost",
            f"A chain of five matrices uses the dimension vector d={dims}. Matrix i is d[i] by "
            "d[i+1], with indices from 0. Multiplying an a×b matrix by a b×c matrix costs abc scalar "
            "multiplications. Find minimum total scalar multiplications while preserving order.",
            chain(0, 5),
            reduce(dims),
            "For each contiguous block minimize over its final split, adding the product of outer and split dimensions.",
        )
    if i == 15:
        demand = row(5, 2, 6)

        # Full cyclic coverage checked against a chain dynamic program conditioned on the first shift.
        @lru_cache(None)
        def staff(j, last, first):
            if j == 5:
                return 0 if last + first >= demand[0] else 999
            return min(
                x + staff(j + 1, x, first) for x in range(max(0, demand[j] - last), 7)
            )

        need = min(
            sum(p)
            for p in product(range(7), repeat=5)
            if all(p[j - 1] + p[j] >= demand[j] for j in range(5))
        )
        return _answer(
            "Cyclic coverage",
            f"Five shifts repeat in a cycle. Staffing demands in order are {demand}. A worker covers "
            "exactly two consecutive shifts per cycle, possibly wrapping from last to first. At most six workers "
            "can start in any shift. Find the minimum headcount.",
            need,
            min(x + staff(1, x, x) for x in range(7)),
            "Count each worker by start shift. Adjacent start counts must cover demand at the second shift, including the wraparound pair.",
        )
    if i == 16:
        e = row(3, 6, 18)
        risk = row(3, 1, 7)
        limit = 4 * sum(risk)
        cases = [
            ((x, y, z), sum(a * b for a, b in zip((x, y, z), e)))
            for x, y, z in product(range(2, 8), repeat=3)
            if x + y + z == 12
            and x + z >= 6
            and x * risk[0] + y * risk[1] + z * risk[2] <= limit
        ]

        @lru_cache(None)
        def invest(j, n, room):
            if room < 0 or n < 0:
                return -1000
            if j == 3:
                return 0 if n == 0 else -1000
            return max(
                x * e[j] + invest(j + 1, n - x, room - x * risk[j])
                for x in range(2, 7 if j == 1 else 8)
            )

        return _plan(
            "Risk-constrained allocation",
            f"Allocate exactly 12 integer lots across three funds. One lot yields {e} respectively, and "
            f"adds risk {risk} respectively. Total risk must be at most {limit}. Each fund gets 2 through 7 lots. "
            "The first and third combined get at least 6. Maximize total yield and return the three allocations in order.",
            cases,
            invest(0, 12, limit),
            "The combined minimum caps the second allocation at six. DP allocates lots subject to remaining risk and balance.",
            max,
        )
    if i == 17:
        weights = [3, rand(4, 7), rand(8, 12)]
        cost = row(3, 3, 12)
        target = 45 + 3 * v
        # 3-unit supply guarantees attainability.
        cases = [
            ((a, b, c), a * cost[0] + b * cost[1] + c * cost[2])
            for a in range(target // 3 + 1)
            for b in range(target // weights[1] + 1)
            for c in range(target // weights[2] + 1)
            if 3 * a + b * weights[1] + c * weights[2] == target
        ]
        dp = [0]
        for k in range(1, target + 1):
            dp.append(
                min([999] + [dp[k - w] + c for w, c in zip(weights, cost) if k >= w])
            )
        return _plan(
            "Exact replenishment",
            f"Order exactly {target} pieces without leftovers. Available pack sizes are {weights}, "
            f"with prices {cost} per pack respectively, unlimited stock. Minimize cost and return the counts "
            "of whole packs in listed order.",
            cases,
            dp[-1],
            "Build a minimum-cost table for every total from zero, considering each possible last pack.",
        )
    if i == 18:
        demand = row(4, 1, 4)
        price = row(4, 1, 7)
        fee = rand(3, 10)

        def charge(t, x):
            return x * price[t] + fee * (x > 0)

        cases = []
        for a, b, c in product(range(4), repeat=3):
            stocks = [0, a, b, c, 0]
            order = [demand[j] + stocks[j + 1] - stocks[j] for j in range(4)]
            if min(order) >= 0 and max(order) <= 5:
                cases.append(
                    (order, sum(charge(t, n) for t, n in enumerate(order)) + a + b + c)
                )
        cost = {0: 0}
        for t, need in enumerate(demand):
            update = {}
            for start, spent in cost.items():
                for x in range(6):
                    left = start + x - need
                    if 0 <= left <= 3:
                        update[left] = min(
                            update.get(left, 999), spent + charge(t, x) + left
                        )
            cost = update
        return _plan(
            "Inventory with setup fees",
            f"Four periods have demands {demand} and unit prices {price}. Begin and end empty. Order 0–5 "
            f"whole units before each demand; any positive order adds a flat fee of {fee}. Meet demand immediately. "
            "End-of-period stock must be 0–3 units, charged one per unit each period. Minimize total cost. "
            "Return four order quantities.",
            cases,
            cost[0],
            "Enumerate three intermediate inventory levels. Stock conservation fixes orders. Check each order bound, setup fee and holding charge.",
        )
    if i == 19:
        n = 5 + v % 4
        edges = [(j, k) for j in range(n) for k in range(n) if r.random() < 0.38]

        def covers(left):
            return len(left) + len({k for j, k in edges if j not in left})

        match = {}

        def augment(j, seen):
            for a, b in edges:
                if a != j or b in seen:
                    continue
                seen.add(b)
                if b not in match or augment(match[b], seen):
                    match[b] = j
                    return True
            return False

        count = sum(augment(j, set()) for j in range(n))
        return _answer(
            "Row and column repairs",
            f"A {n}×{n} grid has faults at these zero-based (row,column) locations: {edges}. "
            "A repair fixes all faults in one selected row or one selected column. What is the minimum number of repairs "
            "needed to fix every fault?",
            min(map(covers, _subsets(n))),
            count,
            "Enumerate selected rows, then every column containing an uncovered fault is mandatory. A maximum bipartite matching certifies the lower bound.",
        )
    if i == 20:
        x = sorted(r.sample(range(1, 41), 7))
        w = row(7, 1, 6)

        def penalty(s):
            return sum(b * abs(a - s) for a, b in zip(x, w))

        cases = [([s], penalty(s)) for s in range(1, 41) if s % 4 and s not in x]
        multiset = [a for a, b in zip(x, w) for _ in range(b)]
        mid = multiset[len(multiset) // 2]
        left = [k for k in range(mid, 0, -1) if k % 4 != 0 and k not in x]
        right = [k for k in range(mid, 41) if k % 4 != 0 and k not in x]
        candidates = left[:1] + right[:1]
        check = min(sum(abs(k - a) for a in multiset) for k in candidates)
        return _plan(
            "Constrained weighted median",
            f"Customers occupy coordinates {x} with demands {w} respectively. Locate a hub at an integer "
            "1–40 inclusive, excluding occupied sites and multiples of 4. Minimize sum of demand times "
            "absolute distance. Return [hub_coordinate].",
            cases,
            check,
            "Take a median of coordinates repeated by demand. Convexity reduces the constrained problem to the nearest legal site on each side.",
        )
    if i == 21:
        a, b, c, d = rand(2, 4), rand(5, 9), rand(6, 10), rand(2, 4)
        u, w = 20 + v, rand(20, 35)
        # x,y ≥ 0. Objective slopes strictly between the two active slopes.
        det = a * d - b * c
        x, y = F(d * u - b * w, det), F(a * w - c * u, det)
        assert x >= 0 and y >= 0
        candidates = [F(0), min(F(u, a), F(w, c)), min(F(u, b), F(w, d)), x + y]
        # Positive linear combination of constraints gives tight dual bound.
        dual = u * F(d - c, det) + w * F(a - b, det)
        return _answer(
            "Continuous blending",
            f"Two divisible inputs x,y≥0 obey {a}x+{b}y≤{u} and {c}x+{d}y≤{w}. "
            "Find the maximum possible x+y. Give an exact fraction or a decimal within 0.000001.",
            str(max(candidates)),
            str(dual),
            "Intersect the two active constraints and check the axes. Positive multipliers on the two inequalities give the matching upper bound.",
            atol=1e-6,
        )
    if i == 22:
        edges = [
            (a, b, rand(1, 12))
            for a, b in [
                (0, 1),
                (1, 2),
                (2, 0),
                (2, 3),
                (3, 4),
                (4, 2),
                (4, 1),
                (3, 0),
                (0, 4),
            ]
        ]

        def acyclic(excluded):
            active = set(range(5))
            while active:
                sources = active - {
                    b
                    for k, (a, b, _) in enumerate(edges)
                    if k not in excluded and a in active
                }
                if not sources:
                    return False
                active -= sources
            return True

        minimum = min(
            sum(edges[j][2] for j in s) for s in _subsets(len(edges)) if acyclic(s)
        )
        check = min(
            sum(w for a, b, w in edges if p.index(b) < p.index(a))
            for p in perm(range(5))
        )
        return _answer(
            "Dependency cycle removal",
            f"A dependency graph has arcs (from,to,removal cost) {edges}. "
            "Find the minimum total removal cost that makes this directed graph acyclic.",
            minimum,
            check,
            "For each possible topological order remove exactly the backward arcs. Equivalently enumerate deletions and test acyclicity by source peeling.",
        )
    if i == 23:
        d = [[rand(1, 19) if i != j else 0 for j in range(5)] for i in range(5)]
        cases = [
            (p, sum(d[a][b] for a, b in zip((0,) + p, p + (0,))))
            for p in perm(range(1, 5))
        ]

        @lru_cache(None)
        def visit(j, left):
            if not left:
                return d[j][0]
            return min(d[j][k] + visit(k, left - {k}) for k in left)

        return _plan(
            "Asymmetric circuit",
            f"Directed costs from row to column, cities indexed 0–4: {d}. Start at 0, "
            "visit each other city exactly once, return to 0. Minimize total cost. Return the "
            "four intermediate cities in order.",
            cases,
            visit(0, frozenset(range(1, 5))),
            "Compare the 24 circuits. Subset DP uses the last city and unvisited set, charging the return leg at the base case.",
        )
    if i == 24:
        faults = row(3, 2, 7)
        # For n copies in a stage, success is 1-(f/10)^n. The overall denominator is 10^8.
        cases = [
            (
                (a, b, 8 - a - b),
                prod(10**n - k**n for n, k in zip((a, b, 8 - a - b), faults)),
            )
            for a in range(1, 7)
            for b in range(1, 8 - a)
        ]

        @lru_cache(None)
        def success(stage, left):
            if stage == 3:
                return F(left == 0)
            return max(
                [F(0)]
                + [
                    (1 - F(faults[stage], 10) ** n) * success(stage + 1, left - n)
                    for n in range(1, left + 1)
                ]
            )

        return _plan(
            "Series reliability",
            f"Allocate exactly 8 modules to three stages, at least one per stage. "
            f"A module independently fails with probability {faults[0]}/10, {faults[1]}/10 or {faults[2]}/10 "
            "according to stage. All three stages must work. Each needs at least one functioning module. "
            "Maximize system success probability and return three counts in stage order. "
            "The objective is measured in units of 0.00000001 probability.",
            cases,
            success(0, 8) * 10**8,
            "Multiply stage success probabilities using independent failures. Multiply by 10⁸ to obtain the integer objective.",
            max,
        )
    raise ValueError("Unknown optimization family")


def _paths(edges, n):
    """Enumerate simple source-to-sink paths for small directed graphs."""

    def walk(path, weights):
        if path[-1] == n - 1:
            yield list(path), weights
            return
        for u, z, w in edges:
            if u == path[-1] and z not in path:
                yield from walk(path + (z,), weights + [w])

    yield from walk((0,), [])


def _dist(n, edges):
    d = [[0 if j == k else 10**6 for k in range(n)] for j in range(n)]
    for j, k, w in edges:
        d[j][k] = w
    for h, j, k in product(range(n), repeat=3):
        d[j][k] = min(d[j][k], d[j][h] + d[h][k])
    return d


def _reach(start, arcs):
    visited = set(start)
    queue = deque(start)
    while queue:
        u = queue.popleft()
        for a, b in arcs:
            if a == u and b not in visited:
                visited.add(b)
                queue.append(b)
    return visited


def _spatial(i, v, r):
    rand = r.randint
    if i in (0, 1, 2, 3):
        arcs = [
            (0, 1),
            (0, 2),
            (0, 3),
            (1, 2),
            (1, 3),
            (1, 4),
            (2, 1),
            (2, 3),
            (2, 4),
            (2, 5),
            (3, 4),
            (3, 5),
            (4, 3),
            (4, 5),
        ]
        g = [(a, b, rand(1, 16)) for a, b in arcs]
        if i == 0:
            d = _dist(6, g)
            # A short road closes. Pick the edge on the canonical shortest route.
            original, travel = min(_paths(g, 6), key=lambda t: sum(t[1]))
            assert sum(travel) == d[0][5]
            closure = tuple(original[:2])
            roads = [(a, b, w) for a, b, w in g if (a, b) != closure]
            cases = [(path, sum(w)) for path, w in _paths(roads, 6)]
            return _plan(
                "Road closure",
                f"Directed roads (from,to,minutes): {g}. Road {closure[0]}→{closure[1]} is closed. "
                "Find a minimum-time simple path from 0 to 5. Return every vertex in order including endpoints.",
                cases,
                _dist(6, roads)[0][5],
                "Remove the closed arc. Compare all simple path costs against the Floyd–Warshall distance.",
                min,
                "path",
            )
        if i == 1:
            cases = [(path, min(w)) for path, w in _paths(g, 6)]
            bound = max(
                t
                for t in range(1, 17)
                if 5 in _reach([0], [(a, b) for a, b, w in g if w >= t])
            )
            return _plan(
                "Widest directed path",
                f"Directed links (from,to,bandwidth): {g}. Path bandwidth equals its weakest link. "
                "Find a maximum-bandwidth simple path from 0 to 5. Return all vertices in order, including endpoints.",
                cases,
                bound,
                "Lower a bandwidth threshold until the sink becomes reachable. The first successful threshold is optimal.",
                max,
                "path",
            )
        if i == 2:
            cases = [
                (path, sum(w))
                for path, w in _paths(g, 6)
                if 4 in path and len(path) <= 5
            ]
            # A loop through the checkpoint would be cheaper on some inputs but illegal.
            dp = {(0, 1): 0}
            costs = []
            for _ in range(4):
                nxt = {}
                for (u, visited), cost in dp.items():
                    for a, b, w in g:
                        if a == u and not (visited >> b) & 1:
                            key = b, visited | 1 << b
                            nxt[key] = min(nxt.get(key, 999), cost + w)
                dp = nxt
                costs.extend(
                    cost for (u, mask), cost in dp.items() if u == 5 and (mask >> 4) & 1
                )
            return _plan(
                "Four-leg checkpoint",
                f"Directed routes (from,to,cost): {g}. Travel from 0 to 5 through vertex 4. "
                "Use at most four edges and repeat no vertices. Return all vertices, including endpoints, "
                "of a minimum-cost route meeting both restrictions.",
                cases,
                min(costs),
                "Track endpoint and visited-vertex bitmask by edge count. Compare with the feasible simple paths.",
                min,
                "path",
            )
        capacity = [[0] * 6 for _ in range(6)]
        for a, b, w in g:
            capacity[a][b] = w
        flow = 0
        while True:
            parent = {0: None}
            q = deque([0])
            while q:
                j = q.popleft()
                for k in range(6):
                    if k not in parent and capacity[j][k] > 0:
                        parent[k] = j
                        q.append(k)
            if 5 not in parent:
                break
            seg = []
            j = 5
            while j:
                seg.append((parent[j], j))
                j = parent[j]
            inc = min(capacity[a][b] for a, b in seg)
            flow += inc
            for a, b in seg:
                capacity[a][b] -= inc
                capacity[b][a] += inc
        cuts = [set(s) | {0} for s in _subsets(5) if 0 not in s]
        bound = min(sum(w for a, b, w in g if a in S and b not in S) for S in cuts)
        return _answer(
            "Simultaneous throughput",
            f"Directed arcs (from,to,capacity): {g}. Flow may split and recombine. Each intermediate "
            "vertex must conserve flow. Find maximum steady flow from source 0 to sink 5.",
            flow,
            bound,
            "Augment residual paths to compute flow. Verify by minimizing the capacity leaving a source-side cut.",
        )
    if i == 4:
        g = [
            (a, b, rand(1, 18))
            for a, b in [
                (0, 1),
                (1, 2),
                (2, 3),
                (3, 4),
                (4, 5),
                (0, 5),
                (0, 3),
                (1, 4),
                (2, 5),
                (1, 3),
            ]
        ]
        must = (0, 3)
        avoid = (2, 3)
        usable = [(a, b, w) for a, b, w in g if (a, b) != avoid]
        active = set(must)
        total = next(w for a, b, w in g if (a, b) == must)
        while len(active) < 6:
            w, a, b = min(
                (w, a, b) for a, b, w in usable if (a in active) != (b in active)
            )
            active.update([a, b])
            total += w

        def tree(sub):
            arcs = [(a, b) for a, b, w in sub]
            return (
                must in arcs and len(_reach([0], arcs + [(b, a) for a, b in arcs])) == 6
            )

        check = min(sum(w for a, b, w in sub) for sub in choose(usable, 5) if tree(sub))
        return _answer(
            "Constrained spanning tree",
            f"Undirected cables (a,b,cost): {g}. You must include cable 0–3, cannot include "
            "2–3 and need a spanning tree over vertices 0 through 5. What minimum total cost includes the required cable?",
            total,
            check,
            "Contract the required edge including its cost, delete the blocked one and run Prim's algorithm. Check all five-edge subsets.",
        )
    if i == 5:
        # Two cyclic blocks linked through a connector, plus a short tail. Permuting labels
        # is combined with varying the topology, not relied on to create new base tasks.
        labels = r.sample(range(10), 10)
        core = [
            (0, 1),
            (1, 2),
            (2, 3),
            (3, 0),
            (1, 4),
            (4, 5),
            (5, 6),
            (6, 7),
            (7, 5),
            (7, 8),
            (8, 9),
        ]
        core.append(r.choice([(2, 4), (3, 4), (5, 8), (6, 8), (7, 9), (0, 2)]))
        edges = [(labels[a], labels[b]) for a, b in core]
        r.shuffle(edges)
        arcs = edges + [(b, a) for a, b in edges]
        by_removal = []
        for k in range(10):
            links = [(a, b) for a, b in arcs if k not in (a, b)]
            if len(_reach([int(k == 0)], links)) < 9:
                by_removal.append(k)
        # DFS low-link test for articulation points.
        discover = {}
        low = {}
        cuts = set()

        def visit(k, prev):
            discover[k] = low[k] = len(discover)
            children = 0
            for a, b in arcs:
                if a != k or b == prev:
                    continue
                if b in discover:
                    low[k] = min(low[k], discover[b])
                else:
                    children += 1
                    visit(b, k)
                    low[k] = min(low[k], low[b])
                    if prev is not None and low[b] >= discover[k]:
                        cuts.add(k)
            if prev is None and children >= 2:
                cuts.add(k)

        visit(0, None)
        return _answer(
            "Single points of failure",
            f"An undirected network on vertices 0–9 has edges {edges}. Which individual vertices "
            "would disconnect the remaining graph if removed together with their incident edges? "
            "Test one vertex at a time. Return a JSON array of all such vertices, in any order.",
            by_removal,
            sorted(cuts),
            "Delete each vertex and test reachability. DFS low-link values independently identify the articulation points.",
            "set",
        )
    if i == 6:
        order = r.sample(range(7), 7)
        links = [(0, 2), (0, 4), (1, 3), (1, 5), (2, 5), (3, 6), (4, 6)]
        links += r.sample([(0, 3), (1, 4), (2, 3), (2, 4), (3, 5), (4, 5), (5, 6)], 2)
        arcs = [(order[a], order[b]) for a, b in links]

        @lru_cache(None)
        def count(left):
            if not left:
                return 1
            blocked = {b for a, b in arcs if a in left}
            return sum(count(left - {j}) for j in left - blocked)

        check = sum(
            all(p.index(a) < p.index(b) for a, b in arcs) for p in perm(range(7))
        )
        return _answer(
            "Dependency linearizations",
            f"Seven distinct tasks 0–6 run one at a time. Each ordered pair (a,b) in {arcs} "
            "requires a to occur before b. How many complete valid orders exist?",
            count(frozenset(range(7))),
            check,
            "At each remaining-set state, sum suffix counts after selecting one of the tasks with no unmet prerequisites.",
        )
    if i == 7:
        tree = [(j, rand(0, j - 1), rand(1, 9)) for j in range(1, 9)]
        adj = tree + [(b, a, w) for a, b, w in tree]
        d = _dist(9, adj)
        total = sum(d[a][b] for a, b in choose(range(9), 2))
        check = 0
        for a, b, w in tree:
            links = [(j, k) for j, k, _ in adj if {a, b} != {j, k}]
            size = len(_reach([a], links))
            check += w * size * (9 - size)
        return _answer(
            "Aggregate tree distance",
            f"Weighted undirected tree edges (a,b,length): {tree}. Add shortest-path distances "
            "over all unordered pairs of distinct vertices 0–8, counting every pair once. What is the sum?",
            total,
            check,
            "Deleting one edge of length w creates sides of sizes s and 9−s. Its contribution equals w·s·(9−s). Sum over edges.",
        )
    if i == 8:
        x, y, a, b, h, k = (rand(-8, 8) for _ in range(6))
        m = r.choice([-3, -2, 2, 3])
        u, vv = a - (y - b), b + x - a
        # reflect about y=x, then shear horizontally and translate
        ans = [vv + m * u + h, u + k]

        def mul(A, B):
            return [
                [sum(x * y for x, y in zip(line, col)) for col in zip(*B)] for line in A
            ]

        z = [[x], [y], [1]]
        for M in [
            [[0, -1, a + b], [1, 0, b - a], [0, 0, 1]],
            [[0, 1, 0], [1, 0, 0], [0, 0, 1]],
            [[1, m, 0], [0, 1, 0], [0, 0, 1]],
            [[1, 0, h], [0, 1, k], [0, 0, 1]],
        ]:
            z = mul(M, z)
        return _answer(
            "Ordered affine transforms",
            f"In standard Cartesian coordinates rotate ({x},{y}) 90 degrees counterclockwise about "
            f"({a},{b}), reflect across y=x, apply the shear (u,v)↦(u+({m})v,v), then add ({h},{k}). "
            "Give the final coordinates [x,y].",
            ans,
            [z[0][0], z[1][0]],
            "Translate to the rotation center, rotate and translate back. Swap coordinates, apply shear, then translate. Check by homogeneous matrices.",
            "sequence",
        )
    if i == 9:
        rects = [(rand(0, 3), rand(0, 3), rand(6, 10), rand(6, 10)) for _ in range(3)]

        def intersection(group):
            a, b, c, d = zip(*group)
            return max(0, min(c) - max(a)) * max(0, min(d) - max(b))

        area = sum(
            (-1) ** (k + 1) * intersection(group)
            for k in [1, 2, 3]
            for group in choose(rects, k)
        )
        check = len(
            {(x, y) for a, b, c, d in rects for x in range(a, c) for y in range(b, d)}
        )
        return _answer(
            "Overlapping sensor footprints",
            f"Three axis-aligned rectangular regions are given as (left,bottom,right,top): {rects}. "
            "Find the total area covered by at least one, counting overlaps only once.",
            area,
            check,
            "Sum rectangle areas, subtract the three pair intersections and add the triple intersection. Check unique unit cells.",
        )
    if i == 10:
        width, height = rand(8, 17), rand(7, 16)
        a, b = rand(2, width - 2), rand(2, height - 2)
        points = [(0, 0), (width, 0), (width, b), (a, height), (0, height)]
        edges = list(zip(points, points[1:] + points[:1]))
        twice = sum(x * yy - y * xx for (x, y), (xx, yy) in edges)
        boundary = sum(gcd(abs(x - xx), abs(y - yy)) for (x, y), (xx, yy) in edges)
        inner = (twice - boundary + 2) // 2
        # Points inside the rectangle and strictly below its clipped corner.
        check = sum(
            (width - x) * (height - b) + (height - y) * (width - a)
            > (width - a) * (height - b)
            for x in range(1, width)
            for y in range(1, height)
        )
        return _answer(
            "Interior lattice sites",
            f"A polygon joins successive vertices {points} and closes back to the first. "
            "How many integer-coordinate points lie strictly inside it? Exclude the boundary.",
            inner,
            check,
            "Use shoelace area and the sum of edge gcds for boundary lattice count, then Pick's theorem. Check by strict half-plane tests.",
        )
    if i == 11:
        x, y = rand(-7, 7), rand(-7, 7)
        a, b = rand(5, 12), rand(4, 11)
        dx, dy = rand(-6, 8), rand(9, 16)
        dot = a * dx + b * dy
        norm = a * a + b * b
        t = min(1, max(0, F(dot, norm)))
        dist = (dx - t * a) ** 2 + (dy - t * b) ** 2
        if dot <= 0:
            check = dx * dx + dy * dy
        elif dot >= norm:
            check = (dx - a) ** 2 + (dy - b) ** 2
        else:
            check = F((a * dy - b * dx) ** 2, norm)
        return _answer(
            "Nearest point on a segment",
            f"Segment AB runs from A=({x},{y}) to B=({x + a},{y + b}). "
            f"Find the minimum squared Euclidean distance from P=({x + dx},{y + dy}) to a point on AB, "
            "including endpoints. Return an exact fraction or decimal within 0.000001.",
            str(dist),
            str(check),
            "Project P−A onto B−A and clamp the parameter to [0,1]. Check by squared triangle altitude or nearest endpoint.",
            atol=1e-6,
        )
    if i == 12:
        width, height = rand(5, 12), rand(5, 12)
        x, y = rand(1, width - 1), rand(1, height - 1)
        vx, vy = rand(2, 5), -rand(1, 5)
        t = rand(17, 35)

        def fold(z, L):
            return L - abs(z % (2 * L) - L)

        def bounce(q, s, bound):
            direction = 1 if s > 0 else -1
            for _ in range(t * abs(s)):
                if q == bound:
                    direction = -1
                if q == 0:
                    direction = 1
                q += direction
            return q

        return _answer(
            "Reflecting boundaries",
            f"A point starts at ({x},{y}) with velocity ({vx},{vy}) units per second in "
            f"[0,{width}]×[0,{height}]. At walls only the perpendicular velocity component reverses. "
            f"At a corner both reverse. No speed loss. Return [x,y] after {t} seconds.",
            [fold(x + vx * t, width), fold(y + vy * t, height)],
            [bounce(x, vx, width), bounce(y, vy, height)],
            "Unfold each axis to a straight trajectory. Fold coordinates modulo twice the side length. Check with unit-distance reflections.",
            "sequence",
        )
    if i == 13:
        a, b, c = r.sample(range(3, 25), 3)
        best = min((p + q) ** 2 + z * z for p, q, z in perm([a, b, c]))
        short, middle, long = sorted([a, b, c])
        check = short**2 + middle**2 + long**2 + 2 * short * middle
        return _answer(
            "Surface geodesic",
            f"A rectangular box has side lengths {a}, {b} and {c}. A thread joins opposite vertices "
            "while staying on the outside surface and may cross face interiors. What is the square "
            "of the minimum possible thread length?",
            best,
            check,
            "Unfold adjacent faces. The three candidate squared diagonals equal the squared space diagonal plus twice a pairwise side product. Use the two shortest sides for that product.",
        )
    if i == 14:
        x, y = rand(-8, 8), rand(-8, 8)
        w, h = rand(3, 12), rand(3, 12)
        a, b, c, d = rand(2, 5), rand(-4, -1), rand(1, 4), rand(2, 5)
        p, q = rand(-6, 6), rand(-6, 6)
        tri = [(x, y), (x + w, y), (x, y + h)]
        trans = [(a * j + b * k + p, c * j + d * k + q) for j, k in tri]
        area2 = abs(
            sum(
                u * vv - vv0 * uu
                for (u, vv0), (uu, vv) in zip(trans, trans[1:] + trans[:1])
            )
        )
        ans = [area2, sum(j for j, k in trans), sum(k for j, k in trans)]
        cx, cy = 3 * x + w, 3 * y + h
        check = [
            w * h * abs(a * d - b * c),
            a * cx + b * cy + 3 * p,
            c * cx + d * cy + 3 * q,
        ]
        return _answer(
            "Area and centroid under shear",
            f"Triangle vertices {tri} are mapped by (x,y)↦({a}x{b:+d}y{p:+d}, {c}x+{d}y{q:+d}). "
            "Let A be its new unsigned area, (u,v) its new centroid. Return [2A,3u,3v].",
            ans,
            check,
            "Transform the three vertices. Shoelace and coordinate sums yield the scaled outputs. Verify by determinant area scaling and affine preservation of centroids.",
            "sequence",
        )
    if i == 15:
        distances = sorted(r.sample(range(2, 25), 8))
        eye = rand(3, 7)
        heights = [eye + rand(1, 2 * x) for x in distances]
        seen = []
        slope = None
        for j, (x, h) in enumerate(zip(distances, heights)):
            angle = F(h - eye, x)
            if slope is None or angle > slope:
                seen.append(j)
                slope = angle
        check = [
            j
            for j in range(8)
            if all(
                (heights[j] - eye) * distances[k] > (heights[k] - eye) * distances[j]
                for k in range(j)
            )
        ]
        return _answer(
            "Skyline sight lines",
            f"From eye position (0,{eye}), look toward eight opaque vertical posts, numbered 0–7. "
            f"Their x-coordinates are {distances} and their tops have y-coordinates {heights}, in order. "
            "All posts start at y=0. A top is visible if the straight segment from eye to top passes "
            "strictly above all nearer posts. Touching blocks visibility. Return visible indices in increasing order.",
            seen,
            check,
            "Track strictly increasing records in slope relative to the eye. Verify by crossing every nearer post at a height strictly above it.",
            "sequence",
        )
    if i == 16:
        x, y = rand(-7, 7), rand(-7, 7)
        b = rand(4, 12)
        c, d = rand(1, b - 1), rand(2, 10)
        cx, cy = F(b, 2), F(c * c + d * d - b * c, 2 * d)
        radius2 = cx**2 + cy**2
        # R = abc/(4 area); A = b*d/2
        check = F((c * c + d * d) * ((c - b) ** 2 + d * d), 4 * d * d)
        return _answer(
            "Equidistant beacon",
            f"A circle passes through ({x},{y}), ({x + b},{y}) and ({x + c},{y + d}). "
            "Find its squared radius. Give an exact fraction or a decimal within 0.000001.",
            str(radius2),
            str(check),
            "Translate the first point to the origin. Intersect the two perpendicular bisectors. Independently obtain the circumradius from side lengths and triangle area.",
            atol=1e-6,
        )
    if i == 17:
        w, h = rand(6, 10), rand(6, 9)
        tiles = {(j, k) for j in range(w) for k in range(h)}
        # Keep the internal hole completely separated from the exterior.
        a, b = rand(2, w - 3), rand(2, h - 3)
        outside_notches = {(j, 0) for j in r.sample(range(1, w - 1), 2)} | {
            (w - 1, rand(1, h - 2))
        }
        hole = {(a, b), (a + 1, b), (a, b + 1)}
        solid = tiles - outside_notches - hole
        grid = [
            "".join("#" if (j, k) in solid else "." for j in range(w)) for k in range(h)
        ]
        visited = {(-1, -1)}
        queue = deque(visited)
        border = 0
        while queue:
            j, k = queue.popleft()
            for x, y in [(j + 1, k), (j - 1, k), (j, k + 1), (j, k - 1)]:
                if (x, y) in solid:
                    border += 1
                elif -1 <= x <= w and -1 <= y <= h and (x, y) not in visited:
                    visited.add((x, y))
                    queue.append((x, y))
        filled = solid | hole
        shared = sum(((x + 1, y) in filled) + ((x, y + 1) in filled) for x, y in filled)
        check = 4 * len(filled) - 2 * shared
        return _answer(
            "Exterior perimeter",
            "In this unit-square grid # is land and . is water. Only water connected to the exterior "
            "by shared sides counts as sea. Count land sides touching sea or lying directly on the outer grid "
            "boundary. Omit shores of enclosed lakes.\n" + "\n".join(grid),
            border,
            check,
            "Flood-fill sea from a padded border and count contacts with land. Check perimeter after filling the enclosed lake by subtracting twice the shared-side count.",
        )
    if i == 18:
        n, m = rand(6, 10), rand(6, 10)
        blocked = r.sample(list(product(range(1, n), range(1, m))), 4)
        ways = {(0, 0): 1}
        for x, y in product(range(n + 1), range(m + 1)):
            if (x, y) != (0, 0) and (x, y) not in blocked:
                ways[x, y] = ways.get((x - 1, y), 0) + ways.get((x, y - 1), 0)
        check = 0
        for subset in _subsets(4):
            points = [(0, 0)] + sorted(blocked[j] for j in subset) + [(n, m)]
            count = 1
            for (a, b), (x, y) in pairwise(points):
                if a > x or b > y:
                    count = 0
                    break
                count *= comb(x - a + y - b, x - a)
            check += (-1) ** len(subset) * count
        return _answer(
            "Forbidden lattice routes",
            f"Move from (0,0) to ({n},{m}) on the integer lattice using steps (1,0) or (0,1). "
            f"Points {blocked} are forbidden. How many distinct routes avoid all four points?",
            ways[n, m],
            check,
            "Add counts from the two legal predecessors at every unblocked point. Verify by inclusion–exclusion over ordered obstacle visits.",
        )
    if i == 19:
        heights = [[rand(0, 5) for _ in range(4)] for _ in range(3)]
        cubes = {
            (a, b, z)
            for a, line in enumerate(heights)
            for b, h in enumerate(line)
            for z in range(h)
        }
        faces = sum(
            (a + x, b + y, z + u) not in cubes
            for a, b, z in cubes
            for x, y, u in [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)]
        )
        check = sum(h > 0 for line in heights for h in line)
        for line in heights + list(zip(*heights)):
            padded = [0, *line, 0]
            check += sum(abs(a - b) for a, b in pairwise(padded))
        return _answer(
            "Exposed voxel area",
            f"At each square of a 3×4 grid stack unit cubes from the ground up to heights {heights}. "
            "Find the total exposed area, including tops and all visible or hidden vertical faces next to air, "
            "excluding ground-contact faces. Adjacent columns share full square sides wherever their heights overlap.",
            faces,
            check,
            "Add one roof per nonempty column and absolute height differences along every row and column padded with zeroes. Verify by direct neighbor checks.",
        )
    raise ValueError("Unknown spatial family")


def generate(cat: str, i: int, v: int) -> dict:
    """Construct and cross-check an original instance by category, family and version."""
    if type(v) is not int or not 0 <= v <= 10:
        raise ValueError("Version must be 0 through 10")
    if cat not in {"optimization", "spatial"} or type(i) is not int:
        raise ValueError("Expected a planning category and integer index")
    build = _opt if cat == "optimization" else _spatial
    return build(i, v, Random(100 * i + v))


def validate():
    """Run every formula, independent check and contract consistency test."""
    import json

    prompts = set()
    for cat, n in (("optimization", 25), ("spatial", 20)):
        for i, v in product(range(n), range(11)):
            question = generate(cat, i, v)
            encoded = json.dumps(question, allow_nan=False)
            assert json.loads(encoded) == question
            assert question["prompt"] not in prompts
            prompts.add(question["prompt"])
            if "feasible" in question:
                scores = [x for p, x in question["feasible"]]
                assert min(scores) < max(scores)
                assert [question["expected"], question["optimum"]] in question[
                    "feasible"
                ]
    assert len(prompts) == 495
    return len(prompts)


if __name__ == "__main__":
    print("Cross-checked instances", validate())
