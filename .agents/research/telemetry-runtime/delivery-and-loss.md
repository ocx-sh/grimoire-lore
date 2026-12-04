---
title: "Detecting loss, retries, duplicates and offline delivery for telemetry"
topic: delivery-and-loss
agent: telemetry-runtime deep-dive researcher (delivery-and-loss)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 25
scope: |
  Covers how a producer and an operator learn that telemetry arrived (counts, self-observability metrics), how duplicates are recognised (event ids, span ids, CloudEvents), retry policy for short-lived CLIs, offline behaviour (drop, spool, file-first) and queue sizing for batch exports. Local experiments: otelcol-contrib 0.166.0 (file exporter, sending_queue, file_storage), Python SDK 1.45.3, DuckDB (Python package) 2.0.1, Docker 29.10.0.
  Not covered: consent and opt-out (consent-and-optout), flush-on-exit mechanics (exit-and-flush), tail-sampling topology (delivery-topology), per-language logging discipline (language sets).
---

# Detecting loss, retries, duplicates and offline delivery

## Contents

- [Summary](#summary)
- [Findings](#findings)
  - [1. The wire contract: what OTLP guarantees and does not](#1-the-wire-contract-what-otlp-guarantees-and-does-not)
  - [2. Loss modes, confirmed](#2-loss-modes-confirmed)
  - [3. Self-observability: which SDKs can tell you](#3-self-observability-which-sdks-can-tell-you)
  - [4. Experiment: loss, kill and duplicates (measured)](#4-experiment-loss-kill-and-duplicates-measured)
  - [5. Out-of-band count check](#5-out-of-band-count-check)
  - [6. Duplicates and event ids](#6-duplicates-and-event-ids)
  - [7. Retry policy for CLIs](#7-retry-policy-for-clis)
  - [8. Offline: drop, spool or file-first](#8-offline-drop-spool-or-file-first)
  - [9. Queue sizing for batch exports](#9-queue-sizing-for-batch-exports)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- OTLP gives at-least-once delivery with no idempotency: the spec says re-sending "may result in duplicate data on the server side" and calls that a deliberate tradeoff ([OTLP 1.11.1](https://opentelemetry.io/docs/specs/otlp/)). Dedup is the consumer's job, so the producer must emit a stable key.
- Retry only 429, 502, 503, 504 on HTTP; never other 4xx/5xx; never retry a `partial_success` response ([OTLP](https://opentelemetry.io/docs/specs/otlp/)).
- Exit code 0 proves nothing about delivery. Measured here: 10,000 spans through the Python SDK at default settings landed 8,678, the process exited 0, and stderr held one line.
- The SDK batch queue default is 2,048 spans and overflow silently drops ([trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/)). Size it from the workload: `expected + 1024` at minimum, as the ocx fleet already does.
- The Collector `sending_queue` default is 1,000 requests, not spans ([exporterhelper](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/exporterhelper/README.md)). Measured: 10,000 single-span requests with a dead downstream: 1,000 accepted, 9,000 rejected with HTTP 503.
- A Collector without a persistent queue loses everything queued on SIGKILL (measured 0 of 10,000 landed); with `storage: file_storage` all 10,000 landed.
- Every batch export carries its own expected count and the consumer verifies it from outside. In-band self-metrics `otel.sdk.*` are Development-stability and not emitted by most SDKs.
- Usage events carry a producer-generated event id, created once at event creation and reused on every resend. Pair with a stable source: CloudEvents' `source` + `id` rule.
- Deterministic span ids are a usable dedup key only when you control id generation. The Trace API spec places no randomness or uniqueness requirement on SpanId, but backends may assume randomness.
- Interactive CLIs: no retry for background usage events; bounded retry only inside the exporter timeout (OTLP default 10 s total, never reset per attempt) for CI batch exports.
- Offline default for usage telemetry: drop. File-first (a local JSONL mirror) is the default only for batch/CI producers where the file is an artifact.
- Any spool must be bounded in bytes, count and age, mode 0600 in a 0700 directory, and must never contain request headers, tokens or endpoint credentials.
- Next.js's spool has no visible size or age bound and survives in the cache dir; do not copy that ([storage.ts](https://raw.githubusercontent.com/vercel/next.js/canary/packages/next/src/telemetry/storage.ts)).
- `OTEL_*_EXPORT_TIMEOUT` is not enforced by Python's batch processors (issue 4555, open, last comment 2026-10-11); never rely on it to bound exit time.
- .NET `OTEL_DOTNET_EXPERIMENTAL_OTLP_RETRY=disk` is experimental; stored files are sent with the exporter's headers and credentials, so the directory must be user-private.
- The Collector's `batch` processor is deprecated: default batching inside `sending_queue` flips on in v0.171.0 (Feb 2027), so queue sizing moves from "requests" to an explicit sizer (as of 2026-12).

## Findings

### 1. The wire contract: what OTLP guarantees and does not

Source: [OTLP specification 1.11.1](https://opentelemetry.io/docs/specs/otlp/) and [OTLP exporter spec](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) (both Stable pages, read 2026-12-04).

- Retryable HTTP codes: 429, 502, 503, 504 ("SHOULD be retried"); "All other 4xx or 5xx response status codes MUST NOT be retried."
- Retryable gRPC codes: CANCELLED, DEADLINE_EXCEEDED, ABORTED, OUT_OF_RANGE, UNAVAILABLE, DATA_LOSS; RESOURCE_EXHAUSTED only if the server signals recovery is possible (RetryInfo).
- `Retry-After` / `RetryInfo` SHOULD be honoured; otherwise exponential backoff with jitter.
- Partial success is HTTP 200 plus `partial_success.rejected_spans` and `error_message`; "The client MUST NOT retry the request when it receives a partial success response." Rejected counts must be surfaced by you; the SDK retrying would only re-reject.
- Duplicates (Known Limitations): the client "will typically choose to re-send such data to guarantee delivery, which may result in duplicate data on the server side", "a deliberate choice". The spec never uses the word idempotency.
- Exporter timeout: `OTEL_EXPORTER_OTLP_TIMEOUT` default 10 s, "an overall limit for each batch export, including all retries"; it "MUST NOT be reset for each request attempt." Retry waits are bounded by the remaining time.
- Batch processor (trace SDK spec): `maxQueueSize` 2048, `scheduledDelayMillis` 5000, `exportTimeoutMillis` 30000, `maxExportBatchSize` 512; "After the size is reached, spans are dropped." The spec does not require reporting queue-overflow drops ([trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/), [env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): `OTEL_BSP_MAX_QUEUE_SIZE=2048`, `OTEL_BLRP_MAX_QUEUE_SIZE=2048`).

Correct: treat 200 + `rejected_spans > 0` as loss to count. Incorrect: treat any HTTP 2xx as "all delivered".

### 2. Loss modes, confirmed

| Mode | Where | Evidence |
|---|---|---|
| Queue overflow, silent | SDK batch processor, default 2,048 | Spec above; measured (section 4): 1,322 of 10,000 dropped, one log line, exit 0. Fleet: `junit2otlp` default queue landed 2,560 of 8,250 unit-test spans, exit 0 (`ocx-sh/ocx` `.claude/rules/subsystem-ci.md`, "Test telemetry" section, lines ~152-177) |
| Queue overflow, client-visible | Collector `sending_queue` | Measured 503 to the client for 9,000 of 10,000 requests; Collector log "Dropping data because sending_queue is full" ([internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)) |
| Receiver back-pressure | Collector `memory_limiter` | Returns a non-permanent error upstream; "If an upstream component doesn't retry refused data, that data is permanently lost"; place it first ([README](https://github.com/open-telemetry/opentelemetry-collector/blob/main/processor/memorylimiterprocessor/README.md)) |
| Swallowed exporter errors | opentelemetry-swift | 2.6.0 notes: "return upload failures from log exporter" (#1187) and "from metric exporter" (#1189); 2.5.2 "log OTLP trace export failures" (#1143) ([releases](https://github.com/open-telemetry/opentelemetry-swift/releases); the page shows day and month, not year, 2.6.0 is "01 Oct", between 2.5.2 "21 Aug" and 3.0.0 "27 Nov", so 2026 is inferred) |
| Timeout setting does nothing | opentelemetry-python | Issue 4555 "OTEL_*_EXPORT_TIMEOUT should do something": BSP/BLRP store the timeout but do not enforce it; OTLP metric exporters ignore it; open, no fix version, last comment 2026-10-11 ([issue](https://github.com/open-telemetry/opentelemetry-python/issues/4555)) |
| Counters record handoff, not delivery | Spec-level, all SDKs | `otel.sdk.processor.span.processed`: "a span is considered processed when submitted to the exporter, not when the export call has finished"; delivery is `otel.sdk.exporter.span.exported` ([semconv](https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/)). The brief's ".NET counters record handoff" claim: UNVERIFIED for .NET specifically (the .NET exporter README lists no counters, only EventSource events such as `BatchDroppedDueToSerializationFailure`, id 39) |
| Crash with in-memory queue | Collector | Measured, section 4 |
| Disk full / storage error with persistent queue | Collector | Data dropped if storage cannot accept it ([exporterhelper](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/exporterhelper/README.md)) |

### 3. Self-observability: which SDKs can tell you

- Spec: `otel.sdk.*` metrics are all "[Development]" as of 2026-12; `error.type`, `server.address`, `server.port` attributes are Stable, `otel.component.name/type` Development ([semconv](https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/)). Metrics SDK self-observability is "SHOULD", Development ([metrics SDK spec](https://opentelemetry.io/docs/specs/otel/metrics/sdk/#self-observability)).
- Names: `otel.sdk.processor.span.processed` (Counter, `{span}`, `error.type`; spans dropped on a full queue MUST use `error.type=queue_full`), `otel.sdk.exporter.span.exported`, `otel.sdk.exporter.span.inflight`, `otel.sdk.processor.span.queue.size`/`.capacity`, `otel.sdk.span.started`, `otel.sdk.span.live`; log and metric_data_point twins exist. The page also lists `otel.sdk.exporter.operation.duration` (its table of contents; body not read).
- Java: opt-in. `otel.experimental.sdk.telemetry.version=latest` (default `legacy`, which emits `otlp.exporter.seen`/`exported`, `queueSize`, `processedSpans`); declarative `instrumentation/development.java.otel_sdk.internal_telemetry_version` ([Java SDK docs](https://opentelemetry.io/docs/languages/java/sdk/)).
- Go: PR 7374 (merged 2025-10-17, v1.39.0) adds `otel.sdk.processor.span.processed` for the simple span processor only, behind `OTEL_GO_X_OBSERVABILITY` ([PR](https://github.com/open-telemetry/opentelemetry-go/pull/7374)). The batch processor is not covered there.
- Python, .NET, JS, Swift, Rust: no `otel.sdk.*` emission found in what I read. UNVERIFIED; do not assume.
- Collector side (always available): `otelcol_exporter_send_failed_spans`, `otelcol_exporter_enqueue_failed_spans`, `otelcol_exporter_queue_size` vs `otelcol_exporter_queue_capacity`, `otelcol_receiver_refused_spans` ([internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)); the page assigns no stability level to them.

Consequence: for a CLI, self-metrics are a bonus; the count check in section 5 is the baseline.

### 4. Experiment: loss, kill and duplicates (measured)

Environment: `otel/opentelemetry-collector-contrib:latest` = otelcol-contrib 0.166.0 (`docker run --rm ... --version`), Python `opentelemetry-sdk` 1.45.3 and `opentelemetry-exporter-otlp-proto-http` 1.45.3, DuckDB Python 2.0.1. Scratch: `.agents/research/telemetry-runtime/scratch/delivery-and-loss/` (`run.sh`, `sdk_run.sh`, `send.py`, `sdk_emit.py`, `count.py`, logs `experiment-collector.log`, `experiment-sdk.log`, `dedup-query.log`). Counting query is DuckDB over the file exporter's JSONL.

A. SDK default vs sized queue, 10,000 spans in a tight loop, Python `BatchSpanProcessor`, OTLP/HTTP to a collector with the file exporter (`./sdk_run.sh sdk-default X=1`, `./sdk_run.sh sdk-sized OTEL_BSP_MAX_QUEUE_SIZE=11000`):

```
[sdk-default] exit=0 stderr_lines=1   -> "Queue full, dropping Span."   landed (8678, 8678, 0)
[sdk-sized]   exit=0 stderr_lines=0                                    landed (10000, 10000, 0)
```

Default lost 1,322 (13.2%) with exit 0. Loss depends on emit rate versus export speed; this machine's loopback is fast, a real network loses more. The fleet's measured 69% loss (8,250 spans) is the same mechanism.

B. Collector `sending_queue` overflow. Topology: client -> collector A (otlphttp exporter, retry forever) -> sink collector (file exporter), sink down while sending. 10,000 requests of one span (`./run.sh <label> <queue> <persistent> <kill> 10000 1`):

```
overflow-default (queue_size omitted = 1000)  client: accepted 1000, rejected 9000 (HTTP 503)   sink after start: 1000 spans
overflow-sized   (queue_size 11000)           client: accepted 10000, rejected 0               sink: 10000 spans, 10000 distinct
```

The Collector's loss is client-visible (503, retryable per OTLP), unlike the SDK's. A first run with `queue_size: 10000` (exactly the workload) rejected 2 of 10,000 because four unrelated spans from other local sessions reached the same published port; the margin matters, and the port was then moved. Provenance of those four spans UNVERIFIED (names `js.root`, `ocx`, `smoke`, `toycli`; first run's raw file was discarded).

C. Kill mid-run, 10,000 spans in 100 requests of 100, sink down, then `docker kill` (SIGKILL) collector A, restart it, start the sink:

```
kill-memory  (no storage)                       sink: 0 spans (file empty)
kill-persist (storage: file_storage, queue 1000) sink: (10000, 10000, 0)
```

The persistent run produced no duplicates here; in-flight requests at kill time can be re-sent, so assume at-least-once and dedup (section 6). The persisted queue keeps request context but not auth-extension context ([exporterhelper](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/exporterhelper/README.md)): re-attached credentials must come from exporter config, not from the original client request.

D. Same batch twice (`send.py ... 500 100` run two times, fixed ids), then DuckDB:

```
[(1000, 500, 500)]                                   total, distinct span ids, duplicate rows
dup keys 500, extra rows 500; DISTINCT ON (traceId, spanId) -> 500
```

Dedup query:

```sql
with a as (select unnest(resourceSpans) rs from read_json('sink.jsonl', format='newline_delimited')),
     b as (select unnest(rs.scopeSpans) ss from a),
     s as (select unnest(ss.spans) sp from b)
select sp.traceId, sp.spanId, count(*) n from s group by 1, 2 having count(*) > 1;
```

### 5. Out-of-band count check

Fleet evidence: `ocx-sh/ocx` `scripts/bep_to_otlp.py` stamps `bazel.target_count` (the count it read) on the summary span before exporting target spans (docstring at `:598-612`, S-013 "Tempo span count == BEP target count" at `:14`) and keeps drop accounting in its own exporter (`:718-719`). `taskfiles/telemetry.taskfile.yml:85-91` counts `<testcase>` elements in the JUnit file and sets `OTEL_BSP_MAX_QUEUE_SIZE=$((cases + 1024))`. The CI rule states that `junit2otlp` has no in-band count: `tests.suite.total` is never placed on a span, so "Checking a count means holding Tempo's span count against the `<testcase>` count in the report, from outside" (`subsystem-ci.md`, ~line 170).

Pattern: expected count is computed from the source of truth (report, build graph, input list), not from the exporter; the landed count is queried from the backend (or the file mirror) after a settle delay; mismatch fails or warns loudly. Spans per JUnit report = cases + suites + 1 (fleet: 3,819 cases -> 3,821 spans; 8,215 -> 8,250).

Runnable check against a file mirror (exit 1 on mismatch):

```bash
expected=$(python3 -c 'import sys,xml.dom.minidom as m;print(len(m.parse(sys.argv[1]).getElementsByTagName("testcase")))' report.xml)
landed=$(duckdb -noheader -list -c "select count(*) from (select unnest(spans) from (select unnest(rs.scopeSpans).spans spans from (select unnest(resourceSpans) rs from read_json('mirror.jsonl', format='newline_delimited'))))")
[ "$landed" -ge "$expected" ] || { echo "telemetry: landed $landed of >= $expected spans" >&2; exit 1; }
```

(The `duckdb` CLI was not installed on this machine; the equivalent Python/DuckDB query ran in section 4. The one-liner above is UNVERIFIED as written; the verified form is `count.py` in the scratch directory.) Against Tempo the same check is a TraceQL count over the trace id; backend syntax belongs in the backend reference.

### 6. Duplicates and event ids

- CloudEvents 1.0 (spec page titled 1.0.3-wip): "Producers MUST ensure that `source` + `id` is unique for each distinct event"; consumers may treat equal pairs as duplicates; a retransmitted duplicate may keep its original `id` ([spec](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md)).
- Fleet gap: `ocx_telemetry/src` has no event id (`grep -rnE "dedup|idempot|batch_id|event_id"` finds none, `invocation-chains.md` line 163 and 193). A replayed or double-sent usage request is indistinguishable.
- Spans: the Trace API only requires a SpanId to be 8 bytes with a non-zero byte; "Random" appears only as a W3C trace flag; no uniqueness or randomness rule for SpanId ([trace API](https://opentelemetry.io/docs/specs/otel/trace/api/#spancontext)). `(trace_id, span_id)` is a dedup key only when you generate ids and prove collisions impossible; the fleet's `bep_to_otlp.py` derives them from the build id (`_trace_id(build_id)`, `_span_id(build_id, "summary")`, `:598-612`), which makes a re-run overwrite-equivalent. The `junit2otlp` route has random ids, so a double push is a double count.
- Rule of thumb: generate the id at event creation, persist it with the event (spool or retry buffer), and reuse it on every send.

```jsonc
// incorrect: id generated at send time; a retry mints a new id
{"event": "command_run", "id": "<uuid generated per HTTP attempt>"}
// correct: id fixed at creation, same on every attempt
{"event": "command_run", "id": "0194c0d2-...", "source": "ocx-sh/ocx", "time": "2026-12-04T10:00:00Z"}
```

### 7. Retry policy for CLIs

- Spec retry semantics are above; the exporter timeout covers all attempts and MUST NOT reset (default 10 s).
- Fleet precedents: Homebrew `spawn curl ... --max-time 3`, detached, failures swallowed, offline dropped (`exemplars.md:36`); Turborepo flush at 10 events or 1000 ms, 10 s request timeout, offline dropped (`exemplars.md:76`); next.js 5 s abort, one retry, detached spool process, 10-minute cap (`exemplars.md:213`). gh-aw: "Transient delivery failures retain bounded retries"; 401/403 not retried with unchanged credentials; failure is a `console.warn` ([gh-aw](https://github.github.com/gh-aw/reference/open-telemetry/)).
- Decision: usage events from an interactive CLI: one attempt, no retry, total wall budget <= 2 s at exit and exit code never changed. Batch/CI export (JUnit, BEP): bounded retries inside the 10 s exporter timeout, transient codes only, the work stays idempotent via ids; failure is a warning with the missing count, exit code unchanged unless the pipeline opts into a "telemetry is a gate" mode. These numbers (1 attempt, 2 s) are my recommendation from the precedents; no source prescribes them.
- Do not rely on `OTEL_BSP_EXPORT_TIMEOUT` / `OTEL_BLRP_EXPORT_TIMEOUT` in Python to bound exit time (issue 4555). Bound it yourself with a wall-clock deadline around `shutdown()`.

### 8. Offline: drop, spool or file-first

| Tool | Offline behaviour | Bounds | Source |
|---|---|---|---|
| Homebrew | drop silently | 64 KiB batch, 3 s curl | `exemplars.md:36` |
| Turborepo | drop | 10 events / 1 s | `exemplars.md:76` |
| next.js | detached process reads `_events_<pid>_<8 random bytes hex>.json` in `<distDir>/cache` | none found: no size, count or age limit, no cleanup code in this file; 5 s abort | [storage.ts](https://raw.githubusercontent.com/vercel/next.js/canary/packages/next/src/telemetry/storage.ts) |
| Go telemetry | mmap counter files in `os.UserConfigDir()/go/telemetry/local`; weekly aggregate reports; upload only in `on` mode; default `local` | files keyed by program, version, OS, date; no size bound stated | [go.dev/doc/telemetry](https://go.dev/doc/telemetry) |
| dbt Fusion | JSONL in `logs/` written as events occur, Parquet in `target/metadata/` when a run completes; OTLP export separate | retention and offline OTLP behaviour not documented | [dbt docs](https://docs.getdbt.com/docs/fusion/telemetry) |
| gh-aw | every span appended as a sanitized JSON line to `/tmp/gh-aw/otel.jsonl` even with no endpoint; uploaded in the `agent` artifact | no size or rotation stated; secret-like keys redacted, long strings truncated, same sanitization for export and mirror | [gh-aw](https://github.github.com/gh-aw/reference/open-telemetry/) |
| .NET (experimental) | `OTEL_DOTNET_EXPERIMENTAL_OTLP_RETRY=disk` + `OTEL_DOTNET_EXPERIMENTAL_OTLP_DISK_RETRY_DIRECTORY_PATH`; file per failed request; background resend every 60 s | retention and max size not stated; permission check on by default, `..._DISK_RETRY_CHECK_PERMISSIONS=false` disables | [README](https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md), [releases](https://github.com/open-telemetry/opentelemetry-dotnet/releases) (1.20.1 2026-10-20 "Hardened"; 1.21.0 2026-11-11 throws `UnauthorizedAccessException` on an unsafe directory; 1.22.0-rc.1 2026-12-02) |

Secrecy: .NET's README states "Every file stored in the directory is sent with the exporter's headers and credentials, so only the application's user must be able to write to it": a writable spool is a request-forgery and credential-misuse surface. gh-aw's mirror inherits redaction. Go stores only counters, never event payloads.

Decision:
- Usage telemetry of an interactive CLI: drop when offline; no spool. A spool for a tool run a few times a day creates more risk (stale, unconsented data on disk) than it saves.
- Batch/CI producers: write the local file first (JSONL OTLP mirror), export second; the file is the artifact and the count-check source.
- If a spool exists, it is bounded: my recommended defaults are 5 MiB total, 100 files, 7 days, oldest evicted first, directory 0700, files 0600, no symlink following; these are recommendations, not sourced numbers (next.js has none; .NET states none; Collector `file_exporter` rotation defaults are 100 MB and 100 backups, [README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/fileexporter/README.md), too large for a CLI).
- Never write into a spool: request headers, `Authorization` values, `OTEL_EXPORTER_OTLP_HEADERS`, tokens, full endpoint URLs with userinfo, environment dumps. Store the payload only; re-attach credentials at send time from config. Collector persistent queues do the same: auth context is not persisted.
- Collector `file_storage`: `fsync` improves integrity but costs throughput; `recreate` renames a corrupted db to a timestamped `.backup` and "may cause data duplication or loss"; default directory `/var/lib/otelcol/file_storage`, `create_directory` perms 0750 ([README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/extension/storage/filestorage/README.md)).

### 9. Queue sizing for batch exports

- SDK: `OTEL_BSP_MAX_QUEUE_SIZE >= expected_spans + 1024`; keep `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` at the spec's 512 or lower (fleet: 512, citing a contiguous 10-span loss at the tool's default batch size of 10; `subsystem-ci.md`). The queue must also be at least the batch size.
- Collector `sending_queue.queue_size` is counted in `sizer` units (default `requests`, 1000). One span per request needs 10,000 slots for 10,000 spans (measured), while a 100-span request needs 100.
- Batching migration (as of 2026-12): `batch` processor deprecated, exporter batching on by default from v0.171.0 (Feb 2027), processor removed v0.177.0 (May 2027). After batching moves behind the queue, "the queue holds smaller, unbatched requests", so raise `queue_size` or use `sizer: items`/`bytes` and watch `otelcol_exporter_queue_size` against `otelcol_exporter_queue_capacity` ([blog](https://opentelemetry.io/blog/2026/collector-batching-migration/)). Defaults there: `block_on_overflow: false`, `wait_for_result: false`, `batch.min_size: 8192`, `flush_timeout: 200ms`.
- Back-pressure vs drop: `block_on_overflow: true` makes the receiver wait; `wait_for_result: true` reports export success to the client. Choose per client: a CLI that must exit fast cannot afford blocking; the CI batch uploader can.

## Normative guidance candidates

1. **Rule:** Every batch export (JUnit, BEP, ndjson upload) MUST carry or be paired with an expected count computed from the source of truth, and a verifier compares it to the landed count from outside the exporter; mismatch emits a stderr line with both numbers. *Why:* exit 0 proved nothing (13.2% and 69% silent loss measured). *Verify:* grep the CI step for a count comparison: `git ls-files -z '.github/*' 'taskfiles/*' 'scripts/*' | xargs -0 -r grep -E 'expected|landed|span count'` finds one next to every OTLP push; reading heuristic: does the step fail or warn when landed < expected?
2. **Rule:** Never treat exporter exit status, HTTP 2xx or SDK `shutdown()` return as proof of delivery; check `partial_success.rejected_*` and count it. *Why:* partial success is HTTP 200 and must not be retried. *Verify:* `git ls-files -z '*.py' '*.rs' '*.ts' '*.go' | xargs -0 -r grep -E 'rejected_(spans|log_records|data_points)|partial_success'` in every hand-written OTLP client.
3. **Rule:** Set `OTEL_BSP_MAX_QUEUE_SIZE` (and `OTEL_BLRP_MAX_QUEUE_SIZE`) to `expected + 1024` for any producer that creates more than ~1,500 spans in one run. *Why:* default 2,048 drops silently. *Verify:* `git ls-files -z | xargs -0 -r grep -E 'OTEL_B(SP|LRP)_MAX_QUEUE_SIZE'` hits next to each bulk exporter; reading heuristic: is the value derived from a count, not a literal?
4. **Rule:** Size a Collector `sending_queue` in its sizer unit from the largest expected burst plus 10% headroom, or set `block_on_overflow: true` when the sender can wait; alert on `otelcol_exporter_enqueue_failed_spans > 0` and `otelcol_receiver_refused_spans > 0`. *Why:* default 1,000 requests rejected 9,000 of 10,000. *Verify:* `git ls-files -z '*.yaml' '*.yml' | xargs -0 -r grep -E 'sending_queue|queue_size|enqueue_failed|refused_spans'`.
5. **Rule:** A Collector that must survive restarts sets `sending_queue.storage` to a `file_storage` extension on a persistent volume; a Collector without it is declared lossy on kill. *Why:* measured 0 of 10,000 vs 10,000 of 10,000. *Verify:* grep Collector configs for `storage: file_storage` under each exporter with a non-trivial queue.
6. **Rule:** Place `memory_limiter` first in every Collector pipeline and ensure the sender retries refused data. *Why:* refusals are non-permanent only if clients retry. *Verify:* in each `service.pipelines.*.processors` list, `memory_limiter` is the first entry.
7. **Rule:** Usage events carry `id` (UUIDv4 or ULID) generated once at event creation, and a `source`; retries and spool replays reuse the same `id`. *Why:* OTLP and HTTP retries duplicate; CloudEvents defines `source`+`id` as the dedup key. *Verify:* `git ls-files -z | xargs -0 -r grep -E 'event_id|"id"'` in the payload type; test: serialise one event twice, assert equal ids.
8. **Rule:** Where span ids are derived deterministically (hash of run id + step), document the derivation, keep `(trace_id, span_id)` collision-free by construction, and run the duplicate query after a double send. *Why:* the Trace API requires no uniqueness; dedup then depends on your own scheme. *Verify:* run the section-4 D query: `count(*) - count(distinct spanId) = 0` after one send, `= N` after two.
9. **Rule:** Retry only 429, 502, 503, 504 (HTTP) and the spec's gRPC set; never other 4xx/5xx; never on partial success; honour `Retry-After`; use exponential backoff with jitter; all attempts share one deadline. *Why:* spec, and an unbounded retry hangs a CLI. *Verify:* grep for the status set in the retry code (`429`, `502`, `503`, `504`) and a single deadline variable shared across attempts.
10. **Rule:** An interactive CLI sends usage events with one attempt, no retry, wall budget <= 2 s, and never changes its exit code for a telemetry failure. *Why:* the user's command is the product; precedents (brew 3 s, next.js 5 s, turbo 10 s) all swallow failures. *Verify:* acceptance test: point the endpoint at a blackhole and assert exit code and wall time of a trivial command.
11. **Rule:** Offline default for usage telemetry is drop; no spool unless the owner decides otherwise. *Why:* the only unbounded precedent (next.js) shows the failure mode; Homebrew and Turborepo drop. *Verify:* no directory creation under cache/config dirs in the telemetry module: `git ls-files -z '*/telemetry*' | xargs -0 -r grep -E 'create_dir|mkdir|tempfile|_events_'`.
12. **Rule:** If a spool or local mirror exists, bound it (bytes, files, age), create it 0700/0600, evict oldest first, and test the bound. *Why:* none of next.js, dbt, gh-aw or .NET documents a bound. *Verify:* a test writing 2x the limit and asserting the size; grep for the constants.
13. **Rule:** A spool, mirror, or persisted queue MUST NOT contain request headers, `Authorization`, `OTEL_EXPORTER_OTLP_HEADERS` values, tokens or credential-bearing URLs; credentials are re-read at send time. *Why:* .NET's disk retry sends stored files "with the exporter's headers and credentials"; gh-aw needs explicit redaction. *Verify:* seed a canary secret in headers and env, run, then `grep -r CANARY <spool dir>` returns nothing.
14. **Rule:** Batch/CI producers write the local JSONL mirror first and export second; the mirror path is logged and uploaded as an artifact; sanitize it identically to the export. *Why:* gh-aw/dbt precedent; it is the count-check source and survives network failure. *Verify:* the mirror file exists and is non-empty after a run with the endpoint unset.
15. **Rule:** Do not depend on `OTEL_*_EXPORT_TIMEOUT` to bound Python exit time; wrap `shutdown()`/`force_flush()` in an explicit deadline. *Why:* issue 4555 (open as of 2026-12). *Verify:* grep Python entrypoints for `force_flush(timeout_millis=` or a thread-with-timeout wrapper.
16. **Rule:** If SDK self-metrics are used as a loss signal, state the stability (`otel.sdk.*` are Development as of 2026-12) and the opt-in (Java `otel.experimental.sdk.telemetry.version=latest`, Go `OTEL_GO_X_OBSERVABILITY`); do not make them the only check. *Why:* most SDKs do not emit them. *Verify:* the loss check in rule 1 exists independently.
17. **Rule:** Where gRPC or HTTP clients on .NET opt into disk retry, set `OTEL_DOTNET_EXPERIMENTAL_OTLP_DISK_RETRY_DIRECTORY_PATH` to a dedicated user-private directory and keep `..._CHECK_PERMISSIONS` at its default `true`. *Why:* experimental, and files carry credentials. *Verify:* grep for `CHECK_PERMISSIONS` set to `false` is a finding.

## AI-agent angle

| Typical mistake | Smallest mechanical check |
|---|---|
| Treats `BatchSpanProcessor` as lossless and ends with `shutdown()` | Rule 1 count check; grep for `OTEL_BSP_MAX_QUEUE_SIZE` beside bulk emit |
| Assumes the 2,048 queue default is a Collector setting (it is the SDK's; Collector is 1,000 requests) | Check config unit: `sizer` and `queue_size` together |
| Adds unlimited retry or `max_elapsed_time: 0` on a CLI path | grep `max_elapsed_time` and retry loops without a deadline |
| Retries on any non-2xx, including 400 or partial success | Test with a mock returning 400 and 200+`rejected_spans`; assert one attempt |
| Generates the event id inside the retry loop | Test: two attempts, same id |
| Writes headers into a "debug" spool or logs the full request | Canary-secret test (rule 13) |
| Assumes `OTEL_EXPORTER_OTLP_TIMEOUT` is milliseconds everywhere (spec text here: 10 s default with unit seconds on the exporter page, while Python 1.45.x code reading was not done) | UNVERIFIED unit in Python; probe with a blackhole endpoint and time it |
| Believes `otel.sdk.*` metrics are stable and present in every SDK | Check the SDK's own docs; spec says Development |
| Invents `OTEL_DOTNET_EXPERIMENTAL_OTLP_RETRY=disk` semantics (retention, size) | README states neither; only the 60 s resend and directory path are documented |
| Dedups by span name or timestamp instead of `(traceId, spanId)` | Section 4 D query |

## Contested / evolving

- Disk retry for .NET is still experimental and its permission model changed twice in six weeks (1.21.0 breaking change, 1.22.0-rc.1 further permission changes); trending towards strict-by-default.
- Collector batching: `batch` processor deprecation, default exporter batching v0.171.0 (Feb 2027), removal v0.177.0 (May 2027); sizing guidance will change with the sizer unit (as of 2026-12).
- SDK self-observability is Development; Java has a two-schema transition (`legacy` default, `latest` opt-in), Go's batch processor not yet covered by the cited PR; trending toward Stable but no date found.
- Whether `OTEL_*_EXPORT_TIMEOUT` should be enforced in Python: open since 2025-04-18, no consensus on how SDK and exporter timeouts interact.
- OTLP offers no idempotency key and the spec says it will not; proposals for one were not found in what I read (UNVERIFIED that none exist).
- Opt-out vs opt-in usage defaults belong to consent-and-optout, not decided here.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://opentelemetry.io/docs/specs/otlp/ | OTLP spec (primary) | 1.11.1, read 2026-12-04 | retry codes, partial success, duplicates |
| https://opentelemetry.io/docs/specs/otel/protocol/exporter/ | OTLP exporter spec (primary) | Stable, 2026-12 | 10 s total timeout, backoff with jitter |
| https://opentelemetry.io/docs/specs/otel/trace/sdk/ | Trace SDK spec (primary) | 2026-12 | batch processor defaults and overflow drop |
| https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | SDK env vars (primary) | Stable | BSP/BLRP names and defaults |
| https://opentelemetry.io/docs/specs/otel/trace/api/#spancontext | Trace API (primary) | 2026-12 | no SpanId uniqueness rule |
| https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/ | `otel.sdk.*` conventions (primary) | Development, 2026-12 | processed vs exported semantics |
| https://opentelemetry.io/docs/specs/otel/metrics/sdk/#self-observability | Metrics SDK self-observability | Development | SHOULD support |
| https://opentelemetry.io/docs/collector/internal-telemetry/ | Collector internal metrics (primary) | 2026-12 | loss-detection metrics |
| https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/exporterhelper/README.md | exporterhelper (primary) | main, 2026-12 | sending_queue and retry defaults |
| https://github.com/open-telemetry/opentelemetry-collector/blob/main/processor/memorylimiterprocessor/README.md | memory_limiter (primary) | main | refusal and retry semantics |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/extension/storage/filestorage/README.md | file_storage (primary) | main | fsync, recreate, perms |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/fileexporter/README.md | file exporter (primary) | main | rotation, stability alpha |
| https://opentelemetry.io/blog/2026/collector-batching-migration/ | batching migration blog | 2026, v0.171.0/v0.177.0 | queue sizing change |
| https://opentelemetry.io/docs/languages/java/sdk/ | Java SDK docs | 2026-12 | self-monitoring metrics opt-in |
| https://github.com/open-telemetry/opentelemetry-go/pull/7374 | Go PR | merged 2025-10-17, v1.39.0 | experimental processed metric |
| https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md | .NET OTLP exporter README | main, 2026-12 | disk retry env vars and security note |
| https://github.com/open-telemetry/opentelemetry-dotnet/releases | .NET releases | 1.20.1 to 1.22.0-rc.1 (2026-12-02) | disk retry hardening history |
| https://github.com/open-telemetry/opentelemetry-python/issues/4555 | Python issue | opened 2025-04-18, open | export timeout not enforced |
| https://github.com/open-telemetry/opentelemetry-swift/releases | Swift releases | 2.5.2 to 3.0.0 (year not shown) | swallowed exporter errors fixed |
| https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md | CloudEvents spec (primary) | 1.0.3-wip | source+id dedup rule |
| https://docs.getdbt.com/docs/fusion/telemetry | dbt Fusion telemetry | 2026-12 | JSONL/Parquet local files |
| https://github.github.com/gh-aw/reference/open-telemetry/ | gh-aw OTel reference | 2026-12 | `otel.jsonl` mirror, sanitization, bounded retries |
| https://go.dev/doc/telemetry | Go telemetry (primary) | 2026-12 | mmap counters, local mode default |
| https://raw.githubusercontent.com/vercel/next.js/canary/packages/next/src/telemetry/storage.ts | next.js source (primary) | canary, 2026-12 | unbounded spool, 5 s abort |
| ocx-sh/ocx `.claude/rules/subsystem-ci.md`, `taskfiles/telemetry.taskfile.yml:85-91`, `scripts/bep_to_otlp.py:14,598-612,718` | fleet evidence (local) | 2026-12 | proven loss mode and the count check |
| `.agents/research/telemetry-audit/{fleet-inventory,invocation-chains,exemplars}.md` | grounding audits (local) | 2026-12 | event-id gap, precedent transports |
