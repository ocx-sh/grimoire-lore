---
title: Validation run, cli-json-review family mode on ocx and grim
agent: review-family validator (adopter-agent simulation, followed SKILL.md literally)
model: sonnet (claude-sonnet-5-5)
date: 2026-12-11
target: ocx 0.6.8 (release, commit 720f08a6) and grim 0.16.0, installed binaries, help-walk dumps, no baseline
---

# Validation: cli-json-review, family mode, ocx + grim

Work dir: `/tmp/claude-1000/s/645331188365/scratchpad/validate/review-family/`. Every script run took under 1 s. No crash. `grimoire.lock` unchanged.

## Steps

1. Read SKILL.md, then `checks.md` (needed for file formats). `CHECKS=/home/mherwig/dev/ocx-sh/grimoire-lore/skills/cli-json-reference/checks`.
2. Scope. `git diff --numstat --merge-base origin/HEAD | awk ...` printed 78634 (run in the catalog repo; meaningless for a binary-only target, see Friction 1). Targets: family, ocx 0.6.8 and grim 0.16.0, `no baseline` for both.
3. Family step 1: `cp "$CHECKS"/vocabulary.toml vocabulary.toml`, set `family`, two `[[tool]]` rows (runtime rust, env_prefix OCX / GRIM). First edit attempt broke the file (Friction 4); redone, parses.
4. Dump, skill command as written (with `--retirements retirements.toml`): exit 2, `retirements.toml: cannot read`. Rerun without it plus `--tool NAME -o NAME.json`: exit 0, ocx 75 nodes 0.58 s (`rows_dropped=2 classes=F1,F3`), grim 44 nodes 0.28 s.
5. `surface_lint.py --vocabulary vocabulary.toml --exemptions exemptions.toml ocx.json grim.json`: exit 2, `exemptions.toml: cannot read`. Without `--exemptions`: exit 1, 273 lines, 33 MUST, rest SHOULD, 18 `did not run` rows (field lost).
6. `surface_diff.py`, `schema_diff.py`: exit 2 (`baseline/surface.json`, `ledger.toml` unreadable). Recorded under `did not run:`.
7. `schema_lint.py` with a `contract.toml` I wrote from the `contract.toml` block of checks.md over three `grim schema --kind {config,publish,lock}` outputs: exit 1, 42 lines. Without a contract: exit 2.
8. `json_sample_lint.py --cases` with `cases.toml` files I wrote (5 ocx cases, 4 grim cases): ocx exit 1 (6 case findings + 74 FAM-GATE-08), grim exit 1 (15 case findings + 41 FAM-GATE-08).
9. Probes (value-grammar.md block lines, `env -i` style): ARGS-VAL-01, 17, 21, 23 on both tools; SEAM-05 env-invalid probes (OCX_OFFLINE, OCX_QUIET, OCX_JOBS, OCX_LOG_LEVEL, OCX_FROZEN, GRIM_OFFLINE, GRIM_LOG); `--json` alias; error documents under `--format json` for success, not-found and usage.
10. Not run: `uvx check-jsonschema` (no instance), ajv, schema_diff, surface_diff, ARGS-EVO/JDOC-EVO diff rows, ARGS-VAL-12/13/14 (fields lost), source-grep blocks, pty byte-equality (SEAM-26), tombstones.
11. Refute pass: reproduced MUST rows by hand; dropped or downgraded the false positives below.

## Friction

1. Step 1 size check `git diff --numstat --merge-base origin/HEAD` has no target repo: it measured the catalog, not the tool. No instruction for a binary-only target ("N/A, say so").
2. Step 2 commands include `--retirements retirements.toml` and `--exemptions exemptions.toml`, but the skill says a missing project file puts rows under `did not run:`. The scripts instead exit 2 and print one error line, no `ran:`/`did not run:` pair. Agent must guess to drop the flag. Same for `--ledger`, `--baseline`, `--contract`. The skill also forbids the reviewer from writing `exemptions.toml`, so the empty-file workaround is barred.
3. Skill step 2 dump command omits `--tool` and `-o` naming per tool; with a second tool the agent must invent `a.json b.json` names (step 4.2 uses them without defining them). Dump `tool` defaulted to the binary basename, which worked.
4. `vocabulary.toml` template contains `[[tool]]` inside header comment text; a naive first-occurrence edit corrupted the file (my error, but the template invites it). No instruction to edit by hand, no `--init` helper. Result: `unknown key env_prefix, ...` exit 2.
5. `owned` (required) has no stated default for a fleet tool when no exporter exists. I set `owned = true` (they are fleet tools): every dump then draws FAM-GATE-01. Skill gives no exporter route for ocx or grim and no "mark as Needs the owner" wording for this case.
6. `cases.toml` is a pinned project file the skill says is missing = `did not run`. The format is in checks.md, so writing one is possible and was far more productive, but the skill neither permits nor forbids writing `cases.toml` or `contract.toml` (it forbids only exemptions, ledger, baseline). Needs a statement.
7. `cases.toml` has one `tool` per file, so family mode needs one file per tool; the skill says "lint every tool's captured documents with its own --tool" but the script takes `--tool` and `tool =` both. Case `type` choice (`not_found` vs a missing project file) is a guess: "a missing exact name" cannot be exercised without a populated registry offline.
8. `contract.toml` needs `class`/`role` per schema; the skill gives no way to choose for a TOML config schema (I guessed `input-strict`, `lock`). Schemas of non-JSON documents (TOML) are in scope of JSCH? Unclear.
9. Step 3 says "read the file in full" for each of nine depth files (about 2000 lines) plus the shell blocks need `STUB`, `SUB`, `SW`, `FLAG` variables whose values the agent must pick for every command; no list of which probe applies to which command. Done condition "every dimension has findings, clean or did not run" is reachable only by declaring most dimensions `did not run`.
10. Step 4.3 drift table: no tool produces it; the script emits FAM-VOC-02/03/07/12 lines but not concept rows with JSON pointers. The agent builds it by hand. Done condition clear, mechanism not.
11. The report template requires `evidence: probe` with exact command, but `script` evidence for a lint line has no format example.
12. `did not run: ARGS-VAL-01 (field value_type not looked at)` appears although the row's wording in value-grammar.md puts it under argv probes; the lint says run the block, the block needs a switch name per command, so 100+ switches cannot all be probed. No sampling rule.
13. `uvx` step 68 needs `$SCHEMA` and an instance; skill's line has no instance argument (`--check-metaschema` form works), fine, but on schemas produced by `grim schema` the skill never says to run it before concluding JSCH.
14. Env linking: the lint reports "derived name ... is not linked" when env names come from help prose (`source: prose`). Skill has no step that says what to do when the env is documented in prose (see False positives).

## False positives

| Finding | Why a maintainer rejects it | Recording route |
|---|---|---|
| SEAM-01 MUST x22 on ocx (`OCX_JOBS is the derived name of --jobs but is not linked`) | each name is documented verbatim in the flag help ("Equivalent env var: `OCX_JOBS`") and does work; the dump holds them as `source: prose` and the rule wants an env link the help walk cannot make | none that works: reviewer may not write an exemption; step 5 has no clause for "help-walk limit". Should be `did not run`/`unverified` on a help-walk dump |
| FAM-VOC-03 MUST `ocx package create --threads` | `-j/--threads` is zlib compression threads; `--jobs` is pull concurrency; two concepts | step 5 exception clause gives no way to say "different meaning"; only `[[pin]]`, owner-only |
| FAM-VOC-03 MUST `grim fetch --out` | `--out` unpacks a description tree into a directory; the registered synonym targets a different concept | same |
| ARGS-CMD-06 SHOULD x10 (`describe` forbidden synonym of `inspect`, `fetch` of `pull`, `release` of `publish`, `rm` of `remove`) | `grim fetch` prints content without installing, `ocx pull` installs; `rm` is a declared alias in ocx. Registry synonym table fires across tools without meaning check | none |
| ARGS-CMD-01 MUST on `grim why NAME`, `remove NAME`, `config set VALUE` etc. | `config set KEY VALUE` and `remove KIND NAME` are one kind of role pair (key/value, kind/name); the row's own named-role test is a reading heuristic but it printed as a MUST finding, not `unverified` | only `[[operand_pair]]` (owner) |
| ARGS-CMD-02 SHOULD x21 (`--kind is an operand on another command`) | `--kind` as filter flag on `add`/`search` vs positional KIND on `why`/`describe`; acceptable difference, and `grim schema --kind` is required flag | none |
| FAM-GATE-08 SHOULD x115 | counts `login`, `logout`, `completions`, `mcp`, `tui`, `shell completion`, `self update`, `direnv init`, `config setup` as JSON-emitting leaves needing four cases; none emits a JSON document (output_mode lost in help walk) | none |
| JDOC-SHAPE-08 SHOULD x10 on `grim lock` schema ("array must be required and not nullable") | lock is TOML; TOML has no null and an empty array table is legitimately absent | none |
| JSCH-11 `format uint32/uint8/uint64 outside registry` | schemars emits these by design; harmless | none |
| JDOC-NAME-01 MUST x9 on `grim` config `TuiTheme` consts (`catppuccin-mocha`, `tokyo-night`) | the values are third-party theme names users type in TOML | none (borrowed names are not a `mirrors` case) |

## Floods

| Rule | Count | Three examples | Judgment |
|---|---|---|---|
| FAM-VOC-04b | 55 | `grim add --kind: -k has no short row for --kind`; `grim install --kind`; `grim add --name: -n has no short row` | real in the sense of the rule (shorts not registered) but a one-line `[[short]]` registry decision, not 55 defects. Fold into one finding per short |
| ARGS-VAL-08 | 40 | `grim publish --cascade`, `grim release --cascade`, `grim build --git: pair states 0 default markers` | partly real, partly an extractor limit (defaults stated in prose, `prose_defaults=6`) |
| ARGS-CMD-03 | 40 | `grim config registry add ALIAS: operand ALIAS is plural only when repeatable` (add/rm/set/show) | false positive: the rule is named `ALIAS` singular and not repeatable; message text reads backwards |
| ARGS-CMD-09 | 23 | `grim hook allow: summary opens with 'consent'`; `grim uninstall: opens with 'fully'`; `grim update: opens with 're'` | style noise; the check takes the first word (`re` from `Re-resolve`), plainly wrong |
| ARGS-CMD-02 | 21 | `grim add --kind`, `grim build --kind`, `grim install --kind` | one repeated design question, not 21 defects |
| FAM-GATE-08 | 74 ocx, 41 grim | `ocx login`, `ocx shell completion`, `grim mcp` | false positive for commands with no JSON output |
| SEAM-01 | 22 (ocx) | `OCX_JOBS`, `OCX_PROJECT`, `OCX_QUIET` not linked | false positive on a help-walk dump (above) |

## Misses

Real defects seen with no check or row catching them:

1. `OCX_JOBS=abc ocx about` prints `warning: ignoring invalid OCX_JOBS value` and runs, exit 0. `OCX_QUIET=banana` same. `OCX_LOG_LEVEL=banana` is silent, exit 0. SEAM-05 says an invalid env exits 78. No script decides SEAM-05 and the skill's Seam dimension has no ready probe loop over env names, so only a manual probe found it. (`OCX_OFFLINE=banana` and `OCX_FROZEN=maybe` correctly exit 78: the tool is inconsistent with itself.)
2. `GRIM_OFFLINE=banana grim status` exits 0 and `grim context` shows `"offline": false, "offline_source": null`: an invalid offline env silently fails open to online. Not caught by any check.
3. `grim --format json --bogus` prints 0 bytes on stdout, exit 64 (JDOC-SHAPE-29 / UX-AGENT-03). It was caught only because I wrote a `usage` case.
4. Global flags position differs: `grim status --offline` accepts a flag after the subcommand, `ocx about --offline` is rejected (`unexpected argument '--offline'`). No row covers global-flag placement across a family.
5. ocx help-walk dump has `rows_dropped=2 classes=F1,F3`; the lint never says which rows or which flags were lost, so a real flag can be missing without any finding.

## True findings

1. MUST SEAM-05 / fail-open env: `GRIM_OFFLINE=banana grim --format json context` prints `"offline": false` and `status` exits 0. Scenario: a CI wrapper exports `GRIM_OFFLINE=yes` meaning offline; grim treats `yes` as unset and contacts the registry. Evidence: probe above; fix: parse the env, exit 78 naming `GRIM_OFFLINE`. Same defect on `OCX_JOBS`, `OCX_QUIET`, `OCX_LOG_LEVEL` (warn and exit 0), against `OCX_OFFLINE` which already exits 78.
2. MUST JDOC-SHAPE-25 / EVO-01 error envelope drift: ocx error `{schema_version, command, exit_code, error{kind, detail, message, context}}` with `kind: usage_error`; grim error `{error{code: "not-found", exit: 79, message, reason: "no-config"}}`: no `schema_version`, no `command`, `exit_code` renamed `exit` inside `error`, kebab-case values where ocx uses snake_case. Scenario: one agent parser over both tools reads `.exit_code` and `.error.kind` and gets null from every grim failure. (script findings: 9 JDOC-SHAPE-25 and 4 JDOC-EVO-01 on grim.)
3. MUST JDOC-SHAPE-29: `grim --format json status --bogus` (also `grim --format json --bogus`) exits 64 with empty stdout; ocx returns a full error document for the same input.
4. MUST FAM-VOC-02: `grim publish --version <VERSION>` is a valued flag, while the root `--version` is a switch printing the version; `grim fetch --description` is a switch while another command's `--description` is valued. Scenario: `grim publish --version` read by an agent as "print version", or the reverse. Fix: rename the publish flag (`--release-version`) with an ARGS-EVO window.
5. MUST SEAM-15 family drift: `ocx --json about` works, `grim --json status` exits 64 `unexpected argument '--json'`. Registered row says `--json` is the alias of `--format json` at the root of every tool. Add also the grim JSON documents emit `null` under the omit policy (JDOC-SHAPE-06 x3 in `grim context`: `alias`, `catalog`, `lock_error`).

Drift table (family):

| Concept | ocx | grim | Rule | Registry |
|---|---|---|---|---|
| json shorthand | `--json` | none | SEAM-15 | `--json` alias |
| schema marker | `/schema_version` = 1 | absent | JDOC-EVO-01 | integer `schema_version` |
| error exit key | `/exit_code` | `/error/exit` | JDOC-SHAPE-25 | `exit_code` |
| error discriminator | `/error/kind` `usage_error` | `/error/code` `not-found` | JDOC-SHAPE-25, NAME-01 | `kind`, snake_case |
| instant precision | `/build/timestamp` 9 digits | n/a | JDOC-NAME-12 | whole seconds (pinned) |
| global flag after subcommand | rejected | accepted | no row | none (Needs the owner) |
| parallelism | `--jobs` (pull), `-j/--threads` (create) | none | FAM-VOC-03 | `--jobs` |

## Crashes

None. `surface_dump.py` 0.58 s / 0.28 s, `surface_lint.py` 0.19 s, `json_sample_lint.py` 0.38 s, `schema_lint.py` 0.10 s. No run over 30 s. (My own Python one-liners over `grim schema` output raised JSONDecodeError because `grim schema` defaults to a plain format; not a tool crash, but the plain output of a command named `schema` is JSON-with-no-flag.)

## Report skeleton the skill would produce

Findings MUST 33 script + 5 probe, SHOULD about 240, ocx and grim counts separate. Needs the owner: tool ownership (`owned`), `--threads` vs `--jobs`, global-flag position, `--version` rename window, registry decisions for the 55 short letters. did not run: surface_diff, schema_diff, ARGS-VAL-01/02/06/12/13/14/23, ARGS-CMD-04/05/20, ARGS-EVO-07/13/15, SEAM-20/22, JDOC-SHAPE-04, FAM-GATE-31 (fields lost), all EVO rows (no baseline), FAM-GATE-06 (exemptions).

## Verdict: could an agent with only this skill finish the task? partly

The skill is followable to a report with the right five sections, and the refusal rules (no exemption writing, `did not run` never a pass, foreign tools as info) were honoured without guessing. It falls short in four places: (a) the missing-file path exits 2 instead of printing `did not run`, so the agent improvises flag removal; (b) it never says whether the reviewer may author `cases.toml` and `contract.toml`, yet those produced most true findings; (c) 20 to 30 percent of MUST lines on a help-walk dump (SEAM-01, FAM-VOC-03, ARGS-CMD-01, FAM-GATE-08) are false positives with no working way to record them, because exemptions are barred; (d) the highest-value defects (invalid env fails open, usage error with empty stdout, envelope drift) came from manual probes the skill does not enumerate for a family of this size.
