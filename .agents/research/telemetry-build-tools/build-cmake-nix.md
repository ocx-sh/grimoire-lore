---
title: "CMake/CTest/Ninja and Nix build telemetry: event to span mapping, joins to the CI trace, and what the sandbox forbids"
topic: telemetry-build-tools / build-cmake-nix
agent: deep-dive researcher (telemetry program, wave 2)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 26
scope: |
  Covered: CMake 4.3-4.5 instrumentation (status, schema, trace file), configure profiling, CTest JUnit and CDash, .ninja_log v7 and ninjatracing, Nix internal-json and json-log-path, the Nix builder boundary, cache truth (substituter, ccache, sccache), usage-telemetry posture of Determinate Nix and its installer, and three real experiments converting tool output to OTLP at a local collector.
  Not covered: Bazel, Gradle, Maven, Cargo (other dives); compiler traces beyond a pointer; multi-user nix-daemon behaviour (UNVERIFIED, single-user container only); Windows and macOS builds.
---

# CMake/CTest/Ninja and Nix build telemetry (as of 2026-12-04)

## Contents

1. Summary
2. Findings
   1. CMake instrumentation: status and version history
   2. CMake instrumentation: layout, schema, trace file
   3. Event to span and metric mapping, CMake
   4. CMake configure profiling
   5. CTest JUnit and CDash as prior art
   6. Ninja: `.ninja_log` v7 and ninjatracing
   7. Ninja event mapping
   8. Compiler traces and compiler caches (pointer, cache truth)
   9. Nix: the internal-json stream
   10. Nix event mapping
   11. Nix builder boundary: env scrubbing, no collector
   12. Nix cache truth: substituter versus local build
   13. Usage-telemetry posture of Nix, Determinate Nix and the installer
   14. Joining the build to the CI trace
   15. Experiments (commands, counts, paths)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- CMake instrumentation is not experimental in 4.3-4.5: 4.3.0 lists it as a new feature, the 4.3, 4.4 and 4.5 notes never say "experimental", and an experiment on 4.5.1 produced data with no `CMAKE_EXPERIMENTAL_*` variable set (finding 1).
- The only supported way to get per-command timing out of CMake is a query file or the `cmake_instrumentation()` command plus a callback. CMake deletes snippet files after indexing, so a callback must copy or convert them (finding 2).
- The callback receives the index file path as its last argument. Convert there, from `index-*.json`, never by scraping `data/` later.
- Snippets carry `timeStart` (ms since epoch) and `duration` (ms) but no span id and no parent. Parent a `compile`/`link`/`test` snippet to the `cmakeBuild`/`ctest` snippet by time containment (finding 3).
- Never export `command`, `source`, `workingDir`, `outputs` paths or `staticSystemInformation.hostname`: all carry absolute home paths or the host name (observed, finding 2).
- `--profiling-format=google-trace` timestamps are a monotonic clock, not epoch (observed `ts` 1398161792370 us against an epoch of about 1.8e15 us). Anchor to wall clock yourself or skip configure profiling for spans (finding 4).
- CTest `--output-junit` writes `timestamp` in local time with no offset (observed `2026-12-04T02:13:33` while UTC was 01:13) and an empty `hostname`. Do not feed it to a time-correct pipeline without the zone (finding 5).
- `.ninja_log` is v7 in Ninja 1.13.2 and ninjatracing accepts v5-v7. Times are milliseconds relative to the start of that build, so the converter needs the wall-clock build start from the caller (finding 6).
- With the Ninja generator, CMake instrumentation adds a `start_instrument` edge and wraps commands with `ctest --instrument`. A `.ninja_log` converter must drop that edge (observed, finding 7).
- Nix `--log-format internal-json` and `--json-log-path` carry no timestamps at all (5,599 lines inspected, keys: action, level, msg, id, parent, text, type, fields). Stamp lines on receipt, or accept zero-width spans (finding 9).
- A Nix builder never sees `TRACEPARENT`, `OTEL_*` or any client variable, with the sandbox on or off. Its environment is built from the derivation attributes (observed, finding 11). Telemetry from inside a derivation is impossible by default; instrument the caller of `nix build`.
- With the sandbox on, the builder had no network (`Network is unreachable`). With it off, it did. A collector at `127.0.0.1` is unreachable from a sandboxed builder by construction (finding 11).
- Cache truth in Nix is the activity type: `substitute` (108) completed means a cache served the path, `build` (105) means it was built locally. Filter `fetchToStore` (113) and progress results (105): they were 148 and 4,804 of 5,599 lines in one `nixpkgs#hello` run (finding 12).
- ccache counters (`--print-stats --format json`) are cumulative for the cache directory, not per build. Take a before and after delta or use `stats_log` (finding 8).
- Upstream Nix usage telemetry: UNVERIFIED (no page found). Determinate Nix documents `DETSYS_IDS_TELEMETRY=disabled` and the installer documents an empty `--diagnostic-endpoint` as the opt-out (finding 13).
- A build tool joins the CI trace by reading `TRACEPARENT` once in the wrapper that converts its output, per `TEL-CORR-01/02`. A run-attempt-derived trace id is identical in every job, so each tool's converter reproduces it with no carrier (verified against `hashlib`, finding 14).
- The count check is the acceptance test: spans sent must equal spans the collector stored. All three converters matched (12+8+29 = 49; after three resends 73 stored, 54 distinct ids; finding 15).

## Findings

### 1. CMake instrumentation: status and version history

CMake 4.3.0 introduced it. The 4.3 release notes list under new features that instrumentation "was added to enable collection of timing data, target information, and system diagnostic information", that data is "indexed and provided to callbacks", that it is "included in submissions to CDash", that "Google Trace Event Format files may be generated", and that the `cmake_instrumentation()` command "was added" ([4.3 release notes](https://cmake.org/cmake/help/latest/release/4.3.html), fetched 2026-12-04). The notes never use the word "experimental", and the manual page says "Added in version 4.3" ([cmake-instrumentation(7)](https://cmake.org/cmake/help/latest/manual/cmake-instrumentation.7.html)).

Per-version status, quoted from the release notes read:

| CMake | What the notes say | Status wording |
|---|---|---|
| 4.0, 4.1, 4.2 | no mention of instrumentation (4.1 mentions `CMAKE_EXPERIMENTAL_EXPORT_PACKAGE_INFO`, unrelated) ([4.0](https://cmake.org/cmake/help/latest/release/4.0.html), [4.1](https://cmake.org/cmake/help/latest/release/4.1.html), [4.2](https://cmake.org/cmake/help/latest/release/4.2.html)) | none |
| 4.3.0 | feature added; 4.3.4 changed the `version` field in query, index and snippet files from an integer to `{major, minor}` ([4.3](https://cmake.org/cmake/help/latest/release/4.3.html)) | no "experimental" |
| 4.4 | data version 1.1; `captureOutput` and `compileTrace` options ([4.4](https://cmake.org/cmake/help/latest/release/4.4.html)) | no "experimental" |
| 4.5 | data version 1.2; overall `cmakeBuild`, `cmakeInstall`, `ctest` snippets, `interruptSignal`, `cmake -E capabilities` reports an `instrumentation` object ([4.5](https://cmake.org/cmake/help/latest/release/4.5.html)) | no "experimental" |

Latest CMake is 4.5.1, published 2026-11-19 ([GitHub releases API](https://api.github.com/repos/Kitware/CMake/releases)). The source of the manual has no stability note and no OpenTelemetry mention ([cmake-instrumentation.7.rst](https://github.com/Kitware/CMake/blob/master/Help/manual/cmake-instrumentation.7.rst)).

Experiment confirming: CMake 4.5.1 produced snippets, an index and a trace with only a `cmake_instrumentation()` call and no experimental variable set (finding 15, `scratch/build-cmake-nix/proj/CMakeLists.txt`).

UNVERIFIED: whether an earlier `CMAKE_EXPERIMENTAL_*` gate existed before 4.3. No fetched page mentions one. A rule must state "4.3 or newer" and never mention a gate.

Version drift to pin: the manual (latest = 4.5) lists `captureOutput`, `compileTrace` (data 1.1+) and `processMetrics` (1.2+); a `version` of plain integer `1` is still accepted in a query file, and the query file I wrote used it successfully.

### 2. CMake instrumentation: layout, schema, trace file

Manual facts ([cmake-instrumentation(7)](https://cmake.org/cmake/help/latest/manual/cmake-instrumentation.7.html)):

- Works only with the Makefile, Ninja and FASTBuild generators. `preBuild`/`postBuild` are unsupported with MSYS Makefiles and FASTBuild.
- Hooks: `postGenerate`, `preBuild`, `postBuild`, `preCMakeBuild`, `postCMakeBuild`, `postCMakeInstall`, `postCMakeWorkflow`, `postCTest`.
- Options: `staticSystemInformation`, `dynamicSystemInformation`, `captureOutput` (1.1+), `compileTrace` (1.1+), `processMetrics` (1.2+), `cdashSubmit`, `cdashVerbose`, `trace`.
- Query files live in `<build>/.cmake/instrumentation/v1/query/`, user-level ones under `<config_dir>/instrumentation/<version>/query/` (`CMAKE_CONFIG_DIR`). The `callbacks` command lines get the index file path appended.
- Environment: `CTEST_USE_INSTRUMENTATION` (enables CDash submission and `dynamicSystemInformation`), `CTEST_USE_VERBOSE_INSTRUMENTATION`.
- `timeStart` is ms since epoch, `duration` is ms. The trace file is Google Trace Event Format (JSON array), one `ph:"X"` event per snippet, `ts` and `dur` in microseconds, `pid` always 0.

Observed on 4.5.1 (captured under `scratch/build-cmake-nix/captured/`):

```
$ cmake --build $B ; ctest          # with query {"hooks":["postBuild","postCTest"], "callbacks":["python3 cm-callback.py"]}
index-...json   version {major:1, minor:2}, hook "postCTest", snippets[12], trace "trace/trace-...json"
snippet roles seen: compile x4, link x4, cmakeBuild, ctest, test x2   (configure and generate in the earlier configure run)
```

A compile snippet (abridged; `cmakeContent`, `command`, `source`, `workingDir`, `outputs` hold absolute paths):

```json
{"role":"compile","target":"core","language":"C","result":0,"timeStart":1796346828279,"duration":147,
 "outputs":["CMakeFiles/core.dir/c.c.o"],"outputSizes":[1256],
 "dynamicSystemInformation":{"beforeHostMemoryUsed":21729812.0,"afterHostMemoryUsed":21736040.0,...}}
```

Observed constraints:

- After the first `postBuild` index CMake removed the consumed snippets: `data/` held only `content/`, `index/`, `trace/` when I looked, and the first (callback-less) run left only the trace file. The callback must copy or convert in place (`scratch/build-cmake-nix/cm-callback.py`).
- `staticSystemInformation` contained `hostname` ("ocx.sh"), `modelName`, memory and CPU counts. Treat `hostname` as personal data.
- `dynamicSystemInformation` carries host-wide memory and load average, not per-process. Do not use it as a span metric; `processMetrics` (1.2+) is the per-process option, UNVERIFIED here (not enabled in my run).
- A snippet has no id, no parent and no trace context. There is no way to hand it `TRACEPARENT`; the converter owns the join.
- A `ctest` snippet has `result: 8` for a failed run (one of two tests failed); a `test` snippet carries `testName`, `command`, `result`.

### 3. Event to span and metric mapping, CMake

| Source event | Span (name, kind, parent) | Attributes (safe) | Metric (if any) |
|---|---|---|---|
| `cmakeBuild` snippet (4.5+) or the `postBuild` index window | `cmake.cmakeBuild`, INTERNAL, parent = adopted `TRACEPARENT` | `cmake.role`, `process.exit.code` | `build.duration` histogram, dims `cmake.role`, `outcome` |
| `compile` snippet | `cmake.compile`, parent = enclosing `cmakeBuild` by `timeStart`/`duration` containment | `cmake.target`, `cmake.language`, `cmake.output.size` (sum of `outputSizes`), `process.exit.code` | `build.step.duration` histogram, dims `cmake.role`, `cmake.language`, `outcome` |
| `link` snippet | `cmake.link`, same parent | same | same |
| `custom` snippet | `cmake.custom`, same parent | `cmake.target` | same |
| `configure`, `generate` snippets | `cmake.configure`, `cmake.generate`, parent = adopted `TRACEPARENT` | `process.exit.code` | duration histogram |
| `ctest` snippet | `cmake.ctest`, parent = adopted `TRACEPARENT` | `process.exit.code` (8 = a test failed) | |
| `test` snippet | `cmake.test`, parent = enclosing `ctest` | `test.case.name` (Development), result as `process.exit.code`, `error.type` only when non-zero | test counter, dims `outcome` |
| `install` / `cmakeInstall` | `cmake.install` | `process.exit.code` | |

Span id key: `role|target-or-test|first output|timeStart`, hashed with the trace id. Replaying the same index gives the same ids (finding 15).

Safe metric dimensions: `cmake.role` (11 values), `cmake.language` (small set), `outcome` (2 values). Span-only: `cmake.target`, `test.case.name` (unbounded across a fleet), output path, command. Never on a metric: any run-entity id (`TEL-CI-09`). `test.*` attributes are Development, `cicd.*` is Release Candidate (checked 2026-12-04: [test registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/test/), [cicd registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/)). Use `cicd.pipeline.task.type` values `build` and `test` on the CI step resource, not per snippet.

### 4. CMake configure profiling

`cmake --profiling-format=google-trace --profiling-output=<path>` writes a Google trace of the CMake script run during configure ([cmake(1)](https://cmake.org/cmake/help/latest/manual/cmake.1.html)). `--profiling-output` is required with the format.

Observed on 4.5.1: 8,958 events, keys `cat, name, ph, pid, tid, ts` plus `args` (function arguments and absolute `location`), events are `ph:"B"`/`"E"` pairs, and `ts` was `1398161792370` (microseconds, roughly 16 days: a monotonic clock, not epoch). `--profiling-output` failed with `CMake Error: Could not start profiling: Unable to open` when the directory did not exist yet. Usable for a configure span only as a total taken from the first and last `ts`, anchored to the wall clock the caller records. Never ship `args.location` or `functionArgs`.

### 5. CTest JUnit and CDash as prior art

- `ctest --output-junit <file>` exists since CMake 3.21 ([ctest(1)](https://cmake.org/cmake/help/latest/manual/ctest.1.html)).
- Observed output (`captured/junit.xml`): one `<testsuite name="(empty)" tests="2" failures="1" hostname="" time="0" timestamp="2026-12-04T02:13:33">`, `<testcase name classname time status>`, `<failure message="Failed"/>`. The timestamp was local time without offset (UTC was 01:13); suite `time` was `0` while case times were 0.0166 and 0.0062.
- CDash is CMake's own telemetry channel: dashboard mode submits `Build.xml` and `Test.xml`; instrumentation maps `compile`, `link`, `custom` to `Build.xml` and `test` to `Test.xml`, reports the command line truncated at the first space unless `CTEST_USE_VERBOSE_INSTRUMENTATION=1` ([cmake-instrumentation.7.rst](https://github.com/Kitware/CMake/blob/master/Help/manual/cmake-instrumentation.7.rst), [ctest(1)](https://cmake.org/cmake/help/latest/manual/ctest.1.html)). That default-truncate behaviour is the prior art for a safe-by-default command attribute.
- Prior art for the fleet: `junit2otlp` already makes a trace per file ([invocation-chains audit](../telemetry-audit/invocation-chains.md) via the correlation consolidation). A JUnit-derived span has no trace context: it needs the same adopt-`TRACEPARENT` step as every converter here.

### 6. Ninja: `.ninja_log` v7 and ninjatracing

From source ([build_log.cc](https://raw.githubusercontent.com/ninja-build/ninja/master/src/build_log.cc)): `kCurrentVersion = kOldestSupportedVersion = 7`, header `# ninja log v%d`, each line `start<TAB>end<TAB>mtime<TAB>output<TAB>hash` with the hash as unpadded hex (`%PRIx64`), recompaction when `total_entry_count > 100` and `> unique_entry_count * 3` or when the version is below current, and "build log version is too old; starting over" on a mismatch. The manual documents the file's location (`.ninja_log` in the build root or `builddir`) and not its format ([Ninja manual](https://ninja-build.org/manual.html)).

Observed (Ninja 1.13.2, `captured/.ninja_log`): header `# ninja log v7`; `mtime` was an epoch value in nanoseconds (1796346926296984833); `start` and `end` were small integers in milliseconds from the start of that Ninja run (1 to 736). Edges with several outputs repeat the same hash and times, one line per output.

ninjatracing converts the log to a Chrome trace; it accepts versions 5 to 7 (`assert 5 <= version <= 7`), keys targets by command hash, detects a new build when `end < last_end_seen`, and shows only the latest build by default ([README](https://github.com/nico/ninjatracing), [source](https://raw.githubusercontent.com/nico/ninjatracing/main/ninjatracing)). The README warns `--showall` "can overlap multiple builds and exaggerate parallelism" and suggests deleting `.ninja_log` or running a recompact first.

Wall-clock anchor: none in the file. The converter takes the build start epoch from the wrapper that launched Ninja (`to_otlp.py ninja <log> <start_ms>`). Reading the log after several builds without the per-build anchor gives wrong absolute times; run it right after the build.

### 7. Ninja event mapping

| Source | Span | Attributes | Notes |
|---|---|---|---|
| whole log (min start to max end) | `ninja.build`, parent = adopted `TRACEPARENT` | `ninja.log.version`, `ninja.edges` | one per wrapper call |
| one dedup'd line group (hash + start + end) | `ninja.edge`, parent = `ninja.build` | `ninja.output` (first output; span-only), `ninja.outputs.count` | key `edge|hash|start` keeps ids stable on resend |
| `start_instrument` output | drop | | added by CMake instrumentation with the Ninja generator (`build start_instrument: START_INSTRUMENT`; commands wrapped by `ctest --instrument`, `captured`/`build.ninja` lines 130-232) |

Ninja gives no exit code per edge in the log (failed edges are not logged). Therefore a Ninja-log span has no `error.type`. If failures matter, use the CMake snippet `result` or the process exit code of the whole `ninja` run on the `ninja.build` span. Metrics: edge duration histogram with no per-output dimension; the dimension-safe set is empty. Count and total instead.

### 8. Compiler traces and compiler caches

Pointer only: `-ftime-trace` (Clang) output is picked up by CMake's `compileTrace` option from 4.4 (data 1.1+) ([4.4 release notes](https://cmake.org/cmake/help/latest/release/4.4.html)). Never map its events to spans in a CI trace: thousands per file.

Cache truth:

- ccache 4.11.3 (alpine 3.22): `ccache --print-stats --format json` prints flat counters; `stats_updated_timestamp` and `stats_zeroed_timestamp` are epoch seconds; counters are cumulative over the cache directory. In my run (`scratch/build-cmake-nix/cache-stats.out`): 5 invocations gave `cache_miss: 2`, `direct_cache_hit: 2`, `direct_cache_miss: 3`, `preprocessed_cache_hit: 1`, `local_storage_hit: 3`. A `-DX=` variation was a direct miss and a preprocessed hit, so "hit rate" must be computed as `(direct_cache_hit + preprocessed_cache_hit) / (those + cache_miss)`. `CCACHE_STATSLOG` / `stats_log` writes per-compile counter lines, `--print-log-stats` summarises them ([ccache manual](https://ccache.dev/manual/latest.html)). The manual says nothing about telemetry.
- sccache 0.10.0: `sccache --show-stats --stats-format json` gave `{"stats":{"compile_requests":4,"requests_unsupported_compiler":0,"requests_not_compile":0,"requests_not_cacheable":0,"requests_executed":4,"cache_hits":{"counts":{"C/C++":2},...` (output cut at 300 characters in the capture). The README documents `--show-stats` only, and the stats are per server process ([sccache README](https://github.com/mozilla/sccache)); whether a server restart resets them is UNVERIFIED.
- Metric rule: emit the delta of the counters across one build as a counter with dimension `cache.result` (`hit`, `miss`, `uncacheable`), never the cumulative value, and never per file.

### 9. Nix: the internal-json stream

`--log-format` accepts `raw`, `internal-json`, `bar`, `bar-with-logs` ([nix(1)](https://nix.dev/manual/nix/latest/command-ref/new-cli/nix.html)). `json-log-path` is "a file or unix socket to which JSON records of Nix's log output are written" ([nix.conf](https://nix.dev/manual/nix/latest/command-ref/conf-file.html)).

Source ([logging.cc](https://raw.githubusercontent.com/NixOS/nix/master/src/libutil/logging.cc), [logging.hh](https://raw.githubusercontent.com/NixOS/nix/master/src/libutil/include/nix/util/logging.hh)): one JSON object per line, prefixed `@nix ` on stderr; `action` is `msg`, `start` (`id`, `level`, `type`, `text`, `parent`, optional `fields`), `stop` (`id`) or `result` (`id`, `type`, optional `fields`).

Activity types (enum `ActivityType`): `actCopyPath` 100, `actFileTransfer` 101, `actRealise` 102, `actCopyPaths` 103, `actBuilds` 104, `actBuild` 105, `actOptimiseStore` 106, `actVerifyPaths` 107, `actSubstitute` 108, `actQueryPathInfo` 109, `actPostBuildHook` 110, `actBuildWaiting` 111, `actFetchTree` 112, `actFetchToStore` 113. Result types: `resFileLinked` 100, `resBuildLogLine` 101, `resUntrustedPath` 102, `resCorruptedPath` 103, `resSetPhase` 104, `resProgress` 105, `resSetExpected` 106, `resPostBuildLogLine` 107, `resFetchStatus` 108, `resFetchToStore` 109. `resProgress` fields are read by index as done, expected, running, failed ([progress-bar.cc](https://raw.githubusercontent.com/NixOS/nix/master/src/libmain/progress-bar.cc)). These are source-at-master facts; pin the Nix version (2.36.0 in my run) because the enum has grown (113 is recent).

Observed (Nix 2.36.0, `nixpkgs#hello`, `captured/nix-json-log-path-head.jsonl`): 5,599 lines on stderr and identical 5,599 in `--json-log-path` (no `@nix ` prefix in the file). Start counts by type: 113 x148, 101 x13, 109 x5, 108 x5, 100 x5, 102/103/104 x1, 0 x3. Result counts: 105 (progress) x4,804, 109 x148, 106 x36. Keys present: `action, level, msg, id, parent, text, type, fields`. There is no timestamp key. `--json-log-path` is the safe channel: it does not mix with build output on stderr and survives a pipe closing.

Prior art: nix-output-monitor reads exactly this stream (`nix-build --log-format internal-json -v |& nom --json`), keeps median build times of the last 10 builds of the same derivation name in `$XDG_STATE_HOME/nix-output-monitor/build-reports.csv`, and "will pass everything it reads through, if it does not understand it" ([nix-output-monitor](https://github.com/maralorn/nix-output-monitor)). The pass-through rule is the one to copy.

### 10. Nix event mapping

| Event | Span / metric | Attributes (safe) | Not |
|---|---|---|---|
| process start to last stop | `nix.run`, parent = adopted `TRACEPARENT` | `nix.log.lines`, `nix.log.skipped_lines` | |
| `start` 105 build -> `stop` | `nix.build`, parent `nix.run` | `nix.activity.type`, `nix.drv.name` (store hash stripped, span-only) | derivation name as a metric dimension |
| `start` 108 substitute -> `stop` | `nix.substitute` | `nix.substituter` (host only) | store path hash |
| `start` 101 fileTransfer -> `stop` | `nix.fileTransfer` | `url.host` (host only; URLs can carry tokens) | full URL |
| `start` 102 realise, 100 copyPath, 112 fetchTree | one span each | type only | |
| `start` 113 fetchToStore | drop (148 in one run) | | |
| `result` 105 progress | drop; or a final gauge from the last `done/expected/running/failed` | | one span event per line |
| `result` 101 build log line | drop | | build log text (can hold secrets, paths) |
| `msg` level 0 error | `exception` on the open build span, text not attached | | message text |

Metrics: `build.duration` histogram dims `nix.activity.type` (14 values), `outcome`; `nix.cache.requests` counter dims `cache.result` (`substituted`, `built`). Both safe. Per-derivation durations stay in spans.

### 11. Nix builder boundary: env scrubbing, no collector

Experiment (container `nixos/nix:latest`, Nix 2.36.0, `--privileged`, run with `-e TRACEPARENT=00-0af7...-03 -e OTEL_RESOURCE_ATTRIBUTES=cicd.pipeline.run.id=999 -e OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:44501`, builder runs `declare -px` and a `/dev/tcp` connect to 1.1.1.1:80; `scratch/build-cmake-nix/nix_inner.sh`, captured in `captured/nix-builder-env-*.txt`):

```
sandbox=true   : PATH=/path-not-set, HOME=/homeless-shelter, NIX_BUILD_TOP=/build, TERM, NIX_LOG_FD=2, derivation attrs only
                 "bash: connect: Network is unreachable"  -> NET=blocked
sandbox=false  : same variables except NIX_BUILD_TOP=/nix/var/nix/builds/nix-29-..., NET=reachable
neither run contained TRACEPARENT, OTEL_*, or any client variable
```

What follows:

- Telemetry from inside a derivation cannot rely on inherited env, whatever the sandbox setting. The manual says only that every other derivation attribute "is passed as an environment variable to the builder" ([derivations](https://nix.dev/manual/nix/latest/language/derivations.html)). `impure-env` passes variables only to fixed-output derivations for trusted users ([nix.conf](https://nix.dev/manual/nix/latest/command-ref/conf-file.html)).
- With the sandbox on, ordinary builds run in a private network namespace and only fixed-output derivations keep network access ([nix.conf](https://nix.dev/manual/nix/latest/command-ref/conf-file.html), `sandbox`). A collector cannot be reached from a normal derivation. No rule may ask a derivation to export.
- Only the process that runs `nix build` can emit: it sees the build through internal-json. A derivation's own phases are visible only as `resSetPhase` (104) and `resBuildLogLine` (101) results.
- Do not smuggle `TRACEPARENT` into a derivation as an attribute: it changes the derivation hash, so every run rebuilds and the cache truth is destroyed. UNVERIFIED by experiment, follows from the manual's "every other attribute is passed as an environment variable".
- Daemon boundary: in multi-user installs the daemon "runs build tasks and other operations on the Nix store on behalf of unprivileged users" ([nix-daemon](https://nix.dev/manual/nix/latest/command-ref/nix-daemon.html)). My container was single-user, so the multi-user client-to-daemon path (does `--json-log-path` follow the client or the daemon, which user writes it) is UNVERIFIED. The client prints the stream in both modes by design (the progress bar is client-side); treat the client's stderr as the source.

### 12. Nix cache truth: substituter versus local build

- Evidence in the stream: a `nix.substitute` span (108) that stops without an error message, or a `build` (105) span. In my substitute run: 5 type-108 starts and no type-105 start; in the local run: one 105 build and no 108. A completed 108 only proves a substituter served the path, not which one: the substituter is `fields[1]` of the start event (`https://cache.nixos.org`).
- `narinfo-cache-*-ttl` settings make repeated "querying info" (109) results cached; do not count 109 as a hit ([nix.conf](https://nix.dev/manual/nix/latest/command-ref/conf-file.html)).
- Metric: `nix.cache.requests{cache.result=substituted|built}` counted at activity stop; ratio as a query, not a metric.

### 13. Usage-telemetry posture of Nix, Determinate Nix and the installer

- Upstream Nix: UNVERIFIED. No page fetched states either way; the Nix manual pages read here do not mention telemetry.
- Determinate Nix: collects OS version, CPU and RAM, language, timezone, feature flags such as lazy trees, crash reports to Sentry and, when logged in to FlakeHub, an anonymous device id linked to the account. It "never includes" derivation names, store paths, store path hashes or build results. Opt-out: `DETSYS_IDS_TELEMETRY=disabled` for all; `NIX_SENTRY_ENDPOINT=""` or `telemetry.sentry.endpoint = null` in `/etc/determinate/config.json` for crash reports only. Disabling also disables its feature-rollout tooling ([Determinate telemetry guide](https://docs.determinate.systems/guides/telemetry/), fetched 2026-12-04).
- Nix installer (DeterminateSystems/nix-installer): "collects a little bit of anonymous diagnostic information": installer version, planner, action and result, customized planner setting names (not values), OS/version/arch, whether in CI, a high-level failure description. Opt-out: `--diagnostic-endpoint=""` or `NIX_INSTALLER_DIAGNOSTIC_ENDPOINT=""`. `--diagnostic-attribution` / `NIX_INSTALLER_DIAGNOSTIC_ATTRIBUTION` ties it to a distinct user id ([README](https://github.com/DeterminateSystems/nix-installer)). The installer README does not mention `DETSYS_IDS_TELEMETRY`; whether it honours it is UNVERIFIED. CI runners must set both opt-outs (the installer one is opt-out, not opt-in: default is on).
- The two are opt-out by default, which the fleet's own usage telemetry must not copy blindly (see consent dive). Their exclusion list (no derivation names, store paths, results) is the model for the build converters' attribute allow-list.

### 14. Joining the build to the CI trace

The decisions from the correlation consolidation apply unchanged ([TEL-CORR-*, TEL-CI-*](../telemetry-correlation.md)). What they mean for build tools:

1. None of these tools reads `TRACEPARENT`. CMake instrumentation snippets, `.ninja_log` and the Nix stream have no trace context field. The join is entirely in the converter: it reads `TRACEPARENT` once at startup (`TEL-CORR-01`), else derives the trace id from `GITHUB_RUN_ID` + `GITHUB_RUN_ATTEMPT` (`TEL-CI-02`), else mints a random root (`TEL-CORR-02` ladder). Verified: `GITHUB_RUN_ID=999 GITHUB_RUN_ATTEMPT=2` gave trace id `09788044a7572e7144ca7b62a4be4a94`, equal to `sha256("9992t")[:32]`.
2. Parent of the tool's root span = the step/job span id from `TRACEPARENT`. In the derived case no parent span id is available from the run alone, so the root has no parent (my converter sets none; the job span id needs the check-run id per `TEL-CI-11`, which this experiment did not model).
3. Resource attributes `cicd.pipeline.run.id`, the attempt attribute and `cicd.pipeline.task.name` come from `OTEL_RESOURCE_ATTRIBUTES` as set by the first step (`TEL-CI-06`); the converter copies them to the resource (observed in `captured/collector-traces-head.json`).
4. Never put them on build metrics (`TEL-CI-09`).
5. Within a derivation, Nix cannot receive context (finding 11). Within `cmake --build`, children inherit env, so a custom command could read `TRACEPARENT`, but CMake does not modify it; instrumentation spans are siblings under the step, not under any tool-internal span.
6. Tail latency: a CMake callback runs synchronously after the hook. Keep it to a file append and let a separate step convert and send, so a dead collector never adds to build time and never changes the build exit code (`exit-latency` class of rule, fleet shape 500 ms).
7. Dispatch of the converter: GitHub step after the build with `if: always()` so failed builds still emit; run it before the job ends.

### 15. Experiments (commands, observed output, scratch paths)

All under `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/.agents/research/telemetry-build-tools/scratch/build-cmake-nix/`. Big artifacts in `~/.cache/research-lang/telemetry-tools/build-cmake-nix/`. Collector: `otel/opentelemetry-collector-contrib:0.166.0`, container `tel-w2-build-cmake-nix-collector`, OTLP/HTTP on `127.0.0.1:44501`, file exporter to `traces.jsonl` (`collector.yaml`). Removed at the end.

**CMake + Ninja** (CMake 4.5.1 binary tarball, Ninja 1.13.2 from the GitHub release, host gcc):

```
cmake -S proj -B $B -G Ninja --profiling-format=google-trace --profiling-output=$C/work/cm-configure-profile.json
cmake --build $B ; (cd $B && ctest --output-junit $C/work/junit.xml)       # 1 of 2 tests fails by design
TRACEPARENT=00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-03 \
OTEL_RESOURCE_ATTRIBUTES=cicd.pipeline.run.id=999,example.ci.run.attempt=2 \
python3 to_otlp.py cmake $C/work/keep      -> TRACE_ID=0af765...319c (traceparent)  SPANS_SENT=12
python3 to_otlp.py ninja $B2/.ninja_log $START_MS -> SPANS_SENT=8
```

The 8 Ninja spans are 1 root + 7 log lines, including `start_instrument`: the experiment converter did not yet drop it (rule 10 is the fix; the count check made the extra edge visible).

Count check against the collector file: 20 spans stored, one trace id, 4 distinct parent ids = 12 + 8. 12 spans = 12 snippets (4 compile, 4 link, cmakeBuild, ctest, 2 test).

**Nix** (`nixos/nix:latest`, Nix 2.36.0, `--privileged`, named `tel-w2-build-cmake-nix-nix`): local derivation with and without sandbox (finding 11) and `nixpkgs#hello` from the cache. `stamp.py` prefixes each stderr line with wall-clock ns because the stream has none. `to_otlp.py nix` kept activity types 105, 108, 101, 100, 102, 112.

```
local-sbx : SPANS_SENT=4   EXPECTED (independent count of start+stop pairs of kept types in --json-log-path, +1 root) = 4
subst     : SPANS_SENT=25  EXPECTED = 25
```

Collector total after all three tools: 12 + 8 + 29 = 49 (matches). Idempotence: the ninja log resent three times (once with trace id derived from `GITHUB_RUN_ID=999`, `GITHUB_RUN_ATTEMPT=2`) -> 73 spans stored, 54 distinct (trace id, span id) pairs, 8 pairs seen three times: re-sending is detectable and dedupable by id; the collector itself does not dedupe.

**Caches** (`alpine:3.22`, `tel-w2-build-cmake-nix-cache`): ccache 4.11.3 and sccache 0.10.0, counters as in finding 8 (`cache-stats.out`).

## Normative guidance candidates

1. **Require CMake 4.3 or newer before using instrumentation, and say "since 4.3.0".** Rationale: introduced in 4.3.0 (data version 1.0), absent in 4.0-4.2. Verify: `git ls-files -z '*CMakeLists.txt' '*.cmake' | xargs -0 -r grep -n -E 'cmake_instrumentation\('` and read the nearest `cmake_minimum_required`/CI CMake pin: a hit with a pin below 4.3 fails the review.
2. **Never write "experimental" for CMake instrumentation, and never reference a `CMAKE_EXPERIMENTAL_INSTRUMENTATION` gate.** Rationale: no fetched release note or manual page for 4.3-4.5 uses either. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'CMAKE_EXPERIMENTAL_INSTRUMENTATION|instrumentation.*experimental'` returns nothing.
3. **Convert instrumentation data in a `callbacks` command, from the index file path passed as its last argument; never read `data/` later.** Rationale: snippets are deleted after indexing. Verify: reading heuristic: the converter's first action opens `argv[-1]` and resolves `snippets[]` against `dataDir`; a grep for a bare `glob('*/instrumentation/v1/data/*.json')` outside a callback is a smell.
4. **Pin `version.major == 1` and tolerate any `minor`; accept both integer and object `version` forms.** Rationale: 4.3.4 changed the field shape, 4.4 and 4.5 bumped minor. Verify: the converter has a test with an integer `version` and with `{"major":1,"minor":2}`; a `version.major != 1` input fails closed with a log line, not a crash.
5. **Never export `command`, `source`, `workingDir`, `outputs`, `cmakeContent` or `staticSystemInformation.hostname`.** Rationale: absolute home paths and host names observed in 4.5.1 snippets and index. Verify: `git ls-files -z <converter> | xargs -0 -r grep -n -E "\['?(command|workingDir|source|hostname)'?\]|\.get\('(command|workingDir|source|hostname)'"` finds none flowing to an attribute.
6. **Use a deterministic span id derived from the trace id and a stable event key; never `random` per span.** Rationale: resend and retry become detectable; verified 54 distinct for 73 stored. Verify: the converter run twice on the same input (a fixture) emits identical `(traceId, spanId)` sets.
7. **Keep `cmake.target`, `test.case.name`, output paths, `nix.drv.name` and store paths on spans only, never as metric dimensions.** Rationale: unbounded across a fleet (cardinality). Verify: the metric view or dimension list in the converter names only `cmake.role`, `cmake.language`, `nix.activity.type`, `cache.result`, `outcome`; grep the dimension tuple.
8. **Treat `--profiling-format=google-trace` `ts` as a monotonic clock; anchor to a wall-clock reading taken by the caller, or do not convert it to spans.** Rationale: observed `ts` ~1.4e12 us. Verify: a unit test that feeds the observed profile and asserts the emitted start is within the recorded wall-clock window; reading heuristic: `ts` is never passed straight to `startTimeUnixNano`.
9. **Treat CTest JUnit `timestamp` as local time without offset; use snippet `timeStart` for spans.** Rationale: observed 02:13:33 local vs 01:13 UTC, empty `hostname`. Verify: a converter that parses `testsuite@timestamp` must take a zone argument; grep for `fromisoformat(.*timestamp` without `tz`.
10. **Drop the `start_instrument` output when converting a `.ninja_log` of a CMake instrumentation build.** Rationale: CMake adds the edge. Verify: converter test over the captured log expects 7 lines in, 6 `ninja.edge` spans.
11. **Take the Ninja build's wall-clock start from the wrapper, not from the log; convert right after the build; accept only `# ninja log v5` to `v7` and fail closed otherwise.** Rationale: log times are ms relative to that run; ninjatracing's range is 5-7; Ninja 1.13.2 writes 7. Verify: converter asserts the header with `re.match(r'# ninja log v([5-7])$')`; a test with `v8` expects a logged skip, not a wrong trace.
12. **A Ninja-log span never sets an error status; take failure from the exit code of the `ninja` process.** Rationale: failed edges are not in the log. Verify: grep the converter for `status` assignment keyed on log content.
13. **For Nix, read `--json-log-path <file>` (or tee stderr) rather than parsing `@nix ` lines out of mixed output, and stamp receipt time per line.** Rationale: the stream has no timestamps; the file has no prefix and no interleaved text. Verify: a CI line `nix build ... --json-log-path "$RUNNER_TEMP/nix-log.jsonl"` or `--log-format internal-json -v` piped to a stamper; grep `git ls-files -z '*.yml' '*.yaml' '*.sh' | xargs -0 -r grep -n -E 'json-log-path|internal-json'`.
14. **Drop Nix `fetchToStore` (113) activities and `resProgress` (105) results by default; keep types 100, 101, 102, 105, 108, 112.** Rationale: 148 and 4,804 of 5,599 lines in one `nixpkgs#hello` run. Verify: the converter's activity allow-list is explicit; the span count for a run equals the independent count in finding 15.
15. **Pin the Nix version beside the activity table and treat unknown activity or result type numbers as skip-and-count, never as an error.** Rationale: the enum grew to 113; `nom` also passes through what it does not understand. Verify: a test feeding a `type: 999` start asserts no crash and `skipped` incremented.
16. **Do not instrument or export from inside a derivation, and do not add `TRACEPARENT` or any OTLP variable as a derivation attribute.** Rationale: the builder env is scrubbed (observed, sandbox on and off), the sandbox has no network, and an attribute changes the derivation hash and defeats the cache. Verify: `git ls-files -z '*.nix' | xargs -0 -r grep -n -E 'TRACEPARENT|OTEL_'` returns nothing.
17. **Measure Nix cache truth from activity types (`substitute` 108 against `build` 105), with the substituter host as a span attribute and never the store path hash.** Rationale: only the stream says which. Verify: the `cache.result` metric has exactly two values and no store path label.
18. **Report ccache and sccache as a counter delta across the build, with dimension `cache.result` in `{hit, miss, uncacheable}`.** Rationale: ccache's counters are cumulative for the cache directory; sccache's are per server process. Verify: the CI step takes `--print-stats --format json` (or `--show-stats --stats-format json`) before and after and subtracts; a grep for emitting a raw `cache_miss` value to a gauge is a smell.
19. **Opt out Determinate Nix and its installer in CI explicitly: `DETSYS_IDS_TELEMETRY=disabled` and `NIX_INSTALLER_DIAGNOSTIC_ENDPOINT=""`, and say when each was checked.** Rationale: both default on; the installer README does not mention the first variable. Verify: `git ls-files -z '.github/*' '*.yml' | xargs -0 -r grep -n -E 'nix-installer|install.determinate.systems'` is paired with the two settings in the same step.
20. **A converter reads `TRACEPARENT` once at startup, then falls back to the run-attempt derivation, then a random root; it sends from a separate `if: always()` step with a short single deadline and never changes the build's exit code.** Rationale: `TEL-CORR-01/02`, exit-latency class. Verify: the step has `if: always()` and `continue-on-error`; the converter's `main` returns the original build status or 0, never a send error.
21. **Every converter ships a count check: spans emitted equals the independent count from the source file, and the collector stored count equals spans sent.** Rationale: the three experiments caught the exclusion rules (`start_instrument`, 113). Verify: a test asserting `spans_sent == expected(source)` on a captured fixture.
22. **Adopt `cicd.pipeline.task.type` values `build` and `test` on the CI step resource; use `test.case.name` and `test.case.result.status` (values `pass`, `fail`) on test spans and mark them Development in the rule text.** Rationale: `test.*` is Development and `cicd.*` is Release Candidate as of 2026-12-04. Verify: the rule text carries the date and the stability word; grep for `cicd.pipeline.run.attempt` finds none (it does not exist).

## AI-agent angle

| Typical mistake | Why it is wrong | Smallest mechanical check |
|---|---|---|
| Sets `CMAKE_EXPERIMENTAL_INSTRUMENTATION=<uuid>` and calls the feature experimental | from older memory; absent from 4.3-4.5 notes | grep from rule 2 |
| Reads `.cmake/instrumentation/v1/data/*.json` after the build | consumed after indexing; only `trace/` stays | rule 3 reading heuristic |
| Assumes a snippet has a `kind`, `id` or `parent` field | observed schema has `role`, no ids | assert the converter keys on `role` |
| Passes the whole snippet as span attributes | leaks absolute paths and hostname | rule 5 grep |
| Converts `.ninja_log` times with `time.time()` at conversion | relative ms; wrong after delay | rule 11 test |
| Puts `TRACEPARENT` into a derivation to "trace the build" | scrubbed env, new derivation hash | rule 16 grep |
| Exports OTLP from a Nix builder script | sandbox has no network, observed `Network is unreachable` | rule 16 and 21 |
| Parses `nix build` stderr as JSON line by line | lines are `@nix ` prefixed, others are text | `--json-log-path` (rule 13) |
| Treats `-v` as optional with internal-json | nom README: "always append `--log-format internal-json -v`" | grep for `internal-json` without `-v` |
| Believes `ccache -s` is per build | cumulative over the cache dir | rule 18 delta |
| Uses `sccache --show-stats --stats-format json` field names from memory | only the first keys were observed here | fixture test on captured JSON |
| Invents `cicd.pipeline.run.attempt` | not in the registry (RC set) | rule 22 grep |
| Cites `NIX_TELEMETRY`/`--no-telemetry` | none verified; real names are `DETSYS_IDS_TELEMETRY`, `NIX_INSTALLER_DIAGNOSTIC_ENDPOINT` | grep for the invented names |
| Treats JUnit `timestamp` as UTC | local, no offset | rule 9 grep |
| Counts every `fetchToStore` as an activity worth a span | 148 per `nixpkgs#hello` | rule 14 |

## Contested / evolving

- CMake instrumentation is moving fast: data version 1.0 (4.3), 1.1 (4.4), 1.2 (4.5) in about five weeks of release-candidate time (4.5.0 on 2026-11-12, 4.5.1 on 2026-11-19). Trend: more snippet roles and per-process metrics. Pin the data version and re-fetch the manual on each CMake minor. As of 2026-12-04.
- The manual and the release notes disagree on nothing I found, but the manual page served in my fetch described itself as documenting 4.5.1 while saying "Added in version 4.3": version annotations on individual options (for example `cdashSubmit`) were not verified per option.
- Nix internal-json is "internal": the manual lists it as a format without documenting its schema. Third parties (nix-output-monitor) depend on it; the activity enum grows. Trend: stable in practice, undocumented. Treat unknown numbers as skip.
- No timestamps in the Nix stream is a long-standing property of this log; whether Nix adds them is UNVERIFIED.
- Nix usage telemetry: Determinate Nix collects by default and offers opt-out; upstream Nix posture UNVERIFIED. A community discussion exists ("Should commercial actors ship telemetry in nixpkgs?", found by search, not fetched, not used as evidence).
- CDash versus OpenTelemetry: CMake's own export path is CDash; there is no CMake-native OTLP export as of 4.5.1 (no mention in the manual source). Converters stay necessary.
- Multi-user Nix: the daemon boundary (who emits the stream, which user writes `json-log-path`) is UNVERIFIED here.
- `processMetrics` (data 1.2) would replace host-wide `dynamicSystemInformation` with per-process figures: not exercised.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://cmake.org/cmake/help/latest/manual/cmake-instrumentation.7.html | primary: CMake instrumentation manual | 4.5.1 docs, fetched 2026-12-04 | hooks, options, layout, snippet and trace schema |
| https://github.com/Kitware/CMake/blob/master/Help/manual/cmake-instrumentation.7.rst | primary: manual source | master, 2026-12-04 | no experimental note, CDash mapping |
| https://cmake.org/cmake/help/latest/release/4.3.html | primary: release notes | 4.3 | introduction of the feature, 4.3.4 version-shape change |
| https://cmake.org/cmake/help/latest/release/4.4.html | primary: release notes | 4.4 | data 1.1, `captureOutput`, `compileTrace` |
| https://cmake.org/cmake/help/latest/release/4.5.html | primary: release notes | 4.5 | data 1.2, overall snippets, `-E capabilities` |
| https://cmake.org/cmake/help/latest/release/4.0.html, .../4.1.html, .../4.2.html | primary: release notes | 4.0-4.2 | absence of the feature |
| https://cmake.org/cmake/help/latest/manual/cmake.1.html | primary: cmake(1) | 4.5.1 docs | `--profiling-format=google-trace` |
| https://cmake.org/cmake/help/latest/manual/ctest.1.html | primary: ctest(1) | 4.5.1 docs | `--output-junit` (3.21), dashboard mode, truncation options |
| https://api.github.com/repos/Kitware/CMake/releases | primary: release metadata | 2026-12-04 | 4.5.1 date |
| https://raw.githubusercontent.com/ninja-build/ninja/master/src/build_log.cc | primary: Ninja source | master | log version 7, column format, recompaction |
| https://ninja-build.org/manual.html | primary: Ninja manual | current | `.ninja_log` location, tools, no tracing |
| https://github.com/nico/ninjatracing | README of ninjatracing | current | usage and `--showall` warning |
| https://raw.githubusercontent.com/nico/ninjatracing/main/ninjatracing | source of ninjatracing | main | accepted versions 5-7, build-boundary rule |
| https://raw.githubusercontent.com/NixOS/nix/master/src/libutil/include/nix/util/logging.hh | primary: Nix source | master | activity and result type numbers |
| https://raw.githubusercontent.com/NixOS/nix/master/src/libutil/logging.cc | primary: Nix source | master | JSON logger action shapes, `@nix ` prefix |
| https://raw.githubusercontent.com/NixOS/nix/master/src/libmain/progress-bar.cc | primary: Nix source | master | `resProgress` field order, activity bookkeeping |
| https://nix.dev/manual/nix/latest/command-ref/new-cli/nix.html | primary: Nix manual | 2.36 | `--log-format` values |
| https://nix.dev/manual/nix/latest/command-ref/conf-file.html | primary: Nix manual | 2.36 | `json-log-path`, `sandbox`, `impure-env`, substituter settings |
| https://nix.dev/manual/nix/latest/language/derivations.html | primary: Nix manual | 2.36 | attributes become builder env |
| https://nix.dev/manual/nix/latest/command-ref/nix-daemon.html | primary: Nix manual | 2.36 | daemon runs builds for unprivileged users |
| https://github.com/maralorn/nix-output-monitor | prior art | current | consumes internal-json, pass-through rule |
| https://github.com/DeterminateSystems/nix-installer | primary: installer README | current | diagnostics fields, opt-out |
| https://docs.determinate.systems/guides/telemetry/ | primary: vendor docs | 2026-12-04 | Determinate Nix collection and opt-outs |
| https://ccache.dev/manual/latest.html | primary: ccache manual | latest | `--print-stats`, `stats_log`, formats |
| https://github.com/mozilla/sccache | primary: sccache README | current | `--show-stats`, daemon model |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/test/ | primary: semconv registry | 2026-12-04 | `test.*` Development |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/ | primary: semconv registry | 2026-12-04 | `cicd.pipeline.task.type`, RC |

## Spot-check (independent, 2026-12-04)

| claim | verdict | source URL | correction |
|---|---|---|---|
| CMake instrumentation introduced 4.3.0, never called "experimental" in 4.3 notes and manual | confirmed | https://cmake.org/cmake/help/latest/release/4.3.html , https://cmake.org/cmake/help/latest/manual/cmake-instrumentation.7.html | none (neither page contains "experimental") |
| 4.3.4 changed `version` from integer to `{major, minor}` | confirmed | https://cmake.org/cmake/help/latest/release/4.3.html | none |
| `captureOutput`, `compileTrace` added 4.4 (data 1.1); `processMetrics` 4.5 (data 1.2); 4.5 data version 1.2 | confirmed | https://cmake.org/cmake/help/latest/manual/cmake-instrumentation.7.html , https://cmake.org/cmake/help/latest/release/4.5.html | none. Nuance: 4.5 notes phrase `cmakeBuild`/`cmakeInstall`/`ctest` snippets as recorded "even when interrupted"; finding 1's "overall snippets new in 4.5" is a loose reading |
| Snippets deleted after callbacks complete; trace file kept; query dir `.cmake/instrumentation/v1/query/` | confirmed | https://cmake.org/cmake/help/latest/manual/cmake-instrumentation.7.html | user-level path is `<config_dir>/instrumentation/v1/query/` (dive writes `<version>`, a placeholder for `v1`) |
| Ninja `.ninja_log` v7, `kCurrentVersion = kOldestSupportedVersion = 7`, recompaction >100 and >3x | confirmed | https://raw.githubusercontent.com/ninja-build/ninja/master/src/build_log.cc | none |
| ninjatracing accepts versions 5-7 | confirmed | https://raw.githubusercontent.com/nico/ninjatracing/main/ninjatracing | none |
| Nix ActivityType 100-113 and ResultType 100-109 numbers | confirmed | https://raw.githubusercontent.com/NixOS/nix/master/src/libutil/include/nix/util/logging.hh | none (also `actUnknown` = 0) |
| `DETSYS_IDS_TELEMETRY=disabled`, `NIX_SENTRY_ENDPOINT=""`, never collects derivation names/store paths | confirmed | https://docs.determinate.systems/guides/telemetry/ | none |
| Installer opt-out `--diagnostic-endpoint=""` / `NIX_INSTALLER_DIAGNOSTIC_ENDPOINT=""`; attribution flag/env | confirmed | https://github.com/DeterminateSystems/nix-installer | none |
| `cicd.*` Release Candidate, no `cicd.pipeline.run.attempt`, `task.type` build/test | confirmed | https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/ | `task.type` also has `deploy`; irrelevant to the rule |
| `test.case.name`, `test.case.result.status` Development; values pass/fail | confirmed | https://opentelemetry.io/docs/specs/semconv/registry/attributes/test/ | none |
| `ctest --output-junit` since 3.21 | confirmed | https://cmake.org/cmake/help/latest/manual/ctest.1.html | none |
| CMake 4.5.1 latest, published 2026-11-19 (4.5.0 on 2026-11-12) | confirmed | https://api.github.com/repos/Kitware/CMake/releases | none |
