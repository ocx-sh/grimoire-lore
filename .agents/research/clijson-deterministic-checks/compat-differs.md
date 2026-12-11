---
title: Surface and schema compatibility differs - rule IDs, directions, baselines, ledgers, witnesses, known misses
topic: Deterministic surface and JSON gates - how a surface-snapshot differ and a schema compatibility differ classify changes, and the smallest portable checker set
agent: research subagent (compat-differs dive)
model: sonnet
date_researched: 2026-12-11
sources_count: 19
scope: |
  Covers: classification mechanics of buf breaking, oasdiff, Confluent Schema Registry, cargo-semver-checks, cargo-public-api, AIP-180, and four JSON Schema differs; measured behaviour of the ocx compat gate (v0.6.8 baseline against current goldens); the decision of surface-diff and schema-diff rule IDs, baseline, ledger, witness replay and known-misses text.
  Not covered: deciding WHAT is breaking (ARGS-EVO and JDOC-EVO own that; their tables are taken as input: cliarg-surface-evolution/breaking-change-policy-and-stability-tiers.md section 7 and jsonspec-versioning-and-evolution/version-marker-and-bump-policy.md section 3); deprecation windows; the lint half of the checker set (static schema lint, flag-name lint) beyond naming where it plugs in.
  Not measured: oasdiff was not run (no OpenAPI wrapper built, binary absent); the Confluent page was read to character 100000 of 174020 only.
---

# Surface and schema compatibility differs

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. How the reference differs classify
   2. Direction: request vs response, input vs output
   3. JSON Schema differs that exist as of 2026-12, evaluated
   4. Measured: the ocx compat gate
   5. Measured: replay of v0.6.8 baseline to current goldens, ocx differ vs getsentry differ
   6. Measured: would the last 3 months of grim and ocx-mirror schema changes be caught
   7. Baseline choice
   8. Acknowledgement ledger
   9. Witness replay
   10. Known-misses statements
   11. The smallest portable checker set
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Run exactly one surface differ and one schema differ per repo, both comparing the working tree against the LAST RELEASE TAG, never main; main is where the break lands, so main-vs-main compares the break to itself. ocx pins this in a committed `baseline/RELEASE` file (`v0.6.8`).
- A differ cannot be neutral about direction: the same schema edit is additive for an output document and breaking for an input document. Measured: getsentry `json-schema-diff` 0.1.8 flagged 39 property additions to ocx OUTPUT reports as breaking and called the one real property removal not breaking.
- Ship a surface dump (`--help` walk or a tool-native dump) and diff dumps, not source. A plain help walk decides about 12 of the 50 ARGS-EVO change kinds; a typed dump (aliases, hidden, default, value type, choices, requires/conflicts, env registry) decides about 30. The dump format is the limit, not the differ.
- Differ output has three levels, `ERR` (definite break), `WARN` (cannot be confirmed), `INFO` (additive); only ERR gates by default. This is oasdiff's model and ocx's `needs-review` pattern; WARN must still demand a one-line ledger reason, never silence.
- Every finding is keyed `(document, subjects, rule, pointer)`. A breaking finding needs a ledger entry and a version bump of every subject it reaches; an entry that matches no finding is stale and reds. ocx: 78 entries = 62 coded findings + 16 `semantic` entries that are never stale.
- Description and help-text changes must be detected and routed (`doc` entry, no bump) or the contract is silently reworded: 46 of ocx's 78 ledger entries (59%) are `doc`. Detect, never gate hard.
- Rotate the baseline only by a script that refuses unless the tag exists, is an ancestor of HEAD, and holds every golden (`task contract:rotate TAG=vX.Y.Z`), and a lint reds "rotation pending" after a release until it ran.
- Witness replay is two corpora: (1) captured real documents (ocx: 25 `captured_*` instances) validated against the CURRENT schema, (2) recorded argv lines parsed against the CURRENT binary in a no-side-effect parse mode. Both are decided by the tool itself, not by a differ's model, which is how cargo-semver-checks plans to close its biggest false-negative class (witness programs compiled by rustc).
- Every differ ships a known-misses statement. Minimum: behaviour changes with unchanged spelling, default flips it cannot see in the dump, description sentences that carry a rule, cross-field semantic validation (`platforms: required with a build`) that the schema does not express, and anything under an experimental tier.
- A generated schema that is not committed has no baseline and no gate: ocx-mirror's `ocx-mirror schema plan|dist` (schemars, `jsonschema` feature) is generated on demand; its two `feat!:` commits in the last 3 months (2026-12-02, 2026-12-04) would be caught by nothing.
- A committed golden schema with no baseline and no differ (grim `src/*/testdata/*.schema.json`, 21 schema-touching commits since 2026-09-11) is a snapshot-accept test: the diff is visible in review, never classified.
- Naive keyword differs mis-classify widenings. grim's `3b5ee406`-era edit `633b47a5` turned `"type": "boolean"` into `anyOf [boolean, enum]` on an INPUT document: a `type-changed` walker calls it breaking, a subsumption-aware differ calls it additive.
- Atlassian `json-schema-diff` 1.0.0 (last npm publish 2025-11-21) failed on all 56 ocx report roots with "Circular $ref pointer found"; getsentry 0.1.8 stack-overflowed on 1 of 56 (`Dependencies`). Any adopter with recursive `$defs` needs its own structural differ or a pre-flattening step; budget for it.
- Use ocx-style closed rule IDs (`B*`, `G*`, `R*`, `D01`, `U01`) and a mutation corpus where every ID has at least one case: ocx has 73 case directories (45 `break`, 28 `non_break`) and a test that reds when any code is unexercised.
- An unmodelled keyword (`U01`) must be a finding, not a skip: the ocx differ reads every keyword (counted against a raw key walk) and breaks on any keyword outside its allowlist, so "the differ did not look" is impossible to confuse with "nothing changed".
- Minimal portable set is five scripts: surface-dump, surface-diff, schema-lint, sample-validate (witness), schema-diff, plus one ledger file and one baseline directory. Nothing else is required to start.

## Findings

### 1. How the reference differs classify

**buf breaking (Protobuf).** Four ordered categories, strictest first. `FILE` (default) "detects changes that move generated code between files"; `PACKAGE` checks generated code per package; `WIRE_JSON` "detects changes that break binary or JSON encoding" and is the documented recommended minimum; `WIRE` breaks binary encoding only. `FILE` and `PACKAGE` protect generated source; `WIRE` and `WIRE_JSON` do not. Removing an enum value is "perfectly wire compatible" yet breaks code that references it ([buf breaking rules](https://buf.build/docs/breaking/rules/)). Example rule IDs: `FIELD_NO_DELETE`, `FIELD_SAME_TYPE`, `FIELD_SAME_NAME` (JSON name), `FIELD_NO_DELETE_UNLESS_NAME_RESERVED` (WIRE_JSON), `FIELD_NO_DELETE_UNLESS_NUMBER_RESERVED` (WIRE). The README's canonical baseline is `buf breaking --against '.git#branch=main'`, and `--against` also takes a directory, tarball, zip or image ([buf README](https://raw.githubusercontent.com/bufbuild/buf/main/README.md)). Take from buf: the category is "what consumer population do we protect", chosen once per repo, and each rule belongs to exactly one category.

**oasdiff (OpenAPI).** Three levels: `ERR` definite break, `WARN` "cannot be confirmed from the spec", `INFO` non-breaking; `breaking` prints ERR and WARN, `changelog` prints all three; `--fail-on ERR|WARN` sets the exit code; `--severity-levels` re-levels or disables a check; `--err-ignore` and `--warn-ignore` take a file of acknowledged changes ([BREAKING-CHANGES.md](https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/BREAKING-CHANGES.md)). Each check carries `effect` (widens, narrows, incomparable, unknown, violation, none), `direction` (request, response, none), and `guards` (read-only/write-only, sanctioned, non-success, has-default, negotiated, required-in-requests); "narrowing requests and widening responses break clients" ([CHECKS.md](https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/CHECKS.md)). `x-extensible-enum` marks an enum open: adding a value in a response or callback is not reported; the request case is not documented, so treat it as an ordinary enum ([EXTENSIBLE-ENUM.md](https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/EXTENSIBLE-ENUM.md)). A deprecated-then-sunset removal is the `sanctioned` guard: the deprecation window is machine-readable input to the differ, not a reviewer's memory. Not verified by reading: the per-rule ID-to-level table (CHECKS.md does not list it; `oasdiff checks changelog --format json` would), and `SEVERITY-LEVELS.md` (404).

**Confluent Schema Registry.** Modes are `BACKWARD` (default), `BACKWARD_TRANSITIVE`, `FORWARD`, `FORWARD_TRANSITIVE`, `FULL`, `FULL_TRANSITIVE`, `NONE`. BACKWARD means consumers on the new schema read old data, so upgrade consumers first; FORWARD means consumers on the last schema read new data, so upgrade producers first; FULL lets them upgrade independently. For JSON Schema the verdict depends on the content model: with the `STRICT` policy and an open model (`additionalProperties` omitted or true) a FORWARD-compatible change may add properties; with a closed model (`additionalProperties: false`) adding or removing a required field is not allowed in any mode ([Schema Evolution and Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html), read to char 100000). Take from Confluent: (a) a differ must read `additionalProperties` to classify, so an unset `additionalProperties` is a lint finding; (b) TRANSITIVE vs last-only is a baseline question (section 7).

**AIP-180.** Source, wire and semantic compatibility are separate. Breaking: removing a field, changing a type "even to a wire-compatible type", moving a field into or out of a `oneof`, removing an enum value, changing a static default, and "changing how a field with a default is serialized, such as switching between omitting and including it when it equals the default". Renaming is remove plus add. New required fields are prohibited only in requests; enum additions are free only for request-only enums, response enums must document that they may grow ([AIP-180](https://google.aip.dev/180)).

**cargo-semver-checks and cargo-public-api (Rust API surface).** cargo-semver-checks reads rustdoc JSON and runs Trustfall-query lints; its baseline defaults to the previous crates.io version, overridable with `--baseline-version`, `--baseline-rev`, `--baseline-root`, `--baseline-rustdoc`. Documented misses: type changes of fields and parameters, generics and lifetimes, and subset-of-features breaks; only selected features, cfg flags and targets are checked ([README](https://raw.githubusercontent.com/obi1kenobi/cargo-semver-checks/main/README.md)). The 2026 project goal says it ships 245 lints; the two largest remaining error classes are false negatives from type changes (example `fn example(x: i64)` to `fn example(x: String)`) and false positives from cross-crate re-exports; the plan is to generate "witness" programs that `cargo check` compiles so rustc arbitrates ([Rust project goal 2026](https://goals.rust-lang.org/2026/cargo-semver-checks.html)). The design stance is that a false positive is a bug ([README](https://raw.githubusercontent.com/obi1kenobi/cargo-semver-checks/main/README.md)). cargo-public-api is the snapshot style: a test writes the public API to `tests/snapshots/public-api.txt`; `UPDATE_SNAPSHOTS=yes cargo test` accepts a deliberate change; `cargo public-api diff latest` or `diff ref1..ref2` diffs against a release or git range; it needs a pinned nightly (nightly-2025-11-22 or later for the current release) ([README](https://raw.githubusercontent.com/cargo-public-api/cargo-public-api/main/README.md)). Take from the pair: a snapshot gives visibility with zero classification (any diff is a review prompt); a classifying differ gives a verdict with a known-miss list. ocx uses both layers (snapshot goldens plus differ).

Correct vs incorrect stance:

```text
INCORRECT: "The differ passed, so the interface did not break."
CORRECT:   "The differ found no coded finding in the modelled change kinds; the
            known-misses list (behaviour at unchanged spelling, description
            sentences, cross-field validation) is covered by the changelog '!'
            line and the semantic ledger entry."
```

### 2. Direction: request vs response, input vs output

The one table every schema differ needs, derived from oasdiff's `direction` plus `effect`, AIP-180, and Confluent. "Input document" = a document the tool reads (config, manifest, spec file, request, CLI args). "Output document" = a document the tool emits (`--format json` report, error object, lock file written for others, event line). A document the tool both writes and later re-reads (lockfile, state file) is BOTH: apply both columns.

| Schema change | Output document (consumers read) | Input document (tool reads) |
|---|---|---|
| Property removed | ERR (consumers parse a missing key) | INFO if the reader tolerates unknown keys; ERR if it is `deny_unknown_fields` (file in the wild now fails) |
| Property added, optional | INFO | INFO (WARN if the reader is `deny_unknown_fields` and files are written ahead of the tool, i.e. forward compat) |
| Property added, required | INFO | ERR (existing files fail) |
| Optional became required | INFO | ERR |
| Required became optional | ERR (consumers assumed presence) | INFO |
| Type changed | ERR | ERR, except widening (see next) |
| Type widened (`boolean` to `anyOf[boolean, enum]`, `integer` to `number`) | ERR for typed consumers, WARN for dynamic ones | INFO |
| Type narrowed | INFO only if the emitter already honoured the narrow form | ERR |
| Enum value added | INFO if the enum is documented open, else WARN | INFO |
| Enum value removed | ERR | ERR (old files now fail) |
| Constraint tightened (`maxLength`, `pattern`, `minimum`) | INFO (emitter promise, but a promise broken is ERR next time) | ERR |
| Constraint loosened | ERR for consumers that rely on the bound | INFO |
| Default changed | ERR (AIP-180: static default) | ERR |
| Omit-vs-emit-when-default flipped | ERR when it was always emitted and now omitted | INFO |
| `description` reworded | `D01` detect; `doc` ledger entry, no bump | same |
| Keyword the differ does not model | `U01`: ERR until a human supplies an entry | same |

Direction for the ocx differ is fixed per document kind (`Kind::Reports`, `Errors`, `Cli`, `VendorManifest`, `Input`): ocx treats reports and errors as output and records no input document diff (`Kind::Input => Diff::default()`), which is a known gap (section 10).

### 3. JSON Schema differs that exist as of 2026-12, evaluated

| Tool | Version / date | Direction model | Result on ocx reports (56 roots), measured 2026-12-11 | Verdict |
|---|---|---|---|---|
| getsentry/json-schema-diff (Rust crate `json-schema-diff`) | 0.1.8; `cargo install json-schema-diff --features build-binary` | Validator-style (data valid under old, invalid under new); `is_breaking` is "just a suggestion"; draft-07 target; "best-effort" ([repo](https://github.com/getsentry/json-schema-diff)) | 55 ran, 1 stack overflow (`Dependencies`). 39 `PropertyAdd` flagged breaking (12 roots), 2 `RequiredAdd` breaking, 3 `ConstAdd` (schema_version bump) breaking, 2 `PropertyRemove` NOT breaking (`config_path`), no enum-removal finding at all | Input-direction only. Usable as an INPUT-document differ for draft-07 schemas without deep recursion. Wrong for output documents. |
| Atlassian json-schema-diff (npm `json-schema-diff`) | 1.0.0, last modified 2025-11-21 (npm registry) | Reports added/removed JSON subschemas (`addedJsonSchema`, `removedJsonSchema`), a set-difference of accepted documents | 0 of 56 roots analysed: "Circular $ref pointer found" for every root even after pruning `$defs` to the reachable set | Not adoptable for recursive schemas. Direction-neutral; the caller interprets which set is bad. |
| jsonschema-diff (PyPI) | 0.1.11 | Text renderer (`--exit-code` returns 1 on any difference); no breaking classification | not run on the corpus | A change viewer, not a gate. |
| oasdiff (Go) | current as of 2026-12 | Direction x effect x guards, ERR/WARN/INFO, `x-extensible-enum`, ledger via `--err-ignore` | not run (needs the schema wrapped in an OpenAPI document) | Reference model for rule IDs and levels; the only one that is direction-aware by construction. Adopt for repos whose JSON documents are API responses described in OpenAPI. |
| sourcemeta/jsonschema (C++ CLI) | GSoC 2026 project "JSON Schema Compatibility Checker" (issue 984) closed as completed 2026-09-10, plan: a `compatibility` command on this CLI | planned: backward/forward, 20+ rules mapped from buf and Confluent | The README commands list (`validate`, `lint`, `bundle`, `upgrade`, `inspect`, `codegen`...) shows no compatibility command ([repo](https://github.com/sourcemeta/jsonschema)); [issue](https://github.com/json-schema-org/community/issues/984) | Watch. Not citable as shipped on 2026-12-11. |
| ocx `compat.rs` (in-repo) | v0.7 line, `crates/ocx_sdkgen/src/compat.rs` | Output (reports, errors) plus a CLI-grammar differ (`G*`) | exact: see section 5 | The only differ here that covers both documents and CLI grammar; tied to ocx's own representation subset. |

The JSON Schema organisation states there is no official breaking-change tool and calls getsentry and the npm tool "work-in-progress" with incomplete keyword coverage ([issue 984](https://github.com/json-schema-org/community/issues/984)). Decision: adopting repositories do not take a dependency on any of these as the gate. They either (a) diff a SIMPLE subset of schema they control with a small in-repo differ using the ocx rule IDs, with every other keyword a `U01` finding, or (b) use oasdiff if the documents are OpenAPI.

### 4. Measured: the ocx compat gate

`cargo test -p ocx_sdkgen --test compat_gate` on 2026-12-11: 29 tests passed in 0.88 s (after compile). Facts from the source and the corpus:

- Documents compared: `reports` (`--format json` payload types, a bundle of 56 root names over `$defs`), `errors` (exit-code and slug registries), `cli` (command grammar, output modes, env manifest, retired names), and `vendor-manifest` when the baseline has it.
- Codes (27 IDs in `compat.rs`): `B01-B08` schema breaks (root removed, property removed, required became optional, type or resolved target changed, enum value or union variant removed, pattern/format/min/max/maxLength/uniqueItems/propertyNames changed, opaque leaf became structured, enum entry renamed), `D01` description changed, `U01` keyword outside the representation subset, `R01-R03` exit code and slug, `G01-G15` CLI grammar (command removed or hidden without deprecation; long flag removed or renamed outside a window; short letter changed; required argument added; choice removed; value type changed; positional order/arity/terminator semantics; flag no longer global; default changed; requires/conflicts added; `require_equals` on or `allow_hyphen_values` off; output mode changed; env var removed; env value type narrowed; `stdin_secret` changed).
- Additive changes produce no coded finding: no `INFO` stream exists. That is a deliberate simplification: the gate reds on findings, never on the absence of one.
- `$def` names are not contract: `$ref`s are resolved and findings attribute to every root or command that reaches the node (`subjects`). Reordering `x-ocx-enum` entries, union arms, named args or env entries is not a change; moving a positional is ([compat_corpus README](/home/mherwig/dev/ocx-sh/ocx/crates/ocx_sdkgen/tests/compat_corpus/README.md)).
- Corpus: 73 case directories (the task brief said 74; the 74th entry in the directory is `README.md`): 45 `break`, 28 `non_break`. The test asserts exact `(code, pointer, subjects)` triples per case, asserts the differ read exactly `raw_keys(base) + raw_keys(current)` keywords, and reds if any `Code::ALL` entry has no case. Exercised counts: B02 2, B04 4, B05 3, G06 4, D01 4, others 1-3 each, all 28 codes at least once.
- Gate semantics (`compat::gate`): every finding without a ledger entry is `Unacknowledged`; an entry with no matching finding is `Stale` (except `semantic`); each subject an entry lists must carry version baseline + 1 or the gate emits `Version { expected, found }`; a version bump without an entry also reds; a `doc` entry bumps nothing.
- Live check: `the_live_goldens_hold_against_the_baseline_and_the_ledger` compares `crates/ocx_schema/tests/golden/*.json` with `contract/baseline/*.json` and returns early only while `baseline/` is absent, a state `test/lint/test_contract_baseline.py` polices.
- `task contract:rotate TAG=vX.Y.Z` ([contract.taskfile.yml](/home/mherwig/dev/ocx-sh/ocx/taskfiles/contract.taskfile.yml)): refuses unless TAG matches `vX.Y.Z`, the tag exists, "$TAG is not an ancestor of HEAD" is false, and every golden exists at that tag (a missing `vendor-manifest.json` at an old tag is tolerated, the other three are required); copies the tag's goldens into `baseline/`, writes `baseline/RELEASE`, drops every `[[break]]` table from `ledger.toml` while keeping its header, and prints the commit instruction ("commit it on its own"). It is documented as an owner act run once the release tag exists. The baseline is committed (not `git show`n at CI time) "because a Bazel sandbox has no git".

### 5. Measured: replay of ocx v0.6.8 baseline to current goldens

Method: a scratch crate (`/tmp/.../replay`) depending on `ocx_sdkgen` by path, calling `compat::diff(baseline/<doc>.json, tests/golden/<doc>.json, kind)` on 2026-12-11 against `baseline/RELEASE = v0.6.8` and HEAD of ocx (last contract commit `9a0e945dc`, 2026-12-10). No repo file was modified.

| Document | Findings | By code | Keywords read |
|---|---|---|---|
| reports | 25 | D01 21, B05 3, B02 1 | 10,514 |
| errors | 25 | D01 25 | 3,588 |
| cli | 12 | G10 7, G02 1, G04 1, G09 1, G13 1, G14 1 | 24,904 |
| total | 62 | doc 46, break 16 | |

`ledger.toml` has 78 `[[break]]` tables: 46 `doc` + 16 `semantic` + 16 coded breaks (G10 7, B05 3, B02 1, G02 1, G04 1, G09 1, G13 1, G14 1). So 62 coded findings plus 16 `semantic` entries equals 78: the `semantic` entries are meaning changes the differ cannot see, acknowledged by a human, and are exactly the "known-misses" bucket made explicit (20% of entries). (The ledger's header comment contains an example line `rule = "B02"`; `grep -c '^\[\['` counts 78 tables, `grep -o 'rule = "B02"'` returns 2 only because of that comment.)

External differ on the same change: getsentry `json-schema-diff` 0.1.8 per report root (root wrapper stripped, `$ref` to the root def, `$defs` kept), 2026-12-11:

| Real change (ocx classification) | ocx differ | getsentry 0.1.8 |
|---|---|---|
| `config_path` removed from `PolicyReport` (B02, ShellStateReport and VerboseShellState) | B02, break | `PropertyRemove ... "removed":"config_path"`, `is_breaking: false` (MISSED for output) |
| 3 enum/union-variant removals (`ProfileOutcomeKind`, `SelfSetupStatus`, `Reason`; B05) | B05 x3, break | no finding (MISSED; the arms are `oneOf` of `const`, which the tool does not diff) |
| 21 reworded descriptions (D01) | D01 x21, routed to `doc` | not reported (descriptions ignored: correct for a breaking differ, but then the contract rewording class has no detector) |
| ~39 optional properties added to output reports | none (additive) | 39 x `PropertyAdd`, `is_breaking: true` (false positives because the old schema allowed additional properties) |
| `schema_version` const 1 to 2 (3 roots) | skipped by design (version step owns it) | `ConstRemove` not breaking, `ConstAdd` breaking |
| property made required in `SbomListingReport` items | additive for output, no finding | `RequiredAdd` breaking (false positive for output) |
| `Dependencies` root (recursive) | analysed | stack overflow, abort |

Conclusion measured: against the true set of 4 output breaks, the input-direction differ caught 0 and produced about 44 false positives; the direction-aware differ caught 4 of 4 and produced 0. The same external tool would be the right direction for ocx's INPUT documents (config, project, patch, metadata schemas in `tests/golden/`), which the ocx gate does not diff at all.

CLI side: ocx's 12 `G*` findings carry 7 `G10` entries whose ledger reasons downgrade them ("no existing invocation is affected"); 6 of 7 are false alarms in the semver sense, and the ARGS-EVO table says to keep it that way ("differ flags first, a human downgrades with a reason").

### 6. Measured: would grim and ocx-mirror schema changes of the last 3 months have been caught

Window 2026-09-11 to 2026-12-11.

**grim** (`/home/mherwig/dev/grimoire-rs/grimoire`): there is no baseline directory, no differ and no surface snapshot of the CLI; schemas are generated (`taskfile.yml` includes `schema: ./taskfiles/schema.taskfile.yml`, output `docs/public/schemas/*.schema.json`, "NOT committed") and four are committed as test goldens under `src/command/testdata/{hook,mod,settings}.schema.json` and `src/lock/testdata/lock.schema.json`. 21 commits touched them. A key-level classifier run over every parent-to-commit pair (script in the scratchpad, pointer-level, no `$ref` resolution) found:

| File | Commits | Classified changes |
|---|---|---|
| `hook.schema.json` | 9 | 1 property added; 7 description-only; 1 new file |
| `mod.schema.json` | 2 | 0; 1 new file |
| `settings.schema.json` | 4 | 6 enum values added, 2 properties added, 1 type changed (`/properties/kiro/properties/chat.showThinking`: `boolean` to `anyOf[boolean, enum]`, an input widening) |
| `lock.schema.json` | 6 | 6 properties added, 3 `ArtifactKind` `oneOf` arms added |

Zero breaking changes under direction-aware rules for the inputs (hook, mod, settings), but one `ArtifactKind` arm addition in the lock file, a document grim writes and an OLDER grim reads: that is a forward-compat question only a reader-tolerance rule decides (JDOC-EVO reader strictness). What caught anything: nothing. These tests are snapshot-accept tests: the golden is regenerated and the diff reviewed in the PR; no change was classified, no ledger entry required. Measured consequence: 0 of 0 breaking changes were missed in this window only because there were none to miss; there is no evidence the gate would have fired on one, and a `type`-keyword naive walker would have raised a false breaking on `633b47a5`. The CLI surface also has no dump: `grim consent` replacing `grim hook allow` (0.16.0 to 0.17.1-dev, per `clijson-audit/grim-argument-surface.md`) is G01-equivalent and breaking, with nothing to diff it.

**ocx-mirror** (`/home/mherwig/dev/ocx-sh/ocx-mirror`): `MirrorSpec` derives `schemars::JsonSchema` under feature `jsonschema` (`crates/ocx_mirror_spec/Cargo.toml` line 16) and is emitted by `ocx-mirror schema dist|plan`; no schema file is committed (only two lint fixtures match `schema`). Commits `fa602b11` (2026-12-04, `feat!: build packages from source`) adds `BuildConfig`, `CargoConfig` (`deny_unknown_fields`), and requirements such as "platforms: required for source.type 'cargo'"; `4e755c05` (2026-12-02, `feat!: mirrored packages carry an SBOM attestation`) adds `sbom_config` and registry sync. Both are marked breaking by the author, neither has a differ, and the second class of change in `fa602b11` (cross-field validation errors, `errors.push("platforms: required with a build ...")`) is not expressible in the generated schema at all, so a schema differ would be blind to it even with a baseline. Result: 0 of 2 breaking-marked schema-shaped changes catchable today.

### 7. Baseline choice

Decision: the baseline is the LAST RELEASE (tag), committed, and rotated by script. Reasons, each measured or sourced:

- ocx: `baseline/RELEASE` = `v0.6.8`; the golden has moved 152 commits since (ARGS-EVO section 5). With a main baseline the 62 findings would exist for exactly one PR and then vanish, so no release note could be assembled from them. With a release baseline the ledger is the release's breaking-change list.
- cargo-semver-checks defaults to the previous crates.io version; `cargo public-api diff latest` the same ([cargo-semver-checks](https://raw.githubusercontent.com/obi1kenobi/cargo-semver-checks/main/README.md), [cargo-public-api](https://raw.githubusercontent.com/cargo-public-api/cargo-public-api/main/README.md)). buf's README example uses `.git#branch=main`; that suits protos that deploy continuously, not a tool with versioned releases (buf also accepts other refs; the README shows only the branch form).
- Non-transitive by default: compare to the single last release (Confluent BACKWARD-style). A tool whose users skip releases adds `*_TRANSITIVE`, which for a committed baseline means keeping the last N release baselines; no fleet tool needs it yet (grim and ocx publish one baseline).
- Commit the baseline, do not `git show` a tag in CI: the ocx reason is a sandbox with no git; a second reason is shallow clones (the clean-clone CI memory note in this catalog).
- Pre-release windows: until the first tag exists there is no baseline, and the gate must say so ("no baseline: all additions") rather than pass quietly. ocx's gate treats a baseline lacking `vendor-manifest.json` as all additions starting at version 1.
- Rotation is its own commit (`chore(contract): rotate the baseline to vX.Y.Z`), after the tag, with the ledger emptied in the same commit. A lint reds "rotation pending" once a tag newer than `RELEASE` exists.

### 8. Acknowledgement ledger

Format (ocx `ledger.toml`, quoted rules): one `[[break]]` per acknowledged finding with `document`, `subjects` (every root or command the pointer reaches), `rule` (a differ code, `doc`, or `semantic`), `pointer` (into the baseline for removal/change, into current for addition), `reason`. A listed subject must carry baseline version + 1; an entry matching no finding is stale and reds, except `semantic`. A `doc` entry bumps nothing. Env variables have no version, so a change of meaning is recorded in the dump fields and the `!` commit subject, with only G13/G14 acknowledged by a wildcard (`subjects = ["*"]`, `pointer = "/env/<index>"`).

Decision for adopters: copy the format verbatim, keep the same four fields, and add two lint rules the ocx file already enforces by test: unknown keys are refused (`the_ledger_parses_and_refuses_a_misspelt_key`), and `reason` is non-empty.

CORRECT:

```toml
[[break]]
document = "cli"
subjects = ["package push"]
rule = "G04"
pointer = "/commands/12/args/3"
reason = "the package positional is required now that the hidden --package flag is removed"
```

INCORRECT (stale/lazy): a blanket `rule = "G10"` with `reason = "ok"`, or an entry written before the break exists. The first hides which invocation is safe; the second reds as stale.

Why a ledger and not `oasdiff --err-ignore` style suppression files: the ledger entry doubles as the changelog source and carries a version obligation. Rule of thumb from the measurement: 59% of entries are `doc` and 20% `semantic`; a ledger that cannot express those two classes becomes either noise or a lie.

### 9. Witness replay

cargo-semver-checks' plan is to let the compiler be the arbiter via generated witness programs ([project goal](https://goals.rust-lang.org/2026/cargo-semver-checks.html)). The analogue for a CLI and its JSON documents is two replay corpora, each decided by the tool under test and not by the differ's model:

1. **Document witnesses** (output side). ocx's `crates/ocx_schema/contract/conformance/` holds 36 cases: 25 `captured_*` directories (a real `instance.json` emitted by a release binary, for example `captured_about` with `"version": "0.6.4"`, plus `expect.json` `{root, exit_code, decode, outcome, unknown}`), 9 `synthetic_*`, and `spawn`. A language-neutral conformance test decodes every instance with the CURRENT generated SDK and compares to `expect.json`. A captured instance recorded at release N that no longer validates at N+1 is a witness of breakage regardless of what the differ said; that closes B-class misses (a property typed one way in the schema and emitted another).
2. **Invocation witnesses** (input side). Record argv lines from real use (README snippets, CI scripts, shell history of the fleet, docs code fences, agent transcripts) in a file, one per line with the expected exit class (`parses`, `usage-error`). Replay against the current binary in a parse-only mode: clap `Command::try_get_matches_from(argv)` in a test, argparse `parse_args` with `exit_on_error=False` (Python 3.9+), cobra `cmd.SetArgs(...); cmd.ParseFlags`; for an opaque binary use the real binary with `--help` appended to the final subcommand, which exits 0 and never executes (state the assumption: the tool treats `--help` as terminal after parsing, which clap, argparse and cobra do). A line that parsed at the baseline release and now fails with a usage exit code is a break the surface differ missed: the usual cause is a changed default, `require_equals`, positional arity or a conflict group.

Measured cost: ocx's conformance corpus is 36 directories of a few hundred bytes to kilobytes each; the compat gate test file ran in 0.88 s. Neither replay executes side effects.

Capture rule: witnesses are RECORDED at release time (rotation commit), never edited afterwards; the rotation script copies new captured outputs next to the new baseline.

### 10. Known-misses statements

Each differ ships a `KNOWN-MISSES` text printed with every red and checked into the repo next to the baseline. Statements derived from the measurements and sources:

Surface differ (dump-based):

- Behaviour changes at an unchanged spelling, type and default (ARGS-EVO row 29, 39, 48): not visible. Mitigation: the `!` commit subject plus a `semantic` ledger entry.
- Help text sentences that carry a rule (default, range, unit): D01 detects the change, not whether it states a contract (rows 44, 45).
- Defaults not present in the dump; `requires` and `conflicts` edges decided only by a human (G10: 6 of 7 ledger entries were downgraded).
- Env var meaning at an unchanged spelling: ocx's differ checks only G13 and G14, not `accepts_reference`, `secret`, `propagation`, `summary` or an added choice (recorded gap, ADR revisit triggers).
- TTY-conditional behaviour, pager, colour defaults (row 46) and precedence of flag/env/config (row 48).
- Dynamic subcommands (plugins `ocx-<name>`, external subcommands) and shell completion output.
- A help-walk dump cannot see aliases of hidden args, value types, defaults in some tools, requires/conflicts, or exit codes; it decides only rows 1, 4, 7, 9, 10, 12 (partly), 16, 18, 21, 22, 33 and detects 44 (ARGS-EVO section 7).

Schema differ:

- Keywords outside the allowlist: reported as `U01` (never skipped).
- Cross-field and procedural validation (ocx-mirror `errors.push(...)` rules, `deny_unknown_fields` interplay, uniqueness across objects) is not in the schema.
- Semantic meaning change of a field at an unchanged type (unit, enum value reuse, timestamp zone) is invisible; needs `semantic`.
- Format assertions (`format`) may be annotation-only in validators; changing one is flagged `B06` but its runtime effect depends on the validator.
- `unevaluatedProperties` and composition (`allOf` merging) are modelled only to the extent of the allowlist; oasdiff documents the same limitation for `unevaluatedProperties: false` ([BREAKING-CHANGES.md](https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/BREAKING-CHANGES.md)).
- The input-document direction is not diffed by the ocx gate (config, project, patch and metadata goldens have no baseline).
- Statement of `schema_version`: the differ skips the version property and `$id` by design; the version step checks them.

External tools (getsentry 0.1.8): "best-effort", draft-07, many features ignored ([repo](https://github.com/getsentry/json-schema-diff)); measured misses above (enum-as-`oneOf const` removal, recursion stack overflow).

### 11. The smallest portable checker set

Six scripts, one baseline directory, one ledger file. All deterministic; none needs network.

| # | Checker | Probe | Input | Output |
|---|---|---|---|---|
| 1 | `surface-dump` | binary `--help` walk (or tool-native dump: clap tree dump as ocx `cli.json`; `swift-argument-parser --experimental-dump-help` emits `ToolInfoV0`, whose hidden-command visibility was added only after PR 669 per [Swift forums / PR search](https://github.com/apple/swift-argument-parser/pull/669); cobra `GenYaml`; argparse `parser._actions` walk) | the binary | `surface.json` (command path, aliases, hidden, args with long/short/aliases/required/default/value type/choices/arity/position/global/requires/conflicts, env registry, exit-code registry, output modes) |
| 2 | `surface-diff` | structural diff of two `surface.json` | baseline + current | findings `(code, pointer, subjects)` |
| 3 | `schema-lint` | static schema checks (naming, `additionalProperties` set, required list, enum casing); owned by the JSON-SPEC lint dives | schemas | lint findings |
| 4 | `schema-diff` | direction-aware diff of two schemas, `U01` for unknown keywords | baseline + current | findings, same shape |
| 5 | `gate` | joins findings with `ledger.toml`, version bumps, stale entries | findings + ledger | exit 0 or red with the finding and the edit that clears it (ocx test `a_red_names_the_finding_and_the_edit_that_clears_it`) |
| 6 | `witness-replay` | captured-document validation plus recorded-argv parse replay | witness corpora | pass/fail per witness |

Plus a `rotate` script and a "rotation pending" lint (section 4). Everything is a Python or shell script reading JSON, runnable in a clean clone; ocx's implementation is Rust and is the reference, not a dependency.

## Normative guidance candidates

Surface-diff rule IDs. Each ID is a closed finding code. Severity ERR gates unless acknowledged; WARN gates and requires a ledger reason; INFO is printed only in the changelog view. Direction is always "invocation by an existing caller". Codes `G*` reuse ocx's IDs so fleet reports align.

1. **Diff the surface dump, not the source, against the last release.** Rule: CI runs `surface-diff baseline/surface.json current/surface.json` where the baseline is the surface dump of the last release tag. Rationale: main-vs-main hides the break. Verify: `baseline/RELEASE` exists and names a `vX.Y.Z` tag that is an ancestor of HEAD. CHECK CLASS: deterministic (schema diff on dumps): run `git merge-base --is-ancestor "$(cat baseline/RELEASE)" HEAD` and `git cat-file -e "$(cat baseline/RELEASE)^{tag}"`; red otherwise; red when a newer `v*` tag exists than `RELEASE` ("rotation pending").

2. **Surface codes SD-G01..SD-G15 (ERR), mirroring ocx G01-G15.** Rule: emit exactly these codes: G01 command removed or hidden without deprecation; G02 long flag removed or renamed outside a window; G03 short letter removed or reassigned; G04 required argument added or argument became required; G05 choice removed; G06 value type changed (narrowed or incompatible); G07 positional order, narrowed arity, or `--`/trailing semantics changed; G08 flag no longer global; G09 default changed; G10 requires/conflicts added or group made required (WARN: differ flags, human downgrades); G11 `require_equals` on or `allow_hyphen_values` off; G12 output mode removed or changed; G13 env var removed or renamed outside a window; G14 env value type narrowed, choice removed, invalid values now refused; G15 stdin-secret changed. Rationale: closed vocabulary decided by ARGS-EVO; ocx runs it with 73 corpus cases. Verify: every code has a mutation corpus case (base, current, expect) and a test that reds on an unexercised code. CHECK CLASS: deterministic (surface diff). Algorithm: index `commands` by path and `args` by `(path, long)`; for each key in base, compare to current by field; emit one code per changed field class; additions emit nothing (INFO).

3. **Direction for the surface is fixed: removal, narrowing and requiring are ERR; addition and widening are INFO.** Rule: an additive change (new command, new optional flag, new short, widened type, added choice on an INPUT flag, new env var, new exit code for a new condition) produces no ERR. A choice added to an enum the tool also EMITS is WARN (ARGS-EVO row 23). Rationale: ARGS-EVO table rows 4, 10, 13, 15, 18, 22, 33. Verify: corpus contains `non_break` cases for each addition. CHECK CLASS: deterministic (surface diff); the emitted-enum WARN needs the dump field `emits_enum: true`, else judgment.

4. **Aliases are compared, hidden is a flag, alias removal is G01/G02.** Rule: dump aliases and `hidden` for commands and args; a removed alias is ERR; a visible-to-hidden flip without a recorded deprecation is G01/G02; renamed-with-alias-kept is INFO. Rationale: clap `Arg::alias` is hidden and silently removable; AWS v2 removed hidden aliases. Verify: dump schema requires `aliases` and `hidden`. CHECK CLASS: deterministic (surface diff on dump fields).

5. **Separate exit-code registry diff: R01 removed or renumbered (ERR), R02 category changed (ERR), R03 slug removed or its code changed (ERR), new code refining a catch-all is WARN.** Rationale: scripts `case` on exit codes. Verify: dump carries the registry; corpus case per code. CHECK CLASS: deterministic (registry diff): key by name, compare number and category.

6. **Help-text change is D01: detected, routed to a `doc` ledger entry, never a bump.** Rule: any change to a description string emits D01; a `doc` entry acknowledges it; `semantic` acknowledges a meaning change and bumps. Rationale: 46 of 78 ocx entries; making it free-form hides contract rewording, making it a bump taxes every typo. Verify: the ledger contains an entry per D01 finding; no `doc` entry bumps a version. CHECK CLASS: deterministic to detect (string compare in dumps); judgment to choose `doc` vs `semantic`: reviewer asks "does a caller reading the old sentence now do something different?"

7. **A surface dump from a bare `--help` walk may decide only the rows it can see; the tool states which.** Rule: if the dump lacks `default`, `value_type`, `requires`, `conflicts`, `global`, or the exit registry, the corresponding codes are listed as "not decidable" in the output, not silently absent. Verify: the diff output prints a `not-decidable: [...]` line derived from missing dump fields. CHECK CLASS: deterministic (dump schema check): required field names enumerated, missing ones printed.

Schema-diff rule IDs (output documents):

8. **Output-document codes B01-B08, ERR.** Rule: B01 root removed; B02 property removed; B03 required became optional; B04 type or resolved target changed (including array items and map values); B05 enum value or union variant removed; B06 pattern/format/minimum/maximum/maxLength/uniqueItems/propertyNames changed; B07 opaque leaf became structured or the reverse; B08 enum entry name changed (renames generated SDK variants). Rationale: measured 4 of 4 real output breaks found, getsentry found 0. Verify: corpus case per code; gate test asserts exact triples. CHECK CLASS: deterministic (schema diff). Algorithm: resolve `$ref` to a canonical node, attribute findings to every reaching root, walk keywords in the allowlist, emit per node; a keyword outside the allowlist emits U01.

9. **Output-document additions are INFO unless the enum is closed.** Rule: new property, new optional field, new root: no finding; a new enum value on an output enum is INFO if the schema marks the enum open (`x-extensible-enum` or a documented `x-` flag or an `anyOf` with a free-string arm), else WARN requiring a ledger line. Rationale: AIP-180; oasdiff `x-extensible-enum`; ocx U01 for enum outside an unknown arm. Verify: corpus has `enum_outside_an_unknown_arm_is_unmodelled`-style case. CHECK CLASS: deterministic (schema diff + schema lint that every output enum is classified open or closed).

10. **Input-document codes IN-01..IN-07 (new, the ocx gap).** Rule: for documents the tool READS: IN-01 required property added or optional became required (ERR); IN-02 property removed while the reader is `deny_unknown_fields` (ERR; INFO otherwise); IN-03 type narrowed or changed incompatibly (ERR); IN-04 enum value removed (ERR); IN-05 constraint tightened (ERR); IN-06 default changed (ERR); IN-07 optional property added where the reader is `deny_unknown_fields` and the baseline reader is an old release (WARN: forward compat). Widenings are INFO. Rationale: the direction table in section 2; getsentry 0.1.8's validator direction implements IN-01/IN-03/IN-05 (measured) and is a usable engine for the subset it supports. Verify: input documents (config, manifest, spec) have a committed baseline and a corpus. CHECK CLASS: deterministic (schema diff with `direction=input`): algorithm: decide `accepts(old) subset-of accepts(new)` per node using the type/enum/const/pattern lattice; any narrowing is IN-03..IN-05; unknown keyword is U01.

11. **Mark each document's direction in the repo, not in the differ.** Rule: a manifest `contract.toml` lists each schema with `direction = "output" | "input" | "both"`; `both` (lockfile, state file) applies both rule sets. Rationale: the same edit flips severity (section 2); a differ that guesses direction is wrong half the time. Verify: every schema file is in the manifest. CHECK CLASS: deterministic (grep): `find . -name '*.schema.json'` minus manifest entries must be empty.

12. **Never skip an unmodelled keyword: U01 is a finding.** Rule: the differ keeps an allowlist; a keyword outside it in either document is ERR until acknowledged; the test counts keywords read against a raw key walk. Rationale: ocx `U01` and `the differ read every keyword` test: "did not look" is distinguishable from "nothing changed". Verify: `keywords_read == raw_keys(base) + raw_keys(current)` in a unit test. CHECK CLASS: deterministic (schema diff self-test).

13. **Description and `$id`/`schema_version` are handled out of band.** Rule: `description`/`title` changes emit D01; `$id` and the version property are skipped by the differ and checked by the version step: a break requires the affected roots' version = baseline + 1, a bump without a break is red. Verify: `a_bump_without_an_entry_is_a_version_violation`-style case. CHECK CLASS: deterministic (gate).

Ledger, baseline, rotation:

14. **The ledger file has four required fields and refuses unknown keys.** Rule: each `[[break]]` has `document`, `subjects`, `rule` (code, `doc`, `semantic`), `pointer`, `reason`; `subjects` lists every root or command the pointer reaches; stale entries red, except `semantic`. Rationale: ocx ledger; a stale entry means the break was reverted or the code changed. Verify: parse with a strict TOML schema; run the gate against HEAD. CHECK CLASS: deterministic (static parse + gate): algorithm: findings F, entries E; for each f in F find e in E with equal `(document, rule, pointer)` and `subjects(f)` subset-of `subjects(e)`; unmatched f is Unacknowledged; unmatched non-semantic e is Stale.

15. **A break bumps the version of each subject it reaches by exactly one; the ledger entry is what authorises the bump.** Verify: for each subject in an entry, `current.version == baseline.version + 1`; for subjects in no entry, equal. CHECK CLASS: deterministic (gate: JSON pointer reads of the version const).

16. **Rotate with a script that refuses on a bad tag and empties the ledger.** Rule: `rotate TAG=vX.Y.Z` verifies the tag format, existence, ancestry of HEAD, and the presence of each golden at the tag; copies goldens and writes `RELEASE`; keeps the ledger header and drops every `[[break]]`; prints the dedicated-commit instruction. Verify: run it in a scratch worktree against a fixture tag; assert the three refusals. CHECK CLASS: deterministic (script test).

17. **Baseline is committed and carries its provenance.** Rule: `baseline/RELEASE` (one line tag) beside the dumps; no CI step shells out to `git show <tag>:...` for the gate. Rationale: sandboxes without git, shallow clones. Verify: `test -s baseline/RELEASE`; gate runs with `.git` removed. CHECK CLASS: deterministic (probe: run gate in a tempdir copy without `.git`).

18. **No baseline means "all additions", stated.** Rule: while `baseline/` is absent the gate prints `no baseline: all additions` and a repo lint decides whether that is legitimate (no release tag exists yet) or red. Verify: ocx `test_contract_baseline.py` analogue. CHECK CLASS: deterministic (git tag listing): `git tag -l 'v*'` empty means legitimate.

Witness replay:

19. **Keep captured document witnesses and validate them against the CURRENT schema every run.** Rule: at each release, capture one real `--format json` output per report root into `conformance/captured_<name>/instance.json` with an `expect.json`; CI validates each instance against the current schema and decodes it with the current SDK or reader. Rationale: catches schema-vs-emitter drift the differ cannot model. Verify: every report root listed in the schema has at least one captured instance (ocx: 25 captured for 56 roots, so coverage is a measured gap). CHECK CLASS: deterministic (JSON sample validation): for each instance run a JSON Schema validator on the root def; compare outcome to `expect.json`.

20. **Replay recorded invocations through the current parser in parse-only mode.** Rule: a file `witness/invocations.txt` (one argv per line, source recorded) is parsed by the current binary without executing; a line valid at the baseline that now fails is red. Verify: the corpus includes every code fence in README and docs that starts with the tool name. CHECK CLASS: deterministic (binary probe): algorithm: for each line, run `tool <argv...>` with a no-op wrapper (`try_get_matches_from` in a test) or append `--help`; expect exit 0 or the line's recorded class; collect failures.

21. **Seed witnesses from docs and CI, not from imagination.** Rule: extract invocations by grep of fenced blocks (`^\s*\$?\s*<tool> `) in docs, scripts and workflow files. Rationale: these are the invocations real callers copied. Verify: `grep -rhE '^\s*(\$ )?ocx ' docs/ | sort -u` minus the corpus is empty. CHECK CLASS: deterministic (grep).

Known-misses and tier:

22. **Every differ prints its known-misses list on red and ships it as a file.** Rule: `KNOWN-MISSES.md` beside the baseline, listing the section 10 classes; the gate output links it. Verify: file exists and is non-empty; the red message contains its path. CHECK CLASS: deterministic (grep).

23. **Experimental surface is exempt only if the dump says so.** Rule: a command, flag or schema property carries `stability: experimental` in the dump; the differ downgrades ERR to INFO for those nodes only. Rationale: ARGS-EVO row 50; grim documents "Unstable: may change in any minor". Verify: every experimental node has the field; the stability doc names the same nodes. CHECK CLASS: deterministic (dump field check) plus judgment to confirm the doc matches (question: does the stability page list this node?).

24. **Use an external schema differ only for an input subset it supports, and record the version.** Rule: if getsentry `json-schema-diff` (0.1.8) is used, pin the version, run on draft-07 subsets without recursion, treat `is_breaking` as input-direction only, and add a corpus case per rule; do not use it for output documents. Verify: pinned `cargo install json-schema-diff --version 0.1.8 --features build-binary`; a corpus case demonstrates an output addition flagged and ignored. CHECK CLASS: judgment (question: is this document read or emitted, and does it recurse?) with a deterministic guard: crash or stack overflow reds, never passes.

25. **Needs-review findings need a one-line reason, never silence.** Rule: G10, `emits_enum` additions, `hidden` flips, new refining exit codes: gate reds until a ledger line with a non-empty reason exists. Verify: ledger parser enforces `len(reason) >= 1` and the gate. CHECK CLASS: deterministic (gate).

## AI-agent angle

What an LLM gets wrong DESIGNING the interface:

- Renames a flag or field for consistency and treats it as cosmetic. Mechanical check: `surface-diff` G02 or schema B02 plus B01-style add; the ledger demands a reason and a bump.
- Adds a new REQUIRED property or required positional "because the tool needs it" without noticing existing files and scripts fail. Check: IN-01 and G04.
- Adds an enum value to an emitted enum and says "additive". Check: WARN on emitted-enum additions; the schema lint requires each output enum to be marked open or closed.
- Regenerates the golden and baseline together to make the gate green (accepts its own break). Check: the baseline directory must not be modified in a feature PR: `git diff --name-only origin/main...HEAD -- baseline/` must be empty unless the commit subject is `chore(contract): rotate`.
- Removes a `doc` ledger entry or writes `reason = "update"`. Check: strict parse; stale entries red.
- Writes help text sentences that carry rules and then rewords them freely. Check: D01 fires on every change; reviewer decides `doc` vs `semantic`.
- Treats a generated schema that is not committed as covered. Check: manifest lint (candidate 11): every schema file is listed with a direction and a baseline path.
- Chooses an external differ by name and trusts `is_breaking`. Check: candidate 24: corpus case for an output addition, run in CI.

What an LLM gets wrong CALLING it:

- Copies an invocation from another tool's docs or from its training data (a flag removed in a later release). Check: invocation witness replay in parse-only mode against the installed binary (candidate 20); the installed binary can lag the docs (grim 0.16.0 rejects `grim consent allow`).
- Reads docs for a newer version than the installed one. Check: compare `tool --version` against `baseline/RELEASE`; the surface dump at the installed version is the authority.
- Parses `--format json` output with a fixed enum list and fails on a new value. Check: schema lint requires an open-enum mark; consumers get `x-extensible-enum`-style guidance.
- Reads a stale baseline or golden file as the current contract. Check: the differ compares against the pinned `RELEASE` and prints it in every report.

## Contested / evolving

- **Baseline: release vs main.** buf's README shows `branch=main`; cargo-semver-checks and cargo-public-api default to the last published version. Releases-with-tags favour release baselines; continuously deployed APIs favour main. Trend as of 2026-12: tools with semver releases converge on last-release. Depends on: whether consumers install pinned versions (use release) or follow a deployment (use main).
- **Is `description` contract?** ocx says yes (D01, 46 doc entries); most differs ignore it. Cost is 59% of ledger lines; ocx keeps it. Trend: unresolved; the `doc` class is the compromise.
- **Differ design: validator-direction vs set-difference vs direction-aware.** getsentry and Atlassian are validator/set based; oasdiff is direction-aware by construction. The JSON Schema organisation's GSoC 2026 compatibility checker (issue 984, closed 2026-09-10) planned 20+ rules mapped from buf and Confluent in the C++ `sourcemeta/jsonschema` CLI; as of the README read on 2026-12-11 no compatibility command is listed. Re-check before citing it as shipped.
- **Witness programs.** cargo-semver-checks has 245 lints and is building witness-program infrastructure for type changes (2026 goal); until it lands, type changes of fields and parameters are a documented false-negative class. Moving direction: toward compiler-arbitrated checks.
- **Rustdoc JSON instability.** cargo-public-api needs a matching nightly (nightly-2025-11-22 or later for the current release); a snapshot test is pinned to a toolchain, which is a maintenance cost for a library but not for a CLI contract dump.
- **Surface dumps are tool-native or experimental.** swift-argument-parser's `--experimental-dump-help` (ToolInfoV0, PR 817 proposes `--help-dump-tool-info-v1`) shows the dump format itself still moves. For clap there is no standard dump; ocx wrote its own. Trend: each ecosystem converges slowly on a JSON dump; adopters should own the dump schema and version it.
- **Request-side enum additions in oasdiff `x-extensible-enum`**: undocumented; treat as ordinary.
- **Confluent coverage**: I read characters 0-100000 of 174020; modes and JSON caveats are quoted from that portion.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://buf.build/docs/breaking/rules/ | buf breaking rule categories FILE, PACKAGE, WIRE_JSON, WIRE | current 2026-12 | Defines the consumer-population categories and the generated-code vs wire split. PRIMARY |
| https://raw.githubusercontent.com/bufbuild/buf/main/README.md | buf README, `--against` forms | current | Baseline syntax (`.git#branch=main`, directory, tarball, image). PRIMARY |
| https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/BREAKING-CHANGES.md | oasdiff breaking-change levels and flags | current | ERR/WARN/INFO, `--fail-on`, ignore files, known limitations. PRIMARY |
| https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/CHECKS.md | oasdiff check anatomy: effect, direction, guards | current | The direction x effect model used for the schema-diff table. PRIMARY |
| https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/EXTENSIBLE-ENUM.md | `x-extensible-enum` semantics in oasdiff | current | Open-enum addition handling and its undocumented request case. PRIMARY |
| https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html | Schema Registry compatibility modes, JSON Schema policies | current (read to char 100000 of 174020) | Modes, upgrade order, open vs closed content model. PRIMARY |
| https://google.aip.dev/180 | AIP-180 backwards compatibility | current | Normative breaking-change list including default serialization. PRIMARY |
| https://raw.githubusercontent.com/obi1kenobi/cargo-semver-checks/main/README.md | cargo-semver-checks README | current | Baseline flags, documented false negatives, stance on false positives. PRIMARY |
| https://goals.rust-lang.org/2026/cargo-semver-checks.html | Rust project goal 2026 for cargo-semver-checks | 2026 | 245 lints, witness programs, the two error classes. PRIMARY |
| https://raw.githubusercontent.com/cargo-public-api/cargo-public-api/main/README.md | cargo-public-api README | current (nightly-2025-11-22+) | Snapshot test recipe, `diff latest`, `diff ref1..ref2`. PRIMARY |
| https://github.com/getsentry/json-schema-diff | getsentry JSON Schema differ (Rust) | crate 0.1.8 | Evaluated and measured: validator direction, draft-07, best-effort. PRIMARY |
| https://github.com/json-schema-org/community/issues/984 | JSON Schema org GSoC 2026 compatibility-checker proposal | closed 2026-09-10 | States no official tool exists and names the two existing ones. PRIMARY |
| https://github.com/sourcemeta/jsonschema | sourcemeta JSON Schema CLI | 2026-12 README | Checked: no compatibility command listed. |
| https://www.npmjs.com/package/json-schema-diff | Atlassian `json-schema-diff` (npm 1.0.0, modified 2025-11-21 via `npm view`) | 2025 | Measured to fail on circular `$ref` (56/56 roots). |
| https://pypi.org/project/jsonschema-diff/ | PyPI `jsonschema-diff` 0.1.11 | 2026 | Text-diff renderer, `--exit-code`; no breaking classification (read from `--help`). |
| https://github.com/apple/swift-argument-parser/pull/669 | swift-argument-parser PR: hidden visibility in dump-help | 2024-2025 | Evidence that tool-native help dumps lag (hidden command state added late). |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_sdkgen/tests/compat_gate.rs and `src/compat.rs`, `tests/compat_corpus/`, `crates/ocx_schema/contract/{ledger.toml,baseline/,conformance/}`, `taskfiles/contract.taskfile.yml` | ocx compat gate, ledger, baseline, rotate task (read and run 2026-12-11) | v0.7 line, baseline v0.6.8 | MEASURED: 29 tests pass, 62 findings, 78 ledger entries, 73 corpus cases. |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/cliarg-surface-evolution/breaking-change-policy-and-stability-tiers.md and jsonspec-versioning-and-evolution/version-marker-and-bump-policy.md | ARGS-EVO and JDOC-EVO inputs | 2026-12-11 | The 50-row classification and the JSON bump table this dive implements. |
| /home/mherwig/dev/grimoire-rs/grimoire (git log and `src/*/testdata/*.schema.json`), /home/mherwig/dev/ocx-sh/ocx-mirror (git log, `crates/ocx_mirror_spec`) | grim and ocx-mirror schema histories | 2026-09-11 to 2026-12-11 | MEASURED: 21 grim schema commits classified, 2 ocx-mirror `feat!` commits with no baseline. |
