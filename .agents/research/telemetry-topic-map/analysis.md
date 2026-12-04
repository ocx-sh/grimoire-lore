---
title: Telemetry analysis and presentation - landscape scout
corpus: metric frameworks, semconv metrics, storage/query options, dashboards-as-code, SLO alerting, analysis traps
agent: scout (analysis corpus)
model: sonnet
date_researched: 2026-12-04
sources_count: 22
---

## What was surveyed

Fetched pages (all read 2026-12-04; see Sources). Not fetched, so listed as UNVERIFIED leads only: Tempo/TraceQL, Loki/LogQL, Prometheus/Mimir/VictoriaMetrics, SigNoz, OpenObserve, Quickwit, Jaeger v2, Pyrra, GitLab analytics APIs, SPACE/DevEx, OTel Arrow spec, GitHub run-level timing API, Stephen Few, monitoring-mixins, published CI dashboards, OTel Collector self-monitoring dashboards. Several fetches (DuckDB `read_json` details, OpenSLO, Bazel BEP fields) returned thin pages; claims from them are limited to what was returned.

## Candidate topics

| slug | topic (question) | why it matters | source | covered? | priority |
|---|---|---|---|---|---|
| framework-per-use-case | Which metric framework (RED, USE, Four Golden Signals, SLI menu) fits CLI, service, CI pipeline, build tool, library, batch job, desktop app, AI agent, and where does each fail? | Grafana says RED suits services, USE resources; none fit a process that lives 40 ms. Output is a metric set per use case | [Grafana best practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/) | no | high |
| cli-metric-set | What is the minimal metric set for a short-lived CLI (command frequency, error-class rate, duration percentiles, version adoption, time-to-first-success)? | No semconv covers CLI usage; `process.*` is service-shaped. Must be designed, with exact names/units | [process metrics](https://opentelemetry.io/docs/specs/semconv/system/process-metrics/) | no | high |
| cicd-semconv-metrics | Which `cicd.*` and `vcs.*` metrics and spans exist, with what units and stability, and what do they omit (queue time, flake rate, cache hit, cost)? | Exactly 5 `cicd.*` metrics, all Release Candidate; no queue-time, rerun, flake or cost metric. Gap defines custom-metric work | [cicd metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/), [cicd spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/) | no | high |
| ci-metric-menu | Which CI metrics (queue time, duration p50/p95, flake rate, rerun rate, cache-hit rate, cost per run, time-to-green) are definable from run/job timestamps alone? | Tells the program what can be derived from GitHub API without any instrumentation | [workflow jobs API](https://docs.github.com/en/rest/actions/workflow-jobs) | no | high |
| github-api-as-source | Can the GitHub jobs API (`created_at`, `started_at`, `completed_at`, per-step times, `run_attempt`, runner labels) replace in-pipeline instrumentation for a metrics baseline? | Zero-install path; queue time = `started_at - created_at`; step granularity exists. Rate limit and retention unverified | [workflow jobs API](https://docs.github.com/en/rest/actions/workflow-jobs) | no | high |
| dora-current | What are the current DORA metrics and how do they map to computable queries? | Now five metrics (change lead time, deployment frequency, failed deployment recovery time, change fail rate, deployment rework rate); MTTR renamed. Old four-key queries are stale | [DORA guide](https://dora.dev/guides/dora-metrics/) | no | medium |
| build-tool-metrics | Which build metrics (critical path, action cache hit, remote exec, wall vs CPU time) does each build tool expose, and in which file/format? | Bazel: JSON trace profile has critical path, BEP is protobuf, execution log gives spawn metrics (5.2+), graph log gives drag (6.0+). No official hit-rate recipe. Other tools (Gradle, Maven, Cargo, CMake, Nix) not yet surveyed | [Bazel metrics](https://bazel.build/configure/build-performance-metrics) | no | medium |
| semconv-http-names | What are the exact stable HTTP metric names, units and advised buckets? | Only `http.server.request.duration` and `http.client.request.duration` are Stable (`s`, 14 advised buckets 5 ms..10 s); the rest are Development. Dashboards must key on the stable ones | [HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/) | no | high |
| semconv-process-runtime | Which process/runtime metrics are safe to chart for a CLI or batch job? | 15 `process.*` metrics, mostly Release Candidate; `process.uptime`, `process.cpu.time`, `process.memory.usage` usable; Development ones may be renamed | [process metrics](https://opentelemetry.io/docs/specs/semconv/system/process-metrics/) | no | medium |
| semconv-genai-moved | Where do gen-ai metric names live now and are they stable, for AI-agent telemetry? | The old page says GenAI conventions MOVED to a separate repo; names and stability must be re-fetched there before any rule cites them | [moved notice](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-metrics/), [new repo](https://github.com/open-telemetry/semantic-conventions-genai) | no | high |
| agent-metric-set | What is the metric set for an AI agent (token use, tool-call error rate, turn latency, cost per task)? | Agent is a listed use case with no framework; depends on candidate above | [semconv-genai repo](https://github.com/open-telemetry/semantic-conventions-genai) | no | medium |
| local-store-ladder | What is the decision ladder for small-team/offline storage: file exporter -> DuckDB -> Parquet -> ClickHouse -> LGTM? | Tool choice is a research output; each rung has a trigger (volume, concurrency, retention) | [file exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/fileexporter) | no | high |
| file-exporter-ops | How should the Collector file exporter be configured (json vs proto, rotation, zstd, `group_by`) for later analysis? | Alpha stability; default 100 MB rotation, 100 backups, no compression; JSON is one line per batch not per record; no Parquet | [file exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/fileexporter) | no | high |
| duckdb-otlp-ext | Does the `otlp` DuckDB community extension read OTLP JSONL/protobuf reliably, and what is its stability/version coupling? | `read_otlp_traces/logs`, four metric readers, ClickHouse-style columns, live `otlp_serve`; docs disagree on min DuckDB version and gRPC; community-maintained single author | [DuckDB otlp ext](https://duckdb.org/community_extensions/extensions/otlp) | no | high |
| duckdb-json-fallback | When no extension is acceptable, how do you query raw OTLP JSON lines with core `read_json` (unnest of resourceSpans/scopeSpans)? | Dependency-free path; needs nested-array unnest queries; page fetched was thin, so recipe must be tested | [DuckDB JSON](https://duckdb.org/docs/2.0/data/json/overview.html) | no | medium |
| otlp-to-parquet | Is converting OTLP to Parquet (otlp2parquet or Collector) worth it vs reading JSONL? | otlp2parquet 0.8.2: HTTP only (no gRPC), partitioned by signal/service, "API may change", will converge with OTAP | [otlp2parquet](https://docs.rs/crate/otlp2parquet/0.8.2) | no | medium |
| lgtm-image-limits | When is `grafana/otel-lgtm` appropriate and what are its limits? | Bundles Collector, Prometheus, Tempo, Loki, Pyroscope, Grafana; docs say dev/demo/test only, not production; data in `/data`; retention via `*_EXTRA_ARGS` | [docker-otel-lgtm](https://github.com/grafana/docker-otel-lgtm) | no | high |
| clickstack-option | Is ClickStack (ClickHouse + UI + custom collector) a viable self-hosted tier above DuckDB? | Opinionated OTel schema in ClickHouse, MCP server for agents; local all-in-one mode not documented on the page fetched | [ClickStack](https://clickhouse.com/docs/use-cases/observability/clickstack/overview) | no | medium |
| backend-comparison-unverified | How do Tempo/Loki/Prometheus/VictoriaMetrics/SigNoz/OpenObserve/Quickwit/Jaeger v2 compare on query language, footprint and OTLP-native ingest? | Needed for the one dated backend reference; not fetched in this pass | UNVERIFIED | no | medium |
| dashboard-schema-v2 | Which Grafana dashboard JSON schema should shipped dashboards use (Classic, V1 resource, V2)? | V2 is current but Swagger reference labelled `v2beta1`; V1 was API default 12.2-13.0; Classic remains the grafana.com sharing format. Wrong pick breaks import | [Grafana JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/) | no | high |
| dashboards-as-code-tool | Which dashboards-as-code route (Foundation SDK, grafonnet, Terraform, Git Sync, `gcx` CLI, file provisioning, Perses DaC) should ship? | Grafana docs call grafonnet "not officially supported" and recommend the Foundation SDK; Grizzly removed; Perses has CUE/Go SDKs and `percli` | [Grafana as-code](https://grafana.com/docs/grafana/latest/as-code/), [Perses DaC](https://perses.dev/perses/docs/dac/getting-started/) | no | high |
| dashboard-design-rules | What design rules make a dashboard answer one question (maturity levels, variables, normalized axes, no stacked-graph traps)? | Grafana maturity model: medium = templated + versioned JSON, high = no browser edits. Gives a lintable checklist | [Grafana best practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/) | no | medium |
| dashboard-per-usecase | What are the panel layouts for the 8 use cases (CLI fleet, CI pipeline, build, service, agent)? | The owner wants ready dashboard designs; no published CI/CLI reference dashboards were fetched | UNVERIFIED | no | high |
| burn-rate-alerts | What are the multiwindow multi-burn-rate parameters and do they transfer to low-traffic CLIs and CI? | 99.9% SLO: 14.4x/1h+5m (2% budget), 6x/6h+30m (5%), 1x/3d+6h (10%); short window ~1/12 of long; no `for:`; low traffic needs synthetic traffic or lower SLO | [SRE workbook](https://sre.google/workbook/alerting-on-slos/) | no | high |
| slo-as-code | Sloth vs OpenSLO vs Pyrra: which generates burn-rate rules plus dashboard from one spec? | Sloth emits SLI recording rules, multiwindow alerts and a Grafana dashboard from YAML (`prometheus/v1`); OpenSLO is a YAML spec with no version found on page; Pyrra unverified | [Sloth](https://github.com/slok/sloth), [OpenSLO](https://github.com/OpenSLO/OpenSLO) | no | medium |
| ci-slo-menu | What SLIs/SLOs make sense for CI (time-to-green p95, availability of main, queue time)? | CI has few requests, so request-based SLOs mislead; event/time-based SLIs needed | [SRE workbook](https://sre.google/workbook/alerting-on-slos/) | no | medium |
| temporality-delta-cumulative | Delta or cumulative temporality for short-lived processes, and how are counter resets treated? | Temporality Stable, but "Resets and Gaps" and overlap handling are Development. A CLI emitting cumulative from a fresh process resets every run; delta suits it | [metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/) | no | high |
| percentile-aggregation | Why must percentiles never be averaged, and how do histograms (explicit vs exponential) merge correctly? | Exponential histograms are Stable with perfect subsetting and mergeable zero buckets; explicit buckets must match to merge. Wrong p95-of-p95 is the commonest dashboard lie | [metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/) | no | high |
| bucket-choice | Which bucket boundaries for CLI/CI durations, given semconv advises 5 ms-10 s for HTTP? | Advised HTTP buckets top out at 10 s; CLI and CI runs run seconds to hours, so defaults saturate the last bucket. Pick exponential or custom | [HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/) | no | high |
| sampling-adjusted-counts | How do you compute counts from sampled traces (`th` in tracestate, adjusted count = 2^56/(2^56-T))? | Spec page is Development; non-probabilistic sampling has no defined adjusted count. Sampled spans give wrong command counts if not adjusted | [probability sampling](https://opentelemetry.io/docs/specs/otel/trace/tracestate-probability-sampling/) | no | medium |
| exemplars-links | How do exemplars link a slow histogram bucket to a trace, and what drops them? | Exemplars Stable in data model; spanmetrics keeps max 5 per point, only one flush interval, off by default | [data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/), [spanmetrics](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector) | no | medium |
| spanmetrics-derived | Should metrics be derived from spans (spanmetrics connector) instead of emitted by the tool? | Alpha; default unit `ms` (gate to `s` pending) so units differ from semconv `s`; default cumulative; cardinality limit default 0 (unlimited); fixes derived-metric work for CLIs | [spanmetrics](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector) | no | high |
| cardinality-budget | What is a per-metric cardinality budget and which attributes (run id, commit, path, user) must never be metric labels? | Spanmetrics overflow label `otel.metric.overflow`; unlimited by default. Run/commit ids belong on spans, not metrics | [spanmetrics](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector) | partial | high |
| units-ucum | Which units and unit-suffix conventions (`s`, `By`, `{run}`, `1`) must queries and dashboards assume? | semconv uses UCUM; spanmetrics default `ms` breaks join with `s` histograms; byte/second mixups silently scale charts 1000x | [CI/CD metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/) | no | medium |
| span-sql-recipes | Which SQL recipes (critical path by self-join, icicle from spans, duration regression between two commits, run vs baseline) work over a span table? | The owner asked for ready queries; the DuckDB `otlp` columns follow the ClickHouse exporter schema, so recipes are portable to ClickHouse | [DuckDB otlp ext](https://duckdb.org/community_extensions/extensions/otlp) | no | high |
| change-detection | Which statistical method (median + MAD, bootstrap, CUSUM, Mann-Whitney) detects CI duration and flake-rate shifts without false alarms? | Durations are skewed and bimodal (cache hit/miss); no corpus source fetched yet | UNVERIFIED | no | medium |
| flake-rerun-definition | How are flake rate and rerun rate defined from `run_attempt` and job conclusions without double counting? | Jobs API exposes `run_attempt`, `filter=latest|all`; wrong filter hides retries | [workflow jobs API](https://docs.github.com/en/rest/actions/workflow-jobs) | no | medium |
| opt-in-cohort-bias | How biased is opt-in usage data (survivorship, power-user skew) and what can be claimed from it? | Retention and version-adoption curves from opt-in subset overstate engagement | UNVERIFIED | no | high |
| ci-vs-human-split | How do you separate CI from human invocations (env `CI`, runner attrs, TTY) in usage data? | Without it, command frequency is dominated by pipelines | UNVERIFIED | partial | high |
| clock-and-timezone | Which clock/time-zone rules apply (UTC only, start-vs-observation timestamp, skew between runners)? | File exporter rotates in UTC by default (`localtime` false); delta streams depend on exact start times; cross-machine skew breaks span ordering | [file exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/fileexporter) | no | medium |

## Surprises

- The Collector file exporter writes one OTLP JSON object per batch, not per record, and has no Parquet; DuckDB must unnest ([source](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/fileexporter)).
- Only 2 of 10 HTTP semconv metrics are Stable; all `cicd.*` metrics are Release Candidate, and `vcs.change.time_to_*` are Development ([HTTP](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/), [cicd](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/)).
- Semconv has no queue-time, flake, rerun, cache-hit or cost metric for CI; the owner's CI menu is mostly custom.
- GenAI semconv moved to its own repository; any rule citing the old URL is already stale ([notice](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-metrics/)).
- DORA now has five metrics; MTTR was renamed Failed Deployment Recovery Time ([DORA](https://dora.dev/guides/dora-metrics/)).
- Spanmetrics default unit is `ms`, contradicting semconv `s`; cardinality limit defaults to unlimited ([spanmetrics](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)).
- `grafana/otel-lgtm` self-describes as not production-ready even with a volume ([docker-otel-lgtm](https://github.com/grafana/docker-otel-lgtm)).
- Grafana itself recommends the Foundation SDK over grafonnet, and Grizzly is gone ([as-code](https://grafana.com/docs/grafana/latest/as-code/)).
- The SRE workbook advises against `for:` clauses on burn-rate alerts, which many mixins still use ([workbook](https://sre.google/workbook/alerting-on-slos/)).
- Counter reset and overlap handling is still Development in the metrics data model, though temporality is Stable.

## Sources

| URL | what | date/era |
|---|---|---|
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ | cicd + vcs metrics | RC, 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | cicd spans | RC, 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/http/http-metrics/ | HTTP metrics | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/system/process-metrics/ | process metrics | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-metrics/ | moved notice | 2026-12 |
| https://github.com/open-telemetry/semantic-conventions-genai | gen-ai repo landing | 2026-12 |
| https://opentelemetry.io/docs/specs/otel/metrics/data-model/ | metrics data model | 2026-12 |
| https://opentelemetry.io/docs/specs/otel/trace/tracestate-probability-sampling/ | sampling thresholds | Development, 2026-12 |
| https://sre.google/workbook/alerting-on-slos/ | burn-rate alerting | evergreen |
| https://dora.dev/guides/dora-metrics/ | DORA guide | updated 2026-01-05 |
| https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/ | dashboard practices | 2026-12 |
| https://grafana.com/docs/grafana/latest/as-code/ | dashboards as code | 2026-12 |
| https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/ | JSON schemas | 2026-12 |
| https://perses.dev/perses/docs/dac/getting-started/ | Perses DaC | percli 0.54 era |
| https://github.com/grafana/docker-otel-lgtm | LGTM image | v0.29.0 era |
| https://clickhouse.com/docs/use-cases/observability/clickstack/overview | ClickStack | 2026-12 |
| https://docs.github.com/en/rest/actions/workflow-jobs | jobs API | API version 2026-03-10 |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector | spanmetrics | alpha |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/fileexporter | file exporter | alpha |
| https://duckdb.org/community_extensions/extensions/otlp | DuckDB otlp ext | DuckDB 1.5.x-2.0.x |
| https://duckdb.org/docs/2.0/data/json/overview.html | DuckDB JSON | 2.0 docs |
| https://docs.rs/crate/otlp2parquet/0.8.2 | OTLP to Parquet | 0.8.2 |
| https://github.com/slok/sloth | Sloth | 2026-12 |
| https://github.com/OpenSLO/OpenSLO | OpenSLO | 2026-12 |
| https://bazel.build/configure/build-performance-metrics | Bazel metrics | Bazel 5.2-9.x |
