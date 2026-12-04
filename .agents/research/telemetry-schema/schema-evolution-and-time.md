---
title: "Schema evolution, semconv migration, clocks and timestamps"
topic: telemetry-schema / schema-evolution-and-time
agent: deep-dive researcher (telemetry program, wave 2)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 35
scope: >
  Covers how a telemetry schema changes safely (semconv stability levels, the
  opt-in switch, Schema URL and schema files, the Collector schema processor,
  Weaver as the gate, rename playbook, usage-event schema versioning) and how
  time is recorded (wall versus monotonic, skew, back-dated spans, log
  timestamps, UTC and day bucketing, exemplars). Does not cover attribute
  choice per use case (attribute-vocabulary), consent (TEL-USE) or payload
  contents (TEL-PRIV). No scout conflict was assigned to this slug.
---

# Schema evolution, semconv migration, clocks and timestamps

## Contents

1. Summary
2. Findings
   1. Version and stability map as of 2026-12
   2. What "Stable" promises, and the moratorium
   3. `OTEL_SEMCONV_STABILITY_OPT_IN`
   4. Schema URL and schema files; Collector schema processor
   5. Weaver as the gate (experiment)
   6. Rename playbook for a project attribute or metric
   7. Renames an LLM still gets wrong, with a grep per rename
   8. Versioning the usage-telemetry event schema
   9. Deprecating an event; retention versus re-identification
   10. Wall clock versus monotonic clock
   11. Clock skew, derived queue time, back-dated spans
   12. Log timestamps, UTC, day bucketing
   13. Exemplars
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Pin every rule and registry to one semconv release; as of 2026-12-04 that is v1.45.0 (2026-11-02), and Weaver is 0.29.0 (2026-12-03). Date every stability claim.
- Stability levels are `development`, `alpha`, `beta`, `release_candidate`, `stable`; "deprecated" is a separate property, not a level. A `stable` group never leaves `stable` and no group is ever removed.
- HTTP core (`http.request.method`, `http.response.status_code`, `http.route`) and `deployment.environment.name` are Stable; all `cicd.*` (16 attributes) and `vcs.*` and `process.*` are Release Candidate, so expect renames there.
- Renames after Stable are allowed only if a schema file can describe them, but the spec carries a moratorium on relying on schema transformations: do not design a pipeline that needs schema translation to keep dashboards working.
- `OTEL_SEMCONV_STABILITY_OPT_IN` is a per-area instrumentation switch (`http`, `http/dup`, `database`, `database/dup`); it migrates third-party instrumentation, never your own attributes.
- The Collector `schema` processor is Alpha (contrib only), renames only, hard-renames by default (old name vanishes) and needs a `migration` block to keep both names; do not depend on it for dashboards.
- Gate a project registry with `weaver registry check` plus a Rego policy, `weaver registry diff --baseline-registry` for review, and `weaver registry live-check` for emitted data; reproduced below.
- `weaver registry check --baseline-registry` exits 0 when an attribute is deleted outright and when a type changes, and `diff` does not report the type change (measured): add your own check, or treat `diff` output as a reviewer aid only.
- `live-check` reports a renamed attribute as `deprecated` (violation level, exit 1) and a typo as `missing_attribute` plus `extends_namespace`; a dual-emit window therefore cannot pass `live-check` at the default `--fail-on violation` unless the old name is excluded.
- Rename your own attribute in four steps: dual-emit, move queries to `coalesce(new, old)`, wait one full retention window of the shortest dashboard, then stop emitting the old name.
- Usage-event schema: carry an integer `schema_version`, change additively within a version, bump only on removal or meaning change, and make the receiver ignore unknown fields (OTLP/JSON receivers MUST).
- Protobuf rule for any wire schema: never reuse or renumber a field, reserve deleted numbers and names.
- Measure durations with a monotonic clock (`Instant`, `time.monotonic()`/`perf_counter()`, Go `time.Since`), never by subtracting two wall-clock reads; stamp the wall-clock start only for placement.
- Wall-clock timestamps from different machines are not comparable; a queue-time metric derived across two runners inherits their skew. Derive it from one machine's clock or one provider-supplied timestamp pair.
- A span created after the fact sets explicit start and end from the source record; the spec says set the start only when "span creation time has already passed".
- Log records: `Timestamp` is the origin clock, `ObservedTimestamp` is when the collector saw it; for a single-timestamp sink use `Timestamp` and fall back to `ObservedTimestamp`.
- Usage events: UTC only, no local time zone, and bucket to the day (or week, as Go does) unless a written question needs finer time.
- Exemplars are Stable in the SDK spec, `TraceBased` is the default filter, and support is uneven: JS shows "not supported" in the compliance matrix and Rust is blank.

## Findings

### 1. Version and stability map as of 2026-12

- Latest semantic-conventions release at fetch: v1.45.0, published 2026-11-02; it renames attributes (`db.client.connection.max`, FaaS invocation attributes, `rpc.response.status_code`, `system.device`), deprecates `enduser.id`, `enduser.pseudo.id`, `service.peer.name`, `service.peer.namespace`, and moves RPC to Stable ([release](https://github.com/open-telemetry/semantic-conventions/releases/tag/v1.45.0), read via the releases API).
- Weaver latest: v0.29.0, published 2026-12-03, no container image asset, only binaries; it moves to a YAML 1.2 parser, makes `renamed_to` validation strict in v2, lets `live-check` accept OTLP/HTTP on 4318 and applies `--fail-on` with `--no-stats` ([release](https://github.com/open-telemetry/weaver/releases/tag/v0.29.0)).
- Stability levels, from the semconv groups page: `development` (default), `alpha`, `beta`, `release_candidate`, `stable`; "Group stability MUST NOT change from `stable` to any other level"; deprecation is a property ([semantic convention groups](https://opentelemetry.io/docs/specs/semconv/general/semantic-convention-groups/)). Groups must not be removed so legacy code generation keeps working (same page).
- Per-group stability measured on the registry pages on 2026-12-04:

| Group | Stability | Source |
|---|---|---|
| `http.request.method`, `http.response.status_code`, `http.route`, `http.request.header.<key>` | Stable | [http registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/http/) |
| `http.request.body.size`, `http.response.body.size`, `http.request.size` | Development | same |
| `deployment.environment.name` | Stable (`deployment.id`, `deployment.name` Development) | [deployment registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/deployment/) |
| all 16 `cicd.*`, incl. `cicd.pipeline.run.id` | Release Candidate; none deprecated | [cicd registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/); run span page also RC ([cicd spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/)) |
| all `vcs.*` (16) | Release Candidate | [vcs registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/vcs/) |
| all `process.*` | Release Candidate | [process registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/process/) |

- Release Candidate groups have already renamed: `vcs.repository.change.id` to `vcs.change.id`, `vcs.repository.ref.name` to `vcs.ref.head.name`, `vcs.repository.ref.revision` to `vcs.ref.head.revision`, `vcs.repository.ref.type` to `vcs.ref.head.type`, `vcs.repository.change.title` to `vcs.change.title` ([vcs registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/vcs/)); and `process.cpu.state` to `cpu.mode`, `process.context_switch_type` to `process.context_switch.type` ([process registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/process/)). Correction to a common assumption: `process.parent_pid` and `process.command_line` are current, not deprecated (same page).

### 2. What "Stable" promises, and the moratorium

- A Stable convention is a contract with dashboards and alerts. Covered: resource and scope attribute keys, span names and kinds, span attribute keys, metric names, kinds, units and data-point attribute keys, log attribute keys and event names. Not covered: span links, measurement types, metric descriptions, recorded values. Renames are allowed "provided that the changes can be described by schema files"; removal is not on the allowed list; adding attributes is always allowed; `service.*` resource attributes "must never change" ([versioning and stability](https://opentelemetry.io/docs/specs/otel/versioning-and-stability/)).
- The same page warns: "There is a moratorium on relying on schema transformations for telemetry stability". The telemetry stability page repeats it and says stable schema-file-driven producers face the same restrictions as fixed-schema producers until it is lifted ([telemetry stability](https://opentelemetry.io/docs/specs/otel/telemetry-stability/)). Consequence for a project rule: assume a consumer sees the old name and the new name as unrelated until you migrate it yourself.
- Additive changes (new spans, metrics, attributes) are non-breaking even for stable instrumentation; unstable instrumentation has "no guarantees" (telemetry stability, same URL).

### 3. `OTEL_SEMCONV_STABILITY_OPT_IN`

- HTTP: `http` emits only the stable conventions, `http/dup` emits both; unset keeps whatever the instrumentation emitted before; the variable is "only intended" for the experimental-to-first-stable migration and the old major version stays supported at least six months after dual emission starts ([HTTP migration](https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/)).
- Database: same shape with `database` and `database/dup`; "`database/dup` has higher precedence than `database` in case both values are present"; the value is a comma-separated list of category values, and instrumentations may drop the variable in the next major ([database spans](https://opentelemetry.io/docs/specs/semconv/database/database-spans/)).
- The values are per area; other areas' values (for example generative AI) were NOT verified here: UNVERIFIED.
- The SDK environment-variable page and the telemetry-stability page do not describe this variable (fetched, no mention): its only normative home is the per-area migration pages.
- It does not apply to your own attributes: your code decides what it emits, so use the playbook in finding 6.

### 4. Schema URL and schema files; Collector schema processor

- A Schema URL identifies one schema version; the last path segment is the version; files are immutable once published and may be cached forever; OTel's schema versions track semconv versions; when a Resource-level and a scope-level schema URL are both present the scope one wins; a consumer that cannot translate can put the Collector schema processor in front ([schemas](https://opentelemetry.io/docs/specs/otel/schemas/)).
- The spec intentionally limits transformations "to the bare minimum"; if a change cannot be a transformation it is a breaking change (same page).
- Schema processor (contrib, as of 2026-12): Alpha for traces, metrics and logs; reads file formats `1.0.0`, `1.1.0`, `manifest/2.0`, `resolved/2.0`; not `diff/2.0` or `definition/2`; hard renames by default, so "queries, dashboards, and alerts can silently stop matching"; a `migration` entry keeps both names during a transition but raises attribute count; at most one migration entry per target; both names present means neither is overwritten; downgrades beyond three versions are discouraged; the v2 attribute catalog is flat, so one rename applies to every signal ([schemaprocessor README](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/schemaprocessor)).

Correct versus incorrect, Collector config:

```yaml
# wrong: silent hard rename, dashboards on the old name go dark
processors:
  schema:
    targets: [https://opentelemetry.io/schemas/1.45.0]

# right during a transition: keep both names
processors:
  schema:
    targets: [https://opentelemetry.io/schemas/1.45.0]
    migration:
      - target: https://opentelemetry.io/schemas/1.45.0
        from: https://opentelemetry.io/schemas/1.44.0
```

(Config shape from the README above; the `migration` semantics are quoted from it, not run by me.)

### 5. Weaver as the gate (experiment)

Setup: Weaver 0.29.0 from `~/.cache/research-lang/telemetry-tools/weaver/`, no containers (so nothing to stop), local ports 44910-44912 only. Scratch: `.agents/research/telemetry-schema/scratch/schema-evolution-and-time/`. Three toy registries (no semconv dependency): `v1` has `sh.ocx.cmd` (string) and `sh.ocx.package.count` (int); `v2` deprecates `sh.ocx.cmd` with `reason: renamed`, `renamed_to: sh.ocx.command.name` (the v2 definition syntax in [semconv-syntax v2](https://github.com/open-telemetry/weaver/blob/main/schemas/semconv-syntax.v2.md)); `v3` deletes `sh.ocx.cmd` outright and changes `package.count` from int to string.

| Command | Observed | File |
|---|---|---|
| `weaver registry check -r v2 --baseline-registry v1` | exit 0; "No `comparison_after_resolution` policy violation" | `check.out` |
| `weaver registry diff -r v2 --baseline-registry v1 --format markdown` | "Added: sh.ocx.command.name"; "Renamed: sh.ocx.cmd --> sh.ocx.command.name (Note: Renamed to match the command.name convention.)" | `check.out` |
| `weaver registry check -r v3 --baseline-registry v2` | exit 0 although an attribute was deleted and a type changed | `check-breaking.out`, `check-breaking.exit` |
| `weaver registry diff -r v3 --baseline-registry v2` | "Removed: sh.ocx.cmd"; the int to string change is NOT listed | `check-breaking.out` |
| `live-check -r v2`, span with `sh.ocx.cmd` | exit 1; `deprecated` "Attribute 'sh.ocx.cmd' is deprecated; reason = 'renamed', note = 'Renamed to match the command.name convention.'" (violation level) plus `not_stable` (improvement) | `live-summary.txt`, `live-old/` |
| `live-check -r v2`, span with `sh.ocx.command.nmae` | exit 1; `missing_attribute` plus `extends_namespace` "collides with existing namespace 'sh.ocx.command'" | `live-summary.txt`, `live-typo/` |
| `live-check -r v2`, span with `sh.ocx.command.name`, `sh.ocx.package.count` (int) | registry coverage 1.0; only `not_stable` improvements; exit 1 only because `service.name` was not in the toy registry (`missing_attribute`) | `live-summary.txt`, `live-new/` |

Findings from the run:

- `--baseline-registry` runs a `comparison_after_resolution` policy stage, but no built-in policy denies removal or a type change; a project must write its own Rego for it. The comparison input shape is not documented on the pages I could fetch (the checker README mentions only an `attr_removed` example in the `before_resolution` style and says rules over two registry versions are "upcoming"): UNVERIFIED how to write it; treat as an open item ([weaver_checker README](https://github.com/open-telemetry/weaver/blob/main/crates/weaver_checker/README.md)).
- `diff` is a review aid, not a gate: exit 0 even on removal.
- The diff header shows `Baseline: 1.1.0 / Head: 1.1.0` for v3 versus v2 because I forgot to bump `schema_url` in v3: a reviewer can detect an unbumped version by that line.
- HTTP ingest of `live-check` rejects JSON bodies (`POST` with `application/json` returned 415 in my first attempt); send `application/x-protobuf` (`send.py`).
- The built-in `deprecated` advice is a violation, which means a deliberate dual-emit window fails the default `live-check`. Exclude it for the window with a finding filter (`exclude = ["deprecated"]`, documented in the [live-check README](https://github.com/open-telemetry/weaver/blob/main/crates/weaver_live_check/README.md)) or run the window's CI step with `--fail-on none` and review the report by hand. I did not test the filter: UNVERIFIED.
- Command reference: `registry check` takes `-r`, `-p`, `--baseline-registry`, `--skip-policies`; `live-check` takes `--input-source`, `--fail-on {violation,improvement,information,none}` (default `violation`), `--fail-on-coverage-below`, `--advice-policies`, `--inactivity-timeout`; `registry generate` renders code and docs from templates; `registry diff` emits `ansi`, `json` or `markdown` ([usage](https://github.com/open-telemetry/weaver/blob/main/docs/usage.md)).

### 6. Rename playbook for a project attribute or metric

Builds on attribute-vocabulary finding 9 (decisions kept); additions from this dive:

1. Registry: add the new name, mark the old `deprecated: {reason: renamed, renamed_to: <new>, note: ...}`; bump `schema_url` in the manifest. Use `renamed` only for trivial changes; if the value format changed use `obsoleted` or `uncategorized` ([semconv-syntax v2](https://github.com/open-telemetry/weaver/blob/main/schemas/semconv-syntax.v2.md)). A type change is a new attribute, not a rename (experiment: Weaver does not flag it).
2. Emit both names for the window. Mirror the six-month floor semconv gives instrumentations ([HTTP migration](https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/)); a window shorter than the longest dashboard lookback silently loses history.
3. Queries read `coalesce(new, old)`:

```sql
-- DuckDB / SQL over exported spans; works in both names' lifetimes
SELECT coalesce(attrs['sh.ocx.command.name'], attrs['sh.ocx.cmd']) AS command, count(*)
FROM spans GROUP BY 1;
```

```promql
# metric rename: sum the two names while both exist
sum by (command) (ocx_commands_total) or sum by (command) (ocx_command_runs_total)
```

(`or` takes the left side when series overlap in both names; do not use `+` which double counts during dual emission.)

4. Record the cutover date in the registry `note`; stop emitting the old name only after every dashboard and alert query was found by grep on the old name.
5. For a metric rename the unit and instrument kind belong to the contract too (stability page lists metric names, kinds, units): changing a unit is a new metric name.

### 7. Renames an LLM still gets wrong, with a grep per rename

All pairs verified on the registry pages above (HTTP migration table; http, deployment, vcs registries). Grep with portable options.

| Old (wrong) | Current | Grep (finds the old) |
|---|---|---|
| `http.method` | `http.request.method` | `git ls-files -z \| xargs -0 -r grep -n -E 'http\.method\b'` |
| `http.status_code` | `http.response.status_code` | `... grep -n -E 'http\.status_code'` |
| `http.url` | `url.full` | `... grep -n -E 'http\.url\b'` |
| `http.target` | `url.path` plus `url.query` | `... grep -n -E 'http\.target'` |
| `http.user_agent` | `user_agent.original` | `... grep -n -E 'http\.user_agent'` |
| `http.client.duration` / `http.server.duration` (metrics) | `http.client.request.duration` / `http.server.request.duration` | `... grep -n -E 'http\.(client\|server)\.duration'` |
| `net.peer.name`, `net.host.name` | `server.address` | `... grep -n -E 'net\.(peer\|host)\.(name\|port)'` |
| `deployment.environment` | `deployment.environment.name` | `... grep -n -E 'deployment\.environment([^.]\|$)'` |
| `vcs.repository.ref.name` | `vcs.ref.head.name` | `... grep -n -E 'vcs\.repository\.(ref\|change)\.'` |
| `process.cpu.state` | `cpu.mode` | `... grep -n -E 'process\.cpu\.state'` |

Note: a rename is not always one-to-one. `http.flavor` splits into `network.protocol.name` and `network.protocol.version`; `http.target` splits into `url.path` and `url.query`; `http.request_content_length` maps to the header `http.request.header.content-length` in the registry but to `http.request.body.size` in the older migration table, and `http.request.body.size` is Development, so the two pages disagree on the target: pick the registry page (current) and recheck at the next release ([HTTP migration](https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/), [http registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/http/)).

### 8. Versioning the usage-telemetry event schema

No fetched source documents a schema version for a CLI usage event: Homebrew's analytics page lists collected fields and says nothing about a schema or versioning ([Homebrew analytics](https://docs.brew.sh/Analytics)); Go ties uploads to an allow-list "upload config" regenerated from a public chart config and changed only via a proposal process ([Go telemetry](https://go.dev/doc/telemetry)). The following is therefore engineering guidance built on three fetched primaries:

- OTLP's compatibility stance: no explicit version number, old and new talk to each other, new fields are ignored by older peers, and "OTLP/JSON receivers MUST ignore message fields with unknown names" ([OTLP spec](https://opentelemetry.io/docs/specs/otlp/)). Adopt it for a custom event: the server ignores unknown fields and the client tolerates missing optional ones.
- Protobuf rules for any wire schema: never change or reuse a field number, reserve deleted numbers and names, do not move fields into an existing `oneof`; only some type changes are wire-compatible and can still lose data ([proto3 updating](https://protobuf.dev/programming-guides/proto3/#updating)). Unknown fields are lost on a JSON round trip, so keep binary or pass-through for relays (same page).
- Version semantics: Snowplow's SchemaVer is MODEL (breaks all history), REVISION (may break some history), ADDITION (compatible with all history) ([SchemaVer](https://snowplow.io/blog/introducing-schemaver-for-semantic-versioning-of-schemas)). Use it as the vocabulary for a bump decision; a one-integer `schema_version` bumped only on MODEL or REVISION is the smallest workable form.
- Contract test (checkable): keep a corpus directory of one golden payload per released schema version; CI asserts that the current server parser accepts every golden payload and that an old payload plus an unknown extra field is accepted. This is a recommendation; no fetched source defines it.
- An allow-list on the receiver (Go's upload config) turns an unknown counter into a drop rather than a new column, which bounds both schema drift and cardinality ([Go telemetry](https://go.dev/doc/telemetry)).

### 9. Deprecating an event; retention versus re-identification

- Deprecate an event the way semconv deprecates an attribute: keep the definition, mark it deprecated with the replacement, stop emitting after the window, never delete the registry entry (groups must not be removed, [groups page](https://opentelemetry.io/docs/specs/semconv/general/semantic-convention-groups/)). The receiver keeps parsing the old event for as long as old CLI versions exist in the field; that period is set by the oldest supported client, not by the registry.
- Retention: Homebrew keeps analytics events in InfluxDB for 365 days and describes no deletion process beyond that ([Homebrew analytics](https://docs.brew.sh/Analytics)). Choose a retention shorter than the longest period over which a question needs per-installation continuity; once the installation id is the only link, deleting the id column at retention end ends re-identification (id design is TEL-PRIV-02 and TEL-PRIV-13 in `telemetry-usage.md`).
- Fine timestamps plus a stable id re-identify: see finding 12.

### 10. Wall clock versus monotonic for durations

- Rust: `Instant` is monotonic where the OS offers it, "may jump forwards or experience time dilation... but it will never go backwards"; `duration_since` and `elapsed` saturate to zero on a platform bug; whether suspend counts is unspecified; instants are opaque and meaningless outside the process ([std Instant](https://doc.rust-lang.org/std/time/struct.Instant.html)).
- Python: `time.monotonic()` "cannot go backwards" and is unaffected by system clock updates; the reference point is undefined so only differences are valid; `time.time()` can go backwards if the system clock is set back; `perf_counter()` includes sleep and uses the same clock as `monotonic()` on CPython 3.13 and later ([time module](https://docs.python.org/3/library/time.html)).
- Go: a `time.Time` from `time.Now()` carries a monotonic reading; `Sub`, `After`, `Before` use it when both sides have one; `Round(0)`, `UTC()`, `In()`, `AddDate` strip it; serialisation omits it ([time package](https://pkg.go.dev/time#hdr-Monotonic_Clocks)).
- The OTel trace API says span start and end "reflect the elapsed real time" and that timestamps are recorded when the API is called; it says nothing on monotonic clocks, so an SDK or a hand-rolled exporter must take the duration from a monotonic read, and the wall clock only for the start ([trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)). Whether each SDK derives span duration from a monotonic clock was not verified: UNVERIFIED.

Correct versus incorrect (Python):

```python
# wrong: NTP step or VM resume makes this negative or huge
t0 = time.time(); work(); dur = time.time() - t0

# right: duration from the monotonic clock, start stamp from the wall clock
start_ns = time.time_ns(); t0 = time.perf_counter(); work()
dur_s = time.perf_counter() - t0
```

### 11. Clock skew, derived queue time, back-dated spans

- The log data model and trace API give no skew correction: the logs page says `ObservedTimestamp` for external events uses the collector's clock, with no skew rule ([logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)); the metrics data model does not address unreliable clocks and only says receivers should remove overlapping points ([metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)). Jaeger's architecture page does not mention clock-skew adjustment (fetched; any adjustment lives on a subpage I did not read): UNVERIFIED.
- Consequence for CI: spans from different runners are ordered by independent wall clocks. A child span can appear to start before its parent. Never compute "queue time" as `runnerA_clock - runnerB_clock`. GitHub's job object carries `created_at`, `started_at` and `completed_at` as server-assigned date-times, from which queue time is the natural difference of two values from the same source (the page does not define "queue time"; this is my inference) ([workflow jobs API](https://docs.github.com/en/rest/actions/workflow-jobs?apiVersion=2022-11-28)). Prefer provider timestamps for cross-machine intervals and the local monotonic clock for in-process intervals.
- Back-dated spans (a converter turning a JUnit or Build Event Protocol file into spans after the run): the trace API says an explicit start timestamp "SHOULD only be set when span creation time has already passed" and that without an explicit end it equals the current time ([trace API](https://opentelemetry.io/docs/specs/otel/trace/api/)); so a converter must pass both start and end from the source record, or every span gets conversion-time end. `otel-cli` offers `--start` and `--end` in RFC 3339 or epoch form, `span background` for long spans, and no timestamp flag for `span event` ([otel-cli README](https://github.com/equinix-labs/otel-cli)). How JUnit XML and BEP carry their timestamps was not fetched: UNVERIFIED. The githubreceiver derives IDs from run id and attempt and is Alpha; its README does not state its timestamp source ([githubreceiver README](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/receiver/githubreceiver/README.md)).
- Exporting a span whose source start is hours old is valid; a backend that rejects old timestamps is a backend setting, not a protocol limit (not verified for any backend: UNVERIFIED).

### 12. Log timestamps, UTC, day bucketing

- `Timestamp` = "when the event occurred measured by the origin clock", may be missing; `ObservedTimestamp` = when the collection system observed it, "SHOULD be set once the event is observed"; a single-timestamp sink uses `Timestamp` and falls back to `ObservedTimestamp` ([logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)). A file or JUnit converter sets both: source time in `Timestamp`, conversion time in `ObservedTimestamp`.
- OTLP JSON encodes `timeUnixNano`, `startTimeUnixNano`, `endTimeUnixNano`, `observedTimeUnixNano` as decimal strings (numbers or strings accepted on decode); trace and span ids are hex, not base64 ([OTLP spec](https://opentelemetry.io/docs/specs/otlp/)). A hand-written emitter that sends a JSON number for a nanosecond timestamp loses precision in languages with 53-bit floats.
- Metrics: `start_time_unix_nano` equal to `time_unix_nano` signals a reset with unknown start; cumulative points repeat the start, delta points advance it ([metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)). A short-lived process exporting cumulative with a fresh start each run produces a reset per run; prefer delta for CLI metrics (temporality choice is covered in `short-process-metrics`).
- Usage events: send UTC (RFC 3339 `Z` or epoch), never a local offset (the offset is a location signal). Coarsen on the client: Go names counter files by creation date `YYYY-MM-DD` and aggregates into weekly reports before upload ([Go telemetry](https://go.dev/doc/telemetry)); Homebrew does not state its timestamp granularity ([Homebrew analytics](https://docs.brew.sh/Analytics)). Day or week bucketing as a privacy measure is a recommendation: no fetched source quantifies its privacy gain.

### 13. Exemplars

- SDK spec: Exemplar section is Stable; default filter `TraceBased` (eligible only when recorded in a sampled span context), also `AlwaysOn`, `AlwaysOff`; default reservoirs are the aligned histogram bucket reservoir for explicit-bucket histograms and a fixed-size reservoir otherwise (size min(20, max buckets) for base2 exponential) ([metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)).
- Compliance matrix on 2026-12-04: Go, Python, Ruby, Erlang, .NET show "+" for sampling, filters and trace/span id on exemplars; Java "+" for sampling and filters but "-" for the reservoir interface and for configuring the reservoir in a view; JavaScript "-" for every exemplar row; PHP, Rust, C++, Swift mostly blank (unknown); `OTEL_METRICS_EXEMPLAR_FILTER` is "+" for Go, Java, Python, Ruby, PHP, .NET, "-" for C++, blank for JS and Rust ([compliance matrix](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/spec-compliance-matrix.md)). The JS "-" conflicts with a third-party January 2026 blog claim found by search and not fetched; trust the matrix and mark the JS status as "verify against the SDK release you pin".
- For CLIs: with `TraceBased` and a head sampler that drops, no exemplar is kept, and a metric exported at exit from a 2 s process has at most one measurement per series; exemplars pay off for services, not for one-shot CLIs.

## Normative guidance candidates

1. TEL-SCH-01. Write the semconv version the registry and rules were checked against (for example `v1.45.0`) in the registry manifest dependency and date every stability claim in a rule. Rationale: stability changes release to release. Verify: `git ls-files -z '*manifest.yaml' | xargs -0 -r grep -n -E 'semantic-conventions/archive/refs/tags/v[0-9]+\.[0-9]+\.[0-9]+'` returns a pinned tag, not `main`.
2. TEL-SCH-02. Treat only Stable groups as a dashboard contract; label dashboards and rules that read `cicd.*`, `vcs.*`, `process.*` or any Development attribute as "RC, may rename". Rationale: all three families are Release Candidate as of semconv 1.45.0 and already renamed (`vcs.repository.ref.*`). Verify: reviewer opens the registry page for each attribute a rule names and checks the stability column.
3. TEL-SCH-03. Do not rely on Collector schema translation to keep dashboards working. Rationale: spec moratorium, processor Alpha, hard rename by default. Verify: `git ls-files -z | xargs -0 -r grep -n -E '^\s*schema:'` in collector configs; each hit has a `migration:` block and an owner note.
4. TEL-SCH-04. Use `OTEL_SEMCONV_STABILITY_OPT_IN` only to select a third-party instrumentation's convention version (`http`, `http/dup`, `database`, `database/dup`), never to rename project attributes; set `/dup` for the whole fleet during a migration and drop it when every consumer reads the new names. Rationale: the switch has no effect on your own emitters. Verify: `git ls-files -z | xargs -0 -r grep -n 'OTEL_SEMCONV_STABILITY_OPT_IN'` and check each value against the area list.
5. TEL-SCH-05. Keep every project attribute and metric in a Weaver registry; CI runs `weaver registry check -r <registry> -p <policies>` and fails on non-zero. Rationale: a typo has no other check. Verify: the CI file contains `weaver registry check`.
6. TEL-SCH-06. Add a project Rego policy (`comparison_after_resolution` or a CI script over `weaver registry diff --format json`) that fails on attribute removal and on any type change against the last released registry. Rationale: measured on Weaver 0.29.0, `check --baseline-registry` exits 0 on both and `diff` omits the type change. Verify: a CI step runs `weaver registry diff --baseline-registry` and a test registry with a deleted attribute makes the step fail.
7. TEL-SCH-07. Rename with a four-step window: registry `deprecated` with `renamed_to`, dual emit, queries use `coalesce(new, old)`, stop emitting the old name only after a grep for the old name over dashboards and alerts is empty. Rationale: avoids silent dashboard blackout. Verify: `git ls-files -z | xargs -0 -r grep -n -E '<old-name>'` lists only the registry deprecation, the dual-emit site and a changelog line.
8. TEL-SCH-08. Do not use `deprecated.reason: renamed` for a change of type, unit or value format; define a new key and mark the old `obsoleted`. Rationale: the v2 syntax says rename must not be used when anything substantial changed. Verify: reviewer compares `type`, `unit` and `examples` of old and new entry in the registry diff.
9. TEL-SCH-09. Bump `schema_url` in the manifest on every released registry change and publish the file at that immutable URL. Rationale: files are immutable and consumers cache them; the unbumped diff header `Baseline: X / Head: X` shows the omission. Verify: `weaver registry diff` output shows different Baseline and Head versions.
10. TEL-SCH-10. In a CI that runs `live-check`, assert that the report contains at least one entity of the expected signal and treat `deprecated` findings as failures outside a dated dual-emit window. Rationale: Weaver reports zero entities with exit 0 when export is dropped. Verify: the CI step reads `statistics.total_entities` from `live_check.json`.
11. TEL-SCH-11. Every usage event carries an integer `schema_version`; changes inside a version are additive only; remove or change meaning only with a bump. Rationale: SchemaVer semantics, OTLP additive stance. Verify: `git ls-files -z | xargs -0 -r grep -n 'schema_version'` shows the field in the event type and in the golden payloads.
12. TEL-SCH-12. The receiver ignores unknown fields and the client tolerates missing optional fields; a contract test keeps one golden payload per released version and a payload with an extra unknown field. Rationale: OTLP/JSON receivers MUST ignore unknown names; mixed client versions are permanent. Verify: the test directory contains a golden file per released version and the test asserts acceptance.
13. TEL-SCH-13. A wire schema never reuses or renumbers a field, and reserves deleted numbers and names. Rationale: proto3 compatibility. Verify: `git ls-files -z '*.proto' | xargs -0 -r grep -n -E 'reserved '` exists for each deleted field in the diff.
14. TEL-SCH-14. Compute durations from a monotonic clock (`Instant::now()`, `time.monotonic()` or `time.perf_counter()`, Go `time.Since` on an un-stripped `time.Time`, .NET `Stopwatch`) and take the span start stamp from the wall clock once. Rationale: wall clock can step. Verify: `git ls-files -z '*.py' | xargs -0 -r grep -n -E 'time\.time\(\) *-'` and `git ls-files -z '*.rs' | xargs -0 -r grep -n 'SystemTime::now().*duration_since'` have no hits near a duration or histogram record.
15. TEL-SCH-15. Do not compute an interval from timestamps taken on two different machines; take both ends from one clock or from one provider record. Rationale: skew. Verify: reviewer checks each derived metric (queue time, latency across hops) names a single timestamp source.
16. TEL-SCH-16. A converter that builds spans after the fact sets explicit start and end from the source record, sets `Timestamp` from the source and `ObservedTimestamp` from the conversion time, and writes nanosecond timestamps as decimal strings in OTLP JSON. Rationale: default end is "now". Verify: a golden test converts a fixture with known times and asserts the span start and end equal the fixture's.
17. TEL-SCH-17. Usage events carry UTC only and a coarse time: day (or week) bucket, with finer time only when a written question needs it. Rationale: fine time plus a stable id re-identifies; local offsets leak location. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'Local::now|datetime\.now\(\)|DateTime\.Now'` has no hit in event construction code.
18. TEL-SCH-18. Document a retention period for every stored usage dataset and delete or null the installation id at its end. Rationale: Homebrew states 365 days; undocumented retention is indefinite. Verify: the privacy page states a number of days and a purge job or TTL exists in the pipeline.
19. TEL-SCH-19. Do not promise exemplars from a JavaScript or Rust producer without pinning an SDK version and testing; enable them for services only. Rationale: matrix shows JS "-" and Rust blank on 2026-12-04. Verify: the rule or runbook cites the SDK release in which an exemplar test passes.

## AI-agent angle

| Typical LLM mistake | Why it happens | Smallest mechanical check |
|---|---|---|
| Emits `http.method`, `http.status_code`, `http.url`, `net.peer.name` | pre-2023 semconv in training data | the greps in finding 7 |
| Emits `deployment.environment` | renamed to `deployment.environment.name` (Stable) | `grep -n -E 'deployment\.environment([^.]\|$)'` |
| Invents `cicd.pipeline.run.attempt` or `process.parent.pid` | plausible neighbour of real names | `weaver registry live-check` reports `missing_attribute` |
| Treats `OTEL_SEMCONV_STABILITY_OPT_IN` as a general rename switch or invents a value (`gen_ai/dup` is UNVERIFIED) | name looks generic | grep for the variable; compare value to the per-area page |
| Claims the schema processor makes renames safe | docs describe translation, omit the moratorium and Alpha status | check the README banner; grep `schema:` in configs |
| Renames an attribute in place and "fixes" the dashboard | no dual emit | the old-name grep is empty in emitters but non-empty in dashboards |
| Declares an attribute removal "non-breaking" because Weaver `check --baseline` passed | assumes the comparison stage has default rules | the removal test registry from TEL-SCH-06 |
| `time.time() - start` for a latency, or `SystemTime::now()` subtraction | simplest code | greps in TEL-SCH-14 |
| Mixes timestamps from two runners to compute queue time | looks natural from CI logs | reviewer heuristic TEL-SCH-15 |
| Sends nanosecond timestamps as JSON numbers | OTLP JSON examples elide the string rule | emitter test asserts `"timeUnixNano": "<digits>"` |
| Adds a required field to a usage event in the same schema version | additive-only rule unknown | golden-payload contract test fails on the old payload |
| Uses local time in event timestamps | `datetime.now()` default | grep in TEL-SCH-17 |

## Contested / evolving

- Schema translation: the spec says renames after Stable need a schema file, and also carries a moratorium on relying on transformations; the processor is Alpha and now accepts v2 formats. Trend as of 2026-12: Weaver and v2 registries are replacing hand-written v1.1 schema files, but production reliance remains discouraged (semconv versioning page, processor README).
- Weaver v2 definition syntax is still reported as "not yet stable" (`definition/2` warning on every run); 0.29.0 tightened validation (`renamed_to` must resolve). Expect breaking registry-format changes between minors ([release](https://github.com/open-telemetry/weaver/releases/tag/v0.29.0)).
- Where the comparison policy stage will land and its input shape: the checker README says rules over two registry versions are upcoming; the 0.29.0 binary already runs a `comparison_after_resolution` stage with no default rules. UNVERIFIED how upstream wants this written.
- `http.request_content_length` target differs between the migration page (`http.request.body.size`) and the registry page (`http.request.header.content-length`); `http.request.body.size` is still Development.
- Exemplar support per SDK: matrix is the only primary source and several cells are blank; trend is growing but unverified for JS and Rust.
- Whether telemetry stability moratoria end: no date given on the fetched pages.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://github.com/open-telemetry/semantic-conventions/releases/tag/v1.45.0 | semconv release notes (read through the API) | 2026-11-02 | current version, renames and deprecations |
| https://github.com/open-telemetry/weaver/releases/tag/v0.29.0 | Weaver release notes (read through the API) | 2026-12-03 | tool version, behaviour changes |
| https://opentelemetry.io/docs/specs/semconv/general/semantic-convention-groups/ | stability levels, deprecation as property | 2026-12 | exact level names and rules |
| https://opentelemetry.io/docs/specs/otel/versioning-and-stability/ | what Stable guarantees; renames only via schema files | 2026-12 | moratorium sentence |
| https://opentelemetry.io/docs/specs/otel/telemetry-stability/ | stability of produced telemetry | 2026-12 | fixed-schema vs schema-driven producers |
| https://opentelemetry.io/docs/specs/otel/schemas/ | Schema URL, schema files, consumers | 2026-12 | translation model |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/schemaprocessor | schema processor README | 2026-12 | Alpha status, migration, limits |
| https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/ | HTTP migration and rename table | 2026-12 | opt-in values, six-month rule, old to new |
| https://opentelemetry.io/docs/specs/semconv/database/database-spans/ | database migration instructions | 2026-12 | `database`, `database/dup`, precedence |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/http/ | http attribute registry | 2026-12 | stability and deprecated list |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/deployment/ | deployment registry | 2026-12 | `deployment.environment.name` Stable |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/ | cicd registry | 2026-12 | all RC, none deprecated |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/vcs/ | vcs registry | 2026-12 | RC plus renames |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/process/ | process registry | 2026-12 | RC, deprecated list |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | cicd run span page | 2026-12 | RC banner, no timestamp guidance |
| https://github.com/open-telemetry/weaver/blob/main/docs/usage.md | Weaver CLI usage | 2026-12 | check, diff, live-check options |
| https://github.com/open-telemetry/weaver/blob/main/schemas/semconv-syntax.v2.md | Weaver v2 definition syntax | 2026-12 | `deprecated` forms |
| https://github.com/open-telemetry/weaver/blob/main/crates/weaver_live_check/README.md | live-check advice and levels | 2026-12 | finding levels, filters |
| https://github.com/open-telemetry/weaver/blob/main/crates/weaver_checker/README.md | policy stages | 2026-12 | comparison stage status |
| https://opentelemetry.io/docs/specs/otlp/ | OTLP spec | 2026-12 | unknown fields, JSON timestamps |
| https://opentelemetry.io/docs/specs/otel/logs/data-model/ | log data model | 2026-12 | Timestamp vs ObservedTimestamp |
| https://opentelemetry.io/docs/specs/otel/trace/api/ | trace API | 2026-12 | explicit start and end |
| https://opentelemetry.io/docs/specs/otel/metrics/data-model/ | metrics data model | 2026-12 | start time, resets |
| https://opentelemetry.io/docs/specs/otel/metrics/sdk/ | metrics SDK, exemplar section | 2026-12 | Stable exemplars, defaults |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/spec-compliance-matrix.md | per-language compliance | 2026-12 | exemplar support per SDK |
| https://doc.rust-lang.org/std/time/struct.Instant.html | Rust `Instant` | Rust std, 2026 | monotonic guarantees |
| https://docs.python.org/3/library/time.html | Python time module | 3.13/3.14 era | monotonic, perf_counter, time_ns |
| https://pkg.go.dev/time#hdr-Monotonic_Clocks | Go time package | Go std, 2026 | monotonic stripping rules |
| https://github.com/equinix-labs/otel-cli | otel-cli README | 2026 | `--start`, `--end`, background span |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/receiver/githubreceiver/README.md | githubreceiver README | 2026-12 | Alpha, id derivation |
| https://docs.github.com/en/rest/actions/workflow-jobs?apiVersion=2022-11-28 | GitHub job API | API 2022-11-28 | job timestamps |
| https://protobuf.dev/programming-guides/proto3/#updating | proto3 update rules | 2026 | field number and reserved rules |
| https://snowplow.io/blog/introducing-schemaver-for-semantic-versioning-of-schemas | SchemaVer | 2014, still cited | MODEL-REVISION-ADDITION |
| https://docs.brew.sh/Analytics | Homebrew analytics | 2026 | retention 365 days, collected fields |
| https://go.dev/doc/telemetry | Go telemetry | 2026 | weekly aggregation, upload allow-list |
| https://www.jaegertracing.io/docs/latest/architecture/ | Jaeger architecture | 2026 | no skew text (negative result) |

Primary sources (specs, registries, source READMEs, std docs, release notes): rows 1-30 other than the Snowplow, Homebrew, Go telemetry and Jaeger rows. Experiment artifacts: `.agents/research/telemetry-schema/scratch/schema-evolution-and-time/` (`v1/`, `v2/`, `v3/`, `check.out`, `check-breaking.out`, `check-breaking.exit`, `live-summary.txt`, `live-old/`, `live-typo/`, `live-new/`, `send.py`, `run-live.sh`, `run-all.sh`).

## Spot-check (independent, 2026-12-04)

Re-fetched primary sources and tried to refute 8 high-impact claims (several sub-claims each).

| Claim | Verdict | Source URL | Correction |
|---|---|---|---|
| semconv v1.45.0 published 2026-11-02; renames `db.client.connection.max`, `system.device`; deprecates `enduser.id`; RPC Stable | confirmed | https://api.github.com/repos/open-telemetry/semantic-conventions/releases/tags/v1.45.0 | Detail: `db.client.connection.max` became `db.client.connection.limit`; `system.device` became `system.device.name`. |
| Weaver v0.29.0 published 2026-12-03; YAML 1.2, strict `renamed_to`, OTLP/HTTP 4318, `--fail-on` with `--no-stats` | confirmed | https://api.github.com/repos/open-telemetry/weaver/releases/tags/v0.29.0 | Also breaking: Rego built-ins `yaml.marshal/unmarshal/is_valid` removed; min semconv v1.28.0. |
| Stability levels `development`/`alpha`/`beta`/`release_candidate`/`stable`; deprecated is a property; stable never changes level; groups never removed | confirmed | https://opentelemetry.io/docs/specs/semconv/general/semantic-convention-groups/ | none |
| All 16 `cicd.*` RC, none deprecated; `deployment.environment.name` Stable, `deployment.id`/`name` Development; `vcs.repository.*` renames | confirmed | https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/ , .../deployment/ , .../vcs/ | vcs: old names are Deprecated, as claimed. Not re-counted: "16 vcs.*", `process.*` RC. |
| Schema processor Alpha, hard renames by default, `migration` keeps both names, formats list, 3-version downgrade advice | confirmed | https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/schemaprocessor | none |
| `OTEL_SEMCONV_STABILITY_OPT_IN`: `http`, `http/dup`, `database`, `database/dup`, dup has precedence, six-month support floor, unset keeps old | confirmed | https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/ , https://opentelemetry.io/docs/specs/semconv/database/database-spans/ | none |
| Moratorium sentence; renames only via schema files; `service.*` "must never change" | corrected (wording) | https://opentelemetry.io/docs/specs/otel/versioning-and-stability/ | Moratorium quote exact. Spec wording is "MUST NOT be ever changed", not "must never change"; do not present the finding-2 phrase as a verbatim quote. Allowed renames: attributes, metrics, span events. |
| Trace API: explicit start "SHOULD only be set when span creation time has already passed"; omitted end = current time. Exemplars Stable, default `TraceBased`, base2 reservoir `min(20, max_buckets)`. OTLP/JSON MUST ignore unknown names; `timeUnixNano` decimal string; ids hex. Python `perf_counter` = `monotonic` clock since 3.13; Homebrew 365 days | confirmed | https://opentelemetry.io/docs/specs/otel/trace/api/ , .../metrics/sdk/ , https://opentelemetry.io/docs/specs/otlp/ , https://docs.python.org/3/library/time.html , https://docs.brew.sh/Analytics | Note: spec adds start MUST NOT be set explicitly when the API is called at the logical start. Compliance-matrix cells (exemplar support per SDK) and Weaver experiment results not re-verified: unverifiable here. |

