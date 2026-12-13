"""Algorithm and program-analysis tasks. No user code is run.

Indices identify problem families. Each instance has a constructive reference
and a separate verification path. In the coding section only trusted, fixed
Python snippets are shown. Their inputs are generated here, never supplied by
a model. Running this module as a script cross-checks all 550 instances.
"""

from bisect import bisect_left, bisect_right
from collections import Counter, deque
from functools import lru_cache
from heapq import heapify, heappop, heappush
from itertools import accumulate, combinations, pairwise, permutations
from math import factorial, prod
from random import Random


def _answer(title, prompt, value, check, solver):
    if value != check:
        raise AssertionError((title, prompt, value, check))
    is_seq = isinstance(value, list)
    return {
        "title": title,
        "prompt": prompt,
        "expected": value,
        "solver": solver,
        "method": "sequence" if is_seq else "numeric",
        "contract": (
            f"Return one JSON array of {len(value)} integers in the requested order."
            if is_seq
            else "Return one integer."
        ),
    }


def _subsets(items):
    for size in range(len(items) + 1):
        yield from combinations(items, size)


def _algorithms(i, r, v):
    def draw(n, lo, hi):
        return [r.randint(lo, hi) for _ in range(n)]

    if i == 0:
        a = draw(19, -9, 10)
        a[5:9] = [8, -2, 7, 8]
        k = 13 + v % 9
        p = [0, *accumulate(a)]
        q = deque()
        best = len(a) + 1
        for j, x in enumerate(p):
            while q and x - p[q[0]] >= k:
                best = min(best, j - q.popleft())
            while q and x <= p[q[-1]]:
                q.pop()
            q.append(j)
        lengths = [b - s for s, b in combinations(range(len(p)), 2) if sum(a[s:b]) >= k]
        return _answer(
            "Threshold with negative increments",
            f"For {a}, find the minimum length of a contiguous nonempty slice whose sum is at least {k}. Negative elements cannot be skipped inside a slice.",
            best,
            min(lengths),
            "Maintain increasing candidate prefix sums. Remove front indices when the threshold is attained and minimize the distance over those removals.",
        )

    if i == 1:
        a = draw(20, -4, 5)
        k = sum(a[3:7])
        freq = Counter({0: 1})
        count = 0
        for x in accumulate(a):
            count += freq[x - k]
            freq[x] += 1
        brute = sum(sum(a[j:t]) == k for j, t in combinations(range(len(a) + 1), 2))
        return _answer(
            "Repeated prefix sums",
            f"Count nonempty contiguous intervals in {a} with sum exactly {k}. Count by endpoints, including overlapping intervals.",
            count,
            brute,
            "At each prefix add the frequency of prior prefixes smaller by the target, then insert the new prefix. Include the empty prefix once.",
        )

    if i == 2:
        a = draw(11, 1, 24)

        def line(xs):
            skip, take = 0, 0
            for w in xs:
                skip, take = max(skip, take), skip + w
            return max(skip, take)

        n = len(a)
        brute = max(
            sum(a[j] for j in s)
            for s in _subsets(range(n))
            if all((j + 1) % n not in s for j in s)
        )
        return _answer(
            "Cyclic independent selection",
            f"Positions on a closed ring have weights {a} in rotational order. Maximize the sum of selected weights with no two selected neighbors. The first and last positions are neighbors. Give the optimal sum.",
            max(line(a[:-1]), line(a[1:])),
            brute,
            "Either the first or the final vertex is absent. Solve each open chain with two states for excluding or taking the current vertex.",
        )

    if i == 3:
        a = draw(11, 0, 7)
        length, ways = [], []
        for j, x in enumerate(a):
            prior = [t for t in range(j) if a[t] < x]
            size = max((length[t] for t in prior), default=0)
            length.append(size + 1)
            ways.append(sum(ways[t] for t in prior if length[t] == size) or 1)
        L = max(length)
        hist = Counter(
            len(s) for s in _subsets(a) if all(x < y for x, y in pairwise(s))
        )
        return _answer(
            "Multiplicity of increasing subsequences",
            f"In {a}, find the length of a longest strictly increasing subsequence and count all subsequences with that length. Different choices of indices count separately even when values coincide. Return [length, count].",
            [L, sum(t for j, t in zip(length, ways) if j == L)],
            [max(hist), hist[max(hist)]],
            "For every ending index keep both the optimal length and the number of best predecessors. Sum over all endpoints attaining the global length.",
        )

    if i == 4:
        w = draw(6, 1, 24)

        @lru_cache(None)
        def tree(a, b):
            if a >= b:
                return 0
            return sum(w[a:b]) + min(tree(a, j) + tree(j + 1, b) for j in range(a, b))

        def insertion(order):
            paths = {}
            for j in order:
                path = ""
                while path in paths:
                    path += "L" if j < paths[path] else "R"
                paths[path] = j
            return sum((len(p) + 1) * w[j] for p, j in paths.items())

        return _answer(
            "Optimal search-tree shape",
            f"Choose any binary search tree containing keys 0 through 5 exactly once. Successful lookup frequencies in key order are {w}. Each visited node costs one comparison, including the matching node. Minimize total comparisons over these lookups. Return the total.",
            tree(0, len(w)),
            min(map(insertion, permutations(range(len(w))))),
            "Each interval pays its entire frequency sum at the root. Try every root and recursively minimize both remaining subtrees.",
        )

    if i == 5:
        d = draw(7, 2, 18)

        @lru_cache(None)
        def chain(a, b):
            if a + 1 == b:
                return 0
            return min(
                chain(a, k) + chain(k, b) + d[a] * d[k] * d[b] for k in range(a + 1, b)
            )

        def reduce_adjacent(ds):
            if len(ds) <= 2:
                return 0
            return min(
                prod(ds[k - 1 : k + 2]) + reduce_adjacent(ds[:k] + ds[k + 1 :])
                for k in range(1, len(ds) - 1)
            )

        return _answer(
            "Matrix-chain operation count",
            f"Six matrices occur in a fixed product. Dimensions are given by d={d}, with matrix j shaped d[j] by d[j+1] for j=0..5. Multiplication of a by b and b by c matrices costs a*b*c scalar multiplications. Find the fewest scalar multiplications using only regrouping.",
            chain(0, 6),
            reduce_adjacent(d),
            "For each contiguous matrix chain, try every final split and add the scalar work for multiplying the two resulting shapes.",
        )

    if i == 6:
        jobs = sorted(
            [
                (j, j + r.randint(2, 8), r.randint(5, 26))
                for j in r.sample(range(25), 10)
            ],
            key=lambda x: x[1],
        )
        gap = 1 + v % 3
        dp = [0]
        ends = [j[1] for j in jobs]
        for start, _, gain in jobs:
            dp.append(max(dp[-1], gain + dp[bisect_right(ends, start - gap)]))
        brute = max(
            sum(j[2] for j in js)
            for js in _subsets(jobs)
            if all(p[1] + gap <= q[0] for p, q in pairwise(js))
        )
        return _answer(
            "Scheduling with cleanup time",
            f"A machine receives (start, finish, value) offers {jobs}. Accepting an offer monopolizes the machine until finish plus {gap} units of cleanup. Another offer may begin exactly when cleanup ends. Each accepted job runs at its listed times. Find the maximum total value.",
            dp[-1],
            brute,
            "Process by finish time. Compare skipping each task with its value plus the best schedule ending before or at its cleanup-adjusted start.",
        )

    if i == 7:
        a = draw(17, -5, 8)

        def split(xs):
            if len(xs) < 2:
                return xs, 0
            k = len(xs) // 2
            left, m = split(xs[:k])
            right, n = split(xs[k:])
            extra = sum(len(left) - bisect_right(left, t) for t in right)
            return sorted(left + right), m + n + extra

        check = sum(x > y for x, y in combinations(a, 2))
        return _answer(
            "Stable adjacent swaps",
            f"Sort {a} into nondecreasing order using adjacent swaps only. Equal elements retain their original relative order. What is the minimum number of swaps?",
            split(a)[1],
            check,
            "Every strict inversion must cross once. Within each recursive half count internal inversions, then count greater elements on the left for each right value.",
        )

    if i == 8:
        m = [draw(8, 0, 3) for _ in range(6)]
        m = [[int(c > 0) for c in row] for row in m]
        height = [0] * 8
        area = 0
        for row in m:
            height = [h + 1 if x else 0 for h, x in zip(height, row)]
            st = []
            for j, h in enumerate(height + [0]):
                start = j
                while st and st[-1][1] > h:
                    start, prev = st.pop()
                    area = max(area, prev * (j - start))
                st.append((start, h))
        brute = max(
            (b - a) * (d - c)
            for a, b in combinations(range(7), 2)
            for c, d in combinations(range(9), 2)
            if all(all(row[c:d]) for row in m[a:b])
        )
        grid = "\n".join("".join(map(str, row)) for row in m)
        return _answer(
            "Largest intact rectangle",
            f"Each 1 is a usable unit square. Find the largest area of a filled axis-aligned rectangle made entirely of usable squares, without wrapping around an edge. Rows follow from top to bottom.\n{grid}",
            area,
            brute,
            "Accumulate vertical runs of ones ending at each row. A monotone stack computes the widest span of each possible minimum histogram height.",
        )

    if i == 9:
        a = draw(14, 1, 80)
        b = sorted(a)
        k = r.randint(22, 70)
        lo, hi = 0, b[-1] - b[0]
        while lo < hi:
            mid = (lo + hi) // 2
            count = sum(j - bisect_left(b, x - mid, 0, j) for j, x in enumerate(b))
            if count >= k:
                hi = mid
            else:
                lo = mid + 1
        return _answer(
            "Selection over implicit pair distances",
            f"Take every pair of indices j < k in {a} and record the absolute difference of their values. Sort all distances from smallest to largest, retaining duplicates. Return the distance at one-based rank {k}.",
            lo,
            sorted(abs(x - y) for x, y in combinations(a, 2))[k - 1],
            "Sort the inputs and count left endpoints in each right endpoint's distance window. Binary search the smallest distance reaching the desired count.",
        )

    if i == 10:
        n = 10 + v % 3
        ones = 4 + v % 4
        word = ("101", "011", "001", "110", "010")[v % 5]
        states = Counter({("", 0): 1})
        for _ in range(n):
            more = Counter()
            for (suffix, count), weight in states.items():
                for c in "01":
                    if suffix + c != word:
                        more[((suffix + c)[-2:], count + int(c))] += weight
            states = more
        count = sum(w for (s, j), w in states.items() if j == ones)
        brute = sum(
            word not in "".join(str(int(j in pos)) for j in range(n))
            for pos in combinations(range(n), ones)
        )
        return _answer(
            "Forbidden binary motif",
            f"How many binary strings of length {n} contain exactly {ones} ones and never contain {word} as a contiguous substring? Leading zeroes are allowed. The string does not wrap.",
            count,
            brute,
            "Append each permitted bit to states tracking the last two bits and total ones. Discard transitions forming the forbidden substring.",
        )

    if i == 11:
        x, y = ("".join(r.choices("ACGT", k=k)) for k in (7, 6))
        ins, delete, sub = r.randint(1, 3), r.randint(1, 3), r.randint(2, 5)
        row = [j * ins for j in range(len(y) + 1)]
        for a, c in enumerate(x, 1):
            now = [a * delete]
            for b, d in enumerate(y, 1):
                now.append(
                    min(now[-1] + ins, row[b] + delete, row[b - 1] + sub * (c != d))
                )
            row = now
        check = min(
            (len(x) - k) * delete
            + (len(y) - k) * ins
            + sub * sum(c != d for c, d in zip(u, w))
            for k in range(len(y) + 1)
            for u in combinations(x, k)
            for w in combinations(y, k)
        )
        return _answer(
            "Asymmetric edit distance",
            f"Transform the string {x} into {y}. A single-character insertion costs {ins}, a deletion costs {delete}, and replacing a character costs {sub}. There are no other operations. What is the minimum total cost?",
            row[-1],
            check,
            "For each pair of prefixes, compare deleting the final source character, inserting the final target character and aligning the two final characters.",
        )

    if i == 12:
        x, y, z = ("".join(r.choices("abcd", k=8)) for _ in range(3))

        @lru_cache(None)
        def common(j, k, t):
            if min(j, k, t) == 0:
                return 0
            if x[j - 1] == y[k - 1] == z[t - 1]:
                return 1 + common(j - 1, k - 1, t - 1)
            return max(common(j - 1, k, t), common(j, k - 1, t), common(j, k, t - 1))

        shared = set.intersection(*(set(_subsets(w)) for w in (x, y, z)))
        return _answer(
            "Three-way subsequence alignment",
            f"Find the length of a longest sequence that occurs as a subsequence of each string {x}, {y} and {z}. Deletions are free, reordering is forbidden, and the kept symbols need not be adjacent.",
            common(8, 8, 8),
            max(map(len, shared)),
            "Compare all triples of prefix lengths. A three-way final match can be kept, otherwise one of the three final characters must be omitted.",
        )

    if i == 13:
        a = draw(8, 0, 1)
        ops = list("&|^") + r.choices("&|^", k=4)
        r.shuffle(ops)
        expression = "".join(str(c) + op for c, op in zip(a, ops + [""]))

        @lru_cache(None)
        def ways(j, k):
            if j == k:
                return 1 - a[j], a[j]
            no = yes = 0
            for cut in range(j, k):
                f, t = ways(j, cut)
                g, u = ways(cut + 1, k)
                total = (f + t) * (g + u)
                y = {"&": t * u, "|": total - f * g, "^": t * g + f * u}[ops[cut]]
                yes += y
                no += total - y
            return no, yes

        def evaluate(s):
            if len(s) == 1:
                yield int(s)
            for j in range(1, len(s), 2):
                for x in evaluate(s[:j]):
                    for y in evaluate(s[j + 1 :]):
                        yield {"&": x & y, "|": x | y, "^": x ^ y}[s[j]]

        return _answer(
            "Ambiguous boolean parse",
            f"Insert parentheses in {expression} to define a full binary parse without changing any token order. Symbols &, | and ^ mean AND, OR and XOR on bits. Ignore precedence. Count distinct binary parse trees producing 1. Redundant parentheses do not create new trees.",
            ways(0, 7)[1],
            sum(evaluate(expression)),
            "Tabulate false and true tree counts for each interval. For each root operator, combine compatible left and right outcomes multiplicatively and add across roots.",
        )

    if i == 14:
        a = draw(7, 1, 25)
        heap = a.copy()
        heapify(heap)
        cost = 0
        while len(heap) > 1:
            s = heappop(heap) + heappop(heap)
            heappush(heap, s)
            cost += s

        @lru_cache(None)
        def all_merges(xs):
            if len(xs) == 1:
                return 0
            return min(
                xs[j]
                + xs[k]
                + all_merges(
                    tuple(
                        sorted(
                            [x for u, x in enumerate(xs) if u not in (j, k)]
                            + [xs[j] + xs[k]]
                        )
                    )
                )
                for j, k in combinations(range(len(xs)), 2)
            )

        return _answer(
            "Minimum prefix-code payload",
            f"Seven distinct symbols have positive frequencies {a}. Each symbol must have its own binary codeword, with no codeword a prefix of another. What is the minimum number of bits for the complete payload? Exclude codebook and padding.",
            cost,
            all_merges(tuple(a)),
            "Merge the two lowest frequencies repeatedly. Each merge adds one extra code bit for every symbol represented in those two subtrees.",
        )

    if i == 15:
        a = draw(14, 2, 28)
        k = 3 + v % 4
        low, high = max(a), sum(a)
        while low < high:
            test = (low + high) // 2
            parts, total = 1, 0
            for x in a:
                if total + x > test:
                    parts += 1
                    total = 0
                total += x
            if parts <= k:
                high = test
            else:
                low = test + 1

        def max_sum(cuts):
            return max(sum(a[s:t]) for s, t in zip((0,) + cuts, cuts + (len(a),)))

        return _answer(
            "Ordered load partitioning",
            f"Divide jobs of durations {a} into exactly {k} nonempty consecutive batches without reordering or splitting jobs. Each batch runs sequentially on its own identical processor. All processors start together. What is the minimum completion time?",
            low,
            min(map(max_sum, combinations(range(1, len(a)), k - 1))),
            "For a proposed time limit, greedily fill a batch until the next job exceeds it. Binary search for the smallest limit that needs at most the requested number of batches. Positive durations permit extra splits.",
        )

    if i == 16:
        p = draw(14, 2, 30)
        p[0], p[-1] = 4, 21
        fee = 1 + v % 5
        free, holding, sold = 0, -(10**6), -(10**6)
        for price in p:
            free, holding, sold = (
                max(free, sold),
                max(holding, free - price),
                holding + price - fee,
            )

        def trades(first):
            return max(
                [0]
                + [
                    p[b] - p[a] - fee + trades(b + 2)
                    for a, b in combinations(range(first, len(p)), 2)
                ]
            )

        return _answer(
            "Trading with settlement cooldown",
            f"Daily prices are {p}. You start flat with enough cash, may hold at most one share, and must finish flat. You may buy, sell, or wait on a given day. Selling pays a fee of {fee} and the entire next day must be spent waiting. No short sales. Find the maximum net profit.",
            max(free, sold),
            trades(0),
            "Track the best cash balance for each state at day end. Buy only from the previous free state. Move a sale through a full cooldown before another purchase.",
        )

    if i == 17:
        x, y = ("".join(r.choices("AB", k=k)) for k in (7, 6))
        cut = set(r.sample(range(len(x) + len(y)), len(x)))
        left, right = iter(x), iter(y)
        z = "".join(next(left if j in cut else right) for j in range(13))

        @lru_cache(None)
        def interleave(j, k):
            if j + k == 0:
                return 1
            c = z[j + k - 1]
            return (interleave(j - 1, k) if j and x[j - 1] == c else 0) + (
                interleave(j, k - 1) if k and y[k - 1] == c else 0
            )

        check = sum(
            "".join(z[j] for j in mask) == x
            and "".join(z[j] for j in range(len(z)) if j not in mask) == y
            for mask in combinations(range(13), len(x))
        )
        return _answer(
            "Ambiguous stream interleavings",
            f"Two FIFO streams initially contain {x} and {y}, with leftmost characters consumed first. How many distinct schedules of stream choices produce exactly {z}? Consume both streams completely. Distinct source choices count separately when the visible character is identical.",
            interleave(len(x), len(y)),
            check,
            "For each pair of consumed prefix lengths, add the schedule counts of all predecessors that can produce the current target character.",
        )

    if i == 18:
        letters = "AABBCDE"
        k = r.randint(150, 1220)
        cnt = Counter(letters)
        word = ""
        rank = k
        for j in range(len(letters) - 1, -1, -1):
            for c in sorted(cnt):
                if cnt[c] <= 0:
                    continue
                cnt[c] -= 1
                block = factorial(j) // prod(factorial(n) for n in cnt.values())
                if rank <= block:
                    word += c
                    break
                rank -= block
                cnt[c] += 1
        check = "".join(sorted(set(permutations(letters)))[k - 1])
        result = _answer(
            "Unranking repeated characters",
            f"List all distinct seven-character arrangements of the letters in {letters} once each, in ascending lexicographic order A < B < C < D < E. Which word occupies one-based position {k}?",
            word,
            check,
            "At each position count distinct completions for each possible next letter using the multinomial coefficient. Skip entire blocks until the target falls inside one.",
        )
        result.update(
            method="exact", contract="Return just the seven-letter word in uppercase."
        )
        return result

    if i == 19:
        floors = 46 + 7 * v
        eggs = 2 + v % 3
        reach = [0] * (eggs + 1)
        moves = 0
        while reach[-1] < floors:
            for j in range(eggs, 0, -1):
                reach[j] = reach[j] + reach[j - 1] + 1
            moves += 1

        @lru_cache(None)
        def drops(n, k):
            if k == 1 or n <= 1:
                return n
            return 1 + min(
                max(drops(j - 1, k - 1), drops(n - j, k)) for j in range(1, n + 1)
            )

        return _answer(
            "Adaptive threshold search",
            f"An unknown threshold T is an integer from 0 through {floors}. A test at any level j from 1 through {floors} succeeds when j <= T. A failed test permanently destroys its probe. A successful test leaves it reusable. With {eggs} identical probes, how few tests suffice in the worst case to identify T exactly, allowing adaptive choices?",
            moves,
            drops(floors, eggs),
            "With m tests and k probes, the reachable span is one plus the spans with m−1 tests and k−1 or k probes. Increase m until the span covers every level.",
        )

    if i == 20:
        cap = 2 + v % 3
        requests = draw(19, 0, 6)
        cached = set()
        misses = 0
        for j, x in enumerate(requests):
            if x not in cached:
                misses += 1
                if len(cached) >= cap:

                    def next_use(t, j=j):
                        return next(
                            (
                                k
                                for k in range(j + 1, len(requests))
                                if requests[k] == t
                            ),
                            len(requests),
                        )

                    cached.remove(max(cached, key=next_use))
                cached.add(x)

        @lru_cache(None)
        def offline(j, c):
            if j == len(requests):
                return 0
            x = requests[j]
            if x in c:
                return offline(j + 1, c)
            if len(c) < cap:
                return 1 + offline(j + 1, c | {x})
            return 1 + min(offline(j + 1, (c - {z}) | {x}) for z in c)

        return _answer(
            "Optimal offline eviction",
            f"An initially empty cache holds {cap} pages. Process requests {requests}. A miss must load the requested page. If full, evict one resident before loading. No prefetch, bypass or extra evictions are allowed. With advance knowledge of all requests, what is the minimum number of misses?",
            misses,
            offline(0, frozenset()),
            "On each miss into a full cache discard the page whose next use is farthest in the future, counting no future use as infinity.",
        )

    if i == 21:
        prefix = "".join(r.choices("ABC", k=3 + v % 3))
        s = prefix * 2 + "".join(r.choices("ABC", k=4)) + prefix * 2
        n = len(s)
        pi = [0] * n
        for j in range(1, n):
            t = pi[j - 1]
            while t and s[t] != s[j]:
                t = pi[t - 1]
            pi[j] = t + int(s[t] == s[j])
        lengths = []
        t = pi[-1]
        while t:
            lengths.append(t)
            t = pi[t - 1]
        check = [k for k in range(1, n) if s[:k] == s[-k:]]
        return _answer(
            "Borders of every prefix",
            f"For the text {s}, let b(j) be the longest proper prefix length of its first j characters that is also a suffix of those j characters, or zero if no nonempty one exists. Return [sum of b(j) over j=1..{n}, number of distinct positive proper border lengths of the full text]. Overlaps are allowed.",
            [sum(pi), len(lengths)],
            [
                sum(
                    max([0] + [k for k in range(1, j) if s[:k] == s[j - k : j]])
                    for j in range(1, n + 1)
                ),
                len(check),
            ],
            "Compute the prefix function by following shorter border links on each mismatch. Sum its entries and follow links from the final entry to count all positive borders.",
        )

    if i == 22:
        n = 7
        costs = [
            [0 if a == b else r.randint(1, 20) for b in range(n)] for a in range(n)
        ]

        @lru_cache(None)
        def tour(node, remaining):
            if not remaining:
                return costs[node][0]
            return min(costs[node][j] + tour(j, remaining - {j}) for j in remaining)

        brute = min(
            sum(costs[j][k] for j, k in zip((0,) + path, path + (0,)))
            for path in permutations(range(1, n))
        )
        return _answer(
            "Minimum directed tour",
            f"The cost from node j to node k is entry [j][k] of {costs}. Starting at 0, visit every other node exactly once and return to 0. Costs are directed and additive. Find the minimum total cost.",
            tour(0, frozenset(range(1, n))),
            brute,
            "Memoize the least remaining tour cost by current node and set of unvisited nodes. When that set is empty add the return edge.",
        )

    if i == 23:
        n = 8
        h = 3 + v % 4
        offsets = r.sample(range(2 * n), 3)
        source = "(" * h + ")" * h + "()" * (n - h)
        rules = {j: source[j] for j in offsets}

        @lru_cache(None)
        def count(j, balance, hit):
            if not 0 <= balance <= h:
                return 0
            if j == 2 * n:
                return int(hit and balance == 0)
            return sum(
                count(j + 1, balance + step, hit or balance + step == h)
                for step, c in [(1, "("), (-1, ")")]
                if rules.get(j, c) == c
            )

        def valid(pos):
            if any((j in pos) != (c == "(") for j, c in rules.items()):
                return False
            levels = list(accumulate(1 if j in pos else -1 for j in range(2 * n)))
            return min(levels) >= 0 and max(levels) == h

        pattern = "".join(rules.get(j, "?") for j in range(2 * n))
        return _answer(
            "Bounded stack completions",
            f"In {pattern} replace each ? independently by ( or ). Count completions where every prefix has at least as many opens as closes, totals match, and the largest excess of opens over closes is exactly {h}.",
            count(0, 0, False),
            sum(valid(p) for p in combinations(range(2 * n), n)),
            "Track position, current stack depth and whether the target was reached. Discard negative depths and depths above the target. Accept only final depth zero with the target reached.",
        )

    if i == 24:
        cap = 15 + v % 5
        items = draw(9, 4, 12)
        dp = [(1, 0)]
        for mask in range(1, 1 << len(items)):
            choices = []
            for j, x in enumerate(items):
                if mask & (1 << j):
                    used, last = dp[mask ^ (1 << j)]
                    choices.append(
                        (used, last + x) if last + x <= cap else (used + 1, x)
                    )
            dp.append(min(choices))

        def pack(xs, loads):
            if not xs:
                return len(loads)
            options = [pack(xs[1:], loads + [xs[0]])]
            for j, w in enumerate(loads):
                if w + xs[0] <= cap and w not in loads[:j]:
                    options.append(
                        pack(xs[1:], loads[:j] + [w + xs[0]] + loads[j + 1 :])
                    )
            return min(options)

        return _answer(
            "Packing indivisible jobs",
            f"Indivisible jobs weigh {items}. A container holds at most {cap} weight units. You may reorder the jobs and choose arbitrary groups. Each job must be placed once. What is the minimum number of containers?",
            dp[-1][0],
            pack(sorted(items, reverse=True), []),
            "For each subset minimize the pair (containers used, load of the last container) lexicographically. Try each possible final item, opening another container only if required.",
        )
    raise ValueError("Unknown algorithm family")


def _coding(i, r, v):
    def task(title, source, change, value, check, explanation):
        prompt = (
            "Trace this Python 3.12 program exactly as written.\n\n"
            + source.strip()
            + "\n\n"
            + change
        )
        return _answer(title, prompt, value, check, explanation)

    def draw(n, lo, hi):
        return [r.randint(lo, hi) for _ in range(n)]

    if i == 0:
        from math import comb

        n, k = 7 + v, 3 + v % 4

        def paths(shared):
            d = (
                [[0] * (k + 1)] * (n + 1)
                if shared
                else [[0] * (k + 1) for _ in range(n + 1)]
            )
            d[0][0] = 1
            for row in range(1, n + 1):
                d[row][0] = 1
                for col in range(1, k + 1):
                    d[row][col] = d[row - 1][col] + d[row - 1][col - 1]
            return d[n][k]

        return task(
            "Aliased dynamic-programming rows",
            f"""
n, k = {n}, {k}
d = [[0]*(k+1)]*(n+1)
d[0][0] = 1
for row in range(1, n+1):
    d[row][0] = 1
    for col in range(1, k+1):
        d[row][col] = d[row-1][col] + d[row-1][col-1]
print(d[n][k])""",
            "Then replace row allocation by a comprehension creating n+1 independent zero-filled rows. Return [original print, modified print].",
            [paths(True), paths(False)],
            [comb(n + k - 1, k), comb(n, k)],
            "Sharing rows means every left neighbor is already updated, giving combinations with repetition. Separate rows compute ordinary Pascal coefficients.",
        )

    if i == 1:
        xs = draw(6, 1, 14)
        xs[-1] = 17 + v
        args = draw(6, 2, 11)

        def total(fix):
            funcs = []
            for x in xs:
                if fix:
                    funcs.append(lambda t, x=x: x * t + x * x)
                else:
                    funcs.append(lambda t: x * t + x * x)  # noqa: B023 -- intentional late binding
            return sum(f(t) for f, t in zip(funcs, args))

        return task(
            "Delayed callback binding",
            f"""
def build(values):
    callbacks = []
    for x in values:
        callbacks.append(lambda t: x*t + x*x)
    return callbacks
fs = build({xs})
print(sum(f(t) for f, t in zip(fs, {args})))""",
            "Replace the lambda header by lambda t, x=x to capture each x. Return [original print, modified print].",
            [total(False), total(True)],
            [
                xs[-1] * (sum(args) + len(xs) * xs[-1]),
                sum(x * (t + x) for x, t in zip(xs, args)),
            ],
            "The original closures share a single binding after the loop. A default parameter evaluates the value separately at each definition.",
        )

    if i == 2:
        target = r.randint(5, 14)
        a = sorted(draw(16, 1, 20) + [target] * (v % 4 + 2))

        def search(upper):
            lo, hi = 0, len(a)
            visits = []
            while lo < hi:
                j = (lo + hi) // 2
                visits.append(j)
                if a[j] < target or (upper and a[j] == target):
                    lo = j + 1
                else:
                    hi = j
            return [lo, len(visits)]

        def levels(first, last, rank):
            if first == last:
                return 0
            sep = (first + last) // 2
            return 1 + (
                levels(first, sep, rank) if rank <= sep else levels(sep + 1, last, rank)
            )

        bounds = [bisect_right(a, target), bisect_left(a, target)]
        return task(
            "Insertion point and comparison budget",
            f"""
a, target = {a}, {target}
lo, hi, visits = 0, len(a), 0
while lo < hi:
    j = (lo+hi)//2
    visits += 1
    if a[j] <= target:
        lo = j+1
    else:
        hi = j
print(lo, visits)""",
            "Change only the target comparison from <= to <. Return [original index, original visits, new index, new visits].",
            search(True) + search(False),
            [x for b in bounds for x in (b, levels(0, len(a), b))],
            "The inclusive branch searches for the upper bound. The strict branch searches for the lower bound. The depth of each insertion position in the midpoint decision tree gives the visit count.",
        )

    if i == 3:
        a = draw(9, 1, 5)
        a[1:3] = [5, 5]
        k = 5 + v % 4
        pairs = list(enumerate(a))
        buggy = sorted(pairs, key=lambda t: (t[1], t[0]), reverse=True)
        fixed = sorted(pairs, key=lambda t: -t[1])

        def checksum(seq):
            return sum(j * t[0] for j, t in enumerate(seq[:k], 1))

        def by_group(reverse):
            order = []
            for score in range(max(a), 0, -1):
                tied = [j for j, x in pairs if x == score]
                order.extend(tied[::-1] if reverse else tied)
            return sum((j + 1) * order[j] for j in range(k))

        return task(
            "Reversed tuple tie breaker",
            f"""
rows = list(enumerate({a}))
rows.sort(key=lambda pair: (pair[1], pair[0]), reverse=True)
print(sum(rank * j for rank, (j, x) in enumerate(rows[:{k}], 1)))""",
            "Change the sort so it ranks scores from largest to smallest and preserves original order among equal scores. Return [original checksum, stable-tie checksum].",
            [checksum(buggy), checksum(fixed)],
            [by_group(True), by_group(False)],
            "A descending tuple reverses the index tie breaker as well. Expand score groups in descending order with opposite index orders and apply the rank weights to the requested prefix.",
        )

    if i == 4:
        weights = [2] + draw(5, 3, 8)
        values = [11] + draw(5, 4, 13)
        cap = 12 + v

        def best(descending):
            dp = [0] * (cap + 1)
            for w, g in zip(weights, values):
                for t in range(cap, w - 1, -1) if descending else range(w, cap + 1):
                    dp[t] = max(dp[t], dp[t - w] + g)
            return dp[-1]

        @lru_cache(None)
        def refill(c):
            return max(
                [0] + [g + refill(c - w) for w, g in zip(weights, values) if w <= c]
            )

        once = max(
            sum(g for w, g in s)
            for s in _subsets(list(zip(weights, values)))
            if sum(w for w, g in s) <= cap
        )
        return task(
            "Unintended repeated item use",
            f"""
capacity = {cap}
dp = [0]*(capacity+1)
for w, gain in zip({weights}, {values}):
    for c in range(w, capacity+1):
        dp[c] = max(dp[c], dp[c-w]+gain)
print(dp[capacity])""",
            "Replace the inner range with range(capacity, w-1, -1). Return [original print, revised print].",
            [best(False), best(True)],
            [refill(cap), once],
            "Ascending iteration can reuse the current item in the same pass. Descending iteration reads only prior-item states, limiting every item to one use.",
        )

    if i == 5:
        labels = r.sample(range(9), 9)
        pairs = [
            (labels[a], labels[b])
            for a, b in [(0, 1), (1, 2), (3, 4), (4, 5), (0, 3), (6, 7), (7, 8), (6, 5)]
        ]

        def sizes(correct):
            parent = list(range(9))

            def find(j):
                while parent[j] != j:
                    j = parent[j]
                return j

            for a, b in pairs:
                parent[find(a) if correct else a] = find(b)
            return [len(set(map(find, parent))), sum(j * find(j) for j in range(9))]

        x = labels
        roots = [x[5], x[2], x[2], x[5], x[5], x[5], x[5], x[8], x[8]]
        return task(
            "Relinking an internal union-find node",
            f"""
parent = list(range(9))
def find(j):
    while parent[j] != j:
        j = parent[j]
    return j
for a, b in {pairs}:
    parent[a] = find(b)
print(len(set(find(j) for j in range(9))),
      sum(j * find(j) for j in range(9)))""",
            "Change the assignment to parent[find(a)] = find(b). Return [old root count, old sum, new root count, new sum].",
            sizes(False) + sizes(True),
            [3, sum(a * b for a, b in zip(x, roots)), 1, 36 * x[5]],
            "Following parent links shows which earlier connections were severed by assigning a nonroot. Reassigning the root retains each connected component and eventually unites all nodes.",
        )

    if i == 6:
        a = draw(12, 1, 15)
        p = 4 + v
        a[2:4] = [p, p + 1]
        a[1] = 1
        current = a.copy()
        j = 0
        while j < len(current):
            if current[j] >= p:
                current.pop(j)
            j += 1
        kept = []
        skip = False
        for x in a:
            if skip or x < p:
                kept.append(x)
                skip = False
            else:
                skip = True
        fixed = [x for x in a if x < p]
        return task(
            "Skipping a shifted list entry",
            f"""
a = {a}
j = 0
while j < len(a):
    if a[j] >= {p}:
        a.pop(j)
    j += 1
print(len(a), sum(a))""",
            "Now increment j only when no element was removed. Return [old length, old sum, new length, new sum].",
            [len(current), sum(current), len(fixed), sum(fixed)],
            [
                len(kept),
                sum(kept),
                sum(x < p for x in a),
                sum(a) - sum(x for x in a if x >= p),
            ],
            "After a removal the original loop skips the next original element, keeping it unconditionally. The revised loop removes every value meeting the threshold.",
        )

    if i == 7:
        a, b, c = r.sample(range(10, 100), 3)

        def walk(n, seen=[]):  # noqa: B006 -- the exercise models a shared default
            if n:
                seen.append(n)
                walk(n // 2, seen)
            return seen

        x, y, z = walk(a), walk(b), walk(c)

        def binary_ancestors(n):
            return [n >> k for k in range(n.bit_length())]

        checks = list(map(binary_ancestors, (a, b, c)))
        joined = [item for group in checks for item in group]
        return task(
            "Recursive accumulator lifetime",
            f"""
def walk(n, seen=[]):
    if n:
        seen.append(n)
        walk(n//2, seen)
    return seen
x, y, z = walk({a}), walk({b}), walk({c})
print(len(x), sum(y), z[-2])""",
            "Modify only the three top-level calls, passing a fresh empty list to each as the second argument. Return the three original numbers followed by the three modified numbers.",
            [
                len(x),
                sum(y),
                z[-2],
                len(walk(a, [])),
                sum(walk(b, [])),
                walk(c, [])[-2],
            ],
            [
                len(joined),
                sum(joined),
                joined[-2],
                len(checks[0]),
                sum(checks[1]),
                checks[2][-2],
            ],
            "Repeated integer halving gives the positive binary right shifts. The shared default makes all three references point at their concatenation. Fresh accumulators isolate each chain.",
        )

    if i == 8:
        nums = draw(6, 1, 250)
        start = 11 + v

        def fold(fix):
            acc = start
            for x in nums:
                acc = ((acc << 1) ^ x) & 255 if fix else (acc << 1) ^ x & 255
            return acc

        n = len(nums)
        parity = sum(
            (
                sum(
                    (t >> (j - n + k)) & 1
                    for k, t in enumerate([start] + nums)
                    if j >= n - k
                )
                % 2
            )
            << j
            for j in range(n + 8)
        )
        return task(
            "Masking a rolling checksum",
            f"""
state = {start}
for x in {nums}:
    state = (state << 1) ^ x & 255
print(state)""",
            "Replace the assignment with state = ((state << 1) ^ x) & 255. Return [original print, revised print].",
            [fold(False), fold(True)],
            [parity, parity % 256],
            "Bitwise AND binds more tightly than XOR. Compute each final bit as the parity of all shifted contributions. Masking the whole result retains only the low eight bits.",
        )

    if i == 9:
        values = draw(9, -31, 32)
        d = 3 + v
        values[1] = -d - 1

        def trace(truncate):
            q = [int(x / d) if truncate else x // d for x in values]
            residual = [x - t * d for x, t in zip(values, q)]
            return [sum((j + 1) * t for j, t in enumerate(q)), sum(residual)]

        def verify(truncate):
            residuals = [
                (x % d if x >= 0 or not truncate else -((-x) % d)) for x in values
            ]
            quotients = [(x - z) // d for x, z in zip(values, residuals)]
            return [
                sum(quotients[j] * (j + 1) for j in range(len(values))),
                sum(residuals),
            ]

        return task(
            "Signed integer port",
            f"""
values, d = {values}, {d}
quotients = [x//d for x in values]
print(sum(j*q for j, q in enumerate(quotients, 1)),
      sum(x-d*q for x, q in zip(values, quotients)))""",
            "In a port, each division truncates toward zero instead of flooring. Return [Python weighted sum, Python residual sum, port weighted sum, port residual sum].",
            trace(False) + trace(True),
            verify(False) + verify(True),
            "A negative nonmultiple has a nonnegative floor remainder and a negative truncation remainder. Recover the two quotients from dividend minus remainder divided by d.",
        )

    if i == 10:
        a = draw(14, 1, 19)
        ranges = [tuple(sorted(r.sample(range(len(a)), 2))) for _ in range(6)]
        prefix = [0, *accumulate(a)]
        old = [prefix[t] - prefix[s] for s, t in ranges]
        new = [prefix[t + 1] - prefix[s] for s, t in ranges]
        return task(
            "Inclusive range contract",
            f"""
p = [0]
for x in {a}:
    p.append(p[-1]+x)
totals = [p[b]-p[a] for a, b in {ranges}]
print(sum(totals), max(totals))""",
            "The specification calls for both zero-based endpoints to be included in each range. Return [printed sum, printed maximum, corrected sum, corrected maximum].",
            [sum(old), max(old), sum(new), max(new)],
            [
                sum(sum(a[s:t]) for s, t in ranges),
                max(sum(a[s:t]) for s, t in ranges),
                sum(sum(a[s : t + 1]) for s, t in ranges),
                max(sum(a[s : t + 1]) for s, t in ranges),
            ],
            "The leading zero makes p[b] the total strictly before index b. Add the missing final element in every range before recomputing the total and maximum.",
        )

    if i == 11:
        a, b, c, d, e, f = draw(6, 1, 9)
        b += 10
        tokens = [a, b, "-", c, "*", d, e, "+", f, "*", "-"]

        def run(original):
            stack = []
            for t in tokens:
                if isinstance(t, int):
                    stack.append(t)
                else:
                    x, y = stack.pop(), stack.pop()
                    stack.append(
                        {"+": x + y, "-": x - y if original else y - x, "*": x * y}[t]
                    )
            return stack[0]

        return task(
            "Postfix operand order",
            f"""
stack = []
for t in {tokens}:
    if isinstance(t, int):
        stack.append(t)
    else:
        x, y = stack.pop(), stack.pop()
        stack.append({{"+": x+y, "-": x-y, "*": x*y}}[t])
print(stack[0])""",
            "In standard postfix evaluation the second popped value is the left operand. Return [printed integer, correct postfix value].",
            [run(True), run(False)],
            [(d + e) * f - (b - a) * c, (a - b) * c - (d + e) * f],
            "The original subtraction reverses operands twice in the expression tree. Multiplication and addition are insensitive to operand order.",
        )

    if i == 12:
        data = [r.randrange(1, 127), r.randrange(128, 256), *draw(6, 0, 255)]

        def words(order):
            return [
                int.from_bytes(bytes(data[j : j + 2]), order, signed=True)
                for j in range(0, len(data), 2)
            ]

        def signed(high, low):
            return (high - 256 if high >= 128 else high) * 256 + low

        return task(
            "Decoding signed packets",
            f"""
packet = bytes({data})
print([int.from_bytes(packet[i:i+2], "big", signed=True)
       for i in range(0, len(packet), 2)])""",
            "The protocol actually uses signed 16-bit little-endian words. Return one flat list containing the four printed values followed by the four correct protocol values in packet order.",
            words("big") + words("little"),
            [signed(a, b) for a, b in zip(data[::2], data[1::2])]
            + [signed(b, a) for a, b in zip(data[::2], data[1::2])],
            "Treat the high byte as a signed eight-bit integer and multiply it by 256 before adding the unsigned low byte. Swap roles within each pair for the actual protocol.",
        )

    if i == 13:
        a, b, c, d, e, f, g = (
            r.randint(lo, hi)
            for lo, hi in [(15, 24), (2, 4), (2, 4), (9, 11), (2, 4), (1, 3), (2, 5)]
        )
        graph = [
            [(1, a), (2, b)],
            [(3, c), (4, d)],
            [(1, e), (3, 14 + v)],
            [(4, f)],
            [(5, g)],
            [],
        ]

        def explore(mark_on_push):
            pending = [(0, 0)]
            seen = {0} if mark_on_push else set()
            while pending:
                cost, j = heappop(pending)
                if not mark_on_push:
                    if j in seen:
                        continue
                    seen.add(j)
                if j == 5:
                    return cost
                for t, w in graph[j]:
                    if t not in seen:
                        if mark_on_push:
                            seen.add(t)
                        heappush(pending, (cost + w, t))

        def every_path(j):
            if j == 5:
                return [0]
            return [w + k for t, w in graph[j] for k in every_path(t)]

        return task(
            "Settling nodes on discovery",
            f"""
from heapq import heappush, heappop
adj = {graph}
seen = {{0}}
heap = [(0, 0)]
while heap:
    cost, u = heappop(heap)
    if u == 5:
        print(cost)
        break
    for nxt, weight in adj[u]:
        if nxt not in seen:
            seen.add(nxt)
            heappush(heap, (cost+weight, nxt))""",
            "Each pair is a directed neighbor and positive edge weight. Return [program output, true shortest distance from 0 to 5].",
            [explore(True), explore(False)],
            [
                (a + d + g if a <= b + 14 + v else b + 14 + v + f + g),
                min(every_path(0)),
            ],
            "Node 1 is locked in with a high cost at the start. Node 3 first receives its cost from node 2. The first of nodes 1 and 3 to be popped locks node 4. A correct search settles vertices only when a least-cost entry is popped.",
        )

    if i == 14:
        target = 38 + v
        a, b = r.sample(range(2, 11), 2)
        nums = [
            a,
            *draw(1 + v % 4, 12, 15),
            target - a,
            b,
            *draw(1 + v // 3, 12, 15),
            target - b,
        ]

        def first(fix):
            seen = {}
            for j, x in enumerate(nums):
                idx = seen.get(target - x)
                if idx is not None if fix else bool(idx):
                    return [idx, j]
                seen[x] = j

        pairs = sorted(
            (
                [j, t]
                for j, t in combinations(range(len(nums)), 2)
                if nums[j] + nums[t] == target
            ),
            key=lambda s: s[::-1],
        )
        return task(
            "A missing pair at index zero",
            f"""
target = {target}
seen = {{}}
for j, x in enumerate({nums}):
    index = seen.get(target-x)
    if index:
        print(index, j)
        break
    seen[x] = j""",
            "Change the branch to if index is not None. Return the two original indices followed by the two revised indices, all zero-based.",
            first(False) + first(True),
            next(p for p in pairs if p[0] != 0) + pairs[0],
            "Lookup can return a valid index of zero. A truth test discards that hit and continues until a later nonzero index matches.",
        )

    if i == 15:
        a, b, c = draw(7, 1, 7), draw(4, 1, 7), draw(6, 1, 7)

        def convolve(xs, ys):
            out = [0] * (len(xs) + len(ys) - 1)
            for j, x in enumerate(xs):
                for t, y in enumerate(ys):
                    out[j + t] += x * y
            return out

        prod_ab = convolve(a, b)
        current = [x + y for x, y in zip(prod_ab, c)]
        intended = [x + (c[j] if j < len(c) else 0) for j, x in enumerate(prod_ab)]

        def direct(n):
            return sum(
                x * y for j, x in enumerate(a) for k, y in enumerate(b) if j + k == n
            ) + (c[n] if n < len(c) else 0)

        return task(
            "Truncated polynomial accumulator",
            f"""
a, b, c = {a}, {b}, {c}
d = [0]*(len(a)+len(b)-1)
for i, x in enumerate(a):
    for j, y in enumerate(b):
        d[i+j] += x*y
out = [p+q for p, q in zip(d, c)]
print(len(out), sum(out), out[-1])""",
            "Inputs are polynomial coefficient lists in ascending order of degree. The intended result is a*b+c with absent coefficients treated as zero. Return [printed length, printed sum, printed final coefficient, correct length, correct sum, correct final coefficient].",
            [
                len(current),
                sum(current),
                current[-1],
                len(intended),
                sum(intended),
                intended[-1],
            ],
            [
                len(c),
                sum(map(direct, range(len(c)))),
                direct(len(c) - 1),
                len(a) + len(b) - 1,
                sum(a) * sum(b) + sum(c),
                a[-1] * b[-1],
            ],
            "zip stops at the shorter list. For the true coefficient sum, evaluate both input polynomials and the addend at one. The leading term comes from the two highest degrees in the product.",
        )

    if i == 16:
        n = 12 + v
        step = 3 + v % 3

        def trace(caching):
            calls = 0
            memo = {}

            def f(j):
                nonlocal calls
                calls += 1
                if j <= 0:
                    return int(j == 0)
                if j not in memo or not caching:
                    memo[j] = f(j - 1) + f(j - step)
                return memo[j]

            return [f(n), calls]

        from math import comb

        ways = sum(comb(n - (step - 1) * j, j) for j in range(n // step + 1))
        internal = sum(
            comb(k - (step - 1) * j, j) for k in range(n) for j in range(k // step + 1)
        )
        return task(
            "Recursion and cache-hit work",
            f"""
calls, memo = 0, {{}}
def f(j):
    global calls
    calls += 1
    if j <= 0:
        return int(j == 0)
    if j not in memo:
        memo[j] = f(j-1) + f(j-{step})
    return memo[j]
print(f({n}), calls)""",
            "Then start fresh and replace if j not in memo with if True. Count every function entry, including base cases and cache hits. Return [original result, original calls, uncached result, uncached calls].",
            trace(True) + trace(False),
            [ways, 1 + 2 * n, ways, 1 + 2 * internal],
            "Each ordered decomposition gives a path to zero. Every positive input expands once with caching. Without caching, count all ordered decompositions of smaller consumed amounts. Each expansion contributes exactly two child calls.",
        )

    if i == 17:
        letters = r.sample(list("ABCDEFGH"), 6)
        s = "".join(letters[j] for j in [0, 1, 1, 0, 2, 3, 4, 5, 2, 3])
        # Alter a suffix while keeping the initial backwards jump.
        s += "".join(r.choices(letters, k=3))

        def window(fix):
            left = 0
            seen = {}
            best = 0
            for j, c in enumerate(s):
                if c in seen:
                    left = max(left, seen[c] + 1) if fix else seen[c] + 1
                seen[c] = j
                best = max(best, j - left + 1)
            return best

        starts = [0]
        for j, c in enumerate(s):
            starts.append(s.rfind(c, 0, j) + 1 if c in s[:j] else starts[-1])
        brute = max(
            b - a
            for a, b in combinations(range(len(s) + 1), 2)
            if len(set(s[a:b])) == b - a
        )
        return task(
            "Backward jump in a sliding window",
            f"""
text = "{s}"
left, best, seen = 0, 0, {{}}
for j, c in enumerate(text):
    if c in seen:
        left = seen[c]+1
    seen[c] = j
    best = max(best, j-left+1)
print(best)""",
            "The intended value is the length of the longest contiguous substring with no repeated character. Return [printed length, true length].",
            [window(False), window(True)],
            [max(j - k for j, k in enumerate(starts)), brute],
            "After a repeat the new left boundary must never precede the current one. The buggy loop forgets previous exclusions when it encounters a character last seen before the active window.",
        )

    if i == 18:
        nums = draw(8, 1, 35)
        work = nums.copy()
        for j in range(1, len(work) - 1):
            work[j] = (work[j - 1] + 2 * work[j] + work[j + 1]) // 4
        modified = nums.copy()
        for j in range(1, len(nums) - 1):
            modified[j] = (nums[j - 1] + 2 * nums[j] + nums[j + 1]) // 4

        @lru_cache(None)
        def actual(j):
            return (
                nums[j] if j == 0 else (actual(j - 1) + 2 * nums[j] + nums[j + 1]) // 4
            )

        proper = [sum((a, b, b, c)) // 4 for a, b, c in zip(nums, nums[1:], nums[2:])]
        return task(
            "In-place smoothing feedback",
            f"""
a = {nums}
for j in range(1, len(a)-1):
    a[j] = (a[j-1] + 2*a[j] + a[j+1]) // 4
print(a[4], sum(a))""",
            "Consider a corrected implementation where every right-hand side reads the original values and both endpoints remain unchanged. Return [original index-4 value, original total, corrected index-4 value, corrected total].",
            [work[4], sum(work), modified[4], sum(modified)],
            [
                actual(4),
                sum(map(actual, range(len(nums) - 1))) + nums[-1],
                proper[3],
                nums[0] + sum(proper) + nums[-1],
            ],
            "The original recurrence uses the already filtered left neighbor. In the corrected version evaluate each weighted triple independently before combining it with unchanged endpoints.",
        )

    if i == 19:
        p = draw(11, 1, 9)
        p[4:6] = [10, 10]

        def spans(collapse_equal):
            stack = []
            lengths = []
            for j, x in enumerate(p):
                while stack and (
                    p[stack[-1]] < x or (collapse_equal and p[stack[-1]] == x)
                ):
                    stack.pop()
                lengths.append(j - stack[-1] if stack else j + 1)
                stack.append(j)
            return [sum(lengths), max(lengths)]

        def brute(allow_equal):
            sizes = []
            for j, x in enumerate(p):
                t = j - 1
                while t >= 0 and (p[t] <= x if allow_equal else p[t] < x):
                    t -= 1
                sizes.append(j - t)
            return [sum(sizes), max(sizes)]

        return task(
            "Equal prices on a monotone stack",
            f"""
p = {p}
s, span = [], []
for j, x in enumerate(p):
    while s and p[s[-1]] < x:
        s.pop()
    span.append(j - s[-1] if s else j+1)
    s.append(j)
print(sum(span), max(span))""",
            "Change the while comparison from < to <=. Return [original sum, original maximum, revised sum, revised maximum].",
            spans(False) + spans(True),
            brute(False) + brute(True),
            "For each price locate the closest prior price at least as large, then repeat using a strict greater-than boundary. Sum the distances and take their maxima.",
        )

    if i == 20:
        order = r.sample(range(1, 11), 10)
        tree = {
            0: order[:3],
            order[0]: order[3:5],
            order[1]: order[5:8],
            order[3]: [order[8]],
            order[7]: [order[9]],
        }

        def traverse(reverse):
            stack = [(0, False)]
            out = []
            while stack:
                j, exit_node = stack.pop()
                if exit_node:
                    out.append(j)
                else:
                    stack.append((j, True))
                    children = tree.get(j, [])
                    for t in children[::-1] if reverse else children:
                        stack.append((t, False))
            return out

        def recurse(j, backwards):
            children = tree.get(j, [])
            return [
                item
                for t in children[:: -1 if backwards else 1]
                for item in recurse(t, backwards)
            ] + [j]

        return task(
            "Postorder stack scheduling",
            f"""
tree = {tree}
stack, out = [(0, False)], []
while stack:
    j, exiting = stack.pop()
    if exiting:
        out.append(j)
    else:
        stack.append((j, True))
        for t in tree.get(j, []):
            stack.append((t, False))
print(out)""",
            "The intended postorder must respect each parent's child list from left to right. Return a flat array of the eleven printed nodes followed by the eleven intended postorder nodes.",
            traverse(False) + traverse(True),
            recurse(0, True) + recurse(0, False),
            "Exit markers defer each parent until after its descendants. A last-in-first-out stack visits children in reverse push order. Reverse the child pushes to obtain the intended order.",
        )

    if i == 21:
        nums = r.sample(range(1, 70), 8)
        target = r.sample(range(8), 8)
        work = nums.copy()
        fixed = nums.copy()
        for j, t in enumerate(target):
            work[t] = work[j]
            fixed[t] = nums[j]
        inverse = [target.index(j) for j in range(len(nums))]

        def origin(j, cut):
            src = inverse[j]
            return j if src >= cut else origin(src, src)

        return task(
            "Overwriting a scatter permutation",
            f"""
a = {nums}
dest = {target}
for j, t in enumerate(dest):
    a[t] = a[j]
print(a)""",
            "A simultaneous scatter would copy each original a[j] into dest[j] without overwriting unread inputs. Return the eight printed values followed by the eight simultaneous-scatter values as one flat array.",
            work + fixed,
            [nums[origin(j, len(nums))] for j in range(len(nums))]
            + [nums[j] for j in inverse],
            "Trace each destination back through earlier writes only. For a simultaneous scatter every destination instead reads its unique source from the original array.",
        )

    if i == 22:
        amounts = draw(7, 2, 12)
        rates = draw(7, 1, 6)

        def scores(copies):
            state = {"count": 0, "total": 0}
            history = []
            for q, p in zip(amounts, rates):
                state["count"] += q
                state["total"] += q * p
                history.append(state.copy() if copies else state)
            return [
                sum(row["count"] for row in history),
                sum(row["total"] for row in history),
            ]

        costs = [q * p for q, p in zip(amounts, rates)]
        n = len(costs)
        return task(
            "Mutable transaction snapshots",
            f"""
state = dict(count=0, total=0)
history = []
for q, p in zip({amounts}, {rates}):
    state["count"] += q
    state["total"] += q*p
    history.append(state)
print(sum(x["count"] for x in history), sum(x["total"] for x in history))""",
            "Replace history.append(state) with history.append(state.copy()). Return [original quantity sum, original cost sum, revised quantity sum, revised cost sum].",
            scores(False) + scores(True),
            [
                n * sum(amounts),
                n * sum(costs),
                sum((n - j) * q for j, q in enumerate(amounts)),
                sum((n - j) * z for j, z in enumerate(costs)),
            ],
            "All original entries refer to the final state. With independent snapshots, each transaction contributes to its own entry and every later entry.",
        )

    if i == 23:
        root = 30 + v
        a = [root, root - 10, root + 10, root - 16, root + 3, root - 4, root + 18]
        a.extend(draw(8, root - 24, root + 24))

        def local(j):
            return j == 0 or (
                a[j] < a[(j - 1) // 2] if j % 2 else a[j] > a[(j - 1) // 2]
            )

        def count(j, low, high):
            if j >= len(a):
                return 0
            return (
                int(low < a[j] < high)
                + count(2 * j + 1, low, min(high, a[j]))
                + count(2 * j + 2, max(low, a[j]), high)
            )

        def checks(original):
            j = original
            res = []
            while j:
                parent = (j - 1) // 2
                res.append(
                    a[original] < a[parent] if j % 2 else a[original] > a[parent]
                )
                j = parent
            return res

        edges = [checks(original) for original in range(len(a))]
        return task(
            "Local versus ancestral ordering",
            f"""
a = {a}
ok = 1
for j in range(1, len(a)):
    parent = (j-1)//2
    ok += a[j] < a[parent] if j%2 else a[j] > a[parent]
print(ok)""",
            "The list is a complete binary tree with root 0 and children 2j+1, 2j+2. Under the full rule each node must be strictly below every ancestor whose left subtree contains it and strictly above every ancestor whose right subtree contains it. Check each node independently, even when an ancestor itself fails. Count the root as valid. Return [printed count, full-rule count].",
            [sum(map(local, range(len(a)))), count(0, -(10**6), 10**6)],
            [1 + sum(s[0] for s in edges[1:]), sum(map(all, edges))],
            "The loop checks only the parent. For full ancestral ordering propagate the strongest lower and upper limits along each path and test the node against both.",
        )

    if i == 24:
        cap = 4 + v % 4
        operations = (
            draw(cap, 1, 15)
            + [0, 0]
            + draw(2, 1, 15)
            + [0] * (cap + 1)
            + draw(2, 1, 15)
            + [0]
        )
        q = [0] * cap
        head = tail = 0
        result = []
        for x in operations:
            if x:
                q[tail] = x
                tail = (tail + 1) % cap
            else:
                if head == tail:
                    result.append(-1)
                else:
                    result.append(q[head])
                    head = (head + 1) % cap
        # The initial full queue is mistaken for an empty one. Two further
        # writes are the only readable elements before the last two pushes.
        first, second, last = (
            operations[:cap],
            operations[cap + 2 : cap + 4],
            operations[-3:-1],
        )
        expected = [-1, -1] + second + [-1] * (cap - 1) + [last[0]]
        fixed = deque()
        outputs = []
        for x in operations:
            if x:
                fixed.append(x)
            else:
                outputs.append(fixed.popleft() if fixed else -1)
        return task(
            "Ambiguous circular-buffer state",
            f"""
q = [0]*{cap}
head = tail = 0
out = []
for x in {operations}:
    if x:
        q[tail] = x
        tail = (tail+1) % len(q)
    elif head == tail:
        out.append(-1)
    else:
        out.append(q[head])
        head = (head+1) % len(q)
print(out)""",
            "A positive input enqueues and zero requests a dequeue. A correct queue returns -1 only if actually empty. Inputs never exceed the true capacity. Return the printed outputs followed by correct FIFO outputs, concatenated as one flat list.",
            result + outputs,
            expected + first + second + [-1, last[0]],
            "A full ring has equal head and tail indices, just like an empty ring. Follow the two overwritten slots after the false empty reads. A separate size counter or a FIFO trace disambiguates the states.",
        )
    raise ValueError("Unknown coding family")


def generate(cat: str, i: int, v: int) -> dict:
    """Return a checked base task (v=0) or one of ten checked variants."""
    if cat not in ("algorithms", "coding") or not 0 <= i < 25 or not 0 <= v <= 10:
        raise ValueError("Invalid category, family or variant")
    if cat == "algorithms":
        return _algorithms(i, Random(2026 + 100917 * i + v), v)
    return _coding(i, Random(41 + 100917 * i + v), v)


def validate():
    import json

    prompts = set()
    titles = set()
    for cat in ("algorithms", "coding"):
        for i in range(25):
            outcomes = set()
            for v in range(11):
                q = generate(cat, i, v)
                if q["prompt"] in prompts:
                    raise AssertionError((cat, i, v, "duplicate task"))
                prompts.add(q["prompt"])
                if cat == "coding":
                    import ast

                    ast.parse(q["prompt"].split("\n\n")[1])
                    e = q["expected"]
                    middle = len(e) // 2
                    if e[:middle] == e[middle:]:
                        raise AssertionError((cat, i, v, "change unobservable"))
                outcomes.add(json.dumps(q["expected"]))
                titles.add(q["title"])
                if q != generate(cat, i, v):
                    raise AssertionError((cat, i, v, "nondeterministic task"))
            if len(outcomes) < 2:
                raise AssertionError((cat, i, "degenerate answer family"))
    if len(titles) != 50 or len(prompts) != 550:
        raise AssertionError("Incomplete bank")
    return {"base": len(titles), "variants": len(prompts) - len(titles)}


if __name__ == "__main__":
    print(validate())
