---
name: telemetry-instrument
description: Procedure for adding or extending telemetry in a command-line tool, CI step, build wrapper, batch job, service, library, desktop app or AI agent, covering the signal shape per use case, OpenTelemetry SDK or a hand-built single request per language, the OTEL_* configuration contract, the consent and opt-out ladder, the exported field allow-list, crash reporting, the bounded exit flush and the TELEMETRY.md page. Use when someone asks to add telemetry, tracing, OpenTelemetry or OTLP export, product usage analytics in a tool, crash reporting or metrics to a codebase, to instrument a CLI or service, to add an opt-out or DO_NOT_TRACK support, or to stop telemetry export from slowing down or breaking exit. Not for linking processes or CI jobs into one trace (telemetry-correlate), dashboards or queries (telemetry-analyze), or web, docs-site or campaign analytics (marketing-measurement, docs-instrument).
license: Apache-2.0
metadata:
  summary: Nine steps from classifying the process to running the telemetry Gate, with a stop for the owner's consent, destination and data decisions before any code
  keywords: telemetry,opentelemetry,otel,otlp,instrumentation,usage-analytics,opt-out,do-not-track,consent,privacy,crash-reporting,exit-flush,cli,service,library,batch-job,telemetry-instrument
  grim.requires.skills.telemetry-quality-reference: "./telemetry-quality-reference:0"
---

# telemetry-instrument

Contents: [Stop condition](#stop-condition) · [Before you start](#before-you-start) ·
[1 Classify](#1-classify) · [2 Inventory](#2-inventory) · [3 Ask the owner](#3-ask-the-owner) ·
[4 Tables first](#4-write-the-tables-before-code) · [5 Shape](#5-pick-the-shape) ·
[6 Implement](#6-implement-in-this-order) · [7 Tests](#7-add-the-tests-the-gate-runs) ·
[8 TELEMETRY.md](#8-write-telemetrymd) · [9 Gate](#9-run-the-gate) ·
[Refuse](#refuse) · [What agents get wrong](#what-agents-get-wrong-here) ·
[Dates and versions](#dates-and-versions) · [Siblings](#siblings)

The `telemetry-quality` rule loads when an agent edits a file under a telemetry path. This
skill is the explicit trigger: start telemetry in a tool that has none, or extend what exists.
It cites rule IDs and never restates a row. The rows, their rationale and their verification
live in the `telemetry-quality-reference` skill.

## Stop condition

Stop when every Gate step of the `telemetry-quality` rule has a pass, a finding or a named
`did not run:` with its reason, and the report lists the owner decisions taken. Stop at
[step 3](#3-ask-the-owner) until the owner answers. A green Gate proves six contracts on the
commands run and nothing about a field nobody planted a canary in; say so.

## Before you start

- `REF` is the `telemetry-quality-reference` skill: `.claude/skills/telemetry-quality-reference`
  (`~/.claude/skills/` when installed globally). `CHECKS` is `REF/checks`, `TEMPLATES` is
  `REF/templates`. A missing skill means the set is not installed: say
  `grim add ghcr.io/ocx-sh/lore/telemetry-quality` and stop.
- Tools: `python3` 3.11 or newer (standard library only) and a POSIX `sh`. Windows and macOS
  behaviour was not measured (host Linux, 2026-12-04); list it under `did not run:`.
- Write only what a written question needs. Telemetry that nobody reads is a privacy cost with
  no benefit.

## 1. Classify

Input: the change request and the repository. Output: use case, primary signal, consent rule,
exit rule and metric set, one line each.

Map the change to a row of `REF/use-cases.md`. Pick the row by process lifetime and by who
consents, never by language: a Rust batch job is a batch job, a Python service is a service.
Read only the depth files that row names, plus the language file for each language touched:
`rust.md`, `python.md`, `typescript.md`, `shell.md`, `go-and-dotnet.md`, `jvm.md`,
`swift-and-cpp.md`. Done: the five lines exist and each cites the row it came from.

## 2. Inventory

Locate what exists before adding anything. Run from the repository root.

```sh
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/*' | xargs -0 -r grep -s -H -n -E -e 'opentelemetry|OTEL_[A-Z_]+|TRACEPARENT|DO_NOT_TRACK|otlp|sentry|posthog|segment|mixpanel|amplitude' --
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/TELEMETRY.md' ':(glob)**/*telemetry*' | xargs -0 -r grep -c -H -e '' --
```

Ignore `Binary file ... matches` lines. Look for: SDK dependencies in the manifest, `OTEL_` reads, a `DO_NOT_TRACK` read, a telemetry
module, an id file, a crash reporter, an update check, `TELEMETRY.md`. A vendored directory and
a lockfile hit are noise: read the manifest instead. Done: each item is listed with `file:line`
or `none`.

## 3. Ask the owner

Stop and wait. Do not write code before these answers exist. Output: the answers, quoted.

1. The consent default (TEL-USE-01, TEL-USE-02). Default off. An opt-out default needs the
   owner's recorded decision with its reason. Never pick it yourself.
2. The destination and its controller (TEL-GOV-02): who runs the collector, who retains the
   data, where it goes.
3. The written questions the data answers, each with who acts on the answer (TEL-PRIV-01,
   TEL-MET-01).
4. Whether crash reports are wanted (TEL-PRIV-12, TEL-CRASH-02). Off unless the owner says so.
5. For an adopter with a layout of its own: where instrumentation, the constants module and
   the gate live. The rule loads by a path containing `telemetry`, `otel` or `otlp`.

Done: every answer is recorded in the commit body or the telemetry page.

## 4. Write the tables before code

- The metric-set rows for the use case (TEL-MET-01), with their dimensions and the question each
  answers. Start from `REF/metric-sets.md`.
- The attribute constants module: one checked-in file, literal keys, bounded values, the
  project's reverse-domain prefix (TEL-PRIV-07, TEL-ATTR-04).
- The never-collected list (TEL-PRIV-09): argv, flag and env values, paths, user and host names,
  error text, URLs with userinfo.

Done: a reviewer can read the three tables and know exactly what leaves the host.

## 5. Pick the shape

One bounded request with no SDK pipeline, or an SDK batch pipeline (TEL-RUN-05, TEL-SIG-01,
TEL-SIG-02). A tool that emits one usage event, one root span or a few counters takes the single request. Use an SDK batch pipeline only when library instrumentation needs SDK context or the process emits many spans (TEL-RUN-05). A shell step uses
`TEMPLATES/otel-span.sh` or `TEMPLATES/otel-span.ps1` (`REF/shell.md`) instead of a binary. A
library depends on the API only (TEL-LIB-01). An editor extension obeys the host's telemetry
switch (TEL-DESK-01). Never instrument inside a Nix derivation (TEL-NIX-01). Done: the shape is
named with the rows that justify it.

## 6. Implement in this order

Each step reads one depth file. Do not skip ahead: a payload built before the gate exists is
the common way a first send escapes consent.

1. The off ladder and its parser (`REF/consent.md`, TEL-USE).
2. Id handling (`REF/privacy.md`, TEL-PRIV-02 to 06).
3. The payload from the constants module (`REF/privacy.md`, TEL-PRIV-07, 09).
4. The exporter, its URL and the `OTEL_*` reads (`REF/config.md`, TEL-CFG).
5. The exit deadline and the flush on every exit path, including panics and signals
   (`REF/runtime.md` and the exit row of the language file, TEL-RUN, TEL-RS, TEL-GO).
6. Crash reporting, only if approved (`REF/crash-and-governance.md`).
7. Context extraction when the tool joins a parent: use the language file's snippet. Anything
   beyond that (CI ids, reruns, dispatch hops) is a hand-off to `telemetry-correlate`.

Names and signals: `REF/vocabulary.md` and `REF/signals.md`. Services, libraries, desktop
apps, agents and build tools have their own files (`REF/services-and-libraries.md`,
`REF/desktop-and-agents.md`, `REF/build-tools.md`). Done: every row you touched is cited in the
change description.

## 7. Add the tests the Gate runs

These are the tests the adopter keeps, in its own test layout.

- The off-source table: one row per off source plus a positive control that must connect
  (TEL-USE-14).
- The dead-endpoint exit test: same exit code and stdout as a telemetry-off run, bounded wall
  time (TEL-RUN-03).
- The canary harness in CI: planted secrets absent from every exported byte (TEL-PRIV-11).
- The continuity test when the tool spawns children (TEL-CORR-12).
- A count check for a bulk exporter (TEL-RUN-09).

Done: each test fails on a planted violation. A test that was never seen red is not a test.

## 8. Write TELEMETRY.md

Copy `TEMPLATES/TELEMETRY.md`, fill the placeholders and set a `schema_version` (TEL-GOV-01,
TEL-GOV-03). Every field the code can send is a row of the page; a field change bumps the
version and the page in one change. Do not write "not sold", "no IP stored" or "no crash
reporting" unless a check backs it. Any legal statement names its jurisdiction and date and says
it is not legal advice.

## 9. Run the Gate

Run the Gate block of the `telemetry-quality` rule, then each language file's blocks for the
language touched and `REF/pipeline.md`'s blocks for a Collector config. Set `BIN`, `CMD`,
`TOOL_VAR`, `SPAWN_CMD`, `N` and `EXPORT_DIR` as the rule defines them. Fix and re-run until the
first run's findings are gone. Report:

```
ran: telemetry-lint.sh (clean), exit_budget.py (500 ms, 5 runs, ok), optout_matrix.py (14 rows + control)
did not run: carrier_continuity.py (tool spawns no children), Windows (not measured)
owner decisions: consent default off (TEL-USE-01); destination collector.example.org; crash reports no
```

A step with no input goes under `did not run:` with the reason, never under `ran:`.

## Refuse

- An identifier that no written question needs.
- An opt-out default without the owner's recorded decision.
- A payload that carries an id and is called "anonymous" (TEL-PRIV-16).
- Telemetry armed by an `OTEL_*` endpoint, an installer or a postinstall hook (TEL-USE-07,
  TEL-USE-12).
- A simple processor with a network exporter in a short-lived process (TEL-RUN-04).

## What agents get wrong here

Cite the row; the fix is in the depth file.

- Copy the majority consent design: opt-out because most tools are, arming on the endpoint
  variable, a narrow `DO_NOT_TRACK == "1"` (TEL-USE-01, 03, 04, 07).
- Trust the SDK to bound exit: `shutdown()` with no outer deadline, a simple processor "so no
  span is lost", a flush in `Drop`, `defer` or `atexit` before a hard exit (TEL-RUN-01, 04, 06).
- Read the spec literally for config: `OTEL_SDK_DISABLED=1`, a timeout in the wrong unit,
  `/v1/traces` appended to a per-signal endpoint (TEL-CFG-01 to 05).
- Export free text: `record_exception(err)`, `sys.argv`, raw URLs, all resource detectors
  (TEL-PRIV-07, 09, 10).
- Hash a value and call it anonymous, or derive the invocation id from the installation id
  (TEL-PRIV-02, 06, 16, TEL-ATTR-03).
- Put an identifier on a metric dimension or a span name (TEL-SIG-03, TEL-SIG-08).
- Build a pipeline for one ping: an SDK batch pipeline, a periodic reader and detectors for one
  record (TEL-RUN-05).
- Write `TRACEPARENT` into the process's own environment before a spawn, or expect an SDK to
  read it (TEL-CORR-01, 03).
- Let an invalid `OTEL_*` value or an SDK init failure change the exit code (TEL-CFG-09).
- Ship the page without the check, or add a field without the version bump (TEL-GOV-01, 03).

## Dates and versions

Read 2026-12-04. The Gate, the rows and the templates are as of that date. Each depth file dates
its own version-specific facts and says when to re-check them. Claims marked UNVERIFIED
(2026-12-04) in a depth file never support a MUST. Not studied: Windows and macOS behaviour,
PowerShell 5.1, profiles, zero-code agents for CLIs.

## Siblings

- `telemetry-correlate`: trace and run identity across processes, steps, jobs and reruns.
- `telemetry-analyze`: which metrics to keep, queries, dashboards and alerts.
- `telemetry-review`: grade an existing change against both rule sets.
- `marketing-measurement` and `docs-instrument`: site, campaign and docs-site analytics.
- Language sets (`rust-quality`, `python-quality`, `typescript-quality`, `go-quality`,
  `csharp-quality`, `shell-quality`): logging and stream discipline; exporting telemetry is this
  set.
