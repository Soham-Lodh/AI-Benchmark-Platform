"""Async run coordinator. Mutable state stays on the application event loop."""

import copy, asyncio, random, time, json, uuid, collections, os
from datetime import datetime, timezone
from . import catalog, grading
from .bank.agents import World, TOOL
from .billing import BudgetError, Ledger, pricing, charge
from .providers import Failure
from .telemetry import totals


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def usd(n):
    return None if n is None else n / 1e9


def value(row):
    return row["reviews"][-1] if row["reviews"] else row["grade"]


def blank():
    return grading.verdict("none", label="Not evaluated")


def row_for(job, key, q, trial):
    return dict(
        id=catalog.fingerprint([job, key, q["id"], trial])[:24],
        model=key,
        question=q["id"],
        category=q["category"],
        difficulty=q["difficulty"],
        trial=trial,
        status="queued",
        response="",
        grade=blank(),
        reviews=[],
        attempts=[],
        error=None,
        agent=None,
        latency=None,
        cost=0,
        tokens=None,
    )


class Throttle:
    def __init__(self):
        self.slots = asyncio.Semaphore(3)
        self.calls = collections.deque()
        self.block = 0

    async def wait(self, tokens, notify=None):
        while True:
            now = time.monotonic()
            while self.calls and self.calls[0][0] <= now - 60:
                self.calls.popleft()
            if now >= self.block and (
                not self.calls
                or len(self.calls) < int(os.getenv("MB_RPM", "120"))
                and sum(x[1] for x in self.calls) + tokens
                <= int(os.getenv("MB_TPM", "400000"))
            ):
                self.calls.append((now, tokens))
                return
            if notify:
                notify()
                notify = None
            await asyncio.sleep(
                max(
                    0.05,
                    self.block - now,
                    min(1, self.calls[0][0] + 60 - now) if self.calls else 0,
                )
            )


class Resources:
    def __init__(self):
        self.global_slots = asyncio.Semaphore(16)
        self.workers = asyncio.Semaphore(4)
        self.by_provider = collections.defaultdict(Throttle)

    async def cpu(self, fn, *args):
        async with self.workers:
            return await asyncio.to_thread(fn, *args)


def describe(s, model):
    p = s.providers.get(model.provider)
    if not p:
        raise Failure("Connect the selected provider first.", 409)
    details = p.details(model.id)
    if details["state"] == "unsupported":
        raise Failure("This model is incompatible with text generation.", 422)
    price = pricing(model.provider, model.id)
    if model.rates:
        if price["usd_per_million"] is not None:
            raise Failure(
                "This ID already has catalog rates. Remove custom pricing.", 422
            )
        price.update(
            usd_per_million=(model.rates.input, model.rates.output, model.rates.input),
            status="user-supplied rates",
            source="User estimate",
            date=timestamp()[:10],
        )
    if model.free_tier_confirmed:
        price.update(
            catalog_rates=price["usd_per_million"],
            usd_per_million=(0, 0, 0),
            status="user-confirmed free tier",
        )
    return dict(**details, price=price, key=model.key)


def compatible(model, q, cfg):
    cap = model["cap"]
    if (
        type(cap.get("context")) is int
        and q.get("estimated_input_tokens", 0) + cfg.max_output > cap["context"]
    ):
        return False
    if cap.get("output_limit") and cfg.max_output > cap["output_limit"]:
        return False
    return all(cap.get(k) == True for k in q["required"] if k != "text")


def prepare(s, cfg, questions):
    models = [describe(s, m) for m in cfg.models]
    judge = describe(s, cfg.judge) if cfg.judge else None
    warnings = []
    targets = models + ([judge] if judge else [])
    if any(m["price"]["status"] == "user-supplied rates" for m in targets):
        warnings.append(
            "Check the rates you supplied. Dollar limits depend on those estimates. Cached tokens use the full input rate."
        )
    if any("catalog_rates" in m["price"] for m in targets):
        warnings.append(
            "You marked models as free. Their calls bypass dollar limits. ModelBench cannot verify your billing plan."
        )
    if cfg.policy == "free" and any("catalog_rates" not in m["price"] for m in targets):
        warnings.append(
            "Free-only mode will block calls without your free tier confirmation."
        )
    upper = 0
    expected = 0
    req = 0
    skip = 0
    unknown = False
    for m in models:
        if m["state"] in ("discovered", "unknown"):
            warnings.append(m["id"] + " has unverified capabilities.")
        m["settings"] = (
            {"temperature": cfg.temperature}
            if cfg.temperature != None and m["cap"]["temperature"]
            else {}
        )
        if cfg.temperature != None and not m["settings"]:
            warnings.append(m["id"] + " uses provider defaults for temperature.")
        for q in questions:
            if not compatible(m, q, cfg):
                skip += cfg.repetitions
                continue
            for target in [m] + ([judge] if judge else []):
                turns = cfg.turns if q["method"] == "agent" else 1
                size = len(catalog.prompt(q).encode()) + 640 + len(q.get("image", ""))
                if q["method"] == "agent":
                    size += 2200
                if target == judge:
                    size += len(q["solver"].encode()) + cfg.max_output * 8 + 1024
                limit = cfg.max_output if target != judge else 768
                n = cfg.repetitions * turns
                req += n
                high = charge(target["price"], dict(input=size, output=limit, cached=0))
                if high is None:
                    unknown = True
                else:
                    upper += n * high
                    expected += n * charge(
                        target["price"],
                        dict(
                            input=max(100, size // 4), output=min(limit, 300), cached=0
                        ),
                    )
    if unknown:
        warnings.append(
            "Missing rates. Strict and free-only policies block unpriced calls."
        )
    if skip:
        warnings.append(f"{skip} tasks lack confirmed support and will be skipped.")
    if req > cfg.max_requests:
        warnings.append("The request cap can stop this run early.")
    if cfg.policy == "uncapped":
        warnings.append(
            "Uncapped mode disables all dollar limits. Provider charges may apply."
        )
    elif cfg.policy == "strict" and upper > cfg.budget * 1e9:
        warnings.append("The budget may stop some tasks before completion.")
    if cfg.policy == "strict" and cfg.minimum and expected < cfg.minimum * 1e9:
        warnings.append(
            "Below the preferred spending level. No extra calls will be made."
        )
    estimate = dict(
        tasks=cfg.count * len(models) * cfg.repetitions,
        requests=req,
        unsupported=skip,
        estimate=None if unknown else usd(expected),
        high=None if unknown else usd(upper),
        warnings=warnings,
    )
    return dict(
        version=catalog.VERSION,
        grading=grading.VERSION,
        models=models,
        judge=judge,
        config=cfg.model_dump(),
        questions=questions,
        estimate=estimate,
    )


class Job:
    def __init__(self, s, cfg, manifest):
        self.session = s
        self.cfg = cfg
        self.manifest = manifest
        self.id = uuid.uuid4().hex
        self.digest = catalog.fingerprint(manifest)
        self.created = timestamp()
        self.start_time = None
        self.state = "ready"
        self.ledger = Ledger(cfg)
        self.runner = None
        self.events = collections.deque(maxlen=180)
        self.sequence = 0
        self.signal = asyncio.Event()
        self.rows = {}
        self.summary = {}
        self.elapsed = 0
        self.started = None
        self.questions = {q["id"]: q for q in manifest["questions"]}
        self.connection_versions = {
            m.provider: s.connection_versions.get(m.provider, 0)
            for m in cfg.models + ([cfg.judge] if cfg.judge else [])
        }
        self.models = {m["key"]: m for m in manifest["models"]}
        self.history = []
        self.bytes = 0
        for key in self.models:
            self.summary[key] = dict(
                total=cfg.count * cfg.repetitions,
                done=0,
                completed=0,
                failed=0,
                correct=0,
                graded=0,
                tokens=0,
                skipped=0,
            )
        rng = random.Random(cfg.seed)
        for trial in range(1, cfg.repetitions + 1):
            for q in self.questions.values():
                order = list(self.models)
                rng.shuffle(order)
                for key in order:
                    r = row_for(self.id, key, q, trial)
                    self.rows[r["id"]] = r
        self.emit("benchmark.created")

    def emit(self, kind, **info):
        self.sequence += 1
        self.events.append(dict(seq=self.sequence, event=kind, **info))
        self.signal.set()

    def info(self):
        return dict(
            id=self.id,
            state=self.state,
            created=self.created,
            started=self.started,
            models=self.summary,
            estimate=self.manifest["estimate"],
            budget=self.ledger.info(),
            seq=self.sequence,
            digest=self.digest,
            elapsed=round(
                self.elapsed
                + (time.monotonic() - self.start_time if self.start_time else 0),
                3,
            ),
        )

    def start(self, retry=False):
        if self.state == "running":
            return
        if retry:
            retry_rows = [
                r for r in self.rows.values() if r["status"] in ("failed", "timed out")
            ]
            if not retry_rows or len(self.history) >= 2:
                raise Failure("No eligible failures or retry limit reached.", 409)
            self.history.append(copy.deepcopy(retry_rows))
            for r in retry_rows:
                a = self.summary[r["model"]]
                a["failed"] -= 1
                a["done"] -= 1
                r.update(
                    status="queued", error=None, agent=None, response="", grade=blank()
                )
        elif self.state != "ready":
            return
        self.state = "running"
        self.start_time = time.monotonic()
        self.started = self.started or timestamp()
        self.emit("benchmark.started")
        self.runner = asyncio.create_task(self.execute())

    def finish(self, r, status, error=None):
        if r["status"] not in ("queued", "running"):
            return
        r.update(status=status, error=error)
        a = self.summary[r["model"]]
        a["done"] += 1
        a[
            "completed"
            if status == "completed"
            else "failed"
            if status in ("failed", "timed out")
            else "skipped"
        ] += 1
        if r["grade"]["score"] is not None:
            a["graded"] += 1
            a["correct"] += int(r["grade"]["score"] == 1)
        self.emit(
            "task.completed" if status == "completed" else "task.failed",
            task=r["id"],
            status=status,
            title=self.questions[r["question"]]["title"],
            model=r["model"],
        )

    async def cancel(self):
        if self.state not in ("running", "ready"):
            return
        self.state = "cancelling"
        if self.runner:
            self.runner.cancel()
            await asyncio.gather(self.runner, return_exceptions=True)
        for r in self.rows.values():
            self.finish(r, "cancelled" if r["attempts"] else "not run")
        await self.end("cancelled")

    async def end(self, status):
        totals.record(
            "jobs",
            self.elapsed
            + (time.monotonic() - self.start_time if self.start_time else 0),
            status != "completed" or any(m["failed"] for m in self.summary.values()),
        )
        if not self.session.batch:
            # Workers have stopped; cancellation and natural completion converge
            # here. Keep the report grant independent of the provider clients.
            self.state = "cancelling" if status == "cancelled" else "finalizing"
            await self.session.seal()
        self.state = status
        if self.start_time:
            self.elapsed += time.monotonic() - self.start_time
            self.start_time = None
        self.emit("benchmark." + status)

    async def execute(self):
        queue = asyncio.Queue(maxsize=1800)
        for row in self.rows.values():
            if row["status"] == "queued":
                queue.put_nowait(row)
        self.emit("task.queued", count=queue.qsize())

        async def worker():
            while not queue.empty() and self.session.active and self.state == "running":
                r = queue.get_nowait()
                r["status"] = "running"
                start = time.monotonic()
                try:
                    if (
                        self.bytes > 12_000_000
                        or sum(j.bytes for j in self.session.jobs.values()) > 24_000_000
                    ):
                        raise BudgetError("Session response quota reached.")
                    await self.task(r)
                    self.finish(r, "completed")
                except BudgetError as e:
                    self.finish(r, "budget exhausted", str(e))
                except asyncio.TimeoutError:
                    self.finish(
                        r,
                        "timed out",
                        "Provider timed out. The reservation is retained.",
                    )
                except Failure as e:
                    self.finish(r, "failed", str(e))
                except Exception:
                    self.finish(r, "failed", "Unable to process this response safely.")
                finally:
                    r["latency"] = round(time.monotonic() - start, 5)
                    queue.task_done()

        async with asyncio.TaskGroup() as group:
            for _ in range(min(4, queue.qsize())):
                group.create_task(worker())
        if self.state == "running":
            await self.end("completed")

    async def call(self, row, m, text, role="model", image=None, tool=None):
        s = self.session
        pool = s.pool
        provider = s.providers.get(m["provider"])
        if not provider:
            raise Failure("Provider disconnected.")
        limit = 768 if role == "judge" else self.cfg.max_output
        prepared = provider.prepare(
            m["id"], text, limit, m.get("settings"), image, tool
        )
        inputs = provider.estimate_input_tokens(prepared[1])
        guard = pool.by_provider[m["provider"]]
        for n in range(3):
            if s.breakers.get(m["key"], (0, 0))[1] > time.monotonic():
                raise Failure(
                    "Model paused after repeated errors. Retry after 30 seconds."
                )
            await guard.wait(
                inputs + limit,
                lambda: self.emit(
                    "provider.waiting",
                    title=self.questions[row["question"]]["title"],
                    category=row["category"],
                    model=m["key"],
                ),
            )
            async with s.slots, guard.slots, pool.global_slots:
                if not s.active or self.state != "running":
                    raise asyncio.CancelledError
                s.available_call()
                if s.breakers.get(m["key"], (0, 0))[1] > time.monotonic():
                    raise Failure(
                        "Model paused after repeated errors. Retry after 30 seconds."
                    )
                cap = self.ledger.reserve(m["key"], m["price"], inputs, limit)
                s.dispatched += 1
                attempt = dict(
                    role=role,
                    model=m["key"],
                    started=timestamp(),
                    reserved=usd(cap),
                    usage=None,
                    cost=None,
                    status="uncertain",
                )
                row["attempts"].append(attempt)
                t = time.monotonic()
                retry = None
                self.emit(
                    "task.started",
                    task=row["id"],
                    category=row["category"],
                    model=m["key"],
                    title=self.questions[row["question"]]["title"],
                    role=role,
                )
                try:
                    async with asyncio.timeout(self.cfg.timeout):
                        ans = await provider.generate(prepared)
                    use = ans.usage
                    actual = charge(m["price"], use)
                    self.ledger.settle(m["key"], cap, actual)
                    attempt.update(
                        usage=use,
                        cost=usd(actual),
                        status="received",
                        finish=ans.finish,
                    )
                    self.bytes += len(ans.text.encode()) + len(str(ans.action).encode())
                    if s.secrets_in(ans.text) or s.secrets_in(str(ans.action)):
                        raise Failure("Sensitive provider content discarded.")
                    if use:
                        total = use["input"] + use["output"]
                        row["tokens"] = (row["tokens"] or 0) + total
                        self.summary[row["model"]]["tokens"] += total
                    return ans
                except Failure as e:
                    attempt["status"] = str(e)
                    if "finish" in attempt:
                        raise
                    if e.status in (400, 401, 403, 404, 429):
                        self.ledger.settle(m["key"], cap, 0)
                        attempt["cost"] = 0
                    else:
                        self.ledger.settle(m["key"], cap, None)
                    if e.status != 429 or n == 2 or e.delay > 90:
                        raise
                    retry = max(e.delay, 2**n + random.random() * 0.5)
                    guard.block = max(guard.block, time.monotonic() + retry)
                    self.emit(
                        "provider.waiting",
                        title=self.questions[row["question"]]["title"],
                        category=row["category"],
                        model=m["key"],
                    )
                except BaseException:
                    self.ledger.settle(m["key"], cap, None)
                    raise
                finally:
                    attempt["seconds"] = round(time.monotonic() - t, 5)
                    failed = attempt["status"] != "received"
                    totals.record("inference", attempt["seconds"], failed)
                    if not failed:
                        s.breakers.pop(m["key"], None)
                    elif retry is None and self.state == "running":
                        failures = s.breakers.get(m["key"], (0, 0))[0] + 1
                        s.breakers[m["key"]] = (
                            failures,
                            time.monotonic() + 30 if failures >= 4 else 0,
                        )
                    row["cost"] = (
                        None
                        if any(a["cost"] is None for a in row["attempts"])
                        else sum(a["cost"] for a in row["attempts"])
                    )
                    self.emit("budget.updated")
            if retry:
                await asyncio.sleep(retry)

    async def task(self, r):
        m = self.models[r["model"]]
        q = self.questions[r["question"]]
        if not compatible(m, q, self.cfg):
            self.finish(
                r, "unsupported", "Required input, tools or output limit unavailable."
            )
            return
        if q["method"] == "agent":
            w = World(q)
            for turn in range(self.cfg.turns):
                ans = await self.call(r, m, w.prompt(self.cfg.turns - turn), tool=TOOL)
                r["response"] += ans.text + "\n" + json.dumps(ans.action) + "\n"
                w.step(ans.action)
                r["agent"] = w.result()
                if w.path.endswith("F") or ans.finish == "refused":
                    break
        else:
            ans = await self.call(r, m, catalog.prompt(q), image=q.get("image"))
            r["response"] = ans.text
        self.emit("evaluation.started", title=q["title"], model=r["model"])
        t = time.monotonic()
        try:
            r["grade"] = await self.session.pool.cpu(
                grading.assess, q, r["response"], ans.finish, r["agent"]
            )
        except Exception:
            r["grade"] = grading.verdict(
                q["method"],
                reason="Grader unavailable. Review the response.",
                label="Evaluation failed",
            )
            r["grade"]["review"] = True
        r["grading_seconds"] = round(time.monotonic() - t, 6)
        totals.record(
            "grading",
            r["grading_seconds"],
            r["grade"]["verdict"] == "Evaluation failed",
        )
        judge = self.manifest["judge"]
        if (
            judge
            and q["method"] == "rubric"
            and ans.finish == "stop"
            and r["grade"]["review"]
        ):
            try:
                check = await self.call(
                    r, judge, grading.judge_prompt(q, ans.text), "judge"
                )
                r["judge_response"] = check.text
                r["grade"] = grading.parse_judge(q, check.text)
            except (Failure, ValueError, KeyError, TypeError, asyncio.TimeoutError):
                r["grade"]["evidence"] = (
                    "Judge unavailable or uncertain. Manual review required."
                )
        self.emit(
            "evaluation.completed",
            task=r["id"],
            verdict=r["grade"]["verdict"],
            title=q["title"],
        )
