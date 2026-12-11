---
title: Validation of cli-arguments on the catalog's Python check family and one foreign tool (uv)
agent: adopter-agent simulation (cli-arguments skill only)
model: claude-sonnet-5-5
date: 2026-12-11
target: ten argparse check scripts under skills/*/checks (cli_matrix, json_output_check, claims_lint, doc_examples, cast_check, facts_check, notes_check, utm_check, canary_payload, verify_dashboards) via surface_dump.py --extractor argparse-ast; foreign tool uv 0.13.9 via the help walk. CHECKS = skills/cli-json-reference/checks. Workdir /tmp/claude-1000/s/645331188365/scratchpad/validate/args-python-and-foreign/
---

# Validation: cli-arguments on a Python script family and a foreign tool

Read: cli-arguments/SKILL.md, cli-json-reference/checks.md (sections Variables, The scripts, Fidelity, Exemptions, Reading a result), value-grammar.md (verification block only), vocabulary.toml template, `--help` of surface_dump.py and surface_lint.py. Script source was read only to judge misses (add_argument greps), never to run steps.

## Steps

All times wall clock. `PY` below is plain `python3`.

1. Classify the change. Task is a family audit, so every surface applies. No row mapped to "audit a family"; I took all routes. Done condition met by choice, not by instruction.
2. Template: `cp "$CHECKS"/vocabulary.toml vocabulary.toml`, set `family`, replaced the example `[[tool]]` by ten rows (`runtime = "python"`, `owned = true`, `env_prefix = NAME_UPPER`). Done.
3. Dump x10, as written in SKILL.md:
   `python3 -I "$CHECKS"/surface_dump.py --extractor argparse-ast --retirements retirements.toml -o surface.json "$SCRIPT"`
   - First run: exit 2, `surface_dump.py: error: retirements.toml: cannot read: No such file or directory` (0.1 s each, all ten).
   - After `printf 'schema_version = 1\n' > retirements.toml`: exit 0, 0.10 to 0.12 s each, one `fidelity:` line each, `capped=false`, `rows_dropped=0`. utm_check walked 4 nodes, the rest 1. Dump `tool` = file stem (`cli_matrix`).
   - Three dumps (json_output_check, cast_check, canary_payload) print `lost=...value_type` where the other seven recover it, although the same scripts declare `type=float`.
4. Lint the family in one run:
   `python3 -I "$CHECKS"/surface_lint.py --vocabulary vocabulary.toml dumps/*.json`
   - First try with the unedited template tool block (my own botched edit): exit 2 `unknown key env_prefix...`. Fixed my edit; not a skill defect.
   - Real run: exit 1, 0.11 s. 14 findings (5 MUST, 9 SHOULD), 9 `absent: SEAM-21` notes, 1 `info:`. `did not run` lists 12 rows (field lost for stability, overrides, equals_required, delimiter, hyphen_values_allowed, output_mode, env, global; exemptions).
5. Exemption: wrote `exemptions.toml` plus `decisions/usage.md`. Pointer `json_output_check --usage` (as the finding prints it): exit 1, finding stays, plus a new `FAM-GATE-05 MUST: stale` finding. Pointer `--usage`: `exempt: FAM-VOC-03 --usage -> decisions/usage.md`, finding gone.
6. Diff: no release tag exists for these scripts. As a crash test I used a copy of one dump as baseline: `surface_diff.py --baseline baseline/surface.json --ledger ledger.toml --vocabulary vocabulary.toml dumps/cli_matrix.json`, exit 0, 0.09 s, `did not run: ARGS-EVO-09, 10 (field tool_version not comparable)`.
7. `schema_lint.py --contract contract.toml ...`: exit 2 `contract.toml: cannot read`. No contract applies (these tools emit no schema). SKILL.md lists the command unconditionally.
8. `surface_lint.py --self-test`: exit 0, 9.0 s, `127 cases passed, 60 of 60 rules covered`.
9. Foreign: `python3 -I "$CHECKS"/surface_dump.py --extractor help --vocabulary vocabulary.toml --retirements retirements.toml -o foreign/uv.json -- "$BIN"` with BIN=uv: exit 0, 0.59 s, 61 nodes, clap layout detected, `capped=false`. `surface_lint.py --vocabulary ... --exemptions ... foreign/uv.json`: exit 0, 0.23 s, 106 lines, every hit prefixed `info:` and tagged `(foreign tool)`, zero findings. Check passes: notes, not findings.
10. Shell blocks (value-grammar.md), probes as written in the probe environment (`env -i PATH HOME=$T`, stdin /dev/null, NO_COLOR=1):
   - With `python3` = the ocx shim: every probe died with `error: .../home/.ocx/ocx.toml: I/O error` (see Friction 7). Re-ran with `/usr/bin/python3`.
   - ARGS-VAL-01 (`facts_check --refetch=true`): exit 2 usage, good. `--refetch false`: exit 2 only because `false` became a file operand ("No such file or directory: 'false'"); it works as a rejection only by accident.
   - ARGS-VAL-17 (`doc_examples --format=JSON`): exit 2 usage, good.
   - ARGS-VAL-18 (`cast_check --idle-limit=1500ms`, `json_output_check --timeout=1500ms`): exit 2, but the paired probe `--timeout=30` is accepted: unitless float, which the row says must be rejected.
   - ARGS-VAL-23 (`notes_check --skip --notes`): exit 2, good.
   - ARGS-VAL-12 / 13 greps, run repo-wide as written: 55 hits for nargs, 0.04 s; of the ten scripts only positional `nargs="*"` hits (not flags); ARGS-VAL-13 hits: cli_matrix `--only`, `--forwarding` ("comma-separated"), json_output_check `--classes` split in the body.
11. grimoire.lock: unchanged (`git status --short grimoire.lock` empty).

## Friction

1. `retirements.toml`: SKILL says "`schema_version = 1` and one `[[retirement]]` row per spelling". A family with no retirements has no row to write; the command fails with exit 2 until a file exists. Not stated that a header-only file is valid. Guessed; it worked.
2. The argparse-AST command in SKILL.md carries no `--vocabulary` and no `--tool`. The dump's tool name is the file stem, which must equal `[[tool]] name`; nothing says so. A hyphenated script name (`ci-gl-extract.py`) would not satisfy the `^--` style names for env prefixes; untested. `--tool NAME` exists in `--help`, the skill never mentions it.
3. Exemption pointer contradiction. checks.md: pointer "exactly as the finding prints it: `<command path>[ <flag>]`". SKILL step 5: finding path is `tool command path --flag`. The finding line printed `json_output_check --usage`; the working pointer was `--usage` (root command path empty, tool in its own key). Following "exactly as printed" gave a stale-row MUST finding while the original stayed.
4. `ARGS-CMD-03` message `operand surface is plural only when repeatable` fires on a repeatable operand (`surface`, `cli`, nargs="*"); the wording reads inverted and the fix (rename to plural? make non-repeatable?) is not derivable from the line.
5. Step 4 says to run "the depth file's shell block for every touched MUST row". No definition of "touched" for a whole-family audit, and the blocks use `$BIN $SUB $FLAG $STUB $DUR $SW` that SKILL says "each depth file defines". For a script family BIN is `python3 SCRIPT`, which no file says; the blocks are grep-over-`git ls-files` for the whole repo, not per tool.
6. No done condition for "diff against the last release when a baseline exists" on a family with no release tags and no `tool_version` source: the argparse route never records a version (`version=-`), so ARGS-EVO-09 and 10 can never run for a Python family, and no flag exists to supply one.
7. The probe environment (`env -i PATH="$PATH" HOME="$T"`) breaks any `python3` that is a version-manager shim (here the ocx shim reads `$HOME/.ocx`). SKILL says run `python3 -I`; no note to use an absolute interpreter in probes.
8. `schema_lint.py` is listed unconditionally in the command block; with no contract it exits 2. Step 4 has no "skip when no contract" and the `did not run` for it is not printed because the script never gets that far.
9. `info:` hits are capped (`uv: 197 more hits not shown`, `161 more hits not shown`); `--help` shows no flag to list all. A maintainer cannot see what is hidden.
10. `surface_dump` loses `value_type` in 3 of 10 dumps but `surface_lint` prints ARGS-VAL-01 as `ran`, not `did not run (field value_type lost)`. Reading the `ran:` line as proof is therefore unsafe; checks.md's "a rule in did not run is unchecked" does not cover a silent pass.
11. SKILL names the table row `ARGS-VAL-18` as decided by surface_lint, but the row's own verification says `no ARGS-VAL-18 line`; the script never finds a unitless `--timeout`, the probe does. The routing in SKILL.md and the row disagree.

Total: 11 friction items.

## False positives

1. `json_output_check --usage: FAM-VOC-03 MUST registered forbidden synonym`. The flag takes the argv of the usage-error probe (sibling of `--success`, `--not-found`); it is not a help synonym. A maintainer rejects it. Exemption worked (pointer `--usage`, decision file, `exempt:` line) once friction 3 was resolved.
2. `claims_lint --root` and `doc_examples --root: FAM-VOC-02 MUST differs from registered type path`. The script stores a plain string, which is the argparse norm; the AST route only sees "no `type=`". A maintainer would call this weak: the real issue is drift against facts_check (`type=Path`), not a MUST defect in either. No pin tried.
3. `canary_payload --fixture-dir: ARGS-EVO-07 SHOULD hidden spelling has no retirements row`. `help=SUPPRESS` marks a test-only flag, never a deprecated spelling. Reject. Exemption not tried (SHOULD).
4. `ARGS-CMD-03` on `surface` / `cli` (see Friction 4): `cli` is the passthrough child argv after `--`; naming it plural is wrong. Reject.
5. `utm_check owned --host: ARGS-CMD-04 required flag, no subject operand`. Arguable; a required `--host` is the subject. Borderline.

Count: 5 (1 resolved by exemption, 4 without a tested exception path).

## Floods

No rule ID over 20 findings on the Python family (max 4: FAM-VOC-12 x3, ARGS-CMD-03 x4). On uv (info only): ARGS-VAL-04 "197 more hits not shown" plus 6 shown, FAM-VOC-04b "161 more", i.e. about 200 and 160 notes. Examples: `uv run --no-group: --no-group takes a value; a --no-X flag is a switch`; `uv tool run: run is a forbidden synonym of exec`; `uv pip --cert: value name FILE is generic`. Judgment: real observations of uv's divergence from this house style, correctly demoted to info; the cap hides them and gives uv's maintainers nothing to act on, which is the intent. Not a defect.

## Misses

1. Prefix abbreviation accepted by every script: `notes_check.py --self` ran `--self-test` and exited 0. 58 of 59 argparse scripts in skills/*/checks leave `allow_abbrev` at its default (only `_common.py` sets it). UX-CLI-11 is named in SKILL.md; no `surface_lint` row decides it and the AST dump does not record `allow_abbrev`.
2. Unitless float `--timeout` (json_output_check, canary_payload; cast_check `--idle-limit`; `--width-px` carries its unit in the name). ARGS-VAL-18 says reject `--timeout=30`; probe accepts it. surface_lint printed no line, because the row has no script half.
3. Hand-split comma lists: `cli_matrix --only/--forwarding`, `json_output_check --classes`. Pinned default says lists repeat. Only the grep block finds them, and it also returns 55 positional hits.
4. `--today` (claims_lint, facts_check, others) is an instant typed as string; no row checks an instant flag grammar (ARGS-VAL-33 probe only).
5. Family drift not in the registry: `--self-test` and `--must-only` exist in 8 of 10 scripts, `--must-only` on cli_matrix, json_output_check, cast_check, claims_lint with different help; `--today` in 3. The registry has no row for them, so the drift is invisible. Also `--root` (claims_lint, doc_examples) vs `--workdir` (cli_matrix) vs `--files`/`--hosts`.
6. `--refetch false` runs as an operand (`false` is read as a file) rather than being refused as a boolean value; only the later I/O error names it (ARGS-VAL-01 probe passes by accident).

## True findings (top five)

1. `doc_examples --format {text,json}` (SEAM-21 SHOULD, FAM-VOC-02 MUST on type enum): a caller following the family pins `--format plain` gets exit 2; `--format text` is the registered wrong spelling.
2. Prefix abbreviation everywhere (Miss 1): a script invoked as `cli_matrix --bin X --only` or `--self` binds a different flag after a later release adds `--self-check`; the same argv changes meaning with no deprecation window.
3. Float `--timeout` in two scripts beside `--idle-limit` float and `--width-px` (Miss 2): `--timeout 30` reads as seconds in one script and `--idle-limit 30` as an undefined unit in another; an agent cannot know.
4. `claims_lint --root` / `doc_examples --root` string vs `facts_check --hosts` path vs `cli_matrix --workdir`: one concept, three spellings and two types across the family; an agent copying `--root` from claims_lint to cli_matrix gets "unrecognized arguments".
5. `json_output_check --classes`, `cli_matrix --only`, `--forwarding` split in the body: a class name or command containing a comma silently splits; no repeat form exists (ARGS-VAL-13, 14).

## Crashes

None. Slowest run: `surface_lint.py --self-test` 9.0 s. Every dump and lint run is under 1 s. No traceback.

## Verdict: could an agent with only this skill finish the task? partly

The commands run and the foreign-tool check is clean (uv: exit 0, 106 `info:` lines, zero findings) and the exemption worked after one guess. It is "partly" because: (a) an empty `retirements.toml`, the tool-name-equals-file-stem rule and the exemption pointer form (`--usage`, not the printed `tool --usage`) all had to be guessed; (b) the probe environment breaks a shimmed `python3`; (c) ARGS-VAL-01 reports `ran` on dumps that lost `value_type`, so the green line over-claims; (d) four real defect classes (prefix abbreviation, unitless durations, comma splits, flag drift) are caught by no script, and the shell blocks for them are repo-wide greps with positional noise; (e) no baseline or version route for a Python family means ARGS-EVO-09 and 10 never run.
