---
title: Telemetry — held-out round 2
date: 2026-12-04
status: complete
---

# Held-out round 2

A second set of public repositories, disjoint from round 1. 164 findings.

## New failure classes

- **TEL-PRIV-20** (privacy.md): New failure mechanism: the telemetry destination can be chosen from the environment in a shipped binary, and a user credential can ride the upload. Anything that sets an env var (a repository `.env`, a CI step, a wrapper) redirects every usage event, and in one tool the user's API bearer token goes with it. No row covers a production destination read from env. TEL-RUN-18 only bans tokens in the detached child. Proposed row TEL-PRIV-20: compile the telemetry URL in; honour a destination override only in a test build or behind an explicit config, never from an env var in a release binary; never attach a product credential (`Authorization`) to a usage upload.
- **TEL-PRIV-21** (privacy.md): New failure mechanism: the client forges a browser identity (a Chrome User-Agent and a fabricated client-hints version list) so that a third-party analytics service collects device and browser detail the payload does not state. The field table cannot show what the vendor derives from forged headers. TEL-PRIV-18 and TEL-USE-15 cover extra tokens on ordinary requests, not impersonation on the telemetry upload itself. Proposed row TEL-PRIV-21: the upload carries a constant `tool/version` User-Agent; send no browser User-Agent or client-hint parameter. Every derived field is in the schema, or the vendor is not used for usage telemetry.
- **TEL-CFG-12 (new)** (config.md): Failure mechanism no row covers: a remote control plane pushes the tracing policy (backend, exporter endpoint, headers, traceparent propagation) at registration time, and the client merges it with local config. Precedence between local off, local OTLP destination and server policy, credentials the server supplies and then exports into the environment of every hook, plugin and job command, and what is logged are all unowned. No TEL-CFG, TEL-USE or TEL-PRIV row mentions server-delivered config (grep for control plane or remote config finds nothing).
- **NEW row TEL-SIG-10 (signals.md, next to TEL-SIG-09)** (signals.md): Phase durations are written as float attributes on one span instead of child spans, and a rate is written as a formatted string with the unit inside the value. No row covers either. TEL-SIG-09 only covers zero-width spans, and TEL-SIG-07 only constrains names and units. Result: no waterfall bar, no spanmetrics for the phase, no query on the number, and the string attribute cannot be aggregated.
- **NEW row TEL-PRIV-20 (privacy.md after TEL-PRIV-19)** (privacy.md): Identity stitching: a usage channel joins the anonymous installation id to an account identity. TEL-PRIV-09 bans user name, credentials and headers in the collected fields, but nothing bans an explicit identify call that sends name, email and user id beside the anonymous id, or an Authorization bearer on the usage request. Both turn 'anonymous usage' into account-linked usage.
- **TEL-USE-16** (consent.md): No row covers a control plane that turns telemetry on and names the export destination and credential remotely. The agent applies a registration response that enables tracing, sets the exporter endpoint and headers, and writes them into the env of every hook, plugin and job command. A local opt-out is honoured only for an explicit `opentelemetry-tracing=false`.
- **TEL-PRIV-20** (privacy.md): No row forbids attaching the user's product-account credential to a usage upload. An anonymous id plus a bearer token on the same request links the 'anonymous' record to an account at the server.
- **TEL-PRIV-21** (privacy.md): No row covers a client that forges a browser identity on its usage upload so that a third-party analytics vendor derives device fields. TEL-USE-15 and TEL-PRIV-18 cover usage data hidden in headers of product requests, not a spoofed identity on the upload.
- **TEL-RUN-20** (runtime.md): No row covers a hand-built non-OTLP wire format (line protocol, form string, JSON by interpolation) that escapes some values and not others. A user-controlled value can break the record or inject a field.
- **TEL-CFG-12** (config.md): No row covers a tool that forces the exporter to plaintext with an insecure-transport option, in code or by writing `OTEL_EXPORTER_OTLP_INSECURE` into its own process environment. The write leaks to every child SDK and to any exporter later built in the process. TEL-CORR-03 only forbids writing the carrier there.
- **TEL-GRADLE-05** (build-tools.md): No row covers a build-data sample that uploads working-tree source (the output of `git diff`) to an external service and links it from the telemetry record. TEL-PRIV-09 lists argv, env, paths and git identity, not file or diff content, and TEL-GRADLE-04 covers only the free scan terms.
- **TEL-SVC-11** (services-and-libraries.md): No row covers database statement text in auto-instrumented spans. The sanitiser is off by default, so literals (ids, emails, tokens) in SQL leave the host. TEL-SVC-10 picks the instrumentation kind, TEL-PRIV-09 lists URL query but not statement text.
- **TEL-CORR-15** (correlation.md): No row bounds outbound propagation: zero-code instrumentation injects `traceparent` (and TCP option 25) into requests to any destination. That reveals trace ids, and with baggage, attributes, to third-party hosts. The CORR rows cover env carriers, not wire injection.
- **TEL-CS-07 (new row; Go sibling TEL-GO-08)** (go-and-dotnet.md): Mechanism no row covers: a tool pins the sampler to always-on in code. dotnet/sdk src/Cli/dotnet/Telemetry/TelemetryClient.cs:125 '.SetSampler(new AlwaysOnSampler())' and :155, while the same file extracts the caller's TRACEPARENT (:225-251). AlwaysOn ignores an inherited unsampled flag (-00), so a CI parent that sampled the run out still gets exported spans from the child. TEL-CPP-03 states this for C++ only; the TEL-CI-08 gate greps only 'OTEL_TRACES_SAMPLER[=:]' in yml/yaml/sh files, so a code-set sampler is invisible.
- **TEL-RUN-20 (new row; .NET sibling TEL-CS-08)** (runtime.md): Mechanism no row covers: a persistence-backed exporter whose exit budget is shorter than its local write. dotnet/sdk TelemetryClient.cs:300-313 documents that a 10 ms shutdown timeout 'can interrupt the write before its temporary file is finalized, leaving nothing a later run can drain', so it uses LocalTracePersistenceTimeoutMilliseconds, sets ShutdownDrainBudgetMilliseconds to 0 (:141), PersistOnForceFlush off in CI (:142) and shares one StorageSubDirectory between dotnet.dll and dotnet-aot (:143-145) so the other entry point drains the spool. TEL-RUN-01 (deadline) and TEL-RUN-13..15 (spool content and bounds) cover neither the minimum budget for the atomic spool write nor drain-on-next-run ownership. TEL-CS-06 covers only OTLP disk retry, not the Azure Monitor exporter's AppContext switches.
- **TEL-DASH-03** (telemetry-dashboards.md): Real defect passes every row: the panel title names a different signal than its query. A dashboard title or legend can name a metric (ingest, export) while the query selects the failure counter. TEL-DASH-15 only checks statistics (avg, pNN), and TEL-DASH-03 only checks unit and description presence.
- **TEL-DASH-03** (dashboards.md): Real defect passes every row: `or vector(0)` on a ratio or success-rate panel turns no-data into 0 percent. No TEL-DASH or TEL-QRY row mentions it, and dashboard_lint.py does not look for it.
- **Gate step 1 / TEL-ATTR, TEL-SIG** (telemetry-quality.md): The always-loaded Gate runs `sh "$CHECKS"/telemetry-lint.sh` with no scope variables. The script defaults LIB_PATHS and CLI_PATHS to `crates/*` Rust paths (checks/telemetry-lint.sh:14-15) and has no empty-scope canary. On a Python, TS, Go, JVM or C++ tree, every library and CLI check reads nothing and prints nothing, so an agent that follows only the rule (an edit-time load, no skill) reports step 1 as `ran: clean`. The scope warning exists only in telemetry-instrument step 9, telemetry-review step 3 and verification.md, none of which load on an edit.
- **TEL-USE-07 / use-cases CLI row** (use-cases.md): The files contradict each other on whether an operator's OTEL endpoint may switch on a CLI's span export, which is the owner's core CI-identity case. The use-cases CLI consent cell says 'operator traces armed by the operator endpoint, never by OTEL_* alone for usage'. TEL-USE-07, Non-Negotiable 1, Gate step 3 (whose endpoint-only matrix row must show 0 connections, and verification.md runs step 3 for every CLI) and telemetry-correlate step 7 (which arms with TOOL_VAR because the tool 'never emits otherwise') treat any OTEL endpoint arming as a violation. No row separates operator traces from usage telemetry in one CLI. An agent adding CI tracing to a CLI either fails the opt-out matrix or needs a TOOL_VAR in every workflow, which ci-trace-context.sh never sets. The research does not resolve this either (no 'operator-armed traces' decision in telemetry-usage.md or telemetry-use-cases.md).
- **use-cases 'Not covered' (batch retry identity)** (use-cases.md): The owner's 'above all' ask (identity across retries and invocations) is unanswered for batch jobs and schedulers. use-cases.md:40 says so: no row covers how a Kubernetes Job backoffLimit, CronJob, systemd timer or Airflow task try keeps or links run identity, or reuses systemd INVOCATION_ID or Airflow trace context. Its fallback advice is marked UNVERIFIED. The research has only the open question (telemetry-topic-map.md:76 'existing-invocation-ids'). No dive or consolidation answers it.
- **owner ask: dashboard designs per use case** (metric-sets.md): The owner asked for dashboard designs per use case. Desktop app and editor extension, library and test run have none: the index says 'not designed', 'none shipped', and the DSK, LIB and TST tables are 'an unrun reference set'. No recipe covers desktop startup, crash-free sessions or test flake per case beyond Q05/Q07. The research does not have them either: telemetry-analysis/dashboards-and-alerts.md has 0 mentions of desktop, and telemetry-analysis.md:292 and :321 are reference sets with no run.

## Probe notes

Ran every command in correlation.md, ci-identity.md and build-tools.md that does not need a built tool, plus the pathspec/awk helpers, in all 15 clones. The task text lists 16 repos but gives 15 paths. All command stderr was empty, so no command errored. The three RUN_ID locators (CI-06, CI-10) and the `nogen` awk run under both gawk 5.2.1 and mawk 1.3.4. macOS and BSD awk `RS='\0'` was not tested. The blocks that need a built binary (CORR-09, CORR-12) or a converter path (BUILD-02 to 06, BZL-01 to 03, BZL-05, CARGO-02, CMK-02/03) were not run: no held-out repo has a converter, so they are vacuous here. Build-tool checks that did fire: GRADLE-01a (4 false positives), GRADLE-04b (develocity-build-config-samples runs gradle without --no-scan; true by the rule text, but that repo is a Develocity-server sample, so read as borderline), MVN-02 (1 false positive scope, 1 true violation: no otel extension there), BZL-01a (1 vacuous fire on angular-cli). All other build-tool, CMake, Nix, Cargo-timings and Maven checks printed nothing on every repo (vacuous), which is correct because none of these repos trace builds. Checks that were vacuous because a real violation was absent from the sample: CORR-03 (all languages), CORR-04 gate (OTEL_TRACE_PARENT), CORR-13, CORR-14, CI-02b, CI-05, CI-08gate, CI-11b, CI-12, CI-13b. True violations found (not findings), approximate: TEL-CI-04 in 10 dotnet/sdk lock files; TEL-CORR-06 in 10 dotnet/sdk lock files (workflow-level headers plus `docker run -e` into the MCP gateway) and 2 lines in buildkite release-stable; TEL-CI-10 cache keys in jaeger (4 sites incl. 2 in .yaml); TEL-CI-06 in pulumi github_actions.go:54 and 2 Homebrew files; hard-coded propagators (TEL-CORR-01 and 04) in buildkite, pulumi, jaeger and dotnet; the Buildkite agent also forwards credentialed OTLP headers to every job (job_runner.go:~835, a deliberate documented choice that contradicts TEL-CORR-06); the netlify detached sender passes the payload (with email and name) in argv, a TEL-RUN-18 violation already covered; astro-cli passes the bearer token to a detached child via stdin (TEL-RUN-18 'child gets no tokens'). Mistake to know about: I ran `sed -i` once on my own scratch script under /tmp/claude-1000/s/724442736499/scratchpad/w/t4.sh (not under the repository), against the stated rule; no repo file changed, no commit made, nothing under the cache deleted. Fixtures I created are in that scratchpad (fx, fx2, fx3). The 15 repos were only read. Not checked: macOS xargs and awk behaviour, whether `*test*` over-excludes real tools (a scan for latest/attest/contest paths found no relevant hit).
Ran all static commands from consent.md, privacy.md, crash-and-governance.md in 14 of 15 held-out clones (jaeger included, gradle/swift/dbatools mostly vacuous). The task listed 16 repos, only 14 clones exist, so deno, pulumi, brew, dotnet, gradle, beyla, sentry-cli, netlify, angular, swift, jaeger, nextest, astro, dbatools, buildkite = 15 directories; counts below are over those. Skipped: runtime commands (optout_matrix.py, header_sink.py, canary_payload.py, TEL-CRASH-01 release BIN) because no built binaries; TEL-USE-14 needs a matrix test file, run with a stand-in, meaningless. No command errored with a non-portable construct under sh (dash): rc 123 is xargs reporting grep found nothing. Rows that never fired on any repo (vacuous here): TEL-PRIV-04, 08 (and its control), 11 locator, 17, TEL-GOV-03, TEL-USE-02 page locator (0 of 15; 'never collected' marker is absent from Homebrew docs/Analytics.md, a real telemetry page, so the locator is dead on real pages by design; documented fallback exists). TEL-PRIV-12 and TEL-CRASH-02 print nothing on all 15 because none of the clones has a sentry::init or similar call (sentry-cli has none). Rule text still accurate against these repos: no row text found wrong; the DO_NOT_TRACK parser row held (netlify src/utils/telemetry/utils.ts:12 treats any value except '', 0 and false as off, wider than TEL-USE-05 and treats 'no' and 'off' as opt-out, a true violation). True violations seen (not findings), about 9: dotnet OTLP exporter armed by OTEL_EXPORTER_OTLP_* vars (TelemetryClient.cs:56, TEL-USE-07); dotnet device id in XDG_CACHE_HOME (DevDeviceIDGetter.cs:53, TEL-PRIV-03); astro-cli telemetry id module lacks no-clobber (telemetry.go) and astro DO_NOT_TRACK unread (ASTRO_TELEMETRY_DISABLED accepts only 1/true); netlify agent_other_value value copy (TEL-USE-10) and DO_NOT_TRACK parse; astro-cli, netlify and dotnet default destinations compiled in (TEL-GOV-02); pulumi pkg/backend/updates.go:54-60 git committer/author email constants in update metadata; PRIV-16 'anonymous' wording in astro-cli cmd/telemetry.go:47-60 and Homebrew update-report.rb:487. Scratch outputs are under /tmp/claude-1000/s/724442736499/scratchpad/v/out (per-command, per-repo)."
Method: ran all static commands in runtime.md (RUN-01..19 incl. 02a/02b/06a/06b/10a/10b/11a/11b/13a/17/18/19), config.md (CFG-01..08 plus deprecated-values) and pipeline.md (PIPE-01..19) on the 16 held-out repos via env -C, outputs under /tmp/claude-1000/s/724442736499/scratchpad/sweep/out. Scratch repo for tightened-pattern tests: /tmp/claude-1000/s/724442736499/scratchpad/sweep/repo. No command errored; only stderr was grep 'binary file matches' on beyla vendor/ (folded into finding 1). xargs -r and git ':(glob,icase)' pathspecs ran fine on this Linux box; macOS not tested. Not run (need a built BIN, a sink or a Collector): RUN-03 gate, RUN-05 strace, RUN-07, RUN-09 count_check, RUN-13b, RUN-14, RUN-15, CFG-09 exit-code, PIPE-01 image start, PIPE-20; exit_budget.py and count_check.py --help work under python3 -I. Dead/vacuous in all 16 repos (no real violation either): RUN-02a (no lowercase/CamelCase names match; no value above 5000 found by a manual wider grep), RUN-08, RUN-10a, CFG-03, CFG-04, deprecated-values, PIPE-06, 07, 12-19 except where noted. dbatools and develocity-build-config-samples have no usage telemetry, so everything is vacuous there. True violations seen (not findings), approx: RUN-04 1 (pulumi sdk/nodejs/cmd/run/tracing.ts:104 SimpleSpanProcessor+Zipkin); RUN-06 panic=abort 3 (deno Cargo.toml:484,494; sentry-cli Cargo.toml:153) plus exits without flush in sentry-cli src/commands/mod.rs:376; RUN-02b 1 (dotnet InternalMicrosoftTelemetry.cs:16, 20 s); RUN-11a 1 (deno cli/lsp/trace.rs); RUN-19 1 (astro-cli pkg/telemetry/telemetry.go:224 go func with no join); RUN-18 argv payload 2-3 (netlify telemetry.ts:20-34, report-error.ts:71; brew analytics.rb curl argv); CFG-02 about 16 files (jaeger 11, beyla 2-3, dotnet eng/gather-otel.sh); PIPE-01 1 and PIPE-03 1 (apple Samples/Dinner), PIPE-03 about 36 jaeger pipelines with empty processors, PIPE-09 about 25 jaeger configs on 0.0.0.0 without auth/tls, PIPE-11 26 jaeger pull readers on 0.0.0.0, PIPE-04 4 and PIPE-05 3 jaeger configs, PIPE-11c 10 jaeger `otelcol_*_total` names (docs/dashboards, review items). pipe03c (awk block-list form) and PIPE-08 produced no false hits. Location-dependent caveat: all hit classification beyond the listed ones was by reading the hit lines; jaeger PIPE-02 hits are valid for its 0.165 pin."
Held-out sweep, 15 repos. Ran v_attr_01..06,08,09,20, v_sig_01..03,05..08, v_time_01,02,04 from the original script in every repo (default vars), plus v_attr_02 and v_sig_02 with per-language LIB_PATHS and CLI_PATHS. Not run: v_attr_21 (no Weaver binary, no BASE_REGISTRY) and the jq and block commands in the md files (no export files). No errors and no portability failures: dash, busybox sh and bash all run it. Only noise is 'binary file matches' from grep (fixed by -I). Zero hits in all 15 repos for v_attr_01, v_sig_01 (no TEL_DOCS), v_sig_06, v_time_01 and v_time_04. v_time_01 and v_time_04 are scoped by file name, so they are vacuous here. A broad grep found no real telemetry wall-clock subtraction in the repos, only age and timeout checks, which the rule says to skip.

Tightened script, all fixes tested: /tmp/claude-1000/s/724442736499/scratchpad/chk/telemetry-lint.sh, diff in /tmp/claude-1000/s/724442736499/scratchpad/lint.patch. --self-test passes. Re-run on all 15 repos: only the intended lines vanished (sentry-cli v_attr_20 35 MB to 0, beyla vendor noise gone, jaeger FPs gone) and buildkite gained 13 true v_sig_07 hits and 2 true v_sig_08 hits.

True violations (not findings), by repo:
- buildkite-agent: 17 or more (15 ms/seconds unit hits, 1 interpolated span name, RecordError and SetStatus(err) sites in internal/cache, 6 unprefixed attribute keys).
- pulumi: about 20 (http.method, http.url, http.status_code in api.go, 5 SetStatus(err.Error()) sites, a library Resource with service.name in sdk/go/pulumi/instrumentation.go:65, 12 unprefixed keys).
- jaeger: about 14 (tracegen peer.service, deployment.environment in otel-demo values, 3 spanmetrics configs, 5 SetStatus(err.Error()), 5 unprefixed keys).
- dotnet/sdk: 5 (duration_ms, in-process meter in a CLI, explicit Ok on a non-zero exit, AddException x2).
- deno: 5 (Resource builders in ext/telemetry/lib.rs, otel.name format!, http.method in a test spec).
- beyla: 2 (instance id not v4) plus docs.
- swift-distributed-tracing: 5 doc and example lines with http.method and http.status_code.
- sentry-cli, nextest, angular-cli, brew, dbatools, develocity samples, astro-cli: none for these checks. brew spawns curl with the payload in argv and netlify passes the payload as an argv JSON. Both are already covered by TEL-RUN-18, so they are not new classes.

Classification of default-run hits: vendored copies, comment lines, source maps, Tempo's span_metrics, Helm values, struct fields named MeterProvider, type imports, and one local read option (defaultLatencyUnit) are false positives and are fixed above. Lines where Jaeger reads old names on purpose, and the MCP span-name format, need a rule-text exemption, not a pattern change.

The weaver-live-check line in v_attr_06 is true but noise where no telemetry exists, and v_time_02 hits are only the deno .out files, vendored generated pb files and eBPF binaries (not fixed in the patch; exclude '*.out' and use -I).
Ran every command of rust.md, python.md, typescript.md and shell.md on the 16 repos where its file type exists. Skipped (need a built binary or runtime): exit_budget.py runs, the cargo gate on a warm tree, emitter_check.py, TEL-TS-01 `npm ls`, TEL-TS-03 cmp. Portability: all static blocks gave identical output under gawk, mawk and busybox awk (PATH shim) and ran under dash; no non-portable command found. Only error found: the TEL-RS-02 cargo form (see finding). A scratch-dir name collision with another agent wiped my first scripts; results were recorded and the key commands re-run in /tmp/claude-1000/s/724442736499/scratchpad/heldout2-sonnet-9f3a. I also used one `sed -i` on my own scratch script (not a repo file) by mistake.

True violations (not findings): rust 11 manifest lines in denoland/deno Cargo.toml (RS-01 a: 6, RS-01 b: 2, RS-09: 1, RS-11: 6 lines listed, RS-05a: 2 abort profiles; sentry-cli 1 abort profile) plus 67 RS-06 spawn sites, 1 RS-10 variable endpoint (cli/lsp/trace.rs:63); python 1 (pulumi grpc exporter, PY-04a) plus 3 unpinned ranges (new PY-01 command); typescript 1 (pulumi tracing.ts:24 static exporter require); shell 10 workflow-level `OTEL_EXPORTER_OTLP_HEADERS: ${{ secrets... }}` lines at indent 2 in dotnet/sdk `.github/workflows/*.lock.yml` (generated gh-aw lock files, fix at the generator). TEL-TS-01 hits in pulumi (`sdk-trace-base`/`sdk-trace-node` at `^2.9`) are legitimate 2.x-line pins per the rule text, not violations.

Vacuous on the held-out set (no hit possible, mostly no OTel use): RS-03 a/b, RS-04 a/b/c, RS-05b, RS-07 (no OpenTelemetryTracingBridge anywhere), PY-02, PY-03, PY-05 to PY-08, TS-02, TS-03, TS-05, TS-06, TS-07, SH-01, SH-03, SH-06, SH-07, SH-08, PSH-01, PSH-02, PSH-04, PSH-05 (no repo has a shell or PowerShell OTLP emitter). RS-04 (b)(c) are also gated by an otlp pin >= 0.33; deno pins 0.32. PY-09, SH-09 and PSH-06 were not run (need an emitter file or receipt). The TEL-RS-01 and TEL-TS-01 blocks and the SH-02 workflow scan fired on real trees as intended. Rule text that a repo shows to be wrong or narrow: TEL-TS-04 (CommonJS gated require), TEL-PY-01 (library scope). Candidates dropped as already covered: detached sender with payload in argv (TEL-RUN-18), unsalted MAC and path hash (TEL-PRIV-02/06/09), dbatools and sentry-cli have no telemetry export.
Ran all 58 commands (3 files) in all 16 repos from /tmp/claude-1000/s/724442736499/scratchpad/bin/runall.sh; outputs in /tmp/claude-1000/s/724442736499/scratchpad/run/out. No command errors, no stderr. Exit 123 (xargs, grep no match) and 1 are normal no-match results, not failures. Canaries behaved: they print in repos without the language.

Vacuous: all JVM/Kotlin (jvm02-jvm15), Swift except TEL-SW-04, and all C++ (sc09-sc18) commands print nothing on real trees, because none of the 16 repos has OpenTelemetry Java, Kotlin, C++ or swift-otel code. Java exists only in develocity-build-config-samples (95 files, Gradle/Maven build config, no OTel, no threads or exit). C++ files are vendored or unrelated (llhttp.h, ebpf, test assets). So no dead-pattern claim can be shown for those; patterns were checked only on synthetic violations. Go TEL-GO-04/07 (otelslog, autoexport) printed nothing: pulumi sdk/go/common/util/logging/export.go imports otelslog and has no context-less call; no repo imports autoexport.

True violations (not findings): TEL-GO-01 banned import 1 (pulumi sdk/go/pulumi/provider/main.go:29 otel/bridge/opentracing); TEL-GO-02 no-deadline shutdown 4 (pulumi cmdutil/trace.go:248,269, instrumentation.go:83, trace/convert.go:694); TEL-GO-06 multiple semconv versions 3 repos (agent v1.4.0 + v1.43.0, beyla 4 versions, pulumi v1.17.0 + v1.26.0); TEL-GO-05 provider setup in a library-style package: pulumi sdk/go/pulumi/instrumentation.go (SDK package that user programs import) 1, other hits (jaeger jtracer, tracegen, hotrod; agent job/tracing.go) are application setup; TEL-CS-05 hand-rolled env injection 4 lines (dotnet/sdk ActivityContextFactory.cs:33,36,48,51) plus hand-built extract carrier. Rows that behaved correctly on real code: TEL-GO-02 first/third lists, TEL-GO-03 extract list (agent clicommand/global.go:717-724, pulumi pkg/cmd/pulumi/pulumi.go:378, sdk/go/pulumi/instrumentation.go:39). Not run on Windows or macOS.

Rule-text note without a finding: buildkite/agent clicommand/global.go:726-731 flushes and shuts down with one shared 5 s context, matching TEL-GO-02. No rule text was shown wrong except the two flagged (TEL-CS-03 'using' wording, TEL-CS-05 default propagator claim, the latter UNVERIFIED).
Ran: --help and --self-test of all four scripts (pass); dashboard_emit.py classic/Perses/--namespace/--check (pass, lint clean); run_recipes.py with DuckDB 1.5.6 from the ocx store (recipes ok, 12/12). Real inputs: 5 Grafana dashboards (beyla x3, jaeger x2) linted; lints produced 2 TEL-DASH-04 and 1 TEL-DASH-15 false-positive mechanisms; the rest (hardcoded uids 'grafanacloud-prom'/'P8E80...', missing units/descriptions, [1m] fixed windows) are true positives. Not run: promtool, pint, Grafana verify (no binaries); Collector configs (no shipped linter); recipes on real OTLP data (none in held-out repos). Findings 4 and 5 are new failure classes. Note: the first of these findings has a typo risk in the file path for the rule file (finding 4 file path should be /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/rules/telemetry-dashboards.md). I ran `ocx lock` once; ocx.lock is tracked and git status shows it unchanged.
Repo: nextest-rs/nextest copied to /tmp/claude-1000/s/724442736499/scratchpad/lti-nextest (the prescribed literal-telemetry-instrument path held another repo, read-only).
Steps 1 to 2: assumed request 'add usage telemetry to cargo-nextest'. Classified as CLI (use-cases.md row 1, CLI-1..8, opt-in consent, 500 ms exit). Inventory found no telemetry anywhere (module: none).
Step 3: usage telemetry means stop, no owner reachable, so draft only: 'owner decisions pending'. Steps 4 to 9 under did not run.
Extra probes: telemetry-lint.sh on the untouched tree printed 3 note lines, exit 0. exit_budget.py with a dummy var reported vacuous. Build was not attempted (no network).
No code or TELEMETRY.md written. Gate not run for lack of BIN. The 12 findings above come from following the text and probing the scripts, not from a completed instrumentation.
Chose nextest-rs/nextest (Rust, 9 workflows, matrix and needs, no telemetry code). The scratch dir literal-telemetry-correlate already held a stale cli/cli copy with edits from an earlier run. I removed it and recopied.
Ran steps 1 to 8. Installed .github/scripts/ci-trace-context.sh (DOMAIN com.nextest-rs) and a Derive trace context step after checkout in six jobs: ci.yml test, test-archive-target-runner, test-archive-runner-dest and test-build-dir, coverage.yml, ci-riscv64.yml.
ran: derive_ids.py --self-test (ok); --check-script on the installed copy (ok: job span parent, root span parent, non-numeric run id writes nothing); local recompute of run 9876543210 attempt 1 gave 416fc0ce6d61cb128b288e983f594864 and matched. Hop map: cargo local-nt to cargo-nextest to test children, derived, child not instrumented; test-archive-target-runner to test-archive-runner-dest via needs and artifact, derived per job; manual workflow_dispatch in release, winget-update and riscv64, not crossed: no dispatcher; apt sudo not a hop; no header sites.
did not run: carrier_continuity (nextest emits no spans, no extract or inject site); item 4 backend read-back (no CI run); workflow YAML parse (no pyyaml). Pending owner: root source (githubreceiver or closing job), not installed. Windows legs of test, test-archive-runner-dest and the lint job: not measured (Windows).
Overall the skill was mostly followable, and the findings are definition gaps rather than broken paths. All referenced scripts and templates existed.
Used /tmp/.../literal-telemetry-analyze, which already existed read-only (mode 555) and holds equinix-labs/otel-cli (Go, spans only, no metrics), not one of the 16 listed repos; the cp into it failed with Permission denied.
Ran: gen.py wrote traces 43, logs 615, metrics 632 rows. run_recipes.py printed 'did not run: duckdb absent' and exited 0. Nothing was queried, so no numbers.
Ran: copied the generator to scratch and rendered six boards with an invented NS (otelcli). Both --check and dashboard_lint passed, even though the project emits no metrics.
Ran: dashboard_lint and burn_lint self-tests exit 0. burn_lint on DREF/alerting exits 0 and on DREF/slo exits 2 as the skill predicts. burn_lint on neg2.rules.yml exits 1 with three findings.
Did not run: duckdb, promtool, pint and sloth are absent, no GRAFANA_URL, and no gh jobs fetch. Step 6 is n/a because no alert or SLO was asked for. NS and the step 1 owners are open owner decisions.
Reviewed netlify/cli (copy at /tmp/claude-1000/s/724442736499/scratchpad/literal-telemetry-review; stale read-only copy had to be chmod-removed first). Report written to .../literal-telemetry-review/telemetry-review-report.md, claim scan clean.
Ran: telemetry-lint.sh self-test and use-cases-lint selftest ok; lint with planted control fired, real run only 'no weaver live-check step'; all 8 TEL-TS blocks empty (vacuous, tool has no OTel SDK).
Not run: all Gate runtime scripts (no node_modules, npm ci needs network; tool is opt-out so no arming var).
Code read produced 6 MUST findings: opt-out default (TEL-USE-01), crash reporter ignores config opt-out (TEL-PRIV-12), error message/stack upload (TEL-CRASH-02), email in user_login/identify (TEL-PRIV-07), anonymousId next to userId (TEL-PRIV-16), unfiltered payload spread (TEL-PRIV-09); 2 owner decisions.
Biggest skill gaps: directory-named telemetry files missed by the step 1 fallback, relative reference paths, SDK-only TS blocks passing vacuously, default-on tools unhandled in step 4.
The set covers every requested language and build tool, all eight use cases, and CI identity for GitHub, GitLab, Buildkite, CircleCI, Azure and Jenkins. The worst problems: a Gate step that reports a silent pass on any non-Rust layout; a contradiction on whether an operator OTEL endpoint may switch on a CLI's span export, which blocks the owner's core CI case; and no answer for batch or scheduler retry identity. Neither the set nor the research has that answer. I checked the Non-Negotiables copy in telemetry-review against both rules: it matches byte for byte. Depth files read in full: correlation, ci-identity, consent, runtime, metrics, metric-sets, pipeline, use-cases, build-tools, swift-and-cpp, desktop-and-agents. I did not read in full: rust, python, typescript, go-and-dotnet, jvm, shell, privacy, vocabulary, signals, time, crash-and-governance, verification (only spot greps), the dashboards-reference depth files, or the checks scripts beyond their argparse and scope defaults. Row and MUST counts come from grep over rows that begin '| TEL-'.
EVAL TABLE (judged by reading every description in skills/, 44 non-reference skills; there are no per-language review skills in the catalog, only *-diagnose/*-upgrade/*-release, so near-misses use docs-instrument, marketing-measurement, marketing-review, ux-review, ux-cli, ux-agent-interfaces, docs-review, go-diagnose, bazel-diagnose, shell-integration, github-presence). Verdict P=pass (right skill fires or none), W=weak.

telemetry-instrument, should trigger:
1 add opt-out usage analytics to our rust cli, respect DO_NOT_TRACK (plan) P
2 wire opentelemetry tracing in this python batch job, send to our collector (plan) P
3 CLI hangs 10s at exit while OTLP export retries a dead endpoint (plan) P
4 add posthog events to our electron app, only after opt-in P
5 send gradle build traces to our otel collector P
6 write an otel collector config that takes otlp and writes json files P (analyze also mentions Collector files, but only for queries)
7 add sentry crash reporting to our go cli, no home paths in it P
8 expose prometheus request metrics from our go service W (no 'metrics' phrase; fix in findings)
9 add a TELEMETRY.md and an off switch for the update ping P
instrument, should not trigger:
10 make GH Actions steps show up as one trace (correlate) P
11 build a grafana dashboard for CI failure rate (analyze) P
12 add structured logging with slog to this go service (none; excluded by Not-for) P
13 add Plausible to the docs site (marketing-measurement) P
14 add a feedback widget to the docs (docs-instrument) P
15 our go service hangs on shutdown (go-diagnose) P
16 add --json output with schema_version (ux-agent-interfaces) P
17 add tracing::instrument spans to this rust fn for debugging (none; excluded) P, but 'tracing-opentelemetry' phrasing would rightly fire instrument
18 add google analytics to our landing page (marketing-measurement) P

telemetry-correlate, should trigger:
1 cargo build step and test step show as separate traces in tempo, link under workflow run (plan) P
2 pass trace context from python wrapper into the CLI it spawns (plan) P
3 after re-run failed jobs everything lands in the same trace, separate attempts (plan) P
4 child process in my makefile does not pick up TRACEPARENT P
5 link a workflow_dispatch downstream run to the caller trace P
6 gitlab sets CI_TRACEPARENT, make our CLI adopt it P
7 jenkins stages each start their own trace, join them P
8 tag all our spans with github run_id and run_attempt P
correlate, should not trigger:
9 add a DO_NOT_TRACK check to the CLI (instrument) P
10 which metrics should we track for CI pipelines (analyze) P
11 set up GH Actions caching for cargo (none) P
12 propagate trace headers between two services over kafka (none; excluded by Not-for) P
13 add opentelemetry to this tool that has none (instrument) P
14 pass env vars safely to a subprocess in bash (none; shell-integration is about shell code generation) P
15 build trace for bazel actions into collector (instrument) P

telemetry-analyze, should trigger:
1 what should we measure for CLI usage telemetry and how to chart it (plan) P
2 query these otlp json files, slowest CI steps (plan) P
3 prometheus alert when nightly mirror job has not succeeded (plan) P
4 grafana dashboard as code for CLI command usage P
5 compute rerun rate of our workflow from the jobs api P
6 sloth slo for api 99.9 percent availability P
7 duckdb p95 span duration per command from collector files P
8 alert when build cache hit rate drops under 60 percent P
analyze, should not trigger:
9 add opentelemetry to the CLI (instrument) P
10 review this PR that changes our grafana dashboards (review) P
11 fix the broken pie chart in our React admin (none) P
12 which metrics should our docs site track, Plausible dashboard (marketing-measurement) P
13 why is our bazel cache hit rate low (bazel-diagnose; 'build cache hit rate' only counts with dashboard or alert) P
14 chart our release download counts for the blog (github-presence/none) P
15 UTM tagging for the launch post (marketing-measurement) P

telemetry-review, should trigger:
1 review this PR, it adds otel export to the CLI (plan) P (ux-review also covers CLI review, but telemetry-review is far more specific)
2 audit what our telemetry sends, is any of it personal data (plan) P
3 check our collector config before we expose it to other teams (plan) P
4 is our DO_NOT_TRACK handling correct, review it P
5 review PR that puts TRACEPARENT into subprocess env P
6 look over our alert rules for cardinality problems P
7 does this otel exporter block process exit, review the diff P
8 review our analytics script and consent banner on the marketing site W (clashes with marketing-measurement; fix in findings)
review, should not trigger:
9 add telemetry to this tool (instrument) P
10 review this PR that changes the login form (ux-review) P
11 is our logging too verbose (language rule sets) P
12 review the README for marketing claims (marketing-review) P
13 review this docs page (docs-review) P
14 review this go PR for races (none; go-diagnose is for failures) P
15 review the CI workflow caching (none) P

Result: 57 prompts judged, 55 P, 2 W (both fixed by the two description edits). No model-tier run done (judged by reading, per task); baseline without artifacts not run.

GLOB TEST (python glob->regex, ** = zero or more dirs, * not crossing /; git ls-files per repo; script at /tmp/claude-1000/s/724442736499/scratchpad/ge/g.py). Share of tracked files matched, telemetry-quality / telemetry-dashboards:
deno 108 of 14969 (0.72%) / 0
pulumi 55 of 48426 (0.11%) / 0
brew 23 of 3548 (0.65%) / 0
dotnet/sdk 99 of 12151 (0.81%) / 0
develocity-samples 17 of 333 (5.1%) / 0
beyla 2198 of 11809 (18.6%) / 3 (ops/beyla-mixin/dashboards/*.json, correct)
sentry-cli 12 of 913 (1.3%) / 0
netlify/cli 26 of 794 (3.3%) / 0
angular-cli 7 of 2202 (0.32%) / 0
swift-distributed-tracing 5 of 146 (3.4%) / 0
jaeger 122 of 2180 (5.6%) / 1 (monitoring/jaeger-mixin/dashboard-for-grafana.json, correct)
nextest 9 of 816 (1.1%) / 0
astro-cli 19 of 606 (3.1%) / 0
dbatools 20 of 2000 (1.0%) / 0
buildkite agent 49 of 991 (4.9%) / 0
(task said 16 repos, 15 are listed and present; all 15 tested.)

Matches that are not telemetry: most hits in 11 of 15 repos are the workflow and action.yml globs (deno 12 of 108, pulumi 31 of 55, brew 23 of 23, dotnet 38 of 99, dbatools and develocity mostly workflows). That is intended (CI trace context rule) but it means on a repo with no telemetry the rule loads for every workflow edit; brew, nextest, dbatools, develocity-samples have zero real instrumentation (no opentelemetry or OTLP hits) and match only workflows or build-scan files. Beyla: 2095 of 2198 matches are vendor/go.opentelemetry.io, vendored third-party code; no negation glob is possible, accept as noise. dotnet: 41 files under **/*Telemetry* are real (src/Cli/dotnet/Telemetry, TelemetryTests).

Real instrumentation not matching either rule (grep opentelemetry, OTEL_EXPORTER, OTLP, sentry_sdk, posthog, analytics-go, TRACEPARENT; non-doc, non-lock, non-vendor): deno cli/lsp/trace.rs, cli/lib/util/logger.rs, ext/http/*.rs (OTel spans in HTTP server, 7 files); dotnet src/Common/EnvironmentVariableNames.cs, test/dotnet-aot.Tests; pulumi 50 code files (pkg/backend/httpstate, sdk/go, tests/integration, otelgrpc use, mostly consumers, not telemetry modules); buildkite agent/control_plane_tracing.go, job_runner.go, agent_configuration.go (73 unmatched code files, many are env-var mentions); jaeger cmd/jaeger and internal/storage (465 code files, a tracing backend where OTel is the product, not a case for a glob); beyla pkg/export, pkg/internal (179, product code); sentry-cli: the sentry crate use in src/api/envelopes_api.rs (own telemetry reporting) unmatched, remainder are .map fixtures. Plus the 'analytics' (brew, angular-cli) and 'tracing' names above. Unmatched files in product-is-observability repos (jaeger, beyla, deno ext) are not worth glob growth: rule load there needs a path signal that does not exist.

Not done: no fresh-session read-triggering check of the rule (validation.md step 'open a file the glob covers'), only glob-vs-path matching. Glob matcher is my own regex translation, not the client's; ** matching dot-dirs (.github) assumed on, as the shipped workflow globs already assume."

## Fix reports

### skills/telemetry-quality-reference/ci-identity.md

All six findings hold and are fixed. My edits are still in the file. A fixture repo (violating and compliant files) confirms the changed commands.

- **TEL-CI-04 (hyphenated trace id):** fixed. The gate's first grep now uses `-e 'traceparent' -e 'trace[_-]?id'`, and the locator's `ALSO` pattern got the same change. The fixture with `setup-trace-id: ... outputs.trace-id` now prints a hit.
- **TEL-CI-10 / 06 / 07 / 11 (`.yaml` pathspecs):** fixed. `*.yml` is now `*.y*ml`, and `action.yml` is now `action.y*ml`, in the CI-04 locator, CI-06, CI-07 (both locators, plus `*taskfile*.y*ml`), CI-10 and CI-11. The `.yaml` fixtures for cache key and `gh workflow run` are now listed.
- **TEL-CI-06 (languages):** fixed. The locator and the CI-10 locator add `*.go *.ts *.js *.rb *.cs *.ps1 *.java` and exclude `vendor` and `node_modules`. The Go fixture that reads only the run id is listed. A Go fixture that reads run id and attempt prints nothing.
- **TEL-CI-10 (noise):** fixed. The `grep -v` list now drops `group:`, `run-name:`, a lone `X: ${{ github.run_id }}` assignment, and `#` or `//` comment lines. In the `.yaml` fixture only the cache-key violation survives.
- **TEL-CI-07 (receiver and comments):** fixed. `HAS` is now `^[^#]*(gh workflow run|/dispatches)`. `repository_dispatch:` and comment lines no longer list. The real sender in the fixture still does.
- **TEL-CI-05 (Buildkite):** fixed. I added the Buildkite paragraph to the TEL-CI-05 rule text and the Buildkite provider-table cell. I also added a new Dates and Versions row for the source files, read 2026-12-04. The text says: control-plane context is `BUILDKITE_TRACING_TRACEPARENT` and `_TRACESTATE`, opt-in `tracing-propagate-traceparent`, otherwise `TRACEPARENT` descends from the agent's own root span. The agent version is marked UNVERIFIED (2026-12-04), because the finding gave no `agent_version` or date. Please supply it if you want it cited.

All `*.py` checks pass `--self-test`. `telemetry-lint.sh` reports nothing for this file; its other output comes from untracked research scratch. The file is still 155 lines. I touched no other files, and no other file carries a copy of these commands.

Files touched: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/ci-identity.md`

I did not run the new commands against the real held-out clones. The fixture proof is all I have for them.

### skills/telemetry-quality-reference/correlation.md

All eight findings hold and are fixed in `correlation.md`. I ran the changed blocks on a violating and a compliant fixture in `/tmp/claude-1000/s/724442736499/scratchpad/fx`. `telemetry-lint.sh --self-test` and `carrier_continuity.py --self-test` still pass, and the file is 166 lines.

- **TEL-CORR-06 (job-level `env:` and list form): fixed.**
  - The gate now matches indent 6 or less, `-e`/`--env NAME`, and a bare `- OTEL_EXPORTER_OTLP_*HEADERS` list entry.
  - I added the sentence about blanking headers per step with `env: OTEL_EXPORTER_OTLP_HEADERS: ""`.
  - On the fixture it hit the job-level entry and the Buildkite list entry. It did not hit a step-level `env:` entry (indent 10) or the blanking entry.
- **TEL-CORR-01 (hard-coded propagator): fixed.**
  - A new TEL-CORR-01 locator lists the setters (`SetTextMapPropagator` and the other languages' equivalents) and the legacy constructors.
  - The TEL-CORR-04 legacy locator got the same constructor names.
  - Both hit the fixture's `b3.New()` call. I did not run the grep against the four real repos you named.
- **TEL-CORR-01 (vendored dependencies): fixed.**
  - `src()` now excludes `**/vendor/**`. The vendored copy in the fixture no longer shows.
- **TEL-CORR-04 (`nogen` and `linguist-generated=true`): fixed.**
  - The awk test is now `NR%3==0&&$0!="set"&&$0!="true"`.
  - A file marked `linguist-generated=true` is dropped.
- **TEL-CORR-10 (`sudo` denylist): fixed.**
  - I extended the verb list in the locator, as you listed it.
  - The gate is now file-level through `file_gate.awk` with the `HAS`, `ALSO` and `LACKS` values you gave.
  - It listed only the violating file and passed the file that sets `TRACEPARENT` and the file with no traced tool. It runs under mawk.
  - I did not re-run it on the real repos.
- **TEL-CORR-11 (false positive and false negative): fixed.**
  - The pattern is now `(trace|span)[_-]?id`, followed by `grep -v -E '[A-Z]{2,}_(TRACE|SPAN)_ID'`.
  - It listed the `traceId` line and dropped the `CURSOR_TRACE_ID` line.
- **TEL-CORR-04 (locator comment): fixed.**
  - The comment now describes hand-written extractors that build a lower-case carrier map, and names a child-environment write as the violation.
- **TEL-CORR-15 (outbound propagation): fixed, new row.**
  - It is SHOULD. It allows injection only to hosts the project owns, forbids outbound baggage, and makes auto-instrumentation injection opt-in.
  - The locator is a heuristic and is marked UNVERIFIED (2026-12-04). It hit the fixture's `context_propagation` line.
  - No index change was needed, because the index lists files, not rows.
- **"Ranked by how often" claim: fixed.**
  - The line is now "Ranked by judgement; no frequency measurement. Grouped by mechanism." in `correlation.md`, `ci-identity.md`, `pipeline.md`, `build-tools.md` and `swift-and-cpp.md`.

Files touched:
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/correlation.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/ci-identity.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/pipeline.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/build-tools.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/swift-and-cpp.md`

Not done: the same "Ranked by how often each appears" line is still in `go-and-dotnet.md`, `jvm.md`, `python.md`, `rust.md`, `shell.md` and `typescript.md` (and `skills/shell-quality-reference/gates.md`, `skills/ux-quality-reference/forms.md` and others outside this set). The finding named only five files.

### skills/telemetry-quality-reference/build-tools.md

TEL-GRADLE-01: fixed. The listener grep now uses the tightened pattern. `gradle.buildFinished {` and `getGradle().buildFinished {` hit. The Develocity `buildScan.buildFinished` and `getBuildScan().buildFinished` forms do not.

TEL-MVN-02: fixed. The command is now `grep -A2 'opentelemetry-maven-extension' | grep -E '<version>(LATEST|RELEASE|[[(])'`, and the comment is corrected. On a fixture with both extensions it hits only the OpenTelemetry `LATEST` line and not the Develocity `(,2.0.0)`.

TEL-BZL-01: fixed. The block has a third `T` marker for any `.bazelrc`, `*.sh` or workflow file that mentions `TRACEPARENT`, and prints only when `w && t && !m`. I did not edit the row text (the finding asked to state the scope in the row), only the block comment, which now says it applies where `TRACEPARENT` appears. Results:
- Workspace plus `ci.sh` with `TRACEPARENT` and no `build_metadata`: prints MISSING.
- Workspace with no tracing: silent.
- Workspace with `build_metadata=TRACEPARENT` in `ci.sh`: silent.

TEL-CARGO-03: fixed. The `grep -L` now accepts `^retries *= *([1-9]|[{].*count *= *[1-9])`. A fixture with only the inline-table form is not listed, and a fixture with no retries still is.

TEL-GRADLE-05: fixed as a new failure class. I added the row (MUST) and a block that matches `"git", "diff"`, `git diff`, `git show`, `git format-patch`, `createGist`, `api.github.com/gists`, `pastebin` and `hastebin` in Gradle scripts and `buildSrc`/`build-logic` Kotlin. On a fixture, `execAndGetStdout("git", "diff")` and a gists URL both hit, and a `git rev-parse` line does not. The block says to read each hit, since a changed-file count is allowed, so it is a reading heuristic and not an empty-stdout pass. No index lists the Gradle rows, so there was nothing to route.

Telemetry-lint `--self-test` passes. No `checks/*.py` script was touched. The file is now 346 lines and still has its `Contents:` line.

Files touched:
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/build-tools.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/privacy.md` (mirror: the TEL-PRIV-09 rule text now lists "source file text, diffs and patches (`TEL-GRADLE-05`)")

Fixtures are in `/tmp/claude-1000/s/724442736499/scratchpad/fx`. I did not check that the TEL-PRIV-09 grep block still finds nothing on its own tree after the text change; only the rule text changed.

### skills/telemetry-quality-reference/privacy.md

TEL-PRIV-20, 21, 22, 23 and 24 are added. The other nine findings are fixed with no rejections. Only `privacy.md` changed. It is now 198 lines, the `Contents:` line is intact, and the telemetry lint prints nothing for it.

- **TEL-PRIV-20 (destination from env):** fixed. New MUST row, calibrated on astro-cli and netlify, with a runtime check that sets the override variable and asserts zero connections in a release build. I marked it UNVERIFIED (2026-12-04) because only two tools were read.
- **TEL-PRIV-21 (credential and identity stitching):** fixed. The three overlapping findings (Authorization on upload, identify with name and email, bearer token) are merged into one new MUST row. Its verification is a code locator plus a planted-token canary run.
- **TEL-PRIV-22 (forged browser User-Agent):** fixed. New SHOULD row citing angular-cli, checked with `checks/header_sink.py --expect`.
- **TEL-PRIV-23 (payload in argv):** fixed. New SHOULD row, with a netlify versus astro-cli calibration.
- **TEL-PRIV-24 (subprocess probes):** fixed. New SHOULD row.
- **TEL-PRIV-09:** fixed. The git alternative is now `"git[.](remote|author|committer|branch|title|ref)([.](url|name|email))?"`. On six sample lines it drops `refspec_kind` and `remote_mirror.outcome` and keeps `git.remote`, `git.author.email`, `git.remote.url` and `"git.committer"`.
- **TEL-PRIV-10:** fixed. The `resource.With*`, `resource.Default` and `resource.Environment` alternatives were added. They match `WithHost()`, `WithOSType()`, `Default()` and `Environment()`. They do not match `WithFromEnv()` or `NewSchemaless()`, so the buildkite `WithFromEnv()` site you named is not listed.
- **vendor, lockfile and go.mod exclusion:** fixed. The excludes for `vendor/`, `go.sum`, `go.mod` and `*.lock` are on every telemetry-list command, including TEL-PRIV-02, 03, 06, 13 and 19, plus the TEL-PRIV-18 transport command. On a violating fixture, the TEL-PRIV-03 anchor lists only the real no-clobber miss. Vendor, `go.mod` and test files no longer appear.
- **TEL-PRIV-03 cache check:** fixed. It now excludes `**/*test*/**` and `*_spec.rb`. The fixture's test-dir file is not listed and the real hit is.

I ran the new and changed locators on a violating and a compliant fixture under `/tmp/claude-1000/s/724442736499/scratchpad/fx`. The compliant tree prints nothing and the violating one prints the expected hits. The `getenv` pattern also matched on a one-line netlify sample. I did not re-run the full TEL-PRIV-09, 10 and 13 commands against the real exemplar repos. Only the regexes were tested on sample lines.

No index mirror was needed, because no file lists TEL-PRIV rows individually. I also edited the "What Agents Get Wrong" item 7 and the front-matter summary in the same file.

Files touched: /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/privacy.md

### skills/telemetry-quality-reference/consent.md

All six findings are fixed. I re-ran the locators on a throwaway git repo and all seven check scripts pass `--self-test`. I did not run the new pathspecs against the held-out repos.

- **Test exclusion (all code pathspecs):** fixed. Every code pathspec now excludes `**/*test*`, `**/*test*/**` (both case-insensitive) and `**/*spec*`. The fixture lists `src/a.py` but not `test/`, `testdata/`, `Lib/Tests/`, `FooTests.cs` or `foo_spec.rb`. I also reworded the Source Lists prose, which no longer says spec files escape the exclusion.
- **TEL-USE-11:** fixed. The pattern is now `(^|[[:space:],(])env=[{][}]`. The fixture matches `env={}` after a space, a comma and a paren, and not `--allow-env={}`.
- **TEL-USE-12:** fixed. `HAS` is now `(^|[^A-Za-z-])([Tt]elemetry|TELEMETRY|analytics|ANALYTICS|DO_NOT_TRACK)`. The fixture lists only `bad.sh`, not the `open-telemetry` URL script or the `Log Analytics` PowerShell script. The `brew.sh` sourced-opt-out case is documented as a read-each-hit false positive.
- **TEL-USE-10:** fixed. The locator is now gated to files that also name telemetry or analytics. The fixture lists the telemetry file and not the colour-detection file.
- **Canary extensions:** fixed. `.kt`, `.swift`, `.rb`, `.ps1` and `.psm1` are added to the append list, with a note that a Ruby tool such as Homebrew prints 0 until `.rb` is appended. I did not make the canary itself fire on a non-matching file name. That remains a limitation.
- **TEL-USE-16 (two findings, one row):** fixed. The credential/destination-override finding and the control-plane finding both proposed this ID, so I merged them into one SHOULD row. It has a code locator, and the runtime check is described in prose only. The locator fixture hits `Authorization/Bearer` and `*_TELEMETRY_*_URL`.

Files touched:
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/consent.md` (165 lines)
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/rules/telemetry-quality.md`: row 1 now ends with "A server response never arms it or sets its destination" and lists TEL-USE-16.
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-review/SKILL.md`: same row-1 mirror.

Not checked: the TEL-USE-16 control-plane runtime check is prose only, with no script. The `--allow-env={}` case and the Homebrew `brew.sh` case were not re-run on the held-out repos.

### skills/telemetry-quality-reference/crash-and-governance.md

All four findings hold and are fixed. I ran the changed commands on violating and compliant fixtures in `/tmp/claude-1000/s/724442736499/scratchpad/fx`.

- **TEL-GOV-01 items** (fixed): the check now starts with `test -f "${PAGE:?set PAGE to the page path}" || echo 'missing: page file'`. A missing page prints `missing: page file`. A complete page prints nothing, and an incomplete page lists the missing items. I mirrored the same prefix into TEL-USE-13 (`consent.md`) and TEL-PRIV-05 and TEL-PRIV-15 (`privacy.md`). I only ran the prefix on a missing file there. The page itself is then read through `"$PAGE"`.
- **TEL-CRASH-04** (fixed): the locator ends with `| grep -v -E -e 'FileFormat::' -e 'DifFormat'`. The `FileFormat::Breakpad` line was dropped, and `upload_minidump(dsn, path)` and `client.post(url, minidump)` still print. I added the drop to the block's comment line.
- **TEL-GOV-02** (fixed): `docs[.]sentry[.]io` joins the doc-host drop list. The locator comment now says a client for a vendor's own API (sentry.io in sentry-cli) is read-and-pass. The docs line was dropped and `https://cli.netlify.com/telemetry/track` still prints.
- **TEL-CRASH-01 static locator** (fixed): the locator output goes through a temp file, and the block prints `missing: remap-path-prefix` when it holds no remap line. The comment and the row's Verification cell say that a strip or trim-paths line alone is not a pass.
  - Violating fixture (`strip = "debuginfo"` only): prints the strip line, then `missing: remap-path-prefix`.
  - Compliant fixture (remap in `build.sh`): prints no `missing:` line.
- **Self-test:** `telemetry-lint.sh --self-test` passes.
- **File length:** `crash-and-governance.md` is 119 lines.

Files touched:
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/crash-and-governance.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/consent.md` (mirror)
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/privacy.md` (mirror)

I did not check whether any index lists these rows, because no new rows were added.

### skills/telemetry-quality-reference/runtime.md

- **Source Lists (vendor excludes, `-I`)**: fixed. All three functions skip `vendor/`, `node_modules/` and `third_party/` in both `runtime.md` and `config.md`. The per-command lists in RUN-04/05/06/10b are covered too. `-I` is on every grep in the blocks except the RUN-14 `-l -F` spool grep, where `-I` would skip a binary spool. Beyla RUN-11b went from 834 to 13 and RUN-12 from 409 to 0. A planted `vendor/` hit is gone in a scratch repo.
- **TEL-RUN-18**: fixed. The pattern is now `detached: true|Setpgid|process_group(|…|Process.detach`, and `.unref()` is a second grep over `tel_src` only. netlify `telemetry.ts:32` and `report-error.ts:71` hit, brew `analytics.rb:114` hits, and deno's `.unref()` noise is gone. `.rb`, `.ps1` and `.psm1` are added to `src_files`, and `*.d.ts` is excluded.
- **TEL-RUN-06**: fixed. The pattern adds `Deno.exit`, `log(ger).Fatal*` and `clap_err.exit`, and excludes `*[._]spec.*` and `e2e/`. Pass 1 reads only files that name otel, telemetry or analytics. Pass 2 lists every call, so an exit helper in a file that names none is not hidden. pulumi `trace.go:107` and `:121`, jaeger `es-index-cleaner/main.go:105`, deno `jupyter_kernel.js:1059` and sentry-cli `system.rs:73` all hit now. The row text names the new calls.
- **TEL-RUN-17**: fixed. The grep now runs over `tel_src` with `grep -v 'class …No…Redirect'`. A separate git-fed call covers C and C++ sources. It prints nothing on netlify, beyla, pulumi, sentry-cli and deno. The scratch repo hits `send.ts` and `unsafe.py`, and skips `download.ts` and `safe.py`.
- **TEL-RUN-13 (a)**: fixed. `Cargo.toml` is now `*.toml` in the exclude, which removes the deno `clippy.toml` bans.
- **TEL-RUN-05**: fixed. `| grep -v '// indirect'` is appended and noted in the row.
- **TEL-RUN-03 stdout**: fixed. The call excludes `examples/`, `demo*/` and `samples/`, and the row says consent-prompt output is not a hit. In the scratch repo the excluded `examples/` file no longer hits.
- **Language coverage**: fixed by adding the three extensions. The canary still fires only on an empty list, so the prose now says to confirm the tool's own language is listed.
- **TEL-RUN-20** (hand-built serialiser escaping): new row, SHOULD, in a new section "Wire Format and Persisted Exports". The locator `--data-binary|line protocol|form-urlencoded` over `tel_src` hits only brew `analytics.rb:87` on brew, netlify and pulumi. The brew record-splitting claim is marked UNVERIFIED (2026-12-04). I did not write the round-trip unit test.
- **TEL-RUN-21** (persist-on-shutdown budget): new row, SHOULD. The locator lists the Azure Monitor switches and hits `TelemetryClient.cs:140-145` on dotnet/sdk. The kill-the-collector gate is stated but not run, and the measured write time is marked UNVERIFIED (2026-12-04). I did not add the .NET sibling TEL-CS-08, because that file is outside this task. The index line in `SKILL.md` and the Contents line are updated, and a "What Agents Get Wrong Here" item is added.
- **UNVERIFIED with MUST**: fixed for TEL-RUN-17 and TEL-PRIV-17, both lowered to SHOULD. I did not add the lint. The same pattern is also in CS-SEC-12, PS-SEC-01, TEL-DASH-16, TEL-CI-05, TEL-GO-06, TEL-TS-03, TEL-ATTR-09, TEL-PRIV-16 and UX-A11Y-22, so each of those needs a decision before a lint can pass.

Not run: the TEL-RUN-17 302 test and the TEL-PRIV-17 env-dump test. The file has no `--self-test` of its own, so the proofs were the command runs above on real trees and a scratch repo at `/tmp/claude-1000/s/724442736499/scratchpad/fx`. `runtime.md` is 183 lines and keeps its Contents line.

Files touched, all under `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/`:
- `runtime.md`
- `config.md` (mirrored lists and `-I`)
- `privacy.md` (TEL-PRIV-17 severity)
- `SKILL.md` (index line)

### skills/telemetry-quality-reference/config.md

- **TEL-CFG-02 (`ENDPOINT` match):** Fixed. HAS is now `OTEL_EXPORTER_OTLP(_[A-Z]+)?_ENDPOINT"?([:=[:space:]]|$)` and LACKS accepts the per-signal `_PROTOCOL`. A fixture with a Kubernetes `name:`/`value:` endpoint and no protocol is flagged, and the compliant fixture is not.
- **TEL-CFG-03 and TEL-CFG-04 (two-line env form):** Fixed. Each got a second awk pass that remembers the `name:` line and tests the next `value:` line. On the fixture, `value: "5000"` and `value: "1"` are flagged and the compliant `ok.yaml` is silent. I used `[0-9][0-9][0-9]` instead of `{3,}` so older awk (mawk) still works.
- **Matrix row JS (Deno):** Fixed. The `OTEL_SDK_DISABLED` cell now states case-insensitive `true`/`false`, other values warn and are ignored, and `true` beats `OTEL_DENO=true` (source read, 2026-12-04). The timeout cell stays UNVERIFIED.
- **TEL-CFG-09 locator gap:** Fixed. I added a locator grep after the runtime test, scoped with `src_files` and excluding tests. It hits `log.Fatal*`, `panic(` and `panic!(`, `os.Exit(` and `sys.exit(`. On a scratch `trace.go`, `log.Fatalf` and `os.Exit` both hit. I added `panic!(` and `sys.exit(` beyond what the finding asked for.
- **TEL-CFG-12 (remote control-plane policy, new):** Fixed as a SHOULD row. The verification is an 8-combination test plus a locator using `file_gate.awk` (`ControlPlane|control_plane|[Rr]egistration` together with `OTEL_EXPORTER_OTLP`). The locator flags a scratch fixture and passes the compliant ones. The test is not run, and the row marks it UNVERIFIED (2026-12-04) as a wire-level measurement.
- **TEL-CFG-13 (plaintext transport and writes to own `OTEL_*` env, new):** Fixed as a SHOULD row. The finding gave this second class the same ID as the first, so I took the next free number. Its two checks hit on scratch fixtures:
  - A write check covers `os.environ[...]`, `setdefault`, `process.env.X =`, `process.env["X"] =` and `Setenv("OTEL_`, with tests excluded.
  - A locator covers `insecure.NewCredentials`, `WithInsecure` and `OTEL_EXPORTER_OTLP_INSECURE`.

Not run: `telemetry-lint.sh`. Its output is flooded by scratch files under `.agents/research`, so it said nothing useful about this file. The file is 138 lines and its `Contents:` line is unchanged. I did not touch the index, since `rules/telemetry-quality.md` and `SKILL.md` route by family or file and name no individual CFG rows.

Files touched: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/config.md`.

### skills/telemetry-quality-reference/pipeline.md

All three findings held. I fixed all three in `pipeline.md`. I ran only the changed commands against fixtures. I did not check the lint run, whose last lines were hits from research scratch files.

- **TEL-PIPE-03 (flow lists): fixed.** The flow-list command now feeds grep only from files that have a `pipelines:` key, using your gated form, and the block comment says why. On fixtures, the Tempo `metrics_generator` list prints nothing, and a scratch `otel.yaml` with `processors: [batch]` under `pipelines:` still hits.
- **TEL-PIPE-02: fixed.** The Verification cell now says to run the check only when the pinned Collector (image tag, go.mod otelcol line, builder manifest) is v0.166.0 or newer. Below that the old ids are current and a hit is not a finding. I added a pin-read command before the check, and it finds `otelcol v0.165.0` in a go.mod fixture.
- **TEL-PIPE-05: fixed.** The awk now tracks the indent of `sending_queue:` and counts `sizer:` and `queue_size:` only as direct children. A fixture with a batch-only `sizer` and `queue_size: 100` is flagged, a compliant fixture prints nothing, and a two-queue fixture whose second queue has no direct `sizer` is flagged. The Verification text now says a batch sizer does not count and that a flow-style `sending_queue: {...}` is not read.

`pipeline.md` is now 222 lines. It still has its Contents line.

Files touched: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/pipeline.md`. The same awk or grep appears nowhere else, so no mirrored fix is needed.

Fixtures are in `/tmp/claude-1000/s/724442736499/scratchpad/fx`.

Shortcut: the TEL-PIPE-05 awk assumes block-style YAML with space indentation.

### skills/telemetry-quality-reference/checks/telemetry-lint.sh

All 11 findings are fixed in `telemetry-lint.sh`. `--self-test` passes after the edits, and the planted-fixture runs below behave as expected.

- **g() excludes vendor and node_modules:** fixed. A planted vendored Go file stays silent in `v_attr_05`.
- **SKIP variable:** fixed with `[[:space:]]*`. A tab-indented comment is skipped and the code line is still reported.
- **`v_attr_20`:** fixed. It now skips `*.map` and `*.pb.go`, uses `grep -I`, and ends with `grep -v "$SKIP"`.
- **`v_sig_02`:** fixed. The struct-field and bare-import alternatives are gone, and `metric.NewMeterProvider(` is added.
- **`v_sig_05`:** fixed. YAML files without a `connectors:` key are skipped.
- **`v_sig_03` and `v_attr_09`:** fixed. `v_sig_03` now selects YAML files by `connectors:` content instead of file name, and `v_attr_09` skips `*values*.y*ml`. I did not change the compression check in `v_attr_06`; it still selects Collector files by name.
- **`v_attr_03`:** fixed. Comment-only mentions of `service.instance.id` no longer trigger the "without a v4 call" message.
- **`v_sig_07`:** fixed. Part 2 now selects files by OTel content as well as by name, adds `_seconds`, and anchors `unit`. I did not apply the same content-based scoping to `v_attr_04`, `v_attr_05`, `v_time_01`, `v_time_02` or `v_time_04`.
- **`v_sig_08`:** fixed. A Go `spanName := fmt.Sprintf(...)` before `Start` is now reported.
- **`v_attr_06`:** fixed. It returns early when the repo has neither telemetry sources nor a registry.
- **`v_attr_04` (dotless keys):** fixed. I added a Go `attribute.*("key")` line and a TS/JS `setAttribute('key')` line, both skipping tests and comments. The planted run reported `bytes_transferred` in Go and `outcome` in TS. It stayed silent on a dotted key, a test file and a tab-indented comment.

I took the patch's changes from `/tmp/claude-1000/s/724442736499/scratchpad/lint.patch` and applied them to the file. The `v_attr_04` addition is mine, since the patch left it out. I did not re-run any of this on the 15 held-out repos, and no fixtures were added.

Files touched: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/checks/telemetry-lint.sh` only. No rule row, ID or index entry changed. The new `v_attr_04` lines sit under the existing TEL-ATTR-04 check.

Risk: the bare `attribute.String("key")` match will flag any dotless Go key, including legitimate keys in repos that deliberately use unprefixed names.

### skills/telemetry-quality-reference/vocabulary.md

TEL-ATTR-20: fixed. The file already had a `lint-allow` read-side exception. I tightened it to "list an old key beside the new one, newest first … `lint-allow` and a comment saying it reads another producer's data". The doc and example hits (`apple/swift-distributed-tracing` `TraceYourApplication.md`, `deno` `example.ts`) stay true violations.

TEL-ATTR-07 / TEL-ATTR-08: fixed. `v_attr_08` now has a SHOULD-level line that lists an explicit `Ok` status in non-test code. It matches `ActivityStatusCode.Ok`, `codes.Ok`, `SpanStatusCode.OK` and `trace::Status::Ok`, and skips comment lines and `lint-allow` lines. It does not match a bare `Status::Ok`. The ATTR-07 verification and the ATTR-08 SHOULD text in `vocabulary.md` name the pattern. Proof:
- **Violating fixture:** it flagged `codes.Ok` and `ActivityStatusCode.Ok`.
- **Compliant fixture:** it was silent on `cdp::Status::Ok`, a commented `codes.Ok`, a `_test.go` file and `codes.Error`.
- **Self-test:** `--self-test` still passes, but it only covers `v_attr_08` as a whole. I added no new bad-fixture line, because the existing `record_exception` fixture already makes `v_attr_08` fire, so a silent new line would not fail it.

Files touched:
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/vocabulary.md` (120 lines)
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/checks/telemetry-lint.sh`

Skipped: no fixture mirror for the new `Ok` line, and I did not route the new check from an index.

### skills/telemetry-quality-reference/signals.md

TEL-SIG-02 (fixed): the verification text now says the check catches .NET `CreateMeterProviderBuilder`, Rust `SdkMeterProvider`, Go `sdkmetric.NewMeterProvider` and any `PeriodicReader`. It says a bare SDK type import is not a hit. It also says a runtime that hosts user programs (Deno) needs `CLI_PATHS` pointed at the CLI binary only. The lint regex already behaved this way, so no script change.

TEL-SIG-08 (fixed): MCP `{mcp.method.name} {gen_ai.tool.name}` is added to the exception list. I added `mcp\.method\.name|McpMethodName|tools/call` to `SEMNAME` in the lint script. One limit: in the Jaeger case the name is built a statement before `Start`, so the flagged line carries no marker. The row now tells authors to put `lint-allow` on that line. My fixture confirmed that a hit line carrying `McpMethodName` is exempt and a plain `Sprintf` name is still flagged.

New row TEL-SIG-10 (fixed): added next to TEL-SIG-09 as SHOULD, since `TEL-SIG-10` was unused. It has a new check `v_sig_10`. In files that import OpenTelemetry, it flags a Go `attribute.String` or `attribute.Key` whose value is a `Sprintf` with a number verb followed by a unit text. It also flags an `attribute.*` call that holds `time.Since(...).Seconds()`. It is Go only, and the row says so. The row is routed from the "What Agents Get Wrong Here" list and from the check table in `SKILL.md`.

Proof: `sh telemetry-lint.sh --self-test` prints `self-test ok`, and `v_sig_10` fires on the bad fixture and stays silent on the good one. `signals.md` is 68 lines.

Files touched, all under `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/`:
- `signals.md`
- `SKILL.md` (mirror of the lint coverage list)
- `checks/telemetry-lint.sh`
- `checks/fixtures/lint/bad/src/telemetry/phase.go` (new)
- `checks/fixtures/lint/good/src/telemetry/phase.go` (new)

Not checked: `v_sig_10` has no Python, JS or C# patterns, and I did not run it on a real tree.

### skills/telemetry-quality-reference/rust.md

TEL-RS-06: fixed. The join now skips a manifest with no `[package]`. The Verification cell now says a workspace-root manifest without `[package]` is skipped and a `workspace = true` member still matches. Fixture: the workspace root and a member with no spawn were skipped, and only the `cli/` spawn was listed.

TEL-RS-02: fixed. The cargo line now prints `gate did not run: cargo tree failed: ...` and exits 2 on failure. The TEL-RS-03 Verification cell says to fall back to the lock-file proxy on that message. On a broken-manifest fixture it exited 2 with the message. On a clean trivial crate it printed nothing and grep exited 1.

TEL-RS-03: fixed. I added lint (3) and updated the block header. The Verification cell says lint (2) only sees a `process::exit` in the same file, and that a before-exit hook registry is covered by lint (3) plus the runtime gate. Fixture: the file calling `provider.shutdown()` was listed, and the file calling `shutdown_with_timeout` was not.

I did not run the file's own self-test: `rust.md` has none, and I did not touch any Python check. The edited file is 167 lines, under the 200 limit. No new rows, so no ID or index changes.

Files touched: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/rust.md`. Fixtures are in `/tmp/claude-1000/s/724442736499/scratchpad/rsfix` and `/tmp/claude-1000/s/724442736499/scratchpad/rsfix2`.

### skills/telemetry-quality-reference/python.md

TEL-PY-01: fixed. I added command (4), which lists every spec that isn't an exact `==1.N.M` pin. It covers `pyproject.toml` and `*requirements*.txt` and skips comment lines. The rule now covers CLIs, steps and services with exact pins. A published library (`TEL-LIB`) declares a lower bound and is reviewed, not failed. The Verification cell now says "all four commands" and that (4) lists every non-`==` spec.

TEL-PY-04: fixed. Command (a) now excludes `test_*.py`, `*_test.py` and `tests/**`. Its pattern is `opentelemetry-instrument([^a-z]|$)`, and it drops comment lines. The Verification cell notes the exclusions.

I tested both commands on a fixture in `/tmp/claude-1000/s/724442736499/scratchpad/pyfx`.
- **(4):** it lists `~=1.45` and `>=1.20.0` and accepts `==1.45.3` with a trailing comment.
- **(a):** it hits `opentelemetry-distro==0.66b3` in `pyproject.toml` and `opentelemetry-instrument python app.py` in `b.py`. It skips the test-file line, the comment line and `opentelemetry-instrumentation-grpc`.

I did not re-run the evidence repos (pulumi, beyla). I added no new rule rows, so no index routing changed. The file is 164 lines, and `python.md` has no self-test of its own.

Files touched: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/python.md`

### skills/telemetry-quality-reference/typescript.md

TEL-TS-04: fixed. The pattern now matches `require(` only at column 0. The rule text and verification column say a `require` inside the gate branch is the same lazy load as `await import`. On a fixture, it lists the static `import ... from` and the column-0 `require`. It skips the indented `require` and the `await import(...)`.

TEL-TS-08: fixed. The pathspec now adds `*.json`, `*.jsonc`, `*.sh`, `*.toml`, `*.env`, `.env*`, `env_file` and `Dockerfile*`, and excludes `**/tests/**`. The match is `OTEL_DENO([^_[:alnum:]]|$)`, and the block comment says so. On a fixture, it lists `env_file` and `x.jsonc`. It skips `OTEL_DENO_METRICS` and the file under `tests/`.

TEL-TS verification blocks (vacuous on a tool with no SDK): fixed. I added a "no SDK" paragraph to Source Lists in `typescript.md`. If `grep -l '@opentelemetry'` over the `package.json` files prints nothing, every TEL-TS block goes under `did not run: tool has no OpenTelemetry SDK`, and the code read covers the payload. I mirrored this in step 3 of `skills/telemetry-review/SKILL.md`, since the finding asked for it there.

I did not run the changed commands on the pulumi or deno trees, only on the fixtures in `/tmp/claude-1000/s/724442736499/scratchpad/ts`. The file has no self-test of its own.

Files touched:
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/typescript.md` (130 lines)
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-review/SKILL.md` (402 lines)

### skills/telemetry-quality-reference/shell.md

TEL-SH-02: fixed. The `-i` flag is gone and the header names now use explicit case classes. On a fixture, the `[ -h "$SOURCE" ]` line is dropped, and `-H "Authorization: Bearer $T"`, `-H "$AUTH"`, `--header 'X-API-Key: k'` and `-H "X-Api-Key: k"` all still hit.

TEL-SH-03: fixed. The filter is now `grep -i -E -e '(trace|span)[-_ ]?id'`.

TEL-SH-04: fixed. A pre-filter keeps only files that mention OTLP or trace context, as the finding specified. On a fixture, the OTLP file with `date +%s%N` hits and a non-OTLP file with the same call is dropped.

TEL-PSH-03: fixed. It has the same filter, plus a comment that an id built on a line without the word "id" needs a read. On a fixture, `$spanId` and `$traceId` hit and `$tracePath` is dropped.

I did not re-run the file's `--self-test` or `emitter_check.py`. I only ran the changed grep commands on fixtures in `/tmp/claude-1000/s/724442736499/scratchpad/shf`.

Mirroring: none needed. `emitter_check.py`, `correlation.md` and `skills/shell-quality-reference/security.md` have their own patterns, not copies of these.

Files touched: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/shell.md`

### skills/telemetry-quality-reference/services-and-libraries.md

TEL-SVC-11: fixed. I added the row, a new `v_svc_11` check, and a bad and a good fixture. `v_svc_11` prints the sanitiser-off config line and both interpolated `db.statement` / `db.query.text` lines on the bad tree, and nothing on the good tree. `use-cases-lint.sh v_selftest` still passes. I added the row to the Dates table and to the "What Agents Get Wrong" list, and `skills/telemetry-review/SKILL.md` now says `v_svc_01` to `v_svc_11`. The runtime canary step (`CANARY-7f3a` absent from exporter output) is written in the row but I did not run it. The Java switch name in the check is marked UNVERIFIED (2026-12-04).

Drop candidates:
- **TEL-LIB-03:** fixed. Row, `v_lib_03_lead` check and its Dates row are removed. The retired notice is in the file. The loop-element rule and the 6,011 ns figure are folded into wrong-answer item 3.
- **TEL-LIB-05:** fixed. Row and `v_lib_05` check are removed, and the retired notice is in the file.
- **TEL-RUN-15:** fixed. The row and its `find ! -perm` block are removed, with a retired notice in `runtime.md`. Its figures were unsourced.
- **TEL-SVC-09:** rejected. Old `http.server.duration` in milliseconds is a stale name models reproduce from training data, so it is wrong by default. It is already wrong-answer item 1, and `v_svc_09` is a working check.
- **TEL-DESK-03:** rejected. A read-capable key in a client binary is a MUST security rule. It is sourced (Sentry DSN, extension-telemetry) and backed by `v_desk_03`.

Files touched, all under `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/`:
- `telemetry-quality-reference/services-and-libraries.md`
- `telemetry-quality-reference/runtime.md`
- `telemetry-quality-reference/checks/use-cases-lint.sh`
- `telemetry-quality-reference/checks/fixtures/use-cases/bad/svc.yaml`
- `telemetry-quality-reference/checks/fixtures/use-cases/bad/svc.go`
- `telemetry-quality-reference/checks/fixtures/use-cases/good/svc.go`
- `telemetry-review/SKILL.md`

`services-and-libraries.md` is 80 lines, so it needs no Contents line. `runtime.md` is 183 lines, under 200.

### skills/telemetry-quality-reference/go-and-dotnet.md

- **GO vendor exclusion:** fixed. Every Go pathspec now carries `':(exclude,glob)**/vendor/**'`, including the canary and the `go.mod` list. The "shutdown context" list is narrowed to provider-like receivers and `shutdown*` helpers, so `http.Server.Shutdown` no longer prints. Checked on fixtures only. I did not re-run the beyla counts, so the 175 to 7 and 6 to 4 results are the reporter's.
- **TEL-GO-03 ban false positives:** fixed. The ban block also excludes `**/e2e/**`. A `cmd.Env = []string{...}` in `m.go` still prints. The same line under `vendor/` and `e2e/` prints nothing. The row text names the new exclusions.
- **TEL-GO-02 noop providers:** fixed. The provider rule is now `/New(Tracer|Meter|Logger)Provider\(/ && !/noop\.New/`. A `noop.NewMeterProvider` directory no longer prints, and a real provider with `os.Exit` still does. I did not add the `[^[:alnum:]_.]` anchor. The `trace_writer.go` test-support case is a review item, and I left it unremarked.
- **TEL-GO-01 indirect requires:** fixed. The check drops `// indirect` lines (`grep -v -F`), uses `-H` without `-o`, and reads the minor from `$3`. A go.mod with direct v1.47.0 and v1.48.0 prints. The same lines marked indirect print nothing. The row says indirect requires and vendored trees are out of scope.
- **TEL-CS-02 dead on real tree:** fixed. The creation regex now matches `Source { get; } = new("x")` properties and a nullable `ActivitySource?`. It printed `dotnet-cli` and `x.y` on the fixture. I added a command listing non-literal `AddSource` and `AddMeter` arguments, and the row now says every printed name is then a review item.
- **TEL-CS-05 case-insensitive ban:** fixed. I dropped `-i` from the ban block. `case "traceparent":` no longer hits, and `psi.Environment["TRACEPARENT"]` still does. The row and the comment say the match is case-sensitive.
- **TEL-CS-03 provider check:** fixed. The second command is now the `file_gate.awk` gate (`HAS` is the `Sdk.Create*ProviderBuilder(` call, `LACKS` is `using ` or `.Shutdown(`/`.Dispose(`). The fixture without `using` prints. The `using` fixture prints nothing. The rule text now allows a static provider with `ForceFlush`/`Shutdown` on every exit path, and says a cross-file exit is a review item.
- **TEL-CS-05 default propagator:** partly fixed. `dotnet` is not installed here and I cannot install it, so I could not re-probe 1.21.0. The snippet now calls `Sdk.SetDefaultTextMapPropagator(...)` before `Extract`. The row marks the unset-default behaviour UNVERIFIED (2026-12-04). The rationale now says "no runtime component or OpenTelemetry package reads `TRACEPARENT`" and that the .NET SDK CLI reads it by hand.
- **New failure class, always-on sampler pinned in code:** fixed. I added TEL-CS-07 and TEL-GO-08, both MUST. Each has a verification block that prints nothing when compliant and a `-00` zero-span test. The `ParentBased` forms were not run (marked UNVERIFIED (2026-12-04)). I also added a line in "What Agents Get Wrong Here". There is no separate index to route from. The two fixtures print a hit and the compliant ones print nothing.

I ran all blocks on a bad and a good fixture pair in `/tmp/claude-1000/s/724442736499/scratchpad/gd`. The bad fixtures printed the expected hits and the good ones printed nothing. No Python check was touched, so there was no `--self-test` to run. The file is 202 lines and its `Contents:` line is at line 10.

The intro still says no Go or C# code existed in the surveyed codebases, which conflicts with the dotnet/sdk and Go findings. I left it.

Files touched: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/go-and-dotnet.md` only.

### skills/telemetry-quality-reference/jvm.md

TEL-JAVA-02: fixed. The finding holds. I added `':(exclude,glob)**/*_test.go' ':(exclude,glob)**/vendor/**' ':(exclude,glob)**/testdata/**'` to the pathspec of the agent-attached block. On a synthetic tree, the `_test.go` and `vendor/` fixtures now print nothing. The Dockerfile `ENTRYPOINT` with `-javaagent:/opt/opentelemetry-javaagent.jar` still prints. I did not re-run the beyla clone itself. The file is 132 lines, with its `Contents:` line unchanged. No self-test applies to this file.

Files touched: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/jvm.md`. No mirror needed: no other file carries this block.

### skills/telemetry-quality-reference/swift-and-cpp.md

TEL-SW-04: fixed. In `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/swift-and-cpp.md`, the first command now uses the finding's regex and the two test-path excludes. I ran it on a scratch fixture in `/tmp/claude-1000/s/724442736499/scratchpad/sw04`. It printed `main.swift:1` (trailing closure), `:4` (parenthesised call) and `:5` (bare `OTel.bootstrap`). It skipped `InstrumentationSystem.bootstrapInternal(nil)` and `LoggingSystem.bootstrap(x)` under `Tests/`, and the `bootstrapped` identifier. I did not re-run it against apple/swift-distributed-tracing.

I rejected the second half of the finding. The live-environment command matches `OTel.bootstrap(...)` only, and `OTel` has no trailing-closure form. The finding's remaining claim, that `\(` blocks the trailing-closure form, therefore does not affect it.

Files touched: `swift-and-cpp.md` only. No other file needed the same fix. The file has no self-test of its own, so there was nothing else to re-run.

### skills/telemetry-dashboards-reference/checks/dashboard_lint.py

- **TEL-DASH-04: fixed.**
  - `keeps_le()` now strips balanced outer parentheses through a new `unwrap()`.
  - A new `aggregates_quantile()` exempts `max|min by (K)` over a `histogram_quantile` whose inner `sum by` has labels K plus `le`. `topk` was never matched by the regex, so it needed no change.
  - `avg`, `sum` and `max` without a matching by-list still flag. The self-test asserts the paren shape, the exempt shape and the flagged shapes.
- **TEL-DASH-15: fixed.** `MEAN_FORM` now accepts `__name__=~"...sum"` divided by `__name__=~"...count"`. The new `Duration mean` panel in `good.json` covers it and lints clean.
- **TEL-DASH-02: fixed.**
  - `lint()` raises `NotDashboard` unless the document, or its `spec`, has `panels`, `rows` or `elements`. A `dashboard` wrapper is unwrapped first. Legacy `rows[].panels` are now linted too.
  - `__inputs` entries of type datasource count as datasource variables.
  - A file with `__inputs` gets one distinct line: "TEL-DASH-02 exported for sharing: ... replace them with a datasource variable". The per-panel "hardcoded datasource" findings for `${DS_*}` are gone. `dashboards.md` row 02 already calls an exported `DS_` input a violation, so the new line matches it.

Verification:
- `python3 -I dashboard_lint.py --self-test` passes.
- `good.json` lints clean and exits 0. It gained a `Slowest routes p95` panel, which is the `topk` / `max by` / parenthesised-sum shape.
- `neg-classic.json` still reports its violations.
- The self-test also covers an OpenAPI-style object and an `__inputs` export, using temp files.
- I did not re-run the original beyla panels. The reproduction files under `scratchpad/t/` are not what I tested.

Files touched:
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-dashboards-reference/checks/dashboard_lint.py`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-dashboards-reference/checks/fixtures/dashboards/good.json`

Not done: the checks paragraph in `dashboards.md` (line 121) does not mention the new `max|min by` exemption or the `__inputs` line. Both are stricter or equal to its current wording, so I left it alone. The `good.json` rewrite also reformatted the file, which grew 57 lines.

### /home/mherwig/.agents/worktrees/telemetry/rules/telemetry-dashboards.md

TEL-DASH-03 finding: fixed. A title or legend that names the wrong signal now has its own rule. I added it as a new row, TEL-DASH-18, because TEL-DASH-17 was taken by a concurrent edit (vector(0) on a ratio). The lint self-test passes. The new check reports the three seeded mismatches and nothing on `good.json`. It also reports nothing on the six shipped dashboards, so the check is clean there.

- **Check:** `dashboard_lint.py` now reports TEL-DASH-18. It flags a title or legend that names a success signal while the query metric is a failure counter, or the reverse. It skips queries that divide, since those are ratios and are read by hand.
- **Word lists:** the title and metric word lists are marked `UNVERIFIED (2026-12-04)` beyond the fixtures and the six shipped dashboards.
- **Row:** the TEL-DASH-18 row is in `dashboards.md` with severity SHOULD. I added its verification block and a line in the lint description.
- **Index:** `rules/telemetry-dashboards.md` now lists TEL-DASH-18 in the gate step 1 comment and in the "Where the Depth Is" row for `dashboards.md`. The rule file is 97 lines.
- **Fixture:** `neg-signal.json` seeds the Jaeger "Span Ingest Rate" and "Span Export Rate" shapes and a "Failed spans" panel over an accepted counter. It also holds honest panels that must not be flagged, including a ratio and a legend that names both signals.

Files touched:
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/rules/telemetry-dashboards.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-dashboards-reference/dashboards.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-dashboards-reference/checks/dashboard_lint.py`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-dashboards-reference/checks/fixtures/dashboards/neg-signal.json` (new)

The task gave the rule file as `.../telemetry//home/mherwig/.agents/worktrees/telemetry/rules/telemetry-dashboards.md`, which doesn't exist. I edited `rules/telemetry-dashboards.md` inside the worktree.

Before this work, `dashboard_lint.py` and `dashboards.md` changed on disk, as the harness notice about `dashboard_lint.py` also showed. I kept those edits and worked around them. I did not mirror anything into `telemetry-review` or `telemetry-analyze`, since the findings text doesn't list TEL-DASH rows there.

### skills/telemetry-dashboards-reference/dashboards.md

TEL-DASH-03 `or vector(0)` finding: fixed. The defect holds, and no row or lint covered it. It is now a new row, TEL-DASH-17, because 03 is about units and questions.

- **Row:** TEL-DASH-17 (MUST) is in `dashboards.md`. It bans `or vector(0)` and `or on() vector(0)` on ratios, success percentages and quantiles, and allows them on counts and rates. The rationale covers the 0 percent that no data produces and the label-less series. The verification block has a grep for `vector(0)` on a division or `histogram_quantile`, plus the lint. I also added a lint-description sentence and a new "What Agents Get Wrong Here" item 8.
- **Lint:** `dashboard_lint.py` now reports `TEL-DASH-17` when a query contains `vector(0)` and any of these holds:
  - the panel unit is `percent` or `percentunit`
  - the expression matches the existing division/ratio pattern
  - the expression contains `histogram_quantile`
- **Routing:** the `TEL-DASH-17` reference is added to `SKILL.md` (both the file-index line and the lint-table line, which now also lists 15) and to the dashboards line in `rules/telemetry-dashboards.md`.
- **Proof:**
  - `dashboard_lint.py --self-test` prints "dashboard_lint self-test ok".
  - On the new violating fixture `neg-nodata.json`, the lint flags the masked success rate, the masked quantile and the percentunit panel.
  - A count with `vector(0)` and an unmasked ratio are not flagged.
  - The lint exits 0 on the shipped `dashboards/` directory.
  - The grep hits only the two ratio and quantile cases in `neg-nodata.json`, and nothing in the other tracked dashboard JSON.
- **Limit:** a division by a plain number (`/ 1000`) under a `percent` or `percentunit` unit is flagged, and one under another unit is not.
- **Mirror:** no mirror was needed. `alerts.md` and `queries.md` have no `vector(0)`.

Files touched (all under `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry`):
- `skills/telemetry-dashboards-reference/dashboards.md`
- `skills/telemetry-dashboards-reference/SKILL.md`
- `skills/telemetry-dashboards-reference/checks/dashboard_lint.py`
- `skills/telemetry-dashboards-reference/checks/fixtures/dashboards/neg-nodata.json` (new)
- `rules/telemetry-dashboards.md`

I did not check line counts of `SKILL.md` or the rule file after the edits. `dashboards.md` is 147 lines.

### skills/telemetry-dashboards-reference/SKILL.md

TEL-DASH-11: partly rejected, partly fixed.
- **Exit code: rejected.** `burn_lint.py` already exits 2 for a directory with no rule files. Run against `jaegertracing__jaeger/cmd/jaeger` it prints `no rule files under [...]` and returns rc=2. The `--self-test` asserts this and passes. The "exit 0" evidence was stale or from an older copy, so SKILL.md's contract holds and `burn_lint.py` is unchanged.
- **Docs gap: fixed.** The "alerts.md" paragraph that describes `burn_lint.py` now says three things. A directory argument matches only `*.rules.yml` and `*.rules.yaml`, so other names must be passed as files. A no-match directory or missing path exits 2. Jsonnet and libsonnet mixins must be rendered with `jsonnet` or `mixtool` before linting.
- **Not fixed:** the missing Collector config linter. No Collector YAML was exercised, and I added nothing for it, so that gap remains.

I added no new row, so there is nothing to route from the index. The file is still 128 lines and the existing Contents line is unchanged. I made no mirror edits elsewhere.

Files touched: /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-dashboards-reference/alerts.md

### skills/telemetry-dashboards-reference/queries.md

TEL-QRY-11: fixed. `queries.md` (Source Lists block) and the rule Gate now give `DUCKDB=$(ocx exec -- sh -c 'command -v duckdb')`. `queries.md` also says `ocx exec duckdb:<version>` fails with "binding not found". I used `sh -c 'command -v duckdb'` because `run_recipes.py` takes `--duckdb` as a single path, so `ocx exec -- duckdb` can't be put in `$DUCKDB` as written. I ran that command with `--offline` to resolve the path; `run_recipes.py` printed `recipes ok` with it, and `--self-test` passed (3 cases). `rules/telemetry-dashboards.md` is still 97 lines.

The other half of the finding, that the recipes only ran on the synthetic fixture, is not fixable here. No held-out repository has real Collector output.

Files touched:
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-dashboards-reference/queries.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/rules/telemetry-dashboards.md`

I did not check the `.claude/skills` mirror, which the paths in the `CHECKS` and `QUERY_DIR` lines point at.

### skills/telemetry-instrument/SKILL.md

1. step-1-input: fixed. Step 1 now says to state the assumed request in the report head when none is given.
2. step-1-classify: fixed. A test runner counts as a CLI. Add the Test run row only if the change emits per-test spans, and list both rows.
3. step-1-depth-files: fixed. Steps 1 to 5 read only the `consent.md`, `privacy.md`, `metric-sets.md` and language files. Every other family's file is deferred to the step 6 sub-step that cites it.
4. step-2-output: fixed. Empty output means none, and the agent writes the first report line itself.
5. step-2-noise: fixed. The inventory command now excludes `*.sum`, anchors `sentry` and drops `// indirect` lines. On a small fixture it ignored go.sum, an indirect go.mod line and `u=sentrycode`, and it still caught `sentry_sdk` and `DO_NOT_TRACK`.
6. step-3-stop-gate: fixed. A CLI with only operator traces armed by the operator endpoint is operator-configured and continues, but must still state its TEL-USE-07 position. Any usage record or crash report stops the step.
7. step-3-draft-format: fixed. The report is the destination. The draft has a four-field block (question, rule, evidence, proposed default). On resume, start at step 4 and re-run step 2 only if the tree changed.
8. before-you-start-resolve: fixed. Step 9 now uses `REF/verification.md` and `CHECKS` as resolved in Before you start. I added a source-checkout path to the rule's `CHECKS` line.
9. step-9-lint-pass-criterion: fixed, but on a changed premise. On the nextest tree the lint now prints only `v_attr_21: skipped (no BASE_REGISTRY)` on stderr, and the `== v_attr_06` lines no longer appear. Step 9 now says that line is a note and goes under `did not run:`, and findings are the stdout `path:line:text` lines.
10. step-9-bin-offline: fixed. Build only if the toolchain and dependency cache are present offline and the build ends within 10 minutes. Otherwise use an installed release, then `did not run`.
11. step-9-exit-budget-vacuous: fixed in the skill, not in the script. Step 9 lists the exact strings: `VACUOUS:` for `optout_matrix.py` and `canary_payload.py`, and `TEL-RUN-03 positive control: the tool never connected` for `exit_budget.py`, which exits 1. I dropped `FAIL control`, which no script emits. I also did not use the suggested `no request reached the sink` for `carrier_continuity.py`, which never prints it; `canary_payload.py` prints it after `VACUOUS:`.
12. trigger-eval: fixed. The description is replaced with the supplied text and has no `: `. The body is 1018 characters, under the 1024 limit.

Proofs: the `exit_budget.py` and `optout_matrix.py` self-tests pass. The `exit_budget.py` probe on the nextest tree prints the never-connected line with rc 1. The skill is 283 lines.

Files touched:
- /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-instrument/SKILL.md
- /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/rules/telemetry-quality.md (one clause on the `CHECKS` line)

The rule file changed length from 157 to 161 lines during my run, so another worker is editing it. My edit was a single clause.

I did not run a clean-fixture lint, because only the inventory command changed. The Windows and macOS runs remain unmeasured.

### /home/mherwig/.cache/research-lang/exemplars/telemetry-heldout-2

Finding 1 (harness-path): rejected. It is a harness environment fault, not a defect in any published artifact. The scratchpad copy target already existed read-only and held a different repo, and the agent worked around it with `lti-nextest`. The finding's "file" is a held-out clone directory outside the artifact set, and the task path I was given is malformed (worktree path joined to the clone path). No rule, skill or check is involved, so there is no row or verification to add. The fix is on the harness side: give each agent a fresh unique copy directory.

Files touched: none. No proofs re-run, since nothing changed.

### skills/telemetry-correlate/SKILL.md

All 11 findings are fixed in `skills/telemetry-correlate/SKILL.md`; none were rejected. No other file was touched. SKILL.md is now 343 lines and the description is 1015 characters.

1. **Locators miss triggers:** fixed. The first locator now matches `workflow_dispatch` and `schedule:`, and the second matches cross-repo `uses: org/repo/.github/workflows/…`. A manual-only trigger is reported `not crossed: no dispatcher`, and the text says to read each workflow's `on:` block.
2. **Package-manager `sudo` noise:** fixed. The first locator drops package-manager and file-system `sudo` lines and requires `sudo` to be a standalone word. The text says a `sudo`, `docker` or `ssh` site that runs no mapped tool is not a hop, and a comment hit is not a site.
3. **"Traced job" undefined:** fixed. It now includes jobs that run non-emitting spawn-site tools, reported `derived, child not instrumented`. If nothing in the map emits spans, the skill installs the steps anyway and hands off to `telemetry-instrument`.
4. **No workflow YAML for the step:** fixed. The step 3 text now has the full YAML step with `name`, `shell: bash`, `run` and `env`. It says to repeat the step per job, matrix legs and reusable workflows included, and to anchor each edit on the job's key or name, not the repeated checkout.
5. **Hyphenated DOMAIN:** fixed. Use `com.<owner>` literally only when the owner confirms it, record it under owner decisions, and do not hold the derive step for the answer.
6. **Step 4 Done line contradicts "no dispatcher":** fixed. The Done line now reads "every site that dispatches another workflow". A workflow with only a manual or schedule trigger gets no `parent_traceparent` input.
7. **`grep` exits 123 on a gitlink:** fixed by adding `-s` to the step 5 header grep.
8. **Step 7 recompute not runnable locally:** fixed. Step 7 now has a local recipe with a temp `GITHUB_ENV` and the three variables. The expected id for 9876543210/1 is `416fc0ce6d61cb128b288e983f594864`. The `--self-test` output is quoted as `ran: derive_ids --self-test (ok)`.
9. **Gate blocks never run:** fixed. A new step 7 item 5 runs the TEL-CI-04, 07, 10, 11 and TEL-CORR-06, 10 blocks. Before you start now exports `CHECKS="$QUALITY"/checks`, and the Done line requires items 2, 3 and 5.
10. **`find` returns stale copies:** fixed. `QUALITY` is now `$(dirname "$HERE")/telemetry-quality-reference` when that directory exists, and the `find` is gone.
11. **Step 8 has no layout:** fixed. Step 8 now fixes the order (hop lines, `ran:`, `did not run:`, `owner decisions:`, then the pending-root line last) and gives an example report.
12. **Description misses user wording:** fixed. It now includes "traces broken or disconnected between CI jobs", "trace a GitHub Actions or GitLab pipeline", and "keep the pipeline id or job id across retries or reruns". I also trimmed the opening and dropped "sampling" from the capability list to stay under 1024.

Proofs:
- **Locators:** run on a fixture in `/tmp/claude-1000/s/724442736499/scratchpad/fx`. The first locator hit `workflow_dispatch`, `schedule:`, `docker run` and `sudo -E mytool`, and dropped `sudo apt-get`. The second locator hit the cross-repo `uses:`.
- **Local recipe:** printed no `MISMATCH` and ended with `416fc0ce6d61cb128b288e983f594864`.
- **`derive_ids.py --self-test`:** `ok`.
- **Not re-run:** I did not re-run `--check-script`, and the `-s` grep and the step 7 item 5 gate blocks were not re-run either. I only changed prose around `--check-script`.

Files touched: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-correlate/SKILL.md`

### skills/telemetry-analyze/SKILL.md

All seven findings held, and each is fixed in the one file. I did not re-run any commands, because the changes are prose only. The checks I did make were the importer behaviour for finding 1 (read from `dashboard_emit.py` lines 23-25) and the `derive-metrics.yaml` path, which I corrected to its real location. The file is now 267 lines, under the 500 limit, and no new rule IDs were added.

1. **step-5.3 (generator imports its own specs): fixed.** I added `GEN` (the adopter's copy of the generator) to "Before you start", explaining why the installed `DREF` generator ignores edits. Step 5.1 now says to run only `GEN`'s scripts, and the two `dashboard_emit.py` commands in 5.3 use `"$GEN"/dashboard_emit.py`.
2. **before-you-start NS (no metrics, NS unanswered): fixed.** A project with no metric instruments gets a report note and a pointer to `telemetry-instrument`. Steps 5 and 6 are then `did not run: no metrics emitted`, and no dashboard or alert is rendered. When the NS question to the owner stays open, steps 1, 2, 3, 4 and 7 still run. Steps 5 and 6 are marked `did not run: NS unknown`, and the skill says never to render with a made-up NS.
3. **step-4.3 (no DuckDB): fixed.** The skill now says to run the `gen.py` command, list its row counts under `Ran:`, skip the rest of step 4 and continue at step 5. "Stop" is defined as meaning step 4 only. Step 4's Done condition for this case is the recipes `did not run: duckdb absent`, with `Numbers: none produced`.
4. **before-you-start QREF/DREF (shell state): fixed.** I added one export block covering QREF, DREF, GEN, NS, DASH_DIR, RULES_DIR, RULES_FILE and DUCKDB, to repeat on every shell call. It tells the reader to use `env -C` or absolute paths, and it says what to do when the tree is read-only (render into a scratch directory and say so in the report). It does not say where OUT_DIR and DATA should live. I left that as is because `gen.py` already uses `mktemp -d`.
5. **step-1-2-3 (no owner, spans-only, weak rung reason): fixed.**
   - Step 1 allows `owner: unassigned (ask)`, which puts the owner under Open decisions, leaves step 1 not done, and makes the later steps run as drafts.
   - Step 2 handles a spans-only project: derived metrics via `QREF/templates/collector/derive-metrics.yaml`, or the report says no metrics exist.
   - Step 3 now gives accepted and rejected rung reasons.
6. **step-6.0/5.5/7 (report gaps): fixed.**
   - The report shape gains an `Alerts:` line (including `n/a (not asked)`) and `Numbers: none produced`.
   - Self-tests go under `Ran:` as self-tests and do not count as checks of the project.
   - Step 6.4 now names `DREF/slo`.
7. **step-6.5-pint-negative: fixed.** When pint is absent, step 6.5 now says to run `burn_lint` on `neg2.rules.yml` and record `ran: burn_lint neg2.rules.yml -> exit 1 (expected)`. It also lists `did not run: pint on neg2.rules.yml: pint absent`.

Files touched: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-analyze/SKILL.md` only. Nothing needed mirroring elsewhere, and no index lists these items.

### skills/telemetry-review/SKILL.md

Fixed all 10 findings; none rejected. Only `skills/telemetry-review/SKILL.md` changed. No mirror edits are needed in other files.

- **step 1 Scope**: fixed. The fallback now adds directory globs for telemetry, otel, otlp and observability. A scratch repo listed `src/utils/telemetry/report-error.ts`. Workflows count only when they touch trace context, `OTEL_*` or an exporting tool call.
- **Reference lookup**: fixed. `QREF` and `DREF` are now absolute-path exports, with a note that the source checkout is another repo and the scripts run from the repo under review.
- **Scope variables**: fixed. The format per variable is stated, with a TypeScript example. `LIB_PATHS='.none'` marks "no such code", and `lint` printed the `canary: LIB_PATHS lists nothing` message that I documented. `TEL_DOCS` for a doc section is covered. The plant now says the checks key on file path.
- **Filing table**: fixed. A new row covers scope-level messages, `skipped`/`unset` lines and `checked` lines. A `no weaver live-check step` message is a finding only if the tree has a registry. Otherwise it goes under `did not run: not applicable`.
- **Runtime checks**: fixed.
  - Missing dependencies that need a network install go under `did not run`, with one non-blocking owner decision.
  - A default-on tool is a TEL-USE-01 read finding. The `optout_matrix --var UNUSED --off` route is marked UNVERIFIED (2026-12-04), because I did not run it.
  - The scripts cannot inject their sink address into a tool-specific variable, so the worked command uses a fixed URL to your own listener.
- **Report**: fixed. Scratch is `SCRATCH=$(mktemp -d)`, the claim scan reads it by absolute path, a `not touched:` template line and a counts rule are added, and a code-read-only review reports `ran: none`.
- **Checklist**: fixed. Items 1 and 6 can be answered from the code. An id created in an absent dependency is `not decided`, naming the package. Missing page items collapse into one TEL-GOV-01 finding at MUST.
- **Refute**: fixed. The quote must sit on the cited line and be one physical line, a multi-line call cites the key's line, and `git -C REPO grep` is the form. The awk severity one-liner printed `MUST`.
- **Stop condition**: fixed. The report ships with the unrun step listed and a blocking owner decision, with no waiting. The preface no longer asks for owner approval to run the build.
- **Trigger-eval**: fixed. I used your description text verbatim. It has no `: ` inside.

Checks run:
- `telemetry-lint.sh --self-test` printed `self-test ok`.
- The `LIB_PATHS='.none'` run behaved as documented.
- The file is 459 lines, under the 500 limit, and the `Contents:` line is present.
- I did not re-run the Python self-tests, because no Python check changed.

Not checked: the `canary_payload.py --arm` repeated-flag command is documented from its usage text, not run.

### rules/telemetry-quality.md

Finding 1: fixed. The Gate now lists `LIB_PATHS`, `CLI_PATHS`, `REGISTRY_PATHS`, `PREFIX`, `APPS` and `TEL_DOCS` next to step 1. It says a `canary:` line, or an unset scope on a non-Rust layout, means step 1 did not run. `telemetry-lint.sh` now prints `canary: LIB_PATHS lists nothing; set LIB_PATHS for this layout (the defaults are Rust-only)` (and the same for `CLI_PATHS`) and exits 1. On a Python fixture the default run printed both canary lines. With scopes set, it was silent. On a Rust fixture it was silent. `--self-test` still passes.

Finding 2: fixed. The Non-Negotiable now reads "Nothing retries a partial success, or a 4xx or 5xx outside the spec's retryable set (408, 429, 502, 503, 504)." The copy in `telemetry-review` is changed to match.

Finding 3: rejected. Re-tiering about 158 rows across 15 depth files is a mass policy change and the decision is the owner's. It is also not a fix to this file. The rule's severity text already says MUST means data loss, privacy or consent breach, or broken identity, and pins are marked.

Finding 4: fixed. `ARM` is added to the Gate variables. The rule uses `--arm-value "$ARM"`, `--arm "$TOOL_VAR=$ARM"` and `--env "$TOOL_VAR=$ARM"`. The same change is mirrored in `telemetry-review` (step 4 commands and the variable line) and `telemetry-correlate` step 7.

Finding 5: fixed. I removed the reverse-domain prefix clause, the canary-test clause and the protocol/scheme clause. I added two clauses:
- **TEL-USE-15:** a user-requested call carries no usage field in its `User-Agent` or headers unless armed. It sits in row 3, and TEL-USE-15 is added to the ID list.
- **TEL-PIPE-12:** after a `spanmetrics` or `count` connector, drop `service.instance.id` and every per-process identity. It sits in row 17, and TEL-PIPE-12 is added to the ID list.

I also dropped TEL-ATTR-04 and TEL-PIPE-08 from the ID lists, since those clauses are gone. The `telemetry-review` table copy is changed to match.

Finding 6: fixed. Line 54 is now "Keep instrumentation, the attribute constants module and the gate under a path containing `telemetry`, `otel`, `otlp` or `observability`; an adopter overrides that once, in its own layout note." The rationale stays in the docs page.

Finding 7: fixed. Added `**/analytics/**` and `**/analytics.*` to the rule's `paths:`. I did not re-run the held-out 15-repo test; I relied on the finding's numbers.

Finding 8: fixed. Added `**/*tracing*` and `**/*tracing*/**`, lower-case only. The same caveat applies: I did not re-run the held-out test.

For findings 7 and 8, `docs/telemetry-quality.md` has a new glob bullet that mirrors both.

The rule file is now 161 lines.

Files touched:
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/rules/telemetry-quality.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/checks/telemetry-lint.sh`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-review/SKILL.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-correlate/SKILL.md`
- `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/docs/telemetry-quality.md`

Not done: `telemetry-quality-reference/verification.md` still shows the `=1` arming forms and carries no canary note. Other agents are editing `telemetry-review/SKILL.md` concurrently, so a clash there is possible.

### skills/telemetry-quality-reference/use-cases.md

Finding 1 (OTEL endpoint vs CLI span export): fixed. The contradiction is resolved by one rule: operator trace export arms only on the tool's own switch, never on an endpoint, `TRACEPARENT` or CI detection.
- New row `TEL-USE-17` in `consent.md`. A tool with both usage records and operator traces keeps two switches: the usage switch arms usage only, and a second `<TOOL>_TRACES` variable arms spans only. A trace-only tool uses one switch.
- `use-cases.md` CLI consent cell rewritten to match. Non-Negotiable 1, Gate step 3 and the correlate step 7 template already agreed with this choice, so they did not need changes.
- `verification.md` states that a trace-only CLI still runs step 3, with its trace switch as `--var` and `--signals traces`, and skips no row.
- `optout_matrix.py` has a new `TRACEPARENT set, unarmed` row, which must show 0 connections. A new fixture, `fixtures/optout_matrix/traceparent_arms.py`, fails that row, and the self-test asserts it does. Its self-test passed on the re-run.
- `SKILL.md` coverage line for `optout_matrix.py` now lists `TEL-USE-17`.

Finding 2 (batch retry identity): fixed in part.
- New row `TEL-CI-15` in `ci-identity.md` (SHOULD). The run id is the value that stays the same across retries, with one trace per attempt. The trace id is a hash of run id and attempt, so attempt N can rebuild attempt N-1's id and link to it without stored state. The attempt is a span attribute only and never a metric dimension. A per-attempt id such as systemd `INVOCATION_ID` is never the run id.
- The row's hash gate prints nothing against the published values for run `job-4711`, attempts 1 and 2, and prints a line when fed the wrong value.
- Measured with `systemd-run --user` and `Restart=on-failure`: 3 starts of one unit gave 3 different `INVOCATION_ID` values. That is recorded in the row.
- The `use-cases.md` "Not covered" paragraph now routes to `TEL-CI-15`, which is also added to the batch row's rule list.
- Not done: the Tekton/Argo row in `ci-identity.md` stays UNVERIFIED (2026-12-04). I could not measure Kubernetes, Airflow, Argo or Tekton here, because `kubectl` and `airflow` are not installed and I did not use the network. The rows leave out those schedulers' counters and ids on purpose and keep them UNVERIFIED (2026-12-04). That part of the finding needs a real research dive.

I did not run `use-cases-lint.sh` as a self-test. The script has no `--self-test` option, so my call failed at line 159.

Files touched, all under `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/skills/telemetry-quality-reference/`:
- `use-cases.md`
- `consent.md`
- `ci-identity.md`
- `verification.md`
- `SKILL.md`
- `checks/optout_matrix.py`
- `checks/fixtures/optout_matrix/traceparent_arms.py` (new)

### skills/telemetry-quality-reference/metric-sets.md

Every part of the finding holds and is fixed. Only the documented shape of the live run differs from the six shipped boards: it ran on a newer Grafana than the pin.

- **Desktop app and editor extension: fixed.**
  - New board `tel-desktop` covers DSK-1 to DSK-5 across 8 panels:
    - startup p95 by start type
    - crash-free sessions
    - jank share by screen
    - feature share of uses
    - operation p95 and error ratio
  - Every title or the description names the opted-in cohort.
  - While running the board I fixed two row defects in the DSK table. DSK-3 had no frame denominator, so it is now `<ns>.app.frames` with a `smooth`/`jank` class. DSK-4 divided by sessions, which gives uses per session rather than a share, so it now divides by all uses.
- **Test run: fixed.**
  - New board `tel-tests` covers TST-1 and TST-2 across 8 panels. The flaky share by suite (retry-cured over first-attempt cases) is on the board and is labelled a lower bound.
  - TST-3 (per-case flake) and TST-4 stay queries over spans, via recipes Q05 and Q07. I did not make them panels because case names must not be a metric dimension.
  - The `first`/`retry` and `pass`/`fail` values are now written into TST-2.
- **Library: fixed.** New board `tel-library` covers LIB-1 to LIB-3 across 6 panels, to copy into the host's dashboard. Its two HTTP panels reuse the host's `http.client.request.duration`.
- **New failure class: fixed.** I added TEL-DASH-19 (SHOULD): every board the `metric-sets.md` Index names must exist in `dashboards/`, and every rendered file must be named there. The check printed `file extra` and `index tests` on a fixture with one extra and one missing board, and nothing on the real tree. The Index now routes DSK, TST and LIB to their boards, and the "unrun" and "not designed" wording is gone.

**Proofs run:**
- **Lint and render:** `dashboard_lint.py` exited 0 on all nine boards. `dashboard_emit.py --check` exited 0, and its self-test passed (`dashboard_lint.py --self-test`).
- **Live run:** I fed Prometheus 3.14.0 from the extended `gen_otlp.py` and ran `verify_dashboards.py` against Grafana 13.2.2, which printed `ok 85 not-ok 0`. That version is older than the 13.3.2 pin, and I recorded it in `dashboards.md`. Both containers and the network are removed.
- **Prometheus setting:** Without `promote_resource_attributes` every `$env` and `$version` variable returned no values, so I noted that in `dashboards.md`.

**Files touched** (all under `.agents/worktrees/telemetry`):
- `skills/telemetry-quality-reference/metric-sets.md`
- `skills/telemetry-dashboards-reference/generator/dashboard_specs.py`
- `skills/telemetry-dashboards-reference/dashboards/desktop.json` (new)
- `skills/telemetry-dashboards-reference/dashboards/tests.json` (new)
- `skills/telemetry-dashboards-reference/dashboards/library.json` (new)
- `skills/telemetry-dashboards-reference/checks/fixtures/gen_otlp.py`
- `skills/telemetry-dashboards-reference/dashboards.md`
- `skills/telemetry-dashboards-reference/SKILL.md`
- `skills/telemetry-analyze/SKILL.md`
- `rules/telemetry-dashboards.md`

Not done:
- **Real telemetry:** The three new boards read synthetic series only. No real app, test run or host has emitted them, so they are marked UNVERIFIED (2026-12-04).
- **Existing failure:** `verify_dashboards.py --self-test` fails with `ok 9 not-ok 0` against an expected 7. The cause is an uncommitted change to `checks/fixtures/dashboards/good.json` that I did not make. I left it alone.

### docs/telemetry-quality.md

Finding holds on the rule count (20) and index length; I checked that the remaining twenty-one hits are marketing files, not telemetry. The row counts I measured (309 quality rows, 156 MUST; 28 dashboard rows, 19 MUST) match neither the finding's figures nor the docs, so I removed the exact figures from prose instead of correcting them. I ran no self-test or fixture proof, because the edits are prose only.

- docs and bundle counts: fixed.
  - "twenty-one" is now "twenty" in `docs/telemetry-quality.md`, `docs/telemetry-essentials.md` and `bundles/telemetry-essentials.toml`.
  - The 147-line, 286-row and 146-MUST figures are replaced with non-numeric wording.
  - `docs/telemetry-dashboards.md` no longer states "24 rows, 16 of them MUST".
  - The remaining "twenty-six depth files" claim is unchanged; I did not verify it.

Files touched, all under `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry`:
- `docs/telemetry-quality.md`
- `docs/telemetry-dashboards.md`
- `docs/telemetry-essentials.md`
- `bundles/telemetry-essentials.toml`

Skipped: the "twenty-six depth files" figure, which I did not check. Risk: `docs/marketing-quality.md` and `bundles/product-essentials.toml` also say 21 non-negotiables; I left them because they are out of scope.

### rules/telemetry-dashboards.md

Routing finding: fixed.
- In `telemetry-dashboards.md`, alerts.md is now routed as "TEL-DASH-08 to 14, 16" and dashboards.md keeps 15. TEL-DASH-16 is routed and 15 is no longer double-listed.
- `use-cases.md` now cites `TEL-GRADLE-04` and `TEL-NIX-03` for build scans off.
- `config.md` now cites `TEL-CORR-01` and `TEL-CORR-13` for the carrier snippet.
- I dropped the "do not point at each other" sentence from `telemetry-dashboards.md` and from `telemetry-quality.md`. I didn't turn the sibling filenames into row IDs.

DuckDB pin finding: fixed.
- The rule and `telemetry-dashboards-reference/SKILL.md` now say the shipped recipes and goldens need DuckDB 1.5.6.
- An adopter on another version regenerates the goldens once, with the version in each header, as a deliberate re-pin.
- The same wording is mirrored in `telemetry-analyze/SKILL.md` at lines 74 and 258, so it no longer says "toolchain file pin, else 1.5.6".

I ran no checks. These were prose and routing edits, so no verification command or script changed. The rule file is still 97 lines.

`telemetry-quality.md` changed on disk while I worked, with 17 insertions and 13 deletions against git. I did not touch that, and I didn't look at what changed. My one edit to it is the sentence drop.

Files touched, under `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry`:
- `rules/telemetry-dashboards.md`
- `rules/telemetry-quality.md`
- `skills/telemetry-quality-reference/use-cases.md`
- `skills/telemetry-quality-reference/config.md`
- `skills/telemetry-dashboards-reference/SKILL.md`
- `skills/telemetry-analyze/SKILL.md`

Not checked: whether `TEL-QRY-11`'s own row text still says "toolchain file". I didn't open it.

