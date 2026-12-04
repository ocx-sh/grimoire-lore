---
title: Telemetry topic map - practitioner writing scout
corpus: practitioner posts (wide events, RED/USE, histograms, CI/build tracing, short-lived process OTel, CLI usage-analytics design)
agent: landscape scout (practitioner)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 38 fetched pages (plus 7 search-result-only leads, marked "search only")
---

## What was surveyed

All URLs below were fetched via WebFetch unless marked "search only". Failed or blocked fetches are listed at the end of this section. Findings are the ARGUED POSITIONS, not author lists.

Wide events and observability versions:
- https://jeremymorrell.dev/blog/a-practitioners-guide-to-wide-events/
- https://isburmistrov.substack.com/p/all-you-need-is-wide-events-not-metrics
- https://charity.wtf/2024/08/07/is-it-time-to-version-observability-signs-point-to-yes/
- https://charity.wtf/p/on-versioning-observabilities-1-0-2-0-3-0-10-0
- https://www.honeycomb.io/blog/why-observability-2-0-gamechanger
- https://grafana.com/blog/the-evolution-of-opentelemetry-a-deep-dive-with-co-founder-ted-young
- https://ferd.ca/operable-software.html
- https://clickhouse.com/blog/clickstack-a-high-performance-oss-observability-stack-on-clickhouse

Metrics method, histograms, exemplars:
- https://grafana.com/blog/the-red-method-how-to-instrument-your-services/
- https://www.brendangregg.com/usemethod.html
- https://clickhouse.com/resources/engineering/opentelemetry-histograms
- https://prometheus.io/docs/specs/native_histograms/ (first 100k of 155k chars read)
- https://grafana.com/docs/grafana/latest/fundamentals/exemplars/

CI, build and short-lived process tracing:
- https://github.com/honeycombio/buildevents (README via fetch)
- https://www.honeycomb.io/blog/gradle-builds-opentelemery-honeycomb
- https://www.cncf.io/blog/2026/09/08/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file/
- https://www.atlassian.com/blog/bitbucket/bitbucket-pipelines-opentelemetry-traces-via-webhooks
- https://buildkite.com/docs/pipelines/integrations/observability/opentelemetry
- https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/
- https://opentelemetry.io/blog/2026/environment-variable-context-propagation/
- https://oneuptime.com/blog/post/2026-02-06-fix-go-sdk-dropping-spans-tracerprovider-shutdown/view
- https://www.dash0.com/blog/why-the-opentelemetry-batch-processor-is-going-away-eventually
- https://docs.getdbt.com/docs/fusion/telemetry
- https://docs.deno.com/runtime/fundamentals/open_telemetry/
- https://duckdb.org/community_extensions/extensions/otlp

CLI usage-analytics design:
- https://research.swtch.com/telemetry-intro
- https://research.swtch.com/telemetry-design
- https://research.swtch.com/telemetry-opt-in
- https://research.swtch.com/telemetry-uses
- https://docs.brew.sh/Analytics
- https://nextjs.org/telemetry
- https://docs.github.com/en/github-cli/github-cli/github-cli-telemetry
- https://docs.stripe.com/cli/telemetry
- https://vercel.com/docs/cli/about-telemetry
- https://nx.dev/docs/reference/telemetry
- https://docs.astral.sh/uv/reference/policies/ (no telemetry statement found)

Ecosystem status and talk indexes:
- https://grafana.com/blog/opentelemetry-and-grafana-labs-whats-new-and-whats-next-in-2026
- https://opensource.datadoghq.com/otel-news/2026/06/
- https://opentelemetry.io/blog/2026/kubecon-eu/

Search only (not fetched, treat as leads): Hazel Weakly "Redefining Observability" (SCaLE 22x abstract, socallinuxexpo.org); Sigelman "Three Pillars with Zero Answers" (medium 403); 1Password privacy-telemetry posts (404 on fetch); Charity SRECon slides; krzko/setup-telemetry; OneUptime flush posts; Gradle/Nx/Bazel tracing plugins.

Not fetchable or no result: go.dev/blog/telemetry (404), honeycomb.io time-to-version and buildevents blog (404), consoledonottrack.com (returned unrelated spam page; do not cite), copyconstruct.medium.com (403), lightstep Sigelman post (404). Not found at all: Tailscale telemetry design, Cindy Sridharan recent posts, Brendan Gregg beyond USE, Björn Rabenstein blog, Slack/Uber/Netflix/Cloudflare/Shopify CI-tracing posts, Monitorama indexes, a 1Password CLI-specific post. Treat those as coverage gaps. KubeCon EU 2026 index shows NO talks on CI/CD or short-lived processes.

## Candidate topics

Legend: covered = already-covered? (yes/partial/no). Priority for this project shape.

| slug | topic (question) | why it matters | source URL | covered | priority |
|---|---|---|---|---|---|
| env-carrier-propagation | How does a short-lived child process inherit parent trace and baggage via TRACEPARENT/TRACESTATE env vars, and what is the stability of that spec? | Owner's sharpest question. Spec is Release Candidate (feedback window to at least 2026-11-02), not Stable. Inject into a copy of env per child, never mutate global env, no secrets in vars, baggage crossing trust boundaries needs review | https://opentelemetry.io/blog/2026/environment-variable-context-propagation/ | no | high |
| env-carrier-gaps | What does env propagation NOT do (containers, K8s pods, concurrent children sharing one env copy, Windows case-insensitivity)? | Argo-style workflows need separate injection per Pod; Windows names are case-insensitive so normalisation must be uniform; size limits undiscussed | https://opentelemetry.io/blog/2026/environment-variable-context-propagation/ | no | high |
| ci-run-as-trace | Should the CI run id BE the trace id, and how is it derived deterministically so steps in different processes/machines join without coordination? | buildevents uses build id as trace and root span id, step id as parent for commands; CNCF/receiver approach hashes run id plus check-run id so no workflow edits are needed. Two competing patterns: in-band (env vars) vs out-of-band (webhook/receiver) | https://github.com/honeycombio/buildevents ; https://www.cncf.io/blog/2026/09/08/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file/ | no | high |
| retry-attempt-identity | How are retries and re-runs distinguished: new trace, same trace plus attempt attribute, or link? | Buildkite models retries as attributes (retries_count, retry_source.job_id, retried_in_job_id) within one build; CNCF article is silent; search leads say GitHub run_attempt feeds the id. CI semconv has NO attempt attribute and NO pipeline-run id | https://buildkite.com/docs/pipelines/integrations/observability/opentelemetry ; https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | no | high |
| cicd-semconv-gaps | What do the CI/CD semantic conventions (Release Candidate, as of 2026-12) actually define, and what must a team add itself? | Defines pipeline run and task spans; task run id, name, url required; lacks run id and attempt at run level. Task name/id/url must be set at span creation because they affect sampling | https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | no | high |
| flush-on-exit | How does a CLI guarantee spans/metrics/logs leave the process before exit (shutdown, force flush, simple vs batch processor, timeouts, signals)? | Batch processor defaults (queue 2048, 5 s delay, batch 512) drop spans on exit; shutdown without a timeout can hang exit; shutdown must be awaited before exit(); Deno exports sync metrics on exit but loses observable-metric last values | https://oneuptime.com/blog/post/2026-02-06-fix-go-sdk-dropping-spans-tracerprovider-shutdown/view ; https://docs.deno.com/runtime/fundamentals/open_telemetry/ | partial (language logging sets cover streams, not flush) | high |
| sender-durability | If the process exits after the Collector acks, is the data safe (batch processor at-most-once vs exporter queue with file storage)? | Dash0 demo: 100 of 100 traces lost on Collector restart with the batch processor, 0 lost with persistent exporter queue. Vendor claim, config-dependent | https://www.dash0.com/blog/why-the-opentelemetry-batch-processor-is-going-away-eventually | no | medium |
| file-first-export | Should a CLI write telemetry to a local file (JSONL/Parquet) as primary output and treat OTLP as optional? | dbt v2 ships JSONL (as events occur), Parquet (at completion), OTLP (streamed) as independent outputs; trace_id = invocation_id; offline and air-gapped friendly; DuckDB can query it | https://docs.getdbt.com/docs/fusion/telemetry | no | high |
| dbt-parent-gap | Does a CLI that emits its own invocation trace also ACCEPT an inbound parent context? | dbt docs describe invocation-rooted tree but document no inbound TRACEPARENT; the fleet's identity requirement is exactly this seam | https://docs.getdbt.com/docs/fusion/telemetry | no | high |
| main-span-wide-event | Should a CLI invocation emit ONE wide root event/span with all attributes rather than many child spans? | Morrell: wrapping everything in child spans is "the most common failure mode"; put timings as attributes on a marked main span; hundreds of attributes OK. Fits one-invocation CLIs naturally | https://jeremymorrell.dev/blog/a-practitioners-guide-to-wide-events/ | no | high |
| wide-vs-pillars | When is "wide events only" right, and when do metrics still earn their place (alerting, cheap rollups)? | Burmistrov and Majors argue pillars are special cases; Morrell still keeps metrics for alerting; Majors: "Datadog and Prometheus are the last, best metrics-backed tools"; Honeycomb post offers no benchmarks (vendor, unproven) | https://isburmistrov.substack.com/p/all-you-need-is-wide-events-not-metrics ; https://charity.wtf/2024/08/07/is-it-time-to-version-observability-signs-point-to-yes/ | no | high |
| cardinality-discipline | Where is high cardinality free (event stores) and where does it bite (Prometheus series, histogram buckets, span names)? | Majors: "custom metrics" is a euphemism for cardinality; buildevents says name must be low-cardinality; CI semconv drops pipeline name from span name if likely high-cardinality; OTel Collector cardinality_guardian is only alpha (2026-06) | https://github.com/honeycombio/buildevents ; https://opensource.datadoghq.com/otel-news/2026/06/ | no | high |
| cardinality-capping | What happens when the SDK caps cardinality and metrics silently lie? | KubeCon EU 2026 lightning talk "Metrics That Lie" on OTel cardinality capping (talk title only; content not read) | https://opentelemetry.io/blog/2026/kubecon-eu/ | no | medium |
| sample-rate-attribute | How do you keep counts correct under sampling (store sample_rate per event, weight at query)? | Both Morrell and Burmistrov store a per-event sampling rate; without it, dashboards under-count. Prefer wider events at higher rate over thin events at lower rate | https://jeremymorrell.dev/blog/a-practitioners-guide-to-wide-events/ | no | high |
| head-vs-tail-sampling | Head or tail sampling for a fleet of short-lived processes where no process sees the whole trace? | Honeycomb: head is simple but uninformed; tail needs a collector holding the trace. CI semconv says task attrs set at creation affect sampling. Short CLIs mostly cannot tail-sample alone | https://www.honeycomb.io/blog/why-observability-2-0-gamechanger | no | high |
| sampling-consistency | How does every process in one pipeline make the SAME keep/drop decision (parent-based, trace-id ratio, sampled flag in traceparent)? | Not argued by any post read; a gap. Deno defaults to always_on with ratio arg; deterministic ids from run id make a ratio sampler consistent by construction | https://docs.deno.com/runtime/fundamentals/open_telemetry/ | no | high |
| red-use-for-cli | Do RED (services) and USE (resources) transfer to CLIs, CI, batch jobs, and build tools, or does each use case need its own metric set? | Wilkie: RED is for request-driven services; Gregg: USE is for hardware/software resources, and "averages hide bursts"; neither fits a batch/CLI. Golden signals add saturation | https://grafana.com/blog/the-red-method-how-to-instrument-your-services/ ; https://www.brendangregg.com/usemethod.html | no | high |
| histogram-choice | Exponential/native or explicit-bucket histograms, and where do SLO thresholds go? | ClickHouse: exponential is "sensible default" for unknown ranges; put a bucket boundary at each SLO threshold; bucketed p99 can understate by 48% in its example; percentiles cannot be averaged | https://clickhouse.com/resources/engineering/opentelemetry-histograms | no | medium |
| native-histogram-status | Are Prometheus native histograms stable, and what flags still gate them (as of 2026-12)? | Stable since v3.8.0; scrape and remote-write need explicit setting until v4 defaults true; OpenMetrics text does not carry them (protobuf needed); custom-bucket (NHCB) convert to OTel only as explicit-bucket | https://prometheus.io/docs/specs/native_histograms/ | no | medium |
| delta-vs-cumulative | Which aggregation temporality suits short-lived processes? | A short process cannot be scraped; delta is the natural fit but a dropped delta point is lost forever while cumulative recovers; check backend before changing SDK default | https://clickhouse.com/resources/engineering/opentelemetry-histograms | no | high |
| exemplars-link | How do metrics link to the trace that explains an outlier, and what backends support it? | Grafana: exemplars only for Prometheus data source, need Tempo-like trace store; for logs use Loki derived fields. Relevant to dashboard design | https://grafana.com/docs/grafana/latest/fundamentals/exemplars/ | no | medium |
| otlp-in-duckdb | Can analysts query OTLP/Parquet files directly in DuckDB without running a backend? | DuckDB otlp community extension: read_otlp_traces etc., ClickHouse-exporter schema, 100 MB per-file cap, no summary metrics, live ingest commits roughly every 5 s and a plain close does not commit (call otlp_stop). Docs self-contradict on gRPC | https://duckdb.org/community_extensions/extensions/otlp | no | medium |
| wide-event-cost | Is columnar storage cheap enough that keeping every event is the right default? | Morrell: 1.6 GB NDJSON per million events compresses to ~80 MB in DuckDB; ClickHouse claims 200x cost drop (vendor, no benchmark) | https://jeremymorrell.dev/blog/a-practitioners-guide-to-wide-events/ ; https://clickhouse.com/blog/clickstack-a-high-performance-oss-observability-stack-on-clickhouse | no | medium |
| counters-not-traces | For usage analytics, should a tool upload aggregate counters rather than event traces? | Cox: weekly counters only, no time-ordered events, no ids; uploads contain only strings the server already knows (no wildcards) so private paths cannot leak | https://research.swtch.com/telemetry-design | no | high |
| opt-in-vs-out | Opt-in or opt-out for a developer tool, and what does the choice cost in sample size? | Cox started opt-out, switched to opt-in after feedback; needs ~16,000 reports/week for 1% at 99%; hopes for 10 to 20% opt-in; bias if opt-in correlates with the measured value. Homebrew, Stripe, Vercel, Next.js, gh are opt-out; 1Password personal is opt-in (search only) | https://research.swtch.com/telemetry-opt-in | no | high |
| opt-out-precedence | What is the precedence between env var, config file, DO_NOT_TRACK, CI detection, and prompts? | gh: env overrides config, but GH_TELEMETRY vs DO_NOT_TRACK ranking undocumented; Nx: no CI prompt, CI runs only if analytics:true explicit, no env-vs-file rule stated; Vercel env opt-out is per-run and does not change stored status | https://docs.github.com/en/github-cli/github-cli/github-cli-telemetry ; https://nx.dev/docs/reference/telemetry ; https://vercel.com/docs/cli/about-telemetry | no | high |
| inspect-before-send | Should the tool offer a mode that prints exactly what would be sent? | Next.js NEXT_TELEMETRY_DEBUG=1 and Vercel VERCEL_TELEMETRY_DEBUG=1 print to stderr and send nothing; gh has GH_TELEMETRY=log; Homebrew ANALYTICS_DEBUG sends synchronously (different semantics, not an opt-out) | https://nextjs.org/telemetry ; https://docs.github.com/en/github-cli/github-cli/github-cli-telemetry | no | high |
| first-run-notice | When is the opt-out chance given: before the first event, after a delay, or never? | Homebrew shows notice before any event; Cox waits at least one week after install; Nx prompts interactively | https://docs.brew.sh/Analytics ; https://research.swtch.com/telemetry-design | no | high |
| identifier-policy | Which identifiers are allowed (none, random install id, invocation id, account ids) and what does each buy? | Homebrew and Go: none, installs counted as operations not users; Vercel event includes userId, teamId, projectId, sessionId and invocationId; gh sends device_id and invocation_id (pseudonymous) | https://vercel.com/docs/cli/about-telemetry ; https://docs.github.com/en/github-cli/github-cli/github-cli-telemetry | no | high |
| pii-in-attributes | How are paths, flag values, repo names, and error text kept out of telemetry? | Homebrew strips option values and reports non-default prefix as `custom-prefix`; Cox: burden must not fall on users, use import paths not file paths, review all counters publicly; Next/Vercel/Nx list "not collected" classes | https://docs.brew.sh/Analytics ; https://research.swtch.com/telemetry-design | partial (marketing/docs only) | high |
| agent-as-caller | Should telemetry record that an AI agent invoked the CLI? | Stripe records agent name (Claude Code, Cursor, Cline) when detected; gh payload has an `agent` field; relevant to a catalog whose consumers are agents | https://docs.stripe.com/cli/telemetry | no | high |
| fire-and-forget-send | How does a CLI send usage events without slowing or breaking the command? | Homebrew: detached background process, short timeout, silent failure; Cox: weekly random-draw gate, config fetched only if draw passes | https://docs.brew.sh/Analytics ; https://research.swtch.com/telemetry-design | no | high |
| sampled-reporting-gate | Can a client gate uploads with a local random draw against server-published per-counter rates? | Cox design: draw X; if X>=0.1 stop without fetching config; else report counters with rate >= X; removes server cost and bounds exposure | https://research.swtch.com/telemetry-design | no | medium |
| week-bucketing | What time resolution should usage data have (week, day, event)? | Cox: weekly buckets, random per-install week start, LastWeek reveals gaps; no linking across weeks; ephemeral CI machines are never counted because nothing uploads in the first week | https://research.swtch.com/telemetry-design | no | medium |
| ci-invisible-by-design | Do usage-telemetry designs undercount CI and containers, and is that acceptable? | Cox explicitly: ephemeral machines never counted; Nx disables in CI unless forced; Next/Vercel only flag `ci`. Opposite goal to the observability side | https://research.swtch.com/telemetry-design | no | medium |
| publish-the-data | Should the raw collected data be public? | Cox publishes raw daily reports (~80 MB/week compressed) so maintainers hold no private advantage; Homebrew publishes aggregates | https://research.swtch.com/telemetry-design | no | low |
| questions-first | Which product questions justify a counter, and which cannot counters answer? | Cox use cases (GOPATH use, port support, cache hit age, hidden panics); counters show frequency, not cause; opt-outs invisible; telemetry is input to decisions, not the decider (Homebrew says the same) | https://research.swtch.com/telemetry-uses | no | medium |
| id-format-stability | Are trace/span ids 16/8-byte hex, derived or random, and does a derived id collide across reruns? | buildevents: step id is a checksum of step name, unique per trace only; CNCF: ids hashed from run id and check run id; Buildkite derives from build UUID. Span ids derived from names collide if the name repeats | https://github.com/honeycombio/buildevents | no | medium |
| ci-provider-quirks | How do wrappers cope with CI systems that cannot run a final job or share env between steps? | buildevents: CircleCI polls API in `watch` (10 min default timeout), uses `when: always`; GitLab passes state through a sourced file; Travis `after_success`/`after_failure` | https://github.com/honeycombio/buildevents | no | medium |
| out-of-band-ci-tracing | When is a webhook/receiver better than instrumenting every workflow? | CNCF post: instrumenting each workflow does not scale; org webhook covers new repos; githubreceiver is alpha; endpoint must be public; Bitbucket ships OTLP JSON via webhook | https://www.cncf.io/blog/2026/09/08/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file/ | no | medium |
| build-tool-tracing | What does a build-tool trace answer (task spans, cache hits, per-test spans) and what is the trace boundary? | Gradle plugin (Honeycomb, article 2022, plugin v1.2.1 then): one trace per build, task spans, BubbleUp showed cache hits explain fast runs. Bazel: no native integration found (GitHub issue only, search) | https://www.honeycomb.io/blog/gradle-builds-opentelemery-honeycomb | no | medium |
| declarative-config | Can SDK config move from env vars to one YAML, and when is it stable? | "approaching stabilization" per Grafana (2026-01-14); Java, Go, PHP, JS, C++ implementations; KubeCon EU 2026 talk. Interacts with env-var precedence | https://grafana.com/blog/opentelemetry-and-grafana-labs-whats-new-and-whats-next-in-2026 | no | medium |
| semconv-churn | How fast do semconv names and requirement levels move, and how does a rule pin them? | Semconv v1.42.0 (June 2026) moved `network.peer.address` from Recommended to Opt-In (breaking); GenAI conventions moved to own repo; DB conventions stable 2025; RPC/MCP still in progress | https://opensource.datadoghq.com/otel-news/2026/06/ | no | high |
| unknown-service-default | What happens when service.name is unset? | Deno defaults to `<unknown_service>`; a fleet of CLIs all landing in one bucket makes grouping useless; resource attributes via OTEL_RESOURCE_ATTRIBUTES | https://docs.deno.com/runtime/fundamentals/open_telemetry/ | partial | medium |
| default-sampler-always-on | Is the OTel default (always_on, 100%) safe for a CLI at fleet scale? | Deno shows defaults: sampler always_on, metric export interval 60 s. A 60 s interval is longer than most CLI runs, so periodic metric export never fires before exit | https://docs.deno.com/runtime/fundamentals/open_telemetry/ | no | high |
| otel-sdk-self-metrics | How do you verify telemetry is actually leaving (SDK self-observability)? | Queue size, processed, exported metrics named `otel.sdk.processor.span.*`, `otel.sdk.exporter.span.exported` (single secondary source) | https://oneuptime.com/blog/post/2026-02-06-fix-go-sdk-dropping-spans-tracerprovider-shutdown/view | no | low |
| operator-experience | Are probes designed for the operator's questions or for the author's fears? | Hebert: ad hoc instrumentation only prevents past bugs; "log everything" glass house; layered probes from broad traces to DTrace; show operators their own interactions first | https://ferd.ca/operable-software.html | no | medium |
| retroactive-sampling | Can sampling be decided after the fact (retroactive, VictoriaMetrics) to cut 90% bandwidth? | Talk title only (KubeCon EU 2026-03-24); contents not read; follow up | https://opentelemetry.io/blog/2026/kubecon-eu/ | no | low |
| profiles-signal | Are OTel profiles usable yet for a CLI? | "Profiling Alpha" talk at KubeCon EU 2026; no profiles news in Datadog OTel digest June 2026; treat as alpha | https://opentelemetry.io/blog/2026/kubecon-eu/ | no | low |
| tracing-lock-in-sampling | Why is tracing sampled so hard and does it have to be? | Young: heavy sampling is a "historical accident" of bolting tracing onto costly logging; unsampled data is what incident work needs | https://grafana.com/blog/the-evolution-of-opentelemetry-a-deep-dive-with-co-founder-ted-young | no | low |

(Row count: 43 candidates.)

## Surprises

- Go's telemetry post is split three ways and the top post still argues opt-out. The revision to opt-in is a dated update at the top, and the design post carries the same note. A reader taking the first post at face value gets the superseded design. Cite the opt-in post.
- Cox deliberately never counts CI and ephemeral machines (first upload waits one week). The fleet context here is CI-heavy: usage telemetry and operational observability want opposite treatment of CI. Nx also suppresses itself in CI unless forced on.
- No post, fetched or found, covers flushing for CLI short-lived processes as a topic; it is scattered across SDK-troubleshooting posts (one secondary source). KubeCon EU 2026 had zero talks on CI/CD or short-lived processes. This is under-documented ground, so the rules will lean on spec text.
- The CI/CD semantic conventions (Release Candidate, 2026-12) define NO pipeline-run id attribute and NO attempt/retry attribute. Buildkite and (per search leads) GitHub-based tools fill the gap themselves, in incompatible ways.
- The env-var carrier spec for TRACEPARENT is only Release Candidate, with feedback open to at least 2026-11-02; implementations can exist before stabilization, so a rule must date it and offer a fallback (explicit flag/wrapper such as buildevents' HONEYCOMB_TRACE).
- dbt v2 emits OTel to files by default-style flags yet documents no inbound parent context. Even a flagship CLI does not solve the pipeline-identity seam.
- Wide-events advocates still keep metrics for alerting (Morrell), and Majors' "last metrics tools" claim is opinion; the Honeycomb post gives no benchmarks. The "never penalised for more context" cost claim is vendor content; Burmistrov's article says nothing about cost.
- The OTel batch processor, the SDK default for most languages, is the thing a CLI should avoid or must explicitly shut down; separately, Collector-side batch processor is losing recommendation (vendor claim, one demo).
- OTel default metric export interval (60 s per Deno docs) exceeds typical CLI runtime, so a CLI with only periodic metrics emits nothing unless flushed.
- Tailscale and uv/Astral: no telemetry design page found/stated (uv policies page is silent). Do not assume they offer a model to copy.
- Quirk: Vercel's opt-out env var applies per run and does not change stored status; Homebrew's debug env var is NOT an opt-out. Similar-looking env vars have different semantics.

## Sources

| URL | what it is | date/era |
|---|---|---|
| https://jeremymorrell.dev/blog/a-practitioners-guide-to-wide-events/ | practitioner wide-events guide | undated, c. 2024-25 |
| https://isburmistrov.substack.com/p/all-you-need-is-wide-events-not-metrics | wide events from Meta Scuba experience | undated, c. 2024 |
| https://charity.wtf/2024/08/07/is-it-time-to-version-observability-signs-point-to-yes/ | Observability 2.0 argument | 2024-08 |
| https://charity.wtf/p/on-versioning-observabilities-1-0-2-0-3-0-10-0 | response to Weakly's 3.0 | late 2025 (per search) |
| https://www.honeycomb.io/blog/why-observability-2-0-gamechanger | vendor argument, sampling, cost | undated |
| https://grafana.com/blog/the-evolution-of-opentelemetry-a-deep-dive-with-co-founder-ted-young | Ted Young interview | 2026-02 (per search) |
| https://ferd.ca/operable-software.html | Hebert on operability | older essay, undated |
| https://clickhouse.com/blog/clickstack-a-high-performance-oss-observability-stack-on-clickhouse | vendor, columnar wide events | undated |
| https://grafana.com/blog/the-red-method-how-to-instrument-your-services/ | Wilkie RED | 2015 method, blog undated |
| https://www.brendangregg.com/usemethod.html | USE method | page updated 2017-08 |
| https://clickhouse.com/resources/engineering/opentelemetry-histograms | histograms explainer (vendor) | 2026 |
| https://prometheus.io/docs/specs/native_histograms/ | spec, stable since v3.8.0 | page dated 2024-11-03 text, current 2026 |
| https://grafana.com/docs/grafana/latest/fundamentals/exemplars/ | exemplars doc | current |
| https://github.com/honeycombio/buildevents | CI tracing tool README | 2019-2020 era, maintained |
| https://www.honeycomb.io/blog/gradle-builds-opentelemery-honeycomb | Gradle build tracing | updated 2022-10-19 |
| https://www.cncf.io/blog/2026/09/08/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file/ | receiver-based CI tracing | 2026-09-08 |
| https://www.atlassian.com/blog/bitbucket/bitbucket-pipelines-opentelemetry-traces-via-webhooks | Bitbucket OTLP webhooks | undated |
| https://buildkite.com/docs/pipelines/integrations/observability/opentelemetry | Buildkite OTel docs | current 2026 |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | CI/CD semconv, Release Candidate | 2026-12 fetch |
| https://opentelemetry.io/blog/2026/environment-variable-context-propagation/ | env carrier RC call for feedback | 2026; feedback to >= 2026-11-02 |
| https://oneuptime.com/blog/post/2026-02-06-fix-go-sdk-dropping-spans-tracerprovider-shutdown/view | flush/shutdown troubleshooting | 2026-02-06 |
| https://www.dash0.com/blog/why-the-opentelemetry-batch-processor-is-going-away-eventually | Collector batch processor durability | 2026 (vendor) |
| https://docs.getdbt.com/docs/fusion/telemetry | dbt v2 OTel export | 2026 |
| https://docs.deno.com/runtime/fundamentals/open_telemetry/ | Deno OTel integration, env vars | 2026 (Deno 2.8/2.9 refs) |
| https://duckdb.org/community_extensions/extensions/otlp | DuckDB otlp extension | 2026 (DuckDB 1.5/2.0 matrix) |
| https://research.swtch.com/telemetry-intro | Go telemetry part 1 | 2023-02 (updated) |
| https://research.swtch.com/telemetry-design | Go telemetry design | 2023-02 (updated) |
| https://research.swtch.com/telemetry-opt-in | Go telemetry opt-in revision | 2023-02-24 |
| https://research.swtch.com/telemetry-uses | Go telemetry use cases | 2023-02 |
| https://docs.brew.sh/Analytics | Homebrew analytics policy | current (365-day retention) |
| https://nextjs.org/telemetry | Next.js telemetry | current 2026 (MCP tool counting present) |
| https://docs.github.com/en/github-cli/github-cli/github-cli-telemetry | gh telemetry | current 2026 |
| https://docs.stripe.com/cli/telemetry | Stripe CLI telemetry | current 2026 |
| https://vercel.com/docs/cli/about-telemetry | Vercel CLI telemetry | last_updated 2026-03-17 |
| https://nx.dev/docs/reference/telemetry | Nx telemetry | current 2026 |
| https://docs.astral.sh/uv/reference/policies/ | uv policies (no telemetry statement) | current |
| https://grafana.com/blog/opentelemetry-and-grafana-labs-whats-new-and-whats-next-in-2026 | ecosystem status | 2026-01-14 |
| https://opensource.datadoghq.com/otel-news/2026/06/ | OTel news digest | 2026-06 (spec 1.58.0, semconv 1.42.0) |
| https://opentelemetry.io/blog/2026/kubecon-eu/ | KubeCon EU 2026 OTel talk index | 2026-03 |
