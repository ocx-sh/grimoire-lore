---
title: "Held-out round 2: the revised argument rulesets applied literally to eleven fresh tools"
agent: held-out reviewer, program clijson wave 2 round 2 (sonnet worker, one pass)
model: claude-sonnet-5-5
date: 2026-12-11
program: clijson
rulesets_under_test: ARGS-VAL (revised), ARGS-CMD (revised), ARGS-EVO (revised), FAM-VOC (revised), SEAM (flag and env rows)
tools:

  - "ripgrep 14.1.1 (the build embedded in Claude Code, invoked as `rg`)"
  - "docker 29.10.0 (Go, cobra and pflag)"
  - "uv 0.13.9 (Rust, clap)"
  - "ruff 0.17.5 (Rust, clap)"
  - "black 26.12.0 (Python 3.14.7, click 8.5.1)"
  - "flask 3.1.3 (click 8.5.1)"
  - "pip-compile 7.7.0 (pip-tools, click 8.5.1)"
  - "httpie 3.2.4 (Python 3.14.7, argparse)"
  - "pre-commit 4.7.0 (Python 3.14.7, argparse)"
  - "fastapi-cli 0.0.34 (typer 0.29.3, click 8.5.1; run as `python -m fastapi_cli`)"
  - "markdownlint-cli 0.50.1 (Node 26, commander 15.1.0; run as `mdl`)"
method: "Read the five revised rulesets (rule rows in full, rationale columns skimmed) and the Convergence section of clijson-conflicts.md, then the first-round report. Fresh tools only: none of git, gh, jq, npm, pip or cargo. Frameworks covered: hand-rolled Rust (rg), cobra (docker), clap (uv, ruff), click (black, flask, pip-compile), argparse (httpie, pre-commit), typer (fastapi-cli), commander (markdownlint). For each tool: root help, then 8 or more subcommands (docker 33, uv 34, ruff 11, pre-commit 15; fastapi-cli has 2 commands, so its full flag list; the other tools are single-command, so their full flag list) and the safe probes the rules name (switch with =false and with a bare word, valued flag followed by a flag and by --, repeated scalar, prefix abbreviation, option after operand, surplus operand, invalid and empty env values, same argv under stdin /dev/null, pipe and pty). Black-box, scratch directory, HOME, XDG_*, PRE_COMMIT_HOME under the scratchpad, NO_COLOR=1, stdin /dev/null unless stated, 15 s timeout. Throwaway venv and npx cache under the scratchpad; nothing installed globally. Three probes rewrote throwaway files in the scratch directory (black, ruff, mdl); no repository file other than this one was touched."
---

# Held-out round 2: ARGS-VAL, ARGS-CMD, ARGS-EVO, FAM-VOC and SEAM against eleven fresh tools

## Headline

| Question | Count |
|---|---|
| 1. New failure classes (no row catches them, not a class in the Convergence table) | **2** (1 firm, 1 borderline: could be read as widening class 19) |
| 2. New MUST candidates | **1** (ARGS-CMD-25, stdin state never selects behavior) |
| 3. False positives among MUST rows (respected tool, deliberate, defensible, no existing clause covers it) | **2 rows** (ARGS-VAL-23 for pattern flags, ARGS-VAL-12 for file-list flags) |
| 4. Unclear rules and dead checks | **7 unclear rows** and **3 dead checks**, each with replacement text in section 4 |

Verdict: **not converged.** The stop condition (no new class and no new MUST) fails on one MUST candidate and one class. Every other defect found maps to an existing row.

Cell tally over the per-rule table (100 rows x 11 tools = 1100 cells): **114 VIOLATES, 160 PASS, 820 NOT APPLICABLE, 6 RULE UNCLEAR.** 44 of 100 rows drew at least one VIOLATES. MUST rows only (25 rows, 275 cells): 44 V, 72 P, 154 N, 5 U; 15 of the 25 MUST rows drew a V.

Per tool (V / P / N / U): rg 12 / 13 / 74 / 1; docker 22 / 9 / 69 / 0; uv 12 / 23 / 64 / 1; ruff 13 / 24 / 63 / 0; black 11 / 12 / 76 / 1; flask 5 / 11 / 83 / 1; pip-compile 7 / 15 / 77 / 1; httpie 12 / 12 / 76 / 0; pre-commit 4 / 18 / 78 / 0; fastapi-cli 6 / 14 / 79 / 1; markdownlint 10 / 9 / 81 / 0.

Per ruleset (V / P / N / U): ARGS-VAL 44 / 87 / 209 / 1; ARGS-CMD 27 / 33 / 192 / 1; FAM-VOC 14 / 26 / 154 / 4; SEAM 29 / 14 / 265 / 0; ARGS-EVO 0 / 0 / 253 / 0 (23 rows, 11 tools, collapsed to one row below).

How to read N: the rule has no instance on that tool, or needs an artifact these foreign tools do not have (`vocabulary.toml`, a baseline surface dump, a second release, source for spawn-site screening). All ARGS-EVO rows (23) are N for all tools for the same reason as in round 1: they diff two released surfaces and each tool exists in one version. Under G1 a foreign-tool V is an INFO line, not a finding; the table records it as V so the rule's reach is visible.

## 1. New failure classes

Strict reading. A defect that an existing row catches, or that is a new instance of classes 1 to 20 in the Convergence table, is not listed (list of rejected candidates at the end of this section).

| # | Mechanism | Instances (evidence) | Why no row catches it | Sketch of a row |
|---|---|---|---|---|
| NC8 | **Ambient input-channel state selects the verb, the target or the accepted operands.** The same argv does different things depending on whether stdin is a tty, an empty file or a pipe. An agent always runs with a non-tty stdin, so it gets the branch that the docs and the examples do not describe. | httpie: `http example.org` sends **POST** under stdin `/dev/null` or a pipe and GET on a tty or with `--ignore-stdin`; `http example.org hello=world` then fails with `Request body ... cannot be mixed` (`h1`). ripgrep: `rg foo` searches the **cwd** under `/dev/null` and **stdin** under a pipe (`r8`); the pty run also changes the layout. | UX-CLI-01 covers bare invocation only. SEAM-23 compares JSON stdout bytes on a pty and a pipe, not the behaviour. SEAM-25 covers a flag that reads stdin explicitly (`-`). ARGS-CMD-14 covers flags, not ambient state. | See ARGS-CMD-25 in section 2. |
| NC9 (borderline) | **One slot, several grammars, and the text of the value picks the branch, with silent fall-through to the wrong one.** The slot is an operand or a flag value. No marker (scheme, `./`, prefix, separate flag) tells the parser or the agent which branch ran. | uv `pip install req.txt` resolves a package called `req-txt`, `./pk` a path, `-r req.txt` a file (`u2`). markdownlint: operand `file\|directory\|glob`, so a missing path is a glob that matches nothing: `mdl --json nonexist.md` exit 0, and in `mdl --json m.md nonexist.md` the second operand is skipped without a word (`m6`). httpie: request items typed by separator (`=`, `==`, `:=`, `@`) and an optional METHOD operand detected by its text and position (`http POST example.org` works, `http example.org POST` fails, `h11`, `h2`); `--verify` is yes/no or a path (`h2`). ruff `--config` is a path or a TOML pair (`f19`). docker `inspect NAME\|ID` guesses the object type; `--format` is `json`, `table` or a Go template (`d14`). | ARGS-CMD-01 counts operand kinds and sees one. ARGS-VAL-17 and 20 cover enums and value names. ARGS-CMD-14 and NC7 cover a flag that re-types operands (class 19); here the operand re-types itself. SEAM-25 only forbids `@file` and inline JSON on document flags. Could be argued as class 19 widened from "by position or flag" to "or by content". | "A slot has one grammar. When a value can be a name, a path, a URL or an inline document, give each branch its own flag or a required marker (`./`, `file:`), and make a path that does not exist an error, never an empty match. Probe: for each operand slot whose help names two or more kinds, pass a missing path and a name that looks like a path; expect the usage class or an error that names the branch taken." SHOULD, JUDGE with a P-probe on the missing-path case. |

Candidates examined and rejected (an existing row catches them):

| Candidate | Evidence | Owner row |
|---|---|---|
| Valued flag eats the next declared flag or `--`, files rewritten | black `--exclude --check b.py` rewrote the file, exit 0 (`b1`); rg `--glob --bogus` (`r2`); mdl `-o --json` created a file named `--json` (`m2`); docker, flask, pip-compile, fastapi-cli (`d17`, `l7`, `c12`, `a1`) | ARGS-VAL-23, 29 |
| Silent priority between output-mode flags | rg `--count --json`, `--files-with-matches --count` (`r9`); docker `-q --format json` warns and drops the format (`d6`); httpie `--headers --body` prints nothing (`h5`) | ARGS-CMD-05, 14 |
| Optional value flag stores a boolean-looking word as text | ruff `--add-noqa=false` wrote `# noqa: F401 false` into the source (`f1`) | ARGS-VAL-11 (JUDGE). The row fits, but its probe set has no case for a boolean word in a free-text attached value |
| Error and finding share one exit code | ruff check missing file exit 1 (`f3`); black no-SRC exit 1 (`b3`); mdl unknown option exit 1 (`m5`) | ARGS-CMD-15 |
| Several exit codes inside one tool | docker 125 and 1, uv 2 and 1, pre-commit 2, 1 and 3, httpie always 1 (`d3`, `u15b`, `p7`, `h4`) | FAM-VOC-10, NC4 |
| Unprefixed env var | fastapi-cli `PORT` (`a2`) | SEAM-01 |
| Global flag valid before the subcommand only | `docker ps --debug` exit 125, `pre-commit` `--color` per subcommand | UX-CLI-12 (shipped) |
| Bare invocation runs a command | `pre-commit` with no argument ran `run`, exit 0, empty | UX-CLI-01 (shipped) |
| Comma split corrupts a glob | ruff `--exclude 'x/{a,b}/*.py'` (`f5`) | ARGS-VAL-14 |
| Typo or unknown rule name accepted silently | mdl `--enable NOSUCH -- m.md` (`m1`) | class 5 (silent acceptance); ARGS-VAL-33 names filters and instants only, so this is a class-5 instance without a row, not a new mechanism |
| Python traceback on a bad combination | httpie `--form a=1` (`h1`), pip-compile resolver failure | language rules |
| JSON values as strings, JSON Lines for N, array or object by operand | docker `--format json` strings and one object per line (`d6`); ruff `rule --all` array against `rule F401` object (`f6`) | JDOC-NAME-31, JDOC-SHAPE-01, ARGS-CMD-14 |

## 2. New MUST candidates

**One.** ARGS-CMD-25 (MUST, family tools that read stdin or run without a tty).

> **ARGS-CMD-25.** Read stdin only when an operand or flag says `-`. Never choose the verb, the search target, the accepted operands or the output layout from whether stdin is a tty, a pipe, an empty file or closed. The same argv with stdin `/dev/null`, an open pipe holding one byte and a pty gives the same request, the same targets and the same exit code (colour and animation stay with UX-CLI-20 and UX-CLI-21).
> **Verification, P16.** Run each command that has an operand or a mutating verb three times: stdin `/dev/null`, `printf x |`, and `script -qec` (pty). Diff the effect that matters: with `--dry-run` or an offline mode where one exists, else with a recording fixture. A difference in the verb, the target set or the exit code is a finding.
> **Why MUST.** The wrong branch is a plausible success that mutates (httpie sends POST where GET was meant) or hangs (a pipe-reading default). No other row sees it, and every agent harness runs on the branch the examples do not show. Same shape as ARGS-CMD-24.

Not MUST: NC9 (SHOULD, a JUDGE heuristic with one DET probe). Round 1's argument-side MUST rows held: VAL-33 passed on docker, uv and pip-compile with no false hit, and CMD-24 caught docker's unnamed token.

## 3. False positives among MUST rows

Excluded from the count: foreign tools reaching INFO under G1 (rg `-v`, docker `-v`, exit 2 versus 64, every `--format` spelling). Counted: a MUST row that a respected tool breaks on purpose for a reason that holds in family tools too, where neither G1 nor an exception clause already covers it.

| # | Row | Violators | The tool's reason | Verdict and clause |
|---|---|---|---|---|
| FP1 | ARGS-VAL-23 (MUST) | rg `-e/--regexp` (`r2`: `rg --regexp --count f.txt` took `--count` as the pattern) | The flag exists so that a pattern can start with `-`. The rule's only grant is `allow_hyphen_values` on the single passthrough argument. | **exception.** Append: "A flag whose documented purpose is to carry a value that may begin with `-` (a search pattern, a regex, a message) may take the next token whatever it is. Allow it on one flag per command, name it in help (`takes the next argument literally, even one starting with -`), and register it as an exemption row." |
| FP2 | ARGS-VAL-12 (MUST) | pre-commit `--files [FILES ...]` (`p2`), markdownlint `--enable <rules...>` (`m1`; its own help says to end the list with `--`) | A file list can hold thousands of names from `git diff` or `find -print0 \| xargs`; repeating a flag per file is not workable and the tools document the terminator. | **exception.** Append: "or one variadic flag per command whose help shows the terminator in Usage (`--files FILE... -- [HOOK]`) and in one example. Operands then start after `--`." Today pre-commit's `--files -- a` makes `a` the hook id (`p2`), so the exemption needs the `--` in the Usage line. |

Rows checked that held: ARGS-VAL-01 (docker, mdl real defects), VAL-10 (ruff `--add-noqa[=REASON]` is the model implementation, `f1`), VAL-21 (8 of 8 probed tools honour `--`), VAL-29 (6 real defects on 11 tools), VAL-33 (docker, uv, pip-compile reject bad instants), CMD-24 (5 of 6 probed tools name the surplus token), CMD-01 (httpie METHOD URL ITEMS is a true three-kind command), SEAM-05 (a real hit on 7 of 7 tools whose env was probed). No MUST row drew a false positive from a family-shaped tool.

## 4. Unclear rules and dead checks

### Unclear rules (7), with replacement text

The table marks 4 of these 7 rows as U cells (6 cells: CMD-01 rg, VAL-29 flask, FAM-VOC-05 black, pip-compile and fastapi-cli, FAM-VOC-22 uv). U2, U4 and U5 were decidable by judgement, so their cells carry V or P, and the wording is still a defect.

| # | Row, cells | Ambiguous words | What I had to guess | Replacement text |
|---|---|---|---|---|
| U1 | ARGS-CMD-01, rg | "program plus inputs" | Whether a search pattern is a "program". `rg PATTERN [PATH ...]`, `grep` and `jq FILTER` have the same shape. | "**program plus inputs**: the first operand is text the tool interprets (a jq filter, a search pattern, a script), and the rest are the data it runs over." |
| U2 | ARGS-VAL-01 (and its P1 probe), ruff, mdl, rg | "a MUST only on a command with no free operand slot" | On a command with an operand slot (`ruff check [FILES]`, `mdl [files]`, `rg PATTERN`) the probe never runs, yet the defect is real: `mdl --json true m.md` skips `true` without a word (`m4`), ruff warns and exits 0 (`f8`). The row passes silently. | "Run `<cmd> --x false`. On a command with no operand slot it must exit in the usage class. On a command with an operand slot it must either do the same or name `false` as an operand on stderr and exit non-zero; skipping it silently or with only a warning at exit 0 is a finding." |
| U3 | ARGS-VAL-29, flask, fastapi-cli | "so the flag reports a missing value" | Typed domains (int, enum) reject `--` as an invalid value, usage exit 2, nothing runs (`l1`, `a1`). The row says "missing value". Literal reading: V. Intent: P, because the wrapper that loses its terminator fails loudly. | "Treat `--` after a valued flag as the terminator, so the flag reports a missing value. **Fail only when the flag's domain accepts the string `--` (a string, path, pattern or free text) and the run goes on; a typed domain that rejects `--` in the usage class passes.**" |
| U4 | ARGS-VAL-21, black, pre-commit | probe `<cmd> -- -probe-value` | A command whose operand is a typed path or a hook id fails on `-probe-value` for a semantic reason (`Path '-b.py' does not exist`, `No hook with id`). The probe cannot tell that from "parsed as an option". | "P1 passes when the result or error names `-probe-value` as an operand (`does not exist`, `no hook with id`, `no match`) and fails when it names an unknown option or the run treats it as a flag." |
| U5 | SEAM-05, docker, uv, ruff, flask, pre-commit | "naming the variable" | The parser names the flag the variable backs (`invalid value 'banana' for '--no-cache'`), not the variable. | "The message contains the **variable name** (`UV_NO_CACHE`), not only the flag it feeds. A message that names only the flag is a finding." |
| U6 | FAM-VOC-22, uv | "Spell a change of working directory `-C <DIR>` with long `--directory`" | Whether a tool that has `--directory` and no `-C` violates, or only a tool that binds `-C` elsewhere. | "Where a tool exposes a working-directory change, spell it `--directory <DIR>` and bind `-C` to it unless `-C` is taken (then keep the long name only). A tool with no such flag is N/A." |
| U7 | FAM-VOC-05, black, pip-compile, fastapi-cli | "follow UX-CLI-02 and UX-CLI-08" | Whether a tool with `--version` and no `-V` violates (UX-CLI-08 decides `-V`; not read into this row). | "`-V` is a short alias of `--version` only where the tool binds it; a missing `-V` is not a finding. A bound `-v` or `-h` with another meaning is." |

### Dead checks (3)

| # | Check | How it dies | Replacement |
|---|---|---|---|
| D1 | ARGS-VAL-01 P1 (`--sw true`) | Skipped on every command that has an operand slot (rg, ruff check, black, mdl, httpie, pip-compile, uv pip install). It never runs where the defect lives (U2). | Replace as in U2. |
| D2 | ARGS-CMD-24 P15 (`<cmd> zz-surplus`) | Passes vacuously on every command whose Usage ends in a variadic operand (`FILES...`, `[files\|directories\|globs...]`, `PATTERN [PATH ...]`): there the token is a legal operand. | "Run P15 only on commands whose Usage line shows no variadic operand. On a variadic tail, run `<cmd> --x-no-such-path-zz` instead and require an error or a warning that names the missing path (ties to NC9)." |
| D3 | SEAM-23 probe string | Hard-codes `GH_PAGER=cat PAGER=cat ... 'tool --format json C'`: `--format json` and the command `C` exist on none of these tools (`--json`, `--output-format`, `--format` spelled 6 ways), so the probe fails with an argument error and is read as a PASS or a tool failure. | "`<cmd-json>` is the command line recorded for the tool's JSON mode in `vocabulary.toml [output_mode]`; run it under `script -qec` and a pipe; a usage error from the probe itself is `did-not-run`, never a pass." |

### Rows that proved their worth (one line each)

- ARGS-VAL-23 and 29: 7 of 11 tools carry a real eat-the-next-token defect; black rewrote a file with `--exclude --check` (`b1`), mdl created files named `--json` and `--` (`m2`).
- ARGS-CMD-24: docker's `accepts no arguments` omits the token; every argparse, click and clap tool names it.
- ARGS-VAL-16: 5 of 11 tools accept a repeated scalar, 2 reject it.
- SEAM-05 and SEAM-07: 3 tools break on `VAR=` (uv, ruff, pre-commit; docker, flask and fastapi-cli treat it as unset) and 7 tools accept or misname a bad env value.

## Per-rule table

Legend: **P** pass, **V** violates, **N** not applicable, **U** rule unclear. A letter is followed by evidence tags that resolve in Appendix A. Columns: rg, docker, uv, ruff, black, flask, pip-compile, httpie, pre-commit, fastapi-cli, markdownlint. Rows are the live rows of the five rulesets that bear on flags, operands, env and the flag/env seam; retired and pointer rows are omitted. ARGS-EVO-01 to 23: N for all 11 tools (one surface per tool, no second release to diff; the deprecation messages of these tools were not triggered). SEAM-14, 15, 17, 19, 23, 26, 27, 28 are in the table as all-N rows because none of the 11 tools has config provenance output, a config dump, a path-class field, a JSON byte round trip or a CI output channel.

| Rule | Sev | Check (short) | rg | docker | uv | ruff | black | flask | pip-compile | httpie | pre-commit | fastapi-cli | markdownlint |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ARGS-VAL-01 | MUST | switch rejects =true/=false; bare word handled | P r3 | V d2 | P u6 | P f8 | P b8 | P l5 | P c6 | P h3 | P p5 | P a6 | V m4 |
| ARGS-VAL-02 | SHOULD | --X/--no-X last-wins both orders | P r13 | N | N | P f2 | P b5 | N | P c7 | N | N | P a8 | N |
| ARGS-VAL-03 | SHOULD | negation only --no-X | P | N | P | P | V b5 | P | P | N | N | P | N |
| ARGS-VAL-04 | SHOULD | every --no-X has --X | N | N | V u8 | V f11 | V b10 | N | V c10 | N | N | P | N |
| ARGS-VAL-05 | SHOULD | siblings share pair set | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-VAL-06 | SHOULD | set/update tri-state | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-VAL-07 | SHOULD | third-state test (JUDGE) | V r9 | N | N | P f12 | N | N | N | V h5 | P p9 | N | N |
| ARGS-VAL-08 | SHOULD | default marker once per pair | N | N | N | N | V b11 | V l6 | V c11 | N | N | P a9 | N |
| ARGS-VAL-10 | MUST | optional value attached with = | N | N | N | P f1 | N | N | N | N | N | N | N |
| ARGS-VAL-11 | SHOULD | bare-form test (JUDGE) | N | N | N | P f1 | N | N | N | N | N | N | N |
| ARGS-VAL-12 | MUST | one argv element per flag occurrence | P | P | P | P | P | P | P | P | V p2 | P | V m1 |
| ARGS-VAL-13 | SHOULD | list flags repeat, split on comma | N | N | N | N | N | N | N | N | N | V a5 | V m1 |
| ARGS-VAL-14 | MUST | no comma split in glob/path domains | N | N | N | V f5 | N | N | N | N | N | N | N |
| ARGS-VAL-15 | SHOULD | map flag KEY=VALUE | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-VAL-16 | SHOULD | repeated scalar is usage error | V r4 | V d1 | P u6 | P f9 | V b4 | N | V c3 | V h3 | N | N | N |
| ARGS-VAL-17 | SHOULD | enum exact lowercase | P r11 | N | P u7 | N | N | N | N | P h6 | P p6 | N | N |
| ARGS-VAL-18 | SHOULD | duration/size grammar | V r14 | N | N | N | N | N | N | V h3 | N | N | N |
| ARGS-VAL-19 | SHOULD | numeric typed, bounded, 0 documented | P | V d9 | P | P f13 | P b12 | P | P | V h7 | N | P | N |
| ARGS-VAL-20 | CONSIDER | singular value names | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-VAL-21 | MUST | -- ends options | P r12 | P d16 | P u9 | P f14 | P b13 | N | N | P h6 | P p10 | N | P m8 |
| ARGS-VAL-22 | MUST | passthrough: -- mandatory, in Usage | N | V d11 | V u5 | N | N | N | N | N | N | N | N |
| ARGS-VAL-23 | MUST | valued flag never eats a declared flag | V r2 | V d17 | P u10 | P f15 | V b1 | V l7 | V c12 | P h8 | P p11 | V a1 | V m2 |
| ARGS-VAL-26 | MUST | caller value into child argv guarded | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-VAL-27 | SHOULD | python pins for argv forwarding | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-VAL-28 | SHOULD | attached form accepted | P | P | P | P | P | P | P | P | P | P | P |
| ARGS-VAL-29 | MUST | -- after a valued flag is the terminator | V r1 | V d18 | P u11 | P f16 | V b2 | U l1 | V c1 | P h6 | P p12 | V a1 | V m2 |
| ARGS-VAL-30 | SHOULD | map duplicate key policy | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-VAL-31 | SHOULD | map values raw | N | N | N | N | N | N | N | V h2 | N | N | N |
| ARGS-VAL-32 | SHOULD | no magic in map values | N | N | N | N | N | N | N | V h2 | N | N | N |
| ARGS-VAL-33 | MUST | filter/instant values validated | N | P d19 | P u12 | N | N | N | P c13 | N | N | N | N |
| ARGS-VAL-34 | SHOULD | options before and after operands | P r13 | V d11 | P u2 | P | P b13 | P | P | P h10 | P | P | N |
| ARGS-CMD-01 | MUST | one operand kind per command | U r15 | V d20 | P | P | P | N | P | V h11 | P | P | P |
| ARGS-CMD-02 | SHOULD | one form per role | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-CMD-03 | SHOULD | same operand name across siblings | N | V d21 | V u14 | N | N | N | N | N | N | N | N |
| ARGS-CMD-04 | SHOULD | required flag only for valued roles | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-CMD-05 | SHOULD | flag relations declared in parser | V r9 | V d6 | P u6 | P f12 | V b7 | N | V c2 | V h5 | P p13 | N | V m3 |
| ARGS-CMD-06 | SHOULD | leaf verbs from registry | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-CMD-07 | SHOULD | one verb per effect class | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-CMD-08 | SHOULD | update/upgrade/sync | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-CMD-09 | SHOULD | summary starts with leaf verb | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-CMD-10 | SHOULD | singular noun groups, depth <= 3 | N | P | P | P | N | N | N | N | N | N | N |
| ARGS-CMD-11 | CONSIDER | <= 30 top-level commands | N | V d22 | P | P | N | N | N | N | P | N | N |
| ARGS-CMD-12 | SHOULD | registry inverse in same group | N | N | V u15 | N | N | N | N | N | P | N | N |
| ARGS-CMD-13 | SHOULD | <= 1 convenience alias | N | V d23 | N | N | N | N | N | N | N | N | N |
| ARGS-CMD-14 | SHOULD | mode flag changes verb/shape/operand reading | V r7 | V d6 | P | V f6 | V b7 | N | N | V h1 | N | N | V m3 |
| ARGS-CMD-15 | SHOULD | one check exit contract | N | N | N | V f3 | V b3 | N | N | N | P p14 | N | V m5 |
| ARGS-CMD-16 | SHOULD | two-tier verbs share specs | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-CMD-17 | MUST | external dispatch only for non-built-in | N | P d24 | N | N | N | N | N | N | N | N | N |
| ARGS-CMD-18 | SHOULD | report commands exit 0 | N | N | N | P | P | N | N | N | P | N | P |
| ARGS-CMD-19 | SHOULD | --quiet removes stdout payload only | P r9 | V d6 | N | V f7 | V b8 | N | N | P h12 | N | N | P m9 |
| ARGS-CMD-20 | SHOULD | --diff/--fix/--write meanings | N | N | N | V f18 | P b14 | N | N | N | N | N | N |
| ARGS-CMD-22 | SHOULD | list discovered externals | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-CMD-23 | MUST | externals from absolute PATH only | N | N | N | N | N | N | N | N | N | N | N |
| ARGS-CMD-24 | MUST | operand arity declared, surplus names token | N | V d10 | P u9 | N | N | P l4 | N | P h13 | P p5 | P a7 | N |
| FAM-VOC-01 | SHOULD | vocabulary.toml pinned | N | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-02 | MUST | one flag name, one type and meaning | P | P | P | P | P | P | P | P | P | V a3 | P |
| FAM-VOC-03 | MUST | no registered forbidden synonym | V r16 | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-04 | SHOULD | one letter, one long name per tool | N | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-05 | MUST | -h -V -v follow UX-CLI-02/08 | V r17 | V d8 | P | P | U b9 | V l2 | U c14 | V h14 | P | U a10 | P |
| FAM-VOC-06 | SHOULD | --force has no short letter | N | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-07 | SHOULD | --config/--project meaning | N | V d26 | P | V f19 | P | N | P | N | P | N | P |
| FAM-VOC-09 | SHOULD | --locked/--offline/--frozen | N | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-10 | SHOULD | one usage exit class on every path | P | V d3 | V u15b | P | V b3 | P | P | V h4 | V p7 | P | V m5 |
| FAM-VOC-11 | SHOULD | check scripts gate by default | N | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-12 | SHOULD | one value name per flag | N | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-13 | SHOULD | same-concept test (process) | N | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-19 | SHOULD | domain terms | N | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-22 | SHOULD | -C/--directory | N | N | U u16 | N | N | N | N | N | N | N | N |
| FAM-VOC-23 | SHOULD | --no-input on prompting commands | N | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-24 | SHOULD | registered high-frequency flags | N | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-25 | SHOULD | letter census (process) | N | N | N | N | N | N | N | N | N | N | N |
| FAM-VOC-26 | SHOULD | --dry-run boolean | N | N | P | N | N | N | P | N | N | N | N |
| SEAM-01 | MUST | env name derived from flag/key | N | P d4 | V u1 | P f4 | N | P l8 | N | N | N | V a2 | N |
| SEAM-02 | SHOULD | one env per setting | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-03 | SHOULD | config key = flag words | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-04 | SHOULD | negation as x=false in config | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-05 | MUST | invalid env rejected, names variable | V r10 | V d4 | V u1 | V f4 | N | V l1 | V c4 | N | V p3 | P a2 | N |
| SEAM-06 | SHOULD | boolean env set 1/0 true/false yes/no on/off | N | N | V u1 | N | N | V l1 | N | N | N | N | N |
| SEAM-07 | SHOULD | VAR= equals unset | N | P d4 | V u1 | V f4 | N | P l1 | N | N | V p3 | P a2 | N |
| SEAM-08 | MUST | env resolved before conflict check | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-09 | SHOULD | list env grammar | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-10 | SHOULD | layer order | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-11 | SHOULD | no parser env binding or default | N | N | V u1 | V f4 | N | N | N | N | N | V a2 | N |
| SEAM-12 | SHOULD | list merge mode | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-13 | SHOULD | per-call off for env-backed boolean | N | N | V u3 | V f8 | N | N | N | N | N | N | N |
| SEAM-16 | SHOULD | help annotations [env: X] | N | V d4 | P u1 | P f4 | N | N | N | N | N | N | N |
| SEAM-18 | SHOULD | --no-config / TOOL_NO_CONFIG | P r10 | N | N | N | N | N | P c15 | N | N | N | N |
| SEAM-20 | MUST | --format plain|json global, --json alias | V r18 | V d14 | V u17 | V f20 | N | N | N | N | N | N | V m10 |
| SEAM-21 | SHOULD | human format named plain | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-22 | MUST | -o is destination path only | V r19 | N | N | N | N | N | P c16 | P h15 | N | N | P m11 |
| SEAM-24 | SHOULD | no embedded query/template flag | N | V d14 | N | N | N | N | N | N | N | N | N |
| SEAM-25 | SHOULD | document flags: PATH or -, no @file/inline | N | N | N | V f19 | N | N | N | V h2 | N | N | N |
| SEAM-14 | SHOULD | config dump, path, JSON-byte or CI rows: not decidable on these tools | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-15 | MUST | config dump, path, JSON-byte or CI rows: not decidable on these tools | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-17 | SHOULD | config dump, path, JSON-byte or CI rows: not decidable on these tools | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-19 | SHOULD | config dump, path, JSON-byte or CI rows: not decidable on these tools | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-23 | MUST | config dump, path, JSON-byte or CI rows: not decidable on these tools | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-26 | MUST | config dump, path, JSON-byte or CI rows: not decidable on these tools | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-27 | SHOULD | config dump, path, JSON-byte or CI rows: not decidable on these tools | N | N | N | N | N | N | N | N | N | N | N |
| SEAM-28 | SHOULD | config dump, path, JSON-byte or CI rows: not decidable on these tools | N | N | N | N | N | N | N | N | N | N | N |

## Appendix A: evidence log

Tags are per tool. Each entry gives the command and what it printed or exited with. Exit codes are the tool's own. `stdout` is empty unless stated.

### rg: ripgrep 14.1.1 (the build embedded in Claude Code, invoked as `rg`)

- `r1` `rg --glob -- foo f.txt` exit 0, prints `foo true`: `--` was taken as the glob value
- `r2` `rg --glob --bogus foo f.txt` exit 0 (undeclared flag eaten); `rg --glob --no-line-number foo f.txt` exit 0; `rg --regexp --count f.txt` exit 1, no output (`--count` became the pattern)
- `r3` `rg --line-number=false foo f.txt` exit 2 `unexpected argument for option '--line-number': "false"`; `rg -n true f.txt` exit 0 (`true` is the pattern, a free slot)
- `r4` `rg --max-count 1 --max-count 2 foo f.txt` exit 0, no error
- `r6` `rg --colum foo f.txt` exit 2 `unrecognized flag --colum`, suggests `--column` (no prefix inference)
- `r7` `rg --files f.txt` prints `f.txt` (operand is a path); `rg f.txt` exit 1 (operand is a pattern); `rg foo -e bar f.txt` prints `f.txt:bar`, stderr `rg: foo: No such file or directory`, exit 2 (the first operand was re-typed from pattern to path by `-e`)
- `r8` `rg foo </dev/null` searches the cwd (`f.txt:foo true`); `echo 'foo pipe' | rg foo` searches stdin (`foo pipe`); `echo 'foo p' | rg --json foo` reports path `<stdin>`; on a pty (`script`) output gains a heading layout (`f.txt` then `1:foo true`)
- `r9` `rg --count --json foo f.txt` exit 0 prints JSON Lines, `--count` ignored; `rg --files-with-matches --count foo f.txt` exit 0 prints `1`; no conflict error. `rg --quiet foo f.txt` exit 0 empty, `rg --quiet nomatch f.txt` exit 1
- `r10` `RIPGREP_CONFIG_PATH=/nonexist rg foo f.txt` exit 0 plus a warning on stderr; `--no-config` is listed in `rg -h`
- `r11` `rg --color=ALWAYS foo f.txt` exit 2 `choice 'ALWAYS' is unrecognized`; `rg --sort banana` exit 2
- `r12` `rg -- --x f.txt` exit 0, prints `--x`
- `r13` `rg foo f.txt -n` exit 0 `1:foo true`; `rg --line-number --no-line-number foo f.txt` exit 0
- `r14` `rg --max-filesize 1x foo f.txt` exit 2, grammar is digits plus `K`, `M` or `G` (not `KiB`)
- `r15` `rg -h` Usage `rg [OPTIONS] PATTERN [PATH ...]`
- `r16` `rg -h`: `-j, --threads=NUM` (a registered forbidden synonym)
- `r17` `rg -h`: `-v, --invert-match`
- `r18` `rg -h`: `--json` switch only, no `--format`
- `r19` `rg -h`: `-o, --only-matching`

### docker: docker 29.10.0 (Go, cobra and pflag)

- `d1` `docker ps --last 1 --last 2` exit 0 lists 2 rows (last wins)
- `d2` `docker ps --all=false --help` accepted (pflag); `docker ps --quiet=banana` exit 125 `strconv.ParseBool: parsing "banana"`
- `d3` usage-class codes: unknown flag 125, bad value 125, `docker ps extra` 1, `docker nosuch` 1, `docker --log-level banana version` 1, `docker image bogus` 1
- `d4` `DOCKER_CLI_HINTS=banana docker version` exit 0 silently; `DOCKER_API_VERSION=banana docker ps` exit 1 `invalid API version`; `DOCKER_CLI_HINTS=` exit 0; env names `DOCKER_HOST`, `DOCKER_CONTEXT`, `DOCKER_CONFIG` follow the flags; `docker --help` shows no `[env:]` annotation
- `d6` `docker ps -q --format json` exit 0 prints IDs, stderr `WARNING: Ignoring custom format, because both --format and --quiet are set`; `docker image ls --format json` prints JSON Lines with string-typed counts (`"Containers":"0"`)
- `d8` `docker -v` prints `Docker version 29.10.0`
- `d9` `docker ps --last -1` exit 0, all rows (sentinel value)
- `d10` `docker ps extra` exit 1 `'docker ps' accepts no arguments` (the token `extra` is not named); `docker image ls a b` exit 1 `requires at most 1 argument`
- `d11` help only (not run): `docker run [OPTIONS] IMAGE [COMMAND] [ARG...]`, `docker exec [OPTIONS] CONTAINER COMMAND [ARG...]`; no `--` in Usage
- `d14` `docker context ls --format json` JSON Lines, `--format table` a table; `docker inspect --help`: `--format` takes `json` or a Go template; no global `--format plain|json`
- `d16` `docker -- ps` works; `docker version -- --format x` exit 1 `accepts no arguments`
- `d17` `docker ps --last --quiet` exit 125 `invalid argument "--quiet"` (declared flag eaten)
- `d18` `docker ps --last -- 1` exit 125 `invalid argument "--"` (terminator consumed as the value)
- `d19` `docker events --since banana` exit 1 `failed to parse value as time or duration`; `docker ps --filter status=banana` exit 1 daemon error
- `d20` help only: `docker network connect NETWORK CONTAINER` (two operand kinds); `docker cp CONTAINER:SRC_PATH DEST_PATH|-` (direction decided by which side holds the colon)
- `d21` help only: `image pull NAME[:TAG|@DIGEST]`, `image rm IMAGE [IMAGE...]`, `image ls [REPOSITORY[:TAG]]`, `tag SOURCE_IMAGE[:TAG] TARGET_IMAGE[:TAG]`
- `d22` `docker --help` lists 13 common, 11 management and 1 swarm command plus about 30 more (above 30)
- `d23` `docker ps --help` Aliases: `docker container ls, docker container list, docker container ps, docker ps`
- `d24` `docker nosuch` exit 1 `unknown command`, no PATH lookup
- `d26` `docker --help`: `--config string  Location of client config files` (a directory, not a file)

### uv: uv 0.13.9 (Rust, clap)

- `u1` `UV_OFFLINE=` exit 2 `invalid value ``: expected a boolish value`; `UV_OFFLINE=banana` exit 2 names the variable; `UV_NO_CACHE=banana` exit 2 names `--no-cache` only; `UV_PYTHON_DOWNLOADS=banana` exit 1; `UV_INDEX_STRATEGY=banana uv cache dir` exit 0; `UV_OFFLINE` accepts `y n t TRUE on yes 1` (exit 0) and rejects ` 1` and `2`; `uv --help` shows `[env: UV_OFFLINE=]` on 14 flags (clap env binding); `--directory` is backed by `UV_WORKING_DIR`
- `u2` `uv pip install ... flask -r req.txt` and `-r req.txt flask` both accepted; `uv pip install ... req.txt` resolves `req-txt` as a package name; `./pk` as a path (exit 1, not a project)
- `u3` `uv --offline=false cache dir` exit 2 `unexpected value 'false'`; help lists no `--no-offline`
- `u5` help: `uv run [OPTIONS] [COMMAND]`, `uv tool run [OPTIONS] [COMMAND]` (no `--` in Usage); `uv run python --no-project --version` exit 2 `Unknown option: --no-project` (forwarded to python); `uv format [OPTIONS] [-- <EXTRA_ARGS>...]` shows `--`
- `u6` `uv cache dir --verbose --quiet` exit 2 `cannot be used with`; `--python a --python b` exit 2 `cannot be used multiple times`; `--quiet=false` exit 2
- `u7` `uv --color=ALWAYS cache dir` exit 2 (exact-case enum)
- `u8` `uv --help`: `--no-progress`, `--no-python-downloads`, `--no-cache` with no positive twin, each with an env var
- `u9` `uv cache dir extra` exit 2 `unexpected argument 'extra' found`; `uv cache dir -- extra` exit 2 names `extra`
- `u10` `uv --directory --offline cache dir` exit 2 `a value is required for '--directory'`
- `u11` `uv --directory -- cache dir` exit 2 (terminator honoured)
- `u12` `uv pip list --exclude-newer banana` exit 2 `could not be parsed`
- `u14` help: `uv add <PACKAGES>`, `uv remove <PACKAGES>...`, `uv pip install <PACKAGE>`, `uv tool install <PACKAGE>`, `uv pip show [PACKAGE]...`
- `u15` help: `uv tool install <PACKAGE>` against `uv tool uninstall <NAME>...` (the inverse renames its operand)
- `u15b` clap errors exit 2; `UV_PYTHON_DOWNLOADS=banana` exit 1; `uv version` outside a project exit 2 with a hint
- `u16` `uv -C cache dir` exit 2; the long form `--directory` exists, no `-C`
- `u17` `uv pip list --format json` and `uv python list --output-format json` (two spellings); `uv pip freeze --format json` exit 2 unsupported

### ruff: ruff 0.17.5 (Rust, clap)

- `f1` `ruff check --add-noqa=false a.py` exit 0 and wrote `# noqa: F401 false` into a.py; `--add-noqa a.py` wrote `# noqa: F401`; help `--add-noqa[=<REASON>]`
- `f2` `ruff check a.py --no-fix --fix` fixed the file; `--fix --no-fix` did not (last wins)
- `f3` `ruff check nonexist.py` exit 1 (E902 on stdout, the code of a finding); `ruff format --check nonexist.py` exit 2; `ruff format --check c.py` (unformatted) exit 1
- `f4` `RUFF_NO_CACHE=` exit 2 `a value is required for '--no-cache'`; `RUFF_NO_CACHE=banana` and `RUFF_OUTPUT_FORMAT=banana` exit 2, naming the flag only; help `[env: RUFF_NO_CACHE=]`
- `f5` `ruff check --exclude 'x/{a,b}/*.py' --show-settings c.py` exit 2 `error parsing glob '.../x/{a'` (the value was split on the comma)
- `f6` `ruff rule --all --output-format json` prints an array; `ruff rule F401 --output-format json` prints an object
- `f7` `ruff check --output-format=json --quiet` still prints the JSON; `ruff format --check --quiet` still prints the diff
- `f8` `ruff check --no-cache=false` exit 2; `ruff check --no-cache false c.py` exit 0 with `warning: Failed to lint false`; `--no-cache` has an env var and no `--cache`
- `f9` `ruff check --line-length 10 --line-length 20` exit 2 `cannot be used multiple times`
- `f11` `ruff check --help`: `--no-cache` has no `--cache` twin, only `[env: RUFF_NO_CACHE=]`
- `f12` `ruff check --exit-zero --exit-non-zero-on-fix` exit 2 `cannot be used with`
- `f13` `ruff format --line-length=0` exit 2 `between 1 and 65535`; `--line-length banana` exit 2
- `f14` `ruff check -- --a.py` treats `--a.py` as a file (E902, exit 1)
- `f15` `ruff check --select --output-format json a.py` exit 2 `a value is required`
- `f16` `ruff check --select -- a.py` exit 2 `a value is required`
- `f18` `ruff check a.py --diff -q` exit 1 with the diff
- `f19` `--config` takes a `.toml` path or a TOML `KEY = VALUE` pair (error tip); it means a file in some tools and an override here
- `f20` `--output-format` takes 12 values including `json` and `json-lines`; no `--format`

### black: black 26.12.0 (Python 3.14.7, click 8.5.1)

- `b1` `black --exclude --check b.py` exit 0 `reformatted b.py`: the file was rewritten and `--check` was taken as the regex
- `b2` `black --exclude -- b.py` exit 0 `1 file left unchanged` (`--` taken as the regex)
- `b3` click usage errors exit 2; `black --check` with no SRC exit 1; `--line-ranges banana` exit 1; `--required-version 0` exit 1; `--check` on a file that would change exit 1
- `b4` `black --line-length 5 --line-length 99 --check b.py` accepted
- `b5` help: `--fast / --safe` (negation spelled `--safe`), `--color / --no-color`; `--safe --fast` and `--fast --safe` both accepted
- `b7` `black -c 'x  = 1' b.py --check` exit 1 `'SRC' and 'code' cannot be passed simultaneously` (hand-written relation; `-c` also changes how operands are read)
- `b8` `black --check=false b.py` exit 2 `does not take a value`; `black --check true b.py` exit 2 `Path 'true' does not exist`; `black --check --diff -q b.py` still prints the diff, exit 1
- `b9` `black -V` exit 2 `No such option`; `-v` is `--verbose`
- `b10` help: `--no-cache` has no `--cache`
- `b11` help: `--color / --no-color  Show (or do not show) colored diff.` no default marker
- `b12` `black --line-length 0` exit 2 `not in the range x>=1`; `banana` exit 2
- `b13` `black --check -- -b.py` exit 2 `Path '-b.py' does not exist` (operand, not option); `black b.py --check` and `black --diff b.py --color` accepted
- `b14` `black --diff b.py` (file would change) exit 0

### flask: flask 3.1.3 (click 8.5.1)

- `l1` `flask routes --sort --` exit 2 `'--' is not one of 'endpoint', ...` (consumed, then rejected by the enum); `FLASK_DEBUG=banana` exit 2 names `--debug` only; the boolean env set also accepts `t f y n` and the empty string; `FLASK_DEBUG=` is accepted as false; `FLASK_APP=nosuch` exit 2
- `l2` `flask run --help`: `-h, --host TEXT` (so `-h` is not help); `flask -v` and `-V` exit 2
- `l4` `flask routes extra` exit 2 `Got unexpected extra argument (extra)`
- `l5` `flask routes --all-methods=false` exit 2 `does not take a value`; `--all-methods true` exit 2 `unexpected extra argument (true)`
- `l6` help: `--debug / --no-debug  Set debug mode.` no default marker
- `l7` `flask --app app routes --sort --all-methods` exit 2 (declared flag eaten as the value)
- `l8` `FLASK_APP` for `--app`, `FLASK_DEBUG` for `--debug`, `FLASK_RUN_PORT` for `run --port`

### pip-compile: pip-compile 7.7.0 (pip-tools, click 8.5.1)

- `c1` `pip-compile --dry-run --no-index --output-file -- in.in` proceeds to the resolver (exit 1, traceback): `--` taken as the file name; `--extra -- in.in` exit 2 `--extra has effect only with setup.py` (`--` taken as the value)
- `c2` `pip-compile --dry-run --no-index -v -q in.in` accepted (exit 1 only from the resolver)
- `c3` `--max-rounds 1 --max-rounds 2` accepted
- `c4` `PIP_COMPILE_NO_INDEX=banana pip-compile --dry-run in.in` exit 0, resolved from the index (value silently ignored)
- `c6` `--emit-index-url=true` exit 2 `does not take a value`; `--generate-hashes=false` exit 2
- `c7` `--header --no-header in.in` accepted
- `c10` help: `--no-index` and `--no-config` have no positive twin
- `c11` help: `--header / --no-header  Add header to generated file` no default marker
- `c12` `pip-compile --dry-run --no-index --output-file --quiet in.in` proceeds (the flag was eaten as the file name)
- `c13` `--uploaded-prior-to banana` exit 2
- `c14` `pip-compile -V` exit 2; only `--version`; `-h`, `-v`, `-q` bound
- `c15` help: `--no-config  Do not read any config file.`
- `c16` help: `-o, --output-file FILENAME`

### httpie: httpie 3.2.4 (Python 3.14.7, argparse)

- `h1` stdin is `/dev/null`: `http --offline example.org` sends POST; with `--ignore-stdin` it sends GET; on a pty it sends GET and prints ANSI colour although `NO_COLOR=1`; `echo '{"a":1}' | http --offline example.org` sends POST; with a non-tty stdin `http --offline example.org hello=world` exit 1 `Request body (from stdin, --raw or a file) and request data (key=value) cannot be mixed`; `--ignore-stdin example.org --form a=1` exit 1 with a Python traceback
- `h2` request items are typed by their separator (`=`, `==`, `:=`, `@`); `b=@nonexist` reads a file (exit 1 `No such file`); `--verify banana` exit 0 (yes/no or a CA bundle path)
- `h3` `--json=false` exit 1 `ignored explicit argument 'false'`; `--timeout 1 --timeout 2` accepted; `--timeout banana` exit 1; `--timeout SECONDS` is a unitless float; `--pret none` accepted (prefix abbreviation)
- `h4` every usage rejection exits 1 (flag, value, operand), not 2
- `h5` `http --offline example.org --headers --body` exit 0, empty stdout; `--quiet --verbose` accepted; the stdin versus key=value clash is a hand-written check
- `h6` `--pretty=NONE` exit 1 (exact-case enum); `--print -- example.org` exit 1 `expected one argument`; `http --offline -- example.org` works
- `h7` `--max-redirects -1` accepted
- `h8` `http --offline --ignore-stdin --print --headers example.org` exit 1 (flag not eaten)
- `h10` `http --offline --ignore-stdin example.org --form b:=2` parsed (options after operands accepted)
- `h11` help: `http [METHOD] URL [REQUEST_ITEM ...]`; `http POST example.org` and `http post example.org` work, `http example.org POST` exit 1 `'POST' is not a valid value`
- `h12` `http --offline example.org --quiet --verbose` exit 0, no stdout
- `h13` `http --offline a b c` exit 1 `argument REQUEST_ITEM: 'c' is not a valid value` (names the token)
- `h14` help: `-h` is `--headers`; `-V` exit 1
- `h15` help: `-o, --output FILE`

### pre-commit: pre-commit 4.7.0 (Python 3.14.7, argparse)

- `p2` usage `pre-commit run [--all-files | --files [FILES ...]]` (zero-or-more flag value); `pre-commit run --files -- a` then treats `a` as the hook id
- `p3` `PRE_COMMIT_COLOR=` exit 2 and `PRE_COMMIT_COLOR=banana` exit 2, both `argument --color: invalid use_color value` (the variable is not named); `pre-commit sample-config --color=ALWAYS` exit 2
- `p5` `pre-commit sample-config extra` exit 2 `unrecognized arguments: extra`; `pre-commit run --all-files=false` exit 2; `pre-commit clean extra` exit 2
- `p6` `pre-commit sample-config --color=ALWAYS` exit 2
- `p7` usage errors exit 2; `pre-commit run --from-ref a` exit 1 (hand-written `Specify both`); `run --from-ref a --to-ref b` exit 3 (`CalledProcessError`)
- `p9` `pre-commit run --all-files --files` exit 2 (mutually exclusive group)
- `p10` `pre-commit run -- --all-files` exit 1 `No hook with id '--all-files'` (operand)
- `p11` `pre-commit run --config --all-files` exit 2 (flag not eaten)
- `p12` `pre-commit run --files -- a` exit 1 `No hook with id 'a'` (terminator honoured)
- `p13` usage shows `[--all-files | --files [FILES ...]]` (relation declared)
- `p14` `pre-commit validate-config nonexist.yaml` exit 1, distinct from usage exit 2

### fastapi-cli: fastapi-cli 0.0.34 (typer 0.29.3, click 8.5.1; run as `python -m fastapi_cli`)

- `a1` `dev --host --port 5` exit 1 (`--port` taken as the host, then `Path does not exist 5`); `dev --entrypoint --verbose` exit 1 (flag eaten); `dev --host -- nosuch.py` exit 1 (`--` taken as the host); `run --port -- x.py` exit 2 (`--` taken as the port)
- `a2` `PORT=banana dev` exit 2 `Invalid value for '--port' (env var: 'PORT')` (unprefixed variable `PORT`); `PORT=` behaves as unset; help shows `[env var: PORT]`
- `a3` help: root `--verbose / --no-verbose` (pair) and leaf `--verbose -v` (switch) share one name; the root also has the boolean `--version`
- `a5` help: `--forwarded-allow-ips <str>  Comma separated list` is a scalar string
- `a6` `dev --reload=false` exit 2 `does not take a value`; `dev --por 5` exit 2 suggests `--port`
- `a7` `dev nosuch.py extra` and `run nosuch.py extra` exit 2 `Got unexpected extra argument(s) (extra)`
- `a8` `dev --reload --no-reload --port x` parses (only `--port` fails)
- `a9` help: `--reload --no-reload  [default: reload]`
- `a10` root `-v` exit 2; leaf `-v` is `--verbose`; no `-V`

### markdownlint: markdownlint-cli 0.50.1 (Node 26, commander 15.1.0; run as `mdl`)

- `m1` `mdl --disable MD012 m.md` exit 0, prints the usage on stdout (the variadic `--disable <rules...>` ate `m.md`); `mdl --enable NOSUCH m.md` same; `mdl --enable NOSUCH -- m.md` exit 1 (unknown rule name silently accepted)
- `m2` `mdl -o --json m.md` exit 1 and created a file named `--json`; `mdl -o -- m.md` created a file named `--`; `mdl -c --json m.md` exit 4 `Cannot read or parse config file '--json'`
- `m3` `mdl --stdin m.md` exit 0 prints the usage (hand-written relation; `--stdin` also changes how operands are read)
- `m4` `mdl --json true m.md` exit 1 (lint of m.md; `true` silently treated as a glob that matches nothing); `mdl --json=false m.md` exit 1 `unknown option`
- `m5` exit 1 for findings, `unknown option`, a missing option argument and `-i` with no value; exit 4 for a config error
- `m6` `mdl --json nonexist.md` exit 0 `No matching files found`; `mdl --json m.md nonexist.md` lints `m.md` and skips `nonexist.md` silently (operand typed `file|directory|glob`)
- `m8` `mdl -- -m.md` exit 0 `No matching files found` (operand, not option)
- `m9` `mdl --quiet m.md` empty output, exit 1 (same code as without)
- `m10` `mdl --json m.md` writes the JSON array to stderr; no `--format`
- `m11` help: `-o, --output <outputFile>` (destination)

