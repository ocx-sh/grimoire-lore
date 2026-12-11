---
title: "Held-out round: the four argument rulesets applied literally to six tools outside the fleet"
agent: held-out reviewer, program clijson wave 2 (sonnet worker, one pass)
model: claude-sonnet-5-5
date: 2026-12-11
program: clijson
rulesets_under_test: ARGS-VAL (27 rows), ARGS-CMD (17), ARGS-EVO (18), FAM-VOC (20), SEAM (28 rows, all read for flags and env)
tools:
  - "git 2.43.0 (C, parse-options)"
  - "gh 2.105.0 (Go, cobra and pflag)"
  - "jq 1.7 (C, hand-written argv loop)"
  - "npm 11.20.0 (Node 26.13.1, nopt-style config parser)"
  - "pip 26.3 (Python 3.14.10, optparse)"
  - "cargo 1.100.1 (Rust, clap 4 plus hand-coded layers)"
method: "Read the five rulesets in full. For each tool: root help, then 8 or more subcommands (git 14, gh 20 groups plus 5 leaves, npm 19 plus 6, pip 16, cargo 14, jq has none), then single-purpose probes (switch with =false and with a bare word, prefix abbreviation, option after operand, -- handling, repeated scalar, value-taking flag followed by a flag, invalid and empty env values, layer order, redaction canaries, pty versus pipe). Every probe ran black-box in a scratch directory, with HOME, XDG_CONFIG_HOME and CARGO_HOME under the scratchpad, NO_COLOR=1, stdin from /dev/null and a 15 s timeout. No repository file was touched except this one."
---

# Held-out round: ARGS-VAL, ARGS-CMD, ARGS-EVO, FAM-VOC and SEAM against git, gh, jq, npm, pip and cargo

## Headline

| Question | Count |
|---|---|
| 1. False positives: MUST rows that respected tools violate on purpose | **17 of 42 MUST rows** (15 entries), plus 8 SHOULD or CONSIDER rows that 0 of the applicable tools follow |
| 2. Unclear rules: rows that could not be applied literally without guessing | **10 rows (22 cells)**, plus 5 rows whose cell was decidable but whose wording needs a fix |
| 3. New failure classes no row catches | **7** |
| 4. Dead checks: cannot run as written, or pass on a violating tool | **10** |
| 5. Rules that proved their worth: real defect with a concrete failure | **15 entries** (13 defects, 1 respected-rows bundle, 1 model) |

Cell tally over the full table (110 rows x 6 tools = 660 cells): **139 VIOLATES, 135 PASS, 364 NOT APPLICABLE, 22 RULE UNCLEAR.** Per tool (V / P / N / U): git 27 / 21 / 57 / 5, gh 25 / 18 / 63 / 4, jq 8 / 11 / 89 / 2, npm 30 / 24 / 53 / 3, pip 21 / 30 / 56 / 3, cargo 28 / 31 / 46 / 5. Per ruleset (V / P / N / U): ARGS-VAL 43 / 56 / 57 / 6, ARGS-CMD 23 / 34 / 32 / 13, ARGS-EVO 4 / 1 / 103 / 0, FAM-VOC 28 / 14 / 76 / 2, SEAM 41 / 30 / 96 / 1.

How to read the N count. N is not "unmeasured". It means the rule has no instance on that tool, or cannot be decided black-box:
- 27 rows are N for all six tools. They need a family artifact (`vocabulary.toml`, a baseline surface dump, a stability document, a check-script corpus, a JSON schema, `@file` handling) or are process rules ("same-concept test", "cite with first version").
- ARGS-EVO is 103 N of 108 cells because the rules diff two released surfaces and each installed tool exists in one version only. The 5 decidable EVO cells came from deprecation messages seen in passing (git `--set-upstream`, npm `--production`, cargo `-C` and `--out-dir`).
- jq has no subcommands and no config layers, so every ARGS-CMD row and most SEAM rows are N for it.

## Scope and disclosures

- Tools picked for framework diversity: parse-options (git), cobra (gh), hand-rolled (jq), nopt-style (npm), optparse (pip), clap (cargo). `rg`, `kubectl` and `terraform` are not installed. `docker` (cobra), `uv` and `ruff` (clap) are installed and were skipped as framework duplicates.
- gh was run with a fake token. Six early probes passed `-R x/y` and reached api.github.com, which answered 401. No later probe did. No side effect.
- Not verified offline and marked in the table with the tag that shows what was seen: gh `--label strings` splitting on commas (ARGS-VAL-14 V is from the pflag type name, not from a run); gh `GH_DEBUG=banana` meaning "on" (verified through debug lines on stderr); everything that needs a GitHub repo.
- The two ARGS-CMD verb tallies (T1 in Appendix C) use the registry in `cliarg-command-shape.md`. Leaf lists come from `git help -a`, a walk of 43 gh groups, `npm --help`, `pip --help` and a curated list of cargo built-ins.

## 1. False positives

A false positive here is a MUST row that a respected, widely used tool violates on purpose, for a reason that holds in that tool's domain. 17 of the 42 MUST rows have at least one such entry. Each line gives the tool's reason and my verdict: **exception** (add a clause), **scope** (say the row binds family tools only), **soften** (MUST to SHOULD or baseline-only) or **keep** (the exemption mechanism already covers it).

| # | Row (sev) | Violators | The tool's reason | Verdict and text |
|---|---|---|---|---|
| FP1 | ARGS-VAL-01 (MUST) | git, gh, jq, npm, pip (5 of 6) | gh and every pflag tool accept `--draft=false` by design. gh's own help says "To toggle a setting off, use the `--<flag>=false` syntax" (H2), because gh has no `--no-X` pairs. git, pip and jq reject `--sw=false` but cannot reject `--sw true`: a bare word after a switch is an ordinary operand (git `status` pathspec `true`, g02; pip surplus operand, p03). | **exception.** The rule already allows cobra "if the tool declares that grammar". Add: "the `--x false` form is a MUST only on a command with no free operand slot; elsewhere help must not render the switch as `[=true\|false]`". |
| FP2 | ARGS-VAL-10 (MUST) | cargo (deliberate), npm (defect) | cargo `-p [<SPEC>]`, `--bin [<NAME>]`, `--example`, `--test`, `--bench`, `--target [<TUPLE>]` (C1): the space form is the documented one in every CI line, and the bare form lists candidates ("requires a SPEC format value, which can be any package ID"). `require_equals` would break all of them. | **keep** for new flags. Existing flags go through an exemption row; say so in the rule. npm is a real hit (`--json false`, n02). |
| FP3 | ARGS-VAL-12 (MUST) | jq | `--arg name value`, `--argjson`, `--rawfile`, `--slurpfile` are fixed arity 2 and the help names both elements (J1). The only exception in the rule is argparse `nargs=2` with a tuple metavar. | **exception.** "or a fixed arity N>1 whose help line names every element, in any framework". |
| FP4 | ARGS-CMD-01 (MUST) | git, gh, jq | git `log [<revision-range>] [--] <path>...`: `--` disambiguates revision from path (documented in gitcli). gh `release create [<tag>] [<filename>...]`, `repo clone <repository> [<directory>]` (U1, U2). jq `<filter> [file...]`: the first operand is a program, the rest is data. The pair allowlist is closed and has no category for these. | **exception.** Pinned categories: program plus inputs, subject plus optional placement, revision then pathspec behind `--`. |
| FP5 | ARGS-CMD-06 (MUST) | all 5 tools with subcommands | Outside the registry and noun list: git 37 of 44 leaves, gh 76 of 98, npm 57 of 72, cargo 22 of 38, pip 9 of 18 (T1). Forbidden-synonym hits: git 8 (`rm clone diff fetch switch restore gc describe`), gh 11, npm 8, cargo 4 (`new run fetch info`), pip 2 (`download freeze`). Domain verbs (`commit`, `rebase`, `yank`, `dedupe`, `doc`) do not fit a 45-verb registry, and the `local verbs` table would hold 9 to 76 entries, which makes it the vocabulary. | **soften.** Keep the forbidden-synonym check MUST for new leaves, run as a diff against a baseline (the FAM-VOC-13 pattern). The first-run "outside registry" report becomes INFO. |
| FP6 | FAM-VOC-02 (MUST) | cargo | `cargo install --version <VERSION>` (C1) is a valued `--version` beside the root boolean. It names the crate version to install and predates the rule by a decade. | **keep.** The rule already says "no new flag"; add that foreign precedent needs an exemption row, not a rename. |
| FP7 | FAM-VOC-03 (MUST) | git, gh, npm, pip, cargo | The registry's forbidden synonyms are the natural words of other domains: `--package` and `--manifest-path` in cargo, `--ref` in gh `workflow run` (H6), `--threads` in git `grep` (G2), `--silent` in npm (n29). pip `--user` means user-site scope in a three-level scope model (user, site, global), which is not the family's `--global` plus `--user` split. | **scope.** "Forbidden lists bind tools in the family. For a foreign tool a hit is INFO (vocabulary difference)." Drop `--user` from `--global`'s forbid list or qualify it. |
| FP8 | FAM-VOC-04 (MUST) | all 6 | By construction: the registered letters belong to the family, so any foreign tool binds them differently (`-p` is cargo package, family platform; `-i` is pip index-url, family identifier). The check that does catch hazards is the other half: one letter, two meanings inside one tool (git `-n`, gh `-t`, cargo `-f`; see section 5). | **soften by splitting.** 04a MUST, tool-local: no letter bound to two long names in one tool. 04b MUST for family tools only: bound letters follow the registry. |
| FP9 | FAM-VOC-08 (MUST) | git | `git commit --dry-run` exits 1 when nothing is staged (s30) because it reports what the real command would do. `git diff --check` exits 2 (s28), documented. | **exception.** "or the exit code the real command would return, documented in help". |
| FP10 | FAM-VOC-14, 15, 17 (3 MUST rows) | cargo (`id`, `file_name`, `line_start`, C2, C3), npm (`integrity`, `shasum`, N4) | These are borrowed external vocabularies: cargo's diagnostic format is rustc's, npm's `integrity` is the SRI field. The rows have no scope clause, unlike JDOC-NAME's ledger for borrowed subtrees. | **scope.** "Applies to documents the family tool authors. Borrowed external formats go in the JDOC-NAME ledger." |
| FP11 | SEAM-01 (MUST) | cargo | Env names come from the sectioned config key, not the flag: `--color` is `CARGO_TERM_COLOR` (`term.color`), `--jobs` is `CARGO_BUILD_JOBS`, `--offline` is `CARGO_NET_OFFLINE`, `--quiet` is `CARGO_TERM_QUIET` (c12, c14, s01). One key feeds file, env and `--config`. | **exception.** Text in section 2 (U10). |
| FP12 | SEAM-05 (MUST) | git, gh | `GIT_TRACE`, `GIT_NO_REPLACE_OBJECTS`, `GH_DEBUG` are presence-class or "any other value means on" variables by their own documentation (g39, g40, s18). The rule lists only `NO_COLOR` and `FORCE_COLOR` as presence-class. npm (warn and continue, n07, n22) is a real hit. | **exception.** Allow presence-class vars that are listed with their documented semantics. |
| FP13 | SEAM-10 (MUST) | cargo | `--config term.color=...` beats `CARGO_TERM_COLOR=never` (s31: env says never, output is colored). `--config` is a per-invocation override of the config layer, ranked with flags. The ruleset rejected this decision on purpose (Verdict 2). | **keep, note.** The rule's reference tool for the key convention fails the rule it supplied. Record as a pinned house decision, not a defect of cargo. |
| FP14 | SEAM-20 (MUST) | gh, npm, pip, cargo (4 of 4 with machine output) | Four dialects: gh `--json <fields>`, npm `--json`, pip `--format columns\|freeze\|json`, cargo `--message-format human\|short\|json`. None has `--format plain\|json` with a `--json` alias and a contradiction exit. | **scope.** A family convention, not an industry one. For foreign tools report INFO. |
| FP15 | SEAM-22 (MUST) | gh | `--json <fields>` is a closed field projection: `gh pr list --json` lists the fields and an unknown name exits 1 (h36, z05). That is the "bounded `--fields`" SEAM-24 allows, spelled `--json`. gh users and agents trained on gh expect that spelling. | **exception.** "`--json` may take a value only when the value is a closed field list that help and the unknown-name error both print". |

Eight further rows are SHOULD or CONSIDER and no applicable tool follows them: ARGS-VAL-07 (5 of 5 applicable violate), ARGS-VAL-16 (5 of 6; only clap rejects a repeated scalar), ARGS-VAL-18 (4 of 4), ARGS-CMD-11 (4 of 5), SEAM-06 (5 of 5), SEAM-14 (4 of 4), SEAM-16 (5 of 5), SEAM-18 (5 of 5). These are house conventions. Keep them as pinned rows, and do not cite industry practice for them in the skill text.

Rows that are not false positives although tools violate them: ARGS-VAL-24 (git documents "spell options in full" in gitcli; npm warns the expansion "will stop working in the next major version", n03), ARGS-VAL-22 (npm `run x --foo` loses the flag, n10), FAM-VOC-05 (`npm ls -v` prints the version, n28), SEAM-15 (npm redacts, so it is satisfiable, N5).

## 2. Unclear rules

Ten rows produced 22 U cells. Each entry quotes the words I could not apply, says what I had to guess, and gives replacement text.

| # | Row, cells | Ambiguous words | What I had to guess | Replacement text |
|---|---|---|---|---|
| U1 | ARGS-VAL-08 (git) | "exactly once, as `(default)` in the first sentence of **one member's** help" | git renders a pair as one row, `--[no-]dry-run  dry run` (G5). There is no "other member" and no "both help texts" for the P1 count. | "For a pair rendered as one row (`--[no-]x`), that row's text states the default once. For two rows, exactly one of the two does." |
| U2 | ARGS-VAL-23 (git, gh, jq, npm, pip) | "No **command-wide leniency** (commander `.allowUnknownOption()`, argparse `prefix_chars`)" | In git, pflag, optparse, nopt and jq every value-taking flag consumes the next argv element even when it names a declared flag: `git log --author --oneline` (a03), `gh pr list --state --draft` (a01), `jq --arg --indent` (a05), `npm ls --depth --json` (a06), `pip list --format --verbose` (a02). Is a framework default "leniency"? The probe text only knows clap settings. | "A value-taking flag must not consume a next argument that is a declared flag (clap default; getopt-style parsers must check). Probe: `<cmd> --valued-flag --known-switch`; fail when the switch is eaten as the value and no usage error follows." |
| U3 | ARGS-CMD-02 (gh, cargo) | "keyed by **role (subject or destination)**" | gh `-R/--repo` (h-R3) is neither: it selects the repository the verb runs in, while `gh repo view [<repository>]` takes the same thing as subject (h-R2). cargo `-p <SPEC>` selects within a workspace while `cargo install <CRATE>` takes the subject. | "Roles: subject (what the verb acts on), destination (where the result goes), context (which repository, project or profile the verb runs in). Subject is an operand. Destination and context are flags, in every command." |
| U4 | ARGS-CMD-09 (git, gh, npm, pip, cargo) | "its leaf verb or a **registry gloss** of it" | No verb has a gloss. `git init`: "Create an empty Git repository"; `cargo build`: "Compile a local package"; `pip install`: "Install packages". Only `Re-resolve` appears as an example. | Add a `gloss` column to the registry (build: compile, assemble, produce; init: create, scaffold, initialize; list: list, enumerate, show all) and say "first word, lowercased, `s`/`es` stripped, is in {leaf} plus gloss(leaf)". |
| U5 | ARGS-CMD-12 (git) | "taking **the same operand form** as its partner" | `git remote add <name> <url>` against `git remote remove <name>` (U4): equal tuples would fail every add/remove pair. | "The inverse's operands are a prefix of its partner's operands: same names, same order. Extra partner operands are creation data." |
| U6 | ARGS-CMD-14 (gh, npm, pip, cargo) | "changes **the output schema**" | `--json`, `--format`, `--message-format`, `--porcelain` change the serialisation of every command by SEAM-20's own design. Read literally, the row bans SEAM-20. | "changes the record type or the top-level key set beyond serialisation (for example `self update --check`). A format selector is exempt." |
| U7 | ARGS-CMD-15 (git) and FAM-VOC-08 (cargo) | "the tool's **drift code**" / "the tool's **data-error code** (65 sysexits)" | git `diff --check` exits 2 (s28), `cargo fmt --check` exits 1 (s26). No foreign tool declares a code, so the pinned value to compare is undefined. | "The code the stability document declares for pending work (pinned: 65 in sysexits tools, 1 otherwise). A tool that declares none gets a finding on the missing declaration, not on the number." |
| U8 | FAM-VOC-16 (cargo) | "`kind` only for **the artifact taxonomy** (`skill`, `rule`, `agent`, `bundle`, `mcp`)" | cargo metadata `targets[].kind` is `["bin"]` (C2). The taxonomy is the family's; outside it nothing says whether `kind` is allowed. | "`kind` only where the value set is the single taxonomy of things the tool manages, declared in its vocabulary file. Any other discriminator is `type`." |
| U9 | SEAM-05 (jq) | "**every boolean and enum env var**" | `JQ_COLORS` is a colon-separated colour spec. jq prints `Failed to set $JQ_COLORS` and continues with exit 0 (j22). It is neither boolean nor enum. | "Every env var in the env table. Boolean and enum vars fail on an unknown value. List, path and spec vars fail on a malformed value by the same rule (non-zero exit naming the variable). A presence-class var is allowed only when listed with its documented semantics." |
| U10 | SEAM-01 (cargo; cell coded V, wording needs a fix) | "`<PREFIX>_` + the long flag in upper case" | cargo derives `CARGO_TERM_COLOR` from the key `term.color`, and `--color` has no key of its own. The rule has no sectioned-key branch. | "Derive from the config key path when the tool has sectioned config (`term.color` becomes `PREFIX_TERM_COLOR`); otherwise from the long flag. List both flag-to-key and key-to-env deviations." |

Wording problems in rows whose cell I could still decide:
- **ARGS-VAL-01**: "so that `--x false` fail with the usage code" cannot hold on a command with a free operand slot (FP1, D2).
- **ARGS-VAL-17**: "exact-match and lowercase ... one separator" does not say what to do with a value containing a space. gh `--reason` accepts `not planned` (h09), and the P2 regex `^[a-z0-9]+([-_][a-z0-9]+)*$` rejects it. State that a space is a finding, with no exemption path.
- **SEAM-04/06**: pip `PIP_NO_CACHE_DIR=0` disables the cache (s10). The rule says a `_NO_` var's truthy value means "disabled", so `0` should mean enabled. Say explicitly that `0` on a `_NO_` var is falsy and means the feature stays on.
- **FAM-VOC-12**: "closed set per concept" has no entry for type-name value names (pflag prints `string`, `int`, `file`). Add them as an allowed class for tools that cannot set a metavar, or declare the row family-only.
- **ARGS-CMD-06**: the registry lists `fetch` as a forbidden synonym under `show` ("print") and under `push`/`pull` ("download"). `git fetch` and `cargo fetch` download, so the second row applies, and my tally attributed it to the first. Say which.

## 3. New failure classes

Seven mechanisms observed in these tools that no row in the five rulesets (and no shipped UX-CLI row) catches. A new instance of an existing class is not listed. Not new, because shipped rows own them: npm exiting 0 on an unknown flag (UX-CLI-09), ANSI escape bytes in `cargo fmt --check` output while piped under `NO_COLOR=1` (k08; UX-CLI-20), a traceback from `pip hash` on a missing file (p27; language rules), `-h` exiting 129 in git and `--help` exiting 1 in npm (k02, k03; UX-CLI-16 pins `-h` to exit 0).

| # | Mechanism | Instances | Why no row catches it | Sketch of a row |
|---|---|---|---|---|
| NC1 | **Invalid or unmatched filter value degrades to an empty success.** A date, pattern or filter operand that does not parse, or matches nothing, returns exit 0 with no output, indistinguishable from "nothing found". | git `log --since=banana` exit 0, empty (g45); `git log --author --oneline` eats `--oneline` as the pattern, exit 0, empty (a03); `git status -- -probe-value` prints "working tree clean" (g35). | ARGS-VAL-18 covers durations only, ARGS-VAL-19 numerics. Nothing covers instants (`--since`, `--until`, `--expires`) or says "matched nothing" must be distinguishable from "invalid". | "An instant flag takes RFC 3339 or the duration grammar and rejects anything else with the usage code. A filter that matches nothing says so on stderr." |
| NC2 | **Surplus operands are accepted and ignored.** No arity is declared, so extra words are dropped. | `pip list extra` lists everything, exit 0 (k01); `pip list --local false` ignores `false` (p03). | ARGS-VAL-01 catches a bare word after a switch only. ARGS-CMD-01 counts operand kinds, not "none allowed". | "A command with no operand rejects any operand with the usage code." |
| NC3 | **Option and operand interleaving differs per command.** | git `log f.txt -n 1` is fatal ("option '-n' must come before non-option arguments", g05); `status f.txt --short` works (g05b). jq and pip accept both orders. | Wave 1 dropped "options-before-operands" as subsumed by the mandatory `--` (ARGS-VAL verdict 8), but that holds for passthrough commands only. | "Options are accepted before and after operands on every command, or the Usage line shows the required order." |
| NC4 | **One rejection class, several exit codes inside one tool.** Two validation layers (framework parser, hand-written check) answer differently. | cargo `--color banana` exits 1 (clap, c11), `--color ALWAYS` exits 101 (own check, c10, c55), `--jobs 0` 101, unknown command 101 (c19), unknown flag 1. pip bad flag value exits 2, bad env value exits 3 (p16). | FAM-VOC-10's probe runs one bogus flag. UX-CLI-09 covers unknown tokens. | "Probe each rejection path (unknown flag, bad flag value, bad env value, unknown command, missing operand) and require one exit class." |
| NC5 | **The usage-class exit numbers carry other meanings in foreign tools.** FAM-VOC-10 says "each runtime gives the other number no meaning". | git exits 2 for `diff --check` findings (s28) and for `remote remove nope` (k09); pip exits 2 for a crash with traceback (p27) and for usage. A wrapper that reads 2 as "fix the invocation, never retry unchanged" is wrong for both. | The rule's premise holds inside the family only; no row scopes the class check to family binaries. | "Class branching applies to family binaries. For foreign tools a wrapper keys on (tool, code) from a table." |
| NC6 | **A `--no-` prefix on a flag that takes a value.** | pip `--no-binary <format_control>` (P1). | ARGS-VAL-03 governs negation spellings and ARGS-VAL-01 switches. Nothing says a `--no-*` flag is always a switch. | Add to ARGS-VAL-03: "A flag named `--no-<x>` is a switch." |
| NC7 | **Flags that re-type operands by argv position.** | jq `-f` turns the first operand from program text into a file name, and `jq -f` alone tries to open `.` (k10); `--args` and `--jsonargs` turn later operands into strings or JSON while flags after them still parse (j14, z07). | ARGS-VAL-12 covers greedy values. ARGS-CMD-14 covers schema, exit and side effect, not operand grammar. | "A flag does not change how operands are read. Use a named flag or a subcommand." |

## 4. Dead checks

Ten verification cells that cannot run as written on these tools, or that pass on a violating tool.

| # | Check | Problem | Evidence | Fix |
|---|---|---|---|---|
| D1 | The shared parse-error pattern list (ARGS-VAL "Shared caveat"), used by P1 rows 01, 10, 16, 17, 21, 24 | Matches 6 of 20 genuine rejections: cargo 4 of 5, jq 1 of 2, git 1 of 3, gh 0 of 5, pip 0 of 4, npm 0 of 1. Missing wordings: `unknown flag`, `unknown argument`, `no such option`, `does not take a value`, `takes no value`, `invalid argument`, `invalid choice`, `flag needs an argument`. | Appendix C table | Add the wordings, or decide on exit class plus an empty stdout and use the pattern only to name the flag. |
| D2 | ARGS-VAL-01 P1 `--sw true` "fail unless a parse-error pattern matches" | Cannot fail on a command with a free operand slot: git `status` takes `true` as a pathspec (g02), pip `list` ignores it (p03). The probe is permanently red or silently exempt. | g02, p03 | Run the third form only on commands with no operand slot. |
| D3 | ARGS-VAL-24 P1 "drop the last char, fail if accepted" | False pass on pip: `--loca` is ambiguous and rejected (p54) although pip accepts `--outd` and `--form` (p51, p53). It also misses git `--no-s` (ambiguous, g04b) while git accepts `--shor` (g04). | p51, p53, p54, g04, g04b | Probe the shortest unique prefix of each flag, not one dropped char. |
| D4 | ARGS-VAL-08 and 19 P1 default regexes `\(default[:)]` and `\[default:` | clap only. gh prints `(default 30)`, pip `(default 15 seconds)`, cargo `[default: {p}]` in brackets. 0 hits on gh, pip and git for the first regex. | Appendix C | `\(default[: )]\|\[default:`. |
| D5 | The P1 "walk `<bin> <path> --help` recursively through `Commands:`" used by ARGS-CMD P1 to P3 and ARGS-EVO help-walk probes | Only clap and pip print a `Commands:` header. git has no per-command list in `-h` (full list is `git help -a`) and `-h` exits 129. gh prints `CORE COMMANDS`, `GENERAL COMMANDS`, `TARGETED COMMANDS`. npm `--help` exits 1 and lists names only. cargo uses `--list`. | k02, k03, h00 | Per-framework adapters, and a rule that a help walker never treats the help exit code as failure. |
| D6 | ARGS-VAL-17 probe "rejected with the list (`possible values`)" | 5 of 6 tools word it differently: gh `valid values are {..}`, pip `choose from`, npm `Must be one of`, git and jq print no list. | h01, p16, n44 | Match any of those, or any error that names at least two valid values. |
| D7 | ARGS-CMD-13 and EVO-07/13 alias discovery through `[aliases: ...]` and `--help` | clap text only. cobra prints an `ALIASES` block, cargo prints `alias:` rows in `--list`, npm lists none. npm's hidden typo aliases (`isntall`, n14) are invisible to any help walk. | n14, U5 | Source parse (P5) is the only detector; say so, and add a "run every alias in a list" probe for tools that publish one. |
| D8 | ARGS-CMD-05 P6 "for each declared pair in the dump" | The dump has no relation edges for git, gh, pip or npm (a help walk cannot see them), so the probe has no input. Where it ran (cargo s04, pip s06) both flags were named and it passed. | z08, s04, s06 | Mark P6 "not runnable without a native dump" and stop. |
| D9 | SEAM-14, SEAM-18 and SEAM-20 behaviour probes | No surface exists on any of the six (no `config why`, no `--no-config`, no `--format plain\|json` plus `--json`). The probe cannot tell "absent" from "failed", so it reports V on every foreign tool. | e16, x1, h36 | Add an "absent" verdict that is not a violation for foreign tools. |
| D10 | ARGS-EVO-01 to 05, 08, 09, 13 to 18 (the diff-based rows) | Need two released dumps and a registry. A foreign installed binary has neither: 103 of 108 cells are N. | table | Ship a probe that takes a second binary version (`--old-bin`) for the audit use. |

## 5. Rules that proved their worth

Each is a real defect found in a tool outside the fleet, with a concrete failure.

| # | Row | Defect and failure scenario |
|---|---|---|
| W1 | FAM-VOC-04 | git `-n` means five things: `add -n` and `clean -n` dry-run, `commit -n` no-verify, `clone -n` no-checkout, `tag -n<num>` lines, `log -n <N>` max-count (G1). An agent that learned `-n` as dry-run runs `git commit -n -m x` and gets a real commit with the hooks skipped. gh has the same shape with `-t` (title in `release create`, template in `pr list`, H5), cargo with `-f` (format in `tree`, force in `install`, C1). |
| W2 | SEAM-04, 06, 02 | pip `PIP_NO_CACHE_DIR=0` disables the cache: `pip cache dir` fails with "cache is disabled" for both `=1` and `=0`, and works unset (s09, s10, s10b). A CI file that writes `0` to keep the cache on loses it, silently, with a double negative nobody reads. |
| W3 | ARGS-VAL-22 | npm `npm run x --foo` is swallowed by npm (warn, exit 0) and the script never sees `--foo`; `npm run x -- --foo` passes it (n10 against n09). A test script run as `npm test --coverage` loses the flag and reports success. |
| W4 | ARGS-VAL-10 | npm `npm ls --depth --json` takes `--json` as the depth value, warns, exits 0, and prints the human tree, not JSON (a06). The caller then fails inside its JSON parser. `npm ls --json false` prints the tree too (n02). |
| W5 | ARGS-VAL-01 | git `status --short true` exits 0 with empty output, because `true` became a pathspec (g02). An agent that read "clean tree" from empty output proceeds on a dirty tree. pip `list --local false` silently drops `false` (p03). |
| W6 | FAM-VOC-05 | npm `-v` prints the version in every command: `npm ls -v` returns `11.20.0` with exit 0 instead of a verbose listing (n28); `git -v` is `--version` (g10), while `git commit -v` and `git status -vv` are verbose (g14). |
| W7 | ARGS-VAL-24 | git `status --shor` and pip `list --outd`, `--form json` run (g04, p51, p53). If pip adds `--outdated-only`, `--outd` stops meaning `--outdated`. npm already warns the same expansion "will stop working in the next major version" (n03). |
| W8 | SEAM-15 | git `remote -v` prints `u:pw123@h.example` in clear (e15) and pip `config list` prints `u:pw789@p.example` (r08), both into any agent transcript. npm redacts both token and URL password in `config list` (`(protected)` and `u:***@`, N5), which shows the rule is satisfiable. |
| W9 | SEAM-07 | cargo `CARGO_TERM_COLOR=` (empty, as templated CI writes it) fails the build with exit 101 "found ``" (c14), where pip and npm treat empty as unset (p17, n21). |
| W10 | SEAM-09 | pip `PIP_EXCLUDE=pip,x` excludes nothing, while `PIP_EXCLUDE="pip x"` splits on whitespace and excludes (s07, s08). A comma list, the family grammar, silently does nothing. |
| W11 | SEAM-05 | npm `npm_config_loglevel=banana npm ls` exits 1 with no output at all (n19), and `--depth=banana` is only a warning with exit 0 and a wrong result (n07, n22). jq `JQ_COLORS=banana` warns and continues (j22). |
| W12 | ARGS-VAL-19 | git `log --max-count=x` exits 0 with no output (g48) and jq `--indent x` silently becomes indent 0 (j11). Both read as success with empty or compact output. |
| W13 | ARGS-VAL-16 | jq `--arg a 1 --arg a 2` yields `"1"` (first wins, j13) while `--indent 1 --indent 2` yields indent 2 (last wins, j09). git, gh, npm and pip also accept a repeated scalar (g06, h04, n06, p07). A wrapper that prepends a default value cannot tell which side wins. cargo rejects it (c04). |
| W14 | ARGS-CMD-17, SEAM-23, ARGS-CMD-05, ARGS-VAL-21 | Respected by every tool that has the surface: a `cargo-check` or `git-status` on PATH never shadows the built-in (g30x, c50), JSON is byte-equal on a pty for jq, npm, pip and cargo (e01 to e04), cargo and pip name both flags in a conflict error (s04, s06), and `--` ends option parsing in all six (g33, h07, j08, n11, p09, c60). These four rows produced no false positive and are safe to keep MUST. Counted as one entry. |
| W15 | ARGS-EVO-08 | git `branch --set-upstream` is the model tombstone: it names the replacement (`--track` or `--set-upstream-to`) and exits non-zero (e06). It lacks the removal version and the `error:` prefix, and exits 128 not the usage code. |

W14 is a bundle of respected rows (no defect), W15 is a positive model. W1 to W13 are defects.

## Full per-rule table

Legend: **P** = PASS, **V** = VIOLATES, **N** = NOT APPLICABLE (see counts below for why), **U** = RULE UNCLEAR. A code is followed by evidence tags (Appendices A to C). Columns: git, gh, jq, npm, pip, cargo. 110 rule rows x 6 tools = 660 cells.

| Rule | Sev | Check (short) | git | gh | jq | npm | pip | cargo |
|---|---|---|---|---|---|---|---|---|
| ARGS-VAL-01 | MUST | switch takes no value; =true/=false/space-false fail | V `g02` | V `H1` | V `j02` | V `n01` `n02` | V `p03` | P `c01` `c02` |
| ARGS-VAL-02 | MUST | --X/--no-X last-wins both orders | P `g03` `g14b` | N | N | P `n31` `n32` | N | N |
| ARGS-VAL-03 | SHOULD | negation spelled only --no-X | P | V `H2` | P | P | V `P1` | P |
| ARGS-VAL-04 | SHOULD | every --no-X has --X | P `a14` | N | N | P | V `P1` | V `c63` |
| ARGS-VAL-05 | SHOULD | siblings writing one field share the pair set | N | N | N | N | N | N |
| ARGS-VAL-06 | SHOULD | set/update commands: tri-state pair | N | P `H2` | N | N | N | N |
| ARGS-VAL-07 | SHOULD | third-state test (2^n table) | V `z08` `G5` | V `H3` | V `J1` | V `N1` | V `s06` | N |
| ARGS-VAL-08 | SHOULD | default side stated once per pair | U `G5` | N | N | N | N | N |
| ARGS-VAL-09 | SHOULD | no required switch | P | P | P | P | P | P |
| ARGS-VAL-10 | MUST | optional value attaches with = only | P `a07` | P `h02` | N | V `n02` `a06` | P | V `C1` |
| ARGS-VAL-11 | SHOULD | bare-form test / help says what bare means | N | N | N | N | N | V `C1` |
| ARGS-VAL-12 | MUST | one argv element per flag occurrence | P | P | V `j12` `J1` | P | P | P |
| ARGS-VAL-13 | SHOULD | list flags repeat (+comma for identifiers) | P | P `H1` | N | V `v05` | P | P `c33` |
| ARGS-VAL-14 | MUST | never comma-split comma-bearing domains | P | V `H1` | N | P | P | P |
| ARGS-VAL-15 | SHOULD | map flag KEY=VALUE, first '=', raw string | P `v06` | N | N | N | N | V `v09` |
| ARGS-VAL-16 | SHOULD | repeated scalar is a usage error | V `g06` | V `h04` | V `j09` | V `n06` | V `p07` | P `c04` |
| ARGS-VAL-17 | SHOULD | enums exact, lowercase, listed in error | P `g08` `g09` | V `h06` `h09` | N | V `n44` | P `p05` | P `c10` `c55` |
| ARGS-VAL-18 | SHOULD | durations ^[0-9]+(ms/s/m/h/d)$, unit not in name | V `g45` | V `H7` | N | V `N3` | V `P1` | N |
| ARGS-VAL-19 | SHOULD | numeric flags typed and bounded | V `g48` | P `h05` `h29` | V `j11` | V `n07` | P `p35` | P `c09` |
| ARGS-VAL-20 | CONSIDER | singular value name for lists; one name per flag | P | V `H1` | N | P | P | P |
| ARGS-VAL-21 | MUST | first -- ends option parsing | P `g33` `g34` | P `h07` | P `j08` | P `n11` | P `p09` | P `c60` |
| ARGS-VAL-22 | MUST | passthrough: -- mandatory and shown in Usage | N | P `z03` | N | V `n10` | N | V `C1` |
| ARGS-VAL-23 | SHOULD | hyphen values per argument only | U `a03` | U `a01` | U `a05` | U `a06` | U `a02` | P `a04` |
| ARGS-VAL-24 | MUST | prefix abbreviation off | V `g04` | P `h03` | P `j03` | V `n03` | V `p51` `p53` | P `c03` |
| ARGS-VAL-25 | SHOULD | '-' stdin/stdout documented in help | V `G4` | P `H9` | V `j16` | N | N | N |
| ARGS-VAL-26 | MUST | caller value never reaches child argv as option | N | N | N | N | N | N |
| ARGS-VAL-27 | SHOULD | argparse feature needs matching requires-python | N | N | N | N | N | N |
| ARGS-CMD-01 | MUST | at most one operand kind (the subject) | V `U4` `g05` | V `U1` `U2` | V `J1` | P | P | P |
| ARGS-CMD-02 | MUST | one concept, one form per tool | V `G1` | U `h-R` | N | N | N | U `C1` |
| ARGS-CMD-03 | SHOULD | same operand name/plurality across siblings | P | P | N | P | P | V `C1` |
| ARGS-CMD-04 | SHOULD | required flag only for valued role, never subject | P | P | N | P | P | P |
| ARGS-CMD-05 | SHOULD | relations declared in parser, error names both flags | V `z08` | N | N | N | P `s06` | P `s04` |
| ARGS-CMD-06 | MUST | leaf names from verb registry | V `T1` | V `T1` | N | V `T1` | V `T1` | V `T1` |
| ARGS-CMD-07 | MUST | one verb per effect class | V `T1` `G1` | V `T1` | N | V `T1` | P | V `T1` |
| ARGS-CMD-08 | SHOULD | update / upgrade / sync discipline | N | N | N | N | N | P `c25` |
| ARGS-CMD-09 | SHOULD | summary starts with leaf verb or gloss | U | U | N | U | U | U |
| ARGS-CMD-10 | SHOULD | singular noun groups, depth <= 3 | P | P | N | P | P | P |
| ARGS-CMD-11 | CONSIDER | <= 30 top-level commands | V `T1` | V `T1` | N | V `T1` | P `T1` | V `T1` |
| ARGS-CMD-12 | SHOULD | registry inverse exists, same operand form | U `U4` | V `U3` | N | P | P | P |
| ARGS-CMD-13 | SHOULD | <= 1 visible pinned alias, no hidden working alias | P | P `v02` | N | V `n14` `v04` | P | V `U5` |
| ARGS-CMD-14 | SHOULD | mode flag changing schema/exit/side effect is a command | V `G1` | U `h36` | N | U `n01` | U `p06` | U `c24` |
| ARGS-CMD-15 | MUST | --check: 0 clean, pinned drift code | U `s28` | N | N | N | N | P `s26` |
| ARGS-CMD-16 | SHOULD | tier twins: same effect, same flags | N | N | N | N | N | N |
| ARGS-CMD-17 | MUST | externals never shadow built-ins/retired | P `g31` `g32` | P `h35x` | N | P `n49` | P `p46` | P `c50` `c51` |
| ARGS-EVO-01 | MUST | classify every surface diff with ledger | N | N | N | N | N | N |
| ARGS-EVO-02 | MUST | no removal without window/hard-break | N | N | N | N | N | N |
| ARGS-EVO-03 | MUST | default change only in breaking release | N | N | N | N | N | N |
| ARGS-EVO-04 | MUST | new input optional | N | N | N | N | N | N |
| ARGS-EVO-05 | MUST | never reassign short/retired name | N | N | N | N | N | N |
| ARGS-EVO-06 | MUST | deprecated spelling: one stderr line with removal version | N | N | N | V `e07` | N | N |
| ARGS-EVO-07 | MUST | registry of deprecated/hidden spellings | N | N | N | V `n14` | N | N |
| ARGS-EVO-08 | MUST | retired spelling: error, replacement, removal version, usage exit | V `e06` | N | N | N | N | N |
| ARGS-EVO-09 | MUST | pre-1.0 hard break only under five conditions | N | N | N | N | N | N |
| ARGS-EVO-10 | SHOULD | version policy in stability doc | N | N | N | N | N | N |
| ARGS-EVO-11 | SHOULD | window >= 2 minors and 90 days | N | N | N | N | N | N |
| ARGS-EVO-12 | SHOULD | <TOOL>_DEPRECATIONS=allow/warn/deny | N | N | N | V `e07` | N | N |
| ARGS-EVO-13 | SHOULD | deprecated spelling hidden or prefixed in help | N | N | N | N | N | N |
| ARGS-EVO-14 | SHOULD | repo sweep for deprecated spellings | N | N | N | N | N | N |
| ARGS-EVO-15 | SHOULD | experimental surface gated and labelled | N | N | N | N | N | P `v07` `v08` |
| ARGS-EVO-16 | SHOULD | cite spellings with first version and probe | N | N | N | N | N | N |
| ARGS-EVO-17 | SHOULD | same argv, different outcome replay | N | N | N | N | N | N |
| ARGS-EVO-18 | CONSIDER | help-text change classification | N | N | N | N | N | N |
| FAM-VOC-01 | MUST | vocabulary.toml pinned | N | N | N | N | N | N |
| FAM-VOC-02 | MUST | one long name, one type and meaning | N | N | N | N | N | V `C1` |
| FAM-VOC-03 | MUST | no forbidden synonym as flag/alias/key | V `G2` | V `H6` | P | V `n29` | V `P1` | V `C1` |
| FAM-VOC-04 | MUST | shorts registered; no letter with two longs | V `G1` | V `H5` | V `J1` | V `n28` `n48b` | V `P1` | V `C1` |
| FAM-VOC-05 | MUST | -h/-V/-v bound only to help/version/verbose | V `g10` | P `h21` `h22` | P `j20` | V `n28` | P `p11` `p12` | P `c21` `c22` |
| FAM-VOC-06 | SHOULD | no short letter on --force | V `G2` | V `H4` | P | V `n48b` | P | V `C1` |
| FAM-VOC-07 | SHOULD | --config tool file, --project project file | N | N | N | N | N | P `v09` |
| FAM-VOC-08 | MUST | --dry-run exit 0, --check data-error exit, never both | V `s30` `s28` | N | N | P `s29` | N | U `c62` `s26` |
| FAM-VOC-09 | SHOULD | --locked/--frozen Cargo semantics | N | N | N | N | N | P `C1` |
| FAM-VOC-10 | SHOULD | usage exit is class {2,64} | V `g01` `g13` | V `h12` | P `j01` | V `v03` `n05` | P `p02` | V `c01` `c10` |
| FAM-VOC-11 | SHOULD | check scripts: fail on MUST+SHOULD, --must-only | N | N | N | N | N | N |
| FAM-VOC-12 | SHOULD | one value name per flag name, closed set | P | N | N | N | P | V `C1` |
| FAM-VOC-13 | SHOULD | same-concept test before adding a name | N | N | N | N | N | N |
| FAM-VOC-14 | MUST | package reference keyed identifier | N | N | N | N | N | V `C2` |
| FAM-VOC-15 | MUST | content address keyed digest | N | N | N | V `N4` | N | N |
| FAM-VOC-16 | SHOULD | type / kind / status | N | N | N | N | N | U `C2` |
| FAM-VOC-17 | MUST | finding location path + line | N | N | N | N | N | V `C3` |
| FAM-VOC-18 | SHOULD | schema_version, qualified version | N | N | N | N | N | V `C2` |
| FAM-VOC-19 | SHOULD | one concept per domain term | N | N | N | N | N | N |
| FAM-VOC-20 | SHOULD | suffix contract _id/_name/_ref/_url/_path | N | N | N | N | N | N |
| SEAM-01 | MUST | env = PREFIX_ + flag upper, exceptions listed | N | N | N | P `n20` `s23` | P `p16` `s09` | V `c12` `c14` `s01` |
| SEAM-02 | SHOULD | one setting, one stem, same effect | N | N | N | N | V `s10` | N |
| SEAM-03 | SHOULD | config key same words, one separator (pinned snake) | N | P `x1` | N | V `N5` | V `r08` | N |
| SEAM-04 | SHOULD | negation as x=false, not no-x key | N | N | N | P | V `s09` `s10` | N |
| SEAM-05 | MUST | invalid env/file value fails loudly | V `g39` `g40` | V `s18` | U `j22` | V `n07` `n22` | P `p16` `p20` | P `c12` `s01` |
| SEAM-06 | SHOULD | boolean env = 1 true yes on / 0 false no off | V `s15` `s17` | V `s18` | N | V `n20` | V `s11` `s13` | V `s01` |
| SEAM-07 | SHOULD | empty env = unset | P `g37` | P `s19` | P `j23` | P `n21` | P `p17` | V `c14` |
| SEAM-08 | MUST | env resolved before conflict check | N | N | N | N | P `s05` | P `s02` |
| SEAM-09 | SHOULD | list env: path separator or comma | N | N | N | N | V `s07` `s08` | N |
| SEAM-10 | MUST | fixed layer order flag>env>file>... | N | N | N | P `r03` `r04` `r06` `r07` | P `r10` `r11` `r12` | V `s31` |
| SEAM-11 | SHOULD | no parser default or env binding | N | N | N | N | N | N |
| SEAM-12 | SHOULD | declared list merge mode | N | N | N | N | N | N |
| SEAM-13 | SHOULD | per-call off spelling for env-backed boolean | N | N | N | P `s22` | N | V `c01` |
| SEAM-14 | SHOULD | tool config why [KEY] with layers | V `e16` | V `x1` | N | V `N5` | V `r08` | N |
| SEAM-15 | MUST | redact secrets and URL userinfo in dumps | V `e15` | N | N | P `N5` | V `r08` | N |
| SEAM-16 | SHOULD | [env:] [config:] [default:] help annotations | V `G3` | V `H1` | N | V `N1` | V `P1` | V `C1` |
| SEAM-17 | SHOULD | relative-path base; absolute paths in JSON | N | N | N | N | N | P `c24` |
| SEAM-18 | SHOULD | --no-config/TOOL_NO_CONFIG, --no-project | V | V | N | V | V `P1` | V |
| SEAM-19 | SHOULD | --config/--project/-C same meaning everywhere | P `G3` | N | N | N | N | P `v09` |
| SEAM-20 | MUST | --format plain/json declared once, --json alias, contradiction = 64 | N | V `h36` | N | V `n01` | V `p06` | V `C1` |
| SEAM-21 | SHOULD | human format value is plain | N | N | N | N | V `p05` | V `C1` |
| SEAM-22 | MUST | -o names a destination; --json is a no-value switch | N | V `h36` | N | P `n01` | N | N |
| SEAM-23 | MUST | same JSON bytes on pty and pipe, no ESC | N | N | P `e01` | P `e03` | P `e02` | P `e04` |
| SEAM-24 | SHOULD | no embedded query/template flags | P | V `H1` | N | P | P | P |
| SEAM-25 | SHOULD | document flag takes PATH or -, no @file/file:// | N | N | N | N | N | N |
| SEAM-26 | MUST | hash/embed exactly the bytes read | N | N | P `e05` | N | N | N |
| SEAM-27 | SHOULD | same spelling in config, provenance, JSON in/out | N | N | N | N | N | N |
| SEAM-28 | CONSIDER | CI channel is machine output | N | N | N | N | N | N |

## Appendix A: evidence log (tag, command, exit code, first lines)

Produced by one replayable script run in a fresh sandbox (`HOME`, `XDG_CONFIG_HOME` and `CARGO_HOME` under the scratch directory, `NO_COLOR=1`, `GIT_CONFIG_NOSYSTEM=1`, stdin `/dev/null`, 15 s timeout). Output is truncated to the first two lines (`~` marks a line break). Tags are the ones used in the table. Tags `G1`..`P2`, `H1`..`H10`, `C1`..`C3`, `N1`..`N5`, `J1` are help-text greps (Appendix B).

```
[g01] $ git status --short=false
   rc=129 | error: option `short' takes no value~
[g02] $ git status --short true
   rc=0 | ~
[g03] $ git status --short --no-short
   rc=0 | On branch main~Untracked files:~
[g14b] $ git status --no-short --short
   rc=0 | ?? a.json~?? b.json~
[g04] $ git status --shor
   rc=0 | ?? a.json~?? b.json~
[g04b] $ git status -s --no-s
   rc=129 | error: ambiguous option: no-s (could be --no-short or --no-show-stash)~usage: git status [<options>] [--] [<pathspec>...]~
[g05] $ git log f.txt -n 1
   rc=128 | fatal: option '-n' must come before non-option arguments~
[g05b] $ git status f.txt --short
   rc=0 | ~
[g06] $ git log -n 1 -n 2 --oneline
   rc=0 | 5b9c0c1 init~
[g07] $ git log --oneline -- -x
   rc=0 | ~
[g08] $ git status --porcelain=V1
   rc=128 | fatal: unsupported porcelain version 'V1'~
[g09] $ git log --format=JSON
   rc=128 | fatal: invalid --pretty format: JSON~
[g10] $ git -v
   rc=0 | git version 2.43.0~
[g11] $ git status --version
   rc=129 | error: unknown option `version'~usage: git status [<options>] [--] [<pathspec>...]~
[g12] $ git sta
   rc=1 | git: 'sta' is not a git command. See 'git --help'.~~
[g13] $ git bogus
   rc=1 | git: 'bogus' is not a git command. See 'git --help'.~
[g15] $ git commit --dry-run
   rc=1 | On branch main~Untracked files:~
[g17] $ git add -n f.txt
   rc=0 | ~
[g21] $ git status --column=banana
   rc=129 | error: unsupported option 'banana'~
[g23] $ git hash-object --stdin
   rc=0 | e69de29bb2d1d6434b8b29ae775ad8c2e48c5391~
[g30] $ git status --short
   rc=0 | ?? a.json~?? b.json~
[g30x] $ git status --short
   rc=0 | ?? a.json~?? b.json~
[g31] $ git bogus
   rc=0 | EXTERNAL-RAN~
[g32] $ git whatchanged -h
   rc=129 | usage: git log [<options>] [<revision-range>] [[--] <path>...]~   or: git show [<options>] <object>...~
[g33] $ git add -- -probe-value
   rc=128 | fatal: pathspec '-probe-value' did not match any files~
[g34] $ git mv -- -probe-value b
   rc=128 | fatal: bad source, source=-probe-value, destination=b~
[g35] $ git status -- -probe-value
   rc=0 | On branch main~nothing to commit, working tree clean~
[g36] $ env GIT_OPTIONAL_LOCKS=banana git status --short
   rc=128 | fatal: bad boolean environment value 'banana' for 'GIT_OPTIONAL_LOCKS'~
[g37] $ env GIT_OPTIONAL_LOCKS= git status --short
   rc=0 | ?? a.json~?? b.json~
[g39] $ env GIT_TRACE=banana git status --short
   rc=0 | warning: unknown trace value for 'GIT_TRACE': banana~         If you want to trace into a file, then please set GIT_TRACE~
[g40] $ env GIT_NO_REPLACE_OBJECTS=banana git status --short
   rc=0 | ?? a.json~?? b.json~
[g42] $ git -c core.bool=banana config --type=bool core.bool
   rc=128 | fatal: bad boolean config value 'banana' for 'core.bool'~
[g45] $ git log --since=banana --oneline
   rc=0 | ~
[g46] $ git gc --dry-run
   rc=129 | error: unknown option `dry-run'~usage: git gc [<options>]~
[g48] $ git log --max-count=x
   rc=0 | ~
[g57] $ git fetch --jobs=banana
   rc=129 | error: option `jobs' expects a numerical value~
[g62] $ git ls-files --version
   rc=129 | error: unknown option `version'~usage: git ls-files [<options>] [<file>...]~
[g66] $ git remote delete nope
   rc=129 | error: unknown subcommand: `delete'~usage: git remote [-v | --verbose]~
[a03] $ git log --author --oneline
   rc=0 | ~
[a07] $ git status --column always
   rc=0 | On branch main~nothing to commit, working tree clean~
[a11] $ git grep --no-index f
   rc=0 | cp/Cargo.lock:# This file is automatically @generated by Cargo.~cp/Cargo.lock:# It is not intended for manual editing.~
[a14] $ git clone --checkout x y
   rc=128 | fatal: repository 'x' does not exist~
[s15] $ env GIT_OPTIONAL_LOCKS=yes git status --short
   rc=0 | ?? a.json~?? b.json~
[s16] $ env GIT_OPTIONAL_LOCKS=y git status --short
   rc=128 | fatal: bad boolean environment value 'y' for 'GIT_OPTIONAL_LOCKS'~
[s17] $ env GIT_OPTIONAL_LOCKS= 1 git status --short
   rc=0 | ?? a.json~?? b.json~
[s28] $ git diff --check
   rc=2 | ws.txt:1: trailing whitespace.~+a ~
[s30] $ git commit --dry-run
   rc=1 | On branch main~Changes not staged for commit:~
[e06] $ git branch --set-upstream x
   rc=128 | fatal: the '--set-upstream' option is no longer supported. Please use '--track' or '--set-upstream-to' instead~
[v06] $ git -c a.b=c=d config a.b
   rc=0 | c=d~
[x3] $ git rev-parse --end-of-options HEAD
   rc=0 | --end-of-options~5b9c0c1a2740735ffef1eecfbc3d4411bd9d964e~
[x4] $ git -c protocol.ext.allow=never clone ext::sh x
   rc=128 | Cloning into 'x'...~fatal: transport 'ext' not allowed~
[z08] $ git branch --list --delete
   rc=129 | usage: git branch [<options>] [-r | -a] [--merged] [--no-merged]~   or: git branch [<options>] [-f] [--recurse-submodules] <branch-name> [<start-point>]~
[e14] $ git remote add o https://u:pw123@h.example/x.git
   rc=0 | ~
[e15] $ git remote -v
   rc=0 | o	https://u:pw123@h.example/x.git (fetch)~o	https://u:pw123@h.example/x.git (push)~
[x10] $ git --no-ahead
   rc=129 | unknown option: --no-ahead~usage: git [-v | --version] [-h | --help] [-C <path>] [-c <name>=<value>]~
[h00] $ gh --help
   rc=0 | Work seamlessly with GitHub from the command line.~~
[h01] $ gh pr list --draft=false --state bogus
   rc=1 | invalid argument "bogus" for "-s, --state" flag: valid values are {open|closed|merged|all}~~
[h02] $ gh pr list --draft true
   rc=1 | unknown argument "true"~~
[h03] $ gh pr list --stat open
   rc=1 | unknown flag: --stat~~
[h04] $ gh pr list --limit 1 --limit 2 --draft
   rc=1 | none of the git remotes configured for this repository point to a known GitHub host. To tell gh about a new GitHub hos~
[h05] $ gh pr list --limit=x
   rc=1 | invalid argument "x" for "-L, --limit" flag: must be an integer~~
[h06] $ gh pr list --state OPEN
   rc=1 | none of the git remotes configured for this repository point to a known GitHub host. To tell gh about a new GitHub hos~
[h07] $ gh pr view -- -probe
   rc=1 | none of the git remotes configured for this repository point to a known GitHub host. To tell gh about a new GitHub hos~
[h09] $ gh issue close 1 --reason bogus
   rc=1 | invalid argument "bogus" for "-r, --reason" flag: valid values are {completed|not planned|duplicate}~~
[h12] $ gh pr lst
   rc=1 | unknown command "lst" for "gh pr"~~
[h15] $ gh pr list --no-draft
   rc=1 | unknown flag: --no-draft~~
[h21] $ gh pr list --version
   rc=1 | unknown flag: --version~~
[h22] $ gh pr list -v
   rc=1 | unknown shorthand flag: 'v' in -v~~
[h29] $ gh run list --limit=0
   rc=1 | invalid limit: 0~~
[h35] $ gh bogus
   rc=1 | unknown command "bogus" for "gh"~~
[h35x] $ gh bogus
   rc=1 | unknown command "bogus" for "gh"~~
[h34x] $ gh pr --help
   rc=0 | Work with GitHub pull requests.~~
[h36] $ gh pr list --json
   rc=1 | Specify one or more comma-separated fields for `--json`:~  additions~
[a01] $ gh pr list --state --draft
   rc=1 | invalid argument "--draft" for "-s, --state" flag: valid values are {open|closed|merged|all}~~
[s18] $ env GH_DEBUG=banana gh pr list
   rc=1 | [git remote -v]~[git config --get-regexp ^remote\..*\.gh-resolved$]~
[s19] $ env GH_DEBUG= gh pr list
   rc=1 | none of the git remotes configured for this repository point to a known GitHub host. To tell gh about a new GitHub hos~
[s20] $ env GH_DEBUG=0 gh pr list
   rc=1 | none of the git remotes configured for this repository point to a known GitHub host. To tell gh about a new GitHub hos~
[v02] $ gh pr ls -h
   rc=0 | List pull requests in a GitHub repository. By default, this only lists open PRs.~~
[z03] $ gh repo clone x/y --depth 1
   rc=1 | unknown flag: --depth~Separate git clone flags with '--'.~
[z05] $ gh pr view 1 --json
   rc=1 | Specify one or more comma-separated fields for `--json`:~  additions~
[x6] $ gh alias list
   rc=0 | co: pr checkout~
[j01] $ jq --compact-output=false . a.json
   rc=2 | jq: Unknown option --compact-output=false~Use jq --help for help with command-line options,~
[j02] $ jq -c true . a.json
   rc=2 | jq: error: Is a directory~true~
[j03] $ jq --compact . a.json
   rc=2 | jq: Unknown option --compact~Use jq --help for help with command-line options,~
[j05] $ jq . a.json -c
   rc=0 | {"a":1}~
[j06] $ jq -- . a.json
   rc=0 | {~  "a": 1~
[j08] $ jq . -- -probe-value
   rc=2 | jq: error: Could not open file -probe-value: No such file or directory~
[j09] $ jq --indent 1 --indent 2 . a.json
   rc=0 | {~  "a": 1~
[j10] $ jq --indent 9 . a.json
   rc=2 | jq: --indent takes a number between -1 and 7~Use jq --help for help with command-line options,~
[j11] $ jq --indent x . a.json
   rc=0 | {"a":1}~
[j12] $ jq --arg a . a.json
   rc=3 | jq: error: a/0 is not defined at <top-level>, line 1:~a.json~
[j13] $ jq -n --arg a 1 --arg a 2 $a
   rc=0 | "1"~
[j14] $ jq -n --args $ARGS a b
   rc=0 | {~  "positional": [~
[j20] $ jq -v
   rc=2 | jq: Unknown option -v~Use jq --help for help with command-line options,~
[j22] $ env JQ_COLORS=banana jq -C . a.json
   rc=0 | Failed to set $JQ_COLORS~[1;39m{~
[j23] $ env JQ_COLORS= jq . a.json
   rc=0 | {~  "a": 1~
[a05] $ jq --arg --indent . a.json
   rc=3 | jq: error: a/0 is not defined at <top-level>, line 1:~a.json~
[j42] $ jq --color-output --monochrome-output -n 1
   rc=0 | 1~
   [j16] jq -c . - with piped stdin: {"x":1}
   [j16] jq -c . - with piped stdin: rc=0
[e01] $ bash -c cd /tmp/claude-1000/s/645331188365/scratchpad/ho/work; script -qc "jq . a.json" /dev/null | cat -v | head -2
   rc=0 | {^M~  "a": 1^M~
[e05] $ bash -c cd /tmp/claude-1000/s/645331188365/scratchpad/ho/work; printf "{\"b\":1,\r\n\"a\":2}\r\n" > crlf.json; jq -n --rawfile x crlf.json "\$x|utf8bytelength"; wc -c < crlf.json
   rc=0 | 17~17~
[n01] $ npm ls --json=false
   rc=0 | t@1.0.0 /tmp/claude-1000/s/645331188365/scratchpad/ho/work~└── (empty)~
[n02] $ npm ls --json false
   rc=0 | t@1.0.0 /tmp/claude-1000/s/645331188365/scratchpad/ho/work~└── (empty)~
[n03] $ npm ls --jso
   rc=0 | npm warn Expanding --jso to --json. This will stop working in the next major version of npm.~{~
[n05] $ npm ls --bogus
   rc=0 | npm warn Unknown cli config "--bogus". This will stop working in the next major version of npm.~t@1.0.0 /tmp/claude-1000/s/645331188365/scratchpad/ho/work~
[n06] $ npm ls --depth=1 --depth=2
   rc=0 | t@1.0.0 /tmp/claude-1000/s/645331188365/scratchpad/ho/work~└── (empty)~
[n07] $ npm ls --depth=banana
   rc=0 | npm warn invalid config depth="banana" set in command line options~npm warn invalid config Must be one of: null, numeric value~
[n09] $ npm run x -- --foo
   rc=0 | ~> t@1.0.0 x~
[n10] $ npm run x --foo
   rc=0 | npm warn Unknown cli config "--foo". This will stop working in the next major version of npm.~~
[n11] $ npm run x -- -probe-value
   rc=0 | ~> t@1.0.0 x~
[n14] $ npm isntall -h
   rc=0 | Install a package~~
[n16] $ npm rm -h
   rc=0 | Remove a package~~
[n20] $ env npm_config_json=banana npm ls
   rc=0 | {~  "version": "1.0.0",~
[n21] $ env npm_config_json= npm ls
   rc=0 | t@1.0.0 /tmp/claude-1000/s/645331188365/scratchpad/ho/work~└── (empty)~
[n22] $ env npm_config_depth=banana npm ls
   rc=0 | npm warn invalid config depth="banana" set in environment~npm warn invalid config Must be one of: null, numeric value~
[n28] $ npm ls -v
   rc=0 | 11.20.0~
[n31] $ npm ls --json --no-json
   rc=0 | t@1.0.0 /tmp/claude-1000/s/645331188365/scratchpad/ho/work~└── (empty)~
[n32] $ npm ls --no-json --json
   rc=0 | {~  "version": "1.0.0",~
[n44] $ npm ls --loglevel=INFO
   rc=0 | npm warn invalid config loglevel="INFO" set in command line options~npm warn invalid config Must be one of: silent, error, warn, notice, http, info, verbose, silly~
[n49] $ npm run x
   rc=0 | ~> t@1.0.0 x~
[a06] $ npm ls --depth --json
   rc=0 | npm warn invalid config depth="--json" set in command line options~npm warn invalid config Must be one of: null, numeric value~
[v03] $ npm bogus
   rc=1 | Unknown command: "bogus"~~
[v04] $ npm in -h
   rc=0 | Install a package~~
[v05] $ npm ls --omit=dev,optional --json
   rc=0 | npm warn invalid config omit="dev,optional" set in command line options~npm warn invalid config Must be one or more of: dev, optional, peer~
[e07] $ npm ls --production
   rc=0 | npm warn config production Use `--omit=dev` instead.~t@1.0.0 /tmp/claude-1000/s/645331188365/scratchpad/ho/work~
[n19] $ env npm_config_loglevel=banana npm ls
   rc=1 | ~
[s21] $ env npm_config_json=0 npm ls --json
   rc=0 | {~  "version": "1.0.0",~
[s22] $ env npm_config_json=1 npm ls --no-json
   rc=0 | t@1.0.0 /tmp/claude-1000/s/645331188365/scratchpad/ho/work~└── (empty)~
[s23] $ env NPM_CONFIG_JSON=1 npm ls
   rc=0 | {~  "version": "1.0.0",~
[s29] $ npm install --dry-run
   rc=0 | ~up to date in 167ms~
[e03] $ bash -c cd /tmp/claude-1000/s/645331188365/scratchpad/ho/work; HOME=/tmp/claude-1000/s/645331188365/scratchpad/ho/home script -qc "npm ls --json" /dev/null | cat -v | head -2
   rc=0 | {^M~  "version": "1.0.0",^M~
[r03] $ npm ls
   rc=0 | {~  "version": "1.0.0",~
[r04] $ env npm_config_json=false npm ls
   rc=0 | t@1.0.0 /tmp/claude-1000/s/645331188365/scratchpad/ho/work~└── (empty)~
[r15] $ bash -c npm config list | grep -E "authToken|registry ="
   rc=1 | ~
[r06] $ npm ls
   rc=0 | t@1.0.0 /tmp/claude-1000/s/645331188365/scratchpad/ho/work~└── (empty)~
[r07] $ env npm_config_json=true npm ls
   rc=0 | {~  "version": "1.0.0",~
[p02] $ pip list --local=false
   rc=2 | ~Usage:   ~
[p03] $ pip list --local false
   rc=0 | Package Version~------- -------~
[p05] $ pip list --format=JSON
   rc=2 | ~Usage:   ~
[p06] $ pip list --format=json
   rc=0 | [{"name": "pip", "version": "26.3"}]~
[p07] $ pip list --format json --format columns
   rc=0 | Package Version~------- -------~
[p09] $ pip show -- -probe-value
   rc=1 | WARNING: Package(s) not found: -probe-value~
[p11] $ pip -V
   rc=0 | pip 26.3 from /home/mherwig/.ocx/packages/ocx.sh/sha256/d6/689cb574660af6bc3b8ad683a6709e/content/lib/python3.14/site-~
[p12] $ pip list -V
   rc=2 | ~Usage:   ~
[p15] $ env PIP_NO_CACHE_DIR=banana pip list
   rc=2 | ~Usage:   ~
[p16] $ env PIP_FORMAT=banana pip list
   rc=3 | An error occurred during configuration: option format: invalid choice: 'banana' (choose from 'columns', 'freeze', 'jso~
[p17] $ env PIP_FORMAT= pip list
   rc=0 | Package Version~------- -------~
[p20] $ env PIP_LOCAL=banana pip list
   rc=2 | ~Usage:   ~
[p27] $ pip hash nothere
   rc=2 | ERROR: Exception:~Traceback (most recent call last):~
[p30] $ pip lst
   rc=1 | ERROR: unknown command "lst" - maybe you meant "list"~
[p34] $ pip list --timeout 5
   rc=0 | Package Version~------- -------~
[p35] $ pip list --retries x
   rc=2 | ~Usage:   ~
[p51] $ pip list --outd
   rc=0 | Package Version Latest Type~------- ------- ------ -----~
[p53] $ pip list --form json
   rc=0 | [{"name": "pip", "version": "26.3"}]~
[a02] $ pip list --format --verbose
   rc=2 | ~Usage:   ~
[s05] $ env PIP_OUTDATED=0 pip list --uptodate
   rc=0 | ~
[s06] $ pip list --outdated --uptodate
   rc=1 | ERROR: Options --outdated and --uptodate cannot be combined.~
[s07] $ env PIP_EXCLUDE=pip x pip list --format=freeze
   rc=0 | ~
[s08] $ env PIP_EXCLUDE=pip,x pip list --format=freeze
   rc=0 | pip==26.3~
[s09] $ env PIP_NO_CACHE_DIR=1 pip cache dir
   rc=1 | ERROR: pip cache commands can not function since cache is disabled.~
[s10] $ env PIP_NO_CACHE_DIR=0 pip cache dir
   rc=1 | ERROR: pip cache commands can not function since cache is disabled.~
[s10b] $ pip cache dir
   rc=0 | /tmp/claude-1000/s/645331188365/scratchpad/ho/home/.cache/pip~
[s11] $ env PIP_LOCAL=y pip list
   rc=0 | Package Version~------- -------~
[s13] $ env PIP_LOCAL=TRUE pip list
   rc=0 | Package Version~------- -------~
[s14] $ env PIP_LOCAL= 1 pip list
   rc=2 | ~Usage:   ~
[e02] $ bash -c cd /tmp/claude-1000/s/645331188365/scratchpad/ho/work; HOME=/tmp/claude-1000/s/645331188365/scratchpad/ho/home script -qc "pip list --format=json" /dev/null | cat -v | head -2
   rc=0 | [{"name": "pip", "version": "26.3"}]^M~
[r08] $ pip config list
   rc=0 | global.index-url='https://u:pw789@p.example/simple'~list.format='freeze'~
[r10] $ pip list
   rc=0 | pip==26.3~
[r11] $ env PIP_FORMAT=json pip list
   rc=0 | [{"name": "pip", "version": "26.3"}]~
[r12] $ env PIP_FORMAT=json pip list --format=columns
   rc=0 | Package Version~------- -------~
[p46] $ pip list --format=freeze
   rc=0 | pip==26.3~
[c01] $ cargo build --offline --release=false
   rc=1 | error: unexpected value 'false' for '--release' found; no more were expected~~
[c02] $ cargo build --offline --release false
   rc=1 | error: unexpected argument 'false' found~~
[c03] $ cargo build --offline --releas
   rc=1 | error: unexpected argument '--releas' found~~
[c04] $ cargo tree --offline --depth 1 --depth 2
   rc=1 | error: the argument '--depth <DEPTH>' cannot be used multiple times~~
[c06] $ cargo run --offline --foo
   rc=1 | error: unexpected argument '--foo' found~~
[c08] $ cargo run --offline -- --foo
   rc=0 |    Compiling cp v0.1.0 (/tmp/claude-1000/s/645331188365/scratchpad/ho/work/cp)~    Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.12s~
[c09] $ cargo build --offline --jobs 0
   rc=101 | error: jobs may not be 0~
[c10] $ cargo build --offline --color ALWAYS
   rc=101 | error: argument for --color must be auto, always, or never, but found `ALWAYS`~
[c11] $ cargo build --offline --color=banana
   rc=1 | error: invalid value 'banana' for '--color <WHEN>'~  [possible values: auto, always, never]~
[c12] $ env CARGO_TERM_COLOR=banana cargo check --offline
   rc=101 | error: argument for --color must be auto, always, or never, but found `banana`~
[c14] $ env CARGO_TERM_COLOR= cargo check --offline
   rc=101 | error: argument for --color must be auto, always, or never, but found ``~
[c19] $ cargo bogus
   rc=101 | error: no such command: `bogus`~~
[c20] $ cargo buil
   rc=101 | error: no such command: `buil`~~
[c21] $ cargo -v
   rc=0 | Rust's package manager~~
[c22] $ cargo build -V
   rc=1 | error: unexpected argument '-V' found~~
[c31] $ cargo check --offline --message-format json --message-format short
   rc=101 | error: cannot specify two kinds of `message-format` arguments~
[c33] $ cargo check --offline --features a --features b
   rc=101 | error: the package 'cp' does not contain these features: a, b~
[c25] $ cargo update --offline --dry-run
   rc=0 |      Locking 0 packages to highest Rust 1.100.1 compatible versions~warning: not updating lockfile due to dry run~
[c62] $ cargo clean --dry-run
   rc=0 |      Summary 24 files, 4.4MiB total~warning: no files deleted due to --dry-run~
[c60] $ cargo add --offline -- -probe-value
   rc=101 | error: invalid character `-` in package name: `-probe-value`, the first character must be a Unicode XID start characte~
[c63] $ cargo check --offline --no-default-features --default-features
   rc=1 | error: unexpected argument '--default-features' found~~
[s01] $ env CARGO_TERM_QUIET=1 cargo check --offline
   rc=101 | error: error in environment variable `CARGO_TERM_QUIET`: provided string was not `true` or `false`~
[s02] $ env CARGO_TERM_QUIET=false cargo check --offline --verbose
   rc=0 |     Checking cp v0.1.0 (/tmp/claude-1000/s/645331188365/scratchpad/ho/work/cp)~     Running `/home/mherwig/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin/rustc --crate-name cp --edition=202~
[s04] $ cargo check --offline --verbose --quiet
   rc=101 | error: cannot set both --verbose and --quiet~
[a04] $ cargo tree --offline --depth --prefix
   rc=1 | error: a value is required for '--depth <DEPTH>' but none was supplied~~
[a09] $ cargo check --offline --timings html
   rc=1 | error: unexpected argument 'html' found~~
[c50] $ cargo check --offline
   rc=0 |     Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.00s~
[c51] $ cargo bogus
   rc=0 | EXTERNAL-RAN~
[v07] $ cargo build --offline --out-dir x
   rc=1 | error: unexpected argument '--out-dir' found~~
[v08] $ cargo -C . check --offline
   rc=101 | error: the `-C` flag is unstable, pass `-Z unstable-options` on the nightly channel to enable it~
[v09] $ cargo --offline --config net.offline=banana check
   rc=101 | error: failed to parse value from --config argument `net.offline=banana` as a dotted key expression~~
[c24] $ cargo metadata --offline --format-version 1 --no-deps
   rc=0 | {"packages":[{"name":"cp","version":"0.1.0","id":"path+file:///tmp/claude-1000/s/645331188365/scratchpad/ho/work/cp#0.~
[c23] $ cargo metadata --offline --format-version 2
   rc=1 | error: invalid value '2' for '--format-version <VERSION>'~  [possible values: 1]~
[e04] $ bash -c cd /tmp/claude-1000/s/645331188365/scratchpad/ho/work/cp; HOME=/tmp/claude-1000/s/645331188365/scratchpad/ho/home RUSTUP_HOME=/home/mherwig/.rustup CARGO_HOME=/tmp/claude-1000/s/645331188365/scratchpad/ho/home/.cargo script -qc "cargo metadata --no-deps --offline --format-version 1" /dev/null | cat -v | cut -c1-50 | head -1
   rc=0 | {"packages":[{"name":"cp","version":"0.1.0","id":"~
[c55] $ cargo build --offline --color=ALWAYS
   rc=101 | error: argument for --color must be auto, always, or never, but found `ALWAYS`~
./evidence.sh: line 232: src/main.rs: No such file or directory
[s26] $ cargo fmt --check
   rc=1 | Diff in /tmp/claude-1000/s/645331188365/scratchpad/ho/work/cp/src/main.rs:1:~[31m-fn main(){let x=1;   }~
[s31] $ bash -c CARGO_TERM_COLOR=never cargo --config "term.color=\"always\"" check --offline 2>&1 | cat -v | head -1 | cut -c1-60
   rc=0 | ^[[1m^[[92m    Checking^[[0m cp v0.1.0 (/tmp/claude-1000/s/6~
```

## Appendix B: help-text and metadata evidence

```
[H1] gh pr list --help | flags
  -d, --draft[=true|false]   Filter by draft state
  -q, --jq expression        Filter JSON output using a jq expression
      --json fields          Output JSON with the specified fields
  -l, --label strings        Filter by label
  -L, --limit int            Maximum number of items to fetch (default 30)
  -s, --state string         Filter by state: {open|closed|merged|all} (default "open")
  -t, --template string      Format JSON output using a Go template; see "gh help formatting"
  $ gh pr list --label bug --label "priority 1"
  $ gh pr list --search "<SHA>" --state merged
[H2] gh repo edit --help | enable flags
      --enable-discussions[=true|false]                       Enable discussions in the re
      --enable-issues[=true|false]                            Enable issues in the reposit
      --enable-wiki[=true|false]                              Enable wiki in the repositor
  $ gh repo edit --enable-issues --enable-wiki
[H3] gh pr merge --help | modes
  -m, --merge[=true|false]           Merge the commits with the base branch
  -r, --rebase[=true|false]          Rebase the commits onto the base branch
  -s, --squash[=true|false]          Squash the commits into one commit and merge it into 
[H4] gh pr checkout --help
  -f, --force[=true|false]                Reset the existing local branch to the latest st
[H5] gh release create / pr list short -t
  -t, --title string                      Release title
  -t, --template string      Format JSON output using a Go template; see "gh hel
[H6] gh workflow run --help | --ref
  -r, --ref string            Branch or tag name which contains the version of the workflo
[H7] gh run watch --help | interval
  -i, --interval int               Refresh interval in seconds (default 3)
[H8] gh api --help | -F @file / --input -
from file specified by `--input`. Use `-` to read from standard input. When passing the
      --input file                            The file to use as body for the HTTP request (use "-" to read fr
  $ gh api repos/{owner}/{repo}/rulesets --input file.json
[H9] gh release create --help | notes-file
  -F, --notes-file file                   Read release notes from file (use "-" to read from standard input)
[H10] gh repo --help | subcommand count
18
[G1] git -n meanings
add:     -n, --[no-]dry-run    dry run

commit:     -n, --no-verify       bypass pre-commit and commit-msg hooks

log: 
tag:    or: git tag [-n[<num>]] -l [--contains <commit>] [--no-contains <commit>]

clone:     -n, --no-checkout     don't create a checkout

clean: usage: git clean [-d] [-f] [-i] [-n] [-q] [-e <pattern>] [-x | -X] [--] [<pathspec>...]

[G2] git grep --threads, git -f
    --[no-]threads <n>    use <n> worker threads
    -f, --[no-]force      force updates
    -f, --[no-]force      force creation, move/rename, deletion
[G3] git usage line
usage: git [-v | --version] [-h | --help] [-C <path>] [-c <name>=<value>]
[G4] git commit -F help
    -F, --[no-]file <file>
[J1] jq usage
Usage:	jq [options] <jq filter> [file...]
	jq [options] --args <jq filter> [strings...]
	jq [options] --jsonargs <jq filter> [JSON_TEXTS...]

	jq [options] --args <jq filter> [strings...]
  -r, --raw-output          output strings without escapes and quotes;
      --raw-output0         implies -r and output NUL after each output;
  -j, --join-output         implies -r and output without newline after
      --arg name value      set $name to the string value;
      --rawfile name file   set $name to string contents of file;
      --args                consume remaining arguments as positional
[N1] npm install -h option line
[-S|--save|--no-save|--save-prod|--save-dev|--save-optional|--save-peer|--save-bundle]
[-E|--save-exact] [-g|--global]
[N2] npm help config -f
[N3] npm config fetch-timeout (ms)
300000
[P1] pip list/install flag lines
  --no-deps                   Don't install package dependencies.
  --user                      Install to the Python user install directory for
  --no-binary <format_control>
  --disable-pip-version-check
  --isolated                  Run pip in an isolated mode, ignoring
  --no-input                  Disable prompting for input.
  --retries <retries>         Maximum attempts to establish a new HTTP
  --timeout <sec>             Set the socket timeout (default 15 seconds).
  --disable-pip-version-check
[P2] pip commands
18
[C1] cargo build -h optional values
  -p, --package [<SPEC>]  Package to build (see `cargo help pkgid`)
      --bin [<NAME>]      Build only the specified binary
      --example [<NAME>]  Build only the specified example
      --test [<NAME>]     Build only the specified test target
      --bench [<NAME>]    Build only the specified bench target
      --target [<TUPLE>]        Build for the target tuple
      --version <VERSION>        Specify a version to install
      --root <DIR>               Directory to install packages into
  -f, --force                    Force overwriting existing crates or binaries
      --prefix <PREFIX>          Change the prefix (indentation) of how each entry is displayed
  -f, --format <FORMAT>          Format string used for printing dependencies [default: {p}]
      --message-format <FMT>     Error format [possible values: human, short, json,
      --target-dir <DIRECTORY>  Directory for all generated artifacts
  -m, --manifest-path <PATH>  Path to Cargo.toml
      --offline               Run without accessing the network
      --frozen                Equivalent to specifying both --locked and --offline
Usage: cargo run [OPTIONS] [ARGS]...
    b                    alias: build
    c                    alias: check
    d                    alias: doc
    r                    alias: run
    rm                   alias: remove
    t                    alias: test
  -p, --package [<SPEC>]  Package to build (see `cargo help pkgid`)
  -j, --jobs <N>                Number of parallel jobs, defaults to # of CPUs.
[C2] cargo metadata json keys
["build_directory","metadata","packages","resolve","target_directory","version","workspace_default_members","workspace_members","workspace_root"]
["authors","categories","default_run","dependencies","description","documentation","edition","features"]
["crate_types","doc","doctest","edition","kind","name","src_path","test"]
[C3] cargo diagnostic span keys
["byte_end","byte_start","column_end","column_start","expansion","file_name","is_primary","label"]
[N4] npm pack --json keys
["bundled","entryCount","filename","files","id","integrity","name","shasum","size","unpackedSize","version"]
[N5] npm config list redaction (HOME sandbox)
//registry.npmjs.org/:_authToken = (protected)
registry = "https://u:***@r.example/"
```

## Appendix C: additional probes, tallies and parse-error pattern test

```
[e16] $ git config --list --show-origin
   rc=0 | file:.git/config	core.repositoryformatversion=0~file:.git/config	core.filemode=true~file:.git/config	core.bare=false~
[x1] $ gh config list
   rc=0 | api_host=~git_protocol=https~editor=~
[h-R1] $ gh pr list --help
   rc=0 | List pull requests in a GitHub repository. By default, this only lists open PRs.~~The search query syntax is documented here:~
[h-R2] gh repo view --help | Usage line
  gh repo view [<repository>] [flags]
[h-R3] gh pr list flag -R
  -R, --repo [HOST/]OWNER/REPO   Select another repository using the [HOST/]OWNER/REPO format
[n29] $ npm run x --silent
   rc=0 | RAN~
[n48b] $ npm ls -f
   rc=0 | npm warn using --force Recommended protections disabled.~t@1.0.0 /tmp/claude-1000/s/645331188365/scratchpad/ho/work~└── (empty)~
[k01] $ pip list extra
   rc=0 | Package Version~------- -------~pip     26.3~
[k02] $ npm --help
   rc=1 | npm <command>~~Usage:~
[k03] $ git commit -h
   rc=129 | usage: git commit [-a | --interactive | --patch] [-s] [-v] [-u<mode>] [--amend]~                  [--dry-run] [(-c | -C | --squash) <commit> | --fixup [(amend|reword):]<commit>)]~                  [-F <file> | -m <msg>] [--reset-author] [--allow-empty]~
[k09] $ git remote remove nope
   rc=2 | error: No such remote: 'nope'~
[k10] $ jq -f
   rc=2 | jq: Could not open .: It's a directory~
[k08] $ bash -c cargo fmt --check 2>&1 | cat -v | head -2 | cut -c1-80
   rc=0 | Diff in /tmp/claude-1000/s/645331188365/scratchpad/ho/work/cp/src/main.rs:1:~^[[31m-fn main(){let x=1;}~
[T1] ARGS-CMD-06/11 registry tally (python3 c06.py; leaf lists from `git help -a`, gh group --help walk (43 groups, 185 rows), `npm --help`, `pip --help`, curated cargo built-ins)
git: 44 leaves, 7 in registry/noun list, 37 outside (8 forbidden synonyms)
  forbidden: clone->copy, describe->inspect, diff->check, fetch->show, gc->clean, restore->import, rm->remove, switch->select
gh: 98 leaves, 22 in registry/noun list, 76 outside (11 forbidden synonyms)
  forbidden: clone->copy, cp->copy, diff->check, download->pull, pin->lock, preview->test, refresh->update, run->exec, switch->select, upload->push, view->show
npm: 72 leaves, 15 in registry/noun list, 57 outside (8 forbidden synonyms)
  forbidden: audit->check, diff->check, explain->why, ls->list, pack->build, query->search, run->exec, view->show
pip: 18 leaves, 9 in registry/noun list, 9 outside (2 forbidden synonyms)
  forbidden: download->pull, freeze->lock
cargo: 38 leaves, 16 in registry/noun list, 22 outside (4 forbidden synonyms)
  forbidden: fetch->show, info->show, new->init, run->exec
[T2] top-level command counts: git 44 (git help -a, main porcelain), gh 43 (incl. help topics), npm 72, pip 18, cargo 38 built-in (56 listed with externals)
```

Parse-error pattern test (ARGS-VAL shared caveat regex `unexpected (argument|value)|unrecognized arguments|ignored explicit argument|cannot be used multiple times|unknown option|invalid value|NoEquals|requires a value`, case-insensitive), run on probes that really were rejected:

```
git   rc=129 nomatch  git status --short=false      | error: option `short' takes no value
git   rc=129 MATCH    git status --version          | error: unknown option `version'
git   rc=128 nomatch  git log --format=JSON         | fatal: invalid --pretty format: JSON
gh    rc=1   nomatch  gh pr list --draft true       | unknown argument "true"
gh    rc=1   nomatch  gh pr list --stat open        | unknown flag: --stat
gh    rc=1   nomatch  gh pr list --state bogus      | invalid argument "bogus" for "-s, --state" flag: valid values are {open|...
gh    rc=1   nomatch  gh pr list --limit=x          | invalid argument "x" for "-L, --limit" flag: must be an integer
gh    rc=1   nomatch  gh pr view 1 --repo           | flag needs an argument: --repo
jq    rc=2   MATCH    jq --compact . a.json         | jq: Unknown option --compact
jq    rc=2   nomatch  jq --indent 9 . a.json        | jq: --indent takes a number between -1 and 7
pip   rc=2   nomatch  pip list --local=false        | (usage block, then) --local option does not take a value
pip   rc=2   nomatch  pip list --format=JSON        | (usage block, then) option --format: invalid choice: 'JSON' (choose from ...)
pip   rc=2   nomatch  pip list --bogus              | (usage block, then) no such option: --bogus
pip   rc=2   nomatch  pip list --retries x          | (usage block)
npm   rc=1   nomatch  npm bogus                     | Unknown command: "bogus"
cargo rc=1   MATCH    cargo build --release=false   | error: unexpected value 'false' for '--release' found
cargo rc=1   MATCH    cargo build --releas          | error: unexpected argument '--releas' found
cargo rc=1   MATCH    cargo tree --depth 1 --depth 2| error: the argument '--depth <DEPTH>' cannot be used multiple times
cargo rc=1   nomatch  cargo tree --depth            | error: a value is required for '--depth <DEPTH>' but none was supplied
cargo rc=1   MATCH    cargo build --color=banana    | error: invalid value 'banana' for '--color <WHEN>'
```

Result: 6 of 20 genuine rejections match. Every cargo rejection except the missing-value one matches (4 of 5), jq 1 of 2, git 1 of 3, gh 0 of 5, pip 0 of 4, npm 0 of 1.

Default-marker regexes (ARGS-VAL-08 `\(default[:)]`, ARGS-VAL-19 `\[default:`) against the same help texts: `gh pr list --help` has 2 hits for `\(default` and 0 for `\(default[:)]` (it prints `(default 30)`); `cargo tree -h` has 2 hits for `\[default:` and 0 for `\(default[:)]`; `pip install --help` has 7 hits for `\(default` (format `(default 15 seconds)`) and 0 for `\(default[:)]`; `git log -h` has 0 of both.
