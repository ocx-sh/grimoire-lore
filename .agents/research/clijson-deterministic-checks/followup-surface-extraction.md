---
title: "Surface extraction follow-up: how a stdlib Python script gets one surface.json out of a CLI, and what each route loses"
topic: "Help-walk, framework introspection and completion-script routes for extracting a CLI argument surface; measured per-field fidelity on ocx, grim, uv, gh, cargo, git, argparse scripts, commander 15 and click 8.3; the surface.json shape and the fidelity line"
agent: clijson wave 2, follow-up to FAM-GATE (clijson-deterministic-checks.md Open questions)
model: claude-sonnet-5-5 (sonnet)
date_researched: 2026-12-11
sources_count: 24
scope: "Extraction only (FAM-GATE-01, -02, -09, Probe 1 and 2). Lint rules over the dump stay in the siblings. Not measured because no toolchain is installed: swift-argument-parser, System.CommandLine, cobra in-process (Go absent). Those rows are documentation-only and marked UNVERIFIED."
---

# Surface extraction follow-up

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
- [Effect on the existing ruleset](#effect-on-the-existing-ruleset)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

1. **No single route recovers the whole surface. Use a primary route plus one cross-check route, and print which fields each supplied.** Measured on ocx 0.6.8 against its typed `cli.json`: the `--help` walk gets 345/345 visible long flags and 0/17 hidden args. The fish completion script gets 369/369 reached long flags including 13/13 hidden ones, but no option lines for 4 of 81 nodes.
2. **The completion script is the cheapest way to see hidden flags and commands of a binary you do not own, when the binary is clap with `clap_complete`.** ocx: 13/13 hidden flags and 4/4 hidden commands. grim: the one hidden flag (`publish --tag`) and the hidden `consent` group. uv: 113 distinct hidden long flags absent from `--help`. This contradicts wave 1's claim that a binary-only route cannot see hidden fields.
3. **clap_complete fish output emits no option lines for commands at depth 3 or deeper.** ocx lost 4 of 81 nodes (14 args). grim lost 4 `config registry *` nodes. A completion-only route is incomplete at depth 3, so always merge it with the help walk.
4. **Completion scripts list aliases as extra nodes.** ocx gave `x`, `rm`, `package x`, `index ls`; grim gave `consent`. A leaf set built from completions without alias filtering overcounts (FAM-GATE-09).
5. **clap prints `[env: X]` only when the author set `.env()`.** ocx has 0 such declarations and documents 9 env names in prose. The `--help` text carries all 9 (9/9) and `-h` carries 0/9. SEAM env checks on a help-only dump must mine prose from `--help`, never from `-h`.
6. **Repeatability is recoverable for positionals and lost for flags.** ocx: 32/32 repeatable positionals show `...`, 0/32 repeatable flags show any marker. argparse `append`: 7/40 repeatable options marked. click `multiple`: 0/5. Only the introspection route knows.
7. **Switch defaults never print.** ocx: 8 of 176 args that carry a default were recovered from the help walk (the 8 non-switch ones).
8. **Value names are not value types.** ocx value types are 7 kinds (`switch`, `string`, `path`, `identifier`, `choice`, `platform`, `integer`). Help shows `<FILE>`, `<PATH>`, `<IDENTIFIER>`. A walk records `value.name` and marks `value.type` lost.
9. **argparse: use the AST route first, runtime capture second.** Runtime capture of `parse_args` reached 60 of 70 catalog scripts (9 `SystemExit` before parsing, 1 import error) and recovered everything (defaults, nargs, action, `help=SUPPRESS`, `deprecated`). The help walk gets 452/455 options, 25/25 choices, 7/73 defaults, 7/40 repeatables, 0/2 hidden.
10. **commander 15 and click 8 allow a no-edit capture.** commander: hook `Command.prototype.parseAsync` and import `run`; 13 nodes, 33 options recovered with `defaultValue`, `argChoices`, `negate`, `hidden`, `envVar`. click: `top_level.to_info_dict(ctx)`; 48 nodes, 106 options, 5 `multiple`, 15 defaults.
11. **A help walk is slow where the runtime is slow.** serena (click): 44.1 s for 48 invocations (0.9 s each). ocx: 0.5 s for 75. gh: 12.9 s for 300 nodes, and the 300-node cap was hit. A walk must print `invocations`, `seconds` and `capped`.
12. **Seven measured false-parse classes exist, and each needs a row filter.** Naive row detection produced 384 junk rows of 953 on grim (long-help possible-value bullets), 130 flag-less rows of 2328 on gh (prose bullets), 1 phantom `--annotation` row on ocx, and 1 `[addr]` mis-read as a choice list on commander. A row without a flag token is dropped and counted.
13. **Headingless and negation layouts break a generic parser.** git 2.43 prints no `Options:` heading: a heading-based parser got 84 rows where 1640 exist (5%). 1062 of 1640 git rows (65%) use `--[no-]name` and must be expanded to two flags.
14. **`-h` exit codes carry no signal.** git `-h` exits 129 on 148 of 163 commands. A walker must record `rc` and never use `rc == 0` as "help worked".
15. **Never trust a bracketed value as a choice list.** `[a|b]` is a click metavar convention and a choice list (2 of 11 click "choices" were custom metavars such as `[PROJECT_NAME|PROJECT_PATH]`). The same bracket marks an optional value in commander (`--host [addr]`). The choices flag is recorded as `confidence: heuristic`.
16. **Prose defaults are not parser defaults.** commander: 6 `(default: ...)` hits, 4 are parser `defaultValue`, 2 are hand-written prose. Tag each default's source (`marker` or `prose`).
17. **The wave-1 Probe 1 option regex is wrong on 4 layouts.** It fails on argparse `-o FILE, --output FILE`, short-only `-C <DIR>`, cargo `--verbose...` and git `--[no-]x`. Use a flag-token scan on the row's spec column.
18. **Add `extractor.recovers` (positive list) beside `extractor.lost`.** "Absent means lost" is unsafe for fields such as `repeatable`, which are legitimately absent when false. Provenance per field makes `did-not-run` mechanical.
19. **The fidelity line is 6 key groups on one line.** `extractor`, `walked`, `recovers`, `lost`, `suspect` and `crosscheck`, in this order. A zero must be printed as `0`, never omitted.
20. **swift-argument-parser and System.CommandLine were not measured.** Swift's `ToolInfoV0` documents `shouldDisplay`, `isRepeating`, `defaultValue`, `allValues` and no env field. The newer `--help-dump-tool-info-v1` is a draft PR. UNVERIFIED on a binary.

## Findings

Scratch programs live in `/tmp/claude-1000/s/645331188365/scratchpad/sx/` (`hw.py` walker, `fish.py`, `cmp2.py`, `cmpfish.py`, `argp.py`, `argcmp.py`, `cmd.mjs`, `clk.py`). Versions: ocx 0.6.8, grim 0.16.0, uv 0.13.9, gh 2.105.0, cargo 1.100.1, git 2.43.0, Python 3.14.10, commander 15.0.0, click 8.3.1. Every run used closed stdin, `NO_COLOR=1`, `COLUMNS=200`.

### 1. Ground truth and the walker

1. **The truth is ocx's `cli.json` baseline, which matches the installed binary.** `ocx --version` fails (ocx has no `--version`), `ocx version` prints `0.6.8`, and `crates/ocx_schema/contract/baseline/cli.json` is the v0.6.8 golden (wave 1: `baseline/RELEASE = v0.6.8`). It lists 81 nodes (4 hidden) and 445 args. Each arg carries `hidden`, `env`, `default`, `repeatable`, `deprecated`, `num_args`, `conflicts`, `requires`, `required` and a typed `value`. Measured: `python3 -I cmp_ocx.py` printed `truth nodes 81 hidden nodes 4 walk nodes 75`.
2. **The prototype walker is generic.** It runs `<bin> <path> --help`, heads-sections by line shape (`Commands:`, `CORE COMMANDS`, `{a,b}`), and parses a row by scanning its spec column for flag tokens. It reads `[default: x]`, `(default x)`, `[env: X]`, `[possible values: ..]`, `{a|b}`, and `...`. It is the algorithm proposed in the rules below, not the wave-1 regex.

### 2. Route 1: the help walk

3. **ocx, `--help`, 75 invocations in 0.5 s.** Command: `python3 -I hw.py ocx.json -- ocx` prints `ocx nodes=75 inv=75 sec=0.5 args=420`. Against `cli.json`:

   | Field | Truth | Recovered |
   |---|---|---|
   | nodes | 81 | 75 (missing `launcher`, `launcher exec`, `launcher shim`, `package describe`, `package info`, `run`: 4 hidden plus 2 children of a hidden node) |
   | visible long flags | 345 | 345 |
   | shorts | 64 | 64 |
   | switch vs valued | 162 switches, 183 valued | 162 and 183 correct |
   | positionals | 54 | 54 |
   | repeatable positionals | 32 | 32 (`...`) |
   | repeatable flags | 32 | 0 |
   | choices | 30 | 27 |
   | non-switch defaults | 8 | 8 |
   | args carrying any default | 176 | 8 |
   | env names | 9 | 0 as `[env:]` marker, 9 from `--help` prose, 0 from `-h` |
   | hidden args | 17 | 0 |
   | `conflicts` | 89 visible | 0 |
   | `requires` | 16 | 0 |
   | `required` flags | 7 | 0 (not parsed from the usage line in this prototype; UNVERIFIED whether the usage line suffices) |

   The wave-1 figure of 107 lost `conflicts` counts hidden and positional args too; the visible-flag count here is 89 (103 across all 445 args).
4. **`-h` loses the prose.** `python3 -I hw.py ocx_h.json --help-flag -h -- ocx` recovered the same flags and defaults but `env_prose` fell from 9 to 0. ocx's short help truncates descriptions.
5. **uv: 61 nodes, 2157 rows, 0.4 s.** 1249 rows (58%) carry an `[env: ...]` marker, 15 a `[default: ]`, 213 a possible-values marker, 134 a `...`. uv writes env as ``[env: `UV_CONSTRAINT`=]`` or `[env: UV_DEV=]`; the regex must allow backticks and a trailing `=`. Measured: `uv add --help`.
6. **gh (cobra): 300 nodes, 12.9 s, cap reached.** Layout is `USAGE`, `FLAGS`, `INHERITED FLAGS`, defaults as `(default 30)` and enumerations in prose (`Filter by state: {open|closed|merged|all} (default "open")`). 238 rows had a `(default ..)`; 1 possible-values set was recovered, because the enumeration is prose. Measured: `gh pr list --help`.
7. **cargo 1.100.1: 18 nodes, 425 rows.** The command list uses rows such as `build, b    Compile the current package`. The first run read the name as `build,` and found 13 nodes; stripping the comma gave 18. Option sections use custom headings (`Package Selection:`, `Target Selection:`), and possible values wrap onto continuation lines. 1 default was found; `defaults to # of CPUs` in prose was not. Measured: `cargo --help`, `cargo build --help`.
8. **git 2.43: headingless.** `git commit -h` prints a `usage:` block, a blank line, then rows indented by 4 with group titles lacking a colon. A heading-based parser over `git --list-cmds=main` (163 commands) got 84 rows. Inserting an `Options:` heading at the first blank line gave 1640 rows, of which 1062 (65%) contain `--[no-]x` and 156 are short-only. `-h` exited 129 on 148 of 163 commands. Measured: `git commit -h`, `git --list-cmds=main`.
9. **click (serena 8.3.1): 48 nodes, 44.1 s.** `python3 -I hw.py serena.json -- serena` printed `serena nodes=48 inv=48 sec=44.1 args=106`. The 108 `--` flag pairs equal the introspection set exactly. click truncates command summaries with `...` (`Open the Serena dashboard viewer for a given...`). 0 of 5 `multiple` options carry a marker. 11 rows carry a possible-values set, but the truth has 9 `Choice` params: 2 are custom metavars such as `--project [PROJECT_NAME|PROJECT_PATH]`.
10. **commander 15 (grim-indexer): 13 nodes, 46 rows, 1.1 s.** The help prints choices as `(choices: "github", "gitlab")` and defaults as `(default: "dist")`. The prototype parsed 0 of 3 choices (format not implemented, the text is present), found 6 defaults against 4 parser defaults, and mis-read `--host [addr]` as a choice list.

### 3. Route 2: framework introspection

11. **clap.** `Command::get_arguments`, `get_subcommands`, `get_positionals`, `get_all_aliases` ("both visible and hidden") and `build()` exist ([Command docs](https://docs.rs/clap/latest/clap/struct.Command.html)). `Arg` exposes `get_env`, `get_default_values`, `get_possible_values`, `is_hide_set`, `is_hide_env_set`, `get_action`, `get_num_args`, `get_value_delimiter`, `is_global_set`, `is_required_set`, `get_value_names` ([Arg docs](https://docs.rs/clap/latest/clap/struct.Arg.html)). Whether `get_arguments` includes hidden args and propagated globals is **UNVERIFIED** in the docs read. ocx calls `cmd.get_arguments()` in `crates/ocx_schema/src/docs/read.rs`, and its `cli.json` includes `hidden: true` args (17), so the walk does include hidden ones in practice. grim has 8 `CommandFactory` hits and 0 `get_arguments` hits: no exporter exists. The documented limit: `debug_assert` "will not help with asserts in ArgMatches" ([Command docs](https://docs.rs/clap/latest/clap/struct.Command.html)).
12. **argparse.** `parser._actions` is private and undocumented. The official docs cover `deprecated=` (added 3.13), `argparse.SUPPRESS` for hiding, and `exit_on_error` (3.9), and name no public enumeration API ([argparse docs](https://docs.python.org/3/library/argparse.html)). Measured runtime capture: replace `ArgumentParser.parse_args` and `parse_known_args` with a function that records `self` and raises, then `runpy.run_path(script)`. Result over `skills/*/checks/*.py`: `Counter({'ok': 60, 'exit': 9, 'err:ModuleNotFoundError': 1})`. Recovered per option: `option_strings`, `action` class, `nargs`, `default`, `choices`, `required`, `metavar`, `type`, `deprecated`, hidden (`help == SUPPRESS`). 118 parser nodes, 455 options, 98 positionals.
13. **argparse help walk against that truth.** `python3 argcmp.py` printed `opt 452/455`, `choices 25/25`, `default 7/73`, `repeatable 7/40`, `switch_novalue 97/97`, `hidden_found 0/2`, no false-positive flags. 3 options missed in `nav_depth.py`.
14. **click.** `top_level.to_info_dict(click.Context(top_level))` returned 48 nodes, 106 options, 37 arguments, 63 flags, 9 `Choice`, 5 `multiple`, 15 non-flag defaults, 2 `required`, 0 `hidden`, 0 `envvar`. The page that documents `to_info_dict` was truncated in the fetch ([click API](https://click.palletsprojects.com/en/stable/api/)), so the doc claim is **UNVERIFIED**; the measured dict keys are the evidence. Note: `show_default` defaults hide most defaults from help (11 shown against 15 present).
15. **commander 15.** Capture: import `index.js`, replace `Command.prototype.parseAsync` with a function that stores `this` and throws, then call the exported `run(argv)`. Result: 13 nodes, 33 options with `flags`, `long`, `short`, `required`, `optional`, `variadic`, `mandatory`, `negate`, `defaultValue`, `envVar`, `argChoices`, `hidden`. 3 choices, 4 defaults, 2 negate, 22 required-value, 0 env, 0 hidden. The README documents `.env()`, `.hideHelp()`, `.choices()`, `.default()`, `.helpInformation()` and `.configureHelp()`, but not the `.options` and `.commands` properties ([commander README](https://github.com/tj/commander.js/blob/master/Readme.md)). The properties exist in 15.0.0 (measured) but are undocumented there: treat as UNVERIFIED API stability.
16. **cobra.** `Command` has `Hidden`, `Deprecated`, `Aliases`, `Annotations`, `Commands()`, `Flags()`, `LocalFlags()`, `InheritedFlags()` ([pkg.go.dev](https://pkg.go.dev/github.com/spf13/cobra)). Go is not installed here, so no in-process walk was measured (UNVERIFIED). The hidden `__complete` command exists (`Hidden: true`, `ShellCompRequestCmd = "__complete"`, [completions.go](https://raw.githubusercontent.com/spf13/cobra/main/completions.go)). Whether it filters hidden flags is not shown in the excerpt: UNVERIFIED.
17. **swift-argument-parser.** `ToolInfoV0` carries `serializationVersion`, and `CommandInfoV0` carries `shouldDisplay`, `aliases`, `subcommands`, `arguments`. `ArgumentInfoV0` carries `kind`, `shouldDisplay`, `isOptional`, `isRepeating`, `parsingStrategy`, `names`, `valueName`, `defaultValue`, `allValues`, `allValueDescriptions`, `completionKind`. It has no env field ([ToolInfo.swift](https://github.com/apple/swift-argument-parser/blob/main/Sources/ArgumentParserToolInfo/ToolInfo.swift)). The flag `--experimental-dump-help` is named by search results and a forum thread; `--help-dump-tool-info-v1` is in an open draft PR opened 2025-09-23 ([PR 817](https://github.com/apple/swift-argument-parser/pull/817)). Not run: no Swift toolchain. UNVERIFIED on a binary.
18. **System.CommandLine.** Symbols are enumerable in code (`Subcommands`, `Options`, `Arguments`, `Aliases`, `Recursive`, `Required`, `Arity`, `DefaultValueFactory`). Built-in directives documented are `[diagram]` and `[suggest]` ([MS Learn](https://learn.microsoft.com/en-us/dotnet/standard/commandline/syntax)). No documented machine-readable dump. Help layout was not probed (no .NET). UNVERIFIED for help-text parsing.

### 4. Route 3: completion scripts

19. **ocx fish script vs `cli.json`.** `ocx shell completion --shell fish` yields 674 lines. Parsed with `fish.py` and compared with `cmpfish.py`: 81 nodes (4 hidden nodes present), 356/356 visible long flags, 13/13 hidden long flags, 65/65 shorts, 356/356 "takes a value" flags (`-r`), 32/32 choice sets (`-a`). Repeatable: 10 of 35 (only where the description says "Repeatable"). Env: 0/9. Defaults, `conflicts`, `requires`, `required`: absent. 4 nodes at depth 3 (`package cascade check`, `package cascade repair`, `package description push`, `package description pull`) have no option lines (`grep -c "from check\|from repair" ocx.fish` printed 0), so 14 args were lost. Alias nodes leaked: `x`, `rm`, `package x`, `index ls`.
20. **grim and uv.** grim fish (915 lines) vs help walk: 447 common long-flag pairs, 1 completion-only (`publish --tag`, a `#[arg(long, hide = true)]` in `src/command/publish.rs:69`), 0 walk-only flags; 12 completion-only nodes (the hidden `consent` group and `help` pseudo-nodes), and 4 walk-only nodes (`config registry add|fields|list|rm`, depth 3). uv fish (5672 lines): 77 nodes against 61 in the walk (16 hidden, e.g. `auth helper`, `build-backend ...`), 2096 common pairs, 113 distinct hidden long flags (1149 node-flag pairs, 61 nodes each for global ones such as `no-color`, `no-preview`, `python-fetch`).
21. **cobra dynamic completion as a source.** `gh __complete pr list --` printed flag names with one-line descriptions and a trailing `:4` directive. Over 40 two-word nodes the long-flag sets were identical to the help walk: 273 both, 0 help-only, 0 complete-only. It gives no shorts, value types or defaults. It spawns the binary once per node, the same cost as a help walk.
22. **clap_complete status.** The `aot` module is the documented ahead-of-time path; `generator` and `shells` are deprecated, and dynamic `CompleteEnv` is behind `unstable-dynamic` ([clap_complete](https://docs.rs/clap_complete/latest/clap_complete/)). The docs read do not say whether hidden items are emitted; the ocx, grim and uv scripts show that they are (measured).

### 5. False-parse classes of the help walk (measured)

| # | Class | Measured | Remedy |
|---|---|---|---|
| F1 | Long-help possible-value bullets (`- plain: Human-readable ...`) read as option rows | grim: 384 junk rows of 953 without an indent bound; 0 with indent <= 8 | Row needs a flag token and indent <= 8 |
| F2 | Prose bullets at column 0 (gh `- \`api_host\`: ...`) | gh: 130 flag-less rows of 2328 (5.6%) even with the indent bound | Drop rows with no flag token, print the count |
| F3 | A description line that starts with `--flag` | ocx `package push`: 1 phantom `--annotation` row (naive only) | Indent bound relative to the section's row indent |
| F4 | Comma-joined alias rows `build, b` | cargo: 13 nodes before the fix, 18 after | Strip `,` and `:` from the first token, record the rest as aliases |
| F5 | `[x]` read as a choice list | commander `--host [addr]` (1 false); click `[PROJECT_NAME\|PROJECT_PATH]` (2 of 11) | Mark choices `confidence: heuristic` unless a `possible values:` or `choices:` marker is present |
| F6 | Prose default read as a parser default | commander: 2 of 6 | Record `default.source = marker\|prose` |
| F7 | Headingless layout | git: 84 of 1640 rows parsed | Per-tool layout profile; a heading injection after the `usage:` block |
| F8 | `--[no-]x` | git: 1062 of 1640 rows | Expand to `--x` and `--no-x` with `negates` |
| F9 | Truncated summaries and long-vs-short help | click `...`; ocx `-h` loses 9/9 env prose | Walk with the long form; keep summaries as `help_truncated` |
| F10 | Walk cap | gh: 300 nodes hit the cap | Print `capped=true` and fail when the cap is hit |

## Per-framework fidelity table

Fractions are measured unless marked. "n/m" is recovered over truth. "-" means the route cannot carry the field. "doc" means documented but unmeasured (UNVERIFIED on a binary).

| Field | clap 4 help walk | clap 4 completion (fish) | clap native (`get_arguments`) | cobra help walk | cobra `__complete` | argparse help walk | argparse capture | click help walk | click `to_info_dict` | commander help walk | commander capture | swift dump-help | System.CommandLine |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| nodes (visible) | 75/75 | 77/81 incl. hidden | 81/81 (ocx `cli.json`) | 300 (cap) | via flags per node | 118/118 | 118 (60/70 scripts) | 48/48 | 48 | 13/13 | 13 | doc | doc |
| hidden nodes | 0/4 | 4/4 | 4/4 | UNVERIFIED | UNVERIFIED | - | n/a | 0 (none exist) | `hidden` key | 0 (none exist) | `_hidden` | `shouldDisplay` (doc) | `Hidden` (doc) |
| long flags | 345/345 | 369/369 reached, depth 3 lost | 445 | all (273/273 vs complete) | 273/273 | 452/455 | all | 108/108 | 108 | 33/33 | 33 | doc | doc |
| shorts | 64/64 | 65/65 | yes | yes | no | yes | yes | yes | yes | yes | yes | `names` (doc) | `Aliases` (doc) |
| hidden flags | 0/17 | 13/13 | 17/17 | UNVERIFIED | UNVERIFIED | 0/2 | 2/2 | 0 (none exist) | `hidden` | 0 (none exist) | `hidden` | doc | doc |
| value name | 183/183 | no | yes | `string`, `int` kind words | no | yes | `metavar` | yes | yes | yes | yes | `valueName` (doc) | doc |
| value type | no | no | 7 kinds | kind word only | no | no | `type` callable | no | `type` dict | no | no | no | `ValueType` (doc) |
| switch vs valued | 162/162 | 356/356 | yes | yes | no | 97/97 | yes | yes | `is_flag` | yes | yes | `kind` (doc) | doc |
| defaults | 8/176 (switch defaults never print) | no | 176/176 | `(default x)` 238 rows | no | 7/73 | 73/73 | 11/15 | 15/15 | 6 (4 parser, 2 prose) | 4/4 | `defaultValue` (doc) | `DefaultValueFactory` (doc) |
| env names | 0/9 marker, 9/9 prose with `--help` | 0/9 | 9/9 | not shown | no | n/a | n/a | 0/0 | `envvar` | 0/0 | `envVar` | no env field (doc) | n/a |
| repeatable flags | 0/32 | 10/35 (prose) | 72/72 | `strings` kind words | no | 7/40 | 40/40 | 0/5 | 5/5 | 0 (variadic 0) | `variadic` | `isRepeating` (doc) | `Arity` (doc) |
| repeatable positionals | 32/32 | no | yes | `...` | no | `[X ...]` | yes | no | yes | yes | yes | doc | doc |
| possible values | 27/30 | 32/32 | 33/33 | prose only (1) | on request | 25/25 | 25/25 | 11 (9 true, 2 false) | 9/9 | 0/3 (format not parsed), 1 false | 3/3 | `allValues` (doc) | `AcceptOnlyFromAmong` (doc) |
| deprecated | marker count only | no | 8/8 | no | no | no | `deprecated` (3.13+) | no | no | no | UNVERIFIED | no | no |
| `conflicts` / `requires` | 0/89, 0/16 | no | yes | no | no | no | mutually exclusive groups (`_mutually_exclusive_groups`, not measured) | no | no | no | no | no | no |
| `required` | not measured | no | yes | no | no | not measured | 11/11 | no | 2/2 | no | `mandatory` | `isOptional` (doc) | `Required` (doc) |
| aliases | `[alias: rm]` in prose | extra nodes (4 leaked) | yes | `ALIASES` block | no | no | `_SubParsersAction` names | no | no | no | `aliases()` | `aliases` (doc) | `Aliases` (doc) |
| cost | 75 runs, 0.5 s | 1 run | in-process | 300 runs, 12.9 s | 1 run per node | 118 runs | 1 run per script | 48 runs, 44 s | 1 run | 13 runs, 1.1 s | 1 run | 1 run (doc) | none documented |

## Effect on the existing ruleset

| Rule ID | Verdict | New rule text | Evidence |
|---|---|---|---|
| Verdict 2 ("walk lost ... 9/9 env links") | CONTRADICTED in part | Replace "9 of 9 env links" with "0 of 9 `[env:]` markers; 9 of 9 recovered from `--help` prose; 0 of 9 under `-h`". | Finding 3 and 4: `env_prose 9`, then `env_prose 0` under `-h`. |
| FAM-GATE-01 rationale ("a help walk cannot see hidden fields, so rules cannot run") | CONTRADICTED | "Export `surface.json` from the parser's own model for owned CLIs. For a binary you do not own, merge the help walk with its shell completion script when it has one; hidden commands and flags then come from the completion side and carry `src: completion`." | Findings 19 and 20: 13/13 hidden flags and 4/4 hidden nodes (ocx), `publish --tag` (grim), 113 hidden flags (uv). |
| Probe 1 algorithm (option regex) | CONTRADICTED | "Find flags by scanning the row's spec column for `--?[A-Za-z][\w-]*` tokens. Do not anchor on `(-\w),\s+(--...)`." | Findings 7, 8, 13: the anchored regex fails on argparse `-o FILE, --output FILE`, `-C <DIR>`, `--verbose...`, `--[no-]x`. |
| Probe 1 ("Recurse on every row under a `Commands:` heading ... no depth cap") | SHARPENED | "Recurse with a node cap (default 400) and invocation timeout. Print `capped=true` and fail when the cap is hit. Strip `,` and `:` from the row name and keep the rest as aliases." | gh 300-node cap hit; cargo `build, b`; finding 7 and 6. |
| Probe 1 ("Known false positives") | SHARPENED | Add classes F1-F10 and require the walk to print the count of dropped rows per class. | Finding table F1-F10. |
| Probe 1 (`lost` list "remove `default` only if switch defaults print") | CONFIRMED | Keep. | ocx 8 of 176 defaults recovered; gh and commander print only authored defaults. |
| FAM-GATE-01 (extractor kinds) | SHARPENED | Extend `extractor.kind` with `help+completion`, `argparse-runtime`, `click-info`, `commander-capture`. | Findings 12 to 15. |
| FAM-GATE-02 (fidelity line) | SHARPENED | Fix the line grammar (rule FAM-GATE-24 below) and require the zero-recovered fields to be printed. | Fidelity table; findings 3, 9, 10. |
| FAM-GATE-09 (leaf set equals case-table keys) | SHARPENED | "Build the leaf set from the help walk, remove completion nodes that are aliases of a walked node, and treat completion-only non-alias nodes as hidden leaves that need an exemption row." | Finding 19: `x`, `rm`, `package x`, `index ls` leaked as nodes; grim `consent` hidden. |
| Probe 2 (argparse AST: "reliable, 419 calls, 0 dynamic") | SHARPENED | "Runtime capture is the cross-check, not the primary: it reached 60 of 70 scripts. Use the AST for the surface and capture for resolved defaults and `deprecated`." | Finding 12: 9 `SystemExit`, 1 import error. |
| Probe 1 "Cannot decide" (hidden surface) | SHARPENED | "Hidden surface is decidable from a completion script (clap_complete) when one exists, and undecidable from `--help` alone." | Findings 19 and 20. |
| SEAM env derivation on a help dump | SHARPENED | "On a help-only dump, mine env names from `--help` prose with `\b<PREFIX>_[A-Z0-9_]+\b` and mark each `env.source = prose`. Never mine from `-h`." | Finding 4. |
| surface.json v1 `extractor.lost` | SHARPENED | Add `extractor.recovers` and per-field `src` (rule FAM-GATE-25). | Summary 18. |
| surface.json v1 (`value{type,name,optional}`) | CONFIRMED | Keep; a help walk fills `name`, never `type`. | 183/183 names, 7 types only in `cli.json`. |
| Open question "commander and swift extraction" | CONFIRMED and partly closed | commander: capture works (13 nodes, 33 options). Swift: documented schema, not measured. | Findings 15 and 17. |
| FAM-GATE-03 (`debug_assert`) | CONFIRMED | Keep. | Clap docs name the limit "will not help with asserts in ArgMatches". |

## Normative guidance candidates

Check class is **deterministic+probe** (a script decides) or **judgment+heuristic** (a named reading).

**FAM-GATE-24 - The fidelity line grammar (MUST).**
- Rule: every extractor and every check that reads a dump prints, as its first output line, `fidelity: extractor=<kind>(<framework>,<help-flag>) version=<tool version> | walked nodes=<n> invocations=<n> seconds=<s> capped=<true|false> | recovers=<csv> | lost=<csv> | suspect rows_dropped=<n> classes=<F-ids> prose_defaults=<n> heuristic_choices=<n> | crosscheck=<kind>:nodes=<n>,only_there=<n>,only_here=<n>`. Every group is present; a zero prints as `0`. A rule needing a field in `lost` prints `did-not-run: <RULE> (<field>)`.
- Rationale: wave 1 requires a fidelity line but gives only an example. The measured routes differ by field (env 0/9 vs 9/9 depending on `-h` vs `--help`; hidden 0/17 vs 13/13 depending on merging completion), so a line that omits the cross-check hides a 100-point swing.
- Verification: run the extractor on a fixture help text; `grep -c '^fidelity: .* | walked .* | recovers=.* | lost=.* | suspect .* | crosscheck=' ` is 1; a planted `lost=hidden` fixture makes the hidden-flag rule print `did-not-run`.
- Class: deterministic+probe (output grep; probe is the extractor run).

**FAM-GATE-25 - Per-field provenance in surface.json (SHOULD).**
- Rule: every arg and command object carries `src`, a map from field to the route that supplied it (`help`, `completion`, `native`, `capture`, `prose`), and `extractor.recovers` lists the fields that route can supply. Absent plus not in `recovers` means "not looked at"; absent plus in `recovers` means "false or empty".
- Rationale: wave 1 says "absent never means false" but cannot tell `repeatable: absent because false` from `absent because the route cannot see it` (ocx flags: 0/32 marked by help).
- Verification: schema check on the dump: every key of an arg object is in `src`; every `lost` field appears nowhere in any arg.
- Class: deterministic+probe (schema check over the dump).

**FAM-GATE-26 - Row filter and junk-row accounting (MUST for help walks).**
- Rule: a help walk accepts an option row only when the row's spec column has at least one flag token and an indent not deeper than the section's row indent plus 2. Dropped rows are counted by class (F1 to F3) in the fidelity line. A walk that drops more than 10% of candidate rows exits 1.
- Rationale: grim: 384 junk rows of 953 (40%) without the bound; gh: 130 of 2328 (5.6%) with no flag token.
- Verification: `--self-test` over three planted fixtures (possible-value bullets, prose bullets, a description line starting `--x`); each yields zero rows and a non-zero dropped count.
- Class: deterministic+probe.

**FAM-GATE-27 - Completion merge and alias filtering (SHOULD).**
- Rule: when the tool prints a completion script (`<tool> completions <shell>`, `shell completion`, `generate-shell-completion`, `completion -s`), parse the fish script, merge it with the help walk by `(node path, long)`, and report `only_in_completion` as `hidden: true, src: completion`. Remove a completion node whose name is an alias in the walked parent's row. For a clap tool, a node at depth 3 or deeper with no completion option lines is reported `completion_gap`, never as "no options".
- Rationale: finding 19 and 20: the merge recovers 13/13 hidden flags (ocx) and 113 hidden uv flags; 4 depth-3 nodes lose all options in both ocx and grim.
- Verification: run on ocx 0.6.8 and compare to `cli.json`: 13 hidden flags found, `x` and `rm` not in the leaf set, 4 `completion_gap` nodes.
- Class: deterministic+probe (binary probe plus set compare).

**FAM-GATE-28 - Record exit code and stream of every help invocation; never use exit 0 as a success test (MUST).**
- Rule: the walker records `rc` and the stream (stdout or stderr) per node. A node is "help parsed" when it yielded at least one section heading or flag row, not when `rc == 0`.
- Rationale: git `-h` exits 129 on 148 of 163 commands.
- Verification: `--self-test` includes a fixture exiting 129 with help on stderr and expects it parsed.
- Class: deterministic+probe.

**FAM-GATE-29 - Marker-based confidence for choices and defaults (SHOULD).**
- Rule: set `possible` and `default` from a documented marker (`[possible values: ]`, `(choices: )`, `[default: ]`, `(default x)`). Treat a bare `{a,b}` as a choice list only for argparse and cobra layouts, and a bare `[a|b]` or `[x]` as a heuristic (`confidence: heuristic`). Record `default.source = marker|prose`.
- Rationale: commander `[addr]` and click `[PROJECT_NAME|PROJECT_PATH]` gave 3 false choice sets; commander gave 2 prose defaults among 6.
- Verification: fixture lines `--host [addr]` and `--p [A|B]` yield `heuristic`; ARGS-VAL rules that use `possible` skip heuristic rows and print a count.
- Class: deterministic+probe.

**FAM-GATE-30 - Prefer in-process capture where the framework allows it without editing source (SHOULD).**
- Rule: for argparse use the AST first (FAM-GATE probe 2) and `parse_args` capture to resolve defaults; for commander capture `Command.prototype.parseAsync`; for click call `to_info_dict`. Run the capture under the tool's own interpreter with the repository's environment, record the framework version, and treat a capture failure as a fallback to the help walk, never as a pass.
- Rationale: capture recovers 100% of the framework's own model in one process (click: 1 process against 48 runs and 44 s); `_actions` and `.options` are undocumented, so the version in the fidelity line is the only guard.
- Verification: the dump's `extractor.kind` is `argparse-runtime`, `click-info` or `commander-capture` and `extractor.version` is non-empty; a forced failure falls back to `help` with `lost` extended.
- Class: deterministic+probe.

**FAM-GATE-31 - Judgment: does the extractor's `value.name` imply a registry type? (judgment+heuristic).**
- Heuristic named "name-to-type reading": a help-walk `value.name` such as `<PATH>`, `<FILE>`, `<IDENTIFIER>` may be mapped to a type only through the registry's concept map, and the mapping is recorded as `value.type_source = registry`. Without a registry entry the type stays lost.
- Rationale: 7 value types exist in ocx; help shows names. ARGS-VAL-13 and -14 (delimiter on `path`) need type, and a guessed type produces false findings.
- Verification: reading checklist; a spot check that no `value.type` appears in a help-only dump without `type_source`.
- Class: judgment+heuristic.

## AI-agent angle

- **The agent reads one `--help`, calls the surface known, and writes a rule over a field the route cannot see.** Hidden 0/17, env 0/9 as markers, `conflicts` 0/89: each is a field where a clean pass is a silent miss. The fidelity line (FAM-GATE-24) and `did-not-run` are the guard.
- **The agent picks `-h` for speed.** On ocx it costs all 9 env names. Pin the long form in the walker, not in the agent's prompt.
- **The agent trusts a generic regex.** The anchored `(-\w), (--x)` form misses argparse, git and cargo layouts, so a cross-tool run reports "0 findings" on layouts it cannot read. Row accounting (FAM-GATE-26) shows parsed and dropped counts.
- **The agent treats a completion script as authoritative.** It lists aliases as nodes and drops depth-3 options. FAM-GATE-27 states both gaps as `completion_gap`.
- **The agent edits the CLI source to export a dump.** For commander and argparse a capture needs no edit; say so in the check's `--help` so the agent does not patch product code.
- **The agent runs a 300-node walk without a time budget.** gh took 12.9 s, serena 44 s. Cap and timeout are part of the rule.

## Contested / evolving

- **Whether `Command::get_arguments` includes hidden args.** The clap docs read say only "Iterate through the set of arguments." ocx's own exporter does include hidden args (17), which is practical evidence, not a documented guarantee.
- **swift-argument-parser dump.** `--experimental-dump-help` is experimental by name; `--help-dump-tool-info-v1` is an open draft PR (2025-09-23). A forum thread, "Dropping the experimental from dump-help", exists; its outcome was not read. Schema `ToolInfoV0` has no env field.
- **clap_complete.** The dynamic `CompleteEnv` is `unstable-dynamic`; `generator` and `shells` are deprecated in favour of `aot`. The fish output shape (depth 3 gap, alias nodes) is observed behaviour, not a documented contract: re-measure at each clap upgrade.
- **commander and argparse introspection.** `Command.options` / `.commands` (commander) and `_actions` (argparse) are not documented public API. A major release can break the capture; the fallback is the help walk.
- **cobra hidden flags in `__complete`.** Not confirmed in the excerpt read; not measured (no Go toolchain). UNVERIFIED.
- **System.CommandLine help layout.** No .NET toolchain on this machine; the help text and any dump were not measured. UNVERIFIED.
- **Whether grim should ship a clap exporter.** Open since wave 1. This round shows the completion merge closes the hidden-flag gap but not defaults, `conflicts`, `requires` or value types. The owner decision stays open.

## Sources

| # | Source | Type | Used for |
|---|---|---|---|
| 1 | Measured: `crates/ocx_schema/contract/baseline/cli.json` (ocx v0.6.8 golden) vs `ocx --help` walk (`hw.py`) | primary, measured | Findings 1 to 4; fidelity table |
| 2 | Measured: `ocx shell completion --shell fish` parsed by `fish.py`, compared by `cmpfish.py` | primary, measured | Finding 19 |
| 3 | Measured: `grim completions fish` plus grep of `/home/mherwig/dev/grimoire-rs/grimoire` for `hide = true`, `env = "`, `get_arguments` | primary, measured | Finding 11, 20 |
| 4 | Measured: `uv generate-shell-completion fish`, `uv add --help`, 61-node walk | primary, measured | Findings 5 and 20 |
| 5 | Measured: `gh pr list --help`, 300-node walk, `gh __complete pr list --` over 40 nodes | primary, measured | Findings 6 and 21 |
| 6 | Measured: `cargo --help`, `cargo build --help`, 18-node walk | primary, measured | Finding 7, F4 |
| 7 | Measured: `git --list-cmds=main`, `git commit -h` over 163 commands | primary, measured | Finding 8, F7, F8 |
| 8 | Measured: runtime capture of `parse_args` over 70 `skills/*/checks/*.py` plus walk (`argp.py`, `argcmp.py`) | primary, measured | Findings 12 and 13 |
| 9 | Measured: commander 15.0.0 capture of grim-indexer (`cmd.mjs`) and its help walk | primary, measured | Findings 10 and 15 |
| 10 | Measured: click 8.3.1 `to_info_dict` of serena (`clk.py`) and its 48-node walk | primary, measured | Findings 9 and 14 |
| 11 | [clap `Command` docs](https://docs.rs/clap/latest/clap/struct.Command.html) | primary | `get_arguments`, `get_all_aliases`, `build`, `debug_assert` |
| 12 | [clap `Arg` docs](https://docs.rs/clap/latest/clap/struct.Arg.html) | primary | Getter names for env, default, hide, action, num_args |
| 13 | [clap_complete docs](https://docs.rs/clap_complete/latest/clap_complete/) | primary | `aot`, deprecated modules, unstable dynamic completion |
| 14 | [swift-argument-parser ToolInfo.swift](https://github.com/apple/swift-argument-parser/blob/main/Sources/ArgumentParserToolInfo/ToolInfo.swift) | primary | `ToolInfoV0` fields |
| 15 | [swift-argument-parser PR 817](https://github.com/apple/swift-argument-parser/pull/817) | primary | `--help-dump-tool-info-v1`, draft status |
| 16 | [Python argparse docs](https://docs.python.org/3/library/argparse.html) | primary | `deprecated=`, `SUPPRESS`, no public enumeration API |
| 17 | [commander README](https://github.com/tj/commander.js/blob/master/Readme.md) | primary | `.env`, `.choices`, `.default`, help output formats |
| 18 | [cobra on pkg.go.dev](https://pkg.go.dev/github.com/spf13/cobra) | primary | `Command` fields and flag-set methods |
| 19 | [cobra completions.go](https://raw.githubusercontent.com/spf13/cobra/main/completions.go) | primary | Hidden `__complete` command |
| 20 | [System.CommandLine syntax overview](https://learn.microsoft.com/en-us/dotnet/standard/commandline/syntax) | primary | Symbol model, `[diagram]` and `[suggest]` directives |
| 21 | [click API reference](https://click.palletsprojects.com/en/stable/api/) | primary, truncated (to_info_dict section not read) | `hidden` parameter only; the rest UNVERIFIED |
| 22 | [cobra shell-completion guide](https://cobra.dev/docs/how-to-guides/shell-completion/) | primary | Custom completion functions only; hidden flags not covered |
| 23 | [Swift Forums: Dump-help question](https://forums.swift.org/t/dump-help-question/74762) | secondary (search result, not fetched) | Mention of visibility field in dump-help; UNVERIFIED |
| 24 | [clijson-deterministic-checks.md](../clijson-deterministic-checks.md) | primary (wave 1) | Rule IDs, surface.json v1, Open questions |

## Appendix: surface.json v1 additions

```json
{"schema_version": 1, "tool": "ocx",
 "extractor": {"kind": "help+completion", "framework": "clap-4", "version": "0.6.8",
               "help_flag": "--help", "nodes": 81, "invocations": 76, "seconds": 0.6, "capped": false,
               "recovers": ["long", "short", "value_name", "choices", "positionals", "repeatable_positional", "default_valued", "env_prose", "hidden"],
               "lost": ["value_type", "default_switch", "repeatable_flag", "conflicts", "requires", "required", "deprecated"],
               "suspect": {"rows_dropped": {"F1": 0, "F2": 0, "F3": 0}, "prose_defaults": 0, "heuristic_choices": 0},
               "crosscheck": {"kind": "completion:fish", "only_in_completion": 13, "only_in_help": 0, "completion_gap_nodes": 4}},
 "root": {"path": [], "commands": [
   {"path": ["package", "describe"], "hidden": true, "src": {"hidden": "completion"}, "aliases": [], "args": []}],
  "args": [
   {"id": "config", "long": "config", "short": "c",
    "value": {"name": "FILE"},
    "env": {"name": "OCX_CONFIG", "source": "prose"},
    "repeatable": false, "hidden": false,
    "src": {"long": "help", "short": "help", "value.name": "help", "env": "prose", "hidden": "completion"}}]}}
```

A field in `extractor.lost` may not appear in any arg. A field in `extractor.recovers` that is absent from an arg means false or empty.
