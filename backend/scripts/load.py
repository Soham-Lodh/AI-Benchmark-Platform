"""End-to-end application timing with HTTPX in-memory transport, no external traffic."""

import os, platform, time, asyncio, json, httpx
from app.catalog import select
from app.models import Config
from app.providers import OpenAI
from app.sessions import Store
from app.engine import prepare, Job
from app.results import metrics
from pathlib import Path


async def measure():
    os.environ.update(MB_RPM="100000", MB_TPM="100000000")
    counts = {"live": 0, "peak": 0, "calls": 0}

    async def mock(req):
        counts["live"] += 1
        counts["peak"] = max(counts["peak"], counts["live"])
        counts["calls"] += 1
        await asyncio.sleep(0.01)
        counts["live"] -= 1
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": "Final: 0"}],
                    }
                ],
                "usage": {"input_tokens": 100, "output_tokens": 5},
            },
        )

    store = Store()
    token = store.new()
    s = store.items[token]
    cfg = Config(
        models=[
            dict(provider="openai", id=n)
            for n in ("gpt-4.1-mini", "gpt-4.1-mini-2025-04-14")
        ],
        mode="models",
        count=100,
        seed=88,
        budget=10,
    )
    s.providers["openai"] = OpenAI("local-test-only", httpx.MockTransport(mock))
    start = time.perf_counter()
    job = Job(s, cfg, prepare(s, cfg, await store.pool.cpu(select, cfg)))
    s.jobs[job.id] = job
    ready = time.perf_counter()
    again = await store.pool.cpu(select, cfg)
    warmed = time.perf_counter()
    assert again == job.manifest["questions"]
    dispatch = time.perf_counter()
    job.start()
    await job.runner
    end = time.perf_counter()
    rows = list(job.rows.values())
    summary = metrics(rows)
    elapsed = time.perf_counter() - end
    assert (
        len(rows) == 200
        and all(r["status"] == "completed" for r in rows)
        and counts["peak"] == 3
    )
    assert all(not r["grade"]["score"] for r in rows if r["status"] != "completed")
    record = {
        "environment": platform.system()
        + " "
        + platform.machine()
        + " Python "
        + platform.python_version(),
        "test": "200 tasks, two model IDs, one mocked provider, 10 ms injected network sleep. RPM and TPM set high for this process. Synthetic zero responses, no real inference.",
        "setup_seconds": round(ready - start, 4),
        "repeat_selection_seconds": round(warmed - ready, 5),
        "scheduler_seconds_including_mock_wait": round(end - dispatch, 4),
        "aggregation_seconds": round(elapsed, 5),
        "tasks_per_second": round(len(rows) / (end - dispatch), 2),
        "peak_parallel_requests": counts["peak"],
        "requests": counts["calls"],
        "completed": sum(v["completed"] for v in summary.values()),
        "graded": sum(v["graded"] for v in summary.values()),
    }
    print(record)
    Path("docs/performance.json").write_text(json.dumps(record, indent=2))
    await store.end(token)


if __name__ == "__main__":
    asyncio.run(measure())
