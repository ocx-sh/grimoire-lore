---
title: "Go and C#/.NET telemetry: SDKs, exit/flush, env contract, TRACEPARENT carrier (as of 2026-12)"
topic: telemetry-languages / lang-go-dotnet
agent: deep-dive researcher (telemetry program, wave 2)
model: sonnet (claude-sonnet-5-5)
date_researched: 2026-12-04
sources_count: 24
scope: |
  Go (opentelemetry-go 1.48.0, contrib envcar 0.72.0, otelslog 0.21.0, otelhttp 0.72.0) and .NET 10 with
  OpenTelemetry 1.21.0: stability, minimal CLI/service setup, exit/flush experiments against a local Collector
  0.166.0, env-var behaviour, env carrier (extract and inject, parent->child probe), log bridges, library/app split,
  LLM mistakes, CS-OBS-29 replacement. Not covered: backends, consent defaults, profiles, .NET Aspire,
  ASP.NET Core / otelhttp request-level instrumentation internals, Go eBPF auto-instrumentation.
---

# Go and C#/.NET telemetry (2026-12)

## Contents

- [Summary](#summary)
- [Findings](#findings)
  - [1. Packages, versions, stability](#1-packages-versions-stability)
  - [2. Minimal correct setup: short-lived CLI](#2-minimal-correct-setup-short-lived-cli)
  - [3. Minimal correct setup: service](#3-minimal-correct-setup-service)
  - [4. Exit and flush experiments](#4-exit-and-flush-experiments)
  - [5. Environment variables](#5-environment-variables)
  - [6. TRACEPARENT: extract once, inject into a child copy](#6-traceparent-extract-once-inject-into-a-child-copy)
  - [7. Log bridges](#7-log-bridges)
  - [8. Library versus application](#8-library-versus-application)
  - [9. Lint and analyzer names](#9-lint-and-analyzer-names)
  - [10. CS-OBS-29 replacement](#10-cs-obs-29-replacement)
  - [11. Experiment record](#11-experiment-record)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- Go: pin `go.opentelemetry.io/otel`, `/sdk`, `/exporters/otlp/otlptrace/otlptracehttp` to one `v1.48.0` (2026-12-03). Traces, metrics and logs are all Stable on the Go status page; contrib modules (`envcar` 0.72.0, `otelslog` 0.21.0, `otelhttp` 0.72.0) are still 0.x, so pin them exactly.
- .NET: `OpenTelemetry`, `OpenTelemetry.Api`, `OpenTelemetry.Exporter.OpenTelemetryProtocol` resolve to 1.21.0 (core-1.21.0, 2026-11-11; 1.22.0-rc.1 is a prerelease). Status page: traces, metrics, logs all Stable. Pin all three to one version.
- The Go SDK does NOT honour `OTEL_SDK_DISABLED` (measured: the span reached the Collector with the variable set to `true`; the spec compliance matrix marks Go `-`). The .NET SDK does (measured: `StartActivity` returned null, 0 spans). A cross-language "off switch" must therefore be enforced in application code for Go (do not construct the provider).
- Go exit: `os.Exit` and `log.Fatal` skip every `defer`. Measured: 200 spans emitted, `defer tp.Shutdown()` then `os.Exit(0)` or `log.Fatal` delivered 0; return-from-main with defer delivered 200; no shutdown at all delivered 0. Shutdown takes 3-30 ms to a local collector.
- .NET exit: there is NO implicit flush at process end. Measured: `Environment.Exit(0)` without flush and a plain return from `Main` without `Dispose` both delivered 0 of 200 spans; `tp.Dispose()` and `ForceFlush(5000)` before `Environment.Exit` delivered 200.
- Both default batch queues are 2048 and drop silently: 5000 spans emitted in a tight loop delivered 3584 (Go) and 2560 (.NET); raising the queue size delivered 5000 in Go. A CLI that emits more than ~2000 spans must size the queue or emit fewer spans.
- `OTEL_EXPORTER_OTLP_TIMEOUT` is MILLISECONDS in both Go and .NET (measured: `2` returns in 4 ms / 246 ms, `2000` blocks 2.004 s / 2.256 s against a black hole). This differs from Python (seconds). Default blocks shutdown: Go 10.0 s, .NET 5.2 s against a black-hole endpoint.
- Default protocol differs: the Go `otlptracehttp` package is HTTP/protobuf by construction; the .NET OTLP exporter defaults to gRPC (README: "The default is `OtlpExportProtocol.Grpc`"). Measured: .NET with no protocol set delivered to gRPC port and 0 spans to the HTTP port. Always set `OTEL_EXPORTER_OTLP_PROTOCOL` explicitly.
- Code beats env in both (measured: code `WithEndpoint` / `o.Endpoint` sent to the black hole although the env pointed at the collector; code timeout 3 s beat env 500 ms in both). This is the opposite of Java; a shared env block cannot override a hard-coded option.
- Neither SDK reads `TRACEPARENT` by itself (measured: new trace id in both with the variable set). Go: extract once with `propagation.TraceContext{}.Extract(ctx, &envcar.Carrier{})`; inject into a child with `envcar.Carrier{SetEnvFunc}` appending to the child's `cmd.Env`. .NET: `EnvironmentVariableCarrier.CurrentProcess` + `Propagators.DefaultTextMapPropagator`, then write into `psi.Environment`.
- Parent->child probe: parent and child spans share trace id `0af7651916cd43dd8448eb211c80319c` in both languages; the child's parent span id is the parent span (Go `206a8b76219d6a8e`, .NET `8588ef3de88686fc`).
- .NET only collects an `ActivitySource` that is registered with `AddSource(name)`; with no registration `StartActivity` returns null and nothing is exported (measured). Meters need `AddMeter`. This is the top silent failure of .NET setups.
- No .NET 10 runtime component reads `TRACEPARENT` from the environment: `Activity.Current` is null at startup with the variable set, and `DistributedContextPropagator` is documented as header/carrier based. Inbound HTTP via ASP.NET Core is the only built-in reader of W3C headers.
- Libraries: Go library depends on `go.opentelemetry.io/otel` + `/trace` (API) only; .NET library depends on `System.Diagnostics.DiagnosticSource` (`ActivitySource`, `Meter`) only. Only the application owns the SDK, exporter and `Dispose`/`Shutdown`.
- Logs: Go `slog` -> `otelslog` handler (0.21.0, unstable version number) with `InfoContext(ctx, ...)` to correlate; .NET `ILogger` -> `loggerFactory.AddOpenTelemetry(...)`. Measured: Go log carried the span's trace id; .NET log record trace id was that of the active `Activity`.
- CS-OBS-29 stays a C# row but shrinks to the .NET API names; the language-neutral part is `TEL-CORR-05` and a new Go sibling row (finding 10).

## Findings

### 1. Packages, versions, stability

As of 2026-12-04:

| | Go | .NET |
|---|---|---|
| Core | `go.opentelemetry.io/otel` v1.48.0 (2026-12-03) per [release](https://api.github.com/repos/open-telemetry/opentelemetry-go/releases/latest) | `OpenTelemetry` 1.21.0 (2026-11-11), 1.22.0-rc.1 prerelease (2026-12-02) per [releases](https://api.github.com/repos/open-telemetry/opentelemetry-dotnet/releases?per_page=6) |
| Status page | Traces / Metrics / Logs: Stable ([Go status](https://opentelemetry.io/docs/languages/go/)) | Traces / Metrics / Logs: Stable ([.NET status](https://opentelemetry.io/docs/languages/dotnet/)) |
| OTLP exporter | `otlptrace/otlptracehttp` v1.48.0, `otlploghttp` v0.24.0 (logs exporter still 0.x; resolved by `go mod tidy`, see go.mod listing in [go-env.out](lang-go-dotnet/scratch/)) | `OpenTelemetry.Exporter.OpenTelemetryProtocol` 1.21.0 (resolved by `dotnet publish`, `probe.deps.json`) |
| Env carrier | `contrib/propagators/envcar` v0.72.0 (2026-10-02), no stable version ([pkg.go.dev](https://pkg.go.dev/go.opentelemetry.io/contrib/propagators/envcar)) | `EnvironmentVariableCarrier` in `OpenTelemetry.Api` 1.21.0 ([source](https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Api/Context/Propagation/EnvironmentVariableCarrier.cs)) |
| Log bridge | `contrib/bridges/otelslog` v0.21.0 ([pkg.go.dev](https://pkg.go.dev/go.opentelemetry.io/contrib/bridges/otelslog)) | `OpenTelemetryLoggerOptions` / `AddOpenTelemetry` in `OpenTelemetry` 1.21.0 |
| HTTP instrumentation | `otelhttp` v0.72.0, no stable version, several deprecated options ([pkg.go.dev](https://pkg.go.dev/go.opentelemetry.io/contrib/instrumentation/net/http/otelhttp)) | `OpenTelemetry.Instrumentation.AspNetCore` / `.Http` (not probed) |

Go 1.48.0 release notes relevant to rules ([release](https://api.github.com/repos/open-telemetry/opentelemetry-go/releases/latest)): `log/global` moved to a deprecated compatibility module (use `otel.GetLoggerProvider` / `SetLoggerProvider`), `bridge/opentracing` and `bridge/opencensus` deprecated and frozen, an `http`/`https` scheme in an endpoint variable now overrides `OTEL_EXPORTER_OTLP_INSECURE`, `OTEL_GO_X_CARDINALITY_LIMIT` removed (use `WithCardinalityLimit`), negative or overflowing timeout variables rejected, OTLP HTTP exporters no longer pull gRPC dependencies.

.NET 1.22.0-rc.1 pre-announces behaviour a CLI must know ([releases](https://api.github.com/repos/open-telemetry/opentelemetry-dotnet/releases?per_page=6)): `ExportProcessorType.Simple` will export on a processor thread, so `ForceFlush()` and its result are the only way to wait; ambient baggage no longer flows out of awaited async methods (`OpenTelemetry.Baggage.AllowUnsafeLegacyFlow` restores it temporarily). The experimental disk retry (`OTEL_DOTNET_EXPERIMENTAL_OTLP_RETRY=disk`) now rejects group/world-writable parent directories; `OTEL_DOTNET_EXPERIMENTAL_OTLP_DISK_RETRY_CHECK_PERMISSIONS=false` disables the check ([OTLP README](https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md)). Disk retry is experimental: do not rely on it for delivery in CI.

### 2. Minimal correct setup: short-lived CLI

Go (verified build and run, `scratch/lang-go-dotnet/go/exit/main.go`):

```go
// CORRECT: shutdown reachable on every path, bounded, run() returns an error instead of exiting
func run() (err error) {
    ctx := context.Background()
    exp, err := otlptracehttp.New(ctx)                // env: OTEL_EXPORTER_OTLP_*
    if err != nil { return err }
    tp := sdktrace.NewTracerProvider(sdktrace.WithBatcher(exp))
    otel.SetTracerProvider(tp)
    defer func() {
        c, cancel := context.WithTimeout(context.Background(), 5*time.Second)
        defer cancel()
        err = errors.Join(err, tp.Shutdown(c))       // never fail the tool because telemetry failed: log, do not return, if policy says so
    }()
    // ... work ...
    return nil
}
func main() { if err := run(); err != nil { fmt.Fprintln(os.Stderr, err); os.Exit(1) } } // exit AFTER run() returned
```

```go
// WRONG: defer is skipped by os.Exit and log.Fatal
tp := sdktrace.NewTracerProvider(sdktrace.WithBatcher(exp))
defer tp.Shutdown(ctx)
if err := work(); err != nil { log.Fatal(err) } // 0 spans delivered (measured)
```

.NET (verified build and run, `scratch/lang-go-dotnet/dotnet/Program.cs`):

```csharp
// CORRECT: explicit provider, registered source, Dispose on the way out (or ForceFlush before Exit)
var src = new ActivitySource("acme.tool");
using var tp = Sdk.CreateTracerProviderBuilder()
    .AddSource("acme.tool")                           // must equal the ActivitySource name
    .AddOtlpExporter()                                // protocol: set OTEL_EXPORTER_OTLP_PROTOCOL
    .Build()!;
int rc = Run();                                       // return an exit code, do not Exit inside
tp.ForceFlush(5000);                                  // optional when Dispose follows; required before Environment.Exit
return rc;                                            // `using` disposes the provider after the return value is computed
```

```csharp
// WRONG: nothing flushes at process end (measured 0 of 200 spans)
var tp = Sdk.CreateTracerProviderBuilder().AddSource("acme.tool").AddOtlpExporter().Build();
DoWork();
Environment.Exit(rc);
```

The .NET getting-started page ([page](https://opentelemetry.io/docs/languages/dotnet/getting-started/)) shows only a server with the console exporter and says nothing about flush on exit: the CLI rule is not in the official docs and rests on the measurement in finding 4.

### 3. Minimal correct setup: service

Go: build the three providers once in `setupOTelSDK`, collect every `Shutdown` in a `shutdownFuncs` slice, defer the joined shutdown in `run()`, and use `signal.NotifyContext(context.Background(), os.Interrupt)` so a signal returns through `run()` ([Go getting started](https://opentelemetry.io/docs/languages/go/getting-started/)). The page itself calls `log.Fatalln(err)` only after `run()` returned, so its deferred shutdown already ran. HTTP: `otelhttp.NewHandler` wraps a server handler, `otelhttp.NewTransport` wraps a client `RoundTripper` and injects headers ([otelhttp](https://pkg.go.dev/go.opentelemetry.io/contrib/instrumentation/net/http/otelhttp)); it is a 0.x module, pin it.

.NET: use `Host`/`WebApplication` with `builder.Services.AddOpenTelemetry().WithTracing(t => t.AddSource(...).AddAspNetCoreInstrumentation().AddOtlpExporter()).WithMetrics(m => m.AddMeter(...))`; the host disposes the providers on graceful stop. A service that is killed (SIGKILL) loses the last batch in both languages (see [delivery-and-loss](../telemetry-runtime/delivery-and-loss.md)). Per `TEL-CORR-08` a service takes request context from request headers (ASP.NET Core and `otelhttp` do this) and uses the startup `TRACEPARENT` only as a span link (finding 6).

### 4. Exit and flush experiments

Setup: `otel/opentelemetry-collector-contrib:0.166.0` with a `file` exporter, container `tel-w2-lang-go-dotnet-col` on `127.0.0.1:44001` (HTTP) and `44002` (gRPC), probes run in `golang:1.26` and `mcr.microsoft.com/dotnet/sdk:10.0` on the host network; `N=200` spans, each scenario its own `service.name`; counts via `scratch/lang-go-dotnet/count.py`. Commands: `sh scratch/lang-go-dotnet/go/exit-matrix.sh` and `sh scratch/lang-go-dotnet/dotnet/exit-matrix.sh`. "Tuned" = queue size above N and a 1 s batch delay (Go `WithMaxQueueSize(n+10)`, `WithBatchTimeout(1s)`; .NET `MaxQueueSize=max(n+10,512)`, `ScheduledDelayMilliseconds=1000`; a .NET queue smaller than the 512 batch size throws at `Build()`: first run failed with an exception at `InvokeBuild`).

| Scenario | Go delivered / 200 (default, tuned) | .NET delivered / 200 (default, tuned) |
|---|---|---|
| explicit `Shutdown()` / `Dispose()` then return | 200, 200 (shutdown 4-9 ms) | 200, 200 (run 280-370 ms incl. runtime start) |
| deferred shutdown + normal return | 200, 200 | n/a (`using` equivalent of Dispose) |
| deferred shutdown + `os.Exit(0)` | 0, 0 | n/a |
| deferred shutdown + `log.Fatal` | 0, 0 | n/a |
| `ForceFlush` then `os.Exit(0)` / `ForceFlush(5000)` then `Environment.Exit(0)` | 200, 200 | 200, 200 (`flush=True`) |
| `Environment.Exit(0)` / `os.Exit` with no flush | 0 | 0, 0 |
| plain return, no shutdown | 0, 0 | 0, 0 |

Per-run counts: `go-exit.counts`, `dn-exit.counts` (the `go-shutdown-t0` and `dn-dispose-t0` totals read 400 because the scenario ran twice after an aborted first matrix; per-run value is 200).

Queue overflow (`N=5000`, one run each, `go-big.counts`, `dn-exit.counts`): Go default delivered 3584, Go tuned 5000. .NET default delivered 2560 (label `dn-big2`; tuned 5000 per run, the `dn-big-t1` total 10000 is two runs). Both defaults drop spans silently when the producer outruns the exporter; nothing is logged at default verbosity. Rule: a short-lived step emits a handful of spans, not one per file.

Shutdown blocking on an unreachable endpoint (black-hole TCP listener on `44020` that accepts and never answers, `scratch/lang-go-dotnet/blackhole.py`): Go `Shutdown` with default timeout blocked 10.009 s (the 5 s context did not shorten it: the call returned `err=<nil>` after the exporter's own 10 s; context deadline was 20 s in the env probe, so this measures the exporter timeout, not the context); .NET `Dispose()` blocked 5.195 s with default env. A CLI in a CI step with a dead collector therefore adds 5-10 s unless the timeout is lowered (finding 5).

### 5. Environment variables

All rows measured with the probes in `scratch/lang-go-dotnet/go/env-matrix.sh` and `dotnet/env-matrix.sh` (outputs `go-env.out`, `dn-env.out`, counts `*.counts`).

| Question | Go (otel 1.48.0) | .NET (OpenTelemetry 1.21.0) |
|---|---|---|
| `OTEL_SDK_DISABLED=true` | NOT honoured: 1 span delivered; spec matrix `-` ([matrix](https://github.com/open-telemetry/opentelemetry-specification/blob/main/spec-compliance-matrix.md)); `NewTracerProvider` reads only sampler and span-limit env ([provider.go](https://github.com/open-telemetry/opentelemetry-go/blob/main/sdk/trace/provider.go)) | Honoured: `StartActivity` returned null, 0 spans, matrix `+` |
| `OTEL_EXPORTER_OTLP_PROTOCOL` default | exporter package fixes the transport (`otlptracehttp` = HTTP/protobuf, HTTP port 44001 worked) | gRPC; unset + HTTP port delivered 0, unset + gRPC port 44002 delivered 1 span ([OTLP README](https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md)); values `grpc`, `http/protobuf` |
| `OTEL_EXPORTER_OTLP_TIMEOUT` unit | ms: `2` -> shutdown 4 ms, `2000` -> 2.004 s, unset -> 10.009 s | ms: `2` -> 246 ms total, `2000` -> 2.256 s, unset -> 5.195 s; maps to `TimeoutMilliseconds` |
| Spec text | "milliseconds", default 10000 ([OTLP exporter config](https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/)) | same |
| Code vs env endpoint | code wins: `WithEndpoint(black hole)` beat env collector (10.011 s block, 0 spans at collector) | code wins: `o.Endpoint` beat env (5.242 s, 0 spans); README: setters take precedence |
| Code vs env timeout | code wins: `WithTimeout(3s)` beat env 500 -> 3.002 s | code wins: `TimeoutMilliseconds=3000` beat env 500 -> 3.236 s |
| Scheme in endpoint | v1.48.0: `http`/`https` scheme overrides `OTEL_EXPORTER_OTLP_INSECURE` | n/a (not probed) |
| Library-specific vars | `OTEL_GO_X_*` experimental flags, `OTEL_METRIC_EXPORT_MAX_BATCH_SIZE` now read by `NewPeriodicReader` | `OTEL_DOTNET_EXPERIMENTAL_OTLP_RETRY`, `..._DISK_RETRY_CHECK_PERMISSIONS`, `..._EMIT_EVENT_LOG_ATTRIBUTES` |

Consequence for shared env blocks: `OTEL_EXPORTER_OTLP_TIMEOUT` is safe to share between Go and .NET (both ms) and is unsafe to share with Python, which reads seconds ([lang-python-js](lang-python-js.md)). `OTEL_SDK_DISABLED` is not a Go off switch.

### 6. TRACEPARENT: extract once, inject into a child copy

Neither runtime reads it automatically. Go: with `TRACEPARENT` set and no extract, the span got a fresh trace id `233227d2...` and `parent-remote` zero (`go-env.out`). .NET: `Activity.Current` was null and the new span got a fresh id `824501b1...` (`dn-env.out`). The .NET runtime docs describe `DistributedContextPropagator` as encoding context "over any network protocol that supports string key-value pairs" with `Inject(Activity, carrier, setter)` and header-style `Extract*` methods; none reads the process environment ([MS Learn](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.distributedcontextpropagator), [concepts](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/distributed-tracing-concepts): only ASP.NET and `System.Net.Http` decode HTTP headers). Probe confirms no component reads it for `Activity.Current`. The env carrier spec is Stable at 1.63.0 ([env-carrier spec via correlation dive](../telemetry-correlation.md)); the packages: Go `envcar` 0.72.0 (no stable version), .NET `EnvironmentVariableCarrier` in `OpenTelemetry.Api` 1.21.0.

Go carrier API ([pkg.go.dev](https://pkg.go.dev/go.opentelemetry.io/contrib/propagators/envcar)): `envcar.Carrier{SetEnvFunc func(k, v string)}`, `Get` and `Keys` read the current process env with normalised keys, `Set` calls `SetEnvFunc` (no-op when nil). The doc says to extract once at startup, not to use `os.Setenv` as `SetEnvFunc`, and not to carry sensitive context. Verified code (`go/env/main.go`):

```go
// CORRECT: extract ONCE at startup
prop := propagation.NewCompositeTextMapPropagator(propagation.TraceContext{}, propagation.Baggage{})
base := prop.Extract(context.Background(), &envcar.Carrier{})   // invalid span context if unset: harmless
ctx, span := tracer.Start(base, "run")                          // child of the CI span, or a root if none

// CORRECT: inject into a COPY of the environment for the child
cmd := exec.CommandContext(ctx, tool, args...)
env := os.Environ()                                             // inherit by default (TEL-CORR-05)
prop.Inject(ctx, &envcar.Carrier{SetEnvFunc: func(k, v string) { env = append(env, k+"="+v) }})
cmd.Env = env
```

```go
// WRONG: process-wide write races concurrent spawns
prop.Inject(ctx, &envcar.Carrier{SetEnvFunc: func(k, v string) { os.Setenv(k, v) }})
```

Note `append(env, "TRACEPARENT=...")` after an inherited `TRACEPARENT=...` leaves two entries; Go's `os/exec` dedups so the LAST entry wins (documented in `exec.Cmd.Env`: "If Env contains duplicate environment keys, only the last value in the slice for each duplicate key is used"). UNVERIFIED in this run, not probed; rely on the later write winning only after checking the pinned Go version or filtering the key first.

.NET (verified, `dotnet/Program.cs`):

```csharp
// CORRECT: extract ONCE at startup (OpenTelemetry.Api 1.21.0)
var pc = Propagators.DefaultTextMapPropagator.Extract(
    default, EnvironmentVariableCarrier.CurrentProcess,
    (c, k) => EnvironmentVariableCarrier.Get(c, k));
using var run = source.StartActivity("run", ActivityKind.Internal, pc.ActivityContext); // default context => new root

// CORRECT: inject into a ProcessStartInfo copy
var env = new Dictionary<string, string?>();
Propagators.DefaultTextMapPropagator.Inject(
    new PropagationContext(run!.Context, Baggage.Current), env,
    (c, k, v) => EnvironmentVariableCarrier.Set(c, k, v));
foreach (var kv in env) psi.Environment[kv.Key] = kv.Value;     // psi only
```

```csharp
// WRONG: process-wide, races concurrent spawns
Environment.SetEnvironmentVariable("TRACEPARENT", run.Id);
```

The carrier normalises keys: ASCII letters upper-cased, other characters become `_`, a leading digit gets `_`, so `traceparent` -> `TRACEPARENT`; `Set` writes only normalised names and `Get` never matches non-normalised carrier keys ([source](https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Api/Context/Propagation/EnvironmentVariableCarrier.cs)). `CurrentProcess` is a snapshot taken on first access (do not rely on it seeing later changes).

Parent->child probe result (`go-env.trace-ids`, `dn-env.trace-ids`; caller `TRACEPARENT=00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01`):

```
go-parent  0af7651916cd43dd8448eb211c80319c parent=b7ad6b7169203331
go-child   0af7651916cd43dd8448eb211c80319c parent=206a8b76219d6a8e   (span of go-parent)
dn-parent  0af7651916cd43dd8448eb211c80319c parent=b7ad6b7169203331
dn-child   0af7651916cd43dd8448eb211c80319c parent=8588ef3de88686fc   (span of dn-parent)
```

The probe child received `OTEL_SERVICE_NAME=go-child` / `dn-child` explicitly (child resource name differs from the parent's), which is the `TEL-CORR-05` rule against forwarding the wrapper's name. A service uses the extracted context as a link, not a parent (`TEL-CORR-08`): Go `trace.WithLinks(trace.LinkFromContext(base))`, .NET `new ActivityLink(pc.ActivityContext)` passed to `StartActivity(..., links: ...)`. Link usage was not probed here: UNVERIFIED beyond API existence.

### 7. Log bridges

Go: `otelslog.NewHandler(name, otelslog.WithLoggerProvider(lp))` or `otelslog.NewLogger(...)`; with no provider option it uses the global provider ([pkg.go.dev](https://pkg.go.dev/go.opentelemetry.io/contrib/bridges/otelslog)). Probe: `l.InfoContext(c, "hello from slog", "k", "v")` arrived with `traceId` equal to the active span's (`287693fc...`); `l.Info(...)` without a context carries no trace id (API takes `context.Context`; not probed separately). Use `slog` with the `*Context` methods. Logs SDK `sdk/log` v1.48.0 Stable, `otlploghttp` v0.24.0, `otelslog` v0.21.0: stability labels disagree with version numbers (finding in Contested). In a CLI, keep stdout for data and send the bridge in addition to a stderr handler ([go-observability](../go-observability.md) covers the stderr discipline; not re-derived here). The `log/global` package is deprecated in 1.48.0 ([release](https://api.github.com/repos/open-telemetry/opentelemetry-go/releases/latest)).

.NET: `LoggerFactory.Create(l => l.AddOpenTelemetry(o => o.AddOtlpExporter()))` (or `builder.Logging.AddOpenTelemetry` in a host). Probe: the `ILogger` record carried the `traceId` of the `Activity.Current` at log time (`dn-log`, one log record, scope `probe`). Logs are delivered by their own provider: dispose the `LoggerFactory` (done in the probe by `using`) or the records are lost on exit by the same mechanism as spans (not separately probed: UNVERIFIED for logs).

### 8. Library versus application

Official wording: "If you're instrumenting a library, only install the OpenTelemetry API package for your language" ([Go instrumentation](https://opentelemetry.io/docs/languages/go/instrumentation/), [.NET instrumentation](https://opentelemetry.io/docs/languages/dotnet/instrumentation/)). Go: library imports `go.opentelemetry.io/otel` (global `otel.Tracer`, `otel.Meter`) and `.../trace`, never `.../sdk`, never calls `SetTracerProvider`; the application sets the provider. Go also lets a library accept an optional `trace.TracerProvider` (documented pattern by otelhttp options; not re-verified here). .NET: the library declares `new ActivitySource("Acme.Lib", version)` and `new Meter(...)` from `System.Diagnostics`; the page says to register one source per component and that "the name of each ActivitySource must match a name passed to AddSource" ([page](https://opentelemetry.io/docs/languages/dotnet/instrumentation/)). Library docs must state the source and meter names so an application can `AddSource`; measured silent failure when it does not: `nosource span trace id=NULL(no listener)`, 0 spans. Neither official language page contains a dedicated "library author" checklist (Go libraries page and .NET libraries page are consumer-side only, fetched 2026-12-04).

### 9. Lint and analyzer names

- Go: `gocritic` checker `exitAfterDefer` ("Detects calls to exit/fatal inside functions that use defer", enabled by default; [go-critic](https://go-critic.com/overview.html#exitafterdefer)) catches `log.Fatal` / `os.Exit` in a function with a `defer`, including `defer tp.Shutdown`. `revive` rule `deep-exit` (flags `os.Exit`/`log.Fatal` outside `main`/`init`): UNVERIFIED this session (not fetched). `contextcheck` and `noctx` (flag missing context propagation) exist in golangci-lint: UNVERIFIED this session.
- .NET: no OpenTelemetry-specific Roslyn analyzer was found or fetched; do not cite one. Use the compiler/CA analyzers: `CA2000` (dispose objects before losing scope) would flag a `TracerProvider` that is never disposed, UNVERIFIED this session. Use the greps in the normative section.

### 10. CS-OBS-29 replacement

Current row (from [telemetry-correlation §Applied to the fleet](../telemetry-correlation.md)) is already aligned with `TEL-CORR-05`: no removal of `TRACEPARENT`/`TRACESTATE`/`BAGGAGE`, write only if the wrapped tool documents reading them, never `SetEnvironmentVariable`, never write `OTEL_EXPORTER_OTLP_*HEADERS` into the child. Evidence from this dive adds three things and removes one:

Proposed language-neutral text (the `TEL-CORR-05` family; one row per language below it):

> Inherit the caller's trace context by default: never remove `TRACEPARENT`, `TRACESTATE`, `BAGGAGE`, `OTEL_RESOURCE_ATTRIBUTES` from a child's environment, and write them only when the wrapped tool's pinned documentation says it reads them, then only into the child's own environment copy, never process-wide. Extract the caller's context once at startup with the language's env-carrier extractor; neither the Go nor the .NET runtime or SDK does it for you. Never forward your own `OTEL_SERVICE_NAME` or any `OTEL_EXPORTER_OTLP_*HEADERS` to the child.

C#-specific (keep in the row): the API names `EnvironmentVariableCarrier.CurrentProcess`, `Propagators.DefaultTextMapPropagator.Inject(..., env, EnvironmentVariableCarrier.Set)`, `psi.Environment` as the only write target, and the greps `psi.Environment\["TRACEPARENT"\]` / `SetEnvironmentVariable\("(TRACEPARENT|TRACESTATE|BAGGAGE)"`. Drop `Activity.Baggage`/`context.Baggage` hits from the "red" description: they remain pass-by-design but the baggage ambient-flow change in 1.22.0-rc.1 (finding 1) means a baggage read after `await` may be empty; add "read `Baggage.Current` before the first `await`" as a note, not a rule (UNVERIFIED for 1.21.0 behaviour, rc text only).

Go sibling row text: `psi.Environment` becomes `cmd.Env`; the only carrier is `envcar.Carrier{SetEnvFunc}` appending to an `os.Environ()` copy; forbidden: `os.Setenv("TRACEPARENT", ...)` and `cmd.Env = []string{...}` that drops the inherited env without re-adding it.

### 11. Experiment record

All under `.agents/research/telemetry-languages/scratch/lang-go-dotnet/` (small scripts, configs and captured outputs; binaries, module and NuGet caches live in `~/.cache/research-lang/telemetry-tools/lang-go-dotnet/`).

- `collector.yaml`: otlp receivers 44001 (HTTP) / 44002 (gRPC), `file` exporters.
- `blackhole.py 44020`: accepts and never replies; stopped after the run (kill, then `ps` showed 0 processes).
- `go/main.go` -> `go/exit/main.go`, `go/env/main.go`, `go/build.sh`, `go/run.sh`, `go/run2.sh`, `go/exit-matrix.sh`, `go/env-matrix.sh`; outputs `go-exit.out`, `go-exit.counts`, `go-big.counts`, `go-env.out`, `go-env.counts`, `go-env.trace-ids`.
- `dotnet/Program.cs`, `dotnet/probe.csproj`, `dotnet/run.sh`, `dotnet/exit-matrix.sh`, `dotnet/env-matrix.sh`; outputs `dn-exit.out`, `dn-exit.counts`, `dn-env.out`, `dn-env.counts`, `dn-env.trace-ids`.
- Container `tel-w2-lang-go-dotnet-col` removed; no other container left running for this slug.
- Caveat: one zsh word-splitting error made an early `dn-big` run use the default endpoint (0 delivered); it was rerun as `dn-big2` with explicit `-e` arguments.

## Normative guidance candidates

1. **Go: no `os.Exit` or `log.Fatal` on any path that crossed a provider constructor.** `main` calls `run() error`, prints the error, and exits only after `run` returned. Why: `defer tp.Shutdown` is skipped (0 of 200 spans delivered). Verify: `git ls-files -z '*.go' | xargs -0 -r grep -nE '(os\.Exit|log\.Fatal(f|ln)?)\(' ` returns hits only in `func main`; lint `gocritic` `exitAfterDefer`.
2. **Go: every `NewTracerProvider`/`NewMeterProvider`/`NewLoggerProvider` has a bounded `Shutdown` on the exit path.** Why: nothing else flushes. Verify: `git ls-files -z '*.go' | xargs -0 -r grep -nE 'sdk(trace|metric|log)\.New(Tracer|Meter|Logger)Provider'` and each hit's file also contains `.Shutdown(`; reading heuristic: the shutdown context has its own `context.WithTimeout`.
3. **.NET: flush before any `Environment.Exit` and `Dispose` the provider.** Call `tp.ForceFlush(<ms>)` (check the bool) before `Environment.Exit`, and hold the provider in a `using`. Why: no implicit flush at process end (0 of 200 delivered with `Exit` and with plain return). Verify: `git ls-files -z '*.cs' | xargs -0 -r grep -nE 'Environment\.Exit\('` and each hit has `ForceFlush` earlier in the same method; `git ls-files -z '*.cs' | xargs -0 -r grep -nE '\.Build\(\)'` on provider builders is paired with `using`/`Dispose`.
4. **.NET: every `ActivitySource`/`Meter` name is registered with `AddSource`/`AddMeter`.** Why: unregistered sources return null and export nothing, silently. Verify: for each `new ActivitySource("X"` / `new Meter("X"` hit, `AddSource("X"` / `AddMeter("X"` (or a documented wildcard such as `"Acme.*"`) exists in the application project; add a test that asserts a captured activity from an `ActivityListener`.
5. **Set `OTEL_EXPORTER_OTLP_PROTOCOL` explicitly for .NET.** Why: default is gRPC, Go HTTP exporters and the Collector's HTTP port 4318 expect `http/protobuf` (0 delivered on mismatch). Verify: `git ls-files -z | xargs -0 -r grep -nE 'OTEL_EXPORTER_OTLP_PROTOCOL'` present in each run config that sets an endpoint; or `o.Protocol = OtlpExportProtocol.HttpProtobuf` in code.
6. **Treat `OTEL_EXPORTER_OTLP_TIMEOUT` as milliseconds in Go and .NET and cap it for CLI steps (for example `2000`).** Why: the default blocks exit 10 s (Go) / 5 s (.NET) against a dead endpoint. Verify: `git ls-files -z | xargs -0 -r grep -nE 'OTEL_EXPORTER_OTLP_TIMEOUT=[0-9]+'`; a value below 100 in a Go/.NET job is a seconds-vs-ms mistake; never place the variable in a block shared with Python (seconds).
7. **Do not rely on `OTEL_SDK_DISABLED` in Go.** Guard provider construction in code on the variable (or a project flag). Why: the Go SDK ignores it (1 span delivered). Verify: `git ls-files -z '*.go' | xargs -0 -r grep -nE 'OTEL_SDK_DISABLED'` must show an `os.Getenv`/`LookupEnv` guard before `NewTracerProvider`, or the repo documents that the flag is unsupported.
8. **Do not put hard-coded endpoints or timeouts in code that is also configured by env.** Why: code beats env in both SDKs, so the env block silently stops working. Verify: `git ls-files -z '*.go' | xargs -0 -r grep -nE 'WithEndpoint\(|WithInsecure\(|WithTimeout\('` and `git ls-files -z '*.cs' | xargs -0 -r grep -nE '\.Endpoint *= *new Uri|TimeoutMilliseconds *='` each carry a one-line comment saying why code owns the value.
9. **Extract the caller's `TRACEPARENT` exactly once at startup with the env carrier; never read it per call.** Go `prop.Extract(ctx, &envcar.Carrier{})`; .NET `EnvironmentVariableCarrier.CurrentProcess`. Why: no runtime does it for you; repeated extraction sees later environment changes (envcar doc). Verify: `git ls-files -z '*.go' | xargs -0 -r grep -nE 'envcar\.Carrier\{'` has at most one `Extract` call site per binary; `.cs`: `grep -nE 'EnvironmentVariableCarrier\.(CurrentProcess|Capture)'` has one site.
10. **Inject into the child's environment copy only.** Go `cmd.Env` from `os.Environ()` plus `envcar.Carrier{SetEnvFunc}`; .NET `psi.Environment`. Why: a process-wide write races concurrent spawns (`TEL-CORR-05`). Verify: `git ls-files -z '*.go' | xargs -0 -r grep -nE 'os\.Setenv\("(TRACEPARENT|TRACESTATE|BAGGAGE)"'` and `git ls-files -z '*.cs' | xargs -0 -r grep -nE 'SetEnvironmentVariable\("(TRACEPARENT|TRACESTATE|BAGGAGE)"'` print nothing; a fake-child test asserts the child sees the caller's trace id.
11. **A service uses the startup `TRACEPARENT` as a link, not a parent** (`TEL-CORR-08`). Verify: in service code the extracted context feeds `trace.WithLinks(...)` (Go) or `ActivityLink` (.NET), not `tracer.Start(extractedCtx, ...)` for request spans.
12. **Go: never pass `os.Setenv` as `SetEnvFunc`.** Why: envcar doc forbids modifying the application's own context env. Verify: `git ls-files -z '*.go' | xargs -0 -r grep -nE 'SetEnvFunc *: *os\.Setenv|SetEnvFunc.*os\.Setenv'` prints nothing.
13. **Libraries depend on the API only.** Go: no import of `go.opentelemetry.io/otel/sdk` or `.../exporters/` in a library module; .NET: reference `System.Diagnostics.DiagnosticSource` only, never `OpenTelemetry` or an exporter package. Why: the application owns lifecycle; SDK in a library causes duplicate providers. Verify: `git ls-files -z 'go.mod' '**/go.mod' | xargs -0 -r grep -nE 'go\.opentelemetry\.io/otel/(sdk|exporters)'` in library modules prints nothing; `git ls-files -z '*.csproj' | xargs -0 -r grep -nE 'Include="OpenTelemetry(\.Exporter[^"]*)?"'` prints nothing for library projects.
14. **Go libraries and application code never call `otel.SetTracerProvider` outside the one setup function**; library code uses `otel.Tracer("<import path>")`. Verify: `git ls-files -z '*.go' | xargs -0 -r grep -nE 'otel\.Set(Tracer|Meter|Logger)Provider'` has one hit in the application's setup file.
15. **Pin all OpenTelemetry modules of one language to one release.** Go: `otel`, `sdk`, `otlptracehttp` at the same `v1.N.0`; contrib modules (0.x) pinned exactly. .NET: `OpenTelemetry`, `.Api`, `.Exporter.OpenTelemetryProtocol` at one version, no floating `*`. Why: contrib/exporter modules are 0.x and break on minor changes. Verify: `git ls-files -z '*.csproj' | xargs -0 -r grep -nE 'Include="OpenTelemetry[^"]*" +Version="(\*|\[?[0-9.]*\*)'` prints nothing (my probe used `*` only to discover the latest, never copy it); `go.mod` shows identical `go.opentelemetry.io/otel*` core versions.
16. **Size the span queue to the burst or emit fewer spans.** Go `WithMaxQueueSize`, .NET `BatchExportProcessorOptions.MaxQueueSize` (must be >= `MaxExportBatchSize`, 512, or `Build()` throws). Why: 5000 spans delivered 3584 (Go) and 2560 (.NET) at defaults. Verify: reading heuristic: any loop creating a span per item has either a bounded count or a queue-size setting.
17. **Use `slog.*Context`/`ILogger` with an active span for log correlation; keep bridge providers shut down at exit.** Why: records only carry a trace id when a context/activity is current. Verify: `git ls-files -z '*.go' | xargs -0 -r grep -nE 'slog\.(Info|Warn|Error|Debug)\('` flags context-less calls in code that runs inside a span; the logger provider's `Shutdown` is in the same exit path as the tracer's.
18. **Never read a trace id from an env var by hand in Go/.NET to build a span context.** Use the carrier. Why: hand parsing misses `tracestate`, flags and validation. Verify: `git ls-files -z '*.go' '*.cs' | xargs -0 -r grep -nE 'Getenv\("TRACEPARENT"\)|GetEnvironmentVariable\("TRACEPARENT"\)'` prints nothing outside a test fixture.

## AI-agent angle

| Mistake an LLM makes | Why it compiles but is wrong | Mechanical catch |
|---|---|---|
| `defer tp.Shutdown(ctx)` in a `main` that later calls `log.Fatal`/`os.Exit` | defer skipped, 0 spans | rule 1 grep; `gocritic exitAfterDefer` |
| Using `otlptracegrpc`/`stdouttrace` copied from old tutorials in a CLI | wrong transport vs HTTP collector port; stdout pollution | `grep -nE 'otlptracegrpc|stdouttrace'` in CLI binaries |
| `import "go.opentelemetry.io/otel/log/global"` (pre-1.48 idiom) | deprecated compatibility module in 1.48.0 | `grep -nE 'otel/log/global'` |
| `bridge/opentracing`, `bridge/opencensus` for new code | deprecated, frozen at 1.48.0 | `grep -nE 'otel/bridge/(opentracing|opencensus)'` |
| `semconv/v1.xx` import at an old version by habit | stale attribute names; 1.48.0 adds v1.45.0 / v1.44.0 | `grep -nE 'otel/semconv/v1\.[0-9]+'` and compare to the pinned latest |
| Setting `OTEL_SDK_DISABLED=true` and expecting Go to be silent | ignored by the Go SDK | rule 7 grep |
| `OTEL_EXPORTER_OTLP_TIMEOUT=10` meaning ten seconds in Go/.NET | milliseconds: 10 ms, spans dropped | rule 6 grep (values < 100) |
| `Environment.SetEnvironmentVariable("TRACEPARENT", ...)` | process-wide race | rule 10 grep |
| `new ActivitySource("x")` without `AddSource("x")` | silent null activities | rule 4 grep and a listener test |
| `AddOtlpExporter()` with HTTP endpoint and no protocol | default gRPC | rule 5 grep |
| `TracerProvider` never disposed, `Environment.Exit` | no flush at exit | rule 3 grep |
| `Sdk.CreateTracerProviderBuilder()` in a library | duplicates provider, library owns lifecycle | rule 13 grep |
| `trace.NewTracerProvider`/`otel.SetTracerProvider` inside a library `init()` | global side effect | rule 14 grep |
| `psi.Environment.Clear()`, `cmd.Env = []string{"X=1"}` | drops inherited trace context | `grep -nE 'Environment\.Clear\(\)|cmd\.Env *= *\[\]string\{'` |
| `Activity.Current.SetTag(...)` without null check | null when no listener | `grep -nE 'Activity\.Current\.[A-Za-z]'` without `?.` |
| Passing `os.Setenv` as `envcar` `SetEnvFunc` | doc forbids; process-wide | rule 12 grep |

## Contested / evolving

- Go stability labels versus version numbers: the status page says Stable for logs, but `sdk/log` and `otlploghttp` exports sit at 0.x (`otlploghttp` v0.24.0 resolved by `go mod tidy`) and `otelslog` is 0.21.0. As of 2026-12, treat the Go logs path as Stable at the SDK API and still-0.x at bridge/exporter level; pin exactly. Trend: 1.48.0 made `stdoutlog` stable.
- Go `OTEL_SDK_DISABLED`: still unsupported as of 1.48.0 per the compliance matrix and a measurement. A future SDK may add it; the guard in rule 7 stays correct either way.
- .NET baggage flow changes in 1.22.0-rc.1 (isolated per execution context) and `ExportProcessorType.Simple` on a processor thread are prerelease as of 2026-12-02; expect them in the next stable.
- Env carrier packages: the spec is Stable but the Go package has no v1 and the .NET type shipped in a stable API package; the Go doc's extract-once warning is the part most likely to be tightened.
- .NET 10 `DistributedContextPropagator`: documented against HTTP-style carriers; an environment-aware default is not documented. If the runtime ever reads `TRACEPARENT`, `TEL-CORR-05` plus rule 9 would double-extract; re-probe on each .NET major.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://api.github.com/repos/open-telemetry/opentelemetry-go/releases/latest | Go release v1.48.0 notes (primary) | 2026-12-03 | exact deprecations, env changes |
| https://opentelemetry.io/docs/languages/go/ | Go status table (primary) | 2026-12 | per-signal stability |
| https://opentelemetry.io/docs/languages/dotnet/ | .NET status table (primary) | 2026-12 | per-signal stability |
| https://api.github.com/repos/open-telemetry/opentelemetry-dotnet/releases?per_page=6 | .NET releases 1.21.0, 1.22.0-rc.1 (primary) | 2026-11/12 | breaking changes, disk retry |
| https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Api/Context/Propagation/EnvironmentVariableCarrier.cs | env carrier source (primary) | 2026-12 | normalisation rules, API |
| https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md | OTLP exporter README (primary) | 2026-12 | gRPC default, precedence, OTEL_DOTNET_* |
| https://pkg.go.dev/go.opentelemetry.io/contrib/propagators/envcar | envcar API doc (primary) | v0.72.0, 2026-10-02 | extract-once, no os.Setenv |
| https://pkg.go.dev/go.opentelemetry.io/contrib/bridges/otelslog | slog bridge doc (primary) | v0.21.0 | handler construction, stability |
| https://pkg.go.dev/go.opentelemetry.io/contrib/instrumentation/net/http/otelhttp | otelhttp doc (primary) | v0.72.0 | handler/transport, deprecations |
| https://github.com/open-telemetry/opentelemetry-go/blob/main/sdk/trace/provider.go | provider source (primary) | 2026-12 | env read by NewTracerProvider |
| https://github.com/open-telemetry/opentelemetry-specification/blob/main/spec-compliance-matrix.md | spec compliance matrix (primary) | 2026-12 | SDK_DISABLED Go `-`, .NET `+` |
| https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | SDK env var spec (primary) | 2026-12 | OTEL_SDK_DISABLED semantics |
| https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/ | OTLP exporter env docs | 2026-12 | timeout ms, default 10000 |
| https://opentelemetry.io/docs/languages/go/getting-started/ | Go getting started | 2026-12 | shutdown pattern, signals |
| https://opentelemetry.io/docs/languages/go/instrumentation/ | Go instrumentation guide | 2026-12 | API-only for libraries |
| https://opentelemetry.io/docs/languages/dotnet/instrumentation/ | .NET instrumentation guide | 2026-12 | AddSource match, API-only |
| https://opentelemetry.io/docs/languages/dotnet/getting-started/ | .NET getting started | 2026-12 | shows no flush guidance |
| https://opentelemetry.io/docs/languages/go/libraries/ | Go libraries page | 2026-12 | consumer-side only |
| https://opentelemetry.io/docs/languages/dotnet/libraries/ | .NET libraries page | 2026-12 | consumer-side only |
| https://github.com/open-telemetry/opentelemetry-go-contrib/releases | contrib releases | v1.47.0 / 0.72.0, 2026-10-02 | otelhttp/otelslog/autoexport changes |
| https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.distributedcontextpropagator | MS API reference | updated 2026-05 | carrier-based propagator |
| https://learn.microsoft.com/en-us/dotnet/core/diagnostics/distributed-tracing-concepts | MS concepts | updated 2026-03 | Activity.Current, HTTP-only auto context |
| https://go-critic.com/overview.html#exitafterdefer | gocritic checker | 2026-12 | exitAfterDefer |
| ../telemetry-correlation.md | wave-1 dive (TEL-CORR-*, CS-OBS-29 row) | 2026-12-04 | decisions built upon |
| lang-go-dotnet/ scratch outputs | own measurements | 2026-12-04 | reproducible counts |

## Spot-check (independent, 2026-12-04)

Method: primary sources re-fetched; each claim tried for refutation. No body text edited.

| Claim | Verdict | Source URL | Correction |
|---|---|---|---|
| Go otel v1.48.0 released 2026-12-03; `log/global` moved to deprecated module; `bridge/opentracing` and `bridge/opencensus` deprecated; `OTEL_GO_X_CARDINALITY_LIMIT` removed; `stdoutlog` stabilised; semconv v1.44.0/v1.45.0 added | confirmed | https://api.github.com/repos/open-telemetry/opentelemetry-go/releases/latest | none |
| Go 1.48.0: `http`/`https` scheme in endpoint overrides `OTEL_EXPORTER_OTLP_INSECURE` | confirmed | https://api.github.com/repos/open-telemetry/opentelemetry-go/releases/latest | none (release flags it as a breaking change; worth saying so) |
| .NET core-1.21.0 on 2026-11-11; 1.22.0-rc.1 on 2026-12-02; `Simple` no longer exports on the ending thread; `AllowUnsafeLegacyFlow`; `OTEL_DOTNET_EXPERIMENTAL_OTLP_DISK_RETRY_CHECK_PERMISSIONS=false` | confirmed | https://api.github.com/repos/open-telemetry/opentelemetry-dotnet/releases?per_page=6 | none (list was truncated at 100k chars; the "group/world-writable" wording was not seen) |
| `OTEL_SDK_DISABLED`: Go `-`, .NET `+` in spec compliance matrix | confirmed | https://github.com/open-telemetry/opentelemetry-specification/blob/main/spec-compliance-matrix.md | none |
| `OTEL_EXPORTER_OTLP_TIMEOUT` is milliseconds, default 10000 | confirmed | https://opentelemetry.io/docs/languages/sdk-configuration/otlp-exporter/ | The .NET README states no default and no unit for the variable (it only maps it to `TimeoutMilliseconds`); the "same" in the Spec row rests on the spec page, not the README. Spec page also says default protocol is "SDK-dependent". |
| .NET OTLP exporter default protocol is gRPC; setters beat env vars | confirmed | https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md | none |
| Go `envcar` v0.72.0 (2026-10-02), no stable version; `Carrier{SetEnvFunc}`; extract once; `os.Setenv` as `SetEnvFunc` | corrected | https://pkg.go.dev/go.opentelemetry.io/contrib/propagators/envcar | Doc says `os.Setenv` as `SetEnvFunc` is "discouraged", not forbidden (rule 12 "doc forbids" and the AI-agent row overstate it). Doc also says "Do not use this carrier for sensitive context" and the page notes v0.72.0 is not the latest version of its module; re-check the pin. |
| Go `exec.Cmd.Env`: for duplicate keys the last value wins (finding 6 marked UNVERIFIED) | confirmed | https://pkg.go.dev/os/exec#Cmd | Quote matches exactly; the UNVERIFIED flag can be dropped. |
| .NET `EnvironmentVariableCarrier` normalisation, `CurrentProcess` snapshot on first access, `Set` writes only normalised keys, `Get` ignores non-normalised carrier keys | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Api/Context/Propagation/EnvironmentVariableCarrier.cs | Minor: an empty key normalises to `_`; `Capture(...)` also exists (rule 9 grep already lists it). |
| gocritic `exitAfterDefer`: enabled by default, "Detects calls to exit/fatal inside functions that use defer" | confirmed | https://go-critic.com/overview.html | none |
| Go status page: Traces / Metrics / Logs Stable | confirmed | https://opentelemetry.io/docs/languages/go/ | none |
| `otlploghttp` v0.24.0 | confirmed (with caveat) | https://pkg.go.dev/go.opentelemetry.io/otel/exporters/otlp/otlplog/otlploghttp | Page shows v0.24.0 published 2026-12-03 but warns it is not the latest version of its module; latest not read. |
| Env-carrier spec "Stable at 1.63.0" | unverifiable (status), corrected (version) | https://opentelemetry.io/docs/specs/otel/context/env-carriers/ | Status Stable confirmed; page does not state the spec version "1.63.0". |

Not re-checked (measurements, not citable): all delivered/dropped counts, timings, queue overflow numbers.
