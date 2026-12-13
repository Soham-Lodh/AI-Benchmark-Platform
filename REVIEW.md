# ModelBench review and implementation plan

Baseline at 7056b97, 13 December 2026. The React and FastAPI projects build independently. The existing session, provider, question, run, inspection and report flows have regression coverage. Retain the single-process, no-database design and HTTP contract where possible.

| Priority | Existing behavior and risk | Change and evidence needed |
| --- | --- | --- |
| 1 | Request coercion, session workload, redundant dispatch and incomplete response checks can undermine spending decisions. The API sets browser headers but cannot protect a different frontend origin. | Strict validation, bounded per-session work, circuit breaking, client policy, secret-safe telemetry and regression tests. |
| 2 | Narrow answer formats, no stated-confidence scoring or extended records, no token planning metadata. | Add opt-in evidence tasks with explicit references and calibration. Validate all variants. |
| 3 | Overall model accuracy silently uses different graded samples. Repeated answers are correlated. | Expose matched comparisons, uncertainty, resource trade-offs, scope and missingness. Keep results auditable in exports. |
| 4 | The client downloads successive result pages serially and bundles dashboard code on first load. SEO crawlers see a mostly empty private app. | Bound fetches, split routes, expose public static guides separate from private sessions, measure actual builds and local performance. |
| 5 | Manual verification and deployment safeguards vary by host. | Automate repeatable checks, review dependencies, document residual risks and delivery conditions. |

The baseline client shipped 289.84 kB of entry JavaScript (96.99 kB gzip). Six unit tests and the build passed. The baseline API passed 94 tests. The 200-task mock took 0.2652 s setup, 0.8869 s scheduling with 10 ms simulated calls and 0.00211 s aggregation. These are local single runs, not provider performance estimates.
