---
title: "Flush, exit budget and processor choice for short-lived processes"
topic: telemetry-runtime / exit-and-flush
agent: deep-dive researcher (telemetry program, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 31
scope: >
  What a short-lived process (CLI command, CI step, test run, batch job) must do so telemetry
  leaves before exit without delaying, failing or polluting the tool, contrasted with a
  long-running service. Covers spec rules, per-SDK flush/shutdown APIs (Rust, Python, JS, Go,
  Java, .NET), the exemplar flush strategies, a four-language timing experiment, and the OBS-12 verdict.
  Not covered: sampling, consent, env-carrier propagation, delivery topology/spooling (other dives).
  Java and .NET were read from source only; no runtime experiment was run for them (UNVERIFIED at runtime).
---

# Flush, exit budget and processor choice for short-lived processes

## Contents

1. Summary
2. Findings
   1. What the specs say (and do not)
   2. Per-SDK flush and shutdown API (as of 2026-12)
   3. Exit paths: signal, panic, hard exit
   4. Experiment: four languages, three dead-endpoint shapes
   5. Init cost and the no-op default
   6. Exemplar flush strategies verified at HEAD
   7. Processor choice per use case
   8. The deadline rule and the exit budget
   9. OBS-12: verdict
   10. Fleet code
   11. Scout conflicts settled
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

Scratch (all re-runnable): `.agents/research/telemetry-runtime/scratch/exit-and-flush/` (`run.py`, `results.json`, `summary.md`, `initcost.py`, `exitmodes/`, `verify-telemetry-exit.sh`, per-language `cli` sources).

## Summary

- A short-lived process needs exactly one thing at exit: ONE absolute deadline, enforced from OUTSIDE the SDK, that covers every telemetry step (probe, encode, connect, send). SDK timeout parameters are not trustworthy: measured, Rust `shutdown_with_timeout(1 s)` on the meter provider took 5 s, Python `force_flush(1000)` took 10 s, Go with an un-deadlined context took 20 s.
- Never use the simple (synchronous) span processor in a CLI, CI step or test: it blocks the application thread inside `span.end()` against a dead endpoint (measured 15 s Rust, 20 s Go and Python, more than 120 s Node).
- Never rely on language defaults at exit. Node and Go lose everything silently (0 of 5 runs delivered); Python's `atexit` shutdown blocked up to 15.7 s; Rust's `Drop` shutdown blocked 10 s (5 s trace + 5 s metrics, both hard-coded).
- Default exit budget: 500 ms interactive; 2000 ms in CI; 300 ms on a non-zero exit; hard cap 5000 ms; one env override in whole milliseconds. These match the fleet (ocx and grim default 500 ms) and the exemplars (dotnet 100/300/5000 ms, turborepo 1000 ms, dagger 1000 ms, gh 2000 ms).
- For a CLI emitting a handful of signals, no SDK pipeline plus one bounded HTTP request is the cheapest correct design: measured 70-139 ms against a live collector (Python 114 ms vs 371-682 ms for SDK variants) and exactly 1 s at the cap against a blackhole; init cost is 2-4 ms (Rust, Go) vs 56-86 ms (Node, Python SDK import).
- If an SDK pipeline is used (library instrumentation needs one), use the batch processor and a guarded flush: worker thread (or goroutine/promise race) plus `process exit` at the deadline. Measured guarded Rust: 1072 ms against a blackhole, 75 ms against a live collector.
- Python: `BatchSpanProcessor.force_flush(timeout_millis)` ignores its argument (source comment "Blocking call to export"); `MeterProvider.force_flush` RAISES on timeout. Bound it with the exporter timeout, which `OTEL_EXPORTER_OTLP_TIMEOUT` reads in SECONDS in Python SDK 1.45.3 (value `1` = 1 s; spec says milliseconds).
- Node SDK `shutdown()` has no timeout and REJECTS when the exporter fails; an unhandled rejection turned exit code 0 into 1 in 4 of 4 failing-endpoint runs. Always catch.
- `os.Exit`, `process.exit`, `os._exit` and Rust `process::exit` skip every hook: 0 spans delivered in all four languages. Rust `panic = "abort"` skips `Drop`: 0 delivered; with unwind the Drop guard delivered.
- A SIGTERM without a handler loses the data in all four languages (0 delivered). A handler that does a bounded flush then exits 143 delivered in all four, inside 15-170 ms of the signal.
- Rust 0.33.1: `SdkTracerProvider::force_flush()` takes no timeout and is hard-coded to 5 s ("TODO: make this configurable"); `SdkMeterProvider::shutdown_with_timeout` ignores its argument and uses 5 s; `SdkMeterProvider::force_flush` blocks on `recv()` with no timeout at all.
- Metrics default to a 60 s periodic export: a process shorter than 60 s exports a metric only if something flushes at exit. A short-lived tool therefore must send metrics in the exit flush or not at all.
- `OTEL_SDK_DISABLED` is honoured by Python, Node (NodeSDK), .NET, Java autoconfigure; code search finds no support in the Rust or Go SDKs. It saved no start-up time in a manual Python build (imports dominate). "No SDK at all" is the only zero-cost default.
- OBS-12 is REVISED, not kept or retired: ban the unbounded SDK pipeline in short-lived processes, not the crates; the replacement text is in finding 9.
- The never-change-the-exit-code, never-write-stdout, never-exceed-budget row is machine-checkable with `verify-telemetry-exit.sh` (spec in finding 8.4); it caught the unbounded Go variant (+20 s) and passed the guarded Rust one except one noisy sample (+1455 ms on a non-routable address in one run, +1054 ms in the others).
- Long-running service: opposite defaults are right (batch processor, default intervals, SIGTERM handler with a grace-period-bounded shutdown); the same single-deadline rule applies to the shutdown path.

## Findings

### 1. What the specs say (and do not)

1.1 Trace SDK: `Shutdown` "SHOULD complete or abort within some timeout"; authors "can decide if they want to make the shutdown timeout configurable"; `Shutdown` MUST include the effects of `ForceFlush`; `ForceFlush` SHOULD complete or abort within some timeout and a processor "MUST prioritize honoring the timeout over finishing all calls". No default timeout value is defined for shutdown or flush. Batching processor defaults: `maxQueueSize` 2048, `scheduledDelayMillis` 5000, `exportTimeoutMillis` 30000, `maxExportBatchSize` 512. The simple processor lists only an `exporter` parameter. Page status: Stable except where marked. [trace SDK spec](https://opentelemetry.io/docs/specs/otel/trace/sdk/), fetched 2026-12-04.

1.2 Metrics SDK: periodic reader `exportIntervalMillis` 60000, `exportTimeoutMillis` 30000; reader `Shutdown` includes `ForceFlush`; exporter `Export` "MUST NOT block indefinitely"; no default for shutdown or flush timeouts. [metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/).

1.3 Logs SDK: batching log processor defaults `scheduledDelayMillis` 1000 (not 5000), `exportTimeoutMillis` 30000, queue 2048, batch 512; `Shutdown` and `ForceFlush` SHOULD complete or abort within some timeout. [logs SDK](https://opentelemetry.io/docs/specs/otel/logs/sdk/). Env names for all three: `OTEL_BSP_*`, `OTEL_BLRP_*`, `OTEL_METRIC_EXPORT_INTERVAL` (60000), `OTEL_METRIC_EXPORT_TIMEOUT` (30000); `OTEL_SDK_DISABLED` default `false` [SDK env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/).

1.4 OTLP exporter: `OTEL_EXPORTER_OTLP_TIMEOUT` default `10s`, "Maximum time the OTLP exporter will wait for each batch export, including all request attempts and waits between retries"; the timer "MUST NOT be reset for each request attempt"; retries use exponential backoff with jitter and each attempt "MUST be bounded by the remaining time". Default protocol `http/protobuf`, endpoints `http://localhost:4318` (HTTP) and `:4317` (gRPC). [OTLP exporter spec](https://opentelemetry.io/docs/specs/otel/protocol/exporter/). Consequence: the exporter timeout is per BATCH and per SIGNAL; a pipeline of traces then metrics then logs stacks them (Go measured 2 x 10 s).

1.5 Performance spec: "The OpenTelemetry client could block the end user application when it shut down"; "should support user-configurable timeout if it blocks on shut down". It says nothing on start-up or no-op cost. [performance spec](https://opentelemetry.io/docs/specs/otel/performance/). Error handling: SDK "MUST NOT throw unhandled exceptions for errors in their own operations", exporters must not throw for an unreachable endpoint. [error handling](https://opentelemetry.io/docs/specs/otel/error-handling/). Measured violations: Python `MeterProvider.force_flush` raises (finding 4.3); Node `shutdown()` rejects (finding 4.4).

1.6 What the specs leave to you: the shutdown/flush timeout default, the order of provider shutdowns, and what happens on a signal. This dive supplies them as rules.

### 2. Per-SDK flush and shutdown API (as of 2026-12)

Versions read: Rust `opentelemetry_sdk` 0.33.1 (2026-10-09), Python 1.45.3 (2026-12-01), JS `@opentelemetry/sdk-trace` 3.1.2 (2026-12-02; the old name `sdk-trace-base` stopped at 2.12.0), Go 1.48.0 (2026-12-03), Java 1.68.0 (2026-11-06), .NET core-1.21.0 (2026-11-11) [(release lists via GitHub API)](https://api.github.com/repos/open-telemetry/opentelemetry-rust/releases/latest).

| SDK | Flush | Shutdown | Default timeout | Exit hook registered by SDK | Source |
|---|---|---|---|---|---|
| Rust 0.33.1 | `SdkTracerProvider::force_flush()` (no argument; 5 s hard-coded in the processor, TODO); `SdkMeterProvider::force_flush()` (unbounded `recv()`) | `shutdown()` = `shutdown_with_timeout(5 s)`; trace honours the argument, meter ignores it (hard 5 s) | 5 s | `Drop` of the last provider clone runs shutdown | local crate source, `trace/provider.rs:230-285`, `trace/span_processor.rs:693,892-960`, `metrics/meter_provider.rs:113-124`, `metrics/periodic_reader.rs:463,482-483` |
| Python 1.45.3 | `force_flush(timeout_millis=30000)` on provider; batch processor ignores it | `shutdown()` (no argument) | none | `atexit.register(self.shutdown)` when `shutdown_on_exit=True` (default) | [trace/__init__.py](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/__init__.py), installed `_shared_internal/__init__.py:232-237` |
| JS 3.1.2 | `forceFlush({timeoutMillis})` on providers | `shutdown()` returns a Promise, no timeout, rejects on exporter failure | none; only per-batch `exportTimeoutMillis` 30000 | none (NodeSDK registers no signal handler) | [sdk.ts](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/packages/opentelemetry-sdk-node/src/sdk.ts), [BatchSpanProcessorBase.ts](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/packages/sdk-trace/src/export/BatchSpanProcessorBase.ts) |
| Go 1.48.0 | `ForceFlush(ctx)` | `Shutdown(ctx)`; returns `ctx.Err()` when ctx ends, background work keeps running | none (ctx decides) | none | [provider.go](https://raw.githubusercontent.com/open-telemetry/opentelemetry-go/main/sdk/trace/provider.go), [batch_span_processor.go](https://raw.githubusercontent.com/open-telemetry/opentelemetry-go/main/sdk/trace/batch_span_processor.go) |
| Java 1.68.0 | `forceFlush()` returns `CompletableResultCode` | `shutdown()` returns it; `close()` = `shutdown().join(10, SECONDS)`; `join` does not fail on timeout | 10 s in `close()` | autoconfigure registers `Runtime.addShutdownHook` calling `sdk.close()` unless `disableShutdownHook()` | [SdkTracerProvider.java](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/sdk/trace/src/main/java/io/opentelemetry/sdk/trace/SdkTracerProvider.java), [AutoConfiguredOpenTelemetrySdkBuilder.java](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/sdk-extensions/autoconfigure/src/main/java/io/opentelemetry/sdk/autoconfigure/AutoConfiguredOpenTelemetrySdkBuilder.java) |
| .NET core-1.21.0 | `ForceFlush(int timeoutMilliseconds = Timeout.Infinite)` | `Shutdown(int timeoutMilliseconds = Timeout.Infinite)`; only first call runs | INFINITE | none found in `TracerProviderSdk.cs` | [BaseProcessor.cs](https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry/BaseProcessor.cs), [TracerProviderSdk.cs](https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry/Trace/TracerProviderSdk.cs) |

Batch defaults agree across SDKs (2048 / 5000 ms / 512 / 30000 ms): Python, Go, JS, Java, .NET sources above. Rust 0.33.0 made the `OTEL_*` names public constants and fixed a race where a span enqueued just before `force_flush()`/`shutdown()` could be dropped; 0.33.1 logs periodic-reader export failures at ERROR [rust sdk CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-sdk/CHANGELOG.md).

Env-switch support (`OTEL_SDK_DISABLED`): Python honours it in trace, metrics and logs (`grep` of installed 1.45.3: `trace/__init__.py:1278`, `metrics/_internal/__init__.py`, `_logs/_internal/__init__.py`); JS NodeSDK checks it in the constructor and `start()` is a no-op (`sdk.ts`); .NET defines `SdkDisableEnvVarName`; Java autoconfigure supports it (CHANGELOG mention). `gh search code` over the Go and Rust repos found no use (and `grep -rn OTEL_SDK_DISABLED` in the Rust sdk and otlp 0.33.1 crates is empty) ([code search](https://github.com/search?q=repo%3Aopen-telemetry%2Fopentelemetry-go+OTEL_SDK_DISABLED&type=code)): treat as unsupported in Rust and Go, as of 2026-12.

### 3. Exit paths: signal, panic, hard exit

Measured (`exitmodes/`, one run per cell, span + counter emitted, batch processor, a collector reachable; "delivered" = spans received by the collector):

| Exit path | Rust (unwind) | Rust (`panic = "abort"`) | Python 1.45.3 | Node 26 / JS 3.1.2 | Go 1.26 / otel 1.48 |
|---|---|---|---|---|---|
| hard exit (`process::exit(0)` / `os._exit(0)` / `process.exit(0)` / `os.Exit(0)`) | 0 delivered | 0 | 0 | 0 (shutdown started, not awaited) | 0 (deferred flush skipped) |
| panic / uncaught exception with a Drop/atexit/defer flush | delivered, rc 101 | 0 delivered, rc 134 (SIGABRT) | delivered, rc 1 | 0 delivered, rc 1 | delivered, rc 2 |
| SIGTERM at 1 s, no handler | 0 delivered, killed | 0 | 0 | 0 | 0 |
| SIGTERM + handler (bounded flush 500 ms, exit 143) | delivered, 1012 ms total | delivered | delivered, 1136 ms | delivered, 1169 ms | delivered, 1032 ms |

Raw rows: `scratch/exit-and-flush/exitmodes/exit_run.log` content is reproduced in the harness output (`run_exit.py` writes `exit_results.json`). Documentation backing:

- Go: "The program terminates immediately; deferred functions are not run." [os.Exit](https://pkg.go.dev/os#Exit)
- Node: `process.exit()` forces exit "even if there are still asynchronous operations pending"; the `'exit'` listener must be synchronous; `'beforeExit'` is not emitted for explicit termination or uncaught exceptions; `SIGTERM`/`SIGINT` have default handlers that exit with 128+n unless a listener is installed. [process docs](https://nodejs.org/api/process.html#processexitcode)
- Python: exit handlers "are not called when the program is killed by a signal not handled by Python, when a Python fatal internal error is detected, or when `os._exit()` is called". [atexit](https://docs.python.org/3/library/atexit.html)
- Rust: `panic = "abort"` terminates the process on panic; the Cargo page does not say `Drop` is skipped, the measurement does (0 delivered, SIGABRT). [Cargo profiles](https://doc.rust-lang.org/cargo/reference/profiles.html#panic)

Incorrect and correct (Rust, the same shape in the other languages):

```rust
// WRONG: Drop-based flush is skipped by process::exit and by panic = "abort"
let _guard = FlushOnDrop(provider);
std::process::exit(code);

// RIGHT: flush explicitly, bounded, then exit; install the same flush in a panic hook
telemetry::finish(outcome, deadline);   // single deadline, never panics, never changes `code`
std::process::exit(code);
```

### 4. Experiment: four languages, three dead-endpoint shapes

Setup: `run.py` runs `cli` programs (`rust/`, `py/`, `node/`, `go/`): 50 ms of busy work, one span, one counter. Collector: `otel/opentelemetry-collector:latest` v0.166.0 with the `debug` exporter, counting `Traces`/`Metrics` log lines before and after every run. Targets: live collector (5 runs per cell), refused port `127.0.0.1:1` (3), blackhole (accepts TCP, never reads or answers; 2), non-routable `192.0.2.1:4318` (2). Failing-target series ran the four languages in parallel, so single cells carry roughly +-400 ms of scheduler noise; the effects below are 10-100 x larger. Versions: Rust 0.33.1, Python 1.45.3, Node 26.13.1 with JS 3.1.2/exporters 0.302.0, Go 1.26.0 with otel 1.48.0, HTTP/protobuf everywhere. Raw: `results.json`, `results_py_bounded.json`, `summary.md`.

Variants: `noop` (API only), `single-request` (no SDK, one OTLP/JSON POST with a 1000 ms client timeout), `batch-default` (rely on the language's implicit exit behaviour), `batch-shutdown` (explicit `shutdown()` with SDK defaults), `batch-bounded` (flush with the API's own 1000 ms parameters), `batch-guarded` (Rust: shutdown on a worker thread, `recv_timeout(1 s)`, `process::exit`), `simple` (simple span processor + explicit shutdown).

4.1 Live collector, median wall ms (min-max); "lost" = nothing arrived in 5 runs:

| variant | Rust | Python | Node | Go |
|---|---|---|---|---|
| noop (incl. 50 ms work) | 71 | 181 | 95 | 62 |
| single-request | 91 (5/5 delivered, spans only) | 114 | 139 | 70 |
| batch-default | 94 | 682 [513-1422] | 230, LOST | 62, LOST |
| batch-shutdown | 106 | 596 | 215 | 60 |
| batch-bounded (API params) | 116 | 217 (after fix, finding 4.3) | 273 | 60 |
| batch-guarded | 75 | n/a | n/a | n/a |
| simple | 103 | 371 | 458 | 65 |

Span and metric batches arrived 5/5 in every cell except those marked LOST; `single-request` sends only the span.

4.2 Blackhole, median wall ms (the dead-endpoint case that matters; non-routable gives the same shape):

| variant | Rust | Python | Node | Go |
|---|---|---|---|---|
| single-request (1000 ms cap) | 1106 | 1280 | 1303 | 1113 |
| batch-default | 10074 | 15721 | 540, LOST | 94, LOST |
| batch-shutdown | 10089 | 21838 | 11111, exit code 1 | 20197 |
| batch-bounded (API params) | 6079 | 21501 as first written, rc 1; 1255 after fix | 1926 | 1067 |
| batch-guarded | 1072 | n/a | n/a | n/a |
| simple | 15103 | 20686 | 21307 (non-routable: killed at 120 s, 2 of 2) | 20207 |

Refused port (connection reset, immediate): Python `batch-default` 11.7 s and `batch-shutdown` 15.0 s (retry/backoff against a closed port), Rust 1.7 s, Go `batch-shutdown` 10.1 s, Node `batch-shutdown` 7.9 s with exit code 1. Non-routable: Node `batch-shutdown` 30.8 s, rc 1.

Blackhole received 26,835 bytes in total across all runs and never answered: the payload does leave the process, only the reply never comes, so "sent" is not "delivered".

4.3 Findings from the failures:

- Rust: trace `shutdown_with_timeout(1 s)` honours the budget; `SdkMeterProvider::shutdown_with_timeout(_timeout)` ignores it (`metrics/meter_provider.rs:113`, `_timeout` unused, calls the 5 s path at `periodic_reader.rs:482-483`) and `force_flush` waits on an unbounded `recv()` (`periodic_reader.rs:463`). Total 6 s for a 1 s budget. `batch-default` (Drop) = 5 s + 5 s = 10 s.
- Python: `BatchProcessor.force_flush(timeout_millis)` ignores the argument (`_shared_internal/__init__.py:232-237`: "Blocking call to export"); measured trace flush 10021 ms and metrics flush 10015 ms for `force_flush(1000)` against a blackhole. `MeterProvider.force_flush` raises `Exception: MeterProvider.force_flush failed because the following metric readers failed during collect` on timeout; my first bounded version let it escape, exit code became 1 and `atexit` then ran the full shutdown (21 s). Fix that worked: exporter timeout in code (`OTLPSpanExporter(timeout=1)`, seconds), both flushes on daemon threads joined against one deadline, `try/except` around each, `os._exit(0)`. Result 1060-1266 ms on all three dead shapes and 203-239 ms live, exit code 0.
- Python timeout unit: `OTEL_EXPORTER_OTLP_TIMEOUT=1` produced a 1005 ms flush; `=1000` ran past a 100 s kill. The exporter docstring says "Timeout in seconds for each export request" (`trace_exporter/__init__.py:125`). The spec says milliseconds. Do not pass a spec-style millisecond value to Python.
- Node: `shutdown()` rejects when the exporter times out; with no `catch` Node prints the stack and exits 1 (4 of 4 failing-endpoint `batch-shutdown` runs: exit code 1). Fix that worked: `Promise.race` against a timer, `catch`, `process.exit(0)` only after the deadline race (1.3-1.9 s measured, exit 0).
- Go: `batch-shutdown` with `context.Background()` waited 2 x 10 s (one default exporter timeout per signal); a 1 s `context.WithTimeout` shared by both providers gave 1.07 s. Go and Node `batch-default` lose everything silently and exit instantly, which is the "fast but empty" failure.
- Simple processor: the cost is paid on the caller's thread at `span.end()`, then again at shutdown for metrics; it does not even deliver faster against a live collector (371-458 ms Python/Node vs 215-273 ms batch). JS's own type docs say it "exports every ended span individually instead of batching ... which causes significant performance overhead ... For production use, please consider using the BatchSpanProcessor instead" (`sdk-trace/dist/export/SimpleSpanProcessor.d.cts`, package 3.1.2).
- Rust, `tracing-opentelemetry#204` shape (simple exporter under `#[tokio::main]`): not reproduced with HTTP/protobuf and reqwest-blocking on 0.33.1 (live collector 0.01 s, span delivered; non-routable `simple` 10.0 s, `batch` + `shutdown_with_timeout(1 s)` 1.01 s). The report used `grpc-tonic` on 0.29, hung "forever" after the test, was closed "not planned" on 2025-05-14, and the reporter's workaround was the batch exporter plus a drop guard calling `force_flush()` [#204](https://github.com/tokio-rs/tracing-opentelemetry/issues/204). The linked root cause, simple processor `block_on` inside Tokio, was closed as a duplicate on 2026-03-13 [opentelemetry-rust#2071](https://github.com/open-telemetry/opentelemetry-rust/issues/2071). Verdict: the hang is transport- and version-specific, but the dead-endpoint block (10 s on the caller's thread) is real for every simple-processor setup.

### 5. Init cost and the no-op default

`initcost.py`, N = 30 interleaved runs per case, `WORK_MS=0`, median wall ms (p90) and peak RSS; baselines `python -c pass` 75.7 ms and `node -e 0` 46.2 ms:

| case | Rust | Python | Node | Go |
|---|---|---|---|---|
| empty process (`/bin/true`) | 1.1 | - | - | - |
| API only, no SDK | 1.5 (2.9 MB) | 78.1 (22.9 MB) | 42.4 (54.5 MB) | 4.4 (11.5 MB) |
| SDK built, nothing emitted | 4.4 (5.4 MB) | 163.9 (39.4 MB) | 98.2 (65.8 MB) | 6.8 (13.3 MB) |
| same + `OTEL_SDK_DISABLED=true` | 4.5 | 161.0 | 98.8 | 6.3 |
| SDK + 1 span + 1 metric, bounded flush | 6.7 | 173.8 | 138.2 | 7.7 |
| no SDK, 1 bounded request | 3.6 | 47.9 | 73.6 | 5.5 |

Reading: (a) the API-only (no-op) path costs nothing measurable; (b) building the SDK costs +3 ms Rust, +2.4 ms Go, +56 ms Node, +86 ms Python, almost all of it module load; (c) `OTEL_SDK_DISABLED` removed none of it because the modules were already imported (the switch disables recording, not loading); (d) a hand-built request beats the full pipeline in every language (Python 48 ms vs 174 ms, Node 74 vs 138 ms); (e) a Python or Node CLI that starts in under 100 ms and wants telemetry should lazy-import the SDK only when telemetry is armed. When `OTEL_SDK_DISABLED` or an unset endpoint is the right default: always the default for a CLI (inert unless the operator or the user armed it, as otel-cli and the maven extension do, `exemplars.md:298`); the SDK is never imported when the arming check fails.

### 6. Exemplar flush strategies verified at HEAD

Fetched 2026-12-04 from the default branches (raw URLs in Sources); file:line at the fetched HEAD.

| Tool | Claim in `exemplars.md` section 5 | Verdict at HEAD | Evidence |
|---|---|---|---|
| dotnet sdk | tiered 100/300/5000 ms | CONFIRMED, with a nuance: 5000 ms is ONE budget shared across tracer then meter (`remaining = timeout - elapsed`); error path 300 ms trace + 10 ms metrics; success 100 ms (comment: 10 ms "can interrupt the write before its temporary file is finalized"); env `DOTNET_CLI_TELEMETRY_SHUTDOWN_TIMEOUT_MS` | `src/Cli/dotnet/Telemetry/TelemetryClient.cs:23,59,74-81,262-316` |
| gh | detached `send-telemetry` child | CONFIRMED: `exec.Command(executable, "send-telemetry")`, stdout and stderr to `io.Discard`, payload via stdin, `cmd.Dir = os.TempDir()`, `Setpgid: true`; child HTTP client timeout 2 s | `internal/telemetry/telemetry.go:436-475`, `detach_unix.go:11`, `pkg/cmd/send-telemetry/send_telemetry.go:77-78` |
| next.js | detached flush | CONFIRMED: `flushDetached` writes an events file and spawns `detached-flush` with `detached: !NEXT_TELEMETRY_DEBUG`; child self-exits after 10 min via `setTimeout(...).unref()`; in-process post aborts at 5000 ms (`setTimeout(abort, 5000)`; also `AbortSignal.timeout(5000)`, one retry at 500 ms) | `packages/next/src/telemetry/storage.ts:254-327,385-386`, `detached-flush.ts:9`, `post-telemetry-payload.ts:36-56` |
| dagger | first event sent early | CONFIRMED: comment "Start the first upload while the command runs ... otherwise defer their only event until Close"; `closeTimeout = 1s` waits for the worker, it does not cancel the in-flight request; flush interval 1 s | `analytics/analytics.go:23-24,164-177,226-247` |
| turborepo | 1000 ms close | CONFIRMED: `close_with_timeout` wraps `close()` in `tokio::time::timeout(EVENT_TIMEOUT)` with `EVENT_TIMEOUT` = 1000 ms; request timeout 10 s; failures only `debug!` | `crates/turborepo-telemetry/src/lib.rs:30-34,196-205` |
| angular-cli | no timeout | CONFIRMED: `https.request` options carry host, method, path and headers, no `timeout`, no abort; the caller awaits `flush()` | `packages/angular/cli/src/analytics/analytics-collector.ts:136-150,174-205` |
| otel-cli | 1 s soft-fail | CONFIRMED with a correction: default `Timeout: "1s"`; `SoftFail` calls `os.Exit(0)` (or 1 only with `--fail`); the doc comment says "status -1 by default" but the code exits 0. Maintenance: last release v0.4.5 on 2024-04-01, last commit 2025-04-21 (both scout claims were true) | `otelcli/config.go:33,375-386`; [repo](https://github.com/equinix-labs/otel-cli) |

Pattern consequence: every exemplar that bounds exit uses a single budget between 100 ms and 5 s, and the two that spool or detach (gh, next.js) trade delivery certainty for zero exit latency. Angular's missing timeout is the only unbounded sender.

### 7. Processor choice per use case

Decision, with the measured basis (4.1, 4.2):

| Use case | Pipeline | Why | Budget |
|---|---|---|---|
| CLI command (interactive) | No SDK pipeline: one bounded request (fleet design) for run-level telemetry; SDK batch + guarded flush only when library instrumentation requires an SDK | 70-139 ms live; capped at the budget when dead; 2-4 ms init in Rust/Go | 500 ms; 300 ms on error |
| CI step | Same as CLI; budget is longer because no later run drains and the collector is usually local | dotnet makes the CI flush synchronous with 5 s; gh 2 s | 2000 ms |
| Test run | In-memory/null exporter inside tests; if a real exporter is needed use batch plus ONE guarded flush in the session-finish hook (a drop guard), never simple | #204 workaround; simple blocks per span | 2000 ms |
| Batch job (seconds to minutes) | Batch processor, periodic metric interval lowered (`OTEL_METRIC_EXPORT_INTERVAL`, e.g. 10000) so a long job exports during the run, guarded final flush | 60 s default metric interval means a 50 s job exports nothing until exit | 5000 ms |
| Long-running service | Batch processor, defaults, SIGTERM/SIGINT handler that stops intake then flushes within the orchestrator's termination grace period minus margin (the grace period itself is platform configuration; its value is not asserted here) | Process lifetime amortises init; loss only at shutdown | 5000-10000 ms |

"Single request" means: build the OTLP payload (JSON or protobuf), POST it once with a total timeout, ignore the response body, treat every failure as a debug log line. It gives up retries and batching by design; add a spool or a detached sender (finding 6) only if delivery certainty is required, which is the delivery-and-loss dive's decision.

### 8. The deadline rule and the exit budget

8.1 Single-deadline rule. At the start of the exit path compute `deadline = now + budget` once (monotonic clock). Every telemetry step takes `deadline - now`: resource probe, id lookup, encode, DNS, TLS, connect, send, and each provider flush in turn. Enforce it from outside the SDK: an async timeout around the whole task (ocx `export.rs:109-130`) or a worker thread joined with a deadline then process exit (my `batch-guarded`). Never pass the full budget to each of N signals (Go: 2 x 10 s).

8.2 Budget table (decision):

| Situation | Budget | Basis |
|---|---|---|
| Interactive success | 500 ms | fleet default (`destination.rs:22`); dotnet 100 ms is persist-only |
| Non-zero exit | 300 ms | dotnet error tier (`TelemetryClient.cs:280`); user already waiting on a failure |
| CI / non-interactive | 2000 ms | gh 2 s; dotnet 5 s; below the 5 s cap |
| Hard cap, any override | 5000 ms | next.js and dotnet ceilings |
| Long-running service shutdown | 5000-10000 ms, bounded by the platform grace period | SDK Rust default 5 s, Java `close()` 10 s |

Override: one variable in whole milliseconds with a validated range (ocx accepts 1-10000 and warns once on a bad value, `destination.rs:23,312-340`). If the tool also reads `OTEL_EXPORTER_OTLP_TIMEOUT`, parse it as milliseconds per spec and cap it; do not forward it unchanged to a Python SDK (seconds).

8.3 Signals and panics: install a SIGTERM/SIGINT handler that sets a flag or runs the same bounded flush, then exits `128 + signo` (measured 143 in all four languages, 15-170 ms past the signal); set `panic = "unwind"` or flush from a panic hook; call the explicit flush before any `os.Exit`/`process.exit`/`sys.exit` site, never in a `defer`/`Drop`/`atexit` alone.

8.4 Verification spec (runnable): `scratch/exit-and-flush/verify-telemetry-exit.sh <executable>` with `BUDGET_MS`, `MARGIN_MS`, `OFF_ENV` (the tool's own off switch) and `TELEMETRY_ENV` (the tool's arming switch). It starts a blackhole, runs the tool with telemetry off for a baseline, then against blackhole, `192.0.2.1:4318` and `127.0.0.1:1`, and fails when (a) the exit code differs from baseline, (b) stdout hash differs, (c) added wall time exceeds budget + margin. Observed: unbounded Go variant failed all three shapes (+20229, +20169, +10299 ms); the guarded Rust variant passed 2 of 3 and failed once on a single noisy sample (+1455 ms) with +1054 ms in the 4.2 series. Run each shape at least 3 times and take the median before gating CI on it.

### 9. OBS-12: verdict

Current text (`skills/rust-quality-reference/docs-and-tracing.md:133`): "No `opentelemetry*` dependency in a short-lived CLI - provider setup plus flush-on-shutdown ... is pure cost ... Admissible only in a daemon mode". OBS-06 (`:127`, `WorkerGuard` bound in `main` to process exit) is about `tracing_appender::non_blocking` and stays valid; its guard must also be flushed on the exit paths in finding 3.

Evidence against the current form: measured SDK init in Rust is 3 ms and 2.4 MB of RSS, not "pure cost"; both fleet tools ship `opentelemetry =0.33.1` crates for log encoding with ONE bounded request (grim `Cargo.toml:132-135`, features `logs`, `http-proto` only; `telemetry.rs:369` `tokio::time::timeout(export_config.timeout, export::send(...))`; `main.rs:244` `runtime.shutdown_timeout(1 s)`; ocx `export.rs:73-130` with a 500 ms default). Evidence for the intent behind the rule: the SDK's shutdown and flush are individually unbounded or hard-coded 5 s (finding 4.3), the simple processor blocks, and the crates break between minors (the fleet pins `=0.33.1`).

Verdict: REVISE (not keep, not retire). Proposed text:

> OBS-12. A short-lived CLI never runs an unbounded `opentelemetry_sdk` pipeline at exit. Admissible: (a) `opentelemetry*` crates used for payload types or encoding with one request under a single deadline (TEL-RUN), or (b) a batch pipeline whose flush is guarded by a worker thread plus `process::exit` at the deadline. Banned: `with_simple_exporter`, calling `shutdown()`/`force_flush()` on the main thread without a guard, relying on provider `Drop` for delivery, and un-pinned versions. Verify: see rules 4-7 below.

### 10. Fleet code

- `ocx_telemetry/src/export.rs:73-130`: `finish()` never changes the outcome, every failure ends in at most one debug line; one `tokio::time::timeout(destination.timeout, &mut task)` covers probe, installation id, encode and request together; on expiry `task.abort()` ("the point of the deadline is not to wait for the task"). Matches rules 1-3.
- `ocx_telemetry/src/detached.rs:1-77`: blocking work runs on a plain thread that is never joined, because a hung call on tokio's blocking pool "would hold the runtime's shutdown past the export deadline"; the thread "dies with the process". Matches the `batch-guarded` shape.
- `ocx_telemetry/src/destination.rs:22-23,312-340`: default 500 ms, range 1-10000 ms, bad value warns once naming the variable, never its value.
- `grimoire/src/telemetry.rs:369` and `src/main.rs:241-245`: `tokio::time::timeout` around the single export; `runtime.shutdown_timeout(1 s)` so a stuck resolver cannot hold the process (the 1 s there is justified by atomic file writes, not telemetry). Worst case therefore is export budget plus up to 1 s; the telemetry budget should be counted inside, not on top of, that second (rule 3 gap, flagged).

### 11. Scout conflicts settled

- #19 (Rust `opentelemetry*` crates in a short-lived CLI): settled by measurement: crates are cheap (3 ms init), the unbounded pipeline is the hazard; OBS-12 revised (finding 9).
- #8, timeout half (Python OTLP defaults): Python SDK 1.45.3 reads `OTEL_EXPORTER_OTLP_TIMEOUT` in seconds, the spec in milliseconds (finding 4.3). The endpoint-default half (4317 vs 4318) was not probed: UNVERIFIED here, I always passed an explicit endpoint; owner dive lang-python-js.
- #10 (Python fork safety): partial. The installed `_shared_internal/__init__.py:117-124` registers `os.register_at_fork(after_in_child=...)`, so the processor does reinitialise itself in a forked child; I ran no fork test, so "fork-safe" itself is UNVERIFIED.
- #17 (otel-cli maintenance): both claims true: last release v0.4.5 2024-04-01, last commit 2025-04-21 (finding 6).
- #21, #22: not owned.

## Normative guidance candidates

1. RULE: Every telemetry exit path runs under one absolute deadline computed once, enforced from outside the SDK (async timeout, worker thread joined with a deadline, or promise race), never as N sequential per-signal timeouts. WHY: SDK timeout parameters were ignored (Rust meter, Python flush) or default to infinite (.NET, Go ctx). VERIFY: read the exit function: exactly one `Instant::now() + budget` / `time.monotonic() + budget` / `context.WithTimeout`; `git ls-files -z | xargs -0 -r grep -E 'shutdown_with_timeout|force_flush|forceFlush|\.Shutdown\('` and confirm each hit sits inside that deadline scope; plus rule 12 script.
2. RULE: Default exit budget 500 ms, 300 ms after a non-zero exit, 2000 ms in CI, hard cap 5000 ms, one override variable in whole milliseconds validated to 1-5000. WHY: measured live round trip 20-140 ms; fleet and exemplar budgets 100 ms-5 s. VERIFY: grep the default constant (`git ls-files -z | xargs -0 -r grep -E 'DEFAULT_TIMEOUT|EXIT_BUDGET|exitBudget'`) and read the validated range; the config reference lists the three tiers.
3. RULE: Count telemetry inside any existing shutdown grace (runtime `shutdown_timeout`, atexit), never on top of it. WHY: grim adds up to 1 s of runtime shutdown after the export deadline. VERIFY: reading heuristic: worst-case exit = max(export deadline, runtime shutdown), not the sum; test with `verify-telemetry-exit.sh`.
4. RULE: Never construct a simple span/log processor in a CLI, CI step, test run or batch job. WHY: runs on the caller thread; 15-120+ s against a dead endpoint. VERIFY: `git ls-files -z | xargs -0 -r grep -E 'with_simple_exporter|SimpleSpanProcessor|SimpleLogRecordProcessor|NewSimpleSpanProcessor|SimpleExportProcessor'` must be empty outside test fixtures.
5. RULE: A CLI with a handful of signals sends them as one bounded request without an SDK pipeline; adopt an SDK only when libraries need its context, and then use batch + guarded flush. WHY: 70-139 ms vs 215-682 ms; init 2-4 ms vs 56-86 ms in Node/Python. VERIFY: review dependency diff: any new `opentelemetry_sdk`/`opentelemetry-sdk`/`@opentelemetry/sdk-*` line in a CLI needs the guard of rule 1 and the written reason.
6. RULE: Never call `shutdown()`/`force_flush()` on the main thread unguarded and never rely on provider `Drop`/`atexit`/`defer` for delivery. WHY: Rust Drop 10 s, Python atexit 15.7 s, Node/Go lose data silently. VERIFY: `git ls-files -z | xargs -0 -r grep -E 'atexit\.register|shutdown_on_exit'` (Python must set `shutdown_on_exit=False` when it flushes itself) and manual read of each `shutdown(` call site.
7. RULE: In Python bound the exporter, not `force_flush`: pass `timeout=<seconds>` to the OTLP exporters (or `OTEL_EXPORTER_OTLP_TIMEOUT` in SECONDS), wrap each flush in `try/except Exception`, run both flushes on daemon threads joined to one deadline, then `os._exit` or return. WHY: `force_flush(timeout_millis)` is ignored and `MeterProvider.force_flush` raises. VERIFY: `git ls-files -z '*.py' | xargs -0 -r grep -E 'force_flush\('` shows a surrounding `try`; no `OTEL_EXPORTER_OTLP_TIMEOUT` value above 10 in Python code or CI env.
8. RULE: In Node every `shutdown()`/`forceFlush()` is awaited under `Promise.race` with a timer and a `catch`; never let a rejection escape. WHY: unhandled rejection changed exit code 0 to 1 (4 of 4 runs). VERIFY: `git ls-files -z '*.ts' '*.js' '*.mjs' '*.cjs' | xargs -0 -r grep -E '\.shutdown\(\)|forceFlush\('` each hit inside `try`/`.catch`.
9. RULE: In Go give every `Shutdown`/`ForceFlush` one shared `context.WithTimeout` and never `context.Background()` at exit; remember `os.Exit` skips `defer`. WHY: 20 s vs 1.07 s; `os.Exit` skips deferred flush. VERIFY: `git ls-files -z '*.go' | xargs -0 -r grep -E 'Shutdown\(context\.Background\(\)\)|Shutdown\(ctx\)'` reviewed for a deadline; `grep -E 'os\.Exit'` sites are preceded by the flush call.
10. RULE: In Rust never use `SdkMeterProvider::shutdown_with_timeout`/`force_flush` or `SdkTracerProvider::force_flush` as the bound; wrap provider shutdown in a thread joined by `recv_timeout(budget)` and exit. WHY: 0.33.1 meter ignores the timeout (6 s measured for a 1 s budget). VERIFY: `git ls-files -z '*.rs' | xargs -0 -r grep -E 'shutdown_with_timeout|force_flush\(\)'` each hit inside a spawned thread joined with `recv_timeout`; re-check the claim whenever the pin moves beyond `=0.33.1`.
11. RULE: Exit paths flush explicitly before `process::exit`, `os.Exit`, `process.exit`, `os._exit`, `sys.exit`; a `Drop`/`defer`/`atexit` flush is only a backstop; set `panic = "unwind"` (or flush in a panic hook) in release profiles of tools that emit telemetry; install a SIGTERM/SIGINT handler that does the bounded flush and exits `128 + signo`. WHY: measured 0 delivered on hard exit, abort and unhandled SIGTERM; 4 of 4 delivered with a handler. VERIFY: `git ls-files -z 'Cargo.toml' '*/Cargo.toml' | xargs -0 -r grep -E 'panic *= *"abort"'` must be empty or paired with a panic hook; grep each exit call site for a preceding flush; signal test: send SIGTERM mid-run, assert exit 143 and one received span.
12. RULE (the never-delay, never-fail, never-print row): with the endpoint dead, the tool's exit code and stdout are byte-identical to telemetry-off, and added wall time is at most budget + 250 ms; stderr carries at most one debug line and only under the debug switch. WHY: telemetry is not allowed to fail or slow the tool (spec error-handling; measured violations). VERIFY: `BUDGET_MS=500 OFF_ENV=<tool off switch> TELEMETRY_ENV=<tool arm switch> verify-telemetry-exit.sh <tool wrapper>` exits 0 over a blackhole, `192.0.2.1:4318` and a refused port, medians of 3.
13. RULE: Telemetry code never writes to stdout and never panics or throws out of the exit path; every failure ends in one debug line. WHY: `finish()` contract in ocx; spec error handling. VERIFY: `git ls-files -z '*/telemetry*' | xargs -0 -r grep -E 'println!|print\(|console\.log|fmt\.Print'` must be empty; wrap the exit function in catch-all and assert it returns normally.
14. RULE: A process that must survive its parent or must pay zero exit latency uses a detached sender with its own process group, stdin payload, discarded stdout/stderr and a self-exit timer; it is the only approved departure from rules 1-3, and the sender enforces its own timeout (gh 2 s, next.js 10 min self-exit). WHY: verified exemplar pattern. VERIFY: read the spawn site for `Setpgid`/`detached: true`, `io.Discard`, and a timeout in the child.
15. RULE: Metrics from a process shorter than the export interval are sent by the exit flush or not at all; a batch job over 10 s lowers `OTEL_METRIC_EXPORT_INTERVAL`. WHY: default interval 60000 ms. VERIFY: check the exit path flushes the meter provider; `grep -E 'OTEL_METRIC_EXPORT_INTERVAL'` in the job env for runs longer than 60 s.
16. RULE: Telemetry is inert unless armed: no SDK import, no provider and no network until the arming check passes; do not use `OTEL_SDK_DISABLED` as the only off switch in Rust or Go (unsupported) and do not expect it to save import time elsewhere. WHY: measured init cost is load time; the switch disables recording only. VERIFY: unarmed run under `strace -f -e trace=connect` shows no connect; startup time within 5 ms of a build without the dependency for Rust/Go, lazy import for Python/Node.
17. RULE: OBS-12 is rewritten per finding 9: crates allowed with a single bounded request or a guarded batch flush; simple processors, unguarded shutdown and Drop-reliant delivery banned. WHY: evidence in findings 4 and 9. VERIFY: rules 4, 6 and 10 greps over `Cargo.toml` and `*.rs`.

## AI-agent angle

| Typical LLM mistake | Why it compiles/passes | Smallest mechanical check |
|---|---|---|
| Uses the simple processor "so spans are not lost at exit" (third-party guides recommend it for CLIs) | Works against a live collector, blocks 15-120 s against a dead one | rule 4 grep |
| Ends `main` with `provider.shutdown()` and calls it done | Passes with a collector up; no deadline, 5-20 s hang or exit code change when down | `verify-telemetry-exit.sh` over a blackhole |
| Relies on `atexit`/`Drop`/`defer` | Skipped by `os._exit`, `os.Exit`, `process::exit`, `panic = "abort"`, unhandled SIGTERM | rule 11 greps and the SIGTERM test |
| Passes the whole budget to each provider | Looks bounded; stacks 2-3 x | rule 1 read; script |
| Trusts `shutdown_with_timeout(d)` / `force_flush(1000)` as a bound | The API accepts the argument and ignores it in Rust meter and Python | script; rule 7/10 |
| Sets `OTEL_EXPORTER_OTLP_TIMEOUT=1000` for Python (milliseconds, as in the spec) | Python reads seconds: 1000 s | grep Python env for values above 10 |
| `await sdk.shutdown()` without `catch` in Node | Rejection becomes exit code 1 | rule 8 grep |
| Treats `OTEL_SDK_DISABLED=true` as a cheap off switch | No effect in Rust and Go; no import savings elsewhere | unarmed `strace` connect check; startup timing |
| Writes the flush into a `Drop` guard and builds with `panic = "abort"` | Both compile | rule 11 `Cargo.toml` grep |
| Uses `sdk-trace-base` in JS (training-era name) | Resolves, but the package stopped at 2.12.0 while `@opentelemetry/sdk-trace` is at 3.1.2 and takes `new BatchSpanProcessor({ exporter })` | check `package.json` against `npm view`; the constructor change fails at first export with `Cannot read properties of undefined (reading 'export')` |

## Contested / evolving

- Simple versus batch for CLIs: third-party guides still prefer simple for "no data loss"; the measured cost and the Rust upstream view (maintainer said the simple processor "cannot be used with `#[tokio:main]`" and needed redesign, per #2071) put simple out for any process that can meet a dead endpoint. Trend: the Rust SDK keeps both but shows the lifecycle issues as bugs (0.32.1 reverted a simple-processor suppression change after a `RefCell already borrowed` panic). As of 2026-12.
- SDK versus single request: the spec has no short-lived-process profile; Rust SDK timeouts are TODOs (`span_processor.rs:693`, `periodic_reader.rs:482`) and may be fixed upstream; re-measure on each pin bump (rule 10).
- Python exporter timeout unit: SDK seconds vs spec milliseconds; may be changed to follow the spec; check `trace_exporter/__init__.py` docstring on upgrade.
- Shutdown timeout defaults: the spec defines none and lets authors choose; defaults today: Rust 5 s, Java 10 s (`close()`), JS/Go/.NET/Python none. Trend: spec text unchanged in fetched pages; no sign of a normative default.
- Detached sender versus bounded in-process request: gh and next.js detach, ocx/grim/turborepo/dagger bound; both are valid, the choice depends on whether exit latency or delivery certainty has priority (owned by delivery-and-loss).
- Java and .NET behaviour at runtime was not measured here; the infinite .NET default and Java's 10 s `close()` are source-level facts only.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://opentelemetry.io/docs/specs/otel/trace/sdk/ | Trace SDK spec (primary) | fetched 2026-12-04 | Shutdown/ForceFlush wording, batch defaults |
| https://opentelemetry.io/docs/specs/otel/metrics/sdk/ | Metrics SDK spec (primary) | 2026-12-04 | periodic reader 60 s / 30 s, shutdown semantics |
| https://opentelemetry.io/docs/specs/otel/logs/sdk/ | Logs SDK spec (primary) | 2026-12-04 | batch log defaults (1000 ms delay) |
| https://opentelemetry.io/docs/specs/otel/protocol/exporter/ | OTLP exporter spec (primary) | 2026-12-04 | timeout includes retries, 10 s default |
| https://opentelemetry.io/docs/specs/otel/performance/ | Performance spec (primary) | 2026-12-04 | shutdown may block, configurable timeout |
| https://opentelemetry.io/docs/specs/otel/error-handling/ | Error handling spec (primary) | 2026-12-04 | SDK must not throw |
| https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | SDK env vars (primary) | 2026-12-04 | `OTEL_SDK_DISABLED`, BSP/BLRP names and defaults |
| https://github.com/tokio-rs/tracing-opentelemetry/issues/204 | Hang report, simple exporter + tokio (primary evidence) | closed not planned 2025-05-14 | the contested-choice evidence |
| https://github.com/open-telemetry/opentelemetry-rust/issues/2071 | Root-cause issue for simple processor `block_on` | closed 2026-03-13 as duplicate | why simple blocks under Tokio |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-sdk/CHANGELOG.md | Rust SDK changelog (primary) | 0.33.1 2026-10-08 | flush race fix, reader error logging |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/__init__.py | Python TracerProvider source (primary) | 1.45.3 | atexit registration, `force_flush` default |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/__init__.py | Python batch/simple processors (primary) | 1.45.3 | env names, simple behaviour |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/packages/sdk-trace/src/export/BatchSpanProcessorBase.ts | JS batch processor (primary) | 3.1.2 | defaults, unref'd timer, no shutdown timeout |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/packages/opentelemetry-sdk-node/src/sdk.ts | NodeSDK (primary) | 2026-12 | no signal handler, `OTEL_SDK_DISABLED` |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-go/main/sdk/trace/provider.go and batch_span_processor.go | Go SDK (primary) | 1.48.0 | ctx-driven Shutdown/ForceFlush |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/sdk/trace/src/main/java/io/opentelemetry/sdk/trace/SdkTracerProvider.java | Java provider (primary) | 1.68.0 | `close()` joins 10 s |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/sdk-extensions/autoconfigure/src/main/java/io/opentelemetry/sdk/autoconfigure/AutoConfiguredOpenTelemetrySdkBuilder.java | Java autoconfigure | 1.68.0 | shutdown hook default on |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry/BaseProcessor.cs | .NET processor (primary) | core-1.21.0 | `Timeout.Infinite` defaults |
| https://docs.python.org/3/library/atexit.html | CPython docs (primary) | 3.14 | when handlers do not run |
| https://nodejs.org/api/process.html#processexitcode | Node docs (primary) | v26 | `process.exit`, exit/beforeExit, signals |
| https://pkg.go.dev/os#Exit | Go docs (primary) | go1.26 | `os.Exit` skips defers |
| https://doc.rust-lang.org/cargo/reference/profiles.html#panic | Cargo reference | 2026 | `panic` strategies |
| https://raw.githubusercontent.com/dotnet/sdk/main/src/Cli/dotnet/Telemetry/TelemetryClient.cs | dotnet CLI source (exemplar) | HEAD 2026-12-04 | tiered flush budget |
| https://raw.githubusercontent.com/cli/cli/trunk/internal/telemetry/telemetry.go | gh telemetry (exemplar) | HEAD | detached sender |
| https://raw.githubusercontent.com/cli/cli/trunk/pkg/cmd/send-telemetry/send_telemetry.go | gh sender child | HEAD | 2 s client timeout |
| https://raw.githubusercontent.com/vercel/next.js/canary/packages/next/src/telemetry/storage.ts | Next.js telemetry (exemplar) | HEAD | detached flush, 5 s abort |
| https://raw.githubusercontent.com/dagger/dagger/main/analytics/analytics.go | Dagger analytics (exemplar) | HEAD | first event early, 1 s close |
| https://raw.githubusercontent.com/vercel/turborepo/main/crates/turborepo-telemetry/src/lib.rs | Turborepo telemetry (exemplar) | HEAD | 1000 ms close |
| https://raw.githubusercontent.com/angular/angular-cli/main/packages/angular/cli/src/analytics/analytics-collector.ts | Angular analytics (exemplar) | HEAD | no request timeout |
| https://raw.githubusercontent.com/equinix-labs/otel-cli/main/otelcli/config.go | otel-cli config (exemplar) | last commit 2025-04-21 | 1 s default, soft-fail exit 0 |
| `.agents/research/telemetry-audit/exemplars.md` | Fleet audit, section 5 | 2026-12-03 | the claims verified in finding 6 |
| `ocx-sh/ocx/crates/ocx_telemetry/src/{export,detached,destination}.rs`, `grimoire-rs/grimoire/src/{telemetry,main}.rs` | Fleet code (read only) | HEAD 2026-12-04 | the in-house single-deadline design |
