# Implementation and verification record

## Architecture

The React application and FastAPI API have independent source trees, deployment roots, dependency lists, environment settings and startup commands. Their runtime contract is the [HTTP API](API.md). Neither build reads files from the other project. The API serves no frontend assets. The web client loads live metadata and questions over HTTP. Its sample mode uses local, precomputed examples.

| Module | Responsibility |
| --- | --- |
| [main](../app/main.py), [sessions](../app/sessions.py) | HTTP boundaries, explicit web origins, in-memory session leases, job ownership and shutdown |
| [models](../app/models.py), [providers](../app/providers.py) | Input validation, connection pooling, catalog discovery, capability estimates and normalization of usage, visible text and tool calls |
| [catalog](../app/catalog.py), [bank](../app/bank/) | Versioned tasks, seeded sampling, references and simulated state |
| [engine](../app/engine.py), [billing](../app/billing.py) | Prepared manifest, shuffled scheduling, provider throttling, reservations and progress events |
| [grading](../app/grading.py), [results](../app/results.py) | Answer extraction, deterministic grading, optional judge validation, metrics and in-memory export |

Each session has one active job, up to 12 jobs and 3,600 retained task rows. Four async workers process a job. Provider inference is limited to three concurrent calls per provider across sessions and 16 globally. Four shared thread slots handle CPU work such as grading and export. They do not provide process isolation. Uncertain billing keeps reservations. Rate-limited calls can retry with backoff. Explicit retries retain prior attempts and use the same budget. Replacing the connection invalidates pending starts and retries.

## Verification on 13 December 2026

The [API setup](../README.md) lists the reproducible commands. All provider network traffic in these checks used offline transports.

| Check | Outcome |
| --- | --- |
| Python 3.12.16, pytest | 110 passed. One Starlette test-client deprecation warning about HTTPX. |
| React service unit tests and Vite production build | 7 passed and build succeeded |
| Node client against a separate Uvicorn process | 1 passed. Included preflight, provider connection, manual lookup, two-model stream, review, all four single-model exports, reuse, cancellation and termination. |
| Playwright Chromium | 10 passed. Five workflows at both 1366 × 900 and 390 × 844. Included pricing, review, download, sample cancellation and bank search. |
| [Bank validation](bank-validation.json) | 300 base tasks, 3,000 alternate variants, 3,300 distinct prompt and image hashes, zero rejected families |
| [Synthetic load](performance.json) | 200 completed tasks, two model IDs, one mocked provider, peak three simultaneous calls. Includes 10 ms artificial delay on each call. |

The performance file separates setup, scheduler including synthetic I/O, and aggregation. The fixed reply of zero yielded a grade on 108 tasks. The rest include nonnumeric answer formats and review cases. This exercises pipeline throughput only. It provides no production latency, capacity or real-model accuracy estimate.

## Evaluation correctness

- [x] Four request and response adapters tested with representative payloads, including tool calls. OpenAI uses Responses, Gemini uses generateContent, Anthropic uses Messages and Groq uses Chat Completions. Listing uses each provider's models endpoint. See [adapter tests](../tests/test_providers.py).
- [x] Same materialized prompts across candidates, stable per-seed selection, recorded grader and bank versions, generation settings, pricing and model capability snapshots. Seed controls the question sample and order. It cannot make external generation deterministic.
- [x] [Grading regressions](../tests/test_grading.py) cover a final 15.5 in prose, 31/2, scientific notation, unit conversions, equivalent percentages and polynomial expressions. Conflicting answers, malformed structures, negations and unsupported syntax have review cases. A correct intermediate value followed by a wrong final answer fails.
- [x] A visual task with an explicit interval of 15–20 accepts 16 and both endpoints. It rejects 14.999 and 20.001. Other tasks use their own tolerances, bounds or distance criteria. Regions are determined before inference.
- [x] SQL queries run on eight synthetic SQLite datasets and compare row multisets with Python reference logic. Plans are checked for feasibility and objective value. Ten simulated agent families expose one routing tool, enforce constraints and track recovery, calls and efficiency.
- [x] Automated grades remain on each row. Latest manual review controls reviewed metrics. Failures, unsupported capabilities and cancellations remain execution statuses. Accuracy divides fully correct by graded attempts. Coverage divides graded by completed attempts. End-to-end success divides fully correct by scheduled tasks. Common-subset metrics use matched graded questions and trials.
- [x] Full and per-model JSON, CSV, standalone HTML and PDF export. JSON preserves machine-readable evidence. PDF glyph coverage depends on the installed font. Use JSON for lossless inspection.

The [bank validator](../scripts/validate_bank.py) constructs every variant, rejects duplicate prompt/image pairs, replays reference agent actions and sends expected outputs through the grader. Family-specific checks include alternative calculations, enumeration and feasibility certificates. A passing reference round trip alone cannot detect a shared error in a prompt and its solution. The 15 categories use parameterized families, including related templates. Difficulty bands are assigned by family index. Independent human review and empirical calibration are pending.

## Security tests and deployment limits

- [x] [API tests](../tests/test_api.py) exercise session isolation, expiry, explicit shutdown, redaction, origin handling, review history, spending limits and provider failures. Adapters use fixed HTTPS destinations, disable redirects and omit raw error bodies. Keys are held in provider-client memory. The session token stays in client memory and travels in a header.
- [x] Secrets are excluded from reports in fixture tests. Model text is rendered as text, HTML is escaped and CSV content is protected against formula interpretation. Avoid pasting secrets in manual IDs or review text.
- [x] SQL uses a fresh in-memory database, query-only access, an authorizer, disabled extensions and limits on statement size, operations, time and returned rows. This runs inside the API process. It has no OS-level isolation.
- [x] Simulated agents have no direct filesystem, network or external tool access. Coding tasks cover tracing and debugging. Generated programs are never executed.
- [ ] Generated-program grading requires a separately verified sandbox with no credentials, no network, a restricted filesystem, unprivileged execution, hard CPU/memory/process/output limits and deadlines. There is no supported switch to enable it in this build.
- [ ] No live provider smoke test was performed. Listing does not prove inference entitlement. Capability heuristics, supported settings and exact-ID prices need periodic review. Account-specific free status and custom rates are user assertions. Enforce hard spending controls at the provider.
- [ ] No external security audit, full accessibility audit, production TLS deployment or multi-user production load test was performed. Container recipes were not built here. Test on the target host before accepting other users' credentials.
- [ ] Natural-language equivalence is bounded by the supported rules. Optional judges may be biased or misled by untrusted text. Inspect uncertain decisions. Repetitions may be correlated, so the displayed Wilson intervals are descriptive.

Deploy a single long-running API worker. Restarting or replacing the process drops in-memory state. Do not forward credentials to logs or tracing services. See [deployment instructions](../README.md) for the TLS proxy, streaming, session lifetime and host configuration.
