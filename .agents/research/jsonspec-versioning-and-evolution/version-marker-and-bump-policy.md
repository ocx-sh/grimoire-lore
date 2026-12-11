---
title: JSON version marker and bump policy
topic: JSON versioning and reader strictness - how a document declares its shape version, which changes force a bump, how readers treat unknown fields so additive change stays additive
agent: sonnet research subagent (clijson program)
model: sonnet
date_researched: 2026-12-11
sources_count: 14
scope: |
  Covers: version field name/type/position, per-document vs per-root vs per-command versions, a change classification table, unversioned-but-additive-only tools, the consumer algorithm, a caller pin flag, deprecation marking and windows, text-vs-JSON stability statement.
  Not covered: reader strictness on enums and unknown enum values (sibling dive; only the bump consequence is stated here), null-vs-absent presence policy (sibling dive; only its bump classification), identifier and timestamp formats.
  Fleet numbers are measured from local files on 2026-12-11; web claims come from pages fetched on that date.
---

# JSON version marker and bump policy

## Table of contents

1. Summary
2. Findings
   1. Prior art: what each tool puts in the marker
   2. What the marker versions: document, root, command, API
   3. Which changes bump (classification)
   4. Additive growth without a bump, and its limits
   5. Consumer algorithm
   6. Request-side pin flag
   7. Unversioned and additive-only tools
   8. Deprecation: marking and windows
   9. Stability statement: text vs JSON
   10. Fleet measurements
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Use one spelling fleet-wide: `schema_version`, a JSON integer, the first key of every root object. Measured today: 7 spellings across 30 schemas, 11 with none.
- The marker versions the shape of that one document root, not the tool release. `context.version`/tool version is not a shape version.
- Integer, not `"1.0"` string and not a date: the fleet's reports are 62 integer roots; only one outlier (execution-record `"1"`) is a string. Terraform's `"1.0"` major.minor string is the main counter-example (see Contested).
- Bump only on a breaking change. Additive change (new field, new enum value, new root, new optional flag) never bumps. cargo, Terraform minor-only, pip, AIP-180, ocx ADR all agree.
- Breaking = rename, retype, remove, new meaning, default-emission flip that removes a key, id-format change, enum value removal or meaning change, null-to-absent (or reverse) on a field consumers read. Everything else is additive.
- A new required output field is additive for readers (they ignore unknown keys). It is breaking only for a document the tool READS (input/config), where AIP-180 forbids new required fields.
- A tool may stay unversioned only if it publishes an additive-only doctrine, names its frozen surfaces, and has a mechanical gate. grim has this doctrine and 0 of 31 reports versioned; this is a valid fallback, not the target.
- Consumers: read the marker first, reject an unsupported major or unknown marker, ignore unknown properties, treat unknown enum values as non-fatal (sibling dive), never infer shape from the tool version.
- Producers never emit `additionalProperties: false` on an output schema; it converts every additive change into a break.
- Add a pin flag `--format-version N` (cargo precedent) only when a consumer cannot upgrade in lockstep with the tool. ocx deferred it deliberately; keep the deferral and record the trigger.
- Mark deprecated fields with JSON Schema `"deprecated": true` plus a `description` naming the replacement; keep the field until the next bump of that root. Never repurpose the key.
- Deprecated CLI flags keep working for 12 months or 2 releases (Kubernetes GA user-facing rule) and warn on stderr when used. Adopt as default window.
- Text output carries no compatibility promise; JSON output and exit codes are the contract. State this in the stability doc. Hyrum's law says people will depend on text anyway, so say it loudly and keep text free of machine-parse bait.
- Document-wide version bumps over-reach: ocx moved from one `reports/v1` to per-root integers because one root's break would refuse every command. Prefer per-root integer in the document, plus a tool-level map in `<tool> version --format json`.
- Mechanise: a schema differ with a ledger of acknowledged breaks (ocx: 78 `[[break]]` entries, rules B01.., G01..) turns "did you bump" into a red/green check.
- Fix the drift: ocx `errors.json` types `schema_version` as `integer, uint32, minimum 0`, while reports use `const N`. A schema must pin the marker with `const`, or consumers cannot reject.

## Findings

### 1. Prior art: what each tool puts in the marker

| Tool | Marker | Type | Position | Bump meaning | Source |
|---|---|---|---|---|---|
| Terraform JSON output | `format_version` | string `"1.0"` (major.minor) | top-level key | minor for additions, major for breaks | [Terraform JSON format](https://developer.hashicorp.com/terraform/internals/json-format) |
| cargo metadata | `version` | integer `1` | top-level key | "changed if incompatible changes are ever made" | [cargo metadata](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html) |
| pip install report | `version` | string `"1"` | top-level key | "only if and when backward incompatible changes are introduced" | [pip installation report](https://pip.pypa.io/en/stable/reference/installation-report/) |
| Stripe | `Stripe-Version` header | date + name, e.g. `2026-11-18.endive` | request header, not in body | each release carries a small set of breaking changes | [Stripe versioning blog](https://stripe.com/blog/api-versioning), [Stripe upgrades](https://docs.stripe.com/upgrades) |
| GitHub REST | `X-GitHub-Api-Version` | date `2022-11-28` | request header | breaking changes only in new version; additions in all | [GitHub API versions](https://docs.github.com/en/rest/about-the-rest-api/api-versions) |
| ocx reports | `schema_version` | integer | first key | per-root, ledger-driven | local ADR `adr_ocx_interface_contract.md` |

Facts worth copying exactly:

- Terraform: "Ignore any object properties with unrecognized names to remain forward-compatible with future minor versions" and "Reject any input which reports an unsupported major version" ([Terraform](https://developer.hashicorp.com/terraform/internals/json-format)). That is the consumer algorithm in two sentences.
- cargo: `--format-version` "Currently `1` is the only possible value", and "It is recommended to include the `--format-version` flag to future-proof your code" ([cargo metadata](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html)).
- cargo lists as NOT incompatible: adding fields, adding enum values, changing opaque representations such as Source ID ([cargo metadata](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html)). This is the clearest published "additive stays additive" list.
- pip: version `1` was declared stable in pip 23.0; tools "must check this field"; it follows pip's normal deprecation cycle; it is explicitly "not a PyPA interoperability standard" ([pip](https://pip.pypa.io/en/stable/reference/installation-report/)).
- GitHub: clients pass `X-GitHub-Api-Version`; default `2022-11-28`; versions supported "24 months after a newer API version is released"; older gets `410 Gone` ([GitHub](https://docs.github.com/en/rest/about-the-rest-api/api-versions)).
- Stripe: breaking changes live in per-change "version change modules" and responses are walked backward to the pinned version ([Stripe blog](https://stripe.com/blog/api-versioning)). This is a server-side model; a local CLI cannot afford it. Do not copy.

Correct vs incorrect marker:

```json
// correct: integer, first key, snake_case, const-pinned in the schema
{"schema_version": 1, "items": []}

// incorrect: five different spellings found in the fleet for the same idea
{"schemaVersion": "1"}     // ocx execution-record (string, camelCase)
{"format_version": 1}      // index config.json
{"schema": 1}              // indexer, 6 sites
{"version": 1}             // cargo style; collides with a domain "version" field
{"lock_version": 3}        // nested under [metadata], schema $id says v4
```

### 2. What the marker versions: document, root, command, API

Three granularities exist:

1. Per document (cargo, Terraform, pip): one number for the whole output. Fine when a tool has one document. A tool with 50 roots pays: any break refuses every command.
2. Per published root (ocx): each report root carries its own integer; "The version is a property of the published root, not of the Rust type" (ADR "Root convention" item 3). The ADR rejected a document-wide bump: "A document-wide bump refuses every command for one root's break" ([local ADR, decision table](/home/mherwig/dev/ocx-sh/ocx/.claude/artifacts/adr_ocx_interface_contract.md)).
3. Per request (Stripe, GitHub): version selected by the caller and honoured by the server. Needs a server able to emit old shapes. A CLI binary is one version; the pin selects an output shape only if the binary keeps old serializers (cargo does, with exactly one value today).

Decision: use (2) for tools with more than one report root, (1) for a tool with a single root. In both cases the marker sits inside the document so a saved file stays self-describing; do not rely on a header or flag as the only carrier, because stdout redirected to a file loses it.

The tool-level map: `ocx version --format json` additionally prints `contract: { errors: n, commands: {<path>: n}, reports: {<Root>: n} }` "so an SDK refuses a mismatched command before spawning it" (ADR, "Contract" section). That is the per-root answer to the question "which versions do you speak" without a pin flag. Copy it: any tool with per-root versions exposes the map on its version command.

Measured in this fleet (audit + baseline, 2026-12-11):

- ocx: 62 report roots in the audit: 52 const 1, 10 const 2 (baseline at tag v0.6.8 has 56 roots: 49 at 1, 7 at 2; the count grew with roots, version bumps came from the ledger). The ledger carries 78 `[[break]]` tables. ([audit json-output-contracts.md](/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-output-contracts.md), `crates/ocx_schema/contract/ledger.toml`)
- ocx `errors.json`: `schema_version` is `{"type":"integer","format":"uint32","minimum":0}` with no `const`, unlike every report root. A consumer cannot reject an unknown error-document major from the schema alone. The ADR says the errors document bumps `schema_version` and `$id` major together, so it needs `const`.
- ocx-mirror `plan` is at schema_version 5 (`plan.rs:239,261`; audit 3b), the only fleet document with a visible multi-bump history.
- grim: 0 of 31 reports carry any version marker; `schema_version` appears only in vote store and indexer ratings.
- Spellings: `schema_version` (integer), `schemaVersion` (string and OCI-mandated integer 2), `version`, `api`, `format_version`, `schema`, `lock_version`; 11 of 30 schemas have none ([audit json-file-formats-and-schemas.md s3b](/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-file-formats-and-schemas.md)).
- `$id` carries a version in 14 of 30 schemas; 12 unversioned URLs and 2 with none cannot express a break in the URL.

Borrowed standards keep their own spelling: OCI `schemaVersion` stays camelCase and integer, pinned by a test against the spec (audit). Rule: never rename a field you do not own; own marker is `schema_version`.

### 3. Which changes bump (classification)

Sources: [AIP-180](https://google.aip.dev/180) (adding fields/enums OK; no new required request fields; no removal; rename = remove+add; default change is breaking; no moving into/out of `oneof`), [protobuf dos and don'ts](https://protobuf.dev/best-practices/dos-donts/) (never reuse a tag, almost never change a type, reserve deleted numbers), [cargo](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html), [pip](https://pip.pypa.io/en/stable/reference/installation-report/) ("removing required fields, or changing the meaning or data type of existing fields"), [GitHub](https://docs.github.com/en/rest/about-the-rest-api/api-versions), [Kubernetes Rule #1](https://kubernetes.io/docs/reference/using-api/deprecation-policy/), ocx ADR "Versioning and the bump rule".

This is the table FAM-GATE implements. Direction: OUT = a document the tool writes; IN = a document the tool reads (config, manifest, lock, input).

| Change | OUT doc | IN doc | Differ rule (ocx code where one exists) |
|---|---|---|---|
| Add optional field | additive, no bump | additive | additive finding |
| Add required output field | additive, no bump (consumers ignore unknowns) | BREAKING (old files lack it) | IN: new `required` entry |
| Add enum value / union variant | additive (open enum, see sibling dive) | additive if reader ignores unknown, else breaking | additive |
| Remove field | BREAKING | additive (reader may ignore) | B-removal |
| Rename field | BREAKING (remove + add; AIP-180) | BREAKING | removal + addition pair |
| Retype field (string to int, scalar to array, int width narrowing) | BREAKING | BREAKING | type-change finding |
| Widen type (integer to number) | BREAKING for typed consumers, treat as retype | additive | flag as retype |
| Change meaning/unit, same key | BREAKING, `semantic` ledger entry | same | not machine-detectable; ledger `semantic` |
| Default-emission flip: key now omitted when it was always present | BREAKING | n/a | presence finding |
| Default-emission flip: key now emitted when it was omitted | additive | additive | additive |
| null to absent, or absent to null, on a read field | BREAKING (grim documents "absent means older grim", so a flip loses that signal) | BREAKING | presence finding |
| Enum value removed | BREAKING (K8s: constant value must exist until version removed) | BREAKING | value-removal |
| Enum value meaning changed / value reused | BREAKING (`semantic`); reuse is the worst case (protobuf: never reuse a tag) | same | `semantic` |
| Identifier format change (digest algo, slug case, path style) | BREAKING | BREAKING | description/pattern diff, else `semantic` |
| Change a default value of an IN field | BREAKING (AIP-180) | BREAKING | default diff |
| Move field between nested objects | BREAKING (remove + add) | BREAKING | removal + addition |
| Move into/out of a tagged union arm | BREAKING (AIP-180 oneof rule) | BREAKING | removal + addition |
| Tighten a constraint on IN (minimum, pattern, maxLength) | n/a | BREAKING | constraint diff |
| Widen a constraint on IN | n/a | additive | additive |
| Tighten a constraint on OUT (new `maximum` you honour) | additive | n/a | additive |
| Description reworded, meaning kept | no bump, ledger line `doc` | same | `doc` entry |
| New root / new command | additive, starts at 1 | - | version must be 1 (ocx) |
| Removed root / command | BREAKING, no version check (nothing to bump) | - | B01 / G01 |
| Opaque field internals (`x-ocx-opaque`, cargo Source ID) | not a change | same | leaf compare only |

Incorrect vs correct in a diff:

```diff
-"status": "ok"                      // incorrect: retype to an object is a break with no bump
+"status": {"code": "ok"}

+"status_detail": {"code": "ok"}     // correct: new key beside the old; old stays until the next bump
 "status": "ok"
```

Design consequence: a "breaking finding" with no matching `[[break]]` ledger entry fails; an entry with no finding is stale and fails (ocx rule: "Bump without entry / stale entry: red"). Both directions must be red, otherwise the ledger rots.

### 4. Additive growth without a bump, and its limits

- cargo reserves the right: "New fields will be added when needed. Reserving this helps Cargo evolve without bumping the format version too often." The same text covers enum values ([cargo](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html)).
- Terraform differs: it bumps the MINOR for additions ([Terraform](https://developer.hashicorp.com/terraform/internals/json-format)). The value is that a consumer can tell "has field X" from the version. The cost is a number that moves on every release and a consumer that has to compare, not equal. Fleet choice: no minor. Reason: ocx ADR "Additive: no ledger, no bump"; a feature probe (field present) replaces minor-sniffing.
- Always-present-null (grim) makes the probe explicit: "`null` means this artifact is unrated... while an absent `rating` key means this grim predates the field. A client can tell those apart without sniffing the version" ([grim stability.md:100-135](/home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/stability.md)). ocx takes the opposite presence rule (omit unset, never null, IC-04). That conflict belongs to the presence sibling dive; for versioning the consequence is: where you omit unset keys you can NOT use absence to mean "older tool", so you need either a marker bump or a documented feature probe. Hyrum's law ([hyrumslaw.com](https://www.hyrumslaw.com/)): "all observable behaviors of your system will be depended on by somebody" - so key order, pretty-printing, and array order are also depended on; ocx pins pretty-print and first-key position in the ADR for that reason.
- Limit: "additive" assumes the consumer ignores unknowns. A consumer that validates with `additionalProperties: false` or deserializes with `deny_unknown_fields` (serde) turns every addition into a break. Producers cannot enforce this; they can only publish a schema without `additionalProperties: false` (ocx IC-18) and state the consumer rule.

### 5. Consumer algorithm

Canonical (from [Terraform](https://developer.hashicorp.com/terraform/internals/json-format) plus [pip](https://pip.pypa.io/en/stable/reference/installation-report/) plus ocx ADR enum policy):

```
1. parse the document; if not valid JSON -> fail with parse error (never partial)
2. v = doc["schema_version"]
   - missing  -> treat as pre-marker legacy ONLY if the tool documents that era; else reject
   - not an integer you know -> reject, error message names the value and your supported set
3. if v not in SUPPORTED -> reject ("unsupported major"); never "try anyway"
4. read only the fields you use; ignore every other key
5. unknown enum value -> do not crash; treat as "unspecified"; for success decisions,
   unknown status counts as FAILURE and the exit code is authoritative (ocx ADR)
6. never branch on the tool's own release version to decide shape
```

Why step 3 rejects: pip says tools "must check this field to ensure they support the corresponding version"; Terraform says reject. Silent best-effort parsing is how a renamed field becomes a null-pointer in an agent loop.

Incorrect consumer (typical AI-written):

```python
data = json.loads(out)
for item in data["items"]:         # no version check; KeyError on a v2 that renamed items
    print(item["name"])
```

Correct:

```python
data = json.loads(out)
if data.get("schema_version") != 1:
    sys.exit(f"unsupported schema_version {data.get('schema_version')!r}; supported: 1")
for item in data.get("items", []):
    print(item["name"])
```

ocx's own consumer `ocx-mirror` spawns `ocx --format json` at 6 sites with a runtime consumer gate; the ADR calls this "lockstep with per-item refusal" and ties it to the `contract` map above.

### 6. Request-side pin flag

- cargo: `--format-version=1`, one value today; recommended always ([cargo](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html)). The pin costs nothing while there is one value and creates the seam for a second.
- GitHub and Stripe: the header pin is the core of the model; Stripe says "specify the version for each request ... so your code determines the API version instead of your Dashboard settings" ([Stripe upgrades](https://docs.stripe.com/upgrades)). Default-by-account is the failure mode. For CLIs: never default the pin to a mutable "latest" without telling the caller; the default must be documented and stable.
- ocx: "Request-side version pinning (`cargo metadata --format-version`, GitHub's dated API version) was weighed and deferred: lockstep with per-item refusal is coherent pre-1.0; the post-1.0 trigger is a consumer that cannot upgrade with ocx" (ADR "Versioning and the bump rule").

Decision for the guideline:

- Name: `--format-version <N>`, integer, the same N as the marker. Not `--schema-version`, not `--api-version` (the flag selects the OUTPUT shape).
- A tool MUST NOT ship the flag until it can emit two shapes. When shipped: accepted values are the current and the previous major; an unsupported value exits 64 (usage) with an error document naming the supported set; omitting the flag yields the current major and is documented as "latest, may change at a major".
- Trigger to ship: a documented consumer that cannot upgrade in lockstep (ocx's post-1.0 trigger). Until then the tool-level `contract` map is the compatibility handshake.
- With per-root versions, the flag takes one number only if there is one document. For multi-root tools, a per-command pin (`--format-version` applies to that command's root) is the only coherent reading; do not invent a global pin.

### 7. Unversioned and additive-only tools

grim is the fleet's example: additive-only doctrine, 0/31 reports versioned. Its stability doc commits to: a minor release may add fields and annotations but never changes the meaning of an existing key and never stops emitting one a reader could rely on; optional report fields are always present (explicit `null`); "Strictly fewer names in an already-present array is not a shape change"; "only exit codes and structured JSON output are contracts" ([grim stability.md](/home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/stability.md)).

Verdict: a tool MAY stay unversioned if and only if all of these hold:

1. It publishes the additive-only statement with the closed list of what is frozen (names, types, exit codes, sort keys) and what is not (search ranking, text).
2. It has no breaking change in its history, or has a documented replacement path: breaking = new key name or new command, never in-place retype (AIP-180 rename rule: add new, keep old).
3. A mechanical gate proves 1 and 2: a golden-schema diff in CI that fails on any non-additive finding. grim has no such gate today (audit finding 2: "No versioned or schema-checked report contract in grim").
4. The doc says how a consumer detects an old tool without a marker (always-present-null, or a field probe), because absence of a marker removes the version handshake.

Cost of unversioned: the first unavoidable break has no channel. The upgrade path is then "add `schema_version` as a new key, starting at 2" (the ocx convention for formerly unwrapped roots: starts at 2 when the ledger lists it), because a legacy document without a marker is semantically version 1. Write that rule down now.

### 8. Deprecation: marking and windows

- Field marking: JSON Schema 2020-12 `deprecated` is an annotation: "applications SHOULD refrain from usage of the declared property"; it does not make instances invalid ([JSON Schema validation 9.3](https://json-schema.org/draft/2020-12/json-schema-validation#name-deprecated-readonly-and-wri)). Annotation only. Use it plus a `description` starting with `Deprecated:` and naming the replacement key. Keep emitting the field.
- Window for fields: Kubernetes: a field "must exist and function until API v1 is removed"; a constant value "must exist and function until API v1 is removed" ([K8s deprecation policy](https://kubernetes.io/docs/reference/using-api/deprecation-policy/)). Translate: a deprecated output field stays until the next bump of that root; removal IS the bump.
- Window for CLI flags/commands: K8s Rule 5a (user-facing, GA): "no less than 12 months or 2 releases (whichever is longer)"; beta 3 months or 1 release; alpha 0; Rule 6: "Deprecated CLI elements must emit warnings (optionally disable) when used" ([K8s](https://kubernetes.io/docs/reference/using-api/deprecation-policy/)). Rule 5c: do not deprecate toward a less-stable alternative.
- Other windows: GitHub 24 months after a newer version; AIP-181 beta: "reasonable deprecation period", defined when the component is marked beta ([AIP-181](https://google.aip.dev/181)); SemVer: deprecation itself is a MINOR release ([semver.org](https://semver.org/)).
- Warnings go to stderr, never into the JSON document (mixing breaks the one-document rule).
- Marking pre-1.0 components: use an explicit "experimental" label, as grim does for hooks and NDJSON progress events (stability.md:530-544). Rule 5 of K8s: unlabelled = GA.

```json
// correct: schema excerpt
"digest_str": {"type": "string", "deprecated": true,
               "description": "Deprecated: use `digest`. Removed at the next schema_version bump."}
```

### 9. Stability statement: text vs JSON

- grim states it: "human-readable log or error text carry no compatibility promise — only exit codes and structured JSON output are contracts" ([grim stability.md](/home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/stability.md), around line 683). ocx's ADR repeats the scope: plain-text output is outside the contract.
- Hyrum's law is why the sentence is needed: users will parse text anyway ([Hyrum](https://www.hyrumslaw.com/)). The stability doc should say what to do instead: use `--format json`.
- Content of the statement (checkable): (a) JSON documents carry `schema_version`; additive keys appear without notice; (b) removal/rename/retype needs a bump and a changelog entry; (c) exit codes are frozen per the exit table; (d) text, log lines, progress, help layout may change in any release; (e) search ranking and sort of unsorted lists are not frozen unless a sort key is documented; (f) experimental surfaces are named and exempt.

### 10. Fleet measurements (summary)

| Measure | Value | Evidence |
|---|---|---|
| Version-field spellings | 7 | audit 3b |
| Schemas with no in-band version | 11 of 30 | audit 3b |
| `$id` styles | 5; only 14 of 30 can encode a break | audit |
| ocx report roots with `schema_version` | 62 of 62 | audit json-output-contracts |
| ocx roots at 1 / at 2 | 52 / 10 (audit); baseline v0.6.8: 49 / 7 | audit; `contract/baseline/reports.json` counted 2026-12-11 |
| ocx ledger entries | 78 `[[break]]` | `contract/ledger.toml` |
| ocx errors `schema_version` | uint32, min 0, no `const` | `contract/baseline/errors.json` |
| ocx-mirror plan | schema_version 5 | audit 3b |
| grim versioned reports | 0 of 31 | audit |
| Lock files | `lock_version` under `[metadata]`; ocx.lock on disk 3 vs schema `$id` v4 | audit 3b |

## Normative guidance candidates

Each rule: statement; rationale; verify; check class.

1. **Name the marker `schema_version`.**
   - Rationale: 7 spellings today; agents copy the neighbour's key.
   - Verify: every JSON document the tool emits or reads, except borrowed-standard formats, has top-level `schema_version`.
   - DETERMINISTIC. Probe: JSON sample validation plus schema lint. Algorithm: for each `*.schema.json` (output) or captured sample, assert `properties.schema_version` exists; grep the repo for `"schemaVersion"|"format_version"|"lock_version"|"api"\s*:` in output schemas and flag any not on the borrowed-standard allowlist.

2. **The marker is a JSON integer, `minimum: 1`, and the schema pins it with `const N`.**
   - Rationale: a string or unpinned uint32 cannot be rejected by a validator (ocx errors.json drift; execution-record `"1"`).
   - Verify: schema property equals `{"type":"integer","const":N}`.
   - DETERMINISTIC. Probe: schema lint. Algorithm: load schema, resolve `properties.schema_version`; fail unless `type=="integer"` and `const` is a positive integer; fail on `format: uint32` or missing `const`.

3. **The marker is the first key of the root object and the root is an object (lists wrap as `{schema_version, items}`).**
   - Rationale: a streaming or truncated reader can reject before parsing the rest; ocx IC-02/IC-03.
   - Verify: captured sample's first key.
   - DETERMINISTIC. Probe: JSON sample check with an order-preserving parser. Algorithm: run each command with `--format json`; `json.loads(out, object_pairs_hook=list)`; assert `pairs[0][0]=="schema_version"`; assert top level is not an array.

4. **JSON Lines: the first line is a header object `{"schema_version":N,"type":"header",...}`, or each line carries `schema_version`; choose one per tool and state it.**
   - Rationale: a line stream has no root; without it a mid-stream reader has no handshake. (No primary source found; derived from the root rule. Flag as ours.)
   - Verify: first line of a captured stream.
   - DETERMINISTIC. Probe: sample check. Algorithm: capture stream; parse line 1; assert `schema_version` present.

5. **The marker versions the document shape, never the tool release; a version bump needs a schema change finding or a `semantic` ledger entry; a schema change finding of class BREAKING needs a bump.**
   - Rationale: two-way gate; stale entries rot.
   - Verify: CI differ between the last release baseline and current golden.
   - DETERMINISTIC. Probe: schema diff. Algorithm: classify each finding with the table in Findings 3; for each affected root, `expected = baseline_version + (1 if any BREAKING finding or semantic entry else 0)`; fail if `current != expected`; fail on a ledger entry matching no finding.

6. **Additive changes never bump; removal, rename, retype, meaning change, key-omission flip, enum value removal or reuse, id format change always bump.**
   - Rationale: the table in Findings 3; one of cargo, AIP-180, pip, ocx.
   - Verify: the differ above plus review of `semantic` cases.
   - DETERMINISTIC for structure (differ); JUDGMENT for meaning/unit/id-format. Heuristic "same key, same bytes, same meaning": the reviewer answers "could a consumer written against v-prior produce a wrong answer, not an error, from this output?" If yes, it is `semantic`: bump.

7. **Output schemas never set `additionalProperties: false`; consumers ignore unknown properties (no `deny_unknown_fields` on reader types of tool output).**
   - Rationale: converts additive changes into breaks (Terraform consumer rule; ocx IC-18).
   - Verify: grep.
   - DETERMINISTIC. Probe: grep/static parse. Algorithm: in output schemas search `"additionalProperties"\s*:\s*false`; in Rust consumers grep `deny_unknown_fields`; in Python consumers grep dataclass strictness (`extra="forbid"` for pydantic); fail on any hit not on an input-config allowlist.

8. **Consumers check the marker before reading other keys, reject any version not in their supported set with an error naming both, and never parse best-effort.**
   - Rationale: Terraform "Reject any input which reports an unsupported major version"; pip "Tools must check".
   - Verify: consumer source and a negative test feeding `schema_version: 999`.
   - DETERMINISTIC. Probe: static source parse plus fixture. Algorithm: for every call site spawning `<tool> ... --format json` (grep for `--format`, `json`), assert a version comparison within N lines of the parse; run the consumer test with a doc where `schema_version` is bumped by 1 and assert non-zero exit.

9. **Do not use the tool's release version to infer shape.**
   - Rationale: `context.version` is the tool version, not a shape version (audit).
   - Verify: grep consumers for semver comparison on tool version used to branch on fields.
   - JUDGMENT. Heuristic: "version sniffing". Question: does this branch choose a parser by tool version rather than `schema_version` or field presence?

10. **A multi-root tool exposes a map of its supported marker values in `<tool> version --format json` as `contract: {<command or root>: N}`.**
    - Rationale: lets a consumer refuse before spawning; ocx implements it.
    - Verify: sample of `version --format json`.
    - DETERMINISTIC. Probe: sample check. Algorithm: run `<tool> version --format json`; assert `contract` object; assert every command in the `--help` walk with a `--format` flag appears as a key; assert each value equals that command's sample `schema_version`.

11. **Pin flag: if shipped, it is `--format-version <N>`; N equals the marker; unsupported N exits 64 and prints the error document with the supported set; an absent flag means current major and the help text says so. Do not ship it before two shapes exist.**
    - Rationale: cargo precedent; ocx deferral reason.
    - Verify: help walk and a call with an unsupported N.
    - DETERMINISTIC. Probe: binary `--help` walk and exit-code probe. Algorithm: grep `--help` for `--format-version`; if present, run with `999` and assert exit 64 and a JSON error document; if absent, no check. Also flag lookalikes `--schema-version`, `--api-version`, `--json-version`.

12. **A tool that stays unversioned publishes the four stability-doc items of Findings 7 (frozen surfaces, additive-only wording, consumer-detects-old-tool mechanism, experimental list) and runs a golden-schema diff that fails on any BREAKING finding.**
    - Rationale: no marker means the doctrine and the gate are the only contract.
    - Verify: the doc contains the headings; CI job exists.
    - DETERMINISTIC for the gate (schema diff, same algorithm as rule 5 without version arithmetic: fail on any BREAKING). JUDGMENT for doc completeness: question "can a consumer tell from this page which keys are frozen and how to detect an old tool?".

13. **Deprecated output fields stay emitted and carry `"deprecated": true` plus a `Deprecated:`-prefixed description naming the replacement; removal happens only at a bump of that root.**
    - Rationale: K8s field rule; JSON Schema 9.3 annotation.
    - Verify: schema scan.
    - DETERMINISTIC. Probe: schema lint. Algorithm: for each property with `deprecated: true`, assert `description` matches `^Deprecated: .+` and names a sibling property key; for each property removed since the baseline, assert it was `deprecated: true` in the baseline OR the root's version was bumped.

14. **A deprecated flag or command keeps working at least 12 months or 2 releases, whichever is longer, and prints a one-line warning on stderr on every use; the warning never enters stdout JSON.**
    - Rationale: K8s Rules 5a and 6; one-document rule.
    - Verify: run the deprecated flag.
    - DETERMINISTIC. Probe: binary probe. Algorithm: run the deprecated flag with `--format json`, capture streams separately; assert exit 0 (or the same as non-deprecated), stderr matches `(?i)deprecated`, stdout parses as one JSON document. Window is JUDGMENT: reviewer checks changelog dates against the deprecation entry.

15. **Never reuse a removed field name, enum value, or id with a different meaning; record removed names in the ledger or a `reserved` list in the schema.**
    - Rationale: protobuf "Never re-use a tag number"; stale readers and logs keep old data.
    - Verify: differ compares added names to the removed-names list.
    - DETERMINISTIC. Probe: schema diff plus ledger. Algorithm: maintain `removed[]` from ledger breaks `B01`-class; fail when an added property or enum value is in `removed[]`.

16. **Stability doc states: JSON documents and exit codes are the contract; help text, log lines, progress output and text tables are not; experimental surfaces are named.**
    - Rationale: Hyrum's law; grim and ocx precedent.
    - Verify: doc grep.
    - DETERMINISTIC. Probe: grep. Algorithm: stability page contains a sentence matching `(exit codes?).*(JSON)` and a section named `experimental` (or the statement "none"); fail when absent.

17. **Lock and state files that the tool reads back carry the same `schema_version` spelling at top level (TOML: top-level key, not nested under `[metadata]`), and the on-disk value equals the schema `$id` major.**
    - Rationale: ocx.lock on disk `lock_version = 3` under `[metadata]` while schema `$id` is v4; the reader cannot trust either.
    - Verify: sample file vs `$id`.
    - DETERMINISTIC. Probe: sample validation. Algorithm: parse the checked-in lock; read marker; parse `$id` `/vN.json`; assert equal.

18. **`$id` carries the marker major (`/<kind>/vN.json`) for any schema with an in-band marker; a bump changes both together.**
    - Rationale: 14 of 30 can express a break in the URL; the rest cannot.
    - Verify: regex.
    - DETERMINISTIC. Probe: schema lint. Algorithm: assert `$id` matches `/v(\d+)\.json$` and `N == properties.schema_version.const` when document-wide; for per-root wrappers, `$id` changes only on layout change (ocx rule).

19. **New roots and commands start at version 1; a legacy unversioned document that gains a marker starts at 2.**
    - Rationale: an unmarked document is implicitly v1; avoids reusing 1 for a different shape.
    - Verify: differ first-seen check.
    - DETERMINISTIC. Probe: schema diff. Algorithm: root absent from baseline requires `const==1`; root present in baseline without marker requires `const==2`.

20. **Consumers of enumerated output fields treat an unknown value as non-success; the exit code decides success.**
    - Rationale: ocx ADR enum policy; linked to the sibling dive.
    - Verify: consumer test with an unknown status.
    - JUDGMENT (sibling dive owns the detailed check). Question: "does an unknown value reach a success branch?"

## AI-agent angle

Designing the interface (what an LLM gets wrong):

| Mistake | Smallest mechanical check |
|---|---|
| Picks a marker spelling by imitation (`version`, `schemaVersion`, `format_version`), or omits it | Rule 1 grep + schema lint; run on every new `--format json` sample |
| Emits `schema_version` as string `"1"` or as a nested key, not first | Rule 2/3 sample check |
| Bumps on every added field (feels cautious) or never bumps after a rename | Rule 5 differ: `expected` vs `current` |
| Renames a field "for consistency" in place | Differ finding removal+addition; require a ledger entry |
| Adds `additionalProperties: false` because strict looks tidy | Rule 7 grep |
| Writes a `semver` tool version into the document and calls it the shape version | Schema lint: `schema_version` must be an integer; reject semver pattern |
| Invents `--api-version` or `--schema-version` flag | Rule 11 lookalike grep |
| Removes a deprecated field in a minor release | Rule 13 baseline comparison |
| Adds a deprecation warning to stdout JSON | Rule 14 stream split probe |
| Writes a stability doc claiming everything is stable, including text | Rule 16 grep for the exit-code/JSON sentence and the experimental section |

Calling the interface (what an LLM gets wrong):

| Mistake | Smallest mechanical check |
|---|---|
| Parses output without reading the marker; copies cargo's `jq .packages` habit | Rule 8 negative test with `schema_version` bumped by 1 |
| Treats an unexpected key as an error (strict models, `deny_unknown_fields`) | Rule 7 grep on consumer code |
| Branches on tool `--version` text | Rule 9 judgment heuristic; grep for version parse near JSON parse |
| Omits the pin when the tool offers one (cargo `--format-version=1`) | Grep scripts for `cargo metadata` without `--format-version`; same for any tool whose help lists `--format-version` |
| Scrapes text tables and ignores `--format json` | Grep consumers for tool invocations without a format flag; Rule 16 states text is not a contract |
| Assumes absent key means "false/empty" | Judgment: "does this default depend on a key that may be absent on older tools?"; for grim-style tools the key is always present |
| Reads `ocx version` output to detect a version string instead of the `contract` map | Rule 10 sample shows the map; document it in the skill |

## Contested / evolving

- Integer vs `"major.minor"` string. Terraform uses `"1.0"` and bumps minor on addition; cargo, pip, ocx use one integer and no minor. Trend (as of 2026-12): integer-only for CLIs because "feature probe by presence" replaces the minor. Terraform's minor still has value where consumers need "has feature X" without probing; ocx chose against it. Depends on: whether the document needs consumers to gate behaviour on the presence of an additive field.
- Date versions (Stripe, GitHub) vs integers. Dates suit services that carry many simultaneous versions and a per-change backport machine. They do not suit a single binary. GitHub's 24-month window and Stripe's account pin are server concerns. Not recommended for CLI documents.
- Null vs absent for additive fields: grim's always-present-null keeps "older tool" detectable; ocx's omit-unset (IC-04) does not. Neither is wrong; they imply different versioning duties (Findings 4). Unresolved across the fleet; presence sibling dive decides.
- Document-wide vs per-root version. cargo and Terraform are document-wide (one document). ocx moved to per-root after a design review. Trend: per-root once a tool has more than a handful of roots.
- Pin flag timing: cargo ships it with one value from day one; ocx defers until a consumer needs it. Practice splits; ocx's trigger rule (a consumer that cannot upgrade in lockstep) is the portable criterion. Cargo's behaviour is cheap insurance when the flag costs nothing.
- Kubernetes enum deprecation: values are retained until the whole API version is removed, which presumes versioned API groups. For a CLI without a pin, the closest equivalent is "until the next bump of that root".
- Stripe's thin events (visible on the 2026 upgrades page) deliberately avoid versioned payloads: "Thin event payloads are unversioned" ([Stripe upgrades](https://docs.stripe.com/upgrades)). Era-specific; trend toward notification-plus-fetch for webhooks, not relevant to CLI stdout.
- Not verified here: the 2026 state of the GitHub 24-month window beyond the fetched page; the Stripe blog is a 2017 article, its design principles still stand, but cadence numbers on the current changelog are not read.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://developer.hashicorp.com/terraform/internals/json-format | Terraform JSON output format, `format_version` rules | Terraform 1.1+ (format 1.0) | Two-sentence consumer algorithm; minor-on-addition model. Primary. |
| https://doc.rust-lang.org/cargo/commands/cargo-metadata.html | cargo metadata reference, `--format-version`, compatibility list | current stable cargo | Only published "not-breaking" list incl. enum values; pin flag. Primary. |
| https://pip.pypa.io/en/stable/reference/installation-report/ | pip installation report, `version: "1"` | pip 23.0+ | Bump only on incompatible; "tools must check". Primary. |
| https://stripe.com/blog/api-versioning | Stripe, APIs as infrastructure: future-proofing with versioning | 2017 | Date versions, version change modules, pinning. Primary; era-flagged. |
| https://docs.stripe.com/upgrades | Stripe upgrade guide | page shows 2026-11-18 version | Pin per request, SDK pinning, thin events unversioned. Primary. |
| https://docs.github.com/en/rest/about-the-rest-api/api-versions | GitHub REST API versions | 2022-11-28 version, current page | 24-month window, additive in all versions, 410 Gone. Primary. |
| https://google.aip.dev/180 | AIP-180 backwards compatibility | current | Field/enum/default/oneof change rules. Primary. |
| https://google.aip.dev/181 | AIP-181 stability levels | current | Alpha/beta/stable deprecation semantics. Primary. |
| https://kubernetes.io/docs/reference/using-api/deprecation-policy/ | Kubernetes deprecation policy | current (v1.19+ Warning headers) | CLI flag windows (12 months/2 releases), field and enum rules, warnings. Primary. |
| https://protobuf.dev/best-practices/dos-donts/ | Protobuf dos and don'ts | current | Never reuse tags, reserve removed, enum unknowns. Primary. |
| https://www.hyrumslaw.com/ | Hyrum's law | 2010s | Why unpromised text and ordering become contract. |
| https://semver.org/ | Semantic Versioning 2.0.0 | 2013 | Public API declaration; deprecation = minor. |
| https://json-schema.org/draft/2020-12/json-schema-validation#name-deprecated-readonly-and-wri | JSON Schema `deprecated` annotation | 2020-12 draft (annotation since 2019-09) | Exact keyword semantics: annotation, not assertion. Primary. |
| /home/mherwig/dev/ocx-sh/ocx/.claude/artifacts/adr_ocx_interface_contract.md | ocx interface contract ADR: root convention, bump rule, enum policy, `contract` map | 2026 | Fleet reference design; ledger and differ. Primary (local). |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/contract/ledger.toml | ocx break ledger header and 78 entries | 2026 | Rules `B01`, `G01`, `doc`, `semantic`. Primary (local). |
| /home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/stability.md | grim stability doctrine, additive-only | 2026 | Always-present-null; text-vs-JSON contract sentence. Primary (local). |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-file-formats-and-schemas.md | Fleet audit: 7 spellings, 11 unversioned | 2026-12 | Measurements for Findings 2 and 10. |
