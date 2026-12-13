"""SQLite exercises. The promised result must hold on a family of unseen inputs."""

import sqlite3, random, re, collections, time, itertools
from contextlib import closing

SCHEMA = """CREATE TABLE team(id INTEGER PRIMARY KEY, region TEXT NOT NULL);
CREATE TABLE job(id INTEGER PRIMARY KEY, owner INTEGER REFERENCES team(id), day INTEGER NOT NULL, pts INTEGER);"""


def data(v):
    rng = random.Random(932 + v)
    teams = [(i, rng.choice(["W", "E", "N"])) for i in range(1, 11)]
    jobs = [
        (
            i,
            rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, None]),
            rng.randint(1, 14),
            rng.choice([None, -2, 0, 1, 1, 3, 4, 8, 10, 12]),
        )
        for i in range(1, 76)
    ]
    return teams, jobs


def execute(sql, v):
    if len(sql) > 4096 or not re.match(r"(?is)^\s*(?:select|with)\b", sql):
        raise ValueError("One SELECT required")
    with closing(sqlite3.connect(":memory:", cached_statements=0)) as db:
        db.executescript(SCHEMA)
        t, j = data(v)
        db.executemany("insert into team values(?,?)", t)
        db.executemany("insert into job values(?,?,?,?)", j)
        db.executescript(
            "PRAGMA temp_store=MEMORY; PRAGMA trusted_schema=OFF; PRAGMA query_only=ON;"
        )
        if hasattr(db, "enable_load_extension"):
            db.enable_load_extension(False)
        for code, n in [
            (sqlite3.SQLITE_LIMIT_LENGTH, 8192),
            (sqlite3.SQLITE_LIMIT_SQL_LENGTH, 4096),
            (sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 32),
            (sqlite3.SQLITE_LIMIT_ATTACHED, 0),
            (sqlite3.SQLITE_LIMIT_VDBE_OP, 4000),
            (sqlite3.SQLITE_LIMIT_COMPOUND_SELECT, 8),
            (sqlite3.SQLITE_LIMIT_COLUMN, 20),
            (sqlite3.SQLITE_LIMIT_LIKE_PATTERN_LENGTH, 100),
        ]:
            db.setlimit(code, n)

        def authorize(op, a, b, schema, src):
            ok = (
                op == sqlite3.SQLITE_SELECT
                or op == sqlite3.SQLITE_READ
                and a in ("team", "job")
                or op == sqlite3.SQLITE_FUNCTION
                and (b or "").lower()
                in "sum avg min max count row_number dense_rank rank lag lead first_value last_value coalesce ifnull total round abs nullif iif cast".split()
            )
            return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY

        db.set_authorizer(authorize)
        deadline = time.monotonic() + 0.08
        fuel = iter(range(600))
        db.set_progress_handler(
            lambda: int(time.monotonic() > deadline or next(fuel, None) is None), 500
        )
        result = db.execute(sql).fetchmany(161)
        if len(result) > 160:
            raise ValueError("Too many rows")
        return result


def spec(v):
    n = v + 2
    d = v + 1
    return [
        (
            "Inactive teams",
            f"team id with no job worth at least {n} points.",
            f"select id from team t where not exists (select 1 from job where owner=t.id and pts>={n})",
        ),
        (
            "Latest assignment",
            f"owner, job id of the last assigned job per owner on/before day {d}, breaking day ties by larger job id. Omit teams without matches.",
            f"select owner,id from (select *, row_number() over(partition by owner order by day desc,id desc) r from job where owner is not null and day<={d}) where r=1",
        ),
        (
            "Running credits",
            f"owner, job id and cumulative points (NULL counts as 0) in ascending day, id order among assigned jobs. Keep rows whose cumulative value exceeds {n}.",
            f"select * from (select owner,id,sum(coalesce(pts,0)) over(partition by owner order by day,id) s from job where owner is not null) where s>{n}",
        ),
        (
            "Peer comparison",
            f"job id of assigned jobs on day {d} or later scoring above the average non-null score of all assigned jobs in the same region, across all days.",
            f"select id from (select j.id,day,pts,avg(pts) over(partition by region) a from job j join team t on t.id=j.owner) where pts>a and day>={d}",
        ),
        (
            "Concurrent pairs",
            f"ordered job id pairs (smaller first) assigned to the same team, same day, with absolute points difference at most {n}. Exclude NULL points.",
            f"select a.id,b.id from job a join job b on a.id<b.id and a.day=b.day and a.owner=b.owner where abs(a.pts-b.pts)<={n}",
        ),
        (
            "Regional breadth",
            f"region and number of distinct teams there with a job worth >= {n}. Include regions with zero qualifying teams.",
            f"select region,count(distinct owner) from team t left join job j on t.id=owner and pts>={n} group by region",
        ),
        (
            "Ranked bands",
            f"owner and points for each distinct score in the top {v % 3 + 2} distinct non-null scores of each team, considering only jobs on or after day {d}.",
            f"select distinct owner,pts from (select *,dense_rank() over(partition by owner order by pts desc) r from job where day>={d} and owner is not null and pts is not null) where r<={v % 3 + 2}",
        ),
        (
            "Second observation",
            f"owner, id of the second assigned job among jobs worth < {n}, by increasing day then id. Omit missing.",
            f"select owner,id from (select *,row_number() over(partition by owner order by day,id) r from job where pts<{n} and owner is not null) where r=2",
        ),
        (
            "Attribution gaps",
            f"day, total points of unassigned jobs less total points of assigned jobs, NULL counts as 0. Include all days present from day {d} onward.",
            f"select day,sum(case when owner is null then coalesce(pts,0) else -coalesce(pts,0) end) from job where day>={d} group by day",
        ),
        (
            "Repeated score",
            f"owner and non-null pts for each team-score combination appearing on at least two distinct days among jobs with id > {n}.",
            f"select owner,pts from job where id>{n} and pts is not null and owner is not null group by owner,pts having count(distinct day)>1",
        ),
        (
            "Adjacent workdays",
            f"distinct team ids with assigned jobs on two consecutive days, both days >= {d}.",
            f"select distinct a.owner from job a join job b on b.owner=a.owner and b.day=a.day+1 where a.day>={d}",
        ),
        (
            "Exclusive threshold",
            f"team ids with at least one job, all of whose jobs have a known score under {n}.",
            f"select owner from job where owner is not null group by owner having max(pts)<{n} and count(*)=count(pts)",
        ),
        (
            "Leader ties",
            f"region and team id for every highest-total team in that region, counting jobs with id >= {n}. Include inactive teams in ranking. Treat missing points as 0.",
            f"with s as (select region,t.id,coalesce(sum(pts),0) a from team t left join job j on owner=t.id and j.id>={n} group by t.id) select region,id from s where a=(select max(a) from s b where b.region=s.region)",
        ),
        (
            "Daily median pair",
            f"day, lower median known score for days having any non-null points among jobs with id >= {n}. Use rank floor((count+1)/2), starting at 1.",
            f"select day,pts from (select day,pts,row_number() over(partition by day order by pts) r,count(*) over(partition by day) c from job where pts is not null and id>={n}) where r=(c+1)/2",
        ),
        (
            "First crossing",
            f"owner and earliest day where the cumulative daily point total for that team is at least {n}, including all jobs on that day. Ignore unknown scores. Exclude teams never reaching this.",
            f"select owner,min(day) from (select owner,day,sum(pts) over(partition by owner order by day range unbounded preceding) s from job where owner is not null) where s>={n} group by owner",
        ),
    ]


def oracle(i, v, seed):
    teams, jobs = data(seed)
    region = dict(teams)
    n = v + 2
    d = v + 1
    assigned = [a for a in jobs if a[1]]
    groups = {
        t: sorted([a for a in assigned if a[1] == t], key=lambda a: (a[2], a[0]))
        for t, r in teams
    }
    for t, g in groups.items():
        known = [s for _, _, _, s in g if s != None]
        if i == 0 and max(known, default=-9) < n:
            yield (t,)
        if i == 1:
            a = [k for k, _, u, _ in g if u <= d]
            if a:
                yield (t, a[-1])
        if i == 2:
            total = 0
            for k, _, u, s in g:
                total += s or 0
                if total > n:
                    yield (t, k, total)
        if i == 3:
            scores = [
                s for _, w, _, s in assigned if region[w] == region[t] and s != None
            ]
            for k, _, u, s in g:
                if u >= d and s != None and s * len(scores) > sum(scores):
                    yield (k,)
        if i == 4:
            for (a, _, x, p), (b, _, y, q) in itertools.combinations(g, 2):
                if x == y and None not in (p, q) and abs(p - q) <= n:
                    yield (a, b)
        if i == 6:
            for s in sorted(
                {p for _, _, u, p in g if p != None and u >= d}, reverse=True
            )[: v % 3 + 2]:
                yield (t, s)
        if i == 7:
            a = [k for k, _, _, s in g if s != None and s < n]
            if len(a) > 1:
                yield (t, a[1])
        if i == 9:
            for s in set(known):
                if len({u for k, _, u, p in g if k > n and p == s}) >= 2:
                    yield (t, s)
        if i == 10:
            days = {u for _, _, u, _ in g if u >= d}
            if any(u + 1 in days for u in days):
                yield (t,)
        if i == 11 and known and len(known) == len(g) and max(known) < n:
            yield (t,)
        if i == 14:
            for day in sorted({a[2] for a in g}):
                if sum(s or 0 for _, _, u, s in g if u <= day) >= n:
                    yield (t, day)
                    break
    for r in set(region.values()):
        if i == 5:
            yield (
                r,
                len(
                    {
                        t
                        for _, t, _, s in assigned
                        if region[t] == r and s != None and s >= n
                    }
                ),
            )
        if i == 12:
            scores = {
                t: sum(s or 0 for k, _, _, s in g if k >= n)
                for t, g in groups.items()
                if region[t] == r
            }
            for t, s in scores.items():
                if s == max(scores.values()):
                    yield (r, t)
    for day in {a[2] for a in jobs}:
        if i == 8 and day >= d:
            yield (
                day,
                sum((s or 0) * (-1 if t else 1) for _, t, u, s in jobs if u == day),
            )
        if i == 13:
            a = sorted(s for k, _, u, s in jobs if u == day and k >= n and s != None)
            if a:
                yield (day, a[(len(a) - 1) // 2])


def generate(cat, i, v):
    title, goal, query = spec(v)[i]
    return dict(
        title=title,
        method="sql",
        prompt=SCHEMA
        + "\nA NULL owner means unassigned. Return "
        + goal
        + " Column order matters. Row order does not.",
        contract="Return one read-only SQLite SELECT or WITH query, without commentary.",
        expected=query,
        solver="Compare row multisets against a Python grouping and enumeration oracle on eight private fixtures.",
        fixtures=[v * 19 + j for j in range(8)],
        index=i,
        variant=v,
    )


def check(q, query):
    for index, seed in enumerate(q["fixtures"]):
        got = execute(query, seed)
        want = list(oracle(q["index"], q["variant"], seed))
        if collections.Counter(got) != collections.Counter(want):
            return (
                False,
                f"Fixture {index + 1} differed. Expected {len(want)} rows, received {len(got)}.",
            )
    return True, "Matched all eight fixture multisets, including duplicates and NULLs."
