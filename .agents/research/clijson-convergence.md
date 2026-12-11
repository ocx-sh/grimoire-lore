---
title: "clijson convergence verdict after held-out round 2"
model: claude-opus-5-5
date: 2026-12-11
inputs:
  - clijson-conflicts.md (Held-out verdicts, Convergence)
  - clijson-heldout/cli-arguments-2.md (CLI-2)
  - clijson-heldout/json-documents-2.md (DOC-2)
  - clijson-heldout/json-schemas-2.md (SCH-2)
---

# clijson convergence verdict after held-out round 2

## Verdict

**Not converged, but converging.** The stop condition in clijson-conflicts.md requires a round with no new failure class, no new MUST rule, and no MUST false positive that G1 or an existing exception clause leaves uncovered. Round 2 fails all three, each by a small margin.

| Round | Reported classes | Accepted new classes | Reported MUST candidates | Accepted new MUST rules | MUST rows that needed a new exception clause |
|---|---|---|---|---|---|
| 1 (git, gh, jq, npm, pip, cargo, docker; 18 schemas) | 7 + 7 + 6 | **4** (17 to 20) | not recorded | **4** (ARGS-VAL-33, ARGS-CMD-24, JDOC-NAME-31, JSCH-22) | not counted |
| 2 (11 fresh CLIs, 12 fresh emitter groups, 21 fresh schemas) | 2 + 2 + 1 | **1** (21) | 1 | **1** (ARGS-CMD-25) | **4** (JDOC-NAME-06, JDOC-NAME-22, JDOC-SHAPE-12, JSCH-08) |

Trend: new classes 4 to 1, new MUST rules 4 to 1. Four of the five reported classes were new instances of known mechanisms. The new MUST rules of round 1 held on fresh tools: ARGS-VAL-33 and ARGS-CMD-24 drew no false positive, and JSCH-22 passed 21 of 21 schemas. The class-20 mechanisms found 7 bad defaults and 4 unresolvable refs, and every one was already caught by JSCH-17 or JSCH-23.

## Failure classes

Final table by mechanism. Changes in round 2 are in bold.

| # | Class | Mechanism | Rules | Check |
|---|---|---|---|---|
| 1 | Cross-tool convention copy | The agent imports the last tool's spelling | NAME-01, 06, 16; SEAM-03, 21, 22; VOC-02, 03, 07, 16; VAL-17; SHAPE-25 | `surface_lint.py` P1 against `vocabulary.toml`; sample and schema case lint |
| 2 | Trusted framework default | clap exit 2, argparse abbreviation, serde `null`, `ensure_ascii=True`, commander excess arguments | VAL-01, 10; UX-CLI-11; SHAPE-06; NAME-20, 26; CMD-24 | static parse; `--self-test` fixtures |
| 3 | Shortest-code emission | Bare arrays, indent drift, ad hoc finding keys | SHAPE-01, 17, 23; GATE-23 | byte probe; `finding.schema.json` |
| 4 | Presence as meaning | Boolean omitted when false, null against absent, `""` sentinel | SHAPE-06, 09, 10; UX-AGENT-09(c) | sample lint; guarded-insert grep |
| 5 | Silent acceptance of invalid input | Env `banana`, unparsed filter, surplus operand, repeated scalar, **unknown selector member** | SEAM-05; JEVO-20; VAL-16, 19, 33; CMD-24 | binary probes with planted bad values; **P1 row 33 selector probe** |
| 6 | Greedy or ambiguous argv consumption | Optional value eats the operand, variadic flags, `--` taken as a value, a value eats a declared flag | VAL-10, 12, 21, 22, 23, 29 | P1 argv probes |
| 7 | Literal obedience to printed output | The agent runs a hint, an install line or a PATH external | UX-CLI-10; UX-AGENT-13; CMD-17, 23 | planted-binary and `PATH=.` probes |
| 8 | Second-run blindness | Hash order, filesystem walk, timestamps, absolute paths | SHAPE-18, 19, 20; DATA-DET-01 | three-run `cmp`; static parse |
| 9 | Silent evolution | Rename without a window, missed bump, undeclared dual emit | AEVO-01 to 06, 08, 09; JEVO-05, 06, 08, 16; GATE-12, 16 | baseline diff plus ledger |
| 10 | Reader strictness by reflex | `deny_unknown_fields` on output readers, a tolerant read of authored input | JEVO-14, 17, 20; JSCH-08 | static parse; `zz_future` fixtures |
| 11 | Mode confusion | Passthrough piped to `jq`, a stream with no end record, report-then-fail misread | SHAPE-04, 22, 29; CMD-14 | killed-stream probe; shape classifier |
| 12 | Layer and precedence confusion | Env `false` counted as present, a private layer order, wrong relative-path base | SEAM-08, 10, 17 | layer-subset matrix probe |
| 13 | Secret and byte leakage | Secrets in config dumps, hashing re-serialised bytes | SEAM-15, 26; UX-AGENT-14; SHAPE-35 | canary probe; digest round trip |
| 14 | Schema-as-contract drift | draft-07 copied, unversioned `$id`, `allOf` closure trap, **a keyword the declared dialect ignores (`$ref` siblings, stray `additionalItems`)** | JSCH-01 to 03, 06, 08 to 10, **12**, 18 | `schema_lint.py`; golden diff; **Ajv `strictSchema:'log'` lines** |
| 15 | A check that cannot fail | Validator exit 0 read as a verdict, did-not-run reported as pass | GATE-02, 07, 10 | `--self-test` with known-bad inputs |
| 16 | Numeric and temporal encoding | Above 2^53, NaN, unitless durations, offsets other than `Z`, **display strings for quantities (`"12.8MB"`, `"37 minutes ago"`)** | NAME-12, 15, **16**, 17, 20, 27 | token-level sample lint; **sample lint row 16** |
| 17 | Shape depends on data or flags | Root type or key set changes with the match count, a flag, **a page boundary, or a data key that collides with a fixed member** | SHAPE-01, 02; CMD-14; **NAME-09** | 0/1/N fixtures with **N past one page**; flag-on/flag-off diff; **map-member scan** |
| 18 | Value type or grammar instability | Booleans and counts as strings, one key with two types, packed composites | NAME-31, 32 | per-key type table (**camelCase-aware**); per-key pattern check |
| 19 | Operand grammar changed by position, flag **or content** | Interleaving rules differ per command; `-f` re-types operands; **one slot reads a name, a path or a glob by its text, and a missing path becomes an empty match** | VAL-34; CMD-14; **SHAPE-12** | order-swap probe; re-type probe; **missing-path probe** |
| 20 | Schema self-inconsistency | Default or const invalid against its node, vacuous root, unresolvable `$ref`, aliased enum members | JSCH-04, 17, 22, 23, 24 | annotation self-validation; three-instance vacuity probe; offline `$ref` resolution |
| 21 | **New: ambient stdin state selects the request** | **The same argv sends another HTTP method, searches another target or rejects its operands depending on whether stdin is a terminal, a pipe or `/dev/null`. An agent always gets the undocumented branch.** | **CMD-25 (new MUST)** | **P16 three-stdin probe; stdin terminal-test grep** |

## Decisions

CLI-2 is `clijson-heldout/cli-arguments-2.md`, DOC-2 is `json-documents-2.md`, SCH-2 is `json-schemas-2.md`.

| Item | Decision |
|---|---|
| CLI-2 NC8 stdin state selects verb or target | **New class 21.** No rule covers it: UX-CLI-01 is bare invocation only, and the language rules gate prompts on stdin, not request semantics. |
| CLI-2 MUST candidate ARGS-CMD-25 | **Accepted as MUST**, with the text rewritten. It passes all four selection tests. Agents copy `if not sys.stdin.isatty()`, P16 decides it, and it changes the dispatch code. Two carve-outs keep it from contradicting other rules: prompt gating (CLI-09, SW-CLI-31) and the documented no-operand filter. |
| CLI-2 NC9 one slot, several grammars | Instance of class 19, widened to "or content". The rule went into ARGS-CMD-14 (SHOULD) and the missing-path half into JDOC-SHAPE-12. No new ID. |
| CLI-2 rejected candidate: ruff `--add-noqa=false` | Agree. ARGS-VAL-11 gains a probe hint. |
| CLI-2 rejected candidate: mdl `--enable NOSUCH` | Instance of class 5. ARGS-VAL-33 now covers selectors of a known set. |
| CLI-2 other rejected candidates (9) | Agree with the reporter's owner rows. No edit. |
| CLI-2 FP1 ARGS-VAL-23 for `-e` pattern flags | ARGS-VAL-23 is SHOULD, not MUST, so the reporter misread the row. Exception clause added anyway: one literal-next-token flag per command, through an exemption row. |
| CLI-2 FP2 ARGS-VAL-12 for variadic file lists | Rejected as a false positive. The reason (thousands of files) is met by `--<noun>-from <PATH\|->`, which was added as the route. |
| CLI-2 U1 ARGS-CMD-01 "program plus inputs" | Adopted. |
| CLI-2 U2 and D1 ARGS-VAL-01 probe on operand-slot commands | Adopted. The probe runs everywhere. |
| CLI-2 U3 ARGS-VAL-29 typed domains | Adopted. |
| CLI-2 U4 ARGS-VAL-21 probe criteria | Adopted. |
| CLI-2 U5 SEAM-05 variable name | Adopted. |
| CLI-2 U6 FAM-VOC-22 | Adopted, with a P1 rule for an unbound `-C`. |
| CLI-2 U7 FAM-VOC-05 `-V` | Adopted, reworded so that UX-CLI-08 keeps its `-V` SHOULD. |
| CLI-2 D2 ARGS-CMD-24 variadic tail | P15 already skipped it. The skip now runs the missing-path probe. |
| CLI-2 D3 SEAM-23 hard-coded command | Adopted. The probe reads `[output_mode]`, and a probe usage error is `did-not-run`. |
| DOC-2 N1 in-band `_totals` in a data map | Instance of class 17, with one instance. Clause added to JDOC-NAME-09 (SHOULD). |
| DOC-2 N2 display strings for quantities | Instance of class 16. Clause added to JDOC-NAME-16 (SHOULD) and sample lint row 16. |
| DOC-2 MUST candidates | None reported, none added. |
| DOC-2 FP1 JDOC-NAME-06 `{text}`/`{bytes}` | Accepted. Narrow exemption declared in `[json.binary_slots]`. |
| DOC-2 FP2 JDOC-SHAPE-12 grep exit contract | Accepted. Exemption through `[exit] match_bit = true`. |
| DOC-2 FP3 JDOC-NAME-22 SRI and registry `shasum` | Accepted. Field-level ledger entry naming the spec. |
| DOC-2 D1 JDOC-NAME-31 type table | Adopted. |
| DOC-2 D2 JDOC-NAME-06 sample lint | Adopted. |
| DOC-2 D3 JDOC-NAME-01 enum keys | Adopted. |
| DOC-2 D4 JDOC-NAME-22 bare hex | Adopted. The key trigger now needs digits (`sha\d+`), so git `sha` is not a digest key. |
| DOC-2 D5 SEAM-24 denylist | Adopted. The rule text was aligned as well. |
| DOC-2 D6 JDOC-NAME-12 numbers | Adopted. |
| DOC-2 D7 JDOC-NAME-15 words | Adopted, plus `lifetime`. |
| DOC-2 U1 ARGS-CMD-14 non-JSON override | Adopted, plus a P9 bullet. |
| DOC-2 U2 JDOC-SHAPE-01 pagination | Adopted. |
| DOC-2 U3 JDOC-SHAPE-18 undeclared order | Adopted. |
| DOC-2 U4 JDOC-SHAPE-12 pattern against path | Adopted. |
| DOC-2 report defect | Its "Per-rule table" is a copy of SCH-2's schema matrix, so the 768-cell tally cannot be checked. The cell notes and the sections carry the evidence, and the decisions rest on them. |
| SCH-2 class 1 keyword the dialect ignores | Instance of class 14, the same mechanism as JSCH-09's `allOf` trap: the author's reading differs from the validator's. Folded into JSCH-12 (SHOULD). No JSCH-26. |
| SCH-2 MUST candidates | None reported, none added. |
| SCH-2 FP JSCH-08 maps and opaque objects | Accepted. The U1 walk skips maps, which removes 113 false hits. |
| SCH-2 U1 JSCH-08 walk | Adopted. |
| SCH-2 U2 JSCH-12 draft-06/07 metadata keywords | Adopted. |
| SCH-2 U3 JSCH-04 foreign redirect | Adopted for foreign schemas only. A family schema still needs the registry line. |
| SCH-2 U4 JSCH-06 CRLF and `trim()` | Adopted. |
| SCH-2 U5 JSCH-08 hosted-reader class | Adopted. |
| SCH-2 U6 JSCH-24 empty image | Adopted. |
| SCH-2 U7 JDOC-EVO-02 draft-04 pin | Adopted. |
| SCH-2 U8 JSCH-17 required examples | Adopted (INFO on foreign schemas). |
| SCH-2 U9 JSCH-14 `markdownDescription` | Adopted. |
| SCH-2 U10 JSCH-23 moving-branch `$ref` | Adopted. |
| SCH-2 D1 JSCH-12 compile invocation | Adopted. The `additionalItems` and `$ref`-sibling lines feed JSCH-12, not a new row. |
| SCH-2 D2 JSCH-17 strict compile | Adopted. |
| SCH-2 D3 JSCH-22 strict compile | Adopted. |

## Edits applied

All edits are logged in each file's Revision log as "2026-12-11 held-out 2".

| File | Rule ID | Change |
|---|---|---|
| cliarg-value-grammar.md | ARGS-VAL-01 | `--sw false` probed on every command; on an operand slot it must exit non-zero and name `false` |
| cliarg-value-grammar.md | ARGS-VAL-11 | Probe hint for a stored boolean word |
| cliarg-value-grammar.md | ARGS-VAL-12 | `--<noun>-from <PATH\|->` route for long lists |
| cliarg-value-grammar.md | ARGS-VAL-21 | P1 pass and fail criteria |
| cliarg-value-grammar.md | ARGS-VAL-23 | Literal-next-token exception through an exemption row |
| cliarg-value-grammar.md | ARGS-VAL-29 | Typed domain rejecting `--` conforms |
| cliarg-value-grammar.md | ARGS-VAL-33 | Unknown member of a known selector set rejected; selector probe |
| cliarg-command-shape.md | ARGS-CMD-01 | "program plus inputs" defined |
| cliarg-command-shape.md | ARGS-CMD-14 | Non-JSON override is a finding; one grammar per operand slot; two P9 bullets |
| cliarg-command-shape.md | ARGS-CMD-24 | P15 variadic tail runs the missing-path probe |
| cliarg-command-shape.md | ARGS-CMD-25 | **New MUST**: stdin state never selects the request; P16; Verdict 12 count 5 to 6 |
| jsonspec-naming-and-encoding.md | JDOC-NAME-01 | Enum-key segment match |
| jsonspec-naming-and-encoding.md | JDOC-NAME-06 | Binary-slot exemption; key-set union probe |
| jsonspec-naming-and-encoding.md | JDOC-NAME-09 | Data map holds data only |
| jsonspec-naming-and-encoding.md | JDOC-NAME-12 | Epoch-number routing |
| jsonspec-naming-and-encoding.md | JDOC-NAME-15 | Word list and `{secs, nanos}` |
| jsonspec-naming-and-encoding.md | JDOC-NAME-16 | No display-string quantities; sample lint row 16 |
| jsonspec-naming-and-encoding.md | JDOC-NAME-22 | Protocol-field exemption; bare hex only under a digest key |
| jsonspec-naming-and-encoding.md | JDOC-NAME-31 | camelCase-aware candidate scan with JUDGE confirm |
| jsonspec-presence-and-document-shape.md | JDOC-SHAPE-01 | N crosses a page; a second document is a finding |
| jsonspec-presence-and-document-shape.md | JDOC-SHAPE-12 | Pattern is a filter, missing path is `not_found`; `match_bit` exemption |
| jsonspec-presence-and-document-shape.md | JDOC-SHAPE-18 | Inferred order when undeclared |
| jsonspec-versioning-and-evolution.md | JDOC-EVO-02 | draft-04 `minimum` equal to `maximum` pin |
| jsonspec-schema-authoring.md | JSCH-04 | Foreign redirect INFO |
| jsonspec-schema-authoring.md | JSCH-06 | CRLF to LF, `trim()` is a finding |
| jsonspec-schema-authoring.md | JSCH-08 | Map walk; hosted-reader class |
| jsonspec-schema-authoring.md | JSCH-12 | Metadata vocabulary; `strictSchema:'log'` compile; `$ref` siblings and `additionalItems` in draft-04 to 07 |
| jsonspec-schema-authoring.md | JSCH-14 | `markdownDescription` alone is undescribed |
| jsonspec-schema-authoring.md | JSCH-17 | `strict:false` per-pointer compile; required examples INFO on foreign |
| jsonspec-schema-authoring.md | JSCH-22 | `strict:false` with stubbed refs |
| jsonspec-schema-authoring.md | JSCH-23 | No moving-branch absolute `$ref` |
| jsonspec-schema-authoring.md | JSCH-24 | Empty normalised members compared exactly |
| clijson-flag-env-config-seam.md | SEAM-05 | Message names the variable |
| clijson-flag-env-config-seam.md | SEAM-23 | Probe reads `[output_mode]`; probe error is `did-not-run` |
| clijson-flag-env-config-seam.md | SEAM-24 | `--filter`/`--select` only as free-form expressions |
| clijson-family-vocabulary.md | FAM-VOC-05 | Missing `-V` defers to UX-CLI-08; P1 checks `-h`/`-V` meanings |
| clijson-family-vocabulary.md | FAM-VOC-22 | Only where a tool changes directory; `-C` binds unless taken |
| clijson-family-vocabulary.md | registry template | `[exit] pending`, `[exit] match_bit`, `[json.binary_slots]` |

Not touched: cliarg-surface-evolution.md (all ARGS-EVO cells were N/A again) and clijson-deterministic-checks.md.

## Deferred

| Item | Owner or program |
|---|---|
| **Owner decision:** run held-out round 3 before shipping, or ship now and run round 3 against the shipped check scripts. Recommendation: ship now. The trend is 4 to 1, and every round-2 MUST false positive now has a clause. Round 3 scope: class 21 on at least 6 fresh CLIs that read stdin (curl, xh, kubectl apply, terraform, helm, gcloud), plus a regression pass on the four new exception clauses. | owner |
| **Owner decision:** keep ARGS-CMD-25 at MUST or ship it as SHOULD until round 3. It rests on two tools in one round, and no fleet tool has been measured against P16. | owner |
| P16 has not been run on the fleet (ocx, grim, the check scripts). Measure before the skill cites it as a gate. | check-script author |
| clijson-deterministic-checks.md: the per-rule probe table does not yet list P16, sample lint row JDOC-NAME-16, or the Ajv `strictSchema:'log'` invocation. Add them when `checks/` is written. | artifact writer |
| `vocabulary.toml` JSON Schema: add `exit.pending`, `exit.match_bit` and `json.binary_slots` to the closed FAM-VOC tables. | artifact writer |
| DOC-2's per-rule matrix is a pasted copy of SCH-2's. Re-run the DOC lane table from the captures under the round-2 scratchpad if a tally is needed. Nothing decided here depends on it. | next held-out round |
| Open: pipdeptree `required_version` holds `Any` beside `==0.0.1` (DOC-2 NAME-31 cell `?`). Is `Any` a stand-in (JDOC-SHAPE-10) or a legal specifier? | next held-out round |
| Open: ARGS-EVO has had no two-release diff in either round. A round with two released versions of one tool is the only test of its 23 rows. | next program |
| Open: the stdin filter carve-out in ARGS-CMD-25 still lets a documented filter block on an open pipe in an agent harness. Decide whether a family filter must also accept `-` explicitly and warn when it reads an implicit stdin. | owner |
