---
title: "Telemetry topic map: 8 scouts and 4 audits deduplicated, wave 1 selected (15 dives), wave 2 planned"
program: telemetry
phase: 3
model: claude-opus-5-5
date: 2026-12-04
wave: "1 selected, 2 planned"
candidates_deduplicated: 111
reads:
  - .agents/research/telemetry-frame.md
  - .agents/research/telemetry-topic-map/scratch/brief.md
  - .agents/research/telemetry-topic-map/canonical.md
  - .agents/research/telemetry-topic-map/practitioner.md
  - .agents/research/telemetry-topic-map/codified.md
  - .agents/research/telemetry-topic-map/failure.md
  - .agents/research/telemetry-topic-map/shifts.md
  - .agents/research/telemetry-topic-map/languages.md
  - .agents/research/telemetry-topic-map/correlation.md
  - .agents/research/telemetry-topic-map/analysis.md
  - .agents/research/telemetry-audit/fleet-inventory.md
  - .agents/research/telemetry-audit/invocation-chains.md
  - .agents/research/telemetry-audit/catalog-inventory.md
  - .agents/research/telemetry-audit/exemplars.md
---

# Telemetry topic map (phase 3)

## How to read this

- **Every row is a question.** Rows merge scout candidates by mechanism, not by
  title. The `sources` column keeps every scout slug that fed the row, as
  `scout:slug`. Scout keys: `can` canonical, `pra` practitioner, `cod`
  codified, `fai` failure, `shi` shifts, `lan` languages, `cor` correlation,
  `ana` analysis.
- **Coverage** is measured against the catalog as audited in [cat]:
  *covered* (a published row answers it), *partial* (a row touches it, names
  given), *uncovered* (zero published rows; the grep is in [cat] §4).
- **Priority** is judged against this project: the fleet measured in
  [fleet], [chains] and the exemplar corpus in [ex]. It is not a judgement of
  telemetry in general.
- Audit shorthands: [fleet] `telemetry-audit/fleet-inventory.md`, [chains]
  `telemetry-audit/invocation-chains.md`, [cat]
  `telemetry-audit/catalog-inventory.md`, [ex] `telemetry-audit/exemplars.md`.

[fleet]: telemetry-audit/fleet-inventory.md
[chains]: telemetry-audit/invocation-chains.md
[cat]: telemetry-audit/catalog-inventory.md
[ex]: telemetry-audit/exemplars.md
[frame]: telemetry-frame.md

Contents: The map (9 groups) · Scout conflicts · Selected for wave 1 ·
Planned for wave 2 · Deferred · Artifact set (revised)

## The map

### telemetry-correlation: identity across invocations, steps, machines and runs

| slug | question | sources | coverage | priority |
|---|---|---|---|---|
| env-carrier-handoff | How does a parent hand `TRACEPARENT`/`TRACESTATE`/`BAGGAGE` to a child through env (copy env per child, inject through the propagator, child reads once at startup, never mutates its own env), and is the carrier spec Stable as of 2026-12? | can:env-carrier-propagation, pra:env-carrier-propagation, cod:env-carrier-propagation, fai:traceparent-env, shi:env-carrier-handoff, lan:env-carrier-identity, cor:env-carrier-spec-status, cor:startup-read-once, cor:child-env-copy | uncovered; the only row, CS-OBS-29, forbids injection ([cat] §1B, §3.2) | high: 0 `TRACEPARENT` reads in 20 repos, and the ocx ADR rejects it because the spec was "release-candidate", a dated fact ([fleet] §3) |
| sdk-auto-extract | Does each SDK extract `TRACEPARENT` from env by itself, or must the tool call the propagator, and what does spec issue #5398 leave undefined (auto-extraction, parent versus link)? | lan:env-carrier-identity, lan:parent-vs-link, cor:env-carrier-spec-status | uncovered | high: decides whether ocx and grim need code or only config to join a parent |
| env-key-normalization | Which names does each propagator read and write (`TRACEPARENT`, `X_B3_*`, `UBER_TRACE_ID`), how are keys normalised, and what breaks under Windows case-insensitivity and concurrent children? | shi:env-carrier-normalization, cor:env-key-normalization, cor:other-propagator-vars, pra:env-carrier-gaps | uncovered | medium: ocx and grim ship Windows binaries; Buildkite sets several carriers at once |
| env-trust-and-secrets | When must a tool ignore an inherited parent or baggage (untrusted parent, fork PR, forced-sampling abuse), and what must never ride in env (credentials, OTLP headers, PII in baggage)? | can:trust-boundary-propagation, can:baggage-use-and-limits, fai:env-carrier-security, fai:baggage-leak, shi:baggage-trust, cor:env-secret-exposure, cor:inherit-untrusted-parent, cor:aws-header-trust, cor:fork-pr-trust, cor:otlp-env-forwarding, cor:baggage-use-and-limits | partial: PY-SEC-03 keeps credentials out of child env in general ([cat] §1A) | high: the `conventions` setup action writes `OTEL_EXPORTER_OTLP_HEADERS=Authorization=…` into `$GITHUB_ENV` for 7 repos ([fleet] smell 4) |
| ignore-and-require-switch | Which switch forces a fresh root (`--tp-ignore-env`) or demands a parent (`--tp-required`), and where does it sit in precedence? | cor:ignore-env-switch | uncovered | medium: needed the moment a fleet tool honours `TRACEPARENT` |
| env-stripping-boundaries | Where does env context die (sudo `env_reset`, `docker run` without `-e`, ssh `AcceptEnv`, cron, systemd, cleared hook env) and how is it restored? | cor:env-stripping-boundaries, lan:fork-exec-inheritance | uncovered | medium: `ocx exec --clean` and the update-check spawn drop every `OTEL_*` by construction ([chains] §1B) |
| run-id-carrier-choice | Does a run id belong in baggage, a resource attribute, a span attribute or a span link? | can:baggage-vs-resource-vs-attribute | uncovered | high: ocx carries it as a resource attribute, the CI action as span attribute `ocx.ci.run_id` ([chains] smell 4) |
| ci-run-identity | Which provider variables name run, attempt, job and task (GitHub, GitLab, Buildkite, CircleCI, Azure, Jenkins), which `cicd.*` attributes carry them, and how do rerun semantics differ? | can:cicd-run-identity, cod:cicd-run-identity, cod:cicd-worker-vs-run, shi:ci-run-identity, fai:ci-attempt-identity, pra:retry-attempt-identity, cor:run-id-vs-attempt, cor:run-id-prior-art | uncovered: 0 hits for `GITHUB_RUN_ID`, `GITHUB_RUN_ATTEMPT` ([cat] §4) | high: only ocx reads `GITHUB_RUN_ID`; `GITHUB_RUN_ATTEMPT` is read once fleet-wide ([chains] §2) |
| trace-per-run-or-attempt | Is one trace a run, an attempt or a pipeline tree, and does a rerun get a new trace with a link to the previous attempt? | pra:ci-run-as-trace, cor:trace-per-run-or-attempt, can:span-links-for-retries-and-fanout, cor:link-vs-parent, lan:parent-vs-link, shi:duplicate-ids-retry, fai:flaky-blindness | uncovered | high: every fleet consumer of the run id conflates attempts ([chains] smell 2) |
| deterministic-id-derivation | May a trace id be derived from run id and attempt so steps, machines and out-of-band exporters agree without a carrier, and how are the W3C random flag, collisions and sampling kept honest? | can:deterministic-trace-id-from-run-id, can:id-formats-and-randomness, shi:deterministic-ids, fai:ci-trace-id-derivation, pra:id-format-stability, cor:deterministic-id-derivation, cor:id-collision-in-derivation, cor:random-flag-and-sampling, cod:trace-id-randomness, lan:id-random-flag | uncovered | high: `bep_to_otlp.py` already derives ids ([fleet] pattern 8); githubreceiver derives from run and attempt ([ex] §2.3) |
| cross-job-and-dispatch-handoff | How does context cross step, job, machine and run boundaries (`GITHUB_ENV`, job outputs, artifacts, `workflow_dispatch` inputs, `repository_dispatch` payload, a carrier file)? | cor:step-handoff-channels, cor:cross-pipeline-hierarchy, cor:background-span, pra:ci-provider-quirks | uncovered | high: 16 `gh workflow run` and 5 `repository_dispatch` hops start unlinked runs; 228 `needs.*.outputs` refs are ready carriers ([chains] §1, §3) |
| sampling-consistency | How do many short processes of one run reach the same keep or drop decision (`ParentBased` default, deprecated `TraceIdRatioBased`, `ProbabilitySampler` with `th`, inherited sampled flag)? | can:sampling-consistency-across-processes, pra:sampling-consistency, cod:sampling-consistency, fai:sampling-consistency, shi:sampling-consistency, lan:sampling-consistency, cor:sampled-flag-inherit | uncovered: sampling 0 hits ([cat] §4) | medium: the fleet samples nothing today; load-bearing once CI traces join |
| ci-native-injection | Which CI systems and tools inject or consume `TRACEPARENT` natively (Jenkins plugin, Buildkite agent, GitLab plan, buildkit, Maven extension, pytest-otel, Ansible, Pants)? | cor:ci-native-injection, cor:tool-readers-matrix | uncovered | medium: the fleet is GitHub-only, but a published rule must state what it may assume |
| out-of-band-ci-tracing | Trace CI from outside (githubreceiver webhook) or inside (step SDK, otel-cli), and how do both land in one trace when the root span arrives last? | pra:out-of-band-ci-tracing, shi:collector-vs-in-step, cor:post-hoc-vs-inline, cor:exporter-must-wait-for-end, cor:late-and-long-traces | uncovered | medium: all 3 fleet producers are in-step; the receiver is alpha |
| carrier-size-limits | Do `traceparent`, `tracestate` and baggage size caps survive env hops? | lan:tracestate-limits, cor:tracestate-limits, shi:request-size-caps | uncovered | low |
| event-envelope-carry | Should non-OTLP event streams carry `traceparent` CloudEvents-style? | can:event-envelope-and-dedupe, cor:event-envelope-carry | uncovered | low |
| existing-invocation-ids | Which existing ids should be reused (systemd `INVOCATION_ID`, Bazel invocation id, Airflow run context), and what does `SOURCE_DATE_EPOCH` teach about an env convention? | cor:run-id-prior-art, cor:ml-orchestrator-ids, cor:env-var-convention-lessons | uncovered | low |

### telemetry-runtime: process lifecycle, delivery and the configuration contract

| slug | question | sources | coverage | priority |
|---|---|---|---|---|
| flush-on-exit | Which call guarantees spans, metrics and logs leave a short-lived process (ForceFlush versus Shutdown, once only, timeout) on success, error, panic, signal and hard exit? | can:flush-on-exit, pra:flush-on-exit, cod:flush-on-exit, fai:flush-on-exit, shi:short-process-flush, lan:exit-flush-short-lived | partial: OBS-06 (`WorkerGuard`) only; OBS-12 names flush as a cost to avoid ([cat] §4) | high: ocx and grim lose the record on Ctrl-C and have no signal handler ([fleet] §5) |
| exit-latency-budget | How long may telemetry delay exit, and how is it bounded (one deadline over DNS, TLS and send; abandoned thread; detached sender; first event early; exit code never changed)? | can:exit-latency-budget, cod:exit-latency-budget, fai:exporter-never-blocks-cli, pra:fire-and-forget-send, cod:silent-failure-detached-send, can:never-throw-and-self-diagnostics | partial: stream rows CLI-01 and peers ([cat] §3) | high: the fleet's 500 ms single deadline is the proven shape; exemplars range 100 ms to 10 s ([ex] §5) |
| processor-choice | Simple processor, batch processor, or no SDK pipeline at all, for a CLI, CI step, test run, function? | fai:simple-vs-batch, pra:default-sampler-always-on | uncovered | high: ocx and grim skip the SDK pipeline entirely ([fleet] §4) while OBS-12 bans the crates |
| short-process-metrics | What happens to periodic metric export (60 s default) and observable instruments in a 2 s process? | pra:default-sampler-always-on, can:temporality-delta-vs-cumulative | uncovered | medium |
| startup-cost | What do SDK init, resource detectors and auto-instrumentation cost at cold start, and when is a no-op SDK correct? | shi:startup-cost, lan:startup-cost, can:resource-merge-and-detectors | uncovered | medium: ocx gates shell latency in a benchmark ([chains] §6) |
| fork-exec-safety | What breaks across fork and exec (inherited locks, queues, threads, pre-fork servers, multiprocessing) and where must providers be built? | can:fork-exec-inheritance, fai:fork-exec-safety, lan:fork-exec-inheritance, lan:python-fork-safety | uncovered | medium: no pre-fork server in the fleet; `ocx` replaces itself with `exec()` ([chains] §4) |
| silent-loss-detection | How does an operator learn that export dropped data (queue overflow, swallowed errors, processed-not-delivered counters): self-metrics, internal logs, an expected-count check? | fai:self-diagnostics, lan:exporter-failure-visibility, lan:sdk-self-diagnostics, pra:otel-sdk-self-metrics, fai:env-parse-failures | uncovered | high: the default queue dropped 5,690 of 8,250 test spans with exit 0 ([fleet] smell 1) |
| retry-and-duplicates | What are OTLP retry, backoff, partial-success and duplicate semantics, and how are duplicates made detectable (event id, deterministic span ids)? | can:otlp-retry-duplicates-partial, cor:duplicate-sends, shi:duplicate-ids-retry, can:event-envelope-and-dedupe | uncovered | high: the ocx payload has no event id ([chains] smell 6) |
| offline-and-file-first | With no network: drop, spool to disk, or write a local file first (JSONL, Parquet) and replay; how is it bounded and what leaks into the spool? | can:offline-and-airgapped, cod:offline-airgap, shi:offline-airgap, lan:offline-retry-persistence, pra:file-first-export, pra:sender-durability | uncovered | high: the owner wants local analysis; `OCX_OFFLINE` disarms telemetry today ([fleet] §3) |
| delivery-topology | Direct to backend, local agent Collector or gateway, for CLI, CI and service; where can tail sampling live? | can:delivery-topology, can:head-vs-tail-for-cli, cod:tail-sampling-topology, pra:head-vs-tail-sampling | uncovered | medium: the fleet already has one gateway (`otel.ocx.sh`) |
| env-var-precedence | In what order do code, `OTEL_*` env, per-signal versus generic variables, system properties and `OTEL_CONFIG_FILE` win, per SDK? | can:env-var-precedence, cod:env-var-precedence, shi:env-var-precedence, lan:env-precedence-matrix, fai:config-precedence | uncovered: 0 `OTEL_*` hits ([cat] §4) | high: ocx and grim each reimplement precedence and diverge on `OTEL_LOGS_EXPORTER` ([fleet] smell 5) |
| otlp-endpoint-and-protocol | How is the final OTLP URL built (generic gets `/v1/<signal>`, per-signal used as-is), and why do SDK defaults differ (gRPC 4317 versus http/protobuf 4318, seconds versus ms)? | can:otlp-endpoint-url-rules, cod:otlp-endpoint-defaults, fai:otlp-endpoint-paths, lan:otlp-protocol-defaults, shi:duration-units | uncovered | high: the classic silent-drop cause; both fleet exporters read generic and per-signal endpoints |
| kill-switch-ladder | What disables telemetry at near-zero cost (`OTEL_SDK_DISABLED`, exporter `none`, tool flag), which SDKs ignore which variable, and how are invalid values parsed? | can:kill-switch-and-optout, cod:env-var-parsing, lan:env-var-support-gaps, fai:env-parse-failures | uncovered | high: per the compliance matrix `OTEL_SDK_DISABLED` is unsupported in Go, JS, Rust and Swift ([lan] cross-language facts) |
| declarative-config | When does `OTEL_CONFIG_FILE` replace env vars, what does it silence, and which SDKs implement it? | can:declarative-config, pra:declarative-config, cod:declarative-config, shi:declarative-config, shi:config-lang-gap | uncovered | medium: the fleet uses env only; the trap is that the file silences every env var |
| env-var-inventory | Which `OTEL_*` variables and values are current, deprecated or Development (Zipkin, `jaeger` propagator, `logging` exporter, `OTEL_EXPERIMENTAL_CONFIG_FILE`, `otlp/stdout`)? | cod:env-var-inventory, shi ("Use X not Y" table) | uncovered | medium |
| stability-and-pinning | How stable are spec, signals, semconv areas and SDKs as of 2026-12, and how does a rule pin and date them (facts registry; security fixes that change defaults in patches; vendor SDKs that switch collection on)? | can:stability-and-version-pinning, cod:semconv-stability-map, pra:semconv-churn, shi:semconv-churn, shi:sdk-status-per-lang, shi:security-breaks-semver, shi:vendor-sdk-defaults, shi:collector-churn, lan:logs-signal-maturity | uncovered: the facts mechanism exists and is unused for OTel ([cat] smell 8) | high: research drafts already disagree on one spec status ([cat] §3.7) |

### telemetry-usage: consent, identity, privacy

| slug | question | sources | coverage | priority |
|---|---|---|---|---|
| consent-default | Opt-in, opt-out or local-only for a developer tool; what does each cost in sample size and trust; what evidence backs the default? | pra:opt-in-vs-out, cod:consent-model, fai:opt-in-vs-out-trust, fai:local-first-design, shi:go-style-consent, can:usage-telemetry-vs-observability | uncovered; MKT-MEAS assigns CLI consent to `ux-cli`, which has no row ([cat] headline) | high: the fleet is opt-in while 7 of 10 exemplars are opt-out ([ex] §5) |
| opt-out-precedence | What is the precedence of tool env var, `DO_NOT_TRACK`, `OTEL_SDK_DISABLED`, config file, subcommand and CI detection, and how is each value parsed? | pra:opt-out-precedence, cod:optout-precedence, fai:opt-out-precedence, shi:usage-telemetry-optout, can:kill-switch-and-optout | uncovered: `DO_NOT_TRACK` 0 hits ([cat] §4) | high: ocx has a 12-row gate, grim a different one; exemplars parse `DO_NOT_TRACK` three ways ([ex] smell 4) |
| first-run-notice | Can any event leave before the notice is shown, and is the notice run itself silent? | pra:first-run-notice, fai:first-run-consent | uncovered | medium: decisive only if the default becomes opt-out |
| inspect-before-send | Does the tool offer a mode that prints exactly what would be sent, distinct from opt-out? | pra:inspect-before-send, fai:debug-preview, cod:data-allowlist-governance | uncovered | high: the fleet's debug audit line is the seed ([fleet] pattern 4); it makes the privacy claim checkable |
| identifier-policy | Which identifiers may a payload carry (none, random installation id with a never-sent salt, invocation id, hashed MAC, IP), and which are personal data? | pra:identifier-policy, cod:anon-id-and-ip, fai:cli-argv-env-capture | uncovered | high: ocx sends `host.name`, grim promises never to ([fleet] §6) |
| counters-vs-events | Upload aggregate counters (Go) or per-invocation events, at what time resolution, with what client-side sampling? | pra:counters-not-traces, pra:sampled-reporting-gate, pra:week-bucketing | uncovered | medium: both fleet CLIs send one event per command |
| payload-allowlist | Which fields leak (argv, paths, flag values, error text, repo names, URL queries), and is the defence an allow-list or a redactor? | pra:pii-in-attributes, fai:pii-in-attributes, cod:command-args-redaction, cod:url-and-query-redaction, cod:pii-scrub-pipeline, can:pii-and-secrets-in-telemetry, can:process-attrs-sensitivity, shi:url-redaction, shi:process-attrs-pii | partial: OBS-22 (redactor) and CS-OBS-20 (allow-list) are unreconciled ([cat] §3.3) | high: both fleet exporters already hand-pick fields; the rule must say which defence is required |
| ci-and-agent-detection | How does a tool detect CI and an AI-agent caller, tag it without leaking, and what changes in CI (no user id, synchronous flush, per-event `send_in_ci`)? | cod:ci-and-agent-detection, pra:agent-as-caller, pra:ci-invisible-by-design, fai:survivorship-ci-pollution, ana:ci-vs-human-split | uncovered; four incompatible `CI` semantics across sets ([cat] §3.1) | high: the fleet is CI-heavy and agent-driven; grim tags only a boolean `grim.ci` |
| crash-report-contents | What may a crash report carry, and when may it leave? | cod:crash-report-contents | partial: OBS-13 ([cat] §1C) | medium: no crash reporter in the fleet |
| install-time-collection | May anything be collected from installers and postinstall hooks? | fai:install-time-collection | uncovered | medium: the fleet ships shell and PowerShell installers (`www-setup`) |
| law-and-jurisdiction | Does ePrivacy 5(3) or GDPR recital 30 reach CLI telemetry, is the Digital Omnibus carve-out law, must GPC be honoured? | shi:eu-device-access, shi:gpc-us, cod:anon-id-and-ip | partial: MKT-MEAS-02/03 cover sites ([cat] §1C) | medium |
| data-governance | How is the collected-field list reviewed, versioned and published? | cod:data-allowlist-governance, pra:questions-first, pra:publish-the-data | partial: MKT-MEAS-01 decision record ([cat] §1C) | medium |
| backlash-evidence | What triggers backlash (first-run send, third-party processor, policy wording)? | fai:opt-in-vs-out-trust | uncovered | low: evidence for consent-default, not a rule |
| distro-phone-home | Will distributions patch out or reject telemetry? | cod:distro-phone-home | uncovered | low |
| third-party-phone-home | Which tools a pipeline runs phone home, and how are they silenced in children? | fleet pattern 10 (no scout) | uncovered | medium: the fleet already silences 5 tools ([fleet] §2 N9) |
| update-check-disclosure | Is a default-on update check telemetry, and which switch governs it? | fleet N6 (no scout) | uncovered | medium: ocx's update check sits outside its telemetry docs and opt-outs ([fleet] smell 11) |
| mobile-privacy-manifests | What must a Swift or mobile SDK declare (privacy manifest, required-reason APIs)? | cod:privacy-manifest-mobile, shi:app-store-manifests | uncovered | low: no mobile code in the fleet |

### telemetry-schema: names, attributes, signal shape

| slug | question | sources | coverage | priority |
|---|---|---|---|---|
| service-identity | What are `service.name`, `service.namespace`, `service.instance.id` and `service.version` for a CLI, a CI step, a library and a 200 ms process? | can:service-identity, cod:service-instance-id-short-lived, cod:service-name-default, pra:unknown-service-default, cor:instance-id-per-process, lan:resource-identity | uncovered | high: ocx and grim diverge on keys (`process.arch` versus `host.arch`, two installation-id keys) ([fleet] smell 5) |
| resource-merge-and-env | How do detectors, `OTEL_RESOURCE_ATTRIBUTES` and code merge, and what discards the whole variable? | can:resource-merge-and-detectors, cor:resource-attr-via-env | uncovered | medium: the CI action hand-builds the attribute string under a comma restriction ([chains] smell 4) |
| attribute-naming | Which rules must a custom attribute or metric name meet (namespacing, reserved `otel.*`, reverse-domain prefix), and how is one vocabulary declared once? | cod:attribute-naming-rules, can:instrumentation-scope-for-libraries | partial: OBS-20 for Rust ([cat] §1B) | high: one value is `ocx.ci.run_id` in CI and `cicd.pipeline.run.id` in the CLI ([chains] smell 4) |
| cicd-semconv-adoption | Which `cicd.*` and `vcs.*` attributes and metrics are safe while Release Candidate, what is missing (attempt, queue time, flake), and how is an extension named? | can:ci-pipeline-metrics, cod:cicd-semconv-stability, pra:cicd-semconv-gaps, shi:cicd-semconv-rc, lan:cicd-semconv-rc, cor:cicd-conventions-stability, ana:cicd-semconv-metrics | uncovered | high: ocx already emits `cicd.*` ([fleet] §4) |
| cli-span-semconv | What does a CLI process span carry (name, kind, `process.exit.code`, `error.type`) while the convention is Development and its propagation section a TODO? | can:cli-span-semconv, cod:cli-span-semconv | uncovered | high: every fleet tool is a CLI |
| process-attrs-sensitivity | Which `process.*` attributes are safe (exit code, pid) and which stay off by default (`command_args`, `command_line`, `executable.path`)? | can:process-attrs-sensitivity, cod:command-args-redaction, shi:process-attrs-pii | partial: CS-OBS-20 bans argv ([cat] §1B) | high: ocx records `process.pid` and parent pid ([fleet] §4) |
| error-recording | How are status, `error.type` and exceptions recorded once (exceptions as log records, span events deprecated, handled errors not errors)? | can:error-recording, cod:error-type-discipline, shi:span-events-exit, shi:logs-as-events | partial: OBS-21, CS-OBS-21 ([cat] §1B) | high: span-event advice went stale in 2026 |
| signal-shape | For a one-shot CLI: one wide root span or event, many child spans, logs or counters; when do metrics still earn their place? | pra:main-span-wide-event, pra:wide-vs-pillars, can:span-granularity, pra:wide-event-cost, pra:operator-experience | partial: OBS-17 and OBS-18 (one root span, constant names) ([cat] §1B) | high: the fleet exports hand-built log records only, never spans ([fleet] §4) |
| cardinality-budget | Which attributes may be metric dimensions (never run id, commit, path, user), what do SDKs do at their limit (2000, `otel.metric.overflow`), and where is cardinality enforced? | can:cardinality-limits, pra:cardinality-discipline, pra:cardinality-capping, cod:cardinality-budget, fai:cardinality-budget, fai:cardinality-incident-pattern, fai:matrix-series-merge, shi:attr-limits-cardinality, lan:metric-cardinality, cor:run-id-cardinality, ana:cardinality-budget | uncovered: "cardinal" 0 hits; `run_id` versus closed-set attributes unreconciled ([cat] §3.4, §4) | high: 82 matrix jobs up to 42 legs would each be a series ([chains] headline) |
| metric-naming-units | Which naming, UCUM unit (`s`, `By`, `{run}`) and pluralisation rules apply, and how do names translate to Prometheus? | can:metric-naming-units, cod:metric-naming-units, ana:units-ucum | partial: CS-OBS-22 seconds histogram ([cat] §4) | high: the fleet already sends seconds as double; spanmetrics defaults to ms |
| semconv-migration | How is an attribute renamed without breaking dashboards (`OTEL_SEMCONV_STABILITY_OPT_IN` with `/dup`, schema URL, dual emit)? | cod:semconv-opt-in-env, shi:semconv-opt-in, can:schema-evolution-of-own-telemetry, cod:schema-url-evolution | uncovered | medium: the fleet must rename `ocx.ci.*` toward `cicd.*` |
| registry-gate | Can Weaver (`registry check`, `diff`, `live-check`) or promtool and pint enforce a project vocabulary in CI? | cod:weaver-registry-gate, cod:rule-lint-toolchain | uncovered | medium: the most direct "a rule can check this" lever |
| library-instrumentation-scope | How does a library obtain its tracer and meter (API-only dependency, no `service.name`, no-op without SDK)? | can:instrumentation-scope-for-libraries | partial: CS-OBS-13/17, PY-OBS-01 analogue ([cat] pattern 4) | medium: `ocx-mirror-sdk` is a library |
| log-trace-correlation | How do logs carry `trace_id`/`span_id`, and do CLI logs go to stderr or OTLP? | can:log-trace-correlation | partial: stream rows CLI-01 and peers ([cat] §3) | medium: about 811 unstructured log sites in ocx ([fleet] smell 6) |
| clock-skew-and-timestamps | How do skewed clocks across CI machines distort ordering, durations and last-success gauges, and which timestamp is authoritative? | can:clock-skew-and-timestamps, fai:clock-skew, ana:clock-and-timezone | uncovered: no clock rule ([cat] §4) | medium: CI test spans start and end in one instant with duration as an attribute ([fleet] §4) |
| http-and-process-semconv | Which HTTP client and process metrics are Stable enough to chart (2 of 10 HTTP metrics Stable; process metrics mostly RC)? | ana:semconv-http-names, ana:semconv-process-runtime | uncovered | medium: registry clients are the fleet's main network work |
| exemplars | How do exemplars link a metric outlier to a trace without a high-cardinality label? | can:exemplars-link-metric-to-trace, pra:exemplars-link, ana:exemplars-links | uncovered | low |
| genai-semconv | Where do GenAI and agent conventions live now and how stable are they? | ana:semconv-genai-moved, shi:ai-agent-telemetry | uncovered | medium: the AI-agent use case depends on it |
| profiles-signal | Is the profiles signal adoptable anywhere in 2026? | can:profiles-signal, pra:profiles-signal, shi:profiles-readiness, lan:profiles-signal | partial: GO-OBS-05/13 pprof only ([cat] §1B) | low: spec Alpha, proto breaking each release |

### telemetry-analysis: metrics per use case, queries, dashboards, alerts

| slug | question | sources | coverage | priority |
|---|---|---|---|---|
| method-per-use-case | Which method (RED, USE, golden signals, pipeline SLIs) fits CLI, service, CI pipeline, build tool, library, batch job, desktop app and AI agent, and what metric set results? | can:method-per-use-case, pra:red-use-for-cli, ana:framework-per-use-case, ana:cli-metric-set, ana:agent-metric-set | uncovered | high: owner priority (g); no canonical CLI or CI method exists |
| ci-metric-menu | Which CI metrics (queue time, p50/p95 duration, flake rate, rerun rate, cache hit, time to green) come from timestamps and the GitHub jobs API alone? | ana:ci-metric-menu, ana:github-api-as-source, ana:flake-rerun-definition, ana:ci-slo-menu | uncovered | high: 517 jobs and zero step timing in the fleet ([chains] §6) |
| batch-job-metrics | Last-success timestamp, attempts beside failures, push versus textfile versus OTLP, zero series present from the start? | can:batch-job-metrics, cod:batch-job-metrics, fai:batch-job-metrics, fai:missing-zero-series, can:alert-on-symptoms | uncovered | high: every CI step and mirror run is a batch job |
| temporality | Delta or cumulative for short-lived processes, and what do backends do with each and with resets? | can:temporality-delta-vs-cumulative, pra:delta-vs-cumulative, fai:temporality-mismatch, fai:counter-reset-queries, shi:delta-vs-cumulative, ana:temporality-delta-cumulative | uncovered | high: a fleet process lives seconds |
| histograms-and-percentiles | Explicit versus exponential or native histograms, bucket choice for ms-to-hours durations, never averaging percentiles? | can:histograms-and-buckets, pra:histogram-choice, pra:native-histogram-status, fai:percentile-averaging, fai:histogram-bucket-choice, ana:percentile-aggregation, ana:bucket-choice | uncovered | high: CI durations run seconds to hours, past every default bucket |
| sampled-counts | How are counts corrected under sampling (per-event sample rate, adjusted count from `th`)? | pra:sample-rate-attribute, ana:sampling-adjusted-counts, fai:sampling-bias-aggregates | uncovered | medium |
| storage-ladder | Which storage rung per scale (file exporter, DuckDB, Parquet, ClickHouse/ClickStack, LGTM, hosted), and what triggers the next rung? | ana:local-store-ladder, ana:clickstack-option, ana:lgtm-image-limits, ana:otlp-to-parquet, ana:backend-comparison-unverified, pra:wide-event-cost | uncovered | high: the owner made tool choice a research output |
| file-exporter-to-duckdb | How is Collector file-exporter output (one JSON object per batch) or the DuckDB `otlp` extension queried, and what does each break? | ana:file-exporter-ops, ana:duckdb-otlp-ext, ana:duckdb-json-fallback, pra:otlp-in-duckdb | uncovered | high: the zero-backend path the fleet can run today |
| span-sql-recipes | Which SQL recipes (critical path, regression between commits, slowest steps, cache hit versus miss, counts by version) work over span and log tables? | ana:span-sql-recipes, ana:change-detection | uncovered | high: the owner asked for ready queries |
| promql-traceql-logql | Which PromQL, TraceQL and LogQL queries answer the same questions, given Prometheus OTLP translation and `target_info`? | can:prometheus-bridge, cod:resource-to-prom-mapping, shi:prometheus-otlp, shi:loki-labels, shi:tempo-extrapolation | uncovered | medium |
| derived-metrics | Should metrics be derived in the Collector from spans or logs (spanmetrics, count connector) instead of emitted in-process? | ana:spanmetrics-derived | uncovered | high: grim already documents collector-derived metrics from log events ([fleet] smell 10) |
| dashboards-as-code | Which dashboard artefact ships (Grafana schema v2, Classic JSON, Foundation SDK, Perses), and how is it versioned and imported? | ana:dashboard-schema-v2, ana:dashboards-as-code-tool, shi:dashboards-as-code | uncovered | high: no dashboard is committed anywhere in the fleet ([chains] §6) |
| dashboard-per-use-case | Which panels answer the questions for CLI fleet, CI pipeline, build, service and agent? | ana:dashboard-per-usecase, ana:dashboard-design-rules, fai:alert-and-dashboard-rot | uncovered | high: owner priority (g) |
| slo-and-burn-rate | Which SLOs and multiwindow burn-rate alerts fit low-traffic CI and batch work, and which SLO-as-code tool? | can:slo-burn-rate-alerting, ana:burn-rate-alerts, ana:slo-as-code, cod:alerting-rules | uncovered | medium |
| dora-metrics | How do the five current DORA metrics map to computable queries? | ana:dora-current | uncovered | medium |
| usage-analysis-claims | What can be claimed from opt-in usage data (version adoption, command frequency, cohort bias, CI versus human split)? | ana:opt-in-cohort-bias, pra:questions-first, fai:sampling-bias-aggregates | partial: MKT-MEAS-14 ([cat] §1C) | high: both fleet CLIs collect exactly this data |

### telemetry-languages: per-language integration

| slug | question | sources | coverage | priority |
|---|---|---|---|---|
| rust-integration | Which crates interlock (opentelemetry 0.33.x, tracing-opentelemetry, appender-tracing), what does traces-at-Beta mean for pinning, and how does a CLI initialise and shut down without the wrong tokio runtime? | lan:rust-trace-beta, lan:rust-tokio-runtime, shi:rust-trio, fai:version-skew, fai:global-provider-order, fai:span-end-guarantee, fai:async-context-loss | partial: OBS-01..26 ([cat] §2) | high: the fleet's main language; OBS-12 is contradicted by ocx and grim |
| python-integration | Packages, fork safety, `LoggingHandler`, logs at Development, timeout units, zero-code under `uv`? | lan:python-fork-safety, lan:logs-signal-maturity | partial: PY-OBS-01..06 ([cat] §2) | high: `ocx-mirror-sdk`, test harnesses and `bep_to_otlp.py` |
| typescript-integration | Init before imports, ESM preload, context manager, shutdown on SIGTERM, Deno and Bun, VS Code extension telemetry API? | lan:node-init-order, lan:logs-signal-maturity | partial: TS-OBS-01..04 ([cat] §2) | high: indexer, VS Code extension, catalog |
| shell-integration | otel-cli, Thoth, other libraries or raw `curl`; portable id generation? | lan:shell-tooling-choice, lan:shell-id-generation | uncovered: SH-ERR-20 only ([cat] §2) | high: every CI step is shell |
| powershell-integration | potel, OtelCollector JSON, `ActivitySource` in pwsh; PowerShell 5.1 versus 7; flush? | lan:ps-options | uncovered ([cat] §2) | medium: the Windows installer |
| go-integration | otelslog bridge, unsupported `OTEL_SDK_DISABLED`, `os.Exit` skipping deferred shutdown? | languages Go section | partial: GO-OBS-01..03; the set states its OTel gap ([cat] §2) | medium: no Go in the fleet |
| dotnet-integration | `AddSource`/`AddMeter` silence, gRPC default, disposal in console apps? | lan:dotnet-addsource | partial: CS-OBS-* ([cat] §2) | medium: no C# in the fleet ([fleet] headline) |
| java-integration | Agent versus starter versus SDK versus Micrometer, two providers, shutdown hooks? | lan:java-agent-vs-sdk | partial: JAVA-ERR-07, JAVA-API-14 ([cat] §2) | medium |
| kotlin-integration | opentelemetry-java or opentelemetry-kotlin (v0.11, Development); coroutine context; KMP tiers? | lan:kotlin-production-path, lan:kotlin-android-ios-support | uncovered ([cat] §2) | low |
| swift-integration | Which bridge trait (swift-log, swift-metrics, distributed-tracing); task-local context; no `OTEL_*` support? | lan:swift-bridges | uncovered ([cat] §2) | low |
| cpp-integration | ABI version, static versus shared, header-only fixes, protobuf and abseil versions? | lan:cpp-abi-linkage | uncovered ([cat] §2) | low |
| zero-code-vs-manual | When is zero-code (agent, profiler, eBPF, compile-time) acceptable for a CLI or build step? | lan:zero-code-vs-manual, shi:obi-zero-code | uncovered | low: zero-code targets services, the fleet ships CLIs |

### telemetry-build-tools

| slug | question | sources | coverage | priority |
|---|---|---|---|---|
| build-event-span-mapping | What is the canonical span and metric mapping per build-tool event stream (Bazel BEP and profile, Gradle `BuildService`, Maven mojo, ninja log, Nix `internal-json`, Cargo build-analysis), and where is the trace boundary? | lan:build-tool-mapping, pra:build-tool-tracing, shi:build-tool-telemetry, ana:build-tool-metrics | partial: BZL-CI-32/33 ([cat] §1B) | medium: the fleet's `bep_to_otlp.py` exists and works |
| bazel-invocation-identity | How does the Bazel invocation id relate to the CI trace (`--build_request_id`, `--bes_upload_mode`, no `TRACEPARENT`)? | [ex] §2.6, languages Bazel section | partial: BZL-CI-32/33 | medium: BEP traces are unlinked to the run ([fleet] §4) |
| cargo-timing-surface | Which Cargo timing outputs are safe to depend on (`--timings=json` removed, `-Zbuild-analysis` unstable)? | lan:cargo-unstable-surface | uncovered | medium: Rust fleet |
| maven-extension-defaults | How is the Maven extension enabled safely (exporter `none` by default, fixed `service.name`, parent context from env)? | lan:maven-ext-defaults | uncovered | low: no Maven in the fleet |
| gradle-scan-vs-otlp | Build Scan or a `BuildService` OTLP exporter: data egress, terms, air-gapped? | lan:gradle-develocity-vs-otlp | partial: GRADLE-CI-05/06 | low |
| nix-log-sink | How does `json-log-path` become spans without multi-process write corruption? | lan:nix-json-log-sink | partial: NIX-INP-06 (flag only) | low |
| cmake-ctest-ninja | What can CMake profiling, CTest results and `.ninja_log` give a trace? | languages CMake section | uncovered | low |
| cache-hit-truth | Do build cache-hit metrics measure what they claim? | fai:cache-hit-lies | partial: BZL-CI-32 | low: no source found |

### telemetry-use-cases (cross-cutting)

| slug | question | sources | coverage | priority |
|---|---|---|---|---|
| service-specifics | What changes for a long-running service (RED, scrape versus push, tail sampling, `target_info`, zero-code)? | can:prometheus-bridge, shi:obi-zero-code, can:method-per-use-case | partial: GO-OBS-05, OBS-12 daemon exception ([cat] §2) | medium: no service in the fleet |
| desktop-app | How does a desktop app or editor extension honour the host's telemetry setting and pass it to the CLI it spawns? | fleet smell 8 (no scout) | partial: TS-OBS-01 ([cat] §2) | medium: the VS Code extension ignores `isTelemetryEnabled` ([fleet] §1) |
| ai-agent | What does an AI agent emit (GenAI spans, tokens, tool-call errors) and what does a tool record about an agent caller? | ana:agent-metric-set, pra:agent-as-caller, shi:ai-agent-telemetry | uncovered | medium: the fleet's callers are agents |
| test-run-telemetry | How are test results exported (JUnit to OTLP, pytest-otel, xdist propagation, zero-duration spans)? | [ex] §2.8, [fleet] N3 | uncovered | medium: 4 JUnit push sites lose spans silently |
| collector-operations | Processor order, `memory_limiter` loss for non-retrying senders, batch processor migration, redaction processor, version pinning? | cod:collector-order, shi:collector-batch-exit, shi:collector-churn, cod:pii-scrub-pipeline | uncovered | medium: the fleet runs one gateway |
| backend-reference | What does each backend do with OTLP (Prometheus OTLP receiver, Loki labels, Tempo, Jaeger v2, Honeycomb, Datadog, Sentry, PostHog) and each CI-native surface? | shi Use-X-not-Y table, ana:backend-comparison-unverified | uncovered | medium: owner decision: one dated reference |

## Scout conflicts

Each row: the disagreement, who holds which side, and what a dive must fetch
or run to settle it. The dive named in the last column owns the settlement.

| # | Fact in dispute | Side A | Side B | Settle by | Owner dive |
|---|---|---|---|---|---|
| 1 | Env-var carrier spec status | Stable since spec 1.63 (2026-11-23): canonical, codified, shifts, languages, failure; correlation reads Stable on the raw page | Release Candidate: practitioner, the 2026 blog (feedback to at least 2026-11-02), the ocx ADR, C# research drafts ([cat] §3.7) | Quote the Status line of the raw `env-carriers.md` and the 1.63.0 release note; date the blog | env-carrier |
| 2 | Whether the carrier spec says children "must not be spawned" | codified: sentence seen only through a fetch summary | languages and canonical paraphrase it as "SDKs must not spawn children for propagation" | Quote the sentence from the raw spec | env-carrier |
| 3 | Whether SDKs auto-read `TRACEPARENT` | correlation: seven SDK carriers listed in the spec | languages: auto-extraction is open in spec issue #5398 | Fetch #5398 and each SDK's carrier package; probe locally | env-carrier |
| 4 | Whether `cicd.pipeline.run.id` exists | correlation and languages: in the registry | practitioner and shifts: the run span defines no run id | Quote the cicd registry entry and the run-span attribute table | ci-run-identity |
| 5 | githubreceiver trace-id formula and rerun handling | practitioner and shifts (from the CNCF post): run id and check-run id, reruns undocumented | exemplars (source): `sha256(run, attempt, 't')`, new trace per attempt with a link to N-1 | Read `trace_event_handling.go` at HEAD | ci-run-identity |
| 6 | CNCF article date | practitioner: 2026-09-08 URL | shifts: 2026-10-21 URL with a `-2` suffix | Fetch both, record which is canonical | ci-run-identity |
| 7 | Declarative config maturity and SDK support | shifts and canonical: data model Stable; Python 1.43+ ships `configure_sdk()` | practitioner: "approaching stabilization"; blog: Python and .NET in development; matrix: .NET unsupported, Python and Rust blank; Java still uses an experimental property | Blog, `opentelemetry-configuration` releases, per-SDK release notes | env-config-contract |
| 8 | Python OTLP defaults | spec: http/protobuf on 4318, timeouts in ms | languages, from Python docs: endpoint 4317, timeout `10` seconds | Read SDK code and probe | env-config-contract, lang-python-js |
| 9 | Logs stability for JS and Swift | status page: Development | repo READMEs: Stable | Status page versus package metadata and changelogs | env-config-contract |
| 10 | Python `BatchSpanProcessor` fork safety | failure: reinitialised in the child, fork-safe for its own state | languages: not fork-safe, build post-fork | Read current source (`os.register_at_fork`), run a fork test | lang-python-js |
| 11 | tracing-opentelemetry to opentelemetry pairing | shifts: 0.33 pairs with 0.33 | languages: tracing-opentelemetry 0.34.0 docs link opentelemetry 0.33.0 | crates.io dependency metadata | lang-rust |
| 12 | Code versus env precedence | canonical: user code beats `OTEL_RESOURCE_ATTRIBUTES` | failure: Rust flipped to code over env in 2025 and was the odd one out; languages: Java system properties beat env | Per-SDK docs and a probe grid | env-config-contract |
| 13 | gh telemetry precedence documented or not | practitioner: `GH_TELEMETRY` versus `DO_NOT_TRACK` ranking undocumented | exemplars: documented in `help_topic.go`, `GH_TELEMETRY` > `DO_NOT_TRACK` > config | Live gh telemetry page plus source | consent-and-optout |
| 14 | `DO_NOT_TRACK` accepted values | donottrack.sh: value `1` | exemplars: dagger `1` only, gh and turborepo `1` or `true`; ocx treats unrecognised values as not an opt-out | Fetch donottrack.sh text; decide parsing | consent-and-optout |
| 15 | Maven extension and `TRACEPARENT` | languages and correlation (README): no parent-context mention | exemplars (source): extracts from env with an upper-casing getter | Read source at the latest release | wave 2: build-gradle-maven |
| 16 | Maven extension export default | languages: exports only when `OTEL_TRACES_EXPORTER=otlp` | exemplars: forces `none` only when no exporter and no endpoint are set | Source plus a probe | wave 2: build-gradle-maven |
| 17 | otel-cli maintenance | languages: last release v0.4.5, 2024-04-01 | exemplars: last commit 2025-04-21 | Repo releases, commits, forks | lang-shell-powershell |
| 18 | DuckDB otlp extension capabilities | practitioner: docs self-contradict on gRPC | analysis: docs disagree on minimum DuckDB version | Install it, test both | query-recipes |
| 19 | Rust `opentelemetry*` crates in a short-lived CLI | catalog OBS-12: banned ([cat] §1B) | fleet: ocx and grim depend on four `=0.33.1` crates, logs only ([fleet] §1) | Measure cost and decide the rule | lang-rust, exit-and-flush |
| 20 | Usage-telemetry default | frame and fleet: opt-in | exemplars: 7 of 10 opt-out; shifts: gh moved to opt-out in 2026 | An evidence-backed default, recorded as an owner decision | consent-and-optout |
| 21 | Size of grim's telemetry module | fleet-inventory: 3,855 lines | invocation-chains: 3,128 lines in 10 files | `wc -l` with one stated file list (cosmetic) | none: note only |
| 22 | SDK wrappers named in the brief | frame and brief: Python and C# SDKs wrap a CLI | fleet and chains: no C# code in the 20 repos; the SDK hops are `ocx_sdkgen` (Rust) and `ocx-mirror-sdk` (Python) | Already settled by the audits; CS-OBS-29 needs re-grounding | env-carrier |

## Selected for wave 1

Selection order, applied in turn: uncovered first; then leverage for the
adopting fleet; then where agents demonstrably get it wrong; then where a
rule can actually check the answer. Result: 6 groups, 15 dives.

| group | dive | label | why it is in wave 1 |
|---|---|---|---|
| telemetry-correlation | env-carrier | Env-var trace-context carrier: status, SDK support, process-tree rules | uncovered and forbidden by CS-OBS-29; ADR rests on a dated status; owner priority (a) |
| telemetry-correlation | ci-run-identity | CI run, attempt and job identity mapped onto traces | uncovered; run id without attempt and 21 unlinked dispatch hops in the fleet; owner priority (a) |
| telemetry-runtime | exit-and-flush | Flush, exit budget and processor choice for short-lived processes | agents reach for the batch SDK and lose data at exit; OBS-12 conflict; measurable by a timing check |
| telemetry-runtime | delivery-and-loss | Detecting loss, retries, duplicates and offline delivery | fleet's proven failure mode (46 to 69 percent silent span loss); count check is checkable |
| telemetry-runtime | env-config-contract | The `OTEL_*` configuration contract and its precedence across SDKs | uncovered; two fleet exporters reimplement and diverge; probe grid is checkable |
| telemetry-usage | consent-and-optout | Consent default, opt-out precedence, first-run notice | owner priority (f); dangling catalog pointer; zero-connection matrix is checkable |
| telemetry-usage | identity-and-payload | Identifiers, payload contents and the PII defence | owner priority (f); ocx and grim disagree on `host.name`; canary test is checkable |
| telemetry-schema | attribute-vocabulary | Resource, attribute and naming vocabulary for CLIs and CI | the fleet emits two vocabularies for one fact; Weaver can check it |
| telemetry-schema | signal-shape-and-cardinality | Which signal answers which question, and the cardinality budget | the fleet exports no spans; cardinality has zero catalog hits |
| telemetry-analysis | metric-sets | The best metric set per use case | owner priority (g); also owns the per-use-case nuance (d) for metrics |
| telemetry-analysis | query-recipes | Runnable queries over exported telemetry, tested on real data | owner priority (g); tool choice is an output |
| telemetry-analysis | dashboards-and-alerts | Dashboard designs and alert rules, built, imported and linted | owner priority (g); no dashboard exists in the fleet |
| telemetry-languages | lang-rust | Rust: crates, tracing bridge, short-lived CLI integration | owner priority (b); the fleet's main language; OBS-12, OBS-17, OBS-23 revisions |
| telemetry-languages | lang-python-js | Python and TypeScript/JavaScript: SDKs, init, shutdown, carriers | owner priority (b); fleet SDK, scripts, indexer and VS Code extension |
| telemetry-languages | lang-shell-powershell | POSIX shell, Bash and PowerShell: spans and context from CI steps | owner priority (b); every CI step is shell; the credential leak lives in a shell step |

The commissions are in
[`telemetry-topic-map/scratch/wave1.json`](telemetry-topic-map/scratch/wave1.json),
one object per dive, handed to the worker verbatim after the worker brief.

### Owner priorities: where each one lives

| Priority | Owner |
|---|---|
| (a) identity across invocations and CI runs | wave 1, telemetry-correlation (env-carrier, ci-run-identity) |
| (b) per-language integration | wave 1: Rust; Python and TypeScript/JavaScript; POSIX shell/Bash and PowerShell. Wave 2: Go and C#/.NET; Java and Kotlin; Swift and C++. Reason for the split: wave 1 takes the languages the fleet ships and that wave 1's own experiments use; no Go, C#, Java, Kotlin, Swift or C++ code exists in the 20 repos ([fleet] headline, [chains] §4), and the C# fate (CS-OBS-29) depends on the wave-1 carrier verdict |
| (c) build tools Bazel, CMake, Gradle, Maven, Nix, Cargo | wave 2, telemetry-build-tools. Reason: every build-tool mapping hangs off the wave-1 decisions on trace identity, carrier and signal shape (a BEP trace must know which CI trace it joins); in the fleet only Bazel produces telemetry and its converter already works with its own count check ([fleet] §2 N4) |
| (d) per-use-case nuance | wave 1 for CLI, CI pipeline, batch job and test run (runtime and schema dives answer per use case) and for the metric set of all eight use cases (metric-sets). Wave 2, telemetry-use-cases, for service, library, desktop app and AI agent depth. Reason: the fleet has no service, one library, one editor extension; the agent surface depends on the GenAI repo, which wave 1 only fetches |
| (e) language-agnostic patterns | wave 1, telemetry-runtime and telemetry-schema |
| (f) usage telemetry: consent, identity, privacy | wave 1, telemetry-usage |
| (g) analysis: metrics per use case, queries, dashboards, tool choice | wave 1, telemetry-analysis |

### Language ownership by wave

| Wave | Dive | Languages |
|---|---|---|
| 1 | lang-rust | Rust |
| 1 | lang-python-js | Python, TypeScript/JavaScript (Node, Deno, Bun, VS Code) |
| 1 | lang-shell-powershell | POSIX shell, Bash, PowerShell 5.1 and 7 |
| 2 | lang-go-dotnet | Go, C#/.NET |
| 2 | lang-jvm | Java, Kotlin |
| 2 | lang-swift-cpp | Swift, C++ |

## Planned for wave 2

Wave 2 starts from wave 1's decisions; each dive below names the wave-1
input it needs.

| group | dive | question set (map rows) | needs from wave 1 |
|---|---|---|---|
| telemetry-languages | lang-go-dotnet | go-integration, dotnet-integration; Go `envcar`, otelslog, `os.Exit`; .NET `AddSource`, gRPC default, the CS-OBS-29 rewrite | env-carrier verdict, env-config matrix |
| telemetry-languages | lang-jvm | java-integration, kotlin-integration; agent versus SDK, shutdown hooks, coroutine context | env-config matrix |
| telemetry-languages | lang-swift-cpp | swift-integration, cpp-integration; bridge traits, no `OTEL_*` in Swift; ABI and linkage in C++ | env-config matrix |
| telemetry-build-tools | build-bazel-cargo | build-event-span-mapping, bazel-invocation-identity, cargo-timing-surface, cache-hit-truth | ci-run-identity scheme, signal shape |
| telemetry-build-tools | build-gradle-maven | maven-extension-defaults, gradle-scan-vs-otlp; settles conflicts 15 and 16 | env-carrier verdict |
| telemetry-build-tools | build-cmake-nix | cmake-ctest-ninja, nix-log-sink | signal shape |
| telemetry-use-cases | service-and-library | service-specifics, library-instrumentation-scope, delivery-topology tail sampling, prometheus bridge | runtime and schema dives |
| telemetry-use-cases | desktop-and-agent | desktop-app, ai-agent, genai-semconv, test-run-telemetry | metric-sets, consent-and-optout |
| telemetry-pipeline | collector-and-backends | collector-operations, backend-reference (the one dated `facts.md` reference), out-of-band-ci-tracing | query-recipes storage ladder, ci-run-identity |
| telemetry-schema | schema-evolution-and-time | semconv-migration at fleet scale, clock-skew-and-timestamps, exemplars, http-and-process-semconv | attribute-vocabulary |
| telemetry-usage | crash-and-law | crash-report-contents, law-and-jurisdiction, install-time-collection, data-governance, update-check-disclosure | consent-and-optout, identity-and-payload |

Rows carried without a dive of their own, absorbed by the dive named:
`ignore-and-require-switch`, `env-stripping-boundaries`, `env-key-normalization`
(env-carrier); `sampling-consistency`, `ci-native-injection`,
`run-id-carrier-choice` (ci-run-identity); `fork-exec-safety`, `startup-cost`,
`short-process-metrics` (exit-and-flush); `delivery-topology` (delivery-and-loss,
tail sampling moves to wave 2); `declarative-config`, `env-var-inventory`,
`stability-and-pinning` (env-config-contract); `third-party-phone-home`,
`first-run-notice`, `inspect-before-send` (consent-and-optout);
`counters-vs-events`, `process-attrs-sensitivity` (identity-and-payload);
`log-trace-correlation`, `registry-gate` (attribute-vocabulary);
`metric-naming-units`, `derived-metrics` (signal-shape-and-cardinality);
`temporality`, `histograms-and-percentiles`, `batch-job-metrics`, `dora-metrics`,
`usage-analysis-claims` (metric-sets); `sampled-counts`, `promql-traceql-logql`
(query-recipes); `slo-and-burn-rate` (dashboards-and-alerts).

## Deferred

| slug | reason |
|---|---|
| profiles-signal | spec Alpha, OTLP profiles proto breaks every release; only Java ships an alpha SDK |
| zero-code-vs-manual (OBI, agents) | targets services on Linux; the fleet ships CLIs; revisit with service-and-library |
| otel-arrow (shi) | weekly breaking releases, no fleet volume that needs it |
| retroactive-sampling, tracing-lock-in-sampling (pra) | talk titles and an interview only; no primary design |
| carrier-size-limits | W3C minimums are known; no fleet hop comes near them |
| event-envelope-carry | no queue or bus in the fleet |
| existing-invocation-ids | low leverage; noted in ci-run-identity as prior art |
| mobile-privacy-manifests | no mobile code; Apple page not fetched |
| distro-phone-home, backlash-evidence | evidence rows feeding consent-default, not rules |
| kotlin KMP tier detail | folded into lang-jvm only if production JVM use is recommended |
| alert-and-dashboard-rot, logging-outage (fai) | opinion and secondary postmortems; no controlled evidence |
| publish-the-data (pra) | a policy choice for the owner, not a rule |

## Artifact set (revised)

The frame's set assumed a rule directory; the catalog rule is one file
`rules/<stem>.md` under 200 lines whose depth lives in
`skills/<stem>-reference/` ([cat] §5.1, §5.3). Revised:

### Rules

| Rule | Loads on (`paths`) | Body | Depth skill |
|---|---|---|---|
| `telemetry-quality` | telemetry source (`**/telemetry/**`, `**/*telemetry*.{rs,py,ts,mjs,go,cs,swift,kt,java,sh,ps1}`), Collector and SDK config (`**/otel*.y*ml`, `**/*collector*.y*ml`, `**/otel-config*.y*ml`), CI files (`.github/workflows/*.y*ml`, `.github/actions/**/action.y*ml`, `.gitlab-ci.yml`, `.buildkite/**`) | scope, the Gate, about 20 non-negotiables citing `TEL-*` ids, a routing table, Severity, Siblings | `telemetry-quality-reference` |
| `telemetry-dashboards` (conditional) | dashboard JSON and dashboard code, alert and recording rule YAML, SLO specs, `**/queries/**/*.sql` | non-negotiables for panels, alerts and queries | `telemetry-dashboards-reference` |

`telemetry-dashboards` ships only if the analysis dives return at least ten
rows with a lint command; otherwise its content folds into the
`telemetry-analyze` skill. Loading `telemetry-quality` on every workflow edit
is deliberate: identity rows bind there.

### ID prefixes

No `TEL` family exists among the 236 in the catalog (checked by extracting
every table-row id from `rules/` and `skills/`, 2026-12-04). The taken
families `OBS`, `PY-OBS`, `TS-OBS`, `GO-OBS`, `CS-OBS`, `DOC-OBS`, `MKT-MEAS`
are not reused.

| Prefix | Content | Wave |
|---|---|---|
| `TEL-CORR` | env carrier, trust, process-tree propagation | 1 |
| `TEL-CI` | CI run, attempt and job identity; handoff recipes | 1 |
| `TEL-RUN` | flush, exit budget, processor choice, loss detection, retries, offline | 1 |
| `TEL-CFG` | `OTEL_*` contract, precedence, kill switch, declarative config | 1 |
| `TEL-USE` | consent default, opt-out ladder, notice, inspect mode, CI and agent tagging | 1 |
| `TEL-PRIV` | identifiers, never-collected list, allow-list, canary, crash reports | 1 |
| `TEL-ATTR` | resource, naming, `cicd.*`, error recording, migration | 1 |
| `TEL-SIG` | signal shape, cardinality, units, derived metrics | 1 |
| `TEL-RS`, `TEL-PY`, `TEL-TS`, `TEL-SH`, `TEL-PSH` | language rows, wave 1 (`TEL-PSH` avoids reading as the `PS-` PowerShell family) | 1 |
| `TEL-GO`, `TEL-CS`, `TEL-JAVA`, `TEL-KT`, `TEL-SW`, `TEL-CPP` | language rows | 2 |
| `TEL-BZL`, `TEL-CARGO`, `TEL-GRADLE`, `TEL-MVN`, `TEL-CMK`, `TEL-NIX` | build-tool rows | 2 |
| `TEL-SVC`, `TEL-LIB`, `TEL-DESK`, `TEL-AGENT` | use-case rows | 2 |
| `TEL-DASH`, `TEL-ALERT`, `TEL-QRY` | rows of `telemetry-dashboards` | 1 |
| `TEL-F01…` | dated facts in `references/facts.md` (matches the `[A-Z]+-F[0-9]+` facts id form) | 1 |

### Depth files

`skills/telemetry-quality-reference/`: `SKILL.md`, `correlation.md`,
`ci-identity.md`, `runtime.md`, `delivery.md`, `config.md`,
`usage-consent.md`, `privacy.md`, `vocabulary.md`, `signals.md`,
`use-cases.md`, `rust.md`, `python.md`, `typescript.md`, `shell.md`,
`powershell.md`; wave 2 adds `go.md`, `dotnet.md`, `jvm.md`, `swift.md`,
`cpp.md`, `build-tools.md`, `backends.md`; `references/facts.md` (dated
defaults, stability levels, env-var support, refresh 90 days); `checks/`:
`carrier_continuity.py` (three-process trace continuity through a file
exporter), `exit_budget.py` (added exit latency against a blackhole
endpoint), `count_check.py` (expected versus received spans),
`optout_matrix.py` (zero outbound connections under any off source),
`canary_payload.py` (planted secret absent from every exported byte),
`fixtures/`. Each script gets `--self-test` and joins the `taskfile.yml`
self-test loop.

`skills/telemetry-dashboards-reference/`: `SKILL.md`, `dashboards.md`,
`alerts.md`, `queries.md`, `checks/dashboard_lint.py` (unit set, no average
of a quantile, datasource as variable), a `pint` config, `fixtures/`.

### Procedure skills

| Skill | Use when |
|---|---|
| `telemetry-instrument` | adding telemetry to a tool that has none or too little: signal shape, config contract, consent ladder, exit budget |
| `telemetry-correlate` | carrying identity across processes, steps, jobs, reruns and dispatch hops; ships the GitHub Actions recipe and the shell snippets |
| `telemetry-analyze` | choosing metrics per use case, querying exported data, building dashboards and alerts; ships `references/queries/*.sql`, the dashboards as code, the storage ladder |
| `telemetry-review` | reviewing instrumentation against both rules; dropped if wave 1 shows the rule's Gate covers it |

### Bundle

`bundles/telemetry-essentials.toml`: rules `telemetry-quality`,
`telemetry-dashboards` (if shipped); skills `telemetry-instrument`,
`telemetry-correlate`, `telemetry-analyze`, `telemetry-review`. Reference
skills arrive through `grim.requires`, as in the other bundles.

### Relation to existing observability rows

The new set routes to the language sets for logging and streams and never
restates them ([frame]). Where a row conflicts with a wave-1 decision, the
older row is revised in the same program.

| Existing id | Fate | Why |
|---|---|---|
| OBS-12 | revise (provisional; lang-rust and exit-and-flush decide) | bans `opentelemetry*` crates in short-lived CLIs while ocx and grim ship them with a bounded single request; the new form bans an unbounded batch pipeline, not the crates, and routes to `TEL-RUN` |
| OBS-13 | revise wording, route | "explicit runtime consent" gets its definition from `TEL-USE`; the local `human_panic` default stays |
| OBS-17 | keep, add route | one root span stays; it becomes the child of an inherited parent per `TEL-CORR` |
| OBS-23 | revise | `run_id` stays the invocation id; it no longer implies a fresh trace when `TRACEPARENT` is present |
| OBS-20 | keep, route | Rust constants module stays; the vocabulary depth lives in `TEL-ATTR` |
| OBS-22 | revise | URL redaction stays for logs; span attributes move to the allow-list rule in `TEL-PRIV`, reconciling with CS-OBS-20 |
| OBS-03, 04, 06, 18, 19, 21 | keep | Rust mechanics the new set cites |
| CS-OBS-29 | supersede: "CS-OBS-29 is retired, not reused", replaced by a language-neutral `TEL-CORR` row | its premise (one tool reads no trace context, spec not Stable) is a dated fact; the replacement says an SDK wrapping a CLI forwards the ambient env unscrubbed and injects its current context when the child reads it, and applies equally to `ocx_sdkgen` (Rust) and `ocx-mirror-sdk` (Python). If env-carrier finds the spec not Stable, CS-OBS-29 stays and only its dated rationale is refreshed |
| CS-OBS-13, 17-24, 26, 27 | keep, route | the C# library form; `TEL-ATTR` and `TEL-SIG` cite them; CS-OBS-20 is the model for `TEL-PRIV`'s allow-list |
| PY-OBS-01..06, TS-OBS-01..04, GO-OBS-01..03, SW-CLI-15/16, SW-API-07 | keep, route | logging discipline; `TS-OBS-02`'s ban on logging libraries in CLIs stands, an OTel SDK is a separate `TEL-RUN` decision |
| GO-OBS gap note (`go-quality-reference/observability.md:51-52`) | replace with a pointer to `TEL-GO` in wave 2 | the set states its own OTel gap |
| TS-OBS-05..09, GO-OBS-05..22 | untouched | not telemetry; reported to the owner as mis-filed ([cat] smell 1) |
| MKT-MEAS-01 | keep; fix its three dangling `ux-cli` pointers to `telemetry-quality` `TEL-USE` | `ux-cli` has no consent row ([cat] headline) |
| BZL-CI-32/33, GRADLE-CI-05/06, NIX-INP-06 | keep; wave-2 build-tool depth routes to them | build-data upload rows already exist |
| CLI-08, CLI-09, SW-CLI-30, SW-CLI-31, UX-CLI-21, CS-PKG-03 | not revised here | `TEL-USE` defines CI detection for telemetry only; the four-way `CI` inconsistency goes to the owner ([cat] §3.1) |
