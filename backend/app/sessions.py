import asyncio, time, os, secrets, collections, hmac
from .providers import Failure
from .engine import Resources


class Session:
    def __init__(self, pool, batch=False):
        self.batch = batch
        self.sealed = False
        self.redactions = []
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
        if self.sealed or not self.active or self.remaining() <= 0:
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
        if self.sealed:
            raise Failure("Execution finished. Start a fresh session.", 409)
        if self.busy():
            raise Failure("Wait for the current run or cancel it first.", 409)

    def _fingerprint(self, text):
        return hmac.digest(self.auth.encode(), text.encode(), "sha256")

    async def seal(self):
        # No awaits between marking the session and detaching all clients.
        if self.sealed:
            return
        self.sealed = True
        providers, self.providers = self.providers, {}
        for p in providers.values():
            headers = p.client.headers
            key = (
                headers.get("authorization", "").removeprefix("Bearer ")
                or headers.get("x-api-key")
                or headers.get("x-goog-api-key")
            )
            # Continue rejecting pasted credentials in review notes without
            # retaining a usable key. Review notes are capped at 500 characters.
            if key and self.active:
                self.redactions.append((len(key), self._fingerprint(key)))
            headers.clear()
        await asyncio.gather(
            *(p.close() for p in providers.values()), return_exceptions=True
        )

    def secrets_in(self, text):
        if self.auth and self.auth in text:
            return True
        if self.sealed:
            return any(
                hmac.compare_digest(self._fingerprint(text[i : i + size]), digest)
                for size, digest in self.redactions
                for i in range(len(text) - size + 1)
            )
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
        self.redactions.clear()


class Store:
    def __init__(self):
        self.items = {}
        self.pool = Resources()
        self.creates = collections.deque()

    def new(self, batch=False):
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
        self.items[token] = Session(self.pool, batch)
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
