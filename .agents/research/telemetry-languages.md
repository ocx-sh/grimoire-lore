---
title: "Telemetry per language (wave 1): Rust, Python, TypeScript/JavaScript, POSIX shell and Bash, PowerShell"
topic: telemetry-languages
model: claude-opus-5-5
date: 2026-12-04
consolidates:
  - .agents/research/telemetry-languages/lang-rust.md
  - .agents/research/telemetry-languages/lang-python-js.md
  - .agents/research/telemetry-languages/lang-shell-powershell.md
  - .agents/research/telemetry-languages/scratch/lang-rust/ (out/matrix.txt, out/exit_modes.txt, out/async_loss.txt, src/lib.rs)
  - .agents/research/telemetry-languages/scratch/lang-python-js/ (out/timeout_bspshutdown.txt, emit.py, emit.mjs, emit_stdlib.py)
  - .agents/research/telemetry-languages/scratch/lang-shell-powershell/ (otel-span.sh, otel-span.ps1)
  - .agents/research/telemetry-runtime/env-config-contract.md (probe grid; conflicts 8 and 9)
  - .agents/research/telemetry-runtime/delivery-and-loss.md (Python export-timeout gap)
  - .agents/research/telemetry-audit/fleet-inventory.md
  - .agents/research/telemetry-audit/catalog-inventory.md
  - .agents/research/telemetry-correlation.md (TEL-CORR, TEL-CI: referenced, not restated)
  - .agents/research/telemetry-usage.md (TEL-USE, TEL-PRIV: referenced, not restated)
not_consolidated: "wave-2 dives lang-go-dotnet, lang-jvm, lang-swift-cpp (a later revision)"
---

# Telemetry per language (wave 1)

Shorthands: [R] = [lang-rust](telemetry-languages/lang-rust.md), [PJ] =
[lang-python-js](telemetry-languages/lang-python-js.md), [SP] =
[lang-shell-powershell](telemetry-languages/lang-shell-powershell.md), [EC] =
[env-config-contract](telemetry-runtime/env-config-contract.md), [fleet] =
[fleet-inventory](telemetry-audit/fleet-inventory.md), [cat] =
[catalog-inventory](telemetry-audit/catalog-inventory.md), [F] = fetched by this
consolidation on 2026-12-04 (URLs inline). Scope: only what is language-specific
(packages, versions, the exact exit call, the exact extract and inject code,
language traps). Cross-language rules stay with their owners: carrier and
trust in `TEL-CORR`, CI identity in `TEL-CI` ([correlation](telemetry-correlation.md)),
consent and payload in `TEL-USE`/`TEL-PRIV` ([usage](telemetry-usage.md)), flush
budget, kill switch and env contract in `TEL-RUN`/`TEL-CFG` (runtime group, not
yet consolidated). Where a language row implements one of those, it names it.

## Verdict

1. **Every language here needs its own exit call; none delivers by default on every path.** Rust: `shutdown_with_timeout(d)` on each provider, never `force_flush` (hardcoded 5 s), never `Drop`. Python: `provider.shutdown()` in `finally`, `force_flush()` before any `os._exit`. Node: `await sdk.shutdown()` inside try/catch before `process.exit`. Shell and PowerShell: a synchronous, bounded POST per span. All measured ([R] §5-6, [PJ] §2, §6, [SP] §2.12).
2. **No SDK in wave 1 reads `TRACEPARENT` by itself** (Rust 0.33.1, Python 1.45.3, Node 0.302.0, Deno 2.9.6 all probed). Only the shell and PowerShell emitters and `otel-cli` 0.6.x do, by construction. Each language therefore ships the exact extract and inject snippet below (`TEL-RS-08`, `TEL-PY-05`, `TEL-TS-06`), as the language form of `TEL-CORR-01`, `-03` and `-13`.
3. **`OTEL_EXPORTER_OTLP_TIMEOUT` has no portable unit.** Rust, JS and the spec read milliseconds. Python reads seconds (`float(raw)`). `otel-cli` reads a Go duration, takes a bare integer as **seconds** and defaults to `1s` (newly found here, [F] [config.go](https://raw.githubusercontent.com/tobert/otel-cli/main/otelcli/config.go) `DefaultConfig`). Our shell emitters ignore the variable. Decision: never put it in an environment shared across languages; set the budget in code (`TEL-PY-03`, `TEL-RS-04`).
4. **Conflict 8 (Python default protocol) is settled from source: both dives were right, about different setup paths.** The exporter classes default to HTTP `http://localhost:4318` (proto-http) and gRPC `localhost:4317` (proto-grpc). The SDK configurator maps exporter name `otlp` with no protocol variable to `otlp_proto_grpc`. `opentelemetry-distro` `setdefault`s the protocol to `grpc`. So code that builds the exporter gets what it imported; every env- or zero-code-configured Python process gets gRPC 4317 unless `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` is set ([F] [configurator v1.45.3 L163-L168](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/v1.45.3/opentelemetry-sdk/src/opentelemetry/sdk/_configuration/__init__.py), [distro](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python-contrib/main/opentelemetry-distro/src/opentelemetry/distro/__init__.py)).
5. **Conflict 9 (JS logs) is settled: JS Logs API and SDK are Stable as of 2026-10-20; the status page lags.** `@opentelemetry/api` 1.10.0 (published 2026-10-20T18:23Z per `npm view @opentelemetry/api time`) "integrate[s] the Logs API into `@opentelemetry/api`" and exports `logs`; `@opentelemetry/sdk-logs` 3.0.0 "mark[s] `@opentelemetry/sdk-logs` as stable" and 3.1.2 peers only on `@opentelemetry/api >=1.10.0 <1.11.0` (`npm view @opentelemetry/sdk-logs@3.1.2 peerDependencies`, run 2026-12-04). The `@opentelemetry/api-logs` 0.223.0 package that [PJ] §7 cited is no longer in the 3.x dependency graph. The opentelemetry.io status row for JS still reads Development: its data file was last rewritten for JS on 2026-02-28 while the Rust row was updated 2026-10-10 and Go 2026-11-30 ([F] `data/instrumentation.yaml` commit history). [PJ]'s "treat JS logs as Development" is overruled; [EC] §9's direction is confirmed with a stronger reason. The OTLP log exporters stay on the experimental 0.302.x line, exactly like the trace exporters, so that is not a logs-specific caveat.
6. **Rust: OBS-12 is revised from a ban to a gate** ([R] §10). Measured happy-path cost of the SDK is 7-11 ms and 3.2-3.7 MB; the failure path is 7 s (batch) to 20 s (simple processor) against a black hole. The rule bans the unbounded pipeline, not the crates (`TEL-RS-11`). This matches the map's provisional fate.
7. **Rust pairing (conflict 11) is settled:** `tracing-opentelemetry` is one minor ahead (0.34.0 requires `opentelemetry ^0.33.0`), from crates.io dependency metadata ([R] §1).
8. **Python fork safety (conflict 10) is settled:** 1.45.3 re-creates batch processor and metric reader threads after fork and clears the child queue, but the `requests` socket and cumulative metric state are shared. The surviving rule is "initialise in the process that uses it" (`TEL-PY-06`).
9. **Shell default is a sourced POSIX-sh `curl` emitter; `otel-cli` is the alternative, Thoth is not for short steps** (conflict 17: `equinix-labs/otel-cli` is dormant since 2024-04-01; `tobert/otel-cli` v0.6.1 of 2026-11-09 is the live line) ([SP] §2.1-§2.3). PowerShell uses one 5.1-syntax emitter; `potel` and `OtelCollector` ignore `TRACEPARENT` ([SP] §2.10).
10. **Both scratch emitters (sh, ps1) must gain an `OTEL_SDK_DISABLED` check before they ship**: they read only endpoint, headers and resource variables (scratch grep, [F]). The Python stdlib emitter already honours it ([PJ] §10). This is a gap against `TEL-USE-06` and the coming `TEL-CFG` kill switch, fixed in `TEL-SH-01` and `TEL-PSH-02`.
11. **The VS Code extension rules from [PJ] §11 are handed to `TEL-DESK` (wave 2)**, as [usage](telemetry-usage.md) already routed them. No `TEL-TS` row restates them.

### Cross-language matrix (wave 1, as of 2026-12-04)

Cell sources: [R], [PJ], [SP], [EC] with section; P = probed by that dive, D = docs or source only; [F] = fetched by this consolidation.

| Language | SDK or tool version | Signals stable | Exit call that delivers | `OTEL_SDK_DISABLED` honoured | Default protocol and endpoint | `OTEL_EXPORTER_OTLP_TIMEOUT` unit | Env versus code | `TRACEPARENT` auto-read |
|---|---|---|---|---|---|---|---|---|
| Rust | `opentelemetry*` 0.33.1 (2026-10-09), `tracing-opentelemetry` 0.34.0 [R §1] | Logs, Metrics Stable; Traces, Context, Propagators Beta [R §1]; status data agrees [F] | `provider.shutdown_with_timeout(d)` per provider; not `force_flush`, not `Drop` [R §3, §6 P] | No: ignored even for `true` [EC §8 P] | `http/protobuf`, `http://localhost:4318`; `with_endpoint` used as given [EC §8 P; R §2 D] | milliseconds since 0.29.0 [R §2 D; EC §8 P] | code wins (issue 1225) [EC §6 P] | No; no carrier ships, PR 3574 open [R §7] |
| Python | `opentelemetry-sdk` 1.45.3 (2026-12-01), contrib 0.66b3 [PJ §1] | Traces, Metrics Stable; Logs Development [PJ §1; status data F] | `provider.shutdown()` in `finally`; atexit is a fallback that `os._exit` skips [PJ §2-§3 P] | case-insensitive `true` (probed `true`, `TRUE`); `1`, `yes` ignored [EC §8 P] | class: HTTP `http://localhost:4318`, gRPC `localhost:4317`; configurator `otlp` and distro: gRPC 4317 [F; EC §5 P] | seconds (`float`) [PJ §4 P; F] | code wins [EC §6 P] | No [PJ §5, §9 P] |
| TS/JS (Node) | `@opentelemetry/sdk-node` 0.302.0, stable 3.1.2, `api` 1.10.0; Node >=22.15.0 [PJ §1; F npm] | Traces, Metrics, Logs (API and SDK, logs since 2026-10-20) Stable; OTLP exporters 0.302.x [F] | `await sdk.shutdown()` in try/catch before `process.exit` [PJ §6 P] | case-insensitive `true` (probed `true`, `TRUE`); `1`, `yes` ignored; ignored when `OTEL_CONFIG_FILE` is set [EC §8 P] | `http/protobuf`, `http://localhost:4318` [EC §8 P] | milliseconds [PJ §4 P] | code wins [EC §6 P] | No [PJ §9 P] |
| JS (Deno 2.9.6) | built-in, `OTEL_DENO=true`, "in development" [PJ §8] | not stated by Deno [PJ §8] | automatic at exit; observable metrics are not flushed [PJ §8 P, D] | UNVERIFIED | `http/protobuf`, `localhost:4318` [PJ §8 D] | UNVERIFIED | n/a (env only) | No [PJ §8 P] |
| POSIX sh / Bash | no SDK; sourced `otel-span.sh` (raw `curl`, OTLP/JSON); alternative `tobert/otel-cli` 0.6.1 [SP §2.2, §2.4] | spans only | `otel_end` / `otel_emit`: synchronous `curl --max-time 2` [SP §2.4 P]; otel-cli: exports per invocation | lib: No (gap) [F scratch grep]; otel-cli: not read [F config.go] | lib: `http/json`, no default endpoint, no-op when unset [SP §2.4]; otel-cli: no default endpoint (non-recording, inert, when unset), protocol defaults to gRPC, bare `host:port` is gRPC [F config.go `DefaultConfig` `Endpoint: ""`, `Protocol: ""`; F README "continues to default to gRPC"] | lib: not read, own `OTEL_SHELL_MAX_TIME` in seconds; otel-cli: Go duration, default `1s`, bare integer = seconds [F config.go] | n/a (env only) | Yes, by construction (`otel_begin`; otel-cli 0.6.x env-carrier propagator) [SP §2.2, §2.6 P] |
| PowerShell (pwsh 7.4.2/7.5.0 run; 5.1 UNVERIFIED) | no SDK; `otel-span.ps1` (5.1 syntax) [SP §2.11] | spans only | `Send-OtelSpan`: synchronous `Invoke-RestMethod -TimeoutSec` [SP §2.11 P] | No (gap) [F scratch grep] | `http/json`, no default endpoint [SP §2.11] | not read, own `OTEL_SHELL_MAX_TIME` in seconds [F scratch] | n/a (env only) | Yes (emitter); `potel`, `OtelCollector`, bare `ActivitySource`: No [SP §2.10 P] |

## The ruleset

Severity follows the contract: rules resting only on argued sources are CONSIDER.
Each rule names the cross-language rule it implements where one exists. File
searches use `git ls-files -z ... | xargs -0 -r grep -s -E` with portable options
(no `\b`; no second-stage `xargs` without `-0`). `-s` silences the
`Is a directory` errors that submodule gitlinks cause. **Pass means empty stdout,
never exit status**: `xargs` exits 123 whenever grep finds nothing. Where a check
says "hits", list the hits and apply the stated condition.

Kill switch, all hand-built emitters (`TEL-SH-01`, `TEL-PSH-02`, `TEL-PY-09`):
`OTEL_SDK_DISABLED` disables on case-insensitive `true` (`true`, `True`, `TRUE`),
per the [spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md)
and `TEL-USE-06` (which also allows `1`, `yes`, `on`). Compare case-insensitively
(`tr '[:upper:]' '[:lower:]'` in sh, `-ieq`/`-eq` in PowerShell); a literal
`= "true"` or `-ceq` test is a defect.

Positive controls: most checks hit 0 in all 10 fleet repos because the fleet uses
none of these SDKs, so a 0 proves nothing alone. Each check needs a violating and a
compliant fixture; the check must hit the first and miss the second. The review
pass (2026-12-04) built fixtures for RS-01, -03, PY-02, -09, TS-02, -04, -06,
SH-02, -03, -06, PSH-01, -03 in a session scratchpad; they are not yet committed
(open question below).

Hand-built emitters (sh, ps1, stdlib Python) extract with tracecontext only and do
not consult `OTEL_PROPAGATORS`. This is a stated exception to `TEL-CORR-01`'s
"through the propagator `OTEL_PROPAGATORS` configures"; `baggage` is not carried.

### Rust (`TEL-RS`)

**TEL-RS-01 (MUST).** Pin every `opentelemetry*` crate with `=X.Y.Z`, the same X.Y.Z for all (`=0.33.1` as of 2026-12), `default-features = false` and named features; enforce it with a manifest test, and re-run the black-hole exit test on every bump.
- Why: 0.x minors break the API (0.33.0 made retry modules private); the `opentelemetry-otlp` defaults add `metrics`, `internal-logs` and a blocking client ([R] §1-§2).
- Verify: each prints nothing: (1) `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -s -n -E '^opentelemetry[-_a-z]* *= *("[^=]|\{ *version *= *"[^=])'`; (2) `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -s -n -E '^\[(workspace\.)?dependencies\.opentelemetry'` (table form, which (1) cannot see); (3) features, root manifest only: `grep -n -E '^opentelemetry[-_a-z]* *= *\{' Cargo.toml | grep -v 'default-features *= *false'`. Member `opentelemetry*.workspace = true` lines are exempt (they inherit the root pin). Verified on ocx: all three empty; fixture `= "0.33"`, `^0.33.1` and a `[dependencies.opentelemetry-stdout]` table each hit.

**TEL-RS-02 (MUST).** Pin `tracing-opentelemetry` to the release whose `opentelemetry` requirement matches the pinned minor (0.34.0 for 0.33.x, 0.33.0 for 0.32.x, as of 2026-12).
- Why: a mismatch compiles, links two `Context` types, and spans never export ([R] §1, crates.io dependency metadata).
- Verify: `cargo tree --locked --offline --workspace -d -e normal | grep -E '^(tracing-)?opentelemetry[-_a-z]* v'` prints nothing (ran clean on ocx). Portable proxy without cargo: `git ls-files -z '*Cargo.lock' | xargs -0 -r grep -s -h -E '^name = "(tracing-)?opentelemetry[-_a-z]*"' | sort | uniq -d` prints nothing.

**TEL-RS-03 (MUST).** On every exit path the program owns (normal return, error return, before each `std::process::exit`, in the signal handler), call `shutdown_with_timeout(d)` on each provider, traces before logs, with `d` taken from one total budget. Never call `force_flush()` on the exit path, never rely on `Drop` or a global shutdown, and never read `Ok(())` as delivered.
- Why: measured: `Drop`, `process::exit`, an unwinding panic and default SIGINT all delivered 0 spans; `force_flush` has a hardcoded 5 s timeout (`span_processor.rs:693`); budgets add across providers; 0.33.1 returns `Ok(())` after a failed final export (#3793, fixed unreleased) ([R] §3, §6, §8).
- Verify (gate): a test runs the binary against a non-answering listener and asserts exit within budget + 250 ms, once per exit path. Lint aids: `git ls-files -z '*.rs' ':!:*/tests/*' | xargs -0 -r grep -s -n -E '\.force_flush\(\)'` prints nothing; in files that build a provider (`git ls-files -z '*.rs' ':!:*/tests/*' | xargs -0 -r grep -s -l -E 'opentelemetry_sdk'`), the count from `grep -s -n -B6 -E 'process::exit\(' <files> | grep -c 'shutdown_with_timeout'` is at least the number of `process::exit(` sites.

**TEL-RS-04 (MUST).** A CLI's OTLP exporter sets `.with_retry_policy(RetryPolicy::disabled())` and `.with_timeout(budget)` in code, and never uses `SimpleSpanProcessor` or `with_simple_exporter` over the network.
- Why: retries are on by default since `opentelemetry-otlp` 0.33.0 (3 retries); the default exporter timeout is 10 s; the simple processor exports per span end (2 spans = 20 s measured) ([R] §2, §5).
- Verify: `git ls-files -z '*.rs' ':!:*/tests/*' | xargs -0 -r grep -s -n -E 'with_simple_exporter|SimpleSpanProcessor'` prints nothing, or only lines inside `#[cfg(test)]` modules (review); every file listed by `git ls-files -z '*.rs' | xargs -0 -r grep -s -l -E 'with_http\(\)|with_tonic\(\)'` also matches `grep -s -l 'RetryPolicy::disabled'`.

**TEL-RS-05 (SHOULD).** A binary built with `panic = "abort"` flushes from a panic hook that calls `shutdown_with_timeout`; an unwinding binary may use `catch_unwind`, shutdown, `resume_unwind` instead.
- Why: the only two endings that delivered in the exit-mode table; a hook doing network I/O can deadlock if the exporter thread panicked, hence the bound ([R] §6).
- Verify: `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -s -n -E '^[[:space:]]*panic *= *"abort"'` lists the abort profiles (comments excluded; ocx: `Cargo.toml:60` only). If any is listed in a crate that builds a provider, `git ls-files -z '*.rs' | xargs -0 -r grep -s -l -E 'panic::set_hook' | while IFS= read -r f; do grep -q 'shutdown_with_timeout' "$f" && printf '%s\n' "$f"; done` prints at least one file.

**TEL-RS-06 (MUST).** Every `tokio::spawn`, `spawn_blocking` and `std::thread::spawn` started inside a span carries it: `.instrument(Span::current())`, `.in_current_span()`, or `span.in_scope(..)` inside the closure. This extends OBS-19 from `tokio::spawn` to all three.
- Why: all three were measured to orphan the child span into a new trace ([R] §8).
- Verify (gate): an in-memory exporter test asserts the child's parent for each of the three spawn kinds. Applies only to crates whose `Cargo.toml` lists `tracing-opentelemetry`; elsewhere spans are not exported (ocx has 232 spawn sites and no bridge). Lint aid, approximate (a multi-line `.instrument` after the closing brace is a false positive): `git ls-files -z '*.rs' ':!:*/tests/*' | xargs -0 -r grep -s -n -E '(tokio::spawn|spawn_blocking|thread::spawn)\(' | grep -v -E 'instrument|in_current_span|in_scope'`, restricted to those crates.

**TEL-RS-07 (MUST).** The `opentelemetry-appender-tracing` layer carries a filter dropping targets `hyper`, `hyper_util`, `reqwest`, `h2`, `tonic`, `tower` and `opentelemetry`.
- Why: unfiltered, the bridge exported the HTTP stack's own events, including the export path's, as log records carrying the endpoint host (measured) ([R] §8).
- Verify: `git ls-files -z '*.rs' | xargs -0 -r grep -s -l 'OpenTelemetryTracingBridge' | while IFS= read -r f; do grep -q -E '"(hyper|hyper_util|reqwest|h2|tonic|tower|opentelemetry)"' "$f" || printf '%s\n' "$f"; done` prints nothing (the target list must sit in the bridge's file, e.g. as a constant); an idle-run test counts only application records.

**TEL-RS-08 (MUST).** Read the parent with an env-snapshot `Extractor` and `TraceContextPropagator`, and call `set_parent` on the root span before it is entered; inject children only through `Command::envs`. Implements `TEL-CORR-01`, `-03`, `-13` in Rust:

```rust
pub struct EnvCarrier(pub HashMap<String, String>);
impl EnvCarrier {
    pub fn from_process() -> Self { Self(std::env::vars().map(|(k, v)| (k.to_ascii_uppercase(), v)).collect()) }
}
impl Extractor for EnvCarrier {
    fn get(&self, key: &str) -> Option<&str> { self.0.get(&key.to_ascii_uppercase()).map(String::as_str) }
    fn keys(&self) -> Vec<&str> { self.0.keys().map(String::as_str).collect() }
}
impl Injector for EnvCarrier {
    fn set(&mut self, key: &str, value: String) { self.0.insert(key.to_ascii_uppercase(), value); }
}
// extract once at startup
let parent = TraceContextPropagator::new().extract(&EnvCarrier::from_process());
let root = tracing::info_span!("cli.run");
let _ = root.set_parent(parent);                 // before root.enter() and before any child span
// inject per child
let mut c = EnvCarrier(HashMap::new());
TraceContextPropagator::new().inject_context(&tracing::Span::current().context(), &mut c);
Command::new(exe).envs(c.0.iter()).status()?;
```
- Why: no Rust SDK or `tracing` layer reads the carrier as of 0.33.1 (#3839 closed unmerged, #3574 open); verified end to end through four binaries ([R] §7). If #3839's `Cow` change lands, `Extractor::get` changes signature.
- Verify: a test sets `TRACEPARENT=00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01` and asserts the exported root `parentSpanId` is `b7ad6b7169203331`.

**TEL-RS-09 (SHOULD).** Use the default thread-based batch processors and `PeriodicReader`; never enable `rt-tokio` or `experimental_*async_runtime` features, and never add `#[tokio::main]` only because OTLP is used.
- Why: the async-runtime processors ignored the shutdown timeout (#3589); the async periodic reader binds the wrong runtime (#3601, open); the default `reqwest-blocking-client` ran with no runtime ([R] §3-§4, §8).
- Verify: `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -s -n -E 'rt-tokio|async_runtime'` prints nothing.

**TEL-RS-10 (SHOULD).** Pass the full signal URL (`.../v1/traces`, `.../v1/logs`) to `with_endpoint`; only the generic `OTEL_EXPORTER_OTLP_ENDPOINT` env value gets the path appended.
- Why: `with_endpoint` is used as given (`resolve_http_endpoint`, `exporter/http/mod.rs:762-787`); agents expect the append and post to `/` ([R] §2). grim appends `/v1/logs` itself for this reason (`config.rs:135-146`).
- Verify: `git ls-files -z '*.rs' | xargs -0 -r grep -s -n -E '\.with_endpoint\('` lists the call sites (ocx: `export.rs:173` only; the bare pattern also hit helper names like `section_with_endpoint`); review that each argument ends in `/v1/<signal>` or comes from one function that appends it.

**TEL-RS-11 (SHOULD).** Replace OBS-12's ban with a gate: a new `opentelemetry*` line in a short-lived CLI manifest needs an ADR link beside it, `TEL-RS-01`'s pin test, and a black-hole exit-budget test. A usage ping uses the single-export pattern (one `LogExporter::export`, own `HttpClient`, retries off, one outer deadline), never a `BatchSpanProcessor`.
- Why: the happy path costs 7-11 ms and 3.2-3.7 MB; the unbounded failure path costs 7-20 s; the single-export pattern stays under its 500 ms cap by construction ([R] §5, §9, §10).
- Verify: `git ls-files '*Cargo.toml' | while IFS= read -r f; do awk '/^[[:space:]]*#/{c=$0} /^opentelemetry/ && c !~ /adr_/ {print FILENAME":"FNR}' "$f"; done` prints nothing (the nearest comment above each `opentelemetry*` line names an ADR). Verified: ocx clean; a fixture line under an unrelated comment is listed.

### Python (`TEL-PY`)

**TEL-PY-01 (MUST).** Pin `opentelemetry-api`, `opentelemetry-sdk` and every `opentelemetry-exporter-otlp-proto-*` to one `1.N.x` (1.45.3 as of 2026-12) and contrib, distro and semconv to the paired `0.(N+21)bX` (0.66b3); never 1.45.0.
- Why: split minors fail at import; 1.45.0 switched to a urllib3 transport that ignores `HTTPS_PROXY`, restored in 1.45.1 (probed) ([PJ] §1, §5).
- Verify: each prints nothing: `git ls-files -z '*pyproject.toml' '*requirements*.txt' | xargs -0 -r grep -s -n -E 'opentelemetry-(api|sdk|exporter-otlp-proto-(http|grpc))[^0-9]*1\.45\.0([^0-9.]|$)'`; `git ls-files -z '*uv.lock' | xargs -0 -r grep -s -h -A1 -E '^name = "opentelemetry-(api|sdk|exporter-otlp-proto-(http|grpc))"' | grep -E 'version = "1\.45\.0"'` (in `uv.lock` the version is on the next line). The three versions in `uv.lock` are equal: the same `-A1` stage piped to `grep '^version' | sort -u` prints one line.

**TEL-PY-02 (MUST).** A short-lived process builds an explicit `TracerProvider` with a span processor and calls `provider.shutdown()` in `finally`; any code path that ends in `os._exit` (a `multiprocessing` child included) calls `provider.force_flush()` first.
- Why: the atexit hook (`shutdown_on_exit=True`) flushes a normal exit but `os._exit` skips it: `mp-fork-noflush` lost its span ([PJ] §2-§3).
- Verify: each prints nothing: `git ls-files '*.py' | while IFS= read -r f; do grep -q -E 'TracerProvider\(' "$f" && ! grep -q -E 'shutdown\(\)|force_flush\(' "$f" && printf '%s\n' "$f"; done`; `git ls-files '*.py' | while IFS= read -r f; do grep -q 'opentelemetry' "$f" && grep -q -E 'os\._exit\(' "$f" && ! grep -q 'force_flush(' "$f" && printf '%s\n' "$f"; done` (only OTel files; ocx's three `os._exit` hits are non-OTel tests).

**TEL-PY-03 (MUST).** Bound a Python exporter in code: `OTLPSpanExporter(timeout=<seconds>)` with a unit comment. Never set `OTEL_EXPORTER_OTLP_TIMEOUT` or its per-signal forms in an environment other languages or `otel-cli` inherit, and never rely on `OTEL_BSP_EXPORT_TIMEOUT`/`OTEL_BLRP_EXPORT_TIMEOUT`.
- Why: Python reads the variable as seconds (`=2000` blocked past 25 s, `=2` took 2.01 s); `otel-cli` also reads a bare integer as seconds; Rust and JS read milliseconds; the BSP/BLRP timeouts are stored and never enforced (issue 4555, open), and `BatchSpanProcessor.shutdown()` takes no timeout ([PJ] §4, [EC] §8, [F] config.go).
- Verify: `git ls-files -z '*.py' '*.sh' '*.ps1' '*.yml' '*.yaml' '*Taskfile*' '*.toml' ':!:.agents' ':!:.claude' ':!:*/tests/*' | xargs -0 -r grep -s -n -E 'OTEL_(EXPORTER_OTLP_((TRACES|METRICS|LOGS)_)?TIMEOUT|B(SP|LRP)_EXPORT_TIMEOUT)' | grep -v -E '#.*(ms|seconds)'` prints nothing (scope: files that can set an inherited environment; docs, research notes, Rust readers and goldens are out of scope).

**TEL-PY-04 (MUST).** Build the exporter from the HTTP class in code for CLIs, steps and scripts. Wherever the env configurator runs (`OTEL_TRACES_EXPORTER=otlp`, `opentelemetry-instrument`, distro), set `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` next to the endpoint. Keep `opentelemetry-distro` and `opentelemetry-instrument` out of CLIs and scripts.
- Why: the configurator maps `otlp` with no protocol to gRPC 4317 and the distro forces `grpc` ([F] source; [EC] §5 probe); the uv bootstrap must be redone after every `uv sync` ([PJ] §5).
- Verify: `git ls-files -z '*pyproject.toml' '*.py' | xargs -0 -r grep -s -n -E 'opentelemetry-distro|opentelemetry-instrument|otlp-proto-grpc'` hits only service directories (review); `git ls-files -z ':!:*.md' | xargs -0 -r grep -s -n -A3 -B3 -E 'OTEL_TRACES_EXPORTER[ =:]+"?otlp' | grep -c 'OTEL_EXPORTER_OTLP_PROTOCOL'` is at least the number of `OTEL_TRACES_EXPORTER=otlp` sites.

**TEL-PY-05 (MUST).** Extract once at startup with `EnvironmentGetter` over the mapping passed explicitly, and inject into a copy passed as `env=`. Import the private module in exactly one helper module. Implements `TEL-CORR-01`, `-03`, `-13`:

```python
from opentelemetry.propagators._envcarrier import EnvironmentGetter, EnvironmentSetter  # private in 1.45.3
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
prop = TraceContextTextMapPropagator()
parent_ctx = prop.extract(os.environ, getter=EnvironmentGetter())   # since 1.44.0 the mapping is passed explicitly (#5366)
env = os.environ.copy()
prop.inject(env, setter=EnvironmentSetter())                       # current span -> env["TRACEPARENT"]
subprocess.run(argv, env=env, check=True)
```
- Why: no Python SDK path auto-reads `TRACEPARENT` (probed: new trace id); 1.44.0 removed snapshot caching, so the getter takes the mapping ([PJ] §5, §9).
- Verify: `git ls-files -z '*.py' | xargs -0 -r grep -s -l -E '_envcarrier'` prints exactly one file; a `TRACEPARENT` test asserts the parent span id.

**TEL-PY-06 (SHOULD).** Initialise the SDK in the process that uses it: a pre-fork server's post-fork worker hook, or `multiprocessing` with the `spawn` context.
- Why: 1.45.3 re-creates threads after fork, but the `requests` socket is shared (same client port in parent and child) and the metric reader re-exports the parent's cumulative datapoints (issue 2767, open) ([PJ] §3).
- Verify (review list): `git ls-files '*.py' | while IFS= read -r f; do grep -q 'opentelemetry' "$f" && grep -s -n -H -E "os\.fork\(|get_context\(.fork.\)" "$f"; done`; review each hit for an SDK built before the fork. Non-OTel files are out of scope (ocx's two `os.fork()` hits are).

**TEL-PY-07 (SHOULD).** Treat Python logs as Development (as of 2026-12): attach `opentelemetry.instrumentation.logging.handler.LoggingHandler` only in application entry points, never in a library (PY-OBS-01), and import nothing else from `opentelemetry.sdk._logs` beyond provider and processor types.
- Why: the SDK's own `LoggingHandler` is deprecated and warns; the changelog banner announces breaking changes for logs ([PJ] §5).
- Verify: `git ls-files -z '*.py' | xargs -0 -r grep -s -n -E 'from opentelemetry\.sdk\._logs import .*LoggingHandler'` prints nothing.

**TEL-PY-08 (SHOULD).** Keep the default `requests` HTTP transport; never pass a urllib3 transport where `HTTPS_PROXY` matters.
- Why: the urllib3 transport sent nothing through a configured proxy (probed) ([PJ] §5).
- Verify: `git ls-files -z '*.py' ':!:*/tests/*' ':!:test_*' | xargs -0 -r grep -s -n -E '_urllib3|_load_http_transport_factory|_transport='` prints nothing.

**TEL-PY-09 (MUST).** A hand-rolled stdlib OTLP/HTTP JSON emitter is allowed only for a single-span step emitter in a tool that may not depend on the SDK, and then it: uses hex ids, decimal-string nanosecond fields and lowerCamelCase keys; installs a no-redirect opener; uses a timeout of more than 0 and at most 5 s and never raises; returns early when `OTEL_SDK_DISABLED` is case-insensitive `true` (`.strip().lower() == "true"`); resolves the endpoint like the spec (per-signal as-is, generic + `/v1/traces`); parses `TRACEPARENT` strictly and drops a stale `TRACESTATE`; and has a test against a local receiver.
- Why: `urllib.request` replays `Authorization` on a redirect; `bep_to_otlp.py` ignores protocol, timeout, compression and `OTEL_SDK_DISABLED`; base64 ids from `MessageToDict` are invalid OTLP/JSON. The 45-line verified emitter met every condition against Collector 0.166.0 ([PJ] §10). The official alternative is `opentelemetry-exporter-otlp-json-http` 0.66b3 (Beta).
- Verify, per emitter file `<f>` (not repo-wide; ocx: `scripts/bep_to_otlp.py`): must hit: `grep -s -n -E 'HTTPRedirectHandler|redirect_request' <f>`, `grep -s -n -E 'timeout *= *([1-4](\.[0-9]+)?|5(\.0+)?)([^0-9._]|$)' <f>`, `grep -s -n -F 'OTEL_SDK_DISABLED' <f>`, `grep -s -n -E '\.lower\(\)|casefold\(\)' <f>`; must not hit: `grep -s -n -E 'timeout *= *(0+(\.0*)?([^0-9._]|$)|[0-9]{2,}|[0-9]_|[6-9]|5\.[0-9]*[1-9])' <f>` (verified on a fixture: hits `0`, `5.5`, `30`, `1_000`; misses `5`, ` = 2`). Runtime: with `OTEL_SDK_DISABLED=TRUE`, a local listener receives 0 requests; a test file mentions `traceId`.

### TypeScript and JavaScript (`TEL-TS`)

**TEL-TS-01 (MUST).** Use matching lines: `@opentelemetry/sdk-node` 0.30N.x with stable 3.N.x packages and exactly one `@opentelemetry/api` 1.10.x (as of 2026-12: 0.302.0, 3.1.2, 1.10.0; Node >=22.15.0). Import providers from `@opentelemetry/sdk-trace`; never `sdk-trace-base`, `sdk-trace-node`, `sdk-trace-web`, Jaeger packages, or deep `build/` imports. Pin experimental 0.x packages exactly.
- Why: 3.0.0 removed those packages (ERESOLVE when mixed); the README compatibility table stops at 2.0.x/0.200.x; `sdk-node` peers on `@opentelemetry/api >=1.10.0 <1.11.0` ([PJ] §1, §7).
- Verify: `git ls-files -z '*package.json' | xargs -0 -r grep -s -n -E '@opentelemetry/(sdk-trace-base|sdk-trace-node|sdk-trace-web|exporter-jaeger|propagator-jaeger)'` prints nothing; `npm ls @opentelemetry/api` shows one version.

**TEL-TS-02 (MUST).** Every exit path of a process that started the SDK runs `await sdk.shutdown()` inside try/catch before `process.exit()`; a SIGTERM handler does the same and exits 143. Never shut down from `process.on('exit')` or rely on `beforeExit` when `process.exit` may run.
- Why: no shutdown, or `beforeExit` followed by `process.exit`, delivered 0 requests; `shutdown()` rejects on a failed export and, uncaught, turned the exit code into 1 (measured) ([PJ] §6).
- Verify, over SDK files (`git ls-files '*.ts' '*.mts' '*.mjs' '*.js' | while IFS= read -r f; do grep -q -E 'startNodeSdk|new NodeSDK' "$f" && printf '%s\n' "$f"; done`): `grep -s -n -A5 -E "process\.on\(['\"](exit|beforeExit)['\"]" <files> | grep -E 'shutdown\('` prints nothing (only `process.on`, not a child's `.on('exit')`); `grep -s -n -B4 -E 'process\.exit\(' <files> | grep -c 'shutdown('` is at least the number of `process.exit(` sites. Gate: a test with a failing exporter asserts the exit code is unchanged and one request arrived.

**TEL-TS-03 (MUST).** A CLI sets `OTEL_LOG_LEVEL=none` (or `error`, or the `logLevel` option) before `startNodeSdk()`.
- Why: `startNodeSdk` logs SDK diagnostics at INFO to stdout (80 bytes measured on an error-free run), breaking a CLI whose stdout is data ([PJ] §6).
- Verify: run the CLI twice with the same input, armed and with `OTEL_SDK_DISABLED=true`: `cmd >out.txt 2>err.txt; OTEL_SDK_DISABLED=true cmd >out.off.txt 2>/dev/null; cmp out.txt out.off.txt` succeeds (for a CLI with no stdout of its own: `test ! -s out.txt`).

**TEL-TS-04 (SHOULD).** In a CLI, load the SDK with `await import('@opentelemetry/sdk-node')` only after the consent and kill-switch gate passes (`TEL-USE-01`, `-03`).
- Why: the import costs about 0.4 s against 44 ms for an empty Node start ([PJ] §6).
- Verify: `git ls-files -z '*.ts' '*.mts' '*.mjs' | xargs -0 -r grep -s -n -E "(^[[:space:]]*(import|\}).* from +|^import +)['\"]@opentelemetry/(sdk-node|exporter-)"` has no hit in CLI entry modules (catches named, side-effect and multi-line static imports; verified on a fixture).

**TEL-TS-05 (SHOULD).** Start the SDK with `startNodeSdk()` in new code; services preload it with `node --import ./telemetry.mjs` (ESM, plus `--experimental-loader=@opentelemetry/instrumentation/hook.mjs`) or `--require` (CJS), from a preload file that imports no application module.
- Why: only `startNodeSdk()` honours `OTEL_CONFIG_FILE`; instrumentation patches only modules loaded after the SDK starts ([PJ] §6, [EC] §4).
- Verify: `git ls-files -z '*.ts' '*.mts' '*.mjs' '*.js' | xargs -0 -r grep -s -n -E 'new NodeSDK\(' | cut -d: -f1 | sort -u | grep -v -x -F -f .agents/telemetry-allow.txt` prints nothing, where the per-repo allowlist names files marked for migration (absent file means an empty allowlist; create it empty).

**TEL-TS-06 (MUST).** Read the carrier with `@opentelemetry/propagator-env-carrier` (`EnvironmentGetter`, carrier `undefined`) and write with `EnvironmentSetter(copy)` into `{ ...process.env }` passed as `env` to `spawn`/`execFile`; pin the package exactly. Implements `TEL-CORR-01`, `-03`, `-13`:

```js
const prop = new W3CTraceContextPropagator();
const parent = prop.extract(ROOT_CONTEXT, undefined, new EnvironmentGetter());   // reads live process.env once, at startup
const env = { ...process.env };
prop.inject(context.active(), undefined, new EnvironmentSetter(env));           // writes only into env, never process.env
spawnSync(cmd, args, { env, stdio: 'inherit' });
```
- Why: neither Node nor Deno reads `TRACEPARENT` (probed); the package is experimental 0.302.0 ([PJ] §8-§9).
- Verify: `git ls-files -z '*package.json' | xargs -0 -r grep -s -n -E '"@opentelemetry/propagator-env-carrier" *: *"' | grep -v -E '": *"[0-9]+\.[0-9]+\.[0-9]+"'` prints nothing (any non-exact spec: `^`, `~`, `latest`, `>=`, `*`, `x`; assumes one dependency per line, as npm writes it).

**TEL-TS-07 (SHOULD).** Take the Logs API from `@opentelemetry/api` 1.10 or later (`import { logs } from '@opentelemetry/api'`); never add `@opentelemetry/api-logs`. Keep TS-OBS-02: an OTel logs pipeline is not a CLI logging library, and `console.*` is not routed into it.
- Why: as of `@opentelemetry/api` 1.10.0 (published 2026-10-20) the Logs API lives in the stable API package and `sdk-logs` 3.1.2 peers only on it; `api-logs` 0.223.0 is outside the 3.x graph ([F] api CHANGELOG 1.10.0; `npm view @opentelemetry/api time`; `npm view @opentelemetry/sdk-logs@3.1.2 peerDependencies`, both run 2026-12-04).
- Verify: `git ls-files -z '*package.json' | xargs -0 -r grep -s -n -F '@opentelemetry/api-logs'` prints nothing.

**TEL-TS-08 (CONSIDER).** Under Deno, set `OTEL_DENO=true` only for services; a CLI step reads the carrier explicitly, sets `OTEL_EXPORTER_OTLP_PROTOCOL`, and expects `console.*` to be exported as logs.
- Why: probed Deno 2.9.6 behaviour, but Deno labels its integration "in development" and features move per minor ([PJ] §8).
- Verify: `git ls-files -z ':!:*.md' ':!:.agents' ':!:.claude' | xargs -0 -r grep -s -n -F 'OTEL_DENO' | cut -d: -f1 | sort -u | grep -v -x -F -f .agents/telemetry-allow.txt` prints nothing (allowlist names the service task files).

### POSIX shell and Bash (`TEL-SH`)

**TEL-SH-01 (MUST).** A shell step emits through a sourced POSIX-sh emitter that is a no-op when no endpoint is set or `OTEL_SDK_DISABLED` is case-insensitive `true`, bounds the POST (`curl --max-time` at most 2, `--connect-timeout` at most 1), and survives a `set -eu` caller (every failure returns 0).
- Why: a stalled collector cost 2036 ms per span; an unguarded `x=$(cmd)` killed a `set -eu` caller with rc 7 until fixed; the scratch library lacks the kill switch (`TEL-USE-06`) ([SP] §2.4, §2.12; [F] scratch grep).
- Verify, runtime (a script, each must pass): (1) `sh -c 'set -eu; . ./otel-span.sh; OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:1 otel_run t true; echo $?'` prints 0 (passes today); (2) with `OTEL_SDK_DISABLED=TRUE` and the endpoint on a local listener, the listener receives 0 bytes (fails today by design: the emitter has no kill switch); (3) with `OTEL_EXPORTER_OTLP_ENDPOINT` unset and a `curl` stub first on `PATH` that logs calls, 0 calls are logged. Static: `git ls-files '*.sh' | while IFS= read -r f; do grep -q 'v1/traces' "$f" && ! grep -q -e '--max-time' "$f" && printf '%s\n' "$f"; done` prints nothing (file-level, because the shipped emitter splits the curl call over continuation lines).

**TEL-SH-02 (MUST).** Feed OTLP headers to curl through `-K -` from `printf` (a builtin) or a mode-0600 file; never `-H "Authorization: ..."` with a credential. The credential reaches only the emitting step's own `env:` (`TEL-CORR-06` owns the `GITHUB_ENV` ban).
- Why: SH-SEC-02; a `/proc/*/cmdline` scan during a stalled call found the secret once with `curl -H` and 0 times with `-K -` ([SP] §2.8).
- Verify: `git ls-files -z '*.sh' '*.yml' '*.yaml' | xargs -0 -r grep -s -n -i -E '(-H|--header)[ =]+.?(authorization|x-api-key|api-key)'` prints nothing; the check is per line and independent of `curl` on that line, so it sees continuation lines (verified on a fixture). Hits on non-OTLP calls (ocx `e2a_source.sh:9`, `taskfiles/infra.taskfile.yml:21`) are real argv leaks but belong to SH-SEC-02, not `TEL`; report them there. The `/proc/*/cmdline` scan in [SP] §2.8 is the runtime gate.

**TEL-SH-03 (MUST).** Mint ids from `/dev/urandom` with `od -An -N16 -tx1 /dev/urandom | tr -d ' \n'` (fallbacks `hexdump -v -n 16 -e '1/1 "%02x"'`, `xxd -l 16 -p`, `openssl rand -hex 16`), check the result against the W3C id grammar (length 32 or 16, `[0-9a-f]`, not all zero), and mint a fresh span id for every span; never `$RANDOM`, `$$`, `date` or `uuidgen`.
- Why: the four commands produced 2000 of 2000 valid unique ids on dash, bash and BusyBox; a missing tool yields an empty or short id, which the grammar check catches ([SP] §2.5; [W3C](https://www.w3.org/TR/trace-context-2/)).
- Verify (gate): the id-quality test (2000 ids valid and unique per shell). Lint: `git ls-files -z '*.sh' | xargs -0 -r grep -s -n -E 'RANDOM|uuidgen|\$\$' | grep -E '^[^:]*:[0-9]+:.*(trace|span)'` prints nothing (matches the line text, not the file name; verified on a fixture named `otel-span2.sh`).

**TEL-SH-04 (MUST).** Accept `date +%s%N` only when the result is at least 19 digits; otherwise use `$(date +%s)000000000`.
- Why: BusyBox prints 10 digits with exit 0, which passes a digits-only test and yields wrong-scale timestamps ([SP] §2.5).
- Verify: with `N` = the line count of `git ls-files -z '*.sh' '*.yml' '*.yaml' | xargs -0 -r grep -s -n -F '%s%N'`, the count from `git ls-files -z '*.sh' '*.yml' '*.yaml' | xargs -0 -r grep -s -A6 -F '%s%N' | grep -c -F '${#'` is at least `N` (the shipped emitter complies: `otel-span.sh:48`, test at `:52`).

**TEL-SH-05 (MUST).** Parse an inherited `TRACEPARENT` strictly (`00`, four fields, lowercase hex 32/16/2, non-zero ids) and start a new root on any failure; export the span's own `TRACEPARENT` while it runs and restore the caller's value (or unset state) afterwards.
- Why: W3C says to ignore malformed headers; restoring makes sequential spans siblings; 9 edge inputs passed on three shells ([SP] §2.6).
- Verify: run `scratch/lang-shell-powershell/run-all.sh` (dash, bash, BusyBox ash in docker; collector started by the script); then `grep -c '^FAIL' out/edge-*.txt` is 0 for each file and `grep -c '^PASS' out/edge-*.txt` is 9 for each (the edge set: uppercase, all-zero trace and span id, version `ff`, five fields, garbage, unsampled).

**TEL-SH-06 (SHOULD).** A root minted from `/dev/urandom` writes flags `03`; a propagated parent keeps its flags; a parent with the sampled bit clear exports nothing. A trace id minted from a CSPRNG (`/dev/urandom`, .NET `RandomNumberGenerator`) counts as "SDK-random" under `TEL-CI-03`.
- Why: W3C Level 2 sets the random flag `0x02` as a SHOULD when at least the right-most 7 bytes are random (a Candidate Recommendation Draft dated 2024-03-28), and the OTel SDK spec says "SHOULD set the Random flag"; all 16 bytes here are CSPRNG output ([SP] §2.5).
- Verify (gate): `env -u TRACEPARENT sh -c '. ./otel-span.sh; otel_begin x; echo $TRACEPARENT' | grep -E -- '-03$'` prints one line (passes today, with or without an endpoint); the unsampled edge case exports 0 spans. Review list: `git ls-files -z '*.sh' | xargs -0 -r grep -s -n -E "TRACEPARENT=[\"']?00-[^\"' ]*-0[0-9a-f][\"']?( |\$)"` lists every hardcoded flag, quoted or not; a hit on a minted root must read `-03`, a propagated-parent fixture is fine.

**TEL-SH-07 (MUST).** Model a long span as one span emitted at the end, with its span id reserved and exported as `TRACEPARENT` at the start and its start time saved (non-secret `GITHUB_ENV` line or a 0600 file); the closing step runs with `if: always()`.
- Why: OTLP has no open span; `otel-cli span background` killed with SIGKILL exported nothing ([SP] §2.2, §2.7).
- Verify: `git ls-files '.github/*.yml' '.github/*.yaml' | while IFS= read -r f; do grep -q -E 'otel_begin|OTEL_ROOT_START_NS' "$f" && ! grep -q -E 'if: *\$?\{?\{? *always\(\)' "$f" && printf '%s\n' "$f"; done` prints nothing (covers `.yaml` workflows and composite actions under `.github/actions/*/action.yml`).

**TEL-SH-08 (SHOULD).** When a binary is wanted, pin `tobert/otel-cli` (v0.6.1 or newer) by version and checksum; never reference `equinix-labs/otel-cli`, `krzko/opentelemetry-shell` or `serkan-ozal/otel-bash`; never source Thoth's `otel.sh` in a step expected to run under a few seconds.
- Why: last releases v0.4.5 2024-04-01, v0.0.9 2022-10-13 (last push 2023-11-11) and v0.0.2 2023-09-19 for the rejected three (see Dated facts); Thoth costs 3.2-4.1 s per script against 5 ms ([SP] §2.2-§2.3).
- Verify: `git ls-files -z ':!:*.md' ':!:.agents' ':!:.claude' | xargs -0 -r grep -s -n -E 'equinix-labs/otel-cli|krzko/opentelemetry-shell|serkan-ozal/(otel-bash|otel-cli)'` prints nothing (research notes that name the tools to reject them are out of scope).

**TEL-SH-09 (SHOULD).** Run an emitter's continuity test on dash, BusyBox ash and bash and record the three results with versions (SH-CORE-03, SH-DIAL-04).
- Why: the BusyBox `date` trap and the `set -e` defect showed on specific shells only ([SP] §2.12).
- Verify: after `run-all.sh`, `grep -c -E '^steps .* 22 PASS' out/matrix.txt` is 3 and each `edge` row reads `9 PASS`; the receipt names each shell's version (`dash`/`bash --version`/`busybox` banner).

### PowerShell (`TEL-PSH`)

**TEL-PSH-01 (MUST).** Validate id and traceparent text with `-cmatch`/`-cnotmatch` (or `[regex]` without `IgnoreCase`); never `-match`, `-imatch` or `-notmatch` for the lowercase grammar. This case-sensitive rule covers id grammar only; the `OTEL_SDK_DISABLED` comparison stays case-insensitive (see the kill-switch note above).
- Why: `-match` accepted an uppercase 32-hex id; .NET `Activity` then rejected that parent and started a new trace ([SP] §2.10-§2.11).
- Verify: `git ls-files -z '*.ps1' '*.psm1' | xargs -0 -r grep -s -n -i -E '(^|[[:space:]])-(i|not|inot)?match[[:space:]].*0-9a-f'` prints nothing (catches single- and double-quoted patterns and `[0-9A-Fa-f]`; `-cmatch` does not hit; verified on a fixture).

**TEL-PSH-02 (MUST).** Every export call is `Invoke-RestMethod` (or `Invoke-WebRequest`) with a finite `-TimeoutSec`, a `[byte[]]` UTF-8 body, inside try/catch that writes one line to `[Console]::Error` and returns; the emitter is a no-op when `OTEL_SDK_DISABLED` is case-insensitive `true` (`-eq 'true'`, never `-ceq`) or no endpoint is set.
- Why: on 7.4+ `-TimeoutSec` aliases `-ConnectionTimeoutSeconds`, default 0 = indefinite; `-TimeoutSec 2` bounded a stalled collector at 2010 ms; `OtelCollector` blocked past 15 s; the scratch emitter lacks the kill switch ([SP] §2.10; [F] scratch grep).
- Verify, per emitter file `<f>` (files that post to `v1/traces`; installer scripts are out of scope): `sed -e ':a' -e '/`$/N;s/`\n//;ta' <f> | grep -E 'Invoke-(RestMethod|WebRequest)' | grep -v -E '^[[:space:]]*#' | grep -v -E -- '-TimeoutSec +([1-5]([^0-9]|$)|\$[A-Za-z_]+)'` prints nothing (joins backtick continuations; verified: `otel-span.ps1` clean, fixture `-TimeoutSec 0` hit); `grep -c OTEL_SDK_DISABLED <f>` is above 0 (0 today in `otel-span.ps1`); runtime: with `OTEL_SDK_DISABLED=TRUE` a local listener receives 0 requests.

**TEL-PSH-03 (SHOULD).** Generate ids with `[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)` rendered as lowercase hex; never `Get-Random`, and never cut a span id from `[guid]::NewGuid()`. Such a root counts as random under `TEL-CI-03` and `TEL-SH-06` (flags `03`).
- Why: a GUID fixes the version nibble, leaving 60 random bits in a 16-hex cut; `Create()` avoids the .NET Core-only static `GetBytes` (5.1 UNVERIFIED) ([SP] §2.5).
- Verify: `git ls-files -z '*.ps1' '*.psm1' | xargs -0 -r grep -s -n -E 'Get-Random|NewGuid\(\)' | grep -E '^[^:]*:[0-9]+:.*(trace|span)'` prints nothing (matches line text, not the file name; verified on a fixture named `otel-span.ps1`).

**TEL-PSH-04 (SHOULD).** When a script uses a .NET `ActivityListener`, dispose it before any in-process HTTP export.
- Why: `HttpClient` is itself an `ActivitySource` and re-entered the scriptblock: every export failed with `TypeInitializationException` until `Dispose()` (measured on pwsh 7.5.0) ([SP] §2.10).
- Verify (gate): the pwsh 7.5 export test with a listener ([SP] §2.10). Lint, listener files only: `git ls-files '*.ps1' '*.psm1' | while IFS= read -r f; do grep -q AddActivityListener "$f" && awk '/\.Dispose\(\)/ && !d {d=NR} /Invoke-(RestMethod|WebRequest)/ && !i {i=NR} END {if (i && (!d || d > i)) print FILENAME}' "$f"; done` prints nothing.

**TEL-PSH-05 (SHOULD).** Do not use `potel` or `OtelCollector` for step context, and do not propose the .NET auto-instrumentation module for pwsh or for tracing script statements.
- Why: neither module reads `TRACEPARENT`; `potel` needs pwsh 7.4+; `OtelCollector` throws on a down collector and has no timeout; .NET auto-instrumentation supports Windows PowerShell 5.1 only and instruments .NET apps ([SP] §2.10).
- Verify: `git ls-files -z '*.ps1' '*.psd1' '*.yml' | xargs -0 -r grep -s -n -E 'Import-Module +(potel|OtelCollector)|Register-OpenTelemetryForCurrentSession'` prints nothing, or each hit links a recorded decision.

**TEL-PSH-06 (SHOULD).** A PowerShell telemetry receipt names the versions run (`pwsh` 7.x, `powershell.exe` 5.1.x) and never claims 5.1 coverage from a pwsh run; new code targets pwsh 7.6 LTS or 5.1.
- Why: 7.4 and 7.5 left support on 2026-11-10; 5.1 differs in body encoding, `>>` encoding and DiagnosticSource availability; the reference run covered 7.4.2 and 7.5.0 only ([SP] §2.10, §2.11).
- Verify: `grep -s -E 'pwsh +7\.[0-9]+\.[0-9]+|powershell\.exe +5\.1\.[0-9]+' <receipt>` hits; a receipt whose text claims 5.1 coverage must hit `powershell\.exe +5\.1\.[0-9]+`.

`GITHUB_ENV` writes from 5.1 follow PS-ENC-10 unchanged; no `TEL-PSH` row restates it.

### Dated facts

| Fact | Value | URL | Source date |
|---|---|---|---|
| Rust `opentelemetry` family latest | 0.33.1 | https://crates.io/api/v1/crates/opentelemetry | 2026-10-09 |
| `tracing-opentelemetry` pairing | 0.34.0 requires `opentelemetry ^0.33.0` | https://crates.io/api/v1/crates/tracing-opentelemetry/0.34.0/dependencies | 2026-09-23 |
| Rust signal stability | Logs, Metrics Stable; Traces Beta | https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/README.md | 2026-12-04 (read) |
| Rust OTLP retry default | on since 0.33.0 (3 retries, 429/502/503/504) | https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-otlp/CHANGELOG.md | 2026-09-18 |
| Rust shutdown `Ok` after failed export | true in 0.33.1; fixed in unreleased vNext (#3793) | https://github.com/open-telemetry/opentelemetry-rust/issues/3793 | 2026-10-22 |
| Rust env carrier | none; PR 3574 open | https://github.com/open-telemetry/opentelemetry-rust/pull/3574 | 2026-11-24 |
| Python SDK latest | 1.45.3 / 0.66b3 | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md | 2026-12-01 |
| Python logs status | Development | https://opentelemetry.io/docs/languages/python/ | 2026-12-04 (read) |
| Python OTLP timeout unit | seconds (`float(raw)`), default 10 | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/v1.45.3/exporter/opentelemetry-exporter-otlp-proto-http/src/opentelemetry/exporter/otlp/proto/http/_common/__init__.py | 2026-12-01 |
| Python configurator default for `otlp` | `otlp_proto_grpc` when no protocol variable | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/v1.45.3/opentelemetry-sdk/src/opentelemetry/sdk/_configuration/__init__.py | 2026-12-01 |
| Python distro protocol default | `setdefault(OTEL_EXPORTER_OTLP_PROTOCOL, "grpc")` | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python-contrib/main/opentelemetry-distro/src/opentelemetry/distro/__init__.py | 2026-12-04 (read) |
| Python `OTEL_BSP_EXPORT_TIMEOUT` | not enforced; issue 4555 open | https://github.com/open-telemetry/opentelemetry-python/issues/4555 | 2026-10-11 |
| Python env carrier | `opentelemetry.propagators._envcarrier` (private) | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-api/src/opentelemetry/propagators/_envcarrier.py | 2026-12-01 |
| JS stable line | stable 3.1.2, Node >=22.15.0, 3.1.0 peer floor `api` 1.10.0 | https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/CHANGELOG.md | 2026-12-02 |
| JS experimental line | `sdk-node` 0.302.0 | https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/CHANGELOG.md (`## 0.302.0`); `npm view @opentelemetry/sdk-node version` | 2026-12-04 (run) |
| JS `api` latest | 1.10.0 | https://registry.npmjs.org/@opentelemetry/api; `npm view @opentelemetry/api version` | 2026-12-04 (run) |
| JS Logs API in stable API package | `@opentelemetry/api` 1.10.0 (#4862), published 2026-10-20T18:23Z | https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/api/CHANGELOG.md (content, undated); `npm view @opentelemetry/api time` (date) | 2026-10-20 |
| JS `sdk-logs` stable | 3.0.0 (#7143); 3.1.2 peers `@opentelemetry/api >=1.10.0 <1.11.0` | https://registry.npmjs.org/@opentelemetry/sdk-logs; `npm view @opentelemetry/sdk-logs@3.1.2 peerDependencies` | 2026-12-04 (run) |
| opentelemetry.io status rows | JS Logs Development, Python Logs Development, Rust Traces Beta | https://opentelemetry.io/status/ (data: `data/instrumentation.yaml`) | file last changed 2026-11-30 |
| JS env carrier | `@opentelemetry/propagator-env-carrier` 0.302.0, experimental | https://registry.npmjs.org/@opentelemetry/propagator-env-carrier | 2026-12-02 |
| Deno OTel | 2.9.6, built-in, "in development" | https://docs.deno.com/runtime/fundamentals/open_telemetry/ | 2026-12-04 (read) |
| otel-cli live line | `tobert/otel-cli` v0.6.1 | https://github.com/tobert/otel-cli/blob/main/CHANGELOG.md | 2026-11-09 |
| `equinix-labs/otel-cli` last release | v0.4.5, 2024-04-01 (tobert's CHANGELOG dates its own 0.4.5 as 2024-01-01; not this source) | https://github.com/equinix-labs/otel-cli/releases (`gh api repos/equinix-labs/otel-cli/releases`) | 2024-04-01 |
| `krzko/opentelemetry-shell` | last release v0.0.9 2022-10-13; last push 2023-11-11 | https://github.com/krzko/opentelemetry-shell/releases (`gh api repos/krzko/opentelemetry-shell`) | 2026-12-04 (run) |
| `serkan-ozal/otel-bash` | last release v0.0.2 and last push 2023-09-19 | https://github.com/serkan-ozal/otel-bash/releases | 2026-12-04 (run) |
| otel-cli defaults | no default endpoint (non-recording when unset), protocol gRPC, timeout `1s`; Go duration, bare integer = seconds | https://raw.githubusercontent.com/tobert/otel-cli/main/otelcli/config.go (`DefaultConfig`); https://github.com/tobert/otel-cli/blob/main/README.md | 2026-12-04 (read) |
| `OTEL_SDK_DISABLED` boolean | case-insensitive `true` only | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md | 2026-12-04 (read) |
| Thoth | v5.68.0; 3.2-4.1 s per script measured | https://github.com/plengauer/Thoth | 2026-12-03 |
| `potel` / `OtelCollector` | 0.3.2.12629 (pwsh >=7.4) / 1.0.0 (claims 5.1) | https://www.powershellgallery.com/packages/potel | 2024-12-24 / 2026-02-19 |
| PowerShell lifecycle | 7.6 LTS to 2028-11-14; 7.4 and 7.5 ended 2026-11-10 | https://learn.microsoft.com/en-us/powershell/scripting/install/powershell-support-lifecycle | 2026-09-09 |
| W3C Trace Context Level 2 | Candidate Recommendation Draft; random flag `0x02` | https://www.w3.org/TR/trace-context-2/ | 2024-03-28 |

## Applied to the fleet

The fleet is read-only; every row is a finding for the owner. The fleet's product
telemetry is Rust only, logs only, single export ([fleet] §2, §4); there is no
Python, JS, shell or PowerShell OTel SDK use outside two `opentelemetry-proto`
test dependencies ([fleet] headline).

| Rule | Status | Evidence |
|---|---|---|
| TEL-RS-01 pins | satisfied (ocx, grim) | ocx `Cargo.toml:325-331` `=0.33.1`, default-features off, 609-line pin test ([fleet] §1, N1); grim `Cargo.toml:132-135`, test `opentelemetry_dependencies_stay_pinned_and_featureless` (`telemetry.rs:665-704`) ([R] §9) |
| TEL-RS-04 retry off, bounded | satisfied (ocx, grim) | ocx `export.rs:170-181` (`RetryPolicy::disabled()`, `with_timeout`), outer `tokio::time::timeout` at `:118-130`, 500 ms; grim `export.rs:55-67`, `telemetry.rs:369`, 500 ms ([R] §9) |
| TEL-RS-03 exit call | not applicable as written; equivalent satisfied | neither binary builds a processor; the single awaited export runs after the command result ([fleet] §5). Ctrl-C loses the record in both, documented in grim `telemetry.md:138-140`, accepted as soft telemetry |
| TEL-RS-10 endpoint path | satisfied (grim) | grim appends `/v1/logs` itself (`config.rs:135-146`) ([R] §9) |
| TEL-RS-11 OBS-12 gate | ocx and grim satisfied on ADR and pin test; black-hole exit test not audited; catalog **conflicts** | ocx manifests cite `adr_otel_telemetry.md`; grim `Cargo.toml:127-131` cites `adr_otel_usage_telemetry.md` "for the exemption conditions this block is pinned to" (read 2026-12-04); catalog OBS-12 (`docs-and-tracing.md:133`) still bans what both ship ([cat] §1B) |
| TEL-RS-06 spawn propagation | new commitment | 3 spans fleet-wide, all UI devices ([fleet] §4); spawn sites not audited |
| TEL-RS-02, -07, -08 | new commitment | 0 `tracing-opentelemetry`, 0 bridges, 0 `TRACEPARENT` reads ([fleet] headline); `-08` applies only if the owner opens the pipeline-tracing mode of [correlation](telemetry-correlation.md) open question 1(b) |
| TEL-PY-09 stdlib emitter | **violated** (`ocx/scripts/bep_to_otlp.py`) | 30 s timeout (`:787`); ignores `OTEL_SDK_DISABLED`, `_PROTOCOL`, `_TIMEOUT`, `_COMPRESSION`; no-redirect opener present (satisfies that clause) ([PJ] §10, [fleet] N4). Its trace id breach is already `TEL-CI-02` |
| TEL-PY-05 carrier | half satisfied | `ocx-mirror-sdk/src/ocx_mirror_sdk/sbom/syft.py:99` passes a copy (`{**os.environ, ...}`), the right place to inject; no injection exists ([PJ] §13) |
| TEL-PY-01..04, -06..08 | not applicable | no Python OTel SDK in the fleet |
| TEL-TS-* | not applicable; new commitment for indexer and catalog if they adopt | 0 `@opentelemetry/*` in any `package.json` ([fleet] §1) |
| VS Code extension (dive V1-V3) | **violated**, routed to `TEL-DESK` (wave 2) | `grimoire-rs/vscode/src/grim.ts:914` forwards `GRIM_TELEMETRY` with no `isTelemetryEnabled` check; 0 hits for the telemetry API ([fleet] §1, §5) |
| TEL-SH-01 soft, bounded | satisfied in spirit (ocx test-telemetry action) | `warn()` exits 0, `continue-on-error: true`, `timeout-minutes: 5`; fork PRs a quiet no-op (`test-telemetry/action.yml:21-64`, [SP] §2.8, [fleet] pattern 9) |
| TEL-SH-02 credential per step | satisfied (ocx action); conventions template **violated under `TEL-CORR-06`** (not double-counted) | ocx `test-telemetry/action.yml:21-64` (input, exported inside the step); `conventions/.github/actions/setup/action.yml:151-152` writes headers to `$GITHUB_ENV` |
| TEL-SH-03..07 | new commitment | no shell span emitter in the fleet |
| TEL-PSH-* | not applicable | `www-setup/src/install.ps1` has no telemetry ([SP] fleet files) |
| Scratch emitters (to ship in `telemetry-correlate`) | **violated** TEL-SH-01 and TEL-PSH-02 kill-switch clause | `otel-span.sh` and `otel-span.ps1` read no `OTEL_SDK_DISABLED` ([F] grep); also no ignore switch for `TEL-CORR-09` |

Catalog rows: OBS-12 is revised to `TEL-RS-11`. OBS-19 is extended by `TEL-RS-06`
(`spawn_blocking`, `thread::spawn`). OBS-17 and OBS-23 follow `TEL-CORR-02`, as
[correlation](telemetry-correlation.md) decided. OBS-20 keeps its constants
module; `opentelemetry-semantic-conventions` constants are allowed only under
`TEL-RS-01` pinning (renamed across 0.32.0-0.33.1) ([R] §10). TS-OBS-02 stands
and gains one sentence routing to `TEL-TS-04`/`-07`. PY-OBS-01 is the library
half of `TEL-PY-07`. PS-ENC-10 and SH-SEC-02 stay the sources of `TEL-PSH` and
`TEL-SH-02`.

## AI-agent failure modes

Ranked by how often they bite, from the three dives' agent tables and the
measured traps.

1. **Training-era API shapes that still compile or install.** Rust `new_pipeline().tracing().install_batch(runtime::Tokio)`, `global::shutdown_tracer_provider()`, `TracerProvider`/`LoggerProvider` type names; JS `@opentelemetry/sdk-trace-base`/`sdk-trace-node`, `new NodeSDK()` with `OTEL_CONFIG_FILE`, `new SimpleSpanProcessor(exporter)` (3.x wants `{ exporter }`, [EC] agent table); Python `opentelemetry.sdk._logs.LoggingHandler`; `@opentelemetry/api-logs`; caret pins and `tracing-opentelemetry` at the same minor as `opentelemetry`. Mechanism: the model "fixes" a compile error by downgrading. Check: `TEL-RS-01`/`-02`, `TEL-TS-01`/`-07`, `TEL-PY-07` greps plus `cargo tree -d` and `npm ls @opentelemetry/api`.
2. **Assuming the runtime flushes on exit.** `Drop`, `process::exit`, `process.on('exit', () => sdk.shutdown())`, `beforeExit` with `process.exit`, a `multiprocessing` child without `force_flush`, `force_flush(); shutdown()` as "belt and braces" (5 s plus 5 s offline). Mechanism: every one runs clean on the happy path and loses data only on exit. Check: the black-hole exit test and the per-ending delivery test (`TEL-RS-03`, `TEL-TS-02`, `TEL-PY-02`).
3. **Unit and default drift across languages.** `OTEL_EXPORTER_OTLP_TIMEOUT=10000` for "10 s" in Python or otel-cli (10,000 s); expecting `OTEL_BSP_EXPORT_TIMEOUT` to bound Python; assuming HTTP 4318 in a distro-configured Python process (gRPC 4317); expecting `with_endpoint` to append `/v1/traces`; omitting `RetryPolicy::disabled()` because pre-0.33 Rust had no retry. Mechanism: one fact true in one SDK is applied to all. Check: `TEL-PY-03`/`-04`, `TEL-RS-04`/`-10` greps and the matrix above.
4. **Expecting auto-pickup of `TRACEPARENT`.** True for no wave-1 SDK, and for `potel`/`OtelCollector`. Check: a `TRACEPARENT` parent-id test per language (`TEL-RS-08`, `TEL-PY-05`, `TEL-TS-06`; continuity owned by `TEL-CORR-12`).
5. **Lost context at concurrency boundaries.** `tokio::spawn`, `spawn_blocking`, `thread::spawn` without instrumentation; a JS context manager assumed under Bun (UNVERIFIED). Check: `TEL-RS-06` grep and in-memory exporter test.
6. **Portability traps in shell and PowerShell.** `date +%s%N` on BusyBox, `$RANDOM` or `uuidgen` ids, `[[ =~ ]]` or `local` in `#!/bin/sh`, unguarded `x=$(cmd)` under `set -e`, `-match` for lowercase hex, `Invoke-RestMethod` without `-TimeoutSec`, `-03`/`-01` hardcoded on a root, a long span emitted as start and end events. Mechanism: GNU bash and pwsh 7 hide the failure. Check: `TEL-SH-03`/`-04`/`-05`/`-09`, `TEL-PSH-01`/`-02`, run on dash and BusyBox.
7. **Telemetry that leaks or pollutes.** `curl -H "Authorization: $TOKEN"` (argv), an unfiltered tracing bridge exporting the HTTP stack's own events, SDK INFO diagnostics on a CLI's stdout, an uncaught `shutdown()` rejection changing the exit code. Check: `TEL-SH-02` argv scan, `TEL-RS-07`, `TEL-TS-03` stdout test, `TEL-TS-02`.
8. **Recommending stale or abandoned tools from training data.** `equinix-labs/otel-cli`, `krzko/opentelemetry-shell`, `serkan-ozal/otel-bash`, Thoth for short steps, .NET auto-instrumentation for pwsh. Check: `TEL-SH-08`, `TEL-PSH-05` greps.

## Open questions

### Needs an owner decision

1. **Adopt the OBS-12 revision** (`TEL-RS-11`: gate, not ban). Both fleet CLIs already meet its ADR and pin-test clauses; the black-hole exit test is the one clause to confirm in each repo.
2. **`bep_to_otlp.py`:** bring it under `TEL-PY-09` (timeout at most 5 s, honour `OTEL_SDK_DISABLED`, protocol and timeout variables), or replace it with the SDK plus `opentelemetry-exporter-otlp-json-http` 0.66b3 (Beta). Its trace-id change is already required by `TEL-CI-02`.
3. **Ship the shell and PowerShell emitters as vendored libraries in `telemetry-correlate`**, after adding the `OTEL_SDK_DISABLED` no-op, a `TEL-CORR-09` ignore switch and non-`OTEL_` names for internal variables (`OTEL_TRACE`, `OTEL_SPAN_ID` and others share the reserved prefix), or recommend pinned `otel-cli` as the default and keep the library as the no-install fallback.

4. **Commit positive-control fixtures.** Each check needs a violating and a compliant fixture (preamble). Decide where they live (proposed: `telemetry-languages/scratch/fixtures/`, one pair per rule ID) and whether a runner asserts hit and miss. The review's fixtures sit in an ephemeral session scratchpad.
5. **Create `.agents/telemetry-allow.txt` per repo** (used by `TEL-TS-05`, `-08`), or drop those two checks to review lists.

### Deserves another research round

- **Positive controls, still unbuilt:** RS-04, -05, -06, -07, -09, -10, -11, PY-01, -03..-08, TS-01, -03, -05, -07, -08, SH-01 (static), -04, -07, -08, PSH-02, -04, -05, -06.

- **lang-shell-powershell, Windows (run locally, no CI needed):** Windows PowerShell 5.1 and pwsh 7.6 LTS through `cmd.exe` on this machine's Windows host: `Invoke-RestMethod` body encoding, `RandomNumberGenerator.Create()`, `-cmatch`, TLS defaults, `GITHUB_ENV` bytes, Ctrl-C behaviour of the Rust smoke binaries.
- **lang-shell-powershell, BSD userland:** macOS bash 3.2 with BSD `od`/`date`, and Git Bash, for `TEL-SH-03`/`-04`.
- **lang-rust, metrics and services:** `SdkMeterProvider::shutdown_with_timeout` final collect in a short process; `tracing-opentelemetry` with `default-features = false` (UNVERIFIED); SIGTERM shutdown from `spawn_blocking`; re-test `TEL-RS-03` once the #3793 fix is released.
- **lang-python-js, otel-cli and Python timeout:** probe `otel-cli` with `OTEL_EXPORTER_OTLP_TIMEOUT=500` (source says 500 s); watch each Python minor for a fix of the seconds deviation and issue 4555.
- **lang-python-js, Bun:** context manager and `sdk-node` support (no primary source fetched).
- **env-config-contract, Deno:** `OTEL_SDK_DISABLED` and the timeout unit under `OTEL_DENO=true`.

## Sub-artifacts

- [telemetry-languages/lang-rust.md](telemetry-languages/lang-rust.md): crate set and pairing, OTLP features and defaults, bounded CLI init, measured exit latency, exit-mode table, env carrier, loss points, OBS-12/17/19/20/22/23 decisions.
- [telemetry-languages/lang-python-js.md](telemetry-languages/lang-python-js.md): Python and JS packages, short-lived init and shutdown, fork tests, timeout units, transport and proxy, logs, Deno, env carriers, the stdlib JSON emitter, VS Code API (routed to `TEL-DESK`).
- [telemetry-languages/lang-shell-powershell.md](telemetry-languages/lang-shell-powershell.md): otel-cli staleness, shell tool survey, raw curl emitter, portable ids and timestamps, `TRACEPARENT` parsing, long spans, GitHub Actions recipe, PowerShell survey and recipe.
- [telemetry-languages/scratch/lang-rust/](telemetry-languages/scratch/lang-rust/): smoke crate, `run-matrix.sh`, captured outputs.
- [telemetry-languages/scratch/lang-python-js/](telemetry-languages/scratch/lang-python-js/): emitters, fork, timeout and proxy probes, local collector.
- [telemetry-languages/scratch/lang-shell-powershell/](telemetry-languages/scratch/lang-shell-powershell/): `otel-span.sh`, `otel-span.ps1`, edge, id, latency and argv-leak tests.

## Key sources

1. https://crates.io/api/v1/crates/tracing-opentelemetry/0.34.0/dependencies (Rust pairing)
2. https://raw.githubusercontent.com/open-telemetry/opentelemetry-rust/main/opentelemetry-otlp/CHANGELOG.md (retry default, Logs/Metrics Stable)
3. https://github.com/open-telemetry/opentelemetry-rust/issues/3793 (shutdown `Ok` after failed export)
4. https://github.com/open-telemetry/opentelemetry-rust/pull/3574 (Rust env carrier, open)
5. https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/v1.45.3/opentelemetry-sdk/src/opentelemetry/sdk/_configuration/__init__.py (configurator gRPC default)
6. https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/v1.45.3/exporter/opentelemetry-exporter-otlp-proto-http/src/opentelemetry/exporter/otlp/proto/http/_common/__init__.py (4318, seconds)
7. https://github.com/open-telemetry/opentelemetry-python/issues/4555 (export timeouts not enforced)
8. https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/api/CHANGELOG.md (Logs API in `@opentelemetry/api` 1.10.0)
9. https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/CHANGELOG.md (3.0.0 removals, `sdk-logs` stable)
10. https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/packages/opentelemetry-sdk-node/README.md (`startNodeSdk`, `OTEL_LOG_LEVEL`)
11. https://opentelemetry.io/status/ (status rows, lagging for JS logs)
12. https://raw.githubusercontent.com/tobert/otel-cli/main/otelcli/config.go (otel-cli env and timeout parsing)
13. https://github.com/tobert/otel-cli/blob/main/CHANGELOG.md (live otel-cli line, env-carrier propagator)
14. https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/invoke-restmethod?view=powershell-7.5 (`-TimeoutSec` semantics)
15. https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md (carrier normalisation and process-spawning flow)

## Review log (2026-12-04)

Adversarial review of the ruleset; each finding re-checked (re-fetched, re-run on ocx, or tested on fixtures) before acting. No rule was dropped or renumbered; no severity changed.

| Rule | Finding | Action |
|---|---|---|
| Matrix sh/Bash row, Verdict 3 | otel-cli has no default endpoint and defaults to gRPC; `http/protobuf` is only a README example | Fixed: re-fetched `config.go` (`Endpoint: ""`, `Protocol: ""`, `Timeout: "1s"`) and README table header "example value"; cell and Verdict 3 rewritten, default `1s` added |
| TEL-SH-01, TEL-PSH-02, TEL-PY-09, matrix | Kill switch lacked the case-insensitive rule | Fixed: spec re-read; preamble kill-switch note, "case-insensitive `true`" in all three rules, `OTEL_SDK_DISABLED=TRUE` runtime checks, TEL-PSH-01 scoped to id grammar, matrix cells reworded |
| Dated facts otel-cli, TEL-SH-08 | equinix date cited to the wrong page; krzko and serkan-ozal dates unsourced | Fixed: row split, release URLs added. Partly rejected: `gh api` shows krzko's last release v0.0.9 is 2022-10-13 as stated (2023-11-11 is last push, now also given) |
| Dated facts JS versions | 0.302.0 and api 1.10.0 not on the cited page | Fixed: experimental CHANGELOG (`## 0.302.0`) and `npm view` results cited; row split |
| Dated facts JS Logs, TEL-TS-07, Verdict 5 | 2026-10-20 date and peer range unverified | Fixed: `npm view @opentelemetry/api time` gives 1.10.0 at 2026-10-20T18:23Z; `npm view @opentelemetry/sdk-logs@3.1.2 peerDependencies` gives `>=1.10.0 <1.11.0`; both cited |
| TEL-SH-01/-03/-04, TEL-PSH-01/-03 | Generic shell, crypto and PowerShell content dilutes the rules | Fixed, partly: `set -eu` guard folded into one clause, CSPRNG and `-match` Why lines cut; the W3C grammar check in SH-03 kept because it is what catches a missing tool |
| TEL-SH-06 vs TEL-CI-03, TEL-CORR-01 | `/dev/urandom`-minted ids vs "SDK-random" unstated; hard-coded tracecontext | Fixed: CSPRNG ids count as random under TEL-CI-03 (SH-06, PSH-03); tracecontext-only exception to TEL-CORR-01 stated in the preamble |
| Global, gitlinks | `grep` errors on submodule gitlinks; xargs exit 123 | Fixed: `-s` on every grep (verified on ocx: stderr clean, rc 123); preamble states pass = empty stdout |
| Global, dead checks | 0 hits fleet-wide proves nothing | Fixed in principle: positive-control requirement in the preamble; fixture commit is owner decision 4; unbuilt controls listed under another round |
| TEL-RS-01 | Features clause fails on `.workspace = true`; table form missed | Fixed: three commands, workspace lines exempt; verified ocx clean, fixture table hit |
| TEL-RS-02 | Off-dialect, blind to `_sdk`/`-otlp`, no `--locked --offline` | Fixed: widened pattern with `--locked --offline --workspace` (ran clean on ocx); lockfile proxy uses `uniq -d` over all `opentelemetry*` names instead of the proposed count of one name |
| TEL-RS-03 | "Each preceded by shutdown" not checkable | Fixed: black-hole test is the gate; `-B6` count lint scoped to non-test files that use `opentelemetry_sdk` |
| TEL-RS-04 (in the dead-checks group) | "hits only cfg(test)" manual | Fixed: tests excluded by pathspec; `RetryPolicy::disabled` file-level check added |
| TEL-RS-05 | Grep hits comments; second half prose | Fixed: anchored pattern (ocx: `Cargo.toml:60` only), `set_hook` + `shutdown_with_timeout` file check |
| TEL-RS-06 | 232 ocx hits, unverifiable | Fixed: scoped to crates with `tracing-opentelemetry`; lint marked approximate; in-memory test is the gate |
| TEL-RS-07 | `-A3` window misleads | Fixed: file-level check for the target list in the bridge's file |
| TEL-RS-10 | Pattern hits `section_with_endpoint` | Fixed: `\.with_endpoint\(` (ocx: `export.rs:173` only) |
| TEL-RS-11 | `-B2` count is context lines | Fixed differently: the proposed "equal counts" is rejected (fails on compliant ocx root, 4 lines vs 6 `adr_` comments); awk check of the nearest preceding comment, verified ocx clean and fixture hit |
| TEL-PY-01 | GNU `\b`; uv.lock version on next line | Fixed: `([^0-9.]|$)` and an `-A1` uv.lock stage; equality check via `sort -u` |
| TEL-PY-02 | Second-stage xargs without `-0`; `os._exit` hits non-OTel files | Fixed: while-read loops, OTel files only |
| TEL-PY-03 | Repo-wide scan hits Rust, docs, goldens | Fixed: pathspec scoped to env-setting file types, research dirs and tests excluded, unit-comment filter |
| TEL-PY-04, -06 | Second clause has no command; fork hits non-OTel files | Fixed: `-A3 -B3` count; fork check limited to OTel files |
| TEL-PY-09 | Timeout regex wrong both ways, repo-wide noise, `timeout=0` passes | Fixed: per-file must-hit and must-not-hit pair; negative set extended to `0` and `1_000` (verified on fixture) |
| TEL-TS-02 | No `-0`; matches child `.on('exit')` | Fixed: `process.on` only, `-A5` shutdown check, `-B4` count, exit-code test as gate |
| TEL-TS-03 | `grep OTEL_` cannot detect other diagnostics | Fixed: `cmp` against an `OTEL_SDK_DISABLED=true` run, or `test ! -s` |
| TEL-TS-04 | Misses side-effect and multi-line imports | Fixed: reviewer pattern, re-verified on fixture (lines 1, 2, 5) |
| TEL-TS-06 | Only `^`/`~` caught | Fixed: exact-semver complement filter |
| TEL-TS-05, -08 | Review-the-hits; TS-08 gitlink errors | Fixed: allowlist diff (owner decision 5); `-s`; docs excluded |
| TEL-SH-01 | Grep cannot see the split curl; kill switch untested; all-yml noise | Fixed: file-level `--max-time` check over `v1/traces` files; three runtime tests, (2) fails today by design |
| TEL-SH-02 | Over-broad; misses continued header | Fixed: per-line header pattern (fixture lines 1, 3, 8 hit); non-OTLP hits routed to SH-SEC-02 |
| TEL-SH-03 | Second grep matches the file name | Fixed: match after `file:line:`; verified with `otel-span2.sh` fixture |
| TEL-SH-04 | `.yml` missed; length test manual | Fixed: `.yml`/`.yaml` added, `-A6` `${#` count |
| TEL-SH-05, -09 | No runnable command | Fixed, with corrected receipt format: proposed `^ok ` grep rejected (receipts print `PASS`/`FAIL` and `22 PASS` rows); checks now read `out/edge-*.txt` (9 PASS, 0 FAIL each) and `out/matrix.txt` |
| TEL-SH-06 | Misses unquoted and single-quoted flags | Fixed: reviewer pattern as review list; runtime `-03$` check as gate (re-run: passes today) |
| TEL-SH-07 | `.yaml` and composite actions missed; finisher manual | Fixed: `.github/*` pathspec, file-level `always()` check (also `${{ always() }}`) |
| TEL-SH-08 | Docs noise, gitlink errors | Fixed: `.md`, `.agents`, `.claude` excluded; `-s` |
| TEL-PSH-01 | Misses double quotes and `A-F` class | Fixed: reviewer pattern, re-verified on fixture |
| TEL-PSH-02 | Per-line check misses continuation; installer noise | Fixed: backtick-join `sed`, comment lines dropped (the proposed form hit two comments in `otel-span.ps1`), cap tightened to 1-5 s, emitter files only |
| TEL-PSH-03 | File-name contamination | Fixed: as SH-03, re-verified |
| TEL-PSH-04 | Manual ordering review over unrelated files | Fixed: listener files only, awk line-order check; pwsh 7.5 test as gate |
| TEL-PSH-06 | No command | Fixed: version-string grep on the receipt |
| TEL-PSH-05, PY-05, -07, -08, RS-09, TS-01, -07, SH-08 | Valid but dead fleet-wide | No change beyond `-s`; positive controls listed under another round |
