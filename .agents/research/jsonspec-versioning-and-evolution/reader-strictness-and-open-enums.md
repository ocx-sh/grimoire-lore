---
title: "Reader strictness and open enums: unknown members, unknown enum values and duplicate keys per document class"
topic: "JSON versioning and reader strictness (clijson, domain B)"
agent: research-worker (sonnet), clijson program
model: sonnet
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers how a reader treats unknown members, unknown enum values and duplicate keys, decided per document class
  (human-written config, tool-written lock/state, tool output read by agents, fleet-wide wire files), with fleet
  measurements taken on 2026-12-11 (ocx 0.6.8, grim 0.16.0).
  Does not cover how a schema expresses closure (JSCH), the version-declaration field name, or which changes force a
  version bump (sibling documents in this directory).
---

# Reader strictness and open enums

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. The two doctrines and why neither wins globally
   2. Fleet measurement: counts and policy comments
   3. Fleet measurement: reader reactions (scratch experiments)
   4. The index split: writer-strict, reader-tolerant
   5. Unknown enum values: open vs closed
   6. Duplicate keys
   7. Library switches (serde, System.Text.Json, pydantic, protobuf, Kubernetes)
   8. Typo suggestions for strict readers
   9. The document-class decision table
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Strictness is a property of the document class, not of the tool or the language. Decide it with the document-class test (Finding 9) before writing a deserializer attribute.
- Human-written, single-version config or manifest: reject unknown members, and name the nearest valid key in the error. A typo that silently does nothing is the worst failure of a tolerant config reader.
- Tool-written lock or state that the same tool rewrites: refuse a document it does not fully understand, and say "written by newer X, upgrade X". Ignoring an unknown member and then rewriting the file destroys that member.
- Tool output read by agents and wire files read by many versions: readers ignore unknown members and keep unknown enum values verbatim. The writer side stays closed (golden schema, CI) so drift is caught where it is made.
- Never make a document class tolerant on the read side without also making the writer strict. Tolerant-read plus loose-write is protocol decay ([RFC 9413 4.1](https://www.rfc-editor.org/rfc/rfc9413.html)).
- Enums an agent or script receives are open: a reader maps an unknown value to an explicit unknown arm that carries the raw string. Enums a human types are closed: reject with the list of valid values.
- Adding an enum value to an output is additive only if the contract says readers must fall back. Without that sentence (or `x-extensible-enum` style marker), it is a breaking change for exhaustive readers.
- Duplicate keys are an error in every class. JSON parsers disagree on them (RFC 8259 says "unpredictable"), and the disagreement is an exploit class. Measured here: Python, Node and jq silently keep the last value; TOML readers in ocx and grim reject.
- `deny_unknown_fields` cannot be combined with `flatten` in serde; a closed container nested under a flattened one is a latent compile or runtime gap. Check the combination, not just the attribute count.
- `#[serde(other)]` only works on a unit variant of an internally or adjacently tagged enum and drops the raw tag. Use it only when the value is not needed; otherwise use a `Unknown(String)` arm.
- `#[non_exhaustive]` is a compile-time contract for Rust callers of a library, not a wire policy. It does not make deserialization open.
- Do not put a version gate after the field parse. Probe the version member first, so a newer file produces "needs newer X" rather than "unknown field". Measured: grim does this for lock, ocx does not.
- Strict-by-default `additionalProperties:false` on a schema that editors consume is wrong for fleet-shared files. SchemaStore forbids it by default; use it for files the tool alone writes.
- Every strict class needs a fixture pair: one document with an added field, one with a typo key, one with a duplicate key; the expected exit code and message are pinned.
- Offer an opt-in strict lint for tolerant classes (`check`/`lint` command or a Warn level), instead of making the runtime reader fail.
- ocx's three-lane evidence is the model to copy: tolerant `config.toml` and index root, strict `ocx.toml` and `ocx.lock`, open unions with an unknown arm in `--format json` reports (15 arms, 4 `synthetic_unknown_*` conformance cases).

## Findings

### 1. The two doctrines and why neither wins globally

**Tolerant reader.** Fowler (9 May 2011): consumers should "extract only the data they need, ignore anything unexpected" so providers can add fields without breaking clients; he advises against bindings generated from the full schema ([Fowler, Tolerant Reader](https://martinfowler.com/bliki/TolerantReader.html)). RFC 7493 (I-JSON, March 2015) makes this normative for its profile: members whose names are unrecognized MUST be ignored (section 4.2) ([RFC 7493](https://www.rfc-editor.org/rfc/rfc7493.html)).

**Strict parse at the boundary.** King (2019-11-05): parse once at the edge into a precise type so "failure due to invalid input can only happen in the first phase" ([Parse, don't validate](https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/)). Strictness about the shape of what you consume is compatible with this; strictness about members you have no use for is a separate choice.

**The IAB position (RFC 9413, June 2023).** "Ignoring faulty or ambiguous input is almost always the incorrect solution" (2.1); tolerance accumulates as "protocol decay" (4.1); extension points need "clear rules for the handling of elements like new messages or parameters" so additions are expected rather than tolerated (2.2); "accidentally excluding unexpected participants is not usually a good outcome" (5.2) ([RFC 9413](https://www.rfc-editor.org/rfc/rfc9413.html)). Reading it correctly: tolerance is allowed where the spec defines it as the extension rule; undefined tolerance is the failure.

**Reconciliation.** Tolerate exactly what the spec says is extensible (new members of an output, new enum values of a response) and be strict about everything else (typos in what a human wrote, malformed values, duplicate keys). The document class tells you which sentence your spec contains.

Correct vs incorrect:

```text
INCORRECT  spec: "Readers ignore anything they do not recognise."          # undefined, decays
CORRECT    spec: "New members MAY appear in any object; readers MUST ignore them.
                  New values MAY appear in `status`; readers MUST treat them as `unknown`."
```

### 2. Fleet measurement: counts and policy comments

Command (attribute lines only; tests, worktrees, `target/`, `external/` excluded), run 2026-12-11:

```sh
grep -rn "deny_unknown_fields" <src> --include=*.rs | grep -v "/tests/\|worktrees\|/target/\|/external/" | grep -c '#\[serde'
```

| Tree | Count | Policy |
|---|---|---|
| ocx `crates/` | 36 | tolerant where fleet skew exists, strict in project files |
| ocx-mirror `crates/` + `src/` | 49 + 1 = 50 | strict (own `dist.yml`) |
| grimoire `src/` | 66 | strict almost everywhere |
| grim-mirror | 5 | strict |

Counts match the 2026-12 audit (`clijson-audit/json-file-formats-and-schemas.md` section 4). The totals mislead: ocx's 36 sit in `ocx_project` (authoring and lock) while `ocx_config` and `ocx_index` carry deliberate bans.

Policy comments, verbatim intent:

- `ocx_config/src/lib.rs:83-84`: "No `deny_unknown_fields` anywhere in this tree, or a newer managed payload bricks every older binary in the fleet." The `Config` doc comment adds the cost: "a typo'd key silently does nothing", and says a non-degradable change must ship as a managed payload under a new OCI tag.
- `ocx_index/src/wire.rs:72`: "No `deny_unknown_fields`: many client versions read one root, so a newer field must not fail older ones."

Both comments state the skew reason (who writes, who reads). That is the form a policy comment must take: name the writer, the readers and the version gap.

### 3. Fleet measurement: reader reactions (scratch experiments)

Run 2026-12-11 in a scratch copy of grimoire's own `ocx.toml`/`ocx.lock`/`grimoire.toml`/`grimoire.lock`. Tools: ocx 0.6.8, grim 0.16.0 (the grim lock was written by grim 0.17.1, so the "newer" hint was real).

| Experiment | ocx 0.6.8 | grim 0.16.0 |
|---|---|---|
| Lock with one added field (`future_field = "x"` under `[metadata]`) | `ocx pull` / `ocx exec`: exit 78, `invalid TOML ... unknown field future_field, expected one of lock_version, ...`. `ocx status` exits 0, prints `lock: unreadable (... invalid TOML)`. No "needs newer ocx" hint. | `grim status`: exit 78, `this lock needs a newer grim; upgrade grim, because deleting the lock moves every pin ... unknown field future_field ...; this lock was written by grim 0.17.1; update grim` |
| Added top-level key in lock | same as above (strict) | same (strict) |
| Config typo (`defualt`/`clinets`) | `config.toml` (`-c c.toml`, `ocx about`): exit 0, silently ignored. `ocx.toml` with `[toosl]`: exit 78, `unknown field toosl, expected one of tools, env, group, package, ...` | `grimoire.toml` `clinets`: exit 78, `unknown field clinets, expected one of default_registry, clients, tui, ...` plus hint `check for a typo, or upgrade grim` |
| Config duplicate key | `config.toml`: exit 78, `duplicate key` | `grimoire.toml`: exit 78, `duplicate key`; duplicate table also exit 78 |
| JSON duplicate key `{"a":1,"a":2}` (generic parsers, for contrast) | n/a | Python 3.14 `json.loads` -> `{'a': 2}`; Node `JSON.parse` -> `{ a: 2 }`; `jq -c .` -> `{"a":2}`. All silent last-wins. |

Findings from the table:

1. Both tools refuse an unknown lock member. Right call for a read-modify-write file (Finding 9, class B). Only grim tells the user the fix.
2. The `expected one of ...` list is a dump of all keys, not a nearest-match suggestion. For a 7-key table it is readable; for `ocx.toml` it is not targeted. See Finding 8.
3. ocx `config.toml` is tolerant by design and the typo is silent (exit 0): confirms the cost the source comment admits.
4. `ocx status` exits 0 on an unreadable lock, while `ocx pull` exits 78. A diagnostic command may report; it must still expose the failure in the JSON (`lock.error` is present), which it does.
5. Duplicate keys are rejected by the TOML crates in both tools (exit 78). The fleet has no hand-authored product JSON read through a duplicate-aware loader; JSON readers in Python and TypeScript inherit last-wins. Not measured: serde_json into a derived struct (it errors with "duplicate field") versus into `Value` (last-wins) is from serde behaviour, not run here.

### 4. The index split: writer-strict, reader-tolerant

`index/schema/root.schema.json:99` closes the root object (`"additionalProperties": false`; used by indexbot and CI), while the Rust reader `ocx_index/src/wire.rs:72` is an open `#[derive(Debug, Clone, Deserialize)]` struct. Result: a typo or an unreviewed field is caught at write time, and a field a newer writer legitimately adds (after the schema moves) does not fail old clients. This is the same shape Confluent's modes describe: with a closed content model, adding a field is only BACKWARD compatible; with an open model it is FORWARD compatible ([Confluent schema evolution](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html), strict-policy tables). Because "many versions read one root", the reader must be the open side, so the closure belongs on the writer-side schema only.

Rule of the split: **closure lives where the document is made; openness lives where it is consumed by an unknown version.**

### 5. Unknown enum values: open vs closed

Evidence in the fleet:

- ocx `--format json` contract: `reports.json` baseline has 54 `x-ocx-enum` markers and 15 `x-ocx-unknown-variant` arms (each `{"type": string, "not": {"enum": [known tags]}}`, built at `ocx_schema/src/reports.rs:237-242`). Conformance cases `synthetic_unknown_enum_value`, `synthetic_unknown_union_tag`, `synthetic_unknown_property`, `synthetic_unknown_error_detail` mutate a captured document and require `decode: ok`; the README states "Unknown properties are ignored by decoding" and a field pin keeps "an unregistered enum value kept verbatim" (`ocx_schema/contract/conformance/README.md:20-33`).
- ocx Rust internals use `Unknown(String)` arms (`ocx_oci/src/tag.rs:25`, `host_capabilities.rs:23`, `ocx_config/src/registry.rs:130`) and exactly one `#[serde(other)]` (`ocx_trust/src/lib.rs:380`).
- grim: 0 `#[serde(other)]` in `src/`; its serde enums have no catch-all. 73 `#[non_exhaustive]` sites exist, almost all error enums (e.g. `error.rs:45`): a compile-time library contract that does not touch deserialization.

Why open for outputs: Google AIP-126 asks enums to "receive new values infrequently" and to document whether they are frozen ([AIP-126](https://google.aip.dev/126)); protobuf made proto3 and editions enums open because "closed enums cause unexpected behavior" - an unknown value is stored and reported as set, whereas a closed enum drops it into the unknown-field set and returns the default ([protobuf enum guide](https://protobuf.dev/programming-guides/enum/)). oasdiff's `x-extensible-enum` permits adding values only in messages sent to the client and "requires clients to support a fallback to default logic when they receive an unknown value"; an `anyOf` of the enum plus a plain string is read as open too ([oasdiff EXTENSIBLE-ENUM](https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/EXTENSIBLE-ENUM.md)). Another tool's rule treats a response enum addition as backward incompatible because old clients cannot validate it ([swagger-spec-compatibility rule, via search](https://swagger-spec-compatibility.readthedocs.io/en/latest/_modules/swagger_spec_compatibility/rules/added_enum_value_in_response.html)).

Direction asymmetry (decision):

| Direction | Enum | Unknown value |
|---|---|---|
| Written by a human or caller into the tool (flag value, config value, request) | closed | reject, list valid values, exit usage |
| Emitted by the tool to a reader (report, status, error kind, lock `kind`) | open | reader keeps raw string in an `Unknown(raw)` arm and branches on a default |

Correct vs incorrect (Rust, serde):

```rust
// INCORRECT for an output enum: unknown status fails the whole document, or (with `other`) loses the value
#[derive(Deserialize)] #[serde(rename_all = "snake_case")]
enum Status { Ok, Failed }                       // new "partial" => hard error
#[serde(other)] Unknown,                         // value dropped; logs cannot say what arrived

// CORRECT: raw value survives, caller must handle Unknown
#[derive(Deserialize)] #[serde(from = "String")]
enum Status { Ok, Failed, Unknown(String) }
impl From<String> for Status { fn from(s: String) -> Self { match s.as_str() { "ok" => Self::Ok, "failed" => Self::Failed, _ => Self::Unknown(s) } } }
```

`#[serde(other)]` "must be a unit variant" inside "an internally tagged or adjacently tagged enum" ([serde variant attributes](https://serde.rs/variant-attrs.html)), so it cannot keep the raw tag. Rust's own `#[non_exhaustive]` forces downstream `_ =>` arms and is rejected for `as` casts when a variant is non-exhaustive, but only "outside the defining crate" ([Rust reference](https://doc.rust-lang.org/reference/attributes/type_system.html#the-non_exhaustive-attribute)); it is the in-process analogue of the wire rule, not a substitute.

### 6. Duplicate keys

RFC 8259 section 4: names "SHOULD be unique"; otherwise "the behavior of software that receives such an object is unpredictable"; implementations "report the last name/value pair only", "report an error", or "report all of the name/value pairs" ([RFC 8259 s4](https://www.rfc-editor.org/rfc/rfc8259.html#section-4)). RFC 7493 s2.3 closes the gap for I-JSON: "Objects in I-JSON messages MUST NOT have members with duplicate names" and names compare after escape processing ([RFC 7493](https://www.rfc-editor.org/rfc/rfc7493.html)).

Bishop Fox, "An Exploration of JSON Interoperability Vulnerabilities" (first published 2021; the fetched page metadata shows 2022-12-27): Python's stdlib is last-key; Go jsonparser/gojay, rapidjson, json-iterator, Elixir Jason/Poison and Erlang jsone are first-key. A Python validator saw `qty = 1` while a Go consumer read `qty = -1`. Recommendations: parsers "generate fatal parse errors on duplicate keys", no character truncation, and errors for numbers that cannot be represented faithfully. JSON Schema validators "only see the already-parsed object, so they cannot detect duplicate-key issues" ([Bishop Fox](https://bishopfox.com/blog/json-interoperability-vulnerabilities)).

Consequence: duplicate-key rejection is a loader property, not a schema property. Schema closure cannot enforce it.

Kubernetes ships the matching three-level control, GA since 1.27 (introduced 1.25): `fieldValidation=Ignore|Warn|Strict`, default `Warn`, detects "unknown or duplicate fields"; kubectl defaults to strict ([Kubernetes API concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/)). That is the model for a tolerant class that still wants a typo signal: warn by default, strict on request.

Correct vs incorrect (Python loader):

```python
# INCORRECT: duplicate keys silently collapse to the last
cfg = json.load(f)
# CORRECT
def no_dups(pairs):
    d = {}
    for k, v in pairs:
        if k in d: raise ValueError(f"duplicate key {k!r}")
        d[k] = v
    return d
cfg = json.load(f, object_pairs_hook=no_dups)
```

### 7. Library switches (as of 2026-12)

| Stack | Default | Strict switch | Gotcha |
|---|---|---|---|
| Rust serde (derive) | ignore unknown | `#[serde(deny_unknown_fields)]` | "can't be combined with `flatten`, either on the outer struct or on the flattened field" ([serde container attrs](https://serde.rs/container-attrs.html)) |
| .NET System.Text.Json | unknown properties "simply ignored" | `[JsonUnmappedMemberHandling(Disallow)]` or `JsonSerializerOptions.UnmappedMemberHandling` (since .NET 8) ([MS Learn](https://learn.microsoft.com/en-us/dotnet/standard/serialization/system-text-json/missing-members)) | pre-.NET 8 has no switch |
| Python pydantic v2 | `extra='ignore'` | `model_config = ConfigDict(extra='forbid')`; `'allow'` keeps extras in `__pydantic_extra__` ([pydantic models](https://pydantic.dev/docs/validation/latest/concepts/models/)) | per-call `extra=` override exists on `model_validate` |
| Protobuf | proto3/editions enums open, proto2 closed | `features.enum_type = CLOSED` (discouraged) ([protobuf](https://protobuf.dev/programming-guides/enum/)) | repeated closed enums reorder unknown values on reserialize |
| Python argparse/stdlib json | last-key duplicates | `object_pairs_hook` | none built in |

serde point that matters here: a struct with both `#[serde(flatten)] extra: HashMap<..>` (to preserve unknowns for round-trip) and `deny_unknown_fields` is a contradiction the compiler accepts at the attribute level; test it (fixture with an extra field must round-trip).

### 8. Typo suggestions for strict readers

Measured: both tools list every valid key (`expected one of ...`), which is a nearest-key-free form. grim adds a generic hint; neither says "did you mean `clients`". The `ux-cli` skill already requires typo suggestions for subcommands; the same affordance is cheap here (edit distance <= 2, or the single best Jaro-Winkler >= 0.85 candidate). SchemaStore, the opposite end, says typo checking is the legitimate reason for stricter schemas and expects it from validators and editors, not from default `additionalProperties:false` ([SchemaStore CONTRIBUTING](https://github.com/SchemaStore/schemastore/blob/master/CONTRIBUTING.md)). The Kubernetes `Warn` level shows the third way: tolerate at runtime, still name the stray key.

```text
INCORRECT  unknown field `clinets`, expected one of `default_registry`, `clients`, `tui`, ...
CORRECT    grimoire.toml:3: unknown key `clinets` in [options]; did you mean `clients`?
```

### 9. The document-class decision table and the document-class test

**Document-class test** (name for the reading heuristic): ask three questions about the document, in order.
1. *Who rewrites it?* If the same tool reads, edits and writes it back, an ignored member is a lost member.
2. *Who writes it relative to readers?* Can a newer writer reach an older reader (shared file, managed payload, published output, registry data)? If yes the reader cannot be the strict one.
3. *Who fixes a mistake?* If a human typed it, a silent ignore hides the mistake; if a program emitted it, a loud failure only strands the caller.

| Class | Unknown member | Unknown enum value | Duplicate key | Typo suggestion | Fleet examples |
|---|---|---|---|---|---|
| A. Human-written config or manifest (one tool version reads what a person writes) | reject, exit 78 (data error) | reject, list valid values | reject | required: nearest key plus location | `ocx.toml`, `grimoire.toml`, `publish.toml`, `dist.yml` |
| A'. Human-written but shared across versions (managed tier, fleet config) | ignore; warn on stderr unless `--quiet`; opt-in strict lint | ignore the entry with a warning, keep the rest | reject | required in the lint or warning path | `ocx config.toml` (today silent: gap) |
| B. Tool-written lock or state (same tool rewrites it) | refuse the whole document; if the version member is newer say "written by newer X, upgrade X" | refuse (same message) | reject | not required (no human typed it); version hint required instead | `ocx.lock`, `grimoire.lock`, `.grimoire/state.json` |
| C. Tool output read by agents and scripts | writer: closed set pinned by golden schema; reader: ignore | writer: documented extensible; reader: `Unknown(raw)` arm, default branch | writer never emits; test loader rejects | n/a | `--format json` reports, error envelope |
| D. Fleet-wide wire file read by many versions | writer-side schema closed; readers ignore | readers keep raw value; never error | writer never emits; readers reject if they use a duplicate-aware loader | n/a at the reader; the writer CI reports it | index `p/<ns>/<pkg>.json`, `config.json`, `c/index.json` |

Notes on the table:

- A vs A' is exactly the ocx split. ocx.toml is strict (same version writes and reads); ocx `config.toml` is tolerant because a managed payload can be newer than a binary. Class A' trades silent typos for fleet safety; the fix is a warning plus a lint, not strictness.
- Class B refusal is a data-preservation rule, not a style choice. Alternative that also works: round-trip preservation of unknown members (`flatten` into a map). Pick one and test it; do not do neither.
- Class C and D differ by who the unknown party is. C readers are callers (agents, scripts) that cannot be upgraded in lockstep; D readers are other versions of the fleet itself.
- Version gate order: read the version member first, produce the "needs newer" error, then parse the rest (grim does; ocx lock does not).

## Normative guidance candidates

Check classes: **deterministic** = a script decides; **judgment** = a named heuristic an agent applies.

1. **Classify every JSON/TOML/YAML document the tool reads with the document-class test and record the class in the spec or schema header.**
   Rationale: one named policy per file, so reviewers argue about the class, not the attribute.
   Verify: each document type in the docs table has a row `class: A|A'|B|C|D`; grep `class:` count equals document count.
   CHECK CLASS: judgment. Heuristic: *document-class test*. Question: who rewrites it, can a newer writer reach an older reader, and who fixes a mistake?

2. **Class A documents reject unknown members with a data-error exit code (78 on this fleet) and name the key.**
   Rationale: silent typos are the failure of a tolerant config.
   Verify: fixture `typo.toml` or `typo.json` (one misspelled key) fed to the reader exits non-zero and stderr contains the bad key.
   CHECK CLASS: deterministic. Probe: fixture run. Algorithm: copy a valid fixture, rename the first key to `<key>x`, run the load command, assert exit code in the documented set and `<key>x` in stderr.

3. **Class A strict errors include the nearest valid key when one is within edit distance 2, else the valid list; the error carries file path and line.**
   Rationale: agents and people repair from the message.
   Verify: the typo fixture's stderr contains `did you mean` plus the intended key, and a line number.
   CHECK CLASS: deterministic. Probe: fixture run. Algorithm: use the typo fixture of rule 2 with a known intended key; regex `did you mean .?<intended>` and `:\d+`.

4. **Class A' documents (shared across versions) ignore unknown members but warn once per key on stderr, and ship a strict lint (`<tool> config check --strict` or equivalent) that fails on them.**
   Rationale: fleet safety without silent typos; mirrors Kubernetes `Warn`/`Strict`.
   Verify: added-field fixture exits 0 and prints one warning; the lint exits non-zero.
   CHECK CLASS: deterministic. Probe: fixture run. Algorithm: run with a document containing `zz_future = 1`; assert exit 0, stderr matches `unknown .*zz_future`; run lint, assert exit != 0.

5. **Class B lock or state readers refuse unknown members, and probe the version member before parsing the rest; a newer version yields "written by <tool> <ver>; upgrade <tool>".**
   Rationale: tolerant read plus rewrite drops data; grim does this, ocx lock reports only "invalid TOML".
   Verify: lock fixture with `lock_version` = current+1 and one extra member exits 78 and stderr contains `upgrade`/`newer`.
   CHECK CLASS: deterministic. Probe: fixture run. Algorithm: bump the version member and add an unknown key to a copy of a real lock; run a lock-reading command; assert exit 78 and regex `newer|upgrade`.

6. **A class B reader that tolerates unknown members must round-trip them (flatten into a map and re-emit), proven by a test.**
   Rationale: otherwise rule 5 applies; tolerance without preservation silently destroys data.
   Verify: read, write, diff of a fixture with an extra member is empty.
   CHECK CLASS: deterministic. Probe: round-trip fixture. Algorithm: load, save to temp, `diff -u` against the original (normalised); assert zero diff.

7. **Class C and D readers must ignore unknown members and must not use `deny_unknown_fields`/`extra='forbid'`/`UnmappedMemberHandling.Disallow`; a comment on the type states the skew reason.**
   Rationale: the reader cannot know the writer's version.
   Verify: a static grep finds none of the strict switches in the files holding class C/D types.
   CHECK CLASS: deterministic. Probe: static source parse. Algorithm: list types tagged class C/D (attribute, doc line `// class: C`); grep the file for `deny_unknown_fields`, `extra\s*=\s*['"]forbid`, `JsonUnmappedMemberHandling\.Disallow`, `additionalProperties.*false` in reader models; any hit fails.

8. **Class C and D writers publish a closed, golden-pinned schema; CI fails on any emitted member the schema does not list.**
   Rationale: tolerance on the read side is only safe when the write side is closed; this is the index split.
   Verify: golden test exists and `additionalProperties: false` is present on every output object schema.
   CHECK CLASS: deterministic. Probe: schema lint. Algorithm: walk the output schema; every `type: object` node with `properties` must carry `additionalProperties: false` (or `unevaluatedProperties: false`); validate golden samples against it.

9. **Every enum an output document exposes has an explicit unknown path: a documented fallback in the spec and an `Unknown(raw)` (or equivalent) in the reader; an unknown value must decode successfully.**
   Rationale: adding a value is then additive.
   Verify: mutate a golden sample to put `"zz_future_value"` in each enum field; the reader decodes with exit 0 and keeps the raw string.
   CHECK CLASS: deterministic. Probe: mutated-sample test (like ocx `synthetic_unknown_enum_value`). Algorithm: for each enum path in the schema, substitute `zz_future_value` in a captured sample, run the decoder, assert success and `raw == "zz_future_value"`.

10. **Enums that a human types or a caller sends (flags, config values, request bodies) are closed: unknown values exit with a usage or data error listing the valid values.**
    Rationale: asymmetry with rule 9; the user can fix it, and a silent default hides a typo.
    Verify: run with `--<flag> zz_bad`; exit 2 (usage) or 78; stderr lists the valid values.
    CHECK CLASS: deterministic. Probe: binary `--help` walk plus fixture. Algorithm: from `--help` find flags with `[possible values: ...]`; run each with `zz_bad`; assert non-zero exit and that every listed value appears in stderr.

11. **Use `Unknown(String)`, not `#[serde(other)]`, when the raw value matters (logs, passthrough, round-trip); use `#[serde(other)]` only on a unit catch-all in internally or adjacently tagged enums.**
    Rationale: `other` drops the value and is limited to tagged enums.
    Verify: grep for `serde(other)`; each hit has a comment saying the value is unneeded.
    CHECK CLASS: deterministic. Probe: grep. Algorithm: `grep -rn 'serde(other)' src`; fail on a hit whose preceding or same line has no `// value unneeded` marker.

12. **Adding an enum value to an output is classified breaking unless the enum is marked extensible (`x-extensible-enum: true` or an `anyOf` with a plain-string branch) in the spec at the previous release.**
    Rationale: oasdiff only treats response additions as safe for marked enums.
    Verify: schema diff of the release baseline versus head.
    CHECK CLASS: deterministic. Probe: schema diff. Algorithm: diff baseline vs head schemas; for each enum with a new value, require the baseline node (not head) to carry the extensible marker; if neither the marker nor the `Unknown` fallback exists, fail.

13. **Duplicate keys are an error. JSON loaders in the tool, its tests and its check scripts use a duplicate-detecting loader (`object_pairs_hook` in Python, a duplicate-aware parser elsewhere).**
    Rationale: RFC 8259 leaves it undefined, parsers disagree, and a schema validator never sees it.
    Verify: a duplicate-key fixture is rejected; a grep finds no bare `json.load(` in check scripts that read untrusted or authored JSON.
    CHECK CLASS: deterministic. Probe: fixture plus grep. Algorithm: feed `{"a":1,"a":2}` to each reader; assert non-zero exit and `duplicate`; grep check scripts for `json.load(` without `object_pairs_hook`.

14. **Writers never emit duplicate keys, and test parsing of every golden sample uses the duplicate-detecting loader.**
    Rationale: the other half of rule 13; a writer built on maps cannot produce one, a templated writer can.
    Verify: golden files pass the strict loader.
    CHECK CLASS: deterministic. Probe: golden loop. Algorithm: for each `*.json` golden file load with the rule-13 loader; any exception fails.

15. **A struct with `deny_unknown_fields` has no `flatten` member, and no flattened member contains a closed struct.**
    Rationale: serde documents the two as incompatible.
    Verify: static source parse.
    CHECK CLASS: deterministic. Probe: static source parse. Algorithm: for each struct with `deny_unknown_fields`, scan its field attributes for `serde(flatten`; for each such field type, resolve and check for the same attribute; any hit fails. A regex pass over the file is a usable approximation.

16. **Each strict class ships a three-document fixture set (added field, typo key, duplicate key) with pinned exit code and stderr substring, and each tolerant class ships (added field, unknown enum value) with pinned success.**
    Rationale: makes rules 2, 4, 5, 9, 13 executable in one place.
    Verify: fixtures directory contains the named files and the test list references them.
    CHECK CLASS: deterministic. Probe: file-existence grep. Algorithm: for every class-tagged document type, require `fixtures/<type>/{added_field,typo_key,duplicate_key}.*` (strict) or `{added_field,unknown_enum}.*` (tolerant); fail on a missing path.

17. **A policy comment on every type or module that deviates from the repo default, naming writer, readers and the version gap ("many client versions read one root").**
    Rationale: lets a reviewer or an agent restore a ban removed by a refactor.
    Verify: every type in a class C/D or A' document has the comment.
    CHECK CLASS: judgment. Heuristic: *skew sentence*. Question: does the comment answer "who writes, who reads, how far apart can their versions be"?

18. **Do not infer strictness from the schema's closure: a schema `additionalProperties: false` on a fleet-shared, editor-consumed file needs a stated reason.**
    Rationale: SchemaStore forbids blind closure because newer tools add properties.
    Verify: for each closed schema, the class is A or B or the writer-side schema of C/D.
    CHECK CLASS: judgment. Heuristic: *document-class test*. Question: is this schema validating what one tool writes, or what many tools extend?

## AI-agent angle

Mistakes when DESIGNING:

- **Adds `deny_unknown_fields` to every struct** because "strict is safer" (the attribute is the common-sense Rust answer). It bricks old readers of fleet files. Mechanical check: rule 7 grep over class C/D/A' files.
- **Adds a `#[serde(other)] Unknown` variant and calls it open.** Value is lost and it fails outside tagged enums. Check: rule 11 grep.
- **Makes every enum open or every enum closed.** Inputs and outputs need opposite treatment. Check: rule 10 flag probe plus rule 9 mutated sample.
- **Closes a schema and reads that as "reader is strict".** The closure is the writer's contract. Check: rule 8 plus rule 7 together.
- **Copies serde defaults into a lock reader (tolerant) and rewrites the file.** Silent data loss. Check: rule 6 round-trip diff.
- **Treats the schema as a duplicate-key defence.** It cannot see them. Check: rule 13 fixture.
- **Writes a spec line "readers should be lenient".** Check: grep the spec for `lenient|liberal|tolerant` without an accompanying `MUST ignore` or named fallback.

Mistakes when CALLING:

- **Parses a tool's JSON with an exhaustive typed model** (generated from the schema, all members required) and breaks on the next additive release. Check: a fixture with `zz_future` added at every object level must decode.
- **Branches on an enum with an exhaustive match / `if x == ... elif ... else assert`** and crashes on an unknown value. Check: rule 9 mutated sample against the calling script.
- **Hand-edits `ocx.lock` or `grimoire.lock`** to add or fix a field. Both refuse unknown members (measured exit 78). Check: `grep -n "future\|zz_"` is useless; instead run the tool's `status`/lock-verify command after any edit and treat exit 78 as "regenerate, do not patch".
- **Uses `json.loads` on authored JSON and misses duplicate keys.** Check: rule 13 grep.
- **Treats exit 0 from `ocx status` as "lock is fine".** Measured: exit 0 with `lock: unreadable`. Check: read `lock.error` in the JSON, not the exit code.

## Contested / evolving

- **Postel's law.** Fowler (2011) and I-JSON (2015) endorse tolerance. RFC 9413 (June 2023) pushes back: undefined tolerance causes protocol decay, and unknown input should be handled by explicit extension rules. Trend as of 2026-12: "explicit, specified tolerance for named extension points, strict elsewhere". Not settled for user-typed config, where practitioners split between silent ignore and fail.
- **Closed vs open schemas for shared config.** SchemaStore says do not add `additionalProperties:false` by default; Confluent's modes show the cost either way (closed model makes added fields only BACKWARD compatible). Depends on whether one tool or many consumers own the file. Trend: tooling offers both (Ajv strict mode, Tombi strict by default per SchemaStore's note).
- **Open enums by default.** Protobuf moved proto3 and editions to open enums; the recommendation is to remove legacy closed behaviour. AIP-126 (fetched page) does not state a client rule for unknown values, so treat the open-enum fallback as something your own spec must say.
- **Duplicate keys.** RFC 8259 (2017) stays at SHOULD; I-JSON makes it MUST NOT; Bishop Fox asks parsers for fatal errors. Few mainstream default parsers comply (Python, Node and jq measured: last-wins). Trend: strict modes are opt-in per library.
- **Warn-level validation.** Kubernetes made `Warn` the server default (stable 1.27). Few CLIs copy it; the idea of a typo warning without failure is still rare in configs.
- **serde and flatten.** The deny/flatten incompatibility is documented, but an unknown-capturing alternative (`flatten` into a map) is the usual workaround; no standard pattern. Era note: Rust serde 1.x behaviour as documented 2026-12.
- **Version-specific:** .NET `JsonUnmappedMemberHandling` needs .NET 8 or later; pydantic examples are v2 (`ConfigDict`), not v1 `Config.extra`.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://www.rfc-editor.org/rfc/rfc9413.html | RFC 9413, Maintaining Robust Protocols (primary) | June 2023 | Current IAB position on Postel; extension rules; protocol decay |
| https://martinfowler.com/bliki/TolerantReader.html | Fowler, Tolerant Reader | 9 May 2011 | Origin of the pattern; the reader side of the contract |
| https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/ | King, Parse, don't validate | 2019-11-05 | Why to parse at the boundary into precise types |
| https://www.rfc-editor.org/rfc/rfc7493.html | RFC 7493, I-JSON (primary) | March 2015 | Must-ignore unknown members; MUST NOT duplicate names |
| https://www.rfc-editor.org/rfc/rfc8259.html#section-4 | RFC 8259 s4 object uniqueness (primary) | Dec 2017 | Duplicate-name behaviour is unpredictable |
| https://github.com/SchemaStore/schemastore/blob/master/CONTRIBUTING.md | SchemaStore guidance (primary) | current | No blind `additionalProperties:false`; typo checking as the exception |
| https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html | Confluent compatibility modes (primary) | current | Open vs closed content model changes compatibility direction |
| https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/EXTENSIBLE-ENUM.md | oasdiff `x-extensible-enum` (primary) | current | Open-enum marker; response-only additions; client fallback |
| https://github.com/oasdiff/oasdiff/blob/main/docs/BREAKING-CHANGES.md | oasdiff breaking-changes doc | current | Confirms the extension exists; contents of checks are in CHECKS.md (not read) |
| https://swagger-spec-compatibility.readthedocs.io/en/latest/_modules/swagger_spec_compatibility/rules/added_enum_value_in_response.html | Rule: added enum value in response (search result, not fetched) | n/a | Counter-position: treats response additions as breaking; weaker evidence |
| https://google.aip.dev/126 | Google AIP-126, Enumerations (primary) | current | `_UNSPECIFIED` zero value; documenting frozen vs extensible; no client rule |
| https://protobuf.dev/programming-guides/enum/ | Protobuf open vs closed enums (primary) | current (editions) | Reference semantics for unknown enum values |
| https://serde.rs/container-attrs.html | serde container attributes (primary) | serde 1.x | `deny_unknown_fields` and `flatten` incompatibility |
| https://serde.rs/variant-attrs.html | serde variant attributes (primary) | serde 1.x | `#[serde(other)]` constraints |
| https://doc.rust-lang.org/reference/attributes/type_system.html#the-non_exhaustive-attribute | Rust reference `non_exhaustive` (primary) | Rust 2024 edition era | Compile-time analogue of the wire rule |
| https://learn.microsoft.com/en-us/dotnet/standard/serialization/system-text-json/missing-members | System.Text.Json unmapped members (primary) | doc updated 2025-01-31, .NET 8+ | `JsonUnmappedMemberHandling` |
| https://pydantic.dev/docs/validation/latest/concepts/models/ | pydantic v2 models (primary) | v2 | `extra=ignore|forbid|allow` |
| https://bishopfox.com/blog/json-interoperability-vulnerabilities | Bishop Fox, JSON interoperability vulnerabilities | 2021 (page metadata 2022-12-27) | Duplicate-key first-vs-last exploit; parser recommendations |
| https://kubernetes.io/docs/reference/using-api/api-concepts/ | Kubernetes field validation (primary) | 1.25 introduced, stable 1.27 | Ignore/Warn/Strict model for unknown and duplicate fields |
| Local: ocx_config/src/lib.rs:83, ocx_index/src/wire.rs:72, ocx_schema/contract/conformance/README.md | Fleet source evidence | 2026-12-11 | Policy comments, unknown-variant arms, synthetic cases |
