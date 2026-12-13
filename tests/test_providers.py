import asyncio, json, httpx, pytest
from backend.providers import PROVIDERS, Failure, normalized_error
from backend.bank.agents import TOOL
from backend.engine import prepare, Job
from backend.sessions import Store
from backend.models import Config
from backend.catalog import select
from backend.results import metrics
from .test_api import MODEL, KEY, wire

CASES = {
    "openai": (
        "api.openai.com",
        "gpt-4.1-mini",
        "/v1/responses",
        wire("one", dict(to="B")).json(),
    ),
    "anthropic": (
        "api.anthropic.com",
        "claude-sonnet-4-6",
        "/v1/messages",
        dict(
            content=[
                dict(type="text", text="one"),
                dict(type="tool_use", name="step", input={"to": "B"}),
            ],
            stop_reason="tool_use",
            usage=dict(input_tokens=20, output_tokens=10),
        ),
    ),
    "gemini": (
        "generativelanguage.googleapis.com",
        "gemini-3.1-flash-lite",
        "/v1beta/models/gemini-3.1-flash-lite:generateContent",
        dict(
            candidates=[
                dict(
                    finishReason="STOP",
                    content={
                        "parts": [
                            {"text": "one"},
                            {"functionCall": {"name": "step", "args": {"to": "B"}}},
                        ]
                    },
                )
            ],
            usageMetadata=dict(promptTokenCount=20, candidatesTokenCount=10),
        ),
    ),
    "groq": (
        "api.groq.com",
        "openai/gpt-oss-20b",
        "/openai/v1/chat/completions",
        dict(
            choices=[
                dict(
                    finish_reason="tool_calls",
                    message=dict(
                        content="one",
                        tool_calls=[
                            {"function": {"name": "step", "arguments": '{"to":"B"}'}}
                        ],
                    ),
                )
            ],
            usage=dict(prompt_tokens=20, completion_tokens=10),
        ),
    ),
}


@pytest.mark.parametrize("kind", CASES)
def test_provider(kind):
    host, model, path, out = CASES[kind]
    requests = []

    def server(r):
        requests.append(r.method)
        assert r.url.host == host and KEY not in str(r.url)
        assert KEY in str(dict(r.headers))
        if r.method == "GET":
            if kind == "gemini":
                if "pageToken" not in r.url.params:
                    return httpx.Response(
                        200,
                        json={
                            "models": [{"name": "models/alpha"}],
                            "nextPageToken": "next",
                        },
                    )
                return httpx.Response(
                    200,
                    json={
                        "models": [
                            {
                                "name": "models/" + model,
                                "supportedGenerationMethods": ["generateContent"],
                            }
                        ]
                    },
                )
            if kind == "anthropic" and "after_id" not in r.url.params:
                return httpx.Response(
                    200,
                    json={
                        "data": [{"id": "alpha"}],
                        "has_more": True,
                        "last_id": "alpha",
                    },
                )
            return httpx.Response(200, json={"data": [{"id": model}]})
        assert r.url.path == path
        assert b"step" in r.content and b"hello" in r.content
        assert kind == "groq" or b"inputpng" in r.content
        if kind == "openai":
            assert json.loads(r.content)["store"] is False
        return httpx.Response(200, json=out)

    async def go():
        p = PROVIDERS[kind](KEY, httpx.MockTransport(server))
        catalog = await p.validate_credentials()
        assert len(catalog) == (2 if kind in ["anthropic", "gemini"] else 1)
        assert catalog[model]["text"]
        img = "inputpng" if kind != "groq" else None
        result = await p.generate_with_tools(
            p.prepare(model, "hello", 500, {}, img, TOOL)
        )
        assert (
            result.text == "one"
            and result.action == {"to": "B"}
            and result.usage["input"] == 20
            and result.usage["output"] == 10
        )
        with pytest.raises(Failure):
            p.prepare("../models", "", 100)
        await p.close()
        assert p.client.is_closed

    asyncio.run(go())


def test_redirect():
    async def go():
        with pytest.raises(Failure):
            p = PROVIDERS["openai"](
                KEY,
                httpx.MockTransport(
                    lambda req: httpx.Response(
                        302, headers={"location": "https://test.invalid"}
                    )
                ),
            )
            await p.list_models()

    asyncio.run(go())


def test_backoff():
    e = normalized_error(httpx.Response(429, headers={"Retry-After": "30"}))
    assert e.delay == 30 and e.status == 429


def test_redaction():
    async def go():
        p = PROVIDERS["openai"](KEY, httpx.MockTransport(lambda req: wire(KEY)))
        with pytest.raises(Failure):
            await p.generate(p.prepare(MODEL["id"], "hello", 500))
        await p.close()

    asyncio.run(go())


def test_live_simulator():
    async def go():
        store = Store()
        tok = store.new()
        s = store.items[tok]
        cfg = Config(
            models=[MODEL], categories=["agents"], mode="agents", count=10, seed=8
        )
        qs = select(cfg)

        def handler(req):
            msg = json.loads(req.content)["input"][0]["content"][0]["text"]
            q = next(x for x in qs if msg.startswith(x["prompt"]))
            trace = json.loads(msg.split("history: ")[-1])
            pos = len(trace[-1]["path"]) - 1 if trace else 0
            return wire("move", {"to": q["expected"][pos]})

        s.providers["openai"] = PROVIDERS["openai"](KEY, httpx.MockTransport(handler))
        job = Job(s, cfg, prepare(s, cfg, qs))
        s.jobs[job.id] = job
        job.start()
        await job.runner
        assert all(x["grade"]["score"] == 1 for x in job.rows.values())
        assert (
            metrics(list(job.rows.values()))["openai/gpt-4.1-mini"]["agent_success"]
            == 1
        )
        await store.end(tok)

    asyncio.run(go())
