---
title: "Long-running service and library telemetry: what differs from the CLI/CI rules"
topic: telemetry-use-cases
agent: deep-dive researcher (service-and-library)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 30
scope: >
  Covers what changes for a long-running service (resource identity, head vs tail sampling,
  sampler status, shutdown, pipeline self-health, Prometheus bridge, temporality, RED/USE
  names and stability, exemplars) and for a library (API-only, scope, schema URL, no-op cost,
  semconv opt-in migration, documentation duty), plus a zero-code decision row.
  Does not re-derive the CLI/CI decisions (wave-1 correlation, runtime, schema files) and
  does not cover per-language SDK setup, crash reporting or vendor backends.
---

# Long-running service and library telemetry

Conventions: "as of 2026-12" dates every status claim. WebFetch returned page text
through a summarizing model; claims below are the fetched statements, and anything not
confirmed is marked UNVERIFIED. Collector experiments ran `otel/opentelemetry-collector-contrib:0.166.0`
and `prom/prometheus:v3.16.0` locally (ports 44600-44699, containers removed afterwards).

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Resource identity of a service](#1-resource-identity-of-a-service)
   2. [Head versus tail sampling, and where each lives](#2-head-versus-tail-sampling-and-where-each-lives)
   3. [Consistent probability sampling: status](#3-consistent-probability-sampling-status)
   4. [Graceful shutdown on SIGTERM](#4-graceful-shutdown-on-sigterm)
   5. [Health of the pipeline itself](#5-health-of-the-pipeline-itself)
   6. [Prometheus bridge, both directions](#6-prometheus-bridge-both-directions)
   7. [Delta versus cumulative by backend](#7-delta-versus-cumulative-by-backend)
   8. [RED and USE metric sets with stable names](#8-red-and-use-metric-sets-with-stable-names)
   9. [Exemplars](#9-exemplars)
   10. [Library: API only, scope, schema URL](#10-library-api-only-scope-schema-url)
   11. [Library: no-op cost, measured](#11-library-no-op-cost-measured)
   12. [Library: semconv opt-in and migrating names](#12-library-semconv-opt-in-and-migrating-names)
   13. [What a library must document](#13-what-a-library-must-document)
   14. [Zero-code instrumentation: decision row](#14-zero-code-instrumentation-decision-row)
   15. [How the CLI/CI rules carry over](#15-how-the-clici-rules-carry-over)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- A service sets `service.name`, `service.namespace` and `service.instance.id` (all Stable, and since the page marks all three Required) plus `deployment.environment.name` (Stable); `service.name` is identical across all replicas, `service.instance.id` is unique per process ([service semconv](https://opentelemetry.io/docs/specs/semconv/resource/service/)).
- Generate `service.instance.id` as a random UUID v4 at startup, or UUID v5 from a stable unique id with namespace `4d63009a-8d0f-11ee-aad7-4c796ed8e320`; never from the pod name in a Collector ([service semconv](https://opentelemetry.io/docs/specs/semconv/resource/service/)).
- `deployment.environment` is Deprecated; write `deployment.environment.name` ([registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/deployment/)). Putting the environment in `service.name` is wrong: the attribute does not enter the uniqueness triplet ([deployment-environment](https://opentelemetry.io/docs/specs/semconv/resource/deployment-environment/)).
- Head sampling lives in the SDK and is cheap; tail sampling lives only in the Collector (`tail_sampling`, Beta, traces only, "statefulness" warning) and needs all spans of a trace on one instance ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/processor/tailsamplingprocessor/README.md)).
- Measured: two tail-sampling Collectors fed by round-robin gRPC kept 40 error traces and 0 of them were complete; with the `loadbalancing` exporter (`routing_key: traceID`) 40 of 40 were complete (this run, `scratch/service-and-library/tail/`).
- Tail-sampling defaults to remember: `decision_wait` 30 s, `num_traces` 50000, `block_on_overflow` false (oldest trace evicted), decision caches 0 (inactive) ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/processor/tailsamplingprocessor/README.md)).
- Consistent probability sampling (`th`/`rv` in tracestate) is still Status: Development in the spec; `TraceIdRatioBased` is "Deprecated" yet "Stable", frozen until at least 2027-01-01, and its algorithm differs across SDKs ([tracestate sampling](https://opentelemetry.io/docs/specs/otel/trace/tracestate-probability-sampling/), [trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/)). Composite and `ProbabilitySampler` are Development.
- Never mix `TraceIdRatioBased` with the composite/consistent samplers in one system: the spec says mixing "can lead to incomplete traces" ([tracestate sampling](https://opentelemetry.io/docs/specs/otel/trace/tracestate-probability-sampling/)).
- Shutdown: `TracerProvider.Shutdown` MUST be called once, MUST shut down processors, and SHOULD complete or abort within a timeout; Kubernetes gives 30 s by default between SIGTERM and SIGKILL ([trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/), [pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)).
- Watch the pipeline with the Collector's own `otelcol_*` metrics; observed in v0.166.0 at level `detailed`: `otelcol_receiver_refused_spans`, `otelcol_exporter_send_failed_spans`, `otelcol_exporter_queue_size`/`_capacity`, `otelcol_processor_tail_sampling_sampling_trace_dropped_too_early` (this run, `scratch/service-and-library/self/otelcol-metric-names.txt`).
- SDK self-metrics `otel.sdk.*` are all Development ([semconv otel sdk-metrics](https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/)): do not alert on them as the only signal.
- OTLP into Prometheus 3.16 needs `--web.enable-otlp-receiver`, endpoint `/api/v1/otlp/v1/metrics`; the default translation turns `http.server.request.duration` (s) into `http_server_request_duration_seconds_*` and `{job}` counters into `app_jobs_processed_total` (observed).
- A single delta metric in an OTLP batch made Prometheus reject the whole request (all series of the batch lost); `--enable-feature=otlp-deltatocumulative` fixes it at the price of in-memory state (observed; [feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/)).
- Stable names for RED: `http.server.request.duration`, `http.client.request.duration`, `db.client.operation.duration`, `rpc.server.call.duration`, `rpc.client.call.duration`; `http.server.active_requests` and the db pool metrics are Development ([HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/), [db metrics](https://opentelemetry.io/docs/specs/semconv/database/database-metrics/), [rpc metrics](https://opentelemetry.io/docs/specs/semconv/rpc/rpc-metrics/)).
- A library depends on the API only, never configures an SDK or global provider, passes its name, version and `schema_url` when obtaining a tracer/meter, and documents its options ([library guide](https://opentelemetry.io/docs/concepts/instrumentation/libraries/)).
- Migration of attribute names uses `OTEL_SEMCONV_STABILITY_OPT_IN` (`http`, `http/dup`, `database`, `database/dup`, `rpc`/`rpc/dup`), a six-month dual-emit support window and a major-version bump to remove the variable ([HTTP migration](https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/), [db](https://opentelemetry.io/docs/specs/semconv/database/)).
- Zero-code (Java agent, OBI eBPF) is enough for RED metrics and service maps of a service you cannot edit; it cannot produce custom spans or business attributes ([OBI](https://opentelemetry.io/docs/zero-code/obi/)).
- TEL-CORR-08 stands for services: a startup `TRACEPARENT` is a link on a startup span at most; request spans take context from request headers.

## Findings

### 1. Resource identity of a service

[service semconv](https://opentelemetry.io/docs/specs/semconv/resource/service/) (fetched 2026-12-04):

| attribute | stability | rule |
|---|---|---|
| `service.name` | Stable | same for all instances of a horizontally scaled service; SDK default `unknown_service:<executable>` (or `unknown_service`) when unset |
| `service.namespace` | Stable | groups related services; `service.name` unique within it; empty string = unspecified |
| `service.instance.id` | Stable | unique per instance of one `service.namespace`,`service.name` pair; random UUID v1/v4, or UUID v5 under namespace `4d63009a-8d0f-11ee-aad7-4c796ed8e320` from a stable unique id |
| `service.version` | Stable | free-form string |

Further rules from the same page: behind a pre-forking application server each worker gets its own `service.instance.id`; a Collector must not derive the id from `pod.name` because it may not know which container produced the data; a scraping receiver that knows target address and port may set it.

`deployment.environment.name` is Stable and "does not affect the uniqueness constraints" of the triplet ([deployment-environment](https://opentelemetry.io/docs/specs/semconv/resource/deployment-environment/)); the old `deployment.environment` is marked Deprecated, replaced by `.name` ([registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/deployment/)). The semconv release page lists `deployment.environment.name` as stabilized in v1.41.0 and the newest release as v1.45.0 (02 Nov 2026) ([releases](https://github.com/open-telemetry/semantic-conventions/releases)).

Contrast with the CLI: a CLI invocation has no stable instance, so wave 1 puts a random per-process `service.instance.id` or none and keys everything on run ids. A service's instance id is its identity across restarts only if you choose UUID v5; the default random id gives a new series per restart (this matters for Prometheus, section 6).

```sh
# correct: environment as its own attribute, stable name across replicas
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES=service.namespace=shop,service.version=1.4.0,deployment.environment.name=prod
# wrong: environment folded into the name, deprecated key
OTEL_SERVICE_NAME=checkout-prod
OTEL_RESOURCE_ATTRIBUTES=deployment.environment=prod
```

`service.instance.id` is not set in the example because the SDK or the platform detector generates it; never set it to a constant shared by replicas.

### 2. Head versus tail sampling, and where each lives

Head sampling decides at span creation inside the SDK (`OTEL_TRACES_SAMPLER`, default `parentbased_always_on`; ratio variants take `OTEL_TRACES_SAMPLER_ARG`, default 1.0) ([SDK env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)). It cannot see the outcome (error, latency) of the trace. Tail sampling lives only in the Collector.

`tail_sampling` processor, README fetched 2026-12-04 ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/processor/tailsamplingprocessor/README.md)):

- Stability Beta, traces only, distributions contrib and k8s; "All spans for a given trace MUST be received by the same collector instance".
- Defaults: `decision_wait` 30s; `num_traces` 50000; `block_on_overflow` false (oldest traces evicted); `decision_cache.sampled_cache_size` and `non_sampled_cache_size` 0 (inactive); `num_shards` 1 (max 256); `decision_wait_after_root_received` 0s; `sampling_strategy` `trace-complete`.
- Memory: spans are held in memory while the decision is pending; decision caches should be larger than `num_traces` so a late span still gets the earlier decision.
- Policy types include `status_code`, `latency`, `probabilistic`, `rate_limiting`, `span_count`, `ottl_condition`, `and`, `not`, `drop`, `composite`.
- Its own metrics include `otelcol_processor_tail_sampling_sampling_trace_dropped_too_early` and `..._sampling_late_span_age`.

Load-balancing exporter, README fetched 2026-12-04 ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/exporter/loadbalancingexporter/README.md)): traces and logs Beta, metrics Alpha; `routing_key` default `traceID` for traces, `service` for metrics and logs; resolvers `static`, `dns` (default re-check 5 s), `k8s`, `aws_cloud_map`; when the backend list changes roughly R/N routes move, so a resolver update can split in-flight traces. The Collector scaling page recommends two layers (load-balancing layer in front of the tail-sampling layer), at least three replicas, and an L7 balancer for gRPC because L4 pins a connection to one instance ([scaling](https://opentelemetry.io/docs/collector/scaling/)).

**Experiment 1: tail sampling with two collectors, without and with the load-balancing exporter.**
Setup: two edge Collectors (one receives the root span of each trace, the other the child span, emulating two services), two tail Collectors (`decision_wait: 5s`, policy `status_code: ERROR`), 200 traces, every fifth trace (40) has an ERROR child span. Without the exporter the edges use the `otlp` exporter with `balancer_name: round_robin` against a DNS name with two A records; with it the edges use `loadbalancing` with `routing_key: traceID` and a static list. Configs: `scratch/service-and-library/tail/{tail,edge-rr,edge-lb}.yaml`; run: `sh .../tail/run.sh rr|lb`; counter: `tail/count.py`.

```
$ sh tail/run.sh rr   ->  kept_traces 40  complete(2 spans) 0   broken(1 span) 40
$ sh tail/run.sh lb   ->  kept_traces 40  complete(2 spans) 40  broken(1 span) 0
```

Reading: with round-robin each edge's rotation stayed in phase, so the root span and the error child always landed on different tail instances; the tail instance holding the error span kept it alone (a one-span "trace"), the instance holding the root dropped it. All 40 sampled traces were broken, which is a worst case from phase lock, not a probability; with unsynchronized balancers expect a fraction roughly 1/N complete for N instances (UNVERIFIED, not measured). Correct form:

```yaml
# layer 1: routes by trace id
exporters:
  loadbalancing:
    routing_key: traceID
    protocol: { otlp: { tls: { insecure: true } } }   # example only; use TLS off-box
    resolver: { dns: { hostname: tail-sampler-headless } }
# layer 2: the only place tail_sampling runs
processors:
  tail_sampling:
    decision_wait: 30s
    num_traces: 50000
    decision_cache: { sampled_cache_size: 100000, non_sampled_cache_size: 100000 }
    policies:
      - { name: errors, type: status_code, status_code: { status_codes: [ERROR] } }
      - { name: slow,   type: latency,     latency: { threshold_ms: 1000 } }
      - { name: base,   type: probabilistic, probabilistic: { sampling_percentage: 5 } }
```

Incorrect: a second `tail_sampling` instance behind a plain L4/round-robin balancer, or `tail_sampling` in a per-node DaemonSet agent.

Decision rule: use head sampling when volume is the only problem and a fixed fraction is acceptable; use tail sampling when "keep every error/slow trace" is a requirement and you can run a two-tier Collector. Wave-1 delivery-and-loss rules (persistent queue, sizing) apply to both tiers.

### 3. Consistent probability sampling: status

Fetched 2026-12-04 ([tracestate sampling](https://opentelemetry.io/docs/specs/otel/trace/tracestate-probability-sampling/), [trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/)):

- The tracestate probability spec banner reads **Development**. `rv` (56-bit explicit randomness) and `th` (rejection threshold, hex, trailing zeros removed, 1% = `ot=th:fd70a4`) are the mechanism; only root samplers may change `rv`.
- `TraceIdRatioBased` is **Deprecated** in favour of `ProbabilitySampler`, but "Stable": implementations must not remove or change it until at least 2027-01-01. Its exact algorithm was never specified, so it differs across SDKs; the spec says use it only for roots under `ParentBased`.
- `CompositeSampler`, `ComposableSampler`, the built-in composable samplers and `ProbabilitySampler` are all **Development**.
- Mixing is "permitted" but "can lead to incomplete traces"; keep root-only ratio sampling until every SDK in the system sets the trace random flag on all spans.
- The environment-variable spec lists no consistent/composite sampler value; known values stop at `traceidratio`, `parentbased_traceidratio`, `jaeger_remote`, `xray` ([SDK env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)). The declarative-config page names no sampler types either ([config sdk](https://opentelemetry.io/docs/specs/otel/configuration/sdk/)); per-SDK composite support is UNVERIFIED.

This agrees with wave-1 TEL-CI-03 (random flag only on hash-prefix or SDK-random ids). A service therefore uses `parentbased_traceidratio` in the SDK and a Collector `probabilistic` policy or `probabilistic_sampler` downstream; it never runs two independent ratio decisions on the same trace at different hops.

### 4. Graceful shutdown on SIGTERM

Spec ([trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/)): `TracerProvider.Shutdown` MUST be called only once, MUST invoke shutdown on all processors (the span processor's Shutdown includes ForceFlush), SHOULD report success, failure or timeout and SHOULD complete or abort within a timeout; `ForceFlush` should be used sparingly, mainly where the process may be suspended (FaaS). Kubernetes: preStop hook then SIGTERM to PID 1, default `terminationGracePeriodSeconds` 30 s, SIGKILL afterwards, endpoint removal runs in parallel with the signal ([pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)).

Order that works for a service: (1) on SIGTERM mark not-ready and stop accepting work; (2) wait for in-flight requests with a deadline of at most half the grace period; (3) shut down the meter provider then tracer provider then logger provider with the remaining deadline (so the last metric export and the spans of the drained requests leave); (4) exit. A service differs from a CLI here: it has time and a signal, so it must not rely on `atexit`; wave-1 exit-and-flush rules for the batch queue size still apply (default `OTEL_BSP_MAX_QUEUE_SIZE` 2048, `OTEL_BSP_SCHEDULE_DELAY` 5000 ms, `OTEL_BSP_EXPORT_TIMEOUT` 30000 ms ([SDK env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/))). Note the 30 s export timeout equals the default grace period: a shutdown that waits the full export timeout will be SIGKILLed; set the shutdown deadline explicitly.

```go
// correct (Go shape; same order in every language)
ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, os.Interrupt)
defer stop()
<-ctx.Done()
srv.Shutdown(drainCtx)                       // 1. drain, deadline ~ grace/2
sctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
defer cancel()
_ = mp.Shutdown(sctx); _ = tp.Shutdown(sctx) // 2. telemetry last, bounded
// wrong: tp.Shutdown(context.Background()) with no deadline, or shutdown in a deferred call after os.Exit
```

Per-language details are for the language dives; the invariant is "signal handler, bounded context, providers shut down last".

### 5. Health of the pipeline itself

Collector self-telemetry ([internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/), fetched 2026-12-04): configured under `service::telemetry`; metrics default level `normal` (`none|basic|normal|detailed`), default Prometheus endpoint `127.0.0.1:8888/metrics`, logs to stderr at INFO. The page recommends, all at level `basic`: `otelcol_receiver_refused_{spans,metric_points,log_records}`, `otelcol_exporter_send_failed_{spans,metric_points,log_records}`, `otelcol_exporter_queue_size`/`otelcol_exporter_queue_capacity` (in batches), `otelcol_exporter_enqueue_failed_*`, plus ingress/egress `otelcol_receiver_accepted_*` and `otelcol_exporter_sent_*`. It warns that a differing ingress/egress count is not proof of loss and that send failures do not necessarily mean loss because retries may succeed. Scaling thresholds from the scaling page: scale up when the queue reaches 60-70% of capacity ([scaling](https://opentelemetry.io/docs/collector/scaling/)), and `otelcol_processor_refused_spans` signals memory_limiter pressure.

**Observed names** (Collector 0.166.0, `level: detailed`, pull reader on `0.0.0.0:8888`, tail_sampling + memory_limiter + failing otlphttp exporter; `scratch/service-and-library/self/otelcol-metric-names.txt`, 29 names): `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans`, `otelcol_exporter_queue_size`, `otelcol_exporter_queue_capacity`, `otelcol_exporter_send_failed_spans`, `otelcol_exporter_sent_spans`, `otelcol_exporter_enqueue_size`, `otelcol_processor_memory_limiter_accepted_spans`, `otelcol_processor_tail_sampling_sampling_trace_dropped_too_early`, `otelcol_processor_tail_sampling_sampling_traces_on_memory`, `otelcol_processor_tail_sampling_sampling_decision_timer_latency`. Counters appear only after the first increment: `otelcol_exporter_enqueue_failed_spans` was absent in this run because nothing failed to enqueue, so an alert on it must treat "no series" as zero (`... or vector(0)`), and a missing-data alert must use a different signal (up of the Collector's own endpoint).

SDK self-metrics: `otel.sdk.span.live`, `otel.sdk.span.started`, `otel.sdk.processor.span.queue.size`, `otel.sdk.processor.span.queue.capacity`, `otel.sdk.processor.span.processed`, `otel.sdk.exporter.span.exported`, `otel.sdk.exporter.span.inflight`, the log and metric_data_point equivalents, `otel.sdk.metric_reader.collection.duration`, `otel.sdk.exporter.operation.duration`: page status **Development** ([otel sdk-metrics](https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/)); wave-1 already found most SDKs do not emit them. A service therefore needs two independent checks: the Collector's `otelcol_*` metrics (accepted vs sent vs failed) and an end-to-end canary (a synthetic span or metric with a known count verified at the backend); the page itself says a successful export does not prove the data is stored or queryable.

### 6. Prometheus bridge, both directions

**OTLP into Prometheus 3.x** ([Prometheus OTLP guide](https://prometheus.io/docs/guides/opentelemetry/), [feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/)):

- Receiver is off by default: `--web.enable-otlp-receiver`, path `/api/v1/otlp/v1/metrics`; SDK side `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf`, `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://localhost:9090/api/v1/otlp/v1/metrics` (the guide gives the base `.../api/v1/otlp` and says the signal suffix is appended; with the per-signal variable the URL is used as-is, per the wave-1 env contract, so give the full path).
- `otlp.translation_strategy`: `UnderscoreEscapingWithSuffixes` (default), `UnderscoreEscapingWithoutSuffixes` (collision risk), `NoUTF8EscapingWithSuffixes`, `NoTranslation` (UTF-8 required).
- `otlp.promote_resource_attributes` (default none); `target_info` is created per resource when `service.name` or `service.instance.id` is present; `service.name` becomes `job` (prefixed `<namespace>/` when set), `service.instance.id` becomes `instance`; `otlp.keep_identifying_resource_attributes`; experimental `info()` with `--enable-feature=promql-experimental-functions`.
- Out-of-order: set `storage.tsdb.out_of_order_time_window` (the guide suggests 30m).
- Delta: flag `otlp-deltatocumulative` (in-memory state, restart resets counters, performance cost) or `otlp-native-delta-ingestion` (very early, `rate()` wrong on deltas; mutually exclusive).
- Spec side ([Prometheus and OpenMetrics compat](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/)): core rules Stable, resource attributes and exponential histograms Development; unit becomes a suffix before the type suffix; monotonic cumulative sums get `_total`; scope name/version/schema URL become `otel_scope_name`, `otel_scope_version`, `otel_scope_schema_url` labels; delta sums MAY be converted, delta histograms MAY be converted or MUST be dropped.

**Experiment 2: OTLP metric into Prometheus 3.16, resulting series.** An OTLP/JSON batch (resource `service.name=checkout`, `service.namespace=shop`, `service.instance.id=7a1c...0001`, `deployment.environment.name=prod`, `k8s.pod.name=checkout-abc`; scope `com.example.checkout` 1.4.0 with a schema URL) went through a Collector `otlphttp` exporter to Prometheus. Files: `scratch/service-and-library/prom/{gen.py,col.yaml,prom-*.yml,run3.sh,dump.py}`; raw output `prom/out-all.txt`.

| OTLP | Prometheus default (A) | `NoUTF8EscapingWithSuffixes` (B) |
|---|---|---|
| histogram `http.server.request.duration` unit `s`, attrs `http.request.method`, `http.route`, `url.scheme` | `http_server_request_duration_seconds_{bucket,count,sum}`, labels `http_request_method`, `http_route`, `url_scheme` | `http.server.request.duration_seconds_{bucket,count,sum}`, labels `http.request.method`, `http.route`, `url.scheme` |
| monotonic cumulative sum `app.jobs.processed` unit `{job}` | `app_jobs_processed_total` (unit annotation dropped) | `app.jobs.processed_total` |
| gauge `process.memory.usage` unit `By` | `process_memory_usage_bytes` | `process.memory.usage_bytes` |
| resource | `job="shop/checkout"`, `instance="7a1c...0001"`; `target_info{k8s_pod_name="checkout-abc"}`; promoted `deployment_environment_name="prod"` on every series | same with dotted label names |

Observations not stated by the guide: (1) the `otel_scope_*` labels did not appear on any series in this configuration although the spec describes them; do not write queries that depend on them without checking your version (UNVERIFIED why; observed absent in v3.16.0); (2) `service.namespace` and `service.name` are folded into `job`, so a dashboard filter on `service.name` must use `job="shop/checkout"` or a `target_info` join; (3) `service.instance.id` is a random UUID per restart, so `instance` churns and per-instance series multiply; (4) `deployment.environment.name` is only a label because it was listed in `promote_resource_attributes`, otherwise it exists only in `target_info`.

**Delta in a mixed batch** (runs C and D, same files): a batch holding one delta counter next to cumulative metrics was rejected by Prometheus, the Collector logged `Exporting failed. Dropping data.` with a permanent error, and the Prometheus log read `invalid temporality and type combination for metric "app.delta.events"`; all series of the batch were absent at query time (the names appeared in the label index, but instant and range queries returned no samples). With `--enable-feature=otlp-deltatocumulative` the same batch ingested and the delta counter appeared as `app_delta_events_total = 5`. Consequence: a service pushing OTLP to Prometheus sets `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative` (also the default) and a Collector converts any delta source before the Prometheus exporter; one rogue delta SDK in the fleet can blank a whole batch.

**Prometheus into OTLP (scraping into the Collector)** ([compat spec](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/)): `job` and `instance` are required, `service.name` comes from `target_info` else `job`, `service.instance.id` from `target_info` else `instance`; `server.address` (skipped for loopback), `server.port` and `url.scheme` become resource attributes; the TYPE comment decides the OTLP type, untyped becomes gauge; a created timestamp becomes the start time; `target_info` is dropped from the batch and turned into resource attributes. Scraping receivers must be sharded, otherwise every Collector scrapes every target ([scaling](https://opentelemetry.io/docs/collector/scaling/)). The spec page does not describe `_total` stripping on the way in; whether the Collector's `prometheusreceiver` strips it is UNVERIFIED here.

### 7. Delta versus cumulative by backend

The SDK default is cumulative; `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE` accepts `Cumulative`, `Delta`, `LowMemory` (case-insensitive): Delta gives delta for Counter, Async Counter and Histogram and cumulative for UpDownCounters; LowMemory gives delta only for synchronous Counter and Histogram ([OTLP exporter](https://opentelemetry.io/docs/specs/otel/metrics/sdk_exporters/otlp/)). Delta-to-cumulative conversion is stateful: all delta points must reach one destination, a start-time gap is read as a restart, overlap as multiple writers ([data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)). Backend matrix:

| backend | accepts | what to do (as of 2026-12) |
|---|---|---|
| Prometheus 3.16 | cumulative; delta only behind `otlp-deltatocumulative` (experimental) or `otlp-native-delta-ingestion` (very early) | send cumulative (observed: delta alone rejects the batch) |
| a Collector in front of anything | `deltatocumulative` processor, `cumulativetodelta` processor (UNVERIFIED here, names from memory of contrib; confirm before citing) | convert at one stateful tier, behind the load-balancing exporter keyed by `service`/`resource` |
| vendor backends | vendor-specific | not in scope; the dated backend reference (collector-and-backends dive) carries the row per vendor |

The Collector scaling page flags that service-level aggregations such as span-to-metrics become inaccurate when different Collectors see data for one service ([scaling](https://opentelemetry.io/docs/collector/scaling/)); the same holds for delta conversion.

### 8. RED and USE metric sets with stable names

Stability fetched 2026-12-04:

| signal | name | instrument, unit | stability |
|---|---|---|---|
| Rate/Errors/Duration, HTTP server | `http.server.request.duration` | Histogram, `s` | Stable ([HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)) |
| HTTP client | `http.client.request.duration` | Histogram, `s` | Stable |
| in-flight | `http.server.active_requests` | UpDownCounter, `{request}` | Development (opt-in) |
| body sizes | `http.{server,client}.{request,response}.body.size` | Histogram, `By` | Development |
| DB client | `db.client.operation.duration` | Histogram, `s` | Stable ([db metrics](https://opentelemetry.io/docs/specs/semconv/database/database-metrics/)) |
| DB pool | `db.client.connection.count`, `.limit`, `.pending_requests`, `.timeouts`, `.create_time`, `.wait_time`, `.use_time` | mixed | Development |
| RPC | `rpc.server.call.duration`, `rpc.client.call.duration` | Histogram, `s` | Stable ([rpc metrics](https://opentelemetry.io/docs/specs/semconv/rpc/rpc-metrics/)) |

- Rate = histogram count rate, Errors = the same histogram filtered on `error.type` / `http.response.status_code >= 500`, Duration = histogram quantile: one stable histogram yields all three of RED. Required attributes of `http.server.request.duration`: `http.request.method`, `url.scheme`; conditionally `error.type`, `http.response.status_code`, `http.route`, `network.protocol.name`; `server.address`/`server.port` opt-in. Recommended buckets (s): 0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2.5, 5, 7.5, 10 ([HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)). Cardinality: use `http.route` (template), never the raw path; the SDK limit is 2000 data points per instrument per cycle and overflow collapses into `otel.metric.overflow=true` ([metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)).
- USE (utilization, saturation, errors) for the service's resources: DB pool saturation uses the Development `db.client.connection.*` and `db.client.connection.pending_requests`; CPU/memory use the `process.*`/`system.*` groups (stability not fetched here: UNVERIFIED); saturation of the telemetry path itself is section 5. Where the metric is Development, state it in the dashboard description and pin the semconv version.
- Renames still in motion (semconv v1.45.0 notes): `db.client.connection.max` renamed to `db.client.connection.limit`; `rpc.response.status_code` to `rpc.status_code`; `messaging.system` to `messaging.system.name`; `enduser.id` deprecated ([releases](https://github.com/open-telemetry/semantic-conventions/releases)). The old rpc duration names (`rpc.server.duration`) were not confirmed as predecessors by the fetched page (UNVERIFIED).

Wave-1 metric-sets covers the per-use-case sets and wave-1 attribute-vocabulary the vocabulary; this section only adds the stable-name check for a service.

### 9. Exemplars

Definition ([data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)): value, time, `trace_id`/`span_id` (optional), `filtered_attributes`; for a histogram the exemplar value is already inside bucket counts. SDK default filter `trace_based` (only measurements recorded inside a sampled span are eligible); `OTEL_METRICS_EXEMPLAR_FILTER` accepts `always_on`, `always_off`, `trace_based` ([SDK env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/), [metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)). Translation to Prometheus: exemplars on counters and histograms are converted, gauges and summaries drop them, `trace_id`/`span_id` labels win over same-named filtered attributes, latest kept where one is allowed ([compat spec](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/)). Interaction with sampling: with `trace_based` and head sampling at 5%, only about 5% of observations can carry an exemplar and an exemplar may point to a trace the tail sampler dropped, so a dashboard link must tolerate "trace not found". Whether Prometheus stores OTLP exemplars without an extra feature flag, and per-SDK status, is UNVERIFIED here (schema-evolution-and-time owns per-SDK exemplar status).

### 10. Library: API only, scope, schema URL

[Library guide](https://opentelemetry.io/docs/concepts/instrumentation/libraries/) (fetched 2026-12-04): depend on the API only, earliest stable API (1.0.x) unless a newer feature is needed; ship instrumentation as a separate package while it stabilizes; configuration of the SDK and provider belongs to the application; accept a provider through dependency injection or take the global one; give name and version when obtaining a tracer; set `schema_url`; model spans around the logical operation, keep span-name cardinality low; use in-memory exporters from the SDK testing utilities in tests.

**Experiment 3: scope metadata arrives.** `scratch/service-and-library/lib/scope.py` (Python SDK 1.45.3): `get_tracer("com.example.lib", "2.3.0", schema_url="https://opentelemetry.io/schemas/1.40.0")` yields on the exported span `scope: com.example.lib 2.3.0 https://opentelemetry.io/schemas/1.40.0` (`lib/scope.out`). Instrumentation scope name = the package or module that owns the instrumentation (`io.opentelemetry.contrib.mongodb`, `com.example.lib`), not the application name; version = the library's own release version; schema URL = the semconv version the emitted names follow.

```python
# correct: library code, API only
from opentelemetry import trace, metrics
tracer = trace.get_tracer("com.example.lib", "2.3.0", schema_url="https://opentelemetry.io/schemas/1.40.0")
meter  = metrics.get_meter("com.example.lib", "2.3.0")
# wrong: library installs a provider, so the application's SDK is silently replaced or ignored
from opentelemetry.sdk.trace import TracerProvider
trace.set_tracer_provider(TracerProvider())
```

Why: the spec makes `TracerProvider` shutdown once-only and the global provider settable once in most SDKs; a library that sets it breaks the application's configuration (the "set once" behaviour is per-SDK; UNVERIFIED as a universal). Verification is a dependency check (no `opentelemetry-sdk` in runtime dependencies) plus a grep for `set_tracer_provider`/`SetTracerProvider`/`GlobalOpenTelemetry.set`.

### 11. Library: no-op cost, measured

**Experiment 4: cost of an instrumented call.** `scratch/service-and-library/lib/noop_cost.py` (Python 3.14, `opentelemetry-api`/`sdk` 1.45.3, venv in `~/.cache/research-lang/telemetry-tools/service-and-library/`), single-thread micro-benchmark of `x + 1` wrapped by one span with one attribute and one counter increment (`lib/noop_cost.out`):

```
provider: ProxyTracerProvider
bare call      161 ns/op
no-op API     6172 ns/op  (+6011 ns)
provider: TracerProvider sampler=ALWAYS_OFF
SDK, dropped  10776 ns/op
SDK, exported 150899 ns/op   (SimpleSpanProcessor, console exporter to /dev/null)
```

Reading: the guide says "negligible" no-op cost ([library guide](https://opentelemetry.io/docs/concepts/instrumentation/libraries/)); in Python that is about 6 µs per instrumented operation, 37x a bare call, so do not instrument hot inner loops (per-element, per-byte) in a library, only operations that already cost tens of microseconds (I/O, parsing a request). The numbers are one machine, one run, one language: they support the rule "instrument at operation granularity", not a universal figure. Compute expensive attribute values only when the span `is_recording()`, and pass attributes needed for sampling at span creation ([library guide](https://opentelemetry.io/docs/concepts/instrumentation/libraries/)).

### 12. Library: semconv opt-in and migrating names

Mechanism ([HTTP migration](https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/), [database](https://opentelemetry.io/docs/specs/semconv/database/), [rpc metrics](https://opentelemetry.io/docs/specs/semconv/rpc/rpc-metrics/)): `OTEL_SEMCONV_STABILITY_OPT_IN` is a comma-separated list of categories; values: `http`, `http/dup`, `database`, `database/dup`, and, per the rpc page, `rpc`/`rpc/dup`. Unset means keep emitting the previous (experimental) names. `dup` emits both sets and, for database, takes precedence over the non-dup value. Library authors: introduce the variable in the existing major version, maintain that major for at least six months after dual emission starts (security patches at minimum), and optionally drop the variable in the next major, emitting only the stable names; use the variable only when migrating from an experimental convention to its first stable version (the HTTP page says so).

Migrating without breaking dashboards (how to do it for a library you own, building on wave-1 schema rules):

1. Release N: emit `old` by default; `OTEL_SEMCONV_STABILITY_OPT_IN=x/dup` emits both; document the variable.
2. Consumers switch dashboards and alerts during the dup window. In the dup phase both name sets exist for the same traffic, so a query that sums old and new double counts: query the new name only, and use the old name only as a fallback when the new series is absent (`new_expr or on() old_expr` in PromQL). Never add them.
3. Release N+1 (major): default flips to new, old removed.

Unit change is the trap: the old `http.server.duration` was milliseconds (from memory, UNVERIFIED here) and the stable `http.server.request.duration` is seconds (histogram unit `s`, buckets in seconds) ([HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)); a coalesced query must convert units. Set `schema_url` to the version the emitted names follow so a consumer or a schema-aware Collector can tell which set it holds (Collector schema-processor status: schema-evolution-and-time dive).

### 13. What a library must document

From the guide plus the experiments: (a) that it depends on the API only and emits nothing without an SDK; (b) the instrumentation scope name and version it uses; (c) the semconv version/`schema_url` and every attribute and metric name it emits with stability, and the `OTEL_SEMCONV_STABILITY_OPT_IN` behaviour; (d) options that disable verbose spans (network, per-item) and the default; (e) how to access the spans it creates and how to pass context in; (f) cardinality of span names and metric attributes; (g) that it never reads `OTEL_*` variables itself except the opt-in, never installs a provider, and never writes to stdout/stderr for telemetry; (h) the performance note (operation granularity). Register it in the OpenTelemetry registry ([library guide](https://opentelemetry.io/docs/concepts/instrumentation/libraries/)).

### 14. Zero-code instrumentation: decision row

| situation | enough? | basis |
|---|---|---|
| service you cannot or will not edit (third-party binary, legacy) on Linux 5.8+ with BTF | yes for RED metrics, spans of HTTP/gRPC/DB calls, service map via OBI | OBI v1.0.0, first stable; Java JDK 8+, .NET, Go, Python, Ruby, Node.js, C, C++, Rust; amd64/arm64; needs root or capabilities ([OBI](https://opentelemetry.io/docs/zero-code/obi/)) |
| JVM/.NET/Python/Node service you own, want libraries instrumented fast | yes as a starting point: language agents; Operator injects for .NET, Java, Node.js, Python, Go on Kubernetes | [zero-code](https://opentelemetry.io/docs/zero-code/) |
| you need custom spans, business attributes, correlation ids, usage events | no | OBI "cannot produce custom spans, application-specific attributes or business events" ([OBI](https://opentelemetry.io/docs/zero-code/obi/)) |
| CLI, CI step, short-lived tool, macOS/Windows | no | OBI is Linux-only and targets running services; a CLI exits before an eBPF probe adds value |

Only telemetry marked `stable` in OBI is covered by its compatibility promise; the Collector receiver is versioned separately on a v0 line (v0.15.2 at fetch). The zero-code page lists no limits itself (checked), so limits come from the per-agent pages (not fetched: UNVERIFIED).

### 15. How the CLI/CI rules carry over

- TEL-CORR-08 (service uses startup `TRACEPARENT` as a link at most) holds; request spans take context from incoming `traceparent` headers. A service started by a CI step that exports the run's `TRACEPARENT` must not become a child of the CI trace for every request.
- Resource attributes from `OTEL_RESOURCE_ATTRIBUTES` inherited from a CI job (wave-1 rule: keep) include run ids; on a long-lived service started in CI, keep `cicd.*` attributes off the service's resource (they would label every request with a stale run) and put them on a startup span or link instead. This is a consequence of TEL-CORR-08, not a fetched rule.
- Delivery rules (persistent queue, bounded batch size, retry only 429/502/503/504) apply to the Collector tier of a service; the SDK queue can stay at defaults only if request volume stays under 2048 spans per 5 s; otherwise size it as wave-1 says.
- Usage-telemetry rules (TEL-USE/TEL-PRIV) do not apply to a server-side service's own operational telemetry, but customer identifiers and request bodies in attributes remain personal data.

## Normative guidance candidates

1. **TEL-SVC-01** A service sets `service.name`, `service.namespace`, `service.version` and `deployment.environment.name`, and lets the SDK or platform generate `service.instance.id` (random UUID v4, or UUID v5 under `4d63009a-8d0f-11ee-aad7-4c796ed8e320`); never a constant shared across replicas. Rationale: the triplet must be globally unique. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'service\.instance\.id\s*[=:]\s*["'"'"'][^"'"'"'$]'` finds hard-coded ids; deployed check: query two replicas, ids differ.
2. **TEL-SVC-02** Write `deployment.environment.name`; never `deployment.environment`; never an environment suffix in `service.name`. Rationale: old key Deprecated, environment is not part of identity. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'deployment\.environment([^.a-z_]|$)|OTEL_SERVICE_NAME=[a-z0-9-]+-(prod|staging|dev)\b'`.
3. **TEL-SVC-03** Tail sampling runs only in a dedicated Collector tier fed by the `loadbalancing` exporter with `routing_key: traceID`; never in an agent/DaemonSet tier or behind an L4/round-robin balancer. Rationale: measured 0 of 40 sampled traces complete without it, 40 of 40 with it (2026-12-04). Verify: a config containing `tail_sampling` has no `receivers` fed by a plain balancer: `git ls-files -z '*.yaml' '*.yml' | xargs -0 -r grep -l tail_sampling` and each hit is paired with a `loadbalancing` exporter config in the repo; runtime check: `otelcol_processor_tail_sampling_sampling_trace_dropped_too_early` stays 0.
4. **TEL-SVC-04** Size tail sampling explicitly: set `decision_wait` above the longest expected trace duration, `num_traces` from `traces/s * decision_wait * 1.5`, and decision caches larger than `num_traces`; pin `block_on_overflow` deliberately. Rationale: defaults are 30 s, 50000, caches off, oldest evicted. Verify: `grep -n -E 'decision_wait|num_traces|decision_cache' <config>` finds all three keys.
5. **TEL-SVC-05** Use head sampling `parentbased_traceidratio` at the root only; never configure `TraceIdRatioBased` or a ratio sampler on non-root hops without `ParentBased`, and never mix it with composite/`ProbabilitySampler` in one system. Rationale: spec warns of incomplete traces; consistent sampling is Development (as of 2026-12). Verify: `git ls-files -z | xargs -0 -r grep -n -E 'OTEL_TRACES_SAMPLER=(traceidratio|always_on|always_off)\b'` returns nothing for service configs (plain `traceidratio` ignores the parent).
6. **TEL-SVC-06** Do not cite consistent probability sampling or composite samplers as Stable; any text names the spec banner and date. Verify: reading heuristic on docs: the words "consistent" or "composite sampler" appear with "Development" and an "as of" date.
7. **TEL-SVC-07** A service handles SIGTERM: stop accepting work, drain with a deadline of at most half `terminationGracePeriodSeconds`, then shut down meter, tracer, logger providers with an explicit bounded context; never exit through a path that skips shutdown. Rationale: 30 s default grace equals the 30 s default export timeout. Verify: grep for `SIGTERM|signal.Notify|NotifyContext|process.on\('SIGTERM'` plus `Shutdown|shutdown` in the service entrypoint; a test sends SIGTERM and asserts the last span arrives at a stub within the deadline.
8. **TEL-SVC-08** Every Collector alerts on, at least: `otelcol_receiver_refused_spans`/`_metric_points`/`_log_records` > 0 sustained, `otelcol_exporter_send_failed_*` > 0 sustained, `otelcol_exporter_enqueue_failed_*` > 0, `otelcol_exporter_queue_size / otelcol_exporter_queue_capacity` > 0.6-0.7, and absence of the Collector's own metrics. Counters have no series until first increment, so use `or vector(0)`. Rationale: names observed in 0.166.0. Verify: the alert rules file contains each name (`grep -c 'otelcol_exporter_queue_size'`); pint-style lint on the rules.
9. **TEL-SVC-09** Do not depend on `otel.sdk.*` metrics as the only health signal; add an end-to-end canary with a known count verified at the backend. Rationale: Development stability, rarely emitted, "successful export does not prove stored". Verify: the runbook names a canary query.
10. **TEL-SVC-10** OTLP into Prometheus: push `http/protobuf` cumulative only to `/api/v1/otlp/v1/metrics` with `--web.enable-otlp-receiver`; set `otlp.promote_resource_attributes` explicitly (at least `deployment.environment.name`); document that `service.name` and `service.namespace` live in `job`. Never send delta to Prometheus without `otlp-deltatocumulative` or a Collector converter. Rationale: observed whole-batch rejection. Verify: `git ls-files -z | xargs -0 -r grep -n 'TEMPORALITY_PREFERENCE=delta'` on any pipeline ending in Prometheus returns nothing.
11. **TEL-SVC-11** Pick one translation strategy per Prometheus and write dashboards against it; queries use the translated names (`http_server_request_duration_seconds_bucket`) under the default and the dotted names with `{"name"}` quoting under `NoUTF8EscapingWithSuffixes`; never mix both in one dashboard. Verify: `grep -n -E '"http\.server\.request\.duration' dashboards/*` vs underscore names in the same file.
12. **TEL-SVC-12** RED comes from the Stable duration histograms (`http.server.request.duration`, `http.client.request.duration`, `db.client.operation.duration`, `rpc.server.call.duration`, `rpc.client.call.duration`); Development metrics (`http.server.active_requests`, `db.client.connection.*`) are labelled as such in dashboards and the semconv version is pinned. Verify: dashboard descriptions list the semconv version; grep for deprecated names (`http.server.duration`, `http.server.request.size`).
13. **TEL-SVC-13** HTTP metric attributes use `http.route` (template), never the raw path or full URL; metric attribute sets are bounded below the 2000 data-point limit per instrument. Verify: a test pushes 3000 distinct ids and asserts no `otel.metric.overflow` series, or the metric attribute list in review contains no unbounded id.
14. **TEL-SVC-14** A service started by a CI step or parent tool uses the inherited `TRACEPARENT` as a link only (TEL-CORR-08) and does not carry `cicd.*` or run ids on its Resource. Verify: grep service Resource builders for `cicd\.`; a test starts the service with `TRACEPARENT` set and asserts first request span has a different trace id.
15. **TEL-LIB-01** A library depends on the OpenTelemetry API package only, never the SDK or an exporter, in its runtime dependencies; it never calls a global-provider setter. Verify: per-ecosystem manifest grep, e.g. `git ls-files -z '*pyproject.toml' '*requirements*.txt' '*Cargo.toml' '*package.json' '*.csproj' '*pom.xml' '*build.gradle*' | xargs -0 -r grep -n -E 'opentelemetry[-_]sdk|opentelemetry_sdk|OpenTelemetry\.Sdk|opentelemetry-exporter'` hits only in dev/test scopes, and `grep -n -E 'set_tracer_provider|set_meter_provider|SetTracerProvider|GlobalOpenTelemetry\.set|global::set_tracer_provider'` returns nothing in library source.
16. **TEL-LIB-02** Obtain tracers/meters with a reverse-DNS or package name, the library's own version, and `schema_url`; never the application name and never an empty scope. Verify: grep `get_tracer\(|get_meter\(|GetTracer\(|ActivitySource\(` and confirm three arguments.
17. **TEL-LIB-03** Instrument at operation granularity (I/O, request, parse of a document); never per-element in a hot loop; compute expensive attribute values only when the span is recording. Rationale: measured +6 µs per op (Python 1.45.3) with no SDK. Verify: reading heuristic: no span creation inside a loop body over items; microbenchmark in CI with a no-op provider under a documented budget.
18. **TEL-LIB-04** A library that renames telemetry honours `OTEL_SEMCONV_STABILITY_OPT_IN` (`<domain>` and `<domain>/dup`), defaults to the old names inside the current major, keeps the dual-emit release for at least six months, and drops the variable only in a major. Verify: the test suite has one case per value (unset, `x`, `x/dup`) asserting the emitted name set; CHANGELOG entry names the removal major.
19. **TEL-LIB-05** The library README documents scope name, scope version policy, semconv version, every emitted attribute and metric with stability, opt-in behaviour, options that silence verbose spans, how to pass or read context, and that nothing is emitted without an SDK. Verify: README contains the headings or the words `schema_url`, `OTEL_SEMCONV_STABILITY_OPT_IN`, `instrumentation scope`.
20. **TEL-LIB-06** Library tests run against an in-memory exporter and assert span names, attribute names and the scope triple; one test runs with no SDK installed to prove no exception and no output. Verify: test file greps `InMemorySpanExporter|InMemoryExporter|tracetest` and a no-SDK case.
21. **TEL-ZC-01** Reach for zero-code (language agent, OBI) only when the code cannot be edited or only RED metrics and a service map are required; any need for custom attributes, business spans, run/correlation ids or a non-Linux/short-lived process means manual instrumentation. Verify: ADR or README states which of the two and why; OBI deployments record kernel >= 5.8, BTF, capabilities granted.

## AI-agent angle

| LLM mistake | Why it happens | Smallest mechanical check |
|---|---|---|
| Writes `deployment.environment` or `service.name=app-prod` | pre-2025 training data | grep from TEL-SVC-02 |
| Puts `tail_sampling` in an agent or behind a plain balancer, "scaled to 3 replicas" | processor looks stateless | grep configs with `tail_sampling` and require a `loadbalancing` exporter in the repo |
| Uses `TraceIdRatioBased(0.1)` as the only sampler on a child service, or assumes it equals the Development probability sampler | name suggests consistency | TEL-SVC-05 grep; reject `traceidratio` without `parentbased_` |
| Calls the consistent/composite sampler "Stable" or invents `OTEL_TRACES_SAMPLER=consistent_probability` | not in the env-var spec (checked) | grep `consistent_probability|composite` in env files returns nothing |
| Sets `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta` for Prometheus | "delta is better for services" | TEL-SVC-10 grep |
| Sends OTLP to Prometheus without the receiver flag, or to port 4318 | assumes Prometheus is a Collector | grep `web.enable-otlp-receiver` next to every Prometheus OTLP endpoint |
| Queries `http_server_duration_milliseconds_bucket` or `http_server_request_duration_seconds` on a UTF-8 setup | old or wrong translation | check the configured `translation_strategy` against query names in dashboards |
| Expects `otel_scope_name` labels in Prometheus | spec says so; absent in v3.16.0 here | run the experiment script or query a live series |
| Library calls `trace.set_tracer_provider(...)` or imports the SDK | tutorial code copied into library | TEL-LIB-01 greps |
| Library passes the app name as scope name or omits version/schema URL | quickstart snippets use `get_tracer(__name__)` | TEL-LIB-02 grep for single-argument `get_tracer(` |
| Shuts down only in `atexit`/`defer` after `os.Exit`, or with `context.Background()` | CLI idiom | TEL-SVC-07 grep |
| Makes up `otelcol_*` names (`otelcol_exporter_dropped_spans`) | names changed across releases | compare to the live `/metrics` dump (`otelcol-metric-names.txt` shows the 0.166.0 set) |
| Creates a span per loop iteration inside a library | "more detail is better" | TEL-LIB-03 reading heuristic and microbenchmark |
| Adds `user.id`/path as metric attribute | common in tutorials | TEL-SVC-13 test |

## Contested / evolving

- Consistent probability sampling: Development as of 2026-12, `TraceIdRatioBased` frozen until at least 2027-01-01; trend: composite/`ProbabilitySampler` replace it, but SDK support and env-var/declarative names are not settled ([trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/)). Revisit when the banner leaves Development.
- Collector batching: wave-1 notes the `batch` processor deprecation with default batching in `sending_queue` from v0.171.0 (Feb 2027); queue-size numbers for the tail tier will change from requests to an explicit sizer.
- Prometheus delta support: two experimental routes (`otlp-deltatocumulative`, `otlp-native-delta-ingestion`), "very early"; trend is native delta storage, but today cumulative is the only safe default ([feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/)).
- Prometheus UTF-8 names: default still escapes to underscores; `NoUTF8EscapingWithSuffixes` keeps dots but then every PromQL query needs quoted names (`{"http.server.request.duration_seconds_count"}`); communities disagree on which to standardize. Pick one per estate.
- Semconv churn in db/rpc/messaging: v1.45.0 (2026-11-02) still renames db, rpc and messaging attributes; the opt-in variable covers experimental-to-stable migrations, not stable-to-stable renames, so a library cannot assume the variable protects later changes.
- Zero-code: OBI v1.0.0 is stable for the Go API and flagged telemetry only; attribute sets not marked stable can change ([OBI](https://opentelemetry.io/docs/zero-code/obi/)).
- SDK self-metrics: `otel.sdk.*` Development; trend toward being the standard way to see drops, not yet reliable.

## Sources

| URL | what it is | date/era | why worth reading |
|---|---|---|---|
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/processor/tailsamplingprocessor/README.md | primary: tail_sampling README | fetched 2026-12-04 (contrib main; Beta) | defaults, policies, memory notes, metrics |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/exporter/loadbalancingexporter/README.md | primary: loadbalancing exporter README | 2026-12-04 | routing_key, resolvers, resharding caveat |
| https://opentelemetry.io/docs/collector/scaling/ | primary: Collector scaling guide | 2026-12-04 | two-tier topology, scale signals |
| https://opentelemetry.io/docs/collector/internal-telemetry/ | primary: Collector self-telemetry | 2026-12-04 | recommended otelcol_* metrics, levels |
| https://opentelemetry.io/docs/specs/otel/trace/tracestate-probability-sampling/ | primary: probability sampling spec (Development) | 2026-12-04 | rv/th, mixing warning |
| https://opentelemetry.io/docs/specs/otel/trace/sdk/ | primary: trace SDK spec | 2026-12-04 | samplers, TraceIdRatioBased deprecation, shutdown |
| https://opentelemetry.io/docs/specs/otel/metrics/sdk/ | primary: metrics SDK spec | 2026-12-04 | cardinality limit 2000, exemplar filter, 60 s interval |
| https://opentelemetry.io/docs/specs/otel/metrics/data-model/ | primary: metrics data model | 2026-12-04 | temporality, exemplar definition |
| https://opentelemetry.io/docs/specs/otel/metrics/sdk_exporters/otlp/ | primary: OTLP metric exporter spec | 2026-12-04 | temporality preference values |
| https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | primary: SDK env vars | 2026-12-04 | sampler values, BSP defaults, exemplar filter |
| https://opentelemetry.io/docs/specs/otel/configuration/sdk/ | primary: declarative config SDK page | 2026-12-04 | no sampler types named |
| https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/ | primary: Prometheus/OpenMetrics compat spec | 2026-12-04 | translation rules both directions |
| https://opentelemetry.io/docs/specs/semconv/resource/service/ | primary: service resource semconv | 2026-12-04 (semconv v1.45.0 era) | instance id rules |
| https://opentelemetry.io/docs/specs/semconv/resource/deployment-environment/ | primary: deployment environment semconv | 2026-12-04 | environment not in uniqueness |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/deployment/ | primary: deployment attribute registry | 2026-12-04 | deprecated deployment.environment |
| https://github.com/open-telemetry/semantic-conventions/releases | primary: semconv release notes | v1.45.0, 2026-11-02 | current renames and deprecations |
| https://opentelemetry.io/docs/specs/semconv/http/http-metrics/ | primary: HTTP metrics semconv | 2026-12-04, Mixed | stable names, buckets, attributes |
| https://opentelemetry.io/docs/specs/semconv/database/database-metrics/ | primary: DB metrics semconv | 2026-12-04, Mixed | stable duration vs Development pool metrics |
| https://opentelemetry.io/docs/specs/semconv/database/ | primary: DB semconv with opt-in guidance | 2026-12-04 | database/dup, six-month rule |
| https://opentelemetry.io/docs/specs/semconv/rpc/rpc-metrics/ | primary: RPC metrics semconv | 2026-12-04, Stable | rpc.*.call.duration, rpc opt-in |
| https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/ | primary: HTTP migration guide | 2026-12-04 | OTEL_SEMCONV_STABILITY_OPT_IN, library guidance |
| https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/ | primary: SDK self-metrics semconv | 2026-12-04, Development | otel.sdk.* names |
| https://opentelemetry.io/docs/concepts/instrumentation/libraries/ | primary: library instrumentation guide | 2026-12-04 | API-only, scope, schema URL, docs |
| https://prometheus.io/docs/guides/opentelemetry/ | primary: Prometheus OTLP guide | 2026-12-04 (Prometheus 3.x) | receiver flag, translation strategies, target_info |
| https://prometheus.io/docs/prometheus/latest/feature_flags/ | primary: Prometheus feature flags | 2026-12-04 | delta flags and caveats |
| https://opentelemetry.io/docs/zero-code/obi/ | primary: OBI docs | v1.0.0, 2026-12-04 | requirements and limits |
| https://opentelemetry.io/docs/zero-code/ | official zero-code index | 2026-12-04 | per-language options, Operator |
| https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/ | primary: Kubernetes pod termination | 2026-12-04 | 30 s grace, SIGTERM/SIGKILL order |
| https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/ | Kubernetes lifecycle page | 2026-12-04 | fetched but did not cover termination (points to the page above) |
| local: `scratch/service-and-library/` (tail, prom, lib, self) | own experiments | 2026-12-04 | reproducible numbers cited above |

## Spot-check (independent, 2026-12-04)

Re-fetched primary sources via WebFetch (summarizing model; quotes are as returned). Experiments (collector, Prometheus behaviour, Python timings) not re-run.

| claim | verdict | source URL | correction |
|---|---|---|---|
| service.name/namespace/instance.id Stable and Required; UUID v5 namespace `4d63009a-8d0f-11ee-aad7-4c796ed8e320`; pod.name unsuitable in Collector | confirmed | https://opentelemetry.io/docs/specs/semconv/resource/service/ | none (service.version is Recommended, consistent with dive) |
| tail_sampling Beta (traces); decision_wait 30s, num_traces 50000, block_on_overflow false, caches 0, num_shards 1 (max 256); same-instance MUST | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/processor/tailsamplingprocessor/README.md | none |
| loadbalancing routing_key default traceID/service/service; traces+logs Beta, metrics Alpha; dns interval 5s | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/exporter/loadbalancingexporter/README.md | none |
| TraceIdRatioBased deprecated yet Stable, frozen until at least 2027-01-01; ProbabilitySampler/CompositeSampler Development; TracerProvider.Shutdown MUST be called once | confirmed | https://opentelemetry.io/docs/specs/otel/trace/sdk/ | none |
| Prometheus: --web.enable-otlp-receiver, /api/v1/otlp/v1/metrics, 4 translation strategies with UnderscoreEscapingWithSuffixes default, no promoted attributes by default, 30m OOO | confirmed | https://prometheus.io/docs/guides/opentelemetry/ | none |
| otlp-deltatocumulative vs otlp-native-delta-ingestion: mutually exclusive, state lost on restart, native "very early" | confirmed | https://prometheus.io/docs/prometheus/latest/feature_flags/ | none |
| OTEL_SEMCONV_STABILITY_OPT_IN: http, http/dup, rpc, rpc/dup (dup wins), six-month dual-emit support, unset keeps old; rpc.*.call.duration Stable | confirmed | https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/ and https://opentelemetry.io/docs/specs/semconv/rpc/rpc-metrics/ | none (database values not re-fetched) |
| SDK env defaults: OTEL_TRACES_SAMPLER parentbased_always_on, ratio arg 1.0, BSP 2048/5000/30000, exemplar filter values, sampler list has no consistent/composite value | confirmed | https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | none |
| Stable: http.server/client.request.duration, db.client.operation.duration; Development: http.server.active_requests, db.client.connection.*; required attrs and bucket list | confirmed | https://opentelemetry.io/docs/specs/semconv/http/http-metrics/ and https://opentelemetry.io/docs/specs/semconv/database/database-metrics/ | none |
| K8s default grace 30 s, SIGTERM then SIGKILL | confirmed | https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/ | none (page read to char 100000 of 106088) |
| OBI v1.0.0 first stable, Linux 5.8+ with BTF, language list, root or capabilities, no custom spans | corrected | https://opentelemetry.io/docs/zero-code/obi/ | Kernel row is "5.8+, or RHEL-family 4.18+ with eBPF backports"; section 14 and TEL-ZC-01 ("kernel >= 5.8") omit the RHEL exception |
| Unverifiable items the dive already marks UNVERIFIED (otel_scope_* absent, deltatocumulative processor names, old http.server.duration unit) | unverifiable | n/a | not re-checked |
