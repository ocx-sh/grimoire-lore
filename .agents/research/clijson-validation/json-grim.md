---
title: json-documents validation on the grim CLI JSON (add last_checked and a status enum value, keep the lock compatible)
agent: adopter agent, json-documents skill only
model: claude-sonnet-5-5
date: 2026-12-11
target: grim 0.16.0 (installed binary), lock schema baseline = git tag v0.16.0 of grimoire-rs/grimoire, comparison release v0.17.1
---

Work dir: `/tmp/claude-1000/s/645331188365/scratchpad/validate/json-grim/` (`repo/` holds vocabulary, contract, cases, exemptions, ledger, baseline, samples and every `*.out`; `out/` holds the raw captures; `proj`, `proj2`, `proj3` are the temp projects). `grimoire.lock` in the catalog repo is unchanged (`git status` clean for it).

## Steps

Every script run took under 0.2 s. No crash.

1. Read `skills/json-documents/SKILL.md`, then `cli-json-reference/checks.md`, the rows JDOC-EVO-01/05/06/07/13/14/16/17/20/29, JDOC-NAME-01/06/12/13, JSCH-01/02/03/08/09/10/22 and the document-class table of `versioning.md`. `--help` of the three scripts.
2. Classify (Procedure 1): the change touches a new key (`last_checked`, an instant), a new output enum value (status `state`), and a lock-file reader. Rows: JDOC-NAME-12/13, JDOC-EVO-16, JDOC-EVO-05/07/23/31, JSCH-08.
3. Captured documents (all `HOME=$W/home`, offline, read only, in temp dirs): `grim context --format json`, `grim status --format json` (empty project), `grim config list`, `grim lock`, `grim search foo --offline`, `grim describe nosuch/none --offline` (exit 81), `grim fetch nosuch --offline` (exit 81), `grim status --offline` on a copy of the grimoire repo's grimoire.toml and grimoire.lock (15 items, 12.8 KB), `grim context --offline` there, `grim config list` there, `grim lock --offline` there, `grim status` against a lock with `lock_version = 99` (exit 78). 12 non-empty documents under `repo/samples/`. `grim status --bogus --format json` exits 64 with 0 bytes on stdout.
4. Schemas: `grim schema --kind config|publish|lock|mcp|hook|settings` all exit 0 (13 KB lock, 29 KB config, 23 KB publish). My first attempt used the file names (`--kind grimoire.toml`), exit 64: my guess, the `--help` lists the kinds.
5. Baseline: `git show v0.16.0:src/lock/testdata/lock.schema.json`; verified equal (parsed JSON) to the 0.16.0 binary's `schema --kind lock`. Only the lock schema (and hook, settings, mod) is committed in git history. config and publish have no committed baseline. There is no schema at all for the status report or any other stdout document.
6. `schema_lint.py --contract contract.toml --vocabulary vocabulary.toml` over lock, config, publish: exit 1, 42 lines (see Floods and False positives).
7. `schema_diff.py` baseline v0.16.0 vs the 0.16.0 binary: exit 0, clean. Baseline v0.16.0 vs the v0.17.1 lock schema (a real release pair): exit 1, three findings (below).
8. `json_sample_lint.py --tool grim ... samples/*.json`: exit 1, 152 lines. Cases mode with `cases.toml` (status: success, empty, not_found, usage) and `-- grim`: exit 1.
9. Self-tests of the three scripts: 83, 57 and 62 cases pass. `uvx check-jsonschema==0.40.0 --check-metaschema` on the lock schema: ok.

### Design produced (the task)

- `last_checked`: the skill pins `_at` for instants, so `last_checked` is wrong. Spell it `last_checked_at`, `type: string, format: date-time`, RFC 3339 UTC ending `Z`, whole seconds (JDOC-NAME-12, 13). Grim's presence is `null` tool-wide (see Friction 8), so emit `"last_checked_at": null` offline, not an omitted key (JDOC-SHAPE-06 under the declared policy).
- Do not put `last_checked_at` in `grimoire.lock`. Measured: grim 0.16.0 reads the lock with a strict reader. An extra top-level table (`[zz_future]`) exits 78 "the lock cannot be read; restore it from git"; an extra key in `[metadata]` exits 78 "this lock needs a newer grim; upgrade grim". Per the class B row of the diff table, an added optional member is BREAKING for a strict lock reader. So any lock change must bump `lock_version` (the marker) from 1 to 2, or the field goes in a non-lock place (status output only, which is class C and additive).
- Status enum value: the new `state` value is additive only if the baseline marked the enum `x-extensible-enum: true` (JDOC-EVO-16). There is no schema for the status report, so there is no baseline to carry the flag. Design: add the status document to a `contract.toml` with `class = "output"`, mark `state` `x-extensible-enum: true` in this release, and treat the new value as a bump of the status marker (which does not exist yet, so the first marked release starts it at `schema_version: 1`, JDOC-EVO-09). Ask the owner (Ask-the-owner list) before marking the enum open.
- Version decision: status report: add `schema_version: 1` now (all 12 samples lack it), the new enum value rides that same first-marker release. Lock: keep `lock_version = 1` only if no lock member is added; the skill's rule 13 names `schema_version`, so renaming `lock_version` is a separate owner decision.
- Schema edit: for the lock none. For the status output: new `last_checked_at` optional string date-time; `state` enum gains the new value with `x-extensible-enum: true`.

## Friction

1. The skill never says what to do when the tool has no schema for the document you are changing. grim has no `schema` kind for status (or any stdout report). The procedure's check steps all assume a schema in `contract.toml`. I had to work from samples only, and the enum rule (JDOC-EVO-16) cannot be checked at all.
2. `contract.toml` key `published` is listed only in a code comment ("Optional per entry: ... published"). Without it JSCH-02 and JSCH-03 are silently absent from `ran:`, and `did not run: none` is printed. The finding for the lock schema's `$id` appeared only after I guessed `published = true`. Neither the SKILL nor checks.md states that omitting it skips `$id` checks.
3. Baseline layout is under-specified: the schemas must keep the relative paths of `contract.toml`, and `baseline/contract.toml` must exist (exit 2 "cannot read" otherwise). The SKILL table says "the schemas and contract.toml" but no example tree.
4. The baseline for a document that has no entry in the baseline (config, publish here) is silent: no "new root" verdict, no `info:`. I cannot tell whether it counts as additive (the table says "Add a root: additive") or was skipped.
5. The SKILL's file-mode example (`out.json stream.jsonl`) and versioning.md's `mytool.lock.json` assume a JSON lock. A TOML lock (`grimoire.lock`) gives JDOC-SHAPE-01 "syntax: Expecting value" and JDOC-SHAPE-17 findings, which are noise. Rule 13 says lock files are in scope, but no script reads a TOML lock for the marker (see Misses).
6. `cases.toml` demands a `not_found` case for every command. `status` names no entity, so there is no honest not_found input. The skill does not say a command with no operand may omit it or what the run treats as one. I used `--config nosuch.toml`.
7. SKILL step 4 lists the `--cases` command with `-- "$BIN"` but the cases need working directories prepared (a real project with a lock for `success`, an empty one for `empty`). Nothing says how to build them; `cwd` is only in the checks.md block.
8. The template `vocabulary.toml` default is `[json.presence] policy = "omit"` plus a commented `# presence = "null"` tool override. The SKILL does not tell the adopter to determine the tool's actual policy first. I ran with `omit` and got 86 findings, then discovered the override in the template. The Procedure should have a step "declare the presence policy before running the sample lint".
9. The template ships `family = "example-family"`, `name = "mytool"`, `env_prefix = "MYTOOL"`; the SKILL says "edit the [[tool]] rows" but not that `name` must equal the `--tool` value. I used sed.
10. Pointer format for exemptions: checks.md says "exactly as the finding prints it: <command path> or its RFC 6901 pointer". Schema findings print `file.json#/...` but the match key is the pointer without the file (`/$defs/TuiTheme/...`). Only the `exempt:` echo shows it. I used a `[[pin]]`, which worked at once; per-pointer exemption format for schemas is not shown.
11. "Done" condition for Procedure step 4 ("each script exits 0, or you hold its findings") never terminates when the findings are legitimate pre-existing defects of a tool whose maintainer did not adopt the family. No instruction on a retrofit mode (record a baseline of findings).
12. `--vocabulary` is accepted by `schema_diff.py` but nothing in the SKILL says what it is used for there.

## False positives

1. FAM-VOC-03 on key `pinned` (28 hits in samples, 3 in schemas, all rows of status, lock, why). `vocabulary.toml` template forbids `^pinned$` and `_hash$`. In grim `pinned` holds a full reference plus digest (`ghcr.io/x/y@sha256:...`), not a bare digest, so it is not the digest key the rule targets. `declaration_hash` is a hash of the declaration set, not an artifact digest. A grim maintainer would reject both. The skill gives a working way to record it: edit `forbidden` in vocabulary.toml, or a `[[pin]]` with a decision file (I tested `[[pin]]` for JDOC-NAME-01 and it worked, printing `exempt:` lines). FAM-VOC-03 is not on the never-exemptible list, so this works; I did not test the FAM-VOC-03 pin itself.
2. JDOC-NAME-01 on the nine `TuiTheme` const values (`catppuccin-mocha`, `tokyo-night`, ...). They are user-typed names of third-party themes in `grimoire.toml`. The rule is about discriminators and output enums; a maintainer would call this an input value mirroring an external naming. Exemption worked: one `[[pin]]` with a decision file, 9 `exempt:` lines, no stale finding. It is coarse (pin scope is tool-wide, covers every future kebab enum in all schemas).
3. JDOC-NAME-16 on `lock_version`, `declaration_hash_version`, `expand_levels`, `search_min_relevance`, `owner_id`. Versions and levels are unitless counters; `schema_version` is in the default `unitless_keys`, other markers are not. Fixable via `[json].unitless_keys` (I did not apply it). SHOULD only.
4. JSCH-11 on `format: uint8|uint32|uint64`. Real by the rule, but generator output (schemars) from every Rust CLI; a maintainer would call it noise.
5. JDOC-SHAPE-08 x10 on lock arrays `skill`, `rule`, ... "must be required and not nullable". The lock is TOML; the arrays are written as `skill = []` in the file, absent keys cannot occur. The rule targets JSON emitters (Go nil slice). TOML-source schemas should not get it. No documented exemption for a class.
6. JDOC-SHAPE-06 x86 under the default `omit` policy. Grim is consistent `null`-policy. Fixed by `presence = "null"` in vocabulary (worked, count to 0) but only after discovery (Friction 8).
7. JDOC-SHAPE-01/17 on the TOML `grimoire.lock` in file mode (Friction 5).
8. JDOC-NAME-31 `pinned` has types string, null (p2_status). By the rule (a key one type) valid, but under the `null` policy `null` is the documented absent value. The rule does not appear to account for the declared presence policy. A maintainer: "that is the null policy".
9. FAM-GATE-14 hits for schema files I left in `schemas/` (`grimoire.lock.schema.json` etc., 0 bytes from my failed commands) were my mess, not the skill; it did correctly refuse unlisted schema files.

## Floods

- JDOC-SHAPE-06: 86 findings on 12 samples under `omit` (grim emits null for every optional key). Examples: `samples/context.json#/lock_error`, `samples/context.json#/registries/0/alias`, `samples/p2_config.json#/items/0/default`. Judgment: real against `omit`, but the tool's policy is `null`; with the override it is 0. Not a defect once declared.
- FAM-VOC-03: 28 in samples (25 of them one key repeated across items of one document). Examples: `samples/p2_status.json#/items/0/pinned`, `.../items/7/pinned`, `samples/p2_lock_kind_check.json#/items/12/pinned`. Judgment: one decision, repeated per array element; false positive (above). The report does not de-duplicate per distinct key path; the output of 28 lines for 1 fact is the flood.
- No schema rule exceeded 20.

## Misses

1. The lock marker. grim's lock holds `lock_version = 1`; the skill's MUST row 13 and JDOC-EVO-01 say lock and state files use `schema_version`. No script flags `lock_version` anywhere: schema_lint has no marker-name rule for a TOML schema, and json_sample_lint cannot read TOML. Real defect by the skill's own row; nothing caught it.
2. JDOC-EVO-05 (bump the marker on a BREAKING change) did not fire on the 0.16.0 to 0.17.1 diff even though schema_diff reported BREAKING and `lock_version` stayed 1 (verified: 0.16.0 refuses the 0.17.1 additions with exit 78). Because the marker is not named `schema_version`, the bump rule had nothing to compare. The only MUST in that run was JDOC-EVO-16 (a new enum arm).
3. Strict reader versus tolerance: the reader behaviour (rows JDOC-EVO-14, 20, 23) are fixtures the adopter must write; the skill says "run from shell blocks and reader fixtures". I ran my own probes (extra table, extra key, `lock_version = 99`). The skill gave the expected exit 78 for class B, grim matched it for these (exit 78). A script cannot find that grim's extra-table error message ("the lock cannot be read; restore it from git") does not say upgrade, while the extra-metadata-key one does. JDOC-EVO-23 asks for "written by TOOL VERSION; upgrade TOOL" on a newer marker; grim does it for marker 99 and for an unknown metadata key, not for an unknown top-level table (that message tells the user to restore from git, wrong remedy for a newer lock).
4. Error document: not a miss of a check (many findings) but check `code: "offline-blocked"` kebab-case: JDOC-NAME-01 only covers schemas; sample lint has no case rule (FAM-GATE-10 deliberately). The kebab value of `error.code` is flagged only indirectly via JDOC-SHAPE-25 ("error has 'code'"), not as a spelling problem.
5. Absolute machine-local paths in `context` (`workspace`, `config_path`, `lock_path`, `state_path`, `grim_home`): JDOC-NAME-25 `did not run (registry)` and it is a judgment test (Portability). No finding. Real defect: the document cannot be cached or shared.
6. `schema_diff` verdict line reads `direction=input safe=3` and `direction=output breaking=3` for the same three changes of a `both` lock document. The rows are right (strict input tolerates additions, output reading is closed), but the per-direction verdicts do not tell the reader which one applies to a lock (class B reads its own output). No finding says "a lock with strict reader refuses this".
7. Status report `checked: false` plus `state: missing` for 13 of 15 items offline: a report that says "missing" for an offline unknown (Empty-versus-failed, JDOC-SHAPE-13). Judgment test only; no finding.
8. A version mismatch: a lock written by 0.17.1 with `lock_version = 1` (`generated_by = "grim 0.17.1"`) is read by 0.16.0 without complaint when nothing new is in it. Not checked by anything.

## True findings

1. Grim 0.17.0 added a top-level `[[mod]]` table, a `clients` member and a `mod` arm in `ArtifactKind` to the lock schema without changing `lock_version = 1`. The strict lock reader of 0.16.0 refuses any such file with exit 78. `schema_diff.py` (baseline v0.16.0 tag) reports B10 and B10 and B09 BREAKING. Failure scenario: a repository's CI runs grim 0.17.1 and commits the new lock; a developer on 0.16.0 gets exit 78 on every command. Same trap awaits the task's `last_checked_at` if it is written into the lock.
2. No document of grim carries `schema_version`: 12 of 12 samples (JDOC-EVO-01 MUST). A consumer cannot tell the status document's shape version, so adding `last_checked_at` and a status enum value has nothing to bump. First step of the design is to add the marker.
3. Error document is `{error: {code, exit, message}}`: no `schema_version`, `command`, `exit_code`, `kind`, `retryable`, `context` (JDOC-SHAPE-25 MUST, 6 findings per error sample), and `code` is kebab-case (`offline-blocked`). Scenario: an agent matching `error.kind` or `exit_code` finds neither key.
4. `grim status --bogus --format json` (a usage error) exits 64 with 0 bytes on stdout (JDOC-SHAPE-29 MUST, caught by cases mode). An agent running `grim ... --format json | jq` gets a parse error, not an error document.
5. The new status `state` value is a breaking change in the skill's accounting: there is no schema, no `x-extensible-enum`, and consumers have 2 states in the real sample (`installed`, `missing`). A consumer with an exhaustive match on those two crashes on the new value. The design must either bump the marker or mark the enum open before the value ships. Also, `context` emits absolute machine-local paths (Misses 5) and `search` reports `"alias": null`/`"error": null` for every source: null policy in a document class with `omit` default.

## Crashes

None. Longest run 0.12 s (`json_sample_lint.py` in cases mode, four process spawns). No traceback.

## Verdict: could an agent with only this skill finish the task? partly

The scripts ran first time on real files, never crashed, and the decision table (class B lock: added optional member is BREAKING with a strict reader) gave the right answer, verified against the binary. What blocked a clean finish: (a) the skill has no path for a tool whose report has no schema (grim status), so the enum rule cannot be run, (b) three hidden contract keys and defaults (`published`, `presence`, baseline layout) that I found by trial, (c) the TOML lock is in scope of MUST row 13 but unchecked and mis-linted as JSON, (d) the `pinned` and per-element flood needed a `[[pin]]` decision I had to invent. An agent without the grim source could produce a defensible design (`last_checked_at`, keep it out of the lock, first marker for status, open enum with owner approval) but only by combining the table with its own probes.
