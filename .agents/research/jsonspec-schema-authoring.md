---
title: "JSON Schema authoring and generation: correct, referenceable, evolvable, and honest about emitters and LLM consumers"
topic: jsonspec-schema-authoring
program: clijson
date: 2026-12-11
revised: 2026-12-11
model: opus
id_family: JSCH
consolidates:
  - jsonspec-schema-authoring/dialect-identity-and-closure.md
  - jsonspec-schema-authoring/generated-schemas-and-llm-subsets.md
  - jsonspec-schema-authoring/followup-llm-schema-subsets.md (wave 2)
  - clijson-conflicts.md (wave 2 critic: X9, X10, X19, D14, D24, S14, S37, held-out SCH verdicts, MUST budget, "Instructions per topic" JSCH list)
  - clijson-heldout/json-schemas.md (wave 2 held-out round, 18 foreign schemas)
grounding:
  - clijson-audit/json-file-formats-and-schemas.md
  - clijson-audit/json-output-contracts.md
  - clijson-audit/config-inventory.md
  - clijson-topic-map.md (section N, wave item 7, Proposed artifact set)
cross_lane_inputs:
  - jsonspec-versioning-and-evolution/reader-strictness-and-open-enums.md (closure conflict, resolved below)
  - jsonspec-versioning-and-evolution/version-marker-and-bump-policy.md (bump table and marker, referenced, not restated)
  - jsonspec-presence-and-document-shape/null-absent-empty.md (LLM optional-field conflict, resolved below)
  - clijson-heldout/json-documents.md (all JSCH rows not applicable: no foreign output schema)
---

# JSON Schema authoring and generation (JSCH)

Scope: every rule binds schemas that a family tool publishes (the fleet, plus an adopter that opts in through `vocabulary.toml`). A foreign schema audited with the same checks gets INFO lines, never findings. A borrowed schema, meaning one whose format a third-party spec defines (SARIF, SPDX, CycloneDX, `package.json`, OCI, an upstream object model that a tool mirrors), is exempt as a whole through one registry line naming the spec. It is never exempted key by key.

The rules cover the published JSON Schema document itself. That covers the dialect, `$id`, closure, `format`, extension keywords, how a config file binds to its schema, publishing, generation from code, descriptions and examples, schema self-consistency, and the derived schema that an LLM API consumes.

Other lanes own these areas, and this file links to them rather than restating them:
- Field naming, the null policy and the envelope: JDOC-NAME and JDOC-SHAPE.
- The version-marker spelling and the breaking-change classification table: JDOC-EVO.
- Reader strictness in code: JDOC-EVO reader-strictness. JDOC-EVO-15 (closed output schemas) is now a pointer to JSCH-08.
- Instance validation of emitted samples and the schema compatibility differ: FAM-GATE.
- MCP tool naming, approval, input-schema basics, the no-parameter form and `outputSchema`: UX-AGENT-15 to 22.
- What a rendered description may contain: code-docs SRF-03 (JSCH-15 points there).

Fleet facts were measured on 2026-12-11 at these revisions: ocx HEAD `fae8ca750`, grim repo HEAD `d92cbe45` (installed binary 0.16.0), and index HEAD `bba19099`. Vendor and MCP facts were read on 2026-12-11 from the primary pages (followup). Foreign-schema facts come from the held-out round over 18 schemas on 2026-12-11.

## Verdict

1. **The dialect is 2020-12, everywhere (pinned).** The fleet is already at 30/30. A draft-07 copy exists only as a derived artifact for a SchemaStore submission. The one exception: a schema bound to a registry that requires another draft (SchemaStore: draft-07) is exempt when `vocabulary.toml` records the profile, and the 2020-12 primary exists only if the owner publishes both. ruff and uv publish draft-07 for exactly this reason.
2. **`$id` is `https://<host>/schemas/<kind>/v<N>.json` for schemas the adopter publishes (pinned).** `<kind>` is the registry kind (with no registry, the lowercase hyphenated document name) and never carries a version. `vN` is the only version axis. ocx's habit of minting a new kind (`config-v2/v1.json`, `patch-v2/v1.json`) is ruled a violation: it creates two version axes that an agent cannot derive from `--kind`. Foreign registries own their URL shape (0 of 18 held-out schemas match), so borrowed schemas are exempt by registry line.
3. **The in-band marker selects the schema.** A document validates against `v<M>.json`, where M is its own marker (the major component, for a borrowed marker). A reader that accepts several majors keeps all of them served, and a file at an older supported major is not drift. ocx's `ocx.lock` at `lock_version = 3` is a supported legacy file, because `lock.rs` reads V3 and V4 by design. Editor schemas for authored input (classes A and A') keep their URL and record the supported tool-release range in `$comment`, following SchemaStore's practice.
4. **Closure is per document class, not global, and JSCH-08 owns it.** The classes are `input-strict` (A), `input-fleet` (A'), `lock` (B), `output` (C), `wire` (D), `public-wire` and `extensible`.
   - The *published* output schema stays open, because a validating consumer of a closed schema turns every additive field into a break. The writer-drift gate that JDOC-EVO reader-strictness rule 8 wanted is a closed copy derived at test time and never published (JSCH-08).
   - An editor schema read across reader versions (`input-fleet`) stays open, and a closed lint profile catches typos. 13 of 14 SchemaStore input schemas are open on purpose.
   - An `output` or `wire` schema may close when its marker bumps on every additive change and it declares an extension slot. SARIF and CycloneDX work this way.
5. **Generate from the type that reads or writes the document, and gate it with a byte-equal golden per kind.** Hand-write a schema only when no type exists, and then ship fixtures. Generated schemas are where the fleet does not drift. Handwritten schemas without tests are where it does (nav, legacy, glossary and drift have 0 tests).
6. **A schema that describes TOML contains no `null`, and a YAML schema contains `null` only at listed pointers.** schemars 1.x always emits null unions for `Option<T>` and removed the switch that turned this off. Strip the unions in a post-pass inside the generator, so the golden covers the post-pass. The post-pass also strips `default: null`, which codex left behind in 49 of 206 defaults. YAML has a real null (compose `environment: {KEY: }`), so a YAML schema keeps it where the reader accepts it.
7. **`format` takes registered values or validator-enforced OpenAPI numeric formats only.** `uint*` and invented values (`semver`) are inert, and Ajv strict throws on them. Integer ranges become `minimum`/`maximum`. `int32` and `int64` are enforced by Ajv plus ajv-formats, so they are allowed. The anchored-`pattern` backing applies only to formats on the registry's `safety` list.
8. **A schema handed to an LLM is a derived profile, never the published one.** The profile is named `llm-portable` and is produced from `wire` by a committed transform.
   - **Keyword allowlist:** `type`, `properties`, `required`, `additionalProperties:false`, `items`, `enum`, `anyOf`, `$defs`, local non-recursive `$ref`, `title`, `description`, `minItems` 0 or 1, and `format` in `date-time`, `date`, `time`. Anything else is a finding, so the profile fails closed.
   - **All properties required, no null unions.** OpenAI strict alone demands all-required (Anthropic and Gemini allow optional properties). Anthropic counts every `["T","null"]` against a 16-union cap. The two rules intersect only at "all required, no nulls". "Unset" is a documented sentinel, which the transform maps back to absence before the value re-enters a family document (JDOC-SHAPE-10 exemption, X19). The OpenAI null-union form is allowed only in a vendor-specific profile.
   - **No value constraints.** Anthropic's raw API returns 400 on `minimum`, `maxLength` and similar (only its SDK strips them), Gemini drops eight keywords silently, and OpenAI accepts constraints but not on fine-tuned models. The transform records every stripped constraint, restates it in `description`, and the server enforces it.
   - **A single allowed value is a one-element `enum`.** Only Anthropic documents `const`.
9. **TOML configs bind their schema with `#:schema <url>`, never a `$schema` key.** Where the loader rejects the key (grim errors, ocx exits 78, ruff fails to parse), writing it is forbidden. Where the loader ignores it (uv warns, cargo is silent), it is still not written.
10. **The published set is derived from the kind registry, not listed by hand, and each schema names itself one way.** grim HEAD still publishes 6 of its 7 kinds, and `hook` has an `$id` that returns 404. The publish probe follows redirects. The version tokens in `title`, `$id`, the served path and the marker's `const` agree (SPDX 2.3 names itself three ways and its `$id` ends in 404).
11. **A schema is self-consistent (new in wave 2).** The root constrains the instance (MCP's `schema.json` accepts `null` at the root). Every `default`, `const` and example validates against its own node. Every `$ref` resolves without the publisher's private resolver. No two members of one enum collide after normalisation unless an alias pair is recorded.
12. **Documented gaps (research established these, and they need no answer to apply the rules).**
    - OpenAI's treatment of `oneOf`, `const`, `default`, `examples` and `$schema` is not stated on its pages. Only a live API probe could settle it, and none ran. The profile forbids or strips all five, so the gap cannot let a bad schema through.
    - Anthropic and Gemini publish no nesting-depth, property-count or enum-count limits. The profile adopts OpenAI's numbers (10 / 5000 / 1000) as the floor.
    - MCP 2026-07-28 lets `structuredContent` be any JSON value. Whether a non-object `outputSchema` is therefore allowed is inferred, not stated. JSCH-20 is retired, so this goes to UX-AGENT-21's owner.
    - Gemini's keyword list is a "such as" list, not a grammar: `pattern`, `const`, `oneOf` and external `$ref` are undocumented there. The profile excludes them.
    - Vendor facts age. Wave 1 missed OpenAI's constraint change within weeks. JSCH-19 makes the re-read every 90 days a check, and the next re-read is due on 2027-03-11.

## The ruleset

Severity is MUST, SHOULD or CONSIDER. "pinned" marks a house default that an adopter may override once, with a cited decision in the FAM-GATE exemption file. A "pointer" row names the owning rule elsewhere and is not counted as a JSCH rule. A "retired" row keeps its number so that the number is never reused. A JUDGE row reports `unverified: reading heuristic` and never counts toward a DET pass rate.

| ID | Rule | Rationale (failure prevented) | Verification | Class | Sev |
|---|---|---|---|---|---|
| JSCH-01 | Declare `"$schema": "https://json-schema.org/draft/2020-12/schema"` at the root of every published schema; emit draft-07 only as a generated SchemaStore copy. A schema bound to a registry that requires another draft (SchemaStore: draft-07) is exempt when `vocabulary.toml` records the profile. The 2020-12 primary exists only if the owner publishes both. | Agents copy `http://json-schema.org/draft-07/schema#` from training data. The dialect choice is then implementation-defined, and `unevaluatedProperties`/`$defs` change meaning. SchemaStore still asks for draft-07, so a SchemaStore-only schema (ruff, uv) is a recorded profile, not a defect. | `jq -r '."$schema"'` over the publish set yields exactly the one URI, except schemas with a recorded registry profile | DET: schema lint | MUST, pinned |
| JSCH-02 | Give every schema the adopter publishes an absolute `$id` matching `https://<host>/schemas/<kind>/v<N>.json`. `<kind>` equals the registry kind (with no registry, the lowercase hyphenated document name) and contains no version token. `<N>` is a positive integer. | Today 16 of 30 fleet `$id`s cannot express a break (12 unversioned, 2 absent, 1 unpinned CDN path, 1 `-vN.schema.json`). Agents guess `grim-config.schema.json` from `--kind config` and get a 404. Borrowed schemas (OCI image-index, SARIF, SchemaStore names) are exempt as a whole by one registry line, because their registries own the URL shape. | Regex over `$id` plus a kind-name cross-check; `did-not-run: JSCH-02 (registry)` when no registry exists | DET: schema lint + help walk | MUST, pinned |
| JSCH-03 | Ship a breaking change (as classified by JDOC-EVO's table) at `v<N+1>.json`, keep every earlier `v<N>.json` served, and keep the URL for additive changes. Validate a document against `v<M>.json`, where M is its own in-band marker (the major component, for a borrowed marker). A reader that accepts several majors keeps every one of them served. A file at an older supported major is not drift. Class A and A' editor schemas (`input-strict`, `input-fleet`) keep their URL and record the supported tool-release range in `$comment`. | A URL is a pin. Reusing it for a break silently invalidates pinned consumers. The marker selects the schema per file, so the two need to agree only per file (ocx `lock.rs` reads V3 and V4 by design). An editor schema describes the current input of a moving tool, and SchemaStore keeps such names stable on purpose. | Schema diff of the release baseline against head; per-file marker-to-`$id` selection; `$comment` release range on input kinds | DET: schema diff | MUST |
| JSCH-04 | Publish every schema kind the tool can generate at its `$id`, with a final HTTP 200 after redirects and a body equal to the generator output. Derive the publish list from the kind registry and never hand-list it. In build output, `$id` must equal the served path. When the final URL differs from `$id`, a registry line names the canonical host; a foreign schema with no registry gets an INFO line and passes on a final 200 with an equal body. The version tokens in `title`, `$id`, the served path and the marker's `const` agree. | grim's `hook` is 404 at HEAD (the taskfile lists 6 outputs for 7 kinds). ocx's stale `vendor-manifest/v2.json` carries a v1 `$id`. SPDX 2.3 names itself 2.3.1 in `title`, 2.3 in `$id`, lives at `support/v2.3`, and its `$id` answers 301 then 404. | Walk the kinds; `curl -sSL` each `$id`; `jq -S` diff; `$id`-vs-path check; identity-token comparison | DET: help walk + HTTP probe | SHOULD |
| JSCH-05 | Generate the schema from the type the program parses (input) or emits (output), with the dialect and contract named at the call site: schemars `SchemaSettings::draft2020_12().for_deserialize()`/`.for_serialize()`, pydantic `mode=`, zod `io`+`target`. Hand-write a schema only where no such type exists. | Two sources of truth drift. schemars says the `schema_for!` default dialect "is liable to change". pydantic defaults to validation mode and zod defaults to output mode. ruff and uv generate draft-07 through `SchemaSettings::draft07()` plus `into_root_schema_for`, which the wave-1 grep missed. | Grep for bare `schema_for!(`, `SchemaSettings::draft07(`, `into_root_schema_for` without a named 2020-12 dialect and contract, `model_json_schema()` without `mode=`, and `toJSONSchema(` without `io`/`target`; inventory schema files against generator call sites | DET: static parse/grep | SHOULD |
| JSCH-06 | Gate every generated schema with a byte-equal golden per kind in CI. Fail when a kind has no golden or a golden has no kind, and change a golden only in a commit that names the schema change. | schemars changed output structure in 1.0.2, 1.1.0, 1.2.0, 1.2.1 and 1.2.3. Without a golden, a `cargo update` silently changes a published contract. grim has goldens for 4 of 7 kinds. codex compares parsed values with a trimmed newline, which is not byte-equal. | Regenerate, convert CRLF to LF on both sides, compare the remaining bytes including the trailing newline (a `trim()` of either side is a finding), compare set equality with the kind list | DET: schema diff | MUST |
| JSCH-07 | Give every handwritten schema `valid/` and `invalid/` fixtures, where each invalid fixture fails for a recorded `(keyword, instancePath)` reason. Where a hand-rolled loader exists, add a schema-vs-loader agreement test that lists each deliberate disagreement. FAM-GATE owns the mechanism. | Handwritten schemas drift from their readers: nav, legacy, glossary and drift have 0 tests. An invalid fixture that fails for the wrong reason proves nothing. | Run the validator over the fixtures; compare against `expected-reasons.txt`; stale entries fail in both directions | DET: JSON sample validation | SHOULD |
| JSCH-08 | Set closure by document class and record the class in the kind registry. `input-strict` (class A: authored, one reader version): closed. `input-fleet` (class A': an editor schema read across reader versions, JDOC-EVO-22): open, with typo detection from a closed lint profile derived at test time. `lock` (class B: lock and state): closed. `output` (class C: published `--format json`): open at every object. `wire` (class D: files that many reader versions read): closed in the writer/CI schema, with tolerant readers in code. `public-wire` (a protocol schema published for third-party implementers): open at every object that has an extension slot, closed elsewhere, with the closed writer copy derived in the implementer's own CI. `extensible` (third-party-extensible files): open. A schema for a file that one service reads at one version is `input-strict`, even when a catalog serves it to editors; `input-fleet` needs two reader versions that a user can run at once. An object with no `properties` is a map and is closed only when it has `patternProperties` in class `input-strict`, `lock` or `wire`. An `output` or `wire` schema may close when its marker bumps on every additive change and the schema declares an extension slot. Check emitted samples against a closed copy derived at test time, never published. This row owns the closure rule that JDOC-EVO-15 used to state. | A closed output schema makes every added field a break. An open strict-input schema lets the editor accept a typo that the CLI rejects. A closed editor schema read by five tool versions errors on keys a newer version supports (SchemaStore: "Do not blindly add `additionalProperties: false`"). SARIF and CycloneDX close safely because every addition ships a new marker and schema. grim `hook` has 22 of 23 objects open while its siblings are closed. | Class-aware walk of `additionalProperties`/`unevaluatedProperties`; judgment for the class label | DET: schema lint; JUDGE "who writes this file, and how many reader versions read it" for class | MUST, pinned |
| JSCH-09 | In a composed schema, close with `unevaluatedProperties:false` on the composing node. Never put `additionalProperties:false` on an `allOf` branch, or on a `$ref` target used as one, when another branch of the same `allOf` declares `properties` or a `$ref` to an object. | `additionalProperties` sees only its own subschema, so every instance carrying the sibling branch's field fails. The fleet has 0 occurrences today; this is a regression guard for a mistake agents make routinely. The wave-1 condition fired 63 times on 3 foreign schemas, all harmless (single-branch `$ref` wrappers, `not: required` siblings). | Walk every `allOf`, resolving local `$ref`; fire only when a sibling branch contributes properties | DET: schema lint | MUST |
| JSCH-10 | Keep `null` out of every schema whose source format is TOML: no `"null"` in a `type` array and no `{type:null}` arm. A YAML schema contains null only at pointers `vocabulary.toml` lists. Strip nulls in a post-pass inside the generator function, so the golden covers the post-pass. The post-pass strips `default: null` together with the null arm. | TOML has no null. The unions lead editors to offer `null` and LLMs to write `x = null` or `x = ""`. Measured: 176 null-union nodes in ocx goldens, 98 in grim 0.16.0, 343 in ruff and 276 in uv. YAML has a real null (compose `environment: {KEY: }`). codex stripped the arm but kept 49 `default: null` values, so an editor inserts a TOML-impossible default. | Count null nodes and `default: null` per TOML kind; per YAML kind, null nodes outside the listed pointers | DET: schema lint | MUST |
| JSCH-11 | Use only `format` values from the 2020-12 registry, or OpenAPI numeric formats that the pinned validator compiles and enforces (`int32`, `int64`, `float`, `double` under ajv-formats). Never use `uint*` or an invented value (`semver`). Express integer ranges as `minimum`/`maximum`. Back every `format` on the registry's `safety` list with an anchored `^...$` `pattern`. Mark registry values that the pinned validator cannot compile (`iri-reference`, `idn-email` under Ajv plus ajv-formats 3.0.1) as unsupported in the registry. | `format` is an annotation by default, and validators disagree: 270 findings across 29 validators in 2026. `uint32` and similar are inert, and Ajv strict throws on them; `int32` is enforced (it rejects 2^40). Measured: ocx reports carry 66 `uint*` values; grim carries 8 across 5 schemas plus `format: uint` on 2 MCP params; cargo's schema invents `semver`. | Set difference against the allowed set; `pattern` adjacency only for `safety`-listed formats | DET: schema lint | SHOULD |
| JSCH-12 | Prefix every keyword outside the vocabulary of the declared `$schema` dialect with `x-<owner>` (regex `^x-[a-z0-9]+(-\|$)`). Keep such keywords annotation-only. Each schema compiles under Ajv `strict:true` of the declared dialect, with ajv-formats added, `strictTypes` and `strictRequired` set to `false`, and only the owner's keywords plus MCP's reserved `x-mcp-header` registered. The check reports unknown keywords only. In a draft-04, -06 or -07 schema, a node with `$ref` carries no sibling keyword other than `title`, `description`, `default`, `examples`, `$comment` and `x-<owner>` annotations (wrap the rest in `allOf`), and `additionalItems` appears only beside an `items` array. | Draft-07 ignores siblings of `$ref`, so validators disagree: on pre-commit's SchemaStore schema, python-jsonschema 4.26.0 accepts a local hook with no `id` and Ajv 8.20.0 rejects it. `additionalItems` beside a single-schema `items` does nothing (JSON Resume: 20 nodes) (held-out 2, SCH class 1). The 2025 stable-spec direction disallows unknown keywords and names `x-` as the convention. Ajv strict fails compilation on bare `enumDescriptions` or `markdownDescription`. `x-taplo` is a legitimate owner without a trailing hyphen. Ajv2020 applied to every dialect, or without ajv-formats, threw on 16 of 18 valid foreign schemas for reasons unrelated to the rule. | Key walk outside name maps against the declared dialect's vocabulary; dialect-matched Ajv strict compile | DET: schema lint | SHOULD |
| JSCH-13 | Make the scaffolder write a `#:schema <url>` directive on line 1 of a TOML config. If the loader rejects a `$schema` key, never write one (MUST NOT). If the loader ignores it, do not write one (SHOULD NOT). A schema for a JSON config declares a root `"$schema": {"type":"string"}`, and the loader accepts that key. | Probed: grim rejects `"$schema"` in `grimoire.toml` (`unknown field`), `ocx.toml` exits 78, and ruff fails with `TOML parse error at line 1`. uv warns and cargo stays silent, so there the key is harmless noise. A closed JSON config schema rejects the editor's own `$schema` line. | Run the scaffolder if the tool has one; inject the key, load, validate; without a scaffolder, assert only that the loader's reaction to a `$schema` key is documented | DET: binary probe | SHOULD (reject case MUST NOT) |
| JSCH-14 | Give every root a `title` and `description`, and every property and every `oneOf`/`anyOf` member that carries `const` or `enum` a non-empty `description`. A flat `enum` is described by its property. Target 100%, with a committed ratchet that never decreases. A vendored third-party key map is exempt by a registry entry. | LLMs and editors read `description` first. Handwritten coverage collapses (nav 8/43, legacy 0/7, drift 0/13); generated ocx schemas reach 91.6%; foreign: OpenAPI meta-schema 0/161, yutto 0/62. | Walk and count against the ratchet file. A node with `markdownDescription` and no `description` counts as undescribed, and the finding names the pair. | DET: schema lint | SHOULD, pinned (threshold) |
| JSCH-15 | Pointer: code-docs SRF-03 applies to every `description`. The schema lint runs SRF-03 over descriptions with the regex ``\[`[^`\]]*`\](?!\()\|crate::\|non_exhaustive\|#\[(derive\|serde\|schemars)``. | schemars copies the whole doc comment. grim ships "Closed internal enum ... no `#[non_exhaustive]`" to models in `tools/list`. The wave-1 regex had about 8% precision on the intra-doc-link alternative and hit docs.rs URLs and TOML table samples. | SRF-03's scanner over all `description` strings | DET: grep | pointer (SRF-03 MUST) |
| JSCH-16 | Make each optional property's description state what the value means, its unit or format, and what absence means (the default). | Under strict LLM modes the description is the only place a default or a stripped constraint reaches the model. A caller cannot otherwise decide whether to omit the property. | "Default-and-unit read": with the description plus the node's `default`, `minimum`, `maximum`, `format` and `enum` keywords, could a caller decide to omit the property, and name the unit of a value they pass? Reports `unverified: reading heuristic`. | JUDGE | SHOULD |
| JSCH-17 | Give each document schema at least one root `examples` entry, and every identifier, pattern-bearing, timestamp, duration or unit-bearing property an `examples` entry. Every `default`, `const` and example validates against its own node. | Agents copy examples and editors insert defaults literally. The fleet has 7 `examples` in 30 files, all in one file, and 0 in any generated schema. codex has 49 of 206 `default` values that violate their node; SARIF has `"type":"string","default":[]`. | Collect examples, defaults and consts; validate each against its node with annotations stripped; check the required-property name and format list (INFO for a foreign schema, a finding only on a family schema) | DET: JSON sample validation | SHOULD |
| JSCH-18 | Hand an LLM structured-output API, or strict tool use, only the `llm-portable` profile. A committed transform derives it from the published `wire` schema, and nobody edits it by hand. The profile uses only `type` (object, array, string, integer, number, boolean), `properties`, `required`, `additionalProperties` (only `false`), `items`, `enum`, `anyOf`, `$defs`, local non-recursive `$ref`, `title`, `description`, `minItems` (0 or 1) and `format` (`date-time`, `date`, `time`); anything else is a finding. The root is `type: object` with no root `anyOf`. Every object is closed and every property is required. There are no null unions. `anyOf` never sits beside `type` or `properties`. A single allowed value is a one-element `enum`, never `const`. Maps become `{key,value}` arrays. Enum values are unique ignoring case. The profile stays within 10 nesting levels, 5000 properties, 1000 enum values in total, 250 per enum and 120,000 characters across names and enum values. The transform strips `$schema`, `$id`, `$comment`, `examples` and `default`. It records every removed constraint in `removed.json` and restates each one in the property's `description`, and the server enforces it. The documented sentinel for "unset" maps back to absence before the value re-enters a family document. | Vendors compile schemas into grammars and fail differently. Anthropic's raw API returns 400 on `minimum`, `minLength`, `oneOf`, recursion and external `$ref`. Gemini strips eight keywords silently. OpenAI accepts constraints except on fine-tuned models, and only OpenAI strict demands all-required. Anthropic counts each null union against a cap of 16. The allowlist fails closed. grim's 4 MCP tools pass 0 of 4 strict checks. | Allowlist walker over the derived schema; regenerate and compare bytes with the committed copy; each `removed.json` literal appears in its property's `description` | DET: schema lint + schema diff | MUST, pinned (all-required shape, allowlist) |
| JSCH-19 | Across all strict tools in one server, keep optional parameters at 24 or fewer, union-typed parameters at 16 or fewer (a `type` array containing `"null"` counts), and strict tools at 20 or fewer. Prefer 0 optional and 0 union-typed parameters. Read the caps from the profile file, which carries a `read_on` date per vendor. Re-read the vendor pages every 90 days, and at once on a new model family, a new API version or a new MCP revision. | Anthropic returns a 400 above these caps, with a 180 s compile timeout (as read 2026-12-11, example header `anthropic-version: 2026-10-21`). The caps are Anthropic's. OpenAI and Gemini document different limits, so the counter reports each vendor's number separately. grim read-only has 21 union-typed parameters, and 24 with writes. Vendor facts age: wave 1 missed OpenAI's constraint change. | MCP `tools/list` counter, one line per vendor; a `read_on` older than 90 days is a warning | DET: binary probe + date check | SHOULD |
| JSCH-20 | retired: UX-AGENT-20 (no-parameter form) and UX-AGENT-21 (`outputSchema`) own this rule (conflicts S14). Generation from the producing type is JSCH-05. | | | | retired |
| JSCH-21 | retired: "constraints in keywords, not prose" is generic schema practice, and its `enum`-to-`const` rewrite contradicted JSCH-18 (conflicts X10). | | | | retired |
| JSCH-22 | A published schema's root constrains the instance. It has `type`, `properties`, `$ref`, or a `oneOf`/`anyOf`. A definitions-only file names its entry pointers in a root `$comment` and is never used as a root schema. | MCP's `schema.json` has only `$schema` and `$defs` at the root. Ajv2020 accepts `null`, `"x"` and `{jsonrpc:'nope',id:{},method:42}` against it, so `check-jsonschema --schemafile schema.json` passes every message. | Validate `null`, `"x"` and `{"zz":1}` against the root. All three passing is a finding. | DET: JSON sample validation | MUST |
| JSCH-23 | Every `$ref` resolves without the publisher's private resolver: local, an absolute URI answering 200 under `-L`, or bundled at build. An absolute `$ref` in a published schema names a tag or a version path, never `main`, `master`, `HEAD` or `latest`. An MCP `inputSchema` or `outputSchema` contains no absolute-URI `$ref` (MCP 2026-07-28). | pyproject carries 29 relative `$ref` files, package.json 9 and CycloneDX 2: Ajv fails `can't resolve reference eslintrc.json`, so the schema compiles only inside the registry's resolver. MCP 2026-07-28 forbids automatic network dereference and lets clients reject an unresolved external `$ref`. | Resolve every `$ref` offline against `$defs` and the `$id` base; `curl -sSL` each absolute target; walk `tools/list` schemas | DET: schema lint + HTTP probe | SHOULD |
| JSCH-24 | No two members of one `enum` are equal after lowercasing and removing `-`, `_` and spaces, unless `vocabulary.toml` records the alias pair. | SPDX 2.3 lists both `PERSISTENT-ID` and `PERSISTENT_ID`. A reader that normalises treats them as one value, and a reader that compares exactly treats them as two. Under strict LLM output, enum casing is not guaranteed. JSCH-18 checks collisions only inside the LLM profile. | Normalise each enum's members and compare | DET: schema lint | SHOULD |
| JSCH-25 | Set `strict: true` explicitly on every tool or response format built for OpenAI. | With `strict` omitted, the Responses API normalises the schema or silently falls back to non-strict best-effort calling, and the tool reports `strict: false`. With `strict: true` an unsupported schema is an error. | Static parse of OpenAI function-tool and `json_schema` response-format definitions for a missing or `false` `strict` | DET: static parse | SHOULD |

**Dropped or routed** (do not re-add them here):
- Covered elsewhere:
  - `deprecated: true` marking and the prose-only deprecation direction: JDOC-EVO-08.
  - MCP input-validation errors as `isError`: UX-AGENT-15.
  - MCP input `additionalProperties:false`, `required` and the no-parameter form: UX-AGENT-20.
  - MCP `outputSchema`: UX-AGENT-21. JSCH-20 is retired, and the followup's MCP 2026-07-28 facts (`structuredContent` may be any JSON value; `x-mcp-header`) go to that owner.
  - Instance validation of every emitted sample: FAM-GATE.
  - Version-marker spelling: JDOC-EVO.
  - Description content: SRF-03, through the JSCH-15 pointer.
- Merged or folded:
  - Followup N1 (keyword allowlist) and N4 (recorded strip): folded into JSCH-18.
  - Followup N2 (explicit `strict`): JSCH-25.
  - Followup N3 (self-contained MCP schemas): JSCH-23.
  - Followup N5 (`read_on` staleness): JSCH-19.
  - The generator minor pin (`schemars = "~1.2.3"`): advice inside JSCH-06, because the golden is the gate and the pin only moves the failure into a deliberate commit.
  - The `$comment` "machine-generated" marker (M180): low yield, so it is optional.
- Dropped as low yield: the `jsonschema lint enum_with_type` rule.

### LLM vendor deviations (read 2026-12-11; JSCH-18, JSCH-19)

The profile file (`profiles/llm-portable.toml`) holds these numbers and the `read_on` dates. UNVERIFIED means that the vendor page does not say, and an empty cell never means "yes".

| Surface | Deviation from `llm-portable` | Unsupported-keyword behaviour | Read on |
|---|---|---|---|
| OpenAI strict (Structured Outputs, function calling) | Adds `pattern`, `minLength`/`maxLength`, `minimum`/`maximum`, `exclusive*`, `multipleOf`, `maxItems`, nine `format`s, recursion and null unions. `const`, `oneOf` and `default` are UNVERIFIED. None of the constraints work on fine-tuned models. Limits: 5000 properties, 10 levels, 1000 enum values, 120,000 characters. | Error with `strict: true`. With `strict` omitted, the Responses API silently degrades to non-strict. | 2026-12-11 |
| Anthropic strict (Structured Outputs, strict tools) | Adds `const`, restricted `allOf`, `default`, restricted-regex `pattern`, `uri`, `duration`/`email`/`hostname`/`ipv4`/`ipv6`/`uuid`, and optional properties. Caps: 20 strict tools, 24 optional, 16 unions, 180 s. | HTTP 400 with details on the raw API. SDK helpers strip and restate in `description`. | 2026-12-11 |
| Anthropic non-strict tool `input_schema` | Any JSON Schema, with no enforcement. | Not enforced, no error. | 2026-12-11 |
| Gemini structured output | Adds `additionalProperties` as a schema, `prefixItems`, `minimum`/`maximum`, `maxItems`, and recursion with a caveat. | Strips and ignores eight keywords silently. Returns 400 `INVALID_ARGUMENT` when too complex. Unknown keywords: UNVERIFIED. | 2026-12-11 |
| Gemini function declarations | `parameters` is an OpenAPI subset and `parametersJsonSchema` is JSON Schema. `default` is ignored. | Unknown JSON Schema keywords: UNVERIFIED. | 2026-12-11 |
| MCP 2026-07-28 (current) | No LLM subset. `structuredContent` may be any JSON value. `x-mcp-header` is reserved. No network `$ref` dereference. | An unresolved external `$ref` SHOULD be rejected. | 2026-12-11 |

Re-check every 90 days (next: 2027-03-11). Re-check at once when OpenAI, Anthropic or Google publish a new model family or API version, when the Anthropic example header moves past `2026-10-21`, or when MCP publishes a revision after 2026-07-28.

## Deterministic checks

The checks share one finding-line format: `JSCH-NN <SEV> <file>#<json-pointer>: <message>`. Exit 0 means clean, 1 means findings, 2 means usage. All checks live in `clijson-reference/checks/` and follow the topic map's conventions.

Shared conventions:
- **Scope.** A foreign schema gets INFO lines, never findings. A borrowed schema with a registry line is skipped as a whole.
- **Registry-dependent cells.** A cell that needs `kinds.toml`, `ratchet.toml` or `vocabulary.toml` prints `did-not-run: <RULE> (registry)` per FAM-GATE-02 when the registry is absent.
- **JUDGE rows** report `unverified: reading heuristic` and are excluded from DET pass rates.

### Schema lint (`schema_lint.py`, input: schema files plus `kinds.toml` and `vocabulary.toml`)

`kinds.toml` is the per-kind registry, and X18 keeps it separate from `vocabulary.toml`. Per kind it records:
- `kind`
- `source_format` (`json|toml|yaml`)
- `class` (`input-strict|input-fleet|lock|output|wire|public-wire|extensible`)
- `profile` (`wire|llm-portable`)
- `extension_slots` (JSON pointers)
- `additive_bumps` (true when the marker bumps on every additive change)
- `exempt` (rule IDs plus a cited decision)
- the `owner` prefix

`vocabulary.toml` carries four declarations that the critic pinned there: registry-required draft profiles (JSCH-01), YAML null pointers (JSCH-10), enum alias pairs (JSCH-24) and borrowed-schema lines (Scope).

- **JSCH-01.**
  - Algorithm: read the root `$schema` and require string equality with the 2020-12 URI.
  - Skip a schema whose registry-required draft `vocabulary.toml` records. If the same kind also has a 2020-12 primary, check the primary.
  - Finding: `JSCH-01 MUST g_hook.json#/$schema: draft-07 URI; use https://json-schema.org/draft/2020-12/schema`.
  - Known false positives: none once profiles are recorded.
- **JSCH-02.**
  - Algorithm: regex `^https://[^/#]+/schemas/([a-z0-9]+(-[a-z0-9]+)*)/v([1-9][0-9]*)\.json$`. Group 1 must equal the registry kind and must not match `-v[0-9]+$`. With no registry, group 1 must equal the lowercase hyphenated document name, and the line is INFO for a foreign schema. A missing `$id` is a finding.
  - Known false positives: borrowed schemas. Each is exempt by its registry line.
- **JSCH-08.**
  - Algorithm: walk every node that has `properties`, or that has `type:"object"` together with `required`. An `additionalProperties` value that is a schema (a declared map) always passes. A node with no `properties` is a map: skip it when it has `additionalProperties:true`, an `x-<owner>-opaque` marker, or no `patternProperties`. A node with `patternProperties` and no `properties` must carry `additionalProperties:false` in class `input-strict|lock|wire`, and is skipped in other classes.
    - Class `input-strict|lock|wire`: require `additionalProperties:false`, or `unevaluatedProperties:false` on the node or on its composing parent.
    - Class `output|input-fleet|extensible`: fail on `false` in either keyword. Exception: `output` and `wire` with `additive_bumps = true` and a non-empty `extension_slots` may close.
    - Class `public-wire`: a node at an `extension_slots` pointer must be open, and every other node must be closed.
  - Also emit a closed copy for the test-time sample check: set `additionalProperties:false` on every node without a map schema. Validate the captured samples (`output`) and the scaffolded or fixture configs (`input-fleet`, its typo lint profile) against the copy.
  - Known false positives: opaque publisher data (ocx `x-ocx-opaque`) is skipped. Held-out 2: the map clauses remove 113 false hits on 21 foreign schemas (35 `patternProperties`-only, 35 bare, 43 `additionalProperties:true`).
- **JSCH-09.**
  - Algorithm: for each `allOf` array, resolve each branch through local `$ref`. A branch with `additionalProperties:false` is a finding when another branch of the same `allOf` declares `properties` or a `$ref` that resolves to an object.
  - Known false positives: none known. Single-branch wrappers and `not: required` siblings no longer fire.
- **JSCH-10.**
  - Algorithm, TOML kinds: count nodes where `type` is a list containing `"null"`, where `anyOf`/`oneOf` has an arm equal to `{"type":"null"}` (ignoring annotations), or where `default` is `null`. Any count above zero is a finding.
  - Algorithm, YAML kinds: run the same count, but skip nodes at the pointers that `vocabulary.toml` lists.
  - Known false positives: none. JSON kinds that really write `null` (the index root's `deprecated_message`) are out of scope by `source_format`.
- **JSCH-11.**
  - Algorithm: collect `format` values only at schema positions. Do not descend into `properties` name maps: a property *named* `format` broke a naive `jq '..|.format'` on grim `settings` and ocx `reports`.
  - The allowed set is {date-time, date, time, duration, email, idn-email, hostname, idn-hostname, ipv4, ipv6, uri, uri-reference, iri, iri-reference, uuid, uri-template, json-pointer, relative-json-pointer, regex}, plus the OpenAPI formats {int32, int64, float, double}, minus the values the registry marks unsupported for the pinned validator. `uint*` and anything else is a finding, with the suggestion `minimum`/`maximum`.
  - Require a sibling `pattern` starting with `^` and ending with `$` only for formats on the registry's `safety` list.
  - Known false positives: none known.
- **JSCH-12.**
  - Algorithm, key walk: walk the object keys, excluding name maps (`properties`, `$defs`, `definitions`, `patternProperties`, `dependentSchemas`). A key outside the vocabulary of the declared `$schema` dialect, plus `deprecated`, `$defs`, `readOnly`, `writeOnly`, `examples` and `$comment` in draft-06 and draft-07, that does not match `^x-[a-z0-9]+(-|$)` is a finding. Draft-07 `definitions` and `dependencies` pass in a draft-07 schema. In draft-04 to draft-07, a `$ref` node with a non-annotation sibling, and `additionalItems` beside a non-array `items`, are findings.
  - Algorithm, compile: use the Ajv class of the declared dialect (`ajv-draft-04`, `Ajv` for draft-07, `Ajv2019`, `Ajv2020`) with `{strict:true, strictSchema:'log', strictTypes:false, strictRequired:false, strictTuples:false}`, `ajv-formats` added, `addKeyword` for each registered `x-<owner>` key and for `x-mcp-header`, and a logger that collects every message. On a thrown `unknown format "<f>"`, register `<f>` and recompile. Report the logged lines that begin `unknown keyword` and each registered format. Report a logged `additionalItems` or `$ref`-sibling line as the dialect-ignored-keyword finding. A throw for any other reason is `did-not-run: JSCH-12 (<message>)`.
  - Known false positives: OpenAPI-embedded schemas (`nullable`, `discriminator`). Exempt them by profile.
- **JSCH-14.**
  - Algorithm: count properties, plus `oneOf`/`anyOf` members that carry `const` or `enum`, that have a non-empty `description`. A flat `enum` counts through its property. A description on a `$ref` target counts for the property that references it.
  - Fail when the root lacks `title` or `description`, or when coverage falls below the value in `ratchet.toml`. A node with `markdownDescription` and no `description` counts as undescribed, and the finding names the pair.
  - Known false positives: vendored maps. Exempt them by registry entry.
- **JSCH-15 (SRF-03 run).**
  - Algorithm: match every `description` string against ``\[`[^`\]]*`\](?!\()|crate::|non_exhaustive|#\[(derive|serde|schemars)``. The SRF-01 token scanner from code-docs also runs on the same strings.
  - Known false positives: a schema that describes Rust tooling. Keep an allowlist per JSON pointer.
- **JSCH-18 (llm-portable walker).**
  - Start from the generated-schemas section 12 sketch (about 60 lines of Python, stdlib only), but invert it to an allowlist. At each schema position, any key outside {`type`, `properties`, `required`, `additionalProperties`, `items`, `enum`, `anyOf`, `$defs`, `$ref`, `title`, `description`, `minItems`, `format`} is a finding.
  - Further findings:
    - A `type` outside the six named types, or a `type` list.
    - `additionalProperties` other than `false`, or an object without it.
    - A property not in `required`.
    - External or recursive `$ref`.
    - `minItems` outside {0,1}.
    - `format` outside {date-time, date, time}.
    - `anyOf` beside `type` or `properties`.
    - A root that is not `type: object`, or a root `anyOf`.
    - An enum that collides when lowercased.
    - Depth above 10, more than 5000 properties, more than 1000 enum values in total, more than 250 values in one enum, or more than 120,000 characters across names and enum values.
  - Read the vendor limits from `profiles/llm-portable.toml`, so the numbers live in one place.
  - Known false positives: none. Every finding is a key or number the profile does not allow.
- **JSCH-21.** Retired. No check.
- **JSCH-24.**
  - Algorithm: for each `enum`, map each string member to `lower()` with `-`, `_` and spaces removed. Two members with the same image are a finding unless `vocabulary.toml` records the pair. Skip members whose image is empty, and compare those exactly (dependabot `separator: ["-","_","/"]`).
  - Known false positives: deliberate case-distinct values (compose SELinux `Z`/`z`). Record them as an alias pair.

### Schema diff (`schema_diff.py` plus the golden test)

- **JSCH-06.**
  - Inputs: the kind list (from `<tool> schema --help` possible values, or the generator registry when there is no CLI) and `golden/<kind>.json`.
  - Algorithm: regenerate each kind, convert CRLF to LF on both sides, then compare the remaining bytes, including the trailing newline. A golden test that calls `trim()` on either side is a finding. On a mismatch, print the first differing offset with 40 bytes of context. Fail on set inequality between kinds and goldens.
  - Optional history check: a changed golden in a commit whose subject lacks `schema` is a finding.
  - Known false positives: none after the CRLF conversion.
- **JSCH-03.**
  - Inputs: the schema at the last release tag and the schema at head.
  - Algorithm, bump: apply JDOC-EVO's classification table. Do not restate the table here; FAM-GATE compat-differs implements it. For classes `lock`, `output`, `wire` and `public-wire`, any change that classifies as breaking with an unchanged `$id` is a finding.
  - Algorithm, editor schemas: for classes `input-strict` and `input-fleet`, a breaking change may keep the URL. The root `$comment` must then contain `tool-releases: <range>` (pinned spelling), and the range must change in the same commit.
  - Algorithm, marker: when the root has a version property whose schema has `const` N (or a one-member `enum`, for a borrowed marker, taking its major component), that N must equal the `vN` in `$id`. For each checked-in instance file, read its marker M, validate it against `v<M>.json`, and require that file to be served. A file at an older supported major is not a finding.
  - Known false positives: a documented per-root version map (ocx `reports`, where roots version independently under `reports/v1.json`). Such a schema is exempt from the marker equality by a registry flag.
- **JSCH-18 equality.**
  - Algorithm: run the transform on `wire` and compare the bytes with the committed `llm-portable` copy. Also compare its `removed.json` with the committed one. A transform that removes a key without recording it fails its own golden.
  - For every entry in `removed.json`, its literal text (`minimum: 1`, or "at least 1") must appear in that property's `description`.

### Binary help walk and probes

- **JSCH-04.**
  - Algorithm: parse the `--kind` possible-values block of `<tool> schema --help`. For each kind:
    1. Run `schema --kind K --format json` and extract `$id`.
    2. Run `curl -sSL -o body -w '%{http_code} %{url_effective}'` on the `$id`.
    3. Require a final 200 and an empty diff between `jq -S . body` and `jq -S .` of the CLI output. When `url_effective` differs from `$id` and a registry line names the canonical host, pass. With no registry line, print `INFO JSCH-04 <id> -> <final host>` and pass on a final 200 with an equal body; a family schema with no registry line is a finding.
    4. Identity: extract the version token from `title` (`v?[0-9]+(\.[0-9]+)*`), from `$id` (`/v([0-9]+)\.json$`), from the served path, and from the marker's `const`. Their major components must be equal.
  - In addition, for every file in the build publish directory, the `$id` suffix must equal the file's relative path.
  - Report an offline run as `UNVERIFIED`, not as a pass.
  - Known false positives: CDN caching lag right after a release. Retry once.
- **JSCH-13.**
  - Algorithm: if the tool has a scaffolder (`<tool> init`), run it in a temp dir.
    - TOML: assert that line 1 starts with `#:schema `. Then prepend `"$schema" = "<id>"` and run the loader. A rejection means the MUST NOT clause applies. Acceptance with or without a warning means the SHOULD NOT clause applies. In both cases the scaffolded file must not contain the key.
    - JSON: inject a root `"$schema"`, run the loader or `validate`, and require exit 0. Also validate the injected file against the schema and require a pass.
  - Without a scaffolder, assert only that the tool's docs state the loader's reaction to a `$schema` key.
  - Known false positives: none known.
- **JSCH-19.**
  - Algorithm: speak MCP over stdio (`initialize`, `notifications/initialized`, `tools/list`), once read-only and once with the write flag. Sum the optional properties and the union-typed properties (a `type` list, including `["T","null"]`, or an `anyOf`) across the strict schemas. Print one line per vendor against that vendor's numbers from the profile file.
  - Staleness: any vendor `read_on` older than 90 days prints a warning. As a JUDGE supplement, ask: "does `read_on` predate the vendor's last changelog entry?"
  - Known false positives: tools whose call has side effects. Run only read-only tools unless a sandbox is given.
- **JSCH-23 (MCP half).**
  - Algorithm: from the same `tools/list`, any `$ref` in an `inputSchema` or `outputSchema` whose value is an absolute URI is a finding. A local `$ref` must resolve against the schema's own `$defs`.

### Static parse and grep

- **JSCH-05.**
  - Algorithm, part 1: grep the sources that publish schemas. Each hit is a finding. Allowlist test files.
    - `schema_for!(` and `schemars::schema_for`.
    - `SchemaSettings::draft07(`.
    - `into_root_schema_for` in a function whose settings chain lacks `draft2020_12()` and one of `for_serialize()`/`for_deserialize()`.
    - `model_json_schema\(\)` without `mode=`.
    - `toJSONSchema\(` without both `io` and `target`.
  - Algorithm, part 2: list `**/*.schema.json` and the publish directory. A file with no generator call site must appear in `HANDWRITTEN_SCHEMAS`, with a reason and a fixture directory (this links to JSCH-07).
  - Known false positives: `schema_for!` used in a test only.
- **JSCH-25.**
  - Algorithm: in sources that import an OpenAI client, find dict or object literals with `"type": "function"` that carry `parameters`, and `response_format`/`text.format` objects with `"type": "json_schema"`. Each one without `strict: true` is a finding.
  - Known false positives: a deliberately non-strict call (a fine-tuned model that rejects constraints). Allowlist it with a reason.

### JSON sample validation

- **JSCH-07.**
  - Algorithm: use `check-jsonschema --schemafile S` (or `ajv validate` with the dialect-matched class). Every `valid/*` must pass. Every `invalid/*` must fail, and its first error's `(keyword, instancePath)` must equal its line in `expected-reasons.txt`. Stale entries fail in both directions. For the agreement test, run the real loader on the same fixtures and compare accept/reject pairs against `KNOWN_DISAGREEMENTS`.
  - Known false positives: validators differ on error ordering. Compare the set of errors, not the first error, when a validator does not sort them.
- **JSCH-17.**
  - Algorithm, root examples: validate each root `examples` entry against the schema with `examples` stripped.
  - Algorithm, per-node values: compile the schema once with `strict:false` and `validateFormats:false`, with `default` and `examples` stripped at schema positions. For every node with `default`, `const` or `examples`, validate each value against `<root>#<json-pointer>` (a `const` is checked against its siblings). A schema that does not compile for a `$ref` reason is `did-not-run: JSCH-17 (JSCH-23)`.
  - Algorithm, required examples: find properties with a `pattern`, with `format` in {date-time, duration, uri, uuid}, or with a name matching `(_id|_at|_ms|_bytes|_url|digest)$`. Each needs at least one valid `examples` entry. This check prints INFO for a foreign schema and fails only a family schema.
  - Known false positives: generated output kinds whose roots are unions of 60+ report types. Require root examples per `$defs` root wrapper instead.
- **JSCH-22.**
  - Algorithm: compile with the dialect-matched validator and `strict:false`. Replace each unresolvable `$ref` by `{}` and print `stubbed N refs`. Then validate the three instances `null`, `"x"` and `{"zz":1}` against the root. If all three pass, it is a finding. A root with `$comment` naming entry pointers is exempt only when each named pointer resolves and passes the same probe.
  - Known false positives: a root that deliberately accepts any value (a "free-form JSON" schema) is recorded in `exempt`.
- **JSCH-23 (file half).**
  - Algorithm: resolve every `$ref` against the schema's `$id` base with no network resolver. A local pointer must resolve. A relative non-fragment reference (`eslintrc.json`) is a finding unless the build output bundles it. An absolute URI is fetched with `curl -sSL` and must answer a final 200. An absolute URI whose path contains a `main`, `master`, `HEAD` or `latest` segment is a finding. Report an offline run as `UNVERIFIED`.
  - Known false positives: CDN lag. Retry once.

## Applied to the fleet

Legend: **pass** means the tool already satisfies the rule; **VIOLATES** means the rule is broken today; **new** means a new commitment; n/a means not applicable; "not measured" means no wave-2 probe ran.

| Rule | ocx (12 schemas, schemars) | grim (7 kinds, schemars) | index / indexbot / catalog / website / conventions (handwritten) | Catalog check scripts (argparse) |
|---|---|---|---|---|
| JSCH-01 | pass 12/12 | pass 7/7 | pass 11/11 | new: the finding-record schema that JDOC-SHAPE asks for |
| JSCH-02 | **VIOLATES** 2: `config-v2/v1.json` and `patch-v2/v1.json` carry the version in the kind name. Golden `cli-schema.json` has `$id` `cli/v1.json` (kind and file disagree); `cli.json` has no `$id`. The remaining 10 pass. | **VIOLATES** 7/7: `https://grimoire.rs/schemas/{grimoire-config,grimoire-lock,grim-hook,...}.schema.json`, unversioned, with mixed `grimoire-`/`grim-` prefixes (schema.rs:229-494) | **VIOLATES**: index uses singular `/schema/` and is unversioned; the catalog `$id` is an unpinned jsdelivr path; indexbot uses `-v1.schema.json`; nav and legacy have no `$id` | new |
| JSCH-03 | pass in mechanism (ledger with 78 breaks, per-root `const`). new: the input kinds (`config`, `project`) owe a `tool-releases:` range in `$comment`. | **VIOLATES** for the `lock` kind: the URL cannot express a break. new: the input kinds owe the `$comment` range. | **VIOLATES** where unversioned and not an input class | n/a |
| JSCH-04 | unverified: `ocx.sh` was unreachable from this host (TLS). The local stale `vendor-manifest/v2.json` with a v1 `$id` is gitignored build output. Identity agreement not measured. | **VIOLATES**: `grim-hook.schema.json` returns 404. HEAD `d92cbe45` `taskfiles/schema.taskfile.yml:23-36` hand-lists 6 outputs for 7 kinds. Identity agreement is vacuous until JSCH-02 adds a version token. | not measured | n/a |
| JSCH-05 | pass: names `draft2020_12()`, `Shape::Deserialized`/`Serialized` split | **VIOLATES**: `schemars::schema_for!` at `src/command/schema.rs:134-155`, `$schema` overwritten afterwards in `decorate` | n/a. They are handwritten with no type, except the catalog (hand-rolled TS loader) and indexbot (dataclasses), which have types but no generator. | new: stdlib-only scripts have no generator, so JSCH-07 applies |
| JSCH-06 | pass: 13 goldens, `tests/golden_schemas.rs` | **VIOLATES**: goldens for 4 of 7 (config, publish and mcp have assertions only); `schemars = "1"` resolves at `cargo update` | n/a | n/a |
| JSCH-07 | n/a | n/a | index pass (14 valid / 38 invalid fixtures with reasons); catalog pass (agreement test, 4 listed disagreements); indexbot partial (`check-jsonschema` in dev deps); **VIOLATES**: nav, legacy, glossary and drift have 0 tests | new: required for the finding-record schema |
| JSCH-08 | pass: outputs open (IC-18, 2% of objects closed), `project`/`project-lock` closed and strict. ocx `config.toml` has a tolerant reader, so its kind is `input-fleet` and stays open (golden closure not re-measured). | partial: TOML inputs closed (79%). `hook` has 22/23 objects open while siblings are closed. Whether it is `input-strict` (a violation) or `input-fleet` depends on the unverified `hook.toml` reader strictness. | index root pass (`wire`: closed writer schema, tolerant Rust reader, the reference pattern) | n/a |
| JSCH-09 | pass (0 traps, measured) | pass (0) | not measured | n/a |
| JSCH-10 | **VIOLATES**: 164 null-union nodes in TOML kinds (config 67, config-v2 69, project 16). Reports have 0 via `reports::normalize`. `default: null` not measured. | **VIOLATES**: 98 (105 with `mod`) | n/a (JSON; the index root's nulls are real) | n/a |
| JSCH-11 | **VIOLATES**: 66 `uint*` in reports (the 3 `int32` are now allowed), and more in config, lock, metadata and patch goldens | **VIOLATES**: `uint8/16/32/64` in config, hook, lock, mcp and publish (8), plus `format: uint` on `grim_search.limit`/`offset` | pass (`uri`, `date-time` only) | n/a |
| JSCH-12 | pass (`x-ocx-enum`, `x-ocx-unknown-variant`, `x-ocx-opaque`). The dialect-matched Ajv compile is still untested. | pass (no extensions) | pass | n/a |
| JSCH-13 | pass: `ocx init` scaffolds `#:schema`; the loader rejects the key (exit 78), so the MUST NOT clause applies | pass: `grim init` scaffolds `#:schema`; the loader rejects the key, so the MUST NOT clause applies | catalog: consumers write `$schema` as a relative `./node_modules/...` path. Acceptance by the schema was not measured. | n/a |
| JSCH-14 | 91.6% (ratchet via lints L08/C01) | 85.5% excluding settings (settings is a vendored map and exempt) | **VIOLATES**: nav 8/43, legacy 0/7, drift 0/13, index root 20/31, catalog 26/55 | new |
| JSCH-15 (SRF-03) | pass (1 hit in 3322 with the wave-1 regex) | **VIOLATES**: 28/279, 3/38 in MCP `inputSchema`s (wave-1 regex; re-measure with the SRF-03 run) | not measured | n/a |
| JSCH-17 | **VIOLATES**: 0 examples. `default`/`const` self-validation not measured. | **VIOLATES**: 0 examples | 7, all in index-policy | new |
| JSCH-18/19 | n/a (no LLM-facing schema) | **VIOLATES**: 4 tools pass 0/4 strict checks (open roots, optional parameters, `oneOf` of `const` arms in `ArtifactKind`, `minimum`, `format: uint`); 21 union-typed parameters against a cap of 16 (0.16.0; 0.17.x not re-measured) | n/a | n/a |
| JSCH-22 | not measured | not measured | not measured | new: the finding-record schema has a constraining root |
| JSCH-23 | not measured | not measured (MCP schemas use local `$defs` only, per the 0.16.0 walk) | not measured | new |
| JSCH-24 | not measured | not measured | not measured | new |
| JSCH-25 | n/a (no OpenAI tool definitions) | n/a (an MCP server, not an OpenAI tool definition) | n/a | n/a |

New commitments for the catalog itself:
- `schema_lint.py` and `schema_diff.py` are built to the spec above.
- The JDOC-SHAPE finding record that the 14 JSON-emitting scripts will adopt is published under JSCH-01/02/07/14/17/22 before the skills ship. It is handwritten, because the scripts are stdlib-only, so JSCH-07's fixtures are mandatory.
- ocx is the reference for JSCH-05/06/08/12. The index is the reference for JSCH-07 and for the `wire` split (writer closed, reader tolerant).

## AI-agent failure modes

The list is ranked by how often each class bites in fleet and held-out evidence.

1. **Generator default trusted (class: inherited defaults).**
   - Symptoms: `Option<T>` ships a null union into a TOML schema; the post-pass strips the arm but leaves `default: null`; every parameter becomes optional; the whole doc comment becomes the model-visible description. Measured at 274 null nodes in the fleet, 22 optional MCP params and 28 leaky descriptions. codex left 49 invalid defaults.
   - Caught by: JSCH-10, JSCH-17, JSCH-19, and SRF-03 through JSCH-15.
2. **Training-era vocabulary (class: stale idiom).**
   - Symptoms: `format: uint32`, an invented `format: "semver"`, a draft-07 `$schema` in a schema that no registry requires, bare `enumDescriptions` or `markdownDescription`, `definitions` in a 2020-12 schema. The `format` symptom alone is 80+ fleet occurrences and 150+ in held-out schemas.
   - Caught by: JSCH-11, JSCH-01, JSCH-12.
3. **Published schema reused for an LLM (class: wrong consumer profile).**
   - Symptoms: the `wire` schema is passed to strict structured outputs or strict tools. OpenAI and Gemini answer 200, so the agent concludes the schema is portable; Anthropic then returns 400, Gemini silently drops `minLength`, and an OpenAI call with `strict` omitted silently degrades. `minimum` is assumed to be enforced. A map under `additionalProperties:false` returns `{}`. A `const` discriminator is copied from Anthropic docs. Enum casing drifts (`"Skill"`).
   - Caught by: the JSCH-18 allowlist walker, the JSCH-19 counter and staleness date, JSCH-25, and UX-AGENT-15's server-side error.
4. **Identity reconstructed instead of read (class: guessed URL).**
   - Symptoms: an unversioned or repo-URL `$id`; a URL guessed from `--kind` (grim `grim-config.schema.json` is 404); a new kind added without publishing it; a `$id` curled from memory; a stale gitignored build output found by grep and trusted; `title`, `$id` and path naming three revisions.
   - Caught by: JSCH-02, JSCH-04.
5. **Golden treated as a flaky fixture (class: silent contract change).**
   - Symptoms: the golden is regenerated to turn CI green without naming the change; a generator bump lands inside an unrelated commit; a breaking change reuses the URL; an old lock file is "fixed" to match the newest `$id` when the marker should select the schema.
   - Caught by: JSCH-06, JSCH-03.
6. **Closure misapplied (class: "strict looks tidy").**
   - Symptoms: `additionalProperties:false` on every output object (every new field breaks validating consumers), inside an `allOf` branch beside a property-bearing sibling (every instance fails), or on an editor schema read by several tool versions; strict-input schemas left open while the reader is strict.
   - Caught by: JSCH-08, JSCH-09.
7. **Hand-written schema beside an existing type (class: second source of truth).**
   - Symptoms: the agent copies an adjacent `*.schema.json` instead of deriving it from the type, never runs the examples, and writes invalid fixtures that fail for an unrelated reason.
   - Caught by: JSCH-05, JSCH-07, JSCH-17.
8. **Schema that cannot fail (class: schema self-inconsistency).**
   - Symptoms: a definitions-only file used as `--schemafile`, so every instance passes; a `$ref` that resolves only inside the publisher's registry; two enum members that differ only in `-` versus `_`; a `default` that its own node rejects.
   - Caught by: JSCH-22, JSCH-23, JSCH-24, JSCH-17.
9. **Schema bound as data (class: binding confusion).**
   - Symptoms: a `"$schema"` key written into TOML to get editor support, which bricks a strict reader (grim, ocx, ruff). A JSON config schema closed without listing `$schema`.
   - Caught by: JSCH-13.
10. **Format trusted as validation (class: annotation mistaken for assertion).**
    - Symptoms: an agent concludes that an `email` or `uri-reference` is valid because the validator passed, or relies on `uint32` as a bound.
    - Caught by: JSCH-11 (the `pattern` backing for `safety` formats). On the caller side, disagreement between `check-jsonschema` and a dialect-matched Ajv strict compile on the same instance is the signal.

## Open questions

Human decisions:
- **grim report schemas.** grim has 0 of 31 `--format json` reports with a schema, under a documented additive-only, unversioned doctrine. Should grim publish output schemas (JSCH-05/06/08 would then apply), or is the decision recorded as a JSCH exemption? This is coupled to the JDOC-EVO "may a tool stay unversioned" decision.
- **grim `$id` migration.** Moving 7 URLs to `/schemas/<kind>/v1.json` breaks every scaffolded `#:schema` line in user repos. Under JSCH-03 the input kinds then keep that URL across breaks, with a `tool-releases:` range. Should the old URLs stay served as `$ref` aliases (SchemaStore's rename practice), and for how long?
- **ocx `config-v2`/`patch-v2`.** JSCH-03 now lets an input-class schema keep its URL across a break. Should the two kinds fold back into `config/v1.json` and `patch/v1.json`, with a release-range `$comment` and aliases from the old URLs, or be pinned as an exemption? Do both generations still load side by side, which would be the one argument for separate kinds?
- **A parameter with no natural sentinel.** X19 settled that `llm-portable` expresses "unset" by a documented sentinel. Anthropic and Gemini accept optional properties, and only OpenAI strict demands all-required. Should the house add a vendor-specific `llm-anthropic` profile (optional allowed, no null unions, within the cap of 24) for such parameters, or require the API to be redesigned?

Areas needing another research round:
- **JSCH / schema self-consistency (convergence class 20).** Run JSCH-17's default and const validation, the JSCH-22 vacuity probe, JSCH-23's offline resolution, JSCH-24 and JSCH-04's identity agreement over the fleet's generated schemas and at least ten SchemaStore and standards schemas not used in the held-out round. The program has not converged until a fresh held-out round adds no failure class and no MUST.
- **JSCH / grim MCP re-measure.** Re-run the JSCH-18/19 walk on grim 0.17.x `tools/list`. The 0.16.0 numbers are the only measurement.
- **JSCH / schemars serialize contract.** Does `SchemaSettings::for_serialize()` alone drop nulls from `skip_serializing_if` fields? If so, ocx's `reports::normalize` and the JSCH-10 post-pass simplify. Verify with a golden diff.
- **JSCH / validator behaviour on the fleet.** The held-out round fixed the Ajv invocation (dialect-matched, ajv-formats, `strictTypes`/`strictRequired` off). How many JSCH-12 findings does that compile produce on ocx and grim?
- **Dated-facts watch.** A JSON Schema "stable" release (validating `format` by default, disallowing unknown keywords) was announced in January 2025 and has not shipped as of 2026-12-11. Re-check before each refresh; a release adds a new `$schema` URI and does not invalidate 2020-12. The vendor table is due for its 90-day re-read on 2027-03-11 (JSCH-19).

## Sub-artifacts

- [dialect-identity-and-closure.md](jsonspec-schema-authoring/dialect-identity-and-closure.md): covers the dialect pin, `$id` grammar and bumps, closure per class, `unevaluatedProperties`, `format` policy, the `x-` prefix, the `$schema` key probe in TOML configs, the publishing probe (grim hook 404) and the lint toolbox.
- [generated-schemas-and-llm-subsets.md](jsonspec-schema-authoring/generated-schemas-and-llm-subsets.md): covers generate versus hand-write, schemars 1.x behaviour and pin, serialize/deserialize contracts, null unions in TOML schemas, regenerate-and-diff, description coverage and leakage, examples, the wave-1 OpenAI and Anthropic subsets, the grim MCP walk, MCP `outputSchema`, and the `wire`/`llm-portable` walker.
- [followup-llm-schema-subsets.md](jsonspec-schema-authoring/followup-llm-schema-subsets.md) (wave 2): covers the OpenAI, Anthropic and Gemini subsets read from primary pages, MCP 2026-07-28, the three-vendor intersection, the per-vendor deviation table, and candidates N1 to N5.
- [clijson-heldout/json-schemas.md](clijson-heldout/json-schemas.md) (wave 2): covers the JSCH rows applied to 18 foreign schemas, with the false positives, unclear rows, new failure classes and dead checks that this revision applies.

## Key sources

- https://json-schema.org/draft/2020-12/json-schema-core: `$schema`, `$id` (no fragment), `$ref`, `unevaluatedProperties` (section 11.3), and unknown keywords.
- https://json-schema.org/draft/2020-12/json-schema-validation: `format` as an annotation by default, and `examples`, `default` and `description` semantics.
- https://json-schema.org/blog/posts/stable-json-schema (2025-01-13): the `x-` convention, the plan to disallow unknown keywords, and the planned direction to validate `format` by default.
- https://json-schema.org/blog/posts/gsoc26-format-test-suite (2026-08-24): 270 `format` findings across 29 validators.
- https://json-schema.org/understanding-json-schema/reference/object: the trap of `additionalProperties` versus `allOf`.
- https://raw.githubusercontent.com/SchemaStore/schemastore/master/CONTRIBUTING.md: the draft-07 requirement there, the advice not to close blindly, and the rename practice.
- https://ajv.js.org/strict-mode.html: unknown keywords and formats fail compilation, `strictTypes`/`strictRequired`, and `addKeyword`.
- https://raw.githubusercontent.com/GREsau/schemars/master/CHANGELOG.md: the always-null change (alpha.18), the removal of `option_nullable` (rc.2), and output changes from 1.0.2 to 1.2.3.
- https://docs.rs/schemars/1.2.3/schemars/generate/struct.SchemaSettings.html: `draft2020_12()`, `draft07()`, `for_serialize()`, `contract`.
- https://pydantic.dev/docs/validation/latest/concepts/json_schema/ and https://zod.dev/json-schema: the validation/serialization and `io` splits.
- https://platform.claude.com/docs/en/build-with-claude/structured-outputs: the Anthropic subset, 400 on unsupported constraints, the 20/24/16 caps, type-array nulls counted as unions, and enum casing (example header `anthropic-version: 2026-10-21`, read 2026-12-11).
- https://developers.openai.com/api/docs/guides/structured-outputs and https://developers.openai.com/api/docs/guides/function-calling: the OpenAI subset (constraints supported except on fine-tuned models, every property required in strict mode, null-union optional, 5000/10/1000/120,000 limits, root `anyOf` rejected, silent non-strict fallback when `strict` is omitted).
- https://ai.google.dev/gemini-api/docs/structured-output and https://ai.google.dev/gemini-api/docs/function-calling: the Gemini subset, the eight silently stripped keywords, and `parametersJsonSchema`.
- https://modelcontextprotocol.io/specification/2026-07-28/server/tools and https://modelcontextprotocol.io/specification/2026-07-28/basic: the current MCP revision, `structuredContent` as any JSON value, `x-mcp-header`, and no network `$ref` dereference.

## Revision log

- 2026-12-11, Scope paragraph (G1): added. Family tools are bound, foreign schemas get INFO, and borrowed schemas are exempt as a whole by one registry line.
- 2026-12-11, JSCH-01: added the SCH FP1 registry-draft exception, recorded in `vocabulary.toml`. The probe skips recorded profiles. Reason: ruff and uv publish draft-07 for SchemaStore on purpose.
- 2026-12-11, JSCH-02: scoped to adopter-published schemas, with borrowed schemas exempt (SCH FP2), and added the no-registry kind fallback (SCH U3). The check prints `did-not-run` without a registry (SCH D8).
- 2026-12-11, JSCH-03, Verdict 3: the last clause was replaced by the X9 marker-selects-schema text. Added the SCH FP3 editor-schema clause, with the pinned `tool-releases:` `$comment` spelling. Deleted the `ocx.lock` example from the rule and the fleet table. Reason: `lock.rs` reads V3 and V4 by design.
- 2026-12-11, JSCH-04: MUST to SHOULD (MUST budget). The probe uses `curl -sSL` and a canonical-host registry line (SCH U17, D2), and the rule adds identity-token agreement (SCH new class 6).
- 2026-12-11, JSCH-05: MUST to SHOULD (MUST budget). The grep gains `SchemaSettings::draft07(` and the `into_root_schema_for` chain check (SCH D7).
- 2026-12-11, JSCH-07: MUST to SHOULD (MUST budget).
- 2026-12-11, JSCH-08, Verdict 4: split `input` into `input-strict` and `input-fleet` (SCH FP4), added the `public-wire` class (SCH U1), and added the additive-bump plus extension-slot exception (SCH FP5). The row now owns JDOC-EVO-15's closure rule (D14). `kinds.toml` gains `extension_slots` and `additive_bumps`.
- 2026-12-11, JSCH-09: the finding fires only when a sibling branch contributes properties (SCH FP6, D4). Reason: 63 of 63 wave-1 hits were harmless.
- 2026-12-11, JSCH-10, Verdict 6: TOML only, YAML null only at listed pointers, and the post-pass strips `default: null` (SCH FP7, new class 1).
- 2026-12-11, JSCH-11, Verdict 7: MUST to SHOULD (MUST budget). Enforced OpenAPI numeric formats are allowed, the `pattern` backing applies to the registry `safety` list only, and values the validator cannot compile are marked unsupported (SCH FP8 a to c).
- 2026-12-11, JSCH-12: the prefix regex is `^x-[a-z0-9]+(-|$)` against the declared dialect's vocabulary (SCH U7), and the Ajv invocation is dialect-matched with ajv-formats and lax sub-flags (SCH U8, D1). `x-mcp-header` is registered (followup).
- 2026-12-11, JSCH-13, Verdict 9: MUST to SHOULD (MUST budget). The FP9 text adds MUST NOT where the loader rejects the key and SHOULD NOT where it ignores it. The U9 text means a tool without a scaffolder gets a documentation check (SCH D6).
- 2026-12-11, JSCH-14: arms are `oneOf`/`anyOf` members carrying `const` or `enum`, and a flat `enum` is described by its property (SCH U10).
- 2026-12-11, JSCH-15: now a pointer to code-docs SRF-03 (S37), with the SCH D3 regex. It no longer counts as a JSCH rule.
- 2026-12-11, JSCH-16: the read includes the node's `default`, `minimum`, `maximum`, `format` and `enum` keywords (SCH U11), and the row reports `unverified: reading heuristic` (SCH D9).
- 2026-12-11, JSCH-17: extended to `default` and `const` self-validation (SCH new class 1).
- 2026-12-11, JSCH-18, Verdict 8: added the N1 keyword allowlist, the N4 `removed.json` record, the one-element-`enum` rule (X10), root object with no root `anyOf`, stripping of `$schema`/`$id`/`$comment`/`examples`/`default`, OpenAI's size limits as the floor, a three-format list, and the sentinel-to-absence mapping (X19). The rationale is corrected: Anthropic rejects constraints (400) rather than stripping them, and only OpenAI demands all-required (followup).
- 2026-12-11, JSCH-19: the era note now reads "as read 2026-12-11", type-array nulls count as unions, the counter is per vendor, and the rule adds a `read_on` date with a 90-day re-check (followup N5). The vendor deviation table is added as a subsection.
- 2026-12-11, JSCH-20: retired. UX-AGENT-20/21 own it (S14), and the MCP 2026-07-28 facts are routed there.
- 2026-12-11, JSCH-21: retired as generic practice that contradicted JSCH-18 (X10, MUST budget section 5).
- 2026-12-11, JSCH-22 (new, MUST): a published root constrains the instance (SCH new class 2).
- 2026-12-11, JSCH-23 (new, SHOULD): every `$ref` resolves without a private resolver, and MCP schemas carry no absolute-URI `$ref` (SCH new class 3, absorbs followup N3 per D24).
- 2026-12-11, JSCH-24 (new, SHOULD): no enum members equal after normalisation without a recorded alias (SCH new class 5).
- 2026-12-11, JSCH-25 (new, SHOULD): set `strict: true` explicitly for OpenAI (followup N2).
- 2026-12-11, Verdict 11 and 12: added schema self-consistency and the documented vendor/MCP gaps.
- 2026-12-11, Open questions: removed the "LLM vendor subsets" research item (answered by the followup; residual unknowns moved to Verdict 12). Narrowed the sentinel question to the no-sentinel case (X19 settled the mechanism). Narrowed the validator item to the fleet count, and dropped the sourcemeta exit-code part with JSCH-21. Added self-consistency (convergence item 3) and the grim 0.17.x re-measure.
- 2026-12-11, Deterministic checks: every DET probe was re-specified to match the revised rules. Added the shared scope, `did-not-run` and JUDGE conventions (SCH D8, D9), and probes for JSCH-22 to 25 and the JSCH-17 extension.
- 2026-12-11, Applied to the fleet: the JSCH-11 ocx count drops from 69 to 66 (`int32` is allowed). JSCH-13 states which clause applies. The JSCH-20 row was removed, and rows were added for JSCH-22 to 25.
- 2026-12-11, AI-agent failure modes: added the self-consistency class, and folded the silent-degrade and `const` symptoms into the LLM class.
- 2026-12-11, frontmatter: the followup, the conflicts file and the held-out schema report were added to `consolidates`, and `revised` was set.
- 2026-12-11 held-out 2: JSCH-04: a foreign redirect with no registry line is INFO and passes on 200 with an equal body. Why: SCH-2 U3.
- 2026-12-11 held-out 2: JSCH-06: compare after CRLF-to-LF; a `trim()` is a finding. Why: SCH-2 U4.
- 2026-12-11 held-out 2: JSCH-08: maps without `properties` skipped unless `patternProperties` in a closed class; one-service readers are `input-strict`. Why: SCH-2 FP1 (MUST false positive), U1, U5.
- 2026-12-11 held-out 2: JSCH-12: key walk accepts draft-06/07 metadata keywords; compile uses `strictSchema:'log'` with a register-and-retry loop; `$ref` siblings and stray `additionalItems` in draft-04 to 07 are findings. Why: SCH-2 U2, D1, SCH-2 class 1 (accepted as an instance of class 14).
- 2026-12-11 held-out 2: JSCH-14: `markdownDescription` without `description` counts as undescribed. Why: SCH-2 U9.
- 2026-12-11 held-out 2: JSCH-17: per-node values compile with `strict:false` and validate by pointer; required examples are INFO on foreign schemas. Why: SCH-2 D2, U8.
- 2026-12-11 held-out 2: JSCH-22: compile with `strict:false` and stub unresolvable refs. Why: SCH-2 D3.
- 2026-12-11 held-out 2: JSCH-23: an absolute `$ref` names a tag or version, never a moving branch. Why: SCH-2 U10.
- 2026-12-11 held-out 2: JSCH-24: members whose normalised form is empty compare exactly. Why: SCH-2 U6.
