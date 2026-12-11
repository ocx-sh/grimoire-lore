---
title: "Null, absent, empty and deterministic bytes in JSON documents a CLI emits"
topic: "Null policy, envelopes and determinism (JSON-PRESENCE)"
agent: research-worker (clijson program)
model: sonnet
date_researched: 2026-12-11
sources_count: 16
scope: |
  Covers how "no value" is encoded (null, absent key, [], ""), the two documented policies in the fleet
  (ocx omits, grim emits null), how to declare and enforce one policy per tool, and how optionality maps to
  LLM structured-output schemas.
  Does not cover version fields (JDOC-EVO), schema keywords (JSCH), or the full error-envelope shape beyond its
  presence rules. Byte determinism is covered only for presence and ordering; full canonical form is out of scope.
---

# Null, absent, empty and deterministic bytes

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [The standards disagree about what null means](#1-the-standards-disagree-about-what-null-means)
   2. [Style guides: omit vs null vs equivalence](#2-style-guides-omit-vs-null-vs-equivalence)
   3. [Serializer defaults decide the policy by accident](#3-serializer-defaults-decide-the-policy-by-accident)
   4. [Measured: ocx omits](#4-measured-ocx-omits)
   5. [Measured: grim emits null, and why](#5-measured-grim-emits-null-and-why)
   6. [Measured: the places both tools break their own policy](#6-measured-the-places-both-tools-break-their-own-policy)
   7. [Empty collections](#7-empty-collections)
   8. [Optional vs required-but-nullable in LLM structured outputs](#8-optional-vs-required-but-nullable-in-llm-structured-outputs)
   9. [Flipping presence is a breaking change](#9-flipping-presence-is-a-breaking-change)
   10. [Success, error and empty documents across a tool family](#10-success-error-and-empty-documents-across-a-tool-family)
   11. [Determinism of the bytes](#11-determinism-of-the-bytes)
   12. [Decision: one portable rule for two opposite tools](#12-decision-one-portable-rule-for-two-opposite-tools)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- There is no universal winner. Both "omit unset optionals" (ocx, Azure) and "always emit, use null" (grim) are defensible. What is indefensible is an undeclared mix.
- A tool must declare its presence policy in ONE place (a rule doc or a schema-level constant) and a check must enforce it. "Match the repo's declared policy" is the portable rule; the agent does not pick.
- A NEW tool with no declared policy defaults to **omit-when-unset, never null** (the ocx form). Reason: it is the Azure/Zalando-compatible default, it survives RFC 7396 merge-patch, and it maps cleanly to JSON Schema `required`.
- Exception to the default: a field whose "unset" and "not applicable" must be told apart from "older producer" justifies the always-present form (grim). That is a design reason, not a taste; write it in the policy doc.
- Meanings are fixed: `null` = applies but has no value / not applicable (null-policy tools only); absent = not applicable, unknown, or older producer (omit-policy tools); `[]` = applies and is empty; `""` = a real empty string, never a stand-in for unset.
- Never use `""` or `0` or `false` as a sentinel for "no value". The OpenAI doc itself warns `["string","null"]` still allows an empty string, so a sentinel is ambiguous ([OpenAI](https://developers.openai.com/api/docs/guides/structured-outputs)).
- A collection field is never `null`; it is `[]` (Zalando #124, grim `{"items": []}`) or, in an omit-policy tool, consistently one or the other, declared.
- Within one tool a field's presence rule is per field type, not per call: a field that is sometimes omitted and sometimes `null` is a defect.
- Flipping a field between omitted and emitted is a breaking change for consumers that treat presence as meaning ([AIP-180](https://google.aip.dev/180)); gate it with a schema diff.
- "Optional" has two incompatible meanings: key may vanish (ocx/serde `skip_serializing_if`, Anthropic structured outputs) vs required-but-nullable (grim, OpenAI strict mode). A schema generator must be told which one; do not hand-edit the output.
- OpenAI strict structured outputs require every property in `required` and optionality as `["T","null"]`; an agent emitting schemas for LLM output must transform ocx-style optionals into nullable-required ([OpenAI](https://developers.openai.com/api/docs/guides/structured-outputs)).
- Booleans are never null (Zalando #122); if "unknown" matters, use an enum with an explicit `unknown` arm.
- Two existing artifacts mix policies and need an exception ledger entry or a fix: grim's error document (omit-when-absent) inside a null-policy tool, and the index root file (`deprecated_message: null` required next to omitted `superseded_by`).
- Determinism needs fixed field order (declaration order in serde structs), sorted map keys, sorted set-like arrays, no timestamps from the wall clock in fixtures, and a golden-file diff; none of this is checked by a presence lint.
- Merge-patch input is the one place null means "delete" (RFC 7396, Azure, Zalando); never reuse a response schema as a patch schema.
- A deterministic check exists for each form: grep `skip_serializing_if` (null form: zero hits in the output module; omit form: every `Option` has it) and a JSON-sample walk for `null` (omit form: zero).

## Findings

### 1. The standards disagree about what null means

| Source | Null vs absent | Notes |
|---|---|---|
| [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396) JSON Merge Patch | `null` in a patch means "removal of existing values in the target"; absent means "leave alone" | Consequence: a merge patch cannot set a member to `null`. Pseudo-code: `if Value is null: if Name exists in Target: remove`. |
| [CloudEvents JSON format](https://github.com/cloudevents/spec/blob/main/cloudevents/formats/json-format.md) | null equals unset equals omitted for attributes: "Unset attributes MAY be encoded to the JSON value of `null`"; decoders treat null as omitted | `data` is the exception: explicit `null` payload is distinct from absent `data`. |
| [JSON:API 1.1](https://jsonapi.org/format/) | In PATCH, omitted attributes are unchanged: "The server MUST NOT interpret missing attributes as null values." Relationships: `null` is the empty to-one, `[]` the empty to-many | So absent, null and [] are three different facts. |
| [RFC 9535](https://www.rfc-editor.org/rfc/rfc9535) JSONPath | `Nothing` "is distinct from any JSON value, including `null`"; `null` "is not taken to mean undefined or missing" | `$.c[?@.d==null]` selects nothing when `d` is missing. A query tool (jq, JSONPath) CAN tell null from absent, so a consumer script that filters with `== null` silently misses omitted keys. |

Takeaway: absent and null are only equivalent by local agreement. The only standard that makes them equivalent for emitters is CloudEvents; merge-patch and JSON:API make them differ on INPUT.

Correct (omit policy, ocx): `{"schema_version":1,"name":"cmake"}`
Correct (null policy, grim): `{"name":"cmake","armed":null}`
Incorrect (mixed): `{"name":"cmake","armed":null,"hint":"x"}` where `hint` is sometimes missing, in a tool that declares null-always.

### 2. Style guides: omit vs null vs equivalence

- Azure: "DO NOT send JSON fields with a null value from the service to the client", and "Semantically, Azure services treat a missing field and a field with a value of null as identical". Null accepted only for PATCH with merge-patch ([Azure guidelines](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md)). `nextLink` is omitted on the last page, not `null`.
- Zalando (checked against the current page; numbering differs from some memory): #123 "MUST use same semantics for null and absent properties" (only exception: merge-patch); #122 "MUST not use null for boolean properties"; #124 "SHOULD not use null for empty arrays" ([Zalando](https://opensource.zalando.com/restful-api-guidelines/)).
- Kubernetes: optional fields carry `+optional` and are usually pointers with `omitempty`; `+nullable` exists but "Avoid designing APIs that require the distinction between unset and `null`"; `bool` should be a pointer with `omitempty` so false is distinguishable from unset ([API conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)).
- Google AIP-149: field presence tracking (proto3 `optional`) "should only ever be used for integers and floats" when default-vs-unset matters; adding or removing `optional` on an existing field is backwards incompatible ([AIP-149](https://google.aip.dev/149)).

Three of four guides converge on "treat null and absent as equal; prefer omit on output". grim deliberately diverges to preserve the "older producer" signal (finding 5).

### 3. Serializer defaults decide the policy by accident

| Library (version/era) | Default for None/nil | How to flip |
|---|---|---|
| serde_json (Rust) | `Option::None` serializes as `null` | `#[serde(skip_serializing_if = "Option::is_none")]` per field ([serde field attrs](https://serde.rs/field-attrs.html)) |
| schemars 1.x (1.2.3 at fetch) | `Option<T>` becomes `anyOf: [T, {type: null}]`, property left out of `required` ([schemars](https://docs.rs/schemars/latest/schemars/)) | The generated schema says "may be null" even when serde omits it; ocx lint L03 exists to catch this (finding 4). |
| Go `encoding/json` v1 | nil slice or map marshals to `null` | `omitempty`/`omitzero` |
| Go `encoding/json/v2` (experimental since Go 1.25, `GOEXPERIMENT=jsonv2`) | nil slice/map marshals to `[]` / `{}`; `omitempty` redefined to omit anything that encodes as empty (`null`, `""`, `[]`, `{}`) ([Go blog](https://go.dev/blog/jsonv2-exp)) | v2 is still opt-in as of this research; code written for v1 and v2 will differ on nil slices. |
| pydantic v2 | `None` is emitted | `model_dump(exclude_none=True)`; `exclude_unset` and `exclude_defaults` are different knobs and are not the same as exclude_none ([pydantic](https://pydantic.dev/docs/validation/latest/concepts/serialization/)) |

Practical hazard: Go v1 `null` for an empty list is the classic way a Go tool violates Zalando #124 without anyone choosing it. In Go, initialize slices (`make([]T, 0)`) on output structs.

### 4. Measured: ocx omits

Measured 2026-12-11 against `/home/mherwig/dev/ocx-sh/ocx`:

- Policy declared in one table: `.claude/rules/subsystem-interface-contract.md:31` row IC-04 "Unset optionals are omitted; `null` is never emitted outside opaque payloads", enforced by lint **L03** "no null outside opaque leaves" (`crates/ocx_sdkgen/src/lint.rs:68`; checks `type` array containing `"null"`, `type: "null"`, and `null` in enum values).
- `skip_serializing_if` use in `crates/ocx_cli/src/api/data/*.rs`: 214 `Option::is_none`, 30 `Vec::is_empty`, 2 `BTreeMap::is_empty`, 2 `Not::not`. Audit count: 169 of 172 `Option` pub fields omit; the 3 exceptions are documented ([json-output-contracts.md](/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-output-contracts.md)).
- Published report schema contains 0 `null`. A field is optional exactly iff serde may omit it (527 required, 319 optional of 846).
- Caveat: my regex pass over the same directory finds only 19 of 103 `pub x: Vec<...>` fields with an adjacent `Vec::is_empty` skip. So in ocx most collections are always present (possibly `[]`) and only a minority are omitted when empty. The "empty means omitted" reading is wrong for ocx; the policy is "omit unset Option", not "omit empty".

### 5. Measured: grim emits null, and why

- 70/70 `Option` pub fields in `src/api/` serialize as explicit `null`. `skip_serializing_if` is absent from the report structs (7 mentions in `src/api/` are all comments or tests that state the ban; `grep -rn skip_serializing_if src/api | wc -l` = 7). The 209-plus occurrences live outside `src/api/` (core types, error types).
- Reasons, verbatim:
  - `src/api/install_report.rs:33`: "`armed` is **always present and `null`** for every non-hook kind rather than skipped: `skip_serializing_if` is banned in `src/api/` because an absent key cannot be told apart from an older grim. For a hook it is a possibly-empty array — `[]` means the hook installed but armed nowhere, which is a different fact from `null` (not applicable)."
  - `src/api/context_report.rs:454`: unfiltered registry entry is `[]`, never a missing key, "a consumer must be able to tell 'no filter' from 'older grim'".
  - `docs/src/content/docs/json-interface.md:1311-1335` (`#null-policy`): optional fields are always present; `null` = not applicable; missing key = older grim; list fields use `[]` the same way; new fields only appear in minor releases and readers ignore unknown fields.
- This is a coherent design: it substitutes key-presence for a version field. It only works if EVERY optional field follows it, which is why the ban is blanket.
- Three-way meaning the grim doc and code establish: `null` = not applicable, `[]` = applies, empty, missing key = older producer. Under that reading, a four-way table (null, absent, [], "") is closed.

### 6. Measured: the places both tools break their own policy

- grim error document (`json-interface.md#error-document`): live probe `grim --format json status` in a directory without config prints `{"error":{"code":"not-found","exit":79,"message":"…","reason":"no-config"}}`. `reason`, `retryable`, `forceable`, `hint` are "additive and omit-when-absent" (`json-interface.md:1223`). So grim's error object is an omit-policy island inside a null-policy tool. The doc justifies it per field ("present only when `reason` is present and that specific reason is retryable"), but no check lists it as an exception.
- grim `fetch` payload: three untagged shapes omit empty fields (documented exception, `json-interface.md:1040-1052`).
- grim `search` JSON includes `"error": null` per source and `"ok": true`: the null form inside report rows, consistent with policy.
- grim `context` emits 7 `null` values (audit: `lock_error`, `offline_source`, `generation`, `last_error` x2, `retry_after` x2).
- index root files (`/home/mherwig/dev/ocx-sh/index/p/<ns>/<pkg>.json`, `schema/root.schema.json`): measured 152 files; all 152 carry `"deprecated_message": null`; `deprecated_message` is in `required` with type `["string","null"]`; and 152 of 152 omit `superseded_by`, whose schema also allows null but whose description says "Omitted (or null) when unset". One file, two policies for two optional fields. This conflicts with ocx IC-04 (the index is an ocx-family tool) and is a human-governed file, not a report; the right resolution is to declare the file class (governance file: required-nullable) in its own policy doc, because IC-04 covers command output only.
- ocx exceptions: the 3 `config_why.rs` `Option` fields (`seed`, `chain`, `fallback`) are not skipped at the attribute but documented as omitted at `config_why.rs:143` (audit); this is a policy statement stored in a doc comment, not a machine-checkable ledger.

### 7. Empty collections

- grim: `items` is always present; an empty result is `{"items": []}` (`json-interface.md:71`). Live probe confirmed: `grim --format json search zzzznonexistent` returns `{"items": [], "sources": [...]}`; sources keep telling the caller whether emptiness is "none found" vs "source failed" (`ok`, `error`, `capped`). Rule underneath: an empty list must be distinguishable from a failed or partial list.
- ocx: list root `{schema_version, items}` (IC-03, lint L13); nested collections use plural nouns. Most Vec fields are always present (84 of 103 by regex); 19 are omitted when empty.
- Standards: Zalando #124 says `[]` not `null`; Azure omits `nextLink` on the last page rather than sending null; JSON:API uses `[]` for empty to-many and `null` for empty to-one.
- Go v1 produces `null` for a nil slice, v2 produces `[]` ([Go blog](https://go.dev/blog/jsonv2-exp)); this is why the check for "no null for collections" should be a sample walk, not a code read.

Rule of thumb: a field whose type is a collection is NEVER `null`. It is `[]` (always-present form) or absent (omit form, only if that collection field is declared omit-when-empty). A consumer must never need to handle three states for a list.

### 8. Optional vs required-but-nullable in LLM structured outputs

- OpenAI strict mode: "All fields must be required"; optional is emulated with a union with `null` (`"type": ["string","null"]`), and the doc warns this alone still allows an empty string, so tell the model when to return null. `additionalProperties: false` must be set on every object ([OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)).
- Anthropic structured outputs (`output_config.format` with `type: json_schema`): `required` and `additionalProperties` (must be `false`) are supported; `anyOf` is supported with limits; `oneOf`, `not`, and recursive schemas are not. SDK helpers transform schemas: they add `additionalProperties: false` to all objects and strip unsupported constraints (`minimum`, `maxLength`, ...) into the description. The SDK mappings are not uniform: PHP maps nullable types to optional fields; the Java SDK says "`@JsonProperty(required = false)` ... is ignored. Class-derived schemas always mark all properties as required" ([Anthropic structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)). I could not read the page's final "Not supported" list (truncated by the fetch tool), so treat any claim about nullable-union limits as unverified.
- Mapping of the two repository policies to LLM schemas:

| Repo policy | Wire form | Schema for the LLM |
|---|---|---|
| ocx omit | key may vanish | not in `required`, no null | NOT acceptable to OpenAI strict; convert: add to `required`, add `"null"` to `type` |
| grim null | required, value may be null | in `required`, `type: [T, "null"]` | Already the OpenAI shape |
| Anthropic | accepts either | choose per SDK helper | Prefer the required-nullable shape for portability across both providers |

Consequence: a schema the tool publishes for ITS output (ocx form) is not the schema it should hand to an LLM; keep the LLM-facing schema generated, not copied.
Caveat: an LLM given `["string","null"]` may return `""` where `null` was meant; the property description must say "null when unknown, never empty string".

### 9. Flipping presence is a breaking change

- AIP-180: "APIs must not change the way a field with a default value is serialized"; changing a default is breaking ([AIP-180](https://google.aip.dev/180)). Clients may treat presence as meaningful.
- AIP-149: adding or removing `optional` on an existing field is backwards incompatible ([AIP-149](https://google.aip.dev/149)).
- grim's null policy is explicitly built so that presence has meaning: new key = new producer. So even ADDING a field is meaningful there, and REMOVING `skip_serializing_if` from a field that omitted is a visible change.
- ocx handles the same by `schema_version` bump per root with a ledger (audit); that is the JDOC-EVO topic.

Concrete breaking flips, each checkable by schema diff or sample diff:
- omit to null (or null to omit) on an existing field;
- `[]` to omitted on an existing collection field;
- required to optional (consumers that index the key crash);
- null to non-null value type change.

### 10. Success, error and empty documents across a tool family

| Case | ocx | grim | Portable statement |
|---|---|---|---|
| Success | object root with `schema_version`; list root `{schema_version, items}` | report object; list root `{items: [...]}` | Success document has a stable root type: object always, never a bare array. |
| Empty | `items: []` | `{"items": []}` + siblings | Empty list is `[]` in the same key, never `null`, never a different shape. |
| Error | error document with class slug (separate topic) | `{"error": {code, exit, message, [reason, retryable, forceable, hint]}}` | Top-level key `error` marks error; no success root has a top-level `error` key (ocx lint: "no top-level `error`"). |
| Partial | report + non-zero exit (grim: three commands, `json-interface.md#exit-interplay`) | same | Non-zero exit does not imply the error document; consumer parses by shape, not by exit code. |

The two tools already agree on envelope facts that matter more than the null fork: `items` always present on lists, `error` top-level key reserved. The presence fork is a policy difference inside rows, not between envelopes.

### 11. Determinism of the bytes

Presence policy and byte determinism are separate. Items that make bytes reproducible and are cheap to check:
- Struct field order is declaration order in serde (stable); do not use `HashMap` for output maps (iteration order differs per process); use `BTreeMap` or sort. grim sorts arrays by documented keys (`reaped_clients` sorted client names, `export` items ordered by plugin then client).
- Arrays that are sets are sorted by a documented key; arrays that are sequences keep their meaning (e.g. `paths` chain root first).
- No wall-clock or random values in fixtures used by golden tests.
- Pretty vs compact output is a formatting choice; pick one per mode and never vary it by TTY without saying so.
- Go: `encoding/json` v1 sorts map keys; v2 does not guarantee that unless `Deterministic(true)` is set (check the v2 docs when adopting; I did not verify the option name this session).

A byte-level check: run the command twice (and once with `LC_ALL`, `TZ` altered), diff the outputs after redacting declared volatile fields.

### 12. Decision: one portable rule for two opposite tools

Default for a new tool (no declared policy): omit unset optionals, never emit null, collections always present as `[]`, booleans never null. Rationale: three of four style guides, simplest schema, matches the larger share of the fleet's code (ocx, indexer reports).

Rule for an existing tool: read its declared policy (one place), follow it, and never "fix" the other direction. The declaration is a short block in the repo's interface-contract rule or JSON doc:

```
Presence policy: omit | null
Collections: always-present-[] | omit-when-empty
Exceptions: <file or type> <reason>
```

What the rule tells an agent:
- Editing grim: every new `Option<T>` field in `src/api/` serializes as `null` when unset; do NOT add `skip_serializing_if`; list fields are `Vec<T>` always present and `[]` when empty; document the field in `json-interface.md`; the error object's `reason`, `retryable`, `forceable`, `hint` stay omit-when-absent (documented exception).
- Editing ocx: every new `Option<T>` pub field in `crates/ocx_cli/src/api/data/*.rs` gets `#[serde(skip_serializing_if = "Option::is_none")]`; the generated schema must not contain `null` (L03); do not add `null` to a field to "match grim".
- Editing the index root or another human-governed file: follow that file's schema (`deprecated_message` required, nullable); do not apply the report-output rule to it.

## Normative guidance candidates

1. **Declare the presence policy once.**
   - Rule: Each tool that emits JSON states `presence: omit|null`, collection rule, and exceptions list in exactly one document within the repo (e.g. the interface-contract rule or JSON interface doc).
   - Rationale: agents copy from the nearest example; one authoritative place stops drift.
   - Verify: open the file named in the repo's CLAUDE.md or rules index; count declarations (must be 1).
   - Check class: **deterministic**. Probe: grep. Algorithm: `grep -rEn "^(Presence policy|Null policy|IC-04)" <docs and rules dirs>`; pass if exactly one defining hit and the value matches `omit|null`.

2. **Omit-policy repos: every Option output field is skipped when None.**
   - Rule: In an omit-policy tool, every `Option<_>` field of a type under the output module has `skip_serializing_if = "Option::is_none"`.
   - Rationale: otherwise `null` leaks (serde default) and schemars advertises `anyOf null`.
   - Verify: static source parse.
   - Check class: **deterministic**. Probe: static source parse. Algorithm: for each `pub <name>: Option<` in the output dir, look back at the contiguous attribute lines (multi-line aware, use `syn` or a regex that spans `#[serde(` to `)]`); fail if none contains `skip_serializing_if` and the field is not in the exceptions list. (A single-line regex misses multi-line attributes: the 169/172 count above was undercounted for exactly that reason.)

3. **Null-policy repos: skip_serializing_if is banned in the output module.**
   - Rule: In a null-policy tool, zero `skip_serializing_if` occurrences in the output module except entries in the exceptions list.
   - Rationale: grim's whole presence signal depends on blanket coverage.
   - Verify: `grep -rn skip_serializing_if src/api/ | grep -v '^\S*:\s*[0-9]*:\s*//'` returns only comment lines.
   - Check class: **deterministic**. Probe: grep. Algorithm: grep for the attribute outside comments in the output dir; allowlist exceptions by `file:field` in the policy doc; non-empty remainder fails.

4. **No null in output samples (omit policy).**
   - Rule: Captured JSON samples of every command contain zero `null` outside declared opaque leaves.
   - Rationale: enforces rule 2 on actual bytes, including runtime paths a source parse misses.
   - Verify: run the sample walk in CI.
   - Check class: **deterministic**. Probe: JSON sample validation. Algorithm: walk each captured document recursively; collect JSON pointers whose value is `null`; subtract allowlisted pointers; fail on remainder. (`jq -e '[.. | nulls] | length == 0'` for the global case.)

5. **Null-policy repos: every declared optional key is present in every sample.**
   - Rule: For every command and fixture, keys listed in the schema or doc as optional appear in the output with `null` when unset.
   - Rationale: absent key means "older producer"; accidental omission fakes that signal.
   - Verify: sample presence walk against the field list from the doc or schema.
   - Check class: **deterministic**. Probe: JSON sample validation. Algorithm: build the key set from the struct (serde-derived schema with all fields marked `required`) or from the doc table; for each captured output verify each key is present; fail if missing.

6. **Collections are never null.**
   - Rule: A field typed as array is `[]` when empty; never `null` (both policies). In omit-policy tools, a collection may be omitted only if declared in the exceptions list.
   - Rationale: Zalando #124; saves consumers a third state; Go v1 nil slice emits null.
   - Verify: sample walk plus a Go-specific grep.
   - Check class: **deterministic**. Probe: JSON sample validation. Algorithm: using the schema (or struct types), for every array-typed pointer assert value is `array` or the key is absent only if on the exceptions list. For Go sources add `grep -rEn "var [a-z]+ \[\][A-Za-z.]+$"` in output builders as a hint, not proof.

7. **Booleans are never null and never omitted-for-false in a way that hides meaning.**
   - Rule: A `bool` output field is always present as `true`/`false`, unless the tool's exceptions list says "omit when false". If a third state exists, use an enum with an `unknown` arm.
   - Rationale: Zalando #122; grim's `retryable: true` omit-when-false pattern is documented and must stay explicit.
   - Verify: grep for `Option<bool>` in output types; each hit needs a documented reason.
   - Check class: **deterministic**. Probe: grep. Algorithm: `grep -rn "Option<bool>" <output dir>`; fail unless the line is in the exceptions list.

8. **`""` is a value, never a sentinel.**
   - Rule: An output string field that can be unset is `Option<String>`/nullable, not `String` with `""`.
   - Rationale: the empty string is a legal value for many fields; OpenAI notes null-or-string still permits empty string, so sentinels make LLM output ambiguous.
   - Verify: reviewer reads each `String` field with a doc or schema description containing "empty if", "blank", "none".
   - Check class: **judgment**. Heuristic: "sentinel reading". Question: does the doc say any value (`""`, `0`, `-1`, `"none"`) means "no value"? If so, flag it.

9. **Meanings of the four empties are fixed per tool.**
   - Rule: The policy doc defines, in one table, `null`, absent, `[]`, `""` for that tool. Defaults: null = applies but no value / not applicable (null-policy only); absent = not applicable or unknown (omit-policy) or older producer (null-policy); `[]` = applies and is empty; `""` = a real empty string.
   - Rationale: grim documents this triple; ocx does not, and agents guess.
   - Verify: the table exists; each new optional field's doc entry names which state it uses.
   - Check class: **judgment**. Heuristic: "four-state table". Question: for the field I am adding, which of the four states can a consumer observe and what does each mean?

10. **Never flip presence on an existing field without a version or ledger entry.**
    - Rule: A diff that changes a field between omitted and emitted, between `[]` and omitted, or between required and optional, is a breaking change and requires the tool's evolution mechanism (ocx: `schema_version` bump plus ledger; grim: not allowed, additive only).
    - Rationale: AIP-180 and AIP-149 call presence changes breaking.
    - Verify: schema diff on every PR.
    - Check class: **deterministic**. Probe: schema diff. Algorithm: generate the schema at base and head (ocx: baseline differ exists; grim: from serde structs with `schemars` once available); compare the `required` set and nullable markers per property; any change on a property present in both is a failure unless the ledger names it.

11. **Optional means one thing per schema.**
    - Rule: In a published schema, "optional" is either not-in-`required` (omit form) or in-`required` with a null union (null form), never both for one field class, and the choice matches the policy block.
    - Rationale: mixed forms break codegen and LLM schemas.
    - Verify: schema lint.
    - Check class: **deterministic**. Probe: schema lint. Algorithm: for each property with `type` containing `"null"` or `anyOf` with `{type:null}`, require it in `required` (null form) or forbid altogether (omit form); fail on mismatch.

12. **LLM-facing schemas are generated, not copied.**
    - Rule: When a CLI schema is handed to an LLM structured-output API (OpenAI strict, Anthropic json_schema), generate a derived schema: every property in `required`, optional ones as `[T,"null"]`, `additionalProperties:false` on every object, no `oneOf` (Anthropic), no recursion.
    - Rationale: strict mode rejects absent-by-design optionals; pre-fix the failure appears at request time.
    - Verify: lint the derived schema.
    - Check class: **deterministic**. Probe: schema lint. Algorithm: walk the schema: every object has `additionalProperties:false`; `set(properties) == set(required)`; any property that was optional in the source has `null` in its `type` or an `anyOf` null arm; no `oneOf`/`not`; fail otherwise.

13. **Write-side exceptions: null means delete only on patch inputs.**
    - Rule: A schema used for merge-patch input may use `null` as "delete"; output types and response schemas must not be reused for patch input.
    - Rationale: RFC 7396, Azure, Zalando agree; a merge patch cannot set a value to null.
    - Verify: grep for patch/merge schemas sharing a type with a response.
    - Check class: **judgment**. Heuristic: "dual use". Question: is this struct both deserialized from user patches and serialized in responses? If yes, split.

14. **Exceptions are a ledger, not a comment.**
    - Rule: Every place that deviates from the declared policy (grim error `reason`/`retryable`/`forceable`/`hint`, grim `fetch`, index `deprecated_message`) is listed in the policy doc's exceptions list with a one-line reason; the check scripts read that list.
    - Rationale: doc-comment exceptions (ocx `config_why.rs:143`) cannot be enforced.
    - Verify: for each deviation the lint reports, a matching entry exists.
    - Check class: **deterministic**. Probe: static source parse plus doc parse. Algorithm: extract exceptions list (`file:field` lines) from policy doc; run rules 2/3/4 and subtract; any unmatched hit fails; any list entry with no matching code is stale and also fails.

15. **Error documents obey the tool's presence policy except where the exceptions list says otherwise.**
    - Rule: A new error-object field either follows the tool policy or is in the exceptions list; success roots never carry a top-level `error`.
    - Rationale: grim's error object is an omit island; an agent adding `hint` as `null` breaks "present only when" contracts.
    - Verify: grep success roots for a top-level `error`; read the exceptions entry.
    - Check class: **deterministic**. Probe: JSON sample validation. Algorithm: for each success sample assert `"error" not in root`; for each error sample assert required keys `code`, `exit`, `message` and that only listed optional keys appear.

16. **Output is byte-stable.**
    - Rule: Running the same command twice on the same input produces identical bytes after removing declared volatile fields; map keys are sorted or ordered by declaration; set-like arrays are sorted by a documented key.
    - Rationale: diffable, cacheable, golden-testable output.
    - Verify: double-run diff in a test.
    - Check class: **deterministic**. Probe: sample diff. Algorithm: run twice (second with shuffled env vars like `HOME` order does not matter, but `LC_ALL`, `TZ` differ), redact pointers listed as volatile, `cmp` the rest; also grep output modules for `HashMap`/`HashSet` and fail unless converted to a sorted collection before serialization.

17. **Empty means empty, not failed.**
    - Rule: An empty list result carries enough sibling data (status, sources, counts) so a caller can tell "nothing matched" from "a source failed or was capped".
    - Rationale: grim `sources[]` with `ok`, `error`, `capped`.
    - Verify: for list commands that can partially fail, sample an induced failure.
    - Check class: **judgment**. Heuristic: "empty-vs-failed". Question: if the result is `items: []`, can the consumer tell the cause without parsing stderr?

## AI-agent angle

What an LLM gets wrong when DESIGNING:
- Copies the previous tool's convention: adds `skip_serializing_if` to grim or `null` to ocx. Smallest check: rule 2 or 3 (grep on the output module) in CI or pre-commit.
- Uses `""` or `0` as "none". Check: rule 8 reading question; grep a doc table for "empty if".
- Emits `null` for an empty list (especially Go v1 nil slices). Check: rule 6 sample walk.
- Treats `Option<bool>` or tri-state booleans casually. Check: grep `Option<bool>` (rule 7).
- Documents "optional" without saying which kind. Check: rule 11 schema lint.
- Hands the CLI schema directly to OpenAI strict mode. Check: rule 12 lint (`set(properties) == set(required)`).
- Adds a field to a null-policy tool without making it always present, then claims it is "additive". Check: rule 5.

What an LLM gets wrong when CALLING:
- Tests `.field == null` (jq, JSONPath) to detect an unset value; absent keys fail the test (RFC 9535 `Nothing` vs null). Mechanical fix: write `(.field // null) == null` or `has("field")`; check by a jq lint in agent scripts: grep `== null` without `//`.
- Reads `reason` or `retryable` without checking presence. Check: a consumer test with an error sample lacking those keys.
- Assumes every field is present across versions. Fix: tolerate unknown and missing optional keys; check by running consumers against samples from the baseline version.
- Parses stdout when exit is non-zero and assumes an error document. Check: shape sniff (`has("error")`), not exit code.
- Treats `[]` as failure. Check: induced-empty sample.

## Contested / evolving

- **Omit vs null on output.** Azure, Zalando, CloudEvents, and Kubernetes lean toward "treat as the same, prefer omit"; grim argues the other way for forward-compat. Trend as of 2026: guides stay omit-leaning; LLM structured outputs (OpenAI strict mode) push toward required-nullable, so many new schemas ship the null form for LLM-bound documents. Not resolved; the portable answer is "declare per tool".
- **Go JSON v2.** Still experimental in Go 1.25 behind `GOEXPERIMENT=jsonv2` at fetch time ([Go blog](https://go.dev/blog/jsonv2-exp)); when it stabilizes, nil-slice output flips from `null` to `[]` by default, which is itself an AIP-180 style flip. Pin behavior in tests before upgrading.
- **schemars 1.x `Option` mapping.** `anyOf` with `{type:null}` (1.x docs) versus the `type: ["T","null"]` array form used in older generators; ocx's L02 forbids type arrays and L03 forbids null for outputs. Stay aware that both input schemas (TOML-describing) carry null unions that mean "optional", not "JSON null" (audit: ocx 107 type arrays + 57 anyOf null; grim 78 + 27).
- **Anthropic structured-outputs optionality.** SDK helpers differ (PHP optional; Java forces all required); the page's final "Not supported" list could not be read in full here; re-check before relying on nullable-union limits.
- **AIP-149 vs Kubernetes on presence.** Google limits presence tracking to numerics; Kubernetes uses pointers broadly and `+nullable` sparingly. Not an output-format rule for CLIs, but agents will cite one or the other.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://www.rfc-editor.org/rfc/rfc7396 | JSON Merge Patch | RFC, 2014 | The definition of null as delete; why null cannot be a value in a patch |
| https://github.com/cloudevents/spec/blob/main/cloudevents/formats/json-format.md | CloudEvents JSON format | spec, current main | Only major spec that makes null equal omitted for attributes, with `data` exception |
| https://jsonapi.org/format/ | JSON:API 1.1 | spec, 1.1 | Missing is not null in PATCH; `null` vs `[]` for empty relationships |
| https://www.rfc-editor.org/rfc/rfc9535 | JSONPath | RFC, 2024 | `Nothing` is distinct from null; consumer query behavior |
| https://google.aip.dev/180 | Backwards compatibility | Google AIP, current | Changing serialization of default-valued fields is breaking |
| https://google.aip.dev/149 | Optional fields / presence | Google AIP, current | When presence tracking is justified; adding `optional` is breaking |
| https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md | Azure REST guidelines | vNext, current | Never send null; null only in merge-patch requests; omit `nextLink` |
| https://opensource.zalando.com/restful-api-guidelines/ | Zalando REST guidelines | current | #122 no null booleans, #123 null equals absent, #124 no null for empty arrays |
| https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md | Kubernetes API conventions | current | `+optional`, `+nullable`, pointer and `omitempty` rules |
| https://go.dev/blog/jsonv2-exp | Go encoding/json/v2 experiment | Go 1.25 era | v1 vs v2 nil slice behavior, omitempty redefinition |
| https://serde.rs/field-attrs.html | serde field attributes | current | `skip_serializing_if`, `default` semantics |
| https://docs.rs/schemars/latest/schemars/ | schemars (1.2.3 at fetch) | 1.x | How `Option<T>` becomes `anyOf` null and leaves `required` |
| https://pydantic.dev/docs/validation/latest/concepts/serialization/ | pydantic v2 serialization | v2 | `exclude_none` vs `exclude_unset` vs `exclude_defaults` |
| https://developers.openai.com/api/docs/guides/structured-outputs | OpenAI structured outputs | 2026 | All fields required; null union for optional; `additionalProperties: false` |
| https://platform.claude.com/docs/en/build-with-claude/structured-outputs | Anthropic structured outputs | 2026 | Supported schema subset, SDK transformation, per-SDK optional mapping |
| /home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/json-interface.md | grim JSON interface doc (local) | 0.16.x | `#null-policy` (1311-1335), error document, exit interplay |
| /home/mherwig/dev/ocx-sh/ocx/.claude/rules/subsystem-interface-contract.md | ocx interface contract (local) | current | IC-04 and lint codes |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-output-contracts.md | fleet audit | 2026-12 | Counts for ocx 169/172 and grim 70/70 |
