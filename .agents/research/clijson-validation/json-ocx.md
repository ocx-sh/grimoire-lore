---
title: Validation run, json-documents skill against the ocx CLI JSON
agent: adopter-agent (sonnet), skill json-documents loaded cold
model: claude-sonnet-5-5
date: 2026-12-11
target: ocx 0.6.8 (commit 720f08a6, release channel); schemas from website/src/public/schemas (generated, gitignored) at HEAD; baseline from crates/ocx_schema/tests/golden/*.json at tag v0.6.4
---

Work dir: /tmp/claude-1000/s/645331188365/scratchpad/validate/json-ocx/ (samples/, schemas/, baseline/, contract.toml, cases.toml, vocabulary.toml, exemptions.toml, ledger.toml, lint.out, diff.out, cases.out).
CHECKS=/home/mherwig/dev/ocx-sh/grimoire-lore/skills/cli-json-reference/checks. grimoire.lock untouched.

## Steps

1. Read SKILL.md, checks.md (routed by "Running a script..." row), json-schema.md (class table, routed). `ocx --help` showed `--json` / `--format json`; `ocx --version` is not a flag (`ocx version` is).
2. Captured 10 real documents into samples/ (exit codes in brackets): `ocx --json version` [0], `about` [0], `status` with no project [64, error doc], `bogus` [64], `version --nope` [64], `--offline --json index catalog` [0, `items: []`], `--offline --json index list cmake` [0, one item with `tags: []`], `... index list nosuch/pkg:1` [0], `--offline --json package inspect nosuch/pkg:1` [81, error doc], `package deps ...` [81].
3. Schemas: found 11 published kinds under /home/mherwig/dev/ocx-sh/ocx/website/src/public/schemas/ (gitignored build output; committed form is crates/ocx_schema/tests/golden/*.json). Copied to schemas/. Older revision: `git show v0.6.4:crates/ocx_schema/tests/golden/{config,execution-record,metadata,patch,project-lock,project,reports}.json` into baseline/schemas/ (project-lock was v3 there, compared under the v4 name).
4. `cp "$CHECKS"/vocabulary.toml vocabulary.toml`, edited the `[[tool]]` row to name `ocx`, env_prefix `OCX`. Wrote exemptions.toml and ledger.toml (`schema_version = 1`), contract.toml (11 entries), cases.toml (9 cases), baseline/contract.toml (7 entries), baseline/RELEASE.
5. `python3 -I "$CHECKS"/schema_lint.py --contract contract.toml --vocabulary vocabulary.toml --exemptions exemptions.toml`: exit 1, 0.18 s, 375 lines, 13 rule IDs fired (counts under Floods).
6. `python3 -I "$CHECKS"/schema_diff.py --contract contract.toml --baseline baseline --ledger ledger.toml`: first run exit 2 `baseline/schemas/config-v2-v1.json: cannot read` (see Friction). After trimming baseline/contract.toml to the 7 old schemas: exit 1, 0.27 s, 837 lines, verdicts reports breaking=326, config breaking=8 undecidable=12.
7. `python3 -I "$CHECKS"/json_sample_lint.py --cases cases.toml --vocabulary vocabulary.toml --exemptions exemptions.toml -- "$BIN"`: exit 1, 0.38 s. 4 MUST (the 2 nanosecond timestamps, hit in both `version` and `about`), SHOULD retryable x6, error.kind `permission_denied` x1.
8. File mode `json_sample_lint.py --tool ocx ... samples/*.json`: exit 1; did not run JDOC-SHAPE-12, 29, 30 (need cases or exit code).
9. Exception test: a `[[pin]]` for JDOC-NAME-12 with a decision file silenced the timestamp findings and printed `exempt: JDOC-NAME-12 /build/timestamp -> decisions/ts.md`. Setting `[json].timestamp_digits = 9` also cleared them.
10. `schema_lint.py --self-test`: 83 cases passed, 5.1 s. `uvx check-jsonschema==0.40.0 --check-metaschema schemas/errors-v1.json`: ok. Instance check of 3 error samples against errors-v1.json: ok. `version.json` against reports-v1.json: ok (vacuous, root constrains nothing).

Timing: every script under 6 s; none over 30 s.

## Friction

1. `schema_diff.py` exits 2 when a schema in the current contract has no file in `baseline/` (a schema added since the release). The skill says baseline holds "the schemas and contract.toml of the last release tag" but never says that `baseline/contract.toml` must omit new schemas, nor how the baseline mirrors the contract paths (it mirrors `path`, relative). I guessed both. Done condition missing: "an added schema".
2. cases.toml: skill says "one success, empty, not_found and usage case per JSON-emitting command". `version` and `about` have no empty or not_found. No way is shown to declare a type not applicable. I wrote a subset and could not tell whether FAM-GATE-08 accepts it, because step 4's command has no `--surface` and so FAM-GATE-08 is always `did not run` there (I did not dump a surface to test it).
3. The `contract.toml` fields `class` and `role` for a tool's own schemas need the closure-class test from json-schema.md; checks.md only lists the enum. A multi-root bundle (reports-v1.json with 62 roots under a custom `reports` keyword) and a schema that is both authored and written (metadata) have no named class. My class choices drove 25 JSCH-08 findings.
4. Procedure step 1 "Classify the change. Input: the diff or the request" has no branch for a whole-tool review with no diff. I took "everything".
5. No bulk acknowledgement: a ledger row matches one pointer, so 837 diff lines would need about 800 rows, or one `[[pin]]`-like row that the skill does not offer for `schema_diff.py` (it refuses `--exemptions`). The D01 doc-change flood (427) has no documented one-line route.
6. `$BIN` as a bare name worked, but the skill does not say that the case runner passes the parent environment through (it does: `OCX_HOME` reached the child). Needed for any tool whose output depends on env.
7. The skill does not say how to run when `python3` on PATH is a version-manager shim. Not a skill defect; my exported `OCX_HOME` broke the ocx-managed `python3` (exit 74), and I diagnosed it by using `/usr/bin/python3`.
8. Step 4 file mode: JDOC-SHAPE-12 and 29 are always `did not run` (no exit code). The skill says the exit-dependent halves are `did not run`; it gives no shell block to cover them for a tool with a missing-name case. Covered only by cases mode.
9. Where the schemas live is undefined for a tool that generates them: the published tree is gitignored and the committed goldens use a different shape. The skill tells you to list "every schema the repository commits" but gives no rule for generated output.

## False positives

- B06 enum removed / B04 type widened / B05 oneOf arm removed + B09 arm added (about 25 + 21 + 88 + 25 lines) on `Visibility`, `BundleMetadataVersion`, `ActivateMode`: the generator changed `{"type":"string","enum":[...]}` to `oneOf` of `const` arms with the same accepted values. A maintainer rejects it: no accepted document changed. No exemption path (the diff refuses exemptions, ledger needs one row each).
- B05 "anyOf arm removed" on `About/properties/build`, `ci`, etc.: `anyOf [{$ref},{null}]` became `$ref` (null arm dropped). For an output schema dropping null is safe for readers. Only the paired B03 "became optional" is arguable.
- JDOC-NAME-10 on `no_config_refresh`, `no_patches`, `no_update_check` (boolean "has no --no-... flag"): they are policy fields reporting resolved state, not flag echoes. No recorded exception form besides an exemption row per pointer.
- JDOC-SHAPE-09 `required` boolean in metadata `Path` "must be required": metadata is an authored input where an absent boolean means false. The rule is an output rule; the contract direction is `both`, so it fired.
- JDOC-NAME-18 (55, no `maximum` on integers): `exit_code`, `pull_request_number`, small counters. Not a loss risk; SHOULD only.
- JSCH-11 (75): `format: uint32/uint64/uint` is schemars default output. Maintainers see it as harmless, but ocx's own check calls it a generator default, so it is a fair SHOULD. Fix is one generator line, so keep as finding.
- SEAM-03 `lazy-report`, `no-patches` in project-v1.json: ocx.toml is a TOML file where kebab keys are the product's chosen spelling; there is no per-tool pin to say "kebab for TOML".
- Exemption mechanism worked for samples: a `[[pin]]` plus decision file silenced JDOC-NAME-12 and printed `exempt:`. For the diff there is no working route short of one ledger row per change.
- JSCH-08 on `input-fleet` closed `ShellConsent` and on strict inputs open: depends on my class guess, undecidable from the skill text alone.

## Floods

schema_lint.py:
- JDOC-NAME-16 (76): `timeout` (config), `pid` (execution-record), `written_size` (reports). `timeout` and `written_size` are real unit omissions; `pid`, `lock_version`, `pull_request_number` are not quantities (false).
- JSCH-11 (75): `format: uint64` on `TelemetryConfig/timeout`, `format: uint32` on errors `schema_version`, `format: uint` on `companions`. Real but one generator setting.
- JDOC-NAME-18 (55): `ExitCode`, `AnnounceReport/pull_request_number`, `AnnounceReportRoot/pull_request_number`. Mostly noise.
- JDOC-NAME-06 (45): `config-v1 SignerSpec/oneOf/0` (discriminates on `kind`), `reports IndexFinding/oneOf/2`, `vendor-manifest Metadata/oneOf/1`. Real: unions not tagged with `type`.
- JDOC-NAME-01 (27): `execution-record` `envMode`, `recordedAt`, `autoInstalled` (camelCase, real); `lazy-report` (kebab TOML key); consts `package exec`, `launcher shim` (command paths with spaces, real but by design).
- JSCH-08 (24): `config-v1 ShellConsent` closed in input-fleet; `metadata AuthoringBundle` open in wire; `project KeyMatcher` open in input-strict. Mix of real and class-guess artifacts.

schema_diff.py:
- FAM-GATE-17 D01 (427): `config-v1 ConsentScopeSpec/oneOf/0/description`. Pure doc churn, SHOULD only. Real but unreviewable without a bulk row.
- JDOC-EVO-05 (230) of which B05 160: see false positives; about half are the enum-to-oneOf rewrite.
- JDOC-SHAPE-11 B03 (87): `ScriptRunReport/assertion`, `ClaimReport/author` "became optional". Real across v0.6.4 to 0.6.8 if the marker did not bump.
- JDOC-EVO-08 B02 (25): `reports Dependency/dependencies`, `BindingState/digest` removed. Real candidates.
- JDOC-EVO-16 B09 (25) and B06/B04: enum-to-oneOf, false.

## Misses

1. `index list` of a missing package (`ocx --offline --json index list nosuch/pkg:1`) exits 0 with `{"items":[{"package":"nosuch/pkg:1","tags":[]}]}` and a stderr warning. This is the JDOC-SHAPE-12 / JDOC-SHAPE-13 failure ("graceful emptiness"): a missing exact name must exit non-zero. My `not_found` case for it ran and produced no finding at all. The sample linter never flags a `not_found` case that exits 0 with a non-error body.
2. vendor-manifest: the file is served as `vendor-manifest/v2.json` but its `$id` is `https://ocx.sh/schemas/vendor-manifest/v1.json` (both in website/dist and the golden). JSCH-02 and JSCH-03 did not fire: the lint checks the `$id` grammar, not that `$id` equals the served path or the file name.
3. `reports/v1.json` carries 62 roots under a custom `reports` keyword and `$defs`, root constrains nothing. JSCH-22 caught it (good), but the `reports` keyword was a SHOULD (JSCH-12). Real consequence: `check-jsonschema` returns ok for any document, including `version.json`, so no instance check protects report shape.
4. `ocx --json version` and `about` carry `home` and machine paths (`about.home`) in the document: JDOC-SHAPE-20 / JDOC-NAME-25 not decided by any script (the latter `did not run`, registry).
5. `--offline` index block reports `kind: permission_denied` with `detail: index_resolution_blocked`, exit 81. A non-closed kind; the cases run flagged the kind (JDOC-SHAPE-26) but nothing flags that the meaning is wrong (offline policy, not authorization).
6. Cross-key drift: `lock_version` (integer, project lock) against family `schema_version`; `execution-record` uses camelCase while every report uses snake_case; no cross-document rule says "one key spelling across the tool's documents" without the schema case rule firing per key.

## True findings

1. `ocx index list <missing>` exits 0 with an empty `tags` array and only a stderr warning (JDOC-SHAPE-12/13). Failure: a CI script doing `ocx index list pkg --json | jq '.items[0].tags[]'` on a typo gets nothing and exits 0; it ships a build with an unresolved dependency. Not caught by any script (Misses 1).
2. Error envelope lacks `retryable` on every error (JDOC-SHAPE-25 MUST in schema, JDOC-SHAPE-27 in samples). Failure: an agent cannot distinguish `permission_denied`/exit 81 (offline) from a transient registry failure and either retries forever or gives up.
3. `execution-record` schema spells keys in camelCase (`envMode`, `recordedAt`, `autoInstalled`) while all report schemas use snake_case (JDOC-NAME-01). Failure: a consumer copying key names from `reports` fails to read the record; the two live in one tool family.
4. vendor-manifest `$id` says v1 while the served path says v2 (Misses 2). Failure: an editor or validator resolving `$id` fetches the old schema and validates a v2 manifest against v1 rules.
5. `version` and `about` emit nanosecond timestamps (`2026-11-15T22:24:25.935214523Z`), JDOC-NAME-12 MUST against the pinned whole-second default. Failure: a consumer with a 3- or 6-digit parser or a JS `Date` loses or rejects the value. The documented route (a pin with a decision file) worked.

## Crashes

None. No traceback in any run. One exit 74 came from the ocx-managed `python3` shim reading my exported `OCX_HOME`, not from a script.

## Verdict: could an agent with only this skill finish the task? partly

It finished: found the JSON flag, captured 10 documents, wrote all five input files, ran the three scripts and read their output, recorded one exception that worked, and produced real findings (retryable, camelCase, nanoseconds, unions). It was blocked or guessing on: the baseline layout and the rule for schemas added since the release (exit 2, only fixable by guessing), what to write in `cases.toml` for commands with no empty or not-found state, how to class a bundle schema, and how to acknowledge hundreds of diff lines. It also got a green on a real defect: the not-found case that exits 0 (Misses 1) passed the sample linter silently, so an adopter who trusts exit and the `ran:` line would ship it.
