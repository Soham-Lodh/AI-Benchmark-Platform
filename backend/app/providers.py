"""Provider HTTP boundaries. No user-controlled base URLs, redirects, retries or error bodies."""

import asyncio, datetime, email.utils, json, re
import httpx
from dataclasses import dataclass

MODEL_ID = r"^[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,139}$"


def safe_id(name):
    return bool(
        isinstance(name, str) and re.fullmatch(MODEL_ID, name) and ".." not in name
    )


class Failure(Exception):
    def __init__(
        self, message="Provider returned an unexpected response.", status=502, delay=0
    ):
        self.status, self.delay = status, delay
        super().__init__(message)


def normalized_error(response):
    status = response.status_code
    retry = response.headers.get("retry-after", "0")
    try:
        delay = max(0, float(retry))
    except ValueError:
        try:
            delay = max(
                0,
                (
                    email.utils.parsedate_to_datetime(retry)
                    - datetime.datetime.now(datetime.timezone.utc)
                ).total_seconds(),
            )
        except Exception:
            delay = 0
    return Failure(
        {
            400: "Request rejected. Check the model and settings.",
            401: "Provider rejected this key.",
            403: "Key lacks access to this resource.",
            404: "Model or endpoint unavailable.",
            429: "Provider rate limit reached.",
            503: "Provider temporarily unavailable.",
        }.get(status, "Provider request failed."),
        status,
        delay,
    )


@dataclass
class Answer:
    text: str
    usage: dict | None
    finish: str
    action: dict | None = None


def usage(data, kind):
    if not isinstance(data, dict) or not data:
        return None
    fields = {
        "input_tokens",
        "output_tokens",
        "cache_read_input_tokens",
        "cache_creation_input_tokens",
        "promptTokenCount",
        "candidatesTokenCount",
        "cachedContentTokenCount",
        "thoughtsTokenCount",
        "prompt_tokens",
        "completion_tokens",
    }
    if any(
        type(data[k]) is not int or not 0 <= data[k] <= 10_000_000
        for k in fields.intersection(data)
    ):
        return None
    if not data:
        return None
    if kind == "gemini":
        i = data.get("promptTokenCount")
        r = data.get("thoughtsTokenCount", 0)
        o = data.get("candidatesTokenCount")
        if o is not None:
            o += r
        c = data.get("cachedContentTokenCount", 0)
    elif kind == "groq":
        i, o = data.get("prompt_tokens"), data.get("completion_tokens")
        r = (data.get("completion_tokens_details") or {}).get("reasoning_tokens")
        c = (data.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
    else:
        i, o = data.get("input_tokens"), data.get("output_tokens")
        r = (data.get("output_tokens_details") or {}).get("reasoning_tokens")
        c = (data.get("input_tokens_details") or {}).get("cached_tokens", 0)
        if kind == "anthropic":
            c = data.get("cache_read_input_tokens", 0)
            if i is not None:
                i += c + data.get("cache_creation_input_tokens", 0)
    if not all(type(x) == int and 0 <= x <= 10000000 for x in (i, o, c)) or c > i:
        return None
    if r is not None and (type(r) is not int or not 0 <= r <= o):
        return None
    return dict(
        input=i,
        output=o,
        cached=c,
        reasoning=r,
        cache_write=data.get("cache_creation_input_tokens", 0),
    )


def action(name, args):
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {}
    return args if name == "step" and type(args) == dict else {}


def normalize(text, u, finish, tool):
    f = str(finish).lower()
    f = (
        "length"
        if f in ("length", "max_tokens", "incomplete", "max_output_tokens")
        else "refused"
        if f in ("safety", "refusal", "content_filter", "blocked", "refused")
        else "tool"
        if tool is not None
        else "stop"
        if f in ("completed", "stop", "end_turn")
        else f
    )
    if f not in ("stop", "length", "refused", "tool") or not isinstance(text, str):
        raise Failure("Provider returned an unsupported finish state or content.")
    if tool is not None and len(json.dumps(tool)) > 256:
        raise Failure("Tool call exceeds the simulator limit.")
    if not text and tool is None and f == "stop":
        raise Failure("Provider returned no visible content.")
    if len(text.encode()) > 65536:
        raise Failure("Response exceeds the 64 KiB limit.")
    return Answer(text, u, f, tool)


class Adapter:
    def __init__(self, key, transport=None):
        self.client = httpx.AsyncClient(
            base_url=self.url,
            headers=self.auth(key),
            trust_env=False,
            follow_redirects=False,
            transport=transport,
            timeout=20,
            limits=httpx.Limits(max_connections=4),
        )
        self.catalog = {}
        self.verified = set()

    def auth(self, key):
        return {"Authorization": "Bearer " + key}

    async def request(self, path, body=None, params=None):
        try:
            async with self.client.stream(
                "POST" if body is not None else "GET", path, json=body, params=params
            ) as res:
                if not res.is_success:
                    raise normalized_error(res)
                raw = bytearray()
                async for chunk in res.aiter_bytes(32768):
                    raw.extend(chunk)
                    if len(raw) > 1048576:
                        raise Failure("Provider payload exceeds 1 MiB.")
                for header in ("authorization", "x-api-key", "x-goog-api-key"):
                    secret = self.client.headers.get(header, "").removeprefix("Bearer ")
                    if secret and secret.encode() in raw:
                        raise Failure(
                            "Provider echoed sensitive material. Response discarded."
                        )
                parsed = json.loads(raw, parse_constant=lambda _: None)
                if not isinstance(parsed, dict):
                    raise Failure()
                normalized = json.dumps(parsed, ensure_ascii=False, allow_nan=False)
                if any(
                    key and key in normalized
                    for key in [
                        self.client.headers.get(h, "").removeprefix("Bearer ")
                        for h in ("authorization", "x-api-key", "x-goog-api-key")
                    ]
                ):
                    raise Failure(
                        "Provider echoed sensitive material. Response discarded."
                    )
                return parsed
        except httpx.TimeoutException:
            raise asyncio.TimeoutError from None
        except (httpx.HTTPError, ValueError, RecursionError):
            raise Failure("Cannot read the provider response.") from None

    async def list_models(self):
        params = {}
        models = {}
        for page in range(30):
            payload = await self.request("models", params=params)
            items = payload.get("models" if self.kind == "gemini" else "data")
            if not isinstance(items, list):
                raise Failure()
            for row in items:
                if not isinstance(row, dict):
                    raise Failure()
                name = str(row.get("id") or row.get("name", "")).removeprefix("models/")
                if len(models) >= 2000:
                    break
                if safe_id(name):
                    models[name] = self.resolve_capabilities(name, row)
            if payload.get("nextPageToken"):
                params = {"pageToken": payload["nextPageToken"]}
            elif payload.get("has_more") and payload.get("last_id"):
                params = {"after_id": payload["last_id"]}
            else:
                break
            if len(models) >= 2000:
                break
        self.catalog = models
        return models

    async def validate_credentials(self):
        async with asyncio.timeout(30):
            return await self.list_models()

    def resolve_capabilities(self, name, row=None):
        row = row or {}
        bad = bool(
            re.search(
                "embedding|whisper|moderation|dall-e|tts|transcri|realtime|image-gen|gpt-image|audio|sora|veo-|imagen-|guard|orpheus|compound|computer-use|deep-research",
                name,
                re.I,
            )
        )
        if (
            "supportedGenerationMethods" in row
            and "generateContent" not in row["supportedGenerationMethods"]
        ):
            bad = True
        known = name.startswith(
            (
                "claude-",
                "gpt-4.1",
                "gpt-4o",
                "gpt-5",
                "gemini-2.5",
                "gemini-3",
                "openai/gpt-oss-",
                "llama-3.",
                "meta-llama/llama-4-",
                "o3",
                "o4-",
            )
        )
        if self.kind == "gemini" and "/" in name:
            bad = True
        ok = (
            False
            if bad or row.get("active") is False
            else True
            if known
            or name in self.verified
            or "generateContent" in row.get("supportedGenerationMethods", [])
            else None
        )
        image = ok if self.kind != "groq" or "llama-4-" in name else False
        temp = (
            ok
            if ok
            and name.startswith(
                (
                    "gpt-4",
                    "llama",
                    "meta-llama",
                    "gemini-2.5",
                    "claude-3",
                    "claude-sonnet-4-5",
                )
            )
            else None
        )
        cap = dict(
            text=ok,
            image=image,
            tools=ok if known else None,
            structured=True
            if known and ok and self.kind in ("openai", "gemini")
            else None,
            temperature=temp,
            streaming=ok if known else None,
            reasoning=True
            if name.startswith(("gpt-5", "o3", "o4-", "openai/gpt-oss"))
            else None,
            seed=True if self.kind == "groq" and ok else None,
            usage=ok,
            context=row.get("inputTokenLimit")
            or row.get("context_window")
            or row.get("max_input_tokens"),
            output_limit=row.get("outputTokenLimit")
            or row.get("max_output_tokens")
            or row.get("max_completion_tokens"),
        )
        if name.startswith("gpt-4.1"):
            cap.update(context=1047576, output_limit=32768)
        return cap

    def details(self, name):
        cap = self.catalog.get(name) or self.resolve_capabilities(name)
        state = (
            "verified"
            if name in self.verified
            else "unsupported"
            if cap["text"] == False
            else "compatible"
            if cap["text"]
            else "discovered"
            if name in self.catalog
            else "unknown"
        )
        return dict(
            id=name,
            provider=self.kind,
            cap=cap,
            state=state,
            discovered=name in self.catalog,
        )

    def estimate_input_tokens(self, body):
        return len(json.dumps(body, ensure_ascii=False).encode()) + 256

    def prepare(self, name, prompt, limit, opts=None, image=None, tool=None):
        if not safe_id(name) or self.details(name)["cap"]["text"] is False:
            raise Failure("Unsupported model.")
        return self.encode(name, prompt, limit, opts or {}, image, tool)

    async def generate(self, prepared):
        try:
            return self.decode(await self.request(*prepared))
        except (IndexError, KeyError, AttributeError, TypeError, ValueError):
            raise Failure() from None

    generate_with_tools = generate

    async def close(self):
        await self.client.aclose()
        self.client.headers.clear()
        self.catalog.clear()
        self.verified.clear()


class OpenAI(Adapter):
    kind = "openai"
    url = "https://api.openai.com/v1/"

    def encode(self, name, prompt, limit, opts, image, tool):
        parts = [dict(type="input_text", text=prompt)]
        if image:
            parts.append(
                dict(type="input_image", image_url="data:image/png;base64," + image)
            )
        data = dict(
            model=name,
            input=[dict(role="user", content=parts)],
            store=False,
            max_output_tokens=limit,
            **opts,
        )
        if tool:
            data.update(
                tools=[dict(type="function", **tool)],
                tool_choice="required",
                parallel_tool_calls=False,
            )
        return "responses", data

    def decode(self, p):
        out = []
        call = None
        end = p["status"]
        if end not in ("completed", "incomplete"):
            raise Failure("OpenAI could not complete generation.")
        for m in p["output"]:
            if m["type"] == "message":
                for c in m["content"]:
                    if c.get("refusal"):
                        end = "refused"
                        out.append(c["refusal"])
                    elif c["type"] == "output_text":
                        out.append(c["text"])
            elif m["type"] == "function_call":
                call = action(m["name"], m["arguments"])
        return normalize("\n".join(out), usage(p.get("usage"), self.kind), end, call)


class Anthropic(Adapter):
    kind = "anthropic"
    url = "https://api.anthropic.com/v1/"

    def auth(self, key):
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}

    def encode(self, name, prompt, limit, opts, image, tool):
        parts = [dict(type="text", text=prompt)]
        if image:
            parts.insert(
                0,
                dict(
                    type="image",
                    source=dict(type="base64", media_type="image/png", data=image),
                ),
            )
        data = dict(
            model=name,
            messages=[dict(role="user", content=parts)],
            max_tokens=limit,
            **opts,
        )
        if tool:
            data.update(
                tools=[
                    dict(
                        name=tool["name"],
                        description=tool["description"],
                        input_schema=tool["parameters"],
                    )
                ],
                tool_choice={"type": "auto"},
            )
        return "messages", data

    def decode(self, p):
        parts = p["content"]
        call = next(
            (action(c["name"], c["input"]) for c in parts if c["type"] == "tool_use"),
            None,
        )
        return normalize(
            "\n".join(c["text"] for c in parts if c["type"] == "text"),
            usage(p.get("usage"), self.kind),
            p["stop_reason"],
            call,
        )


class Gemini(Adapter):
    kind = "gemini"
    url = "https://generativelanguage.googleapis.com/v1beta/"

    def auth(self, key):
        return {"x-goog-api-key": key}

    def encode(self, name, prompt, limit, opts, image, tool):
        parts = [{"text": prompt}]
        if image:
            parts.append({"inlineData": {"mimeType": "image/png", "data": image}})
        data = dict(
            contents=[dict(role="user", parts=parts)],
            generationConfig=dict(maxOutputTokens=limit, **opts),
        )
        if tool:
            data.update(
                tools=[dict(functionDeclarations=[tool])],
                toolConfig={"functionCallingConfig": {"mode": "ANY"}},
            )
        return "models/" + name + ":generateContent", data

    def decode(self, p):
        c = (p.get("candidates") or [{}])[0]
        parts = c.get("content", {}).get("parts", [])
        call = next(
            (
                action(f["name"], f.get("args"))
                for f in (x.get("functionCall") for x in parts)
                if f
            ),
            None,
        )
        return normalize(
            "\n".join(x["text"] for x in parts if "text" in x and not x.get("thought")),
            usage(p.get("usageMetadata"), self.kind),
            c.get("finishReason", "blocked"),
            call,
        )


class Groq(Adapter):
    kind = "groq"
    url = "https://api.groq.com/openai/v1/"

    def encode(self, name, prompt, limit, opts, image, tool):
        content = (
            prompt
            if not image
            else [
                dict(type="text", text=prompt),
                dict(
                    type="image_url",
                    image_url=dict(url="data:image/png;base64," + image),
                ),
            ]
        )
        data = dict(
            model=name,
            messages=[dict(role="user", content=content)],
            max_completion_tokens=limit,
            **opts,
        )
        if tool:
            data.update(
                tools=[dict(type="function", function=tool)], tool_choice="required"
            )
        return "chat/completions", data

    def decode(self, p):
        c = p["choices"][0]
        msg = c["message"]
        call = next(
            (
                action(x["function"]["name"], x["function"]["arguments"])
                for x in msg.get("tool_calls") or []
            ),
            None,
        )
        return normalize(
            msg.get("content") or "",
            usage(p.get("usage"), self.kind),
            c["finish_reason"],
            call,
        )


PROVIDERS = {p.kind: p for p in (OpenAI, Anthropic, Gemini, Groq)}
