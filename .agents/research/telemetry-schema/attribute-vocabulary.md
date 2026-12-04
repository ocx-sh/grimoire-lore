---
title: "Resource, attribute and naming vocabulary for CLIs, CI steps and libraries"
topic: telemetry-schema / attribute-vocabulary
agent: deep-dive researcher (telemetry program, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 24
scope: >
  Covers which resource and span attributes a CLI, a CI step, a library and a
  200 ms process emit; naming of project extensions; error and exception
  recording; stability per area as of semconv 1.45.0 (2026-11-02); renaming
  without breaking dashboards; Weaver as the check for vocabulary rows, with a
  local experiment. Does not cover cardinality budgets (signal-shape-and-cardinality),
  CI trace-id derivation and reruns (ci-run-identity), env-var carrier mechanics
  (env-carrier), PII and the installation-id payload (identity-and-payload).
---

# Resource, attribute and naming vocabulary

## Contents

1. Summary
2. Findings
   1. Version and stability map as of 2026-12
   2. Resource set per use case (`service.*`, `telemetry.sdk.*`)
   3. Is a `service.instance.id` per process right?
   4. The safe `process.*` set
   5. CLI span shape while the convention is Development
   6. The safe `cicd.*` and `vcs.*` set while Release Candidate
   7. Namespace rule for project attributes
   8. Error and exception recording after span events
   9. Rename and migration mechanics
   10. Weaver as the vocabulary check (experiment)
   11. Fleet divergence and the rename list (owner finding)
   12. Settling scout conflicts 1 and 4
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Pin vocabulary to one semconv release (1.45.0, 2026-11-02) and write it in the registry manifest; every stability claim in a rule is dated "as of semconv 1.45.0".
- `service.name`, `service.namespace`, `service.instance.id`, `service.version`, `telemetry.sdk.*`, `deployment.environment.name` and `error.type` are Stable; everything under `process.*`, `cicd.*`, `vcs.*` is Release Candidate (none Stable); the CLI span convention and exception event name/severity are Development.
- Set `service.name` explicitly in every process; the SDK default is `unknown_service:<executable>` and in CI that yields `unknown_service:bash`-style names that cannot be joined.
- Use one `service.name` per shipped program (`ocx`, `grim`), not per command, and not per CI step; put the CI step in `cicd.pipeline.task.name`.
- A per-process random `service.instance.id` is spec-legal and right for traces and logs; drop it from metric resources at the Collector, because concurrent short processes make it a series-per-invocation label.
- Never use `service.instance.id` for the machine or install identity; that is a project attribute (`sh.ocx.installation.id`).
- Safe `process.*` for a CLI resource or span: `process.pid`, `process.executable.name`, `process.exit.code`, `process.parent_pid` (spelled with an underscore), optional `process.runtime.*`; never `process.command_line` or `process.command_args` by default (the registry says SHOULD NOT collect without sanitisation).
- CLI span: name `{process.executable.name}`, kind `INTERNAL`, `process.exit.code` required, `error.type` required if and only if the exit code is non-zero; follow it as a shape, but mark the rule "Development" and expect renames.
- The CLI-spans page leaves context propagation as a TODO ([semconv issue 1612](https://github.com/open-telemetry/semantic-conventions/issues/1612)); a rule follows the Stable env-carrier spec for mechanics and treats the CLI page as silent on propagation (finding 12).
- `cicd.pipeline.run.id` exists in the registry (Release Candidate, string); no `cicd.pipeline.run.attempt` exists in 1.45.0, so the attempt is a project attribute.
- Project attributes use the reverse-domain prefix (`sh.ocx.*`); the application-name prefix is allowed by the naming page but collides across a fleet; `otel.*` and any existing semconv namespace are off limits as prefixes.
- Errors: span status `Error` plus low-cardinality `error.type`; never `error.message` (deprecated in 1.40.0); exceptions go to log records, not `RecordException` or `AddEvent` (span event API deprecated).
- Treat `exception.message` and stack traces as sensitive: off by default, the 1.40.0 release note adds the sensitivity warning.
- `OTEL_SEMCONV_STABILITY_OPT_IN` is an instrumentation-library migration switch (HTTP `http`, `http/dup`), not a way to rename your own attributes; the exception switch is `OTEL_SEMCONV_EXCEPTION_SIGNAL_OPT_IN` (`logs`, `logs/dup`).
- Rename your own attribute in three steps: dual-emit old and new, move dashboards, then stop emitting the old after at least six months; declare it in a schema file with `rename_attributes`.
- Verify vocabulary with `weaver registry check -r <registry> -p <policies>` (static) and `weaver registry live-check` fed by a real Collector (dynamic); exit 1 on a misspelt attribute was reproduced.
- Weaver 0.29.0 gRPC ingest rejects gzip: a Collector `otlp` exporter pointing at it needs `compression: none`.
- The fleet needs five renames now (finding 11): `process.arch`, `process.parent.pid`, `ocx.ci.run_id`, `grim.installation.id`, and the `ocx.git.*` / `ci.run_url` JUnit and BEP attributes.

## Findings

### 1. Version and stability map as of 2026-12

Releases 1.39.0 to 1.45.0, dates from the [GitHub releases API](https://api.github.com/repos/open-telemetry/semantic-conventions/releases) (queried 2026-12-04; scratch `release-v*.md`):

| Version | Date | Relevant change (from the release bodies, [releases](https://github.com/open-telemetry/semantic-conventions/releases)) |
|---|---|---|
| 1.39.0 | 2026-01-12 | `peer.service` deprecated, `service.peer.name` introduced |
| 1.40.0 | 2026-02-19 | `error.message` deprecated; exception recording no longer via span events; `OTEL_SEMCONV_EXCEPTION_SIGNAL_OPT_IN` introduced; `exception.message` flagged as possibly sensitive |
| 1.41.0 | 2026-04-28 | `deployment.environment.name` Stable (enum Production, Staging, Test, Development); `process.executable` moved to its own entity; `process.pid` and `process.creation.time` become Required (identity); `cicd.pipeline.task.run.id` uniqueness clarified |
| 1.43.0 | 2026-07-03 | `cicd`, `vcs` and process metrics/entity promoted to Release Candidate |
| 1.45.0 | 2026-11-02 | `service.peer.name` and `.namespace` deprecated in favour of `server.service.*` / `client.service.*` |

Stability map as of semconv 1.45.0, each row read from the cited page:

| Area | Level | Evidence |
|---|---|---|
| `service.name`, `.namespace`, `.instance.id`, `.version` | Stable | [service registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/service/), [raw model v1.45.0](https://raw.githubusercontent.com/open-telemetry/semantic-conventions/v1.45.0/model/service/registry.yaml) |
| `service.criticality` | Alpha | service registry |
| `service.peer.name` / `.namespace` | Deprecated (1.45.0) | service registry |
| `telemetry.sdk.name/language/version` | Stable, Required | [resource page](https://opentelemetry.io/docs/specs/semconv/resource/) |
| `deployment.environment.name` | Stable since 1.41.0 | release 1.41.0 body |
| `error.type` | Stable | [error registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/error/) |
| `error.message` | Deprecated since 1.40.0 | error registry, release 1.40.0 |
| `exception.type/message/stacktrace` (log record) | Stable attributes; event name and severity Development | [exceptions on logs](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/) |
| `process.*` | Release Candidate (no attribute Stable) | [process registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/process/) |
| CLI spans | Development; propagation section is a TODO | [cli-spans](https://opentelemetry.io/docs/specs/semconv/cli/cli-spans/) |
| `cicd.*` registry and CI/CD spans | Release Candidate (`error.type` inside is Stable) | [cicd registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/), [cicd spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/) |
| `vcs.*` | Release Candidate; `vcs.repository.ref.*` and `vcs.repository.change.*` Deprecated | [vcs registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/vcs/) |
| Schema file format and Schema URL | Stable | [schemas spec](https://opentelemetry.io/docs/specs/otel/schemas/) |
| Resource SDK | Stable; entities and entity-aware merge Development | [resource SDK](https://opentelemetry.io/docs/specs/otel/resource/sdk/) |
| Env-var context carrier | Stable (raw page Status line) | [env-carriers.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md) |
| Span event API (`AddEvent`, `RecordException`) | Deprecated, no removal date | [blog](https://opentelemetry.io/blog/2026/deprecating-span-events/) |

The registry does not remove attributes: "Attributes, metrics, and events SHOULD NOT be removed from semantic conventions regardless of their maturity level" ([naming](https://opentelemetry.io/docs/specs/semconv/general/naming/)), and group stability "MUST NOT change from `stable` to any other level" ([groups](https://opentelemetry.io/docs/specs/semconv/general/semantic-convention-groups/)). So a Release Candidate or Development name can be renamed or deprecated, but a Stable one cannot be dropped. A rule that pins `process.*` and `cicd.*` must therefore expect renames and must carry a re-check date.

### 2. Resource set per use case

Facts: `service.name` is Stable and "MUST be the same for all instances of horizontally scaled services"; if the process executable name is unavailable the SDK sets `unknown_service`, and the first fallback is `unknown_service:<executable>` such as `unknown_service:bash` ([service registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/service/), [raw](https://raw.githubusercontent.com/open-telemetry/semantic-conventions/v1.45.0/model/service/registry.yaml)). `service.namespace` groups related services and an empty value counts as unset. `service.version` is a string with no defined format ([resource page](https://opentelemetry.io/docs/specs/semconv/resource/): "may be a semantic version, a Git hash, or another build string"). `telemetry.sdk.name`, `.language`, `.version` are Required and set by the SDK; only an official SDK may use `opentelemetry` as the name.

Decision (engineering recommendation built on those facts):

| Use case | `service.name` | `service.namespace` | `service.version` | `service.instance.id` | Notes |
|---|---|---|---|---|---|
| CLI (`ocx`, `grim`) | the program name, fixed in code | product family, e.g. `ocx` | the release version (SemVer) | per-process random UUID v4, traces and logs only | `telemetry.sdk.*` from the SDK; add `process.*` set (finding 4) |
| CI step running a CLI | same as the CLI (the step is not a service) | same | same | per-process UUID | add `cicd.pipeline.*`, `vcs.*` (finding 6); the step name goes in `cicd.pipeline.task.name` |
| CI step with no SDK (shell script, action wrapper) | a fixed name for the action, e.g. `ocx-ci-action` | same family | the action ref (tag or sha) | omit | emits only what it can compute; never leave `unknown_service` |
| Library | none: a library never sets `service.name`; it takes the host's resource and sets only the instrumentation scope name and version | n/a | n/a | n/a | the OTel Python/Go/Rust SDKs build the resource at the application, not the library |
| Long-running service | stable logical name | team/product | build version | UUID per instance, stable for process life | metrics keep the instance id |
| Test runner or batch job (JUnit exporter, BEP converter) | a name per tool (`ocx-tests`, `bep-to-otlp`) | same family | tool version | omit unless concurrent | the fleet already does this (`service.name=ocx-tests`, [fleet-inventory.md](../telemetry-audit/fleet-inventory.md) line 182) |

`deployment.environment.name` is Stable since 1.41.0 with well-known values `production`, `staging`, `test`, `development` (release 1.41.0 body; the body capitalises them). Set it from the pipeline (CI sets `test` or `production` per job), never derive it from a hostname.

### 3. Is a `service.instance.id` per process right?

The Stable note: the `service.namespace,service.name,service.instance.id` triplet "MUST be globally unique"; the id "helps to distinguish instances of the same service that exist at the same time"; SDKs "are recommended to generate a random Version 1 or Version 4 UUID, but are free to use an inherent unique ID as the source of this value if stability is desirable" (then UUID v5 under namespace `4d63009a-8d0f-11ee-aad7-4c796ed8e320`); and the underlying data, such as a pod name, "should be treated as confidential" ([raw model v1.45.0](https://raw.githubusercontent.com/open-telemetry/semantic-conventions/v1.45.0/model/service/registry.yaml), scratch `service-registry-v1.45.0.yaml` lines 47-73).

Consequence for a 200 ms CLI: two `ocx` invocations that overlap on one runner are two instances that exist at the same time, so a shared constant id would violate the MUST. A per-process random UUID is the spec-compliant default. The cost is on metrics: if the resource attribute becomes a metric label (Prometheus-style backends promote resource attributes), each invocation creates a new series. So:

- Traces and logs: keep the per-process UUID; it is cheap and lets one process's records join.
- Metrics: delete `service.instance.id` in the Collector (a `resource` or `transform` processor) before storage. This is a recommendation, not a spec statement; the cardinality dive owns the budget.
- Do not reuse it as an installation or machine id. `sh.ocx.installation.id` is a different fact (stable across runs, per machine) and is a project attribute (finding 11). Spec guidance on confidentiality of the "inherent unique ID" source also argues against deriving the instance id from machine-id: use random v4.

### 4. The safe `process.*` set

Every `process.*` attribute is Release Candidate; none is Stable ([process registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/process/), fetched 2026-12-04). 1.41.0 made `process.pid` and `process.creation.time` Required identity attributes of the process entity and moved `process.executable.*` into its own entity (release 1.41.0 body).

Safe to emit by default on a CLI: `process.pid`, `process.executable.name`, `process.exit.code` (span), `process.parent_pid`, `process.runtime.name` / `.version`, `process.interactive`, `process.creation.time`.

Do not emit by default: `process.command_args` and `process.command_line` ("SHOULD NOT be collected by default unless there is sanitization that excludes sensitive data"), `process.environment_variable.<key>`, `process.owner`, `process.user.name`, `process.real_user.name`, `process.working_directory`, `process.title`, `process.executable.path` (all can carry user names or paths; the registry marks only the first two explicitly, the rest are "not addressed", so treat them as sensitive by judgment, UNVERIFIED as a spec statement).

Incorrect and correct spelling, confirmed by Weaver against the 1.45.0 registry (finding 10):

```text
process.parent.pid   -> 'does not exist in the registry'   (ocx today)
process.parent_pid   -> registry name (RC)
process.arch         -> 'does not exist in the registry'   (ocx today)
host.arch            -> registry name; grim already uses it
```

### 5. CLI span shape while Development

From the page ([cli-spans](https://opentelemetry.io/docs/specs/semconv/cli/cli-spans/), raw [cli-spans.md](https://raw.githubusercontent.com/open-telemetry/semantic-conventions/main/docs/cli/cli-spans.md) lines 7, 24, 31): "**Status**: Development"; "**Span name** SHOULD be set to {process.executable.name}"; "An Error is defined as when the `{process.exit.code}` attribute is not 0"; callee span kind `INTERNAL`, caller span kind `CLIENT`; span status follows the Recording Errors document.

| Attribute | Level on the page | Stability |
|---|---|---|
| `process.executable.name` | Required | rc |
| `process.exit.code` | Required | rc |
| `process.pid` | Required | rc |
| `error.type` | Conditionally Required "if and only if process.exit.code is not 0" | Stable |
| `process.command_args` | Recommended | rc |
| `process.executable.path` | Recommended | rc |

Rule shape: the callee span is `INTERNAL` named after the executable, `process.exit.code` on every run, `error.type` only on non-zero exit, status `Error` only on non-zero exit and unset otherwise ([recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/): status "MUST be left unset" on success). Do not put the subcommand in the span name; the page wants a low-cardinality name and `{process.executable.name}` is the default; the subcommand goes in a project attribute (`sh.ocx.command.name`), a closed set. If a tool wants a different name it "SHOULD document it" (raw cli-spans.md line 26).

Recommended `error.type` values for exit codes: the page prescribes none. Use a closed project set (`usage`, `not_found`, `network`, `auth`, `internal`), with `_OTHER` as the Stable well-known fallback ([error registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/error/)). Never put the exit code in `error.type` unless the set is closed.

### 6. The safe `cicd.*` and `vcs.*` set while Release Candidate

Registry facts ([cicd](https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/), [vcs](https://opentelemetry.io/docs/specs/semconv/registry/attributes/vcs/), fetched 2026-12-04): every `cicd.*` attribute is Release Candidate and string-typed. `cicd.pipeline.run.id` ("Unique ID of a pipeline run within the CI/CD system", example `120912`), `cicd.pipeline.name`, `cicd.pipeline.result`, `cicd.pipeline.run.state`, `cicd.pipeline.run.url.full`, `cicd.pipeline.task.name`, `cicd.pipeline.task.run.id`, `cicd.pipeline.task.run.result`, `cicd.pipeline.task.run.url.full`, `cicd.pipeline.task.type`, `cicd.worker.*`. There is no attempt or retry attribute in the 1.45.0 registry. CI/CD span page: the pipeline run is a `SERVER` span, a task run an `INTERNAL` span, and `cicd.pipeline.task.name`, `.run.id`, `.run.url.full` "SHOULD be provided at span creation time" because they matter for sampling; the page "says nothing about retries or attempts, or about context propagation" ([cicd spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/)). The run-span attribute table lists only `cicd.pipeline.result`, `error.type`, `cicd.pipeline.action.name`; the run id is defined in the registry, not in that span table.

vcs: `vcs.repository.url.full`, `vcs.repository.name`, `vcs.ref.head.name`, `vcs.ref.head.revision`, `vcs.ref.head.type`, `vcs.ref.base.*`, `vcs.change.id`, `vcs.provider.name` (`github`, `gitlab`, `gitea`, `bitbucket`), `vcs.owner.name`. Deprecated: `vcs.repository.ref.name` (use `vcs.ref.head.name`), `.ref.revision` (use `vcs.ref.head.revision`), `.ref.type`, `vcs.repository.change.id` and `.title`.

Safe default for a CI step resource (all are in the 1.45.0 registry pages read above; Weaver live-check in the experiment exercised only `cicd.pipeline.run.id` and `vcs.repository.url.full`): `cicd.pipeline.run.id`, `cicd.pipeline.name`, `cicd.pipeline.task.name`, `cicd.pipeline.task.run.id`, `cicd.pipeline.run.url.full`, `vcs.repository.url.full`, `vcs.ref.head.name`, `vcs.ref.head.revision`, `vcs.provider.name`. Hold back: `vcs.change.title` (free text a contributor controls) and `cicd.worker.*` (host identity).

Attempt id: no semconv attribute. Use a project attribute `sh.ocx.ci.run_attempt` (int) fed from `GITHUB_RUN_ATTEMPT`. `cicd.pipeline.run.id` alone is not unique across reruns on GitHub (same run id, incremented attempt, [invocation-chains.md](../telemetry-audit/invocation-chains.md) line 168); how traces derive from it is the ci-run-identity dive's decision.

### 7. Namespace rule for project attributes

[Naming](https://opentelemetry.io/docs/specs/semconv/general/naming/): names lowercase, dot-delimited namespaces, snake_case inside a component; for company-specific names "it is recommended to prefix the new name by your company's reverse domain name, e.g. `com.acme.shopname`"; for application-specific names prefix with the application name; do not use an existing semconv namespace as a prefix; `otel.*` is reserved for the OpenTelemetry specification.

Rule for the fleet: the reverse domain (`sh.ocx.*`) for anything exported to a shared backend or read by another repository; the application prefix only for attributes no other repository will ever read. The two fleet cases: `sh.ocx.*` (ocx) follows the rule; `grim.*` and `ocx.*` (JUnit exporter) follow the weaker form. The Weaver experiment shows why the stronger form is checkable: a typo inside `sh.ocx` is caught as `extends_namespace` ("Attribute key 'sh.ocx.pacakge.count' collides with existing namespace 'sh.ocx'"), because the registry owns the whole prefix.

Which reverse domain grim uses is an owner decision (UNVERIFIED which domain the grimoire project controls); the rule is the shape, not the name.

### 8. Error and exception recording after span events

Facts:

- Span: set status `Error` and `error.type`; on success leave status unset and omit `error.type`; "It's NOT RECOMMENDED to duplicate status code or `error.type` in span status description"; when failure is an exception the description "SHOULD be set to the exception message" ([recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/)).
- `error.type` "SHOULD be predictable, and SHOULD have low cardinality"; fallback `_OTHER`; wrappers may be unwrapped ([error registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/error/)).
- `error.message` is Deprecated, "not recommended for metrics or spans, due to unbounded cardinality" (same page; release 1.40.0).
- Exceptions: "instrumentation SHOULD record this exception as a log record", do not record twice, do not record handled or retried errors on the operation span ([recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/)). Log-record attributes `exception.type`, `exception.message`, `exception.stacktrace`; `exception.message` "may contain sensitive information"; the log record "MUST be associated with the corresponding span context" ([exceptions on logs](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/)).
- The Span Event API (`Span.AddEvent`, `Span.RecordException`) is deprecated: "New code should write events as logs that are correlated with the current span"; no dates, no per-language status ([blog](https://opentelemetry.io/blog/2026/deprecating-span-events/), no publication date on the page).
- `OTEL_SEMCONV_EXCEPTION_SIGNAL_OPT_IN`: `logs` (logs only), `logs/dup` (both); unset means span events continue; instrumentation should keep its major version at least six months after emitting both ([exceptions on logs](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/)).

Decision for the fleet:

```text
Incorrect (outdated idiom, 2025 and earlier)
  span.record_exception(err)               # span event, deprecated API
  span.set_attribute("error.message", m)   # deprecated attribute, unbounded
  span.set_attribute("error.type", str(err))   # unbounded
Correct (as of 1.45.0)
  span.set_status(ERROR)                   # description: fixed template or omitted
  span.set_attribute("error.type", "not_found")   # closed set or exception class
  logger.error(..., exc_type, exc_stack off by default)   # log record with exception.type
```

The C# rule `CS-OBS-21` (set status Error with a fixed template, `error.type` the exception full name; [catalog-inventory.md](../telemetry-audit/catalog-inventory.md) line 108) deviates from the spec's "status description SHOULD be the exception message". The deviation is justified: the 1.40.0 release added "`exception.message` may contain sensitive information", and the spec's own text says not to duplicate `error.type` in the description. Record the deviation in the rule, not silently. For `exception.stacktrace` and `exception.message`: emit only on a local or opt-in debug path, never in default usage telemetry.

### 9. Rename and migration mechanics

- `OTEL_SEMCONV_STABILITY_OPT_IN` is per-area: `http` (stable only) and `http/dup` (both old and stable); unset means "continue emitting whatever version of the old" conventions; it "is only intended to be used when migrating from an experimental semantic convention" to its first stable form; instrumentations should maintain their old major version "for at least six months after it starts emitting both sets" ([HTTP migration](https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/)). The page gives no precedence rule or comma-list syntax (the generic "stability migration" page I tried returned 404, so an area-independent description is UNVERIFIED). Use it only to configure third-party instrumentation; it does not rename your own attributes.
- For project attributes use the schema file: `file_format: 1.1.0`, `versions: { <ver>: { all|resources|spans|span_events|metrics|logs: { changes: [ { rename_attributes: { attribute_map: { old: new } } } ] } } }`; converting X to Y applies each version in range one by one, `all` first; schema files are immutable once published; the Schema URL's last path segment is the version ([schemas](https://opentelemetry.io/docs/specs/otel/schemas/), [file format 1.1.0](https://opentelemetry.io/docs/specs/otel/schemas/file_format_v1.1.0/)). When two merged resources have different non-empty Schema URLs it is "a merging error" ([resource SDK](https://opentelemetry.io/docs/specs/otel/resource/sdk/)), so a fleet must not mix schema URLs inside one resource.
- Semconv itself deprecates rather than deletes (finding 1), so the old name keeps resolving in the registry.

Migration rule for a project-owned attribute (engineering recommendation): (1) add the new name to the registry as `development`, mark the old `deprecated` with `renamed_to`; (2) dual-emit both for at least one minor release and six months, mirroring the spec's six-month floor; (3) add a `rename_attributes` entry in the schema file and bump the schema version; (4) update every query and dashboard to read `coalesce(new, old)` during the window; (5) stop emitting the old. Weaver `registry diff --baseline-registry <old>` shows the delta to review ([usage](https://github.com/open-telemetry/weaver/blob/main/docs/usage.md)); I did not run `diff` (UNVERIFIED output).

### 10. Weaver as the vocabulary check (experiment)

Setup (scratch `.agents/research/telemetry-schema/scratch/attribute-vocabulary/`):

- Weaver 0.29.0 (released 2026-12-03, GitHub latest at fetch), `weaver-x86_64-unknown-linux-musl`, installed in `~/.cache/research-lang/telemetry-tools/weaver/`.
- Registry `registry/` with `manifest.yaml` (`file_format: definition_manifest/2.0`, dependency on semconv 1.45.0 via `https://github.com/open-telemetry/semantic-conventions/archive/refs/tags/v1.45.0.zip[model]`), six project attributes `sh.ocx.command.name`, `.installation.id`, `.ci.provider`, `.interactive`, `.package.count`, `.offline`, one span group `span.sh.ocx.command`, and one resource group importing `service.*`, `telemetry.sdk.*`, `cicd.pipeline.run.id`, `vcs.repository.url.full`, `process.pid`, `host.arch`, `os.type`.
- Toy CLI `toycli.py` (Python 3.14, `opentelemetry-sdk` 1.45.3, OTLP/HTTP) emitting one CLI span, export through `otel/opentelemetry-collector-contrib` 0.166.0 (`--network host`, `otlp` exporter to Weaver gRPC), Weaver `live-check` listening on gRPC 51317.

Commands, observed output and exit codes:

| Command | Result |
|---|---|
| `weaver registry check -r registry` | exit 0; 71 "`definition/2` is not yet stable" warnings from the upstream dependency, 0 errors (`check.out`) |
| `weaver registry check -r registry -p policies` (own Rego `after_resolution` naming policy) | exit 0 |
| same, registry edited to `sh.ocx.Offline-Mode` | without `-p`: exit 0 (naming not enforced by default); with `-p policies`: exit 1, "1 violations found" (`check-bad-policy.out`) |
| `weaver --future registry check -r registry` | exit 1: `--future` turns upstream semconv groups' missing `requirement_level` into errors, unusable with the upstream dependency |
| `weaver registry live-check -r registry --otlp-grpc-port 51317 --otlp-http-port 51319 --admin-port 51320 --inactivity-timeout 6 --format json -o live-typo`, span with `sh.ocx.pacakge.count` | exit 1; 1 violation `extends_namespace` + 1 `missing_attribute`: "Attribute 'sh.ocx.pacakge.count' does not exist in the registry"; "collides with existing namespace 'sh.ocx'" |
| same, correct spelling | exit 0; 11 `not_stable` improvements (RC and Development attributes), coverage 0.85 |
| same, fleet-style resource (`process.arch`, `process.parent.pid`, `host.arch`) | exit 1; `process.arch` and `process.parent.pid` "does not exist in the registry" plus `extends_namespace` for both; `host.arch` accepted |

Findings from the run:

- Weaver's `live-check` defaults: `--fail-on violation`. `improvement`-level advice (a Release Candidate or Development attribute is "not stable") never fails the build at the default. Use `--fail-on improvement` only if you want to forbid non-Stable attributes (not recommended while `process.*` and `cicd.*` are RC).
- An attribute must be referenced from a group in the registry (`ref:` or defined) to be "known"; the dependency alone is not enough. First attempt flagged `service.name` and `telemetry.sdk.*` as "does not exist in the registry" (exit 1) until a resource group referenced them. A resource group is therefore mandatory in a vocabulary registry.
- Weaver's gRPC OTLP receiver answered the Collector with `rpc error: code = Unimplemented desc = Content is compressed with gzip which isn't supported`; the Collector's default exporter compression is gzip. Set `compression: none` on the exporter (`collector.yaml`). With the default, spans were silently dropped and `live-check` reported 0 entities, exit 0: a false pass. A CI check must assert `total_entities_by_type.span >= 1` in `live_check.json`.
- `weaver registry live-check` binds HTTP 4318 by default (not only gRPC); on a shared host this collides; pass `--otlp-http-port`. Weaver also downloads the dependency zip on every run (about 13 s total execution).
- `-o <dir>` writes `<dir>/live_check.json` with `statistics.total_advisories`, `highest_advice_level_counts`, `advice_message_counts`, `registry_coverage`.
- `weaver registry check` exit codes beyond 0 are undocumented on the usage page; observed 1 on a policy violation or a `--future` error.

The experiment demonstrates both halves of the vocabulary check: `check` proves the registry is self-consistent and (with a policy) properly named; `live-check` proves the emitting code only uses attributes the registry knows. Neither catches a wrong value (a correct name with a wrong unit).

### 11. Fleet divergence and the rename list (owner finding)

Evidence: ocx emits `process.arch` and `process.parent.pid` (`ocx-sh/ocx/crates/ocx_telemetry/src/keys.rs:9,15`; `RESOURCE_JOIN_KEYS` at `:22`; also in the execution-record probes `crates/ocx_package_manager/src/record/environment.rs:33,35,126`); grim emits `host.arch` (`grimoire-rs/grimoire/src/telemetry/payload.rs:24`) and `grim.installation.id` (`:25`) where ocx emits `sh.ocx.installation.id` (`resource.rs:76`); the JUnit exporter emits `ocx.suite`, `ocx.source`, `ocx.os`, `ocx.git.sha`, `ocx.git.branch`, `ocx.ci.run_id`, `ocx.ci.job`; the BEP converter emits `ocx.source` and `ci.run_url` ([fleet-inventory.md](../telemetry-audit/fleet-inventory.md) lines 180-183) while the CLI emits `cicd.pipeline.run.id`.

Owner finding: the fleet writes two vocabularies for the same facts, and Weaver confirms that two of the ocx names are not in semconv 1.45.0. The decision and renames:

| Today | Where | Rename to | Reason |
|---|---|---|---|
| `process.arch` | ocx `keys.rs`, `environment.rs` | `host.arch` | Weaver: not in registry; grim already uses `host.arch`; value spelling (`amd64`, `arm64`) follows the registry |
| `process.parent.pid` | ocx `keys.rs`, `environment.rs` | `process.parent_pid` | Weaver: not in registry; registry name is `process.parent_pid` |
| `ocx.ci.run_id` | JUnit exporter (`test-telemetry/action.yml:125-132`) | `cicd.pipeline.run.id` | same fact the CLI already emits as `cicd.pipeline.run.id` |
| `ocx.ci.job` | JUnit exporter | `cicd.pipeline.task.name` | the CLI maps the job to the task name (`ci.rs:57-80`) |
| `ci.run_url` | BEP converter | `cicd.pipeline.run.url.full` | registry attribute exists |
| `ocx.git.sha`, `ocx.git.branch` | JUnit exporter | `vcs.ref.head.revision`, `vcs.ref.head.name` | registry names |
| `ocx.os` | JUnit exporter | `os.type` | ocx already emits `os.type` |
| `grim.installation.id` | grim `payload.rs:25` | `<reverse-domain>.installation.id`, owner decision; ocx keeps `sh.ocx.installation.id` | the reverse-domain rule (finding 7); two products, two ids; do not merge them |
| `grim.command.name`, `grim.ci`, `grim.scope`, `grim.clients` | grim events | reverse-domain prefix with the same owner decision | same |
| `ocx.suite`, `ocx.source` | JUnit, BEP | `sh.ocx.test.suite`, `sh.ocx.source` | consistent prefix |

Keep: `service.name`, `service.version`, `process.pid`, `host.name` (privacy to be decided by identity-and-payload), `os.type`, `process.exit.code`, `error.type`, `sh.ocx.interactive`, `sh.ocx.ci.provider`, `sh.ocx.installation.id`. `RESOURCE_JOIN_KEYS` (`[PROCESS_PID, PROCESS_PARENT_PID, HOST_NAME, OS_TYPE, PROCESS_ARCH]`) must follow the renames; during the window it must contain both spellings or the join silently loses rows.

Catalog row alignment: `OBS-20` ("field names come from OpenTelemetry semantic conventions where one exists", [catalog-inventory.md](../telemetry-audit/catalog-inventory.md) line 100) is right but unenforced; the experiment gives it a mechanical check (Weaver). `CS-OBS-20` (closed allow-list) is the registry; `CS-OBS-17` (one `ActivitySource` per library) maps to the instrumentation scope, which is not a resource attribute; `CS-OBS-21` is addressed in finding 8. `OBS-23`'s separate `run_id` UUID per invocation duplicates the trace id in a CLI span; in CI use `cicd.pipeline.run.id` plus `sh.ocx.ci.run_attempt`, and treat the trace id as the invocation id.

### 12. Settling scout conflicts 1 and 4

Conflict 4 (does `cicd.pipeline.run.id` exist): yes. The [cicd registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/) lists `cicd.pipeline.run.id`, type string, Release Candidate, "Unique ID of a pipeline run within the CI/CD system", example `120912`. The [CI/CD spans page](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/) pipeline-run table does not list it (only `cicd.pipeline.result`, `error.type`, `cicd.pipeline.action.name`), which is why practitioners and shifts saw "the run span defines no run id". Both are true: the attribute exists, the span table does not require it. I did not read the ci-run-identity dive (not present in the tree at fetch time).

Conflict 1 (env-carrier Stable versus CLI-spans propagation TODO), the canonical scout's surprise. Quotes:

- Raw `env-carriers.md`: "**Status**: [Stable](../document-status.md)" and "Language implementations MUST NOT spawn child processes as part of environment variable context propagation" ([raw](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md)).
- Raw cli-spans.md line 11: `<!-- TODO: context propagation https://github.com/open-telemetry/semantic-conventions/issues/1612 -->`; the rendered page has the section heading with no body; page status Development. The issue "CLI spans: add section on the context propagation" has been open since 2025-01-19 ([issue 1612](https://github.com/open-telemetry/semantic-conventions/issues/1612), state `open`, queried 2026-12-04).

They are not in conflict: they answer different questions. The env-carrier spec defines the carrier mechanics (key normalisation, an opaque string carrier; "MUST NOT spawn child processes" binds the SDK implementation, not the tool). It names no mandatory environment variables; `TRACEPARENT` appears only in a Windows case-insensitivity note, so the variable name comes from the W3C propagator, not from this page. The CLI-spans convention defines span shape and is silent on whether a CLI span is a child of an inbound `TRACEPARENT`, and on whether to inject one into children. A rule follows: (a) env-carrier for mechanics, and treats it as Stable as of the raw page on 2026-12-04; (b) for the CLI span, "extract a parent from the carrier if the tool opts in; if absent, start a root span" as a project rule (not a semconv requirement); (c) cites issue 1612 as the open gap, so the rule carries a re-check trigger when that issue closes. The `CS-OBS-29` ban on injecting `TRACEPARENT` is a statement about a tool that does not read it, not about the spec status.

## Normative guidance candidates

1. Pin the vocabulary release: the registry manifest depends on one semconv tag (today `v1.45.0`); bump only in a reviewed commit. Rationale: renames in RC/Development areas land in minor releases. Verify: `git ls-files -z '*manifest.yaml' | xargs -0 -r grep -E 'semantic-conventions/archive/refs/tags/v[0-9]+\.[0-9]+\.[0-9]+'` returns exactly one pinned tag per registry (no `main`, no `latest`).
2. Every process sets `service.name` explicitly; never rely on the SDK default. Rationale: default is `unknown_service:<exe>`. Verify: `git ls-files -z '*.rs' '*.py' '*.ts' '*.cs' '*.go' | xargs -0 -r grep -l -E 'TracerProvider|MeterProvider|LoggerProvider|Resource'` then confirm each file also matches `service.name|OTEL_SERVICE_NAME|ServiceName`; in a live trace run `jq` on the export and assert no `service.name` starts with `unknown_service`.
3. `service.name` is the program name, never the command, CI step or workflow; CI step identity goes in `cicd.pipeline.task.name`. Rationale: service.name must be shared by all instances. Verify: Weaver live-check with a registry-owned check, or reading heuristic: one distinct `service.name` per shipped binary.
4. A library never sets `service.name` or builds a Resource; it names its instrumentation scope only. Rationale: the host application owns the resource. Verify: `git ls-files -z '*.cs' '*.py' '*.rs' | xargs -0 -r grep -n -E 'service\.name|ServiceName\(|Resource::builder|Resource\.Create'` in library crates must be empty.
5. Set `service.instance.id` to a random UUID v4 per process for traces and logs; delete it from metric resources at the Collector; never use it for machine or install identity. Rationale: spec requires uniqueness for concurrent instances; metrics label explosion. Verify: Collector config contains a `resource` or `transform` processor deleting `service.instance.id` in the metrics pipeline (`grep -E 'service\.instance\.id' collector*.yaml`), and no code assigns it from a file, hostname or machine-id (`grep -n -E 'service\.instance\.id' ` next to `machine-id|hostname|installation`).
6. Project attributes use the reverse-domain prefix (`sh.ocx.`); never `otel.`, never an existing semconv namespace; lowercase, dot-delimited, snake_case components. Rationale: [naming](https://opentelemetry.io/docs/specs/semconv/general/naming/) and a registry that owns the prefix catches typos. Verify: `weaver registry check -r <registry> -p policies/` with the Rego naming policy from scratch `policies/naming.rego` (exit 1 on a violating name); grep `git ls-files -z '*.yaml' | xargs -0 -r grep -n -E 'id: (otel|process|service|cicd|vcs|host)\.' ` finds only upstream `ref:` uses, never new definitions in the project registry.
7. The emitted vocabulary equals the registry: CI runs a Weaver live-check against the emitted OTLP and requires exit 0. Exact command: `weaver registry live-check -r <registry> --otlp-grpc-port <p> --inactivity-timeout 6 --format json -o <dir>` with `--fail-on violation` (default). Rationale: catches misspellings and wrong spellings (reproduced exit 1). Verify: the CI step exists (`git ls-files -z '.github/*' | xargs -0 -r grep -n 'registry live-check'`) and a second assertion fails when `live_check.json` reports `total_entities_by_type.span` below one.
8. When a Collector forwards to Weaver, set `compression: none` on its `otlp` exporter. Rationale: Weaver 0.29.0 gRPC rejects gzip and the check passes empty. Verify: `git ls-files -z '*collector*.y*ml' | xargs -0 -r grep -n 'compression'`.
9. Emit `process.parent_pid`, never `process.parent.pid`; `host.arch`, never `process.arch`. Rationale: the old spellings do not exist in the 1.45.0 registry. Verify: `git ls-files -z '*.rs' '*.py' '*.ts' '*.cs' '*.go' '*.md' | xargs -0 -r grep -n -E 'process\.parent\.pid|process\.arch'` is empty (or only in a documented dual-emit shim).
10. CLI span: name `{process.executable.name}`, kind `INTERNAL`, always `process.exit.code`, `error.type` only if the exit code is non-zero, status `Error` only on non-zero exit. Rationale: Development convention but the only one; deviations documented. Verify: unit test asserting span name equals the executable name, plus Weaver live-check requirement levels on span group.
11. `error.type` is a closed set or a class name, with `_OTHER` as fallback; never an error message, an exit code string or a path. Rationale: "SHOULD have low cardinality". Verify: the registry defines `error.type` values as an enum in a project group, and `git ls-files -z '*.rs' '*.py' '*.cs' '*.ts' | xargs -0 -r grep -n -E 'error\.type.*(format!|\$"|f"|\+ )'` is empty.
12. Do not use `error.message`, `Span.RecordException`, `record_exception`, `AddEvent` for exceptions. Record exceptions as log records with `exception.type`; `exception.message` and `exception.stacktrace` are off by default. Rationale: deprecated in 1.40.0 and by the 2026 blog; sensitivity note. Verify: `git ls-files -z '*.rs' '*.py' '*.ts' '*.cs' '*.go' '*.java' '*.kt' | xargs -0 -r grep -n -E 'error\.message|record_exception|RecordException|\.AddEvent\(|add_event\('` is empty.
13. Never emit `process.command_line`, `process.command_args`, `process.environment_variable.*`, `process.owner`, user names or working directories by default. Rationale: registry: "SHOULD NOT be collected by default". Verify: same grep for `process\.(command_line|command_args|environment_variable|owner|user\.name|working_directory)` is empty outside an opt-in debug module.
14. CI steps set `cicd.pipeline.run.id` (string) from the CI system's run id, the attempt in a project attribute `sh.ocx.ci.run_attempt`, and `vcs.ref.head.revision` / `vcs.repository.url.full`; never `<project>.ci.run_id` or `.git.sha`. Rationale: registry names exist (RC). Verify: grep `git ls-files -z '*.yml' '*.yaml' '*.py' '*.sh' '*.rs' | xargs -0 -r grep -n -E '(ocx|grim)\.(ci\.run_id|git\.sha|git\.branch|ci\.job)|ci\.run_url'` is empty.
15. Cite the stability level and semconv version in every rule that names a `process.*`, `cicd.*`, `vcs.*` or CLI-span attribute ("as of semconv 1.45.0, Release Candidate"), and add a re-check date. Rationale: RC and Development names change. Verify: reading heuristic: each such rule line contains `semconv 1\.[0-9]+`.
16. Rename a project attribute only by dual-emit for at least six months, a `rename_attributes` entry in the schema file, a `deprecated` marker in the registry, and dashboards reading `coalesce(new, old)`. Rationale: six months mirrors the spec's own floor; schema files are immutable. Verify: `weaver registry diff -r <new> --baseline-registry <old>` lists the rename, and the schema file exists with a matching `schema_url` version.
17. Do not mix Schema URLs inside one resource. Rationale: resource merge with different non-empty Schema URLs is a merging error. Verify: reading heuristic: all resource detectors in one process use the same `schema_url`.
18. Use `OTEL_SEMCONV_STABILITY_OPT_IN` (HTTP `http`, `http/dup`) and `OTEL_SEMCONV_EXCEPTION_SIGNAL_OPT_IN` (`logs`, `logs/dup`) only to configure third-party instrumentation; never as the migration mechanism for project attributes. Rationale: they are instrumentation switches. Verify: `git ls-files -z | xargs -0 -r grep -n 'OTEL_SEMCONV_'` hits are only in deployment config for third-party libraries.

## AI-agent angle

| Typical mistake | Why it happens | Smallest mechanical check |
|---|---|---|
| Emits `process.arch`, `process.parent.pid`, `host.name` copied from other tools | pattern matching on "process info" | the grep in rule 9 or Weaver live-check |
| Uses `deployment.environment` (old name) | training data predates the 1.41.0 rename to `deployment.environment.name` | `grep -n 'deployment\.environment[^.]'` |
| Sets `error.message` or calls `record_exception` | pre-1.40 idiom, still dominant in docs and blog posts | rule 12 grep |
| Leaves `service.name` unset, gets `unknown_service:python3` | SDK works without it | live-check on `service.name` prefix `unknown_service` |
| Invents attributes like `cicd.pipeline.run.attempt` or `cicd.pipeline.run.number` | extrapolates from `run.id` | Weaver `missing_attribute` |
| Prefixes with the app name, `ocx.` or `grim.` | follows the "application name" sentence | rule 6 policy check on reverse domain |
| Treats `service.instance.id` as a machine id | name suggests "instance" | rule 5 grep |
| Puts the exit code or message into `error.type` | "error type" reads like free text | rule 11 grep |
| Uses `OTEL_SEMCONV_STABILITY_OPT_IN=http/dup` believing it renames custom attributes | guessed from the name | rule 18 grep |
| Treats RC as Stable ("process.* is stable") | semconv pages mix Stable `error.type` into RC tables | state the level with date; Weaver reports `not_stable` improvements |
| Assumes a green live-check means data was checked | Weaver exits 0 on zero input and Collector gzip drops data | assert `span >= 1` in `live_check.json` |

## Contested / evolving

- CLI spans are Development since 2025 with the propagation section a TODO ([issue 1612](https://github.com/open-telemetry/semantic-conventions/issues/1612), open since 2025-01-19). Trend: a propagation section will probably reference the Stable env-carrier; date unknown. Re-check when the issue closes.
- `process.*` and `cicd.*` and `vcs.*` moved to Release Candidate in 1.41-1.43 (2026-04 to 2026-07). Trend: promotion to Stable, with possible final renames; `cicd.pipeline.run.id` and its attempt story remain open (no attempt attribute at 1.45.0).
- Span events: deprecated by blog and 1.40.0, no removal date; tooling and backends still render events. Trend: log-based events, with `OTEL_SEMCONV_EXCEPTION_SIGNAL_OPT_IN` as the bridge for at least six months after dual-emit.
- `service.peer.name` was introduced in 1.39.0 to replace `peer.service` and deprecated in 1.45.0 in favour of `server.service.name`: the same fact renamed twice in ten months, which is the case for pinning a version and not hardcoding names from memory.
- Weaver is pre-1.0 (0.29.0, 2026-12-03), exposes v2 manifests with warnings ("`definition/2` is not yet stable"), and its `registry check` exit-code contract is undocumented. Trend: churn; pin the binary version in CI.
- Env-carrier spec status (Stable on the raw page) versus other sources calling it Release Candidate: only the Status line of the raw page was settled here; the 1.63.0 release note was not fetched (UNVERIFIED), owner dive env-carrier.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://opentelemetry.io/docs/specs/semconv/cli/cli-spans/ | CLI span convention (primary) | Development, 1.45.0 | span name, kind, attribute table, propagation TODO |
| https://raw.githubusercontent.com/open-telemetry/semantic-conventions/main/docs/cli/cli-spans.md | raw source of the above (primary) | read 2026-12-04 | exact TODO comment and error rules |
| https://github.com/open-telemetry/semantic-conventions/issues/1612 | issue for CLI propagation (primary) | open since 2025-01-19 | the open gap |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/service/ | service attributes registry (primary) | 1.45.0 | `service.*` levels, deprecations |
| https://raw.githubusercontent.com/open-telemetry/semantic-conventions/v1.45.0/model/service/registry.yaml | raw model with full notes (primary) | v1.45.0 | `service.instance.id` rules, UUID guidance |
| https://opentelemetry.io/docs/specs/semconv/general/naming/ | naming rules (primary) | 1.45.0 | reverse-domain, `otel.` reserved, no removal |
| https://opentelemetry.io/docs/specs/semconv/general/semantic-convention-groups/ | group and stability rules (primary) | 1.45.0 | stable cannot be lowered |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/process/ | process registry (primary) | 1.45.0 | levels and sensitivity notes |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/ | cicd registry (primary) | RC, 1.45.0 | `cicd.pipeline.run.id` and no attempt attribute |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | CI/CD spans (primary) | RC | span kinds, run-span table, nothing on retries |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/vcs/ | vcs registry (primary) | RC | current and deprecated `vcs.*` |
| https://opentelemetry.io/docs/specs/semconv/general/recording-errors/ | error recording rules (primary) | 1.45.0 | status, `error.type`, exceptions as logs |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/error/ | `error.type`, `error.message` (primary) | 1.45.0 | cardinality, deprecation |
| https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/ | exceptions on log records (primary) | 1.40+ | attribute levels, `OTEL_SEMCONV_EXCEPTION_SIGNAL_OPT_IN` values |
| https://opentelemetry.io/blog/2026/deprecating-span-events/ | span-event deprecation blog (secondary, official) | 2026, undated page | timeline and instrumentation duties |
| https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/ | HTTP migration guide (primary) | 1.45.0 | `OTEL_SEMCONV_STABILITY_OPT_IN` semantics, six months |
| https://opentelemetry.io/docs/specs/otel/schemas/ | schemas spec (primary) | Stable | Schema URL, immutability |
| https://opentelemetry.io/docs/specs/otel/schemas/file_format_v1.1.0/ | schema file format (primary) | 1.1.0 | `rename_attributes` syntax |
| https://opentelemetry.io/docs/specs/semconv/resource/ | resource conventions (primary) | Mixed | `telemetry.sdk.*` Required, version attributes |
| https://opentelemetry.io/docs/specs/otel/resource/sdk/ | Resource SDK spec (primary) | Stable/Development | merge rules, Schema URL conflict |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md | env carrier spec (primary) | Stable | Status line, MUST NOT spawn sentence |
| https://github.com/open-telemetry/semantic-conventions/releases | semconv release notes 1.39-1.45 (primary) | 2026-01 to 2026-11 | per-version changes |
| https://github.com/open-telemetry/weaver/blob/main/docs/usage.md | Weaver CLI usage (primary) | 0.29.0 era | flags, `--fail-on`, live-check |
| https://github.com/open-telemetry/weaver/blob/main/docs/define-your-own-telemetry-schema.md | Weaver registry definition guide (primary) | 0.29.0 era | manifest and `ref:` imports |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/worktrees/telemetry/.agents/research/telemetry-audit/{fleet-inventory,invocation-chains,catalog-inventory}.md | fleet audits (local) | 2026-12 | file:line fleet evidence |
