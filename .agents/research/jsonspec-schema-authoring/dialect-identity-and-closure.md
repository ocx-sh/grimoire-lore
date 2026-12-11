---
title: "JSON Schema authoring: dialect, identity, closure, formats, publishing"
topic: "JSON Schema authoring and generation: what makes a published schema correct, referenceable and evolvable; how generated schemas stay honest for emitters, readers and LLM consumers"
agent: sonnet worker (workflow clijson, research lane jsonspec-schema-authoring)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers dialect pin, $id grammar and version bumps, closure per document class and composition, format policy, extension keyword prefix, the $schema key in config files, publishing completeness, and the lints that check each.
  Measured on the fleet: grim 0.16.0 and ocx 0.6.8 probed in scratch dirs; ocx/grim schema output files; the clijson fleet audit for the 30-schema counts.
  Not covered: instance validation in CI (FAM-GATE), JSON output naming/null/enum design (other lanes). JDOC-EVO's closure table was not available to this lane; the table in 1.3 is derived from the fleet audit and must be reconciled with it.
---

# JSON Schema authoring: dialect, identity, closure, formats, publishing

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  - 1.1 Dialect pin
  - 1.2 $id grammar and version bumps
  - 1.3 Closure per document class
  - 1.4 Composition: unevaluatedProperties
  - 1.5 Format policy
  - 1.6 Extension keywords
  - 1.7 The $schema key in config files (probe)
  - 1.8 Publishing completeness (probe)
  - 1.9 Schemas for LLM consumers
  - 1.10 Lint toolbox
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- Pin every published schema to `"$schema": "https://json-schema.org/draft/2020-12/schema"`; the fleet is already 30/30 on it. Draft-07 is only a derived artifact for SchemaStore submission.
- `$id` is `https://<host>/schemas/<kind>/v<N>.json`: kind and major version in the URL, absolute, no fragment. Fleet today: 13 of 30 comply.
- Bump `N` only for a breaking change (a previously valid instance becomes invalid, or a consumer of the old schema would misread a new instance). Additive changes keep the URL.
- The in-band version field of the document and `N` in `$id` must be the same number; probe by comparison.
- Closure is per document class, not global: authored input files are closed, emitted reports are open at the root, shared multi-version files are closed for the writer and tolerant in the reader.
- Closed + composed: use `unevaluatedProperties: false` at the composing root only. `additionalProperties: false` inside an `allOf` branch rejects the sibling branch's fields.
- `format` is an annotation in 2019-09 and 2020-12 and validator support diverges (270 findings across 29 validators in 2026). Use only registered formats, and back identifiers with an anchored `pattern`.
- Delete `format: uint8|uint16|uint32|uint64|uint|int32`: not registered, ignored by validators. Emit `type: integer` with `minimum` / `maximum`. Fleet today: 68 occurrences in the ocx reports schema.
- Every non-vocabulary keyword starts with `x-<owner>-`. The January 2025 stable-spec post names `x-` as the convention and says unknown keywords will stop being acceptable.
- Ajv in strict mode fails compilation on unknown keywords and unknown formats: the fleet's `x-ocx-*` keywords and `uintN` formats break strict consumers unless registered.
- TOML config files must not carry a `"$schema"` key: grim and ocx strict readers reject it (ocx exit 78). Use the `#:schema <url>` comment directive. JSON config files must declare and accept a root `$schema`.
- Every `<tool> schema --kind K` must resolve at its `$id` with a 200 and a body identical to the CLI output. Measured: `https://grimoire.rs/schemas/grim-hook.schema.json` is 404.
- `$id` file names must derive mechanically from the CLI kind; grim mixes `grimoire-config`, `grimoire-lock` with `grim-hook`, `grim-publish`, `grim-mcp`, `grim-settings`.
- Generate schemas from reader types in the build, publish from the build output, and lint with `jsonschema lint`, `check-jsonschema --check-metaschema` and Ajv strict.
- A schema given to an LLM structured-output API is a derived subset profile, not the published schema: `additionalProperties: false` on every object, no recursion, restricted formats and numeric limits.
- Stale or ignored build output (for example `vendor-manifest/v2.json` carrying a v1 `$id`) must be caught by an `$id`-equals-path check.

## Findings

### 1.1 Dialect pin

- 2020-12 is the dialect all 30 fleet schemas use (audit: `json-file-formats-and-schemas.md`, Draft column). `$schema` identifies the dialect; the stable-spec post tells authors to set it ([stable-json-schema](https://json-schema.org/blog/posts/stable-json-schema)). Understanding JSON Schema: "It's recommended that all JSON Schemas have a `$schema` keyword", and it must be at the root of the document ([reference/schema](https://json-schema.org/understanding-json-schema/reference/schema)). Without it the choice is implementation-defined (same page).
- Core: `$schema` "MUST NOT appear in non-resource root schema objects" ([2020-12 core §8.1.1](https://json-schema.org/draft/2020-12/json-schema-core)).
- Why not newer: the spec's 2025 plan was year-named stable releases. The blog index read on 2026-12-11 lists three 2026 posts (format test suite 2026-08-24, IETF 2026-07-06, conference wrap-up 2026-05-16) and none announces a new dialect or stable release ([blog index](https://json-schema.org/blog)). Era note: re-check this line before relying on it; a stable release would introduce a new `$schema` URI and would not invalidate 2020-12.
- Why not draft-07 as the primary: SchemaStore still recommends it ("We recommend using the `draft-07` JSON schema version"; `$ref`ed schemas must share the draft) ([SchemaStore CONTRIBUTING](https://raw.githubusercontent.com/SchemaStore/schemastore/master/CONTRIBUTING.md)). Consequence: a schema submitted to SchemaStore is a separately generated draft-07 artifact; `unevaluatedProperties`, `$defs` (renamed from `definitions` in 2019-09, [release notes](https://json-schema.org/draft/2019-09/release-notes)) and `$anchor` do not carry over.
- Correct: `{"$schema":"https://json-schema.org/draft/2020-12/schema","$id":"https://grimoire.rs/schemas/hook/v1.json",...}`
- Incorrect: `"$schema":"http://json-schema.org/draft-07/schema#"` in a published fleet schema; bare `http://json-schema.org/schema#` (deprecated, [reference/schema](https://json-schema.org/understanding-json-schema/reference/schema)).

### 1.2 $id grammar and version bumps

- Spec: `$id` "MUST represent a valid URI-reference", "MUST NOT contain a non-empty fragment" ([core §8.2.1](https://json-schema.org/draft/2020-12/json-schema-core)). It is the canonical URI, so `$ref`s resolve against it; a wrong `$id` silently re-bases every relative `$ref`.
- Fleet measurement (30 schemas, audit): 13 are `/<kind>/vN.json` (12 ocx + url-index), 1 is `-vN.schema.json` (indexbot), 12 are unversioned, 2 other unversioned (glossary, drift), 2 have none. 14 of 30 can express a breaking change in the URL. The catalog `$id` is an unpinned CDN path (`cdn.jsdelivr.net/npm/@ocx-sh/catalog/src/...`).
- Measured live, grim 0.16.0 (`grim schema --kind K --format json | jq -r '."$id"'`): config `grimoire-config.schema.json`, lock `grimoire-lock.schema.json`, hook `grim-hook.schema.json`, publish `grim-publish.schema.json`, mcp `grim-mcp.schema.json`, settings `grim-settings.schema.json`; all under `https://grimoire.rs/schemas/`. None carries a version. Prefix is `grimoire-` for two and `grim-` for four; the CLI kind (`config`, `hook`) matches neither.
- Measured: ocx tree `website/src/public/schemas/` has `<kind>/vN.json` with `$id` `https://ocx.sh/schemas/<kind>/v<N>.json` for all kinds except `vendor-manifest/v2.json`, whose `$id` ends `vendor-manifest/v1.json` (stale, gitignored build leftover).
- Grammar (recommended): `https://<owner-host>/schemas/<kind>/v<N>.json`; `<kind>` equals the CLI `--kind` value; `<N>` a positive integer, no minor part; singular `schemas` everywhere (the audit found a `schema` vs `schemas` split).
- What bumps `N` (breaking): remove or rename a property; change a type; add a `required` entry; tighten `minimum`/`maxLength`/`pattern`; remove an `enum` value; flip an input object from open to closed; change the meaning of an existing value. Additive, no bump: new optional property in an open object; new value in an open (`x-<tool>-enum`) enum; looser constraint; new `description`/`examples`. Rationale: a URL is a promise to consumers who pinned it; ocx's own ADR already says bump the `$id` "only on layout change" (audit line 140).
- Keep old versions served: the website build must keep `v1.json` when `v2.json` ships. SchemaStore's rule on renames is the same idea: keep the old name as a `$ref` to the new URL ([CONTRIBUTING](https://raw.githubusercontent.com/SchemaStore/schemastore/master/CONTRIBUTING.md)).
- Correct: `https://ocx.sh/schemas/project-lock/v4.json` with document `"lock_version": 4`. Incorrect: `https://grimoire.rs/schemas/grim-hook.schema.json` (no version, prefix differs from kind); `cdn.jsdelivr.net/npm/@ocx-sh/catalog/src/...` (moves with the package).
- Fleet anomaly to flag: ocx `ocx.lock` on disk has `lock_version = 3` while the schema is `v4` (audit, line 134). Whether this is an old file or a bug is not verified here; the probe in rule 3 catches it for new files.

### 1.3 Closure per document class

Evidence: closed objects overall 150/672 = 22%; ocx 10/493 = 2%; grim 103/130 = 79%; index 8/11; grim `hook` has 22 open of 23 (audit). My re-probe of `grim schema --kind hook` found 1 closed of 4 objects with `properties`; the count differs by how objects are counted, the direction (hook is the open outlier) holds.

Spec: `additionalProperties` default allows any extra property ([object reference](https://json-schema.org/understanding-json-schema/reference/object)). So "open" means omit the keyword; there is no need to write `true`.

SchemaStore's counter-position: "Don't blindly add `additionalProperties: false`" because "The schema may be extended by a tool that you have no knowledge of" ([CONTRIBUTING](https://raw.githubusercontent.com/SchemaStore/schemastore/master/CONTRIBUTING.md)). That applies to third-party-extensible files, not to a tool's own authored format with a strict reader.

| Document class | Schema closure | Reader | Reason |
|---|---|---|---|
| Authored input, one reader (`grimoire.toml`, `ocx.toml`, `publish.toml`) | closed (`additionalProperties:false` / `unevaluatedProperties:false`) | strict (`deny_unknown_fields`) | typos must fail; editor squiggle equals reader error |
| Emitted output report (`--format json`) | open at every object | consumers tolerant | adding a field is additive; closed schemas make every new field a breaking change for validating consumers |
| Shared file read by many versions (index root, managed config, wire) | closed for the writer/CI schema | reader tolerant, no `deny_unknown_fields` | a newer writer must not brick older readers (ocx `ocx_config/src/lib.rs:83`, `ocx_index/src/wire.rs:72`) |
| Lockfile / generated state | closed | strict | tool is the only writer; unknown field means corruption |
| Third-party-extensible file submitted to SchemaStore | open | tolerant | CONTRIBUTING rule above |

- Probe result: the schema and the reader must agree per class. `grim` TOML readers are strict (unknown key `bogus_key = 1` rejected, probed); `ocx.toml` strict (exit 78); `ocx config.toml` tolerant, reports `Unknown keys` (probed in 1.7).
- Correct (input, closed): `{"type":"object","properties":{"registries":{...}},"additionalProperties":false}` generated by schemars from `#[serde(deny_unknown_fields)]` ([schemars attributes](https://graham.cool/schemars/deriving/attributes/)).
- Incorrect: a hook manifest whose entries are an open `oneOf` while the reader denies unknown fields: the editor accepts a typo the CLI rejects.

### 1.4 Composition: unevaluatedProperties

- `additionalProperties` "only recognizes properties declared in the same subschema as itself"; `unevaluatedProperties` (introduced in 2019-09) "can recognize properties declared in subschemas" ([object reference](https://json-schema.org/understanding-json-schema/reference/object), [2019-09 notes](https://json-schema.org/draft/2019-09/release-notes)). Core §11.3 defines it over annotations from adjacent in-place applicators, evaluated after them ([core](https://json-schema.org/draft/2020-12/json-schema-core#section-11.3)).
- Incorrect (every instance with a `kind` fails because `kind` is "additional" inside branch A):
```json
{"allOf":[{"properties":{"name":{"type":"string"}},"additionalProperties":false},
          {"properties":{"kind":{"type":"string"}}}]}
```
- Correct:
```json
{"allOf":[{"properties":{"name":{"type":"string"}}},
          {"properties":{"kind":{"type":"string"}}}],
 "unevaluatedProperties":false}
```
- Applies to internally tagged unions (`oneOf` of arms with a `const` tag): close with `unevaluatedProperties:false` on each arm that composes a shared base via `$ref`, or on the union root; schemars closes each arm with `additionalProperties:false` when the struct has `deny_unknown_fields`, which is correct only when the arm repeats no base fields via `allOf`.
- Tool support: Ajv needs the 2020 class (`import Ajv2020 from "ajv/dist/2020"`); the default `Ajv` class targets draft-07 ([Ajv strict mode](https://ajv.js.org/strict-mode.html) covers options only; class choice is from the Ajv docs index, not re-fetched here, treat as to-verify).
- SchemaStore draft-07 path has no `unevaluatedProperties`: the derived artifact must flatten branches or leave the root open.

### 1.5 Format policy

- Spec: `format` "MUST be collected as an annotation"; validating it is opt-in and "MUST be disabled by default" in the 2020-12 validation vocabulary; implementations "MUST NOT fail to collect unknown formats as annotations" ([2020-12 validation §7](https://json-schema.org/draft/2020-12/json-schema-validation)). 2019-09 made the same change: "no longer an assertion by default" ([release notes](https://json-schema.org/draft/2019-09/release-notes)).
- Direction: the January 2025 stable-spec post says `format` will validate by default because "users generally expect it to validate" ([post](https://json-schema.org/blog/posts/stable-json-schema)). As of 2026-12-11 no stable release reflects it (see 1.1), so today the behaviour depends on the validator: `check-jsonschema` validates the listed formats and offers `--disable-formats` ([usage](https://check-jsonschema.readthedocs.io/en/latest/usage.html)); Ajv throws on unknown formats at compile time and validates known ones via ajv-formats ([Ajv strict](https://ajv.js.org/strict-mode.html)).
- Validators disagree: a 2026 GSoC project found 270 findings across 29 validators for 13 formats; `email` and `uri-reference` worst; end-anchor bugs let trailing newlines pass ([format test-suite post](https://json-schema.org/blog/posts/gsoc26-format-test-suite)). Stable, low-risk: `date-time`, `uri` (fleet uses these: `date-time` x2, `uri` x1). Do not use `email`, `uri-reference`, `idn-*`, `relative-json-pointer` as the only guard.
- Fleet measurement: ocx reports schema has `format` values `uint` 39, `uint64` 13, `uint32` 11, `int32` 3, `uint8` 2 (re-counted with jq; audit says 69 including `uint16`). grim schemas emit `uint8/16/32/64` too (`jq -r '..|.format? // empty' g_*.json`). schemars maps Rust integer types to these names (docs example: `i32` becomes `"format": "int32"`, [schemars](https://graham.cool/schemars/)). Not registered formats; 2020-12 requires them to be collected as annotations only; Ajv strict throws "unknown format" unless `formats: {uint32: true}` is passed.
- Policy: (a) only formats from the 2020-12 registered list; (b) integers get `type: integer` + `minimum`/`maximum` (`0`..`4294967295` for u32; for u64 above 2^53 also add `description` warning about JSON number precision, number lane owns the rest); (c) any `format` whose value matters for safety or routing gets an anchored `pattern` too (`^...$`); (d) never claim validation from `format` alone in docs.
- Correct: `{"type":"integer","minimum":0,"maximum":4294967295}`; `{"type":"string","pattern":"^sha256:[a-f0-9]{64}$"}`.
- Incorrect: `{"type":"integer","format":"uint32"}`; `{"type":"string","format":"email"}` as the only check.

### 1.6 Extension keywords

- Unknown keywords: core says "SHOULD be treated as annotations" ([core §4.3.1](https://json-schema.org/draft/2020-12/json-schema-core)). The stable-spec post reverses the direction: schemas "can't contain extra properties which may one day be proposed as legitimate keywords"; the convention for ignorable metadata is a name starting with `x-` ([post](https://json-schema.org/blog/posts/stable-json-schema)).
- Consumers: Ajv strict default "fails schema compilation when unknown keywords are used"; allow with `ajv.addKeyword("x-ocx-enum")` or `ajv.addVocabulary([...])` ([Ajv](https://ajv.js.org/strict-mode.html)). sourcemeta uses the same prefix style for its own annotation (`x-lint-exclude`, [lint docs](https://github.com/sourcemeta/jsonschema/blob/main/docs/lint.markdown)).
- Interoperability tiering from the spec site: metadata-only keywords (for example `units`) are most interoperable; keywords that apply subschemas or change other keywords are least ([reference/schema](https://json-schema.org/understanding-json-schema/reference/schema)). Fleet `x-ocx-enum` (76 in site dir), `x-ocx-unknown-variant` (18), `x-ocx-opaque` (1) are metadata-only: correct tier. `x-ocx-absent-when-none` exists as a `const` in `reports.rs:16` per audit.
- Rule: prefix `x-<owner>-<name>`, metadata only, never change validation outcomes; document each in one place; register in a shipped Ajv helper.
- Incorrect: bare custom keywords such as `"enumDescriptions"` (VS Code-style) or `"deprecationMessage"` in a published fleet schema. Use `x-` or standard `deprecated: true` (2019-09+).

### 1.7 The $schema key in config files (probe)

Probed 2026-12-11, grim 0.16.0 and ocx 0.6.8, scratch dirs, files created by `grim init` / `ocx init`:

| Config | Instance probe | Result |
|---|---|---|
| `grimoire.toml` | prepend `"$schema" = "https://grimoire.rs/schemas/grimoire-config.schema.json"` then `grim status` | rejected: `unknown field `$schema`, expected one of `options`, `registries`, ...` |
| `grimoire.toml` | append `bogus_key = 1` | rejected (strict) |
| `ocx.toml` | prepend `"$schema" = "https://ocx.sh/schemas/project/v1.json"` then `ocx lock` | rejected, exit 78, `unknown field `$schema`` |
| ocx `config.toml` | `"$schema" = "x"` then `ocx config test` | accepted, listed under `Unknown keys: $schema` |

- Both CLIs scaffold `#:schema <url>` as line 1 (`grim init`, `ocx init` output), which is the Taplo/Tombi directive, not a key. For TOML that is the correct editor binding.
- For JSON config files (fleet: `catalog.config.json`, `index-policy.json`) the schema is the source of the key: a closed schema must list `"$schema": {"type":"string"}` or the editor's own `$schema` line fails validation; the reader must ignore it.
- Rule: the instance that the schema's `examples` or the scaffolder writes must itself validate and load. Probe: scaffold, load, validate.

### 1.8 Publishing completeness (probe)

- Measured 2026-12-11: `curl -s -o /dev/null -w '%{http_code}'` on `https://grimoire.rs/schemas/grim-hook.schema.json` -> 404; `grimoire-config.schema.json` -> 200 `application/json`; `grim-settings.schema.json` -> 200; guessed `grim-config.schema.json` -> 404 (so a caller who derives the name from `--kind config` gets a 404). `grim schema --help` lists six kinds (config, publish, lock, mcp, hook, settings).
- `https://ocx.sh/schemas/...` could not be fetched from this host (curl code 000, TLS failure); ocx publication state is unverified in this run. Local build dir has `vendor-manifest/v2.json` with a v1 `$id`.
- Cause (audit): schemas are written into gitignored website output dirs at docs build; a CLI kind added without adding it to the task's output list never publishes (`schema.taskfile.yml:22-28` lists 6 outputs).
- Rule: the set of published files is derived from the CLI's kind list, not hand-listed; CI fails when `$id` does not resolve or differs from `<tool> schema --kind K`.

### 1.9 Schemas for LLM consumers

- Anthropic structured outputs (platform.claude.com, read 2026-12-11): supports `$ref`, `$defs`, `enum`, `const`, `anyOf`; `additionalProperties` "must be set to `false` for objects"; string formats limited to `date-time, time, date, duration, email, hostname, uri, ipv4, ipv6, uuid`; `minItems` only 0 or 1; no recursive schemas, no `oneOf` (use `anyOf`), no `not`; `minimum`/`maximum`/`minLength`/`maxLength` stripped from the schema sent to the model and, in SDK helpers, moved into the description ([doc](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)). The list was truncated in the fetch; treat as partial.
- OpenAI structured outputs page read only in part (examples set `additionalProperties:false` and list every property in `required`; supported-schemas section not retrieved) ([doc](https://developers.openai.com/api/docs/guides/structured-outputs)).
- Consequence: the published schema (open outputs, `oneOf` unions, `uint32` formats, recursion in `$defs`) is not directly usable as an LLM output schema. Honest rule: ship a documented transform (close all objects, `oneOf` -> `anyOf`, drop recursion, drop unsupported formats), do not hand-edit a copy.

### 1.10 Lint toolbox

| Tool | Command | What it enforces |
|---|---|---|
| sourcemeta `jsonschema` | `jsonschema lint path/schema.json`, `--list`, `--fix` (`-f`), `--only`/`--exclude <rule>`; per-subschema `"x-lint-exclude": "enum_with_type"` | `enum_to_const` (single-value `enum` should be `const`), `enum_with_type` (`type` beside `enum` is redundant) ([lint docs](https://github.com/sourcemeta/jsonschema/blob/main/docs/lint.markdown); exit codes not documented on that page, test with `echo $?`; the tool is not installed here, rules not run on fleet files) |
| check-jsonschema | `check-jsonschema --check-metaschema schema.json` | validates the schema against the metaschema named in its `$schema`; `--disable-formats`, `--regex-variant` for `pattern` ([usage](https://check-jsonschema.readthedocs.io/en/latest/usage.html)) |
| Ajv strict | `new Ajv2020({strict:true})` then `compile(schema)` | `strictSchema` rejects unknown keywords/formats; `strictTypes`, `strictTuples`, `strictRequired` (off by default) ([Ajv](https://ajv.js.org/strict-mode.html)) |
| Spectral | rule `typed-enum` ("Enum values should respect the `type` specifier", warn, recommended) | OpenAPI documents; apply to standalone schemas only via a custom ruleset ([Spectral rules](https://raw.githubusercontent.com/stoplightio/spectral/develop/docs/reference/openapi-rules.md)) |
| jq (fleet) | `jq -r '."$schema"'`, `jq -r '."$id"'` | dialect and identity probes; no extra tool |

None of the lint tools were runnable in this environment (not installed). The fleet-level numbers above come from jq and the audit.

## Normative guidance candidates

1. **Rule:** Every published schema sets `"$schema": "https://json-schema.org/draft/2020-12/schema"`. Rationale: one dialect for fleet tooling; spec recommends declaring it. Verify: `jq -r '."$schema"' *.json | sort -u` yields exactly one line. CHECK CLASS: deterministic (schema lint). Algorithm: collect schema files from the build output dir; read root `$schema`; fail on any other value or absence.
2. **Rule:** `$id` matches `^https://[^/]+/schemas/[a-z0-9-]+/v[1-9][0-9]*\.json$`. Rationale: kind and breaking version in the URL (13 of 30 comply today). Verify: regex over `jq -r '."$id"'`; absent `$id` fails. CHECK CLASS: deterministic (schema lint). Algorithm: for each published schema, extract `$id`, regex-match, fail with the file name.
3. **Rule:** `$id` equals the served path and the in-band version equals `v<N>`. Rationale: catches stale `vendor-manifest/v2.json` with v1 `$id`, and the `lock_version` 3 vs v4 mismatch. Verify: path-vs-`$id` diff. CHECK CLASS: deterministic (schema diff). Algorithm: for each `<dir>/<kind>/vN.json` compare `$id` suffix to the relative path; where the schema has a `const` on the version property, compare it to N; run the scaffold output through the schema's version const.
4. **Rule:** A change that makes a previously valid instance invalid, or removes/renames/retypes a property, adds `required`, removes an enum value or closes an input object ships under a new `v<N+1>.json`; `vN.json` stays published. Rationale: a URL is a pin. Verify: diff the new schema against the last released one with a compatibility check (instances from `examples` and golden files validate against the new schema; property set of old is a subset). CHECK CLASS: deterministic (schema diff). Algorithm: load old and new; assert every golden instance of the old version still validates under new when the `$id` is unchanged; assert set(old.properties) subset of set(new.properties) and old.required subset of new.required; otherwise require changed `$id`.
5. **Rule:** Authored-input and lockfile schemas are closed; emitted-output schemas are open at every object; shared multi-version files are closed in the schema and tolerant in the reader. Rationale: table in 1.3. Verify: class declared per schema (a `x-<owner>-class` annotation or a file-name table) and counts compared. CHECK CLASS: deterministic (schema lint). Algorithm: walk every schema node with `properties`; for class `input|lock` require `additionalProperties:false` or `unevaluatedProperties:false`; for class `output` require neither set to `false`; report node paths. Pair with a reader probe: append an unknown key to a scaffolded input file; strict classes must exit non-zero.
6. **Rule:** In a schema that uses `allOf`/`$ref` composition, closure is `unevaluatedProperties:false` on the composing node; `additionalProperties:false` is forbidden on any node that is an `allOf` branch. Rationale: 1.4. Verify: schema lint. CHECK CLASS: deterministic (schema lint). Algorithm: for every `allOf` array, inspect each branch (resolving a local `$ref`); fail if the branch has `additionalProperties:false`.
7. **Rule:** `format` values come from the 2020-12 registered list; `uint*`/`int*` formats are forbidden; integers carry `minimum`/`maximum`; identifier-like strings carry an anchored `pattern`. Rationale: unregistered formats are ignored (and fail Ajv strict); validators diverge on email and uri-reference. Verify: grep. CHECK CLASS: deterministic (schema lint). Algorithm: `jq -r '..|.format? // empty'` set-difference against {date-time, date, time, duration, email, idn-email, hostname, idn-hostname, ipv4, ipv6, uri, uri-reference, iri, iri-reference, uuid, uri-template, json-pointer, relative-json-pointer, regex}; fail on any other; fail on `email`, `uri-reference`, `idn-*`, `relative-json-pointer` without an adjacent `pattern`.
8. **Rule:** Every keyword that is neither in the 2020-12 vocabularies nor `x-<owner>-*` is an error; extension keywords never change validation outcome. Rationale: stable-spec direction and Ajv strict. Verify: `check-jsonschema --check-metaschema` plus an Ajv2020 `strict:true` compile with only the owner's `x-` keywords registered. CHECK CLASS: deterministic (schema lint). Algorithm: walk all keys of every schema object outside `properties`/`$defs`/`patternProperties` name maps; compare against the vocabulary key list; accept `^x-[a-z0-9]+-`; compile with Ajv2020 strict and fail on thrown "unknown keyword".
9. **Rule:** Run `jsonschema lint` (rules `enum_to_const`, `enum_with_type`) and fail on any warning without an `x-lint-exclude`. Rationale: catches redundant `type` beside `enum` and single-value enums that should be `const`. Verify: exit code of `jsonschema lint <file>`. CHECK CLASS: deterministic (schema lint). Algorithm: run on every published schema; non-zero exit fails; confirm the exit-code contract of the installed version first (docs do not state it).
10. **Rule:** TOML config files use the `#:schema <url>` directive and never a `"$schema"` key; JSON config files accept (and the schema declares) a root `"$schema"` string. Rationale: grim and ocx.toml readers reject the key (probed). Verify: instance probe. CHECK CLASS: deterministic (binary probe). Algorithm: scaffold with `<tool> init`; assert line 1 starts `#:schema ` for TOML; for JSON, inject `"$schema":"<id>"`, run the loader or `validate`, require exit 0.
11. **Rule:** Every `<tool> schema --kind K` output has an `$id` that returns HTTP 200 with a body byte-equal (after `jq -S .`) to the CLI output; the kinds come from the CLI's `--help` possible values, not a hand list. Rationale: grim `hook` is 404 today. Verify: binary probe. CHECK CLASS: deterministic (binary --help walk). Algorithm: parse `schema --help` for the kind list; for each kind run `schema --kind K --format json`, extract `$id`, `curl -sf -o body -w '%{http_code}'`, compare `jq -S` of both; fail on non-200 or diff. Skip when offline and report as unverified.
12. **Rule:** The `$id` file stem derives from the CLI kind: `/schemas/<kind>/v<N>.json`, one owner prefix at most, never a mix. Rationale: agents guess the URL from `--kind`; grim guessed `grim-config.schema.json` is 404. Verify: after rule 11's loop, assert `basename` contains the kind. CHECK CLASS: deterministic (binary --help walk). Algorithm: for each kind K, regex `/schemas/(.+/)?[a-z]*-?K(/v[0-9]+)?(\.schema)?\.json$`; fail otherwise.
13. **Rule:** Schemas are generated from the reader's types in the build and emitted to the publish dir on every build; hand-written schemas carry a drift test (instances and the loader agree). Rationale: generated schemas cannot drift from the parser; handwritten ones are where nav/legacy/drift drifted. Verify: grep build config for the generation step; run the loader on `examples`. CHECK CLASS: judgment. Heuristic: "reader-type origin". Question: if I rename a field in the reader type, does the published schema change without anyone editing JSON by hand?
14. **Rule:** Published schemas never ship open `oneOf` unions where the reader denies unknown fields (hook entries): schema and reader closure agree per class. Rationale: editor accepts what the CLI rejects. Verify: for each input class, mutate a scaffolded file by adding an unknown key at each object level; the schema validation result equals the loader result. CHECK CLASS: deterministic (JSON sample validation). Algorithm: for N scaffolded files, insert `x_unknown: 1` into every object path; run schema validator and loader; compare pass/fail pairs.
15. **Rule:** LLM-facing schemas are generated by a named transform from the published schema (close objects, `oneOf`->`anyOf`, strip unsupported formats and recursion) and checked against the provider's subset. Rationale: provider subsets reject or ignore parts of published schemas. Verify: transform output has `additionalProperties:false` on every object with `properties` and no `oneOf`/`not`/self-`$ref`. CHECK CLASS: deterministic (schema lint). Algorithm: walk the output schema; fail on any object without `additionalProperties:false`, any `oneOf`, any `$ref` that resolves to an ancestor. Update the provider list on each refresh.
16. **Rule:** Descriptions use `deprecated: true` plus a `DEPRECATED.` prefix, and enum documentation as `oneOf` of `const` with `description` when per-value docs matter. Rationale: SchemaStore convention; editors surface them. Verify: grep. CHECK CLASS: judgment. Heuristic: "reader value". Question: can an editor hover answer what each enum value does without opening docs?
17. **Rule:** Constraints appear in the schema, not in `description` prose ("valid values are ..."). Rationale: SchemaStore guidance; prose cannot be validated. Verify: grep descriptions for `valid values|must be one of|one of:` and check the node has `enum`/`const`/`pattern`. CHECK CLASS: deterministic (schema lint).

## AI-agent angle

- Designing: agents default to draft-07 (`http://json-schema.org/draft-07/schema#`) copied from training data. Check: rule 1 jq probe.
- Designing: agents write `$id` as a repo URL or a bare name, or leave it out, and never version it. Check: rule 2 regex.
- Designing: agents add `additionalProperties:false` inside `allOf` branches (breaks every instance) or on every output object (every added field breaks consumers). Check: rule 6 (allOf walk) and rule 5 class test.
- Designing: agents copy `format: uint32` / `int64` from generators or invent `"format":"semver"`. Check: rule 7 set difference.
- Designing: agents add unknown keywords such as `"enumDescriptions"` and `"markdownDescription"`. Check: rule 8 Ajv strict compile.
- Designing: agents put `"$schema"` as a key inside TOML to bind the schema. Check: rule 10 probe (both CLIs reject it).
- Designing: agents add a new CLI kind without publishing; or guess `https://host/schemas/<kind>.schema.json`. Check: rules 11 and 12 loops.
- Calling: agents validate with a validator whose `format` defaults differ and conclude an `email` is valid or invalid; agents trust `uint32` as a bound. Check: validate with `check-jsonschema` and an Ajv2020 strict compile on the same instance; disagreement is the signal.
- Calling: agents pass the published schema to a structured-output API and get a provider error (open objects, `oneOf`, recursion). Check: rule 15 on the derived schema before the call.
- Calling: agents `curl` a `$id` from memory. Check: read `$id` from the CLI output, never reconstruct it.

## Contested / evolving

- Dialect: draft-07 (SchemaStore, as of its CONTRIBUTING read 2026-12-11) versus 2020-12 (spec current, fleet). Trend: tools support 2020-12 widely; SchemaStore still lags. Keep primary 2020-12 and derive draft-07 on demand.
- Stable spec release: announced direction in the January 13, 2025 post (annual named releases, unknown keywords disallowed, `x-` convention, `format` validating by default, vocabularies demoted to a feature proposal). No release was visible in the 2026 blog index on 2026-12-11. Treat as pending, not shipped; unverified beyond the blog index.
- `format`: annotation-by-default in 2019-09/2020-12, validate-by-default in the announced stable spec; validators diverge today (GSoC 2026: 29 validators, 270 findings). Trend: toward assertion, with the registry tightening through the test suite.
- Closure: SchemaStore says do not close; the fleet closes inputs. Resolves on class: third-party-extensible versus tool-owned strict reader (1.3).
- Vocabularies/`$vocabulary`: the spec site says custom vocabularies need custom tooling in each implementation ([reference/schema](https://json-schema.org/understanding-json-schema/reference/schema)); the stable-spec post demotes the feature. Do not build the fleet extension on vocabularies; use `x-` keywords.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://json-schema.org/draft/2020-12/json-schema-core | Core spec (primary) | 2020-12, current dialect | `$id`, `$schema`, `$ref`, `$defs`, unevaluated, unknown keywords |
| https://json-schema.org/draft/2020-12/json-schema-validation | Validation vocabulary (primary) | 2020-12 | format annotation vs assertion, enum, const |
| https://json-schema.org/blog/posts/stable-json-schema | "Moving Toward a Stable Spec" (primary) | 2025-01-13 | `x-` convention, unknown keywords, `format` validates, vocabularies demoted |
| https://json-schema.org/blog | Blog index (primary) | read 2026-12-11 | shows no 2026 spec release |
| https://json-schema.org/blog/posts/gsoc26-format-test-suite | `format` vs RFCs study (primary) | 2026-08-24 | 270 findings, 29 validators |
| https://json-schema.org/understanding-json-schema/reference/object | Object reference (primary) | current | additionalProperties vs unevaluatedProperties, allOf trap |
| https://json-schema.org/understanding-json-schema/reference/schema | `$schema`, dialect, custom keyword tiers (primary) | current | dialect declaration, extension interoperability |
| https://json-schema.org/draft/2019-09/release-notes | 2019-09 release notes (primary) | 2019 | `$defs`, `unevaluatedProperties`, format change |
| https://raw.githubusercontent.com/SchemaStore/schemastore/master/CONTRIBUTING.md | SchemaStore rules | read 2026-12-11 | draft-07 recommendation, `fileMatch`, `$id`, open objects, enum docs |
| https://ajv.js.org/strict-mode.html | Ajv strict mode | Ajv 8.x era | unknown keyword/format behaviour, `addKeyword` |
| https://github.com/sourcemeta/jsonschema/blob/main/docs/lint.markdown | sourcemeta jsonschema lint docs | current | `enum_to_const`, `enum_with_type`, `--fix`, `x-lint-exclude` |
| https://check-jsonschema.readthedocs.io/en/latest/usage.html | check-jsonschema usage | current | `--check-metaschema`, `--disable-formats` |
| https://raw.githubusercontent.com/stoplightio/spectral/develop/docs/reference/openapi-rules.md | Spectral OpenAPI rules | current | `typed-enum` |
| https://graham.cool/schemars/deriving/attributes/ | schemars attributes | schemars 1.x | `deny_unknown_fields` -> `additionalProperties:false`, `extend`, `transform` |
| https://graham.cool/schemars/ | schemars intro | schemars 1.x | emits 2020-12 and `format: int32` |
| https://platform.claude.com/docs/en/build-with-claude/structured-outputs | Claude structured outputs | read 2026-12-11 (partial) | LLM schema subset |
| https://developers.openai.com/api/docs/guides/structured-outputs | OpenAI structured outputs | read 2026-12-11 (partial) | only partially retrieved; examples show closed objects |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-file-formats-and-schemas.md | Fleet audit (local) | 2026-12-11 | 30-schema counts |
