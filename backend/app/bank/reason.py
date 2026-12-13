"""Finite inference, operational models and causal estimands. Inputs are zero based."""

from collections import Counter
from fractions import Fraction as F
from itertools import accumulate, pairwise, product
from itertools import combinations as comb
from itertools import permutations as perm
from math import ceil, floor, gcd, prod
from math import comb as choose
from random import Random


def problem(title, prompt, answer, check, solver, method="numeric", **kw):
    if answer != check:
        raise ValueError((title, answer, check))
    out = dict(title=title, prompt=prompt, method=method, solver=solver, **kw)
    if isinstance(answer, F):
        out["expected"] = str(answer)
        out["atol"] = 1e-6
        out["prompt"] += " Give an exact fraction or decimal within 0.000001."
    else:
        out["expected"] = list(answer) if isinstance(answer, tuple) else answer
    return out


def digits(t):
    return "".join(map(str, t))


def inverse(v, i, title, prompt, states, probes, observe, rationale):
    """A constructive witness supplies observations. An exhaustive inverse solver
    verifies uniqueness without access to the hidden choice. No rejected cases
    are silently accepted. Every listed clue is necessary for uniqueness."""
    r = Random(420100 + i)
    states = list(states)
    probes = list(probes)
    r.shuffle(states)
    r.shuffle(probes)
    target = states[v]
    alive = states
    clues = []
    for k, label in probes:
        value = observe(target, k)
        keep = [s for s in alive if observe(s, k) == value]
        if len(keep) < len(alive):
            alive = keep
            clues.append((k, label, value))
        if len(alive) == 1:
            break
    if len(alive) != 1:
        raise ValueError((title, target, len(alive)))
    masks = [
        {j for j, s in enumerate(states) if read_label(i, s, label) != y}
        for _, label, y in clues
    ]
    for j in reversed(range(len(masks))):
        if len(set().union(*masks[:j], *masks[j + 1 :])) == len(states) - 1:
            del masks[j], clues[j]
    [index] = set(range(len(states))) - set().union(*masks)
    if states[index] != target:
        raise ValueError((title, "independent inverse audit"))
    facts = "; ".join(f"{label} → {y}" for _, label, y in clues)
    return problem(
        title,
        f"{prompt} Observations: {facts}. Return the unknowns in the specified order as a JSON array of integers.",
        target,
        states[index],
        f"{rationale} Exactly one of {len(states)} assignments survives all {len(clues)} observations.",
        "sequence",
    )


def logic(i, v):
    def solve(*args):
        return inverse(v, i, *args)

    def groups(n, k):
        return [(x, digits(a + 1 for a in x)) for x in comb(range(n), k)]

    def bits(n):
        return product(range(2), repeat=n)

    if i == 0:
        return solve(
            "Order from pairwise gaps",
            "Six talks labelled 1–6 each occupy a distinct slot 1–6. In each ij reading, subtract talk j's slot from talk i's slot. Recover slots in talk label order.",
            perm(range(1, 7)),
            groups(6, 2),
            lambda x, k: x[k[0]] - x[k[1]],
            "Propagate signed slot gaps and eliminate collisions.",
        )
    if i == 1:
        return solve(
            "Circular distance with orientation",
            "Participants 1–6 occupy distinct clockwise seats numbered 0–5. Person 1 sits in 0. Reading ij gives the clockwise steps from person i to person j modulo 6. Recover seat numbers in person order.",
            ((0,) + s for s in perm(range(1, 6))),
            groups(6, 2),
            lambda x, k: (x[k[1]] - x[k[0]]) % 6,
            "Anchor seat zero and take each oriented difference modulo six.",
        )
    if i == 2:
        return solve(
            "Overlapping number words",
            "A,B,C,D are distinct digits 1–9. Each reading is a sum of two concatenated two-digit numbers, e.g. AC means 10A+C. Find A,B,C,D.",
            perm(range(1, 10), 4),
            [
                (p, f"{a}{b}+{c}{d}")
                for p in perm(range(4), 4)
                for a, b, c, d in (["ABCD"[j] for j in p],)
            ],
            lambda x, k: sum(x[j] * w for j, w in zip(k, [10, 1, 10, 1])),
            "Expand place values and check the all-different condition.",
        )
    if i == 3:

        def report(x, k):
            a, b, c = k
            return int((x[b] == x[c]) == bool(x[a]))

        return solve(
            "Reliable and inverted witnesses",
            "Seven witnesses are each truthful (1) or always lying (0). Reading abc is 1 if a says b and c have the same type, 0 if a says their types differ. Recover types in order 1–7.",
            bits(7),
            groups(7, 3),
            report,
            "Invert each statement for lying speakers and test parity of the implied types.",
        )
    if i == 4:

        def score(x, k):
            exact = sum(a == b for a, b in zip(x, k))
            return (exact, sum((Counter(x) & Counter(k)).values()) - exact)

        return solve(
            "Code lock with repeats",
            "A four-digit code uses digits 1–5 with repeats allowed. For each guess, the first score counts exact matches, the second counts remaining common digits with multiplicity, each used once. Recover the four digits.",
            product(range(1, 6), repeat=4),
            [(k, digits(k)) for k in product(range(1, 6), repeat=4)],
            score,
            "Remove position matches before computing the remaining multiset intersection.",
        )
    if i == 5:
        pairs = [(u, digits(u)) for u in comb(range(1, 9), 2)]
        return solve(
            "The anomalous weight",
            "Among eight coins labelled 1–8, one is heavier (+1) or lighter (−1) than seven identical coins. Each reading lists left and right coin labels. Result +1 means left heavier, −1 right heavier, 0 balanced. Return [coin label, deviation sign].",
            product(range(1, 9), [-1, 1]),
            [
                ((a, b), f"{x} vs {y}")
                for a, x in pairs
                for b, y in pairs
                if a < b and not set(a) & set(b)
            ],
            lambda x, k: x[1] * (int(x[0] in k[0]) - int(x[0] in k[1])),
            "Check each hypothetical anomaly against the pan containing it.",
        )
    if i == 6:
        return solve(
            "Overlapping window census",
            "A row has nine cells, occupied (1) or vacant (0). Each label lists the exact cell indices sampled (leftmost 1). Readings count maximal consecutive occupied runs in that window alone. Recover the row left to right. Exactly four cells are occupied.",
            (s for s in bits(9) if sum(s) == 4),
            [
                (tuple(range(a, b)), digits(range(a + 1, b + 1)))
                for a in range(9)
                for b in range(a + 1, 10)
            ],
            lambda x, k: sum(x[j] and (j == k[0] or not x[j - 1]) for j in k),
            "Count a run at each occupied window start or vacant-to-occupied transition.",
        )
    if i == 7:

        def evolve(x, k):
            t, j = k
            for _ in range(t):
                x = (x[0],) + tuple(a ^ b for a, b in pairwise(x))
            return x[j]

        return solve(
            "Undo a cellular update",
            "Eight binary cells numbered 1–8 start at time 0. Every tick, each simultaneously becomes its previous value XOR its previous left neighbour, using zero outside the row. Recover the initial cells in order.",
            bits(8),
            [((t, j), f"time {t} cell {j + 1}") for j in range(8) for t in range(1, 7)],
            evolve,
            "Simulate snapshots using simultaneous updates with a zero left boundary.",
        )
    if i == 8:

        def shuffle(x, k):
            y = list(x)
            for j, b in enumerate(k):
                if b:
                    y[j], y[j + 1] = y[j + 1], y[j]
            return sum((j + 1) * a for j, a in enumerate(y))

        return solve(
            "Switch network checksum",
            "Six values 1–6 occur once each on six wires. Each experiment resets the wires then processes its five bits left to right. A 1 at step j swaps wires j and j+1 (j starts at 1). A 0 does nothing. Checksum is the sum of final value times wire number. Find initial values in wire order.",
            perm(range(1, 7)),
            [(k, digits(k)) for k in bits(5)],
            shuffle,
            "Apply switches in order on a fresh copy and compute the weighted output.",
        )
    if i == 9:

        def op(x, k):
            if not k:
                return x[0]
            a, b, c = k
            return x[2 * x[2 * a + b] + c]

        return solve(
            "Reverse engineer a binary gate",
            "A binary gate f has an unknown four-bit truth table. Given readings abc → f(f(a,b),c), infer [f(0,0), f(0,1), f(1,0), f(1,1)]. Constant gates are excluded. A separate reading labelled baseline, when given, denotes f(0,0).",
            (x for x in bits(4) if 0 < sum(x) < 4),
            [(k, digits(k)) for k in bits(3)] + [((), "baseline")],
            op,
            "Index the truth table with the inner output and third bit.",
        )
    if i == 10:
        rows = list(perm(range(1, 5)))
        boards = (
            a + b + c + d
            for a in rows
            for b in rows
            if len(set(a[:2] + b[:2])) == 4
            for c in rows
            if all(c[j] not in (a[j], b[j]) for j in range(4))
            for d in [tuple(10 - p - q - r for p, q, r in zip(a, b, c))]
            if len(set(d)) == 4 and len(set(c[:2] + d[:2])) == 4
        )
        return solve(
            "Four-region number grid",
            "Fill a 4×4 grid with digits 1–4. Each row, column and aligned 2×2 quadrant must contain every digit. Readings identify given cells by row and column starting at 1. Recover all 16 entries row by row.",
            boards,
            [(j, f"r{1 + j // 4}c{1 + j % 4}") for j in range(16)],
            lambda x, k: x[k],
            "Enforce row and quadrant permutations then complete each column with its missing digit.",
        )
    if i == 11:
        pairs = list(comb(range(1, 6), 2))

        def wins(x, k):
            a, b, c = k
            return sum(
                (u if y else w) in (a, b) and c in (u, w) for (u, w), y in zip(pairs, x)
            )

        return solve(
            "Tournament fragments",
            "Each pair of five teams labelled 1–5 plays once without draws. Reading abc counts how many of a and b beat c. Recover one bit per pair in this order: 12,13,14,15,23,24,25,34,35,45. A 1 means the smaller label won, otherwise 0.",
            bits(10),
            [(s, digits(s)) for s in perm(range(1, 6), 3) if s[0] < s[1]],
            wins,
            "Resolve the two possible incoming edges for each fragment and enforce a single winner per pair.",
        )
    if i == 12:
        return solve(
            "Ring of toggles",
            "Eight lamps arranged in a ring are initially off. Pressing a switch toggles that lamp and its two immediate neighbours. Each switch is pressed at most once. Final states use 1 for on and 0 for off. Recover press bits in lamp order 1–8.",
            bits(8),
            [(j, f"lamp {j + 1}") for j in range(8)],
            lambda x, k: (x[k - 1] + x[k] + x[(k + 1) % 8]) % 2,
            "Take cyclic triple parities and match the required lamp states.",
        )
    if i == 13:
        return solve(
            "Modular pair products",
            "Six chests labelled 1–6 contain distinct counts 1–6. Each reading ij gives the remainder of the product of those counts modulo 11. Infer counts in chest order.",
            perm(range(1, 7)),
            groups(6, 2),
            lambda x, k: x[k[0]] * x[k[1]] % 11,
            "Solve pair products modulo 11, retaining a permutation of 1–6.",
        )
    if i == 14:
        return solve(
            "Tree distance reconstruction",
            "Vertices 1–6 form a tree rooted at 1. Each vertex j greater than 1 has one parent with a smaller label. Readings ij give the number of edges on the path from i to j. Infer parents of 2 through 6 in order.",
            product(*(range(1, j) for j in range(2, 7))),
            groups(6, 2),
            tree_gap,
            "Lift the greater vertex label to its parent until both meet, counting edges.",
        )
    if i == 15:
        return solve(
            "Concealed Boolean rule",
            "A device applies three gates left to right: ((a op1 b) op2 c) op3 d. Each gate is AND (1), OR (2) or XOR (3). Readings abcd give output bits. Infer the three gate numbers in order.",
            product([1, 2, 3], repeat=3),
            [(k, digits(k)) for k in bits(4)],
            gates,
            "Fold input bits through each candidate gate triple in sequence.",
        )
    if i == 16:
        return solve(
            "Implication audit",
            "A configuration has eight Boolean flags labelled 1–8 and exactly four are true. For each ordered triple abc, count how many implications a implies b, b implies c are false. Infer flags in order as bits.",
            (s for s in bits(8) if sum(s) == 4),
            [(k, digits(k)) for k in perm(range(1, 9), 3)],
            lambda x, k: sum(x[a - 1] > x[b - 1] for a, b in pairwise(k)),
            "Count only true-to-false transitions in each triple.",
        )
    if i == 17:
        return solve(
            "Redundant residue checks",
            "A four-digit serial uses distinct digits 1–8. Some residues of its decimal value are reported by modulus. Recover its digits in order.",
            perm(range(1, 9), 4),
            [(m, f"mod {m}") for m in [7, 11, 13, 17, 19, 23, 29]],
            lambda x, k: int(digits(x)) % k,
            "Intersect modular congruences then filter by digit constraints.",
        )
    if i == 18:
        return solve(
            "Gapped subset ledger",
            "Exactly four of the labels 1–12 are selected with no consecutive labels. Each reading m counts the total of individual selected labels reduced modulo m before adding (do not reduce the final sum). Recover selected labels in increasing order.",
            (
                s
                for s in comb(range(1, 13), 4)
                if min(b - a for a, b in pairwise(s)) > 1
            ),
            [(m, f"m={m}") for m in range(2, 13)],
            lambda x, k: sum(a % k for a in x),
            "Filter nonconsecutive combinations by each sum of residues.",
        )
    if i == 19:
        return solve(
            "Two-stage matching",
            "People 1–4 each have one unique bike 1–4 and one unique locker 1–4. For each reading ij, multiply person i’s bike label by person j’s locker label. Infer four bike labels then four locker labels, both in person order.",
            (a + b for a in perm(range(1, 5)) for b in perm(range(1, 5))),
            [(k, digits(k)) for k in product(range(1, 5), repeat=2)],
            lambda x, k: x[k[0] - 1] * x[k[1] + 3],
            "Check the cross-product matrix under both bijection constraints.",
        )
    if i == 20:
        return solve(
            "Overlapping cohort counts",
            "Every respondent belongs to at least one of A,B,C. Each exclusive region holds 0, 1 or 2 people. Each reading counts respondents belonging to at least one named group. Infer exclusive counts in order A only, B only, AB only, C only, AC only, BC only, ABC.",
            product(range(3), repeat=7),
            [
                (m, "".join(c for j, c in enumerate("ABC") if m >> j & 1))
                for m in range(1, 8)
            ],
            lambda x, k: sum(a for j, a in enumerate(x, 1) if j & k),
            "Enumerate the seven exclusive regions and test each union count without double counting.",
        )
    if i == 21:
        return solve(
            "Rank by contested majorities",
            "Five voters numbered 1–5 have fixed preferences for either A or B, both represented. For each panel, the majority choice is known. Recover voter preferences in order as 0 for A and 1 for B. Exactly two or three choose B.",
            (x for x in bits(5) if sum(x) in [2, 3]),
            groups(5, 3),
            lambda x, k: "B" if sum(x[j] for j in k) >= 2 else "A",
            "Require every triple to have at least two supporters of its reported winner.",
        )
    if i == 22:
        return solve(
            "Hidden parenthesis structure",
            "Ten symbols form a balanced parenthesis string with no negative prefix balance. A reading a–b gives the greatest balance reached among prefixes ending at positions a through b inclusive, with positions starting at 1. Recover all symbols as 1 for open, 0 for close.",
            (
                x
                for x in bits(10)
                if sum(x) == 5 and min(accumulate(2 * j - 1 for j in x)) >= 0
            ),
            [((a, b), f"{a + 1}–{b + 1}") for a in range(10) for b in range(a, 10)],
            lambda x, k: max(list(accumulate(2 * j - 1 for j in x))[k[0] : k[1] + 1]),
            "Track prefix depth and intersect all interval maximum conditions.",
        )
    if i == 23:
        return solve(
            "Hidden modular machine",
            "The machine returns the least nonnegative remainder of a times input plus b modulo m. The unknown integers satisfy 7 ≤ m ≤ 17, 1 ≤ a < m, gcd(a,m)=1, 0 ≤ b < m. Infer [m,a,b].",
            (
                (m, a, b)
                for m in range(7, 18)
                for a in range(1, m)
                if gcd(a, m) == 1
                for b in range(m)
            ),
            [(j, f"input {j}") for j in range(35)],
            lambda x, k: (x[1] * k + x[2]) % x[0],
            "Enumerate coprime multipliers and valid shifts for each modulus.",
        )
    if i == 24:
        return solve(
            "Periodic events without labels",
            "Three independent alerts recur every 4, 5 and 7 days respectively. Their first dates are nonnegative integers strictly below the respective periods. Observations give total individual alerts in inclusive day ranges (simultaneous alerts count separately). Find first dates in period order.",
            product(range(4), range(5), range(7)),
            [((a, a + k), f"{a}–{a + k}") for a in range(30) for k in [2, 4, 7]],
            lambda x, k: sum(
                (d - a) % p == 0
                for a, p in zip(x, [4, 5, 7])
                for d in range(k[0], k[1] + 1)
            ),
            "Count each modular progression within every closed interval.",
        )


def tree_gap(x, k):
    a, b = k
    n = 0
    while a != b:
        a, b = sorted((a, b))
        b = x[b - 1] - 1
        n += 1
    return n


def gates(x, k):
    a = k[0]
    for g, b in zip(x, k[1:]):
        a = [a & b, a | b, a ^ b][g - 1]
    return a


def analytical(i, v):
    r = Random(70601 + 270 * i + v)
    n = v + 11
    if i == 0:
        # FIFO with a rolling age restriction checked by individual labels.
        supply = [n + 9, 7, 13, 3, n, 9, 22 + v]
        demand = [3, 8, n + 4, 17, 6, n - 2, 6]
        expiry = 2 + v % 2
        backlog = spoiled = 0
        batches = []
        labels = []
        served = 0
        for t, (s, d) in enumerate(zip(supply, demand)):
            if t >= expiry:
                spoiled += batches[t - expiry]
                batches[t - expiry] = 0
            batches.append(s)
            for j, b in enumerate(batches):
                y = min(d, b)
                batches[j] -= y
                d -= y
            backlog += d
            labels = [k for k in labels if k + expiry > t] + [t] * s
            served += min(len(labels), demand[t])
            labels = labels[demand[t] :]
        return problem(
            "Expiry and unserved orders",
            f"Starting empty, a warehouse receives {supply} units on successive mornings and sees {demand} units of daily demand. Goods are valid for {expiry} days including receipt day. Remove expired goods each morning, receive the delivery, then serve oldest first. Lost demand is never backlogged. Return [total expired by the last evening, total unserved, inventory that evening] as a JSON array.",
            [spoiled, backlog, sum(batches)],
            [sum(supply) - served - len(labels), sum(demand) - served, len(labels)],
            "Simulate age buckets, checking against unit-level FIFO tags and the conservation of delivered stock.",
            "sequence",
        )
    if i == 1:
        principal = 42000 + 371 * v
        rates = [2, 5, 4, 3]
        payments = [4000, 12200, 5800, 8700]
        balance = principal
        ledger = [F(principal)]
        for a, b in zip(rates, payments):
            balance += ceil(F(balance * a, 100)) - b
            ledger.append(F(ceil(ledger[-1] * F(100 + a, 100)) - b))
        return problem(
            "Compound ledger with rounding",
            f"The starting balance is {principal} cents. Each quarter first charge interest at that quarter’s percentage {rates} rounded up to a whole cent, then subtract the payment {payments} cents for that quarter. Compute the remaining balance in cents after four payments. Return an integer.",
            balance,
            int(ledger[-1]),
            "Update after each interest ceiling, checking that rounding the new total gives the same integer balance.",
        )
    if i == 2:
        shift = 17 + v
        lengths = [r.randint(1, 6) for _ in range(12)]
        starts = sorted([0, 1, 2, 4, 6, 8, 11, 14, 17, 19, 22, shift])
        last = [0, 0]
        waits = []
        for t, length in zip(starts, lengths):
            j = min(range(2), key=lambda a: last[a])
            waits.append(max(0, last[j] - t))
            last[j] = t + waits[-1] + length
        t = 0
        queue = []
        work = []
        delay = 0
        while t <= max(starts) or queue or work:
            work = [x - 1 for x in work if x > 1]
            queue.extend(s for a, s in zip(starts, lengths) if a == t)
            while len(work) < 2 and queue:
                work.append(queue.pop(0))
            delay += len(queue)
            t += 1
        return problem(
            "Two-server waiting cost",
            f"Two identical servers open at minute 0. Jobs arriving at {starts} take {lengths} minutes respectively. Use first-come first-served, ties in listed order. Jobs occupy one server without interruption, and a completion frees it instantly. Return [total pre-service waiting minutes across jobs, last completion minute] as a JSON array.",
            [sum(waits), max(last)],
            [delay, t - 1],
            "Assign the earliest free server and cross-check waiting by integrating the queue length minute by minute.",
            "sequence",
        )
    if i == 3:
        sizes = [n + 4, 17, 14, 21, 8, 16]
        rates = [7, 9, 14, 11, 20, 7]
        current = sum(a * b for a, b in zip(sizes, rates))
        extra = ceil(F(13 * sum(sizes) - current, 19 - 13))
        literal = [a for a, b in zip(rates, sizes) for _ in range(b)]
        y = 0
        while sum(literal) < 13 * len(literal):
            literal.append(19)
            y += 1
        return problem(
            "Raising a pooled average",
            f"Six disjoint teams have sizes {sizes} and exact mean scores {rates} respectively. Each new member contributes score 19 and existing scores remain unchanged. How many new members at minimum make the pooled mean at least 13?",
            extra,
            y,
            "Weight each mean by group size and close the score deficit with the surplus per newcomer.",
        )
    if i == 4:
        seq = [r.randint(4, 22) for _ in range(8)] + [n + 5]
        rate = 4

        times = [0, 16, 46, 60, 89, 110, 158, 171, 202]
        groups = []
        for j, t in enumerate(times):
            if not groups or t >= times[groups[-1][0]] + 60:
                groups.append([])
            groups[-1].append(j)
        price = sum(min(95, rate * max(seq[j] for j in g) + 12) for g in groups)
        remain = list(zip(times, seq))
        cost = 0
        while remain:
            t = remain[0][0]
            eligible = [d for x, d in remain if x - t < 60]
            cost += min(95, max(12 + 4 * d for d in eligible))
            remain = [(x, d) for x, d in remain if x - t >= 60]
        return problem(
            "Non-rolling transfer windows",
            f"Trips start at minutes {times} with respective distances {seq} km. The first uncovered trip starts a fare window covering starts from that time up to but excluding 60 minutes later. Transfers do not extend a window. Each window costs 12 cents plus 4 cents per km of its single longest trip, capped at 95 cents per window. What total is charged in cents?",
            price,
            cost,
            "Partition by each first uncovered trip, compute per-window maxima, then cap each fare.",
        )
    if i == 5:
        usage = [37, 42, 65 + n, 19, 55, 76, 32]
        allowance = 50
        credit = cost = 0
        for x in usage:
            cost += max(0, x - credit - allowance) * 7
            credit = min(15, max(0, credit + allowance - x))
        pool = []
        count = 0
        for j, x in enumerate(usage):
            pool += [j] * 50
            for _ in range(x):
                if pool:
                    pool.pop(0)
                else:
                    count += 1
            pool = pool[:15]
        return problem(
            "Expiring monthly credits",
            f"A plan adds 50 credits each month. Usage over seven months is {usage}. Consume the oldest credits first. Carry up to 15 unused credits to the following month only. Excess usage costs 7 cents per unit and buys no carryover. Starting with no credit, how many cents of overage are paid?",
            cost,
            count * 7,
            "Calculate the shortfall after carry-in and the next carry capped at 15, checking individual credit consumption.",
        )
    if i == 6:
        uses = [17, 4, 21 + n, 3, 19, 26, 28]
        refill = [6, 7, 15, 8, 8, 19, 11]
        deficits = [a - b for a, b in zip(uses, refill)]
        opening = max(accumulate(deficits))

        def ok(k):
            for a, b in zip(uses, refill):
                k += b
                if a > k:
                    return False
                k -= a
            return True

        return problem(
            "Minimum opening inventory",
            f"A workshop receives deliveries of sizes {refill} at successive day starts and must then supply orders of sizes {uses}. There is no storage cap. What is the smallest integer stock before the first delivery that avoids any shortage?",
            opening,
            next(k for k in range(sum(uses) + 1) if ok(k)),
            "Find the largest cumulative deficit, then verify minimality by simulating all smaller starting inventories.",
        )
    if i == 7:
        time = [6, 10, 7, 12, 9]
        releases = [0, 2, 7, n + 13, 36 + v]
        dry = [8, 3, 9, 7, 10]
        stage1 = stage2 = 0
        for a, b, c in zip(time, releases, dry):
            stage1 = max(stage1, b) + a
            stage2 = max(stage2, stage1) + c
        path = max(
            releases[j] + sum(time[j : k + 1]) + sum(dry[k:])
            for k in range(5)
            for j in range(k + 1)
        )
        return problem(
            "Buffered two-stage production",
            f"Five batches are released at times {releases}. Each takes {time} minutes respectively on machine A and then {dry} minutes respectively on B. Both process one batch at a time in listed order without interruption, starting as soon as possible. There is unlimited waiting space. At what minute does B finish?",
            stage2,
            path,
            "Propagate finish times at each station and verify with a longest path over possible release and B-entry points.",
        )
    if i == 8:
        size = 329 + 17 * v
        width = 7 + v % 3
        copies = 3
        payload = size * width
        blocks = ceil(F(payload, 61))
        sent = (blocks * 64 + 11) * copies
        data = [0] * payload
        packets = []
        while data:
            packets.append((data[:61] + [0] * 61)[:61] + [0] * 3)
            data = data[61:]
        return problem(
            "Bit packing with replication",
            f"Pack {size} records of {width} bits contiguously. Split the stream into 61-bit payloads, padding the final payload to full length. Add a 3-bit header to each and an 11-bit trailer to the entire transmission. Send three complete copies with no byte alignment. What is the total number of bits sent?",
            sent,
            sum(map(len, packets + [list(range(11))])) * copies,
            "Count full-width blocks with a ceiling before adding block headers and the per-copy trailer.",
        )
    if i == 9:
        A = 29 + v
        B = 37
        threshold = 190
        demand = [110, 140, 205, 310, 292, 93 + n]
        totalA = sum(A + max(0, d - 100) * 2 for d in demand)
        totalB = sum(B + max(0, d - threshold) * 3 for d in demand)
        extra = totalA - totalB
        simulation = 0
        for d in demand:
            simulation += A - B
            for k in range(1, d + 1):
                simulation += 2 * (k > 100) - 3 * (k > threshold)
        return problem(
            "Competing volume tariffs",
            f"In six periods demands are {demand}. Tariff A charges {A} credits per period plus 2 per unit beyond 100. Tariff B charges {B} per period plus 3 per unit beyond {threshold}. Allowances reset each period. For the full horizon give the signed total charge under A minus that under B.",
            extra,
            simulation,
            "Apply thresholds independently within each period and verify by charging each marginal unit.",
        )
    if i == 10:
        weights = [2, 3, n, 5]
        total = 71 + v
        quotas = [F(x * total, sum(weights)) for x in weights]
        allocation = [floor(x) for x in quotas]
        order = sorted(range(4), key=lambda j: allocation[j] - quotas[j])
        for j in order[: total - sum(allocation)]:
            allocation[j] += 1
        opts = [
            range(k * total // sum(weights), k * total // sum(weights) + 2)
            for k in weights
        ]
        optimal = min(
            (
                sum((F(x) - q) ** 2 for x, q in zip(xs, quotas)),
                tuple(-a for a in xs),
                xs,
            )
            for xs in product(*opts)
            if sum(xs) == total
        )[2]
        return problem(
            "Largest-remainder apportionment",
            f"Divide {total} identical seats in proportion to populations {weights}. Floor each exact quota, then give one remaining seat per group in order of descending fractional remainder, breaking ties by earlier list position. Return final allocations in list order as a JSON array.",
            allocation,
            list(optimal),
            "Allocate fractional remainders and cross-check by minimizing squared quota errors among adjacent integer allocations with lexicographic priority.",
            "sequence",
        )
    if i == 11:
        horizon = 160 + v * 7
        start = 13 + v
        prodA = [j for j in range(4, horizon + 1, 7)]
        prodB = [j for j in range(start, horizon + 1, 11)]
        holds = [(30, 44), (110, 134)]
        z = len({j for j in prodA + prodB if all(not a <= j <= b for a, b in holds)})
        check = 0
        for t in range(horizon + 1):
            if 30 <= t <= 44 or 110 <= t <= 134:
                continue
            check += int(
                (t >= 4 and (t - 4) % 7 == 0) or (t >= start and (t - start) % 11 == 0)
            )
        return problem(
            "Coincident production cycles",
            f"An assembler emits a part at minute 4 and every 7 minutes thereafter. Another starts at minute {start} and repeats every 11 minutes. The shared collector accepts at most one part per minute. Parts arriving at minutes 30–44 and 110–134 inclusive are lost, with no shift to either cycle. By minute {horizon} inclusive how many parts are collected?",
            z,
            check,
            "Take a union of emission times before removing blocked minutes. Audit each minute separately.",
        )
    if i == 12:
        probs = [F(n, 30), F(3, 4), F(4, 5)]
        costs = [7, 9, 12]
        order = min(
            perm(range(3)),
            key=lambda x: sum(
                costs[j] * prod(probs[k] for k in x[:h]) for h, j in enumerate(x)
            ),
        )
        expected = sum(
            costs[j] * prod(probs[k] for k in order[:h]) for h, j in enumerate(order)
        )
        order2 = sorted(range(3), key=lambda j: costs[j] / (1 - probs[j]))
        audit = F(0)
        for out in product([0, 1], repeat=3):
            mass = prod(p if y else 1 - p for y, p in zip(out, probs))
            for j in order2:
                audit += mass * costs[j]
                if not out[j]:
                    break
        return problem(
            "Ordering independent inspections",
            f"Three independent checks cost {costs} credits and pass with probabilities {n}/30, 3/4 and 4/5 respectively. Every item must be tested until its first failure or all checks pass. Choose a single order minimizing expected cost. What is that minimum expected cost per item?",
            expected,
            audit,
            "Compare all six orders via reach probabilities. Cross-check by ordering on cost per failure probability and summing over eight outcomes.",
        )
    if i == 13:
        seq = [11, 14, 8, n, 15, 7, 11, 14, 6, 17, 11]
        width = 4
        caps = [sum(seq[k : k + width]) for k in range(len(seq) - width + 1)]
        rolling = best = 0
        for j, x in enumerate(seq):
            rolling += x
            if j >= width:
                rolling -= seq[j - width]
            if j >= width - 1:
                best = max(best, rolling)
        cost = max(0, max(caps) - 40) * 9 + sum(x for x in seq if x > 13)
        fee = 9 * (best - 40)
        fee += sum(x * (x >= 14) for x in seq)
        return problem(
            "Rolling peak surcharge",
            f"Daily draws are {seq}. A surcharge is 9 credits per unit by which the largest four-consecutive-day total exceeds 40 (zero if none), plus one credit on every unit consumed on days with more than 13 units. Compute the combined charge.",
            cost,
            fee,
            "Compare all four-day sums then charge the entirety of each high-volume day, checking with a rolling sum.",
        )
    if i == 14:
        x = 80 + 3 * v
        a = [x, 40, 25]
        changes = [(0, 1, F(1, 5)), (1, 2, F(1, 3)), (2, 0, F(1, 4)), (0, 2, F(2, 5))]
        for s, d, p in changes:
            transfer = a[s] * p
            a[s] -= transfer
            a[d] += transfer
        final = F(25) + F(40, 3) + F(x, 15)
        origin = F(4 * x, 5) + final / 4
        return problem(
            "Sequential pool transfers",
            f"Pools A,B,C initially hold {x},40,25 litres. Transfer 1/5 of A to B, then 1/3 of B to C, then 1/4 of C to A, then 2/5 of A to C. Fractions refer to current holdings. How many litres remain in C?",
            a[2],
            final * F(3, 4) + origin * F(2, 5),
            "Move each exact fraction sequentially and check a direct expansion of C’s inflows and outflows.",
        )
    if i == 15:
        demands = [7, 15, n + 12, 6, 9, 17]
        arrivals = [2, 8, 3, 10, 0, 4]
        baseline = 8
        total = 0
        queue = []

        for d, t in zip(demands, arrivals):
            queue += [0] * d
            queue = queue[baseline + t :]
            total += len(queue)
        diffs = [d - baseline - t for d, t in zip(demands, arrivals)]
        audit = sum(
            max(sum(diffs[k:j]) for k in range(j + 1)) for j in range(1, len(diffs) + 1)
        )
        return problem(
            "Accumulated backlog penalty",
            f"Incoming orders on six days number {demands}. A team can finish 8 per day plus extra capacity {arrivals} respectively. Each day starts by adding that day’s orders to the backlog, then the team completes as many as possible. Spare capacity cannot be saved. Starting empty, a penalty of 1 per outstanding order applies every evening. What is the six-day penalty?",
            total,
            audit,
            "Simulate queued orders. Independently, each closing backlog equals the largest nonnegative suffix sum of demand minus capacity.",
        )
    if i == 16:
        entries = [(n, 15), (8, 20), (17, 11), (10, 22), (12, 17)]
        sold = [8, 5, 11, 13, 9]
        units = []
        cost = 0
        for (a, b), y in zip(entries, sold):
            units += [b] * a
            cost += sum(units[:y])
            units = units[y:]
        rem = sum(sold)
        basis = 0
        for q, p in entries:
            used = min(q, rem)
            basis += used * p
            rem -= used
        return problem(
            "Gross margin by lot",
            f"Five purchases (quantity, cost per unit in credits) are {entries}. Immediately after each purchase, sell the corresponding quantity in {sold} at 26 credits per unit, always consuming the oldest lot first. Opening stock is zero. Calculate total gross profit on units sold only.",
            26 * sum(sold) - cost,
            26 * sum(sold) - basis,
            "Maintain FIFO unit costs. Check by consuming the total sold quantity across cumulative purchase lots.",
        )
    if i == 17:
        loads = [n + 21, 22 + v * 3, 35 + v * 9, 18 + v * 6, 40 + v * 12]
        rates = [4, 3, 7, 5, 9]

        def time(k):
            return sum(ceil(F(q, k * w)) for q, w in zip(loads, rates))

        crews = next(k for k in range(1, 100) if time(k) <= 16)

        def days(k):
            d = 0
            for a, b in zip(loads, rates):
                while a > 0:
                    d += 1
                    a -= k * b
            return d

        return problem(
            "Whole-day staffing",
            f"Five stages in order have workloads {loads}. Each worker processes {rates} units per day respectively. All workers move together and a later stage starts no sooner than the day after the prior one finishes. Find the minimum constant workforce completing all stages in at most 16 days.",
            crews,
            next(k for k in range(1, 100) if days(k) <= 16),
            "Sum stage-specific whole days at each staffing level, checking by discrete daily production.",
        )
    if i == 18:
        quotas = [15, 19, 8, 23, 12, 18, 14]
        stock = 49 + v

        sent = [0] * 7
        while stock > 0:
            for j, limit in enumerate(quotas):
                amount = min(stock, 4, limit - sent[j])
                sent[j] += amount
                stock -= amount
        order = [
            (t, j, min(4, q - 4 * t))
            for t in range(6)
            for j, q in enumerate(quotas)
            if 4 * t < q
        ]
        trace = [j for t, j, b in order for _ in range(b)][: 49 + v]
        return problem(
            "Capped round-robin dispatch",
            f"Seven stores request {quotas} units. A dispatcher has {49 + v} units and visits stores repeatedly in listed order. Each visit sends the minimum of 4 units, unmet demand and remaining stock. Stop at stockout. Return all seven delivered quantities in store order as a JSON array.",
            sent,
            [trace.count(j) for j in range(7)],
            "Simulate visits, checking against a flattened list of possible deliveries truncated to stock.",
            "sequence",
        )
    if i == 19:
        values = [12, 17, n + 10, 24, 22, 15, 11, 9]
        changes = [1, -3, 4, 0, -2, 8, 1, -1]
        # Each adjustment belongs to the forecast date, not the reference date.
        lag = 2 + v % 4
        shifted = values[-lag:] + values[:-lag]
        total = sum(abs(x - y - d) for x, y, d in zip(values, shifted, changes))
        audit = sum(
            abs(values[(k + lag) % 8] - changes[(k + lag) % 8] - x)
            for k, x in enumerate(values)
        )
        return problem(
            "Cyclic forecast reconciliation",
            f"Eight observations in chronological order are {values}. For each position forecast its value as the observation {lag} positions earlier, wrapping around cyclically, plus the current position’s adjustment from {changes}. What is the sum of absolute forecast errors?",
            total,
            audit,
            "Use a right-rotation for the predictor and confirm by mapping each original observation forward to its destination.",
        )


def causal(i, v):
    """Small finite populations permit exact integration and an independent
    design-based consistency check. All answers are on the probability scale
    unless the question uses continuous outcomes."""

    def effect(title, prompt, answer, audit, solver):
        return problem(title, prompt, F(answer), F(audit), solver)

    if i == 0:
        counts = [80 + v * 5, 100, 120]
        active = [60, 40, 20]
        rates0 = [10, 30, 65]
        rates1 = [15, 45, 56]
        answer = F(
            sum(n * (b - a) for n, a, b in zip(counts, rates0, rates1)),
            100 * sum(counts),
        )
        y0 = y1 = 0
        for n, k, p, q in zip(counts, active, rates0, rates1):
            e = F(k, n)
            y0 += F((n - k) * p, 100) / (1 - e)
            y1 += F(k * q, 100) / e
        return effect(
            "Stratified treatment contrast",
            f"A study has three strata of sizes {counts}, of whom {active} are treated respectively. Exact conditional outcome risks, in percent, are {rates0} for untreated and {rates1} for treated in the three strata. Treat risks as known population parameters. Assume consistency, no interference, positivity and exchangeability within strata. Compute the population average causal risk difference of treatment versus no treatment on the 0–1 risk scale.",
            answer,
            (y1 - y0) / sum(counts),
            "Weight conditional differences by stratum size, checking an equivalent inverse-propensity contrast.",
        )
    if i == 1:
        treated = [51, 58, 76 + v]
        c1 = [32, 36, 41]
        c2 = [72, 81, 95]
        alpha = F(9 - 7, 9 - 4)
        y = (
            treated[2]
            - treated[1]
            - alpha * (c1[2] - c1[1])
            - (1 - alpha) * (c2[2] - c2[1])
        )
        # Fit a treatment-free affine path with intercept.
        b = F(
            ((treated[1] - c2[1]) - (treated[0] - c2[0])),
            ((c1[1] - c2[1]) - (c1[0] - c2[0])),
        )
        a = treated[0] - b * c1[0] - (1 - b) * c2[0]
        return effect(
            "Synthetic trends with an offset",
            f"Three periods have group means T={treated}, C1={c1}, C2={c2}. Only T is treated, in period 3 only, with no anticipation or spillovers. In every period untreated T would equal a constant offset plus a fixed weighted average of C1 and C2, weights summing to one. Infer the period-3 treatment effect on T as observed minus untreated mean.",
            y,
            treated[2] - (a + b * c1[2] + (1 - b) * c2[2]),
            "Match the pretreatment trend to infer the blend, then remove its predicted period-three change from T’s change.",
        )
    if i == 2:
        n0, n1 = 800, 1000
        d0, d1 = 160, 650
        y0, y1 = 280, 440 + 6 * v
        answer = (F(y1, n1) - F(y0, n0)) / (F(d1, n1) - F(d0, n0))
        # Cross multiply the two arms to a common finite comparison.
        return effect(
            "Encouragement and compliance",
            f"A randomized binary encouragement trial has exact counts [assigned, took treatment, successes] by arm. No encouragement has [{n0},{d0},{y0}], encouragement has [{n1},{d1},{y1}]. Assume exclusion, no interference, consistency, monotone uptake and instrument independence. Ignoring sampling error, estimate the causal risk difference among compliers, treatment minus no treatment, as a proportion.",
            answer,
            F(y1 * 4 - y0 * 5, d1 * 4 - d0 * 5),
            "Divide the change in outcome risk by the change in uptake, checking with both arms rescaled to 4,000 units.",
        )
    if i == 3:
        exposure = F(20 + 4 * v, 100)
        risk = [[F(1, 10), F(3, 10)], [F(3, 5), F(7, 10)]]  # [M][X]

        def risk_m(m):
            return (1 - exposure) * risk[m][0] + exposure * risk[m][1]

        def intervene(m1):
            return (1 - m1) * risk_m(0) + m1 * risk_m(1)

        return effect(
            "Front-door adjustment",
            f"Binary exposure X affects outcome Y only through binary mediator M. The front-door conditions hold: no open back-door path from X to M, X blocks all back-door paths from M to Y and all relevant cells are positive. P(X=1)={exposure}. P(M=1|X=0)=1/5 and P(M=1|X=1)=7/10. Risks P(Y=1|M=m,X=x) in order (m,x)=(0,0),(0,1),(1,0),(1,1) are 1/10,3/10,3/5,7/10. Compute P(Y=1|do(X=1)) minus P(Y=1|do(X=0)).",
            intervene(F(7, 10)) - intervene(F(1, 5)),
            F(1, 2) * (F(1, 2) * (1 - exposure) + F(2, 5) * exposure),
            "Average outcome risk at fixed mediator over marginal exposure, then contrast the resulting mediator mixtures.",
        )
    if i == 4:
        threshold = 3 + v
        direct = 3
        vals = []
        for u in range(20):
            m0 = int(u < threshold)
            m1 = int(u < threshold + 5)

            def Y(x, m, u=u):
                return 10 + u + 3 * x + 4 * m + 2 * x * m

            vals.append((Y(1, m1) - Y(0, m0)) - (Y(1, m1) - Y(1, m0)))
        return effect(
            "Nested potential outcomes",
            f"Let U be uniform on integers 0–19. The mediator M(x) equals 1 if U < {threshold}+5x, and 0 otherwise. Let Y(x,m)=10+U+3x+4m+2xm. Use the same U for all potential outcomes of a unit. Find the average natural direct effect E[Y(1,M(0))−Y(0,M(0))].",
            direct + F(2 * threshold, 20),
            F(sum(vals), 20),
            "Hold the baseline mediator fixed to isolate the interaction-adjusted direct term. Verify by subtracting each unit’s mediated change from its total effect.",
        )
    if i == 5:
        y1 = 63 + v
        y0 = 49
        feasible = [
            n
            for n in range(101)
            if n <= y1 and y1 - n <= y0 and y0 + n <= 100 and y1 - n >= 0
        ]
        return effect(
            "Sharp individual-benefit bound",
            f"The known population success risks under treatment and control are {y1}% and {y0}% respectively. No assumptions restrict how binary potential outcomes are paired. What is the sharp upper bound on the fraction of treatment successes that would have failed under control, i.e. P(Y(0)=0 | Y(1)=1)?",
            min(F(1), F(100 - y0, y1)),
            F(max(feasible), y1),
            "Maximize the benefited cell subject to the treatment-success and control-failure margins, then condition on treatment success.",
        )
    if i == 6:
        nt = [35 + v, 40, 10]
        nc = [5, 60, 70]
        means0 = [15, 30, 45]
        means1 = [21, 27, 56]
        matching = F(sum(k * (b - a) for k, a, b in zip(nt, means0, means1)), sum(nt))
        treated = [p for n, p in zip(nt, means1) for _ in range(n)]
        control = [F(k * p, n) for k, n, p in zip(nt, nc, means0) for _ in range(n)]
        return effect(
            "Effect among treated units",
            f"Three pretreatment strata have treated counts {nt} and control counts {nc}. Observed mean outcomes are {means1} in treated units and {means0} in controls respectively. Assume within-stratum exchangeability, consistency, positivity and no interference. Estimate the average causal effect of treatment on those treated (treated minus counterfactual untreated mean).",
            matching,
            (sum(treated) - sum(control)) / len(treated),
            "Weight stratum contrasts by treated counts. Verify by weighting each control by its stratum's treatment odds.",
        )
    if i == 7:
        rates = [10, 30, 50 + 2 * v]
        effects = [5, 14, -6]
        policy = [0, 75, 15]
        pop = [25, 40, 35]
        delta = sum(
            F(n * (q - p) * e, 10000) for n, p, q, e in zip(pop, rates, policy, effects)
        )

        def outcome(r):
            return sum(
                10 + (j < r[k]) * effects[k]
                for k, n in enumerate(pop)
                for _ in range(n)
                for j in range(100)
            )

        return effect(
            "Stochastic policy evaluation",
            f"Three subgroups represent {pop} percent of a population respectively. Treatment is randomized independently within each group at current rates {rates} percent. Within-group average causal effects (treated outcome minus untreated) are {effects} points. A replacement policy randomizes independently at {policy} percent. Assume no spillovers and stable outcome laws. Compute the population mean change in points, new policy minus old.",
            delta,
            F(outcome(policy) - outcome(rates), 10000),
            "Multiply each effect by its uptake change and population share. Check with representative subgroups and a common arbitrary baseline.",
        )
    if i == 8:
        y0 = F(3, 10)
        y1 = F(46 + v, 100)
        se0, sp0 = F(9, 10), F(9, 10)
        se1, sp1 = F(4, 5), F(19, 20)

        def solve(x, se, sp):
            return (x + sp - 1) / (se + sp - 1)

        def find(x, se, sp):
            [z] = [
                F(k, 300)
                for k in range(301)
                if k * se + (300 - k) * (1 - sp) == 300 * x
            ]
            return z

        return effect(
            "Differential outcome misclassification",
            f"A fully adherent randomized experiment reports exact test-positive fractions {y0} for controls and {y1} for treated units. The detector has sensitivity and specificity 9/10 and 9/10 in controls, 4/5 and 19/20 in treated units. These are conditional on the true binary outcome and known exactly. Assume no interference or missing outcomes. Find the causal risk difference for the true outcome as treated minus control.",
            solve(y1, se1, sp1) - solve(y0, se0, sp0),
            find(y1, se1, sp1) - find(y0, se0, sp0),
            "Invert each arm’s observation equation separately and verify with a grid of exact latent proportions.",
        )
    if i == 9:
        # Standardize risk ratio rather than taking a weighted mean of ratios.
        n = [40 + v, 25, 35 - v]
        pt = [22, 40, 65]
        pc = [10, 50, 48]
        total = sum(x * y for x, y in zip(n, pt))
        base = sum(x * y for x, y in zip(n, pc))
        adjusted = sum(F(x * p, base) * F(q, p) for x, q, p in zip(n, pt, pc))
        return effect(
            "Transported marginal risk ratio",
            f"A randomized trial estimates conditional risks in three strata. Under treatment they are {pt} percent, and under control {pc} percent. All conditional risks transfer unchanged to a new population whose stratum shares are {n} percent. What is the marginal causal risk ratio in the new population, risk under universal treatment divided by risk under universal control?",
            F(total, base),
            adjusted,
            "Take the ratio after standardizing both risks. Independently average stratum ratios weighted by expected control cases.",
        )
    if i == 10:
        t = 5 + v
        # Observing M restricts the exogenous variable, must retain this under do.
        worlds = [u for u in range(30) if u % 3 == 1 and u < t + 7]
        changed = [2 * u + 4 * (u < t) for u in worlds]
        count = (t + 7 + 1) // 3
        left = (t + 1) // 3
        return effect(
            "Abduction before intervention",
            f"U is uniform on integers 0 through 29. X=1 if U modulo 3 equals 1 and 0 otherwise. M=1 if U < {t}+7X and 0 otherwise. Y=2U+3X+4M. For a unit observed with X=1,M=1, find E[Y under do(X=0) | observed X=1,M=1]. Retain the unit’s U and recompute M after intervention.",
            F(sum(changed), len(changed)),
            F(count * (2 + 3 * (count - 1)) + 4 * left, count),
            "Filter exogenous states by observed evidence before replacing the X equation. Check the arithmetic progression of compatible U values.",
        )
    if i == 11:
        low = 20 + v

        def g(x, m, a):
            return 10 + 5 * x + 15 * m + (10 + 20 * m) * a

        def regime(x):
            p = F(low + 30 * x, 100)
            return p * g(x, 1, 1) + (1 - p) * g(x, 0, 0)

        def outcome(x, u):
            m = int(u < low + 30 * x)
            return 10 + 5 * x + 45 * m

        return effect(
            "Treatment-confounder feedback",
            f"A policy chooses binary first treatment X, observes binary L, then sets the second treatment A=L. Under first action x, P(L=1) is ({low}+30x)/100. The interventional mean following x, observed l, then action a is 10+5x+15l+(10+20l)a. Compare this policy with X=1 to a policy with X=0 and A=0 regardless of L. What is the first policy’s mean minus the second?",
            regime(1) - (10 + 15 * F(low, 100)),
            F(sum(outcome(1, u) - (10 + 15 * (u < low)) for u in range(100)), 100),
            "Integrate over each policy’s induced L distribution. For the comparator fix the second action at zero even for L=1.",
        )
    if i == 12:
        effect0 = 9 + v
        outcomes = [30, 33, 36 + effect0 + 2, 36 + effect0 + 4]
        uptakes = [20, 25, 75, 80]
        step = lambda arr: 2 * arr[2] - arr[3] - (2 * arr[1] - arr[0])
        return effect(
            "Fuzzy threshold extrapolation",
            f"At running variable values [−2,−1,1,2], observed outcome means are {outcomes} and treatment uptake percentages are {uptakes}. The assignment cutoff is 0. Each series is exactly linear separately to the left and right up to 0. Assume the fuzzy regression discontinuity identification assumptions including exclusion, continuity and monotonicity. Estimate the treatment effect in outcome units for local compliers at the cutoff.",
            F(100 * step(outcomes), step(uptakes)),
            F(effect0 * 100, 40),
            "Extrapolate both fitted lines to zero, then divide the outcome discontinuity by the discontinuity in uptake probability.",
        )
    if i == 13:
        high = 65 + v
        # Selection fractions by outcome and treatment, no dependence beyond these.
        cases0 = 20
        cases1 = high

        def restore(p, q1, q0):
            return (p / q1) / (p / q1 + (1 - p) / q0)

        def brute(p, q1, q0):
            ratio = F(p, 100)
            a = ratio * q0
            b = (1 - ratio) * q1
            return a / (a + b)

        return effect(
            "Outcome-dependent sampling",
            f"A randomized study retains units with probabilities depending on arm and true outcome. Successes and failures in controls are retained with probabilities 1/2 and 1/4. In treatment they are retained with probabilities 3/4 and 1/2. Among those retained, exact success risks are {cases0}% for controls and {cases1}% for treatment. With consistency and no interference, recover the original causal risk difference, treatment minus control.",
            restore(F(cases1, 100), F(3, 4), F(1, 2))
            - restore(F(cases0, 100), F(1, 2), F(1, 4)),
            brute(cases1, 3, 2) - brute(cases0, 2, 1),
            "Undo retention separately by arm and renormalize. Cross-check by dividing observed odds by the success-to-failure retention ratio.",
        )
    if i == 14:
        p = 47 + v
        lower = max(0, p - 20)
        return effect(
            "Selection bounds for always-observed units",
            f"In a randomized study 60% would be observed under control and 80% under treatment. Observation is monotone: anyone observed under control is observed under treatment. Among all units, those both observed and successful are 24% under control and {p}% under treatment. Outcomes are binary. Assume consistency and no interference. What is the sharp lower bound on the treated-minus-control mean outcome among units observed under both regimes?",
            F(lower - 24, 60),
            min(F(k - 24, 60) for k in range(61) if 0 <= p - k <= 20),
            "Allocate as many treated successes as possible to the treatment-only observed group. Contrast remaining successes among the always-observed units.",
        )


def generate(cat: str, i: int, v: int) -> dict:
    functions = {
        "logic": (logic, 25),
        "analytical": (analytical, 20),
        "causal": (causal, 15),
    }
    fn, count = functions[cat]
    if not (0 <= i < count and 0 <= v <= 10):
        raise ValueError("Out-of-range question index")
    result = fn(i, v)
    if result["method"] == "numeric":
        units = {
            "analytical": {
                1: "cents",
                4: "cents",
                5: "cents",
                7: "min",
                8: "bits",
                9: "credits",
                12: "credits",
                13: "credits",
                14: "litres",
                16: "credits",
            },
            "causal": {7: "points"},
        }
        unit = units.get(cat, {}).get(i)
        if unit:
            result["unit"] = unit
        result["contract"] = (
            "Give one number in the requested scale, without a unit label."
        )
    return result


def validate():
    seen = set()
    for cat, count in (("logic", 25), ("analytical", 20), ("causal", 15)):
        for i in range(count):
            for v in range(11):
                q = generate(cat, i, v)
                if q["prompt"] in seen:
                    raise ValueError("Duplicate prompt")
                seen.add(q["prompt"])
    return len(seen)


def read_label(i, x, label):
    """Separate check of a recovered state using the actual printed label.
    No generator callback or private probe index is shared with this audit."""
    if i in (0, 1, 13, 14, 19):
        a, b = map(int, label)
        if i == 0:
            return x[a - 1] - x[b - 1]
        if i == 1:
            ring = list(range(6)) * 2
            return ring.index(x[b - 1], x[a - 1]) - x[a - 1]
        if i == 13:
            return sum([x[a - 1]] * x[b - 1]) % 11
        if i == 19:
            return x[a - 1] * x[b + 3]

        def ancestors(j):
            nodes = set()
            while j != 1:
                nodes.add(j)
                j = x[j - 2]
            return nodes

        return len(ancestors(a) ^ ancestors(b))
    if i == 2:
        code = label.translate(str.maketrans("ABCD", digits(x)))
        return sum(map(int, code.split("+")))
    if i == 3:
        a, b, c = [x[int(ch) - 1] for ch in label]
        return (a + b + c) % 2
    if i == 4:
        exact = 0
        unmatched = []
        available = []
        for wanted, given in zip(label, digits(x)):
            if wanted == given:
                exact += 1
            else:
                unmatched.append(wanted)
                available.append(given)
        others = 0
        for d in unmatched:
            if d in available:
                available.remove(d)
                others += 1
        return (exact, others)
    if i == 5:
        weights = [10] * 8
        weights[x[0] - 1] += x[1]
        left, right = [
            sum(weights[int(t) - 1] for t in group) for group in label.split(" vs ")
        ]
        return (left > right) - (left < right)
    if i == 6:
        return sum(
            bool(run)
            for run in digits(x)[int(label[0]) - 1 : int(label[-1])].split("0")
        )
    if i == 7:
        _, tick, _, cell = label.split()
        t, j = int(tick), int(cell) - 1
        # Pascal coefficients of (I + shift)^t over GF(2).
        return sum(choose(t, k) * x[j - k] for k in range(min(t, j) + 1)) % 2
    if i == 8:
        # Reverse the operations on the positional weights.
        weights = list(range(1, 7))
        for j in range(4, -1, -1):
            if label[j] == "1":
                weights[j : j + 2] = weights[j : j + 2][::-1]
        return sum(a * b for a, b in zip(weights, x))
    if i == 9:
        table = dict(zip(product((0, 1), repeat=2), x))
        if label == "baseline":
            return table[0, 0]
        a, b, c = map(int, label)
        return table[table[a, b], c]
    if i == 10:
        grid = [x[j : j + 4] for j in (0, 4, 8, 12)]
        for row in grid + list(zip(*grid)):
            if sorted(row) != [1, 2, 3, 4]:
                raise ValueError("Grid row or column mismatch.")
        for a, b in product((0, 2), repeat=2):
            if len(set(grid[a][b : b + 2] + grid[a + 1][b : b + 2])) != 4:
                raise ValueError("Grid quadrant mismatch.")
        return grid[int(label[1]) - 1][int(label[3]) - 1]
    if i == 11:
        a, b, c = map(int, label)
        wins = set()
        for (j, k), flag in zip(comb(range(1, 6), 2), x):
            wins.add((j, k) if flag else (k, j))
        return int((a, c) in wins) + int((b, c) in wins)
    if i == 12:
        switches = [0] * 8
        for j, press in enumerate(x):
            if press:
                for k in [-1, 0, 1]:
                    switches[(j + k) % 8] ^= 1
        return switches[int(label[-1]) - 1]
    if i == 15:
        op = {
            1: lambda a, b: a * b,
            2: lambda a, b: max(a, b),
            3: lambda a, b: abs(a - b),
        }
        a, b, c, d = map(int, label)
        return op[x[2]](op[x[1]](op[x[0]](a, b), c), d)
    if i == 16:
        a, b, c = [x[int(j) - 1] for j in label]
        return int(bool(a and not b)) + int(bool(b and not c))
    if i == 17:
        modulus = int(label.split()[-1])
        y = 0
        for d in x:
            y = (10 * y + d) % modulus
        return y
    if i == 18:
        base = int(label[2:])
        return sum(x) - base * sum(s // base for s in x)
    if i == 20:
        names = ["A", "B", "AB", "C", "AC", "BC", "ABC"]
        return sum(y for y, name in zip(x, names) if set(name) & set(label))
    if i == 21:
        return "AB"[sorted(x[int(y) - 1] for y in label)[1]]
    if i == 22:
        a, b = map(int, label.split("–"))
        return max(2 * sum(x[:j]) - j for j in range(a, b + 1))
    if i == 23:
        m, a, b = x
        value = b
        for _ in range(int(label.split()[-1])):
            value = (value + a) % m
        return value
    if i == 24:
        a, b = map(int, label.split("–"))
        return sum((b - s) // p - (a - 1 - s) // p for s, p in zip(x, (4, 5, 7)))
    raise ValueError(i)
