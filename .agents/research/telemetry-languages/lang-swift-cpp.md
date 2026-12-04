---
title: "Telemetry integration for Swift and C++ (swift-otel, opentelemetry-swift, opentelemetry-cpp)"
topic: telemetry-languages / lang-swift-cpp
agent: telemetry wave-2 deep-dive worker (lang-swift-cpp)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 27
scope: |
  Covers, for Swift and C++: packages and versions with per-signal stability, minimal setup for a short-lived CLI and a service,
  the exit/flush call that delivers (measured), env-var handling, TRACEPARENT extract and inject (measured parent->child),
  log-bridge choice, library-versus-application split, LLM mistakes with greps, analyzer names.
  Does not cover: metrics and logs signal experiments (traces only were run), Windows and Apple-platform runtime behaviour
  (Linux x86-64 containers only), mobile privacy manifests (pointer only), per-language logging discipline (see the language sets).
---

# Telemetry integration for Swift and C++

## Contents

- [Summary](#summary)
- [Findings](#findings)
  - [1. Which package is which (Swift)](#1-which-package-is-which-swift)
  - [2. Versions and per-signal stability, as of 2026-12-04](#2-versions-and-per-signal-stability-as-of-2026-12-04)
  - [3. Experiment setup](#3-experiment-setup)
  - [4. Exit and flush: what delivers (measured)](#4-exit-and-flush-what-delivers-measured)
  - [5. Minimal correct setup: Swift CLI and service](#5-minimal-correct-setup-swift-cli-and-service)
  - [6. Minimal correct setup: C++ CLI and service](#6-minimal-correct-setup-c-cli-and-service)
  - [7. Environment variables: what each SDK honours](#7-environment-variables-what-each-sdk-honours)
  - [8. TRACEPARENT: extract once, inject into a child copy (measured)](#8-traceparent-extract-once-inject-into-a-child-copy-measured)
  - [9. Log bridge, library versus application](#9-log-bridge-library-versus-application)
  - [10. C++ linkage: ABI, header-only API, DSOs, build systems](#10-c-linkage-abi-header-only-api-dsos-build-systems)
  - [11. Fork safety and shutdown order (C++)](#11-fork-safety-and-shutdown-order-c)
  - [12. Platforms (Swift) and privacy manifests](#12-platforms-swift-and-privacy-manifests)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- Swift has two unrelated OTel packages. `swift-otel` 1.6.1 is only an OTLP backend for swift-log, swift-metrics and swift-distributed-tracing; it states it is "not an OTel instrumentation API, or general-purpose OTel SDK". `opentelemetry-swift` 3.0.0 is the OTel API and SDK. Pick one per binary; never bootstrap both.
- For a Swift server or CLI on Linux, default to `swift-otel`: it honours the standard `OTEL_*` variables, and it is the backend the swift-distributed-tracing README lists first.
- `opentelemetry-swift` 3.0.0 reads only `OTEL_RESOURCE_ATTRIBUTES` and `OTEL_EXPORTER_OTLP_HEADERS`. It ignores `OTEL_SDK_DISABLED`, `OTEL_SERVICE_NAME`, the endpoint, protocol, timeout and propagator variables. The scout claim "few or none" is true for it and false for `swift-otel`.
- A `swift-otel` process delivers spans only if the service returned by `OTel.bootstrap` runs and then shuts down gracefully. Measured: `exit(0)` right after 20 spans delivered 0, task cancellation delivered 0, `ServiceGroup.triggerGracefulShutdown()` delivered 20 of 20 in 151 ms with the default 5 s batch delay.
- `swift-otel` lets the environment override code, and its duration variables take integer milliseconds only. `OTEL_EXPORTER_OTLP_TIMEOUT=2s` was ignored with a warning, and the default 10 s applied (measured 10137 ms).
- Against a dead endpoint, a graceful Swift shutdown blocked 10.1 s (measured), the C++ SDK 14 ms. A CLI that must stay fast needs a short `OTEL_EXPORTER_OTLP_TIMEOUT` in milliseconds.
- `swift-otel` writes `info`-level bootstrap lines to stderr on every run (measured, default `diagnosticLogLevel` is `.info`). A CLI with a clean-stderr contract sets `OTEL_LOG_LEVEL` or the diagnostic logger.
- opentelemetry-cpp 1.30.0 (2026-10-22) is Stable for traces, metrics and logs, and ships a header-only `EnvironmentCarrier`. Nothing reads `TRACEPARENT` for you, but extract and inject need about 15 lines. Measured: child span trace id equals the parent's, and `parentSpanId` equals the parent's span id.
- In C++, a normal `return` from `main` or `std::exit(0)` flushed all 20 spans when the provider was held in a global (destructors run `Shutdown`), but `std::_Exit(0)` delivered 0 (measured). Do not rely on static destruction: call `ForceFlush` and `Shutdown` with explicit timeouts in an RAII guard.
- `TracerProvider::Shutdown()` and `ForceFlush()` default to an unbounded timeout (`microseconds::max()`). Always pass one.
- The C++ SDK does not read `OTEL_TRACES_SAMPLER`, `OTEL_TRACES_EXPORTER`, `OTEL_PROPAGATORS` (0 hits in `sdk/src`, `exporters`, `api`), and its default sampler is `AlwaysOn`, not `parentbased_always_on`. A C++ CI step must construct `ParentBasedSamplerFactory` in code to meet `TEL-CI-08`.
- `OTEL_SDK_DISABLED` works in C++ only through `opentelemetry::sdk::trace::Provider::SetTracerProvider`; the API-level `opentelemetry::trace::Provider::SetTracerProvider` bypasses it (source-read; the SDK path measured 0 of 20 delivered).
- C++ unitless timeouts are milliseconds since after 1.26.0 (seconds before). Measured on a black-hole endpoint: `500` gave 513 ms, `2000` gave 2013 ms, `2s` gave 2014 ms, `1` gave 12 ms.
- C++ code beats env: `OtlpHttpExporterOptions` reads env in its constructor, then your assignments overwrite. Swift `swift-otel` is the opposite (env wins).
- `fork()` in a C++ process with an active batch processor loses child spans; building a fresh provider in the child hung for 20 s in our probe (measured). Create the provider after the fork, and never `fork` a traced multi-threaded process then re-init.
- The header-only API singleton symbols are exported with default visibility (`OPENTELEMETRY_API_SINGLETON`). A library built with `-fvisibility=hidden` still shared the application's provider (measured, Linux/GCC); on Windows DLL builds this is not guaranteed.
- Libraries depend on the API only (`opentelemetry-cpp::api`, `OpenTelemetryApi` or swift-distributed-tracing `Tracing`); only the application installs a provider or calls a `bootstrap`. Swift `bootstrap` twice is a fatal error.
- opentelemetry-cpp 1.30.0 requires recompiling consumers to get the baggage and NoopTracer header-only fixes; link-time upgrade of the SDK alone is not enough.

## Findings

### 1. Which package is which (Swift)

| Package | What it is | Maintainer (as read) | Use when |
|---|---|---|---|
| `swift-otel` (`swift-otel/swift-otel`), product `OTel` | "An OpenTelemetry Protocol (OTLP) backend for Swift Log, Swift Metrics, and Swift Distributed Tracing." States: "This package does not provide an OTel instrumentation API, or general-purpose OTel SDK." ([README at 1.6.1](https://github.com/swift-otel/swift-otel/blob/1.6.1/README.md)) | GitHub org `swift-otel` ([repo](https://github.com/swift-otel/swift-otel)); individual maintainers not named on the page | Server-side Swift and Linux CLIs that already log and trace through the swift-server APIs |
| `opentelemetry-swift` (`open-telemetry/opentelemetry-swift`) | The OTel project's Swift API and SDK; products `OpenTelemetryApi`, `OpenTelemetrySdk`, exporters, instrumentation ([README](https://github.com/open-telemetry/opentelemetry-swift/blob/main/README.md)) | OpenTelemetry project | Apple-platform apps; anything that needs the OTel API itself (baggage, URLSession instrumentation) |
| `opentelemetry-swift-core` | Held the API and SDK for 2.x. Release 3.0.0 notes: "Deprecated opentelemetry-swift-core repo, OpenTelemetryAPI and OpenTelemetrySDK are now back in the main repo" ([3.0.0 notes](https://github.com/open-telemetry/opentelemetry-swift/releases/tag/3.0.0)) | OpenTelemetry project | Do not add for 3.0.0 and later |
| `swift-distributed-tracing` (`Tracing`) | Tracing API, `InstrumentationContext`; `swift-service-context` is a thin compatibility layer keeping the name `ServiceContext` ([README](https://github.com/apple/swift-distributed-tracing)) | Apple / swift-server | Libraries (API only) |
| `swift-metrics` | "Libraries should never change the metrics implementation as that is something owned by the application"; bootstrap "only once at the beginning of the program" ([README](https://github.com/apple/swift-metrics)) | Apple / swift-server | Libraries (API only) |
| `swift-log` | "an API package"; adopted by libraries and applications ([README](https://github.com/apple/swift-log)) | Apple / swift-server | Libraries (API only) |
| `swift-service-lifecycle` (`ServiceLifecycle`) | `ServiceGroup`, signal-based graceful shutdown ([README](https://github.com/swift-server/swift-service-lifecycle)) | swift-server | Applications, to run the OTel service |

`opentelemetry-swift` can also bridge the three swift-server APIs, but only behind the package trait `SwiftObservabilityAPIBridges` (products `OTelSwiftLog`, `OTelSwiftTracing`, `SwiftMetricsShim`), and "No trait is enabled by default" ([README, Package traits](https://github.com/open-telemetry/opentelemetry-swift/blob/main/README.md)). `swift-otel` 1.6.1 has traits `OTLPHTTP` and `OTLPGRPC`, both on by default ([Package.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Package.swift)).

### 2. Versions and per-signal stability, as of 2026-12-04

| Component | Version (release date) | Evidence |
|---|---|---|
| opentelemetry-cpp | v1.30.0 (2026-10-22) | [releases](https://github.com/open-telemetry/opentelemetry-cpp/releases/tag/v1.30.0), `gh api repos/open-telemetry/opentelemetry-cpp/releases` |
| opentelemetry-cpp, vcpkg port | 1.30.0 | [vcpkg](https://vcpkg.io/en/package/opentelemetry-cpp) (features `otlp-http`, `otlp-grpc`, `otlp-file`, `prometheus`, `zipkin`, `etw`, `opentracing`) |
| opentelemetry-cpp, Bazel Central Registry | 1.30.0 (deps: grpc 1.84.0, protobuf 36.2, abseil 20260817.0, curl 8.22.0) | [BCR](https://registry.bazel.build/modules/opentelemetry-cpp) |
| opentelemetry-cpp, ConanCenter | 1.26.0, four minors behind | [Conan](https://conan.io/center/recipes/opentelemetry-cpp) (options `with_otlp_http`, `with_otlp_grpc`, `with_abi_v2`, `shared`) |
| swift-otel | 1.6.1 (2026-11-19); 1.6.0 (2026-10-16) | `gh api repos/swift-otel/swift-otel/releases`; [1.6.1 notes](https://github.com/swift-otel/swift-otel/releases/tag/1.6.1) |
| opentelemetry-swift | 3.0.0 (2026-11-27, flagged pre-release); latest non-pre-release 2.6.0 (2026-10-01) | `gh api repos/open-telemetry/opentelemetry-swift/releases` |
| opentelemetry-swift-core | 2.6.0 (2026-09-24), deprecated by 3.0.0 | `gh api repos/open-telemetry/opentelemetry-swift-core/releases` |
| swift-distributed-tracing / swift-metrics / swift-log | 1.7.4 (2026-11-04) / 2.13.1 (2026-11-17) / 1.17.2 (2026-11-17) | `gh api repos/apple/<repo>/releases` |
| swift-service-context / swift-service-lifecycle | 1.5.1 (2026-10-15) / 2.13.0 (2026-10-14) | same |

Per-signal status, fetched from the OTel language pages on 2026-12-04:

| Language | Traces | Metrics | Logs | Source |
|---|---|---|---|---|
| C++ | Stable | Stable | Stable | [opentelemetry.io/docs/languages/cpp](https://opentelemetry.io/docs/languages/cpp/), repo README "Stable across all 3 signals" ([README](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/README.md)) |
| Swift | Stable | Development | Development | [opentelemetry.io/docs/languages/swift](https://opentelemetry.io/docs/languages/swift/) |

The Swift page does not mention `swift-otel`. `swift-otel` claims no OTel signal-stability level; its 1.x version is a SemVer statement about its own API, not a spec maturity level. The `opentelemetry-swift` README says "Tracing and Baggage are considered stable. Logs are considered stable. Metrics is considered stable" ([README, Current status](https://github.com/open-telemetry/opentelemetry-swift/blob/main/README.md), main at `f299ff7`, 2026-12-03), which conflicts with the status page for logs and metrics (scout conflict 9; see Contested).

Toolchains used: `swift:6.2` container, Swift 6.2.4 (`swift --version`), required because `swift-otel` 1.6.1 declares `swift-tools-version:6.2` ([Package.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Package.swift)); `ubuntu:24.04` with GCC and CMake for C++. Release 2.6.0 of `opentelemetry-swift` needs tools 6.0, its `main` needs 6.2 ([README](https://github.com/open-telemetry/opentelemetry-swift/blob/main/README.md)).

### 3. Experiment setup

All experiments ran on 2026-12-04 on Linux x86-64 in containers named `tel-w2-lang-swift-cpp-*` with host networking.

- Collector: `otel/opentelemetry-collector-contrib:0.166.0`, OTLP/HTTP on `127.0.0.1:44201`, gRPC on `127.0.0.1:44202`, file exporter to `scratch/lang-swift-cpp/out/received.jsonl` ([collector.yaml](scratch/lang-swift-cpp/collector.yaml)). A stalling endpoint (accepts, never replies) on `44203` ([blackhole.py](scratch/lang-swift-cpp/blackhole.py)). Ports `44298` had nothing listening.
- A first C++ run counted 0 for most cases because truncating a file the collector holds open leaves NUL padding and `grep` reported "binary file matches". The counts below come from the rerun that strips NULs (`tr -d '\000'`). The miscounted run is kept as `out/cpp-run-attempt1-miscounted.txt` for transparency; its timing and error lines (including the timeout-unit results) agree with the rerun.
- C++ SDK: built from tag `v1.30.0` with `cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_STANDARD=17 -DBUILD_TESTING=OFF -DWITH_OTLP_HTTP=ON -DWITH_OTLP_GRPC=OFF -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DOPENTELEMETRY_INSTALL=ON` ([build-sdk.sh](scratch/lang-swift-cpp/cpp/build-sdk.sh)). `WITH_OTLP_HTTP` is accepted as a legacy alias of `OTELCPP_WITH_OTLP_HTTP` ([cmake/tools.cmake](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/cmake/tools.cmake), `_otelcpp_legacy_option_name_*`). Build output stays in `~/.cache/research-lang/telemetry-tools/lang-swift-cpp/`.
- Swift probe: `swift-otel` exactly 1.6.1, `swift build -c release` in `swift:6.2` (680 s under load; [Package.swift](scratch/lang-swift-cpp/swift/Package.swift), [main.swift](scratch/lang-swift-cpp/swift/Sources/probe/main.swift)).
- Scratch root: `.agents/research/telemetry-languages/scratch/lang-swift-cpp/`. Runners: `cpp/run-cpp.sh`, `swift/run-swift.sh`, `cpp/dso/run-dso.sh`, `cpp/run-fork.sh`. Outputs: `out/cpp-run-final.txt`, `out/swift-run.txt`, `out/cpp-dso.txt`, `out/cpp-fork2.txt`, `out/*-parent-child-spans.txt`.
- Contamination check: the collector file was truncated before every case, and each case slept 1.5 s before counting. The collector was only reachable on the local port range 44201-44203. The Swift "graceful" count is 21 because the probe wraps the 20 emitted spans in one outer span named `graceful`.

### 4. Exit and flush: what delivers (measured)

Each case emits 20 spans then exits; "got" is unique `spanId` values at the collector. Default batch delay is 5000 ms in both SDKs ([spec defaults](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/), [swift-otel](https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelAPI/OTel%2BConfiguration.swift) "Default value: 5 seconds").

**C++ (opentelemetry-cpp 1.30.0, OTLP/HTTP, BatchSpanProcessor)** (`out/cpp-run-final.txt`):

| Exit path | Default delay 5000 ms | `schedule_delay_millis = 100` |
|---|---|---|
| `return` from `main`, provider only held in a global | 20 of 20, 18 ms | 20 of 20, 12 ms |
| `std::exit(0)` | 20 of 20, 13 ms | 20 of 20, 12 ms |
| `std::_Exit(0)` | **0 of 20**, 10 ms | **0 of 20**, 10 ms |
| `provider->Shutdown()` | 20 of 20, 14 ms | n/a |
| `provider->ForceFlush(5s)` then return | 20 of 20, 13 ms | n/a |
| RAII guard (`ForceFlush` + `Shutdown` in a `noexcept` destructor) | 20 of 20, 11 ms | n/a |
| `OTEL_BSP_SCHEDULE_DELAY=100` env, `exit(0)` | n/a | 20 of 20, 17 ms |

Reading: the SDK's batch processor destructor flushes, so ordinary exits deliver even with the 5 s delay; no exit path waited for the timer. Only a path that skips destructors (`_Exit`, `quick_exit`, a fatal signal, `abort`) loses data. Signals and `abort` were not run; treat them as losing data (UNVERIFIED by experiment). Reliance on static destruction order is still fragile (section 11).

**Swift (swift-otel 1.6.1, OTLP/HTTP)** (`out/swift-run.txt`):

| Exit path | Delivered | Wall |
|---|---|---|
| `exit(0)` after emitting; service running in a background `Task` | **0 of 20** | 134 ms |
| `ServiceGroup.triggerGracefulShutdown()`, then await `run()` | 20 of 20 (21 with the wrapper span) | 151 ms |
| Cancel the `Task` that runs the service | **0 of 20** | 147 ms |
| `exit(0)` with `OTEL_BSP_SCHEDULE_DELAY=100` | **0 of 20** | 127 ms |
| `triggerGracefulShutdown` with `OTEL_BSP_SCHEDULE_DELAY=100` | 21 of 21 | 145 ms |

Why: `OTelBatchSpanProcessor.run()` flushes and shuts the exporter down only on a graceful shutdown, via `withGracefulShutdownHandler { ... } onGracefulShutdown: { ... }` then `try? await self.forceFlush()` ([OTelBatchSpanProcessor.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelCore/Tracing/Processing/Batch/OTelBatchSpanProcessor.swift)); the tracer's `run()` only reacts to the graceful-shutdown handler too ([OTelTracer.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelCore/Tracing/OTelTracer.swift)). A tuned delay does not rescue `exit(0)`: there is no flush on process exit and no `atexit` hook. The Swift graceful path flushes at once; it does not wait for the 5 s timer.

**Dead and stalled endpoints** (the cost of a flush that cannot succeed):

| Case | C++ | Swift |
|---|---|---|
| Nothing listening (`44298`) | 14 ms, error line on stderr | **10129 ms** |
| Stalled, `OTEL_EXPORTER_OTLP_TIMEOUT=500` | 513 ms | 632 ms |
| Stalled, `=2000` | 2013 ms | 2143 ms |
| Stalled, `=2s` | 2014 ms (parsed as 2 s) | **10137 ms** (value rejected, default 10 s) |
| Stalled, `=1` | 12 ms (1 ms) | not run |

The Swift 10.1 s dead-endpoint stall matches the 10 s default exporter timeout ([OTel+Configuration.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelAPI/OTel%2BConfiguration.swift), "Default value: 10 seconds"); the cause (retry loop versus one timed attempt) was not isolated (UNVERIFIED).

The C++ exporter prints `[Error] File: .../otlp_http_exporter.cc:349 [OTLP TRACE HTTP Exporter] ERROR: Export 20 trace span(s) error: 1` to stderr by default on failure (measured). That is diagnostic output on stderr and does not change the exit code (`rc=0`).

### 5. Minimal correct setup: Swift CLI and service

`Package.swift` for `swift-otel` 1.6.1 (pin exact in a CLI; `from:` is acceptable in a service):

```swift
// swift-tools-version:6.2
.package(url: "https://github.com/swift-otel/swift-otel.git", exact: "1.6.1"),
.package(url: "https://github.com/swift-server/swift-service-lifecycle.git", from: "2.4.1"),
// target deps: .product(name: "OTel", package: "swift-otel"), .product(name: "ServiceLifecycle", ...), .product(name: "Tracing", package: "swift-distributed-tracing")
```

Short-lived CLI (traces only; this is the code measured to deliver 20 of 20, [main.swift](scratch/lang-swift-cpp/swift/Sources/probe/main.swift)):

```swift
var cfg = OTel.Configuration.default
cfg.logs.enabled = false          // a CLI keeps stdout/stderr and its own logger
cfg.metrics.enabled = false
let observability = try OTel.bootstrap(configuration: cfg)   // env overrides applied inside
let group = ServiceGroup(services: [observability], logger: Logger(label: "app"))

try await withThrowingTaskGroup(of: Void.self) { g in
    g.addTask { try await group.run() }          // MUST run, or nothing is exported
    // ... the CLI's work, with `withSpan("op") { span in ... }` ...
    await group.triggerGracefulShutdown()        // flush + exporter shutdown
    try await g.next()                           // wait until the flush finished
}
// only now: return / exit(code)
```

Do not call `exit` before the task group finishes. In the probe a 100 ms sleep after starting `run()` avoided a start-up race (`triggerGracefulShutdown` before `run` starts); UNVERIFIED whether the race can lose data without it.

Service: same bootstrap, but put the returned service into the application's `ServiceGroup` ("Run observability services in a service group with your services") and let `gracefulShutdownSignals: [.sigterm]` drive the flush ([swift-otel README](https://github.com/swift-otel/swift-otel/blob/1.6.1/README.md), [ServiceLifecycle README](https://github.com/swift-server/swift-service-lifecycle)). The doc comment on `OTel.bootstrap` warns: "You must run this service in a `ServiceGroup` alongside your application services for observability data to be exported", and bootstrapping twice "will result in a fatal error" ([OTel+Bootstrap.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelAPI/OTel%2BBootstrap.swift)).

`bootstrap` throws only if code leaves all three signals disabled ("bootstrap called but config has all telemetry disabled"); the check runs before environment overrides, so `OTEL_SDK_DISABLED=true` from the environment does not throw. If every signal ends disabled, a dummy service waits for graceful shutdown so the `ServiceGroup` does not exit (same file). Measured: `OTEL_SDK_DISABLED=true` gave rc 0, 0 spans, 131 ms.

### 6. Minimal correct setup: C++ CLI and service

Consume the SDK with CMake (`find_package(opentelemetry-cpp CONFIG REQUIRED)`; targets `opentelemetry-cpp::api`, `::trace`, `::otlp_http_exporter`). Probe at [cpp/main.cc](scratch/lang-swift-cpp/cpp/main.cc), [CMakeLists.txt](scratch/lang-swift-cpp/cpp/CMakeLists.txt). Correct CLI setup (compiled and run, 20 of 20 delivered):

```cpp
namespace trace_sdk = opentelemetry::sdk::trace;  namespace otlp = opentelemetry::exporter::otlp;

otlp::OtlpHttpExporterOptions eo;                 // reads OTEL_EXPORTER_OTLP_* now; assign after to override in code
trace_sdk::BatchSpanProcessorOptions bo;          // reads OTEL_BSP_* now
auto provider = std::shared_ptr<trace_sdk::TracerProvider>(trace_sdk::TracerProviderFactory::Create(
    trace_sdk::BatchSpanProcessorFactory::Create(otlp::OtlpHttpExporterFactory::Create(eo), bo)));
// SDK-level setter: honours OTEL_SDK_DISABLED. The API-level trace::Provider::SetTracerProvider does not.
trace_sdk::Provider::SetTracerProvider(opentelemetry::nostd::shared_ptr<opentelemetry::trace::TracerProvider>(provider));

struct ScopedTelemetry {                          // construct first in main; runs on return and on exceptions
  std::shared_ptr<trace_sdk::TracerProvider> p;
  ~ScopedTelemetry() noexcept { p->ForceFlush(std::chrono::seconds(2)); p->Shutdown(std::chrono::seconds(2)); }
};
```

Facts behind it: `OtlpHttpExporterOptions()` initialises `url`, `content_type`, `timeout`, headers from env in its constructor ([otlp_http_exporter_options.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/exporters/otlp/src/otlp_http_exporter_options.cc)), so code assigned after construction wins over env. `Shutdown`/`ForceFlush` take `std::chrono::microseconds timeout = (std::chrono::microseconds::max)()` and are `noexcept` ([tracer_provider.h](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/include/opentelemetry/sdk/trace/tracer_provider.h)); pass an explicit bound. Release 1.30.0 removed `noexcept` from the provider and context constructors, so construction can now throw (allocation failure); build the provider inside a `try` in `main` ([v1.30.0 notes](https://github.com/open-telemetry/opentelemetry-cpp/releases/tag/v1.30.0)).

Sampler: `TracerProviderFactory::Create(processor)` installs `AlwaysOnSamplerFactory::Create()` ([tracer_provider_factory.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/trace/tracer_provider_factory.cc)), and the SDK never reads `OTEL_TRACES_SAMPLER` (see section 7). For CI use pass `ParentBasedSamplerFactory::Create(AlwaysOnSamplerFactory::Create())` as the sampler argument of the four-argument `Create` overload; this was not run (UNVERIFIED by experiment, factories exist in `sdk/include/opentelemetry/sdk/trace/samplers/parent_factory.h`).

Service: build the provider in `main` after config load, keep the `ScopedTelemetry` guard in `main`'s scope, and call `ForceFlush` then `Shutdown` from the SIGTERM handler's orderly-shutdown path (not inside the signal handler itself). Never copy the provider into a function-local static.

### 7. Environment variables: what each SDK honours

| Question | swift-otel 1.6.1 | opentelemetry-swift 3.0.0 | opentelemetry-cpp 1.30.0 |
|---|---|---|---|
| `OTEL_SDK_DISABLED` | honoured for traces, metrics, logs ([EnvironmentOverrides.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelCore/OTel%2BConfiguration%2BEnvironmentOverrides.swift)); measured 0 delivered, rc 0 | 0 hits in `Sources` (`git grep -o "OTEL_[A-Z_]*" -- Sources` on main `f299ff7`) | honoured only via `sdk::{trace,metrics,logs}::Provider::SetXProvider` ([provider.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/trace/provider.cc), [disabled.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/common/disabled.cc)); measured 0 delivered |
| `OTEL_EXPORTER_OTLP_PROTOCOL` default | `http/protobuf`, values `grpc`, `http/protobuf`, `http/json`; endpoint default `http://localhost:4318`; env switch to `grpc` on `44202` delivered 21 of 21 | not read | exporter class chooses transport; env only picks the HTTP content type, default `http/protobuf` ([otlp_environment.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/exporters/otlp/src/otlp_environment.cc)); `grpc` requested on the HTTP exporter still delivered over HTTP (measured) |
| `OTEL_EXPORTER_OTLP_TIMEOUT` unit | integer **milliseconds only**; `Duration(environmentVariableValue:)` is `Int` then `.milliseconds` ([EnvironmentVariableRepresentable.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelCore/OTel%2BConfiguration%2BEnvironmentVariableRepresentable.swift)); `2s` rejected (measured 10137 ms); default 10 s | not read | unitless = ms; suffixes `ns us ms s m h` accepted; `0` is rejected as invalid ([env_variables.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/common/env_variables.cc)); default 10 s; measured above. Up to 1.26.0 unitless meant seconds (comment in the same file) |
| Spec says | `OTEL_EXPORTER_OTLP_TIMEOUT` default `10s`; protocol default `http/protobuf` ([exporter spec v1.63.0](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/v1.63.0/specification/protocol/exporter.md)) | | |
| Code versus env | **env wins**: `bootstrap` calls `applyEnvironmentOverrides` after taking your `Configuration` ([OTel+Bootstrap.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelAPI/OTel%2BBootstrap.swift)); measured log line `previous_value=http://localhost:4318 new_value=http://127.0.0.1:44201`. `OTEL_SERVICE_NAME` beats `service.name` in resource attributes | n/a | **code wins**: options constructors read env, later assignments overwrite; `Resource::Create` merges env resource then your attributes, yours win ([resource.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/resource/resource.cc)); the env resource is read once into a function-local `static` |
| `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES` | honoured | `OTEL_RESOURCE_ATTRIBUTES` only ([EnvVarResource.swift](https://github.com/open-telemetry/opentelemetry-swift/blob/main/Sources/OpenTelemetrySdk/Resources/EnvVarResource.swift)) | both, via `OTELResourceDetector` in `Resource::Create` ([resource_detector.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/resource/resource_detector.cc)); not run |
| `OTEL_TRACES_SAMPLER` | honoured; default `parentBasedAlwaysOn`; some samplers `@available(*, unavailable)` | not read | **not read**; default `AlwaysOn` |
| `OTEL_PROPAGATORS`, `OTEL_TRACES_EXPORTER` | honoured | not read | **not read** (grep of `sdk/src`, `exporters`, `api`: only `disabled.cc`, `resource_detector.cc` and the carrier header matched the OTEL names searched) |
| `OTEL_BSP_*` | honoured | not read | honoured ([batch_span_processor_options.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/trace/batch_span_processor_options.cc)) |
| `OTEL_EXPORTER_OTLP_HEADERS` | honoured | honoured ([EnvVarHeaders.swift](https://github.com/open-telemetry/opentelemetry-swift/blob/main/Sources/Exporters/OpenTelemetryProtocolCommon/common/EnvVarHeaders.swift)) | honoured; 1.30.0 makes the curl client fail requests with unsafe header names or values ([notes](https://github.com/open-telemetry/opentelemetry-cpp/releases/tag/v1.30.0)) |
| `OTEL_LOG_LEVEL` (SDK diagnostics) | honoured, default info, console logger to stderr | n/a | not read; `OTEL_INTERNAL_LOG_*` macros in source; errors go to stderr |

`swift-otel` also has its own `OTEL_SWIFT_LOG_LEVEL`, `OTEL_SWIFT_METRICS_DEFAULT_*_HISTOGRAM_BUCKETS` (SDK-specific, "different format"). The declarative-config file variable is covered by the env-config-contract dive and was not probed here.

### 8. TRACEPARENT: extract once, inject into a child copy (measured)

Spec status: Environment Variables as Context Propagation Carriers is **Stable** ([spec page](https://opentelemetry.io/docs/specs/otel/context/env-carriers/); correlation dive dates it 1.63.0, 2026-11-23). The spec does not require an SDK to read `TRACEPARENT` at startup, and says "Language implementations MUST NOT spawn child processes as part of environment variable context propagation" (same page).

**C++ (1.30.0)** ships `opentelemetry::context::propagation::EnvironmentCarrier` in the header-only API ([environment_carrier.h](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/api/include/opentelemetry/context/propagation/environment_carrier.h)). Default-constructed: `Get()` reads `getenv` for the normalised key (`traceparent` becomes `TRACEPARENT`) and caches; `Set()` is a no-op. Constructed with a `std::shared_ptr<std::map<std::string,std::string>>`: `Set()` writes normalised keys into the map, which you merge into the child's environment. The first release containing it was not established (UNVERIFIED; the 1.30.0 notes do not mention it). Nothing calls it for you.

```cpp
// Extract ONCE at startup, keep the Context.
opentelemetry::context::propagation::EnvironmentCarrier in;
opentelemetry::trace::propagation::HttpTraceContext prop;
auto parent_ctx = prop.Extract(in, opentelemetry::context::RuntimeContext::GetCurrent());
opentelemetry::trace::StartSpanOptions so;  so.parent = parent_ctx;
auto span = tracer->StartSpan("parent", {}, so);

// Inject into a per-child copy; never setenv() in this process.
auto m = std::make_shared<std::map<std::string, std::string>>();
opentelemetry::context::propagation::EnvironmentCarrier out(m);
prop.Inject(out, opentelemetry::trace::SetSpan(parent_ctx, span));
// copy environ into a std::map, overlay *m, build envp, posix_spawn(..., envp)
```

Measured (`out/cpp-parent-child-spans.txt`, from the run with no inherited `TRACEPARENT` for the parent):

```
child  0d63b3d8d16385b1eae87b0b8f41b2cd  e35fcf8381799cc5  parent=2523503625883cb6
parent 0d63b3d8d16385b1eae87b0b8f41b2cd  2523503625883cb6  parent=-
```

Both spans share one trace id; the child's `parentSpanId` is the parent's `spanId`. The default `HttpTraceContext` extracts `TRACEPARENT`; `BAGGAGE` needs a composite propagator (not run).

**Swift** has no carrier in `swift-otel` 1.6.1 (0 hits for `TRACEPARENT` or env-carrier code in its `Sources`) nor in `opentelemetry-swift` (`Sources` mention `traceparent` only as an HTTP header in URLSession instrumentation). Use the swift-distributed-tracing instrument API with a dictionary carrier whose key is lower-case `traceparent`; the `swift-otel` tracer extracts through its `OTelPropagator` ([OTelTracer.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelCore/Tracing/OTelTracer.swift)):

```swift
struct DictExtractor: Extractor { func extract(key: String, from c: [String: String]) -> String? { c[key] } }
struct DictInjector: Injector  { func inject(_ v: String, forKey k: String, into c: inout [String: String]) { c[k] = v } }

// once, after OTel.bootstrap, before the first span
var ctx = ServiceContext.topLevel
if let tp = ProcessInfo.processInfo.environment["TRACEPARENT"] {
    InstrumentationSystem.instrument.extract(["traceparent": tp], into: &ctx, using: DictExtractor())
}
try await ServiceContext.withValue(ctx) { try await withSpan("parent") { _ in
    var carrier: [String: String] = [:]
    InstrumentationSystem.instrument.inject(ServiceContext.current ?? .topLevel, into: &carrier, using: DictInjector())
    var env = ProcessInfo.processInfo.environment            // per-child copy
    env["TRACEPARENT"] = carrier["traceparent"]
    let p = Process(); p.executableURL = ...; p.environment = env; try p.run(); p.waitUntilExit()
} }
```

Measured (`out/swift-parent-child-spans.txt`): `parent 41fef34c5210cf92` (no parent), `child 2114b49c8c0f3d6f` (parent `41fef34c5210cf92`), `child-0 151509a6d078832b` (parent `2114b49c8c0f3d6f`), all with trace id `b93b8b4c209b9e54ef415af3145075a0`. The Swift probe spawns the same binary with `Foundation.Process`; the child read `TRACEPARENT` once. `ServiceContext` is task-local: a span started inside `ServiceContext.withValue(ctx) { ... }` or `withSpan { }` parents correctly across `await`s and child tasks of the same task tree; a bare `Task.detached` loses it.

### 9. Log bridge, library versus application

Swift: `swift-otel`'s bootstrap installs the OTLP backends into `LoggingSystem`, `MetricsSystem` and `InstrumentationSystem` ([OTel+Bootstrap.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelAPI/OTel%2BBootstrap.swift)); logs are on by default, and with a non-console logs exporter "Only Swift OTel diagnostic logging will use the console logger". Libraries write to `Logger`, `withSpan` and swift-metrics types and never call a `bootstrap`. For logs the application chooses: `OTel.bootstrap` (OTLP) or its own handler, not both. The `opentelemetry-swift` alternative is the `OTelSwiftLog` bridge behind the `SwiftObservabilityAPIBridges` trait.

C++: there is no bridge to a third-party logging library in the core repo (`git grep -i 'spdlog|glog|log4cxx'` outside `third_party` matched only tests and a semconv header; UNVERIFIED for `opentelemetry-cpp-contrib`). The Logs API is for appenders; use `OtlpHttpLogRecordExporterFactory` with a log record processor and `logs_api::Provider::SetLoggerProvider` ([exporters guide](https://opentelemetry.io/docs/languages/cpp/exporters/)). For a CLI keep logs on stderr and send only traces.

Library rule for both languages: the library depends on the API only. In C++ that is `opentelemetry-cpp::api` (header-only) and `trace::Provider::GetTracerProvider()`; the library never calls `SetTracerProvider`, constructs an SDK type, or reads `OTEL_*`. In Swift it depends on `Tracing`/`Logging`/`Metrics`, never on `OTel`.

### 10. C++ linkage: ABI, header-only API, DSOs, build systems

- ABI: stability is provided for the API, not the SDK ("ABI stability is provided for the OTel API and is not required for OTel SDK-provided interfaces (e.g., resource detectors, exporters, processors, samplers)"; [abi-policy.md](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/docs/abi-policy.md)). ABI version 1 is the default (`OTELCPP_WITH_ABI_VERSION_1` ON); version 2 is "EXPERIMENTAL: ABI version 2 preview" ([CMakeLists.txt](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/CMakeLists.txt)). Mix API headers and SDK of different versions only inside one ABI version, and recompile consumers for header-only fixes: 1.30.0 says "Applications must recompile to receive the header-only baggage fix", and the NoopTracer parent-context fix is header-only too ([notes](https://github.com/open-telemetry/opentelemetry-cpp/releases/tag/v1.30.0)).
- `nostd` versus STL: `OTELCPP_WITH_STL` swaps `nostd::` for `std::` and loses cross-compiler ABI compatibility; use it only when SDK and application share one compiler and standard library ([building-with-stdlib.md](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/docs/building-with-stdlib.md)).
- Singletons across DSOs: the API marks global storage `OPENTELEMETRY_API_SINGLETON`, which is `__attribute__((visibility("default")))` on GCC and Clang ([macros.h](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/api/include/opentelemetry/common/macros.h)). Measured: an API-only shared library built twice, once default and once `-fvisibility=hidden -fvisibility-inlines-hidden`, emitted `from-lib` through the application's provider in both builds (`out/cpp-dso.txt`: `visibility=default: from-app from-lib`, `visibility=hidden: from-app from-lib`). On Windows the SDK must be one DLL (`OTELCPP_BUILD_DLL`) and consumers define `OPENTELEMETRY_BUILD_IMPORT_DLL` ([build-as-dll.md](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/docs/build-as-dll.md)); two static SDK copies in two DSOs give two providers (not run).
- Exporter build flags: `-DWITH_OTLP_HTTP=ON` needs libcurl, protobuf and nlohmann-json; `-DWITH_OTLP_GRPC=ON` needs gRPC. 1.30.0 removed the CMake flags `WITH_OTLP_RETRY_PREVIEW` and `WITH_OTLP_GRPC_SSL_MTLS_PREVIEW` ([notes](https://github.com/open-telemetry/opentelemetry-cpp/releases/tag/v1.30.0)). Prefer the `OTELCPP_WITH_*` names; the old ones are aliases.
- Consumption: CMake `find_package(opentelemetry-cpp CONFIG)`; vcpkg port 1.30.0 with feature `otlp-http` ([vcpkg](https://vcpkg.io/en/package/opentelemetry-cpp)); Bazel `bazel_dep(name = "opentelemetry-cpp", version = "1.30.0")` (BCR lists 1.30.0, [BCR](https://registry.bazel.build/modules/opentelemetry-cpp)); Conan Center is at 1.26.0 as of 2026-12-04, which still treats unitless timeouts as seconds (comment in [env_variables.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/common/env_variables.cc)); pin the Conan version in the rule and re-check the unit.

### 11. Fork safety and shutdown order (C++)

- The only `pthread_atfork` handler in the SDK reseeds the random generator ([random.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/common/random.cc), [fork_unix.cc](https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/common/platform/fork_unix.cc)). The batch processor's worker thread does not exist in a forked child.
- Measured (`out/cpp-fork2.txt`; probe `fork` mode, 5 spans before the fork then 5 each after): child reusing the inherited provider: spans created in the child never reached the collector, parent spans did (`5 pre-fork`, `5 parent-post`, no `child`), rc 0. Child building a new provider after the fork: **hung** (rc 124 after the 20 s `timeout`), and "child: init done" was never printed, so the hang is inside the child's provider construction (likely replacing and destroying the inherited provider, which waits for a thread that does not exist; UNVERIFIED).
- Rule: a process that must `fork` then trace in the child calls `execve` and lets the exec'd program initialise telemetry; or initialises telemetry after the fork in a process that never had a provider. `posix_spawn` is safe (used in the parent/child probe).
- Shutdown order: the provider held in a global was flushed by static destruction in the probe (13-18 ms), but static destruction order across translation units is unspecified; the RAII guard in `main`'s scope removes the dependency. `std::exit` runs static destructors; `std::_Exit` and `quick_exit` do not.

### 12. Platforms (Swift) and privacy manifests

`swift-otel` requires macOS 13, iOS 16, tvOS 16, watchOS 9, visionOS 1 for the clock API, and macOS 15 / iOS 18 for the gRPC-Swift targets ([Package.swift](https://github.com/swift-otel/swift-otel/blob/1.6.1/Package.swift)); it ran on Linux in the probe. `opentelemetry-swift` supports Apple platforms and Linux for parts (instrumentation table says "Apple platforms and Linux" for some, "Apple platforms" for others; [README](https://github.com/open-telemetry/opentelemetry-swift/blob/main/README.md)). The `OTLPGRPC` trait there is deprecated and "Removed in 4.0"; `OTLPGRPCSwift2` needs iOS 18 or macOS 15.

Privacy manifest pointer only: an app or SDK that ships telemetry to a backend on Apple platforms may need a `PrivacyInfo.xcprivacy`. The Apple page fetched on 2026-12-04 returned no body, so the file name and trigger rules come from model knowledge and are UNVERIFIED; see the planned `mobile-privacy-manifests` topic.

## Normative guidance candidates

Proposed ids use the map's `TEL-SW` and `TEL-CPP` rows.

1. **TEL-SW-01. Choose one Swift OTel package per binary.** Server-side or Linux Swift uses `swift-otel` (`OTel` product); `opentelemetry-swift` is used only when the OTel API or an Apple-platform instrumentation is required, and never alongside `OTel.bootstrap`. Rationale: they install competing global backends; `swift-otel` states it is not an SDK. Verify: `git ls-files -z 'Package.swift' 'Package.resolved' | xargs -0 -r grep -n -E 'swift-otel|opentelemetry-swift'` lists only one of the two per product target; `git ls-files -z '*.swift' | xargs -0 -r grep -l -E 'import OTel$|import OTel ' | xargs -r grep -l -E 'import OpenTelemetrySdk'` prints nothing.
2. **TEL-SW-02. Run and gracefully stop the OTel service before the process exits.** A CLI runs `observability.run()` in a task, calls `await group.triggerGracefulShutdown()` after its work and awaits the task before returning; a service puts the OTel service in its `ServiceGroup`. Rationale: `exit(0)` and task cancellation delivered 0 of 20; graceful shutdown delivered all. Verify: `git ls-files -z '*.swift' | xargs -0 -r grep -n -E 'OTel\.bootstrap'` each file also contains `triggerGracefulShutdown|ServiceGroup`; a CI smoke test runs the CLI against a local file collector and asserts the span count equals the emitted count.
3. **TEL-SW-03. Never `exit()`, `Foundation.exit` or `fatalError` between work and the flush in a traced Swift CLI.** Rationale: no `atexit` flush exists. Verify: `git ls-files -z '*.swift' | xargs -0 -r grep -n -E '\bexit\('` and review each hit's position relative to the shutdown call.
4. **TEL-SW-04. Call `OTel.bootstrap` once, only from the executable target.** Libraries (any target that is not the `@main` executable) depend on `Tracing`, `Logging`, `Metrics` and never on `OTel`, `LoggingSystem.bootstrap`, `MetricsSystem.bootstrap` or `InstrumentationSystem.bootstrap`. Rationale: a second bootstrap is a fatal error; the swift-metrics README says libraries never change the implementation. Verify: `git ls-files -z '*.swift' | xargs -0 -r grep -n -E '(LoggingSystem|MetricsSystem|InstrumentationSystem)\.bootstrap|OTel\.bootstrap'` hits only files containing `@main` or `main.swift`.
5. **TEL-SW-05. Express OTLP durations as integer milliseconds in the environment for Swift (`OTEL_EXPORTER_OTLP_TIMEOUT=2000`), never `2s`.** Rationale: `swift-otel` accepts only integer ms and silently falls back to 10 s on a rejected value (10137 ms measured). Verify: `git ls-files -z '*.yml' '*.yaml' '*.sh' '*.env' | xargs -0 -r grep -n -E 'OTEL_[A-Z_]*(TIMEOUT|DELAY|INTERVAL)=[0-9]+[a-z]+'` prints nothing for Swift tools.
6. **TEL-SW-06. A Swift CLI with a stderr contract sets the diagnostic log level and logger explicitly.** Set `config.diagnosticLogLevel = .error` or `OTEL_LOG_LEVEL=error`. Rationale: default `.info` console diagnostics write bootstrap lines to stderr on every run (measured). Verify: run the CLI with `2>stderr.txt` and a collector; `test ! -s stderr.txt` on success.
7. **TEL-SW-07. Document that `opentelemetry-swift` ignores most `OTEL_*`.** A tool using it never promises `OTEL_SDK_DISABLED`, `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_ENDPOINT` or `OTEL_TRACES_SAMPLER`; it implements its own kill switch. Rationale: 0 hits for those names in its `Sources` (only `OTEL_RESOURCE_ATTRIBUTES` and `OTEL_EXPORTER_OTLP_HEADERS` are read). Verify: `git ls-files -z '*.md' | xargs -0 -r grep -n -E 'OTEL_SDK_DISABLED'` in a doc about an `opentelemetry-swift` tool must sit next to the custom switch; a test runs the tool with `OTEL_SDK_DISABLED=true` and asserts spans are still exported or that the custom switch is the documented one.
8. **TEL-SW-08. Read `TRACEPARENT` once at startup through the instrument API and write children through a per-child environment copy.** Use a lower-case `traceparent` dictionary carrier; copy `ProcessInfo.processInfo.environment`, overlay `TRACEPARENT`, assign to `Process.environment`. Never `setenv` or `putenv` to propagate. Rationale: nothing in either Swift package reads it; mutation races between threads (correlation dive TEL-CORR-03). Verify: `git ls-files -z '*.swift' | xargs -0 -r grep -n -E 'setenv\(|putenv\(|unsetenv\('` prints nothing near a `Process`/`posix_spawn`; stub-child test (TEL-CORR-12) asserts same trace id and a different span id.
9. **TEL-CPP-01. Wrap telemetry lifetime in one RAII guard that calls `ForceFlush(timeout)` then `Shutdown(timeout)` in a `noexcept` destructor, constructed first in `main`.** Never pass the default timeout. Rationale: defaults are `microseconds::max()`; `_Exit` and `quick_exit` lose all spans; the guard removes static-destruction-order dependence. Verify: `git ls-files -z '*.cc' '*.cpp' '*.cxx' '*.h' '*.hpp' | xargs -0 -r grep -n -E '(Shutdown|ForceFlush)\(\)'` prints nothing (every call has a timeout); `... grep -n -E '_Exit\(|quick_exit\('` prints nothing in a traced tool.
10. **TEL-CPP-02. Install the provider through `opentelemetry::sdk::trace::Provider::SetTracerProvider`, not the API-level setter, in tools that must honour `OTEL_SDK_DISABLED`.** Rationale: only the SDK-level setter checks the variable. Verify: `git ls-files -z '*.cc' '*.cpp' '*.h' '*.hpp' | xargs -0 -r grep -n -E 'trace::Provider::SetTracerProvider'` and each hit is `sdk::trace::Provider` (or the file includes `opentelemetry/sdk/trace/provider.h`); smoke test: `OTEL_SDK_DISABLED=true` delivers 0 spans.
11. **TEL-CPP-03. Construct the sampler in code; never assume `OTEL_TRACES_SAMPLER`, `OTEL_PROPAGATORS` or `OTEL_TRACES_EXPORTER` work.** CI tools pass `ParentBasedSamplerFactory::Create(AlwaysOnSamplerFactory::Create())` to `TracerProviderFactory::Create`. Rationale: default is `AlwaysOn` and the variables are not read; `TEL-CI-08` needs parent-based. Verify: `git ls-files -z '*.cc' '*.cpp' | xargs -0 -r grep -n -E 'TracerProviderFactory::Create'` each call has a sampler argument; `... grep -n -E 'OTEL_TRACES_SAMPLER|OTEL_PROPAGATORS'` in C++ docs states "not read by opentelemetry-cpp".
12. **TEL-CPP-04. Express OTLP timeouts in C++ with an explicit unit (`2000ms`, `2s`) or milliseconds, and pin SDK >= 1.27.** Rationale: unitless was seconds up to 1.26.0 and is ms after; ConanCenter is on 1.26.0. Verify: `git ls-files -z 'conanfile*' 'vcpkg.json' 'MODULE.bazel' 'CMakeLists.txt' | xargs -0 -r grep -n -E 'opentelemetry-cpp'` shows version 1.27 or later, or the unit is explicit in every `OTEL_EXPORTER_OTLP_*TIMEOUT` assignment.
13. **TEL-CPP-05. Extract with `EnvironmentCarrier` once at startup and inject into a map merged into a spawn environment; never `setenv`.** Use `posix_spawn`/`CreateProcess` with an explicit environment block. Rationale: carrier exists in the API since at latest 1.30.0 (header-only); measured shared trace id and correct parent. Verify: `git ls-files -z '*.cc' '*.cpp' '*.h' '*.hpp' | xargs -0 -r grep -n -E 'setenv\(|putenv\(|_putenv'` prints nothing near a spawn; stub-child test (TEL-CORR-12).
14. **TEL-CPP-06. A library depends on the C++ API target only and never calls a setter, `Create` or reads `OTEL_*`.** Rationale: the SDK is the application's choice; the API singleton is shared across DSOs on Linux. Verify: `git ls-files -z 'CMakeLists.txt' '*.cmake' | xargs -0 -r grep -n -E 'opentelemetry-cpp::(trace|otlp|sdk|ext)|opentelemetry_(trace|exporter)'` hits only the executable's target; `git ls-files -z '*.cc' '*.cpp' '*.h' '*.hpp' | xargs -0 -r grep -n -E 'SetTracerProvider|TracerProviderFactory'` hits only the file with `main`.
15. **TEL-CPP-07. Do not `fork()` a process with a live provider and trace in the child; `exec` or `posix_spawn` instead.** Rationale: child spans were lost, and building a new provider in the child hung 20 s. Verify: `git ls-files -z '*.cc' '*.cpp' | xargs -0 -r grep -n -E '\bfork\('` in a traced tool: each hit is followed by `exec`; a fork integration test with `timeout 10` finishes.
16. **TEL-CPP-08. Recompile every API-consuming target when upgrading opentelemetry-cpp across a release that notes header-only fixes (1.30.0).** Rationale: link-time upgrade does not apply header-only fixes. Verify: the lockfile or vcpkg baseline bump commit also changes the build (CI cache key includes the SDK version); named reading heuristic: a version bump without a clean rebuild is rejected in review.
17. **TEL-CPP-09. Use `OTELCPP_WITH_*` option names in new build files.** Rationale: bare `WITH_*` are legacy aliases and 1.30.0 removed some preview flags. Verify: `git ls-files -z 'CMakeLists.txt' '*.cmake' 'CMakePresets.json' '*.yml' | xargs -0 -r grep -n -E '-DWITH_(OTLP|ABI|STL)'` prints nothing.
18. **TEL-CPP-10. Disable or redirect SDK diagnostics on stderr in a CLI with a stderr contract.** The C++ SDK prints `[Error] File:` lines to stderr when export fails; install a log handler (`opentelemetry::sdk::common::internal_log::GlobalLogHandler::SetLogHandler`) that forwards to the tool's logger at debug, or document the line. Rationale: measured error lines on a dead endpoint with rc 0. Verify: dead-endpoint smoke test asserts stderr empty or only the tool's own format. (The handler API name is from the SDK's `global_log_handler.h` listing in `sdk/src/common`, not exercised here: UNVERIFIED.)
19. **TEL-CPP-11. Run `clang-tidy` with `bugprone-exception-escape` on telemetry guard destructors and `main`.** Rationale: 1.30.0 removed `noexcept` from provider constructors, so exceptions can now escape `main` or a `noexcept` destructor. Verify: `clang-tidy -checks='-*,bugprone-exception-escape' <file>` clean.

## AI-agent angle

| Mistake an LLM makes | Why it happens | Mechanical check |
|---|---|---|
| Mixes `swift-otel` and `opentelemetry-swift` (e.g. `import OTel` with `OpenTelemetrySdk`, or "swift-otel is the OTel SDK") | Both are "the Swift OTel"; names overlap | `git ls-files -z '*.swift' \| xargs -0 -r grep -l -E 'import OpenTelemetrySdk' \| xargs -r grep -l -E 'import OTel$'` prints nothing |
| Calls `OTel.bootstrap()` and never runs the returned service | Looks like `LoggingSystem.bootstrap`, which is complete on return | grep `OTel.bootstrap` and require `.run()` or a `ServiceGroup` in the same file |
| Ends a CLI with `exit(0)` or `return` while spans are queued | Habit from synchronous SDKs with an `atexit` flush | stub collector span count equals emitted count (TEL-SW-02) |
| Adds a dependency on `opentelemetry-swift-core` | 2.x README told you to; 3.0.0 deprecated it | `git ls-files -z 'Package.swift' \| xargs -0 -r grep -n 'opentelemetry-swift-core'` prints nothing for 3.x |
| Omits `traits:` on the `opentelemetry-swift` 3.0.0 dependency, then hits "no such module" | 2.x had every integration always available | `grep -n 'opentelemetry-swift.git' Package.swift` lines carry `traits:` when a bridge or gRPC is imported |
| Writes `OTEL_EXPORTER_OTLP_TIMEOUT=2s` for Swift, or unitless seconds for C++ < 1.27 | Spec-style strings and old C++ semantics | TEL-SW-05 grep; TEL-CPP-04 version pin |
| Assumes `OTEL_SDK_DISABLED`, `OTEL_TRACES_SAMPLER`, `OTEL_PROPAGATORS` work in `opentelemetry-swift` or `opentelemetry-cpp` | True in Java, Python, JS | smoke test with each variable set (TEL-SW-07, TEL-CPP-03) |
| Calls `opentelemetry::trace::Provider::SetTracerProvider(provider)` and expects `OTEL_SDK_DISABLED` | The API setter is the one in every tutorial (including the opentelemetry.io exporters page) | TEL-CPP-02 grep |
| Calls `provider->Shutdown()` with no timeout inside a request path or signal handler | Docs show the bare call | TEL-CPP-01 grep `(Shutdown\|ForceFlush)\(\)` |
| Uses `setenv("TRACEPARENT", ...)` before `fork`/`system`/`popen` | Shell-script habit; the spec forbids SDK-spawned propagation and recommends a per-child copy | TEL-SW-08 / TEL-CPP-05 greps |
| Emits `traceparent` into the child env by lower-casing the key (`env["traceparent"]`) | HTTP header habit | `grep -n -E 'env\["traceparent"\]\|setenv\("traceparent"'` prints nothing; `EnvironmentCarrier` normalises for you in C++, but a hand-written Swift loop must write `TRACEPARENT` |
| Forks after the provider exists, then constructs a new provider in the child | Looks like the Python "reinitialise after fork" pattern, which works there | TEL-CPP-07 grep and a `timeout` test |
| Keeps old CMake flags (`-DWITH_OTLP_RETRY_PREVIEW`, `-DWITH_OTLP_GRPC_SSL_MTLS_PREVIEW`) | Present in 1.2x examples | `grep -n -E 'WITH_OTLP_RETRY_PREVIEW\|WITH_OTLP_GRPC_SSL_MTLS_PREVIEW'` prints nothing |
| Upgrades the SDK library without recompiling consumers | Link-time upgrade works for classic ABI | TEL-CPP-08 review heuristic |
| Cites a `swift-otel` pre-1.0 API (pre-1.0 docs exist, `0.12.0` is listed beside 1.6.1 on the docs site) | Training data pre-dates 1.0 | compile against 1.6.1; reject any API the compiler does not resolve |

Lint and analyzer names: C++ `clang-tidy` `bugprone-exception-escape` (flags destructors, `main`, `noexcept` functions that may throw; [docs](https://clang.llvm.org/extra/clang-tidy/checks/bugprone/exception-escape.html)) and `concurrency-mt-unsafe` (flags calls to thread-unsafe libc functions; the page does not name `getenv`, so use the grep for `setenv`/`putenv`; [docs](https://clang.llvm.org/extra/clang-tidy/checks/concurrency/mt-unsafe.html)). For Swift, no telemetry-specific lint exists; the checks are compiler errors (Swift 6 strict concurrency catches unsafe shared mutable state in span-handling code, UNVERIFIED for this package) plus the greps above.

## Contested / evolving

- **Swift signal stability (scout conflict 9).** Settled as: for OTel signal maturity use the OTel status page (Swift: Traces Stable, Metrics Development, Logs Development, fetched 2026-12-04); the `opentelemetry-swift` README (main, 2026-12-03) claims Tracing, Baggage, Logs and Metrics "considered stable" and is the package's own undated claim. `swift-otel` makes no OTel maturity claim. Trend: the page lags the README; recheck at the next `opentelemetry-swift` release.
- **Code versus env (scout conflict 12, Swift and C++ rows).** C++ is code-over-env, `swift-otel` is env-over-code. A shared rule cannot say "code wins"; it must say "check per SDK". Trend: no change found.
- **opentelemetry-swift 3.0.0 is flagged pre-release** (published 2026-11-27) while 2.6.0 is the latest non-pre-release; the 3.0.0 notes merge the core repo back and add traits. Whether to pin 2.6.0 or 3.0.0 depends on whether you need the traits or the merged repo; as of 2026-12-04 prefer 2.6.0 for production and 3.0.0 only for evaluation.
- **Carrier auto-extraction (scout conflict 3).** Neither SDK reads `TRACEPARENT` on its own, matching the correlation dive; the spec issue 5398 stays open. C++ having a carrier in the API (not mentioned in the 1.30.0 notes) widens the correlation dive's carrier table; Swift has none.
- **ABI v2 and `OTELCPP_WITH_STL`** are experimental or trade-offs; trend is more `OTELCPP_` option renames. Conan Center lags (1.26.0 vs 1.30.0).
- **C++ declarative configuration** (`OTEL_CONFIG_FILE`) exists per the env-config-contract dive and was not probed here; it may change the "env vars not read" rows above.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://opentelemetry.io/docs/languages/ | Per-language signal status table | read 2026-12-04 | C++ and Swift stability words |
| https://opentelemetry.io/docs/languages/cpp/ | C++ status page | read 2026-12-04 | Stable for all three signals |
| https://opentelemetry.io/docs/languages/swift/ | Swift status page | read 2026-12-04 | Traces Stable, metrics and logs Development |
| https://opentelemetry.io/docs/languages/cpp/exporters/ | C++ OTLP exporter guide | read 2026-12-04 | Official setup shown with the API-level setter |
| https://opentelemetry.io/docs/specs/otel/context/env-carriers/ | Spec: environment carriers (Stable) | spec 1.63.0 era | MUST NOT spawn; normalisation; non-normative advice |
| https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | Spec: SDK env vars | 2026-12 | `OTEL_SDK_DISABLED`, BSP defaults, propagators default |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/v1.63.0/specification/protocol/exporter.md | Spec: OTLP exporter options | v1.63.0, 2026-11-23 | Timeout `10s`, protocol `http/protobuf` default |
| https://github.com/open-telemetry/opentelemetry-cpp/releases/tag/v1.30.0 | C++ 1.30.0 release notes | 2026-10-22 | Breaking changes, security fix, recompile warning |
| https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/api/include/opentelemetry/context/propagation/environment_carrier.h | C++ `EnvironmentCarrier` | v1.30.0 | Env carrier in the header-only API |
| https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/common/env_variables.cc | C++ env parsing | v1.30.0 | Timeout units and the 1.26.0 seconds-to-ms comment |
| https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/sdk/src/trace/tracer_provider_factory.cc | C++ default sampler | v1.30.0 | `AlwaysOn` default |
| https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/docs/abi-policy.md | C++ ABI policy | v1.30.0 | What is ABI-stable (API) and what is not (SDK) |
| https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/api/include/opentelemetry/common/macros.h | C++ visibility macros | v1.30.0 | `OPENTELEMETRY_API_SINGLETON` |
| https://github.com/swift-otel/swift-otel/blob/1.6.1/README.md | swift-otel README | 1.6.1, 2026-11 | "not an SDK"; bootstrap and `ServiceGroup` usage |
| https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelAPI/OTel%2BBootstrap.swift | swift-otel bootstrap source | 1.6.1 | Env override order, double-bootstrap fatal error, all-disabled throw |
| https://github.com/swift-otel/swift-otel/blob/1.6.1/Sources/OTel/OTelCore/Tracing/Processing/Batch/OTelBatchSpanProcessor.swift | swift-otel batch processor | 1.6.1 | Flush only on graceful shutdown |
| https://github.com/swift-otel/swift-otel/releases/tag/1.6.1 | swift-otel 1.6.1 notes | 2026-11-19 | Current version, `telemetry.sdk.*` |
| https://github.com/open-telemetry/opentelemetry-swift/releases/tag/3.0.0 | opentelemetry-swift 3.0.0 notes | 2026-11-27 | Core repo deprecated, traits |
| https://github.com/open-telemetry/opentelemetry-swift/blob/main/README.md | opentelemetry-swift README | main `f299ff7`, 2026-12-03 | Traits table, status claim, platform table |
| https://github.com/swift-server/swift-service-lifecycle | ServiceLifecycle README | 2.13.0 era | Signal-driven graceful shutdown |
| https://github.com/apple/swift-distributed-tracing | Tracing API README | 1.7.4 era | Lists swift-otel as a backend; `ServiceContext` |
| https://github.com/apple/swift-metrics | Metrics API README | 2.13.1 era | Libraries never bootstrap |
| https://github.com/apple/swift-log | Log API README | 1.17.2 era | API-package role |
| https://vcpkg.io/en/package/opentelemetry-cpp | vcpkg port | 1.30.0, read 2026-12-04 | Features, version |
| https://registry.bazel.build/modules/opentelemetry-cpp | Bazel Central Registry | 1.30.0, read 2026-12-04 | Dependency versions |
| https://conan.io/center/recipes/opentelemetry-cpp | ConanCenter recipe | 1.26.0, read 2026-12-04 | Packaging lag |
| https://clang.llvm.org/extra/clang-tidy/checks/bugprone/exception-escape.html | clang-tidy check docs | LLVM docs, read 2026-12-04 | What the check flags |
| https://clang.llvm.org/extra/clang-tidy/checks/concurrency/mt-unsafe.html | clang-tidy check docs | LLVM docs, read 2026-12-04 | Scope of `concurrency-mt-unsafe` |

Local-source reads (clones under `~/.cache/research-lang/telemetry-tools/lang-swift-cpp/`): opentelemetry-cpp tag `v1.30.0`, swift-otel tag `1.6.1`, opentelemetry-swift `main` at `f299ff7` (2026-12-03). Fetched but yielding no usable body: `https://developer.apple.com/documentation/bundleresources/privacy-manifest-files` (UNVERIFIED claims there), `https://swiftpackageindex.com/swift-otel/swift-otel/documentation/otel` (navigation only).

## Spot-check (independent, 2026-12-04)

| claim | verdict | source URL | correction |
|---|---|---|---|
| opentelemetry-cpp 1.30.0 released 22 Oct; removed `noexcept` from SDK TracerProvider; header-only baggage fix needs recompile; `WITH_OTLP_RETRY_PREVIEW` and `WITH_OTLP_GRPC_SSL_MTLS_PREVIEW` removed; notes do not mention EnvironmentCarrier | confirmed (year not shown on page; day and month match) | https://github.com/open-telemetry/opentelemetry-cpp/releases/tag/v1.30.0 | none |
| C++ unitless timeout = ms (seconds up to 1.26.0); suffixes ns/us/ms/s/m/h; `0` rejected | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/v1.30.0/sdk/src/common/env_variables.cc | none |
| C++ `TracerProviderFactory::Create(processor)` defaults to `AlwaysOnSamplerFactory` | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/v1.30.0/sdk/src/trace/tracer_provider_factory.cc | none |
| SDK-level `Provider::SetTracerProvider` honours disabled flag | confirmed (calls `GetSdkDisabled()`; env-var link not re-read, backed by dive's measurement) | https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/v1.30.0/sdk/src/trace/provider.cc | none |
| Swift status: Traces Stable, Metrics Development, Logs Development | confirmed | https://opentelemetry.io/docs/languages/swift/ | none |
| Env carriers spec Stable; "MUST NOT spawn child processes" | confirmed | https://opentelemetry.io/docs/specs/otel/context/env-carriers/ | none |
| swift-otel bootstrap: all-disabled check runs before env overrides; double bootstrap is fatal | confirmed | https://raw.githubusercontent.com/swift-otel/swift-otel/1.6.1/Sources/OTel/OTelAPI/OTel%2BBootstrap.swift | none |
| swift-otel durations: integer ms only (`2s` rejected); README "not an OTel instrumentation API, or general-purpose OTel SDK" | confirmed | https://raw.githubusercontent.com/swift-otel/swift-otel/1.6.1/Sources/OTel/OTelCore/OTel%2BConfiguration%2BEnvironmentVariableRepresentable.swift ; https://raw.githubusercontent.com/swift-otel/swift-otel/1.6.1/README.md | none |
| opentelemetry-swift 3.0.0 released 27 Nov, pre-release, core repo deprecated, traits introduced | confirmed | https://github.com/open-telemetry/opentelemetry-swift/releases/tag/3.0.0 | none |

Not re-checked: measured numbers (timings, span counts), `opentelemetry-swift` env-var grep, EnvironmentCarrier first-release.
