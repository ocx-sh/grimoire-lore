---
title: "Phase 8 triage: fix plan for cli-arguments, json-documents, cli-json-review and cli-json-reference"
date: 2026-12-11
inputs: harden.md, args-grim.md, args-ocx.md, args-python-and-foreign.md, json-grim.md, json-ocx.md, review-arguments.md, review-family.md, review-gates-and-wiring.md, review-json.md, trigger eval (haiku and sonnet, 18 utterances)
---

# Fix plan

How to read an item. **Source** names the report and its item number. **File** is the only file the item edits. **Change** is the exact edit. Where a review already gives exact replacement text that this plan accepts, the change says "verbatim from <report> <item>, Replacement column": copy that cell exactly. All other text is written out here. **Why** gives the policy reason. Script items name the behaviour change and the fixture case to add under `checks/fixtures/<script>/<case>/`. Every script item must leave its script's `--self-test` green and add the listed case or cases.

Trigger eval: 0 misses and 0 overtriggers on haiku and on sonnet. All three descriptions stay as they are, so no description item appears below.

Severity words: BLOCK, FIX and NIT are the reviewers' grades. FLOOD means more than 20 findings of one rule on one real tool. FP means false positive.

Decision rules used for every item: a crash, a command that fails as written, a flag or key the prose names that does not exist, a BLOCK, and a dead or dishonest verification cell are FIX NOW. When prose and a script disagree, the script changes if the prose states the researched rule, otherwise the prose changes. A flood or FP is tightened, demoted to a note, or given an exception clause, and never deleted. A miss in an existing failure class gets nothing new. A miss in a new class is DEFERRED. Friction that would stop an agent that has only the skill is FIX NOW. Cosmetic friction and NITs are DEFERRED, except where a NIT is a false fact or a command that fails as written.

## Group scripts

Owner: everything under `skills/cli-json-reference/checks/`, including `vocabulary.toml`, `surface.schema.json`, `_common.py` and `fixtures/`.

**S1. `enums_open` in the template crashes `schema_diff.py`** (FIX NOW, crash)
- Source: review-json 3.2 (BLOCK).
- File: `checks/vocabulary.toml:637`, plus the `[json]` loader in `_common.py` (or wherever `schema_diff.py` reads `enums_open`).
- Change: template line becomes `enums_open = []              # pointers of output enums that are open tool-wide, e.g. "/properties/status" (JDOC-EVO-16)`. The loader refuses a non-list value with exit 2 and the message `json.enums_open: must be a list of RFC 6901 pointers`.
- Fixtures: `schema_diff/enums-open-template` (the shipped template copied verbatim as `--vocabulary`, one added output enum value: exit 1 with a JDOC-EVO-16 line and no traceback); `schema_diff/usage-enums-open-bool` (`enums_open = true`: exit 2 with that message).
- Why: following the docs exactly gives `TypeError`, exit 2, so JDOC-EVO-16 can never run.

**S2. argparse-ast types: `choices=` and plain strings** (FIX NOW, MUST FP on the template's own row)
- Source: review-gates V5, review-arguments 3.5 (BLOCK), args-python FP 2.
- File: `checks/surface_dump.py:939` (AST extractor), `checks/surface_lint.py` (FAM-VOC-02).
- Change: (a) a call with `choices=` and no `type=` records `value_type = "enum"`: `kind = ("enum" if "choices" in kw else "string") if type_node is None else TYPE_MAP.get(tail_name(type_node))`. (b) FAM-VOC-02 treats `string` from an `argparse_ast` dump as compatible with a registered `path`, because argparse has no path type without `type=Path`.
- Fixtures: `surface_dump/ast-choices` (`add_argument("--format", choices=["plain", "json"])` dumps `value_type: enum`); `surface_lint/fam-voc-02-argparse-green` (that dump plus `--root` with no `type=` against the template's `--format` and a registered path flag: no FAM-VOC-02 line).
- Why: the right example in flag-env-config.md:208 and family-vocabulary.md:57 fails a MUST.

**S3. U01 is filed under SHOULD** (FIX NOW, BLOCK)
- Source: review-gates C2.
- File: `checks/schema_diff.py:95`.
- Change: `UNDECIDABLE_RULE = {"C01": "FAM-GATE-14", "D01": "FAM-GATE-17"}`, so U01 reports under FAM-GATE-02 at MUST like U02 to U07. FAM-GATE-15 is then printed by no adopter-facing path.
- Fixture: `schema_diff/u01-must-only-red` (`dependentRequired` added, no ledger row, `--must-only`: exit 1 with a FAM-GATE-02 line).
- Why: FAM-GATE-02 (MUST) keeps every UNDECIDABLE change red; `--must-only` passed one.

**S4. Help walk reads `--x [<V>]` as a choice list** (FIX NOW, dead MUST verification)
- Source: args-grim Miss 1, review-arguments 3.4 (BLOCK).
- File: `checks/surface_dump.py` (help extractor, all layouts).
- Change: a long flag followed by `[<NAME>]` or `[NAME]` (clap `--project [<PATH>]`, argparse `--depth [DEPTH]`), or written `--x[=<NAME>]`, records `value_optional = true`, `value_name = NAME`, `equals_required = false` for the bracket-with-space form and `true` for the `[=` form, and no `choices`. The heuristic one-item choice reading no longer applies to a bracketed value name.
- Fixtures: `surface_dump/layout-clap-optional-value` (help rows `--project [<PATH>]` and `--compression[=<C>]`: the two dumped args carry `value_optional: true` and `equals_required` false and true); `surface_lint/args-val-10-help-red` (that dump: one ARGS-VAL-10 line for `--project`, none for `--compression`).
- Why: the row's own rationale example passed with ARGS-VAL-10 listed under `ran:`. The prose states the researched rule, so the script changes. value-grammar.md:55 needs no edit once this lands.

**S5. `FILE` is both allowed and banned** (FIX NOW, BLOCK)
- Source: review-arguments 1.4.
- File: `checks/surface_lint.py:113`.
- Change: `GENERIC_VALUE_NAMES = frozenset({"STRING", "INT", "BOOL"})`.
- Fixture: `surface_lint/fam-voc-12-file-green` (a flag with value name `FILE`: no FAM-VOC-12 line).
- Why: FAM-VOC-12 names `FILE` as a concept value name. Matching prose edit: A4.

**S6. Template forbids `--filter` as a synonym of `--fields`** (FIX NOW, BLOCK)
- Source: review-arguments 2.4.
- File: `checks/vocabulary.toml` (the `--fields` `[[flag]]` row).
- Change: `forbid = ["--query", "--jq", "--template", "--jsonpath", "--go-template"]`.
- Fixture: `surface_lint/seam-24-filter-closed` (a `--filter` whose help reads "keys: name, status": no FAM-VOC-03 line; the SEAM-24 SHOULD line may print).
- Why: `--filter` selects rows, `--fields` selects columns, and SEAM-24's own test passes a closed-set `--filter`. Matching prose edit: A12.

**S7. ARGS-VAL-08 floods and fails the file's own right example** (FIX NOW, FLOOD and FP)
- Source: review-arguments 1.3 (BLOCK), args-ocx flood (29), review-family flood (40), args-grim FP 5 (11).
- File: `checks/surface_lint.py` (rule ARGS-VAL-08).
- Change: ARGS-VAL-08 prints `info:` notes only, never a finding. ARGS-VAL-02 and 19 stay SHOULD findings, ARGS-VAL-20 and ARGS-CMD-11 stay notes, ARGS-CMD-13 and 16 stay SHOULD. Nothing is deleted.
- Fixture: `surface_lint/args-val-08-info` (argparse `BooleanOptionalAction` `--cache/--no-cache` with no default marker: one `info: ... ARGS-VAL-08` line, exit 0).
- Why: the row did not pass the research selection bar (value-grammar.md:37), and its regex misses "The default." in real help, so it is a FP flood. Matching prose edits: A3, W20.

**S8. ARGS-CMD-03 plural check reads backwards and fires on singular names ending in s** (FIX NOW, FLOOD and FP)
- Source: review-family flood (40), args-ocx flood (31), args-python friction 4 and FP 4.
- File: `checks/surface_lint.py:546-547` and its `plural()` helper.
- Change: (a) run the plural half only when `repeatable` is not in the dump's `lost_fields`; (b) skip an operand that follows `--` (a passthrough child argv); (c) a word ending in `ss`, `us`, `is` or `as` (ALIAS, STATUS, CLASS, ANALYSIS) is singular; (d) two messages: `operand NAME is repeatable; name it in the plural` and `operand NAME takes one value; name it in the singular`.
- Fixtures: `surface_lint/args-cmd-03-alias-green` (non-repeatable `ALIAS`, repeatable `PACKAGES...`, passthrough `-- <ARGV>...`: no plural line); `surface_lint/args-cmd-03-plural-red` (repeatable `PACKAGE...`: one line with the first message).
- Why: 40 of 40 grim lines were on singular `ALIAS`, and the message gave no derivable fix.

**S9. ARGS-CMD-09 takes `re` from `Re-resolve` and flags English glosses** (FIX NOW, FLOOD and FP)
- Source: review-family flood (23), args-ocx FP (17).
- File: `checks/surface_lint.py:600-610` and `first_word()`.
- Change: split the summary on whitespace only, so a hyphenated word stays whole. Report only when that first word, lowercased with a trailing `s` or `es` removed, is a different verb registered in `[verbs]` or a registered forbidden synonym. Any other opening word is not a finding.
- Fixtures: `surface_lint/args-cmd-09-gloss-green` (`update` summarised "Re-resolve every entry", `test` summarised "Check the config": no line); `surface_lint/args-cmd-09-red` (`remove` summarised "Install a package": one line).
- Why: the check is SHOULD style, and an English gloss is not a second verb.

**S10. One finding per letter or name, not per command** (FIX NOW, FLOOD)
- Source: args-ocx flood FAM-VOC-04b (51), review-family floods FAM-VOC-04b (55) and ARGS-CMD-02 (21).
- File: `checks/surface_lint.py` (FAM-VOC-04b "no short row" half and ARGS-CMD-02).
- Change: fold the hits to one finding per (tool, letter) for FAM-VOC-04b "no short row", and one per (tool, long name) for ARGS-CMD-02. The message ends `(on N commands)`. The pointer is the first command path in sort order. The reserved-letter half of FAM-VOC-04b stays one finding per command.
- Fixture: `surface_lint/fam-voc-04b-fold` (`-p/--platform` on 3 commands, no `[[short]]` row: exactly one line ending `(on 3 commands)`).
- Why: one registry decision printed 43 to 55 times. Matching prose edit: W20.

**S11. SEAM-01 "not linked" on env names the help documents in prose** (FIX NOW, MUST FP flood)
- Source: args-ocx FP (20), review-family FP (22).
- File: `checks/surface_lint.py:812-819` (`seam01`).
- Change: do not report `NAME is the derived name of --x but is not linked` when the `help` text of that derived flag contains `NAME`. The other SEAM-01 halves are unchanged.
- Fixtures: `surface_lint/seam-01-prose-green` (`--jobs` with help "Equivalent env var: `MYTOOL_JOBS`", env `MYTOOL_JOBS` from prose: no SEAM-01 line); keep the existing SEAM-01 red case, and add `surface_lint/seam-01-prose-red` (env `MYTOOL_JOBS` documented elsewhere and not named in `--jobs` help: the line still prints).
- Why: every hit was a help-walk limit, not a defect.

**S12. FAM-GATE-08 demands four cases of leaves that print no JSON** (FIX NOW, FLOOD, and the case set C9)
- Source: args-grim flood (39), review-family flood (74 and 41), review-gates C9, json-grim friction 6, json-ocx friction 2.
- File: `checks/json_sample_lint.py:766-788`.
- Change: (a) When the dump lost `output_mode`, missing cases print one `info: FAM-GATE-08 N leaves have no cases; output mode unknown (first five: ...)` line per tool, and the report lists `did not run: FAM-GATE-08 (field output_mode lost)`. The half that flags a case naming a command the dump lacks still runs as a finding. (b) The required case set per JSON-emitting leaf becomes `success` and `usage` always, `not_found` when the leaf takes a required operand, and `empty` when it takes none. Extra case types are accepted.
- Fixtures: `json_sample_lint/fam-gate-08-mode-lost` (help-walk dump without `output_mode`, no cases: one `info:` line, `did not run: FAM-GATE-08`, exit 0); `json_sample_lint/fam-gate-08-operand-green` (`show NAME` with success, usage, not_found; `list` with success, usage, empty: no line); `json_sample_lint/fam-gate-08-operand-red` (`show NAME` with success and usage only: `no not_found case`).
- Why: on a help walk the script cannot know which leaves emit JSON, so it must say `did not run`. An operand-less leaf has no honest `not_found` input. Matching prose edits: J23, W19.

**S13. A `not_found` case that exits 0 passes** (FIX NOW, dishonest verification)
- Source: json-ocx Miss 1 and True finding 1, review-json 3.4.
- File: `checks/json_sample_lint.py` (cases mode).
- Change: a `not_found` case whose process exits 0 is `JDOC-SHAPE-12 MUST: not_found case exited 0; a missing exact name exits non-zero with a not_found error document`.
- Fixture: `json_sample_lint/jdoc-shape-12-notfound-red` (stub binary exits 0 with `{"schema_version":1,"items":[]}` for the not_found argv: one MUST line, exit 1).
- Why: json-documents SKILL.md and checks.md list JDOC-SHAPE-12 as decided by this script.

**S14. Sample findings repeat once per array element** (FIX NOW, FLOOD)
- Source: json-grim flood FAM-VOC-03 (28 lines for one key).
- File: `checks/json_sample_lint.py` (every per-key sample rule: FAM-VOC-03, JDOC-NAME-*, JDOC-SHAPE-06).
- Change: fold hits within one file by pointer with every array index replaced by `*`. One line per folded pointer, message ending `(N places)`, pointer printed as `FILE#/items/*/pinned`. An exemption matches the folded pointer.
- Fixture: `json_sample_lint/fam-voc-03-fold` (a forbidden key in 5 elements of `items`: one line ending `(5 places)`).
- Why: one fact printed 25 times.

**S15. JDOC-NAME-15 sample lint reads `_ms` only** (FIX NOW, dishonest verification)
- Source: review-json 3.5.
- File: `checks/json_sample_lint.py` (JDOC-NAME-15).
- Change: apply the non-negative-integer check to keys ending `_ms`, `_seconds` and `_days`.
- Fixtures: `json_sample_lint/jdoc-name-15-seconds-red` (`"elapsed_seconds": "PT30S"`, `"ttl_days": "7d"`: two lines); `json_sample_lint/jdoc-name-15-seconds-green` (integers: none).
- Why: naming-and-encoding.md:77 claims the sample lint decides the row; the rule pins three suffixes.

**S16. JDOC-NAME-31 counts `null` as a second type under the `null` policy** (FIX NOW, FP)
- Source: json-grim FP 8.
- File: `checks/json_sample_lint.py` (JDOC-NAME-31).
- Change: when the tool's presence policy is `null` (`[[tool]] presence` or `[json.presence] policy`), `null` does not count as a type of the key.
- Fixture: `json_sample_lint/jdoc-name-31-null-policy-green` (`presence = "null"`, key `pinned` string in one element and `null` in another: no line).
- Why: under that policy `null` is the declared absent value.

**S17. schema_lint rows that contradict other rows or flood** (FIX NOW, BLOCK and FLOOD)
- Source: review-json 2.5 and 2.7 (BLOCK), json-ocx flood JDOC-NAME-16 (76) and JDOC-NAME-18 (55), json-grim FP 3, args-grim FP 8.
- File: `checks/schema_lint.py`.
- Change: (a) JDOC-EVO-02 skips a contract entry with `class = "llm-portable"`, like `borrowed`. (b) JDOC-NAME-16 skips a `role = "config"` entry (its keys follow SEAM-03), and keys ending `_version`, `_id`, `_number` or `_index`, and the key `pid`, are not quantities. (c) JDOC-NAME-18 skips `exit_code` and every key in `[json].unitless_keys`.
- Fixtures: `schema_lint/jdoc-evo-02-llm-portable-green` (marker as a one-element `enum`: no JDOC-EVO-02 line); `schema_lint/jdoc-name-16-config-green` (config key `jobs`, `timeout`: no line); `schema_lint/jdoc-name-16-marker-green` (`lock_version`, `owner_id`, `pid` in an output schema: no line); keep the existing JDOC-NAME-16 red case.
- Why: JSCH-18 requires the one-element `enum`, SEAM-03 requires `jobs` to equal `--jobs`, and markers and ids are not quantities. Matching prose edits: J4, J6.

**S18. JDOC-SHAPE-08 on TOML schemas** (FIX NOW, FP on two real tools)
- Source: json-grim FP 5, review-family FP (10 each).
- File: `checks/schema_lint.py` (JDOC-SHAPE-08).
- Change: skip an entry with `source_format = "toml"`.
- Fixture: `schema_lint/jdoc-shape-08-toml-green` (optional array in a `source_format = "toml"` lock schema: no line).
- Why: TOML has no null and the rule targets JSON emitters. Matching prose edits: J17, J23.

**S19. JDOC-NAME-01 prints one line per const arm** (FIX NOW, FP with no exception path)
- Source: json-grim FP 2, args-grim FP 7, review-family FP.
- File: `checks/schema_lint.py` (JDOC-NAME-01 on `enum` and `const`).
- Change: group value hits by the node that holds the set: the `enum` node, or the parent of a `oneOf`/`anyOf` whose arms are all `const`. One finding per such node lists the offending values, with that node's pointer. One `[[exemption]]` at that pointer then covers the whole set.
- Fixture: `schema_lint/jdoc-name-01-const-set` (`$defs/Theme` as `oneOf` of 9 kebab `const` arms: one line with pointer `/$defs/Theme`; plus an exemption at that pointer: `exempt:`, no stale row).
- Why: upstream names (theme names, locale tags) are not ours to respell. Matching prose edit: J22.

**S20. JDOC-NAME-08 message carries no fix** (FIX NOW, prose claims the message does)
- Source: review-json 4.2.
- File: `checks/schema_lint.py`.
- Change: message becomes `array property 'NAME' carries a type suffix; rename it to a plural noun`. Update the existing JDOC-NAME-08 red fixture's expected text.
- Why: naming-and-encoding.md:45 says the message carries the fix.

**S21. Missing `published` silently skips JSCH-02 and 03** (FIX NOW, dishonest `did not run: none`)
- Source: json-grim friction 2.
- File: `checks/schema_lint.py:544`.
- Change: an entry without `published` lists `did not run: JSCH-02, JSCH-03 (contract key published unset)`.
- Fixture: `schema_lint/published-unset` (entry without the key: both rule IDs on the `did not run:` line).
- Why: FAM-GATE-02. Matching prose edits: J23, W20.

**S22. A schema added since the baseline is silent** (FIX NOW, friction that stops the agent)
- Source: json-grim friction 4, json-ocx friction 1.
- File: `checks/schema_diff.py`.
- Change: a current contract entry whose `document` the baseline `contract.toml` lacks prints `info: DOCUMENT is new since the baseline (additive)`. A baseline entry whose file is missing still exits 2 naming the file.
- Fixture: `schema_diff/new-root-info` (one extra current entry: one `info:` line, exit 0).
- Why: the agent cannot tell "additive" from "skipped". Matching prose edit: J23 (baseline row).

**S23. Generator rewrite `enum` to `oneOf` of `const` reads as a break** (FIX NOW, FLOOD of FPs)
- Source: json-ocx FP (B06, B04, B05, B09; about 160 lines).
- File: `checks/schema_diff.py` (normalization before compare).
- Change: normalize `{"type": "string", "enum": [a, b]}` and `{"oneOf": [{"const": a}, {"const": b}]}` (arms with only `const`, optional `description` and an equal `type`) to one form before diffing. A description that differs is still D01.
- Fixture: `schema_diff/enum-to-oneof-const-green` (same accepted values, two forms: no B code).
- Why: no accepted document changed.

**S24. No bulk acknowledgement of doc-only churn** (FIX NOW, FLOOD)
- Source: json-ocx flood FAM-GATE-17 D01 (427), json-ocx friction 5.
- File: ledger matcher in `_common.py` (used by both diffs).
- Change: a `[[break]]` row with `rule = "doc"` and `pointer = "*"` acknowledges every D01 change of its `document`. `pointer = "*"` with any other `rule` exits 2 with `ledger: pointer "*" is allowed only with rule = "doc"`.
- Fixtures: `schema_diff/ledger-doc-wildcard` (3 D01 changes, one wildcard row: 3 `acknowledged:` lines, exit 0); `schema_diff/usage-ledger-wildcard-break` (`rule = "B02"`, `pointer = "*"`: exit 2).
- Why: a break still needs one row per change, while doc churn at SHOULD needs a reviewable one-line route. Matching prose edit: W20.

**S25. No way to record the tool version in a help or AST dump** (FIX NOW, MUST row ARGS-EVO-09 permanently dead)
- Source: args-grim friction 4, args-ocx friction 2, args-python friction 6, review-arguments 3.7.
- File: `checks/surface_dump.py`, `checks/surface.schema.json` (only if `provenance` needs a new route value).
- Change: new flag `--tool-version X.Y.Z` (exit 2 unless it matches `^[0-9]+\.[0-9]+\.[0-9]+([-+].*)?$`). It writes `tool_version` with provenance route `caller`, and the fidelity line prints `version=X.Y.Z`. List it in `--help`.
- Fixtures: `surface_dump/tool-version-flag` (the dump carries `tool_version: "1.1.0"`, fidelity `version=1.1.0`); `surface_diff/args-evo-09-help-red` (help-shaped baseline at 1.0.0 and current at 1.1.0, one G02 removal with no window: one ARGS-EVO-09 line).
- Why: ARGS-EVO-09 (MUST) and 10 printed `did not run` on every dump the shipped extractors write. Matching prose edits: A22, A24, W20.

**S26. SEAM-16 lists `ran:` when its config half was skipped** (FIX NOW, BLOCK dishonest verification)
- Source: review-arguments 3.6.
- File: `checks/surface_lint.py` (`seam16`).
- Change: when `config_key` is in `lost_fields`, SEAM-16 is not listed under `ran:`. It is listed as `did not run: SEAM-16 (field config_key lost; the [env:] half ran)`, and its `[env:]` findings still print.
- Fixture: `surface_lint/seam-16-help-dump` (help-walk dump: that `did not run` entry, SEAM-16 absent from `ran:`).
- Why: flag-env-config.md:41 states the FAM-GATE-02 rule, so the script changes and the prose stands.

**S27. ARGS-VAL-03 misses a standalone `--disable-X`** (FIX NOW, BLOCK overclaim)
- Source: review-arguments 3.3.
- File: `checks/surface_lint.py` (ARGS-VAL-03).
- Change: also flag a switch spelled `--disable-X` or `--without-X` with no positive `--X` on the command, with message `negate with --no-X`. `--skip-X`, `--enable-X` and `--no-skip-X` stay flagged only beside a positive `--X`.
- Fixture: `surface_lint/args-val-03-standalone-red` (`--disable-cache` alone: one line).
- Why: the pinned negation is `--no-<positive>`, so the prose states the rule. Matching prose edit: A23.

**S28. ARGS-VAL-01 reports `ran` on dumps that lost `value_type`** (FIX NOW, dishonest verification)
- Source: args-python friction 10 and step 3 (3 of 10 AST dumps lost `value_type`).
- File: `checks/surface_dump.py` (AST extractor), `checks/surface_lint.py`.
- Change: (a) find why the AST dumps of `json_output_check.py`, `cast_check.py` and `canary_payload.py` list `value_type` as lost although they declare `type=float`, and recover it. (b) Every surface rule that reads `value_type` lists `did not run: ID (field value_type lost)` when the dump lost it, never `ran:`.
- Fixtures: `surface_dump/ast-type-float` (the parser shape of those three scripts, reduced: `value_type` recovered); `surface_lint/args-val-01-lost-type` (a dump with `value_type` in `lost_fields`: ARGS-VAL-01 on `did not run:`).
- Why: checks.md says a rule in `did not run` is unchecked; a silent pass on a lost field breaks FAM-GATE-02.

**S29. ARGS-VAL-18 has no dump half** (FIX NOW, SKILL.md routes the row to `surface_lint.py`)
- Source: args-python Miss 2 and friction 11.
- File: `checks/surface_lint.py` (ARGS-VAL-18).
- Change: flag a flag whose long name is `--timeout`, `--interval`, `--delay`, `--ttl`, `--wait` or `--deadline`, or ends `-timeout`, `-interval` or `-limit`, when its `value_type` is `int` or `float`: `--NAME takes a unitless number; take <DURATION>`. A lost `value_type` lists the row under `did not run`.
- Fixtures: `surface_lint/args-val-18-float-red` (AST dump, `--timeout` `type=float`: one line); `surface_lint/args-val-18-green` (`--timeout` string with value name `DURATION`: none).
- Why: the script is named as deciding the dump half and decided nothing.

**S30. Exemption pointers must drop what the finding prints** (FIX NOW, friction in four runs)
- Source: review-gates D3, args-grim friction 8, args-ocx friction 4, args-python friction 3, json-grim friction 10.
- File: exemption matcher in `_common.py`.
- Change: a surface `pointer` that starts with the row's `tool` and a space matches with that prefix removed. A document `pointer` written `FILE#/pointer` matches when FILE equals the finding's file and the pointer equals the finding's pointer. A plain pointer matches as today.
- Fixtures: `surface_lint/exemption-printed-form` (pointer `mytool config set VALUE`: `exempt:`, no stale line); `json_sample_lint/exemption-file-pointer` (pointer `out.json#/build/timestamp`: `exempt:`).
- Why: "exactly as the finding prints it" was false, and the natural copy produced a stale-row MUST finding. Matching prose edits: A35(d), W18.

**S31. Template comments that point at keys that do not exist** (FIX NOW, a key or behaviour the prose names does not exist)
- Source: review-gates P3, P4, C4; args-grim friction 3; args-ocx friction 3; review-family friction 5; review-arguments 1.8.
- File: `checks/vocabulary.toml`.
- Change: (a) line 37: replace `(scope rule G1)` with `(the foreign-tool scope rule)`. (b) lines 5-6 become: `A row marked "pinned" is a house default. Override it once, in this file, with a TOML comment on that line naming the decision file (docs/decisions/...). A pinned rule with no value here takes a [[pin]] row in exemptions.toml.` (c) the `owned` comment becomes `# true: your repository builds this tool. With no parser-model exporter yet, the help walk draws one FAM-GATE-01 SHOULD finding, the honest record; false only for a tool you do not build (its hits are notes)`. (d) the commented `[[operand_pair]]` example gains a second block: `# tool = "mytool"` / `# command = "config set"` / `# operands = ["KEY", "VALUE"]` / `# category = "intrinsic_pair"`.
- Fixture: none (comments). All six self-tests stay green, and `--vocabulary` on the unedited template still exits 0 or 1, never 2.
- Why: `why` in `[json]` exits 2, and agents stalled on `owned`.

## Group arguments

Owner: `skills/cli-json-reference/value-grammar.md`, `command-shape.md`, `surface-evolution.md`, `flag-env-config.md`, `family-vocabulary.md`, `skills/cli-arguments/SKILL.md`, `docs/cli-arguments.md`.

**A1. Breaking marker demanded for every non-INFO change** (BLOCK). Source: review-arguments 1.1. Files: `surface-evolution.md:46`, `cli-arguments/SKILL.md:70`. Change: verbatim from review-arguments 1.1, Replacement column, for both places. Why: the research requires the marker for breaking changes only.

**A2. ARGS-CMD-11, 13 and 16 vanish with no note** (BLOCK). Source: review-arguments 1.2. Files: `command-shape.md:8`, `surface-evolution.md:8`. Change: verbatim from review-arguments 1.2, Replacement column, but in the command-shape.md sentence write "`surface_lint.py` still prints 11 as `info:` and 13 and 16 as SHOULD findings" exactly as given. Why: dead pointer, and findings with no row.

**A3. ARGS-VAL-02, 08, 19 and 20 called retired while the lint prints them** (BLOCK). Source: review-arguments 1.3; depends on S7. Files: `value-grammar.md:37`, `cli-arguments/SKILL.md:103`. Change: in value-grammar.md:37 keep "Each number above is retired from the shipped tables and not reused." and append: "`surface_lint.py` still prints ARGS-VAL-02 (`--x --no-x` must be last-wins) and 19 (a typed, bounded numeric parser with its default shown) as SHOULD findings, and 08 (one `(default)` marker per switch pair) and 20 (a singular list value name) as `info:` notes. Silence 02 or 19 tool-wide with one `[[pin]]` row." In SKILL.md:103, append to the `surface_lint.py` Decides cell: "; ARGS-VAL-02 and 19 (SHOULD, no shipped row), 08 and 20 (notes); ARGS-CMD-11 (note), 13 and 16 (SHOULD, no shipped row)". Why: a finding must resolve to text.

**A4. FAM-VOC-12 allows and bans `FILE`** (BLOCK). Source: review-arguments 1.4; pairs with S5. File: `family-vocabulary.md:62`. Change: verbatim from review-arguments 1.4, Replacement column (the prose sentence only; the script half is S5).

**A5. ARGS-VAL-16 house claim** (FIX). Source: review-arguments 1.5. Files: `value-grammar.md:28`, `cli-arguments/SKILL.md:168`. Change: verbatim from review-arguments 1.5. Why: false statement of research.

**A6. ARGS-VAL-17 drops the space clause** (FIX). Source: review-arguments 1.6. File: `value-grammar.md:59`. Change: verbatim from review-arguments 1.6.

**A7. ARGS-VAL-15 drops the bare-NAME exception** (FIX). Source: review-arguments 1.7. File: `value-grammar.md:99`. Change: verbatim from review-arguments 1.7.

**A8. `set KEY VALUE` missing from the operand-pair categories** (FIX, real-tree FP). Source: review-arguments 1.8, args-grim FP 1. File: `command-shape.md:163` and `:44`. Change: verbatim from review-arguments 1.8. Why: an agent rewrote a correct `set KEY VALUE`.

**A9. ARGS-VAL-01: the rule promises what a declaration cannot deliver, and the probe has an undefined third outcome** (FIX, friction that stopped two runs). Source: review-arguments 1.9, args-ocx friction 8 and Miss 5, args-python Miss 6. File: `value-grammar.md:98` and the ARGS-VAL-01 block comment. Change: rule text verbatim from review-arguments 1.9. Block comment for the third line becomes: "# the third exits non-zero before any work, with stderr naming `false`. Exit 0, or an exit that shows work ran with `false` as an operand (a registry or network error such as 69), is the finding." Why: three runs could not classify the result.

**A10. Pending-work code 65 collides with `data` 65, and its override key does not exist** (BLOCK). Source: review-arguments 2.1 and 2.2, review-gates F2. Files: `command-shape.md:26`, `cli-arguments/SKILL.md:163`. Change: command-shape.md:26 and the Default cell of SKILL.md:163 verbatim from review-arguments 2.1, Replacement column. The Override cell of SKILL.md:163 verbatim from review-arguments 2.2: "usage codes: `[exit.usage]` in `vocabulary.toml`; the pending-work and config-error codes: the tool's stability document". Why: `[exit] pending` exits 2 on every script. No template key is added.

**A11. FAM-VOC-25 forbids letters the template binds** (BLOCK). Source: review-arguments 2.3, review-gates C3. File: `family-vocabulary.md:51`. Change: verbatim from review-arguments 2.3, Replacement column.

**A12. SEAM-24 verification after the `--filter` change** (BLOCK). Source: review-arguments 2.4; depends on S6. File: `flag-env-config.md:57` (verification cell). Change: "`surface_lint.py`: no SEAM-24 line (it reports every `--filter` and `--select` by name: apply Read: expression test, and give an enumerated one an exemption row)."

**A13. Rejection paths demand empty stdout in machine mode** (BLOCK). Source: review-arguments 2.5, review-json 2.2. Files: `family-vocabulary.md:73`, `command-shape.md:126`, `value-grammar.md:34`. Change: append to each of the three rule or verification cells: "(in machine mode, stdout holds only the UX-AGENT-03 error document, JDOC-SHAPE-30)".

**A14. Bad env value: usage code or 78** (BLOCK). Source: review-arguments 2.6, review-gates C6. File: `family-vocabulary.md:73`, `:84`. Change: verbatim from review-arguments 2.6.

**A15. "Exempt as a whole through one registry line" for a mirrored CLI** (BLOCK, the key does not exist). Source: review-arguments 2.7. Files: `command-shape.md:8`, `flag-env-config.md:35`, `surface-evolution.md:32`, `cli-arguments/SKILL.md:179`. Change: verbatim from review-arguments 2.7 in all four places (in SKILL.md:179, "Whether a tool is family or foreign; a tool that mirrors a third-party CLI argument for argument stays out of `[[tool]]`.").

**A16. `lint` listed as a verdict verb** (FIX). Source: review-arguments 2.8. File: `command-shape.md:26`, `:171`. Change: verbatim from review-arguments 2.8.

**A17. `delete` taught as wrong** (FIX). Source: review-arguments 2.9. Files: `cli-arguments/SKILL.md:187`, `docs/cli-arguments.md:38`, `command-shape.md:49`, `:214`. Change: verbatim from review-arguments 2.9; at `:214` use the `:49` wording.

**A18. Two mechanisms for foreign env names** (FIX). Source: review-arguments 2.10. Files: `flag-env-config.md:51`, `cli-arguments/SKILL.md:76`. Change: verbatim from review-arguments 2.10.

**A19. Probe line requires a valued boolean** (FIX). Source: review-arguments 2.11. File: `flag-env-config.md:99`, `:102`. Change: verbatim from review-arguments 2.11.

**A20. "empty stderr" against the deprecation warning** (FIX). Source: review-arguments 2.12. File: `flag-env-config.md:134`. Change: verbatim.

**A21. Non-negotiable 23 omits `[[pin]]`** (FIX). Source: review-arguments 2.13. File: `cli-arguments/SKILL.md:81`. Change: verbatim.

**A22. Dump commands lack `--tool`, overwrite each other, and lack the version** (BLOCK, the lint goes green on a real tree). Source: review-arguments 3.1, 3.2, 4.1; review-family friction 3; depends on S25. Files: `value-grammar.md:44-45`, `command-shape.md:33-34`, `surface-evolution.md:39-40`, `flag-env-config.md:44-45`, `family-vocabulary.md:37-40`, `cli-arguments/SKILL.md:92-94`. Change: every pair of dump lines becomes
```
python3 -I "$CHECKS"/surface_dump.py --extractor help --tool "$TOOL" --tool-version "$VERSION" --vocabulary vocabulary.toml --retirements retirements.toml -o a.json -- "$BIN"
python3 -I "$CHECKS"/surface_dump.py --extractor argparse-ast --tool "$TOOL" --retirements retirements.toml -o b.json "$SCRIPT"
```
preceded by the comment `# one dump per tool: help for a binary, argparse-ast for a script`, and the lint line that follows lints `a.json b.json`. In surface-evolution.md the diff line reads the current dump as `a.json`. family-vocabulary.md:40 becomes `python3 -I "$CHECKS"/json_sample_lint.py --tool "$TOOL" --vocabulary vocabulary.toml --exemptions exemptions.toml "$SAMPLE"`. In each file's Variables paragraph (value-grammar.md:32, command-shape.md, surface-evolution.md, family-vocabulary.md:33) add after the `BIN` definition: "`TOOL` its `[[tool]] name` in `vocabulary.toml`, and `VERSION` the X.Y.Z of the binary you ran". flag-env-config.md:31 already defines `TOOL`; add `VERSION` there. Why: without `--tool`, every finding prints as a foreign `info:` and the lint exits 0.

**A23. ARGS-VAL-03 verification after S27** (BLOCK). Source: review-arguments 3.3. File: `value-grammar.md:51`. Change: "`surface_lint.py`: no ARGS-VAL-03 line (it flags a valued `--no-*`, a standalone `--disable-X` or `--without-X`, and `--skip-X`, `--enable-X` or `--no-skip-X` beside a positive `--X`)."

**A24. ARGS-EVO-02, 09 and 10 verification cells** (FIX NOW: 09 is a dead MUST cell; 02 states a pass the script never gives). Source: review-arguments 3.7, args-grim friction 7; depends on S25. File: `surface-evolution.md:46-52`. Change: ARGS-EVO-02 verification becomes: "`surface_diff.py`: codes G01, G02, G03 and G13 with no ledger row fail. A removal stays BREAKING after its window closes, so the closing release carries one `[[break]]` row; a command hidden inside its baseline `window` row is a note, not a finding. A removed choice reports as G05 under ARGS-EVO-01." Append to the ARGS-EVO-09 and ARGS-EVO-10 verification cells: "Needs `tool_version` in both dumps. A parser-model export carries it; for a help or AST dump pass `--tool-version X.Y.Z` (the version you ran) to `surface_dump.py`. Without it both rows print `did not run (field tool_version not comparable)`." Why: the script is right (ARGS-EVO-01 resolves every non-INFO change with a row), and the prose overclaimed.

**A25. `--fix` rewrites the shared drift fixture** (FIX). Source: review-arguments 3.8. File: `command-shape.md:95`. Change: verbatim.

**A26. `"-c"` grep hits the conforming `git -c`** (FIX). Source: review-arguments 3.9. File: `value-grammar.md:142`, `:144`. Change: verbatim.

**A27. ARGS-EVO-10 grep cannot tell which pattern matched** (FIX, verification that cannot go red). Source: review-arguments 3.10. File: `surface-evolution.md:58-60`. Change: verbatim.

**A28. FAM-VOC-16 passes with an empty taxonomy** (FIX, dead cell on the template default). Source: review-arguments 3.11. File: `family-vocabulary.md:102`. Change: verbatim.

**A29. FAM-VOC-05 probe without a stub operand** (FIX, probe passes regardless). Source: review-arguments 3.12. File: `family-vocabulary.md:79-81`. Change: verbatim.

**A30. Override place for SEAM pinned defaults does not exist** (FIX, key does not exist). Source: review-arguments 5.1. File: `flag-env-config.md:27`. Change: verbatim.

**A31. Internal terms "0.1 script" and "fleet"** (FIX). Source: review-arguments 5.2, 5.3. Files: `value-grammar.md:94`, `flag-env-config.md:37`, `:74`, `family-vocabulary.md:63`. Change: verbatim from 5.2 and 5.3.

**A32. "0 of 60" against 58 elsewhere** (NIT, false fact). Source: review-arguments 4.4. File: `surface-evolution.md:32`. Change: "0 of 58 measured argparse check scripts set it".

**A33. `SUB` means two things** (FIX NOW, friction that stopped args-grim). Source: args-grim friction 12. File: `flag-env-config.md`. Change: rename the variable to `ECHO_SUB` in the Variables paragraph (line 31: "`ECHO_SUB` one cheap offline read-only command whose `--format json` output shows the resolved value of the setting under test (a provenance or context command)") and in every block of the file (`"$SUB"` becomes `"$ECHO_SUB"`). No other file changes.

**A34. The `old` format of a retirement row for a flag is unstated** (FIX NOW, friction that took four guesses). Source: args-grim friction 6. File: `surface-evolution.md` (Variables and scope paragraph, after "`retirements.toml` is the deprecation registry (ARGS-EVO-07)"). Change: insert "Its `old` and `new` are the spelling after the tool name: a command path (`package upload`), a command path and a flag (`config registry add --url`), or a root flag alone (`--url`)."

**A35. cli-arguments SKILL.md: procedure gaps that stopped the runs** (FIX NOW). Source: args-grim friction 1, 2, 3, 5, 10, 11, 13; args-ocx friction 1, 2, 3, 5, 10; args-python friction 1, 2, 5, 7, 8; review-family friction 2. File: `skills/cli-arguments/SKILL.md`. Change:
- (a) Procedure step 1 becomes: "1. **Classify the change.** Input: the diff or the request. Output: the list of surfaces it touches (a flag's value, an operand or verb, a rename or removal, an env var or config key or output flag, a name or letter). First run `\"$BIN\" SUB --help` for every spelling the request names: a spelling that does not exist where the request puts it, or that carries another meaning elsewhere, goes back to the requester before any design. A whole-tool or whole-family audit with no change is the `cli-json-review` skill's job: load it instead. Done when each surface maps to one row of [Where the depth is](#where-the-depth-is)."
- (b) Procedure step 3: append "List the commands that already carry a long name with `jq -r --arg F --url '.. | objects | select(has(\"path\") and has(\"args\")) | select(any(.args[]?; .long == $F)) | .path | join(\" \")' a.json`." The fixer runs this on a real dump first and, if `path` or `args` differ in `surface.schema.json`, corrects the key names and keeps it one line.
- (c) Procedure step 4 becomes: "4. **Run the deterministic checks.** Dump the surface, lint it with the family's other dumps, and diff it against the last release when `baseline/surface.json` exists (commands below). For a change not built yet, copy the dump, add the planned commands and flags in the shape `checks/surface.schema.json` defines, and lint and diff the copy; label those results `planned`. Then run the depth file's shell block for every touched MUST row that no script decides. Watch each probe fail once on an argv it must reject (for ARGS-VAL-01, `--SW=maybe`) before you trust its pass. Done when every touched MUST row has a pass, a finding, or a `did not run:` entry with its reason."
- (d) Procedure step 5: replace "(a surface finding's path is `tool command path --flag`)" with "(a surface finding's path is `tool command path --flag`; an exemption `pointer` may copy it as printed)", and replace "Done when the two summary lines are the last two lines." with "Each script prints its own `ran:` and `did not run:` lines: merge them into one pair, naming the script before each entry. Done when that pair is the last two lines."
- (e) "Before you start", the `BIN` bullet becomes: "`BIN` is the absolute path of the binary under test, at a version you name (an installed release and a dev build differ); pass that version to `surface_dump.py` as `--tool-version \"$VERSION\"`. `TOOL` is its `[[tool]] name` in `vocabulary.toml`, `SUB` one command path word, `SCRIPT` a Python argparse source file. Each depth file defines the rest of its variables."
- (f) "Before you start", add two bullets after the probe-environment bullet: "When `python3` on `PATH` is a version-manager shim, the empty `HOME` of a probe breaks it: resolve a real interpreter first (`command -v python3`, or `/usr/bin/python3`) and use that path." and "A project file you do not have yet: leave its flag out, and the rows that need it print under `did not run:`; passing a missing path exits 2. A file holding only `schema_version = 1` is valid, so start `ledger.toml`, `retirements.toml` and `exemptions.toml` that way. Run `schema_lint.py` only when the change touches a config schema listed in `contract.toml`; otherwise report `did not run: schema_lint.py (no config schema)`."
- (g) Files table, the `vocabulary.toml` "Start it from" cell: append "; set `owned = true` for every tool your repository builds, even before it has a parser-model exporter (the help walk then draws one FAM-GATE-01 SHOULD finding, the honest record), and `owned = false` only for a tool you do not build". The `retirements.toml` cell becomes "`schema_version = 1` and one `[[retirement]]` row per spelling; `old` and `new` are the spelling after the tool name (`package upload`, or `config registry add --url` for a flag)".
- (h) Deterministic checks block: the two dump lines and the lint line as in A22; the `schema_lint.py` line gains the trailing comment `# only when contract.toml lists a config schema`.
- (i) "Ask the owner", add a bullet: "Whether a new flag gets an env var and a config key. If it does, SEAM-01 names them."

**A36. `$CLAUDE_CONFIG_DIR` unset gives `/skills/...`** (NIT, a command that fails as written on a global install). Source: review-gates P5. Files: `value-grammar.md`, `command-shape.md`, `surface-evolution.md`, `flag-env-config.md`, `family-vocabulary.md`, `cli-arguments/SKILL.md`. Change: every `$CLAUDE_CONFIG_DIR/skills/cli-json-reference/checks` becomes `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/cli-json-reference/checks`.

## Group json

Owner: `skills/cli-json-reference/naming-and-encoding.md`, `document-shape.md`, `versioning.md`, `json-schema.md`, `skills/json-documents/SKILL.md`, `docs/json-documents.md`.

**J1. JDOC-SHAPE-30 right recipe overrides `error()`, a PY-CLI-05 finding** (BLOCK). Source: review-json 2.1. File: `document-shape.md:192-197`. Change: verbatim from review-json 2.1, Replacement column (the `redirect_stderr` block and its caption).

**J2. Declaration key order and "never `sort_keys=True`" against PY-MODEL-06** (BLOCK). Source: review-json 2.3. File: `document-shape.md:92`, `:94`. Change: the two additions to JDOC-SHAPE-18 and JDOC-SHAPE-35 verbatim from review-json 2.3. The PY-MODEL-06 carve-out is DEFERRED (D-list): the shipped Python file is outside this program, and the `key_order = "sorted"` route closes the contradiction from this side.

**J3. A `[[pin]]` for the grandfathered marker silences JDOC-EVO-01 tool-wide** (BLOCK). Source: review-json 2.4. Files: `versioning.md:27`, `json-documents/SKILL.md:151`. Change: versioning.md:27 verbatim from review-json 2.4. SKILL.md:151, append to the paragraph: "A grandfathered marker spelling is recorded as versioning.md's JDOC-EVO-01 note says, never as a `[[pin]]`."

**J4. JDOC-EVO-02 against the `llm-portable` one-element enum** (BLOCK). Source: review-json 2.5; pairs with S17(a). File: `versioning.md:62`. Change: "A `borrowed` or `llm-portable` contract entry is skipped."

**J5. JDOC-NAME-15 grep calls a prescribed config value a finding** (BLOCK). Source: review-json 2.6. File: `naming-and-encoding.md:92`. Change: verbatim.

**J6. JDOC-NAME-16 verification after S17** (BLOCK). Source: review-json 2.7. File: `naming-and-encoding.md:56` (verification cell). Change: "Schema lint: no JDOC-NAME-16 line (bare numbers only in `[json].unitless_keys`; a `role = \"config\"` schema is skipped, its keys follow SEAM-03; keys ending `_version`, `_id`, `_number` or `_index`, and `pid`, are not quantities)."

**J7. Non-negotiable 18 drops the editor-schema exception** (BLOCK). Source: review-json 2.8. File: `json-documents/SKILL.md:72`. Change: verbatim.

**J8. `strict_loads` made a rule for every reader** (FIX). Source: review-json 2.9. File: `json-documents/SKILL.md:59`. Change: verbatim; add JDOC-EVO-24 to the SHOULD list at line 80.

**J9. `<none>` escape lost** (FIX, contradicts the same file). Source: review-json 2.10. File: `document-shape.md:17`. Change: verbatim.

**J10. Two different "Third-state" tests** (FIX). Source: review-json 2.11. Files: `document-shape.md:151`, `json-documents/SKILL.md:115`. Change: verbatim (rename to "Not-computed test", add its own index row).

**J11. Surrogate grep red on the row's own fix** (BLOCK). Source: review-json 3.1. File: `naming-and-encoding.md:123`, `:116`. Change: verbatim.

**J12. `enums_open` absent from the prose** (BLOCK). Source: review-json 3.2; pairs with S1. File: `versioning.md:76`. Change: the rule reads "... marked that enum `x-extensible-enum: true`, or `[json].enums_open` lists its pointer, ..." (verbatim from review-json 3.2).

**J13. Lock column depends on `class` and `reader`, which the diff ignores** (BLOCK). Source: review-json 3.3. File: `versioning.md:82`, `:74`, the Lock column first row. Change: verbatim from review-json 3.3 (the prose route: the diff reads `direction`; a class B file is `direction = "both"`; Lock column first row "BREAKING (the schema is closed, JSCH-08)"; JDOC-EVO-07 verification as given). Why: the script's behaviour is correct for the researched strict-reader case, and `reader` still decides open roots (FAM-GATE-14). The tolerant-reader case is decided by reader fixture `extra`, not by the diff.

**J14. Rust grep misses private and `Vec` fields** (FIX). Source: review-json 3.6. File: `naming-and-encoding.md:96-97`. Change: verbatim.

**J15. `expected-reasons.txt` records a field the validator does not print** (FIX, format that does not exist). Source: review-json 3.7. File: `json-schema.md:108`. Change: verbatim.

**J16. Relative `BIN` fails in cases mode** (FIX, command fails as written). Source: review-json 3.8. File: `json-documents/SKILL.md:36`. Change: verbatim.

**J17. File mode applies the marker rule to hand-written config, and TOML files are fed to a JSON reader** (FIX). Source: review-json 3.9, json-grim friction 5 and FP 7. File: `versioning.md:36`. Change: under the block add verbatim from review-json 3.9, then: "File mode reads JSON and JSON Lines only. A TOML lock or config is checked through its schema (`source_format = \"toml\"` in its `contract.toml` entry) and the block of its row, never passed to `json_sample_lint.py`."

**J18. Fidelity items** (FIX, each a stated fact that the research does not support or that drops an obligation). Source: review-json 1.1 to 1.6. Files and changes, each verbatim from review-json: 1.1 `naming-and-encoding.md:20` and `:83`; 1.2 `json-schema.md:56`; 1.3 `document-shape.md:119`; 1.4 `document-shape.md:49`; 1.5 `document-shape.md:92`; 1.6 `document-shape.md:94`.

**J19. Row-range headers disagree with the files** (FIX, IDs printed by scripts resolve to nothing). Source: review-json 4.1, 4.3, 4.4. Files: `naming-and-encoding.md:8`, `document-shape.md:8`, `versioning.md:8`. Change: verbatim from each item.

**J20. Default-and-unit question narrower than its depth test** (FIX). Source: review-json 6.1. File: `json-documents/SKILL.md:129`. Change: verbatim.

**J21. Binary-slot exception dropped** (FIX, an accepted FP returns as a MUST). Source: review-gates F1. File: `naming-and-encoding.md:52` (JDOC-NAME-06 rule cell). Change: verbatim from review-gates F1.

**J22. JDOC-NAME-01 exception for upstream names** (FIX NOW, FP on two real tools; pairs with S19). Source: json-grim FP 2, args-grim FP 7. File: `naming-and-encoding.md` (JDOC-NAME-01 rule cell). Change: append "An enum or `const` set whose values copy an external naming verbatim (theme names, locale tags, MIME types) keeps that spelling: record one `[[exemption]]` at the pointer the schema lint prints for the set, which covers every value in it."

**J23. json-documents SKILL.md: procedure gaps that stopped the runs** (FIX NOW). Source: json-grim friction 1, 2, 3, 4, 6, 7, 8, 9; json-ocx friction 1, 2, 4, 6; review-gates C9; depends on S12, S18, S21, S22. File: `skills/json-documents/SKILL.md`. Change:
- (a) Procedure step 1: append "A whole-tool audit with no change is the `cli-json-review` skill's job: load it instead."
- (b) "Before you start", add three bullets after the `BIN` bullet: "`TOOL` must equal the `[[tool]] name` and every `--tool` value; a mismatch makes the tool foreign and its hits notes." and "Before you lint samples, declare the tool's presence policy: open one captured document; if the tool writes `null` for an absent optional value, set `presence = \"null\"` in its `[[tool]]` row, otherwise keep the pinned `omit`. A wrong policy floods JDOC-SHAPE-06." and "A document with no schema: lint its captured samples in cases or file mode, report the schema rows and JDOC-EVO-16 as `did not run: (no schema)`, and propose the schema under Ask the owner with each output enum marked open or closed. A project file you do not have: leave its flag out, so its rows print under `did not run:`; passing a missing path exits 2. Run `schema_lint.py` and `schema_diff.py` only when `contract.toml` exists."
- (c) Files table: `contract.toml` cell becomes "write it by hand; list every schema the repository commits. Set `published = true` on a schema served at its `$id` (without it JSCH-02 and 03 print `did not run`), and `source_format = \"toml\"` on the schema of a TOML file". `cases.toml` cell becomes "per JSON-emitting command: `success` and `usage` always, `not_found` when it takes a required operand, `empty` when it takes none; `argv` is the list after the binary, `cwd` a prepared fixture directory relative to `cases.toml`; the case runner passes the caller's environment through". `baseline/` cell becomes "the release tag's `contract.toml` and the schemas at the paths it lists, unchanged, plus `RELEASE` (block Rotation in `cli-json-reference/checks.md`); a schema added since that tag has no baseline entry and prints `info: ... new since the baseline`".
- (d) Deterministic checks block: append `# only when contract.toml exists` to the two schema lines.
- (e) `$CLAUDE_CONFIG_DIR` at line 35 as A36.

**J24. docs/json-documents.md overclaims** (NIT, false facts). Source: review-json 4.6, 4.7. File: `docs/json-documents.md:47-49`, `:27`. Change: verbatim from each item.

**J25. `$CLAUDE_CONFIG_DIR` default** (NIT, command fails as written). Source: review-gates P5. File: `document-shape.md` (the one occurrence). Change: as A36.

## Group wiring

Owner: `skills/cli-json-reference/checks.md`, `skills/cli-json-reference/SKILL.md`, `skills/cli-json-review/`, the other docs pages (`docs/cli-json-review.md`, `docs/cli-json-reference.md`, `docs/ux-essentials.md`, `docs/ux-agent-interfaces.md`), the bundle, `publish.toml`, and the shipped files this branch edited outside the four skills (`ux-agent-interfaces/checks/json_output_check.py` and its fixtures, `ux-agent-interfaces/references/machine-output.md`, `ux-agent-interfaces/SKILL.md`, `rust-`, `go-` and `swift-quality-reference/cli-contract.md`, `ux-cli/SKILL.md`).

**W1. `json_output_check.py` rejects `command: ""` and cites a rule that does not say it** (BLOCK). Source: review-gates C1. Files: `ux-agent-interfaces/checks/json_output_check.py:123`, `ux-agent-interfaces/references/machine-output.md:38`, the UX-AGENT-09 rule cell. Change: verbatim from review-gates C1 (code, message, machine-output.md:38, UX-AGENT-09 (g)). Fixture: add a usage-error document with `"command": ""` to the script's planted passes; its self-test stays green.

**W2. CI block help-walks an owned tool and goes red on the template default** (BLOCK). Source: review-gates C4. File: `checks.md:174`. Change: verbatim from review-gates C4. Also, in checks.md "Fidelity" after "Every dump-reading run prints one fidelity line per dump, first.", insert: "Set `owned = true` for a tool your repository builds even before it has an exporter: the help walk then draws one FAM-GATE-01 SHOULD finding, which is the honest record; `owned = false` is only for a tool you do not build."

**W3. FAM-GATE-12 block: inverted exit, red before the first release, rc tags** (BLOCK, three items). Source: review-gates V1, V2, V6. File: `checks.md:109-114`. Change: replace lines 109 to 114 with the "V1 replacement block" of review-gates.md verbatim, and change "Run the FAM-GATE-12 block as its own step." (line 168) to "Run the FAM-GATE-12 block as its own step: `sh fam-gate-12.sh | tee out; test ! -s out`."

**W4. FAM-GATE-23 abbreviation probe cannot go red** (BLOCK). Source: review-gates V3. File: `checks.md:116-119`. Change: verbatim from review-gates V3.

**W5. FAM-GATE-18 grep red on every adopter that commits the skill** (BLOCK). Source: review-gates V4. File: `checks.md:90`. Change: verbatim.

**W6. Fleet names in shipped files** (BLOCK for P1; P2 is a fleet leak in a file this branch edited). Source: review-gates P1, P2. Files: `swift-quality-reference/cli-contract.md:215`, `rust-quality-reference/cli-contract.md:3-4`. Change: verbatim from each.

**W7. Dual-emit migration called additive** (FIX, contradicts JDOC-SHAPE-25 and JDOC-EVO-05). Source: review-gates C5. Files: `ux-agent-interfaces/references/machine-output.md:190`, `rust-quality-reference/cli-contract.md:137` (CLI-04), `go-quality-reference/cli-contract.md:209`. Change: verbatim; apply the CLI-04 sentence to the Go paragraph too.

**W8. cli-json-review: three index statements below their depth rows** (FIX). Source: review-gates C7, C8, C11. File: `cli-json-review/SKILL.md:173`, `:180`, `:165`. Change: verbatim from each.

**W9. docs/ux-agent-interfaces.md lists decided items as open** (FIX, stale). Source: review-gates C10. File: `docs/ux-agent-interfaces.md:49-53`. Change: verbatim.

**W10. "The skills carry no rules of their own"** (FIX, false). Source: review-gates C12. File: `docs/ux-essentials.md:36`. Change: verbatim.

**W11. Swift contract still says `text` mode** (FIX, two names for one value). Source: review-gates C13. File: `swift-quality-reference/cli-contract.md:79, 143, 181, 215, 283`. Change: verbatim.

**W12. Red demo dies under `set -e` and checks no G02 line** (FIX, command fails as written). Source: review-gates V7. File: `checks.md:197-202`. Change: verbatim.

**W13. Size check reads 0 with no `origin/HEAD`, and has no binary-only branch** (FIX, a refusal that never fires). Source: review-gates V8, review-family friction 1. File: `cli-json-review/SKILL.md:52`. Change: the block verbatim from review-gates V8, then add under it: "A target with no diff (an installed binary) writes `size: n/a` and takes the help walk's `capped` as its only limit."

**W14. Missing project files exit 2, while the skill promises `did not run`** (FIX, every command fails as written on a first run). Source: review-gates V9, review-family friction 2 and 6, args-ocx friction 5, args-python friction 1 and 8, json-ocx friction 1. Files: `cli-json-review/SKILL.md:33`, `checks.md` "Reading a result". Change: cli-json-review/SKILL.md:33, the last sentence becomes: "A project file the target does not have is an input gap, never a pass: leave its flag out, and the script lists the rows that need it under `did not run:` with the file name; passing a missing path exits 2. You may write `cases.toml`, `contract.toml` and a draft `vocabulary.toml` in the scratch directory to run the scripts, and list each under Needs the owner. Never write `exemptions.toml`, `ledger.toml` or `baseline/`." checks.md "ran and did not run" bullet: insert after its first sentence: "Leave out the flag of a file the project does not have: its rows then print under `did not run:` with the file name. Passing a missing path exits 2. A file holding only `schema_version = 1` is valid."

**W15. CI block never regenerates the schemas it compares** (FIX, cannot go red). Source: review-gates V10. File: `checks.md:176`. Change: verbatim.

**W16. `unverified: reading heuristic FAM-GATE-31/35` is printed by no script** (FIX, dishonest cell). Source: review-gates V11. File: `checks.md:95`, `:96`. Change: verbatim.

**W17. Retired-number lists and the verdicts line** (FIX, false statements). Source: review-gates D1, D2; depends on S3. File: `checks.md:8`, `:27`, `:209`. Change: lines 8 and 27 verbatim from D1. Line 209: replace "The surface diff always prints `undecidable=0` because an unreadable field goes to `did not run`, and it puts the rule ID before `document=`." with the D2 replacement verbatim.

**W18. Exemption pointer comment** (FIX; depends on S30). Source: review-gates D3. File: `checks.md:149`. Change: the comment becomes `# the finding's location as printed, with or without the leading tool name: "<command path>[ <flag>]", or "FILE#/pointer", or the bare RFC 6901 pointer`.

**W19. FAM-GATE-08 row and the cases comment** (FIX; depends on S12). Source: review-gates C9. File: `checks.md:83`, `:35`, `:52`. Change: FAM-GATE-08 rule cell: "Gate every JSON-emitting leaf on the cases its operands allow in `cases.toml`: `success` and `usage` always, `not_found` for a leaf with a required operand, `empty` for a leaf with none (JDOC-SHAPE-12), and run them with `--surface`, so a leaf without its cases and a case naming a removed command both fail. On a dump without `output_mode` the missing-case half prints one `info:` line and `did not run: FAM-GATE-08 (field output_mode lost)`." Line 35 Holds cell: "The cases each JSON-emitting leaf needs, block below". Line 52 comment: `# cases.toml: one [[case]] per type (success and usage always; not_found with a required operand; empty without one); cwd and timeout are optional`.

**W20. checks.md text that the script changes alter** (FIX; depends on S3, S7, S10, S21, S24, S25, S26). File: `checks.md`. Change:
- Line 67 (`surface_lint.py` Decides): after "ARGS-VAL-01 to 06, 08," keep the list, and append to the cell: "ARGS-VAL-08 and 20 and ARGS-CMD-11 print as `info:` notes only. FAM-VOC-04b \"no short row\" and ARGS-CMD-02 print one finding per letter or name with the command count."
- Line 71 (`schema_diff.py` Decides): remove `15` from "FAM-GATE-02, 14, 15, 16, 17, 21".
- Line 133 (Fidelity paragraph): replace "`version=-` means the dump has no `tool_version`; a help walk never reads one, so ARGS-EVO-09 and 10 print `did not run`." with "`version=-` means the dump has no `tool_version`. A help walk and the AST route never read one: pass `--tool-version X.Y.Z` to `surface_dump.py`, or ARGS-EVO-09 and 10 print `did not run`."
- Ledger block (after line 159): add the commented lines `# rule = "doc" with pointer = "*" acknowledges every D01 of the document;` and `# "*" with any other rule exits 2`.
- Line 39 contract comment: after "published," insert nothing; append a third comment line `# Without published, JSCH-02 and 03 print did not run. source_format = "toml" skips the JSON-only rows (JDOC-SHAPE-08).`
- Line 207 input words: append "`reading heuristic`, and a reason with two halves (`field config_key lost; the [env:] half ran`)".
- Line 209: "`info:` never gates." stays; append: "`info: DOCUMENT is new since the baseline` marks a schema the baseline does not list; it is additive."

**W21. cli-json-review procedure gaps** (FIX NOW, friction from review-family). Source: review-family friction 3, 5, 14 and FP table. File: `cli-json-review/SKILL.md`. Change:
- Step 2 block: the dump line becomes `python3 -I "$CHECKS"/surface_dump.py --extractor help --tool "$TOOL" --tool-version "$VERSION" --vocabulary vocabulary.toml --retirements retirements.toml -o "$TOOL".json -- "$BIN"`, and every later `surface.json` in the block becomes `"$TOOL".json`. "Before you start", the `BIN` bullet: append "`VERSION` is the X.Y.Z you ran."
- Step 4.2: replace `a.json b.json c.json` with `"$TOOL_A".json "$TOOL_B".json`, written as "one `\"$TOOL\".json` per tool, all in one call".
- Step 5: insert after item 4: "5. **Extractor limit.** A finding that rests on a field the fidelity line lists under `lost=` or `suspect` (a value type the registry guessed, an env name read from help prose, a leaf whose output mode is unknown) goes to Needs human review with that reason, never to Findings." Renumber the following items.
- Step 4.1: append "Set `owned = true` for every tool the family builds, even with no exporter; the resulting FAM-GATE-01 SHOULD finding is reported, not worked around."

**W22. Shim interpreters** (FIX NOW, stopped two runs). Source: args-python friction 7, json-ocx friction 7. File: `checks.md` Variables paragraph (line 27). Change: after "Run every script as `python3 -I \"$CHECKS\"/NAME.py`." insert "When `python3` on `PATH` is a version-manager shim, use a real interpreter path: the probes and the help walk run with an empty `HOME`, which breaks a shim."

**W23. `$CLAUDE_CONFIG_DIR` default** (NIT, a command that fails as written on a global install). Source: review-gates P5. Files: `checks.md:27`, `cli-json-reference/SKILL.md:30`, `cli-json-review/SKILL.md:29`. Change: as A36.

## Deferred

Recorded for the 0.1.0 release notes. Each is outside the policy's FIX NOW set.

New failure classes (for a future program):
1. Prefix abbreviation on argparse tools (args-python Miss 1): the AST dump does not record `allow_abbrev`, and UX-CLI-11 has no surface row. 58 of 59 argparse scripts in the catalog accept `--self` for `--self-test`.
2. One short letter with two meanings inside one tool (args-ocx Miss 2, `-g`): FAM-VOC-02 is keyed by long name, FAM-VOC-04b by registry row. UX-CLI-12 owns the rule.
3. Global flag position drift across a family (review-family Miss 4): UX-CLI-12 owns it; no cross-tool row.
4. Enum-set drift for one concept across commands (args-grim Miss 7, `--kind` 3 values against `KIND` 7).
5. Empty list elements (`--client a,,b`) accepted silently (args-grim Miss 8).
6. TOML documents: the marker check for a TOML lock (`lock_version`), and the bump rule when the marker is not `schema_version` (json-grim Misses 1 and 2).
7. Multi-root bundle schemas and a schema that is both authored and written: no named `class` (json-ocx friction 3).
8. `$id` equal to the served path (json-ocx Miss 2).
9. Machine-local absolute paths in emitted documents (JDOC-NAME-25 stays registry-only; json-grim Miss 5, json-ocx Miss 4).
10. Error `kind` whose meaning is wrong (offline reported as `permission_denied`; json-ocx Miss 5).
11. Rust `SIGPIPE` panic on `| head` (args-ocx Miss 1): belongs to the language CLI rows.
12. A probe-sampling rule for ARGS-VAL-01 over 100+ switches (review-family friction 12).
13. A retrofit mode that records a baseline of pre-existing findings (json-grim friction 11).

Misses in existing classes: no new check. SEAM-05 and SEAM-06 env values (grim, ocx), SEAM-20 `--json`, JDOC-SHAPE-29 usage document, ARGS-VAL-22 `--` in Usage, ARGS-EVO-06 hidden aliases, JDOC-EVO-23 wrong remedy text, and the strict-reader messages are all probe or fixture rows that the probes found as designed.

Harden open items: npm (no command-list profile), git nested verbs printed as `or:` usage lines, shims under an empty `HOME` (the error names the real binary), `--help-flag -h` rejected by argparse (write `--help-flag=-h`; not in `--help`), and gh `--all[=true|false]` read as a valued flag under `generic`.

Kept as real findings, no change: JSCH-11 `format: uint*` (75 lines, one generator setting), JDOC-NAME-06 untagged unions (45), the FAM-VOC-04b reserved-letter half, FAM-VOC-03 `--threads` against `--jobs` and `--out` (the exemption route works), ARGS-CMD-06 verb synonyms (the `local_verbs` route works, an owner decision), ARGS-CMD-12 (under 20, SHOULD), JDOC-NAME-12 nanosecond timestamps, JDOC-SHAPE-09 on a `both` metadata schema (a contract-direction choice), and B05 null-arm removal on output (depends on the declared direction).

Cross-skill: the PY-MODEL-06 carve-out for a cross-language digest (review-json 2.3). The JSON side is consistent after J2.

Cosmetic friction and NITs: the `info:` cap has no "show all" flag (args-python friction 9); `rows_dropped` does not name the dropped rows (review-family Miss 5); tool-specific setup exits (79, 78) in probe fixtures (args-grim friction 14); a report-format example for `script` evidence (review-family friction 11); review-arguments 3.13, 3.14, 4.2, 4.3, 5.4, 5.5, 6.1, 6.2, 6.3; review-gates F3, F4, C14, C15, D4 to D8, P6 to P8, A1, A2; review-json 1.7, 3.10, 4.5, 6.2, 6.3.

Owner decision carried open: ARGS-CMD-25 ships at MUST, while convergence left "MUST or SHOULD until round 3" open (review-arguments 4.5). This plan ships it unchanged. Record the owner's answer before 0.2.0.

## Validation verdict

Fit to publish at 0.1.0 once the FIX NOW set lands and four checks hold: (1) every script's `--self-test` is green with the new cases, (2) `check-artifacts.py` and `grim build` are clean, (3) the help-walk dumps of the two real CLIs from args-grim and args-ocx, re-linted with a registry that has their `[[tool]]` rows, show no FAM-GATE-08, SEAM-01 prose or ARGS-CMD-03 flood and keep every true finding listed in those reports, and (4) the json-grim `schema_diff` pair (lock v0.16.0 against v0.17.1) still prints its three BREAKING lines. Nothing in the reports was a crash beyond S1. No run took more than 10 s. The rule content held up: every true finding the runs reported traces to a shipped row, and each skill produced a defensible design. The failures were in the wiring, the defaults and the help-walk fidelity.

What an adopter should know:
- A help-walk dump decides a fraction of the argument rules. Every MUST row that needs a value type, an arity, a hidden flag or a constraint edge prints `did not run` until the tool exports its parser model. Treat `did not run` as work to do, never as a pass.
- The highest-value defects in validation (invalid env values that fall through, empty stdout on a usage error, a missing name answered with `[]` and exit 0) came from the probe blocks and the `cases.toml` run, not from the static lints. Run the probes for every touched MUST row.
- Start each project file as `schema_version = 1` and leave out the flag of a file you do not have. Declare `owned`, the presence policy and `--tool-version` before the first lint.
- Prefix abbreviation, short letters reused within one tool, and TOML document markers are not checked in 0.1.0.
