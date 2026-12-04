---
title: "Env-var trace-context carrier: status, SDK support, process-tree rules"
topic: telemetry-correlation / env-carrier
agent: deep-dive researcher (wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 31
scope: |
  Covers how trace context, baggage and resource attributes cross a process boundary through environment
  variables as of 2026-12: the OpenTelemetry carrier spec and its status history, per-SDK carrier support and
  whether any SDK extracts automatically, key normalisation, concurrency, size limits, trust, and where context dies.
  Covers a CLI, a CI step and an SDK that wraps a CLI. Not covered: CI run/attempt identity (ci-run-identity),
  the OTEL_* precedence grid (env-config-contract), flush at exit (exit-and-flush). Windows behaviour is from
  documents only; this host has no Windows interop, so no Windows probe was run.
---

# Env-var trace-context carrier: status, SDK support, process-tree rules

## Contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Status: Stable since spec 1.63.0 (settles scout conflict 1)](#1-status-stable-since-spec-1630-settles-scout-conflict-1)
   2. [What the spec obliges (settles scout conflict 2)](#2-what-the-spec-obliges-settles-scout-conflict-2)
   3. [Per-SDK support and auto-extraction (settles scout conflict 3)](#3-per-sdk-support-and-auto-extraction-settles-scout-conflict-3)
   4. [Keys, normalisation, Windows, non-W3C carriers](#4-keys-normalisation-windows-non-w3c-carriers)
   5. [Concurrent children and the shared-environment race](#5-concurrent-children-and-the-shared-environment-race)
   6. [Size limits](#6-size-limits)
   7. [Parent versus link, ignoring an inherited parent, sampled-flag abuse](#7-parent-versus-link-ignoring-an-inherited-parent-sampled-flag-abuse)
   8. [Secrets and exporter headers](#8-secrets-and-exporter-headers)
   9. [Where context dies](#9-where-context-dies)
   10. [Local experiment: shell, Python, Node, Collector](#10-local-experiment-shell-python-node-collector)
   11. [Fleet evidence, CS-OBS-29 and the ocx ADR](#11-fleet-evidence-cs-obs-29-and-the-ocx-adr)
   12. [Decisions](#12-decisions)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Status sentence a rule may print: "As of 2026-12-04 the OpenTelemetry specification marks Environment Variables as Context Propagation Carriers Stable (Beta in 1.56.0, Release Candidate in 1.59.0, Stable in 1.63.0, released 2026-11-23); it standardises key normalisation, not who extracts at startup." Release Candidate is historical.
- The Stable status covers the carrier mechanism only (`Get`/`Set`/`Keys`, normalisation). Automatic extraction, its configuration and parent-versus-link are undefined and open in spec issue #5398 (opened 2026-10-30, still open 2026-12-04).
- No SDK extracts `TRACEPARENT` at startup on its own. Probed on Python 1.45.3 and Node (api 1.10.0, env-carrier 0.302.0): with a valid `TRACEPARENT` set and no explicit extract call, both started a new trace. Every other SDK ships a getter/setter only (source read).
- The spec lists seven reference carriers: .NET, C++, Go, Java, JavaScript, Python, Swift. Rust is not one of them; `opentelemetry-rust` issue 3285 is open and the PR (3574) is not merged.
- "MUST NOT spawn child processes" binds SDK authors (the carrier code), not tools. A tool spawning children is the expected flow; the spec's operational guidance tells it to copy the environment, inject into the copy, and give each child its own copy.
- A span-emitting CLI MUST extract `TRACEPARENT`/`TRACESTATE`/`BAGGAGE` once at startup through the configured propagator and MUST give each child an environment copy carrying a fresh child span context. A logs-only or usage-telemetry tool SHOULD NOT mint spans from it; usage telemetry MUST NOT read it.
- Never mutate the parent's own environment to pass context to children. Measured on Python 3.14.10: with two threads writing `os.environ["TRACEPARENT"]` then spawning, 1793 and 1958 of 4000 children saw the other thread's value (45% and 49%). With an OTel parent the child is silently attached under the wrong sibling and the trace id still matches, so the error is invisible.
- Key names are chosen by the propagator, not the carrier. The carrier normalises to `^[A-Z_][A-Z0-9_]*$`: `traceparent` becomes `TRACEPARENT`, `tracestate` becomes `TRACESTATE`, `baggage` becomes `BAGGAGE`, `x-b3-traceid` becomes `X_B3_TRACEID`, `uber-trace-id` becomes `UBER_TRACE_ID` (derived by the same rule). A lowercase `traceparent` on Linux is silently ignored (probed).
- An inherited `traceparent` ending `-00` silences the child under the default `parentbased_always_on` sampler: probed, the Python and Node spans were never exported. Inheritance of the sampled flag is correct behaviour and a debugging trap.
- A long-running service MUST NOT use an environment-inherited `TRACEPARENT` as the parent of all its request spans. At most it adds a span link. A CLI step in a pipeline SHOULD use it as parent, as otel-cli does by default.
- Secrets never ride in the carrier (spec Security section). `OTEL_EXPORTER_OTLP_HEADERS` is a credential: observed readable from `/proc/<pid>/environ` by the same user and printed by `docker inspect`. A tool MUST NOT write it into a child and SHOULD strip it for children of another trust domain.
- Context dies at: `env -i`, `docker run` without `-e` (probed), `ocx exec --clean` (probed on ocx 0.6.8), sudo `env_reset` (default on, documented; not probed), sshd `AcceptEnv` (default accepts none, documented). It survives default `ocx exec` and `--isolate` (probed).
- CS-OBS-29: REVISE, do not keep or retire. Keep "do not inject into a child that reads none", replace the blanket "do not forward or scrub" with an environment policy table, make the revisit trigger a checkable capability gate, and re-ground it, because the fleet holds no C# code.
- The ocx ADR's rejection of `TRACEPARENT` was correct on its commit date (2026-11-19, spec still Release Candidate) and its first reason expired four days later. The rejection can stand on the logs-only scope, but the stated rationale is stale and owner priority (a) is the reason to reopen it. Owner finding in section 11.
- Spec issue 740 (the original 2020 request) closed 2025-04-02 when the carrier work merged; the stabilization issue 5040 closed 2026-11-03.
- JavaScript packaging is a friction point: `@opentelemetry/propagator-env-carrier` 0.302.0 needs `@opentelemetry/api` ^1.10.0 while `@opentelemetry/sdk-trace-node` 2.12.1 peers `api` below 1.10; `npm i` fails with ERESOLVE (2026-12-04) and needs `--legacy-peer-deps`.
- Java's carrier is in the incubator artifact `io.opentelemetry:opentelemetry-api-incubator:1.68.0-alpha`; the Python module is private (`opentelemetry.propagators._envcarrier`) and the Go module is `v0.x`. Pin versions and expect moves.

## Findings

### 1. Status: Stable since spec 1.63.0 (settles scout conflict 1)

Quoted verbatim from the raw spec file at `main`, line 3 of [env-carriers.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md), fetched 2026-12-04 (copy in `scratch/env-carrier/spec.md`):

```text
**Status**: [Stable](../document-status.md)
```

The rendered page [opentelemetry.io/docs/specs/otel/context/env-carriers/](https://opentelemetry.io/docs/specs/otel/context/env-carriers/) shows the same: `Status: Stable`.

The status history, from the release notes fetched with `gh api repos/open-telemetry/opentelemetry-specification/releases/tags/v1.NN.0` (saved as `scratch/env-carrier/rel-1.56.md` to `rel-1.63.md`):

| Spec release | Published | Release-note line (verbatim) |
|---|---|---|
| [v1.56.0](https://github.com/open-telemetry/opentelemetry-specification/releases/tag/v1.56.0) | 2026-04-20 | "Change Environment Variables as Context Propagation Carriers document status to Beta." (#5020); also "Align environment variable context propagation name restrictions with POSIX.1-2024 and define normalization behavior." (#4944) |
| [v1.58.0](https://github.com/open-telemetry/opentelemetry-specification/releases/tag/v1.58.0) | 2026-06-22 | normalisation clarified: requested keys, carrier keys and returned keys; empty name is non-normalized |
| [v1.59.0](https://github.com/open-telemetry/opentelemetry-specification/releases/tag/v1.59.0) | 2026-07-10 | "Mark "Environment Variables as Context Propagation Carriers" as Release Candidate." (#5142) |
| [v1.63.0](https://github.com/open-telemetry/opentelemetry-specification/releases/tag/v1.63.0) | 2026-11-23 | "Mark "Environment Variables as Context Propagation Carriers" as Stable." (#5389) |

Releases 1.57, 1.60, 1.61 and 1.62 contain no line on this document (grep of the saved notes).

The blog [Help us stabilize environment variable context propagation](https://opentelemetry.io/blog/2026/environment-variable-context-propagation/) is dated 2026-09-11 (front matter of [the source file](https://github.com/open-telemetry/opentelemetry.io/blob/main/content/en/blog/2026/environment-variable-context-propagation.md), author Robert Pająk, Splunk, first commit 2026-09-11). It says "The document is currently marked Release Candidate." and "We will wait until at least November 2, 2026, and until at least 14 days have passed without a new related issue". That was true on 2026-09-11 and is superseded: stabilization issue [#5040](https://github.com/open-telemetry/opentelemetry-specification/issues/5040) closed 2026-11-03 and 1.63.0 shipped the change 20 days later. The blog was never rewritten, which is why practitioner research drafts, the ocx ADR and the C# drafts still read "Release Candidate".

Settlement: the scouts holding "Stable in 1.63.0 (2026-11-23)" are right. The scouts holding Release Candidate quoted a correct but expired document. The Release Candidate window was 2026-07-10 to 2026-11-22.

A rule MAY print this sentence (dated):

> As of 2026-12-04, Environment Variables as Context Propagation Carriers is Stable in the OpenTelemetry specification (1.63.0, 2026-11-23). Stable covers the carrier mechanism and key normalisation. It does not define automatic extraction at startup, parent versus link, or the key names (the propagator chooses them).

Do not write "Stable in SDKs": SDK status differs (section 3).

### 2. What the spec obliges (settles scout conflict 2)

The real sentence, verbatim from the raw spec (section Propagator Mechanisms):

> Language implementations MUST NOT spawn child processes as part of environment variable context propagation.

What it obliges:

- The subject is "language implementations", meaning an SDK or carrier library. A getter/setter/carrier must not launch a process (for example to run `env` or a shell wrapper) as a way to read or write context. It adds nothing a tool author must do or avoid.
- It does not forbid a CLI from spawning children. The spec's non-normative Process Spawning guidance assumes the parent does spawn: "A typical parent process flow copies the current environment variables (if applicable), modifies that copy, and injects context into the copy when spawning child processes", and "Application code remains responsible for receiving context from the SDK and passing it to the application's process spawning mechanism."
- The blog says the same in plain words: "These helpers do not start child processes. Application code or instrumentation starts the child and passes the prepared environment".

So the codified scout's paraphrase ("child processes must not be spawned as part of this propagation") has the wrong subject; the languages and canonical scouts' paraphrase ("SDKs must not spawn children for propagation") is right.

Other normative lines worth encoding, all from the same file: the carrier MUST be format-agnostic and treat values as opaque strings; propagators stay "solely responsible for choosing the key names they use with the carrier ... validating and parsing values; applying any truncation"; `Get` MUST normalize the requested key and MUST NOT read a non-normalized `x-b3-traceid` variable; `Keys` MUST return only normalized names. Non-normative: treat context variables as process-startup input, do not modify them in the parent's own environment, use separate copies per child, and "Context propagation via environment variables is not appropriate for sensitive information."

### 3. Per-SDK support and auto-extraction (settles scout conflict 3)

The spec's Implementation Guidelines list seven example implementations (raw spec, link references `di ci gi ji jsi pi si`): .NET, C++, Go, Java, JavaScript, Python, Swift. Rust is absent. State of each on 2026-12-04, from source at the named tag:

| Language | Package or file | Version / tag (date) | Stability signal | Extracts at startup by itself? |
|---|---|---|---|---|
| Go | `go.opentelemetry.io/contrib/propagators/envcar` (`Carrier{SetEnvFunc}`; `Get` calls `os.Getenv(NormalizeKey(key))`) | tag `propagators/envcar/v0.72.0` (date UNVERIFIED) | `v0.x` contrib module, `go 1.26.0` | No. `doc.go`: "Applications should extract context from the environment once during startup ... Repeated extraction uses the process environment as a live parent-context source" ([doc.go](https://github.com/open-telemetry/opentelemetry-go-contrib/blob/main/propagators/envcar/doc.go)) |
| Python | `opentelemetry-api` module `opentelemetry.propagators._envcarrier` (`EnvironmentGetter`, `EnvironmentSetter`) | 1.45.3 (2026-12-01) | private module (leading underscore) | No. Probed (section 10) |
| JavaScript | `@opentelemetry/propagator-env-carrier` (`EnvironmentGetter`, `EnvironmentSetter`) | 0.302.0 (`experimental/v0.302.0`, 2026-12-02) | lives under `experimental/`, peer `@opentelemetry/api` ^1.10.0 | No. Probed (section 10). README: "Use `EnvironmentGetter` during process startup" |
| Java | `io.opentelemetry:opentelemetry-api-incubator` classes `EnvironmentGetter`, `EnvironmentSetter` | 1.68.0-alpha (Maven metadata `lastUpdated` 2026-11-06) | incubator, alpha | No. Javadoc shows the app calling `extract(Context.current(), System.getenv(), EnvironmentGetter.getInstance())`. `keys()` logs a one-time WARNING |
| .NET | `OpenTelemetry.Api` class `EnvironmentVariableCarrier` (`CurrentProcess` snapshot, `Capture`) | 1.21.0 (2026-11-11); 1.22.0-rc.1 (2026-12-02) | CHANGELOG: "The experimental APIs previously covered by `OTEL1005` (`EnvironmentVariableCarrier`) are now stable." (1.21.0-rc.2, 2026-11-09) | No. Snapshot read on first use only |
| C++ | `opentelemetry/context/propagation/environment_carrier.h` (header-only API) | v1.30.0 (2026-10-22) | API header | No. Header comment: `Get()` reads the process environment on every call; callers extract once |
| Swift | `opentelemetry-swift-core` `EnvironmentMappingGetter`/`EnvironmentMappingSetter` | 2.6.0 (2026-09-24) | old `EnvironmentContextPropagator` is `@available(*, deprecated)`; it hard-coded `TRACEPARENT`/`TRACESTATE` | No |
| Rust | none | `opentelemetry` 0.33.1 (2026-10-09) | [issue 3285](https://github.com/open-telemetry/opentelemetry-rust/issues/3285) open; [PR 3574](https://github.com/open-telemetry/opentelemetry-rust/pull/3574) open, unmerged | not applicable: write the 20 lines yourself with `TraceContextPropagator` and a `HashMap` carrier |

The SDK tracker [issue 4771](https://github.com/open-telemetry/opentelemetry-specification/issues/4771) (open) ticks Python, Go contrib, JS and .NET and leaves Rust unticked.

Auto-extraction, the second half of conflict 3: [issue 5398](https://github.com/open-telemetry/opentelemetry-specification/issues/5398) "Environment variable context propagation: define automatic extraction, configuration, and parent vs. link behavior" (opened 2026-10-30 by svrnm, open) states: "Most language implementations ship only the carrier building blocks and leave extraction to application code." Its author calls it non-blocking for stabilization; a maintainer comment says automatic extraction "would be only applicable for zero-code instrumentation" (pellared, 2026-10-30). The proposed setting takes `off`, `link` or `parent`, default `link`, with illustrative (not real) names `OTEL_ENV_CONTEXT_EXTRACT` and `envContextExtraction`. Treat those names as non-existent. Tools that extract by themselves today each invented their own switch (the issue names `*_PROPAGATE_FROM_ENV` and `job-as-parent`).

Settlement: languages scout is right (open), correlation scout is right that seven carriers exist, and both are consistent: carriers exist, extraction is the tool's job. Rule: write the extract call.

JavaScript friction, recorded on 2026-12-04 (`scratch/env-carrier/versions.txt`): `npm i @opentelemetry/api @opentelemetry/sdk-trace-node @opentelemetry/exporter-trace-otlp-http @opentelemetry/propagator-env-carrier` fails with ERESOLVE (`peer @opentelemetry/api@">=1.10.0 <1.11.0" from @opentelemetry/core@3.1.2` versus `peer @opentelemetry/api@">=1.0.0 <1.10.0" from @opentelemetry/sdk-trace-node@2.12.1`). The probe ran with `--legacy-peer-deps` and `api@1.10.0`, and worked.

### 4. Keys, normalisation, Windows, non-W3C carriers

The spec normalisation (raw spec, Key Name Normalization): empty name becomes `_`; ASCII letters uppercased; every character that is not an ASCII letter, digit or underscore becomes `_`; a leading digit gets a `_` prefix. A normalized name matches `^[A-Z_][A-Z0-9_]*$`. The spec cites POSIX.1-2024 as consistent.

Keys a W3C setup reads and writes (propagator-chosen; the blog shows them as examples):

```text
TRACEPARENT=00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
TRACESTATE=vendorname=opaquevalue
BAGGAGE=build.id=42,repository.name=example
```

The default `OTEL_PROPAGATORS` is `"tracecontext,baggage"` ([sdk-environment-variables.md at 1.63.0](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/v1.63.0/specification/configuration/sdk-environment-variables.md)). Known values: `tracecontext`, `baggage`, `b3`, `b3multi`, `jaeger` (Deprecated), `xray`, `ottrace` (Deprecated). Consequence: a tool reads `X_B3_*` or `UBER_TRACE_ID` only when `OTEL_PROPAGATORS` names `b3`/`b3multi`/`jaeger`. By the normalisation rule the B3 multi keys are `X_B3_TRACEID`, `X_B3_SPANID`, `X_B3_SAMPLED`, `X_B3_PARENTSPANID`, B3 single is `B3`, and Jaeger's `uber-trace-id` is `UBER_TRACE_ID` (derived by applying the rule; no CI agent that sets any of them was found, so "a CI agent may also set them" is UNVERIFIED). Historical-only: Buildkit once used `OTEL_TRACE_PARENT`/`OTEL_TRACE_STATE` and Swift's early propagator inspired it ([issue 740 comments, 2021-09-21](https://github.com/open-telemetry/opentelemetry-specification/issues/740)); do not emit those.

Case behaviour:

- Linux and macOS: names are case-sensitive. The spec: `Get` "MUST NOT read a non-normalized environment variable named `x-b3-traceid`". Probed: `export traceparent=00-...-01` (lowercase only) made the Python parent start a new trace with no warning (section 10, scenario `mixedcase`). Both `traceparent` and `TRACEPARENT` may coexist in the same environment; a shell started by a CI agent can carry both.
- Windows: the spec note says "the platform lookup performed by `Get` may match an environment variable whose name differs from the normalized key only by case. For example, if a Windows process environment contains `traceparent`, reading the normalized key `TRACEPARENT` may return the value of `traceparent`." Microsoft states the environment block is `Var=Value\0` pairs and a child inherits by default ([Environment Variables](https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables)); the case-insensitivity itself is from the spec and the Java Javadoc, not from that Microsoft page. .NET 1.21.0-rc.2 changed snapshots to "preserve environment variable names ... Process environment snapshots now follow the platform's case-sensitivity rules" ([CHANGELOG](https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Api/CHANGELOG.md)). No Windows probe was run (no Windows interop on this host); UNVERIFIED locally.
- Cross-platform consequence: write the variable in upper case, always. Do not rely on a case-insensitive match when reading.

### 5. Concurrent children and the shared-environment race

Spec: "For multiple child processes with different contexts or baggage, separate environment variable copies keep the appropriate information isolated per child process" and "Applications avoid modifying context-related environment variables in the environment in which the parent process exists." The Go package doc adds the other half: repeated extraction on a live environment "may observe later environment variable changes."

Measured race with no OTel code (`scratch/env-carrier/exp/race_natural.py`, Python 3.14.10): two threads each set `os.environ["TRACEPARENT"]` to their own value, then `subprocess.run(["printenv","TRACEPARENT"])`.

```text
python 3.14.10: 2000 trials x 2 children, children that saw the other thread's value: 1793
python 3.14.10: 2000 trials x 2 children, children that saw the other thread's value: 1958
```

That is 45% and 49% of 4000 children. The exact rate depends on scheduling; the point is that it is not rare.

With the OTel SDK and a forced interleaving (barrier plus 50 ms sleep, `scenario race-global`, section 10), both children were attached to worker B's span although child A was started by worker A, and every span kept the same trace id, so nothing looks broken:

```text
py-worker-A  609c8d... 0232320feb5bd2e3 parent efedbbffd2429be3
py-worker-B  609c8d... 862108dbf81d98e3 parent efedbbffd2429be3
node-child-A 609c8d... d9e154996fec78cf parent 862108dbf81d98e3   <- should be 0232320f...
node-child-B 609c8d... a09ded3392f55f32 parent 862108dbf81d98e3
```

Correct form (`race-copy`): each worker does `env = dict(os.environ); propagate.inject(env, setter=EnvironmentSetter())` and passes `env=env`; child A parents to worker A (`dd0878f2...`) and child B to worker B (`2646961f...`).

```python
# WRONG: mutates the process-global environment, last writer wins for every child
propagate.inject(os.environ, setter=EnvironmentSetter())
subprocess.Popen(cmd)

# RIGHT: per-child copy
env = dict(os.environ)
propagate.inject(env, setter=EnvironmentSetter())
subprocess.Popen(cmd, env=env)
```

Equivalent per language: Node `const env = { ...process.env }; propagator.inject(ctx, undefined, new EnvironmentSetter(env)); spawn(cmd, { env })` (from the package README); Go `cmd.Env = append(os.Environ(), ...)`; Rust `Command::new(..).envs(...)` which does not touch the parent's table; Java `ProcessBuilder.environment()` is a per-builder copy. A second trap: Python worker threads do not inherit the OTel context (the first run of the race programme produced orphan spans under new trace ids until `context.attach` was added); inject from the context the worker holds.

### 6. Size limits

| Limit | Value | Source |
|---|---|---|
| `traceparent` | 55 characters for version `00` (`00-` + 32 + `-` + 16 + `-` + 2); version `ff` invalid; invalid ids: "vendors MUST ignore the `traceparent`" | [W3C Trace Context Level 2](https://www.w3.org/TR/trace-context-2/), Candidate Recommendation Draft 2024-03-28 (55 is derived from the field widths, not stated as a limit) |
| `tracestate` | at most 32 list-members; vendors SHOULD propagate at least 512 characters; truncate whole entries, entries over 128 characters first | same |
| `baggage` | at most 64 list-members and 8192 bytes for the whole string; all `baggage` headers combined; a platform MAY define higher limits and MAY drop members; MUST NOT propagate a partial member | [W3C Baggage](https://www.w3.org/TR/baggage/), Candidate Recommendation Snapshot 2024-05-30 |
| One env string, Linux | 32 pages (`MAX_ARG_STRLEN`, 128 KiB on 4 KiB pages); total argv+envp bounded by stack rlimit; `E2BIG` when exceeded | [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html) |
| One env variable, Windows | 32,767 characters; no technical limit on the block since Vista | [Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables) |

The carrier enforces none of these: it "MUST NOT apply propagation-format-specific logic" and the propagator applies truncation. For baggage the practical cap is 8192 bytes in the one `BAGGAGE` variable; keep it under about 1 KiB. A baggage that grows by one member per pipeline stage will hit 64 members or 8192 bytes before an OS limit.

### 7. Parent versus link, ignoring an inherited parent, sampled-flag abuse

otel-cli ([equinix-labs/otel-cli](https://github.com/equinix-labs/otel-cli), latest release v0.4.5 2024-04-01, last commit 2025-04-21 per the GitHub API) is the reference behaviour, read from `otelcli/config.go`, `otelcli/root.go` and `otelcli/exec.go` at HEAD:

| Flag | Env var | Default | Effect (source) |
|---|---|---|---|
| `--tp-ignore-env` | `OTEL_CLI_IGNORE_ENV` | false | "ignore the TRACEPARENT envvar even if it's set" |
| `--tp-required` | `OTEL_CLI_TRACEPARENT_REQUIRED` | false | "fail and log if a traceparent can't be picked up from TRACEPARENT ennvar or a carrier file" |
| `--tp-carrier` | `OTEL_CLI_CARRIER_FILE` | empty | "a file for reading and WRITING traceparent across invocations" (a non-env carrier for steps that cannot inherit env) |
| `--tp-print`, `--tp-export` | `OTEL_CLI_PRINT_TRACEPARENT`, `OTEL_CLI_EXPORT_TRACEPARENT` | false | print the new span's traceparent, optionally with an `export ` prefix to `eval` |
| (exec) | `OTEL_CLI_EXEC_TP_DISABLE_INJECT` | false | `otel-cli exec` injects `TRACEPARENT=<this span>` into the child env when recording; when not recording it passes the incoming one through unless `--tp-ignore-env` |

Default is "use the incoming TRACEPARENT as parent" (README: "if a traceparent envvar is set it will be automatically picked up and used by span and exec"). The `{{traceparent}}` token in exec arguments is replaced with the current value, so `curl -H 'traceparent: {{traceparent}}'` works.

Decision grid for what an inherited context should become, from [issue 5398](https://github.com/open-telemetry/opentelemetry-specification/issues/5398) and the otel-cli behaviour:

| Process kind | Inherited TRACEPARENT becomes | Why |
|---|---|---|
| CLI that is one step of a pipeline, exports spans | parent of its root span | joins the pipeline trace; the CI use case |
| CLI emitting logs/log records only | `trace_id`/`span_id` on log records (no span) | correlation without minting spans |
| Test runner, many independent units under one CI job | per-unit span links, or parent if one trace per job is intended | the playwright case in issue 5398 |
| Long-running service started from a CI shell or a dev shell | span link at most; never parent of all requests | a stale variable "can't take over the trace ID or the sampling decision" (issue 5398, svrnm); also unbounded trace size |
| Usage or product-analytics telemetry | not read | different consent and retention class; joining another party's trace id mixes them |

Sampled flag. W3C Trace Context Level 2: "An untrusted caller may be able to abuse a tracing system by setting these flags maliciously", and a service that continues any sampled trace "could overwhelm an application with tracing overhead"; the cure is restarting the trace at a trust boundary, and "Vendors SHOULD clean up `tracestate` collection on `traceparent` restart". Applied to env: the default sampler is `parentbased_always_on` (sdk-environment-variables.md, `OTEL_TRACES_SAMPLER`), so the inherited flag decides. Probed: `TRACEPARENT=...-00` produced no exported spans from the Python parent or the Node child (scenario `unsampled`), with no warning; `-01` forced recording. For a developer-machine CLI the risk is a stale `export TRACEPARENT` left in a shell profile by `eval "$(otel-cli span -p)"`: every later run joins an old trace. Mitigation is a documented ignore switch, a log line at debug level that prints the adopted trace id (never the headers), and treating TRACEPARENT as input to validate (`traceparent` regex, reject `ff` and all-zero ids; the W3C propagator already does).

### 8. Secrets and exporter headers

- Spec: "Context propagation via environment variables is not appropriate for sensitive information." Baggage "before passing it across a trust boundary" needs review (blog Security section).
- `OTEL_EXPORTER_OTLP_HEADERS` (and `_TRACES_`/`_METRICS_`/`_LOGS_HEADERS`) hold `key1=value1,key2=value2` credentials ([exporter.md at 1.63.0](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/v1.63.0/specification/protocol/exporter.md), line 192). They configure the process's own export; they are not propagation fields. The blog makes the same split about Jenkins: "These variables solve a different problem".
- Observed exposure (2026-12-04): the same user can read another process's variables, `tr '\0' '\n' < /proc/<pid>/environ` printed `OTEL_EXPORTER_OTLP_HEADERS=authorization...` for a child process; `docker run -d -e OTEL_EXPORTER_OTLP_HEADERS ...` then `docker inspect -f '{{range .Config.Env}}...'` printed `OTEL_EXPORTER_OTLP_HEADERS=authorization=Bearer SECRET`. Environment is readable by the process's code, children, and anyone with inspect rights.
- Therefore: a tool that spawns children MUST NOT add exporter headers to them, MUST NOT print them (not in `--debug`, not in crash reports, not in logged env dumps), and SHOULD strip them for a child in another trust domain (downloaded executables, plugins, package hooks, containers). The ocx precedent: `OCX_TELEMETRY_HEADERS` has class `Credential`, "removed from children" ([`ocx_env/src/vars.rs:455-466`](file:///home/mherwig/dev/ocx-sh/ocx/crates/ocx_env/src/vars.rs), [`exec_env.rs:251-263`](file:///home/mherwig/dev/ocx-sh/ocx/crates/ocx_package_manager/src/exec_env.rs)); the 7-class table is `ocx_env/src/lib.rs:85-100` (`UserInput`, `SecretInput`, `SetupWritten`, `State`, `BinaryPin`, `HookLocal`, `Credential`).
- Drift to note: on the installed ocx 0.6.8 binary, `OCX_TELEMETRY_HEADERS=x=y` still reached the child of default `ocx exec` and `--isolate` (`scratch/env-carrier/exp-ocx-exec.txt`), while the checked-out source (`v0.6.8-72-ge0cf652d`) declares it `Credential` and strips it. Release 0.6.8 and source HEAD differ; the probe describes the binary.
- A secret placed in `BAGGAGE` or `TRACESTATE` reaches every descendant and, if the descendant makes HTTP calls with an HTTP propagator, leaves the machine. W3C: "Vendors MUST NOT include any personally identifiable information in the `tracestate` header."

### 9. Where context dies

Probed on this host (Linux 6.8, docker 29.10.0, ocx 0.6.8) with `TRACEPARENT=00-aaaa...-bbbb...-01` exported:

| Boundary | Result | Evidence |
|---|---|---|
| `env -i /usr/bin/printenv TRACEPARENT` | empty (dies) | probed |
| `docker run --rm alpine printenv TRACEPARENT` | empty (dies) | probed |
| `docker run --rm -e TRACEPARENT alpine printenv TRACEPARENT` | value survives | probed; `-e NAME` copies the local value, "If no `=` is provided and that variable isn't exported in your local environment, the variable is unset in the container" ([docker run](https://docs.docker.com/reference/cli/docker/container/run/)) |
| `ocx exec -- env` (default) | `TRACEPARENT`, `BAGGAGE`, `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_EXPORTER_OTLP_HEADERS` all survive | probed, `exp-ocx-exec.txt` |
| `ocx exec --isolate -- env` | same as default | probed |
| `ocx exec --clean -- env` | none survive (Clean starts from an empty environment) | probed; matches `invocation-chains.md:59` |
| `sudo` | `env_reset` "is on by default"; minimal environment (`TERM`, `PATH`, `HOME`, `MAIL`, `SHELL`, `LOGNAME`, `USER`, `SUDO_*`) plus `env_keep`/`env_check` matches | [sudoers(5)](https://www.sudo.ws/docs/man/sudoers.man/); not probed (password required); the default `env_keep` list was not in the part of the page read: UNVERIFIED whether `TRACEPARENT` is kept (assume no) |
| ssh | sshd `AcceptEnv`: "The default is not to accept any environment variables."; `PermitUserEnvironment` default `no`; `SetEnv` overrides | [sshd_config(5)](https://man.openbsd.org/sshd_config#AcceptEnv); client `SendEnv` not read: UNVERIFIED |
| Kubernetes Pods, separate containers | "does not ... propagate automatically between containers or Kubernetes Pods" | blog, Security and limitations |
| Job-to-job, workflow-to-workflow dispatch | new process tree, nothing inherited | fleet audit [`invocation-chains.md:55`](../telemetry-audit/invocation-chains.md) |
| Windows `CreateProcess` | inherits by default; an explicit env block replaces it | Microsoft Learn |

Dies silently in all cases: there is no error, the child just starts a new trace. The only detection is a check that compares child and parent trace ids.

### 10. Local experiment: shell, Python, Node, Collector

Versions (all recorded 2026-12-04): OpenTelemetry Collector contrib `otelcol-contrib` 0.166.0 (image `otel/opentelemetry-collector-contrib:0.166.0`, OTLP/HTTP receiver, `file` exporter), Python 3.14.10 with `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http` all 1.45.3, Node v26.13.1 with `@opentelemetry/api` 1.10.0, `@opentelemetry/core` 3.1.2, `@opentelemetry/sdk-trace-node` 2.12.1, `@opentelemetry/exporter-trace-otlp-http` 0.302.0, `@opentelemetry/propagator-env-carrier` 0.302.0, Docker 29.10.0, ocx 0.6.8, bash with curl and openssl. Toolchains live under `~/.cache/research-lang/telemetry-tools/env-carrier/`. The Collector container was stopped and removed after the run. Collector config, programs and raw output: `scratch/env-carrier/exp/` (`collector.yaml`, `parent.py`, `child.mjs`, `run.sh`, `analyze.py`, `race_natural.py`, `out/traces.jsonl`) and `scratch/env-carrier/exp-*.txt`.

Command: `exp/run.sh <scenario>`. The shell mints a trace id and span id with `openssl rand -hex`, POSTs a real `sh-root` span as OTLP/JSON with curl, exports `TRACEPARENT=00-$TID-$SID-01` and `BAGGAGE=build.id=42,repo=probe`, and runs `parent.py`. The Python parent calls `propagate.extract(os.environ, getter=EnvironmentGetter())`, starts `py-parent`, copies the environment, injects with `EnvironmentSetter`, and spawns the Node child. The Node child extracts with `W3CTraceContextPropagator` + `EnvironmentGetter` and starts `node-child-*`.

**A. Three levels, one trace (`tree`):**

```text
service     span         trace_id                         span_id          parent_span_id   flags
sh-root     sh-root      b8554b9cb44087dc6ad3c273482ebaed e84aca49eb606615 -                257
py-parent   py-parent    b8554b9cb44087dc6ad3c273482ebaed 584036cdc63c33a8 e84aca49eb606615 768
node-child  node-child-1 b8554b9cb44087dc6ad3c273482ebaed d8a4c0ac83a6a0b6 584036cdc63c33a8 769
distinct trace ids: 1
```

Each level has a distinct span id and parents to the level above; the Node child's parent id equals the Python span id, not the shell's, because Python injected a fresh span context into the copy.

**B. No automatic extraction (`noextract`, plus a direct Node run):** with `TRACEPARENT` set and the propagator never called:

```text
sh-root    ... c3050394030247bb61429d7d52e1a010 4b2ebc2c502e8047 -
py-parent  ... 0c64e11449f442e92b137cf45fde6073 6e45b69dd7e15279 -          <- new trace id
distinct trace ids: 2
```

Node child run directly with `TRACEPARENT=00-bbbb...-cccc...-01 CHILD_MODE=noextract node child.mjs nx` produced `node-child-nx 6fe077f8722a09793d5fb97a36931924 -` (new trace id, no parent). This is the evidence for conflict 3: the SDK reads nothing from the environment unless the tool calls the getter.

**C. Mixed-case keys (`mixedcase`):** only lowercase `traceparent` exported on Linux:

```text
py-parent  ... 057cda3e832fd950686e9cd48288799b ae1cc2e199129f9a -          <- new trace, silent
distinct trace ids: 2
```

**D. Unsampled (`unsampled`, flags `00`):** only `sh-root` appears in the Collector; `py-parent` and `node-child` were never exported (`distinct trace ids: 1`, 1 span). Flags in the output: 257 (0x101) is the shell's hand-written root; the SDK sets `0x100` (parent-is-remote known) plus the sampled bit 0x01, shown as 768/769.

**E. Race (`race-global` vs `race-copy`):** shown in section 5. `race-global`: both Node children parent to `862108dbf81d98e3` (worker B); `race-copy`: each to its own worker.

Not run: Rust, Go, Java, .NET, C++, Swift children (no toolchains on PATH; a `mcr.microsoft.com/dotnet/sdk:9.0` image exists locally but the .NET case was read from source only), Windows, sudo, ssh. The three-level tree across Python and Node on Linux with W3C propagators is what the numbers support.

### 11. Fleet evidence, CS-OBS-29 and the ocx ADR

Fleet facts (all from the audits and re-read in the repos):

- `TRACEPARENT` is read or written by no code in the 20 fleet repos ([`fleet-inventory.md:164`](../telemetry-audit/fleet-inventory.md), [`invocation-chains.md:53`](../telemetry-audit/invocation-chains.md)); `ocx_env/src/vars.rs` declares `OTEL_SDK_DISABLED`, `OTEL_LOGS_EXPORTER`, `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_EXPORTER_OTLP_ENDPOINT` as `Foreign, propagation = UserInput` and no trace-context key.
- Outside the fleet, `TRACEPARENT` is read by 5 of 19 surveyed tools (dotnet, otel-cli, buildkit, maven extension, pytest-otel) and injected into children by 3 (otel-cli exec, buildkit, jenkins) ([`exemplars.md:21`, `:256-257`](../telemetry-audit/exemplars.md)).
- The only SDK-to-CLI hop in the fleet is the Rust `ocx_sdkgen` template, whose spawn is `env_clear().envs(environment)` where `environment` is the full parent snapshot plus caller pairs ([`invocation-chains.md:58`](../telemetry-audit/invocation-chains.md): `spawn.rs:44,47-59,78-80`), plus the Python `ocx-mirror-sdk` (`syft.py:99-100`, `env={**os.environ, ...}`). No C# code exists in the fleet ([`invocation-chains.md:146`](../telemetry-audit/invocation-chains.md)); the Python and C# SDKs "wrapping a CLI" named in the program brief are not code there (scout conflict 22). So `TRACEPARENT` set in the parent reaches `ocx` today via both, and `ocx` ignores it.
- Catalog: one rule, CS-OBS-29, at [`skills/csharp-quality-reference/observability.md:147`](../../../skills/csharp-quality-reference/observability.md) (`MUST`, verification `greps` line CS-OBS-29, red example `psi.Environment["TRACEPARENT"]`). It already says "The OTel env-carrier spec is Stable since specification v1.63.0 (2026-11-23) and fixes no variable names; propagators choose them." Both halves of that sentence match section 1. No other catalog set has a trace-context env rule ([`catalog-inventory.md:192`](../telemetry-audit/catalog-inventory.md)).

**CS-OBS-29 verdict: REVISE.** What is right: injecting `TRACEPARENT` into a child that reads none is dead data (spec: nothing extracts unless the tool does, section 3), and "the wrapper's span already parents to the caller" is correct in-process. What is wrong or incomplete:

1. "Do not forward or scrub it" is stated as one blanket and conflicts with the correct default. The correct default is inherit (do not scrub) and never mutate; scrub is a trust decision for headers and baggage (section 12 table), not for trace context.
2. "Revisit when the tool's source or docs start reading it" is not checkable. Replace with a capability gate: inject only when the wrapped tool's documented contract (not its source) says it reads `TRACEPARENT`, discovered through a version or capability probe, and then only into a per-child copy.
3. It binds only C# although the same decision applies to the Rust and Python SDK wrappers the fleet really has; the rule ID family should state the language-neutral rule in a new telemetry set and leave CS-OBS-29 as the C# application of it.
4. Its "Watched red" claim is a string match on `psi.Environment["TRACEPARENT"]`; it misses `psi.EnvironmentVariables[...]`, `Environment.SetEnvironmentVariable` (which mutates the parent, the race of section 5), and `ProcessStartInfo` built from a copied dictionary. The verification should flag the mutating forms as worse.

Proposed replacement text (for the owner to adopt or amend): "CS-OBS-29. Never write trace-context env (`TRACEPARENT`, `TRACESTATE`, `BAGGAGE`) into the child environment unless the wrapped tool's documented contract reads it. When it does, write it only into the per-child copy of the environment and never with `Environment.SetEnvironmentVariable`. Never scrub an inherited value by default. Never write `OTEL_EXPORTER_OTLP_*HEADERS` into a child."

**Owner finding: does the ocx ADR's rejection still stand?** The ADR ([`adr_otel_telemetry.md:134,155`](file:///home/mherwig/dev/ocx-sh/ocx/.claude/artifacts/adr_otel_telemetry.md), last commit 70bf7876, 2026-11-19; the sentence comes from `adr_exec_resolution_record.md:600`: "The env-carrier spec is OTel release-candidate and does not even mandate the variable name. No build tool (Bazel, Gradle, Tekton, Buildkite, GH Actions) ships documented `TRACEPARENT` child-process linkage — tutorials only. No interop payoff, and it would reintroduce the correlation-ID propagation this design deliberately dropped.") rests on four reasons:

| Reason | Status on 2026-12-04 |
|---|---|
| "release-candidate" | Correct on 2026-11-19; false from 2026-11-23 (Stable in 1.63.0). Expired. |
| "does not even mandate the variable name" | Still true of the carrier spec, but the W3C propagator defines `traceparent`, and every reading tool surveyed uses `TRACEPARENT`. Weak. |
| "No build tool ships documented linkage" | Contradicted for Maven extension, Jenkins plugin, buildkit, otel-cli, pytest-otel ([`exemplars.md:256-257`](../telemetry-audit/exemplars.md)); Bazel, Gradle, Tekton, Buildkite, GH Actions themselves remain unverified here. Weak. |
| "reintroduce the correlation-ID propagation the design dropped" | A design choice, unaffected by the spec. Stands. |

Verdict for the owner: the rejection can stand for the shipped scope (one logs batch, no spans, no child writes, gate before construction) but its first and third reasons are now wrong and should be rewritten before anyone cites them. Owner priority (a) (a short-lived process that is one step of something larger) is the argument to reopen it: a pipeline of ocx steps today produces unlinked log records joined only by `cicd.pipeline.run.id` ([`fleet-inventory.md:221`](../telemetry-audit/fleet-inventory.md)). The closing clause says `TRACEPARENT` "needs a new ADR". The smallest change that serves priority (a): a new ADR that lets the gate read `TRACEPARENT` and `TRACESTATE` once, validate through the W3C parser, and copy `trace_id`, `span_id` and the sampled flag onto the log record, with no write to any child and no span. That stays inside conditions 1-10 of the OBS-12 exemption except the closing clause. Decision needed from the owner: reopen (new ADR) or leave closed with the rationale rewritten.

### 12. Decisions

**(1) Status sentence:** the dated sentence in section 1.

**(2) MUST or SHOULD read at startup, and inject per child:**

- A CLI that creates spans MUST extract once at startup through a propagator configured by `OTEL_PROPAGATORS` (default `tracecontext,baggage`), MUST treat the value as untrusted input (validate, ignore on failure, never crash), MUST provide an ignore switch, and MUST inject a fresh child span context into a per-child environment copy when it spawns a child that it traces.
- A CLI that emits only logs or metrics SHOULD read `TRACEPARENT` at startup to stamp `trace_id`/`span_id` on log records, and need not inject.
- A tool that has no telemetry configured MUST NOT read it, and MUST NOT strip it from children (inherit).
- Usage telemetry MUST NOT read it.
- An SDK wrapping a CLI MUST pass the caller's environment copy (ambient inheritance), MUST NOT mutate the parent's environment, MUST inject a child context only if the CLI contract documents reading it.
- A CI step that is a shell script: the shell has no OTel API; it MUST NOT hand-roll ids with weak randomness (use `openssl rand -hex` or `/dev/urandom`, as in the experiment) and SHOULD use a wrapper such as otel-cli (note: last release 2024-04-01; the sustained maintenance question is conflict 17, owned by lang-shell-powershell).

**(3) CS-OBS-29:** revise, section 11. **ADR:** rejection stands for now; reasons 1 and 3 are stale; owner decision to reopen.

**(4) Environment propagation table:**

| Variable(s) | Default across a child spawn | Strip when | Tool writes? | One verification an agent can run |
|---|---|---|---|---|
| `TRACEPARENT`, `TRACESTATE` | inherit (never scrub by default); a span-emitting tool overwrites per child with a fresh span context in a copy | the child is a new trust domain (untrusted code, public network side) or the caller asked for a hermetic env (`--clean`) | only a span-emitting tool, per-child copy only | Put a stub child on `PATH` that prints `$TRACEPARENT`; run the tool with `TRACEPARENT=00-<tid>-<sid>-01`; assert the stub's trace id equals `<tid>` and, for a span-emitting tool, its parent id differs from `<sid>` |
| `BAGGAGE` | inherit inside one trust domain | crossing a trust boundary, or when it exceeds 64 members / 8192 bytes | only the pipeline author or a propagator-driven span-emitting tool | Same stub with `BAGGAGE=a=b`; assert unchanged inside, absent after a boundary hop; run `grep -E` for secrets-shaped values in baggage |
| `OTEL_RESOURCE_ATTRIBUTES` | inherit (it is how run-level attributes such as `cicd.pipeline.run.id` reach every tool); a tool appends nothing process-specific to the shared variable | the child must not claim the parent's identity | never write `service.name` into a child | Run tool with `OTEL_RESOURCE_ATTRIBUTES=a=b`; stub prints it; assert unchanged and that exported `service.name` is the tool's own |
| `OTEL_SERVICE_NAME` | do not forward from a tool to its child (a child would report the parent's service name) | always when the tool sets it itself | no | stub prints `$OTEL_SERVICE_NAME`; assert equals the caller's, not the tool's own |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | inherit (operator intent) | child is another trust domain | no | stub prints it; assert unchanged |
| `OTEL_EXPORTER_OTLP_HEADERS`, `*_TRACES_HEADERS`, `*_METRICS_HEADERS`, `*_LOGS_HEADERS` | strip for a child in another trust domain; inherit only inside the operator's own domain; never written, never logged | always for plugins, hooks, downloaded executables, containers | never | Run tool with `OTEL_EXPORTER_OTLP_HEADERS=authorization=Bearer CANARY`; run a stub child of the untrusted kind; assert `CANARY` absent from its environment and from the tool's stdout, stderr and logs (`grep -F CANARY`) |
| `OTEL_PROPAGATORS`, `OTEL_TRACES_SAMPLER*` | inherit | n/a | never changed by a tool | stub prints; assert unchanged; run with `-00` flag and confirm the tool says so at debug level |

**(5) Per-row verification:** the last column above, each runnable as a one-line stub-child test; the generic harness is in the Normative guidance candidates (rule 9).

## Normative guidance candidates

1. **Print the dated status, never "Release Candidate" or "Stable" undated.** Rule: any text that states the env-carrier status carries the sentence of section 1 with "as of <date>" and the spec release (1.63.0). Rationale: the status changed four times in 2026 (Beta 1.56, RC 1.59, Stable 1.63) and a written RC outlived its truth within four days. Verify: `git ls-files -z '*.md' | xargs -0 -r grep -n -i -E 'release.candidate' | grep -i -E 'env(ironment)?.?(var|carrier)'` finds none without a date earlier than 2026-11-23 and an "as of".
2. **A span-emitting CLI extracts `TRACEPARENT`, `TRACESTATE`, `BAGGAGE` once at startup through the propagator.** MUST. Rationale: no SDK does it for you (probed Python 1.45.3, Node env-carrier 0.302.0). Verify: run the tool with `TRACEPARENT=00-<32 hex>-<16 hex>-01` and a local OTLP sink; the exported root span's `trace_id` equals the supplied one and `parent_span_id` equals the supplied span id.
3. **Extract once, never re-read the live environment.** MUST. Rationale: Go envcar doc, spec "startup input"; a later read can see a mutated value. Verify: `git ls-files -z '*.go' '*.py' '*.ts' '*.rs' '*.java' '*.cs' | xargs -0 -r grep -n -E 'EnvironmentGetter|envcar|Carrier\{' ` lists call sites; each is in startup/main initialisation, not in a request or loop.
4. **Inject into a copy; never mutate the parent's environment for context.** MUST. Rationale: 45% and 49% of children saw the other thread's value (3.14.10); the wrong-parent error is invisible. Verify: `git ls-files -z '*.py' | xargs -0 -r grep -n -E 'os\.environ\[.*(TRACEPARENT|BAGGAGE)|os\.environ\.update|os\.putenv'`; `git ls-files -z '*.cs' | xargs -0 -r grep -n 'SetEnvironmentVariable'`; `git ls-files -z '*.rs' | xargs -0 -r grep -n 'std::env::set_var'`; `git ls-files -z '*.go' | xargs -0 -r grep -n 'os\.Setenv'`; `git ls-files -z '*.ts' '*.js' | xargs -0 -r grep -n -E 'process\.env\.(TRACEPARENT|BAGGAGE) *='` all print nothing near a process spawn.
5. **Use one fresh child span context per child.** MUST for a tool that traces its children. Rationale: otherwise the child parents to the grandparent and the wrapper level vanishes (otel-cli exec behaviour, source `exec.go`). Verify: stub-child test of rule 9: the stub's `TRACEPARENT` has the same trace id and a span id different from the one the tool received.
6. **Write env keys upper case and normalised, and read only the normalised key.** MUST. Rationale: lowercase `traceparent` is silently ignored on Linux (probed) and matched only on Windows. Verify: `git ls-files -z | xargs -0 -r grep -n -E '["'\'']traceparent["'\'']' ` outside HTTP-header code finds no env writes; run the tool with only lowercase `traceparent` set and assert it starts a new trace and logs at debug level that no context was found.
7. **Provide an ignore switch and a require switch.** SHOULD (CLI), MUST (anything long-running). Rationale: stale `export TRACEPARENT` in a shell profile, and test servers started from CI, take over traces (issue 5398). Verify: `tool --help | grep -i -E 'ignore.*(env|traceparent|trace)'` or a documented env var; with the switch on and a valid `TRACEPARENT`, the exported `trace_id` differs from it.
8. **Long-running services link, they do not parent.** MUST NOT use an inherited startup `TRACEPARENT` as the parent of request spans. Rationale: issue 5398; unbounded trace, stale sampling decision. Verify: in a service, the startup extract result is passed to `addLink`/`Link`, not to `start_span(context=...)`: `git ls-files -z | xargs -0 -r grep -n -E 'EnvironmentGetter' ` then read the call site.
9. **Test each propagation row with a stub child.** MUST for any tool that spawns children. Harness: put an executable `stubchild` on `PATH` that does `printf '%s\n' "$TRACEPARENT" "$BAGGAGE" "$OTEL_EXPORTER_OTLP_HEADERS" "$OTEL_SERVICE_NAME" > "$OUT"`; run the tool with `TRACEPARENT=00-$(printf 'a%.0s' $(seq 32))-$(printf 'b%.0s' $(seq 16))-01 BAGGAGE=k=v OTEL_EXPORTER_OTLP_HEADERS=authorization=CANARY` and a command that makes it spawn `stubchild`; assert per the table of section 12. Verify: the test exists and passes (`git ls-files -z | xargs -0 -r grep -l 'stubchild'`).
10. **Never forward exporter headers; never log them.** MUST. Rationale: readable from `/proc/<pid>/environ` and `docker inspect` (observed). Verify: `grep -F CANARY` over the tool's stdout, stderr, logs and the stub child's output finds nothing (rule 9 harness).
11. **No secrets, no PII in `BAGGAGE` or `TRACESTATE`; bound baggage to 64 members and 8192 bytes, in practice 1 KiB.** MUST NOT put values from credentials, emails, tokens, paths with user names. Rationale: spec Security; W3C Baggage and Trace Context privacy sections. Verify: review each `baggage.set`/`Baggage` write: `git ls-files -z | xargs -0 -r grep -n -E 'setBaggage|Baggage\.(set|put)|baggage\.set'`; keys come from a fixed allowlist.
12. **Usage and product telemetry never read `TRACEPARENT`.** MUST NOT. Rationale: separate consent and retention class; joining another party's trace id mixes them. Verify: `git ls-files -z | xargs -0 -r grep -n -i 'traceparent'` in the usage-telemetry module prints nothing.
13. **Read non-W3C keys only when `OTEL_PROPAGATORS` names them.** MUST. Rationale: default is `tracecontext,baggage`; `X_B3_*` and `UBER_TRACE_ID` are read only for `b3`/`b3multi`/`jaeger`. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'X_B3_|UBER_TRACE_ID|OTEL_TRACE_PARENT'` shows only code behind a propagator choice, and no `OTEL_TRACE_PARENT` at all (historical).
14. **Say what a `-00` parent does.** SHOULD (docs). Rationale: under `parentbased_always_on` an unsampled inherited parent silences the child (probed). Verify: with `-00` the tool exports nothing and prints one debug line "inherited parent not sampled"; a doc grep `grep -n -i 'sampled' README.md docs/*.md` finds the explanation.
15. **A wrapper over a CLI inherits by default, injects only on a documented contract.** MUST (CS-OBS-29 revised). Rationale: injection into a child that reads none is dead data; scrubbing breaks a CLI that does read it. Verify: C# `git ls-files -z 'src/*.cs' | xargs -0 -r grep -n -E 'Environment\[.(TRACEPARENT|TRACESTATE|BAGGAGE)|SetEnvironmentVariable'` prints nothing unless the tool's version gate is present.
16. **Keep a non-env carrier for steps that cannot inherit.** SHOULD. Rationale: sudo, docker without `-e`, ssh and dispatched workflows drop the environment. Verify: the tool offers a file or argument carrier (otel-cli `--tp-carrier`) and the CI template passes `-e TRACEPARENT` / `--preserve-env=TRACEPARENT` explicitly: `git ls-files -z '*.yml' '*.sh' | xargs -0 -r grep -n -E 'docker run|sudo ' ` then check each for the carrier.
17. **Pin the carrier package, and record why.** MUST. Rationale: Python's module is private, JS is `experimental/` 0.x with an api peer conflict, Java is incubator `-alpha`, Go is `v0.x`. Verify: `git ls-files -z 'package.json' 'pyproject.toml' 'go.mod' 'pom.xml' 'build.gradle*' | xargs -0 -r grep -n -E 'propagator-env-carrier|opentelemetry-api-incubator|propagators/envcar'` shows an exact pin and a comment.
18. **Do not use env propagation across containers, Pods or machines.** MUST NOT assume it. Rationale: blog: "does not ... propagate automatically between containers or Kubernetes Pods". Verify: any such hop in a pipeline template passes the context explicitly (`-e`, `env:`, job `outputs:`).

## AI-agent angle

| What an LLM gets wrong | Smallest mechanical check |
|---|---|
| Writes "the env-carrier spec is Release Candidate/Experimental" from older docs or the September blog | `grep -n -i -E 'release.candidate'` near `env` in generated docs; status line must carry "as of" and 1.63.0 |
| Assumes the SDK picks up `TRACEPARENT` at startup (it does for other languages' agents in some designs) | Section 10 test: run with `TRACEPARENT` set, assert the exported `trace_id` matches; no match means no extract call |
| Mutates `os.environ["TRACEPARENT"] = ...` or `Environment.SetEnvironmentVariable` then spawns | rule 4 greps |
| Writes `env["traceparent"]` lowercase (HTTP-header habit) | rule 6 grep; probed ignored on Linux |
| Imports `from opentelemetry.propagators.environment import ...` or `opentelemetry-propagator-env` (hallucinated or 2021-era Div95 fork) | The 1.45.3 module is `opentelemetry.propagators._envcarrier`; `python -c "from opentelemetry.propagators._envcarrier import EnvironmentGetter"` |
| Uses Go `os.Setenv("TRACEPARENT", ...)` globally, or builds a `Carrier` and extracts repeatedly | rule 3/4 greps; `envcar` doc says extract once |
| Invents `OTEL_ENV_CONTEXT_EXTRACT`, `OTEL_PROPAGATE_FROM_ENV` or `envContextExtraction` as real settings | Those are illustrative in issue 5398; `grep -n -E 'OTEL_ENV_CONTEXT_EXTRACT|envContextExtraction'` must find nothing outside quoted issue text |
| Forwards `OTEL_EXPORTER_OTLP_HEADERS` to children "so they can export" | rule 10 canary test |
| Passes `OTEL_SERVICE_NAME` to the child | row in the table; stub prints it |
| Adds `-e TRACEPARENT` but forgets `BAGGAGE`, or expects `docker run` to inherit | `docker run` probe: empty without `-e` |
| `npm i` the JS env-carrier alongside `sdk-trace-node` and hits ERESOLVE, then "fixes" by dropping the API pin | the lockfile keeps `@opentelemetry/api` at one version; `npm ls @opentelemetry/api` shows one entry or documents `--legacy-peer-deps` |
| Treats `TRACEPARENT` as safe because "it is only an id" | the sampled flag and the baggage are attacker-controlled input; rule 7/8/11 |
| Cites a Rust `opentelemetry-env-carrier` crate | none exists (issue 3285, 2026-12-04); `cargo search opentelemetry env carrier` finds none in the official org |

## Contested / evolving

- Automatic extraction and parent-versus-link: open in [issue 5398](https://github.com/open-telemetry/opentelemetry-specification/issues/5398) (2026-10-30). Likely direction: a standard setting taking `off`, `link`, `parent`, probably declarative-config first; the maintainer view is that automatic extraction fits zero-code instrumentation. Until it lands, every tool picks its own default and rule 7 asks for a switch. The sender-side hint idea (issue 4054) was closed stale and a participant asked to reopen it (issue 5398 comments, 2026-10-30).
- Default for a pipeline tool: otel-cli defaults to parent, issue 5398's proposal defaults to link. This guide chooses parent for a pipeline step and link for a long-running process, which is a judgment, not a spec rule.
- SDK maturity: the spec is Stable, SDKs lag: Python private module, JS experimental, Java incubator, Go v0.x, Rust none, .NET stable as of 1.21.0. Trend: expect Python and JS to promote within months; the tracker issue 4771 is still open as of 2026-12-04.
- Env-var names: the spec says propagators choose; W3C `TRACEPARENT`/`TRACESTATE`/`BAGGAGE` is the de facto set. The 2021 `OTEL_TRACE_PARENT` idea is dead.
- otel-cli maintenance: last release 2024-04-01 and last commit 2025-04-21; wrapper choice is owned by `lang-shell-powershell`.
- Windows case behaviour is documented in the spec and in SDK docs but was not probed here; .NET 1.21.0-rc.2 changed its snapshot behaviour in Nov 2026, which shows the area is still moving.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md | Raw spec file, status line and all normative text (primary) | main as of 2026-12-04 | The status quote, "MUST NOT spawn", normalisation, guidance |
| https://opentelemetry.io/docs/specs/otel/context/env-carriers/ | Rendered spec page (primary) | 2026-12-04 | Confirms the Stable status and the spawning sentence |
| https://github.com/open-telemetry/opentelemetry-specification/releases (tags v1.56.0, v1.59.0, v1.63.0 and 1.57-1.62 read) | Spec release notes (primary) | 2026-04-20 to 2026-11-23 | Beta, RC and Stable change lines |
| https://opentelemetry.io/blog/2026/environment-variable-context-propagation/ | Blog, Release Candidate call for feedback (primary) | 2026-09-11 | Source of the stale RC claim; lifecycle and security text |
| https://github.com/open-telemetry/opentelemetry.io/blob/main/content/en/blog/2026/environment-variable-context-propagation.md | Blog source with front matter date and author | 2026-09-11 | Dates the blog |
| https://github.com/open-telemetry/opentelemetry-specification/issues/5398 | Issue: automatic extraction, configuration, parent vs link (primary) | opened 2026-10-30, open | Settles conflict 3; proposed `off/link/parent` |
| https://github.com/open-telemetry/opentelemetry-specification/issues/740 | Original 2020 request for env carriers (primary) | 2020-07-25 to 2025-04-02 | History; `TRACEPARENT` vs `OTEL_TRACE_PARENT` naming debate |
| https://github.com/open-telemetry/opentelemetry-specification/issues/5040 | Stabilization issue (primary) | 2026-04-21 to 2026-11-03 | Closed 2026-11-03; feedback window |
| https://github.com/open-telemetry/opentelemetry-specification/issues/4771 | SDK implementation tracker (primary) | open 2026-12-04 | Which SDKs landed |
| https://www.w3.org/TR/trace-context-2/ | W3C Trace Context Level 2, CRD (primary) | 2024-03-28 | Field sizes, sampled/random flags, security of flags, tracestate limits |
| https://www.w3.org/TR/baggage/ | W3C Baggage, CR Snapshot (primary) | 2024-05-30 | 64 members, 8192 bytes, privacy |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/v1.63.0/specification/configuration/sdk-environment-variables.md | SDK env-var spec at 1.63.0 (primary) | 2026-11-23 | `OTEL_PROPAGATORS` default and values, sampler default |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/v1.63.0/specification/protocol/exporter.md | OTLP exporter spec at 1.63.0 (primary) | 2026-11-23 | `OTEL_EXPORTER_OTLP_HEADERS` format |
| https://github.com/open-telemetry/opentelemetry-python/blob/v1.45.3/opentelemetry-api/src/opentelemetry/propagators/_envcarrier.py | Python carrier source (primary) | 1.45.3, 2026-12-01 | No auto-extract; private module |
| https://github.com/open-telemetry/opentelemetry-dotnet/blob/core-1.21.0/src/OpenTelemetry.Api/Context/Propagation/EnvironmentVariableCarrier.cs and https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Api/CHANGELOG.md | .NET carrier and stabilization note (primary) | core-1.21.0, 2026-11-11 | Stable API, case-sensitivity change |
| https://github.com/open-telemetry/opentelemetry-go-contrib/tree/main/propagators/envcar | Go envcar source and doc (primary) | v0.72.0 | "Extract once" guidance |
| https://github.com/open-telemetry/opentelemetry-js/tree/main/experimental/packages/opentelemetry-propagator-env-carrier | JS carrier package (primary) | 0.302.0, 2026-12-02 | Usage, experimental status |
| https://github.com/open-telemetry/opentelemetry-java/tree/v1.68.0/api/incubator/src/main/java/io/opentelemetry/api/incubator/propagation | Java incubator carrier (primary) | 1.68.0-alpha | Javadoc on Windows case folding, `keys()` warning |
| https://github.com/open-telemetry/opentelemetry-cpp/blob/v1.30.0/api/include/opentelemetry/context/propagation/environment_carrier.h | C++ carrier header (primary) | v1.30.0, 2026-10-22 | Read-live caveat |
| https://github.com/open-telemetry/opentelemetry-swift-core/blob/2.6.0/Sources/OpenTelemetrySdk/Trace/Propagation/EnvironmentContextPropagator.swift | Swift carrier and deprecated propagator (primary) | 2.6.0, 2026-09-24 | Deprecation, non-normalised keys ignored |
| https://github.com/open-telemetry/opentelemetry-rust/issues/3285 and https://github.com/open-telemetry/opentelemetry-rust/pull/3574 | Rust carrier request and PR | open 2026-12-04 | Rust has none |
| https://github.com/equinix-labs/otel-cli (README, otelcli/config.go, root.go, exec.go) | Reference CLI behaviour | v0.4.5 2024-04-01; HEAD 2025-04-21 | `--tp-ignore-env`, `--tp-required`, `--tp-carrier` |
| https://man7.org/linux/man-pages/man2/execve.2.html | execve(2) | man-pages current | Per-string and total env limits, E2BIG |
| https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables | Windows environment variables | updated 2025-07-14 | 32,767 limit, inheritance |
| https://www.sudo.ws/docs/man/sudoers.man/ | sudoers(5) | current | `env_reset` default on |
| https://man.openbsd.org/sshd_config#AcceptEnv | sshd_config(5) | current | `AcceptEnv`, `PermitUserEnvironment` defaults |
| https://docs.docker.com/reference/cli/docker/container/run/ | docker run reference | current | `-e NAME` semantics |
| file:///home/mherwig/dev/ocx-sh/ocx/.claude/artifacts/adr_otel_telemetry.md, adr_exec_resolution_record.md:600, crates/ocx_env/src/lib.rs:85-100, crates/ocx_env/src/vars.rs:455-466, crates/ocx_package_manager/src/exec_env.rs:251-263 | Fleet ADR and code, read-only | ADR 2026-11-19; ocx v0.6.8-72 | The rejection, propagation classes, credential stripping |
| skills/csharp-quality-reference/observability.md:147 and .agents/research/telemetry-audit/{fleet-inventory,invocation-chains,exemplars,catalog-inventory}.md | Catalog rule CS-OBS-29 and fleet audits | 2026-11 | The rule under review and fleet counts |
| scratch/env-carrier/exp/ and exp-*.txt, versions.txt | Local experiment programs and outputs | 2026-12-04 | Reproduce section 10 |
