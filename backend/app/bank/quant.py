"""Quantitative bank. Each family includes a reference method and a distinct
cross-check or certificate. These computations never consume provider input.
"""

from collections import Counter
from collections.abc import Callable
from fractions import Fraction as F
from itertools import combinations, permutations, product
from math import (
    comb,
    cos,
    exp,
    factorial,
    gcd,
    isclose,
    isfinite,
    log,
    log2,
    log10,
    pi,
    prod,
    sin,
    sqrt,
)
from statistics import variance


def generate(cat: str, i: int, v: int) -> dict:
    if cat not in _BANK or not 0 <= i < len(_BANK[cat]) or not 0 <= v <= 10:
        raise ValueError("Unknown quantitative task or version")
    return _BANK[cat][i](v)


def _check(a, b):
    valid = (
        isclose(a, b, rel_tol=1e-9, abs_tol=1e-11)
        if (isinstance(a, float) or isinstance(b, float))
        else a == b
    )
    if not valid:
        raise ArithmeticError(f"Reference check failed: {a!r} != {b!r}")


def task(title, prompt, value, reference, *, method="numeric", unit=None):
    out = {"title": title, "prompt": prompt, "method": method, "solver": reference}
    if method == "numeric":
        if not isfinite(value):
            raise ArithmeticError("Nonfinite reference")
        if isinstance(value, F):
            value = value.numerator if value.denominator == 1 else str(value)
        if isinstance(value, int) and not unit:
            out.update(contract="Give the exact integer.", atol=0, rtol=0)
        else:
            units = f" in {unit}" if unit else ""
            out.update(
                contract=f"Give one number{units} as a fraction or a decimal with at least 6 significant digits.",
                atol=1e-14,
                rtol=5e-6,
            )
            if unit:
                out["unit"] = unit
    else:
        out["contract"] = {
            "set": "Give the unordered set of integers as a JSON array.",
            "symbolic": "Give a polynomial in x. Write multiplication explicitly.",
        }[method]
    out["expected"] = value
    return out


def congruences(v):
    a, b, d = 3 + v, 11 + 2 * v, 83 + 9 * v
    r = d % (2 * a)
    # b=2a+5. Use the next odd modulus if a is a multiple of five.
    while gcd(2 * a, b) != 1:
        b += 2
    s = d % b
    lo = 1000 + 37 * v
    m = 2 * a * b
    h = r + 2 * a * ((s - r) * pow(2 * a, -1, b) % b)
    z = lo + (h - lo) % m
    _check(z, next(t for t in range(lo, lo + m) if t % (2 * a) == r and t % b == s))
    return task(
        "Synchronizing two cycles",
        f"Find the smallest integer t ≥ {lo} for which t ≡ {r} (mod {2 * a}) and t ≡ {s} (mod {b}).",
        z,
        "Substitute the first progression into the second, use a modular inverse, then lift by a whole period.",
    )


def detour(v):
    x, y, a, b = 8 + v, 7 + v // 2, 3 + v // 3, 3

    def f(i, j):
        return comb(i + j, i)

    h = (
        f(x, y)
        - f(a, b) * f(x - a, y - b)
        - f(a + 2, b + 1) * f(x - a - 2, y - b - 1)
        + f(a, b) * 3 * f(x - a - 2, y - b - 1)
    )
    dp = {(0, 0): 1}
    for i, j in product(range(x + 1), range(y + 1)):
        if (i, j) != (0, 0):
            dp[i, j] = (
                0
                if (i, j) in [(a, b), (a + 2, b + 1)]
                else dp.get((i - 1, j), 0) + dp.get((i, j - 1), 0)
            )
    _check(h, dp[x, y])
    return task(
        "Overlapping path exclusions",
        f"Count lattice paths from (0,0) to ({x},{y}) using unit steps east or north. Neither ({a},{b}) nor ({a + 2},{b + 1}) may be visited.",
        h,
        "Subtract paths through each blocked vertex and restore those passing through both in order.",
    )


def capped(v):
    n, c = 13 + v, 6 + v // 3
    z = sum(
        (-1) ** j * comb(5, j) * comb(n - j * (c + 1) + 4, 4)
        for j in range(n // (c + 1) + 1)
    )
    _check(z, sum(0 <= n - sum(p) <= c for p in product(range(c + 1), repeat=4)))
    return task(
        "Capped allocations",
        f"How many ordered 5-tuples of integers between 2 and {c + 2} inclusive have sum {n + 10}?",
        z,
        "Subtract two per coordinate and apply inclusion–exclusion to the five upper bounds.",
    )


def primitive(v):
    n = 2 ** (2 + v % 3) * 3 ** (1 + v // 3) * (5, 7, 11)[v % 3]
    z = n
    for p in (2, 3, (5, 7, 11)[v % 3]):
        z = z // p * (p - 1)
    _check(z // 2, sum(gcd(i, n) == 1 for i in range(1, n // 2)))
    return task(
        "Reduced fractions on a half interval",
        f"Count positive integers k such that k/{n} is strictly less than 1/2 and is already in lowest terms.",
        z // 2,
        "Factor the denominator, compute its totient, then pair complementary coprime residues.",
    )


def recurrence(v):
    n, a, b = 14 + v, 2 + v % 3, 5 + v
    x, y = b, a * (b + 1)
    for k in range(2, n + 1):
        x, y = y, 2 * a * y - a * a * x + a**k
    z = a**n * (b + n * (n + 1) // 2)
    _check(y, z)
    return task(
        "Forced repeated-root recurrence",
        f"Let u(0)={b}, u(1)={a * (b + 1)}, u(k)={2 * a}u(k−1)−{a * a}u(k−2)+{a}^k for k≥2. Compute u({n}) modulo 1000003 as a nonnegative residue.",
        z % 1000003,
        f"Divide by {a}^k. The scaled sequence has constant second difference one. Reconstruct and reduce.",
    )


def interpolate(v):
    xs = [-3, -1, 1, 2, 4]

    def f(t):
        return (2 + v % 3) * t**4 - (v + 4) * t**3 + 7 * t**2 + t - v

    n = 6 + v
    z = sum(f(t) * prod(F(n - r, t - r) for r in xs if r != t) for t in xs)
    _check(z, f(n))
    return task(
        "Polynomial reconstruction",
        f"A polynomial p of degree at most four takes the values {[(x, f(x)) for x in xs]} as (x,p(x)). Determine p({n}).",
        z,
        "Use the five Lagrange basis polynomials. Distinct nodes guarantee uniqueness.",
    )


def vandermonde(v):
    xs = [-4, -1, 2, 4, 6 + v]
    z = prod(b - a for a, b in combinations(xs, 2))
    d = sum(
        (-1) ** sum(a > b for a, b in combinations(p, 2))
        * prod((x - j) ** j for x, j in zip(xs, p, strict=True))
        for p in permutations(range(5))
    )
    _check(z, d)
    return task(
        "Shifted polynomial basis determinant",
        f"Square matrix A has one row per value t in {xs}, in that order. Its columns j=0 to 4 are (t−j)^j, with column zero all ones. Find det(A).",
        z,
        "The shift preserves the leading coefficient in every degree. Reduce columns to a Vandermonde basis.",
    )


def beta_integral(v):
    a, b = 3 + v, 4 + v % 4
    z = F(factorial(a) * factorial(b), factorial(a + b + 1))
    _check(z, sum((-1) ** j * F(comb(b, j), a + j + 1) for j in range(b + 1)))
    return task(
        "Beta integral after substitution",
        f"Evaluate the definite integral of 2·x^{2 * a + 1}·(1−x²)^{b} from x=0 to 1.",
        z,
        "Set t=x² and integrate by parts repeatedly to reduce the beta integral to a factorial ratio.",
    )


def polygon(v):
    a, b, c = 7 + v, 6 + v % 4, 3 + v % 2
    pts = [(0, 0), (a, 0), (a, b), (0, c)]
    z = (a * (b + c) - a - b - c - gcd(a, b - c)) // 2 + 1
    _check(z, sum(a * (y - c) < x * (b - c) for x in range(1, a) for y in range(1, b)))
    return task(
        "Interior lattice count",
        f"The polygon with consecutive vertices {pts} includes its boundary. How many integer lattice points lie strictly in its interior?",
        z,
        "Use the trapezoid area and count edge lattice intervals by gcd, then apply Pick’s theorem.",
    )


def complex_powers(v):
    n = 11 + v
    z = sum((-1) ** (i // 2) * comb(n, i) * 2 ** (n - i) for i in range(0, n + 1, 2))
    _check(z, int(((2 - 1j) ** n).real))
    return task(
        "Real part of a complex power",
        f"For imaginary unit i, find the real part of ((3+i)/(1−i))^{n} multiplied by (−i)^{n}. The multiplier is applied to the complex power before taking the real part.",
        z,
        "Rationalize the denominator, combine the phase factor and expand the even powers of i.",
    )


def gcd_sum(v):
    n = 48 + 12 * v
    z = sum(
        d * sum(gcd(k, n // d) == 1 for k in range(1, n // d + 1))
        for d in range(1, n + 1)
        if n % d == 0
    )
    _check(z, sum(gcd(k, n) for k in range(1, n + 1)))
    return task(
        "Divisor partition",
        f"Evaluate the sum over integers k=1 through {n} of gcd(k,{n}).",
        z,
        "Group terms by their gcd d. Each group has size φ(n/d).",
    )


def coin(v):
    n = 135 + 13 * v
    dp = [1] + [0] * n
    for k in [4, 7, 13]:
        for i in range(k, n + 1):
            dp[i] += dp[i - k]
    z = sum(
        4 * x + 7 * y <= n and (n - 4 * x - 7 * y) % 13 == 0
        for x in range(n // 4 + 1)
        for y in range(n // 7 + 1)
    )
    _check(dp[n], z)
    return task(
        "Restricted generating function",
        f"Find the coefficient of x^{n} in 1/((1−x^4)(1−x^7)(1−x^13)), expanded about x=0.",
        z,
        "Expand three geometric series. Count the nonnegative solutions by testing residual divisibility.",
    )


def integral_polynomial(v):
    a, b = v + 2, 3 + v % 4
    z = f"x**3+{a}*x**2-{b}*x+{a + b}"
    # A two-point Gauss rule integrates a cubic exactly. Five distinct
    # limits and the degree bound pin down the antiderivative uniquely.
    for h in (-2, -1, 1, 2, 3):
        area = (
            h
            / 2
            * sum(
                t**3 + a * t * t - b * t + a + b
                for t in (1 + h * (1 - 1 / sqrt(3)) / 2, 1 + h * (1 + 1 / sqrt(3)) / 2)
            )
        )
        _check(
            area,
            h**4 / 4
            + (a + 3) * h**3 / 3
            + (3 + 2 * a - b) * h * h / 2
            + (1 + 2 * a) * h,
        )
    return task(
        "Recover a polynomial from an integral",
        f"For every real x, the integral of f(t) dt from 1 to 1+x equals x^4/4 + {a + 3}x^3/3 + {3 + 2 * a - b}x²/2 + {1 + 2 * a}x. Find the continuous integrand f(x).",
        z,
        "Use the fundamental theorem of calculus to recover f(1+x), then shift the variable back by one.",
        method="symbolic",
    )


def excluded_root(v):
    a, b, c = v + 4, -2 - v, 2
    A = -(a + b + c)
    B = a * b + a * c + b * c
    C = -a * b * c
    roots = [
        t
        for t in range(-abs(C), abs(C) + 1)
        if t != a and (t**3 + A * t * t + B * t + C) == 0
    ]
    _check(roots, [b, c])
    return task(
        "Removable singularity",
        f"Find all real zeros of (x³ {A:+d}x² {B:+d}x {C:+d})/(x−{a}) on its original domain.",
        roots,
        "Factor the numerator into three linear factors and exclude the denominator zero.",
        method="set",
    )


def constrained(v):
    a, b, c, k = 2 + v % 3, 3 + v % 5, 4 + v % 7, 12 + v
    z = F(k * k, 1) / (F(1, a) + F(4, b) + F(9, c))
    x, y, w = z / (k * a), 2 * z / (k * b), 3 * z / (k * c)
    _check(x + 2 * y + 3 * w, k)
    _check(a * x * x + b * y * y + c * w * w, z)
    return task(
        "Quadratic form on a plane",
        f"For real x,y,z with x+2y+3z={k}, find the minimum of {a}x²+{b}y²+{c}z².",
        z,
        "Apply weighted Cauchy–Schwarz. The proportional equality case satisfies the plane equation.",
    )


def alternating(v):
    n = 16 + v
    S = F(0)
    for k in range(1, n + 1):
        S += (-1) ** (k - 1) * F(comb(n, k), k)
    z = sum(F(1, k) for k in range(1, n + 1))
    _check(z, S)
    return task(
        "Alternating binomial sum",
        f"Compute the sum for k=1 through {n} of (−1)^(k−1)·binom({n},k)/k.",
        z,
        "Integrate [1−(1−x)^n]/x on [0,1] and substitute y=1−x to obtain a harmonic sum.",
    )


def modular(v):
    a, n, p = 3 + v, 101 + 17 * v, 1009
    z = (pow(a, n + 1, p) - 1) * pow(a - 1, -1, p) % p
    _check(z, sum(a**i for i in range(n + 1)) % p)
    return task(
        "Finite-field geometric sum",
        f"Compute the least nonnegative residue of the sum of {a}^k from k=0 through {n} modulo {p}.",
        z,
        "Use binary exponentiation and multiply the geometric-series numerator by the modular inverse of the denominator.",
    )


def nonadjacent(v):
    n, k = 14 + v, 4 + v % 3
    z = comb(n - k + 1, k) - comb(n - k - 1, k - 2)
    rows = {(0, 0, 0): 1}
    for i in range(n):
        nxt = Counter()
        for (first, prev, num), cnt in rows.items():
            nxt[first, 0, num] += cnt
            if not prev and num < k and not (i == n - 1 and first):
                nxt[int(i == 0 or first), 1, num + 1] += cnt
        rows = nxt
    _check(z, sum(val for (a, b, t), val in rows.items() if t == k))
    return task(
        "Circular separation",
        f"Choose {k} seats from a circle of {n} distinct labeled seats. Count choices with no adjacent chosen seats, including across the wraparound.",
        z,
        "Count separated seats on a line and subtract cases using both endpoints.",
    )


def roots_filter(v):
    n = 18 + v
    z = sum(comb(n, i) for i in range(0, n + 1, 3))
    _check(z, round((2**n + 2 * cos(pi * n / 3)) / 3))
    return task(
        "Subset size modulo three",
        f"A set contains {n} distinct items. Count subsets whose size is divisible by 3, including the empty subset.",
        z,
        "Sum every third binomial coefficient and cross-check using a cube-root-of-unity filter.",
    )


def series(v):
    n = 5 + v
    z = F(n * n + 4 * n + 6, 2**n)
    _check(float(z), sum(t * t / 2**t for t in range(n + 1, 128)))
    return task(
        "Infinite weighted tail",
        f"Evaluate the infinite sum of k²/2^k starting at k={n + 1}.",
        z,
        "Shift the index and apply the first two derivatives of the geometric series.",
    )


def inradius(v):
    a, b, c = 3 + v, 4 + v % 3, 5 + v % 5
    x, y, z = a + b, b + c, c + a
    s = a + b + c
    r2 = F(a * b * c, s)
    projection = F(x * x + z * z - y * y, 2 * x)
    _check(F(x * x, 4 * s * s) * (z * z - projection**2), r2)
    return task(
        "Incircle area ratio",
        f"A triangle has sides {x}, {y}, {z}. What fraction of its area is occupied by its incircle? Use the exact constant π before rounding.",
        pi * sqrt(float(r2)) / s,
        "Heron’s formula gives the inradius after dividing by the semiperimeter. Divide the circle area by the triangle area.",
    )


def determinant(v):
    n = 8 + v
    a, b = 1, 4
    for _i in range(2, n + 1):
        a, b = b, 4 * b - 3 * a
    z = (3 ** (n + 1) - 1) // 2
    _check(z, b)
    return task(
        "Tridiagonal determinant",
        f"An {n} by {n} matrix has 4 on the diagonal, 1 on the superdiagonal, 3 on the subdiagonal, zero elsewhere. Find its determinant.",
        z,
        "Expand along the first row and solve the resulting second-order recurrence with initial values one and four.",
    )


def last_nonzero(v):
    n = 72 + 9 * v
    t = factorial(n)
    while t % 10 == 0:
        t //= 10
    z = 1
    f = 0
    for i in range(1, n + 1):
        while i % 5 == 0:
            i //= 5
            f -= 1
        while i % 2 == 0:
            i //= 2
            f += 1
        z = z * i % 1000
    z = z * pow(2, f, 1000) % 1000
    _check(z, t % 1000)
    return task(
        "Factorial residue after cancellation",
        f"Remove all trailing decimal zeros from {n} factorial. Give the remaining integer modulo 1000 as a nonnegative residue.",
        z,
        "Strip all factors of 2 and 5, keep the residual product modulo 1000 and restore unmatched twos.",
    )


def mobius(v):
    n = 12 + v
    a, b, c, d = 1, 0, 0, 1
    for _ in range(n):
        a, b, c, d = 2 * a + c, 2 * b + d, a + c, b + d
    z = F(a + 2 * b, c + 2 * d)
    h = F(1, 2)
    for _ in range(n):
        h = (2 * h + 1) / (h + 1)
    _check(z, h)
    return task(
        "Iterated fractional transform",
        f"Set r₀=1/2 and rₖ₊₁=(2rₖ+1)/(rₖ+1). Write r_{n} in lowest terms p/q with q>0. Compute (p+q) mod 10007 as a nonnegative residue.",
        (z.numerator + z.denominator) % 10007,
        "Iterate the two-by-two transform on numerator and denominator, reduce by gcd, then take the residue.",
    )


def divisor_pairs(v):
    a, b, c = 2 + v % 4, 3 + v // 4, 1 + v // 2
    n = 2**a * 3**b * 5**c
    z = ((2 * a + 1) * (2 * b + 1) * (2 * c + 1) - 1) // 2
    _check(
        z,
        sum(
            2**i * 3**j * 5**k < n
            for i, j, k in product(range(2 * a + 1), range(2 * b + 1), range(2 * c + 1))
        ),
    )
    return task(
        "Reciprocal Diophantine equation",
        f"Count pairs of positive integers (x,y) satisfying x<y and 1/x+1/y=1/{n}.",
        z,
        "Rewrite as (x−n)(y−n)=n². Count divisor pairs excluding the square-root pair.",
    )


def floor_sum(v):
    a, m, b = 17 + v, 31, 8 + v
    z = (a - 1) * (m - 1) // 2 + b
    _check(z, sum((a * i + b) // m for i in range(1, m)))
    return task(
        "Floor sum over a complete residue system",
        f"Evaluate the sum for k=1 to {m - 1} of floor(({a}k+{b})/{m}).",
        z,
        "Include k=0, whose floor is zero. The affine numerator permutes the full residue system modulo the prime. Subtract the residues before dividing.",
    )


def reflection(v):
    k = 5 + v

    def f(x, y):
        return 2 * x - y + k

    x, y = 3, -4
    t = F(f(x, y), 5)
    a, b = x - 4 * t, y + 2 * t
    _check(f((x + a) / 2, (y + b) / 2), 0)
    _check((a - x) + 2 * (b - y), 0)
    return task(
        "Reflection across an oblique line",
        f"Reflect (3,−4) in the line 2x−y+{k}=0. Compute the squared distance from the reflected point to (−2,1).",
        (a + 2) ** 2 + (b - 1) ** 2,
        "Move twice the signed perpendicular displacement toward the line. Verify its midpoint and perpendicularity before computing distance.",
    )


def inverse_coefficient(v):
    k = 2 + v
    z = 14 * k**4
    # y=x+k*y² implies the reciprocal series y-k*y² has no higher terms.
    series = [0, 1]
    for n in range(2, 6):
        series.append(k * sum(series[i] * series[n - i] for i in range(1, n)))
    _check(series[5], z)
    return task(
        "Inverse power series",
        f"The analytic function f satisfies f(0)=0 and f(x)−{k}f(x)²=x near zero. Find the coefficient of x^5 in f(x).",
        series[5],
        "Equate coefficients in the implicit equation. The fifth coefficient is the fourth Catalan number times the fourth power of the multiplier.",
    )


def traces(v):
    a, b, c = 1 + v, -2, 3
    s = a + b + c
    t = a * b + b * c + c * a
    u = a * b * c
    x, y, z = 3, s, s * s - 2 * t
    for _ in range(3, 9):
        x, y, z = y, z, s * z - t * y + u * x
    _check(z, a**8 + b**8 + c**8)
    return task(
        "High power sums from a cubic",
        f"The roots of p(t)=t³ {(-s):+d}t² {t:+d}t {(-u):+d} are counted with multiplicity. Find the sum of their eighth powers.",
        z,
        "Use the elementary symmetric coefficients for the first two sums and then apply the cubic recurrence to each root.",
    )


def partitions(v):
    n = 22 + v
    dp = [1] + [0] * n
    check = [1] + [0] * n
    for j in range(1, n + 1):
        for t in range(n, j - 1, -1):
            dp[t] += dp[t - j]
        if j % 2:
            for t in range(j, n + 1):
                check[t] += check[t - j]
    _check(dp[n], check[n])
    return task(
        "Distinct partitions",
        f"In how many ways can {n} be written as a sum of distinct positive integers if order is ignored? A single term is allowed.",
        dp[n],
        "Multiply the truncated generating functions (1+x^j) via descending updates. Confirm using Euler’s odd-parts identity.",
    )


def noisy_inspection(v):
    weights = [25 + v, 45 - v, 30]
    defects = [3, 6 + v, 12]
    detect, false_alarm = 88 + v, 4
    # A tabulation of cohorts, separate from the pooled prevalence calculation.
    positives = []
    for w, d in zip(weights, defects, strict=True):
        positives.extend((w * d * detect, w * (100 - d) * false_alarm))
    prevalence = sum(
        F(w, 100) * F(d, 100) for w, d in zip(weights, defects, strict=True)
    )
    z = (
        F(weights[1] * defects[1], 10000)
        * detect
        / (prevalence * detect + (1 - prevalence) * false_alarm)
    )
    _check(z, F(positives[2], sum(positives)))
    return task(
        "Attribution after a noisy inspection",
        f"Plants A, B and C supply {weights[0]}%, {weights[1]}% and {weights[2]}% of all parts respectively. Defect rates in the same order are {defects[0]}%, {defects[1]}% and {defects[2]}%. The inspection flags {detect}% of defective parts and {false_alarm}% of good parts regardless of plant. A random part is flagged. What is the probability it is both defective and from B?",
        z,
        "Normalize the mass of flagged defective B parts by the combined true and false positives of the three plants.",
    )


def urn(v):
    r, b = 6 + v, 5 + v % 3
    # Number of blue balls before the third red.
    den = comb(r + b, r)
    z = sum(F(comb(k + 2, 2) * comb(r + b - k - 3, r - 3), den) for k in range(2, 5))

    def cdf(k):
        return sum(
            F(comb(r, j) * comb(b, 3 + k - j), comb(r + b, 3 + k))
            for j in range(3, 4 + k)
        )

    _check(z, cdf(4) - cdf(1))
    return task(
        "Stopping at a red draw",
        f"Draw uniformly without replacement from an urn with {r} red and {b} blue balls until the third red. What is the probability that at least two and at most four blue balls have been drawn at that point?",
        z,
        "Count red-position subsets with the third red in positions five through seven. Verify by differencing two hypergeometric tails.",
    )


def gambler(v):
    p = F(32 + v, 100)
    n, i = 8 + v % 4, 3 + v % 3
    q = (1 - p) / p

    def prob(j):
        return (1 - q**j) / (1 - q**n)

    # First-step equations with two absorbing boundaries have a unique solution.
    z = prob(i)
    _check(prob(0), 0)
    _check(prob(n), 1)
    for j in range(1, n):
        _check(prob(j), p * prob(j + 1) + (1 - p) * prob(j - 1))
    return task(
        "Biased walk with absorbing endpoints",
        f"A walker starts at {i} on the integer interval from 0 to {n}. Each independent step adds one with probability {32 + v}% and subtracts one otherwise. The process stops at either endpoint. Find the probability of ending at {n}.",
        z,
        "Solve the homogeneous second-order ruin recurrence. Verify all first-step equations and both absorbing boundaries.",
    )


def pattern(v):
    p = F(37 + v, 100)
    q = 1 - p
    z = 1 / (p**2 * q) + 1 / p
    # Remaining waits from the longest matched suffixes H and HT.
    h = z - 1 / p
    ht = 1 + q * z
    _check(z, 1 + p * h + q * z)
    _check(h, 1 + p * h + q * ht)
    _check(ht, 1 + q * z)
    return task(
        "Overlapping waiting patterns",
        f"An independent toss gives heads with probability {37 + v}% and tails otherwise. Starting with no previous tosses, find the expected number of tosses through the first occurrence of the consecutive pattern HTH.",
        z,
        "Sum the inverse probabilities of the full pattern and its self-overlapping prefix H. Check the three suffix-state equations.",
    )


def dice(v):
    d = 5 + v
    # Count unordered triples with the required property, then permute.
    tot = comb(d, 3)
    count = 0
    for c in range(3, d + 1):
        for b in range(2, c):
            count += max(0, b - 1 - (c - b))
    z = F(count, tot)
    _check(
        z,
        F(sum(2 * max(x) < sum(x) for x in permutations(range(1, d + 1), 3)), 6 * tot),
    )
    return task(
        "Conditional triangle probability",
        f"Roll three independent fair dice numbered 1 through {d}. Given that all three results differ, what is the probability they form the side lengths of a nondegenerate triangle?",
        z,
        "Sort the lengths. For each largest and second-largest value, count smaller positive values that pass the strict triangle inequality.",
    )


def variance_sum(v):
    pool = [-7, -3, 2, 3, 6, 8, 11, 14 + v]
    k = 3 + v % 3
    z = variance(list(map(F, pool))) * F(k * (len(pool) - k), len(pool))
    sums = list(map(sum, combinations(pool, k)))
    mu = F(sum(sums), len(sums))
    _check(z, sum((x - mu) ** 2 for x in sums) / len(sums))
    return task(
        "Finite-population dispersion",
        f"A sample of {k} different entries is drawn uniformly from {pool} without replacement. Find the population variance of the sample sum over all possible draws.",
        z,
        "Apply the finite-population correction to the sum variance, then verify on all subsets.",
    )


def beta_predictive(v):
    a, b, s, n = 2 + v % 3, 3, 7 + v, 20 + v
    x, y = a + s, b + n - s
    z = F(
        4 * x * (x + 1) * (x + 2) * y, (x + y) * (x + y + 1) * (x + y + 2) * (x + y + 3)
    )

    def B(j, k):
        return F(factorial(j - 1) * factorial(k - 1), factorial(j + k - 1))

    _check(z, 4 * B(x + 3, y + 1) / B(x, y))
    return task(
        "Posterior predictive dependence",
        f"Given p, the observations are independent Bernoulli(p). Use a Beta({a},{b}) prior on p and observe {s} successes in {n} trials. Integrating over the posterior, what is the probability of exactly three successes in the next four trials?",
        z,
        "Update the two beta parameters. Sum the four exchangeable sequences using predictive reinforcement and check by a ratio of beta integrals.",
    )


def triangular(v):
    a, b = F(1 + v, 20), F(15 + v % 4, 20)

    # Integral of x+2y for a<x<y<b.
    def weight(u, w):
        return F(5, 6) * (w**3 - u**3) - u * (w**2 - u**2) - F(1, 2) * u * u * (w - u)

    z = weight(a, b) / weight(a, 1)

    # Linear density averages to its value at the centroid of a triangle.
    def centroid(u, w):
        return (w - u) ** 2 / 2 * ((2 * u + w) / 3 + 2 * (u + 2 * w) / 3)

    _check(z, centroid(a, b) / centroid(a, 1))
    return task(
        "Conditional mass in a triangle",
        f"A pair (X,Y) has joint density proportional to x+2y on 0<x<y<1 and zero elsewhere. Find P(Y<{b} | X>{a}).",
        z,
        "Integrate over two nested triangles. The normalization constant cancels, and linear density permits a centroid cross-check.",
    )


def regression(v):
    xs = [0, 2, 3, 7, 10]
    ys = [1 + v, 5, 6 + 2 * v, 15, 20 - v]
    ws = [2, 1, 3, 1, 2]
    n = sum(ws)
    x, y = [F(sum(a * b for a, b in zip(vs, ws, strict=True)), n) for vs in (xs, ys)]
    slope = sum(
        w * (i - x) * (j - y) for i, j, w in zip(xs, ys, ws, strict=True)
    ) / sum(w * (i - x) ** 2 for i, w in zip(xs, ws, strict=True))
    intercept = y - slope * x
    _check(
        sum(
            w * (j - slope * i - intercept) for i, j, w in zip(xs, ys, ws, strict=True)
        ),
        0,
    )
    _check(
        sum(
            i * w * (j - slope * i - intercept)
            for i, j, w in zip(xs, ys, ws, strict=True)
        ),
        0,
    )
    return task(
        "Weighted least-squares prediction",
        f"Fit y=a+bx by minimizing Σ w(y−a−bx)² for (x,y,w) observations {list(zip(xs, ys, ws, strict=True))}. What is the fitted value at x=5?",
        intercept + 5 * slope,
        "Compute the weighted centered cross-product divided by the weighted x sum of squares. Verify both normal equations.",
    )


def permutation_test(v):
    population = [1, 2, 3, 5, 8, 13, 21, 34]
    group = [
        (5, 8, 21, 34),
        (2, 3, 5, 13),
        (3, 5, 21, 34),
        (2, 3, 8, 13),
        (5, 8, 13, 34),
        (2, 5, 8, 13),
        (3, 8, 13, 34),
        (2, 3, 5, 21),
        (3, 5, 13, 34),
        (2, 5, 13, 34),
        (2, 3, 8, 21),
    ][v]
    values = list(group) + [a for a in population if a not in group]
    threshold = abs(2 * sum(values[:4]) - sum(values))
    cnt = sum(
        abs(2 * sum(a) - sum(values)) >= threshold for a in combinations(values, 4)
    )
    z = F(cnt, 70)
    # Coefficient table for subset sizes and sums, including tie multiplicity.
    tbl = Counter({(0, 0): 1})
    for a in values:
        tbl.update({(i + 1, s + a): k for (i, s), k in list(tbl.items()) if i < 4})
    total = sum(k for (i, s), k in tbl.items() if i == 4)
    _check(
        z,
        F(
            sum(
                k
                for (i, s), k in tbl.items()
                if i == 4 and abs(2 * s - sum(values)) >= threshold
            ),
            total,
        ),
    )
    return task(
        "Exact two-sided randomization test",
        f"Groups A and B have observations {values[:4]} and {values[4:]}. Under random reassignment of four of the eight labeled observations to A and the rest to B, find the probability that the absolute mean difference is at least the observed one. Include ties.",
        z,
        "Enumerate all 70 equally likely allocations and compare absolute centered group sums. Count the same tail by subset generating functions.",
    )


def entropy(v):
    cells = [[8 + v, 2, 5], [4, 12 + v % 3, 7]]
    row = list(map(sum, cells))
    col = list(map(sum, zip(*cells, strict=True)))
    n = sum(row)
    z = sum(
        f / n * log2(n * f / (row[i] * col[j]))
        for i, r in enumerate(cells)
        for j, f in enumerate(r)
    )

    def H(frequencies):
        return -sum(f / n * log2(f / n) for f in frequencies)

    _check(z, H(row) + H(col) - H(cells[0] + cells[1]))
    return task(
        "Dependence in bits",
        f"The joint count table for a binary X (rows) and three-valued Y (columns) is {cells}. Use empirical probabilities with no smoothing. Compute the mutual information I(X;Y) in bits.",
        z,
        "Sum the frequency-weighted base-two log ratio of joint to product probabilities. Verify using three entropies.",
    )


def poisson_counts(v):
    a, b, c = 3 + v, 4, 7
    n = 9
    p = F(a, a + b + c)
    q = F(b, a + b + c)
    z = comb(n, 2) * p**2 * ((1 - p) ** (n - 2) - (1 - p - q) ** (n - 2))
    counts = [(i, j, n - i - j) for i in range(n + 1) for j in range(n - i + 1)]

    def mass(t):
        return prod(F(r**k, factorial(k)) for r, k in zip((a, b, c), t, strict=True))

    _check(
        z,
        sum(mass(t) for t in counts if t[0] == 2 and t[1] >= 1)
        / sum(map(mass, counts)),
    )
    return task(
        "Conditioned arrival streams",
        f"Independent Poisson counts A, B, C have means {a}, {b}, {c}. Given A+B+C={n}, find the probability that A=2 and B≥1.",
        z,
        "Condition on the total to get a multinomial split. Subtract the cases with B zero and check by normalizing Poisson products.",
    )


def standardization(v):
    table = [[(18 + v, 40), (54, 60)], [(31, 50), (39 + v, 50)]]
    w = F(21 + 2 * v, 100)
    rates = [w * F(*low) + (1 - w) * F(*high) for low, high in table]
    z = rates[0] - rates[1]
    # Standardized pseudo-counts for 60,000 cases.
    numbers = [
        sum((60000 * s // n) * y for (y, n), s in zip(row, [w, 1 - w], strict=True))
        for row in table
    ]
    _check(z, F(numbers[0] - numbers[1], 60000))
    return task(
        "Direct risk standardization",
        f"For cohorts A then B, (events,total) in low then high strata are {table}. The target population is {21 + 2 * v}% low and the rest high. Using the within-stratum risks, find standardized risk A minus standardized risk B as a signed proportion.",
        z,
        "Weight both cohorts by the same target mix before subtracting. Verify using integer event counts for a synthetic population.",
    )


def racing(v):
    a, b, c = 5 + v, 8, 3
    z = F(a, a + b + c) * F(c, b + c) + F(b, a + b + c) * F(c, a + c)
    _check(z, F(c, a + c) + F(c, b + c) - F(2 * c, a + b + c))
    return task(
        "Middle arrival in an exponential race",
        f"Three independent exponential waiting times A,B,C have rates {a}, {b}, {c} per hour. Find the probability that C is the second to finish.",
        z,
        "Split by the first arrival and use memorylessness. Check by integrating the C density times the probability exactly one other time is smaller.",
    )


def parallel_edges(v):
    # s-a, s-b, a-t, b-t, a-b (undirected)
    r = [F(t, 100) for t in [72 + v, 83, 69, 75 + v, 81]]
    a, b, c, d, e = r
    z = (1 - e) * (1 - (1 - a * c) * (1 - b * d)) + e * (1 - (1 - a) * (1 - b)) * (
        1 - (1 - c) * (1 - d)
    )
    total = F()
    for mask in product((0, 1), repeat=5):
        seen = {"S"}
        for _ in range(3):
            for ok, (i, j) in zip(mask, ["SA", "SB", "AT", "BT", "AB"], strict=True):
                if ok and (i in seen or j in seen):
                    seen.update((i, j))
        if "T" in seen:
            total += prod(p if bit else 1 - p for bit, p in zip(mask, r, strict=True))
    _check(z, total)
    return task(
        "Reliability of a bridge network",
        f"An undirected graph has only edges SA, SB, AT, BT, AB. They operate independently with respective probabilities {list(map(float, r))}. Find the probability at least one working path connects S and T.",
        z,
        "Condition on AB. When up it merges the two intermediate vertices. When down there are two independent series paths. Check all 32 edge states.",
    )


def partial_corr(v):
    a, b, c = 0.51 + 0.02 * v, 0.6, 0.45
    z = (a - b * c) / sqrt((1 - b * b) * (1 - c * c))
    cof = 1 - a * a - b * b - c * c + 2 * a * b * c
    if cof <= 0:
        raise ArithmeticError("Invalid correlation matrix")
    from numpy.linalg import inv

    mat = inv([[1, a, b], [a, 1, c], [b, c, 1]])
    _check(z, float(-mat[0, 1] / sqrt(mat[0, 0] * mat[1, 1])))
    return task(
        "Removing a common linear influence",
        f"Standardized variables X,Y,Z have correlations rXY={a:.2f}, rXZ={b}, rYZ={c}. Find the correlation of the residuals after regressing X and Y separately on Z with intercepts, using population least squares.",
        z,
        "Subtract the covariance transmitted through Z and rescale by both residual standard deviations. Check against the precision matrix.",
    )


def gaussian(v):
    a = 2 + v % 5
    b = 11 + v
    # X prior variance 4, Y=X+e1 var(e1)=a, Z=2X+e2 var(e2)=9
    z = (F(3, 4) + F(b, a) + F(14, 9)) / (F(1, 4) + F(1, a) + F(4, 9))
    det = (4 + a) * 25 - 64
    _check(z, 3 + F((100 - 64) * (b - 3) + (8 * (4 + a) - 32) * (7 - 6), det))
    return task(
        "Fusing noisy measurements",
        f"X has a normal prior with mean 3 and variance 4. Observe Y=X+e₁={b} and Z=2X+e₂=7, where X and the two zero-mean Gaussian errors are mutually independent. Error variances are {a} and 9 respectively. Find the posterior mean of X.",
        z,
        "Complete the square in the posterior log-density. Check using block Gaussian conditioning with the two-by-two observation covariance.",
    )


def occupancy(v):
    n, m = 6 + v, 5
    z = F(comb(m, 3) * (3**n - 3 * 2**n + 3), m**n)
    dist = [1] + [0] * m
    for _ in range(n):
        dist = [0] + [j * dist[j] + (m + 1 - j) * dist[j - 1] for j in range(1, m + 1)]
    _check(F(dist[3], sum(dist)), z)
    return task(
        "Occupancy with empty bins",
        f"Each of {n} labeled jobs is independently assigned uniformly to one of {m} servers. Find the probability that exactly two servers receive no jobs.",
        z,
        "Choose three servers and count assignments onto all three by inclusion–exclusion. Check by updating the occupied-count distribution.",
    )


def renewal(v):
    # First crossing of a fixed positive threshold for independent discrete jumps.
    m = 11 + v
    p = F(2, 5)
    E = [F()]
    for j in range(1, m + 1):
        E.append(1 + p * E[max(0, j - 2)] + (1 - p) * E[max(0, j - 3)])
    z = sum(
        comb(i, t) * p**t * (1 - p) ** (i - t)
        for i in range((m + 1) // 2)
        for t in range(i + 1)
        if 3 * i - t < m
    )
    _check(z, E[m])
    return task(
        "Expected threshold-crossing time",
        f"A counter starts at zero. Independent updates add 2 with probability 0.4 or 3 otherwise. Find the expected number of updates until the counter first reaches or exceeds {m}.",
        z,
        "Sum survival probabilities of the stopping time using binomial counts. Verify against a first-step recurrence in the remaining distance.",
    )


def pooled(v):
    group = [(8, 17 + v, 4), (12, 12, 9 + v), (10, 20, 7)]
    n = sum(row[0] for row in group)
    mu = F(sum(k * m for k, m, s in group), n)
    z = sum((k - 1) * s + k * (m - mu) ** 2 for k, m, s in group) / (n - 1)
    m2 = sum((k - 1) * s + k * m * m for k, m, s in group)
    _check(z, (m2 - n * mu**2) / (n - 1))
    return task(
        "Combining subgroup variances",
        f"Three disjoint groups have summaries (count, mean, unbiased sample variance) {group}. What is the unbiased sample variance of the concatenated observations, using the total sample count minus one as denominator?",
        z,
        "Add within-group and between-group sums of squares before dividing. Recover the same total from raw second moments.",
    )


def ramp(v):
    length, mu, nu = 12 + v, 0.14 + 0.005 * v, 0.23
    # Inclination with sine 3/5 and cosine 4/5.
    z = length * (0.6 - 0.8 * mu) / nu
    g = 9.81
    t = sqrt(2 * length / (g * (0.6 - 0.8 * mu)))
    speed = g * (0.6 - 0.8 * mu) * t
    stop = speed / (g * nu)
    _check(z, speed * stop - g * nu * stop**2 / 2)
    return task(
        "Two-stage friction loss",
        f"A sliding block starts at rest on a straight {length} m ramp with rise/run ratio 3/4. It immediately slides down, then smoothly enters a horizontal track without impact losses. Kinetic friction coefficients are {mu:.3f} on the ramp and {nu} on the track. Ignore drag. Find the distance it travels on the horizontal track before stopping.",
        z,
        "Balance the gravitational energy change against friction on both segments. Verify with constant-acceleration kinematics.",
        unit="m",
    )


def incline(v):
    u, w, slope = 5 + v, 13 + v, 0.4
    g = 9.8
    t = 2 * (w - slope * u) / g
    z = u * t * sqrt(1 + slope**2)
    # Eliminate time and check that the distance gives a positive intersection.
    x = z / sqrt(1 + slope**2)
    _check(w * x / u - g * x * x / (2 * u * u), slope * x)
    if x <= 0:
        raise ArithmeticError("Nonpositive flight time")
    return task(
        "Water jet over an inclined plane",
        f"A water droplet leaves the origin with horizontal speed {u} m/s and upward vertical speed {w} m/s. Gravity is {g} m/s² downward, with no drag. The ground is the line y={slope}x. How far along that line from the origin does the droplet next meet the ground?",
        z,
        "Solve for the nonzero intersection time, convert the horizontal displacement to distance along the incline and verify the point against the trajectory.",
        unit="m",
    )


def sticky_collision(v):
    a, b, k, u = 2 + v, 5, 400 + 20 * v, 3
    speed = u * a / (a + b)
    z = speed * sqrt((a + b) / k)
    omega = sqrt(k / (a + b))
    _check((a + b) * omega * z, a * u)
    _check(k * z * z, (a + b) * speed**2)
    return task(
        "Inelastic collision followed by oscillation",
        f"On a frictionless horizontal rail a {a} kg cart moving at {u} m/s sticks instantly to a resting {b} kg cart attached to an initially relaxed spring of stiffness {k} N/m. The spring impulse during collision is negligible. Find the maximum compression as they move toward the spring’s fixed end.",
        z,
        "Conserve momentum during sticking and mechanical energy afterward. Confirm that the oscillator’s peak speed recovers the incoming momentum.",
        unit="m",
    )


def pulley(v):
    a, b, mass, length, g = 8 + v, 6, 4 + v, 2.5, 9.81
    accel = b * g / (a + b + mass / 2)
    z = sqrt(2 * length / accel)
    speed = 2 * length / z
    _check(b * g * length, (a + b) * speed**2 / 2 + mass * speed**2 / 4)
    return task(
        "Pulley with rotational inertia",
        f"A {a} kg cart on a frictionless horizontal rail is tied over a uniform solid disk pulley of mass {mass} kg to a hanging {b} kg mass. The light inextensible string does not slip. Ignore axle friction, use g={g} m/s² and start from rest. How long does the hanging mass take to descend {length} m?",
        z,
        "Include the disk inertia as half its mass in the effective moving mass. Check the final velocity by translational and rotational energy.",
        unit="s",
    )


def rotation(v):
    a, b, w, r = 4 + v, 3 + v % 3, 8 + v, 0.4
    disk = a * r * r / 2
    hoop = b * r * r
    omega = disk * w / (disk + hoop)
    z = disk * w * w / 2 - (disk + hoop) * omega**2 / 2
    _check(z, disk * hoop / (disk + hoop) * w * w / 2)
    _check(disk * w, (disk + hoop) * omega)
    return task(
        "Coaxial spin coupling",
        f"A uniform solid disk of mass {a} kg and radius {r} m rotates at {w} rad/s. A stationary thin hoop of mass {b} kg with the same radius is lowered concentrically onto the disk. They reach a common speed. Assume no external axle torque or change in potential energy. How much rotational energy is dissipated?",
        z,
        "Conserve angular momentum and take the difference in kinetic energies. Verify with the reduced rotational inertia and initial relative speed.",
        unit="J",
    )


def calorimeter(v):
    warm, ice, temp = 0.6 + v / 20, 0.15, 60 + v
    C, cw, ci, L = 200, 4180, 2100, 334000
    q = (warm * cw + C) * temp - ice * (ci * 10 + L)
    delta = q / ((warm + ice) * cw + C)
    if not 0 < delta < temp:
        raise ArithmeticError("Wrong phase regime")
    _check((warm * cw + C) * (temp - delta), ice * (ci * 10 + L + cw * delta))
    return task(
        "Melting and thermal equilibrium",
        f"An insulated calorimeter of heat capacity {C} J/K and {warm:.2f} kg liquid water both start at {273.15 + temp:.2f} K. Add {ice} kg ice at 263.15 K. Melting is at 273.15 K, latent heat {L} J/kg, specific heats {ci} J/(kg K) for ice and {cw} J/(kg K) for water. Assume constant properties and no evaporation. Find the final equilibrium temperature.",
        delta + 273.15,
        "Compare available energy to warming and fusion requirements. After all ice melts, solve the energy balance and verify both phase and heat transfer.",
        unit="K",
    )


def adiabatic(v):
    p, t, ratio, gamma = 100000, 0.012 + v * 0.001, 2 + v % 4, 1.4
    z = p * t * (ratio ** (gamma - 1) - 1) / (gamma - 1)
    # Integrate -p dV using composite Simpson quadrature on the compressed interval.
    n = 512
    step = (t - t / ratio) / n
    h = (
        sum(
            (1 if j in (0, n) else 4 if j % 2 else 2)
            * p
            * (t / (t / ratio + j * step)) ** gamma
            for j in range(n + 1)
        )
        * step
        / 3
    )
    _check(h, z)
    return task(
        "Reversible adiabatic compression",
        f"An ideal gas starts at {p} Pa and volume {t:.3f} m³. In a reversible adiabatic process its volume decreases to 1/{ratio} of the starting volume. The constant heat capacity ratio is {gamma}. Find the positive work done on the gas.",
        z,
        "Use pV^γ constant and integrate −p dV. Cross-check the closed form by composite Simpson quadrature.",
        unit="J",
    )


def conduction(v):
    k = 0.05 + v / 100
    A = 6 + v
    h1, h2 = 8, 20
    resist = [1 / h1, 0.12 / 0.8, 0.06 / k, 1 / h2]
    z = A * 35 / sum(resist)
    temp = 303.0
    for r in resist:
        temp -= z / A * r
    _check(temp, 268)
    return task(
        "Thermal resistance with boundary films",
        f"A flat wall of area {A} m² has two layers of thickness 0.12 and 0.06 m with thermal conductivities 0.8 and {k:.2f} W/(m K), respectively. Indoor and outdoor air temperatures are 303 K and 268 K. Convection coefficients are {h1} and {h2} W/(m² K), respectively. Assume steady one-dimensional conduction, no radiation and no contact resistance. Find the total heat loss rate.",
        z,
        "Add conduction and convection resistances per unit area. Multiply heat flux by area, then reconstruct each temperature drop.",
        unit="W",
    )


def newton_heat(v):
    C, k, P = 650 + v * 40, 4 + v % 3, 400 + v * 10
    goal = 335
    initial = 285
    env = 295
    eq = env + P / k
    z = C / k * log((eq - initial) / (eq - goal))
    # Integrate C*dT/(P-k*(T-env)) over T to verify time.
    n = 512
    h = (goal - initial) / n
    _check(
        z,
        h
        / 3
        * sum(
            (1 if j in (0, n) else 4 if j % 2 else 2)
            * C
            / (P - k * (initial + j * h - env))
            for j in range(n + 1)
        ),
    )
    return task(
        "Heating against a temperature-dependent loss",
        f"A well-mixed body with heat capacity {C} J/K starts at 285 K. A heater supplies constant power {P} W. The net outward thermal loss in watts is {k}(T−295) where T is in kelvin. Assume no phase changes. When does it first reach 335 K?",
        z,
        "Compute the steady-state temperature and logarithmic approach to the threshold. Verify by integrating the reciprocal heating rate.",
        unit="s",
    )


def charging(v):
    a, b, c, u = 2000 + v * 100, 4000 + v * 200, (50 + v) * 1e-6, 12
    target = 6
    asymptote = u * b / (a + b)
    z = a * b / (a + b) * c * log(asymptote / (asymptote - target))
    alpha = (1 / a + 1 / b) / c
    # Solve the scalar first-order KCL equation by fourth-order Runge–Kutta.
    dt = z / 100
    x = 0

    def rate(w):
        return u / (a * c) - alpha * w

    for _ in range(100):
        k1 = rate(x)
        k2 = rate(x + dt * k1 / 2)
        k3 = rate(x + dt * k2 / 2)
        x += dt * (k1 + 2 * k2 + 2 * k3 + rate(x + dt * k3)) / 6
    _check(x, target)
    return task(
        "Loaded capacitor threshold",
        f"At t=0 a 12 V ideal source is connected through a {a} Ω resistor to a node. From the node to ground there is a {b} Ω resistor in parallel with an initially uncharged {50 + v} µF capacitor. The source return is grounded. How long before the node first reaches 6 V?",
        z,
        "Find the divider’s open-circuit voltage and parallel resistance, then solve the exponential rise. Verify by numerically integrating the node equation.",
        unit="s",
    )


def bridge_current(v):
    V = 12 + v
    a, b, c, d, e = 100, 180 + v * 5, 220, 130, 75
    z = V * (b / (a + b) - d / (c + d)) / (a * b / (a + b) + c * d / (c + d) + e)
    x = (V / a - z) / (1 / a + 1 / b)
    y = (V / c + z) / (1 / c + 1 / d)
    _check(x - y, z * e)
    _check((V - x) / a + (V - y) / c, x / b + y / d)
    return task(
        "Unbalanced bridge current",
        f"An ideal supply holds a top node at {V} V relative to ground. Series branches top–X–ground and top–Y–ground have respective resistances ({a},{b}) Ω and ({c},{d}) Ω in that order. A {e} Ω resistor connects X and Y. Find the signed current from X to Y through that resistor.",
        z,
        "Replace each branch with its Thévenin equivalent, combine the three series resistances and check both node currents.",
        unit="A",
    )


def induction(v):
    N, B, A, t = 80 + v * 3, 0.35, 0.02, 0.15 + v * 0.01
    start, end = pi / 6, 2 * pi / 3
    z = N * B * A * (cos(start) - cos(end)) / t
    w = (end - start) / t
    n = 100
    h = sum(
        (1 if j in (0, n) else 4 if j % 2 else 2)
        * N
        * B
        * A
        * w
        * sin(start + w * t * j / n)
        for j in range(n + 1)
    ) / (3 * n)
    _check(z, h)
    return task(
        "Mean induced voltage during a partial turn",
        f"A {N}-turn planar coil of area {A} m² per turn rotates uniformly in a constant {B} T field. The angle between its area normal and the field increases from 30° to 120° in {t:.2f} s. Find the magnitude of the average induced emf over that interval.",
        z,
        "Compute the change in flux linkage per unit time. Verify by averaging the instantaneous sinusoidal voltage.",
        unit="V",
    )


def lens(v):
    a, b, d, u = 0.1, 0.15, 0.5 + 0.02 * v, 0.3
    image1 = 1 / (1 / a - 1 / u)
    obj2 = d - image1
    z = 1 / (1 / b - 1 / obj2)
    # Trace two independent paraxial rays from one point on the optical axis.
    for slope in (0.01, -0.02):
        h = u * slope
        slope -= h / a
        h += d * slope
        slope -= h / b
        _check(h + z * slope, 0.0)
    return task(
        "Two-lens image reconstruction",
        f"Two thin converging lenses in air, focal lengths {a} m then {b} m, are {d:.2f} m apart. An axial point object sits {u} m to the left of the first lens. Light travels left to right. Under paraxial optics find the signed distance of the final image from the second lens, positive to the right.",
        z,
        "Apply the thin lens equation twice with the first image as the second object. Verify by paraxial ray tracing.",
        unit="m",
    )


def fringe(v):
    n = 1.4 + v * 0.01
    wavelength = (510 + 7 * v) * 1e-9
    angle = pi / 6
    # One phase inversion on reflection, first nonzero bright fringe.
    z = wavelength / (4 * sqrt(n * n - sin(angle) ** 2))
    from math import asin

    theta = asin(sin(angle) / n)
    phase = 4 * pi * n * z * cos(theta) / wavelength + pi
    _check(phase, 2 * pi)
    return task(
        "Oblique thin-film interference",
        f"A film of index {n:.2f} has air (index one) on both sides. Monochromatic light of vacuum wavelength {510 + 7 * v} nm arrives from air at 30° to the normal. Assume one π reflection phase reversal, no absorption and coherent beams. Find the smallest positive film thickness giving constructive reflected interference.",
        z,
        "Use Snell’s law for the internal angle. The extra reflection phase leaves a quarter-wavelength optical thickness at the first maximum.",
        unit="m",
    )


def echo(v):
    speed, f, u = 340, 900 + v * 25, 12 + v
    z = 2 * f * u / (speed - u)
    perceived = f * (speed + u) / speed
    returned = perceived * speed / (speed - u)
    _check(z, returned - f)
    return task(
        "Beat frequency from a moving reflector",
        f"A stationary source emits a continuous tone at {f} Hz toward a flat wall approaching it at {u} m/s. Air is still, sound speed is {speed} m/s and incidence is normal. Reflection is elastic in the wall frame. Find the beat frequency between the emitted and returned tones at the source.",
        z,
        "The reflector first acts as a moving receiver and then a moving emitter. Check the beat against the combined round-trip Doppler factor.",
        unit="Hz",
    )


def sequential_decay(v):
    a, b = 0.1 + v * 0.01, 0.4 + v * 0.015
    z = log(b / a) / (b - a)
    # The intermediate is maximal where inflow and outflow agree.
    A = exp(-a * z)
    B = a * (A - exp(-b * z)) / (b - a)
    _check(a * A, b * B)
    if z <= 0 or a >= b:
        raise ArithmeticError("Invalid intermediate peak")
    return task(
        "Peak concentration in a consecutive reaction",
        f"Compounds follow irreversible first-order reactions A → B → C with rate constants {a:.3f} s⁻¹ and {b:.3f} s⁻¹ respectively. The volume is fixed and initially only A is present at positive concentration. At what time does B reach its maximum concentration?",
        z,
        "Solve the intermediate’s linear differential equation and locate its unique positive stationary point. Verify equality of inflow and outflow.",
        unit="s",
    )


def weak_acid(v):
    k = (1.2 + v * 0.1) * 1e-5
    n = 0.012 + 0.001 * v
    base = 0.004
    V = 0.4
    # After quantitative neutralization, [A-]=base/V+h, [HA]=(n-base)/V-h.
    b = base / V + k
    h = 2 * k * (n - base) / V / (b + sqrt(b * b + 4 * k * (n - base) / V))
    z = -log10(h)
    from scipy.optimize import brentq

    def f(x):
        return x * (base / V + x) - k * ((n - base) / V - x)

    _check(z, -log10(brentq(f, 0, n / V, xtol=1e-16)))
    return task(
        "Buffer equilibrium without a small-change approximation",
        f"Mix {n:.3f} mol of a monoprotic acid HA (Ka={k:.8f}) and {base} mol NaOH, giving {V} L total. Assume ideal concentrations, complete NaOH dissociation and negligible water autoionization. Use the exact acid mass and charge balances without a small-change approximation. Find pH=−log10([H⁺] in mol/L).",
        z,
        "Eliminate the conjugate base using electroneutrality and acid mass balance. Solve the quadratic for positive proton concentration and cross-check by root bracketing.",
    )


def mixing(v):
    a, b, rate, m = 50 + 5 * v, 100, 4 + v % 4, 12
    steady = m * a / (a + b)
    z = steady + (m - steady) * exp(-rate * (1 / a + 1 / b) * 12)
    # Calculate the mass in the other reservoir by diagonalizing the transfer matrix.
    import numpy as np
    from scipy.linalg import expm

    M = rate * np.array([[-1 / a, 1 / b], [1 / a, -1 / b]])
    _check(float((expm(M * 12) @ [m, 0])[1]), m - z)
    return task(
        "Exchange between stirred reservoirs",
        f"Well-mixed tanks A and B contain {a} L and {b} L. Initially A holds {m} kg dissolved solute and B holds none. Solution circulates simultaneously at {rate} L/min in each direction with constant volumes. No solute is lost. Find the mass of solute in A after 12 minutes.",
        z,
        "Use conservation to reduce the two balances to a scalar relaxation. Check by exponentiating the full two-tank transfer matrix.",
        unit="kg",
    )


def floating(v):
    A, H = 0.04, 0.5
    d, r1, r2 = 0.12 + 0.01 * v, 800, 1000
    mass = 12
    z = A * (d * r1 + (H - d) * r2) - mass
    height = ((mass + z) / A - H * r1) / (r2 - r1)
    _check(height, H - d)
    if z <= 0:
        raise ArithmeticError("Ballast must be positive")
    return task(
        "Ballast at a liquid interface",
        f"A sealed vertical prism has constant cross-sectional area {A} m², height {H} m and mass {mass} kg. It is fully submerged across an interface between immiscible liquids of density {r1} kg/m³ above and {r2} kg/m³ below. How much internal ballast must be added for equilibrium with the top {d:.2f} m of its height in the upper liquid and the rest in the lower? Ignore surface tension and volume changes.",
        z,
        "Equate total mass to displaced fluid mass. Reconstruct the lower immersion height from the combined density balance.",
        unit="kg",
    )


def orbit(v):
    p, a, mu = 7e6, (10 + v) * 1e6, 3.986e14
    z = sqrt(mu * (2 / p - 2 / (p + a)))
    slow = p * z / a
    _check(z * z / 2 - mu / p, slow * slow / 2 - mu / a)
    return task(
        "Speed at closest approach",
        f"An ideal two-body elliptical orbit has closest and farthest distances {int(p)} m and {int(a)} m from the central body's center. The gravitational parameter is 3.986×10^14 m³/s². Ignore drag and perturbations. Find the orbital speed at closest approach.",
        z,
        "Apply vis-viva using the semimajor axis. Check equal specific energy at both apsides after conserving angular momentum.",
        unit="m/s",
    )


# The catalog maps the ordinal of each base to a difficulty band. Order by
# estimated solution complexity, not by family name. Changing these positions
# changes benchmark IDs and requires a version bump.
_BANK: dict[str, tuple[Callable, ...]] = {
    "math": (
        congruences,
        primitive,
        excluded_root,
        reflection,
        inradius,
        detour,
        capped,
        polygon,
        complex_powers,
        gcd_sum,
        integral_polynomial,
        modular,
        floor_sum,
        coin,
        mobius,
        recurrence,
        interpolate,
        beta_integral,
        constrained,
        alternating,
        nonadjacent,
        roots_filter,
        series,
        determinant,
        divisor_pairs,
        traces,
        vandermonde,
        last_nonzero,
        inverse_coefficient,
        partitions,
    ),
    "probability": (
        noisy_inspection,
        standardization,
        dice,
        urn,
        variance_sum,
        regression,
        entropy,
        racing,
        occupancy,
        pooled,
        gambler,
        beta_predictive,
        permutation_test,
        poisson_counts,
        partial_corr,
        gaussian,
        renewal,
        triangular,
        pattern,
        parallel_edges,
    ),
    "science": (
        ramp,
        incline,
        sticky_collision,
        pulley,
        rotation,
        induction,
        conduction,
        lens,
        floating,
        orbit,
        calorimeter,
        adiabatic,
        newton_heat,
        charging,
        fringe,
        echo,
        sequential_decay,
        bridge_current,
        weak_acid,
        mixing,
    ),
}
