---
title: "Telemetry per language: Rust, Python, TypeScript/JavaScript, POSIX shell and Bash, PowerShell (wave 1); Go, C#/.NET, Java, Kotlin, Swift, C++ (wave 2)"
topic: telemetry-languages
model: claude-opus-5-5
date: 2026-12-04
revised: "2026-12-04 (wave 2, ID-stable: wave-1 IDs kept; TEL-RS-03 gains one clause, TEL-RS-05 amended; see Revision log. Second review pass: verification commands corrected, TEL-GO-05 lowered to CONSIDER; see Review log (2026-12-04))"
consolidates:
  - .agents/research/telemetry-languages/lang-rust.md
  - .agents/research/telemetry-languages/lang-python-js.md
  - .agents/research/telemetry-languages/lang-shell-powershell.md
  - .agents/research/telemetry-languages/lang-go-dotnet.md (wave 2; Spot-check corrections applied)
  - .agents/research/telemetry-languages/lang-jvm.md (wave 2; Spot-check corrections applied)
  - .agents/research/telemetry-languages/lang-swift-cpp.md (wave 2; Spot-check corrections applied)
  - .agents/research/telemetry-languages/scratch/lang-rust/ (out/matrix.txt, out/exit_modes.txt, out/async_loss.txt, src/lib.rs)
  - .agents/research/telemetry-languages/scratch/lang-python-js/ (out/timeout_bspshutdown.txt, emit.py, emit.mjs, emit_stdlib.py)
  - .agents/research/telemetry-languages/scratch/lang-shell-powershell/ (otel-span.sh, otel-span.ps1)
  - .agents/research/telemetry-languages/scratch/lang-go-dotnet/ (go-exit.counts, dn-exit.counts, go-env.counts, go-env.trace-ids, dn-env.trace-ids)
  - .agents/research/telemetry-languages/scratch/lang-jvm/ (flush.out, hook.out, carrier.out, ctx.out, kctx.out, bench.out)
  - .agents/research/telemetry-languages/scratch/lang-swift-cpp/ (out/cpp-run-final.txt, out/swift-run.txt, out/cpp-fork2.txt, out/cpp-dso.txt)
  - ~/.cache/research-lang/telemetry-tools/lang-swift-cpp/ (swift-otel tag 1.6.1 and opentelemetry-cpp tag v1.30.0 clones, read by this consolidation)
  - .agents/research/telemetry-runtime/env-config-contract.md (probe grid; conflicts 8 and 9)
  - .agents/research/telemetry-runtime/delivery-and-loss.md (Python export-timeout gap; .NET disk retry)
  - .agents/research/telemetry-audit/fleet-inventory.md
  - .agents/research/telemetry-audit/catalog-inventory.md
  - .agents/research/telemetry-correlation.md (TEL-CORR, TEL-CI: referenced, not restated)
  - .agents/research/telemetry-usage.md (TEL-USE, TEL-PRIV: referenced, not restated)
  - .agents/research/telemetry-runtime.md (TEL-RUN, TEL-CFG: referenced, not restated; TEL-RUN-06 wins over TEL-RS-05)
---

# Telemetry per language (waves 1 and 2)

Shorthands: [R] = [lang-rust](telemetry-languages/lang-rust.md), [PJ] =
[lang-python-js](telemetry-languages/lang-python-js.md), [SP] =
[lang-shell-powershell](telemetry-languages/lang-shell-powershell.md), [EC] =
[env-config-contract](telemetry-runtime/env-config-contract.md), [fleet] =
[fleet-inventory](telemetry-audit/fleet-inventory.md), [cat] =
[catalog-inventory](telemetry-audit/catalog-inventory.md), [GD] =
[lang-go-dotnet](telemetry-languages/lang-go-dotnet.md), [JVM] =
[lang-jvm](telemetry-languages/lang-jvm.md), [SC] =
[lang-swift-cpp](telemetry-languages/lang-swift-cpp.md), [RT] =
[runtime consolidation](telemetry-runtime.md), [loss] =
[delivery-and-loss](telemetry-runtime/delivery-and-loss.md), [F] = fetched or
read from source by this consolidation on 2026-12-04 (URLs or paths inline).
Wave-2 dives end in a Spot-check section; its corrections override the dive body
here. Scope: only what is language-specific
(packages, versions, the exact exit call, the exact extract and inject code,
language traps). Cross-language rules stay with their owners: carrier and
trust in `TEL-CORR`, CI identity in `TEL-CI` ([correlation](telemetry-correlation.md)),
consent and payload in `TEL-USE`/`TEL-PRIV` ([usage](telemetry-usage.md)), flush
budget, kill switch and env contract in `TEL-RUN`/`TEL-CFG` ([runtime](telemetry-runtime.md)).
Where a language row implements one of those, it names it.

## Verdict

1. **Every language here needs its own exit call; none delivers by default on every path.** Rust: `shutdown_with_timeout(d)` on each provider, never `force_flush` (hardcoded 5 s), never `Drop`. Python: `provider.shutdown()` in `finally`, `force_flush()` before any `os._exit`. Node: `await sdk.shutdown()` inside try/catch before `process.exit`. Shell and PowerShell: a synchronous, bounded POST per span. All measured ([R] §5-6, [PJ] §2, §6, [SP] §2.12).
2. **No SDK in wave 1 reads `TRACEPARENT` by itself** (Rust 0.33.1, Python 1.45.3, Node 0.302.0, Deno 2.9.6 all probed). Only the shell and PowerShell emitters and `otel-cli` 0.6.x do, by construction. Each language therefore ships the exact extract and inject snippet below (`TEL-RS-08`, `TEL-PY-05`, `TEL-TS-06`), as the language form of `TEL-CORR-01`, `-03` and `-13`.
3. **`OTEL_EXPORTER_OTLP_TIMEOUT` has no portable unit.** Rust, JS and the spec read milliseconds. Python reads seconds (`float(raw)`). `otel-cli` reads a Go duration, takes a bare integer as **seconds** and defaults to `1s` (newly found here, [F] [config.go](https://raw.githubusercontent.com/tobert/otel-cli/main/otelcli/config.go) `DefaultConfig`). Our shell emitters ignore the variable. Decision: never put it in an environment shared across languages; set the budget in code (`TEL-PY-03`, `TEL-RS-04`).
4. **Conflict 8 (Python default protocol) is settled from source: both dives were right, about different setup paths.** The exporter classes default to HTTP `http://localhost:4318` (proto-http) and gRPC `localhost:4317` (proto-grpc). The SDK configurator maps exporter name `otlp` with no protocol variable to `otlp_proto_grpc`. `opentelemetry-distro` `setdefault`s the protocol to `grpc`. So code that builds the exporter gets what it imported; every env- or zero-code-configured Python process gets gRPC 4317 unless `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` is set ([F] [configurator v1.45.3 L163-L168](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/v1.45.3/opentelemetry-sdk/src/opentelemetry/sdk/_configuration/__init__.py), [distro](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python-contrib/main/opentelemetry-distro/src/opentelemetry/distro/__init__.py)).
5. **Conflict 9 (JS logs) is settled: JS Logs API and SDK are Stable as of 2026-10-20; the status page lags.** `@opentelemetry/api` 1.10.0 (published 2026-10-20T18:23Z per `npm view @opentelemetry/api time`) "integrate[s] the Logs API into `@opentelemetry/api`" and exports `logs`; `@opentelemetry/sdk-logs` 3.0.0 "mark[s] `@opentelemetry/sdk-logs` as stable" and 3.1.2 peers only on `@opentelemetry/api >=1.10.0 <1.11.0` (`npm view @opentelemetry/sdk-logs@3.1.2 peerDependencies`, run 2026-12-04). The `@opentelemetry/api-logs` 0.223.0 package that [PJ] §7 cited is no longer in the 3.x dependency graph. The opentelemetry.io status row for JS still reads Development: its data file was last rewritten for JS on 2026-02-28 while the Rust row was updated 2026-10-10 and Go 2026-11-30 ([F] `data/instrumentation.yaml` commit history). [PJ]'s "treat JS logs as Development" is overruled; [EC] §9's direction is confirmed with a stronger reason. The OTLP log exporters stay on the experimental 0.302.x line, exactly like the trace exporters, so that is not a logs-specific caveat.
6. **Rust: OBS-12 is revised from a ban to a gate** ([R] §10). Measured happy-path cost of the SDK is 7-11 ms and 3.2-3.7 MB; the failure path is 7 s (batch) to 20 s (simple processor) against a black hole. The rule bans the unbounded pipeline, not the crates (`TEL-RS-11`). This matches the map's provisional fate.
7. **Rust pairing (conflict 11) is settled:** `tracing-opentelemetry` is one minor ahead (0.34.0 requires `opentelemetry ^0.33.0`), from crates.io dependency metadata ([R] §1).
8. **Python fork safety (conflict 10) is settled:** 1.45.3 re-creates batch processor and metric reader threads after fork and clears the child queue, but the `requests` socket and cumulative metric state are shared. The surviving rule is "initialise in the process that uses it" (`TEL-PY-06`).
9. **Shell default is a sourced POSIX-sh `curl` emitter; `otel-cli` is the alternative, Thoth is not for short steps** (conflict 17: `equinix-labs/otel-cli` has had no release since v0.4.5 of 2024-04-01, and its last substantive commit is from 2025-01; a 2025-04-21 commit moving the project to `tobert` was reverted the same day; `tobert/otel-cli` v0.6.1 of 2026-11-09 is the live line) ([SP] §2.1-§2.3). PowerShell uses one 5.1-syntax emitter; `potel` and `OtelCollector` ignore `TRACEPARENT` ([SP] §2.10).
10. **Both scratch emitters (sh, ps1) must gain an `OTEL_SDK_DISABLED` check before they ship**: they read only endpoint, headers and resource variables (scratch grep, [F]). The Python stdlib emitter already honours it ([PJ] §10). This is a gap against `TEL-USE-06` and the coming `TEL-CFG` kill switch, fixed in `TEL-SH-01` and `TEL-PSH-02`.
11. **The VS Code extension rules from [PJ] §11 are handed to `TEL-DESK` (wave 2)**, as [usage](telemetry-usage.md) already routed them. No `TEL-TS` row restates them.

Wave 2 (Go, C#/.NET, Java, Kotlin, Swift, C++):

12. **Wave 2 binds adopters, not today's fleet.** No code in these six languages exists in the 20 repos ([fleet] headline; map scout conflict 22). Every `TEL-GO/CS/JAVA/KT/SW/CPP` row is a new commitment; the wave's fleet effects are catalog rows (CS-OBS-29, the GO-OBS gap note) and the TEL-RS-05 amendment.
13. **No SDK reads `TRACEPARENT` by itself in any of the eleven probed runtimes**: wave 1 plus Go 1.48.0, .NET 1.21.0 on the .NET 10 runtime, the Java SDK 1.68.0 and javaagent 2.34.0, swift-otel 1.6.1 and opentelemetry-cpp 1.30.0 (all P). Carriers: Go `envcar` 0.72.0 (0.x), .NET `EnvironmentVariableCarrier` (stable `OpenTelemetry.Api`), Java `opentelemetry-api-incubator` 1.68.0-alpha, C++ header-only `EnvironmentCarrier`, Swift none (a dictionary carrier through `InstrumentationSystem.instrument`). Each family ships its snippet (`TEL-GO-03`, `TEL-CS-05`, `TEL-JAVA-04`, `TEL-SW-06`, `TEL-CPP-05`).
14. **Exit: no language delivers by default on every path; Java's autoconfigure hook and C++ static destruction are backstops, not the plan.** Measured zero-delivery endings: Go `os.Exit`/`log.Fatal` after a deferred shutdown, .NET `Environment.Exit` or a return without `Dispose`, Java `Runtime.halt` and `disableShutdownHook()` without a close, Swift `exit(0)` or task cancellation, C++ `std::_Exit` ([GD] §4, [JVM] §3, [SC] §4). The delivering call per language is in the matrix; each runs inside `TEL-RUN-01`'s outer deadline.
15. **Verdict 3 stands for wave 2.** Go, .NET, Java, swift-otel and C++ 1.27+ read `OTEL_EXPORTER_OTLP_TIMEOUT` as milliseconds (all P), but swift-otel rejects a suffix and silently uses 10 s, C++ up to 1.26.0 reads seconds, and Python and otel-cli read seconds. [GD]'s "safe to share between Go and .NET" holds only for a block that never reaches another language, so the decision stays: never in a shared environment.
16. **`OTEL_SDK_DISABLED` table completed; the runtime group's "Swift ignores it" is narrowed.** Honoured: .NET (P), Java SDK and agent (`true`/`TRUE` only; `1`, `yes` export, P), swift-otel (P), C++ only through the SDK-level setter (P; the API setter bypasses it). Ignored: Go (P) and `opentelemetry-swift` 3.0.0 (0 code hits). [RT] Verdict 7 and its Dated-facts row describe `opentelemetry-swift`, not swift-otel. `TEL-CFG-04` in [RT] still names "Swift" as ignoring the switch and says only Python and JS honoured `true`; until the owner amends it (owner question 9), this matrix wins for swift-otel, .NET, Java and C++. The CFG-04 ban on writing `1`, `yes` or `on` stands (Java exports on both). New hazard found here: swift-otel parses `false` and the empty string as "enable" and re-enables a signal the code turned off (`TEL-SW-04`, [F] source).
17. **`TEL-CFG-07` has two exceptions, not one.** Code beats env in Go and .NET (P) and C++ (source). Java is layered: system property, then env, then `addPropertiesSupplier`, while `addPropertiesCustomizer`/`addResourceCustomizer` beat env and a manual `OpenTelemetrySdk.builder()` reads no env (P). swift-otel applies env after code, so env wins (P). Encoded in `TEL-JAVA-06` and `TEL-SW-03`; [RT] should name both exceptions (owner question 9).
18. **Conflict resolved: does a Go shutdown context bound the wait?** [GD] §4 says a 5 s context "did not shorten" a 10 s `Shutdown`, then says the context in that probe was 20 s, so the probe measured the exporter timeout. [RT] measured a shared 1 s context ending at 1.07 s. The runtime measurement stands: in Go the context is the bound (`TEL-GO-02`).
19. **Conflict resolved: Java `OTEL_TRACES_EXPORTER=none`.** [JVM] rule 8 says not to use `none` in a tool that propagates, because SDK 1.68.0 then returns all-zero trace ids. `TEL-CFG-05` makes `none` an off source the tool must honour. The operator wins: `none` stays honoured, and `TEL-JAVA-07` bans using an unchecked trace id; an inherited parent still reaches children through `TEL-CORR-05`'s inherit-by-default.
20. **Cross-group conflict resolved: `TEL-RS-05` versus `TEL-RUN-06`.** `TEL-RS-05` told an abort binary to flush from a panic hook; `TEL-RUN-06` says a panic hook never opens a connection and an abort binary sends nothing. [R] §6 measured only that a hook *can* deliver; the runtime rule rests on OBS-13, `TEL-PRIV-12` and the deadlock risk [R] §6 itself names, which no measurement contradicts. Runtime wins: `TEL-RS-05` is amended (severity raised to MUST, as `TEL-RUN-06`), and `TEL-RS-03` gains one clause (its `d` is never the bound).
21. **CS-OBS-29: the language-neutral replacement is `TEL-CORR-05` as landed, with no new text.** [GD] §10 proposed a merged neutral paragraph (inherit, extract once, never forward `OTEL_SERVICE_NAME` or exporter headers); each clause already is `TEL-CORR-05`, `-01` or `-06`, so it is rejected as a duplicate. CS-OBS-29 keeps its id with the correlation group's row plus three amendments (final text under Applied to the fleet). C#-specific, and staying in the row: `psi.Environment` as the only write target, `Propagators.DefaultTextMapPropagator` with `EnvironmentVariableCarrier` as the API, `Environment.SetEnvironmentVariable` and `psi.Environment.Clear()` as the banned forms, and the `rg` greps line.
22. **The default batch queue drops silently in three more SDKs.** At 2,048 a burst delivered 3,584 of 5,000 (Go), 2,560 of 5,000 (.NET) and 2,560 of 3,000 (Java, the only one that logged a warning); a larger queue delivered all ([GD] §4, [JVM] §3, P). This confirms `TEL-RUN-10`; no language row restates it.

### Cross-language matrix (all languages, as of 2026-12-04)

Cell sources: [R], [PJ], [SP], [EC], [GD], [JVM], [SC], [RT] with section; P = probed by that dive, D = docs or source only; [F] = fetched or read by this consolidation.

| Language | SDK or tool version | Signals stable | Exit call that delivers | `OTEL_SDK_DISABLED` honoured | Default protocol and endpoint | `OTEL_EXPORTER_OTLP_TIMEOUT` unit | Env versus code | `TRACEPARENT` auto-read |
|---|---|---|---|---|---|---|---|---|
| Rust | `opentelemetry*` 0.33.1 (2026-10-09), `tracing-opentelemetry` 0.34.0 [R §1] | Logs, Metrics Stable; Traces, Context, Propagators Beta [R §1]; status data agrees [F] | `provider.shutdown_with_timeout(d)` per provider; not `force_flush`, not `Drop` [R §3, §6 P] | No: ignored even for `true` [EC §8 P] | `http/protobuf`, `http://localhost:4318`; `with_endpoint` used as given [EC §8 P; R §2 D] | milliseconds since 0.29.0 [R §2 D; EC §8 P] | code wins (issue 1225) [EC §6 P] | No; no carrier ships, PR 3574 open [R §7] |
| Python | `opentelemetry-sdk` 1.45.3 (2026-12-01), contrib 0.66b3 [PJ §1] | Traces, Metrics Stable; Logs Development [PJ §1; status data F] | `provider.shutdown()` in `finally`; atexit is a fallback that `os._exit` skips [PJ §2-§3 P] | case-insensitive `true` (probed `true`, `TRUE`); `1`, `yes` ignored [EC §8 P] | class: HTTP `http://localhost:4318`, gRPC `localhost:4317`; configurator `otlp` and distro: gRPC 4317 [F; EC §5 P] | seconds (`float`) [PJ §4 P; F] | code wins [EC §6 P] | No [PJ §5, §9 P] |
| TS/JS (Node) | `@opentelemetry/sdk-node` 0.302.0, stable 3.1.2, `api` 1.10.0; Node >=22.15.0 [PJ §1; F npm] | Traces, Metrics, Logs (API and SDK, logs since 2026-10-20) Stable; OTLP exporters 0.302.x [F] | `await sdk.shutdown()` in try/catch before `process.exit` [PJ §6 P] | case-insensitive `true` (probed `true`, `TRUE`); `1`, `yes` ignored; ignored when `OTEL_CONFIG_FILE` is set [EC §8 P] | `http/protobuf`, `http://localhost:4318` [EC §8 P] | milliseconds [PJ §4 P] | code wins [EC §6 P] | No [PJ §9 P] |
| JS (Deno 2.9.6) | built-in, `OTEL_DENO=true`, "in development" [PJ §8] | not stated by Deno [PJ §8] | automatic at exit; observable metrics are not flushed [PJ §8 P, D] | UNVERIFIED | `http/protobuf`, `localhost:4318` [PJ §8 D] | UNVERIFIED | n/a (env only) | No [PJ §8 P] |
| POSIX sh / Bash | no SDK; sourced `otel-span.sh` (raw `curl`, OTLP/JSON); alternative `tobert/otel-cli` 0.6.1 [SP §2.2, §2.4] | spans only | `otel_end` / `otel_emit`: synchronous `curl --max-time 2` [SP §2.4 P]; otel-cli: exports per invocation | lib: No (gap) [F scratch grep]; otel-cli: not read [F config.go] | lib: `http/json`, no default endpoint, no-op when unset [SP §2.4]; otel-cli: no default endpoint (non-recording, inert, when unset), protocol defaults to gRPC, bare `host:port` is gRPC [F config.go `DefaultConfig` `Endpoint: ""`, `Protocol: ""`; F README "continues to default to gRPC"] | lib: not read, own `OTEL_SHELL_MAX_TIME` in seconds; otel-cli: Go duration, default `1s`, bare integer = seconds [F config.go] | n/a (env only) | Yes, by construction (`otel_begin`; otel-cli 0.6.x env-carrier propagator) [SP §2.2, §2.6 P] |
| PowerShell (pwsh 7.4.2/7.5.0 run; 5.1 UNVERIFIED) | no SDK; `otel-span.ps1` (5.1 syntax) [SP §2.11] | spans only | `Send-OtelSpan`: synchronous `Invoke-RestMethod -TimeoutSec` [SP §2.11 P] | No (gap) [F scratch grep] | `http/json`, no default endpoint [SP §2.11] | not read, own `OTEL_SHELL_MAX_TIME` in seconds [F scratch] | n/a (env only) | Yes (emitter); `potel`, `OtelCollector`, bare `ActivitySource`: No [SP §2.10 P] |
| Go | `go.opentelemetry.io/otel` 1.48.0 (2026-12-03); `otlploghttp` 0.24.0, `envcar` 0.72.0, `otelslog` 0.21.0 [GD §1] | Traces, Metrics, Logs Stable on the status page; log exporter and bridge still 0.x [GD §1] | `tp.Shutdown(ctx)` on the return path with one shared `context.WithTimeout`; `os.Exit`/`log.Fatal` skip the defer (0 of 200) [GD §4 P; RT TEL-RUN-01 P] | No (1 span exported with `true`; matrix `-`) [GD §5 P] | transport fixed by package (`otlptracehttp` = `http/protobuf`); default `https://localhost:4318` [GD §5 P; EC §8 P] | milliseconds (`2` = 4 ms, `2000` = 2.004 s) [GD §5 P] | code wins [GD §5 P] | No; `envcar.Carrier` [GD §6 P] |
| C#/.NET | `OpenTelemetry` 1.21.0 (2026-11-11); 1.22.0-rc.1 pre-release [GD §1] | Traces, Metrics, Logs Stable [GD §1] | `using` provider (`Dispose`) or `ForceFlush(ms)` before `Environment.Exit`; no implicit flush (0 of 200) [GD §4 P] | Yes (`true`: `StartActivity` null, 0 spans); case variants not probed [GD §5 P] | gRPC (`OtlpExportProtocol.Grpc`): HTTP port received 0 [GD §5 P, D] | milliseconds, maps to `TimeoutMilliseconds` (`2000` = 2.256 s); the README states no unit [GD §5 P; spot-check] | code wins [GD §5 P; README] | No (`Activity.Current` null); `EnvironmentVariableCarrier` [GD §6 P] |
| Java (SDK) | `opentelemetry-bom` 1.68.0 (2026-11-06); carrier in `opentelemetry-api-incubator` 1.68.0-alpha [JVM §1] | Traces, Metrics, Logs Stable [JVM §1] | return or `System.exit` (autoconfigure hook runs `close()` = `shutdown().join(10 s)`, result discarded), or `shutdown().join(ms)` first; `Runtime.halt` 0 of 50 [JVM §3 P; spot-check] | `true`/`TRUE` only; `1`, `yes` export [JVM §4 P] | gRPC: HTTP port received 0 [JVM §4 P] | milliseconds (docs; `2000` ended in 8.7 s, not 33 min) [JVM §4 P] | layered: system property > env > `addPropertiesSupplier`; customizers beat env; manual builder reads no env [JVM §4 P] | No [JVM §5 P] |
| Java (javaagent) | 2.34.0 (2026-11-19) [JVM §1] | Stable agent [JVM §1] | as SDK | `true` disables export but keeps the ~3 s start; only `OTEL_JAVAAGENT_ENABLED=false` removes it [JVM §2 P] | `http/protobuf`: gRPC port received 0 [JVM §4 P] | milliseconds (docs) | system property > env > config file > supplier [JVM §4 D] | No (trace id differed from the env value) [JVM §5 P] |
| Kotlin | Java SDK plus `opentelemetry-extension-kotlin` 1.68.0 (needs Kotlin 2.4+); KMP `opentelemetry-kotlin` 0.11.0 pre-1.0 [JVM §8] | via Java: Stable; KMP: Development on the Kotlin page [JVM §1] | as Java | as Java | as Java | as Java | as Java | No; dispatchers drop context without `asContextElement()` [JVM §8 P] |
| Swift (`swift-otel`) | 1.6.1 (2026-11-19), tools 6.2 [SC §2] | no OTel maturity claim (SemVer only) [SC §2] | run the bootstrap service, then `triggerGracefulShutdown()` and await; `exit(0)` and task cancellation 0 of 20 [SC §4 P] | Yes (0 spans, rc 0) [SC §7 P]; `false` or empty re-enables code-disabled signals [F source] | `http/protobuf`, `http://localhost:4318` [SC §7 P] | integer milliseconds only; `2s` rejected, 10 s default used [SC §4, §7 P] | **env wins** [SC §7 P] | No; no carrier ships [SC §8 P] |
| Swift (`opentelemetry-swift`) | 3.0.0 (2026-11-27, pre-release); 2.6.0 latest release [SC §2] | status page: Traces Stable, Metrics and Logs Development; README claims all stable [SC §2] | not probed | No (0 code hits) [SC §7 D] | not read [SC §7 D] | not read [SC §7 D] | n/a: reads only `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_EXPORTER_OTLP_HEADERS` [SC §7 D] | No [SC §8 D] |
| C++ | opentelemetry-cpp 1.30.0 (2026-10-22); vcpkg and BCR 1.30.0, ConanCenter 1.26.0 [SC §2] | Traces, Metrics, Logs Stable [SC §2] | RAII guard: `ForceFlush(t)` then `Shutdown(t)`; `return`/`std::exit` flushed only through static destructors; `std::_Exit` 0 of 20; default timeouts unbounded [SC §4 P, §6 D] | only through `sdk::trace::Provider::SetTracerProvider` (0 of 20); the API setter bypasses it [SC §7 P, D] | exporter class picks the transport; env picks the HTTP content type, default `http/protobuf` [SC §7 P] | milliseconds since 1.27 (seconds up to 1.26.0); unit suffixes accepted; `0` rejected [SC §4 P, §7 D] | code wins [SC §7 D] | No; header-only `EnvironmentCarrier` [SC §8 P] |

## The ruleset

Severity follows the contract: rules resting only on argued sources are CONSIDER.
Each rule names the cross-language rule it implements where one exists. File
searches use `git ls-files -z ... | xargs -0 -r grep -s -E` with portable options
(no `\b`; no second-stage `xargs` without `-0`). `-s` silences the
`Is a directory` errors that submodule gitlinks cause. **Pass means empty stdout,
never exit status**: `xargs` exits 123 whenever grep finds nothing. Where a check
says "hits", list the hits and apply the stated condition.

Command conventions (second review pass): a first-stage grep whose output a later
stage parses as `file:line:` carries `-H`, because grep drops the file name when
`xargs` hands it exactly one file. File lists use `grep -l`, never `cut -d: -f1`.
Test exclusion pathspecs come in pairs, `':!:*/tests/*' ':!:tests/*'` (and
`':!:*test_*.py'` for Python), because `*/tests/*` does not match a root-level
`tests/`. A key pattern that sits before `[=:]` allows `["']?` before the
separator so JSON and dict forms (`"KEY": "v"`) match. A check marked **review
list** has no machine pass condition: it emits the same lines for compliant and
violating code, and the gate is the named test or a reviewer's reading. A check
marked **gate, runtime** needs a build, docker or a collector and is not runnable
by grep.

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
(open question below). No wave-2 check has a fixture yet, and none can hit in the
fleet (no code in those languages).

Hand-built emitters (sh, ps1, stdlib Python) extract with tracecontext only and do
not consult `OTEL_PROPAGATORS`. This is a stated exception to `TEL-CORR-01`'s
"through the propagator `OTEL_PROPAGATORS` configures"; `baggage` is not carried.
The C++ SDK reads no `OTEL_PROPAGATORS` ([SC] §7), and the Go and Swift snippets
build the propagator in code; all three use the spec default (tracecontext plus
baggage) built in code, the same stated exception.

`TEL-CORR-03`'s grep set names no C++ or Swift spelling; `TEL-CPP-05` and
`TEL-SW-06` add `setenv`/`putenv`/`_putenv` for those languages.

### Rust (`TEL-RS`)

**TEL-RS-01 (MUST).** Pin every `opentelemetry*` crate with `=X.Y.Z`, the same X.Y.Z for all (`=0.33.1` as of 2026-12), `default-features = false` and named features; enforce it with a manifest test, and re-run the black-hole exit test on every bump.
- Why: 0.x minors break the API (0.33.0 made retry modules private); the `opentelemetry-otlp` defaults add `metrics`, `internal-logs` and a blocking client ([R] §1-§2).
- Verify: each prints nothing: (1) `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -s -n -H -E '^opentelemetry[-_a-z]* *= *("[^=]|\{.*version *= *"[^=])'` (`version` anywhere in the inline table); (2) `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -s -n -H -E '^\[(workspace\.)?dependencies\.opentelemetry'` (table form, which (1) cannot see); (3) features, every manifest: `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -s -n -H -E '^opentelemetry[-_a-z]* *= *\{' | grep -v -E 'default-features *= *false|workspace *= *true'`. Member `opentelemetry*.workspace = true` lines are exempt (they inherit the root pin). Known gap: a partial pin `"= 0.33"` passes (1). Verified on ocx and grim: all three empty; fixture `= "0.33"`, `^0.33.1`, `{ features = [...], version = "0.33.1" }` and a `[dependencies.opentelemetry-stdout]` table each hit.

**TEL-RS-02 (MUST).** Pin `tracing-opentelemetry` to the release whose `opentelemetry` requirement matches the pinned minor (0.34.0 for 0.33.x, 0.33.0 for 0.32.x, as of 2026-12).
- Why: a mismatch compiles, links two `Context` types, and spans never export ([R] §1, crates.io dependency metadata).
- Verify: `cargo tree --locked --offline --workspace -d -e normal | grep -E '^(tracing-)?opentelemetry[-_a-z]* v'` prints nothing (ran clean on ocx). Portable proxy without cargo, per lock file: `git ls-files '*Cargo.lock' | while IFS= read -r f; do grep -s -E '^name = "(tracing-)?opentelemetry[-_a-z]*"' "$f" | sort | uniq -d; done` prints nothing (ocx and grim: empty). The cargo form is the gate; the check is vacuous in the fleet (0 `tracing-opentelemetry`).

**TEL-RS-03 (MUST).** On every exit path the program owns (normal return, error return, before each `std::process::exit`, in the signal handler), call `shutdown_with_timeout(d)` on each provider, traces before logs, with `d` taken from one total budget. The whole sequence runs inside `TEL-RUN-01`'s outer deadline: `d` is a request to the SDK, never the bound (the 0.33.1 meter provider ignores it, [RT] Dated facts "SDK timeout parameters"; clause added in wave 2). Never call `force_flush()` on the exit path, never rely on `Drop` or a global shutdown, and never read `Ok(())` as delivered.
- Why: measured: `Drop`, `process::exit`, an unwinding panic and default SIGINT all delivered 0 spans; `force_flush` has a hardcoded 5 s timeout (`span_processor.rs:693`); budgets add across providers; 0.33.1 returns `Ok(())` after a failed final export (#3793, fixed unreleased) ([R] §3, §6, §8).
- Verify (gate): a test runs the binary against a non-answering listener and asserts exit within budget + 250 ms, once per exit path. Lint aids, each prints nothing: `git ls-files -z '*.rs' ':!:*/tests/*' ':!:tests/*' | xargs -0 -r grep -s -n -H -E '\.force_flush\(\)'`; in files that build a provider, every `process::exit(` with no `shutdown_with_timeout` in the same function's preceding 6 lines: `git ls-files '*.rs' ':!:*/tests/*' ':!:tests/*' | while IFS= read -r f; do grep -q 'opentelemetry_sdk' "$f" && awk '/^[[:space:]]*(pub(\([a-z]+\))? )?(async )?fn / {s=0} /shutdown_with_timeout/ {s=NR} /process::exit\(/ && !(s && NR-s<=6) {print FILENAME":"FNR}' "$f"; done` (fixture: an exit in a second function is listed, an exit after the shutdown is not). Vacuous in the fleet: the provider files in ocx (`ocx_telemetry`) and grim hold 0 `process::exit(` sites; the black-hole test stays the gate.

**TEL-RS-04 (MUST).** A CLI's OTLP exporter sets `.with_retry_policy(RetryPolicy::disabled())` and `.with_timeout(budget)` in code, and never uses `SimpleSpanProcessor` or `with_simple_exporter` over the network.
- Why: retries are on by default since `opentelemetry-otlp` 0.33.0 (3 retries); the default exporter timeout is 10 s; the simple processor exports per span end (2 spans = 20 s measured) ([R] §2, §5).
- Verify: `git ls-files -z '*.rs' ':!:*/tests/*' ':!:tests/*' | xargs -0 -r grep -s -n -H -E 'with_simple_exporter|SimpleSpanProcessor'` prints nothing, or only lines inside `#[cfg(test)]` modules (review); `git ls-files -z '*.rs' | xargs -0 -r grep -s -l -E 'with_http\(\)|with_tonic\(\)' | while IFS= read -r f; do grep -q -E '\.with_retry_policy\(RetryPolicy::disabled\(\)\)' "$f" && grep -q -E '\.with_timeout\(' "$f" || printf '%s\n' "$f"; done` prints nothing (matches the calls, not a comment; ocx and grim: empty).

**TEL-RS-05 (MUST; amended 2026-12-04 in wave 2 to match `TEL-RUN-06`, was SHOULD).** A panic hook never opens a connection and never calls `shutdown_with_timeout`, `force_flush` or an exporter, so a binary built with `panic = "abort"` sends nothing on panic. An unwinding binary catches the panic at the top of `main` (`catch_unwind`, or a task's `JoinError`), runs the normal exit path's bounded flush (`TEL-RS-03`, inside the `TEL-RUN-01` deadline) with allow-listed fields only (`TEL-PRIV-07`), then resumes the unwind or exits.
- Why: [R] §6 measured that a hook calling `shutdown_with_timeout` delivered in both modes, and that an uncaught unwinding panic delivered 0. That shows the hook can deliver; it does not touch the reasons the runtime group forbids it: OBS-13 and `TEL-PRIV-12` require zero network calls in panic handling, and a hook doing network I/O can deadlock when the exporter thread itself panicked ([R] §6). With no measured evidence against it, `TEL-RUN-06` wins. Loss under abort is accepted: the fleet's abort profiles build never-send binaries ([RT] Applied to the fleet).
- Verify (review list): `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -s -n -H -E '^[[:space:]]*panic *= *"abort"'` lists the abort profiles (comments excluded; ocx: `Cargo.toml:60` only). Locator, file-level: `git ls-files '*.rs' | while IFS= read -r f; do grep -q 'panic::set_hook' "$f" && grep -q -E 'shutdown_with_timeout|force_flush|\.export\(' "$f" && printf '%s\n' "$f"; done`; a reviewer reads the hook closure in each listed file and finds no flush, export or socket call (a file holding both the hook and the normal exit flush is listed and read). Gate: `TEL-RUN-06`'s abort check.

**TEL-RS-06 (MUST).** Every `tokio::spawn`, `spawn_blocking` and `std::thread::spawn` started inside a span carries it: `.instrument(Span::current())`, `.in_current_span()`, or `span.in_scope(..)` inside the closure. This extends OBS-19 from `tokio::spawn` to all three.
- Why: all three were measured to orphan the child span into a new trace ([R] §8).
- Verify (gate): an in-memory exporter test asserts the child's parent for each of the three spawn kinds. Applies only to crates whose `Cargo.toml` lists `tracing-opentelemetry`; elsewhere spans are not exported (ocx has 232 spawn sites and no bridge). Lint aid, approximate (a multi-line `.instrument` after the closing brace is a false positive; `rt.spawn`, `JoinSet::spawn` and `tokio::task::spawn` are not seen), scoped in the command to crates that list the bridge: `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -s -l -E '^tracing-opentelemetry' | while IFS= read -r m; do d=$(dirname "$m"); git ls-files -z "$d/*.rs" ':!:*/tests/*' ':!:tests/*' | xargs -0 -r grep -s -n -H -E '(tokio::spawn|spawn_blocking|thread::spawn)\(' | grep -v -E 'instrument|in_current_span|in_scope'; done` prints nothing. Not exercised end to end: no fleet crate lists `tracing-opentelemetry`, so it prints nothing everywhere today (the unscoped form printed 228 ocx, 50 grim and 16 ocx-mirror lines, all out of scope).

**TEL-RS-07 (MUST).** The `opentelemetry-appender-tracing` layer carries a filter dropping targets `hyper`, `hyper_util`, `reqwest`, `h2`, `tonic`, `tower` and `opentelemetry`.
- Why: unfiltered, the bridge exported the HTTP stack's own events, including the export path's, as log records carrying the endpoint host (measured) ([R] §8).
- Verify: `git ls-files -z '*.rs' | xargs -0 -r grep -s -l 'OpenTelemetryTracingBridge' | while IFS= read -r f; do for t in hyper hyper_util reqwest h2 tonic tower opentelemetry; do grep -q "\"$t\"" "$f" || printf '%s missing %s\n' "$f" "$t"; done; done` prints nothing (each of the seven targets must sit in the bridge's file, e.g. as a constant; fixture naming only `"hyper"`: 6 missing reported); an idle-run test counts only application records.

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
- Why: the async-runtime processors ignore the shutdown timeout: at tag `opentelemetry_sdk-0.33.1`, `span_processor_with_async_runtime.rs:139` declares `fn shutdown_with_timeout(&self, _timeout: Duration)` and never reads the argument ([F] source read 2026-12-04). Issue #3589, which reported it, was closed on 2026-07-10 with no linked fix, and its last comment says the work is not done in `main`; the async periodic reader binds the wrong runtime (#3601, open); the default `reqwest-blocking-client` ran with no runtime ([R] §3-§4, §8).
- Verify: `git ls-files -z '*Cargo.toml' | xargs -0 -r grep -s -n -E 'rt-tokio|async_runtime'` prints nothing.

**TEL-RS-10 (SHOULD).** Pass the full signal URL (`.../v1/traces`, `.../v1/logs`) to `with_endpoint`; only the generic `OTEL_EXPORTER_OTLP_ENDPOINT` env value gets the path appended.
- Why: `with_endpoint` is used as given (`resolve_http_endpoint`, `exporter/http/mod.rs:762-787`); agents expect the append and post to `/` ([R] §2). grim appends `/v1/logs` itself for this reason (`config.rs:135-146`).
- Verify (review list): `git ls-files -z '*.rs' | xargs -0 -r grep -s -n -H -E '\.with_endpoint\('` lists the call sites (ocx `export.rs:173`, grim `export.rs:57`; both pass a variable, so compliant and violating calls print alike); review that each argument ends in `/v1/<signal>` or comes from one function that appends it. Gate: a test asserts the exporter posts to `/v1/<signal>` on a local listener.

**TEL-RS-11 (SHOULD).** Replace OBS-12's ban with a gate: a new `opentelemetry*` line in a short-lived CLI manifest needs an ADR link beside it, `TEL-RS-01`'s pin test, and a black-hole exit-budget test. A usage ping uses the single-export pattern (one `LogExporter::export`, own `HttpClient`, retries off, one outer deadline), never a `BatchSpanProcessor`.
- Why: the happy path costs 7-11 ms and 3.2-3.7 MB; the unbounded failure path costs 7-20 s; the single-export pattern stays under its 500 ms cap by construction ([R] §5, §9, §10).
- Verify: `git ls-files '*Cargo.toml' | while IFS= read -r f; do awk '/^[[:space:]]*#/ {c = c $0; next} /^opentelemetry/ {if (c !~ /adr_/) print FILENAME":"FNR; next} {c=""}' "$f"; done` prints nothing (the comment block directly above each run of `opentelemetry*` lines names an ADR on any of its lines; any other line, a blank one included, resets it). Verified: ocx and grim clean (the previous last-comment-line form listed grim `Cargo.toml:132-135`, whose ADR sits on line 130 of a five-line block); a fixture line under an unrelated comment is listed.

### Python (`TEL-PY`)

**TEL-PY-01 (MUST).** Pin `opentelemetry-api`, `opentelemetry-sdk` and every `opentelemetry-exporter-otlp-proto-*` to one `1.N.x` (1.45.3 as of 2026-12) and contrib, distro and semconv to the paired `0.(N+21)bX` (0.66b3); never 1.45.0.
- Why: split minors fail at import; 1.45.0 switched to a urllib3 transport that ignores `HTTPS_PROXY`, restored in 1.45.1 (probed) ([PJ] §1, §5).
- Verify: each prints nothing: `git ls-files -z '*pyproject.toml' '*requirements*.txt' | xargs -0 -r grep -s -n -E 'opentelemetry-(api|sdk|exporter-otlp-proto-(http|grpc))[^0-9]*1\.45\.0([^0-9.]|$)'`; `git ls-files -z '*uv.lock' | xargs -0 -r grep -s -h -A1 -E '^name = "opentelemetry-(api|sdk|exporter-otlp-proto-(http|grpc))"' | grep -E 'version = "1\.45\.0"'` (in `uv.lock` the version is on the next line). The three versions in `uv.lock` are equal: the same `-A1` stage piped to `grep '^version' | sort -u` prints one line.

**TEL-PY-02 (MUST).** A short-lived process builds an explicit `TracerProvider` with a span processor and calls `provider.shutdown()` in `finally`; any code path that ends in `os._exit` (a `multiprocessing` child included) calls `provider.force_flush()` first.
- Why: the atexit hook (`shutdown_on_exit=True`) flushes a normal exit but `os._exit` skips it: `mp-fork-noflush` lost its span ([PJ] §2-§3).
- Verify: each prints nothing: `git ls-files '*.py' | while IFS= read -r f; do grep -q -E 'TracerProvider\(' "$f" && ! grep -q -E '[Pp]rovider[A-Za-z_]*\.(shutdown|force_flush)\(' "$f" && printf '%s\n' "$f"; done` (the call must be on a provider; fixture with only `executor.shutdown()` is listed; `finally` placement is review); `git ls-files '*.py' | while IFS= read -r f; do grep -q 'opentelemetry' "$f" && grep -q -E 'os\._exit\(' "$f" && ! grep -q 'force_flush(' "$f" && printf '%s\n' "$f"; done` (only OTel files; ocx's three `os._exit` hits are non-OTel tests).

**TEL-PY-03 (MUST).** Bound a Python exporter in code: `OTLPSpanExporter(timeout=<seconds>)` with a unit comment. Never set `OTEL_EXPORTER_OTLP_TIMEOUT` or its per-signal forms in an environment other languages or `otel-cli` inherit, and never rely on `OTEL_BSP_EXPORT_TIMEOUT`/`OTEL_BLRP_EXPORT_TIMEOUT`.
- Why: Python reads the variable as seconds (`=2000` blocked past 25 s, `=2` took 2.01 s); `otel-cli` also reads a bare integer as seconds; Rust and JS read milliseconds; the BSP/BLRP timeouts are stored and never enforced (issue 4555, open), and `BatchSpanProcessor.shutdown()` takes no timeout ([PJ] §4, [EC] §8, [F] config.go).
- Verify: `git ls-files -z '*.py' '*.sh' '*.ps1' '*.yml' '*.yaml' '*Taskfile*' '*.toml' '*.json' '*.env' ':!:.agents' ':!:.claude' ':!:*/tests/*' ':!:tests/*' | xargs -0 -r grep -s -n -H -E 'OTEL_(EXPORTER_OTLP_((TRACES|METRICS|LOGS)_)?TIMEOUT|B(SP|LRP)_EXPORT_TIMEOUT)' | grep -v -E '#.*(^|[^A-Za-z])(ms|milliseconds|seconds?)([^A-Za-z]|$)'` prints nothing (the unit must be a whole word in the comment; fixtures `=2000 # items per batch` in `.toml` and `"OTEL_EXPORTER_OTLP_TIMEOUT": "2000"` in `.json` hit, `=2000 # ms` does not; 0 hits in all six fleet repos; `Dockerfile` and `.cmd` remain unscanned) (scope: files that can set an inherited environment; docs, research notes, Rust readers and goldens are out of scope).

**TEL-PY-04 (MUST).** Build the exporter from the HTTP class in code for CLIs, steps and scripts. Wherever the env configurator runs (`OTEL_TRACES_EXPORTER=otlp`, `opentelemetry-instrument`, distro), set `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` next to the endpoint. Keep `opentelemetry-distro` and `opentelemetry-instrument` out of CLIs and scripts.
- Why: the configurator maps `otlp` with no protocol to gRPC 4317 and the distro forces `grpc` ([F] source; [EC] §5 probe); the uv bootstrap must be redone after every `uv sync` ([PJ] §5).
- Verify: (a, review list) `git ls-files -z '*pyproject.toml' '*.py' | xargs -0 -r grep -s -n -H -E 'opentelemetry-distro|opentelemetry-instrument|otlp-proto-grpc'` hits only service directories; (b) `git ls-files -z ':!:*.md' | xargs -0 -r grep -s -l -E 'OTEL_TRACES_EXPORTER["'"'"']?[] =:]+["'"'"']?otlp([^_a-z]|$)' | while IFS= read -r f; do grep -q 'OTEL_EXPORTER_OTLP_PROTOCOL' "$f" || printf '%s\n' "$f"; done` prints nothing (file-level: each file that selects `otlp` also sets the protocol; matches env, JSON and dict forms, not `otlp_proto_http`; fixtures `app.py` with `os.environ["OTEL_TRACES_EXPORTER"] = "otlp"` and `conf.json` hit).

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
- Verify: `git ls-files '*.py' | while IFS= read -r f; do grep -q 'opentelemetry\.sdk\._logs' "$f" && grep -q 'LoggingHandler' "$f" && ! grep -q 'instrumentation\.logging\.handler' "$f" && printf '%s\n' "$f"; done` prints nothing (file-level, so a parenthesised multi-line import is seen; fixture `from opentelemetry.sdk._logs import (\n    LoggingHandler,\n)` is listed). The "nothing else from `sdk._logs`" clause is review.

**TEL-PY-08 (SHOULD).** Keep the default `requests` HTTP transport; never pass a urllib3 transport where `HTTPS_PROXY` matters.
- Why: the urllib3 transport sent nothing through a configured proxy (probed) ([PJ] §5).
- Verify: `git ls-files -z '*.py' ':!:*test_*.py' ':!:*/tests/*' ':!:tests/*' | xargs -0 -r grep -s -n -H -E '_urllib3|_load_http_transport_factory|_transport='` prints nothing (the old `':!:test_*'` anchored at the root and excluded 0 of ocx's 517 `.py` files; the new pathspec leaves 170).

**TEL-PY-09 (MUST).** A hand-rolled stdlib OTLP/HTTP JSON emitter is allowed only for a single-span step emitter in a tool that may not depend on the SDK, and then it: uses hex ids, decimal-string nanosecond fields and lowerCamelCase keys; installs a no-redirect opener; uses a timeout of more than 0 and at most 5 s and never raises; returns early when `OTEL_SDK_DISABLED` is case-insensitive `true` (`.strip().lower() == "true"`); resolves the endpoint like the spec (per-signal as-is, generic + `/v1/traces`); parses `TRACEPARENT` strictly and drops a stale `TRACESTATE`; and has a test against a local receiver.
- Why: `urllib.request` replays `Authorization` on a redirect; `bep_to_otlp.py` ignores protocol, timeout, compression and `OTEL_SDK_DISABLED`; base64 ids from `MessageToDict` are invalid OTLP/JSON. The 45-line verified emitter met every condition against Collector 0.166.0 ([PJ] §10). The official alternative is `opentelemetry-exporter-otlp-json-http` 0.66b3 (Beta).
- Verify, per emitter file `<f>` (not repo-wide; ocx: `scripts/bep_to_otlp.py`): must hit: `grep -s -n -E 'HTTPRedirectHandler|redirect_request' <f>`, `grep -s -n -E 'timeout *= *([1-4](\.[0-9]+)?|5(\.0+)?)([^0-9._]|$)' <f>`, `grep -s -n -F 'OTEL_SDK_DISABLED' <f>`, `grep -s -n -i -E 'OTEL_SDK_DISABLED.*(lower|casefold)|(lower|casefold)\(\).*OTEL_SDK_DISABLED' <f>` (same line, so an unrelated `.lower()` does not count: `bep_to_otlp.py`'s only `.lower()` is a build-id normalisation); must not hit: `grep -s -n -E 'timeout *= *(0+(\.0*)?([^0-9._]|$)|[0-9]{2,}|[0-9]_|[6-9]|5\.[0-9]*[1-9])' <f>` (verified on a fixture: hits `0`, `5.5`, `30`, `1_000`; misses `5`, ` = 2`). Both timeout greps read the file with its self-test functions stripped, `awk '/^def (prove|test)_/ {s=1; next} /^(def|class) / {s=0} !s' <f> | grep ...`, so a control such as `bep_to_otlp.py:1639` (`timeout=10` inside `prove_no_redirect`) does not trip them; a timeout held in a named constant fails the must-hit and is a review item. Runtime: with `OTEL_SDK_DISABLED=TRUE`, a local listener receives 0 requests; a test file mentions `traceId`.

### TypeScript and JavaScript (`TEL-TS`)

**TEL-TS-01 (MUST).** Use matching lines: `@opentelemetry/sdk-node` 0.30N.x with stable 3.N.x packages and exactly one `@opentelemetry/api` 1.10.x (as of 2026-12: 0.302.0, 3.1.2, 1.10.0; Node >=22.15.0). Import providers from `@opentelemetry/sdk-trace`; never `sdk-trace-base`, `sdk-trace-node`, `sdk-trace-web`, Jaeger packages, or deep `build/` imports. Pin experimental 0.x packages exactly.
- Why: 3.0.0 removed those packages; the last 2.x `sdk-trace-base` (2.12.0, deprecated "Use @opentelemetry/sdk-trace package") peers on `@opentelemetry/api >=1.3.0 <1.10.0`, so mixing it with the 3.x line is an ERESOLVE, while the matched line has no conflict (`propagator-env-carrier` 0.302.0 peers `^1.10.0`, `sdk-node` 0.302.0 `>=1.10.0 <1.11.0`; [F] registry.npmjs.org, 2026-12-04); the README compatibility table stops at 2.0.x/0.200.x; `sdk-node` peers on `@opentelemetry/api >=1.10.0 <1.11.0` ([PJ] §1, §7).
- Verify: `git ls-files -z '*package.json' | xargs -0 -r grep -s -n -E '@opentelemetry/(sdk-trace-base|sdk-trace-node|sdk-trace-web|exporter-jaeger|propagator-jaeger)'` prints nothing; `npm ls @opentelemetry/api` shows one version.

**TEL-TS-02 (MUST).** Every exit path of a process that started the SDK runs `await sdk.shutdown()` inside try/catch before `process.exit()`; a SIGTERM handler does the same and exits 143. Never shut down from `process.on('exit')` or rely on `beforeExit` when `process.exit` may run.
- Why: no shutdown, or `beforeExit` followed by `process.exit`, delivered 0 requests; `shutdown()` rejects on a failed export and, uncaught, turned the exit code into 1 (measured) ([PJ] §6).
- Verify: `git ls-files '*.ts' '*.mts' '*.mjs' '*.js' | while IFS= read -r f; do grep -q -E 'startNodeSdk|new NodeSDK' "$f" || continue; grep -s -n -H -A5 -E "process\.on\(['\"](exit|beforeExit)['\"]" "$f" | grep -E 'shutdown\('; awk '/shutdown\(/ {s=NR} /process\.exit\(/ && !(s && NR-s<=4) {print FILENAME":"FNR}' "$f"; done` prints nothing (first part: a shutdown inside `process.on('exit'|'beforeExit')`, not a child's `.on('exit')`; second: a `process.exit(` with no `shutdown(` in the 4 lines before; fixtures: an exit-hook shutdown is listed, `await sdk.shutdown()` then `process.exit(0)` is not). Gate: a test with a failing exporter asserts the exit code is unchanged and one request arrived.

**TEL-TS-03 (MUST).** A CLI sets `OTEL_LOG_LEVEL=none` (or `error`, or the `logLevel` option) before `startNodeSdk()`.
- Why: `startNodeSdk` logs SDK diagnostics at INFO to stdout (80 bytes measured on an error-free run), breaking a CLI whose stdout is data ([PJ] §6).
- Verify (gate, runtime): run the CLI twice with the same input, armed and with `OTEL_SDK_DISABLED=true`: `cmd >out.txt 2>err.txt; OTEL_SDK_DISABLED=true cmd >out.off.txt 2>/dev/null; cmp out.txt out.off.txt` succeeds (for a CLI with no stdout of its own: `test ! -s out.txt`).

**TEL-TS-04 (SHOULD).** In a CLI, load the SDK with `await import('@opentelemetry/sdk-node')` only after the consent and kill-switch gate passes (`TEL-USE-01`, `-03`).
- Why: the import costs about 0.4 s against 44 ms for an empty Node start ([PJ] §6).
- Verify: `git ls-files -z '*.ts' '*.mts' '*.mjs' '*.tsx' '*.cts' '*.cjs' '*.js' | xargs -0 -r grep -s -n -H -E "(^[[:space:]]*(import|\}).* from +|^import +|require\()['\"]@opentelemetry/(sdk-node|exporter-)"` has no hit in CLI entry modules (catches named, side-effect and multi-line static imports and CommonJS `require`; verified on fixtures incl. `const { NodeSDK } = require('@opentelemetry/sdk-node')`). Which modules are CLI entry modules is review.

**TEL-TS-05 (SHOULD).** Start the SDK with `startNodeSdk()` in new code; services preload it with `node --import ./telemetry.mjs` (ESM, plus `--experimental-loader=@opentelemetry/instrumentation/hook.mjs`) or `--require` (CJS), from a preload file that imports no application module.
- Why: only `startNodeSdk()` honours `OTEL_CONFIG_FILE`; instrumentation patches only modules loaded after the SDK starts ([PJ] §6, [EC] §4).
- Verify: `A=.agents/telemetry-allow.txt; [ -f "$A" ] || A=/dev/null; git ls-files -z '*.ts' '*.mts' '*.mjs' '*.js' | xargs -0 -r grep -s -l -E 'new NodeSDK\(' | grep -v -x -F -f "$A"` prints nothing, where the per-repo allowlist names files marked for migration (an absent file is an empty allowlist through `/dev/null`; the earlier form made `grep -f` fail with rc 2 in every fleet repo).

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
- Verify: `A=.agents/telemetry-allow.txt; [ -f "$A" ] || A=/dev/null; git ls-files -z ':!:*.md' ':!:.agents' ':!:.claude' | xargs -0 -r grep -s -l -F 'OTEL_DENO' | grep -v -x -F -f "$A"` prints nothing (allowlist names the service task files).

### POSIX shell and Bash (`TEL-SH`)

**TEL-SH-01 (MUST).** A shell step emits through a sourced POSIX-sh emitter that is a no-op when no endpoint is set or `OTEL_SDK_DISABLED` is case-insensitive `true`, bounds the POST (`curl --max-time` at most 2, `--connect-timeout` at most 1), and survives a `set -eu` caller (every failure returns 0).
- Why: a stalled collector cost 2036 ms per span; an unguarded `x=$(cmd)` killed a `set -eu` caller with rc 7 until fixed; the scratch library lacks the kill switch (`TEL-USE-06`) ([SP] §2.4, §2.12; [F] scratch grep).
- Verify (gate, runtime; a script, each must pass): (1) `sh -c 'set -eu; . ./otel-span.sh; OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:1 otel_run t true; echo $?'` prints 0 (passes today); (2) with `OTEL_SDK_DISABLED=TRUE` and the endpoint on a local listener, the listener receives 0 bytes (fails today by design: the emitter has no kill switch); (3) with `OTEL_EXPORTER_OTLP_ENDPOINT` unset and a `curl` stub first on `PATH` that logs calls, 0 calls are logged. Static: `git ls-files '*.sh' | while IFS= read -r f; do grep -q 'v1/traces' "$f" && ! grep -q -e '--max-time' "$f" && printf '%s\n' "$f"; done` prints nothing (file-level, because the shipped emitter splits the curl call over continuation lines).

**TEL-SH-02 (MUST).** Feed OTLP headers to curl through `-K -` from `printf` (a builtin) or a mode-0600 file; never `-H "Authorization: ..."` with a credential. The credential reaches only the emitting step's own `env:` (`TEL-CORR-06` owns the `GITHUB_ENV` ban).
- Why: SH-SEC-02; a `/proc/*/cmdline` scan during a stalled call found the secret once with `curl -H` and 0 times with `-K -` ([SP] §2.8).
- Verify: `git ls-files -z '*.sh' '*.yml' '*.yaml' | xargs -0 -r grep -s -l -E 'v1/(traces|logs|metrics)|OTEL_EXPORTER_OTLP' | while IFS= read -r f; do grep -s -n -H -i -E '(-H|--header)[ =]+["'"'"']?(\$|[^ ]*(authorization|x-api-key|api-key))' "$f"; done` prints nothing. Scope: files that talk OTLP; the header check is per line and independent of `curl` on that line, so it sees continuation lines, and it also flags a header passed whole as a variable (`-H "$AUTH_HEADER"`); fixture: both forms hit; ocx: 0. The unscoped form found 4 non-OTLP argv leaks in ocx (`.claude/artifacts/e1_check.sh:15`, `.claude/artifacts/e2a_source.sh:9`, `taskfiles/infra.taskfile.yml:21`, `test/manual/announce-e2e/scripts/run_sequence.sh:178`); they belong to SH-SEC-02, not `TEL`; report them there. The `/proc/*/cmdline` scan in [SP] §2.8 is the runtime gate.

**TEL-SH-03 (MUST).** Mint ids from `/dev/urandom` with `od -An -N16 -tx1 /dev/urandom | tr -d ' \n'` (fallbacks `hexdump -v -n 16 -e '1/1 "%02x"'`, `xxd -l 16 -p`, `openssl rand -hex 16`), check the result against the W3C id grammar (length 32 or 16, `[0-9a-f]`, not all zero), and mint a fresh span id for every span; never `$RANDOM`, `$$`, `date` or `uuidgen`.
- Why: the four commands produced 2000 of 2000 valid unique ids on dash, bash and BusyBox; a missing tool yields an empty or short id, which the grammar check catches ([SP] §2.5; [W3C](https://www.w3.org/TR/trace-context-2/)).
- Verify (gate): the id-quality test (2000 ids valid and unique per shell). Lint: `git ls-files -z '*.sh' | xargs -0 -r grep -s -n -H -E 'RANDOM|uuidgen|\$\$' | grep -E '^[^:]*:[0-9]+:.*(trace|span)'` prints nothing (matches the line text, not the file name; verified on a fixture named `otel-span2.sh`; `-H` keeps the file prefix when only one `.sh` file exists, which without it made a one-file repo pass while violating).

**TEL-SH-04 (MUST).** Accept `date +%s%N` only when the result is at least 19 digits; otherwise use `$(date +%s)000000000`.
- Why: BusyBox prints 10 digits with exit 0, which passes a digits-only test and yields wrong-scale timestamps ([SP] §2.5).
- Verify: with `N` = the line count of `git ls-files -z '*.sh' '*.yml' '*.yaml' | xargs -0 -r grep -s -n -F '%s%N'`, the count from `git ls-files -z '*.sh' '*.yml' '*.yaml' | xargs -0 -r grep -s -A6 -F '%s%N' | grep -c -F '${#'` is at least `N` (the shipped emitter complies: `otel-span.sh:48`, test at `:52`).

**TEL-SH-05 (MUST).** Parse an inherited `TRACEPARENT` strictly (`00`, four fields, lowercase hex 32/16/2, non-zero ids) and start a new root on any failure; export the span's own `TRACEPARENT` while it runs and restore the caller's value (or unset state) afterwards.
- Why: W3C says to ignore malformed headers; restoring makes sequential spans siblings; 9 edge inputs passed on three shells ([SP] §2.6).
- Verify (gate, runtime; docker): run `scratch/lang-shell-powershell/run-all.sh` (dash, bash, BusyBox ash in docker; collector started by the script); then `grep -c '^FAIL' out/edge-*.txt` is 0 for each file and `grep -c '^PASS' out/edge-*.txt` is 9 for each (the edge set: uppercase, all-zero trace and span id, version `ff`, five fields, garbage, unsampled).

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
- Verify (gate, runtime; docker): after `run-all.sh`, `grep -c -E '^steps .* 22 PASS' out/matrix.txt` is 3 and each `edge` row reads `9 PASS`; the receipt names each shell's version (`dash`/`bash --version`/`busybox` banner).

### PowerShell (`TEL-PSH`)

**TEL-PSH-01 (MUST).** Validate id and traceparent text with `-cmatch`/`-cnotmatch` (or `[regex]` without `IgnoreCase`); never `-match`, `-imatch` or `-notmatch` for the lowercase grammar. This case-sensitive rule covers id grammar only; the `OTEL_SDK_DISABLED` comparison stays case-insensitive (see the kill-switch note above).
- Why: `-match` accepted an uppercase 32-hex id; .NET `Activity` then rejected that parent and started a new trace ([SP] §2.10-§2.11).
- Verify: `git ls-files -z '*.ps1' '*.psm1' | xargs -0 -r grep -s -n -H -i -E '(^|[[:space:]])-(i|not|inot)?match[[:space:]].*(0-9a-f|a-f0-9|a-f\\d)'` prints nothing (catches single- and double-quoted patterns, `[0-9A-Fa-f]`, `[a-f0-9]` and `[a-f\d]`; `-cmatch` does not hit; verified on a fixture; a class built some other way, e.g. from a variable, is not seen).

**TEL-PSH-02 (MUST).** Every export call is `Invoke-RestMethod` (or `Invoke-WebRequest`) with a finite `-TimeoutSec`, a `[byte[]]` UTF-8 body, inside try/catch that writes one line to `[Console]::Error` and returns; the emitter is a no-op when `OTEL_SDK_DISABLED` is case-insensitive `true` (`-eq 'true'`, never `-ceq`) or no endpoint is set.
- Why: on 7.4+ `-TimeoutSec` aliases `-ConnectionTimeoutSeconds`, default 0 = indefinite; `-TimeoutSec 2` bounded a stalled collector at 2010 ms; `OtelCollector` blocked past 15 s; the scratch emitter lacks the kill switch ([SP] §2.10; [F] scratch grep).
- Verify, over emitter files (files that post to `v1/traces`; installer scripts are out of scope): `git ls-files '*.ps1' '*.psm1' | while IFS= read -r f; do grep -q 'v1/traces' "$f" && sed -e ':a' -e '/`$/N;s/`\n//;ta' "$f" | grep -E 'Invoke-(RestMethod|WebRequest)' | grep -v -E '^[[:space:]]*#' | grep -v -E -- '-TimeoutSec +[1-5]([^0-9]|$)'; done` prints nothing (joins backtick continuations; a `-TimeoutSec $var` is now printed and is a review item, because `$t = 0` means an infinite wait; verified: fixture `-TimeoutSec $t` with `$t = 0` and `-TimeoutSec 0` hit, `-TimeoutSec 2` does not); `git ls-files '*.ps1' '*.psm1' | while IFS= read -r f; do grep -q 'v1/traces' "$f" && ! grep -q OTEL_SDK_DISABLED "$f" && printf '%s\n' "$f"; done` prints nothing (lists `otel-span.ps1` today); runtime: with `OTEL_SDK_DISABLED=TRUE` a local listener receives 0 requests.

**TEL-PSH-03 (SHOULD).** Generate ids with `[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)` rendered as lowercase hex; never `Get-Random`, and never cut a span id from `[guid]::NewGuid()`. Such a root counts as random under `TEL-CI-03` and `TEL-SH-06` (flags `03`).
- Why: a GUID fixes the version nibble, leaving 60 random bits in a 16-hex cut; `Create()` avoids the .NET Core-only static `GetBytes` (5.1 UNVERIFIED) ([SP] §2.5).
- Verify: `git ls-files -z '*.ps1' '*.psm1' | xargs -0 -r grep -s -n -H -E 'Get-Random|NewGuid\(\)' | grep -E '^[^:]*:[0-9]+:.*(trace|span)'` prints nothing (`-H`: a one-file repo is checked too) (matches line text, not the file name; verified on a fixture named `otel-span.ps1`).

**TEL-PSH-04 (SHOULD).** When a script uses a .NET `ActivityListener`, dispose it before any in-process HTTP export.
- Why: `HttpClient` is itself an `ActivitySource` and re-entered the scriptblock: every export failed with `TypeInitializationException` until `Dispose()` (measured on pwsh 7.5.0) ([SP] §2.10).
- Verify (gate): the pwsh 7.5 export test with a listener ([SP] §2.10). Lint, listener files only, keyed to the listener variable: `git ls-files '*.ps1' '*.psm1' | while IFS= read -r f; do grep -q AddActivityListener "$f" && awk '/AddActivityListener\(\$[A-Za-z_]+\)/ {match($0,/AddActivityListener\(\$[A-Za-z_]+\)/); v=substr($0,RSTART+20,RLENGTH-21)} v && index($0, v".Dispose()") && !d {d=NR} /Invoke-(RestMethod|WebRequest)/ && !i {i=NR} END {if (i && (!d || d > i)) print FILENAME}' "$f"; done` prints nothing (fixture with an unrelated `$s.Dispose()` before the export and `$l.Dispose()` after it is listed; the compliant order is not).

**TEL-PSH-05 (SHOULD).** Do not use `potel` or `OtelCollector` for step context, and do not propose the .NET auto-instrumentation module for pwsh or for tracing script statements.
- Why: neither module reads `TRACEPARENT`; `potel` needs pwsh 7.4+; `OtelCollector` throws on a down collector and has no timeout; .NET auto-instrumentation supports Windows PowerShell 5.1 only and instruments .NET apps ([SP] §2.10).
- Verify: `git ls-files -z '*.ps1' '*.psd1' '*.yml' | xargs -0 -r grep -s -n -E 'Import-Module +(potel|OtelCollector)|Register-OpenTelemetryForCurrentSession'` prints nothing, or each hit links a recorded decision.

**TEL-PSH-06 (SHOULD).** A PowerShell telemetry receipt names the versions run (`pwsh` 7.x, `powershell.exe` 5.1.x) and never claims 5.1 coverage from a pwsh run; new code targets pwsh 7.6 LTS or 5.1.
- Why: 7.4 and 7.5 left support on 2026-11-10; 5.1 differs in body encoding, `>>` encoding and DiagnosticSource availability; the reference run covered 7.4.2 and 7.5.0 only ([SP] §2.10, §2.11).
- Verify (gate; per receipt, not repo-wide): `grep -s -E 'pwsh +7\.[0-9]+\.[0-9]+|powershell\.exe +5\.1\.[0-9]+' <receipt>` hits, where `<receipt>` is the file reporting the run (for the reference run: `telemetry-languages/lang-shell-powershell.md`; a PR's test log otherwise); a receipt whose text claims 5.1 coverage must hit `powershell\.exe +5\.1\.[0-9]+`.

`GITHUB_ENV` writes from 5.1 follow PS-ENC-10 unchanged; no `TEL-PSH` row restates it.

### Go (`TEL-GO`, wave 2)

The kill switch is not a Go row: the SDK ignores `OTEL_SDK_DISABLED` (matrix), and `TEL-USE-06` plus `TEL-CFG-04` already require the tool's own gate to decide before any provider exists. Queue sizing is `TEL-RUN-10`.

**TEL-GO-01 (MUST).** Keep `go.opentelemetry.io/otel`, `/sdk`, `/trace`, `/metric` and the `otlp*http` trace and metric exporters on one `v1.N.x` (v1.48.0 as of 2026-12); bump each 0.x module (`otlploghttp` v0.24.0, `contrib/propagators/envcar` v0.72.0, `contrib/bridges/otelslog` v0.21.0, `otelhttp` v0.72.0) on its own, with the carrier and black-hole tests re-run; import none of `otel/log/global`, `otel/bridge/opentracing`, `otel/bridge/opencensus`.
- Why: 1.48.0 moved `log/global` into a deprecated compatibility module, froze both bridges, and made an `http`/`https` endpoint scheme override `OTEL_EXPORTER_OTLP_INSECURE` (flagged breaking); the log exporter and bridges stay 0.x under a Stable status label ([GD] §1, Contested; spot-check).
- Verify: each prints nothing: `git ls-files '*go.mod' | while IFS= read -r f; do n=$(grep -s -o -E 'go\.opentelemetry\.io/otel(/sdk|/trace|/metric|/exporters/otlp/otlp(trace|metric)/otlp(trace|metric)http)? v1\.[0-9]+' "$f" | awk '{print $2}' | sort -u | wc -l); [ "$n" -gt 1 ] && printf '%s\n' "$f"; done` (compares minors only, so `v1.48.0` beside `v1.48.1` passes and `v1.47.0` beside `v1.48.0` is listed; fixtures confirm both); `git ls-files -z '*.go' | xargs -0 -r grep -s -n -E '"go\.opentelemetry\.io/otel/(log/global|bridge/(opentracing|opencensus))"'`.

**TEL-GO-02 (MUST).** `main` calls `run() error` and exits only after it returns; no function that built a provider or defers its shutdown calls `os.Exit` or `log.Fatal*`. Every provider's `Shutdown` takes one shared `context.WithTimeout` derived from the `TEL-RUN-01` deadline, never `context.Background()`.
- Why: deferred `tp.Shutdown` then `os.Exit(0)` or `log.Fatal` delivered 0 of 200, return-with-defer 200 ([GD] §4 P); `context.Background()` waited 2 x 10 s against a dead endpoint, a shared 1 s context returned in 1.07 s ([RT] TEL-RUN-01; Verdict 18 settles the [GD] conflict).
- Verify: enable go-critic in golangci-lint; its `exitAfterDefer` checker ("Detects calls to exit/fatal inside functions that use defer") is on by default ([go-critic](https://go-critic.com/overview.html#exitafterdefer)). Locator: `git ls-files '*.go' | while IFS= read -r f; do grep -q -E 'New(Tracer|Meter|Logger)Provider\(' "$f" && grep -s -n -H -E '(os\.Exit|log\.Fatal(f|ln)?)\(' "$f"; done` lists only lines in `func main` after `run()` returned (review list). `git ls-files -z '*.go' | xargs -0 -r grep -s -n -H -E '\.Shutdown\(context\.(Background|TODO)\(\)\)'` prints nothing; `git ls-files -z '*.go' | xargs -0 -r grep -s -n -H -E '\.Shutdown\([a-zA-Z_]+\)'` is a review list for where the context came from (`ctx := context.Background(); tp.Shutdown(ctx)` passes the first grep). go-critic `exitAfterDefer` and the `TEL-RUN-03` black-hole run are the gates.

**TEL-GO-03 (MUST).** Extract the caller's context once at startup with `envcar.Carrier{}` and inject per child into a copy of `os.Environ()` assigned to `cmd.Env`; never pass `os.Setenv` as `SetEnvFunc`, and never assign a `cmd.Env` literal that drops the inherited environment. Implements `TEL-CORR-01`, `-03`, `-05`, `-13`:

```go
prop := propagation.NewCompositeTextMapPropagator(propagation.TraceContext{}, propagation.Baggage{})
base := prop.Extract(context.Background(), &envcar.Carrier{})   // once; an absent or invalid value yields a root
ctx, span := tracer.Start(base, "run")
defer span.End()
cmd := exec.CommandContext(ctx, tool, args...)
env := os.Environ()                                              // inherit by default (TEL-CORR-05)
prop.Inject(ctx, &envcar.Carrier{SetEnvFunc: func(k, v string) { env = append(env, k+"="+v) }})
cmd.Env = env                                                    // os/exec keeps the last value of a duplicate key
```
- Why: with `TRACEPARENT` set and no extract the span got a new trace id; with the snippet, parent and child shared `0af7651916cd43dd8448eb211c80319c` and the child's parent was the parent's span ([GD] §6 P). The envcar doc "discourages" `os.Setenv` as `SetEnvFunc` (spot-check: not "forbids"); the ban rests on `TEL-CORR-03`'s measured race. The `exec.Cmd.Env` last-value rule is documented (spot-check confirmed), so the appended value wins over an inherited one.
- Verify: `git ls-files -z '*.go' | xargs -0 -r grep -s -n -E 'SetEnvFunc *:.*os\.Setenv|os\.Setenv\("(TRACEPARENT|TRACESTATE|BAGGAGE)"|\.Env *= *\[\]string\{'` prints nothing; `git ls-files -z '*.go' | xargs -0 -r grep -s -n -H -E 'Extract\(.*envcar\.Carrier'` lists one startup site per binary (review list; the earlier `[^)]*` form stopped at `context.Background()`'s `)` and never matched the snippet's own line); the `TEL-CORR-12` stub-child test passes.

**TEL-GO-04 (SHOULD).** Bridge `slog` to OTel with `otelslog` beside the stderr handler (GO-OBS-01, GO-CLI-03), log with the `*Context` methods (`InfoContext(ctx, …)`) wherever a span is active, and shut the `LoggerProvider` down in the same bounded exit path as the tracer provider.
- Why: an `InfoContext` record carried the active span's trace id (P); the handler takes its correlation from the `context.Context`, so a context-less call has nothing to correlate (not probed separately) ([GD] §7).
- Verify (review list, only in modules that import `otelslog`): `git ls-files -z '*.go' ':!:*_test.go' | xargs -0 -r grep -s -n -H -E '\.(Debug|Info|Warn|Error)\("'`; each hit in code that runs inside a span becomes a `*Context` call.

**TEL-GO-05 (CONSIDER; was SHOULD, lowered in the second review pass: upstream guidance, no Go-specific measurement).** A library imports only the `go.opentelemetry.io/otel`, `/trace` and `/metric` API packages, gets its tracer from `otel.Tracer("<import path>")` or an injected `trace.TracerProvider`, never imports `/sdk` or `/exporters`, and never calls `otel.Set*Provider`; the application sets providers once in one setup function.
- Why: the official guidance is "only install the OpenTelemetry API package" for a library; a library-side provider duplicates the pipeline and owns a lifecycle it cannot end ([GD] §8). GO-OBS-02/03 are the logging half of the same rule.
- Verify (review list): `git ls-files -z '*.go' ':!:*_test.go' | xargs -0 -r grep -s -l -E '"go\.opentelemetry\.io/otel/(sdk|exporters)|otel\.Set(Tracer|Meter|Logger)Provider\('` lists only the application's setup files.

### C#/.NET (`TEL-CS`, wave 2)

Already owned by catalog rows and not restated: a library uses in-box `ActivitySource` and `Meter` only (CS-OBS-13), one source per library (CS-OBS-17), null-safe tag writes (CS-OBS-19), listener-based span tests (CS-OBS-24), the child-environment clauses (CS-OBS-29, final text under Applied to the fleet).

**TEL-CS-01 (MUST).** Pin `OpenTelemetry`, `OpenTelemetry.Api` and `OpenTelemetry.Exporter.OpenTelemetryProtocol` to one exact version (1.21.0 as of 2026-12), never a floating `*` or a range; use a `-rc` (1.22.0-rc.1) only on an evaluation branch.
- Why: the three version together; 1.22.0-rc.1 changes what a CLI relies on: `ExportProcessorType.Simple` exports on a processor thread, so only `ForceFlush()` waits, and ambient baggage no longer flows out of awaited methods (`AllowUnsafeLegacyFlow` restores it for now) ([GD] §1; spot-check confirmed).
- Verify: `git ls-files -z '*.csproj' '*.props' '*.targets' | xargs -0 -r grep -s -n -H -E 'Include="OpenTelemetry(\.Api|\.Exporter\.OpenTelemetryProtocol)?"' | grep -v -E 'Version="\[?[0-9]+\.[0-9]+\.[0-9]+\]?"'` prints nothing, or only lines whose version sits in a child `<Version>1.21.0</Version>` element (review) (only the three named packages; NuGet's exact `[1.21.0]` form passes; under central package management run it over `Directory.Packages.props` only, because the project files then carry no version); the same hits piped to `grep -o -E 'Version="[^"]*"' | tr -d '[]' | sort -u` print one line. Fixture: `Version="*"` hits, `[1.21.0]` and an instrumentation package at another version do not.

**TEL-CS-02 (MUST).** The application registers every `ActivitySource` and `Meter` it means to export with `AddSource(name)`/`AddMeter(name)` (the exact literal, or a documented `Prefix.*` wildcard), and a test asserts that one activity from each source reaches an in-memory exporter.
- Why: an unregistered source returns `null` from `StartActivity` and exports nothing, with no error (P: 0 spans); this is the top silent failure of .NET setups ([GD] §2, §8). It is the application side of CS-OBS-17.
- Verify: `{ git ls-files -z '*.cs' | xargs -0 -r grep -s -h -o -E 'Add(Source|Meter)\("[^"]+"' | sed -E 's/.*\("/R /; s/"$//'; git ls-files -z '*.cs' | xargs -0 -r grep -s -h -o -E '(new (ActivitySource|Meter)|(ActivitySource|Meter) +[A-Za-z_]+ *= *new)\("[^"]+"' | sed -E 's/.*\("/N /; s/"$//'; } | awk '$1=="R" {r[$2]=1; next} {ok=0; for (p in r) if (p==$2 || (p ~ /\*$/ && index($2, substr(p,1,length(p)-1))==1)) ok=1; if (!ok) print $2}' | sort -u` prints nothing (prints each created source or meter name with no exact or `Prefix.*` registration; sees C# 9 target-typed `ActivitySource S = new("x")`; fixture: unregistered `x.y` printed, `a.b` registered exactly and `m.n` under `AddMeter("m.*")` not printed). Literal names only (CS-OBS-20 already requires literal keys); a name held in a constant is not seen. Gate: the in-memory-exporter test.

**TEL-CS-03 (MUST).** Hold the `TracerProvider`, `MeterProvider` and the OTel `LoggerFactory` in `using` and return the exit code from `Main`. Before any `Environment.Exit`, call `ForceFlush(ms)` with `ms` from the `TEL-RUN-01` deadline and treat `false` as lost data, never as a reason to change the exit code. Keep `BatchExportProcessorOptions.MaxQueueSize` at or above `MaxExportBatchSize` (512 by default).
- Why: .NET has no implicit flush at process end: `Environment.Exit(0)` without a flush and a plain return without `Dispose` each delivered 0 of 200; `Dispose()` and `ForceFlush(5000)` delivered 200; a queue below the batch size threw at `Build()` ([GD] §4 P). The getting-started page shows no flush ([GD] §2), and the SDK's flush default is `Timeout.Infinite` ([RT] Dated facts). Log records are lost the same way (not probed for logs).
- Verify: `git ls-files '*.cs' | while IFS= read -r f; do grep -q -E 'Environment\.Exit\(' "$f" && grep -q -E 'Create(Tracer|Meter)ProviderBuilder|AddOpenTelemetry' "$f" && ! grep -q 'ForceFlush(' "$f" && printf '%s\n' "$f"; done` prints nothing; `git ls-files -z '*.cs' | xargs -0 -r grep -s -n -E 'Sdk\.Create(Tracer|Meter)ProviderBuilder\(' | grep -v -E 'using '` prints nothing, or each hit is a host-owned provider (review). Gate: the `TEL-RUN-03` black-hole run.

**TEL-CS-04 (MUST).** Every `AddOtlpExporter` that sets `Endpoint` in code also sets `Protocol` (`OtlpExportProtocol.HttpProtobuf` for a `:4318` endpoint). Env-configured runs follow `TEL-CFG-02`.
- Why: the .NET exporter defaults to gRPC; with no protocol the HTTP port received 0 spans and the gRPC port 1 (P; README "The default is `OtlpExportProtocol.Grpc`", spot-check confirmed) ([GD] §5).
- Verify: `git ls-files '*.cs' | while IFS= read -r f; do grep -q 'AddOtlpExporter' "$f" && grep -q -E '\.Endpoint *=' "$f" && ! grep -q -E '\.Protocol *=' "$f" && printf '%s\n' "$f"; done` prints nothing.

**TEL-CS-05 (MUST).** Extract once at startup from `EnvironmentVariableCarrier.CurrentProcess` through `Propagators.DefaultTextMapPropagator`, start the root `Activity` with the extracted `ActivityContext`, and inject per child into a dictionary copied into `ProcessStartInfo.Environment`. Implements `TEL-CORR-01`, `-03`, `-13`; CS-OBS-29 owns the child-environment bans:

```csharp
var pc = Propagators.DefaultTextMapPropagator.Extract(default,
    EnvironmentVariableCarrier.CurrentProcess, (c, k) => EnvironmentVariableCarrier.Get(c, k));
using var run = Source.StartActivity("run", ActivityKind.Internal, pc.ActivityContext); // default context: new root
var env = new Dictionary<string, string?>();
Propagators.DefaultTextMapPropagator.Inject(new PropagationContext(run?.Context ?? default, Baggage.Current), env,
    (c, k, v) => EnvironmentVariableCarrier.Set(c, k, v));
foreach (var kv in env) psi.Environment[kv.Key] = kv.Value;                             // the child's copy only
```
- Why: no .NET 10 runtime component or SDK reads `TRACEPARENT`: `Activity.Current` stayed null and the span got a new trace id; `DistributedContextPropagator` is carrier-based; with the snippet, parent and child shared the caller's trace id ([GD] §6 P). `CurrentProcess` is a snapshot taken on first access, and `Set` writes only normalised keys ([GD] §6; spot-check).
- Verify: `git ls-files -z '*.cs' | xargs -0 -r grep -s -n -H -E 'EnvironmentVariableCarrier\.(CurrentProcess|Capture)'` lists one startup site per binary (review list); `git ls-files -z '*.cs' | xargs -0 -r grep -s -n -H -i -E -e '"(TRACEPARENT|TRACESTATE|BAGGAGE)"' -e 'Environment\[[^]]*(traceparent|tracestate|baggage|otel_service_name)' -e 'Environment\.Clear\(\)' -e 'SetEnvironmentVariable[[:space:]]*\([[:space:]]*"(TRACEPARENT|TRACESTATE|BAGGAGE|OTEL_EXPORTER_OTLP_[A-Za-z0-9_]*HEADERS)'` prints nothing (the portable form of the CS-OBS-29 `greps` line, which is `rg` in the catalog's own dialect; not run: no `.cs` file in the fleet); the `TEL-CORR-12` stub-child test passes.

**TEL-CS-06 (SHOULD).** Never set `OTEL_DOTNET_EXPERIMENTAL_OTLP_RETRY=disk` for a CLI or CI step. A service that sets it names a dedicated `OTEL_DOTNET_EXPERIMENTAL_OTLP_DISK_RETRY_DIRECTORY_PATH` and never sets `OTEL_DOTNET_EXPERIMENTAL_OTLP_DISK_RETRY_CHECK_PERMISSIONS=false`.
- Why: the feature is experimental, stored files are resent with the exporter's credentials, and its permission model changed in 1.21.0 and again in 1.22.0-rc.1 ([loss] rule 17, [GD] §1); interactive telemetry keeps no spool (`TEL-RUN-13`), and spools follow `TEL-RUN-14`/`-15`. The runtime group routed this row here.
- Verify: `git ls-files -z ':!:*.md' ':!:.agents' | xargs -0 -r grep -s -n -H -E 'DISK_RETRY_CHECK_PERMISSIONS["'"'"']?[ =:]+["'"'"']?false'` prints nothing; `git ls-files -z ':!:*.md' ':!:.agents' | xargs -0 -r grep -s -n -H -E 'OTEL_DOTNET_EXPERIMENTAL_OTLP_RETRY["'"'"']?[ =:]+["'"'"']?disk'` hits only service deployment files (review list). Both match the JSON form (`launchSettings.json`, `appsettings`; fixture hits).

### Java (`TEL-JAVA`, wave 2)

`OTEL_SDK_DISABLED` accepts only `true`/`TRUE` here as everywhere (`TEL-CFG-04`); the protocol default (SDK gRPC, agent `http/protobuf`) is `TEL-CFG-02`'s case; the experimental config-file name is banned by `TEL-CFG-08` (Java code reads `otel.config.file`, needs `opentelemetry-sdk-extension-declarative-config`, and expected `file_format` 1.2 at 1.68.0, [JVM] §4). JAVA-ERR-07 keeps `System.exit` out of libraries.

**TEL-JAVA-01 (MUST).** Import `io.opentelemetry:opentelemetry-bom` (1.68.0 as of 2026-12) and, for appenders and bridges, `opentelemetry-instrumentation-bom-alpha` (2.34.0-alpha); pin every `-alpha` artifact the BOM does not manage (`opentelemetry-api-incubator`, `opentelemetry-sdk-extension-declarative-config`) at the matching alpha version with a reason comment; reference none of `opentelemetry-exporter-jaeger`, `opentelemetry-exporter-zipkin`, `opentelemetry-extension-annotations` or the coordinate `io.opentelemetry:opentelemetry-semconv`.
- Why: the Zipkin exporter was deleted in 1.65.0; the Jaeger exporter stopped at 1.34.1 (2024-01), extension-annotations at 1.18.0 (2022-09) and the old semconv coordinate at 1.30.1-alpha (2023-09); semconv now lives at `io.opentelemetry.semconv:opentelemetry-semconv` 1.45.0 with `ServiceAttributes` ([JVM] §1, AI table; spot-check confirmed). The carrier is alpha and outside the BOM (`TEL-CORR-13`).
- Verify: `git ls-files -z '*pom.xml' '*build.gradle*' '*.toml' | xargs -0 -r grep -s -n -E 'opentelemetry-exporter-(jaeger|zipkin)|opentelemetry-extension-annotations|io\.opentelemetry:opentelemetry-semconv'` prints nothing; `git ls-files -z '*pom.xml' | xargs -0 -r grep -s -B2 '<artifactId>opentelemetry-semconv</artifactId>' | grep -F '<groupId>io.opentelemetry</groupId>'` prints nothing; `git ls-files -z '*pom.xml' '*build.gradle*' '*.toml' | xargs -0 -r grep -s -n -B1 -E 'opentelemetry-(api-incubator|sdk-extension-declarative-config)'` shows a literal `-alpha` version or the alpha BOM and a comment at each hit (review).

**TEL-JAVA-02 (SHOULD).** A CLI, build step or batch job initialises the SDK in code (`AutoConfiguredOpenTelemetrySdk.initialize()` once in `main`) and never attaches `opentelemetry-javaagent`; no process runs the agent and an in-code SDK together.
- Why: best-of-8 start was about 3.4 s with the agent against about 0.57 s for autoconfigure and 50 ms plain, on a heavily loaded host (read the ratios); `OTEL_SDK_DISABLED=true` kept the agent's cost, only `OTEL_JAVAAGENT_ENABLED=false` removed it; agent plus in-code SDK delivered 0 spans on `System.exit` (cause not investigated) ([JVM] §2, UNVERIFIED list).
- Verify: `git ls-files -z ':!:*.md' ':!:.agents' | xargs -0 -r grep -s -n -E -e '-javaagent:[^ ]*opentelemetry-javaagent' -e 'JAVA_TOOL_OPTIONS.*javaagent'` hits only service run files (review).

**TEL-JAVA-03 (MUST).** End a process that emitted telemetry by returning from `main` or by `System.exit`, after `sdk.shutdown().join(ms, TimeUnit.MILLISECONDS)` with `ms` from the `TEL-RUN-01` deadline and an exporter timeout set in milliseconds; never `Runtime.halt`. Keep the autoconfigure shutdown hook unless exactly one application hook replaces it (`disableShutdownHook()`), and that hook ends open spans, then closes the SDK.
- Why: `Runtime.halt` delivered 0 of 50; `disableShutdownHook()` without a close 0 of 50; a span ended in a second hook was lost in 8 of 8 runs because JVM hooks run concurrently; `close()` is `shutdown().join(10 s)` and discards the result, so it is neither the budget nor a delivery signal; a dead collector held exit 27.3 s at defaults (loaded host, cause unexplained) ([JVM] §3 P; spot-check).
- Verify: each prints nothing: `git ls-files -z '*.java' '*.kt' ':!:*/test/*' ':!:test/*' | xargs -0 -r grep -s -n -H -E '\.halt\('`; `git ls-files '*.java' '*.kt' | while IFS= read -r f; do grep -q 'disableShutdownHook' "$f" && ! grep -q -E '\.(close|shutdown)\(' "$f" && printf '%s\n' "$f"; done`; `git ls-files -z '*.java' '*.kt' | xargs -0 -r grep -s -H -c 'addShutdownHook' | grep -v -E ':(0|1)$'` (`-H` keeps `file:count` when one file is listed; more than one hook across files is a review item).

**TEL-JAVA-04 (MUST).** Extract once at startup from `System.getenv()` with `EnvironmentGetter` through `sdk.getPropagators()`, and inject per child only into `ProcessBuilder.environment()` with `EnvironmentSetter`. Implements `TEL-CORR-01`, `-03`, `-13`:

```java
TextMapPropagator prop = sdk.getPropagators().getTextMapPropagator();   // honours OTEL_PROPAGATORS under autoconfigure
Context parent = prop.extract(Context.root(), System.getenv(), EnvironmentGetter.getInstance());
Span s = tracer.spanBuilder("run").setParent(parent).startSpan();
try (Scope sc = s.makeCurrent()) {
  ProcessBuilder pb = new ProcessBuilder(cmd);
  prop.inject(Context.current(), pb.environment(), EnvironmentSetter.getInstance()); // this builder's copy
  pb.inheritIO().start().waitFor();
} finally { s.end(); }
```
- Why: neither SDK nor agent reads `TRACEPARENT` (agent trace id differed from the env value); extract plus inject joined one trace, no extract split it, an outer `-00` exported 0 spans under the default `parentbased_always_on`, lowercase `traceparent` and garbage were ignored ([JVM] §5 P). `System.getenv()` is immutable, so the builder's map is the supported copy.
- Verify: `git ls-files -z '*.java' '*.kt' | xargs -0 -r grep -s -n -H 'EnvironmentGetter'` lists only startup sites (review list); `git ls-files '*.java' '*.kt' | while IFS= read -r f; do grep -q 'EnvironmentSetter' "$f" && ! grep -q '\.environment()' "$f" && printf '%s\n' "$f"; done` prints nothing; the `TEL-CORR-12` stub-child test passes.

**TEL-JAVA-05 (MUST).** Hand work to another thread only through `Context.current().wrap(…)` or `Context.taskWrapping(executor)`, virtual threads and `newVirtualThreadPerTaskExecutor()` included.
- Why: a raw platform thread, a raw virtual thread and raw virtual and fixed-pool executors each started a new trace; the wrapped forms kept it (P, JDK 21.0.13) ([JVM] §7).
- Verify: `git ls-files -z '*.java' | xargs -0 -r grep -s -n -H -E 'newVirtualThreadPerTaskExecutor|Thread\.ofVirtual|new Thread\(|newFixedThreadPool|newCachedThreadPool|CompletableFuture\.(supply|run)Async' | grep -v -E 'taskWrapping|\.wrap\('` prints nothing in modules that depend on `opentelemetry-api` (approximate: a wrap on the next line is a false positive). Gate: an in-memory exporter test asserts the parent.

**TEL-JAVA-06 (SHOULD).** A Java tool's precedence page (`TEL-CFG-07`) names the hook behind each code-set value: `addPropertiesSupplier` (env and system properties beat it), `addPropertiesCustomizer` or `addResourceCustomizer` (they beat env), or a manual `OpenTelemetrySdk.builder()` (reads no env). Never write "env overrides code", or the reverse, for Java without naming the hook.
- Why: probed on 1.68.0: env beat the supplier, both customizers beat env, `-D` beat env, and the manual builder never reads `ConfigProperties` ([JVM] §4 P). Refines `TEL-CFG-07`'s one-line Java exception.
- Verify: reading heuristic on the precedence page; a test sets env and the code value and asserts the documented winner.

**TEL-JAVA-07 (SHOULD).** Never log, stamp or export a trace id from `getSpanContext().getTraceId()` without `isValid()`; with `OTEL_TRACES_EXPORTER=none` (an off source, `TEL-CFG-05`) SDK 1.68.0 returns all-zero ids.
- Why: every `getTraceId()` read `00000000000000000000000000000000` with the exporter `none`, and that made the first context probe a false positive ([JVM] §4, §7 P). An all-zero id is invalid W3C ([W3C](https://www.w3.org/TR/trace-context-2/)). Verdict 19 explains why `none` stays honoured.
- Verify: `git ls-files '*.java' '*.kt' | while IFS= read -r f; do grep -q 'getTraceId()' "$f" && ! grep -q 'isValid()' "$f" && printf '%s\n' "$f"; done` prints nothing (file-level: a file reading a trace id must call `isValid()`; that each read is guarded is review); a run with `OTEL_TRACES_EXPORTER=none` prints no `00000000000000000000000000000000`.

### Kotlin (`TEL-KT`, wave 2)

JVM Kotlin uses the Java SDK, so every `TEL-JAVA` row applies; these are the Kotlin additions.

**TEL-KT-01 (MUST).** Add `Context.current().asContextElement()` (`opentelemetry-extension-kotlin`) to every `launch`, `async` and `withContext` that switches dispatcher, and never hold a `Scope` from `makeCurrent()` across a suspension point.
- Why: `launch(Dispatchers.Default)` and `withContext(Dispatchers.IO)` each started a new trace; with the element both kept it, also across `delay` (P, kotlinx-coroutines 1.10.2) ([JVM] §8).
- Verify: `git ls-files -z '*.kt' | xargs -0 -r grep -s -n -H -E '(launch|async|withContext)\(.*Dispatchers\.' | grep -v 'asContextElement'` prints nothing (sees `launch(CoroutineName("x") + Dispatchers.IO)`; approximate: a dispatcher held in a variable is not seen). Gate: an in-memory exporter test asserts the parent.

**TEL-KT-02 (SHOULD).** Build with Kotlin 2.4 or newer when depending on `opentelemetry-extension-kotlin` 1.68.0; never downgrade the extension to suit an older compiler.
- Why: the 1.68.0 jar carries Kotlin metadata 2.4.0 and pulls `kotlin-stdlib` 2.4.21; kotlinc 2.2.20 failed ("incompatible version of Kotlin", then `unresolved reference 'asContextElement'`), 2.5.0 compiled (observed; not re-checked by the spot-check) ([JVM] §8).
- Verify: `git ls-files -z '*build.gradle.kts' '*libs.versions.toml' '*pom.xml' | xargs -0 -r grep -s -n -H -E 'kotlin[^ ]*\)? +version +"2\.[0-3]\.[0-9]+|^[[:space:]]*kotlin[-_a-z]* *= *"2\.[0-3]\.[0-9]+|org\.jetbrains\.kotlin[^ ]*:2\.[0-3]\.[0-9]+'` has no hit in a build that uses the extension (covers `kotlin("jvm") version "x"`, `id("org.jetbrains.kotlin.jvm") version "x"` and the TOML form; fixture: all three hit). A `pom.xml` `<kotlin.version>` property is not seen: review.

**TEL-KT-03 (SHOULD).** A JVM-only Kotlin tool or service uses the Java SDK. Adopt the KMP project `opentelemetry-kotlin` (0.11.0, pre-1.0, as of 2026-12) only for a non-JVM target, pinned exactly with an upgrade budget, and in production only on its Tier 1 targets (JVM, Android).
- Why: each 0.x release broke the API (0.11.0 removed `ContextFactory`, renamed `Baggage.set()` to `put()` and dropped `core`); the README's Tier 2 (iOS, JS, Linux) note reads "Compiles"; the opentelemetry.io Kotlin page marks all signals Development; its exit behaviour is UNVERIFIED ([JVM] §8; spot-check: no tvOS in Tier 2).
- Verify (review list): `git ls-files -z '*.kts' '*.toml' | xargs -0 -r grep -s -n -H -E 'io\.opentelemetry\.kotlin'` hits carry an exact version and a comment.

### Swift (`TEL-SW`, wave 2)

`opentelemetry-swift` reads only `OTEL_RESOURCE_ATTRIBUTES` and `OTEL_EXPORTER_OTLP_HEADERS`, so a tool on it configures endpoint, timeout, sampler and kill switch in code; the kill switch is the tool gate's job anyway (`TEL-USE-06`, `TEL-CFG-04`).

**TEL-SW-01 (MUST).** Pick one OTel package per binary: `swift-otel` (product `OTel`, `exact: "1.6.1"` in a CLI) for server-side and Linux Swift; `opentelemetry-swift` only when the OTel API itself or Apple-platform instrumentation is required. Never import both, and never add `opentelemetry-swift-core` beside `opentelemetry-swift` 3.x. While 3.0.0 is a pre-release, production uses 2.6.0 (as of 2026-12).
- Why: swift-otel "does not provide an OTel instrumentation API, or general-purpose OTel SDK" and installs the swift-log, swift-metrics and swift-distributed-tracing backends, so the two compete for the same globals; 3.0.0 (pre-release, 2026-11-27) folded the core repo back and moved integrations behind package traits, none on by default ([SC] §1-§2; spot-check confirmed).
- Verify: each prints nothing: `git ls-files '*.swift' | while IFS= read -r f; do grep -q -E '^import OpenTelemetry(Sdk|Api)' "$f" && grep -q -E '^import OTel *$' "$f" && printf '%s\n' "$f"; done`; `git ls-files -z '*Package.swift' '*Package.resolved' | xargs -0 -r grep -s -n 'opentelemetry-swift-core'` where `opentelemetry-swift` is 3.x. Target-level mixing is a `Package.swift` review item.

**TEL-SW-02 (MUST).** Run the service `OTel.bootstrap` returns (in the application's `ServiceGroup`; in a CLI as a task-group child) and, before the process exits, call `triggerGracefulShutdown()` and await the group, inside the `TEL-RUN-01` deadline. Never `exit()`, `fatalError()` or cancel that task between the work and the await.
- Why: `exit(0)` and task cancellation delivered 0 of 20, also with a 100 ms batch delay; the graceful path delivered 20 of 20 in 151 ms; the flush runs only in the graceful-shutdown handler, with no `atexit` path; against a dead endpoint the graceful path blocked 10.1 s, so the bound must sit outside it ([SC] §4 P, §5).
- Verify: `git ls-files '*.swift' | while IFS= read -r f; do grep -q 'OTel\.bootstrap' "$f" && ! grep -q -E 'triggerGracefulShutdown|ServiceGroup' "$f" && printf '%s\n' "$f"; done` prints nothing. Gates: a file-collector smoke test asserts landed count equals emitted count, and the `TEL-RUN-03` black-hole run.

**TEL-SW-03 (MUST).** Write every `OTEL_*` duration a Swift process reads as an integer count of milliseconds (`OTEL_EXPORTER_OTLP_TIMEOUT=2000`), never with a suffix, and expect the environment to override code.
- Why: swift-otel parses an `Int` and applies `.milliseconds`; `2s` was rejected with a warning and the 10 s default applied (10,137 ms, P); `bootstrap` applies environment overrides after the code configuration (log line `previous_value=… new_value=…`, P) ([SC] §4, §7; spot-check confirmed). Env-wins is `TEL-CFG-07`'s second exception (Verdict 17).
- Verify: `git ls-files -z '*.yml' '*.yaml' '*.sh' '*.env' '*.json' | xargs -0 -r grep -s -n -H -E 'OTEL_[A-Z_]*(TIMEOUT|DELAY|INTERVAL)["'"'"']?[=:][[:space:]]*["'"'"']?[0-9]+[a-z]+'` prints nothing in a repository with Swift tools (quoted-key JSON form included).

**TEL-SW-04 (SHOULD).** Call `OTel.bootstrap` once, only in the executable target, after the `TEL-USE` gate has armed telemetry. A CLI that owns `LoggingSystem` (SW-CLI-15) sets `config.logs.enabled = false` and calls `OTel.bootstrap(configuration:environment:)` with a copy of the environment that has no `OTEL_SDK_DISABLED` key (the gate has already read it).
- Why: a second `LoggingSystem.bootstrap` traps (exit 132, SW-CLI-15), and the bootstrap doc comment says bootstrapping twice "will result in a fatal error". swift-otel 1.6.1 applies `OTEL_SDK_DISABLED` to each signal's `disabled` flag after the code configuration and parses `false` and the empty string as `false`, so `OTEL_SDK_DISABLED=false` (or `=`) re-enables the logs signal the code turned off and bootstraps `LoggingSystem` a second time ([F] tag 1.6.1: `OTel+Bootstrap.swift:124-158`, `OTel+Configuration+EnvironmentOverrides.swift:17-19`, `OTel+Configuration+EnvironmentVariableRepresentable.swift:27-38,88-96`). Source-read; the end-to-end trap is not probed, hence SHOULD. Libraries never bootstrap (SW-API-07).
- Verify: `git ls-files -z '*.swift' | xargs -0 -r grep -s -n -E '(LoggingSystem|MetricsSystem|InstrumentationSystem|OTel)\.bootstrap'` hits only the executable target's entry files; `git ls-files -z '*.swift' | xargs -0 -r grep -s -n -E 'OTel\.bootstrap\((configuration: *[A-Za-z_.]+)? *\)'` prints nothing in a CLI that bootstraps `LoggingSystem` (that form reads the live environment); runtime: `OTEL_SDK_DISABLED=false <tool> --version` exits with the tool's normal code, not 132.

**TEL-SW-05 (SHOULD).** A Swift CLI sets `config.diagnosticLogLevel = .error` (or `OTEL_LOG_LEVEL=error` in its own launcher), so a successful run writes nothing to stderr.
- Why: the default `.info` diagnostic logger wrote bootstrap lines to stderr on every run (P) ([SC] §5, §7); `TEL-RUN-03` allows telemetry output on stderr only under the debug switch.
- Verify (gate, runtime): with a live collector, `<tool> >out.txt 2>err.txt; test ! -s err.txt` succeeds.

**TEL-SW-06 (MUST).** Read `TRACEPARENT`, `TRACESTATE` and `BAGGAGE` once at startup, after `OTel.bootstrap`, and extract them through `InstrumentationSystem.instrument` with a dictionary keyed by the lowercase header names; inject per child into a dictionary, upper-case its keys into a copy of the environment, and assign that copy to `Process.environment`. Never `setenv`/`putenv`. Implements `TEL-CORR-01`, `-03`, `-04`:

```swift
struct DictExtractor: Extractor { func extract(key: String, from c: [String: String]) -> String? { c[key] } }
struct DictInjector: Injector { func inject(_ v: String, forKey k: String, into c: inout [String: String]) { c[k] = v } }
let env = ProcessInfo.processInfo.environment                       // read once
var inbound: [String: String] = [:]
for k in ["TRACEPARENT", "TRACESTATE", "BAGGAGE"] { if let v = env[k] { inbound[k.lowercased()] = v } }
var ctx = ServiceContext.topLevel
InstrumentationSystem.instrument.extract(inbound, into: &ctx, using: DictExtractor())
try await ServiceContext.withValue(ctx) { try await withSpan("run") { _ in
    var out: [String: String] = [:]
    InstrumentationSystem.instrument.inject(ServiceContext.current ?? .topLevel, into: &out, using: DictInjector())
    var childEnv = env
    for (k, v) in out { childEnv[k.uppercased()] = v }              // env keys are upper case (TEL-CORR-04)
    let p = Process(); p.executableURL = exe; p.environment = childEnv; try p.run(); p.waitUntilExit()
} }
```
- Why: neither Swift package ships an env carrier; the swift-otel propagator reads the lowercase header key; the one-key form of this snippet joined parent, child and grandchild on one trace with correct parents ([SC] §8 P). The `TRACESTATE` and `BAGGAGE` lines extend the probed form and are not probed. `ServiceContext` is task-local: spans inside `withValue` keep the parent across `await` and child tasks, `Task.detached` loses it.
- Verify: `git ls-files -z '*.swift' | xargs -0 -r grep -s -n -E '(setenv|putenv)\(|env\["traceparent"\]'` prints nothing; the `TEL-CORR-12` stub-child test passes.

### C++ (`TEL-CPP`, wave 2)

**TEL-CPP-01 (MUST).** Build the providers inside a `try` in `main` and construct one RAII guard right after, whose `noexcept` destructor calls `ForceFlush(t)` then `Shutdown(t)` on each provider with `t` from the `TEL-RUN-01` deadline. Never call `Shutdown()` or `ForceFlush()` without a timeout, and never `std::_Exit` or `std::quick_exit` in a traced tool.
- Why: the default timeout is `microseconds::max()`; `std::_Exit(0)` delivered 0 of 20, while `return` and `std::exit` delivered 20 only through static destruction, whose order across translation units is unspecified; 1.30.0 removed `noexcept` from provider constructors, so construction can throw ([SC] §4 P, §6, §11; spot-check confirmed).
- Verify: each prints nothing: `git ls-files '*.cc' '*.cpp' '*.cxx' '*.h' '*.hpp' | while IFS= read -r f; do grep -q 'opentelemetry/' "$f" && grep -s -n -H -E '(->|\.)(Shutdown|ForceFlush)\(\)' "$f"; done` (only files that include OpenTelemetry headers; another object's `Shutdown()` in such a file is still listed: review); `git ls-files -z '*.cc' '*.cpp' '*.cxx' | xargs -0 -r grep -s -n -E '(_Exit|quick_exit)\('` in a traced tool. `clang-tidy -checks='-*,bugprone-exception-escape' <file with main and the guard>` is clean.

**TEL-CPP-02 (SHOULD).** Install providers with `opentelemetry::sdk::trace::Provider::SetTracerProvider` (and the `sdk::metrics`, `sdk::logs` setters), never the API-level `opentelemetry::trace::Provider::SetTracerProvider`; the tool still gates first (`TEL-USE-06`).
- Why: only the SDK-level setter checks `OTEL_SDK_DISABLED` (0 of 20 delivered through it, P; the API setter bypasses it, source); the official exporters page shows the API setter, so tutorials teach the bypass ([SC] §6-§7; spot-check confirmed).
- Verify: `git ls-files -z '*.cc' '*.cpp' '*.cxx' '*.h' '*.hpp' | xargs -0 -r grep -s -n -E 'Provider::Set(Tracer|Meter|Logger)Provider' | grep -v -E 'sdk::(trace|metrics|logs)::Provider'` prints nothing (a namespace alias is a false positive: review).

**TEL-CPP-03 (MUST).** Build the sampler and propagator in code. A CI tool passes `ParentBasedSamplerFactory::Create(AlwaysOnSamplerFactory::Create())` to `TracerProviderFactory::Create`, and extracts through a `CompositePropagator` of `HttpTraceContext` and `baggage::propagation::BaggagePropagator`. Never document `OTEL_TRACES_SAMPLER`, `OTEL_PROPAGATORS` or `OTEL_TRACES_EXPORTER` as working for a C++ tool.
- Why: the one-argument `TracerProviderFactory::Create(processor)` installs `AlwaysOn`, which ignores an inherited unsampled flag and breaks `TEL-CI-08`; the SDK reads none of the three variables (source; spot-check confirmed) ([SC] §6-§7). The factory, composite and baggage types exist at v1.30.0 ([F] headers `parent_factory.h:26`, `composite_propagator.h:18`, `baggage_propagator.h:23`); neither call was run.
- Verify (review list): `git ls-files -z '*.cc' '*.cpp' '*.cxx' | xargs -0 -r grep -s -n -H -E 'TracerProviderFactory::Create\('`: each call passes a sampler; test: an inherited `TRACEPARENT` ending `-00` exports 0 spans.

**TEL-CPP-04 (MUST).** Consume opentelemetry-cpp 1.27 or newer (1.30.0 as of 2026-12, from vcpkg, the Bazel Central Registry or a CMake source build); never the ConanCenter recipe while it is at 1.26.0 or older.
- Why: up to 1.26.0 a unitless `OTEL_EXPORTER_OTLP_TIMEOUT` meant seconds, afterwards milliseconds (source comment, spot-check confirmed), so a shared `2000` waits 2000 s on 1.26.0; ConanCenter sits four minors behind ([SC] §2, §7, §10).
- Verify: `git ls-files -z '*conanfile*' '*MODULE.bazel' '*vcpkg.json' | xargs -0 -r grep -s -n -E 'opentelemetry-cpp' | grep -E '(/|version[^0-9]*)1\.(1?[0-9]|2[0-6])\.'` prints nothing; any `opentelemetry-cpp` hit in a conanfile is a review item.

**TEL-CPP-05 (MUST).** Extract once at startup with a default-constructed `opentelemetry::context::propagation::EnvironmentCarrier`; inject through a carrier built on a `std::shared_ptr<std::map<std::string, std::string>>`, merge the map over a copy of `environ`, and pass that block to `posix_spawn`, `execve` or `CreateProcess`. Never `setenv`, `putenv` or `_putenv` to propagate. Implements `TEL-CORR-01`, `-03`:

```cpp
opentelemetry::context::propagation::EnvironmentCarrier in;          // Get() reads getenv once per key and caches
auto parent_ctx = prop.Extract(in, opentelemetry::context::RuntimeContext::GetCurrent());
opentelemetry::trace::StartSpanOptions so; so.parent = parent_ctx;
auto span = tracer->StartSpan("run", {}, so);                       // prop: the composite of TEL-CPP-03
auto m = std::make_shared<std::map<std::string, std::string>>();
opentelemetry::context::propagation::EnvironmentCarrier out(m);     // Set() writes normalised keys into *m
prop.Inject(out, opentelemetry::trace::SetSpan(parent_ctx, span));
// copy environ into a map, overlay *m, build envp, posix_spawn(..., envp)
```
- Why: the header-only carrier is in the 1.30.0 API (first release not established); nothing calls it for you; the probe's child shared the parent's trace id with the parent's span as parent ([SC] §8 P). A default-constructed carrier's `Set()` is a no-op, hence the map form for injection.
- Verify: `git ls-files -z '*.cc' '*.cpp' '*.cxx' '*.h' '*.hpp' | xargs -0 -r grep -s -n -E '(setenv|putenv|_putenv)\(.*(TRACEPARENT|TRACESTATE|BAGGAGE|traceparent)'` prints nothing; the `TEL-CORR-12` stub-child test passes.

**TEL-CPP-06 (MUST).** Never `fork()` a process that holds a live provider and then trace in the child: spawn with `posix_spawn`, or `fork` followed at once by `exec*`, and let the new program set up its own telemetry.
- Why: spans created in the child through the inherited provider never arrived; building a new provider in the child hung until a 20 s `timeout` killed it; the SDK's only `pthread_atfork` handler reseeds the random generator, and the batch worker thread does not exist in the child ([SC] §11 P).
- Verify (review list): `git ls-files -z '*.cc' '*.cpp' '*.cxx' | xargs -0 -r grep -s -n -H -A5 -E '(^|[^_[:alnum:]])fork\(\)'` is a review list: each child branch reaches `exec*` before any telemetry call. Gate: a fork test under `timeout 10` finishes.

**TEL-CPP-07 (SHOULD).** A library links only `opentelemetry-cpp::api` and never calls a provider setter or a `*Factory::Create`, nor reads `OTEL_*`. On Windows the SDK is one DLL (`OTELCPP_BUILD_DLL`; consumers define `OPENTELEMETRY_BUILD_IMPORT_DLL`).
- Why: API singletons carry default visibility (`OPENTELEMETRY_API_SINGLETON`), so an API-only shared library built even with `-fvisibility=hidden` used the application's provider (P, Linux/GCC); ABI stability covers the API, not SDK interfaces; two static SDK copies in two DLLs would give two providers (not run) ([SC] §9-§10).
- Verify (review list): `git ls-files -z '*CMakeLists.txt' '*.cmake' | xargs -0 -r grep -s -n -H -E 'opentelemetry-cpp::(trace|metrics|logs|otlp|sdk|ext)|opentelemetry_(trace|exporter)'` hits only executable targets; `git ls-files -z '*.cc' '*.cpp' '*.h' '*.hpp' | xargs -0 -r grep -s -l -E 'SetTracerProvider|TracerProviderFactory'` lists only the application's setup files.

**TEL-CPP-08 (SHOULD).** Rebuild every API-consuming target when bumping opentelemetry-cpp (the SDK version is part of the CI cache key), and write the `OTELCPP_WITH_*` option names in build files.
- Why: 1.30.0 says "Applications must recompile to receive the header-only baggage fix", and the NoopTracer parent fix is header-only too; bare `WITH_*` names are legacy aliases, and 1.30.0 removed `WITH_OTLP_RETRY_PREVIEW` and `WITH_OTLP_GRPC_SSL_MTLS_PREVIEW` ([SC] §10; spot-check confirmed).
- Verify: `git ls-files -z '*CMakeLists.txt' '*.cmake' '*CMakePresets.json' '*.yml' '*.yaml' | xargs -0 -r grep -s -n -E -e '-DWITH_(OTLP|ABI|STL)' -e '"WITH_(OTLP|ABI|STL)'` prints nothing; reading heuristic: a version-bump change also changes the cache key.

**TEL-CPP-09 (SHOULD).** A CLI with a stderr contract installs a handler with `opentelemetry::sdk::common::internal_log::GlobalLogHandler::SetLogHandler` that forwards SDK diagnostics to the tool's logger at debug level.
- Why: a failed export printed `[Error] File: …otlp_http_exporter.cc:349 [OTLP TRACE HTTP Exporter] ERROR: Export 20 trace span(s) error: 1` on stderr with exit 0 (P) ([SC] §4); `TEL-RUN-03` allows stderr output only under the debug switch. The setter exists at v1.30.0 ([F] `global_log_handler.h:114`); a handler's effect was not exercised.
- Verify (gate, runtime): dead-endpoint run: `<tool> >/dev/null 2>err.txt; grep -c -F '[Error] File:' err.txt` prints 0.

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
| Go `otel` core | v1.48.0 | https://api.github.com/repos/open-telemetry/opentelemetry-go/releases/latest | 2026-12-03 |
| Go 1.48.0 changes | `log/global` moved to a deprecated module; `bridge/opentracing`, `bridge/opencensus` deprecated; endpoint scheme overrides `OTEL_EXPORTER_OTLP_INSECURE` (breaking) | same | 2026-12-03 |
| Go contrib 0.x modules | `envcar`, `otelhttp` v0.72.0, `otelslog` v0.21.0; pkg.go.dev says v0.72.0 is not the latest of its module (re-check) | https://pkg.go.dev/go.opentelemetry.io/contrib/propagators/envcar | 2026-10-02 |
| Go `otlploghttp` | v0.24.0; not the latest of its module per pkg.go.dev (re-check) | https://pkg.go.dev/go.opentelemetry.io/otel/exporters/otlp/otlplog/otlploghttp | 2026-12-03 |
| Go `OTEL_SDK_DISABLED` | ignored (probed); compliance matrix `-` | https://github.com/open-telemetry/opentelemetry-specification/blob/main/spec-compliance-matrix.md | 2026-12-04 (read) |
| go-critic `exitAfterDefer` | enabled by default | https://go-critic.com/overview.html#exitafterdefer | 2026-12-04 (read) |
| .NET OpenTelemetry | 1.21.0 (2026-11-11); 1.22.0-rc.1 pre-release (2026-12-02) | https://api.github.com/repos/open-telemetry/opentelemetry-dotnet/releases?per_page=6 | 2026-12-02 |
| .NET 1.22.0-rc.1 pending changes | `Simple` processor exports on a processor thread; baggage isolated per execution context (`AllowUnsafeLegacyFlow`) | same | 2026-12-02 |
| .NET OTLP exporter defaults | protocol gRPC; setters beat env; the README gives no unit or default for `OTEL_EXPORTER_OTLP_TIMEOUT` (the spec says ms, 10000) | https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md | 2026-12-04 (read) |
| .NET env carrier | `EnvironmentVariableCarrier` in `OpenTelemetry.Api` 1.21.0; `CurrentProcess` snapshot on first access | https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Api/Context/Propagation/EnvironmentVariableCarrier.cs | 2026-12-04 (read) |
| Java SDK and agent | `opentelemetry-bom` 1.68.0 (2026-11-06); javaagent and instrumentation BOM 2.34.0 (2026-11-19) | https://repo1.maven.org/maven2/io/opentelemetry/opentelemetry-sdk/maven-metadata.xml | 2026-11-19 |
| Java defaults | SDK protocol gRPC, agent `http/protobuf`; timeout ms, default 10000; BSP queue 2048, batch 512, delay 5000 ms; builder exporter timeout 30 s | https://opentelemetry.io/docs/languages/java/configuration/ ; https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/sdk/trace/src/main/java/io/opentelemetry/sdk/trace/export/BatchSpanProcessorBuilder.java | 2026-12-04 (read) |
| Java shutdown hook | autoconfigure registers it by default; it runs `close()` = `shutdown().join(10, SECONDS)` and discards the result | https://github.com/open-telemetry/opentelemetry-java/blob/v1.68.0/sdk-extensions/autoconfigure/src/main/java/io/opentelemetry/sdk/autoconfigure/AutoConfiguredOpenTelemetrySdkBuilder.java | 2026-11-06 |
| Java declarative config | code reads `otel.config.file`; docs still name `otel.experimental.config.file`; `file_format` 1.2 expected at 1.68.0 | same, and the configuration docs | 2026-12-04 (read) |
| Java removed or frozen artifacts | Zipkin exporter deleted 1.65.0; Jaeger exporter 1.34.1 (2024-01); extension-annotations 1.18.0 (2022-09); `io.opentelemetry:opentelemetry-semconv` 1.30.1-alpha (2023-09) | https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/CHANGELOG.md | 2026-12-04 (read) |
| Kotlin extension | `opentelemetry-extension-kotlin` 1.68.0 carries Kotlin metadata 2.4.0 | https://repo1.maven.org/maven2/io/opentelemetry/opentelemetry-extension-kotlin/maven-metadata.xml | 2026-11-06 |
| KMP `opentelemetry-kotlin` | 0.11.0, pre-1.0; Tier 1 JVM and Android | https://github.com/open-telemetry/opentelemetry-kotlin/releases | 2026-11-27 |
| swift-otel | 1.6.1, tools 6.2; integer-ms durations; env overrides code; `OTEL_SDK_DISABLED=false` re-enables signals | https://github.com/swift-otel/swift-otel/releases/tag/1.6.1 | 2026-11-19 |
| opentelemetry-swift | 3.0.0 pre-release (2026-11-27); 2.6.0 latest release (2026-10-01); core repo deprecated | https://github.com/open-telemetry/opentelemetry-swift/releases/tag/3.0.0 | 2026-11-27 |
| Swift status page | Traces Stable, Metrics and Logs Development (the README claims all stable) | https://opentelemetry.io/docs/languages/swift/ | 2026-12-04 (read) |
| opentelemetry-cpp | 1.30.0; vcpkg and BCR 1.30.0; ConanCenter 1.26.0 | https://github.com/open-telemetry/opentelemetry-cpp/releases/tag/v1.30.0 ; https://conan.io/center/recipes/opentelemetry-cpp | 2026-10-22 (release), 2026-12-04 (Conan read) |
| C++ timeout unit | unitless = ms after 1.26.0 (seconds up to 1.26.0); suffixes `ns us ms s m h`; `0` rejected | https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/v1.30.0/sdk/src/common/env_variables.cc | 2026-10-22 |
| C++ defaults | sampler `AlwaysOn`; `OTEL_TRACES_SAMPLER`, `OTEL_PROPAGATORS`, `OTEL_TRACES_EXPORTER` not read; `Shutdown`/`ForceFlush` timeout `microseconds::max()` | https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/v1.30.0/sdk/src/trace/tracer_provider_factory.cc | 2026-10-22 |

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
| TEL-RS-11 OBS-12 gate | ocx and grim satisfied on ADR and pin test (corrected awk check: 0 hits on both, 2026-12-04); black-hole exit test not audited; catalog **conflicts** | ocx manifests cite `adr_otel_telemetry.md`; grim `Cargo.toml:127-131` cites `adr_otel_usage_telemetry.md` "for the exemption conditions this block is pinned to" (read 2026-12-04); catalog OBS-12 (`docs-and-tracing.md:133`) still bans what both ship ([cat] §1B) |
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
| TEL-RS-05 (amended, wave 2) | satisfied | the abort profiles (ocx `shim`, `Cargo.toml:60`; grim `hook`, `Cargo.toml:195`) build never-send binaries, and no hook flushes ([RT] Applied to the fleet, [fleet] §5) |
| TEL-GO-*, TEL-CS-*, TEL-JAVA-*, TEL-KT-*, TEL-SW-*, TEL-CPP-* | not applicable; new commitment for any adopter | no Go, C#, Java, Kotlin, Swift or C++ code in the 20 repos ([fleet] headline; map scout conflict 22: the SDK hops are `ocx_sdkgen`, Rust, and `ocx-mirror-sdk`, Python) |
| Catalog CS-OBS-29 | **conflicts** (it forbids the injection `TEL-CORR-05` allows) | `skills/csharp-quality-reference/observability.md:147` (read 2026-12-04: "Do not inject … and do not forward or scrub it") ([cat] §1B); replace with the final row below |
| Catalog GO-OBS gap note | **stale** | `skills/go-quality-reference/observability.md:51-52` says OpenTelemetry "has no rule yet" (read 2026-12-04); point it at `TEL-GO` |
| Catalog SW-CLI-15, SW-API-07 | consistent; one new hazard | SW-CLI-15 (`swift-quality-reference/cli-contract.md:135`) owns the single `LoggingSystem.bootstrap` and records the exit-132 trap; `TEL-SW-04` stops swift-otel from making a second one |
| Catalog CS-OBS-13, -17, -19, -24; GO-OBS-01..03; JAVA-ERR-07 | keep, cited | library API-only (.NET), one source per library, null-safe tags, listener tests; slog discipline; no `System.exit` in libraries ([cat] rows) |

#### CS-OBS-29: final row

The correlation group's replacement row stands, with three wave-2 amendments: the
rationale names the .NET probe, the rule bans `psi.Environment.Clear()` and writing
the wrapper's own `OTEL_SERVICE_NAME` (both are `TEL-CORR-05` clauses the C# row
had left out), and the `greps` line gains the two matching patterns. The
language-neutral rule is `TEL-CORR-05` unchanged (Verdict 21).

```text
| CS-OBS-29 | Inherit the caller's trace context: never remove `TRACEPARENT`, `TRACESTATE` or `BAGGAGE` from `psi.Environment`, never call `psi.Environment.Clear()`, and never write them unless the wrapped tool's documentation at the pinned version says it reads them. When it does, inject `Activity.Current` through `Propagators.DefaultTextMapPropagator` with `EnvironmentVariableCarrier.Set` into `psi.Environment` only, never with `Environment.SetEnvironmentVariable`. Never write the wrapper's own `OTEL_SERVICE_NAME` or any `OTEL_EXPORTER_OTLP_*HEADERS` into the child. The language-neutral rule is `TEL-CORR-05` (`telemetry-quality`); extraction is `TEL-CS-05`. | No SDK reads `TRACEPARENT` unless the tool calls its extractor (probed on Python 1.45.3, Node env-carrier 0.302.0 and `OpenTelemetry` 1.21.0 on .NET 10, where `Activity.Current` stayed null; 2026-12-04), so injection into a tool that reads none is dead data. Removal breaks a tool that does read it. A process-wide `SetEnvironmentVariable` races concurrent spawns: 1793 and 1958 of 4000 children saw the other thread's value (Python 3.14.10). `ocx` 0.6.8 reads no trace context (re-checked 2026-11-27). As of 2026-12-04 the env-carrier spec is Stable (1.63.0, 2026-11-23), and `OpenTelemetry.Api` 1.21.0 ships `EnvironmentVariableCarrier` as stable. | `greps` line CS-OBS-29 prints nothing. A fake-CLI test with `TRACEPARENT=00-<32 hex>-<16 hex>-01` and `BAGGAGE=k=v` in the caller's environment asserts the child receives both byte-identical and sees the caller's `OTEL_SERVICE_NAME`. Watched red (measured 2026-10-11): `psi.Environment["TRACEPARENT"]` hit; `Activity.Baggage` and `context.Baggage` uses passed. | MUST |
```

`greps` line `:88` becomes:

```text
rg -n -g '*.cs' -i -e '"(TRACEPARENT|TRACESTATE|BAGGAGE)"' -e 'Environment\[[^]]*(traceparent|tracestate|baggage|otel_service_name)' -e 'Environment\.Clear\(\)' -e 'SetEnvironmentVariable\s*\(\s*"(TRACEPARENT|TRACESTATE|BAGGAGE|OTEL_EXPORTER_OTLP_\w*HEADERS)' $SRC   # CS-OBS-29: literal env names, clearing, and process-wide writes; propagator injection names no key and is not a hit
```

Not adopted from [GD] §10: the note "read `Baggage.Current` before the first `await`" rests on the 1.22.0-rc.1 notes only (UNVERIFIED for 1.21.0); it waits for the next stable release (open question).

Catalog rows: OBS-12 is revised to `TEL-RS-11`. OBS-19 is extended by `TEL-RS-06`
(`spawn_blocking`, `thread::spawn`). OBS-17 and OBS-23 follow `TEL-CORR-02`, as
[correlation](telemetry-correlation.md) decided. OBS-20 keeps its constants
module; `opentelemetry-semantic-conventions` constants are allowed only under
`TEL-RS-01` pinning (renamed across 0.32.0-0.33.1) ([R] §10). TS-OBS-02 stands
and gains one sentence routing to `TEL-TS-04`/`-07`. PY-OBS-01 is the library
half of `TEL-PY-07`. PS-ENC-10 and SH-SEC-02 stay the sources of `TEL-PSH` and
`TEL-SH-02`. Wave 2: CS-OBS-29 takes the final row above; the GO-OBS gap note
(`go-quality-reference/observability.md:51-52`) points at `TEL-GO`; SW-CLI-15 and
SW-API-07 stand and `TEL-SW-04` cites them; OBS-12's replacement text is the
runtime group's row ([RT] "OBS-12"), which `TEL-RS-11` implements.

## AI-agent failure modes

Ranked by how often they bite, from the six dives' agent tables and the
measured traps. Wave 2 extends classes 1-6 and 8-9 and adds class 3.

1. **Training-era API shapes that still compile or install.** Rust `new_pipeline().tracing().install_batch(runtime::Tokio)`, `global::shutdown_tracer_provider()`, `TracerProvider`/`LoggerProvider` type names; JS `@opentelemetry/sdk-trace-base`/`sdk-trace-node`, `new NodeSDK()` with `OTEL_CONFIG_FILE`, `new SimpleSpanProcessor(exporter)` (3.x wants `{ exporter }`, [EC] agent table); Python `opentelemetry.sdk._logs.LoggingHandler`; `@opentelemetry/api-logs`; caret pins and `tracing-opentelemetry` at the same minor as `opentelemetry`. Wave 2: Go `otel/log/global` and the opentracing and opencensus bridges; Java `opentelemetry-exporter-jaeger`/`-zipkin`, `io.opentelemetry:opentelemetry-semconv` with `ResourceAttributes`, `@WithSpan` from `extension.annotations`, `otel.experimental.config.file` (the docs still print it); Swift `opentelemetry-swift-core` with 3.x, a 3.0.0 dependency without `traits:`, pre-1.0 swift-otel APIs; C++ `-DWITH_OTLP_RETRY_PREVIEW`; the KMP project sold as "the Kotlin SDK". Mechanism: the model "fixes" a compile error by downgrading, or copies a pre-release tutorial. Check: `TEL-RS-01`/`-02`, `TEL-TS-01`/`-07`, `TEL-PY-07`, `TEL-GO-01`, `TEL-JAVA-01`, `TEL-SW-01`, `TEL-CPP-08`, `TEL-KT-02`/`-03` greps plus `cargo tree -d` and `npm ls @opentelemetry/api`.
2. **Assuming the runtime flushes on exit.** `Drop`, `process::exit`, `process.on('exit', () => sdk.shutdown())`, `beforeExit` with `process.exit`, a `multiprocessing` child without `force_flush`, `force_flush(); shutdown()` as "belt and braces" (5 s plus 5 s offline). Wave 2: Go `defer tp.Shutdown(ctx)` then `log.Fatal`; .NET `Environment.Exit` with an undisposed provider; Java `Runtime.halt`, `disableShutdownHook()` without a close, a span ended in a second shutdown hook; Swift `exit(0)` after `OTel.bootstrap`; C++ `std::_Exit` and bare `Shutdown()`; a panic hook that flushes (now banned, `TEL-RS-05`). Mechanism: every one runs clean on the happy path and loses data, or hangs, only on exit. Check: the black-hole exit test and the per-ending delivery test (`TEL-RS-03`, `TEL-TS-02`, `TEL-PY-02`, `TEL-GO-02` with go-critic `exitAfterDefer`, `TEL-CS-03`, `TEL-JAVA-03`, `TEL-SW-02`, `TEL-CPP-01`).
3. **Silent no-op wiring (new in wave 2).** `new ActivitySource("x")` with no `AddSource("x")` (null activities, 0 spans); `OTel.bootstrap` whose returned service never runs; the C++ API-level setter, which ignores `OTEL_SDK_DISABLED`; expecting `OTEL_SDK_DISABLED=true` to silence Go or `opentelemetry-swift`; `OTEL_SDK_DISABLED=false` re-enabling swift-otel signals the code disabled. Mechanism: setup compiles and runs, and nothing is exported, or the switch does nothing, with no error. Check: the `TEL-CS-02` in-memory test, the `TEL-SW-02` count test, `TEL-CPP-02` grep, the `TEL-SW-04` runtime check, `TEL-CFG-04`.
4. **Unit and default drift across languages.** `OTEL_EXPORTER_OTLP_TIMEOUT=10000` for "10 s" in Python or otel-cli (10,000 s); expecting `OTEL_BSP_EXPORT_TIMEOUT` to bound Python; assuming HTTP 4318 in a distro-configured Python process (gRPC 4317); expecting `with_endpoint` to append `/v1/traces`; omitting `RetryPolicy::disabled()` because pre-0.33 Rust had no retry. Wave 2: `OTEL_EXPORTER_OTLP_TIMEOUT=10` meant as seconds in Go, .NET or Java (10 ms; a value under 100 is suspect); `2s` for swift-otel (rejected, 10 s used); a unitless value on C++ 1.26.0 from ConanCenter (seconds); `AddOtlpExporter()` with an HTTP endpoint (gRPC default); the Java SDK and agent defaults confused; "env overrides code" stated for every SDK (true only for swift-otel and part of Java). Mechanism: one fact true in one SDK is applied to all. Check: `TEL-PY-03`/`-04`, `TEL-RS-04`/`-10`, `TEL-CS-04`, `TEL-SW-03`, `TEL-CPP-04`, `TEL-JAVA-06` and the matrix above.
5. **Expecting auto-pickup of `TRACEPARENT`.** True for no SDK in either wave, the javaagent and the .NET 10 runtime included, and for `potel`/`OtelCollector`. Check: a `TRACEPARENT` parent-id test per language (`TEL-RS-08`, `TEL-PY-05`, `TEL-TS-06`, `TEL-GO-03`, `TEL-CS-05`, `TEL-JAVA-04`, `TEL-SW-06`, `TEL-CPP-05`; continuity owned by `TEL-CORR-12`).
6. **Lost context at concurrency boundaries.** `tokio::spawn`, `spawn_blocking`, `thread::spawn` without instrumentation; a JS context manager assumed under Bun (UNVERIFIED). Wave 2: Java raw threads, executors and virtual threads; Kotlin `launch(Dispatchers.Default)` and `withContext(Dispatchers.IO)`; Swift `Task.detached`; C++ tracing in a forked child (spans lost, re-init hung 20 s). Check: `TEL-RS-06`, `TEL-JAVA-05`, `TEL-KT-01`, `TEL-CPP-06` greps and in-memory exporter tests.
7. **Portability traps in shell and PowerShell.** `date +%s%N` on BusyBox, `$RANDOM` or `uuidgen` ids, `[[ =~ ]]` or `local` in `#!/bin/sh`, unguarded `x=$(cmd)` under `set -e`, `-match` for lowercase hex, `Invoke-RestMethod` without `-TimeoutSec`, `-03`/`-01` hardcoded on a root, a long span emitted as start and end events. Mechanism: GNU bash and pwsh 7 hide the failure. Check: `TEL-SH-03`/`-04`/`-05`/`-09`, `TEL-PSH-01`/`-02`, run on dash and BusyBox.
8. **Telemetry that leaks or pollutes.** `curl -H "Authorization: $TOKEN"` (argv), an unfiltered tracing bridge exporting the HTTP stack's own events, SDK INFO diagnostics on a CLI's stdout, an uncaught `shutdown()` rejection changing the exit code. Wave 2: swift-otel `info` bootstrap lines and C++ `[Error] File:` export errors on stderr; an unchecked all-zero Java trace id written to a log or payload. Check: `TEL-SH-02` argv scan, `TEL-RS-07`, `TEL-TS-03` stdout test, `TEL-TS-02`, `TEL-SW-05`, `TEL-CPP-09`, `TEL-JAVA-07`.
9. **Recommending stale or abandoned tools from training data.** `equinix-labs/otel-cli`, `krzko/opentelemetry-shell`, `serkan-ozal/otel-bash`, Thoth for short steps, .NET auto-instrumentation for pwsh. Wave 2: the javaagent for a CLI "for free instrumentation" (about 3 s per start); .NET disk retry for a CLI. Check: `TEL-SH-08`, `TEL-PSH-05`, `TEL-JAVA-02`, `TEL-CS-06` greps.

## Open questions

### Needs an owner decision

1. **Adopt the OBS-12 revision** (`TEL-RS-11`: gate, not ban). Both fleet CLIs already meet its ADR and pin-test clauses; the black-hole exit test is the one clause to confirm in each repo.
2. **`bep_to_otlp.py`:** bring it under `TEL-PY-09` (timeout at most 5 s, honour `OTEL_SDK_DISABLED`, protocol and timeout variables), or replace it with the SDK plus `opentelemetry-exporter-otlp-json-http` 0.66b3 (Beta). Its trace-id change is already required by `TEL-CI-02`.
3. **Ship the shell and PowerShell emitters as vendored libraries in `telemetry-correlate`**, after adding the `OTEL_SDK_DISABLED` no-op, a `TEL-CORR-09` ignore switch and non-`OTEL_` names for internal variables (`OTEL_TRACE`, `OTEL_SPAN_ID` and others share the reserved prefix), or recommend pinned `otel-cli` as the default and keep the library as the no-install fallback.

4. **Commit positive-control fixtures.** Each check needs a violating and a compliant fixture (preamble). Decide where they live (proposed: `telemetry-languages/scratch/fixtures/`, one pair per rule ID) and whether a runner asserts hit and miss. The review's fixtures sit in an ephemeral session scratchpad.
5. **Create `.agents/telemetry-allow.txt` per repo** (used by `TEL-TS-05`, `-08`), or drop those two checks to review lists.
6. **Accept the `TEL-RS-05` amendment** (panic hook never sends; SHOULD raised to MUST to match `TEL-RUN-06`). Both fleet CLIs already comply.
7. **Adopt the final CS-OBS-29 row** (Applied to the fleet). It is the correlation group's open question 2 plus three amendments; one decision covers both.
8. **Replace the GO-OBS gap note** (`go-quality-reference/observability.md:51-52`) with a pointer to `TEL-GO`, as the map planned.
9. **Amend the runtime consolidation**, which this file cannot edit: `TEL-CFG-07` names two exceptions (Java layered, swift-otel env-wins); Verdict 7 and the `OTEL_SDK_DISABLED` Dated-facts row say "`opentelemetry-swift` ignores it, swift-otel honours it, C++ only through the SDK setter, Java and .NET probed"; its wave-2 research items for Java, .NET and C++ exit and kill switch are now answered ([GD] §4-§5, [JVM] §3-§4, [SC] §4, §7). `TEL-CFG-04` itself must change too: it names "Rust, Go or Swift" as ignoring the switch and says only Python and JS honoured `true`; it should name `opentelemetry-swift`, not Swift, and list swift-otel, .NET, Java and C++ (SDK setter) as honouring `true`, keeping the ban on `1`/`yes`/`on` (Java exports on both), or point at this file's matrix.
10. **Amend `TEL-CORR-13`'s JS clause** in the correlation consolidation, which this file cannot edit: the env carrier is experimental 0.302.0 and conflicts only with the deprecated 2.x `sdk-trace-*` packages (peer `@opentelemetry/api <1.10.0`), not with the matched 3.x line (`TEL-TS-01`). Drop the unconditional ERESOLVE claim.

### Deserves another research round

- **Positive controls, still unbuilt:** RS-04, -05, -06, -07, -09, -10, -11, PY-01, -03..-08, TS-01, -03, -05, -07, -08, SH-01 (static), -04, -07, -08, PSH-02, -04, -05, -06.

- **lang-shell-powershell, Windows (run locally, no CI needed):** Windows PowerShell 5.1 and pwsh 7.6 LTS through `cmd.exe` on this machine's Windows host: `Invoke-RestMethod` body encoding, `RandomNumberGenerator.Create()`, `-cmatch`, TLS defaults, `GITHUB_ENV` bytes, Ctrl-C behaviour of the Rust smoke binaries.
- **lang-shell-powershell, BSD userland:** macOS bash 3.2 with BSD `od`/`date`, and Git Bash, for `TEL-SH-03`/`-04`.
- **lang-rust, metrics and services:** `SdkMeterProvider::shutdown_with_timeout` final collect in a short process; `tracing-opentelemetry` with `default-features = false` (UNVERIFIED); SIGTERM shutdown from `spawn_blocking`; re-test `TEL-RS-03` once the #3793 fix is released.
- **lang-python-js, otel-cli and Python timeout:** probe `otel-cli` with `OTEL_EXPORTER_OTLP_TIMEOUT=500` (source says 500 s); watch each Python minor for a fix of the seconds deviation and issue 4555.
- **lang-python-js, Bun:** context manager and `sdk-node` support (no primary source fetched).
- **env-config-contract, Deno:** `OTEL_SDK_DISABLED` and the timeout unit under `OTEL_DENO=true`.
- **Positive controls, wave 2:** none built for any `TEL-GO/CS/JAVA/KT/SW/CPP` check; each needs a violating and a compliant fixture before it ships.
- **lang-swift-cpp, Swift:** probe `TEL-SW-04` end to end (`OTEL_SDK_DISABLED=false` with an SW-CLI-15 bootstrap; source reading predicts exit 132) and lift it to MUST if it traps; the 10.1 s dead-endpoint stall (one timed attempt or a retry loop); the start-up race before `triggerGracefulShutdown`; `TRACESTATE`/`BAGGAGE` through the dictionary carrier; `opentelemetry-swift` exit behaviour; Apple-platform runtime and privacy manifests (route to `mobile-privacy-manifests`).
- **lang-swift-cpp, C++:** run `ParentBasedSamplerFactory` and the baggage composite; signals and `abort` as exit paths; the effect of a `GlobalLogHandler`; two static SDK copies across Windows DLLs; the first release that shipped `EnvironmentCarrier`; declarative config (`OTEL_CONFIG_FILE`) against the "not read" rows.
- **lang-jvm:** re-run the start-up bench and the black-hole exit on an unloaded host (27.3 s exceeded the 10 s `close()` cap, cause unknown); why agent plus in-code SDK delivered 0 on `System.exit`; `SimpleSpanProcessor` against batch for 50 spans; logback, log4j and Micrometer bridges (docs only); KMP exporter exit; env-carrier key case on Windows.
- **lang-go-dotnet:** revive `deep-exit`, `contextcheck` and `noctx` (UNVERIFIED); .NET `LoggerFactory` loss on exit (UNVERIFIED for logs); `OTEL_SDK_DISABLED` case variants on .NET; `CA2000` on undisposed providers; link usage for `TEL-CORR-08` in Go and .NET (API only); re-read the latest `envcar` and `otlploghttp` versions (pkg.go.dev says the read ones are not latest); baggage after `await` once 1.22.0 is stable.

## Sub-artifacts

- [telemetry-languages/lang-rust.md](telemetry-languages/lang-rust.md): crate set and pairing, OTLP features and defaults, bounded CLI init, measured exit latency, exit-mode table, env carrier, loss points, OBS-12/17/19/20/22/23 decisions.
- [telemetry-languages/lang-python-js.md](telemetry-languages/lang-python-js.md): Python and JS packages, short-lived init and shutdown, fork tests, timeout units, transport and proxy, logs, Deno, env carriers, the stdlib JSON emitter, VS Code API (routed to `TEL-DESK`).
- [telemetry-languages/lang-shell-powershell.md](telemetry-languages/lang-shell-powershell.md): otel-cli staleness, shell tool survey, raw curl emitter, portable ids and timestamps, `TRACEPARENT` parsing, long spans, GitHub Actions recipe, PowerShell survey and recipe.
- [telemetry-languages/scratch/lang-rust/](telemetry-languages/scratch/lang-rust/): smoke crate, `run-matrix.sh`, captured outputs.
- [telemetry-languages/scratch/lang-python-js/](telemetry-languages/scratch/lang-python-js/): emitters, fork, timeout and proxy probes, local collector.
- [telemetry-languages/scratch/lang-shell-powershell/](telemetry-languages/scratch/lang-shell-powershell/): `otel-span.sh`, `otel-span.ps1`, edge, id, latency and argv-leak tests.
- [telemetry-languages/lang-go-dotnet.md](telemetry-languages/lang-go-dotnet.md) (wave 2): Go and .NET versions, CLI and service setup, exit and queue experiments, env behaviour, `envcar` and `EnvironmentVariableCarrier`, log bridges, the CS-OBS-29 proposal, spot-check.
- [telemetry-languages/lang-jvm.md](telemetry-languages/lang-jvm.md) (wave 2): Java SDK and agent versions, start-up cost, exit and shutdown-hook experiments, precedence probes, env carrier, threads, Kotlin coroutines and version trap, KMP status, spot-check.
- [telemetry-languages/lang-swift-cpp.md](telemetry-languages/lang-swift-cpp.md) (wave 2): the two Swift packages, swift-otel exit and env behaviour, opentelemetry-cpp exit, env, carrier, ABI, DSO and fork experiments, spot-check.
- [telemetry-languages/scratch/lang-go-dotnet/](telemetry-languages/scratch/lang-go-dotnet/), [scratch/lang-jvm/](telemetry-languages/scratch/lang-jvm/), [scratch/lang-swift-cpp/](telemetry-languages/scratch/lang-swift-cpp/): wave-2 probes, collector configs and captured counts.

## Key sources

Fifteen across both waves; the wave-1 list was cut to make room, and the dropped
URLs stay cited in their rules and Dated facts.

1. https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md (carrier normalisation and process-spawning flow)
2. https://crates.io/api/v1/crates/tracing-opentelemetry/0.34.0/dependencies (Rust pairing)
3. https://github.com/open-telemetry/opentelemetry-rust/issues/3793 (shutdown `Ok` after failed export)
4. https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/v1.45.3/opentelemetry-sdk/src/opentelemetry/sdk/_configuration/__init__.py (configurator gRPC default)
5. https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/v1.45.3/exporter/opentelemetry-exporter-otlp-proto-http/src/opentelemetry/exporter/otlp/proto/http/_common/__init__.py (4318, seconds)
6. https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/api/CHANGELOG.md (Logs API in `@opentelemetry/api` 1.10.0)
7. https://raw.githubusercontent.com/tobert/otel-cli/main/otelcli/config.go (otel-cli env and timeout parsing)
8. https://api.github.com/repos/open-telemetry/opentelemetry-go/releases/latest (Go 1.48.0 deprecations and env changes)
9. https://pkg.go.dev/go.opentelemetry.io/contrib/propagators/envcar (Go carrier, extract once)
10. https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md (.NET gRPC default, setter precedence, disk retry)
11. https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Api/Context/Propagation/EnvironmentVariableCarrier.cs (.NET carrier, snapshot, normalisation)
12. https://github.com/open-telemetry/opentelemetry-java/blob/v1.68.0/sdk-extensions/autoconfigure/src/main/java/io/opentelemetry/sdk/autoconfigure/AutoConfiguredOpenTelemetrySdkBuilder.java (Java shutdown hook, `otel.config.file`)
13. https://raw.githubusercontent.com/swift-otel/swift-otel/1.6.1/Sources/OTel/OTelAPI/OTel%2BBootstrap.swift (swift-otel env-after-code, double bootstrap fatal)
14. https://raw.githubusercontent.com/open-telemetry/opentelemetry-cpp/v1.30.0/sdk/src/common/env_variables.cc (C++ timeout unit change)
15. https://github.com/open-telemetry/opentelemetry-cpp/releases/tag/v1.30.0 (C++ recompile requirement, removed flags, `noexcept` removal)

## Review log (2026-12-04, first pass)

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

## Revision log (wave 2, 2026-12-04)

ID-stable: no wave-1 rule was removed or renumbered. Changes to wave-1 text:

| Item | Change | Reason |
|---|---|---|
| Frontmatter, title, shorthands | wave-2 dives, scratch, source clones and [RT] added; `not_consolidated` removed | this revision consolidates them |
| TEL-RS-03 | one clause: the sequence runs inside `TEL-RUN-01`'s deadline; `d` is never the bound | [RT] Verdict 1 (meter provider ignores `d`) |
| TEL-RS-05 | rule, Why and Verify rewritten; SHOULD raised to MUST | `TEL-RUN-06` wins (Verdict 20); severity matches the runtime row |
| Verdict | items 12-22 added | wave-2 decisions and four resolved conflicts |
| Matrix | eight rows added (Go, .NET, Java SDK, javaagent, Kotlin, two Swift packages, C++) | brief: all languages |
| Ruleset preamble | propagator exception extended to C++, Go, Swift; C++/Swift spellings for `TEL-CORR-03` | [SC] §7, §8 |
| AI-agent failure modes | renumbered list (no IDs); class 3 "silent no-op wiring" added; wave-2 forms appended | six dives' agent tables |
| Key sources | replaced by a 15-item list across both waves | contract cap |

Dive claims not adopted: [GD] rule 12 "doc forbids" (spot-check: "discouraged"); [GD] "safe to share the timeout between Go and .NET" (Verdict 15); [GD] §4 "5 s context did not shorten it" (Verdict 18); [GD] §10 merged neutral paragraph (Verdict 21); [GD] rule 7 Go kill-switch guard (duplicate of `TEL-USE-06`, `TEL-CFG-04`); [GD] rule 13 .NET library half (CS-OBS-13); [JVM] rule 8 (Verdict 19); [JVM] rule 16 (`TEL-CFG-08`); [SC] TEL-SW-07 (duplicate of `TEL-USE-06`); [SC] TEL-CPP-11 folded into `TEL-CPP-01`; [GD] rules 6, 8, 16 and [JVM] rules 5, 6 (cross-language: `TEL-CFG-02`/`-03`/`-07`, `TEL-RUN-10`). The `TEL-SW-0n`/`TEL-CPP-0n` numbers proposed in [SC] are not kept; the IDs in this file are authoritative.

Verification of the new checks: the `TEL-SW-04`, `TEL-CPP-04`, `TEL-GO-01`, `TEL-KT-02` and `TEL-CS-02` patterns were run on throwaway fixtures (2026-12-04): each hit its violating lines and missed the compliant ones (`TEL-KT-02` misses the `kotlin("jvm") version "x"` plugin form: review; fixed in the second review pass). No fixture is committed (open question 4).

## Review log (2026-12-04)

Second adversarial pass over the verification commands and cross-document
consistency. Each finding was re-checked before acting: registry, GitHub API and
source re-fetched where cited, commands re-run on ocx, grimoire and ocx-mirror,
and every replacement command run against a violating and a compliant fixture in
a session scratchpad (not committed; owner decision 4). No rule was dropped or
renumbered. One severity changed (`TEL-GO-05`, SHOULD to CONSIDER).

| Rule | Finding | Action |
|---|---|---|
| `TEL-CFG-04` ([RT]) vs Verdict 16, matrix | Runtime rule still says Swift ignores `OTEL_SDK_DISABLED` and only Python and JS honour it | Confirmed; [RT] is outside this file. Verdict 16 now says this matrix wins until amended; owner question 9 extended with the exact CFG-04 change |
| `TEL-CORR-13` vs `TEL-TS-01`, `-06` | CORR-13 claims an unconditional ERESOLVE for the JS env carrier | Confirmed on the registry (carrier 0.302.0 peers `^1.10.0`, sdk-node `>=1.10.0 <1.11.0`, sdk-trace-base 2.12.0 `<1.10.0`, deprecated). TS-01 Why states where the conflict is; owner question 10 added for the CORR-13 text |
| TEL-RS-09 | #3589 is closed, so the citation does not show the 0.33.1 state | Fixed: Why now cites the 0.33.1 source (`span_processor_with_async_runtime.rs:139`, `_timeout` unused) and states the issue was closed with no linked fix; SHOULD kept |
| Verdict 9 | "dormant since 2024-04-01" is the last release, not the last commit | Fixed: no release since v0.4.5 2024-04-01, last substantive commit 2025-01, 2025-04-21 move to `tobert` reverted (GitHub API re-read) |
| TEL-GO-05, -CPP-07, -JAVA-05, -KT-01 | Generic upstream guidance with no fleet probe | Partly fixed: GO-05 lowered to CONSIDER (argued source only, per the severity contract). Rejected for JAVA-05 and KT-01: both Why lines cite dive probes (JDK 21.0.13; kotlinx-coroutines 1.10.2), which is the MUST bar here. CPP-07 kept: its visibility probe and DLL rule are C++-specific. No merge, to keep IDs stable |
| TEL-SH-03, -PSH-03, -TS-05, -JAVA-03 | One-file repos lose the grep file prefix; checks pass while violating | Fixed: `-H` on SH-03, PSH-03, JAVA-03c; TS-05/-08 use `grep -l`; preamble convention added. Fixture `a.sh` with `trace=$RANDOM` now hits |
| TEL-RS-11 | Awk keeps only the last comment line; flags grim | Fixed: reviewer's accumulating awk adopted; re-run gives 0 on ocx and grim (old form: grim `Cargo.toml:132-135`); Applied-to-fleet row updated |
| TEL-GO-03 | `Extract\([^)]*envcar` never matches the snippet | Fixed: `Extract\(.*envcar\.Carrier`; fixture hits |
| TEL-TS-05, -TS-08 | Missing allowlist makes `grep -f` fail rc 2 | Fixed: `A=...; [ -f "$A" ] \|\| A=/dev/null` guard, `grep -l` |
| TEL-PY-08, root `tests/` | `':!:test_*'` excludes 0 of 517 ocx files | Fixed: `':!:*test_*.py' ':!:*/tests/*' ':!:tests/*'` (170 left); `':!:tests/*'` added to RS-03, -04, -06, PY-03; `':!:test/*'` to JAVA-03 |
| TEL-PY-03 | `ms` matches inside words; `.json`/`.env` unscanned | Fixed: whole-word unit filter, `.json` and `.env` added; both fixture lines hit, `# ms` passes. `Dockerfile`/`.cmd` left out, noted |
| TEL-PSH-04 | Any `.Dispose()` satisfies the check | Fixed: awk keyed to the listener variable; bad fixture listed, good one not |
| TEL-PSH-02 | `-TimeoutSec $t` exempt; no repo-wide form | Fixed: repo-wide loop over `v1/traces` files; variables are now printed as review items; kill-switch check made file-level |
| TEL-PSH-01 | Misses `[a-f0-9]` | Fixed: pattern adds `a-f0-9` and `a-f\d`; fixture hits, `-cmatch` still passes |
| TEL-RS-07 | One target satisfies the check | Fixed: per-target loop; fixture with only `"hyper"` reports 6 missing |
| TEL-RS-03, -04, -TS-02 | Placeholders; RS-04b lists compliant files; RS-03 count vacuous | Fixed: RS-04b loop requires both calls (ocx, grim empty); RS-03 per-function awk (fixture verified; vacuous in fleet, stated); TS-02 per-file loop with the same awk shape |
| TEL-RS-06 | Unscoped lint prints 228/50/16 out-of-scope lines | Fixed: scoped in the command to crates listing `tracing-opentelemetry`; known misses (`rt.spawn`, `JoinSet::spawn`) stated; not exercised end to end |
| TEL-PY-02 | Any `shutdown()` passes | Fixed: call must be on a `*provider*` receiver; `executor.shutdown()` fixture listed |
| TEL-PY-04 | Check b vacuous; misses JSON and dict forms | Fixed: per-file form, quoted-key pattern, `otlp_proto_*` excluded; check a marked review list |
| TEL-PY-07 | Misses multi-line import | Fixed: file-level check, with an exemption for files that import the instrumentation handler (the reviewer's form would flag the compliant pairing) |
| TEL-PY-09 | `.lower()` must-hit satisfied by unrelated code; self-tests trip timeout greps | Fixed: same-line `OTEL_SDK_DISABLED ... lower` match; timeout greps read the file with `prove_`/`test_` functions stripped (ocx: `:787` still hits, `:1639` no longer does) |
| TEL-GO-01 | Patch differences flagged; exporters not covered | Fixed: minors only, otlp*http exporters added; fixtures behave as stated |
| TEL-GO-02 | Misses `ctx := context.Background()` and `TODO()` | Fixed: `TODO` added; `Shutdown(<var>)` listed for review; go-critic stays the gate |
| TEL-KT-02, -KT-01 | Plugin forms missed; `launch(CoroutineName + Dispatchers)` missed | Fixed: reviewer's KT-02 regex (3 fixture forms hit); KT-01 `\(.*Dispatchers\.` |
| TEL-CS-06, SW-03 (quoted keys) | JSON `"KEY": "v"` form missed | Fixed: `["']?` before the separator in CS-06 and SW-03; preamble convention; fixture hits |
| TEL-CS-01 | Exact-pin `[1.21.0]` and other packages flagged | Fixed: three packages only, brackets accepted; child `<Version>` element is review |
| TEL-CS-02 | Two lists to compare; target-typed `new("x")` missed | Fixed differently: the reviewer's loop missed `new("x")` and flagged a name under `AddMeter("m.*")`; replaced with an R/N awk join that handles both (fixture: only the unregistered name printed) |
| TEL-CS-05 | Depends on an `rg` line | Fixed: portable grep form in the rule; the catalog's `rg` line stays as catalog text |
| TEL-SH-02 | No OTLP scope; misses `-H "$VAR"`; 4 ocx hits, not 2 | Fixed: scoped to OTLP files, variable form added (ocx 0, fixture 2); the four non-OTLP leaks listed for SH-SEC-02 |
| TEL-TS-04 | Misses `require(` and other extensions | Fixed: `require\(` and `.tsx .cts .cjs .js` added; fixture hits |
| TEL-RS-01 | `version` after other keys escapes; (c) root-only | Fixed: (a) matches `version` anywhere in the table, (c) runs over every manifest; ocx and grim clean. `"= 0.33"` stays a known gap |
| TEL-RS-02 | `uniq -d` across several locks | Fixed: per-lock loop (ocx, grim empty) |
| Listing-only checks (RS-10, RS-05a, PY-04a, PY-06, GO-04, GO-05, JAVA-06, JAVA-07, KT-03, CS-05, CPP-03, -06, -07, SW-01b) | No machine pass condition | Fixed in principle: preamble defines "review list" and the affected Verify lines are labelled. JAVA-07 gains a file-level decidable form. RS-10 decidable form rejected: it lists grim `export.rs`, which is compliant (grim appends `/v1/logs` in `config.rs`); a listener test is the gate |
| Runtime checks (PSH-06, TS-03, SW-05, CPP-09, SH-01, SH-05, SH-09) | Placeholders, docker or a build needed | Fixed: labelled "gate, runtime"; PSH-06 names its receipt (`lang-shell-powershell.md` for the reference run) |
| TEL-CPP-01, -CPP-02 | Any `Shutdown()` flagged; alias false positive | Fixed for CPP-01: only `->`/`.` calls in files including OTel headers; another object's call there stays a review item. CPP-02 unchanged (alias false positive already stated) |
| All wave-1 and wave-2 rules (dead checks) | 0 hits fleet-wide prove nothing without committed fixtures | No change to rules: the gap is owner decision 4. This pass's fixtures (one violating and one compliant per corrected command) sit in a session scratchpad, so the owner decision still stands |
