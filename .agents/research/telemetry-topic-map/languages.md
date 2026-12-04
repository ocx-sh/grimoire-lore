---
title: Telemetry landscape per language and build tool (scout)
corpus: per-language OTel SDK/facade/propagation/env-var landscape; shell and PowerShell; build-tool event surfaces
agent: landscape scout (languages)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 82
---

All version, stability and env-var facts below were fetched on 2026-12-04 and are era-specific ("as of 2026-12"). Claims marked **[unverified]** are general knowledge that no fetched page confirmed; each is turned into a candidate question rather than asserted. Status-page values come from the [OTel status page](https://opentelemetry.io/status/).

## What was surveyed

See "## Sources" (82 URLs). Core: OTel status page, SDK env-var spec, spec compliance matrix, env-carrier spec, W3C Trace Context L2, per-language docs/READMEs/CHANGELOGs, crates.io/PyPI/npm/Go proxy/Maven Central metadata, build-tool manuals, otel-cli, opentelemetry-bash (Thoth), potel.

## Cross-language facts (apply to every section)

- **Stability, as of 2026-12** ([status](https://opentelemetry.io/status/)): Traces/Metrics/Logs/Profiles — C++ S/S/S/-; .NET S/S/S/-; Go S/S/S/-; Java S/S/S/Development; JS S/S/Development/-; Kotlin Dev/Dev/Dev/-; Python S/S/Development/-; Rust **Beta**/S/S/-; Swift S/Development/Development/-. Profiles signal spec is [Alpha](https://opentelemetry.io/docs/specs/otel/profiles/); only Java lists it (Development; SDK `opentelemetry-sdk-profiles` is `1.68.0-alpha`, [Java README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/README.md)).
- **Spec defaults** ([env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/), [trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/)): `OTEL_BSP_SCHEDULE_DELAY` 5000 ms, `OTEL_BSP_EXPORT_TIMEOUT` 30000 ms, queue 2048, batch 512; `OTEL_BLRP_SCHEDULE_DELAY` 1000 ms; `OTEL_METRIC_EXPORT_INTERVAL` 60000 ms; `OTEL_TRACES_SAMPLER` default `parentbased_always_on`; `OTEL_PROPAGATORS` default `tracecontext,baggage`; `OTEL_SERVICE_NAME` beats `service.name` in `OTEL_RESOURCE_ATTRIBUTES`. Implication for short-lived CLIs: a 5 s batch delay is longer than most CLI runs, so only `Shutdown`/`ForceFlush` at exit gets data out; both are bounded by a timeout, and `Shutdown` "should be called only once".
- **Declarative config trap:** if `OTEL_CONFIG_FILE` is set, all other SDK env vars are ignored except those substituted into the file ([env spec](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)); Python docs say the same ([python env](https://opentelemetry-python.readthedocs.io/en/latest/sdk/environment_variables.html)). Java still uses the experimental property `otel.experimental.config.file` and requires `opentelemetry-sdk-extension-incubator:1.68.0-alpha` ([java config](https://opentelemetry.io/docs/languages/java/configuration/)).
- **Env-var gaps vs spec** ([compliance matrix](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/spec-compliance-matrix.md), page text may lag releases): `OTEL_SDK_DISABLED` unsupported in Go, JS, Rust, Swift; `OTEL_PROPAGATORS` unsupported in Go, Rust, C++, .NET, Swift; `OTEL_TRACES_SAMPLER` unsupported in C++; Swift supports none of the listed OTEL_* vars; Declarative config `Parse/Create`: supported Go, Java, C++, PHP; .NET unsupported; Python/Rust/Swift unknown (blank). Kotlin 0.11.0 notes "honoring `OTEL_SDK_DISABLED`" as a fix ([release](https://api.github.com/repos/open-telemetry/opentelemetry-kotlin/releases/latest)).
- **Env-var context carrier** ([spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md), status Stable): carrier is format-agnostic, normalises names to `^[A-Z_][A-Z0-9_]*$`, does NOT itself define `TRACEPARENT`/`TRACESTATE`/`BAGGAGE` names or size limits; SDKs MUST NOT spawn children for propagation (caller copies the env, injects, spawns); treat vars as startup input; security note: env is visible to the process tree. Open follow-up [spec#5398](https://github.com/open-telemetry/opentelemetry-specification/issues?q=is%3Aissue+environment+carrier+TRACEPARENT): "define automatic extraction, configuration, and parent vs. link behavior" (opened 2026-10-30) — i.e. whether an SDK auto-reads `TRACEPARENT` is NOT settled.
- **Id formats** ([W3C TC L2](https://www.w3.org/TR/trace-context-2/)): `00-<32hex>-<16hex>-<2hex>`, lowercase, all-zero ids invalid, version `ff` forbidden, random flag `0x02` means rightmost 7 bytes random; spec still a Candidate Recommendation Draft dated 2024-03-28. OTel trace SDK: root spans SHOULD get random trace ids and set the flag; samplers presume randomness unless `rv` in tracestate ([trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/)).

## Language matrix

### Rust
- **Packages (as of 2026-12):** `opentelemetry` 0.33.1 (crates.io, updated 2026-10-09, [crates.io](https://crates.io/api/v1/crates/opentelemetry)); `opentelemetry-sdk`, `-otlp`, `-stdout`, `-otlp-file`, `-http`, `-appender-tracing`, `-appender-log`, `-prometheus`, `-semantic-conventions`; MSRV 1.75 ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/README.md)). Still 0.x, so every minor can break (0.33.0 changed `SpanProcessor::on_end` to take `FinishedSpan`; [SDK changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-sdk/CHANGELOG.md)).
- **Stability:** Traces API/SDK/OTLP **Beta**; Metrics API/SDK/OTLP Stable; Logs API/SDK/OTLP/appender-tracing Stable; Prometheus exporter Beta; Profiles not listed ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/README.md)). Logs API is "a bridge API for writing log appenders, not a logging API end users call".
- **Facade + bridge:** README recommends `tracing` as the logging API for new projects; `opentelemetry-appender-tracing` bridges events to OTel logs. `tracing-opentelemetry` 0.34.0 provides `OpenTelemetryLayer`, `MetricsLayer`, `OpenTelemetrySpanExt::set_parent` (fallible, `SetParentError`) and special fields `otel.name/kind/status_code/status_description`; it does NOT export logs, and its docs caveat that metrics are "not yet fully stable" and `get_otel_context` can deadlock if `ExtensionsMut` is held ([docs.rs](https://docs.rs/tracing-opentelemetry/latest/tracing_opentelemetry/)). No version compatibility matrix on that page (links point at opentelemetry 0.33.0).
- **Zero-code:** none found in fetched sources **[unverified: none exists]**.
- **Context in-process:** `opentelemetry::Context` plus `tracing` span extensions; loss across `tokio::spawn` and threads is **[unverified]** — not stated on the fetched pages (candidate).
- **Init/shutdown:** exact provider API names not on fetched pages; SDK 0.33.0 fixed a race where an item enqueued just before `force_flush()`/`shutdown()` was dropped; `shutdown_with_timeout` timeout once "silently ignored" ([#3589](https://github.com/open-telemetry/opentelemetry-rust/issues?q=is%3Aissue+shutdown+OR+flush+OR+tokio+OR+runtime+label%3Abug)); open: [#3601](https://github.com/open-telemetry/opentelemetry-rust/issues?q=is%3Aissue+shutdown+OR+flush+OR+tokio+OR+runtime+label%3Abug) `PeriodicReader` worker captures the wrong tokio runtime at provider build (deadlock/panic), [#3897](https://github.com/open-telemetry/opentelemetry-rust/issues?q=is%3Aissue+shutdown+OR+flush+OR+tokio+OR+runtime+label%3Abug) async-runtime `PeriodicReader` first export after 2x interval.
- **Env vars:** matrix says `OTEL_SDK_DISABLED` and `OTEL_PROPAGATORS` unsupported; `OTEL_BSP_*`, `OTEL_EXPORTER_OTLP_*`, sampler supported. `OTEL_*` name/default constants for batch processors became public in 0.33.0. OTLP feature flags and runtime requirements are not documented in the crate README (points to docs.rs) — candidate.
- **Recurring mistakes (tracker evidence):** (1) not calling shutdown/flush before exit, plus racy flush (#3453); (2) building the metrics `PeriodicReader` on the wrong/absent tokio runtime (#3601); (3) timeouts ignored on shutdown (#3589); (4) export errors discarded at shutdown (#3793); (5) panicking observable callbacks permanently disabling metrics collection (#3640).

### Python
- **Packages:** `opentelemetry-sdk` 1.45.3 (PyPI; changelog dates it 2026-12-01), `requires_python >=3.10` ([PyPI](https://pypi.org/pypi/opentelemetry-sdk/json), [changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md)).
- **Stability:** Traces Stable, Metrics Stable, Logs **Development** ([python docs](https://opentelemetry.io/docs/languages/python/)).
- **Facade + bridge:** stdlib `logging` via `LoggingHandler(level=..., logger_provider=...)` attached to the root logger; "logs API and SDK currently under development"; console log exporter renamed `ConsoleLogRecordExporter` from 1.39.0 ([instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/)). Traces/metrics use the OTel API directly.
- **Zero-code:** `opentelemetry-distro` + `opentelemetry-exporter-otlp`, `opentelemetry-bootstrap -a install`, then `opentelemetry-instrument python app.py` (flags `--traces_exporter`, `--service_name`, ...); `uv` can break bootstrap ([zero-code](https://opentelemetry.io/docs/zero-code/python/)).
- **Context in-process:** `contextvars` **[unverified on fetched pages]**; page notes `start_span` does not set the current span.
- **Init/shutdown:** `TracerProvider` + `BatchSpanProcessor` + `trace.set_tracer_provider`; `MeterProvider(metric_readers=[PeriodicExportingMetricReader])` + `metrics.set_meter_provider`; `LoggerProvider` + `BatchLogRecordProcessor` + `set_logger_provider` ([instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/)). Shutdown/flush NOT covered on that page (candidate).
- **Fork:** `BatchSpanProcessor` is not fork-safe (child may inherit a held lock and deadlock); fix = create provider/exporter/processor inside `post_fork` (gunicorn) or `@postfork` (uWSGI) ([fork example](https://opentelemetry-python.readthedocs.io/en/latest/examples/fork-process-model/README.html)); page is silent on `PeriodicExportingMetricReader`.
- **Env vars:** documented set incl. `OTEL_SDK_DISABLED`, `OTEL_CONFIG_FILE` (bypasses all spec and `OTEL_PYTHON_*` vars), `OTEL_BSP_*`; `OTEL_BLRP_EXPORT_TIMEOUT` "currently does nothing" (issue 4555); OTLP default endpoint `http://localhost:4317`, timeout `10` **seconds** (spec elsewhere says ms); `OTEL_PYTHON_*_CONFIGURATOR` and `OTEL_EXPERIMENTAL_RESOURCE_DETECTORS` experimental ([python env](https://opentelemetry-python.readthedocs.io/en/latest/sdk/environment_variables.html)). 1.45.2 (2026-10-29) added a default metric cardinality limit of 2000 with `otel.metric.overflow`, and capped inbound `traceparent` at 512 chars; 1.45.1 restored `requests` as default HTTP transport so `HTTPS_PROXY` works again ([changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md)).
- **Mistakes:** pre-fork provider init (gunicorn/uWSGI); trusting `OTEL_BLRP_EXPORT_TIMEOUT`; no provider flush at exit; forgetting to attach `LoggingHandler`; bootstrap under `uv`.

### TypeScript / JavaScript (Node, Deno, Bun, browser)
- **Packages:** `@opentelemetry/sdk-node` 0.302.0 depending on stable `@opentelemetry/sdk-trace`/`-metrics`/`-logs`/`core` 3.1.2 ([npm](https://registry.npmjs.org/@opentelemetry/sdk-node/latest)). Experimental line (0.30x) and stable line (3.x) version separately; the README's version-compat table lists only up to 2.0.x/0.200.x, so it is stale ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/README.md)). Node 22/24/26 supported (Active/Maintenance LTS only); browser target ES2022; browser instrumentation "experimental and mostly unspecified".
- **Stability:** status page: Traces/Metrics Stable, **Logs Development** ([JS docs](https://opentelemetry.io/docs/languages/js/)); repo README lists Logs API and SDK **Stable** — the sources disagree.
- **Facade:** OTel API directly; log bridges exist for winston/pino etc. **[unverified]**.
- **Zero-code:** `node --require @opentelemetry/auto-instrumentations-node/register app.js` or `NODE_OPTIONS`; `OTEL_NODE_RESOURCE_DETECTORS`; SDK's own logs always go to console ([zero-code JS](https://opentelemetry.io/docs/zero-code/js/)). ESM loader guidance lives in a repo doc, not the zero-code page. Deno/Bun: not mentioned on any fetched page (candidate).
- **Context:** Node uses a registered context manager (`@opentelemetry/context-async-hooks`, `AsyncLocalStorage`-family); without one `context.active()` is always `ROOT_CONTEXT`; browser relies on zone.js or `StackContextManager` ([context](https://opentelemetry.io/docs/languages/js/context/), [instrumentation](https://opentelemetry.io/docs/languages/js/instrumentation/)).
- **Init/shutdown:** `new NodeSDK({resource, traceExporter, metricReader})`, `sdk.start()`; "Before any other module ... is loaded, you must initialize the SDK" (`--import ./instrumentation.ts`, Node 20+ for TS); a span "must be closed" via `span.end()`. `sdk.shutdown()` and SIGTERM handling NOT on the fetched pages (candidate). Exporter packages: `exporter-trace-otlp-{http,proto,grpc}` (default HTTP endpoint `http://localhost:4318/v1/traces`).
- **Env vars:** matrix: `OTEL_SDK_DISABLED` unsupported, `OTEL_EXPORTER_OTLP_*` unknown(?), declarative config Parse supported.
- **Mistakes:** SDK initialised after imports (no-op tracers); no context manager registered; forgetting `span.end()`; ESM vs CJS preload mismatch; no flush in short-lived scripts.

### Go
- **Packages:** `go.opentelemetry.io/otel` v1.48.0 (2026-12-03, [proxy](https://proxy.golang.org/go.opentelemetry.io/otel/@latest)); Go 1.27 and 1.26 supported ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-go/main/README.md)).
- **Stability:** Traces/Metrics/Logs Stable ([go docs](https://opentelemetry.io/docs/languages/go/)). The Logs API+SDK went stable only in v1.47.0 (2026-10-02); `log/global` deprecated in favour of `GetLoggerProvider`/`SetLoggerProvider`; OpenTracing and OpenCensus bridges deprecated, v1.48.0 final ([changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-go/main/CHANGELOG.md)).
- **Facade + bridge:** `log/slog` bridged to the Log SDK (otelslog in contrib; the fetched pages mention log bridges generically, not otelslog by path — candidate). 
- **Zero-code:** eBPF (OBI) and compile-time instrumentation (otelc); do NOT set a global TracerProvider when using OBI ([zero-code Go](https://opentelemetry.io/docs/zero-code/go/), [instrumentation](https://opentelemetry.io/docs/languages/go/instrumentation/)).
- **Context:** `context.Context` carries the span; `StartSpan` returns a new ctx; cross-process needs `otel.SetTextMapPropagator`; goroutine loss points not documented (candidate).
- **Init/shutdown:** `sdktrace.NewTracerProvider(WithBatcher(exp), WithResource(r))`, `otel.SetTracerProvider`, `defer tp.Shutdown(ctx)`; v1.48.0: `Shutdown` waits for in-flight `OnStart/OnEnd/ForceFlush`, must not be called from inside a `SpanProcessor` method, returns `ctx.Err()` if ctx ends.
- **Env vars:** matrix: `OTEL_SDK_DISABLED`, `OTEL_PROPAGATORS`, `OTEL_LOG_LEVEL` unsupported. v1.48.0: `http`/`https` scheme in endpoint now overrides `OTEL_EXPORTER_OTLP_INSECURE` (breaking), invalid compression values warn and are ignored, `OTEL_METRIC_EXPORT_MAX_BATCH_SIZE` supported.
- **Mistakes:** no global provider (silent no-op); `os.Exit`/`log.Fatal` skipping deferred `Shutdown`; dropping `ctx` (orphan spans); never ending spans; shutdown with an already-cancelled ctx **[unverified]**.

### Swift
- **Packages:** `opentelemetry-swift` 2.6.0 (2026-10-01), products `OpenTelemetryApi`, `OpenTelemetrySdk`, `OpenTelemetryProtocolExporterHTTP`; Swift tools 6.0 (6.2 on `main`); iOS 13 (15 on main) ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-swift/main/README.md), [release](https://api.github.com/repos/open-telemetry/opentelemetry-swift/releases/latest)).
- **Stability:** status page: Traces Stable, Metrics Development, Logs Development ([swift docs](https://opentelemetry.io/docs/languages/swift/)); repo README says Traces/Metrics/Logs Stable — disagreement. Logs exporter is OTLP only.
- **Facade + bridge:** trait `SwiftObservabilityAPIBridges`: `OTelSwiftLog` (swift-log), `SwiftMetricsShim` (swift-metrics), `OTelSwiftTracing` (swift-distributed-tracing). Other products: URLSession instrumentation, Sessions, Signpost, `Crash` (trait `CrashReporting`).
- **Context:** task-local context behaviour not stated in fetched sources (candidate).
- **Env vars:** matrix: none of the listed OTEL_* supported in Swift.
- **Mistakes:** 2.6.0 fixes: OTLP-HTTP log/metric exporters swallowed upload failures; Sessions processor did not delegate `forceFlush`/`shutdown`; URLSession instrumenting non-http schemes. Expect: missing bridge trait, no env config.

### C# / .NET
- **Packages:** `OpenTelemetry`, `OpenTelemetry.Api`, `OpenTelemetry.Exporter.OpenTelemetryProtocol` (NuGet index returned `1.22.0-rc.1` as the last entry; exact current stable not confirmed) ([NuGet](https://api.nuget.org/v3-flatcontainer/opentelemetry/index.json)). All supported .NET and .NET Framework (not 3.5 SP1).
- **Stability:** Traces/Metrics/Logs Stable ([dotnet docs](https://opentelemetry.io/docs/languages/dotnet/)).
- **Facade + bridge:** tracing = `System.Diagnostics` `ActivitySource`/`Activity`; metrics = `Meter` (`.AddMeter`); logs = `ILogger<T>` via `builder.Logging.AddOpenTelemetry`. Every `ActivitySource` name must be registered with `AddSource` or its activities are not collected; without a `TracerProvider` the API is a no-op ([instrumentation](https://opentelemetry.io/docs/languages/dotnet/instrumentation/)).
- **Zero-code:** profiler-based auto-instrumentation (install script + `instrument.sh`; Windows module needs PowerShell **5.1 Desktop**, PowerShell Core unsupported; .NET Framework >= 4.6.2; ARM64 experimental; log-trace correlation only via `Microsoft.Extensions.Logging`) ([zero-code](https://opentelemetry.io/docs/zero-code/dotnet/)).
- **Init/shutdown:** `AddOpenTelemetry().WithTracing().WithMetrics()`; `Sdk.CreateTracerProviderBuilder()`; "Dispose it explicitly at shutdown to flush" — exact `ForceFlush`/`Shutdown` names not on fetched pages.
- **Env vars:** OTLP default protocol is **gRPC** (localhost:4317), `OTEL_EXPORTER_OTLP_TIMEOUT` in ms, per-signal overrides only with `UseOtlpExporter`, code options beat env; experimental `OTEL_DOTNET_EXPERIMENTAL_OTLP_RETRY=in_memory|disk` — disk retry writes headers and credentials to disk ([OTLP exporter README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md)). Matrix: `OTEL_PROPAGATORS` unsupported, declarative config unsupported.
- **Mistakes:** missing `AddSource`/`AddMeter` (silent nothing); not disposing providers in console apps; mixing `HttpClientFactory` settings (redirects/cookies); relying on export success counters (processed counts record handoff not delivery) ([SDK README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry/README.md)).

### Java
- **Packages:** `opentelemetry-api` 1.68.0 (Maven Central, 2026-11-06, [metadata](https://repo1.maven.org/maven2/io/opentelemetry/opentelemetry-api/maven-metadata.xml)); BOM `opentelemetry-bom` + `opentelemetry-bom-alpha`; Java 8+ (JDK sender Java 11+; Android needs desugaring) ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/README.md)).
- **Stability:** Traces/Metrics/Logs Stable; Profiles Development/alpha.
- **Facade:** logging appenders for Log4j/Logback; Logger API is for bridging only, not replacing SLF4J; Micrometer shims both directions; agent, Spring Boot starter, library, native and manual instrumentation tiers ([instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/)).
- **Zero-code:** `-javaagent` ([agent](https://opentelemetry.io/docs/zero-code/java/agent/)).
- **Context:** ThreadLocal wrapping / `Context.taskWrapping` and Kotlin coroutine element: NOT on fetched pages (candidate).
- **Init/shutdown:** autoconfigure registers JVM shutdown hooks; logging inside shutdown hooks may be suppressed (JDK-8161253, java.util.logging) ([config](https://opentelemetry.io/docs/languages/java/configuration/)). System properties override env vars (`otel.sdk.disabled` -> `OTEL_SDK_DISABLED`); BSP 5000/30000 ms.
- **Mistakes:** stacking agent plus manual SDK (two providers; use `GlobalOpenTelemetry`); unflushed short JVMs (hook logging suppressed); alpha artifacts mixed with BOM stable; declarative config silently disabling env vars.

### Kotlin (JVM, Android, Multiplatform)
- **Packages:** `opentelemetry-kotlin` v0.11.0 (2026-11-27), targets spec 1.62.0, many breaking changes (`ContextFactory` removed, `Baggage.set()` -> `put()`, config DSL reworked) ([release](https://api.github.com/repos/open-telemetry/opentelemetry-kotlin/releases/latest)).
- **Stability:** Development for all signals ([kotlin docs](https://opentelemetry.io/docs/languages/kotlin/)). Targets: JVM and Android (API 21+) tier 1, production; iOS, tvOS, JS, Linux tier 2, not production ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-kotlin/main/README.md)).
- **Practical path:** the status says KMP lib is dev; whether production JVM/Android code should use `opentelemetry-java` instead is **not answered** by fetched sources (candidate). Coroutine context element: not stated.
- **Init/shutdown:** 0.11.0 adds concurrent flush and shutdown with timeouts; `forceFlush()` now waits for export.

### C++
- **Packages:** `opentelemetry-cpp` v1.30.0 (2026-10-22) ([release](https://api.github.com/repos/open-telemetry/opentelemetry-cpp/releases/latest)); C++14/17/20/23; CMake and Bazel (BCR `opentelemetry-cpp`) ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/main/README.md)).
- **Stability:** Traces/Metrics/Logs Stable.
- **Build options:** `OTELCPP_WITH_OTLP_GRPC`, `OTELCPP_WITH_OTLP_HTTP`, `BUILD_SHARED_LIBS` (Windows DLL in preview), `CMAKE_POSITION_INDEPENDENT_CODE` needed for shared use (default is not `-fpic`); OTLP needs Protobuf 3.22+/gRPC/Abseil; build as separate packages ([INSTALL](https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/main/INSTALL.md)). `WITH_ABI_VERSION_*`, `WITH_STL` are NOT on that page (candidate). 1.30.0 removed `WITH_OTLP_RETRY_PREVIEW`, `WITH_OTLP_GRPC_SSL_MTLS_PREVIEW`, `opentelemetry::plugin`; removed `noexcept` from provider constructors; header-only fixes (Baggage, NoopSpan) need recompiling against 1.30 API headers, else old instrumentation linked to new SDK stays broken.
- **Env vars:** matrix: `OTEL_PROPAGATORS` and `OTEL_TRACES_SAMPLER` unsupported; `OTEL_SDK_DISABLED` supported; declarative config supported.
- **Mistakes:** header/SDK version skew; static vs shared with mixed ABI; protobuf/abseil version conflicts; unlimited batch shutdown timeout behaviour (#4686).

### POSIX shell / Bash
- **No official OTel SDK**; status page has no shell row ([status](https://opentelemetry.io/status/)).
- **otel-cli** ([README](https://raw.githubusercontent.com/equinix-labs/otel-cli/main/README.md)): `exec`, `span`, `span background|event|end`, `status`, `server`; auto-reads `TRACEPARENT`; `--tp-ignore-env`, `--tp-required`, `--tp-print`; `{{traceparent}}` placeholder; without an endpoint it runs in non-recording mode; recommends a local collector so connection cost does not slow the script; badge "experimental"; **latest release v0.4.5 on 2024-04-01** ([release](https://api.github.com/repos/equinix-labs/otel-cli/releases/latest)) and releases "not yet automated".
- **opentelemetry-bash / Thoth** ([README](https://raw.githubusercontent.com/plengauer/opentelemetry-bash/main/README.md)): POSIX shells (sh, ash, dash, bash, busybox); NOT macOS; auto-instruments commands, `otel_observe` for functions; reads `TRACEPARENT`/`B3` once at start and rewrites `TRACEPARENT` on each span activation; `TRACESTATE` passthrough, `BAGGAGE` not modified; `OTEL_PROPAGATORS=none` splits traces; OTLP `http/protobuf` default, `http/json`, `grpc` (x86_64/aarch64 only); restricted mode `set -r` unsupported; fd 7 used internally; GitHub Actions workflow-level (post-hoc via API) and job-level modes; not CNCF-affiliated. Trace-id generation method not documented.
- **Others:** `krzko/opentelemetry-shell` (manual helper functions), `serkan-ozal/otel-bash` (Bash 3.2+, needs otel-cli v1) ([search](https://www.Github.com/krzko/opentelemetry-shell)). Raw curl OTLP/HTTP JSON and pure-shell id generation (`/dev/urandom`, `od`, `openssl rand`) not verified from any fetched page (candidate).
- **Mistakes (inferred from limits):** exporting `TRACEPARENT` once and reusing the same span id for every child; BusyBox/Alpine lacking `od`/`openssl`; blocking on an unreachable collector; hex case and all-zero ids.

### PowerShell
- **potel** (PowerShell Gallery; README shows `New-TracerProviderBuilder`, `Add-TracerSource`, `Add-HttpClientInstrumentation`, `Add-ExporterOtlpTrace`, `Start-Tracer`; PS 7.4+ per search snippet; no documented shutdown/flush) ([potel](https://raw.githubusercontent.com/cdhunt/potel/main/README.md)). `OtelCollector` module sends OTLP/HTTP JSON via `Send-OtelTrace`/`New-OtelTraceId`, works on PS 5.1 ([search](https://github.com/cdhunt/potel)). A module named "PSOpenTelemetry" was not found.
- `OpenTelemetry.DotNet.Auto` Windows module is an installer for .NET profiler instrumentation and needs Windows PowerShell 5.1, not PowerShell 7 ([zero-code dotnet](https://opentelemetry.io/docs/zero-code/dotnet/)).
- **Mistakes:** assuming the .NET auto-instrumentation module works in `pwsh`; `Start-Transcript` is not telemetry **[unverified]**; no flush before the host exits.

## Build tool matrix

### Bazel
- BEP: `--build_event_binary_file` (length-delimited protobuf), `--build_event_json_file`, `--build_event_text_file`, `--bes_backend=grpc[s]://`; events `BuildStarted`, `BuildFinished` (authoritative exit code), `TargetComplete`, `TestResult`, `BuildMetrics`...; DAG via `children`, `last_message` flag; BEP page does not mention an invocation id nor OTel/trace context ([BEP](https://bazel.build/remote/bep)).
- Profile: `--profile=<file>`, `--generate_json_trace_profile` (default on for build-like commands, Chrome trace), `--slim_profile`, `--record_full_profiler_data`, `--profiles_to_retain` 5, `--experimental_profile_include_{target_label,primary_output,target_configuration}`; no `otel` flag found in the first 100k chars of the 670k-char flag reference ([flags](https://bazel.build/reference/command-line-reference), [perf](https://bazel.build/rules/performance)).
- Span mapping: BEP/profile -> one trace per invocation; target/action -> child spans; no native OTel, so a converter or BES sink is needed. Upload retries: `--build_event_upload_max_retries` 4.

### CMake / CTest / Ninja
- CMake: `--profiling-format=google-trace` + `--profiling-output=<path>` (3.18+) profiles *script* execution, not compile; `--trace-format=json-v1` (3.17+) ([cmake](https://cmake.org/cmake/help/latest/manual/cmake.1.html)).
- CTest: `-D Experimental` submits to CDash (`CTEST_SUBMIT_URL`); `--output-junit`; `--show-only=json-v1` lists test metadata, not results; output caps `--test-output-size-{passed,failed}` ([ctest](https://cmake.org/cmake/help/latest/manual/ctest.1.html)).
- Ninja: `.ninja_log`, `.ninja_deps`; manual gives no format/tracing detail; `NINJA_STATUS` `%e` elapsed, `%w/%W` etc. (1.12) ([ninja](https://ninja-build.org/manual.html)). Per-edge timing for spans must be derived from `.ninja_log` (format unverified).

### Gradle
- Build Scan (`--scan`, Develocity plugin via `--develocity-url`, needs plugin 4.4.0+; env `COM_GRADLE_DEVELOCITY_URL`); terms-of-use prompt; offline/air-gapped and OTel not mentioned ([scans](https://docs.gradle.org/current/userguide/build_scans.html)).
- Native hook: `BuildService` + `OperationCompletionListener` (`onFinish(FinishEvent)`/`TaskFinishEvent`), registered through `BuildEventsListenerRegistry.onTaskCompletion`; configuration-cache compatible ([build services](https://docs.gradle.org/current/userguide/build_services.html)).
- Community: plugin `com.atkinsondev.opentelemetry-build` 4.7.0 (OTLP export unconfirmed) ([search](https://plugins.gradle.org/plugin/com.atkinsondev.opentelemetry-build)).

### Maven
- `opentelemetry-maven-extension` (java-contrib): exports only when `OTEL_TRACES_EXPORTER=otlp` (default `none` = NoOp); `service.name` fixed to `maven`; spans per mojo execution (`OTEL_INSTRUMENTATION_MAVEN_MOJO_ENABLED` default true), transfer spans default off; OTLP default `http://localhost:4317`, timeout 10000 ms; no `TRACEPARENT` parent mention; maturity not stated, examples `1.10.0-alpha` ([extension](https://github.com/open-telemetry/opentelemetry-java-contrib/tree/main/maven-extension)). Maven 4 native tracing: not found.

### Nix
- `--log-format raw|internal-json|bar|bar-with-logs` (stability of `internal-json` unstated); setting `json-log-path` writes the same records to a file or Unix socket, concurrent Nix processes must not share a file; `keep-build-log`, `max-build-log-size` ([conf](https://nix.dev/manual/nix/latest/command-ref/conf-file), [nix cmd](https://nix.dev/manual/nix/latest/command-ref/new-cli/nix)). Mapping: activity start/stop -> spans. nix-output-monitor: page not usefully fetched.

### Cargo
- `cargo build --timings` -> `target/cargo-timings/cargo-timing.html` (stable since 1.60); `--timings=json` **removed in 1.94.0-nightly**; unstable `-Zbuild-analysis` writes JSONL logs to `$CARGO_HOME/log/` per session, with `cargo report sessions|timings|rebuilds` (tracking [#15844](https://github.com/rust-lang/cargo/issues/15844)); `-Zsection-timings`, `-Zmem-stats` ([timings](https://doc.rust-lang.org/cargo/reference/timings.html), [unstable](https://doc.rust-lang.org/nightly/cargo/reference/unstable.html)).

### CI semconv (relevant to all build tools)
`cicd.*` spans and metrics are **Release Candidate** (not Stable): `cicd.pipeline.run.duration` Histogram `s`, `cicd.pipeline.run.active` UpDownCounter `{run}`, `cicd.worker.count`, errors counters; attributes `cicd.pipeline.name/run.id/result/task.name/task.run.id/worker.*`. Task-run span requires `cicd.pipeline.task.run.url.full` ([spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/), [metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/), [attributes](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/) -- attribute registry page returned 404 for one URL, list taken from fetch of semconv registry cicd).

## Candidate topics

| slug | topic (question) | why it matters | source URL | already-covered? | priority |
|---|---|---|---|---|---|
| exit-flush-short-lived | How does each SDK guarantee spans/metrics/logs leave the process before a CLI exits, and what happens on panic, `os.Exit`, signals or `process.exit`? | Default batch delay 5 s > CLI lifetime; flush races and ignored timeouts recur | https://opentelemetry.io/docs/specs/otel/trace/sdk/ | partial | high |
| env-carrier-identity | How should a short-lived step receive and emit `TRACEPARENT`/`TRACESTATE`/`BAGGAGE`, given the carrier spec defines no variable names and auto-extraction is unsettled? | Owner's sharpest question; spec#5398 open | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md | no | high |
| parent-vs-link | Should a step become a child of the pipeline trace or a span link when retried, fanned-out or resumed? | #5398 names parent vs link as unresolved; retries duplicate ids | https://github.com/open-telemetry/opentelemetry-specification/issues?q=is%3Aissue+environment+carrier+TRACEPARENT | no | high |
| env-precedence-matrix | In what order do code, env vars, `OTEL_CONFIG_FILE`, per-signal vars and system properties win in each SDK? | Declarative config silences all env vars; Java props beat env; .NET code beats env | https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | no | high |
| env-var-support-gaps | Which `OTEL_*` vars does each SDK silently ignore (SDK_DISABLED, PROPAGATORS, SAMPLER)? | A fleet-wide env contract breaks quietly on Go/Rust/C++/.NET/Swift | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/spec-compliance-matrix.md | no | high |
| rust-trace-beta | What does Rust traces=Beta (0.x, breaking minors) imply for pinning, the `tracing` bridge, and version-matching `tracing-opentelemetry` to `opentelemetry`? | Inverse of expectation; 0.33.0 broke `SpanProcessor` | https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/README.md | partial | high |
| rust-tokio-runtime | How must a Rust CLI build exporters/readers so they do not capture the wrong tokio runtime or hang on shutdown? | #3601, #3589, #3453 | https://github.com/open-telemetry/opentelemetry-rust/issues?q=is%3Aissue+shutdown+OR+flush+OR+tokio+OR+runtime+label%3Abug | no | high |
| python-fork-safety | When must Python providers/readers be created post-fork (gunicorn, multiprocessing, subprocess pools)? | BSP not fork-safe; metrics reader unaddressed | https://opentelemetry-python.readthedocs.io/en/latest/examples/fork-process-model/README.html | no | high |
| fork-exec-inheritance | What survives `fork`/`exec`/`spawn` per language (threads, locks, env, open exporters)? | Child inherits locks; env carrier is the only reliable channel | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md | no | high |
| logs-signal-maturity | Which language log bridges are Stable versus Development, and what to do when the bridge is Development (Python, JS, Swift, Kotlin)? | Status page and repo READMEs disagree for JS and Swift | https://opentelemetry.io/status/ | partial | high |
| dotnet-addsource | How to avoid the silent `AddSource`/`AddMeter` mismatch and a no-op provider in .NET? | Telemetry silently missing | https://opentelemetry.io/docs/languages/dotnet/instrumentation/ | partial | medium |
| node-init-order | How to guarantee SDK init before imports (ESM `--import`, CJS `--require`) and flush on SIGTERM in Node/Deno/Bun? | No-op tracers; Deno/Bun undocumented | https://opentelemetry.io/docs/languages/js/instrumentation/ | no | high |
| java-agent-vs-sdk | When agent, Spring starter, SDK or Micrometer bridge, and how to avoid two providers? | Duplicate/conflicting providers | https://opentelemetry.io/docs/languages/java/instrumentation/ | no | medium |
| kotlin-production-path | Should production Kotlin (JVM/Android) use opentelemetry-java or opentelemetry-kotlin (v0.11, Development)? How does context cross coroutines? | Unanswered by docs; heavy breaking changes | https://api.github.com/repos/open-telemetry/opentelemetry-kotlin/releases/latest | no | medium |
| cpp-abi-linkage | How do ABI version, static/shared linking, header-only fixes and protobuf/abseil versions interact in C++? | 1.30 header fixes need recompile; INSTALL silent on ABI | https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/main/INSTALL.md | no | medium |
| swift-bridges | Which Swift bridge trait (swift-log, metrics, distributed-tracing) is needed, and where does task-local context drop? | Silent no-op if trait omitted | https://raw.githubusercontent.com/open-telemetry/opentelemetry-swift/main/README.md | no | medium |
| shell-tooling-choice | otel-cli (last release 2024-04), Thoth, krzko, or raw OTLP/HTTP JSON: which is maintainable for a shell step? | Stale tool risk; macOS unsupported by Thoth | https://api.github.com/repos/equinix-labs/otel-cli/releases/latest | no | high |
| shell-id-generation | How to generate valid, random, lowercase, non-zero trace/span ids portably (dash, busybox, macOS, Git Bash)? | Invalid ids are dropped by receivers | https://www.w3.org/TR/trace-context-2/ | no | medium |
| ps-options | Which PowerShell path (potel, OtelCollector JSON, .NET ActivitySource in pwsh) works on PS 5.1 vs 7, and how is it flushed? | Fragmented ecosystem; auto-instr module is 5.1-only | https://github.com/cdhunt/potel | no | medium |
| id-random-flag | How should custom/shell id generators set the W3C random flag, and does a non-random id break tail/consistent sampling? | Sampling presumes randomness unless `rv` | https://opentelemetry.io/docs/specs/otel/trace/sdk/ | no | medium |
| sampling-consistency | How do ParentBased defaults, `traceidratio` and env-carried sampled flag stay consistent across many short processes? | Parent unsampled -> children AlwaysOff by default | https://opentelemetry.io/docs/specs/otel/trace/sdk/ | no | high |
| tracestate-limits | What happens to tracestate/traceparent/baggage size limits (32 members, 512 chars, 8192 bytes) across hops? | Rust enforces 8192/64 on baggage; Python caps 512/8192 | https://www.w3.org/TR/trace-context-2/ | no | low |
| build-tool-mapping | What is the canonical span/metric mapping for each build tool event stream (BEP, Gradle events, Maven mojo, ninja log, nix internal-json, cargo logs)? | No native OTel except Maven ext | https://bazel.build/remote/bep | no | high |
| cargo-unstable-surface | Which Cargo timing/log outputs are safe to depend on (--timings=json removed; build-analysis unstable)? | Moving target | https://doc.rust-lang.org/nightly/cargo/reference/unstable.html | no | medium |
| maven-ext-defaults | How do you enable the Maven OTel extension safely given default exporter `none`, fixed `service.name=maven`, no TRACEPARENT? | Silent NoOp; identity cannot link to CI | https://github.com/open-telemetry/opentelemetry-java-contrib/tree/main/maven-extension | no | medium |
| gradle-develocity-vs-otlp | Build Scan/Develocity versus a BuildService OTLP exporter: data egress, terms, air-gapped? | Scan uploads metadata to a third party by default | https://docs.gradle.org/current/userguide/build_scans.html | no | medium |
| nix-json-log-sink | How to turn `json-log-path` into spans without multi-process write corruption? | Docs: concurrent writes unsupported | https://nix.dev/manual/nix/latest/command-ref/conf-file | no | low |
| cicd-semconv-rc | Which `cicd.*` attributes and metrics are safe to adopt while RC, and how does pipeline run id map to trace id? | Task span has run id but run span requires only result | https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | no | high |
| metric-cardinality | What default cardinality limits do SDKs apply (Python 2000 + `otel.metric.overflow`; Go env removed) and what attribute budgets per use case? | Overflow silently collapses series | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md | no | high |
| otlp-protocol-defaults | Why do .NET (grpc), Python (4317, seconds timeout), JS (4318 HTTP) default differently, and what to pin? | Same env, different defaults | https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md | no | medium |
| exporter-failure-visibility | How does an operator learn export failed (dropped batch, Python BLRP timeout no-op, Swift swallowed failures, .NET processed counters)? | Silent loss | https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry/README.md | no | high |
| offline-retry-persistence | Should CLIs persist failed exports (.NET disk retry) or drop; what leaks into disk files? | Disk retry stores credentials; air-gapped | https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md | no | medium |
| startup-cost | What does SDK init, resource detection and auto-instrumentation cost at startup per language? | Thoth cache warm-up; JVM agent; Node detectors all-on by default | https://opentelemetry.io/docs/zero-code/js/ | no | medium |
| zero-code-vs-manual | When is zero-code (agent, profiler, eBPF, compile-time) acceptable for a CLI or build step, and what do privileges/runtime support block? | .NET profiler 5.1-only; Go OBI forbids global provider | https://opentelemetry.io/docs/zero-code/go/ | no | medium |
| profiles-signal | Is the profiles signal adoptable anywhere in 2026 (Alpha spec, Java alpha only)? | Avoid premature rules | https://opentelemetry.io/docs/specs/otel/profiles/ | no | low |
| sdk-self-diagnostics | How to enable SDK self-logging (`OTEL_LOG_LEVEL`) without corrupting stdout of CLIs, and which SDKs even honour it? | JS logs always to console; matrix: Go/Java/Python lack it | https://opentelemetry.io/docs/zero-code/js/ | partial | medium |
| kotlin-android-ios-support | What support tier applies per KMP target? | Tier-2 targets not production | https://raw.githubusercontent.com/open-telemetry/opentelemetry-kotlin/main/README.md | no | low |
| resource-identity | Which resource attributes (`service.name`, `service.instance.id`, CI ids) should be set by env vs code, given `OTEL_SERVICE_NAME` precedence and Swift not honouring either? | Identity across invocations | https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | no | high |

## Surprises

- Rust **traces are Beta** while Rust metrics and logs are Stable (status page, README); contradicts "traces are the most mature signal".
- JS logs: status page says Development, repo README says Stable; Swift: status page says metrics/logs Development, repo README says all Stable. Docs and repos disagree.
- Go Logs API/SDK only became Stable on 2026-10-02 (v1.47.0), two months ago.
- The env-carrier spec is Stable yet defines no variable names; whether SDKs auto-read `TRACEPARENT` is an open issue (opened 2026-10-30).
- otel-cli, the standard shell answer, last released 2024-04-01 (v0.4.5) and labels itself experimental.
- Declarative config (`OTEL_CONFIG_FILE`) turns off every other OTEL_* env var; Java still uses the experimental name; .NET has no support.
- Spec compliance matrix: Go, Rust, .NET, C++ do not honour `OTEL_PROPAGATORS`; Go, JS, Rust, Swift do not honour `OTEL_SDK_DISABLED`; Swift honours none.
- Cargo's `--timings=json` was removed (1.94.0-nightly); build timing as data now means the unstable `-Zbuild-analysis` JSONL.
- Maven extension defaults to exporter `none` and fixes `service.name` to `maven`; no TRACEPARENT support documented.
- Python OTLP timeout defaults are documented in seconds, spec uses milliseconds; Python `OTEL_BLRP_EXPORT_TIMEOUT` does nothing.
- W3C Trace Context Level 2 (random flag) is still a Candidate Recommendation Draft.
- `cicd.*` semconv is Release Candidate, not Stable.
- Gap in my fetches: exact shutdown/flush method names for Rust, .NET and Node, JS context loss, Go/Python/Swift/Kotlin context-loss points and Deno/Bun were not found on any fetched page; they are candidates, not claims.

## Sources

| URL | what it is | date/era |
|---|---|---|
| https://opentelemetry.io/status/ | per-language signal stability | fetched 2026-12-04 |
| https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | SDK env-var spec | 2026-12 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/spec-compliance-matrix.md | per-language spec compliance | 2026-12 (may lag) |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md | env-var carrier spec (Stable) | 2026-12 |
| https://github.com/open-telemetry/opentelemetry-specification/issues?q=is%3Aissue+environment+carrier+TRACEPARENT | env propagation issues (#5398, #740) | 2026-10 |
| https://opentelemetry.io/docs/specs/otel/trace/sdk/ | trace SDK, batch defaults, sampling | 2026-12 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/trace/api.md | span context / id rules | 2026-12 |
| https://www.w3.org/TR/trace-context-2/ | W3C Trace Context L2 | CRD 2024-03-28 |
| https://opentelemetry.io/docs/specs/otel/profiles/ | profiles spec (Alpha) | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | CI/CD span semconv (RC) | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ | CI/CD + VCS metrics | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/ | cicd attribute registry (404 on fetch) | 2026-12 |
| https://crates.io/api/v1/crates/opentelemetry | Rust crate version | 0.33.1, 2026-10-09 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/README.md | Rust status, crates, MSRV | 2026-12 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-sdk/CHANGELOG.md | Rust SDK changes | 0.33.1 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-otlp/README.md | Rust OTLP exporter | 0.33.1 |
| https://docs.rs/tracing-opentelemetry/latest/tracing_opentelemetry/ | tracing bridge | 0.34.0 |
| https://github.com/open-telemetry/opentelemetry-rust/issues?q=is%3Aissue+shutdown+OR+flush+OR+tokio+OR+runtime+label%3Abug | Rust issue themes | 2026 |
| https://opentelemetry.io/docs/languages/rust/ | Rust docs status | 2026-12 |
| https://pypi.org/pypi/opentelemetry-sdk/json | Python SDK version | 1.45.3 |
| https://opentelemetry.io/docs/languages/python/ | Python docs status | 2026-12 |
| https://opentelemetry.io/docs/languages/python/instrumentation/ | Python init, logging handler | 2026-12 |
| https://opentelemetry-python.readthedocs.io/en/latest/sdk/environment_variables.html | Python env vars | 2026-12 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md | Python changelog | 2026-12-01 |
| https://opentelemetry.io/docs/zero-code/python/ | Python zero-code | 2026-12 |
| https://opentelemetry-python.readthedocs.io/en/latest/examples/fork-process-model/README.html | fork model | 2026-12 |
| https://registry.npmjs.org/@opentelemetry/sdk-node/latest | npm sdk-node | 0.302.0 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/README.md | JS README | 2026-12 |
| https://opentelemetry.io/docs/languages/js/ | JS docs status | 2026-12 |
| https://opentelemetry.io/docs/languages/js/context/ | JS context | 2026-12 |
| https://opentelemetry.io/docs/languages/js/exporters/ | JS exporters | 2026-12 |
| https://opentelemetry.io/docs/languages/js/instrumentation/ | JS NodeSDK | 2026-12 |
| https://opentelemetry.io/docs/zero-code/js/ | Node zero-code | 2026-12 |
| https://proxy.golang.org/go.opentelemetry.io/otel/@latest | Go version | v1.48.0, 2026-12-03 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-go/main/README.md | Go README | 2026-12 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-go/main/CHANGELOG.md | Go changelog | 1.48.0 |
| https://opentelemetry.io/docs/languages/go/ | Go docs | 2026-12 |
| https://opentelemetry.io/docs/languages/go/instrumentation/ | Go init/shutdown | 2026-12 |
| https://opentelemetry.io/docs/zero-code/go/ | Go zero-code | 2026-12 |
| https://api.nuget.org/v3-flatcontainer/opentelemetry/index.json | NuGet versions | 2026-12 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/README.md | .NET README | 2026-12 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry/README.md | .NET SDK README | 2026-12 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md | .NET OTLP | 2026-12 |
| https://opentelemetry.io/docs/languages/dotnet/ | .NET docs | 2026-12 |
| https://opentelemetry.io/docs/languages/dotnet/instrumentation/ | .NET instrumentation | 2026-12 |
| https://opentelemetry.io/docs/zero-code/dotnet/ | .NET zero-code | 2026-12 |
| https://repo1.maven.org/maven2/io/opentelemetry/opentelemetry-api/maven-metadata.xml | Java version | 1.68.0, 2026-11-06 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/README.md | Java README | 2026-12 |
| https://opentelemetry.io/docs/languages/java/ | Java docs | 2026-12 |
| https://opentelemetry.io/docs/languages/java/configuration/ | Java config | 2026-12 |
| https://opentelemetry.io/docs/languages/java/instrumentation/ | Java instrumentation | 2026-12 |
| https://opentelemetry.io/docs/zero-code/java/agent/ | Java agent | 2026-12 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-swift/main/README.md | Swift README | 2.6.0 |
| https://api.github.com/repos/open-telemetry/opentelemetry-swift/releases/latest | Swift release | 2026-10-01 |
| https://opentelemetry.io/docs/languages/swift/ | Swift docs | 2026-12 |
| https://opentelemetry.io/docs/languages/kotlin/ | Kotlin docs | 2026-12 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-kotlin/main/README.md | Kotlin README | 2026-12 |
| https://api.github.com/repos/open-telemetry/opentelemetry-kotlin/releases/latest | Kotlin release | v0.11.0, 2026-11-27 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/main/README.md | C++ README | 2026-12 |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/main/INSTALL.md | C++ build options | 2026-12 |
| https://api.github.com/repos/open-telemetry/opentelemetry-cpp/releases/latest | C++ release | v1.30.0, 2026-10-22 |
| https://opentelemetry.io/docs/languages/cpp/ | C++ docs | 2026-12 |
| https://raw.githubusercontent.com/equinix-labs/otel-cli/main/README.md | otel-cli | 2026-12 |
| https://api.github.com/repos/equinix-labs/otel-cli/releases/latest | otel-cli release | v0.4.5, 2024-04-01 |
| https://raw.githubusercontent.com/plengauer/opentelemetry-bash/main/README.md | Thoth / opentelemetry-bash | SDK 4.2.1 sample |
| https://www.Github.com/krzko/opentelemetry-shell | shell lib (search result) | 2026 |
| https://github.com/cdhunt/potel | PowerShell module | 2026 |
| https://raw.githubusercontent.com/cdhunt/potel/main/README.md | potel README | 2026 |
| https://bazel.build/remote/bep | Bazel BEP | 2026-12 |
| https://bazel.build/rules/performance | Bazel profiling | 2026-12 |
| https://bazel.build/reference/command-line-reference | Bazel flags (first 100k of 670k chars) | 2026-12 |
| https://docs.gradle.org/current/userguide/build_scans.html | Gradle Build Scan | 2026-12 |
| https://docs.gradle.org/current/userguide/build_services.html | Gradle build services | 2026-12 |
| https://plugins.gradle.org/plugin/com.atkinsondev.opentelemetry-build | Gradle community plugin | 4.7.0 |
| https://github.com/open-telemetry/opentelemetry-java-contrib/tree/main/maven-extension | Maven OTel extension | 2026-12 |
| https://doc.rust-lang.org/cargo/reference/timings.html | cargo --timings | 2026-12 |
| https://doc.rust-lang.org/nightly/cargo/reference/unstable.html | cargo unstable (first 100k) | nightly 2026-12 |
| https://cmake.org/cmake/help/latest/manual/cmake.1.html | cmake profiling/trace | 2026-12 |
| https://cmake.org/cmake/help/latest/manual/ctest.1.html | ctest reporting | 2026-12 |
| https://ninja-build.org/manual.html | ninja manual | 2026-12 |
| https://nix.dev/manual/nix/latest/command-ref/conf-file | nix settings | 2026-12 |
| https://nix.dev/manual/nix/latest/command-ref/new-cli/nix | nix --log-format | 2026-12 |
