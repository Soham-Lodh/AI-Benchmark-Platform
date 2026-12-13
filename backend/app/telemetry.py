"""Optional process totals. No URLs, request data, identifiers or model content."""

from collections import Counter
import asyncio, json, logging, os, time


class Totals:
    def __init__(self):
        self.values = Counter()
        self.started = time.monotonic()

    def record(self, kind, seconds, failed=False):
        if kind not in {"api_headers", "inference", "grading", "jobs"}:
            return
        self.values[kind + "_count"] += 1
        self.values[kind + "_ms"] += round(seconds * 1000)
        self.values[kind + "_errors"] += int(failed)

    async def publish(self, store):
        while True:
            await asyncio.sleep(60)
            if os.getenv("MB_METRICS_LOG", "false").lower() != "true":
                continue
            record = dict(
                self.values,
                uptime_s=int(time.monotonic() - self.started),
                sessions=len(store.items),
                active_runs=sum(s.busy() for s in store.items.values()),
                saturated=store.pool.global_slots.locked(),
                cpu_s=round(time.process_time(), 2),
            )
            logging.getLogger("uvicorn.error").info(json.dumps(record))


totals = Totals()
