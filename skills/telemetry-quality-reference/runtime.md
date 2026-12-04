---
title: Exit, Flush, Delivery and Spool Rules
summary: The TEL-RUN rows for telemetry in short-lived processes, covering the one exit deadline, exit budgets, dead-endpoint identity, processor choice, a single request, hard exit and panic, signals, short-process metrics, delivery proof, queue sizing, retries, the dedup key, and offline spools
---

# Exit, Flush, Delivery and Spool Rules

Owns what a short-lived process must do with telemetry on its way out: bound the wait, keep exit code and stdout identical, flush before a hard exit, prove that bulk data landed, and keep a spool safe. URL construction, the protocol, timeout units, kill switches and precedence are the TEL-CFG rows. Whether telemetry may run at all is the TEL-USE rows. What a payload may hold is the TEL-PRIV rows. Per-language flush calls are the language rows (TEL-RS, TEL-PY, TEL-TS, TEL-GO, TEL-CS, TEL-JAVA, TEL-SW, TEL-CPP). Collector queue and memory settings are the TEL-PIPE rows.

Contents: [Dates and Versions](#dates-and-versions) · [Source Lists](#source-lists) ·
[Exit and Flush](#exit-and-flush) · [Delivery](#delivery) · [Retries and Spools](#retries-and-spools) ·
[What Agents Get Wrong Here](#what-agents-get-wrong-here)

## Dates and Versions

Read 2026-12-04. Re-check a row when an SDK named below ships a minor release, or after 6 months.

| Fact | Value (as of 2026-12) | Source and source date | Rows |
|---|---|---|---|
| SDK timeout parameters | Rust 0.33.1: tracer `force_flush()` is a hard 5 s, meter `shutdown_with_timeout` ignores its argument (5 s), meter `force_flush` is unbounded. Python 1.45.3: batch `force_flush(timeout_millis)` is ignored, `MeterProvider.force_flush` raises on timeout, the batch export timeout is not enforced ([open issue](https://github.com/open-telemetry/opentelemetry-python/issues/4555)). JS 3.1.2: `shutdown()` has no timeout and rejects. Go 1.48.0: the context decides. Java 1.68.0: `close()` joins 10 s. .NET 1.21.0: `Timeout.Infinite`. All probed | probes, 2026-12-04 | 01, 02, 03 |
| Batch defaults | BSP queue 2048, delay 5000 ms, batch 512, export timeout 30000 ms. BLRP delay 1000 ms. Metric interval 60000 ms | [trace SDK spec](https://opentelemetry.io/docs/specs/otel/trace/sdk/), 2026-12-04 | 08, 10 |
| Collector `sending_queue` | default `queue_size` 1000, sizer `requests`. The `batch` processor is deprecated; exporter batching becomes the default in v0.171.0 and the processor is removed in v0.177.0, as announced | [migration post](https://opentelemetry.io/blog/2026/collector-batching-migration/), 2026 | 10 |
| SDK self-metrics `otel.sdk.*` | Development status. Java needs `otel.experimental.sdk.telemetry.version=latest`. Go needs `OTEL_GO_X_OBSERVABILITY` (simple processor only, v1.39.0) | [semconv](https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/), 2026-12-04 | 09 |
| Rust retries | on by default since 0.33.0 | probe, 2026-12-04 | 11 |
| Exit budgets of shipped tools | dotnet: 100 ms success, 300 ms error, 5000 ms CI (one shared budget). turborepo 1000 ms. dagger 1000 ms. gh 2 s in a detached child. next.js 5 s abort | [dotnet source](https://raw.githubusercontent.com/dotnet/sdk/main/src/Cli/dotnet/Telemetry/TelemetryClient.cs), HEAD 2026-12-04 | 02 |
| Spec and SDK releases probed | spec v1.63.0 (2026-11-23). Rust 0.33.1, Python 1.45.3, JS sdk-trace 3.1.2, Go 1.48.0, Java 1.68.0, .NET 1.21.0 | [spec releases](https://github.com/open-telemetry/opentelemetry-specification/releases), 2026-12-04 | all |
| The 5000 ms cap, the 500 and 2000 ms defaults, `expected + 1024`, the spool bounds | **pinned** house numbers, argued from the measurements above, not spec values. An adopter overrides once | none | 02, 10, 15 |

Measured on Linux only. Windows and macOS exit behaviour was not measured. One earlier count of "2 of 10,000 rejected" came from a shared host where foreign spans reached the port; it is unverified and no row rests on it.

## Source Lists

A grep over an empty list prints nothing, which reads as a pass. Define the lists once in the shell, run the canaries, then run the blocks. `"$@"` adds pathspecs. Run from the repository root; `git ls-files` prints paths relative to the current directory.

```sh
CHECKS=.claude/skills/telemetry-quality-reference/checks
tel_src() { git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*telemetry*' ':(glob)**/*telemetry*/**' ':(glob)**/otel*' ':(glob)**/otel*/**' ':(glob)**/*_otel*' ':(glob)**/*-otel*' ':(exclude,glob)**/*.md' ':(exclude,glob)**/*test*' ':(exclude,glob)**/*test*/**' ':(exclude,glob).agents/**' ':(exclude,glob).claude/**' "$@"; }
src_files() { git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.rs' ':(glob)**/*.go' ':(glob)**/*.py' ':(glob)**/*.ts' ':(glob)**/*.js' ':(glob)**/*.cs' ':(glob)**/*.java' ':(exclude,glob)docs/**' ':(exclude,glob).agents/**' ':(exclude,glob).claude/**' "$@"; }
ci_files() { git ls-files -z --cached --others --exclude-standard -- ':(glob).github/**' ':(glob)**/*.yml' ':(glob)**/*.yaml' ':(glob)**/*.sh' ':(glob)**/*Dockerfile*' ':(exclude,glob).agents/**' ':(exclude,glob).claude/**' "$@"; }
# canary: any output means a list is empty
tel_src | tr '\0' '\n' | awk 'END { if (NR == 0) print "canary: tel_src lists nothing" }'
src_files | tr '\0' '\n' | awk 'END { if (NR == 0) print "canary: src_files lists nothing" }'
ci_files | tr '\0' '\n' | awk 'END { if (NR == 0) print "canary: ci_files lists nothing" }'
```

An adopter that keeps telemetry code outside a `telemetry`, `otel` or `otlp` path gets an empty `tel_src`: widen the first function to its own directory before trusting a pass.

## Exit and Flush

`BIN` is the tool under test and `CMD` a representative command. `TOOL_VAR` is the tool's own telemetry variable. Block `TEL-RUN-03 gate` runs the dead-endpoint check; the TEL-RUN-01 and TEL-RUN-02 findings come from the same run.

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| TEL-RUN-01 | Run every telemetry exit path under one absolute deadline, computed once on a monotonic clock and enforced from outside the SDK (an async timeout that aborts the task, a worker thread joined against the deadline, `Promise.race`, one shared `context.WithTimeout`). Never give each signal its own timeout. Never treat an SDK timeout argument as the bound. | SDK bounds lie (Dates and Versions, "SDK timeout parameters"). Go with `context.Background()` waited 2 x 10 s. A shared 1 s context ended at 1.07 s. | Locator: see block TEL-RUN-01. The exit function must compute `now + budget` once, and each hit must sit inside that scope; a grep cannot see scope. Gate: block TEL-RUN-03 gate. | MUST |
| TEL-RUN-02 | Default the exit budget to at most 500 ms interactive and at most 2000 ms non-interactive (CI), whatever the exit code. Cap any override at 5000 ms. Expose one tool-scoped override variable in whole milliseconds, validated 1-5000. A bad value falls back to the default with one warning that names the variable, never its value. If the tool reads `OTEL_EXPORTER_OTLP_TIMEOUT`, parse milliseconds and apply the same cap. Count telemetry inside any existing shutdown grace (runtime `shutdown_timeout`, `atexit`), never on top of it. Covers usage, run-level and exit-path telemetry. Bulk exporters (TEL-RUN-09, TEL-RUN-10, TEL-RUN-16) are bounded by their step timeout and the exporter timeout instead. | Live round trips measured 20-140 ms. Shipped tools sit between 100 ms and 5 s (Dates and Versions). The spec's 10 s exporter default covers all retries, so a 2 s cap on a bulk exporter would contradict TEL-RUN-16. A failure is the record most worth keeping, so the budget does not shrink on a non-zero exit. | See block TEL-RUN-02: it prints any range bound above 5000. A unit test feeds `5001` and expects the default. Worst-case exit is max(deadline, other shutdown), not the sum. | SHOULD |
| TEL-RUN-03 | With the endpoint dead, the exit code and stdout are byte-identical to a telemetry-off run, and the added wall time is at most budget + 250 ms. stderr gains at most one debug line, and only under the debug switch. Telemetry never panics or throws out of the exit path. | A rejected Node `shutdown()` turned exit 0 into 1 in 4 of 4 runs. The spec says SDKs "MUST NOT throw unhandled exceptions" ([error handling](https://opentelemetry.io/docs/specs/otel/error-handling/)). | Gate: block TEL-RUN-03 gate (black hole and refused port, median of 3). Locator: block TEL-RUN-03 stdout prints nothing. | MUST |
| TEL-RUN-04 | Never construct a simple span or log processor with a network exporter in a CLI, CI step, test run or batch job. Tests use in-memory exporters. | It blocks `span.end()` on the caller's thread for 15 to more than 120 s against a dead endpoint, and was slower live (371-458 ms against 215-273 ms for batch). | See block TEL-RUN-04: prints only in-memory test fixtures. | MUST |
| TEL-RUN-05 | Send tool-built run-level records (a usage event, one root span, a few counters) as one bounded request with no SDK pipeline and retries off. Adopt an SDK batch pipeline only when library instrumentation needs SDK context or the process emits many spans, and then guard its flush under TEL-RUN-01. Import, build and connect nothing until telemetry is armed; lazy-import the SDK in Python and Node. | One request took 70-139 ms live, against 215-682 ms for SDK variants. SDK import cost +56 ms in Node and +86 ms in Python, and `OTEL_SDK_DISABLED` saved none of it. | See block TEL-RUN-05: each SDK manifest line needs a one-line reason beside the dependency. The unarmed `strace` run must count 0 connects. | SHOULD |
| TEL-RUN-06 | Flush explicitly, inside the deadline, before every `process::exit`, `os.Exit`, `process.exit`, `os._exit` or `sys.exit`. A `Drop`, `defer` or `atexit` flush is a backstop only. A binary built with `panic = "abort"` sends nothing on panic. With unwind, the normal exit path's bounded flush runs after the panic is caught and carries only allow-listed fields (TEL-PRIV-07). A panic hook never opens a connection (TEL-PRIV-12). | A hard exit delivered 0 in all four probed languages. `panic = "abort"` delivered 0. Python `atexit` blocked 15.7 s. Rust `Drop` blocked 10 s. | Rust: `clippy.toml` bans `std::process::exit` outside one exit helper (block TEL-RUN-06 clippy). Other languages: see block TEL-RUN-06; read each hit for a preceding flush. Each `panic = "abort"` hit must belong to a never-send build. | MUST |
| TEL-RUN-07 | CI steps and batch jobs install a SIGTERM and SIGINT handler that runs the same bounded flush and exits `128 + signo`. A second signal exits at once. An interactive tool that drops its record on Ctrl-C says so in its telemetry page. | Without a handler all four languages delivered 0. With one, all four delivered within 15-170 ms of the signal and exited 143. Runners cancel with SIGTERM. | See block TEL-RUN-07: exit 143 and at least one request in the sink log. | SHOULD |
| TEL-RUN-08 | Send metrics from a process shorter than the export interval in the exit flush, or not at all. A batch job running longer than about 10 s lowers `OTEL_METRIC_EXPORT_INTERVAL`. | The periodic interval defaults to 60000 ms, so a short job exports nothing unless something flushes at exit ([metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)). | A unit test asserts the exit path calls the meter provider flush. Locator: block TEL-RUN-08 lists the interval set in CI and job env; a long job with no hit is a finding. | SHOULD |

```sh
# TEL-RUN-01: SDK flush and shutdown calls in telemetry code (trait definitions filtered out); read each hit's scope
tel_src | xargs -0 -r grep -n -H -E -e '[.](shutdown_with_timeout|force_flush|forceFlush|shutdown|Shutdown|ForceFlush)\(' -- | grep -v -E -e 'fn (shutdown|force_flush)'
# TEL-RUN-02: budget constants, then any bound above 5000 (the second grep prints nothing when compliant)
tel_src | xargs -0 -r grep -n -H -E -e '(TIMEOUT|BUDGET)_(MS|MILLIS)' -e 'EXIT_BUDGET' -e 'exitBudget' -- | grep -E -e '(=|[.][.]=?) *(5_?00[1-9]|5_?0[1-9][0-9]|5_?[1-9][0-9]{2}|[6-9]_?[0-9]{3}|[1-9][0-9]_?[0-9]{3,})([^0-9_]|$)'
# TEL-RUN-03 gate: one command, off against a black hole and a refused port; findings print, exit 1
python3 -I "$CHECKS"/exit_budget.py --budget-ms 500 --tool-var "$TOOL_VAR" -- "$BIN" "$CMD"
# TEL-RUN-03 stdout: stdout writes in telemetry code (stderr macros excluded). Prints nothing
tel_src ':(exclude,glob)**/*.yml' ':(exclude,glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e '(^|[^e])println!' -e '(^|[^a-zA-Z_.])print\(' -e 'console[.]log' -e 'fmt[.]Print' --
# TEL-RUN-04: simple processors. Prints only in-memory test fixtures
src_files | xargs -0 -r grep -n -H -E -e 'with_simple_exporter' -e 'Simple(Span|LogRecord|Export|ActivityExport)Processor' -e 'NewSimpleSpanProcessor' -e 'ExportProcessorType[.]Simple' --
# TEL-RUN-05: SDK manifest lines (each needs a one-line reason beside it), then an unarmed run that must connect nowhere
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/Cargo.toml' ':(glob)**/pyproject.toml' ':(glob)**/package.json' | xargs -0 -r grep -n -H -E -e 'opentelemetry[-_]sdk' -e '@opentelemetry/sdk-' --
strace -f -qq -e trace=connect -o "$TMPDIR/connect.txt" "$BIN" "$CMD"; grep -c -E -e 'AF_INET6?' "$TMPDIR/connect.txt"   # expect 0 (Linux only)
# TEL-RUN-06 clippy: add to clippy.toml disallowed-methods, then allow it only in the exit helper
#   { path = "std::process::exit", reason = "exit through the helper that runs the bounded telemetry flush" }
# TEL-RUN-06: hard exits outside tests (locator), then abort profiles (comments skipped)
src_files ':(exclude,glob)**/*test*' | xargs -0 -r grep -n -H -E -e 'os[.]Exit' -e 'process[.]exit' -e 'os[.]_exit' -e 'sys[.]exit' --
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/Cargo.toml' | xargs -0 -r grep -n -H -E -e '^[[:space:]]*panic[[:space:]]*=[[:space:]]*"abort"' --
# TEL-RUN-07: SINK_LOG is the request log of the local OTLP sink; expect exit=143 and a count of 1 or more
"$BIN" "$LONG_CMD" & pid=$!; sleep 0.2; kill -TERM "$pid"; wait "$pid"; echo "exit=$?"
wc -l < "$SINK_LOG"
# TEL-RUN-08: the interval set in job env (locator)
ci_files | xargs -0 -r grep -n -H -E -e 'OTEL_METRIC_EXPORT_INTERVAL"?[:=] *"?[0-9]+' --
```

## Delivery

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| TEL-RUN-09 | Pair every bulk export (JUnit, BEP, NDJSON upload) with an expected count taken from the source of truth (a report, the build graph, the input list). A verifier outside the exporter compares it with the landed count after a settle delay and prints both numbers on a mismatch. A hand-written OTLP client counts `partial_success.rejected_*` as loss. Never treat exit 0, HTTP 2xx, `shutdown()` returning `Ok` or `otel.sdk.*` self-metrics alone as proof of delivery. | 13.2 percent and 69 percent silent loss with exit 0 in two measured exporters. Partial success is HTTP 200 and MUST NOT be retried. `otel.sdk.*` is Development and absent from most SDKs (as of 2026-12). Rust 0.33.1 returns `Ok` after a failed final export. | Gate: block TEL-RUN-09 (`count_check.py --expected` exits 1 when landed is short, over, or has duplicates). Locator: the same block lists the `partial_success` read of each hand-written client. | MUST |
| TEL-RUN-10 | Size the SDK queue from the workload: `OTEL_BSP_MAX_QUEUE_SIZE` and `OTEL_BLRP_MAX_QUEUE_SIZE` at least `expected + 1024`, derived from a count, never a literal. Keep the batch size at most 512. Size a Collector `sending_queue` in its sizer unit (default `requests`, 1000) with headroom, and alert on `otelcol_exporter_enqueue_failed_*` and `otelcol_receiver_refused_*` above 0. | The SDK default of 2048 dropped silently: 1,322 of 10,000 spans lost with exit 0. The Collector default of 1000 requests accepted 1000 of 10,000 one-span requests and refused the rest with 503. Go, .NET and Java dropped 1,416, 2,440 and 440 in a burst of 5,000, 5,000 and 3,000 at 2048. | See block TEL-RUN-10: part (a) prints nothing when every queue size is computed `+ 1024`. Part (b) belongs to the repository that holds the production Collector config. | MUST |

```sh
# TEL-RUN-09: the gate (EXPORT_DIR holds .jsonl or .jsonl.gz, N is the count from the source of truth), then the partial_success locator
python3 -I "$CHECKS"/count_check.py --expected "$N" "$EXPORT_DIR"
src_files | xargs -0 -r grep -n -H -E -e 'rejected_(spans|log_records|data_points)' -e 'partial_success' --
# TEL-RUN-10 (a): every queue-size assignment is computed "+ 1024". Prints nothing
ci_files | xargs -0 -r grep -n -H -E -e 'OTEL_B(SP|LRP)_MAX_QUEUE_SIZE"?[:=]' -- | grep -v -E -e '[+] *1024'
src_files | xargs -0 -r grep -n -H -E -e 'OTEL_B(SP|LRP)_MAX_QUEUE_SIZE[]"'"'"']*[[:space:]]*[:=]' -- | grep -v -E -e '[+] *1024'
# TEL-RUN-10 (b): only in the repository holding the production Collector config
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*.yml' ':(glob)**/*.yaml' | xargs -0 -r grep -n -H -E -e 'sending_queue' -e 'queue_size' -e 'sizer' --
```

## Retries and Spools

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| TEL-RUN-11 | An interactive CLI sends one attempt and disables SDK retries explicitly (`RetryPolicy::disabled()` in Rust). No exporter, interactive or batch, retries a partial success, an HTTP 400, or any 4xx or 5xx outside the spec's retryable set. | Retries enabled by default in Rust 0.33.0 produced 7 s and 20 s tails. The spec says the client "MUST NOT retry the request when it receives a partial success" and that other 4xx or 5xx codes "MUST NOT be retried" ([OTLP](https://opentelemetry.io/docs/specs/otlp/)). | See block TEL-RUN-11: lists each Rust file that builds an exporter and never disables retries; prints nothing. Test: a mock returning 400, then 200 with `rejected_spans`, sees one attempt each. For other languages read the retry config. | MUST |
| TEL-RUN-12 | Give every exported usage record a dedup key fixed when the record is created and reused on every resend or replay. For a one-record-per-invocation CLI, the invocation id (TEL-PRIV-13) is that key. Deterministic span ids follow TEL-CI-02 and TEL-CI-03. Dedup on `(traceId, spanId)`, never on name or timestamp. | OTLP is at-least-once, so a resend can duplicate data ([OTLP known limitations](https://opentelemetry.io/docs/specs/otlp/)). A double send gave 500 duplicate rows that `DISTINCT ON (traceId, spanId)` removed. | Gate: a unit test serialises one record twice and through the retry path and asserts equal ids. Locator: block TEL-RUN-12. Store side: `count_check.py` reports duplicates after a double send. | SHOULD |
| TEL-RUN-13 | Offline, interactive usage telemetry drops the record and keeps no spool. CI and batch producers write a local JSONL OTLP mirror first and export second. The mirror is sanitised exactly like the export, logged by path, and uploaded as the run's artifact. | brew and turborepo drop the record. next.js spools with no bound. The mirror is the count-check source and survives network loss. | See block TEL-RUN-13: (a) lists file writes in telemetry code, and none may be in the usage path (discard test modules). (b) runs in CI with the endpoint unset and must print 1 or more. | SHOULD |
| TEL-RUN-14 | A spool, mirror or persisted queue stores the payload only. It never holds request headers, `Authorization`, `OTEL_EXPORTER_OTLP_HEADERS` values, tokens or URLs with userinfo. Credentials are re-read at send time. | .NET disk retry sends stored files "with the exporter's headers and credentials" ([README](https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md)), so stored credentials are never needed. The storage sibling of TEL-CORR-06. | See block TEL-RUN-14: plant `CANARY` in the headers and env, run, and the spool holds no file containing it. | MUST |
| TEL-RUN-15 | Bound a spool, mirror or persisted queue in bytes, files and age, oldest dropped first (suggested, unsourced: 5 MiB, 100 files, 7 days). Keep it in a 0700 directory with 0600 files and follow no symlink. | No precedent documents a bound, so the numbers are argued. The .NET README says only the application's user should write to the storage directory, which supports the mode but not the numbers. | See block TEL-RUN-15: prints nothing when every directory is 700 and every file 600. A test writes twice the limit and asserts the size. | CONSIDER |
| TEL-RUN-16 | A batch or CI exporter retries only the spec's retryable set (HTTP 408, 429, 502, 503, 504, and gRPC's transient codes), honours `Retry-After`, backs off exponentially with jitter, and keeps every attempt inside one exporter timeout that is not reset per attempt. | The OTLP spec says those requests "SHOULD be retried", the client "SHOULD honour" `Retry-After`, and "SHOULD implement an exponential backoff strategy". The exporter timeout covers all retries ([exporter spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/protocol/exporter.md)). | Read the retry code: one status set, one deadline computed before the first attempt. A mock returning 503 with `Retry-After: 1` sees a delayed second attempt and none after the timeout. | SHOULD |

```sh
# TEL-RUN-11: Rust files that build an exporter and never name RetryPolicy::disabled. Prints nothing
src_files ':(glob)**/*.rs' | HAS='(Log|Span|Metric)Exporter::builder\(' LACKS='RetryPolicy::disabled' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# TEL-RUN-12: where the dedup key is minted (locator)
tel_src | xargs -0 -r grep -n -H -i -E -e 'event[._]id' -e 'record[._]id' -e 'dedup' -e 'idempot' --
# TEL-RUN-13 (a): file writes in telemetry code; discard hits in test modules
tel_src ':(exclude,glob)**/*.yml' ':(exclude,glob)**/*.yaml' ':(exclude,glob)**/Cargo.toml' | xargs -0 -r grep -n -H -E -e 'create_dir' -e 'OpenOptions' -e 'File::create' -e 'fs::write' -e 'os[.]makedirs' --
# TEL-RUN-13 (b): in CI with the endpoint unset; expect 1 or more
find "$MIRROR_DIR" -name '*.jsonl' -size +0c -print | grep -c -E -e 'jsonl$'
# TEL-RUN-14: with CANARY in OTEL_EXPORTER_OTLP_HEADERS and the env, run the tool, then (prints nothing)
find "$SPOOL" -type f -print0 | xargs -0 -r grep -l -F -e CANARY --
# TEL-RUN-15: prints nothing
find "$SPOOL" -type d ! -perm 700
find "$SPOOL" -type f ! -perm 600
```

## What Agents Get Wrong Here

1. **Trusting the SDK to bound exit.** Ending `main` with `provider.shutdown()`, passing the budget to `shutdown_with_timeout(d)` or `force_flush(1000)`, `context.Background()` in Go, `await sdk.shutdown()` with no `catch`. The call takes a timeout and passes against a live Collector (TEL-RUN-01, TEL-RUN-03).
2. **"Simple is safer at exit".** Guides recommend the simple processor so that no span is lost. It blocks 15 to 120 s on a dead endpoint (TEL-RUN-04).
3. **Exit status as delivery proof.** Leaving the 2048 queue at its default, reading HTTP 200 as all delivered, confusing the SDK queue (spans) with the Collector queue (requests), treating `otel.sdk.*` as stable and present (TEL-RUN-09, TEL-RUN-10).
4. **Relying on implicit lifecycle hooks.** A `Drop`, `defer` or `atexit` flush, `os.Exit` after a deferred flush, `panic = "abort"` with a `Drop` guard, no SIGTERM handler (TEL-RUN-06, TEL-RUN-07).
5. **Unbounded retry and a leaky spool.** Retrying any non-2xx including 400 and partial success, `max_elapsed_time: 0`, minting the event id inside the retry loop, writing headers into a debug spool (TEL-RUN-11, TEL-RUN-12, TEL-RUN-14, TEL-RUN-16).
6. **A new pipeline for one usage ping.** An SDK batch pipeline, a periodic reader and a resource detector for a single record, imported before the gate is read (TEL-RUN-05).
7. **Spec-literal env assumptions** about kill switches, timeout units and default protocols are TEL-CFG rows, not exit rows. Read them before touching the exporter's environment.
