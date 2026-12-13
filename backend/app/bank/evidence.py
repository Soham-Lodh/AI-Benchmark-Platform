"""Data analysis, constrained transformations and source-grounded inference.

Indices 0..10 select the base instance and ten deterministic alternatives.
Every emitted task checks an alternate calculation or an independent witness.
"""

import base64
import io
from collections import Counter, deque
from fractions import Fraction as F
from itertools import chain, combinations, groupby, pairwise, permutations, product
from random import Random
from statistics import median
from string import ascii_uppercase

from PIL import Image, ImageDraw, ImageFont


def _check(a, b):
    if a != b:
        raise ValueError(f"disagreeing reference computations: {a!r}, {b!r}")


def _q(title, prompt, expected, solver, method="numeric", **extra):
    if "contract" not in extra:
        extra["contract"] = {
            "numeric": "Return one number or exact fraction.",
            "exact": "Return only the specified string.",
            "sequence": "Return a JSON array in the requested order.",
            "set": "Return a JSON array of labels, in any order.",
            "matrix": "Return a JSON array of rows.",
            "composite": "Return one JSON object with keys "
            + (", ".join(expected.keys()) if isinstance(expected, dict) else "")
            + ".",
        }.get(method, "")
    return dict(
        title=title,
        prompt=prompt,
        expected=expected,
        method=method,
        solver=solver,
        **extra,
    )


def _num(title, prompt, n, check, solver, **extra):
    _check(n, check)
    if isinstance(n, F):
        n = int(n) if n.denominator == 1 else str(n)
        prompt += " Give the exact result or a decimal within 0.00001."
        return _q(title, prompt, n, solver, atol=1e-5, **extra)
    return _q(title, prompt, n, solver, **extra)


def _data(i, v, rng):
    if i == 0:
        easy, hard = 85 + v, 48 - v
        a = (easy + 3, hard + 6 + v % 5)
        b = (easy, hard)
        raw = (2 * a[0] + 8 * a[1]) - (7 * b[0] + 3 * b[1])
        adj = (a[0] + a[1] - b[0] - b[1]) * 5
        counts = [(2 * a[0], 200), (8 * a[1], 800), (7 * b[0], 700), (3 * b[1], 300)]
        x, y, z, w = [F(k, n) for k, n in counts]
        _check(
            (raw, adj),
            (
                sum(k for k, _ in counts[:2]) - sum(k for k, _ in counts[2:]),
                1000 * ((x - z) / 2 + (y - w) / 2),
            ),
        )
        return _q(
            "Case mix reversal",
            f"Trials report (successes,total) in order A-easy, A-hard, B-easy, B-hard as {counts}. "
            "Find A minus B success-rate gaps in parts per thousand, first pooled, then standardized "
            "to 50% easy and 50% hard in each arm.",
            {"pooled": raw, "standardized": adj},
            "Pool successes over 1,000 per arm. Reweight the two within-stratum differences equally.",
            "composite",
        )
    if i == 1:
        days = [sorted(rng.sample(range(1, 16), 8 + j % 3)) for j in range(6)]
        cohort = (set(days[1]) | set(days[2])) - set(days[0])
        repeat = set(days[3]) & (set(days[4]) | set(days[5]))
        good = [
            u
            for u in range(1, 16)
            if min([d for d, row in enumerate(days) if u in row] or [-1]) in (1, 2)
        ]
        return _num(
            "Cohort retention with a washout",
            f"Six daily login lists (days 0 to 5) are {days}. Enroll users first observed on day 1 or 2. "
            "What fraction of enrollees returned on day 3 AND at least one of days 4 and 5?",
            F(len(cohort & repeat), len(cohort)),
            F(
                sum(u in days[3] and any(u in day for day in days[4:]) for u in good),
                len(good),
            ),
            "Subtract the day-0 set before counting unique enrollees. Require both return windows.",
        )
    if i == 2:
        xs = sorted(rng.sample(range(4, 80), 8))
        f = [rng.randint(2, 9) for _ in xs]
        g = f[:]
        g[1] -= 2
        g[-2] += 2
        expanded = sorted(chain.from_iterable([x] * n for x, n in zip(xs, g)))
        n = sum(g)

        def rank(k):
            return next(x for j, x in enumerate(xs) if sum(g[: j + 1]) >= k)

        return _num(
            "Corrected weighted median",
            f"Read (value, frequency) pairs {list(zip(xs, f))}. Two entries were recorded as {xs[1]} "
            f"instead of {xs[-2]}. After correction, what is the sample median? Average the two middle observations for an even sample.",
            F(rank((n + 1) // 2) + rank(n // 2 + 1), 2),
            F(median(expanded)),
            "Move the two frequencies without changing sample size, then invert the corrected cumulative counts.",
        )
    if i == 3:
        lots = [(10 + v, 31), (16, 40 + v), (9, 35 + 2 * v)]
        k = 18 + v
        qty = sum(n for n, _ in lots)
        weighted = F(sum(n * p for n, p in lots) * k, qty)
        fifo = 31 * (10 + v) + 8 * (40 + v)
        units = [p for n, p in lots for _ in range(n)]
        return _num(
            "Inventory method reconciliation",
            f"All lots arrive before any sales. In arrival order (units, unit cost) are {lots}. "
            f"Sell {k} units. Compute periodic weighted-average cost of sales minus FIFO cost of sales, without intermediate rounding.",
            weighted - fifo,
            F(sum(units) * k, len(units)) - sum(units[:k]),
            "Value all sold units at the common weighted purchase cost and subtract oldest-lot consumption.",
        )
    if i == 4:
        t = [0] + sorted(rng.sample(range(4, 55), 6))
        rec = list(zip(t, rng.sample(range(10, 80), 7)))
        left, right = 8, 51
        area = sum(
            max(0, min(b, right) - max(a, left)) * y
            for (a, y), b in zip(rec, t[1:] + [60])
        )
        sample = sum(max(p for p in rec if p[0] <= k)[1] for k in range(left, right))
        return _num(
            "Windowed sensor mean",
            f"At minute t the level changes instantly and holds until the next update. Observations (t, level) are {rec}. "
            "Calculate the time-weighted mean from minute 8 to minute 51.",
            F(area, right - left),
            F(sample, right - left),
            "Clip every constant segment to the observation window. Divide the integrated signal by 43 minutes.",
        )
    if i == 5:
        a, b, c, d = rng.sample(range(4, 25), 4)
        rates = [a, -b, c, -d]
        nav = F(1000)
        for r in rates:
            nav *= F(100 + r, 100)
        nav -= F(1, 100) * max(0, nav - 1000)
        perc = (nav - 1000) / 10
        total = (100 + a) * (100 - b) * (100 + c) * (100 - d) - 100**4
        return _num(
            "Compounding after a performance fee",
            f"A fund compounds four successive percentage returns {rates}. At the end it charges 1% of any positive "
            "cumulative gain, zero if there is a loss. What is the signed net percentage return? "
            "Give the number of percentage points without a percent sign.",
            perc,
            F(100 * total - max(total, 0), 100**4),
            "Compound the four growth factors. Apply the fee only to positive gains over the initial principal.",
        )
    if i == 6:
        rows = [(x, 4 * x + rng.randint(-6, 6)) for x in range(1, 9)]
        j = v % 6 + 1
        data = rows[:j] + rows[j + 1 :]
        n = len(data)
        a, b = map(sum, zip(*data))
        num = n * sum(x * y for x, y in data) - a * b
        den = n * sum(x * x for x, _ in data) - a * a
        pairs = [(x - u, y - w) for (x, y), (u, w) in combinations(data, 2)]
        return _num(
            "Refit after calibration failure",
            f"Measurements (x,y) are {rows}. Exclude x={j + 1} because its calibration failed. "
            "What is the ordinary least squares slope of y on x, including an intercept?",
            F(num, den),
            F(sum(x * y for x, y in pairs), sum(x * x for x, y in pairs)),
            "Compute centered cross-products over the retained sample, then divide by the centered x sum of squares.",
        )
    if i == 7:
        ratings = [rng.randint(0, 10) for _ in range(16)]
        updates = [(k, rng.randint(0, 10)) for k in rng.sample(range(16), 5)] + [(v, 9)]
        latest = ratings[:]
        for k, n in updates:
            latest[k] = n
        score = sum((n >= 9) - (n <= 6) for n in latest)
        counts = Counter(
            next(r for a, r in reversed(list(enumerate(ratings)) + updates) if a == k)
            for k in range(16)
        )
        ref = counts[10] + counts[9] - sum(counts[i] for i in range(7))
        return _num(
            "Survey correction ledger",
            f"Initial ratings for IDs 0 through 15 are {ratings}. In order, apply replacement pairs (ID,rating) {updates}. "
            "Compute 100 times (fraction scoring at least 9 minus fraction scoring at most 6) after all corrections.",
            F(100 * score, 16),
            F(100 * ref, 16),
            "Keep each ID's last rating. Scores of seven and eight count in the denominator only.",
        )
    if i == 8:
        spans = sorted((x, x + rng.randint(4, 11)) for x in rng.sample(range(18), 10))
        delta = Counter()
        for start, end in spans:
            delta[start] += 1
            delta[end] -= 1
        active = length = prev = 0
        for x in sorted(delta):
            if active >= 3:
                length += x - prev
            active += delta[x]
            prev = x
        return _num(
            "Concurrent occupancy",
            f"Bookings cover half-open [start,end) minute intervals {spans}. "
            "For how many minutes are at least three bookings active simultaneously?",
            length,
            sum(sum(a <= t < b for a, b in spans) >= 3 for t in range(30)),
            "Sweep grouped starts and ends. Sum segment lengths at multiplicity three or higher.",
        )
    if i == 9:
        times = rng.sample(range(2, 10), 5)
        speeds = rng.sample(range(30, 80), 5)
        idle = 4 + v
        dist = sum(t * s for t, s in zip(times, speeds))
        obs = [0] * idle + [s for s, t in zip(speeds, times) for _ in range(t)]
        return _num(
            "Travel log inconsistency",
            f"Moving segments (minutes, km/h) are {list(zip(times, speeds))} plus {idle} stationary minutes. "
            "Find the unweighted arithmetic mean of the five moving speeds minus actual whole-trip "
            "average speed. Give the signed difference in km/h.",
            F(sum(speeds), 5) - F(dist, sum(times) + idle),
            F(sum(x - y for x in speeds for y in obs), 5 * len(obs)),
            "Weight speed by moving duration, include stationary time, then subtract from the unweighted mean.",
            unit="km/h",
        )
    if i == 10:
        rows = [
            (name, idx, rng.randint(1, 8), rng.randint(50, 95))
            for name, idx in zip("ABCDEFGH", rng.sample(range(10, 50), 8))
        ]
        pairs = [(name, price + 3 * days, q) for name, price, days, q in rows]
        winners = [
            a
            for a, c, x in pairs
            if not any(b <= c and y >= x and (b < c or y > x) for _, b, y in pairs)
        ]
        best = -1
        check = []
        for cost in sorted({c for _, c, _ in pairs}):
            top = max(x for _, c, x in pairs if c == cost)
            if top > best:
                check.extend(a for a, c, x in pairs if c == cost and x == top)
                best = top
        _check(sorted(winners), sorted(check))
        return _q(
            "Dominance after delay penalties",
            f"Proposals (ID, price, days, quality) are {rows}. Minimize price + 3 times days and maximize quality. "
            "Find all IDs not dominated by another proposal at least as good on both and strictly better on one.",
            winners,
            "Sort adjusted costs and retain each new quality record, including ties at the same cost.",
            "set",
        )
    if i == 11:
        vals = [rng.randint(2, 16) for _ in range(5)] + [
            rng.randint(12, 23) for _ in range(5)
        ]

        def sse(x):
            return sum(t * t for t in x) - F(sum(x) ** 2, len(x))

        def loss(x):
            return sum((t - F(sum(x), len(x))) ** 2 for t in x)

        k = min(range(2, 9), key=lambda a: sse(vals[:a]) + sse(vals[a:]))
        return _num(
            "Regime break",
            f"Ordered demand is {vals}. Fit two consecutive constant-mean segments with at least two readings each. "
            "Choose the first segment length minimizing total squared error. Break ties by smaller length.",
            k,
            min((loss(vals[:a]) + loss(vals[a:]), a) for a in range(2, 9))[1],
            "Compare within-segment sums of squares for each legal boundary using exact arithmetic.",
        )
    if i == 12:
        logs = ["".join(rng.choices("APX", weights=[3, 3, 2], k=7)) for _ in range(9)]

        def done(log):
            a = False
            for c in log:
                if c == "P" and a:
                    return True
                if c in "AX":
                    a = c == "A"
            return False

        return _num(
            "Abandoned conversion chains",
            f"User event streams, each in time order, are {logs}. A opens a cart, X clears it and P is a purchase. "
            "How many distinct users made at least one P after an A without an intervening X?",
            sum(map(done, logs)),
            sum(any("AP" in part for part in log.split("X")) for log in logs),
            "Scan each history for an open cart before purchase. A user counts once even after multiple purchases.",
        )
    if i == 13:
        counts = [[rng.randint(2, 10) for _ in range(3)] for _ in range(3)]
        for j in range(3):
            counts[j][j] += 8

        def f1(j):
            return F(2 * counts[j][j], sum(counts[j]) + sum(r[j] for r in counts))

        def alt(j):
            p = F(counts[j][j], sum(r[j] for r in counts))
            r = F(counts[j][j], sum(counts[j]))
            return 2 * p * r / (p + r)

        return _num(
            "Unweighted class F1",
            f"Confusion matrix {counts} has actual classes on rows and predictions on columns in the same order. "
            "For every class compute the harmonic mean of its precision and recall. Report their unweighted mean.",
            sum(map(f1, range(3))) / 3,
            sum(map(alt, range(3))) / 3,
            "Use twice the diagonal entry over row plus column totals for each class, then average.",
        )
    if i == 14:
        y = sorted(rng.sample(range(1, 45), 9))
        n = len(y)
        return _num(
            "Redistribution and inequality",
            f"Household holdings are {y}. Transfer 3 from the richest to the poorest, then reorder. "
            "Find the resulting population Gini, defined as the mean absolute gap over all ordered pairs "
            "(including self-pairs) divided by twice the new mean.",
            F(
                sum(
                    abs(x - z)
                    for x in [y[0] + 3, *y[1:-1], y[-1] - 3]
                    for z in [y[0] + 3, *y[1:-1], y[-1] - 3]
                ),
                2 * n * sum(y),
            ),
            F(
                sum(
                    (2 * k - n - 1) * a
                    for k, a in enumerate(sorted([y[0] + 3, *y[1:-1], y[-1] - 3]), 1)
                ),
                n * sum(y),
            ),
            "Apply the transfer, sort and weight each value by 2r − n − 1 for rank r. Divide by n times total holdings.",
        )
    if i == 15:
        old = rng.sample(range(5, 20), 4)
        new = rng.sample(range(5, 20), 4)
        qty = rng.sample(range(7, 31), 4)
        current = rng.sample(range(7, 31), 4)
        dot = lambda p, q: sum(x * y for x, y in zip(p, q))
        diff = F(dot(new, qty), dot(old, qty)) - F(dot(new, current), dot(old, current))

        def weighted(q):
            return sum(F(b - a, a) * a * n for a, b, n in zip(old, new, q)) / dot(
                old, q
            )

        return _num(
            "Changing-basket price indices",
            f"Products have (old price,new price,old quantity,new quantity) {list(zip(old, new, qty, current))}. "
            "Price index = 100 times new expenditure over old expenditure with a fixed quantity basket. "
            "Return the index using old quantities minus the index using new quantities.",
            100 * diff,
            100 * (weighted(qty) - weighted(current)),
            "Use each quantity vector twice to value its basket at both price levels before taking the index gap.",
        )
    return _chart(i, v, rng)


def _chart(i, v, rng):
    # A fixed drawing scale makes screen error explicit. Independently sample
    # every one-pixel column using the pixel coordinates of rendered endpoints.
    paper, ink, grid, accent = "#f2f4f3", "#0a0908", "#a9927d", "#49111c"
    chart = Image.new("RGB", (760, 440), paper)
    pen = ImageDraw.Draw(chart)
    font = ImageFont.load_default(size=17)

    def pixel(x, y):
        return 72 + 32 * x, 364 - 16 * y

    for j in range(0, 21, 2):
        pen.line((pixel(0, j), pixel(20, j)), fill=grid, width=1)
        pen.line((pixel(j, 0), pixel(j, 20)), fill=grid, width=1)
        pen.text((51, pixel(0, j)[1]), str(j), font=font, fill=ink, anchor="mm")
        pen.text((pixel(j, 0)[0], 385), str(j), font=font, fill=ink, anchor="mm")
    pen.text((390, 414), "Time", font=font, fill=ink, anchor="mm")
    pen.text((72, 18), "Level", font=font, fill=ink, anchor="lm")
    pen.line((pixel(0, 20), pixel(0, 0), pixel(20, 0)), fill=ink, width=2)
    geometry = {"series": [], "originPx": [72, 364], "scalePx": [32, -16]}

    def trace(ys, color):
        stride = 20 // (len(ys) - 1)
        geometry["series"].append(ys)
        geometry["x"] = list(range(0, 21, stride))
        pts = [pixel(k * stride, a) for k, a in enumerate(ys)]
        pen.line(pts, fill=color, width=3)
        samples = []
        for x, y in pts:
            pen.ellipse((x - 3, y - 3, x + 3, y + 3), fill=color)
        for (u, w), (x, y) in pairwise(pts):
            for j in range(u, x):
                samples.append((364 - (w + (j + 0.5 - u) * (y - w) / (x - u))) / 16)
        return pts, samples

    if i == 16:
        low, high = 1 + v % 6, 14 + v % 5
        high2, low2 = 19 - v // 2, 2 + v // 2
        _, a = trace([low, high], ink)
        _, b = trace([high2, low2], accent)
        t = 20 * (high2 - low) / (high - low + high2 - low2)
        _check(abs(t - sum(x < y for x, y in zip(a, b)) / 32) <= 1 / 32, True)
        title = "Line crossing time"
        question = (
            "At what time do the increasing and decreasing series have the same level?"
        )
        explain = "Solve the linear interpolation equality between the two segments."
        # Each line has ±3 px uncertainty in y. Convert their separation to x.
        tol = round(6 / 16 * 20 / (high - low + high2 - low2) + 1 / 32, 3)
    if i == 17:
        ys = rng.sample(range(2, 20), 6)
        _, a = trace(ys, accent)
        t = 2 * (ys[0] + 2 * sum(ys[1:-1]) + ys[-1])
        _check(abs(sum(a) / 32 - t) < 1e-6, True)
        title = "Accumulated flow"
        question = "Level is the instantaneous flow rate. What is the total volume over time 0 to 20?"
        explain = "Integrate five linear trapezoids of width four. The error bound is 20 times three vertical pixels."
        tol = 20 * 3 / 16
    if i == 18:
        ys = rng.sample(range(2, 20), 6)
        while max(b - a for a, b in pairwise(ys)) < 4:
            ys = rng.sample(range(2, 20), 6)
        pts, a = trace(ys, accent)
        t = max(b - a for a, b in pairwise(ys)) / 4
        _check(t, max((y - h) * 2 / (x - u) for (u, y), (x, h) in pairwise(pts)))
        title = "Steepest increase"
        question = "Find the highest signed rate of increase in level per unit time across any linear segment."
        explain = "Divide consecutive level differences by the four-unit spacing. Allow two endpoints of three pixels each."
        tol = 6 / 16 / 4
    if i == 19:
        ys = [3 + v % 3, 16 + v % 4, 1 + v // 3, 14 + v // 2, 6 - v % 3, 17 + v % 3]
        _, a = trace(ys, accent)
        t = sum(4 * (max(x, y) - 10) / abs(x - y) for x, y in pairwise(ys))
        _check(abs(sum(x > 10 for x in a) / 32 - t) <= 5 / 32, True)
        title = "Time above capacity"
        question = "Over time 0 to 20, what is the total duration for which level exceeds 10? Include fractional segments."
        explain = "Interpolate every threshold crossing. Sum above-threshold durations with a three-pixel uncertainty per crossing."
        tol = round(sum(4 * 3 / 16 / abs(x - y) + 1 / 32 for x, y in pairwise(ys)), 3)
    buf = io.BytesIO()
    chart.save(buf, format="PNG")
    return _q(
        title,
        question + f" Read the chart as piecewise linear. Absolute tolerance is {tol}.",
        round(t, 8),
        explain,
        "visual",
        atol=tol,
        accept_interval=[round(t-tol,8),round(t+tol,8)],
        image=base64.b64encode(buf.getvalue()).decode("ascii"),
        chart=geometry,
        contract="Return a single number.",
    )


def _instructions(i, v, rng):
    def emit(title, prompt, a, b, solver, method="sequence", **kwargs):
        _check(a, b)
        return _q(title, prompt, a, solver, method, **kwargs)

    if i == 0:
        vals = [
            ("ABCDEFGHIJKL"[j], x) for j, x in enumerate(rng.sample(range(10, 98), 12))
        ]
        order = lambda p: (p[1] % 4, -sum(map(int, str(p[1]))))
        ranks = [
            sum(
                order(w) < order(z) or order(w) == order(z) and k < j
                for k, w in enumerate(vals)
            )
            for j, z in enumerate(vals)
        ]
        return emit(
            "Stable composite sort",
            f"Records (ID,number) are {vals}. Sort by increasing remainder modulo 4, then decreasing digit sum. "
            "Preserve input order for remaining ties. Return only IDs at even one-based positions in the resulting order.",
            [name for name, _ in sorted(vals, key=order)[1::2]],
            [vals[ranks.index(k)][0] for k in range(1, 12, 2)],
            "Use the original position for the final comparison. Count one-based positions after sorting.",
        )
    if i == 1:
        old = "".join(rng.sample(ascii_uppercase, 18))
        starts = [2, 7 + v % 2, 13]
        edits = [(p, n, r) for p, n, r in zip(starts, [3, 1, 2], ["F", "PXQ", ""])]
        out = old
        for a, n, r in reversed(edits):
            out = out[:a] + r + out[a + n :]
        alt = list(old)
        for a, n, r in edits:
            alt[a] = r
            for j in range(a + 1, a + n):
                alt[j] = ""
        return emit(
            "Simultaneous patch offsets",
            f"Original string {old}. Edits (offset, remove count, replacement) are {edits}. "
            "Apply all offsets to the original zero-based string and replace simultaneously. "
            "Then rotate the patched string right by three characters. Return the resulting uppercase string.",
            out[-3:] + out[:-3],
            "".join(alt)[-3:] + "".join(alt)[:-3],
            "Apply edits from greatest offset to least, preserving original coordinates. Move the final three characters to the front.",
            "exact",
        )
    if i == 2:
        ring = list(range(1, 10 + v % 5))
        stride = rng.sample(range(2, 9), 4)
        circle = deque(ring)
        drop = []
        while len(circle) > 1:
            circle.rotate(1 - stride[len(drop) % 4])
            drop.append(circle.popleft())
        seen = set()
        left = ring[:]
        index = 0
        while len(left) > 1:
            index = (index + stride[len(seen) % 4] - 1) % len(left)
            z = left.pop(index)
            seen.add(z)
            if len(left) == 2:
                penult = z
        return emit(
            "Cycling elimination",
            f"Seats clockwise {ring}. Start at seat 1, counting the current seat as one. Remove every k-th remaining seat, "
            f"restarting at its clockwise neighbor with the next k in repeating list {stride}. Stop with one survivor. "
            "Return the last two eliminated seats in removal order followed by the survivor.",
            drop[-2:] + list(circle),
            [penult, z, left[0]],
            "Rotate the surviving ring to the next victim. The seat following the removed one starts the next count.",
        )
    if i == 3:
        mat = [rng.sample(range(1, 10), 4) for _ in range(3)]
        turn = list(zip(*mat[::-1]))
        result = [list(row[k % 3 :] + row[: k % 3]) for k, row in enumerate(turn)]
        ref = [[mat[2 - (j + k) % 3][k] for j in range(3)] for k in range(4)]
        return emit(
            "Rotate then shear",
            f"Given matrix {mat}, rotate the entire matrix clockwise by a quarter turn. "
            "Then cyclically shift output row k left by k positions, using zero-based row indices. Return the final matrix.",
            result,
            ref,
            "The rotated row k reads original column k bottom to top. Index its entries cyclically.",
            "matrix",
        )
    if i == 4:
        events = [(k, j, rng.randrange(2, 50)) for k in "ABCD" for j in range(1, 4)]
        events[3 * (v % 4) + 2] = (ascii_uppercase[v % 4], 3, None)
        rng.shuffle(events)
        events.append(("B", 3, 55 + v))
        latest = {}
        for k, j, n in events:
            if k not in latest or latest[k][0] <= j:
                latest[k] = (j, n)
        ref = {}
        for k, j, n in sorted(events, key=lambda x: x[1]):
            if n is None:
                ref.pop(k, None)
            else:
                ref[k] = n
        return emit(
            "Revision replay with tombstones",
            f"Events in arrival order (key,version,value) are {events}. Per key, keep highest version and prefer later "
            "arrival on a tie. A winning None deletes the key with no fallback. Return a JSON object of surviving keys to values.",
            {k: n for k, (_, n) in latest.items() if n is not None},
            ref,
            "Identify latest winners before acting on deletions, retaining the last event per tied version.",
            "composite",
        )
    if i == 5:
        blocks = rng.sample(["Ax", "B,", "Ci", "d,", "E,", "f,", "G,"], 5)
        pieces = [blocks[0], blocks[1] + "," + blocks[3], blocks[2], "", blocks[4]]
        raw = ",".join(s.replace(",", "~,") for s in pieces)
        raw += "," + "~~" + str(v + 5)
        fields = [""]
        esc = False
        for c in raw:
            if esc:
                fields[-1] += c
                esc = False
            elif c == "~":
                esc = True
            elif c == ",":
                fields.append("")
            else:
                fields[-1] += c
        want = [s[::-1] for s in fields if s]
        other = [s[::-1] for s in pieces + ["~" + str(v + 5)] if s]
        return emit(
            "Escaped field transformation",
            f"Parse the exact text between quotes '{raw}'. Comma separates fields. Tilde makes the next character "
            "literal and is not itself emitted. Drop empty fields, reverse each remaining field internally and return them in input order.",
            want,
            other,
            "A tilde consumes the following character as data. Parse first, then filter and reverse.",
        )
    if i == 6:
        vals = rng.sample(range(2, 11), 6)
        a, b, c, d, e, f = vals
        tokens = [a, b, "+", c, "*", d, "-", e, f, "+", "swap", "-"]
        stack = []
        for op in tokens:
            if isinstance(op, int):
                stack.append(op)
            elif op == "swap":
                stack[-2], stack[-1] = stack[-1], stack[-2]
            else:
                y, x = stack.pop(), stack.pop()
                stack.append({"+": x + y, "-": x - y, "*": x * y}[op])
        return emit(
            "Postfix with stack exchange",
            f"Interpret tokens {tokens} from left to right. Integers push. Binary operators pop y then x and push "
            "x operator y. swap exchanges the top two items. Return the final stack from bottom to top.",
            stack,
            [e + f - ((a + b) * c - d)],
            "Preserve subtraction order on each pop. The final swap reverses the operands.",
        )
    if i == 7:
        names = "ABCDEFG"
        base = rng.sample(names, len(names))
        edges = rng.sample(list(combinations(base, 2)), 8)
        pri = dict(zip(names, rng.choices(range(1, 5), k=len(names))))
        out = []
        while len(out) < len(names):
            nxt = min(
                (pri[n], n)
                for n in names
                if n not in out and all(a in out for a, b in edges if b == n)
            )
            out.append(nxt[1])
        degree = Counter(b for _, b in edges)
        pending = sorted(names, key=lambda n: pri[n])
        check = []
        while pending:
            x = next(n for n in pending if degree[n] == 0)
            pending.remove(x)
            check.append(x)
            degree.subtract(b for a, b in edges if a == x)
        return emit(
            "Priority dependency release",
            f"Process jobs with priorities {pri}. For each pair (a,b) in {edges}, complete a before b. "
            "Each step choose a ready unfinished job with smallest priority number, breaking ties alphabetically. "
            "Return execution order as job IDs.",
            out,
            check,
            "Release successors immediately after every completion, then reconsider priority among all ready jobs.",
        )

    if i == 8:
        src = rng.sample(range(101, 400), 7)
        raw = (
            [str(x) for x in src]
            + [f"00{x}" for x in rng.sample(src, 4)]
            + [str(src[0] + 600)]
        )
        rng.shuffle(raw)
        order = list(dict.fromkeys(map(int, raw)))
        check = sum((k + 1) * x for k, x in enumerate(order)) % 97
        refs = []
        for k, s in enumerate(raw):
            if all(z.lstrip("0") != s.lstrip("0") for z in raw[:k]):
                refs.append(int(s))
        residue = 0
        for k in range(len(refs)):
            residue = (residue + sum(refs[k:])) % 97
        return emit(
            "Canonical ID checksum",
            f"Received IDs {raw}. Read each as decimal ignoring leading zeroes, keeping only the first occurrence of each number. "
            "Multiply each retained ID by its new one-based position. Return the sum of products modulo 97.",
            check,
            residue,
            "Deduplicate after numeric normalization. Weight by the remaining order and reduce modulo 97.",
            "numeric",
        )
    if i == 9:
        tags = "ABCDEFGHIJ"
        cost = dict(zip(tags, rng.sample(range(2, 17), 10)))
        cap = (
            sum(sorted(cost[k] for k in tags[:5])[:2])
            + sum(sorted(cost[k] for k in tags[5:])[:2])
            + 3
        )

        def ok(s):
            return sum(cost[k] for k in s) <= cap

        legal = [s for s in combinations(tags, 4) if s[1] < "F" <= s[2] and ok(s)]
        candidates = [
            a + b
            for a, b in product(combinations(tags[:5], 2), combinations(tags[5:], 2))
            if sum(cost[k] for k in a + b) <= cap
        ]
        return emit(
            "Lexicographic quota selection",
            f"Costs {cost}. Select two IDs from A–E and two from F–J, all distinct, with total cost at most {cap}. "
            "Of all feasible sorted four-letter strings return the alphabetically earliest.",
            "".join(legal[0]),
            "".join(min(candidates)),
            "Enumerate each pair of two-item subsets and minimize the sorted ID string over feasible combinations.",
            "exact",
        )
    if i == 10:
        letters = rng.sample("ABCD", 4)
        raw = "".join(k * rng.randint(1, 5) for k in letters + letters[::-1])
        amount = 3 + v
        out = raw[amount:] + raw[:amount]
        s = "".join(str(len(list(vals))) + k for k, vals in groupby(out))
        a = []
        for j in range(len(raw)):
            k = raw[(j + amount) % len(raw)]
            if not a or a[-1][1] != k:
                a.append([0, k])
            a[-1][0] += 1
        return emit(
            "Run boundaries after rotation",
            f"Rotate '{raw}' left by {amount} positions. Run-length encode the result linearly with no merging "
            "across the ends, emitting a decimal run length followed by its letter even for length one. Return the concatenation.",
            s,
            "".join(str(n) + c for n, c in a),
            "Recompute run boundaries after rotating. Count even singleton runs.",
            "exact",
        )
    if i == 11:
        blocks = [
            (x, x + rng.randint(3, 7)) for x in sorted(rng.sample(range(2, 35), 6))
        ]
        cut = [(x, x + rng.randint(2, 4)) for x in rng.sample(range(5, 30), 3)]
        avail = set().union(*(range(a, b) for a, b in blocks))
        avail.difference_update(*(range(a, b) for a, b in cut))
        res = []
        for t in sorted(avail):
            if not res or t != res[-1][1]:
                res.append([t, t + 1])
            else:
                res[-1][1] += 1
        boundaries = sorted({x for p in blocks + cut for x in p})
        ans = []
        for x, y in pairwise(boundaries):
            if any(a <= x and y <= b for a, b in blocks) and all(
                y <= a or b <= x for a, b in cut
            ):
                if ans and ans[-1][-1] == x:
                    ans[-1][-1] = y
                else:
                    ans.append([x, y])
        return emit(
            "Calendar subtraction",
            f"Union the open windows {blocks}, then remove blackouts {cut}. "
            "Intervals are half-open [start,end). Merge touching remaining intervals, discard empty intervals "
            "and return sorted [start,end] pairs.",
            res,
            ans,
            "Partition time at every boundary. Retain only open segments outside all exclusions.",
            "matrix",
        )
    if i == 12:
        seq = rng.sample(range(2, 14), 7)
        queue = deque(enumerate(seq))
        order = []
        quantum = 2 + v % 3
        elapsed = 0
        while queue:
            job, n = queue.popleft()
            elapsed += min(n, quantum)
            if n > quantum:
                queue.append((job, n - quantum))
            else:
                order.append([job, elapsed])
        times = []
        for job, n in enumerate(seq):
            full = (n - 1) // quantum
            time = sum(
                min(m, (full + int(j <= job)) * quantum) for j, m in enumerate(seq)
            )
            times.append([job, time])
        return emit(
            "Round-robin termination order",
            f"Job IDs 0–6 enter a FIFO queue at time 0 in increasing ID order with required work {seq}. "
            f"Run the front job for up to {quantum} time units. Discard it immediately if finished, otherwise move it "
            "to the back. Switching takes no time. Return [job ID, completion time] pairs in completion order.",
            order,
            sorted(times, key=lambda x: x[1]),
            "For a job's last round, count all previously completed slices plus work by earlier jobs in that round.",
            "matrix",
        )
    if i == 13:
        turns = rng.sample(range(2, 16), 4)
        path = "".join(rng.choices("UDLR", k=19))
        dirs = "URDL"
        raw = "".join(
            dirs[(dirs.index(c) + sum(t <= j for t in turns)) % 4]
            for j, c in enumerate(path, 1)
        )
        inv = dict(zip("UDLR", "DURL"))
        out = []
        for c in raw:
            if out and out[-1] == inv[c]:
                out.pop()
            else:
                out.append(c)
        alt = path
        cw = str.maketrans("URDL", "RDLU")
        for t in turns:
            alt = alt[: t - 1] + alt[t - 1 :].translate(cw)
        while True:
            prev = alt
            for pair in ["UD", "DU", "LR", "RL"]:
                alt = alt.replace(pair, "")
            if prev == alt:
                break
        return emit(
            "Route cancellation",
            f"Start with route '{path}'. For each one-based position in {turns}, in the given order, rotate every letter from "
            "that position through the end by one step U→R→D→L→U. Only then repeatedly delete the leftmost "
            "adjacent inverse pair UD, DU, LR or RL. Do not permute moves. Return the irreducible uppercase route.",
            "".join(out),
            alt,
            "Rotate suffixes cumulatively, then keep a stack of steps, popping when an inverse arrives.",
            "exact",
        )
    mask = list("??????????")
    reference = rng.choice(["ABACABACBC", "BCACABCABA", "ACBABCBACA", "CABACBCABA"])
    for j in rng.sample(range(10), 4):
        mask[j] = reference[j]
    target = Counter(reference)

    def checksum(s):
        return sum((j + 1) * ("ABC".index(c) + 1) for j, c in enumerate(s)) % 5

    goal = checksum(reference)

    def legal(s):
        weighted = sum(sum(ord(c) - 64 for c in s[j:]) for j in range(10))
        return (
            all(u == "?" or u == w for u, w in zip(mask, s))
            and Counter(s) == target
            and all(a != b for a, b in pairwise(s))
            and weighted % 5 == goal
        )

    def solve(prefix, left):
        if len(prefix) == 10:
            return prefix if checksum(prefix) == goal else None
        for c in "ABC":
            if left[c] and mask[len(prefix)] in ("?", c) and not prefix.endswith(c):
                ans = solve(prefix + c, left - Counter(c))
                if ans:
                    return ans

    want = solve("", target)

    def fill(chars):
        it = iter(chars)
        return "".join(next(it) if c == "?" else c for c in mask)

    check = next(s for s in map(fill, product("ABC", repeat=6)) if legal(s))
    return emit(
        "Masked lexicographic reconstruction",
        f"Replace each ? in {''.join(mask)} by A, B or C. Required total character counts are {dict(target)}. "
        "Adjacent characters must differ. Assign A=1, B=2, C=3. Weight each character by its one-based "
        f"position. The weighted sum must have remainder {goal} modulo 5. Return the lexicographically smallest valid completed string.",
        want,
        check,
        "Backtrack in alphabetic order, consuming each character quota. Check the weighted residue at each complete leaf.",
        "exact",
    )


# Each source predicate and claim below is translated to a finite-world test.
# The analytical answers S/C/U are written independently. A second verifier
# finds the shortest certificates as hitting sets of excluded counterexamples.
S, C, U = "supported", "contradicted", "unknown"


def _entail(title, setup, domain, records, claims, reason, rng):
    rng.shuffle(records)
    rng.shuffle(claims)
    worlds = list(domain)
    ids = list(range(len(records)))
    masks = [{j for j, w in enumerate(worlds) if p(*w)} for _, p in records]
    sets = [
        (ix, set.intersection(*[masks[k] for k in ix]))
        for n in range(1, len(records) + 1)
        for ix in combinations(ids, n)
    ]
    allowed = sets[-1][1]
    if not allowed:
        raise ValueError("empty evidence model")
    answer = {}
    for key, (phrase, test, prior) in zip("ABCD", claims):
        true = {j for j, w in enumerate(worlds) if test(*w)}
        label = S if allowed <= true else C if allowed.isdisjoint(true) else U
        _check(prior, label)
        cite = "-"
        if label != U:
            idx = next(
                ix
                for ix, m in sets
                if (m <= true if label == S else m.isdisjoint(true))
            )
            # A valid certificate must rule out every counterexample.
            bad = {
                tuple(
                    k for k, (_, predicate) in enumerate(records) if not predicate(*w)
                )
                for w in worlds
                if bool(test(*w)) != (label == S)
            }
            if not bad:
                raise ValueError("citation would be unnecessary")
            witness = min(
                (ix for ix, _ in sets if all(set(ix).intersection(s) for s in bad)),
                key=lambda x: (len(x), x),
            )
            _check(idx, witness)
            cite = "".join(f"R{k + 1}" for k in idx)
        answer[key] = label
        answer[key + "_refs"] = cite
    prompt = (
        "Audit the following claims. Treat this background as given. "
        + setup
        + "\n"
        + "\n".join(f"R{j + 1}. {t}" for j, (t, _) in enumerate(records))
        + "\n"
        + "\n".join(f"{k}. {t}" for k, (t, _, _) in zip("ABCD", claims))
        + "\nUse all records for each verdict. A claim true in every consistent case is supported, false in every "
        "case is contradicted, otherwise unknown. Cite the fewest records sufficient to prove the verdict "
        "without the others, breaking ties by earliest sorted ID list. For unknown use a single dash."
    )
    contract = (
        "Return a JSON object. For each letter X from A to D use key X with exactly "
        "'supported', 'contradicted' or 'unknown', and key X_refs with sorted concatenated IDs like 'R1R3' or '-'."
    )
    schema = {
        "type": "object",
        "required": list(answer),
        "additionalProperties": False,
        "properties": {
            k: (
                {"enum": [S, C, U]}
                if len(k) == 1
                else {"type": "string", "pattern": r"^(?:-|R[123](?:R[123]){0,2})$"}
            )
            for k in answer
        },
    }
    return _q(
        title,
        prompt,
        answer,
        f"{reason} {len(allowed)} admissible assignments remain. "
        "Check all smaller source subsets for a counterexample before citing the first sufficient subset.",
        "evidence",
        contract=contract,
        schema=schema,
    )


def _evidence(i, v, rng):
    def task(*args):
        return _entail(*args, rng)

    if i == 0:
        n = 20 + v
        k = n - 9
        return task(
            "Attrition and unreported outcomes",
            f"A trial enrolled {n} people. Each outcome is pass or fail. At most six outcomes are unobserved.",
            (
                (m, a, b)
                for m in range(7)
                for a in range(n - m + 1)
                for b in range(m + 1)
            ),
            [
                ("At most four were unobserved.", lambda m, a, b: m <= 4),
                (f"Exactly {k} observed people passed.", lambda m, a, b: a == k),
                ("At least two were unobserved.", lambda m, a, b: m >= 2),
            ],
            [
                (
                    f"At least {k + 2} people passed overall.",
                    lambda m, a, b: a + b >= k + 2,
                    U,
                ),
                (
                    "At most five people failed overall.",
                    lambda m, a, b: n - a - b <= 5,
                    U,
                ),
                (
                    "At least five observed people failed.",
                    lambda m, a, b: n - a - m >= 5,
                    S,
                ),
                (
                    "Eight or more observed people failed.",
                    lambda m, a, b: n - a - m >= 8,
                    C,
                ),
            ],
            f"Among observed people the failure count equals 9 minus missing outcomes, so ranges from 5 to 7. "
            f"Total successes can range from {k} to {k + 4}.",
        )
    if i == 1:
        n = 12 + v
        a = n - 4
        return task(
            "Survey overlap from margins",
            f"{n} people may subscribe to podcast P, newsletter N, both or neither.",
            (
                (p, q, z)
                for p in range(n + 1)
                for q in range(n + 1)
                for z in range(max(0, p + q - n), min(p, q) + 1)
            ),
            [
                (f"{a} subscribe to P.", lambda p, q, z: p == a),
                ("Nine subscribe to N.", lambda p, q, z: q == 9),
                (
                    "At most two subscribe to neither.",
                    lambda p, q, z: n - (p + q - z) <= 2,
                ),
            ],
            [
                ("At least five subscribe to both.", lambda p, q, z: z >= 5, S),
                ("At least eight subscribe to both.", lambda p, q, z: z >= 8, C),
                ("Exactly three receive N only.", lambda p, q, z: q - z == 3, U),
                (
                    f"At least {a - 7} receive P only.",
                    lambda p, q, z: p - z >= a - 7,
                    S,
                ),
            ],
            "By inclusion and exclusion the overlap equals 5 plus the number receiving neither, so it can be 5, 6 or 7.",
        )
    if i == 2:
        t = 32 + v
        return task(
            "Calibration certificate",
            f"A monitor reads the true integer level plus an integer offset from −4 to 4. True levels are integers in [{t - 6},{t + 10}]. "
            "The same offset applies throughout.",
            (
                (x, y, b)
                for x, y, b in product(
                    range(t - 6, t + 11), range(t - 6, t + 11), range(-4, 5)
                )
            ),
            [
                (f"The first reading was {t}.", lambda x, y, b: x + b == t),
                (f"The second reading was {t + 5}.", lambda x, y, b: y + b == t + 5),
                ("The offset was nonnegative.", lambda x, y, b: b >= 0),
            ],
            [
                (
                    "The true level increased by exactly five.",
                    lambda x, y, b: y - x == 5,
                    S,
                ),
                (
                    f"The second true level reached at least {t + 6}.",
                    lambda x, y, b: y >= t + 6,
                    C,
                ),
                (
                    f"The two true levels sum to {2 * t + 1}.",
                    lambda x, y, b: y + x == 2 * t + 1,
                    U,
                ),
                (
                    f"The first true level was strictly below {t}.",
                    lambda x, y, b: x < t,
                    U,
                ),
            ],
            "The offset cancels from the difference. Its five admissible values leave the sum and first true level uncertain.",
        )
    if i == 3:
        a = 7 + v
        return task(
            "Anonymized productivity totals",
            f"Three teams X,Y,Z each completed an integer count from 0 to {a + 6}. The reports cover the same week.",
            product(range(a + 7), repeat=3),
            [
                (
                    f"X and Y together completed {2 * a}.",
                    lambda x, y, z: x + y == 2 * a,
                ),
                (
                    f"Y and Z together completed {2 * a + 3}.",
                    lambda x, y, z: y + z == 2 * a + 3,
                ),
                ("X completed at least as many as Y.", lambda x, y, z: x >= y),
            ],
            [
                ("Z exceeded X by three.", lambda x, y, z: z - x == 3, S),
                ("Y led all three teams outright.", lambda x, y, z: y > max(x, z), C),
                (
                    f"The three teams together completed {3 * a + 3}.",
                    lambda x, y, z: x + y + z == 3 * a + 3,
                    U,
                ),
                (f"Z completed at least {a + 3}.", lambda x, y, z: z >= a + 3, S),
            ],
            "Subtract the pair totals to get Z = X + 3. Also X is at least half the X+Y total. Equality and strict inequality both work.",
        )
    if i == 4:
        n = 40 + v
        # Rounding to the nearest 10 percentage points with half-up ties.
        lo = (45 * n + 99) // 100
        hi = (55 * n - 1) // 100
        return task(
            "Rounded poll and cutoff",
            f"An unweighted yes/no poll had {n} respondents. Each vote is included once. "
            "Every vote came either in the morning or in the evening.",
            ((a, b) for a in range(n + 1) for b in range(a + 1)),
            [
                (
                    "The overall yes percentage rounded to the nearest ten percentage points was 50%. Ties round upward.",
                    lambda a, b: (200 * a + 10 * n) // (20 * n) == 5,
                ),
                (
                    f"Exactly {lo - 4} yes votes came in the morning.",
                    lambda a, b: b == lo - 4,
                ),
                ("There were at most six evening yes votes.", lambda a, b: a - b <= 6),
            ],
            [
                (
                    "At least four yes votes came in the evening.",
                    lambda a, b: a - b >= 4,
                    S,
                ),
                (
                    f"There were exactly {lo + 1} yes votes overall.",
                    lambda a, b: a == lo + 1,
                    U,
                ),
                (f"At least {hi + 1} voted yes.", lambda a, b: a > hi, C),
                (
                    "Exactly six yes votes came in the evening.",
                    lambda a, b: a - b == 6,
                    U,
                ),
            ],
            f"Rounding imposes 45% inclusive and 55% exclusive, giving {lo} to {hi} yes votes before the evening restriction.",
        )
    if i == 5:
        t = 8 + v
        return task(
            "Incident timing under clock uncertainty",
            f"Three events A, B and C occurred on integer minutes between 0 and {t + 14}, inclusive.",
            product(range(t + 15), repeat=3),
            [
                (
                    f"A occurred between {t} and {t + 2} inclusive.",
                    lambda a, b, c: t <= a <= t + 2,
                ),
                (
                    "B followed A by either 3 or 5 minutes.",
                    lambda a, b, c: b - a in (3, 5),
                ),
                (
                    "C followed B by 2–4 minutes inclusive.",
                    lambda a, b, c: 2 <= c - b <= 4,
                ),
            ],
            [
                (
                    f"C occurred by minute {t + 11} inclusive.",
                    lambda a, b, c: c <= t + 11,
                    S,
                ),
                (
                    "The A-to-C delay was exactly seven minutes.",
                    lambda a, b, c: c - a == 7,
                    U,
                ),
                (
                    f"B occurred strictly after minute {t + 7}.",
                    lambda a, b, c: b > t + 7,
                    C,
                ),
                (
                    "The A-to-C delay was less than five minutes.",
                    lambda a, b, c: c - a < 5,
                    C,
                ),
            ],
            "Combine the lag intervals to give a 5–9 minute total, with B no later than the maximum A time plus five.",
        )
    if i == 6:
        margin = 5 + v
        k = 2 + v % 4
        return task(
            "Ballot audit with uncertain allocation",
            "Two candidates X and Y hold all ballots. Initial X minus Y margin is an integer from −20 to 20. "
            "After the initial count, between zero and ten ballots are removed as invalid. No other changes occur.",
            (
                (m, n, x)
                for m in range(-20, 21)
                for n in range(11)
                for x in range(n + 1)
            ),
            [
                (f"Initial X lead was {margin}.", lambda m, n, x: m == margin),
                (f"Exactly {k + 2} ballots were removed.", lambda m, n, x: n == k + 2),
                (f"At least {k} removed ballots were for X.", lambda m, n, x: x >= k),
            ],
            [
                (
                    f"The new X-minus-Y margin equals {margin - k}.",
                    lambda m, n, x: m + n - 2 * x == margin - k,
                    U,
                ),
                (
                    f"The new margin exceeds {margin - k + 2}.",
                    lambda m, n, x: m + n - 2 * x > margin - k + 2,
                    C,
                ),
                (
                    f"The new margin is at least {margin - k - 2}.",
                    lambda m, n, x: m + n - 2 * x >= margin - k - 2,
                    S,
                ),
                (
                    f"The new margin is {margin - k + 1}.",
                    lambda m, n, x: m + n - 2 * x == margin - k + 1,
                    C,
                ),
            ],
            "Each X removal reduces the margin and each Y removal increases it. The three possible margins differ by two.",
        )
    if i == 7:
        names = rng.sample(["Ira", "Kian", "Mia", "Ola", "Ravi", "Tara", "Zara"], 5)
        a, b, c, d, e = names
        return task(
            "Attribution from anonymous review order",
            f"Five reviews numbered 1–5 are by {', '.join(names)} in unknown order. Each wrote exactly one.",
            permutations(range(1, 6)),
            [
                (
                    f"{b} wrote the review immediately after {a}'s.",
                    lambda x, y, z, h, k: y == x + 1,
                ),
                (
                    f"{c} wrote a lower-numbered review than {a}.",
                    lambda x, y, z, h, k: z < x,
                ),
                (f"{d} wrote review 5.", lambda x, y, z, h, k: h == 5),
            ],
            [
                (f"{b} wrote review 2.", lambda x, y, z, h, k: y == 2, C),
                (f"{a} wrote review 3.", lambda x, y, z, h, k: x == 3, U),
                (f"{c}'s review number is below 3.", lambda x, y, z, h, k: z < 3, S),
                (f"{e} wrote review 1.", lambda x, y, z, h, k: k == 1, U),
            ],
            f"{a} and {b} form a consecutive block after {c}. With review 5 occupied the block starts at 2 or 3.",
        )

    if i == 8:
        w = v + 4
        return task(
            "Telemetry with competing explanations",
            f"Three independent switches X,Y,Z can each be off or on. X adds {w} units of load, Y adds {w + 3}, Z adds 2. "
            "Total load equals the sum of contributions of active switches. There are no other sources.",
            product([0, 1], repeat=3),
            [
                ("At least one of X and Y is on.", lambda x, y, z: x + y >= 1),
                ("Exactly one of Y and Z is on.", lambda x, y, z: y + z == 1),
                ("X and Y are not both on.", lambda x, y, z: x + y < 2),
            ],
            [
                (
                    f"Load is at least {w + 2}.",
                    lambda x, y, z: w * x + (w + 3) * y + 2 * z >= w + 2,
                    S,
                ),
                (
                    f"Load is exactly {w + 2}.",
                    lambda x, y, z: w * x + (w + 3) * y + 2 * z == w + 2,
                    U,
                ),
                ("Exactly one of X and Z is on.", lambda x, y, z: x != z, C),
                ("Two switches are active.", lambda x, y, z: x + y + z == 2, U),
            ],
            "If Y is active it acts alone. Otherwise both X and Z are active. Their loads differ by one unit.",
        )
    if i == 9:
        k = v + 4
        return task(
            "Potential outcomes without exchangeability",
            f"Two equally sized groups of {k} sites each were observed. Group P adopted a policy, Q did not. "
            "Each site has a fixed binary success under each policy state. The observed state reveals just that outcome. "
            "There is no interference or assumption on selection. A population gain counts total successes under universal "
            "adoption minus total successes under universal nonadoption.",
            product(range(k + 1), repeat=4),
            [
                (f"Group P observed {k - 1} successes.", lambda a, b, c, d: a == k - 1),
                ("Group Q observed one success.", lambda a, b, c, d: b == 1),
                (
                    "At most two P sites would succeed without adoption.",
                    lambda a, b, c, d: c <= 2,
                ),
            ],
            [
                (
                    f"Population gain is at least {k - 4}.",
                    lambda a, b, c, d: a + d - b - c >= k - 4,
                    S,
                ),
                (
                    f"Population gain equals {k - 2}.",
                    lambda a, b, c, d: a + d - b - c == k - 2,
                    U,
                ),
                (
                    "Without adoption more than three P sites would succeed.",
                    lambda a, b, c, d: c > 3,
                    C,
                ),
                (
                    "More Q sites would succeed with adoption than without it.",
                    lambda a, b, c, d: d > b,
                    U,
                ),
            ],
            "Let the unobserved Q success count under adoption vary freely and the missing P count range from zero to two. "
            "Subtract the two all-site totals. Observed differences alone cannot fix the gain.",
        )
    if i == 10:
        n = 17 + v
        a = 2 + v % 3
        return task(
            "Archive attribution under a checksum collision",
            f"A catalog contains folders numbered 1 through {n}. An item belongs to exactly one folder. "
            "The published checksums are remainders of its folder number upon division.",
            ((h,) for h in range(1, n + 1)),
            [
                (f"The remainder modulo 3 is {a % 3}.", lambda h: h % 3 == a % 3),
                (f"The remainder modulo 4 is {a % 4}.", lambda h: h % 4 == a % 4),
                (
                    f"The item belongs to a folder numbered at most {a + 15}.",
                    lambda h: h <= a + 15,
                ),
            ],
            [
                (f"Folder {a + 12} contains the item.", lambda h: h == a + 12, U),
                (
                    f"The folder number is congruent to {a} modulo 6.",
                    lambda h: h % 6 == a % 6,
                    S,
                ),
                (f"The folder number is {a + 4}.", lambda h: h == a + 4, C),
                (
                    f"The folder is either {a} or {a + 12}.",
                    lambda h: h in (a, a + 12),
                    S,
                ),
            ],
            "Combine the two residues modulo 12 and intersect the arithmetic progression with the catalog limits. "
            "A collision permits two folder numbers.",
        )
    if i == 11:
        a = 9 + v
        b = 7 + v % 3
        return task(
            "Meta-analysis with overlapping panels",
            f"Report P enrolled {a} distinct people. Report Q enrolled {b} distinct people. Participants can appear in both. "
            "Outcomes are binary and identical for any shared participant. No other people count toward the pooled sample.",
            (
                (p, q, h, r)
                for p in range(a + 1)
                for q in range(b + 1)
                for h in range(min(p, q) + 1)
                for r in range(min(a - p, b - q) + 1)
            ),
            [
                (f"P counted {a - 3} successes.", lambda p, q, h, r: p == a - 3),
                (f"Q counted {b - 2} successes.", lambda p, q, h, r: q == b - 2),
                (
                    "Exactly four participants were in both reports.",
                    lambda p, q, h, r: h + r == 4,
                ),
            ],
            [
                (
                    f"Exactly {a + b - 4} distinct people participated.",
                    lambda p, q, h, r: a + b - h - r == a + b - 4,
                    S,
                ),
                (
                    "Fewer than two of the shared participants succeeded.",
                    lambda p, q, h, r: h < 2,
                    C,
                ),
                (
                    f"There are {a + b - 8} distinct successes.",
                    lambda p, q, h, r: p + q - h == a + b - 8,
                    U,
                ),
                ("Every shared participant succeeded.", lambda p, q, h, r: h == 4, U),
            ],
            "At most two shared failures are possible. The overlap includes two to four successes. Subtract these only once.",
        )
    if i == 12:
        a = 12 + v
        b = 7 + v % 4
        return task(
            "Unexplained warehouse discrepancy",
            f"A warehouse opens with {a} items. Receipts, shipments and breakages during the day are each integers from "
            "0 through 12. Closing stock equals opening stock plus receipts minus shipments minus breakages and cannot be negative.",
            (
                (r, s, d)
                for r, s, d in product(range(13), repeat=3)
                if a + r - s - d >= 0
            ),
            [
                (f"Closing stock was {a - 3}.", lambda r, s, d: r - s - d == -3),
                (f"Exactly {b} items were shipped.", lambda r, s, d: s == b),
                ("No more than two items broke.", lambda r, s, d: d <= 2),
            ],
            [
                (
                    f"Exactly {b - 2} items were received.",
                    lambda r, s, d: r == b - 2,
                    U,
                ),
                (
                    f"At least {b - 3} items were received.",
                    lambda r, s, d: r >= b - 3,
                    S,
                ),
                ("Receipts equaled shipments.", lambda r, s, d: r == s, C),
                (
                    "The decline in net stock occurred with no breakage.",
                    lambda r, s, d: d == 0 and r - s - d < 0,
                    U,
                ),
            ],
            "Rearrange the conservation equation. Receipts equal shipments minus three plus breakages. "
            "The loss cannot be assigned to one cause uniquely.",
        )
    if i == 13:
        a = 10 + v
        return task(
            "Quantile disclosure with missing measurements",
            f"Five integer measurements are {a - 5}, {a}, {a + 6}, X and Y. Both missing readings are between "
            f"{a - 6} and {a + 6} inclusive. Median means the third smallest reading, counting ties.",
            product(range(a - 6, a + 7), repeat=2),
            [
                (f"X is greater than {a}.", lambda x, y: x > a),
                (f"Y is no greater than {a + 2}.", lambda x, y: y <= a + 2),
                (f"X plus Y equals {2 * a + 3}.", lambda x, y: x + y == 2 * a + 3),
            ],
            [
                (
                    f"The sample median exceeds {a + 1}.",
                    lambda x, y: median([a - 5, a, a + 6, x, y]) > a + 1,
                    C,
                ),
                (
                    f"The median equals {a}.",
                    lambda x, y: median([a - 5, a, a + 6, x, y]) == a,
                    U,
                ),
                (
                    f"The arithmetic mean is {a + 0.8}.",
                    lambda x, y: x + y + 3 * a + 1 == 5 * a + 4,
                    S,
                ),
                (f"Both missing values exceed {a}.", lambda x, y: x > a and y > a, U),
            ],
            "The sum fixes the mean. For the median to exceed the known middle value, both missing readings must exceed it. "
            "The smaller can then exceed it by only one.",
        )
    n = 5 + v
    return task(
        "Eligibility from redacted credentials",
        f"A grant is awarded exactly when an applicant has at least {n} effective credits and either a review pass or a waiver. "
        f"Core and elective counts are integers from 0 to {n + 5}. Effective credits count each core credit and one per "
        "complete pair of electives. Review pass and waiver are separate yes/no fields.",
        product(range(n + 6), range(n + 6), [0, 1], [0, 1]),
        [
            (
                "The applicant did not receive the grant.",
                lambda x, y, p, w: not (x + y // 2 >= n and (p or w)),
            ),
            (
                f"The applicant earned {n + 2} core and elective credits combined.",
                lambda x, y, p, w: x + y == n + 2,
            ),
            (
                "The applicant earned two to four elective credits inclusive.",
                lambda x, y, p, w: 2 <= y <= 4,
            ),
        ],
        [
            ("The review pass field is no.", lambda x, y, p, w: p == 0, S),
            ("A waiver was issued.", lambda x, y, p, w: w == 1, C),
            (
                f"The applicant earned exactly {n + 1} effective credits.",
                lambda x, y, p, w: x + y // 2 == n + 1,
                U,
            ),
            (
                f"The applicant earned {n - 2}, {n - 1} or {n} core credits.",
                lambda x, y, p, w: n - 2 <= x <= n,
                S,
            ),
        ],
        "Replacing two to four core credits with electives reduces effective credit by one or two. "
        "The threshold is met, so a denial rules out both authorizations. The exact split remains unknown.",
    )


def generate(cat: str, i: int, v: int) -> dict:
    """Produce the requested validated instance without global RNG state."""
    if cat not in {"data", "instructions", "evidence"} or not (
        0 <= i < (20 if cat == "data" else 15) and 0 <= v <= 10
    ):
        raise ValueError("unknown category, index or variant")
    offset, fn = {
        "data": (0, _data),
        "instructions": (50000, _instructions),
        "evidence": (90000, _evidence),
    }[cat]
    return fn(i, v, Random(offset + 1000 * i + v))


def validate():
    keys = set()
    for category, n in (("data", 20), ("instructions", 15), ("evidence", 15)):
        for i in range(n):
            for v in range(11):
                q = generate(category, i, v)
                tag = q["prompt"], q.get("image")
                if (
                    tag in keys
                    or not q["contract"]
                    or q["expected"] in (None, {}, [], "")
                ):
                    raise ValueError(f"Invalid instance {category} {i} {v}")
                keys.add(tag)
    return len(keys)
