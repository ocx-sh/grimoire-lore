---
title: Fleet telemetry inventory (existing telemetry in ocx-sh/* and grimoire-rs/*)
agent: telemetry-audit worker (read-only measurement pass)
model: claude-sonnet-5-5
date: 2026-12-04
scope: 20 repositories, 15 under /home/mherwig/dev/ocx-sh and 5 under /home/mherwig/dev/grimoire-rs. Source trees as checked out on 2026-12-04 (ocx main @ e0cf652d, grimoire main @ 72d3fce1 = v0.17.0). Skipped dirs .agents, worktrees, node_modules, target, vendor, .venv, .vscode-test, bazel-*, dist, coverage, out, external (vendored).
method: |
  All counts come from one helper, `gg.sh <repo> <ERE> [--include=...]`, which runs
  `grep -rnE --exclude-dir={node_modules,target,.git,worktrees,.vscode-test,vendor,.venv,bazel-*,dist,coverage,out,.agents,external} --exclude={*.lock,package-lock.json,bun.lock,pnpm-lock.yaml,*.min.js,*.cdx.json,lcov.info} -e <ERE> <repo>`.
  Each command is repeated inline next to its result. "non-test" means `grep -v -E '/tests?/|tests\.rs|_tests?\.rs'`; inline `#[cfg(test)]` modules are NOT removed, so counts are upper bounds.
  Resolved versions come from `awk '/^name = "<crate>"/{n=$3;getline;print n,$3}' <repo>/Cargo.lock`.
  Counts are call sites (lines), not runtime events. Nothing was executed; no network was used.
---

# Fleet telemetry inventory

## Verdict on the hypothesis

Hypothesis: "the fleet has structured logging to stderr but no exported telemetry, no cross-process correlation, and no usage analytics."

| Clause | Verdict | Evidence (details below) |
|---|---|---|
| structured logging to stderr | Half true. Text logging to stderr yes; "structured" mostly no | 0 JSON log formatters; ~20 of 811 ocx and ~40 of 513 grim log call sites carry fields (rough regex) |
| no exported telemetry | **False.** Three exporters exist | ocx usage export (OTLP/HTTP logs, opt-in), grim usage export (OTLP/HTTP logs, opt-in), CI test and build timings to `https://otel.ocx.sh` (OTLP traces, on in 7 repos' CI) |
| no cross-process correlation | **Mostly true for trace context, false for run identity** | 0 `TRACEPARENT`/`tracestate` reads or writes in any code or doc outside one ADR that rejects them; but `cicd.pipeline.run.id`, `process.parent.pid`, `ocx.ci.run_id`, `ci.run_url`, an installation UUID and a record sink forwarded through child processes all exist |
| no usage analytics | **False for CLIs, true for sites** | ocx and grim both ship opt-in usage telemetry; 0 web analytics scripts found; two privacy pages state "no analytics" |

## Headline numbers

| Measure | Value |
|---|---|
| Repos audited | 20 |
| Repos with any OTel dependency in a manifest | 2 (ocx, grimoire); 2 more reference `opentelemetry-proto` only as a Python test dep (`ocx-sh/ocx/test/pyproject.toml:104`, `grimoire-rs/grimoire/test/pyproject.toml:28`) |
| Repos with any logging crate beyond println | 3 Rust (ocx, ocx-mirror, grimoire) + 1 Python SDK using stdlib `logging` (ocx-mirror-sdk, 5 src files) |
| Repos with sentry, posthog, prometheus, pino, winston, structlog, loguru, Serilog, slog, any crash reporter | **0** (manifest scan, below) |
| `#[instrument]` uses in the whole fleet | **0** |
| Span creations in the whole fleet | 3 (ocx 1, grimoire 2) |
| `tracing-opentelemetry` / tracing-to-OTel bridge | 0 |
| Network exporters in product code | 2 (ocx, grim), both opt-in, both one OTLP/HTTP logs request per command |
| Network exporters in CI | 1 collector (`otel.ocx.sh`), 3 producers (junit2otlp, `bep_to_otlp.py`, template setup action) |
| `TRACEPARENT` / `tracestate` / baggage in code | 0 |
| Panic hooks | 1 (grimoire `telemetry.rs:339`, suppresses only telemetry-task panics; it is not a crash reporter) |
| C# files in the fleet | 0 (the C# SDK named in the brief does not exist in these 20 repos) |

## 1. Logging, tracing, metrics dependencies and call sites

### Rust

| Repo | Deps (Cargo.toml line) | Resolved (Cargo.lock) |
|---|---|---|
| ocx | `log 0.4` (`Cargo.toml:131`), `tracing 0.1.44` (`:132`), `tracing-subscriber 0.3.23` with env-filter,std,fmt,json,registry,tracing-log (`:133`); `opentelemetry`, `opentelemetry_sdk`, `opentelemetry-otlp`, `opentelemetry-http` all `=0.33.1`, default-features off, logs only (`:325-331`) | log 0.4.34, tracing 0.1.44, tracing-subscriber 0.3.23, tracing-log 0.2.0, opentelemetry* 0.33.1 |
| ocx-mirror | `tracing 0.1.44` (`Cargo.toml:151`), `tracing-subscriber 0.3.23` same features (`:159`), `log 0.4` (`:166`); no OTel | log 0.4.32, tracing 0.1.44 |
| grimoire (grim) | `tracing 0.1.44` (`Cargo.toml:36`), `tracing-subscriber 0.3.23` env-filter,std,fmt,json,registry (`:37-43`); OTel 4 crates `=0.33.1` logs-only (`:132-135`); `uuid` v4 for installation id | tracing 0.1.44, tracing-log 0.2.0, opentelemetry* 0.33.1, log 0.4.35 (transitive) |
| grim-mirror | none direct; `grim-sdk` git dep pinned `82f4982` (`Cargo.toml`) | log 0.4.35 (transitive) |
| grim-gui | none direct; Tauri `=2.12.5` (`src-tauri/Cargo.toml`) | log 0.4.35, tracing 0.1.44 (transitive via Tauri) |
| ocx-dist | none (`Cargo.toml` has no logging dep) | none |

Call sites, command per row, run in each repo root (`gg.sh <repo> '<ERE>' --include='*.rs' | grep -v -E '/tests?/|tests\.rs|_tests?\.rs' | wc -l`):

| Repo | `log::` macros | `tracing::` macros | bare `debug!(`-style | `#[instrument]` | span macros | `println!`/`eprintln!` (all, incl. tests) |
|---|---|---|---|---|---|---|
| ocx | 704 (trace 32, debug 363, info 46, warn 248, error 18) | 107 (trace 4, debug 73, info 4, warn 22, error 4) | 8 | 0 | 1 | 141 |
| ocx-mirror | 83 (debug 21, info 26, warn 31, error 5) | 35 (debug 9, info 16, warn 7, error 3) | 0 | 0 | 0 | 57 |
| grimoire | 0 | 513 (trace 1, debug 103, info 15, warn 381, error 14) | 0 | 0 | 4 hits, 2 production | 10 |
| grim-mirror | 0 | 0 | 0 | 0 | 0 | 8 |
| grim-gui | 0 | 0 | 0 | 0 | 0 | 3 |
| ocx-dist | 0 | 0 | 0 | 0 | 0 | 1 |

Observations with citations:
- ocx logs mostly through the `log` facade (704 vs 107 `tracing`), bridged by `LogTracer` via tracing-subscriber's `tracing-log` feature (`ocx/Cargo.toml:123-133` comment). grim uses `tracing` directly. Two facades, one subscriber.
- Span sites: `ocx-sh/ocx/crates/ocx_package_manager/src/tasks/pull.rs:106` (`info_span!("Pulling", count)`, exists to drive progress bars, indicatif feature); grim `src/install/settings_writer.rs:127` and `:165` (`debug_span!("settings_write", file = %path.display())`). No other spans. The "span" lines at `grimoire/src/oci/text.rs:218` and `settings_writer.rs:1258` are tests.
- Structured fields are rare. Rough regex for a macro line carrying `target:` or `key = value`: ocx 20 of 811, grim 40 of 513, ocx-mirror 1 of 118. Command: `gg.sh <repo> '\b(log|tracing)::(trace|debug|info|warn|error)!\([^"]*(target:|[a-z_]+ ?= ?[%?a-z])' --include='*.rs'`. Treat as an order of magnitude.
- No JSON log output is wired. `tracing-subscriber` is compiled with the `json` feature in all three binaries, but `gg.sh ocx-sh/ocx/crates/ocx_cli/src/tracing_init 'json|Json'` returned 0 hits, and grim's `init_tracing` (`grimoire/src/main.rs:426-465`) installs one `fmt::layer()` over stderr. The word "json" in these CLIs always refers to the `--format json` report on stdout.
- Level and filter env vars: ocx `OCX_LOG_CONSOLE` then `OCX_LOG` (retired alias, `ocx_env/src/retired.rs:93`) then `RUST_LOG`, default info; ocx-mirror copies the cascade (`ocx-mirror/src/tracing_init.rs:11-13`, "a contract shared with ocx"); ocx now documents `OCX_LOG_LEVEL` (`ocx_env/src/vars.rs:351`) and `OCX_LOG_CONSOLE` (`:353`); grim `GRIM_LOG` (`grimoire/src/main.rs:179,426`), default `warn` (`main.rs:412`).

### Python

Command: `gg.sh <repo> '^\s*(import logging|from logging|logging\.(getLogger|basicConfig|debug|info|warning|error))' --include='*.py'`

| Repo | stdlib `logging` lines | structlog/loguru | `print(` lines |
|---|---|---|---|
| ocx-mirror-sdk | 8 (`src/ocx_mirror_sdk/_pipeline.py:13`, `github/_router.py:8`, `github/_graphql.py:13`, `github/_rest.py:21`, `gitlab/_rest.py:19`, plus tests and one example) | 0 | 7 |
| conventions | 0 | 0 | 162 |
| indexbot | 0 | 0 | 36 |
| ocx/test, grimoire/test, index/bot-tools, ocx-mirror/test | 0 | 0 | 90, 51, 0, 1 |

`ocx-mirror-sdk` depends only on `httpx>=0.28` (`pyproject.toml:21`); it is a library that logs through stdlib `logging` and does not configure handlers except in `examples/05_error_handling.py:34`.

### TypeScript / JavaScript

Command: `gg.sh <repo> 'console\.(log|error|warn|info|debug)\(' --include='*.ts' --include='*.mjs' --include='*.js' | grep -v -E '/tests?/|\.test\.'`

| Repo | `console.*` | `process.stderr.write` | process signal/exit hooks |
|---|---|---|---|
| grimoire-rs/indexer | 158 | 8 | 1 (`src/cli/dev.ts:94`) |
| ocx-sh/website | 59 | 12 | 0 |
| ocx-sh/catalog | 43 | 30 | 2 (`src/build/scratch.ts:94` exit sweep, `src/build/engine.ts:56`; `astro_runner.ts:124` forwards signals) |
| ocx-sh/index | 10 | 0 | 0 |
| ocx-sh/devcontainer-features | 10 | 0 | 0 |
| grimoire-rs/vscode | 0 in production (6 in `src/test/`) | 0 | 0 |
| grim-gui (frontend and Tauri) | 0 | 0 | 0 |

Manifest scan for any telemetry or logging library across every `package.json`, `pyproject.toml`, `requirements*.txt`, `go.mod`, `*.csproj` outside fixtures and dependency trees (script `manifests.sh`, pattern `opentelemetry|sentry|posthog|plausible|umami|matomo|amplitude|mixpanel|segment|datadog|newrelic|honeycomb|prometheus|prom-client|statsd|pino|winston|bunyan|loglevel|structlog|loguru|serilog|nlog|logrus|analytics|telemetry|applicationinsights|extension-telemetry|bugsnag|rollbar|logrocket|goatcounter|simpleanalytics|fathom|tauri-plugin`): 2 hits in 20 repos, both `opentelemetry-proto` test deps. No Go, no C# projects exist.

VS Code extension (`grimoire-rs/vscode`): one `createOutputChannel('Grimoire', { log: true })` at `src/extension.ts:126`, then **39** `.appendLine(...)` calls and **0** level calls (`output.info/warn/error/debug/trace`), so the `log: true` level machinery is unused. `vscode.env.isTelemetryEnabled`, `createTelemetryLogger`, `onDidChangeTelemetryEnabled`: 0 hits.

## 2. Network-emitting telemetry

| # | What | Where (file:line) | Default | Destination | Notes |
|---|---|---|---|---|---|
| N1 | ocx usage telemetry: one OTLP/HTTP protobuf logs request per command | `ocx/crates/ocx_telemetry/src/export.rs:73` (`Slot::finish`), wired at `ocx_cli/src/app.rs:157-231` | **off**; armed by `OCX_TELEMETRY` truthy or `[telemetry] enabled = true` | none by default (no built-in endpoint, `adr_otel_telemetry.md:134,155`); needs `OTEL_EXPORTER_OTLP_[LOGS_]ENDPOINT` or config `endpoint` | 5,169 lines in the crate (`wc -l crates/ocx_telemetry/src/*.rs`), 85 unit tests, 609-line pin test. Added 2026-11-19 (`git log --diff-filter=A -- crates/ocx_telemetry/Cargo.toml` = 1affd092); **no release tag contains it** (`git tag --contains` empty), so unreleased as of this audit |
| N2 | grim usage telemetry: one OTLP/HTTP logs request per command (`grim.command` + `grim.artifact.changed` events) | `grimoire/src/telemetry.rs` (727 lines) + 10 files, 3,855 lines total (`wc -l src/telemetry.rs src/telemetry/*.rs`); send at `telemetry.rs:369` | **off**; armed by `GRIM_TELEMETRY` or a `GRIM_CONFIG` file | none by default (`docs/src/content/docs/telemetry.md:12-13`) | introduced 2026-10-22, in v0.15.0 and later (`git tag --contains`); `grim-hook` launcher has no telemetry code |
| N3 | CI JUnit test timings as OTLP **traces** (gRPC) via third-party `junit2otlp 0.1.2` | `ocx/.github/actions/test-telemetry/action.yml` (copied to `ocx-mirror/.github/actions/test-telemetry/action.yml`); local twin `ocx/taskfiles/telemetry.taskfile.yml`, `ocx-mirror/taskfiles/telemetry.taskfile.yml` | on whenever the org secret `OTEL_OTLP_AUTH` is present (not on fork PRs) | `https://otel.ocx.sh:443` (action.yml:38 in ocx-mirror; `subsystem-ci.md:152-177`) | `continue-on-error: true`, `timeout-minutes: 5` |
| N4 | Bazel Build Event Protocol as OTLP **traces** over HTTP/JSON, own stdlib exporter | `ocx/scripts/bep_to_otlp.py` (1,812 lines), POST at `:787` (30 s timeout); URL resolution at `:728-731` | silent no-op unless `OTEL_EXPORTER_OTLP_ENDPOINT` set (`:847`) | `https://otel.ocx.sh/v1/traces` | exit 0 even on failed build (`:167`) |
| N5 | Template setup action exports endpoint and auth to the job environment | `ocx-sh/conventions/.github/actions/setup/action.yml:140-151` (`echo "OTEL_EXPORTER_OTLP_ENDPOINT=https://otel.ocx.sh"` and `OTEL_EXPORTER_OTLP_HEADERS=Authorization=$OTEL_AUTH` into `$GITHUB_ENV`), plus second JUnit push step `:153-180` | on when `otel-auth` input non-empty | `otel.ocx.sh` | consumers: 6 other repos pass `otel-auth` (`grep -rl 'otel-auth\|OTEL_OTLP_AUTH' <repo>/.github`: conventions 3 files, devcontainer-features 3, ocx 6, ocx-dist 2, ocx-mirror 5, rules_ocx 2, website 2) |
| N6 | Update check (phones home to the OCX registry for a newer `ocx` tag) | `ocx_cli/src/app/update_check.rs:21-60`, called at `app.rs:~172` | **on**, default `notify`, throttle 1 day (`vars.rs:378`); skipped for `CI` truthy, offline, `--frozen`, `OCX_NO_UPDATE_CHECK`, `[update] self="manual"` | the ocx registry tag probe (`TagProbe::Remote`) | carries no usage payload; User-Agent only on telemetry client (`ocx_telemetry/src/client.rs:24` = `ocx/<version>`); not an opt-in |
| N7 | Toolchain drift check and managed-config refresh | `app.rs:385,423`, `toolchain_drift_check.rs`, `managed_config_check.rs` | on, per policy | the project's registries / config source | registry reads, no usage payload |
| N8 | ocx-mirror Discord notification | `ocx-mirror/crates/ocx_mirror_report/src/discord.rs:4` | operator-configured | Discord webhook | run summary (`run_summary.rs`, `junit.rs:86` `ci.job.url`), not usage telemetry; listed because it emits run outcomes |
| N9 | Third-party phone-home suppression | `catalog/src/build/astro_runner.ts:106` (`ASTRO_TELEMETRY_DISABLED=1`, `ASTRO_DISABLE_UPDATE_CHECK=true`), `grimoire-rs/indexer/src/renderer/index.ts:1100`, `ocx/website/site.bzl:139`, `website/scripts/dev-smoke.test.ts:58`, `ocx-mirror-sdk/src/ocx_mirror_sdk/sbom/syft.py:99` (`SYFT_CHECK_FOR_APP_UPDATE=false`) | n/a | n/a | the fleet already disables third-party telemetry in 5 places; this is a pattern, see "Patterns worth encoding" |

Not found anywhere (all 20 repos, command `gg.sh <repo> 'sentry|posthog|bugsnag|rollbar|minidump|crashpad|human_panic|plausible|umami|goatcounter|gtag|googletagmanager' ...`): crash reporters, web analytics scripts, metrics endpoints (Prometheus, StatsD), OTLP **metrics** export, OTLP **trace** export from product binaries. Product code exports only OTLP **logs**, and only as event-style records, never spans.

## 3. Telemetry-related environment variables

### ocx (declared once in `ocx/crates/ocx_env/src/vars.rs`; every read goes through that registry)

| Variable | Declared | Read site | Documented |
|---|---|---|---|
| `OCX_TELEMETRY` | `vars.rs:251` | `ocx_telemetry/src/gate.rs` (`read_switch`, 45 refs in the file) | `website/src/content/docs/reference/telemetry.md:78-100` |
| `OCX_TELEMETRY_HEADERS` (secret, stripped from children) | `vars.rs:466` | `destination.rs` | `reference/telemetry.md:147` |
| `DO_NOT_TRACK` | `vars.rs:655` | `gate.rs:162` `opt_out` | `reference/telemetry.md` arming row 2 |
| `OTEL_SDK_DISABLED` | `vars.rs:658` | `gate.rs:162` | row 3 |
| `OTEL_LOGS_EXPORTER` (only `none` honoured) | `vars.rs:661` | `gate.rs:150` | row 4 |
| `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES` | `vars.rs:663,666` | `resource.rs:46-50` (`read_environment`) | "Resource precedence" `reference/telemetry.md:126` |
| `OTEL_EXPORTER_OTLP_{,LOGS_}ENDPOINT / TIMEOUT / PROTOCOL / HEADERS / COMPRESSION` | `vars.rs:669-693` | `destination.rs` (`select`, line ~158 onward) | `reference/telemetry.md:138-181`; COMPRESSION documented as not honoured |
| `OCX_LOG_LEVEL`, `OCX_LOG_CONSOLE`, `RUST_LOG` | `vars.rs:351,353,598` | `tracing_init/log_settings.rs` | `reference/environment.md` |
| `OCX_RECORDS_DIR`, `OCX_RECORDS_NAME` | `vars.rs:228` ff | exec path | `explanation/execution-records.mdx` |
| `OCX_NO_UPDATE_CHECK`, `OCX_NO_CONFIG_REFRESH`, `OCX_OFFLINE`, `CI` | `vars.rs:373,218,584` | `update_check.rs:27`, `background_check.rs` | `vars.rs` doc comments |
| `NO_COLOR`, `CLICOLOR` | `vars.rs:586,588` | console colour chain | flag docs |
| CI identity: `GITHUB_ACTIONS`, `GITLAB_CI`, `GITHUB_RUN_ID`, `GITHUB_JOB`, `CI_PIPELINE_ID`, `CI_JOB_ID`, `CI_JOB_NAME` | `vars.rs:603,615,629,695-701` | `ocx_telemetry/src/ci.rs:27-35` | `reference/telemetry.md:24-27` |

Opt-out precedence in code (`gate.rs:162-175`, order is load-bearing): `DO_NOT_TRACK`, then `OTEL_SDK_DISABLED`, then `OTEL_LOGS_EXPORTER=none`, then offline, then `OCX_TELEMETRY` falsy or invalid, then unusable section, then system-locked `enabled=false`, then arming. The truthy set (`1 y yes on true`) is deliberately wider than the OTel spec's `true`-only (`gate.rs` comment "errs toward off"). Resource precedence, lowest to highest: derived keys, `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_SERVICE_NAME`, `[telemetry] resource_attributes`, `[telemetry] service_name` (`resource.rs:56-60`). An operator can override `cicd.pipeline.run.id` (documented).

### grim

| Variable | Defined | Doc |
|---|---|---|
| `GRIM_TELEMETRY` | `grimoire/src/env.rs:21,95` | `docs/src/content/docs/telemetry.md:41-70` |
| `GRIM_TELEMETRY_REPOSITORY` | `env.rs:26,111` | same, row "Switches" |
| `GRIM_TELEMETRY_OTLP_HEADERS` | `telemetry/config.rs:71` | `telemetry.md:296-316` (inherited by every child grim starts, incl. git and MCP servers) |
| `GRIM_CONFIG` `[telemetry]` table | `telemetry/layer.rs` | `telemetry.md:141-316` |
| `OTEL_SDK_DISABLED`, `DO_NOT_TRACK` | `env.rs:29,31,117,122` | `telemetry.md:61-70` |
| `OTEL_EXPORTER_OTLP_{,LOGS_}{ENDPOINT,HEADERS,TIMEOUT,PROTOCOL}`, `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_SERVICE_NAME` | `telemetry/config.rs:73-82` | `telemetry.md:71-100` (`OTEL_LOGS_EXPORTER` is **not** read, unlike ocx) |
| `GRIM_LOG` | `main.rs:179,426` | docs audit section `telemetry.md:417-440` |
| `GRIM_OFFLINE` | `env.rs:17,95` | disarms telemetry |
| CI detection | `env.rs:126-136`: `CI`, `GITHUB_ACTIONS`, `GITLAB_CI` only, emitted as the bool `grim.ci` | `telemetry.md:349` |

### Elsewhere

- ocx-mirror forwards a fixed allow-list of 9 `OCX_*` vars to its `ocx` children (`ocx_mirror_pipeline/src/ocx_cli.rs:41-50`) and never clears the child env, so `OCX_TELEMETRY`, `OTEL_*`, `OCX_RECORDS_DIR` pass through by inheritance, not by listing.
- bep_to_otlp.py reads `OTEL_EXPORTER_OTLP_{TRACES_,}ENDPOINT`, `OTEL_EXPORTER_OTLP_HEADERS` (`:728-746`), `GITHUB_RUN_ID`, `GITHUB_REPOSITORY`, `GITHUB_SERVER_URL` (`:680-686`).
- Test-timing taskfile exports `OTEL_BSP_MAX_QUEUE_SIZE=$((cases + 1024))` (`ocx/taskfiles/telemetry.taskfile.yml:91`).
- Fleet-wide reads of `NO_COLOR`/`CLICOLOR`: ocx (`vars.rs:586`), grim (`cli/color.rs:16-24`). `DO_NOT_TRACK` is read only by ocx and grim.
- `TRACEPARENT`: 0 reads in any repo's code or user docs (`gg.sh <repo> 'TRACEPARENT|traceparent|tracestate' -i` over rs/py/ts/sh/yml/md = 0 for all 20 repos). The only mentions are design records in `ocx/.claude/artifacts/` (`adr_otel_telemetry.md:134,155,437,522`; `research_telemetry_repo_archaeology.md:157`) that explicitly reject it: "The env-carrier spec is OTel release-candidate and does not even mandate the variable name".

## 4. Span and instrumentation shape

| Item | ocx | grim | ocx-mirror |
|---|---|---|---|
| `#[instrument]` | 0 | 0 | 0 |
| Production spans | 1 (`pull.rs:106`, name "Pulling", field `count`, for progress UI) | 2 (`settings_write`, field `file`), enforced by test `every_file_gets_one_debug_span` (`settings_writer.rs:1258`) | 0 |
| Subscriber | one `fmt` layer on stderr, optionally routed through the progress-bar writer (`tracing_init.rs`, `init_with_progress`) | one `fmt` layer on stderr via switchable writer (`main.rs:459-465`) | copy of ocx's (`ocx-mirror/src/tracing_init.rs`) |
| Exports anywhere | **no** (the OTel export is a separate path that never touches `tracing` spans) | **no** | **no** |
| OTel SDK pipeline | not used; the crate mints SDK log records directly and sends them with `LogExporter` once, no processor, no worker threads (`export.rs:1-9`, ADR closing clause `adr_otel_telemetry.md:155`) | same design (comment `grimoire/Cargo.toml:127-131`) | none |

So spans in the fleet are a UI device, not a telemetry signal. The OTLP records are built by hand from command outcome and package records (`payload.rs`, 560 lines; grim `payload.rs`, 561 lines).

What the exports contain:

- ocx resource: `service.name`, `service.version`, `process.pid`, `process.parent.pid` (omitted on Windows), `host.name`, `os.type`, `process.arch`, `sh.ocx.installation.id`, `sh.ocx.interactive`, `sh.ocx.ci.provider`, `cicd.pipeline.run.id`, `cicd.pipeline.task.name`, `cicd.pipeline.task.run.id` (`resource.rs:68-90`, `ci.rs:57-80`, doc `reference/telemetry.md:13-32`). Records: `sh.ocx.command` (name, duration, `process.exit.code`, `error.type`) and `sh.ocx.package` per package with `store_hit`, download size, resolve/download/extract durations (`reference/telemetry.md:34-62`). Units: seconds as double, bytes as int.
- grim resource: `service.name`, `service.version`, `os.type`, `host.arch`, `grim.installation.id`, optional `vcs.*`; events `grim.command` (`grim.command.name`, duration, `process.exit.code`, `grim.ci`, `grim.scope`, `grim.clients`) and `grim.artifact.changed` (`telemetry.md:323-380`). No `process.pid`, no parent pid, no run id.
- JUnit spans (N3): resource `service.name=ocx-tests`; span attrs `ocx.suite`, `ocx.source`, `ocx.os`, `ocx.git.sha`, `ocx.git.branch`, `ocx.ci.run_id`, `ocx.ci.job`, `host.name` (`test-telemetry/action.yml:125-132`). Each test span is created and ended in the same instant; the real duration is the attribute `tests.case.duration` in ms (`subsystem-ci.md:162`).
- BEP spans (N4): trace id = Bazel invocation id (UUID hex, `bep_to_otlp.py:577-587`), span ids are `sha256(build_id \0 label)[:16]` (`:590-593`), resource `service.name` + `ocx.source` (`ci`/`local`) + `ci.run_url` (`:665-690`). One build is one trace; there is no link to the CI run's trace because none exists.

## 5. Process lifecycle: init, flush, panic, child inheritance

| Question | ocx | grim | ocx-mirror |
|---|---|---|---|
| Init point | after clap parse, inside `Context::try_init` (`app.rs:162`); commands that bypass it (`version`, `shell completion`, `self activate`, plugins) install logging only on failure via `init_bypass_logging` (`app.rs:236-248`) | right after parse, before runtime (`main.rs:179`) | in `main` |
| Flush on exit | the export runs **after** the command and error document, before returning the result (`app.rs:223-231`), awaited with one deadline for probe + id + build + request, default **500 ms**, range 1-10,000 ms (`destination.rs:22-23`; `export.rs:118-125` aborts on timeout, abandons the thread, no join). No retry, no redirect (`client.rs:167`). No signal handler: Ctrl-C or SIGKILL loses the record | awaited with `tokio::time::timeout(export_config.timeout, ...)` at `telemetry.rs:369`, default 500 ms (`config.rs:84`); runtime shutdown waits at most 1 s (`main.rs:244`); docs state the export is lost on interrupt (`telemetry.md:138-140`); DNS hang can hold past timeout (`telemetry.md:128-133`) | n/a |
| Panic hook | none | `install_quiet_panic_hook` (`telemetry.rs:337-339`): suppresses output for panics inside telemetry tasks only, forwards every other panic to the previous hook | none |
| `panic = "abort"` | not on `dist` (comment `Cargo.toml:35-37`: 13 `resume_unwind` sites rely on unwind); yes on the `shim` profile (`Cargo.toml:60`) | yes on the `hook` launcher profile only (`Cargo.toml:195`) | not checked |
| Commands that never export | `exec`, `package exec`, `launcher exec`, `launcher shim`, `shell*`, `direnv export`, `self activate`, `shell completion`, `version`, `env --shell`, `package env --shell`, `status`, `config test`, help, usage errors, `ocx-<name>` plugins (`telemetry.rs:26-130`, doc `reference/telemetry.md:183-196`) | bare `grim`, `--help`, `--version`, usage errors; hook launcher; `mcp` and `tui` send one closing `grim.command` only (`telemetry.rs:50`) | n/a |
| Child-process context | `OCX_TELEMETRY` is forwarded to nested ocx (`vars.rs:249-251`); `OCX_TELEMETRY_HEADERS` stripped from children (`:462-466`); no `TRACEPARENT`, no `OTEL_*` written ("any new variable written into a child" explicitly out of design, `adr_otel_telemetry.md:134`); `OCX_RECORDS_DIR/NAME` forwarded so every launch frame records to the outermost sink (`vars.rs:219-221`) | `GRIM_TELEMETRY_OTLP_HEADERS` is inherited by every child (git, gh, glab, MCP servers) and the docs say so (`telemetry.md:314-316`); no trace context | children inherit the full parent env; only 9 `OCX_*` vars re-exported explicitly (`ocx_cli.rs:41-50`) |
| Correlation a downstream query can join on | `process.parent.pid` + `host.name` within one host (`keys.rs:19-20` `RESOURCE_JOIN_KEYS`), CI run id for GitHub/GitLab, installation id | installation id only | run-summary file with `push_job_url` (`run_summary.rs:215`), JUnit `ci.job.url` property (`junit.rs:86`) |

Pipelines that chain `ocx exec` (the dominant way to run a tool in CI) emit no usage record at all, by design (`reference/telemetry.md:183-196`); the execution record (local JSON file, `process.pid`, `process.parent.pid`, `process.user.name`, `working_directory`, `host.name`, package digests; `reference/execution-records.md:66-75`) covers that path but is a file, not an OTLP signal, and carries no run id.

The VS Code extension spawns `grim` with `env: { ...process.env, ...options.env }` (`grimoire-rs/vscode/src/grim.ts:914`), so a developer's `GRIM_TELEMETRY=1` reaches every extension-driven `grim` call; the extension adds no run or session identifier and does not consult VS Code's own telemetry setting.

## 6. Docs versus code

| Claim | Where | Code check | Match |
|---|---|---|---|
| Off by default; nothing built, read or written until armed and destination selected | `ocx_telemetry/README.md`, `lib.rs:6-8`, `export.rs:84-98` | `finish_with` returns on `Decision::Off` and on `destination == None` before any probe, id read or client | yes |
| Opt-out precedence (12-row table) | `reference/telemetry.md:78-96` | `gate.rs:162-250`; 13 unit tests in `gate.rs` plus a 1,020-line file | yes |
| "Never collected: argv, cwd, user name or id, environment variables, file paths, registry credentials" | `reference/telemetry.md:76` | resource builder `resource.rs:68-90` emits none of those; `host.name` and `process.pid` ARE collected and listed in the field table | yes, but "never collected" does not list the host name |
| grim: "Never collected: host name and user name" | `telemetry.md:383-399` | grim resource has no `host.name` (`telemetry.md:327-335` table) | yes |
| Policy divergence | ocx collects `host.name` (`reference/telemetry.md:20`), grim promises not to | | **inconsistent between the two products by design choice, not drift** |
| Default timeout 500 ms, only `http/protobuf` | both docs | `destination.rs:22,24`; `config.rs:84` | yes |
| Docs example `service.version` | grim doc shows `0.15.0` (`telemetry.md:328,431`) while the repo is v0.17.0 | | stale sample value only |
| Site privacy | `ocx-sh/index/site/src/docs/privacy.md:4,40` ("no analytics, no cookie"); `grimoire/docs/public/privacy.html:28,55` | 0 analytics scripts in either site (`gg.sh <site> 'plausible|umami|gtag|googletagmanager|sendBeacon|posthog' -w`) | yes |
| ocx website, www-setup, rules_ocx, catalog sites | no privacy statement found (`find ... -iname 'privacy*'` returns only index and grimoire pages) | no analytics found either | no statement, no analytics |
| Rule in `test-telemetry/action.yml:17-24`: credential is an action input, "never as a job `env:`, which every other step of the job would read" | | `conventions/.github/actions/setup/action.yml:150-151` writes endpoint and `Authorization` header into `$GITHUB_ENV` for all later steps | **no, the template contradicts the rule the ocx action sets** |

## Smells

Ranked by how much each costs real telemetry quality.

1. **Silent export loss is the proven failure mode.** `junit2otlp` exits 0 on a failed export (`subsystem-ci.md:163`); a default 2,048-span queue dropped 5,690 of 8,250 unit-test spans with no log line (`subsystem-ci.md:169`); one run lost a contiguous batch of exactly 10 spans, unreproducibly. There is "no in-band way to notice the next such loss" (`subsystem-ci.md:173`). The product exporters share the posture: failures are one debug line at most (`export.rs:129`, grim `telemetry.rs:373-378`). A published rule must demand an out-of-band count check.
2. **No trace context anywhere, by explicit ADR.** 0 `TRACEPARENT` reads or writes; the rejection rests on "env-carrier spec is release-candidate" (`research_telemetry_repo_archaeology.md:157`), a dated fact that needs re-checking (late 2026). A pipeline that chains ocx steps produces N unlinked log records joined only by `cicd.pipeline.run.id`; grim carries not even that (bool `grim.ci`).
3. **The most common CI invocation exports nothing.** `ocx exec` and `package exec` sit in the never-send set; in CI the usage records cover only the surrounding management commands.
4. **Template leaks the collector credential to every later job step.** `conventions/.github/actions/setup/action.yml:150-151` appends `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS=Authorization=...` to `$GITHUB_ENV`, contradicting the rule at `ocx/.github/actions/test-telemetry/action.yml:21-22`. It also means any OTel-aware tool run later (ocx armed via config, grim armed, any SDK) inherits a live endpoint and credential. 7 repos consume the action.
5. **Two near-duplicate exporters with diverging policy.** ocx `ocx_telemetry` (5,169 lines) and grim `telemetry/` (3,855 lines) pin the same four OTel crates at `=0.33.1`, both hand-build log records, both reimplement gate, installation id, destination, redaction. They disagree on `host.name` (ocx yes, grim never), arch key (`process.arch` vs `host.arch`), id key (`sh.ocx.installation.id` vs `grim.installation.id`), `OTEL_LOGS_EXPORTER` (ocx honours `none`, grim ignores it), parent pid and run id (ocx yes, grim no). The ADR rules out a shared crate (`adr_otel_telemetry.md:134`).
6. **Unstructured logging.** ~811 ocx call sites on two facades (704 `log`, 107 `tracing`); ~20 carry fields; 0 JSON formatter wired though the `json` feature is compiled in three binaries; 0 `#[instrument]`. Logs are for humans on stderr.
7. **Product ocx telemetry is unreleased.** Added 2026-11-19, no tag contains it; only grim (v0.15.0+) has shipped usage telemetry. The docs and gate describe behaviour a user cannot get yet.
8. **VS Code output channel wastes its log levels.** `createOutputChannel(..., { log: true })` (`extension.ts:126`) then 39 `appendLine` and 0 level calls; no use of `vscode.env.isTelemetryEnabled`.
9. **Python and JS tooling is print/console driven.** `conventions` 162 `print(`, `indexer` 158 `console.*`, `catalog` 43 plus 30 `stderr.write`; no logging library in any JS or Python manifest except stdlib `logging` in ocx-mirror-sdk.
10. **No sampling, no metrics signal, no profiles.** 0 OTLP metrics or trace exporters in product code; the only metric-shaped analysis is a recipe that has the collector derive metrics from grim's log events (`telemetry.md:442-512`).
11. **Update check is the only default-on phone-home** (N6), registry-only and throttled, skipped in CI, but it is not covered by any telemetry statement and is gated by a different variable (`OCX_NO_UPDATE_CHECK`) than the telemetry opt-outs.
12. **Dated brief assumptions.** The brief names a C# SDK and a Python SDK wrapping a CLI; only the Python one (ocx-mirror-sdk) exists in these 20 repos and it does not set trace context or telemetry env when it shells out (`syft.py:99` passes `{**os.environ}` plus one syft opt-out).

## Patterns worth encoding

1. **Gate order with `DO_NOT_TRACK` and `OTEL_SDK_DISABLED` first, a falsy or invalid switch next, config last; invalid values fail toward off with one warning that names the variable, never the value** (`gate.rs:162-250`; 13 gate tests). Unrecognised `DO_NOT_TRACK` is not an opt-out and not a crash.
2. **Off means off: an unarmed run constructs no client, touches no file, opens no connection.** The installation id file is created only for an armed run with a destination (`identity.rs:23-30`); first writers use no-clobber publication so two first runs agree.
3. **One bounded export per short-lived process, run after the command result is known, on a thread that is abandoned rather than joined, with a single deadline covering probe, id read, encode and send; never changes the exit code** (`export.rs:73-130`, `detached.rs:1-77`).
4. **No default endpoint.** Both exporters require an operator-named collector; arming alone sends nothing. Debug audit line shows the exact payload (`GRIM_LOG=debug`, ocx audit lines) so the user can see the bytes.
5. **Secret hygiene for telemetry credentials**: headers variable declared `secret`, removed from child environments (`vars.rs:462-466`), scoped to the endpoint they were written for (grim's deliberate deviation from the OTLP header rule, `telemetry.md:103-116`), `https` required for headers or a loopback warning (`destination.rs:87-130`), no userinfo in URLs, redirects never followed (`client.rs:167`).
6. **Resource attribute precedence is explicit and documented** (derived < `OTEL_RESOURCE_ATTRIBUTES` < `OTEL_SERVICE_NAME` < config); CI identity maps GitHub and GitLab variables onto `cicd.pipeline.*` names (`ci.rs:57-80`), empty values omitted, never placeholders.
7. **Count the spans out of band.** `bep_to_otlp.py` exports `summary.target_count` and requires "Tempo span count == BEP target count"; the ocx CI rule sizes `OTEL_BSP_MAX_QUEUE_SIZE` from the report (`taskfile:91`). The generic lesson: every batch export carries its own expected count, and the consumer verifies it.
8. **Deterministic ids from a stable external id**: trace id = invocation UUID hex, span id = `sha256(build_id \0 suffix)[:16]` (`bep_to_otlp.py:577-593`), so retries and re-exports are idempotent and assertions exact. Useful alongside any design for retries and duplicate ids.
9. **Telemetry steps never decide a job**: `continue-on-error: true`, `timeout-minutes: 5`, `if: !cancelled()` so red runs still report, fork PRs (no secrets) are a quiet no-op (`subsystem-ci.md:175`).
10. **Suppress third-party phone-home in build and test children** (`ASTRO_TELEMETRY_DISABLED`, `ASTRO_DISABLE_UPDATE_CHECK`, `SYFT_CHECK_FOR_APP_UPDATE`): 5 sites; encode as a checklist item per tool a pipeline invokes.
11. **Commands with a no-network or per-prompt contract are excluded by an exhaustive match**, so a new command is a compile error until its telemetry class is decided (`telemetry.rs:26-130`, `app.rs:385` comment).
12. **Local, attributable audit separate from remote usage telemetry**: execution records (file, includes user and cwd, forwarded sink through launcher frames) versus OTLP (no user, no cwd). The split lets an operator keep audit detail on the host while remote export stays minimal.
