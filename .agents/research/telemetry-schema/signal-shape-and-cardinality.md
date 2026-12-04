---
title: Signal shape per use case and the cardinality budget
topic: Which OTel signal carries which question (wide span, event log record, counter, metric) and the cardinality rules that keep it affordable
agent: telemetry deep-dive worker (signal-shape-and-cardinality)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 27
scope: |
  Covers: signal choice per use case (CLI, CI step, test run, batch job, service, library, AI agent), span granularity,
  metric cardinality limits across SDKs, Collector-side derivation (spanmetrics, count, signal_to_metrics), units and names,
  and a local 10,000-event experiment. Does not cover: sampling, exit/flush budgets, backend pricing (one dated backend
  reference elsewhere), GenAI metric names (moved to a separate repo, not read).
---

# Signal shape per use case and the cardinality budget

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Wide event versus pillars: what is evidence and what is vendor argument](#1-wide-event-versus-pillars)
   2. [Signal-shape table per use case](#2-signal-shape-table-per-use-case)
   3. [Do usage events stay log records or become spans](#3-usage-events-log-records-or-spans)
   4. [Span granularity, retries, and the span-event deprecation](#4-span-granularity-retries-and-span-event-deprecation)
   5. [SDK cardinality limit: spec and per-SDK status](#5-sdk-cardinality-limit)
   6. [Experiment: 10,000 events, one high-cardinality attribute, three paths](#6-experiment)
   7. [Where cardinality is enforced](#7-where-cardinality-is-enforced)
   8. [Which attributes may be metric dimensions](#8-metric-dimensions)
   9. [Units and names](#9-units-and-names)
   10. [Deriving metrics in the Collector](#10-deriving-metrics-in-the-collector)
   11. [Fleet evidence](#11-fleet-evidence)
   12. [Conflicts settled and items not read](#12-conflicts-and-unread)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- One wide event per unit of work is the primary signal for CLIs, CI steps, test runs, batch jobs and AI-agent sessions; metrics are the derived layer, not the source.
- A process with no SDK pipeline emits ONE log record (named event) per invocation, carrying `trace_id`/`span_id` from `TRACEPARENT` when present; with an SDK pipeline it emits ONE root span. Never both for the same fact.
- Keep usage events as log records in the fleet (ocx, grim); spans only where a trace context already exists and a real duration matters.
- Retries are child "attempt" spans or log events, not span events: `Span.AddEvent` and `RecordException` are deprecated for new code (blog 2026, OTEP 4430).
- Every metric dimension must be bounded by a number you can name in the review; run id, commit sha, path, user, URL, digest and timestamp are never dimensions.
- The OTel metrics SDK spec (Stable) defaults to a cardinality limit of 2000 per instrument and routes overflow into `otel.metric.overflow=true` with no measurement dropped; measured on Python 1.45.3: 2000 real series plus 1 overflow series holding the other 8000 counts.
- The limit is a safety net, not a design: at 2000 series per instrument the data past the limit is unattributable, so the dimension must be removed upstream.
- spanmetrics defaults to `aggregation_cardinality_limit: 0` (unlimited); measured: a unique `run.id` dimension produced 10,000 series and a 222 MB output file against 164 KB without it (1,350x).
- The count connector has no cardinality limit and is stateless per batch; a unique attribute gives one series per record (10,000 here).
- Cap at the Collector with `aggregation_cardinality_limit` (measured: 100 real series plus one overflow series holding 9,900) and drop id attributes before the connector.
- Units: UCUM, durations in seconds (`s`), counts as `{annotation}` singular, no unit in the name. spanmetrics still defaults to `ms`; set `histogram.unit: s` explicitly.
- A span that starts and ends in the same instant with the duration in an attribute (the fleet's CI test spans) breaks spanmetrics duration; set real start and end times.
- Prometheus-lineage guidance: most metrics have no labels; investigate any metric above cardinality 100; keep below 10 where possible.
- Honeycomb and ClickHouse cost figures are vendor claims; the only local measurement here is file size and series count, not cost.
- Derive RED-style metrics in the Collector (spanmetrics, count, signal_to_metrics), not in-process, for any process that is short-lived or has no SDK pipeline.
- Metrics still earn their place for alerting (cheap, exact, always-on) and for cheap long-retention rollups.

## Findings

### 1. Wide event versus pillars

Primary versus vendor, labelled:

| Claim | Source | Class |
|---|---|---|
| One wide event per unit of work; designate one `main` span; "wrapping absolutely everything in its own span is the most common failure mode" | [Morrell, 2024-10-22](https://jeremymorrell.dev/blog/a-practitioners-guide-to-wide-events/) | practitioner opinion |
| Morrell's 1M-event sample was about 1.6 GB NDJSON versus 80 MB in DuckDB | same | one author's measurement on his own data, not reproduced here |
| "Metrics are great when you know you want an exact answer to a very specific question that you know ahead of time"; plain metrics for alerting | same | practitioner |
| "with Wide Events approach we don't need to worry about cardinality" (Scuba, raw events, no pre-aggregation) | [Burmistrov, 2024-02-15](https://isburmistrov.substack.com/p/all-you-need-is-wide-events-not-metrics) | practitioner, one backend; true of raw storage, false of any pre-aggregating store |
| "Custom metrics is a euphemism for cardinality"; pay once not four times; metrics a "bridge to our past" | [Majors, 2024-08-07](https://charity.wtf/2024/08/07/is-it-time-to-version-observability-signs-point-to-yes/) | vendor (Honeycomb) argument |
| ClickHouse "still pays for cardinality, mostly at query time rather than during ingestion"; GROUP BY on 881k-value `request_path` took 9.4 s and 22.8 GiB peak memory | [ClickHouse, 2026-07-30](https://clickhouse.com/blog/clickhouse-vs-promethous-high-cardinality-part-2-cardinality-in-clickhouse) | vendor benchmark on own data; useful because it admits the cost moves to query time |
| 231 TB uncompressed attributes stored in 376 GB, estimated 70,000 USD per year S3 saving | [ClickHouse/Qonto, 2026-05-04](https://clickhouse.com/blog/qonto) | vendor customer story, self-reported estimate |
| Honeycomb counts metric usage as data points, not attribute combinations; any attribute can be grouped on regardless of cardinality | [Honeycomb docs](https://docs.honeycomb.io/get-started/basics/observability/concepts/high-cardinality/) | vendor documentation |

Reading: the structural claim (raw events keep every attribute; pre-aggregated metrics cannot) is sound and confirmed by the experiment below. The cost claims are vendor numbers; none was reproduced. Decision basis for this program: shape follows the question, not a pillar doctrine.

### 2. Signal-shape table per use case

Decision, as of 2026-12. "Primary" is where the data originates; "Derived" is produced by the Collector or backend from it.

| Use case | Primary signal | Metrics earn their place for | Span granularity | Notes |
|---|---|---|---|---|
| CLI (short-lived, no SDK pipeline) | one log record per invocation (named event, wide attributes, `trace_id`/`span_id` from `TRACEPARENT` if given) | Collector-derived invocation count, error count, duration histogram | none (no spans exported) | matches ocx and grim today; see section 3 |
| CLI with SDK pipeline | one root span per invocation (OBS-17), child span per retryable unit (OBS-18) | derived via spanmetrics on `span.name` | one per logical operation | root span carries the wide attributes |
| CI step | one root span per step, parented by the pipeline trace (`TRACEPARENT`) | `cicd.pipeline.run.duration` style rollups | step = one span | run id is a span/log attribute, never a metric dimension ([cicd metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/)) |
| Test run | one span per test case with real start and end; suite span as parent | pass/fail counters by suite (bounded) | per test case | the fleet's zero-duration spans lose duration (section 11) |
| Batch job | one wide root span or event per run; per-stage child spans | last-success timestamp and duration for alerting ([Prometheus](https://prometheus.io/docs/practices/instrumentation/)) | per stage | Prometheus: "the key metric of a batch job is the last time it succeeded" |
| Service | wide root span per request plus RED metrics from spanmetrics | alerting, SLOs, always-on rollups; this is where metrics matter most | per inbound request, per outbound call | sample traces, never sample the derived metrics' source if it feeds alerts (spanmetrics counts sampled spans only) |
| Library | spans for the logical operation only, span events/log records for sub-steps; depend on the API, never the SDK | none shipped by default; offer an opt-in meter | "create spans only for the logical request" ([libraries guide](https://opentelemetry.io/docs/concepts/instrumentation/libraries/)) | verbose spans behind an off-by-default option |
| AI agent | one session span with child spans per model call and tool call; a log event per tool call result | token and latency histograms by bounded model name | per model call, per tool call | GenAI semconv moved to its own repository ([notice](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-metrics/)); metric names UNVERIFIED here |

### 3. Usage events: log records or spans

Decision: usage events stay log records in any process without an SDK trace pipeline; they become a root span only when a real SDK pipeline already exists. Evidence and reasoning:

- Events are "log records with an event name"; use a span for "operations that have a duration and a meaningful boundary", an event for a "named, point-in-time" occurrence, a span attribute for properties of the whole operation ([semconv events](https://opentelemetry.io/docs/specs/semconv/general/events/), status Development). An invocation has a duration, so a span is the better model if it is free; for a CLI with no SDK pipeline it is not free.
- ocx and grim build SDK log records by hand and send them once, with no processor and no worker threads ([fleet-inventory.md:174](../telemetry-audit/fleet-inventory.md)). Converting to spans would add a trace pipeline for one record.
- The one record can still join a trace: set `trace_id`/`span_id` from `TRACEPARENT`, so the record is findable from the pipeline trace without a span.
- Duration goes in an attribute in seconds (see section 9) and is turned into a histogram by the Collector ([grim recipe](#11-fleet-evidence)), the same effect spanmetrics gives.
- Never emit both a span and a log record for the same invocation: double counting in every count-style query.
- Caveat: the event semantic conventions are Development stability; pin the event name and attribute set in the project schema, not in upstream names.

### 4. Span granularity, retries, and span-event deprecation

- One span per logical operation; sub-activities such as serialization are events, not spans ([libraries guide](https://opentelemetry.io/docs/concepts/instrumentation/libraries/)). Morrell: over-wrapping is "the most common failure mode".
- Span events are being phased out: `Span.AddEvent` and `Span.RecordException` are deprecated for new code; replacement is log-based events through the Logs API tied to the active trace ([OTel blog, plan in OTEP 4430, no date on page](https://opentelemetry.io/blog/2026/deprecating-span-events/)). The page says nothing about retries, so this is an inference: model each retry as a child attempt span (when each attempt has its own duration, as with `pull_layer` in OBS-18) or as a log event (point-in-time).
- Constant span names; ids and digests go in attributes. The libraries guide: "strive to use meaningful names and consider cardinality". High-cardinality span names also become the `span.name` dimension in spanmetrics (section 10), which is measured below to multiply series.

Wrong and right:

```text
span name: pull_layer sha256:ab12...   # 200 names, breaks group-by and spanmetrics
span name: pull_layer  attributes: oci.digest=sha256:ab12..., attempt=2
```

### 5. SDK cardinality limit

Spec ([metrics SDK, Stable](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/sdk.md), fetched 2026-12, spec release v1.63.0 of 2026-11-23 is latest per `gh api`):

- Precedence: a matching View's `aggregation_cardinality_limit`, else the reader's default per-instrument limit, else the default of 2000 ("SHOULD be used").
- Applied after attribute filtering, so a View can remove attributes first.
- Overflow goes to a synthetic series with attribute `otel.metric.overflow` = `true`; measurements "MUST NOT be double-counted or dropped".
- Cumulative sync instruments keep series seen before overflow; delta temporality "may export an arbitrary subset". Async instruments prefer first-observed attributes.
- The [supplementary guidelines](https://opentelemetry.io/docs/specs/otel/metrics/supplementary-guidelines/) say a limit is for memory control, give an example of 7 attributes by 30 values = 21,870,000,000 combinations, and give no numeric limit advice.

Per-SDK status (fetched from changelogs and releases, 2026-12):

| SDK | Default 2000 since | Config | Source |
|---|---|---|---|
| Go `sdk/metric` | v1.44.0, 2026-05-27 (breaking change) | `WithCardinalityLimit(0)` to disable; `OTEL_GO_X_CARDINALITY_LIMIT` deprecated | [release](https://github.com/open-telemetry/opentelemetry-go/releases/tag/v1.44.0) |
| Python | 1.45.2 / 0.66b2, 2026-10-29 (PR 5809) | `View(aggregation_cardinality_limit=...)`, reader `cardinality_limits`, declarative config | [changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md) |
| Rust `opentelemetry-sdk` | 0.30.0 (reintroduced after removal in 0.28) | via Views; `usize::MAX` rejected | [changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-sdk/CHANGELOG.md) |
| Java | limits stabilized 1.44.0 (2024-11-08); property `otel.java.metrics.cardinality.limit` stable 1.49.0 (2025-04-04) | property or `View` | [changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/CHANGELOG.md) |
| .NET | overflow attribute promoted from experimental to stable (version heading UNVERIFIED in my read: it showed 1.10.0-rc.1) | `MetricStreamConfiguration.CardinalityLimit` | [changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry/CHANGELOG.md) |
| JavaScript | default 2000 added (heading read as 1.29.0, UNVERIFIED) | via Views | [changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/CHANGELOG.md) |

Behavioural consequences: Go and Python changed from unlimited to capped in 2026, so a codebase written against older behaviour now loses attribution silently past 2000 series; Rust and JS and Java cap by default for longer. Python was unlimited until 2026-10-29 (inferred from the changelog entry being an "Added" feature).

### 6. Experiment

Setup (all files in `scratch/signal-shape-and-cardinality/`): 10,000 events, each with `run.id` (unique UUID) and `cmd` (5 values). Python SDK 1.45.3 sent OTLP/HTTP to `otel/opentelemetry-collector-contrib:0.166.0` (docker), which wrote JSON files. DuckDB 2.0.1 queried the flattened datapoints (`analyze.py`, `q.py`, results in `q.log`, `analyze.log`; reproduce with `run.sh`). Generator ran in 31.7 s.

Three paths:

- (a) SDK counter `exp.events.hi{run.id,cmd}` at the default limit, plus `exp.events.lo{cmd}` as control. One export at shutdown, cumulative.
- (b) one span `exp.command` per event, through the Collector `spanmetrics` connector: `spanmetrics/runid` (dimensions `run.id`,`cmd`, unlimited default), `spanmetrics/runid_capped` (`aggregation_cardinality_limit: 100`), `spanmetrics/cmd` (dimension `cmd` only); flush every 2 s.
- (c) one log record per event through the `count` connector: `count/runid` (attributes `run.id`,`cmd`) and `count/cmd` (attribute `cmd`).

Observed (from `q.log`):

| Path | Series (distinct attribute sets) | Overflow series | Counts conserved | Output size |
|---|---|---|---|---|
| (a) SDK `exp.events.hi`, default limit | 2001 | 1 (`otel.metric.overflow=true`, value 8000) | yes: sum 10000 | `m_sdk.jsonl` 459 KB (incl. control) |
| (a) SDK `exp.events.lo` (cmd only) | 5 | 0 | sum 10000 | same file |
| (b) spanmetrics, `run.id` dimension, no limit | 10,000 (calls and duration each) | 0 | 330,464 datapoints over 29 flushes | 222,222,865 bytes (222 MB) |
| (b) spanmetrics, limit 100 | 101 (100 real + overflow) | 1 (calls 9900, duration count 9900) | yes | 3.39 MB |
| (b) spanmetrics, `cmd` only | 5 | 0 | 2000 calls per `cmd` | 168 KB |
| (c) count, `run.id` | 10,000 | 0 | sum 10000 | 8.66 MB (10,000 per-batch exports) |
| (c) count, `cmd` only | 5 distinct, but 10,000 datapoints | 0 | sum 10000 | 7.9 MB |
| raw records for reference | 10,000 log lines | | | logs 7.31 MB; traces 8.10 MB (JSON) |

Findings from the run:

1. The Python SDK holds 2000 real series and then one overflow series that carried the other 8000 counts: total 10000, nothing dropped, but 80% of the events lost their `run.id`. Confirms spec behaviour, and shows the series count is limit plus one.
2. spanmetrics with no limit is the dangerous path: it re-emits every series on every flush (cumulative), so size scaled with series times flushes: 222 MB for 29 flushes of up to 10,000 series, versus 168 KB for the 5-series version. Only the dimension changed.
3. spanmetrics adds default dimensions `service.name`, `span.name`, `span.kind`, `status.code`, `collector.instance.id` ([README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/spanmetricsconnector/README.md)), visible in the `cmd`-only series keys; any of these with unbounded values multiplies series.
4. Collector-side capping works and conserves counts (9,900 in the overflow series), with the same attribute name as the SDK.
5. The count connector emitted one datapoint per received batch (my generator used a simple processor, so each batch held 1 record): the per-batch output size is an artifact of that and would be smaller with a batch processor; series counts are not. It does not aggregate across batches, so the downstream metrics backend must sum. UNVERIFIED: size with a batch processor (not run).
6. Spans/log records themselves cost 7 to 8 MB per 10,000 events in JSON, comparable to the metrics for the unique-id path; the raw record retains `run.id` exactly, the metrics lost it (a) or kept it at unbounded cost (b, c).
7. Not measured: cost, query time, memory of the SDK or Collector, delta temporality, `signal_to_metrics`. Single run on a contended machine (load average about 49), so timings are not evidence.

Query used to detect overflow in any exported metric file (DuckDB 2.0.1 after loading datapoints into `dp(src, name, unit, kind, attrs, val, cnt)`):

```sql
SELECT src, name, count(DISTINCT attrs) AS series,
       count(DISTINCT attrs) FILTER (attrs LIKE '%otel.metric.overflow%') AS overflow_series
FROM dp GROUP BY ALL HAVING series > 100 OR overflow_series > 0;
```

### 7. Where cardinality is enforced

| Layer | Mechanism | Default | Evidence |
|---|---|---|---|
| Instrumentation | do not record the attribute | n/a | the only layer that costs nothing; semconv makes high-cardinality metric attributes Opt-In ([requirement levels](https://opentelemetry.io/docs/specs/semconv/general/attribute-requirement-level/)) |
| SDK View | attribute filter, `aggregation_cardinality_limit` | 2000 per instrument | section 5 |
| Collector connector | spanmetrics `aggregation_cardinality_limit`, `exclude_dimensions`, `dimensions` allow-list | 0 = unlimited; defaults add `span.name` etc. | section 6; count connector documents none |
| Collector processor | drop or hash attributes before the connector (e.g. `transform`, `attributes`) | none | not tested here |
| Backend | per-series limits, per-series billing | vendor specific | out of scope |

Order matters: filter before the limit. SDK spec: limits apply "after attribute filtering". Remove id attributes in a View (or do not record them), then let the limit be only a guard.

### 8. Metric dimensions

Allowed only when the value set is bounded and enumerable in the review: command name, subcommand, outcome (`success`/`failure`), `error.type`, OS family, architecture, tool version, runner type, test suite. Never: run id, attempt id, commit sha, branch name, path, URL, digest, hostname of ephemeral runners, user, session id, timestamp, free-form error message.

- The CI/CD conventions say the pipeline run entity "should not be attached to metrics by default"; "inherently causes high cardinality and may increase costs" ([cicd metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/)).
- Prometheus: "Do not use labels to store dimensions with high cardinality" ([naming](https://prometheus.io/docs/practices/naming/)); "The vast majority of your metrics should have no labels"; keep cardinality "below 10", investigate "over 100" ([instrumentation](https://prometheus.io/docs/practices/instrumentation/)).
- Decrements must use the same attribute values as their increments ([semconv metrics](https://opentelemetry.io/docs/specs/semconv/general/metrics/)).
- Budget rule used here: product of dimension value counts per instrument must be at most 100 by design, with 2000 as hard SDK backstop.

### 9. Units and names

- Units follow UCUM; durations in seconds `s`; fractions use `1`; counts use curly annotations in the singular (`{request}`, `{error}`, `{event}`); prefer `By` over `MiBy`; units not repeated in the metric name ([semconv metrics](https://opentelemetry.io/docs/specs/semconv/general/metrics/), [metrics semconv overview](https://opentelemetry.io/docs/specs/otel/metrics/semantic_conventions/)).
- API level: units are opaque, case-sensitive ASCII, up to 63 characters; instrument names up to 255, case-insensitive, first char alphabetic ([metrics API](https://opentelemetry.io/docs/specs/otel/metrics/api/)). The API does not validate UCUM, so nothing stops `ms`.
- Prometheus lineage uses base units and suffixes (`_seconds`, `_bytes`, `_total`); the OTLP-to-Prometheus path appends them ([naming](https://prometheus.io/docs/practices/naming/)). In OTel keep the suffix out of the name.
- spanmetrics defaults to `histogram.unit: ms` and warns it will change to `s` under feature gate `connector.spanmetrics.useSecondAsDefaultMetricsUnit` (disabled by default, README fetched 2026-12). Observed in the run: unit `ms`. Setting `s` is documented but I did not run it: UNVERIFIED by experiment.
- Mixed units between SDK-emitted and Collector-derived histograms of the same quantity make dashboards wrong by 1000x; fix the unit once in the schema.
- Fleet evidence: grim's recipe emits `grim.invocation.duration` in seconds with `Double(...)` over an attribute named `grim.command.duration` ([telemetry.md:442-512](/home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/telemetry.md)); the CI test spans carry `tests.case.duration` in ms (fleet-inventory.md:182). Unit rule: attribute names for durations that are not spans end in nothing and carry seconds as double, or the name states the unit if it cannot be seconds.

### 10. Deriving metrics in the Collector

Connectors, all alpha (README fetched 2026-12):

| Connector | Input | Output | Cardinality control | Caveat |
|---|---|---|---|---|
| [spanmetrics](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/spanmetricsconnector/README.md) | spans | `traces.span.metrics.calls`, `traces.span.metrics.duration` (histogram), optional events | `aggregation_cardinality_limit` (default 0), `dimensions`, `exclude_dimensions`, `resource_metrics_cache_size` 1000 | default unit `ms`, flush 60 s, cumulative; counts only spans it receives (sampling bias) |
| [count](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/countconnector/README.md) | spans, span events, metrics, datapoints, logs | defaults `trace.span.count`, `log.record.count`; custom names; defining any custom metric drops the default for that type | none documented | stateful in memory; all data for a metric must reach one Collector instance or counts undercount |
| [signal_to_metrics](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/signaltometricsconnector/README.md) | traces, logs, metrics, profiles | sum, gauge, histogram, exponential histogram from OTTL | none documented; attributes you list are the dimensions | "does NOT perform any stateful or time based aggregations"; adds `signal_to_metrics.service.instance.id` |

Pattern for a CLI that exports log records only: `count` for invocations and errors, `signal_to_metrics` for the duration histogram, one `attributes` allow-list with bounded keys. This is what grim documents. A missing attribute with no `default_value` makes the connector skip the record (signaltometrics README), so a bad rename silently zeroes a metric; give every attribute a `default_value` or alert on a count of zero.

Why in the Collector and not in-process: a short-lived process would flush a cumulative counter once at exit, which the backend sees as a series that starts and ends in one scrape; the Collector derivation needs no SDK pipeline in the CLI, and the dimensions can change without releasing the tool. Cost: the Collector must see all records of a metric (statefulness), and sampling upstream biases spanmetrics.

### 11. Fleet evidence

- Spans are a UI device only: ocx has 1 production span, grim 2, mirror 0; "Exports anywhere: no"; product code exports only OTLP logs ([fleet-inventory.md:166-176](../telemetry-audit/fleet-inventory.md)); no OTLP metrics or trace export from product binaries (fleet-inventory.md:121).
- grim documents collector-derived metrics with `count` and `signal_to_metrics`, duration in seconds, both connectors alpha upstream ([telemetry.md:442-512](/home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/telemetry.md)).
- CI test spans are created and ended in the same instant, real duration in attribute `tests.case.duration` ms (fleet-inventory.md:113, 182). Inference (not run): spanmetrics duration for such spans is about zero, so a Collector-derived test-duration histogram is wrong; the fix is start and end timestamps from the JUnit data, with the attribute dropped.
- Catalog: OBS-17 (one root span per invocation) and OBS-18 (constant span names, one span per retryable unit) exist in the Rust set ([catalog-inventory.md:97-98](../telemetry-audit/catalog-inventory.md)); CS-OBS-17 describes one `Meter` per library. The audit records zero catalog hits for cardinality.
- Where the guidance meets the fleet: OBS-17 applies only where an SDK trace pipeline exists; in ocx and grim the "one root" is one log record per invocation.

### 12. Conflicts and unread

- Scout conflicts: the topic map assigns none of its 22 conflicts to this slug (read 2026-12-04). Related note: the brief names OBS-17 as "one root span when no SDK pipeline is used"; the catalog text reads as one root `tracing` span per command, which in ocx and grim is never exported. I settle it as: root span = tracing (in-process, UI/log correlation); exported root = a log record (section 3).
- KubeCon EU 2026 capping talk: [OTel blog](https://opentelemetry.io/blog/2026/kubecon-eu/) lists "Metrics That Lie: Understanding OpenTelemetry's Cardinality Capping and Its Implications" (Cijo Thomas, Microsoft, Observability Day, 2026-03-23, 17:15 to 17:25 CET). The page links no slides or recording and I could not read the sched page (HTTP 403). The talk is UNREAD: nothing in this document is taken from it.
- Not read: GenAI semconv (moved to a separate repository), Prometheus OTLP receiver behaviour, backend pricing pages.

## Normative guidance candidates

1. Rule: Every telemetry-emitting tool states its primary signal in one place: log record per invocation (no SDK pipeline) or root span per invocation (SDK pipeline), never both for one fact. Rationale: double counting in every count query. Verify: reading heuristic — the telemetry doc names exactly one of the two; `git ls-files -z docs | xargs -0 -r grep -E -i 'primary signal'` must hit.
2. Rule: A named event record carries `event_name`, a duration in seconds as double, an outcome, and the bounded attributes; ids go on the record, not on metrics. Rationale: the record is the source of truth the Collector derives from. Verify: grep the payload builder for `event_name`; a canary test asserts the attribute key set.
3. Rule: Never use run id, attempt, commit sha, branch, path, URL, digest, user or session as a metric attribute, a View-retained attribute, a spanmetrics `dimensions` entry, or a count/signal_to_metrics `attributes` key. Rationale: unbounded series; measured 10,000 series and 222 MB for 10,000 events. Verify: `git ls-files -z '*.yaml' '*.yml' | xargs -0 -r grep -E -n -A8 '(dimensions|attributes):' | grep -E 'run[._]?id|sha|path|url|digest|user|session'` prints nothing.
4. Rule: Every metric instrument documents its dimensions and the maximum value count of each; the product must be at most 100. Rationale: Prometheus guidance (below 10 target, over 100 investigate); SDK backstop 2000. Verify: reading heuristic — each `create_counter`/`Meter` call is followed by a comment or table row listing bounded dimensions; reviewer multiplies.
5. Rule: Do not rely on the SDK cardinality limit as the control; filter attributes first. Rationale: past the limit 80% of counts lost attribution (measured). Verify: DuckDB query in section 6 returns no row with `overflow_series > 0` for a representative run; or in a test, assert no datapoint has `otel.metric.overflow`.
6. Rule: Set `aggregation_cardinality_limit` explicitly on every spanmetrics connector (suggested 100 to 1000) and list `dimensions` explicitly. Rationale: default 0 is unlimited; measured. Verify: `git ls-files -z '*.yaml' '*.yml' | xargs -0 -r grep -l 'spanmetrics' | xargs -r grep -L 'aggregation_cardinality_limit'` prints nothing.
7. Rule: Set `histogram.unit: s` explicitly on spanmetrics until the default flips. Rationale: default `ms` vs semconv seconds. Verify: same file list, `grep -L -E 'unit: *s\b'`; also check feature gate `connector.spanmetrics.useSecondAsDefaultMetricsUnit` is not set inconsistently.
8. Rule: Durations in seconds, UCUM unit string, count annotations singular in braces, no unit in the instrument name. Rationale: semconv metrics naming; 1000x error when mixed. Verify: `git ls-files -z '*.rs' '*.py' '*.ts' '*.go' '*.cs' | xargs -0 -r grep -E -n '(unit *[=:(] *"?(ms|milliseconds|us|ns)\b|_ms\b|_seconds\b)'` is reviewed; any hit needs a documented reason.
9. Rule: A span carries real start and end times; a duration in an attribute is not a substitute. Rationale: zero-duration spans give a useless spanmetrics histogram and flat trace waterfalls. Verify: grep for span creation followed by immediate `end` in the same statement block; test: assert `end_time - start_time > 0` for a test case span.
10. Rule: Span names are constant literals; variable parts are attributes. Rationale: `span.name` is a spanmetrics dimension and a group-by key. Verify: `git ls-files -z '*.rs' | xargs -0 -r grep -E -n 'span!\(.*format!'` and equivalents prints nothing.
11. Rule: Retries are child attempt spans (one per attempt, with `attempt` as attribute) or log events; do not add new `Span.AddEvent` or `RecordException` calls. Rationale: span events deprecated for new code. Verify: `git ls-files -z '*.py' '*.ts' '*.java' '*.cs' '*.go' '*.rs' | xargs -0 -r grep -E -n 'add_event|AddEvent|record_exception|RecordException|recordException'` hits only in files with a documented exemption.
12. Rule: A library depends on the OTel API only, creates spans for its logical operations, and puts verbose spans behind an off-by-default option. Rationale: libraries guide. Verify: dependency manifest lists the API package and not the SDK package.
13. Rule: Derive invocation counts, error counts and duration histograms in the Collector, from the record; give every connector attribute a `default_value`, and alert on a derived counter that is zero for 24 h. Rationale: a missing attribute skips the record silently (signaltometrics README). Verify: Collector config grep: every `attributes:` entry under `count` or `signal_to_metrics` has `default_value` or the doc states why not.
14. Rule: A Collector running `count` or `spanmetrics` must receive all records of a metric (single instance or a load-balancing exporter keyed on the metric's attributes). Rationale: stateful, undercounts. Verify: deployment doc names the topology.
15. Rule: Metrics that drive alerts do not depend on sampled spans. Rationale: spanmetrics counts what it receives. Verify: reading heuristic — pipeline config puts spanmetrics before any sampler, or the alert uses a count connector over unsampled logs.
16. Rule: Cite vendor cost figures as vendor claims, with the date, in any rule or doc text. Rationale: not reproducible. Verify: reading heuristic; each figure in a doc has a "(vendor claim, <date>)" tag.

## AI-agent angle

| Mistake an LLM makes | Why it compiles/appears fine | Mechanical check |
|---|---|---|
| Adds `run.id`/`user.id`/`commit.sha` to a counter or histogram because it is "useful context" | no error; works in dev | rule 3 grep; DuckDB overflow query on a smoke run |
| Believes the SDK cap is "unlimited by default" (old Go or Python behaviour) or that overflow drops data | older tutorials; pre-2026 SDKs were unlimited | assert `otel.metric.overflow` appears when 2001 sets are fed in a unit test |
| Uses `ms` units for durations (copying spanmetrics default or older semconv) | accepted as opaque string | rule 8 grep |
| Emits both a span and a log record per invocation | each looks reasonable alone | count query: records and spans per run id must not both be exactly 1 for the same fact |
| Uses `span.add_event` for retries | worked for years; still compiles | rule 11 grep |
| Wraps every function in a span (over-wrapping) | looks thorough | review: spans per invocation vs logical operations; Morrell warns |
| Builds span names with `format!`/f-strings including ids | readable in logs | rule 10 grep |
| Configures spanmetrics with dimensions and no limit | default 0 accepted | rule 6 grep |
| Computes duration in an attribute with a zero-length span | span API makes start==end easy | rule 9 test |
| Assumes `log.count` is the count connector default (it is `log.record.count`) | plausible name | check the metric name in tests against README |
| Cites vendor cost numbers as facts | confident tone in sources | rule 16 |

## Contested / evolving

- Wide events replacing metrics: Majors predicts (2024-08) most teams on wide events within five years; Honeycomb and ClickHouse sell exactly that; Prometheus-lineage and alerting practice still rely on metrics. As of 2026-12 the pattern in the OTel ecosystem is event-first plus Collector-derived metrics (connectors are all alpha), not metric-less. Trend: toward derived metrics.
- Span events versus log events: span events deprecated for new use (2026 blog), conversion back is planned; instrumentation libraries migrate at their next major versions. Trend: log-based events.
- Event semantic conventions are Development stability; a project schema must own its own event names.
- spanmetrics default unit `ms` to `s`: announced, gated, not yet flipped as of Collector 0.166.0 (2026-11-24). Re-check on each Collector upgrade.
- Default SDK limits are recent (Go 2026-05, Python 2026-10); behaviour varies by SDK version. Trend: all SDKs cap at 2000.
- Whether ClickHouse-style stores make cardinality "free": ClickHouse's own 2026-07 post says the cost moves to query time.
- Connector stability: spanmetrics, count, signal_to_metrics all alpha; option names may change per release (grim doc says the same).

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/sdk.md | Metrics SDK spec (Stable); limit 2000, overflow attribute (primary) | fetched 2026-12; spec v1.63.0 2026-11-23 | the normative limit behaviour |
| https://opentelemetry.io/docs/specs/otel/metrics/supplementary-guidelines/ | Spec supplementary guidelines (primary) | 2026-12 | cardinality explosion rationale |
| https://opentelemetry.io/docs/specs/otel/metrics/api/ | Metrics API (primary) | 2026-12 | unit and name syntax |
| https://opentelemetry.io/docs/specs/otel/metrics/semantic_conventions/ | Metrics semconv overview (primary) | 2026-12 | UCUM, attribute selection |
| https://opentelemetry.io/docs/specs/semconv/general/metrics/ | semconv metric naming (primary) | 2026-12 | units, naming rules |
| https://opentelemetry.io/docs/specs/semconv/general/attribute-requirement-level/ | semconv requirement levels (primary) | 2026-12 | high-cardinality metric attributes are Opt-In |
| https://opentelemetry.io/docs/specs/semconv/general/events/ | semconv events (primary, Development) | 2026-12 | span vs event vs attribute |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ | CI/CD metrics (primary, Release Candidate) | 2026-12 | run id kept off metrics; units |
| https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-metrics/ | moved notice (primary) | 2026-12 | GenAI conventions relocated |
| https://opentelemetry.io/docs/concepts/instrumentation/libraries/ | library instrumentation guide (primary) | 2026-12 | granularity, API-only |
| https://opentelemetry.io/blog/2026/deprecating-span-events/ | span event deprecation (primary) | 2026, undated page | retries and exceptions as log events |
| https://opentelemetry.io/blog/2026/kubecon-eu/ | KubeCon EU 2026 roundup (primary) | 2026-03 | names the capping talk; no slides linked |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/spanmetricsconnector/README.md | spanmetrics README (primary) | Collector contrib 0.166.0 era, 2026-12 | defaults: `ms`, limit 0 |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/countconnector/README.md | count connector README (primary) | 2026-12 | `log.record.count`, no limit |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/signaltometricsconnector/README.md | signal_to_metrics README (primary) | 2026-12 | stateless, OTTL |
| https://github.com/open-telemetry/opentelemetry-go/releases/tag/v1.44.0 | Go release notes (primary) | 2026-05-27 | default 2000, breaking |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md | Python changelog (primary) | 1.45.2 on 2026-10-29 | default 2000, View config |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-sdk/CHANGELOG.md | Rust SDK changelog (primary) | 0.30.0 era | reintroduced limit |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/CHANGELOG.md | Java changelog (primary) | 1.44.0 2024-11-08, 1.49.0 2025-04-04 | stable property |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry/CHANGELOG.md | .NET changelog (primary) | 2026-12 | overflow attribute stable |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/CHANGELOG.md | JS changelog (primary) | 2026-12 | default limit 2000 |
| https://prometheus.io/docs/practices/instrumentation/ | Prometheus instrumentation practice | current | label budgets, batch job metric |
| https://prometheus.io/docs/practices/naming/ | Prometheus naming | current | base units, high-cardinality warning |
| https://jeremymorrell.dev/blog/a-practitioners-guide-to-wide-events/ | wide events practice | 2024-10-22 | one main span, over-wrapping |
| https://isburmistrov.substack.com/p/all-you-need-is-wide-events-not-metrics | wide events essay | 2024-02-15 | Scuba, metrics as derived |
| https://charity.wtf/2024/08/07/is-it-time-to-version-observability-signs-point-to-yes/ | observability 2.0 (vendor argument) | 2024-08-07 | the pillar critique, labelled vendor |
| https://clickhouse.com/blog/clickhouse-vs-promethous-high-cardinality-part-2-cardinality-in-clickhouse | ClickHouse benchmark (vendor) | 2026-07-30 | cost moves to query time |
| https://clickhouse.com/blog/qonto | ClickHouse customer story (vendor) | 2026-05-04 | compression claim, labelled |
| https://docs.honeycomb.io/get-started/basics/observability/concepts/high-cardinality/ | Honeycomb docs (vendor) | current | pricing model claim, labelled |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/.agents/research/telemetry-audit/fleet-inventory.md | fleet audit (local, primary) | 2026-12 | span and export facts |
| /home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/telemetry.md | grim telemetry doc (local, primary) | 2026-12 | collector recipe 442-512 |
| Experiment files under `.agents/research/telemetry-schema/scratch/signal-shape-and-cardinality/` | collector.yaml, gen.py, analyze.py, q.py, q.log, run.sh | 2026-12-04 | reproducible numbers |
