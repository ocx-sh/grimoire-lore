---
title: JSON sample linter and instance gates, with and without a schema
topic: Deterministic surface and JSON gates - what a schema-less JSON sample linter decides, what needs a schema, and the smallest portable instance-gate set for CI
agent: research subagent (clijson program, deterministic-checks dive)
model: sonnet
date_researched: 2026-12-11
sources_count: 14
scope: |
  Covers: schema-less sample linting of CLI/script JSON output, instance validation against a schema (check-jsonschema, sourcemeta jsonschema, Ajv), invalid-fixture-with-reason, registration test for --format json, conventions of catalog check scripts. Measured against live ocx 0.6.8, grim 0.16.0 and the 14 catalog --format json scripts.
  Not covered: schema authoring (JSCH sibling), schema/compat diffs (sibling dive), argument-surface walkers.
---

# JSON sample linter and instance gates

## Table of contents

1. Summary
2. Findings
   1. Current coverage in the fleet (measured)
   2. Prototype sample linter: what it decides, per rule (measured)
   3. Parser behavior that makes a schema-less linter necessary
   4. Instance validators: check-jsonschema, sourcemeta, Ajv
   5. Instance-gate recipe
   6. Invalid fixture with recorded reason
   7. Registration test for --format json
   8. Conformance corpus and snapshot redactions
   9. Conventions for the catalog's own checks
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- A schema-less sample linter decides parse-level and convention-level rules: one document, top-level object, duplicate keys, NaN/Infinity, integers beyond 2^53-1, timestamp shape on `*_at` keys, trailing newline, no BOM, rerun determinism. It needs no schema.
- It cannot decide: required/optional, enum membership, null-versus-absent intent, key case on map-valued objects, schema_version value, cross-field rules. Those need a schema or a declared policy.
- Key-case is the worst schema-less rule: 100% of its hits on live ocx output were false positives (map keys such as `darwin/amd64`, command names, `os.features` from the OCI platform vocabulary). It needs a schema to tell fields from map keys, or an allowlist of map paths.
- Python `json.loads` accepts duplicate keys (last wins) and `NaN`/`Infinity` by default. A linter must set `object_pairs_hook` and `parse_constant`, or it certifies invalid JSON.
- check-jsonschema 0.40.0 (measured) accepts duplicate keys and `NaN` silently and exits 0. A schema validator is not a strictness gate; run the sample linter in front of it.
- check-jsonschema exits 1 for both a validation failure and a parse failure or bad schema path. "It failed" proves nothing; assert the failure reason.
- The invalid-fixture gate must (a) require failure, (b) require the recorded reason substring, (c) require a reason row for every fixture and a fixture for every row. index/taskfile.yml does all three.
- Every JSON-emitting command needs an instance gate across four paths: success, empty, not-found error, usage error. Clap parse failures are the path most often missed: grim emits empty stdout with rc 64.
- Registration test: derive the command list from `--help` walking (or a typed registry), then require each declared-json leaf to emit one valid document and each undeclared leaf to be listed in an explicit exemption file. ocx has the registry; grim has none.
- Schema-less rerun determinism is cheap: run twice, compare stdout bytes and exit. All 20 sampled live ocx/grim runs were stable; volatility enters through timestamps and paths, so goldens need redaction.
- Fleet state: ocx has 4 layers; grim has example tests only and 0 report schemas (31 report types); index has 14 valid and 38 invalid fixtures; 14 catalog script emitters have 0 schemas and 0 `schema_version`.
- The sample linter does not replace the conformance corpus. Two ocx synthetic cases (`schema_version` mismatch, 2^53-1 integer kept exact) are consumer-behavior cases that no linter observes.
- Catalog checks follow one convention: Python >=3.11 stdlib only, `python3 -I`, exit 0 clean / 1 findings / 2 usage, `--self-test`, `--format json`. Add `schema_version` to the output; none of the 14 emitters have it.
- A JSON stdout from a script must be a single object with a `findings` array, not a bare array: 10 of 14 emitters print bare arrays, which cannot grow a field.

## Findings

### 1. Current coverage in the fleet (measured)

Counts come from the grounding audits in `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/` (`json-output-contracts.md` 1.4 and 2.4, `json-file-formats-and-schemas.md` section 6, `scripts-and-secondary-clis.md`) and from files read directly.

| Surface | Schema | Instance check | Evidence |
|---|---|---|---|
| ocx reports (62 roots) and errors | generated, 13 golden files | 4 layers: golden regen diff, 27-rule contract lint, compat gate with 78-break ledger, 34-case conformance corpus (25 captured, 9 synthetic) plus 80 acceptance files asserting `schema_version` | `/home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/contract/conformance/README.md` |
| grim reports (31 types) | none (`JsonSchema` derive count in `src/api/` is 0; `grim schema --kind` serves 6 schemas, all for TOML inputs) | example tests: 82 `from_str/from_slice` hits, `test_json_interface.py` 19 tests | audit 2.1, 2.4 |
| index (4 handwritten schemas) | metaschema-checked | 14 valid + 38 invalid fixtures, each invalid with a recorded reason | `/home/mherwig/dev/ocx-sh/index/taskfile.yml` lines 49-100 |
| catalog.config | handwritten | `schema-agreement.test.ts`: Ajv (`Ajv2020`) versus the hand-rolled loader on a fixture set, deliberate disagreements asserted explicitly | `/home/mherwig/dev/ocx-sh/catalog/test/config/schema-agreement.test.ts` |
| indexbot, website nav/glossary/legacy, conventions drift (handwritten) | present | indexbot has check-jsonschema as a dev dependency; the 4 website/conventions schemas have no test found | audit section 6 |
| 14 catalog script emitters | none | none; 0 of 14 carry `schema_version` | `scripts-and-secondary-clis.md:51` |

Reading: the instance check exists only where a schema exists, except grim's example tests. A schema-less linter is the only gate that can reach the grim reports and the 14 script emitters today. That is its job, and it should be seen as the floor, not the ceiling.

The schema-agreement test teaches one more pattern: when a schema cannot express a rule (cross-item uniqueness, filesystem containment, a URL's path against another field), record the disagreement as an asserted test case, not a skip, so drift in the dangerous direction (schema rejects what the loader accepts) still fails.

### 2. Prototype sample linter: what it decides, per rule (measured)

A throwaway stdlib linter (`/tmp/claude-1000/s/645331188365/scratchpad/sample_lint.py`, with `selftest.py`, 10 assert cases, passing) ran with `python3 -I`. It runs the command twice with `NO_COLOR=1` and stdin closed, parses stdout with `object_pairs_hook` and `parse_constant`, and applies the rules below. It ran over 20 live ocx/grim invocations (success, empty, not-found, usage), over the 34 ocx conformance instances, and over 14 catalog script emitters (`--format json skills/ux-cli`).

| Rule | Schema-less verdict | Measured result | Needs |
|---|---|---|---|
| Single document on stdout | decides | grim `why x/y`, grim `nonesuchcmd`, grim `version`: rc 64, 0 bytes stdout (clap errors, stderr text only). ocx gives a JSON error doc for the same class (`invalid_command_line`, rc 64) | nothing |
| Top-level object | decides | 4 catalog scripts print `[]` or a bare array (`interface_leak` 10252 bytes, `landing_check`, `strip_prose`, `focus_outline`). 0 ocx/grim documents fail | nothing |
| Duplicate keys | decides, only with `object_pairs_hook` | 0 live hits. Default `json.loads` would never see one | hook |
| NaN / Infinity | decides, only with `parse_constant` | 0 live hits | hook |
| Integer beyond 2^53-1 | decides for values present in the sample | 0 live hits; the ocx `synthetic_size_max_safe_integer` (9007199254740991) correctly passes (boundary is inclusive). The audit's 8 `uint64` fields without bound are invisible in a sample until a large value occurs | schema `maximum` for the field's bound |
| Timestamp shape | decides only for keys matched by a name heuristic (`*_at`, `timestamp`) | 0 violations. `ocx version` `commit.timestamp` is `2026-11-15T22:21:36.000000000Z`: valid RFC 3339 UTC but 9 fractional digits where the other 18 timestamps are whole-second. Regex `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$` passes it; precision drift needs a stricter regex or a schema | schema `format`/`pattern` for exact precision |
| Key case (snake_case) | unsound alone | 7 of 34 conformance instances and 5 of 10 live ocx samples flagged. Every hit was a false positive: `os.features` (OCI platform field), `darwin/amd64` (platform keys in `platform_digests`), `config push` (command-name map), `ocx.sh/duckdb/duckdb@sha256:...` (package-keyed map in `pull`). grim: 0 hits | schema (`additionalProperties` objects are maps) or an allowlist of map paths |
| Enum case | weak | 0 hits on keys named `status kind type code reason action state class level event`. Cannot know whether a string is an enum. ocx `about.shell` = `"Zsh"` (Debug-cased; the audit's finding) is not caught because `shell` is not on the key list | schema `enum`; or a declared key list |
| Declared null policy | decides once the policy is declared | `--null forbid`: 0 nulls in all sampled ocx and grim output. Without a declaration the linter cannot say whether a null is wrong. The audit's contrast (ocx 0 `null` in schema; grim 70/70 `Option` fields as explicit null, `skip_serializing_if` banned) shows both policies are valid, so the declaration must be input | policy flag |
| Version marker | decides under a declared key | grim reports: 0/31 have `schema_version`; all 4 grim reports sampled flagged. grim's error document (`{"error":{...}}`) carries none either. ocx: 0 flagged. | nothing, if the policy requires it; whether it should is a policy |
| Rerun determinism | decides | 0 differences in 20 runs and 14 script runs. ocx `version` embeds a build timestamp but is stable per binary. Volatility to expect: temp paths, durations, `now()` timestamps, map order (grim: 2 `BTreeMap`, 0 `HashMap`, so stable) | nothing |
| BOM, trailing newline | decides | no live hits among valid documents | nothing |
| Required fields, enum membership, nullability intent, unknown fields, `schema_version` value | cannot decide | the 9 synthetic ocx cases (unknown enum, unknown union tag, unknown property, version mismatch, omitted optional) all pass the linter except for the key-case noise | schema + consumer |

Net: a schema-less linter decides 8 of 11 listed rules (document shape, duplicate, non-finite, range of present values, timestamp shape on named keys, declared null policy, version marker presence, determinism). It must not ship a key-case or enum-case rule as a failing gate without a schema or allowlist.

The 14 script emitters, measured: 4 bare arrays, 3 objects without `schema_version` (`guard_recogniser`, `actions_scan`, `page_structure`), 7 needed different argument shapes than my probe gave and exited 1 or 2 with empty stdout. The empty-stdout-on-usage-error path is the same defect as grim's clap failure and a probe catches it.

### 3. Parser behavior that makes a schema-less linter necessary

- Python's `json` module accepts `NaN`, `Infinity`, `-Infinity` and silently keeps the last of duplicate names. Docs: "ignores all but the last name-value pair" and "`parse_constant` ... can be used to raise an exception" ([docs.python.org json](https://docs.python.org/3/library/json.html)). `object_pairs_hook` receives the ordered pair list, so a duplicate is detectable there. Since 3.11 the default int parse limits digit count via the interpreter's integer-string-conversion limit (same page changelog).
- The cross-implementation result is the same story: duplicate-key resolution varies (Python, Go, JavaScript, Ruby, Rust keep the last; Apple's parsers sometimes keep the first; cJSON, R and Lua JSON may keep both). Big-number handling is implementation-defined (`10000000000000000999` becomes a double, an unsigned long long or a string; cJSON turns it into `10000000000000002048`) ([seriot.ch, Parsing JSON is a Minefield](http://seriot.ch/parsing_json.php)).
- JSONTestSuite splits cases into `y_` (must accept), `n_` (must reject) and `i_` (implementation-defined, free to accept or reject) ([nst/JSONTestSuite](https://github.com/nst/JSONTestSuite)). Use that triage for a producer's gate: reject every `n_` shape and every `i_` shape the fleet cannot guarantee consumers handle (duplicate keys, non-finite, out-of-range numbers, lone surrogates, BOM). Strictness belongs to the producer gate; consumers can stay lenient.
- RFC 7493 (I-JSON) names the same set as MUST/SHOULD: no duplicate member names (2.3), numbers within IEEE 754 double with 9007199254740991 as the exact-integer bound (2.2), UTF-8 with no surrogate or noncharacter escapes (2.1), top-level object (4.1/4.2), RFC 3339 timestamps with uppercase letters, explicit zone and seconds always present (4.3) ([RFC 7493](https://www.rfc-editor.org/rfc/rfc7493)). Adopt I-JSON as the sample-linter profile; it is a published, checkable standard and not a house taste.
- Measured corollary: a non-Python consumer (a JS agent, `jq` 1.7 style number handling) differs. `jq` stores numbers as IEEE 754 doubles but preserves a literal's original text if unmutated, and `1E1234567890 | .` prints `1.7976931348623157e+308` ([jq manual](https://jqlang.org/manual/)). A pipeline of `ocx ... | jq` can therefore round-trip a large integer correctly only while it does not do arithmetic on it.

Correct and incorrect hook use:

```python
# incorrect: certifies NaN and duplicates
doc = json.loads(text)

# correct: producer-grade strict parse
def pairs(p):
    d = {}
    for k, v in p:
        if k in d: raise ValueError(f"duplicate key {k!r}")
        d[k] = v
    return d
def const(c): raise ValueError(f"non-finite {c}")
doc = json.loads(text, object_pairs_hook=pairs, parse_constant=const)
```

### 4. Instance validators: check-jsonschema, sourcemeta, Ajv

**check-jsonschema** (measured version 0.40.0 via `uvx check-jsonschema --version`):
- Schema modes, mutually exclusive: `--schemafile`, `--builtin-schema`, `--check-metaschema`. `-o/--output-format` accepts `TEXT` (default) or `JSON` ([usage](https://check-jsonschema.readthedocs.io/en/latest/usage.html)).
- `--disable-formats` and `--regex-variant default|nonunicode|python` exist; format checking is therefore adjustable, and a gate must pin them. `--fill-defaults` is off by default and has undefined behavior across `anyOf`/`oneOf`: never use it in a gate (same page).
- Measured exits: validation failure exits 1; unparseable instance exits 1; missing schema file exits 1; success exits 0 with `ok -- validation done`. Failure types are indistinguishable by exit code. With `-o JSON` the report has `status: "fail"`, an `errors` array (`filename`, `path`, `message`, `has_sub_errors`) and a separate `parse_errors` array, so a gate that wants to tell a parse failure from a validation failure should read `-o JSON` instead of the text.
- Measured: `{"a":1,"a":2}` against `{}` exits 0; `{"a":NaN}` against `{}` exits 0. The validator parses with a lenient parser and is not a strictness gate.
- Measured: integer `9007199254740993` against a schema `maximum: 9007199254740991` fails with a message naming the maximum. A bound written into the schema makes the 2^53 rule decidable.

**sourcemeta jsonschema** (C++ CLI; commands `validate`, `test`, `lint`, `metaschema`, `compile`, `fmt`) ([repo](https://github.com/sourcemeta/jsonschema)):
- `validate <schema> <instance...>`: instance may be `.json`, `.jsonl`, `.jsonl.gz` or a directory. JSONL is validated entry by entry, which makes it the natural validator for JSON Lines output. Validation errors exit 2. Stops at first failing instance unless `--continue/-c`. `--json/-j` emits Flag or Basic output format. `--invalid/-I` asserts the instance fails. `--format-assertion/-F` makes `format` assert (default is annotation) ([validate](https://github.com/sourcemeta/jsonschema/blob/main/docs/validate.markdown)).
- `test` runs suites: JSON object `{ "target": <uri>, "tests": [ { "valid": bool, "description": ..., "data" | "dataPath": ... } ] }`; `--json` yields CTRF output ([test](https://github.com/sourcemeta/jsonschema/blob/main/docs/test.markdown)). This is a ready-made container for the valid/invalid fixtures with a description (the reason) but it asserts only `valid`, so the recorded-reason check below still has to be layered on top. Exit codes of `test` and `lint` are not documented on the pages read; do not hardcode them without running `--help`.
- `lint` is schema-lint (authoring, out of scope here).

**Ajv strict mode** (the validator used by catalog): `strictSchema` fails compilation on unknown keywords, ignored `additionalItems`, `if` without `then`/`else`, `contains` bound keywords without `contains`, unknown formats; `strictTypes` default `"log"`; `strictTuples`; `strictRequired` default disabled; `strictNumbers` makes `type: number|integer` fail for `Infinity` and `NaN` ([Ajv strict mode](https://ajv.js.org/strict-mode.html)). `strictRequired` is the one to switch on for a gate: a `required` name absent from `properties` is a typo that otherwise passes. `strictNumbers` is the schema-side partner of `parse_constant`.

**jq as probe**: `jq -e` exits 0 when the last output is neither `false` nor `null`, 1 for false/null, 4 when no valid result; `-S` sorts keys; `--seq` and `--stream` exist ([jq manual](https://jqlang.org/manual/)). Good for one-line contract asserts in shell (`jq -e 'type=="object" and .schema_version==1'`), poor for duplicate and NaN detection (jq's handling of duplicate keys is not documented in the manual excerpt read; do not rely on it).

### 5. Instance-gate recipe

For each JSON-emitting leaf command, four captured cases, each run with `NO_COLOR=1`, stdin closed, offline, in an empty `HOME`:

| Case | Example (measured) | Gate asserts |
|---|---|---|
| success with data | `ocx --offline --format json status` rc 0 | exactly one document, top-level object, schema if one exists |
| empty | `grim --offline --format json search foo`; ocx corpus `captured_pull_empty`, `captured_lock_empty`, `captured_index_catalog_empty` | list present as `[]`, not absent and not null |
| error (not-found / blocked) | `grim ... describe nonesuch/x` rc 81, `{"error":{...}}`; ocx `captured_error_not_found` | error document on stdout, rc equals document's exit field, stderr is not JSON |
| usage error | ocx: JSON `invalid_command_line` rc 64. grim: rc 64, empty stdout | the same shape as the other errors, or the documented exception |

Pipeline (smallest portable form):

1. Run the sample linter on all four cases (parse strict, I-JSON profile, declared null policy, rerun).
2. If a schema exists, `check-jsonschema --schemafile S -o JSON` (or `jsonschema validate S dir/`) on captured instances; for JSON Lines `jsonschema validate S events.jsonl`.
3. Commit the captured instances (redacted) as corpus files; a decoder or consumer test reads the committed bytes and never regenerates them. ocx's corpus does exactly this ("The files are static ... nothing regenerates them").
4. A mutation set: one captured instance with one deliberate edit per behavior the consumer must handle (unknown enum value, unknown property, omitted optional, 2^53-1 integer, version mismatch). ocx names these `synthetic_*`.
5. Rerun twice in CI; fail on byte difference after redaction.

Correct: the gate covers the not-found and usage paths. Incorrect: a gate that runs only the success path and so never sees grim's clap parse failure producing zero bytes of JSON.

### 6. Invalid fixture with recorded reason

The index gate (`taskfile.yml` 49-100) is the reference pattern:

- Fixture file name prefix up to `-valid-` or `-invalid-` selects the schema (`${base%%-invalid-*}.schema.json`). A missing schema for a fixture is an error.
- `expected-reasons.txt` holds `fixture-name|substring`; the first `|` splits. The comment header and the task description explain why: "a fixture written to prove the D7 reserved-tag rule but rejected by ... the tag-length bound would pass a failure-only gate while certifying nothing."
- The gate asserts three things: (1) the validator fails, (2) its output contains the recorded substring, (3) the reason file and the fixture directory match in both directions, so a deleted fixture cannot leave a rotting row.
- Measured against the repo: 38 invalid fixtures, 39 lines containing `|` in the reasons file (38 rows plus one `|` in the header comment), and `check-jsonschema` produced a path-and-message line such as `$.packages['kitware/cmake']: '...' does not match '^sha256:[a-f0-9]{64}$'`. The substring can be a schema keyword message, a JSON Pointer path, or both.
- Why the reason is mandatory, measured: a syntax error in the fixture (`{"a":`) makes `check-jsonschema` exit 1 with `JSONDecodeError`. That is the same exit code as a genuine validation failure. Without a reason check, a corrupt fixture passes the invalid gate.
- Improve the reason: prefer the JSON path plus keyword (`$.packages['kitware/cmake']` and `does not match`) over free text, and read `-o JSON` where robust (`errors[].path`, `parse_errors` must be empty).

Correct and incorrect:

```
# incorrect (failure-only gate)
if check-jsonschema --schemafile S bad.json; then echo SHOULD FAIL; exit 1; fi

# correct (reason-bound)
out=$(check-jsonschema --schemafile S bad.json 2>&1) && exit 1
case "$out" in *"$want"*) ;; *) echo wrong reason; exit 1;; esac
```

For rules a schema cannot state (the catalog's LABEL_CONFLICT, PATH_ESCAPE, cross-field `base` versus `siteUrl`), the instance gate has a second fixture family: schema accepts, loader rejects, asserted explicitly in code, as `schema-agreement.test.ts` does.

### 7. Registration test for --format json

Claim: "every command that claims `--format json` emits a valid document". Algorithm:

1. Enumerate leaf commands. Source options: ocx has a typed registry where "every leaf command declares its output mode" and a generated `cli.json` golden (audit 1.1); grim has none, so walk `--help` recursively (`Commands:` section, `-h`) to depth until a command has no subcommands.
2. For each leaf, classify: `declares json` (the leaf's `--help` lists `--format <plain|json>`, or the global flag applies) or `exempt` (listed in an exemption file with a reason). Unclassified leaves fail.
3. For each `declares json` leaf, invoke it with a canned minimal argument set from a table (command path -> args), run offline in an empty home, and assert the sample linter passes and the schema (when present) validates. A leaf with no row in the table fails: "registered but unexercised".
4. Reverse check: every row in the table and exemption file names a leaf that still exists (same rot guard as expected-reasons.txt).
5. Count agreement: number of leaves claiming json equals number of schema roots (ocx: 62 roots), or the difference is listed.

The ocx precedent is C-rules over `cli.json` (C01-C09) with 12 permanent exemptions in `contract/exemptions.toml`; the exemption file is where honest gaps live and is reviewable.

Incorrect: relying on a docs page listing commands (grim `json-interface.md`, no mechanical tie to code: the audit found a stale module doc survives).

### 8. Conformance corpus and snapshot redactions

- ocx corpus: `instance.json` plus `expect.json` per case (`root`, `exit_code`, `decode` ok or refused, `outcome`, `unknown` pointers, `fields`, `absent`). Instances were captured against an empty `OCX_HOME`, offline, with machine paths rewritten to `/home/conformance/...`; build provenance is left as captured. Files are static: nothing regenerates them. This is the pattern for a cross-language consumer contract, and it catches what the sample linter cannot (decode of an unknown enum into an `Unknown` arm, exact 2^53-1, a refused `schema_version`).
- Measured: the sample linter on all 34 instances reports nothing but the key-case noise, i.e. it would pass `synthetic_schema_version_mismatch` and `synthetic_unknown_enum_value`. Corpus and linter answer different questions.
- snapbox/trycmd give redaction vocabulary for volatile bytes: `[..]` any characters within a line, `...` own-line wildcard, `[EXE]`, `[ROOT]`, `[CWD]`, custom variables via `insert_var`, `SNAPSHOTS=overwrite` / `TRYCMD=overwrite` to update ([snapbox](https://docs.rs/snapbox/latest/snapbox/), [trycmd](https://docs.rs/trycmd/latest/trycmd/)). For a JSON document, redact by JSON path (replace `timestamp`, `home`, digests) before compare, not by text wildcard; a `[..]` over a whole value hides type changes. Neither page read documents how stdout JSON is compared structurally; snapbox's summary says "JSON comparison" exists, so verify against the version in use before relying on it.
- Rerun determinism and redaction are one rule: if two runs differ only on fields the redaction table lists, the gate passes; every redaction is named and counted so the list cannot grow silently.

### 9. Conventions for the catalog's own checks

Read from `/home/mherwig/dev/ocx-sh/grimoire-lore/skills/ux-agent-interfaces/checks/json_output_check.py` (314 lines):

- Header: `#!/usr/bin/env python3`, PEP 723 block `requires-python = ">=3.11"`, docstring with Usage and exit codes. Invocation `python3 -I json_output_check.py ...`.
- stdlib only (`argparse json os re shlex subprocess sys dataclasses pathlib`). `-I` isolated mode prevents a hostile `json.py` in the cwd being imported.
- Exit codes: 0 clean, 1 findings, 2 usage or a case that did not behave as named. A `Usage` exception maps to 2.
- Runs the CLI with `stdin=DEVNULL`, `capture_output`, `timeout`, `NO_COLOR=1`, `check=False`.
- `--self-test` exists and exits with the same code scheme; `--must-only` softens SHOULD findings.
- Rule IDs like `UX-AGENT-01..14` tie findings to the shipped rule text.
- Gaps measured: none of the 14 `--format json` scripts carry `schema_version`; 10 print a bare array; indent varies (1, 2, none); no `sort_keys`. A new check should print `{"schema_version": 1, "findings": [...]}` with `sort_keys=True`, `indent=2`, final newline, and the linter would pass its own output.

## Normative guidance candidates

1. **A JSON-emitting command writes exactly one JSON document to stdout, and nothing else.** Rationale: agents parse stdout whole; a prefix line breaks them. Verify: run the command, `json.loads(stdout)` must succeed with no remainder. CHECK CLASS: deterministic, JSON sample validation. Algorithm: run with stdin closed and `NO_COLOR=1`; strict-parse stdout; fail on parse error, empty stdout with rc 0, or leading/trailing non-whitespace.

2. **The top-level value is an object.** Rationale: a bare array or scalar cannot gain a field (I-JSON 4.1/4.2); 10 of 14 catalog scripts print bare arrays. Verify: parse; `isinstance(doc, dict)`. CHECK CLASS: deterministic, JSON sample validation. Algorithm: after rule 1, test type; report the command path.

3. **Parse with duplicate-key and non-finite rejection.** Rationale: Python and check-jsonschema accept both silently (measured). Verify: the gate's parser uses `object_pairs_hook` raising on repeat and `parse_constant` raising. CHECK CLASS: deterministic, static source parse plus sample validation. Algorithm: grep the gate for both keyword arguments in every `json.loads`/`json.load` that feeds a verdict; self-test includes `{"a":1,"a":2}` and `{"a":NaN}` cases that must fail.

4. **No integer outside +/-(2^53-1) in a JSON number; larger values are strings.** Rationale: I-JSON 2.2 and JS consumers. Verify: sample walk and schema `maximum`/`minimum`. CHECK CLASS: deterministic, JSON sample validation for present values; schema lint for bounds. Algorithm: recursive walk, flag `int` with `abs(v) > 9007199254740991` and floats that are integral and that large; for schemas, flag `type: integer` with no `maximum` (cap count per schema; ocx has 8 such `uint64` fields).

5. **Timestamps are RFC 3339 UTC with `Z`, one fixed fractional precision per tool, on keys ending `_at` or named `timestamp`.** Rationale: I-JSON 4.3; ocx has whole-second timestamps (18) plus two 9-digit ones. Verify: regex `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` (or one declared fractional variant) over matching keys across all samples in one tool; precision set size must be 1. CHECK CLASS: deterministic, JSON sample validation. Algorithm: collect values by key pattern, `set(len(frac))` over the whole tool; fail if more than one distinct precision.

6. **The null-versus-absent policy is declared once per tool, and the sample linter is given it.** Rationale: ocx and grim opposed but each internally consistent (ocx 0 `null` in schema; grim 70/70 explicit null). Verify: the policy appears in the tool's JSON docs and the gate's flag. CHECK CLASS: deterministic for the instance side. Algorithm: `--null forbid`: any `None` fails; `--null explicit`: any key listed as optional in the schema missing from the sample fails (needs schema); `--null omit`: any `None` fails. The declaration itself is judgment (named heuristic: "a consumer would read absent and null as the same state"; question: does that hold for every field?).

7. **Key case is checked against a schema, or against an allowlist of map-valued paths, never schema-less.** Rationale: measured 100% false positives schema-less (`os.features`, `darwin/amd64`, command names, `name@sha256` keys). Verify: gate has no standalone key-case rule on raw samples. CHECK CLASS: deterministic, schema lint. Algorithm: walk the schema; for each `properties` name test `^[a-z][a-z0-9_]*$` (or the tool's declared case); skip `additionalProperties`/`patternProperties` map keys; list vendor-vocabulary names in an exemption file with a reason.

8. **A failing JSON output shape has an error document on stdout, including parse failures of the CLI's own arguments, or the exception is documented.** Rationale: grim's clap failures print 0 bytes of stdout with `--format json`; ocx emits JSON for the same class. Verify: usage-error probe. CHECK CLASS: deterministic, binary --help walk plus run. Algorithm: for each leaf run with an unknown flag and `--format json`; require rc in the documented usage code and either one JSON error document or an entry in the exception list.

9. **Every JSON-emitting leaf has four gated cases: success, empty, not-found, usage error.** Rationale: success-only gates miss absent-versus-empty and the clap path. Verify: case table and its run. CHECK CLASS: deterministic. Algorithm: table `command -> {success,empty,not_found,usage}` args; each exits as declared (rc recorded) and each stdout passes rule 1 and 2; a leaf with fewer than four rows needs an entry in the exemption file.

10. **Registration test: leaf commands from the `--help` walk equal leaf commands in the case table plus the exemption list.** Rationale: a new command added without a JSON gate cannot slip in. Verify: the test. CHECK CLASS: deterministic, binary --help walk. Algorithm: BFS over `Commands:` headings (`-h`), leaf set L; table keys T; exemptions E; require `L == T union E` and `T intersect E` empty and every E row has a reason.

11. **Every schema has valid fixtures that pass and invalid fixtures that fail for a recorded reason.** Rationale: a failure-only gate passes a corrupt fixture (measured: parse error and validation error both exit 1 with check-jsonschema 0.40.0). Verify: the index-pattern task. CHECK CLASS: deterministic, JSON sample validation. Algorithm: for each `invalid/*.json` require validator non-zero AND output contains the substring after the first `|` in `expected-reasons.txt` AND no `parse_errors` AND two-way match between files and rows.

12. **Run the validator with `-o JSON` or a pinned flag set in gates.** Rationale: `format` is annotation-only by default in sourcemeta (`-F` to assert) and check-jsonschema has `--disable-formats`, `--regex-variant`; unpinned flags change verdicts across versions. Verify: gate command line. CHECK CLASS: deterministic, grep. Algorithm: grep CI files for `check-jsonschema` and `jsonschema validate` invocations; require `--schemafile`/schema, a pinned tool version (`uvx check-jsonschema==0.40.0`, not unpinned) and no `--fill-defaults`.

13. **Enable Ajv `strictRequired` and `strictSchema` (and `strictNumbers` default) when schemas are validated with Ajv.** Rationale: catches `required` names that no property defines. Verify: Ajv construction in the test helper. CHECK CLASS: deterministic, static source parse. Algorithm: grep `new Ajv(2020)?\(` options for `strict: true` or `strictRequired: true`.

14. **Output is byte-stable across two runs once the named redactions are applied.** Rationale: golden diffs and agent caching depend on it. Verify: run twice. CHECK CLASS: deterministic, rerun. Algorithm: two runs in a clean temp home; compare bytes after replacing each redaction path (timestamp, home, digest, duration) with a typed placeholder; fail on any other difference; list of redaction paths is a reviewed file.

15. **Captured instances are committed as static files; synthetic mutations each change one thing and name it.** Rationale: ocx corpus (25 captured, 9 synthetic). Verify: a corpus README table with a `Derived from` and `Mutation` column. CHECK CLASS: judgment. Reading heuristic: "one mutation per case". Question: could a failure in this case be caused by two different edits?

16. **When a schema cannot express a rule, record a deliberate-disagreement test, not a skip.** Rationale: `schema-agreement.test.ts`. Verify: each skipped schema rule has a test asserting schema valid and loader rejects. CHECK CLASS: judgment. Heuristic: "name the rule the schema cannot state". Question: is every loader rejection that the schema accepts listed and asserted?

17. **Catalog check scripts: Python >=3.11 stdlib, run as `python3 -I`, exit 0 clean / 1 findings / 2 usage, `--self-test`, and `--format json` printing `{"schema_version":1,"findings":[...]}`.** Rationale: portability and consistency (14 emitters have 0 versions; 10 bare arrays). Verify: lint the catalog. CHECK CLASS: deterministic, static source parse plus run. Algorithm: AST: parse `import` set against `sys.stdlib_module_names`; require a `--self-test` argument and a `PEP 723` `requires-python` line; run `--self-test` expect rc 0; run `--format json` on a fixture and run the sample linter with `--require-key schema_version,findings`.

18. **Output ordering is stable: `sort_keys=True` for emitted findings, explicit sort for lists.** Rationale: reruns and diff-friendly. Verify: grep `json.dumps(` calls. CHECK CLASS: deterministic, grep. Algorithm: every `json.dumps` in a `--format json` path has `sort_keys=True` and a fixed `indent`; 0 of 14 emitters have `sort_keys`.

19. **JSON Lines output validates per line.** Rationale: sourcemeta validates `.jsonl` entry-by-entry; one bad line otherwise poisons a stream. Verify: run and validate each line with rule 1-3 on the line. CHECK CLASS: deterministic. Algorithm: split on `\n`; each non-empty line strict-parses to an object with the discriminator key; empty trailing line allowed; no pretty-printed lines.

20. **Enum value case is one of the tool's declared case styles, decided on schema `enum` arrays.** Rationale: ocx snake_case enums versus `about.shell` = `"Zsh"`; grim kebab vs lowercase mix. Verify: schema walk. CHECK CLASS: deterministic, schema lint. Algorithm: gather all `enum` arrays in a schema, test each member against the tool's regex; report mixed separators within one tool. Schema-less version is judgment: "does this string field take a closed set of values?"

## AI-agent angle

When DESIGNING:
- An LLM writes `json.loads` and trusts it: it accepts NaN and duplicates. Catch: self-test with those inputs (rule 3).
- It writes a failure-only invalid-fixture test, and a corrupt fixture then passes. Catch: reason substring and parse-error check (rule 11).
- It tests only the happy path; the clap/usage path and the empty list are missed. Catch: four-case table (rule 9) and registration test (rule 10).
- It prints a bare array from a script, because "it is a list of findings". Catch: top-level object check (rule 2).
- It adds a snake_case regex over all keys of a sample and drowns in map-key false positives, or silently drops the rule. Catch: schema-driven key case (rule 7).
- It declares both `null` and omitted for optional fields across commands. Catch: declared policy flag (rule 6).
- It regenerates golden files on a red test (`SNAPSHOTS=overwrite`) so the gate follows the code. Catch: corpus bytes are static; CI refuses golden diffs without the ledger change (compat sibling).
- It hand-writes a timestamp with local offset or sub-second noise. Catch: timestamp precision set size (rule 5).

When CALLING:
- It assumes `--format json` works on every subcommand because it worked on one; grim `version` and clap errors return empty stdout. Catch: run with `--format json` and require one document or rc-documented exception (rule 8).
- It parses an integer over 2^53 in a JS-based tool (an MCP tool wrapper) and loses digits. Catch: range rule on producer side (rule 4).
- It runs `check-jsonschema` and reads exit 1 as "invalid" when the file was unparseable. Catch: `-o JSON`, read `parse_errors`.
- It reads a report and an error with the same `if "error" in doc` heuristic; ocx error docs have `schema_version` and `command`, grim's do not. Catch: the error document shape is a fixture (case `not_found`).
- It copies flags between tools (ocx `--format json` into a script that has `--json`). Catch: registration test of flag spelling (arg-surface sibling).

## Contested / evolving

- **Strict producer, lenient consumer vs strict both.** I-JSON's Must-Ignore (4.2) says consumers ignore unknown members; ocx's conformance decoder ignores unknown properties and keeps unknown enum values in an `Unknown` arm. Trend as of 2026-12: strict producer gates plus tolerant consumers; do not make an agent consumer fail on an unknown field.
- **Null vs absent.** Both fleet tools are internally consistent with opposite policies (ocx no null, grim explicit null). No standard decides; the declaration is the rule.
- **Schema-less linters in general.** sourcemeta `jsonschema` is actively adding commands (`lint`, `test`, `codegen`, `encode`, `decode`, `llm` as listed in the 2026 README read), so its exit-code and output contracts may change; pin the version in CI. check-jsonschema at 0.40.0 is pre-1.0; behavior on `-o JSON` keys may shift.
- **Duplicate-key strictness.** RFC 8259 only says names SHOULD be unique; RFC 7493 forbids them. Parsers diverge (seriot.ch, last-wins is most common, JSON-parsing differs). The trend is toward rejection in security-sensitive contexts; a producer gate costs nothing.
- **JSON Schema dialect**: Ajv `Ajv2020` (draft 2020-12) used by catalog; check-jsonschema and sourcemeta follow the `$schema` of the schema. Pin dialect in the schema and check it in the metaschema step.
- **JSONTestSuite and snapbox-style JSON comparison**: `i_` outcomes are implementation-defined by design, so no consensus will emerge; snapbox JSON comparison semantics were not documented in the page read, verify per version.
- Era note: the Python 3.11 integer-digit limit and `json` defaults are 3.11-and-later facts; the fleet runs 3.11+ in catalog scripts and 3.14 in this environment.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://check-jsonschema.readthedocs.io/en/latest/usage.html | check-jsonschema usage docs (primary) | 2026, tool 0.40.0 | exact flags, `-o JSON`, `--fill-defaults` hazard |
| https://ajv.js.org/strict-mode.html | Ajv strict mode (primary) | current Ajv 8 | exact `strictRequired`/`strictNumbers` options |
| https://github.com/sourcemeta/jsonschema | sourcemeta jsonschema README (primary) | 2026 | command list, install, lint/test/validate |
| https://github.com/sourcemeta/jsonschema/blob/main/docs/validate.markdown | validate command docs (primary) | 2026 | exit code 2, JSONL, `--continue`, `-F` |
| https://github.com/sourcemeta/jsonschema/blob/main/docs/test.markdown | test command docs (primary) | 2026 | test-suite format, CTRF output |
| https://docs.python.org/3/library/json.html | Python json docs (primary) | 3.11+ | duplicates, `parse_constant`, `object_pairs_hook` |
| https://github.com/nst/JSONTestSuite | JSONTestSuite repo (primary) | ~2016, maintained | y_/n_/i_ triage |
| http://seriot.ch/parsing_json.php | Parsing JSON is a Minefield (primary research) | 2016 | cross-parser duplicate/number behavior |
| https://www.rfc-editor.org/rfc/rfc7493 | I-JSON (primary standard) | 2015 | number range, duplicates, time rules |
| https://docs.rs/snapbox/latest/snapbox/ | snapbox docs (primary) | v1.2.2 | redaction vocabulary |
| https://docs.rs/trycmd/latest/trycmd/ | trycmd docs (primary) | current | `TRYCMD=overwrite`, status lines |
| https://jqlang.org/manual/ | jq manual (primary) | 1.7+ | `-e` exit codes, number precision |
| /home/mherwig/dev/ocx-sh/grimoire-lore/skills/ux-agent-interfaces/checks/json_output_check.py | catalog's own check (local primary) | 2026-12 | conventions to follow |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/contract/conformance/README.md | ocx conformance corpus (local primary) | 2026-12 | static-instance pattern |
| /home/mherwig/dev/ocx-sh/index/taskfile.yml (lines 49-100) | index schema:validate task (local primary) | 2026-12 | reason-recorded gate |
| /home/mherwig/dev/ocx-sh/catalog/test/config/schema-agreement.test.ts | schema vs loader agreement (local primary) | 2026-12 | deliberate-disagreement pattern |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/ | fleet audits (local) | 2026-12 | counts used throughout |
