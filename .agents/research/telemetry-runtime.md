---
title: "Telemetry runtime: exit and flush, delivery and loss, and the OTEL_* configuration contract"
topic: telemetry-runtime
model: claude-opus-5-5
date: 2026-12-04
consolidates:
  - .agents/research/telemetry-runtime/exit-and-flush.md
  - .agents/research/telemetry-runtime/delivery-and-loss.md
  - .agents/research/telemetry-runtime/env-config-contract.md
  - .agents/research/telemetry-runtime/scratch/exit-and-flush/ (run.py, results.json, summary.md, initcost.py, exitmodes/, verify-telemetry-exit.sh)
  - .agents/research/telemetry-runtime/scratch/delivery-and-loss/ (run.sh, sdk_run.sh, count.py, experiment-*.log, dedup-query.log)
  - .agents/research/telemetry-runtime/scratch/env-config-contract/ (grid.sh, *-grid.txt, code-vs-env.txt)
  - .agents/research/telemetry-languages/lang-rust.md (OBS-12 section 10 only)
  - .agents/research/telemetry-audit/fleet-inventory.md
  - .agents/research/telemetry-audit/invocation-chains.md
  - .agents/research/telemetry-audit/catalog-inventory.md
  - .agents/research/telemetry-audit/exemplars.md
  - .agents/research/telemetry-correlation.md (landed; IDs referenced, not restated)
  - .agents/research/telemetry-usage.md (landed; IDs referenced, not restated)
---

# Telemetry runtime

Shorthands: [exit] = [exit-and-flush](telemetry-runtime/exit-and-flush.md),
[loss] = [delivery-and-loss](telemetry-runtime/delivery-and-loss.md), [cfg] =
[env-config-contract](telemetry-runtime/env-config-contract.md), [rs] =
[lang-rust](telemetry-languages/lang-rust.md), [fleet] =
[fleet-inventory](telemetry-audit/fleet-inventory.md), [chains] =
[invocation-chains](telemetry-audit/invocation-chains.md), [cat] =
[catalog-inventory](telemetry-audit/catalog-inventory.md). Landed groups:
`TEL-CORR-*`/`TEL-CI-*` ([correlation](telemetry-correlation.md)),
`TEL-USE-*`/`TEL-PRIV-*` ([usage](telemetry-usage.md)).

## Verdict

1. **One deadline, enforced outside the SDK.** At the start of the exit path the tool computes `deadline = now + budget` once on a monotonic clock. Every telemetry step (probe, id read, encode, DNS, TLS, send, each provider shutdown) runs inside it. The bound is an async timeout that aborts the task, a worker thread joined against the deadline, a promise race, or one shared Go context. SDK timeout parameters are never the bound: Rust 0.33.1 `SdkMeterProvider::shutdown_with_timeout` ignores its argument (6 s for a 1 s budget), Python 1.45.3 `force_flush(timeout_millis)` ignores it (10 s), .NET defaults to `Timeout.Infinite`, and Java `close()` joins 10 s ([exit] §2, §4.3).
2. **Exit budget numbers.** At most 500 ms interactive, at most 2000 ms in CI and other non-interactive runs, a hard cap of 5000 ms for any override. One tool-scoped override variable in whole milliseconds, validated 1-5000. The budget does **not** shrink on a non-zero exit. [exit] proposed 300 ms there, citing dotnet's error tier, but dotnet gives its error path *more* time than success (300 ms versus 100 ms, `TelemetryClient.cs:262-316`). A failure is also the record most worth keeping. The budget covers usage, run-level and exit-path telemetry only. Dedicated export steps (a JUnit or BEP push whose whole job is telemetry) are bounded by their step timeout and the exporter timeout, not by this budget (TEL-RUN-02).
3. **Never use the simple processor** with a network exporter in a CLI, CI step, test run or batch job. It blocked the caller's thread 15 s (Rust), 20 s (Go, Python) and more than 120 s (Node) against a dead endpoint, and it was no faster against a live collector ([exit] §4).
4. **Pipeline choice.** A tool sending the records it builds itself (a usage event, one root span, a few counters) uses **one bounded request with no SDK pipeline and retries off**. It costs 70-139 ms live and exactly the cap when the endpoint is dead; init is 2-4 ms in Rust and Go ([exit] §4.1, §5). An SDK batch pipeline with a guarded flush is used only when library instrumentation needs SDK context or the process emits many spans. Bulk exporters (JUnit, BEP) use a batch pipeline with a sized queue and an expected-count check.
5. **Exit code 0, HTTP 2xx and `shutdown()` returning `Ok` prove nothing about delivery.** Measured: 1,322 of 10,000 spans dropped at the default 2,048 queue with exit 0 ([loss] §4 A). The fleet lost 5,690 of 8,250 the same way ([fleet] smell 1). Every bulk export is checked by an out-of-band expected count. Queues are sized `expected + 1024`.
6. **Retries.** An interactive CLI makes one attempt, with retries disabled explicitly (Rust 0.33.0 turned them on by default, [rs] rule 4). No exporter retries a partial success or a non-retryable 4xx/5xx (spec MUST NOT). Batch and CI exporters should retry only the spec's transient codes, inside one non-resetting exporter timeout ([OTLP](https://opentelemetry.io/docs/specs/otlp/): SHOULD).
7. **`OTEL_SDK_DISABLED` is not a portable kill switch.** Only case-insensitive `true` counts; `1`, `yes` and empty are ignored by every probed SDK. Rust, Go and Swift ignore the variable entirely. Where honoured, it disables recording, not module load ([cfg] §8, [exit] §5). The truth table is under Dated facts. The tool's own gate reading it stays `TEL-USE-06`.
8. **Timeout-unit trap.** The spec says integer milliseconds. Python 1.45.3 reads `OTEL_EXPORTER_OTLP_TIMEOUT` as seconds (probed: `5000` waited 5000 s, `1` gave 1005 ms). A tool parses milliseconds and never sets the variable for a child whose SDK it does not know.
9. **Protocol.** Always set `OTEL_EXPORTER_OTLP_PROTOCOL` and an explicit `http://`/`https://` scheme next to every endpoint you ship. This program does not assert Python's default; the languages consolidation settles it. Go's exporter defaults to `https://localhost:4318`.
10. **`OTEL_CONFIG_FILE`: tools with a hand-built exporter do not implement it**, as of 2026-12. The Rust SDK ignores the file (probed on 0.33.1) and Swift 3.0.0 reads no such variable ([cfg] §7), and a YAML schema parser for one usage ping is cost without a user. When the variable is set, such a tool must not half-read. It ignores the `OTEL_*` exporter and resource variables (the spec says the file replaces them), keeps honouring every off source, and logs one debug line. SDK-based tools in Python, JS, Java, Go contrib and C++ may delegate the file to the SDK ([cfg] §4).
11. **`OTEL_<SIGNAL>_EXPORTER=none` is an off source.** It turns that signal off in the tool's own gate. TEL-CFG-05 places it one rung below `OTEL_SDK_DISABLED`; the landed `TEL-USE-03` ladder does not list that rung yet, so [usage](telemetry-usage.md) needs the amendment (owner question 8). This settles the ocx-versus-grim divergence that [usage](telemetry-usage.md) left to this group: ocx honours it, grim does not.
12. **Contaminated counts.** [loss] §4 B flagged one run: `queue_size: 10000` "rejected 2 of 10,000" because four foreign spans (`js.root`, `ocx`, `smoke`, `toycli`) from parallel sessions on the shared host reached the published port. That count is **unverified** and no rule rests on it. The rerun on a moved port (10,000 of 10,000 at `queue_size: 11000`) stands. No other dive flagged contamination.

## The ruleset

Severity per the contract: measured or spec-backed is MUST or SHOULD; argued only is CONSIDER. A row's severity is the strongest one its sources carry; a mixed row is split. The Verification column names the gate; every runnable command is in [Checks](#checks), in plain shell, never inside a table cell. Three scripts are **pending** and are not runnable in any audited tree today (checked 2026-12-04): `checks/exit_budget.py` (verified form: [exit] scratch `verify-telemetry-exit.sh`), `checks/count_check.py` (verified form: [loss] scratch `count.py`) and `checks/sigterm.sh`. All three land with `telemetry-quality-reference`, as does `facts.md`.

### Exit, flush, delivery (`TEL-RUN`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-RUN-01 | Run every telemetry exit path under one absolute deadline, computed once, enforced from outside the SDK (async timeout plus abort, worker thread joined with a deadline then exit, `Promise.race`, one shared `context.WithTimeout`). Never give each signal its own timeout, and never treat an SDK timeout argument as the bound. | SDK bounds lie (Dated facts, "SDK timeout parameters"). Go with `context.Background()` waited 2 x 10 s; a 1 s shared context gave 1.07 s ([exit] §4.3). | Manual: the exit function computes `now + budget` exactly once, and each hit of the TEL-RUN-01 locator sits inside that scope. The locator cannot see scope. Gate: TEL-RUN-03's black-hole run (pending script). | MUST |
| TEL-RUN-02 | Default the exit budget to at most 500 ms interactive and at most 2000 ms non-interactive (CI), whatever the exit code. Cap any override at 5000 ms. Expose one tool-scoped override variable in whole milliseconds, validated 1-5000; a bad value falls back to the default with one warning that names the variable, never its value. If the tool reads `OTEL_EXPORTER_OTLP_TIMEOUT`, parse it as milliseconds and apply the same cap. Count telemetry inside any existing shutdown grace (runtime `shutdown_timeout`, `atexit`), never on top of it. Applies to usage, run-level and exit-path telemetry. Bulk exporters (TEL-RUN-09, -10, -16) are bounded by their step timeout and the exporter timeout, not by this budget. | Live round trips measured 20-140 ms. Bounded exemplars sit between 100 ms and 5 s (dotnet 100/300/5000, turborepo 1000, dagger 1000, gh 2000, next.js 5000; [exit] §6). grim adds up to 1 s of runtime shutdown after its export deadline ([exit] §10). The spec's 10 s exporter default covers all retries ([exporter](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/protocol/exporter.md)), so a 2 s cap on a bulk exporter would contradict TEL-RUN-16. | TEL-RUN-02 check flags any range bound above 5000 (it finds ocx's `1..=10_000`). A unit test feeds `5001` and expects the default. Worst-case exit = max(deadline, other shutdown), not the sum. | SHOULD |
| TEL-RUN-03 | With the endpoint dead, the tool's exit code and stdout are byte-identical to a telemetry-off run, and the added wall time is at most budget + 250 ms. stderr gains at most one debug line, and only under the debug switch. Telemetry never panics or throws out of the exit path. | Node's rejected `shutdown()` turned exit 0 into 1 in 4 of 4 runs. Spec: SDKs "MUST NOT throw unhandled exceptions" ([error handling](https://opentelemetry.io/docs/specs/otel/error-handling/)). | Gate (script pending): `checks/exit_budget.py` against a black hole, `192.0.2.1:4318` and `127.0.0.1:1`, median of 3 runs per shape. Until it lands, run [exit] scratch `verify-telemetry-exit.sh`. TEL-RUN-03 check prints nothing. | MUST |
| TEL-RUN-04 | Never construct a simple span or log processor with a network exporter in a CLI, CI step, test run or batch job. Tests use in-memory exporters. | It blocks `span.end()` on the caller's thread for 15 to more than 120 s against a dead endpoint, and is slower live (371-458 ms versus 215-273 ms batch) ([exit] §4). | TEL-RUN-04 check prints only in-memory test fixtures (Rust, Go, Python, JS, Java and .NET spellings). | MUST |
| TEL-RUN-05 | Send tool-built run-level records (a usage event, one root span, a few counters) as one bounded request with no SDK pipeline and retries off. Adopt an SDK batch pipeline only when library instrumentation needs SDK context or the process emits many spans, and then guard its flush per TEL-RUN-01. Import, build and connect nothing until telemetry is armed; lazy-import the SDK in Python and Node. | Single request: 70-139 ms live versus 215-682 ms for SDK variants. SDK import cost: +56 ms Node, +86 ms Python, and `OTEL_SDK_DISABLED` saved none of it ([exit] §4.1, §5). | TEL-RUN-05 check: each SDK manifest line has a written reason (ADR link) beside it; the unarmed `strace` run counts 0 inet connects. | SHOULD |
| TEL-RUN-06 | Flush explicitly, inside the deadline, before every `process::exit`, `os.Exit`, `process.exit`, `os._exit` or `sys.exit`. A `Drop`, `defer` or `atexit` flush is only a backstop. A binary built with `panic = "abort"` sends nothing on panic. With unwind, the normal exit path's bounded flush runs after the panic is caught and carries only allow-listed fields (`TEL-PRIV-07`); a panic hook never opens a connection (OBS-13, `TEL-PRIV-12`). | Hard exit delivered 0 in all four languages; `panic = "abort"` delivered 0; Python `atexit` blocked 15.7 s; Rust `Drop` blocked 10 s ([exit] §3). | Rust: `clippy.toml` bans `std::process::exit` outside one exit helper that runs the flush (TEL-RUN-06 check, machine-enforced). Other languages: the locator lists exits; a reviewer reads each for a preceding flush. The `panic = "abort"` check skips comments; each hit's profile builds a never-send binary. | MUST |
| TEL-RUN-07 | CI steps and batch jobs install a SIGTERM and SIGINT handler that runs the same bounded flush and exits `128 + signo`. A second signal exits at once. An interactive tool that drops its record on Ctrl-C says so in its telemetry docs. | Without a handler all four languages delivered 0. With one, all four delivered within 15-170 ms of the signal and exited 143 ([exit] §3). Runners cancel with SIGTERM. | TEL-RUN-07 check (script pending as `checks/sigterm.sh`): exit 143 and at least one record in the sink log. | SHOULD |
| TEL-RUN-08 | Send metrics from a process shorter than the export interval in the exit flush, or not at all. A batch job running longer than about 10 s lowers `OTEL_METRIC_EXPORT_INTERVAL`. | The default periodic interval is 60000 ms, so a short job exports nothing unless something flushes at exit ([metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)). | A unit test asserts the exit path calls the meter provider flush. TEL-RUN-08 check lists the interval set in CI and job env; a long job without a hit is a finding. | SHOULD |
| TEL-RUN-09 | Pair every bulk export (JUnit, BEP, NDJSON upload) with an expected count taken from the source of truth (report, build graph, input list). A verifier outside the exporter compares it with the landed count after a settle delay and prints both numbers on mismatch. A hand-written OTLP client counts `partial_success.rejected_*` as loss. Never treat exit 0, HTTP 2xx, `shutdown()` returning `Ok`, or `otel.sdk.*` self-metrics alone as proof of delivery. | 13.2% and 69% silent loss with exit 0 ([loss] §4, [fleet] smell 1). Partial success is HTTP 200 and MUST NOT be retried. `otel.sdk.*` are Development and absent from most SDKs (as of 2026-12). Rust 0.33.1 returns `Ok` after a failed final export ([rs] rule 6). | Gate (script pending): `checks/count_check.py --expected N` exits 1 when landed < expected; verified form is [loss] scratch `count.py`. TEL-RUN-09 check finds the `partial_success` read in every hand-written bulk client. | MUST |
| TEL-RUN-10 | Size the SDK queue from the workload: `OTEL_BSP_MAX_QUEUE_SIZE` (and `OTEL_BLRP_MAX_QUEUE_SIZE`) at least `expected + 1024`, derived from a count, never a literal. Keep the batch size at most 512. Size a Collector `sending_queue` in its sizer unit (default `requests`, 1000) with headroom, and alert on `otelcol_exporter_enqueue_failed_*` and `otelcol_receiver_refused_*` above 0. | The SDK default of 2,048 dropped silently. The Collector default of 1,000 requests accepted 1,000 of 10,000 one-span requests and rejected the rest with 503 ([loss] §4 A-B). | TEL-RUN-10 check (a) prints nothing: every queue-size assignment is computed `+ 1024`. Check (b) runs only in the repo holding the production Collector config; no audited tree holds one (2026-12-04), so (b) waits for telemetry-pipeline to name it. | MUST |
| TEL-RUN-11 | An interactive CLI sends one attempt and disables SDK retries explicitly (`RetryPolicy::disabled()` in Rust). No exporter, interactive or batch, retries a partial success, an HTTP 400 or any 4xx/5xx outside the spec's retryable set. | Retries enabled by default in Rust 0.33.0 produced 7 s and 20 s tails ([rs] rule 4). Spec: the client "MUST NOT retry the request when it receives a partial success", and "All other `4xx` or `5xx` response status codes MUST NOT be retried" ([OTLP](https://opentelemetry.io/docs/specs/otlp/)). | TEL-RUN-11 check prints nothing: every file building an `opentelemetry-otlp` exporter disables retries. Test (to write): a mock returning 400, then 200 with `rejected_spans`, sees one attempt each. Non-Rust CLIs: reviewer reads the retry config. | MUST |
| TEL-RUN-12 | Give every exported usage record a dedup key fixed when the record is created and reused on every resend or replay. For a one-record-per-invocation CLI, the `TEL-PRIV-13` run id is that key. Deterministic span ids follow `TEL-CI-02`/`TEL-CI-03`. Dedup on `(traceId, spanId)`, never on name or timestamp. | OTLP is at-least-once: a resend can duplicate data, a deliberate trade-off ([OTLP Known Limitations](https://opentelemetry.io/docs/specs/otlp/)). CloudEvents makes `source` + `id` the dedup key ([spec](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md)). A double send gave 500 duplicate rows that `DISTINCT ON (traceId, spanId)` removed ([loss] §4 D). | Gate: a unit test serialises one record twice and through the retry path, and asserts equal ids. TEL-RUN-12 check locates the key. Store-side (needs a trace store): after a double send, `count(*) - count(distinct spanId)` = N ([loss] §4 D query). | SHOULD |
| TEL-RUN-13 | Offline, interactive usage telemetry drops the record and keeps no spool. CI and batch producers write a local JSONL OTLP mirror first and export second; the mirror is sanitised exactly like the export, logged by path, and uploaded as the run's artifact. | brew and turborepo drop. next.js spools with no bound ([loss] §8). The mirror is the count-check source and survives network loss (gh-aw, dbt precedent). | TEL-RUN-13 check (a): a reviewer reads each file-write hit and discards those inside test modules; none may be in the usage path. Check (b) in CI with the endpoint unset: the mirror holds a non-empty `.jsonl`. | SHOULD |
| TEL-RUN-14 | A spool, mirror or persisted queue stores the payload only. It never holds request headers, `Authorization`, `OTEL_EXPORTER_OTLP_HEADERS` values, tokens or URLs with userinfo; credentials are re-read at send time. | .NET disk retry sends stored files "with the exporter's headers and credentials" ([README](https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md)), so stored credentials are never needed. This is the storage sibling of `TEL-CORR-06`. | TEL-RUN-14 check: put `CANARY` in the headers and env, run, and the spool holds no file containing it. | MUST |
| TEL-RUN-15 | Bound a spool, mirror or persisted queue in bytes, files and age, oldest dropped first (suggested, unsourced: 5 MiB, 100 files, 7 days). Keep it in a 0700 directory with 0600 files, and follow no symlink. | No precedent documents a bound; the numbers are argued. The .NET README says only the application's user should be able to write to the storage directory, which supports the mode but not the numbers. | TEL-RUN-15 check: directory mode 700, no file other than 600. A test writes twice the limit and asserts the size. | CONSIDER |
| TEL-RUN-16 | A batch or CI exporter retries only the spec's retryable set (HTTP 408, 429, 502, 503, 504; gRPC: the spec's transient codes), honours `Retry-After`, backs off exponentially with jitter, and keeps every attempt inside one exporter timeout that is not reset per attempt. | The OTLP spec says those requests "SHOULD be retried", the client "SHOULD honour" `Retry-After`, and "SHOULD implement an exponential backoff strategy" ([OTLP](https://opentelemetry.io/docs/specs/otlp/)). The exporter timeout covers all retries ([exporter](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/protocol/exporter.md)). | A reviewer reads the retry code: one status set, one deadline variable computed before the first attempt. A mock returning 503 with `Retry-After: 1` sees a delayed second attempt and no attempt after the timeout. | SHOULD |

### The configuration contract (`TEL-CFG`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-CFG-01 | A tool that builds the OTLP URL itself (a hand-built exporter, not an SDK user) builds it like the spec. A per-signal endpoint is used as-is (an empty path becomes `/`). Only `OTEL_EXPORTER_OTLP_ENDPOINT` gets `v1/<signal>` appended, treated as a directory. An empty value means unset. Per-signal beats generic beats default, for each variable. | A wrong append posts to `/v1/traces/v1/traces` and the data drops silently. Rust, Python, JS and Go agreed on all six URL cases ([cfg] §2, §8), so SDK users get this for free. | Listener unit test asserting the three paths of [cfg] §2 plus the empty-per-signal case. TEL-CFG-01 check finds exactly one construction site per hand-built exporter. | MUST |
| TEL-CFG-02 | Every config you ship (CI env, `$GITHUB_ENV` writes, Collector-facing examples, docs) sets `OTEL_EXPORTER_OTLP_PROTOCOL` and gives the endpoint an explicit `http://` or `https://` scheme. Never rely on an SDK default protocol or scheme. | Defaults diverge by SDK and by distro (Dated facts). Go defaults to `https://localhost:4318`, which fails against a plain collector ([cfg] §8). | TEL-CFG-02 check lists every CI or shell file that writes an endpoint but never names the protocol; a reviewer discards commented lines. | MUST |
| TEL-CFG-03 | The tool's own parser reads every `OTEL_*` timeout as integer milliseconds. A negative or unparsable value warns once and uses the default. Never export a numeric `OTEL_*_TIMEOUT` to a child unless you know its SDK's unit; for a Python child, set the exporter timeout in code, in seconds. | Spec: milliseconds ([common.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/common.md)). Python 1.45.3 reads seconds: `5000` meant 5000 s, and `1000` ran past a 100 s kill ([cfg] §5, [exit] §4.3). | Unit test: `OTEL_EXPORTER_OTLP_TIMEOUT=5000` yields 5 s. TEL-CFG-03 check (YAML `KEY: v`, shell `KEY=v` and `export` forms) prints nothing in a repo whose jobs run Python. | MUST |
| TEL-CFG-04 | Never rely on `OTEL_SDK_DISABLED` to silence a child or your own Rust, Go or Swift process, and never write `1`, `yes` or `on` into it for an SDK. To silence a child, use its documented off switch (`TEL-USE-11` forwards `DO_NOT_TRACK` and the tool switches), and write lowercase `true` only as an extra. | Truth table under Dated facts: only `true`/`TRUE` worked, and only in Python and JS; Rust and Go exported anyway ([cfg] §8). | Spawn each child with the values the tool writes against a listener; assert 0 requests. TEL-CFG-04 check prints nothing outside test fixtures that feed the tool's own gate (`TEL-USE-06` lets that gate accept `1`). | MUST |
| TEL-CFG-05 | In the tool's own gate, treat `OTEL_<SIGNAL>_EXPORTER=none` (case-insensitive) as off for that signal. It sits directly below `OTEL_SDK_DISABLED` in the off ladder and, like every off source, beats every on source. The landed `TEL-USE-03` ladder does not list this rung yet; [usage](telemetry-usage.md) must add it (owner question 8). | `none` means no exporter for that signal ([env spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md)). An operator's `none` must not be ignored by a hand-built exporter. Today ocx honours it and grim ignores it ([fleet] smell 5). | TEL-CFG-05 check finds the read in the gate module. `TEL-USE-14` matrix row `TOOL_TELEMETRY=1 OTEL_LOGS_EXPORTER=none`: 0 connects under `strace`. | MUST |
| TEL-CFG-06 | Parse `OTEL_RESOURCE_ATTRIBUTES` with percent-decoding. On any decode error, discard the whole value and report once. `OTEL_SERVICE_NAME` beats `service.name` from the list, explicit tool configuration beats both, and tool-derived keys rank lowest. Key vocabulary is `TEL-ATTR`'s. | The spec says to discard the whole value. JS does; Python and Go kept the bad pair ([cfg] §3). `OTEL_SERVICE_NAME` won in all probed SDKs. | TEL-CFG-06 check locates the parser. Unit tests beside it: `a=b,c=%zz,k=v` gives an empty set plus one diagnostic; all three name sources set gives the documented winner. | SHOULD |
| TEL-CFG-07 | State one precedence order in the tool's docs: explicit tool config or flag, then per-signal `OTEL_*`, then generic `OTEL_*`, then default. Give the operator a tool-level variable to override code defaults. Java is the stated exception (system property, then env, then file). | Code beats env in Rust (since the 2025-03-17 decision), Python, JS and Go (probed), and in .NET (documented). Java inverts it ([cfg] §6). | TEL-CFG-07 check finds the docs page that states the order; a reviewer reads it. A test setting all layers asserts the documented winner. | SHOULD |
| TEL-CFG-08 | A tool with a hand-built exporter does not implement `OTEL_CONFIG_FILE` (as of 2026-12). When the variable is set, it ignores the `OTEL_*` exporter and resource variables, keeps honouring every off source, and logs one debug line saying the file is unsupported. Tools built on an SDK that implements the file may delegate to it: Python needs the `opentelemetry-configuration` package, and JS must call `startNodeSdk()`, because `new NodeSDK()` ignores the file. Never write `OTEL_EXPERIMENTAL_CONFIG_FILE`. | The spec says other SDK variables are ignored when the file is set. Rust 0.33.1 ignores the file and reads env, a silent divergence (probed, [cfg] §7-8). Python raises `RuntimeError` without the package. The experimental name is removed in Java 1.63.0 and is a hard error in Go contrib ([cfg] §4). | TEL-CFG-08 check (a) prints nothing; (b) shows whether the tool reads `OTEL_CONFIG_FILE` at all. Test (to write): `OTEL_CONFIG_FILE=/nonexistent` plus an endpoint variable gives one debug line and no request to that endpoint. | SHOULD |
| TEL-CFG-09 | Wrap SDK initialisation, so that an invalid protocol, sampler, exporter or enum value warns and falls back but never aborts the host program or changes its exit code. | The spec says warn and ignore. Python raised `RuntimeError` on `OTEL_EXPORTER_OTLP_PROTOCOL=bogus` and left the SDK unconfigured ([cfg] §8). | TEL-CFG-09 check: the exit code with `OTEL_EXPORTER_OTLP_PROTOCOL=bogus` equals the telemetry-off exit code. | MUST |
| TEL-CFG-10 | *Dropped 2026-12-04 (review): spec-restating common knowledge. Deprecated values (Zipkin exporter, `logging` exporter value, `jaeger`/`ottrace` propagators, `OTEL_EXPERIMENTAL_*`) now live in AI-agent failure mode 7 and its check. The ID stays reserved.* | | | |
| TEL-CFG-11 | Any claim about SDK support for an `OTEL_*` variable or declarative config cites the SDK release note, README or a probe, with an "as of" date and the artifact named ("data model Stable", "configuration README Development"). The compliance matrix and the language support status page alone are never a source; absence from either proves nothing. | The matrix is undated and wrong for .NET and Python `OTEL_CONFIG_FILE` and ambiguous for Go. The status page lags the JS and Swift READMEs and does not track Rust, Swift or .NET ([cfg] §4, §7, §9). Sibling of `TEL-CORR-14`. | Manual: every support claim in a rule has a release, README or probe link and a date. Pending: `facts.md` holds a row for each version a rule names. | SHOULD |

Dropped as duplicates or routed elsewhere. Boolean widening for off switches: `TEL-USE-04`/`-05`/`-06` own it. Reading `OTEL_SDK_DISABLED` in the tool gate: `TEL-USE-06`. Headers in children and `$GITHUB_ENV`: `TEL-CORR-06`. Per-language guard idioms ([exit] rules 7-10; [rs] rules 3, 7, 8): the `TEL-RS`, `TEL-PY`, `TEL-TS` and `TEL-GO` rows, fed by the "SDK timeout parameters" fact. Collector `memory_limiter` first, `file_storage` persistence ([loss] rules 5-6) and .NET disk retry ([loss] rule 17): telemetry-pipeline and `TEL-CS` (wave 2). Detached sender ([exit] rule 14): kept as the only approved departure from TEL-RUN-01, documented in the depth file, not a rule. TEL-CFG-10: dropped in review, folded into AI-agent failure mode 7; its ID is a gap.

### Checks

Run each block with bash from the repository root (`git ls-files` prints paths relative to the current directory, so a subdirectory gives file-missing errors). The pathspecs keep research notes, ADRs and docs out of code checks. Pipes and alternations are plain shell and ERE; nothing here is a table escape. A check marked *locator* finds the sites a reviewer must read; it does not decide compliance alone.

```bash
X=(':!.agents' ':!.claude' ':!docs' ':!*.md')
SRC=('*.rs' '*.go' '*.py' '*.ts' '*.js' '*.cs' '*.java')
CI=('.github/*' '*.yml' '*.yaml' '*.sh' '*Dockerfile*')

# TEL-RUN-01 (locator): SDK flush and shutdown calls in telemetry code; trait method definitions filtered out.
git ls-files -z -- '*telemetry*' "${X[@]}" | xargs -0 -r grep -n -E '\.(shutdown_with_timeout|force_flush|forceFlush|shutdown|Shutdown|ForceFlush)\(' | grep -v -E 'fn (shutdown|force_flush)'

# TEL-RUN-02: budget constants; the second filter prints any bound above 5000 (prints nothing when compliant).
git ls-files -z -- '*telemetry*' "${X[@]}" | xargs -0 -r grep -n -E '(TIMEOUT|BUDGET)_(MS|MILLIS)|EXIT_BUDGET|exitBudget' \
  | grep -E '(=|\.\.=?) *(5_?00[1-9]|5_?0[1-9][0-9]|5_?[1-9][0-9]{2}|[6-9]_?[0-9]{3}|[1-9][0-9]_?[0-9]{3,})([^0-9_]|$)'

# TEL-RUN-03: no stdout writes in telemetry code (eprintln! and test trees excluded). Prints nothing.
git ls-files -z -- '*telemetry*' "${X[@]}" ':!*.yml' ':!*.yaml' ':!*/tests/*' ':!test/*' \
  | xargs -0 -r grep -n -E '(^|[^e])println!|(^|[^a-zA-Z_.])print\(|console\.log|fmt\.Print'
# TEL-RUN-03 gate, pending: checks/exit_budget.py; today: [exit] scratch verify-telemetry-exit.sh
#   BUDGET_MS=500 OFF_ENV=<off> TELEMETRY_ENV=<arm> verify-telemetry-exit.sh <tool>

# TEL-RUN-04: simple processors. Prints only in-memory test fixtures.
git ls-files -z -- "${SRC[@]}" "${X[@]}" | xargs -0 -r grep -n -E \
  'with_simple_exporter|Simple(Span|LogRecord|Export|ActivityExport)Processor|NewSimpleSpanProcessor|ExportProcessorType\.Simple'

# TEL-RUN-05: SDK manifest lines (each needs a written reason beside it), then an unarmed run.
git ls-files -z -- '*Cargo.toml' '*pyproject.toml' '*package.json' | xargs -0 -r grep -n -E 'opentelemetry[-_]sdk|@opentelemetry/sdk-'
strace -f -qq -e trace=connect -o "$TMPDIR/connect.txt" <tool> <cmd>; grep -c -E 'AF_INET6?' "$TMPDIR/connect.txt"   # expect 0

# TEL-RUN-06, Rust (machine-enforced): add to clippy.toml disallowed-methods, then allow it only in the exit helper.
#   { path = "std::process::exit", reason = "exit through the helper that runs the bounded telemetry flush" }
# TEL-RUN-06, other languages (locator): each hit in a telemetry-emitting binary needs a flush before it.
git ls-files -z -- '*.go' '*.py' '*.js' '*.ts' "${X[@]}" ':!*test*' | xargs -0 -r grep -n -E 'os\.Exit|process\.exit|os\._exit|sys\.exit'
# TEL-RUN-06, abort profiles (comments skipped): each hit's profile builds a never-send binary.
git ls-files -z -- '*Cargo.toml' | xargs -0 -r grep -n -E '^[[:space:]]*panic[[:space:]]*=[[:space:]]*"abort"'

# TEL-RUN-07 (pending as checks/sigterm.sh): needs a local OTLP sink that appends one line per request to $SINK_LOG.
<tool> <long-cmd> & pid=$!; sleep 0.2; kill -TERM "$pid"; wait "$pid"; echo "exit=$?"   # expect exit=143
test "$(wc -l < "$SINK_LOG")" -ge 1

# TEL-RUN-08 (locator): interval set in job env.
git ls-files -z -- "${CI[@]}" "${X[@]}" | xargs -0 -r grep -n -E 'OTEL_METRIC_EXPORT_INTERVAL"?[:=] *"?[0-9]+'

# TEL-RUN-09: partial-success read in hand-written bulk clients (locator), then the gate.
git ls-files -z -- '*.py' '*.rs' '*.ts' '*.go' "${X[@]}" | xargs -0 -r grep -n -E 'rejected_(spans|log_records|data_points)|partial_success'
#   pending: python checks/count_check.py --expected N ...   exits 1 when landed < expected

# TEL-RUN-10 (a): every queue-size assignment is computed "+ 1024". Prints nothing.
git ls-files -z -- "${CI[@]}" '*.py' "${X[@]}" | xargs -0 -r grep -n -E 'OTEL_B(SP|LRP)_MAX_QUEUE_SIZE"?[:=]' | grep -v -E '\+ *1024'
# TEL-RUN-10 (b): only in the repo holding the production Collector config (not yet identified).
git ls-files -z -- '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'sending_queue|queue_size|sizer'

# TEL-RUN-11: every Rust file building an opentelemetry-otlp exporter disables retries. Prints nothing.
git ls-files -z -- '*.rs' "${X[@]}" | xargs -0 -r grep -l -E '(Log|Span|Metric)Exporter::builder\(' \
  | while read -r f; do grep -q 'RetryPolicy::disabled' "$f" || echo "$f"; done

# TEL-RUN-12 (locator): where the dedup key is minted; the gate is the equal-id unit test.
git ls-files -z -- '*telemetry*' "${X[@]}" | xargs -0 -r grep -n -i -E 'event[._]id|record[._]id|dedup|idempot'

# TEL-RUN-13 (a, locator): file writes in telemetry code; discard hits in test modules.
git ls-files -z -- '*telemetry*' "${X[@]}" ':!*.yml' ':!*.yaml' ':!*/tests/*' ':!test/*' ':!*Cargo.toml' \
  | xargs -0 -r grep -n -E 'create_dir|OpenOptions|File::create|fs::write|os\.makedirs'
# TEL-RUN-13 (b), in CI with the endpoint unset:
test -n "$(find "$MIRROR_DIR" -name '*.jsonl' -size +0c -print -quit)"

# TEL-RUN-14: run with CANARY in OTEL_EXPORTER_OTLP_HEADERS and the env, then (prints nothing):
find "$SPOOL" -type f -print0 | xargs -0 -r grep -l -F CANARY

# TEL-RUN-15: prints "700", then nothing.
stat -c '%a' "$SPOOL"; find "$SPOOL" -type f ! -perm 600

# TEL-CFG-01: one construction site per hand-built exporter (full literal URLs in tests filtered out).
git ls-files -z -- "${SRC[@]}" "${X[@]}" | xargs -0 -r grep -n -E '(format!\("|f"\{|\+ *")[^"]*/v1/(traces|metrics|logs)' | grep -v -E 'https?://'

# TEL-CFG-02: files that write an endpoint but never name the protocol. Prints nothing when compliant.
git ls-files -z -- "${CI[@]}" "${X[@]}" | xargs -0 -r grep -l -E 'OTEL_EXPORTER_OTLP(_[A-Z]+)?_ENDPOINT(:[[:space:]]|=)' \
  | while read -r f; do grep -q 'OTEL_EXPORTER_OTLP_PROTOCOL' "$f" || echo "$f"; done

# TEL-CFG-03: numeric timeouts exported in CI or shell. Prints nothing where jobs run Python.
git ls-files -z -- "${CI[@]}" "${X[@]}" | xargs -0 -r grep -n -E 'OTEL_(EXPORTER_OTLP(_[A-Z]+)?|BSP_EXPORT|BLRP_EXPORT)_TIMEOUT"?[:=] *"?[0-9]{3,}'

# TEL-CFG-04: non-"true" values written to OTEL_SDK_DISABLED (env=, YAML, .env("K","v"), dict forms).
git ls-files -z -- "${X[@]}" | xargs -0 -r grep -n -E "OTEL_SDK_DISABLED[\"']?[ ,:=]+[\"']?(1|yes|on|TRUE)([^a-zA-Z0-9]|$)"

# TEL-CFG-05 (locator): the exporter-none read must be in the gate module.
git ls-files -z -- "${SRC[@]}" "${X[@]}" | xargs -0 -r grep -n -E 'OTEL_(LOGS|TRACES|METRICS)_EXPORTER'

# TEL-CFG-06 (locator): the resource parser and its tests.
git ls-files -z -- "${SRC[@]}" "${X[@]}" | xargs -0 -r grep -n -E 'OTEL_RESOURCE_ATTRIBUTES|OTEL_SERVICE_NAME'

# TEL-CFG-07 (locator): the docs page that states precedence.
git ls-files -z -- '*.md' '*.mdx' ':!.agents' ':!.claude' | xargs -0 -r grep -l -i -E 'precedence' | xargs -r grep -l 'OTEL_'

# TEL-CFG-08: (a) prints nothing; (b) shows whether the tool reads the file variable.
git ls-files -z -- "${SRC[@]}" "${CI[@]}" "${X[@]}" | xargs -0 -r grep -n 'OTEL_EXPERIMENTAL_CONFIG_FILE'
git ls-files -z -- "${SRC[@]}" "${X[@]}" | xargs -0 -r grep -n 'OTEL_CONFIG_FILE'

# TEL-CFG-09: exit code unchanged by a bad protocol.
OTEL_EXPORTER_OTLP_PROTOCOL=bogus <arm-env> <tool> <cmd>; a=$?; <off-env> <tool> <cmd>; b=$?; test "$a" -eq "$b"

# AI failure mode 7 (formerly TEL-CFG-10): deprecated values in any config form. Prints nothing.
git ls-files -z -- "${X[@]}" | xargs -0 -r grep -n -E \
  'OTEL_(TRACES|LOGS|METRICS)_EXPORTER[^a-z]{1,6}(zipkin|logging)|OTEL_PROPAGATORS[^a-z]{1,6}[^"]*(jaeger|ottrace)|OTEL_EXPERIMENTAL_'
```

Tested 2026-12-04 on ocx (`e0cf652d`), grim (`72d3fce1`) and conventions: TEL-RUN-02 prints `destination.rs:23` (`1..=10_000`); TEL-RUN-04, -11 and TEL-CFG-03, -04, -08 print nothing in all three; TEL-RUN-10 (a) prints nothing; TEL-CFG-01 prints one site per exporter (ocx `endpoint.rs:34` and `bep_to_otlp.py:734`, grim `config.rs:146`); TEL-CFG-02 prints conventions `setup/action.yml` and ocx `test-telemetry/action.yml` plus `telemetry.taskfile.yml` (the taskfile hit is a comment).

### Dated facts

| Fact | Value (as of 2026-12) | URL | Source date |
|---|---|---|---|
| `OTEL_SDK_DISABLED` truth table | spec: only case-insensitive `true`. Python 1.45.3: `true`/`TRUE` disable; `1`, `yes`, empty export (probed); still honoured with `OTEL_CONFIG_FILE`. JS sdk-node 0.302.0: same as Python (probed), but ignored under `OTEL_CONFIG_FILE` + `startNodeSdk()`. Rust 0.33.1: ignored (probed). Go core 1.48.0: ignored (probed). Java 1.68.0: supported (docs). .NET: supported since 1.15.0, read once at startup (changelog). C++ 1.30.0: matrix `+`, unverified. Swift 3.0.0: 0 code hits. Disables recording, not module load | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md ; [cfg] §7-8 | 2026-12-04 |
| SDK timeout parameters | Rust 0.33.1: tracer `force_flush()` hard 5 s; meter `shutdown_with_timeout` ignores its argument (5 s); meter `force_flush` unbounded. Python 1.45.3: batch `force_flush(timeout_millis)` ignored; `MeterProvider.force_flush` raises on timeout; BSP/BLRP export timeout not enforced (issue 4555, open). JS 3.1.2: `shutdown()` has no timeout and rejects. Go 1.48.0: ctx decides. Java 1.68.0: `close()` joins 10 s. .NET 1.21.0: `Timeout.Infinite` | [exit] §2; https://github.com/open-telemetry/opentelemetry-python/issues/4555 | 2026-12-04 |
| OTLP timeout unit | spec: integer ms, default 10 s, covers all retries, never reset. Python 1.45.3 (HTTP and gRPC): seconds (`float`) | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/common.md ; https://github.com/open-telemetry/opentelemetry-python/blob/v1.45.3/exporter/opentelemetry-exporter-otlp-proto-http/src/opentelemetry/exporter/otlp/proto/http/_common/__init__.py | 2026-12-01 |
| Default protocol and scheme | spec: `http/protobuf` on 4318. Probed: JS and Rust HTTP 4318; Go `https://localhost:4318`. Java and .NET default gRPC (docs). Python: deferred to the languages consolidation (the distro sets gRPC) | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/protocol/exporter.md | 2026-12-04 |
| Batch defaults | BSP queue 2048, delay 5000 ms, batch 512, export timeout 30000 ms; BLRP delay 1000 ms; metric interval 60000 ms | https://opentelemetry.io/docs/specs/otel/trace/sdk/ | 2026-12-04 |
| Collector `sending_queue` | default `queue_size` 1000, sizer `requests`; `batch` processor deprecated; exporter batching on by default from v0.171.0 (Feb 2027), processor removed v0.177.0 (May 2027) | https://opentelemetry.io/blog/2026/collector-batching-migration/ | 2026 |
| SDK self-metrics `otel.sdk.*` | Development; Java opt-in `otel.experimental.sdk.telemetry.version=latest`; Go `OTEL_GO_X_OBSERVABILITY` (simple processor only, v1.39.0) | https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/ | 2026-12-04 |
| Declarative config | spec: `configuration/sdk.md` is Stable except where marked (the resolved `Resource` and `ConfigProvider` parts are Development); `OTEL_CONFIG_FILE` carries no marker there and in `sdk-environment-variables.md`. The 2026-03-05 stabilisation blog lists `OTEL_CONFIG_FILE`, `Parse` and `Create` as stable. Configuration README Development. Schema releases v1.0.0 (2026-02-27), v1.1.0, v1.2.0 (2026-09-11). The status page tracks cpp, go, java, js, php and python only, with file formats 1.0.0 (cpp, go, python), 1.0.0-rc.3 (java, js) and 1.0.0-rc.2 (php; out of scope, no fleet tool). Implemented: Python 1.43.0+ (separate package), JS `startNodeSdk()` only, Java `otel.config.file`, Go contrib `otelconf`, C++. Absent from the status page, sourced elsewhere: Rust 0.33.1 ignores the file (probed, [cfg] §7); Swift 3.0.0 reads no such variable (code read, [cfg] §7); .NET has an experimental, unreleased `OpenTelemetry.Configuration.Declarative` package (README) | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk.md ; https://raw.githubusercontent.com/open-telemetry/opentelemetry.io/main/content/en/blog/2026/stable-declarative-config.md ; https://github.com/open-telemetry/opentelemetry-configuration/releases ; https://raw.githubusercontent.com/open-telemetry/opentelemetry-configuration/main/language-support-status.md ; https://raw.githubusercontent.com/open-telemetry/opentelemetry-dotnet/main/src/OpenTelemetry.Configuration.Declarative/README.md | 2026-12-04 |
| Rust code beats env | decided 2025-03-17; probed on otlp 0.33.1 | https://github.com/open-telemetry/opentelemetry-rust/issues/1225 | 2025-03-17 |
| Rust retries | on by default since 0.33.0 | [rs] rule 4 | 2026-12-04 |
| Exemplar exit budgets | dotnet 100 ms success, 300 ms error, 5000 ms CI (one shared budget); turborepo 1000 ms; dagger 1000 ms; gh 2 s detached child; next.js 5 s abort; angular none | https://raw.githubusercontent.com/dotnet/sdk/main/src/Cli/dotnet/Telemetry/TelemetryClient.cs | HEAD 2026-12-04 |
| Spec and SDK versions | spec v1.63.0 (2026-11-23); Rust 0.33.1; Python 1.45.3; JS sdk-trace 3.1.2 (`sdk-trace-base` stopped at 2.12.0); Go 1.48.0; Java 1.68.0; .NET 1.21.0 (1.22.0-rc.1) | https://github.com/open-telemetry/opentelemetry-specification/releases | 2026-12-04 |

## Applied to the fleet

The fleet is read-only. Every row is a finding for the owner. ocx is read at local source `v0.6.8-72`; grim at HEAD.

| Rule | Status | Evidence |
|---|---|---|
| TEL-RUN-01 deadline | ocx **satisfied**; grim **violated** | ocx: one `tokio::time::timeout` over probe, id, encode and request, then `task.abort()`; blocking work on a never-joined thread (`ocx_telemetry/src/export.rs:118-130`, `detached.rs:1-77`; [exit] §10). grim: the timeout wraps only `export::send` (`telemetry.rs:369`), and its own docs say a DNS hang can hold past it (`telemetry.md:128-133`, [fleet] §5) |
| TEL-RUN-02 budget | both default 500 ms (satisfied); ocx override range **violated**; grim shutdown grace **violated** | ocx accepts 1-10000 ms (`destination.rs:23`; test `gate.rs:644` asserts 10000) against the 5000 ms cap. grim adds `runtime.shutdown_timeout(1 s)` after the export (`main.rs:244`) |
| TEL-RUN-03 exit code and stdout | ocx satisfied by design; both lack the script | `finish()` never changes the outcome ([exit] §10). Neither repo runs a black-hole timing test: new commitment |
| TEL-RUN-04/05 processor and pipeline | **satisfied** | Both send one bounded OTLP/HTTP logs request; the SDK processors are never used (ocx `export.rs:1-8`; grim no-op `LogProcessor`, `telemetry/export.rs:55-67`; [rs] §9) |
| TEL-RUN-06 hard exit, panic | **satisfied** on audited paths | The `panic = "abort"` profiles (ocx `shim`, `Cargo.toml:60`; grim `hook`, `Cargo.toml:195`) build binaries in the never-send set ([fleet] §5) |
| TEL-RUN-07 signals | **violated** (both; interactive, so SHOULD) | ocx has no signal handler and Ctrl-C loses the record; grim documents the loss on interrupt (`telemetry.md:138-140`) ([fleet] §5); ocx's docs line for it was not found |
| TEL-RUN-09 count check | BEP **satisfied**; JUnit route **violated** | `bep_to_otlp.py:14,598-612` stamps `bazel.target_count`. `junit2otlp` exits 0 on a failed export and has no in-band count; the comparison is a manual procedure (`subsystem-ci.md:163-173`, [loss] §5) |
| TEL-RUN-10 queue sizing | **satisfied** | `OTEL_BSP_MAX_QUEUE_SIZE=$((cases + 1024))` (`ocx/taskfiles/telemetry.taskfile.yml:85-91`; `conventions/.github/actions/setup/action.yml:309`); batch size 512 |
| TEL-RUN-11 retries | ocx and grim **satisfied** | ocx: "no retry and no redirect" (`ocx_telemetry/README.md:3-5`, `client.rs:167`; `RetryPolicy::disabled()` at `export.rs:174`, [rs] §9). grim: `RetryPolicy::disabled()` at `telemetry/export.rs:60`. The TEL-RUN-11 check prints nothing in either (2026-12-04) |
| TEL-RUN-12 dedup key | ocx **violated**; JUnit route **violated**; BEP satisfied | ocx: 0 hits for event id, dedup or idempotency ([chains] smell 6, line 193). junit2otlp random ids, so a double push double-counts. BEP derives ids from the build id ([loss] §6) |
| TEL-RUN-13 offline | usage drop **satisfied**; CI mirror: new commitment | `OCX_OFFLINE` disarms telemetry (map, offline-and-file-first row). No CI producer writes an OTLP mirror |
| TEL-CFG-01 URL | grim **satisfied**; ocx not audited | grim appends `/v1/logs` to the generic endpoint only (`telemetry/config.rs:146`, tests `:344-399`) |
| TEL-CFG-02 protocol | **violated** (conventions action) | `conventions/.github/actions/setup/action.yml:150` writes `OTEL_EXPORTER_OTLP_ENDPOINT=https://otel.ocx.sh` to `$GITHUB_ENV` with no `OTEL_EXPORTER_OTLP_PROTOCOL`, so every later SDK-based step in 7 repos picks its own default. (The same lines' header write is `TEL-CORR-06`'s violation.) The scoped check also flags ocx `.github/actions/test-telemetry/action.yml:46` (endpoint, no protocol); whether its consumer is an SDK is unreviewed |
| TEL-CFG-03 timeout unit | **satisfied** | Both parse milliseconds (ocx `destination.rs:317-336`; grim `config.rs:154-158`) |
| TEL-CFG-05 exporter `none` | ocx **satisfied**; grim **violated** | ocx ladder `gate.rs:160-171`; grim reads no `OTEL_LOGS_EXPORTER` ([fleet] smell 5, line 153) |
| TEL-CFG-08 `OTEL_CONFIG_FILE` | **violated** (both, new SHOULD) | 0 reads in code in either repo (scoped TEL-CFG-08 check (b), 2026-12-04; the unscoped hits are all prose); both keep reading `OTEL_*` when the file is set |
| `TEL-USE-06` (correction) | grim **satisfied** | [cfg] §11 reported no `OTEL_SDK_DISABLED` read in grim; it searched only `src/telemetry/*.rs`. grim reads it at `src/env.rs:29,116-118`, consistent with [usage](telemetry-usage.md) |
| Catalog OBS-12 | **conflicts** with both fleet tools | Bans the crates that ocx and grim ship with a bounded single request ([cat] §1B). The replacement follows |

### OBS-12: exact replacement row

It replaces `skills/rust-quality-reference/docs-and-tracing.md:133`. It merges [exit] finding 9 with [rs] §10 (pin, ADR and manifest test). One conflict is resolved: [exit] says to flush from a panic hook, which contradicts OBS-13 ("zero network calls" in panic handling) and `TEL-PRIV-12`. The row therefore sends nothing on abort and keeps the unwind path inside the normal exit flush. A second difference is reconciled: [rs] rule 3 says to call `shutdown_with_timeout` per provider, and [exit] measured that the meter ignores the argument. The row allows the call, but only inside the outer deadline.

```text
| OBS-12 | A short-lived CLI never runs an unbounded `opentelemetry_sdk` pipeline at exit. `opentelemetry*` crates are admissible in two shapes only: (a) payload types and encoding for one export under a single deadline that covers DNS, TLS and send, with `RetryPolicy::disabled()`; (b) a batch pipeline whose provider shutdown runs inside a deadline enforced outside the SDK (`tokio::time::timeout` plus abort, or a worker thread joined with `recv_timeout`), never trusting `shutdown_with_timeout` or `force_flush` as the bound. Banned: `with_simple_exporter`/`SimpleSpanProcessor` with a network exporter, `force_flush()` or unguarded `shutdown()` on the main thread, provider `Drop` as the delivery path, and any network call from a panic hook (OBS-13: under `panic = "abort"` a panic sends nothing). Every `opentelemetry*` crate is pinned `=X.Y.Z`, one version for all, `default-features = false`, enforced by a manifest test, with the ADR linked beside the dependency. A failed export is at most one debug line, with the endpoint passed through the OBS-22 redactor; exit code and stdout never change. Language-neutral rows: `TEL-RUN-01`, `-04`, `-05`, `-06` (`telemetry-quality`). | Pin: `git ls-files -z -- '*Cargo.toml' \| xargs -0 -r grep -n -E '^opentelemetry' \| grep -v -E '"=[0-9]+\.[0-9]+\.[0-9]+"\|\.workspace *= *true'` prints nothing. Features: the same list piped to `grep -v -E 'default-features = false\|\.workspace *= *true'` prints nothing. ADR: each manifest with an `opentelemetry*` line has an `adr_` link in the comment block above the group (`grep -B6 -E '^opentelemetry' <manifest> \| grep -c adr_` is at least 1). `git ls-files -z -- '*.rs' \| xargs -0 -r grep -n -E 'with_simple_exporter\|SimpleSpanProcessor'` prints only in-memory test fixtures; each `\.force_flush\(` call is read for a `#[cfg(test)]` scope (manual). `checks/exit_budget.py` (pending) against a black hole passes at budget + 250 ms | MUST |
```

The row is table text for the target file, so its pipes and alternations carry `\|` escapes; unescape them before running. The plain forms are in [Checks](#checks) (TEL-RUN-04, -11) and above. Tested 2026-12-04: the pin and features filters print nothing on ocx (workspace and crate manifests) and grim; ocx has an `adr_` line above each dependency, grim one above the group.

Checked against the rows other groups revise:

- **OBS-13** (crash reporting, revised by `TEL-PRIV-12`): no conflict. The row makes no network call from a panic hook, and the unwind path sends only the allow-listed usage record (`TEL-RUN-06`).
- **OBS-22** (URL redaction, kept for local text and URL values): no conflict. The failure debug line is local text, so it goes through the redactor. [rs] wants OBS-22 widened to `url.full` in spans and bridged log bodies; that does not touch this row.
- **OBS-23** (`run_id` per invocation, revised so the trace parent follows `TEL-CORR-02`): no conflict. The run id doubles as the record's dedup key (`TEL-RUN-12`), and OBS-12 neither mints nor derives trace ids.

## AI-agent failure modes

These are ranked by judgement from the three dives' agent tables and measured fleet incidents. No frequency was measured.

1. **Trusting the SDK to bound exit.** Typical forms: ending `main` with `provider.shutdown()`, passing the budget to `shutdown_with_timeout(d)` or `force_flush(1000)`, `context.Background()` in Go, `await sdk.shutdown()` with no `catch`. Mechanism: the API accepts a timeout and the call passes against a live collector. Check: the black-hole script (TEL-RUN-03) and the TEL-RUN-01 grep.
2. **"Simple is safer at exit".** Third-party guides recommend the simple processor so that spans are not lost. It blocks 15-120 s on a dead endpoint. Check: the TEL-RUN-04 grep.
3. **Exit status as delivery proof.** Typical forms: leaving the 2,048 queue at its default, treating HTTP 200 as all delivered, confusing the SDK queue (spans) with the Collector queue (requests), treating `otel.sdk.*` as stable and present. Check: the count check (TEL-RUN-09) and the queue grep (TEL-RUN-10).
4. **Spec-literal env assumptions.** Typical forms: `OTEL_SDK_DISABLED=1` as a kill switch, `OTEL_EXPORTER_OTLP_TIMEOUT=5000` given to Python, assuming a default protocol, appending `/v1/traces` to a per-signal endpoint. Mechanism: the value looks like a normal boolean, millisecond count or URL, and the SDK silently does something else. Check: listener tests (TEL-CFG-01, -04) and the protocol and timeout checks (TEL-CFG-02, -03).
5. **Relying on implicit lifecycle hooks.** Typical forms: a `Drop`, `defer` or `atexit` flush, `os.Exit` after a deferred flush, `panic = "abort"` with a Drop guard, no SIGTERM handler. Check: the TEL-RUN-06 greps and the SIGTERM test (TEL-RUN-07).
6. **Unbounded retry and leaky spool.** Typical forms: retrying any non-2xx including 400 and partial success, `max_elapsed_time: 0`, minting the event id inside the retry loop, writing headers into a "debug" spool. Check: the mock-status test (TEL-RUN-11), the equal-id test (TEL-RUN-12), the `CANARY` spool check (TEL-RUN-14).
7. **Training-era names.** Typical forms: `OTEL_EXPERIMENTAL_CONFIG_FILE`, `new NodeSDK()` with a config file, `@opentelemetry/sdk-trace-base`, `new SimpleSpanProcessor(exporter)` in JS 3.x, citing the compliance matrix, and deprecated values the env spec still lists: the Zipkin exporter, the `logging` exporter value ("SHOULD NOT be supported by new implementations"), the `jaeger` and `ottrace` propagators, any `OTEL_EXPERIMENTAL_*` (as of 2026-12, [cfg] §10; formerly TEL-CFG-10). Check: TEL-CFG-08 check (a), the failure-mode-7 check in [Checks](#checks), and `npm ls`.

## Open questions

### Needs an owner decision

1. **ocx override range:** cap `TIMEOUT_MILLIS` at 5000 ms (`destination.rs:23`), or record why 10 s is needed.
2. **grim exit path:** move the DNS lookup and the 1 s runtime shutdown inside the 500 ms deadline (`telemetry.rs:369`, `main.rs:244`), as ocx's `detached.rs` does.
3. **grim `OTEL_LOGS_EXPORTER=none`:** honour it (TEL-CFG-05). This closes [usage](telemetry-usage.md) owner question 5.
4. **ocx usage payload dedup key:** stamp the per-invocation run id as the record id (TEL-RUN-12).
5. **conventions setup action:** add `OTEL_EXPORTER_OTLP_PROTOCOL` next to the endpoint it writes to `$GITHUB_ENV` (TEL-CFG-02). The header write is already owner question 5 in [correlation](telemetry-correlation.md); one fix covers both.
6. **JUnit route:** automate the expected-versus-landed check and decide whether a mismatch fails or only warns. Replacing `junit2otlp` is in scope of that decision.
7. **`OTEL_CONFIG_FILE` behaviour** for ocx and grim (TEL-CFG-08): add the one debug line, and stop reading the `OTEL_*` exporter and resource variables when the file is set. Keep honouring every off source, `OTEL_<SIGNAL>_EXPORTER=none` included.
8. **`TEL-USE-03` ladder amendment:** add the rung to [usage](telemetry-usage.md): "... `OTEL_SDK_DISABLED`, `OTEL_<SIGNAL>_EXPORTER=none`, tool variable off or invalid ...". Until then TEL-CFG-05 and `TEL-USE-03` disagree on the ladder's text. This file does not edit the usage file.
9. **Land the pending checks** (`checks/exit_budget.py`, `checks/count_check.py`, `checks/sigterm.sh`, `facts.md`) before TEL-RUN-03, -07, -09 and TEL-CFG-11 are enforced; until then those rows run from research scratch or by hand.

### Deserves another research round

- **lang-go-dotnet, lang-jvm (wave 2):** run the exit-mode table and `verify-telemetry-exit.sh` for .NET (`Timeout.Infinite`) and Java (`close()` 10 s, autoconfigure shutdown hook). Both rest on source reading only. Also probe `OTEL_SDK_DISABLED` and the timeout unit for Java, .NET and C++ (rows marked D or UNVERIFIED in [cfg] §7).
- **lang-swift-cpp (wave 2):** Swift reads almost no `OTEL_*` variable; confirm the 3.0.0 off switch and endpoint handling before any `TEL-SW` row.
- **telemetry-pipeline (wave 2):** Collector sizing after the v0.171.0 batching flip (`sizer: items` versus `requests`); `memory_limiter` and `file_storage` rules; whether `otel.ocx.sh` uses a persistent queue.
- **delivery-and-loss:** rerun the `queue_size: 10000` overflow case on an isolated port, so the boundary count is measured rather than contaminated; check SDK self-metrics in Python, JS and Rust (UNVERIFIED as absent).
- **env-config-contract, Rust resource parsing:** the percent-decoding probe could not observe Rust (span-only probe).

## Sub-artifacts

- [telemetry-runtime/exit-and-flush.md](telemetry-runtime/exit-and-flush.md): spec flush and shutdown text, the per-SDK API table, the exit-path table (hard exit, panic, signal), the four-language dead-endpoint experiment, init cost, exemplar budgets verified at HEAD, processor choice per use case, the OBS-12 draft.
- [telemetry-runtime/delivery-and-loss.md](telemetry-runtime/delivery-and-loss.md): the OTLP retry and partial-success contract, confirmed loss modes, SDK and Collector self-observability, queue-overflow, kill and duplicate experiments, the out-of-band count check, event ids, offline and spool policy, queue sizing.
- [telemetry-runtime/env-config-contract.md](telemetry-runtime/env-config-contract.md): generic value rules, URL construction, resource parsing, `OTEL_CONFIG_FILE` status per SDK, code-versus-env precedence, the per-SDK matrix and the four-SDK probe grid, deprecated values, `facts.md` rows.
- [telemetry-runtime/scratch/exit-and-flush/](telemetry-runtime/scratch/exit-and-flush/): `run.py`, `initcost.py`, `exitmodes/`, `verify-telemetry-exit.sh`, per-language CLIs.
- [telemetry-runtime/scratch/delivery-and-loss/](telemetry-runtime/scratch/delivery-and-loss/): `run.sh`, `sdk_run.sh`, `count.py`, Collector configs and logs.
- [telemetry-runtime/scratch/env-config-contract/](telemetry-runtime/scratch/env-config-contract/): `grid.sh`, probes, `*-grid.txt`, `code-vs-env.txt`.

## Key sources

1. https://opentelemetry.io/docs/specs/otel/trace/sdk/ (Shutdown and ForceFlush wording, batch defaults, overflow drops)
2. https://opentelemetry.io/docs/specs/otel/protocol/exporter/ (10 s timeout over all retries, default protocol, URL rules)
3. https://opentelemetry.io/docs/specs/otlp/ (retryable codes, partial success, duplicates by design)
4. https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md (boolean, empty, enum rules; `OTEL_SDK_DISABLED`; `OTEL_CONFIG_FILE`)
5. https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/common.md (timeouts are integer milliseconds)
6. https://opentelemetry.io/docs/specs/otel/error-handling/ (SDK must not throw)
7. https://github.com/open-telemetry/opentelemetry-python/blob/v1.45.3/exporter/opentelemetry-exporter-otlp-proto-http/src/opentelemetry/exporter/otlp/proto/http/_common/__init__.py (seconds deviation)
8. https://github.com/open-telemetry/opentelemetry-python/issues/4555 (export timeout not enforced)
9. https://raw.githubusercontent.com/open-telemetry/opentelemetry-configuration/main/language-support-status.md (declarative config per SDK)
10. https://github.com/open-telemetry/opentelemetry-rust/issues/1225 (code beats env)
11. https://opentelemetry.io/blog/2026/collector-batching-migration/ (Collector queue sizing change)
12. https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/ (`otel.sdk.*` Development; processed is not exported)
13. https://raw.githubusercontent.com/dotnet/sdk/main/src/Cli/dotnet/Telemetry/TelemetryClient.cs (tiered exit budget)
14. https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md (`source` + `id` dedup)
15. https://github.com/open-telemetry/opentelemetry-dotnet/blob/main/src/OpenTelemetry.Exporter.OpenTelemetryProtocol/README.md (disk retry carries credentials)

## Review log (2026-12-04)

Adversarial review, 37 findings. Each was re-checked: spec pages re-fetched (`configuration/sdk.md`, the stabilisation blog, `language-support-status.md`, the OTLP spec), every revised check run on ocx `e0cf652d`, grim `72d3fce1` and conventions, and the pending scripts confirmed absent from all audited trees. Tally: 33 fixed, 3 downgraded or dropped, 1 superseded, 0 rejected outright (4 partial rejections noted in the action).

| Rule | Finding | Action |
|---|---|---|
| Dated facts: Declarative config | Status page has no Rust, Swift, .NET rows; formats are 1.0.0/rc.3/rc.2, not 1.2.0; PHP missing | Fixed. Confirmed: page tracks cpp, go, java, js, php, python. Rust cited to the probe, Swift to the code read ([cfg] §7), .NET to its README; v1.2.0 cited to the releases page; per-language file formats added; PHP listed as out of scope. |
| Dated facts: `OTEL_CONFIG_FILE` Stable | No cited page marks the variable Stable | Fixed. `sdk.md` reads "Stable except where otherwise specified" and leaves the variable unmarked; the 2026-03-05 blog does list `OTEL_CONFIG_FILE` as stable. Row now states both and cites both. |
| TEL-RUN-02 vs Verdict 2 | 2 s CI cap made bulk-exporter retry rows unsatisfiable | Fixed. Carve-out added to TEL-RUN-02 and Verdict 2: bulk exporters are bounded by step and exporter timeout. |
| Verdict 11 / TEL-CFG-05 vs `TEL-USE-03` | Claimed a rung the landed ladder lacks; open question 7 contradicted TEL-CFG-08 | Fixed here: Verdict 11 and TEL-CFG-05 now say the rung is not yet in `TEL-USE-03`; question 7 reworded to keep off sources. The usage-file amendment is owner question 8 (this pass writes only this file). |
| TEL-RUN-14 (MUST) | Bounds and modes are unsourced but carried MUST | Downgraded by split. TEL-RUN-14 keeps MUST for payload-only storage; new TEL-RUN-15 (CONSIDER, "suggested, unsourced") holds bounds and modes. |
| TEL-RUN-11 (MUST) | Retry set, `Retry-After`, backoff are SHOULD in the spec | Downgraded by split. TEL-RUN-11 keeps MUST for one attempt and the two spec MUST NOTs; new TEL-RUN-16 (SHOULD) holds the retry set, `Retry-After`, backoff and the single timeout. Re-fetch showed the spec's HTTP retryable table also lists 408; added. |
| TEL-RUN-12 rationale | "Deliberately non-idempotent" is not spec wording | Fixed. Now "at-least-once: a resend can duplicate data, a deliberate trade-off (OTLP Known Limitations)". |
| TEL-CFG-01 / TEL-CFG-10 | Generic spec restatement | Downgraded: TEL-CFG-01 scoped to tools that build the URL themselves (MUST kept for them, gone for SDK users). TEL-CFG-10 dropped; content folded into AI failure mode 7; ID left as a gap. |
| ALL (format) | `\|` inside table code spans breaks ERE alternation when copied | Fixed. Every command moved to the fenced [Checks](#checks) block with plain `|`. The OBS-12 row keeps `\|` because it is table text for its target file; a note says to unescape. |
| ALL (scope) | Unscoped greps dominated by research prose; cwd not stated | Fixed. Shared pathspec arrays exclude `.agents`, `.claude`, `docs`, `*.md`; Checks states bash from the repo root. |
| TEL-RUN-01 | Grep cannot see scope; matches trait definitions | Fixed. Locator restricted to `*telemetry*` paths (unscoped `*.rs` also hit 22 socket `.shutdown()` calls in grim) with `fn` definitions filtered; marked locator; gate is TEL-RUN-03's pending script. |
| TEL-RUN-02 | Pattern hits unrelated timeouts; range not machine-read | Fixed. Scoped to telemetry paths plus a numeric filter printing any bound above 5000; it flags ocx `destination.rs:23` (`1..=10_000`). Unit test with `5001` kept. |
| TEL-RUN-03 | Print grep matches `eprintln!`, md, yml; script missing | Fixed. `eprintln!`, yml and test trees excluded; script marked pending with the scratch fallback. |
| TEL-RUN-04 | Misses .NET simple-processor spellings | Fixed. Added `SimpleActivityExportProcessor` and `ExportProcessorType.Simple`; 0 code hits on ocx, grim. |
| TEL-RUN-05 | No command | Fixed. Manifest grep and an `strace` connect count. |
| TEL-RUN-06 | Exit grep matches every exit; comment matches abort grep | Fixed. Rust gets a clippy `disallowed-methods` ban (ocx already uses that mechanism for env reads); other languages keep a locator; abort grep anchored to skip comments. The `grep -B3 \| grep -c` proposal not adopted: proximity does not prove a flush. |
| TEL-RUN-07 | Prose only | Fixed. Signal commands given; script pending as `checks/sigterm.sh`. |
| TEL-RUN-08 | Presence grep; no command for the flush | Fixed. Grep scoped to job env assignments; unit test for the exit flush named. |
| TEL-RUN-09 | Over-broad; script missing; grim 0 hits as possible violation | Fixed: scoped grep, script pending. Partial reject: grim sends one usage record, not a bulk export, so TEL-RUN-09 does not apply to it. |
| TEL-RUN-10 | md hits; Collector grep dead in audited repos | Fixed. (a) assignment-only grep minus `+ 1024`, prints nothing on ocx and conventions; (b) Collector grep tied to the repo holding the production config, not yet identified (no audited repo holds one). |
| TEL-RUN-11 (grep) | Presence grep cannot find a forgotten builder | Fixed with an inverted check over `(Log\|Span\|Metric)Exporter::builder(` files. Partial reject of the `with_http` pattern: raw `reqwest` clients carry no SDK retry policy. Mock test listed as to-write. |
| TEL-RUN-12 | No command | Fixed. Equal-id unit test is the gate; locator added. Partial reject: `run_id` dropped from the pattern (all 20 ocx hits are CI run ids). |
| TEL-RUN-13 | Noisy grep; CI check not commanded | Fixed. Scoped file-write locator, tests and manifests excluded; CI `find` check for a non-empty `.jsonl`. |
| TEL-RUN-14 (grep) | `grep -r`, manual | Fixed. `find ... \| xargs grep -l -F CANARY`; mode checks moved to TEL-RUN-15. |
| TEL-CFG-01 (grep) | 90/30 hits, not mechanisable | Fixed. Construction-site pattern minus literal URLs gives one site per exporter (ocx 2, grim 1). Partial reject: `:!*test*` does not help, Rust tests are inline. |
| TEL-CFG-02 | Proximity not computed | Fixed. File-level check: endpoint written, protocol never named. It finds the conventions violation and newly flags ocx `test-telemetry/action.yml:46` (added to the fleet table). |
| TEL-CFG-03 | Dead pattern; misses shell forms | Fixed. Covers `KEY: v`, `KEY=v`, `export`, BSP/BLRP timeouts; tested on samples. |
| TEL-CFG-04 | Pattern misses `.env("K","1")` and dict forms | Fixed. Pattern matches quoted, comma and dict forms (tested); tool-gate test fixtures exempted per `TEL-USE-06`. |
| TEL-CFG-05 | No command | Fixed. Locator plus the existing matrix row under `strace`. |
| TEL-CFG-06 | No command | Fixed. Locator; tests named by content. |
| TEL-CFG-07 | No command | Fixed. Docs locator plus the layered test. |
| TEL-CFG-08 | Prose hits only; code count not separated | Fixed. Scoped checks: (a) experimental name, (b) `OTEL_CONFIG_FILE` reads; both 0 in fleet code, fleet row updated. |
| TEL-CFG-09 | No command | Fixed. Exit-code comparison command. |
| TEL-CFG-10 (grep) | Pattern misses YAML, quoted, call forms | Superseded: rule dropped (see above); the reviewer's wider pattern now backs AI failure mode 7. |
| TEL-CFG-11 | No command, no `facts.md` | Fixed as manual plus pending `facts.md`. Partial reject: `grep -c https` per row counts links, not support claims. |
| OBS-12 | ADR comment per line ungreppable; force_flush check uncheckable | Fixed. Pin and feature filters skip `.workspace = true` lines (both print nothing on ocx, grim); ADR link required per dependency group (grim has one block comment); `force_flush` scope marked manual; `\|` note added. |
| ALL (non-grep checks) | Several rules have no runnable check; scripts absent | Fixed. Every row now names a command or a to-write test; pending scripts tagged, owner question 9 added. |
