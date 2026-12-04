---
title: Telemetry artifact plan (phase 5, distillation)
program: telemetry
date: 2026-12-04
status: ready for parallel authoring (revised after review, 2026-12-04)
reads:
  - .agents/research/telemetry-{correlation,usage,schema,runtime,languages,analysis,build-tools,use-cases,pipeline}.md
  - .agents/research/telemetry-frame.md, telemetry-topic-map.md
  - .claude/skills/research-lang/references/rule-distillation.md, validation.md
  - exemplar: rules/ux-quality.md, skills/ux-quality-reference/, skills/ux-review, skills/ux-cli, bundles/ux-essentials.toml, publish.toml, taskfile.yml
---

# Telemetry artifact plan

Every path below is relative to the worktree root
`/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry` unless it
is absolute. `R` means `.agents/research`. A source written `correlation 99-117`
means lines 99 to 117 of `R/telemetry-correlation.md` (line numbers measured
2026-12-04; re-find by the heading quoted if a file moved).

Contents: [0 Decisions this plan takes](#0-decisions-this-plan-takes) ·
[A Inventory](#a-artifact-inventory) · [B Rules](#b-the-rule-files) ·
[C Workflow skills](#c-workflow-skills) · [D Coverage](#d-coverage) ·
[E Work packages](#e-work-packages) · [F Validation](#f-validation-plan) ·
[G Conventions every author follows](#g-conventions-every-author-follows) ·
[Review log](#review-log)

## 0 Decisions this plan takes

1. **One `telemetry-quality` rule, no split.** The index length does not grow
   with the row count; it grows with the number of depth files. Measured shape
   of the exemplar: `ux-quality` routes about 200 rows through 11 depth files in
   162 lines. This set routes 286 rows through 26 depth files. Budget: 37
   frontmatter lines (29 globs), 10 scope and terms, 28 Gate, 26 Non-Negotiables
   (21 rows), 38 routing rows, 15 Severity, 18 Siblings = about 192 lines, under
   200. A second rule would need a genuinely different glob; every family binds
   on the same files (instrumentation code, Collector config, CI files), so a
   split would co-load both halves on every match and pay twice.
2. **Glob strategy: name globs plus structural globs, and skills as the carrier
   for the rest.** A source file that imports an OpenTelemetry or analytics SDK
   has no name a glob can rely on. Measured 2026-12-04 on the two adopting
   codebases that emit telemetry: files containing `opentelemetry`, `OTEL_*`,
   `TRACEPARENT`, `otlp` or `DO_NOT_TRACK` were 31 and 18; a path containing
   `telemetry`, `otel`, `otlp`, `tracing`, `observab` or `instrument` matched 22
   and 12 of them (69 percent overall). Every exporter module matched; the misses
   were tests and env-variable tables. Language-extension globs would load 185
   lines on every source edit of 11 languages, beside each language rule set.
   Decision: (a) name globs for telemetry paths, made structural by a **pinned
   layout convention** in the rule ("keep instrumentation, the attribute
   constants module and the gate under a path containing `telemetry`, `otel` or
   `otlp`; this rule loads by that name"), an adopter overrides it once; (b)
   structural globs the tools require (CI files, `.bazelrc`,
   `.mvn/extensions.xml`, Weaver `registry_manifest.yaml`, Next.js
   `instrumentation.ts`, the set's own `TELEMETRY.md`); (c) the four workflow
   skills load the rule's depth on task, and `telemetry-review` repeats the
   21 Non-Negotiables (bounded duplication); (d) the rule-distillation
   fallback for the misses: a one-line, subject-worded pointer in the
   observability depth file of each language set (Rust, Python, TypeScript,
   Go, C#), which the language index already routes to and which loads on
   `main.rs` or `app.py` ("exporting telemetry, reading `OTEL_*` or
   `TRACEPARENT`, or adding opt-out? the `telemetry-quality` set governs it").
   P16 writes the five pointers. **`otel` globs are left-bounded**
   (`**/otel*`, `**/*_otel*`, `**/*-otel*`, `**/Otel*` and their `/**`
   forms), never the substring `*otel*`, which matches `hotel`, `motel` and
   `notelist`. Measured 2026-12-04 over three repositories that carry `otel`
   in paths: the left-bounded forms kept 35 of 35 substring hits (13, 10, 12),
   including `otelcol` and `adr_otel_*`; across every repository under the
   workstation's source tree, 0 paths contain `hotel`, `motel` or `notel`, so
   the false-positive count is argued from the words, not measured on a
   travel codebase (F.3 adds that count). **Cost stated in the rule:** an
   adopter whose instrumentation lives in `main.rs` or `app.py` gets no rule on
   that edit, only the language-set pointer; CI workflow edits load the index
   even in a workflow that emits nothing (accepted: identity, header leaks and
   the closing job bind there, and the set is installed only where telemetry
   exists).
3. **Where shipped files live.** Anything a rule row cites or a check tests lives
   in a reference skill (one owner): emitters, Collector configs and
   `TELEMETRY.md` in `telemetry-quality-reference/templates/`; the dashboard
   generator, rendered dashboards, alert rules, SLO spec, SQL recipes and their
   runner in `telemetry-dashboards-reference/`. Every shipped file of any type
   (`.md`, `.py`, `.sh`, `.ps1`, `.sql`, `.yaml`, `.json`, `.csv`, `.txt`,
   `.hcl`) is scrubbed of fleet names before it ships ([G.1](#g1-files-and-frontmatter));
   `check-artifacts --forbid` reads only `.md`, so the taskfile leak scan of
   [F.2](#f2-taskfile-additions) covers the rest. The CI derivation step and the
   closing job ship in `telemetry-correlate/templates/` because only that skill
   uses them. `telemetry-instrument`, `telemetry-analyze` and `telemetry-review`
   ship only `SKILL.md`.
4. **Facts.** Only the backend table (pipeline 148-238, 79 rows `TEL-F01` to
   `TEL-F79`) becomes `references/facts.md` in the catalog facts format. Every
   other "Dated facts" table becomes the "Dates and Versions" section of the
   depth file that owns those rows (the exemplar's `states.md` shape).
5. **Merges and drops** are listed in [D](#d-coverage): five rows retired, none
   renumbered.
6. **Consistency fixes beyond the orchestrator list, applied so no two shipped
   rows contradict:** `TEL-CFG-04` takes the languages matrix (languages 73:
   swift-otel, .NET, Java and C++ honour `OTEL_SDK_DISABLED`; Go and
   `opentelemetry-swift` ignore it); `TEL-AGENT-01` owns the GenAI tag pin and
   `TEL-MET-09` cites it instead of restating it.

## A Artifact inventory

Budgets are hard ceilings for the author. Any file over 100 lines carries a
`Contents:` line within its first 40 lines.

### A.1 `rules/telemetry-quality.md` (new, 192 lines max)

The index. Designed in full in [B.1](#b1-rulestelemetry-qualitymd). Feeds: every
consolidation's Verdict and AI-agent failure modes (for the Non-Negotiables and
the pinned list).

### A.2 `skills/telemetry-quality-reference/` (new, version 0.1.0)

| File | Purpose | Max lines | Rows | Fed by |
|---|---|---|---|---|
| `SKILL.md` | thin file list, checks table, templates table, `claude.user-invocable: "false"` | 90 | none | this plan |
| `verification.md` | how to run the Gate; the portable dialect; positive controls; the local OTLP sink; `ran:`/`did not run:`; what was not measured (Windows, macOS, PowerShell 5.1); UNVERIFIED marking | 180 | none | languages 102-148 (command conventions), schema 159-170, analysis 56-75, frame era note |
| `use-cases.md` | the use-case decision table (CLI, CI pipeline, build tool, batch job, service, library, desktop app, editor extension, AI agent, test run) and the test-run rows | 140 | TEL-TEST-01, 02 | use-cases 68-86, 147-162 |
| `correlation.md` | env carrier, parent ladder, per-child env copy, key case, wrappers, headers, baggage, boundaries (containers, sudo, ssh), services, usage boundary, continuity test | 300 | TEL-CORR-01..14 | correlation 26-92 (Verdict, decision table "one row per boundary", precedence), 99-117, 139-172 (dated facts, carrier rows), 218-230 |
| `ci-identity.md` | provider table (GitHub, GitLab, Buildkite, CircleCI, Azure, Jenkins), one trace per attempt, derivation formulas, adoption of injected context, `cicd.*` attributes, dispatch links, sampling across processes, single root source | 320 | TEL-CI-01..14 | correlation 79-92 (provider table), 118-138, 139-172 (CI dated facts), 218-230 |
| `consent.md` | legal frame (dated, below MUST where UNVERIFIED), default off, the off ladder, `DO_NOT_TRACK` and `OTEL_SDK_DISABLED` parsing, notice, `log` state, CI and agent tags, children, installers, update checks, the off-source test | 280 | TEL-USE-01..14 | usage 44-111, 112-132, 178-231 (checks for USE), 457-487 (dated facts), 526-540 |
| `privacy.md` | identifiers, id file, salted hash, allow-list constants module, first-hop redaction, never-collected list, detectors, canary harness, crash consent, invocation id, CI, IP, "anonymous" | 280 | TEL-PRIV-01..16 | usage 133-153, 232-280 (checks for PRIV), 457-487, 526-540 |
| `crash-and-governance.md` | path remap, Sentry settings, local crash file, minidumps; telemetry page, controller, schema version, managed switch, deletion | 200 | TEL-CRASH-01..04, TEL-GOV-01..05 | usage 154-177, 280-323 (checks), 324-408 (template text, routed to `templates/TELEMETRY.md`) |
| `runtime.md` | one outer deadline, budgets, dead-endpoint identity, processor choice, single request, hard exit and panic, signals, short-process metrics, count check, queue sizing, retries, dedup key, offline and spool | 320 | TEL-RUN-01..16 | runtime 34-73, 92-199 (checks), 200-216, 258-269 |
| `config.md` | URL construction, protocol and scheme, timeout units, kill switch, exporter `none`, resource attributes, precedence (two exceptions), `OTEL_CONFIG_FILE`, init failure, dated claims; **the cross-language matrix** (version column removed: versions live in the language files) | 260 | TEL-CFG-01..09, 11 | runtime 74-91, 92-199, 200-216; languages 81-100 (matrix), 73-74 (verdicts 16, 17) |
| `vocabulary.md` | pinned semconv tag, `service.name`, `service.instance.id`, reverse-domain prefix, registry names, Weaver gate, CLI root span, error recording, renames, the rename table | 300 | TEL-ATTR-01..09, 20, 21 | schema 38-82, 87-125, 323-352, 413-444 |
| `signals.md` | primary signal per tool, no metric pipeline in short processes, cardinality, spanmetrics and count connectors, units, constant names (with the semconv exception), real timestamps, exemplars | 220 | TEL-SIG-01..09, 20 | schema 126-140, 323-352, 413-444 |
| `time.md` | monotonic durations, converters take source times, one clock for cross-machine intervals, no local time | 110 | TEL-TIME-01..04 | schema 141-158, 323-352 |
| `pipeline.md` | Collector pin and ids, `memory_limiter`, persistent queue, sizing, batching, allow-list placement, canary, bind and auth, tenant routing, self-metrics, derived metrics, file hand-off, githubreceiver, closing job, backend protocol choice, facts citation | 360 | TEL-PIPE-01..12, 14..16, 18..20 | pipeline 29-97 (incl. the derived-metrics experiment), 98-147, 254-264 |
| `build-tools.md` | common converter rules, per-build metric set (`BLD-1..7`, `BLD-3` three-valued), event-to-signal mapping per tool, Bazel, Cargo, Gradle, Maven, CMake/CTest/Ninja, Nix | 450 | TEL-BUILD-01..08, TEL-BZL-01..06, TEL-CARGO-01..03, TEL-GRADLE-01..04, TEL-MVN-01..03, TEL-CMK-01..03, TEL-NIX-01..03 | build-tools 19-228, 251-263 |
| `services-and-libraries.md` | service identity, tail and head sampling, SIGTERM drain, delivery proof, inherited CI keys, Prometheus OTLP push, RED names, zero-code; library API-only, scope triple, granularity, semconv opt-in, README, tests | 260 | TEL-SVC-01..10, TEL-LIB-01..06 | use-cases 39-67, 98-123, 355-376, 395-407 |
| `desktop-and-agents.md` | host telemetry switch, handoff to the spawned CLI, write-only keys, main-process export, no spool, three ids; GenAI pin, span names, content capture, conversation id, agent carrier mapping, MCP `_meta` | 260 | TEL-DESK-01..06, TEL-AGENT-01..07 | use-cases 124-146, 355-376, 395-407 |
| `rust.md` | crate pins and pairing, exit call, retries off, panic hook, carrier snippet, async context, endpoint path, OBS-12 gate pointer | 240 | TEL-RS-01..11 | languages 53-66, 149-216, 599-657 (Rust rows), 723-737 |
| `python.md` | packages, exporter defaults, timeout unit, carrier snippet, fork, logs, stdlib emitter | 200 | TEL-PY-01..09 | languages 217-264, 599-657 |
| `typescript.md` | init order, ESM preload, shutdown, carrier, Deno, exact pins | 180 | TEL-TS-01..08 | languages 265-306, 599-657 |
| `shell.md` | POSIX sh, Bash, PowerShell: the sourced emitters, kill and ignore switches, bounded POST, strict `TRACEPARENT` parse, CSPRNG ids, credentials per step; `otel-cli` as the alternative | 280 | TEL-SH-01..09, TEL-PSH-01..06 | languages 307-372, 599-657; scratch `lang-shell-powershell/` |
| `go-and-dotnet.md` | Go module set, `run() error`, `envcar`, `otelslog`, library imports; .NET packages, `AddSource`/`AddMeter`, disposal, carrier | 240 | TEL-GO-01..05, TEL-CS-01..06 | languages 373-445, 599-657 |
| `jvm.md` | Java SDK versus agent, shutdown, carrier (incubator), layered precedence, trace id under `none`; Kotlin context elements | 220 | TEL-JAVA-01..07, TEL-KT-01..03 | languages 446-504, 599-657 |
| `swift-and-cpp.md` | swift-otel bootstrap and shutdown, env-wins, `false` re-enables; C++ ABI, linkage, RAII flush, header-only carrier | 280 | TEL-SW-01..06, TEL-CPP-01..09 | languages 505-598, 599-657 |
| `metrics.md` | metric-set row before an instrument, one histogram per family, temporality (the `delta_to_cumulative` clause is MUST), bucket sets `B_fast`/`B_long`/`B_queue`, thresholds on boundaries, batch last success, CI measures and denominators, GenAI metric names, opted-in cohort | 220 | TEL-MET-01..10 | analysis 21-55, 76-90, 158-183, 533-546 |
| `metric-sets.md` | the nine per-use-case metric tables with `Source` and `New/derived` columns, C2 names, `BLD-3` hit/miss/uncacheable (72 series); an index table `Use case \| Metric table \| Dashboard` naming the shipped dashboard (`cli-usage`, `ci-pipeline`, `build`, `batch`, `service-red`, `agent`) or "none shipped" with the reason (library: the host application owns the view; desktop app: same as CLI usage plus host switch, reuse `cli-usage`; test run: read through the CI pipeline and recipe Q05) | 220 | none (tables cite TEL-MET, TEL-SIG) | analysis 184-334, 41-55 (C1 to C4, C8) |
| `references/facts.md` | backend and CI-surface facts, catalog facts format, `refresh_days` kept as in the table (30, 90 or 180: 38, 23 and 18 rows), vendor docs reclassified `vendor` | 120 | facts TEL-F01..F79 | pipeline 148-238 |

`templates/` (in `telemetry-quality-reference`):

| File | Purpose | Max lines | Fed by |
|---|---|---|---|
| `templates/otel-span.sh` | sourced POSIX-sh span emitter (`otel_begin`, `otel_end`, `otel_emit`) | 260 | `R/telemetry-languages/scratch/lang-shell-powershell/otel-span.sh` (228 lines), fixes in [E P06](#p06-tqr-shell) |
| `templates/otel-span.ps1` | PowerShell 5.1-syntax emitter (`Send-OtelSpan`) | 150 | same dir, `otel-span.ps1` (121 lines) |
| `templates/TELEMETRY.md` | the per-tool telemetry page (TEL-GOV-01), placeholders as `TOOL`, `TOOL_TELEMETRY` | 100 | usage 324-408 |
| `templates/collector/gateway.yaml` | pinned contrib Collector: loopback or auth+TLS receivers, `memory_limiter` first, allow-list transform and redaction before export, persistent `sending_queue` with `sizer`/`queue_size`, self-metrics on loopback | 120 | pipeline 98-147, `R/telemetry-pipeline/scratch/collector-and-backends/exp/gw-persist.yaml`, redaction from `exp/redact-a.yaml` and `exp/redact-b.yaml` |
| `templates/collector/derive-metrics.yaml` | `span_metrics` and `count` with bounded dimensions, `aggregation_cardinality_limit`, unit `s`, per-process identity deleted in the metrics pipeline, `delta_to_cumulative` before Prometheus | 80 | pipeline 67-97, schema TEL-SIG-05/06 |
| `templates/collector/file-handoff.yaml` | OTLP JSON lines file exporter after redaction, `rotation.max_megabytes: 64`, no `append`, no compression | 50 | pipeline TEL-PIPE-14, analysis TEL-QRY-04 |

`checks/` (in `telemetry-quality-reference`). Python: 3.11 stdlib, `python3 -I`,
`--help`, exit 0 clean / 1 findings / 2 usage, `--self-test` over
`checks/fixtures/<script stem>/`, `# noqa: S603` on each subprocess call,
ruff-clean. Each script that needs an OTLP receiver carries its own inline sink
(see [G.4](#g4-the-local-otlp-sink)); `python3 -I` drops the script directory
from `sys.path`, so a shared helper module cannot be imported.

| Script | Scans or runs | Enforces | Fixtures (self-test) | Owner |
|---|---|---|---|---|
| `telemetry-lint.sh` | POSIX sh; the schema lint lifted, `v_obs_*` functions removed; `--self-test` runs every GATES check over `fixtures/lint/bad` (must print) and `fixtures/lint/good` (must print nothing) | TEL-ATTR-01..06, 08, 09, 20, 21; TEL-SIG-02, 03, 05, 06, 07, 08; TEL-TIME-01, 04 (locators: TEL-SIG-01, TEL-TIME-02) | `fixtures/lint/{bad,good}/` | P04 |
| `file_gate.awk` | "file has A and lacks B" over a git-fed list (`HAS`, `LACKS` from the environment) | used by blocks in any depth file | none (copied unchanged from `skills/code-docs-reference/checks/file_gate.awk`) | P04 |
| `use-cases-lint.sh` | bash; the use-cases lint lifted; `v_selftest` kept | TEL-SVC, TEL-LIB, TEL-DESK, TEL-AGENT, TEL-TEST check functions | `fixtures/use-cases/` | P10 |
| `exit_budget.py` | runs a command twice: telemetry off, then armed at a black-hole listener (accepts, never answers) and at a refused port; compares exit code, stdout bytes, stderr growth, median wall time over `--runs` | TEL-RUN-01, 02, 03; language rows TEL-RS-03, TEL-GO-02, TEL-PY-02, TEL-TS-02 | `fixtures/exit_budget/{bounded_tool.py,hanging_tool.py,stdout_leak_tool.py}` | P03 |
| `count_check.py` | counts distinct spans `(trace_id, span_id)` and log records (dedup key) in OTLP JSON lines files (`.jsonl`, `.jsonl.gz`) or a directory; compares with `--expected`; reports duplicates. Written on `json`, `gzip` and a `set`; no `duckdb` import (the research `count.py` used it) | TEL-RUN-09, TEL-QRY-05 (duplicate view) | `fixtures/count_check/{complete,short,dupes}/` | P03 |
| `optout_matrix.py` | table-driven: fresh `HOME` per row; unarmed run; each off source (`DO_NOT_TRACK` 1/true/yes/on/garbage, `OTEL_SDK_DISABLED` true/TRUE, `OTEL_<SIGNAL>_EXPORTER=none`, the tool variable off/garbage/empty, endpoint-only arming, CI tag rows) beside an armed config; asserts zero connections and no id file; positive control must connect | TEL-USE-01, 03, 04, 05, 06, 07, 10, 14; TEL-PRIV-03 | `fixtures/optout_matrix/{good_gate.py,endpoint_arms.py,dnt_literal.py}` | P02 |
| `canary_payload.py` | plants canaries in argv, an env secret, `*_PROXY`, cwd name, URL userinfo and query, then collects every byte the sink receives (gzip decoded; protobuf searched raw) or, with `--files`, every byte of exported files; any canary present is a finding | TEL-PRIV-07, 09, 11; TEL-PIPE-08 (`--files`); TEL-BUILD-04 (`--files`) | `fixtures/canary_payload/{clean_tool.py,leaky_tool.py,leaky.jsonl}` | P02 |
| `carrier_continuity.py` | puts a `stubchild` on `PATH` that writes its environment to a file; runs the tool with known `TRACEPARENT`, `BAGGAGE`, `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_HEADERS`; asserts the TEL-CORR-12 contract (same trace id, own parent span id when the tool emits a span, baggage kept, headers absent), then reruns under the ignore switch | TEL-CORR-03, 05, 06, 09, 12 | `fixtures/carrier_continuity/{good_wrapper.py,scrubbing_wrapper.py,header_leak_wrapper.py}` | P01 |
| `emitter_check.py` | sources `../templates/otel-span.sh` under `sh` (and `bash`) against the inline sink: no-op without endpoint, kill switch (`OTEL_SDK_DISABLED=TRUE`, `OTEL_TRACES_EXPORTER=none`), ignore switch, inherited parent, malformed parent, black-hole bound, survives `set -eu`, restores the caller's `TRACEPARENT`; static: no header value in `curl` argv, no internal name with the `OTEL_` prefix outside the spec allow-list. Runs the `.ps1` rows when `pwsh` is on `PATH`, else prints `did not run: pwsh absent` and exits 0 | TEL-SH-01..07, TEL-PSH-01..04 | the shipped templates plus `fixtures/emitter_check/bad-otel-span.sh` (case-sensitive kill switch, header in argv) | P06 |

### A.3 `rules/telemetry-dashboards.md` (new, 130 lines max)

Designed in [B.2](#b2-rulestelemetry-dashboardsmd). Feeds: analysis 29-40,
107-157, 416-487, 533-546.

### A.4 `skills/telemetry-dashboards-reference/` (new, version 0.1.0)

| Path | Purpose | Max lines | Rows | Fed by (`$S` = `R/telemetry-analysis/scratch`) | Owner |
|---|---|---|---|---|---|
| `SKILL.md` | file list, checks table, tool pins, `claude.user-invocable: "false"` | 90 | none | this plan | P13 |
| `dashboards.md` | delivery route decision, the six dashboards (renamed per C2, C3; one line per use case with no dashboard and its reason, matching `metric-sets.md`), generator use, `$__rate_interval` note (old DASH-05), verify-before-merge | 260 | TEL-DASH-01..04, 06, 07 | analysis 107-131, 416-446, 476-487; `$S/dashboards-and-alerts/panel-tables.md` (regenerated) | P13 |
| `alerts.md` | burn-rate rules, volume guards, staleness, severities and annotations, promtool and pint, tests, Sloth | 240 | TEL-DASH-08..14 | analysis 107-131, 447-475 | P13 |
| `queries.md` | storage ladder, reading Collector JSON, `$.` paths, `otlp` extension limits, dedup, reruns by run id, percentile provenance, short-process PromQL, `target_info`, LogQL, golden outputs; engine capability table; PromQL/LogQL/TraceQL recipes with anti-patterns marked; the no-backend report as one `duckdb -html` command over the recipes (replaces the research `static_report.py`, which imported the `duckdb` Python module and is not shipped) | 300 | TEL-QRY-01..11 | analysis 91-106, 335-415; `$S/query-recipes/lgtm/*.txt` | P11 |
| `generator/dashboard_specs.py`, `generator/dashboard_emit.py` | data spec (the file an adopter edits) and one renderer (Classic JSON by default, `--perses` for the Perses form, merged from `emit_perses.py`); `--namespace` parameter (default `example`); `--check` diffs the committed renders. `dashboard_emit.py` puts its own directory first on `sys.path` (one commented line), so `import dashboard_specs` works under both `python3` and `python3 -I`. Names carry `dashboard` so the rule's `**/*dashboard*.py` glob loads on a spec edit | 160 / 130 | TEL-DASH-01 | `$S/dashboards-and-alerts/{specs,emit,emit_perses}.py` | P13 |
| `dashboards/{cli-usage,ci-pipeline,build,service-red,agent,batch}.json` | Classic JSON rendered by `dashboard_emit.py`, never hand-edited. `batch` is new: last-success age `time() - max by (job) (last_over_time(<ns>_job_last_success_timestamp_seconds[7d]))`, run duration, items processed and failed (the panel for the staleness alert in `alerts.md`) | generated | TEL-DASH-01..04, 10 | render | P13 |
| `alerting/recording.rules.yml`, `alerting/alerts.rules.yml`, `alerting/tests.yml` | recording and alert rules, `promtool test rules` cases | 40 / 80 / 60 | TEL-DASH-08..13 | `$S/dashboards-and-alerts/rules/` | P13 |
| `slo/example-api.sloth.yml` | two SLOs; rules generated in CI, never committed | 40 | TEL-DASH-14 | `$S/dashboards-and-alerts/rules/slo-registry-api.sloth.yml` | P13 |
| `queries/views-json.sql`, `queries/views-ext.sql`, `queries/q01..q12-*.sql`, `queries/ci-github-api.sql`, `queries/fetch_jobs.py` | DuckDB views and the twelve recipes; GitHub jobs API recipe | per file 60 | TEL-QRY-02..07, 11; TEL-MET-07, 08 | `$S/query-recipes/sql/`, `$S/metric-sets/{metrics.sql,fetch_jobs.py}` | P11 |
| `queries/expected/*.txt` | golden outputs regenerated by `run_recipes.py --update` with the pinned `duckdb` **binary**, `json` views only, CSV mode with header (`duckdb -csv -init /dev/null`), first line `-- duckdb <version>`; recipes round floats in SQL so the output is stable. The research goldens in `$S/query-recipes/out/` came from the Python API (`r.show()`, header `variant=ext\|json`) and carry fleet names: never copied | generated | TEL-QRY-11 | regenerated | P11 |
| `queries/fixture/gen.py`, `queries/fixture/collector.yaml`, `queries/fixture/manifest.csv` | seed-42 fixture generator; never commit generated `data/*.jsonl` | 320 / 30 / 35 | TEL-QRY-04, 11 | `$S/query-recipes/{gen.py,collector.yaml,manifest.csv}` | P11 |
| `checks/dashboard_lint.py` | stdlib; arguments are files or directories (a directory is walked for `*.json`); units, descriptions, `$ds`, quantile shape, `$__rate_interval` row; `--self-test` over `checks/fixtures/dashboards/`; findings named TEL-DASH-02, 03, 04 (research names `TEL-DASH-1..4, 7` renumbered: unit and description to 03, datasource to 02, quantile to 04) | 200 | TEL-DASH-02, 03, 04 | `$S/dashboards-and-alerts/dashboard_lint.py` | P13 |
| `checks/burn_lint.py` | stdlib (minimal YAML subset parser, no PyYAML); arguments are files or directories (walked for `*.rules.yml`, `*.rules.yaml`); burn windows joined by `and`, no `for:`, volume guard, severity, `summary` **and** `runbook_question`; findings renumbered from the research `TEL-ALERT-1..4`: 1 and 2 to TEL-DASH-08, 4 to TEL-DASH-09, 3 to TEL-DASH-11 | 220 | TEL-DASH-08, 09, 11 | `$S/dashboards-and-alerts/burn_lint.py` | P13 |
| `checks/verify_dashboards.py` | imports every dashboard into a live Grafana, runs every panel and variable query; `--self-test` against an in-process stub HTTP server | 220 | TEL-DASH-06 | `$S/dashboards-and-alerts/{verify.py,import_dash.py}` | P13 |
| `checks/run_recipes.py` | runs every recipe through `subprocess` with a given `duckdb` binary (`--duckdb PATH`, default `duckdb` on `PATH`; absent prints `did not run: duckdb absent`, exit 0) on the regenerated fixture and diffs each output below its header against `expected/`; `--update` rewrites goldens; `--self-test` tests the diff and header logic only. No `duckdb` Python import (the research `runq.py` used it) | 160 | TEL-QRY-11 | `$S/query-recipes/{runq.py,run-duck.sh}` | P11 |
| `checks/pint.hcl`, `checks/pint-online.hcl` | pint policy (the working `"1s"` form, not `"0s"`) | 30 / 35 | TEL-DASH-08, 11, 12 | `$S/dashboards-and-alerts/rules/pint-*.hcl` | P13 |
| `checks/fixtures/dashboards/`, `checks/fixtures/alerts/`, `checks/fixtures/gen_otlp.py` | negative dashboards and rules; OTLP generator for live verification | n/a | as above | `$S/dashboards-and-alerts/fixtures/`, `rules/neg*.rules.yml`, `gen_otlp.py` | P13 |
| `checks/fixtures/recipes/` | tiny expected/actual pairs for `run_recipes.py --self-test` | n/a | TEL-QRY-11 | new | P11 |

### A.5 Workflow skills (new, version 0.1.0 each)

| Path | Purpose | Max lines | Ships | Owner |
|---|---|---|---|---|
| `skills/telemetry-instrument/SKILL.md` | add or extend telemetry in a tool | 260 | nothing else | P15 |
| `skills/telemetry-correlate/SKILL.md` | carry identity across processes, steps, jobs, reruns, hops | 260 | `templates/ci-trace-context.sh` (120), `templates/gitlab-trace-context.sh` (60), `templates/otel-close-run.yml` (80), `checks/derive_ids.py` (200), `checks/fixtures/derive_ids/vectors.json` (SKILL.md links each) | P14 |
| `skills/telemetry-analyze/SKILL.md` | metrics, queries, dashboards, alerts | 220 | nothing else | P15 |
| `skills/telemetry-review/SKILL.md` | review against both rules | 400 | nothing else | P15 |

### A.6 Catalog wiring (all owned by P16)

| Path | Change |
|---|---|
| `bundles/telemetry-essentials.toml` | new bundle, [B.3](#b3-bundle) |
| `publish.toml` | nine new entries, [B.4](#b4-publishtoml-entries); four version bumps, [A.7](#a7-edits-to-existing-catalog-artifacts) |
| `taskfile.yml` | new `artifacts` steps (incl. the leak scan and the run-id scan) and a non-CI `telemetry:tools` task, [F.2](#f2-taskfile-additions) |
| `.github/workflows/python.yml` | add `rules/telemetry-*.md`, `skills/telemetry-*/**`, `bundles/telemetry-*.toml` and `docs/telemetry-*.md` to both `paths:` lists, and one comment line saying why (a telemetry-only edit must run the emit `--check`, the lints' self-tests, the golden diff, the leak scan and check-artifacts) |
| `ruff.toml` | add `skills/telemetry-quality-reference/checks/fixtures`, `skills/telemetry-dashboards-reference/checks/fixtures` and `skills/telemetry-correlate/checks/fixtures` to `exclude` (planted violations) |
| `assets/glyphs/telemetry.svg` | new glyph: a single trace line with three span bars, plain paths, `viewBox` set, no text |
| `assets/lore-telemetry.svg` | generated: `python3 scripts/make-mark.py telemetry assets/glyphs/telemetry.svg` (pick `--disc`/`--ink` that pass the mark's own contrast; inspect the output) |
| `docs/telemetry-quality.md` | 80 lines: what loads where, the glob strategy and its cost, the pinned layout convention, Gate summary, install line `grim add ghcr.io/ocx-sh/lore/telemetry-quality` |
| `docs/telemetry-quality-reference.md` | 12 lines, the `ux-quality-reference.md` shape |
| `docs/telemetry-dashboards.md` | 60 lines |
| `docs/telemetry-dashboards-reference.md` | 15 lines; names the shipped generator, recipes and checks |
| `docs/telemetry-instrument.md`, `docs/telemetry-correlate.md`, `docs/telemetry-analyze.md`, `docs/telemetry-review.md` | 45 to 60 lines each, the `ux-review.md` shape |
| `docs/telemetry-essentials.md` | 70 lines, the `ux-essentials.md` shape: members table, "why two rules and four skills", relation to the language sets, `marketing-measurement` and `docs-instrument` |
| `README.md` | no change: it carries no artifact table (checked 2026-12-04) |
| `index/github.com/ocx-sh/*/metadata.json` | not authored by hand: `grim publish --announce` writes them |

### A.7 Edits to existing catalog artifacts

Every edit removes fleet names from the new text (no tool names, no `sh.ocx.`,
no ADR file names, no product versions of the adopting tools).

| Artifact (file:line, confirmed 2026-12-04) | Edit | Source of wording | Version bump |
|---|---|---|---|
| `skills/rust-quality-reference/docs-and-tracing.md:133` OBS-12 | Replace with one row merging the runtime text (shapes a and b, banned list, pin, exit identity) and the schema text's signal half (`TEL-SIG-01`, `TEL-SIG-02`, governs crates not names). Drop "with the ADR linked" in favour of "a one-line reason beside the dependency". Replace `checks/exit_budget.py (pending)` with "the `exit_budget.py` check of the `telemetry-quality` set". Verification: inline portable greps (pin, features, simple processor) as a fenced block `# OBS-12` | runtime 242-256; schema 387-392 | `rust-quality-reference` 0.3.0 to **0.4.0** (rule semantics change: ban becomes gate) |
| same file `:134` OBS-13 | Replace with the schema wording (crash consent switch, `TEL-PRIV-12`, no message or payload) | schema 394-398 | (same bump) |
| same file `:167` OBS-17 | Amend: one root span per invocation named after the executable; the subcommand is the `<reverse-domain>.command.name` attribute; its parent follows `TEL-CORR-02`; delete the two example span names | schema 412 | (same bump) |
| same file `:172` OBS-22 | Replace with the schema wording; replace `v_obs_22` with its inline grep in a fenced block | schema 400-404 | (same bump) |
| same file `:173` OBS-23 | Replace with the schema wording; replace `v_attr_03` with an inline grep; keep `run_id` only as the bug-report field name and call the value "invocation id" in prose | schema 406-410 | (same bump) |
| same file `:20` and `:217` | Reword the two lines that restate the old ban ("no OpenTelemetry", failure mode 11 "Reaching for OpenTelemetry") to the gate | follows OBS-12 | (same bump) |
| `skills/csharp-quality-reference/observability.md:147` CS-OBS-29 (and its grep at `:88`, failure mode `:170`) | Replace the row with the final row; keep the file's existing `rg` dialect for its `greps` line; strip the adopting tool's name and version | languages 691-722 | `csharp-quality-reference` 0.2.0 to **0.3.0** |
| `skills/go-quality-reference/observability.md:51-52` | "Metric naming, OpenTelemetry and `tracebacklabels` have no rule yet" becomes "OpenTelemetry integration and metric naming are the `TEL-GO` and `TEL-SIG` rows of the `telemetry-quality` set (`telemetry-quality-reference/go-and-dotnet.md`); `tracebacklabels` has no rule yet" | languages 687, 750 | `go-quality-reference` 0.2.0 to **0.2.1** |
| `skills/marketing-measurement/SKILL.md:90`, `references/collection.md:124`, `references/reporting.md:58` | "`ux-cli`: CLI telemetry consent flows" becomes "`telemetry-quality` (TEL-USE rows) and the `telemetry-instrument` skill: consent and opt-out for CLI and tool telemetry" | topic map 438 | `marketing-measurement` 0.1.0 to **0.1.1** |
| `skills/python-quality-reference/observability.md` (after the opening paragraph, before `Contents:`), `skills/typescript-quality-reference/observability.md` (same place) | one subject-worded pointer line (decision 2d): "Exporting telemetry, reading `OTEL_*` or `TRACEPARENT`, or adding a telemetry opt-out? The `telemetry-quality` set governs it; install it beside this one." No TEL rule ID in the line | decision 2 | `python-quality-reference` 0.2.0 to **0.2.1**; `typescript-quality-reference` 0.2.0 to **0.2.1** |
| the Rust, Go and C# rows above | the same pointer line, placed in `docs-and-tracing.md` before its `Contents:` line and in the Go and C# `observability.md` beside the edited text | decision 2 | (the bumps above) |

Out of scope, recorded for the owner: the four-way `CI` detection
inconsistency (CLI-08, CLI-09, SW-CLI-30, SW-CLI-31, UX-CLI-21, CS-PKG-03).

## B The rule files

### B.1 `rules/telemetry-quality.md`

Frontmatter (exact):

```yaml
---
paths:
  - "**/*telemetry*"
  - "**/*telemetry*/**"
  - "**/otel*"
  - "**/otel*/**"
  - "**/*_otel*"
  - "**/*_otel*/**"
  - "**/*-otel*"
  - "**/*-otel*/**"
  - "**/Otel*"
  - "**/Otel*/**"
  - "**/*otlp*"
  - "**/*otlp*/**"
  - "**/TELEMETRY.md"
  - "**/instrumentation.ts"
  - "**/instrumentation.js"
  - "**/registry_manifest.yaml"
  - "**/*collector*.yaml"
  - "**/*collector*.yml"
  - "**/.github/workflows/*.yml"
  - "**/.github/workflows/*.yaml"
  - "**/action.yml"
  - "**/action.yaml"
  - "**/.gitlab-ci.yml"
  - "**/.buildkite/**"
  - "**/Jenkinsfile"
  - "**/azure-pipelines.yml"
  - "**/.circleci/config.yml"
  - "**/.bazelrc"
  - "**/.mvn/extensions.xml"
summary: The telemetry quality index for instrumentation, usage telemetry, trace context across processes and CI runs, Collector configs and build-tool traces — the gate, the non-negotiables, and where the consent, privacy, runtime, configuration, vocabulary, pipeline, use-case and per-language depth lives
keywords: telemetry,opentelemetry,otel,otlp,tracing,metrics,logs,traceparent,trace-context,baggage,ci,github-actions,gitlab,opt-out,do-not-track,consent,privacy,crash-reporting,collector,semantic-conventions,cardinality,exit-flush,sampling,bazel,gradle,maven,cmake,nix,cargo,usage-analytics
license: Apache-2.0
repository: https://github.com/ocx-sh/grimoire-lore
metadata:
  grim.requires.skills.telemetry-quality-reference: "./telemetry-quality-reference:0"
---
```

Glob justification, one clause each (goes into the rule's scope paragraph in
short form and into `docs/telemetry-quality.md` in full):

| Globs | Why it cannot miss, or what it costs |
|---|---|
| `*telemetry*`, `*otlp*`, and `otel` left-bounded (`otel*`, `*_otel*`, `*-otel*`, `Otel*`; file and directory forms) | not structural; made structural by the pinned layout convention; matched 34 of 49 concept files and every exporter module in two measured codebases; misses tests and env-variable tables (those reach the set through the language-set pointer, decision 2d). `otel` is never a bare substring: `*otel*` loads 190 lines on `hotel.tsx` or `motel/`; the left-bounded forms kept 35 of 35 measured `otel` paths |
| `TELEMETRY.md` | the page `TEL-GOV-01` requires, named by this set |
| `instrumentation.ts`, `instrumentation.js` | the Next.js and Node instrumentation hook, required by name |
| `registry_manifest.yaml` | Weaver requires the name (`TEL-ATTR-01`, `-06`) |
| `*collector*.yaml`/`.yml` | convention, not structural; a Collector config named `config.yaml` is missed (the pipeline rows are also reached through `pipeline.md` routing and `telemetry-review`) |
| CI files (GitHub workflows and actions, GitLab, Buildkite, Jenkins, Azure, CircleCI) | required by the CI systems; `TEL-CI`, `TEL-CORR-06`, `TEL-PIPE-18`, `TEL-BUILD-01` bind there. Cost: co-loads with `shell-quality` on every workflow edit |
| `.bazelrc`, `.mvn/extensions.xml` | required by Bazel and Maven; `TEL-BUILD-01`, `TEL-BZL-01`, `TEL-MVN-01`, `-02` |

Body outline with line budgets (total 192, frontmatter included):

1. **Title and scope (12 lines).** Traps, not a tutorial. Scope: instrumentation
   code of every language the catalog covers, usage telemetry (consent, payload,
   crash reports), trace and run identity across processes and CI, Collector
   configs, build-tool traces. Logging and stream discipline stay with the
   language sets; dashboards, alerts and queries are `telemetry-dashboards`.
   The pinned layout convention and its cost (two sentences). **Terms** (4
   lines, used identically in every file): *run id* = the CI run
   (`cicd.pipeline.run.id`); *attempt* = the CI run attempt; *invocation id* =
   one per process, `service.instance.id`; *installation id* = the optional
   stable random id of `TEL-PRIV-02`.
2. **Contents line.**
3. **The Gate (28 lines).** `CHECKS=.claude/skills/telemetry-quality-reference/checks`.
   `BIN`/`CMD` is the tool under test and a representative command,
   `TOOL_VAR` the tool's own telemetry variable, `SPAWN_CMD` a command that
   spawns a child, `N` and `EXPORT_DIR` the expected count and export directory
   of a bulk exporter. Block:

   ```sh
   sh "$CHECKS"/telemetry-lint.sh                                                  # 1 names, signals, cardinality, units, clocks (TEL-ATTR, TEL-SIG, TEL-TIME)
   python3 -I "$CHECKS"/exit_budget.py --budget-ms 500 -- "$BIN" "$CMD"            # 2 dead endpoint: same exit code and stdout, bounded wall time (TEL-RUN-01 to 03)
   python3 -I "$CHECKS"/optout_matrix.py --tool-var "$TOOL_VAR" -- "$BIN" "$CMD"   # 3 every off source opens no connection and writes no id (TEL-USE, TEL-PRIV-03)
   python3 -I "$CHECKS"/canary_payload.py -- "$BIN" "$CMD"                         # 4 planted secrets absent from every exported byte (TEL-PRIV-07, 09, 11)
   python3 -I "$CHECKS"/carrier_continuity.py -- "$BIN" "$SPAWN_CMD"               # 5 a tool that spawns children: context in, credentials out (TEL-CORR-12)
   python3 -I "$CHECKS"/count_check.py --expected "$N" "$EXPORT_DIR"               # 6 a bulk exporter: landed equals expected (TEL-RUN-09)
   ```

   Then: steps 2 to 6 apply by use case (the use-case table says which); the
   language file's blocks run for each language touched; a Collector config
   runs `pipeline.md`'s blocks. Every step is listed under `ran:` or
   `did not run:` with the reason. A green gate proves the six contracts above
   on the commands run, nothing about fields nobody planted a canary in.
   Windows and macOS behaviour was not measured (host Linux, 2026-12-04).
4. **Non-Negotiables (26 lines).** Table `| # | Rule | ID |` (the leading cell
   is a number, so the IDs stay citations). The 21 rows, in this order, each one
   or two sentences, imperative, citing only MUST rows. Selection test: every
   row cites at least one ID that a consolidation's AI-agent failure-mode list
   names; common OpenTelemetry advice (pin a semconv tag, set `service.name`,
   seconds, constant names, pin the Collector, `memory_limiter` first) stays in
   the depth files:

   | # | Rule (gist the author writes in full) | IDs |
   |---|---|---|
   | 1 | Usage telemetry is off until a user, operator or committed config arms it; an `OTEL_*` endpoint, header or protocol never arms it; an installer or postinstall hook sends nothing and writes no id. | TEL-USE-01, TEL-USE-07, TEL-USE-12 |
   | 2 | One off ladder in the tool's own gate, any off beats any on: never-send commands, `DO_NOT_TRACK` (1, true, yes, on), `OTEL_SDK_DISABLED` (case-insensitive true), `OTEL_<SIGNAL>_EXPORTER=none`, the tool variable; an unrecognised tool value is off with one warning. CI and agent detection are tags, never consent. | TEL-USE-03, -04, -05, -06, -10, TEL-CFG-05 |
   | 3 | Export only keys from one checked-in constants module with literal keys and bounded values; never argv, flag or env values, paths, user or host names, error text or URLs with userinfo; never call a payload with an id "anonymous". | TEL-PRIV-07, -09, -16 |
   | 4 | The only stable id is a CSPRNG UUID v4, created only on an armed run that has a destination, no-clobber, read defensively; a hash is `H(salt, value)` with a never-sent per-installation salt. | TEL-PRIV-02, -03, -04, -06 |
   | 5 | Remote crash reporting is off with zero network calls until its own switch is on; a crash record carries no message, payload, arguments or environment; a Sentry-class SDK runs with every collection category off. | TEL-PRIV-12, TEL-CRASH-02, TEL-ATTR-08 |
   | 6 | Run every telemetry exit path under one absolute deadline enforced outside the SDK; with the endpoint dead, exit code and stdout are byte-identical to a telemetry-off run; an SDK init failure warns and never aborts. | TEL-RUN-01, TEL-RUN-03, TEL-CFG-09 |
   | 7 | Never pair a simple processor with a network exporter in a CLI, CI step, test run or batch job; flush explicitly before every hard exit; a panic hook never opens a connection. | TEL-RUN-04, TEL-RUN-06, TEL-RS-05 |
   | 8 | An interactive tool sends one attempt with SDK retries off; nothing retries a 4xx or a partial success; a spool or mirror never stores headers, tokens or URLs with userinfo. | TEL-RUN-11, TEL-RUN-14 |
   | 9 | Pair every bulk export with an expected count from the source of truth; size SDK queues from that count, never the 2048 default. | TEL-RUN-09, TEL-RUN-10 |
   | 10 | A hand-built exporter builds the URL like the spec (generic endpoint gets `/v1/<signal>`, per-signal is used as-is); shipped config states protocol and scheme; `OTEL_*` timeouts are milliseconds in your parser and never exported across languages; never rely on `OTEL_SDK_DISABLED` to silence a child. | TEL-CFG-01..04 |
   | 11 | No SDK reads `TRACEPARENT` by itself (probed in eleven runtimes): extract it once at startup through the propagator, and pass context to a child only in a per-child copy of the environment, never by writing the process's own environment. Keys are upper case. | TEL-CORR-01, -03, -04 |
   | 12 | A wrapper inherits context by default and never scrubs `TRACEPARENT`, `TRACESTATE`, `BAGGAGE` or `OTEL_RESOURCE_ATTRIBUTES`; it never forwards OTLP exporter headers to a child, `$GITHUB_ENV`, a dotenv, `docker run -e` or meta-data; baggage keys come from an allow-list. | TEL-CORR-05, -06, -07 |
   | 13 | Usage telemetry never reads trace context and never carries a trace or span id; context never crosses containers, `sudo` or ssh unless passed by name. | TEL-CORR-11, TEL-CORR-10 |
   | 14 | In CI one trace is one run attempt; on GitHub derive ids with the receiver formula and re-derive in every job, never carry them through job outputs; adopt a CI-injected context unchanged; derive an id only as a hash prefix. | TEL-CI-01..05 |
   | 15 | Every CI process carries the run id, task name and task run id, and the attempt under your reverse-domain prefix; run id, attempt, commit and trace id never become metric dimensions or metric resource attributes. | TEL-CI-06, TEL-CI-09 |
   | 16 | Mint a random UUID v4 `service.instance.id` per process (the invocation id), never derived from the installation id, host or pid; prefix project names with a reverse domain you control; never hard-rename, delete or retype a shipped name: rename in the four steps. | TEL-ATTR-03, -04, -09 |
   | 17 | Declare one primary signal per tool (without an SDK trace pipeline, one event record per invocation); never put an identifier or free value on any metric dimension, including View attributes and `spanmetrics` or `count` dimensions. | TEL-SIG-01, -03 |
   | 18 | Resolve the parent with the five-step ladder (ignore switch, valid inherited `TRACEPARENT`, valid provider-named context such as `CI_TRACEPARENT`, CI derivation, random root); a derived id never overrides a valid carrier. | TEL-CORR-02 |
   | 19 | Give every exporter that leaves the host a persistent `sending_queue` on a durable volume; ship a canary test, naming the config it loads, with every config that exports to a shared backend; metrics derived from short-lived producers drop per-process and per-person identity; the githubreceiver gets the run-id string transform. | TEL-PIPE-04, -08, -12, -16 |
   | 20 | Never put a per-run value into a build cache-key input; a converter resolves its parent from the build's recorded carrier before its own `TRACEPARENT`, reads build events through a per-field allow-list, takes every timestamp from the source record, and classifies cache truth from the executor record as `hit`, `miss` or `uncacheable`. | TEL-BUILD-01, -02, -04, -05, -06, TEL-TIME-02 |
   | 21 | GenAI prompt and completion content capture stays off unless explicitly enabled. | TEL-AGENT-03 |

   TEL-LIB-01, TEL-DESK-01 and TEL-NIX-01 leave the table: the routing rows for
   `services-and-libraries.md`, `desktop-and-agents.md` and `build-tools.md`
   name them ("a library depends on the API only", "an editor extension obeys
   the host switch", "never instrument inside a Nix derivation"). TEL-SVC-05
   (a failure-mode ID) is SHOULD, so it stays in its depth file.

5. **Where the Depth Is (38 lines).** Same preamble as the exemplar (one level
   deep; load the skill or read `.claude/skills/telemetry-quality-reference/<file>`,
   `~/.claude/skills/` when installed globally). Routing rows, worded by task,
   each ending with its ID range:

   | Doing… | Read |
   |---|---|
   | Starting telemetry in a tool, or deciding what a CLI, CI step, build, batch job, service, library, desktop app, editor extension, AI agent or test run emits (use-case table; TEL-TEST) | `use-cases.md` |
   | Writing the arming gate, opt-out handling, `DO_NOT_TRACK`, a first-run notice, a payload preview, CI or agent caller tags, an installer, an update check, the off-source test (TEL-USE) | `consent.md` |
   | Choosing an identifier, hashing a value, writing the exported field list, the never-collected list, resource detectors, a canary test, IP handling (TEL-PRIV) | `privacy.md` |
   | Adding a crash reporter or Sentry, writing `TELEMETRY.md`, a schema version, a managed off switch, deletion by id (TEL-CRASH, TEL-GOV) | `crash-and-governance.md` |
   | Ending a process that exports: exit deadline, flush, processor choice, signals, hard exit, panic hooks, retries, queue size, spool, count check (TEL-RUN) | `runtime.md` |
   | Reading or writing an `OTEL_*` variable: endpoint URL, protocol, timeout unit, the kill switch, exporter `none`, resource attributes, precedence, `OTEL_CONFIG_FILE`; the per-language behaviour matrix (TEL-CFG) | `config.md` |
   | Passing `TRACEPARENT` or `BAGGAGE` to or from a child, wrapper, container or service; an ignore switch; untrusted parents (TEL-CORR) | `correlation.md` |
   | Run, attempt and job ids; deriving trace ids; GitHub, GitLab, Buildkite, CircleCI, Azure or Jenkins; dispatch hops; sampling across processes (TEL-CI) | `ci-identity.md` |
   | Naming an attribute, metric or event; `service.*` resource keys; a Weaver registry; renaming; recording an error (TEL-ATTR) | `vocabulary.md` |
   | Choosing spans, records or metrics; metric dimensions and cardinality; `spanmetrics` and `count` connectors; units; span names (TEL-SIG) | `signals.md` |
   | Timing a duration, converting a report into spans after the fact, a cross-machine interval, time zones (TEL-TIME) | `time.md` |
   | Writing a Collector config: pin, processor order, queues, redaction, bind and auth, self-metrics, derived metrics, file hand-off, githubreceiver, the closing job, a backend's protocol (TEL-PIPE; backend facts `TEL-F01` to `TEL-F79`) | `pipeline.md`, `references/facts.md` |
   | Tracing a build: Bazel, Cargo, Gradle, Maven, CMake/CTest/Ninja, Nix (never instrument inside a Nix derivation, TEL-NIX-01); cache-hit metrics (TEL-BUILD, TEL-BZL, TEL-CARGO, TEL-GRADLE, TEL-MVN, TEL-CMK, TEL-NIX) | `build-tools.md` |
   | A long-running service or a library (a library depends on the API only, TEL-LIB-01; TEL-SVC, TEL-LIB) | `services-and-libraries.md` |
   | A desktop app, an editor extension (obeys the host's telemetry switch, TEL-DESK-01), an AI agent, an LLM call or an MCP server (TEL-DESK, TEL-AGENT) | `desktop-and-agents.md` |
   | Rust (TEL-RS) · Python (TEL-PY) · TypeScript or JavaScript (TEL-TS) · POSIX sh, Bash or PowerShell, including the shipped emitters (TEL-SH, TEL-PSH) · Go or C# (TEL-GO, TEL-CS) · Java or Kotlin (TEL-JAVA, TEL-KT) · Swift or C++ (TEL-SW, TEL-CPP) | `rust.md` · `python.md` · `typescript.md` · `shell.md` · `go-and-dotnet.md` · `jvm.md` · `swift-and-cpp.md` (one row each in the file) |
   | Adding a metric instrument, temporality, histogram buckets, CI rates, a batch job's last success, GenAI metric names, a claim from usage data (TEL-MET) | `metrics.md` |
   | Picking the metric set for a use case | `metric-sets.md` |
   | Running the Gate, writing a verification command, fixtures, what was not measured | `verification.md` |
   | Dashboards, alert rules, SLOs, SQL/PromQL/LogQL/TraceQL queries | `telemetry-dashboards` (sibling rule) |
   | Adding telemetry from scratch · carrying identity across steps and runs · analysis · a review | `telemetry-instrument` · `telemetry-correlate` · `telemetry-analyze` · `telemetry-review` (skills) |

6. **Severity (15 lines).** The exemplar's three tiers. Pinned decisions (a
   default an adopter overrides once, recorded with its reason): default off
   (`TEL-USE-01`; an opt-out default needs the owner decision of `TEL-USE-02`);
   exit budgets 500 ms interactive, 2000 ms CI, cap 5000 ms (`TEL-RUN-02`);
   the `off`/`log`/`on` switch (`TEL-USE-09`); the reverse-domain prefix
   (`TEL-ATTR-04`); seconds for durations (`TEL-SIG-07`); at most 100 series
   per instrument by design (`TEL-SIG-04`); bucket sets `B_fast`, `B_long`,
   `B_queue` (`TEL-MET-04`); the 1 KiB baggage cap (`TEL-CORR-07`); the
   `parent_traceparent` dispatch input (`TEL-CI-07`); the `otel-close-run` job
   id (`TEL-PIPE-18`); the layout convention this rule loads by. Claims marked
   **UNVERIFIED (2026-12-04)** never carry a MUST. Not studied: Windows and
   macOS behaviour, PowerShell 5.1, real backend pricing beyond the facts rows,
   profiles (Alpha), zero-code agents for CLIs.
7. **Siblings (18 lines).** `rust-quality` (OBS-03..26: tracing mechanics;
   OBS-12 admits the crates only through the gate), `python-quality` (PY-OBS),
   `typescript-quality` (TS-OBS-02 keeps logging libraries out of CLIs; an OTel
   SDK is a TEL-RUN decision), `go-quality` (GO-OBS), `csharp-quality`
   (CS-OBS-13, 17..24, 29), `shell-quality` and `powershell-quality` (co-load on
   workflow files and scripts), `bazel-quality` (BZL-CI-32, 33),
   `gradle-build` (GRADLE-CI-05, 06), `nix-quality` (NIX-INP-06),
   `cmake-build`, `marketing-measurement` (site analytics and MKT-MEAS-14 for
   public adoption claims), `docs-instrument` (docs-site analytics),
   `telemetry-dashboards`. The skills cite these IDs and never restate them.

### B.2 `rules/telemetry-dashboards.md`

Frontmatter:

```yaml
---
paths:
  - "**/dashboards/**/*.json"
  - "**/*dashboard*.py"
  - "**/*.rules.yml"
  - "**/*.rules.yaml"
  - "**/alerting/**/*.yml"
  - "**/alerting/**/*.yaml"
  - "**/*.sloth.yml"
  - "**/*.sloth.yaml"
  - "**/telemetry*/queries/**/*.sql"
  - "**/*.promql"
  - "**/*.logql"
  - "**/*.traceql"
  - "**/pint.hcl"
  - "**/.pint.hcl"
summary: The telemetry analysis index for dashboards as code, Prometheus alert and recording rules, Sloth SLOs and queries over exported telemetry — the gate, the non-negotiables, and the dashboards, alerts and queries depth
keywords: dashboards,grafana,dashboards-as-code,prometheus,promql,alerting,burn-rate,slo,sloth,pint,promtool,duckdb,sql,logql,traceql,histogram-quantile,otlp-json,telemetry
license: Apache-2.0
repository: https://github.com/ocx-sh/grimoire-lore
metadata:
  grim.requires.skills.telemetry-dashboards-reference: "./telemetry-dashboards-reference:0"
  grim.requires.skills.telemetry-quality-reference: "./telemetry-quality-reference:0"
---
```

The second `requires` is there because the routing rows send readers to
`metrics.md` and `metric-sets.md`, which live in `telemetry-quality-reference`;
installed alone, the rule would route to files not on disk.

`**/dashboards/**` was narrowed to JSON, because a web app's `dashboards/` page
components would otherwise load this rule. `*dashboard*.py` (the generator's
`dashboard_specs.py` and `dashboard_emit.py`, and the lints) and `alerting/`
are the set's own layout, pinned like the layout convention above; so is
`telemetry*/queries/`: a bare `queries/**/*.sql` would load this rule on every
sqlc, Rails, dbt or application query edit, so SQL recipes load it only under a
directory named `telemetry*` (the shipped skill's own path matches). The rule's
scope paragraph states this layout. `*.rules.y*ml`, `*.sloth.y*ml`, `pint.hcl`
and the `*.promql`, `*.logql`, `*.traceql` extensions are tool conventions.

Body (130 lines, so a `Contents:` line within its first 40 lines): scope (6);
Contents (1); Gate (25):

```sh
CHECKS=.claude/skills/telemetry-dashboards-reference/checks
python3 -I "$CHECKS"/dashboard_lint.py "$DASH_DIR"                                 # 1 units, questions, $ds, quantile shape (TEL-DASH-02 to 04); files or directories
python3 -I "$CHECKS"/burn_lint.py "$RULES_DIR"                                     # 2 burn windows, volume guard, severity, annotations (TEL-DASH-08, 09, 11); files or directories
promtool check rules --lint=all --lint-fatal "$RULES_FILE"                         # 3 per rule file (TEL-DASH-12)
pint --offline --config "$CHECKS"/pint.hcl lint "$RULES_DIR"                       # 4 policy, plus once on the seeded fixture, which must fail (TEL-DASH-12)
promtool test rules "$RULES_DIR"/tests.yml                                         # 5 low traffic and early-ending series (TEL-DASH-10, 13)
python3 -I "$CHECKS"/run_recipes.py --duckdb "$DUCKDB" "$QUERY_DIR"                # 6 recipes against golden output (TEL-QRY-11)
python3 -I "$CHECKS"/verify_dashboards.py --url "$GRAFANA_URL" "$DASH_DIR"          # 7 when a throwaway Grafana is up (TEL-DASH-06)
```

with pinned tool versions copied from analysis 158-183 (Grafana, Prometheus and
promtool, pint, Sloth, DuckDB) and a `command -v` preflight per tool. Non-Negotiables
(10 rows): Classic JSON from a committed spec, never hand-edited (TEL-DASH-01);
`$ds` variable, no uid (TEL-DASH-02); unit and one-question description
(TEL-DASH-03); `histogram_quantile` over `sum by (le, …)` only (TEL-DASH-04);
burn alerts join two windows with `and`, no `for:` (TEL-DASH-08); staleness via
`last_over_time(…[7d])` (TEL-DASH-10); promtool, pint and the seeded negative
(TEL-DASH-12); read Collector JSON with an explicit schema and `$.` paths, dedup
on `(trace_id, span_id)`, group reruns by run id (TEL-QRY-02, 03, 05, 06); no
bare instant selector on short-process metrics, promote resource attributes
instead of joining `target_info` (TEL-QRY-08, 09); ship a recipe only with
fixture, command, engine version and golden output, `otlp` extension only under
100 MB (TEL-QRY-11, 04); a Foundation SDK only pinned (TEL-DASH-07). Routing (8
rows): `dashboards.md`, `alerts.md`, `queries.md`, the generator, the recipes,
`metrics.md` and `metric-sets.md` of `telemetry-quality-reference` (what to
measure), `telemetry-analyze` (the procedure). Severity (8), Siblings (8):
`telemetry-quality` (names and cardinality: TEL-SIG-03, TEL-MET), `marketing-measurement`.

### B.3 Bundle

`bundles/telemetry-essentials.toml`, the `ux-essentials.toml` shape:

```toml
summary = "The telemetry set: a rule for instrumentation, usage telemetry, trace context and Collector configs, a rule for dashboards, alerts and queries, and skills to instrument, correlate, analyze and review"
keywords = "telemetry,opentelemetry,otel,otlp,tracing,metrics,traceparent,ci,opt-out,do-not-track,privacy,collector,semantic-conventions,dashboards,grafana,prometheus,alerting,slo,duckdb,review"
description = "..."   # one sentence per member, the ux-essentials style
license = "Apache-2.0"
repository = "https://github.com/ocx-sh/grimoire-lore"

[rules]
telemetry-quality = "./telemetry-quality"
telemetry-dashboards = "./telemetry-dashboards"

[skills]
telemetry-instrument = "./telemetry-instrument"
telemetry-correlate = "./telemetry-correlate"
telemetry-analyze = "./telemetry-analyze"
telemetry-review = "./telemetry-review"
```

Members carry no tag. The comment block copies the ux bundle's explanation
(flat registry, no tags, no `--pin`, reference skills arrive through
`grim.requires` and are not members).

### B.4 `publish.toml` entries

Inserted after the UX block, with a comment block in the house style (what loads
where, why two rules, why the reference skills are not bundle members).
Registry path for each: `ghcr.io/ocx-sh/lore/<name>`.

```toml
[rules.telemetry-quality]
version = "0.1.0"
description = { readme = "docs/telemetry-quality.md", logo = "assets/lore-telemetry.svg" }

[skills.telemetry-quality-reference]
version = "0.1.0"
description = { readme = "docs/telemetry-quality-reference.md", logo = "assets/lore-telemetry.svg" }

[rules.telemetry-dashboards]
version = "0.1.0"
description = { readme = "docs/telemetry-dashboards.md", logo = "assets/lore-telemetry.svg" }

[skills.telemetry-dashboards-reference]
version = "0.1.0"
description = { readme = "docs/telemetry-dashboards-reference.md", logo = "assets/lore-telemetry.svg" }

[skills.telemetry-instrument]      # same shape, 0.1.0
[skills.telemetry-correlate]       # same shape, 0.1.0
[skills.telemetry-analyze]         # same shape, 0.1.0
[skills.telemetry-review]          # same shape, 0.1.0
[bundles.telemetry-essentials]     # same shape, 0.1.0
```

Plus the four bumps of [A.7](#a7-edits-to-existing-catalog-artifacts).

### B.5 ID allocation

No `TEL-` ID exists in `rules/` or `skills/` (checked 2026-12-04). IDs are never
renumbered; a retired ID is named once in its home file with the phrase "is
retired, not reused".

| Family | IDs | Home file | Retired / never allocated |
|---|---|---|---|
| TEL-CORR | 01-14 | `telemetry-quality-reference/correlation.md` | none |
| TEL-CI | 01-14 | `ci-identity.md` | none |
| TEL-USE | 01-14 | `consent.md` | none |
| TEL-PRIV | 01-16 | `privacy.md` | none |
| TEL-CRASH | 01-04 | `crash-and-governance.md` | none |
| TEL-GOV | 01-05 | `crash-and-governance.md` | 06 retired (dropped) |
| TEL-RUN | 01-16 | `runtime.md` | none |
| TEL-CFG | 01-09, 11 | `config.md` | 10 retired (research drop) |
| TEL-ATTR | 01-09, 20-21 | `vocabulary.md` | 10-19 never allocated; 22 retired (merged into TEL-GOV-03) |
| TEL-SIG | 01-09, 20 | `signals.md` | 10-19 never allocated |
| TEL-TIME | 01-04 | `time.md` | none |
| TEL-PIPE | 01-12, 14-16, 18-20 | `pipeline.md` | 13 retired (merged into TEL-SVC-03), 17 retired (merged into TEL-CI-12) |
| TEL-BUILD, TEL-BZL, TEL-CARGO, TEL-GRADLE, TEL-MVN, TEL-CMK, TEL-NIX | 01-08, 01-06, 01-03, 01-04, 01-03, 01-03, 01-03 | `build-tools.md` | none |
| TEL-SVC, TEL-LIB | 01-10, 01-06 | `services-and-libraries.md` | none |
| TEL-DESK, TEL-AGENT | 01-06, 01-07 | `desktop-and-agents.md` | none |
| TEL-TEST | 01-02 | `use-cases.md` | 03 retired (merged into TEL-TIME-02) |
| TEL-RS | 01-11 | `rust.md` | none |
| TEL-PY | 01-09 | `python.md` | none |
| TEL-TS | 01-08 | `typescript.md` | none |
| TEL-SH, TEL-PSH | 01-09, 01-06 | `shell.md` | none |
| TEL-GO, TEL-CS | 01-05, 01-06 | `go-and-dotnet.md` | none |
| TEL-JAVA, TEL-KT | 01-07, 01-03 | `jvm.md` | none |
| TEL-SW, TEL-CPP | 01-06, 01-09 | `swift-and-cpp.md` | none |
| TEL-MET | 01-10 | `metrics.md` | none |
| TEL-QRY | 01-11 | `telemetry-dashboards-reference/queries.md` | none |
| TEL-DASH | 01-04, 06-07 | `telemetry-dashboards-reference/dashboards.md` | 05 retired (research drop) |
| TEL-DASH | 08-14 | `telemetry-dashboards-reference/alerts.md` | none |
| TEL-F (facts) | F01-F79 | `telemetry-quality-reference/references/facts.md` | not rule IDs |

The workflow skills define no rows; the `metric-sets.md` labels (`CLI-1`,
`CI-1`, `BLD-1`, `SVC-1`, `AGT-2`…) are table labels without a rule-ID shape
collision only if written as `CLI-1` inside a non-leading cell; never put them
in a leading table cell (check-artifacts would index them as rule IDs and the
families `CLI`, `CI`, `SVC` exist elsewhere in the catalog).

## C Workflow skills

All four: frontmatter `name`, `description` (third person, opens with a noun
phrase, never with a workflow verb, one line, at most 1024 characters, no
`: ` and no ` #` inside it: a plain YAML scalar with `: ` passes
check-artifacts' fallback parser but fails `grim build` with exit 65),
`license: Apache-2.0`, `metadata.summary`, `metadata.keywords`,
`metadata.grim.requires.skills.telemetry-quality-reference: "./telemetry-quality-reference:0"`
(`telemetry-analyze` and `telemetry-review` also require
`telemetry-dashboards-reference`). Bodies cite TEL IDs and never restate rows,
except `telemetry-review`'s bounded copy of the 21 Non-Negotiables.

### C.1 `telemetry-instrument`

Description draft (about 960 characters):

> Procedure for adding or extending telemetry in a command-line tool, CI step, build wrapper, batch job, service, library, desktop app or AI agent, covering the signal shape per use case, OpenTelemetry SDK or a hand-built single request per language, the OTEL_* configuration contract, the consent and opt-out ladder, the exported field allow-list, crash reporting, the bounded exit flush and the TELEMETRY.md page. Use when someone asks to add telemetry, tracing, OpenTelemetry or OTLP export, product usage analytics in a tool, crash reporting or metrics to a codebase, to instrument a CLI or service, to add an opt-out or DO_NOT_TRACK support, or to stop telemetry export from slowing down or breaking exit. Not for linking processes or CI jobs into one trace (telemetry-correlate), dashboards or queries (telemetry-analyze), or web, docs-site or campaign analytics (marketing-measurement, docs-instrument).

Procedure (numbered, each step with input, output and done-when):

1. **Classify.** Map the change to rows of `use-cases.md`. Output: use case,
   primary signal, consent rule, exit rule, metric set. Read only the depth
   files those rows name plus the language file.
2. **Inventory.** Locate existing telemetry: SDK dependencies, `OTEL_` reads,
   `DO_NOT_TRACK`, a telemetry module, `TELEMETRY.md`, a crash reporter, an
   update check. Done when each is listed with file:line or "none".
3. **Ask the owner** (stop and wait): the consent default (`TEL-USE-01`, `-02`),
   the destination and its controller (`TEL-GOV-02`), the written questions the
   data answers (`TEL-PRIV-01`, `TEL-MET-01`), whether crash reports are wanted.
   Never pick an opt-out default yourself.
4. **Write the tables before code.** The metric-set rows (`TEL-MET-01`), the
   attribute constants module with literal keys (`TEL-PRIV-07`, `TEL-ATTR-04`),
   the never-collected list (`TEL-PRIV-09`).
5. **Pick the shape.** One bounded request with no SDK pipeline, or an SDK
   batch pipeline (`TEL-RUN-05`, `TEL-SIG-01`, `-02`); shell steps use
   `templates/otel-span.sh` or `.ps1` (`shell.md`).
6. **Implement** in this order: the off ladder and parser (`consent.md`), id
   handling (`privacy.md`), payload from the constants module, exporter and URL
   (`config.md`), the exit deadline and flush on every exit path (`runtime.md`
   and the language file's exit row), crash reporting if approved
   (`crash-and-governance.md`), context extraction if the tool joins a parent
   (hand off to `telemetry-correlate` for anything beyond the language snippet).
7. **Add the tests the Gate runs:** the off-source table (`TEL-USE-14`), the
   dead-endpoint exit test (`TEL-RUN-03`), the canary harness in CI
   (`TEL-PRIV-11`), the continuity test if the tool spawns children
   (`TEL-CORR-12`).
8. **Write `TELEMETRY.md`** from `templates/TELEMETRY.md` with a
   `schema_version` (`TEL-GOV-01`, `-03`).
9. **Run the Gate** of `telemetry-quality` and the language file's blocks.
   Report `ran:` and `did not run:` with reasons and the owner decisions taken.

References loaded: `use-cases.md`, the language file, `consent.md`,
`privacy.md`, `config.md`, `runtime.md`, `vocabulary.md`, `signals.md`; on
need `crash-and-governance.md`, `metrics.md`, `metric-sets.md`,
`services-and-libraries.md`, `desktop-and-agents.md`, `build-tools.md`.
Ships nothing; uses the reference skill's templates and checks.

Stop conditions: stop at step 3 until the owner answers; refuse to add an
identifier no written question needs; refuse an opt-out default without the
recorded owner decision; done when every Gate step has a pass, a finding or a
named `did not run:`.

Evals. Should trigger: "add opt-out usage analytics to our rust cli, it should
respect DO_NOT_TRACK"; "wire up opentelemetry tracing in this python batch job
and send it to our collector"; "our CLI hangs for 10 seconds at exit while its
OTLP telemetry export retries a dead endpoint, fix it". Should not trigger:
"make GitHub Actions steps show up as one trace with the job"
(telemetry-correlate); "build a grafana dashboard for CI failure rate"
(telemetry-analyze); "add structured logging with slog to this Go service"
(go-quality, logging, no telemetry export); "add Plausible to the docs site"
(marketing-measurement); "add a feedback widget to the docs" (docs-instrument);
"our Go service hangs on shutdown" (go-diagnose).

### C.2 `telemetry-correlate`

Description draft (about 900 characters):

> Procedure for carrying trace and run identity across processes, CI steps, jobs, reruns, dispatch hops, containers and machines with OpenTelemetry, covering TRACEPARENT and BAGGAGE through a per-child environment copy, the parent ladder, CI run, attempt and job ids, derived GitHub Actions trace ids, adopting GitLab, Buildkite and Jenkins context, the closing job, sampling that agrees across processes, and the continuity test. Use when someone asks to link CI steps or jobs into one trace, propagate TRACEPARENT or trace context to a subprocess, container or child tool, make reruns or workflow_dispatch hops show up as linked traces, tag telemetry with the CI run id or attempt, or asks why a child process starts a new trace. Not for adding telemetry to a tool that emits none, which is telemetry-instrument, and not for querying the result, which is telemetry-analyze.

Procedure:

1. **Map the hops.** Process tree, steps, jobs, matrix legs, reruns, dispatch
   and trigger hops, containers, `sudo`, ssh, services started from CI. Output:
   one line per hop with its row in `correlation.md`'s boundary decision table.
2. **Resolve each tool's parent** with the five-step ladder (`TEL-CORR-02`);
   add the language extract and per-child inject snippet from the language file.
3. **CI identity.** From `ci-identity.md`'s provider table: derive (GitHub,
   CircleCI, Azure) or adopt (GitLab `CI_TRACEPARENT`, Buildkite, Jenkins).
   On GitHub install `templates/ci-trace-context.sh` as the first step of each
   traced job (`TEL-CI-02`, `-11`) and choose exactly one root source: the
   githubreceiver or `templates/otel-close-run.yml` (`TEL-CI-12`,
   `TEL-PIPE-18`). Carry run id, task name, task run id and attempt
   (`TEL-CI-06`); key scratch files by attempt (`TEL-CI-10`).
4. **Dispatch hops** pass `parent_traceparent` and link, never parent
   (`TEL-CI-07`).
5. **Trust.** Headers never forwarded (`TEL-CORR-06`); baggage allow-list
   (`TEL-CORR-07`); ignore switch (`TEL-CORR-09`); usage telemetry stays out
   (`TEL-CORR-11`). Fork-PR and untrusted-parent policy: ask the owner.
6. **Sampling.** `parentbased_always_on` in every CI process, downsample once at
   a Collector (`TEL-CI-08`).
7. **Prove it.** `checks/derive_ids.py --check-script` against the installed
   step; `carrier_continuity.py` for every tool that spawns; one real run read
   back (trace tree has one root per attempt, links between attempts).
8. **Report** each hop as linked, adopted, deliberate new root, or not crossed
   with its reason.

Ships: `templates/ci-trace-context.sh` (lifted from
`R/telemetry-correlation/scratch/ci-run-identity/ci-trace-context.sh`;
publishes `TRACEPARENT`, `OTEL_RESOURCE_ATTRIBUTES`,
`OTEL_TRACES_SAMPLER=parentbased_always_on` to `$GITHUB_ENV`, never a header),
`templates/gitlab-trace-context.sh` (adopt `CI_TRACEPARENT`/`CI_TRACESTATE`
into `TRACEPARENT`/`TRACESTATE`), `templates/otel-close-run.yml` (job id
`otel-close-run`, `needs:` every job, `if: ${{ always() }}`; from
`R/telemetry-pipeline/scratch/collector-and-backends/exp/close-run.sh` and pipeline
TEL-PIPE-18), `checks/derive_ids.py` (GitHub trace, root and job span ids;
CircleCI and Azure seeds; `--check-script FILE` runs the template with a given
env and compares; `--self-test` uses `fixtures/derive_ids/vectors.json`, whose
vectors come from the receiver's own test file at the pinned contrib version,
fetched and dated by the author, never computed by this script).

Stop conditions: stop for the owner on fork-PR trust and on any hop that would
need a secret to cross; done when every hop in the map has a status and the
continuity check passes for every spawning tool.

Evals. Should trigger: "the cargo build step and the test step show up as
separate traces in tempo, link them under the workflow run"; "pass the trace
context from our python wrapper into the CLI it spawns"; "after re-run failed
jobs everything lands in the same trace, how do I separate attempts".
Should not trigger: "add a DO_NOT_TRACK check to the CLI" (instrument);
"which metrics should we track for CI pipelines" (analyze); "set up GitHub
Actions caching for cargo" (no telemetry).

### C.3 `telemetry-analyze`

Description draft (about 990 characters):

> Procedure for turning exported telemetry into answers, covering the metric set per use case (CLI, CI pipeline, build, batch job, service, library, desktop app, AI agent, test run), queries over Collector JSON files with DuckDB or over Prometheus, Loki and Tempo, CI queue time, rerun and flake rates from the provider's jobs API, and Grafana dashboards, Prometheus alerts and Sloth SLOs as code with their lints and tests. Use when someone asks which telemetry metrics to track, for a dashboard or alert on CLI usage, CI health, build cache hit rate, batch job freshness or agent token spend, to query OTLP or JSONL telemetry files, to compute a p95, flake rate or rerun rate, or to set up burn-rate alerts or an SLO. Not for emitting telemetry (telemetry-instrument), reviewing existing dashboards (telemetry-review), or web, docs-site or campaign analytics (marketing-measurement, docs-instrument).

Procedure: (1) write the questions, one line each, with who acts on the answer;
(2) pick the metric-set rows from `metric-sets.md` and write any new row first
(`TEL-MET-01`), owner signs off thresholds and SLO targets; (3) choose the
storage rung (`TEL-QRY-01`; default rung 1: Collector file exporter plus
DuckDB, `templates/collector/file-handoff.yaml`); (4) copy and adapt the recipes
in `queries/`, regenerate the fixture (seed 42), run `run_recipes.py`, keep the
golden diff clean (`TEL-QRY-11`); (5) dashboards: edit `generator/dashboard_specs.py`
(namespace parameter), render with `dashboard_emit.py`, run `dashboard_lint.py`, and
`verify_dashboards.py` when a throwaway Grafana is available; (6) alerts:
recording rules, alert rules with volume guards and staleness, `tests.yml`,
Sloth for service SLOs only; promtool, pint and the seeded negative; (7) report
every number with its provenance (exact or interpolated, `TEL-QRY-07`), every
usage figure as "opted-in cohort" (`TEL-MET-10`). References: `metrics.md`,
`metric-sets.md`, `queries.md`, `dashboards.md`, `alerts.md`. Ships nothing.
Stop: never invent an SLO target or alert threshold for production (ask);
done when recipes, lints and tests pass or are listed under `did not run:`.

Evals. Should trigger: "what should we measure for our CLI's usage telemetry
and how do I chart it"; "query these otlp json files and tell me the slowest CI
steps"; "write a prometheus alert when the nightly mirror job hasn't succeeded".
Should not trigger: "add opentelemetry to the CLI" (instrument); "review this PR
that changes our grafana dashboards" (review); "fix the broken pie chart in
our React admin page" (UI, no telemetry); "which metrics should our docs site
track, and build a Plausible dashboard for them" (marketing-measurement).

### C.4 `telemetry-review`

Description draft (about 870 characters):

> On-demand review of telemetry and observability changes against the telemetry-quality and telemetry-dashboards rule sets, covering consent and opt-out, payload privacy, crash reporting, exit and flush behaviour, OTEL_* configuration, trace context across processes and CI runs, attribute and metric naming, cardinality, Collector configs, build-tool traces, dashboards, alerts and queries, with every finding citing a TEL rule ID, file and line and a concrete failure scenario. Use when someone asks to review or audit telemetry, OpenTelemetry instrumentation, usage analytics or DO_NOT_TRACK handling, the privacy of a telemetry payload, a Collector config, or a pull request that touches tracing, metrics, exporters, CI trace context or dashboards. Not for writing new instrumentation unless asked.

Procedure: Stop condition first (report delivered: findings, needs-owner,
`did not run:`; no fixes unless asked). (1) Scope: the diff or named paths;
split anything over 2,000 changed lines into reviewable units and say so;
(2) Load: the 21 Non-Negotiables (copied verbatim in the skill, marked as a
copy of `rules/telemetry-quality.md`, with the dashboards rule's 10 when
dashboard files are in scope), then the depth files the routing table names for
the touched files; (3) static scans: `telemetry-lint.sh`, the language files'
blocks, `use-cases-lint.sh`, `pipeline.md` blocks, `dashboard_lint.py`,
`burn_lint.py`; (4) runtime checks when a binary builds: `exit_budget.py`,
`optout_matrix.py`, `canary_payload.py`, `carrier_continuity.py`; (5) code read
in dimensions, one pass each: consent and privacy; runtime and config;
correlation and CI; vocabulary and signals; pipeline; build tools; dashboards
and queries; (6) the review checklist lifted from usage 409-430 as the consent
and privacy pass; (7) refute each finding (try to show the code is safe; drop
what survives no failure scenario); (8) report with this shape per finding:
`file:line`, rule ID, severity inherited from the row, failure scenario (input
and wrong outcome), evidence class (`ran`, `read`). References: all depth files
on demand. Ships nothing beyond `SKILL.md`.

Evals. Should trigger: "review this PR, it adds otel export to the CLI";
"audit what our telemetry sends, is any of it personal data"; "check our
collector config before we expose it to other teams". Should not trigger:
"add telemetry to this tool" (instrument); "review this PR that changes the
login form" (ux-review); "is our logging too verbose" (language rule sets).

## D Coverage

Every MUST row ID of the nine consolidations, by family, with its home file.
"(clause)" marks a row whose severity cell splits.

| Family | MUST IDs | Home |
|---|---|---|
| TEL-CORR | 01, 02, 03, 04 (strip clause SHOULD), 05, 06, 07, 10, 11, 12 | correlation.md |
| TEL-CI | 01, 02, 03, 04, 05, 06, 08 (GitLab clause SHOULD), 09 | ci-identity.md |
| TEL-USE | 01, 03, 04, 05, 06, 07, 10, 12 | consent.md |
| TEL-PRIV | 02, 03, 04, 06, 07, 09, 12, 16 | privacy.md |
| TEL-CRASH | 01, 02 | crash-and-governance.md |
| TEL-GOV | 01 (items 1-6 and 14 MUST, rest SHOULD) | crash-and-governance.md |
| TEL-RUN | 01, 03, 04, 06, 09, 10, 11, 14 | runtime.md |
| TEL-CFG | 01, 02, 03, 04, 05, 09 | config.md |
| TEL-ATTR | 01, 02, 03, 04, 05, 08 (span-event clause SHOULD), 09, 20, 21 | vocabulary.md |
| TEL-SIG | 01, 03, 05, 07 (seconds MUST, rest SHOULD), 08 | signals.md |
| TEL-TIME | 02 | time.md |
| TEL-PIPE | 01, 03, 04, 05, 07, 08, 09, 12, 15, 16, 18, 20 | pipeline.md |
| TEL-BUILD | 01, 02, 03, 04, 05, 06 | build-tools.md |
| TEL-BZL, TEL-CARGO, TEL-GRADLE, TEL-MVN, TEL-CMK, TEL-NIX | BZL 03, 04; CARGO 02; GRADLE 01; MVN 01; CMK 01, 02; NIX 01 | build-tools.md |
| TEL-SVC, TEL-LIB | SVC 01, 02, 04; LIB 01 | services-and-libraries.md |
| TEL-DESK, TEL-AGENT | DESK 01, 03; AGENT 01, 03 | desktop-and-agents.md |
| TEL-TEST | 02 | use-cases.md |
| TEL-RS | 01, 02, 03, 04, 05 (amended to MUST), 06, 07, 08 | rust.md |
| TEL-PY | 01, 02, 03, 04, 05, 09 | python.md |
| TEL-TS | 01, 02, 03, 06 | typescript.md |
| TEL-SH, TEL-PSH | SH 01, 02, 03, 04, 05, 07; PSH 01, 02 | shell.md |
| TEL-GO, TEL-CS | GO 01, 02, 03; CS 01, 02, 03, 04, 05 | go-and-dotnet.md |
| TEL-JAVA, TEL-KT | JAVA 01, 03, 04, 05; KT 01 | jvm.md |
| TEL-SW, TEL-CPP | SW 01, 02, 03, 06; CPP 01, 03, 04, 05, 06 | swift-and-cpp.md |
| TEL-MET | 04 (review), 05 (review), 07, 09; 03 (the `delta_to_cumulative` clause, per orchestrator decision 2) | metrics.md |
| TEL-QRY | 02, 03, 04, 05, 06, 08, 09, 11 | queries.md |
| TEL-DASH | 01, 02, 03, 04, 07, 08, 10, 12 | dashboards.md (01-07), alerts.md (08-14) |

Totals: 317 IDs allocated in research; 2 dropped there (TEL-CFG-10,
TEL-DASH-05) and 5 retired here; 310 rows ship (286 in
`telemetry-quality-reference`, 24 in `telemetry-dashboards-reference`).
About 170 rows are MUST; the index's 21 Non-Negotiables cite a subset of them.

Retired here (drop rule: an agent gets it right without being told, or the row
changes no diff, or a sibling row already says it):

| ID | Fate | Reason |
|---|---|---|
| TEL-GOV-06 (CONSIDER) | dropped | a publication policy for the owner (the map deferred "publish-the-data"); no checkable diff |
| TEL-ATTR-22 (CONSIDER) | merged into TEL-GOV-03 | both version the usage schema; GOV-03 keeps the attribute `<reverse-domain>.schema.version` (integer, starts at 1, adding a key needs no bump) and the page and consent-record clauses |
| TEL-TEST-03 (CONSIDER) | merged into TEL-TIME-02 | TIME-02 (MUST) already takes times from the source record; the merge adds the "normalise JUnit local time to UTC with the zone explicit" clause |
| TEL-PIPE-13 (CONSIDER) | merged into TEL-SVC-03 | both size `tail_sampling`; SVC-03 gains "a CI job's length is the longest expected trace" |
| TEL-PIPE-17 (SHOULD) | merged into TEL-CI-12 | the same single-root-source rule, written twice |
| TEL-CFG-10, TEL-DASH-05 | stay retired | dropped in research review |

Rows deduplicated without retiring an ID: TEL-MET-09 cites TEL-AGENT-01 for
the GenAI tag pin; TEL-PRIV-13 cites TEL-ATTR-03 for the invocation id and
keeps only its sampling clause; TEL-RUN-12 calls its key the invocation id.

Applied amendments (decision 2 of the orchestrator, plus the two consistency
fixes of [0](#0-decisions-this-plan-takes)): TEL-SIG-08 exception for names
fixed by a pinned semantic convention (P04 also exempts those patterns in
`v_sig_08`); TEL-MET-03 `delta_to_cumulative` clause MUST (P11); `BLD-3`
three values `hit`, `miss`, `uncacheable`, 72 series (P09 in TEL-BUILD-06 and
the metric table, P11 in `metric-sets.md`); CMake rows are TEL-CMK (P09);
TEL-RS-05 as amended, MUST (P05); TEL-CFG-07 with the Java and swift-otel
exceptions and TEL-CFG-04 per the matrix (P03); "run id" is the CI run and the
per-process id is the "invocation id" (every package; P12 writes the Terms).
UNVERIFIED clauses inside MUST rows (TEL-ATTR-09 `gen_ai/dup`, TEL-PRIV-16 SRB
paragraphs, TEL-CORR-04 which key case wins on Windows when both exist,
TEL-CI-05 GitLab's id padding, decimal or hex) move out of the rationale or
carry "UNVERIFIED (2026-12-04)", stay out of the MUST clause and are not cited
as support. Owners: P04 (ATTR-09), P02 (PRIV-16), P01 (CORR-04, CI-05).

Merged rows never name the retired ID they absorbed (check-artifacts flags a
retired ID on any line without "is retired" or "retired … not reused"); only
the retired ID's home file names it, once, on a line containing "is retired,
not reused". This applies to TEL-GOV-03 (P02), TEL-SVC-03 (P10), TEL-TIME-02
(P04) and TEL-CI-12 (P01).

"Run id" in the per-process sense survives in research text the packages lift;
each becomes "invocation id": TEL-PRIV-13, TEL-PRIV-16 ("an installation id, a
run id" at usage 152), the crash template line at usage 370 ("version, os,
arch, run id"), the pitfall at usage 537 ("run id next to installation id")
(all P02); TEL-RUN-12 (P03); review checklist item 7 at usage 419 ("run id is
`service.instance.id`", P15). The F.2 run-id scan catches the rest.

Not lifted: every "Applied to the fleet" section, fleet file paths, adopting
tool names and versions, owner questions, review logs.

## E Work packages

Every package is self-sufficient given this plan and [G](#g-conventions-every-author-follows).
File sets are disjoint. Every author runs the proofs listed and the common
proofs in [G.5](#g5-proofs-every-package-runs). Model: sonnet for P01 to P15,
sonnet for P16.

### P01 tqr-correlation

- Files: `skills/telemetry-quality-reference/correlation.md`,
  `skills/telemetry-quality-reference/ci-identity.md`,
  `skills/telemetry-quality-reference/checks/carrier_continuity.py`,
  `skills/telemetry-quality-reference/checks/fixtures/carrier_continuity/`.
- Sources: correlation 26-92, 93-138, 139-172, 218-230; env-carrier
  experiment probes in `R/telemetry-correlation/scratch/env-carrier/`;
  `R/telemetry-correlation/ci-run-identity.md` and `ci-systems-and-probes.md`
  only to settle a row's wording.
- Rows: TEL-CORR-01..14, TEL-CI-01..14; TEL-CI-12 absorbs TEL-PIPE-17's text
  (P08 names TEL-PIPE-17 retired in `pipeline.md`; `ci-identity.md` does not).
- Budgets: 300 and 320 lines; script 250.
- Lift: convert each row to the five-column table; pipe-carrying commands to
  fenced blocks labelled with the ID. The CS-OBS-29 replacement and the fleet
  ADR discussion stay in research. TEL-CORR-04 (Windows key-case precedence)
  and TEL-CI-05 (GitLab padding): the UNVERIFIED sentences leave the MUST
  clause and carry "UNVERIFIED (2026-12-04)". TEL-CI-12 never names
  TEL-PIPE-17. Any fleet name in the scratch probes becomes `com.example.` or
  `TOOL` (see [G.1](#g1-files-and-frontmatter)).
- Prove: `python3 -I checks/carrier_continuity.py --self-test`; red/green on
  each block per [G.3](#g3-verification-cells).

### P02 tqr-consent-privacy

- Files: `consent.md`, `privacy.md`, `crash-and-governance.md`,
  `templates/TELEMETRY.md`, `checks/optout_matrix.py`,
  `checks/canary_payload.py`, `checks/fixtures/optout_matrix/`,
  `checks/fixtures/canary_payload/` (all under
  `skills/telemetry-quality-reference/`).
- Sources: usage 44-111, 112-177, 178-323, 324-408, 457-487, 526-540; harness
  shapes from `R/telemetry-usage/scratch/consent-and-optout/harness.py` and
  `R/telemetry-usage/scratch/identity-and-payload/harness/` (`canary.sh`,
  `rawcap.py`); read them, never execute fetched exemplar sources.
- Rows: TEL-USE-01..14, TEL-PRIV-01..16, TEL-CRASH-01..04, TEL-GOV-01..05;
  TEL-GOV-03 absorbs TEL-ATTR-22's text without naming TEL-ATTR-22 (P04's
  `vocabulary.md` names it retired); name TEL-GOV-06 retired. Say "invocation
  id", never "run id", in TEL-PRIV-13, TEL-PRIV-16 (usage 152), the crash
  template line (usage 370), and the population-pollution pitfall (usage 537).
- Budgets: 280, 280, 200; template 100; scripts 300 each.
- Lift: the legal frame keeps dates and stays below MUST where UNVERIFIED
  (TEL-PRIV-16's SRB paragraphs carry "UNVERIFIED (2026-12-04)"); the
  template's placeholders are `TOOL` and `TOOL_TELEMETRY`; no fleet names in
  any file, including the Python harnesses lifted from the scratch.
- Prove: both scripts' `--self-test`; the optout matrix's positive control must
  fail the self-test when the fixture tool never connects.

### P03 tqr-runtime-config

- Files: `runtime.md`, `config.md`, `checks/exit_budget.py`,
  `checks/count_check.py`, `checks/fixtures/exit_budget/`,
  `checks/fixtures/count_check/`.
- Sources: runtime 34-216, 258-269; languages 81-100 (matrix, version column
  removed), 73-74; `R/telemetry-runtime/scratch/exit-and-flush/verify-telemetry-exit.sh`
  (29 lines, port to Python), `R/telemetry-runtime/scratch/delivery-and-loss/count.py`
  (logic only: it imports `duckdb`; `count_check.py` reimplements the distinct
  `(trace_id, span_id)` and log-record count on `json`, `gzip` and `set`, no
  third-party import).
- Rows: TEL-RUN-01..16, TEL-CFG-01..09, 11 (name TEL-CFG-10 retired).
  TEL-CFG-07 gets both exceptions (Java layered: system property, env,
  supplier, customizers beat env; swift-otel: env wins). TEL-CFG-04 names Go and
  `opentelemetry-swift` as ignoring the switch. TEL-RUN-12: "invocation id".
- Budgets: 320, 260; scripts 250 and 200.
- Prove: both `--self-test`; `exit_budget.py` must report the hanging fixture.

### P04 tqr-schema

- Files: `vocabulary.md`, `signals.md`, `time.md`, `checks/telemetry-lint.sh`,
  `checks/file_gate.awk`, `checks/fixtures/lint/`.
- Sources: schema 38-158, 159-322 (the script), 323-352, 413-444.
- Rows: TEL-ATTR-01..09, 20, 21 (name TEL-ATTR-22 retired, merged into
  TEL-GOV-03, on one line containing "is retired, not reused"); TEL-SIG-01..09,
  20; TEL-TIME-01..04 (TEL-TIME-02 absorbs TEL-TEST-03's UTC clause without
  naming TEL-TEST-03). TEL-ATTR-09's `gen_ai/dup` clause carries "UNVERIFIED
  (2026-12-04)" outside the MUST clause.
- Lift the script: drop `v_obs_12`, `v_obs_13`, `v_obs_22` and `v_attr_22`
  (retired row; GATES and the not-in-GATES note lose it too); `PREFIX`
  default becomes `com\\.example\\.` (the research default is the escaped
  fleet prefix, which no literal forbid string matches); replace every fleet
  example (`sh.ocx.`, tool names, test-home paths) with `com.example.`; add the TEL-SIG-08
  semconv exception to `v_sig_08`; add `--self-test` that runs every check in
  GATES against `fixtures/lint/bad/` (must print) and `fixtures/lint/good/`
  (must print nothing), working on untracked files (`--others`). Copy
  `skills/code-docs-reference/checks/file_gate.awk` unchanged.
- Budgets: 300, 220, 110; script 220.
- Prove: `sh checks/telemetry-lint.sh --self-test` under `sh` and under busybox
  `sh` if present.

### P05 tqr-lang-sdk

- Files: `rust.md`, `python.md`, `typescript.md`.
- Sources: languages 53-66, 102-148, 149-306, 599-657 (rows for these three),
  723-737.
- Rows: TEL-RS-01..11 (TEL-RS-05 as amended, MUST; TEL-RS-03 with the outer
  deadline clause), TEL-PY-01..09, TEL-TS-01..08.
- Lift: bold-paragraph rows become five-column table rows; the extract and
  inject snippets stay as minimal code blocks; the cross-language matrix is
  not copied (it lives in `config.md`); each file has a "Dates and Versions"
  table for its packages.
- Budgets: 240, 200, 180.
- Prove: red/green on a planted fixture in a scratch repo for RS-01, RS-03,
  PY-02, PY-09, TS-02, TS-04, TS-06 (the research built these; rebuild them in
  the session scratchpad, do not commit).

### P06 tqr-shell

- Files: `shell.md`, `templates/otel-span.sh`, `templates/otel-span.ps1`,
  `checks/emitter_check.py`, `checks/fixtures/emitter_check/`.
- Sources: languages 307-372, 599-657, 723-737; scratch
  `R/telemetry-languages/scratch/lang-shell-powershell/` (`otel-span.sh`,
  `otel-span.ps1`, `edge.sh`, `idgen-test.sh`, `ps-edge.ps1`,
  `hdr-check.sh`).
- Rows: TEL-SH-01..09, TEL-PSH-01..06.
- Emitter fixes before shipping: kill switch honours `OTEL_SDK_DISABLED`
  (case-insensitive `true`) and `OTEL_TRACES_EXPORTER=none`; an ignore switch
  `TELSPAN_IGNORE_ENV=1` starts a fresh root; rename every internal variable
  off the `OTEL_` prefix (`OTEL_TRACE`, `OTEL_SPAN_ID`, `OTEL_FLAGS`,
  `OTEL_PARENT_*`, `OTEL_HAD_TP`, `OTEL_START_NS`, `OTEL_TP_*` become
  `_telspan_*`; the knobs `OTEL_SHELL_MAX_TIME`, `OTEL_SHELL_CONNECT_TIME`
  become `TELSPAN_MAX_TIME`, `TELSPAN_CONNECT_TIME`); keep only spec names with
  the `OTEL_` prefix (`OTEL_EXPORTER_OTLP_*`, `OTEL_SERVICE_NAME`,
  `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_SDK_DISABLED`, `OTEL_TRACES_EXPORTER`);
  headers never in `curl` argv (read from a file descriptor or `-H @file`).
  The `.ps1` gets the same switches with `-eq`, never `-ceq`.
- Budgets: 280; emitters 260 and 150; script 250.
- Prove: `python3 -I checks/emitter_check.py --self-test` (pwsh rows print
  `did not run: pwsh absent` when it is missing).

### P07 tqr-lang-wave2

- Files: `go-and-dotnet.md`, `jvm.md`, `swift-and-cpp.md`.
- Sources: languages 67-80, 373-598, 599-657, 723-737.
- Rows: TEL-GO-01..05 (GO-05 CONSIDER), TEL-CS-01..06, TEL-JAVA-01..07,
  TEL-KT-01..03, TEL-SW-01..06, TEL-CPP-01..09.
- Note: no fixture exists for any wave-2 check; build one violating and one
  compliant file per MUST block in the scratchpad and watch red/green.
- Budgets: 240, 220, 280.

### P08 tqr-pipeline-facts

- Files: `pipeline.md`, `references/facts.md`,
  `templates/collector/gateway.yaml`, `templates/collector/derive-metrics.yaml`,
  `templates/collector/file-handoff.yaml`.
- Sources: pipeline 29-147, 148-238, 254-264;
  `R/telemetry-pipeline/scratch/collector-and-backends/exp/` (`gw-persist.yaml`,
  `redact-a.yaml`, `redact-b.yaml`, `components-0.166.0.yaml`).
- Rows: TEL-PIPE-01..12, 14..16, 18..20 (name 13 and 17 retired, each on a
  line containing "is retired, not reused"). Facts TEL-F01..F79: reclassify
  vendor-run docs to `vendor`; keep `refresh_days` as in the table (30, 90 or
  180; 38, 23 and 18 rows), never rewrite a 90.
- Scrub: every YAML template uses `com.example.` keys and generic service
  names; no fleet name, path or host survives from `exp/`.
- Budgets: 360, 120; YAML 120, 80, 50.
- Prove: `python3 -I skills/channel-publishing/checks/facts_check.py --today 2000-01-01 skills/telemetry-quality-reference/references/facts.md`;
  every TEL-PIPE block run over `templates/collector/` prints nothing; if
  `otelcol-contrib` 0.166.0 is available, `otelcol-contrib validate --config`
  on each template (else `did not run:`).

### P09 tqr-build-tools

- Files: `build-tools.md`.
- Sources: build-tools 19-228, 251-263.
- Rows: TEL-BUILD-01..08, TEL-BZL-01..06, TEL-CARGO-01..03, TEL-GRADLE-01..04,
  TEL-MVN-01..03, TEL-CMK-01..03, TEL-NIX-01..03. TEL-BUILD-06 and the
  `BLD-3` row: three values `hit`, `miss`, `uncacheable`, 72 series; drop
  "pending BLD-3, B4".
- Budget: 450 (Contents line required).
- Lift: the event-to-signal mapping table stays one table per tool; reference
  converters in `R/telemetry-build-tools/scratch/` are not shipped.

### P10 tqr-use-cases

- Files: `use-cases.md`, `services-and-libraries.md`, `desktop-and-agents.md`,
  `checks/use-cases-lint.sh`, `checks/fixtures/use-cases/`.
- Sources: use-cases 39-162, 163-354 (script), 355-376, 395-407.
- Rows: TEL-TEST-01, 02 (name TEL-TEST-03 retired, on a line containing "is
  retired, not reused"), TEL-SVC-01..10 (TEL-SVC-03 absorbs TEL-PIPE-13's text
  without naming TEL-PIPE-13), TEL-LIB-01..06, TEL-DESK-01..06,
  TEL-AGENT-01..07 (AGENT-01 owns the GenAI tag pin).
- Scrub the lint (use-cases 186-354): drop the `':!.agents/research/*'`
  pathspec exclusion; replace the `(ocx|grim)` regexes with a `TOOL_RE`
  variable (default `example`) set at the top; no fleet path or name in any
  function, comment or fixture.
- Budgets: 140, 260, 260; script 220.
- Prove: `bash checks/use-cases-lint.sh v_selftest`.

### P11 analysis-metrics-queries

- Files: `skills/telemetry-quality-reference/metrics.md`,
  `skills/telemetry-quality-reference/metric-sets.md`,
  `skills/telemetry-dashboards-reference/queries.md`,
  `skills/telemetry-dashboards-reference/queries/` (all files),
  `skills/telemetry-dashboards-reference/checks/run_recipes.py`,
  `skills/telemetry-dashboards-reference/checks/fixtures/recipes/`,
  `ocx.toml`, `ocx.lock` (the `duckdb` pin only).
- Sources: analysis 21-106, 158-415, 488-518 (rows for queries, metric-sets,
  report), 533-546; `$S/query-recipes/`, `$S/metric-sets/`. `metric-sets.md`
  carries the `Use case | Metric table | Dashboard` index of A.2 (dashboard
  names from A.4).
- Rows: TEL-MET-01..10 (TEL-MET-03's `delta_to_cumulative` clause MUST;
  TEL-MET-09 cites TEL-AGENT-01), TEL-QRY-01..11.
- C2 vocabulary (apply everywhere, P13 applies the same): metric
  `<ns>.command.duration` with `<ns>.command.name` and `error.type`; version
  from promoted `service.version`; `<ns>.build.warmth`;
  `<ns>.job.last_success.timestamp`; no `os` or caller split on metrics (C3);
  no attempt dimension (C4). Recipes: replace hard-coded `data/*.jsonl` with a
  variable, rename `x.*` placeholders to TEL-CI-06 names, mark Q04 and Q08
  optional, `rotation.max_megabytes: 64` in `fixture/collector.yaml`; drop the
  hard-coded interpreter and venv paths (`run-duck.sh`, `runq.py`);
  `run_recipes.py` diffs each output below its header against `expected/`.
- Scrub (every shipped file, not only `.md`): `gen.py` (26 fleet hits:
  `sh.ocx.`, `OCX_`, `ocx_`, the fleet command lines such as `package pull`),
  `manifest.csv`, `sql/q01`, `q02`, `q03`, `q08`, `q09`, `q10`, `q11`, `q12`
  (q12 has 5), and anything lifted from `lgtm/*.txt` into `queries.md`. The
  fixture's two tools become `example` (prefix `com.example.`, metric prefix
  `example_`) and `sample` (prefix `org.sample.`, metric prefix `sample_`);
  their commands become generic verbs (`build`, `fetch`, `sync`). P13's
  generator uses the same names.
- Tool: pin DuckDB with `ocx add ocx.sh/duckdb/duckdb:<newest 1.x tag in the
  index>` then `ocx lock` (the index carries `ocx.sh/duckdb/duckdb`; promtool,
  pint and Sloth are not in it). Regenerate the fixture (seed 42) and every
  golden with `ocx exec duckdb -- python3 -I checks/run_recipes.py --update …`
(the taskfile's `ocx exec <tool> -- <argv>` form puts the pinned binary on `PATH`), one
  output form (binary, `json` views, CSV with header, first line
  `-- duckdb <version>`). The research goldens are never copied. If the pin
  or the run fails, report P11 blocked on DuckDB: no golden ships unrun.
- Budgets: 220, 220, 300; `run_recipes.py` 160.
- Prove: `run_recipes.py --self-test`; the full run with the pinned DuckDB,
  then a second run that shows an empty diff; ruff on every `.py`; the G.5
  leak scan over `queries/` prints nothing.

### P12 tqr-index

- Files: `rules/telemetry-quality.md`,
  `skills/telemetry-quality-reference/SKILL.md`,
  `skills/telemetry-quality-reference/verification.md`.
- Sources: this plan's B.1, A.2 (file and checks tables); languages 102-148,
  schema 159-170, analysis 56-75 for `verification.md`.
- Rows: none defined; the rule cites MUST IDs only.
- Budgets: 192, 90, 180.
- Reference skill description draft: "Depth files, checks scripts and
  templates behind the telemetry-quality rule, loaded on demand. Use when the
  telemetry-quality rule routes you to a depth file, a check or a template, or
  when a task cites a TEL-CORR, TEL-CI, TEL-USE, TEL-PRIV, TEL-CRASH, TEL-GOV,
  TEL-RUN, TEL-CFG, TEL-ATTR, TEL-SIG, TEL-TIME, TEL-PIPE, TEL-MET, build-tool,
  use-case or language TEL rule ID that the index only summarises. Not for
  dashboards, alerts or queries, which is telemetry-dashboards-reference."
- Prove: once P01 to P11 have landed in the worktree (or against stubs), the
  check-artifacts run of [G.5](#g5-proofs-every-package-runs) on
  `rules/telemetry-quality.md` reports nothing; every routing link resolves.

### P13 dashboards-set

- Files: `rules/telemetry-dashboards.md`, everything under
  `skills/telemetry-dashboards-reference/` except P11's files (`SKILL.md`,
  `dashboards.md`, `alerts.md`, `generator/dashboard_specs.py`,
  `generator/dashboard_emit.py`, `dashboards/`, `alerting/`,
  `slo/`, `checks/dashboard_lint.py`, `checks/burn_lint.py`,
  `checks/verify_dashboards.py`, `checks/pint.hcl`, `checks/pint-online.hcl`,
  `checks/fixtures/dashboards/`, `checks/fixtures/alerts/`,
  `checks/fixtures/gen_otlp.py`).
- Sources: analysis 29-55, 107-157, 158-183, 416-518, 533-546;
  `$S/dashboards-and-alerts/`.
- Rows: TEL-DASH-01..04, 06, 07 (`dashboards.md`; name 05 retired),
  TEL-DASH-08..14 (`alerts.md`).
- Lint fixes (orchestrator decision 4): both lints take files **or
  directories** (a directory is walked: `*.json` for `dashboard_lint.py`,
  `*.rules.yml`/`*.rules.yaml` for `burn_lint.py`; the research scripts take
  files only and raise `IsADirectoryError` on a directory). `dashboard_lint.py`
  accepts a quantile only over `sum` with `by`/`without` containing `le` (the
  `sum(` hole); requires `percentunit` on ratio expressions; applies the
  `$__range` exemption only to stat panels; renumbers findings (research
  `TEL-DASH-1`, `2` to TEL-DASH-03, `3` and `7` to TEL-DASH-02, `4` to
  TEL-DASH-04); gains `--self-test` over `checks/fixtures/dashboards/`.
  `burn_lint.py`: stdlib YAML subset parser (no PyYAML), `runbook_question`
  required beside `summary` (the research accepts either), findings renumbered
  from `TEL-ALERT-1..4` (1 and 2 to TEL-DASH-08, 4 to TEL-DASH-09, 3 to
  TEL-DASH-11), add `--self-test` over `checks/fixtures/alerts/`. `verify_dashboards.py`: URL parameter, PUT with
  `resourceVersion` on 409, `ok N not-ok M`, non-zero when N is 0 or differs
  from the spec count. Fixtures: add a `sum(` without `le` panel, a ratio with a
  non-`percentunit` unit, a fixed `[5m]` beside `$__range` in a time series, a
  rule with `summary` and no `runbook_question`.
- Generator: rename `specs.py` to `dashboard_specs.py`; merge `emit.py` and
  `emit_perses.py` into `dashboard_emit.py` (`--perses` flag), which inserts
  `Path(__file__).resolve().parent` at `sys.path[0]` so `import
  dashboard_specs` works under `python3 -I` (the research `emit.py` fails
  there with `ModuleNotFoundError: No module named 'specs'`). C2 and C3
  renames (see P11), `--namespace` parameter default `example`, SLO panels
  over `slo:*`; add the sixth spec `batch` (A.4); render the six Classic
  dashboards into `dashboards/`; `--check` exits 1 when a committed render
  differs. `slo/example-api.sloth.yml` (renamed from `registry-api`).
- Scrub: every shipped file (JSON renders, rule YAML, fixtures, `gen_otlp.py`,
  pint configs) uses the P11 names (`example`, `sample`, `com.example.`); no
  fleet job names in alert rules.
- Tools: promtool, pint and Sloth are not in the ocx index and not on the host
  (2026-12-04). Gate steps 3 to 5 and the Sloth regenerate are listed
  `did not run:` in this change; the rule's Severity paragraph and
  `alerts.md` "Dates and Versions" say the shipped rule files were checked by
  `burn_lint.py` only, not by promtool or pint, as of 2026-12-04.
- Reference skill description draft: "Dashboard generator, alert rules, SLO
  spec, query recipes and lint scripts behind the telemetry-dashboards rule,
  loaded on demand. Use when the telemetry-dashboards rule routes you here, when
  a task cites a TEL-DASH or TEL-QRY rule ID, or when you need the shipped
  dashboard spec, recording and alert rules, DuckDB recipes or their fixture.
  Not for what to measure, which is the metrics files of
  telemetry-quality-reference."
- Budgets: rule 130 (with `Contents:`), SKILL 90, 260, 240; scripts 200, 220, 220.
- Prove: three `--self-test`s (`dashboard_lint.py`, `burn_lint.py`,
  `verify_dashboards.py`); `dashboard_lint.py` and `burn_lint.py` on the
  shipped `dashboards/` and `alerting/` **directories** print nothing;
  `python3 -I generator/dashboard_emit.py --check` and `python3
  generator/dashboard_emit.py --check` both exit 0; with tools present,
  promtool check and test, pint on rules and on the seeded fixture (must
  fail), Sloth regenerate; otherwise `did not run:`.

### P14 correlate-skill

- Files: `skills/telemetry-correlate/` (all: `SKILL.md`, `templates/`,
  `checks/derive_ids.py`, `checks/fixtures/derive_ids/`).
- Sources: this plan C.2; correlation 54-92, 118-138; pipeline TEL-PIPE-15..18;
  `R/telemetry-correlation/scratch/ci-run-identity/ci-trace-context.sh`,
  `R/telemetry-correlation/scratch/ci-systems-and-probes/derive.sh`,
  `R/telemetry-pipeline/scratch/collector-and-backends/exp/close-run.sh`.
- Scrub: templates, `derive_ids.py` and `vectors.json` carry no fleet name
  (the `ci-run-identity` scratch has 3 hits, `collector-and-backends` 5).
- Vectors: fetch the githubreceiver test vectors at the contrib version pinned
  in facts (0.166.0) and record URL and fetch date in `vectors.json`.
- Budgets: SKILL 260; templates 120, 60, 80; script 200.
- Prove: `derive_ids.py --self-test`; `derive_ids.py --check-script
  templates/ci-trace-context.sh` with two env sets; shellcheck-clean templates
  if shellcheck is present.

### P15 workflow-skills

- Files: `skills/telemetry-instrument/SKILL.md`,
  `skills/telemetry-analyze/SKILL.md`, `skills/telemetry-review/SKILL.md`.
- Sources: this plan C.1, C.3, C.4; usage 409-430 (review checklist; item 7
  becomes "the usage record has no trace context; the invocation id is
  `service.instance.id` and the dedup key", never "run id"); every
  consolidation's AI-agent failure modes for the review's "what agents get
  wrong" list (cite IDs, do not restate rows). The review copies the 21
  Non-Negotiables of B.1 as they stand after P12.
- Budgets: 260, 220, 400.
- Prove: the [G.5](#g5-proofs-every-package-runs) check-artifacts run on the
  three skill directories; description length and "Use when" present.

### P16 integrate (kind `integrate`, runs after P01 to P15)

- Files: `publish.toml`, `taskfile.yml`, `ruff.toml`,
  `.github/workflows/python.yml`,
  `bundles/telemetry-essentials.toml`, `assets/glyphs/telemetry.svg`,
  `assets/lore-telemetry.svg`, `docs/telemetry-*.md` (nine pages), and the
  existing-artifact edits of A.7: `skills/rust-quality-reference/docs-and-tracing.md`,
  `skills/csharp-quality-reference/observability.md`,
  `skills/go-quality-reference/observability.md`,
  `skills/python-quality-reference/observability.md`,
  `skills/typescript-quality-reference/observability.md`,
  `skills/marketing-measurement/SKILL.md`,
  `skills/marketing-measurement/references/collection.md`,
  `skills/marketing-measurement/references/reporting.md`. Not `ocx.toml` or
  `ocx.lock` (P11 owns the DuckDB pin).
- Sources: this plan A.6, A.7, B.3, B.4, F.2; runtime 242-256; schema 383-412;
  languages 687-722, 750.
- Also: cross-package consistency sweep (every ID cited resolves; no fact in
  two files; Terms used identically; retired IDs named once), and fixing what
  the sweep finds in any telemetry file.
- Prove: `ocx exec task -- task ci`; `grim publish --dry-run` when `grim` is on
  `PATH` (else `did not run:`), which also proves the four workflow-skill
  descriptions parse as real YAML; the leak scan and run-id scan of
  [F.2](#f2-taskfile-additions) print nothing.

## F Validation plan

### F.1 Gates

| Command | Proves |
|---|---|
| `ocx exec task -- task ci` | ruff lint and format, unit tests, the validator self-test, every `artifacts` step (old and new) |
| `python3 -I .claude/skills/research-lang/scripts/check-artifacts.py $FORBID rules/telemetry-quality.md rules/telemetry-dashboards.md skills/telemetry-instrument skills/telemetry-correlate skills/telemetry-analyze skills/telemetry-review` | the telemetry set's structure (a rule path covers its `-reference` skill) |
| the four existing-artifact steps already in `artifacts` (rust/python, csharp, go, marketing) | the revised rows still pass their own sets |
| `for s in skills/telemetry-quality-reference/checks/*.py skills/telemetry-dashboards-reference/checks/*.py skills/telemetry-correlate/checks/*.py; do python3 -I "$s" --self-test; done` | every Python check |
| `sh skills/telemetry-quality-reference/checks/telemetry-lint.sh --self-test`; `bash skills/telemetry-quality-reference/checks/use-cases-lint.sh v_selftest` | the two lint scripts |
| `python3 -I skills/telemetry-dashboards-reference/generator/dashboard_emit.py --check` | committed dashboards match the spec, under `-I` |
| `ocx exec duckdb -- python3 -I skills/telemetry-dashboards-reference/checks/run_recipes.py skills/telemetry-dashboards-reference/queries` | recipes still produce the goldens with the pinned DuckDB |
| `python3 -I skills/channel-publishing/checks/facts_check.py --today 2000-01-01 skills/*/references/facts.md` | facts grammar (already in `artifacts`) |
| the leak scan of F.2 over every shipped telemetry file (`rules/telemetry-*`, `skills/telemetry-*`, `bundles/telemetry-*`, `docs/telemetry-*`, every file type) prints nothing | no fleet name ships in `.py`, `.sh`, `.sql`, `.yaml`, `.json`, `.csv` or `.txt`, which `--forbid` does not read |
| the run-id scan of F.2 prints nothing | "run id" only ever means the CI run |
| `ocx exec task -- task telemetry:tools` (local, not `ci`) | promtool, pint, Sloth and DuckDB rows |
| `grim publish --dry-run` (local) | every entry builds |

`$FORBID` is: `--forbid '/home/mherwig' --forbid '.agents/research' --forbid
'research-lang/exemplars' --forbid 'ocx.sh' --forbid 'grimoire.rs' --forbid
'grimoire-rs/' --forbid 'ocx-sh/ocx' --forbid 'ocx-sh/website' --forbid
'@ocx-sh/' --forbid 'grim-gui' --forbid 'sh.ocx' --forbid 'OCX_' --forbid
'GRIM_' --forbid 'ocx_' --forbid 'grim_' --forbid 'bep_to_otlp' --forbid
'ocx-mirror' --forbid 'indexbot'`.

### F.2 `taskfile.yml` additions

In `artifacts`, after the UX/marketing steps:

```yaml
      # The telemetry set is checked WITHOUT a root, for the CSS and UX reason:
      # telemetry-quality globs telemetry paths, CI files and two build-tool
      # files, and no single tree carries Jenkins, Buildkite, Azure, CircleCI,
      # Maven and Bazel at once. Glob liveness was measured in the held-out
      # round instead (see docs/telemetry-quality.md). --forbid keeps workstation
      # paths, the research corpus and the adopting tools' names out.
      - "{{.PY}} .claude/skills/research-lang/scripts/check-artifacts.py <FORBID list> rules/telemetry-quality.md rules/telemetry-dashboards.md skills/telemetry-instrument skills/telemetry-correlate skills/telemetry-analyze skills/telemetry-review"
      - |
        for s in skills/telemetry-quality-reference/checks/*.py skills/telemetry-dashboards-reference/checks/*.py skills/telemetry-correlate/checks/*.py; do
          {{.PY}} -I "$s" --self-test || exit 1
        done
      - "sh skills/telemetry-quality-reference/checks/telemetry-lint.sh --self-test"
      - "bash skills/telemetry-quality-reference/checks/use-cases-lint.sh v_selftest"
      - "{{.PY}} -I skills/telemetry-dashboards-reference/generator/dashboard_emit.py --check"
      - "ocx exec duckdb -- {{.PY}} -I skills/telemetry-dashboards-reference/checks/run_recipes.py skills/telemetry-dashboards-reference/queries"
      # Leak scan over EVERY shipped telemetry file: check-artifacts --forbid
      # reads only .md, and the lifted scripts, SQL, YAML and fixtures carried
      # fleet names in research (including regex-escaped forms no literal
      # catches). The "!" turns "grep found something" into a failure.
      - |
        ! git ls-files -z --cached --others --exclude-standard -- 'rules/telemetry-*' 'skills/telemetry-*' 'bundles/telemetry-*' 'docs/telemetry-*' \
          | xargs -0 -r grep -n -H -F -e ocx.sh -e grimoire.rs -e grimoire-rs -e ocx-sh/ocx -e sh.ocx -e OCX_ -e GRIM_ -e ocx_ -e grim_ -e grim.command -e .agents/research -e /home/ -e mherwig -e bep_to_otlp -e ocx-mirror -e indexbot --
      - |
        ! git ls-files -z --cached --others --exclude-standard -- 'rules/telemetry-*' 'skills/telemetry-*' 'bundles/telemetry-*' 'docs/telemetry-*' \
          | xargs -0 -r grep -n -H -E -e 'sh\\+\.ocx' -e '(ocx|grim)\\?\|' -e '(^|[^-/a-z])ocx([^-a-z]|$)' --
      # "run id" is the CI run (cicd.pipeline.run.id); the per-process id is
      # the invocation id. A hit on a line with no CI word is the old sense.
      - |
        ! git ls-files -z --cached --others --exclude-standard -- 'rules/telemetry-*' 'skills/telemetry-*' 'docs/telemetry-*' \
          | xargs -0 -r grep -n -H -i -F -e 'run id' -e 'run_id' -- \
          | grep -v -i -E 'CI|cicd|pipeline|workflow|attempt|rerun|GitHub|GitLab|Buildkite|CircleCI|Azure|Jenkins|bug-report field'
```

(the FORBID list written out literally, as the UX step does; P16 proves each
scan red on a planted file before trusting its green). New task outside `ci`
and `verify`:

```yaml
  telemetry:tools:
    desc: Run the telemetry rows that need promtool, pint or sloth (not part of ci; none is in the ocx index as of 2026-12-04)
    cmds:
      - command -v promtool && command -v pint && command -v sloth
      - ... promtool check rules, promtool test rules, pint on rules and on the seeded fixture (expect failure), sloth generate and diff
```

### F.3 Held-out round

Clone fresh, shallow, read-only to
`~/.cache/research-lang/exemplars/telemetry-heldout/<owner>__<repo>` (none was
used in research; verify each exists and is public at clone time; replace a
missing one with a same-language repo that emits telemetry):

| # | Repository | Language | Why |
|---|---|---|---|
| 1 | `meilisearch/meilisearch` | Rust | service with opt-out product analytics |
| 2 | `hashicorp/terraform` | Go | CLI with an update checkpoint and OTel tracing via `OTEL_TRACES_EXPORTER` |
| 3 | `huggingface/huggingface_hub` | Python | library and CLI with usage telemetry and a disable variable |
| 4 | `withastro/astro` | TypeScript | CLI usage telemetry with an opt-out |
| 5 | `PowerShell/PowerShell` | C# and PowerShell | telemetry opt-out variable, ps1 scripts |
| 6 | `open-telemetry/opentelemetry-demo` | polyglot | services in many languages, Collector configs, Grafana dashboards, Prometheus rules |
| 7 | `microsoft/vcpkg-tool` | C++ | CLI metrics with an opt-out |
| 8 | `continuedev/continue` | TypeScript | VS Code extension and AI agent telemetry |

Procedure: (1) run every verification block of every depth file and both lint
scripts over each clone (`git -C`, never `cd`; blocks run from the clone root
in a subshell started by absolute path); (2) record hit counts per row per repo
and classify each hit true or false positive by reading it; (3) a MUST row with
a false positive gets a narrower pattern (re-proved red/green) or drops to
SHOULD with the reason; (4) run `check-artifacts.py --root <clone>` for both
rules and record which globs match in which clone: every glob matches in at
least one clone or is named with its reason in the taskfile comment; also
count the paths each glob matches in one public repository that emits no
telemetry (a booking or travel app, so `hotel` paths exist) and record that
false-positive count beside the recall numbers in `docs/telemetry-quality.md`;
(5) where
a tool builds in minutes (`huggingface_hub`, `astro`), run `exit_budget.py` and
`optout_matrix.py` against it; (6) run every block once with busybox `grep`,
`xargs` and `awk` first on `PATH` and record any cell that differs; (7) write
results to `R/telemetry-heldout.md` (research, never published) and delete the
clones when the program lands.

### F.4 Trigger evals and literal runs

- Each workflow skill: every should-trigger and should-not-trigger prompt of
  [C](#c-workflow-skills) (instrument has six should-not, including the
  marketing-measurement, docs-instrument and go-diagnose collisions), in a fresh session, on the sonnet and
  haiku tiers. A miss on a should-trigger prompt rewrites the description; a
  should-not firing narrows it.
- Each rule: open a covered file in a fresh session and confirm the rule is in
  context: `src/telemetry/mod.rs`, `.github/workflows/ci.yml`,
  `otel-collector.yaml`, `dashboards/cli-usage.json`, `alerting/alerts.rules.yml`.
  Open `src/main.rs` with OTel code to document the known miss (and confirm
  the language-set pointer of decision 2d is reachable). Open
  `src/pages/hotel.tsx` and `db/queries/users.sql` and confirm neither rule
  loads.
- Baseline without the artifacts: the instrument should-trigger prompts on a
  toy Rust CLI and a toy Python CLI. Record what the model does by default
  (expected from research: simple processor, `OTEL_SDK_DISABLED=1`, arming on an
  endpoint, `force_flush` at exit). A rule that the baseline already gets right
  is a deletion candidate.
- Literal skill runs (transcripts kept under `R/telemetry-heldout/`): instrument
  the toy Python CLI end to end and run its Gate; correlate a toy two-job GitHub
  workflow statically (`derive_ids.py --check-script`, continuity check on a toy
  wrapper); analyze the recipes fixture (recipes, dashboards render and lint,
  promtool tests when present); review the telemetry module of one held-out repo
  and refute every finding.

## G Conventions every author follows

### G.1 Files and frontmatter

- Depth files carry `title` and `summary` frontmatter and no `paths`, like
  `skills/ux-quality-reference/states.md`. Each opens with one paragraph saying
  what it owns and which sibling file owns the neighbouring topic, then
  `Contents:`, then "Dates and Versions" (read date 2026-12-04, source and source
  date, rows, re-check interval), then the row tables grouped by the check that
  catches them, then "What agents get wrong here" (cites IDs only).
- Depth files never link to other depth files (cite the ID instead). They link
  to `checks/` and `templates/` of the same skill only.
- Published files never name the adopting fleet, **whatever their type**
  (`.md`, `.py`, `.sh`, `.ps1`, `.sql`, `.yaml`, `.json`, `.csv`, `.txt`,
  `.hcl`, fixtures included): no tool names, no `sh.ocx.` (nor its regex-escaped
  form `sh\\.ocx\\.`), no `OCX_`/`GRIM_` variables, no `ocx_`/`grim_` metric
  or label prefixes, no `(ocx|grim)` alternations, no `.agents/research`
  pathspecs, no repository paths, no ADR names. Use `com.example.` for the
  reverse domain, `TOOL` and `TOOL_TELEMETRY` for the tool and its variable
  in prose; in data and fixtures the tools are `example` (`com.example.`,
  `example_`) and `sample` (`org.sample.`, `sample_`).
- Frontmatter: no `: ` and no ` #` inside an unquoted scalar (`description`,
  `summary`, `title`); use ` - `, a comma or parentheses. check-artifacts'
  fallback parser accepts it, real YAML (and `grim build`, exit 65) does not.
- Python: 3.11 stdlib only, in every shipped `.py` (checks, generator,
  recipes runner, fixture generators). A research source that imports
  `duckdb`, `yaml` or any other third-party module is ported, not copied.

### G.2 Rows

- Five columns: `| ID | Rule | Rationale | Verification | Severity |`. One
  imperative rule; rationale names the failure; severity from the research
  unless this plan changes it. A command containing `|` never sits in a cell:
  fenced `sh` block labelled `# TEL-XXX-NN` right under the table, cell says
  `see block TEL-XXX-NN`.
- Version-specific facts carry their date (`as of 2026-12`). A claim the
  research marks UNVERIFIED says "UNVERIFIED (2026-12-04)" and is never the
  support of a MUST. Windows and macOS behaviour is "not measured".
- Terms: run id (the CI run), attempt, invocation id (`service.instance.id`),
  installation id. Never "run id" for the per-process id.

### G.3 Verification cells

The portable dialect of rule-distillation (Verification Commands): file lists
from `git ls-files -z --cached --others --exclude-standard -- ':(glob)…'`, then
`xargs -0 -r grep` with portable options only (`-E -F -e -H -n -l -L -c -o -q
-s -v -w -x -i --`), `-H` when output is parsed, no `-r`, `-P`, `--include`,
no `rg`, no `$(…)`, no backticks, no angle-bracket placeholders in a command,
pass is empty stdout, a canary where the scope may be empty, multi-line or
"has A lacks B" logic through `checks/file_gate.awk` (`HAS`, `LACKS` from the
environment) or a named function of `telemetry-lint.sh`. Research commands
that used `while read` loops, `cut -d:` or unquoted pathspecs are rewritten
into this form. Watch every block go red on a planted file and green on its
clean twin, in the session scratchpad, before shipping it.

### G.4 The local OTLP sink

Each Python check that receives OTLP carries its own sink, about 25 lines:
`http.server.ThreadingHTTPServer` on `127.0.0.1` port 0, a handler that counts
connections, stores each request body (gzip decoded when
`Content-Encoding: gzip`) and answers `200` with `{}`; a black-hole variant is a
plain `socket` that accepts and never reads. Ports above 30000 are never
assumed; the bound port is passed to the tool through
`OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:PORT`.

### G.5 Proofs every package runs

1. Its own self-tests (listed per package).
2. `ocx exec ruff -- ruff check <its .py files>` and
   `ocx exec ruff -- ruff format --check <its .py files>`.
3. Structure: copy its files into a scratch skill directory under the session
   scratchpad named `telemetry-quality-reference` (or the right skill name)
   and **generate** a stub `SKILL.md` there: the frontmatter below, a `# stub`
   heading, then one `- [<path>](<path>)` line for every file copied in
   (each `.md`, and each file under `checks/` and `templates/`), paths
   relative to the stub. Then run check-artifacts with `$FORBID` on it:

   ```markdown
   ---
   name: telemetry-quality-reference
   description: Stub for a package proof. Use when proving one work package of the telemetry set.
   license: Apache-2.0
   metadata:
     summary: stub
     keywords: stub
     claude.user-invocable: "false"
   ---

   # stub

   - [correlation.md](correlation.md)
   - [checks/carrier_continuity.py](checks/carrier_continuity.py)
   ```

   (the two link lines are P01's; each package writes its own). The stub run
   must report nothing except "cites TEL-…, which no rule table defines" for a
   family another package owns; fix every other finding.
4. The leak scan of [F.2](#f2-taskfile-additions), run with the package's own
   paths in place of the four pathspecs, prints nothing.
5. No `cd` in any shell command; absolute paths; `git -C`; no `sed -i`; edit
   with the editor tools; no commits, pushes or pull requests.

## Review log

Two reviewers, 2026-12-04; every finding checked against the files.

| # | Finding | Verdict | Where fixed |
|---|---|---|---|
| 1 | `: ` in the four description drafts breaks real YAML | accepted | C intro, C.1 to C.4 drafts rewritten (no `: `), G.1 line |
| 2 | fleet names in shipped non-`.md` files; `--forbid` reads `.md` only | accepted (verified: `gen.py` 26 hit lines, q01 to q12, `manifest.csv`, schema-lint `PREFIX` escaped form, use-cases lint pathspec and `(ocx\|grim)`) | decision 3, G.1, F.1, F.2 leak scans, G.5 step 4, scrub lines in P01, P02, P04, P08, P10, P11, P13, P14 |
| 3 | goldens from the Python API, tools absent and unpinned | accepted in part: DuckDB is in the ocx index, so P11 pins it and regenerates goldens in one form; promtool, pint and Sloth are not, so their rows are `did not run:` and stated in the shipped text | A.4 goldens and `run_recipes.py` rows, P11 (owns `ocx.toml`, `ocx.lock`), P13 Tools, F.1, F.2 |
| 4 | lift paths missing `exp/` | accepted | A.2 gateway row, C.2 ships, P08, P14 |
| 5 | `python.yml` never runs on a telemetry-only edit | accepted | A.6 row, P16 files |
| 6 | generator fails under `python3 -I` | accepted (reproduced: `import json, os, specs`) | A.4 generator row, P13 Generator and Prove, F.1, F.2 |
| 7 | lints take files only; `TEL-ALERT-*` names; no `dashboard_lint --self-test` | accepted | A.4 lint rows, P13 lint fixes and Prove, B.2 Gate comments |
| 8 | `duckdb` imports in `count.py`, `static_report.py` | accepted; `static_report.py` dropped, replaced by a `duckdb -html` command in `queries.md` | A.2 `count_check.py`, A.4 `queries.md`, P03, P11 files, G.1 Python line |
| 9 | stub `SKILL.md` red by construction | accepted | G.5 step 3 (generated stub) |
| 10 | B.2 lacks `Contents:`; dashboards rule routes into the quality reference without requiring it | accepted | B.2 frontmatter and body, P13 budgets |
| 11 | no glob matches `generator/specs.py` | accepted; renamed `dashboard_specs.py`, `dashboard_emit.py` | A.4, B.2 justification, C.3, P13 |
| 12 | `refresh_days` "30 or 180" vs 38/23/18 rows at 30/90/180 | accepted (counted) | A.2 facts row, P08 |
| 13 | `v_attr_22` survives; merged rows naming retired IDs fail check-artifacts | accepted (`RETIRED_RE` checked) | D paragraph, P01, P02, P04, P08, P10 |
| 14 | name globs without the distillation's pointer fallback | accepted; pointers in five language observability files, two more patch bumps | decision 2d, A.7 rows, P16 files |
| 15 | reviewer's own `cd` calls | no plan change | none |
| 16 | duplicate of 2 | accepted | as 2 |
| 17 | `**/queries/**/*.sql` loads on sqlc, Rails, dbt | accepted; bound to `**/telemetry*/queries/**/*.sql` | B.2 frontmatter and justification, F.4 |
| 18 | `*otel*` matches `hotel`, `motel` | accepted; left-bounded globs, measured 35 of 35 kept | decision 1 and 2, B.1 frontmatter and glob table, F.3, F.4 |
| 19 | trigger collisions with marketing-measurement, docs-instrument, go-diagnose | accepted | C.1, C.3 drafts and evals, F.4 |
| 20 | per-process "run id" left at usage 152, 370, 419, 537 | accepted (lines confirmed) | D paragraph, P02, P15, F.2 run-id scan |
| 21 | UNVERIFIED clauses in TEL-CORR-04, TEL-CI-05 | accepted (correlation 106, 126) | D paragraph, P01 |
| 22 | duplicate of 8 | accepted | as 8 |
| 23 | duplicate of 4 | accepted | as 4 |
| 24 | no dashboard for batch, library, desktop, test run | accepted in part: a sixth `batch` dashboard and a Dashboard column in `metric-sets.md` with reasons for the rest; rejected for the use-cases decision table (one fact, one file: the column lives in `metric-sets.md`) | A.4 dashboards rows, A.2 `metric-sets.md`, P11, P13 |
| 25 | Non-Negotiables 16, 17, 19 generic; row 20 a grab bag | accepted (failure-mode ID lists checked); TEL-SVC-05 rejected for the table because it is SHOULD | B.1 rows 16 to 21 and routing rows, decision 1 budget, C.4, P12, P15 |
| 26 | duplicate of 10 | accepted | as 10 |
