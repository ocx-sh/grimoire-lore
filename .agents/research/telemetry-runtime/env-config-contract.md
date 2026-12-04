---
title: The OTEL_* configuration contract and its precedence across SDKs
topic: telemetry-runtime / env-config-contract
agent: deep-dive researcher (telemetry program, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 30
scope: >
  Covers the portable OTEL_* environment contract (SDK, OTLP exporter, resource, propagators,
  sampler, OTEL_CONFIG_FILE), the precedence a hand-rolled (non-SDK) exporter must implement,
  a per-SDK matrix for Rust, Python, JS, Go, Java, .NET, C++ and Swift checked against release
  notes, and local probe grids for Rust, Python, JS and Go. Settles scout conflicts 7, 8, 9, 12.
  Not covered: sampler algorithms, propagator wire formats (env-carrier dive), flush and exit
  (exit-and-flush dive), consent and opt-out policy beyond the kill-switch row. Java, .NET, C++
  and Swift were NOT probed (no toolchain locally, no image pulled): their rows rest on docs,
  source and changelogs and are labelled so.
---

# The OTEL_* configuration contract and its precedence across SDKs

## Contents

1. Summary
2. Findings
   1. The generic value rules (booleans, empty, enums, numbers, timeouts)
   2. Endpoint, protocol, timeout: the OTLP exporter contract
   3. Resource variables and the percent-encoding rule
   4. OTEL_CONFIG_FILE and declarative configuration (conflict 7)
   5. Python defaults (conflict 8)
   6. Code versus env precedence (conflict 12)
   7. Per-SDK matrix, checked against release notes
   8. Probe grid results (what each SDK actually did)
   9. Logs stability for JS and Swift (conflict 9)
   10. Deprecated and Development values, stability map as of 2026-12
   11. Fleet sites
   12. Dated facts rows for `facts.md`
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- The portable contract is small: `OTEL_SDK_DISABLED`, `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_EXPORTER_OTLP_{ENDPOINT,PROTOCOL,HEADERS,TIMEOUT}` plus per-signal forms, `OTEL_TRACES_SAMPLER[_ARG]`. Everything else (exporter selection, propagators, `OTEL_CONFIG_FILE`) varies by SDK: a rule may cite only the small core as "portable".
- A non-SDK exporter builds the URL like this: per-signal endpoint used as-is (empty path becomes `/`); only the generic endpoint gets `v1/<signal>` appended, treated as a directory; empty value is unset. All four probed SDKs agree.
- Boolean env vars: only case-insensitive `true` is true; everything else, including `1`, `yes`, empty, is false. Probed Python, JS, Rust and Go all ignore `OTEL_SDK_DISABLED=1` and `=yes`; `true` and `TRUE` work in Python and JS only. Rust and Go ignore the variable entirely (verified 2026-12-04).
- A tool that owns a kill switch MAY widen the truthy set (`1 y yes on true`) because the widening can only turn telemetry off. It MUST still honour case-insensitive `true`, and MUST NOT widen any variable that turns telemetry on.
- The standard kill switch in a tool's own precedence ladder is: `DO_NOT_TRACK` and tool-specific off switches first, then `OTEL_SDK_DISABLED`, then `OTEL_*_EXPORTER=none`, then offline, then the enable switch, then config. First match wins and nothing after it is read.
- Timeouts are integer milliseconds per the spec ([common.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/common.md)); the default is 10 s. Python (HTTP and gRPC exporters, v1.45.3) reads the variable as seconds: `OTEL_EXPORTER_OTLP_TIMEOUT=5000` waits 5000 s. A hand-rolled exporter implements ms and a tool never sets this variable for Python children without knowing the SDK.
- Default protocol: spec says `http/protobuf` on `4318`. Observed: JS, Rust, Go default to HTTP/4318 (Go to `https://localhost:4318`, which fails against a plain collector); Python's configurator defaults to gRPC/4317; .NET default is gRPC; Java default is gRPC (agent 2.x and Spring Boot starter use `http/protobuf`). A portable rule sets `OTEL_EXPORTER_OTLP_PROTOCOL` and an explicit `http://` or `https://` scheme.
- Code beats env in Rust (since 2025-03 decision), Python, Go, JS and .NET (verified for the first four by probe); Java is the exception: system properties beat env vars, and the declarative file beats both.
- `OTEL_CONFIG_FILE` makes the file the sole source: spec says other SDK env vars are ignored except `${VAR}` substitution. Probed: Python and JS follow it for endpoint, service name and sampler; JS even ignores `OTEL_SDK_DISABLED=true`, Python still honours it; Rust ignores `OTEL_CONFIG_FILE` altogether.
- Declarative config is Stable in the spec (data model, `Parse`, `Create`, `OTEL_CONFIG_FILE`), but the configuration README page itself is Development, and per-SDK support is uneven: Python, Go (contrib `otelconf`), C++, Java, JS, PHP implement it; .NET ships an experimental, unreleased package; Rust and Swift have none (as of 2026-12).
- `OTEL_EXPERIMENTAL_CONFIG_FILE` is deprecated and removed in Go contrib (hard error) and Java (1.63.0, 2026-06-05); never emit it.
- `OTEL_RESOURCE_ATTRIBUTES` with a bad percent-encoding: spec says discard the entire value; JS does, Python and Go keep the raw pair (observed). A hand-rolled parser implements the spec, and tests the divergence.
- `OTEL_SERVICE_NAME` beats `service.name` inside `OTEL_RESOURCE_ATTRIBUTES` in all four probed SDKs.
- Invalid enum values: the spec says warn and ignore; observed: Python raises on an unknown protocol, JS/Go warn and fall back; Python, JS and Go log and fall back to the default sampler on an unknown `OTEL_TRACES_SAMPLER`. Never rely on an invalid value failing closed.
- The compliance matrix lags the code: it marks .NET `OTEL_CONFIG_FILE` unsupported, Python `OTEL_CONFIG_FILE` blank, and Go `OTEL_SDK_DISABLED` unsupported (the last is right for the core SDK). Cite release notes and a probe, not the matrix alone.
- Deprecated or Development in the env spec as of 2026-12: Zipkin exporter, `jaeger` and `ottrace` propagators, `logging` exporter value, `OTEL_EXPERIMENTAL_CONFIG_FILE` (deprecated); Prometheus exporter and `otlp/stdout` (Development).

## Findings

### 1. The generic value rules

From the [SDK environment variable spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md) (read 2026-12-04; spec release v1.63.0, 2026-11-23, [releases](https://github.com/open-telemetry/opentelemetry-specification/releases)):

- Boolean: "Any value not explicitly defined here as a true value, including unset and empty values, MUST be interpreted as false"; the only true value is case-insensitive `true`; implementations SHOULD warn on unrecognised values.
- Empty equals unset: "The SDK MUST interpret an empty value of an environment variable the same way as when the variable is unset."
- Numeric: an unparsable value SHOULD warn and be ignored as if unset.
- Enum: matching is case-insensitive; an unrecognised value MUST warn and be ignored.
- Timeouts: [common.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/common.md) says any timeout "MUST be an integer representing a number of milliseconds"; a negative value MUST warn and fall back to the default.
- Defaults to cite: `OTEL_PROPAGATORS=tracecontext,baggage`, `OTEL_TRACES_SAMPLER=parentbased_always_on`, `OTEL_TRACES_SAMPLER_ARG` only read when the sampler is set, `OTEL_BSP_SCHEDULE_DELAY=5000`, `OTEL_BSP_EXPORT_TIMEOUT=30000`, `OTEL_BSP_MAX_QUEUE_SIZE=2048`, `OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512`, `OTEL_BLRP_SCHEDULE_DELAY=1000`, `OTEL_METRIC_EXPORT_INTERVAL=60000`, `OTEL_METRIC_EXPORT_TIMEOUT=30000`, attribute and count limits 128, value length unlimited.
- `OTEL_SDK_DISABLED`: "true" selects a no-op SDK for all signals and does not affect propagators set through `OTEL_PROPAGATORS`.

### 2. Endpoint, protocol, timeout (OTLP exporter)

From the [OTLP exporter spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/protocol/exporter.md) (read 2026-12-04):

- Defaults: OTLP/HTTP `http://localhost:4318`, OTLP/gRPC `http://localhost:4317`; protocol default `http/protobuf` unless the SDK has a strong reason to pick `grpc`; accepted `grpc`, `http/protobuf`, `http/json`; SDKs "SHOULD" default to the `http` scheme.
- Timeout: default `10s`, covers all attempts and retry waits, is not reset per attempt. Retry: exponential backoff with jitter, bounded by the remaining timeout.
- URL rule, quoted from the examples in the file: with `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318/mycollector/` traces go to `http://collector:4318/mycollector/v1/traces`; with `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://collector:4318` traces go to `http://collector:4318/`.
- Headers use W3C Baggage list syntax `k=v,k2=v2`; compression `none` or `gzip`; max request 64 MiB and max response 4 MiB defaults.

Correct and incorrect:

```text
OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318            -> POST /v1/traces        (appended)
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://collector:4318     -> POST /                 (as-is)
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://collector:4318/v1/traces   correct per-signal form
WRONG: OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318/v1/traces   -> POST /v1/traces/v1/traces
```

The first two lines and the prefix case are reproduced by Rust, Python, JS and Go in the probe grid (section 8, scratch `py-grid.txt`, `js-grid.txt`, `rust-grid.txt`, `go-grid.txt`). The .NET README says both "the full URL MUST be provided, including `v1/{signal}`" and that the path is "appended automatically" for `HttpProtobuf`, and supports per-signal endpoint variables only through `UseOtlpExporter`, not signal-specific `AddOtlpExporter` ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md)); treat .NET path handling as UNVERIFIED by probe.

### 3. Resource variables and percent-encoding

- `OTEL_SERVICE_NAME` takes precedence over `service.name` in `OTEL_RESOURCE_ATTRIBUTES` ([env spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md)). Probe: Python, JS and Go all gave `service.name=svc` for `OTEL_SERVICE_NAME=svc OTEL_RESOURCE_ATTRIBUTES=service.name=attrs,a=b`.
- The [resource SDK spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/resource/sdk.md) says `,` and `=` in keys and values MUST be percent-encoded, and "in case of any error, e.g. failure during the decoding process, the entire environment variable value SHOULD be discarded". Env-derived resource is the secondary source; user-provided resource wins on merge.
- Probe with `OTEL_RESOURCE_ATTRIBUTES=a=b,c=%zz,k=v`:
  - JS: all three pairs discarded, `service.name=unknown_service:...node` (spec-conformant).
  - Python (1.45.3): kept `a=b`, `c=%zz`, `k=v` (not conformant).
  - Go (sdk 1.48.0): logged "invalid percent-encoding in resource attribute value" and still kept `c=%zz` (not conformant).
  - Rust: could not be observed with the span-only probe (UNVERIFIED).

### 4. OTEL_CONFIG_FILE and declarative configuration (conflict 7)

Settled: the status depends on which artifact you read.

- Spec: [data-model.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/data-model.md) and [configuration/sdk.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk.md) read `**Status**: Stable`; the configuration [README.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/README.md) reads `Development` because it still carries the unfinished API (`ConfigProvider`). The blog [stable-declarative-config](https://raw.githubusercontent.com/open-telemetry/opentelemetry.io/main/content/en/blog/2026/stable-declarative-config.md) is dated 2026-03-05 and lists the schema, YAML representation, `Parse`, `Create` and `OTEL_CONFIG_FILE` as stable; "approaching stabilisation" in practitioner notes is stale.
- Schema: `opentelemetry-configuration` v1.0.0 was released 2026-02-27, v1.1.0 2026-06-05, v1.2.0 2026-09-11 ([releases](https://github.com/open-telemetry/opentelemetry-configuration/releases)).
- Env behaviour: when `OTEL_CONFIG_FILE` is set, "the file is parsed and used to create the SDK, and other SDK environment variables are ignored, except those referenced for environment variable substitution in the file" ([env spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md)). `OTEL_EXPERIMENTAL_CONFIG_FILE` is deprecated.
- Per-language implementation status, from the repo's generated [language-support-status.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-configuration/main/language-support-status.md) (2026-12-04): C++ file format `1.0.0`; Go `1.0.0` (types `unknown`); Java `1.0.0-rc.3`; JS `1.0.0-rc.3`; PHP `1.0.0-rc.2`; Python `1.0.0`. Rust, .NET, Swift are not tracked.
- Corrections to the blog and matrix from release notes:
  - Python 1.43.0 (2026-06-24) added `configure_sdk(config)`; the support lives in the separate `opentelemetry-configuration` package (0.66b3 installed) and the SDK raises `RuntimeError("OTEL_CONFIG_FILE is set but opentelemetry-configuration is not installed...")` if it is missing ([CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md), [source](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/v1.45.3/opentelemetry-sdk/src/opentelemetry/sdk/_configuration/__init__.py)). The blog's "development is underway for .NET and Python" is stale for Python.
  - .NET: `OpenTelemetry.Configuration.Declarative` is an experimental, still "Unreleased" package that reads `OTEL_CONFIG_FILE` and implements a subset (`disabled`, resource) ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Configuration.Declarative/README.md), [CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Configuration.Declarative/CHANGELOG.md)). The matrix `-` for .NET is therefore "not in the SDK", not "absent".
  - Java: the docs page still names `otel.experimental.config.file` and says "under development" ([page](https://opentelemetry.io/docs/languages/java/configuration/)), but the source reads `otel.config.file` (equivalent to env `OTEL_CONFIG_FILE`) ([source](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/sdk-extensions/autoconfigure/src/main/java/io/opentelemetry/sdk/autoconfigure/AutoConfiguredOpenTelemetrySdkBuilder.java)) and 1.63.0 (2026-06-05) removed the deprecated experimental property ([CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/CHANGELOG.md)).
  - JS: only `startNodeSdk()` honours it; `new NodeSDK()` does not ([sdk-node README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/packages/opentelemetry-sdk-node/README.md)). With the file, "none of the `OTEL_*` environment variables are used".
  - Go: the core SDK does not read it; `go.opentelemetry.io/contrib/otelconf` does, and returns an error for `OTEL_EXPERIMENTAL_CONFIG_FILE` ([config.go](https://raw.githubusercontent.com/open-telemetry/opentelemetry-go-contrib/main/otelconf/config.go)).
  - C++: renamed `OTEL_EXPERIMENTAL_CONFIG_FILE` to `OTEL_CONFIG_FILE` in the release following spec stabilisation ([CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/main/CHANGELOG.md)).

### 5. Python defaults (conflict 8)

Settled: both sides are half right.

- Spec: timeout is ms (common.md); default endpoint 4318 for HTTP.
- Python docs ([environment variables](https://opentelemetry-python.readthedocs.io/en/latest/sdk/environment_variables.html)): endpoint default `http://localhost:4317`, timeout default `10` "in seconds".
- Source, v1.45.3: the HTTP exporter has `DEFAULT_ENDPOINT = "http://localhost:4318/"` and `DEFAULT_TIMEOUT = 10  # in seconds`, and `_resolve_timeout` does `float(os.environ.get(...) or ...)` ([`_common/__init__.py`](https://github.com/open-telemetry/opentelemetry-python/blob/v1.45.3/exporter/opentelemetry-exporter-otlp-proto-http/src/opentelemetry/exporter/otlp/proto/http/_common/__init__.py)); the gRPC exporter does `float(environ.get(OTEL_EXPORTER_OTLP_TIMEOUT, 10))`. Both treat the value as seconds, a spec deviation.
- Probe, `_OTelSDKConfigurator().configure()` with `OTEL_TRACES_EXPORTER=otlp` and no protocol: Python chose gRPC to `localhost:4317` (error line `failed to connect ... localhost:4317` in `py-grid.txt`); with `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` and no endpoint it posted to `localhost:4318/v1/traces`. The raw SDK without `OTEL_TRACES_EXPORTER` exports nothing (the distro normally sets `otlp`).

### 6. Code versus env precedence (conflict 12)

- Rust: [issue 1225](https://github.com/open-telemetry/opentelemetry-rust/issues/1225) closed 2025-03-17 with "treat code as final, and higher ranked than env variables"; the OTLP exporter followed. Probe on `opentelemetry-otlp 0.33.1`: code `with_endpoint(".../code")` beat `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` (`code-vs-env.txt`).
- Python, JS (`url:` option) and Go (`WithEndpointURL`) also: code wins (same file).
- .NET: `OtlpExporterOptions` setters beat env vars; for named options the last-applied code wins ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md)). Not probed.
- Java: highest to lowest: system properties, environment variables, the agent configuration file, SPI-supplied properties ([agent configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)); with `otel.config.file` set "the contents of the file alone dictate SDK configuration" ([configuration page](https://opentelemetry.io/docs/languages/java/configuration/)). Not probed.
- Resource attributes: user code beats `OTEL_RESOURCE_ATTRIBUTES` per the [resource spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/resource/sdk.md).

### 7. Per-SDK matrix (support as of 2026-12-04; "P" = probed, "D" = docs/changelog only)

Spec compliance matrix columns are from the [matrix](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/spec-compliance-matrix.md) (no date stamp on the file, "Support for environment variables is optional"); the final column corrects it.

| SDK (latest, date) | `OTEL_SDK_DISABLED` | `OTEL_PROPAGATORS` | `OTEL_TRACES_SAMPLER` | `OTEL_CONFIG_FILE` | Per-signal endpoints | Default protocol and port | Timeout unit | Code vs env | Matrix correction |
|---|---|---|---|---|---|---|---|---|---|
| Rust `opentelemetry-otlp 0.33.1` (2026-10-09) | P: ignored | matrix `-` (D) | P: honoured | P: ignored | P: yes | P: http/protobuf 4318 | P: ms (`5000` gives 5 s, `5` gives 5 ms) | P: code wins | none |
| Python 1.45.3 (2026-12-01) | P: `true`/`TRUE` only | matrix `+` | P: honoured, bad value falls back | P: yes, needs `opentelemetry-configuration` | P: yes | P: configurator grpc 4317; HTTP class 4318 | P/D: seconds (deviation) | P: code wins | matrix blank for `OTEL_CONFIG_FILE`: supported since 1.43.0 |
| JS sdk-node 0.302.0 / sdk 3.1.2 (2026-12-02) | P: `true`/`TRUE` only | D: read in `create-from-env` | P: honoured | P: only `startNodeSdk()` | P: yes | P: http/protobuf 4318 | D: ms (`timeoutMillis`) | P: code wins | matrix blank for propagators and `OTEL_CONFIG_FILE` |
| Go core SDK 1.48.0 (2026-12-03) | P: not read by core SDK | D: not core | P: honoured | D: only contrib `otelconf` | P: yes | P: `https://localhost:4318` (https default) | P: ms (`5` timed out) | P: code wins | matrix `+` for `OTEL_CONFIG_FILE` is contrib |
| Java 1.68.0 (2026-11-06) | D: `otel.sdk.disabled` / env | D: `tracecontext,baggage` | D: yes | D: `otel.config.file`, incubator artifact | D: yes | D: grpc 4317 (agent 2.x: http/protobuf) | D: ms (`10000`) | D: sysprop > env | docs page names the removed experimental property |
| .NET core 1.22.0-rc.1 (2026-12-02) | D: added in 1.15.0 (2026-01-21), read once at startup | matrix `-` | matrix `+` | D: experimental unreleased package | D: only with `UseOtlpExporter` | D: grpc 4317 | D: ms (`TimeoutMilliseconds`) | D: code wins | matrix `-` for `OTEL_CONFIG_FILE` is "not in SDK" |
| C++ 1.30.0 (2026-10-22) | matrix `+` | matrix `-` | matrix `-` | D: `OTEL_CONFIG_FILE` since rename | matrix `+` | UNVERIFIED | UNVERIFIED | UNVERIFIED | none seen |
| Swift 3.0.0 (2026-11-27) | `OTEL_SDK_DISABLED`: 0 code hits | none | none | none | no OTLP endpoint env read | UNVERIFIED | UNVERIFIED | UNVERIFIED | code reads only `OTEL_RESOURCE_ATTRIBUTES`/service name and OTLP headers (`EnvVarResource.swift`, `EnvVarHeaders.swift`) |

Rule for rows: a column marked D is an unverified-by-probe claim; a rule may cite it only as "documented".

### 8. Probe grid results

Setup: `listener.py` accepts POSTs on 4318, 4319, 4320 and logs `port method path`; `grid.sh` runs each probe under `env -i` and records where the span landed (scratch `.agents/research/telemetry-runtime/scratch/env-config-contract/`: `cases.txt`, `grid.sh`, `probe_py.py`, `probe_js.mjs`, `rust-probe/`, `go-probe/main.go`, the four `*-grid.txt`, `code-vs-env.txt`, `listener.log`). Versions: Python 1.45.3 (`_OTelSDKConfigurator`), JS `@opentelemetry/sdk-node 0.302.0` (`startNodeSdk`), Rust `opentelemetry-otlp 0.33.1` (`SpanExporter::builder().with_http()`), Go `otlptracehttp 1.48.0`. Java, .NET, C++, Swift not run.

| Case | Python | JS | Rust | Go |
|---|---|---|---|---|
| default (no env) | gRPC 4317, nothing on 4318 | 4318 `/v1/traces` | 4318 `/v1/traces` | `https://localhost:4318`, TLS error against plain listener |
| generic `:4319` | `/v1/traces` | `/v1/traces` | `/v1/traces` | `/v1/traces` |
| generic `:4319/pfx/` | `/pfx/v1/traces` | same | same | same |
| per-signal `:4319` | `/` | `/` | `/` | `/` |
| per-signal beats generic | `4320 /custom` | same | same | same |
| empty per-signal, generic set | generic used | generic used | generic used | generic used |
| `OTEL_SDK_DISABLED=1` / `yes` / empty | exports | exports | exports | exports |
| `OTEL_SDK_DISABLED=true` / `TRUE` | nothing sent | nothing sent (`NoopTracerProvider`) | exports | exports |
| invalid protocol `bogus` | `RuntimeError`, SDK not configured | warns, uses http/protobuf | builder default used | HTTP exporter ignores |
| `OTEL_EXPORTER_OTLP_TIMEOUT=5000` | 5000 s (seconds) | ms | 5 s | 5 s |
| `OTEL_TRACES_SAMPLER=bogus` | warns, default sampler | warns, default | exports | warns "unsupported sampler", exports |
| `OTEL_TRACES_SAMPLER=always_off` | nothing | nothing | nothing | nothing |
| `OTEL_CONFIG_FILE` + env (file endpoint `:4320`) | file wins, `service.name=from-file` | file wins | env wins (file ignored) | env wins (core SDK) |
| `OTEL_CONFIG_FILE` + `OTEL_SDK_DISABLED=true` | disabled | still exports | exports | exports |

Raw lines: `py-grid.txt`, `js-grid.txt`, `rust-grid.txt`, `go-grid.txt`; reproduce with `grid.sh <label> <probe command>` after starting `listener.py listener.log`.

### 9. Logs stability for JS and Swift (conflict 9)

- Status page ([opentelemetry.io/status](https://opentelemetry.io/status/), no date on page, read 2026-12-04): JavaScript Logs `Development`; Swift Metrics and Logs `Development`; Python Logs `Development`; Rust Traces `Beta`.
- JS repo [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/README.md): "Feature Status" Tracing, Metrics, Logs all `Stable`. npm: `@opentelemetry/sdk-logs` is `3.1.2` (stable line, `npm view`, 2026-12-04), while the OTLP log exporters sit under `experimental/packages` (version stream 0.302.0, same lockstep as `sdk-node`; inferred, UNVERIFIED per package).
- Swift [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-swift/main/README.md): "Tracing and Baggage are considered stable", "Logs are considered stable", "Metrics is considered stable"; release 3.0.0 on 2026-11-27 ([release](https://github.com/open-telemetry/opentelemetry-swift/releases/tag/3.0.0)).
- Decision: the status page lags the repos for these two. A rule cites the repo README and package version, dated, and never says "Development" for JS logs SDK without checking npm. For rules about env configuration this matters little: Swift reads almost no OTEL_* vars (section 7).

### 10. Deprecated and Development values, stability map (as of 2026-12-04)

From the env spec: Deprecated: Zipkin exporter (`OTEL_EXPORTER_ZIPKIN_ENDPOINT` default `http://localhost:9411/api/v2/spans`), `jaeger` and `ottrace` propagators, `logging` exporter value ("new implementations SHOULD NOT support"), `OTEL_EXPERIMENTAL_CONFIG_FILE`. Development: Prometheus exporter (`localhost:9464`), `otlp/stdout` exporter value, exemplar filter section. Known propagators: `tracecontext`, `baggage`, `b3`, `b3multi`, `none`; `xray` third party.

Stability map for a rule to cite: spec release v1.63.0 (2026-11-23); `trace/sdk.md` Stable, `logs/sdk.md` Stable, `metrics/sdk.md` Mixed, `resource/sdk.md` Stable, `configuration/sdk.md` Stable, `configuration/README.md` Development, `context/env-carriers.md` Stable, `profiles/README.md` Alpha (spec file `**Status**` lines read via the API 2026-12-04). Semantic conventions latest v1.45.0 (2026-11-02, [releases](https://github.com/open-telemetry/semantic-conventions/releases)). Language status table in section 9.

### 11. Fleet sites

- ocx: `crates/ocx_telemetry/src/gate.rs:130-136` `truthy()` accepts the wider `BooleanString` set, commented "Wider than the OpenTelemetry spec's `true`-only opt-out on purpose: it errs toward off"; `gate.rs:160-171` ladder `DO_NOT_TRACK`, `OTEL_SDK_DISABLED`, `OTEL_LOGS_EXPORTER=none`, offline; `unrecognised()` (`gate.rs:138`) distinguishes a value that is neither truthy nor falsy so it can warn. `resource.rs:56-60` orders resource sources lowest first: derived, `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_SERVICE_NAME`, `[telemetry]` attributes, `[telemetry] service_name` (matches the SDK rule that `OTEL_SERVICE_NAME` beats the attribute list).
- grim: `grimoire/src/telemetry/config.rs:71-84` reads only the endpoint, headers, timeout, protocol (logs-signal forms), `OTEL_RESOURCE_ATTRIBUTES` and `OTEL_SERVICE_NAME`; default timeout `Duration::from_millis(500)`; `grep` finds no `OTEL_SDK_DISABLED` or `OTEL_LOGS_EXPORTER` in `grimoire/src/telemetry/*.rs` (its `OTEL_LOGS_EXPORTER` is ignored, as the audit says, [fleet-inventory](../../telemetry-audit/fleet-inventory.md) line 142 for the ocx ladder).

### 12. Dated facts rows for `facts.md`

Columns: `id, platform, fact, value, url, source_date, verified, refresh_days, provenance, expect`.

| id | platform | fact | value | url | source_date | verified | refresh_days | provenance | expect |
|---|---|---|---|---|---|---|---|---|---|
| env-spec-release | otel-spec | latest specification release | v1.63.0 | https://github.com/open-telemetry/opentelemetry-specification/releases | 2026-11-23 | 2026-12-04 | 45 | gh api releases | tag matches `v1.6[3-9]\|v1.[7-9]` |
| env-otlp-default-protocol | otel-spec | OTLP exporter default protocol | http/protobuf | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/protocol/exporter.md | 2026-12-04 | 2026-12-04 | 90 | fetched | contains `http/protobuf` |
| env-otlp-http-port | otel-spec | OTLP/HTTP default endpoint | http://localhost:4318 | same | 2026-12-04 | 2026-12-04 | 90 | fetched | contains `4318` |
| env-otlp-timeout-default | otel-spec | OTLP exporter timeout default and unit | 10s, integer milliseconds (common.md) | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/common.md | 2026-12-04 | 2026-12-04 | 90 | fetched | contains `milliseconds` |
| env-bool-rule | otel-spec | boolean true set | only case-insensitive `true` | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md | 2026-12-04 | 2026-12-04 | 90 | fetched | contains `case-insensitive` |
| env-config-file-status | otel-spec | declarative config data model | Stable; configuration README Development | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/data-model.md | 2026-12-04 | 2026-12-04 | 60 | fetched | line `**Status**: [Stable]` |
| env-config-schema-release | otel-config | latest opentelemetry-configuration release | v1.2.0 | https://github.com/open-telemetry/opentelemetry-configuration/releases | 2026-09-11 | 2026-12-04 | 45 | gh api releases | tag >= v1.2.0 |
| env-python-version | python | opentelemetry-sdk latest | 1.45.3 | https://github.com/open-telemetry/opentelemetry-python/releases | 2026-12-01 | 2026-12-04 | 30 | gh api releases | tag >= v1.45.3 |
| env-python-timeout-unit | python | OTLP timeout env unit | seconds (float) | https://github.com/open-telemetry/opentelemetry-python/blob/v1.45.3/exporter/opentelemetry-exporter-otlp-proto-http/src/opentelemetry/exporter/otlp/proto/http/_common/__init__.py | 2026-12-01 | 2026-12-04 | 30 | source read plus probe | `float(raw)` still present, no `/ 1000` |
| env-python-config-file | python | declarative config via separate package | opentelemetry-configuration 0.66b3, `configure_sdk` since 1.43.0 | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md | 2026-06-24 | 2026-12-04 | 60 | changelog | contains `configure_sdk` |
| env-rust-version | rust | opentelemetry crate latest | 0.33.1 (otlp 0.33.1) | https://github.com/open-telemetry/opentelemetry-rust/releases | 2026-10-09 | 2026-12-04 | 30 | gh api releases | tag >= opentelemetry-0.33.1 |
| env-rust-code-over-env | rust | code beats env | yes, since 2025-03-17 decision | https://github.com/open-telemetry/opentelemetry-rust/issues/1225 | 2025-03-17 | 2026-12-04 | 180 | issue read plus probe | probe lands on code endpoint |
| env-js-version | js | sdk-node / sdk-trace | 0.302.0 / 3.1.2 | https://github.com/open-telemetry/opentelemetry-js/releases | 2026-12-02 | 2026-12-04 | 30 | gh api releases | tag >= v3.1.2 |
| env-js-config-file | js | OTEL_CONFIG_FILE only via startNodeSdk | yes; NodeSDK unsupported | https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/packages/opentelemetry-sdk-node/README.md | 2026-12-04 | 2026-12-04 | 60 | README read plus probe | README contains `startNodeSdk()` |
| env-go-version | go | go.opentelemetry.io/otel | v1.48.0 (requires Go 1.26) | https://github.com/open-telemetry/opentelemetry-go/releases | 2026-12-03 | 2026-12-04 | 30 | gh api plus `go mod tidy` | tag >= v1.48.0 |
| env-go-default-scheme | go | otlptracehttp default endpoint scheme | https://localhost:4318 | https://github.com/open-telemetry/opentelemetry-go (module otlptracehttp 1.48.0) | 2026-12-03 | 2026-12-04 | 60 | probe | probe shows `https://localhost:4318` |
| env-go-sdk-disabled | go | core SDK reads OTEL_SDK_DISABLED | no (0 hits in sdk 1.48.0) | https://github.com/open-telemetry/opentelemetry-go | 2026-12-03 | 2026-12-04 | 60 | grep module cache | still 0 hits |
| env-java-version | java | opentelemetry-java latest | 1.68.0 | https://github.com/open-telemetry/opentelemetry-java/releases | 2026-11-06 | 2026-12-04 | 30 | gh api releases | tag >= v1.68.0 |
| env-java-config-prop | java | declarative file property | `otel.config.file` (experimental property removed in 1.63.0) | https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/CHANGELOG.md | 2026-06-05 | 2026-12-04 | 60 | source plus changelog | source contains `otel.config.file` |
| env-dotnet-version | dotnet | OpenTelemetry core | 1.22.0-rc.1 (stable 1.21.0, 2026-11-11) | https://github.com/open-telemetry/opentelemetry-dotnet/releases | 2026-12-02 | 2026-12-04 | 30 | gh api releases | tag >= core-1.21.0 |
| env-dotnet-sdk-disabled | dotnet | OTEL_SDK_DISABLED added | 1.15.0 | https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry/CHANGELOG.md | 2026-01-21 | 2026-12-04 | 180 | changelog | entry present |
| env-dotnet-declarative | dotnet | declarative package state | experimental, Unreleased | https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Configuration.Declarative/CHANGELOG.md | 2026-12-04 | 2026-12-04 | 45 | changelog | heading `## Unreleased` first |
| env-cpp-version | cpp | opentelemetry-cpp latest | v1.30.0 | https://github.com/open-telemetry/opentelemetry-cpp/releases | 2026-10-22 | 2026-12-04 | 45 | gh api releases | tag >= v1.30.0 |
| env-swift-version | swift | opentelemetry-swift latest | 3.0.0 | https://github.com/open-telemetry/opentelemetry-swift/releases | 2026-11-27 | 2026-12-04 | 45 | gh api releases | tag >= 3.0.0 |
| env-status-js-logs | otel-status | status page, JS logs | Development (repo README says Stable) | https://opentelemetry.io/status/ | 2026-12-04 | 2026-12-04 | 45 | fetched | cell value |
| env-semconv-version | semconv | latest semantic-conventions release | v1.45.0 | https://github.com/open-telemetry/semantic-conventions/releases | 2026-11-02 | 2026-12-04 | 45 | gh api releases | tag >= v1.45.0 |

## Normative guidance candidates

1. **Build the per-signal URL like the spec.** Per-signal endpoint is used as-is (empty path becomes `/`); only `OTEL_EXPORTER_OTLP_ENDPOINT` gets `v1/traces|metrics|logs` appended as a directory. Rationale: four SDKs agree; a wrong append gives `/v1/traces/v1/traces`. Verify: unit test against a local listener asserting the three paths from section 2; `git ls-files -z -- '*.rs' '*.py' '*.ts' '*.cs' | xargs -0 -r grep -E 'v1/(traces|metrics|logs)'` shows the suffix added in exactly one function.
2. **Empty means unset.** Treat `VAR=` as absent for every OTEL_* variable, per signal and generic. Rationale: spec MUST; probed (empty per-signal fell back to generic). Verify: test with `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=` and generic set expects the generic URL.
3. **Per-signal beats generic beats default, per variable.** Rationale: spec and all four probes. Verify: same test plus `signal-wins-over-generic` case.
4. **Timeouts are integer milliseconds in the tool's own parser; reject negative; unparsable warns and uses the default.** Rationale: spec; Python deviates. Verify: unit test `OTEL_EXPORTER_OTLP_TIMEOUT=5000` yields 5 s; grep that no tool code multiplies the value by 1000.
5. **Never set a numeric `OTEL_*_TIMEOUT` for a child you do not control without knowing its SDK unit.** Rationale: Python 5000 means 5000 s. Verify: reading heuristic: a CI step that exports `OTEL_EXPORTER_OTLP_TIMEOUT` names the SDK language in the same job.
6. **Pin protocol and scheme explicitly in any config you ship:** `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` plus an `http://` or `https://` endpoint. Rationale: default protocol differs (gRPC for Python, Java, .NET; HTTP for JS, Rust, Go) and Go defaults to `https`. Verify: `git ls-files -z | xargs -0 -r grep -E 'OTEL_EXPORTER_OTLP_ENDPOINT'` hits sit within 3 lines of `OTEL_EXPORTER_OTLP_PROTOCOL` and the value starts with `http`.
7. **Booleans read by a tool's own code accept case-insensitive `true` always; unrecognised values are not enabling.** Rationale: spec. Verify: unit test `TRUE`, `True`, `true`, `1`, `yes`, `garbage`, empty.
8. **A kill switch MAY accept the wider truthy set `1 y yes on true`, and MUST do so only for off-switches.** Rationale: widening can only disable telemetry, and the probed SDKs ignore `1`; the ocx gate does this on purpose (`gate.rs:130`). Verify: the widened parser is referenced only by opt-out call sites (`grep -n truthy` hits all sit in the opt-out function); a test shows an enable switch rejects `yes`.
9. **The kill-switch row.** In a tool's precedence ladder: (a) `DO_NOT_TRACK` and tool-specific off switch, (b) `OTEL_SDK_DISABLED` truthy, (c) `OTEL_<SIGNAL>_EXPORTER=none` for the signal, (d) offline, (e) enable switch or config. First match wins, later rows are not read, nothing after an opt-out warns. Rationale: matches ocx `gate.rs:160-171` and the spec; keeps opt-out above opt-in. Verify: table-driven test where every row is combined with every later row and the first wins; `grep -n 'OTEL_SDK_DISABLED' ` shows one read site before the destination is built.
10. **Do not trust a child SDK to honour `OTEL_SDK_DISABLED=1`.** A tool that spawns an SDK-instrumented child and wants it silent sets the literal `true` (lowercase) and also clears the exporter variables. Rationale: probes show `1` and `yes` are ignored by Python, JS, Rust and Go; Rust and Go ignore even `true`. Verify: test spawns each child SDK with the value the tool writes and asserts no request lands on a listener.
11. **`OTEL_SERVICE_NAME` beats `OTEL_RESOURCE_ATTRIBUTES service.name`; code beats both; tool-derived keys are lowest.** Rationale: spec plus ocx `resource.rs:56-60`. Verify: three-line unit test with all three set.
12. **Parse `OTEL_RESOURCE_ATTRIBUTES` with percent-decoding and discard the whole variable on a single error, then report once.** Rationale: spec says SHOULD discard; JS does, Python and Go keep partial results, so a hand-rolled parser must not copy them. Verify: test `a=b,c=%zz,k=v` yields empty set plus one diagnostic.
13. **Code beats env for exporter settings in a tool you write; document it; give the operator an explicit tool-level env var for override.** Rationale: Rust, Python, JS, Go agree (probe); Java is the lone inverse. Verify: a test sets both and asserts the code value; the config docs state the order.
14. **When `OTEL_CONFIG_FILE` is set and a non-SDK exporter cannot parse the file, do not half-read other `OTEL_*` variables: either implement the file (at least `disabled`, `resource`, exporter endpoint) or warn once that other variables are ignored by the spec and skip the SDK variables.** Rationale: spec says other SDK env vars are ignored except substitution; JS README repeats it; Rust ignores the file entirely, which is a silent divergence. Verify: test with `OTEL_CONFIG_FILE=/nonexistent` plus endpoint env asserts a diagnostic and no mixed config.
15. **Never write `OTEL_EXPERIMENTAL_CONFIG_FILE`; write `OTEL_CONFIG_FILE`.** Rationale: deprecated in the spec, removed in Java 1.63.0 and an error in Go contrib. Verify: `git ls-files -z | xargs -0 -r grep -n 'OTEL_EXPERIMENTAL_CONFIG_FILE'` returns nothing outside a deprecation note.
16. **Invalid enum, protocol or sampler values warn and fall back; they never abort the host program.** Rationale: spec; Python raises on a bad protocol, so telemetry init is wrapped. Verify: wrapped init test with `OTEL_EXPORTER_OTLP_PROTOCOL=bogus` leaves exit code unchanged.
17. **Do not emit or accept Zipkin, `jaeger`, `ottrace`, `logging` or `OTEL_EXPERIMENTAL_*` values in new configuration.** Rationale: deprecated per the spec (section 10). Verify: `git ls-files -z | xargs -0 -r grep -E 'OTEL_(TRACES|LOGS|METRICS)_EXPORTER=(zipkin|logging)|OTEL_PROPAGATORS=.*(jaeger|ottrace)'` returns nothing.
18. **A rule that cites SDK support cites the SDK release note and date, never the compliance matrix alone.** Rationale: the matrix has no date and lags (.NET, Python, Go rows wrong or ambiguous). Verify: every `OTEL_*` support claim in a rule carries a release or changelog link and an as-of date.
19. **Declarative-config claims name the artifact:** "spec data model Stable", "configuration README Development", per-SDK support as of a date. Rationale: one word "stable" is wrong in either direction (section 4). Verify: reading heuristic; grep for bare `declarative config is stable` fails review.
20. **Python children: install `opentelemetry-configuration` when `OTEL_CONFIG_FILE` is used; JS: call `startNodeSdk()`, not `new NodeSDK()`.** Rationale: otherwise Python raises `RuntimeError` and JS ignores the file. Verify: `grep -n 'opentelemetry-configuration'` in the dependency file whenever `OTEL_CONFIG_FILE` appears in the repo.
21. **Facts that drift are written as dated `facts.md` rows (section 12) with `refresh_days`.** Rationale: all versions and stability labels here changed within 2026. Verify: `facts.md` has a row for every version number named in a rule.

## AI-agent angle

| What an LLM gets wrong | Why it compiles or passes | Smallest mechanical check |
|---|---|---|
| Sets `OTEL_SDK_DISABLED=1` or `=yes` as the kill switch | Looks like a normal boolean; the SDK silently exports | Probe: run the child under a listener, assert 0 requests; grep `OTEL_SDK_DISABLED=(1\|yes\|on)` |
| Adds `/v1/traces` to the generic endpoint or to a per-signal one | The URL looks right in a unit test that never makes a request | Listener test asserting the exact path (rule 1) |
| Assumes `OTEL_EXPORTER_OTLP_TIMEOUT=5000` means 5 s everywhere | True for Rust, Go, JS, Java, .NET | Python rule 5; grep for the variable next to a Python entry point |
| Assumes default protocol is grpc/4317 (the training-era default) or http on 4318 everywhere | Both were true for some SDKs | Rule 6: explicit protocol next to the endpoint |
| Uses `OTEL_EXPERIMENTAL_CONFIG_FILE` (from 2025 blogs) | Still accepted by some older SDKs | Rule 15 grep |
| Writes `new NodeSDK()` plus `OTEL_CONFIG_FILE` | Compiles; the file is ignored in JS | Rule 20: grep `NodeSDK(` in repos that set `OTEL_CONFIG_FILE` |
| Calls JS `new SimpleSpanProcessor(exporter)` (JS 2.x idiom) | Fails at runtime in sdk-trace 3.1.2: `TypeError: Cannot read properties of undefined (reading 'shutdown')` (observed); 3.x wants `{ exporter }` and `TracerProvider` replaced `BasicTracerProvider` | Run the probe; pin the version in the rule's example |
| Imports `BasicTracerProvider` from `@opentelemetry/sdk-trace-base` | `sdk-trace-base` is no longer installable with the 0.302.0 `sdk-node` set (ERESOLVE seen); package renamed to `@opentelemetry/sdk-trace` | `npm ls` resolves |
| Assumes Go core SDK honours `OTEL_SDK_DISABLED` and `OTEL_CONFIG_FILE` | The matrix shows `+` for Go config file | Rule 10 listener test; grep module for the names |
| Expects code to lose to env (older Rust behaviour, pre-2025) | Documented in older tutorials | Rule 13 test asserting the code value |
| Treats the status page as authoritative for JS logs | Page says Development | Rule 18, 19 and the README plus `npm view` check |
| Copies a Collector config where `endpoint` has no scheme under gRPC | Works for gRPC, breaks for HTTP | Rule 6 grep |

## Contested / evolving

- Declarative config: Stable spec, Development page, uneven SDK support. Trend: Python, JS, Go, Java, C++ moving to schema 1.x; .NET experimental; Rust and Swift absent. As of 2026-12 the `OTEL_CONFIG_FILE`-only world is not safe for a rule to assume; reassess at the next schema release (v1.2.0 was 2026-09-11, cadence about 3 months).
- Code versus env: converged on code-wins (Rust flipped in 2025); Java stays sysprop > env > file and, with a config file, file-only. Trend: more SDKs will treat the file as the single source.
- Widening the boolean set: the spec says `true` only; tools widen for kill switches. No spec change seen; the spec's own text allows nothing beyond `true` for SDKs, so the widening is a tool-level, off-only policy.
- Python timeout units: a spec deviation that is long-standing; I did not find a fix on the main changelog (UNVERIFIED that none is queued). Check each Python minor release.
- Logs stability: status page versus repos (section 9); trend: pages catch up slowly, repos are ahead.
- Matrix freshness: undated file, lags code by months; treat as a pointer.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md | Spec: all SDK env vars, general rules, status labels (primary) | spec v1.63.0, 2026-11-23 | the contract |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/protocol/exporter.md | Spec: OTLP exporter options, URL rules (primary) | same | URL construction, defaults |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/common.md | Spec: numeric, duration, timeout types (primary) | same | milliseconds rule |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/resource/sdk.md | Spec: resource env var, percent-encoding (primary) | same | discard-whole rule |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/data-model.md | Spec: declarative data model, Status Stable (primary) | same | stability level |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/README.md | Spec: configuration README, Status Development (primary) | same | contrast with data model |
| https://github.com/open-telemetry/opentelemetry-specification/releases | Spec releases (primary) | v1.63.0 2026-11-23 | version dating |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry.io/main/content/en/blog/2026/stable-declarative-config.md | Blog: declarative config stable (primary) | 2026-03-05 | per-language claims, dated |
| https://github.com/open-telemetry/opentelemetry-configuration/releases | Schema releases (primary) | v1.2.0 2026-09-11 | schema cadence |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-configuration/main/language-support-status.md | Generated per-language schema support (primary) | 2026-12-04 | who implements which file format |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/spec-compliance-matrix.md | Compliance matrix (primary, undated) | undated, lags | starting grid, to be corrected |
| https://github.com/open-telemetry/opentelemetry-rust/issues/1225 | Rust code-over-env decision (primary) | closed 2025-03-17 | origin of the flip |
| https://opentelemetry-python.readthedocs.io/en/latest/sdk/environment_variables.html | Python env docs | 2026-12 | shows the 4317 and seconds claims |
| https://github.com/open-telemetry/opentelemetry-python/blob/v1.45.3/exporter/opentelemetry-exporter-otlp-proto-http/src/opentelemetry/exporter/otlp/proto/http/_common/__init__.py | Python HTTP exporter source (primary) | v1.45.3, 2026-12-01 | `float(raw)` seconds |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md | Python changelog (primary) | 1.43.0 2026-06-24 to 1.45.3 | `configure_sdk` |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md | .NET OTLP exporter README (primary) | 2026-12 | defaults, precedence, per-signal limits |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Configuration.Declarative/README.md | .NET declarative package README (primary) | 2026-12 | experimental status |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry/CHANGELOG.md | .NET core changelog (primary) | 1.15.0 2026-01-21 | `OTEL_SDK_DISABLED` |
| https://opentelemetry.io/docs/languages/java/configuration/ | Java configuration page | 2026-12 | precedence, grpc default, stale experimental property |
| https://opentelemetry.io/docs/zero-code/java/agent/configuration/ | Java agent configuration | 2026-12 | system property over env |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/sdk-extensions/autoconfigure/src/main/java/io/opentelemetry/sdk/autoconfigure/AutoConfiguredOpenTelemetrySdkBuilder.java | Java autoconfigure source (primary) | 1.68.0 era | `otel.config.file`, `otel.sdk.disabled` |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/CHANGELOG.md | Java changelog (primary) | 1.63.0 2026-06-05 | removal of the experimental property |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/packages/opentelemetry-sdk-node/README.md | JS sdk-node README (primary) | 0.302.0, 2026-12-02 | config-file rules, `startNodeSdk` |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/README.md | JS README feature status | 2026-12 | logs Stable claim |
| https://opentelemetry.io/status/ | Language status page | undated, 2026-12 | Development cells |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-swift/main/README.md | Swift README | 3.0.0, 2026-11-27 | stable claims |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/main/CHANGELOG.md | C++ changelog (primary) | 1.30.0 era | `OTEL_CONFIG_FILE` rename |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-go-contrib/main/otelconf/config.go | Go contrib config source (primary) | 2026-12 | `OTEL_CONFIG_FILE`, deprecated variable error |
| https://github.com/open-telemetry/semantic-conventions/releases | Semconv releases (primary) | v1.45.0 2026-11-02 | semconv version |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md | Spec: env carriers, Status Stable (primary, read via Status line) | v1.63.0 | stability cross-reference |
