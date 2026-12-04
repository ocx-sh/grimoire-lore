---
name: telemetry-review
description: On-demand review of telemetry and observability changes against the telemetry-quality and telemetry-dashboards rule sets, covering consent and opt-out, payload privacy, crash reporting, exit and flush behaviour, OTEL_* configuration, trace context across processes and CI runs, attribute and metric naming, cardinality, Collector configs, build-tool traces, dashboards, alerts and queries, with every finding citing a TEL rule ID, file and line and a concrete failure scenario. Use when someone asks to review or audit telemetry, OpenTelemetry instrumentation, usage analytics or DO_NOT_TRACK handling, the privacy of a telemetry payload, a Collector config, or a pull request that touches tracing, metrics, exporters, CI trace context or dashboards. Not for writing new instrumentation unless asked.
license: Apache-2.0
metadata:
  summary: Reviews a diff or named paths against the telemetry rules with static scans, runtime checks and a code read, and reports findings with rule ID, failure scenario and evidence class
  keywords: telemetry,review,audit,opentelemetry,otlp,privacy,consent,do-not-track,collector,trace-context,dashboards,alerts,cardinality,telemetry-review,telemetry-quality
  grim.requires.skills.telemetry-quality-reference: "./telemetry-quality-reference:0"
  grim.requires.skills.telemetry-dashboards-reference: "./telemetry-dashboards-reference:0"
---

# telemetry-review

Contents: [Stop condition](#stop-condition) · [Before you start](#before-you-start) ·
[1 Scope](#1-scope) · [2 Load](#2-load-the-rules) · [3 Static scans](#3-run-the-static-scans) ·
[4 Runtime checks](#4-run-the-runtime-checks) · [5 Code read](#5-read-the-code-in-dimensions) ·
[6 Checklist](#6-the-consent-and-privacy-checklist) · [7 Refute](#7-try-to-refute-each-finding) ·
[8 Report](#8-report) · [Non-Negotiables](#non-negotiables-copy) ·
[Dashboard Non-Negotiables](#dashboard-non-negotiables-copy) ·
[What agents get wrong](#what-agents-get-wrong-here) · [Dates and versions](#dates-and-versions) ·
[Siblings](#siblings)

The `telemetry-quality` and `telemetry-dashboards` rules load when an agent edits a file under
their paths. This skill is the explicit trigger: grade a pull request, a branch, a Collector
config or a payload nobody is editing. It reports. It never fixes unless asked, and it never
silences a check.

## Stop condition

Stop when the report is delivered with its three parts: Findings, Needs owner decision and
`did not run:`. Write what ran, on what, with which result and what was not covered. Never write
"private", "compliant" or "no personal data" as a verdict: write that a check found nothing in
its scope, and name what it did not cover.

## Before you start

- `QREF` is `.claude/skills/telemetry-quality-reference`, `DREF` is
  `.claude/skills/telemetry-dashboards-reference` (`~/.claude/skills/` when installed globally).
  `CHECKS` is `QREF/checks`. A missing rule or skill means the set is not installed: say
  `grim add ghcr.io/ocx-sh/lore/telemetry-quality` (and `telemetry-dashboards` for dashboard
  files) and stop.
- Tools: `python3` 3.11 or newer (standard library only), POSIX `sh`, `bash`. `promtool`,
  `pint` and `duckdb` only for the dashboard rows. A missing tool goes under `did not run:`.
- Runtime checks execute the tool under test. Run them only on a binary the owner wants run,
  built from the branch under review, in a scratch directory with a fresh `HOME`.
- Windows and macOS behaviour was not measured (host Linux, 2026-12-04). Say so for any change
  that touches paths, signals or a shell.

## 1. Scope

Input: the request. Output: the list of files in scope, the base to compare against and the
touched families.

- Named paths or a pull request: use them as given.
- Nothing named: the branch diff.

```sh
git diff --name-only --diff-filter=d --merge-base origin/HEAD
git diff --numstat --merge-base origin/HEAD | awk '{n+=$1+$2} END{print n+0}'
```

Drop agent config (`CLAUDE.md`, `AGENTS.md`, `SKILL.md`, `.claude/`), vendored copies and
generated output. A diff over 2,000 changed lines is split into reviewable units by family
(consent and privacy, runtime, correlation, pipeline, dashboards); say the split in the report
and review each unit completely. Done: every file has a family, and a file in none is out of
scope.

## 2. Load the rules

The 21 Non-Negotiables below are a copy of `rules/telemetry-quality.md`; when the installed rule
differs, the installed rule wins. When dashboard, alert or query files are in scope, also load
the dashboard list below, copied from `rules/telemetry-dashboards.md`. Then read only the depth
files the rule's routing table names for the touched files, plus the language file for each
language touched. Done: you hold the rule IDs that apply to each file.

## 3. Run the static scans

Run from the repository root. Each Python script prints `--help`, exits 0 clean, 1 on findings and
2 on a bad call. The shell scripts have no `--help`: self-test with
`sh "$CHECKS"/telemetry-lint.sh --self-test` and `bash "$CHECKS"/use-cases-lint.sh v_selftest`.
Gate on output, never on the exit code alone. A zero counts only because the self-test shows the
script printing on a planted violation; run the self-test first when you have not seen the script
red. A stderr line ending `unset` means the scan did not run: file it under `did not run:`.

```sh
sh "$CHECKS"/telemetry-lint.sh                    # TEL-ATTR, TEL-SIG, TEL-TIME
bash "$CHECKS"/use-cases-lint.sh                  # TEL-SVC, TEL-LIB, TEL-DESK, TEL-AGENT, TEL-TEST; set the scope variables it names
python3 -I "$DREF"/checks/dashboard_lint.py "$DASH_DIR"    # TEL-DASH-02 to 04, dashboards in scope only
python3 -I "$DREF"/checks/burn_lint.py "$RULES_DIR"        # TEL-DASH-08, 09, 11, alert rules in scope only
```

Also run each language file's verification blocks for the language touched, and `pipeline.md`'s
blocks for a Collector config. A script whose input is absent goes under `did not run:`.

How to file each result:

| Output | Goes to | Evidence class |
|---|---|---|
| a lint line with `path:line:text` | Findings | `ran` |
| a hit that needs context to be a defect | Needs owner decision, until the code is read | `read` |
| a lint that scanned no files | `did not run:` with the reason | none |

Done: each script has an exit code and its output under `ran:` or a reason under `did not run:`.

## 4. Run the runtime checks

When a binary builds from the branch, run the Gate of the `telemetry-quality` rule. Set `BIN`,
`CMD`, `TOOL_VAR` and `SPAWN_CMD` for the tool; a bulk exporter also sets `N` and `EXPORT_DIR`.

```sh
python3 -I "$CHECKS"/exit_budget.py --budget-ms 500 -- "$BIN" "$CMD"           # TEL-RUN-01 to 03
python3 -I "$CHECKS"/optout_matrix.py --var "$TOOL_VAR" -- "$BIN" "$CMD"  # TEL-USE, TEL-PRIV-03
python3 -I "$CHECKS"/canary_payload.py -- "$BIN" "$CMD"                        # TEL-PRIV-07, 09, 11
python3 -I "$CHECKS"/carrier_continuity.py -- "$BIN" "$SPAWN_CMD"              # TEL-CORR-12, a tool that spawns
python3 -I "$CHECKS"/count_check.py --expected "$N" "$EXPORT_DIR"              # TEL-RUN-09, a bulk exporter
```

A binary that does not build, a tool that spawns nothing and a tool with no bulk export put the
matching step under `did not run:` with that reason. A failing run is a finding with the output
as evidence: quote the shortest decisive line. Never report a static pass as a runtime pass.
Done: each step has an exit code or a named `did not run:`.

## 5. Read the code in dimensions

Evidence class `read`. One pass per dimension, so a pass looks for one kind of defect. Skip a
dimension the diff does not touch and say so.

1. **Consent and privacy**: the arming gate, the off ladder, ids, the exported field list, the
   never-collected list, crash reporting, the page. Use [the checklist](#6-the-consent-and-privacy-checklist).
2. **Runtime and config**: the exit deadline, processor and flush on every exit path, retries,
   queue size, the `OTEL_*` reads, URL construction, init failure.
3. **Correlation and CI**: how context enters and leaves, the parent ladder, wrappers, headers,
   CI identity, reruns, dispatch hops, metric dimensions.
4. **Vocabulary and signals**: names and prefixes, the primary signal, cardinality, units,
   clocks, renames.
5. **Pipeline**: Collector pin, processor order, queue, redaction placement, bind and auth,
   derived metrics, the canary test that ships with the config.
6. **Build tools**: cache-key inputs, converter parent, per-field allow-list, timestamps, cache
   truth.
7. **Dashboards and queries**: generator and render, units and descriptions, quantile shape,
   burn windows, staleness, recipes with goldens.

Done: each dimension in scope has findings or `clean`.

## 6. The consent and privacy checklist

Each item is yes or no. A "no" is a finding and names the rule to fix. Items cite rule IDs from
the `telemetry-quality` set.

1. No byte, no id file and no marker before arming; the positive control row connects (TEL-USE-01).
2. Any off source beats any on source, `OTEL_<SIGNAL>_EXPORTER=none` included; one matrix row per
   source plus a positive control (TEL-USE-03, TEL-USE-14).
3. `DO_NOT_TRACK` and the tool variable parse toward off; an invalid value warns by name only
   (TEL-USE-04, TEL-USE-05).
4. `OTEL_*` alone never arms; CI and agent detection are tags only (TEL-USE-07, TEL-USE-10).
5. `log` mode prints the byte-exact payload and opens no socket (TEL-USE-09).
6. The id is a UUID v4, created only on an armed run with a destination, no-clobber, never in CI,
   deleted on opt-out (TEL-PRIV-02, TEL-PRIV-03, TEL-PRIV-05, TEL-PRIV-14).
7. The usage record has no trace context; the invocation id is `service.instance.id` and the
   dedup key (TEL-CORR-11, TEL-ATTR-03, TEL-RUN-12).
8. An attribute allow-list from one constants module; the never-collected list matches the
   schema (TEL-PRIV-07, TEL-PRIV-09); a canary harness runs in CI (TEL-PRIV-11, SHOULD).
9. No document calls an id-carrying payload "anonymous" (TEL-PRIV-16).
10. Crash upload sits behind its own switch, with a fixed schema, no message text, Sentry-class
    overrides in place and no minidump (TEL-PRIV-12, TEL-CRASH-02, TEL-CRASH-04).
11. A release build remaps three path prefixes, and `strings` finds no build path (TEL-CRASH-01).
12. The telemetry page has items 1 to 6 and 14 (MUST) and 7 to 13 (SHOULD); its field table is
    checked in CI (TEL-GOV-01).
13. The page names the controller; with a maintainer collector it also names the retention job,
    the Art. 30 record, the Art. 28 agreement, the transfer basis, the IP drop and deletion by id
    (TEL-GOV-02, TEL-GOV-05, TEL-PRIV-15).
14. A field change bumps `schema_version` and the page in one change (TEL-GOV-03).
15. A managed switch disarms everywhere, arms only toward an operator destination and loses to a
    user off (TEL-GOV-04).
16. An installer sends nothing unless armed; an update check is listed with its own switch
    (TEL-USE-12, TEL-USE-13).
17. Every legal statement names its jurisdiction and date and says "not legal advice"
    (TEL-GOV-01 item 13); the Omnibus is written as a proposal; EDPB 2/2023 is cited as
    Version 2.0, never "draft" (TEL-USE-01, TEL-PRIV-16).

Done: every item has yes, a finding or `not in scope`.

## 7. Try to refute each finding

Before you report, try to show the code is safe. This is where false positives die.

1. Quote check: `grep -qF -- "QUOTE" FILE` succeeds, or the finding is invented.
2. Rule check: the cited ID exists in the installed rule set and its severity is the row's.
3. One defect, one finding: deduplicate by `file:line` and quote.
4. Hedged wording ("may", "might", "potentially", "could") means the finding is not established:
   move it to Needs owner decision.
5. A finding with no failure scenario (the input, the state and the wrong outcome) is a style
   opinion: drop it.
6. A finding that the code contradicts on a second read, or that a pinned decision of the rule
   covers, is dropped. Re-arguing a pinned decision is not a finding.

## 8. Report

One document. Order Findings by severity, then by file.

```
# Telemetry review: TARGET
scope: 14 files, 2 units (consent and privacy, runtime)
ran: telemetry-lint.sh (clean), exit_budget.py (500 ms, 5 runs), optout_matrix.py (14 rows + control)
did not run: carrier_continuity.py (tool spawns no children), Windows (not measured)

## Findings
- file: src/telemetry/gate.rs:42
  quote: if env::var("DO_NOT_TRACK").as_deref() == Ok("1")
  rule: TEL-USE-04
  evidence: read
  severity: MUST
  scenario: DO_NOT_TRACK=true is set; the gate does not match, the run is sent
  fix: parse 1, true, yes and on case-insensitively

## Needs owner decision
- topic: consent default
  observed: the gate defaults on when the config file is absent
  decision: TEL-USE-02 needs the owner's recorded decision
  blocking: yes

## Counts
2 Findings (1 MUST, 1 SHOULD), 1 Needs owner decision, 5 dimensions clean
```

Per finding: `file:line`, a verbatim `quote` of at most 120 characters, `rule` (a TEL ID),
`evidence` (`ran` for a script or runtime result, `read` for the code), `severity` inherited from
the row, a `scenario` with the input and the wrong outcome, and a one-line `fix`. Code-read
findings use "the source shows". A `ran` finding names the script and the line of output.

Run the claim scan on your own report before you hand it over; it prints nothing on a pass:

```sh
grep -nEi 'is (fully )?(private|compliant|gdpr[- ]compliant|anonymous)|no personal data|privacy[- ]safe|complies with' report.md
```

## Non-Negotiables (copy)

A copy of the table in `rules/telemetry-quality.md`, so this skill works when the rule is not
loaded. The installed rule wins on any difference.

| # | Rule | ID |
|---|---|---|
| 1 | Usage telemetry is off until a user, operator or committed config arms it. An `OTEL_*` endpoint, header or protocol never arms it. An installer or postinstall hook sends nothing and writes no id. | TEL-USE-01, TEL-USE-07, TEL-USE-12 |
| 2 | Keep one off ladder in the tool's own gate, and any off beats any on: never-send commands, `DO_NOT_TRACK` (1, true, yes, on), `OTEL_SDK_DISABLED` (case-insensitive true), `OTEL_<SIGNAL>_EXPORTER=none`, the tool variable. An unrecognised tool value is off with one warning. CI and agent detection are tags, never consent. | TEL-USE-03, TEL-USE-04, TEL-USE-05, TEL-USE-06, TEL-USE-10, TEL-CFG-05 |
| 3 | Export only keys from one checked-in constants module with literal keys and bounded values. Never export argv, flag or env values, paths, user or host names, error text or URLs with userinfo. Never call a payload that carries an id "anonymous". | TEL-PRIV-07, TEL-PRIV-09, TEL-PRIV-16 |
| 4 | The only stable id is a CSPRNG UUID v4, created only on an armed run that has a destination, no-clobber, read defensively. A hash is `H(salt, value)` with a never-sent per-installation salt. | TEL-PRIV-02, TEL-PRIV-03, TEL-PRIV-04, TEL-PRIV-06 |
| 5 | Remote crash reporting is off, with zero network calls, until its own switch is on. A crash record carries no message, payload, arguments or environment. A Sentry-class SDK runs with every collection category off. | TEL-PRIV-12, TEL-CRASH-02, TEL-ATTR-08 |
| 6 | Run every telemetry exit path under one absolute deadline enforced outside the SDK. With the endpoint dead, exit code and stdout are byte-identical to a telemetry-off run. An SDK init failure warns and never aborts. | TEL-RUN-01, TEL-RUN-03, TEL-CFG-09 |
| 7 | Never pair a simple processor with a network exporter in a CLI, CI step, test run or batch job. Flush explicitly before every hard exit. A panic hook never opens a connection. | TEL-RUN-04, TEL-RUN-06, TEL-RS-05 |
| 8 | An interactive tool sends one attempt with SDK retries off. Nothing retries a 4xx or a partial success. A spool or mirror never stores headers, tokens or URLs with userinfo. | TEL-RUN-11, TEL-RUN-14 |
| 9 | Pair every bulk export with an expected count from the source of truth. Size SDK queues from that count, never the 2048 default. | TEL-RUN-09, TEL-RUN-10 |
| 10 | A hand-built exporter builds the URL like the spec: a generic endpoint gets `/v1/<signal>`, a per-signal endpoint is used as-is. Shipped config states protocol and scheme. `OTEL_*` timeouts are milliseconds in your parser and never exported across languages. Never rely on `OTEL_SDK_DISABLED` to silence a child. | TEL-CFG-01..04 |
| 11 | No SDK reads `TRACEPARENT` by itself (probed in eleven runtimes). Extract it once at startup through the propagator. Pass context to a child only in a per-child copy of the environment, never by writing the process's own environment. Keys are upper case. | TEL-CORR-01, TEL-CORR-03, TEL-CORR-04 |
| 12 | A wrapper inherits context by default and never scrubs `TRACEPARENT`, `TRACESTATE`, `BAGGAGE` or `OTEL_RESOURCE_ATTRIBUTES`. It never forwards OTLP exporter headers to a child, `$GITHUB_ENV`, a dotenv, `docker run -e` or meta-data. Baggage keys come from an allow-list. | TEL-CORR-05, TEL-CORR-06, TEL-CORR-07 |
| 13 | Usage telemetry never reads trace context and never carries a trace or span id. Context never crosses containers, `sudo` or ssh unless passed by name. | TEL-CORR-11, TEL-CORR-10 |
| 14 | In CI one trace is one run attempt. On GitHub derive ids with the receiver formula and re-derive in every job, never carry them through job outputs. Adopt a CI-injected context unchanged. Derive an id only as a hash prefix. | TEL-CI-01..05 |
| 15 | Every CI process carries the run id, task name and task run id, and the attempt under your reverse-domain prefix. Run id, attempt, commit and trace id never become metric dimensions or metric resource attributes. | TEL-CI-06, TEL-CI-09 |
| 16 | Mint a random UUID v4 `service.instance.id` per process (the invocation id), never derived from the installation id, host or pid. Prefix project names with a reverse domain you control. Never hard-rename, delete or retype a shipped name: rename in the four steps. | TEL-ATTR-03, TEL-ATTR-04, TEL-ATTR-09 |
| 17 | Declare one primary signal per tool; without an SDK trace pipeline that is one event record per invocation. Never put an identifier or free value on any metric dimension, including View attributes and `spanmetrics` or `count` dimensions. | TEL-SIG-01, TEL-SIG-03 |
| 18 | Resolve the parent with the five-step ladder: ignore switch, valid inherited `TRACEPARENT`, valid provider-named context such as `CI_TRACEPARENT`, CI derivation, random root. A derived id never overrides a valid carrier. | TEL-CORR-02 |
| 19 | Give every exporter that leaves the host a persistent `sending_queue` on a durable volume. Ship a canary test, naming the config it loads, with every config that exports to a shared backend. Metrics derived from short-lived producers drop per-process and per-person identity. The githubreceiver gets the run-id string transform. | TEL-PIPE-04, TEL-PIPE-08, TEL-PIPE-12, TEL-PIPE-16 |
| 20 | Never put a per-run value into a build cache-key input. A converter resolves its parent from the build's recorded carrier before its own `TRACEPARENT`, reads build events through a per-field allow-list, takes every timestamp from the source record, and classifies cache truth from the executor record as `hit`, `miss` or `uncacheable`. | TEL-BUILD-01, TEL-BUILD-02, TEL-BUILD-04, TEL-BUILD-05, TEL-BUILD-06, TEL-TIME-02 |
| 21 | GenAI prompt and completion content capture stays off unless explicitly enabled. | TEL-AGENT-03 |

## Dashboard Non-Negotiables (copy)

A copy of the Non-Negotiables of `rules/telemetry-dashboards.md`, for dashboard, alert and query
files only. The installed rule wins on any difference.

| # | Rule | ID |
|---|---|---|
| 1 | Dashboards are Classic JSON rendered from a committed spec, never hand-edited. | TEL-DASH-01 |
| 2 | Use a `$ds` datasource variable, never a datasource uid. | TEL-DASH-02 |
| 3 | Every panel has a unit and a one-question description. | TEL-DASH-03 |
| 4 | `histogram_quantile` runs over `sum by (le, ...)` only. | TEL-DASH-04 |
| 5 | A burn-rate alert joins two windows with `and` and has no `for:`. Staleness uses `last_over_time(...[7d])`. | TEL-DASH-08, TEL-DASH-10 |
| 6 | Run promtool, pint and the seeded negative on every rule file. | TEL-DASH-12 |
| 7 | Read Collector JSON with an explicit schema and `$.` paths, deduplicate on `(trace_id, span_id)`, and group reruns by the run id of the CI run. | TEL-QRY-02, TEL-QRY-03, TEL-QRY-05, TEL-QRY-06 |
| 8 | No bare instant selector on short-process metrics; promote resource attributes instead of joining `target_info`. | TEL-QRY-08, TEL-QRY-09 |
| 9 | Ship a recipe only with its fixture, command, engine version and golden output; the `otlp` extension only under 100 MB. | TEL-QRY-11, TEL-QRY-04 |
| 10 | A Foundation SDK is used only pinned. | TEL-DASH-07 |

## What agents get wrong here

A review fails in three ways: it trusts a green script, it reports the first plausible reading,
and it restates a row instead of citing it. The rows below are the defects a diff most often
carries; look for each by ID, and cite the row, not this list.

- **Consent**: the majority design, a narrow `DO_NOT_TRACK` parse, an arming endpoint, a debug
  or notice path that sends, CI counted as installations, an undated legal claim, an off ladder
  nothing exercises (TEL-USE-01, 03 to 07, 10, 14, TEL-PRIV-16).
- **Privacy**: `record_exception(err)`, raw `url.full`, `sys.argv`, all detectors, a regex
  redactor in place of an allow-list, a salt in the payload, an eager id file, a crash reason
  from `str(exception)` (TEL-PRIV-02, 03, 04, 07, 09, 10, 11, 12).
- **Runtime**: trusting `shutdown()` to bound exit, a simple processor "so no span is lost", a
  flush only in `Drop`, `defer` or `atexit`, unbounded retry, headers in a debug spool, a
  pipeline built for one ping (TEL-RUN-01, 04, 05, 06, 11, 14).
- **Config**: `OTEL_SDK_DISABLED=1` as a kill switch, wrong timeout unit, appended `/v1/traces`
  on a per-signal endpoint, one language's behaviour read as universal, init failure that aborts
  the host (TEL-CFG-01 to 05, TEL-CFG-09).
- **Correlation**: expecting an SDK, `docker run`, `sudo` or ssh to carry `TRACEPARENT`, writing
  the process's own environment, forwarding OTLP headers, a wrapper that scrubs context, usage
  telemetry stamped with a trace id (TEL-CORR-01, 03, 05, 06, 10, 11).
- **CI identity**: the run id alone as identity, job outputs carried across reruns, an attempt
  taken from a retry counter, a run id or attempt on a metric dimension (TEL-CI-01 to 04, 09).
- **Vocabulary and signals**: a bare application prefix, a hard rename, an identifier on a
  metric or in a span name, `spanmetrics` left unlimited, milliseconds beside seconds, an
  interpolated span name (TEL-ATTR-03, 04, 09, TEL-SIG-03, 04, 05, 07, 08).
- **Pipeline**: an in-memory queue called persistent, a stale processor id or order, an
  allow-list without `service.name`, a file exporter before redaction, per-process identity in a
  derived metric, a receiver and a closing job both emitting the root (TEL-PIPE-04, 07, 08, 12,
  16, 18).
- **Build tools**: a per-run value in a cache key, the tool's own id as the trace id, whole
  events as attributes, `now()` on a post-hoc span, fields whose names lie about cache
  (TEL-BUILD-01, 02, 04, 05, 06).
- **Dashboards and queries**: a hand-edited render, a missing unit, a quantile over a sum that
  dropped `le`, an alert with no volume guard, a recipe with no golden (TEL-DASH-01, 03, 04, 08,
  TEL-QRY-11).
- **The review itself**: reporting a lint that scanned nothing as clean, and a runtime check as
  run when the binary did not build (TEL-ATTR-06).

## Dates and versions

Read 2026-12-04. The Non-Negotiables above are a copy as of that date and are checked against
the rule at each release of this skill. Each depth file dates its own version-specific facts.
Claims marked UNVERIFIED (2026-12-04) in a depth file never support a Finding at MUST. Not
studied: Windows and macOS behaviour, PowerShell 5.1, profiles, zero-code agents for CLIs.

## Siblings

- `telemetry-instrument`: add or extend telemetry; this skill grades the result.
- `telemetry-correlate`: fix a finding about identity across processes and CI runs.
- `telemetry-analyze`: write a dashboard, alert or query this skill flags.
- `ux-review`: login forms, pages and CLIs; `marketing-review`: marketing claims.
- Language sets: logging and stream discipline, which this skill does not grade.
