import asyncio, os, copy, json, time, secrets, re
from contextlib import asynccontextmanager
from typing import Literal
from pathlib import Path
from fastapi import FastAPI, Depends, Request, Query, Header
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from urllib.parse import urlparse
from . import catalog, results
from .providers import PROVIDERS, Failure, safe_id
from .sessions import Store
from .telemetry import totals
from .models import Lookup
from .models import Connect, Config, Probe, Review, Model
from .engine import Job, prepare, timestamp, describe
from .billing import Ledger, charge


load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
ALLOWED_ORIGINS = [
    o.strip().rstrip("/")
    for o in os.getenv(
        "MB_FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if o.strip()
]
REQUIRE_HTTPS = os.getenv("MB_REQUIRE_HTTPS", "false").lower() in ("true", "yes", "1")
for allowed in ALLOWED_ORIGINS:
    url = urlparse(allowed)
    if (
        url.scheme not in ("https", "http")
        or not url.hostname
        or "*" in allowed
        or url.username is not None
        or url.password is not None
        or url.path
        or url.params
        or url.query
        or url.fragment
        or (
            url.scheme == "http"
            and (REQUIRE_HTTPS or url.hostname not in ("127.0.0.1", "localhost", "::1"))
        )
    ):
        raise RuntimeError(
            "MB_FRONTEND_ORIGINS must list exact HTTPS origins or loopback development origins."
        )


@asynccontextmanager
async def lifecycle(app):
    store = app.state.store = Store()
    app.state.metadata = await store.pool.cpu(catalog.described_metadata)
    worker = asyncio.create_task(store.sweep())
    metrics_task = asyncio.create_task(totals.publish(store))
    try:
        yield
    finally:
        worker.cancel()
        metrics_task.cancel()
        await asyncio.gather(worker, metrics_task, return_exceptions=True)
        await asyncio.gather(*(store.end(t) for t in list(store.items)))


app = FastAPI(
    title="ModelBench",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifecycle,
)


def err(status, msg):
    return JSONResponse({"error": msg}, status)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return err(
        422,
        "Invalid options. Check model names, counts, input ranges and judge selection.",
    )


@app.exception_handler(Failure)
async def rejected(request, exc):
    return err(
        exc.status if exc.status in (401, 404, 409, 422, 429, 413) else 502, str(exc)
    )


@app.exception_handler(asyncio.TimeoutError)
async def expired(request, exc):
    return err(504, "Provider timed out.")


async def checked(request, call_next):
    try:
        origin = request.headers.get("origin")
        if any(
            len(request.headers.getlist(k)) > 1
            for k in ("origin", "authorization", "content-length", "idempotency-key")
        ):
            return err(400, "Duplicate header.")
        if len(request.url.query) > 1024:
            return err(413, "Query too large.")
        remote = request.client and request.client.host not in (
            "127.0.0.1",
            "::1",
            "testclient",
        )
        if (REQUIRE_HTTPS or remote) and request.url.scheme != "https":
            return err(403, "HTTPS required.")
        if request.url.path.startswith("/api/") and (
            (origin and origin not in ALLOWED_ORIGINS)
            or (not origin and request.headers.get("sec-fetch-site") == "cross-site")
        ):
            return err(403, "Web origin not allowed.")
        if request.method in ("POST", "PUT", "PATCH"):
            if (
                "transfer-encoding" in request.headers
                or not re.fullmatch(
                    r"[0-9]{1,6}", request.headers.get("content-length", "0")
                )
                or int(request.headers.get("content-length", 0)) > 32768
            ):
                return err(413, "Body too large.")
            if request.headers.get("content-type", "").split(";")[
                0
            ] != "application/json" and int(request.headers.get("content-length", 0)):
                return err(415, "JSON required.")
        return await call_next(request)
    except Exception:
        return err(500, "Request could not be processed safely.")


@app.middleware("http")
async def boundary(request, call_next):
    started = time.monotonic()
    response = await checked(request, call_next)
    totals.record(
        "api_headers", time.monotonic() - started, response.status_code >= 400
    )
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Robots-Tag": "noindex, nofollow, nosnippet",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        }
    )
    if REQUIRE_HTTPS:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


def token(req):
    return req.headers.get("authorization", "").removeprefix("Bearer ")


async def session(req: Request):
    if not re.fullmatch(
        r"Bearer [A-Za-z0-9_-]{48}", req.headers.get("authorization", "")
    ):
        raise Failure("Session required.", 401)
    s = await app.state.store.get(
        token(req), not req.url.path.endswith(("/heartbeat", "/events"))
    )
    if s.sealed and (
        req.url.path.startswith("/api/providers/")
        or req.url.path in ("/api/benchmarks/estimate", "/api/benchmarks")
        and req.method == "POST"
    ):
        raise Failure("Execution finished. Start a new session.", 409)
    return s


@app.get("/healthz")
@app.get("/readyz")
async def ready():
    return {"status": "ok", "version": catalog.VERSION, "code_execution": False}


@app.post("/api/sessions")
async def create(batch: bool = False):
    # Existing programmatic batch clients can explicitly request a reusable
    # session at creation. A sealed session can never switch back to execution.
    return dict(token=app.state.store.new(batch), heartbeat=15, batch=batch)


@app.post("/api/sessions/heartbeat")
async def heartbeat(s=Depends(session)):
    s.beat = time.monotonic()
    return dict(seconds=int(s.remaining(False)), providers=list(s.providers))


@app.delete("/api/sessions/current")
async def terminate(req: Request, s=Depends(session)):
    await app.state.store.end(token(req))
    return {"ended": True}


def page(p, query="", feature="all", offset=0, limit=100):
    data = [
        p.details(n)
        for n in p.catalog
        if query.lower() in n.lower()
        and (feature == "all" or p.catalog[n].get(feature) is True)
    ]
    return dict(
        items=data[offset : offset + limit], total=len(data), manual_only=not p.catalog
    )


@app.post("/api/providers/connect")
async def connect(body: Connect, s=Depends(session)):
    async with s.lock:
        s.available()
        key = body.key.get_secret_value()
        if s.auth in key or not re.fullmatch("[!-~]+", key):
            raise Failure("Invalid key format.", 422)
        p = PROVIDERS[body.provider](key)
        current = asyncio.current_task()
        s.pending.add(current)
        try:
            try:
                await p.validate_credentials()
            except asyncio.TimeoutError:
                if not body.allow_manual:
                    raise
                p.catalog.clear()
            except Failure as e:
                if not body.allow_manual or e.status not in (
                    403,
                    404,
                    429,
                    500,
                    502,
                    503,
                    504,
                ):
                    raise Failure(
                        str(e), 422 if e.status in (401, 403) else e.status
                    ) from None
                p.catalog.clear()
            if not s.active:
                raise Failure("Session expired.", 401)
            if any(s.secrets_in(name) for name in p.catalog):
                raise Failure("Catalog contained sensitive material.")
            previous = s.providers.get(body.provider)
            s.providers[body.provider] = p
            s.breakers = {
                k: v
                for k, v in s.breakers.items()
                if not k.startswith(body.provider + "/")
            }
            s.connection_versions[body.provider] = (
                s.connection_versions.get(body.provider, 0) + 1
            )
            if previous:
                await previous.close()
            return page(p)
        finally:
            s.pending.discard(current)
            if s.providers.get(body.provider) != p:
                await p.close()


def provider_for(s, k):
    if k not in s.providers:
        raise Failure("Provider is disconnected.", 404)
    return s.providers[k]


@app.delete("/api/providers/{provider}")
async def disconnect(provider: str, s=Depends(session)):
    async with s.lock:
        s.available()
        p = provider_for(s, provider)
        del s.providers[provider]
        await p.close()
        return {"disconnected": True}


@app.post("/api/providers/{provider}/models/search")
async def search_models(provider: str, body: Lookup, s=Depends(session)):
    return await models(
        provider, body.q, body.feature, body.offset, body.limit, body.manual, s
    )


@app.get("/api/providers/{provider}/models")
async def models(
    provider: str,
    q: str = Query("", max_length=140),
    feature: Literal["all", "text", "image", "tools", "structured"] = "all",
    offset: int = Query(0, ge=0, le=2000),
    limit: int = Query(100, ge=1, le=200),
    manual: str = Query("", max_length=140),
    s=Depends(session),
):
    p = provider_for(s, provider)
    if manual:
        if not safe_id(manual) or s.secrets_in(manual):
            raise Failure("Invalid model identifier.", 422)
        return p.details(manual)
    return page(p, q, feature, offset, limit)


@app.post("/api/providers/{provider}/models/test")
async def test_model(provider: str, body: Probe, s=Depends(session)):
    async with s.lock:
        s.available()
        p = provider_for(s, provider)
        if not safe_id(body.id) or s.secrets_in(body.id):
            raise Failure("Invalid model identifier.", 422)
        if len(s.probes) >= 24:
            raise Failure("Probe quota reached.", 429)
        m = Model(provider=provider, id=body.id)
        pricing = describe(s, m)["price"]
        ledger = Ledger(
            Config(
                models=[m],
                budget=body.budget,
                policy="uncapped" if body.uncapped else "strict",
            )
        )
        call = p.prepare(m.id, "Reply with OK.", 64)
        s.available_call()
        cap = ledger.reserve(m.key, pricing, p.estimate_input_tokens(call[1]), 64)
        log = dict(model=m.key, price=pricing, time=timestamp())
        s.probes.append(log)
        current = asyncio.current_task()
        s.pending.add(current)
        try:
            guard = s.pool.by_provider[provider]
            await guard.wait(512)
            async with s.pool.global_slots, guard.slots, asyncio.timeout(30):
                s.available_call()
                s.dispatched += 1
                ans = await p.generate(call)
            ledger.settle(m.key, cap, charge(pricing, ans.usage))
            log["usage"] = ans.usage
            if not ans.text or ans.finish == "refused":
                raise Failure("Probe returned no usable text.", 422)
            p.verified.add(m.id)
            return dict(model=p.details(m.id), billing=ledger.info())
        except Failure as e:
            log["status"] = "failed"
            raise Failure(str(e), 422) from None
        finally:
            log.update(ledger.info())
            s.pending.discard(current)


@app.get("/api/questions/categories")
async def categories(s=Depends(session)):
    return catalog.public_metadata()["categories"]


@app.get("/api/questions/presets")
async def presets(s=Depends(session)):
    return catalog.PRESETS


@app.get("/api/questions/metadata")
async def metadata(s=Depends(session)):
    return app.state.metadata


@app.get("/api/questions/{base}")
async def question(base: str, v: int = Query(0, ge=0, le=10), s=Depends(session)):
    row = next((r for r in catalog.INDEX if r["base"] == base), None)
    if not row:
        raise Failure("Unknown question.", 404)
    q = await s.pool.cpu(catalog.materialize, row, v)
    return {
        k: v
        for k, v in q.items()
        if k
        in [
            "id",
            "title",
            "category",
            "prompt",
            "contract",
            "difficulty",
            "image",
            "method",
            "required",
        ]
    }


async def plan(s, cfg):
    if s.secrets_in(cfg.model_dump_json()):
        raise Failure("Use only model identifiers.", 422)
    try:
        questions = await s.pool.cpu(catalog.select, cfg)
    except ValueError as e:
        raise Failure(
            str(e) if str(e).startswith("Only ") else "Incompatible selection.", 422
        ) from None
    return prepare(s, cfg, questions)


@app.post("/api/benchmarks/estimate")
async def estimate(cfg: Config, req: Request, s=Depends(session)):
    if token(req) in cfg.model_dump_json():
        raise Failure("Use model IDs only.", 422)
    manifest = await plan(s, cfg)
    return dict(
        **manifest["estimate"], models=manifest["models"], judge=manifest["judge"]
    )


@app.post("/api/benchmarks")
async def register(
    cfg: Config,
    req: Request,
    s=Depends(session),
    idempotency_key: str = Header(min_length=8, max_length=100),
):
    async with s.lock:
        if token(req) in cfg.model_dump_json():
            raise Failure("Use model IDs only.", 422)
        if not re.fullmatch(r"[a-zA-Z0-9_-]{8,100}", idempotency_key) or s.secrets_in(
            idempotency_key
        ):
            raise Failure("Invalid request identifier.", 422)
        if idempotency_key in s.intents:
            job = s.job(s.intents[idempotency_key])
            if cfg != job.cfg:
                raise Failure("Different settings for this request ID.", 409)
            return job.info()
        s.available()
        if (
            len(s.jobs) >= 12
            or sum(len(j.rows) for j in s.jobs.values())
            + cfg.repetitions * cfg.count * len(cfg.models)
            > 3600
            or sum(j.bytes for j in s.jobs.values()) > 24000000
        ):
            raise Failure(
                "Session quota reached. Export before starting a new session.", 429
            )
        manifest = await plan(s, cfg)
        s.available()
        job = Job(s, cfg, manifest)
        s.jobs[job.id] = job
        s.intents[idempotency_key] = job.id
        return job.info()


@app.get("/api/benchmarks")
async def history(s=Depends(session)):
    return [j.info() for j in s.jobs.values()]


@app.get("/api/benchmarks/{key}")
async def info(key: str, s=Depends(session)):
    return s.job(key).info()


async def launch(s, key, retry):
    async with s.lock:
        j = s.job(key)
        if retry and j.state not in ("completed", "cancelled"):
            raise Failure("Only finished runs can be retried.", 409)
        if j.state != "running" and (j.state == "ready" or retry):
            s.available()
            for m in j.cfg.models + ([j.cfg.judge] if j.cfg.judge else []):
                describe(s, m)
                if (
                    s.connection_versions.get(m.provider, 0)
                    != j.connection_versions[m.provider]
                ):
                    raise Failure(
                        "Provider credentials changed. Create a new run to confirm spending settings.",
                        409,
                    )
            j.start(retry)
        return j.info()


@app.post("/api/benchmarks/{key}/start")
async def start(key: str, s=Depends(session)):
    return await launch(s, key, False)


@app.post("/api/benchmarks/{key}/retry")
async def retry(key: str, s=Depends(session)):
    return await launch(s, key, True)


@app.post("/api/benchmarks/{key}/cancel")
async def cancel(key: str, s=Depends(session)):
    async with s.lock:
        j = s.job(key)
        await j.cancel()
        return j.info()


@app.get("/api/benchmarks/{key}/events")
async def events(
    key: str, req: Request, include_report: bool = False, s=Depends(session)
):
    j = s.job(key)
    last = req.headers.get("last-event-id", "0") or "0"
    if not re.fullmatch("[0-9]{1,16}", last):
        raise Failure("Invalid event cursor.", 422)

    if s.streams >= 4:
        raise Failure("Stream limit reached.", 429)

    async def stream():
        s.streams += 1
        try:
            async for frame in frames():
                yield frame
        finally:
            s.streams -= 1

    async def frames():
        cursor = min(int(last), j.sequence)
        while s.active:
            j.signal.clear()
            new = [v for v in j.events if v["seq"] > cursor]
            if j.state == "finalizing":
                await j.signal.wait()
                continue
            if new or j.state not in ("running", "cancelling"):
                cursor = j.sequence
                payload = dict(
                    snapshot=j.info(), events=new, expiring=s.remaining() < 60
                )
                # Deliver the report with the terminal event. A client that loses
                # its session immediately afterwards needs no authenticated reads.
                state = j.state
                if include_report and state in ("completed", "cancelled"):
                    snap = report_snapshot(s, j)
                    payload["snapshot"] = snap["report"]
                    encoded = await s.pool.cpu(completion_frame, payload, snap)
                    if not s.active:
                        return
                else:
                    encoded = json.dumps(payload)
                yield f"id: {cursor}\ndata: {encoded}\n\n"
                if state not in ("running", "cancelling"):
                    return
            try:
                await asyncio.wait_for(j.signal.wait(), 10)
            except TimeoutError:
                if s.remaining() < 60:
                    j.emit("session.expiring")
                else:
                    yield ": keep-alive\n\n"
            await asyncio.sleep(0.12)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.get("/api/benchmarks/{key}/results")
async def rows(
    key: str,
    s=Depends(session),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
):
    j = s.job(key)
    data = list(j.rows.values())[offset : offset + limit]
    qs = {r["question"]: j.questions[r["question"]] for r in data}
    return dict(
        rows=data,
        total=len(j.rows),
        questions=qs,
        config=j.manifest["config"],
        models=j.manifest["models"],
    )


@app.get("/api/benchmarks/{key}/analysis")
async def analysis(key: str, s=Depends(session)):
    j = s.job(key)
    if j.state in ("running", "cancelling"):
        raise Failure("Wait for final results.", 409)
    return await s.pool.cpu(results.analyze, copy.deepcopy(list(j.rows.values())))


@app.get("/api/benchmarks/{key}/metrics")
async def metrics(key: str, s=Depends(session)):
    return await s.pool.cpu(
        results.metrics, copy.deepcopy(list(s.job(key).rows.values()))
    )


@app.post("/api/benchmarks/{key}/reviews")
async def review(key: str, body: Review, req: Request, s=Depends(session)):
    j = s.job(key)
    r = j.rows.get(body.task)
    if (
        not r
        or r["status"] != "completed"
        or len(r["reviews"]) >= 10
        or len(body.reason.strip()) < 2
        or s.secrets_in(body.reason)
        or token(req) in body.reason
    ):
        raise Failure("Cannot apply this review.", 422)
    r["reviews"].append(
        dict(
            time=timestamp(),
            score=body.score,
            reason=body.reason,
            verdict="Correct"
            if body.score == 1
            else "Incorrect"
            if body.score == 0
            else "Partially correct",
            manual=True,
        )
    )
    return r["reviews"][-1]


@app.get("/api/benchmarks/{key}/report")
async def report(
    key: str,
    format: Literal["json", "csv", "html", "pdf"] = "json",
    model: str | None = None,
    s=Depends(session),
):
    if s.exporting:
        raise Failure("An export is in progress.", 429)
    s.exporting = True
    try:
        return await export_snapshot(s, key, model, format)
    finally:
        s.exporting = False


def report_snapshot(s, j):
    return copy.deepcopy(
        dict(
            report=j.info(),
            manifest=j.manifest,
            rows=list(j.rows.values()),
            previous_attempts=j.history,
            session_probes_separate=s.probes,
        )
    )


def completion_frame(payload, snap):
    payload["archive"] = results.summarize(snap)
    return json.dumps(payload, separators=(",", ":"))


async def export_snapshot(s, key, model, format):
    j = s.job(key)
    if model and model not in j.models:
        raise Failure("Model not in this run.", 404)
    snap = report_snapshot(s, j)
    if model is not None:
        results.single_model(snap, model)
    data, mime = await s.pool.cpu(results.render, snap, format)
    return Response(
        data,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="modelbench-{key[:8]}.{format}"'
        },
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "Last-Event-ID"],
    expose_headers=["Content-Disposition"],
    max_age=600,
)
