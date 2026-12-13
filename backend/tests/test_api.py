import asyncio, json, pytest, time, httpx, secrets, io, csv
from fastapi.testclient import TestClient
from app.main import app
from app.providers import PROVIDERS, OpenAI, Failure
from app.billing import pricing, Ledger, BudgetError
from app.models import Config
from app.catalog import prompt, select
from scripts.validate_bank import reference

MODEL = dict(provider="openai", id="gpt-4.1-mini")
DEFAULT = dict(models=[MODEL], categories=["math"], seed=0, count=5)
KEY = "unit-fixture-" + secrets.token_hex(8)


def wire(text, action=None):
    output = [dict(type="message", content=[dict(type="output_text", text=text)])]
    if action is not None:
        output.append(
            dict(type="function_call", name="step", arguments=json.dumps(action))
        )
    return httpx.Response(
        200,
        json=dict(
            status="completed",
            output=output,
            usage={"input_tokens": 20, "output_tokens": 10},
        ),
    )


def handler(req):
    if req.method == "GET":
        return httpx.Response(
            200, json={"data": [{"id": MODEL["id"]}, {"id": "text-embedding-3-small"}]}
        )
    return wire("42")


def fake(monkeypatch, fn=handler):
    class Stub(OpenAI):
        def __init__(self, key):
            super().__init__(key, httpx.MockTransport(fn))

    monkeypatch.setitem(PROVIDERS, "openai", Stub)


def headers(c, batch=False):
    url = "/api/sessions?batch=true" if batch else "/api/sessions"
    return {"Authorization": "Bearer " + c.post(url).json()["token"]}


def connect(c, h, k=KEY):
    res = c.post(
        "/api/providers/connect", json={"key": k, "provider": "openai"}, headers=h
    )
    assert res.status_code == 200, res.text
    assert k not in res.text
    return res.json()


def launch(c, h, cfg=DEFAULT, nonce="test-key-01"):
    path = "/api/benchmarks"

    def create():
        return c.post(path, json=cfg, headers={**h, "Idempotency-Key": nonce})

    res = create()
    assert res.status_code == 200, res.text
    assert res.json()["id"] == create().json()["id"]
    url = path + "/" + res.json()["id"]
    assert c.post(url + "/start", headers=h).status_code == 200
    assert c.post(url + "/start", headers=h).status_code == 200
    return url


def wait(c, h, url):
    res = c.get(url + "/events", headers=h)
    frames = [
        json.loads(x[6:]) for x in res.text.splitlines() if x.startswith("data: ")
    ]
    assert frames[-1]["snapshot"]["state"] == "completed"
    return c.get(url + "/results", headers=h).json()


@pytest.fixture()
def client(monkeypatch):
    fake(monkeypatch)
    with TestClient(app) as c:
        yield c


def test_end_to_end(client, monkeypatch):
    c = client
    cfg = Config(**DEFAULT)
    table = {prompt(q): reference(q) for q in select(cfg)}
    calls = []

    def mock(req):
        if req.method == "GET":
            return handler(req)
        text = json.loads(req.content)["input"][0]["content"][0]["text"]
        calls.append(text)
        return wire(table[text])

    fake(monkeypatch, mock)
    h = headers(c, batch=True)
    other = headers(c)
    connect(c, h)
    res = c.post("/api/benchmarks/estimate", headers=h, json=DEFAULT)
    assert res.json()["requests"] == 5 and not calls
    for n in range(2):
        url = launch(c, h, nonce="test-run-" + str(n))
        result = wait(c, h, url)
        assert len(calls) == 5 * (n + 1)
        assert all(r["grade"]["score"] == 1 for r in result["rows"]), result["rows"][0]
        assert (
            c.get(url + "/metrics", headers=h).json()["openai/gpt-4.1-mini"]["accuracy"]
            == 1
        )
    assert c.get(url + "/report", headers=other).status_code == 404
    assert c.get(url + "/results", headers=other).status_code == 404
    assert c.get(url + "/events", headers={**h, "Last-Event-ID": "2"}).text.startswith(
        "id:"
    )
    r = result["rows"][0]
    assert (
        c.post(
            url + "/reviews",
            headers=h,
            json=dict(task=r["id"], score=0.5, reason="second review"),
        ).status_code
        == 200
    )
    for ext in ["csv", "pdf", "html", "json"]:
        reply = c.get(url + "/report?format=" + ext, headers=h)
        assert reply.status_code == 200 and len(reply.content) > 900, (
            ext,
            reply.text[:120],
        )
        assert (
            KEY.encode() not in reply.content
            and h["Authorization"][7:].encode() not in reply.content
        )
        if ext == "pdf":
            assert reply.content.startswith(b"%PDF-")
        if ext == "json":
            rec = reply.json()["rows"][0]
            assert rec["grade"]["score"] == 1 and rec["reviews"][0]["score"] == 0.5
            assert reply.json()["metrics"][rec["model"]]["score"] == 0.9
    assert c.delete("/api/sessions/current", headers=h).status_code == 200
    assert c.get(url, headers=h).status_code == 401


def test_auth(client):
    c = client
    h = headers(c)
    assert c.get("/api/benchmarks").status_code == 401
    assert c.post("/api/sessions/heartbeat", headers=h).json()["seconds"] > 120
    assert (
        c.post("/api/sessions", headers={"sec-fetch-site": "cross-site"}).status_code
        == 403
    )
    assert (
        c.post(
            "/api/providers/connect",
            headers=h,
            json={"key": KEY, "provider": "https://untrusted.example"},
        ).status_code
        == 422
    )
    assert (
        c.post(
            "/api/providers/connect", headers=h, json={"key": "x" * 35000}
        ).status_code
        == 413
    )
    connect(c, h)
    s = app.state.store.items[h["Authorization"][7:]]
    old = s.providers["openai"]
    connect(c, h, "unit-replacement")
    assert old.client.is_closed and not old.client.headers
    path = "/api/providers/openai/models"
    assert c.get(path + "?feature=text", headers=h).json()["total"] == 1
    assert c.get(path + "?manual=private-v3", headers=h).json()["state"] == "unknown"
    assert c.get(path + "?manual=../test", headers=h).status_code == 422
    assert (
        c.post(
            path + "/test",
            headers=h,
            json=dict(id=MODEL["id"], budget=0.05, confirmed=True),
        ).json()["model"]["state"]
        == "verified"
    )
    assert (
        c.delete("/api/providers/openai", headers=h).status_code == 200
        and not s.providers
    )


@pytest.mark.parametrize("attr", ["beat", "created", "last"])
def test_expire(client, attr):
    h = headers(client)
    connect(client, h)
    s = app.state.store.items[h["Authorization"][7:]]
    setattr(s, attr, 0 - time.monotonic() - 99999)
    assert client.post("/api/sessions/heartbeat", headers=h).status_code == 401
    assert not s.active and not s.providers


def test_failed_provider(client, monkeypatch):
    def bad(req):
        return httpx.Response(401, text=KEY)

    fake(monkeypatch, bad)
    res = client.post(
        "/api/providers/connect",
        headers=headers(client),
        json=dict(provider="openai", key=KEY),
    )
    assert res.status_code == 422 and KEY not in res.text


def test_budget(client):
    c = client
    h = headers(c, batch=True)
    connect(c, h)
    for i, change in enumerate(
        [
            {"budget": 0},
            {"policy": "free"},
            {"models": [dict(provider="openai", id="unknown")]},
        ]
    ):
        result = wait(c, h, launch(c, h, DEFAULT | change, "run-limit-" + str(i)))
        assert all(
            r["status"] == "budget exhausted" and not r["attempts"]
            for r in result["rows"]
        )


def test_reservation():
    async def run():
        ledger = Ledger(Config(**DEFAULT, budget=0.002))

        async def attempt():
            try:
                cap = ledger.reserve("x", pricing("openai", MODEL["id"]), 1000, 1000)
            except BudgetError:
                return False
            await asyncio.sleep(0)
            ledger.settle("x", cap, None)
            return True

        assert sum(await asyncio.gather(*(attempt() for _ in range(50)))) == 1
        assert ledger.info()["reserved"] == 0.002 and ledger.info()["unknown"]

    asyncio.run(run())


def test_partial_cancel(client, monkeypatch):
    first = []

    async def slow(req):
        if req.method == "GET":
            return handler(req)
        if first:
            await asyncio.sleep(20)
        first.append(1)
        return wire("42")

    fake(monkeypatch, slow)
    h = headers(client)
    connect(client, h)
    url = launch(client, h, DEFAULT | {"count": 10})
    time.sleep(0.05)
    status = client.post(url + "/cancel", headers=h).json()
    assert status["state"] == "cancelled"
    results = client.get(url + "/results", headers=h).json()["rows"]
    assert {r["status"] for r in results} == {"completed", "cancelled", "not run"}
    assert all(
        not r["attempts"] and r["grade"]["score"] is None
        for r in results
        if r["status"] == "not run"
    )
    assert_sealed(client, h, url)
    assert status["budget"]["reserved"] > 0


def test_retry(client, monkeypatch):
    attempts = []

    def transient(req):
        if req.method == "GET":
            return handler(req)
        attempts.append(1)
        if len(attempts) == 1:
            return httpx.Response(429, headers={"retry-after": "0"})
        if len(attempts) == 2:
            raise httpx.ReadTimeout("unknown")
        return wire("20")

    fake(monkeypatch, transient)
    h = headers(client, batch=True)
    connect(client, h)
    url = launch(client, h, DEFAULT | {"count": 1})
    rec = wait(client, h, url)["rows"][0]
    assert (
        len(attempts) == 2
        and rec["status"] == "timed out"
        and rec["grade"]["score"] == None
    )
    client.post(url + "/retry", headers=h)
    rec = wait(client, h, url)["rows"][0]
    snapshot = client.get(url + "/report", headers=h).json()
    assert len(snapshot["previous_attempts"][0][0]["attempts"]) == 2
    assert (
        len(rec["attempts"]) == 3
        and rec["status"] == "completed"
        and rec["cost"] is None
    )


def test_exports_security(client, monkeypatch):
    fake(
        monkeypatch,
        lambda r: (
            handler(r) if r.method == "GET" else wire("=SUM(1+1)<script>bad()</script>")
        ),
    )
    h = headers(client)
    connect(client, h)
    url = launch(client, h)
    wait(client, h, url)
    html = client.get(url + "/report?format=html", headers=h)
    assert "<script>" not in html.text and "&lt;script&gt;" in html.text
    lines = csv.reader(
        io.StringIO(client.get(url + "/report?format=csv", headers=h).text)
    )
    assert all(not row[9].startswith("=") for row in lines)


def test_judge_error(client):
    h = headers(client)
    connect(client, h)
    url = launch(
        client,
        h,
        DEFAULT
        | dict(
            mode="rubric",
            judge=dict(provider="openai", id="gpt-4.1-mini-2025-04-14"),
            count=1,
        ),
    )
    row = wait(client, h, url)["rows"][0]
    assert [x["role"] for x in row["attempts"]] == ["model", "judge"]
    assert row["grade"]["verdict"] == "Needs review"


def test_individual_exports(client):
    h = headers(client)
    connect(client, h)
    second = MODEL | {"id": "gpt-4.1-mini-2025-04-14"}
    url = launch(client, h, DEFAULT | {"models": [MODEL, second]})
    wait(client, h, url)
    scope = "openai/gpt-4.1-mini"
    for ext in ("json", "html", "csv", "pdf"):
        res = client.get(
            url + "/report", headers=h, params={"model": scope, "format": ext}
        )
        assert res.status_code == 200 and second["id"].encode() not in res.content
        if ext == "json":
            report = res.json()
            assert list(report["metrics"]) == [scope]
            assert len(report["rows"]) == 5
            assert report["report"]["budget"]["requests"] == 5
            assert report["report"]["budget"]["cost"] == pytest.approx(
                sum(r["cost"] for r in report["rows"])
            )
    assert client.get(url + "/report?model=unknown", headers=h).status_code == 404
    assert len(client.get(url + "/report", headers=h).json()["rows"]) == 10


def test_manual_discovery_fallback(client, monkeypatch):
    fake(
        monkeypatch,
        lambda req: httpx.Response(403) if req.method == "GET" else wire("42"),
    )
    h = headers(client)
    params = dict(key=KEY, provider="openai")
    assert (
        client.post("/api/providers/connect", headers=h, json=params).status_code == 422
    )
    assert client.post(
        "/api/providers/connect", headers=h, json=params | dict(allow_manual=True)
    ).json()["manual_only"]
    assert wait(client, h, launch(client, h))["rows"][0]["response"] == "42"


def test_independent_web_origin(client):
    base = "http://127.0.0.1:5173"
    headers_ = {
        "Origin": base,
        "Sec-Fetch-Site": "cross-site",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type,idempotency-key,last-event-id",
    }
    reply = client.options("/api/benchmarks", headers=headers_)
    assert (
        reply.status_code == 200
        and reply.headers["access-control-allow-origin"] == base
    )
    assert client.get("/").status_code == 404
    reply = client.post(
        "/api/sessions", headers={"Origin": base, "Sec-Fetch-Site": "cross-site"}
    )
    assert (
        reply.status_code == 200
        and reply.headers["access-control-allow-origin"] == base
    )
    assert "set-cookie" not in reply.headers
    assert (
        client.post(
            "/api/sessions", headers={"Origin": "https://untrusted.example"}
        ).status_code
        == 403
    )
    denied = client.options(
        "/api/benchmarks", headers=headers_ | {"Origin": "https://untrusted.example"}
    )
    assert (
        denied.status_code == 400
        and "access-control-allow-origin" not in denied.headers
    )


def test_free_tier_is_explicit_and_per_model(client):
    h = headers(client)
    connect(client, h)
    cfg = DEFAULT | dict(
        policy="free",
        budget=0,
        models=[
            MODEL | dict(free_tier_confirmed=True),
            MODEL | dict(id="gpt-4.1-mini-2025-04-14"),
        ],
    )
    data = wait(client, h, launch(client, h, cfg))
    price = data["models"][0]["price"]
    assert (
        price["status"] == "user-confirmed free tier" and price["catalog_rates"][0] > 0
    )
    for row in data["rows"]:
        if row["model"] == "openai/gpt-4.1-mini":
            assert row["cost"] == 0 and row["status"] == "completed"
        else:
            assert row["status"] == "budget exhausted" and not row["attempts"]


def test_replacement_requires_new_approval(client):
    h = headers(client)
    connect(client, h)
    run = client.post(
        "/api/benchmarks", json=DEFAULT, headers=h | {"Idempotency-Key": "change-key"}
    ).json()
    connect(client, h, KEY + "2")
    assert (
        client.post("/api/benchmarks/" + run["id"] + "/start", headers=h).status_code
        == 409
    )


def test_no_conflicting_limits(client):
    h = headers(client)
    connect(client, h)
    assert (
        client.post(
            "/api/benchmarks/estimate",
            json=DEFAULT | dict(minimum=3, budget=2),
            headers=h,
        ).status_code
        == 422
    )


def test_user_prices_for_uncatalogued_ids(client):
    h = headers(client, batch=True)
    connect(client, h)
    new = MODEL | dict(id="new-model", rates=dict(input=2, output=4))
    cfg = DEFAULT | dict(models=[new], count=1)
    data = wait(client, h, launch(client, h, cfg))
    assert data["rows"][0]["cost"] == pytest.approx(0.00008)
    assert data["models"][0]["price"]["status"] == "user-supplied rates"
    blocked = wait(
        client, h, launch(client, h, cfg | dict(budget=0.0001), "new-model-2")
    )
    assert blocked["rows"][0]["status"] == "budget exhausted"
    for model in (
        new | dict(free_tier_confirmed=True),
        new | dict(rates=dict(input=0, output=0)),
        new | MODEL,
    ):
        assert (
            client.post(
                "/api/benchmarks/estimate", json=cfg | dict(models=[model]), headers=h
            ).status_code
            == 422
        )


def assert_sealed(c, h, url):
    session = app.state.store.items[h["Authorization"][7:]]
    assert session.sealed and not session.providers
    assert c.post(url + "/retry", headers=h).status_code == 409
    assert (
        c.post(
            "/api/providers/connect", json=dict(provider="openai", key=KEY), headers=h
        ).status_code
        == 409
    )
    assert (
        c.post(
            "/api/benchmarks",
            json=DEFAULT,
            headers={**h, "Idempotency-Key": "new-sealed-run"},
        ).status_code
        == 409
    )
    report = c.get(url + "/report", headers=h)
    assert report.status_code == 200 and KEY not in report.text
    assert c.get(url + "/report", headers=headers(c)).status_code == 404


def test_one_run_seals_execution_before_final_delivery(client):
    h = headers(client)
    connect(client, h)
    provider = app.state.store.items[h["Authorization"][7:]].providers["openai"]
    url = launch(client, h)
    res = client.get(url + "/events?include_report=true", headers=h)
    frames = [
        json.loads(x[6:]) for x in res.text.splitlines() if x.startswith("data: ")
    ]
    assert all("archive" not in f for f in frames[:-1])
    assert frames[-1]["archive"] == client.get(url + "/report", headers=h).json()
    assert provider.client.is_closed and not provider.client.headers
    assert_sealed(client, h, url)
