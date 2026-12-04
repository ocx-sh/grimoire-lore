---
title: Telemetry landscape scout - recent shifts (2024-06 to 2026-12) and the advice they invalidate
corpus: recent shifts (OTel spec/semconv/SDKs/Collector, Prometheus/Grafana stack, CI/build telemetry, vendor SDKs, legal/platform)
agent: scout (shifts)
model: sonnet
date_researched: 2026-12-04
sources_count: 62
---

Caveat on dating: GitHub release pages show day and month, not year. Year 2026 is inferred from version numbers (spec 1.56-1.63 = Apr-Nov, Collector v0.157-v0.166, Prometheus 3.16 dated 2026-11-04) and, where stated, page dates. Items marked (search) came from search results, not a fetched primary page.

## What was surveyed

Fetched (primary): OTel spec releases, semconv releases, status page, env-carrier spec, profiles spec, OTLP proto releases, SDK env-var spec, HTTP and DB semconv, CI/CD semconv, GenAI semconv release, 7 OTel 2026 blog posts, Collector, OBI, otel-arrow, Rust/tracing-opentelemetry/Python/JS/Go/Java/Java-agent/.NET/.NET-auto/C++/Swift/Kotlin release pages, Prometheus release + OTel guide, Grafana what's-new index + v13, Tempo, Loki + OTLP doc, Mimir, Pyroscope, Alloy, Jaeger, DuckDB, ClickHouse, Sentry JS/Rust, PostHog, GitLab CI/CD observability doc, gh-aw OTel reference, CNCF GitHub-Actions tracing post, GitHub CLI telemetry changelog.
Search only (not fetched in full): GitHub Actions native tracing, GitLab epics, Gradle/Develocity, Bazel BEP, Cargo build-analysis, Maven extension, EU Digital Omnibus, GPC state laws, Apple privacy manifest, Go telemetry. Not reached: swift-distributed-tracing repo itself, Grafana Foundation SDK, Prometheus remote-write 2.0 spec page, ClickHouse feature notes (release page had titles only), Sentry/PostHog SDK sources beyond release pages, EU Data Act, Google Play.

## Candidate topics

| slug | topic (question) | why it matters | source URL | covered? | priority |
|---|---|---|---|---|---|
| env-carrier-handoff | How does a child process inherit TRACEPARENT/TRACESTATE/BAGGAGE via env, and who injects it? | Spec carrier went Stable in 1.63; this is the owner's identity question | [spec](https://opentelemetry.io/docs/specs/otel/context/env-carriers/) | no | high |
| env-carrier-normalization | What exactly does a key like `x-b3-traceid` become, and does Windows case-folding break lookups? | Normalization rules differ from older shell-script habits; Python 1.43/1.44 changed getter behaviour | [spec](https://opentelemetry.io/docs/specs/otel/context/env-carriers/), [python](https://github.com/open-telemetry/opentelemetry-python/releases) | no | high |
| ci-run-identity | How do run id, attempt, job id map to trace id and parent span across steps, machines and retries? | Carrier only moves fields; CI semconv has no run-id/attempt attribute on the page read; GitLab resends spans per export and drops superseded retries | [cicd spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/), [GitLab](https://docs.gitlab.com/operations/observability/ci_cd/) | no | high |
| deterministic-ids | Should trace ids be derived by hashing run id (collector-side) or minted by the first step? | githubreceiver hashes run id and check-run id; re-run behaviour is undocumented | [CNCF](https://www.cncf.io/blog/2026/10/21/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file-2/) | no | high |
| collector-vs-in-step | Trace CI from outside (webhook receiver) or inside (step-level SDK/otel-cli), and how do the two join? | Receiver is alpha in contrib; in-step tools need matching ids | [CNCF](https://www.cncf.io/blog/2026/10/21/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file-2/) | no | high |
| cicd-semconv-rc | Which cicd.* and vcs.* attributes are safe to emit while the convention is RC? | RC as of v1.43; GitLab already emits them | [cicd spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/) | no | high |
| short-process-flush | How do you force_flush/shutdown in a CLI that exits in 50 ms, and what is the timeout budget? | Batch exporters lose data on exit; Python 1.44 added `force_flush` on LogRecordExporter, spec added Sampler.Shutdown | [python](https://github.com/open-telemetry/opentelemetry-python/releases), [spec](https://github.com/open-telemetry/opentelemetry-specification/releases) | partial | high |
| startup-cost | What does SDK init + exporter setup cost on cold start, and when is a no-op SDK correct? | `OTEL_SDK_DISABLED` yields a no-op SDK; declarative config adds YAML parse | [env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/) | no | high |
| declarative-config | When do you use OTEL_CONFIG_FILE instead of env vars, and what is ignored when it is set? | Stable now; file wins over all other SDK env vars | [blog](https://opentelemetry.io/blog/2026/stable-declarative-config/), [env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/) | no | high |
| config-lang-gap | Which language SDKs actually implement declarative config today? | Blog: C++, Go, Java, JS, PHP done; .NET, Python in development; Python 1.43-1.45 already ship `configure_sdk()` | [blog](https://opentelemetry.io/blog/2026/stable-declarative-config/), [python](https://github.com/open-telemetry/opentelemetry-python/releases) | no | high |
| env-var-precedence | What wins: OTEL_* env, config file, code, signal-specific vars? | Config file beats all; per-signal vars override general ones; duration units now ms-by-default in C++ | [env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/), [cpp](https://github.com/open-telemetry/opentelemetry-cpp/releases) | no | high |
| semconv-opt-in | How do you migrate with OTEL_SEMCONV_STABILITY_OPT_IN (http, http/dup, database, database/dup) without breaking dashboards? | Old/new attribute names coexist for six months minimum | [http](https://opentelemetry.io/docs/specs/semconv/http/http-spans/), [db](https://opentelemetry.io/docs/specs/semconv/database/database-spans/) | no | high |
| semconv-churn | How do you pin a semconv version when names keep being renamed (rpc.*, messaging.*, system.*)? | v1.39-1.45 renamed rpc.system, rpc.*.duration (ms to s), db.client.connection.max, messaging.system | [semconv](https://github.com/open-telemetry/semantic-conventions/releases) | no | high |
| span-events-exit | Where do exceptions and events go once span events are deprecated? | Span Event API deprecated; Python removed Events API; Rust tracing-otel event naming changed | [blog](https://opentelemetry.io/blog/2026/deprecating-span-events/), [python](https://github.com/open-telemetry/opentelemetry-python/releases) | no | high |
| logs-as-events | How do you emit an event: Logs API with event_name, and is `event_name` stable in OTLP? | Proto 1.5/1.6 added then stabilised `event_name` | [proto](https://github.com/open-telemetry/opentelemetry-proto/releases) | no | medium |
| sdk-status-per-lang | Which signals are stable per language (Rust traces Beta, JS/Python logs Development, Kotlin all Development)? | Wrong assumption = no usable log pipeline | [status](https://opentelemetry.io/status/) | no | high |
| rust-trio | Which crate versions interlock (opentelemetry 0.33, tracing-opentelemetry 0.33, sentry-opentelemetry)? | Lockstep upgrades; sentry-rust 0.49 jumped OTel 0.29 to 0.32 | [rust](https://github.com/open-telemetry/opentelemetry-rust/releases), [tracing-otel](https://github.com/tokio-rs/tracing-opentelemetry/releases), [sentry-rust](https://github.com/getsentry/sentry-rust/releases) | partial (rust set) | high |
| attr-limits-cardinality | What are the default cardinality limit (2000 + `otel.metric.overflow`) and attribute depth/size limits? | Python 1.45.2, Go 1.44, C++ 1.27 all added; silent overflow series | [python](https://github.com/open-telemetry/opentelemetry-python/releases), [go](https://github.com/open-telemetry/opentelemetry-go/releases) | no | high |
| request-size-caps | What are the OTLP max request/response caps (64 MiB, 4 MiB) and traceparent/tracestate length caps? | Security-driven limits can silently drop data | [spec](https://github.com/open-telemetry/opentelemetry-specification/releases), [cpp](https://github.com/open-telemetry/opentelemetry-cpp/releases), [python](https://github.com/open-telemetry/opentelemetry-python/releases) | no | medium |
| security-breaks-semver | Can a stable SDK change defaults in a patch release for security? | New policy says yes (behaviour, defaults), never public API | [blog](https://opentelemetry.io/blog/2026/security-versioning-policy/) | no | medium |
| baggage-trust | What baggage is safe to put on the wire or in env, and who validates it? | C++ fixed a baggage injection advisory; .NET isolates baggage per async context | [cpp](https://github.com/open-telemetry/opentelemetry-cpp/releases), [dotnet](https://github.com/open-telemetry/opentelemetry-dotnet/releases) | no | high |
| url-redaction | Which url.full and db.query.text values must be redacted by default? | Spec mandates credential redaction; JS fixed fetch/XHR leaks | [http](https://opentelemetry.io/docs/specs/semconv/http/http-spans/), [js](https://github.com/open-telemetry/opentelemetry-js/releases) | no | high |
| process-attrs-pii | Does the process resource detector collect command-line args? | Python 1.43 stopped collecting args by default | [python](https://github.com/open-telemetry/opentelemetry-python/releases) | no | high |
| collector-batch-exit | What replaces the Collector batch processor, and when? | exporter `sending_queue` batching; removal planned for v0.177 (2027-05) | [blog](https://opentelemetry.io/blog/2026/collector-batching-migration/) | no | medium |
| collector-churn | How do you pin Collector/contrib versions given frequent API/config breaks? | Rapid v0.1xx breaks; githubreceiver still alpha | [collector](https://github.com/open-telemetry/opentelemetry-collector/releases) | no | medium |
| otel-arrow | Is OTAP/Arrow worth it for batch/CI volumes? | Rust dataflow engine releases weekly with breaking changes; unclear stability | [otel-arrow](https://github.com/open-telemetry/otel-arrow/releases) | no | low |
| obi-zero-code | When is eBPF zero-code (OBI 1.0) enough, and what can't it see? | v1.0 stable contract; Linux only; no custom attributes | [blog](https://opentelemetry.io/blog/2026/obi-v1-release/) | no | medium |
| profiles-readiness | Should profiles be in the rule set now? | Spec Alpha, proto still v1development with breaking changes, no production backend | [blog](https://opentelemetry.io/blog/2026/profiles-alpha/), [proto](https://github.com/open-telemetry/opentelemetry-proto/releases) | no | low |
| prometheus-otlp | How do OTel metrics land in Prometheus 3 (off-by-default receiver, name translation, target_info, delta)? | Name translation default escapes UTF-8; resource attrs not promoted | [guide](https://prometheus.io/docs/guides/opentelemetry/) | no | high |
| delta-vs-cumulative | Which temporality for short-lived processes? | Delta ingest still flagged experimental in Prometheus; flag renamed in 3.17-rc | [prom releases](https://github.com/prometheus/prometheus/releases) | no | high |
| loki-labels | Which resource attributes become Loki index labels vs structured metadata? | 15 label cap; dots become underscores; pod name cardinality | [loki](https://grafana.com/docs/loki/latest/send-data/otel/) | no | medium |
| tempo-extrapolation | Can TraceQL metrics extrapolate from sampling probability? | Tempo 3.1 reads W3C tracestate for it (vParquet4+) | [tempo](https://github.com/grafana/tempo/releases) | no | medium |
| sampling-consistency | How do processes agree on sampling when each is short-lived? | Spec added composable samplers, AlwaysRecord stable, probability in tracestate | [spec](https://github.com/open-telemetry/opentelemetry-specification/releases), [tempo](https://github.com/grafana/tempo/releases) | no | high |
| dashboards-as-code | Which Grafana artefact format: schema v2 (dynamic dashboards GA in 13) + Git Sync? | Old JSON-model advice shifts; Foundation SDK not verified | [grafana 13](https://grafana.com/docs/grafana/latest/whatsnew/whats-new-in-v13-0/) | no | medium |
| build-tool-telemetry | What native or extension build-telemetry exists for Maven/Gradle/Bazel/Cargo? | Maven: contrib extension 1.58.0-alpha; Cargo: only unstable build-analysis; Bazel: BEP, no OTel export; Gradle: Develocity scans (search) | [maven](https://central.sonatype.com/artifact/io.opentelemetry.contrib/opentelemetry-maven-extension), [cargo](https://doc.rust-lang.org/cargo/reference/timings.html) | no | medium |
| usage-telemetry-optout | What opt-out precedence do dev tools use (DO_NOT_TRACK, tool var, config)? | gh CLI went opt-out in 2026: env beats config; extensions ignore it | [GitHub](https://blog.github.com/changelog/2026-04-22-github-cli-opt-out-usage-telemetry/) | partial | high |
| go-style-consent | Is opt-in (Go: off/local/on) still defensible vs opt-out (gh)? | Two opposing industry models, both current | [go](https://go.dev/doc/telemetry) (search) | no | medium |
| eu-device-access | Does ePrivacy 5(3) cover CLI telemetry, and is the Omnibus carve-out law? | Proposed 2025-11-19; Council still working May 2026; no adoption found | [Kennedys](https://www.kennedyslaw.com/en/thought-leadership/article/2026/the-2025-european-commission-eu-digital-omnibus-package-the-e-privacy-directive) (search) | no | medium |
| gpc-us | Must a usage-telemetry endpoint honour GPC? | Several US states treat it as an opt-out; vendor blogs disagree on count | [cookie-script](https://cookie-script.com/privacy-laws/universal-opt-out-mechanisms-in-us-privacy-laws-gpc-requirements-by-state) (search) | no | low |
| app-store-manifests | What must a mobile/desktop SDK declare (privacy manifest, required-reason APIs, signature)? | Rejection at submission; per-binary manifests | [Apple](https://developer.apple.com/support/third-party-SDK-requirements) (search) | no | low |
| vendor-sdk-defaults | Do vendor SDKs turn data collection on by upgrade? | sentry-rust 0.49 enabled logs+metrics by default; PostHog RN 5 changed endpoint | [sentry-rust](https://github.com/getsentry/sentry-rust/releases), [posthog](https://github.com/PostHog/posthog-js/releases) | no | high |
| ai-agent-telemetry | Which GenAI conventions and what opt-in for agent runs? | GenAI conventions moved to own repo; v0.1.0 renamed span types; gh-aw uses `gen_ai_v1` opt-in | [genai](https://github.com/open-telemetry/semantic-conventions-genai/releases), [gh-aw](https://github.github.com/gh-aw/reference/open-telemetry/) | no | medium |
| offline-airgap | How does telemetry degrade offline (disk retry, local JSONL mirrors)? | .NET experimental disk retry; gh-aw writes `otel.jsonl` | [dotnet](https://github.com/open-telemetry/opentelemetry-dotnet/releases), [gh-aw](https://github.github.com/gh-aw/reference/open-telemetry/) | no | medium |
| duration-units | Are timeouts ms or s in env vars? | C++ 1.27 flipped unitless to ms; spec says ms | [cpp](https://github.com/open-telemetry/opentelemetry-cpp/releases) | no | medium |
| duplicate-ids-retry | What happens to ids on retried/re-run jobs? | GitLab: same span ids resent, only latest attempt exported | [GitLab](https://docs.gitlab.com/operations/observability/ci_cd/) | no | high |

## Use X not Y in 2026

| Old advice | Current replacement | Since | Source |
|---|---|---|---|
| Hand-roll TRACEPARENT in shell for child processes | Env-var carrier: copy env, inject via propagator, child extracts at startup (Stable) | spec 1.63 (Nov 2026); RC 1.59, Beta 1.56 | [spec](https://opentelemetry.io/docs/specs/otel/context/env-carriers/), [releases](https://github.com/open-telemetry/opentelemetry-specification/releases) |
| Set many `OTEL_*` env vars per SDK | One YAML file via `OTEL_CONFIG_FILE` (stable data model, schema 1.0.0) | 2026 (C++ 1.26 Mar) | [blog](https://opentelemetry.io/blog/2026/stable-declarative-config/), [cpp](https://github.com/open-telemetry/opentelemetry-cpp/releases) |
| `OTEL_EXPERIMENTAL_CONFIG_FILE` | `OTEL_CONFIG_FILE` | C++ 1.26 (Mar 2026) | [env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/) |
| `Span.RecordException` / `AddEvent` for errors | Log-based events (Logs API, named records) correlated by trace context | deprecation announced 2026; semconv 1.40 (Feb) | [blog](https://opentelemetry.io/blog/2026/deprecating-span-events/), [semconv](https://github.com/open-telemetry/semantic-conventions/releases) |
| Events API / EventLogger | `LogRecord` with `event_name` | Python 1.44 (Jul 2026); proto 1.6 | [python](https://github.com/open-telemetry/opentelemetry-python/releases), [proto](https://github.com/open-telemetry/opentelemetry-proto/releases) |
| Collector `batch` processor | Exporter `sending_queue` batching (or `queue_batch` processor) | warning now; default v0.171 (Feb 2027), removal v0.177 (May 2027) | [blog](https://opentelemetry.io/blog/2026/collector-batching-migration/) |
| `queuebatch` processor name | `queue_batch` (beta for traces/metrics/logs) | Collector v0.162 / v1.71 | [collector](https://github.com/open-telemetry/opentelemetry-collector/releases) |
| `logging` exporter value / Zipkin exporter / `jaeger`,`ottrace` propagators | Deprecated in spec env vars; use OTLP and W3C | current spec | [env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/) |
| OpenTracing / OpenCensus shims | Native OTel API; shim requirements deprecated; Go bridges end at 1.48 | spec 1.56 (Apr) and 1.58 (Jun); Go 1.48 (Dec 2026) | [spec](https://github.com/open-telemetry/opentelemetry-specification/releases), [go](https://github.com/open-telemetry/opentelemetry-go/releases) |
| `http.method`, `http.url` style names | `http.request.method`, `url.full`; migrate with `OTEL_SEMCONV_STABILITY_OPT_IN=http/dup` then `http` | HTTP stable (spec page current) | [http](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) |
| `db.system`, `db.statement` | `db.system.name`, `db.query.text` (sanitize); `database/dup` opt-in | DB conventions stable; Java agent previewing 3.0 DB opt-in 2.32 (Oct) | [db](https://opentelemetry.io/docs/specs/semconv/database/database-spans/), [java-agent](https://github.com/open-telemetry/opentelemetry-java-instrumentation/releases) |
| `rpc.system`, `rpc.client.duration` (ms) | `rpc.system.name`, `rpc.client.call.duration` (seconds); RPC stable | semconv 1.39 (Jan), RPC stable 1.45 (Nov 2026) | [semconv](https://github.com/open-telemetry/semantic-conventions/releases) |
| `messaging.system` | `messaging.system.name` | semconv 1.45 (Nov 2026) | [semconv](https://github.com/open-telemetry/semantic-conventions/releases) |
| `peer.service` | `service.peer.name` | semconv 1.39 (Jan 2026) | [semconv](https://github.com/open-telemetry/semantic-conventions/releases) |
| `error.message` attribute | Deprecated; use `error.type` and exception logs | semconv 1.40 (Feb 2026) | [semconv](https://github.com/open-telemetry/semantic-conventions/releases) |
| `deployment.environment` | `deployment.environment.name` (stable) | semconv 1.41 (Apr 2026) | [semconv](https://github.com/open-telemetry/semantic-conventions/releases) |
| Random `service.instance.id` improvisation | Stable `service.instance.id` | semconv 1.40 (Feb 2026) | [semconv](https://github.com/open-telemetry/semantic-conventions/releases) |
| `gen_ai.*` in the main semconv repo | Separate GenAI repo; renamed span types (`gen_ai.client.inference` etc.) | main repo deprecation 1.42 (Jun); standalone v0.1.0 (Nov 2026) | [semconv](https://github.com/open-telemetry/semantic-conventions/releases), [genai](https://github.com/open-telemetry/semantic-conventions-genai/releases) |
| `tracing-opentelemetry` span `code.*` old names / `otel.status_message` | `code.file.path` etc.; `otel.status_description` | tracing-otel 0.32 (Sep 2026) | [tracing-otel](https://github.com/tokio-rs/tracing-opentelemetry/releases) |
| Python Events API; `requests` assumed default OTLP/HTTP backend | `LogRecord`; check transport (urllib3 default in 1.45.0, `requests` restored 1.45.1) | Python 1.44-1.45 (Jul-Oct 2026) | [python](https://github.com/open-telemetry/opentelemetry-python/releases) |
| Go `log/global` package | Root `otel` package `Logger`/`SetLoggerProvider`; Logs API/SDK stable | Go 1.47 (Oct 2026) | [go](https://github.com/open-telemetry/opentelemetry-go/releases) |
| Go: unbounded metric cardinality | Default cardinality limit 2000 (also Python 1.45.2, `otel.metric.overflow`) | Go 1.44 (May), Python Oct 2026 | [go](https://github.com/open-telemetry/opentelemetry-go/releases), [python](https://github.com/open-telemetry/opentelemetry-python/releases) |
| `WITH_OTLP_*_PREVIEW` flags (C++) | Features GA; flags removed | C++ 1.30 (Oct 2026) | [cpp](https://github.com/open-telemetry/opentelemetry-cpp/releases) |
| Unitless OTLP timeout = seconds (C++) | Milliseconds, per spec | C++ 1.27 (May 2026) | [cpp](https://github.com/open-telemetry/opentelemetry-cpp/releases) |
| Jaeger v1 / Jaeger client libs | Jaeger v2 (OTel Collector based), OTLP in | v2 released Nov 2024 | [jaeger](https://www.jaegertracing.io/docs/latest/) |
| Zipkin in declarative config (C++) | Not supported; use OTLP | C++ 1.25 (Feb 2026) | [cpp](https://github.com/open-telemetry/opentelemetry-cpp/releases) |
| Scrape-only Prometheus | Optional OTLP receiver (`--web.enable-otlp-receiver`), `info()` over `target_info` joins | Prometheus 3.x | [guide](https://prometheus.io/docs/guides/opentelemetry/) |
| `otlp-deltatocumulative` flag | `otlp-native-delta-ingestion` | Prometheus 3.17-rc.0 (Nov 2026) | [prom](https://github.com/prometheus/prometheus/releases) |
| Quote-everything UTF-8 names | Unquoted Unicode/dotted names default-accepted | Prometheus 3.17-rc.0 (Nov 2026; flag-gated in 3.16) | [prom](https://github.com/prometheus/prometheus/releases) |
| Loki OTel exporter / label every resource attr | Native `/otlp` endpoint; promote few attrs, rest structured metadata | Loki 3.0+ | [loki](https://grafana.com/docs/loki/latest/send-data/otel/) |
| Tempo vParquet3, Redis Sentinel | vParquet5 default for new blocks; Redis Cluster | Tempo 3.1 (Sep 2026) | [tempo](https://github.com/grafana/tempo/releases) |
| Grafana classic JSON dashboards, Scenes opt-out | Dynamic dashboards (schema v2) GA default; Git Sync GA | Grafana 13.0 | [grafana](https://grafana.com/docs/grafana/latest/whatsnew/whats-new-in-v13-0/) |
| Promtail/agent-era configs | Alloy (otelcol.* components, tracking Collector v0.16x) | Alloy 1.22 (Nov 2026) | [alloy](https://github.com/grafana/alloy/releases) |
| Instrument by code for common protocols | OBI 1.0 zero-code on Linux/K8s (Config v2 stable) | OBI v1.0.0 (Oct 2026) | [obi](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/releases), [blog](https://opentelemetry.io/blog/2026/obi-v1-release/) |
| Build own CI tracing via workflow `workflow_run` actions | Org-level webhook into `githubreceiver` (alpha) | 2026 | [CNCF](https://www.cncf.io/blog/2026/10/21/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file-2/) |
| GitLab: custom exporters in jobs | `GITLAB_OBSERVABILITY_EXPORT` CI variable (Beta, post-run export) | 2026 | [GitLab](https://docs.gitlab.com/operations/observability/ci_cd/) |
| Usage telemetry is opt-in by default norm | Opt-out with env > config precedence and `DO_NOT_TRACK` (gh CLI); Go stays opt-in | gh 2.91 (Apr 2026) | [GitHub](https://blog.github.com/changelog/2026-04-22-github-cli-opt-out-usage-telemetry/) |
| Sentry Rust `enable_logs`/`enable_metrics`, `sentry_tracing::layer()` | Features on by default; `SpanLayer`/`LogLayer`/`ErrorLayer`/`BreadcrumbLayer` | sentry-rust 0.49.x (Jul-Oct 2026) | [sentry-rust](https://github.com/getsentry/sentry-rust/releases) |
| .NET net8/net9 targets in OTel SDK | net10 / net11 targets (1.21 drops 8 and 9) | .NET SDK 1.21 (Nov 2026) | [dotnet](https://github.com/open-telemetry/opentelemetry-dotnet/releases) |

## Surprises

- Env-var carriers are Stable (spec 1.63, 2026-11-23); the blog still says RC and "not before November 2, 2026", so docs lag the spec ([blog](https://opentelemetry.io/blog/2026/environment-variable-context-propagation/)).
- The CI/CD semconv page read defines `cicd.pipeline.task.run.id` but no run id or run-attempt attribute for the pipeline span; identity across retries is unsolved in the spec ([cicd](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/)).
- GitHub Actions has no native OTel export found; the 2026 route is third-party webhook receiver (alpha). GitLab ships Beta native export, but resends spans and omits superseded retries.
- Rust traces are Beta and the Rust crates have no declarative-config row; JS and Python logs are still Development on the status page.
- Declarative config is stable in spec, but Python and .NET are "in development" per blog, while Python releases already ship it: spec stable does not mean SDK stable.
- Security fixes may change stable SDK defaults in patch releases (policy 2026).
- gh CLI (a primary dev tool) moved to opt-out telemetry in 2026; Go stays opt-in. No single norm.
- Sentry's Rust SDK silently enabled logs and metrics on a minor upgrade.
- GenAI conventions left the main semconv repo; HTTP and DB are stable but still carry Development sub-parts (query-string redaction, `db.query.parameter.*`).
- Profiles: spec Alpha, proto breaking every release; Pyroscope only fixes decoding. Not ready for a rule set.

## Sources

| URL | what | date/era |
|---|---|---|
| https://github.com/open-telemetry/opentelemetry-specification/releases | spec 1.56-1.63 | Apr-Nov 2026 |
| https://github.com/open-telemetry/semantic-conventions/releases | semconv 1.39-1.45 | Jan-Nov 2026 |
| https://opentelemetry.io/status/ | SDK signal status | 2026-12 |
| https://opentelemetry.io/blog/ | blog index | 2026 |
| https://opentelemetry.io/blog/2026/ | 2026 post list | 2026 |
| https://opentelemetry.io/blog/2026/deprecating-span-events/ | span events plan | 2026 |
| https://opentelemetry.io/blog/2026/environment-variable-context-propagation/ | env carrier RC post | 2026 |
| https://opentelemetry.io/blog/2026/stable-declarative-config/ | declarative config stable | 2026 |
| https://opentelemetry.io/blog/2026/profiles-alpha/ | profiles alpha | 2025-11+ |
| https://opentelemetry.io/blog/2026/collector-batching-migration/ | batch processor deprecation | 2026 |
| https://opentelemetry.io/blog/2026/obi-v1-release/ | OBI 1.0 | 2026-10 |
| https://opentelemetry.io/blog/2026/security-versioning-policy/ | security vs stability | 2026 |
| https://github.com/open-telemetry/opentelemetry-collector/releases | Collector 1.x/0.x | Jul-Nov 2026 |
| https://opentelemetry.io/docs/specs/otel/configuration/ | config overview | 2026 |
| https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | env vars | 2026 |
| https://opentelemetry.io/docs/specs/otel/context/env-carriers/ | env carriers spec | Stable 2026-11 |
| https://opentelemetry.io/docs/specs/otel/profiles/ | profiles spec | Alpha |
| https://github.com/open-telemetry/opentelemetry-proto/releases | OTLP proto | v1.3-1.11 |
| https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation/releases | OBI | v1.0.0 Oct 2026 |
| https://github.com/open-telemetry/otel-arrow/releases | OTel Arrow | Nov 2026 |
| https://opentelemetry.io/docs/specs/semconv/http/http-spans/ | HTTP semconv | Stable |
| https://opentelemetry.io/docs/specs/semconv/database/database-spans/ | DB semconv | Stable |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | CI/CD semconv | RC |
| https://github.com/open-telemetry/semantic-conventions-genai/releases | GenAI semconv | v0.1.0 Nov 2026 |
| https://github.com/open-telemetry/opentelemetry-rust/releases | Rust SDK | 0.31-0.33 |
| https://github.com/tokio-rs/tracing-opentelemetry/releases | tracing-opentelemetry | 0.29-0.33 |
| https://github.com/open-telemetry/opentelemetry-python/releases | Python | 1.43-1.45 |
| https://github.com/open-telemetry/opentelemetry-js/releases | JS | 2.12 / 3.1 / exp 0.30x |
| https://github.com/open-telemetry/opentelemetry-go/releases | Go | 1.44-1.48 |
| https://github.com/open-telemetry/opentelemetry-java/releases | Java SDK | 1.63-1.68 |
| https://github.com/open-telemetry/opentelemetry-java-instrumentation/releases | Java agent | 2.31-2.34 |
| https://github.com/open-telemetry/opentelemetry-dotnet/releases | .NET | 1.20-1.22-rc |
| https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/releases | .NET auto | 1.17-1.20 |
| https://github.com/open-telemetry/opentelemetry-cpp/releases | C++ | 1.25-1.30 |
| https://github.com/swift-otel/swift-otel/releases | swift-otel | 1.3-1.6.1 |
| https://github.com/open-telemetry/opentelemetry-kotlin/releases | Kotlin | 0.6-0.11 |
| https://github.com/prometheus/prometheus/releases | Prometheus | 3.13-3.17rc |
| https://prometheus.io/docs/guides/opentelemetry/ | OTLP guide | 3.x |
| https://grafana.com/docs/grafana/latest/whatsnew/ | Grafana index (13.x exists) | 2026 |
| https://grafana.com/docs/grafana/latest/whatsnew/whats-new-in-v13-0/ | Grafana 13 | 2026 |
| https://github.com/grafana/alloy/releases | Alloy | 1.20-1.22 |
| https://github.com/grafana/tempo/releases | Tempo | 3.0-3.1 |
| https://github.com/grafana/loki/releases | Loki | 3.7 / 4.0-rc |
| https://grafana.com/docs/loki/latest/send-data/otel/ | Loki OTLP | current |
| https://github.com/grafana/mimir/releases | Mimir | 3.1-3.2 |
| https://github.com/grafana/pyroscope/releases | Pyroscope | 2.3-2.5 |
| https://github.com/jaegertracing/jaeger/releases | Jaeger v2 | 2.16-2.23 |
| https://www.jaegertracing.io/docs/latest/ | Jaeger docs | 2026 |
| https://github.com/duckdb/duckdb/releases | DuckDB | 1.5.4-2.0.1 |
| https://github.com/ClickHouse/ClickHouse/releases | ClickHouse (titles only) | 26.x |
| https://github.com/getsentry/sentry-javascript/releases | Sentry JS | 11.14-11.23 |
| https://github.com/getsentry/sentry-rust/releases | Sentry Rust | 0.48-0.49 |
| https://github.com/PostHog/posthog-js/releases | PostHog | 2026-12-03 |
| https://www.cncf.io/blog/2026/10/21/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file-2/ | GitHub Actions tracing | 2026-10 |
| https://docs.gitlab.com/operations/observability/ci_cd/ | GitLab CI telemetry | Beta |
| https://github.github.com/gh-aw/reference/open-telemetry/ | gh-aw OTel | 2026 |
| https://blog.github.com/changelog/2026-04-22-github-cli-opt-out-usage-telemetry/ | gh telemetry | 2026-04 |
| https://central.sonatype.com/artifact/io.opentelemetry.contrib/opentelemetry-maven-extension | Maven ext (search) | 1.58.0-alpha |
| https://doc.rust-lang.org/cargo/reference/timings.html | Cargo timings (search) | current |
| https://go.dev/doc/telemetry | Go telemetry (search) | 2026 |
| https://www.kennedyslaw.com/en/thought-leadership/article/2026/the-2025-european-commission-eu-digital-omnibus-package-the-e-privacy-directive | EU omnibus (search) | 2026 |
| https://cookie-script.com/privacy-laws/universal-opt-out-mechanisms-in-us-privacy-laws-gpc-requirements-by-state | GPC states (search) | 2026 |
| https://developer.apple.com/support/third-party-SDK-requirements | Apple SDK rules (search) | 2024+ |
