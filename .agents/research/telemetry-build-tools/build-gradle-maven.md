---
title: Gradle and Maven build telemetry (as of 2026-12)
topic: telemetry-build-tools / build-gradle-maven
agent: deep-dive researcher (telemetry program, wave 2)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 25
scope: |
  Covers opentelemetry-maven-extension 1.63.0-alpha (source read at tag v1.63.0, probed in containers against a local
  Collector 0.166.0), Gradle 9.9.3 build-event APIs (probed in a container), Develocity build scans versus OTLP, the community
  Gradle OTel plugin, per-build metrics and dimensions, joining the build trace to the CI run trace, daemon lifetime,
  usage-telemetry posture of the tools.
  Not covered: Bazel, CMake, Nix, Cargo (sibling dives); Kotlin/Android Gradle plugin specifics; Develocity server operations;
  mvnd behaviour (UNVERIFIED, no probe).
---

# Gradle and Maven build telemetry

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Maven: the extension at a glance](#1-maven-the-extension-at-a-glance)
   2. [Scout conflict 15: TRACEPARENT extraction](#2-scout-conflict-15-traceparent-extraction-settled)
   3. [Scout conflict 16: when the extension exports](#3-scout-conflict-16-when-the-extension-exports-settled)
   4. [Maven span model, attributes, failure shape](#4-maven-span-model-attributes-failure-shape)
   5. [Maven: transfer spans, test spans, build cache, Maven 4, mvnd](#5-maven-transfer-spans-test-spans-build-cache-maven-4-mvnd)
   6. [Gradle: Develocity versus OTLP](#6-gradle-develocity-versus-otlp)
   7. [Gradle: community OTel plugin](#7-gradle-community-otel-plugin)
   8. [Gradle: listeners and the configuration cache](#8-gradle-listeners-and-the-configuration-cache)
   9. [Gradle: cache-hit truth and test events](#9-gradle-cache-hit-truth-and-test-events)
   10. [Daemon lifetime versus per-build trace](#10-daemon-lifetime-versus-per-build-trace-check-against-tel-corr-08)
   11. [Joining the build trace to the CI run trace](#11-joining-the-build-trace-to-the-ci-run-trace-tel-ci)
   12. [Per-build metric set and safe dimensions](#12-per-build-metric-set-and-safe-dimensions)
   13. [Usage-telemetry posture of the tools themselves](#13-usage-telemetry-posture-of-the-tools-themselves)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- The Maven extension exports whenever any OTLP endpoint is set, not only with `OTEL_TRACES_EXPORTER=otlp`. Its README is wrong on this; the source and a probe agree ([source](https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/maven-extension/src/main/java/io/opentelemetry/maven/OpenTelemetrySdkService.java)).
- The Maven extension extracts `TRACEPARENT` from the environment at session start. It upper-cases the lookup key, so only `TRACEPARENT` works; a lowercase `traceparent` starts a new trace (probed).
- A generic `OTEL_EXPORTER_OTLP_ENDPOINT` also turns on metrics and logs export. For Maven that exports only SDK self-metrics, no build metrics. Set `OTEL_METRICS_EXPORTER=none` and `OTEL_LOGS_EXPORTER=none` unless you want them.
- Maven span model: one SERVER session span `Build: g:a:v`, one INTERNAL span per project, one INTERNAL span per mojo (`plugin:goal`). There are no per-test spans; `surefire:test` is one span (probed).
- A failed Maven build marks the mojo and project spans ERROR with an `exception` event. The session span stays unset, so derive build outcome from project spans.
- Transfer spans (`OTEL_INSTRUMENTATION_MAVEN_TRANSFER_ENABLED=true`) produced 196 spans for one small cold build, and 83 of them were root spans in their own traces. Keep them off in CI.
- The extension is `alpha` in the contrib stability table and Maven 4 is still `4.0.0-rc-7` on the download page (2026-12-04). The extension ran correctly on 3.9.16, 3.10.2 and 4.0.0-rc-7. Pin it exactly.
- Gradle has no official OTLP exporter. Develocity build scans are a proprietary push to a Develocity server, and scans publish to Gradle's free public service unless you opt out (`--no-scan`, `publishing.onlyIf { false }`; Maven `-Dscan=false`).
- The only maintained community plugin found is `com.atkinsondev.opentelemetry-build` 4.8.0 (2026-08-22). It reads the parent from `TRACE_ID`/`SPAN_ID`, not `TRACEPARENT`.
- Under the Gradle configuration cache, never register `buildFinished`, `taskGraph.afterTask` or `TaskExecutionListener` callbacks; use a `BuildService` that implements `OperationCompletionListener` registered through `BuildEventsListenerRegistry`.
- Reading `TRACEPARENT` with `System.getenv` at configuration time invalidates the Gradle configuration cache on every CI run. Reading it at execution time inside a build service keeps the cache entry reusable (probed).
- Gradle cache truth: for a `FROM-CACHE` task the listener reports `upToDate=true` and `fromCache=true`. Test `fromCache` first (probed).
- A Gradle daemon survived five builds with different `TRACEPARENT` values and each build saw its own value at execution time (daemon pid 47 and 48 constant within a run). Parent each build's trace on the per-build value, and never read the environment in daemon-scoped static init.
- Join to CI per TEL-CI: the build inherits the job's `TRACEPARENT` (Maven adopted it: trace id kept, session span parent set), carries the run-entity attributes as resource attributes, and exports none of them on metrics.
- Per-build metrics are not defined by OpenTelemetry semantic conventions; derive them from spans or define a vendor-prefixed set. Safe dimensions are tool, tool version, outcome, cache outcome and plugin:goal or task type.
- No fetched document states that Maven or the Gradle build tool sends usage telemetry itself (negative, UNVERIFIED). The one phone-home path is scan publishing, which our artifacts must never enable.

## Findings

### 1. Maven: the extension at a glance

- The extension lives in `opentelemetry-java-contrib/maven-extension`, listed as `alpha` in the contrib [README](https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/README.md) stability table. Latest release as of 2026-12-04 is v1.63.0 (2026-12-01), read at that tag; the jar is `opentelemetry-maven-extension-1.63.0-alpha.jar` ([CHANGELOG](https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/CHANGELOG.md)). The OTel SDK inside reported `telemetry.sdk.version=1.68.0` (probe).
- Install: jar in `${maven.home}/lib/ext`, `-Dmaven.ext.class.path=<jar>`, `<build><extensions>` in the pom, or `.mvn/extensions.xml` ([README](https://github.com/open-telemetry/opentelemetry-java-contrib/tree/main/maven-extension)). The probes use `-Dmaven.ext.class.path`.
- Configuration is a subset of SDK autoconfigure, as env or `-D`: `otel.traces.exporter` (only `none`, `otlp`), `otel.exporter.otlp.endpoint` (default `http://localhost:4317`), `otel.exporter.otlp.headers`, `otel.exporter.otlp.timeout` (default 10000 ms), `otel.resource.attributes`, `otel.instrumentation.maven.mojo.enabled` (default true), `otel.instrumentation.maven.transfer.enabled` (default false) ([README](https://github.com/open-telemetry/opentelemetry-java-contrib/tree/main/maven-extension)).
- `service.name` is `maven` and `service.version` is the Maven version (probe resource: `service.name=maven`, `service.version=3.9.16`, `telemetry.distro.name=opentelemetry-maven-extension`, `telemetry.distro.version=1.63.0-alpha`). Whether `OTEL_SERVICE_NAME` overrides it is UNVERIFIED.
- Experiment scaffolding: `scratch/build-gradle-maven/run-probe.sh`, `run-all.sh`, `run-extra.sh`, `analyze.py`, `collector.yaml` (collector `otel/opentelemetry-collector-contrib:0.166.0`, file exporter, ports 44400 gRPC and 44401 HTTP). Maven runs in `eclipse-temurin:21`; output stays in `~/.cache/research-lang/telemetry-tools/build-gradle-maven/`.

### 2. Scout conflict 15: TRACEPARENT extraction (settled)

The README has no mention of parent context. The source does it, at `sessionStarted`:

```java
// OtelExecutionListener.java (v1.63.0)
TextMapGetter<Map<String, String>> toUpperCaseTextMapGetter = new ToUpperCaseTextMapGetter();
Context context = openTelemetrySdkService.getPropagators().getTextMapPropagator()
    .extract(Context.current(), System.getenv(), toUpperCaseTextMapGetter);
... spanBuilder(spanName).setParent(context) ... .setSpanKind(SpanKind.SERVER)
```

```java
// ToUpperCaseTextMapGetter.java: upper-cases the LOOKUP key, not the environment keys
return environmentVariables.get(key.toUpperCase(Locale.ROOT));
```

Sources: [OtelExecutionListener.java](https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/maven-extension/src/main/java/io/opentelemetry/maven/OtelExecutionListener.java), [ToUpperCaseTextMapGetter.java](https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/maven-extension/src/main/java/io/opentelemetry/maven/ToUpperCaseTextMapGetter.java).

Consequence: the propagator asks for `traceparent`, the getter looks up `TRACEPARENT` in the raw environment map. A lowercase environment variable is never found. This matches [TEL-CORR-04](../telemetry-correlation.md) and the [env-carrier spec](https://opentelemetry.io/docs/specs/otel/context/env-carriers/) (case-insensitive match only on Windows; on Windows `System.getenv()` is also case-insensitive, UNVERIFIED here). It reads `System.getenv()` once at session start (TEL-CORR-01 satisfied for Maven), through the configured propagators (`OTEL_PROPAGATORS`).

Probe (Maven 3.9.16, `TID=0af7651916cd43dd8448eb211c80319c`, collector at 44401, `scratch/build-gradle-maven/run-all.sh`):

```text
d_tp_upper  TRACEPARENT=00-0af7...319c-b7ad6b7169203331-01  -> 10 spans, trace 0af7651916cd43dd8448eb211c80319c,
                                                              root "Build: probe:demo:1.0" parent=b7ad6b7169203331
e_tp_lower  traceparent=00-0af7...319c-b7ad6b7169203331-01  -> 10 spans, trace ee824a0fad80c2d2eac572cad4690949, root parent=''
f_tp_unsampled TRACEPARENT=...-00                           -> no spans exported at all (parent-based sampler obeys -00)
n_mvn3102   TRACEPARENT upper on Maven 3.10.2               -> trace 0af7...319c, root parent=b7ad6b7169203331
l_maven4    (no TRACEPARENT) Maven 4.0.0-rc-7               -> 10 spans, works
```

Correct versus incorrect carrier:

```sh
# correct
TRACEPARENT=00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01 mvn -B verify
# wrong: silently starts a new trace (probed, e_tp_lower)
traceparent=00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01 mvn -B verify
```

Note the extension does not log that an inherited `-00` silenced the build (TEL-CORR-09 asks tools to log this); I did not find such a log line in the probe logs, but I did not run with `-X`.

### 3. Scout conflict 16: when the extension exports (settled)

The README states: "The setting `-Dotel.traces.exporter` / `OTEL_TRACES_EXPORTER` MUST be defined ... Without this setting, the traces won't be exported" ([README](https://github.com/open-telemetry/opentelemetry-java-contrib/tree/main/maven-extension)). The source differs. `requireExplicitConfigOfTheOtlpExporter` forces `otel.<signal>.exporter=none` per signal only when no generic OTLP endpoint is configured, the signal's exporter is unset, and the signal's own endpoint is unset ([source](https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/maven-extension/src/main/java/io/opentelemetry/maven/OpenTelemetrySdkService.java)):

```java
if (configProperties.getString("otel.exporter.otlp.endpoint") != null) return properties; // nothing forced
for (String signalType : {"traces","metrics","logs"}) {
  boolean implicit = configProperties.getString("otel." + signalType + ".exporter") == null;
  boolean endpoint = configProperties.getString("otel.exporter.otlp." + signalType + ".endpoint") != null;
  if (implicit && !endpoint) properties.put("otel." + signalType + ".exporter", "none");
}
```

So the scout "exemplars" reading is right; the "languages" reading and the README are wrong. Probe results (collector received):

| Probe | Env | Result |
|---|---|---|
| `a_noenv` | none | nothing exported |
| `b_endpoint_only` | `OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:44401`, protocol `http/protobuf` | 10 spans and 4 SDK self-metrics (`io.opentelemetry.sdk.trace/queueSize`, `processedSpans`, `io.opentelemetry.exporters.otlp-http/otlp.exporter.seen`, `.exported`) |
| `g_traces_ep_only` | `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=.../v1/traces` | 10 spans, no metrics (metrics and logs forced to `none`) |
| `j_exporter_none` | `OTEL_TRACES_EXPORTER=none` plus endpoint | nothing exported |
| `k_sdk_disabled` | `OTEL_SDK_DISABLED=true` plus endpoint | nothing exported |
| (not probed) | `OTEL_TRACES_EXPORTER=otlp` only | by source reading, exports to the default `localhost:4317`; I did not probe it because 4317 is reserved for other workers |

Implications: (a) an agent that exports a generic `OTEL_EXPORTER_OTLP_ENDPOINT` for other tools in the same job turns Maven tracing on, including the self-metrics; (b) the only metrics Maven emits are the SDK's own, no build metrics exist ([source tree](https://github.com/open-telemetry/opentelemetry-java-contrib/tree/v1.63.0/maven-extension)). Lifecycle: the SDK is shut down in `@PreDestroy` with `shutdown().join(10, TimeUnit.SECONDS)`, plus an OTLP timeout of 10000 ms by default; a dead collector can therefore add up to roughly 10 s at exit (derived from source, not probed; see rule 14).

### 4. Maven span model, attributes, failure shape

Observed in `b_endpoint_only` (one trace, 10 spans), matching the source:

| Span | Kind | Parent | Attributes (probe) |
|---|---|---|---|
| `Build: <g>:<a>:<v>` (session) | SERVER (2) | inherited `TRACEPARENT` span, else none | `maven.project.groupId/artifactId/version` |
| `<g>:<a>` (project) | INTERNAL (1) | session | same three |
| `resources:resources`, `compiler:compile`, `surefire:test`, `jar:jar`, `failsafe:integration-test`, `failsafe:verify` ... (mojo) | INTERNAL (1) | project | project three plus `maven.plugin.groupId/artifactId/version`, `maven.execution.goal`, `maven.execution.id`, `maven.execution.lifecyclePhase` |

- Mojo span name is `<plugin short name>:<goal>`. Mojo spans end with status OK (code 1) on success ([source](https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/maven-extension/src/main/java/io/opentelemetry/maven/OtelExecutionListener.java)); `mojo.enabled=false` leaves 2 spans (session and project; probe `i_mojo_off`).
- Handlers add attributes and CLIENT kind for `deploy:deploy`, `jib:build`, `snyk:monitor`, `snyk:test`, `spring-boot:build-image` ([README](https://github.com/open-telemetry/opentelemetry-java-contrib/tree/main/maven-extension)): HTTP-ish attributes `http.method`, `http.url` (old names, pre-stable semconv; not probed), `peer.service`.
- Failure (`m_fail`, `-Dtest=Nope`): `surefire:test` status `{code:2, message:"Mojo Failed"}` with an `exception` event; project span `{code:2}` with an `exception` event (`exception.type`, `exception.message`, `exception.stacktrace`); the session span has no status. Source `sessionEnded` only ends the span (`spanRegistry.removeRootSpan().end()`). Exception messages and stack traces can carry paths, user names, repository URLs: treat as PII-risky (TEL-PRIV) and drop or redact in the Collector.
- Parallel builds (`-T`): supported since 1.10.0 ([CHANGELOG](https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/CHANGELOG.md), entry "Support Maven parallel builds"); not probed.

Mojo-instrumentation hook for plugin authors: `Span.current()` inside `execute()` enriches the extension's mojo span; extra child spans via `GlobalOpenTelemetry.get().getTracer(...)` ([README](https://github.com/open-telemetry/opentelemetry-java-contrib/tree/main/maven-extension)). A plugin must depend on the API only (see the service-and-library dive).

### 5. Maven: transfer spans, test spans, build cache, Maven 4, mvnd

- **Transfer spans.** `h_transfer` (cold local repository, `OTEL_INSTRUMENTATION_MAVEN_TRANSFER_ENABLED=true`) produced 206 spans: 196 CLIENT `GET https://repo.maven.apache.org/maven2/$groupId/...` spans. 113 had a parent and 83 had none, spread over 84 distinct traces, so the dependency-download root spans fragment the backend with orphan traces (analysis script `scratch/build-gradle-maven/analyze.py`; ad-hoc count). Attribute names: `http.request.method`, `url.template`, `url.path` (holding the full URL, not a path), `server.address`, `http.response.body.size`, `maven.transfer.type`, `maven.resource.name`. Do not enable in CI by default.
- **Test spans.** Surefire and failsafe produce no spans of their own. In the probe each is one mojo span (`surefire:test`, `failsafe:integration-test`, `failsafe:verify`). Test-level data needs the XML reports (JUnit conversion belongs to the test-run use case in the desktop-and-agent dive).
- **Build cache extension.** `org.apache.maven.extensions:maven-build-cache-extension` 1.3.0 requires Maven 3.9.0+ and works with Maven 4; local cache is a `build-cache` directory beside the local repository, entries hold `buildinfo.xml`; docs list `cache-report.xml` and `diff-*.xml` under internals ([docs](https://maven.apache.org/extensions/maven-build-cache-extension/)). I did not probe it: hit/miss log wording and report contents are UNVERIFIED. The OTel extension has no cache signal; treat cache truth as a separate ingest of `cache-report.xml`.
- **Maven 4.** As of 2026-12-04 the download page lists 3.10.2 as the recommended stable release and 4.0.0-rc-7 as the 4.x preview, "NOT safe for production use" ([download](https://maven.apache.org/download.cgi)). The extension changelog has "Support Maven 4.0" since 1.44.0 (2025-02-21). Probe `l_maven4` on 4.0.0-rc-7: same 10 spans.
- **mvnd.** The daemon keeps one JVM across builds and reuses classloaders ([README](https://github.com/apache/maven-mvnd)); the page is silent on per-build environment handling, so whether `System.getenv()` seen by the extension is per build is UNVERIFIED. The extension changelog notes "Fix lifecycle to support the Maven daemon" in 1.10.0. Do not assume `TRACEPARENT` continuity under mvnd without a stub probe (TEL-CORR-12).

### 6. Gradle: Develocity versus OTLP

- Develocity (Gradle's product, plugin `com.gradle.develocity`) captures build data and "transmits it to a server after the build has completed"; source code and output artifacts are not captured, but the scan captures OS username, hostname, IP addresses, build and test logging, resource usage and file fingerprints by default (each can be disabled or obfuscated) ([Gradle plugin manual](https://docs.develocity.ai/gradle-plugin/current/), [Maven extension manual](https://docs.develocity.ai/maven-extension/current/)).
- Free tier: with no server configured, scans publish to Gradle's hosted service at develocity.ai after the user agrees to the terms of service (`develocity { buildScan { termsOfUseUrl; termsOfUseAgree = "yes" } }`); the manual warns "Be careful not to commit agreement to the terms of service into a project that may be built by others". Without agreement the build asks interactively before publishing ([Gradle plugin manual](https://docs.develocity.ai/gradle-plugin/current/)). A scan is reachable by anyone holding the link (UNVERIFIED in the primary docs; stated by the third-party scan-action page seen in search results only).
- Publishing every build is the documented default once the plugin is applied and terms are accepted; to skip one build use `--no-scan`; for on-demand set `publishing.onlyIf { false }` and pass `--scan`. Background upload is on by default (`uploadInBackground`). Maven: `-Dscan=false` skips ([Maven extension manual](https://docs.develocity.ai/maven-extension/current/)). The free server does not support the build cache.
- It is not OTLP. I found no Develocity doc describing OTLP export; a search surfaced a pull-based Develocity Export API instead (UNVERIFIED: not fetched). To get Develocity data into OTLP you would build a bridge from that API. Treat scans and OTLP as separate paths with separate consent: scans are a vendor phone-home (TEL-USE posture), OTLP goes to the team's own Collector.
- Two plugin version numbers appear in primary sources and must not be confused: the Develocity plugin manual names 4.6.1 as latest at the page's last update; the community OTel plugin is at 4.8.0 (section 7).

### 7. Gradle: community OTel plugin

- `com.atkinsondev.opentelemetry-build`, source [craigatk/opentelemetry-gradle-plugin](https://github.com/craigatk/opentelemetry-gradle-plugin), Apache-2.0. Latest 4.8.0 created 2026-08-22 on the [plugin portal](https://plugins.gradle.org/plugin/com.atkinsondev.opentelemetry-build). Maintained in the sense that the default branch gets commits every few days (2026-11-11 to 2026-12-02), but the last five were all `renovate[bot]` dependency bumps ([commits](https://github.com/craigatk/opentelemetry-gradle-plugin/commits/main)); 2 open issues, 4 open PRs. A personal project of a Honeycomb engineer, not an OpenTelemetry project (search result, not a primary claim).
- Requires Java 21+ and Gradle 8.4+. Configuration cache: auto-detected on Gradle 8.5+; "experimental"; `task.type` and `task.did_work` unavailable under it ([README](https://github.com/craigatk/opentelemetry-gradle-plugin)).
- Span model: one trace per build, root `${project.name}-build`, one span per task (named by task path), per-test spans under `Test` tasks (nested executor/class/method by default). Attributes: root `build.task.names`, `build.success`; all spans `project.name`, `gradle.version`, `system.is_ci`; tasks `task.name`, `task.path`, `task.type`, `task.outcome`, `task.did_work`; tests `test.result`, `test.failure.message`, `test.failure.stacktrace` ([README](https://github.com/craigatk/opentelemetry-gradle-plugin)).
- Config: `endpoint`, `headers`, `serviceName` (default `gradle-builds`), `exporterMode` (`GRPC` default, `HTTP`, `ZIPKIN`), `OTEL_RESOURCE_ATTRIBUTES` honoured since 4.7.0.
- **Mismatch with TEL-CORR-01/04.** Parent context comes from `TRACE_ID` and `SPAN_ID` (configurable names), not `TRACEPARENT`. `TRACEPARENT` is only an output to `Exec` tasks (`taskTraceEnvironmentEnabled`), and that output "does not work when the configuration cache is enabled". So a CI wrapper must split `TRACEPARENT` into the two variables for the Gradle process only (a per-child env copy, TEL-CORR-03). Whether the plugin's own reads invalidate the configuration cache is UNVERIFIED (see section 8 for what a config-time read does).
- Test-failure attributes (`test.failure.stacktrace`) carry code and paths: redact (TEL-PRIV).

### 8. Gradle: listeners and the configuration cache

- Gradle docs (header "version 9.9.3") say plugins must not register build listeners created at configuration time: `BuildListener`, `TaskExecutionListener`, `gradle.taskGraph.afterTask`, `gradle.buildFinished`; they do not fire when configuration is skipped on a cache hit and registering them produces a configuration cache problem. The supported way is a `BuildService` implementing `OperationCompletionListener`, registered with `BuildEventsListenerRegistry.onTaskCompletion`; end-of-build logic moves to the service's `close()` ([requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html)).
- `BuildEventsListenerRegistry` (since 6.1): the listener "must be a `BuildService` instance", provider must come from `registerIfAbsent`, events arrive one at a time with timestamps, unsubscribes at build end ([javadoc](https://docs.gradle.org/current/javadoc/org/gradle/build/event/BuildEventsListenerRegistry.html)). Only task finish events are available this way; configuration, transforms, downloads, work items and tests need the Tooling API (`OperationType`: `TASK`, `TEST`, `PROJECT_CONFIGURATION`, `TRANSFORM`, `FILE_DOWNLOAD`, `WORK_ITEM`, `BUILD_PHASE` and `PROBLEMS`/`ROOT`/`TEST_METADATA` incubating) ([javadoc](https://docs.gradle.org/current/javadoc/org/gradle/tooling/events/OperationType.html)). The Tooling API embeds Gradle, always uses a daemon, and its version guarantee is five major releases back ([docs](https://docs.gradle.org/current/userguide/tooling_api.html)). That fits an external wrapper driving a build; it does not fit in-build instrumentation.
- **Reading the carrier.** Docs: a `System.getenv` read at configuration time "is correctly recorded as a build configuration input", so a changed value "re-runs the entire configuration phase, which is undesirable on CI builds"; use providers or a `ValueSource` ([requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html)). Probe (`gradle:jdk21`, Gradle 9.9.3, `scratch/build-gradle-maven/gradle-run.sh`, logs in `scratch/build-gradle-maven/results/`):

```text
# config-time read of TRACEPARENT (build.gradle: println "CFG ${System.getenv('TRACEPARENT')}")
--configuration-cache, TRACEPARENT=...dddd  -> "Configuration cache entry stored."
--configuration-cache, TRACEPARENT=...eeee  -> "Calculating task graph as configuration cache cannot be reused because
                                                environment variable 'TRACEPARENT' has changed."
# execution-time read only, inside the BuildService (close())
--configuration-cache, TRACEPARENT=...eeee  -> "OBS close TRACEPARENT=...eeee"  "Configuration cache entry reused."
--configuration-cache, TRACEPARENT=...aaaa  -> "OBS close TRACEPARENT=...aaaa"  "Configuration cache entry reused."
```

Incorrect versus correct:

```groovy
// WRONG under config cache: eager read, cache invalidated for every new TRACEPARENT; listener never fires on a hit
gradle.buildFinished { println System.getenv('TRACEPARENT') }
def parent = System.getenv('TRACEPARENT')            // configuration-time input

// RIGHT: listener is a BuildService; the carrier is read when the service runs
abstract class Obs implements BuildService<BuildServiceParameters.None>, OperationCompletionListener, AutoCloseable {
    void onFinish(FinishEvent e) { /* TaskFinishEvent -> span */ }
    void close() { /* end root span; read System.getenv('TRACEPARENT') only here or in onFinish */ }
}
```

I did not try `gradle.buildFinished` itself on 9.9.3 (the docs say it is reported as a problem; not reproduced).

### 9. Gradle: cache-hit truth and test events

- Console labels: `FROM-CACHE` means outputs were loaded from the build cache; `UP-TO-DATE` is a local up-to-date check in the same workspace; the build cache is off by default (`--build-cache` toggles) and the lookup order is local then remote ([build cache](https://docs.gradle.org/current/userguide/build_cache.html), [CLI](https://docs.gradle.org/current/userguide/command_line_interface.html)). The CLI page does not define `NO-SOURCE` or `SKIPPED`.
- Listener truth (`TaskSuccessResult`: `isUpToDate()` since 2.5, `isFromCache()` since 3.3 ([javadoc](https://docs.gradle.org/current/javadoc/org/gradle/tooling/events/task/TaskSuccessResult.html))). Probe, task `:compileJava` after `clean build` with a warm cache:

```text
> Task :compileJava FROM-CACHE
OBS task=:compileJava upToDate=true fromCache=true
```

So a cache hit also reports `upToDate=true`. Mapping to a cache-outcome dimension, in this order:

| Condition | `build.cache.outcome` |
|---|---|
| `TaskSkippedResult` with `NO-SOURCE` (probe: `skipped=NO-SOURCE`) | `no_source` |
| other `TaskSkippedResult` | `skipped` |
| `fromCache == true` | `from_cache` |
| `upToDate == true` | `up_to_date` |
| else | `executed` |

- Aggregate lifecycle tasks (`:classes`, `:assemble`, `:check`, `:build`) have no actions of their own; the probe reported `:classes upToDate=true` on a cold build and `:assemble upToDate=false` after a rerun. Compute hit rate over tasks that have actions (use `task.type` or an allow-list), not over all tasks, or the rate is inflated.
- Test events: Tooling API `OperationType.TEST` (+ `TEST_OUTPUT`, `TEST_METADATA` incubating). In-build, the community plugin makes per-test spans; Maven has none (section 5). Per-test names are unbounded: spans yes, metric dimensions never.

### 10. Daemon lifetime versus per-build trace (check against TEL-CORR-08)

- Gradle: the daemon is reused until it has been idle for 3 hours or memory is low, and reuse needs matching Java home and JVM args ([daemon docs](https://docs.gradle.org/current/userguide/gradle_daemon.html)). Probe: in the first run daemon pid 47 served five builds; in the rerun pid 48 served eight. Each build's `System.getenv('TRACEPARENT')` inside the build equalled the client's value for that build, never the value from the build that started the daemon (`results/gradle-run1.log`, `results/gradle-run2.log`).
- Verdict. TEL-CORR-08 stays correct for the daemon process: a value read when the daemon starts, or in any static initialiser of a daemon-scoped object, is stale and would own every later build's trace. The per-build environment, read inside the build, is the correct parent: the build is the unit of work and the client delivers a fresh environment per build. Therefore: one trace per build parented on that build's `TRACEPARENT`; daemon-scoped telemetry (JVM metrics, daemon lifetime span) is a separate trace and, if connected to anything, links to the first build's context, never parents it. No contradiction of TEL-CORR-08, a clarification: "service" means a process whose requests do not bring their own environment.
- Maven: one JVM per `mvn` invocation, SDK created at extension load and shut down at session end (singleton, `@PreDestroy`), so the extension needs nothing special. Under `mvnd` the lifetime changes (UNVERIFIED, section 5).
- Forked builds: Develocity's Maven docs mention `develocity.scan.disabled` for forked Maven builds (Invoker, Archetype, Release plugins). Forked Maven or Gradle children inherit `TRACEPARENT` and would start nested traces; pass `TRACEPARENT` explicitly only where the child contract says it reads it (TEL-CORR-05).

### 11. Joining the build trace to the CI run trace (TEL-CI-*)

Decision, building on [TEL-CI-02/06/09/11](../telemetry-correlation.md):

1. The job's first step publishes `TRACEPARENT` (job span as parent), `OTEL_RESOURCE_ATTRIBUTES` and `OTEL_TRACES_SAMPLER=parentbased_always_on` to `$GITHUB_ENV` (TEL-CI-11). `mvn` and `gradle` inherit them.
2. Maven: the extension adopts it (probe `d_tp_upper`; the session span's parent is the job span's id). `OTEL_RESOURCE_ATTRIBUTES` is read (`otel.resource.attributes`; the probe's `probe=...,mvn=...` attributes arrived on the resource). Carry `cicd.pipeline.run.id`, `<domain>.ci.run.attempt`, `cicd.pipeline.task.name`, `cicd.pipeline.task.run.id` there.
3. Gradle: the community plugin needs `TRACE_ID` and `SPAN_ID`; derive both from `TRACEPARENT` in the wrapper step for the Gradle process only. Resource attributes via `OTEL_RESOURCE_ATTRIBUTES` (honoured since plugin 4.7.0, `customTags` wins).
4. Sampling stays `parentbased_always_on`; an inherited `-00` silences Maven entirely (probe `f_tp_unsampled`), so the wrapper logs it.
5. Metrics carry none of the run-entity attributes (TEL-CI-09). The cicd semconv registry lists 16 `cicd.*` attributes, all "rc", and the metrics page says associating the run entity with metrics "inherently causes high cardinality" ([attributes](https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/), [metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/)).
6. Reruns: a rerun is a new `GITHUB_RUN_ATTEMPT` hence a new derived trace (TEL-CI-01); the build trace joins it through the inherited `TRACEPARENT`, nothing else is needed.

### 12. Per-build metric set and safe dimensions

No OpenTelemetry semconv defines build metrics: the cicd metrics page lists five `cicd.*` metrics (`cicd.pipeline.run.duration`, `cicd.pipeline.run.active`, `cicd.worker.count`, `cicd.pipeline.run.errors`, `cicd.system.errors`), none per build tool ([metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/)). Neither the Maven extension nor the community plugin emits metrics (Maven: SDK self-metrics only, probed). Recommended vendor-prefixed set (`<domain>.build.*`, names are a proposal, not a registry):

| Metric | Type, unit | Dimensions (allow-list) |
|---|---|---|
| `<domain>.build.duration` | histogram, `s` | `build.tool` (`maven`, `gradle`), `build.tool.version`, `build.outcome` (`success`, `failure`), `ci.system` |
| `<domain>.build.task.duration` | histogram, `s` | `build.tool`, `build.task.kind` (Maven `plugin:goal`; Gradle task type class), `build.cache.outcome` |
| `<domain>.build.task.count` | counter, `{task}` | same plus `build.cache.outcome` |
| `<domain>.build.cache.requests` | counter, `{request}` | `build.cache.outcome` (hit/miss), `build.cache.scope` (`local`, `remote`) |
| `<domain>.build.test.count` | counter, `{test}` | `build.test.result` (`passed`, `failed`, `skipped`) only |
| `<domain>.build.dependency.download.bytes` | counter, `By` | `build.tool`, `server.address` |

Never dimensions: run id, attempt, check-run id, commit, trace id, Gradle task path, Maven artifactId or module name across a fleet, test class or method, dependency coordinates, exception message, username, hostname, workspace path. `build.task.kind` is bounded by the set of plugins and task types in use; cap it at ~50 values in the Collector (cardinality budget owned by TEL-SIG, not restated here).

Derive durations from spans where possible: the Collector's spanmetrics connector over mojo and task spans gives duration and count without touching the build (spanmetrics itself not exercised here).

### 13. Usage-telemetry posture of the tools themselves

- Gradle build tool and Maven core: none of the fetched docs state that they send usage telemetry, and none states that they do not (negative, UNVERIFIED). The Develocity privacy policy covers "Gradle's Services and the Develocity software" and "does not name the open source build tool" ([privacy](https://develocity.ai/legal/privacy)). A search for a Gradle telemetry statement returned nothing conclusive. Rule of thumb for artifacts: assume the only phone-home path is scan publishing and keep it explicitly off.
- Develocity scans are a consent decision per project (terms of service agreement) and a data-leaving-the-machine event (username, hostname, IP, logs, file hashes); publish artifacts must not carry `termsOfUseAgree = "yes"`.
- Our own build OTLP follows the existing split: OTLP traces go to the team's Collector (observability class); usage telemetry never reads `TRACEPARENT` (TEL-CORR-11) and must not be piggy-backed on the build exporter.

## Normative guidance candidates

1. **Set the exporter explicitly; never rely on the Maven README.** When tracing Maven in CI set `OTEL_TRACES_EXPORTER=otlp`, `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_PROTOCOL`, `OTEL_METRICS_EXPORTER=none`, `OTEL_LOGS_EXPORTER=none` together. Rationale: any generic endpoint enables all three signals; the README's "MUST define the exporter" is wrong. Verify: `git ls-files -z '*.yml' '*.yaml' '*.sh' | xargs -0 -r grep -n -E 'OTEL_EXPORTER_OTLP_ENDPOINT'` hits in a Maven job are each accompanied by `OTEL_METRICS_EXPORTER` in the same file.
2. **Pin the Maven extension exactly.** Declare `io.opentelemetry.contrib:opentelemetry-maven-extension` with an exact version (current `1.63.0-alpha`) in `.mvn/extensions.xml`, or a checksum-verified jar. Rationale: contrib stability is `alpha`. Verify: `git ls-files -z '.mvn/extensions.xml' | xargs -0 -r grep -E -A2 'opentelemetry-maven-extension'` shows a `<version>` with no range and no `LATEST`/`RELEASE`.
3. **Carrier key is upper case.** Export `TRACEPARENT` upper case only; never rely on `traceparent`. Rationale: the extension's getter upper-cases the lookup key only (probed). Verify: `git ls-files -z | xargs -0 -r grep -n -E '(^|[^A-Z_])traceparent=' | grep -v -i 'header'` prints nothing for env assignments.
4. **A continuity stub test for every traced build entry point.** Run the real `mvn`/`gradle` wrapper with a known `TRACEPARENT` against a local Collector and assert exported root trace id equals chars 4-35 and the session/root span's parent is the supplied span id (TEL-CORR-12). Verify: a test or CI step exists that greps the collector output for the trace id (named reading heuristic: an assertion on `parentSpanId`).
5. **Transfer spans off in CI.** Never set `OTEL_INSTRUMENTATION_MAVEN_TRANSFER_ENABLED=true` in committed CI configuration. Rationale: 196 spans and 83 orphan traces for one small build (probed). Verify: `git ls-files -z '*.yml' '*.yaml' '*.sh' '*.properties' | xargs -0 -r grep -n -E 'MAVEN_TRANSFER_ENABLED=true|maven\.transfer\.enabled=true'` prints nothing.
6. **Maven build outcome comes from project spans.** Compute `build.outcome=failure` when any project span has status ERROR; never from the session span. Rationale: the session span status is never set (source `sessionEnded`). Verify: reading heuristic on dashboards/queries: no query filters `Build:%` spans on `status`.
7. **Redact exception and test-failure payloads at the Collector.** Drop or hash `exception.stacktrace`, `exception.message`, `test.failure.stacktrace`, `test.failure.message` before leaving the trust domain unless the backend is the team's own. Rationale: paths, usernames, repository URLs (probed `exception.message`). Verify: the Collector config contains `delete_key`/`transform` statements naming these keys: `git ls-files -z '*collector*.y*ml' | xargs -0 -r grep -n -E 'exception\.stacktrace'`.
8. **Treat the Maven extension as optional in gating.** Do not make a green build depend on export success; a dead collector adds up to ~10 s at shutdown (source `join(10, SECONDS)`, default OTLP timeout 10000 ms; unprobed). Set `OTEL_EXPORTER_OTLP_TIMEOUT` to 2000 or less in CI. Verify: `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n 'OTEL_EXPORTER_OTLP_TIMEOUT'` present in Maven jobs.
9. **Maven 4 is preview.** Do not require Maven 4 for tracing and do not describe it as released; cite the version and date when stating status (rc-7 on 2026-12-04). Verify: `git ls-files -z '*.md' | xargs -0 -r grep -n -i -E 'maven 4' ` lines carry a version or date.
10. **Gradle observers are build services.** Observe tasks with a `BuildService` implementing `OperationCompletionListener` registered via `BuildEventsListenerRegistry.onTaskCompletion`. Never use `gradle.buildFinished`, `gradle.taskGraph.afterTask`, `gradle.addListener`, `TaskExecutionListener` or `BuildListener`. Verify: `git ls-files -z '*.gradle' '*.gradle.kts' '*.groovy' '*.kt' | xargs -0 -r grep -n -E 'buildFinished|taskGraph\.(afterTask|beforeTask)|addListener\(|TaskExecutionListener|BuildListener'` prints nothing.
11. **No configuration-time carrier reads in Gradle.** Read `TRACEPARENT`, `BAGGAGE` and `OTEL_*` only at execution time (service, `ValueSource` or a provider wired into a task input), never `System.getenv` in a build script body or plugin `apply`. Rationale: every CI run has a new `TRACEPARENT` and the configuration cache would be rebuilt every time (probed). Verify: `git ls-files -z '*.gradle' '*.gradle.kts' '*.kt' '*.groovy' | xargs -0 -r grep -n -E "System\.getenv\(.?(TRACEPARENT|TRACESTATE|BAGGAGE|OTEL_)"` prints nothing outside a `BuildService`/`ValueSource` class; run the build twice with different `TRACEPARENT` and expect "Configuration cache entry reused".
12. **Classify Gradle cache outcome in a fixed order.** Test `no_source`/`skipped`, then `fromCache`, then `upToDate`, then `executed`. Rationale: a cache hit reports `upToDate=true` too. Verify: reading heuristic: in listener code `isFromCache` is evaluated before `isUpToDate`; `git ls-files -z '*.gradle' '*.kt' '*.java' | xargs -0 -r grep -n -E 'isUpToDate|upToDate'` hits are preceded by a `fromCache` check.
13. **Compute hit rate over tasks that did work.** Exclude `NO-SOURCE`, skipped and action-less lifecycle tasks from the denominator. Verify: the metric query or code names the exclusion (`build.cache.outcome != "no_source"`).
14. **Pin the community plugin and bridge its carrier.** Use `com.atkinsondev.opentelemetry-build` with an exact version (4.8.0 as of 2026-08-22), Java 21+, Gradle 8.4+; the CI wrapper sets `TRACE_ID` and `SPAN_ID` from `TRACEPARENT` for the Gradle child only. Verify: `git ls-files -z '*.gradle' '*.gradle.kts' '*.toml' | xargs -0 -r grep -n -E 'opentelemetry-build'` shows an exact version; the wrapper sets `TRACE_ID` and `SPAN_ID` in a per-child env copy (TEL-CORR-03).
15. **Scans never default on.** Committed Gradle and Maven config must not contain `termsOfUseAgree = "yes"`/`"yes"` equivalents, and CI invocations pass `--no-scan` (Gradle) or `-Dscan=false` (Maven) unless a team Develocity server is configured. Rationale: free scans publish username, hostname, IPs, logs and file hashes to a vendor service. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'termsOfUseAgree'` prints nothing; `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E '(gradlew?|mvnw?) ' | grep -v -E -- '--no-scan|-Dscan=false'` prints no build invocation of a project that applies `com.gradle.develocity`.
16. **One trace per build, parented on the build's own TRACEPARENT; daemon scope links.** Never read the carrier in daemon- or JVM-scoped initialisers; daemon-lifetime telemetry is a separate trace linking, not parenting (TEL-CORR-08). Verify: continuity stub test (rule 4) run twice against one warm daemon: second build's trace id equals the second `TRACEPARENT`.
17. **Join to CI via inheritance plus resource attributes.** Builds in CI inherit the job `TRACEPARENT` and `OTEL_RESOURCE_ATTRIBUTES` with `cicd.pipeline.run.id`, `<domain>.ci.run.attempt`, `cicd.pipeline.task.name`, `cicd.pipeline.task.run.id` (TEL-CI-06). Verify: a collector output grep shows all four on the build's resource.
18. **No run-entity attributes on build metrics.** Metric dimensions come from the allow-list in section 12 only; a Collector `resource`/`attributes` processor deletes run id, attempt, check-run id and commit from metrics (TEL-CI-09). Verify: `git ls-files -z '*collector*.y*ml' | xargs -0 -r grep -n -E 'cicd\.pipeline\.run\.id'` appears only under traces pipelines or delete rules.
19. **Build metrics are derived, vendor-prefixed and bounded.** Use the section 12 names under the team's reverse-domain prefix, never an invented `cicd.*` or `build.*` name presented as semconv. Verify: `git ls-files -z '*.py' '*.rs' '*.ts' '*.java' '*.kt' '*.yaml' | xargs -0 -r grep -n -E '"(cicd|build)\.[a-z_.]+"'` hits are on the list of registered names.
20. **Sample with `parentbased_always_on`; log a silenced build.** The wrapper logs at debug when the inherited `TRACEPARENT` ends in `-00` and tracing is therefore off (TEL-CORR-09); the Maven extension itself logs nothing. Verify: a wrapper test with a `-00` carrier prints the line.
21. **Do not copy exporter credentials into build output.** `OTEL_EXPORTER_OTLP_HEADERS` set for a build step is passed only to that process and never echoed by `mvn -X`/`gradle --debug` logs (TEL-CORR-06). Verify: `git ls-files -z '*.yml' '*.sh' | xargs -0 -r grep -n -E 'mvn .*-X|--debug'` in jobs that set `OTEL_EXPORTER_OTLP_HEADERS` prints nothing.
22. **Claim status with version and date.** Any statement about the Maven extension, Maven 4, the community plugin or `cicd.*` semconv stability names the version and "as of YYYY-MM". Verify: reading heuristic on docs.

## AI-agent angle

| What an LLM gets wrong | Smallest mechanical check |
|---|---|
| Says the Maven extension needs `OTEL_TRACES_EXPORTER=otlp` and is a no-op otherwise (README text, outdated) | Probe: set only `OTEL_EXPORTER_OTLP_ENDPOINT`; assert spans arrive. Grep rule 1. |
| Sets `-javaagent` via `MAVEN_OPTS`/`JAVA_TOOL_OPTIONS` to trace Maven with the OTel Java agent instead of the build extension | `grep -n -E 'javaagent.*opentelemetry' ` in build config; replace with the extension (UNVERIFIED that the agent is wrong for Maven; it traces JVM libraries, not mojos). |
| Writes lowercase `traceparent` or `OTEL_TRACE_PARENT` | Rule 3 grep; stub test rule 4. |
| Uses `gradle.buildFinished { }`, `taskGraph.afterTask`, `TaskExecutionListener` (pre-configuration-cache idiom) | Rule 10 grep; run with `--configuration-cache`. |
| Reads `System.getenv("TRACEPARENT")` in `build.gradle` top level | Rule 11 grep; double run, expect "Configuration cache entry reused". |
| Treats `isUpToDate()` as "not executed, not cached" and double-counts cache hits | Rule 12: `isFromCache` first; unit test with a hit fixture. |
| Invents an official "OpenTelemetry Gradle plugin" id (`io.opentelemetry.gradle`, `io.opentelemetry.build`) | The only plugin found is `com.atkinsondev.opentelemetry-build`; `git ls-files -z '*.gradle*' \| xargs -0 -r grep -n 'io.opentelemetry' ` in `plugins {}` blocks is suspect. |
| Believes the Gradle plugin reads `TRACEPARENT` | The README names `TRACE_ID`/`SPAN_ID`; wrapper test (rule 14). |
| Says free build scans are private or "just run `--scan`" in CI | Rule 15 grep; scans publish username, host, IP, logs, file hashes. |
| Says Maven 4 is GA, or that the extension needs Maven 3 | Download page says 4.0.0-rc-7 preview (2026-12-04); rule 9. |
| Expects per-test spans from surefire or failsafe | Probe shows one `surefire:test` mojo span; look for JUnit XML ingest instead. |
| Puts `maven.project.artifactId`, task path or test name on metrics | Rule 18/19: the metric allow-list. |
| Passes the carrier to Gradle through `gradle.properties` or `-D` | Env only (Gradle tracks `-P`/`-D` as inputs too: probe showed `-Pcfg` flips invalidate the cache). |

## Contested / evolving

- **Maven extension maturity (as of 2026-12-04).** `alpha` in the contrib table, yet used in the Jenkins plugin integration and with Maven 4 support since 1.44.0 (2025-02-21); the README and source disagree on defaults. Trend: stay on exact pins; expect a stability promotion or a move out of contrib, neither announced in fetched sources.
- **Maven 4 GA.** Still `4.0.0-rc-7`, "NOT safe for production use" on the download page (2026-12-04); earlier RC announcements promised "last planned RC" and were extended through rc-7.
- **Gradle first-party OTLP.** None found. Develocity remains the vendor path (pull Export API, per search snippet only). Community plugin 4.8.0 is a single-maintainer project with dependency-bump-only recent commits. Trend: unknown; revisit when Gradle publishes an OTLP or telemetry doc.
- **Carrier convention.** The env-carrier spec is Stable ([spec](https://opentelemetry.io/docs/specs/otel/context/env-carriers/)) but neither tool-side implementation follows it fully: Maven reads only upper-case `TRACEPARENT` and not `BAGGAGE`/`TRACESTATE` explicitly (it uses the configured propagators, so `BAGGAGE` handling is UNVERIFIED), and the Gradle plugin reads `TRACE_ID`/`SPAN_ID`. Trend: converge on `TRACEPARENT`.
- **cicd semconv.** All 16 `cicd.*` attributes are `rc` as of 2026-12-04; names may still change, which is why rules 17-19 pin names with a date.
- **Daemon environment semantics.** Gradle gave a per-build environment in the probe, which the docs do not promise ("lists environment variables among the data sent" but is silent on change handling); treat as observed behaviour of 9.9.3, re-probe on upgrade.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://github.com/open-telemetry/opentelemetry-java-contrib/tree/main/maven-extension | Maven extension README (primary) | v1.63.0 era, 2026-12 | config table, span attributes; contains the wrong "MUST define exporter" text |
| https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/maven-extension/src/main/java/io/opentelemetry/maven/OpenTelemetrySdkService.java | SDK service source (primary) | tag v1.63.0, 2026-12-01 | settles conflict 16 |
| https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/maven-extension/src/main/java/io/opentelemetry/maven/OtelExecutionListener.java | Execution listener source (primary) | v1.63.0 | session/project/mojo spans, env extract, failure handling |
| https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/maven-extension/src/main/java/io/opentelemetry/maven/ToUpperCaseTextMapGetter.java | Env getter source (primary) | v1.63.0 | settles conflict 15 |
| https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/CHANGELOG.md | Contrib changelog (primary) | through 1.63.0 (2026-12-01) | Maven 4 support (1.44.0), daemon, parallel builds |
| https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/README.md | Contrib stability table (primary) | v1.63.0 | extension marked alpha |
| https://docs.gradle.org/current/userguide/configuration_cache_requirements.html | Gradle configuration cache requirements (primary) | Gradle 9.9.3 docs | listener bans, env inputs, supported replacements |
| https://docs.gradle.org/current/userguide/build_cache.html | Gradle build cache (primary) | Gradle 9.9.3 docs | FROM-CACHE versus UP-TO-DATE, local/remote order |
| https://docs.gradle.org/current/userguide/command_line_interface.html | Gradle CLI reference (primary) | Gradle 9.9.3 docs | `--scan`, `--build-cache`, `--offline` |
| https://docs.gradle.org/current/javadoc/org/gradle/build/event/BuildEventsListenerRegistry.html | Listener registry javadoc (primary) | since 6.1 | CC-safe task listener API |
| https://docs.gradle.org/current/javadoc/org/gradle/tooling/events/task/TaskSuccessResult.html | Task result javadoc (primary) | `isFromCache` since 3.3 | cache truth |
| https://docs.gradle.org/current/javadoc/org/gradle/tooling/events/OperationType.html | Tooling API event types (primary) | through 8.13+ | which events exist and which are incubating |
| https://docs.gradle.org/current/userguide/gradle_daemon.html | Gradle daemon docs (primary) | Gradle 9.9.3 docs | 3 h idle timeout, reuse rules |
| https://docs.gradle.org/current/userguide/tooling_api.html | Tooling API overview (primary) | Gradle 9.9.3 docs | five-major-release guarantee, always daemon |
| https://docs.develocity.ai/gradle-plugin/current/ | Develocity Gradle plugin manual (primary, vendor) | plugin 4.6.1 era | scan defaults, terms, `--no-scan`, data captured |
| https://docs.develocity.ai/maven-extension/current/ | Develocity Maven extension manual (primary, vendor) | 2026 | `-Dscan=false`, data captured |
| https://develocity.ai/legal/privacy | Develocity privacy policy (primary, vendor) | 2026 | scope excludes the open-source build tool |
| https://github.com/craigatk/opentelemetry-gradle-plugin | Community Gradle OTel plugin README | 4.8.0 era | config, span model, `TRACE_ID`/`SPAN_ID` |
| https://plugins.gradle.org/plugin/com.atkinsondev.opentelemetry-build | Plugin portal page | 4.8.0, 2026-08-22 | version and date |
| https://github.com/craigatk/opentelemetry-gradle-plugin/commits/main | Commit history | 2026-11 to 2026-12 | maintenance signal (bot-only) |
| https://maven.apache.org/download.cgi | Maven download page (primary) | published 2026-12-03 | 3.10.2 stable, 4.0.0-rc-7 preview |
| https://maven.apache.org/extensions/maven-build-cache-extension/ | Maven build cache extension docs (primary) | 1.3.0 | Maven 3.9+/4, buildinfo and cache-report files |
| https://github.com/apache/maven-mvnd | mvnd README | 2026 | daemon model, silent on env handling |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/ | cicd attribute registry (primary) | 2026-12, all rc | which `cicd.*` names exist |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ | cicd metrics semconv (primary) | 2026-12 | no build-tool metrics, run id cardinality warning |
| https://opentelemetry.io/docs/specs/otel/context/env-carriers/ | Env carrier spec (primary) | Stable, 2026 | key normalisation, startup-input guidance |

Experiment artefacts (all under `.agents/research/telemetry-build-tools/scratch/build-gradle-maven/`): `run-probe.sh`, `run-all.sh`, `run-extra.sh`, `collector.yaml`, `pom.xml`, `analyze.py`, `gradle-run.sh`, `gradle-proj/`, `results/gradle-run1.log`, `results/gradle-run2.log`. Raw OTLP-JSON output and Maven logs stay in `~/.cache/research-lang/telemetry-tools/build-gradle-maven/`.

## Spot-check (independent, 2026-12-04)

| Claim | Verdict | Source URL | Correction |
|---|---|---|---|
| Source forces `otel.<signal>.exporter=none` only when no generic OTLP endpoint, no exporter, no signal endpoint (conflict 16; rule 1) | confirmed | https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/maven-extension/src/main/java/io/opentelemetry/maven/OpenTelemetrySdkService.java | none (README says exporter "MUST be defined", confirmed as the contradicted text) |
| Getter upper-cases the lookup key only; lowercase `traceparent` env ignored (rule 3) | confirmed | https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/maven-extension/src/main/java/io/opentelemetry/maven/ToUpperCaseTextMapGetter.java | none |
| Shutdown `join(10, SECONDS)`, OTLP timeout default 10000 ms, endpoint default `localhost:4317`, transfer default false (rule 8) | confirmed | https://github.com/open-telemetry/opentelemetry-java-contrib/tree/main/maven-extension | none |
| Extension `alpha`; v1.63.0 dated 2026-12-01; Maven 4 support since 1.44.0 (2025-02-21) (rule 2, 22) | confirmed | https://github.com/open-telemetry/opentelemetry-java-contrib/blob/v1.63.0/CHANGELOG.md | none. The 1.10.0 entries (parallel builds, Maven daemon) were not visible in the truncated fetch: unverifiable |
| Maven 3.10.2 recommended, 4.0.0-rc-7 preview "NOT safe for production use" (rule 9) | confirmed | https://maven.apache.org/download.cgi | none (page also lists mvnd 2.0.0-rc-3 as preview) |
| `isUpToDate()` since 2.5, `isFromCache()` since 3.3; cache hit also reports upToDate (rule 12) | confirmed (versions); probe not re-run | https://docs.gradle.org/current/javadoc/org/gradle/tooling/events/task/TaskSuccessResult.html | the "hit also reports upToDate=true" behaviour is a probe result, javadoc does not state it: unverifiable from docs |
| Community plugin 4.8.0 (2026-08-22), parent from `TRACE_ID`/`SPAN_ID`, `TRACEPARENT` output only, Java 21+, Gradle 8.4+, defaults `gradle-builds`/GRPC (rule 14) | confirmed | https://github.com/craigatk/opentelemetry-gradle-plugin ; https://plugins.gradle.org/plugin/com.atkinsondev.opentelemetry-build | none |
| Config cache bans `buildFinished`/`taskGraph.afterTask`/listeners; `BuildEventsListenerRegistry` (since 6.1, listener must be a BuildService); config-time env read invalidates cache (rules 10, 11) | confirmed | https://docs.gradle.org/current/userguide/configuration_cache_requirements.html ; https://docs.gradle.org/current/javadoc/org/gradle/build/event/BuildEventsListenerRegistry.html | minor: the page's worked example is `BUILD_NUMBER` with `providers.environmentVariable()`; the dive's phrasing is a faithful generalisation. Daemon idle 3 h and reuse rules also confirmed (gradle_daemon.html) |
| Maven `-Dscan=false` skips scan; scan captures username, hostname, network addresses (rule 15) | confirmed | https://docs.develocity.ai/maven-extension/current/ | only first 100k of 210k chars read; the Gradle-side `--no-scan`, `termsOfUseAgree` and free-tier claims were not re-fetched: unverifiable here |
| cicd semconv: five `cicd.*` metrics, all `rc` (section 12) | confirmed | https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ | none; "16 attributes" count not re-checked |

Counts: confirmed 9, corrected 0, unverifiable 0 as whole rows (sub-claims noted above).
