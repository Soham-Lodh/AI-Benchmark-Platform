# ModelBench security policy

## Responsible disclosure

Please use [GitHub private vulnerability reporting](https://github.com/Soham-Lodh/AI-Benchmark-Platform/security/advisories/new) when available. If the repository does not have that feature enabled, request a private channel from the maintainer without posting vulnerability details. Include the affected commit, expected behavior, observed impact and a minimal example using synthetic data. Never include real credentials, private responses or billing information. If a credential may have been exposed, revoke it directly at the provider immediately, review usage and end the application session.

## Trust boundary

Use only a trusted web deployment and API. The frontend origin, its build pipeline, TLS proxy, API process and host administrators can affect credential confidentiality. This is a bring-your-own-key service. The API must see the submitted key to authenticate to the selected provider. Self-hosting and scoped project keys with provider spending limits reduce the amount of trust required.

Public guides need no API. The workspace creates a random bearer session using 36 bytes of entropy. The client keeps the token in JavaScript memory and sends it in an Authorization header. The API accepts no ambient session cookies, so cross-site requests gain no automatic authentication. Exact allowed origins and header validation supplement session checks. CORS cannot stop an HTTP client outside the browser. The client loads local assets, disables redirects for API requests and requests no credential cookies. A script executing on the trusted origin or a malicious browser extension could still observe input.

The masked field is cleared on submission, including failed attempts. Connect requests contain the key in JSON. Provider clients retain it in RAM to reuse authenticated connections. Replacement closes and clears the old client's headers, and invalidates existing job starts and retries. Disconnect removes that provider. End session invalidates access, cancels work and closes clients. Idle, heartbeat and absolute expiration also trigger cleanup. Default one-run sessions detach clients and clear authentication headers before the final report is delivered. A session-keyed HMAC allows the review endpoint to reject notes containing a former provider key without retaining that key. Only explicit API batch sessions retain live connections between runs. The web client always uses one-run sessions.

The terminal snapshot is sensitive user data. The web client keeps it in tab memory, separate from the server grant. Clearing server access leaves that snapshot readable on the device. Use **Clear reports** after ending the session on shared devices. Browser refresh loses both the report and the token. Closing a tab does not immediately cancel accepted work. Python and browser garbage collection do not guarantee physical memory erasure. Requests already received by a provider may complete, incur charges and be retained under the provider's policies.

## Threat model and operational checks

| Threat | Application controls | Deployment responsibility and residual risk |
| --- | --- | --- |
| Credential disclosure | Validated request bodies, no key in provider URLs, no redirect following, bounded responses, secret checks, sanitized errors, no analytics or remote scripts in the app | Use HTTPS on both origins. Disable body, header, query and exception-local capture at every layer. Disable core dumps, sensitive swap, browser recording, untrusted extensions and developer tooling on production. |
| Session hijacking or cross-user reads | Server-issued opaque tokens, expiration, per-session jobs and ledgers, authenticated progress and report downloads, no-store, no session IDs in routes | Treat tokens as credentials. Browser memory and server memory are trusted. Explicitly end a session on shared devices. |
| Spending abuse | Confirmation, idempotent creation, strict limits by default, local in-flight reservations, request quotas, explicit retry after uncertain failures and per-model circuit breaker | No authoritative billing feed. A free declaration bypasses monetary checks. Incorrect rates and uncertain retries can cost money. Use provider-side limits. Separate probes carry their own authorization. |
| Malicious input, HTML or prompt injection | Strict request schemas, bounded IDs, fixed provider hosts, React text, HTML escaping, CSV safeguards and tool-free rubric judges | A judge may still be biased or manipulated. Inspect disputed scores. Never put secrets into model IDs, free-text fields, notes or attachments. |
| Commands, files and SQL | No arbitrary generated program execution. Agents move only through finite simulated states. SQLite uses in-memory schemas, a read-only authorizer, operation and result limits | SQLite runs inside the API process. A separate verified sandbox is required before enabling general code execution. |
| Resource exhaustion | Global and session quotas, bounded workers, stream and export limits, limited connection pools, per-request timeouts and provider backoff | Add per-client rate limiting, connection limits, trusted TLS termination and host resource ceilings. Anonymous users can exhaust shared process limits. A restart loses all sessions. |
| Dependency compromise | Lockfile for npm, pinned direct Python dependencies, pinned workflow actions, secret and advisory checks on pushes and PRs | Review transitive changes and image provenance. Continuous scans cannot prove safety. The Docker base images and Python transitives are not fully hash-locked. |

## Before operating a public instance

1. Configure the API allowlist, HTTPS and trusted proxy addresses. Terminate TLS at a proxy that does not buffer the event stream. Do not expose a plaintext origin server.
2. Deploy the frontend from its own directory. Check the final workspace content policy allows the intended API. The workspace meta policy constrains connections to self and that API. Apply the response headers supplied for nginx or Vercel, especially frame protection, on equivalent hosts. Do not inject analytics, a hosting toolbar or a third-party challenge script into the credential page.
3. Check output redaction on your actual hosting stack with dummy keys. Limit public access until independently reviewed. Keep only operational aggregate logs and avoid instrumenting private requests.
4. Recheck pricing, API entitlements and live inference using a deliberately limited test credential. Never enable live billing in CI. Repeat security, accessibility and capacity reviews after infrastructure changes.

Controls are verified by local fixtures and automated tests. This document does not certify any deployment.
