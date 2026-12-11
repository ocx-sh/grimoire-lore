---
title: Validation run, cli-arguments skill against the ocx CLI
agent: phase-8 validation, adopter's agent (cli-arguments only)
model: sonnet (claude-sonnet-5-5)
date: 2026-12-11
target: ocx 0.6.8 (channel release, commit 720f08a6), binary ~/.ocx/symlinks/ocx.sh/ocx/cli/current/content/bin/ocx
---

Workdir: /tmp/claude-1000/s/645331188365/scratchpad/validate/args-ocx/ (vocabulary.toml, exemptions.toml, retirements.toml, ledger.toml, surface.json, lint.txt, probe/). Task: audit the argument surface and start the vocabulary registry. `CHECKS=/home/mherwig/dev/ocx-sh/grimoire-lore/skills/cli-json-reference/checks`.

## Steps

All timings are wall clock. No script took more than 0.6 s.

1. Classify. Task is a whole-surface audit, so every row of "Where the depth is" applies. I read SKILL.md, then `checks.md` (the setup row) and the `value-grammar.md` probe blocks. I did not read the other four depth files (see Friction 1).
2. `cp "$CHECKS"/vocabulary.toml vocabulary.toml`, then sed `family`, `[[tool]] name=ocx`, `env_prefix=OCX`. Kept `runtime=rust`, `owned=true`. Exit 0.
3. `printf 'schema_version = 1\n' > retirements.toml`.
4. `python3 -I "$CHECKS"/surface_dump.py --extractor help --vocabulary vocabulary.toml --retirements retirements.toml -o surface.json -- "$BIN"`: exit 0, 0.6 s. Line 1 of stderr: `fidelity: extractor=help(clap,--help) version=- | walked nodes=75 ... rows_dropped=2 classes=F1,F3 prose_defaults=3`. No stdout.
5. `surface_lint.py --vocabulary vocabulary.toml --exemptions exemptions.toml surface.json` with `exemptions.toml` = `schema_version = 1`: exit 1, 0.13 s, 193 lines. `ran:` 45 rules, `did not run:` 17 rules (field lost).
6. Pin for SEAM-01 (20 hits): wrote `[[pin]] rule/tool/scope="all"/decision` plus a decision file. Exit 1 (other findings remain), 21 `exempt: SEAM-01 surface.json -> docs/decisions/env-prose.md` lines, no SEAM-01 finding left. The pin works.
7. Exemptions for FAM-VOC-03 `package create --threads` and ARGS-CMD-01 `patch test COMMAND` (pointer = command path plus flag, no tool prefix). Both printed `exempt:` and disappeared. Remaining MUST: 1 (`package prune TAG`). Exit 1.
8. `surface_diff.py --baseline baseline/surface.json --ledger ledger.toml ...` with the dump copied to baseline: first run exit 2 `ledger.toml: cannot read`; after `printf 'schema_version = 1\n' > ledger.toml`: exit 0, `verdicts: ... safe=0 breaking=0`, `did not run: ARGS-EVO-04, 09, 10 (not comparable)`.
9. `schema_lint.py --contract contract.toml ...`: exit 2 `contract.toml: cannot read`. ocx has no config schema listed; the skill gives no skip rule.
10. `surface_lint.py --self-test`: exit 0, `127 cases passed, 60 of 60 rules covered`.
11. Probes from `probe/` (empty dir, `ocx init` run there, HOME an empty dir, `NO_COLOR=1`, stdin /dev/null):
    - ARGS-VAL-01 `add --pull=true`, `--pull=false`: both exit 64 naming `--pull`. Pass. `add --pull false` first exited 64 for the wrong reason (no ocx.toml); after `ocx init` it treats `false` as an identifier and exits 69 (registry lookup of `ocx.sh/false`). Not a clean pass: no usage rejection, reaches the network.
    - ARGS-VAL-21 `add -- -probe-value`: with a project, handled as an operand. Pass.
    - ARGS-VAL-28 `--platform=-probe-value`: rejected as invalid platform, not as unknown option. Pass.
    - ARGS-VAL-29 `--platform -- STUB`: exit 64 `a value is required for '--platform'`. Pass.
    - ARGS-VAL-22 `exec printf '[%s]' -x`: exit 64 with tip `use '-- -x'`; Usage shows `-- <ARGV>...`. Pass. `package exec PKG printf '[%s]' -x`: rejected, but Usage is `<PACKAGES>... <COMMAND>...` with no ` -- `. FAIL on "show it in Usage". `patch test` and `package test` do show `[-- <COMMAND>...]`.
    - ARGS-VAL-33: ocx has no `--since`-style instant flag (grep over help: 0). `did not run`.
    - ARGS-CMD-24 `version surplus`, `status a b`: exit 64 naming the token. Pass.
    - ARGS-CMD-17 `ocx frobnicate`: exit 64, message names `ocx-frobnicate` plugin lookup; did not probe PATH-shadowing of a built-in. Partial.
    - SEAM-05 `OCX_OFFLINE=banana ocx version`: exit 78 naming the variable. Pass. `OCX_JOBS=banana ocx --offline status`: `warning: ignoring invalid OCX_JOBS value "banana"`, exit 0. FAIL (falls through).
    - SEAM-08 `OCX_FROZEN=false ocx --remote version`: no conflict, exit 0. Pass. `--remote --frozen` conflict exit 64.
    - SEAM-20/22/23 `--format json` at root, `--json` alias, `--format JSON` rejected exit 64, `-o json` rejected exit 64: pass. JSON error document on stdout for a usage error.
    - FAM-VOC-05 `ocx -V`, `ocx -v version`: exit 64 usage. Pass (a root `-v` is rejected; `version -v` is `--verbose`, fine).
    - ARGS-CMD-15 `package cascade check`: help says exit 0 clean, 65 when something differs, 64 usage. Distinct third code not probed offline (needs registry). `did not run`.
12. `git status --short` on grimoire.lock in the catalog: unchanged, no restore needed.

## Friction

1. The routing table sends a whole-surface audit to six depth files (2190 lines in all); the skill gives no "audit" route, so an agent has to guess which ones. I read checks.md and value-grammar.md only; ARGS-CMD, ARGS-EVO, SEAM and FAM-VOC probe blocks were not run. A time-boxed agent would stop here.
2. `CHECKS` is defined, but `BIN` has no instruction on how to pass a name versus an absolute path to the dump `--` (worked with an absolute path). The skill also says "at a version you name" and the dump records `version=-`; there is no flag to set the version, and `--help` names none. ARGS-EVO-09/10 then print `did not run (tool_version not comparable)`. How to supply the version is not stated.
3. "set `family` and one `[[tool]]` row per binary (`name`, `runtime`, `owned`, `env_prefix`)": the template's `[[tool]]` row exists, but `owned` has no guidance for a tool the adopter does not own. I picked `true`; that triggers FAM-GATE-01 ("export from parser model") for a binary whose parser model I do not have. With `owned=false` the tool would be foreign and every hit becomes `info:` (the skill says so), so the audit would be empty. The skill gives no third choice.
4. `exemptions.toml`: "The commented format at the end of the template." Found it (template tail). OK. But the SKILL.md says a surface finding's path is `tool command path --flag` while the exemption `pointer` is `<command path>[ <flag>]` without the tool (checks.md says so). Two forms in two files.
5. The Deterministic checks block runs `surface_diff.py --ledger ledger.toml` and `schema_lint.py --contract contract.toml` as written. Neither file exists on a first run; exit 2 each. The skill says which file holds what but not "create `ledger.toml` as `schema_version = 1`" or "skip `schema_lint.py` when the tool has no config schema". The skill's line "Before the first release tag there is no baseline" lives in checks.md CI text, not in the procedure.
6. `baseline/surface.json`: "dump taken at the last release tag, against the tagged release binary". The adopter's agent has the installed release only; no instruction for "no tag checkout available, take the installed release". I copied the current dump. Then every diff is trivially empty (the skill's red demo covers this; not run).
7. Probe blocks use variables `SW`, `FLAG`, `MAP`, `STUB`, `DUR` that SKILL.md says are defined "in each depth file". They are defined in value-grammar.md, but the probe lines omit the offline flag and a project stub: `add --pull false` exited 64 for "no ocx.toml" first. The skill warns about this ("a usage exit with another cause is not a rejection") but gives no recipe for "how to stub a project" (`ocx init` in scratch).
8. `ARGS-VAL-01` probe line 3 `"$BIN" "$SUB" --"$SW" false` has no `$STUB` and no stated expected exit; "the third rejected, or non-zero with stderr naming false". Here `false` becomes an operand and the command hits the network (exit 69), neither of the two stated outcomes. No guidance for a third outcome.
9. ARGS-VAL-33 and ARGS-VAL-15/16 probes assume the tool has a `--since` and a `KEY=VALUE` flag; no "not applicable" status is defined in the Step 5 report (`did not run: ... (no such flag)` is my guess).
10. Step 5 says "a `ran:` line and a `did not run:` line" last, but the dump, lint and diff each print their own pair. Combining three scripts' lines into one report is left to the agent.
11. `ARGS-VAL-22` and `ARGS-VAL-29` are MUST rows with no script row; the lint "did not run" list does not name them (they are in the SKILL.md probe list, not in the script output), so the only pointer to run them is the prose list in SKILL.md.
12. The skill's `-g` is listed as bound (letters `-g`) while ocx uses `-g` for `--global` at root and `--group` on 10 subcommands; the registry template's `[[short]]` row for `-g` does not say what to write for a tool that disagrees. Not decidable from the skill.

## False positives

| Finding | Count | Why a maintainer rejects it | Recording route |
|---|---|---|---|
| SEAM-01 "OCX_X is the derived name of --x but is not linked" | 20 | The env var is real and documented in help prose ("Equivalent env var: `OCX_OFFLINE`"); the help walk reads only `[env: ...]` tags, and `env` is in its `recovers` list. checks.md claims "9 of 9 env names from help prose", ocx gives 0 of 20. | One `[[pin]]` worked (exempt lines printed). But a pin hides the real gap (no env verification). |
| ARGS-CMD-01 `patch test COMMAND` "2 operand kinds" | 1 | `[-- <COMMAND>...]` is a trailing passthrough, not a second operand kind. | `[[exemption]]` worked. |
| FAM-VOC-03 `package create --threads` forbidden synonym of `--jobs` | 1 | `--threads` is compression threads of one archive; `--jobs` is concurrent root pulls. Different concepts (FAM-VOC-13 same-concept test says "no"). | `[[exemption]]` worked. |
| ARGS-VAL-08 "pair states 0 default markers" `--purge`/`--no-purge` | 29 | `--no-purge` help ends "The default.", the marker the rule asks for; the regex missed it. `--consent` states the default in prose. About half are a real wording gap, but at SHOULD. | No row type for "regex missed". |
| ARGS-CMD-03 `operand PACKAGE is plural only when repeatable` | 31 | Rule fires on `PACKAGE` operands that clap declares as `<PACKAGE>` (single) but the walk marks repeatable by the dump's own heuristic; a lot are `<PACKAGES>...` correctly named. At least 12 of 31 are the lint comparing the singular name against the missing `required` field. | None needed (SHOULD). |
| ARGS-VAL-04 `--no-cache has no --cache`, `--no-tty has no --tty` | 9 | Rule allows `orphans_allow` (always-on behaviour). These are always-on and env-switchable (`OCX_NO_CACHE` style); the skill requires listing them in `[verbs]`-adjacent `orphans_allow`, not shown in the template excerpt I read. | `orphans_allow` exists per the rule text; not tried. |
| FAM-VOC-04b "-p has no short row for --platform" | 43 | The registry I started has no `[[short]]` rows for ocx's own letters. This is a registry-bootstrap gap, not a defect: 43 of 51 04b lines vanish once the maintainer adds 8 `[[short]]` rows (`-p platform`, `-g group`, `-i identifier`, `-m metadata`, `-s select`, `-r remote`, `-d deselect`, `-j threads`). | Adding `[[short]]` rows (Ask the owner). |
| ARGS-CMD-09 summary opens with `attach`, `check`, `compose`... | 17 | Summaries are English glosses; `config test` summarised "Check ..." is fine. Rule expects verb == summary first word or listed gloss. | None. |
| ARGS-CMD-12 `no sibling pull for push` for `pull`/`push` of different things | 4 | `ocx pull` is "pre-warm the object store", not the inverse of `config push`. | None. |

## Floods

Rule IDs with more than 20 findings (SEAM-01 had exactly 20 so it is not counted):

- FAM-VOC-04b, 51 findings (43 "no short row", 8 "reserved letter"). Examples: `ocx add --platform: -p has no short row for --platform`; `ocx exec --group: -g has no short row for --group`; `ocx package create --force: -f is a reserved letter`. Judgment: registry-bootstrap noise for the 43; the 8 reserved-letter hits are real by the skill's own table (`-f`, `-i`, `-l` reserved) and a maintainer decides (Ask the owner).
- ARGS-CMD-03, 31 findings. Examples: `ocx package push ... operand PACKAGE is plural only when repeatable`; `ocx remove IDENTIFIER: operand name IDENTIFIER is generic; name its role`; `ocx pull NAME differs in name, position, required or repeat`. Judgment: mixed; the "generic IDENTIFIER" ones (6) are real but SHOULD, the plural ones are mostly artefact.
- ARGS-VAL-08, 29 findings. Examples: `ocx add --pull`, `ocx exec --consent`, `ocx package uninstall --purge`. Judgment: mostly wording gap, regex partly missed an explicit "The default".
- SEAM-01 sat at the threshold with 20 hits, all one cause (prose env not read).

## Misses

Real defects seen that no check printed and no row named:

1. `ocx version -v | head -1` panics: `thread 'main' panicked ... failed printing to stdout: Broken pipe`, exit 101 (Rust runtime panic on SIGPIPE). Out of this skill's scope (language set), but no row routes it; a CLI-14-like pointer would help.
2. `-g` means `--global` at root and `--group` on 10 subcommands in the same tool: one letter, two meanings. FAM-VOC-02 (one long name one meaning) is by long name, FAM-VOC-04b only reports "no short row". No row catches a letter bound twice inside one tool.
3. `ocx --jobs` doc says "Omitting the flag falls back to the `OCX_JOBS` environment variable" but an invalid `OCX_JOBS` is warned and ignored (SEAM-05); the lint cannot see it, the probe in flag-env-config.md does. I only found it because I ran a probe by hand.
4. `ocx package exec` Usage shows no ` -- ` (ARGS-VAL-22 MUST). The lint prints no `did not run: ARGS-VAL-22` line (the field `passthrough` is lost, listed in `lost=`, but no row is bound to it in the printed list).
5. `add --pull false` accepts `false` as an operand: exit 69 after a network attempt (`ocx.sh/false:latest`), no usage error. The ARGS-VAL-01 probe's "third outcome" is not defined.
6. Root `-v`, `-V`: rejected; `ocx version` is the only way to get the version (FAM-VOC / ux-cli own `--version`); nothing reports that `-V` is missing, which is correct per the skill (ux-cli), noted for completeness.
7. Usage string `Usage: ocx --format <FORMAT>` when `--bad` is passed: clap prints a partial usage. Not an argument-rule matter.

## True findings

1. `OCX_JOBS=banana` is warned and ignored, exit 0 (probe: `OCX_JOBS=banana ocx --offline status`), while `OCX_OFFLINE=banana` exits 78. SEAM-05 MUST (never fall through). Failure: CI sets `OCX_JOBS=4o` by typo, pulls run unbounded and exhaust the runner.
2. `ocx package exec` is a passthrough command whose Usage is `<PACKAGES>... <COMMAND>...` with no `--` (ARGS-VAL-22 MUST: mandatory and shown). It rejects the unquoted `-x` correctly but a caller reading Usage does not learn the marker; `PKG -- printf` is the only working form for `-`-leading child flags.
3. `-g`: `ocx -g add foo` (global toolchain) and `ocx add -g foo` (group) differ in meaning at one letter; an agent copying `-g` between positions silently targets the wrong file. No `[[short]]` row can express both.
4. ARGS-CMD-01 `package prune <PACKAGE> [TAG]...`: tag names are a filter of the package operand; the rule wants `--tag`. Real but a maintainer may register it as an `[[operand_pair]]`; the skill reserves this as Ask the owner.
5. `ocx add --pull false` runs a registry lookup for `ocx.sh/false:latest` and exits 69 instead of a usage 64 (ARGS-VAL-01 third probe): `false` is read as an identifier. Failure: a caller copying `--x false` from Go reads the exit-69 as a registry outage.

## Crashes

None. No script took more than 0.6 s; no traceback. Exit codes were as documented (0 clean, 1 findings, 2 missing input file).

## Verdict

Verdict: partly.

An agent with only this skill can dump, lint, bootstrap a registry, pin and exempt, and finish the static half in under two minutes of script time; pins and exemptions record exceptions as promised. It cannot finish unaided because: (a) an audit route is missing, so the six depth files and their probe blocks are not scoped; (b) the commands as written exit 2 on a first run (`ledger.toml`, `contract.toml`), and the skill never says to create or skip them; (c) the `owned` choice for a binary the adopter does not own leads either to a FAM-GATE-01 finding it cannot fix or to an empty audit; (d) 20 SEAM-01 findings and 43 FAM-VOC-04b findings are registry or extractor gaps, not defects, which a careful agent resolves but a hurried one would report. The probes found the most valuable defects (findings 1, 2, 5), and those only by hand.
