---
title: "Schema diff by direction: what a stdlib JSON Schema differ decides for output documents and for input documents"
topic: "Follow-up to FAM-GATE Open question 'Input-direction schema differ (IN-01 to IN-07)': per-edit SAFE / BREAKING / UNDECIDABLE tables for output and input documents, grounded in Confluent, oasdiff, buf and Avro, and measured by a stdlib prototype on 5 real fleet schema pairs"
agent: "sonnet research subagent (clijson wave 2)"
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 18
scope: "2020-12 JSON Schema subset used by grim (lock, settings) and ocx (project, config, reports). Direction = which population reads which version. Excludes OpenAPI-only rules, protobuf wire rules and behaviour that no schema carries."
attaches_to: clijson-deterministic-checks.md (FAM-GATE-12, -14, -15, -18; compat-differs IN-01..IN-07, B01..B08, U01)
---

# Schema diff by direction

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  - [1. The two directions, defined as subset tests](#1-the-two-directions-defined-as-subset-tests)
  - [2. What the prior art says](#2-what-the-prior-art-says)
  - [3. Table 1: output documents](#3-table-1-output-documents-producer-evolves-old-consumers-read-new-data)
  - [4. Table 2: input documents](#4-table-2-input-documents-old-files-read-by-a-new-reader)
  - [5. The prototype and the corpus](#5-the-prototype-and-the-corpus)
  - [6. Measured result](#6-measured-result)
  - [7. What falls to UNDECIDABLE, and why](#7-what-falls-to-undecidable-and-why)
- [Effect on the existing ruleset](#effect-on-the-existing-ruleset)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

1. A stdlib differ can decide compatibility only as a subset test per direction: output is `L(new) ⊆ L(old)`, input is `L(old) ⊆ L(new)`. The same edit flips verdict between the two, so direction must come from the contract manifest (FAM-GATE-14), never from the differ.
2. Most keyword edits are decidable by a one-line lattice: type sets, enum sets, numeric/length bounds, `required`, `additionalProperties` boolean, `const`, `uniqueItems`, `allOf` member set. Tables 1 and 2 give the verdict for each.
3. Closure decides more than any other bit. An added optional property is BREAKING for output when the old node is closed and SAFE when open. For input it is SAFE when the old node is closed and UNDECIDABLE when open (old files may carry that key with another type).
4. The "added optional property, old open, input" cell is undecidable from the schema alone but resolves to SAFE by one declared bit: "the old reader rejected unknown keys". Confluent resolves the same cell with a policy knob (`LENIENT` vs `STRICT`). Make it a manifest field, not a differ guess.
5. Three keyword edits are genuinely UNDECIDABLE for a stdlib differ: `pattern` changed (regex language inclusion), `format` changed or added (annotation unless the validator pins format assertion), and `oneOf` arm added where disjointness cannot be proved. Confluent's own compatible set also omits `PATTERN_CHANGED`.
6. `oneOf` arm addition is not a pure widening for input: `oneOf` needs exactly one match, so an added arm can make an old document match two arms. It is SAFE only when the arms are provably disjoint (distinct `const`, or disjoint `type` sets). A `oneOf` of `const` arms (schemars' enum form) is always disjoint.
7. A differ must normalise before it compares. Three normalisations removed false findings on the fleet pairs: memoise `$ref` pairs by (old target, new target), merge "property added" with "property became required", and treat "old schema wrapped into a `oneOf` or `anyOf` arm" as one arm addition.
8. Measured on 5 real pairs (92 direction-cells): 15.2% UNDECIDABLE before any fleet-specific modelling; 6.5% once reader strictness is declared; 0.0% after two more keyword lattices (`not` over a finite set, `propertyNames` enum) were added. Output direction alone was 7.6% before the `not` lattice (5 of 66), 0 after. Input direction alone was 34.6% (9 of 26), of which 8 were one missing declaration.
9. 41.9% of all findings (62 of 148) were doc-only (description changes), the same order as ocx's ledger (59% `doc`). D01 must stay a separate non-gating-by-verdict class, or the undecidable share is diluted by noise.
10. ocx `config.json` has no top-level `additionalProperties:false`, so 8 of its 9 input cells are UNDECIDABLE as the schema stands. The schema under-states a reader that the docs call strict. Closure belongs in the schema (JSCH) or the manifest, or the gate stays blind for the whole document.
11. grim's `lock.schema.json` (`both`: written by grim, read by older grim) is closed at the root, so its 7 additive changes (new `[[mod]]`, `[[settings]]`, `clients`, `requires`, `transitive`, two kind values) are SAFE for input and BREAKING for output. That is the JDOC-EVO-07 class B rule, now decided by a script with no reader inspection.
12. ocx B05 (output enum value or union variant removed, ERR) is a policy, not a subset fact: removal is SAFE under the subset model (Confluent treats the narrowed enum as forward-compatible). Keep it, but label it a policy so the ledger reason says "consumers wait on the value", not "schema invalid".
13. No external tool is a usable engine for both directions. Confluent decides only "backward" or "forward" per subject and encodes direction as a mode. oasdiff splits request and response checks but is OpenAPI-bound. getsentry says `is_breaking` "is just a suggestion". The community tool (json-schema-org/community#984) closed 2026-09-10 with no stated decidability result.
14. A sound-but-incomplete differ is the published shape of the problem: Habib et al. decide most of 8,548 real schema pairs and are "always correct when it does decide". Three-valued output with a printed UNDECIDABLE share is therefore the honest interface.
15. Print the undecidable share and the unhandled-keyword list in the fidelity line (FAM-GATE-02). A gate that reports only SAFE or BREAKING hides the cells it did not decide.
16. Prototype self-test: 17 planted edits, 17 correct. It is a lattice check, not a validation against witness instances. Treat the measured shares as the upper bound on what stdlib decides, not as proof the SAFE cells are right.

## Findings

### 1. The two directions, defined as subset tests

- **Output document** (the tool writes, consumers read; ocx `--format json` reports, grim JSON output). An old consumer holds the old schema. New data must be accepted by it: `L(new) ⊆ L(old)`. Confluent calls this FORWARD.
- **Input document** (the tool reads, users or older tool versions wrote; config, project, settings). Old files must be accepted by the new reader: `L(old) ⊆ L(new)`. Confluent calls this BACKWARD.
- **`both`** (lock, state): evaluate both columns; the gate result is the worse of the two, and UNDECIDABLE beats SAFE.
- Confluent's page uses this mapping: "Add required field" is FORWARD-compatible only; "Remove required field" is BACKWARD-compatible only ([Confluent schema evolution](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html)). That is the same split as Table 1 row 3 and Table 2 row 3.
- Value-set inclusion is covariant in every property schema and array `items`, so one recursion rule serves both directions: compare the child, take its verdict. There is no contravariant position in a data schema (unlike function types). I confirmed this by construction in the prototype; I found no source that states it, so the claim is mine (UNVERIFIED in a primary).

### 2. What the prior art says

**Confluent Schema Registry (JSON Schema).**
- Compatibility depends on a policy (`LENIENT` or `STRICT`) and on the content model (`additionalProperties`). STRICT, closed model: add optional field is BACKWARD only; add or remove required field is compatible in no direction. STRICT, open model: add optional field is FORWARD only. LENIENT: add optional field is compatible in all modes. Page text: "compatibility behavior depends on both the compatibility policy" and the content model ([Confluent](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html)).
- The `LOGICAL` policy applies STRICT and also rejects widening `integer` to `number` (precision) (same page; read from the first 100,000 characters of a 174,020-character page, the remaining 74,020 not read).
- The source enumerates the change vocabulary: [`Difference.Type`](https://raw.githubusercontent.com/confluentinc/schema-registry/master/json-schema-provider/src/main/java/io/confluent/kafka/schemaregistry/json/diff/Difference.java) has 24 families (type, length, pattern, numeric bounds, `REQUIRED_ATTRIBUTE_*`, `*_PROPERTIES_*`, nine `PROPERTY_*_OPEN/UNOPEN/CLOSED_CONTENT_MODEL` kinds, items and contains, `ENUM_ARRAY_*`, `SUM_TYPE_*`, `PRODUCT_TYPE_*`, `NOT_TYPE_*`). It has no `FORMAT_*` entry in the list I fetched.
- [`SchemaDiff.java`](https://raw.githubusercontent.com/confluentinc/schema-registry/master/json-schema-provider/src/main/java/io/confluent/kafka/schemaregistry/json/diff/SchemaDiff.java) defines `COMPATIBLE_CHANGES_STRICT` (65 types) and `COMPATIBLE_CHANGES_LENIENT` (74 distinct types). `PATTERN_CHANGED`, `ENUM_ARRAY_NARROWED`, `ENUM_ARRAY_CHANGED`, `SUM_TYPE_NARROWED` and `MAX_LENGTH_DECREASED` are in neither set: Confluent also refuses to decide a changed pattern, and treats a narrowing as non-backward by construction. The lenient-only additions are the content-model cells (`OPTIONAL_PROPERTY_ADDED_TO_OPEN_CONTENT_MODEL`, `PROPERTY_REMOVED_FROM_CLOSED_CONTENT_MODEL`, and others): the exact cells I mark UNDECIDABLE.
- Whether the forward check swaps the two arguments of the same comparator is not stated in the file text I read (UNVERIFIED).

**oasdiff** (OpenAPI, not JSON Schema, but the clearest direction split).
- Its rule ids are split by direction. Request side (input-like): `request-property-became-required`, `-max-decreased`, `-max-set`, `-enum-value-removed`, `-enum-value-added`, `-pattern-added`, `-pattern-changed`, `-one-of-added`, `-one-of-removed`, `-additional-properties-narrowed`, `-additional-properties-widened`, `-type-generalized`, `-list-of-types-narrowed`. Response side (output-like): `response-property-became-optional`, `-max-increased`, `-max-length-unset`, `-min-decreased`, `-enum-value-added`, `-one-of-added`, `-one-of-removed`, `-additional-properties-narrowed`, `-additional-properties-widened`. Source: [messages.yaml](https://raw.githubusercontent.com/oasdiff/oasdiff/main/checker/localizations_src/en/messages.yaml) (first 100,000 of 165,560 characters read; the rest, including any `format` keys, not read).
- The pattern is the one in Tables 1 and 2: request checks flag tightening (`max-decreased`, `max-set`, `pattern-added`), response checks flag loosening (`max-increased`, `max-length-unset`, `min-decreased`).
- Levels: `ERR` is a definite break, `WARN` one "that cannot be confirmed from the spec", `INFO` a change that does not break clients ([BREAKING-CHANGES.md](https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/BREAKING-CHANGES.md)). WARN is the oasdiff name for this file's UNDECIDABLE. The per-rule level of each id is **UNVERIFIED**: the checks page lists no ids, and `all_rules.go` returned 404.
- `x-extensible-enum` allows adding response enum values when clients must fall back on an unknown value; an enum inside an `anyOf` beside a free-type arm is also treated as open ([EXTENSIBLE-ENUM.md](https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/EXTENSIBLE-ENUM.md)). This is the mechanism behind JDOC-EVO-16.

**buf breaking.** No JSON-Schema semantics, but the category model is the analogy: categories are consumer populations (`FILE`, `PACKAGE`, `WIRE_JSON`, `WIRE`), and rules are split `..._UNLESS_NUMBER_RESERVED` / `..._UNLESS_NAME_RESERVED` per population ([buf rules](https://buf.build/docs/breaking/rules/)). `FIELD_NO_DELETE_UNLESS_NAME_RESERVED` and `ENUM_VALUE_NO_DELETE_UNLESS_NAME_RESERVED` are the protobuf form of JDOC-EVO-08 (never reuse a removed key). buf has no input-vs-output split: a protobuf message is both, so it reports the union. This file's tables are strictly more precise because a repo can declare direction.

**Avro schema resolution** (the writer/reader model that Tables 1 and 2 generalise). Reader field missing from the writer with no default is an error; writer fields absent from the reader are ignored; an enum symbol absent from the reader uses the reader's default symbol, else errors; promotion is `int→long→float→double`, `string↔bytes`; `doc` is ignored ([Avro spec, Schema Resolution](https://raw.githubusercontent.com/apache/avro/main/doc/content/en/docs/++version++/Specification/_index.md); the rendered `avro.apache.org` page returned an empty template). Mapping: "field without default" is IN-01; "ignored writer field" is a tolerant reader; "reader default symbol" is the open-enum marker; "doc ignored" is D01.

**getsentry/json-schema-diff.** Draft-07, "work-in-progress", use "as a best-effort to find obviously breaking changes in CI"; "`is_breaking` is just a suggestion" ([README](https://github.com/getsentry/json-schema-diff)). No direction parameter in the README. Confirms FAM-GATE-18.

**Decidability.** The JSON Schema community proposal for a compatibility tool (issue 984) records open versus closed schemas and `$ref` cycles as limits, and states nothing on undecidability ([issue 984](https://github.com/json-schema-org/community/issues/984), closed 2026-09-10). Habib et al. report a subschema checker that decides most of 8,548 real schema pairs and is "always correct when it does decide" ([arXiv 1911.12651](https://arxiv.org/abs/1911.12651), abstract only; which keywords block the decision is not in the abstract). I did not read a formal undecidability proof; claims below that a keyword is undecidable for a stdlib differ mean "no cheap sound procedure exists in the stdlib", not "provably undecidable".

**JSON Schema 2020-12 validation spec.** `format` "is intended primarily as an annotation, but can optionally be used as an assertion"; assertion behaviour "MUST be disabled by default"; the Format-Assertion vocabulary is OPTIONAL ([spec](https://json-schema.org/draft/2020-12/json-schema-validation#name-implementation-requirements)). So a `format` edit has no verdict until the validator is pinned (FAM-GATE-11). `const` is an assertion; `default` is an annotation (same page). The `unevaluatedProperties` semantic text was not retrievable (truncated page): treat that keyword as UNVERIFIED in a primary; the prototype handles it like `additionalProperties`, which is only right with no sibling `allOf` or `$ref` contributing properties.

### 3. Table 1: output documents (producer evolves, old consumers read new data)

Test: `L(new) ⊆ L(old)`. "Old open/closed" means the old node's `additionalProperties` or `unevaluatedProperties` is `false` (closed) or absent/true (open). Prior art in the last column: Confluent (C), oasdiff (O), Avro (A), buf (B).

| # | Schema edit | Verdict | Condition or discriminator | Prior art |
|---|---|---|---|---|
| O1 | Add optional property | BREAKING | old node closed | C: STRICT closed, not FORWARD |
| O1b | Add optional property | SAFE | old node open (consumer must ignore unknown keys, JDOC-EVO-14) | C: STRICT open is FORWARD |
| O2 | Add required property | SAFE if old open, BREAKING if old closed | new data always carries it | C open: FORWARD; closed: none |
| O3 | Optional becomes required | SAFE | new data always carries it | O: `response-property-became-required` exists as a rule; level UNVERIFIED |
| O4 | Required becomes optional | BREAKING | consumers rely on presence | C: `REQUIRED_ATTRIBUTE_REMOVED` is a backward-only change |
| O5 | Remove property (optional or required) | BREAKING (presence policy) | consumers read it. Pure subset: SAFE if new closed, UNDECIDABLE if new open | ocx B02 |
| O6 | Widen type (add a type, add `null`, `integer`→`number`) | BREAKING | type set grows | C: `TYPE_EXTENDED` backward only; A: promotion is writer to reader |
| O7 | Narrow type (remove a type, remove `null`) | SAFE | | C: FORWARD |
| O8 | Type changed to an incomparable type | BREAKING | | O: `type-changed` |
| O9 | Add enum value | BREAKING unless the enum is marked open | marker per JDOC-EVO-16; an unknown arm must exist in readers | O: `x-extensible-enum`; A: reader default symbol |
| O10 | Remove enum value | SAFE (policy WARN, ocx B05 ERR) | value-set shrinks; consumers waiting on the value are a semantic break | C: `ENUM_ARRAY_NARROWED` not backward |
| O11 | Add or remove `enum` where none was | add: SAFE; remove: BREAKING | tighten or loosen | |
| O12 | Tighten a bound (min up, max down, new bound; `minLength`, `maxItems`, `exclusive*`, `minProperties`) | SAFE | | O: response side has only loosening rules |
| O13 | Loosen a bound (min down, max up, bound removed) | BREAKING | | O: `response-property-max-increased`, `-max-length-unset`, `-min-decreased` |
| O14 | `pattern` added | SAFE | tighten | C: `PATTERN_ADDED` |
| O15 | `pattern` removed | BREAKING | loosen | C: `PATTERN_REMOVED` backward only |
| O16 | `pattern` changed | UNDECIDABLE | regex language inclusion; stdlib has no decision procedure | C: `PATTERN_CHANGED` in neither compatible set |
| O17 | `format` added, removed or changed | UNDECIDABLE | annotation unless the validator pins format assertion; then added = tighten, removed = loosen, changed stays UNDECIDABLE | spec 7.2; C: no format type |
| O18 | `additionalProperties`/`unevaluatedProperties` true to false | SAFE | tighten | C: `ADDITIONAL_PROPERTIES_NARROWED` |
| O19 | `additionalProperties` false to true | BREAKING | loosen | |
| O20 | `additionalProperties` boolean to schema or schema to boolean | UNDECIDABLE | needs emptiness of the schema; schema to schema recurses | |
| O21 | `const` changed | BREAKING | | O: `response-property-const-changed` |
| O22 | `const` added / removed | add: SAFE; remove: BREAKING | | |
| O23 | `default` added, changed or removed | UNDECIDABLE | annotation; the consumer fills the default | C: `DEFAULT_CHANGED` compatible (schema-level only) |
| O24 | `$ref` retarget | verdict of the recursion on the resolved targets | identical canonical content: SAFE; non-local or unresolvable `$ref`: UNDECIDABLE | |
| O25 | `oneOf` arm added | BREAKING | new data may match an arm the old schema lacks | C: `SUM_TYPE_EXTENDED` backward only |
| O26 | `oneOf` arm removed | SAFE | | |
| O27 | `anyOf` arm added / removed | added: BREAKING; removed: SAFE | | |
| O28 | `allOf` member added / removed | added: SAFE; removed: BREAKING | tighten / loosen | |
| O29 | Old schema wrapped as an arm of a new `oneOf`/`anyOf` | arm additions only (BREAKING) | normalise first | |
| O30 | Arms that cannot be paired (no `const`, `$ref` or `type`+properties identity) | UNDECIDABLE | | |
| O31 | `not` over a finite set (`enum` or `const`) | blocked set grows: SAFE; shrinks: BREAKING; replaced: BREAKING | | C: `NOT_TYPE_*` |
| O32 | `not` over anything else; `if/then/else`; `dependentRequired`; `contains`; `patternProperties`; `multipleOf`; `prefixItems` arity | UNDECIDABLE | emit `U01` (FAM-GATE-15) | |
| O33 | `uniqueItems` to true / to false | SAFE / BREAKING | | |
| O34 | `propertyNames` with `enum` | follows the enum rows O9-O11 | | |
| O35 | `description`, `title`, `examples`, `$comment`, `x-*` | D01 (validation-neutral) | JUDGE: ARGS-EVO-18 | A: `doc` ignored |
| O36 | Draft change (`$schema` value) | UNDECIDABLE | keyword semantics differ | |

### 4. Table 2: input documents (old files read by a new reader)

Test: `L(old) ⊆ L(new)`. Columns as Table 1. "New open/closed" means the new schema's closure.

| # | Schema edit | Verdict | Condition or discriminator | Prior art |
|---|---|---|---|---|
| I1 | Add optional property | SAFE if old node closed; UNDECIDABLE if old open | old open: old files may carry the key with another type. One declared bit ("the old reader rejected unknown keys") resolves it to SAFE | C: STRICT open not BACKWARD, LENIENT is |
| I2 | Add required property, no default | BREAKING | existing files lack it | A: reader field without default is an error; B: `MESSAGE_SAME_REQUIRED_FIELDS` |
| I3 | Add required property with `default` | SAFE | | C: `REQUIRED_ATTRIBUTE_WITH_DEFAULT_ADDED` is compatible |
| I4 | Optional becomes required | BREAKING unless `default` | | O: `request-property-became-required` |
| I5 | Required becomes optional | SAFE | | C: backward |
| I6 | Remove property | BREAKING if new node closed; SAFE if new open (meaning silently dropped: JUDGE, JDOC-EVO-06) | | A: unknown writer field ignored |
| I7 | Widen type | SAFE | `integer`→`number` SAFE, but Confluent `LOGICAL` rejects it | C: `TYPE_EXTENDED` |
| I8 | Narrow type (remove `null`) | BREAKING | | |
| I9 | Add enum value | SAFE | | C: `ENUM_ARRAY_EXTENDED` |
| I10 | Remove enum value | BREAKING | | O: `request-property-enum-value-removed` |
| I11 | Tighten a bound or add one | BREAKING | | O: `request-property-max-decreased`, `-max-set` |
| I12 | Loosen a bound or remove one | SAFE | | |
| I13 | `pattern` added / removed / changed | BREAKING / SAFE / UNDECIDABLE | | O: `request-property-pattern-*` |
| I14 | `format` added, removed or changed | UNDECIDABLE | as O17 | spec 7.2 |
| I15 | `additionalProperties` true to false | BREAKING | | |
| I16 | `additionalProperties` false to true | SAFE | | |
| I17 | boolean to schema or schema to boolean | UNDECIDABLE | | |
| I18 | `const` changed / added / removed | BREAKING / BREAKING / SAFE | | |
| I19 | `default` added, changed or removed | BREAKING | a key absent in an old file now reads a different value (IN-06) | C: `DEFAULT_CHANGED` listed compatible: it checks the schema, not the read value |
| I20 | `$ref` retarget | verdict of the recursion on the resolved targets | | |
| I21 | `oneOf` arm added | SAFE if arms provably disjoint (distinct `const`, disjoint `type` sets, a `oneOf` of `const`); else UNDECIDABLE | exactly-one semantics: an old document may now match two arms | C: `SUM_TYPE_EXTENDED` ignores exclusivity (UNVERIFIED how) |
| I22 | `oneOf` arm removed | BREAKING | | |
| I23 | `anyOf` arm added / removed | SAFE / BREAKING | | |
| I24 | `allOf` member added / removed | BREAKING / SAFE | | |
| I25 | Old schema wrapped as an arm of a new `anyOf` | SAFE | | |
| I26 | Old schema wrapped as an arm of a new `oneOf` | SAFE when the new arm's `type` set is disjoint from the old schema's; else UNDECIDABLE | | |
| I27 | Unpairable arms; `not`, `if/then/else`, `dependentRequired`, `contains`, `patternProperties`, `multipleOf`, tuple arity | UNDECIDABLE | `U01` | |
| I28 | `not` over a finite set | blocked set grows: BREAKING; shrinks: SAFE | | |
| I29 | `uniqueItems` to true / to false | BREAKING / SAFE | | |
| I30 | `propertyNames` with `enum` | follows I9, I10 | | |
| I31 | Annotation keys | D01 | | |

**Reading both tables for a `both` document:** a cell is the worse of its two verdicts (BREAKING over UNDECIDABLE over SAFE). Example, grim lock: added optional property under a closed root is O1 BREAKING and I1 SAFE, so the document verdict is BREAKING and the ledger plus a version bump are required (JDOC-EVO-07).

### 5. The prototype and the corpus

- Prototype: `/tmp/claude-1000/s/645331188365/scratchpad/schemadiff.py` (stdlib, about 230 lines, scratch only, not added to the repository). It walks both schemas in parallel, resolves local `$ref`, memoises `$ref` pairs, and emits `(output verdict, input verdict)` per change.
- Self-test: `/tmp/claude-1000/s/645331188365/scratchpad/selftest.py`, 17 planted edits. Command and result:
  `python3 -I /tmp/claude-1000/s/645331188365/scratchpad/selftest.py | tail -1` prints `fail 0`.
- Pairs (revisions found by `git log` on each schema file):

| Pair | Direction | Old revision | New revision |
|---|---|---|---|
| grim `src/lock/testdata/lock.schema.json` | both | `82b6c9f4` (2026-10-04) | HEAD `d92cbe45` (includes `a9abc607` 2026-11-22 mod kind) |
| grim `src/command/testdata/settings.schema.json` | input | `0e31b382` (2026-11-06) | HEAD |
| ocx `crates/ocx_schema/tests/golden/project.json` | input | `57b177ded^` (before 2026-11-01) | HEAD `fae8ca750` (includes `a8c4ca4c1` 2026-12-07) |
| ocx `.../golden/config.json` | input | tag `v0.6.8` | HEAD |
| ocx `.../golden/reports.json` (56 roots) | output | `v0.6.8:crates/ocx_schema/contract/baseline/reports.json` | HEAD golden |

- Commands: `git -C <repo> log --format='%h %ad %s' --date=short -- <path>` to find revisions; `git -C <repo> show <rev>:<path> > <scratch>/…`; `cd <scratch>/p && python3 -I ../schemadiff.py "" ` for the aggregate JSON; `python3 -I ../schemadiff.py <pair-name> v` for the per-change listing.
- Limits of the prototype (all known): `unevaluatedProperties` is treated like `additionalProperties`; no cross-file `$ref`; `if/then/else`, `contains`, `patternProperties`, `dependentRequired` are U01; no witness-instance validation; I added the `not` and `propertyNames` lattices after the first run revealed them.

### 6. Measured result

Direction-cells are counted only in the document's declared direction (`both` counts two cells per change). D01 and the `$ref` retarget marker are excluded from cells.

| Pair | Findings | D01 | Decided cells | UNDECIDABLE cells | Share | BREAKING / SAFE |
|---|---|---|---|---|---|---|
| lock (grim, both) | 11 | 4 | 14 | 0 | 0.0% | 7 / 7 |
| settings (grim, input) | 8 | 1 | 7 | 0 (1 before `propertyNames` enum) | 0.0% (14.3%) | 0 / 7 |
| project (ocx, input) | 17 | 13 | 3 | 0 | 0.0% | 0 / 3 |
| config (ocx, input) | 19 | 10 | 9 | 8 (all "optional added, old open") | 88.9% | 0 / 1 |
| reports (ocx, output, 56 roots, deduped by `$ref`) | 93 | 34 | 59 | 0 (5 before the `not` lattice) | 0.0% (8.5%) | 15 / 44 |
| **Pooled** | 148 | 62 | 92 | 8 (14 before the two lattices) | **8.7% (15.2% before)** | 22 / 62 |

- Before any fleet-specific lattice: 14 of 92 cells (15.2%) UNDECIDABLE. After declaring reader strictness for `config`: 6 of 92 (6.5%). After adding the `not`-over-finite-set and `propertyNames`-enum lattices: 0 of 84 once strictness is also declared; 8 of 92 (8.7%) with no declaration.
- Split by direction, before the two lattices: output 5 of 66 (7.6%, the 5 are all `not`); input 9 of 26 (34.6%): 8 were "optional added, old open" on `config`, 1 was `propertyNames` on settings.
- The change classes decided (pooled): optional property added (old open) 44, optional added (old closed) 7, enum or `oneOf`-of-`const` value added 7, `const` changed 6 (the `schema_version` bumps in `reports`), `const` added 5, `not`-set shrank 5, property removed 5, required added 2, arm removed 1 (hand-tallied from the per-change listings).
- Cross-check against ocx's own differ on the same range: ocx records B05 x3 and B02 x1 for `reports` (compat-differs). The prototype reports 3 property removals (O5) and 1 `oneOf` arm removal, and 5 `not`-set shrinks that ocx's allowlist would send to `U01` or miss. Counts do not map one to one (different grouping by root), so I claim no parity.
- `project`: after the three normalisations the 17 findings drop to 3 decided cells; before normalisation the `$ref`→`oneOf` wrapper edit (`{ from = "default" }`, commit 57b177ded) produced `type removed` (false BREAKING output) plus a `oneOf arm added` UNDECIDABLE. Normalising "old schema kept as an arm" turned both into one arm addition, SAFE for input because the new object arm is type-disjoint from the old string arm.

### 7. What falls to UNDECIDABLE, and why

| Cause | Cells measured | Resolvable by | Cost |
|---|---|---|---|
| Optional property added, old node open, input | 8 of 14 (`config`) | Manifest declares the old reader strict (rejects unknown keys); or the schema carries `additionalProperties:false` | one manifest field |
| `not` over a finite set | 5 of 14 (`reports`) | A set lattice (done in the prototype) | about 8 lines |
| `propertyNames` with `enum` | 1 of 14 (`settings`) | Reuse the enum lattice (done) | about 3 lines |
| `pattern` changed | 0 measured; present in Table 1 | none in stdlib; ledger entry | judgment |
| `format` | 0 measured | pin format assertion in the validator (FAM-GATE-11); then add/remove decidable, change not | policy |
| `oneOf` arm added, not provably disjoint | 0 measured after normalisation | disjointness proof on `const`/`type`/required-key | about 15 lines |
| `if/then/else`, `contains`, `dependentRequired`, `patternProperties`, `multipleOf`, tuple arity | 0 present in the 5 pairs | U01 (FAM-GATE-15) | none |

Keywords present but unchanged are not findings. In the 5 pairs the prototype saw the keywords `not` and `propertyNames` as outside its first allowlist; no other unmodelled keyword appeared in the 5 pairs (JSON keys counted: 344 lock, 1529 settings, 443 project, 699 config, 9181 reports, includes annotation keys).

## Effect on the existing ruleset

| Rule ID | Status | Exact new rule text proposed | Evidence |
|---|---|---|---|
| FAM-GATE-14 | SHARPENED | Add a second manifest field per `input` or `both` document: `reader = "strict" \| "tolerant"`, and require it whenever the schema carries no `additionalProperties:false` at the root. The differ reads the field for Table 2 row I1; with no field it prints `UNDECIDABLE I1` and the gate stays red. | `config`: 8 of 9 input cells undecidable until declared (88.9% to 0.0%); Confluent resolves the same cell with a policy knob |
| FAM-GATE-15 | SHARPENED | The U01 allowlist includes `not` over a finite `enum`/`const` (set lattice) and `propertyNames` with `enum` (enum lattice). A keyword outside the allowlist stays U01. | 6 of the 14 first-run UNDECIDABLE cells were these two keywords |
| FAM-GATE-02 | SHARPENED | The fidelity line also prints `verdicts: safe=N breaking=N undecidable=N share=P%` per document and direction. | Table in section 6; Habib et al.: a sound-but-incomplete checker must say what it did not decide |
| FAM-GATE-18 | CONFIRMED | (unchanged) | getsentry README "best-effort", "`is_breaking` is just a suggestion"; Confluent has no direction-free verdict; oasdiff is OpenAPI-bound |
| compat-differs rule 9 (output additions INFO) | SHARPENED | "New property, new optional field: INFO when the old output node is open; ERR (class B, JDOC-EVO-07) when the old node carries `additionalProperties:false` or `unevaluatedProperties:false`." | grim lock: 5 optional-property additions are BREAKING in the output column because the root is closed |
| compat-differs IN-01 | SHARPENED | "IN-01 required property added or optional became required (ERR) unless the new property has a `default`." | Confluent `REQUIRED_ATTRIBUTE_WITH_DEFAULT_ADDED` is in both compatible sets; Avro: field with default resolves |
| compat-differs IN-02 | SHARPENED | "IN-02 property removed while the new node is closed (`additionalProperties:false`) or the manifest says `reader = strict` (ERR); INFO otherwise." Read closure from the schema or manifest, not from Rust or Python source. | ocx `config` schema omits closure though the docs call unknown keys an error (measured) |
| compat-differs IN-06 | CONFIRMED | (unchanged) | Table 2 I19; Confluent's `DEFAULT_CHANGED` is schema-level and says nothing about the value an absent key reads as |
| compat-differs IN-07 | SHARPENED | "IN-07 optional property added to an `input` document: SAFE when the old node is closed; UNDECIDABLE (WARN, ledger reason required) when the old node is open and the manifest has no `reader` declaration; SAFE when `reader = strict`. For a `both` document, an added member is also BREAKING in the output column when the old schema is closed (JDOC-EVO-07)." | The old text ties IN-07 to the old reader being `deny_unknown_fields` and calls it forward compatibility; forward compatibility is the output column of a `both` document, and the input cell is decided by closure of the old schema |
| compat-differs B03 | CONFIRMED | (unchanged) | Table 1 O4; Confluent `REQUIRED_ATTRIBUTE_REMOVED` |
| compat-differs B04 | SHARPENED | "B04 type set widened is BREAKING for output, narrowed is SAFE; `integer`→`number` counts as widening; an incomparable change is BREAKING." | Table 1 O6-O8 |
| compat-differs B05 | SHARPENED | "B05 output enum value or `oneOf` arm removed is a policy break, not a validity break. Keep ERR; the ledger reason names the consumer that waits on the value. Never reuse the removed value (JDOC-EVO-08)." | Subset model: SAFE (Table 1 O10, O26); Confluent narrowing is forward-compatible |
| compat-differs B06 | SHARPENED | "B06 splits: bound or `pattern` tightening and loosening decide by direction (Tables 1 and 2); `pattern` changed and `format` changes are UNDECIDABLE and red until a ledger line exists; `propertyNames` with `enum` follows the enum rows." | Confluent: `PATTERN_CHANGED` in neither compatible set; spec: `format` annotation by default |
| JDOC-EVO-16 | CONFIRMED | (unchanged) | oasdiff `x-extensible-enum` and anyOf-open arm; Avro reader default symbol |
| JDOC-EVO-15 | CONFIRMED | (unchanged) | Confluent closed-model table: output additions fail in a closed model |
| FAM-GATE-12, FAM-GATE-16 | CONFIRMED | (unchanged) | The same ledger handles UNDECIDABLE via the existing WARN class (Verdict 6) |
| FAM-GATE open question "Input-direction schema differ" | answered | See Summary 8 and section 6: stdlib decides 91.3% of directed cells on the five pairs with no declaration, 100% with `reader` declared plus two small lattices. UNDECIDABLE keywords are listed in section 7. | Measured |

## Normative guidance candidates

New rules only. Check class: deterministic with a named probe, or judgment with a named heuristic.

- **FAM-GATE-24: Declare the reader's closure for every input and both document.**
  - Rule: a `contract.toml` entry with `direction = "input"` or `"both"` has `reader = "strict" | "tolerant"` unless its schema root has `additionalProperties:false`. MUST, pinned.
  - Rationale: the cell "optional property added, old open, input" is the largest single source of UNDECIDABLE (8 of 14 first-run cells). One declared bit removes it.
  - Verification: grep the manifest for entries missing the field while the schema root lacks `additionalProperties:false`.
  - Check class: deterministic. Probe: `schema_lint.py` reads manifest and root keyword; algorithm is a two-field join.

- **FAM-GATE-25: Emit three verdicts and print the share.**
  - Rule: `contract_diff.py schema` emits `SAFE`, `BREAKING` or `UNDECIDABLE` per direction column, and its fidelity line prints the counts and share per document. UNDECIDABLE is red until a `ledger.toml` line with a reason exists. MUST.
  - Rationale: a two-valued differ turns "I did not look" into "no change" (FAM-GATE-15's failure class, now per cell). Habib et al.'s checker is sound only when it may answer "unknown".
  - Verification: corpus case per UNDECIDABLE cause (pattern changed, format, oneOf non-disjoint, boolean-to-schema); test asserts the share line.
  - Check class: deterministic. Probe: differ self-test.

- **FAM-GATE-26: Normalise before comparing.**
  - Rule: before diffing a node, (a) pair `$ref` targets and memoise the pair, (b) merge a "property added" with its "became required" into one required-added finding, (c) when the new node wraps the old schema as one arm of `oneOf` or `anyOf`, diff the remaining arms as additions. SHOULD.
  - Rationale: without (c) the `{ from = "default" }` edit in ocx project produced a false BREAKING (`type removed`) and a false UNDECIDABLE. Without (a) shared `$defs` findings repeated once per root (134 findings across 56 roots became 93 when deduplicated). Without (b), an added required property on an open schema reported two findings.
  - Verification: corpus cases `wrap_in_oneof`, `shared_def_one_finding`, `required_added_one_finding`.
  - Check class: deterministic. Probe: differ self-test.

- **FAM-GATE-27: Pair composition arms by identity, and prove disjointness for `oneOf`.**
  - Rule: pair `oneOf`/`anyOf` arms by `$ref` target, `const`, `enum`, or `type` plus property names. Arms that cannot be paired are UNDECIDABLE. A `oneOf` arm added to an input document is SAFE only for a `oneOf` of `const` arms or arms with disjoint `type` sets; otherwise UNDECIDABLE. SHOULD.
  - Rationale: `oneOf` means exactly one match; an added arm can make an old file match two (Table 2 I21). schemars emits every Rust enum as `oneOf` of `const`, so the common case is decidable.
  - Verification: corpus case with an overlapping arm yields UNDECIDABLE; a `const` arm yields SAFE.
  - Check class: deterministic. Probe: differ.

- **FAM-GATE-28: Combine direction columns by worst verdict.**
  - Rule: for a `both` document the gate verdict per change is BREAKING if either column is BREAKING, else UNDECIDABLE if either is, else SAFE; the ledger entry names the column. MUST.
  - Rationale: a lockfile is written by a new tool and read by an old one (output column) and the reverse (input column); lock measured 7 BREAKING output cells and 7 SAFE input cells for the same 7 edits.
  - Verification: corpus case on a closed `both` schema with an added optional property expects BREAKING (output column).
  - Check class: deterministic. Probe: differ.

- **Judgment: "Does the schema state what the reader enforces?"**
  - Rule: when `reader = strict` is declared, the schema SHOULD close the node; a manifest field is a bridge, not the end state (JSCH). Heuristic: for each input schema without `additionalProperties:false`, read the reader code or docs for "unknown keys are an error" and compare.
  - Class: judgment plus heuristic (named: reader-closure test). Verification: reviewer applies the test to each manifest `reader = strict` entry.

## AI-agent angle

- **Direction inversion.** An agent that learned "adding an optional property is additive" applies it to a closed lockfile and a closed config. Tables 1 and 2 make the closure a lookup, not a recollection. The lock pair is the live example: 5 additive edits, all BREAKING for older grim.
- **UNDECIDABLE read as pass.** A two-valued differ that crashes or skips on `not` or `format` gets read as clean. A three-valued result with a printed share (FAM-GATE-25) gives the agent a number it can be held to.
- **Noise drives the reason.** 41.9% of findings are doc-only. An agent that sees 148 findings writes `reason = "update"` across all. D01 must be counted but not mixed into the undecidable share.
- **Refactors masquerade as breaks.** The `$ref`→`oneOf` wrapper edit looks like a type removal to a naive differ. FAM-GATE-26(c) stops the agent from either flagging a false break or disabling the rule.
- **Self-approval.** The `reader` field is a new place to self-approve ("tolerant" is the easy value). FAM-GATE-13's baseline rule must cover `contract.toml` changes in the same commit as a schema change; propose a reviewer-visible diff of the manifest.
- **Selecting a differ by name.** An agent asked for "json-schema-diff" installs getsentry or the npm one. FAM-GATE-18 already greps for those names; keep it.

## Contested / evolving

- **Confluent STRICT vs LENIENT on the open-model cell.** STRICT calls "add optional, open" BACKWARD-incompatible; LENIENT calls it compatible. This file calls it UNDECIDABLE and resolves it with a declaration, which is the same decision moved from a registry setting to the manifest. No third source settles it.
- **Is removing an output property a break?** Under the subset model it is SAFE when the new node is closed and UNDECIDABLE when open; ocx B02 and consumer practice call it BREAKING. I keep the presence policy; a team that treats consumers as pure validators could soften O5.
- **Is removing an output enum value a break?** Confluent treats the narrowing as forward-compatible; ocx B05 is ERR. Policy, labelled as such (Effect table).
- **`integer`→`number`.** Safe widening for input by value sets; Confluent's `LOGICAL` rejects it for precision. A repo that pins 2^53 (JDOC-NAME-17) should expect LOGICAL's answer for integer fields near the limit.
- **`default`.** Treated as an annotation by the spec and as compatible by Confluent; this file marks input BREAKING because an absent key then reads differently. A reader that never fills defaults would make this SAFE. UNVERIFIED which fleet readers fill defaults.
- **`unevaluatedProperties`.** Prototype handles it like `additionalProperties`; true semantics depend on sibling applicators and the instance. A gate that sees `unevaluatedProperties` next to `allOf` or `$ref` should emit UNDECIDABLE. Spec text not retrieved.
- **sourcemeta `jsonschema` compatibility command.** Issue 984 closed 2026-09-10; I did not re-check whether a command has shipped (UNVERIFIED as of 2026-12-11). If it has, an input-direction engine in a pinned binary may replace the ocx-side half of this prototype, but not the manifest or ledger.
- **Measured shares are small-sample.** Five pairs from two repos, one of which (`reports`) is 56 roots from one generator. The `not` and `propertyNames` lattices were added after the first run saw them; the 0.0% figure is therefore partly fitted. The 17-edit self-test checks the lattice, not real-world correctness.

## Sources

| # | Source | URL or command | Primary | Read as |
|---|---|---|---|---|
| 1 | Confluent Schema Registry, schema evolution (JSON Schema policy and content-model tables) | https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html | yes | fetched (first 100,000 of 174,020 characters) |
| 2 | Confluent `Difference.java` (change vocabulary) | https://raw.githubusercontent.com/confluentinc/schema-registry/master/json-schema-provider/src/main/java/io/confluent/kafka/schemaregistry/json/diff/Difference.java | yes | fetched |
| 3 | Confluent `SchemaDiff.java` (STRICT and LENIENT compatible sets) | https://raw.githubusercontent.com/confluentinc/schema-registry/master/json-schema-provider/src/main/java/io/confluent/kafka/schemaregistry/json/diff/SchemaDiff.java | yes | fetched |
| 4 | oasdiff rule ids (request and response) | https://raw.githubusercontent.com/oasdiff/oasdiff/main/checker/localizations_src/en/messages.yaml | yes | fetched (first 100,000 of 165,560 characters) |
| 5 | oasdiff breaking-change levels | https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/BREAKING-CHANGES.md | yes | fetched |
| 6 | oasdiff extensible enum | https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/EXTENSIBLE-ENUM.md | yes | fetched |
| 7 | oasdiff checks page (no ids on the page) | https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/CHECKS.md | yes | fetched |
| 8 | buf breaking rules and categories | https://buf.build/docs/breaking/rules/ | yes | fetched |
| 9 | Avro specification, Schema Resolution | https://raw.githubusercontent.com/apache/avro/main/doc/content/en/docs/++version++/Specification/_index.md | yes | fetched (summary returned by the fetch tool) |
| 10 | getsentry/json-schema-diff README | https://github.com/getsentry/json-schema-diff | yes | fetched |
| 11 | JSON Schema community issue 984 (compatibility tool) | https://github.com/json-schema-org/community/issues/984 | yes | fetched |
| 12 | JSON Schema 2020-12 validation spec (`format`, `const`, `default`) | https://json-schema.org/draft/2020-12/json-schema-validation | yes | fetched |
| 13 | Habib et al., "Type Safety with JSON Subschema" | https://arxiv.org/abs/1911.12651 | yes | abstract only |
| 14 | Measured: grim lock pair, `git log` + `git show` + `schemadiff.py lock v` | `git -C /home/mherwig/dev/grimoire-rs/grimoire log --format='%h %ad %s' --date=short -- src/lock/testdata/lock.schema.json` | yes | run |
| 15 | Measured: grim settings pair | same, path `src/command/testdata/settings.schema.json`; `python3 -I ../schemadiff.py settings v` | yes | run |
| 16 | Measured: ocx project, config and reports pairs | `git -C /home/mherwig/dev/ocx-sh/ocx show v0.6.8:crates/ocx_schema/tests/golden/config.json` and the project and reports equivalents; `python3 -I ../schemadiff.py "" ` | yes | run |
| 17 | Local sibling: FAM-GATE ruleset and compat-differs sub-file (rule text this file sharpens) | /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-deterministic-checks.md; .../clijson-deterministic-checks/compat-differs.md | yes (project) | read |
| 18 | Local sibling: JDOC-EVO ruleset (class B rule, JDOC-EVO-07, -15, -16) | /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/jsonspec-versioning-and-evolution.md | yes (project) | read (grep) |
