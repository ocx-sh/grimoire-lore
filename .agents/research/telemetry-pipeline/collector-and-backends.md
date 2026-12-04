---
title: "Collector operations and the dated backend reference (as of 2026-12)"
topic: collector-and-backends
agent: telemetry-pipeline deep-dive researcher (collector-and-backends)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 56
scope: |
  Covers OpenTelemetry Collector contrib v0.166.0 operations (distribution choice, minimal safe pipeline, persistent queue, redaction and allow-list export, sampling, authentication, self-telemetry names, file hand-off), the githubreceiver and gitlabreceiver at v0.166.0, a closing-job recipe for GitHub runs, and a dated backend fact table (catalog facts format, 70 rows) for Grafana stack, Jaeger v2, Prometheus, Honeycomb, Datadog, Sentry, PostHog, GitHub Actions, GitLab and Buildkite.
  Not covered: SDK-side export and flush (exit-and-flush, delivery-and-loss), DuckDB queries (telemetry-analysis), consent and opt-out. Honeycomb attribute and payload limits could not be fetched (docs URL 404) and are marked UNVERIFIED. Datadog APM and Sentry span pricing were not extracted.
---

# Collector operations and the dated backend reference

## Contents

- [Summary](#summary)
- [Findings](#findings)
  - [1. Core, contrib or a custom OCB build](#1-core-contrib-or-a-custom-ocb-build)
  - [2. Versions and component stability, 2026-12](#2-versions-and-component-stability-2026-12)
  - [3. The minimal safe pipeline, with the kill experiment](#3-the-minimal-safe-pipeline-with-the-kill-experiment)
  - [4. Queue sizing numbers](#4-queue-sizing-numbers)
  - [5. Allow-list export and PII dropping, with the canary experiment](#5-allow-list-export-and-pii-dropping-with-the-canary-experiment)
  - [6. Sampling: tail_sampling and probabilistic_sampler](#6-sampling-tail_sampling-and-probabilistic_sampler)
  - [7. Authentication and exposure](#7-authentication-and-exposure)
  - [8. Self-telemetry to alert on (measured names)](#8-self-telemetry-to-alert-on-measured-names)
  - [9. File exporter and the analysis hand-off](#9-file-exporter-and-the-analysis-hand-off)
  - [10. githubreceiver at v0.166.0](#10-githubreceiver-at-v01660)
  - [11. gitlabreceiver at v0.166.0](#11-gitlabreceiver-at-v01660)
  - [12. Closing-job recipe, run locally](#12-closing-job-recipe-run-locally)
  - [13. Backend fact table](#13-backend-fact-table)
  - [14. Backend quirks that change the producer](#14-backend-quirks-that-change-the-producer)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- Run the contrib distribution (or an OCB build) for anything beyond a forwarder: the `otelcol` core distribution at v0.166.0 has no `file_storage`, `redaction`, `tail_sampling`, `bearertokenauth` or `githubreceiver` ([core manifest](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-releases/main/distributions/otelcol/manifest.yaml), [contrib manifest](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-releases/main/distributions/otelcol-contrib/manifest.yaml)).
- Latest release as of 2026-12-04 is v0.166.0, contrib 2026-11-24 and core 2026-11-23 ([contrib releases](https://github.com/open-telemetry/opentelemetry-collector-contrib/releases/latest)); pin the exact tag, never `latest`.
- Component ids are being renamed in this era: the binary lists exporters `otlp_http` and `otlp_grpc` and extension `basic_auth`; `otlphttp` is a deprecated alias ([otlphttp README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/exporter/otlphttpexporter/README.md), measured `components` output in scratch).
- The `batch` processor is deprecated (README on `main`, date 2026-11-24) but still beta in the v0.166.0 tag; put batching in `sending_queue.batch` and expect default-on in v0.171.0 (Feb 2027) and removal in v0.177.0 (May 2027) ([migration post](https://opentelemetry.io/blog/2026/collector-batching-migration/)).
- Minimal safe pipeline: `memory_limiter` first, then any redaction or sampling, then an exporter whose `sending_queue` has `storage: file_storage/...`, an items or bytes sizer, and `retry_on_failure`.
- Measured on v0.166.0: 2,000 spans queued with the backend down, gateway SIGKILLed and restarted, all 2,000 arrived once; the in-memory control recovered 0 of 2,000.
- Two config validation traps, measured: `min_size` must be at most `queue_size`, and `max_elapsed_time` must not be below `max_interval` (nonzero).
- `redaction` with `allowed_keys` also filters RESOURCE attributes and drops `service.name` unless you allow it (measured); add it, or use `transform` `keep_matching_keys` on the resource first.
- `redaction.summary: info` writes `redaction.*.count` attributes onto every touched span; use `silent` in production export.
- The Collector binds to localhost by default, but the docs' own examples use `0.0.0.0`, Datadog's Agent examples use `0.0.0.0`, and Alloy's `otelcol.receiver.otlp` DEFAULTS to `0.0.0.0:4317` and `0.0.0.0:4318` ([Alloy](https://grafana.com/docs/alloy/latest/reference/components/otelcol/otelcol.receiver.otlp/)); authenticate or firewall any non-loopback bind.
- Context set by auth extensions is not carried through a persistent queue ([exporterhelper](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/exporter/exporterhelper/README.md)); authenticate the receiver, and re-attach exporter credentials from the exporter's own auth extension.
- Alert on `otelcol_receiver_refused_spans`, `otelcol_exporter_send_failed_spans`, `otelcol_exporter_enqueue_failed_spans` and the ratio `otelcol_exporter_queue_size` over `otelcol_exporter_queue_capacity`; measured names carry no `_total` suffix on v0.166.0.
- githubreceiver formula confirmed at v0.166.0: trace id `sha256("{run_id}{run_attempt}t")[0:32]`, root span id `sha256("{run_id}{run_attempt}s")[16:32]`; reproduced bit-for-bit from POSIX sh and from a copy of the Go function.
- githubreceiver writes `cicd.pipeline.run.id` as an INT resource attribute; the program decision is a string. Normalise in a `transform`, or dashboards will see two types.
- The receiver also exports committer name and email (`vcs.ref.head.revision.author.*`) as resource attributes: drop them before export.
- GitLab has a built-in, Beta, all-tier CI telemetry export (`GITLAB_OBSERVABILITY_EXPORT`) whose OTLP endpoint is unauthenticated until you opt into bearer enforcement ([GitLab docs](https://docs.gitlab.com/operations/observability/ci_cd/)).
- Backend quirks that bite producers: Datadog's OTLP metrics intake accepts only delta; Sentry drops span events and only partly supports links; Datadog traces intake refuses gRPC; Buildkite's notification service takes http/protobuf only and needs an internet-reachable endpoint.

## Findings

### 1. Core, contrib or a custom OCB build

- The core `otelcol` manifest at the releases repo lists, among others: receivers `otlp`, `filelog`, `hostmetrics`, `kafka`, `prometheus`; exporters `otlp_grpc`/`otlp_http`, `file`, `kafka`, `prometheus`, `prometheusremotewrite`, `debug`; processors `batch`, `queue_batch`, `memory_limiter`, `transform`, `filter`, `probabilistic_sampler`, `resourcedetection`; no `file_storage`, no `redaction`, no `tail_sampling`, no auth extension ([core manifest](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-releases/main/distributions/otelcol/manifest.yaml)).
- The contrib manifest holds 256 `gomod` entries at v0.166.0, including every component this document uses ([contrib manifest](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-releases/main/distributions/otelcol-contrib/manifest.yaml)). The local image is 529 MB against 234 MB for core (`docker images`).
- Decision rule: use contrib for a first deployment or a CI gateway; build with OCB (the builder consuming a manifest like the ones above) when the image must carry only the 8 to 12 components you run, for size or supply-chain reasons. A core distribution cannot run the persistent queue, so it is a forwarder only.
- Component names read from the running binary (`docker run otel/opentelemetry-collector-contrib:0.166.0 components`, saved to `scratch/collector-and-backends/exp/components-0.166.0.yaml`): exporters `otlp_grpc`, `otlp_http`, `file`; processors `memory_limiter`, `batch`, `queue_batch`, `redaction`, `transform`, `attributes`, `filter`, `tail_sampling`, `probabilistic_sampler`; extensions `file_storage`, `bearertokenauth`, `basic_auth`, `health_check`; receivers `github`, `gitlab`, `otlp`.

### 2. Versions and component stability, 2026-12

All read from the README status tables at the v0.166.0 tag unless noted. Stability is per signal.

| Component | Traces | Metrics | Logs | Source |
|---|---|---|---|---|
| `otlp` receiver, `otlp_http`/`otlp_grpc` exporters | stable | stable | stable | [otlpreceiver](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/receiver/otlpreceiver/README.md) |
| `memory_limiter` | beta | beta | beta | [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/processor/memorylimiterprocessor/README.md) |
| `batch` | beta in tag, deprecated on `main` (2026-11-24) | same | same | [tag](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/processor/batchprocessor/README.md), [main](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/main/processor/batchprocessor/README.md) |
| `queue_batch` | beta | beta | beta | [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/processor/queuebatchprocessor/README.md) |
| `transform` | beta | beta | beta | [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/transformprocessor/README.md) |
| `attributes` | beta | beta | beta | [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/attributesprocessor/README.md) |
| `filter` | alpha | alpha | alpha | [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/filterprocessor/README.md) |
| `redaction` | beta | alpha | alpha | [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/redactionprocessor/README.md) |
| `tail_sampling` | beta | n/a | n/a | [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/tailsamplingprocessor/README.md) |
| `probabilistic_sampler` | beta | n/a | alpha | [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/probabilisticsamplerprocessor/README.md) |
| `file` exporter | alpha | alpha | alpha | [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/exporter/fileexporter/README.md) |
| `file_storage`, `bearertokenauth`, `basic_auth`, `oidc` extensions | beta | beta | beta | READMEs under `extension/` in the same tag |
| `github` receiver | alpha | alpha | n/a | [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/README.md) |
| `gitlab` receiver | alpha | n/a | n/a | [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/gitlabreceiver/README.md) |

- The `profiles` signal is `alpha` or `development` everywhere; do not build a profile pipeline on it yet.
- Redaction is only beta for traces: for metrics and logs an upgrade can change behaviour; pin the tag.
- Batching migration, dated: the `batch` processor is deprecated; exporter-level batching "becomes enabled by default in most exporters in release v0.171.0, planned for February 2027"; removal "planned for release v0.177.0 (May 2027)" ([blog](https://opentelemetry.io/blog/2026/collector-batching-migration/)). The blog adds that after the move "the queue holds smaller, unbatched requests", so raise `queue_size`.

### 3. The minimal safe pipeline, with the kill experiment

Config, validated and run on `otel/opentelemetry-collector-contrib:0.166.0` (`scratch/collector-and-backends/exp/gw-persist.yaml`):

```yaml
extensions:
  file_storage/queue:
    directory: /queue            # must be a persistent volume, not tmpfs
    create_directory: true
    timeout: 10s
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318  # loopback here; see section 7 for anything wider
processors:
  memory_limiter:                 # FIRST in every pipeline
    check_interval: 1s
    limit_mib: 400
    spike_limit_mib: 100
exporters:
  otlp_http/backend:
    endpoint: https://backend.example/otlp
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 5s
      max_elapsed_time: 0         # 0 = retry forever; default is 300s
    sending_queue:
      enabled: true
      storage: file_storage/queue # persistent; there is then NO in-memory queue
      sizer: items
      queue_size: 100000
      num_consumers: 4
      batch:                      # replaces the deprecated batch processor
        flush_timeout: 200ms
        min_size: 1000
        max_size: 5000
service:
  extensions: [file_storage/queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [otlp_http/backend]
```

(The experiment config binds `0.0.0.0` inside a private Docker network; the shipped example binds loopback.)

Defaults and semantics, each from the [exporterhelper README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/exporter/exporterhelper/README.md):

- `retry_on_failure`: `initial_interval` 5s, `max_interval` 30s, `max_elapsed_time` 300s (0 = never stop), `multiplier` 1.5.
- `sending_queue`: `enabled` true, `num_consumers` 10, `sizer` `requests`, `queue_size` 1000, `block_on_overflow` false, `wait_for_result` false. With `storage` set "there is no in-memory queue".
- `sending_queue.batch` is off unless you write `batch: {}`; defaults `flush_timeout` 200ms, `min_size` 8192, `max_size` 0. At startup the Collector warns if the same pipeline has both a `batch` processor and queue batching.
- `timeout` per attempt defaults to 5s.
- The memory limiter refuses data with a non-permanent error when above the soft limit; "data will be permanently lost if the component preceding the memory limiter ... does not correctly retry"; incoming data can consume memory before the limiter sees it, especially on non-OTLP receivers ([memory_limiter README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/processor/memorylimiterprocessor/README.md)).
- `file_storage`: `fsync` forces a sync after each write (integrity versus throughput), `recreate` renames a corrupted bbolt file and starts fresh, so "may cause data duplication or loss"; ephemeral directories lose state when a container or pod is recreated ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/extension/storage/filestorage/README.md)).

Experiment (command: `sh scratch/collector-and-backends/exp/persist.sh gw-persist.yaml persist 1000`; output `exp/out-persist.txt`). Sequence: gateway up, sink down, telemetrygen sends 1,000 traces of 2 spans, `docker kill` the gateway, restart it on the same queue directory, start the sink, wait 20 s, count unique span ids in the sink's file exporter output.

```text
[persist] sink down, after send: otelcol_exporter_queue_capacity 100000 otelcol_exporter_queue_size 2000
[persist] SIGKILL gateway; queue dir bytes: 524288
[persist] gateway restarted, queue: otelcol_exporter_queue_capacity 100000 otelcol_exporter_queue_size 2000
[persist] after sink up + 20s: unique spans in sink = 2000 unique (2000 total) (sent 2000 expected)
[persist] queue: ... otelcol_exporter_queue_size 0
```

Control, the same config without `storage:` (`exp/gw-memory.yaml`, output `exp/out-memory.txt`): queue size 2000 before the kill, 0 after the restart, **0 of 2000** spans reached the sink. This agrees with the wave-1 measurement of 10,000 spans in [delivery-and-loss](../telemetry-runtime/delivery-and-loss.md) and adds that the result holds with queue batching enabled and with the `items` sizer. No duplicates appeared in the clean-kill run; duplicates remain possible if a request was in flight at the kill, so dedup stays the consumer's job.

Validation traps found while writing the configs (exact messages from `validate`/startup):

```text
exporters::otlp_http/backend::sending_queue: `min_size` must be less than or equal to `queue_size`
exporters::otlp_http/backend::retry_on_failure: 'max_elapsed_time' must not be less than 'max_interval'
```

The second means `max_elapsed_time: 0` (forever) is fine but `1s` with `max_interval: 5s` is not.

### 4. Queue sizing numbers

- Unit matters. Default queue: 1,000 requests. One-span requests need one slot per span (wave 1: 10,000 single-span requests against a dead backend, 1,000 accepted, 9,000 refused with 503). With `sizer: items` the same queue counts spans: measured here, 1,000 two-span traces put `queue_size` at 2,000 of 100,000.
- Overflow is visible, not silent: with `queue_size: 300` items and a dead backend, 1,000 of 1,400 offered spans were accepted and 400 refused (`otelcol_receiver_refused_spans` 400, `otelcol_exporter_enqueue_failed_spans` 400); the 1,000 accepted spans later failed after the retry budget (`otelcol_exporter_send_failed_spans` 1000) and the log said `Exporting failed. Dropping data.` (`exp/out-metrics.txt`).
- Sizing rule, from the migration post: the queue should hold "at least enough data to keep `num_consumers` busy, plus extra room to ride out intermittent export failures"; with `sizer: items` the post's example is `queue_size: 100_000`, `num_consumers: 10`, `min_size: 5_000`. A bytes sizer is the most expensive ([blog](https://opentelemetry.io/blog/2026/collector-batching-migration/)).
- Disk bound: the persistent queue is bounded by `queue_size`, not by bytes of disk; when storage cannot accept more, new data is dropped and counted in `otelcol_exporter_enqueue_failed_*` ([exporterhelper](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/exporter/exporterhelper/README.md)). Budget disk as `queue_size` times typical item bytes; the measured 2,000 spans occupied 524,288 bytes of queue file (bbolt grows in blocks, so treat it as an upper bound per run, not a per-span cost).
- Collector `retry_on_failure` and an SDK exporter retry are separate budgets: the SDK's total stays within its 10 s exporter timeout (see wave 1), the Collector's can run minutes to forever. Do not stack an unbounded Collector retry behind a CI job that waits on the SDK.

### 5. Allow-list export and PII dropping, with the canary experiment

Documented behaviour ([redaction README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/redactionprocessor/README.md)): `allowed_keys` is "designed to fail closed"; empty list removes all attributes; `blocked_key_patterns` mask values of matching keys; `blocked_values` are regexes applied to values of ALLOWED keys; `summary` is `debug`, `info` or `silent`; the README says it is "one line of defence rather than the only compliance measure".

Canary experiment (`exp/redact.sh`, configs `exp/redact-a.yaml` and `exp/redact-b.yaml`, outputs `exp/out-redact-a.txt`, `exp/out-redact-b.txt`). One span plus a resource are sent with these canaries:

| Where | Key | Value |
|---|---|---|
| resource | `vcs.ref.head.revision.author.email` | `alice.canary@example.com` |
| resource | `host.name` | `canary-host` |
| resource | `cicd.pipeline.run.id` | `12345` (should survive) |
| span | `user.email` | `bob.canary@example.com` (key not allowed) |
| span | `note` (allowed key) | `mail carol.canary@example.com now` |
| span | `description` (allowed key) | `token ghp_` + 36 chars |
| span | `auth.token` | `s3cr3t-canary` |
| span | `cwd` | `/home/canaryuser/project` |
| span | `tool.command` | `ocx install` (should survive) |

Run A, `redaction` alone with `allowed_keys` and `summary: info`:

```text
RESOURCE {'cicd.pipeline.run.id': '12345', 'redaction.redacted.count': '3'}
SPAN okey-dokey-0 {'tool.command': 'ocx install', 'note': 'mail **** now', 'description': 'token ****', 'redaction.redacted.count': '5', 'redaction.masked.count': '2'}
```

Observed: no canary string reached the output, values inside allowed keys were masked in place, **the resource attributes were filtered too, so `service.name` was dropped** (it was not on the list), and `summary: info` added counter attributes to the resource and to every span.

Run B adds a `transform` that keeps only wanted resource keys, then `redaction` with `summary: silent` and `service.name` allowed:

```yaml
processors:
  transform/resource:
    error_mode: ignore
    trace_statements:
      - context: resource
        statements:
          - keep_matching_keys(attributes, "^(service\\.name|service\\.namespace|cicd\\..*|vcs\\.(provider|repository)\\.name|ocx\\..*)$")
```

```text
RESOURCE {'cicd.pipeline.run.id': '12345', 'service.name': 'ocx'}
SPAN okey-dokey-0 {'note': 'mail **** now', 'description': 'token ****', 'tool.command': 'ocx install'}
```

Wrong versus right:

```yaml
# WRONG: OTTL string literal needs the backslash escaped; the Collector refuses to start.
- keep_matching_keys(attributes, "^(service\.name)$")
#   statement failed to parse ... invalid quoted string
# RIGHT:
- keep_matching_keys(attributes, "^(service\\.name)$")
```

```yaml
# WRONG for an export allow-list: service.name is not allowed, so the backend sees unknown_service
redaction: { allow_all_keys: false, allowed_keys: [tool.command] }
# RIGHT: list the resource identity keys you need
redaction: { allow_all_keys: false, allowed_keys: [service.name, service.namespace, cicd.pipeline.run.id, tool.command] }
```

Other facts: `attributes` processor (beta) can `delete`/`hash`/`update` by key or regex on span attributes only; `filter` is alpha and drops whole items; both are cheaper to reason about than regex on values. Order matters: put the resource `transform` and `redaction` before any exporter that leaves the trust boundary, and after `memory_limiter`. The processor cannot see data it never receives: a canary test belongs in CI for the Collector config (send the canaries above, assert none appear in the file exporter output).

### 6. Sampling: tail_sampling and probabilistic_sampler

- `tail_sampling` (beta, traces) defaults: `decision_wait` 30s, `num_traces` 50,000, `block_on_overflow` false (oldest traces are evicted), `expected_new_traces_per_sec` 0, `decision_cache` sizes 0, `maximum_trace_size_bytes` unset; a new `sampling_strategy` has `trace-complete` (default) and `span-ingest` ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/tailsamplingprocessor/README.md)).
- It needs every span of a trace on one instance, so a fleet needs trace-id-keyed routing in front (the delivery-topology dive owns the topology). For one gateway it works as is. For short CI traces set `decision_wait` just above the longest expected job, not 30s of idle waiting on every trace; a process that is killed late can still miss the window.
- `probabilistic_sampler` (beta traces, alpha logs) has three modes; the default `hash_seed` mode uses 14 bits and `hash_seed` defaults to 0, `proportional` and `equalizing` use 56-bit thresholds, default `sampling_precision` 4 ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/probabilisticsamplerprocessor/README.md)). A derived (hash) trace id qualifies as random under the W3C rule (wave 1 measured 0.496 to 0.501 sampled at 50 percent), so `probabilistic_sampler` at the Collector is the single downsample point recommended by [ci-run-identity](../telemetry-correlation/ci-run-identity.md).
- Place any sampler before the batching/queue stage and after `memory_limiter`; the batch README says batching "should happen after any data drops such as sampling".

### 7. Authentication and exposure

- The OTLP receiver defaults to localhost; the configuration docs' examples use `0.0.0.0` "as a convenience" and say most HTTP or gRPC receivers "can be protected using the Collector's authentication mechanism" via an extension named under `receiver.<protocol>.auth` ([configuration](https://opentelemetry.io/docs/collector/configuration/)).
- Surprises on other products: Alloy's `otelcol.receiver.otlp` defaults to `0.0.0.0:4317` and `0.0.0.0:4318`, `max_recv_msg_size` 4MiB, no auth unless `auth =` is set ([Alloy](https://grafana.com/docs/alloy/latest/reference/components/otelcol/otelcol.receiver.otlp/)); Datadog's docs bind `0.0.0.0` in examples and recommend `localhost` for local deployments ([Agent OTLP](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/)); Tempo's distributor receivers default to `localhost:4317`/`4318` ([Tempo](https://grafana.com/docs/tempo/latest/configuration/)); GitLab's Observability OTLP endpoint "accepts telemetry without authentication" by default ([GitLab](https://docs.gitlab.com/operations/observability/ci_cd/)).
- Server-side options in contrib v0.166.0: `bearertokenauth` (`scheme` default `Bearer`, `token`, `tokens` list, `filename` token file, `wait_for_token_file`; if `token` and `filename` are both set `token` is ignored) ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/extension/bearertokenauthextension/README.md)); `basic_auth` (server: `htpasswd.file`/`inline`/`secret_provider`; client: `client_auth` with `username_file`/`password_file` that are "watched for changes", so credentials rotate without restart) ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/extension/basicauthextension/README.md)); `oidc` (JWT verification against `issuer_url`, `audience`) ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/extension/oidcauthextension/README.md)).
- Choose: a CI gateway shared across repos uses `oidc` with the GitHub or GitLab OIDC issuer so there is no long-lived secret; a single-tenant gateway uses `bearertokenauth` with a token file mounted as a secret. Static tokens in a repository variable are the weakest option; never put a vendor key in a job env that child processes inherit.
- Do not expose 4317 or 4318 to the internet without TLS plus one of the above. Anything on a shared runner network counts as exposed.
- Auth-extension context is not propagated through a persistent queue ([exporterhelper](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/exporter/exporterhelper/README.md)): per-tenant routing keyed on request headers must happen before the queue (partition by `batch.partition.metadata_keys`, or route to per-tenant exporters), not after.

### 8. Self-telemetry to alert on (measured names)

Configuration (syntax current in v0.166.0; `service::telemetry::metrics::address` has been ignored since v0.123.0) ([internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)):

```yaml
service:
  telemetry:
    metrics:
      level: detailed          # default is normal; detailed adds the *_size histograms
      readers:
        - pull:
            exporter:
              prometheus: { host: 127.0.0.1, port: 8888 }
```

Names measured on the Prometheus endpoint of v0.166.0 during the overflow run (`exp/out-metrics.txt`); the doc page lists the same names but states no stability labels:

| Signal | Measured series | Alert when |
|---|---|---|
| Receiver refused | `otelcol_receiver_refused_spans` (and `_metric_points`, `_log_records`) | rate above 0 for 5 minutes: clients are being told 503 or 429 |
| Exporter send failed | `otelcol_exporter_send_failed_spans` | rate above 0 sustained beyond the retry window; retries may still recover it |
| Enqueue failed | `otelcol_exporter_enqueue_failed_spans` | any increase: data refused BEFORE the retry logic, so it never retries |
| Queue fill | `otelcol_exporter_queue_size` / `otelcol_exporter_queue_capacity` | above 0.8 for 10 minutes |
| Memory limiter | `otelcol_processor_memory_limiter_accepted_spans` was present; the refused counterpart did not move in this run | UNVERIFIED name for refused; check the series list after forcing the limiter |
| Flow check | `otelcol_receiver_accepted_spans` vs `otelcol_processor_outgoing_items` | gap over a window, allowing for sampling |
| Process | `otelcol_process_memory_rss` | near `limit_mib` |

- Measured: **no `_total` suffix** on any counter in this version's Prometheus output (`otelcol_exporter_send_failed_spans`, not `..._total`). Queries copied from older posts with `_total` return nothing. Re-measure after a Collector upgrade.
- The docs say a send-failed count "doesn't necessarily mean data loss because of retries", and recommend alerting on missing telemetry from the Collector itself through a path that still reports when the pipeline fails ([internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)): scrape `:8888` from a separate system, not through the pipeline it measures.
- The `queue_batch`/exporterhelper partition cache has its own pair, `otelcol_exporter_queue_batch_partition_cache_size` and `_capacity`, when `batch.partition` is used.

### 9. File exporter and the analysis hand-off

- The `file` exporter (alpha) writes newline-delimited OTLP JSON by default (`format: json`; `proto` is the other value), optional `rotation` (`max_megabytes` default 100, `max_days` retention only, `localtime` default false), `append: true` cannot be combined with `rotation`, `compression` supports `zstd` only ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/exporter/fileexporter/README.md)). The `otlpjsonfile` receiver reads back only uncompressed JSON.
- A grep of the contrib manifest and the component READMEs for `parquet` finds nothing at v0.166.0: UNVERIFIED that a Parquet-writing component exists elsewhere; treat Parquet as a conversion step after the JSON files land (the analysis dive owns that), not a Collector feature.
- Hand-off recipe that the experiments used: CI gateway writes `spans.jsonl` rotated at 100 MB, the job uploads the file as an artifact, the analysis tool reads OTLP-JSON lines. The count script `exp/count.py` is the minimal reader (it counts unique `spanId`s; the unique count equals the total in the persist run, which is the duplicate check).
- Keep a file exporter in the SAME pipeline as the network exporter only if both go through the same redaction; a file exporter placed before redaction writes the raw canaries to disk.

### 10. githubreceiver at v0.166.0

All from the tag v0.166.0: [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/README.md), [metadata.yaml](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/metadata.yaml), [trace_event_handling.go](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/trace_event_handling.go), [model.go](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/model.go).

- Stability: alpha for traces and metrics; semconv version 1.43.0; codeowners "seeking new".
- Feature gate `receiver.githubreceiver.UseCheckRunID`, stage `beta`, from v0.151.0, so ON by default; disable with `--feature-gates=-receiver.githubreceiver.UseCheckRunID` to get the legacy job-name scheme. While on, "payloads missing a check_run_id are rejected" and duplicate step names in one job share a span id (WARN logged). So the gate IS gated but default-on; there is no flag needed to enable it.
- Id derivation, exact (source lines `newTraceID` and `newParentSpanID`): `sha256(fmt.Sprintf("%d%dt", runID, runAttempt))` hex first 32 chars is the trace id; `sha256("%d%ds")` hex chars `[16:32]` is the root span id; job span `sha256("%d-j", check_run_id)[16:32]`; queue `"%d-q"`; step `"%d-%s-s"` with the raw step name. README table matches the code. This confirms the formula quoted in [ci-run-identity](../telemetry-correlation/ci-run-identity.md) §3 (scout conflict 5) and its caveat that no separator separates run id and attempt.
- Rerun: when `PreviousAttemptURL` is set and attempt is above 1, the root span gets a link with the previous attempt's trace id (and no span id); see `createRootSpan`.
- In-runner reproduction: `${{ job.check_run_id }}` exists in the job context ("The check run ID of the current job", [contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)) but it is not an environment variable; the README ships the shell helper `otel_github_traceparent`.
- NEW finding, `model.go` `getWorkflowRunAttrs`: the receiver puts `cicd.pipeline.run.id` on the RESOURCE as an INT (`attrs.PutInt(...CICDPipelineRunIDKey, run.GetID())`), plus `cicd.pipeline.name`, `cicd.pipeline.run.url.full`, `cicd.pipeline.run.sender.login`, `vcs.ref.head.revision` and the committer's name and email as `vcs.ref.head.revision.author.name` and `.email`. The registry type is string and the program decision is string. The run attempt is never an attribute; only `cicd.pipeline.run.previous_attempt.url.full` exists. This resolves the UNVERIFIED in ci-run-identity §3: it does write the run id.
- Transform to normalise and drop (untested apart from the OTTL syntax pattern proven in section 5):

```yaml
transform/gh:
  trace_statements:
    - context: resource
      statements:
        - set(attributes["cicd.pipeline.run.id"], Str(attributes["cicd.pipeline.run.id"])) where attributes["cicd.pipeline.run.id"] != nil
        - delete_key(attributes, "vcs.ref.head.revision.author.email")
        - delete_key(attributes, "vcs.ref.head.revision.author.name")
        - delete_key(attributes, "cicd.pipeline.run.sender.login")
```

- Webhook settings: `endpoint` default `localhost:8080`, `path` default `/events`, `health_path` `/health`, `secret` (validates payloads), `required_headers`, `service_name`, `include_span_events` default false (raw payload 5 to 50 KB per event). The README: "Ensure your WebHook endpoint is secured with a secret and a Web Application Firewall". Subscribe the GitHub App to `workflow_run` and `workflow_job`. `service.name` precedence: webhook `service_name`, repository custom property `service_name`, repository name, `unknown_service`.
- Scout conflict 6 (CNCF article date) is settled in ci-run-identity §3; not re-fetched here.

### 11. gitlabreceiver at v0.166.0

- Alpha, traces only; webhook receiver for the `pipeline` event; no manual instrumentation inside jobs is supported ("you cannot manually instrument code within your pipeline"), child and multi-project pipelines are not supported yet ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/gitlabreceiver/README.md)).
- Trace id `sha256("%dt%s", pipelineID, finishedAt)` first 32 hex chars (source `newTraceID`: `fmt.Sprintf("%dt%s", pipelineID, finishedAt)`), pipeline span id from `pipelineID+finishedAt`, stage span id from `pipelineID+stageName+startedAt`, job span id from `jobID+startedAt` ([source](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/gitlabreceiver/traces_event_handling.go)). `finishedAt` exists only after completion, so no in-flight process can pre-compute it; this matches the ci-run-identity decision that GitLab ids are minted and carried.
- GitLab's own built-in export (Beta, Free, Premium and Ultimate) is the alternative: see rows TEL-F59 to TEL-F62 and section 14.

### 12. Closing-job recipe, run locally

When no receiver is deployed, one extra job at the end of a GitHub workflow can emit the root span for the attempt with the receiver's ids, so step-level spans emitted with the README helper (and every `TRACEPARENT`-aware tool) already share the trace. Script: `scratch/collector-and-backends/exp/close-run.sh` (POSIX sh, `sha256sum`, GNU `date`, `curl`). Test driver: `exp/close-run-test.sh`; output `exp/out-close-run.txt`.

Workflow wiring (not executed here, only its shell part was):

```yaml
close-run-span:
  needs: [build, test]            # every job that should be inside the span
  if: ${{ always() }}             # also on failure and cancellation
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v4   # pin by SHA in real use
    - env:
        GH_TOKEN: ${{ github.token }}
        RUN_RESULT: ${{ contains(needs.*.result, 'failure') && 'failure' || (contains(needs.*.result, 'cancelled') && 'cancelled' || 'success') }}
        OTLP_BASE: ${{ vars.OTLP_GATEWAY }}   # a gateway URL, not a vendor key
      run: |
        export RUN_STARTED_AT=$(gh api "repos/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID/attempts/$GITHUB_RUN_ATTEMPT" --jq .run_started_at)
        sh .github/close-run.sh
```

The field name `run_started_at` was confirmed on a live public run (`GET /repos/open-telemetry/opentelemetry-collector/actions/runs?per_page=1` returned `run_started_at`, `run_attempt`, `previous_attempt_url`). The `github` context has no run start time (the contexts page lists none), hence the API call.

Core of the script:

```sh
hash() { printf '%s' "$1" | sha256sum | cut -c"$2"; }
TRACE_ID=$(hash "${GITHUB_RUN_ID}${GITHUB_RUN_ATTEMPT}t" 1-32)
SPAN_ID=$(hash  "${GITHUB_RUN_ID}${GITHUB_RUN_ATTEMPT}s" 17-32)
# attempt > 1: link to attempt N-1 (trace id AND span id, derived the same way)
curl -sS --retry 2 --max-time 10 -H 'content-type: application/json' -d "$BODY" "$OTLP_BASE/v1/traces" \
  || echo "::warning::run span not delivered"      # telemetry never fails the build
```

Local run, fake env (`GITHUB_RUN_ID=9876543210`, attempts 1 and 2, `RUN_STARTED_AT=2026-12-04T00:00:00Z`) against the contrib Collector with the `file` exporter, compared with a Go program holding a verbatim copy of `newTraceID` and `newParentSpanID`:

```text
otlp http 200
trace_id=416fc0ce6d61cb128b288e983f594864 span_id=00e6b232dd4f2fd7
go    : trace_id=416fc0ce6d61cb128b288e983f594864 span_id=00e6b232dd4f2fd7
otlp http 200
trace_id=8a2c36946160dc1c6273465677d1ebe2 span_id=a09471d4f6147eec
go    : trace_id=8a2c36946160dc1c6273465677d1ebe2 span_id=a09471d4f6147eec
stored: 416fc0ce... 00e6b232... ci status {'code': 2} links None {'cicd.pipeline.run.id': '9876543210', 'example.ci.run.attempt': '1', ...}
stored: 8a2c3694... a09471d4... ci status {'code': 1} links [{'traceId': '416fc0ce...', 'spanId': '00e6b232...'}] {... 'example.ci.run.attempt': '2' ...}
```

Choices to flag: the run id is a string attribute (the program decision, unlike the receiver's int); the attempt attribute is a project extension (`example.ci.run.attempt` stands for `<reverse-domain>.ci.run.attempt`); the link carries a span id as well, which the receiver leaves empty; status maps `cancelled` to ERROR (decide per team); end time is "now", so a long queue between the last job and the closing job inflates the root. If the receiver is later deployed, run only one of the two: both derive the same ids, so a second root with the same span id would duplicate it.

### 13. Backend fact table

Catalog facts format (columns as in `skills/*/references/facts.md`, for example [marketing-measurement facts](../../../skills/marketing-measurement/references/facts.md)). `verified` is the fetch date; `source_date` is `none` where the page carries no date; `expect` is text a refresh script can look for at the URL. Rows marked UNVERIFIED carry no value. Row ids are provisional (`TEL-F`); the authoring pass assigns final ones.

| id | platform | fact | value | url | source_date | verified | refresh_days | provenance | expect |
|---|---|---|---|---|---|---|---|---|---|
| TEL-F01 | grafana-cloud | OTLP endpoint shape | https://otlp-gateway-REGION.grafana.net/otlp (host varies by stack creation date) | https://grafana.com/docs/grafana-cloud/send-data/otlp/send-data-otlp/ | none | 2026-12-04 | 180 | platform | otlp-gateway |
| TEL-F02 | grafana-cloud | Auth and signal paths | credentials from the stack OpenTelemetry tile in OTEL_EXPORTER_OTLP_HEADERS; SDK appends /v1/traces, /v1/metrics, /v1/logs to the base; Python needs Basic%20 | https://grafana.com/docs/grafana-cloud/send-data/otlp/send-data-otlp/ | none | 2026-12-04 | 180 | platform | Basic%20 |
| TEL-F03 | grafana-cloud | Protocols documented | OTLP over HTTP; gRPC and http/json not mentioned on the page | https://grafana.com/docs/grafana-cloud/send-data/otlp/send-data-otlp/ | none | 2026-12-04 | 180 | platform | OTLP data over HTTP |
| TEL-F04 | grafana-cloud | Metric attribute limits | max 40 resource attributes and 40 metric attributes; names 2048 bytes; values truncated at 2048 bytes | https://grafana.com/docs/grafana-cloud/send-data/otlp/otlp-format-considerations/ | none | 2026-12-04 | 90 | platform | 40 |
| TEL-F05 | grafana-cloud | Trace limits | attribute name 1024 bytes, value 2048 bytes; 5 MB per trace; ingest 15 MB/s with burst 20 MB/s | https://grafana.com/docs/grafana-cloud/send-data/otlp/otlp-format-considerations/ | none | 2026-12-04 | 90 | platform | 5 MB |
| TEL-F06 | grafana-cloud | Log limits | up to 15 resource attributes promoted to labels; 128 structured-metadata attributes, 64 KB total; line 256 KB | https://grafana.com/docs/grafana-cloud/send-data/otlp/otlp-format-considerations/ | none | 2026-12-04 | 90 | platform | 256 kilobytes |
| TEL-F07 | grafana-cloud | Name translation | dots and dashes in metric and label names become underscores; monotonic sums get _total; unit suffix added (By becomes _bytes) | https://grafana.com/docs/grafana-cloud/send-data/otlp/otlp-format-considerations/ | none | 2026-12-04 | 180 | platform | _total |
| TEL-F08 | grafana-cloud | Resource to metric labels | service.namespace/service.name maps to job, service.instance.id to instance; other resource attributes go to target_info | https://grafana.com/docs/grafana-cloud/send-data/otlp/otlp-format-considerations/ | none | 2026-12-04 | 180 | platform | target_info |
| TEL-F09 | grafana-cloud | Free tier metrics | 10k active series per month, 14 days retention | https://grafana.com/pricing/ | none | 2026-12-04 | 60 | platform | 10k active series |
| TEL-F10 | grafana-cloud | Free tier logs | 50 GB ingested per month, 14 days retention | https://grafana.com/pricing/ | none | 2026-12-04 | 60 | platform | 50 GB |
| TEL-F11 | grafana-cloud | Free tier traces | 50 GB ingested per month, 14 days retention; 3 active users | https://grafana.com/pricing/ | none | 2026-12-04 | 60 | platform | 3 active users |
| TEL-F12 | grafana-cloud | Pricing unit, logs and traces | per GB: processing 0.05 + write 0.40 + retention 0.10 USD (Pro, starting rates) | https://grafana.com/pricing/ | none | 2026-12-04 | 60 | platform | 0.400 |
| TEL-F13 | grafana-cloud | Pricing unit, metrics | per 1k active series from 6.50 USD; platform fee 19 USD/month includes 10k series | https://grafana.com/pricing/ | none | 2026-12-04 | 60 | platform | 6.50 |
| TEL-F14 | tempo | OTLP receiver defaults | distributor gRPC localhost:4317 and HTTP localhost:4318, localhost only unless set | https://grafana.com/docs/tempo/latest/configuration/ | none | 2026-12-04 | 180 | platform | localhost:4317 |
| TEL-F15 | tempo | Attribute truncation | max_attribute_bytes default 2048; longer keys and values truncated; 0 disables | https://grafana.com/docs/tempo/latest/configuration/ | none | 2026-12-04 | 90 | platform | max_attribute_bytes |
| TEL-F16 | tempo | Trace size and ingest defaults | max_bytes_per_trace 5 MB; rate_limit_bytes 30 MB and burst_size_bytes 30 MB, rate_strategy local | https://grafana.com/docs/tempo/latest/configuration/ | none | 2026-12-04 | 90 | platform | 5000000 |
| TEL-F17 | tempo | Block retention | block_retention 336h (14 days) | https://grafana.com/docs/tempo/latest/configuration/ | none | 2026-12-04 | 90 | platform | 336h |
| TEL-F18 | tempo | Span link and event limits | not documented on the configuration page; UNVERIFIED | https://grafana.com/docs/tempo/latest/configuration/ | none | 2026-12-04 | 90 | platform | links |
| TEL-F19 | mimir | OTLP ingest | endpoint path /otlp, native OTLP over HTTP; gRPC not mentioned; Basic auth via basicauth extension | https://grafana.com/docs/mimir/latest/configure/configure-otel-collector/ | none | 2026-12-04 | 180 | platform | /otlp |
| TEL-F20 | mimir | Exponential histograms | rejected by default; enable native histogram ingestion first, then converted to Prometheus native histograms | https://grafana.com/docs/mimir/latest/configure/configure-otel-collector/ | none | 2026-12-04 | 90 | platform | rejected by default |
| TEL-F21 | mimir | Resource attribute promotion | -distributor.otel-promote-resource-attributes (experimental); others kept in target_info; delta temporality not mentioned on the page | https://grafana.com/docs/mimir/latest/configure/configure-otel-collector/ | none | 2026-12-04 | 90 | platform | otel-promote-resource-attributes |
| TEL-F22 | loki | OTLP ingest | http://LOKI/otlp via the OTLP HTTP exporter; native HTTP only, gRPC not mentioned | https://grafana.com/docs/loki/latest/send-data/otel/ | none | 2026-12-04 | 180 | platform | /otlp |
| TEL-F23 | loki | Default index labels from resource attributes | 17: cloud.availability_zone, cloud.region, container.name, deployment.environment.name, k8s.* (cluster, container, cronjob, daemonset, deployment, job, namespace, pod, replicaset, statefulset), service.instance.id, service.name, service.namespace | https://grafana.com/docs/loki/latest/send-data/otel/ | none | 2026-12-04 | 90 | platform | service.instance.id |
| TEL-F24 | loki | Per-line limits | max_structured_metadata_size 64KB, max_structured_metadata_entries_count 128, max_line_size 256KB (max_line_size_truncate to truncate); violations answer HTTP 400 | https://grafana.com/docs/loki/latest/send-data/otel/ | none | 2026-12-04 | 90 | platform | max_line_size |
| TEL-F25 | prometheus | Enable OTLP receiver | flag --web.enable-otlp-receiver; path /api/v1/otlp/v1/metrics; HTTP only, protocol http/protobuf | https://prometheus.io/docs/guides/opentelemetry/ | none | 2026-12-04 | 180 | platform | --web.enable-otlp-receiver |
| TEL-F26 | prometheus | Delta temporality | experimental, feature flag otlp-deltatocumulative embeds the contrib delta-to-cumulative processor | https://prometheus.io/docs/guides/opentelemetry/ | none | 2026-12-04 | 60 | platform | otlp-deltatocumulative |
| TEL-F27 | prometheus | Resource attribute promotion | promote_resource_attributes under otlp:, none promoted by default | https://prometheus.io/docs/guides/opentelemetry/ | none | 2026-12-04 | 180 | platform | promote_resource_attributes |
| TEL-F28 | prometheus | Name translation default | otlp.translation_strategy default UnderscoreEscapingWithSuffixes; NoUTF8EscapingWithSuffixes and NoTranslation need UTF-8 support | https://prometheus.io/docs/guides/opentelemetry/ | none | 2026-12-04 | 90 | platform | UnderscoreEscapingWithSuffixes |
| TEL-F29 | prometheus | Out-of-order window | storage.tsdb.out_of_order_time_window 30m suggested for batching collectors and replicas | https://prometheus.io/docs/guides/opentelemetry/ | none | 2026-12-04 | 180 | platform | out_of_order_time_window |
| TEL-F30 | alloy | OTLP receiver defaults | otelcol.receiver.otlp binds 0.0.0.0:4317 (gRPC) and 0.0.0.0:4318 (HTTP); max_recv_msg_size 4MiB; auth optional | https://grafana.com/docs/alloy/latest/reference/components/otelcol/otelcol.receiver.otlp/ | none | 2026-12-04 | 90 | platform | 0.0.0.0:4317 |
| TEL-F31 | jaeger | v2 architecture | Jaeger v2 built on the OpenTelemetry Collector framework, released November 2024; page lists 2.23 as latest | https://www.jaegertracing.io/docs/latest/ | 2026-12 | 2026-12-04 | 60 | platform | OpenTelemetry Collector |
| TEL-F32 | jaeger | OTLP ports | 4317 gRPC OTLP protobuf; 4318 HTTP /v1/traces OTLP protobuf or JSON | https://www.jaegertracing.io/docs/latest/architecture/apis/ | none | 2026-12-04 | 180 | platform | 4318 |
| TEL-F33 | jaeger | Legacy ports | 6831 and 6832 UDP legacy Thrift; 9411 Zipkin; docs mark some APIs deprecated for existing clients only | https://www.jaegertracing.io/docs/latest/architecture/apis/ | none | 2026-12-04 | 180 | platform | 6831 |
| TEL-F34 | honeycomb | OTLP endpoints | US https://api.honeycomb.io (gRPC api.honeycomb.io:443); EU https://api.eu1.honeycomb.io (gRPC api.eu1.honeycomb.io:443) | https://docs.honeycomb.io/send-data/opentelemetry/ | none | 2026-12-04 | 180 | platform | api.eu1.honeycomb.io |
| TEL-F35 | honeycomb | Auth header | x-honeycomb-team=API_KEY; Classic environments also need x-honeycomb-dataset | https://docs.honeycomb.io/send-data/opentelemetry/ | none | 2026-12-04 | 180 | platform | x-honeycomb-team |
| TEL-F36 | honeycomb | Protocols | gRPC, HTTP/protobuf and HTTP/JSON; signal paths /v1/traces, /v1/metrics, /v1/logs; per-signal endpoint variables need the path appended | https://docs.honeycomb.io/send-data/opentelemetry/ | none | 2026-12-04 | 180 | platform | HTTP/JSON |
| TEL-F37 | honeycomb | Pricing unit and tiers | events per month; Free 20M events plus 100M metrics data points; Pro from 150 USD per month for 50M events (up to 750M) | https://www.honeycomb.io/pricing | none | 2026-12-04 | 60 | platform | 20M |
| TEL-F38 | honeycomb | Attribute and payload limits | UNVERIFIED: the limits page URL returned 404 (docs.honeycomb.io/troubleshoot/product-limits/) | https://docs.honeycomb.io/troubleshoot/product-limits/ | none | 2026-12-04 | 30 | platform | limits |
| TEL-F39 | datadog | Direct OTLP intake payload limits | metrics 5.1 MiB, logs 5.1 MiB, traces 15 MiB uncompressed; larger answers HTTP 413 | https://docs.datadoghq.com/opentelemetry/setup/agentless/ | none | 2026-12-04 | 90 | platform | 15 MiB |
| TEL-F40 | datadog | Traces intake protocols and auth | http/protobuf and http/json; gRPC not supported; header dd-api-key; trace metrics only with compute_stats=true header | https://docs.datadoghq.com/opentelemetry/setup/agentless/traces/ | none | 2026-12-04 | 90 | platform | grpc is not supported |
| TEL-F41 | datadog | Metrics intake temporality | accepts only delta; cumulative (the SDK default) is rejected with an error; set OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta | https://docs.datadoghq.com/opentelemetry/setup/agentless/metrics/ | none | 2026-12-04 | 60 | platform | accepts only delta metrics |
| TEL-F42 | datadog | Metrics intake host and histograms | US1 host https://otlp.datadoghq.com/v1/metrics; since 2026-09-01 explicit and exponential histograms are stored natively with original buckets | https://docs.datadoghq.com/opentelemetry/setup/agentless/metrics/ | 2026-09-01 | 2026-12-04 | 60 | platform | otlp.datadoghq.com |
| TEL-F43 | datadog | Agent OTLP ingest | gRPC 4317 and HTTP 4318 via otlp_config.receiver.protocols.*.endpoint; traces and metrics on by default, logs off by default; Agent per host only, no cross-host | https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/ | none | 2026-12-04 | 90 | platform | logs ingestion is disabled |
| TEL-F44 | datadog | Pricing unit, logs | standard indexing 1.70 USD per million log events per month at 15-day retention (list price); APM OTLP ingest pricing not extracted | https://www.datadoghq.com/pricing/ | none | 2026-12-04 | 60 | platform | Per million log events |
| TEL-F45 | sentry | OTLP endpoint and auth | https://oORG.ingest.sentry.io/api/PROJECT/integration/otlp/v1/traces (and /v1/logs); header x-sentry-auth=sentry sentry_key=KEY | https://docs.sentry.io/concepts/otlp/direct/traces.md | none | 2026-12-04 | 90 | platform | x-sentry-auth |
| TEL-F46 | sentry | Span events | not supported: all span events are dropped at ingestion | https://docs.sentry.io/concepts/otlp/direct/traces.md | none | 2026-12-04 | 60 | platform | Span events are not supported |
| TEL-F47 | sentry | Span links and arrays | links partially supported: displayed in Trace View, not searchable, filterable or aggregable; array attributes likewise | https://docs.sentry.io/concepts/otlp/direct/traces.md | none | 2026-12-04 | 60 | platform | partially supported |
| TEL-F48 | sentry | Signals | traces and logs only; OTLP metrics not supported | https://docs.sentry.io/concepts/otlp/ | none | 2026-12-04 | 60 | platform | does not support OTLP metrics |
| TEL-F49 | sentry | Pricing page quotas | pricing table lists logs 5GB and tracing 5M spans in the first plan column and 0.50 USD per GB log overage in paid columns; column labels not captured in the fetched text | https://sentry.io/pricing/ | none | 2026-12-04 | 60 | platform | 5M spans |
| TEL-F50 | posthog | OTLP paths | /i/v1/logs, /i/v1/traces, /i/v1/metrics with the project token; Logs is OpenTelemetry-native | https://posthog.com/docs/logs/installation | none | 2026-12-04 | 90 | platform | /i/v1/logs |
| TEL-F51 | posthog | Logs pricing unit | per GB ingested: first 10 GB free, 0.25 USD per GB for 11 to 300 GB, 0.15 above 300 GB; dropped lines not billed | https://posthog.com/docs/logs/pricing | none | 2026-12-04 | 60 | platform | First 10 GB |
| TEL-F52 | posthog | Logs retention | 14 days default; custom retention 0.05 USD per GB per month kept | https://posthog.com/docs/logs/pricing | none | 2026-12-04 | 60 | platform | 14 days |
| TEL-F53 | github-actions | In-job check run id | job context has check_run_id (number), usable as ${{ job.check_run_id }}, not an environment variable | https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | none | 2026-12-04 | 90 | platform | check_run_id |
| TEL-F54 | github-actions | Run and attempt context | github.run_attempt starts at 1 and increments per re-run; github.run_number unchanged by re-runs | https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | none | 2026-12-04 | 180 | platform | run_attempt |
| TEL-F55 | github-actions | Matrix and time limits | matrix max 256 jobs per run; hosted job 6 hours; self-hosted job 5 days; queue 24 hours | https://docs.github.com/en/actions/reference/limits | none | 2026-12-04 | 90 | platform | 256 jobs |
| TEL-F56 | github-actions | Event rate limits | 1500 workflow-trigger events per 10 seconds per repository; 500 queued runs per 10 seconds | https://docs.github.com/en/actions/reference/limits | none | 2026-12-04 | 90 | platform | 1500 events |
| TEL-F57 | github-actions | REST API rate limit | 60 per hour unauthenticated; 5,000 per hour authenticated; 15,000 for apps on Enterprise Cloud | https://docs.github.com/en/actions/reference/limits | none | 2026-12-04 | 90 | platform | 5,000 requests per hour |
| TEL-F58 | github-actions | Run start time source | not in the github context; read run_started_at from the runs API (confirmed on a live public run) | https://api.github.com/repos/open-telemetry/opentelemetry-collector/actions/runs?per_page=1 | 2026-12-04 | 2026-12-04 | 365 | platform | run_started_at |
| TEL-F59 | gitlab | Built-in CI telemetry | Beta; tiers Free, Premium, Ultimate; GitLab.com and Self-Managed; enabled by CI/CD variable GITLAB_OBSERVABILITY_EXPORT = traces, metrics and or logs | https://docs.gitlab.com/operations/observability/ci_cd/ | none | 2026-12-04 | 30 | platform | GITLAB_OBSERVABILITY_EXPORT |
| TEL-F60 | gitlab | Endpoint auth default | OTLP endpoint accepts telemetry without authentication by default; optional bearer enforcement via GITLAB_OBSERVABILITY_TOKEN and the SIGNOZ-API-KEY API; expired token silently stops ingestion | https://docs.gitlab.com/operations/observability/ci_cd/ | none | 2026-12-04 | 30 | platform | without authentication |
| TEL-F61 | gitlab | Run identity attributes | cicd.pipeline.run.id as string, pipeline.id, job.id, cicd.pipeline.task.name; one resource span per pipeline with a pipeline span and one span per job or bridge | https://docs.gitlab.com/operations/observability/ci_cd/ | none | 2026-12-04 | 30 | platform | cicd.pipeline.run.id |
| TEL-F62 | gitlab | Personal data exported | pipeline.user.username, pipeline.commit.message, job.user.username and runner tags are exported as attributes; redact before any shared backend | https://docs.gitlab.com/operations/observability/ci_cd/ | none | 2026-12-04 | 30 | platform | pipeline.user.username |
| TEL-F63 | buildkite | Notification service | OpenTelemetry tracing notification service is an Enterprise plan feature on 2026 plans; legacy plans keep existing access; http/protobuf only; endpoint must be internet-reachable; service appends /v1/traces | https://buildkite.com/docs/pipelines/integrations/observability/opentelemetry | none | 2026-12-04 | 30 | platform | Enterprise plan feature |
| TEL-F64 | buildkite | Agent tracing | agent exports grpc by default or http/protobuf; v3 agents need --tracing-propagate-traceparent to join the build trace; a valid TRACEPARENT from a trigger step or API request is honoured | https://buildkite.com/docs/pipelines/integrations/observability/opentelemetry | none | 2026-12-04 | 30 | platform | tracing-propagate-traceparent |
| TEL-F65 | buildkite | Trace shape and retries | one trace id per build; spans build, build.stage, step, step.group, job; retry attributes buildkite.job.retries_count, retry_source.job_id and retry_type (manual or automatic) | https://buildkite.com/docs/pipelines/integrations/observability/opentelemetry | none | 2026-12-04 | 30 | platform | buildkite.job.retries_count |
| TEL-F66 | otel-collector | Current release | contrib v0.166.0 published 2026-11-24; core v0.166.0 published 2026-11-23 | https://github.com/open-telemetry/opentelemetry-collector-contrib/releases/latest | 2026-11-24 | 2026-12-04 | 30 | platform | v0.166.0 |
| TEL-F67 | otel-collector | Batch processor | deprecated (README on main, date 2026-11-24); exporter batching default-on in v0.171.0 (Feb 2027), removal in v0.177.0 (May 2027) | https://opentelemetry.io/blog/2026/collector-batching-migration/ | 2026-11 | 2026-12-04 | 30 | platform | v0.177.0 |
| TEL-F68 | otel-collector | githubreceiver | alpha (traces, metrics); gate receiver.githubreceiver.UseCheckRunID beta from v0.151.0 default on; semconv 1.43.0 | https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/metadata.yaml | 2026-11-24 | 2026-12-04 | 30 | platform | UseCheckRunID |
| TEL-F69 | otel-collector | gitlabreceiver | alpha (traces); child and multi-project pipelines unsupported; no in-job instrumentation | https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/gitlabreceiver/README.md | 2026-11-24 | 2026-12-04 | 30 | platform | Child and multi-project |
| TEL-F70 | otel-collector | Exporter component id | otlp_http and otlp_grpc are the names; otlphttp is a deprecated alias to be removed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/exporter/otlphttpexporter/README.md | 2026-11-23 | 2026-12-04 | 30 | platform | deprecated alias |

### 14. Backend quirks that change the producer

| Quirk | Backends | What the producer or Collector must do |
|---|---|---|
| Delta-only metrics | Datadog metrics intake (TEL-F41) | Set delta preference in the SDK or run `cumulativetodelta` in the Collector; short-lived CLIs already prefer delta in practice. |
| Cumulative-only (delta experimental) | Prometheus (TEL-F26), Mimir (delta not documented, TEL-F21) | Keep cumulative for these, or put a `deltatocumulative` step in front; do not send delta straight. |
| gRPC refused | Datadog traces intake (TEL-F40); Mimir, Loki, Prometheus and Grafana Cloud docs show HTTP only | Use `http/protobuf` as the portable default (matches the spec default). |
| Span events dropped | Sentry (TEL-F46) | Do not store exceptions or milestones only as span events when Sentry is a target; mirror to span attributes or logs. |
| Span links | Sentry partial (TEL-F47); Tempo limits undocumented (TEL-F18); Jaeger and Honeycomb link behaviour not verified in this dive | The rerun link of the run-identity design is best-effort display everywhere; never make analysis depend on link search. |
| Run id as int versus string | githubreceiver (section 10) versus GitLab export and the registry (TEL-F61) | Normalise to string in the gateway. |
| Personal data in CI-native export | GitLab (TEL-F62), githubreceiver author email (section 10) | Redaction runs in the gateway before the shared backend. |
| Unauthenticated default | GitLab endpoint (TEL-F60), Alloy bind (TEL-F30) | Enable enforcement; never rely on defaults. |
| Free-tier retention 14 days | Grafana Cloud (TEL-F09 to F11), PostHog (TEL-F52) | Keep the analysis hand-off (section 9); the backend is not the system of record. |
| Tenant-per-key routing | Honeycomb environment keys, Sentry project keys | One Collector exporter per key; route before the persistent queue (section 7). |

## Normative guidance candidates

1. **Rule:** Pin the Collector distribution by exact tag (`otel/opentelemetry-collector-contrib:0.166.0` or an OCB manifest with explicit versions), never `latest`. **Why:** component ids, defaults and stability changed within one release in this era. **Verify:** `git ls-files -z -- '*.yml' '*.yaml' '*Dockerfile*' | xargs -0 -r grep -E 'opentelemetry-collector(-contrib)?:(latest)?"?$'` returns nothing.
2. **Rule:** Use contrib or an OCB build when a pipeline needs `file_storage`, `redaction`, `tail_sampling`, `bearertokenauth` or `github`; do not target the core `otelcol` image for them. **Why:** the core manifest omits them. **Verify:** `grep -E 'image:.*opentelemetry-collector:' ` on files that also reference `file_storage` or `redaction` finds nothing.
3. **Rule:** `memory_limiter` is the first processor of every pipeline. **Why:** it can only refuse data before downstream stages hold it. **Verify:** reading heuristic on `processors:` lists: first element is `memory_limiter`; or `grep -n -A1 'processors: \[' file` shows it first.
4. **Rule:** An exporter that leaves the host sets `sending_queue.storage` to a `file_storage` extension on a persistent volume, plus `retry_on_failure` with `max_elapsed_time` at least `max_interval`. **Why:** measured 2000 of 2000 recovered with storage and 0 of 2000 without after SIGKILL. **Verify:** `grep -c 'storage: file_storage' cfg.yaml` is at least the number of non-loopback exporters; run `otelcol validate`.
5. **Rule:** Do not add a `batch` processor to new configs; enable `sending_queue.batch` and size the queue with `sizer: items` (or `bytes` when the backend limit is in bytes). **Why:** deprecated 2026-11-24, default-on v0.171.0, removed v0.177.0. **Verify:** `git ls-files -z -- '*.yaml' '*.yml' | xargs -0 -r grep -nE '^\s+batch:\s*$|processors: \[.*\bbatch\b'` finds only `sending_queue` children.
6. **Rule:** Use component id `otlp_http` / `otlp_grpc`, not `otlphttp` / `otlp`. **Why:** the old names are deprecated aliases. **Verify:** `git ls-files -z -- '*.yaml' '*.yml' | xargs -0 -r grep -nE '^\s+otlphttp(/[a-z0-9_-]+)?:'` finds nothing.
7. **Rule:** Never leave `queue_size` at the default 1000 requests for a gateway whose clients send one-span or small requests; state the unit and the number. **Why:** one-span requests overflowed at 1000 spans and were refused (503). **Verify:** every `sending_queue:` block contains `queue_size:` and `sizer:` lines.
8. **Rule:** An export allow-list uses `redaction` with `allow_all_keys: false`, an explicit `allowed_keys` list that includes `service.name` and the run-identity keys, `summary: silent`, and resource trimming with `transform` `keep_matching_keys`. **Why:** fail-closed, but it also strips resource identity and `info` adds counters. **Verify:** `grep -E 'allow_all_keys: *false'`, `grep -E 'summary: *silent'` and a canary test (rule 9) pass.
9. **Rule:** Every Collector config that exports to a shared backend ships with a canary test: send an email, a token-shaped string and a home-directory path in span, resource and log attributes and assert none appear in the file exporter output. **Why:** processor semantics (resource filtering, regex escaping) are easy to misread. **Verify:** the test file exists and CI runs it; `git ls-files | grep -i canary`.
10. **Rule:** Place the file exporter after redaction, or restrict its directory to 0700 and treat it as raw data. **Why:** a file exporter before redaction writes the unredacted data to disk. **Verify:** in each pipeline the `redaction` entry precedes any `file` exporter's pipeline-level branch (reading heuristic).
11. **Rule:** Do not bind OTLP receivers to `0.0.0.0` without an `auth:` extension and TLS, and treat Alloy's and the Datadog docs' examples as not safe defaults. **Why:** Alloy defaults to `0.0.0.0:4317`; examples copy into production. **Verify:** `git ls-files -z -- '*.yaml' '*.yml' '*.alloy' | xargs -0 -r grep -nE '0\.0\.0\.0:431[78]'` is empty or each hit has `auth` within 10 lines.
12. **Rule:** Prefer `oidc` (CI issuer) on a shared CI gateway and `bearertokenauth` with `filename:` (mounted secret) otherwise; never inline `token:` or a vendor key in a committed config. **Why:** no long-lived secret in a repository. **Verify:** `git ls-files -z | xargs -0 -r grep -nE '^\s+tokens?:\s+["'"'"']?[A-Za-z0-9._-]{16,}'` finds nothing.
13. **Rule:** Alert on `otelcol_receiver_refused_*`, `otelcol_exporter_send_failed_*`, `otelcol_exporter_enqueue_failed_*` and queue fill (size over capacity), and write the series names without `_total` after checking the running version's `/metrics`. **Why:** names measured without the suffix on v0.166.0. **Verify:** `grep -E 'otelcol_[a-z_]+_total' alert-rules` returns nothing for those series; a CI step curls `:8888/metrics` and greps each alerted name.
14. **Rule:** Scrape the Collector's own metrics from outside the pipeline it measures, bound to loopback or a private network. **Why:** a failing pipeline cannot report its own failure. **Verify:** `service.telemetry.metrics.readers` uses `pull` on `127.0.0.1` or a private host, and no `otlp` reader points back at the same gateway.
15. **Rule:** In GitHub workflows without a receiver, derive the trace id as `sha256("${GITHUB_RUN_ID}${GITHUB_RUN_ATTEMPT}t")[0:32]` and the root span id as `sha256("...s")[16:32]`; add a link from attempt N to N-1. **Why:** equals the receiver's ids (confirmed in source and by running both). **Verify:** `git ls-files -z -- '*.yml' '*.yaml' '*.sh' | xargs -0 -r grep -nE 'sha256sum.*GITHUB_RUN_ATTEMPT'` finds the helper; running it with `GITHUB_RUN_ID=9876543210 GITHUB_RUN_ATTEMPT=1` yields trace id `416fc0ce6d61cb128b288e983f594864`.
16. **Rule:** The closing job runs with `if: always()`, never fails the workflow on delivery errors (bounded retry, warning, exit 0) and targets a gateway URL, not a vendor key. **Why:** telemetry must not change build outcomes, and vendor keys leak into job logs. **Verify:** `grep -n "if: .*always()"` on the job and `grep -nE 'curl .*--max-time'` in the script.
17. **Rule:** When the githubreceiver is deployed, add a `transform` that sets `cicd.pipeline.run.id` to a string and deletes `vcs.ref.head.revision.author.email`, `.author.name` and `cicd.pipeline.run.sender.login` before export. **Why:** the receiver emits the run id as INT and exports committer identity. **Verify:** a canary payload through the gateway shows a string run id and no author fields.
18. **Rule:** Keep the githubreceiver webhook behind a secret and an authenticating proxy or WAF (`secret:` set, `required_headers` if a proxy adds one), and subscribe the GitHub App only to `workflow_run` and `workflow_job`. **Why:** the README's own warning; the endpoint accepts forged events otherwise. **Verify:** `grep -A8 'github:' cfg.yaml` shows `secret: ${env:`.
19. **Rule:** Do not assume GitLab IDs can be derived in-step; mint at the root job and carry (see ci-run-identity). If using GitLab's built-in export, treat `pipeline.user.username` and `pipeline.commit.message` as personal data. **Why:** the receiver hashes `finishedAt`. **Verify:** no script computes a GitLab trace id from `CI_PIPELINE_ID` alone; the gateway config drops the listed attributes.
20. **Rule:** Choose backends against the quirks table: metrics to Datadog set delta; to Prometheus or Mimir stay cumulative; never rely on span events or link search for Sentry; always send `http/protobuf`. **Why:** each behaviour is dated above. **Verify:** `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` appears in each backend profile; `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta` only in Datadog profiles.
21. **Rule:** Date every backend limit and price in the facts file with a `refresh_days`, 60 days or fewer for pricing, beta features and quotas, 180 for endpoint shapes. **Why:** these moved within months during the research. **Verify:** `awk -F'|' '$9+0 > 180' facts.md` is empty.

## AI-agent angle

| Typical mistake | Why it appears | Smallest mechanical check |
|---|---|---|
| Configures `processors: [memory_limiter, batch]` and calls it safe | The 2023 to 2025 Collector docs and blog posts did exactly this | grep for `batch` in `processors:` lists (rule 5); `queue_size` with `storage:` instead |
| Writes `otlphttp:` and `otlp:` exporters | Pre-2026 component ids | grep `^\s+otlphttp` (rule 6); `otelcol validate` warns on aliases |
| Uses an in-memory `sending_queue` and claims the queue "persists" | The word "queue" without `storage:` | grep each non-loopback exporter for `storage:` (rule 4) |
| Sets `max_elapsed_time: 1s` below `max_interval` | Copies short numbers for CI | `otelcol validate` fails with the exact message above |
| Queries `otelcol_exporter_send_failed_spans_total` | Old Prometheus naming | curl the live `/metrics` and grep the name (rule 13) |
| Writes `redaction` allow-list without `service.name` | Assumes redaction touches only span attributes | canary test (rule 9) shows `unknown_service` or missing resource |
| Escapes OTTL regex as `"\."` | Habit from YAML or Python regex | `otelcol validate` fails with "invalid quoted string"; use `\\.` |
| Treats the githubreceiver trace id as run id plus check-run id | The CNCF post wording | recompute: sha256 of `run_id`+`attempt`+`t`, compare with the code in section 10 |
| Emits `cicd.pipeline.run.id` as an integer from the shell or a transform | The receiver does it | gateway canary sees the type; `Str(...)` transform in rule 17 |
| Binds `0.0.0.0:4317` "for convenience" | Docs examples and Alloy defaults | grep rule 11 |
| Assumes a `gitlab` run can derive its trace id like GitHub | Symmetry | the formula includes `finishedAt`; grep for a derivation from `CI_PIPELINE_ID` only |
| Sends gRPC to Datadog's traces intake or cumulative metrics to its metrics intake | SDK defaults | rule 20 profile check; intake answers an error |
| Puts a vendor API key in a repository variable echoed to the env of every step | Convenient | rule 16: only a gateway URL in variables; secrets only in the gateway |
| Claims a Parquet exporter exists in contrib | Plausible name | grep the manifest for `parquet`: no hit at v0.166.0 |

## Contested / evolving

- **Batching ownership (moving now).** Deprecated processor, exporter-level batching default-on v0.171.0 (Feb 2027), removal v0.177.0 (May 2027). The v0.166.0 tag README still presents `batch` as beta and the `main` README marks it deprecated. Trend: all batching moves into the queue; re-measure queue units after v0.171.0 ([blog](https://opentelemetry.io/blog/2026/collector-batching-migration/)).
- **Component renames.** Exporters `otlp_http`/`otlp_grpc` and extension `basic_auth` replaced older ids within one release train; other ids (`bearertokenauth`, `file_storage`) kept theirs. More renames are likely; `components` output is the authority.
- **Redaction stability.** Beta for traces, alpha for metrics and logs; resource-attribute handling is easy to miss. Watch the changelog before upgrading.
- **githubreceiver and the attempt attribute.** Alpha, "seeking new" codeowners; the receiver does not write the attempt and writes the run id as an int, while the semconv entry is a string. Whether upstream aligns is open; keep the normalising transform.
- **GitLab built-in telemetry.** Beta with `GITLAB_OBSERVABILITY_EXPORT`, an older 2025 status note said the Verify stage was not working on CI tracing ([search result](https://gitlab.com/gitlab-org/gitlab/-/issues/338943), UNVERIFIED as current); the docs page fetched on 2026-12-04 is the stronger evidence. Trend: native export grows, with PII exposure as the recurring weakness.
- **Buildkite and Grafana pricing tiers** change by plan generation ("2026 plans"); refresh at 30 and 60 days.
- **Sampling mode names.** `tail_sampling` has a new `sampling_strategy` (`trace-complete`, `span-ingest`); semantics of `decision_wait` differ per mode.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://github.com/open-telemetry/opentelemetry-collector-contrib/releases/latest | Contrib release page (via `gh api`) | v0.166.0, 2026-11-24 | Current version |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-releases/main/distributions/otelcol/manifest.yaml | Core distribution manifest | v0.166.0 | What core does and does not ship |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-releases/main/distributions/otelcol-contrib/manifest.yaml | Contrib manifest | v0.166.0 | 256 components, no parquet |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/exporter/exporterhelper/README.md | sending_queue, retry, persistent queue | v0.166.0 | Defaults, auth-context caveat |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/processor/memorylimiterprocessor/README.md | memory_limiter | v0.166.0 | Soft/hard limits, loss warning |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/main/processor/batchprocessor/README.md | batch processor on main | 2026-11-24 deprecation | Deprecation notice |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/processor/batchprocessor/README.md | batch processor at the tag | v0.166.0 | Shows beta before deprecation |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/processor/queuebatchprocessor/README.md | queue_batch processor | v0.166.0 | Replacement component |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/exporter/otlphttpexporter/README.md | OTLP/HTTP exporter | v0.166.0 | Alias deprecation |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/receiver/otlpreceiver/README.md | OTLP receiver | v0.166.0 | Stability, binding |
| https://opentelemetry.io/blog/2026/collector-batching-migration/ | Batching migration post | 2026 | Dates, sizing guidance |
| https://opentelemetry.io/docs/collector/internal-telemetry/ | Collector internal telemetry | 2026 | Metric names, reader syntax, alerts |
| https://opentelemetry.io/docs/collector/configuration/ | Collector configuration | 2026 | Auth, env expansion, binding |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/redactionprocessor/README.md | Redaction processor | v0.166.0 | Allow-list semantics |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/transformprocessor/README.md | Transform processor | v0.166.0 | OTTL |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/attributesprocessor/README.md | Attributes processor | v0.166.0 | Simple delete/hash |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/tailsamplingprocessor/README.md | Tail sampling | v0.166.0 | Defaults |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/probabilisticsamplerprocessor/README.md | Probabilistic sampler | v0.166.0 | Modes |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/extension/storage/filestorage/README.md | file_storage | v0.166.0 | fsync, recreate |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/extension/bearertokenauthextension/README.md | Bearer token auth | v0.166.0 | Server and client auth |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/extension/basicauthextension/README.md | Basic auth | v0.166.0 | htpasswd, rotation |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/extension/oidcauthextension/README.md | OIDC auth | v0.166.0 | JWT verification |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/exporter/fileexporter/README.md | File exporter | v0.166.0 | Formats, rotation |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/README.md | githubreceiver README | v0.166.0 | Formula table, helper, settings |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/metadata.yaml | Feature gate and stability | v0.166.0 | Gate stage and version |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/trace_event_handling.go | Id derivation source | v0.166.0 | Exact formulas, link logic |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/model.go | Attribute mapping source | v0.166.0 | Int run id, author email |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/gitlabreceiver/README.md | gitlabreceiver README | v0.166.0 | Limitations |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/gitlabreceiver/traces_event_handling.go | gitlabreceiver ids | v0.166.0 | finishedAt in trace id |
| https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | GitHub Actions contexts | 2026 | job.check_run_id, run_attempt |
| https://docs.github.com/en/actions/reference/limits | GitHub Actions limits | 2026 | Matrix, time, rate limits |
| https://api.github.com/repos/open-telemetry/opentelemetry-collector/actions/runs?per_page=1 | Live public run JSON | 2026-12-04 | run_started_at field |
| https://docs.gitlab.com/operations/observability/ci_cd/ | GitLab CI telemetry | 2026, Beta | Tier, variables, attributes |
| https://buildkite.com/docs/pipelines/integrations/observability/opentelemetry | Buildkite tracing | 2026 plans | Service, retries, plan |
| https://grafana.com/docs/grafana-cloud/send-data/otlp/send-data-otlp/ | Grafana Cloud OTLP | 2026 | Endpoint, auth |
| https://grafana.com/docs/grafana-cloud/send-data/otlp/otlp-format-considerations/ | Grafana Cloud format notes | 2026 | Limits, label mapping |
| https://grafana.com/pricing/ | Grafana pricing | 2026-12 | Free tier, unit prices |
| https://grafana.com/docs/tempo/latest/configuration/ | Tempo configuration | 2026 | Defaults |
| https://grafana.com/docs/mimir/latest/configure/configure-otel-collector/ | Mimir OTLP | 2026 | Histograms, promotion |
| https://grafana.com/docs/loki/latest/send-data/otel/ | Loki OTLP | 2026 | Labels, limits |
| https://grafana.com/docs/alloy/latest/reference/components/otelcol/otelcol.receiver.otlp/ | Alloy OTLP receiver | 2026 | 0.0.0.0 default |
| https://prometheus.io/docs/guides/opentelemetry/ | Prometheus OTLP guide | 2026 | Flags, delta |
| https://www.jaegertracing.io/docs/latest/architecture/apis/ | Jaeger ports | 2026 | OTLP ports |
| https://www.jaegertracing.io/docs/latest/ | Jaeger home | 2026 | v2 on Collector |
| https://docs.honeycomb.io/send-data/opentelemetry/ | Honeycomb OTLP | 2026 | Endpoints, header |
| https://www.honeycomb.io/pricing | Honeycomb pricing | 2026 | Event unit |
| https://docs.datadoghq.com/opentelemetry/setup/agentless/ | Datadog intake limits | 2026 | Payload sizes |
| https://docs.datadoghq.com/opentelemetry/setup/agentless/traces/ | Datadog traces intake | 2026 | No gRPC |
| https://docs.datadoghq.com/opentelemetry/setup/agentless/metrics/ | Datadog metrics intake | 2026 | Delta only |
| https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/ | Datadog Agent OTLP | 2026 | Ports, logs off |
| https://www.datadoghq.com/pricing/ | Datadog pricing | 2026 | Log unit |
| https://docs.sentry.io/concepts/otlp/direct/traces.md | Sentry OTLP traces | 2026 | Limitations, header |
| https://docs.sentry.io/concepts/otlp/ | Sentry OTLP overview | 2026 | No metrics |
| https://sentry.io/pricing/ | Sentry pricing | 2026 | Quotas |
| https://posthog.com/docs/logs/installation | PostHog logs install | 2026 | OTLP paths |
| https://posthog.com/docs/logs/pricing | PostHog logs pricing | 2026 | Unit, retention |

## Spot-check (independent, 2026-12-04)

| claim | verdict | source URL | correction |
|---|---|---|---|
| githubreceiver trace id `sha256("%d%dt")[0:32]`, root span id `sha256("%d%ds")[16:32]` (section 10, rule 15) | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/trace_event_handling.go | none |
| githubreceiver alpha traces+metrics, semconv 1.43.0, gate `UseCheckRunID` beta from v0.151.0 | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/receiver/githubreceiver/metadata.yaml | none (default-on is inferred from beta stage, not stated in metadata.yaml) |
| exporterhelper defaults: retry 5s/30s/300s/1.5; queue 10 consumers, `requests`, 1000, no block; batch 200ms/8192/0; timeout 5s; auth context not carried through persistent queue | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/exporter/exporterhelper/README.md | none |
| `batch` processor deprecated 2026-11-24 on main; exporter batching default-on v0.171.0 (Feb 2027); removal v0.177.0 (May 2027) | confirmed | https://opentelemetry.io/blog/2026/collector-batching-migration/ and https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/main/processor/batchprocessor/README.md | The blog does not carry the 2026-11-24 date (the batch README on main does). The dive's quoted sizing sentence ("at least enough data to keep num_consumers busy ...") and "the queue holds smaller, unbatched requests" were not found verbatim; the blog says "consider raising `queue_size` to hold an appropriate number of unbatched requests". Treat those two quotes as paraphrase. The 100,000 / 10 / 5,000 example is confirmed. |
| `redaction` stability beta traces / alpha metrics+logs; `allowed_keys` fail-closed; summary debug/info/silent; "one line of defence" quote | confirmed | https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/v0.166.0/processor/redactionprocessor/README.md | The README does not say whether `allowed_keys` filters resource attributes; the dive's "also filters RESOURCE attributes and drops service.name" rests on its own measurement only (section 5 run A), not on docs. Label it measured, not documented. |
| Datadog metrics intake accepts only delta; cumulative errors; histograms native since 2026-09-01 (TEL-F41, F42) | confirmed | https://docs.datadoghq.com/opentelemetry/setup/agentless/metrics/ | The page names no "US1 host"; `https://otlp.datadoghq.com/v1/metrics` is only the example endpoint and the page says to use your site's endpoint. Reword TEL-F42 host cell. |
| Datadog traces intake: http/protobuf and http/json, gRPC not supported, `dd-api-key` (TEL-F40) | confirmed | https://docs.datadoghq.com/opentelemetry/setup/agentless/traces/ | none |
| Sentry drops span events; links and array attributes partial; header `x-sentry-auth=sentry sentry_key=...`; endpoint shape (TEL-F45 to F47) | confirmed | https://docs.sentry.io/concepts/otlp/direct/traces.md | none |
| Alloy `otelcol.receiver.otlp` defaults `0.0.0.0:4317` / `0.0.0.0:4318`, `max_recv_msg_size` 4MiB (TEL-F30) | confirmed | https://grafana.com/docs/alloy/latest/reference/components/otelcol/otelcol.receiver.otlp/ | 4MiB confirmed for the grpc block only; HTTP-block value not shown by the fetch |
| GitLab export: Beta, Free/Premium/Ultimate, `GITLAB_OBSERVABILITY_EXPORT`, endpoint unauthenticated unless enforced, `GITLAB_OBSERVABILITY_TOKEN` (TEL-F59, F60, F62) | confirmed | https://docs.gitlab.com/operations/observability/ci_cd/ | TEL-F62 omits `pipeline.user.id`, `job.user.id` and the `gitlab.cicd.*.user.*` variants, also exported; runner tags not seen in the fetch. The "expired token silently stops ingestion" and `SIGNOZ-API-KEY` parts of TEL-F60 were not asked and not re-checked. |
