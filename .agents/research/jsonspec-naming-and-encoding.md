---
title: "JSON key, enum and scalar encoding: consolidated ruleset (JDOC-NAME)"
topic: "JSON key, enum and scalar encoding - how JSON keys, enum values and scalar values (time, duration, quantities, big integers, identifiers, digests, paths) are spelled so every document in a tool family reads the same way to an agent"
model: claude-opus-5-5
consolidates:
  - .agents/research/jsonspec-naming-and-encoding/key-and-enum-naming.md
  - .agents/research/jsonspec-naming-and-encoding/scalar-encoding.md
  - .agents/research/jsonspec-naming-and-encoding/followup-number-consumers.md
  - .agents/research/clijson-conflicts.md
  - .agents/research/clijson-heldout/json-documents.md
  - .agents/research/clijson-heldout/json-schemas.md
  - .agents/research/clijson-heldout/cli-arguments.md
  - .agents/research/jsonspec-presence-and-document-shape/followup-determinism-and-strict-parse.md
  - .agents/research/clijson-audit/json-output-contracts.md
  - .agents/research/clijson-audit/json-file-formats-and-schemas.md
  - .agents/research/clijson-audit/config-inventory.md
  - .agents/research/clijson-audit/scripts-and-secondary-clis.md
  - .agents/research/clijson-topic-map.md
date: 2026-12-11
revised: 2026-12-11
---

# JSON key, enum and scalar encoding (JDOC-NAME)

**Scope (G1).** Every rule binds family tools: the fleet, plus an adopter that opts in through `vocabulary.toml`. A foreign tool audited with the same checks gets INFO lines, never findings. A document or schema whose format a third-party spec defines (SARIF, SPDX, CycloneDX, `package.json`, OCI, an upstream object model that a tool mirrors, such as docker's Go structs or gh's GraphQL field names) is exempt as a whole through one `vocabulary.toml` `[json]` mirror line naming the spec. It is never exempted key by key. A family document that embeds a borrowed subtree keeps the per-key ledger (02) for that subtree only.

The rules cover how names and scalar values are spelled inside JSON documents that a tool emits or reads. That includes reports, error documents, JSON Lines records, lock and state files, and JSON manifests. Out of scope, with their owners:

- Which word names which concept: FAM-VOC. The key names `identifier`, `digest` and `kind` belong to FAM-VOC-14, -15 and -16. The value grammar and `$ref` typing behind them belong here (22, 23).
- Null versus absent, and the booleans-never-null grep: JDOC-SHAPE (SHAPE-06, SHAPE-09).
- Unknown enum values, open enums, what counts as breaking, and undeclared dual emit: JDOC-EVO (JEVO-08 owns the value-equality probe for sibling keys).
- Flag-side duration grammar: ARGS-VAL (FV-9). Instant-valued flags: ARGS-VAL-33, which accepts this file's RFC 3339 profile.
- TOML config-key case: SEAM (`name-mapping-and-env-values.md` rules 3 and 4).
- Error-class slugs: JDOC-SHAPE-26. Their spelling follows JDOC-NAME-01.
- Key order in an object: JDOC-SHAPE-18 (X17). This file pins no key position.

## Verdict

1. **Keys and enum values use one snake_case grammar, and it is pinned.** The grammar is `^[a-z][a-z0-9]*(_[a-z][a-z0-9]*)*$`, and JDOC-NAME-01 now covers keys, enum values, `const` values and discriminator values (wave 2 merged the old 03 into it). The standards split: Zalando and AIP-140 use snake keys, while Azure, Kubernetes and the protobuf JSON mapping use camel, and enum case splits three ways. The deciding fact is the fleet. ocx uses snake for 1393 of 1395 keys and 67 of 67 enum values, and the consumers are shell, jq and Python. We take the stricter AIP-140 regex (no digit-led word), which adds 0 findings on ocx. Case is decided on schemas (FAM-GATE-10). A sample without a schema is checked only outside the registry's declared data maps, and keys that look like map keys are reported as candidates. In the held-out round, 15 of 18 foreign schemas and docker, gh and npm output failed 01 because they mirror an upstream model. That is the reason for the G1 whole-document exemption. They are not counter-evidence.
2. **Every exception is declared, never tolerated silently.** Pinned declarations live in the `[json]` table of `vocabulary.toml` (X18): key case, enum case, discriminator key, suffix overrides, data-map pointers and whole-document mirror lines. Permanent per-key deviations sit in the `exemptions.toml` ledger (FAM-GATE-05), which fails on stale entries. ocx's `exemptions.toml` is the template. JDOC-NAME-02 drops to SHOULD, because the lints in 01 and 31 already catch what an undeclared exception lets through.
3. **grim's kebab enum values are a violation.** grim's reason, parity with its `Display` text, carries less weight after wave 2. ARGS-VAL-17 now lets a CLI value differ from its JSON enum value by `-` against `_` (X8), so grim can keep `--status not-armed` on the command line and emit `not_armed` in JSON with no CLI break. The error-class slugs migrate before grim 1.0, together with the error-envelope reconciliation. The other kebab enums either migrate or are declared, and the migrate-or-declare test (05) decides which.
4. **The discriminator key is `type`, a string present on every union arm and every JSON Lines record.** JDOC-NAME-06 is the only owner. JDOC-SHAPE-22 and FAM-VOC-16 point to it. UX-AGENT-07 allows `type`, `event` or `reason`, and this house narrows that to `type` (ocx 15 of 15). `kind` is not a variant tag: it is kept for the artifact taxonomy and `error.kind` (FAM-VOC-16, X12). The discriminator's position is no longer pinned (07 retired, X17). Consumers find it by name.
5. **Instants have one shape.** They are RFC 3339 UTC with `Z`, in whole seconds, under a key ending `_at`. A field can opt in to sub-second precision, using exactly 3, 6 or 9 digits. A calendar day is `YYYY-MM-DD` under a `_date` key. Offsets, RFC 9557 suffixes, date-only instants, zone abbreviations (`+0100 CET`) and C-locale dates (`Mon Nov 16 ...`) fail. The held-out round found the last two in docker, which the wave-1 lint missed, so detection now uses key and shape triggers.
6. **Durations in emitted documents are integers with the unit in the key** (`_ms`, `_seconds`, `_days`). Hand-authored input files take the ARGS-VAL string grammar. A unitless integer is accepted nowhere. Wave 2 adds one boundary (X5). A document that lists settings by name (provenance, `config list`) carries the setting name as a value, and that value keeps the input grammar. Only a report that embeds a setting as a JSON property uses the suffixed integer key.
7. **No JSON number leaves ±(2^53-1). Wave 2 settled the force of this rule.** JDOC-NAME-17, the emitter bound, stays MUST. JDOC-NAME-18, the schema `maximum`, stays SHOULD. The followup proposed raising 18 to MUST for emitted-document schemas, and the critic refused, because 17 already bounds every sample. Measured facts:
   - All five fleet JavaScript surfaces read fleet JSON with a plain `JSON.parse` (vscode `grim.ts:642`, the indexer, the website), and Node v26.13.1 rounds `9007199254740993` to `...992`.
   - TC39 JSON.parse source-text access is at stage 4 and ships in Node v26.13.1. It helps only a reader that opts in through a reviver, and no fleet reader does.
   - No fleet field realistically exceeds the bound today. The rule guards a silent, one-way failure.

   Parsers also disagree on duplicate keys (DuckDB `json_extract` takes the first, five other parsers take the last) and on `-0`. JDOC-NAME-27 forbids both. The identifier test (19) gains a domain test (30): a value from a 64-bit domain (inode, file index, hash-derived or random id, nanosecond epoch) is a decimal string. There is no NaN or Infinity anywhere. Python emitters pass `allow_nan=False`. Today 0 of 20 check-script emitters do.
8. **One digest grammar, and path classes owned here.** A digest is lowercase `algorithm:hex` with an exact length, behind one shared `$defs` type per family. The reject list now covers SRI `sha512-<base64>` and bare 40-hex `shasum`, and a digest-like key name triggers the check even when the hex length differs. JDOC-NAME-25 owns path classes (X4). JDOC-SHAPE-20 and SEAM-17 now cite it instead of pinning "never absolute" or "always absolute".
9. **Bytes are `_bytes`, not `size`.** ocx's IC-08 convention `size` conflicts with AIP-141 and config-inventory B8. `_bytes` is the house default for new tools. ocx keeps `size` as a declared override, because a rename is a breaking change (JDOC-EVO) and gains nothing.
10. **New in wave 2: a value has one type and one grammar.** The held-out round found failures that no wave-1 row caught. Booleans and counts were carried as strings (docker `"false"`, `"0"`), one key had two types across commands (docker `Containers`), a reference grammar changed with hidden state (cargo package `id`), and composites were packed into delimited strings (docker `Labels`, npm `"name <email>"`). JDOC-NAME-31 (MUST) and JDOC-NAME-32 (SHOULD) cover them.
11. **Documented gaps.** Wave 2 left these unmeasured, and no rule depends on them:
    - The large-integer behaviour of Go `encoding/json` v2 (v1 is now backed by v2 as of Go 1.27), Java Jackson and .NET `System.Text.Json` was read from documentation, not run.
    - How grim-gui's Tauri bridge hands a Rust `u64` to JavaScript was not read.
    - The Node version of the VS Code extension host was not looked up, so whether vscode could adopt a source-text reviver is unknown. It would relax nothing on the emitter side.
    - The ocx `reports.json` schema probe counts 45 unbounded integer nodes, while wave 1 counted 52. The 7-node difference comes from the counting rule (per definition against per property) and is not reconciled.
    - The width of the Windows file index behind ocx `BinEntryStamp.file_id` (NTFS sequence bits, the ReFS 128-bit fallback) was not read from a primary source. The unit of ocx `SessionToken.started` is unstated.

## The ruleset

Check class: **DET** means a script decides (the probe is named, and the specs are in the next section). **JUDGE** means a named reading heuristic, which reports `unverified: reading heuristic` and never counts toward a DET pass rate. "Pinned" marks a house default that an adopter may override once, through `vocabulary.toml` `[json]`. A retired number is never reused.

| ID | Rule | Rationale (failure prevented) | Verification | Class | Sev |
|---|---|---|---|---|---|
| JDOC-NAME-01 | Spell every JSON object key, string enum value, `const` value and discriminator value in snake_case matching `^[a-z][a-z0-9]*(_[a-z][a-z0-9]*)*$`. Exempt: ledger entries (02), external code lists (media types, upstream `UPPER_SNAKE` codes, ISO codes) through the ledger, whole documents declared as mirrors (Scope), and keys of an object that `vocabulary.toml` or the schema lists by JSON Pointer as a data map. Without either declaration, report object keys that match `^\d+(\.\d+)*$` or contain `/` or `@` as map-key candidates, not as findings. `error.kind` and `detail` slugs (JDOC-SHAPE-26) follow this grammar. In Rust, give every serialised enum `#[serde(rename_all = "snake_case")]`; `lowercase` only when every variant is one word, never `Debug`/`Display` formatting into a string field. **Pinned** (snake). | Agents guess `createdAt` or `created_at` from the last tool they read. `== "not-found"` silently misses `not_found`. Debug-cased `"Zsh"` breaks the reader's enum. Dots, slashes and hyphens break `jq .a.b` and RFC 6901 pointers. | Schema lint decides case on `properties` and `enum`/`const`/`x-*-enum` (FAM-GATE-10). Sample lint runs only with registry map paths, plus enum values under tag-like keys. A source probe checks `rename_all`. | DET: schema lint + JSON sample lint (map-path mode) + static source parse | MUST |
| JDOC-NAME-02 | Declare the family's key case, enum case, discriminator key, suffix overrides, data-map pointers and whole-document mirror lines in the `[json]` table of `vocabulary.toml` (X18). List every key that breaks 01 in the `exemptions.toml` ledger (FAM-GATE-05) with rule ID, RFC 6901 pointer, source spec and link. Keep a borrowed spelling only inside its embedded subtree. Never emit two spellings of one key (keys that collide after lowercasing and removing `_`, `-` and `.`). Exact duplicate keys are 27. | Undeclared divergence is unpredictable. A stale exemption hides a regression. Two spellings (`schemaVersion` + `schema_version`, npm `init-author-email` + `init.author.email`) double an agent's grep surface. | Lint findings minus ledger, and ledger minus findings. Per object, a collision after normalisation. | DET: schema lint + ledger diff; sample lint | SHOULD |
| JDOC-NAME-03 | retired: merged into JDOC-NAME-01 (conflicts D18; keys and enum values share one grammar and one probe) | — | — | — | — |
| JDOC-NAME-04 | retired: model common knowledge (the standard serde mechanism behind 01); kept as one clause in 01 | — | — | — | — |
| JDOC-NAME-05 | When a tool's published enum case differs from the family case, either migrate it or declare it in the registry with its decision record. To migrate, emit the new spelling and accept the old spelling on input only, through the JDOC-EVO deprecation path. The migrate-or-declare test chooses. A CLI value that maps to the JSON value by `-`↔`_` (ARGS-VAL-17) is not a reason to declare. | An undeclared fork means every cross-tool agent fails half the time. | Ask: "Do scripts or agents already parse this exact token from a text surface (`Display`, prose) of this tool? And does it cross tools?" If it is text-only and does not cross tools, declare it. If it crosses tools (error classes, status slugs), migrate it. | JUDGE: migrate-or-declare test (ledger presence is DET via 02) | SHOULD |
| JDOC-NAME-06 | Tag every union in an emitted document and every JSON Lines record with a string discriminator named `type`, present on every arm, value per 01. Never use shape-inferred (`#[serde(untagged)]`) output types. Rename a domain field that would collide with the tag. `kind` is never a variant tag (FAM-VOC-16). Exempt: a binary-safe string slot encoded as exactly `{"text": ...}` or `{"bytes": <base64>}` (RFC 4648, standard alphabet), declared once in `vocabulary.toml [json.binary_slots]`; the exemption covers no other union. This row is the one owner of the discriminator. JDOC-SHAPE-22 and FAM-VOC-16 cite it, and it narrows UX-AGENT-07 for family streams. **Pinned** (`type`). | Shape sniffing picks the first arm that parses. Agents misread variants, and a new arm reorders the guesses. Held-out: cargo tags with `reason`, gh with `__typename`, and ruff and docker JSON Lines are untagged. | Each `oneOf` arm has `properties.type.const`, and all arms use the same key. A grep finds `serde(untagged)` in output modules. Every JSON Lines record carries the declared key. | DET: schema lint + static source parse + JSON sample lint | MUST |
| JDOC-NAME-07 | retired: discriminator-first position conflicts with sorted-key serializers and carries no meaning in JSON (conflicts X17; key order is JDOC-SHAPE-18) | — | — | — | — |
| JDOC-NAME-08 | Name array-valued keys as plural nouns. A past participle (`added`, `tags_written`, `held_by`) is allowed only inside an action-result object. Never use `_list`/`_array` suffixes. Never use two sibling arrays that pair by index. | Parallel arrays (`names[i]`↔`versions[i]`) desynchronise. A singular array name makes an agent write `.item` instead of `.items[]` (AIP-140, AIP-144, Zalando 120). | The suffix regex `(_list\|_array\|List\|Array)$` over array properties is deterministic. Plurality is read: "Is this name a plural noun, a mass noun or a result participle?" Equal-length sibling arrays are DET candidates, confirmed by "Is `a[i]` meaningless without `b[i]`?" | DET: schema lint (suffix) + JSON sample lint (parallel candidates); JUDGE: plural reading | SHOULD |
| JDOC-NAME-09 | Model a collection by who chooses its keys. If data or users choose the keys at runtime, use an object map with `propertyNames`, unless a key can contain `/`, `.`, `@` or `~`. In that case, use an array of objects with `name`. If the keys are fixed at design time, use a record. For ordered entries or entries with an identity, use an array of objects with `name`/`id`. A data-keyed map holds data entries only: an aggregate or summary goes in a sibling key, never inside the map. | Azure prefers maps and Kubernetes prefers named lists. A wrong choice gives pointer-hostile keys (`ghcr.io/org/repo` becomes `~1`, npm `@types/node`) or lists you cannot address. bandit 1.9.4 puts `_totals` beside the file names in `metrics`, so `length` is off by one and a file named `_totals` collides (held-out 2, N1). | Ask per collection: "Who chooses the key strings at runtime, the schema author or the data? Can one contain `/ . @ ~`?" Candidate scan: a key starting `_`, or equal to `total`, `totals` or `summary`, inside an object whose other keys contain `/` or `.`. | JUDGE: dictionary-or-record test (candidate scan DET) | SHOULD |
| JDOC-NAME-10 | Name boolean keys as bare predicates (adjective, noun or past participle) with no `is_`/`has_`/`can_`/`should_` prefix and no verb. Use a negative `no_*` name only when it mirrors a `--no-*` flag of the same tool. Emit every boolean as the JSON literal `true` or `false`, never as the strings `"true"`/`"false"` or as 0/1 (31 enforces this). | Mixed `is_default`/`default`/`config_exists` styles defeat prediction. `no_verify: false` is a double negative. The string `"false"` is truthy in jq, JS and Python. | Regex over `type: boolean` properties. `no_*` stems are checked against the flag list. | DET: schema lint + binary help walk | SHOULD |
| JDOC-NAME-11 | Before publishing a boolean, apply the third-state test. If any answer is yes, ship a string enum with an explicit `unknown`/`not_applicable` arm. | A boolean with a hidden third state ends up as `null`, which agents read as `false`. | Ask: can it be unknown or not applicable? Does `false` mean two things? Is a third option plausible within 2 releases? Does `true` need a qualifier? (The `Option<bool>` grep belongs to JDOC-SHAPE.) | JUDGE: third-state test | SHOULD |
| JDOC-NAME-12 | Emit every instant as RFC 3339 UTC: `YYYY-MM-DDTHH:MM:SSZ`. Use sub-second precision only where a field opts in, with exactly 3, 6 or 9 digits. Never emit an offset other than `Z` (including `+00:00`), lowercase `t`/`z`, an RFC 9557 `[…]` suffix, a space-separated date and time, a zone abbreviation, or a C-locale date. **Pinned** (whole seconds). | `+01:00` gives one instant a different spelling for each author's zone and breaks string sort. Variable fraction length breaks lexicographic order. docker `2026-12-07 20:36:22 +0100 CET` becomes `... +0900 JST` under another `TZ`, and `datetime.fromisoformat` rejects it. | A regex on values that a key trigger or a shape trigger selects (see probe 1) | DET: JSON sample lint + grep over committed JSON | MUST |
| JDOC-NAME-13 | End instant keys in `_at` and calendar-day keys in `_date` (`^\d{4}-\d{2}-\d{2}$`). Never let one key accept both shapes. Never use a bare `created`, `updated`, `time`, `timestamp` or `date` key. **Pinned** (`_at`, not AIP `_time`). | The name tells the agent which shape to parse. A date-only "when it happened" cannot be ordered or converted across zones. | A key scan. `format: date` against `date-time` is checked against the suffix. An `anyOf` of both formats fails. | DET: schema lint + JSON sample lint | SHOULD |
| JDOC-NAME-14 | Back every timestamp field with the family's one timestamp type. That type truncates to the family precision at construction, so a value equals its own round trip. In the schema it is a `$ref` to one `Timestamp` `$def`, never a plain string. | Ad hoc `now()` formatting into a plain `String` field is where the nanosecond leak came from. | Source parse of `_at`/`timestamp` fields and a schema `$ref` check. Round-trip heuristic: "Parsed and re-emitted, are the bytes identical?" | DET: static source parse + schema lint | SHOULD |
| JDOC-NAME-15 | Emit every duration as a non-negative integer under a key ending `_ms`, `_seconds` or `_days`. Never emit `"30s"`, `"PT30S"`, `"3.5s"`, a float, or a unitless number. Hand-authored input documents take the ARGS-VAL string grammar `^[0-9]+(ms\|s\|m\|h\|d)$` under the key that mirrors the flag. A unitless integer is accepted nowhere. A document that lists settings by name (provenance, `config list`) carries the setting name as a value (`{"key": "timeout", "value": "30s"}`), so this rule does not apply to it, and the value keeps the input grammar. A report that embeds a setting as a JSON property uses the suffixed integer key. **Pinned** (three suffixes). | An agent cannot tell seconds from milliseconds, and each string form needs its own parser (Go, protobuf, ISO 8601). | Duration-word keys (segment-anchored, see probe 1) must carry a suffix and be `type: integer, minimum: 0`. Sample values under those keys must be integers. | DET: schema lint + JSON sample lint | MUST |
| JDOC-NAME-16 | End quantity keys with their unit (`_bytes`, `_ms`, `_seconds`, `_days`, `_count`, `_bp`, `_ppm`, `_percent`). Name counts `_count`, never `num_*`. Write compound units out in full (`speed_miles_per_hour`). Never emit a quantity, ratio, percentage or age as a display string (`"12.8MB"`, `"0.00%"`, `"37 minutes ago"`, `"26MiB / 62GiB"`); the human form belongs to plain output. **Pinned** (`_bytes`; ocx declares `size`). | `written_size` makes the reader guess the unit (AIP-141). gh `diskUsage` is in KB, which the key does not say. docker 29.10.0 emits `Size "12.8MB"`, `CPUPerc "0.00%"` and `CreatedSince "37 minutes ago"`: they sort as strings, lose precision, and change between two runs with no input change (held-out 2, N2). | Integer and number properties are checked against a unit list plus a documented exception list (`exit_code`, `line`, `column`, `total`). Sample lint row 16 finds display strings. | DET: schema lint + JSON sample lint | SHOULD |
| JDOC-NAME-17 | Never emit a JSON number whose absolute value exceeds 9007199254740991. A value whose domain can exceed that bound (64-bit identifiers, nanosecond epochs, hash-derived ids, inode or file index; see 30) is a decimal string matching `^(0\|[1-9][0-9]*)$`. Wrap bounded 64-bit producer types in a type whose serialiser raises an error above 2^53-1 (ocx `ByteSize`). A consumer-side reviver, `UseNumber` or `arbitrary_precision` never substitutes for the bound. | Plain `JSON.parse` (every fleet JS consumer), jq 1.6 and jq arithmetic round silently. Rust and Python never warn. TC39 source-text access is opt-in per call site, and no fleet reader uses it. | A token-level sample lint judges each number on its source text (`parse_int`/`parse_float`/`parse_constant` hooks), never on a parsed Python value. A source grep finds raw `u64`/`i64`/`u128`/`i128` fields in output and config structs. | DET: JSON sample lint + static source parse | MUST |
| JDOC-NAME-18 | In every schema, give each integer node a `maximum` (or `exclusiveMaximum`) ≤ 9007199254740991. This includes `type: ["integer","null"]` nodes. It covers every node whose `format` is outside `{int8,int16,int32,uint8,uint16,uint32}` and that has no `const` and no `enum`. Give signed or unformatted nodes a `minimum` ≥ -9007199254740991. | Consumers and agents learn the bound from the schema, not from source. OpenAPI `int64` promises no precision to a JS reader. Only `maximum` does. | A schema walk of integer nodes (probe 2). ocx `reports.json`: 45 findings. Held-out: 12 of 18 foreign schemas unbounded. | DET: schema lint | SHOULD |
| JDOC-NAME-19 | Apply the identifier test to every digits-only value. If no caller adds, subtracts, averages, converts or orders it by magnitude, emit it as an opaque string. Keep it a number only when the upstream protocol fixes it as one, its domain is bounded (30), and 18 states the bound. Counters and sequence numbers bounded by construction (Rekor log index, `generation`) stay numbers with a `maximum`. | Numeric ids invite arithmetic and precision loss (Zalando 144, Kubernetes int64-as-string, X `id_str`). | Ask, for each `_id`/`_number`/`_index`/`id`/`generation` field: "What does a caller do with this value besides print it or look it up?" | JUDGE: identifier test (name pre-filter is DET) | SHOULD |
| JDOC-NAME-20 | Never emit NaN, Infinity or -Infinity. Every Python `json.dump`/`json.dumps` passes `allow_nan=False` (emitter recipe: `json.dumps(doc, ensure_ascii=False, allow_nan=False, indent=2)`; `ensure_ascii` is JDOC-SHAPE-17's). Rust output and config structs hold no raw `f32`/`f64`. Use a finite-only newtype if a float is needed. | Python's default emits non-JSON `NaN`, and `1e400` re-emits as `Infinity`. `serde_json` writes `null` for a non-finite f64 (`ser.rs:1022`), which becomes an invisible null. Node `JSON.stringify(Infinity)` writes `null`. | Python AST over `json.dump(s)` calls. A grep finds `f32\|f64` in output modules. The sample parse rejects `NaN`/`Infinity` tokens. A planted-value probe checks strict readability. | DET: static source parse + JSON sample lint + probe | MUST |
| JDOC-NAME-21 | Keep fractional and exponent numbers out of output and spec documents. Express ratios as integers in a smaller unit (`_ms`, `_bp`, `_ppm`). Express money and exact decimals, and any decimal with more than 15 significant digits, as strings with a stated scale. Never write an exponent for an integer-typed field. Exception: a `type: number` property whose description states why. | Floats do not round-trip across languages and make diffs noisy (Kubernetes: never in spec). A long decimal is cut to a double in Node, jq 1.6, serde default and DuckDB. Only Python with `Decimal` and jq 1.7 pass-through keep it. | A token scan for `[.eE]` checked against a float allow-list. Significant-digit count per decimal token. | DET: JSON sample lint | SHOULD |
| JDOC-NAME-22 | Spell every digest as one lowercase string matching `^(sha256:[0-9a-f]{64}\|sha384:[0-9a-f]{96}\|sha512:[0-9a-f]{128})$`. Never use bare hex, uppercase, `sha256=`, SRI `sha512-<base64>`, base64, or an `{algorithm, hex}` object. Exempt: a field whose grammar a published protocol fixes (SRI `integrity`, a registry `shasum`), by one ledger entry per pointer naming the spec. | An algorithm-less hash is ambiguous. Several spellings of one fact make agents compare the wrong strings (OCI descriptor grammar). Held-out: pip `sha256=`, npm bare 40-hex `shasum` and `sha512-` integrity all passed the wave-1 regex. | A regex on values that a digest-like key name selects, and on any value that looks like a digest (probe 1) | DET: JSON sample lint + schema lint | MUST |
| JDOC-NAME-23 | Type every reference-shaped field (digest, package reference, version) with a `$ref` to the one shared `$defs` entry, which carries the `pattern`. Use the same definition for the same concept in every document of the family. Never use a bare `{"type":"string"}` for one. This row owns `$ref` typing for package references (FAM-VOC-14 keeps only the key name). | An untyped string gives an agent nothing to validate against, and the same concept drifts between typed and untyped. | Map each key to its `$ref` target across all schemas of the family | DET: schema lint + schema diff | SHOULD |
| JDOC-NAME-24 | retired: model common knowledge (base64url for embedded binary is generic RFC 4648 practice; conflicts section 5) | — | — | — | — |
| JDOC-NAME-25 | This row owns path classes (X4). Declare every path-valued property as machine-local or portable. Machine-local means absolute with the native separator, declared in the schema description, or in the `vocabulary.toml` entry for the document when no schema is published. Portable means relative to a stated base, with `/`, and no leading `/`, drive letter, backslash or `..` segment. End path keys in `_path` or `_dir`. A report field that echoes a caller-supplied path keeps the caller's form: absolute only when the caller passed an absolute argument (JDOC-SHAPE-20). A machine-local field is a declared volatile field (JDOC-SHAPE-20). | An agent copies an absolute path from a local report into a committed file, and the file then breaks on every other machine (SARIF `uriBaseId` model). "Never absolute" (old SHAPE-20) and "always absolute" (old SEAM-17) each failed respected tools on the same fields. | Portable documents: regex on `_path`/`_dir`/`path` values. Classification: "Can another machine, a CI runner or a cache read this document?" | DET: JSON sample lint (portable class) + JUDGE: portability test | SHOULD |
| JDOC-NAME-26 | When a path is not valid UTF-8, fail with a typed error that names the item. A Python check script that must still report the file renders it losslessly with `os.fsdecode(p).encode("utf-8", "backslashreplace").decode("utf-8")`. Never serialise `to_string_lossy` output, U+FFFD replacements or a lone surrogate (`"\udcff"`) into a document. | A lossy mapping makes two distinct files look like one (held-out: ruff renders `\xff.py` as `�.py`), and strict readers reject lone surrogates (I-JSON). | A grep finds `to_string_lossy` near serialisation. A sample scan finds unpaired `\ud8xx`-`\udfxx` escapes and U+FFFD in any string. A `bad\xff.md` fixture probe. | DET: static source parse + JSON sample lint + probe | SHOULD |
| JDOC-NAME-27 | Emit each key at most once per object, compared after escape processing. Never emit the token `-0` or `-0.0`. Zero is `0`. This row owns the duplicate-key rule (JDOC-SHAPE-01 no longer states it). | Parsers split on duplicates: DuckDB `json_extract` returns the first, Python, Node, jq and `serde_json` the last, and Go `encoding/json` v2 errors. RFC 7493 says MUST NOT. A validator and a consumer then read different values. `-0` loses its sign in Python and in `JSON.stringify`, and keeps it elsewhere. | The FAM-GATE-07 loader's `object_pairs_hook` counts keys per object. `-0` is detected on the token stream through `parse_int`/`parse_float` hooks, not in raw text. | DET: JSON sample lint | MUST (duplicate keys); SHOULD (`-0`) |
| JDOC-NAME-28 | retired: never minted; the followup's token-level number lint became JDOC-NAME-17's verification (conflicts D23). Number reserved. | — | — | — | — |
| JDOC-NAME-29 | retired: never minted; the followup's schema probe became JDOC-NAME-18's verification (conflicts D23). Number reserved. | — | — | — | — |
| JDOC-NAME-30 | Before declaring an integer field, name its domain. Domains are: counter, size, count, sequence id, hash- or random-derived id, OS identity (inode, file index), and time in sub-microsecond units. The last three are decimal strings (17) unless the schema description proves a bound below 2^53-1. | The only plausible fleet overflow is an OS identity (ocx `BinEntryStamp.file_id`). A counter or size is bounded by physical limits (2^53 B = 8 PiB). A 2026 epoch in nanoseconds is already 1.797e18. | Ask per integer field when the struct or schema is added: "What produces this number, and can that producer emit a value above 9e15?" 17's source grep lists the candidates. | JUDGE: wide-domain test | SHOULD |
| JDOC-NAME-31 | Give each key one JSON type and one value grammar in every document of the tool. A boolean is the literal `true` or `false`, and a count is an integer. Neither is ever the string `"true"`, `"0"` or `"N/A"`. A reference-shaped value matches its one `$def` pattern (23) in every sample, with no shorthand that depends on context (cwd, directory name, uniqueness). | `jq 'select(.IPv4)'` selects every docker network, because `"false"` is truthy. docker `Containers` is an integer in `info` and a string in `images`. cargo's package `id` drops `name@` when the directory matches the package name, so `#(.+)@(.+)` fails in the common case. | A type table per key path across all captured samples (size >1 is a finding). Each reference-shaped key's values are checked against its pattern, using a fixture pair that triggers the shorthand. | DET: JSON sample lint | MUST |
| JDOC-NAME-32 | Never encode a map, list or record inside a delimited string (`k=v,k=v`, `name <email>`, `a, b`). Use an object or array. | A label value that contains a comma splits into the wrong pairs. An email-in-brackets parse breaks on a name that contains `<` (docker `Labels`, `Ports`; npm `author`, `maintainers`). | Two regexes on string values (probe 1) find candidates. JUDGE confirms: "Would a value containing the delimiter break this?" | DET: JSON sample lint (candidates) + JUDGE: delimiter test | SHOULD |

Dropped as low-yield or owned elsewhere (no ID was ever assigned):

- Acronym casing (covered by 01) and dotted or slashed keys (covered by 01).
- Localised keys (M130, deferred: no fleet instance).
- UTF-8 with no BOM (JDOC-SHAPE M141).
- Rename is breaking (JDOC-EVO; 05 routes through it).
- Booleans never null as a grep (JDOC-SHAPE).
- The flag-side duration probe (ARGS-VAL FV-9).
- Round-trip as a separate rule (folded into 14).
- Undeclared dual emit, meaning sibling keys with equal values (held-out DOC C4). JDOC-EVO-08 owns it.
- Root type or key set that changes with the match count or a flag (DOC C1, C6). JDOC-SHAPE-01 and ARGS-CMD-14 own it.
- Optional escapes such as `<` (DOC C7). JDOC-SHAPE-17 owns them.

## Deterministic checks

Every finding line has the form `<file>:<json-pointer-or-line>: JDOC-NAME-NN: <message> [<observed value>]`, for example:

```
reports.json:/$defs/About/properties/shell: JDOC-NAME-01: enum value not snake_case ["Zsh"]
```

Exit codes: 0 clean, 1 findings, the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05) for usage errors. Pointers are RFC 6901, so a key `a/b` is written `/a~1b`. Every probe reads `vocabulary.toml` `[json]` (declared overrides, data-map pointers, mirror lines) and the `exemptions.toml` ledger. Scope rules:

- A document on a mirror line is skipped as a whole.
- A foreign tool's hit prints INFO, not a finding (G1).
- A registry-dependent cell with no registry prints `did-not-run: JDOC-NAME-NN (registry)` (FAM-GATE-02).
- A JUDGE row prints `unverified: reading heuristic`.

### 1. JSON sample lint (`json_sample_lint.py`: captured `--format json` output, committed JSON files, JSON Lines streams)

Inputs: sample files or directories, plus a `--portable` glob for portable documents (lock, manifest, index, committed metadata) and `--map-paths` from the registry. Parse every sample with the FAM-GATE-07 loader:

```python
json.loads(text, object_pairs_hook=pairs, parse_int=tok_int, parse_float=tok_float, parse_constant=reject)
```

- `pairs` keeps key order and duplicates.
- `tok_int` and `tok_float` record each number's source text, so no rule ever judges a converted Python value.
- `reject` raises on `NaN`/`Infinity`.

Empty or non-JSON stdout is reported as "empty output" (JDOC-SHAPE-08), never as a crash.

| Rule | Algorithm | Known false positives |
|---|---|---|
| 01 | Keys: only with `--map-paths` (FAM-GATE-10). Every object key that is not under a declared map pointer and not in the ledger must match `^[a-z][a-z0-9]*(_[a-z][a-z0-9]*)*$`. Without map paths, keys matching `^\d+(\.\d+)*$` or containing `/` or `@` are printed as `candidate`, not as findings. Enum values: values of keys whose last `_` or camelCase segment is `type`, `kind`, `status`, `state`, `code`, `reason`, `level`, `severity`, `confidence`, `outcome`, `conclusion`, `action`, `phase` or `mode` must match the same grammar. | Upstream codes forwarded verbatim (OCI `MANIFEST_UNKNOWN` in `upstream_code`) are ledgered. Held-out: npm version-number map keys (27 of 29 raw hits) become candidates. |
| 02 | Per object, normalise keys (lowercase, strip `_`, `-` and `.`). Two distinct keys that collide are a finding. | Genuinely distinct keys that differ only by separator. None found in the fleet. |
| 06 | For each JSON Lines stream, every record carries the declared tag key (`type`). For each array path `p[]` and each object path, collect the key sets of all elements across samples. When two key sets differ by more than `null`-valued keys and the elements share no `type` property, emit a candidate with both key sets. An object whose only key is a capitalised name that varies across samples (`{"Stable":…}`, `{"Preview":…}`) is the same candidate. JUDGE confirms. | Records that legitimately omit an optional key differ by that key only; compare after removing keys the schema marks optional. Declared `[json.binary_slots]` are skipped. |
| 08 | Within each object, group sibling arrays. Emit a candidate when 2 or more arrays have equal length in every one of ≥3 samples and their names share a stem. | Coincidentally equal lengths (`added`/`removed` both empty). Candidates only; JUDGE confirms. |
| 12 | Select a value when either trigger fires. Key trigger: the key ends in `_at`, is or ends in a segment `created`, `updated`, `modified`, `time`, `timestamp` or `date`, or ends in a camelCase `At`. Shape trigger: a string matching `^\d{4}-\d{2}-\d{2}[ T]\d` or `^[A-Z][a-z]{2} [A-Z][a-z]{2} +\d`. A selected value must match `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.(\d{3}\|\d{6}\|\d{9}))?Z$`, unless the key ends `_date` and the value is a plain day. A number under a key-trigger key is `instant as epoch number` when it is an integer from 100000000 to 99999999999 or a float of at least 1e9; any other number under a bare `time` key routes to rule 15. | Free-text `message` fields that start with a date (anchored at the start, so a date mid-text passes). The bare `at` alternative of held-out D2 matches only as a segment, so `format` and `flat` do not fire. |
| 13 | A value matching `^\d{4}-\d{2}-\d{2}$` under a key not ending `_date` is a finding. So is a bare `created`, `updated`, `modified`, `time`, `timestamp`, `date` or `expires` key holding a date-like value. | Version strings shaped like dates (`2026-12-11` as a CalVer tag) under a `version` key. Allow-list `version`. |
| 15 | Segment-anchored duration word: a key matching `(^\|[_-]\|(?<=[a-z])(?=[A-Z]))(timeout\|ttl\|duration\|elapsed\|delay\|interval\|latency\|expires_in\|retry_after\|pause\|wait\|since\|ago\|running_for\|uptime\|lifetime)($\|[_-]\|(?=[A-Z]))`, or the whole key `age`, or a `_age` suffix. It must end `_(ms\|seconds\|days)$`, and its value must be a non-negative integer token. An object value with `secs` and `nanos` members under any key is a finding (the Rust `Duration` default). A keys-as-values settings document (`{"key":…,"value":…}`) does not match, because the setting name is a value. | `age` as a person's age. Not present in the fleet. Held-out: precision rose from about 17% (unanchored) to 5 of 5 real hits. |
| 16 | A string value matching `^-?\d+(\.\d+)?\s?([kKMGTP]i?B\|B\|%)( \(\d+%\))?$`, `^\d+(\.\d+)?\s?\S+ / \d+(\.\d+)?\s?\S+$` or `\bago$`, under any key, is a finding. | A version or name that ends in `B` (`"2B"` as a model size label). Ledger the pointer. |
| 17 | From the `tok_int` source text: abs > 9007199254740991 is a finding. From `tok_float`: an exponent token beyond double range (`1e400`) is a finding. | None. This is exact. Fixture: followup `doc.json` gives 7 findings across 17, 21 and 27; a clean fixture exits 0. |
| 20 | `reject` fires on `NaN`, `Infinity` or `-Infinity` | None |
| 21 | A number token whose source text contains `.`, `e` or `E`, at a pointer not on the float allow-list, is a finding. So is a decimal token with more than 15 significant digits, and an exponent on a key that the schema types as `integer`. | Documented float metrics. Allow-list them. |
| 22 | A string under a key matching `(^\|_)(digest\|sha\d+\|shasum\|hash\|checksum\|integrity)$\|^pinned$` (after splitting camelCase) that fails the digest regex is a finding. A bare hex string of 40 to 128 characters is a candidate only under such a key. Anywhere else, only a value with the prefix `sha\d+[:=-]` that fails the regex is a finding. Keys `id`, `*_id`, `name`, `container`, `commit`, `revision` and bare `sha` (a git object id) are allow-listed. | Content hashes used as ids under a `hash` key need a ledger entry or the `sha256:` prefix. Held-out 2: the key-free bare-hex clause fired 1,076 times, and 1,073 were identifiers or git SHAs. |
| 25 | In `--portable` files, every value under a `path`, `*_path` or `*_dir` key must match `^(?![/\\])(?![A-Za-z]:)(?!.*\\)(?!(.*/)?\.\.(/\|$)).+$` | URLs stored under `path` keys. Rename them, because they are not paths. |
| 26 | Raw text scan: `\\ud[89ab][0-9a-f]{2}` not followed by `\\ud[c-f][0-9a-f]{2}` (case-insensitive), or a lone `\\ud[c-f]..`. Any string value containing U+FFFD. | Free text that legitimately quotes U+FFFD. None found in the fleet. |
| 27 | `pairs` reports any key seen twice in one object. `tok_int`/`tok_float` report a `-0` or `-0.0` token. | None on strict JSON. Raw-text scans would hit `-0` inside strings, so only the token hooks decide. |
| 31 | Normalise each key path (array indices become `[]`). Across all samples of one tool, collect the set of JSON types per path, excluding `null` (presence is JDOC-SHAPE). A set larger than 1 is a finding. Split camelCase and compare key names case-insensitively. A string value `true`, `false`, `N/A`, `--` or matching `^-?\d+$`, under a key not named `id`, `*_id`, `tag`, `version`, `name`, `digest`, `ref` or `port`, is a candidate; a key whose values are such strings in every sample is a finding when JUDGE answers "is this a count, flag or measurement?" with yes. Each value under a reference-shaped key must match that key's `$def` pattern. | A key that is legitimately a union of types should be a tagged union (06), not a type mix. Needs held-out DOC C5's fixture pair (directory name equal to and different from the package name) to expose context-dependent shorthands. |
| 32 | String values matching `^[^=,]+=[^,]*(,[^=,]+=[^,]*)+$` or `^.+ <[^>]+@[^>]+>$` are candidates. | Free-text messages. Candidates only; JUDGE confirms. |

### 2. Schema lint (`schema_lint.py`: generated or handwritten JSON Schemas, draft 2020-12 or the declared dialect)

Inputs: schema files plus the registry. Walk `properties`, `$defs`, `items`, `oneOf`/`anyOf`/`allOf`, and resolve `$ref`. Skip the subtrees of `additionalProperties`, `patternProperties` and `propertyNames`, because those keys are data.

| Rule | Algorithm | Known false positives |
|---|---|---|
| 01 | Each `properties` key, and each string in `enum`, `const`, `x-*-enum` and `oneOf[].const`, against the regex | Schemas of borrowed formats (OCI image index, vendored client settings): a mirror line excludes the whole file. Version-number `const`s are integers and are skipped. |
| 02 | V = the set of `{rule, pointer}` findings from 01. L = ledger. Report V∖L as violations and L∖V as stale. Each ledger row needs `reason` and `link`. | None |
| 06 | Every `oneOf` whose arms are objects: each arm has `properties.<tag>.const` (or an unknown arm defined by JDOC-EVO), and all arms use the same tag key, equal to the registry's key | Input-only schemas with legitimately untagged shapes (string-or-table TOML values). Ledger them as input-only. |
| 08 | Array-typed property whose key matches `(_list\|_array\|List\|Array)$` is a finding. Plurality is not checked here (JUDGE). | None. Held-out: 0 hits on 18 foreign schemas. |
| 10 | A `type: boolean` key matching `^(is\|has\|can\|should\|enable\|disable)_` is a finding. A `no_*` key whose stem has no `--no-<stem>` flag in the surface dump is a finding. | Keys mirroring an upstream format. Ledger them. |
| 13 | A key ending `_at` with `format: date` or a date-only pattern. A key ending `_date` with `date-time`. Any property whose `anyOf`/`oneOf` contains both formats. | None |
| 14 | A property key ending `_at` or equal to `timestamp` that is not a `$ref` to the registry's `Timestamp` `$def` | Handwritten schemas that inline the pattern. Fix: add a `$def`. |
| 15 | As in the sample lint, on keys, plus `type` must be `integer` with `minimum: 0` | None |
| 16 | An integer or number property not ending in a unit-list member and not on the exception list (`exit_code`, `line`, `column`, `index`, `total`, `schema_version`, `*_count`, `*_number`) | Bare counts (`present`, `mounted`) and ordinals. Ledger them or rename (FAM-VOC owns the word). |
| 18 | For every node whose `type` is `integer` or a list containing `integer`, with no `const`/`enum` and a `format` not in `{int8,int16,int32,uint8,uint16,uint32}`: require `maximum` or `exclusiveMaximum` ≤ 9007199254740991. For formats starting `int`, or with no format, also require `minimum` ≥ -9007199254740991. Message: `integer lacks maximum within 2^53-1`. | None. Unformatted integers from handwritten schemas are flagged on purpose. Measured: a `uint64` without a bound is flagged, while `uint32` and a bounded `int64` pass. |
| 22 | A digest-named string property (key trigger as in the sample lint) that is not a `$ref` to the `Digest` `$def`, or a `Digest` pattern that is not length-exact | None |
| 23 | Allow-listed reference keys (`identifier`, `package`, `digest`, `*_digest`, `version`) that are a bare `{"type":"string"}` | Display-only `package` names that are not references. Rename them (FAM-VOC). |

### 3. Schema diff (`schema_diff.py` in family mode: all schemas of one family)

- **23.** Build a map from each property key to its set of `$ref` targets across all schemas. A key mapped to two or more targets, or to both a bare string and a `$ref`, is a finding. Input: every schema the family publishes. False positive: one key name that legitimately means two concepts. That is a FAM-VOC finding ("one name, one meaning"), so route it there.

### 4. Static source parse (Rust via regex over `#[derive(Serialize)]` items; Python via `ast`)

Scope: modules that define emitted types (the registry lists them: ocx `crates/ocx_cli/src/api/data`, grim `src/api`, `src/catalog`).

| Rule | Algorithm | Known false positives |
|---|---|---|
| 01 (source companion) | Each `enum` deriving `Serialize` needs `rename_all`. A finding when the value is not the family enum case. When the value is `lowercase`, a finding when any variant identifier has two or more capitals. Also flag `format!("{:?}", …)` or `to_string()` on an enum flowing into a `String` field of an output struct. | The Debug-format sub-check is heuristic: it can flag a `Display` that is already snake. Confirm by hand. |
| 06 | `#\[serde\(untagged\)\]` in an output module is a finding. Input-only types are ledgered. | `untagged` in a comment. Match attributes only. |
| 14 | Struct fields named `*_at` or `timestamp` whose type is not the family timestamp type (`Timestamp`) | None |
| 17 | `pub\s+\w+:\s*(Option<)?(u64\|i64\|u128\|i128)\b` in an output, state or config struct, not covered by `#[serde(with=…)]` or a bounded wrapper. Each hit is also the candidate list for the 30 reading. | Values bounded by construction (exit codes held in `u64`). Ledger them. |
| 20 | Python: each `Call` to `json.dump`/`json.dumps` must have a keyword `allow_nan` whose value is the constant `False`. Rust: `pub\s+\w+:\s*(Option<)?f(32\|64)\b` in output modules. Probe: run the emitter with a planted `float('nan')` or `1e400` value. It must raise, and stdout must still parse with the FAM-GATE-07 loader. | `json.dumps` used only for internal hashing, where NaN cannot occur. Keep the flag anyway; it costs nothing. |
| 26 | `to_string_lossy\(\)` within the same function as a serialised path field, outside tests. Probe: run the tool or script on a fixture directory holding a file named `bad\xff.md` (bytes `62 61 64 ff 2e 6d 64`). Pass means a typed error, or a lossless `backslashreplace` rendering that parses under the FAM-GATE-07 loader. | Lossy conversion used only for log text. Confirm by hand. |

### 5. Grep over committed JSON (`git grep`, no parser)

- **12.** `git grep -nE '"[0-9]{4}-[0-9]{2}-[0-9]{2}T[^"]*([+-][0-9]{2}:[0-9]{2}|\[[^"]+\])"' -- '*.json'` must be empty. Add `git grep -nE '"[0-9]{4}-[0-9]{2}-[0-9]{2}[tT][0-9:.]+z"' -- '*.json'` for lowercase `z`. False positives: test fixtures that deliberately carry an offset (exclude `**/fixtures/invalid/**`).

### 6. Binary help walk (reuses `surface_dump.py` output)

- **10.** Build the set of `--no-*` long flags per tool. A `no_*` boolean key with no matching flag stem is a finding. Without a native surface dump, use the dump generated from `--help` text (FAM-GATE-01). Without either, print `did-not-run: JDOC-NAME-10 (surface)`. False positive: a `no_*` key that mirrors a config key rather than a flag. Ledger it.

## Applied to the fleet

Evidence keys:

- JO = `clijson-audit/json-output-contracts.md`
- JS = `clijson-audit/json-file-formats-and-schemas.md`
- CI = `clijson-audit/config-inventory.md`
- SC = `clijson-audit/scripts-and-secondary-clis.md`
- NC = `jsonspec-naming-and-encoding/followup-number-consumers.md`
- DS = `jsonspec-presence-and-document-shape/followup-determinism-and-strict-parse.md`

Repos: ocx `fae8ca750`, grim `9d4f4462` (audit) and `f485aac7` (re-measured). "Re-measured" means a probe run on 2026-12-11.

| Rule | ocx | grim | check scripts / other | Status |
|---|---|---|---|---|
| 01 key and enum grammar | 423 distinct report keys. Only `os.version` and `os.features` fail, both ledgered (strict regex: same 2). Enum values: 60 enum/const strings, 0 fail. **violated**: `about.shell` serialised as `"Zsh"` through a missing rename (JO smell 5, counted under 04 in wave 1). 4 `lowercase` enums, all single-word. | Report keys all snake (JO 2.2). **violated**: 10 `kebab-case` enums (`not-found`, `no-config`, `not-armed`, `temp-fail`) and 14 `lowercase` enums, all single-word today but carrying the hazard documented in `artifact_status.rs:18-25`. Settings schema: 160 camel, a vendored client map (JS 5). | `catalog.config.json` is 14 camel. ocx execution-record is 13 camel, borrowed ECS/OTel (JS 5). | **violated** (grim enums; ocx 1 site). **New commitment**: mirror lines for catalog-config and execution-record. |
| 02 registry + ledger | `contract/exemptions.toml`: 2 L06 rows. A stale entry fails CI (JO 1.4). | No ledger, no registry | No `vocabulary.toml` exists anywhere | **satisfied** per key in ocx. **New commitment**: `vocabulary.toml [json]` for all tools. |
| 05 migrate-or-declare | n/a | Error `code`/`reason` slugs cross tools, so migrate (agrees with the error-envelope reconciliation: grim 0.x is "the cheapest moment"). Status enums (`not-armed`, `kept-modified`): migrate, since ARGS-VAL-17 lets the CLI keep kebab, or declare. | — | **new commitment** (grim) |
| 06 discriminator | 15 of 15 `oneOf` tagged `type`, each with an unknown arm (JO 1.2) | **violated**: untagged `config_report.rs:338` (still present at `f485aac7`), `fetch` with 3 untagged shapes, tag `action` (`config_report.rs:322`), NDJSON tag `event` (JO 2.2) | — | **violated** (grim) |
| 08 arrays | Suffix regex: 0 hits. Plural reading: about 11 of 103 array keys need a ledger row or a rename (`chain`, `env`, `libc`, `watch_set`, ...); this is now a JUDGE reading. | not measured (no report schema) | — | **JUDGE backlog** (ocx; ledger mass nouns, rename the rest at the next root bump) |
| 10 boolean names | 40 boolean keys, 0 `is_`/`has_`. 5 `no_*` keys mirror flags. | 4 `is_*`/`has_*` in `src` (`is_default`, `has_description`), mostly internal. `config_exists`/`lock_exists` (CI B5). | — | **satisfied** (ocx); grim: verify which reach output |
| 11 third-state | none found | **violated**: `status_report.rs:271 update_available: Option<bool>` and `rate_report.rs:72 viewer_up: Option<bool>` emitted as `null` | — | **violated** (grim, 2 fields) |
| 12 instant shape | **violated**: `CommitInfo.timestamp` and `BuildInfo.timestamp` emit 9 fraction digits against the whole-second `Timestamp` (JO smell 1). 18 of 20 fields comply. | 0 timestamp fields in reports | **violated**: lore `index/github.com/ocx-sh/*/metadata.json` `created` uses a `+01:00` offset in 118 of 118 files. Lockfiles' `generated_at` uses `Z`. | **violated** (ocx 2 fields, lore metadata 118 files) |
| 13 `_at`/`_date` | IC-08 enforces `_at` | n/a | **violated**: index root `created` is date-only in 152 of 152 files with a bare key. Lore `created` is a bare key (JS 5). | **violated** (index, lore) |
| 14 one timestamp type | **violated**: the same 2 plain-`string` fields (`build_info.rs:46-70`) | n/a | — | **violated** (ocx) |
| 15 durations | 1 field, `RunSummary.duration_ms`: integer, suffixed | 0 in reports. Config `timeout` (`hook.rs:398`, `mcp.rs:160`) and `timeout_sec` (`codex_trust.rs:39`) are unitless `u64`. | Scripts emit no duration in JSON. The flag side `--timeout` is a float in 5 scripts (SC drift 11; ARGS-VAL owns it). | **satisfied** (ocx). grim config: **violated** unless ledgered as a borrowed vendor hook key. |
| 16 unit suffix | **declared override**: IC-08 "sizes end `size`" (`written_size`). Bare counts `total`, `present`, `mounted`. | `path_count` OK; `total` x4 | — | **new commitment**: ocx registers `size` = bytes; new tools use `_bytes` |
| 17 safe integers | **violated** in source: 8 `uint64` fields unbounded (`pull_request_number`, `transparency_log_index`, `tlog_index`, `rekor_log_index`, claim `id`, `duration_ms`). None can realistically exceed the bound today (NC §4). `ByteSize` is the reference fix. | **violated** in source: 7 `u64` report fields unbounded. `owner_id` and `generation` also stored on disk. | Fleet JS readers (vscode `grim.ts:642`, indexer) use plain `JSON.parse` (NC §5) | **violated** (both; latent, guard) |
| 18 schema maximum | **violated**: 45 integer nodes without a bound (NC probe; wave 1 counted 52, gap in Verdict 11). One generator change in `ocx_schema` fixes all of them. | no report schema exists | — | **violated** (ocx); grim blocked on JSCH (no schema) |
| 19 identifier test | `pull_request_number`, `tlog_index`, `rekor_log_index` and claim `id` are numbers. Their upstream types are numbers and they are bounded counters, so bounding them (17/18) is enough. | `owner_id`: a string candidate (a forge user id, about 1e9 on GitHub, other forges unknown) | — | **new commitment** |
| 20 no NaN | 0 floats | 0 floats | **violated**: 20 check-script files with 34 `json.dump(s)` call sites and 0 `allow_nan`. Across the repo, 72 `.py` files call it and none pass it. | **violated** (check scripts) |
| 21 no floats | 0 | 0 | 16 float-typed flags, none emitted in JSON (SC) | **satisfied** (guard only) |
| 22 digest grammar | 43 of 43 digest fields `$ref Digest`, but the pattern `^sha(256\|384\|512):[0-9a-f]+$` is not length-exact (`reports.json:771`) | **violated**: `pinned`, `digest`, `manifest_digest`, `layer_digest` are plain `String` with no pattern (`add_report.rs:54,63`) | — | **violated** (grim); ocx: tighten the pattern |
| 23 shared `$defs` | `identifier` typed 17 of 17. `package` typed 4 of 14 (JO smell 2). | no schema; 4 digest spellings | — | **violated** (ocx `package`, grim) |
| 25 path classes | Paths are plain strings with no class stated. IC-08 suffixes `_path`/`_dir`. | `context` emits absolute `workspace`, `config_path`, `lock_path`, `state_path` (`context_report.rs:125-141`): legitimate machine-local data, undeclared | — | **new commitment** (declare the class in the schema description or `vocabulary.toml`) |
| 26 non-UTF-8 paths | not measured | not measured | **violated**: catalog script `prose.py` emits a lone surrogate for a non-UTF-8 filename (rc 1, DS) | **violated** (1 check script) |
| 27 duplicate keys, `-0` | 0 duplicates in live documents | 0 duplicates in live documents | 22 of 22 live documents pass (DS) | **satisfied** |
| 30 wide domain | `BinEntryStamp.file_id: Option<u64>` (`state_store.rs:40`) is an inode or Windows file index in the Rust-only `render_stamp.v2.json`. It is the one plausible overflow (NC §4). | `owner_id`, `fork_project_id`: forge ids, bounded in practice | — | **open question 6** |
| 31 one type per key | not measured | not measured | — | **new commitment**: per-key type table in the fleet sample run |
| 32 packed composites | not measured | not measured | — | **new commitment** (sample lint) |

Net:

- grim violates 4 MUST rules: 01 (enum values), 06, 17 and 22.
- ocx violates 3 MUST rules: 01 (`about.shell`, 1 site), 12 and 17.
- The lore and index files violate 12 (MUST) and 13. CI B9 attributes the lore writer to grim, which is not re-verified.
- The check scripts violate 20 (MUST) and 26.

Dogfood order, per the topic map:

1. Check scripts first: 20 is a one-keyword fix per call site, and 26 needs one `backslashreplace` call.
2. Then ocx: one generator change for 18, 2 fields for 12/14, and one rename for 01.
3. Then grim, at the error-envelope migration.

Held-out round, 7 foreign emitters and 18 foreign schemas (INFO under G1):

- **Proved their worth:** 26 caught ruff's U+FFFD path, 12 caught docker's zone-abbreviated times, and 22 caught pip `sha256=` and npm integrity. 17, 20 and 21 found 0 hits in 41 documents (largest number docker `MemTotal` 67348230144). 18 flags 12 of 18 schemas.
- **Exception clauses:** the false positives on 01, 15 and 25 are now covered by Scope, the 15 settings-document clause and the 25 caller-form clause.

## AI-agent failure modes

Ranked by how often each class bites in this fleet (measured drift first).

| Rank | Class (mechanism) | Concrete failures | Caught by |
|---|---|---|---|
| 1 | **Cross-tool copy**: the agent imports the spelling of the last tool it read | `== "not-found"` against ocx's `not_found`; an `event` tag in a `type` family; `_size` versus `_bytes`; `createdAt` among snake keys; `--timeout 30` assumed to be seconds | 01, 06, 16 lints + registry (02) |
| 2 | **Format-by-example**: the first example in context fixes the shape for the whole document | Date-only `created`; `+01:00` from the author machine; 9-digit nanoseconds; `"30s"` / `"PT30S"` durations; bare-hex, `sha256=` or `sha512-` digests | 12, 13, 15, 22 sample lint + 12 grep |
| 3 | **Silent numeric loss**: nothing in Rust or Python signals the JS/jq limit | `u64` ids as numbers; `jq '.id + 0'` rounds; jq 1.6 rounds even on `jq .` while 1.7 does not, so a value looks right on one machine and wrong on another; `float('nan')` emits `NaN`; `serde_json` writes `null` for NaN; `-0` loses its sign | 17, 18, 20, 27 (token-level sample lint, schema `maximum`, `allow_nan` AST); 30 at design time |
| 4 | **Language-default leak**: the agent accepts the framework's default serialisation | No `rename_all` (`"Zsh"`); `lowercase` on a two-word variant (`notarmed`); `Option<bool>` as `null`; `to_string_lossy` on paths; `is_*` booleans copied from Java/C# habits | 01 source companion, 10, 11 (JUDGE), 26 |
| 5 | **Shape inference**: the agent chooses a convenient shape over a discriminated one | `#[serde(untagged)]` "looks simpler"; parallel arrays for table output; maps keyed by `ghcr.io/org/repo` | 06 grep, 08 candidate scan, 09 (JUDGE) |
| 6 | **Type and grammar instability** (new in wave 2): the agent stringifies to match a template or takes a shorter form when it is unambiguous | `"false"` and `"0"` strings; one key typed differently in two commands; an id shorthand that depends on the directory name; `k=v,k=v` labels; `name <email>`. An agent that splices JSON as text also creates duplicate keys. | 31, 32, 27 |
| 7 | **Machine-local leak**: the agent follows output literally across a machine boundary | An absolute path from `grim context` written into a committed file; Windows backslashes or `\\?\` prefixes in a lockfile | 25 portable regex + portability test |

When calling a tool, an agent should run `--format json` once and list the exact keys before scripting (`jq -r '[paths|map(select(type=="string"))|last]|unique[]'`). It should treat a number above 9007199254740991 as a defect to file against the emitter, not fix it with `arbitrary_precision`, `UseNumber` or a reviver. Any jq used in family CI is pinned to one version. The skill should carry these habits as one-line instructions. They are not rules.

## Open questions

Human decisions:

1. **grim enum migration scope.** The error `code`/`reason` slugs migrate to snake before grim 1.0 (recommended, aligned with the error-envelope reconciliation). Should the status enums (`not-armed`, `untracked-destination`, `kept-modified`) also migrate, or be declared? After X8, the CLI can stay kebab while the JSON becomes snake. The remaining question is whether scripts parse grim's text output, which shares the `Display` spelling.
2. **grim NDJSON `event` → `type`.** Rename it now (the stream is declared experimental through 1.0), or ledger it until 1.0?
3. **Index root `created`.** Is it an instant (rename to `created_at`, widen to full RFC 3339) or a calendar day (rename to `created_date`)? This needs the index owner. It is a wire-format change that many clients read, so JDOC-EVO's bump policy applies.
4. **Lore `metadata.json` writer.** Fix the writer to emit `Z`. CI B9 attributes the `+01:00` to grim's catalog path, but which binary writes it is not re-verified.
5. **ocx `size` override.** Keep `size` = bytes as a registered override (recommended), or plan `_bytes` at the next root bump?
6. **ocx `BinEntryStamp.file_id`.** Under 17 and 30, a Windows file index or inode is a decimal string unless a bound is proven. Should it become a string at the next `render_stamp` version, or get an `exemptions.toml` row because only Rust reads that file? The answer turns on the gap in Verdict 11 (Windows file-index width).

Subareas that deserve another research round:

- **Per-key type stability (calibrates 31).** Build a per-key type table across commands and fixtures (0, 1 and N matches, every flag on and off) for the fleet and at least five foreign JSON emitters. This follows the critic's next-round item 2.
- **Path encoding on Windows.** Machine-local documents on Windows (escaping, verbatim `\\?\` prefixes, WTF-16 names that are not valid Unicode) were reasoned about, not measured. Run a grim/ocx `context`-style report through the local Windows harness.
- **schemars unit-variant representation.** Does schemars 1.x emit unit-variant enums as `enum` or as `oneOf`+`const`? Held-out: codex's schemars draft-07 output emits `oneOf` of single-value enums. Probe it on 1.x before writing the 01 enum walk for repos without ocx's `x-ocx-enum` post-processing.
- **Trace timestamps.** For a future tracing feature: OTLP/JSON integer-nanosecond strings against 12's RFC 3339 profile. Not verified. Under 30, nanosecond epochs are strings in any case.

## Revision log

- Added the G1 Scope paragraph with the whole-document mirror exemption, recorded as a `vocabulary.toml [json]` line (G1, DOC F2, SCH FP10, CLI FP10). Held-out CLI FP10's phrase "JDOC-NAME ledger" was resolved to the registry, because X18 keeps the registry and the ledger as separate files.
- 01 merged with 03: one rule now covers keys, enum values, `const` and discriminator values (D18). It takes the DOC U1 data-map wording, decides case on schemas per FAM-GATE-10, and carries a one-clause `rename_all` note from 04.
- 02 demoted from MUST to SHOULD (MUST budget). Its registry is now `vocabulary.toml [json]` (X18), and its ledger is `exemptions.toml` (FAM-GATE-05). Normalisation strips `.` (DOC D3). Exact duplicate keys are routed to 27 (D6).
- 03 retired, merged into 01 (D18).
- 04 retired as model common knowledge (conflicts section 5).
- 05: added that a `-`↔`_` CLI mapping (ARGS-VAL-17, X8) is not a reason to declare. References changed from 03 to 01.
- 06: stated as the single discriminator owner, cited by JDOC-SHAPE-22, FAM-VOC-16 and UX-AGENT-07 (D3, S11). Added "`kind` is never a variant tag" (X12). The JSON Lines probe changed from first key to key presence, because position is no longer pinned.
- 07 retired: discriminator-first conflicts with sorted serializers (X17).
- 08: the DET cell is the suffix regex `(_list|_array|List|Array)$`, and plurality moved to JUDGE (SCH U13, SCH D9). This answers the open question on plural calibration.
- 09: adopted the DOC U2 replacement (path-like data keys become a named array).
- 10: added JSON literal booleans (DOC U3). The help walk falls back to a `--help`-generated dump (DOC D6).
- 12: rule text names space-separated, zone-abbreviation and C-locale forms. The probe adopts the DOC D2 key and shape triggers, with the bare `at` alternative segment-anchored to avoid `format` and `flat`.
- 15: appended the X5 settings-document boundary (DOC F5, U12). The probe adopts the DOC D1 segment-anchored regex, extended with the wave-1 words `expires_in`, `retry_after`, `pause` and `wait`, so no prior coverage is lost.
- 17: applied the followup sharpening (wide-domain values become strings; reviver, `UseNumber` and `arbitrary_precision` are not substitutes). The NAME-28 token method became its verification (D23). The followup's "more than 15 significant digits" clause moved to 21, because a valid integer such as 9007199254740991 has 16 digits.
- 18: kept at SHOULD. The followup proposed MUST for emitted-document schemas, and the critic refused because 17 already bounds samples. The text takes the followup's node scope (nullable integers, `exclusiveMaximum`, narrow-format list), and the NAME-29 algorithm became its verification (D23). The fleet count was updated to 45.
- 19: applied the followup sharpening (bounded domain required; bounded counters stay numbers).
- 20: added the Python emitter recipe and the planted NaN/`1e400` strict-readable probe from the unminted SHAPE-33 (D8).
- 21: applied the followup sharpening (>15 significant digits become a string; no exponent on an integer field).
- 22: added `^sha\d+-` to the reject list (DOC D4) and the key trigger `(^|_)(sha\d*|shasum|hash|checksum|integrity)$` (DOC D5). The bare-hex length was widened to 40-128.
- 23: stated that it owns `$ref` typing for package references (D22).
- 24 retired as model common knowledge (conflicts section 5).
- 25: stated that it owns path classes (X4). Adopted the DOC U8 declaration-without-schema text, and added the caller-form clause and the volatile-field link that JDOC-SHAPE-20 now uses.
- 26: also flags U+FFFD (DOC D7). Added the `backslashreplace` recipe and the `bad\xff.md` fixture from SHAPE-33 (D8). Fleet row: `prose.py` violates.
- 27 added (followup): no duplicate keys (MUST), no `-0` (SHOULD). This is the duplicate-key owner (D6).
- 28 and 29 recorded as never minted (D23). The numbers are reserved.
- 30 added (followup): wide-domain test, JUDGE, SHOULD.
- 31 added (held-out DOC C2 + C5, MUST): one type and one grammar per key.
- 32 added (held-out DOC C3, SHOULD): no packed composites.
- Verdict: points 1-4 and 6-8 were updated for the merges, owners and boundaries. Point 7 records the numeric decision. Points 10 (value stability) and 11 (documented gaps) are new.
- Open questions: removed "JS/TS consumer numeric reality" (answered by the followup) and "plural heuristic calibration" (moot after SCH U13). Moved the followup's unmeasured items (Go/Java/.NET, Tauri bridge, VS Code Node, 45 against 52, file-index width) into Verdict 11. Added question 6 (`file_id`) and the per-key type-table research item.
- Deterministic checks: probes now use the FAM-GATE-07 loader with token hooks. Added G1 INFO, `did-not-run` and `unverified: reading heuristic` reporting. Usage exit uses the G2 phrase. The rows for retired rules were removed, and the probe rows for 27, 31 and 32 were added.
- 2026-12-11 held-out 2: JDOC-NAME-01: sample lint matches enum keys by last segment, with a wider key list. Why: DOC-2 D3.
- 2026-12-11 held-out 2: JDOC-NAME-06: added the `{text}`/`{bytes}` binary-slot exemption; sample lint row 06 now finds untagged unions by key-set comparison. Why: DOC-2 FP1, D2.
- 2026-12-11 held-out 2: JDOC-NAME-09: a data-keyed map holds data entries only, with a candidate scan. Why: DOC-2 N1 (accepted as an instance of class 17).
- 2026-12-11 held-out 2: JDOC-NAME-12: sample lint routes epoch numbers and numeric `time` values. Why: DOC-2 D6.
- 2026-12-11 held-out 2: JDOC-NAME-15: sample lint word list gains `since`, `ago`, `running_for`, `uptime`, `lifetime`, and `{secs, nanos}` objects. Why: DOC-2 D7.
- 2026-12-11 held-out 2: JDOC-NAME-16: display-string quantities are forbidden; new sample lint row 16; check class adds the sample lint. Why: DOC-2 N2 (accepted as an instance of class 16).
- 2026-12-11 held-out 2: JDOC-NAME-22: added the protocol-field ledger exemption; sample lint fires on bare hex only under a digest key, and on a `sha\d+` prefix elsewhere. Why: DOC-2 FP3, D4.
- 2026-12-11 held-out 2: JDOC-NAME-31: sample lint splits camelCase, widens the candidate values and confirms by JUDGE. Why: DOC-2 D1.

## Sub-artifacts

- [jsonspec-naming-and-encoding/key-and-enum-naming.md](jsonspec-naming-and-encoding/key-and-enum-naming.md): key case and charset, enum case, discriminators, collections, booleans, borrowed-vocabulary ledger, fleet census (N1-N19).
- [jsonspec-naming-and-encoding/scalar-encoding.md](jsonspec-naming-and-encoding/scalar-encoding.md): timestamps, durations, 2^53 integers, floats and NaN, identifier test, digests, binary, paths, with library behaviour measured (rules 1-21).
- [jsonspec-naming-and-encoding/followup-number-consumers.md](jsonspec-naming-and-encoding/followup-number-consumers.md): wave 2. Measured parser table (Python, Node, jq 1.6/1.7, serde_json, DuckDB), TC39 source text access, fleet wide-integer fields and JS consumers, and the 17/18/19/21 decision.
- [clijson-conflicts.md](clijson-conflicts.md): wave 2 critic. G1, X4, X5, X8, X12, X17, X18, D3, D6, D8, D18, D22, D23, the MUST budget and the per-topic instructions applied here.
- [clijson-heldout/json-documents.md](clijson-heldout/json-documents.md): held-out round on cargo, pip, uv, npm, ruff, gh and docker (F2, F5, U1-U3, U8, C2, C3, C5, D1-D5, D7).
- [clijson-heldout/json-schemas.md](clijson-heldout/json-schemas.md): held-out round on 18 foreign schemas (FP10, U13, D9; 01, 18 and 23 counts).
- [clijson-heldout/cli-arguments.md](clijson-heldout/cli-arguments.md): FP10 (borrowed formats scoped as whole documents).
- [jsonspec-presence-and-document-shape/followup-determinism-and-strict-parse.md](jsonspec-presence-and-document-shape/followup-determinism-and-strict-parse.md): the unminted SHAPE-33 emitter recipe, the `bad\xff.md` fixture and the `prose.py` lone-surrogate finding.
- [clijson-audit/json-output-contracts.md](clijson-audit/json-output-contracts.md): grounding. Measured ocx and grim `--format json` contracts, with enum, union, number, timestamp and digest counts.
- [clijson-audit/json-file-formats-and-schemas.md](clijson-audit/json-file-formats-and-schemas.md): grounding. 30 fleet schemas, on-disk timestamp shapes, key-case census per surface.
- [clijson-audit/config-inventory.md](clijson-audit/config-inventory.md): grounding. Gap rows B2, B3, B5, B7-B10, B20, B25-B27.
- [clijson-audit/scripts-and-secondary-clis.md](clijson-audit/scripts-and-secondary-clis.md): grounding. Python check-script JSON emitters and unitless `--timeout`.
- [clijson-topic-map.md](clijson-topic-map.md): rows M114-M131, the topic boundaries, and the Proposed artifact set (`json_sample_lint.py`, `schema_lint.py`, `vocabulary.toml`).

## Key sources

- RFC 8259 JSON (NaN not permitted, duplicate names, number interoperability, UTF-8): https://www.rfc-editor.org/rfc/rfc8259
- RFC 7493 I-JSON (2^53 bound, duplicate names MUST NOT, time profile, base64url): https://www.rfc-editor.org/rfc/rfc7493
- RFC 3339 date and time: https://www.rfc-editor.org/rfc/rfc3339
- RFC 9557 (2024; redefines `Z`, adds `[zone]` suffixes): https://www.rfc-editor.org/rfc/rfc9557
- RFC 6901 JSON Pointer (`~0`/`~1` escaping for ledger pointers): https://www.rfc-editor.org/rfc/rfc6901
- AIP-140 field names: https://google.aip.dev/140
- AIP-141 quantities (unit suffixes, `_count`): https://google.aip.dev/141
- AIP-144 repeated fields (plural, no parallel arrays): https://google.aip.dev/144
- Zalando RESTful API guidelines (rules 118, 120, 122, 144, 171, 235, 240): https://opensource.zalando.com/restful-api-guidelines/
- Kubernetes API conventions (`fooSeconds`, no floats, int64 bound, lists versus maps): https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md
- Azure API guidelines vNext (camel, `kind`, extensible enums; the counter-position): https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md
- Protobuf JSON mapping (int64 strings, `"3.5s"`; the rejected alternative): https://protobuf.dev/programming-guides/json/
- OpenAPI 3.1.1 data types (`int64` carries no precision note): https://spec.openapis.org/oas/v3.1.1.html#data-types
- TC39 JSON.parse source text access (stage 4; opt-in reviver `context.source`): https://github.com/tc39/proposal-json-parse-with-source
- Go 1.27 release notes (`encoding/json` v1 backed by v2; v2 rejects duplicate names): https://go.dev/doc/go1.27
- X ids (`id_str`, the 53-bit JavaScript limit): https://docs.x.com/resources/fundamentals/x-ids
- OCI image-spec descriptor (digest grammar): https://github.com/opencontainers/image-spec/blob/main/descriptor.md
- serde enum representations (internal tagging, untagged semantics): https://serde.rs/enum-representations.html
- Python `json` (`allow_nan`, `parse_constant`, `parse_int`, `object_pairs_hook`): https://docs.python.org/3/library/json.html
