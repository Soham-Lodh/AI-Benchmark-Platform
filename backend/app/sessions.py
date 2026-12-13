import asyncio, time, os, secrets, collections
from .providers import Failure
from .engine import Resources


class Session:
    def __init__(self, pool):
        self.created = self.last = self.beat = time.monotonic()
        self.active = True
        self.providers = {}
        self.connection_versions = {}
        self.jobs = {}
        self.intents = {}
        self.probes = []
        self.pool = pool
        self.slots = asyncio.Semaphore(4)
        self.lock = asyncio.Lock()
        self.requests = collections.deque()
        self.pending = set()
        self.auth = ""
        self.exporting = False
        self.dispatched = 0
        self.breakers = {}
        self.streams = 0

    def available_call(self):
        if not self.active or self.remaining() <= 0:
            raise Failure("Session ended.", 401)
        if self.dispatched >= int(os.getenv("MB_TOTAL_REQUESTS", "6000")):
            raise Failure("Session request limit reached.", 429)

    def remaining(self, include_lease=True):
        now = time.monotonic()
        return (
            min(
                self.created + int(os.getenv("MB_LIFETIME", "28800")),
                self.beat + int(os.getenv("MB_LEASE", "120"))
                if include_lease
                else float("inf"),
                self.last + int(os.getenv("MB_IDLE", "1800")),
            )
            - now
        )

    def busy(self):
        return any(j.state in ("running", "cancelling") for j in self.jobs.values())

    def job(self, key):
        if key not in self.jobs:
            raise Failure("Run not found.", 404)
        return self.jobs[key]

    def available(self):
        if not self.active:
            raise Failure("Session ended.", 401)
        if self.busy():
            raise Failure("Wait for the current run or cancel it first.", 409)

    def secrets_in(self, text):
        if self.auth and self.auth in text:
            return True
        return any(
            k in text
            for p in self.providers.values()
            for k in [
                p.client.headers.get("authorization", "").removeprefix("Bearer ")
                or p.client.headers.get("x-api-key")
                or p.client.headers.get("x-goog-api-key")
            ]
            if k
        )

    async def terminate(self):
        self.active = False
        for t in list(self.pending):
            if t != asyncio.current_task():
                t.cancel()
        await asyncio.gather(
            *(j.cancel() for j in list(self.jobs.values())), return_exceptions=True
        )
        await asyncio.gather(
            *(p.close() for p in list(self.providers.values())), return_exceptions=True
        )
        self.providers.clear()
        self.jobs.clear()
        self.intents.clear()
        self.probes.clear()
        self.auth = ""


class Store:
    def __init__(self):
        self.items = {}
        self.pool = Resources()
        self.creates = collections.deque()

    def new(self):
        now = time.monotonic()
        while self.creates and self.creates[0] < now - 60:
            self.creates.popleft()
        if (
            len(self.items) >= int(os.getenv("MB_SESSIONS", "32"))
            or len(self.creates) >= 80
        ):
            raise Failure("Session capacity reached. Retry shortly.", 429)
        self.creates.append(now)
        token = secrets.token_urlsafe(36)
        self.items[token] = Session(self.pool)
        self.items[token].auth = token
        return token

    async def get(self, token, touch=True):
        s = self.items.get(token)
        if not s or not s.active:
            raise Failure("Session expired. Start a new session.", 401)
        if s.remaining() <= 0:
            await self.end(token)
            raise Failure("Session expired.", 401)
        now = time.monotonic()
        while s.requests and s.requests[0] < now - 60:
            s.requests.popleft()
        if len(s.requests) >= 200:
            raise Failure("Slow down and retry shortly.", 429)
        s.requests.append(now)
        if touch:
            s.last = now
        return s

    async def end(self, token):
        s = self.items.pop(token, None)
        if s:
            await s.terminate()

    async def sweep(self):
        while True:
            await asyncio.sleep(5)
            await asyncio.gather(
                *(
                    self.end(k)
                    for k, v in list(self.items.items())
                    if v.remaining() <= 0
                )
            )
