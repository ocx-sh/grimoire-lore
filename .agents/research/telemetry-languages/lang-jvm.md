---
title: "Java and Kotlin telemetry integration: SDK, agent, flush, carrier, coroutines"
topic: telemetry / languages / jvm
agent: deep-dive researcher (lang-jvm)
model: sonnet
date_researched: 2026-12-04
sources_count: 17
scope: |
  Covers OpenTelemetry Java SDK 1.68.0 / agent 2.34.0 and Kotlin (opentelemetry-extension-kotlin, the KMP project
  opentelemetry-kotlin 0.11.0) for a short-lived CLI and a service: versions and stability, flush on exit, env
  precedence, TRACEPARENT carrier, startup cost, context in threads and coroutines, log and metric bridges.
  Not covered: Spring Boot starter, Android, GraalVM native-image, Gradle/Maven plugin wiring (see build-gradle-maven dive),
  per-language logging discipline (not a JVM topic here), logback/log4j appenders were read from docs, not run.
---

# Java and Kotlin telemetry integration

## Table of contents

1. Versions and per-signal stability (as of 2026-12-04)
2. Agent vs autoconfigure vs manual SDK; startup cost
3. Exit and flush: what actually delivers (experiment)
4. Env-var behaviour: disabled, protocol, timeout, precedence (experiment)
5. TRACEPARENT: extract once, inject into a child (experiment)
6. Libraries vs applications; Gradle/Maven wiring
7. Threads, virtual threads, executors (experiment)
8. Kotlin: coroutines, Kotlin version trap, KMP status (experiment)
9. Log bridge, Micrometer, declarative config
10. Normative guidance candidates / AI-agent angle / Contested / Sources

## Summary

- Pin `io.opentelemetry:opentelemetry-bom:1.68.0` (2026-11-06) for API/SDK/exporters and `opentelemetry-instrumentation-bom(-alpha):2.34.0` (2026-11-19) for agent and bridges. Traces, metrics, logs are all Stable in Java.
- A CLI uses `AutoConfiguredOpenTelemetrySdk.initialize()` (or `builder()...build()`), not the agent. Measured on a loaded 12-core box: plain JVM hello about 50 ms, SDK autoconfigure about 570 ms, javaagent about 3400 ms (best of 8).
- Never end a CLI with `Runtime.halt()`: 0 of 50 spans arrived with halt, in both default and tuned batch settings. `return`, `System.exit`, `sdk.close()` and `forceFlush().join()` all delivered 50 of 50.
- `disableShutdownHook()` without your own `close()` lost 50 of 50 spans.
- The default batch queue (2048) drops under burst: 3000 spans emitted instantly, 2560 arrived; `OTEL_BSP_MAX_QUEUE_SIZE=8192` delivered 3000.
- Do not create spans in your own shutdown hook while the SDK's hook is registered: 8 of 8 runs lost the span. Register ONE hook that ends spans, then closes the SDK.
- `OTEL_SDK_DISABLED` only honours `true`/`TRUE`; `1` and `yes` still export (probed, SDK and agent).
- Java's default `OTEL_EXPORTER_OTLP_PROTOCOL` is `grpc` for the SDK (an endpoint pointing at the HTTP port received nothing); the agent defaults to `http/protobuf`. Timeout is milliseconds.
- Precedence is not "env beats code": system property beats env beats `addPropertiesSupplier`, but `addPropertiesCustomizer` and `addResourceCustomizer` beat env, and a manually built SDK ignores env entirely.
- Nothing in Java reads `TRACEPARENT` for you, agent included (agent hello-world trace id differed from the env value). Extract once with `EnvironmentGetter` from `opentelemetry-api-incubator:1.68.0-alpha`; inject into `ProcessBuilder.environment()` with `EnvironmentSetter`. Parent and child shared one trace id.
- `OTEL_TRACES_EXPORTER=none` produces all-zero trace ids in SDK 1.68.0; a tool that must propagate context cannot use it.
- Raw platform threads, virtual threads and executors lose the span; `Context.wrap`/`Context.taskWrapping` keep it (virtual threads included).
- Kotlin: `opentelemetry-extension-kotlin:1.68.0` is compiled with Kotlin metadata 2.4.0 and fails to compile under kotlinc 2.2.20; use Kotlin 2.4+ . Raw `launch(Dispatchers.Default)` and `withContext(IO)` lose the span; `+ Context.current().asContextElement()` keeps it.
- `OTEL_CONFIG_FILE` works in 1.68.0 (needs `opentelemetry-sdk-extension-declarative-config:1.68.0-alpha`); the docs name `otel.experimental.config.file` and that variable did nothing in the probe.
- Kotlin Multiplatform (`opentelemetry-kotlin` 0.11.0, 2026-11-27): JVM and Android are the only "production" tiers by its README, but the project is pre-1.0 with breaking changes each release; for JVM Kotlin use the Java SDK.

## Findings

### 1. Versions and stability (as of 2026-12-04)

| Artifact | Version | Date | Stability | Source |
|---|---|---|---|---|
| `opentelemetry-api`, `-sdk`, `-sdk-extension-autoconfigure`, `-exporter-otlp`, `-extension-kotlin` | 1.68.0 | 2026-11-06 | Stable | [Maven metadata, scratch `versions.txt`](https://repo1.maven.org/maven2/io/opentelemetry/opentelemetry-sdk/maven-metadata.xml), [CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/CHANGELOG.md) |
| `opentelemetry-api-incubator` (carrier), `-sdk-extension-incubator`, `-sdk-extension-declarative-config` | 1.68.0-alpha | 2026-11-06 | alpha | same |
| `opentelemetry-javaagent`, `opentelemetry-instrumentation-bom` | 2.34.0 | 2026-11-19 | Stable agent | same |
| `opentelemetry-logback-appender-1.0`, `-log4j-appender-2.17`, `-micrometer-1.5` | 2.34.0-alpha | 2026-11-19 | alpha artifacts | same |
| `io.opentelemetry.semconv:opentelemetry-semconv` | 1.45.0 | 2026-11-02 | Stable constants | same |
| `opentelemetry-kotlin` (KMP) | 0.11.0 | 2026-11-27 | pre-1.0 | [releases](https://github.com/open-telemetry/opentelemetry-kotlin/releases) |

The Java status page lists Traces, Metrics and Logs each as "Stable" ([opentelemetry.io Java](https://opentelemetry.io/docs/languages/java/)). The Kotlin docs page lists all three as "Development" ([Kotlin docs](https://opentelemetry.io/docs/languages/kotlin/)); that page is about the KMP project, not the extension in the Java repo.
1.67.0 stabilized `ServiceInstanceIdResourceProvider` and made it generate `service.instance.id` by default, and deprecated `TextMapGetter.keys()`; 1.65.0 deleted `opentelemetry-exporter-zipkin` ([CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/CHANGELOG.md)). Last published: Jaeger exporter 1.34.1 (2024-01), `opentelemetry-extension-annotations` 1.18.0 (2022-09), old `io.opentelemetry:opentelemetry-semconv` 1.30.1-alpha (2023-09) (Maven metadata queried 2026-12-04).

### 2. Agent vs autoconfigure vs manual SDK; startup cost

Choice by use case:

| Use case | Choice | Why |
|---|---|---|
| CLI, batch job, build step | autoconfigure SDK in code (`AutoConfiguredOpenTelemetrySdk`) | the agent costs seconds (below); env config still works |
| Long-running service you do not control the code of | javaagent | zero-code instrumentation pays off over long uptime |
| Library | API only | the application owns the SDK ([Java instrumentation docs](https://opentelemetry.io/docs/languages/java/instrumentation/)) |
| Need exact control, no env surprises | manual `OpenTelemetrySdk.builder()` | env is ignored (section 4) |

Startup experiment: wall time of a JVM hello-world, `eclipse-temurin:21`, collector on localhost, `scratch/lang-jvm/bench-all.sh`, results `bench.out`. The host was heavily loaded (load average 54 to 70 on 12 cores), so read the ratios, not the absolutes:

```
1 plain hello (no otel)                    mean 54 ms   min 48 ms
2 api-only noop (GlobalOpenTelemetry)      mean 379 ms  min 317 ms   (first run, same load caveat)
3 SDK autoconfigure, 1 span, System.exit   mean 624 ms  min 568 ms   (second run; first run mean 1001)
4 same, OTEL_SDK_DISABLED=true             mean 504 ms  min 383 ms
5 javaagent 2.34.0, 1 span                 mean 4195 ms min 3420 ms  (first run mean 8011, min 4819)
6 agent, OTEL_JAVAAGENT_ENABLED=false      mean 481 ms  min 333 ms
7 agent, OTEL_SDK_DISABLED=true            mean 4985 ms min 3206 ms
```

Conclusions: the agent costs roughly 3 seconds here and `OTEL_SDK_DISABLED=true` does not remove that cost (row 7); only `OTEL_JAVAAGENT_ENABLED=false` (row 6) or not attaching it does. The SDK costs roughly half a second over plain. Disabling the SDK (row 4) saves about 15 to 30 percent, not all of it, because class loading of the API/SDK still happens. For a tool invoked hundreds of times in a pipeline, that half second matters; measure on the target runner. Cause analysis (class loading, CDS, JIT) is UNVERIFIED; `-XX:TieredStopAtLevel=1` did not help the agent.

### 3. Exit and flush (experiment)

`scratch/lang-jvm/src/Emit.java`, driver `flush.sh`, results `flush.out`. Setup: JDK 21 container, OTLP/HTTP to a local collector with a file exporter. "default" is the SDK default (`OTEL_BSP_SCHEDULE_DELAY=5000`, queue 2048, batch 512, per [BatchSpanProcessor builder source](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/sdk/trace/src/main/java/io/opentelemetry/sdk/trace/export/BatchSpanProcessorBuilder.java) and [config docs](https://opentelemetry.io/docs/languages/java/configuration/)); "tuned" is `OTEL_BSP_SCHEDULE_DELAY=100 OTEL_BSP_MAX_QUEUE_SIZE=8192`.

| Exit mode | n=50 default | n=50 tuned | n=3000 default | n=3000 tuned |
|---|---|---|---|---|
| `main` returns (autoconfigure shutdown hook) | 50 | 50 | 2560 | 3000 |
| `System.exit(0)` | 50 | 50 | 2560 | 3000 |
| `sdk.close()` then `halt` | 50 | 50 | 2560 | 3000 |
| `forceFlush().join(10s)` then `halt` | 50 | 50 | 2560 | 3000 |
| `Runtime.halt(0)` | 0 | 0 | 0 | not run |
| `disableShutdownHook()`, `main` returns | 0 | 0 | not run | not run |

The 440 missing spans at n=3000 default are reported by the SDK itself: `WARNING: BatchSpanProcessor dropped 440 span(s) since the last export because the queue is full (maxQueueSize=2048)`.

Shutdown hook facts: autoconfigure registers one by default (`registerShutdownHook = true`, `disableShutdownHook()` opts out) and the hook calls `sdk.close()` ([source v1.68.0](https://github.com/open-telemetry/opentelemetry-java/blob/v1.68.0/sdk-extensions/autoconfigure/src/main/java/io/opentelemetry/sdk/autoconfigure/AutoConfiguredOpenTelemetrySdkBuilder.java)); `OpenTelemetrySdk.close()` is `shutdown().join(10, TimeUnit.SECONDS)` ([source](https://github.com/open-telemetry/opentelemetry-java/blob/v1.68.0/sdk/all/src/main/java/io/opentelemetry/sdk/OpenTelemetrySdk.java)). The docs warn logging may be suppressed inside shutdown hooks and suggest `System.out` ([config docs](https://opentelemetry.io/docs/languages/java/configuration/)); the SDK itself prints `Flush failed during shutdown` to `System.out`.

Hook ordering experiment (`HookSpan.java`, `hook.out`, 8 runs each): a span created inside an app-registered hook while the SDK hook is registered: 8 of 8 runs lost it (`spans=1`, only the main span). With `disableShutdownHook()` and ONE app hook that creates the span then calls `sdk.close()`: 8 of 8 delivered both (`spans=2`). JVM shutdown hooks start concurrently in unspecified order, so only a single hook can order "end spans, then close".

Offline collector: pointing at a TCP black hole (accepts, never answers) made exit slow, ordering observed `OTEL_EXPORTER_OTLP_TIMEOUT=2` 4.6 s wall, `=2000` 8.7 s, default 27.3 s, against 2.9 s for a no-export run (under the load caveat; the absolute numbers are noisy and the 27 s exceeds a 10 s close cap, cause UNVERIFIED). Set a short exporter timeout in a CLI.

Recommended CLI exit: wrap `main` in `try { ... } finally { sdk.close(); }` or call `sdk.getSdkTracerProvider().forceFlush().join(2, SECONDS)` before `System.exit`; never `halt`.

### 4. Env-var behaviour (experiment, SDK 1.68.0)

Scratch: `Prec.java`, `Emit.java`; counts via `count.py` over the collector file.

| Probe | Observed |
|---|---|
| `OTEL_SDK_DISABLED=true` / `TRUE` | 0 spans exported |
| `OTEL_SDK_DISABLED=1` / `yes` | 5 of 5 spans exported (not disabled) |
| agent + `OTEL_SDK_DISABLED=true` | 0 spans |
| SDK, endpoint = collector gRPC port, no protocol var | 5 of 5 arrived, so default is `grpc` |
| SDK, endpoint = collector HTTP port, no protocol var | 0 arrived |
| agent, endpoint = HTTP port, no protocol var | 1 of 1 arrived (agent default `http/protobuf`); same agent against the gRPC port: 0 |
| `OTEL_EXPORTER_OTLP_TIMEOUT` | milliseconds (a seconds reading of `2000` would hang about 33 minutes; the probe took 8.7 s). The docs say "in milliseconds, default 10000" ([config docs](https://opentelemetry.io/docs/languages/java/configuration/)) |
| `OTEL_SERVICE_NAME=env` + `addPropertiesSupplier(otel.service.name=code)` | service `env` (env beats supplier) |
| same + `addPropertiesCustomizer(... otel.service.name=code)` | service `code` (customizer beats env) |
| same + `addResourceCustomizer(merge service.name=code)` | service `code`; SDK logs `WARNING: Removing entity association [service]` |
| `OTEL_SERVICE_NAME=env` + `-Dotel.service.name=sysprop` | `sysprop` |
| `OTEL_SERVICE_NAME` + `OTEL_RESOURCE_ATTRIBUTES=service.name=x` | `OTEL_SERVICE_NAME` wins |
| `OTEL_TRACES_EXPORTER=none` | every `getTraceId()` is `00000000000000000000000000000000` |

The agent order is system property, then env, then config file, then supplier ([agent configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)). A manually built `OpenTelemetrySdk.builder()` reads no env at all (it never goes through `ConfigProperties`; source above). Correct statement: env beats code only for the lowest-priority `addPropertiesSupplier`; the two customizer hooks run after and win.

Declarative config: `otel.config.file` / `OTEL_CONFIG_FILE` is the property the 1.68.0 builder reads (source `config.getString("otel.config.file")`), requires `opentelemetry-sdk-extension-declarative-config`, and without it throws `Cannot autoconfigure from config file without opentelemetry-sdk-extension-declarative-config on the classpath`. Probe: `OTEL_CONFIG_FILE=/w/otel-config.yaml` with `${CFG_SVC:-default}` substitution exported service `cfg-subst` (the `OTEL_SERVICE_NAME` env was ignored); `OTEL_EXPERIMENTAL_CONFIG_FILE` exported nothing. The configuration docs still document `otel.experimental.config.file` and call the feature "under development" ([config docs](https://opentelemetry.io/docs/languages/java/configuration/)); the code and the probe disagree with that page. The SDK warned `file_format '1.0' does not exactly match expected version '1.2'`; use `file_format: "1.2"`.

### 5. TRACEPARENT carrier (experiment)

Java has no automatic read: the carrier is `EnvironmentGetter`/`EnvironmentSetter` in `opentelemetry-api-incubator:1.68.0-alpha` ([EnvironmentGetter](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/api/incubator/src/main/java/io/opentelemetry/api/incubator/propagation/EnvironmentGetter.java), [EnvironmentSetter](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/api/incubator/src/main/java/io/opentelemetry/api/incubator/propagation/EnvironmentSetter.java)); keys normalise to upper case, `keys()` logs a one-time warning. Decisions come from [telemetry-correlation/env-carrier.md](../telemetry-correlation/env-carrier.md) (TEL-CORR-01, -03, -04).

Correct (extract once at startup from a snapshot, inject into a per-child copy), file `src/Carrier.java`:

```java
TextMapPropagator prop = sdk.getPropagators().getTextMapPropagator();
Context parent = prop.extract(Context.root(), System.getenv(), EnvironmentGetter.getInstance());
Span s = tracer.spanBuilder("step").setParent(parent).startSpan();
try (Scope sc = s.makeCurrent()) {
  ProcessBuilder pb = new ProcessBuilder(cmd);
  prop.inject(Context.current(), pb.environment(), EnvironmentSetter.getInstance()); // copy owned by this builder
  pb.inheritIO().start().waitFor();
} finally { s.end(); }
```

Incorrect: `child` that never calls `extract`, or reflection/`System.setProperty` hacks to edit the live env (Java cannot mutate `System.getenv()`; `ProcessBuilder.environment()` is the supported copy).

Probe results (`carrier.out`, collector counts):

| Case | Result |
|---|---|
| A parent starts a span, injects, child extracts | child trace id equals parent's (`6cf8aea0...`), child `parent_valid=true`; 2 spans, 1 trace |
| B child never extracts | different trace ids; 2 spans, 2 traces |
| C outer `TRACEPARENT=...-01` then parent then child | both inherit `0af76519...`; 1 trace |
| D outer `TRACEPARENT=...-00` | 0 spans exported (default `parentbased_always_on` honours the unsampled flag) |
| E lowercase `traceparent` env on Linux | ignored; new trace |
| F `TRACEPARENT=garbage` | ignored; new trace, no crash |
| javaagent + `TRACEPARENT` env, hand-made root span | trace id `fcff30b5...`, not the env value: the agent does not read it (`agent-tp.out`) |

### 6. Library vs application; wiring

- Library: depend only on `io.opentelemetry:opentelemetry-api`, take an `OpenTelemetry` parameter, default to `GlobalOpenTelemetry.get()` ([instrumentation docs](https://opentelemetry.io/docs/languages/java/instrumentation/): "libraries should allow users to customize the `OpenTelemetry` instance"). Never put SDK, exporter or autoconfigure artifacts on a library's `api`/`compile` scope.
- Application: `opentelemetry-sdk`, `-sdk-extension-autoconfigure`, `-exporter-otlp`; call `initialize()` once in `main`.
- Gradle Kotlin DSL:

```kotlin
dependencies {
  implementation(platform("io.opentelemetry:opentelemetry-bom:1.68.0"))
  implementation("io.opentelemetry:opentelemetry-api")
  implementation("io.opentelemetry:opentelemetry-sdk")
  implementation("io.opentelemetry:opentelemetry-sdk-extension-autoconfigure")
  implementation("io.opentelemetry:opentelemetry-exporter-otlp")
  implementation("io.opentelemetry:opentelemetry-api-incubator:1.68.0-alpha") // env carrier; alpha is not in the BOM
}
```

The BOM does not manage `-alpha` artifacts (the scratch pom pins them with explicit versions, resolved successfully); an `opentelemetry-bom-alpha` / `opentelemetry-instrumentation-bom-alpha` exists for the instrumentation alphas (pom in `~/.cache/research-lang/telemetry-tools/lang-jvm/mvnproj/pom.xml` imports both). Gradle plugin wiring is not covered here.

### 7. Threads, virtual threads, executors (experiment, JDK 21.0.13)

`Ctx.java`, `ctx.out`. A span is current in `main`; each probe starts a span on another thread and compares trace ids:

```
platform thread, raw                  same_trace_as_parent=false
virtual thread, raw                   false
virtual thread, Context.wrap          true
virtual exec, Context.taskWrapping    true
virtual exec, raw                     false
pool (fixed 1), raw                   false
```

Virtual threads do not change the rule: Context rides a thread-local, so any hand-off needs `Context.current().wrap(runnable)` or `Context.taskWrapping(executor)`. Correct: `Context.taskWrapping(Executors.newVirtualThreadPerTaskExecutor())`. Incorrect: `executor.submit(() -> tracer...)` with the span expected to follow. (The scratch run first used `OTEL_TRACES_EXPORTER=none`, where all ids are zero and every row read `true`: a false positive; see section 4.)

### 8. Kotlin

Probe `src/KCtx.kt`, output `kctx.out` (Kotlin 2.5.0 compiler, kotlinx-coroutines 1.10.2):

```
runBlocking body (same thread)                  same_trace=true   thread=main
launch(Dispatchers.Default), raw                false             DefaultDispatcher-worker-1
launch(Default + Context.current().asContextElement())  true
withContext(Dispatchers.IO), raw                false
withContext(IO + asContextElement()) { suspend fn after delay }   true
```

Correct: `launch(Dispatchers.Default + Context.current().asContextElement()) { ... }` ([extension README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/extensions/kotlin/README.md), which shows exactly this and lists no caveats). Incorrect: `launch(Dispatchers.Default) { ... }` or leaving a `Scope` from `makeCurrent()` open across a suspension point on a multi-threaded dispatcher.

Version trap (observed): with kotlinc 2.2.20, compiling against `opentelemetry-extension-kotlin-1.68.0.jar` failed: `module was compiled with an incompatible version of Kotlin. The binary version of its metadata is 2.4.0, expected version is 2.2.0` and then `unresolved reference 'asContextElement'`. The module's pom depends on `kotlin-stdlib:2.4.21`. Kotlin 2.5.0 (Maven Central `lastUpdated` 2026-12-02) compiled it.

Kotlin Multiplatform: `opentelemetry-kotlin` 0.11.0 (2026-11-27). Its README gives JVM and Android (API 21+) as Tier 1 "heavily tested and supported for production use" and iOS, tvOS, JS, Linux as Tier 2, "limited real-world testing" and not for production ([README](https://github.com/open-telemetry/opentelemetry-kotlin)); the Kotlin docs page marks all signals "Development" ([docs](https://opentelemetry.io/docs/languages/kotlin/)); releases 0.3 to 0.11 over eight months each carried breaking changes, 0.11.0 removed `ContextFactory`, changed `Baggage.set()` to `put()`, and dropped the `core` module ([releases](https://github.com/open-telemetry/opentelemetry-kotlin/releases)). Plain answer: production use is defensible only on JVM/Android Tier 1 with an exact pinned version and an upgrade budget per release; for a JVM-only Kotlin tool or service use the Java SDK, which is Stable. A JVM CLI written in Kotlin gains nothing from KMP. I could not verify its default OTLP exporter behaviour on exit (UNVERIFIED).

### 9. Log bridge, Micrometer, declarative config

- Logs: `opentelemetry-logback-appender-1.0:2.34.0-alpha` (also `-log4j-appender-2.17`). Call `OpenTelemetryAppender.install(sdk)` after SDK setup; logs emitted earlier are cached and replayed (`numLogsCapturedBeforeOtelInstall`, default 1000), and `thread.id` is not captured for replayed ones ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java-instrumentation/v2.34.0/instrumentation/logback/logback-appender-1.0/library/README.md)). Read from docs only, not run. For a CLI keep stdout for data and logs to stderr per the per-language observability sets; the appender is an additional route, not a replacement for a stderr appender.
- Metrics: `opentelemetry-micrometer-1.5` bridges Micrometer into the OTel Metrics SDK, one way (reads through Micrometer are unsupported); the `<name>.max` gauge is deprecated for removal in 3.0 ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java-instrumentation/v2.34.0/instrumentation/micrometer/micrometer-1.5/library/README.md)). Use it for services that already use Micrometer; a CLI uses the OTel meter directly.
- Declarative config: alpha artifact, `file_format` expected `1.2` at 1.68.0, `OTEL_CONFIG_FILE` is the sole source when set (other env ignored except `${VAR}` substitution). 1.66.0 renamed generated POJO setters (`with<Prop>` to `set<Prop>`), so code against the model classes breaks across minors ([CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/CHANGELOG.md)).

## Normative guidance candidates

1. **A JVM CLI or batch job uses the SDK in code, not the javaagent.** Rationale: agent costs about 3 s per start versus about 0.5 s (section 2). Verify: `git ls-files -z | xargs -0 -r grep -n -E -e '-javaagent:.*opentelemetry-javaagent' -e 'JAVA_TOOL_OPTIONS.*javaagent'` hits only in service run scripts, never in a CLI's launcher or `bin/` wrapper.
2. **Never end a process that emitted telemetry with `Runtime.halt()`; end with `sdk.close()` in `finally`, or `forceFlush().join(n, SECONDS)` before `System.exit`.** Rationale: halt delivered 0 of 50 spans. Verify: `git ls-files -z '*.java' '*.kt' | xargs -0 -r grep -n -E 'Runtime\.getRuntime\(\)\.halt|\.halt\('` has no hit outside tests.
3. **Never call `disableShutdownHook()` without an explicit `close()` on every exit path.** Rationale: 0 of 50 delivered. Verify: `git ls-files -z '*.java' '*.kt' | xargs -0 -r grep -n 'disableShutdownHook'` each hit has a `.close()` or `forceFlush` in a `finally` of the same method.
4. **Register at most one shutdown hook that touches spans; it ends spans then closes the SDK.** Rationale: concurrent hooks lost the span 8 of 8. Verify: `git ls-files -z '*.java' '*.kt' | xargs -0 -r grep -n 'addShutdownHook'` lists one hook per process, and it contains `close()`.
5. **Set a short exporter timeout in a CLI (`OTEL_EXPORTER_OTLP_TIMEOUT` in milliseconds, for example `2000`) and raise `OTEL_BSP_MAX_QUEUE_SIZE` above the burst size.** Rationale: default queue 2048 dropped 440 of 3000; an unreachable collector held exit for seconds. Verify: run the CLI with a black-hole endpoint; wall time below the budget; `grep -n 'OTEL_BSP_MAX_QUEUE_SIZE\|otel.bsp.max.queue.size'` hit in the launcher for any tool that emits more than 2000 spans.
6. **Write `OTEL_EXPORTER_OTLP_PROTOCOL` explicitly in every launcher; do not rely on the Java default.** Rationale: SDK default is `grpc`, agent default is `http/protobuf`; the wrong port silently received nothing. Verify: `git ls-files -z | xargs -0 -r grep -n 'OTEL_EXPORTER_OTLP_ENDPOINT'` each file also names `OTEL_EXPORTER_OTLP_PROTOCOL`.
7. **Disable with `OTEL_SDK_DISABLED=true` exactly; never `1` or `yes`.** Rationale: only `true`/`TRUE` disabled the SDK. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'OTEL_SDK_DISABLED[=: ]+("?)(1|yes|on)'` is empty.
8. **Do not use `OTEL_TRACES_EXPORTER=none` in a tool that propagates context.** Rationale: all-zero trace ids reach the child. Verify: the continuity test (TEL-CORR-12) asserts a nonzero child trace id with the exporter off; or `grep -n 'OTEL_TRACES_EXPORTER=none'` hits only in tools that spawn nothing.
9. **Extract `TRACEPARENT` once at startup via `EnvironmentGetter` and the configured propagator; inject only into `ProcessBuilder.environment()`.** Rationale: no SDK or agent does it; trace ids joined only with the call (cases A/B). Verify: `git ls-files -z '*.java' '*.kt' | xargs -0 -r grep -n 'EnvironmentGetter'` appears only in the startup path; `grep -n 'EnvironmentSetter'` only next to `.environment()`.
10. **Pin the incubator carrier artifact exactly, with a comment saying why.** Rationale: `-alpha` artifacts are outside the BOM and may change. Verify: `git ls-files -z 'pom.xml' 'build.gradle*' '*.kts' | xargs -0 -r grep -n 'opentelemetry-api-incubator'` shows a literal version and a comment on the same or previous line.
11. **A library depends on `opentelemetry-api` only.** Rationale: the application owns the SDK. Verify: in each library module `./gradlew :lib:dependencies --configuration runtimeClasspath | grep -E 'opentelemetry-(sdk|exporter)'` is empty; or `grep -n -E 'opentelemetry-(sdk|exporter)' <lib build file>` is empty.
12. **Hand work to another thread, executor or virtual thread through `Context.current().wrap(...)` or `Context.taskWrapping(executor)`.** Rationale: all six raw hand-offs lost the trace. Verify: `git ls-files -z '*.java' | xargs -0 -r grep -n -E 'newVirtualThreadPerTaskExecutor|Thread\.ofVirtual|newFixedThreadPool|CompletableFuture\.(supply|run)Async'` each hit is inside `Context.taskWrapping(`/`.wrap(` or has an inline justification.
13. **In Kotlin, pass `Context.current().asContextElement()` to every `launch`/`async`/`withContext` that switches dispatcher; never hold a `Scope` across a suspension point on a multithreaded dispatcher.** Rationale: raw `launch(Dispatchers.Default)` produced a new trace. Verify: `git ls-files -z '*.kt' | xargs -0 -r grep -n -E 'launch\(Dispatchers|withContext\(Dispatchers|async\(Dispatchers'` each hit has `asContextElement()` on the same call.
14. **Use Kotlin 2.4 or newer when depending on `opentelemetry-extension-kotlin` 1.68.0.** Rationale: metadata 2.4.0 breaks kotlinc 2.2.20. Verify: `git ls-files -z 'build.gradle.kts' 'libs.versions.toml' | xargs -0 -r grep -n -E 'kotlin.*2\.[0-3]\.'` has no hit in a module that uses the extension.
15. **Do not adopt `opentelemetry-kotlin` (KMP) 0.x for production outside JVM/Android Tier 1, and pin it exactly with an upgrade budget.** Rationale: breaking changes each release, Tier 2 targets "limited real-world testing". Verify: `git ls-files -z '*.kts' '*.toml' | xargs -0 -r grep -n 'io.opentelemetry.kotlin'` hits carry an exact version and a comment.
16. **Name the declarative-config variable `OTEL_CONFIG_FILE`, add `opentelemetry-sdk-extension-declarative-config` at the same alpha version, and set `file_format` to the version the SDK expects.** Rationale: `OTEL_EXPERIMENTAL_CONFIG_FILE` did nothing in 1.68.0; missing artifact throws. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'experimental\.config\.file|OTEL_EXPERIMENTAL_CONFIG_FILE'` is empty.
17. **Do not reference removed or frozen artifacts.** Rationale: Jaeger exporter 1.34.1 (2024), extension-annotations 1.18.0 (2022), old semconv 1.30.1-alpha (2023), zipkin removed in 1.65.0. Verify: `git ls-files -z 'pom.xml' 'build.gradle*' '*.kts' '*.toml' | xargs -0 -r grep -n -E 'opentelemetry-exporter-(jaeger|zipkin)|opentelemetry-extension-annotations|io\.opentelemetry:opentelemetry-semconv'` is empty.

## AI-agent angle

| Mistake an LLM makes | Why it is wrong | Mechanical check |
|---|---|---|
| `io.opentelemetry:opentelemetry-semconv` and `ResourceAttributes.SERVICE_NAME` | old artifact last 1.30.1-alpha (2023); current is `io.opentelemetry.semconv:opentelemetry-semconv:1.45.0` with `ServiceAttributes` (class present in jar) | rule 17 grep, plus `grep -n 'ResourceAttributes'` |
| `opentelemetry-exporter-jaeger` / `-zipkin`, `OTEL_TRACES_EXPORTER=jaeger` | exporters removed or frozen | rule 17 grep |
| `@WithSpan` from `io.opentelemetry.extension.annotations` | artifact frozen at 1.18.0; use `io.opentelemetry.instrumentation.annotations.WithSpan` (2.34.0) | `grep -n 'extension\.annotations'` |
| `buildAndRegisterGlobal()` or `GlobalOpenTelemetry.set` plus manual SDK in a CLI | autoconfigure `initialize()` sets the global and registers the hook | review heuristic: one init call in `main` |
| `System.exit` or `Runtime.halt` with no flush plan | halt loses everything | rule 2 grep |
| "Env always overrides code" or the opposite | depends on hook: supplier lowest, customizers highest | probe in section 4 |
| `OTEL_EXPORTER_OTLP_TIMEOUT=10` meaning seconds | milliseconds in Java | `grep -n 'OTLP_.*TIMEOUT'` values below 100 are suspect |
| `OTEL_SDK_DISABLED=1` | ignored | rule 7 grep |
| `otel.experimental.config.file` per docs | not read in 1.68.0 | rule 16 grep |
| Adding the javaagent to a CLI "for free instrumentation" | about 3 s start | rule 1 grep |
| Expecting the agent or SDK to join `TRACEPARENT` | neither reads env | rule 9, continuity test |
| `Executors.newVirtualThreadPerTaskExecutor()` assumed to carry context | it does not | rule 12 grep |
| Kotlin `launch(Dispatchers.Default)` assumed to carry the span | it does not | rule 13 grep |
| Kotlin 2.2 with extension-kotlin 1.68.0 | metadata 2.4.0 | rule 14 grep |
| Recommending KMP `opentelemetry-kotlin` as "the Kotlin SDK" for JVM | pre-1.0, breaking changes | rule 15 grep |

## Contested / evolving

- Declarative configuration: docs say `otel.experimental.config.file`, code at 1.68.0 reads `otel.config.file`; the artifact is alpha and the schema moves each minor (file_format 1.2 at 1.68.0). Trend: the docs page will catch up; pin and re-probe on each bump (as of 2026-12-04).
- Env carrier in Java is an incubator `-alpha` API; the spec is Stable since 1.63 per the correlation dive, SDK promotion is pending (tracker issue 4771 open as of 2026-12-04, per [env-carrier dive](../telemetry-correlation/env-carrier.md)). Expect the package or class names to move.
- `SimpleSpanProcessor` for CLIs: avoids the batch queue but blocks each span on a network round trip; not tested here. UNVERIFIED which wins for 50 spans against a remote collector.
- Agent versus SDK for a long-lived service: no disagreement found; the agent startup cost matters only for short processes.
- KMP `opentelemetry-kotlin`: moving fast (nine releases in about eight months, 0.3.0 on 21 Apr through 0.11.0 on 27 Nov); watch for a 1.0 and for OTLP exporter stability.

## Sources

| URL | What it is | Date/era | Why |
|---|---|---|---|
| https://opentelemetry.io/docs/languages/java/ | Java status page | read 2026-12-04 | per-signal Stable |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/CHANGELOG.md | SDK changelog (primary) | 1.65.0 to 1.68.0, 2026-08 to 2026-11 | versions, removals, declarative config churn |
| https://opentelemetry.io/docs/languages/java/configuration/ | SDK configuration docs | 1.68.0 era | defaults, hook, config file (partly stale) |
| https://opentelemetry.io/docs/zero-code/java/agent/configuration/ | Agent configuration docs | 2.34.0 era | precedence order |
| https://github.com/open-telemetry/opentelemetry-java/blob/v1.68.0/sdk-extensions/autoconfigure/src/main/java/io/opentelemetry/sdk/autoconfigure/AutoConfiguredOpenTelemetrySdkBuilder.java | autoconfigure source (primary) | v1.68.0 | shutdown hook, `otel.config.file` |
| https://github.com/open-telemetry/opentelemetry-java/blob/v1.68.0/sdk/all/src/main/java/io/opentelemetry/sdk/OpenTelemetrySdk.java | SDK source (primary) | v1.68.0 | `close()` is 10 s join |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/sdk/trace/src/main/java/io/opentelemetry/sdk/trace/export/BatchSpanProcessorBuilder.java | BSP defaults (primary) | v1.68.0 | 2048 / 512 / 5000 ms |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/api/incubator/src/main/java/io/opentelemetry/api/incubator/propagation/EnvironmentGetter.java | env carrier getter (primary) | v1.68.0-alpha | normalisation, `keys()` warning |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/api/incubator/src/main/java/io/opentelemetry/api/incubator/propagation/EnvironmentSetter.java | env carrier setter (primary) | v1.68.0-alpha | inject into a map |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/extensions/kotlin/README.md | Kotlin extension README (primary) | v1.68.0 | `asContextElement` |
| https://github.com/open-telemetry/opentelemetry-kotlin | KMP project README (primary) | 2026-12 | Tier 1/Tier 2 |
| https://github.com/open-telemetry/opentelemetry-kotlin/releases | KMP releases (primary) | 0.3 to 0.11, 2026-04 to 2026-11 | breaking-change history |
| https://opentelemetry.io/docs/languages/kotlin/ | Kotlin status page | 2026-12 | Development status |
| https://opentelemetry.io/docs/languages/java/instrumentation/ | Library vs application guidance | 2026 | API-only rule, shims |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java-instrumentation/v2.34.0/instrumentation/logback/logback-appender-1.0/library/README.md | Logback appender README (primary) | 2.34.0 | install and replay cache |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-java-instrumentation/v2.34.0/instrumentation/micrometer/micrometer-1.5/library/README.md | Micrometer bridge README (primary) | 2.34.0 | one-way bridge |
| https://repo1.maven.org/maven2/io/opentelemetry/opentelemetry-sdk/maven-metadata.xml (and sibling artifacts, scratch `versions.txt`) | Maven Central metadata (primary) | 2026-12-04 | exact versions and dates |
| https://github.com/JetBrains/kotlin/releases/download/v2.5.0/kotlin-compiler-2.5.0.zip | Kotlin compiler used | 2.5.0, 2026-12 | probe toolchain |

Related local dives: [telemetry-correlation/env-carrier.md](../telemetry-correlation/env-carrier.md), [telemetry-runtime/env-config-contract.md](../telemetry-runtime/env-config-contract.md), [telemetry-runtime/delivery-and-loss.md](../telemetry-runtime/delivery-and-loss.md).

Scratch (all under `scratch/lang-jvm/`): `src/*.java`, `src/KCtx.kt`, `flush.sh`, `flush.out`, `carrier.out`, `ctx.out`, `kctx.out`, `hook.out`, `bench-all.sh`, `bench.out`, `agent.out`, `agent-tp.out`, `collector.yaml`, `jv.sh`, `setup.sh`, `count.py`. Jars, classes and the Kotlin compiler live in `~/.cache/research-lang/telemetry-tools/lang-jvm/`.

## UNVERIFIED

- Cause of the large startup and black-hole-exit numbers (host load 54 to 70 on 12 cores); absolute times are not reliable.
- With the javaagent attached, an app's own `AutoConfiguredOpenTelemetrySdk` exporting on `System.exit` delivered 0 spans (`agent.out`, `agent-exit`); cause not investigated. Do not mix agent and in-code SDK.
- logback/log4j appenders, Micrometer, Gradle plugin wiring, `SimpleSpanProcessor` behaviour: read from docs or not run.
- KMP exporter behaviour on exit; Windows case-insensitivity of the env carrier on JVM.

## Spot-check (independent, 2026-12-04)

| claim | verdict | source URL | correction |
|---|---|---|---|
| SDK 1.68.0 released 2026-11-06; agent 2.34.0 released 2026-11-19 | confirmed | https://repo1.maven.org/maven2/io/opentelemetry/opentelemetry-sdk/maven-metadata.xml , https://repo1.maven.org/maven2/io/opentelemetry/javaagent/opentelemetry-javaagent/maven-metadata.xml | none |
| BSP defaults: delay 5000 ms, queue 2048, batch 512 | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/sdk/trace/src/main/java/io/opentelemetry/sdk/trace/export/BatchSpanProcessorBuilder.java | none (builder exporter timeout is 30 s, not stated in dive) |
| Java SDK default OTLP protocol `grpc`; agent 2.x `http/protobuf` | confirmed | https://opentelemetry.io/docs/languages/java/configuration/ , https://opentelemetry.io/docs/zero-code/java/agent/configuration/ | none |
| `OTEL_EXPORTER_OTLP_TIMEOUT` is milliseconds, default 10000 | confirmed | https://opentelemetry.io/docs/languages/java/configuration/ | none |
| `OTEL_SDK_DISABLED` honours only `true`/`TRUE`; `1`/`yes` still export | unverifiable | https://opentelemetry.io/docs/languages/java/configuration/ | docs only say "If `true`"; the `1`/`yes` behaviour rests on the dive's own probe; agent page does not mention the variable |
| Autoconfigure hook is on by default, calls `sdk.close()`; `close()` = `shutdown().join(10, SECONDS)` | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/sdk-extensions/autoconfigure/src/main/java/io/opentelemetry/sdk/autoconfigure/AutoConfiguredOpenTelemetrySdkBuilder.java , https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/sdk/all/src/main/java/io/opentelemetry/sdk/OpenTelemetrySdk.java | none (note `close()` discards the result, so a timeout is silent) |
| Code reads `otel.config.file`; docs say `otel.experimental.config.file` | confirmed | same autoconfigure source; https://opentelemetry.io/docs/languages/java/configuration/ | none |
| `EnvironmentGetter`/`EnvironmentSetter` in `opentelemetry-api-incubator`, package `io.opentelemetry.api.incubator.propagation`; upper-case keys; one-time `keys()` warning | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/v1.68.0/api/incubator/src/main/java/io/opentelemetry/api/incubator/propagation/EnvironmentGetter.java | none (Setter file not re-read) |
| Changelog: zipkin removed 1.65.0; `ServiceInstanceIdResourceProvider` stable + default and `TextMapGetter.keys()` deprecated 1.67.0; setter rename `with`->`set` 1.66.0 | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-java/main/CHANGELOG.md | none (only first 100k chars read) |
| KMP README: JVM and Android Tier 1 "heavily tested and supported for production use"; iOS/JS/Linux Tier 2, not for production | confirmed | https://github.com/open-telemetry/opentelemetry-kotlin | Tier 2 note text is "Compiles"; "limited real-world testing" is the tier definition; README lists iOS, JS, Linux (dive also says tvOS, not seen) |
| Agent precedence: system property > env > config file > supplier | confirmed | https://opentelemetry.io/docs/zero-code/java/agent/configuration/ | none |

Not re-checked: all measured numbers (startup, flush counts), Kotlin metadata 2.4.0 trap, KMP 0.11.0 release contents.
