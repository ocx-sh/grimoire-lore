---
title: "Telemetry schema: attribute vocabulary, resource identity, signal shape and cardinality (consolidated)"
topic: telemetry-schema
model: claude-opus-5-5
consolidates:
  - .agents/research/telemetry-schema/attribute-vocabulary.md
  - .agents/research/telemetry-schema/signal-shape-and-cardinality.md
  - .agents/research/telemetry-schema/schema-evolution-and-time.md (wave 2; Spot-check corrections applied)
  - .agents/research/telemetry-schema/scratch/schema-evolution-and-time/ (toy registries v1-v3, Weaver check/diff/live-check outputs)
  - .agents/research/telemetry-schema/scratch/attribute-vocabulary/ (Weaver registry, policies, live-check outputs)
  - .agents/research/telemetry-schema/scratch/signal-shape-and-cardinality/ (collector.yaml, gen.py, q.log)
  - .agents/research/telemetry-audit/fleet-inventory.md
  - .agents/research/telemetry-audit/catalog-inventory.md
  - .agents/research/telemetry-audit/invocation-chains.md
  - .agents/research/telemetry-languages/lang-rust.md (OBS-12, OBS-22, OBS-23 decisions only)
  - .agents/research/telemetry-correlation.md and .agents/research/telemetry-usage.md (landed; referenced, not restated)
date: 2026-12-04
revised: 2026-12-04 (adversarial review, see Review log); 2026-12-04 second review of the enforced ruleset (see the last Review log); 2026-12-04 wave-2 revision (schema evolution, time, exemplars; see Revision log)
---

# Telemetry schema

ID families from the map ([topic map, "ID prefixes"](telemetry-topic-map.md)):
`TEL-ATTR-*` (vocabulary, naming, resource identity, error recording) and
`TEL-SIG-*` (signal choice, cardinality, units, derived metrics). The wave-2
dive `schema-evolution-and-time` added `TEL-ATTR-20..22`, `TEL-SIG-20` and
the new family `TEL-TIME-*` (clocks and timestamps); IDs 01..09 kept their
numbers. Shorthands: [evo] =
[schema-evolution-and-time](telemetry-schema/schema-evolution-and-time.md), [vocab] =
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
   - no new `RecordException` or `AddEvent` calls (SHOULD, ahead of the spec). The span-event API is *announced* for deprecation ([blog](https://opentelemetry.io/blog/2026/deprecating-span-events/), front matter `date: 2026-03-17`, OTEP 4430), but the trace API spec does not mark it deprecated as of 2026-12-04. An announcement alone does not carry a MUST; the clause rises to MUST when the trace API spec marks the methods deprecated.

   CS-OBS-21's fixed status template deviates from the spec's "description SHOULD be the exception message". The deviation is kept, because 1.40.0 flags `exception.message` as sensitive.
9. **A name, once exported, is never deleted, retyped or hard-renamed. TEL-ATTR-09 rises from CONSIDER to MUST.**
   - Rename = registry `deprecated` plus `renamed_to`, dual emit, every query on `coalesce(new, old)`.
   - The window ends on a condition, not a date: a grep finds no reader of the old name alone. The `coalesce` stays while the oldest supported client still emits the old name. A CLI fleet's old binaries keep sending old names however long the new release dual-emits, so the six-month figure answered the wrong question.
   - Never lean on schema files or the Collector `schema` processor. The spec carries a moratorium on relying on schema transformations, and the processor is Alpha and hard-renames by default ([evo] §2, §4).
   - Weaver's `check --baseline-registry` exits 0 on a deleted attribute and on a type change, and `diff` omits the type change. Measured on 0.29.0 ([evo] §5, re-run here). The project gate is `v_attr_21`, not Weaver's verdict.
10. **Usage-event schema version: one integer `<reverse-domain>.schema.version`, CONSIDER.** The dive proposed a bare `schema_version`. That breaks TEL-ATTR-04, so the key takes the prefix. No fetched source shows a CLI usage schema with a version, so the rule stays CONSIDER.
11. **Time.**
    - Durations come from a monotonic clock (SHOULD; generic practice, kept for its per-language trap table and lint scope).
    - A converter takes every timestamp from its source record (MUST).
    - An interval across machines uses one clock (SHOULD).
    - No local time or offset in usage data (SHOULD).
    - The dive proposed client-side day bucketing. Rejected: a per-invocation export reaches the receiver at the moment it is sent, so client coarsening hides nothing from the receiver. Coarsening happens at the first storage hop, if at all, and that is an owner decision.
12. **Exemplars are the only sanctioned metric-to-trace link (never an id dimension), and they are moot for this fleet's CLIs.** Usage records carry no trace context (`TEL-CORR-11`), and short-lived processes keep no in-process metrics (TEL-SIG-02). They are for services only, and are unverified for Rust and JS SDKs (TEL-SIG-20, CONSIDER).

## The ruleset

Every verification command lives in the [verification script](#verification-script) below as a named check (`v_attr_05` and so on). The tables name the check. The few one-line commands left in table cells write the shell pipe as `\|`, which is Markdown table escaping: type `|`. Run a check from the repo root: `sh telemetry-lint.sh v_attr_05`. A check passes when it prints nothing. Gate on output, never on the exit code: `xargs` exits 123 whenever any `grep` batch matched nothing, whether or not another batch hit. A zero on the fleet proves nothing on its own, because an empty file set also prints nothing. So every gate also runs against a seeded violating fixture and must print there. `Verification: test-only` marks a rule that has no grep and is checked only by the named test. `review` marks a reading check. Facts marked "as of 2026-12" are repeated under Dated facts.

### Vocabulary and resource identity (`TEL-ATTR`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-ATTR-01 | Pin the vocabulary to one semantic-conventions tag in a checked-in registry manifest. Bump it only in a reviewed commit. Every rule, doc line, dashboard or query that names a `process.*`, `cicd.*`, `vcs.*` or CLI-span attribute states its level and release ("Release Candidate as of semconv 1.45.0"). Only Stable names (HTTP core, `service.*`, `deployment.environment.name`, `error.type`) are a dashboard contract. | RC and Development names are renamed in minor releases; `service.peer.name` was introduced in 1.39.0 and deprecated in 1.45.0 ([releases](https://github.com/open-telemetry/semantic-conventions/releases)). RC `vcs.repository.ref.*` already renamed to `vcs.ref.head.*`, and a `stable` group never changes level ([evo] §1, [groups](https://opentelemetry.io/docs/specs/semconv/general/semantic-convention-groups/)). Unpinned names drift silently. | `v_attr_01`: each manifest has exactly one tagged URL, none names a branch, and no non-research doc line names an RC or Development attribute without `semconv 1.N`. No manifest exists in the fleet yet, so the first two parts are vacuous until one does. | MUST |
| TEL-ATTR-02 | Every process sets `service.name` explicitly to the shipped program's name (`ocx`, `grim`, `bep-to-otlp`). Never use a command, CI step or workflow name, and never rely on the SDK default. A library sets no `service.name` and builds no Resource. It names only its instrumentation scope. | The default is `unknown_service:<executable>` (`unknown_service:bash` in CI), which cannot be joined. `service.name` "MUST be the same for all instances" ([service registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/service/)). The CI step belongs in `cicd.pipeline.task.name` ([corr] `TEL-CI-06`). | `v_attr_02` with `LIB_PATHS` set to the repo's library crates or packages (each repo documents the list; app and exporting crates are excluded, so `Resource::builder_empty()` in an app is not flagged). Live export: `jq -r '.. \| objects \| select(.key? == "service.name") \| .value.stringValue' <file-exporter.json> \| grep '^unknown_service'` prints nothing. | MUST |
| TEL-ATTR-03 | Generate one invocation id per process, a random UUID v4 at startup, and export it as the resource attribute `service.instance.id`. Never derive it from the installation id, machine id, host name or user. Never use it as an installation or machine id. Never replace it with the trace id. Join the records of one invocation by it, never by `process.pid` plus host. | The spec requires the `service.namespace, service.name, service.instance.id` triplet to be globally unique. It recommends a random version 1 or version 4 UUID and calls an inherent source such as a pod name confidential ([raw model v1.45.0](https://raw.githubusercontent.com/open-telemetry/semantic-conventions/v1.45.0/model/service/registry.yaml)). The project mandates v4, because v1 embeds the host's MAC address and a timestamp, which [usage] forbids exporting. Pids are reused. The trace id is shared by every step of a CI attempt ([corr] `TEL-CORR-02`, `TEL-CI-01`). [usage] `TEL-PRIV-13` keeps the id separate from the installation id. | `v_attr_03`. Negative: no `instance.id` line mentions machine, host, install, device or user (case-insensitive, so `install_id` and `MachineId` are caught). Positive: every non-test source file that names `service.instance.id` also calls `new_v4`, `uuid4(`, `randomUUID` or `uuid.New`; a file that does not is printed. Test: two runs give two distinct values, each matching `^[0-9a-f]{8}-[0-9a-f]{4}-4` (home: ocx and grimoire `test/tests/test_telemetry_export.py`; not written yet). This row is the single MUST for the invocation id. OBS-23 (below) and [usage] `TEL-PRIV-13` point here; `TEL-PRIV-13`'s SHOULD covers only its sampling clauses. | MUST |
| TEL-ATTR-04 | Prefix every exported project-defined attribute, event and metric name with a reverse domain the project controls (`sh.ocx.`). Use only `[a-z0-9_.]` (snake_case components, dots between namespaces). Never prefix with `otel.` or an existing semconv namespace (`process.`, `service.`, `cicd.`, `vcs.`, `host.`). Never use a bare application prefix (`ocx.`, `grim.`) on an exported name. **Stricter than spec (project decision):** do not cite OTel for the MUST. | Spec: reverse domain "recommended", application prefixes allowed for internal apps, `otel.*` reserved, existing namespaces "not recommended" as prefixes, tooling limited to lowercase, digits, underscore and dot ([naming](https://opentelemetry.io/docs/specs/semconv/general/naming/)). The MUST rests on fleet evidence: the application form collides (`ocx.ci.run_id` next to `sh.ocx.*`), and a registry that owns the prefix turned the typo `sh.ocx.pacakge.count` into exit 1 ([vocab] §10). | `v_attr_04`, no Weaver needed. Over `REGISTRY_PATHS` (both `id:`, Weaver v1, and `key:`, `definition/2`): part 1 bans semconv namespaces and bare app prefixes; part 2 flags any character outside `[a-z0-9_.]`; part 3 flags an entry id not under `PREFIX` (default `sh\.ocx\.`) or a Weaver group prefix. Part 4 flags a bare `ocx.`/`grim.` key, quoted or in a `key=value` attribute list, or `ci.run_url`, in telemetry code (file names such as `ocx.toml`, comments and `lint-allow` lines skipped). Seeded fixture: `sh.ocx.Offline-Mode` and `shocx.typo` flagged. Also `weaver registry check -r <registry> -p <policies>` with the naming Rego policy (scratch `policies/`) exits 1 on `sh.ocx.Offline-Mode` (measured in [vocab] §10; Weaver is not installed on this host). No project registry exists in the fleet, so parts 1-3 are vacuous today. Vendored upstream subsets (ocx `test/specs/otel/host.subset.yml`) stay outside `REGISTRY_PATHS`, which no longer defaults to `*/model/*`. | MUST |
| TEL-ATTR-05 | Use the registry name wherever one exists, and never a near-synonym: `process.parent_pid` (not `process.parent.pid`), `host.arch` (not `process.arch`), `os.type`, `vcs.ref.head.revision` and `vcs.ref.head.name`, `cicd.pipeline.run.url.full`, `deployment.environment.name` (not `deployment.environment`). The CI identity set and the attempt key belong to [corr] `TEL-CI-06`; bare `ocx.ci.*`, `ocx.git.*` and `ci.run_url` keys are TEL-ATTR-04 violations, checked by `v_attr_04` part 4. | Weaver against 1.45.0 reported `process.parent.pid` and `process.arch` as "does not exist in the registry" (exit 1, [vocab] §10). Agents copy pre-rename names: `deployment.environment` was renamed to `deployment.environment.name` in 1.27.0 (2024-08-02) and stabilised in 1.41.0 (2026-04-28) ([v1.27.0](https://github.com/open-telemetry/semantic-conventions/releases/tag/v1.27.0), [v1.41.0](https://github.com/open-telemetry/semantic-conventions/releases/tag/v1.41.0)). | `v_attr_05` over telemetry paths (`*telemetry*`, `*otlp*`) prints nothing. It skips `//`, `///` and `#` comment lines and any line carrying a trailing `lint-allow` comment. Mark each documented exemption (a dual-emit shim, a test that passes a user-supplied `OTEL_RESOURCE_ATTRIBUTES` key through unchanged, a test asserting an old name is absent) with `lint-allow` in the code, so the exemption list lives in the code. Golden JSON cannot carry a comment, so `*golden*` paths are excluded. | MUST |
| TEL-ATTR-06 | Gate the vocabulary in CI with Weaver, pinned. Run `weaver registry check -r <registry> -p <policies>` (static), and `weaver registry live-check -r <registry> --otlp-grpc-port <p> --otlp-http-port <q> --inactivity-timeout 6 --format json -o <dir>` fed by the tool's real OTLP output (dynamic, default `--fail-on violation`). Assert `total_entities_by_type.span >= 1` (or the log count) in `<dir>/live_check.json`. A Collector forwarding to Weaver sets `compression: none`. A direct OTLP/HTTP sender posts `application/x-protobuf`. During a dated TEL-ATTR-09 dual-emit window, run live-check with `--fail-on none` and fail on every violation-level finding except `deprecated` on the listed old keys (jq below). Outside a window, `deprecated` fails. | Measured locally on Weaver 0.29.0 ([vocab] §10, scratch `attribute-vocabulary/`), not in upstream docs: a misspelt attribute exits 1. The Collector's default gzip got `Unimplemented desc = Content is compressed with gzip which isn't supported` from Weaver's gRPC receiver, so data was dropped and live-check passed with 0 entities, exit 0: a false pass. JSON over HTTP got 415 ([evo] §5). A renamed key still emitted is a `deprecated` finding at violation level, so a deliberate window fails the default run ([evo] §5, `live-old/`). The dive's `exclude` filter is untested; the jq below was run on `live-old/live_check.json` (prints `missing_attribute service.name` only, the toy registry's real gap). A resource group must `ref:` every upstream attribute used, or `service.name` itself is flagged. Weaver is pre-1.0, hence SHOULD. | `v_attr_06`: a workflow file runs `registry live-check` (else it prints `no weaver live-check step`, today in every fleet repo: a commitment, not noise); each such file carries `--fail-on` or `--format json` anywhere in it, so a multi-line `run: \|` step with `\` continuations passes; and `compression: none` sits within six lines of a Weaver endpoint. CI self-test: live-check with zero input must exit non-zero through the entity-count assertion. Window gate (prints nothing to pass only when the registry's resource group `ref:`s `service.name`; otherwise it also prints `missing_attribute service.name`, as on the toy registry): `jq -r --arg old "$OLD_KEYS" '.. \| objects \| select(.level? == "violation") \| select(.id != "deprecated" or (.context.attribute_key as $k \| $old \| split(",") \| index($k) \| not)) \| "\(.id) \(.context.attribute_key)"' <dir>/live_check.json`. Dead on the fleet today (no step, no `*collector*.y*ml`). | SHOULD |
| TEL-ATTR-07 | When a CLI emits spans, set the root span as follows. Name: `{process.executable.name}`. Kind: `INTERNAL`. Always `process.exit.code`. `error.type` and status `Error` only when the exit code is non-zero, otherwise status unset and no `error.type`. Subcommand in `<reverse-domain>.command.name`, a closed set. Parent per [corr] `TEL-CORR-02`. Document any deviation from the span name. | This is the only convention for CLI spans ([cli-spans](https://opentelemetry.io/docs/specs/semconv/cli/cli-spans/), Development as of 2026-12, propagation section a TODO per [issue 1612](https://github.com/open-telemetry/semantic-conventions/issues/1612)). Success "MUST be left unset" ([recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/)). Per-subcommand span names fork every group-by. | Test-only, in-memory exporter. A success run: span name equals the executable name, `process.exit.code=0`, status unset, no `error.type`. A failing run: status `Error` and `error.type` in the closed set. Home: `crates/ocx_telemetry/tests/root_span.rs` (ocx) or `src/telemetry/` tests (grim). No test exists; none is needed until a binary exports spans. | SHOULD |
| TEL-ATTR-08 | Record a failure once: status `Error` plus `error.type`, drawn from a documented closed set (or the exception class name), with `_OTHER` as fallback. Never put a message, exit-code string or path into `error.type`, and never use `error.message`. Record exceptions as log records correlated with the span, carrying `exception.type`. `exception.message` and `exception.stacktrace` stay off by default. Do not record handled or retried errors on the operation span. **SHOULD, ahead of spec:** add no new `AddEvent`/`RecordException`/`record_exception` calls. This clause rises to MUST when the trace API spec marks those methods deprecated. | `error.type` "SHOULD have low cardinality". `error.message` was deprecated in 1.40.0 for "unbounded cardinality" ([error registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/error/)). Exceptions belong on log records ([exceptions on logs](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/), [recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/)). The span-event clause follows the announced deprecation ([blog](https://opentelemetry.io/blog/2026/deprecating-span-events/), dated 2026-03-17 in its front matter: the spec "will deprecate" `Span.AddEvent` and `Span.RecordException`, OTEP 4430, no removal date). The [trace API](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/trace/api.md) does not yet mark them deprecated, so that clause is SHOULD. Usage telemetry adds the no-free-text ban ([usage] `TEL-PRIV-07`, `-12`). | `v_attr_08` over `SRC` (now incl. `.tsx`, `.jsx`, `.mjs`, `.cjs`). Part 1a (MUST) matches the quoted key `"error.message"`, not the Rust accessor `error.message()`. Part 1b (SHOULD) matches `record_exception`, `recordException`/`RecordException`, `addEvent(`/`AddEvent(` and `add_event(`; each hit needs a documented exemption. Part 2 matches an `error.type` value built by `format!`, `$"`, an f-string, `.format(`, `" +` or a `${` template literal; it prints nothing. Seeded fixture: `addEvent` in `.ts`/`.tsx` and `` `E_${code}` `` flagged. Fleet: 0 hits in all trees, and none of these constructs occurs there, so the zero rests on the fixture. | MUST; SHOULD (span-event clause) |
| TEL-ATTR-09 | Never hard-rename an exported project-defined attribute, event or metric name. Rename in four steps. (1) Registry: add the new key, mark the old one `deprecated: {reason: renamed, renamed_to: <new>}` with the cutover date in `note`, and bump the registry version (TEL-ATTR-21). (2) From the next release, emit both names. (3) Move every query, dashboard and alert to `coalesce(new, old)`; in PromQL use `new or old`, never `+`, which double-counts. (4) Stop emitting the old name only when `OLD_KEYS=<old> v_attr_09` lists no reader of the old name alone. Keep the `coalesce` while the oldest supported client still emits the old name. Never rely on a schema file or a Collector `schema` processor to do the rename; a `schema` processor runs only with a `migration` block. Use `OTEL_SEMCONV_STABILITY_OPT_IN` only with the documented area values (`http`, `http/dup` per the [HTTP migration page](https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/); `database`, `database/dup` per the [database migration page](https://opentelemetry.io/docs/specs/semconv/non-normative/db-migration/); as of 2026-12) to steer third-party instrumentation, never to rename project names; the same holds for `OTEL_SEMCONV_EXCEPTION_SIGNAL_OPT_IN`. | A hard rename silently empties every dashboard and join. ocx's `RESOURCE_JOIN_KEYS` would lose rows ([vocab] §11). The spec allows renames only "described by schema files" and also carries "a moratorium on relying on schema transformations" ([versioning and stability](https://opentelemetry.io/docs/specs/otel/versioning-and-stability/)). So the producer must carry both names itself. The `schema` processor is Alpha and hard-renames by default, so "queries, dashboards, and alerts can silently stop matching" ([schemaprocessor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/schemaprocessor)). Measured on Weaver 0.29.0: `diff --format json` lists `{"type":"renamed","old_name":...,"new_name":...}`, and live-check flags the old key `deprecated` ([evo] §5, re-run 2026-12-04). The dive's `gen_ai/dup` value is UNVERIFIED. | `v_attr_09`: part 1 (excludes `external/` submodule gitlinks) hits only deployment config for third-party libraries. Part 2 flags any Collector config (a `*collector*.y*ml` or `otelcol*.y*ml` file with a `receivers:` or `exporters:` key, so vendored semconv YAML is skipped) with a `schema` processor and no `migration:`. With `OLD_KEYS` unset and a `deprecated:` entry in the registry, it writes `OLD_KEYS unset` to stderr, a reminder that does not fail the gate. Part 3, with `OLD_KEYS` set, lists every remaining site of the old key outside `coalesce`, registry and changelog lines; the reviewer confirms each is the dual-emit site. Seeded fixture: parts 2 and 3 print. | MUST |
| TEL-ATTR-20 | Never write a pre-rename semconv name in code, config, query, dashboard or doc. Write the current name from the [rename table](#tel-attr-20-rename-table). Where one old name splits into two, emit both new ones. | Agents reproduce pre-2023 HTTP and pre-2026 `vcs.*` names from training data ([evo] AI-agent angle). Without a project registry nothing else catches them. Weaver's `missing_attribute` only fires once a registry and live-check exist (TEL-ATTR-06). | `v_attr_20` (one alternation per row of the table; per-row greps in the table). Run 2026-12-04: 0 hits in ocx, ocx-mirror, grimoire, website, conventions, indexbot, grimoire-lore. Seeded fixture: `http.method`, `net.peer.name`, `vcs.repository.ref.name` and `http.client.duration` flagged; `http.request.method` and `http.client.request.duration` not. | MUST |
| TEL-ATTR-21 | Never delete a registry entry, and never change an existing key's type, unit, instrument kind or meaning. Deprecate instead: use `reason: renamed` only for a pure name change. For a type, unit or value-format change, add a new key and mark the old one `obsoleted` (or `uncategorized`). Bump the registry version (`schema_url`) on every released change. | The stability contract covers attribute keys, metric names, kinds and units; groups are never removed ([versioning and stability](https://opentelemetry.io/docs/specs/otel/versioning-and-stability/), [groups](https://opentelemetry.io/docs/specs/semconv/general/semantic-convention-groups/)). The v2 syntax limits `renamed` to trivial changes ([semconv-syntax v2](https://github.com/open-telemetry/weaver/blob/main/schemas/semconv-syntax.v2.md)). Measured on Weaver 0.29.0 ([evo] §5, re-run here): `registry check --baseline-registry` exits 0 on a deleted attribute and an int-to-string change. `diff` lists the removal but not the type change. An unbumped version shows only as `Baseline: 1.1.0 / Head: 1.1.0`. | `v_attr_21` with `WEAVER`, `BASE_REGISTRY` (last released) and `REGISTRY` set. It compares resolved `{name, type, unit}` tuples and reads `removed` entries and both versions from `diff --format json`. Run 2026-12-04 on the toy registries: v2 to v3 prints `type or unit changed: sh.ocx.package.count`, `removed: sh.ocx.cmd`, `registry changed without a version bump`. v1 to v2 (rename plus bump) prints nothing. It fails closed: with `BASE_REGISTRY` set, a missing `weaver` or `jq`, a failed or empty `resolve`, or a failed `diff` prints a line. With `BASE_REGISTRY` unset it writes `skipped (no BASE_REGISTRY)` to stderr and passes: vacuous until a registry exists. The fail-closed edits and the `.changes[][]` path were not re-run in the second review (Weaver is not installed on this host, and no saved diff JSON exists). | MUST |
| TEL-ATTR-22 | Version each tool's usage-event schema with one integer attribute `<reverse-domain>.schema.version` on every usage record, starting at 1. Adding a key needs no bump. Bump on a removal, on a rename whose window has closed, or on a change of a key's type, unit or meaning. Keep one golden payload per released version in the tool's tests. A contract test asserts that every golden payload, plus one with an extra unknown key, still parses and yields every counted field. | Mixed client versions are permanent in a CLI fleet. With `service.version` alone, every cross-version query carries a version-range table. "OTLP/JSON receivers MUST ignore message fields with unknown names", so additions are free on the wire ([OTLP](https://opentelemetry.io/docs/specs/otlp/)). The bump vocabulary is SchemaVer MODEL/REVISION/ADDITION ([SchemaVer](https://snowplow.io/blog/introducing-schemaver-for-semantic-versioning-of-schemas)). No fetched source documents a CLI usage-schema version ([evo] §8): argued, so CONSIDER. The prefix follows TEL-ATTR-04, replacing the dive's bare `schema_version`. | `v_attr_22` prints `no schema.version key in telemetry code` when no `*telemetry*` file names the key (ocx and grimoire today). It is a CONSIDER check, outside `GATES`: run it by name once the owner adopts the key (decision 9). Review: the golden directory has one file per released version. Test home: ocx `crates/ocx_telemetry/tests/` beside `golden/payload.json`; grim `src/telemetry/payload.rs` unit tests. | CONSIDER |

#### TEL-ATTR-20 rename table

The table is documentation. The command is `v_attr_20`; the third column shows only the alternation each row adds to it, without the boundaries `v_attr_20` puts on both sides (`(^|[^A-Za-z0-9_.])` before, `([^A-Za-z0-9_.]|$)` after), so a row is not runnable on its own. Pairs come from the HTTP migration table and the registry pages, read 2026-12-04 ([evo] §1, §7); every row was rechecked against the [HTTP migration page](https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/) in the second review.

| Old (never write) | Current (as of semconv 1.45.0) | Alternation in `v_attr_20` |
|---|---|---|
| `http.method` | `http.request.method` | `http\.method` |
| `http.status_code` | `http.response.status_code` | `http\.status_code` |
| `http.url` | `url.full` | `http\.url` |
| `http.target` | `url.path` plus `url.query` | `http\.target` |
| `http.user_agent` | `user_agent.original` | `http\.user_agent` |
| `http.flavor` | `network.protocol.version` only; values change (`2.0` becomes `2`, `3.0` becomes `3`) | `http\.flavor` |
| `http.client.duration`, `http.server.duration` (metrics) | `http.client.request.duration`, `http.server.request.duration` | `http\.(client\|server)\.duration` |
| `net.peer.name`, `net.host.name` (`.port`) | `server.address` (`server.port`) | `net\.(peer\|host)\.(name\|port)` |
| `vcs.repository.ref.{name,revision,type}`, `vcs.repository.change.{id,title}` | `vcs.ref.head.{name,revision,type}`, `vcs.change.{id,title}` (RC) | `vcs\.repository\.(ref\|change)\.` |
| `process.cpu.state` | `cpu.mode` | `process\.cpu\.state` |
| `peer.service`, then `service.peer.name`/`.namespace` | `server.service.*` / `client.service.*` (1.45.0) | `peer\.service\|service\.peer\.(name\|namespace)` |
| `deployment.environment`, `process.parent.pid`, `process.arch` | `deployment.environment.name`, `process.parent_pid`, `host.arch` | `v_attr_05` |
| `error.message` | none: `error.type` plus exception log record | `v_attr_08` |

Not a rename: `process.parent_pid` and `process.command_line` are current ([evo] §1). `http.request_content_length` maps to different targets on the migration page and the registry page; follow the registry and recheck at each bump ([evo] §7). 1.45.0 also renamed `db.client.connection.max` to `db.client.connection.limit` and `system.device` to `system.device.name` (Spot-check). They are outside this fleet's domains, so they are not in `v_attr_20`.

### Signal shape, cardinality and units (`TEL-SIG`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-SIG-01 | Declare the primary signal once per tool. Without an SDK trace pipeline: one event log record per invocation (event name, outcome, duration, bounded attributes). With an SDK trace pipeline: one root span per invocation (TEL-ATTR-07), with child spans only per logical or retryable unit. Never emit both for one fact. A usage record carries no trace context ([corr] `TEL-CORR-11`). An operator-configured record sets `trace_id`/`span_id` from the context `TEL-CORR-02` resolved. | Double emission doubles every count. A trace pipeline for one record costs an SDK pipeline. The fleet CLIs already send exactly one hand-built record with no processor ([fleet] §4). An invocation "has a duration", so a span is the better model only when it is free ([events](https://opentelemetry.io/docs/specs/semconv/general/events/), Development). | `v_sig_01`: each tool telemetry doc (`TEL_DOCS`) carries exactly one literal marker line `Primary signal: event` or `Primary signal: span`; it prints a doc with 0 or 2+ markers. No fleet doc carries the marker yet, so `v_sig_01` stays outside `GATES` until the first doc adopts it. Test-only: a smoke run through a file exporter; per `service.instance.id`, a span count of 1 and a matching event-record count of 1 never both occur (home: ocx and grimoire `test/tests/test_telemetry_export.py`; not written yet). | MUST |
| TEL-SIG-02 | A short-lived process (CLI, CI step, test run) builds no in-process metric pipeline (`MeterProvider`, `PeriodicExportingMetricReader`, `SdkMeterProvider`). Derive invocation counts, error counts and duration histograms in the Collector from the record or span (`count`, `signal_to_metrics`, `spanmetrics`). Metrics stay in-process for long-running services and batch jobs that alert on last success. | Each process's cumulative stream is either a series per invocation (resource carries `service.instance.id`) or several writers to one stream, which "appear to reset the cumulative sum" ([data model, Single-Writer](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/data-model.md)). Collector derivation needs no SDK in the CLI and can change dimensions without a release ([shape] §10). | `v_sig_02` with `CLI_PATHS` set to the repo's short-lived binaries; it also catches .NET `CreateMeterProviderBuilder` and any `opentelemetry_sdk::metrics` import. | SHOULD |
| TEL-SIG-03 | Never use an identifier or free value as a metric dimension. This covers instrument attributes, View-retained attributes, `spanmetrics` `dimensions`, and `count`/`signal_to_metrics` `attributes` keys. On metrics from short-lived processes or derived in the Collector, it also covers resource attributes. Forbidden: run id, attempt, trace or span id, `service.instance.id`, installation id, commit sha, branch, path, URL, digest, host name of ephemeral runners, user, session, timestamp, error message. **Exception:** a long-running service that keeps in-process metrics (TEL-SIG-02) carries `service.instance.id` as a resource attribute, bounded by its instance count. The single-writer rule needs it there. It stays forbidden as an instrument, View or connector dimension. [corr] `TEL-CI-09` is the CI-id special case of this rule. | Measured: one unique `run.id` dimension produced 10,000 series and 222 MB against 168 KB without it (about 1,350x). In the SDK, 80% of counts lost their attribution past the limit ([shape] §6). The cicd conventions call the run entity on metrics "inherently" high-cardinality ([cicd metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/)). | `v_sig_03` over Collector configs: an indent-aware awk reads only `name:`/`key:` entries inside a `dimensions:` or `attributes:` block under the top-level `connectors:` key. A `resource` or `attributes` processor that deletes `service.instance.id` (the sanctioned mitigation) is not flagged. It does not cover SDK Views, Python code or Markdown recipes. Test-only, the real gate: a smoke test dumps the metric attribute keys and asserts that none is on the list (home: ocx `test/tests/test_telemetry_collector.py`). 0 hits in the fleet; a seeded fixture is required. | MUST |
| TEL-SIG-04 | Document every metric instrument's dimensions with the maximum value count of each. Keep the product of value counts at most 100 by design. Remove attributes before the limit applies (View attribute filter, or do not record them). Treat the SDK's default of 2000 as a backstop, never as the design. | Past the limit, the series count is limit + 1, and the overflow series (`otel.metric.overflow=true`) holds unattributable counts. The limit applies "after attribute filtering" ([metrics SDK](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/sdk.md), Stable). Go and Python switched from unlimited to 2000 in 2026, so older code changed behaviour silently ([shape] §5). | Review: each instrument creation site has a dimensions table, and the reviewer multiplies. Test-only: no datapoint of a smoke run carries `otel.metric.overflow` (query in [shape] §6; home: ocx `test/tests/test_telemetry_collector.py`, binding only once a fleet process keeps in-process metrics). | SHOULD |
| TEL-SIG-05 | Configure every `spanmetrics` connector explicitly: `dimensions` as an allow-list, `aggregation_cardinality_limit` (100 to 1000), and `histogram.unit: s`. | The default limit is `0`, meaning no limit, and the default unit is `ms` until the gate `connector.spanmetrics.useSecondAsDefaultMetricsUnit` flips (as of Collector contrib 0.166.0, 2026-12, [README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/spanmetricsconnector/README.md)). Measured: a limit of 100 held 101 series and conserved counts (9,900 in overflow). The unit was observed as `ms` ([shape] §6, §9). | `v_sig_05` over YAML and Markdown/MDX (recipes live in docs): per file, the counts of `aggregation_cardinality_limit` and `unit: s` lines are at least the count of `spanmetrics:` definitions. Residual: a `unit: s` on another component in the same file can mask an `ms` spanmetrics; review multi-connector files. Dead on the fleet (no `spanmetrics:` definition anywhere; grimoire's mentions are prose), so only the seeded fixture proves it fires: commit that fixture beside `telemetry-lint.sh` (owner decision 7). | MUST |
| TEL-SIG-06 | For Collector derivation from short-lived processes, do four things. Set `resource_metrics_key_attributes` on `spanmetrics` to bounded keys (`service.name`, `service.version`). Give every `count`/`signal_to_metrics` attribute a `default_value`. Route all records of one derived metric to one Collector instance (or a load-balancing exporter). Alert when a derived counter stays at zero for 24 h. | `spanmetrics` hashes resource attributes into its cache key, and the README says to filter them "in case changing resource attributes (e.g. process id) are breaking counter metrics". A per-process `service.instance.id` is exactly that case (README only, not measured). A missing attribute without `default_value` drops the record, so a rename zeroes a metric silently. The `count` README says "all telemetry for a given metric/scope must be routed to the same collector instance" ([count README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/countconnector/README.md)). | `v_sig_05` checks `resource_metrics_key_attributes` per `spanmetrics` block. `v_sig_06`: per YAML or Markdown file that defines `count` or `signal_to_metrics`, the `default_value` count is at least the `- key:` count (grimoire `telemetry.md`: 5 keys, 0 defaults). A coarse gate: any other `- key:` list in the same file inflates the count, and a `default_value` on the wrong key passes; YAML-aware parsing is a research-round item. Review: the deployment doc names the topology. | SHOULD |
| TEL-SIG-07 | Durations are `s` as a double, on instruments and on record attributes alike; never mix `ms` with Collector-derived or SDK seconds (MUST, project consistency choice). Units follow UCUM: counts use annotations (`{invocation}`, `{error}`), bytes `By`. The instrument or attribute name carries no unit suffix (`_ms`, `_seconds`): SHOULD, as in the spec ("SHOULD NOT", a unit "may be included when it provides additional meaning"). Exception: an already shipped instrument keeps its declared unit (CS-OBS-22). | Mixing SDK seconds with Collector `ms` puts dashboards off by 1000x, and the API does not validate UCUM. Generic guidance: [semconv metrics](https://opentelemetry.io/docs/specs/semconv/general/metrics/). | `v_sig_07`: part 1 matches instrument creation with an `ms` unit (double- or single-quoted, `unit=`/`unit:`, `with_unit(`, Go `WithUnit(`) or a unit-suffixed name (tests and benches excluded); part 2 matches `_ms`/`_millis`/`_us`/`_ns` attribute keys in telemetry paths. Each hit is a violation or a CS-OBS-22 exemption. | MUST (seconds); SHOULD (no unit in name) |
| TEL-SIG-08 | Use a constant literal for every span name and event name. Variable parts (digest, URL, id, subcommand) go in attributes. | Interpolated names multiply `spanmetrics` series exactly like an id dimension ([shape] §4, §6). Generic guidance: [libraries](https://opentelemetry.io/docs/concepts/instrumentation/libraries/). Generalises OBS-18 and CS-OBS-20 to every language. | `v_sig_08`: Python f-string, `+`, `%` and `.format(` names; TS/JS template and `+` names in `startSpan`/`startActiveSpan`; Rust `format!` within three lines of any `*span!(`, `tracer.start(` or `span_builder(`. Added 2026-12-04 (wave 2): a hand-built OTLP JSON `"name": <variable>` in telemetry paths. Verified on a seeded fixture: multi-line `info_span!`, `"pull " + digest` and `"name": label,` are flagged, and a literal scope `"name": "ocx"` is not. Fleet: the new pattern finds the BEP converter (see Applied). Residual: the Rust part reads three lines after the macro, so a `format!` in the next statement is a false hit; review each Rust hit. The MUST stays: the fleet has a live violation and the cost is measured, not generic. | MUST |
| TEL-SIG-09 | Give every span real start and end timestamps. A span that starts and ends in the same instant, with its duration in an attribute, is wrong. A converter gets them from its source (TEL-TIME-02). Where the source has no timing, a zero-width marker without a duration attribute is allowed. Model a retry as a child attempt span (constant name, attempt number as attribute) when it has its own duration, otherwise as a log event. Never use a span event. | A zero-length span makes the waterfall and every derived duration histogram read zero (inferred, not run, [shape] §11). Span events: see TEL-ATTR-08. | Test-only: every exported test-case span has `end_time - start_time > 0`. Home: the golden test of whatever converter replaces junit2otlp (owner decision 11), next to ocx `scripts/tests/test_bep_to_otlp.py`; it does not exist yet. `v_attr_08` covers `add_event`. | SHOULD |
| TEL-SIG-20 | Link a metric point to a trace only through exemplars, never through a trace or span id dimension (TEL-SIG-03). Enable exemplars only on in-process metrics of long-running services. Do not promise them for usage metrics, which carry no trace context (`TEL-CORR-11`), or for short-lived processes, which keep no in-process metrics (TEL-SIG-02). Before a rule, runbook or dashboard promises exemplars from a Rust or JS producer, pin that SDK release and test it. | The Exemplar section of the metrics SDK spec is Stable, with default filter `TraceBased`: only measurements inside a sampled span qualify, so a dropping head sampler leaves none ([metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)). As of 2026-12-04 the compliance matrix shows JS "-" on every exemplar row and Rust blank ([matrix](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/spec-compliance-matrix.md), [evo] §13; matrix cells not re-verified by the spot-check). | Review: every exemplar promise names the SDK release. Test-only: a smoke run records a histogram value inside a sampled span, and the exported point's exemplar carries that span's trace id. Home: the service's own smoke test; the fleet has no long-running service, so no test file is named yet. | CONSIDER |

### Clocks and timestamps (`TEL-TIME`)

| ID | Rule | Rationale (failure prevented) | Verification | Sev |
|---|---|---|---|---|
| TEL-TIME-01 | Time exported durations with the monotonic API, not a wall-clock difference. Rust: `Instant` (trap: `SystemTime` subtraction). Python: `time.perf_counter()` or `time.monotonic()` (trap: `time.time()` "can go backwards"). Go: `time.Since` on an unstripped `time.Now()` (trap: `Round(0)`, `UTC()` and `In()` strip the monotonic reading). .NET: `Stopwatch`. JS: `performance.now()` (trap: `Date.now()`). Shell has none; `TEL-SH-04` governs its timestamps. | Generic practice, so SHOULD: the fleet already complies (both CLIs use `Instant`). What the project adds is the trap list above and the lint scope ([evo] §10; [Go time](https://pkg.go.dev/time#hdr-Monotonic_Clocks)). | `v_time_01`, scoped to telemetry paths on purpose: an unscoped run hit about 60 wall-clock age and timeout checks in hooks and tests, none of them telemetry. A one-line grep sees only a subtraction on the same line; `end = time.time(); d = end - start` passes it. The real gate is a unit test per converter or producer that asserts a positive duration across a mocked wall-clock step. Seeded fixture: `time.time() - t0`, `Date.now() - t0`, `SystemTime::now().duration_since(start)` and Go `UnixNano() - t0` flagged; `duration_since(UNIX_EPOCH)`, `Instant::elapsed` and `performance.now()` not. | SHOULD |
| TEL-TIME-02 | A converter that builds spans or log records after the fact (JUnit, BEP, CI API, log file) takes every start, end and event time from the source record and passes start and end explicitly. On a log record it sets `Timestamp` from the source and `ObservedTimestamp` to the conversion time. A producer recording its own event sets both from one clock read. | The trace API says an explicit start "SHOULD only be set when span creation time has already passed", and an omitted end becomes the current time. A converter that passes only the start therefore ends every span at conversion time ([trace API](https://opentelemetry.io/docs/specs/otel/trace/api/), confirmed by the spot-check). `Timestamp` is the origin clock and `ObservedTimestamp` the collector's ([logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)). Nanosecond encoding belongs to `TEL-PY-09` (decimal strings, Python) and `TEL-SH-04` (19-digit check, shell). | `v_time_02` (locator): prints a telemetry or OTLP source file that sets a start time (`start_time`, `startTimeUnixNano`) and never an end time. ocx: prints nothing (the BEP converter sets both). Test-only, the real gate: a golden test converts a fixture with known times and asserts that each span's start and end, and each record's `Timestamp`, equal the fixture's. Home: ocx `scripts/tests/test_bep_to_otlp.py` (exists; fixtures `test/fixtures/bep/`), the converter's self-test at `scripts/bep_to_otlp.py:590-593`. | MUST |
| TEL-TIME-03 | Compute an interval that crosses machines (queue time, hop latency) from one clock. Take both ends from one provider record (GitHub job `created_at`, `started_at`, `completed_at`) or both from one host's monotonic clock. Never subtract timestamps taken on two runners. Never shift a span's timestamps to "fix" a child that starts before its parent. | Neither the logs nor the metrics data model defines skew correction, and Jaeger's architecture page does not mention it ([evo] §11). The GitHub job timestamps are server-assigned ([jobs API](https://docs.github.com/en/rest/actions/workflow-jobs?apiVersion=2022-11-28)). Queue time as `started_at - created_at` is the dive's inference. | Review: each derived interval metric names a single timestamp source. | SHOULD |
| TEL-TIME-04 | Never put local time, a UTC offset or a time-zone name into a usage attribute. Time travels only in OTLP's epoch-nanosecond fields, which are UTC by construction. If the owner wants coarse time, coarsen at the first storage hop, never in the client. | An offset or zone narrows a user's location: the same device-fingerprint class `TEL-PRIV-09` bans, though not on its list ([evo] §12). Client-side bucketing protects nothing against the receiver: a per-invocation export arrives at the moment it is sent, and Go's weekly upload works only because upload is decoupled from event time ([Go telemetry](https://go.dev/doc/telemetry)). | `v_time_04` over telemetry paths (tests excluded). Seeded fixture: `chrono::Local::now()`, `datetime.now()` and `toLocaleString` flagged. | SHOULD |

Dropped or routed: process-attribute sensitivity and the never-collected list ([usage] `TEL-PRIV-09`), CI identity attributes ([corr] `TEL-CI-06`), run id off metrics ([corr] `TEL-CI-09`, generalised in TEL-SIG-03). Also dropped: one Schema URL per resource (still open, see research round), library API-only dependency (wave-2 `TEL-LIB`), and vendor-cost citation discipline (low yield, a doc-style matter). No rule ID was dropped in either 2026-12-04 review. Rules without a gating `v_*` check, each with its test home named in its row: `TEL-ATTR-07` (test), `TEL-SIG-04` (review plus test), `TEL-SIG-09` (test), `TEL-SIG-20` (review), `TEL-TIME-02` (test; `v_time_02` is a locator), `TEL-TIME-03` (review: each derived interval names its one timestamp source). `TEL-SIG-01` and `TEL-ATTR-22` have checks outside `GATES` (`v_sig_01`, `v_attr_22`) until adopted. `TEL-ATTR-21`'s `v_attr_21` is vacuous without a registry and Weaver.

Wave-2 dive candidates (`TEL-SCH-01..19` in [evo]), and where each went:

- Folded in: SCH-01 and -02 into TEL-ATTR-01; SCH-03, -04 and -07 into TEL-ATTR-09; SCH-05 is TEL-ATTR-06; SCH-06, -08 and -09 into TEL-ATTR-21; SCH-10 into TEL-ATTR-06; SCH-11 and -12 into TEL-ATTR-22; SCH-14 to -17 into TEL-TIME-01 to -04; SCH-19 into TEL-SIG-20.
- Dropped: SCH-13 (protobuf field numbers). The fleet defines no `.proto`, and the rule is common knowledge.
- Routed to an owner decision: SCH-18 (retention and id purge). It is a privacy rule for the `TEL-PRIV` family.
- Moved to the research round: the dive's "prefer delta for CLI metrics" (§12). TEL-SIG-02 already removes in-process CLI metrics.

### Verification script

Save as `telemetry-lint.sh`. Run it from a repo root under `sh` (not pasted into interactive bash, where `!` triggers history expansion). Set `LIB_PATHS`, `CLI_PATHS`, `REGISTRY_PATHS`, `PREFIX` and `TEL_DOCS` per repo. Wave-2 checks read four more variables:

- `OLD_KEYS` (comma list, during a rename) for `v_attr_09`;
- `WEAVER`, `BASE_REGISTRY` and `REGISTRY` for `v_attr_21`, which also needs `jq` and is skipped while `BASE_REGISTRY` is unset.

Every hit prints as `path:line:text` (`grep -H`), even when `xargs` hands `grep` one file. Dialect: POSIX sh and grep plus `xargs -r` and `grep -A`/`-B`, which GNU, BSD and busybox all provide. File lists stay NUL-separated through `xargs`; the few per-file loops read one path per line (`while IFS= read -r`), so a path containing a newline is not supported. Not in `GATES`, run by name: `v_attr_22` and `v_sig_01` (CONSIDER or not yet adopted), `v_obs_13` and `v_time_02` (locators: each hit is reviewed, not failed). `v_obs_12`, `v_obs_13` and `v_obs_22` serve the [rust] catalog rows OBS-12, OBS-13 and OBS-22 (wording under Catalog rows below); they have no `TEL-*` row here.

The script was run on 2026-12-04 against ocx, ocx-mirror, grimoire, conventions, grimoire-lore, website and indexbot, and against a seeded fixture. The second-review version was re-run the same day; see the Review log for what changed.

```sh
#!/bin/sh
# telemetry-lint: run from a repo root with `sh telemetry-lint.sh [check...]`.
# Each check prints offending lines as path:line:text; empty output is a pass. Gate on output,
# never on exit code: xargs exits 123 whenever any grep batch matched nothing, hit or not.
# A zero is only meaningful if the same check prints on the seeded violating fixture.
# Dialect: POSIX sh/grep (-H is POSIX 2024) plus xargs -r and grep -A/-B (GNU, BSD, busybox).
# Per-file loops read one path per line: paths containing a newline are not supported.
set -f  # pathspecs below are git globs, not shell globs
Q="[\"']"
LIB_PATHS=${LIB_PATHS:-crates/*/src/*.rs :!crates/*telemetry* :!crates/*_cli/*}  # per repo: library code only
CLI_PATHS=${CLI_PATHS:-crates/*_cli/*.rs crates/*telemetry*/*.rs}               # per repo: short-lived binaries
REGISTRY_PATHS=${REGISTRY_PATHS:-registry/*.y*ml semconv/*.y*ml}                 # per repo: the project's Weaver registry, never a vendored copy
PREFIX=${PREFIX:-sh\\.ocx\\.}                                                     # per repo: reverse-domain prefix as an ERE
TEL_DOCS=${TEL_DOCS:-*telemetry*.md *telemetry*.mdx :!.agents :!.claude :!.opencode}  # per repo: each tool's telemetry doc
COLLECTOR="*collector*.y*ml otelcol*.y*ml"
SRC="*.rs *.py *.ts *.tsx *.js *.jsx *.mjs *.cjs *.go *.cs *.java *.kt"
TEL="*telemetry* *otlp*"
SKIP=':[0-9]+: *(///?|#) |lint-allow'  # comment lines and documented exemptions in path:line:text output
g() { git ls-files -z -- "$@"; }

v_attr_01() {  # registry manifest: exactly one tagged semconv per file, never a branch
  g '*manifest.y*ml' | xargs -0 -r grep -H -s -c -E 'semantic-conventions.*archive/refs/tags/v[0-9]+\.[0-9]+\.[0-9]+' | grep -v -E ':1$'
  g '*manifest.y*ml' | xargs -0 -r grep -H -s -n -E 'semantic-conventions.*(refs/heads|/main|branch)'
  g '*.md' ':!.agents' ':!.claude' ':!.opencode' | xargs -0 -r grep -H -s -n -E '(process|cicd|vcs)\.[a-z_.]+.*(Release Candidate|Development)' | grep -v -E 'semconv 1\.[0-9]+'
}
v_attr_02() {  # library code builds no Resource and sets no service.name
  g $LIB_PATHS | xargs -0 -r grep -H -s -n -E 'Resource::(new|builder(_empty)?)\(|with_service_name\(|Resource\.(create|Create)\(|resourceFromAttributes|ServiceName\(|"service\.name"'
}
v_attr_03() {  # invocation id: never derived from machine/host/install/device/user; minted as a random v4
  g $SRC | xargs -0 -r grep -H -s -n -i -E 'instance\.id[^;]*(machine|host[^a-z]|install|device|user)|(machine|host[^a-z]|install|device|user)[^;]*instance\.id'
  g $SRC ':!*test*' | xargs -0 -r grep -s -l -E 'service\.instance\.id|SERVICE_INSTANCE_ID' | tr '\n' '\0' \
    | xargs -0 -r grep -L -E 'new_v4|uuid4\(|randomUUID|uuid\.New' | while IFS= read -r f; do echo "$f: sets service.instance.id without a v4 call"; done
}
v_attr_04() {  # registry: no semconv namespace or bare app prefix, only [a-z0-9_.], ids under PREFIX; code: no bare app keys
  g $REGISTRY_PATHS | xargs -0 -r grep -H -s -n -E '(id|key): *(otel|process|service|cicd|vcs|host|ocx|grim)\.'
  g $REGISTRY_PATHS | xargs -0 -r grep -H -s -n -E "^ *-? *(id|key): *[^#[:space:]]*[^a-z0-9_.#[:space:]\"']"
  g $REGISTRY_PATHS | xargs -0 -r grep -H -s -n -E '^ *- (id|key): *[a-z]' | grep -v -E "(id|key): *(${PREFIX}|registry\.|metric\.|span\.|event\.)"
  g $TEL ':!*.md' ':!*.mdx' ':!*golden*' | xargs -0 -r grep -H -s -n -E "${Q}((ocx|grim)\.[a-z_]+(\.[a-z_]+)*|ci\.run_url)${Q}|(${Q}|,)(ocx|grim)\.[a-z_]+(\.[a-z_]+)*=" \
    | grep -v -E "(ocx|grim)\.(toml|lock|json|ya?ml)${Q}" | grep -v -E "$SKIP"  # file names are not keys
}
v_attr_05() {  # stale or near-synonym registry names in telemetry code
  g $TEL ':!*.md' ':!*.mdx' ':!*golden*' | xargs -0 -r grep -H -s -n -E '(^|[^A-Za-z0-9_.])(process\.parent\.pid|process\.arch([^a-z_]|$))|(^|[^.A-Za-z_])deployment\.environment([^.A-Za-z_]|$)' | grep -v -E 'github\.event\.' | grep -v -E "$SKIP"
}
v_attr_06() {  # Weaver live-check step exists and reports JSON or sets --fail-on; the Weaver exporter disables compression
  test -n "$(g '.github/*' | xargs -0 -r grep -s -l 'registry live-check')" || echo "no weaver live-check step"
  g '.github/*' | xargs -0 -r grep -s -l 'registry live-check' | tr '\n' '\0' | xargs -0 -r grep -L -E -e '--fail-on|--format[ =]json' | while IFS= read -r f; do echo "$f: live-check without --fail-on or --format json"; done
  g $COLLECTOR | xargs -0 -r grep -s -n -B6 -E 'compression: *none' | grep -E 'endpoint:.*(4317|weaver)' >/dev/null || [ -z "$(g $COLLECTOR)" ] || echo "no compression: none near a Weaver endpoint"
}
v_attr_08() {  # error.message (MUST), span-event API (SHOULD), dynamic error.type (MUST)
  g $SRC | xargs -0 -r grep -H -s -n -E "${Q}error\.message${Q}"
  g $SRC | xargs -0 -r grep -H -s -n -E 'record_exception|[rR]ecordException|[aA]ddEvent\(|add_event\('
  g $SRC | xargs -0 -r grep -H -s -n -E "error\.type${Q}?[^#]*(format!|[\$]\"|[^A-Za-z0-9_]f\"|\.format\(|\" *\+ |[\$]\{)"
}
v_attr_09() {  # semconv opt-in env vars only in deployment config; schema processor only with migration; old-key sites
  g ':!external' ':!.agents' ':!.claude' ':!.opencode' | xargs -0 -r grep -H -s -n 'OTEL_SEMCONV_'
  g $COLLECTOR | xargs -0 -r grep -s -l -E '^ *schema(/[A-Za-z0-9_-]+)? *:' | while IFS= read -r f; do
    grep -q -E '^ *(receivers|exporters) *:' "$f" || continue  # not a Collector config (vendored semconv YAML)
    grep -q -E '^ *migration *:' "$f" || echo "$f: schema processor without migration"
  done
  if [ -z "${OLD_KEYS:-}" ]; then  # reminder only (stderr): deprecated entries stay forever, so this must not fail the gate
    g $REGISTRY_PATHS | xargs -0 -r grep -s -l -E '^ *deprecated *:' | while IFS= read -r f; do echo "v_attr_09: OLD_KEYS unset; $f has deprecated entries" >&2; done
  fi
  for k in $(echo "${OLD_KEYS:-}" | tr ',' ' '); do  # during a rename: every remaining site of the old key, for review
    g ':!.agents' | xargs -0 -r grep -H -s -n -F "$k" | grep -v -E 'coalesce|renamed_to|deprecated|CHANGELOG'
  done
}
v_attr_20() {  # pre-rename semconv names (TEL-ATTR-20 table)
  L='(^|[^A-Za-z0-9_.])'; B='([^A-Za-z0-9_.]|$)'
  g ':!.agents' ':!.claude' ':!.opencode' ':!external' ':!*CHANGELOG*' | xargs -0 -r grep -H -s -n -E "${L}(http\.(method|status_code|url|target|user_agent|flavor)|http\.(client|server)\.duration|net\.(peer|host)\.(name|port)|vcs\.repository\.(ref|change)\.[a-z_]+|process\.cpu\.state|peer\.service|service\.peer\.(name|namespace))${B}"
}
v_attr_21() {  # registry release: no removal, no type/unit change, version bumped; fails closed once BASE_REGISTRY is set
  [ -n "${BASE_REGISTRY:-}" ] || { echo "v_attr_21: skipped (no BASE_REGISTRY)" >&2; return 0; }
  W=${WEAVER:-weaver}
  command -v "$W" >/dev/null 2>&1 || { echo "v_attr_21: $W missing"; return 0; }
  command -v jq >/dev/null 2>&1 || { echo "v_attr_21: jq missing"; return 0; }
  t=$(mktemp -d)
  for r in base:"$BASE_REGISTRY" head:"$REGISTRY"; do
    n=${r%%:*}
    "$W" registry resolve -r "${r#*:}" --format json > "$t/$n.raw" 2> "$t/$n.err" && [ -s "$t/$n.raw" ] || { echo "v_attr_21: resolve failed for ${r#*:}"; cat "$t/$n.err"; }
    jq -c '[.. | objects | select(has("name") and (has("type") or has("unit"))) | {name, type, unit}] | unique' "$t/$n.raw" > "$t/$n.json"
  done
  jq -r -n --slurpfile a "$t/base.json" --slurpfile b "$t/head.json" '($b[0] | map({(.name): [.type, .unit]}) | add) as $h | $a[0][] | select($h[.name] != null and $h[.name] != [.type, .unit]) | "type or unit changed: \(.name)"'
  "$W" registry diff -r "$REGISTRY" --baseline-registry "$BASE_REGISTRY" --format json > "$t/diff.json" 2> "$t/diff.err" && [ -s "$t/diff.json" ] || { echo "v_attr_21: diff failed"; cat "$t/diff.err"; }
  jq -r '(.changes[][] | select(.type == "removed") | "removed: \(.name)"), (select(([.changes[][]] | length) > 0 and .head.semconv_version == .baseline.semconv_version) | "registry changed without a version bump")' "$t/diff.json"
  rm -rf "$t"
}
v_attr_22() {  # CONSIDER, not in GATES: a usage-schema version key exists in telemetry code
  test -n "$(g '*telemetry*' | xargs -0 -r grep -s -l -F 'schema.version')" || echo "v_attr_22: no schema.version key in telemetry code"
}
v_sig_01() {  # not in GATES until a doc adopts the marker: exactly one primary-signal declaration per tool doc
  g $TEL_DOCS | xargs -0 -r grep -H -s -c -E '^Primary signal: (event|span)$' | grep -v -E ':1$'
}
v_sig_02() {  # no in-process metric pipeline in short-lived binaries
  g $CLI_PATHS | xargs -0 -r grep -H -s -n -E 'SdkMeterProvider|MeterProvider(Builder)?[(:]|PeriodicExportingMetricReader|PeriodicReader|CreateMeterProviderBuilder|opentelemetry_sdk::metrics'
}
v_sig_03() {  # id-like keys in Collector connector dimension/attribute lists (processors may delete them, so they are skipped)
  g $COLLECTOR | xargs -0 -r awk 'FNR==1{top="";inb=0} /^[a-z]/{top=$1} top=="connectors:" && /^ *(dimensions|attributes):/{inb=1;ind=match($0,/[^ ]/);next} inb&&/[^ ]/&&match($0,/[^ ]/)<=ind{inb=0} inb&&/(name|key): *"?[A-Za-z0-9_.]*(run[._]?id|attempt|[._]sha|digest|session|instance\.id|installation|user\.|[._]url|[._]path)/{print FILENAME":"FNR":"$0}'
}
v_sig_05() {  # every spanmetrics block has a limit, unit s and resource key attributes (per-file counts)
  g '*.y*ml' '*.md' '*.mdx' | xargs -0 -r grep -s -l -E '^ *spanmetrics(/[A-Za-z0-9_-]+)? *:' | while IFS= read -r f; do
    n=$(grep -c -E '^ *spanmetrics(/[A-Za-z0-9_-]+)? *:' "$f")
    [ "$(grep -c aggregation_cardinality_limit "$f")" -ge "$n" ] || echo "$f: spanmetrics without aggregation_cardinality_limit"
    [ "$(grep -c -E '^ *unit: *s *$' "$f")" -ge "$n" ] || echo "$f: spanmetrics without unit: s"
    [ "$(grep -c resource_metrics_key_attributes "$f")" -ge "$n" ] || echo "$f: spanmetrics without resource_metrics_key_attributes"
  done
}
v_sig_06() {  # every count/signal_to_metrics attribute has a default_value (per-file counts; coarse)
  g '*.y*ml' '*.md' '*.mdx' | xargs -0 -r grep -s -l -E 'signal_to_metrics|^ *count(/[A-Za-z0-9_-]+)? *:' | while IFS= read -r f; do
    [ "$(grep -c default_value "$f")" -ge "$(grep -c -E '^ *- key:' "$f")" ] || echo "$f: - key: without default_value"
  done
}
v_sig_07() {  # ms-style units on instruments and on telemetry attribute keys
  g $SRC ':!*test*' ':!*bench*' | xargs -0 -r grep -H -s -n -i -E "with_?unit\(${Q}(ms|us|ns|milliseconds)${Q}\)|unit *[=:] *${Q}(ms|us|ns|milliseconds)${Q}|(histogram|counter|gauge|create_[a-z_]+)\(.*${Q}[a-z0-9_.]*(_ms|_seconds|_milliseconds)${Q}"
  g $TEL ':!*.md' ':!*.mdx' | xargs -0 -r grep -H -s -n -E "${Q}[a-z0-9_.]+(_ms|_millis|_milliseconds|_us|_ns)${Q}"
}
v_sig_08() {  # interpolated span names
  g '*.py' | xargs -0 -r grep -H -s -n -E "start_(as_current_)?span\((f${Q}|[^)]*(\+ |%|\.format\())"
  g '*.ts' '*.tsx' '*.js' '*.jsx' '*.mjs' '*.cjs' | xargs -0 -r grep -H -s -n -E 'start(Active)?Span\((`|[^)]*\+ )'
  g '*.rs' | xargs -0 -r grep -H -s -n -A3 -E '_span!\(|[^_a-z]span!\(|tracer\.start\(|span_builder\(' | grep -E 'format!'
  g '*telemetry*.py' '*otlp*.py' '*telemetry*.[tj]s' '*otlp*.[tj]s' | xargs -0 -r grep -H -s -n -E "${Q}name${Q} *: *[A-Za-z_][A-Za-z0-9_.]*(\[[^]]*\])? *(,|}|\$)"  # hand-built OTLP JSON: name from a variable
}
v_time_01() {  # telemetry durations from wall-clock subtraction (same line only)
  g '*telemetry*.py' '*otlp*.py' | xargs -0 -r grep -H -s -n -E 'time\.time(_ns)?\(\) *-|- *[A-Za-z_.]*time\.time(_ns)?\(\)|datetime\.(now|utcnow)\([^)]*\) *-'
  g '*telemetry*.[tj]s' '*otlp*.[tj]s' '*telemetry*.mjs' '*otlp*.mjs' | xargs -0 -r grep -H -s -n -E 'Date\.now\(\) *-|new Date\(\) *-|- *[A-Za-z_.]*Date\.now\(\)'
  g '*telemetry*.rs' '*otlp*.rs' | xargs -0 -r grep -H -s -n -E 'SystemTime[^;]*(\.elapsed\(|duration_since\()' | grep -v -E 'UNIX_EPOCH'
  g '*telemetry*.go' '*otlp*.go' | xargs -0 -r grep -H -s -n -E 'Unix(Nano|Milli|Micro)?\(\) *-|\.(Round\(0\)|UTC\(\))\.Sub\('
}
v_time_02() {  # locator, not in GATES: a converter that sets a start time but never an end time
  g $TEL ':!*.md' ':!*.mdx' | xargs -0 -r grep -s -l -E 'start_time|startTimeUnixNano' | tr '\n' '\0' | xargs -0 -r grep -L -E 'end_time|endTimeUnixNano'
}
v_time_04() {  # local time in telemetry construction code
  g $TEL ':!*.md' ':!*.mdx' ':!*test*' | xargs -0 -r grep -H -s -n -E 'Local::now|chrono::Local|datetime\.now\(\)|DateTime\.Now[^U]|toLocale[A-Za-z]*String|time\.Local'
}
v_obs_12() {  # [rust] OBS-12: every non-inherited opentelemetry dep is =-pinned with default-features = false
  g '*Cargo.toml' | xargs -0 -r grep -H -s -n -E '^opentelemetry' | grep -v -E 'workspace *= *true' | grep -v -E 'version *= *"=[0-9]+\.[0-9]+\.[0-9]+".*default-features *= *false'
}
v_obs_13() {  # [rust] OBS-13, locator, not in GATES: every hit is reviewed for the crash-consent read
  g '*.rs' | xargs -0 -r grep -H -s -n -E 'human_panic|sentry|panic::set_hook'
}
v_obs_22() {  # [rust] OBS-22: `url`/`uri` as a whole word in a span name (not `security`, `curl`)
  g '*.rs' | xargs -0 -r grep -H -s -n -E '_?span!\((Level::[A-Z]+, *)?("([^"]*[^A-Za-z"])?(url|uri)([^A-Za-z"][^"]*)?"|&?format!\([^)]*[^A-Za-z](url|uri)([^A-Za-z]|$))'
}

GATES="v_attr_01 v_attr_02 v_attr_03 v_attr_04 v_attr_05 v_attr_06 v_attr_08 v_attr_09 v_attr_20 v_attr_21 v_sig_02 v_sig_03 v_sig_05 v_sig_06 v_sig_07 v_sig_08 v_time_01 v_time_04 v_obs_12 v_obs_22"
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
| `deployment.environment.name` | Renamed from `deployment.environment` in 1.27.0; Stable since 1.41.0 | https://github.com/open-telemetry/semantic-conventions/releases/tag/v1.27.0; https://github.com/open-telemetry/semantic-conventions/releases/tag/v1.41.0 | 2024-08-02; 2026-04-28 |
| `process.*`, `cicd.*`, `vcs.*` | Release Candidate: process attributes since 1.42.0 (process metrics and entity 1.43.0, namespace 1.44.0); `cicd.*`, `vcs.*` since 1.43.0. No attempt attribute | https://github.com/open-telemetry/semantic-conventions/releases | 2026-06-12 / 2026-07-03 / 2026-08-04, read 2026-12-04 |
| CLI spans convention | Development; propagation TODO, issue 1612 open since 2024-11-25 | https://github.com/open-telemetry/semantic-conventions/issues/1612 | read 2026-12-04 |
| `error.message` | Deprecated in 1.40.0 | https://opentelemetry.io/docs/specs/semconv/registry/attributes/error/ | 2026-02-19 |
| Span Event API (`AddEvent`, `RecordException`) | Announced, to be deprecated (OTEP 4430); trace API spec not yet changed; no removal date | https://opentelemetry.io/blog/2026/deprecating-span-events/ (date from the post's front matter, `content/en/blog/2026/deprecating-span-events.md` in open-telemetry/opentelemetry.io) | 2026-03-17; spec read 2026-12-04 |
| `service.peer.name` | Introduced 1.39.0, deprecated 1.45.0 for `server.service.*`/`client.service.*` | https://github.com/open-telemetry/semantic-conventions/releases | 2026-11-02 |
| Metrics SDK cardinality default | 2000 per instrument, overflow `otel.metric.overflow=true` | https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/sdk.md | spec v1.63.0, 2026-11-23 |
| Go SDK default limit | 2000 since v1.44.0 (breaking) | https://github.com/open-telemetry/opentelemetry-go/releases/tag/v1.44.0 | 2026-05-27 |
| Python SDK default limit | 2000 since 1.45.2 | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md | 2026-10-29 |
| .NET and JS default-limit versions | UNVERIFIED headings (1.10.0-rc.1, 1.29.0) | [shape] §5 | 2026-12 |
| `spanmetrics` defaults | `aggregation_cardinality_limit: 0` (unlimited), `histogram.unit: ms`, flush 60 s; alpha | https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/spanmetricsconnector/README.md | contrib 0.166.0, 2026-11-24 |
| `count`, `signal_to_metrics` | alpha; no cardinality limit documented | https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/countconnector/README.md | 2026-12-04 |
| Semconv stability levels | `development`, `alpha`, `beta`, `release_candidate`, `stable`. Deprecated is a property; `stable` never changes level; groups are never removed | https://opentelemetry.io/docs/specs/semconv/general/semantic-convention-groups/ | read 2026-12-04 |
| Schema-transformation moratorium | In force, no end date. `service.*` resource attributes "MUST NOT be ever changed". Renames allowed for attributes, metrics and span events only if schema files describe them | https://opentelemetry.io/docs/specs/otel/versioning-and-stability/ | read 2026-12-04 |
| Collector `schema` processor | Alpha; hard rename by default; `migration` keeps both names; reads `1.0.0`, `1.1.0`, `manifest/2.0`, `resolved/2.0` | https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/schemaprocessor | read 2026-12-04 |
| `OTEL_SEMCONV_STABILITY_OPT_IN` values | `http`, `http/dup` (HTTP page); `database`, `database/dup` (database page); `/dup` emits old and new; unset keeps the old conventions; precedence when both a plain and a `/dup` value are set is UNVERIFIED; other areas UNVERIFIED; six-month dual-emit maintenance floor for instrumentations (both pages) | https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/; https://opentelemetry.io/docs/specs/semconv/non-normative/db-migration/ | read 2026-12-04 |
| HTTP core attributes | Stable (`http.request.method`, `http.response.status_code`, `http.route`); `http.request.body.size` Development | https://opentelemetry.io/docs/specs/semconv/registry/attributes/http/ | read 2026-12-04 |
| Semconv 1.45.0 renames outside the fleet | `db.client.connection.max` to `.limit`; `system.device` to `system.device.name`; `enduser.id` deprecated | https://github.com/open-telemetry/semantic-conventions/releases/tag/v1.45.0 | 2026-11-02 |
| Weaver 0.29.0 baseline behaviour (measured) | `check --baseline-registry` exits 0 on removal and type change; `diff --format json` lists `removed`/`renamed`/`added`, omits type change; live-check flags a still-emitted renamed key `deprecated` (violation); OTLP/HTTP ingest rejects JSON (415). Release: Rego `yaml.*` built-ins removed, minimum semconv 1.28.0 | https://github.com/open-telemetry/weaver/releases/tag/v0.29.0; scratch `schema-evolution-and-time/` | 2026-12-03; measured 2026-12-04 |
| Exemplars | SDK section Stable, default filter `TraceBased`; compliance matrix: JS "-" on every row, Rust blank | https://opentelemetry.io/docs/specs/otel/metrics/sdk/; https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/spec-compliance-matrix.md | read 2026-12-04 |
| Python `perf_counter()` | Same clock as `monotonic()` on CPython 3.13 and later | https://docs.python.org/3/library/time.html | 3.13/3.14 docs, read 2026-12-04 |
| Weaver | 0.29.0, `--fail-on violation` default (upstream). Measured locally on 0.29.0, not in upstream docs: gRPC live-check rejects gzip and passes with 0 entities; `definition/2` "not yet stable" warning in `registry check` output | https://github.com/open-telemetry/weaver/blob/main/docs/usage.md; scratch `telemetry-schema/scratch/attribute-vocabulary/` (`check.out`, [vocab] §10) | 2026-12-03 |

## Applied to the fleet

The fleet is read-only. Every row is a finding for the owner. Hit lists below come from the verification script run on 2026-12-04.

| Rule | Status | Evidence |
|---|---|---|
| TEL-ATTR-02 | satisfied | ocx sets `service.name`/`service.version` (`ocx_telemetry/src/resource.rs:68-90`). The JUnit exporter uses `ocx-tests` and the BEP converter its own name ([fleet] §4). `v_attr_02` with default `LIB_PATHS`: 0 hits in ocx and grimoire. |
| TEL-ATTR-03 | **violated** (no invocation id; `v_attr_03`: ocx 2 lines, both `state_store.rs`) | Neither ocx nor grim exports a per-process id. ocx exports its install id as `sh.ocx.installation.id` (`ocx_telemetry/src/resource.rs:76`) and joins records by `RESOURCE_JOIN_KEYS = [process.pid, process.parent.pid, host.name, os.type, process.arch]` (`ocx/crates/ocx_telemetry/src/keys.rs:22`): reused pids, plus `host.name`, which [usage] asks to drop. A stale doc comment (`ocx_store/src/file_structure/state_store.rs:491`) claims the installation id is reported as `service.instance.id`; the code does not do that, and `v_attr_03` flags the comment. grim has "no run id" ([fleet] §4). The catalog's OBS-23 SHOULD is also unmet. |
| TEL-ATTR-04 | ocx CLI satisfied; grim and CI exporters **violated** | `v_attr_04` part 4 (second review): ocx 18 lines, ocx-mirror 17, grimoire 93. ocx uses `sh.ocx.*` in the CLI. grim uses `grim.installation.id`, `grim.command.*`, `grim.ci`, `grim.scope`, `grim.clients` (`grimoire/src/telemetry/payload.rs:25,31-42`). The JUnit exporter uses `ocx.suite`, `ocx.source`, `ocx.os` (`ocx/.github/actions/test-telemetry/action.yml:125-131`, `taskfiles/telemetry.taskfile.yml:76,97`). The BEP converter writes `ocx.source` and `ci.run_url` (`scripts/bep_to_otlp.py:683-687`, ocx-mirror `:564-568`). |
| TEL-ATTR-05 | **violated** (2 names) | `v_attr_05` (second review, narrowed to registry near-synonyms): ocx 6 lines, ocx-mirror 0, grimoire 4. Real: `process.parent.pid` and `process.arch` at `ocx_telemetry/src/keys.rs:9,15` (also `ocx_package_manager/src/record/environment.rs:33,35,126`, outside the telemetry scope). The other ocx lines are tests that assert the old name (`test_telemetry_contract.py:160`, `test_telemetry_precedence.py:567`, `test_telemetry_records.py:277,279`); grimoire's 4 are the documented passthrough tests (`payload.rs:404,416`, `test_telemetry_export.py:270,276`). Each needs a `lint-allow` marker. Weaver: "does not exist in the registry" ([vocab] §10). The `ocx.git.*`, `ocx.ci.*` and `ci.run_url` keys now count under TEL-ATTR-04. |
| TEL-ATTR-06 | new commitment | No registry and no Weaver step exist in any fleet repo (`v_attr_06`: "no weaver live-check step" everywhere). |
| TEL-ATTR-07 | not applicable yet | No product binary exports spans ([fleet] §4). It becomes binding if the owner opens the pipeline-tracing mode ([corr] owner decision 1b). |
| TEL-ATTR-08 | partial | ocx's `sh.ocx.command` carries `error.type` and `process.exit.code` ([fleet] §4). Whether its value set is closed was not audited. `v_attr_08`: 0 hits in all seven trees. |
| TEL-SIG-01 | satisfied | One hand-built OTLP log request per command in both CLIs, no spans exported ([fleet] §2 N1-N2, §4). |
| TEL-SIG-02 | satisfied | No OTLP metrics from product binaries ([fleet] §2). grim documents Collector derivation (`grimoire/docs/src/content/docs/telemetry.md:442-505`). `v_sig_02`: 0 hits. |
| TEL-SIG-06 | **violated** | `v_sig_06` flags `grimoire/docs/src/content/docs/telemetry.md`: 5 `- key:` lines, 0 `default_value` (recipe lists `- key: grim.command.name`, lines 465-487). A record missing the key is not counted. |
| TEL-SIG-07 | ocx and grim CLIs satisfied; JUnit and BEP **violated** | ocx: seconds as double ([fleet] §4). grim: `grim.invocation.duration` in seconds (`telemetry.md:482-490`). JUnit: `tests.case.duration` in ms ([fleet] §4; set by the exporter, not by repo code, so no grep sees it). BEP: `bazel.duration_ms` (`scripts/bep_to_otlp.py:646`, ocx-mirror `:524`), found by `v_sig_07`. |
| TEL-SIG-09 | **violated** | JUnit test spans are created and ended in the same instant, with the duration in an attribute ([fleet] §4, `subsystem-ci.md:162`). |
| TEL-SIG-03/04/05 | not applicable yet | The fleet emits no SDK metrics and runs no `spanmetrics`. grim's recipe uses `signal_to_metrics`, and its derived dimensions are bounded (command name, `error.type`, artifact kind and action). `v_sig_03`, `v_sig_05`: 0 hits. |
| TEL-ATTR-09 (now MUST) | new commitment | No project registry and no rename has run yet. It becomes binding on the first item of owner decision 2. During that window, ocx's `RESOURCE_JOIN_KEYS` (`ocx_telemetry/src/keys.rs:22`) and grim's recipe keys must read both spellings. |
| TEL-ATTR-20 | satisfied | `v_attr_20`: 0 hits in all seven trees (2026-12-04); the seeded fixture prints. |
| TEL-ATTR-21 | new commitment | No registry exists in any fleet repo, so `v_attr_21` is vacuous. |
| TEL-ATTR-22 | ocx partial; grim not met | ocx has one golden payload (`ocx/crates/ocx_telemetry/tests/golden/payload.json`) and no version key. grim asserts its payload only in unit tests (`grimoire/src/telemetry/payload.rs:556`). CONSIDER, so a finding, not a defect. |
| TEL-SIG-08 | **violated** (wave-2 finding) | The BEP converter names each target span after its Bazel label: `"name": label` (`ocx/scripts/bep_to_otlp.py:654`, ocx-mirror `:532`). The label is already in `bazel.target`. Found by the new `v_sig_08` pattern; the old one missed dict-literal OTLP JSON. |
| TEL-SIG-20 | not applicable | No in-process metrics in the fleet (TEL-SIG-02). |
| TEL-TIME-01 (now SHOULD) | satisfied | Both CLIs time commands with `Instant`: ocx `crates/ocx_cli/src/app.rs:98,213,228`, grim `src/main.rs:480`. `v_time_01`: 0 hits in all seven trees. |
| TEL-TIME-02 | BEP satisfied; JUnit **violated**; CLIs satisfied | BEP takes source `startTimeMillis`/`finishTimeMillis` into decimal-string nanoseconds. For targets without timing it emits a zero-width marker, never an invented duration (`ocx/scripts/bep_to_otlp.py:596-657`). The JUnit route uses junit2otlp 0.1.2 (`.github/actions/test-telemetry/action.yml:47`), whose spans start and end in one instant (TEL-SIG-09 row). ocx and grim stamp `Timestamp` and `ObservedTimestamp` from one `SystemTime::now()` at payload build (ocx `ocx_telemetry/src/payload.rs:138-139,214`; grim `src/telemetry/export.rs:97-98`, `payload.rs:218`). |
| TEL-TIME-03 | not applicable yet | No queue-time or cross-hop metric exists; the fleet has zero step timing ([invocation-chains](telemetry-audit/invocation-chains.md) §6, per the topic map). |
| TEL-TIME-04 | satisfied | `v_time_04`: 0 hits. Both CLIs export full-nanosecond wall-clock time next to an installation id. Whether to coarsen it is owner decision 8. |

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
| OBS-22 | Any URL recorded as a local field, log line, error message, bridged log body or an operator's own `url.full` span attribute passes a redaction function stripping `user:pass@` userinfo and signed-URL parameters (`X-Amz-Signature`, `X-Amz-Credential`, `AWSAccessKeyId`, `sig`, `Signature`), key names preserved. Never `%url` on a raw `Url`. A URL never appears in a span name, in `error.type` or as a metric dimension (`TEL-SIG-03`, `TEL-SIG-08`), and exported usage attributes are an allow-list, not a redacted free set (`TEL-PRIV-07`). | The redactor exists and has a unit test; every `url` at a `fields(`/`#[instrument]` site goes through it; `v_obs_22` prints nothing (`git ls-files -z '*.rs' \| xargs -0 -r grep -H -s -n -E '_?span!\((Level::[A-Z]+, *)?("([^"]*[^A-Za-z"])?(url\|uri)([^A-Za-z"][^"]*)?"\|&?format!\([^)]*[^A-Za-z](url\|uri)([^A-Za-z]\|$))'`; matches `url`/`uri` as a whole word in the name argument only, not a `url = ` field, `security` or `curl`) | MUST |
```

**OBS-23** (`:173`). Raised to MUST to match `TEL-ATTR-03`, which is the single MUST for the invocation id; this row and [usage] `TEL-PRIV-13` are pointers to it.

```text
| OBS-23 | One invocation id per process: a random UUID v4 generated at startup, exported as the resource attribute `service.instance.id` (`TEL-ATTR-03`) and shown as `run_id` in bug-report output. Never derive it from the installation id, machine, host or user; never substitute the trace id, which every step of one CI attempt shares (`TEL-CORR-02`); never use it as a metric dimension (`TEL-SIG-03`). The root span's parent follows `TEL-CORR-02`. A registry-returned request ID is a different identifier: logged at `debug` under its own field name, labelled as the registry's, never merged into the invocation id. | `v_attr_03` prints nothing: no `instance.id` line mentions machine, host, install, device or user (case-insensitive), and every non-test file that names `service.instance.id` calls `Uuid::new_v4`. Test-only: two runs give two distinct v4 values; bug-report output and the exported resource carry the same value | MUST |
```

Flagged, not asked: **OBS-17** names root spans per subcommand (`grim_add`, `ocx_install`), which conflicts with TEL-ATTR-07's `{process.executable.name}`. For exported spans, amend it to "name the root span after the executable; the subcommand is the `<reverse-domain>.command.name` attribute". **OBS-20** stays. TEL-ATTR-06 gives it the mechanical check it lacked ([vocab] §11).

## AI-agent failure modes

Ranked by judgement from the two dives' agent tables, weighted by the fleet violations above. No frequency measurement exists.

1. **Stale or invented names.** Forms: `http.method`, `http.status_code`, `net.peer.name`, `vcs.repository.ref.name`, `process.arch`, `process.parent.pid`, `deployment.environment`, `error.message`, `cicd.pipeline.run.attempt`; treating RC as Stable. Also an invented `OTEL_SEMCONV_STABILITY_OPT_IN` value (`gen_ai/dup`, UNVERIFIED), or the belief that the variable renames the project's own keys. Mechanism: training data predates the 2023 HTTP and 2026 renames, and the agent extrapolates from neighbouring names. Check: `v_attr_20`, `v_attr_05`, `v_attr_09`, and Weaver live-check (`missing_attribute`, `not_stable`).
2. **Unbounded values in aggregating positions.** Forms: `run.id`/`user.id`/sha on a counter, `format!` or f-string span names, the error message as `error.type`, `service.instance.id` kept on metric resources of short-lived processes. Mechanism: "more context is useful", and nothing fails in dev. Check: `v_sig_03`, `v_sig_08`, plus the overflow query over a smoke run.
3. **Trusting defaults and green checks.** Forms:
   - `spanmetrics` left unlimited and in `ms`;
   - believing SDKs are unlimited or that overflow drops data;
   - Weaver passing on zero input behind a gzip exporter;
   - declaring a deletion or type change "non-breaking" because `weaver registry check --baseline-registry` passed;
   - trusting the `schema` processor to keep dashboards alive;
   - a lint that exits 0 because it scanned no files.

   Mechanism: defaults look intentional, and a green check looks like a checked one. Check: `v_sig_05`, TEL-ATTR-06's entity-count assertion, `v_attr_21`, `v_attr_09` part 2, and seeded fixtures for every gate.
4. **Over-instrumentation and duplicate signals.** Forms: a span plus a log record per invocation, wrapping every function in a span, an in-process `MeterProvider` in a 200 ms CLI, `AddEvent` for retries, zero-length spans with a duration attribute. Mechanism: each piece looks reasonable alone. Check: TEL-SIG-01 smoke count, `v_sig_02`, `v_attr_08`, TEL-SIG-09 test.
5. **Identity confusion.** Forms: `service.name` per command or CI step; `service.instance.id` as machine or install id; the trace id as invocation id; a bare `ocx.`/`grim.` prefix. Mechanism: the names suggest the wrong meaning ("instance", "application name"). Check: `v_attr_02`, `v_attr_03`, `v_attr_04`, TEL-ATTR-03 test, plus the TEL-ATTR-04 Rego policy.
6. **Breaking the past in place.** Forms:
   - renaming a key in the emitter and "fixing" the dashboard in the same change;
   - reusing a key with a new type or unit;
   - adding a required field to a usage event without a version bump;
   - PromQL `old + new` during dual emission, which double-counts.

   Mechanism: the agent sees only the current code, never the stored history or the old clients still in the field. Check: `v_attr_09` with `OLD_KEYS`, `v_attr_21`, and the TEL-ATTR-22 golden-payload test.
7. **Wrong clock.** Forms:
   - `time.time() - t0` or `SystemTime` subtraction for a latency;
   - queue time from two runners' clocks;
   - a converter that sets only the start, so every span ends "now";
   - `datetime.now()` local time in an event.

   Mechanism: the shortest code reads the wall clock, and CI logs make cross-machine subtraction look natural. Check: `v_time_01`, `v_time_04`, the TEL-TIME-02 golden test, and the TEL-TIME-03 review.

## Open questions

### Needs an owner decision

1. **grim's reverse domain.** No domain is visible in `grimoire/Cargo.toml` (repository `github.com/grimoire-rs/grimoire`). Pick a domain the grimoire project controls. A fallback is `sh.ocx.grim.*`, if one registry for both families on `otel.ocx.sh` is acceptable. Until then grim's `grim.*` keys violate TEL-ATTR-04.
2. **Approve the fleet rename list** ([vocab] §11): `process.arch` to `host.arch`; `process.parent.pid` to `process.parent_pid`; the JUnit and BEP `ocx.ci.*`, `ocx.git.*`, `ci.run_url` keys to `cicd.*`/`vcs.*`; `ocx.suite`/`ocx.source` to `sh.ocx.*`; BEP `bazel.duration_ms` to a seconds attribute. Each goes through the TEL-ATTR-09 dual-emit window (`RESOURCE_JOIN_KEYS` must carry both spellings meanwhile). The attempt key follows [corr] `TEL-CI-06` (`<reverse-domain>.ci.run.attempt`), not [vocab]'s `sh.ocx.ci.run_attempt`.
3. **Add `service.instance.id` to both CLIs and retire the pid-plus-host join** (TEL-ATTR-03). Together with [usage] owner decision 1 this removes `host.name` from the join. Fix the stale `state_store.rs:491` comment in the same change.
4. **Adopt the OBS-12, OBS-13, OBS-22, OBS-23 rows above**, and the OBS-17 span-name amendment.
5. **Adopt a Weaver registry and CI gate** for ocx and grim (TEL-ATTR-06). Weaver is pre-1.0 and costs about 13 s per run plus a pinned binary.
6. **Span-event clause of TEL-ATTR-08: now SHOULD** (second review; an announcement alone does not carry a MUST). It rises to MUST when the trace API spec marks `AddEvent`/`RecordException` deprecated. Decide only if you want MUST ahead of the spec.
7. **Ship `telemetry-lint.sh` and its seeded fixture** in each repo (paths per repo: `LIB_PATHS`, `CLI_PATHS`, `REGISTRY_PATHS`).
8. **Usage timestamp granularity.** Both CLIs store nanosecond wall-clock time next to an installation id. Decide whether the first hop keeps it, or truncates it to the hour, day or week. Coarse time loses per-session ordering. Fine time plus a stable id can re-identify a user against other timed activity ([evo] §12). Client-side bucketing is not an option: TEL-TIME-04 explains why.
9. **Adopt `<reverse-domain>.schema.version` (TEL-ATTR-22),** or accept `service.version` plus registry history as the only version signal.
10. **Usage data retention and id purge.** The dive proposes a documented retention period, with the installation id nulled at its end (Homebrew: 365 days, [evo] §9). This is a `TEL-PRIV` rule, not a schema rule. Route it to the usage owner.
11. **The JUnit route (TEL-SIG-09, TEL-TIME-02 violated).** Choose one: replace junit2otlp 0.1.2 with a converter built like `bep_to_otlp.py`, which already takes source times; fix it upstream; or accept zero-width test spans and drop the TEL-SIG-09 test.
12. **Rename the BEP target span to a constant name** (`bazel.target`), keeping the label in the `bazel.target` attribute (TEL-SIG-08). This change goes through TEL-ATTR-09, because dashboards may group by span name.

### Deserves another research round

- **schema-evolution-and-time follow-ups.** The wave-2 dive closed five of the six items listed for it:
  - the dual-emit window (TEL-ATTR-09, condition-based, with real `weaver registry diff` output);
  - clock skew (TEL-TIME-03);
  - exemplars (TEL-SIG-20);
  - HTTP and process stability (TEL-ATTR-01: HTTP core Stable, `process.*` RC);
  - TEL-ATTR-09's severity (now MUST).

  Still open:
  - whether mixing Schema URLs across detectors breaks a Resource merge in practice (not addressed);
  - how JUnit XML and junit2otlp 0.1.2 carry per-test start times (UNVERIFIED in [evo] §11; decides owner decision 11);
  - whether each SDK derives span duration from a monotonic clock (UNVERIFIED in [evo] §10);
  - `OTEL_SEMCONV_STABILITY_OPT_IN` values beyond `http` and `database`, and which value wins when a plain and a `/dup` value are both set;
  - an OTTL function that truncates log timestamps at the gateway, which owner decision 8 needs;
  - the `spanmetrics` exemplar option, before TEL-SIG-20 covers Collector-derived metrics;
  - the Weaver `comparison_after_resolution` Rego input shape, which would let a policy replace `v_attr_21`'s jq.
- **collector-and-backends (wave 2).**
  - The `count` connector: its README says stateful and single-instance, but the experiment saw one datapoint per batch ([shape] §6 finding 5). Settle which is true at 0.166.0.
  - Measure `spanmetrics` with per-process `service.instance.id`, with and without `resource_metrics_key_attributes`.
  - Check whether Prometheus's OTLP path promotes `service.instance.id` to the `instance` label (bears on the TEL-SIG-03 long-running exception).
  - Track the `spanmetrics` `s` default flip.
  - Reproduce the Weaver gzip false pass on a newer Weaver, and file or find an upstream issue.
- **metric-sets (analysis).** Temporality for the in-process metrics TEL-SIG-02 still allows (services, batch jobs), and delta versus cumulative at the backend. The dive's "prefer delta for CLI metrics" ([evo] §12) applies only if the owner lifts TEL-SIG-02.
- **signal-shape, unmeasured.** Query time and memory cost of the three paths; the .NET and JS default-limit release versions (UNVERIFIED); the KubeCon EU 2026 capping talk (unread).
- **verification coverage.** SDK View attribute filters (TEL-SIG-03), YAML-aware parsing for TEL-SIG-05/06 instead of per-file counts, and a JUnit span-duration test (TEL-SIG-09). Second review: re-run `v_attr_21`'s fail-closed edits and `.changes[][]` path on a host with Weaver; decide whether `v_attr_06`'s compression message should fire for a Collector config that has no Weaver exporter (it does today); `v_sig_03` does not read Markdown recipes.
- **desktop-and-agent (wave 2).** GenAI semconv names in their new repository, before any AI-agent span rule.

## Sub-artifacts

- [telemetry-schema/attribute-vocabulary.md](telemetry-schema/attribute-vocabulary.md): stability map 1.39 to 1.45, resource set per use case, `service.instance.id`, safe `process.*`, CLI span shape, `cicd.*`/`vcs.*`, namespace rule, error recording, rename mechanics, the Weaver experiment, the fleet rename list.
- [telemetry-schema/signal-shape-and-cardinality.md](telemetry-schema/signal-shape-and-cardinality.md): wide events versus pillars, the signal table per use case, SDK cardinality limits per language, the 10,000-event three-path experiment, enforcement layers, units, Collector derivation.
- [telemetry-schema/schema-evolution-and-time.md](telemetry-schema/schema-evolution-and-time.md) (wave 2): stability map and moratorium, opt-in variable, schema processor, the Weaver baseline experiment, rename playbook, the rename-grep table, usage-schema versioning, clocks, skew, back-dated spans, log timestamps, exemplars. Spot-check corrections applied here.
- [telemetry-schema/scratch/schema-evolution-and-time/](telemetry-schema/scratch/schema-evolution-and-time/): toy registries `v1`-`v3`, `check.out`, `check-breaking.out`, live-check reports (`live-old/`, `live-typo/`, `live-new/`), `send.py`, `run-live.sh`.
- [telemetry-schema/scratch/attribute-vocabulary/](telemetry-schema/scratch/attribute-vocabulary/): Weaver registry, Rego naming policy, `toycli.py`, collector config, live-check outputs and exit codes.
- [telemetry-schema/scratch/signal-shape-and-cardinality/](telemetry-schema/scratch/signal-shape-and-cardinality/): `gen.py`, `collector.yaml`, `analyze.py`, `q.py`, `q.log`, `run.sh`.

## Key sources

Trimmed to 15 in the wave-2 revision. Rule rows keep their own citations.

- https://opentelemetry.io/docs/specs/semconv/general/naming/ (reverse domain, `otel.*` reserved, allowed characters)
- https://raw.githubusercontent.com/open-telemetry/semantic-conventions/v1.45.0/model/service/registry.yaml (`service.instance.id` uniqueness and UUID v1/v4 guidance)
- https://opentelemetry.io/docs/specs/semconv/cli/cli-spans/ (CLI span name, kind, exit-code error rule; Development)
- https://opentelemetry.io/docs/specs/semconv/general/recording-errors/ (status, `error.type`, exceptions as logs)
- https://opentelemetry.io/blog/2026/deprecating-span-events/ (span-event API deprecation announced, 2026-03-17)
- https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/trace/api.md (`AddEvent`/`RecordException` not yet deprecated; explicit start and end timestamps)
- https://opentelemetry.io/docs/specs/otel/versioning-and-stability/ (what Stable covers; renames only via schema files; the moratorium)
- https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/ (old-to-new HTTP names, `OTEL_SEMCONV_STABILITY_OPT_IN`, six-month floor)
- https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/schemaprocessor (Alpha, hard rename by default, `migration`)
- https://github.com/open-telemetry/weaver/blob/main/docs/usage.md (registry check, diff, live-check, `--fail-on`)
- https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/data-model.md (single-writer, overlapping cumulative streams)
- https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/metrics/sdk.md (cardinality limit 2000, overflow, exemplar defaults)
- https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/connector/spanmetricsconnector/README.md (limit 0, unit `ms`, resource key attributes)
- https://opentelemetry.io/docs/specs/otel/logs/data-model/ (`Timestamp` versus `ObservedTimestamp`)
- https://opentelemetry.io/docs/specs/otlp/ (unknown fields ignored; JSON nanoseconds as decimal strings)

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

## Revision log (wave 2, 2026-12-04)

Extended in place with [evo]. Its Spot-check corrections override the dive's body. Every new check was run on a seeded fixture (or the dive's toy registries) and on the seven fleet trees before landing.

| Item | Conflict or correction | Resolution |
|---|---|---|
| TEL-ATTR-09 window | The old ATTR-09 said one minor release plus six months. The dive's Summary says "one full retention window of the shortest dashboard"; its §6 says six months, or the longest lookback. | Replaced by a condition: no reader of the old name alone (`v_attr_09` with `OLD_KEYS`); the `coalesce` stays while the oldest supported client emits the old name. Reason: CLI binaries in the field keep emitting old names whatever the new release does, so no calendar window is correct. The dive's "shortest" is wrong by its own §6. |
| TEL-ATTR-09 step 3 | The old ATTR-09 required a `rename_attributes` entry in a schema file. | Dropped: the spec's moratorium forbids relying on schema transformations, and the processor is Alpha. The registry's `renamed_to` is the record, and `weaver registry diff` reads it (measured). |
| TEL-ATTR-09 severity | CONSIDER, pending wave 2. | MUST. It rests on spec text (stability contract, moratorium) and on measured Weaver behaviour, no longer on an argued window. |
| Dive SCH-06 (Rego comparison policy) | Input shape UNVERIFIED upstream. | Settled with a measured jq gate over `registry resolve` and `diff --format json` (`v_attr_21`). Rego stays in the research round. |
| Dive SCH-10 (`exclude = ["deprecated"]`) | Filter untested by the dive. | Replaced by `--fail-on none` plus a jq filter over `live_check.json`, run on `live-old/` (TEL-ATTR-06). |
| Dive SCH-11 `schema_version` | A bare key violates TEL-ATTR-04. | Renamed `<reverse-domain>.schema.version`; CONSIDER (no primary precedent). |
| Dive SCH-17 client day bucketing | The receiver sees arrival time, so client coarsening hides nothing. | TEL-TIME-04 keeps only the no-local-time rule; granularity is owner decision 8, applied at the first hop. |
| Dive SCH-16 nanosecond strings | Overlaps `TEL-PY-09` and `TEL-SH-04` (languages, landed). | Referenced, not restated. |
| Spot-check: `service.*` wording | The dive paraphrased "must never change". | Dated fact quotes "MUST NOT be ever changed". Allowed renames: attributes, metrics, span events. |
| Spot-check: 1.45.0 renames | Targets were unnamed in the dive. | `db.client.connection.limit`, `system.device.name` recorded in the rename-table note. |
| Spot-check: Weaver 0.29.0 | It also removed Rego `yaml.*` built-ins; minimum semconv is 1.28.0. | Added to Dated facts (any Rego policy must avoid them). |
| Spot-check: trace API | The spec adds that start MUST NOT be set explicitly when the API is called at the logical start. | TEL-TIME-02 limits explicit timestamps to converters and other after-the-fact producers. |
| TEL-SIG-08 coverage | `v_sig_08` missed hand-built OTLP JSON. | Pattern added; it found `bep_to_otlp.py:654` (ocx) and `:532` (ocx-mirror). |

## Review log (2026-12-04)

Second adversarial review, of the enforced ruleset and the verification script. Each finding was re-checked: semconv release notes (v1.27.0, v1.41.0), the HTTP and database migration pages, the blog post's front matter, and a run of the revised script over the seven fleet trees plus a seeded violating fixture and a compliant one. No rule ID was dropped or renumbered.

| Rule | Finding | Action |
|---|---|---|
| TEL-ATTR-05 rationale | Rename date wrong (said 1.41.0) | Fixed: renamed in 1.27.0 (2024-08-02, release notes confirmed), stabilised in 1.41.0; Dated facts row matches. |
| Dated facts: `OTEL_SEMCONV_STABILITY_OPT_IN` | `database` values cited to the HTTP page; "/dup wins" unsourced | Fixed: `database`, `database/dup` now cite the database migration page (fetched, lists both); "/dup wins" removed, precedence marked UNVERIFIED and added to the research round. TEL-ATTR-09 keeps all four values, each with its page. |
| Dated facts: Span Event API / TEL-ATTR-08 | Blog date unsourced; MUST rests on an announcement | Date confirmed (`date: 2026-03-17` in the post's front matter) and cited. Downgraded: span-event clause of TEL-ATTR-08 is SHOULD, the rest stays MUST; owner decision 6 reworded. |
| TEL-ATTR-03 / OBS-23 / TEL-PRIV-13 | One rule at three severities | Fixed: OBS-23 row raised to MUST; TEL-ATTR-03 states it is the single MUST and OBS-23 and TEL-PRIV-13 are pointers. TEL-PRIV-13 sits in telemetry-usage.md, outside this file: its SHOULD covers its sampling clauses; aligning its wording is a follow-up there. |
| TEL-ATTR-20: `http.flavor` | Mapped to two attributes; value change missing | Fixed: `network.protocol.version` only, `2.0` becomes `2`. All other rows rechecked against the migration page: correct. |
| TEL-TIME-01 / TEL-SIG-08 | Generic MUST | TIME-01 downgraded to SHOULD and rewritten as a per-language API and trap table; the lint scope is the project part. SIG-08 rejected: it keeps MUST because the fleet has a live violation (BEP span name) and the cost is measured. |
| TEL-ATTR-05 vs `v_attr_05` | One MUST, three failure causes | Fixed: `ocx.ci.*`, `ocx.git.*`, `ci.run_url` moved to `v_attr_04` part 4 (TEL-ATTR-04, bare prefix); `v_attr_05` keeps `process.parent.pid`, `process.arch`, `deployment.environment`. |
| ALL checks (dialect) | No file name on single-file batches; `v_attr_01` prints `1` on a compliant manifest; `for f in $(...)` splits on spaces | Fixed: `-H` on every `xargs ... grep`; `v_attr_01` part 1 per the reviewer (fixture: compliant manifest prints nothing); loops now `while IFS= read -r`; header states the `-A`/`-B` and `xargs -r` assumption and the newline-in-path limit. |
| TEL-ATTR-03 | Misses `install_id`, `MachineId`, device, user; no positive check | Fixed: reviewer's case-insensitive negative plus positive v4 check (tests excluded). Fixture flags both lines; ocx prints `state_store.rs` twice (the stale comment), grimoire 0. |
| TEL-ATTR-04 | Charset and prefix unchecked without Weaver; `*/model/*` default | Fixed: charset and prefix greps added (`PREFIX` variable, Weaver group ids allowed); `*/model/*.y*ml` dropped from the default. Fixture flags `sh.ocx.Offline-Mode` and `shocx.typo`. Part 4 also reads `key=value` lists, which the JUnit action and taskfile use; `ocx.toml` excluded. Fleet: ocx 18, ocx-mirror 17, grimoire 93 (grim.* pending owner decision 1). |
| TEL-ATTR-05 (noise) | Comments, tests, golden data match | Fixed: comment lines and `lint-allow` lines skipped, `*golden*` excluded (JSON cannot carry a marker). Fleet: ocx 6 (2 real, 4 tests to mark), grimoire 4 (passthrough tests to mark). |
| TEL-ATTR-06 | Same-line flag check misses multi-line `run: \|` | Fixed: per-file `grep -L` for `--fail-on`/`--format json`; fixture with a `\` continuation passes, one without flags prints. The jq window gate's precondition (`ref:` of `service.name`) is now stated in the row. |
| TEL-ATTR-08 | Blind to `addEvent(`, `.tsx`/`.jsx`/`.mjs`/`.cjs`, template literals | Fixed: `SRC` widened, `[aA]ddEvent\(` and `${` added; part 1 split into MUST (`error.message`) and SHOULD (span events). Fixture flags `addEvent` in `.tsx` and `` `E_${code}` ``. |
| TEL-ATTR-09 | Silent when `OLD_KEYS` unset; `*otel*.y*ml` hits vendored YAML | Fixed: Collector glob `*collector*.y*ml otelcol*.y*ml` plus a `receivers:`/`exporters:` test. Partly rejected: the `OLD_KEYS unset` reminder goes to stderr, because deprecated entries stay forever (TEL-ATTR-21) and a stdout line would fail the gate permanently. Part 1 now skips `.agents`, `.claude`, `.opencode` (grimoire-lore printed 2 research notes). |
| TEL-ATTR-21 | Fails open | Fixed: missing `weaver`/`jq`, failed or empty resolve and failed diff print on stdout (fail closed); no `BASE_REGISTRY` writes `skipped` to stderr. Not re-run: Weaver is absent on this host. |
| TEL-ATTR-22 | Inverted polarity; no function | Fixed: `v_attr_22` prints on violation. Kept out of `GATES` (CONSIDER); run by name after owner decision 9. |
| TEL-ATTR-20 (table) | `B` suffix not runnable; no left boundary | Fixed: table declared documentation only; column renamed "Alternation in `v_attr_20`", `B` removed, boundaries described once. |
| TEL-SIG-01 | `primary signal` phrase absent from every doc | Fixed: literal marker `Primary signal: event\|span`, `v_sig_01` with `TEL_DOCS`; outside `GATES` until a doc adopts it (today it prints every ocx and grimoire telemetry doc). |
| TEL-SIG-03 | Flags processors that delete the id; `-A8` leaks | Fixed: reviewer's indent-aware awk scoped to `connectors:`, with a per-file reset added. Fixture: `resource` processor deletes not flagged, `http.url` under `spanmetrics` flagged. |
| TEL-SIG-05 | Dead on the fleet | No command change; dead-on-fleet note and "commit the fixture" (owner decision 7) added to the row. |
| TEL-SIG-06 | Coarse per-file count | Accepted as a coarse gate; limits stated in the row; YAML-aware parsing stays in the research round. |
| TEL-SIG-07 | Misses single quotes and Go `WithUnit` | Fixed: reviewer's pattern. Fixture flags `unit='ms'`, `{ unit: 'ms' }`, `WithUnit("ms")`; fleet unchanged (ocx 1, ocx-mirror 1). |
| TEL-SIG-08 | `-A3` false hits; no file name | `-H` added. Anchoring at `;` not done: residual stated in the row, each Rust hit reviewed. |
| TEL-TIME-01 / TEL-TIME-04 | Same-line limit | No command change; the row states the two-step limit and names a unit test as the real gate. |
| TEL-TIME-02 | No locator | Fixed: `v_time_02` (locator, outside `GATES`); fixture prints a start-only converter, ocx prints nothing. |
| ATTR-07, SIG-04, SIG-09, SIG-20, TIME-03 | Test-only with no test name | Fixed: each row names its test home (or states none exists in the fleet); the dropped-or-routed paragraph lists every rule without a gating check. |
| `v_obs_12` / `v_obs_13` / `v_obs_22` | No rule row; `v_obs_13` not run; `v_obs_22` matches `security`, `curl` | Fixed: functions labelled with their [rust] OBS ids; header states `v_obs_13` is a locator outside `GATES`. `v_obs_22` rewritten (reviewer's pattern still missed `"url"` and failed on a closing quote): fixture flags `fetch_url` and `"url"`, not `security_check`, `curl_run` or a `url =` field. OBS-22 catalog row updated. |
