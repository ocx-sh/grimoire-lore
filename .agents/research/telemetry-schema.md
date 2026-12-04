---
title: "Telemetry schema: attribute vocabulary, resource identity, signal shape and cardinality (consolidated)"
topic: telemetry-schema
model: claude-opus-5-5
consolidates:
  - .agents/research/telemetry-schema/attribute-vocabulary.md
  - .agents/research/telemetry-schema/signal-shape-and-cardinality.md
  - .agents/research/telemetry-schema/scratch/attribute-vocabulary/ (Weaver registry, policies, live-check outputs)
  - .agents/research/telemetry-schema/scratch/signal-shape-and-cardinality/ (collector.yaml, gen.py, q.log)
  - .agents/research/telemetry-audit/fleet-inventory.md
  - .agents/research/telemetry-audit/catalog-inventory.md
  - .agents/research/telemetry-audit/invocation-chains.md
  - .agents/research/telemetry-languages/lang-rust.md (OBS-12, OBS-22, OBS-23 decisions only)
  - .agents/research/telemetry-correlation.md and .agents/research/telemetry-usage.md (landed; referenced, not restated)
date: 2026-12-04
revised: 2026-12-04 (adversarial review, see Review log)
---

# Telemetry schema

ID families from the map ([topic map, "ID prefixes"](telemetry-topic-map.md)):
`TEL-ATTR-*` (vocabulary, naming, resource identity, error recording) and
`TEL-SIG-*` (signal choice, cardinality, units, derived metrics). IDs
`TEL-ATTR-20..29` and `TEL-SIG-20..29` are reserved for the wave-2 dive
`schema-evolution-and-time`. Shorthands: [vocab] =
[attribute-vocabulary](telemetry-schema/attribute-vocabulary.md), [shape] =
[signal-shape-and-cardinality](telemetry-schema/signal-shape-and-cardinality.md),
[fleet] = [fleet-inventory](telemetry-audit/fleet-inventory.md), [cat] =
[catalog-inventory](telemetry-audit/catalog-inventory.md), [rust] =
[lang-rust](telemetry-languages/lang-rust.md), [corr] =
[telemetry-correlation](telemetry-correlation.md), [usage] =
[telemetry-usage](telemetry-usage.md).

## Verdict

1. **Pin the vocabulary, never write it from memory.** Every name comes from one pinned semantic-conventions release (1.45.0, 2026-11-02, as of 2026-12). `service.*`, `telemetry.sdk.*`, `deployment.environment.name` and `error.type` are Stable. Everything under `process.*`, `cicd.*` and `vcs.*` is Release Candidate, and CLI spans are Development ([vocab] §1). One fact was renamed twice in ten months (`peer.service`, then `service.peer.name`, then `server.service.name`).
2. **Reverse-domain prefix is a MUST for every exported project-defined name. This is a project decision, stricter than the spec.** The prefix comes from a domain the project controls (`sh.ocx.*` for ocx). The spec only *recommends* it and permits an application-name prefix ([naming](https://opentelemetry.io/docs/specs/semconv/general/naming/)). We go stricter for two reasons. First, the application form already collides inside this one fleet: `ocx.*` from the JUnit exporter against `sh.ocx.*` from the CLI, and `grim.*`. Second, a registry that owns the whole prefix turns a typo into a measured Weaver failure (`extends_namespace`, exit 1, [vocab] §10). grim's domain is an owner decision.
3. **One signal per invocation, chosen by whether an SDK pipeline exists.**
   - A process without an SDK trace pipeline (both fleet CLIs, shell steps) emits **one event log record** per invocation.
   - A process with an SDK trace pipeline emits **one root span**.
   - Never both for one fact: every count query would double.
   - A log record is chosen because a trace pipeline for one record costs more than it answers. The record still joins a trace through its `trace_id`/`span_id` fields, except a usage record, which carries no trace context ([corr] `TEL-CORR-11`).
4. **The invocation id is `service.instance.id`, a random UUID v4 per process.** It is not a bespoke `run_id` key and not the trace id. Under `TEL-CORR-02` every step of one CI attempt shares one trace id, so the trace id cannot identify an invocation. This resolves [vocab]'s "trace id is the invocation id" against [rust], [corr] and [usage] `TEL-PRIV-13`, which keep a separate per-process id. It gives that id a Stable key whose spec text demands uniqueness across concurrent instances. The spec allows v1 or v4; v4 is the project's choice because v1 embeds a MAC address and a timestamp.
5. **CLI span shape (when spans exist):**
   - name `{process.executable.name}`, kind `INTERNAL`;
   - `process.exit.code` on every run;
   - `error.type` and status `Error` if and only if the exit code is non-zero, status unset otherwise;
   - the subcommand goes in `<reverse-domain>.command.name`;
   - the parent comes from [corr] `TEL-CORR-02`.

   The convention is Development and its propagation section is a TODO ([issue 1612](https://github.com/open-telemetry/semantic-conventions/issues/1612)), so this ships as SHOULD.
6. **Metric-dimension budget:**
   - Ids are never dimensions (MUST). The one exception is `service.instance.id` as a resource attribute on in-process metrics of a long-running service, bounded by instance count (TEL-SIG-03).
   - Each instrument documents its dimensions. The product of their value counts is at most **100 by design** (SHOULD).
   - The SDK's 2000-series default is a backstop, not the control. Measured: past it, 8000 of 10,000 counts lost their attribution ([shape] §6).
   - Prometheus' "below 10" is a target per dimension, not the budget: command times outcome times OS already exceeds it.
7. **Short-lived processes build no in-process metric pipeline.** Counts and duration histograms are derived in the Collector from the record or span. The spec's single-writer rule makes per-process cumulative streams either one series per invocation (with `service.instance.id`) or overlapping writers (without it). Both are broken ([data model](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/data-model.md), "Single-Writer"). This overrules [vocab]'s "delete `service.instance.id` from metric resources at the Collector" as a general fix.
8. **Errors:**
   - status `Error` plus a closed-set `error.type`;
   - no `error.message` (deprecated in 1.40.0);
   - exceptions become log records tied to the span ([recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/), [exceptions on logs](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/));
   - no new `RecordException` or `AddEvent` calls. This is a project choice ahead of the spec. The span-event API is *announced* for deprecation ([blog, 2026-03-17](https://opentelemetry.io/blog/2026/deprecating-span-events/), OTEP 4430), but the trace API spec does not mark it deprecated as of 2026-12-04.

   CS-OBS-21's fixed status template deviates from the spec's "description SHOULD be the exception message". The deviation is kept, because 1.40.0 flags `exception.message` as sensitive.

## The ruleset

Every verification command lives in the [verification script](#verification-script) below as a named check (`v_attr_05` and so on). The tables name the check. The few one-line commands left in table cells write the shell pipe as `\|`, which is Markdown table escaping: type `|`. Run a check from the repo root: `sh telemetry-lint.sh v_attr_05`. A check passes when it prints nothing. Gate on output, never on the exit code: `xargs` exits 123 whenever any `grep` batch matched nothing, whether or not another batch hit. A zero on the fleet proves nothing on its own, because an empty file set also prints nothing. So every gate also runs against a seeded violating fixture and must print there. `Verification: test-only` marks a rule that has no grep and is checked only by the named test. `review` marks a reading check. Facts marked "as of 2026-12" are repeated under Dated facts.

### Vocabulary and resource identity (`TEL-ATTR`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-ATTR-01 | Pin the vocabulary to one semantic-conventions tag in a checked-in registry manifest. Bump it only in a reviewed commit. Every rule or doc line that names a `process.*`, `cicd.*`, `vcs.*` or CLI-span attribute states its level and release ("Release Candidate as of semconv 1.45.0"). | RC and Development names are renamed in minor releases; `service.peer.name` was introduced in 1.39.0 and deprecated in 1.45.0 ([releases](https://github.com/open-telemetry/semantic-conventions/releases)). Unpinned names drift silently. | `v_attr_01`: each manifest has exactly one tagged URL, none names a branch, and no non-research doc line names an RC or Development attribute without `semconv 1.N`. No manifest exists in the fleet yet, so the first two parts are vacuous until one does. | MUST |
| TEL-ATTR-02 | Every process sets `service.name` explicitly to the shipped program's name (`ocx`, `grim`, `bep-to-otlp`). Never use a command, CI step or workflow name, and never rely on the SDK default. A library sets no `service.name` and builds no Resource. It names only its instrumentation scope. | The default is `unknown_service:<executable>` (`unknown_service:bash` in CI), which cannot be joined. `service.name` "MUST be the same for all instances" ([service registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/service/)). The CI step belongs in `cicd.pipeline.task.name` ([corr] `TEL-CI-06`). | `v_attr_02` with `LIB_PATHS` set to the repo's library crates or packages (each repo documents the list; app and exporting crates are excluded, so `Resource::builder_empty()` in an app is not flagged). Live export: `jq -r '.. \| objects \| select(.key? == "service.name") \| .value.stringValue' <file-exporter.json> \| grep '^unknown_service'` prints nothing. | MUST |
| TEL-ATTR-03 | Generate one invocation id per process, a random UUID v4 at startup, and export it as the resource attribute `service.instance.id`. Never derive it from the installation id, machine id, host name or user. Never use it as an installation or machine id. Never replace it with the trace id. Join the records of one invocation by it, never by `process.pid` plus host. | The spec requires the `service.namespace, service.name, service.instance.id` triplet to be globally unique. It recommends a random version 1 or version 4 UUID and calls an inherent source such as a pod name confidential ([raw model v1.45.0](https://raw.githubusercontent.com/open-telemetry/semantic-conventions/v1.45.0/model/service/registry.yaml)). The project mandates v4, because v1 embeds the host's MAC address and a timestamp, which [usage] forbids exporting. Pids are reused. The trace id is shared by every step of a CI attempt ([corr] `TEL-CORR-02`, `TEL-CI-01`). [usage] `TEL-PRIV-13` keeps the id separate from the installation id. | `v_attr_03` (negative: no `instance.id` line mentions machine, host or installation). Positive, review: the file that sets the resource calls `Uuid::new_v4`, `uuid4(`, `randomUUID` or `uuid.New`. Test: two runs give two distinct values, each matching `^[0-9a-f]{8}-[0-9a-f]{4}-4`. No such test exists yet. | MUST |
| TEL-ATTR-04 | Prefix every exported project-defined attribute, event and metric name with a reverse domain the project controls (`sh.ocx.`). Use only `[a-z0-9_.]` (snake_case components, dots between namespaces). Never prefix with `otel.` or an existing semconv namespace (`process.`, `service.`, `cicd.`, `vcs.`, `host.`). Never use a bare application prefix (`ocx.`, `grim.`) on an exported name. **Stricter than spec (project decision):** do not cite OTel for the MUST. | Spec: reverse domain "recommended", application prefixes allowed for internal apps, `otel.*` reserved, existing namespaces "not recommended" as prefixes, tooling limited to lowercase, digits, underscore and dot ([naming](https://opentelemetry.io/docs/specs/semconv/general/naming/)). The MUST rests on fleet evidence: the application form collides (`ocx.ci.run_id` next to `sh.ocx.*`), and a registry that owns the prefix turned the typo `sh.ocx.pacakge.count` into exit 1 ([vocab] §10). | `weaver registry check -r <registry> -p <policies>` with the naming Rego policy (scratch `policies/`) exits 0, and exits 1 on a planted `sh.ocx.Offline-Mode` (measured in [vocab] §10; Weaver is not installed on this host). `v_attr_04` with `REGISTRY_PATHS` set to the registry dir matches both `id:` (Weaver v1) and `key:` (`definition/2`). No project registry exists in the fleet; vendored upstream subsets (ocx `test/specs/otel/host.subset.yml`) stay outside `REGISTRY_PATHS`. | MUST |
| TEL-ATTR-05 | Use the registry name wherever one exists, and never a near-synonym: `process.parent_pid` (not `process.parent.pid`), `host.arch` (not `process.arch`), `os.type`, `vcs.ref.head.revision` and `vcs.ref.head.name`, `cicd.pipeline.run.url.full`, `deployment.environment.name` (not `deployment.environment`). The CI identity set and the attempt key belong to [corr] `TEL-CI-06`. | Weaver against 1.45.0 reported `process.parent.pid` and `process.arch` as "does not exist in the registry" (exit 1, [vocab] §10). Agents copy pre-2026 names: `deployment.environment` was renamed in 1.41.0. | `v_attr_05` over telemetry paths (`*telemetry*`, `*otlp*`): it prints nothing outside a documented dual-emit shim. Exempt: tests that pass a user-supplied `OTEL_RESOURCE_ATTRIBUTES` key through unchanged (grimoire `payload.rs:404`, `test_telemetry_export.py:270`). | MUST |
| TEL-ATTR-06 | Gate the vocabulary in CI with Weaver, pinned. Run `weaver registry check -r <registry> -p <policies>` (static), and `weaver registry live-check -r <registry> --otlp-grpc-port <p> --otlp-http-port <q> --inactivity-timeout 6 --format json -o <dir>` fed by the tool's real OTLP output (dynamic, default `--fail-on violation`). Assert `total_entities_by_type.span >= 1` (or the log count) in `<dir>/live_check.json`. A Collector forwarding to Weaver sets `compression: none`. | Measured locally on Weaver 0.29.0 ([vocab] §10, scratch `attribute-vocabulary/`), not in upstream docs: a misspelt attribute exits 1. The Collector's default gzip got `Unimplemented desc = Content is compressed with gzip which isn't supported` from Weaver's gRPC receiver, so data was dropped and live-check passed with 0 entities, exit 0: a false pass. A resource group must `ref:` every upstream attribute used, or `service.name` itself is flagged. Weaver is pre-1.0, hence SHOULD. | `v_attr_06`: a `registry live-check` step with `--format json` or `--fail-on` exists, and `compression: none` sits within six lines of a Weaver endpoint. CI self-test: live-check with zero input must exit non-zero through the entity-count assertion. Dead on the fleet today (no step, no `*collector*.y*ml`). | SHOULD |
| TEL-ATTR-07 | When a CLI emits spans, set the root span as follows. Name: `{process.executable.name}`. Kind: `INTERNAL`. Always `process.exit.code`. `error.type` and status `Error` only when the exit code is non-zero, otherwise status unset and no `error.type`. Subcommand in `<reverse-domain>.command.name`, a closed set. Parent per [corr] `TEL-CORR-02`. Document any deviation from the span name. | This is the only convention for CLI spans ([cli-spans](https://opentelemetry.io/docs/specs/semconv/cli/cli-spans/), Development as of 2026-12, propagation section a TODO per [issue 1612](https://github.com/open-telemetry/semantic-conventions/issues/1612)). Success "MUST be left unset" ([recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/)). Per-subcommand span names fork every group-by. | Test-only, in-memory exporter. A success run: span name equals the executable name, `process.exit.code=0`, status unset, no `error.type`. A failing run: status `Error` and `error.type` in the closed set. No test exists; none is needed until a binary exports spans. | SHOULD |
| TEL-ATTR-08 | Record a failure once: status `Error` plus `error.type`, drawn from a documented closed set (or the exception class name), with `_OTHER` as fallback. Never put a message, exit-code string or path into `error.type`, and never use `error.message`. Record exceptions as log records correlated with the span, carrying `exception.type`. `exception.message` and `exception.stacktrace` stay off by default. Do not record handled or retried errors on the operation span. **Project choice, ahead of spec:** add no new `AddEvent`/`RecordException`/`record_exception` calls. | `error.type` "SHOULD have low cardinality". `error.message` was deprecated in 1.40.0 for "unbounded cardinality" ([error registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/error/)). Exceptions belong on log records ([exceptions on logs](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/), [recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/)). The span-event ban follows the announced deprecation ([blog, 2026-03-17](https://opentelemetry.io/blog/2026/deprecating-span-events/): the spec "will deprecate" `Span.AddEvent` and `RecordException`, no removal date); the trace API spec does not yet mark them deprecated. Usage telemetry adds the no-free-text ban ([usage] `TEL-PRIV-07`, `-12`). | `v_attr_08`: part 1 matches the quoted key `"error.message"` and the span-event calls, not the Rust accessor `error.message()`; each hit needs a documented exemption. Part 2 matches an `error.type` value built by `format!`, `$"`, an f-string, `.format(` or `" +`; it prints nothing. | MUST |
| TEL-ATTR-09 | Rename a project-owned attribute in four steps. (1) Mark it `deprecated` with `renamed_to` in the registry. (2) Dual-emit old and new for at least one minor release and six months, with queries reading `coalesce(new, old)`. (3) Record a `rename_attributes` entry in a versioned schema file. (4) Then drop the old name. Use `OTEL_SEMCONV_STABILITY_OPT_IN` and `OTEL_SEMCONV_EXCEPTION_SIGNAL_OPT_IN` only to steer third-party instrumentation, never to rename project attributes. | A hard rename silently empties every dashboard and join. ocx's `RESOURCE_JOIN_KEYS` would lose rows ([vocab] §11). The schema-file mechanics are Stable spec ([schemas](https://opentelemetry.io/docs/specs/otel/schemas/)). The six-month window mirrors the spec's floor for instrumentation libraries, so it is argued and not mandated for project attributes. Provisional: `schema-evolution-and-time` (wave 2) refines it. | `v_attr_09` (excludes `external/` submodule gitlinks; `-s` mutes directory errors) hits only deployment config for third-party libraries. Review: each renamed key has a `rename_attributes` line in the versioned schema file (`grep -n rename_attributes <schema file>`). `weaver registry diff -r <new> --baseline-registry <old>` lists the rename (not yet run; Weaver absent on this host). | CONSIDER |

### Signal shape, cardinality and units (`TEL-SIG`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-SIG-01 | Declare the primary signal once per tool. Without an SDK trace pipeline: one event log record per invocation (event name, outcome, duration, bounded attributes). With an SDK trace pipeline: one root span per invocation (TEL-ATTR-07), with child spans only per logical or retryable unit. Never emit both for one fact. A usage record carries no trace context ([corr] `TEL-CORR-11`). An operator-configured record sets `trace_id`/`span_id` from the context `TEL-CORR-02` resolved. | Double emission doubles every count. A trace pipeline for one record costs an SDK pipeline. The fleet CLIs already send exactly one hand-built record with no processor ([fleet] §4). An invocation "has a duration", so a span is the better model only when it is free ([events](https://opentelemetry.io/docs/specs/semconv/general/events/), Development). | Review: `grep -n -i 'primary signal' <tool telemetry doc>` finds exactly one declaration. Test-only: a smoke run through a file exporter; per `service.instance.id`, a span count of 1 and a matching event-record count of 1 never both occur. No such test exists yet. | MUST |
| TEL-SIG-02 | A short-lived process (CLI, CI step, test run) builds no in-process metric pipeline (`MeterProvider`, `PeriodicExportingMetricReader`, `SdkMeterProvider`). Derive invocation counts, error counts and duration histograms in the Collector from the record or span (`count`, `signal_to_metrics`, `spanmetrics`). Metrics stay in-process for long-running services and batch jobs that alert on last success. | Each process's cumulative stream is either a series per invocation (resource carries `service.instance.id`) or several writers to one stream, which "appear to reset the cumulative sum" ([data model, Single-Writer](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/data-model.md)). Collector derivation needs no SDK in the CLI and can change dimensions without a release ([shape] §10). | `v_sig_02` with `CLI_PATHS` set to the repo's short-lived binaries; it also catches .NET `CreateMeterProviderBuilder` and any `opentelemetry_sdk::metrics` import. | SHOULD |
| TEL-SIG-03 | Never use an identifier or free value as a metric dimension. This covers instrument attributes, View-retained attributes, `spanmetrics` `dimensions`, and `count`/`signal_to_metrics` `attributes` keys. On metrics from short-lived processes or derived in the Collector, it also covers resource attributes. Forbidden: run id, attempt, trace or span id, `service.instance.id`, installation id, commit sha, branch, path, URL, digest, host name of ephemeral runners, user, session, timestamp, error message. **Exception:** a long-running service that keeps in-process metrics (TEL-SIG-02) carries `service.instance.id` as a resource attribute, bounded by its instance count. The single-writer rule needs it there. It stays forbidden as an instrument, View or connector dimension. [corr] `TEL-CI-09` is the CI-id special case of this rule. | Measured: one unique `run.id` dimension produced 10,000 series and 222 MB against 168 KB without it (about 1,350x). In the SDK, 80% of counts lost their attribution past the limit ([shape] §6). The cicd conventions call the run entity on metrics "inherently" high-cardinality ([cicd metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/)). | `v_sig_03` over Collector configs matches only `name:`/`key:` list entries under `dimensions:`/`attributes:`. It does not cover SDK Views or Python code. Test-only, the real gate: a smoke test dumps the metric attribute keys and asserts that none is on the list. 0 hits in the fleet; a seeded fixture is required. | MUST |
| TEL-SIG-04 | Document every metric instrument's dimensions with the maximum value count of each. Keep the product of value counts at most 100 by design. Remove attributes before the limit applies (View attribute filter, or do not record them). Treat the SDK's default of 2000 as a backstop, never as the design. | Past the limit, the series count is limit + 1, and the overflow series (`otel.metric.overflow=true`) holds unattributable counts. The limit applies "after attribute filtering" ([metrics SDK](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/sdk.md), Stable). Go and Python switched from unlimited to 2000 in 2026, so older code changed behaviour silently ([shape] §5). | Review: each instrument creation site has a dimensions table, and the reviewer multiplies. Test-only: no datapoint of a smoke run carries `otel.metric.overflow` (query in [shape] §6; check it into the repo before relying on it). | SHOULD |
| TEL-SIG-05 | Configure every `spanmetrics` connector explicitly: `dimensions` as an allow-list, `aggregation_cardinality_limit` (100 to 1000), and `histogram.unit: s`. | The default limit is `0`, meaning no limit, and the default unit is `ms` until the gate `connector.spanmetrics.useSecondAsDefaultMetricsUnit` flips (as of Collector contrib 0.166.0, 2026-12, [README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/spanmetricsconnector/README.md)). Measured: a limit of 100 held 101 series and conserved counts (9,900 in overflow). The unit was observed as `ms` ([shape] §6, §9). | `v_sig_05` over YAML and Markdown/MDX (recipes live in docs): per file, the counts of `aggregation_cardinality_limit` and `unit: s` lines are at least the count of `spanmetrics:` definitions. Residual: a `unit: s` on another component in the same file can mask an `ms` spanmetrics; review multi-connector files. | MUST |
| TEL-SIG-06 | For Collector derivation from short-lived processes, do four things. Set `resource_metrics_key_attributes` on `spanmetrics` to bounded keys (`service.name`, `service.version`). Give every `count`/`signal_to_metrics` attribute a `default_value`. Route all records of one derived metric to one Collector instance (or a load-balancing exporter). Alert when a derived counter stays at zero for 24 h. | `spanmetrics` hashes resource attributes into its cache key, and the README says to filter them "in case changing resource attributes (e.g. process id) are breaking counter metrics". A per-process `service.instance.id` is exactly that case (README only, not measured). A missing attribute without `default_value` drops the record, so a rename zeroes a metric silently. The `count` README says "all telemetry for a given metric/scope must be routed to the same collector instance" ([count README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/countconnector/README.md)). | `v_sig_05` checks `resource_metrics_key_attributes` per `spanmetrics` block. `v_sig_06`: per YAML or Markdown file that defines `count` or `signal_to_metrics`, the `default_value` count is at least the `- key:` count (grimoire `telemetry.md`: 5 keys, 0 defaults). Review: the deployment doc names the topology. | SHOULD |
| TEL-SIG-07 | Durations are `s` as a double, on instruments and on record attributes alike; never mix `ms` with Collector-derived or SDK seconds (MUST, project consistency choice). Units follow UCUM: counts use annotations (`{invocation}`, `{error}`), bytes `By`. The instrument or attribute name carries no unit suffix (`_ms`, `_seconds`): SHOULD, as in the spec ("SHOULD NOT", a unit "may be included when it provides additional meaning"). Exception: an already shipped instrument keeps its declared unit (CS-OBS-22). | Mixing SDK seconds with Collector `ms` puts dashboards off by 1000x, and the API does not validate UCUM. Generic guidance: [semconv metrics](https://opentelemetry.io/docs/specs/semconv/general/metrics/). | `v_sig_07`: part 1 matches instrument creation with an `ms` unit or a unit-suffixed name (tests and benches excluded); part 2 matches `_ms`/`_millis`/`_us`/`_ns` attribute keys in telemetry paths. Each hit is a violation or a CS-OBS-22 exemption. | MUST (seconds); SHOULD (no unit in name) |
| TEL-SIG-08 | Use a constant literal for every span name and event name. Variable parts (digest, URL, id, subcommand) go in attributes. | Interpolated names multiply `spanmetrics` series exactly like an id dimension ([shape] §4, §6). Generic guidance: [libraries](https://opentelemetry.io/docs/concepts/instrumentation/libraries/). Generalises OBS-18 and CS-OBS-20 to every language. | `v_sig_08`: Python f-string, `+`, `%` and `.format(` names; TS/JS template and `+` names in `startSpan`/`startActiveSpan`; Rust `format!` within three lines of any `*span!(`, `tracer.start(` or `span_builder(`. Verified on a seeded fixture (multi-line `info_span!` and `"pull " + digest` both flagged). 0 hits in the fleet. | MUST |
| TEL-SIG-09 | Give every span real start and end timestamps. A span that starts and ends in the same instant, with its duration in an attribute, is wrong. Model a retry as a child attempt span (constant name, attempt number as attribute) when it has its own duration, otherwise as a log event. Never use a span event. | A zero-length span makes the waterfall and every derived duration histogram read zero (inferred, not run, [shape] §11). Span events: see TEL-ATTR-08. | Test-only: every exported test-case span has `end_time - start_time > 0`. The test belongs beside the JUnit exporter (ocx `.github/actions/test-telemetry/`); it does not exist yet. `v_attr_08` covers `add_event`. | SHOULD |

Dropped or routed: process-attribute sensitivity and the never-collected list ([usage] `TEL-PRIV-09`), CI identity attributes ([corr] `TEL-CI-06`), run id off metrics ([corr] `TEL-CI-09`, generalised in TEL-SIG-03). Also dropped: one Schema URL per resource (deferred to the wave-2 schema-evolution dive), library API-only dependency (wave-2 `TEL-LIB`), and vendor-cost citation discipline (low yield, a doc-style matter). No rule ID was dropped in the 2026-12-04 review; `TEL-ATTR-07`, `-09` and `TEL-SIG-01`, `-04`, `-09` have no `v_*` check by design.

### Verification script

Save as `telemetry-lint.sh`. Run it from a repo root under `sh` (not pasted into interactive bash, where `!` triggers history expansion). Set `LIB_PATHS`, `CLI_PATHS` and `REGISTRY_PATHS` per repo. The script was run on 2026-12-04 against ocx, ocx-mirror, grimoire, conventions, grimoire-lore, website and indexbot, and against a seeded fixture.

```sh
#!/bin/sh
# telemetry-lint: run from a repo root with `sh telemetry-lint.sh [check...]`.
# Each check prints offending lines; empty output is a pass. Gate on output, never on exit
# code: xargs exits 123 whenever any grep batch matched nothing, hit or not.
# A zero is only meaningful if the same check prints on the seeded violating fixture.
set -f  # pathspecs below are git globs, not shell globs
Q="[\"']"
LIB_PATHS=${LIB_PATHS:-crates/*/src/*.rs :!crates/*telemetry* :!crates/*_cli/*}  # per repo: library code only
CLI_PATHS=${CLI_PATHS:-crates/*_cli/*.rs crates/*telemetry*/*.rs}               # per repo: short-lived binaries
REGISTRY_PATHS=${REGISTRY_PATHS:-registry/*.y*ml semconv/*.y*ml */model/*.y*ml}  # per repo: Weaver registry
SRC="*.rs *.py *.ts *.js *.go *.cs *.java *.kt"
TEL="*telemetry* *otlp*"
g() { git ls-files -z -- "$@"; }

v_attr_01() {  # registry manifest: exactly one tagged semconv per file, never a branch
  g '*manifest.y*ml' | xargs -0 -r grep -s -c -E 'semantic-conventions.*archive/refs/tags/v[0-9]+\.[0-9]+\.[0-9]+' | grep -v -E ':1$'
  g '*manifest.y*ml' | xargs -0 -r grep -s -n -E 'semantic-conventions.*(refs/heads|/main|branch)'
  g '*.md' ':!.agents' ':!.claude' ':!.opencode' | xargs -0 -r grep -s -n -E '(process|cicd|vcs)\.[a-z_.]+.*(Release Candidate|Development)' | grep -v -E 'semconv 1\.[0-9]+'
}
v_attr_02() {  # library code builds no Resource and sets no service.name
  g $LIB_PATHS | xargs -0 -r grep -s -n -E 'Resource::(new|builder(_empty)?)\(|with_service_name\(|Resource\.(create|Create)\(|resourceFromAttributes|ServiceName\(|"service\.name"'
}
v_attr_03() {  # invocation id never derived from installation, machine or host
  g $SRC | xargs -0 -r grep -s -n -E 'instance\.id[^;]*(machine|host|installation)|(machine|host|installation)[^;]*instance\.id'
}
v_attr_04() {  # registry defines nothing in otel/semconv namespaces, and no bare app prefix
  g $REGISTRY_PATHS | xargs -0 -r grep -s -n -E '(id|key): *(otel|process|service|cicd|vcs|host|ocx|grim)\.'
}
v_attr_05() {  # stale or near-synonym names in telemetry code
  g $TEL ':!*.md' ':!*.mdx' | xargs -0 -r grep -s -n -E '(^|[^A-Za-z0-9_.])(process\.parent\.pid|process\.arch([^a-z_]|$)|(ocx|grim)\.(ci\.run_id|ci\.job|git\.(sha|branch)))|"ci\.run_url"|(^|[^.A-Za-z_])deployment\.environment([^.A-Za-z_]|$)' | grep -v -E 'github\.event\.'
}
v_attr_06() {  # Weaver step exists with a JSON report, and the Weaver exporter disables compression
  test -n "$(g '.github/*' | xargs -0 -r grep -s -l -E 'registry live-check.*(--format json|--fail-on)')" || echo "no weaver live-check step"
  g '*collector*.y*ml' | xargs -0 -r grep -s -n -B6 -E 'compression: *none' | grep -E 'endpoint:.*(4317|weaver)' >/dev/null || [ -z "$(g '*collector*.y*ml')" ] || echo "no compression: none near a Weaver endpoint"
}
v_attr_08() {  # error.message, span-event API, and dynamic error.type
  g $SRC | xargs -0 -r grep -s -n -E "${Q}error\.message${Q}|record_exception|RecordException|recordException|\.AddEvent\(|add_event\("
  g $SRC | xargs -0 -r grep -s -n -E "error\.type${Q}?[^#]*(format!|[\$]\"|[^A-Za-z0-9_]f\"|\.format\(|\" *\+ )"
}
v_attr_09() {  # semconv opt-in env vars only in deployment config
  g ':!external' | xargs -0 -r grep -s -n 'OTEL_SEMCONV_'
}
v_sig_02() {  # no in-process metric pipeline in short-lived binaries
  g $CLI_PATHS | xargs -0 -r grep -s -n -E 'SdkMeterProvider|MeterProvider(Builder)?[(:]|PeriodicExportingMetricReader|PeriodicReader|CreateMeterProviderBuilder|opentelemetry_sdk::metrics'
}
v_sig_03() {  # id-like keys in Collector dimension/attribute lists
  g '*collector*.y*ml' '*otel*.y*ml' | xargs -0 -r grep -s -n -E -A8 '(dimensions|attributes):' | grep -E '(name|key): *"?[A-Za-z0-9_.]*(run[._]?id|attempt|[._]sha|digest|session|instance\.id|installation|user\.|[._]url|[._]path)'
}
v_sig_05() {  # every spanmetrics block has a limit, unit s and resource key attributes (per-file counts)
  for f in $(g '*.y*ml' '*.md' '*.mdx' | xargs -0 -r grep -s -l -E '^ *spanmetrics(/[A-Za-z0-9_-]+)? *:'); do
    n=$(grep -c -E '^ *spanmetrics(/[A-Za-z0-9_-]+)? *:' "$f")
    [ "$(grep -c aggregation_cardinality_limit "$f")" -ge "$n" ] || echo "$f: spanmetrics without aggregation_cardinality_limit"
    [ "$(grep -c -E '^ *unit: *s *$' "$f")" -ge "$n" ] || echo "$f: spanmetrics without unit: s"
    [ "$(grep -c resource_metrics_key_attributes "$f")" -ge "$n" ] || echo "$f: spanmetrics without resource_metrics_key_attributes"
  done
}
v_sig_06() {  # every count/signal_to_metrics attribute has a default_value (per-file counts)
  for f in $(g '*.y*ml' '*.md' '*.mdx' | xargs -0 -r grep -s -l -E 'signal_to_metrics|^ *count(/[A-Za-z0-9_-]+)? *:'); do
    [ "$(grep -c default_value "$f")" -ge "$(grep -c -E '^ *- key:' "$f")" ] || echo "$f: - key: without default_value"
  done
}
v_sig_07() {  # ms-style units on instruments and on telemetry attribute keys
  g $SRC ':!*test*' ':!*bench*' | xargs -0 -r grep -s -n -E '(histogram|counter|gauge|create_[a-z_]+)\(.*"[a-z0-9_.]*(_ms|_seconds|_milliseconds)"|with_unit\("(ms|us|ns|milliseconds)"\)|unit *[=:] *"(ms|us|ns|milliseconds)"'
  g $TEL ':!*.md' ':!*.mdx' | xargs -0 -r grep -s -n -E "${Q}[a-z0-9_.]+(_ms|_millis|_milliseconds|_us|_ns)${Q}"
}
v_sig_08() {  # interpolated span names
  g '*.py' | xargs -0 -r grep -s -n -E "start_(as_current_)?span\((f${Q}|[^)]*(\+ |%|\.format\())"
  g '*.ts' '*.js' | xargs -0 -r grep -s -n -E 'start(Active)?Span\((`|[^)]*\+ )'
  g '*.rs' | xargs -0 -r grep -s -n -A3 -E '_span!\(|[^_a-z]span!\(|tracer\.start\(|span_builder\(' | grep -E 'format!'
}
v_obs_12() {  # every non-inherited opentelemetry dep is =-pinned with default-features = false
  g '*Cargo.toml' | xargs -0 -r grep -s -n -E '^opentelemetry' | grep -v -E 'workspace *= *true' | grep -v -E 'version *= *"=[0-9]+\.[0-9]+\.[0-9]+".*default-features *= *false'
}
v_obs_13() {  # locator, not a gate: every hit is reviewed for the crash-consent read
  g '*.rs' | xargs -0 -r grep -s -n -E 'human_panic|sentry|panic::set_hook'
}
v_obs_22() {  # URL in a span name
  g '*.rs' | xargs -0 -r grep -s -n -E '_?span!\((Level::[A-Z]+, *)?("[^"]*(url|uri)[^"]*"|&?format!\([^)]*(url|uri))'
}

GATES="v_attr_01 v_attr_02 v_attr_03 v_attr_04 v_attr_05 v_attr_06 v_attr_08 v_attr_09 v_sig_02 v_sig_03 v_sig_05 v_sig_06 v_sig_07 v_sig_08 v_obs_12 v_obs_22"
rc=0
for c in ${*:-$GATES}; do
  out=$($c)
  [ -z "$out" ] || { printf '== %s\n%s\n' "$c" "$out"; rc=1; }
done
exit $rc
```

### Dated facts

| Fact | Value | URL | Source date |
|---|---|---|---|
| Semconv release pinned | 1.45.0 | https://github.com/open-telemetry/semantic-conventions/releases | 2026-11-02 |
| `service.*` (name, namespace, instance.id, version), `telemetry.sdk.*`, `error.type` | Stable | https://opentelemetry.io/docs/specs/semconv/registry/attributes/service/ | 1.45.0, read 2026-12-04 |
| `service.instance.id` generation | random UUID v1 or v4 recommended; v5 from an inherent id allowed | https://raw.githubusercontent.com/open-telemetry/semantic-conventions/v1.45.0/model/service/registry.yaml | 1.45.0, read 2026-12-04 |
| `deployment.environment.name` | Stable since 1.41.0 | https://github.com/open-telemetry/semantic-conventions/releases | 2026-04-28 |
| `process.*`, `cicd.*`, `vcs.*` | Release Candidate: process attributes since 1.42.0 (process metrics and entity 1.43.0, namespace 1.44.0); `cicd.*`, `vcs.*` since 1.43.0. No attempt attribute | https://github.com/open-telemetry/semantic-conventions/releases | 2026-06-12 / 2026-07-03 / 2026-08-04, read 2026-12-04 |
| CLI spans convention | Development; propagation TODO, issue 1612 open since 2024-11-25 | https://github.com/open-telemetry/semantic-conventions/issues/1612 | read 2026-12-04 |
| `error.message` | Deprecated in 1.40.0 | https://opentelemetry.io/docs/specs/semconv/registry/attributes/error/ | 2026-02-19 |
| Span Event API (`AddEvent`, `RecordException`) | Announced, to be deprecated (OTEP 4430); trace API spec not yet changed; no removal date | https://opentelemetry.io/blog/2026/deprecating-span-events/ | 2026-03-17; spec read 2026-12-04 |
| `service.peer.name` | Introduced 1.39.0, deprecated 1.45.0 for `server.service.*`/`client.service.*` | https://github.com/open-telemetry/semantic-conventions/releases | 2026-11-02 |
| Metrics SDK cardinality default | 2000 per instrument, overflow `otel.metric.overflow=true` | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/sdk.md | spec v1.63.0, 2026-11-23 |
| Go SDK default limit | 2000 since v1.44.0 (breaking) | https://github.com/open-telemetry/opentelemetry-go/releases/tag/v1.44.0 | 2026-05-27 |
| Python SDK default limit | 2000 since 1.45.2 | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md | 2026-10-29 |
| .NET and JS default-limit versions | UNVERIFIED headings (1.10.0-rc.1, 1.29.0) | [shape] §5 | 2026-12 |
| `spanmetrics` defaults | `aggregation_cardinality_limit: 0` (unlimited), `histogram.unit: ms`, flush 60 s; alpha | https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/spanmetricsconnector/README.md | contrib 0.166.0, 2026-11-24 |
| `count`, `signal_to_metrics` | alpha; no cardinality limit documented | https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/countconnector/README.md | 2026-12-04 |
| Weaver | 0.29.0, `--fail-on violation` default (upstream). Measured locally on 0.29.0, not in upstream docs: gRPC live-check rejects gzip and passes with 0 entities; `definition/2` "not yet stable" warning in `registry check` output | https://github.com/open-telemetry/weaver/blob/main/docs/usage.md; scratch `telemetry-schema/scratch/attribute-vocabulary/` (`check.out`, [vocab] §10) | 2026-12-03 |

## Applied to the fleet

The fleet is read-only. Every row is a finding for the owner. Hit lists below come from the verification script run on 2026-12-04.

| Rule | Status | Evidence |
|---|---|---|
| TEL-ATTR-02 | satisfied | ocx sets `service.name`/`service.version` (`ocx_telemetry/src/resource.rs:68-90`). The JUnit exporter uses `ocx-tests` and the BEP converter its own name ([fleet] §4). `v_attr_02` with default `LIB_PATHS`: 0 hits in ocx and grimoire. |
| TEL-ATTR-03 | **violated** (no invocation id) | Neither ocx nor grim exports a per-process id. ocx exports its install id as `sh.ocx.installation.id` (`ocx_telemetry/src/resource.rs:76`) and joins records by `RESOURCE_JOIN_KEYS = [process.pid, process.parent.pid, host.name, os.type, process.arch]` (`ocx/crates/ocx_telemetry/src/keys.rs:22`): reused pids, plus `host.name`, which [usage] asks to drop. A stale doc comment (`ocx_store/src/file_structure/state_store.rs:491`) claims the installation id is reported as `service.instance.id`; the code does not do that, and `v_attr_03` flags the comment. grim has "no run id" ([fleet] §4). The catalog's OBS-23 SHOULD is also unmet. |
| TEL-ATTR-04 | ocx satisfied; grim and CI exporters **violated** | ocx uses `sh.ocx.*`. grim uses `grim.installation.id`, `grim.command.*`, `grim.ci`, `grim.scope`, `grim.clients` (`grimoire/src/telemetry/payload.rs:25,31-42`). The JUnit exporter uses `ocx.suite`, `ocx.source`, `ocx.os` (`ocx/.github/actions/test-telemetry/action.yml:125-132`). |
| TEL-ATTR-05 | **violated** (5 names) | `v_attr_05`: ocx 17 lines, ocx-mirror 8, grimoire 4 (all exempt passthrough tests). `process.parent.pid` and `process.arch` at `keys.rs:9,15` and `ocx_package_manager/src/record/environment.rs:33,35,126`. Weaver: "does not exist in the registry" ([vocab] §10). `ocx.git.sha`, `ocx.git.branch`, `ocx.ci.run_id`, `ocx.ci.job` (JUnit `action.yml:128-131`, `telemetry.taskfile.yml:97`; same in ocx-mirror). `ci.run_url` (`scripts/bep_to_otlp.py:687`, ocx-mirror `:568`). |
| TEL-ATTR-06 | new commitment | No registry and no Weaver step exist in any fleet repo (`v_attr_06`: "no weaver live-check step" everywhere). |
| TEL-ATTR-07 | not applicable yet | No product binary exports spans ([fleet] §4). It becomes binding if the owner opens the pipeline-tracing mode ([corr] owner decision 1b). |
| TEL-ATTR-08 | partial | ocx's `sh.ocx.command` carries `error.type` and `process.exit.code` ([fleet] §4). Whether its value set is closed was not audited. `v_attr_08`: 0 hits in all seven trees. |
| TEL-SIG-01 | satisfied | One hand-built OTLP log request per command in both CLIs, no spans exported ([fleet] §2 N1-N2, §4). |
| TEL-SIG-02 | satisfied | No OTLP metrics from product binaries ([fleet] §2). grim documents Collector derivation (`grimoire/docs/src/content/docs/telemetry.md:442-505`). `v_sig_02`: 0 hits. |
| TEL-SIG-06 | **violated** | `v_sig_06` flags `grimoire/docs/src/content/docs/telemetry.md`: 5 `- key:` lines, 0 `default_value` (recipe lists `- key: grim.command.name`, lines 465-487). A record missing the key is not counted. |
| TEL-SIG-07 | ocx and grim CLIs satisfied; JUnit and BEP **violated** | ocx: seconds as double ([fleet] §4). grim: `grim.invocation.duration` in seconds (`telemetry.md:482-490`). JUnit: `tests.case.duration` in ms ([fleet] §4; set by the exporter, not by repo code, so no grep sees it). BEP: `bazel.duration_ms` (`scripts/bep_to_otlp.py:646`, ocx-mirror `:524`), found by `v_sig_07`. |
| TEL-SIG-09 | **violated** | JUnit test spans are created and ended in the same instant, with the duration in an attribute ([fleet] §4, `subsystem-ci.md:162`). |
| TEL-SIG-03/04/05 | not applicable yet | The fleet emits no SDK metrics and runs no `spanmetrics`. grim's recipe uses `signal_to_metrics`, and its derived dimensions are bounded (command name, `error.type`, artifact kind and action). `v_sig_03`, `v_sig_05`: 0 hits. |

### Catalog rows: exact replacement wording

Inside these rows, `\|` is Markdown table escaping. The shell form of each command is the named `v_*` check in the verification script.

**OBS-12** (`skills/rust-quality-reference/docs-and-tracing.md:133`). The gate half is [rust] §10's decision. The signal half is this group's.

```text
| OBS-12 | An `opentelemetry*` dependency in a short-lived CLI is admitted only through a gate: every `opentelemetry*` crate pinned `=X.Y.Z` with `default-features = false` and a manifest test that rejects anything else; a measured exit bound (exporter timeout and shutdown budget, retries off, no `force_flush`, no `SimpleSpanProcessor`); an ADR naming the reason (custom transport or span export); and a test proving exit within budget against a black-hole endpoint. The CLI exports one signal per invocation, one log record without an SDK trace pipeline or one root span with one, never both (`TEL-SIG-01`), and builds no in-process `SdkMeterProvider`: counts and durations are derived in the Collector (`TEL-SIG-02`). This governs crates, not semantic-convention names, which OBS-20 requires. | `git ls-files -z '*Cargo.toml' \| xargs -0 -r grep -s -n -E '^opentelemetry' \| grep -v -E 'workspace *= *true' \| grep -v -E 'version *= *"=[0-9]+\.[0-9]+\.[0-9]+".*default-features *= *false'` prints nothing (crates inheriting `workspace = true` are checked at the workspace root); the ADR link is a review check; `v_sig_02` prints nothing in CLI crates | MUST |
```

**OBS-13** (`:134`). Consistent with [usage] `TEL-PRIV-12`.

```text
| OBS-13 | Panic handling makes zero network calls by default (`human_panic::setup_panic!()` writes a local report). Remote crash reporting sits behind its own consent switch (`TEL-PRIV-12`): usage consent never implies it, and `DO_NOT_TRACK` and the usage opt-out override it. A crash record is a log record with `exception.type`, own-code frames with remapped paths (`--remap-path-prefix`), version, OS and arch; it never carries `exception.message`, the panic payload, arguments or environment (`TEL-ATTR-08`). | `git ls-files -z '*.rs' \| xargs -0 -r grep -s -n -E 'human_panic\|sentry\|panic::set_hook'` locates every reporter init; review: each sits behind the crash-consent read, never unconditional in `main`. Test-only: a panic with planted canaries exports none | MUST |
```

**OBS-22** (`:172`). Keeps the redactor for local text ([usage]) and takes [rust]'s widening to `url.full` and bridged log bodies.

```text
| OBS-22 | Any URL recorded as a local field, log line, error message, bridged log body or an operator's own `url.full` span attribute passes a redaction function stripping `user:pass@` userinfo and signed-URL parameters (`X-Amz-Signature`, `X-Amz-Credential`, `AWSAccessKeyId`, `sig`, `Signature`), key names preserved. Never `%url` on a raw `Url`. A URL never appears in a span name, in `error.type` or as a metric dimension (`TEL-SIG-03`, `TEL-SIG-08`), and exported usage attributes are an allow-list, not a redacted free set (`TEL-PRIV-07`). | The redactor exists and has a unit test; every `url` at a `fields(`/`#[instrument]` site goes through it; `git ls-files -z '*.rs' \| xargs -0 -r grep -s -n -E '_?span!\((Level::[A-Z]+, *)?("[^"]*(url\|uri)[^"]*"\|&?format!\([^)]*(url\|uri))'` prints nothing (matches the name argument only, not a `url = ` field) | MUST |
```

**OBS-23** (`:173`):

```text
| OBS-23 | One invocation id per process: a random UUID v4 generated at startup, exported as the resource attribute `service.instance.id` (`TEL-ATTR-03`) and shown as `run_id` in bug-report output. Never derive it from the installation id, machine, host or user; never substitute the trace id, which every step of one CI attempt shares (`TEL-CORR-02`); never use it as a metric dimension (`TEL-SIG-03`). The root span's parent follows `TEL-CORR-02`. A registry-returned request ID is a different identifier: logged at `debug` under its own field name, labelled as the registry's, never merged into the invocation id. | `git ls-files -z '*.rs' \| xargs -0 -r grep -s -n -E 'instance\.id[^;]*(machine\|host\|installation)\|(machine\|host\|installation)[^;]*instance\.id'` prints nothing; review: the resource file calls `Uuid::new_v4`. Test-only: two runs give two distinct v4 values; bug-report output and the exported resource carry the same value | SHOULD |
```

Flagged, not asked: **OBS-17** names root spans per subcommand (`grim_add`, `ocx_install`), which conflicts with TEL-ATTR-07's `{process.executable.name}`. For exported spans, amend it to "name the root span after the executable; the subcommand is the `<reverse-domain>.command.name` attribute". **OBS-20** stays. TEL-ATTR-06 gives it the mechanical check it lacked ([vocab] §11).

## AI-agent failure modes

Ranked by judgement from the two dives' agent tables, weighted by the fleet violations above. No frequency measurement exists.

1. **Stale or invented names.** Forms: `process.arch`, `process.parent.pid`, `deployment.environment`, `error.message`, `cicd.pipeline.run.attempt`; treating RC as Stable. Mechanism: training data predates the 2026 renames, and the agent extrapolates from neighbouring names. Check: `v_attr_05`, and Weaver live-check (`missing_attribute`, `not_stable`).
2. **Unbounded values in aggregating positions.** Forms: `run.id`/`user.id`/sha on a counter, `format!` or f-string span names, the error message as `error.type`, `service.instance.id` kept on metric resources of short-lived processes. Mechanism: "more context is useful", and nothing fails in dev. Check: `v_sig_03`, `v_sig_08`, plus the overflow query over a smoke run.
3. **Trusting defaults and green checks.** Forms: `spanmetrics` left unlimited and in `ms`; believing SDKs are unlimited or that overflow drops data; Weaver passing on zero input behind a gzip exporter; a lint that exits 0 because it scanned no files. Mechanism: defaults look intentional, and a green check looks like a checked one. Check: `v_sig_05`, TEL-ATTR-06's entity-count assertion, and seeded fixtures for every gate.
4. **Over-instrumentation and duplicate signals.** Forms: a span plus a log record per invocation, wrapping every function in a span, an in-process `MeterProvider` in a 200 ms CLI, `AddEvent` for retries, zero-length spans with a duration attribute. Mechanism: each piece looks reasonable alone. Check: TEL-SIG-01 smoke count, `v_sig_02`, `v_attr_08`, TEL-SIG-09 test.
5. **Identity confusion.** Forms: `service.name` per command or CI step; `service.instance.id` as machine or install id; the trace id as invocation id; a bare `ocx.`/`grim.` prefix. Mechanism: the names suggest the wrong meaning ("instance", "application name"). Check: `v_attr_02`, `v_attr_03`, TEL-ATTR-03 test, plus the TEL-ATTR-04 Rego policy.

## Open questions

### Needs an owner decision

1. **grim's reverse domain.** No domain is visible in `grimoire/Cargo.toml` (repository `github.com/grimoire-rs/grimoire`). Pick a domain the grimoire project controls. A fallback is `sh.ocx.grim.*`, if one registry for both families on `otel.ocx.sh` is acceptable. Until then grim's `grim.*` keys violate TEL-ATTR-04.
2. **Approve the fleet rename list** ([vocab] §11): `process.arch` to `host.arch`; `process.parent.pid` to `process.parent_pid`; the JUnit and BEP `ocx.ci.*`, `ocx.git.*`, `ci.run_url` keys to `cicd.*`/`vcs.*`; `ocx.suite`/`ocx.source` to `sh.ocx.*`; BEP `bazel.duration_ms` to a seconds attribute. Each goes through the TEL-ATTR-09 dual-emit window (`RESOURCE_JOIN_KEYS` must carry both spellings meanwhile). The attempt key follows [corr] `TEL-CI-06` (`<reverse-domain>.ci.run.attempt`), not [vocab]'s `sh.ocx.ci.run_attempt`.
3. **Add `service.instance.id` to both CLIs and retire the pid-plus-host join** (TEL-ATTR-03). Together with [usage] owner decision 1 this removes `host.name` from the join. Fix the stale `state_store.rs:491` comment in the same change.
4. **Adopt the OBS-12, OBS-13, OBS-22, OBS-23 rows above**, and the OBS-17 span-name amendment.
5. **Adopt a Weaver registry and CI gate** for ocx and grim (TEL-ATTR-06). Weaver is pre-1.0 and costs about 13 s per run plus a pinned binary.
6. **Keep the span-event ban at MUST ahead of the spec** (TEL-ATTR-08), or drop that clause to SHOULD until the trace API spec carries the deprecation.
7. **Ship `telemetry-lint.sh` and its seeded fixture** in each repo (paths per repo: `LIB_PATHS`, `CLI_PATHS`, `REGISTRY_PATHS`).

### Deserves another research round

- **schema-evolution-and-time (wave 2, IDs TEL-ATTR-20..29, TEL-SIG-20..29).** It must answer:
  - the dual-emit window for project attributes, with real `weaver registry diff` output (not run in [vocab]);
  - whether mixing Schema URLs across detectors breaks a merge in practice;
  - clock skew across CI machines, and how to rebuild JUnit span timestamps (TEL-SIG-09);
  - exemplars linking a metric to a trace without an id dimension;
  - which HTTP-client and process metrics are Stable enough to chart;
  - whether TEL-ATTR-09 can rise from CONSIDER.
- **collector-and-backends (wave 2).**
  - The `count` connector: its README says stateful and single-instance, but the experiment saw one datapoint per batch ([shape] §6 finding 5). Settle which is true at 0.166.0.
  - Measure `spanmetrics` with per-process `service.instance.id`, with and without `resource_metrics_key_attributes`.
  - Check whether Prometheus's OTLP path promotes `service.instance.id` to the `instance` label (bears on the TEL-SIG-03 long-running exception).
  - Track the `spanmetrics` `s` default flip.
  - Reproduce the Weaver gzip false pass on a newer Weaver, and file or find an upstream issue.
- **metric-sets (analysis).** Temporality for the in-process metrics TEL-SIG-02 still allows (services, batch jobs), and delta versus cumulative at the backend.
- **signal-shape, unmeasured.** Query time and memory cost of the three paths; the .NET and JS default-limit release versions (UNVERIFIED); the KubeCon EU 2026 capping talk (unread).
- **verification coverage.** SDK View attribute filters (TEL-SIG-03), YAML-aware parsing for TEL-SIG-05/06 instead of per-file counts, and a JUnit span-duration test (TEL-SIG-09).
- **desktop-and-agent (wave 2).** GenAI semconv names in their new repository, before any AI-agent span rule.

## Sub-artifacts

- [telemetry-schema/attribute-vocabulary.md](telemetry-schema/attribute-vocabulary.md): stability map 1.39 to 1.45, resource set per use case, `service.instance.id`, safe `process.*`, CLI span shape, `cicd.*`/`vcs.*`, namespace rule, error recording, rename mechanics, the Weaver experiment, the fleet rename list.
- [telemetry-schema/signal-shape-and-cardinality.md](telemetry-schema/signal-shape-and-cardinality.md): wide events versus pillars, the signal table per use case, SDK cardinality limits per language, the 10,000-event three-path experiment, enforcement layers, units, Collector derivation.
- [telemetry-schema/scratch/attribute-vocabulary/](telemetry-schema/scratch/attribute-vocabulary/): Weaver registry, Rego naming policy, `toycli.py`, collector config, live-check outputs and exit codes.
- [telemetry-schema/scratch/signal-shape-and-cardinality/](telemetry-schema/scratch/signal-shape-and-cardinality/): `gen.py`, `collector.yaml`, `analyze.py`, `q.py`, `q.log`, `run.sh`.

## Key sources

- https://opentelemetry.io/docs/specs/semconv/general/naming/ (reverse domain, `otel.*` reserved, allowed characters)
- https://raw.githubusercontent.com/open-telemetry/semantic-conventions/v1.45.0/model/service/registry.yaml (`service.instance.id` uniqueness and UUID v1/v4 guidance)
- https://opentelemetry.io/docs/specs/semconv/cli/cli-spans/ (CLI span name, kind, exit-code error rule; Development)
- https://github.com/open-telemetry/semantic-conventions/issues/1612 (CLI propagation gap)
- https://opentelemetry.io/docs/specs/semconv/general/recording-errors/ (status, `error.type`, exceptions as logs)
- https://opentelemetry.io/docs/specs/semconv/registry/attributes/error/ (`error.message` deprecated)
- https://opentelemetry.io/blog/2026/deprecating-span-events/ (span-event API deprecation announced, 2026-03-17)
- https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/trace/api.md (`AddEvent`, `RecordException`: not yet marked deprecated, read 2026-12-04)
- https://opentelemetry.io/docs/specs/semconv/registry/attributes/process/ (process names, RC)
- https://opentelemetry.io/docs/specs/semconv/general/metrics/ (units: UCUM, `s` for durations, unit SHOULD NOT be in the name)
- https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/sdk.md (cardinality limit 2000, overflow)
- https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/data-model.md (single-writer, overlapping cumulative streams)
- https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ (run entity kept off metrics)
- https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/spanmetricsconnector/README.md (limit 0, unit `ms`, resource key attributes)
- https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/countconnector/README.md (single-instance routing, `default_value`)
- https://github.com/open-telemetry/weaver/blob/main/docs/usage.md (registry check, live-check, `--fail-on`)
- https://prometheus.io/docs/practices/instrumentation/ (label budgets, batch-job last success)

## Review log (2026-12-04)

Adversarial review of the ruleset. Each finding was re-checked (issue API, raw spec and model files, release notes, a run of the verification script over seven fleet trees and a seeded fixture) before acting.

| Rule | Finding | Action |
|---|---|---|
| Dated facts: CLI spans | Issue 1612 date wrong | Fixed: created 2024-11-25 (confirmed via GitHub API), still open. |
| TEL-ATTR-08 + Dated fact "Span Event API" | Deprecation overstated; blog uses future tense | Fixed: fact reads "announced, to be deprecated"; trace API spec confirmed unchanged; blog dated 2026-03-17. Clause kept MUST, labelled project choice ahead of spec; owner decision 6 added. |
| TEL-SIG-07 | MUST stronger than spec | Downgraded: no-unit-in-name is SHOULD (spec "SHOULD NOT" confirmed); MUST kept only for seconds consistency. |
| TEL-ATTR-03 rationale | Spec says v1 or v4, not v4 | Fixed: rationale quotes v1 or v4 (confirmed in v1.45.0 model); v4 mandated because v1 embeds MAC and time. |
| TEL-SIG-03 vs SIG-02/ATTR-03 | Bans `service.instance.id` for long-running services SIG-02 allows | Fixed: resource-attribute clause scoped to short-lived and Collector-derived metrics; long-running exception added. |
| TEL-ATTR-06 + Dated fact "Weaver" | gzip and `definition/2` claims not in upstream docs | Fixed: marked "measured locally on 0.29.0", cites scratch `check.out` and [vocab] §10 quoting the gRPC error; reproduction added to research round. |
| Dated facts: process/cicd/vcs | RC versions imprecise | Fixed: process attributes 1.42.0, metrics and entity 1.43.0, namespace 1.44.0; cicd and vcs 1.43.0 (release notes confirmed). |
| TEL-ATTR-04 | MUST needs spec-vs-project flag | Fixed: Rule column says "Stricter than spec (project decision)"; Verdict 2 too. |
| Generic common knowledge | SIG-07/08/09 rationale is generic | Fixed: rationale cut to the fleet-specific failure plus a one-line pointer. |
| ALL (dialect) | `\|` breaks when copied; exit code 123 meaningless; empty set passes | Fixed: commands moved to a fenced script; gate on output; `-s` everywhere; seeded-fixture requirement stated; catalog rows note `\|` is table escaping. |
| TEL-ATTR-05 | Over-matches compliant and non-telemetry names | Fixed: reviewer's anchored pattern, scoped to `*telemetry*`/`*otlp*`; passthrough tests exempted. Re-run: ocx 17, ocx-mirror 8, grimoire 4 lines, all real or exempt. |
| TEL-ATTR-08 | `error.message` hits accessors; `f"` matches `"if"` | Fixed: quoted-key match, tightened `error.type` pattern, `AddException` dropped; seeded fixture confirms `"if"` not flagged and `f"bad {x}"` flagged. |
| TEL-SIG-03 | `-A8` stream matches unrelated keys | Fixed: reviewer's collector-scoped, list-entry-only command; smoke test named as the real gate. |
| TEL-SIG-05 / SIG-06 | YAML-only scan misses the only recipe (Markdown); `-L` passes on any mention | Fixed: Markdown/MDX included; per-file block counts. `v_sig_06` now flags grimoire `telemetry.md` (5 keys, 0 defaults). |
| TEL-SIG-07 (noise) | 99 hits, unanchored, no instrument scoping | Fixed: instrument-creation pattern with test/bench excluded plus telemetry attribute keys; re-run finds one real violation per repo (`bazel.duration_ms`), added to the fleet table. |
| TEL-SIG-08 | Misses `+`, `.format`, multi-line `format!`, `startActiveSpan` | Fixed: reviewer's commands; seeded fixture confirms multi-line Rust and `"pull " + digest` flagged. |
| TEL-ATTR-04 (command) | Scans all YAML, `id:` only, vendored subset hit | Fixed: `REGISTRY_PATHS` scope, `id\|key`, bare `ocx.`/`grim.` prefix added; vendored subset stays out of scope. |
| TEL-ATTR-09 | Submodule gitlinks print "Is a directory" | Fixed: `:!external` pathspec and `-s`; `rename_attributes` review check added; weaver diff stays, rule stays CONSIDER. |
| TEL-ATTR-02 | Whole-repo noise; missing spellings | Fixed: `LIB_PATHS` pathspec, Rust/Python/.NET spellings added, `jq` command written out; app `builder_empty()` excluded by scope. |
| TEL-ATTR-03 (command) | Cannot tell compliant from violating; ocx comment contradicts fleet row | Fixed: negative grep `v_attr_03` plus positive review. Re-checked ocx: the install id is exported as `sh.ocx.installation.id` (`resource.rs:76`), so the comment is stale and the violation stands; noted in fleet row. |
| TEL-ATTR-01 | Dead on fleet; "never main" and "exactly one" not asserted | Fixed: count-equals-1 and branch-negative checks plus rule-line check (research dirs excluded after it hit 20+ research notes). Still vacuous until a manifest exists; stated in the row. |
| TEL-ATTR-06 (command) | Dead; cannot tie `compression: none` to the Weaver exporter | Fixed: step check plus `-B6` endpoint proximity check; zero-input CI self-test added. |
| TEL-SIG-02 | Whole-repo scope; misses .NET and Rust spellings | Fixed: `CLI_PATHS` pathspec and widened pattern. |
| OBS-22 / TEL-SIG-09 | URL grep matches the field, not the name; SIG-09 no command | Fixed OBS-22: name-argument-only pattern, fixture confirms field not flagged and `"get {url}"` flagged. SIG-09 kept test-only with its intended path named. |
| OBS-12 | `=`-pin check fails on `workspace = true` inheritors | Fixed: reviewer's command (skip inheritors, require `=X.Y.Z` and `default-features = false`); 0 hits in ocx and grimoire. ADR link stays a review check. |
| No checkable verification | Several rules rely on reading or tests | Fixed for OBS-13 (locator grep), OBS-23 (ATTR-03 negative grep), SIG-01 (doc marker grep). Partly rejected for SIG-04: a "table row exists" grep cannot check that the product is at most 100, so it stays review plus test-only. ATTR-07, SIG-09 marked test-only. |
