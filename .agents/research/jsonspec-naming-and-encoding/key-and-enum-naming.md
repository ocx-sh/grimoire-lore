---
title: JSON key, enum and discriminator naming grammar
topic: How are JSON keys, enum values and scalar values spelled so every document in a tool family reads the same way to an agent? (this file: the grammar of names - keys, enum values, discriminators, collections, booleans)
agent: sonnet research subagent (clijson program)
model: sonnet
date_researched: 2026-12-11
sources_count: 14
scope: |
  Covers key case and charset, enum value case, discriminator keys, collection naming (arrays vs maps), boolean naming, borrowed-vocabulary exemptions, and fleet measurements (ocx, grim, catalog).
  Does NOT cover which word names which concept (FAM-VOC), nor timestamps/durations/big integers/digests/paths encoding beyond one-line pointers (sibling topics).
  The Google JSON Style Guide could not be fetched (both published URLs returned HTTP 404 on 2026-12-11); it is NOT cited. AIP-140 is the Google evidence used instead.
---

# JSON key, enum and discriminator naming grammar

## Table of contents
1. Summary
2. Findings
   1. What the standards say (case split)
   2. Fleet census (measured 2026-12-11)
   3. Key charset and regex
   4. Borrowed vocabularies and exemptions
   5. Enum value case
   6. Discriminators and unions
   7. Collections: plural names, arrays vs maps
   8. Booleans and the third-state test
   9. Escaping, duplicates, dotted keys
   10. Tooling (serde, schemars, buf)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- Pick ONE key case per tool family; the field's standards split is real (snake: Zalando, AIP-140 proto; camel: Azure, Kubernetes, protobuf JSON mapping). The catalog default: `snake_case` keys, regex `^[a-z][a-z0-9]*(_[a-z0-9]+)*$`.
- Enum values use the SAME case as keys in the family default (snake_case); never PascalCase or UPPER_SNAKE in a snake_case family.
- Kebab-case JSON values (`not-found`) are the fleet's outlier: grim uses them on 24 enums while ocx uses snake on 67/67. Migrate grim's `code`/`reason` slugs, or declare the divergence in a machine-readable exemption. Never leave it undeclared.
- Case of a document is a property of the document family, not of the tool: on-disk TOML configs may be kebab (ocx.toml) while emitted JSON stays snake. Declare per family.
- Borrowed vocabularies (OCI `os.features`, OTel/ECS `process.working_directory`, vendored client keys) are spelled as the source spells them, and every such key is listed in an exemption ledger with the source named.
- Every union carries a string discriminator, always present, named `type` (family default), values in enum case. Never `untagged` in an emitted document.
- Discriminator key must be ONE name family-wide. Fleet today: `type` (ocx, 15 unions), `action`/`event`/`kind` (grim). `kind` is reserved for "category of thing", not variant tag, unless the family picks it (Azure picks `kind`).
- Arrays are plural nouns (`items`, `platforms`). Past-participle state names (`added`, `removed`, `skipped`) are accepted as arrays ONLY when they sit inside a result object that gives the verb context; measured: 34 of 103 ocx array keys are non-plural, nearly all participles.
- Dictionary-or-record heuristic: if keys are data (user-chosen, open set), use an object map; if keys are schema (closed, known at design time) use a record; if each entry needs more than a value or has an identity key, use an array of objects with an explicit `name`/`id` field.
- Booleans are adjective/past-participle predicates without `is_` (`dirty`, `signed`, `truncated`). Measured: ocx 40 boolean keys, 0 `is_/has_`. Never negative names except mirrored flag state (`no_verify`).
- Third-state test: a boolean becomes a string enum if any answer to "can it be neither yes nor no, or yes in two ways?" is yes. Kubernetes and Zalando both say this.
- Never emit `null` for a boolean; never use `null` as a third state (Zalando 122).
- Keys never contain `.`, `/`, `~`, space, uppercase or hyphens in the family-default grammar (RFC 6901 escaping and `jq` ergonomics).
- Keys that are data (map keys) are exempt from the key regex but must be documented as `patternProperties`/`propertyNames` in the schema.
- Pair the rule with a lint: ocx already ships one (L06 snake keys, exemptions.toml); lift that, do not reinvent.

## Findings

### 1. What the standards say (case split)
| Source | Key case | Enum value case | Discriminator | Booleans |
|---|---|---|---|---|
| [Zalando rules 118, 240, 120, 122](https://opensource.zalando.com/restful-api-guidelines/) | `snake_case`, regex `^[a-z_][a-z_0-9]*$` (MUST) | `UPPER_SNAKE_CASE` (SHOULD) | none | never null; use enum for third state |
| [AIP-140](https://google.aip.dev/140) | `lower_snake_case` (protobuf); no leading digit word, no adjacent underscores | n/a (AIP-126 not fetched) | n/a | omit `is_` prefix (`disabled`); plural for repeated |
| [Azure guidelines vNext](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md) | camelCase, acronyms not upper-cased | extensible enums (`x-ms-enum`, `modelAsString: true`) | `kind`, extensible enum | lowercase `true`/`false` |
| [Kubernetes API conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md) | lowerCamelCase (by example) | CamelCase with initial upper; acronyms fully upper (`ClientIP`) | not covered | "Think twice about bool fields" |
| [protobuf JSON mapping](https://protobuf.dev/programming-guides/json/) | proto snake -> lowerCamelCase `json_name`; parsers accept both | name string; parsers accept int too | `"@type"` for Any | n/a |
| [JSON:API 1.1](https://jsonapi.org/format/#document-member-names) | unspecified; `[a-zA-Z0-9]` plus inner `-` `_` | n/a | n/a | n/a |

Takeaway: no universal standard. Choose by consumer ecosystem (Go/K8s tooling: camel; Python/shell/`jq` pipelines: snake). The catalog fleet is Rust+Python+shell, 1393/1395 snake already, so snake wins on cost, not on principle.

Incorrect (mixed in one document): `{"schemaVersion":1,"created_at":"..."}`. Correct: `{"schema_version":1,"created_at":"..."}`.

### 2. Fleet census (measured 2026-12-11)
Measured with a key walk over `website/src/public/schemas/reports/v1.json` (ocx) and `grep -rhn 'rename_all *= *"'`, plus the audits in `.agents/research/clijson-audit/`.
| Surface | Result | Note |
|---|---|---|
| ocx reports | 423 distinct key names; only 2 fail `^[a-z][a-z0-9]*(_[a-z0-9]+)*$`: `os.version`, `os.features` | OCI image-spec keys, exempted L06 in `crates/ocx_schema/contract/exemptions.toml` |
| ocx execution-record | 13 camel, 1 snake | deliberate: ECS/OTel/in-toto names; `rename_all` would rewrite `process.working_directory` |
| ocx.toml vs config.toml | kebab (`lazy-mode`, `no-patches`) vs snake | on-disk TOML, not emitted JSON |
| catalog.config.json | 14 camel (`siteUrl`, `publicDir`) | web tooling convention |
| index, indexbot | snake plus OCI `schemaVersion`, `mediaType` | borrowed OCI |
| grim reports | all snake | |
| grim settings | 160 camel, 64 snake, 2 kebab | vendored client keys; do not lint |
| serde `rename_all` | ocx 100 snake, 13 lowercase, 2 camel; grim 28 lowercase, 17 kebab | |
| Enum values | ocx 67/67 snake; grim 14 `lowercase` + 10 `kebab-case` (0 snake) | grim reason: `crates .../artifact_status.rs:18-25` - kebab chosen so `NotArmed` serializes `not-armed`, matching `Display`; the 5 original single-word variants are byte-identical either way |
| Discriminators | ocx `type` on 15 `oneOf` unions, each with an unknown arm; grim `action` (config_report.rs:322), `event` (NDJSON), `kind`, plus 1 `untagged` (config_report.rs:338 `RegistryFieldValue`) and `fetch` with 3 untagged shapes | |
| Booleans | ocx: 40 distinct boolean keys, 0 with `is_/has_/can_`; 5 `no_*` (`no_config`, `no_patches`, `no_verify`, `no_project`, `no_update_check`) mirror flags; grim: 4 `is_*/has_*` hits in `src/` (`is_default`, `is_index`, `has_description`, `is_async`), others bare (`default`, `insecure`, `direct`) | |
| Arrays | ocx: 103 array keys, 34 non-plural; sampling shows participles (`added`, `skipped`, `unchanged`) and mass nouns (`env`, `chain`, `libc`) | |
| Parallel arrays | ocx `about` (platform lists), see FAM audits | violates AIP-144 "avoid parallel repeated fields" |

Reproduce key census:
```
python3 -I walk.py reports/v1.json   # collect every `properties` key, test regex ^[a-z][a-z0-9]*(_[a-z0-9]+)*$
grep -rhn 'rename_all *= *"' src --include=*.rs | sed -E 's/.*"([^"]*)".*/\1/' | sort | uniq -c
```

### 3. Key charset and regex
- Zalando 118 pins `^[a-z_][a-z_0-9]*$` ([Zalando](https://opensource.zalando.com/restful-api-guidelines/)). That permits leading underscore and `a__b`; AIP-140 forbids leading, trailing and adjacent underscores and words starting with a digit ([AIP-140](https://google.aip.dev/140)). Strictest union, recommended for the catalog:
  `^[a-z][a-z0-9]*(_[a-z0-9]+)*$` (words may contain digits but not start a key; `sha256_digest` ok, `2fa` bad).
- Digit-led word segments (`_2fa`) satisfy that regex; AIP-140 forbids a word starting with a number. Stricter variant: `^[a-z][a-z0-9]*(_[a-z][a-z0-9]*)*$`. Pick the strict variant for new families.
- RFC 9457 extension members: SHOULD start with a letter, ALPHA/DIGIT/underscore, three characters or longer, so they survive XML serialization ([RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html)). Snake regex above is compatible; keep problem-extension names >= 3 chars (so `id` is fine elsewhere, but not as a problem extension).
- JSON:API: members start and end with `[a-zA-Z0-9]`; `-`/`_` only inside; reserves `+ , . [ ] / : @` ([JSON:API](https://jsonapi.org/format/#document-member-names)). Our regex is a subset: documents stay JSON:API-safe.
- Acronyms: lowercase as one word (`oci_digest`, `url`, `id`); contrast Kubernetes `ClientIP` ([k8s](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)) and Azure "do not upper-case acronyms" ([Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md)). Snake-family: acronym is a plain lowercase word.
- Reserved-word conflicts: AIP-140 tells to avoid language keywords (`new`, `class`, `import`). Fleet reality: ocx renames to `ref` 4 times and `type` twice via `serde(rename)`; `type` is accepted as a discriminator despite keyword status (Rust `r#type`).

### 4. Borrowed vocabularies and exemptions
Rule: a key owned by an external specification is spelled as that specification spells it, and appears in a ledger. ocx already does this: exemptions.toml entries name rule `L06`, document, JSON pointer, reason ("Borrowed OCI image-spec platform field, spelled as the specification spells it") and ADR link. Stale entries fail CI.
Correct ledger row: `rule="L06" pointer="/$defs/Platform/properties/os.features" reason="OCI image-spec"`.
Incorrect: renaming to `os_features` in the same document that also forwards the OCI manifest (two spellings of one fact), or silently emitting `mediaType` among snake keys with no ledger row.
Three borrowed classes: (a) wire specs (OCI `schemaVersion`, `mediaType`; RFC 9457 `type`,`title`,`status`,`detail`,`instance`); (b) telemetry vocabularies (OTel/ECS dotted keys); (c) vendored client key maps (grim settings). Class (c) is excluded by path, not by key.
Counter-rule: a document that EMBEDS a borrowed object keeps the borrowed spelling inside the embedded subtree only; the wrapper stays family-case. protobuf's own mapping shows the opposite policy (rewrite to camel and accept both on input) ([protobuf](https://protobuf.dev/programming-guides/json/)); we reject it because two accepted spellings double an agent's grep surface.

### 5. Enum value case
- Zalando 240: UPPER_SNAKE (SHOULD), exception for case-sensitive external codes such as ISO 639-1 ([Zalando](https://opensource.zalando.com/restful-api-guidelines/)). buf `STANDARD`: `ENUM_VALUE_UPPER_SNAKE_CASE`, `ENUM_VALUE_PREFIX`, `ENUM_ZERO_VALUE_SUFFIX` (`_UNSPECIFIED`) ([buf lint rules](https://buf.build/docs/lint/rules/)). Kubernetes: CamelCase strings, no numeric enums ([k8s](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)). Azure: extensible string enums, never remove a value ([Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md)). Three families, three conventions: the point is consistency, not the choice.
- Decision: enum values use the family's key case (snake). Reasons: (1) one `grep -E '^[a-z_]+$'`-style probe covers both; (2) the tool family is read by shell and Python, where UPPER/Pascal need quoting convention changes; (3) ocx 67/67 already does so.
- Must enum case differ from key case? No. Differ only when the family inherits a convention (protobuf-generated APIs: UPPER_SNAKE); then declare it.
- Single-word values are case-neutral: `lowercase`, `snake_case` and `kebab-case` renames are byte-identical for them. This is why grim's 14 `lowercase` enums are not a conflict; only the 10 multi-word kebab enums are (`not-armed`, `untracked-destination`, `kept-modified`, `no-config`, `not-found`).
- Hazard in grim's decision record: `rename_all` kebab matches `Display`/C-017 spelling for text output. That coupling (CLI text spelling == JSON spelling) is a legitimate argument and the strongest reason to keep kebab; the counter is that machine tokens crossing tools (`not_found` vs `not-found`) are grep keys for agents. Resolution: either choose one fleet-wide, or declare per-tool in the schema (`x-` extension or a repo-level `json-conventions` file) and have the agent-facing skill read it.
- Open vs closed enums: Azure's extensible enums and ocx's `x-ocx-enum` plus unknown arm both allow adding values additively; consumer must tolerate unknown. Rule belongs to evolution (sibling topic); naming rule here: a value, once published, is never renamed or case-changed.
- Serde reality: `rename_all = "snake_case"` / `"kebab-case"` / `"lowercase"` / `"SCREAMING_SNAKE_CASE"` etc. are the eight accepted rules ([serde attrs](https://serde.rs/container-attrs.html)); no rename = PascalCase Rust variant leaks (ocx `about.shell` serialized `"Zsh"`, a Debug-cased value in a snake tool: a measured miss).

Correct: `"kind":"not_found"`. Incorrect (in an ocx-family doc): `"kind":"NotFound"`, `"kind":"not-found"`, `"kind":"NOT_FOUND"`.

### 6. Discriminators and unions
- Serde offers four representations: external (`{"Request":{...}}`), internal (`tag = "type"`), adjacent (`tag`,`content`), untagged ([serde enums](https://serde.rs/enum-representations.html)). Internal tagging does not support tuple variants (compile error) - a free design constraint: every variant must be an object.
- Untagged picks "the first variant that deserializes", i.e. consumer order-dependence; schemars still can describe it ([schemars](https://docs.rs/schemars/latest/schemars/derive.JsonSchema.html), v1.2.3 docs) but an agent cannot discriminate without trial parsing. Measured: ocx 0 untagged in emitted types, grim >=2 (`RegistryFieldValue`, `fetch` 3 shapes).
- Azure: polymorphic types get a discriminator named `kind`, extensible enum, immutable on update ([Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md)). Protobuf: `"@type"` for `Any` ([protobuf](https://protobuf.dev/programming-guides/json/)). RFC 9457: `type` is a URI identifying the problem type and is the primary identifier ([RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html)) - a different semantic (identifier of a class, not a variant tag).
- Decision for the catalog family: discriminator key `type`, string, always present, values snake_case, plus a documented unknown fallback. Rationale: ocx already uses it 15/15; RFC 9457 and OTel-adjacent tools also use `type`; conflicts with a domain field named `type` are resolved by renaming the domain field (grim `kind` for artifact kind is then free).
- Position: JSON objects are unordered ([RFC 8259 s.4/s.6](https://www.rfc-editor.org/rfc/rfc8259.html) does not assign meaning to order), so "first key" is a streaming/human-readability convention, not a semantic. Serde emits the tag first for internal tagging; keep it: LLMs reading the document top-down see the variant before the fields.
- NDJSON events are unions too: discriminator is `event` in grim (cargo uses `reason`). Same rule: one key, family-wide; recommend `type` for new, `event` retained only as a declared exemption until migrated.

Correct:
```json
{"type":"registry","name":"ghcr","url":"https://ghcr.io"}
{"type":"index","name":"main","path":"./index"}
```
Incorrect (untagged, shape-sniffing): `"value":"oci"` vs `"value":{"url":"..."}`.

### 7. Collections: plural names, arrays vs maps
- Arrays plural, objects singular: Zalando 120; AIP-140 repeated fields `must` be plural; empty list is `[]`, never `null` (Zalando 124) ([Zalando](https://opensource.zalando.com/restful-api-guidelines/)). Same-singular/plural nouns use dictionary word ([AIP-144](https://google.aip.dev/144)).
- Measured exceptions in ocx (34/103): participles `added`, `removed`, `skipped`, `dropped`, `refused`, `unchanged` (describing the result of an action; reads "what was added"), mass/abbrev nouns `env`, `chain`, `libc`, `watch_set`. Accept participles when the object's key makes the verb explicit; flag bare singular nouns.
- AIP-144: lists need an upper bound (rule of thumb 100), must not embed another resource body (hold names), and prefer message elements over scalars if more data may be needed - "avoid parallel repeated fields" ([AIP-144](https://google.aip.dev/144)).
- Azure prefers objects (maps) over arrays unless order matters, because arrays are hard under JSON Merge Patch ([Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md)). Kubernetes prefers lists of named subobjects over maps except pure maps (labels, annotations, data) ([k8s](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)). They disagree; both agree that the choice is by role of keys.
- Dictionary-or-record heuristic (judgment):
  1. Are the keys chosen by data or users at runtime (env var names, tag names, labels)? -> map; the schema declares `additionalProperties` / `propertyNames`.
  2. Are the keys fixed at design time and each has a distinct meaning/type? -> record (`{"os":..,"arch":..}`).
  3. Is the order meaningful, may keys repeat, or does an entry need >1 field plus an identity? -> array of objects with explicit `name` (or `id`) field.
  4. Would two arrays be indexed in parallel (`names[i]` pairs `versions[i]`)? -> always rewrite as array of objects.
- Map-key caveat: map keys of data origin may contain `/`, `~`, `.`; JSON Pointer escapes them as `~1` `~0` ([RFC 6901](https://www.rfc-editor.org/rfc/rfc6901.html), decode `~1` before `~0`), and `jq` needs `.["a/b"]`. A key like `ghcr.io/org/repo` as map key is legal but ergonomically poor; prefer array with `name`.

Incorrect: `{"names":["a","b"],"versions":["1","2"]}`. Correct: `{"packages":[{"name":"a","version":"1"},{"name":"b","version":"2"}]}`.
Incorrect: `{"tags":[{"key":"env","value":"prod"}]}` for a pure open dictionary; correct `{"labels":{"env":"prod"}}` (K8s labels precedent).

### 8. Booleans and the third-state test
- AIP-140: no `is_` prefix, name is a noun/adjective not a verb (`disabled`, not `disable`) ([AIP-140](https://google.aip.dev/140)). Measured: ocx 40 boolean keys, none `is_`/`has_`; grim 4 `is_/has_` fields in `src` (`is_default`, `has_description` ...), mostly internal. Fleet rule: bare predicate.
- Never null: Zalando 122 "booleans must not be presented as nulls"; null and absent must have the same semantics (123) ([Zalando](https://opensource.zalando.com/restful-api-guidelines/)). ocx emits no null at all (0 null in schema); grim emits `Option<bool>` as `null` (`update_available`, `viewer_up`) = a hidden third state. 
- Kubernetes: booleans grow into exclusive options; start with a string alias if it might ([k8s](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)).
- Third-state test (judgment), answer "yes" to any -> make it an enum:
  1. Can the value be "unknown / not applicable / not yet checked"? (`viewer_up: null`)
  2. Does "false" mean two different things (off by policy vs off by failure)?
  3. Is there a plausible next option besides yes/no within 2 releases (`signed` -> `signed|unsigned|invalid`)?
  4. Does true need a qualifier (`direct` vs `transitive` vs `peer`)?
- Negative-form names (`no_verify`) are acceptable ONLY when the field echoes a CLI flag with the same name (`--no-verify`); otherwise name positively (`verified`). Double negation (`no_verify: false`) is the failure mode.
- Name pairs: `X_present` vs `exists` vs `has_x`: choose one fleet word (FAM-VOC); structural rule here is only "predicate, no prefix".

### 9. Escaping, duplicates, dotted keys
- RFC 8259: names within an object SHOULD be unique; behavior on duplicates is unpredictable ([RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html)). Protobuf serializers must not emit duplicates and parsers last-wins or fail ([protobuf](https://protobuf.dev/programming-guides/json/)). Consequence: if a rename keeps an alias (`#[serde(alias)]` on input is fine; emitting both spellings is not), never emit both.
- Dotted keys (`os.features`) conflict with `jq .a.b` path syntax, with JSON Pointer-less dotted-path tools, and with JSON:API's reserved `.`. Allowed only through the borrowed-vocabulary ledger. A new dotted key is nested objects: `{"os":{"features":[...]}}`.
- Keys with `/`: RFC 6901 tokens `a/b` -> `/a~1b`, `m~n` -> `/m~0n` ([RFC 6901](https://www.rfc-editor.org/rfc/rfc6901.html)); schema-diff tools and ledger pointers (ocx `exemptions.toml` uses JSON pointers) must escape correctly. A ledger entry for key `a/b` has to be written `/a~1b`.

### 10. Tooling (serde, schemars, buf)
- serde: set `#[serde(rename_all = "snake_case")]` on every emitted enum and `rename_all_fields` for struct variants; `#[serde(tag = "type")]` for unions; avoid `untagged` ([serde attrs](https://serde.rs/container-attrs.html), [serde enums](https://serde.rs/enum-representations.html)). Without rename, Rust PascalCase variants leak. Field names need no rename in snake Rust, which is why ocx has 0 struct-level `rename_all`.
- Pin: `rename_all = "lowercase"` and `"snake_case"` differ for multi-word variants only (`NotArmed` -> `notarmed` vs `not_armed`); that is the exact trap grim documented in artifact_status.rs.
- schemars 1.x derives schemas matching what serde emits (`rename`, `rename_all`, `tag`, `content`, `untagged`, `skip` honored) ([schemars 1.2.3](https://docs.rs/schemars/latest/schemars/derive.JsonSchema.html)). So the schema is a trustworthy probe target: lint the generated schema, not the Rust source. How schemars represents unit variants (string `enum` vs `oneOf`+`const`) was not stated on the fetched page; verify with a probe before writing a lint (ocx post-processes into `x-ocx-enum`).
- buf lint for proto-first families: `buf lint` default `STANDARD` includes `FIELD_LOWER_SNAKE_CASE`, `ENUM_VALUE_UPPER_SNAKE_CASE`, `ENUM_PASCAL_CASE`, `ENUM_VALUE_PREFIX`, `ENUM_ZERO_VALUE_SUFFIX` ([buf](https://buf.build/docs/lint/rules/)). If a tool exposes protobuf-JSON, its JSON keys are lowerCamel by mapping: a proto-backed JSON document lands in the "borrowed vocabulary" class.

## Normative guidance candidates

N1. **Key regex.** Every property name in an emitted or authored JSON document of a snake family matches `^[a-z][a-z0-9]*(_[a-z][a-z0-9]*)*$`, except keys in the exemption ledger and map keys declared as data.
 Rationale: strictest union of Zalando 118 and AIP-140; one probe.
 Verify: run the walk below on every captured sample and on every schema's `properties`.
 CHECK CLASS: deterministic. Probe: JSON sample validation + schema lint. Algorithm: (1) `jq -r '[paths|map(select(type=="string"))|last]|unique[]'` on each sample (or walk `properties`/`$defs` of the schema, skipping `additionalProperties`, `patternProperties`, and `propertyNames` subtrees); (2) test regex; (3) fail on any key not matching and not in `exemptions.toml` (key + pointer).

N2. **One case per document family, declared.** Each family (emitted reports, execution records, project config, user config, catalog config, metadata) documents its key case in one machine-readable line (schema `x-` keyword or `json-conventions` file); a document whose observed case differs from the declared one fails.
 Rationale: fleet already has 4 families with 3 cases; the declaration is what lets an agent predict.
 Verify: declared case vs measured case (classify keys snake/camel/kebab/single-word; majority must equal declaration, ignoring ledger).
 CHECK CLASS: deterministic. Probe: key classification. Algorithm: classify each key by regex into snake, camel `^[a-z][a-zA-Z0-9]*$` with uppercase, kebab `-`; compute share; fail if non-declared share > 0 outside exemptions.

N3. **Borrowed-vocabulary ledger.** Any key that violates N1 because an external spec owns the spelling is listed with: rule id, schema pointer, source specification and link; unlisted violation fails; a ledger entry matching no key fails (stale).
 Rationale: ocx L06 + exemptions.toml (2 entries) is the proven shape.
 Verify: ledger diff vs lint output.
 CHECK CLASS: deterministic. Probe: schema lint with exemption file. Algorithm: lint emits `{rule,pointer}` set V; ledger is set L; fail if V\L or L\V non-empty.

N4. **Enum value regex = key regex.** Every string enum value in a snake family matches `^[a-z][a-z0-9]*(_[a-z][a-z0-9]*)*$` (or the family's declared enum regex); values from external code lists (ISO 639-1, media types, digests algorithms like `sha256`) are exempt by ledger.
 Rationale: removes the `not_found`/`not-found`/`NotFound` grep miss; matches ocx 67/67.
 Verify: for each schema `enum`/`const`/`x-*-enum` string, test regex; for each captured sample, check values of keys named by enum-typed properties.
 CHECK CLASS: deterministic. Probe: schema lint (+ JSON sample validation). Algorithm: collect `enum` arrays and `oneOf[].const` values from schema; regex each; additionally run `serde` rename lint: `grep -rn 'rename_all *= *"\(kebab-case\|PascalCase\|camelCase\|SCREAMING\)' src/api` must be empty for snake families.

N5. **Multi-word enum values pin their rename.** Every emitted Rust enum has `#[serde(rename_all = "...")]` equal to the family enum case; `lowercase` is allowed only when every variant is a single word.
 Rationale: `lowercase` silently yields `notarmed` when a second word is added; grim documented the hazard.
 Verify: static source parse.
 CHECK CLASS: deterministic. Probe: static source parse. Algorithm: for each `#[derive(...Serialize...)] enum` in the API module, require `rename_all`; if value is `lowercase`, fail when any variant ident contains more than one capital letter.

N6. **Divergent convention: migrate or declare.** A tool with a documented different convention (grim kebab enums) either (a) migrates multi-word values to the family case in one release, shipping the old spelling as a documented deprecated alias on input and a schema-diff note, never emitting both; or (b) declares the divergence in the same ledger, scoped to the enum set, with the decision record (artifact_status.rs-style) linked. Undeclared divergence is a finding.
 Rationale: C-017 `Display` equality is a legitimate reason; a reason is only useful if the agent can find it. Because grim today emits `not-found` as `code` and ocx `not_found` as `kind`, cross-tool agents already fail.
 Verify: ledger entry exists for every enum whose measured case differs from the family case.
 CHECK CLASS: deterministic. Probe: schema diff + ledger. Algorithm: run N4 per tool with that tool's declared case; any mismatch not in the ledger fails; the ledger itself must carry `reason` and `link`. Which option to pick (migrate vs declare) is judgment: question = "Is the spelling shared with a text surface (`Display`, flag value) that agents or scripts already parse? If yes declare; if the token appears only in JSON, migrate."

N7. **Discriminator shape.** Every union in an emitted document has a discriminator that is: a JSON string, present on every variant, named exactly the family key (`type`), whose value matches N4, and whose enum list includes an unknown arm or documented unknown handling. Output types never use `#[serde(untagged)]`.
 Rationale: 15/15 ocx unions comply, grim's untagged `fetch` forces shape-sniffing.
 Verify: schema walk of `oneOf`; source grep.
 CHECK CLASS: deterministic. Probe: schema lint + grep. Algorithm: for every `oneOf` of objects each arm must have `properties.type.const` (or the family's key); all arms same key; `grep -rn 'serde(untagged)' src/api src/report` must return zero for output types (input-only types listed in ledger).

N8. **Discriminator key is one name family-wide.** Union tags and NDJSON event tags use the same key; collisions with domain fields (an artifact `kind`, `type` meaning content-type) are resolved by renaming the domain field, not the tag.
 Rationale: fleet today: `type`, `action`, `event`, `kind`, cargo `reason`.
 Verify: collect discriminator keys across tools.
 CHECK CLASS: deterministic. Probe: schema walk + sample probe. Algorithm: from N7 walk collect tag key per union; from `--progress json` sample take the first key; set size must be 1.

N9. **Discriminator-first emission.** The discriminator is the first key of the emitted object (serde internal tagging does this).
 Rationale: streaming readers and LLMs see the variant before its fields; not a semantic guarantee (JSON objects unordered, [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html)), so consumers must not depend on it.
 Verify: captured samples.
 CHECK CLASS: deterministic. Probe: JSON sample validation (order-preserving parse). Algorithm: `python3 -I -c` with `json.load(object_pairs_hook=list)`; for objects containing `type`, assert it is index 0.

N10. **Arrays plural.** A property whose schema `type` is `array` has a plural noun name (`s`/`es`/irregular dictionary plural), or a past-participle result name (`added`, `skipped`) only inside a result object of an action; singular nouns, `*_list`, `*_array` fail. Empty means `[]`, never absent-with-null.
 Rationale: Zalando 120/124, AIP-140; fleet 69 of 103 plain plural.
 Verify: schema walk for arrays; allow-list for participles (`-ed` suffix) and ledger for mass nouns.
 CHECK CLASS: deterministic with allow-list. Probe: schema lint. Algorithm: for every array-typed property compute `ok = endswith("s") or endswith("ed") or key in ledger`; fail rest; separately fail keys ending `_list`/`_array`/`_arr`. Grey zone (is `chain` a collection?) falls to N11 judgment.

N11. **Dictionary or record (judgment).** For every object-valued or array-of-pairs property apply the 4-question heuristic in finding 7: data keys -> map with declared `propertyNames`; fixed keys -> record; ordered/identified entries -> array of objects with `name`/`id`.
 Rationale: Azure and Kubernetes disagree on the default; the discriminating fact is who chooses the keys.
 Verify: reviewer answers: "Who chooses the key strings at runtime: the schema author or the data?"
 CHECK CLASS: judgment. Heuristic: key-ownership question; supporting probe (deterministic) is N12.

N12. **No parallel arrays.** Within one object no two sibling arrays have a documented one-to-one index correspondence; model as array of objects. Probe: flag objects with >= 2 array siblings whose sample lengths are equal in all captured samples and whose names share a stem or whose descriptions say "parallel/same order".
 Rationale: AIP-144 "avoid parallel repeated fields".
 Verify: sample length-equality scan then human confirm.
 CHECK CLASS: deterministic for the candidate scan (JSON sample validation: for every object, group sibling array keys by equal lengths across >= 3 samples, emit candidates), judgment to confirm. Question: "Is `a[i]` meaningless without `b[i]`?"

N13. **Boolean naming.** Boolean properties match `^(?!is_|has_|can_|should_|enable_|disable_)[a-z][a-z0-9_]*$` and are adjectives, nouns or past participles; `no_*`/`not_*` allowed only when a CLI flag of the same name exists; boolean values are never `null` and never string `"true"`.
 Rationale: AIP-140, Zalando 122; fleet 40/40 ocx comply.
 Verify: schema lint.
 CHECK CLASS: deterministic. Probe: schema lint. Algorithm: for each property with `type: boolean` apply the regex; for `no_*` check the same stem appears as `--no-*` in `--help`; for each captured sample assert `type(v) is bool`.

N14. **Third-state test.** Before accepting a boolean, the reviewer answers the 4 questions in finding 8; any yes -> a string enum with `unknown`/`not_applicable` explicit, not `null`.
 Rationale: `Option<bool>` emitted as null in grim (`update_available`, `viewer_up`) = hidden third state; K8s and Zalando agree.
 Verify: for each boolean, answer the 4 questions. Deterministic sub-check: a boolean property with `nullable`/`type:[boolean,null]`/`Option<bool>` in source fails.
 CHECK CLASS: judgment (heuristic: third-state test), plus deterministic grep: `grep -rn 'Option<bool>' src/api`.

N15. **No dotted, hyphenated, or slash keys outside ledger/map data.** Subsumed by N1; a key containing `.`, `/`, `~`, space fails.
 Rationale: jq/JSON Pointer/JSON:API hazards (RFC 6901, JSON:API).
 Verify: N1 probe.
 CHECK CLASS: deterministic. Probe: same walk; algorithm: regex `[./~ -]` on key.

N16. **One spelling emitted.** No serde `alias`-emission or duplicate keys with two cases of the same word (`schemaVersion` + `schema_version`); parsers may accept legacy alias on input if documented.
 Rationale: RFC 8259 duplicate-name behavior; doubled grep surface.
 Verify: key-set check.
 CHECK CLASS: deterministic. Probe: sample validation. Algorithm: normalize each key by lowercasing and deleting `_`/`-`; if two distinct keys of one object collide, fail.

N17. **Output keys and values are not localized.** Keys and enum values are ASCII and independent of locale; only free-text `message`/`hint` may vary.
 Rationale: agent greps; parity with config-inventory B24.
 Verify: run the CLI under `LC_ALL=de_DE.UTF-8` and diff key/enum sets vs `C`.
 CHECK CLASS: deterministic. Probe: binary run twice + key/enum set diff.

N18. **Acronym as a word.** Acronyms inside keys and values are lowercase words (`oci_ref`, `url`, `tls`); no `OCI`, `Url` fragments.
 Rationale: follows from N1; keeps the Kubernetes/Azure divergence from leaking into snake families.
 Verify: N1 regex covers it.
 CHECK CLASS: deterministic via N1.

N19. **Rename is a breaking change.** Changing key or enum-value spelling (including case) in a published document is breaking: ship as add-new + deprecate-old for one release, then remove, with a schema-diff gate that flags any removed key or removed/changed enum value.
 Rationale: Azure "never remove values from your enumeration"; protobuf accepts both spellings on input for this reason.
 Verify: schema diff old vs new.
 CHECK CLASS: deterministic. Probe: schema diff. Algorithm: load baseline and current schema; set difference of property pointers and enum values; non-empty removal set without a ledger waiver fails.

## AI-agent angle
Designing:
- LLM mixes cases within one new document (`schema_version` + `createdAt`) because it imitates training corpora. Smallest check: N1 regex walk on one captured sample.
- LLM copies enum casing from the nearest other tool (grim `not-found` into an ocx-family doc), or serializes the Rust Debug name (`"Zsh"`). Check: N4/N5 `rename_all` grep.
- LLM invents `is_*` booleans and `Option<bool>` nulls. Check: N13 regex + `grep Option<bool>`.
- LLM picks `untagged` because it "looks simpler". Check: `grep 'serde(untagged)'`.
- LLM writes dotted keys to mimic OTel/OCI (`os.features`). Check: N15 regex.
- LLM writes parallel arrays for table-like output. Check: N12 scan.
Calling:
- Agent queries `.items[].Name` or `.not_found` by guessing case from another tool. Check: run `--format json` once, list keys (`jq -r '[paths|map(select(type=="string"))|last]|unique[]'`), match exact spelling before scripting.
- Agent compares enum with wrong separator (`== "not-found"` vs `not_found`); mitigate by reading the schema's `enum` list or declared convention first; check: unknown-value fallback test (synthetic sample with unregistered value must not crash).
- Agent assumes `null` means false; check: boolean-never-null (N13) and absent==null rule.
- Agent shape-sniffs untagged unions and mis-parses; check: tool exposes `type` (N7).

## Contested / evolving
- Snake vs camel: unresolved. Google protobuf JSON and Kubernetes/Azure are camel; Zalando and AIP-140 proto-source are snake. Trend as of 2026-12: no convergence; catalog picks by consumer (shell/Python) and measured majority.
- Enum value case: UPPER_SNAKE (Zalando, buf, AIP), CamelCase (Kubernetes), snake (ocx) - practice splits by ecosystem. Trend: extensible string enums (Azure) win over closed numeric enums everywhere.
- Discriminator name: `kind` (Azure), `type` (ocx, RFC 9457 sense differs), `@type` (protobuf Any), `action`/`event` (grim). No consensus; this research picks `type` on fleet-majority and RFC 9457 precedent.
- Booleans: Zalando/Google-style bare adjective vs K8s "think twice"; trending toward enums for anything that has a plausible third state.
- Arrays vs maps: Azure (prefer objects) vs Kubernetes (prefer named lists). Trend: lists of named objects for managed state, maps for open dictionaries.
- Kebab JSON values: grim's argument (Display parity) is legitimate; no public style guide recommends kebab for JSON values. Open decision for the owner.
- Google JSON Style Guide: not fetchable on 2026-12-11 (404 at both public URLs); possibly relocated; its camelCase advice is historical context only here.

## Sources
| URL | What | Date/era | Why |
|---|---|---|---|
| https://google.aip.dev/140 | Google AIP-140 field names | live 2026-12-11 | exact underscore/prefix/plural/boolean rules (primary) |
| https://google.aip.dev/144 | AIP-144 repeated fields | live | upper bound ~100, no parallel arrays, plural (primary) |
| https://opensource.zalando.com/restful-api-guidelines/ | Zalando rules 118,120,122-124,235,240 | live | regex for snake, UPPER_SNAKE enums, bool null (primary) |
| https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md | Azure vNext guidelines | vNext branch | camelCase, `kind` discriminator, extensible enums (primary) |
| https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md | Kubernetes API conventions | master | CamelCase enums, bool caution, lists vs maps (primary) |
| https://www.rfc-editor.org/rfc/rfc9457.html | Problem Details | 2023 | extension member naming, `type` URI (primary) |
| https://jsonapi.org/format/#document-member-names | JSON:API 1.1 member names | v1.1 | allowed/reserved characters (primary) |
| https://www.rfc-editor.org/rfc/rfc6901.html | JSON Pointer | 2013 | `~0`/`~1` escaping (primary) |
| https://www.rfc-editor.org/rfc/rfc8259.html | JSON | 2017 | duplicate names, number interop (primary) |
| https://protobuf.dev/programming-guides/json/ | protobuf JSON mapping | live | camel rewrite, enum names, `@type` (primary) |
| https://buf.build/docs/lint/rules/ | buf lint rules | live | exact rule names and STANDARD membership |
| https://serde.rs/container-attrs.html | serde container attributes | serde 1.x | the 8 rename rules, tag/content/untagged |
| https://serde.rs/enum-representations.html | serde enum representations | serde 1.x | internal tagging limits, untagged semantics |
| https://docs.rs/schemars/latest/schemars/derive.JsonSchema.html | schemars derive docs | schemars 1.2.3 | which serde attributes are mirrored in schemas |
| local: /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/*.md; ocx `crates/ocx_schema/contract/exemptions.toml`; grim `src/api/artifact_status.rs:18-25` | fleet evidence | 2026-12-11 | measured censuses above |
