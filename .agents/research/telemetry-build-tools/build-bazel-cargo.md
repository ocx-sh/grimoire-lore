---
title: "Bazel and Cargo build telemetry: events to spans and metrics, cache truth, joining the CI run trace"
topic: build-bazel-cargo (telemetry-build-tools)
agent: deep-dive researcher (telemetry program, wave 2)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 19
scope: |
  Covers: Bazel 9.3.3 BEP / profile / execution log to OTLP, invocation identity, cache-hit truth, the fleet converter
  `bep_to_otlp.py` reviewed against TEL-CI-* and TEL-CORR-*; Cargo 1.100.1 `--timings`, `-Z build-analysis`, `--message-format=json`,
  sccache stats, nextest JUnit and libtest-json; per-build metric set and safe dimensions; two real experiments with a local collector.
  Not covered: Gradle, Maven, CMake, Nix (other dives), BES gRPC server deployments, Buildbarn/RBE internals, cargo-llvm-lines (pointer only:
  it prints LLVM IR line counts per function and emits no timing events, so it is a diagnosis tool, not a telemetry source; UNVERIFIED, not fetched).
---

# Bazel and Cargo build telemetry

## Contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Bazel: which stream carries what](#1-bazel-which-stream-carries-what)
   2. [Bazel: identity and the join to the CI trace](#2-bazel-identity-and-the-join-to-the-ci-trace)
   3. [Bazel: cache-hit truth](#3-bazel-cache-hit-truth)
   4. [Bazel: existing converters](#4-bazel-existing-converters)
   5. [Review of the fleet converter `bep_to_otlp.py`](#5-review-of-the-fleet-converter-bep_to_otlppy)
   6. [Bazel experiment: real BEP to OTLP, counted](#6-bazel-experiment)
   7. [Cargo: which stream carries what](#7-cargo-which-stream-carries-what)
   8. [Cargo: cache truth (sccache versus cargo `fresh`)](#8-cargo-cache-truth)
   9. [Cargo experiment: build-analysis, sccache, nextest to OTLP, counted](#9-cargo-experiment)
   10. [Per-build metric set and safe dimensions](#10-per-build-metric-set-and-safe-dimensions)
   11. [Worked mapping table](#11-worked-mapping-table)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Bazel has no native OpenTelemetry output and none is planned: the maintainer position (2026-10-19) is "I would rather have this implemented in a wrapper around Bazel"; the feature request is open, label P3. Build telemetry is therefore always a post-hoc conversion of the BEP, profile or execution log.
- BEP carries the whole build story as an event DAG; `BuildStarted.uuid` is the invocation id, `BuildMetadata` carries operator-chosen key-values, and `BuildMetrics` (one event at the end) carries wall time, critical path, per-runner action counts and action-cache statistics.
- Set the invocation id and CI identity yourself: `--invocation_id=<uuid>` (a settable UUID), `--build_metadata=KEY=VALUE` (repeatable) and `--tool_tag=<name>`. Measured on 9.3.3, all three come back in the BEP (`started.uuid`, `buildMetadata.metadata`, `optionsParsed.toolTag`).
- Pass the CI parent as `--build_metadata=TRACEPARENT=00-...`, not by reading `--client_env` out of the BEP. The BEP does hold `TRACEPARENT` (14 occurrences in one measured run, inside a dump of 55 distinct `--client_env` names), but that dump is a credential surface. `buildMetadata` is explicit, small and allowlistable.
- Bazel actions do NOT see the client `TRACEPARENT` by default: measured count of `^TRACEPARENT=` lines inside a genrule was 0 by default and 1 with `--action_env=TRACEPARENT`. A tool run by an action does not join the trace unless the build forwards it (`--action_env`, `--test_env`).
- Cache truth per action is not in the BEP `ActionExecuted` event (no cache field). Truth sources, in order: execution log spawn (`cacheHit`, `runner`, `targetLabel`, `mnemonic`), `BuildMetrics.actionSummary.runnerCount` (aggregate), `TestResult.executionInfo.strategy` (per test). `TestResult.cachedLocally` and `executionInfo.cachedRemotely` are narrower than they look.
- The fleet converter (`ocx-sh/ocx/scripts/bep_to_otlp.py`) is a careful reader (field allowlist, floors, cache by `strategy`), but it cannot join the job trace: measured, 3 invocations gave 3 unrelated traces and every root span had no parent, even though the BEP held `TRACEPARENT` in `buildMetadata`. It also emits no metrics, no action spans, and none of `cicd.pipeline.run.id`, attempt, task name.
- Existing public converters are thin: `chagui/besreceiver` (Collector receiver, Apache-2.0, v0.2.0 released 2026-04-24, 2 stars, 71 commits) is the only maintained one found; `cboggs/bep-to-otel` last pushed 2024-01-16, `ldx/bep2prom` 2023-02-25. None documents adopting a parent `TRACEPARENT`.
- Cargo `--timings` writes HTML only (`target/cargo-timings/cargo-timing.html`); there is no `--timings=json` in cargo 1.100.1 (measured: `unexpected value 'json' for '--timings'`). The machine-readable source is unstable `-Z build-analysis`: JSONL under `$CARGO_HOME/log/<run_id>.jsonl` with wall-clock timestamps per event.
- `-Z build-analysis` is unstable with schema evolution unresolved (tracking issue open, "JSON schema evolution" listed as unresolved). Pin the cargo version in the converter and treat unknown `reason` values as ignorable.
- `cargo build --message-format=json` has NO timestamps (measured: 28 lines, none with `timestamp` or `elapsed`); it is a result stream (`compiler-artifact`, `build-script-executed`, `build-finished`), not a timing stream. Stamping arrival time in a reader is a lie about start times.
- Cargo's `fresh` flag is NOT cache truth when sccache is the wrapper: measured warm run, `fresh:false` for all 19 `compiler-artifact` messages while sccache served 11 of 11 cacheable compiles from cache. Read sccache stats for compile-cache truth, `unit-fingerprint` events for Cargo's own incremental truth.
- sccache `--show-stats --stats-format json` counters are server-lifetime and cumulative (measured: warm run showed `compile_requests: 50` after a cold run of 25). Take a before/after delta or `--zero-stats` per build, and compute the ratio over cacheable requests only (`requests_not_cacheable` was 13 of 25 here: bins, proc-macros, incremental, build scripts).
- Nextest JUnit (`[profile.ci.junit] path = "junit.xml"`) records flaky tests as `<flakyFailure>` under a passing `<testcase>` (measured); libtest-json is experimental (`NEXTEST_EXPERIMENTAL_LIBTEST_JSON=1`, spec marked TODO) and marks the attempt as a `#N` name suffix (measured, `flaky#2`). Use JUnit for flaky counts.
- The per-build metric set is small: duration, critical-path duration, cache hit ratio (per cache tier), queue time, test count / failed / flaky, units or actions executed. Safe dimensions: command, exit code name, runner class, exec kind, cache result, mnemonic or target kind, test status. Never: target label, package@version, invocation id, run id, attempt.
- Join rule for both tools: the converter parents its invocation span on the CI `TRACEPARENT` and sets the same resource identity as every other step; verified end to end: 80 spans from 3 Bazel invocations, 1 cargo build and 3 nextest tests landed in ONE trace `4bf92f35...` under parent `00f067aa0ba902b7`.

## Findings

### 1. Bazel: which stream carries what

Bazel (9.3.3 used here; releases as of 2026-11-19: 10.0.0rc4, 9.3.3, 8.9.0 per `gh api repos/bazelbuild/bazel/releases`) offers four machine-readable outputs.

| Stream | Flag | Shape | Carries | Cost |
|---|---|---|---|---|
| BEP JSON | `--build_event_json_file=<path>` | one proto3-JSON object per line | lifecycle, targets, actions (with `--build_event_publish_all_actions`), tests, `BuildMetrics`, metadata | measured 130 KB cold, 102 KB warm for 8 targets |
| BEP binary | `--build_event_binary_file=<path>` | length-delimited protobuf | same events | 80 KB cold |
| BES | `--bes_backend=[SCHEME://]HOST[:PORT]` | gRPC stream | same events, live | needs a server |
| JSON trace profile | `--profile=<path>` (default on, `command-<invocation_id>.profile.gz`) | Chrome trace events, microseconds | threads, phases, critical path components | 43 KB cold |
| Execution log | `--execution_log_json_file=<path>` | one `SpawnExec` JSON object per spawn | per spawn `cacheHit`, `runner`, `mnemonic`, `targetLabel`, `metrics` | 31 KB, 10 spawns |

Sources: [Build Event Protocol](https://bazel.build/remote/bep) for the flags and the guarantees (`BuildStarted` first; every other event announced by an earlier one; delivery order is not announcement order; `BuildFinished` carries the exit code; the last event has `last_message`); [command-line reference](https://bazel.build/reference/command-line-reference) for `--build_event_json_file` ("write a JSON serialisation of the build event protocol", implies `--bes_upload_mode=wait_for_upload_complete`), `--build_event_publish_all_actions` ("Whether all actions should be published", default false) and `--tool_tag` ("A tool name to attribute this Bazel invocation to"); [JSON trace profile](https://bazel.build/advanced/performance/json-trace-profile) for the profile (`otherData` carries `build_id`; events are Chrome trace format with `ts`/`dur` in microseconds; a "Critical Path" row).

What the 9.3.3 BEP of a real 8-target `bazel test //...` run held (`scratch/build-bazel-cargo/bep_summary.out`):

```
== cold: 135 events {'started': 1, 'buildMetadata': 1, ..., 'progress': 52, 'fetch': 19, 'action': 19,
   'completed': 8, 'testResult': 2, 'testSummary': 2, 'finished': 1, 'buildMetrics': 1}
== warm: 63 events (action: 2)      # same server, nothing changed: up-to-date actions post no event
== remote: 97 events (action: 19)   # after `bazel clean`, remote cache serving
```

Facts that shape a converter:

- `ActionExecuted` events (`action`) carry `label`, `type` (the mnemonic, for example `Genrule`, `TestRunner`), `success`, `commandLine`, and `startTime`/`endTime` only for actions that actually ran (measured: of 19 `action` events in the cold run, 10 had `startTime`; the symlink-tree and manifest actions had none). Without `--build_event_publish_all_actions` only failed actions are published; the flag is needed for action spans ([besreceiver README via search result](https://github.com/chagui/besreceiver) states the same).
- `TargetComplete` has no timing (confirmed by the fleet converter's own docstring and by the cold run: `completed` objects carry `success` only). A target span's window must be derived from its actions, or left as a marker.
- `BuildMetrics` ([build_event_stream.proto](https://raw.githubusercontent.com/bazelbuild/bazel/master/src/main/java/com/google/devtools/build/lib/buildeventstream/proto/build_event_stream.proto)): `action_summary.runner_count[]` (`name`, `count`, `exec_kind`), `action_summary.action_cache_statistics`, `timing_metrics` (`cpu_time_in_ms`, `wall_time_in_ms`, `analysis_phase_time_in_ms`, `execution_phase_time_in_ms`, `critical_path_time`), `network_metrics.system_network_stats` (host-wide, not per build), `cumulative_metrics.instance_id` (server UUID).
- Critical path: the aggregate is `timing_metrics.critical_path_time` (measured cold 14.17 s, warm 0.66 s, remote 1.54 s). Per-action critical path lives only in the profile: category `critical path component` (4 events in the cold profile, measured).
- Queue time: per test in `TestResult.execution_info.timing_breakdown` (`queueTime`, `fetchTime`, `uploadTime`, `executionWallTime`, `networkTime`; all 0s except `executionWallTime` locally, `fetchTime` 0.080 s on a remote hit). Per spawn in the execution log `SpawnExec.metrics` (queue and setup time) per the [spawn.proto](https://github.com/bazelbuild/bazel/blob/master/src/main/protobuf/spawn.proto) summary.
- proto3 JSON omits default values, so absent `success` means false. The fleet converter documents this and handles it (`payload.get(field) is True`).
- `--execution_log_json_file` still works in 9.3.3 (measured), but spawn.proto says of the format "relatively costly to produce and results in very large files" and points to `--experimental_execution_log_compact_file` as the better alternative; deprecation of the JSON flag is not stated on that page. Treat the JSON log as a diagnostic input, not the default converter input.

### 2. Bazel: identity and the join to the CI trace

Flags (read from [CommonCommandOptions.java](https://raw.githubusercontent.com/bazelbuild/bazel/master/src/main/java/com/google/devtools/build/lib/runtime/CommonCommandOptions.java)): `--invocation_id` ("Unique identifier, in UUID format, for the command being run", empty default, UUID converter), `--build_metadata` ("Custom key-value string pairs to supply in a build event", repeatable), `--tool_tag` ("A tool name to attribute this Bazel invocation to").

Measured on 9.3.3 with `--invocation_id=11111111-1111-4111-8111-111111111111 --tool_tag=tel-exp --build_metadata=CICD_PIPELINE_RUN_ID=777 --build_metadata=CICD_RUN_ATTEMPT=2 --build_metadata=TRACEPARENT=00-4bf92f35...-00f067aa0ba902b7-01`:

```
started uuid= 11111111-1111-4111-8111-111111111111
buildMetadata {'metadata': {'CICD_PIPELINE_RUN_ID': '777', 'CICD_RUN_ATTEMPT': '2', 'TRACEPARENT': '00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01'}}
toolTag tel-exp
```
(`scratch/build-bazel-cargo/bep_summary.out`, command in `run-bazel.sh`)

Identity ladder for a Bazel invocation, matching TEL-CORR-02 / TEL-CI-02 (`../telemetry-correlation.md`):

1. Trace id and parent span id come from the CI `TRACEPARENT`, handed to Bazel as `--build_metadata=TRACEPARENT=$TRACEPARENT` (a wrapper or `.bazelrc` `try-import` of a generated rc file does this). The converter reads it from `buildMetadata`.
2. If absent, derive the trace id from the CI run exactly as TEL-CI-02 says (sha256 of run id and attempt), never from the invocation UUID.
3. Invocation span id: `sha256(invocation uuid, "invocation")[:16]` (deterministic, verified: re-sending the same BEP yields the same span ids, so a duplicate send overwrites instead of doubling).
4. The invocation UUID itself is an attribute (`bazel.invocation.id`), never a metric dimension (TEL-CI-09).
5. `--invocation_id` must be unique per invocation: derive it per call from run id, attempt, job and a step counter, never per run, or a retry or a second `bazel` call in the same job collides. The full help text was truncated in the fetch; whether Bazel rejects a reused id is UNVERIFIED.

Why not just let Bazel mint it: the fleet converter's trace id is the invocation UUID hex (`bep_to_otlp.py:577-587`), so the Bazel trace and the job trace can never meet. The invocation UUID is useful as a join key into BES UIs (`--bes_results_url` appends it), not as a trace id.

`TRACEPARENT` and actions: measured with a genrule that counts `^TRACEPARENT=` in its environment (`scratch/build-bazel-cargo/run-envprobe.sh`):

```
default:           0
--action_env:     1
```
Bazel's own remote-caching page says only variables passed with `--action_env` enter the action definition ([remote caching](https://bazel.build/remote/caching)). A trace id in `--action_env` would also change every action key and destroy cache hits (it is a per-run value), so never forward `TRACEPARENT` through `--action_env`; use `--test_env`-style forwarding only for tests whose tool must join the trace, and accept the cache cost for those tests (the `--test_env` cache effect is UNVERIFIED here; the same keying logic is the expectation, not a measurement).

### 3. Bazel: cache-hit truth

Observed matrix, Bazel 9.3.3, local `bazel-remote` v2.6.2 at `127.0.0.1:44302`, `--disk_cache=` empty, tests `t_pass` (passes) and `t_fail` (fails), 6 genrules (`scratch/build-bazel-cargo/bep_summary.out`, `execlog_summary.out`):

| run | `testResult.executionInfo.strategy` (`t_pass`) | `cachedLocally` | `cachedRemotely` | `runnerCount` | exec-log spawns |
|---|---|---|---|---|---|
| cold, remote cache empty | `processwrapper-sandbox` | absent | absent | `processwrapper-sandbox` 10, `internal` 11 | 10 spawns, `cacheHit` false for all |
| warm, same server, nothing changed | `{}` (empty object) | **true** | absent | `remote cache hit` 1, `processwrapper-sandbox` 1, `internal` 1 | not collected for this run |
| after `bazel clean` + server shutdown | `remote cache hit` | absent | **true** | `remote cache hit` 9 (`execKind: Remote`), `processwrapper-sandbox` 1, `internal` 11 | 6 Genrule + 3 TestRunner `remote cache hit` with `cacheHit` true; 1 TestRunner `processwrapper-sandbox` `NON_ZERO_EXIT` |

Readings:

- A failed test is never a cache hit: `t_fail` ran in all three runs (strategy `processwrapper-sandbox`, `exitCode: 1`). A hit-ratio that counts failing tests as misses will under-read a green main and over-read a broken branch; segment by test status (`passed`, `failed`) before comparing.
- The "warm same server" state has no `strategy` at all: `executionInfo: {}`, `cachedLocally: true`. It is the in-memory action cache, nothing ran, and on an ephemeral CI runner it never occurs (a new server per job). It is also invisible in `runnerCount` for non-test actions: `actionsExecuted` was 2, but `actionsCreated` was absent in that event. Count it as its own tier, "action-cache", never as "remote".
- `ActionExecuted` has no cache field. Per-action cache truth needs the execution log (spawn `runner` is `remote cache hit` or `disk cache hit` on a hit per [spawn.proto](https://github.com/bazelbuild/bazel/blob/master/src/main/protobuf/spawn.proto)). The aggregate truth is `runnerCount`: hits are runners named `remote cache hit` and `disk cache hit` with `execKind: Remote`.
- Spawn count and BEP `TestResult` count differ: 4 `TestRunner` spawns in the exec log versus 2 `testResult` events in the cold BEP. The reason (test attempts, XML generation, or both) is UNVERIFIED; do not equate spawn counts with test counts.
- The fleet doc claims `cachedRemotely` is true for a `--disk_cache` hit with no remote cache configured, and that `cachedLocally` is false for a disk hit. I did not run a disk-cache lane, so this is UNVERIFIED by me; it is consistent with the proto comment ("True if the attempt was a remote cache hit") only if Bazel classes the disk cache as remote, and `runnerCount` naming a `disk cache hit` with `execKind: Remote` (fleet doc quote) fits that. The rule below (key on `strategy` / `runnerCount`, not on the two booleans) does not depend on it.
- Deprecated fields to avoid: `ActionSummary.remote_cache_hits` is marked deprecated in the proto.
- Do not infer hits from stdout: [Bazel caching docs](https://bazel.build/remote/caching) say Bazel's output is "not a good signal for estimating cache hits" because the remote cache stores those streams too.

Hit ratio definition that matches the data (implemented in the reference converter, measured outputs 0, 0.5 and 0.9 for cold, warm, remote): `hits / executed` where `hits` is the sum of `runnerCount` entries named `remote cache hit` or `disk cache hit`, and `executed` is the sum of entries with `execKind` `Local` or `Remote`. The `internal` runner (11 of 19 actions here: manifests, symlink trees) is excluded because it is neither a hit nor a miss. The 0.5 for warm shows the weakness: the single in-memory hit is not in the numerator; report the action-cache tier separately.

### 4. Bazel: existing converters

| Tool | What it is | Status (as of 2026-12-04, from `gh api`) | Shape | Fit |
|---|---|---|---|---|
| [`chagui/besreceiver`](https://github.com/chagui/besreceiver) | OTel Collector receiver for BES gRPC, built with OCB | Apache-2.0, 2 stars, last push 2026-04-30, releases v0.1.0 (2026-03-17) and v0.2.0 (2026-04-24) | spans `bazel.build` > `bazel.target` > `bazel.action`/`bazel.test`, plus `bazel.fetch`, `bazel.metrics`; trace id `SHA-256(uuid)[0:16]`; PII attributes gated by `include_*` options; per-key filtering of `bazel.metadata.<key>` | the only maintained converter found; needs `--bes_backend` and a custom Collector build; no documented adoption of a parent `TRACEPARENT` (grep of its attribute doc found none; code not read, so UNVERIFIED) |
| `cboggs/bep-to-otel` | BEP file to OTel | MIT, 0 stars, last push 2024-01-16 | unknown (fleet doc: README one line) | abandoned |
| `ldx/bep2prom` | BEP to Prometheus | Apache-2.0, last push 2023-02-25 | metrics only | abandoned |
| `EngFlow/bazel_invocation_analyzer` | profile reader that gives advice | Apache-2.0, 117 stars, last push 2025-10-23 | not telemetry | analysis aid |
| fleet `bep_to_otlp.py` | stdlib BEP file to OTLP/HTTP JSON | in-repo | see section 5 | purpose-built |
| "conduit" (JSGette, mentioned in issue #19158 on 2026-10-09) | external project producing OTel traces | not inspected | UNVERIFIED | name only |

The besreceiver span ids are deterministic ([ADR 0001](https://github.com/chagui/besreceiver/blob/main/docs/adr/0001-deterministic-span-ids.md) title; content not read), the same property the reference converter needs for idempotent re-send. The besreceiver docs say cached `Fetch` hits produce no event and therefore no span, and state that `bazel.run` has a standalone-span path when `ExecRequestConstructed` arrives after `BuildFinished`: converters must tolerate post-`BuildFinished` events, which matches the BEP ordering guarantee.

Upstream stance: [bazelbuild/bazel#19158](https://github.com/bazelbuild/bazel/issues/19158) "Integrate with OpenTelemetry": open, P3, no assignee; maintainer meisterT (2026-10-19): "I would rather have this implemented in a wrapper around Bazel." Do not plan for native spans in Bazel 9 or 10.

### 5. Review of the fleet converter `bep_to_otlp.py`

File: `/home/mherwig/dev/ocx-sh/ocx/scripts/bep_to_otlp.py` (1812 lines; the same file exists in `ocx-sh/ocx-mirror/scripts/`). I ran it unchanged against my three BEPs (`PYTHONDONTWRITEBYTECODE=1 OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:44300 GITHUB_RUN_ID=777 GITHUB_REPOSITORY=x/y python3 .../bep_to_otlp.py --bep <file> --min-targets 1`), read-only.

What it maps (`bep_to_otlp.py:577-663`):

| BEP | OTLP |
|---|---|
| `started.uuid`, `startTimeMillis` | `bazel.build` span (name), trace id = uuid hex (`:577-587`), attrs `bazel.kind=summary`, `bazel.build_id`, `bazel.target_count`, `bazel.success` |
| `completed` (one per target) | `target` span named by label; attrs `bazel.target`, `bazel.success`, `bazel.duration_ms`, `bazel.cache` |
| `testResult.executionInfo.strategy`, `testAttemptStartMillisEpoch`, `testAttemptDurationMillis` | span window and `bazel.cache` in {`remote`, `disk`, `action`, `executed`} (`:395-425`) |
| `finished.overallSuccess`, `finishTimeMillis` | span end and status |
| environment | resource `service.name=bazel-build`, `ocx.source=ci|local`, `ci.run_url` (`:665-690`) |

Measured result at the collector (3 invocations, 8 targets each): `{'bazel.build': 3, 'target': 24} traces 3`, all roots `parent=None`, trace ids `11111111111141118111111111111111`, `22222222...`, `33333333...` (= the invocation UUIDs). `bazel.cache` values seen: `action`, `executed`, `remote`. Resource: `service.name=bazel-build`, `ocx.source=ci`, `ci.run_url=https://github.com/x/y/actions/runs/777`.

Review against the wave-1 rules:

| Rule | Verdict | Evidence |
|---|---|---|
| TEL-CI-01 one trace per run attempt, link N-1 | violates | 3 invocations = 3 traces; no attempt anywhere (only `ci.run_url`, which has no attempt) |
| TEL-CI-02 derive (or adopt) the trace id from the run | violates | trace id is the invocation UUID; `buildMetadata` `TRACEPARENT` ignored (root parent empty in the collector output) |
| TEL-CORR-01/02 adopt `TRACEPARENT`, ladder | violates | reads neither env `TRACEPARENT` nor `buildMetadata`; `buildMetadata` is deliberately outside `READ_FIELDS` |
| TEL-CI-06 resource attributes | violates | no `cicd.pipeline.run.id`, no attempt, no `cicd.pipeline.task.name`; vocabulary `ocx.source`, `ci.run_url` |
| TEL-CI-09 run ids not on metrics | not applicable | emits no metrics at all; so no cache hit ratio, critical path, queue time reach a metrics backend |
| TEL-CORR-06/07 no secrets | satisfied, and notably careful | per-field read allowlist, BEP never persisted, secret scanner for the escaped `=` spelling (docstring lines 66-110) |
| Cache truth | satisfied for tests | keys on `executionInfo.strategy`, treats unknown strategies as `executed`, handles the empty `executionInfo` |
| Span granularity | partial | no action spans; non-test targets get zero-width markers at invocation start |

Can it join the job trace? Not as written. The smallest change that makes it join, in order: (1) read `buildMetadata.metadata.TRACEPARENT` (allowlist that one key) and use its trace id and span id as trace id and `parentSpanId`; (2) fall back to the TEL-CI-02 derivation; (3) put `cicd.pipeline.run.id` and the attempt on the resource instead of `ci.run_url`; (4) have the wrapper pass `--build_metadata=TRACEPARENT=...`. My reference converter does 1 and 4 in about 20 lines (section 6). The converter's strengths (floors, drop accounting via `partialSuccess.rejectedSpans`, credential hygiene) should be kept.

Correction to the fleet doc worth recording: the fleet converter's docstring says the BEP is "already JSON ... one JSON object per line ... written by Bazel's own proto3-JSON printer"; measured here, `--execution_log_json_file` is NOT line-delimited (pretty-printed concatenated objects; a line-by-line `json.loads` fails with `Extra data`). Use `JSONDecoder.raw_decode` as in `scratch/build-bazel-cargo/execlog_summary.py`.

### 6. Bazel experiment

Setup (all local, `scratch/build-bazel-cargo/`): Bazel 9.3.3 binary, workspace `ws_MODULE.bazel` + `ws_BUILD.bazel` (6 genrules with `sleep`, 2 `sh_test`), `bazel-remote` v2.6.2 on `127.0.0.1:44302`, OpenTelemetry Collector contrib 0.166.0 on `127.0.0.1:44300` with a `file` exporter (`collector.yaml`). Containers `tel-w2-build-bazel-cargo-cache` and `tel-w2-build-bazel-cargo-col`, removed afterwards (`down.sh`). Raw BEPs stay out of the worktree (they hold the client environment; the fleet converter's finding that a BEP is a credential dump stands: measured 55 distinct `--client_env` names).

```
sh scratch/build-bazel-cargo/run-bazel.sh
cold exit=3   (t_fail fails by design)   warm exit=3   remote exit=3
python3 -I scratch/build-bazel-cargo/bep_to_otlp_ref.py <bep> <execlog> http://127.0.0.1:44300
```

Counts at the collector (`scratch/build-bazel-cargo/ref-converter-collector.out`):

| run | BEP events | reference spans | notes |
|---|---|---|---|
| cold | 135 | 19 | 1 invocation + 8 targets + 8 timed actions + 2 tests |
| warm | 63 | 12 | up-to-date actions post no event |
| remote | 97 | 19 | 7 of 8 timed actions tagged `bazel.cache.hit=true` |
| total | 295 | 50 (+ 26 metric datapoints) | `traces 1`: all three roots parented on `00f067aa0ba902b7` in trace `4bf92f3577b34da6a3ce929d0e0e4736` |

Fleet converter on the same BEPs: 9 spans each (1 + 8 targets), 27 total, 3 separate traces. Ratio: the reference mapping emits 50 spans from the same inputs because it adds action and test spans, and it is the only one that joins.

Metric values from the reference converter (`ref-converter-values.out`): `bazel.build.duration` 49.495 s / 7.6 s / 18.774 s; `bazel.build.critical_path.duration` 14.17 s / 0.66 s / 1.54 s; `bazel.build.cache.hit_ratio` 0 / 0.5 / 0.9.

Not measured: BES streaming (no `--bes_backend` run), disk-cache lane, Windows, a build with real C++/Rust rules, and span count growth for a large build (`bazel.action` spans scale with executed actions; besreceiver caps selected high-cardinality list attributes, default 50 patterns, which is a cap on an attribute list, not on span count).

### 7. Cargo: which stream carries what

Cargo 1.100.1 (2026-11-05), rustc via `rustup`, `RUSTC_BOOTSTRAP=1` to reach `-Z` flags on stable (a research-only shortcut; a real pipeline pins a nightly or waits for stabilization).

| Stream | How | Shape | Carries | Timestamps |
|---|---|---|---|---|
| `--timings` | `cargo build --timings` | HTML at `target/cargo-timings/cargo-timing.html` plus a timestamped copy ([timings doc](https://doc.rust-lang.org/cargo/reference/timings.html)) | unit graph, concurrency, per-unit total and codegen time | relative seconds inside an embedded `UNIT_DATA` array (measured: `start`, `duration`, `unblocked_units`, `sections`) |
| `--timings=json` | n/a | rejected: `error: unexpected value 'json' for '--timings' found` (cargo 1.100.1, `-Zunstable-options` and `RUSTC_BOOTSTRAP=1`) | | |
| `-Z build-analysis` | `CARGO_BUILD_ANALYSIS_ENABLED=true cargo -Z build-analysis build ...` | JSONL at `$CARGO_HOME/log/<run_id>.jsonl` ([unstable docs](https://doc.rust-lang.org/cargo/reference/unstable.html): "JSONL build logs in `$CARGO_HOME/log/`, one file per invocation") | `build-started`, `resolution-*`, `unit-graph-*`, `unit-registered`, `unit-fingerprint`, `unit-started`, `unit-rmeta-finished`, `unit-finished` | RFC 3339 `timestamp` on every event plus `elapsed` seconds |
| `--message-format=json` | `cargo build --message-format=json` | JSONL on stdout ([external tools](https://doc.rust-lang.org/cargo/reference/external-tools.html)) | `compiler-message`, `compiler-artifact` (with `fresh`), `build-script-executed`, `build-finished` | none (measured) |
| `--unit-graph` | `-Z unstable-options` | one JSON object, builds nothing | static graph | none |
| `cargo report` | `cargo report sessions|timings|rebuilds` | replays the analysis log | | |

Measured `-Z build-analysis` log of a cold build of the test crate (`serde`, `serde_json` and 9 more crates; 26 units): 120 events: `unit-registered` 26, `unit-fingerprint` 26, `unit-started` 26, `unit-finished` 26, `unit-rmeta-finished` 11, plus 5 phase events. The `unit-fingerprint` event carries the Cargo incremental verdict: `status` `new` (cold, 26 of 26), `dirty` with `cause.dirty_reason` (after `touch build.rs`: `fs-status-outdated`), `fresh` (no-op build, 26 of 26, zero `unit-started`).

Build scripts and proc-macros: a build script is two units (compile, mode `todo`, target `build-script`; and run, mode `run-custom-build`); the measured `build.rs` with a 700 ms sleep showed `duration` 0.68 s for the compile unit and 0.73 s for the run unit in `UNIT_DATA`. Proc-macro crates are ordinary units whose `target.kind` is `proc-macro` in `unit-registered`.

Hazards of the build-analysis log: the first event `build-started` carries the full `command` argv and `cwd` (measured: the absolute path of the working directory, which here is under a user home). Export neither as a span attribute without redaction (PII, signal-shape rule on bounded attributes). `run_id` has the form `20261204T012115166Z-a25ff252a8d704f2`: the trailing hash was identical across my three builds of the same manifest, so it identifies the workspace, not the build; the leading timestamp makes it unique per machine only to the millisecond. Use it as an attribute, never as a trace id or idempotency key. Stability: [tracking issue #15844](https://github.com/rust-lang/cargo/issues/15844) is open (S-waiting-on-feedback), lists "JSON schema evolution" and a temporary `run_id` as unresolved ("We should revisit before stabilization"), gives no stabilization date.

First-run oddity, recorded as observed: with `cargo -Zbuild-analysis ...` (no space) the run printed `warning: ignoring 'build.analysis' config, pass -Zbuild-analysis to enable it` and wrote no log; with `cargo -Z build-analysis ...` it logged. Cause UNVERIFIED; the first run also had a fresh `CARGO_HOME`. Use the spaced form and assert that a log file appeared (rule below).

### 8. Cargo: cache truth

sccache 0.20.1 (release 2026-11-24, [mozilla/sccache](https://github.com/mozilla/sccache)) as `RUSTC_WRAPPER`; local disk cache, server pinned to port 44310 (`SCCACHE_SERVER_PORT`). Measured (`scratch/build-bazel-cargo/sccache_cold.json`, `sccache_warm.json`):

| | cold | warm (target dir deleted) |
|---|---|---|
| cargo `compiler-artifact` with `fresh:false` | 19 of 19 | 19 of 19 |
| sccache `compile_requests` (cumulative) | 25 | 50 |
| `cache_hits.counts` (cumulative) | `{}` | `{"Rust": 11}` |
| `cache_misses.counts` (cumulative) | `{"Rust": 11}` | `{"Rust": 11}` |
| `requests_not_cacheable` (cumulative) | 13 | 26 |
| `not_cached` reasons (cold) | `crate-type (bin)` 7, `incremental` 1, `crate-type (proc-macro)` 1, `missing input` 3, `-` 1 | |
| `cache_writes` | 11 | |

Consequences:

- `fresh` in `compiler-artifact` is "true if the existing artifacts were up to date and rustc didn't run, false if rustc ran" ([external tools](https://doc.rust-lang.org/cargo/reference/external-tools.html)); with sccache as the wrapper rustc "ran" (the wrapper), so `fresh:false` says nothing about a compile-cache hit. Two caches, two truths: Cargo fingerprint (`unit-fingerprint.status`) and sccache (`cache_hits`).
- Counters are server-lifetime. The warm hit ratio computed naively is `11 / (11 + 11) = 0.5`; the delta is `11 / (11 + 0) = 1.0` (reference converter output: `sccache delta hits/miss 11 0`). Take the delta around the build or call `sccache --zero-stats` first. Stop the server per job, or run it with `SCCACHE_IDLE_TIMEOUT=0` as here, otherwise a long-lived runner leaks counts between jobs.
- Denominator: `cache_hits + cache_misses`, not `compile_requests` (which counts probe invocations such as compiler version queries: 25 requests for 12 executed). `requests_not_cacheable` is bins, proc-macros, incremental crates and build scripts (the README notes crates that invoke the system linker cannot be cached; [sccache README](https://github.com/mozilla/sccache/blob/main/README.md)). Report it as its own number so a low ratio can be attributed.
- Incremental compilation interacts: `incremental` appears in `not_cached`; a dev profile with incremental on caches nothing for those crates. A CI pipeline should set `CARGO_INCREMENTAL=0` for cache measurements (standard sccache practice; not re-measured here).
- `--stats-format json` is absent from the fetched README page but works in 0.20.1 (measured); the JSON keys above are the observed schema, version-pinned to 0.20.1.

### 9. Cargo experiment

Command lines (`scratch/build-bazel-cargo/`, crate in `crate_Cargo.toml`, `crate_build.rs`, `crate_lib.rs`, `crate_nextest.toml`):

```
RUSTC_BOOTSTRAP=1 CARGO_BUILD_ANALYSIS_ENABLED=true RUSTC_WRAPPER=<sccache> \
  cargo -Z build-analysis build --manifest-path crate/Cargo.toml --timings --message-format=json
cargo nextest run --manifest-path crate/Cargo.toml --profile ci --no-fail-fast        # retries=2, junit path set
NEXTEST_EXPERIMENTAL_LIBTEST_JSON=1 cargo nextest run ... --message-format libtest-json
TRACEPARENT=00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01 python3 -I cargo_to_otlp_ref.py <log> <sccache before> <sccache after> junit.xml http://127.0.0.1:44300
```

Nextest result: `Summary [0.135s] 3 tests run: 2 passed (1 flaky), 1 failed`; exit code 100 (test failure). JUnit (`junit.xml`, bodies elided): `<testcase name="t::flaky" ...><flakyFailure ... time="0.152" type="test failure with exit code 101">` under a testcase with its own `time="0.017"`, and the failing test with `<failure>` (confirming [the nextest JUnit doc](https://nexte.st/docs/machine-readable/junit/): "one `<flakyFailure>` per failed attempt and no `<failure>` element"). Hazards: `timestamp` carries the local offset (`+01:00`), and `<system-out>` of a flaky or failing test carries panic text and file paths: PII and secrets reach the span if copied; the reference converter reads only name, class, timestamp, time and the element names.

libtest-json (experimental; [doc](https://nexte.st/docs/machine-readable/libtest-json/): "not yet stable", tracking issue 1152, field list TODO): measured 8 lines; the retried test appears as `telcrate::telcrate$t::flaky#2` with `event: ok`, and the failing test as `...bad#3` with `event: failed`; the `#N` suffix is the attempt number. Use JUnit for flaky counts; libtest-json is a live stream only when stability does not matter.

Counts at the collector for the cargo run (cold-build log, 120 events): 26 unit spans plus 1 root plus 3 nextest test spans = 30 spans, 8 metric datapoints; the combined collector file then held 80 spans in one trace and 34 metric datapoints (`ref-converter-collector.out` second run). Event-to-span ratio: 120 log events became 27 build spans; `unit-registered`, `unit-fingerprint`, `unit-rmeta-finished` and phase events became attributes or nothing, never separate spans. The 19 `compiler-artifact` messages are a subset of the 26 units (the rest are build-script compile/run units, 7 `build-script-executed`), so counting `compiler-artifact` lines undercounts units by 7.

Not measured: Windows or macOS cargo behaviour; `-Zsection-timings` output (flag accepted, section data not inspected); critical path for Cargo (Cargo emits `unblocked` edges per `unit-finished`, from which a critical path is computable, but that computation was not performed); release-profile and multi-target builds.

### 10. Per-build metric set and safe dimensions

Units in seconds, count units singular in braces, no unit in the name (signal-shape rules 8 and 9, `../telemetry-schema/signal-shape-and-cardinality.md`).

| Metric (instrument) | Bazel source | Cargo source | Dimensions (max values) |
|---|---|---|---|
| `build.duration` (histogram, s) | `timing_metrics.wall_time_in_ms` | `build-started` to last `unit-finished` | `tool` (2), `outcome` (3) |
| `build.critical_path.duration` (histogram, s) | `timing_metrics.critical_path_time` | derived from `unit-finished.unblocked` (not measured) | `tool` |
| `build.actions` / `build.units` (counter, `{action}`/`{unit}`) | `runnerCount[]` | `unit-started` count | `runner` (about 6: `remote cache hit`, `disk cache hit`, `processwrapper-sandbox`, `linux-sandbox`, `local`, `internal`), `exec_kind` (3) |
| `build.cache.hit_ratio` (gauge, `1`) or two counters | `hits / executed` from `runnerCount` | `sccache` delta `hits / (hits + misses)` | `cache.tier` (`remote`, `disk`, `action`, `sccache`), never per target |
| `build.queue.duration` (histogram, s) | `timingBreakdown.queueTime` per test; spawn `metrics` | not emitted by Cargo; concurrency "Waiting" is in the HTML graph only | `tool` |
| `test.count` (counter, `{test}`) | `testSummary.overall_status` | JUnit testcases | `status` (`passed`, `failed`, `flaky`, `skipped`) |
| `test.flaky` (counter, `{test}`) | `overall_status` FLAKY: UNVERIFIED not fetched | JUnit `flakyFailure` count | `tool` |
| `build.fresh_units` (counter) | n/a | `unit-fingerprint.status` in {`fresh`, `dirty`, `new`} | `fingerprint.status` (3) |
| `build.invocations` (counter) | one per BEP | one per log | `tool`, `outcome` (`exit_code.name`) |

Safe dimensions (bounded, stable): tool, command (`build`, `test`, `run`), outcome / exit code name (`SUCCESS`, `TESTS_FAILED`, `BUILD_FAILURE`, ...), runner class, exec kind, cache tier, test status, mnemonic (tens, bounded by rule set: acceptable with an explicit cap), Cargo target kind (`lib`, `bin`, `proc-macro`, `custom-build`), fingerprint status. Unsafe: target label (one per target, unbounded across repos), package@version, invocation id, run id, attempt, commit, branch, working directory, command line. Rationale and measured cost: the cardinality experiment in `../telemetry-schema/signal-shape-and-cardinality.md` section 6 (SDK limit leaves 80% of counts without attribution once exceeded). Target labels and package names stay on spans, where they are free.

Flaky tests: nextest gives `flakyFailure` per attempt in JUnit (verified). For Bazel, the BEP `TestSummary`/`TestResult` carry attempts; a `FLAKY` overall status exists in Bazel's test model but I did not fetch the enum, so flaky counting from BEP is UNVERIFIED.

### 11. Worked mapping table

Event to span, metric or attribute, as implemented in `bep_to_otlp_ref.py` and `cargo_to_otlp_ref.py` and verified at the collector:

| Source event | Span | Metric | Attributes (span) |
|---|---|---|---|
| Bazel `started` + `finished` | `bazel <command>` (child of CI `TRACEPARENT` span), id `sha256(uuid,"invocation")[:16]` | `build.duration` | `bazel.invocation.id`, `bazel.command`, `bazel.exit_code.name/code`, `bazel.tool_tag`, `cicd.pipeline.run.id` (from `buildMetadata`) |
| Bazel `buildMetadata.TRACEPARENT` | sets trace id and parent span id | | |
| Bazel `completed` | target span named by label, window = min/max of its timed actions | | `bazel.target`, `bazel.target.success` |
| Bazel `action` (timed) | span named by `type` (mnemonic), parent target | | `bazel.target`, `bazel.action.mnemonic`, `bazel.action.success`, from exec log: `bazel.runner`, `bazel.cache.hit` |
| Bazel `testResult` | `bazel.test` | `build.queue.duration` (sum of `queueTime`) | `bazel.test.status`, `bazel.cache.tier` (= `strategy`, or `action-cache` when empty) |
| Bazel `buildMetrics` | none | `build.actions` per runner, `build.duration`, `build.critical_path.duration`, `build.execution_phase.duration`, `build.cpu.time`, `build.cache.hit_ratio` | runner class and exec kind only |
| Bazel `progress`, `fetch`, `configured`, `namedSetOfFiles`, `structuredCommandLine`, `workspaceStatus` | none | none | not read (`structuredCommandLine` holds env and rc flags: credential surface) |
| cargo `build-started` / last `unit-finished` | `cargo build` (child of CI `TRACEPARENT` span) | `build.duration` | `cargo.run_id`, `cargo.units`; NOT `command`, `cwd` |
| cargo `unit-registered` + `unit-started` + `unit-finished` | `<mode> <target>` per unit | `build.units` | `cargo.package` (name@version), `cargo.target.kind`, `cargo.unit.mode`, `cargo.fingerprint` |
| cargo `unit-fingerprint` | none (attribute on the unit span) | `build.fresh_units` by status | status |
| sccache stats delta | none | `sccache.requests{result=hit|miss}`, `sccache.hit_ratio` | |
| nextest JUnit testcase | `nextest.test` | `test.count`, `test.flaky`, `test.failed` | suite, case, `test.flaky`, retry count |
| cargo `--message-format=json` | none (no timestamps) | optional unit counts | use only for artifact paths and `build-finished.success` |

## Normative guidance candidates

1. Rule: A build wrapper hands the CI parent to Bazel as `--build_metadata=TRACEPARENT=$TRACEPARENT` (and `--build_metadata=CICD_PIPELINE_RUN_ID=...`, the attempt), plus `--tool_tag=<ci system>`; it never relies on the converter reading `--client_env`. Rationale: `buildMetadata` is explicit and allowlistable; the environment dump is a credential surface (measured 55 `--client_env` names). Verify: `git ls-files -z '.bazelrc' '*.bazelrc' '*.sh' '*.yml' '*.yaml' '*.toml' | xargs -0 -r grep -n -E 'build_metadata=TRACEPARENT'` returns the wrapper or rc file; and a BEP produced by it contains `"buildMetadata"` with a `TRACEPARENT` key (`grep -c TRACEPARENT bep.json`).
2. Rule: A BEP-to-OTLP converter takes its trace id and parent span id from the `TRACEPARENT` in `buildMetadata`, falls back to the TEL-CI-02 derivation, and never uses the invocation UUID as the trace id. Rationale: UUID-derived trace ids (fleet `bep_to_otlp.py:577-587`) create one unrelated trace per invocation (measured: 3 invocations, 3 traces, roots with no parent). Verify: run the converter on a BEP whose metadata has a known `TRACEPARENT` and assert every exported `traceId` equals it and every root has `parentSpanId` equal to its span id (`check_collector.py` style assertion).
3. Rule: Give every `bazel` call in CI its own `--invocation_id` derived from run id, attempt, job and a per-step counter; treat it as an attribute, never as a trace id or metric dimension. Rationale: a shared id collides across retries and multiple calls in one job; metric use breaks TEL-CI-09. Verify: `git ls-files -z '*.sh' '*.yml' '*.yaml' '*.toml' | xargs -0 -r grep -n -E -e '--invocation_id=[^$ ]+$'` finds no literal constant; reviewer reads the derivation.
4. Rule: Never forward `TRACEPARENT`, `BAGGAGE` or OTLP headers with `--action_env`, `--repo_env` or `--client_env`-style rc lines; forward only through `--test_env` for named tests that must join the trace. Rationale: a per-run value in an action's environment changes the action key and kills cache hits (inference from the [caching doc](https://bazel.build/remote/caching); not measured), and headers are secrets (TEL-CORR-06). Verify: `git ls-files -z '.bazelrc' '*.bazelrc' | xargs -0 -r grep -n -E -e '(action_env|repo_env)=(TRACEPARENT|BAGGAGE|OTEL_)'` returns nothing.
5. Rule: Pass `--build_event_publish_all_actions` and `--execution_log_json_file` (or the compact log) only on diagnostic or sampled lanes, never on every CI build; the default converter input is `--build_event_json_file`. Rationale: the execution-log format is "relatively costly to produce and results in very large files" ([spawn.proto](https://github.com/bazelbuild/bazel/blob/master/src/main/protobuf/spawn.proto)); the fleet measured 9.1 MB for a two-target build. Verify: `git ls-files -z '.bazelrc' '*.bazelrc' '*.yml' '*.yaml' | xargs -0 -r grep -n -E -e 'execution_log_(json|binary)_file'` appears only on lanes named in the rule's allow-list.
6. Rule: A BEP input file lives outside the checkout and any cache directory, is deleted by a `defer`/`trap`/`if: always()` step, and is never uploaded as an artifact. Rationale: it contains the client environment and rc-file flags on every invocation, failed ones included. Verify: `git ls-files -z '*.yml' '*.yaml' '*.sh' '*.toml' | xargs -0 -r grep -n -E -e 'build_event_(json|binary)_file=' ` then confirm each path is under `mktemp -d` and no `upload-artifact` step names it.
7. Rule: Compute Bazel cache hit ratio from `BuildMetrics.actionSummary.runnerCount` (numerator: runners named `remote cache hit` and `disk cache hit`; denominator: runners with `execKind` `Local` or `Remote`), report the `action-cache` tier (empty `executionInfo`) separately, and never key on `TestResult.cachedLocally` or `executionInfo.cachedRemotely` alone. Rationale: measured, the warm in-memory state has `cachedLocally: true` and no strategy; `internal` actions are neither hit nor miss. Verify: converter unit test with the three fixtures (cold 0, warm 0.5, remote 0.9 for the 8-target workspace) and `git ls-files -z '*.py' | xargs -0 -r grep -n -E 'cachedLocally|cachedRemotely'` shows no use as the sole cache signal.
8. Rule: Parse proto3 JSON with `value is True` for booleans and treat an absent boolean as false; parse the execution log JSON with `JSONDecoder.raw_decode`, not per line. Rationale: proto3 JSON omits defaults; the exec log is pretty-printed concatenated objects (measured `Extra data`). Verify: `git ls-files -z '*.py' | xargs -0 -r grep -n -E "\.get\(['\"](success|overallSuccess)['\"]\) is not False"` returns nothing; a fixture with an absent `success` yields failure.
9. Rule: Bazel build metrics carry only these dimensions: tool, command, exit code name, runner class, exec kind, cache tier, test status, mnemonic (capped), and never target label, invocation id, run id or attempt. Rationale: TEL-CI-09 and the cardinality budget; labels are unbounded across repos. Verify: a collector `transform` or SDK View with an explicit allow-list, and `git ls-files -z '*.yaml' '*.yml' '*.py' | xargs -0 -r grep -n -E 'bazel\.(target|invocation\.id)'` shows these keys only under span attributes, not under metric attribute keys.
10. Rule: Cargo timing telemetry comes from `-Z build-analysis` JSONL (or the `--timings` HTML `UNIT_DATA`), never from `--message-format=json` timestamps (there are none), and the converter pins the cargo version and ignores unknown `reason` values. Rationale: `--timings=json` does not exist in 1.100.1; the build-analysis schema is unstable (tracking issue 15844). Verify: `git ls-files -z '*.py' '*.rs' '*.sh' | xargs -0 -r grep -n -E -e 'timings=json'` returns nothing; the converter has a test that feeds an event with an unknown `reason` and still succeeds.
11. Rule: After a cargo build with analysis enabled, assert that a new file exists in `$CARGO_HOME/log/` and fail the telemetry step loudly (not the build) if not. Rationale: a mistyped flag produced `warning: ignoring 'build.analysis' config` and no log (measured). Verify: reviewer reads the step; `ls -t "$CARGO_HOME"/log/*.jsonl | head -1` is newer than the build start.
12. Rule: Never export the build-analysis `command` or `cwd` fields, nor JUnit `<system-out>`/`<system-err>` bodies, as attributes. Rationale: absolute paths and panic output carry usernames and secrets (measured). Verify: `git ls-files -z '*.py' '*.rs' | xargs -0 -r grep -n -E "\[['\"](cwd|command)['\"]\]|system-(out|err)"` in the converter shows only deliberate drops.
13. Rule: Cargo cache truth with sccache is the delta of `sccache --show-stats --stats-format json` around the build (or `--zero-stats` before it); the ratio is `hits / (hits + misses)` over the `Rust` counters, with `requests_not_cacheable` reported separately; never use `compiler-artifact.fresh` as a cache signal. Rationale: server-lifetime counters (cold 25, warm 50 requests) and `fresh:false` for all 19 artifacts on a fully cache-served build. Verify: `git ls-files -z '*.py' '*.sh' '*.yml' | xargs -0 -r grep -n -E "show-stats"` is accompanied by `zero-stats` or a before/after pair; `grep -n "fresh" <converter>` only reads `unit-fingerprint`, not `compiler-artifact`.
14. Rule: Count flaky tests from nextest JUnit `<flakyFailure>` elements (profile with `retries` > 0 and `[profile.<name>.junit] path`), not from libtest-json. Rationale: JUnit is documented; libtest-json is experimental with a TODO spec. Verify: `git ls-files -z '*.toml' | xargs -0 -r grep -n -E 'junit|retries'` shows both in the CI profile.
15. Rule: Both converters emit deterministic span ids (`sha256(invocation or run id, kind, key)[:16]`) so re-sending the same build is idempotent, and they send the invocation span even when the build failed. Rationale: retries of the telemetry step must not double-count; failed builds are the ones people open. Verify: run the converter twice on one fixture and assert identical span ids; a failing fixture still yields a root with `status.code` 2.
16. Rule: A converter that exports spans verifies delivery by `partialSuccess.rejectedSpans` (OTLP/HTTP) and exits non-zero on a floor breach (zero events read, zero targets or units), but returns success on a failed build. Rationale: a reader that parsed nothing looks like a clean build (fleet floors, kept). Verify: tests for empty input and for a rejected-span response.

## AI-agent angle

| Characteristic mistake | Why it compiles or looks right | Smallest mechanical check |
|---|---|---|
| Inventing `cargo build --timings=json` (older training data and blog posts mention it) | clap error only at run time | `grep -E 'timings=json'` on the repo; run `cargo build --timings=json` in a smoke test |
| Treating `compiler-artifact.fresh` as cache hit | true/false field, plausible name | grep for `fresh` read in the converter; fixture with sccache hit and `fresh:false` |
| Using `--message-format=json` lines as timed events and stamping `now()` | JSON stream looks like an event log | grep for `time.time()` or `datetime.now` in the cargo reader |
| `.get("success") is not False` on proto3 JSON | passes the happy path | grep (rule 8); fixture with absent `success` |
| `cachedRemotely`/`cachedLocally` as the hit signal | the names say it | grep (rule 7); the three-state fixture |
| Using the invocation UUID as the trace id | "one build is one trace" feels natural | assert exported trace id equals the `buildMetadata` `TRACEPARENT` trace id |
| Reading `TRACEPARENT` from `structuredCommandLine` / `--client_env` | it is in the BEP | grep for `client_env` in the reader; allowlist test with a planted secret |
| Putting `bazel.target` or `package@version` on a metric | rich dimensions look useful | rule 9 grep; collector `transform` allow-list test |
| Counting sccache `compile_requests` as the denominator, or reading cumulative counters raw | field name sounds right | check for `zero-stats` or a delta; compare against a two-build fixture |
| Assuming Bazel passes `TRACEPARENT` into actions | normal Unix process inheritance | the genrule probe in `run-envprobe.sh` (0 by default) |
| Parsing `--execution_log_json_file` line by line | the BEP file is line-delimited | a test that loads the real file (the `Extra data` error is the tell) |
| Writing `-Zbuild-analysis` as one token on stable via `RUSTC_BOOTSTRAP=1` | looks like the cargo docs | assert a new `$CARGO_HOME/log/*.jsonl` exists after the build |
| Citing `cargo-llvm-lines` as a timing source | it is a cargo subcommand | none needed: pointer only; it prints function line counts, no events (UNVERIFIED) |

## Contested / evolving

- Native Bazel OpenTelemetry output: closed off for now, upstream prefers wrappers (issue #19158, 2026-10-19). A wrapper-based, BEP-derived design is the stable choice through Bazel 9 and 10 (10.0.0rc4 published 2026-11-19).
- Bazel execution log format: the JSON and binary flags are flagged as costly in spawn.proto, which prefers `--experimental_execution_log_compact_file`; whether the JSON flag will be removed is not stated. Trend: compact log is the supported per-spawn source, so a converter that depends on the JSON log has a shelf life (as of 2026-12).
- Cargo timing JSON: `-Z build-analysis` is the path to a stable machine-readable log, with an open tracking issue and unresolved schema evolution; `--timings` JSON output does not exist. Expect the event names and fields to change before stabilization; no date given (as of 2026-12, last substantive update January 2026 per the issue).
- nextest libtest-json: experimental, spec TODO; JUnit remains the stable path.
- Bazel BES versus BEP file: a live receiver (besreceiver, v0.2.0) gives streaming spans at the cost of a custom Collector and `--bes_backend`; the file path is simpler for ephemeral CI. Both exist; which wins depends on whether you need live traces (long builds) or only end-of-build summaries (CI steps of minutes).
- Whether to use span events for per-action cache hits: avoided here; span-event deprecation is covered in the signal-shape dive.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://bazel.build/remote/bep | Bazel BEP docs: flags, event types, ordering guarantees | Bazel 9/10 docs, fetched 2026-12-04 | primary; guarantees a converter can rely on |
| https://raw.githubusercontent.com/bazelbuild/bazel/master/src/main/java/com/google/devtools/build/lib/buildeventstream/proto/build_event_stream.proto | BEP schema, `BuildMetrics`, `TestResult`, `ExecutionInfo` | master, 2026-12 | primary; exact field names and the deprecated `remote_cache_hits` |
| https://bazel.build/advanced/performance/json-trace-profile | JSON trace profile format and flags | 2026-12 | primary; critical-path row, `--profile`, `--profiles_to_retain` |
| https://bazel.build/reference/command-line-reference | Bazel flag reference (first 100000 chars read) | 9.x | primary; `--build_event_json_file`, `--build_event_publish_all_actions`, `--tool_tag` text |
| https://raw.githubusercontent.com/bazelbuild/bazel/master/src/main/java/com/google/devtools/build/lib/runtime/CommonCommandOptions.java | option definitions | master, 2026-12 | primary; `--invocation_id`, `--build_metadata`, `--tool_tag` |
| https://bazel.build/remote/caching | remote caching semantics, disk cache | 2026-12 | primary; what is cached, hermeticity and `--action_env`, stdout is not a hit signal |
| https://github.com/bazelbuild/bazel/blob/master/src/main/protobuf/spawn.proto | `SpawnExec` (execution log entry) | master, 2026-12 | primary; `cache_hit`, `runner`, `target_label`; format cost note |
| https://github.com/bazelbuild/bazel/issues/19158 | upstream "Integrate with OpenTelemetry" | opened 2023-08-03, last comment 2026-10-19 | primary; maintainer stance |
| https://github.com/chagui/besreceiver | Collector BES receiver; docs `attributes.md`, ADR 0001 (title only) | v0.2.0 2026-04-24, pushed 2026-04-30 | existing converter, span vocabulary, PII gating |
| https://doc.rust-lang.org/cargo/reference/timings.html | `cargo build --timings` HTML report | cargo 1.100-era docs | primary; HTML only |
| https://doc.rust-lang.org/cargo/reference/unstable.html | `-Z build-analysis`, `-Z section-timings`, `--unit-graph` (first 100000 chars read) | 2026-12 | primary; log location and `cargo report` |
| https://doc.rust-lang.org/cargo/reference/external-tools.html | `--message-format=json` reasons and fields | 2026-12 | primary; `compiler-artifact.fresh` definition |
| https://github.com/rust-lang/cargo/issues/15844 | build-analysis tracking issue | open; last substantive update 2026-01-08 | primary; stability and schema status |
| https://nexte.st/docs/machine-readable/junit/ | nextest JUnit configuration and flaky representation | nextest 0.9.152 era | primary; `flakyFailure`, `rerunFailure` |
| https://nexte.st/docs/machine-readable/libtest-json/ | nextest libtest-json | experimental | status and enabling |
| https://github.com/mozilla/sccache/blob/main/README.md | sccache usage (stats format not documented there) | v0.20.1 released 2026-11-24 | primary; env vars, caching limits |
| /home/mherwig/dev/ocx-sh/ocx/scripts/bep_to_otlp.py | fleet converter, read and executed read-only | 2026 | the subject of the review |
| `.agents/research/telemetry-correlation.md`, `.agents/research/telemetry-schema/signal-shape-and-cardinality.md` | wave-1 decisions TEL-CORR-*, TEL-CI-*, cardinality rules | 2026-12 | built on, not contradicted |
| `.agents/research/telemetry-build-tools/scratch/build-bazel-cargo/` | experiment scripts and captured outputs (this dive) | 2026-12-04 | re-runnable evidence |

## Spot-check (independent, 2026-12-04)

| claim | verdict | source URL | correction |
|---|---|---|---|
| Bazel #19158 open, P3, meisterT 2026-10-19 "I would rather have this implemented in a wrapper around Bazel" | confirmed | https://github.com/bazelbuild/bazel/issues/19158 | Full quote continues "instead of adding more maintenance surface into Bazel proper"; no native support planned |
| `--invocation_id`, `--build_metadata` (repeatable), `--tool_tag` definitions and help text | confirmed | https://raw.githubusercontent.com/bazelbuild/bazel/master/src/main/java/com/google/devtools/build/lib/runtime/CommonCommandOptions.java | Help text adds "uniqueness must be ensured by the caller": supports rule 3 (the dive's UNVERIFIED on reuse rejection stays open, but the caller owns uniqueness) |
| `ActionSummary.remote_cache_hits` deprecated; `RunnerCount` has name/count/exec_kind; `timing_metrics.critical_path_time` | confirmed | https://raw.githubusercontent.com/bazelbuild/bazel/master/src/main/java/com/google/devtools/build/lib/buildeventstream/proto/build_event_stream.proto | `critical_path_time` is a `google.protobuf.Duration` (JSON string like "14.17s"), not integer ms; converters must parse it as Duration |
| Only `--action_env` variables enter the action definition; stdout is not a cache-hit signal | confirmed | https://bazel.build/remote/caching | none |
| Cargo `--timings` writes HTML only, no JSON | corrected | https://doc.rust-lang.org/cargo/reference/unstable.html | timings page confirms HTML only, but the unstable `section-timings` section says its data is shown "in the timings HTML/JSON output". Measured error on 1.100.1 stands; wording "no JSON timings exist" should be "no stable or working `--timings=json` on 1.100.1; docs still mention JSON under -Zsection-timings" |
| `-Z build-analysis` JSONL in `$CARGO_HOME/log/`; enabled via `CARGO_BUILD_ANALYSIS_ENABLED=true` | corrected | https://doc.rust-lang.org/cargo/reference/unstable.html | Log location confirmed. Docs enable it only via config (`[unstable] build-analysis = true` plus `[build.analysis] enabled = true`); the env var is not documented (it worked by measurement via Cargo's generic CARGO_<KEY> config mapping). Docs say a stable toolchain only warns on the config, so the spaced `-Z build-analysis` form is not documented either: cite config as the supported route. Log file name is not documented, only "unique session ID" |
| `compiler-artifact.fresh`: true means rustc was not executed; no timestamps in message-format=json | confirmed | https://doc.rust-lang.org/cargo/reference/external-tools.html | Docs show no timestamp field (absence of other fields is not proven by docs; the dive's measurement covers it) |
| nextest JUnit `<flakyFailure>` per failed attempt, `[profile.ci.junit] path`; libtest-json experimental, `NEXTEST_EXPERIMENTAL_LIBTEST_JSON=1`, issue 1152, spec TODO | confirmed | https://nexte.st/docs/machine-readable/junit/ , https://nexte.st/docs/machine-readable/libtest-json/ | JUnit also has `<flakyError>`; with `flaky-fail-status = "success"` flaky tests are reported as passes with no flaky elements, so rule 14 must pin the default `failure` |
| besreceiver Apache-2.0, 2 stars, v0.2.0 2026-04-24, pushed 2026-04-30; sccache v0.20.1 2026-11-24; cargo #15844 open | confirmed | https://api.github.com/repos/chagui/besreceiver , https://github.com/mozilla/sccache/releases , https://github.com/rust-lang/cargo/issues/15844 | #15844 `updated_at` is 2026-11-28 (labels include `Z-build-analysis`, `S-waiting-on-feedback`); the dive's "last substantive update 2026-01-08" is unchecked |
