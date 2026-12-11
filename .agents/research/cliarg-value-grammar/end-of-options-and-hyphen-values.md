---
title: "Parser boundary: --, -, hyphen-leading values, abbreviation, argv injection"
topic: "Flag value grammar - which parser settings in clap, argparse and commander enforce the end-of-options boundary by construction"
agent: research subagent (clijson program, cliarg-value-grammar)
model: sonnet
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers: `--` and `-` semantics, per-argument hyphen-value policy, prefix abbreviation, argument injection when a tool forwards argv to a child, parser settings in clap 4.6 / argparse 3.14-3.15 / commander / Click, and fleet measurements (ocx, grim, grimoire-lore argparse checks).
  Not covered: secrets on argv (language sets), flag naming, boolean negation, list/map syntax (sibling topics), shell quoting of a single command string.
  Measurements were taken 2026-12-11 against ocx @fae8ca750 (target/debug/ocx), grim @f485aac7 (installed grim is older than the tree), grimoire-lore @ main, Python 3.14.10.
---

# Parser boundary: `--`, `-`, hyphen-leading values, abbreviation, argv injection

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [What the standards say about `--` and `-`](#1-what-the-standards-say-about----and--)
   2. [Argument injection is a parser-boundary bug](#2-argument-injection-is-a-parser-boundary-bug)
   3. [Prefix abbreviation](#3-prefix-abbreviation)
   4. [clap settings](#4-clap-settings-441-era-clap-46)
   5. [argparse settings and dated changes](#5-argparse-settings-and-dated-changes)
   6. [commander and Click](#6-commander-and-click)
   7. [Fleet measurements](#7-fleet-measurements)
   8. [Spawn rule](#8-spawn-rule)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Every command that accepts positionals or forwards argv MUST treat the first bare `--` as end-of-options, with every later token an operand even if it starts with `-` ([POSIX guideline 10](https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html)).
- A passthrough command (`exec`, `run`, `test -- cmd`) MUST make `--` mandatory and say so in the usage line (`Usage: ocx exec [OPTIONS] [NAMES]... -- <ARGV>...`), not leave it optional.
- In clap, `last = true` is the "mandatory `--`" switch: the arg is "only able to be accessed via the `--` syntax" ([clap Arg docs](https://docs.rs/clap/latest/clap/struct.Arg.html)). `allow_hyphen_values` alone makes `--` optional and swallows flags silently.
- Hyphen policy is per argument, never command-wide: set `allow_hyphen_values` only on the one trailing passthrough argument; use `allow_negative_numbers` (numbers only) for numeric values; never `Command::allow_hyphen_values`-style global leniency.
- A lone `-` is an operand, not an option. Document it only where it means stdin/stdout (POSIX guideline 13); a command that treats `-` as a file named `-` or as "previous" (`git switch -`) must say so in `--help`.
- Disable long-option prefix abbreviation everywhere: argparse `allow_abbrev=False`; clap simply never calls `infer_long_args` / `infer_subcommands`; Click and commander do not infer. Abbreviations turn every new flag into a breaking change ([gitcli](https://git-scm.com/docs/gitcli)).
- Measured: 0 of 59 `skills/*/checks/*.py` argparse scripts set `allow_abbrev=False`, and `channels_check.py --toda ... --self-t` is accepted and runs. ocx and grim reject `--offl` / `--versio` (clap default is no inference).
- Any code that spawns a child with a caller-supplied value MUST do one of: (a) pass the value after a literal `--` / `--end-of-options`, (b) reject a leading `-`, (c) allowlist the shape (scheme, enum). Option (c) is what fixed [CVE-2022-30129](https://www.sonarsource.com/blog/securing-developer-tools-argument-injection-in-vscode/).
- `--` is not enough for every child: `git diff HEAD --` means "paths follow"; use `--end-of-options` where a revision must follow ([gitcli](https://git-scm.com/docs/gitcli)). Know the child's `--` semantics before relying on it.
- Spawning with an argv array (never a joined string) is necessary but not sufficient: [CWE-88](https://cwe.mitre.org/data/definitions/88.html) is exactly the argv-array case where a value is read as an option.
- A validation regex like `^[\w-]+$` still admits a leading dash; require the first character to be alphanumeric ([CWE-88](https://cwe.mitre.org/data/definitions/88.html)).
- Dated: argparse 3.14 widened negative-number matching (`-2.5e-6`, `-1_234.5`); 3.14 added `suggest_on_error`, default flipped to `True` in 3.15; 3.15 makes optional `nargs=REMAINDER` consume `--` ([argparse 3.15 docs](https://docs.python.org/3.15/library/argparse.html)). Pin the interpreter version before relying on these.
- clap: `value_terminator = "--"` plus `last = true` on the same argument needs clap >= 4.5.57 (4.5.55 regressed it) per the ocx source comment; ocx pins `clap >=4.5.57, <5`.
- npm only forwards `-`-prefixed flags to a script after `--`: `npm run test -- --grep=x` ([npm docs](https://docs.npmjs.com/cli/v10/commands/npm-run-script)). Any wrapper that shells to npm must insert it.
- Prefer options-before-operands (stop option parsing at the first operand) for passthrough commands: the first non-option marks the boundary, so `--` is needed less ([nullprogram](https://nullprogram.com/blog/2020/08/01/)).
- Agents copy `--` habits from git/npm and omit them elsewhere; the smallest mechanical check is a `--help` walk asserting passthrough commands show `--` in their Usage line (see AI-agent angle).

## Findings

### 1. What the standards say about `--` and `-`

- POSIX Utility Syntax Guideline 10: "The first `--` argument that is not an option-argument should be accepted as a delimiter indicating the end of options. Any following arguments should be treated as operands, even if they begin with the `-` character." Guideline 9: "All options should precede operands on the command line." Guideline 13: the `-` operand "should be used to mean only standard input" (or standard output when an output file is specified), alternatively "a file named `-`" ([POSIX 2024 ch. 12](https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html)).
- Two consequences. `--` ends *option* parsing only for the first one that is not itself an option-argument (so `--output --` consumes `--` as the value). A single `-` never ends anything; it is a plain operand.
- `-` must be documented wherever it is special, because by the standard it is ambiguous between "stdin" and "file named `-`". Correct: `<FILE>  Input file; use - for stdin`. Incorrect: silently reading stdin for `-` with no help text, or silently opening a file named `-`.
- GNU `getopt_long` permutes arguments and accepts abbreviated long options "with no way to disable it (!)"; nullprogram says abbreviation "should be avoided" and recommends `--` to "demarcate options from non-options", and notes requiring non-options after options means the first non-option marks the boundary ([nullprogram 2020-08-01](https://nullprogram.com/blog/2020/08/01/)). Era note: that article is about C `getopt`; modern parsers (clap, argparse) have the switch.
- git's own scripting advice: "When writing a script that is expected to handle random user-input, it is a good practice to make it explicit which arguments are which by placing disambiguating `--` at appropriate places." Because `--` already separates revisions from paths in some commands, `--end-of-options` exists "for this (it also works for commands that do not distinguish between revisions in paths, in which case it is simply an alias for `--`)" ([gitcli](https://git-scm.com/docs/gitcli)).

```text
correct:   git log --end-of-options "$rev" --         # rev can never be an option
correct:   git clone --depth 1 -- "$url" "$dir"       # url can never be an option
incorrect: git log "$rev"                              # rev = "--output=/etc/x" is an option
incorrect: git diff "$ref" -- ; git diff -- "$ref"     # `--` placement changes meaning (paths vs revisions)
```

### 2. Argument injection is a parser-boundary bug

- [CWE-88](https://cwe.mitre.org/data/definitions/88.html) "Argument Injection": the product builds a command for another component "but doesn't properly delimit the arguments, options, or switches". Mitigations listed: avoid single command strings; "Use `--` to end options" (`ls -l --`); accept-known-good validation, noting `^[\w\-]+$` still permits a leading dash, so require a leading letter or digit; validate after combining sources. Worked example: a `validate_name()` allowing word chars and hyphens lets `-aR` through, yielding `ls -l -aR`.
- [CVE-2022-30129](https://www.sonarsource.com/blog/securing-developer-tools-argument-injection-in-vscode/) (VS Code git extension, fixed in 1.67.1): the `vscode://` clone deep link passed the attacker-controlled `url` to `git clone`; a value beginning with dashes was read as `--upload-pack`. The fix parsed the URL and allowlisted schemes (`file`, `git`, `http`, `https`, `ssh`), so the attacker no longer controls the first characters git sees. Sonar's lesson: "Argument injection is different from command injection": no shell metacharacters needed.
- git's own history: v2.7.6 fixed an `ssh://` URL producing "a `ssh` command line with a hostname that begins with a dash", "now prevented by forbidding such a hostname" ([git 2.7.6 release notes](https://github.com/git/git/blob/master/Documentation/RelNotes/2.7.6.adoc)); v2.14.1 forward-ported it ([git 2.14.1 release notes](https://github.com/git/git/blob/master/Documentation/RelNotes/2.14.1.adoc)). The CVE id (CVE-2017-1000117) is not on either page; it comes from the task brief, not from a fetched source. Lesson: even git rejects leading-dash values at its own spawn boundary (belt and braces beyond `--`).
- npm: "Use `--` to pass `-`-prefixed flags and options which would otherwise be parsed by npm" ([npm run-script](https://docs.npmjs.com/cli/v10/commands/npm-run-script)). The forwarder's `--` is part of the forwarded contract, not an option.

### 3. Prefix abbreviation

- git: abbreviations work "only to their unique prefix", but "you should fully spell them out when writing your scripts; later versions of Git may introduce a new option whose name shares the same prefix" (`--amen` breaks when `--amenity` arrives) ([gitcli](https://git-scm.com/docs/gitcli)). Abbreviation turns adding a flag into a breaking change for every caller that used a prefix.
- argparse: default on; `allow_abbrev=False` disables it. Python 3.5 added the parameter; before 3.8 it also disabled short-flag grouping like `-vv`, since 3.8 it does not ([argparse 3.14 docs](https://docs.python.org/3.14/library/argparse.html)). Caution from the same page: prefix matching also applies to `parse_known_args()`, so a forwarding script may consume a child's flag that is a prefix of its own.
- clap: only `Command::infer_long_args` ("Allow partial matches of long arguments or their aliases"; "The match *must not* be ambiguous at all") and `Command::infer_subcommands` (warning: "can interfere with positional/free arguments") enable it, and both "propagate to all child subcommands" ([clap Command source](https://raw.githubusercontent.com/clap-rs/clap/master/clap_builder/src/builder/command.rs)). Default is off, so for clap the rule is a negative grep.
- Click: "Why No Auto Correction?": "it's a liability for backwards compatibility"; explicit aliases belong at a higher level ([Click Why](https://click.palletsprojects.com/en/stable/why/)). The page does not literally address option prefixes; do not cite it as such.
- commander: the README documents no abbreviation feature (unknown option is an error unless `.allowUnknownOption()`); treat as off ([commander README](https://github.com/tj/commander.js/blob/master/Readme.md)).
- Distinction to keep: *aliases* (declared, stable, tested, listed in help) are fine; *inferred prefixes* (implicit, change when siblings are added) are not.

### 4. clap settings (4.6.x era; docs.rs showed 4.6.10)

Source for all rows: [clap Arg docs](https://docs.rs/clap/latest/clap/struct.Arg.html) and [Arg source](https://raw.githubusercontent.com/clap-rs/clap/master/clap_builder/src/builder/arg.rs).

| Setting | Effect | Use for |
|---|---|---|
| `Arg::last(true)` | Arg reachable only after `--`; omitting `--` gives `UnknownArgument` even if nothing else is left; usage becomes `[OPTIONS] [-- <ARG>]`. Positional only. Not recommended together with child subcommands (except with `args_conflicts_with_subcommands`). | Passthrough argv: mandatory `--`. |
| `Arg::trailing_var_arg(true)` | Everything after the first value is captured "as if the user had used a `--`"; needs `num_args(..)`; add `allow_hyphen_values` to start on an unknown flag. | Optional-`--` passthrough (`grim`-style `consent.rs` removed-verb stub). Avoid for real passthrough: `--` is silently optional. |
| `Arg::allow_hyphen_values(true)` | Values may start with `-`. "known flags get precedence over the next possible positional argument with `allow_hyphen_values(true)`"; ambiguous with `num_args`. | Only the single passthrough or `-`-leading-value argument. |
| `Arg::allow_negative_numbers(true)` | Like above "except that it only allows numbers, all other undefined leading hyphens will fail to parse". | Numeric values (`--offset -5`). |
| `Arg::value_terminator("--")` | "Sentinel to **stop** parsing multiple values of a given argument"; terminator is not stored. | Variadic list followed by passthrough: `PACKAGES... -- COMMAND...`. |
| `Command::infer_long_args` / `infer_subcommands` | Prefix matching (see 3). | Never. |
| `Command::dont_delimit_trailing_values` | Stops comma-splitting of values after `--` ([Command docs](https://docs.rs/clap/latest/clap/struct.Command.html)). | Passthrough that must preserve commas (a `,` in the child's args). |

- Correct passthrough declaration (ocx `exec`): `#[arg(allow_hyphen_values = true, last = true, num_args = 1.., required = true)] argv: Vec<String>` with the leading list `#[arg(num_args = 0.., value_terminator = "--")] names: Vec<String>`. Result: `ocx exec true --format json` fails with `error: unexpected argument '--format' found / tip: to pass '--format' as a value, use '-- --format'` (probed).
- Incorrect: `allow_hyphen_values = true` without `last` (see ocx `package exec`, finding 7): works because a `value_terminator` precedes, but the usage line shows no `--`, so `--` looks optional and the child's leading flags depend on parse order.

### 5. argparse settings and dated changes

From [argparse 3.14](https://docs.python.org/3.14/library/argparse.html) and [3.15](https://docs.python.org/3.15/library/argparse.html) docs:

- `allow_abbrev=False`: `parse_args(['--foon'])` -> `error: unrecognized arguments: --foon`. Probed 2026-12-11 on 3.14.10: with two flags `--format`/`--formatter`, `--form` errors as ambiguous; with `--format` only, `--form json` silently works, so adding `--formatter` later breaks callers. With `allow_abbrev=False` `--form` is rejected up front.
- `--`: "positional arguments may only begin with `-` if they look like negative numbers and there are no options in the parser that look like negative numbers"; otherwise insert `--` so everything after is positional.
- 3.14: negative-number matching extended to scientific notation (`-2.5e-6`), underscores (`-1_234.5`), complex (`-1.2e-3j`). On <3.14 `-2.5e-6` as a positional needs `--`. Version-gate any script that relies on it.
- `nargs=argparse.REMAINDER`: positional form gathers everything after the first positional including option-looking strings and "Any `--` consumed by the remainder is retained" (so the child sees a leading `--` unless the script strips it). 3.15 (page showed 3.15.3): optional arguments with `nargs=REMAINDER` now consume `--` and everything after, "instead of stopping at `--`". Probed on 3.14.10: `['run','--','-x']` and `['run','-x']` both give `rest=['-x']` for a positional after a command. `REMAINDER` is documented by CPython as quirky; prefer an explicit `'--'` plus `parse_known_args` split or `nargs='*'` after `--`, tested on the pinned interpreter.
- `suggest_on_error`: added 3.14 (default `False`); default changed to `True` in 3.15. Does not help with abbreviation; keep `allow_abbrev=False` regardless. Suggestions only apply to string `choices` and subparser names.
- `allow_abbrev=False` before 3.8 also broke `-vv`; the 3.8 fix means supporting >=3.8 is safe.

### 6. commander and Click

- commander (README, current; requires Node >= 22.12): `--` ends options and remaining args "used without being interpreted"; by default options may appear before or after arguments; `.passThroughOptions()` processes only options before the command-arguments; `.enablePositionalOptions()` looks for program options only before subcommands; `.allowUnknownOption()` suppresses the unknown-option error; "Negative numbers are special and are accepted as an option-argument"; `--no-` prefix long names negate booleans ([commander README](https://github.com/tj/commander.js/blob/master/Readme.md)).
- Passthrough in commander: `.passThroughOptions()` requires `.enablePositionalOptions()` on the parent to take effect; verify against the commander version in lockfile (not fetched here). Do not combine `.allowUnknownOption()` with a command that forwards argv unless `--` is also enforced: it makes typos silently succeed.
- Click: no prefix inference; "Why No Auto Correction?" explains the stance ([Click Why](https://click.palletsprojects.com/en/stable/why/)). Click's `context_settings={"ignore_unknown_options": True, "allow_extra_args": True}` is its passthrough pair (not fetched here; flag as unverified).

### 7. Fleet measurements

Measured 2026-12-11.

| Probe | Result |
|---|---|
| `git grep -l 'allow_abbrev *= *False' -- '*.py'` in grimoire-lore | 0 files. 69 `*.py` files mention `ArgumentParser`; 59 of them under `skills/*/checks/`. The brief said 60; the measured count is 59. |
| `channels_check.py --toda 2026-01-01 --self-t` | Runs, prints `channels_check self-test: ok` (two prefix abbreviations accepted). |
| `positioning_check.py --ro /tmp --help` | `--ro` accepted as `--root`. |
| `grep allow_hyphen_values` in `crates/ocx_cli` | 4 production sites: `command/exec.rs:97`, `toolchain_exec.rs:84`, `package_test.rs:143`, `patch_test.rs:112`. Others in `ocx_schema`/`ocx_sdkgen` are tooling that exports the flag. The brief said 20/23; those figures count tooling and tests, not parser declarations. |
| `grep value_terminator\|last = true` in `crates/ocx_cli` | `value_terminator = "--"` on `exec.rs:92`, `toolchain_exec.rs:76`, `package_test.rs:78,92`; `last = true` on `toolchain_exec.rs:84`, `package_test.rs:143`, `patch_test.rs:112`, `launcher/exec.rs:40`, `launcher/shim.rs:51`. |
| `infer_long_args\|infer_subcommands` in ocx and grim | 0 (clap default: off). |
| `ocx --offl index list` | `error: unexpected argument '--offl' found / tip: a similar argument exists: '--offline'` (no inference; typo hint only). |
| `grim --versio` | same shape, `tip: a similar argument exists: '--version'`. |
| `ocx exec true --format json` | rejected, tip says `-- --format`. |
| `ocx exec -- true --format json` | parses; reaches project lookup (`no ocx.toml found`), i.e. `--format json` is not eaten by ocx. |
| `ocx package exec nosuch:1 echo hi` (no `--`) | `error: the following required arguments were not provided: <COMMAND>...`. |
| `ocx package exec nosuch:1 -x` | `error: unexpected argument '-x' found / tip: to pass '-x' as a value, use '-- -x'`. |
| `ocx package exec nosuch:1 -- -x` | parses; fails later on package resolution only, `-x` reaches the command slot. |
| `ocx package exec --help` usage | `Usage: ocx package exec [OPTIONS] <PACKAGES>... <COMMAND>...`: no `--` in the usage line though it is required. `ocx exec --help` correctly shows `-- <ARGV>...` and says "`--` is mandatory". Inconsistency between two sibling passthrough commands. |

Spawn sites with caller-supplied values:

- ocx `exec`, `package exec`, `package test`, `patch test`, `launcher exec/shim`: argv forwarded to a child via exec. Because the child *is* the intended command, the leading-`-` value reaching the child's parser is the feature; the risk is the opposite direction, ocx's own flags being misparsed (guarded by `last`/terminator). `launcher exec` takes `pkg_root` as a first positional with `last = true` for the rest; a `pkg_root` beginning `-` is rejected by clap as an unknown flag and later path-validated against an allowlist (`validate_launcher_pkg_root`).
- ocx `plugin_dispatch.rs:140` forwards `argv[1..]` to a plugin binary unchanged: pure passthrough by design.
- grim `catalog/index_git.rs:87` uses `["clone","--depth","1","--quiet","--no-local","--",source,target]`; `git_cmd.rs` tests assert `["ls-remote","--","x"]`, `["clone","--","x","y"]`, `["push","--","origin","b"]`; `index_announce.rs` pushes with `"--"` before remote and branch; `git_cmd.rs` also forces `-c protocol.ext.allow=never` before the verb (blocks `ext::sh -c ...` URLs). This is the model: separator plus protocol hardening.
- grim gaps (candidates, not proven exploitable): `index_announce.rs:269` `git checkout --quiet -b <branch>` where `branch` comes from `branch_name(namespace, relatives)` (value shape derived internally, not user-supplied; `-b` takes its argument so a leading `-` would be read as the branch name only when `-b` is absent); `oci/git_provenance.rs:316` and `telemetry/vcs.rs:68` run `git -C <dir> <fixed args>` with only `dir` caller-supplied, and `-C` consumes its operand so `dir` cannot be an option. `command/rate.rs:623` passes `rating_provider::site_host(host)` as the value of `--hostname` to `gh`/`glab` (value of an option; `--hostname -x` is still parsed by gh's cobra as the value, but `--hostname=<v>` is the safest form).
- grim `hook-core/pipeline.rs:1241` runs `Command::new(program).args(rest)` from a hook handler argv (configuration-authored, not caller values): an argv array, so no shell injection; the program name is data from config.

### 8. Spawn rule

Decision procedure for a value `v` that reaches a child's argv:

1. Child documents `--` and `v` is an operand: insert `--` immediately before `v` (git, npm, most GNU tools, clap/argparse children).
2. Child needs a revision or both revisions and paths: `--end-of-options` (git >= 2.24; verify the minimum version in the git docs before relying on it, not fetched here).
3. Child option takes `v` as its value: use the attached form `--opt=v` (never `--opt v`), so `v` cannot be split from its option; still reject a leading `-` when the option is dangerous (`--upload-pack`).
4. `v` is a URL/host/ref: allowlist the scheme or shape (CVE-2022-30129 fix), and reject a leading `-` (git 2.7.6 hostname fix) plus disable dangerous transports (`protocol.ext.allow=never`).
5. None applies: reject any `v` whose first byte is `-` with a usage error (exit 64) naming the argument.

Never `sh -c "<string with v>"`: use an argv array ([CWE-88](https://cwe.mitre.org/data/definitions/88.html)).

## Normative guidance candidates

1. **Rule:** Every command whose usage has a trailing variadic positional that is forwarded to a child MUST declare the `--` separator mandatory and show it in the usage line.
   - Rationale: a visible mandatory `--` removes the guess about what is an ocx flag and what is a child flag; ocx `exec --help` shows it, `package exec --help` does not.
   - Verify: run `<tool> <cmd> --help`, read the `Usage:` line.
   - CHECK CLASS: deterministic. Probe: binary `--help` walk. Algorithm: (1) enumerate leaf commands from `--help`; (2) for each, parse the Usage line; (3) if an argument slot is named `ARGV`, `COMMAND`, `ARGS`, `CMD` or a manifest marks the command `passthrough`, assert the regex `\s--\s` appears before that slot; (4) fail with the command path. Add: run `<cmd> <valid-first-args> <tool> --flag` without `--` and assert exit 64 and the stderr text contains `--`.

2. **Rule:** In clap, the passthrough argument MUST be declared with `last = true` (mandatory `--`) and `allow_hyphen_values = true` together; a variadic list before it MUST use `value_terminator = "--"`. Never `trailing_var_arg` for new passthrough.
   - Rationale: `last` is the by-construction enforcement; `trailing_var_arg` makes `--` silently optional ([clap Arg docs](https://docs.rs/clap/latest/clap/struct.Arg.html)).
   - Verify: static source parse of the arg attribute.
   - CHECK CLASS: deterministic. Probe: static source parse. Algorithm: scan `*.rs` for `allow_hyphen_values` inside `#[arg(...)]`/`#[clap(...)]`/`.arg(Arg::new(..)...)` attribute bodies (balanced parentheses); for each, assert the same body contains `last = true` / `.last(true)`; allowlist file:line entries with a justification comment; fail otherwise. `trailing_var_arg` in any non-allowlisted body is a failure. (Fleet today: `exec.rs:97` fails this check; `consent.rs:51` is a hidden stub.)

3. **Rule:** `allow_hyphen_values` / `allow_negative_numbers` MUST be set per argument on the single argument that needs it, never via command-wide or app-wide setting (clap `Command::allow_hyphen_values`-style globals, argparse `prefix_chars` changes, commander `.allowUnknownOption()` on a non-passthrough command).
   - Rationale: a command-wide setting turns typos like `--forma` into silent positionals.
   - Verify: parse the CLI model; count arguments with the setting per command.
   - CHECK CLASS: deterministic. Probe: schema export / source parse. Algorithm: for each command, count args with `allow_hyphen_values`; fail if >1, or if the one is not the last positional, or if the command also declares >0 `trailing_var_arg`. For commander: grep `allowUnknownOption\(` and fail unless the same chained command has `passThroughOptions()`.

4. **Rule:** Long-option prefix abbreviation MUST be off. argparse: `ArgumentParser(..., allow_abbrev=False)` on the root parser and every `add_parser(...)`. clap: no `infer_long_args` / `infer_subcommands` anywhere. commander/Click: nothing to set.
   - Rationale: adding a sibling flag later silently breaks callers who used a prefix ([gitcli](https://git-scm.com/docs/gitcli)).
   - Verify: grep.
   - CHECK CLASS: deterministic. Probe: grep. Algorithms:
     - argparse (finds a parser without the setting): `git ls-files '*.py' | xargs grep -ln 'ArgumentParser(' | xargs python3 -I tools/abbrev_check.py` where the script uses `ast` to find every call whose func ends with `ArgumentParser` or `add_parser` and fails unless keyword `allow_abbrev=False` is present. Cheap grep form: `comm -23 <(git grep -l 'ArgumentParser(' -- '*.py' | sort) <(git grep -l 'allow_abbrev *= *False' -- '*.py' | sort)` lists files lacking it (today: all 59 check scripts; note it misses multi-parser files, the AST form is exact). Subparsers: `add_parser(` does NOT inherit `allow_abbrev`; before 3.12 verify that behavior on the pinned interpreter (not documented on the page fetched).
     - clap: `git grep -nE 'infer_long_args|infer_subcommands' -- '*.rs'` must be empty.
     - Behavioural probe, any language: from `--help` pick a long flag `--flagname`; run the command with `--flagnam` (drop last char) and assert exit 64 (usage) not 0.

5. **Rule:** `--` MUST work on every command that has any positional argument, and every positional value after it MUST be taken literally.
   - Rationale: POSIX guideline 10; the only portable way to pass a `-`-leading value.
   - Verify: run `<cmd> -- -x` with a valid command shape and assert the error (if any) is about the value `-x`, never `unexpected argument '-x'`.
   - CHECK CLASS: deterministic. Probe: binary behavioural probe. Algorithm: from `--help` find commands with a positional; invoke `<cmd path> [required options] -- -probe-value` against a temp dir/offline mode; fail when stderr matches `unexpected argument|unrecognized arguments|unknown option` containing `-probe-value`. Clap and argparse pass by default; this catches hand-rolled parsers and commander configs with `allowUnknownOption`.

6. **Rule:** A lone `-` is an operand. Where it means stdin or stdout, the help text for that argument MUST say "use `-` for stdin/stdout"; where it means something else (file named `-`, previous branch), the help text MUST say that. A command MUST NOT treat `-` as stdin silently.
   - Rationale: POSIX guideline 13 permits both meanings, so the contract is whichever is documented.
   - Verify: grep help for `-` mention on file-typed arguments; feed `-` with empty stdin.
   - CHECK CLASS: deterministic for the doc, judgment for the semantics. Algorithm: for every argument whose value name matches `FILE|PATH|INPUT|OUTPUT`, run `<cmd> <opts> - </dev/null` with a sentinel timeout; if it blocks reading stdin or prints "-" in an error, assert `--help` contains the regex `(^|\s)-\s+(for|means|is)\s+std(in|out)`. Judgment question for the reviewer: "Would a caller who guessed `-` means stdin be surprised?"

7. **Rule:** A numeric option MUST accept negative values only if declared so: clap `allow_negative_numbers`, argparse default (no options that look like negative numbers), commander default. Never use `allow_hyphen_values` for numbers.
   - Rationale: `allow_hyphen_values` also swallows typo flags; `allow_negative_numbers` rejects "all other undefined leading hyphens" ([clap Arg docs](https://docs.rs/clap/latest/clap/struct.Arg.html)).
   - Verify: grep.
   - CHECK CLASS: deterministic. Algorithm: for every arg with `value_parser!(i*|f*)` / `type=int|float` that also has `allow_hyphen_values`, fail. Behavioural: run `--<numflag> -notanumber`; assert it is rejected.

8. **Rule:** Any code path that passes a caller-supplied string as an argv element to a spawned child MUST use one of: literal `--` / `--end-of-options` before it; a `v.starts_with('-')` rejection; or an allowlist of shape (scheme, enum, regex requiring a leading alphanumeric). Never `sh -c`/`cmd /C` with the value interpolated.
   - Rationale: CWE-88; CVE-2022-30129; git's own leading-dash host fix.
   - Verify: static grep plus a review that the value source is not a literal.
   - CHECK CLASS: deterministic (screening) + judgment (confirming). Algorithm (Rust): list spawn sites `git grep -nE 'Command::new\(|\.args\(|\.arg\(' -- '*.rs'`; for each site that is not a test, extract the slice array; flag if the slice contains an identifier that is not a string literal and no literal `"--"` / `"--end-of-options"` precedes it in the same slice, and no `starts_with('-')`/`is_flag_like` call appears within 15 lines above. Python: AST-find `subprocess.run|Popen|check_output` calls; same rule over the list argument; plus ban `shell=True`. Judgment: "does this value come from outside the process (CLI, file, network, env)?"; if yes the flag stands.

9. **Rule:** Spawning git (or any `--`-aware tool) with a URL/ref/path argument MUST put `--` (or `--end-of-options` if a revision follows) before the first caller value, AND pin dangerous transports when the value is a URL (`-c protocol.ext.allow=never` before the verb).
   - Rationale: grim `git_cmd.rs`/`index_git.rs` is the reference; `ext::` transports bypass leading-dash checks.
   - Verify: unit test asserting the final argv array (as `git_cmd.rs` does with `["ls-remote","--","x"]`).
   - CHECK CLASS: deterministic. Algorithm: `build_command`-style helper tested with a property test: for a generated value `v` in `{"-x","--upload-pack=sh","ext::sh -c id","-"}`, assert the produced argv has `--` at an index lower than `v`'s index and `protocol.ext.allow=never` before the verb.

10. **Rule:** Passthrough commands MUST document in `--help`: (a) the separator, (b) that the first argument after `--` is the program, (c) that no further parsing or option reordering happens, (d) the exit code of the child is propagated or wrapped, (e) one worked example with a `-`-leading child flag.
    - Rationale: agents follow help literally; absence of an example makes them omit `--`.
    - Verify: help text regex.
    - CHECK CLASS: deterministic for (a) and (e): assert help contains `-- ` followed by a `-` token in an Examples block (regex `\s--\s+\S+\s+-{1,2}\w`). Judgment for (b)-(d): "Can a reader tell, from help alone, what happens to `ocx exec -- tool --format json`?"

11. **Rule:** A passthrough command SHOULD stop its own option parsing at the first operand (options-before-operands) so that `--` is only needed for the first token being `-`-leading; when the command is variadic before the separator, require `--` anyway.
    - Rationale: first non-option marks the boundary ([nullprogram](https://nullprogram.com/blog/2020/08/01/)); consistent with POSIX guideline 9.
    - Verify: probe `<cmd> <prog> --own-flag`; assert the flag reaches the child, not the wrapper.
    - CHECK CLASS: judgment. Heuristic: "boundary clarity". Question: "For `cmd a b --x`, can I say in one sentence which side owns `--x`?" If the sentence needs a parser-internals detail, fail.

12. **Rule:** Version-gate parser behaviour: a Python script that depends on negative-number positionals in scientific notation, `suggest_on_error`, or `nargs=REMAINDER` after an option MUST declare `requires-python` accordingly (>=3.14 for the first two, >=3.15 for REMAINDER-optional consuming `--`) or avoid the feature.
    - Rationale: the same argv parses differently on 3.13/3.14/3.15 ([argparse 3.15 docs](https://docs.python.org/3.15/library/argparse.html)).
    - Verify: grep for `REMAINDER`, `suggest_on_error` and compare with `requires-python` / `# /// script` metadata.
    - CHECK CLASS: deterministic. Algorithm: `git grep -nE 'REMAINDER|suggest_on_error'`; for each file read `requires-python` (PEP 723 header or `pyproject.toml`); fail if lower bound is below the feature's added version.

13. **Rule:** clap pin: any crate using `value_terminator` together with `last` MUST require `clap >= 4.5.57`.
    - Rationale: 4.5.55 regressed that combination (ocx `toolchain_exec.rs` header comment; no upstream issue URL fetched).
    - Verify: `Cargo.toml` / `Cargo.lock` version check.
    - CHECK CLASS: deterministic. Algorithm: if `git grep -l 'value_terminator'` and `git grep -l 'last = true'` hit the same file, parse `Cargo.lock` for `name = "clap"` and assert version >= 4.5.57. Note: grim locks 4.6.10, ocx 4.6.7: both pass.

14. **Rule:** When a CLI is consumed by a tool family, passthrough commands with the same role MUST use the same separator spelling and the same usage-line shape across tools (`<tool> <verb> [OPTIONS] [NAMES]... -- <ARGV>...`).
    - Rationale: agents copy flag grammar across tools; ocx `exec` and `package exec` differ today.
    - Verify: cross-tool help diff on passthrough commands.
    - CHECK CLASS: deterministic. Algorithm: collect Usage lines for passthrough commands from each tool; normalize placeholders; assert all end in `-- <ARGV>...` (or the family's chosen spelling).

## AI-agent angle

When DESIGNING:

- Writes `allow_hyphen_values = true` on a positional and stops, so `--` is accidentally optional and ocx's own flags can be eaten by the child slot (or vice versa). Check: rule 2 static parse.
- Sets `trailing_var_arg` from muscle memory instead of `last`. Check: rule 2 grep for `trailing_var_arg`.
- Leaves argparse at defaults (all 59 grimoire-lore check scripts) because `allow_abbrev` is not in any template. Check: rule 4 AST/grep. Fix at the template: the scaffold script includes `allow_abbrev=False`.
- Documents `--` in prose but not in the usage line, or forgets to mention `-`. Check: rule 1 and 6 help-walk.
- Treats "argv array, no shell" as sufficient security and forwards user values as `git clone <url>` without `--`. Check: rule 8 spawn-site screen.
- Validates with `^[\w-]+$`. Check: grep for `\[\\w-\]` / `[\w\-]` in validation of spawn inputs; require a first-char class.
- Assumes `--` means the same for every child (`git diff HEAD --` vs `--end-of-options`). Check: rule 9 test for the git path.
- Uses `nargs=argparse.REMAINDER` without checking the interpreter (3.15 changes). Check: rule 12.

When CALLING:

- Omits `--` when wrapping a command (`ocx exec tool --format json`), gets `unexpected argument`, then "fixes" it by dropping the child's flag. Check: the error tip already says `use '-- --format'`; a calling-side rule: "on `unexpected argument '<x>' found` with a `-- <x>` tip, rerun with the tip".
- Uses abbreviations it saw in docs of another tool (`--forma`), which pass on argparse tools and fail on clap tools: same call, different outcome. Check: rule 4 behavioural probe makes the whole fleet reject uniformly.
- Puts the child's flags before `--`. Check: rule 5.
- Passes a branch or path starting with `-` unescaped. Check: spawn-site screen; at the caller side, generated argv must have `--` before data values.
- Assumes `-` means stdin everywhere. Check: rule 6 documentation grep.

## Contested / evolving

- Optional versus mandatory `--` for passthrough. git/npm make `--` optional once the first operand is seen; clap `last` makes it mandatory; ocx chose mandatory (exit 64 without it). Trend: mandatory for agent-facing CLIs, since agents cannot see parser state; optional remains common for human-first tools (`docker run`, `cargo run`). Depends on caller population: if callers include agents or scripts, mandatory.
- `trailing_var_arg` vs `last`. clap docs endorse both; `last` is stricter. Trend (clap 4.x, 2024-2026): ocx migrated toward `last = true`, with a clap 4.5.55 regression fixed in 4.5.57.
- argparse `REMAINDER`: CPython treats it as legacy and changed behaviour again in 3.15; the stable alternative is parsing up to `--` with `parse_known_args` and splitting manually. Trend: moving away from `REMAINDER`.
- Abbreviations: git keeps them for interactive use but tells scripts to spell flags in full; argparse keeps default-on for compatibility; modern frameworks (clap, Click, commander) default to off. Trend: off by default; argparse is the outlier. Judgment point: interactive-only tools may keep them, but nothing in the fleet is interactive-only (agents call everything).
- `--end-of-options` is git-specific (added in git 2.24; not fetched here). No cross-tool standard yet; other tools use `--` or reject leading `-`.
- Validation versus `--`: some say `--` makes validation unnecessary (it does, for the parser) but not for tools that interpret the value (git `ext::`, `ssh -o`), where allowlisting remains required ([CVE-2022-30129](https://www.sonarsource.com/blog/securing-developer-tools-argument-injection-in-vscode/)).
- argparse `suggest_on_error` default flip to `True` in 3.15 (as of 3.15.3) means error text on 3.15 contains "maybe you meant", while 3.14 does not: golden-text tests of argparse errors are version-sensitive.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html | POSIX Utility Conventions, guidelines 9, 10, 13 (primary) | POSIX.1-2024 | The normative text for `--`, options-before-operands, `-`. |
| https://git-scm.com/docs/gitcli | git command-line conventions (primary) | current | `--end-of-options`, spell options in full in scripts, `--` semantics. |
| https://nullprogram.com/blog/2020/08/01/ | "Conventions for Command Line Options" | 2020-08-01 | Why abbreviation and permutation should be avoided; boundary argument. |
| https://cwe.mitre.org/data/definitions/88.html | CWE-88 Argument Injection (primary) | current | Mitigation list; leading-dash regex pitfall; real CVE examples. |
| https://www.sonarsource.com/blog/securing-developer-tools-argument-injection-in-vscode/ | Sonar write-up of CVE-2022-30129 | 2022 (fixed VS Code 1.67.1) | Clone deep link to `--upload-pack`; scheme allowlist fix. |
| https://github.com/git/git/blob/master/Documentation/RelNotes/2.7.6.adoc | git 2.7.6 release notes (primary) | 2017 | Leading-dash `ssh://` hostname fix. |
| https://github.com/git/git/blob/master/Documentation/RelNotes/2.14.1.adoc | git 2.14.1 release notes (primary) | 2017 | Forward-port of that fix (no CVE id on page). |
| https://docs.npmjs.com/cli/v10/commands/npm-run-script | npm run-script docs (primary) | npm 10 | `--` forwards `-`-prefixed flags to the script. |
| https://docs.rs/clap/latest/clap/struct.Arg.html | clap Arg API (primary) | clap 4.6.10 | `last`, `trailing_var_arg`, `allow_hyphen_values`, `allow_negative_numbers`, `num_args`. |
| https://raw.githubusercontent.com/clap-rs/clap/master/clap_builder/src/builder/arg.rs | clap Arg source docs (primary) | master, 2026-12 | `value_terminator` doc and example. |
| https://raw.githubusercontent.com/clap-rs/clap/master/clap_builder/src/builder/command.rs | clap Command source docs (primary) | master, 2026-12 | `infer_long_args`, `infer_subcommands` cautions. |
| https://docs.rs/clap/latest/clap/struct.Command.html | clap Command API (primary) | clap 4.6.10 | `dont_delimit_trailing_values` (rest of page truncated, only that item read). |
| https://docs.python.org/3.14/library/argparse.html | argparse docs (primary) | Python 3.14 | `allow_abbrev`, negative numbers, `--`, REMAINDER, version table. |
| https://docs.python.org/3.15/library/argparse.html | argparse docs (primary) | Python 3.15.3 | 3.15 changes: `suggest_on_error` default, REMAINDER consuming `--`. |
| https://github.com/tj/commander.js/blob/master/Readme.md | commander README (primary) | current, Node >= 22.12 | `--`, `passThroughOptions`, `enablePositionalOptions`, negation. |
| https://click.palletsprojects.com/en/stable/why/ | Click "Why Click" | current | Stance on auto-correction as a compatibility liability. |
| ocx `crates/ocx_cli/src/command/{exec,toolchain_exec,package_test,patch_test}.rs` and grim `src/catalog/{git_cmd,index_git}.rs` (local, measured) | Fleet source | 2026-12-11 | Ground truth for the parser declarations and the spawn pattern. |

Not fetched (flagged above): NVD record for CVE-2017-1000117 (page returned no content), git `--end-of-options` minimum version, commander `passThroughOptions` prerequisite, Click `ignore_unknown_options`, the clap 4.5.55 regression upstream issue.
