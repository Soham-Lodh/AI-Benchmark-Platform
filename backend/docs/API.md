# ModelBench HTTP API

The FastAPI project serves only HTTP and server-sent events. Its development origin is `http://127.0.0.1:8000`. Paths below start at the origin. No cookies are used. Browser requests must come from an exact entry in `MB_FRONTEND_ORIGINS`. Use HTTPS outside local development.

## Session lifecycle

1. Check `GET /healthz` or `GET /readyz`. They return status, bank version and the generated-code execution flag. They do not contact providers.
2. Send `POST /api/sessions` with JSON `{}`. Keep the returned opaque token in memory. Use `Authorization: Bearer <token>` on all remaining API requests, including the progress stream. Never put it in a URL.
3. Send `POST /api/sessions/heartbeat` every 15 seconds. The response includes remaining idle or lifetime seconds and connected provider names. Heartbeats and streaming do not reset the inactivity limit.
4. By default the first live completion or cancellation seals execution and disconnects provider clients before the terminal event. The bearer token still authorizes that session’s reports, reviews and exports until expiry. A sealed session cannot connect a key, probe a provider, retry or run again.
5. To stop work and retain results, POST to the run’s cancel endpoint first. Wait for its terminal report, then use DELETE on /api/sessions/current to remove all server data. HTTP 401 invalidates the token. Retain already delivered reports only in tab memory.

For programmatic multi-run experiments, POST /api/sessions?batch=true explicitly opts into the original reusable session at creation. Keys remain until disconnect, deletion or expiry in that mode. It cannot be enabled on an existing session. The browser never requests batch mode.

Use `Content-Type: application/json` for JSON bodies. Send bounded requests of at most 32 KiB with a content length. API errors use an `error` string. HTTP 403 can indicate an origin or TLS issue, 409 a state conflict, 422 invalid settings or a rejected credential, 429 quota exhaustion, 502 a provider failure and 504 a timeout. Inference errors after a run starts appear on the task record.

## Providers

| Method and path | Behavior |
| --- | --- |
| POST /api/providers/connect | Send `provider` and `key` in the JSON body. Validates via model listing and returns a catalog page. Repeating replaces the connection on success. |
| GET /api/providers/{provider}/models | Search with `q`, filter by `feature` such as text, image or tools and page with `offset` and `limit` up to 200. Use `manual` with an exact URL-encoded model ID for a single capability description. |
| POST /api/providers/{provider}/models/test | Explicit, potentially billable text probe. Body includes `id`, `confirmed: true`, a separate USD `budget` up to 5 and optional `uncapped`. |
| DELETE /api/providers/{provider} | Closes that provider client. Replacement and removal are unavailable while a job runs. |

Allowed IDs are `openai`, `gemini`, `anthropic` and `groq`. Connection attempts with `allow_manual: true` can fall back to an unverified manual connection on certain listing errors or timeouts. A 401 from the provider always rejects the key. Manual ID lookup makes no inference call. Capability descriptions combine provider metadata and family heuristics. Only a successful probe gives verified status. It verifies a text call, not every capability.

## Questions and benchmark setup

Use GET under `/api/questions/` with `metadata`, `categories`, `presets` or a base ID such as `math-01?v=0`. Variant 0 is the base task, 1 through 10 are alternate instances. The question endpoint omits the answer.

Submit the same configuration to `POST /api/benchmarks/estimate` and then, after review, `POST /api/benchmarks`. Only creation requires an `Idempotency-Key` header of 8–100 characters. Reuse it for retries of that creation request only. A successful creation returns a ready job with an `id`, estimates and a manifest digest. No inference begins before start.

```json
{
  "models": [{"provider":"openai","id":"gpt-4.1-mini"}],
  "categories":["math","logic"],
  "difficulties":["Advanced","Expert"],
  "mode":"models",
  "count":5,
  "repetitions":2,
  "policy":"strict",
  "budget":1,
  "minimum":0.01,
  "per_model":0.8,
  "max_output":1024,
  "max_requests":20,
  "timeout":60,
  "seed":42
}
```

- Select 1–6 distinct models, 1–300 questions, 1–5 repetitions and at most 1,800 scheduled tasks. A category filter must leave enough distinct base tasks. Seed 0 uses base questions. Other seeds control instance selection and ordering. Model outputs can vary.
- Modes are `mixed`, `models`, `agents` and `rubric`. Agent turn limit `turns` defaults to 7 with a maximum of 10. Rubrics require an explicit selection excluding agents, coding, data and SQL. An optional distinct `judge` model receives the candidate response, task and reference. Use only with consent to share this data.
- Temperature is optional in [0, 1]. Unsupported generation controls are omitted. Timeout is 5–300 seconds per attempt. Output tokens range from 64 to 8,192. The request cap is 1–5,000.
- Strict budgets reserve an estimated maximum for each request and reject unpriced calls. The minimum is advisory. For an ID without catalog pricing, a model may include `"rates":{"input":2,"output":4}` in USD per million tokens. These example numbers are hypothetical. Cached input uses the input rate. Verify your own rates before submission.
- `free` blocks calls without `"free_tier_confirmed":true` on the corresponding model. This flag records your own confirmation and removes that model's dollar reservation even under strict policy. Use it only if the account cannot be billed. `uncapped` disables dollar limits. Request caps still apply. Probe billing is always separate.

## Jobs and reports

Use `GET /api/benchmarks` for session history. The following suffixes are relative to `/api/benchmarks/{id}`.

| Request | Result |
| --- | --- |
| GET | State, model counters, elapsed time, budget, sequence and digest |
| POST /start | Begin queued work or return the existing state |
| POST /retry | Batch sessions only. Retry failed or timed-out tasks, up to two rounds with the existing ledger |
| POST /cancel | Stop remaining work. Dispatched tasks interrupted in flight are cancelled. Tasks never sent are marked not run. Neither receives an invented score. |
| GET /events | Authenticated SSE stream. Send the last numeric sequence in Last-Event-ID on reconnect. Frames contain snapshot, events and expiring. Only 180 recent events are retained. Append ?include_report=true to deliver the complete JSON report in archive on the terminal event. This snapshot includes all tasks regardless of the event cursor. |
| GET /results | Rows, referenced questions, models and configuration. Use offset and limit up to 200. |
| GET /metrics | Aggregate metrics including category, difficulty, cost and matched subsets |
| POST /reviews | Append a manual decision with task ID in `task`, `score` from 0 to 1 and `reason` of 2–500 characters. Ten reviews per completed row. |
| GET /report | Use `format=json`, `csv`, `html` or `pdf`. Optional `model=openai%2Fgpt-4.1-mini` selects a single candidate by provider and ID. |

Use authenticated streaming fetch in a browser to set the authorization header. Respect 401 and terminate the stream on completion. A completed job can contain incomplete tasks. Check the individual execution statuses and grading coverage before interpreting scores.

## Additional analysis and transport controls

- `POST /api/providers/{provider}/models/search` takes JSON fields `q`, `feature`, `offset`, `limit` or `manual`. This is the workspace's search and manual lookup path, so typed text stays out of URLs. Use only public model identifiers on the older GET endpoint.
- The `context` mode requires `categories: ["evidence"]`. Select up to 15 tasks subject to difficulty filters. It extends each evidence instance with unrelated archive entries, four candidate verdict vectors, a potentially misleading suggestion and a probability output contract. Its prompt size can be much higher than a regular task. Question objects record provenance, subcategory and a rough UTF-8 byte length divided by four for planning. Per-call reservations use a separate conservative estimate.
- `GET /api/benchmarks/{id}/analysis` returns matched `points`, `pairs`, shared trial and question counts and methodology. It is available after a run stops. Pair intervals and adjusted probabilities can be null by design. An exported single-model report has no pairs.
- `GET /api/benchmarks/{id}/metrics` includes P90, fractional score variance, invalid format, review, failure and timeout rates, calibration, measured request time, grading time and output tokens per round-trip second. Null means unavailable. The provider time average uses successful metered candidate calls. First-token time requires provider token streaming and is unavailable.
- The SSE event `provider.waiting` identifies a pending throttle or retry. No additional start request is needed on reconnect. Each session allows four streams and one export at a time. After four consecutive failed calls, the affected candidate can pause for 30 seconds. Tasks blocked by the circuit require explicit retry. No credentials or model outputs are sent to operational logging.
