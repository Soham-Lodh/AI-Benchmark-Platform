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

## Changes and evidence

1. **Credential handling and billing.** The API now rejects loosely typed budgets, repeated filters, ambiguous confirmation values and malformed metering. Manual lookup from the client uses a JSON body. Each session has a generation cap, one concurrent export and bounded streams. Model-specific pauses isolate repeated failures. Optional counters exclude content and identifiers. Read the [threat model](SECURITY.md) and [boundary tests](backend/tests/test_boundaries.py).
2. **Question quality.** Version 1.1.0 adds provenance, subcategory and approximate text token counts. The opt-in long-context mode extends the existing 15 evidence families. A model must identify the right records among 90–480 unrelated entries, classify four claims, choose a matching verdict vector and state a probability. Tests compare all 165 extended instances with the original finite-world oracle. These are transformations and do not increase the advertised base count. See [tests](backend/tests/test_context.py) and [validation](backend/docs/bank-validation.json).
3. **Analysis.** The [paired analysis](backend/app/analysis.py) and [metrics](backend/app/results.py) also feed report exports. Selecting a spending ceiling in the dashboard filters the observed candidates, without changing the original run. The [statistics tests](backend/tests/test_analysis.py) check missingness, deterministic resampling, multiple comparisons, score variance, Brier score and dominance.
4. **Latency.** The first page of results, metrics and matched analysis load concurrently. Subsequent pages load two at a time and are cancelled on navigation. The inspector renders 30 rows per page. Dashboard code loads on demand. A bounded 384-entry generator cache holds only deterministic templates. A mutation test verifies that users of the same question receive independent copies.
5. **Public pages and CI.** Vite emits eight HTML pages. Reading them does not create a session or run React. Public metadata requires a real configured site origin. The separate workspace has a build-time connection policy and noindex. [Automation](.github/workflows/checks.yml) checks builds, dependencies, tracked secrets, bank validation and offline user journeys. The scanner excludes exact digests of generated question hashes and chart data in their two expected files.

## Statistical interpretation

| Result | Population and interpretation |
| --- | --- |
| Accuracy, score and coverage | Per model. Fully correct fraction among graded tasks, average fractional grade and graded fraction among completed tasks. Undefined denominators remain unavailable. Manual scores supersede automated scores in reviewed metrics and preserve original evidence. |
| Matched points and frontier | The intersection of graded question/trial pairs across every candidate. Higher accuracy, lower median elapsed task time and lower estimated spend are preferred. A candidate is dominated if another is at least as good on all three and strictly better on at least one. Unknown costs and times exclude a candidate from dominance checks. Always check total spend separately. |
| Paired gap | A different population for each pair. Keep questions for which every corresponding repetition was graded for both candidates. Average differences of full-credit indicators within each question, then average those differences across questions. A positive gap favors the first model. |
| Uncertainty | At 20+ complete questions and nonconstant differences, use a seeded percentile interval from 2,000 resamples of whole questions. An exact two-sided sign test uses wins and losses, omitting ties, with at least 20 questions and six non-ties. Adjust p-values with Holm's method across the candidate pairs. This tests direction of non-tied outcomes. It does not test equality of mean effect sizes. Intervals are exploratory and unadjusted. |
| Repeated runs and calibration | Consistency measures identical grades across graded repeats. Brier score averages squared errors between stated probabilities and binary outcomes on valid calibration items. Lower is better. Report the number scored. Following a false suggestion is measured only where the given suggestion was wrong. |

Different provider defaults, unsupported capabilities, omitted answers, subjective judgments, contamination and related problem families can all bias these results. A result under one seed and task mix cannot establish general superiority. The thresholds are reporting conventions, not power guarantees. For methodology background, see [paired resampling](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html) and [the exact binomial sign test for paired data](https://www.statsmodels.org/stable/generated/statsmodels.stats.descriptivestats.sign_test.html).

## Local verification

The final local API run passed 110 tests with one dependency deprecation warning. The frontend passed seven unit and static-page tests, one cross-origin integration test and ten Chromium end-to-end tests across two viewport sizes. Provider transports used synthetic responses. Production compilation also passed with example HTTPS API and site origins. The resulting sitemap had eight public URLs and the workspace connected only to self and the configured API.

The final local [load test](backend/docs/performance.json) processed 200 synthetic tasks with a peak of three simultaneous provider calls. Setup took 149 ms, repeat selection 2.49 ms, scheduling including mocked I/O 805 ms and aggregation 2.09 ms. Individual runs vary. The entry script was about 83.2 kB gzip, down from 97 kB, with dashboard code loaded separately. Public guides do not ship that entry script.

The following are local Chromium 158 observations on the production build, one unthrottled load and one interaction per viewport and page. The test uses the Web Vitals library only inside Playwright. No user metrics are transmitted. Missing observations are not treated as zero.

| Page | Viewport | LCP | INP | CLS |
| --- | --- | ---: | ---: | ---: |
| Landing | 1366 × 900 | 96 ms | 8 ms | 0 |
| Landing | 390 × 844 | 104 ms | 16 ms | 0 |
| FAQ | 1366 × 900 | 56 ms | unavailable | 0 |
| FAQ | 390 × 844 | 56 ms | unavailable | 0 |

These measurements cannot establish production 75th-percentile [Core Web Vitals](https://web.dev/articles/vitals) or search rankings. The local npm audit and pip-audit reported zero known advisories for the scanned dependencies. Secret scans matched only expected generated digests and chart data after review. No external security certification is implied.

## Remaining work in priority order

1. Before handling public paid keys, verify TLS termination, proxy trust, actual log handling, private vulnerability reporting, per-client edge limits and account-level quotas on the target host. Obtain independent security review.
2. With explicit billing authorization, smoke-test live provider discovery, generation, pricing and throttling. Provider adapters currently collect completed responses. Token streaming and first-token timing remain unavailable.
3. Commission independent calibration of difficulty and wording. Expand the long-context tests beyond the evidence families and add independent graders for new domains. Never enable generated-program execution without verified isolation.
4. Validate real-user latency, accessibility and search indexing after deployment. Test sustained multi-session workloads and memory use before increasing capacity. A single API worker remains essential for session ownership.
