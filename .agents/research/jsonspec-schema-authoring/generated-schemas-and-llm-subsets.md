---
title: "JSON Schema authoring and generation: generated vs handwritten, null unions, descriptions, and LLM-consumable subsets"
topic: "JSON Schema authoring and generation (clijson program, domain B)"
agent: sonnet worker (workflow clijson, research lane jsonspec-schema-authoring)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers: schemas generated from code (schemars 1.x, pydantic v2, zod 4), the generate-vs-handwrite decision, regenerate-and-diff, generator pin, serialize-vs-deserialize contract, null unions in schemas for TOML, description and example minimums, and schemas an LLM consumes (OpenAI Structured Outputs, Anthropic structured outputs and strict tool use, MCP 2025-06-18 and 2025-11-25 tool schemas), with a measured walk of the grim MCP tool schemas.
  Not covered: MCP tool naming and approval (ux-agent-interfaces), UX-AGENT-15 to 22 content (envelope, schema_version, error shape), field naming and versioning policy (other jsonspec lanes), Gemini and other vendor subsets (not fetched).
  Measurements are from ocx HEAD fae8ca750 goldens, grim 0.16.0 binary (repo HEAD is 0.17.x, goldens used where they exist) and the clijson-audit file json-file-formats-and-schemas.md.
---

# JSON Schema authoring and generation (2026-12-11)

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   - 1. Generated vs handwritten: what the fleet shows
   - 2. schemars 1.x: dialect, Option, stability, pin
   - 3. Serialize vs deserialize contract (schemars, pydantic, zod)
   - 4. Null unions in schemas that describe TOML
   - 5. Regenerate-and-diff
   - 6. Descriptions: coverage, leakage, and who reads them
   - 7. Examples
   - 8. `format` and numeric formats
   - 9. LLM-consumed schemas: what the vendors accept
   - 10. Measured walk: grim MCP tool schemas against both vendor subsets
   - 11. MCP: dialect, outputSchema, validation errors
   - 12. Proposed profiles and the walker
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Generate a schema from the type the program parses or emits whenever a Rust, Python or TypeScript type exists; hand-write only when no type exists, and then ship an instance test. Fleet evidence: all 4 handwritten schemas with no test (nav, legacy, glossary, drift) are also the lowest on description coverage (19%, 0%, 100% of 9, 0%).
- Pin the generator by lockfile and by a byte-equal golden. schemars documents that generated structure may change between versions without being a breaking change, and 1.0.2, 1.1.0, 1.2.0, 1.2.1 and 1.2.3 each changed output.
- Declare the dialect explicitly (`SchemaSettings::draft2020_12()`), never rely on `schema_for!` defaults: the crate says the default "is liable to change".
- Generate output-document schemas with the serialize contract (`for_serialize()`), input-document schemas with the deserialize contract; never reuse one schema for both when `skip_serializing_if`, defaults or aliases exist (pydantic and zod expose the same split).
- A schema for TOML must contain no `null`. TOML has no null; schemars 1.x always emits `"null"` for `Option<T>` and removed the settings that controlled it (rc.2). Strip with a post-pass or transform. Measured: 176 null unions in ocx goldens, 98 in grim 0.16.0 schemas (105 with `mod`).
- Regenerate-and-diff is a CI gate: byte-equal golden, regeneration only in a commit whose subject names the schema change. ocx does this for 12 of 12 schemas; grim for 4 of 7.
- Rust doc comments become schema `description`. That gives ocx 91.6% coverage for free and also leaks implementation prose: 28 of 279 grim schema descriptions contain Rust syntax (`#[non_exhaustive]`, intra-doc links); one grim MCP enum shipped "Closed internal enum" text to the model.
- Minimum bar: every property and every enum arm has a non-empty `description`; every root has `title`, `description`, `$id`, `$schema`; every handwritten schema has at least one `examples` entry that validates. Fleet today: `examples` 7 in 30 files, 0 in all generated ocx and grim schemas.
- `format` is an annotation by default in 2020-12. ocx's 69 `uint8`/`uint32`/`uint64` formats are inert to validators and rejected or filtered by LLM vendors.
- LLM vendors accept different subsets. OpenAI: every property in `required`, `additionalProperties:false` everywhere, optional means `["T","null"]`, no `allOf`/`not`/`if`, 5000 properties, 10 nesting levels. Anthropic: no `oneOf`, no recursion, no numeric or string constraints, no external `$ref`, `minItems` 0 or 1 only, at most 24 optional parameters and 16 union-typed parameters per request.
- The two vendors' optional-field rules conflict (OpenAI wants null unions, Anthropic caps them at 16), so the only portable shape is: every property required, no null unions, no `oneOf`, no constraints beyond `enum`/`const`, `minItems` 0/1, `additionalProperties:false`. Name it `llm-portable`.
- Measured: grim's 4 read-only MCP tool schemas (5 with `--allow-writes`) pass 0 of 4 vendor-strict checks: 22 optional params (25 with writes) and 21 union-typed params (24 with writes) against Anthropic caps of 24 and 16, no `additionalProperties:false` on any root, a `oneOf` of `const` arms in `ArtifactKind`, `minimum` on 2 params, `format: uint` on 2.
- Keep two schema profiles per document family: `wire` (full 2020-12, open outputs, what validators and editors see) and `llm-portable` (derived from `wire` by a transform, never hand-edited). Constraints stripped from `llm-portable` must move into `description` and be re-enforced server-side.
- MCP 2025-11-25 makes 2020-12 the default dialect and says input validation errors are tool execution errors (`isError: true`) so the model can self-correct. A tool with no parameters uses `{"type":"object","additionalProperties":false}`.
- Anthropic documents that enum casing is not guaranteed under structured outputs: avoid enum values that differ only in capitalization, compare case-insensitively.
- Schema docs for an LLM should lead with prose in `description`: Anthropic calls descriptions "by far the most important factor in tool performance" and offers `input_examples` validated against the schema.
- A deterministic walker (about 60 lines of Python, sketched in section 12) checks every rule above; it ran against the live grim `tools/list` output in this research.

## Findings

### 1. Generated vs handwritten: what the fleet shows

Source of all counts in this section: [clijson-audit json-file-formats-and-schemas.md](file:///home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-file-formats-and-schemas.md) (local, ocx HEAD fae8ca750) plus my re-measurement below.

| Family | Count | Source of truth | Golden or instance test | Description coverage |
|---|---|---|---|---|
| ocx generated (schemars) | 12 | Rust types, `crates/ocx_schema/src/lib.rs` | byte-equal golden for all 12 (`tests/golden_schemas.rs`), baseline + ledger differ, 34 conformance instances | 91.6% |
| grim generated (schemars) | 7 | Rust types, `src/command/schema.rs` | byte-equal golden for 4 (settings, mod, hook, lock); assertion-only for config, publish, mcp | 85.5% excl. settings |
| index (handwritten) | 4 | JSON by hand | metaschema check + 14 valid and 38 invalid fixtures, each invalid one pinned to a reason | 56% |
| catalog, indexbot (handwritten) | 2 | JSON by hand | catalog: ajv-vs-loader agreement test with 4 listed disagreements; indexbot: `check-jsonschema` | 47% (catalog), 100% (indexbot) |
| website nav, legacy, glossary, conventions drift (handwritten) | 4 | JSON by hand | none found | nav 8/43, legacy 0/7, glossary 9/9, drift 0/13 |

Reading: the generated schemas cannot drift from the parser because the parser's types are the source; the handwritten schemas drift unless a fixture test pins them. Where a handwritten schema has an instance test (index), description coverage is still only 56%, because nothing derives descriptions from comments.

Correct and incorrect:

```text
INCORRECT  a handwritten schema for a format a Rust/Python/TS type already parses
           (two sources of truth, no test)       -> nav.schema.json, drift schema.json
CORRECT    schema generated from the reading type, golden-pinned
           -> ocx_schema::schema_for("config") + tests/golden/config.json
CORRECT    handwritten only where no type exists (editor schema for a hand-rolled loader),
           with valid and invalid fixtures that must fail for the recorded reason
           -> index/taskfile.yml schema:validate
```

Generation has a cost: grim's `schema_for!` output needed hand patching (`with_requires` and `decorate` in `src/command/schema.rs:162-195` post-process the serde_json value), and ocx patches `const` versions in (`pin_const`, `lib.rs`). Generation is still preferable, but the post-pass must be inside the generator function so the golden covers it.

### 2. schemars 1.x: dialect, Option, stability, pin

- Default dialect: the docs for `schema_for!` say the default settings conform to 2020-12 and that this "is liable to change in a future version of Schemars if support for other JSON Schema versions is added"; the docs also state generated structure may change between versions without a breaking-change bump ([docs.rs schemars 1.0.4](https://docs.rs/schemars/1.0.4/schemars/)). The 1.0.0-alpha.1 changelog entry moved the default from draft 7 to 2020-12 ([schemars CHANGELOG](https://raw.githubusercontent.com/GREsau/schemars/master/CHANGELOG.md)).
- `Option<T>` always becomes a null union. The 1.0.0-alpha.18 entry says generated schemas "always include the `"null"` type"; `SchemaSettings::option_nullable` and `option_add_null_type` were removed in 1.0.0-rc.2 ([CHANGELOG](https://raw.githubusercontent.com/GREsau/schemars/master/CHANGELOG.md)). Observed shape in grim 0.16.0: `"type": ["string", "null"]` for scalars and `anyOf: [{$ref}, {type: null}]` for refs.
- Output structure changed inside 1.x: 1.0.2 (property reordering fix), 1.1.0 (flattened enums, unit variants), 1.2.0 (map schemas with enum keys), 1.2.1 (`transform` attributes now applied last), 1.2.3 (internally-tagged enum tag placed first in `properties`) ([CHANGELOG](https://raw.githubusercontent.com/GREsau/schemars/master/CHANGELOG.md)). Each of these would red a byte-equal golden.
- The migration guide itself says "Schemars 1.0 is still under development, and further changes may be introduced" (stale wording on [graham.cool/schemars/migrating](https://graham.cool/schemars/migrating/), read 2026-12-11); treat it as era-specific and re-read before the next major.
- `SchemaSettings` fields in 1.2.3: `meta_schema` (default 2020-12), `definitions_path` (`/$defs`), `transforms` (empty), `inline_subschemas` (false), `contract` (default `Contract::Deserialize`), `untagged_enum_variant_titles` (false); constructors `draft07()`, `draft2020_12()`, `openapi3()`; methods `for_deserialize()`, `for_serialize()` ([docs.rs SchemaSettings 1.2.3](https://docs.rs/schemars/1.2.3/schemars/generate/struct.SchemaSettings.html)).
- Doc comments become `description`; a leading `# Heading` line becomes `title`; `#[schemars(description = ..)]` overrides the doc comment; `#[schemars(example = ..)]`, `extend(..)` and `transform(..)` exist ([schemars attributes](https://graham.cool/schemars/deriving/attributes/)).

Fleet pin state (measured):

| Repo | `Cargo.toml` | `Cargo.lock` resolved | Golden covers it |
|---|---|---|---|
| ocx | `schemars = "1.2.3"` (caret) | 1.2.3 (and a second, transitive 0.9.0 entry) | yes, 12 of 12 |
| grim | `schemars = "1"` (caret, widest) | 1.2.3 | 4 of 7 |

Correct and incorrect:

```toml
# INCORRECT: any 1.x resolves on `cargo update`; a changed 1.x output surprises the schema consumers
schemars = "1"
# CORRECT: minor-pinned; a bump is a deliberate commit that regenerates goldens
schemars = "~1.2.3"
```

```rust
// INCORRECT: dialect and contract left to defaults; schema_for! says the default "is liable to change"
let schema = schemars::schema_for!(Report);
// CORRECT: dialect and contract named at the call site
let mut s = SchemaSettings::draft2020_12().for_serialize();
let schema = s.into_generator().into_root_schema_for::<Report>();
```

(ocx's `generate_schema` already names `draft2020_12()` and sets `meta_schema` explicitly; grim uses `schema_for!` and overwrites `$schema` afterwards in `decorate`.)

### 3. Serialize vs deserialize contract (schemars, pydantic, zod)

All three generators distinguish "what the program accepts" from "what it emits".

- schemars: `SchemaSettings::contract` defaults to `Contract::Deserialize`; `for_serialize()` switches ([docs.rs](https://docs.rs/schemars/1.2.3/schemars/generate/struct.SchemaSettings.html)). ocx wires this by hand: `Shape::Deserialized` for config documents and `Shape::Serialized` plus `reports::normalize` for documents ocx writes, which "strips `null` from every property serde can omit" (`ocx_schema/src/reports.rs:140`). Not tested in this research: whether `for_serialize()` alone makes `skip_serializing_if` fields non-null; verify with a golden diff before replacing `normalize`.
- pydantic v2: `model_json_schema(mode='validation'|'serialization')`; default is validation. Example from the docs: `Decimal` is `anyOf: [number, string]` in validation mode and `string` in serialization mode. Aliases are used as keys by default (`by_alias=True`); dialect is 2020-12 ([pydantic JSON Schema](https://pydantic.dev/docs/validation/latest/concepts/json_schema/)).
- zod 4: `z.toJSONSchema(schema, { io: "output" | "input" })`; default is output type. `z.object()` sets `additionalProperties:false` in output mode and omits it in input mode; default `target` is draft-2020-12; `unrepresentable` throws by default for `bigint`, `date`, `transform`; `cycles` default `"ref"`, `reused` default `"inline"` ([zod JSON Schema](https://zod.dev/json-schema)).

Consequence for fleet rules: an output document's schema must be generated in the serialize/output mode and must not be closed (`additionalProperties` open) because readers must tolerate newer writers; an input document that a human edits is generated in deserialize/input mode and closed so a typo is an error. This matches the fleet's own split (ocx IC-18, grim all-closed TOML) per the audit. Note zod's default closes output objects: for an output document that evolves additively, override with `z.looseObject` or strip the keyword.

### 4. Null unions in schemas that describe TOML

Measured by walking `type` arrays containing `"null"` and `anyOf` arms of `{type:null}`:

| Repo | Source | Type-array null | anyOf null | Total |
|---|---|---|---|---|
| ocx | 12 goldens in `crates/ocx_schema/tests/golden/` | 116 | 60 | 176 (164 excluding `cli-schema`, matching the audit's 164) |
| grim 0.16.0 | `grim schema --kind config\|publish\|lock\|mcp\|hook\|settings` | 71 | 27 | 98 (105 with `mod`, matching the audit's 105) |

Largest: ocx `config` 46+21, `config-v2` 47+22, `project` 7+9; grim `publish` 27+9, `config` 20+7, `mcp` 20+1.

Why it is wrong: `ocx.toml`, `config.toml`, `grimoire.toml`, `publish.toml`, `hook.toml`, `mod.toml` are TOML; TOML has no null, so no valid instance can contain the null the schema permits. The cost is editors offering `null` completions, taplo/Even Better TOML hover text reading "string or null", and LLMs that read the schema writing `x = null` or `x = ""`. For TOML the correct statement of "optional" is "absent from `required`".

Correct and incorrect:

```jsonc
// INCORRECT (schemars default, deserialize contract, Option<String> in a TOML-backed struct)
"default_registry": { "type": ["string", "null"], "description": "..." }
// CORRECT for a TOML-backed document: optional by omission
"default_registry": { "type": "string", "description": "..." }   // not listed in "required"
```

Options, in order of preference:

1. Post-pass in the generator function: walk the finished value, delete `"null"` from `type` arrays (collapse a one-element array to a string) and drop `{type:null}` arms from `anyOf` (collapse a one-arm `anyOf` to the arm, keeping siblings such as `description`). grim already post-processes a `serde_json::Value` in `decorate`; ocx does the same for output documents in `reports::normalize`. A schemars `Transform` attached via `SchemaSettings::transforms` is equivalent and keeps the logic out of string handling.
2. Keep null only where the format can carry it (JSON documents that write explicit `null`). The fleet's index root writes `deprecated_message: null` in 152 of 152 roots and requires it; there the null is real and the schema is right to state it.
3. Do not try `option_nullable`; it no longer exists (removed 1.0.0-rc.2).

A TOML document that a schema describes through `taplo` or Even Better TOML is checked after conversion to JSON; the converted value never contains null, so the stripped schema accepts exactly the same instances.

### 5. Regenerate-and-diff

The proven fleet mechanism (ocx `crates/ocx_schema/tests/golden_schemas.rs`): each kind is generated in-process and compared byte for byte to a committed golden; the file header states "Regenerate a golden only in a commit whose subject names the schema change"; `$defs` order is part of the contract because schemars registers definitions in encounter order. On top of that sit a baseline directory plus ledger (`contract/ledger.toml`, 78 `[[break]]` entries) and a conformance corpus of 34 instances.

Gaps found in grim (measured): goldens exist for 4 of 7 kinds; `config`, `publish`, `mcp` only have assertion tests on a few keys; `grim schema --kind hook` has no published URL because the docs taskfile lists 6 outputs for 7 kinds; the installed 0.16.0 binary and the repo (0.17.x) diverge by one kind (`mod`), which shows what a missing diff gate allows.

Algorithm for the gate (works for any generator, any language):

```text
1. For each registered kind K: regenerate to bytes G(K) with the pinned generator and settings.
2. Compare G(K) to committed golden file golden/K.json byte for byte (append the trailing newline the CLI prints).
3. Fail on any difference; print first differing offset plus 40 bytes of context.
4. Fail if a kind exposed by the CLI (`<tool> schema --help` value list) has no golden, or a golden has no kind.
5. Commit-subject rule: a changed golden requires a commit whose subject contains "schema".
```

Step 4 is the check that would have caught grim's three missing goldens and the unpublished `hook` kind.

### 6. Descriptions: coverage, leakage, and who reads them

Measured on the fleet (audit table, re-verified for ocx and grim by walking the goldens and live output):

| Schema set | Properties with `description` |
|---|---|
| all 30 | 2056 of 2772 = 74.2% |
| ocx (12) | 1764 of 1926 = 91.6% (enforced by lints L08, C01 per audit) |
| grim excl. settings | 183 of 214 = 85.5% |
| grim `settings` (vendored client-key map) | 12 of 426 = 2.8% |
| index root | 20 of 31 |
| catalog | 26 of 55 |
| nav / legacy / drift | 8 of 43 / 0 of 7 / 0 of 13 |

Leakage measured (regex `\[\`|crate::|#\[|non_exhaustive|\bRust\b|\bserde\b|\bstruct\b|` + "`Option`" on all `description` strings): ocx 1 of 3322 hits; grim 28 of 279 hits; the grim MCP `inputSchema`s 3 of 38 hits. Example served to a model from the live `tools/list` of `grim mcp`: the `ArtifactKind` enum description reads "Closed internal enum: the binary is the only consumer, so matches stay total — no `#[non_exhaustive]`." The `skill` arm adds "the lock layer's `LockedArtifact::kind` is `#[serde(skip)]` and re-stamped...". This is implementation commentary shipped as API documentation. Largest single description is 724 characters; total 6738 characters across the 4 tools' schemas, paid on every request that loads the tools.

Why descriptions matter for an LLM consumer: Anthropic says detailed descriptions are "by far the most important factor in tool performance" and asks for what a parameter means and how it affects behaviour ([Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)). For humans, 2020-12 says `description` explains the purpose of the instance ([JSON Schema validation 2020-12](https://json-schema.org/draft/2020-12/json-schema-validation)).

Correct and incorrect (Rust, schemars):

```rust
/// INCORRECT: implementation note becomes the model-visible description.
/// Closed internal enum: the binary is the only consumer, so matches stay
/// total, no `#[non_exhaustive]`.
pub enum ArtifactKind { .. }

/// CORRECT: the first doc paragraph is the contract text; internals go to a plain `//` comment.
/// The kind of artifact: `skill`, `rule`, `agent`, `bundle`, `mcp` or `hook`.
// Closed internal enum: no #[non_exhaustive], matches stay total.
pub enum ArtifactKind { .. }
```

Mechanism: schemars takes the whole doc comment; to keep internals out, use `//` comments or `#[schemars(description = "..")]` which "is used instead of values from any doc comments" ([attributes](https://graham.cool/schemars/deriving/attributes/)).

### 7. Examples

- Fleet: 7 `examples` across 30 files, all in one (index-policy); 0 in ocx's 3322 described nodes and 0 in grim's 279 (re-measured on goldens and live output).
- Spec: `examples` provides "sample JSON values associated with a particular schema" and should validate against it; `default` may stand in as an example when `examples` is absent ([2020-12 section 9.5](https://json-schema.org/draft/2020-12/json-schema-validation)).
- Anthropic: put a few `input_examples` on complex tools; "Each example must be valid according to the tool's `input_schema`"; the API usually 400s an invalid example but skips the check for schemas with `pattern`; cost is about 100 tokens for a flat example and about 200 for a nested one ([Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)).
- schemars: `#[schemars(example = &"x")]` (repeatable) or `extend("examples" = [..])` ([attributes](https://graham.cool/schemars/deriving/attributes/)). pydantic: `Field(examples=[..])` or `json_schema_extra` ([pydantic](https://pydantic.dev/docs/validation/latest/concepts/json_schema/)). zod: `.meta({ examples: [..] })` via the metadata registry, which overrides generated keywords ([zod](https://zod.dev/json-schema)).

Rule of thumb for minimums (the thresholds are proposals, see Normative guidance): one root-level example per document schema, an example on every property whose value is an identifier, pattern, duration, timestamp or unit-bearing number, because those are where a model guesses a format. Every example must validate; this is mechanically checkable.

### 8. `format` and numeric formats

- In 2020-12 `format` "MUST be collected as an annotation" and assertion is opt-in and "MUST be disabled by default"; unknown formats must not fail validation unless the Format-Assertion vocabulary is used ([2020-12 section 7.2](https://json-schema.org/draft/2020-12/json-schema-validation)).
- Measured: ocx reports use `uint8`, `uint16`, `uint32`, `uint64`, `uint`, `int32` 69 times (audit); `grim_search` `limit` and `offset` carry `format: uint` in the live `tools/list`. None is a registered format; validators ignore them.
- OpenAI allows `date-time`, `time`, `date`, `duration`, `email`, `hostname`, `ipv4`, `ipv6`, `uuid` ([OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)); Anthropic allows the same list plus `uri` ([Anthropic structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)). The Anthropic SDK transform "filters string formats to the supported list only", so a non-listed format is silently dropped there.

For an integer range, encode it as `minimum`/`maximum` for the wire profile (validators enforce it), not as a private `format`.

### 9. LLM-consumed schemas: what the vendors accept

Both vendors compile the schema into a grammar for constrained sampling, so unsupported keywords are rejected or stripped rather than ignored.

| Rule | OpenAI Structured Outputs | Anthropic structured outputs and strict tools |
|---|---|---|
| Root | object, not `anyOf` | `output_config.format`, `strict: true` |
| `required` | all properties must be required; optional = `type: ["T","null"]` kept in `required` | optional allowed, but capped (below) |
| `additionalProperties` | must be `false` in every object | must be `false`; maps unsupported, use array of `{key,value}` |
| `oneOf` | not listed as supported (types: string, number, boolean, integer, object, array, enum, anyOf) | not supported, "use `anyOf` instead" |
| `anyOf` | supported; each arm must itself be in the subset | supported but not in the same object as `type` or `properties` |
| `allOf`, `not`, `if/then/else`, `dependentRequired/Schemas` | not supported | `not` unsupported; `allOf` limited (no conflicting types, no `$ref`/`anyOf`/`allOf` siblings) |
| Recursion | supported (`$ref: "#"` or self-referencing definition) | not supported |
| External `$ref` | not mentioned | not supported; `$ref`, `$defs`, `definitions` supported |
| Number constraints | `minimum`, `maximum`, `exclusive*`, `multipleOf` supported (not on fine-tuned) | not supported (400) |
| String constraints | `minLength`, `maxLength`, `pattern`, `format` supported (not on fine-tuned) | `minLength`/`maxLength` unsupported; `pattern` limited (no lookaround, backrefs, `\b`) |
| Array constraints | `minItems`, `maxItems` | `minItems` 0 or 1 only |
| Size limits | 5000 properties, 10 nesting levels, 120,000 chars of names/enums, 1000 enum values | 20 strict tools/request; 24 optional parameters; 16 union-typed parameters (`anyOf` or type arrays like `["string","null"]`) across all strict schemas; 180 s compile timeout |
| Key order | not documented in sources read | properties keep schema order, but required first then optional |
| Enum casing | not documented in sources read | not guaranteed; do not rely on capitalization |

Sources: [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) ("Supported schemas" section), [Anthropic structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) ("JSON Schema limitations", "Property ordering", "Schema complexity limits", "Invalid outputs").

Notes that matter for a rule author:
- The two vendors disagree on optionality: OpenAI makes a null union the *only* way to express optional; Anthropic counts each null union as a "union" toward a 16-parameter cap and calls unions "especially expensive because they create exponential compilation cost", and counts each optional parameter toward 24. A schema with 10 optional-via-null parameters costs 10 on both Anthropic counters.
- Anthropic SDK helpers transform schemas: they remove unsupported constraints, add them to `description` (example: `{minimum: 100}`), add `additionalProperties:false`, filter formats, and validate responses against the original schema ([Anthropic structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)). That is the same "strip into prose, re-validate server-side" design proposed here for `llm-portable`.
- Anthropic's own advice for reducing complexity: "Make parameters required where possible", flatten nesting, mark only critical tools strict.
- Era: the Anthropic page read on 2026-12-11 shows `anthropic-version: 2026-10-21` and says the old `output_format` beta header is no longer required; before that the feature was beta (`structured-outputs-2025-11-13`). OpenAI's docs moved to `developers.openai.com/api/docs` (the old `platform.openai.com` URL 301s). Re-fetch both before relying on the numbers; the limits are the kind that change.

### 10. Measured walk: grim MCP tool schemas against both vendor subsets

Method: `grim mcp` (0.16.0 binary, stdio) driven with `initialize`, `notifications/initialized`, `tools/list`, once read-only and once with `--allow-writes`; a Python walker (section 12) resolves `$ref` and flags each construct. Repo HEAD is 0.17.x; the tool schemas are built by rmcp 3.12 from schemars 1.2.3 types and could differ at HEAD (not re-measured).

Tool inventory (all tools have `inputSchema`; none has `outputSchema`; none sets `strict`, `annotations` absent):

| Tool | props | required | optional | union-typed |
|---|---|---|---|---|
| grim_describe | 4 | 1 (`ref`) | 3 | 3 |
| grim_fetch | 8 | 1 (`ref`) | 7 | 7 |
| grim_search | 8 | 0 | 8 | 8 |
| grim_status | 4 | 0 | 4 | 3 |
| read-only total | 24 | | 22 | 21 |
| grim_render (only with `--allow-writes`) | 6 | 3 | 3 | 3 |
| total with writes | 30 | | 25 | 24 |

Failures:

| Check | OpenAI subset | Anthropic subset | Where |
|---|---|---|---|
| Every object has `additionalProperties:false` | FAIL, 4/4 roots (key absent) | FAIL, 4/4 | all `inputSchema` roots |
| All properties in `required` | FAIL, 22 optional properties | n/a (allowed) | describe, fetch, search, status |
| Optional-parameter cap 24 | n/a | read-only 22 (pass, 2 spare); with writes 25 (FAIL) | combined across tools |
| Union-typed-parameter cap 16 | n/a | read-only 21 (FAIL); with writes 24 (FAIL) | every optional is `["T","null"]`, `kind` is `["array","null"]` |
| `oneOf` | not listed as supported | FAIL | `$defs/ArtifactKind` (`oneOf` of 6 `const` arms with long descriptions) in `grim_search.kind` |
| Numeric constraints | supported | FAIL | `grim_search.limit` `minimum: 1`, `offset` `minimum: 0` |
| Registered format | FAIL (`uint`) | FAIL (`uint` filtered or rejected) | `limit`, `offset` |
| Description present on every property | pass, 24/24 and 30/30 | pass | all tools |
| Rust internals in descriptions | n/a | n/a | 3 of 38 descriptions, e.g. `ArtifactKind` |

Consequence: today a harness that passes grim's tools to either vendor with `strict: true` gets a 400 or a silently altered schema. The fix is not to rewrite the Rust types for a vendor; it is to derive an `llm-portable` view (all required, no nulls, `anyOf`/`enum` instead of `oneOf`, constraints folded into description) and keep the `wire` view for MCP clients that validate.

A `kind` property that is optional-array-of-enum shows the structural problem: `["array","null"]` plus `oneOf` of const arms. The portable equivalent is `{"type":"array","items":{"type":"string","enum":["skill","rule","agent","bundle","mcp","hook"]}}`, required, with the empty array meaning "all kinds" stated in the `description`.

### 11. MCP: dialect, outputSchema, validation errors

- 2025-06-18 `tools`: a tool has `inputSchema` (JSON Schema) and optional `outputSchema`. "If an output schema is provided: Servers MUST provide structured results that conform to this schema. Clients SHOULD validate structured results against this schema." A tool returning `structuredContent` "SHOULD also return the serialized JSON in a TextContent block" for compatibility ([MCP tools 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)).
- 2025-11-25 changelog: "Establish JSON Schema 2020-12 as the default dialect for MCP schema definitions (SEP-1613)" and "Clarify that input validation errors should be returned as Tool Execution Errors rather than Protocol Errors to enable model self-correction (SEP-1303)" ([MCP changelog 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/changelog)).
- 2025-11-25 `tools`: `inputSchema` "Defaults to 2020-12 if no `$schema` field is present" and "MUST be a valid JSON Schema object (not `null`)"; for no parameters the recommended form is `{ "type": "object", "additionalProperties": false }`. Execution errors "contain actionable feedback that language models can use to self-correct" ([MCP tools 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)).
- `structuredContent` "is unrelated to LLM 'structured outputs'": MCP does not guarantee a client will constrain the model with `inputSchema`; the server must still validate and return a specific error ([MCP tools 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)).
- Measured: grim's four tools emit `$schema` 2020-12 on every `inputSchema` and no `outputSchema`; the same documents are available to `ux-agent-interfaces` rules already, so a rule here is only that an `outputSchema` must be generated from the type that produces `structuredContent`.

Era note: the 2025-06-18 text and the 2025-11-25 text both exist in clients; treat 2020-12 as the default only for clients that declare 2025-11-25, and put `$schema` explicitly on every tool schema (grim already does).

### 12. Proposed profiles and the walker

Two named profiles per family. Both are subsets of 2020-12.

`wire` (default; what validators, editors and MCP clients get):
- `$schema`, `$id`, `title`, `description` on the root; every property described.
- Output documents open (no `additionalProperties:false`); input documents closed.
- Nulls only where the format carries null.
- Constraints (`minimum`, `pattern`, `minLength`) allowed; `format` limited to registered formats.

`llm-portable` (what an LLM harness is handed, in strict mode):
1. Root `type: object`; `$schema` 2020-12.
2. Every object: `additionalProperties: false`.
3. Every property listed in `required`; no `["T","null"]` and no `anyOf` with `{type:null}`.
4. No `oneOf`, `allOf`, `not`, `if`/`then`/`else`, `dependent*`, `patternProperties`, `$dynamicRef`, external `$ref`, recursion.
5. `anyOf` only as the whole schema of a node (no sibling `type` or `properties`; annotations fine).
6. No `minimum`, `maximum`, `exclusive*`, `multipleOf`, `minLength`, `maxLength`, `maxItems`, `minProperties`; `minItems` only 0 or 1; `pattern` only with simple regex (no lookaround, no backreference, no `\b`).
7. `format` only from: `date-time`, `time`, `date`, `duration`, `email`, `hostname`, `uri`, `ipv4`, `ipv6`, `uuid` (`uri` is Anthropic-only, OpenAI's list omits it, so `uri` is allowed in the `llm-anthropic` extension only).
8. Max nesting depth 10; max 5000 properties; max 1000 enum values.
9. Maps are arrays of `{key, value}` objects.
10. Enum values never differ only by capitalization.
11. Every dropped constraint is restated in the property's `description` and enforced server-side.

Walker sketch (this is the code shape that produced section 10; about 60 lines):

```python
# usage: schema-walk.py PROFILE schema.json  -> exit 1 on any finding
def walk(node, path, root, out, stack=()):
    if "$ref" in node:                      # resolve local refs, flag external and cycles
        r = node["$ref"]
        if not r.startswith("#"): out.append((path, "external $ref"))
        elif r in stack:           out.append((path, "recursive $ref"))
        else: walk(resolve(root, r), path, root, out, stack + (r,))
    for k in ("oneOf","not","if","allOf","patternProperties","dependentRequired","dependentSchemas"):
        if k in node: out.append((path, "keyword " + k))
    for k in ("minimum","maximum","exclusiveMinimum","exclusiveMaximum","multipleOf",
              "minLength","maxLength","maxItems","pattern"):
        if k in node: out.append((path, "constraint " + k))
    if node.get("minItems", 0) not in (0, 1): out.append((path, "minItems"))
    if "format" in node and node["format"] not in ALLOWED_FORMATS: out.append((path, "format"))
    if "anyOf" in node and ("type" in node or "properties" in node): out.append((path, "anyOf beside type"))
    if isinstance(node.get("type"), list) and "null" in node["type"]: out.append((path, "null union"))
    if node.get("type") == "object" or "properties" in node:
        if node.get("additionalProperties") is not False: out.append((path, "object not closed"))
        for p in node.get("properties", {}):
            if p not in node.get("required", []): out.append((path + "." + p, "optional property"))
    # recurse into properties, items, anyOf arms, $defs reached via $ref; track depth > 10
```

Request-level counters (Anthropic): sum optional properties and union-typed properties across all strict schemas in the tool list; fail at more than 24 and 16 respectively. That counter, run over `tools/list`, is what produced "22/21" and "25/24" above.

## Normative guidance candidates

Numbering is stable for referencing; severity order is not implied.

**G1. Generate every schema for a format that a program's own type reads or writes.**
- Rule: if a Rust struct, Pydantic model or zod schema parses or emits the document, its published JSON Schema MUST be generated from that type (schemars 1.x, `model_json_schema`, `z.toJSONSchema`), not hand-written.
- Rationale: one source of truth; the fleet's drift lives only in handwritten schemas (nav, legacy, glossary, drift: 0 tests).
- Verify: for each file `*.schema.json` in the repo, check a generator entry point names it.
- CHECK CLASS: deterministic. Probe: static source parse + file inventory. Algorithm: list `**/*.schema.json` and `schemars`/`model_json_schema`/`toJSONSchema` call sites; for each schema file not produced by a call site, require an entry in a `HANDWRITTEN_SCHEMAS` list in the repo (path plus reason) and a fixture directory with `valid/` and `invalid/` instances; report schema files in neither set.

**G2. Handwritten schemas need valid and invalid fixtures, and invalid fixtures must fail for the recorded reason.**
- Rationale: index's `schema:validate` closes the "failed for the wrong reason" hole; 4 website/convention schemas have no test.
- Verify: run the project's validator over `valid/*.json` (all pass) and `invalid/*.json` (all fail), compare each failure's keyword and instance path to `expected-reasons.txt`.
- CHECK CLASS: deterministic. Probe: JSON sample validation (`check-jsonschema --schemafile S f` or `ajv validate`). Algorithm: for each fixture run the validator, collect `(keyword, instancePath)`, assert equality with the recorded line, and fail on stale entries in both directions.

**G3. Name the dialect and the contract at the generator call site.**
- Rule: use `SchemaSettings::draft2020_12()` plus `.for_serialize()` or `.for_deserialize()` (schemars), `mode='serialization'|'validation'` (pydantic), `io:'output'|'input'` and `target:'draft-2020-12'` (zod); never `schema_for!` or a bare `model_json_schema()` for a published schema.
- Rationale: the schemars default "is liable to change", pydantic defaults to validation mode, zod defaults to output.
- Verify: grep.
- CHECK CLASS: deterministic. Probe: grep. Algorithm: in source, flag `schema_for!(`, `schemars::schema_for`, `model_json_schema()` without a `mode=` argument, `toJSONSchema(` without `target`/`io` in a file that publishes schemas; allow list for tests.

**G4. Pin the generator to a minor and gate it with a byte-equal golden per schema kind.**
- Rule: `schemars = "~1.2.3"` style (or exact), `pydantic~=2.x`, `zod@~4.x`; lockfile committed; one golden file per kind; test compares generated bytes to the golden; a bump of the generator is its own commit that regenerates goldens.
- Rationale: schemars changed output structure in 1.0.2, 1.1.0, 1.2.0, 1.2.1, 1.2.3.
- Verify: the manifest dependency string and the presence of the golden test.
- CHECK CLASS: deterministic. Probe: manifest parse + file inventory. Algorithm: parse `Cargo.toml`/`pyproject.toml`/`package.json`; fail on a bare caret major (`"1"`, `"^1"`, `">=2"`) for the generator; for each kind from `<tool> schema --help` possible values, require `golden/<kind>.json` and a test that references it; fail the commit where a golden changed and the subject lacks the word `schema`.

**G5. Close the registry: every schema kind the CLI can print has a golden and a published URL.**
- Rationale: grim has 7 kinds, 4 goldens, 6 published outputs; hook has a command but no URL.
- Verify: set equality between CLI kinds, golden files, and published outputs.
- CHECK CLASS: deterministic. Probe: binary `--help` walk + file inventory. Algorithm: parse the `--kind` possible-values block from `<tool> schema --help`; diff the set against `ls golden/` and against the docs-build output list; any non-empty difference fails.

**G6. A schema for a TOML (or YAML) document contains no `null`.**
- Rationale: TOML has no null; 176 (ocx) and 98-105 (grim) null unions mislead editors and LLMs.
- Verify: walk the generated schema.
- CHECK CLASS: deterministic. Probe: schema lint. Algorithm: for each schema whose source format is TOML or YAML (declared in the kind registry), recursively count nodes where `type` is a list containing `"null"` or `anyOf`/`oneOf` has an arm `{"type":"null"}`; non-zero fails. Fix by the generator post-pass in section 4.

**G7. An output-document schema is generated in the serialize/output contract and is open; an input-document schema is generated in the deserialize/input contract and closed when a human edits it.**
- Rationale: pydantic, zod and schemars all expose the split; open outputs allow additive evolution, closed authoring inputs turn typos into errors.
- Verify: schema lint on `additionalProperties`.
- CHECK CLASS: deterministic. Probe: schema lint. Algorithm: classify each kind as `output` or `input` in the registry; for `output`, fail any object with `additionalProperties: false`; for `input`, fail any object with `additionalProperties` absent or true unless it carries `x-open-map: true` (or the project's equivalent opaque marker).

**G8. Root metadata: every published schema has `$schema` (2020-12 URI), `$id`, `title`, `description`.**
- Rationale: 2 of 30 fleet schemas have no `$id`, 12 are unversioned, 28 of 30 have `$schema`; `$id` is how a document refers to its schema.
- Verify: jq.
- CHECK CLASS: deterministic. Probe: schema lint. Algorithm: `jq -e '."$schema"=="https://json-schema.org/draft/2020-12/schema" and (."$id"|type=="string") and (.title|length>0) and (.description|length>0)'` per schema; `$id` must match the project's `$id` pattern (the versioned-`$id` rule belongs to the versioning lane).

**G9. Description minimum: 100% of properties, every enum or `oneOf`/`const` arm, and the root carry a non-empty `description` of at least 15 characters; no description begins with the property name restated as the whole text.**
- Rationale: ocx gets 91.6% from lints; nav, legacy, drift sit at 0-19%; LLMs read `description` first. The 100% target is for authored schemas; a vendored third-party key map (grim `settings`, 2.8%) is exempt by an explicit marker.
- Verify: walker count.
- CHECK CLASS: deterministic. Probe: schema lint. Algorithm: recurse over `properties`, `$defs`, `items`, `anyOf`/`oneOf` arms; for each property schema and each `const` arm, require `description` (after `$ref` resolution the referenced node's description counts); report missing as `path`; fail below 100% or below the committed ratchet value; length check `len(description) >= 15`; reject descriptions equal to `title` or to the key name.

**G10. No implementation text in descriptions.**
- Rule: descriptions MUST NOT contain Rust attribute syntax, intra-doc links (`[`X`]`), `crate::`, `#[`, struct or type names of the host language, or the words "internal" or "implementation".
- Rationale: 28 of 279 grim schema descriptions leak; the `ArtifactKind` description is served to models.
- Verify: regex.
- CHECK CLASS: deterministic. Probe: grep over schema `description` values. Algorithm: extract all `description` strings with jq (`.. | .description? // empty`), match `\[\`|crate::|#\[|non_exhaustive|\bserde\b|\bstruct\b|\binternal\b`; any match fails. Per-language additions (Python `self.`, TS `interface `) are allowed in the project's pattern list.

**G11. Descriptions say what the value means, its unit or format, and what absence means.**
- Rationale: an optional parameter's description is the only place the default is stated to a model; Anthropic asks for what each parameter "means and how it affects the tool's behavior".
- Verify: reading heuristic.
- CHECK CLASS: judgment. Heuristic: "default-and-unit read". For each optional property the reviewer asks: could a caller who has only this string choose to omit it, and name the unit or format of a value they pass? If either answer is no, the description fails.

**G12. Examples: one root-level `examples` entry per document schema, valid against the schema; one `examples` entry on every property that is an identifier, pattern-bearing string, duration, timestamp or unit-bearing number.**
- Rationale: fleet has 7 examples in 30 files; LLMs copy examples; spec says `examples` should validate.
- Verify: validate each example.
- CHECK CLASS: deterministic. Probe: JSON sample validation. Algorithm: collect root `examples`; validate each against the schema (strip `examples` first to avoid self-reference loops); for each property with `pattern`, `format` in {`date-time`,`duration`,`uri`,`uuid`}, or a name matching `_id|_at|_ms|_bytes|_url|digest`, require `examples` with at least one entry that validates against that property subschema; fail on missing or invalid.

**G13. `format` values are registered formats only; private numeric formats are forbidden.**
- Rationale: `uint32` etc. are annotations nobody enforces; 69 uses in ocx reports, 2 in grim MCP tools; LLM vendors filter or reject them.
- Verify: set membership.
- CHECK CLASS: deterministic. Probe: schema lint. Algorithm: collect `format` values; allowed set is the 2020-12 registry (`date-time`, `date`, `time`, `duration`, `email`, `idn-email`, `hostname`, `idn-hostname`, `ipv4`, `ipv6`, `uri`, `uri-reference`, `iri`, `iri-reference`, `uuid`, `uri-template`, `json-pointer`, `relative-json-pointer`, `regex`); anything else fails with the suggestion `minimum`/`maximum` for ranges. Where an LLM profile applies, use the narrower list from G15.

**G14. Regenerate-and-diff in CI for every generated schema, committed goldens only change in a commit whose subject names the schema.**
- Rationale: stops silent contract change; ocx precedent.
- Verify: CI job.
- CHECK CLASS: deterministic. Probe: schema diff. Algorithm: step list in section 5; plus a baseline directory and a differ that classifies each change as additive or breaking (removed property, narrowed type, new required property, removed enum value, `additionalProperties` newly false on an output) and requires a ledger entry for each breaking change.

**G15. Define two profiles per tool-facing schema: `wire` and `llm-portable`; ship `llm-portable` as a derived artifact.**
- Rule: `llm-portable` MUST satisfy the 11 constraints listed in section 12 and MUST be produced by a transform of the `wire` schema, never edited by hand.
- Rationale: the two vendors' subsets only intersect at the section 12 shape; stripping must be mechanical and the stripped constraints re-enforced server-side.
- Verify: walker over the derived schema and equality with the transform output.
- CHECK CLASS: deterministic. Probe: schema lint + schema diff. Algorithm: run the section 12 walker on `llm-portable`; regenerate it from `wire` and require byte equality with the committed copy; for each constraint removed, require its text (`minimum: 1`, "at least 1") to appear in the property's `description`.

**G16. Tool-list budget for strict LLM use.**
- Rule: across all tools exposed with strict schemas in one server, optional parameters at most 24, union-typed parameters at most 16, strict tools at most 20; prefer 0 of each by making every parameter required.
- Rationale: Anthropic enforces those caps with a 400 and a 180-second compile timeout; grim read-only exceeds the union cap (21 vs 16).
- Verify: tool-list walk.
- CHECK CLASS: deterministic. Probe: binary probe over `tools/list`. Algorithm: speak MCP over stdio (`initialize`, `notifications/initialized`, `tools/list`); sum, over all `inputSchema` (and `outputSchema` if strict is used), properties not in `required`, and properties whose `type` is a list or that contain `anyOf`; fail when sums exceed 24 and 16, or when more than 20 tools are strict.

**G17. Every MCP tool schema declares `$schema` 2020-12, is an object schema, uses `{"type":"object","additionalProperties":false}` when it has no parameters, and has an `outputSchema` generated from the type behind `structuredContent` when it returns structured data.**
- Rationale: MCP 2025-11-25 text; clients before 2025-11-25 default differently.
- Verify: tool-list walk.
- CHECK CLASS: deterministic. Probe: binary probe over `tools/list`. Algorithm: for each tool, require `inputSchema.type == "object"`, `$schema` present, no-parameter tools exactly equal the recommended form; if a call's result contains `structuredContent`, require the tool to carry `outputSchema` and validate the sample result against it.

**G18. A server validates tool input itself and reports a failure as a tool execution error (`isError: true`) naming the offending field and the expected value.**
- Rationale: SEP-1303; also covers constraints stripped from `llm-portable`.
- Verify: invalid call.
- CHECK CLASS: deterministic. Probe: binary probe. Algorithm: for each tool, send `tools/call` with one required argument missing, one with a wrong type, and (if stripped) one violating a stripped constraint; require `result.isError == true` and the message to contain the argument name; a JSON-RPC `error` response fails.

**G19. Enum values are unique case-insensitively, and use one casing convention.**
- Rationale: Anthropic documents that capitalization of enum values is not guaranteed; the casing convention itself is decided in the naming lane.
- Verify: schema lint.
- CHECK CLASS: deterministic. Probe: schema lint. Algorithm: collect each `enum` list and `const` sibling set; lowercase and compare; any collision fails.

**G20. Maps are not exposed to LLM-facing schemas; use an array of `{key, value}` objects.**
- Rationale: Anthropic and OpenAI strict modes require `additionalProperties:false`, so a map can only return `{}`.
- Verify: walker.
- CHECK CLASS: deterministic. Probe: schema lint. Algorithm: in `llm-portable`, flag any object whose `properties` is empty or absent, and any `additionalProperties` that is a schema or `true`.

**G21. Closed-world decision is recorded: each object in a published schema is closed or open on purpose, and the reason is in the schema or the registry.**
- Rationale: fleet shows 22% closed overall; ocx outputs 2% closed by policy; grim `hook` is 22 open of 23 while its siblings are closed, with the reader's strictness unverified.
- Verify: reading heuristic.
- CHECK CLASS: judgment. Heuristic: "who writes this file". The reviewer answers: is the writer a human (close it) or a program read by older clients (leave it open and say so)? An object that disagrees with its sibling kinds needs a stated reason.

**G22. A schema and its reader agree; every deliberate disagreement is listed in the test.**
- Rationale: catalog's agreement test lists 4 disagreements; four fleet schemas have none.
- Verify: agreement test.
- CHECK CLASS: deterministic. Probe: JSON sample validation. Algorithm: run schema validator and the real loader over the same fixture set; assert equal accept/reject per fixture except for ids in a `KNOWN_DISAGREEMENTS` list; fail on an unlisted disagreement and on a stale listed entry.

## AI-agent angle

What an LLM gets wrong when DESIGNING a schema, and the smallest mechanical check:

| Mistake | Why | Mechanical check |
|---|---|---|
| Hand-writes a schema next to a type that already exists | Copies the shape from an adjacent file | G1 inventory: schema file without generator call site |
| Writes `Option<T>` and ships the schema for a TOML file with `["T","null"]` | Does not notice the generator default | G6 null count on TOML kinds |
| Uses `schema_for!` or `model_json_schema()` defaults | Shortest code path | G3 grep |
| Regenerates a golden to make the test pass without naming the change | Treats the golden as a flaky fixture | G14 commit-subject rule |
| Uses `oneOf` for enums because JSON Schema docs show it, then hands the schema to a vendor API | Does not know vendor subsets | G15 walker, `oneOf` finding |
| Adds `minimum`/`maxLength` and assumes an LLM provider enforces them | Constraints are stripped or rejected under strict mode | G15 walker; G18 invalid-call probe |
| Marks everything optional (schemars default for `Option`, serde `default`) | Convenient for the Rust author | G16 counters over `tools/list` |
| Writes doc comments for the maintainer ("Closed internal enum...") and does not realize they ship | schemars copies the whole doc comment | G10 regex |
| Invents `format: uint32` | Looks standard | G13 registry check |
| Writes examples that do not validate | Never run | G12 validate each example |
| Hand-edits the `llm-portable` copy | Faster than touching the transform | G15 byte-equality with the derived copy |

What an LLM gets wrong when CALLING a schema-described interface:

| Mistake | Cause | Check |
|---|---|---|
| Passes `null` for an optional TOML key, or writes `key = ""` | Null union in the schema | G6 removes the source of the hint |
| Omits an optional parameter whose absence has a hidden default | Description does not state the default | G11 read; reviewer asks "what happens if omitted" |
| Sends a constraint-violating value (`limit: 0`) because the provider stripped `minimum` | Constraint not in the prose | G15 rule 11 (constraint restated in `description`), G18 server error names the field |
| Returns enum casing variants (`"Skill"` for `"skill"`) | Documented vendor behaviour | G19 and case-insensitive comparison on the server |
| Copies an example literally | Examples are read first | G12 plus keep examples representative, not edge cases |
| Reads a field's internal Rust note as API semantics | Leaked description | G10 |
| Builds a map-shaped object under `additionalProperties:false` and gets `{}` | Vendor rule | G20 |
| Follows a stale published schema (gitignored local build output, wrong `$id` version) | Greps find it | G5 registry equality; the audit lists two such stale files |

## Contested / evolving

- **Where optionality lives for LLM schemas.** OpenAI (as of the page read 2026-12-11) requires all properties in `required` and null unions for optional; Anthropic caps optional params at 24 and union params at 16 and recommends making parameters required. Trend: toward "required plus explicit default value in the description" for both. This research chose the intersection (all required, no nulls); the cost is that callers must pass a sentinel such as an empty array for "all", and some APIs cannot express "unset" that way.
- **Closed vs open object schemas.** Vendors force `additionalProperties:false`; the evolution advice for output documents (ocx IC-18) is open objects. Both are right in their domain, which is why G15 derives rather than shares. zod 4 closes output objects by default, while schemars does not; expect tooling defaults to keep disagreeing.
- **Default dialect.** MCP made 2020-12 the default on 2025-11-25 (SEP-1613) after earlier SDKs defaulted to draft-07; schemars 1.x defaults to 2020-12 but warns the default may change; pydantic emits 2020-12. Trend: 2020-12 everywhere; the remaining risk is clients that still read draft-07 and reject `$defs`-based features or `prefixItems`.
- **Vendor limits are young and numeric.** Anthropic's structured outputs left beta (the 2025-11-13 beta header is deprecated) and publishes limits (20 strict tools, 24 optional, 16 unions); the page shown on 2026-12-11 may be revised. OpenAI's fine-tuned-model restrictions differ from base models. Do not hard-code the numbers in more than one place; the walker should read them from a profile file.
- **Generating from Rust doc comments.** A convenient source of descriptions and a source of leakage. No consensus; trend in the fleet is that ocx added lints (L08, C01) after the fact. Alternative: explicit `#[schemars(description = ..)]` on public document types only.
- **`oneOf` versus `anyOf` for tagged unions.** schemars emits `oneOf` for enums with distinct variants; OpenAI's supported list does not name `oneOf`; Anthropic rejects it. Whether OpenAI silently accepts `oneOf` was not tested here (not documented in the sources read). `anyOf` with a discriminating `const` property is the portable form.
- **schemars 1.x settling.** Output-structure changes in 1.0.2 to 1.2.3 and the stale "still under development" wording in the migration guide suggest the 1.x line is still moving; re-check before treating any schemars output as stable across a minor bump.
- **Not verified:** Gemini and other vendor subsets; OpenAI behaviour for `oneOf`, key ordering, enum casing; whether `for_serialize()` fully replaces ocx's `normalize` null stripping; grim 0.17.x `tools/list` (this run used 0.16.0).

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.rs/schemars/1.0.4/schemars/ | schemars crate docs: default dialect warning, stability policy, Option examples | 1.0.x, read 2026-12-11 | Primary statement that generated structure may change between versions and the 2020-12 default may change. |
| https://docs.rs/schemars/1.2.3/schemars/generate/struct.SchemaSettings.html | `SchemaSettings` fields and constructors, `for_serialize` and `for_deserialize` | 1.2.3 | Exact settings the fleet's goldens depend on; confirms no null-controlling field. |
| https://raw.githubusercontent.com/GREsau/schemars/master/CHANGELOG.md | schemars changelog | 1.0.0-alpha.1 through 1.2.3 | Dates the draft change, the always-null change (alpha.18), removal of `option_nullable` (rc.2), and per-version output changes (1.0.2, 1.1.0, 1.2.0, 1.2.1, 1.2.3). |
| https://graham.cool/schemars/migrating/ | schemars migration guide 0.8 to 1.0 | 1.0 era, partially stale | Records the "still under development" caveat and the `visitors` to `transforms` rename. |
| https://graham.cool/schemars/deriving/attributes/ | schemars derive attributes | 1.x | `description`, `example`, `extend`, `transform`, doc-comment to description rules. |
| https://pydantic.dev/docs/validation/latest/concepts/json_schema/ | pydantic v2 JSON Schema generation | pydantic v2, 2.9+ details | `mode`, `by_alias`, `GenerateJsonSchema`, `json_schema_extra`, `examples`. |
| https://zod.dev/json-schema | zod 4 `z.toJSONSchema` | zod 4 | `io`, `target`, `unrepresentable`, `cycles`, `reused`, metadata; object closing behaviour. |
| https://developers.openai.com/api/docs/guides/structured-outputs | OpenAI Structured Outputs, "Supported schemas" | read 2026-12-11 | All-required rule, null union for optional, limits (5000 / 10 / 120000 / 1000), unsupported keywords. |
| https://platform.claude.com/docs/en/build-with-claude/structured-outputs | Anthropic structured outputs and strict tool use | API version 2026-10-21 | Not-supported list, constraint stripping, property order, enum casing, explicit limits (20 / 24 / 16), SDK transformation, beta-to-GA note. |
| https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools | Anthropic "Define tools" | read 2026-12-11 | Description guidance and `input_examples` rules with token costs. |
| https://modelcontextprotocol.io/specification/2025-06-18/server/tools | MCP tools spec | 2025-06-18 | `outputSchema` MUST/SHOULD text, `structuredContent` and text-block compatibility. |
| https://modelcontextprotocol.io/specification/2025-11-25/server/tools | MCP tools spec | 2025-11-25 | 2020-12 default, `inputSchema` MUST be an object, no-parameter form, validation errors as tool errors. |
| https://modelcontextprotocol.io/specification/2025-11-25/changelog | MCP changelog | 2025-11-25 | SEP-1613 (2020-12 default), SEP-1303 (input validation as tool execution error). |
| https://json-schema.org/draft/2020-12/json-schema-validation | JSON Schema 2020-12 validation vocabulary | 2020-12 | `format` as annotation by default, `examples` and `description` semantics. |
| file:///home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-file-formats-and-schemas.md | fleet audit of 30 schemas | 2026-12-11 | Description, closed-object, version, and test coverage numbers re-used here. |
| file:///home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/tests/golden_schemas.rs and src/lib.rs | ocx golden test and generator | ocx HEAD fae8ca750 | The regenerate-and-diff precedent, `Shape` split, `normalize`. |
| file:///home/mherwig/dev/grimoire-rs/grimoire/src/command/schema.rs | grim schema generator | grim repo HEAD, binary 0.16.0 measured | `schema_for!` use, `decorate`, hand patching, kind registry. |
