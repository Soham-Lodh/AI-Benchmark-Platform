"""Regression tests using local fixtures only."""

import httpx, pytest
from app.main import app
from app.providers import usage
from .test_api import (
    client,
    connect,
    headers,
    launch,
    wait,
    DEFAULT,
    MODEL,
    fake,
    handler,
    KEY,
)


@pytest.mark.parametrize(
    "extra",
    [
        {"budget": True},
        {"policy": "uncapped", "budget": "1"},
        {"count": 2.9},
        {"models": [MODEL | {"free_tier_confirmed": "yes"}]},
        {"categories": ["math", "math"]},
    ],
)
def test_strict_config(client, extra):
    h = headers(client)
    connect(client, h)
    assert (
        client.post(
            "/api/benchmarks/estimate", headers=h, json=DEFAULT | extra
        ).status_code
        == 422
    )


def test_ownership_and_sensitive_input(client):
    h = headers(client)
    peer = headers(client)
    connect(client, h)
    url = launch(client, h)
    r = wait(client, h, url)["rows"][0]
    for suffix in ["/results", "/events", "/metrics", "/report"]:
        assert client.get(url + suffix, headers=peer).status_code == 404
    assert client.post(url + "/cancel", headers=peer).status_code == 404
    for secret in (h["Authorization"][7:], KEY):
        assert (
            client.post(
                url + "/reviews",
                json=dict(task=r["id"], reason=secret, score=1),
                headers=h,
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/providers/openai/models/test",
                json=dict(id=secret, budget=1, confirmed=True),
                headers=h,
            ).status_code
            == 409
        )
        assert secret not in client.get(url + "/report", headers=h).text
    assert (
        client.post(
            "/api/providers/openai/models/test",
            json=dict(id=MODEL["id"], budget=1, confirmed=1),
            headers=h,
        ).status_code
        == 409
    )
    denied = client.post("/api/sessions", headers={"Origin": "https://wrong.example"})
    assert (
        denied.headers["cache-control"] == "no-store"
        and "noindex" in denied.headers["x-robots-tag"]
    )


def test_rate_and_session_dispatch_limits(client, monkeypatch):
    monkeypatch.setenv("MB_TOTAL_REQUESTS", "2")
    h = headers(client, batch=True)
    connect(client, h)
    for i in range(2):
        data = wait(client, h, launch(client, h, nonce=f"test-cap-{i}"))
        assert sum(len(r["attempts"]) for r in data["rows"]) == (2 if i == 0 else 0)
    s = app.state.store.items[h["Authorization"][7:]]
    s.requests.extend([s.last] * 200)
    assert client.get("/api/benchmarks", headers=h).status_code == 429


def test_provider_circuit(client, monkeypatch):
    fake(
        monkeypatch,
        lambda req: handler(req) if req.method == "GET" else httpx.Response(503),
    )
    h = headers(client)
    connect(client, h)
    data = wait(client, h, launch(client, h, DEFAULT | {"count": 12}))
    assert any(
        "paused" in (r["error"] or "") and not r["attempts"] for r in data["rows"]
    )
    assert all(r["grade"]["score"] is None for r in data["rows"])


def test_bad_metering_stays_unknown():
    assert (
        usage(
            {
                "promptTokenCount": 3,
                "candidatesTokenCount": 5,
                "thoughtsTokenCount": -2,
            },
            "gemini",
        )
        is None
    )
    assert (
        usage(
            {
                "input_tokens": 100,
                "output_tokens": 50,
                "cache_creation_input_tokens": -40,
            },
            "anthropic",
        )
        is None
    )


def test_throttle_announces_wait_once(monkeypatch):
    import asyncio, time
    from app.engine import Throttle

    async def run():
        monkeypatch.setenv("MB_RPM", "1")
        guard = Throttle()
        guard.calls.append((time.monotonic() - 59.96, 1))
        notices = []
        await guard.wait(1, lambda: notices.append("waiting"))
        assert notices == ["waiting"] and len(guard.calls) == 1

    asyncio.run(run())
