# ModelBench API

This is a stand-alone Python 3.12 service. It has no Node, npm, client checkout or static asset requirements. The API root is intentionally empty. Check [health](http://127.0.0.1:8000/healthz) instead.

## macOS and Linux

~~~sh
cp .env.example .env
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
~~~

## Windows PowerShell

~~~powershell
Copy-Item .env.example .env
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
~~~

## Configuration and deployment

Use this directory as the deployment root. Load settings from `.env` or process environment variables. The process environment takes precedence. Set `MB_FRONTEND_ORIGINS` to a comma-separated list of exact allowed HTTPS web origins and `MB_REQUIRE_HTTPS=true` when deployed. Wildcards and insecure non-loopback origins are refused.

Run one long-lived instance with a single Uvicorn worker. A typical host uses `python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --workers 1 --no-access-log`. Only accept forwarded headers from the actual trusted reverse proxy IP. Use TLS and unbuffered streaming with a sufficient idle timeout. [Caddy example](deployment/Caddyfile) assumes a proxy on the same host. If using Docker, build with `docker build -t modelbench-api .` and configure runtime variables explicitly. Adjust the trusted proxy address for that network.

The API stores keys, clients, results and budget reservations in process memory. Restarts invalidate sessions. Avoid stateless functions, replicas, debug mode, request-body logging, core dumps, swap of sensitive memory and diagnostics collecting request headers. Supplied providers receive their own credentials and input prompts. Provider retention is outside the app's control. Closing a tab is detected by a missed heartbeat. Termination removes references but cannot guarantee physical memory erasure.

## Automated checks

Activate the backend virtual environment, then run from this directory.

~~~sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m scripts.validate_bank
python -m scripts.load
~~~

Run `python -m tests.browser_app` **instead of the normal API** for browser tests. It binds to local port 8000 and uses an offline transport and a dummy key. The ordinary tests make no paid calls. Optional `python -m scripts.smoke --help` describes a real, deliberately authorized single-model probe. It prompts for a key privately. Never pass credentials in command arguments.

`python -m scripts.samples` generates offline examples under `sample-output/` for release preparation. No other project directory is read or written.

## Technical references

- [HTTP API and provider integration](docs/API.md)
- [Architecture, correctness checks, security tests and limitations](docs/CHECKLIST.md)
- [Bank validation](docs/bank-validation.json) and [synthetic load test](docs/performance.json)

The default session limits are 120 seconds without a heartbeat, 30 minutes without activity and 8 hours total. The earliest applies. The browser sends a heartbeat every 15 seconds. Restrict access at the reverse proxy and set deployment-specific rate and resource limits before exposing this service to the internet.

## Operating limits

- Use `MB_REQUIRE_HTTPS=true` and an explicit `MB_FRONTEND_ORIGINS=https://bench.example.org` on a public host. Plain HTTP is reserved for loopback development. If a proxy terminates TLS, set Uvicorn's `--forwarded-allow-ips` to the actual trusted proxy addresses only. Never trust arbitrary client-provided forwarding headers. The example container assumes a same-host proxy and requires a command override for separate proxy networks.
- `MB_TOTAL_REQUESTS` defaults to 6,000 generation attempts per session across benchmarks, probes, agent steps, judges and retries. Individual run limits remain in force. `MB_RPM` and `MB_TPM` are shared per provider in the process. Set them to the supported limits for your environment.
- `MB_METRICS_LOG=true` enables a once-per-minute JSON record of cumulative process totals. It contains API time to headers, inference and grading duration totals, job counts, failure counts, process CPU time, active session counts and a concurrency saturation indicator. It omits route parameters, headers, bodies, IPs, model identifiers, keys and responses. It cannot control platform or reverse-proxy logs.
- Only generated public question templates are cached across sessions. Each use receives a deep copy. Provider clients, generated answers, user settings and ledgers are session-specific.
