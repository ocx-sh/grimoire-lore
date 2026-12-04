---
title: "The best metric set per use case: CLI, service, CI pipeline, build tool, library, batch job, desktop app, AI agent"
topic: metric-sets (group telemetry-analysis)
agent: deep-dive researcher (worker)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 31
scope: >
  Covers: eight named, unit-bearing metric sets (question, name, instrument, unit, bounded attributes, source signal,
  semantic convention and stability, new-versus-derivable), the temporality and histogram decisions, the CI queue/rerun/flake
  definitions tested on real GitHub data, usage-analytics measures and the claims opt-in data cannot support.
  Does not cover: query syntax (query-recipes dive), dashboard and alert design (dashboards-and-alerts dive), consent and opt-out
  parsing (consent-and-optout), public adoption claims (route to MKT-MEAS-14), per-language SDK code.
---

# The best metric set per use case

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Method choice: which framework answers which use case](#1-method-choice)
   2. [Naming, units, attribute bounds (rules every table obeys)](#2-naming-units-attribute-bounds)
   3. [Temporality per use case](#3-temporality-per-use-case)
   4. [Histograms: explicit versus exponential, and boundaries from ms to hours](#4-histograms)
   5. [Experiment: CI queue time, duration, rerun rate and flake rate](#5-experiment-ci-queue-time-duration-rerun-rate-and-flake-rate)
   6. [The eight metric sets](#6-the-eight-metric-sets)
   7. [AI agent: caller tagging versus workload metrics](#7-ai-agent-caller-tagging-versus-workload-metrics)
   8. [Usage analytics and the claims opt-in data cannot support](#8-usage-analytics-and-the-claims-opt-in-data-cannot-support)
   9. [New instrumentation versus derive from what the fleet emits](#9-new-instrumentation-versus-derive-from-what-the-fleet-emits)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Pick the method by use case, not by habit: RED (rate, errors, duration) for request-driven services, USE (utilization, saturation, errors) for the resources under them, and the SRE Workbook "pipeline" SLIs (freshness, correctness, coverage) for batch jobs and CI. RED is defined for requests only, so it does not fit a CLI or a batch job ([RED](https://grafana.com/blog/the-red-method-how-to-instrument-your-services/), [Workbook](https://sre.google/workbook/implementing-slos/)).
- One duration histogram per operation family carries rate, error rate and latency. Never ship a counter the histogram already implies ([CS-OBS-22 in catalog-inventory.md:109](../telemetry-audit/catalog-inventory.md)); error rate is `error.type` on that histogram, and `error.type` MUST be absent on success ([recording-errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/)).
- Durations are `s` (double), counts use curly-brace units (`{request}`, `{token}`), ratios are `1`, bytes are `By` ([semconv metrics rules](https://opentelemetry.io/docs/specs/semconv/general/metrics/)). Fleet exception: a shipped `ms` instrument keeps its unit.
- Service: use stable `http.server.request.duration` (`s`, Stable) and the process metrics (Release Candidate, whole page "Development" as of 2026-12) ([HTTP](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/), [process](https://opentelemetry.io/docs/specs/semconv/system/process-metrics/)).
- CI pipeline: `cicd.pipeline.run.duration`, `.active`, `.errors`, `cicd.worker.count` exist, all Release Candidate; there is NO queue-time, retry or attempt attribute in semconv, so the owner must define `<ns>.cicd.job.queue.duration` and an attempt-kind attribute ([cicd metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/), [cicd attributes](https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/)).
- Measured on 431 `astral-sh/uv` CI runs (November 2026): rerun rate 10.21 % from the list-runs rows alone; first-attempt failure 25.75 % but list-runs shows only 19.49 % (it reports the final attempt); 28 of 431 runs (6.5 %) are flake-cured. A dashboard fed only by "latest" hides one fifth of first-attempt failures.
- Queue time = job `started_at` minus `created_at`, measured over executed jobs only (success or failure): p50 4 s, p95 32 s. Skipped jobs have `completed_at` before `started_at` (negative duration) and MUST be excluded.
- Temporality: cumulative for long-running services (default, Prometheus-friendly); delta for CLI, batch, CI step and agent-run processes, exported through a delta-capable backend or a Collector. Prometheus native delta ingestion is "in a very early stage" as of 2026-12, so do not design on it ([feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/)).
- Histograms: use exponential (`base2_exponential_bucket_histogram`, scale 3, about 4.3 % relative error) where the backend supports it; Prometheus native histograms are stable from v3.8.0. Otherwise explicit boundaries chosen per use case. The HTTP advised set stops at 10 s: applied to CI job durations it clamps p50 and p95 to 10.0 s (true p50 43 s, p95 508 s).
- Batch job: the one metric that must exist is the last-success Unix timestamp, plus duration, items by result and freshness of the input ([Prometheus](https://prometheus.io/docs/practices/instrumentation/), [Workbook](https://sre.google/workbook/implementing-slos/)).
- AI agent workload metrics live in the standalone GenAI repo, v0.1.0 released 2026-11-21, every metric at `development` stability; `gen_ai.client.token.usage` is gone, replaced by `gen_ai.client.inference.operation.input_tokens` and `.output_tokens` histograms plus `gen_ai.client.inference.usage.*` counters ([v0.1.0 release](https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0)).
- No GenAI metric carries cost or turn latency. Cost per task is a query-time join of token counters to a dated price table; turn latency is a custom histogram or derived from spans.
- Agent-as-caller tagging (Stripe CLI, .NET `llm`) answers "who invokes my tool"; it is a closed-set attribute on CLI records, not a workload metric. .NET joins multiple detected agents with a comma, so normalise before it becomes an attribute ([.NET telemetry](https://learn.microsoft.com/dotnet/core/tools/telemetry)).
- Opt-in usage data supports within-cohort comparison (version mix, command mix, error classes) and nothing about the population: no market share, no totals, no "nobody uses X", no causes ([Cox](https://research.swtch.com/telemetry-uses)).
- Most CLI measures already exist as `sh.ocx.command` and `sh.ocx.package` event fields and need only a metric view; CI queue/rerun/flake, build, batch, desktop and agent measures need new instrumentation.

## Findings

### 1. Method choice

| Use case | Method (source) | Why it fits, what it misses |
|---|---|---|
| Long-running service | Four golden signals: latency, traffic, errors, saturation ([SRE book](https://sre.google/sre-book/monitoring-distributed-systems/)); RED for request paths ([Grafana](https://grafana.com/blog/the-red-method-how-to-instrument-your-services/), 2018-08-03, Tom Wilkie); USE for resources ([Gregg](https://www.brendangregg.com/usemethod.html)) | RED = rate, errors, duration per request. SRE book: track latency of successes and failures separately, a slow error is worse than a fast one. Buckets about 3x apart. |
| CLI, build tool, CI step | Request-shaped per invocation: one record per run, outcome plus duration | RED's "rate" is a count of runs; USE adds nothing for a process that lives 200 ms. Add startup cost and cache effectiveness. |
| CI pipeline, batch job | Workbook pipeline SLIs: freshness, correctness, coverage ([Workbook](https://sre.google/workbook/implementing-slos/)); Prometheus: "The key metric of a batch job is the last time it succeeded" ([Prometheus practices](https://prometheus.io/docs/practices/instrumentation/)) | The SLI form is good events / valid events; the error budget is 100 % minus the SLO. |
| Delivery performance | DORA, five metrics as of the page updated 2026-01-05: change lead time, deployment frequency, failed deployment recovery time (replaced MTTR), change fail rate, deployment rework rate ([DORA](https://dora.dev/guides/dora-metrics/)) | The page says not to use them as goals and gives no band thresholds. Four are derivable from deploy events. |
| Library | No method; the owner of the process owns the pipeline. Catalog says "accept a logger, configure nothing" (PY-OBS-01, GO-OBS-02, SW-API-07, CS-OBS-15: [catalog-inventory.md:179](../telemetry-audit/catalog-inventory.md)) | One opt-in duration histogram (CS-OBS-22). |
| Desktop app, AI agent | No canonical method; semconv has `app.*` attributes (Development) and GenAI metrics (Development) | Sets in section 6 and 7 are the decision. |

Counter-evidence worth keeping: USE is "for every resource" of hardware ([Gregg](https://www.brendangregg.com/usemethod.html)); Wilkie says "The USE Method doesn't really apply to services". The two are used together, not as alternatives.

### 2. Naming, units, attribute bounds

Rules every table below obeys, from the [semconv metrics page](https://opentelemetry.io/docs/specs/semconv/general/metrics/) and [Prometheus practices](https://prometheus.io/docs/practices/instrumentation/):

- UCUM units: `s`, `By`, `1` for utilization or ratios, curly braces for counts (`{request}`, `{error}`, `{token}`); annotation grammatical number must match (`{request}` not `{requests}`).
- Unit not repeated in the name; durations in seconds.
- UpDownCounter: increments and decrements must use identical attribute values or they split into separate series.
- Prometheus: "no part of a metric name should ever be procedurally generated"; "The vast majority of your metrics should have no labels"; keep cardinality "below 10" per metric (guideline, not a limit); "start with no labels and add more labels over time".
- Timestamps, not ages: "export the Unix timestamp at which it happened - not the time since it happened."
- Failures: "Every time there is a failure, a counter should be incremented" with a total-attempts metric beside it; the histogram count is that total.
- `error.type`: absent on success; same value on span and metric ([recording-errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/)); low-cardinality within one library ([HTTP](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)); the fleet falls back to `_OTHER` ([ocx telemetry.md:36-45](file:///home/mherwig/dev/ocx-sh/ocx/website/src/content/docs/reference/telemetry.md)).
- Open-valued ids (`run_id`, trace id, installation id) belong on spans and event records, NEVER on a metric attribute. Catalog gap: `cardinality` has zero hits ([catalog-inventory.md:194,214](../telemetry-audit/catalog-inventory.md)).
- On servers, `server.address` and `server.port` are opt-in because an attacker controls them via headers ([HTTP](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)).

Placeholder: `<ns>` is the owned reverse-DNS namespace (fleet: `sh.ocx`, `grim`). `<lib>` is a library's own prefix.

### 3. Temporality per use case

Spec facts: default `cumulative`; `delta` means delta for Counter, Asynchronous Counter and Histogram and cumulative for UpDownCounter; `LowMemory` is delta only for synchronous Counter and Histogram ([OTLP exporter spec](https://opentelemetry.io/docs/specs/otel/metrics/sdk_exporters/otlp/), env `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE`). Cumulative requires the sender to remember all previous measurements; delta moves cardinality cost out of the process and supports sampling, but delta to cumulative conversion is stateful and needs all points at one destination ([data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)).

Prometheus, as of 2026-12: `otlp-deltatocumulative` converts delta to cumulative "instead of dropping them"; `otlp-native-delta-ingestion` stores raw delta values and is described as "in a very early stage of development", and the two cannot be combined ([feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/)). A July 2026 downstream issue reports the OTLP receiver rejecting a whole batch for delta counters (from search snippet only; UNVERIFIED).

| Use case | Temporality | Reason | Backend consequence |
|---|---|---|---|
| Service | cumulative (default) | Process lives for days; restarts detected by start time; pull-friendly | Prometheus direct; nothing to configure |
| CLI | delta | One process = one measurement window; a cumulative series would hold a single point starting at zero every run | Delta-capable store, or Collector with a deltatocumulative step before Prometheus (processor documentation not fetched: UNVERIFIED) |
| Batch job | delta for histograms and counters; the last-success timestamp is a gauge | Same as CLI; gauges are "pushed to a PushGateway" per Prometheus | Same as CLI |
| CI pipeline (per-run exporter) | delta | Runner is ephemeral | Same |
| CI pipeline (server-side exporter, e.g. a receiver watching webhooks) | cumulative | Long-lived exporter | Prometheus direct |
| Build tool | delta | One invocation | Same as CLI |
| Library | inherits the host process | The library never picks | n/a |
| Desktop app | delta, with offline queueing | Sessions are hours; the client is not reachable by a scraper | Same as CLI |
| AI agent (run per task) | delta | Task-scoped | Same as CLI |

Event-style records (what `ocx` and `grim` emit today: one record per command with the duration as a field) are delta by construction and never hit the Prometheus limitation. Metrics views over them are a query concern (query-recipes dive).

### 4. Histograms

Facts:
- Default aggregation is explicit buckets `[0, 5, 10, 25, 50, 75, 100, 250, 500, 750, 1000, 2500, 5000, 7500, 10000]`; exponential defaults are `MaxSize` 160, `MaxScale` 20 ([metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)). The SDK page does not state a stability level for the exponential aggregation (UNVERIFIED); the data model section for ExponentialHistogram is Stable ([data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)).
- Switch with `OTEL_EXPORTER_OTLP_METRICS_DEFAULT_HISTOGRAM_AGGREGATION=base2_exponential_bucket_histogram` (default `explicit_bucket_histogram`) ([OTLP exporter spec](https://opentelemetry.io/docs/specs/otel/metrics/sdk_exporters/otlp/)).
- HTTP advises `[0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2.5, 5, 7.5, 10]` seconds for both `http.server.request.duration` and `http.client.request.duration` ([HTTP](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)). `gen_ai.client.operation.duration` advises `[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60]` ([GenAI metrics](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-metrics.md); local copy `scratch/metric-sets/genai-gen-ai-metrics.md:56`). `cicd.pipeline.run.duration` advises none (cicd page).
- Prometheus native histograms are stable "starting with v3.8.0"; scraping needs `scrape_native_histograms` explicitly from v3.9; valid standard schemas -4 to +8, library default bucket factor 1.1 (schema 3); Prometheus schema equals OTel scale ([native histograms spec](https://prometheus.io/docs/specs/native_histograms/)).
- SRE book: bucket boundaries roughly exponential, "about 3x apart" works; percentiles over averages ([SRE book](https://sre.google/sre-book/monitoring-distributed-systems/)).

Experiment (`scratch/metric-sets/buckets.py`, output `buckets.out`; 2,042 executed CI jobs, true p50 43.0 s, p95 508.5 s, p99 1,093.6 s):

```
explicit http_advised_[.005..10]:  p50=10.0 p95=10.0 p99=10.0      <- everything above 10 s lands in +Inf; clamped
explicit otel_default_[0,5,10,..10000]: p50=45.0 p95=505.1 p99=1365.6
explicit long_running_B_pipeline:  p50=46.7 p95=566.9 p99=1118.8
exponential scale=0 (base 2.0)    p50=45.3 p95=362.0 p99=1448.2   max rel error ~33.3%
exponential scale=1 (base 1.414)  p50=38.1 p95=430.5 p99=1217.7   ~17.2%
exponential scale=3 (base 1.0905) p50=43.3 p95=490.3 p99=1069.3   ~4.3%
```

The OTel default boundaries look fine for seconds-long CI jobs only by accident (they are unitless, ms-era values). For a CLI duration in seconds they put 0 to 5 s in one bucket, so every CLI p95 interpolates inside (0, 5]. Reasoned from the boundaries, not measured on a CLI.

Decision:

| Situation | Choice | Boundaries (seconds) |
|---|---|---|
| Backend takes exponential (Prometheus 3.9+ with native histograms, or OTLP-native stores) | `base2_exponential_bucket_histogram`, scale 3 (about 4.3 % error), default `MaxSize` 160 | none; one instrument spans ms to hours |
| Explicit, sub-second to minutes (CLI, library, service dependency calls) `B_fast` | explicit advice | `0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 120` |
| Explicit, seconds to hours (CI job, build, batch, agent task) `B_long` | explicit advice | `1, 5, 10, 30, 60, 120, 300, 600, 1200, 1800, 3600, 7200, 14400, 28800` |
| Explicit, queue wait `B_queue` | explicit advice | `0.5, 1, 2, 5, 10, 30, 60, 120, 300, 600, 1800, 3600` |
| Services with an SLO | explicit, and the SLO threshold MUST be a boundary | HTTP advised set plus the threshold (good events = bucket count at or below the threshold) |

`B_fast`, `B_long`, `B_queue` are this program's choices (not from a spec); `B_long` grows about 2x to 3x per step per the SRE-book guidance. Never pick the single HTTP set for a duration that can exceed 10 s.

### 5. Experiment: CI queue time, duration, rerun rate and flake rate

Subject: workflow `CI` of `astral-sh/uv`, 431 completed runs created 2026-11-01 to 2026-11-30, pulled 2026-12-04 through `gh api` (read-only). Files in `scratch/metric-sets/`: `runs.tsv` (list-runs rows), `run_attempts.tsv` (108 attempt objects for the 44 rerun runs), `raw/*.1.jsonl` (attempt-1 job rows for 25 runs, 2,342 rows), `metrics.sql`, `run_sql.py`, `metrics.out`, `buckets.py`, `buckets.out`, `fetch_jobs.py`. DuckDB 2.0.1 (installed under `~/.cache/research-lang/telemetry-tools/venv`). Re-run: `~/.cache/research-lang/telemetry-tools/venv/bin/python -I .../run_sql.py <scratch dir> .../metrics.sql`.

API facts ([workflow jobs](https://docs.github.com/en/rest/actions/workflow-jobs), [workflow runs](https://docs.github.com/en/rest/actions/workflow-runs)): list jobs for a run takes `filter` (default `latest`; `latest` returns jobs "from the most recent execution", `all` includes "old executions"; described as filtering "by their completed_at timestamp"); list jobs for a run attempt has no `filter`. Job fields `created_at`, `started_at`, `completed_at` (null possible), `run_attempt` (optional integer), `conclusion` (success, failure, neutral, cancelled, skipped, timed_out, action_required, null). List-runs returns at most 1,000 results per search; the page does not say whether `run_started_at` resets on a rerun.

Observed (output verbatim from `metrics.out`):

```
ci_runs | rerun_runs | rerun_rate_pct | attempt3_plus | max_attempt
431     | 44         | 10.21          | 11            | 5

conclusion | n    | zero_len | started_before_created
success    | 1993 | 0        | 0
skipped    | 295  | 178      | 0          <- completed_at can precede started_at (observed dur -1 s)
failure    | 49   | 0        | 0
cancelled  | 5    | 0        | 0

queue (started_at - created_at), executed jobs n=2042:  p50 4.0 s  p95 32.0 s  max 699.0 s
duration success n=1993:  p50 42.0 s  p95 439.8 s     success+failure n=2042: p50 43.0 s  p95 508.5 s
share of jobs: <=10 s 5.7 %, 10-60 s 54.4 %, 1-10 min 35.7 %, 10-60 min 4.3 %, >1 h 0.0 %

c1 (attempt 1) | cf (final) | runs          <- 5c, the 44 rerun runs
failure | success | 28
failure | failure | 15
cancelled | failure | 1

failed_final 84 | failed_first_attempt 111 | runs 431 | 19.49 % vs 25.75 %
rerun lag (end of attempt k to creation of attempt k+1): p50 4.0 min, p95 808.6 min (n=64)
```

Definitions the data supports (each checked against the raw rows printed in `metrics.out` sections 1 and 5):

| Measure | Definition | Key (no double count) | Result here | Status |
|---|---|---|---|---|
| Queue time | job `started_at` - `created_at`, only `conclusion` in (success, failure) | job id | p50 4 s, p95 32 s | verified for attempt 1 |
| Job duration | `completed_at` - `started_at`, same filter; report success-only and all separately (failures end early and pull percentiles down: p95 439.8 vs 508.5) | job id | p50 42-43 s | verified |
| Rerun rate (run level) | runs with `run_attempt` > 1 in list-runs / runs. List-runs reports the latest attempt number, each run once. | run id | 44 / 431 = 10.21 % | verified, needs no job rows |
| Retry load | retry attempts / first attempts = (108 - 44) / 431 | (run id, attempt) | 14.8 % | different number from rerun rate; name them differently |
| First-attempt failure rate | attempt-1 conclusion = failure / runs; needs the attempt endpoint | (run id, attempt) | 25.75 % (list-runs alone says 19.49 %) | verified |
| Flake rate (run level) | runs with attempt-1 failure and final success / runs | run id | 28 / 431 = 6.5 %; cure share 28 / 43 reruns after a failure = 65 % | verified; a lower bound (a failure that nobody reran is invisible) |
| Flake rate (job level) | (run id, job name) with a failure in attempt k and a success in attempt k' > k | (run id, job name) | not computed | UNVERIFIED, see below |
| Rerun lag | `created_at` of attempt k+1 minus `updated_at` of attempt k | (run id, attempt) | p50 4.0 min, p95 808.6 min | verified |

Traps found:
- Counting rows from `filter=all` multiplies a rerun run's jobs by its attempt count (79 failed attempt rows for 44 distinct runs). Counting only `latest` loses the failures that were retried away (111 first-attempt failures became 84 final failures). The key is always the pair (run id, attempt), and the job key is (run id, attempt, job name) because matrix names repeat across attempts.
- Run-level `created_at` for attempt >= 2 is later than `run_started_at` by about 2 s (median -2.5 s), so `run_started_at - created_at` is not a queue-time proxy for reruns; use job rows.
- Only 43 of 111 first-attempt failures were rerun, 38.7 %: "flake rate" computed as cured / failed is therefore 28 / 111 = 25 % under one denominator and 65 % under another. Pin the denominator in the metric name.
- Sampling caveat: the job sample contains 24 rerun runs of 25, so its percentiles over-represent rerun-prone commits; the population measures (rerun rate, failure rates) use all 431 runs.
- UNVERIFIED: the jobs listing for any attempt >= 2 (`/runs/{id}/jobs` with either filter, and `/attempts/{n}/jobs`) returned HTTP 502 after about 10 s on 2026-12-04 for `astral-sh/uv`, `denoland/deno`, `rust-lang/cargo` and `tokio-rs/tokio`, while `/attempts/1/jobs` and the run-attempt objects worked. So job-level flake, job `created_at` semantics for reruns, and whether "re-run failed jobs" lists the already-green jobs again could not be tested. The definition above is stated for a later run. 100-row pages also returned 502 on large runs; 50-row pages worked.

### 6. The eight metric sets

Column key: Inst = instrument; Attributes are bounded closed sets unless stated; Basis = semantic convention and its stability as of 2026-12; N/D = N when new instrumentation is needed, D when derivable from what the fleet already emits (section 9). Delta unless the row says cumulative.

#### 6.1 CLI (one process per invocation)

Questions an owner asks: is it getting slower, what fails and how, is startup costing us, are caches working, what is my network exposure, who is calling.

| # | Question | Metric | Inst, unit | Attributes | Source signal | Basis | N/D |
|---|---|---|---|---|---|---|---|
| CLI-1 | How long do commands take, per command, and what share fail? | `<ns>.command.duration` | Histogram, `s`, `B_fast` | `<ns>.command.name` (closed list, at most 40), `error.type` (failure only, `_OTHER` fallback) | `sh.ocx.command` fields `sh.ocx.command.duration`, `process.exit.code`, `error.type` ([telemetry.md:36-45](file:///home/mherwig/dev/ocx-sh/ocx/website/src/content/docs/reference/telemetry.md)); grim `grim.command` ([payload.rs:31](file:///home/mherwig/dev/grimoire-rs/grimoire/src/telemetry/payload.rs)) | custom; `error.type` Stable | D |
| CLI-2 | Does telemetry or startup cost user-visible time? | `<ns>.process.startup.duration` | Histogram, `s`, `B_fast` | none | exec to first command line (dotnet reports comparable "elapsed time from process start until entering main", SDK 5.0.202+) | custom | N |
| CLI-3 | Which remote calls are slow or failing? | `http.client.request.duration` | Histogram, `s`, `B_fast` | `http.request.method`, `server.address` (closed: configured registries, else `_OTHER`), `http.response.status_code`, `error.type` | HTTP client instrumentation | Stable | N |
| CLI-4 | Do caches work? | `<ns>.cache.lookups` | Counter, `{lookup}` | `<ns>.cache.name` (closed), `<ns>.cache.result` (`hit`, `miss`) | `sh.ocx.package.store_hit` (telemetry.md:51-57) | custom | D |
| CLI-5 | How much data moves per command? | `<ns>.transfer.size` | Histogram, `By`, bounds 1 KiB to 1 GiB or exponential | `<ns>.command.name` | `sh.ocx.package.download.size` | custom | D |
| CLI-6 | Where inside the command does time go? | `<ns>.stage.duration` | Histogram, `s`, `B_fast` | `<ns>.stage` (`resolve`, `download`, `extract`, closed) | `sh.ocx.package.resolve.duration`, `.download.duration`, `.extract.duration` | custom | D |
| CLI-7 | Does it fit memory limits (CI runners, low-end machines)? | `<ns>.process.memory.peak` | Histogram, `By` | `<ns>.command.name` | `getrusage` max RSS at exit (semconv has only current `process.memory.usage`, rc) | custom | N |
| CLI-8 | Which versions, platforms, callers (human, CI, agent) are active? | no instrument: `service.version`, `os.type`, `host.arch` as resource attributes plus `<ns>.caller` on CLI-1 | resource | `<ns>.caller` in {`human`, `ci`, `agent`} and `<ns>.caller.agent` (section 7) | resource detector (CI keys: [ci.rs:67-71](file:///home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/telemetry-audit/invocation-chains.md)) | resource attrs | D |

Budget: CLI-2 is the guard for the rule "telemetry cost on startup"; the metric exists so a regression is visible, the threshold is the owner's.

#### 6.2 Long-running service (cumulative)

| # | Question | Metric | Inst, unit | Attributes | Source | Basis | N/D |
|---|---|---|---|---|---|---|---|
| SVC-1 | Rate, error rate, latency per route | `http.server.request.duration` | Histogram, `s`, advised HTTP set plus the SLO threshold | `http.request.method`, `url.scheme`, `http.route` (low-cardinality, never the raw path), `http.response.status_code`, `error.type` | HTTP server instrumentation | Stable | N |
| SVC-2 | How many requests are in flight? | `http.server.active_requests` | UpDownCounter, `{request}` | `http.request.method`, `url.scheme` | same | Development, opt-in | N |
| SVC-3 | CPU saturation | `process.cpu.time` | Counter, `s` | `cpu.mode` (user, system, wait) | process instrumentation | Release Candidate | N |
| SVC-4 | Memory pressure | `process.memory.usage` | UpDownCounter, `By` | none | same | Release Candidate | N |
| SVC-5 | Descriptor and thread exhaustion | `process.unix.file_descriptor.count`, `process.thread.count` | UpDownCounter, `{file_descriptor}`, `{thread}` | none | same | Release Candidate | N |
| SVC-6 | Did it restart? | `process.uptime` | Gauge, `s` | none | same | Release Candidate | N |
| SVC-7 | Is work waiting (queue saturation)? | `<ns>.queue.depth` and `<ns>.queue.wait.duration` | UpDownCounter `{item}`; Histogram `s`, `B_queue` | `<ns>.queue.name` (closed) | worker or pool instrumentation | custom | N |
| SVC-8 | Is a dependency the cause? | `http.client.request.duration` | Histogram, `s` | `server.address` (closed), `http.response.status_code`, `error.type` | client instrumentation | Stable | N |
| SVC-9 | Does it meet the SLO? | ratio, no new instrument: good = SVC-1 buckets at or below the threshold and not 5xx, valid = SVC-1 count | derived | | SVC-1 | SRE Workbook good/valid form | D |

Rules from the SRE book: record latency of successes and failures separately (the `error.type` split does it); a 1-minute p99 can be an early saturation signal; page on symptoms (SVC-1, SVC-9), keep causes (SVC-3 to SVC-8) for diagnosis. Fleet has no service ([catalog-inventory.md:179](../telemetry-audit/catalog-inventory.md)), so this set is reference, not yet measured here. Not fetched (UNVERIFIED): `db.client.*` connection pool metrics.

#### 6.3 CI pipeline (per workflow run, job and attempt)

| # | Question | Metric | Inst, unit | Attributes | Source | Basis | N/D |
|---|---|---|---|---|---|---|---|
| CI-1 | How long do pipelines take and how do they end? | `cicd.pipeline.run.duration` | Histogram, `s`, `B_long` | `cicd.pipeline.name`, `cicd.pipeline.run.state` (`pending`, `executing`, `finalizing`), `cicd.pipeline.result` (`success`, `failure`, `timeout`, `skip`, `cancellation`, `error`), `error.type` (on failure), plus `<ns>.cicd.attempt.kind` in {`first`, `retry`} | `workflow_run` webhook or REST `runs/{id}/attempts/{n}` | Release Candidate; attempt kind custom | N |
| CI-2 | How long do jobs wait for a runner? | `<ns>.cicd.job.queue.duration` | Histogram, `s`, `B_queue` | `cicd.pipeline.name`, `<ns>.cicd.runner.class` (closed: `ubuntu`, `windows`, `macos`, `self-hosted`) | job `started_at` - `created_at`, executed jobs only | custom (no semconv queue metric) | N |
| CI-3 | How long does each job take? | `<ns>.cicd.job.duration` | Histogram, `s`, `B_long` | `cicd.pipeline.name`, `<ns>.cicd.job.name` (job family with matrix suffix stripped), `cicd.pipeline.result` | job `completed_at` - `started_at`, success and failure | custom (semconv has task attributes `cicd.pipeline.task.*`, no task duration metric) | N |
| CI-4 | How often are runs rerun? | rerun rate = runs with a retry / runs; as a metric: `<ns>.cicd.pipeline.run.retries` Counter `{retry}` | | `cicd.pipeline.name`, `<ns>.cicd.retry.cause` (`previous_failure`, `manual`, `cancelled`) | `run_attempt` > 1 | custom | N |
| CI-5 | How often does a rerun cure a failure (flake)? | exact (query on rows, key run id): flake-cured runs / runs. Metric proxy: CI-1 count with kind `retry` and result `success` / CI-1 count with kind `first` and result `failure` ("first-failure cure share"); name the denominator | derived | | CI-1 | custom | D after CI-1 |
| CI-6 | How many runs and workers are busy (saturation)? | `cicd.pipeline.run.active` UpDownCounter `{run}` (`cicd.pipeline.run.state`), `cicd.worker.count` UpDownCounter `{worker}` (`cicd.worker.state` = `available`, `busy`, `offline`) | | | CI server | Release Candidate | N |
| CI-7 | What breaks in the pipeline system itself? | `cicd.pipeline.run.errors` Counter `{error}`, `cicd.system.errors` Counter `{error}` (`cicd.system.component` = `controller`, `scheduler`, `agent`) | | `error.type` | CI server | Release Candidate | N |
| CI-8 | How long from commit to production, how often, how fast to recover? | DORA: `<ns>.deploy.lead_time` Histogram `s` `B_long`; deployment frequency = count of `<ns>.deploy.duration` points per period; `<ns>.deploy.recovery.duration` Histogram `s`; change fail rate and rework rate as ratios over deployment counts with `<ns>.deploy.outcome` | | `<ns>.deploy.environment` (closed) | deployment events | DORA page 2026-01-05 | N |

Per run id, attempt and trace linkage stay on spans and event rows (ci-run-identity dive); `run_id` is never a metric attribute. Test duration per case is not a metric: the fleet's JUnit-to-OTLP spans (invocation-chains.md section 6) are the right shape. Fleet fact: no step timing exists anywhere and `gh run rerun` is used 0 times ([invocation-chains.md:152-158,170-185](../telemetry-audit/invocation-chains.md)); every CI-* measure needs a new exporter.

#### 6.4 Build tool (one invocation of Bazel, Cargo, Gradle, Maven, CMake, Nix)

Bazel field names are read from the Build Event Protocol source (`scratch/metric-sets/bep.proto`, [build_event_stream.proto](https://github.com/bazelbuild/bazel/blob/master/src/main/java/com/google/devtools/build/lib/buildeventstream/proto/build_event_stream.proto)); other tools map by analogy and the mapping is UNVERIFIED (wave 2 build-gradle-maven).

| # | Question | Metric | Inst, unit | Attributes | Source (Bazel) | Basis | N/D |
|---|---|---|---|---|---|---|---|
| BLD-1 | How long does a build take, and cold or warm? | `<ns>.build.duration` | Histogram, `s`, `B_long` | `<ns>.build.tool` (closed), `<ns>.build.command` (`build`, `test`, `run`), `cicd.pipeline.result`, `<ns>.build.warmth` (`cold`, `warm` by cache-hit share, derived at emit) | `TimingMetrics.wall_time_in_ms` (proto:1233) | custom | D for Bazel traces, else N |
| BLD-2 | What bounds the build (critical path)? | `<ns>.build.critical_path.duration` | Histogram, `s` | `<ns>.build.tool` | `critical_path_time` (proto:1249) | custom | N |
| BLD-3 | Which cache hit rate? Name the cache. | `<ns>.build.cache.requests` | Counter, `{request}` | `<ns>.build.cache.kind` (`action`, `remote`, `disk`, `repository`), `<ns>.build.cache.result` (`hit`, `miss`) | `ActionSummary.action_cache_statistics` (proto:1124); `remote_cache_hits` is `deprecated = true` (proto:1115); catalog BZL-CI-32 forbids a build-wide remote figure from it ([catalog-inventory.md:114](../telemetry-audit/catalog-inventory.md)) | custom | N |
| BLD-4 | How much work was actually done? | `<ns>.build.actions` | Counter, `{action}` | `<ns>.build.action.state` (`created`, `executed`) | `actions_created` (proto:1076), `actions_executed` (proto:1086) | custom | N |
| BLD-5 | Parallelism achieved | ratio `cpu_time_in_ms` / `wall_time_in_ms`, unit `1`, computed at export: `<ns>.build.parallelism` Histogram, `1` | | `<ns>.build.tool` | `TimingMetrics` (proto:1231,1233) | custom | N |
| BLD-6 | Memory ceiling of the build host | `<ns>.build.memory.peak` Histogram `By` | | `<ns>.build.tool` | `peak_post_gc_heap_size` (proto:1137) | custom | N |
| BLD-7 | Network cost (remote cache, remote execution) | `<ns>.build.network.io` Counter `By` | | `network.io.direction` (`receive`, `transmit`) | `NetworkMetrics` `bytes_sent`, `bytes_recv` (proto:1512,1514) | `network.io.direction` is an existing semconv attribute; metric custom | N |
| BLD-8 | What fails? | CI-style count on BLD-1: failure share by `error.type` in {`analysis`, `execution`, `test`, `timeout`, `interrupted`} | derived | | BLD-1 | custom | D after BLD-1 |

The fleet's `bep_to_otlp.py` already emits traces with `ocx.source=ci|local` and `ci.run_url` ([invocation-chains.md:170-185](../telemetry-audit/invocation-chains.md)); BLD-1 to BLD-8 derive from the same BEP stream with a metrics exporter beside it.

#### 6.5 Library

A library emits nothing by default and accepts the host's logger; metrics exist only when the host opts in (PY-OBS-01, GO-OBS-02, SW-API-07, CS-OBS-15; CS-OBS-22: [catalog-inventory.md:109,179](../telemetry-audit/catalog-inventory.md)).

| # | Question | Metric | Inst, unit | Attributes | Source | Basis | N/D |
|---|---|---|---|---|---|---|---|
| LIB-1 | How long do my public operations take for a caller? | `<lib>.client.operation.duration` | Histogram, `s`, `B_fast` | `<lib>.operation` (closed list), `error.type` (failure only); at most two bounded tags | timer around the public entry point, recorded only when the instrument is enabled (`.NET`: `Duration.Enabled`) | custom, CS-OBS-22 shape | N |
| LIB-2 | How often do operations fail, and how? | no instrument: `error.type` on LIB-1 | | | LIB-1 | recording-errors | D |
| LIB-3 | Do retries hide trouble? | `<lib>.client.operation.retries` | Counter, `{retry}` | `<lib>.operation` | retry loop | custom | N |
| LIB-4 | Does the library's HTTP or process work behave? | none: reuse `http.client.request.duration` from the HTTP instrumentation; the library does not duplicate it | | | host instrumentation | Stable | D |

A shipped `ms` library histogram keeps its unit; rescaling or renaming a shipped instrument breaks every dashboard (CS-OBS-22). Version adoption of a library comes from registry download statistics and an opt-in sample, never from the library phoning home (section 8).

#### 6.6 Batch job (scheduled, finite)

| # | Question | Metric | Inst, unit | Attributes | Source | Basis | N/D |
|---|---|---|---|---|---|---|---|
| BAT-1 | When did it last succeed? (the key metric) | `<ns>.job.last_success.timestamp` | Gauge, `s` (Unix time) | `<ns>.job.name` | set at the end of a successful run | Prometheus "last time it succeeded"; alert on `time() - metric` | N |
| BAT-2 | How long did the run and each stage take? | `<ns>.job.duration`, `<ns>.job.stage.duration` | Histogram, `s`, `B_long` | `<ns>.job.name`, `<ns>.job.stage` (closed), `<ns>.job.result` | stage timers | Prometheus "how long each major stage took" | N |
| BAT-3 | Coverage: did it process enough of the data? | `<ns>.job.items` | Counter, `{item}` | `<ns>.job.name`, `<ns>.item.result` (`processed`, `failed`, `skipped`) | loop counters | Workbook coverage | N |
| BAT-4 | Freshness: how old is the data we serve? | `<ns>.job.output.age` | Gauge, `s` | `<ns>.job.name` | now minus newest produced record's own timestamp, reported as the timestamp when a scraper computes age | Workbook freshness | N |
| BAT-5 | Correctness: were outputs valid? | `<ns>.job.validation.failures` | Counter, `{record}` | `<ns>.job.name`, `<ns>.validation.rule` (closed) | post-run checks | Workbook correctness | N |
| BAT-6 | Did it retry itself into trouble? | `<ns>.job.attempts` | Counter, `{attempt}` | `<ns>.job.name`, `<ns>.job.result` | scheduler | Prometheus "attempt totals" | N |
| BAT-7 | Resource use | `process.cpu.time` (`s`), `process.memory.usage` (`By`) | | `cpu.mode` | process instrumentation | Release Candidate | N |

Pushing: Prometheus says batch-job metrics "are all gauges, and should be pushed to a PushGateway"; for jobs that run often, "consider converting them into daemons". With OTLP delta export the histogram and counter rows work without a gateway; the gauge BAT-1 needs a backend that keeps the last value past the job's exit. Fleet: only `PY-OBS-04` (exit code plus structured stdout) exists ([catalog-inventory.md:179](../telemetry-audit/catalog-inventory.md)); indexbot's `GITHUB_STEP_SUMMARY` failure reason is the closest ([invocation-chains.md:170-185](../telemetry-audit/invocation-chains.md)).

#### 6.7 Desktop app (including editor extensions)

| # | Question | Metric | Inst, unit | Attributes | Source | Basis | N/D |
|---|---|---|---|---|---|---|---|
| DSK-1 | How fast does it start? | `<ns>.app.startup.duration` | Histogram, `s`, `B_fast` | `<ns>.app.start.type` (`cold`, `warm`) | process start to first interactive paint (for an editor extension: activation) | custom | N |
| DSK-2 | Crash-free sessions? | `<ns>.app.sessions` | Counter, `{session}` | `<ns>.app.session.outcome` (`ok`, `crashed`, `killed`) | session end or next-launch crash marker; crash-free = 1 - crashed / total | custom; crash id on the record only (`app.crash.id`, Development) | N |
| DSK-3 | Is the UI smooth? | `<ns>.app.jank.frames` | Counter, `{frame}` | `<ns>.app.screen` (closed) | frame timing; semconv carries jank as `app.jank.frame_count`, `app.jank.period` (`s`), `app.jank.threshold` (`s`) attributes, Development | custom metric over Development attributes | N |
| DSK-4 | Which features are used? | `<ns>.app.feature.uses` | Counter, `{use}` | `<ns>.app.feature` (closed registry reviewed per release) | UI handlers | custom | N |
| DSK-5 | How long do user operations take? | `<ns>.app.operation.duration` | Histogram, `s`, `B_fast` | `<ns>.app.operation` (closed), `error.type` | operation timers | custom | N |
| DSK-6 | Which versions are live, are updates adopted? | resource: `service.version`, `app.build_id`; no instrument | | | resource attributes | `app.build_id` Development | D |
| DSK-7 | Footprint | `process.memory.usage` (`By`), `process.cpu.time` (`s`) | | `cpu.mode` | process instrumentation | Release Candidate | N |

`app.installation.id` (Development) "should persist across launches and upgrades" and hardware ids must not be used; it identifies a device, so it goes on event records for distinct-install counts and NEVER on a metric attribute (cardinality and personal-data risk). Offline: queue deltas to disk with an upper bound and drop oldest. Fleet: the only desktop-class surface is the VS Code extension with an output channel (`TS-OBS-01`, [catalog-inventory.md:179](../telemetry-audit/catalog-inventory.md)).

#### 6.8 AI agent

Two separate families (section 7 argues why); both sets are Development-stability and expect renames.

| # | Question | Metric | Inst, unit | Attributes | Source | Basis | N/D |
|---|---|---|---|---|---|---|---|
| AGT-1 | Which agents drive my CLI? (caller family) | `<ns>.caller.agent` attribute on CLI-1; no separate metric | attribute, closed set | `claude`, `cursor`, `gemini`, `copilot`, `codex`, `other`, `none` | env sniffing | Stripe CLI, .NET `llm` | N |
| AGT-2 | How long does one agent invocation take? | `gen_ai.invoke_agent.duration` | Histogram, `s`, `B_long` | `gen_ai.operation.name` (`invoke_agent`, `invoke_workflow`), `gen_ai.agent.name` (closed), `error.type` | agent runtime | GenAI v0.1.0, Development | N |
| AGT-3 | How much model work per invocation? | `gen_ai.invoke_agent.inference_calls` (`{inference_call}`), `gen_ai.invoke_agent.tool_calls` (`{tool_call}`) | Histogram | `gen_ai.agent.name`, `error.type` | counted per invocation, each logical inference once regardless of retries | GenAI v0.1.0, Development | N |
| AGT-4 | Tool-call latency and error rate | `gen_ai.execute_tool.duration` | Histogram, `s`, `B_fast` | `gen_ai.tool.name` (closed, from your tool list), `error.type` | tool wrapper | GenAI v0.1.0, Development | N |
| AGT-5 | Model latency | `gen_ai.client.inference.duration` (`s`), `gen_ai.client.inference.time_to_first_chunk` (`s`) | Histogram | `gen_ai.operation.name`, `gen_ai.provider.name`, `gen_ai.request.model`, `error.type` | SDK client | GenAI v0.1.0, Development | N |
| AGT-6 | Tokens used (the cost driver) | `gen_ai.client.inference.usage.input_tokens`, `.output_tokens`, `.cache_read.input_tokens`, `.cache_write.input_tokens`, `.reasoning.output_tokens` | Counter, `{token}` | `gen_ai.token.modality`, `gen_ai.provider.name`, `gen_ai.request.model`, `error.type` | SDK client | GenAI v0.1.0, Development | N |
| AGT-7 | Token spread per call | `gen_ai.client.inference.operation.input_tokens`, `.output_tokens` | Histogram, `{token}` | same | SDK client | GenAI v0.1.0, Development | N |
| AGT-8 | Turn latency (user prompt to final answer) | `<ns>.agent.turn.duration` | Histogram, `s`, `B_long` | `gen_ai.agent.name`, `<ns>.agent.turn.outcome` | custom; no GenAI metric exists | custom | N |
| AGT-9 | Did the task succeed? | `<ns>.agent.task.outcome` | Counter, `{task}` | `gen_ai.agent.name`, `<ns>.task.result` (`success`, `failure`, `abandoned`, `timeout`) | task harness verdict | custom | N |
| AGT-10 | Cost per task | not a metric: sum of AGT-6 per task joined to a dated price table by `gen_ai.request.model`; per-task id stays on spans | derived | | AGT-6 plus price table | GenAI has no cost metric (`grep -i cost` over `metrics.yaml` and `token-metrics.yaml`: no hit) | D after AGT-6 |

### 7. AI agent: caller tagging versus workload metrics

Agent as caller (my tool is invoked by an agent):
- Stripe CLI telemetry is enabled by default and, "If detected, the name of AI coding agents invoking the CLI (such as Claude Code, Cursor, or Cline)" is collected; opt-out `STRIPE_CLI_TELEMETRY_OPTOUT=1` or `true` ([Stripe](https://docs.stripe.com/cli/telemetry)). Not collected: arguments, flag values, paths.
- .NET SDK 10.0.100 and later reports "the detected LLM agent name"; detection reads environment variables and the values are not collected: `GITHUB_COPILOT_CLI_MODE` gives `copilot`, `CLAUDECODE` gives `claude`, `CURSOR_EDITOR` gives `cursor`, `GEMINI_CLI` gives `gemini`; "If the .NET CLI detects multiple agents, it concatenates the different agent values with a comma" ([.NET telemetry](https://learn.microsoft.com/dotnet/core/tools/telemetry), page dated 2026-10-01). Fleet audit: dotnet property `llm` ([exemplars.md:53,265](../telemetry-audit/exemplars.md)); next.js `agentName` via `@vercel/detect-agent`.
- Consequence: a closed set plus `other` and `none`; a comma-joined value is an unbounded product, so split into the set or collapse to `multiple`. Env sniffing is best-effort and spoofable, so the tag is a segmentation hint, never an access control.
- The tag answers "what share of my traffic is automated, which commands do agents use, do they hit more errors". It does not answer whether the agent's task succeeded.

Agent as workload (my code is an agent):
- Source: `open-telemetry/semantic-conventions-genai`, release v0.1.0 on 2026-11-21, "First standalone release", depending on semantic-conventions v1.45.0, changes since v1.41.0 ([release](https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0)). Repo README states no maturity level; the metric YAMLs mark every metric `stability: development` (`scratch/metric-sets/genai-metrics.yaml`, `genai-token-metrics.yaml`, [model/gen-ai](https://github.com/open-telemetry/semantic-conventions-genai/tree/main/model/gen-ai)). Treat every name below as unstable.
- v0.1.0 renames and removals that break older code:

| Before (semconv v1.41 era) | v0.1.0 |
|---|---|
| `gen_ai.client.token.usage` with `gen_ai.token.type` | removed: `gen_ai.client.inference.operation.input_tokens` and `.output_tokens` histograms (#374, #536) |
| `gen_ai.client.operation.duration` for inference, embeddings, agents, tools, retrieval | inference: `gen_ai.client.inference.duration`; embeddings: `gen_ai.client.embeddings.duration`; client agent call: `gen_ai.client.invoke_agent.duration`; tool: `gen_ai.execute_tool.duration`; retrieval no longer reported there |
| `gen_ai.client.operation.time_to_first_chunk`, `.time_per_output_chunk` | `gen_ai.client.inference.time_to_first_chunk`, `gen_ai.client.inference.time_per_output_chunk` |
| `gen_ai.usage.cache_creation.input_tokens` | `gen_ai.usage.cache_write.input_tokens` |
| `invoke_workflow` span, `gen_ai.workflow.name` | merged into `gen_ai.invoke_agent.internal`, recorded on `gen_ai.invoke_agent.duration`; `gen_ai.agent.name` |
| `gen_ai.client.operation.exception` | `gen_ai.client.inference.exception`, `.embeddings.exception`, `.invoke_agent.exception` |
| `gen_ai.provider.name` value `mistral_ai` | `mistral` |

- Metrics available: histograms `gen_ai.client.inference.duration`, `.embeddings.duration`, `gen_ai.client.invoke_agent.duration`, `gen_ai.invoke_agent.duration` (in-process invocation), `gen_ai.execute_tool.duration`, `gen_ai.retrieval.duration`, `gen_ai.invoke_agent.inference_calls`, `gen_ai.invoke_agent.tool_calls`, server-side `gen_ai.server.request.duration`, `gen_ai.server.time_per_output_token`, `gen_ai.server.time_to_first_token`; counters `gen_ai.client.inference.usage.*` in `{token}`. `gen_ai.client.operation.duration` keeps advised boundaries `[0.01 ... 60]` s.
- Gaps the owner must fill: cost, turn latency, task outcome, human-in-the-loop wait time. Prompt and completion content is span or event data (opt-in), never a metric attribute.

### 8. Usage analytics and the claims opt-in data cannot support

Measures (all computed within the opted-in cohort, from event records, not from metric attributes):

| Measure | Definition | Needs | Caveat |
|---|---|---|---|
| Version adoption | share of opted-in invocations (or distinct installs) per `service.version` per week | `service.version` resource attribute | Within cohort only; CI runners that pin a version dominate invocation counts, so count distinct installs and split by caller class |
| Command frequency | invocations per `<ns>.command.name` per week | CLI-1 | Counts predefined events only; "other" hides specifics (Cox) |
| Error class rate | failed invocations / invocations by `error.type` | CLI-1 | A rate over opted-in runs, not over users |
| CI versus human split | share by `<ns>.caller` | caller classifier (CI env list, agent env list as in .NET) | Classifier is heuristic; ephemeral runners inflate "installs" |
| Time to first success | per install: first successful `<ns>.command.name` in a defined set minus first-seen time | stable pseudonymous install id on event records only | Breaks for CI (every run looks new) and for users who opt in later (first-seen is the opt-in time, not the install time) |

Cannot be claimed from opt-in data (cohort bias; Cox: users who disable telemetry "won't appear in the data", counters show "that something happens, not why", per-system ratios must be distributions not totals, "Other" buckets hide specifics, silenced failures need stack-based crash counters) ([Cox](https://research.swtch.com/telemetry-uses)):

1. Total users, total installs, market share, or any absolute count of the population.
2. Adoption percentage of the whole user base (only "of opted-in invocations").
3. "Nobody uses X" or "X can be removed" from absence (absence in an opt-in sample is weak; Cox treats telemetry as "an additional input into decisions, not the only deciding factor").
4. Causes: why a command fails, why users restart.
5. Retention or churn trends across a change in consent prompt, default or wording: the cohort itself changed.
6. Geographic or customer-segment claims (no location data by design).
7. Anything about users on offline or air-gapped hosts.

Whether the default is opt-in or opt-out changes the cohort, not the bias class: fleet exemplars show 7 of 10 tools opt-out and `gh` moving to opt-out in 2026 (map conflict 20, consent-and-optout dive). Public adoption claims (download counts, stars, "used by N teams") are routed to MKT-MEAS-14 (not read here).

### 9. New instrumentation versus derive from what the fleet emits

Fleet today: `ocx` emits OTLP logs with event records `sh.ocx.command` (name, duration `s`, exit code, `error.type`) and `sh.ocx.package` (action, role, `store_hit`, download size `By`, resolve, download and extract durations) ([telemetry.md:34-62](file:///home/mherwig/dev/ocx-sh/ocx/website/src/content/docs/reference/telemetry.md)); `grim` emits `grim.command` and `grim.artifact.changed` ([payload.rs:31-32](file:///home/mherwig/dev/grimoire-rs/grimoire/src/telemetry/payload.rs), [export.rs:235,245](file:///home/mherwig/dev/grimoire-rs/grimoire/src/telemetry/export.rs)); no OTLP metrics or trace exporter exists in product code ([fleet-inventory.md:121,229](../telemetry-audit/fleet-inventory.md)); CI has JUnit-to-OTLP trace pushes and a BEP-to-OTLP script, no step timing, 0 `gh run rerun`, 0 workflows setting `OCX_TELEMETRY` ([invocation-chains.md:170-185](../telemetry-audit/invocation-chains.md)).

| Derive now from emitted records (a metrics view or a collector rule) | Needs new instrumentation |
|---|---|
| CLI-1, CLI-4, CLI-5, CLI-6, CLI-8 (from `sh.ocx.command`, `sh.ocx.package`, `grim.command`) | CLI-2, CLI-3, CLI-7 |
| BLD-1 (partly), BLD-8, BEP-based rows once BEP metrics are exported | BLD-2 to BLD-7 |
| CI-5 after CI-1 | CI-1 to CI-4, CI-6 to CI-8 (a webhook or REST poller exporter; per-attempt rows) |
| LIB-2, LIB-4, DSK-6, AGT-10 | all of service, batch, desktop, agent families |

## Normative guidance candidates

1. **Name the use case and the method before listing metrics.** Rationale: RED fits requests, pipeline SLIs fit batch and CI. Verify: the metrics doc names one of {RED+USE, pipeline SLIs, per-invocation record} per instrument family (reading heuristic).
2. **One duration histogram per operation family; ship no counter the histogram implies.** Rationale: rate, errors and latency all derive from it. Verify: `git ls-files -z '*.rs' '*.py' '*.cs' '*.ts' '*.go' | xargs -0 -r grep -nE 'counter\(|Counter<|create_counter'` and check no counter name equals `<x>.count` beside a `<x>.duration`.
3. **Durations are `s`; counts are `{thing}`; ratios `1`; bytes `By`; never a unit in the name.** Rationale: UCUM, semconv. Verify: `git ls-files -z ... | xargs -0 -r grep -nE '"[a-z_.]+\.(seconds|ms|bytes|count)"'` returns nothing for new instruments (shipped `ms` instruments are exempt and listed).
4. **`error.type` is on the duration histogram, only on failure, from a closed set with `_OTHER` fallback.** Rationale: derives error rate and keeps cardinality bounded. Verify: grep for `error.type` set on a success path; reading heuristic on the enum.
5. **No open-valued id on a metric attribute (`run_id`, `trace_id`, installation id, path, URL, user id, hostname, raw `llm` string).** Rationale: cardinality; Prometheus guideline "below 10" per metric. Verify: `git ls-files -z ... | xargs -0 -r grep -nE '(run_id|trace_id|installation|session_id|user)[a-z_.]*"?\s*[,:=]'` inside metric-record calls.
6. **Every metric attribute value comes from a documented closed set in the metric table.** Rationale: a reviewer can bound series count. Verify: the table lists the set; the set is an enum in code, not a free string.
7. **Pick temporality by process lifetime: cumulative for services, delta for processes that exit.** Rationale: a cumulative series from a one-shot process is a single point from zero. Verify: `grep -rn OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE` in the CLI/batch/CI launcher config returns `delta`.
8. **Do not rely on Prometheus native delta ingestion (`otlp-native-delta-ingestion`, "very early stage", 2026-12).** Rationale: experimental flag. Verify: Prometheus config has no dependency on it, or a Collector deltatocumulative step precedes Prometheus.
9. **Histogram boundaries are chosen per use case; the single HTTP advised set (top 10 s) is only for HTTP request durations.** Rationale: measured clamp: p50 and p95 reported as 10.0 s against true 43.0 s and 508.5 s. Verify: any duration histogram that can exceed 10 s sets `B_long`, `B_queue`, or exponential; grep `ExplicitBucketBoundaries|explicit_bucket_boundaries` next to its definition.
10. **Prefer exponential histograms (scale 3) when the whole pipeline supports them; else explicit. An SLO threshold MUST be an explicit boundary.** Rationale: 4.3 % error with no boundary design; good-events counting needs a bucket edge. Verify: SLO query's `le` value appears in the boundary list.
11. **A batch job exports last-success timestamp, duration, items by result, and input freshness.** Rationale: Prometheus and Workbook. Verify: the four instrument names exist in the job's code; alert uses `time() - <ns>.job.last_success.timestamp`.
12. **Export timestamps, never "seconds since".** Rationale: Prometheus guidance. Verify: no gauge named `*.age` is set from a stored elapsed value unless it is recomputed at scrape time.
13. **CI queue time is `started_at - created_at` over jobs with `conclusion` in (success, failure) only.** Rationale: skipped jobs have `completed_at` before `started_at` (measured). Verify: the query has a `conclusion IN ('success','failure')` predicate.
14. **CI counts are keyed (run id, attempt), job counts (run id, attempt, job name); never count raw rows of `filter=all` and never use only `filter=latest` for failure rates.** Rationale: `all` multiplies, `latest` hides retried failures (111 versus 84 here). Verify: `GROUP BY`/`DISTINCT` includes `run_attempt`; the dashboard states which attempt it reports.
15. **State the denominator in every CI ratio name (`rerun_rate_runs`, `retry_load_attempts`, `first_failure_cure_share`).** Rationale: same data gives 10.2 %, 14.8 %, 25 %, 65 %. Verify: ratio names carry the denominator word.
16. **`run_id` and `run_attempt` live on spans and event rows; a metric may carry only `attempt.kind` in {first, retry}.** Rationale: bounded. Verify: attribute list in the CI table.
17. **Name which cache a hit rate is; never source a build-wide remote hit rate from `remote_cache_hits`.** Rationale: field is deprecated; catalog BZL-CI-32. Verify: dashboard query reads `action_cache_statistics` with a `cache.kind` attribute.
18. **Agent-as-caller tagging is a closed-set attribute (`claude`, `cursor`, `gemini`, `copilot`, `codex`, `other`, `none`); a multi-agent match collapses to `multiple`.** Rationale: .NET joins agents with a comma, an unbounded product. Verify: the enum in code; no raw env value is copied.
19. **Use GenAI v0.1.0 names only with a stability banner "Development" in the metric table and a pinned version; never `gen_ai.client.token.usage`.** Rationale: removed in v0.1.0. Verify: `git ls-files -z ... | xargs -0 -r grep -n 'gen_ai.client.token.usage'` returns nothing.
20. **Cost per task is derived from token counters and a dated price table, never emitted with a hard-coded price.** Rationale: prices change, no GenAI cost metric. Verify: no `cost` or `usd` instrument in code unless it names the price table version.
21. **Usage analytics reports are labelled "opted-in cohort" and never state totals, share of market, or absence-based conclusions.** Rationale: cohort bias. Verify: reading heuristic against the seven claims in section 8.
22. **Every metric table row names a source signal and says new or derivable.** Rationale: prevents dashboards on data nobody emits. Verify: the table has a Source and N/D column.

## AI-agent angle

What an LLM characteristically gets wrong here, and the cheapest mechanical check:

| Mistake | Smallest check |
|---|---|
| Emits `http.server.duration` or `http.client.duration` in milliseconds (old pre-stabilisation names) | `grep -nE 'http\.(server|client)\.duration"'` must return nothing; correct names end `.request.duration` in `s` |
| Uses `gen_ai.client.token.usage` and `gen_ai.token.type` (removed in v0.1.0) | grep for those two strings |
| Invents `gen_ai.client.cost`, `gen_ai.usage.cost`, or `gen_ai.agent.turn.duration` | grep names against `model/gen-ai/metrics.yaml`; none exist |
| Puts `run_id`, user id, path or raw `llm` string in a metric attribute "for debugging" | rule 5 grep; reviewer reads attribute lists |
| Adds a `<x>.count` counter beside a `<x>.duration` histogram | rule 2 grep |
| Copies the HTTP bucket list onto every duration | rule 9: compare boundary list top to the max observed duration |
| Sets cumulative export in a CLI because it is the default, then wonders why Prometheus shows one point | rule 7 env grep |
| Counts CI failure rate from `filter=latest` or from every row of `filter=all` | rule 14 predicate check |
| Computes queue time for skipped jobs (zero or negative) | rule 13 predicate check |
| Claims "N % of users" from opt-in telemetry | rule 21 reading heuristic |
| Names `cicd.pipeline.run.attempt` as if semconv defined it | grep the registry: no attempt attribute exists (cicd registry page) |
| Puts `error.type` on success rows or uses `error.type=false`/`"none"` | rule 4: assert attribute absent on success |

## Contested / evolving

- **Delta versus cumulative for short-lived processes.** Spec lets the SDK pick; Prometheus ingestion of deltas is still experimental in 2026-12. Trend: delta-native backends and Prometheus native delta ingestion maturing; revisit when `otlp-native-delta-ingestion` leaves "very early stage".
- **Explicit versus exponential histograms.** Prometheus native histograms stable since v3.8.0 (scrape needs `scrape_native_histograms` from v3.9); OTel SDK page still lists exponential as a SHOULD with no stability label. Trend: exponential default within 12 months for Prometheus-class stacks.
- **CI semantic conventions.** All `cicd.*` metrics Release Candidate; the page says "more may be added". No queue, retry or task-duration metric yet; expect the owner-defined names here to collide with future additions. Check the registry before shipping.
- **GenAI conventions.** Standalone repo v0.1.0 (2026-11-21) with a long breaking-changes list and all metrics `development`; token and duration metrics were split by operation in this release. Expect more renames; pin the version.
- **Process metrics.** Page banner "Development", most metrics Release Candidate; `process.memory.utilization`, `process.disk.operations`, `process.signals_pending` Development.
- **App metrics.** `app.*` is attributes only, all Development; no desktop metric convention exists.
- **DORA.** Four keys became five (rework rate added, MTTR replaced by failed deployment recovery time), page 2026-01-05. Older dashboards still show four.
- **Agent detection variables.** .NET table lists four agents (page 2026-10-01); the Aspire CLI detector checks more `CLAUDE_CODE*` variables and says it mirrors .NET (search result only, UNVERIFIED). Lists drift; keep detection data-driven.
- **Opt-in versus opt-out defaults.** Contested in the fleet exemplars; does not change section 8's list.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://sre.google/sre-book/monitoring-distributed-systems/ | SRE book: four golden signals, symptoms vs causes, buckets | 2016, still canonical | Defines latency/traffic/errors/saturation and 3x bucket guidance (primary) |
| https://sre.google/workbook/implementing-slos/ | SRE Workbook: SLI = good/valid, pipeline SLIs | 2018 | Freshness, correctness, coverage for batch and CI (primary) |
| https://www.brendangregg.com/usemethod.html | USE method | long-lived | Resource side of service metrics (primary) |
| https://grafana.com/blog/the-red-method-how-to-instrument-your-services/ | RED method, Tom Wilkie | 2018-08-03 | Request-only scope of RED (practitioner) |
| https://dora.dev/guides/dora-metrics/ | DORA five metrics | updated 2026-01-05 | Current definitions, not goals (primary) |
| https://opentelemetry.io/docs/specs/semconv/http/http-metrics/ | HTTP metrics semconv | 2026-12 | Stable names, advised buckets stop at 10 s (primary) |
| https://opentelemetry.io/docs/specs/semconv/system/process-metrics/ | Process metrics semconv | 2026-12, Development page | Names, units, stability per metric (primary) |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ | CI/CD metrics semconv | 2026-12, Release Candidate | Pipeline metrics and enums (primary) |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/ | CI/CD attribute registry | 2026-12 | Confirms no run-attempt attribute (primary) |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/app/ | `app.*` attribute registry | 2026-12, Development | Desktop attributes, installation id rules (primary) |
| https://opentelemetry.io/docs/specs/semconv/general/metrics/ | General metric naming rules | 2026-12 | Units, annotations, UpDownCounter rule (primary) |
| https://opentelemetry.io/docs/specs/semconv/general/recording-errors/ | Recording errors | 2026-12 | `error.type` absent on success (primary) |
| https://opentelemetry.io/docs/specs/otel/metrics/sdk/ | Metrics SDK spec | 2026-12 | Default boundaries, exponential defaults (primary) |
| https://opentelemetry.io/docs/specs/otel/metrics/sdk_exporters/otlp/ | OTLP metrics exporter env vars | 2026-12 | Temporality and histogram-aggregation env vars (primary) |
| https://opentelemetry.io/docs/specs/otel/metrics/data-model/ | Metrics data model | 2026-12 | Delta vs cumulative trade-offs (primary) |
| https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0 | GenAI v0.1.0 release notes | 2026-11-21 | Full rename and breaking-change list (primary) |
| https://github.com/open-telemetry/semantic-conventions-genai/tree/main/model/gen-ai | GenAI metric definitions (`metrics.yaml`, `token-metrics.yaml`) | 2026-12 | Exact names, instruments, units, `development` stability (primary) |
| https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-metrics.md | GenAI metrics doc | 2026-12 | Advised buckets for `gen_ai.client.operation.duration` (primary) |
| https://prometheus.io/docs/practices/instrumentation/ | Prometheus instrumentation practices | 2026 | Batch jobs, last success, labels, timestamps (primary) |
| https://prometheus.io/docs/prometheus/latest/feature_flags/ | Prometheus feature flags | 2026 | Delta ingestion still experimental (primary) |
| https://prometheus.io/docs/specs/native_histograms/ | Native histograms spec | stable from v3.8.0 | Schema, OTel mapping, stability (primary) |
| https://docs.github.com/en/rest/actions/workflow-jobs | GitHub REST workflow jobs | 2026-12 | `filter=latest|all`, job fields (primary) |
| https://docs.github.com/en/rest/actions/workflow-runs | GitHub REST workflow runs | 2026-12 | `run_attempt`, attempt endpoint, 1,000 cap (primary) |
| https://github.com/bazelbuild/bazel/blob/master/src/main/java/com/google/devtools/build/lib/buildeventstream/proto/build_event_stream.proto | Bazel BEP proto | 2026-12 | `BuildMetrics` fields, deprecated `remote_cache_hits` (primary) |
| https://docs.stripe.com/cli/telemetry | Stripe CLI telemetry | 2026-12 | Agent-as-caller tagging, opt-out env (primary) |
| https://learn.microsoft.com/dotnet/core/tools/telemetry | .NET CLI telemetry | page dated 2026-10-01 | `llm` detection variables, CI detection (primary) |
| https://research.swtch.com/telemetry-uses | Russ Cox, "Use Cases for Transparent Telemetry" | 2023-02-08 | What counters answer and cannot (practitioner, Go team) |
| https://github.com/open-telemetry/semantic-conventions-genai | GenAI repo front page | 2026-12 | Repo status (no maturity statement) |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/vcs/ | VCS attribute registry | 2026-12 | Confirms no attempt attribute (primary) |
| `/home/mherwig/dev/ocx-sh/ocx/website/src/content/docs/reference/telemetry.md` | Fleet: what ocx emits (read-only) | 2026-12 | Derivable CLI measures |
| `.agents/research/telemetry-audit/{fleet-inventory,invocation-chains,exemplars,catalog-inventory}.md` | Fleet audits | 2026-12 | Fleet facts and catalog rule ids |
