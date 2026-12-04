---
title: "Telemetry use cases: long-running service, library, desktop app and editor extension, AI agent, test run (consolidated), plus the use-case decision table"
topic: telemetry-use-cases
model: claude-opus-5-5
date: 2026-12-04
consolidates:
  - .agents/research/telemetry-use-cases/service-and-library.md
  - .agents/research/telemetry-use-cases/desktop-and-agent.md
  - .agents/research/telemetry-use-cases/scratch/service-and-library/ (tail/run-rr.log, tail/run-lb.log, lib/scope.out, lib/noop_cost.out, prom/, self/)
  - .agents/research/telemetry-use-cases/scratch/desktop-and-agent/ (agent.py, collector.yaml, run.sh, out/canary.txt, out/trees.txt)
  - .agents/research/telemetry-languages/lang-python-js.md (§11 VS Code extension, handed to TEL-DESK)
  - .agents/research/telemetry-build-tools/build-cmake-nix.md (finding 5, CTest JUnit timestamps)
  - .agents/research/telemetry-pipeline/collector-and-backends.md (rule 13, Collector self-alerts; overlap check only)
  - .agents/research/telemetry-audit/fleet-inventory.md
  - .agents/research/telemetry-audit/invocation-chains.md
  - .agents/research/telemetry-audit/catalog-inventory.md
---

# Telemetry use cases

ID families from the map ([topic map, "ID prefixes"](telemetry-topic-map.md)):
`TEL-SVC` long-running service, `TEL-LIB` library, `TEL-DESK` desktop app and
editor extension, `TEL-AGENT` AI agent or LLM application, `TEL-TEST` test run.
CLI, CI and batch nuances are owned by the landed consolidations and are
referenced, never restated: [correlation](telemetry-correlation.md)
(`TEL-CORR`, `TEL-CI`), [usage](telemetry-usage.md) (`TEL-USE`, `TEL-PRIV`),
[runtime](telemetry-runtime.md) (`TEL-RUN`, `TEL-CFG`),
[schema](telemetry-schema.md) (`TEL-ATTR`, `TEL-SIG`),
[analysis](telemetry-analysis.md) (`TEL-MET`, `TEL-QRY`, `TEL-DASH`),
[languages](telemetry-languages.md) (`TEL-RS`, `TEL-PY`, `TEL-TS`, `TEL-SH`, `TEL-PSH`).

Dive shorthands: [svc] = [service-and-library](telemetry-use-cases/service-and-library.md),
[desk] = [desktop-and-agent](telemetry-use-cases/desktop-and-agent.md),
[PJ] = [lang-python-js](telemetry-languages/lang-python-js.md),
[fleet] = [fleet-inventory](telemetry-audit/fleet-inventory.md).
Both dives end with a spot-check; its corrections override the body and are
applied below.

## Verdict

1. **A use case is chosen by process lifetime and by who consents, not by language.** The decision table below is the shipped routing: every use case gets one primary signal, one identity key, one sampling rule, one exit rule, one consent rule and one metric-set pointer. Ten rows; five of them (CLI, CI, build tool, batch, parts of test run) only route to landed IDs.
2. **A service is the one use case that keeps an in-process metric pipeline, cumulative temporality and a signal handler with time to spare.** It is identified by the `service.name`/`service.namespace`/`service.instance.id` triplet with `deployment.environment.name` beside it, never folded into the name ([svc] §1).
3. **Tail sampling is a topology decision, not a processor setting.** Measured: two tail-sampling Collectors behind round-robin gRPC kept 40 error traces and 0 were complete; behind the `loadbalancing` exporter keyed by trace id, 40 of 40 were complete (`scratch/service-and-library/tail/run-rr.log`, `run-lb.log`, re-read 2026-12-04). It therefore ships as MUST (`TEL-SVC-02`).
4. **A library is API-only and silent without a host SDK.** It never installs a provider, names its own scope triple, and instruments at operation granularity: the no-op API still cost +6 µs per call in Python 1.45.3, 37 times a bare call (`lib/noop_cost.out`).
5. **A host-embedded tool obeys the host's switch first, and hands the host's "off" to the CLI it spawns.** The fleet's VS Code extension violates both halves (`grimoire-rs/vscode/src/grim.ts:914`, 0 telemetry-API hits). The handoff uses the CLI's own off switch, not `DO_NOT_TRACK` (conflict 1).
6. **A desktop app or extension keeps no disk spool.** `TEL-RUN-13` (interactive usage telemetry drops offline) wins over the dive's bounded spool, whose numbers had no source (conflict 2, closes [analysis] C9).
7. **GenAI telemetry is Development and moved repositories in 2026.** Every name comes from one pinned `semantic-conventions-genai` tag; the opentelemetry.io `gen-ai` pages are "Moved" stubs. Content capture defaults to `NO_CONTENT` and fails toward it: measured 0 canary hits with `NO_CONTENT`, 3 distinct canaries with `SPAN_ONLY` (`scratch/desktop-and-agent/out/canary.txt`).
8. **An interactive agent session is a long-running process; a headless agent run is a CLI step.** So an interactive session takes an inbound `TRACEPARENT` as a link at most (`TEL-CORR-08`), and `-p`/SDK mode parents on it (`TEL-CORR-02`). This reconciles Claude Code's shipped behaviour with the landed ladder (conflict 4).
9. **A test attempt is one span with a constant name; a test case name never reaches a metric.** Retries are separate attempt spans keyed by suite, case and attempt; the JUnit exporter's zero-length spans and private `ocx.*` keys are the fleet's gap.
10. **Measurements.** Neither dive flagged a contaminated measurement. Ports 44600-44699 (service) and 44718 (agent) were private to the experiments; the agent trace held only its own two services. All counts stand.

## Conflicts resolved

| # | Conflict | Side A | Side B | Decision and reason |
|---|---|---|---|---|
| 1 | How an extension hands "telemetry off" to a spawned CLI | [desk] rule 2: set `DO_NOT_TRACK=1` in the child env | [PJ] V3: set the CLI's own opt-out and remove its opt-in variable; [usage] `TEL-USE-11`: a shipped wrapper never silently sets another tool's switch | **[PJ] V3 wins.** `DO_NOT_TRACK` is inherited by every grandchild (git, gh, MCP servers), so setting it silently switches off tools the user never addressed, which `TEL-USE-11` forbids. The CLI's own off variable reaches only the CLI. `DO_NOT_TRACK` is used only when the CLI documents no own switch, and the extension then documents it (`TEL-DESK-02`). |
| 2 | Offline spool for desktop usage telemetry ([analysis] C9) | [desk] rule 5, [analysis] metric-sets §6.7: bounded disk spool, drop oldest | [runtime] `TEL-RUN-13`: interactive usage telemetry drops offline, no spool | **`TEL-RUN-13` wins.** The spool caps were unsourced ([desk] Contested), `@vscode/extension-telemetry` documents no buffering, and a disk spool is one more device-stored artifact that `TEL-PRIV-05` must delete on opt-out. A desktop process may hold a bounded in-memory queue for its own lifetime (`TEL-DESK-05`). |
| 3 | `service.instance.id` for a service | [svc] §1: random UUID v4 or UUID v5 from a stable id (namespace `4d63009a-…`) | [schema] `TEL-ATTR-03`: random v4 per process, never derived from host or machine | **`TEL-ATTR-03` wins.** v5 from a pod or host name is a derivation `TEL-ATTR-03` bans, and the semconv page itself calls the pod name unsuitable at the Collector. Cost accepted: Prometheus `instance` churns per restart, so dashboards aggregate by `job` (`TEL-SVC-01`). |
| 4 | Inbound `TRACEPARENT` in an agent | Claude Code: interactive sessions ignore it, `-p`/SDK honour it ([desk] §2.3) | [corr] `TEL-CORR-02`: a valid carrier always beats derivation | **Compatible once mapped by lifetime.** An interactive session is long-running, so `TEL-CORR-08` (link at most) applies; a headless run is a CLI step under `TEL-CORR-02`. Spot-check correction applied: Claude Code also gates subprocess `TRACEPARENT` on `ANTHROPIC_BASE_URL` unless `CLAUDE_CODE_PROPAGATE_TRACEPARENT=1` (`TEL-AGENT-06`). |
| 5 | Interpolated span names | [desk]: `chat {gen_ai.request.model}`, `execute_tool {gen_ai.tool.name}`, `test case {case}` | [schema] `TEL-SIG-08` (MUST): constant literal span names | **Split.** GenAI names are fixed by a pinned semantic convention from attributes the spec requires to be low-cardinality, so they stand (`TEL-AGENT-02`); `TEL-SIG-08` needs that exception written in (owner question 1). Test-case names are unbounded and no convention names the span, so `TEL-SIG-08` wins: the span is named `test case` and the case goes in `test.case.name` (`TEL-TEST-01`). |
| 6 | Project metric names | [desk] §2.7: `app.session.count`, `test.case.count`; rule 23 "label them custom" | [schema] `TEL-ATTR-04`, [analysis] DSK and TST tables: `<ns>.app.sessions`, `<ns>.test.case.count` | **Prefixed names win** (landed). Rule 23 is dropped: the reverse-domain prefix is the "custom" label. |
| 7 | Test retry shape | [desk] §2.6: one sibling test-case span per attempt | [schema] `TEL-SIG-09`: a retry is a child attempt span | **Specialisation, not contradiction.** A test case has no work outside its attempts, so the attempt span is the case span, parented on the suite span, with the attempt number as an attribute: `TEL-SIG-09`'s constant name, own duration and attempt attribute all hold. |
| 8 | Collector self-alerts | [svc] rule 8 | [pipeline] collector-and-backends rule 13 | **Routed to telemetry-pipeline** (unconsolidated). `TEL-SVC-06` keeps only the service half: an end-to-end canary beside those alerts. |
| 9 | Prometheus delta | [svc] §6: one delta metric made Prometheus reject the whole OTLP batch (observed) | [analysis] `TEL-MET-03` (SHOULD): delta for batch and agent runs with a Collector `delta_to_cumulative` in front of Prometheus | **Compatible; not restated.** The observation is the measured failure behind `TEL-MET-03`'s converter clause, which is evidence to raise that clause to MUST (owner question 2). |
| 10 | Spec strength of GenAI defaults | [desk] Summary: the spec "forbids" a conversation-id fallback; capture parsing "must" | spot-check: both are SHOULD / SHOULD NOT | `TEL-AGENT-05` ships SHOULD. `TEL-AGENT-03` stays MUST as a **project** choice (fail toward off, the `TEL-USE-04` stance) backed by the measured canary, stated as stricter than the spec. |
| 11 | OBI kernel floor | [svc] §14: Linux 5.8+ | spot-check: 5.8+, or RHEL-family 4.18+ with eBPF backports | Corrected in `TEL-SVC-10`. |

## Use-case decision table

"Exit/flush" names the rule that bounds delivery at the end of the process.
"Consent" names what arms the telemetry. Metric-set pointers are row IDs in
[analysis, "Metric sets per use case"](telemetry-analysis.md).

| Use case | Primary signal | Identity | Sampling | Exit / flush rule | Consent rule | Metric set | Rule IDs that apply |
|---|---|---|---|---|---|---|---|
| CLI | one event log record per invocation without an SDK pipeline, one root span with one (`TEL-SIG-01`, `TEL-ATTR-07`) | `service.name` = program; `service.instance.id` random v4 per process (`TEL-ATTR-03`); parent per the five-step ladder (`TEL-CORR-02`) | none in-process; `parentbased_always_on` when spans exist; usage records sampled on the run id (`TEL-PRIV-13`) | one deadline, ≤ 500 ms interactive (`TEL-RUN-01`, `-02`, `-03`); one bounded request, no SDK pipeline (`TEL-RUN-05`); flush before every exit call (`TEL-RUN-06`) | usage: off until armed (`TEL-USE-01`, ladder `TEL-USE-03`); operator traces: armed by operator endpoint, never by `OTEL_*` alone for usage (`TEL-USE-07`) | CLI-1 to CLI-8, derived in the Collector (`TEL-SIG-02`) | TEL-RUN-01..06, -11, -13; TEL-CFG-01..09; TEL-CORR-01..05, -09, -12; TEL-ATTR-02, -03, -07, -08; TEL-SIG-01..03, -08; TEL-USE-*; TEL-PRIV-* |
| CI pipeline | spans, one trace per run attempt; steps are records or spans joined by derived ids (`TEL-CI-01`, `-02`) | `cicd.pipeline.run.id`, `<ns>.ci.run.attempt`, task name and task run id on every process (`TEL-CI-06`) | `parentbased_always_on`; downsample once at a Collector (`TEL-CI-08`) | ≤ 2000 ms non-interactive (`TEL-RUN-02`); SIGTERM handler (`TEL-RUN-07`); JSONL mirror first (`TEL-RUN-13`) | operator-configured; usage tools in CI tag, never arm (`TEL-USE-10`), no installation id (`TEL-PRIV-14`, `TEL-CORR-11`) | CI-1 to CI-9; rates per (run, attempt) (`TEL-MET-07`, `-08`) | TEL-CI-01..11; TEL-CORR-06, -10; TEL-RUN-02, -07, -09, -13, -16; TEL-SIG-03; TEL-QRY-06; TEL-DASH-09 |
| Build tool | post-hoc spans from the tool's event stream (BEP, Maven extension, CMake instrumentation, `.ninja_log`) parented to the CI job ([build-tools dives](telemetry-build-tools/build-bazel-cargo.md)) | the CI job trace (`TEL-CI-02`); the tool's own invocation id as an attribute, never as the trace id | none; the converter keeps every span | converter is a bulk export: sized queue and expected count (`TEL-RUN-09`, `-10`) | operator-configured; third-party phone-home (build scans) off in own pipelines (`TEL-USE-11`) | BLD-1 to BLD-7 | TEL-CI-02; TEL-RUN-09, -10; TEL-SIG-09; BZL-CI-32/33; wave-2 `TEL-BZL`/`TEL-MVN`/`TEL-GRADLE`/`TEL-CMK`/`TEL-NIX` (pending consolidation) |
| Batch job | in-process metrics (the `TEL-SIG-02` exception) plus a run span or record | `service.instance.id` per run; run or schedule id as a record attribute, never a metric dimension (`TEL-SIG-03`) | `parentbased_always_on` | ≤ 2000 ms exit budget (`TEL-RUN-02`); SIGTERM handler (`TEL-RUN-07`); export metrics in the exit flush (`TEL-RUN-08`); retry transient codes only (`TEL-RUN-16`) | operator-configured | BAT-1 to BAT-6; last-success timestamp (`TEL-MET-06`); delta with a converter (`TEL-MET-03`) | TEL-RUN-07, -08, -13, -16; TEL-MET-03, -06; TEL-DASH-09, -10 |
| Long-running service | spans per request plus in-process cumulative RED metrics (`TEL-SIG-02` exception) | triplet `service.name`/`.namespace`/`.instance.id` plus `deployment.environment.name` (`TEL-SVC-01`); request context from request headers, startup `TRACEPARENT` a link only (`TEL-CORR-08`) | `parentbased_traceidratio` at the root (`TEL-SVC-04`); keep-all-errors only via a two-tier tail sampler (`TEL-SVC-02`, `-03`) | SIGTERM: drain, then providers with an explicit deadline inside the grace period (`TEL-SVC-05`) | operational telemetry needs no usage consent; customer identifiers in attributes stay personal data (`TEL-PRIV-07`, `-09` apply to them) | SVC-1 to SVC-8 | TEL-SVC-01..10; TEL-CORR-08; TEL-SIG-03 (instance-id exception), -04; TEL-MET-02, -03; TEL-QRY-09; TEL-DASH-08, -11, -14 |
| Library | whatever the host configures; spans and metrics through the API only | scope triple: library name, its own version, `schema_url` (`TEL-LIB-02`); no `service.name`, no Resource (`TEL-ATTR-02`) | the host's | none: the host owns shutdown; the library holds nothing to flush | none of its own: emits nothing without a host SDK (`TEL-LIB-01`) | LIB-1 to LIB-3 (host's temporality) | TEL-LIB-01..06; TEL-ATTR-02, -09; TEL-SIG-08 |
| Desktop app | usage events from the main process or core (`TEL-DESK-04`); local-only trace per user action if any | installation id optional (`TEL-PRIV-02`), session id per launch, invocation id per spawned CLI, all separate (`TEL-DESK-06`) | none in-process; usage sampled on run or session id (`TEL-PRIV-13`) | bounded in-memory queue, flushed at quit within the interactive budget, no disk spool (`TEL-DESK-05`, `TEL-RUN-02`, `-13`) | off until armed (`TEL-USE-01`); crash reporting separate (`TEL-PRIV-12`); update check disclosed (`TEL-USE-13`) | DSK-1 to DSK-5 | TEL-DESK-03..06; TEL-USE-01, -03, -08, -09, -13; TEL-PRIV-02..05, -07, -12 |
| Editor extension | the host's telemetry logger (`createTelemetryLogger`) for its own events; spawned CLIs keep their own records | as desktop app; the host's machine id is the host's, never re-exported | as desktop app | the host disposes and flushes the logger; per-command child processes | host switch first, own setting only narrows (`TEL-DESK-01`); host "off" handed to the spawned CLI (`TEL-DESK-02`) | DSK-1, DSK-4, DSK-5 | TEL-DESK-01, -02, -03, -06; TEL-USE-01, -11; TEL-CORR-03, -11 |
| AI agent | GenAI spans `invoke_agent` / `chat` / `execute_tool` plus GenAI counters and histograms (`TEL-AGENT-02`, `TEL-MET-09`) | `gen_ai.conversation.id` only from the application (`TEL-AGENT-05`); one trace per turn or task; tools get `TRACEPARENT` per child (`TEL-CORR-03`) | `parentbased_always_on` per turn; sampling attributes set at span creation (`TEL-AGENT-02`) | task-scoped run: CLI rules (`TEL-RUN-01`, `-06`); interactive session or agent server: service shutdown (`TEL-SVC-05`) | content capture off by default and never in usage telemetry (`TEL-AGENT-03`, `-04`); a tool records an agent caller as a tag only (`TEL-USE-10`) | AGT-1 to AGT-9 | TEL-AGENT-01..07; TEL-MET-09; TEL-CORR-03, -06, -08; TEL-USE-10; TEL-SIG-03, -04 |
| Test run | one span per test attempt under a suite span under the CI job (`TEL-TEST-01`) | `(test.suite.name, test.case.name, attempt, cicd.pipeline.run.id)`; trace = the CI attempt trace (`TEL-CI-02`) | none: keep every attempt; downsample only at a Collector (`TEL-CI-08`) | in-memory exporters in unit tests (`TEL-RUN-04`); bulk push with sized queue and expected count from the report (`TEL-RUN-09`, `-10`) | operator-configured | TST-1 to TST-4, derived from spans (`TEL-SIG-02`) | TEL-TEST-01..03; TEL-SIG-02, -08, -09; TEL-RUN-04, -09, -10; TEL-CI-02 |

## The ruleset

Every static check lives in the [verification script](#verification-script)
below as a named function (`v_svc_01` and so on); the tables name the check,
and no table cell holds a shell pipe. A check passes when it prints nothing.
Gate on output, never on the exit code: `xargs` exits 123 whenever a batch
matched nothing. Exit 2 means a required scope variable is unset.
`Test-only` marks a rule checked only by the named test, `Reviewer` a reading
check, and `lead` a list a human classifies. `v_selftest` seeds one violation
per check, so a zero on the fleet is not vacuous.

### Long-running service (`TEL-SVC`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-SVC-01 | Give a service `service.name` (identical across replicas and environments, `TEL-ATTR-02`), `service.namespace`, `service.version` and `deployment.environment.name`; generate `service.instance.id` per `TEL-ATTR-03` (random v4 per process). Never write the deprecated `deployment.environment`, never put the environment into `service.name`, never share one instance id across replicas. | The triplet must be globally unique ([service](https://opentelemetry.io/docs/specs/semconv/resource/service/)); `deployment.environment.name` "does not affect the uniqueness constraints" ([deployment-environment](https://github.com/open-telemetry/semantic-conventions/blob/v1.45.0/docs/resource/deployment-environment.md)), is Stable since semconv v1.41.0 ([CHANGELOG](https://github.com/open-telemetry/semantic-conventions/blob/v1.45.0/CHANGELOG.md)), and its old key is Deprecated ([registry](https://github.com/open-telemetry/semantic-conventions/blob/v1.45.0/docs/registry/attributes/deployment.md)), as of 2026-12. A `checkout-prod` name splits one service into N in every query. | `v_svc_01`: the deprecated key (minus `github.event.deployment.*`), and an environment suffix (`-prod`, `-production`, `-staging`, `-stage`, `-dev`) on `OTEL_SERVICE_NAME`, `service.name` or `service_name` in `=`, `:` and quoted forms. It misses the two-line Kubernetes `name:`/`value:` form. Runtime: two replicas report different `service.instance.id`. | MUST |
| TEL-SVC-02 | Run `tail_sampling` only in a dedicated Collector tier fed by the `loadbalancing` exporter with `routing_key: traceID`. Never run it in a per-node agent or DaemonSet tier, and never behind an L4, DNS or round-robin balancer. | The processor needs every span of a trace on one instance ("MUST", [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/processor/tailsamplingprocessor/README.md)). Measured on contrib 0.166.0: round-robin kept 40 error traces with 0 complete; `loadbalancing` kept 40 of 40 complete ([svc] §2, `tail/run-rr.log`, `tail/run-lb.log`). | `v_svc_02`: when a file defines `tail_sampling`, some file must define a `loadbalancing` exporter; any non-trace `routing_key` is printed as a lead (correct only on a non-trace exporter). An absent `routing_key` passes, because `traceID` is the default for traces. A reviewer confirms the routing tier feeds the tail tier; the scratch `tail/` configs are the positive fixture. Runtime: `otelcol_processor_tail_sampling_sampling_trace_dropped_too_early` stays 0. | MUST |
| TEL-SVC-03 | Size tail sampling explicitly: `decision_wait` above the longest expected trace, `num_traces` at least traces/s × `decision_wait` × 1.5, both decision caches larger than `num_traces`, and `block_on_overflow` chosen on purpose. | Defaults are 30 s, 50,000, caches 0 (inactive) and oldest-evicted, as of 2026-12; a late span then gets a fresh decision and splits the trace ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/processor/tailsamplingprocessor/README.md), spot-check confirmed). | `v_svc_03`: only files that define the processor, keys matched as YAML keys. The sizing relations (caches above `num_traces`, `num_traces` ≥ rate × wait × 1.5) are a reviewer check. | SHOULD |
| TEL-SVC-04 | Head-sample a service with `parentbased_traceidratio`: the root decides, every child follows. Never configure plain `traceidratio` or an unwrapped ratio sampler, and never add a second independent ratio decision at another hop. The legacy-versus-composite mixing ban is `TEL-CI-08`. | Plain `traceidratio` ignores the parent's decision and cuts traces at each hop. `TraceIdRatioBased` is Deprecated in favour of the composable `ProbabilitySampler`, and SDKs may not remove or change it before 2027-01-01. The spec recommends it only for roots under `ParentBased` and warns that results differ across SDKs, as of 2026-12 ([trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/)). | `v_svc_04`: the env form (`=`, `:`, quoted), the Kubernetes `name:`/`value:` pair, and any-case ratio-sampler constructors (Go `TraceIDRatioBased`, Java `traceIdRatioBased`, JS `TraceIdRatioBasedSampler`) not wrapped by `ParentBased` on the same line. A multi-line wrap is a lead for a reviewer. | MUST |
| TEL-SVC-05 | On SIGTERM: stop accepting work, drain in-flight work with a deadline of at most half the grace period, then shut down meter, tracer and logger providers with an explicit deadline that ends before the grace period does. Never shut down with an unbounded context, and never rely on `atexit`, `Drop` or `defer` alone. | Kubernetes defaults to 30 s between SIGTERM and SIGKILL, and `OTEL_BSP_EXPORT_TIMEOUT` defaults to 30,000 ms, so an unbounded final export is killed with the last batch in it ([pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/), [SDK env](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/), as of 2026-12). Argued from defaults, not measured. | Primary, every language: runtime test. Send SIGTERM under load to a service exporting to a stub collector; the last drained request's span arrives and the process exits before the grace period. Static, Go only: `v_svc_05` (`context.Background()` or `context.TODO()` passed straight to `Shutdown`; a stored unbounded context is missed). | SHOULD |
| TEL-SVC-06 | Prove a service's delivery with two independent checks: the Collector's own `otelcol_*` alerts (rule owned by telemetry-pipeline) and an end-to-end canary, a synthetic span or metric with a known count queried at the backend. Never use `otel.sdk.*` self-metrics as the only health signal. | `otel.sdk.*` are Development and absent from most SDKs, and the Collector docs say a successful export does not prove the data is stored or queryable, as of 2026-12 ([sdk-metrics](https://opentelemetry.io/docs/specs/semconv/otel/sdk-metrics/), [internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)). `TEL-RUN-09` covers only bulk exports. | `v_svc_06`: where tracked YAML defines Prometheus `- alert:` rules, at least one uses `absent(` or `absent_over_time(`. Silent when the repo has no alert rules. | SHOULD |
| TEL-SVC-07 | A service started by a CI step or a parent tool removes `cicd.*`, run, attempt and task keys from the inherited `OTEL_RESOURCE_ATTRIBUTES` before building its Resource, and records them on a startup span instead. This extends `TEL-CORR-08` (inherited `TRACEPARENT` is a link at most) to resource attributes. | Otherwise every request for the service's lifetime is labelled with a stale run, and the run id rides into metric resources, which `TEL-SIG-03` forbids. A consequence of `TEL-CORR-08`, not a fetched rule ([svc] §15). | Runtime test: start the service with `OTEL_RESOURCE_ATTRIBUTES=cicd.pipeline.run.id=1` and a valid `TRACEPARENT`; the first request span has no `cicd.` resource key and a trace id different from the inherited one. Lead: `v_svc_07_lead` (`SVC_SRC` set) lists service files that read `OTEL_RESOURCE_ATTRIBUTES` with no `cicd.` filter. | SHOULD |
| TEL-SVC-08 | When a service pushes OTLP metrics into Prometheus: enable `--web.enable-otlp-receiver`, give the per-signal endpoint the full path `/api/v1/otlp/v1/metrics` over `http/protobuf` (`TEL-CFG-01`, `-02`), pick one `otlp.translation_strategy` per estate and write every dashboard against it, and select a service by `job="<namespace>/<name>"`. Temporality follows `TEL-MET-03`; label promotion follows `TEL-QRY-09`. | The receiver is off by default; the default strategy turns `http.server.request.duration` into `http_server_request_duration_seconds_*`; `service.namespace` and `service.name` fold into `job` (observed on Prometheus 3.16.0, [svc] §6; [guide](https://prometheus.io/docs/guides/opentelemetry/), as of 2026-12). A dashboard mixing dotted and underscore names shows half its panels empty. | `v_svc_08`: YAML that runs a `prom/prometheus` image and mentions OTLP but lacks `enable-otlp-receiver`; dashboard JSON (`*dashboard*.json`, `*grafana*.json`, any depth) mixing dotted and underscore names. | SHOULD |
| TEL-SVC-09 | Take RED from the Stable duration histograms (`http.server.request.duration`, `http.client.request.duration`, `db.client.operation.duration`, `rpc.server.call.duration`, `rpc.client.call.duration`, unit `s`). Never emit the pre-stable `http.server.duration` or `http.client.duration` (milliseconds). Label Development metrics (`http.server.active_requests`, `db.client.connection.*`) as such in the panel description beside the pinned semconv version. | Old names carry a different unit, so a coalesced query is off by 1000×. As of 2026-12 the five durations are Stable and the pool and in-flight metrics Development ([HTTP](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/), [DB](https://opentelemetry.io/docs/specs/semconv/database/database-metrics/), [RPC](https://opentelemetry.io/docs/specs/semconv/rpc/rpc-metrics/)). Raw paths are already banned as dimensions by `TEL-SIG-03`. | `v_svc_09`: dotted and underscore forms, including `_milliseconds`, `_bucket`, `_sum` and `_count`. Dated notes are exempt by path (`.agents/research/`, `*CHANGELOG*`, `*MIGRATION*`). | SHOULD |
| TEL-SVC-10 | Use zero-code instrumentation (a language agent, OBI) only when the code cannot be edited or only RED metrics and a service map are needed; any need for custom spans, business attributes, run or correlation ids, a short-lived process, or a non-Linux host means manual instrumentation. Record the choice and, for OBI, the host requirement. | OBI "cannot produce custom spans, application-specific attributes or business events" and needs Linux 5.8+ (or RHEL-family 4.18+ with eBPF backports), BTF, and root or capabilities; v1.0.0 as of 2026-12 ([OBI](https://opentelemetry.io/docs/zero-code/obi/), spot-check correction). Argued for the decision row. | Reviewer check: the service's README or ADR names zero-code or manual with a reason. Lead: `v_svc_10` lists Markdown files naming OBI (word-bounded, case-sensitive) that state none of `Linux 5.8`, `BTF`, `CAP_`. | CONSIDER |

### Library (`TEL-LIB`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-LIB-01 | A library depends on the OpenTelemetry API package only; the SDK and exporters appear only in dev or test scopes. It never calls a global-provider setter. (`TEL-ATTR-02` already bars it from setting `service.name` or building a Resource.) | A library that installs a provider replaces or fights the application's SDK, and provider shutdown is once-only ([library guide](https://opentelemetry.io/docs/concepts/instrumentation/libraries/), [trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/)). | `v_lib_01` (`LIB_SRC` required, exit 2 when unset; never run on a whole tree, where an application may set its provider): SDK or exporter packages (including `opentelemetry-otlp`, `@opentelemetry/exporter-*`, Go `otel/sdk`, in `go.mod` too) outside a TOML section named dev, test or dependency-groups, with hits in JSON, XML or Gradle manifests printed as leads; and any global-provider setter, `provider.register()`, `new NodeSDK` or `sdk.start()` in non-test library code. | MUST |
| TEL-LIB-02 | Obtain tracers and meters with the scope triple: the library's own package or reverse-domain name (never the application's), the library's own release version, and the `schema_url` of the semconv version it emits. | Without it a consumer cannot tell which library or which name set produced a span. Measured: the triple arrives on the exported span (`scope: com.example.lib 2.3.0 https://opentelemetry.io/schemas/1.40.0`, `lib/scope.out`, Python SDK 1.45.3). | `v_lib_02` (`LIB_SRC`): single-argument `get_tracer`/`getMeter` calls, a `schema_url` keyword with no version, Go `otel.Tracer("x")`, Rust `global::tracer(`. | SHOULD |
| TEL-LIB-03 | Instrument at operation granularity (an I/O call, a request, a document parse), never per element of a hot loop; compute expensive attribute values only when the span is recording, and pass sampling-relevant attributes at span creation. | The no-op API added +6,011 ns per call in Python 1.45.3 (37× a bare call), and the SDK with `ALWAYS_OFF` 10,776 ns (`lib/noop_cost.out`; one machine, one language: it supports the granularity rule, not a universal figure). | Reviewer check. Lead: `v_lib_03_lead` (`LIB_SRC`) lists span starts within three lines of a `for` or `while`. Optional: a CI microbenchmark with a no-op provider under a documented per-call budget. | SHOULD |
| TEL-LIB-04 | When an instrumentation library migrates semantic-convention names, honour `OTEL_SEMCONV_STABILITY_OPT_IN` (`<domain>` and `<domain>/dup`); keep the old names as default in the current major, keep the dual-emit release for at least six months, and remove the variable only in a major. Queries during the window read the new name with the old as fallback, never the sum. Project-owned renames follow `TEL-ATTR-09`. | The migration guide prescribes this (non-normative), as of 2026-12 ([HTTP migration](https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/), spot-check confirmed); in the dup window both name sets carry the same traffic, so a sum double-counts. The variable covers experimental-to-stable moves only. | Test-only: one case per value (unset, `x`, `x/dup`) asserting the emitted name set. Reviewer: the CHANGELOG names the removal major. Lead: `v_lib_04_lead` (`LIB_SRC`) lists library CHANGELOGs (any depth) that never mention the variable. | SHOULD |
| TEL-LIB-05 | Document in the library README: scope name and version policy, semconv version (`schema_url`), every emitted attribute and metric with its stability, the opt-in behaviour, options that silence verbose spans, how to pass context in, and that nothing is emitted or read (beyond the opt-in variable) without a host SDK. | The guide lists these as the library's duty ([library guide](https://opentelemetry.io/docs/concepts/instrumentation/libraries/)); without them a host cannot budget cardinality or migrate dashboards. | `v_lib_05` (`LIB_SRC`): each library dir with no README (any depth), or whose README names neither `schema_url` nor the instrumentation scope. The rest of the list is a reviewer check. | SHOULD |
| TEL-LIB-06 | Test instrumentation with the SDK's in-memory exporter, asserting span names, attribute names and the scope triple; add one test with no SDK installed asserting no exception and no output. | The second test is the only proof of "silent without a host" ([library guide](https://opentelemetry.io/docs/concepts/instrumentation/libraries/)); `TEL-RUN-04` already bars network exporters in tests. | `v_lib_06` (`LIB_SRC`): each library dir whose test files use no in-memory exporter. The no-SDK test is a reviewer check. | SHOULD |

### Desktop app and editor extension (`TEL-DESK`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-DESK-01 | A VS Code extension gates every telemetry send, its own or a spawned child's (`TEL-DESK-02`), on `vscode.env.isTelemetryEnabled` or routes it through a `TelemetryLogger` from `env.createTelemetryLogger`, and re-gates on `onDidChangeTelemetryEnabled`. It never reads `telemetry.telemetryLevel` alone; its own setting can only narrow and is tagged `telemetry` and `usesOnlineServices`. Prefer the logger for its own events; that preference is a SHOULD inside this MUST, because the guide does not require it. Where a host exposes no switch to plugins (JetBrains), `TEL-USE-01` alone governs. | The guide: if `isTelemetryEnabled` is false "telemetry must not be sent", a custom setting "is not an exemption", and the level setting "can sometimes be incorrect" ([guide](https://code.visualstudio.com/api/extension-guides/telemetry)). The guide's gating requirement does not mention the logger; the typings say a logger "guarantees that user settings to disable or tweak telemetry are respected" ([vscode.d.ts](https://raw.githubusercontent.com/microsoft/vscode/main/src/vscode-dts/vscode.d.ts), re-fetched 2026-12-04), so a logger send counts as gated. JetBrains: IDE settings "do not control" plugin collection ([JetBrains](https://www.jetbrains.com/help/idea/usage-statistics.html)). | `v_desk_01`: non-test TS/JS files that send telemetry or spawn a process but reference neither `isTelemetryEnabled` nor `createTelemetryLogger`; any `telemetry.telemetryLevel` or `get…("telemetryLevel")` read. Run in an extension or desktop repo only. | MUST |
| TEL-DESK-02 | An extension or desktop app that spawns its CLI passes the host decision at spawn time, in the per-child env copy (`TEL-CORR-03`): when the host is off, set the CLI's own documented off variable and remove its opt-in variable; when the host is on, add nothing (host on is permission, not consent, `TEL-USE-01`). Use `DO_NOT_TRACK` only if the CLI documents no own switch, and document that. Spawn per command, or restart long-lived children when the setting changes. Never forward `TRACEPARENT` unless both host and CLI allow telemetry. | Fleet failure: a developer's `GRIM_TELEMETRY=1` reaches every extension-driven `grim` while the editor says off ([PJ] §11). `DO_NOT_TRACK` would also silence every grandchild tool, which `TEL-USE-11` forbids (conflict 1). The guide does not mention spawned processes, so the child half is argued from the guide plus `TEL-USE-11`. | `v_desk_02`: per file, every non-test spawner references `isTelemetryEnabled` (a logger cannot reach a child env). Real proof: a unit test with a faked `isTelemetryEnabled=false` asserts the child env has the off value and no opt-in variable. | SHOULD |
| TEL-DESK-03 | Ship only write-only ingest identifiers (a Sentry DSN, an App Insights connection string, an OTLP endpoint behind a gateway) in a desktop or extension binary; never a key that can read, query or administer. Make the endpoint configurable so a leaked identifier is rotated without a release. | A DSN "only submits events" and is safe to publish ([Sentry](https://docs.sentry.io/concepts/key-terms/dsn-explainer/)); `@vscode/extension-telemetry` says its connection string "can be hardcoded" ([README](https://github.com/microsoft/vscode-extension-telemetry)). A read key in a client is a published credential. | `v_desk_03`: a key or token name assigned a quoted literal of 16 or more characters in client source (not tests, not minified). Each hit is checked against a committed write-only allow-list. | MUST |
| TEL-DESK-04 | In Electron or Tauri, export telemetry from the main process or the Rust core only. The renderer sends events over IPC as a closed enum with bounded fields; the main process owns consent state, queue and endpoint. | Electron's renderer has no Node.js and Tauri says "assume the webview is insecure" ([Electron](https://www.electronjs.org/docs/latest/tutorial/process-model), [Tauri](https://v2.tauri.app/security/lifecycle/)); a renderer that exports can widen the allow-list (`TEL-PRIV-07`). The split itself is inference, not stated by either page. | `v_desk_04` (`RENDERER_SRC` required, exit 2 when unset) prints any telemetry SDK import in renderer code. | CONSIDER |
| TEL-DESK-05 | Desktop and extension usage telemetry keeps no disk spool: offline records are dropped (`TEL-RUN-13`). A long-lived process may hold a bounded in-memory queue (count and bytes, oldest dropped) for its own lifetime and flushes it at quit within the interactive budget (`TEL-RUN-02`). | Conflict 2: the dive's spool caps had no source, and a spool is device storage that opt-out must delete (`TEL-PRIV-05`). | Runtime: `APP_STATE_DIR=<dir> bash telemetry-use-cases-lint.sh v_desk_05 <offline armed run, then quit>` lists telemetry, spool, queue or outbox files written during the run. Unarmed run: no telemetry directory exists (`TEL-USE-01` harness). | SHOULD |
| TEL-DESK-06 | Keep three separate random identifiers: the optional installation id (`TEL-PRIV-02`), a session id per launch, and the per-process invocation id (`TEL-ATTR-03`). Never derive one from another; the session id never reaches a metric (`TEL-SIG-03`). | Derivation links a reset installation to its old sessions and defeats `TEL-PRIV-05`. Claude Code layers the same three (`user.id`, `session.id`, `prompt.id`) ([monitoring](https://code.claude.com/docs/en/monitoring-usage)). | `v_desk_06`: a session id hashed from an installation id or the reverse, any file, any case, under `LC_ALL=C`. Lead: `v_desk_06_lead` lists session-id assignments with no CSPRNG call on the line. | SHOULD |

### AI agent and LLM application (`TEL-AGENT`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-AGENT-01 | Take every GenAI name from one pinned `open-telemetry/semantic-conventions-genai` tag (v0.1.0 as of 2026-12; all Development) and cite that tag, never the opentelemetry.io `gen-ai` pages, which are "Moved" stubs. Never write a replaced name; write its replacement: `gen_ai.system` → `gen_ai.provider.name`, `gen_ai.usage.cache_creation.input_tokens` → `gen_ai.usage.cache_write.input_tokens`, `gen_ai.workflow.name` → `gen_ai.agent.name`, `rpc.response.status_code` → `rpc.status_code`. Metric-name bans are `TEL-MET-09`. | GenAI v0.1.0 lists 20 breaking changes, among them the cache and workflow renames and `rpc.status_code` on MCP spans and metrics ([CHANGELOG](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/CHANGELOG.md)). `gen_ai.system` was renamed in semconv v1.37.0 ([v1.37.0 CHANGELOG](https://github.com/open-telemetry/semantic-conventions/blob/v1.37.0/CHANGELOG.md)). The semconv v1.45.0 registry marks `gen_ai.system` and `rpc.response.status_code` Deprecated, the latter for every RPC system, not only MCP ([gen-ai](https://github.com/open-telemetry/semantic-conventions/blob/v1.45.0/docs/registry/attributes/gen-ai.md), [rpc](https://github.com/open-telemetry/semantic-conventions/blob/v1.45.0/docs/registry/attributes/rpc.md)). `OTEL_SEMCONV_STABILITY_OPT_IN=gen_ai_latest_experimental` is not banned: semconv v1.37.0 to v1.40.0 documented it, the GenAI repo docs do not mention it, and no source says it was removed. A 2025-trained agent writes all of these ([stub](https://opentelemetry.io/docs/specs/semconv/gen-ai/)). | `v_agent_01`; dated notes are exempt by path (`.agents/research/`, `*CHANGELOG*`, `*MIGRATION*`). | MUST |
| TEL-AGENT-02 | Name agent spans by the convention: `invoke_agent {gen_ai.agent.name}` (INTERNAL in-process, CLIENT for a remote agent), `chat {gen_ai.request.model}` (CLIENT), `execute_tool {gen_ai.tool.name}` (INTERNAL). When no meaningful agent name exists, name the span `invoke_agent` and omit `gen_ai.agent.name`. Pass `gen_ai.operation.name`, `gen_ai.provider.name`, `gen_ai.request.model`, `gen_ai.agent.name` and `server.*` in the span-creation call. Keep `gen_ai.agent.name` low-cardinality. These convention-defined names are the exception to `TEL-SIG-08` (conflict 5); do not ship this rule before that exception lands (owner question 1). | Samplers see only creation-time attributes; the spec requires the agent name to be low-cardinality. The name pattern is a SHOULD that applies "if `gen_ai.agent.name` is readily available", else the name "SHOULD be `{gen_ai.operation.name}`" ([agent spans](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md), [execute-tool](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/execute-tool.md)). Measured shape: one trace, five spans, two services ([desk] §2.8). | `v_agent_02`: files that start a convention-named span (plain string, f-string or template literal) but never set `gen_ai.operation.name`. | SHOULD |
| TEL-AGENT-03 | Default content capture to off. Read it only from `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` (`NO_CONTENT`, `SPAN_ONLY`, `EVENT_ONLY`, `SPAN_AND_EVENT`, case-insensitive); unset, empty or unrecognised means `NO_CONTENT`. Set the ten content attributes (input and output messages, system instructions, tool definitions, tool-call arguments and result, retrieval and memory query text and records, prompt variables) only under that gate. Never copy Gemini CLI's prompt-logging default. | Measured: `NO_CONTENT` 0 canary hits; `SPAN_ONLY` leaked `alice@example.com`, `launch code 1234` and `secret-project` through four content attributes (`out/canary.txt`). The spec says SHOULD for the default and parsing; MUST here is a project choice (fail toward off, as `TEL-USE-04`). Gemini CLI `logPrompts` defaults to true, as of 2026-12 ([Gemini](https://geminicli.com/docs/cli/telemetry/)). | Unit table: unset, `""`, `true`, `garbage` each export zero content attributes. `v_agent_03`: files that set a content key but never read the capture switch (a shared gate helper must be named `capture_content` to pass). | MUST |
| TEL-AGENT-04 | Never put GenAI content into usage telemetry or into a pipeline that exports to a shared or third-party backend. If content is captured, route it through its own pipeline with its own retention, and delete the content keys from the shared pipeline at the first Collector hop (`TEL-PRIV-08`). | The spec warns content is "likely to contain sensitive information including user/PII data"; tool arguments are paths and URLs with tokens; `TEL-PRIV-07` and `-09` already forbid free text in usage telemetry ([client-inference](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md)). | Test-only: the `TEL-PRIV-11` canary harness passes with capture on. Reviewer: with capture on, the Collector config holds two pipelines and the shared one deletes the content keys. Lead: `v_agent_04_lead` lists Collector configs that name no content key. | SHOULD |
| TEL-AGENT-05 | Set `gen_ai.conversation.id` only from an id the application stores; never fall back to a fresh UUID, a trace id or a content hash. Make one trace per user turn or task, and join turns by the conversation id plus span links passed at span creation. | The registry says "SHOULD NOT" use those fallbacks ([registry](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/registry/attributes/gen-ai.md), spot-check); a session-long trace grows without bound; "Links added after Span creation may not be considered by Samplers" ([trace API](https://opentelemetry.io/docs/specs/otel/trace/api/#link)). | `v_agent_05`: `gen_ai.conversation.id` set from a UUID, trace id or hash (any case); with `AGENT_TURN_SRC` set, any `add_link`/`addLink` in turn code (links go in `links=`). An id copied into a local variable first is missed. | SHOULD |
| TEL-AGENT-06 | Map an agent to the landed carrier rules by lifetime: an interactive session treats an inbound `TRACEPARENT` as `TEL-CORR-08` (link at most, unless an explicit switch); a headless one-shot run (`-p`, SDK) is a CLI step under `TEL-CORR-02`. Every tool child gets `TRACEPARENT` per `TEL-CORR-03` and never exporter headers (`TEL-CORR-06`). | Shipped behaviour: Claude Code ignores inbound `TRACEPARENT` in interactive sessions "to avoid accidentally inheriting ambient values from CI or container environments", honours it in `-p`/SDK sessions, gives Bash children the tool span's `TRACEPARENT` (gated by `ANTHROPIC_BASE_URL` unless `CLAUDE_CODE_PROPAGATE_TRACEPARENT=1`), and "doesn't pass `OTEL_*` environment variables to the subprocesses it spawns", as of 2026-12 ([monitoring](https://code.claude.com/docs/en/monitoring-usage), full page re-read 2026-12-04). | Test-only: interactive mode with a valid `TRACEPARENT` produces a root with one link to it; headless mode produces a child of it. `TEL-CORR-12` stub child sees `TRACEPARENT` and no `CANARY`. | SHOULD |
| TEL-AGENT-07 | MCP instrumentation injects `traceparent` and `tracestate` unprefixed into `params._meta`, plus `baggage` when the application uses W3C Baggage; MCP server instrumentation parents its span on that context and links the ambient one. `tools/call` spans also set `gen_ai.operation.name=execute_tool`. A stdio MCP server is long-running: its startup `TRACEPARENT` follows `TEL-CORR-08`. | The GenAI MCP convention says instrumentations SHOULD inject into `params._meta`, propagate `baggage` there "if the application also uses W3C Baggage", and that server instrumentation SHOULD parent on it and link the ambient context; it departs from MCP's DNS-prefix convention for `_meta` keys, as of 2026-12 ([mcp.md](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/mcp.md), re-fetched 2026-12-04). Without it MCP tool time is an unexplained gap in the agent trace. | Test-only: a handshake test captures the JSON-RPC request and asserts `params._meta.traceparent`; the server's span has that parent and one link. Lead: `v_agent_07_lead` lists `_meta` handling sites. | SHOULD |

### Test run (`TEL-TEST`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-TEST-01 | Emit one span per test attempt, named `test case`, under a `test suite` span under the CI job span (`TEL-CI-02`). Carry `test.case.name`, `test.suite.name`, `test.case.result.status` and a 1-based integer `<ns>.test.attempt`; key the case by `(test.suite.name, test.case.name)` with the pipeline run id. A retry is a new attempt span, never an overwrite of attempt 1. | Overwriting hides flakes; per-file traces cannot join the job. `test.*` keys are Development and the registry defines no attempt attribute, as of 2026-12 ([test registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/test/)), hence the prefixed key (`TEL-ATTR-04`). Span name constant per `TEL-SIG-08` (conflict 5); attempt shape per `TEL-SIG-09` (conflict 7). | Fixture with one flaky case: the export holds two `test case` spans with equal `test.suite.name`/`test.case.name`, `<ns>.test.attempt` 1 and 2, and one `cicd.pipeline.run.id`. `v_test_01` prints private `<x>.suite` keys in attribute strings (`=`, `:` and quoted forms). | SHOULD |
| TEL-TEST-02 | Never record `test.case.name` (or any per-case id) on a metric, View or connector dimension. Test metrics are derived in the Collector from attempt spans (`TEL-SIG-02`) with only suite, status and the retry flag as dimensions (analysis TST-1, TST-2). | Case names are unbounded (thousands per repo, more when parameterised); `TEL-SIG-03` bans free values as dimensions and this is its most common form. | `v_test_02`: code lines that pass `test.case.name` to a metric call or dimension list, and YAML `dimensions:` lists naming it within three lines. Span code passes. | MUST |
| TEL-TEST-03 | Spans synthesised from a test report (JUnit XML, BEP, CTest) carry start and end from the report, normalised to UTC with the zone made explicit; never the conversion time and never a local timestamp without an offset. Where the report has only a duration, derive the start from the suite timestamp and say so in the converter's docs. | CTest `--output-junit` writes local time with no offset and an empty hostname (observed, [build-cmake-nix finding 5](telemetry-build-tools/build-cmake-nix.md)); the fleet's JUnit spans start and end in one instant ([fleet] §4). No converter source was read ([desk] Contested), so the derivation is argued. | Fixture test: the synthesised span's `start_time` equals the report timestamp converted to UTC, and `end_time - start_time` equals the reported duration. | CONSIDER |

Dropped or routed: [svc] rule 6 (do not call consistent sampling Stable) is a
stale-fact failure mode, kept as class 5 below; [svc] rule 8 (Collector
alerts) routes to telemetry-pipeline; [svc] rule 13 (route templates, 2000
limit) and [desk] rule 14 (bounded GenAI dimensions) are `TEL-SIG-03`/`-04`;
[desk] rule 10 (token counters versus histograms) is `TEL-MET-09` and AGT-6/7;
[desk] rule 16 (read `TRACEPARENT` once) is `TEL-CORR-01`; [desk] rule 19
(agent callers as tags) is `TEL-USE-10`; [desk] rule 23 is superseded (conflict 6).

### Verification script

Save as `telemetry-use-cases-lint.sh` and run it from a repo root under bash:
`bash telemetry-use-cases-lint.sh v_svc_01`, or with no argument for every
numbered check. Set `LIB_SRC`, `RENDERER_SRC`, `SVC_SRC` and `AGENT_TURN_SRC`
(space-separated tracked dirs) per repo; the checks that need one exit 2
without it, because a whole-tree run of them is wrong (an application may set
its own provider). Run the `TEL-DESK` checks only in an extension or desktop
repo.

Run on 2026-12-04 against ocx, grimoire, grimoire-rs/vscode, conventions and
grimoire-lore; against the seeded fixture (`v_selftest`: every check prints);
and against a false-positive fixture (`github.event.deployment.environment`,
`latest-test-runner`, `ParentBased(TraceIdRatioBased(0.1))`,
`chat_history_load`, `self.suite`, `test.suite.name`, `mobile`, `Obi-Wan`, a
`loadbalancing`-only edge config), where no check prints. Fleet hits:
`v_test_01` 4 in ocx (two real emitters, a test asserting the key, one
research artifact) and 1 in conventions; `v_svc_01` 4 in grimoire;
`v_desk_01`/`-02` `src/grim.ts` and `src/installer.ts` in vscode, and
`website/scripts/lighthouse.mjs` in ocx (not an extension). No gitlink or
binary-file noise remains (`grep -I -s`).

```bash
#!/bin/bash
# telemetry-use-cases-lint: run from a repo root with `bash telemetry-use-cases-lint.sh [check...]`
# (no argument runs every numbered check, prefixed with its name). Each check prints offending
# lines; empty output is a pass. Gate on output, never on exit code (xargs exits 123 whenever a
# grep batch matched nothing). Exit 2 = a scope variable is unset. A zero proves something only
# because `v_selftest` shows the same check printing on a seeded violating fixture.
# Scope variables (space-separated tracked dirs): LIB_SRC, RENDERER_SRC, SVC_SRC, AGENT_TURN_SRC;
# APP_STATE_DIR for v_desk_05. Needs GNU or BSD grep and xargs.
set -f  # pathspecs are git globs, not shell globs
q="'"                                  # a single quote, for patterns
tf()  { git ls-files -z -- "$@"; }     # tracked files, NUL-separated
tfx() { tf "${@:-.}" ':!.agents/research/*' ':!*CHANGELOG*' ':!*MIGRATION*'; }  # minus dated notes
gz()  { xargs -0 -r grep -I -s -H "$@"; } # -I skips binaries, -s hides gitlink errors, -H names the file
need() { [ -n "${!1:-}" ] || { echo "$1 unset: set it to the tracked source dirs" >&2; return 2; }; }
in_dirs() { local v=$1; shift; local d p; for d in ${!v}; do for p in "$@"; do printf '%s\0' "$d/$p"; done; done; }
tfd() { local v=$1; shift; need "$v" || return 2; in_dirs "$v" "$@" | xargs -0 git ls-files -z --; }

v_svc_01() {
  tfx | gz -n -E 'deployment\.environment([^.]|$)' | grep -v -E 'github\.event\.deployment'
  tfx | gz -n -E "(OTEL_SERVICE_NAME|service[._]name)[\"$q]?[=:] *[\"$q]?[A-Za-z0-9_.-]+-(prod|production|staging|stage|dev)([^A-Za-z0-9]|\$)"
}
v_svc_02() {
  local t; t=$(tf '*.yaml' '*.yml' | gz -l -E '^ *tail_sampling(/[A-Za-z0-9_-]+)?:')
  [ -n "$t" ] || return 0
  tf '*.yaml' '*.yml' | gz -l -E '^ *loadbalancing(/[A-Za-z0-9_-]+)?:' | grep -q . || printf 'tail_sampling with no loadbalancing tier: %s\n' $t
  tf '*.yaml' '*.yml' | gz -n -E "routing_key: *[\"$q]?(service|resource|metric|streamID|attributes)"  # lead: fine only on a non-trace exporter
}
v_svc_03() {
  tf '*.yaml' '*.yml' | gz -l --null -E '^ *tail_sampling(/[A-Za-z0-9_-]+)?:' |
  while IFS= read -r -d '' f; do
    for k in decision_wait num_traces decision_cache block_on_overflow; do
      grep -q -E "^ *$k:" "$f" || printf '%s missing %s\n' "$f" "$k"
    done
  done
}
v_svc_04() {
  tfx | gz -n -E "OTEL_TRACES_SAMPLER[\"$q]?[=:] *[\"$q]?traceidratio"
  tfx | gz -n -A1 -E "name: *[\"$q]?OTEL_TRACES_SAMPLER" | grep -E "value: *[\"$q]?traceidratio"
  tfx | gz -n -i -E 'traceid_?ratio_?based(_?sampler)?[(.]' | grep -v -i -E 'parent_?based[a-z_]*[(].*traceid_?ratio'  # lead: confirm a multi-line ParentBased root
}
v_svc_05() { tf '*.go' | gz -n -E 'Shutdown[(]context\.(Background|TODO)[(][)][)]'; }
v_svc_06() {
  local r; r=$(tf '*.yaml' '*.yml' | gz -l -E '^ *- *alert: ')
  [ -n "$r" ] || return 0
  printf '%s\0' $r | gz -l -E 'absent(_over_time)?[(]' | grep -q . || printf 'no absent() canary alert in: %s\n' $r
}
v_svc_07_lead() { need SVC_SRC || return 2; tfd SVC_SRC '*' | gz -l --null -E 'OTEL_RESOURCE_ATTRIBUTES' | gz -L -E 'cicd\.'; }
v_svc_08() {
  tf '*.yaml' '*.yml' | gz -l --null -E "image: *[\"$q]?([a-z.]+/)?prom(etheus)?/prometheus" | gz -l --null -E 'otlp' | gz -L -E 'enable-otlp-receiver'
  tf '*dashboard*.json' '*grafana*.json' | gz -l --null -E 'http\.server\.request\.duration' | gz -l -E 'http_server_request_duration'
}
v_svc_09() { tfx | gz -n -E 'http[._](server|client)[._]duration([^_.a-z]|$)|http_(server|client)_duration_(milliseconds|bucket|sum|count)'; }
v_svc_10() { tfx '*.md' | gz -l --null -E '(^|[^A-Za-z])OBI([^A-Za-z]|$)' | gz -L -E 'Linux 5\.8|BTF|CAP_'; }  # reviewer check; services only

v_lib_01() { need LIB_SRC || return 2;
  tfd LIB_SRC '*pyproject.toml' '*Cargo.toml' '*package.json' '*go.mod' '*requirements*.txt' '*.csproj' '*pom.xml' '*build.gradle*' |
  xargs -0 -r awk -v re='opentelemetry[-_]sdk|opentelemetry-(otlp|stdout|exporter)|@opentelemetry/(sdk-|exporter-)|OpenTelemetry[.](Sdk|Exporter)|go[.]opentelemetry[.]io/otel/(sdk|exporters)' \
    'FNR==1{s=""} /^\[/{s=$0} $0~re && s!~/dev|test|dependency-groups/{print FILENAME":"FNR":"$0}'  # non-TOML hits: lead
  tfd LIB_SRC '*' | tr '\0' '\n' | grep -v -i test | tr '\n' '\0' |
  gz -n -E 'set_(tracer|meter|logger)_provider|Set(Tracer|Meter)Provider|GlobalOpenTelemetry\.set|setGlobal(Tracer|Meter)Provider|provider\.register[(]|new NodeSDK|sdk\.start[(]'
}
v_lib_02() { need LIB_SRC || return 2;
  tfd LIB_SRC '*' | tr '\0' '\n' | grep -v -i test | tr '\n' '\0' |
  gz -n -E '(get_tracer|get_meter|getTracer|getMeter)[(][^,)]*([)]|, *schema_url)|otel\.(Tracer|Meter)[(]"[^"]*"[)]|global::(tracer|meter)[(]'
}
v_lib_03_lead() { need LIB_SRC || return 2;
  tfd LIB_SRC '*' | gz -n -A3 -E '^[[:space:]]*(for|while)[[:space:](]' |
  grep -E 'start_as_current_span|start_span|startSpan|startActiveSpan|tracer\.Start|span!'
}
v_lib_04_lead() { need LIB_SRC || return 2; tfd LIB_SRC '*CHANGELOG*' | gz -L -E 'OTEL_SEMCONV_STABILITY_OPT_IN'; }
v_lib_05() {
  need LIB_SRC || return 2; local d
  for d in $LIB_SRC; do
    tf "$d/*README*" | grep -q . || { echo "$d: no README"; continue; }
    tf "$d/*README*" | gz -l -E 'schema_url|instrumentation scope' | grep -q . || echo "$d: README names no scope or schema_url"
  done
}
v_lib_06() {
  need LIB_SRC || return 2; local d
  for d in $LIB_SRC; do
    tf "$d/*test*" | gz -l -E 'InMemorySpanExporter|InMemoryExporter|tracetest|InMemoryMetricReader' | grep -q . || echo "$d: no in-memory exporter test"
  done
}

v_desk_01() {  # senders and spawners with no host gate
  tf '*.ts' '*.js' '*.mjs' ':!*test*' ':!*fixture*' ':!*.d.ts' |
  gz -l --null -E 'child_process|execFile[(]|spawn(Sync)?[(]|TelemetryReporter|sendTelemetry|otlp|posthog|applicationinsights' |
  gz -L -E 'isTelemetryEnabled|createTelemetryLogger'
  tf '*.ts' '*.js' '*.mjs' | gz -n -E "telemetry\.telemetryLevel|get(<[^>]*>)?[(][\"$q]telemetryLevel"
}
v_desk_02() {  # spawners that never read the host switch (a logger does not reach a child env)
  tf '*.ts' '*.js' '*.mjs' ':!*test*' ':!*fixture*' ':!*.d.ts' |
  gz -l --null -E 'child_process|execFile[(]|spawn(Sync)?[(]' | gz -L -E 'isTelemetryEnabled'
}
v_desk_03() {
  tf '*.ts' '*.tsx' '*.js' '*.mjs' '*.rs' '*.py' '*.go' ':!*test*' ':!*.min.js' |
  gz -n -i -E "(api|read|query|admin|personal)[_-]?(key|token)[\"$q]? *[:=] *[\"$q][A-Za-z0-9_+/=.-]{16,}[\"$q]"  # compare with the write-only allow-list
}
v_desk_04() { need RENDERER_SRC || return 2; tfd RENDERER_SRC '*' | gz -n -i -E 'opentelemetry|posthog|sentry|applicationinsights'; }
v_desk_05() {  # usage: v_desk_05 <command that runs the app offline with telemetry armed, then quits>
  need APP_STATE_DIR || return 2; local m; m=$(mktemp)
  "$@"; find "$APP_STATE_DIR" -newer "$m" -type f | grep -i -E 'telemetry|spool|queue|outbox'; rm -f "$m"
}
v_desk_06() {
  tfx | LC_ALL=C xargs -0 -r grep -I -s -H -n -i -E 'session.{0,30}(sha|hash|digest).{0,30}install|install.{0,30}(sha|hash|digest).{0,30}session'
}
v_desk_06_lead() {  # session-id assignments with no CSPRNG call on the line
  tfx | gz -n -i -E 'session[._]?id *[:=]' | grep -v -i -E 'randomUUID|randomBytes|uuid4|new_v4|OsRng|getrandom|rand\.Read|secrets\.'
}

v_agent_01() { tfx | gz -n -E 'gen_ai\.system([^_.a-z]|$)|gen_ai\.usage\.cache_creation|gen_ai\.workflow\.name|rpc\.response\.status_code|opentelemetry\.io/docs/specs/semconv/gen-ai'; }
v_agent_02() {  # convention-named spans in files that never set gen_ai.operation.name
  tfx | gz -l --null -E "start_(as_current_)?span[(]f?[\"$q](invoke_agent|chat |execute_tool )|start(Active)?Span[(][\`\"$q](invoke_agent|chat |execute_tool )" |
  gz -L 'gen_ai\.operation\.name'
}
v_agent_03() {  # content keys in files that never read the capture switch (a central gate helper must be named capture_content)
  tfx | gz -l --null -E 'gen_ai\.(input|output)\.messages|gen_ai\.tool\.call\.(arguments|result)|gen_ai\.system_instructions|gen_ai\.tool\.definitions' |
  gz -L -E 'OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT|capture_content|captureContent'
}
v_agent_04_lead() {  # only when capture is on: Collector configs that never name a content key
  tf '*.yaml' '*.yml' | gz -l --null -E '^ *receivers:' | gz -l --null -E '^ *exporters:' | gz -L -E 'gen_ai\.(input|output)\.messages'
}
v_agent_05() {
  tfx | gz -n -i -E 'gen_ai\.conversation\.id.{0,60}(uuid|trace_?id|hash)'
  [ -z "${AGENT_TURN_SRC:-}" ] || tfd AGENT_TURN_SRC '*' | gz -n -E 'add_link[(]|addLink[(]'
}
v_agent_07_lead() { tfx | gz -n -E 'params\._meta|_meta.{0,40}traceparent'; }

v_test_01() {  # private suite keys in attribute strings
  tfx . ':!*.html' | gz -n -E "(^|[\"$q,=])[a-z]+\.suite([\"$q]? *[=:]|[\"$q])" | grep -v -E '(self|this|cls)\.suite'
}
v_test_02() {
  tf '*.py' '*.rs' '*.ts' '*.go' '*.java' | gz -n -E 'test[._]case[._]name' |
  grep -E '^[^:]*:[0-9]+:.*(dimensions|attribute_keys|Counter|Histogram|record[(]|\.add[(])'
  tf '*.yaml' '*.yml' | gz -n -B3 -E "name: *[\"$q]?test\.case\.name" | grep -E 'dimensions:'
}

v_all() { local c; for c in $(declare -F | awk '{print $3}' | grep -E '^v_[a-z]+_[0-9]+$' | grep -v v_desk_05); do "$c" 2>/dev/null | sed "s/^/$c: /"; done; }

v_selftest() {  # every static check must fire on its fixture; prints the ones that stay silent
  local t; t=$(mktemp -d); (
    cd "$t" && git init -q . && mkdir -p lib/tests ui
    printf '%s\n' 'deployment.environment: prod' 'OTEL_SERVICE_NAME: checkout-prod' \
      'OTEL_TRACES_SAMPLER: traceidratio' 'processors:' '  tail_sampling:' '    num_traces: 1' \
      '  - alert: Down' 'image: prom/prometheus' 'otlp: {}' 'routing_key: service' > svc.yaml
    printf '%s\n' 'tp.Shutdown(context.TODO())' 'sdktrace.TraceIDRatioBased(0.1)' 'http_server_duration_bucket' > svc.go
    printf '%s\n' 'OBI needs nothing' > obi.md
    printf '%s\n' '[dependencies]' 'opentelemetry-otlp = "0.3"' > lib/Cargo.toml
    printf '%s\n' 'trace.set_tracer_provider(p)' 'otel.Tracer("x")' > lib/x.py
    printf '%s\n' 'import { spawn } from "child_process"' 'conf.get<string>("telemetryLevel")' \
      'const api_key = "abcdefghijklmnop1234"' 'sessionId = sha256(installId)' > ext.ts
    printf '%s\n' 'import "@sentry/browser"' > ui/main.ts
    printf '%s\n' 'gen_ai.system = "openai"' 'with start_as_current_span(f"chat {m}"):' \
      'span.set_attribute("gen_ai.input.messages", m)' 'gen_ai.conversation.id = str(uuid.uuid4())' \
      'counter.add(1, {"test.case.name": n})' > agent.py
    printf '%s\n' 'ocx.suite=unit' > ci.sh
    git add -A
    LIB_SRC=lib RENDERER_SRC=ui
    for c in $(declare -F | awk '{print $3}' | grep -E '^v_[a-z]+_[0-9]+$'); do
      [ "$c" = v_desk_05 ] && continue
      "$c" 2>/dev/null | grep -q . || echo "silent: $c"
    done ); rm -rf "$t"
}

if [ "${1:-}" = v_desk_05 ]; then shift; v_desk_05 "$@"
elif [ $# -gt 0 ]; then for c in "$@"; do "$c"; done
else v_all; fi
```

### Dated facts

| Fact | Value | URL | Source date |
|---|---|---|---|
| GenAI conventions home and status | standalone repo, first release v0.1.0, depends on semconv v1.45.0, every `gen_ai.*` Development; read at `c95bb3b` | https://github.com/open-telemetry/semantic-conventions-genai/blob/main/CHANGELOG.md | 2026-12-02 (commit) |
| GenAI content switch | `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT`: `NO_CONTENT` (default), `SPAN_ONLY`, `EVENT_ONLY`, `SPAN_AND_EVENT`; SHOULD case-insensitive, SHOULD default on unrecognised | https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-spans.md | 2026-12-04 |
| `tail_sampling` | Beta, traces; `decision_wait` 30 s, `num_traces` 50,000, `block_on_overflow` false, caches 0 | https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/processor/tailsamplingprocessor/README.md | 2026-12-04 (contrib 0.166.0) |
| `loadbalancing` exporter | traces and logs Beta, metrics Alpha; `routing_key` default `traceID` for traces | https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/exporter/loadbalancingexporter/README.md | 2026-12-04 |
| Service identity semconv | `service.name`, `.namespace`, `.instance.id` Stable; `deployment.environment.name` Stable since v1.41.0 (CHANGELOG "Stabilize `deployment.environment.name`"); `deployment.environment` Deprecated; read at semconv v1.45.0 | https://opentelemetry.io/docs/specs/semconv/resource/service/ ; https://github.com/open-telemetry/semantic-conventions/blob/v1.45.0/docs/registry/attributes/deployment.md ; https://github.com/open-telemetry/semantic-conventions/blob/v1.45.0/CHANGELOG.md | v1.45.0 released 2026-11-02 (GitHub release `published_at`) |
| Replaced GenAI and RPC names | `gen_ai.system` renamed to `gen_ai.provider.name` in semconv v1.37.0, Deprecated in v1.45.0; `rpc.response.status_code` Deprecated, replaced by `rpc.status_code`, in v1.45.0; GenAI v0.1.0 has 20 breaking-change items | https://github.com/open-telemetry/semantic-conventions/blob/v1.37.0/CHANGELOG.md ; https://github.com/open-telemetry/semantic-conventions/blob/v1.45.0/docs/registry/attributes/rpc.md | 2026-12-04 |
| Stable RED durations | `http.server/client.request.duration`, `db.client.operation.duration`, `rpc.server/client.call.duration`; `http.server.active_requests`, `db.client.connection.*` Development | https://opentelemetry.io/docs/specs/semconv/http/http-metrics/ | 2026-12-04 |
| Kubernetes grace and BSP export timeout | 30 s `terminationGracePeriodSeconds`; `OTEL_BSP_EXPORT_TIMEOUT` 30,000 ms | https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/ ; https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | 2026-12-04 |
| Prometheus OTLP receiver | off by default (`--web.enable-otlp-receiver`), path `/api/v1/otlp/v1/metrics`, default `UnderscoreEscapingWithSuffixes`; `otel_scope_*` labels absent in 3.16.0 (observed, cause UNVERIFIED) | https://prometheus.io/docs/guides/opentelemetry/ | Prometheus 3.16.0, 2026-12-04 |
| OBI | v1.0.0; Linux 5.8+ or RHEL-family 4.18+ with backports; BTF; root or capabilities | https://opentelemetry.io/docs/zero-code/obi/ | 2026-12-04 |
| Python no-op API cost | +6,011 ns per instrumented call (161 ns bare), SDK `ALWAYS_OFF` 10,776 ns | `scratch/service-and-library/lib/noop_cost.out` | Python 3.14, SDK 1.45.3, 2026-12-04 |
| VS Code telemetry API | `env.isTelemetryEnabled`, `onDidChangeTelemetryEnabled`, `createTelemetryLogger`; `telemetry.telemetryLevel` = `all`/`error`/`crash`/`off` | https://code.visualstudio.com/api/extension-guides/telemetry | 2026-12-04 |
| Claude Code telemetry | prompts off (`OTEL_LOG_USER_PROMPTS`); traces beta behind two switches; `OTEL_METRICS_INCLUDE_SESSION_ID` default true; metrics delta by default; content cap 61,440 UTF-16 code units; subprocess `TRACEPARENT` gated by `ANTHROPIC_BASE_URL` unless `CLAUDE_CODE_PROPAGATE_TRACEPARENT=1` | https://code.claude.com/docs/en/monitoring-usage | 2026-12-04 |
| Gemini CLI telemetry | `logPrompts` default true (`GEMINI_TELEMETRY_LOG_PROMPTS`); `user.email` when authenticated | https://geminicli.com/docs/cli/telemetry/ | 2026-12-04 |
| Codex CLI telemetry | `[otel] exporter` default `"none"`; `log_user_prompt = false` | https://learn.chatgpt.com/docs/config-file/config-advanced | 2026-12-04 |
| Test semconv | `test.case.name`, `test.suite.name`, `test.case.result.status`, `test.suite.run.status` Development; no attempt attribute; `test` task type RC | https://opentelemetry.io/docs/specs/semconv/registry/attributes/test/ | 2026-12-04 |
| Datadog test retries | `@test.is_retry`; default retry count 5; retries not billed as test spans | https://docs.datadoghq.com/tests/flaky_tests/auto_test_retries/ | 2026-12-04 |

## Applied to the fleet

The fleet is read-only; every row is a finding for the owner.

| Rule | Status | Evidence |
|---|---|---|
| TEL-DESK-01 (host switch) | **violated** | `grimoire-rs/vscode`: 0 hits for `isTelemetryEnabled`, `onDidChangeTelemetryEnabled`, `createTelemetryLogger` in `src/` and `package.json` (re-run 2026-12-04; [fleet] smell 8, [PJ] §11). `v_desk_01` lists `src/grim.ts` (the spawn, real) and `src/installer.ts` (spawns `tar`, a lead) |
| TEL-DESK-02 (handoff to CLI) | **violated** | `grimoire-rs/vscode/src/grim.ts:914` spawns `grim` with `env: { ...process.env, ...options.env }`: a user's `GRIM_TELEMETRY=1` reaches every extension-driven call while the editor is off ([fleet] §5) |
| TEL-DESK-03..06 | new commitment (vacuous today) | `grim-gui` is Tauri `=2.12.5` with 0 telemetry or logging calls ([fleet] lines 55, 66, 101) |
| TEL-LIB-01 | satisfied (vacuous) | `ocx-mirror-sdk/pyproject.toml:21` depends on `httpx>=0.28` only; it logs through stdlib `logging` ([fleet] line 87) |
| TEL-LIB-02..06 | new commitment | no fleet library emits OpenTelemetry |
| TEL-AGENT-07, TEL-CORR-08 for MCP | new commitment | `grim mcp` is an rmcp stdio server (`grimoire/src/mcp/server.rs:4,21-23`) with no telemetry and no `_meta` read; how grim's per-command usage record behaves for a long-running `grim mcp` was not audited |
| TEL-AGENT-01..06 | not applicable | no fleet code emits GenAI telemetry; the fleet's agents are callers (`TEL-USE-10` satisfied in ocx and grim, [usage]) |
| TEL-TEST-01 | **violated** | `ocx/.github/actions/test-telemetry/action.yml:125-132` emits `ocx.suite`, `ocx.git.branch`, `ocx.ci.run_id`, and `host.name=${RUNNER_NAME:-unknown}` (a placeholder value) instead of `test.*` keys; no attempt attribute; `junit2otlp` makes its own trace per file ([corr] `TEL-CI-02` row). `v_test_01` (2026-12-04) also finds `ocx/taskfiles/telemetry.taskfile.yml:97` and `conventions/.github/actions/setup/action.yml:241`, and `ocx/.claude/tests/test_ai_config.py:3009` asserts the private key |
| TEL-TEST-02 | satisfied (vacuous) | the JUnit exporter emits spans only, no metrics ([fleet] §4) |
| TEL-TEST-03 | **violated** | test spans start and end in the same instant with the duration in an attribute ([schema] `TEL-SIG-09` row, `subsystem-ci.md:162`) |
| TEL-SVC-01..10 | new commitment | no long-running service in the 20 repos ([fleet] headline); the one gateway `otel.ocx.sh` runs no tail sampling, and its config was not read. `v_svc_01` hits 4 lines in grimoire (`src/telemetry/payload.rs:404,416`, `test/tests/test_telemetry_export.py:270,276`): `deployment.environment` as sample data in resource pass-through tests, not emitted by grim; switch the sample to `deployment.environment.name` |

## AI-agent failure modes

Ranked by judgement from both dives' agent tables and [PJ]; no frequency
measurement exists.

1. **Stale vocabulary from training data.** `deployment.environment`, `checkout-prod` as a service name, `http.server.duration` in ms, `gen_ai.system`, `gen_ai.workflow.name`, `gen_ai.client.token.usage`, citing the opentelemetry.io `gen-ai` stub, invented `otelcol_exporter_dropped_spans` or `OTEL_TRACES_SAMPLER=consistent_probability`. Mechanism: pre-2026 corpora. Check: `v_svc_01`, `v_svc_09`, `v_agent_01`, the `TEL-MET-09` grep; Collector names against a live `/metrics` dump.
2. **Treating stateful pipeline pieces as stateless.** `tail_sampling` in a DaemonSet or scaled behind round-robin; plain `traceidratio` per service; a delta exporter into Prometheus. Mechanism: the processor config looks local. Check: `v_svc_02`, `v_svc_04`, the `TEL-MET-03` grep.
3. **Ignoring the host or the default switch.** A VS Code extension gated on its own setting, a spawned CLI that never hears the editor's "off", prompt content captured "for debugging", Gemini's `logPrompts=true` copied. Mechanism: the tutorial shows the send, not the gate. Check: `v_desk_01`, `v_desk_02` and the `TEL-DESK-02` spawn test, `TEL-AGENT-03` unit table plus canary.
4. **Library code that behaves like an application.** `trace.set_tracer_provider(...)` or an SDK dependency in a library, `get_tracer(__name__)` with no version, a span per loop item. Mechanism: quickstart code pasted into a package. Check: `v_lib_01`, `v_lib_02`, the `TEL-LIB-06` no-SDK test.
5. **Identity and cardinality conflation.** A fresh UUID or trace id as `gen_ai.conversation.id`, a session-long trace, `test.case.name` or session id as a metric label (Claude Code ships `OTEL_METRICS_INCLUDE_SESSION_ID=true`), one span overwritten per retry, a service resource carrying the CI run id. Mechanism: any id looks like a useful label. Check: `TEL-AGENT-05`, `TEL-TEST-01`, `-02`, `TEL-SVC-07` tests and greps, `TEL-SIG-03`.
6. **Credentials and processes in the wrong tier.** A read-capable API key in an Electron renderer bundle, export from the renderer, `metrics.get_meter()` on the global API after building a local `MeterProvider` (exported nothing, [desk] §2.8). Mechanism: the client feels like the server. Check: `v_desk_03`, `v_desk_04`; an in-memory reader asserting at least one data point.
7. **Unbounded shutdown.** `Shutdown(context.Background())`, shutdown only in `defer` after `os.Exit` or in `atexit`, a 30 s export timeout inside a 30 s grace period. Mechanism: the CLI idiom carried into a service. Check: the `TEL-SVC-05` SIGTERM test (`v_svc_05` for Go).

## Open questions

### Needs an owner decision

1. **Amend `TEL-SIG-08`** (schema, landed) with: "unless a pinned semantic convention defines the span-name pattern from attributes it requires to be low-cardinality (GenAI, HTTP `{method} {route}`)". Without it `TEL-AGENT-02` (SHOULD) contradicts the landed `TEL-SIG-08` MUST. Land it before `TEL-AGENT-02` ships.
2. **Raise `TEL-MET-03`'s Prometheus clause** ("a Collector `delta_to_cumulative` in front of any Prometheus target") from SHOULD to MUST, on the measured whole-batch rejection in [svc] §6.
3. **VS Code extension**: adopt `TEL-DESK-01`/`-02` in `grimoire-rs/vscode` (gate on `isTelemetryEnabled`, set grim's own off variable and remove `GRIM_TELEMETRY` from the child env when the editor is off). A change outside this program's grant.
4. **JUnit test exporter**: replace `ocx.suite`, `ocx.git.branch` and the `host.name=…unknown` fallback with `test.*` keys, an attempt attribute and real timestamps, and parent it to the job trace (`TEL-TEST-01`, `-03`, `TEL-CI-02`).
5. **`grim mcp`**: decide whether a long-running MCP server emits one usage record per session, per tool call, or none, and whether it reads `_meta.traceparent` (`TEL-AGENT-07`).

### Deserves another research round

- **telemetry-pipeline (consolidation pending)**: own the Collector self-alert rule (collector-and-backends rule 13) that `TEL-SVC-06` points to, and cross-reference `TEL-SVC-02`/`-03` for tail sampling instead of restating it.
- **desktop-and-agent, JetBrains**: whether the Platform SDK exposes the user's data-sharing choice to plugins (none found).
- **desktop-and-agent, test converters**: read the source of junit2otlp, the Jenkins and GitHub JUnit exporters and pytest-otel for timestamps and attempt handling, before `TEL-TEST-03` can leave CONSIDER; check whether semantic-conventions defines a test attempt attribute anywhere.
- **desktop-and-agent, agent temporality**: Codex CLI and Gemini CLI metric temporality (Claude Code is delta).
- **service-and-library, Prometheus**: why `otel_scope_*` labels were absent on 3.16.0, whether OTLP exemplars are stored without a flag, and whether `prometheusreceiver` strips `_total`.
- **service-and-library, samplers**: per-SDK support for composite and `ProbabilitySampler` and their env or declarative-config names, once the spec leaves Development.
- **service-and-library, zero-code limits**: per-agent limits pages (Java, .NET, Python, Node) for `TEL-SVC-10`.

## Sub-artifacts

- [telemetry-use-cases/service-and-library.md](telemetry-use-cases/service-and-library.md): service identity, head versus tail sampling with the two-tier experiment, sampler status, SIGTERM shutdown, pipeline self-health, the Prometheus bridge both ways, temporality by backend, RED names, exemplars, library API-only and scope, no-op cost, semconv opt-in migration, zero-code decision row.
- [telemetry-use-cases/desktop-and-agent.md](telemetry-use-cases/desktop-and-agent.md): VS Code and JetBrains host switches, write-only keys, Electron and Tauri process split, GenAI conventions v0.1.0, agent spans and correlation, MCP `_meta`, content capture, what Claude Code, Codex and Gemini CLI emit, test-run conventions and retries, a stub-agent canary experiment.
- [telemetry-use-cases/scratch/service-and-library/](telemetry-use-cases/scratch/service-and-library/): `tail/` (edge and tail Collector configs, `run.sh`, `count.py`, run logs), `lib/` (scope and no-op cost probes), `prom/` (Prometheus translation and delta runs), `self/` (observed `otelcol_*` names).
- [telemetry-use-cases/scratch/desktop-and-agent/](telemetry-use-cases/scratch/desktop-and-agent/): `agent.py`, `collector.yaml`, `run.sh`, `tree.py`, `out/` (trace trees, canary diff, metrics).

## Key sources

- https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/processor/tailsamplingprocessor/README.md (tail sampling defaults and the same-instance MUST)
- https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/exporter/loadbalancingexporter/README.md (trace-id routing)
- https://opentelemetry.io/docs/specs/semconv/resource/service/ (service identity triplet)
- https://opentelemetry.io/docs/specs/otel/trace/sdk/ (sampler deprecation, shutdown contract)
- https://prometheus.io/docs/guides/opentelemetry/ (OTLP receiver, translation strategies)
- https://opentelemetry.io/docs/specs/semconv/http/http-metrics/ (Stable RED histograms)
- https://opentelemetry.io/docs/concepts/instrumentation/libraries/ (library duties)
- https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/ (`OTEL_SEMCONV_STABILITY_OPT_IN`)
- https://code.visualstudio.com/api/extension-guides/telemetry (host switch rules)
- https://github.com/open-telemetry/semantic-conventions-genai/blob/main/CHANGELOG.md (GenAI v0.1.0 renames)
- https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-spans.md (content capture switch)
- https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/mcp.md (MCP `_meta` propagation)
- https://code.claude.com/docs/en/monitoring-usage (a shipping agent's carrier and content behaviour)
- https://opentelemetry.io/docs/specs/semconv/registry/attributes/test/ (test attributes, Development)
- https://opentelemetry.io/docs/zero-code/obi/ (zero-code limits)

## Review log (2026-12-04)

Adversarial review of the ruleset. Each finding was re-checked before acting: raw CHANGELOGs and registries at semconv v1.37.0 and v1.45.0, the GenAI repo at `main`, the trace SDK spec, `vscode.d.ts`, the full Claude Code monitoring page (186,741 characters), and the verification script run over five fleet trees, a seeded fixture and a false-positive fixture. No rule ID was renumbered or dropped.

| Rule | Finding | Action |
|---|---|---|
| TEL-AGENT-01 (MUST) | Banned names not supported by the cited CHANGELOG; "about fifteen" | Fixed. Each name now carries its replacement and a source: `gen_ai.system` renamed in semconv v1.37.0 CHANGELOG and Deprecated in the v1.45.0 registry (named release found, so MUST kept); `cache_creation` and `workflow.name` from GenAI v0.1.0. Count corrected to 20. `gen_ai_latest_experimental` dropped from the ban (documented in semconv v1.37.0 to v1.40.0, absent from GenAI docs, no removal source). Partly rejected: `rpc.response.status_code` stays banned everywhere, because the semconv v1.45.0 rpc registry deprecates it for all RPC, not only MCP. |
| TEL-DESK-01 (MUST) | Logger clause not on the guide page | Fixed. MUST is now "gate on `isTelemetryEnabled` or send through a `TelemetryLogger`"; the typings, re-fetched, say a logger "guarantees that user settings ... are respected". Preferring the logger is downgraded to a SHOULD inside the rule. Verification now matches the rule text. |
| TEL-SVC-04 rationale | Spec recommends, does not allow-only | Fixed: "recommends it only for roots under `ParentBased` and warns that results differ across SDKs"; 2027-01-01 restated as the earliest removal date. |
| Decision table, CLI row | "four-step ladder" contradicts `TEL-CORR-02` | Fixed: five-step ladder (confirmed at telemetry-correlation.md line 104). |
| TEL-AGENT-06, Claude Code fact | Paraphrase in quotation marks; `OTEL_*` strip unverified | Fixed: exact wording quoted. Strip clause verified in the page's second half ("doesn't pass `OTEL_*` environment variables to the subprocesses it spawns") and quoted. |
| Dated facts: service identity; TEL-SVC-01 rationale | Version, date and quote not on cited pages | Fixed: quote cited to the v1.45.0 deployment-environment page; v1.41.0 stabilisation to the semconv CHANGELOG; 2026-11-02 to the v1.45.0 GitHub release. New dated-fact row for the replaced GenAI and RPC names. |
| Open question 1 / TEL-AGENT-02 | No fallback name; contradicts landed MUST | Fixed: `invoke_agent` alone when no agent name, with the convention's "readily available" wording quoted. Rule and owner question 1 now say not to ship `TEL-AGENT-02` before the `TEL-SIG-08` exception lands. |
| TEL-AGENT-07 | "MCP client injects"; baggage unconditional | Fixed: "MCP instrumentation"; `baggage` only when the app uses W3C Baggage (quoted). |
| All (doc-wide) | `\|` in table cells breaks a copied command | Fixed: every command moved into the verification script; no rule-table cell holds a pipe; `\|` survives only in this log, as quoted finding text. |
| All `git ls-files \| xargs` | Gitlinks and binaries print errors into the output | Fixed: the shared `gz` helper runs `grep -I -s -H`. Fleet reruns show no stderr noise. |
| TEL-LIB-01, -02, TEL-DESK-04 | Placeholders, not runnable | Fixed: `LIB_SRC` and `RENDERER_SRC`; `need` exits 2 when unset. |
| TEL-LIB-04, -05 | Root-anchored `CHANGELOG*`/`README*`; LIB-05 lists the wrong set | Fixed: `<dir>/*README*`, `*CHANGELOG*` at any depth; `v_lib_05` prints each library dir missing the README or the terms. |
| TEL-SVC-01 | GitHub false positive; service-name forms missed; `test` suffix | Fixed per finding; `test` dropped. Partly rejected: the four real hits are in grimoire, not ocx, and are test sample data; recorded under Applied to the fleet. |
| TEL-SVC-02 | Default `traceID` fails the check; greps not tied; dead | Fixed: requires a `loadbalancing` exporter, prints non-trace `routing_key` as a lead, absent key passes. Liveness proven by `v_selftest` instead of shipping the scratch configs. |
| TEL-SVC-03 | Edge configs flagged; comment satisfies; sizing unchecked | Fixed: only files defining the processor, keys anchored; sizing marked reviewer check. |
| TEL-SVC-04 (grep) | YAML/k8s and Go/Java casings missed; wrapped uses not told apart | Fixed: `v_svc_04` covers `:` and k8s pair, any-case constructor, filters same-line `ParentBased`; multi-line wraps are leads. |
| TEL-SVC-05 | Go-only, `Background` only | Fixed: `Background` or `TODO`; SIGTERM test named primary for all languages. |
| TEL-SVC-06 | Independent lists; `canary` noise | Fixed: content-scoped to files with `- alert:` rules, which must hold an `absent(` alert. Filename scoping (`*alert*`) not used: rule files are not reliably named. |
| TEL-SVC-07 | Runtime only | Fixed: marked runtime test, `v_svc_07_lead` added. |
| TEL-SVC-08 | `xargs` without `-0`; `prometheus:` matches Collector keys; root-only dashboards | Fixed: `--null` chain, image-based match, `*dashboard*.json`/`*grafana*.json` at any depth. |
| TEL-SVC-09 | `_bucket` and client forms missed | Fixed. |
| TEL-SVC-10 | `obi` substring noise | Fixed: word-bounded, case-sensitive `OBI`; marked reviewer check with a lead. |
| TEL-LIB-01 | Exporters and `go.mod` missed; scope manual; JS setters missed | Fixed: added packages, `go.mod`, `provider.register`, `new NodeSDK`, `sdk.start`; awk classifies TOML sections; JSON/XML/Gradle hits are leads. |
| TEL-LIB-02 | Go, Rust and keyword forms missed | Fixed: `otel.Tracer("x")`, `global::tracer(`, `schema_url` with no version. |
| TEL-LIB-03 | Not a command | Downgraded: verification is reviewer-only, with `v_lib_03_lead`. Severity unchanged. |
| TEL-LIB-04, -06, TEL-DESK-05 | Manual or undefined parts | Fixed: LIB-04 test-only plus lead; LIB-06 per library dir; DESK-05 a runtime function taking the run command and `APP_STATE_DIR`. |
| TEL-DESK-01 (check) | Vacuous on vscode; level forms missed | Fixed: gates on senders and spawners; flags `src/grim.ts` and `src/installer.ts` (lead) in vscode; both level forms caught. |
| TEL-DESK-02 | Cross-file count hides violations | Fixed: per-file `-L isTelemetryEnabled`. |
| TEL-DESK-03 | Names and prose, not values | Fixed: quoted literals of 16+ characters; 0 hits in ocx, grimoire, conventions, lore. |
| TEL-DESK-04 | Placeholder; dead | Fixed: `RENDERER_SRC`; seeded renderer import fires. |
| TEL-DESK-06 | Filename-scoped, case-sensitive; CSPRNG half missing | Fixed: whole tree, `-i`, `LC_ALL=C`; `v_desk_06_lead` for non-CSPRNG session ids. GNU and BSD grep accept the pattern; ugrep is not a target. |
| TEL-AGENT-01 (check) | Dated-note exemption not expressible | Fixed: path exemption in `tfx`; seeded fixture. |
| TEL-AGENT-02 (check) | f-strings and template literals missed; `chat` prefix match | Fixed: `f?` quote and backtick forms, `chat ` with a space; per-file `gen_ai.operation.name` test. |
| TEL-AGENT-03 (check) | Prints every assignment | Fixed: files with content keys and no capture-switch reference. |
| TEL-AGENT-05 | Flags legitimate creation; case | Fixed: scoped to `gen_ai.conversation.id`, `-i`; `add_link` scoped by `AGENT_TURN_SRC`. |
| TEL-AGENT-04, -06, -07 | No command | Fixed: marked test-only; leads for -04 and -07. -06 has no useful grep. |
| TEL-TEST-01 | Redundant pattern; quoted and colon forms missed | Fixed with attribute-string context. Partly rejected: the suggested `[a-z]+\.suite([^._A-Za-z]\|$)` printed `args.suite:` and Vue code in ocx; the attempt-key grep is dropped because the exporter files are not defined (the fixture test covers it). |
| TEL-TEST-02 | Dead; single-line; path matches | Fixed: content-only match after `file:line:`. Partly rejected: the suggested `-B2 'dimensions:' \| grep test.case.name` looks the wrong way; `-B3` before the key is used. Liveness via `v_selftest`. |

