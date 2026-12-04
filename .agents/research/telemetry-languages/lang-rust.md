---
title: "Rust: OpenTelemetry crates, the tracing bridge and short-lived CLI integration"
topic: lang-rust (group telemetry-languages)
agent: deep-dive researcher, slug lang-rust
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 23
scope: >
  Crate set, version pairing, init and shutdown for a short-lived CLI and for a service, env carrier,
  loss points, and an evaluation of the fleet's single-request log export, as of 2026-12-04
  (rustc 1.100.1, opentelemetry family 0.33.1). Measured with a compiled smoke crate.
  Not covered: metrics instruments and views, the gRPC/tonic transport beyond feature names,
  per-language comparison, backend nuances, and the env-carrier spec itself (owned by the env-carrier dive).
---

# Rust: OpenTelemetry crates, the tracing bridge and short-lived CLI integration

## Contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Crates, versions, stability, pairing (conflict 11)](#1-crates-versions-stability-pairing-conflict-11)
   2. [OTLP exporter features and defaults](#2-otlp-exporter-features-and-defaults)
   3. [Minimal init and shutdown: short-lived CLI](#3-minimal-init-and-shutdown-short-lived-cli)
   4. [Service init and shutdown](#4-service-init-and-shutdown)
   5. [Measured exit latency](#5-measured-exit-latency)
   6. [How a process ends: drop, exit, panic, abort, SIGINT](#6-how-a-process-ends-drop-exit-panic-abort-sigint)
   7. [Env carrier: read, write, child](#7-env-carrier-read-write-child)
   8. [Loss points](#8-loss-points)
   9. [The fleet's one-request export versus the spec (conflict 19)](#9-the-fleets-one-request-export-versus-the-spec-conflict-19)
   10. [Decisions: OBS-12, 17, 19, 20, 22, 23, pin policy, depth file](#10-decisions)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Pin the whole `opentelemetry*` family to one exact version (`=0.33.1` as of 2026-12) and `tracing-opentelemetry` to the release whose `opentelemetry` requirement matches: `tracing-opentelemetry 0.34.0` requires `^0.33.0`, `0.33.0` requires `^0.32.0`. It is the crate that is one minor ahead, not equal (conflict 11 settled).
- Stability, 2026-12 README: Logs API/SDK/OTLP exporter/`appender-tracing` Stable; Metrics Stable; Traces API/SDK/OTLP exporter **Beta**; Context Beta; Baggage RC; Propagators Beta.
- `opentelemetry-otlp`'s default feature set pulls `reqwest-blocking-client`, `trace`, `metrics`, `logs`, `internal-logs`, `http-proto`: always set `default-features = false` and name what you need.
- A synchronous `main` needs no tokio: `SdkTracerProvider` + `with_batch_exporter` + default `reqwest-blocking-client` ran with no runtime (smoke `sdk_batch`).
- Never call `provider.force_flush()` on exit: the batch processor hardcodes a 5 s flush timeout (`span_processor.rs:693`), measured 5.0 s against a black hole. Call `shutdown_with_timeout(d)` only, and set `OTEL_EXPORTER_OTLP_TIMEOUT`/`with_timeout` to the budget.
- `shutdown_with_timeout` budgets are per provider and add up: traces plus logs at 1 s each cost 2 s against a black hole. Total exit cost = (sum of provider budgets) bounded below by the exporter timeout (default 10 s).
- In 0.33.1 `shutdown()` returns `Ok(())` even when the final export failed (observed; fix [#3793](https://github.com/open-telemetry/opentelemetry-rust/issues/3793) is in unreleased `vNext`). Never treat `Ok` as delivered.
- Dropping the provider does not flush when a global `tracing` subscriber holds a tracer: `drop`, `process::exit`, and a panicking unwind all delivered 0 spans (measured). Only an explicit `shutdown_with_timeout` delivered; under `panic = "abort"` only a panic hook does.
- A default SIGINT kills the process with no flush (exit `-2`, 0 spans): a CLI that wants Ctrl-C telemetry installs a handler that cancels work and then shuts down.
- OTLP retries are on by default since `opentelemetry-otlp 0.33.0` (3 retries, 4 attempts): `RetryPolicy::disabled()` on a CLI, or the exit path grows by backoff (refused port: 1.6 s versus 0.86 s measured).
- As of 0.33.1 no env carrier ships in Rust (`opentelemetry/src/propagation` has `composite`, `mod`, `text_map_propagator`); [#3839](https://github.com/open-telemetry/opentelemetry-rust/pull/3839) closed unmerged, [#3574](https://github.com/open-telemetry/opentelemetry-rust/pull/3574) open. Write a 10-line `Extractor`/`Injector` over a `HashMap` and use `TraceContextPropagator`.
- Inject into a child only through `Command::envs(carrier)`; never `std::env::set_var` (verified: parent env unchanged after the child run, child span parented to the parent span).
- `tokio::spawn`, `spawn_blocking` and `std::thread::spawn` all orphan the child span (new trace id); `.instrument(Span::current())`, `.in_current_span()` or `span.in_scope(..)` inside the closure fix it (measured).
- An unfiltered `opentelemetry-appender-tracing` layer exports `hyper`/`reqwest` internal events as log records, including those from its own export path: filter those targets out of the bridge layer.
- Decision: REVISE OBS-12 from a ban to a gated admission (pinned, featureless, bounded exit, ADR). The measured cost of the gated path is 7-10 ms and 3.1-3.7 MB; the unbounded failure mode, not the happy path, is what the rule must prevent.
- Decision: OBS-17/OBS-23 adopt an inherited parent by extracting `TRACEPARENT` into the root span; `run_id` stays as a per-invocation attribute and is never the cross-process key.
- Fleet note: both `ocx_telemetry` and grim's telemetry call the SDK `LogExporter::export` once with their own HTTP client; neither is a hand-built protobuf. Both disable retry and cap the deadline at 500 ms.

## Findings

### 1. Crates, versions, stability, pairing (conflict 11)

Versions fetched from the [crates.io API](https://crates.io/api/v1/crates/opentelemetry) on 2026-12-04:

| Crate | Latest | Released | Role |
|---|---|---|---|
| `opentelemetry` | 0.33.1 | 2026-10-09 | API |
| `opentelemetry_sdk` | 0.33.1 | 2026-10-09 | SDK |
| `opentelemetry-otlp` | 0.33.1 | 2026-10-09 | OTLP exporter |
| `opentelemetry-http` | 0.33.1 | 2026-10-09 | HTTP client trait |
| `opentelemetry-appender-tracing` | 0.33.1 | 2026-10-09 | `tracing` events to log records |
| `opentelemetry-semantic-conventions` | 0.33.1 | 2026-10-09 | attribute-name constants |
| `tracing-opentelemetry` | 0.34.0 | 2026-09-23 | `tracing` spans to OTel spans (separate repo) |

Previous releases: `opentelemetry` 0.33.0 (2026-09-18), 0.32.0 (2026-05-08); `tracing-opentelemetry` 0.33.0 (2026-05-18), 0.32.1 (2026-01-12).

**Pairing, settled by dependency metadata.** [`/crates/tracing-opentelemetry/0.34.0/dependencies`](https://crates.io/api/v1/crates/tracing-opentelemetry/0.34.0/dependencies) returns `opentelemetry ^0.33.0` (normal) and dev-deps `opentelemetry-otlp`, `opentelemetry_sdk`, `opentelemetry-stdout`, `opentelemetry-semantic-conventions` all `^0.33.0`; the same call for 0.33.0 returns `^0.32.0`. The [tracing-opentelemetry changelog](https://github.com/tokio-rs/tracing-opentelemetry/blob/v0.1.x/CHANGELOG.md) says "0.34.0 (2026-09-20) Upgrade to OpenTelemetry 0.33" and "0.33.0 (2026-05-18) Upgrade to OpenTelemetry 0.32". So the languages scout was right and the shifts scout wrong: **`tracing-opentelemetry` is one minor ahead of `opentelemetry`** (its 0.34 pairs with 0.33.x, its 0.33 with 0.32.x). `^0.33.0` on a 0.x crate means `>=0.33.0, <0.34.0`, so 0.34.0 also accepts 0.33.1.

Pairing check: `cargo tree -d` must list no duplicate `opentelemetry`; a mismatch compiles but spans never reach the SDK (two `Context` types).

**Stability, [README at `main`](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/README.md), 2026-12-04:**

| Component | Status |
|---|---|
| Context, Propagators, Traces API/SDK/OTLP exporter | Beta |
| Baggage | RC |
| Logs API/SDK/OTLP exporter/Appender-Tracing; Metrics API/SDK/OTLP exporter | Stable |
| Prometheus exporter | Beta |

The [OTLP changelog 0.33.1](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-otlp/CHANGELOG.md) (2026-Oct-08): "Declare the OTLP exporters for Logs and Metrics stable after the 0.33.0 release-candidate period. Tracing remains in beta." The [tracing-opentelemetry docs](https://docs.rs/tracing-opentelemetry/0.34.0/tracing_opentelemetry/) still say "some breaking changes will still occur in this crate as well" and "Logging to OpenTelemetry collectors is not supported by this crate, only traces and metrics are"; logs go through `opentelemetry-appender-tracing`.

Practical consequence: **Stable in Rust still means a 0.x crate version**; breaking API changes landed in every minor in the 0.29-0.33 range (e.g. 0.33.0 made `retry` modules private and removed `Default` on exporter typestate markers, [OTLP changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-otlp/CHANGELOG.md)). Pin exactly.

### 2. OTLP exporter features and defaults

[docs.rs features for `opentelemetry-otlp 0.33.1`](https://docs.rs/crate/opentelemetry-otlp/0.33.1/features): `default = [http-proto, internal-logs, logs, metrics, reqwest-blocking-client, trace]`. Transport and client features:

| Feature | Effect |
|---|---|
| `http-proto` | OTLP/HTTP protobuf (adds `http`, `httpdate`, `opentelemetry-http`, `prost`) |
| `http-json` | OTLP/HTTP JSON |
| `grpc-tonic` | gRPC via `tonic` (+`tokio`) |
| `reqwest-blocking-client` (default) | `opentelemetry-http/reqwest-blocking`; works without an async runtime |
| `reqwest-client` | async `reqwest` (+`tokio`) |
| `reqwest-rustls` | `reqwest` with rustls; `reqwest-rustls-webpki-roots` was removed in 0.33.0 ([changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-otlp/CHANGELOG.md)) |
| `hyper-client` | `opentelemetry-http/hyper` (+`tokio`) |
| `tls-ring`, `tls-aws-lc`, `tls-roots`, `tls-webpki-roots` | tonic TLS provider and roots |
| `gzip-http`, `zstd-http`, `gzip-tonic`, `zstd-tonic` | compression |
| `internal-logs` (default) | the crates emit `tracing` events about themselves |

Client priority when several HTTP client features are on: `reqwest-client` > `hyper-client` > `reqwest-blocking-client` ([changelog](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-otlp/CHANGELOG.md), `NoHttpClient` fix).

Defaults, read from the 0.33.1 crate source (`~/.cargo/registry`, copy of the crates.io tarball; [`exporter/mod.rs:49`](https://docs.rs/crate/opentelemetry-otlp/0.33.1/source/src/exporter/mod.rs)): export timeout `OTEL_EXPORTER_OTLP_TIMEOUT_DEFAULT = 10000` ms; `OTEL_EXPORTER_OTLP_TIMEOUT` and the per-signal variants are **milliseconds** since 0.29.0 (OTLP changelog 0.29.0: "changed from seconds to milliseconds"). `with_endpoint(..)` is used **as given**, no `/v1/<signal>` appended; only the generic `OTEL_EXPORTER_OTLP_ENDPOINT` env value gets the path appended (`exporter/http/mod.rs:762-787`, `resolve_http_endpoint`; tests at `:913-931`). Retries are on by default since 0.33.0: "exponential backoff and jitter with up to 3 retries (4 attempts total)", only for HTTP 429/502/503/504, honouring `Retry-After`; disable with `.with_retry_policy(RetryPolicy::disabled())` ([changelog 0.33.0](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-otlp/CHANGELOG.md)).

SDK defaults ([`opentelemetry_sdk-0.33.1/src/trace/span_processor.rs`](https://docs.rs/crate/opentelemetry_sdk/0.33.1/source/src/trace/span_processor.rs)): batch span processor scheduled delay 5 s (`:58`), queue 2048 (`:63`), batch 512 (`:69`), force-flush timeout hardcoded 5 s with a TODO (`:693`); log batch delay 1 s (`batch_log_processor.rs:46`), flush timeout hardcoded 5 s (`:640`). Provider `shutdown()` defaults to a 5 s timeout (`trace/provider.rs:133`, `logs/logger_provider.rs:130`).

Smallest correct dependency block for a CLI that exports spans and bridged logs over HTTP, synchronous `main`:

```toml
# Correct: exact pins, no default features, one HTTP client, lockstep versions
opentelemetry          = { version = "=0.33.1", default-features = false, features = ["trace", "logs"] }
opentelemetry_sdk      = { version = "=0.33.1", default-features = false, features = ["trace", "logs"] }
opentelemetry-otlp     = { version = "=0.33.1", default-features = false, features = ["http-proto", "reqwest-blocking-client", "trace", "logs"] }
opentelemetry-appender-tracing = { version = "=0.33.1", default-features = false }
tracing-opentelemetry  = { version = "=0.34.0", default-features = false }   # drops the `metrics` default feature
```

```toml
# Incorrect: caret ranges, default features (adds metrics, internal-logs, a blocking client you did not choose)
opentelemetry-otlp = "0.33"
opentelemetry_sdk  = "0.33"
tracing-opentelemetry = "0.34"
```

(The smoke crate itself compiled with the default `opentelemetry-otlp` set; `tracing-opentelemetry` with `default-features = false` is UNVERIFIED here, it is the `metrics` feature gate per the docs.rs page.)

### 3. Minimal init and shutdown: short-lived CLI

Source: `scratch/lang-rust/src/bin/sdk_batch.rs` (compiled, run). Shape that held in every measurement:

```rust
// Correct: sync main, batch exporter, one bounded shutdown, no force_flush
fn main() {
    let exporter = SpanExporter::builder().with_http().with_protocol(Protocol::HttpBinary)
        .with_retry_policy(RetryPolicy::disabled())      // CLI: no backoff on the exit path
        .build().expect("exporter");
    let provider = SdkTracerProvider::builder()
        .with_batch_exporter(exporter)
        .with_resource(Resource::builder().with_service_name("my-cli").build())
        .build();
    let tracer = provider.tracer("my-cli");
    tracing::subscriber::set_global_default(
        Registry::default().with(tracing_opentelemetry::layer().with_tracer(tracer))).unwrap();

    let code = run();                                     // all work, root span ended inside
    let _ = provider.shutdown_with_timeout(Duration::from_millis(500)); // drains the queue AND exports
    std::process::exit(code);
}
```

```rust
// Incorrect: force_flush has a hardcoded 5 s timeout; Drop does nothing here; Ok(()) proves nothing
let _ = provider.force_flush();            // up to 5 s per provider against a dead endpoint
provider.shutdown().unwrap();              // default 5 s, and Ok(()) is returned even on a failed export (0.33.1)
```

Why `shutdown_with_timeout` alone: with `SMOKE_SKIP_FLUSH=1` the same binary against a black hole took 2.0 s (two providers x 1 s) instead of 7.0 s (5 s flush + 1 s + 1 s) (`scratch/lang-rust/out/sdk_batch_shutdown_only.txt`, `out/matrix.txt`).

Why also set the exporter timeout: shutdown timed out with `Timeout(1s)` errors at the default 10 s exporter timeout; with `OTEL_EXPORTER_OTLP_TIMEOUT=500` the same run exits in 1.06 s and `shutdown` returns `Ok(())` (the export failed, silently). The exporter timeout is the real budget, the shutdown timeout a second ceiling.

Provider sequencing: shut down traces then logs; budgets add. A CLI with two providers (traces + log bridge) should give each `budget/2` or share one deadline.

`shutdown_with_timeout` semantics, per [docs.rs `SdkLoggerProvider`](https://docs.rs/opentelemetry_sdk/0.33.1/opentelemetry_sdk/logs/struct.SdkLoggerProvider.html): "Dropping the last reference will trigger the shutdown of the provider, ensuring that all remaining logs are flushed". That sentence is true only when no other clone lives; see section 6 for why it does not hold with a global `tracing` subscriber.

PeriodicReader (metrics): the 0.33 default `PeriodicReader` runs on its own OS thread, no runtime needed ([SDK changelog 0.28.0: "Redesigned PeriodicReader, BatchSpanProcessor, BatchLogProcessor to no longer require an async runtime"](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-sdk/CHANGELOG.md)). The runtime-bound variant `periodic_reader_with_async_runtime` captures whatever tokio runtime is ambient when `SdkMeterProvider::builder().build()` runs, not when the reader is built ([#3601](https://github.com/open-telemetry/opentelemetry-rust/issues/3601), open as of 2026-12-04, created 2026-07-21); it sits behind `experimental_metrics_periodicreader_with_async_runtime`. Do not use it. A short-lived process emitting metrics must call `shutdown_with_timeout` on the `SdkMeterProvider`, which does a final collect; UNVERIFIED by smoke test (the smoke crate has no metrics path).

### 4. Service init and shutdown

For a long-running service (UNVERIFIED by smoke test; derived from the above plus [#3589](https://github.com/open-telemetry/opentelemetry-rust/issues/3589)):

- Build providers once at startup, keep the `SdkTracerProvider`/`SdkLoggerProvider`/`SdkMeterProvider` in `main` (or a guard struct with `Drop`), register `global::set_tracer_provider` only if library code uses the global API.
- Use the default thread-based batch processors (no `rt-tokio`). The async-runtime variants ignored the `timeout` argument of `shutdown_with_timeout` ([#3589](https://github.com/open-telemetry/opentelemetry-rust/issues/3589): "never read the `timeout` parameter, which is literally named `_timeout`"; closed `completed` 2026-07-10 by a maintainer pointing at the runtime redesign tracked in #2643).
- Shutdown on SIGTERM: stop accepting work, `await` in-flight tasks, then `shutdown_with_timeout` on each provider from a normal (non-signal-handler) context. In an `async fn`, call the blocking shutdown inside `tokio::task::spawn_blocking`: it joins the worker thread and, for the blocking `reqwest` client, blocks on I/O.
- Sample instead of exporting everything: `ParentBased(TraceIdRatioBased)` is the spec default pairing; 0.33.1 added `Sampler::parent_based(root)` with all five branches configurable ([SDK changelog 0.33.1](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-sdk/CHANGELOG.md)).

### 5. Measured exit latency

Environment: WSL2 Linux 6.8, `rustc 1.100.1 (20ddd0171 2026-11-25)`, `cargo 1.100.1`, release profile (no LTO, no strip), crates as pinned above, Collector `otelcol-contrib 0.166.0` with the `file` exporter in a container on `127.0.0.1:28318`. Black hole = a local TCP listener that accepts and never replies (`scratch/lang-rust/blackhole.py`, port 28999); refused = unused loopback port 28998. Wall time via `date +%s%N`, median of 3 (`scratch/lang-rust/run-matrix.sh`, output `out/matrix.txt`). Each SDK run emits 2 spans and 1 bridged log, one `service.name` each.

| Binary (release) | Size (bytes) | Collector up | Black hole | Refused |
|---|---|---|---|---|
| `baseline` (no telemetry) | 450,640 | 3 ms | | |
| `hand_built` (no SDK, JSON over `TcpStream`, 500 ms deadline) | 491,448 | 4 ms | 508 ms | 2 ms |
| `sdk_batch`, `force_flush` + `shutdown_with_timeout(1s)`, retry default | 4,110,680 | 14 ms | **7,015 ms** | 1,613 ms |
| same, retry off (spans only; the log exporter keeps default retry) | | 11 ms | 7,016 ms | 857 ms |
| same + `OTEL_EXPORTER_OTLP_TIMEOUT=500` | | 11 ms | 1,059 ms | 835 ms |
| `sdk_simple` (`SimpleSpanProcessor`, spans only) | 3,606,504 | 10 ms | **20,019 ms** | 1,733 ms |
| `sdk_simple` + `OTEL_EXPORTER_OTLP_TIMEOUT=500` | | 9 ms | 1,010 ms | 836 ms |
| `sdk_batch`, shutdown only (no `force_flush`), 1 s, timeout default | | 5 ms in-process | 2,002 ms in-process | 1,879 ms in-process |
| `sdk_batch`, shutdown only, timeout 500 | | | 1,013 ms in-process | 829 ms in-process |

Reading: (1) on the happy path the SDK costs 7-11 ms and 3.2-3.7 MB over baseline; `hand_built` costs about 1 ms and 41 KB. (2) The unbounded failure mode is the problem: `SimpleSpanProcessor` exports synchronously on every span end, so 2 spans x the 10 s default timeout = 20 s. (3) `hand_built` stays at its 500 ms deadline by construction. (4) A refused connection is not instant for the SDK because of retry backoff (default 1.6 s, off 0.86 s; the residual comes from the log exporter that this run did not set to `disabled`, a harness gap, not a finding). Raw: `scratch/lang-rust/out/{matrix.txt,sdk_batch_shutdown_only.txt,sdk_simple_down.txt}`.

Compile cost: first build of the smoke crate, 139 unique crates in `cargo tree -e normal`, 40 s release build on this host (`cargo build --release`, cold registry cache).

### 6. How a process ends: drop, exit, panic, abort, SIGINT

Program `scratch/lang-rust/src/bin/exit_modes.rs`; batch exporter, collector up, spans counted in the Collector file (`out/exit_modes.txt`). "release" = unwind, "abort" = `[profile.abort] panic = "abort"`.

| Ending | release (unwind) | abort profile |
|---|---|---|
| fall off `main`, no shutdown call (implicit Drop) | 0 spans | 0 spans |
| `provider.shutdown_with_timeout(2s)` | 1 | 1 |
| `std::process::exit(0)` without shutdown | 0 | 0 |
| `panic!` with no handling (exit 101 / 134) | 0 | 0 |
| `catch_unwind` + shutdown + `resume_unwind` | **1** | 0 (nothing to catch) |
| panic hook that calls `shutdown_with_timeout` | 1 | **1** |
| default SIGINT (exit `-2`) | 0 | not run |

Why Drop did nothing: the global `tracing` subscriber owns a `tracer` that keeps the provider's inner state alive for the whole process, and statics are never dropped, so "dropping the last reference" ([docs.rs](https://docs.rs/opentelemetry_sdk/0.33.1/opentelemetry_sdk/logs/struct.SdkLoggerProvider.html)) never occurs. This is measured behaviour; the cause is inferred, not read from source.

The fleet context matters: `ocx` deliberately does not set `panic = "abort"` because 13 sites `resume_unwind` task panics (`/home/mherwig/dev/ocx-sh/ocx/Cargo.toml:35-37`); `grim`'s `panic = "abort"` appears only on the `shim` and `hook` profiles (`/home/mherwig/dev/grimoire-rs/grimoire/Cargo.toml:195,202`). A panic hook is the only mechanism that works in both modes, but a hook running a network shutdown inside a panic is risky (deadlock if the panic came from the exporter thread); bound it with `shutdown_with_timeout` as in the test.

SIGINT: no handler means the default disposition ends the process immediately. Test with `subprocess.Popen` + `send_signal(SIGINT)` (a first attempt via shell `&` was invalid because background jobs ignore SIGINT; discarded). Rule: if a CLI cares about telemetry on Ctrl-C it installs a handler (`ctrlc` crate or `tokio::signal`), unwinds normal control flow, then shuts down. UNVERIFIED: Windows behaviour (`CTRL_C_EVENT`); the user's Windows host was not used.

### 7. Env carrier: read, write, child

**No SDK ships a carrier in Rust (as of 0.33.1).** `opentelemetry/src/propagation` contains `composite.rs`, `mod.rs`, `text_map_propagator.rs`; `opentelemetry-sdk/src/propagation` contains `baggage.rs`, `mod.rs`, `trace_context.rs` (GitHub contents API, 2026-12-04; `opentelemetry-sdk/src/resource/env.rs` is `OTEL_RESOURCE_ATTRIBUTES`, unrelated). Attempts: [#3839](https://github.com/open-telemetry/opentelemetry-rust/pull/3839) (`propagation::env`, feature `experimental_propagation_env_carrier`, changed the `Extractor` trait to `Cow<'_, str>`) was closed unmerged 2026-10-30 in favour of [#3574](https://github.com/open-telemetry/opentelemetry-rust/pull/3574) (`EnvVarExtractor::from_fields`/`from_os_entries`, `EnvVarInjector`, feature `otel_unstable`), which is **open, with merge conflicts, waiting on reviewers, last dashboard refresh 2026-11-24**. Issue [#3840](https://github.com/open-telemetry/opentelemetry-rust/issues/3840) closed as duplicate. Settles Rust's half of scout conflict 3: no Rust SDK or `tracing` layer reads `TRACEPARENT` on its own; spec issue [#5398](https://github.com/open-telemetry/opentelemetry-specification/issues/5398) (automatic extraction, parent versus link) is open, updated 2026-12-01.

The [carrier spec page](https://opentelemetry.io/docs/specs/otel/context/env-carriers/), fetched 2026-12-04, says `Status: Stable`, key normalization "replace every character that is not an ASCII letter, digit, or underscore (`_`) with an underscore (`_`)", "Language implementations MUST NOT spawn child processes as part of environment variable context propagation" (a rule for the SDK, not for the application: the app spawns the child, the SDK must not), and "Applications avoid modifying context-related environment variables in the environment in which the parent process exists." (Conflicts 1 and 2 are owned by the env-carrier dive; these quotes are offered as corroboration.)

Working carrier, `scratch/lang-rust/src/lib.rs`:

```rust
// Correct: snapshot, upper-cased keys, injector never touches std::env
pub struct EnvCarrier(pub HashMap<String, String>);
impl EnvCarrier {
    pub fn from_process() -> Self { Self(std::env::vars().map(|(k, v)| (k.to_ascii_uppercase(), v)).collect()) }
    pub fn empty() -> Self { Self(HashMap::new()) }
}
impl Extractor for EnvCarrier {
    fn get(&self, key: &str) -> Option<&str> { self.0.get(&key.to_ascii_uppercase()).map(String::as_str) }
    fn keys(&self) -> Vec<&str> { self.0.keys().map(String::as_str).collect() }
}
impl Injector for EnvCarrier {
    fn set(&mut self, key: &str, value: String) { self.0.insert(key.to_ascii_uppercase(), value); }
}
```

Note: if `#3839`'s `Cow` change ever lands the `Extractor::get` signature changes; pin and expect a one-line fix. The simple upper-casing is enough for `traceparent`/`tracestate`/`baggage`; apply the spec's non-alphanumeric normalisation (`x-b3-traceid` to `X_B3_TRACEID`) if you add B3.

Read parent, set on the root span (`tracing-opentelemetry`'s `OpenTelemetrySpanExt::set_parent`, which returns a `Result`; the error type is documented in the [crate docs](https://docs.rs/tracing-opentelemetry/0.34.0/tracing_opentelemetry/)):

```rust
let parent_cx = TraceContextPropagator::new().extract(&EnvCarrier::from_process());
let root = tracing::info_span!("cli.run");
let _ = root.set_parent(parent_cx);   // must run before the span is entered or has children
```

Write into a child, never the parent env:

```rust
let mut carrier = EnvCarrier::empty();
TraceContextPropagator::new().inject_context(&tracing::Span::current().context(), &mut carrier);
Command::new(exe).arg("child").envs(carrier.0.iter()).status()?;      // correct
// Incorrect: std::env::set_var("TRACEPARENT", ..) mutates the parent (unsafe in edition 2024, racy)
```

Run: a parent shell sets `TRACEPARENT=00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01`. The Collector file (`scratch/lang-rust/out/telemetry.jsonl`) shows all four binaries on trace `0af76519...`: `smoke-batch` `cli.run` has parent `b7ad6b7169203331` (the shell's span id); `smoke-child` `cli.run` (span `fa3c521c4d091842`) has parent `af0ee5cc5e0a27e4`, which is the `smoke-batch` `cli.run` span id; the parent process's env still reads `TRACEPARENT=...b7ad6b7169203331...` after the child ran (stderr `parent_env_traceparent_after`). Bridged logs emitted inside the span carried `traceId` `0af76519...` and the active span id. `hand_built` and `sdk_simple` also parent to `b7ad6b7169203331` (`hand_built` parses the header by hand).

Hand-parsing rule: version `00`, 32+16 lowercase hex, reject all-zero ids; an invalid value means "no parent", never an error. The SDK's `TraceContextPropagator` is the better parser: 0.33.1 changed it to follow W3C Trace Context Level 2 `tracestate` rules ([#3778](https://github.com/open-telemetry/opentelemetry-rust/issues/3778), changelog 0.33.1), and issue [#3822](https://github.com/open-telemetry/opentelemetry-rust/issues/3822) (open) reports it still accepts `traceparent` values that violate Level 2.

### 8. Loss points

| Loss point | Evidence | Fix |
|---|---|---|
| `tokio::spawn`, `spawn_blocking`, `std::thread::spawn` orphan the span | measured, `out/async_loss.txt`: plain forms give a new trace id; `.instrument`, `.in_current_span()`, `span.in_scope` inside the closure keep `parent_is_root=true` | wrap every spawn (OBS-19) |
| `force_flush` hardcoded 5 s | `span_processor.rs:693`, `batch_log_processor.rs:640` (TODO comments); 5.0 s measured | do not call it; use `shutdown_with_timeout` |
| `shutdown_with_timeout` ignored the timeout in the async-runtime variants | [#3589](https://github.com/open-telemetry/opentelemetry-rust/issues/3589) (closed 2026-07-10) | use the thread-based processors (default) |
| Final export error returned as success | [#3793](https://github.com/open-telemetry/opentelemetry-rust/issues/3793) (opened 2026-10-15, closed 2026-10-22; "Fixed `BatchSpanProcessor` and `BatchLogProcessor` shutdown reporting success when exporting the final queued telemetry failed", SDK changelog `vNext`, unreleased at 0.33.1); observed `Ok(())` with a black hole | do not use `Ok` as proof; after the fix, log `Err` at debug |
| Flush race: item enqueued just before `force_flush`/`shutdown` could be missed | [#3453](https://github.com/open-telemetry/opentelemetry-rust/issues/3453), fixed (SDK changelog 0.33.0, "(#3453)": counter incremented before enqueue) | require SDK `>=0.33.0` (the `=0.33.1` pin satisfies it) |
| Panicking observable-metric callback disables collection for the process | [#3640](https://github.com/open-telemetry/opentelemetry-rust/issues/3640) (closed 2026-10-08); 0.33.1 only adds a one-time internal error diagnostic and documents the contract, it does not make collection panic-safe | callbacks must not panic: no `unwrap`, no locks that may poison |
| Wrong-runtime `PeriodicReader` | [#3601](https://github.com/open-telemetry/opentelemetry-rust/issues/3601) open | use the default thread-based reader |
| Telemetry feedback: bridge exports the HTTP stack's own events | measured: unfiltered bridge exported `hyper`/`reqwest` events (`checkout dropped for ("http", 127.0.0.1:28318)`, `connection is ready`, ...) as log records; `SMOKE_FILTER=on` removed them | `.with_filter(filter_fn(|m| !["hyper","hyper_util","reqwest","h2","tonic","tower","opentelemetry"].iter().any(\|p\| m.target().starts_with(p))))` on the bridge layer. The batch worker enters `Context::enter_telemetry_suppressed_scope()` (`span_processor.rs:574`), but that does not cover events emitted on other threads |
| Log records created outside a span get no `trace_id` | observed: records without span context had empty `traceId` | emit under the root span |
| Default retry backoff on the exit path | [OTLP changelog 0.33.0](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-otlp/CHANGELOG.md); 1.6 s vs 0.86 s measured | `RetryPolicy::disabled()` in CLIs |

### 9. The fleet's one-request export versus the spec (conflict 19)

Both exporters are **not hand-built wire encoders**; they mint SDK `SdkLogRecord`s and call `LogExporter::export` once:

- ocx: `/home/mherwig/dev/ocx-sh/ocx/crates/ocx_telemetry/src/export.rs:1-8` ("The crate's processors, its worker threads and its default transport are never used"), builder at `:170-181` (`with_http`, `with_endpoint`, `Protocol::HttpBinary`, `with_timeout(destination.timeout)`, `RetryPolicy::disabled()`, `with_http_client(client)`), one `export` at `:183-186`, outer deadline via `tokio::time::timeout(timeout, &mut task)` then `task.abort()` at `:118-130`. Default deadline 500 ms (`destination.rs:382`, `:400`), env `OTEL_EXPORTER_OTLP_*` timeout read at `:314-333`.
- grim: `/home/mherwig/dev/grimoire-rs/grimoire/src/telemetry/export.rs:1-8,55-67` (same builder; a no-op `LogProcessor` collects records in memory, `shutdown_with_timeout` is `Ok(())` at `:131`), default timeout `DEFAULT_TIMEOUT = 500 ms` (`config.rs:84`), `tokio::time::timeout(export_config.timeout, export::send(..))` at `/home/mherwig/dev/grimoire-rs/grimoire/src/telemetry.rs:369`, base URL gets `/v1/logs` appended by grim itself (`config.rs:135-146`, matching the crate's own behaviour that `with_endpoint` is not rewritten).
- Pins: `grimoire/Cargo.toml:132-135` `=0.33.1`, `default-features = false`, features `logs` / `http-proto` only; test `opentelemetry_dependencies_stay_pinned_and_featureless` enforces it (`telemetry.rs:665-704`). ocx: workspace entries, `ocx_telemetry/Cargo.toml` comments reference `.claude/artifacts/adr_otel_telemetry.md`.

Against the spec and 0.33.1: OTLP/HTTP says to retry on 429/502/503/504; the fleet turns that off deliberately (comment at `ocx export.rs:174`) and the 0.33.0 retry defaults would otherwise be on. The Stable status of the Logs exporter (README, 2026-12) means the pattern relies on stable types; the pins are still needed because a 0.x minor can break `LogBatch`/`LogExporter::set_resource`, which these two files call. They use `opentelemetry-http` `HttpClient` for a custom client, which keeps `reqwest` TLS (embedded roots, proxy rules, SSRF guard) under the fleet's own control: that is the justification that survives, not startup cost.

Smoke-test counterpart: `hand_built` (zero crates, JSON, 41 KB over baseline, 500 ms cap) versus the fleet's pattern (SDK types, own client, 500 ms cap, retries off). The fleet pattern is correct under the pinned versions; a truly hand-built path carries the encoding risk (JSON field names, `traceId` as hex, nanosecond strings) with no crate to track the spec. Not measured: protobuf encoding size and the cost of `opentelemetry-proto` in the fleet binaries (UNVERIFIED).

### 10. Decisions

**OBS-12 (`No opentelemetry* dependency in a short-lived CLI`, `docs-and-tracing.md:133`): REVISE, do not keep, do not retire.** Evidence against keeping: ocx and grim already depend on four `=0.33.1` crates with a recorded ADR; the happy-path cost is 7-11 ms and 3.2-3.7 MB (this section 5); the OTLP Logs and Metrics exporters are Stable. Evidence against retiring: the unbounded failure cost is 7 s to 20 s (section 5), the crates are 0.x with a breaking change per minor, and `Ok(())` from shutdown is unreliable (section 8). New shape: permitted when (a) the whole `opentelemetry*` family is pinned `=` with `default-features = false` and a manifest test enforces it, (b) the exit path has a measured bound (exporter timeout and shutdown budget, no `force_flush`, retries disabled, `SimpleSpanProcessor` banned), (c) an ADR records the reason (custom transport, or span export), (d) a test proves the process exits within the budget against a black hole.

**OBS-17 / OBS-23 (root span, `run_id`) adopting an inherited parent:** the root span becomes a child of `TRACEPARENT` when one is set and valid; `run_id` remains a per-invocation attribute (it identifies this process, not the pipeline). The `trace_id` is the cross-process key; add a span `Link` rather than parent when the inherited context is from a different logical operation (spec issue #5398 is still undecided on parent versus link, so default to parent and document). Without a parent the root generates its own `trace_id`. Never put `run_id` into the trace id.

**OBS-19:** keep; extend verification and text to `spawn_blocking` and `std::thread::spawn` (measured to orphan, section 8). **OBS-20:** keep; add that `opentelemetry-semantic-conventions 0.33.1` constants are acceptable but optional (exact pin, one version of the crate: constants renamed across releases, the crate's versions 0.32.0, 0.32.1, 0.33.0, 0.33.1 all exist within 2026), and the fleet's own shared constants module remains the single source. **OBS-22:** keep and widen: redaction applies to `url.full` in spans, to bridged log bodies, and to baggage; the unfiltered bridge shows the HTTP stack's own debug lines can carry the endpoint host (`("http", 127.0.0.1:28318)`), so filter first.

**Pin policy for 0.x crates:** one `[workspace.dependencies]` block; every `opentelemetry*` crate `=X.Y.Z` with the same version; `tracing-opentelemetry` `=` the release whose `opentelemetry` requirement equals that minor (table in section 1); a manifest test that rejects `^`/`~`/bare versions and default features (the fleet already has one: `grimoire telemetry.rs:665`); bump all together in one PR, run the smoke path, `cargo tree -d | grep opentelemetry` empty. Re-check on every release: the Rust SDK publishes a breaking change in roughly every minor (0.30 to 0.33 in 2025-05 to 2026-09).

**Contents of the Rust depth file** (the rule file the AI loads for Rust telemetry): crate and feature block (section 2), the bounded-exit init (section 3), exit-mode table (section 6), env carrier snippet and child injection (section 7), loss-point table (section 8), pin policy, and the OBS-12 admission checklist. Leave metrics, service graceful shutdown (section 4, UNVERIFIED), and gRPC out of v1.

## Normative guidance candidates

1. **Rule:** Pin every `opentelemetry*` crate with `=X.Y.Z`, the same X.Y.Z for all, `default-features = false`. **Why:** 0.x minors break the API; defaults add `metrics`, `internal-logs`, a blocking client. **Verify:** `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -E '^opentelemetry[-_a-z]* *= *("[^=]|\{ *version *= *"[^=])'` returns nothing; `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -E '^opentelemetry[-_a-z]* *=' ` lines without `default-features = false` flagged.
2. **Rule:** `tracing-opentelemetry` is pinned to the release whose `opentelemetry` requirement matches the pinned minor (0.34.0 for 0.33.x; 0.33.0 for 0.32.x). **Why:** a mismatch compiles but links two `Context` types and spans never export. **Verify:** `cargo tree -d | grep -E '^opentelemetry '` is empty.
3. **Rule:** Do not call `force_flush()` on the exit path; call `shutdown_with_timeout(d)` on each provider with `d` derived from one total budget. **Why:** hardcoded 5 s flush timeout (`span_processor.rs:693`), measured 5 s; budgets add across providers. **Verify:** `git ls-files -z '*.rs' | xargs -0 -r grep -nE '\.force_flush\(\)'` outside tests returns nothing; each `shutdown(` has a `_with_timeout` form.
4. **Rule:** A CLI sets the exporter timeout (`with_timeout` or default `OTEL_EXPORTER_OTLP_TIMEOUT`) to the exit budget and `RetryPolicy::disabled()`. **Why:** default 10 s, retries on by default since 0.33.0 (measured 7 s and 20 s tails). **Verify:** `grep -nE 'with_retry_policy\(RetryPolicy::disabled\(\)\)'` in the exporter builder; a test running the binary against a non-responding local listener asserts exit under budget + 250 ms.
5. **Rule:** Never use `SimpleSpanProcessor`/`with_simple_exporter` in a process that exports over the network. **Why:** a blocking export per span end, 2 spans = 20 s measured. **Verify:** `git ls-files -z '*.rs' | xargs -0 -r grep -nE 'with_simple_exporter|SimpleSpanProcessor'` shows only in-memory exporters under `#[cfg(test)]`.
6. **Rule:** Never read `Ok(())` from `shutdown`/`force_flush` as delivery; treat export as best effort and surface at most a `debug` line. **Why:** 0.33.1 returns `Ok` when the final export failed (#3793, fixed unreleased). **Verify:** reading heuristic: no code asserts delivery from the shutdown result; test uses a collector file or counting listener instead.
7. **Rule:** Run `shutdown_with_timeout` on every exit path the program owns: normal return, error return, `process::exit` callers, signal handler. **Why:** Drop, `process::exit`, unwinding panic and SIGINT all lost the spans (measured). **Verify:** `git ls-files -z '*.rs' | xargs -0 -r grep -nE 'process::exit\('` each preceded by a shutdown call; a test per ending in section 6 shape.
8. **Rule:** If the binary builds with `panic = "abort"`, flush from a panic hook; if it unwinds, `catch_unwind` + shutdown + `resume_unwind` is acceptable. **Why:** the only table rows that delivered. **Verify:** `grep -n 'panic *= *"abort"' Cargo.toml` then require `set_hook` in the same crate.
9. **Rule:** Extract the parent from `TRACEPARENT` with `TraceContextPropagator` over an env `Extractor`, call `set_parent` on the root span before entering it, and treat an invalid value as no parent. **Why:** no Rust SDK reads the env carrier (`#3574` open, 2026-12). **Verify:** `grep -nE 'TraceContextPropagator' ` plus `set_parent`; a test sets `TRACEPARENT` and asserts the exported root `parentSpanId`.
10. **Rule:** Inject a child context only with `Command::envs`/`Command::env`; never `std::env::set_var` for `TRACEPARENT`, `TRACESTATE` or `BAGGAGE`. **Why:** the spec says applications avoid modifying the parent's environment; `set_var` is `unsafe` in edition 2024 and racy. **Verify:** `git ls-files -z '*.rs' | xargs -0 -r grep -nE 'set_var\(.*(TRACEPARENT|TRACESTATE|BAGGAGE)'` returns nothing.
11. **Rule:** Every `tokio::spawn`, `spawn_blocking` and `std::thread::spawn` from inside a span carries the span: `.instrument(Span::current())`, `.in_current_span()`, or `span.in_scope` inside the closure. **Why:** measured orphaning of all three. **Verify:** `git ls-files -z '*.rs' | xargs -0 -r grep -nE '(tokio::)?(task::)?(spawn|spawn_blocking)\(|thread::spawn\('` each line wrapped; a test with an in-memory exporter asserts `parent_is_root`.
12. **Rule:** The `opentelemetry-appender-tracing` layer carries a filter dropping targets `hyper`, `hyper_util`, `reqwest`, `h2`, `tonic`, `tower`, `opentelemetry`. **Why:** the export stack's own events were exported as logs (measured). **Verify:** `grep -n 'OpenTelemetryTracingBridge' -A3` shows `with_filter`; a test counts bridged records for an idle run and expects only application records.
13. **Rule:** Use the default thread-based processors and readers; never enable `rt-tokio`/`experimental_*async_runtime` features. **Why:** #3589, #3601. **Verify:** `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -nE 'rt-tokio|async_runtime'` returns nothing.
14. **Rule:** Observable-metric callbacks never panic and hold no poisonable lock. **Why:** a panic permanently disables collection (#3640). **Verify:** reading heuristic: callback bodies contain no `unwrap`/`expect`/indexing; clippy `unwrap_used` denied in the callback module.
15. **Rule:** A short-lived CLI that does not need spans uses the fleet single-export pattern (one `LogExporter::export`, own `HttpClient`, 500 ms deadline outer and inner, retries off) or no SDK at all; it never builds a `BatchSpanProcessor` for a usage ping. **Why:** 1-4 ms versus 11-14 ms and 3.7 MB, with a hard cap by construction. **Verify:** `grep -nE 'tokio::time::timeout|with_timeout'` on the export path; deadline test against a black hole.
16. **Rule:** OBS-12 admission checklist: a new `opentelemetry*` line in a CLI manifest needs an ADR link beside it and a manifest-pin test. **Why:** replaces the ban with a gate. **Verify:** `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -nE '^opentelemetry'` each preceded by a comment containing `adr_`.
17. **Rule:** `run_id` is an attribute on the root span and never replaces or derives the trace id; with a valid inherited `TRACEPARENT` the process emits spans on that trace. **Why:** the trace id is the cross-process key. **Verify:** root span has `run_id` field; root `parentSpanId` equals the inherited span id in the TRACEPARENT test.
18. **Rule:** After upgrading any `opentelemetry*` crate re-run the smoke test (exit latency with a black hole, parent continuity, drop/panic table). **Why:** shutdown semantics changed within the last releases (#3453 in 0.33.0, #3589 closed 2026-07, #3793 unreleased). **Verify:** the test exists in CI and its budget assertion is not `ignore`d.

## AI-agent angle

| What an LLM gets wrong | Why it compiles | Smallest check |
|---|---|---|
| `opentelemetry-otlp = "0.2x"`/`"0.33"` caret pins and `tracing-opentelemetry` at the same number as `opentelemetry` | cargo resolves some version | Rule 1-2: `cargo tree -d`, grep for non-`=` pins |
| `opentelemetry_otlp::new_pipeline().tracing().install_batch(runtime::Tokio)` and `opentelemetry::global::shutdown_tracer_provider()` (pre-0.28 pipeline API, removed) | does not compile on 0.33; the model "fixes" it by downgrading crates | `cargo check` with `=0.33.1`; grep `new_pipeline\|install_batch\|shutdown_tracer_provider` |
| `TracerProvider` and `LoggerProvider` type names (renamed `SdkTracerProvider`, `SdkLoggerProvider`) and `rt-tokio`-based `with_batch_exporter(exporter, Tokio)` | old signatures | grep for `, runtime::Tokio` |
| Relying on `Drop` or `global::shutdown_tracer_provider()` to flush; ending with `process::exit` | compiles and runs, exports nothing (measured) | Rule 7 table test |
| `provider.force_flush(); provider.shutdown()` as "belt and braces" | looks like diligence; costs 5 s + 5 s offline | Rule 3 grep |
| `#[tokio::main]` added "because OTLP needs tokio" | harmless but forces runtime start into every CLI invocation; the blocking client needs none | `grep -n 'tokio::main'` in a CLI that has no async work |
| `std::env::set_var("TRACEPARENT", ..)` to hand context to a child | compiles in edition 2021, `unsafe` in 2024 | Rule 10 grep |
| `tokio::spawn(async { ... })` inside an instrumented fn, `spawn_blocking`, `thread::spawn` | compiles, silently orphans | Rule 11 grep and test |
| Assuming the SDK reads `TRACEPARENT` | true in some other SDKs' docs, false for Rust | Rule 9 test setting `TRACEPARENT` |
| `with_endpoint("http://host:4318")` then expecting `/v1/traces` appended | works for the env var, not for the builder method | request log of the Collector shows `POST /`; check path |
| Omitting `RetryPolicy::disabled()` because the model learned the pre-0.33 default of no retry | compiles | Rule 4 grep |
| Calling the Stable Logs exporter proof the whole crate set is stable | the README table is per component | read the README table; traces stay Beta |

## Contested / evolving

- **Env carrier API in Rust** (as of 2026-12-04): #3574 open, `experimental`/`otel_unstable` feature, trait signature question (`Cow`) unresolved; expect an unstable carrier in 0.34 or later and revisit the hand-written carrier then. The spec page is `Stable` but the Rust implementation is not; automatic extraction at process start is undecided (#5398, updated 2026-12-01).
- **`shutdown` result semantics:** `Ok` after a failed final export in 0.33.1; fixed on `main` (#3793, #3791), arrives with the next release; code that currently ignores the result will start seeing `Err` there.
- **Traces Beta:** Traces SDK and OTLP trace exporter remain Beta while Logs and Metrics became Stable in 0.33.1; whether traces are declared Stable in 0.34 is UNVERIFIED (no source).
- **Async-runtime processors:** the maintainers closed #3589 pointing at #2643 (runtime trait redesign); direction is away from `Runtime`-parameterised processors, toward own-thread ones. #3601 shows the experimental reader is still defective.
- **Random trace-id flag:** `vNext` adds `TraceFlags::RANDOM` and makes `TraceContextPropagator` propagate `random-trace-id`; `IdGenerator::is_random()` is a breaking addition for custom generators (SDK changelog vNext). Relevant to sampling consistency across processes.
- **SemConv crate churn:** `opentelemetry-semantic-conventions` shipped 0.32.0, 0.32.1, 0.33.0, 0.33.1 inside 2026; attribute constant names are versioned by crate release, not by semconv version, so a bump can rename constants.
- **Whether the ban or the gate (OBS-12) is right** depends on whether the CLI needs span export or only a usage ping: the usage-ping case is served by the single-export pattern, the span case needs the bounded SDK path. Trend: the fleet moved from no OTel to a pinned, featureless OTel in 2026.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://crates.io/api/v1/crates/tracing-opentelemetry (and `/opentelemetry`, `/opentelemetry_sdk`, `/opentelemetry-otlp`, `/opentelemetry-http`, `/opentelemetry-appender-tracing`, `/opentelemetry-semantic-conventions`) | Crate metadata, version list and release dates (primary) | fetched 2026-12-04 | Exact versions and dates |
| https://crates.io/api/v1/crates/tracing-opentelemetry/0.34.0/dependencies and `/0.33.0/dependencies` | Dependency requirements (primary) | 2026-12-04 | Settles the pairing conflict |
| https://crates.io/api/v1/crates/opentelemetry-otlp/0.33.1/dependencies (and `opentelemetry_sdk`, `opentelemetry-appender-tracing`) | Dependency requirements (primary) | 2026-12-04 | Optional dependency graph per feature |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/README.md | Project status table (primary) | main, 2026-12-04 | Stability per signal |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-sdk/CHANGELOG.md | SDK changelog (primary) | vNext, 0.33.1 (2026-Oct-08), 0.33.0 (2026-Sep-18) | Shutdown fixes, flush race, runtime redesign |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-otlp/CHANGELOG.md | OTLP exporter changelog (primary) | 0.33.1, 0.33.0 | Retry-on-by-default, Logs/Metrics Stable, endpoint and compression changes |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry/CHANGELOG.md | API changelog (primary) | vNext | Baggage and propagator behaviour changes |
| https://docs.rs/crate/opentelemetry-otlp/0.33.1/features | Cargo feature graph (primary) | 0.33.1 | Default features and client choices |
| https://docs.rs/opentelemetry_sdk/0.33.1/opentelemetry_sdk/logs/struct.SdkLoggerProvider.html | Provider docs (primary) | 0.33.1 | Drop and shutdown wording |
| https://docs.rs/tracing-opentelemetry/0.34.0/tracing_opentelemetry/ | Crate docs (primary) | 0.34.0 | Stability warnings, `set_parent` error type, logs not supported |
| https://github.com/tokio-rs/tracing-opentelemetry/blob/v0.1.x/CHANGELOG.md | tracing-opentelemetry changelog (primary) | 0.34.0 (2026-09-20), 0.33.0 (2026-05-18) | Which OTel version each release targets |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-appender-tracing/README.md | Appender README (primary) | main | Confirms it documents no loop-filter guidance (measured separately) |
| https://github.com/open-telemetry/opentelemetry-rust/issues/3453 | Flush/shutdown race (primary) | 2026-04 to 2026-07, closed | Loss point, fixed in 0.33.0 |
| https://github.com/open-telemetry/opentelemetry-rust/issues/3589 | `shutdown_with_timeout` timeout ignored (primary) | 2026-07, closed completed | Why not to use async-runtime processors |
| https://github.com/open-telemetry/opentelemetry-rust/issues/3601 | Wrong-runtime periodic reader (primary) | 2026-07-21, open | Wrong-runtime failure mode |
| https://github.com/open-telemetry/opentelemetry-rust/issues/3640 | Panicking observable callback (primary) | 2026-08 to 2026-10, closed | Silent loss of all metrics |
| https://github.com/open-telemetry/opentelemetry-rust/issues/3793 | Shutdown discards export errors (primary) | 2026-10-15 to 2026-10-22 | `Ok(())` after a failed export |
| https://github.com/open-telemetry/opentelemetry-rust/pull/3839 and https://github.com/open-telemetry/opentelemetry-rust/issues/3840 | Env carrier proposal, closed (primary) | 2026-10-30 | Rust has no env carrier |
| https://github.com/open-telemetry/opentelemetry-rust/pull/3574 | Env var propagators PR, open (primary) | refreshed 2026-11-24 | Current direction for a Rust env carrier |
| https://opentelemetry.io/docs/specs/otel/context/env-carriers/ | Env carrier spec (primary) | fetched 2026-12-04 | Status Stable, normalization, no mutate parent env |
| https://github.com/open-telemetry/opentelemetry-specification/issues/5398 | Automatic env extraction (primary) | 2026-10-30, open | Whether SDKs should read the env themselves |
| https://docs.rs/crate/opentelemetry_sdk/0.33.1/source/src/trace/span_processor.rs and https://docs.rs/crate/opentelemetry-otlp/0.33.1/source/src/exporter/mod.rs (read from the local crates.io tarball) | SDK and exporter source (primary) | 0.33.1 | Hardcoded 5 s flush timeout, 10 s default exporter timeout, endpoint resolution |
| `/home/mherwig/dev/ocx-sh/ocx/crates/ocx_telemetry/src/export.rs`, `/home/mherwig/dev/grimoire-rs/grimoire/src/telemetry/export.rs` | Fleet exporters (read-only) | 2026-12 | Pattern under evaluation |
| `scratch/lang-rust/` (this directory's `scratch/lang-rust`: `Cargo.toml`, `src/`, `out/`, `run-matrix.sh`, `collector.yaml`) | Smoke crate, scripts, captured output | 2026-12-04 | Reproduces every measurement; build with `CARGO_TARGET_DIR=~/.cache/research-lang/telemetry-tools/target-rust cargo build --release` |

Smoke environment: `rustc 1.100.1 (20ddd0171 2026-11-25)`, `cargo 1.100.1 (3acc79c0c 2026-11-05)`, `otelcol-contrib 0.166.0` (`otel/opentelemetry-collector-contrib:latest` as pulled 2026-12-04), crates `opentelemetry`, `opentelemetry_sdk`, `opentelemetry-otlp`, `opentelemetry-appender-tracing`, `opentelemetry-semantic-conventions` `=0.33.1`, `tracing-opentelemetry =0.34.0`, `tracing 0.1`, `tracing-subscriber 0.3`, `tokio 1`.
