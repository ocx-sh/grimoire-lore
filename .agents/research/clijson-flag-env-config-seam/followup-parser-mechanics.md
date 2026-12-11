---
title: "Parser mechanics behind the SEAM ruleset: empty env, boolean env, error-path output mode, env vs conflicts, env lists"
topic: "What do clap, argparse, click, commander, util.parseArgs and cobra/pflag/viper really do with a set-but-empty env var, boolean env strings, conflict groups, list env values, and a failed parse, and which SEAM rules does that confirm or break?"
agent: researcher (follow-up to clijson-flag-env-config-seam.md)
model: sonnet
date_researched: 2026-12-11
sources_count: 17
scope: "Measured on this machine on 2026-12-11 with clap 4.6.10, Python 3.14.10 argparse, click 8.5.1, commander 15.1.0, Node 26.13.1 util.parseArgs, cobra 1.10.2 + pflag 1.0.10 + viper 1.21.0 (built in the golang:1.24 image). Programs live in /tmp/claude-1000/s/645331188365/scratchpad/parser-mechanics/. Attaches to SEAM-05..13 and SEAM-20 of ../clijson-flag-env-config-seam.md."
---

# Parser mechanics behind the SEAM ruleset

## Table of contents

- [Summary](#summary)
- [Method](#method)
- [Findings](#findings)
  - [1. Set-but-empty env var (question a)](#1-set-but-empty-env-var-question-a)
  - [2. Boolean env strings (question b)](#2-boolean-env-strings-question-b)
  - [3. Recovering the output mode from a failed parse (question c)](#3-recovering-the-output-mode-from-a-failed-parse-question-c)
  - [4. Env values and conflict groups (question d)](#4-env-values-and-conflict-groups-question-d)
  - [5. List values from env (question e)](#5-list-values-from-env-question-e)
  - [6. Side findings](#6-side-findings)
- [Effect on the existing ruleset](#effect-on-the-existing-ruleset)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

1. **No surveyed parser gives the SEAM-07 behaviour for free.** Empty env means unset only in click 8.5.1 and viper 1.21.0. clap 4.6.10 and commander 15.1.0 treat `VAR=` as a present value. SEAM-07 therefore needs the single resolver of SEAM-11. It cannot be left to a parser env binding.
2. **clap env binding breaks SEAM-07 per type.** `VAR=` gives `Some("")` for a string, a usage error for `u32`, a usage error for a `bool` flag, and `[""]` (one empty element) for a delimited list.
3. **The uv #3000 class is alive in clap 4.6.10.** With `env = "T_SYS"` and `conflicts_with = "remote"`, `T_SYS=0`, `T_SYS=false`, `T_SYS=` and `T_SYS=1` each fail with `the argument '--remote' cannot be used with '--sys'`, under `FalseyValueParser` as well. SEAM-08 is confirmed and must stay MUST.
4. **clap conflicts are presence-based even on the command line.** `--offline=false --remote` fails with a conflict error. A value-aware conflict needs the resolver.
5. **commander 15.1.0 has the same class, and worse for booleans.** `.env('T_FLAG')` on a boolean option makes it true for any value, including `0`, `false` and the empty string. `.conflicts()` counts every non-default source, so `T_SYS=0 tool --remote` is `commander.conflictingOption`.
6. **argparse has the inverse failure.** It has no env support, and an env-derived default bypasses the mutually exclusive group: `T_SYS=1 t --remote` returns `sys=True, remote=True` with no error.
7. **cobra `MarkFlagsMutuallyExclusive` plus viper never sees env.** `T_SYS=1 t --remote` exits 0 with both effective in viper. Only `--sys --remote` and `--sys=false --remote` fail.
8. **The SEAM-13 hint "clap `overrides_with`" does not work with a parser env binding.** `T_OFF=true tool --no-offline` fails with `the argument '--no-offline' cannot be used with '--offline'`. It works with no parser env (SEAM-11) or with `num_args(0..=1)` + `default_missing_value`.
9. **click 8.5.1 fails loudly on an unknown boolean, and its own docs say otherwise.** The docs state "Any other value is interpreted as deactivating the flag". `T_FLAG=banana` raises `BadParameter`. The seam file's claim that click defaults to "unknown = false" is wrong for 8.5.1.
10. **The boolean sets differ by 6 parsers.** clap default flag: `true`/`false` only. clap `BoolishValueParser`: case-insensitive, includes `yes`, `on`, `y`. clap `FalseyValueParser`: anything not in the false set is true (`banana` is true, `" true"` is true). click: 12 literals, trimmed. commander: presence. viper `GetBool`: `strconv.ParseBool` set, so `yes` and `on` are silently false. Only a custom 8-literal parser meets SEAM-06.
11. **No parser names the env var in a bad-value error except commander.** clap prints `invalid value 'banana' for '--flag'` and click prints `'banana' is not a valid boolean`. commander prints `value 'abc' from env 'T_NUM' is invalid`. SEAM-05's "naming the variable" needs resolver-side parsing.
12. **Parser error exit codes are 2 (clap, click, argparse) and 1 (commander), never 64 or 78.** SEAM-05 and SEAM-20 must remap at the process boundary.
13. **A failed parse recovers only what was parsed before the failure point in clap and click.** `tool bogus --json` and `tool run --nope --json` lose the flag in clap (`ignore_errors(true)` reparse gives `false`). click keeps root params only for tokens before the failing command. A lenient clap pre-pass cannot see past the first unknown token either (measured, 6 shapes). SEAM-20's "not by scanning argv" is not achievable in clap without an error-path scan.
14. **argparse and commander recover best.** An argparse `parse_known_args` pre-pass with only `--format`/`--json` and `allow_abbrev=False` recovered `json=True` in 8 of 9 shapes (the 9th, `--format` with no value, raises and needs a `try`). commander keeps `opts()` for everything parsed before the throw, including `bogus --json`. A commander `--format bad` fails before later options are read, so `opts()` is empty.
15. **The minimal correct error-path pattern is the same in every parser.** Parse once. On failure, take the mode from the matches if it was recovered. Otherwise run one bounded scan for the exact tokens `--json`, `--format json`, `--format=json`, stopping at `--`. An invalid `--format` value alone never selects JSON. Measured on clap: the scan gave the right answer in all 6 shapes tried, including the two where no JSON was requested (bad `--format=bad` value, token after `--`).
16. **argparse `exit_on_error=False` works in 3.14 for every error class measured** (unknown argument, missing required, invalid choice, bad subcommand, `--format` without value), but `--help` still raises `SystemExit(0)`.
17. **argparse abbreviations silently resolve `--js` to `--json`** unless `allow_abbrev=False`. A pre-pass or a check that scans for `--json` must disable it.
18. **List env values differ in every parser.** clap `value_delimiter(',')`: split on comma, no escape (`a\,b` gives `["a\\","b"]`), `a,,b` keeps the empty element. click: whitespace, `os.pathsep` for `Path` types. commander: no split. viper `GetStringSlice`: whitespace, no CSV quoting. pflag flag values: CSV with quotes. So with cobra + viper, `--lst a,b` gives `[a b]` and `T_LST=a,b` gives `["a,b"]`.
19. **Go cobra/pflag/viper is a worst case for SEAM-05 and 06.** `GetBool` on `banana`, `yes`, `on` and `" true"` returns false with no error.
20. **Several SEAM rows need sharper text** (see the table): 05, 06, 07, 08, 09, 13, 20. Two new rules are proposed: a same-layer conflict rule and an error-path output-mode rule.

## Method

Each parser got one minimal program that declares the same set of settings (string, int, boolean, list, enum, one conflict pair) bound to env vars `T_NAME T_NUM T_FLAG T_LIST T_FMT T_SYS`, and was run in a shell loop that sets one env var per run. All programs are read-only, write nothing outside the scratch directory and are kept there.

| Parser | Version | Program (scratch dir `/tmp/claude-1000/s/645331188365/scratchpad/parser-mechanics/`) |
|---|---|---|
| clap | 4.6.10 (`cargo add clap --features derive,env`; `cargo 1.100.1`) | `clapt/src/main.rs`, `clapt/src/bin/{recover,prepass,falsey,neg,neg2}.rs` |
| argparse | Python 3.14.10 stdlib | `argp.py`, `argrec.py` |
| click | 8.5.1 | `clk.py`, `clkrec.py` |
| commander | 15.1.0 on Node v26.13.1 | `node/cmd.js`, `node/cmdrec.js` |
| util.parseArgs | Node v26.13.1 built in | `node/pa.js` |
| cobra / pflag / viper | 1.10.2 / 1.0.10 / 1.21.0 | `gop/main.go` (built with `golang:1.24` via docker; `go list -m all` printed cobra v1.10.2, pflag v1.0.10, viper v1.21.0) |

Core declarations (clap, `clapt/src/main.rs`):

```rust
#[arg(long, env = "T_NAME")] name: Option<String>,
#[arg(long, env = "T_FLAG")] flag: bool,
#[arg(long, env = "T_BOOLISH", action = ArgAction::Set, value_parser = BoolishValueParser::new())] boolish: Option<bool>,
#[arg(long, env = "T_LIST", value_delimiter = ',')] list: Vec<String>,
#[arg(long, env = "T_SYS", conflicts_with = "remote")] sys: bool,
```

Go is not guessed: Go results come from the built binary. Pieces I could not reproduce are marked UNVERIFIED in place.

## Findings

### 1. Set-but-empty env var (question a)

Command shape for every row: `env T_X= <binary>` (the empty assignment) against `T_X` unset.

| Parser | String | Int | Bool flag | List | Enum (`choices`) | Treated as | Evidence |
|---|---|---|---|---|---|---|---|
| clap 4.6.10 | `Some("")` | error `cannot parse integer from empty string` | error `a value is required for '--flag' but none was supplied` (default `bool`); `false` with `FalseyValueParser` (source `EnvVariable`) | `[""]` | error `a value is required for '--fmt <FMT>'` | **empty value** (string), **error** (typed), **one empty element** (list) | measured: `T_NAME= => Ok(... name: Some("") ...)`, `T_NUM= => Err("error: invalid value '' for '--num <NUM>': cannot parse integer from empty string")`, `T_LIST= => ... list: [""]` |
| argparse 3.14.10 | `''` (our `default=os.environ.get`) | `ArgumentError argument --num: invalid int value: ''` (argparse applies `type=` to a string default) | `''` (falsy by luck) | `['']` | not tested | **empty value**; argparse has no env feature, so this is what the common recipe does | measured: `T_NAME= => {'name': '', ...}`, `T_NUM= => ERR ArgumentError argument --num: invalid int value: ''` |
| click 8.5.1 | `None` | `None` | `None` (flag unset) | `()` | `None` | **unset**, every type | measured: `T_NAME= => {'name': None, ...}`, `T_NUM= => 'num': None`, `T_FLAG= => 'flag': None`, `T_LIST= => 'lst': ()`, `T_FMT= => 'fmt': None`; a flag with an empty env reports source `DEFAULT` |
| commander 15.1.0 | `""` (source `env`) | `0` with our `Number()` argParser (our parser's artefact; `commander` passed `''` through) | `true` (presence) | `[""]` | error `value '' from env 'T_FMT' is invalid. Allowed choices are plain, json.` | **present with empty value**; the source code tests `option.envVar in process.env` | measured `T_NAME= => {"name":""} {"name":"env"}`; code: [command.js](https://raw.githubusercontent.com/tj/commander.js/master/lib/command.js) `option.envVar in process.env` |
| viper 1.21.0 (`AutomaticEnv`) | `""` (same as unset, falls through) | (string only measured) | `GetBool` false | `[]` | n/a | **unset** (documented default) | measured `T_NAME= => name=""`, `T_LST= => list=[]`; README: "By default, empty environment variables are considered unset and will fall back to the next configuration source" |
| util.parseArgs | n/a | n/a | n/a | n/a | n/a | no env feature (UNVERIFIED in the docs, because the page fetch was truncated before the section; confirmed by program: `parseArgs` has no env input) | `node/pa.js` |

Effect: SEAM-07 holds as a resolver property in the fleet and is satisfied by default only in click and viper. The clap doc for `Arg::env` says nothing about empty values (read at [docs.rs Arg](https://docs.rs/clap/4.6.10/clap/struct.Arg.html), chunk 100000-200000: "If it is not present in the environment, then default rules will apply."), so the clap result is measured, not documented.

### 2. Boolean env strings (question b)

Matrix over `"" 0 1 false true FALSE no " true" yes on off y banana`. `ok(x)` = accepted as the value `x`; `ERR` = parser error.

| Input | clap default `bool` | clap `BoolishValueParser` | clap `FalseyValueParser` | click 8.5.1 | commander 15.1.0 | viper `GetBool` | SEAM-06 target |
|---|---|---|---|---|---|---|---|
| `""` | ERR (value required) | ERR | false | unset (None) | **true** | false | unset (SEAM-07) |
| `1` | ERR | true | true | true | true | true | true |
| `0` | ERR | false | false | false | **true** | false | false |
| `true` | true | true | true | true | true | true | true |
| `false` | false | false | false | false | **true** | false | false |
| `FALSE` | ERR | false | false | false | **true** | false | false |
| `no` | ERR | false | false | false | **true** | false | false |
| `" true"` | ERR | ERR | **true** | true (trimmed) | true | **false** | ERR (untrimmed) |
| `yes` | ERR | true | true | true | true | **false** | true |
| `on` | ERR | true | true | true | true | **false** | true |
| `off` | ERR | false | false | false | true | not run (`on` shown as false) | false |
| `y` | ERR | true | true | true | true | not run | ERR |
| `banana` | ERR | ERR | **true** | **ERR** `BadParameter: 'banana' is not a valid boolean. Recognized values: , 0, 1, f, false, n, no, off, on, t, true, y, yes` | true | **false** | ERR |

Measured commands (clap): `env T_FLAG=1 target/debug/clapt => Err("error: invalid value '1' for '--flag'")`; `env T_BOOLISH=y target/debug/clapt => ... boolish: Some(true)`; `T_F=banana target/debug/falsey => f=true`. click: `T_FLAG=" true" => 'flag': True`, `T_FLAG=banana => click.exceptions.BadParameter: ...`. commander: `T_FLAG=0 => {"flag":true} {"flag":"env"}`. viper: `T_FLAG=yes ... GetBool(flag)=false`, `T_FLAG=banana ... GetBool(flag)=false`.

Not measured (marked UNVERIFIED): clap Boolish on `n`; viper on `y`, `off`, `TRUE`.

Documentation versus behaviour:

| Claim | Source | Measured | Verdict |
|---|---|---|---|
| click: "Any other value is interpreted as deactivating the flag"; "Empty strings are interpreted as deactivating the flag" | [click options docs](https://click.palletsprojects.com/en/stable/options/) | `banana` raises `BadParameter` (exit 2 when not standalone), `T_FLAG=` is unset | docs stale or loose for 8.5.1; measured wins |
| click: whitespace is stripped | same page | `T_FLAG=" true" => True` | docs correct |
| clap `FalseyValueParser`: false literals `n no f false off 0`, anything else true | [docs.rs Arg](https://docs.rs/clap/4.6.10/clap/struct.Arg.html) | `banana => true`, `" true" => true` | docs correct |

### 3. Recovering the output mode from a failed parse (question c)

Test commands (all use a global `--format <plain|json>` and a global `--json`, subcommands `run --n <required>` and `ver`):

| Argv | clap: error kind (exit) | clap `ignore_errors(true)` reparse of the same command | clap prepass (own `Command`, no value parser, `ignore_errors`) | clap error-path scan |
|---|---|---|---|---|
| `ver --json` | OK | n/a | n/a | n/a |
| `--json bogus` | `InvalidSubcommand` (2) | **true** | not run | n/a |
| `bogus --json` | `InvalidSubcommand` (2) | **false** | `json=false` | true |
| `run --json` | `MissingRequiredArgument` (2) | true | n/a | n/a |
| `run --nope --json` | `UnknownArgument` (2) | **false** | `json=false` | true |
| `--json run --nope` | `UnknownArgument` (2) | true | n/a | n/a |
| `--format=bad --json ver` | `InvalidValue` (2) | **false** | `format=Some("bad") json=true` | true |
| `--format json run --zzz` | `UnknownArgument` (2) | true | n/a | n/a |
| `run --nope --format json` | `UnknownArgument` | n/a | n/a | true |
| `run --nope --format=bad` | `UnknownArgument` | n/a | n/a | false (correct: no JSON request) |
| `run --n -- --json --zz` | n/a | n/a | n/a | false (correct: after `--`) |
| `ver --json --help` | `DisplayHelp` | n/a | n/a | n/a |

A clap prepass (`Command::new("tool").disable_help_flag(true).ignore_errors(true)` with only `--format`/`--json`, with and without `allow_external_subcommands`/trailing positional) returned `json=false` for `bogus --json`, `run --nope --json`, `run --n 1 --json`, `bogus x --format json` and `ver --format json --bogus` (measured, `clapt/src/bin/prepass.rs`). The first unknown positional or flag ends the prepass. `Command::ignore_errors` is documented only as "Try not to fail on parse errors, like missing option values." ([docs.rs Command](https://docs.rs/clap/4.6.10/clap/struct.Command.html)). Error contexts do not hold the format: `e.get(ContextKind::InvalidArg)` gives the failing argument (`Some("--nope")`, `Some("--format <format>")`), never the output mode.

Other parsers (same command shape):

| Parser | Mechanism | Result (selected rows) |
|---|---|---|
| argparse 3.14.10 | `exit_on_error=False` plus a separate `parse_known_args` prepass with `allow_abbrev=False`, no `choices` | All of `ver --json` (root-only option after a subcommand: `ArgumentError: unrecognized arguments: --json`), `bogus --json`, `run --json`, `run --n 1 --zzz --json`, `--json --format bad ver`, `run --format json` returned `prepass_json=True`. `--format` with no value: the prepass raises `ArgumentError: expected one argument` and must be wrapped in `try`. `--json --help` still raises `SystemExit(0)` although `exit_on_error=False`. `--js` resolves to `--json` unless `allow_abbrev=False` (`Namespace(json=True)` vs `['--js', 'x']`). `--` stops the prepass (`['ver', '--', '--json']` gives `json=False`). |
| click 8.5.1 | `cli.main(args=..., standalone_mode=False)`, catch `click.ClickException`, read `e.ctx.find_root().params` | `--json bogus`: root params `{'as_json': True}` (recovered). `bogus --json`: root params `{'as_json': False}` (lost). `--json run`: root `as_json True`. `--json run --zzz`: root `as_json True`. `--format bad --json ver`: `BadParameter`, root params `{}` (lost). `ver --json`: `NoSuchOption`, root `as_json False`. Exit code of every `ClickException` here: 2. With `standalone_mode=False` an uncaught `BadParameter` propagates as a traceback (exit 1). |
| commander 15.1.0 | `exitOverride()` on program and subcommands; catch `CommanderError`; read `program.opts()` | `--json bogus` and `bogus --json`: `opts()` = `{"json":true}` both (recovered). `--json run`, `run --zzz --json`, `--json --format`: `{"json":true}`. `--format bad --json ver`: `commander.invalidArgument`, `opts()` = `{}` (lost). Exit code 1 for all errors (`exitCode=1`); help is `commander.helpDisplayed` exit 0. |
| util.parseArgs (Node 26) | `strict: false` | `run --zzz --json` gives `{"zzz":true,"json":true}`; `--json --format` gives `{"json":true,"format":true}`; `--format bad --json ver` gives `{"format":"bad","json":true}`. With `strict: true` the same calls throw `ERR_PARSE_ARGS_UNKNOWN_OPTION` / `ERR_PARSE_ARGS_INVALID_OPTION_VALUE`. A lenient `parseArgs` is a ready-made prepass. |
| cobra / pflag | not measured for recovery | UNVERIFIED. The built binary reports `unknown flag: --nope` and stops; cobra's `FParseErrWhitelist` was not exercised. |

Minimal correct pattern (the same three steps in every parser):

1. `parse` once with the real parser, exit handling disabled (clap `try_get_matches_from`, argparse `exit_on_error=False`, click `standalone_mode=False`, commander `exitOverride()`).
2. On success, read the mode from the matches. On `DisplayHelp`/`DisplayVersion` (clap) or `commander.helpDisplayed` or `SystemExit(0)` (argparse), print help and exit 0.
3. On failure, compute `mode = recovered ?? scan(argv)` where `scan` accepts only the exact tokens `--json`, `--format json`, `--format=json`, stops at `--`, and never reads an abbreviation or a bad `--format` value; then print the error as JSON when `mode == json` and exit with the family's usage code (64), whatever exit code the parser proposed.

The scan form measured on clap:

```rust
fn scan(argv: &[String]) -> bool {
    let a: Vec<&str> = argv.iter().skip(1).map(|s| s.as_str()).take_while(|s| *s != "--").collect();
    a.iter().enumerate().any(|(i, s)| *s == "--json" || *s == "--format=json"
        || (*s == "--format" && a.get(i + 1) == Some(&"json")))
}
```

### 4. Env values and conflict groups (question d)

| Parser | Mechanism | `T_SYS=0 tool --remote` | `T_SYS= tool --remote` | `T_SYS=1 tool --remote` | `tool --sys=false --remote` | Evidence |
|---|---|---|---|---|---|---|
| clap 4.6.10, `SetTrue` + `FalseyValueParser` + `conflicts_with` | declarative | error `the argument '--remote' cannot be used with '--sys'` | same error | same error | n/a (SetTrue takes no value) | `falsey.rs`: `T_SYS='0' --remote => ERR error: the argument '--remote' cannot be used with '--sys'`, also `'false'`, `''`, `'1'` |
| clap, `Option<String>` env `T_NAME` + `conflicts_with("remote")` | declarative | n/a | `T_NAME= --remote` conflicts | `T_NAME=x --remote` conflicts | n/a | `falsey.rs` output |
| clap, `Option<bool>` Boolish + `num_args(0..=1)` | declarative | error `cannot be used with '--offline [<off>]'` | n/a | error | **error**: `--offline=false --remote` | `neg2.rs` |
| argparse 3.14.10 | `add_mutually_exclusive_group` | no error: `{'sys': True, 'remote': True}` (env string `'0'` is truthy) | no error (`sys: False`) | no error: both True | n/a | `argp.py` |
| click 8.5.1 | none native; callback using `ctx.get_parameter_source` | no conflict, `sys=False` source `ENVIRONMENT` | no conflict, source `DEFAULT` | no conflict | CLI `--sys --remote` raises `UsageError('--sys and --remote conflict')` | `clkrec.py` |
| commander 15.1.0 | `.conflicts('remote')` | `commander.conflictingOption: environment variable 'T_SYS' cannot be used with option '--remote'` | same | same | n/a | `cmd.js`; code: conflict list filters only `getOptionValueSource(...) !== 'default'` |
| cobra 1.10.2 + viper 1.21.0 | `MarkFlagsMutuallyExclusive("sys","remote")` | exit 0 (no conflict; viper `sys="0"`) | exit 0 | exit 0 (`sys="1"` and `--remote`) | error `if any flags in the group [sys remote] are set none of the others can be` | `gop/main.go` |

Plus the SEAM-13 probe on clap (`neg.rs`): `plain => offline=false`; `T_OFF=true => offline=true src=EnvVariable`; `T_OFF=true --no-offline => ERR error: the argument '--no-offline' cannot be used with '--offline'`; `--offline --no-offline => offline=false`; `--no-offline --offline => offline=true`. So `overrides_with` works between two command-line flags and fails between an env-sourced flag and its negation. With `num_args(0..=1)` + `default_missing_value("true")` + Boolish, `T_OFF=1 --offline=false => offline=Some(false) src=CommandLine` (and `--offline false` with a space is accepted too).

The uv #3000 report is the same class, fixed by removing the clap-level conflict from uv ([uv #3000](https://github.com/astral-sh/uv/issues/3000), fix PR #3001 "Remove some Clap-level conflicts in argument groups"), not by a clap change. The clap 4.6.10 behaviour above shows the clap side is unchanged.

### 5. List values from env (question e)

| Parser | Mechanism | `T=a,b` | `T="a b"` | `T=` | Escape | Evidence |
|---|---|---|---|---|---|---|
| clap | `value_delimiter(',')` | `["a","b"]` | `["a b"]` | `[""]` | none: `a\,b` gives `["a\\","b"]`; `a,,b` gives `["a","","b"]` | `main.rs` |
| argparse | manual `env.split(",")` | `['a','b']` | `['a b']` | `['']` | none | `argp.py` |
| click 8.5.1 | `multiple=True, envvar=` | `('a,b',)` | `('a','b')` | `()` | none: `a\ b` gives `('a\\','b')`; `a  b c` gives 3 items | `clk.py`; `Path` options split on `:` (`T_PATHS=/a:/b` gives `('/a','/b')`), docs: "On Unix systems ... splitting happens on every colon" ([click docs](https://click.palletsprojects.com/en/stable/options/)) |
| commander | variadic `--lst <v...>` + `.env()` | `["a,b"]` | `["a b"]` | `[""]` | n/a (no split) | `cmd.js` |
| viper `GetStringSlice` | `AutomaticEnv` | `["a,b"]` | `["a","b"]` | `[]` | none: `"a,b",c` stays `["\"a,b\",c"]` | `gop/main.go` |
| pflag `StringSlice` (flag) | CSV | `--lst a,b --lst c` gives `[a b c]` | n/a | n/a | CSV quoting: `--lst 'a,"b,c"'` gives `["a" "b,c"]` | `gop/main.go` |

The click path-splitting claim also covers Windows (`;`) in the docs; the Windows result is UNVERIFIED here (not run on Windows).

### 6. Side findings

- **Env names in click**: `auto_envvar_prefix="T"` bound `--auto` to `T_AUTO` and the context-prefix source extends the prefix with the command name for subcommands (`Context.__init__` in [click core.py](https://raw.githubusercontent.com/pallets/click/main/src/click/core.py)). The subcommand form `T_RUN_N` was not measured: UNVERIFIED.
- **argparse applies `type=` to string defaults**: `T_NUM=abc` errors during `parse_args` even if `--num 5` is also passed? Not measured (UNVERIFIED); only the no-flag case (`T_NUM=` error) was measured.
- **Exit codes** measured: clap 2, argparse 2 (via `SystemExit(2)` in default mode, `ArgumentError` with `exit_on_error=False`), click `ClickException.exit_code` 2, commander 1.
- **clap derive `bool` + `env`**: `#[arg(env = ..)] flag: bool` accepts exactly `true`/`false`. `FalseyValueParser` must be named explicitly, as the clap docs say.

## Effect on the existing ruleset

IDs refer to `../clijson-flag-env-config-seam.md`.

| Rule ID | Verdict | Exact new rule text proposed | Evidence |
|---|---|---|---|
| SEAM-05 | SHARPENED | Reject an invalid value in any layer (env, file) with the tool's config-error exit (78 in the sysexits family) naming the variable, file and key, and never fall through to a lower layer; apply the same policy to enums and booleans. **Parse and validate env values in the resolver, not through a parser env binding:** no surveyed parser names the variable in its error except commander, none exits 78 (clap, argparse, click 2; commander 1), and viper `GetBool` on `banana` returns false without an error. | clap `T_FLAG=banana => invalid value 'banana' for '--flag'`; click `'banana' is not a valid boolean`; commander `value 'abc' from env 'T_NUM' is invalid`; viper `GetBool(flag)=false` for `banana` |
| SEAM-06 | SHARPENED (and a claim in the seam file CONTRADICTED) | Accept exactly `1 true yes on` / `0 false no off` (ASCII case-insensitive, untrimmed) for a boolean env var, with a custom parser: no stock parser has this set (clap default: `true`/`false`; Boolish: adds `y`; Falsey: everything else is true; click: 12 literals, trimmed; commander: presence; viper: `ParseBool`). **Correction to the rationale:** click 8.5.1 raises on an unknown value, it does not read it as false. | boolean matrix, §2; click docs state the opposite of the measured result |
| SEAM-07 | SHARPENED | Treat `VAR=` exactly like an absent var, in the resolver, for every type including lists and enums (an empty list env is no entries, never `[""]`); do not rely on a parser env binding, because clap and commander treat it as a value (`Some("")`, `""`, `[""]`) or a typed error, and only click and viper (documented) treat it as unset. Presence-class vars stay listed. | §1 table |
| SEAM-08 | CONFIRMED (class alive in clap 4.6.10, commander 15.1.0; argparse inverse) | Resolve an env-backed value before any conflict or requires check, so a set-but-false env var never counts as the flag being present. **Evaluate a conflict only among values of the same layer; a higher layer displaces a lower one instead of conflicting with it (see SEAM-29).** Probe matrix: `V=0`, `V=false`, `V=` and `V=1` each with the partner flag, plus the flag form `--x=false --partner`. | clap `T_SYS=0/false/''/1 --remote` all error; commander `conflictingOption` for `T_SYS=0`; argparse `T_SYS=1 --remote` gives both True with no error; cobra/viper exit 0 |
| SEAM-09 | SHARPENED | Write a list env var with the OS path-list separator for path lists and with commas for every other list, with no escape syntax (a value that contains the separator is not expressible in env: pass it by flag or file); make the env list, the repeated flag and the file array produce the same list in the single resolver; an empty value is no entries; the help line names the separator. Never use a parser-native env split: each does something else (§5). | clap `value_delimiter`: `a\,b` splits; click whitespace/`:`; commander none; viper whitespace; cobra+viper gives `--lst a,b` = `[a b]` and `T_LST=a,b` = `["a,b"]` |
| SEAM-11 | CONFIRMED and STRENGTHENED | Declare flags that a lower layer can also set as optional with no parser default and no parser env binding (`Option<T>`, not `default_value_t` or `env =`), and apply the default once, inside the one resolver that returns `(value, source)`. **This is the only way to get SEAM-05, 07, 08, 09 and 13 on clap and commander; a parser env binding fails each of them (measured).** | §1, §2, §4, §5 |
| SEAM-13 | SHARPENED (the clap hint is CONTRADICTED) | Give every env-backed boolean a per-call off spelling (`--no-x`) **when env is read by the resolver (SEAM-11), not by the parser**: clap `overrides_with` between a flag and its negation fails with `cannot be used with` as soon as the flag is env-bound (`T_OFF=true tool --no-offline`). The alternative `num_args(0..=1)` + `default_missing_value("true")` + Boolish makes `--offline=false` win over env but is still presence-conflicting and also accepts `--offline false` as two tokens. | `neg.rs`, `neg2.rs` |
| SEAM-20 | SHARPENED (the phrase "not by scanning argv" is CONTRADICTED for clap and click) | Declare `--format <plain\|json>` once as a parser-level global and `--json` as its exact alias; on a failed parse take the output mode from the recovered matches when present, else from one bounded error-path scan (exact tokens `--json`, `--format json`, `--format=json`, stop at `--`, never an abbreviation or an invalid `--format` value); exit 64 on any usage error and when the spellings contradict each other (`--json --format plain`). No argv scan on the success path. | clap `ignore_errors` reparse false for `bogus --json`, `run --nope --json`; click root params lost for `bogus --json`; commander `opts()` retained; argparse prepass recovered 8/9 |
| SEAM-22, 23, 24, 25, 26, 27, 28 | not touched | n/a | not part of this commission |
| SEAM-01..04, 10, 12, 14..19, 21 | not touched | n/a | not part of this commission |

## Normative guidance candidates

### SEAM-29 (new): conflicts compare same-layer values only

- **Rule:** Judge a mutual-exclusion or conflict group among values that come from the same layer (two flags on one command line, two keys in one file); a value that arrives from a lower layer than its partner is displaced by it, not reported as a conflict, and a lower-layer value that evaluates to false or unset never counts as present.
- **Rationale:** clap and commander count an env-sourced `false` as the flag being present (uv #3000), argparse and cobra/viper ignore env entirely and let both settings become effective. All four give a wrong answer for `V=1 tool --partner`: the right answer is "the flag wins, provenance says flag, env is shadowed".
- **Verification:** for each declared conflict pair `(A, B)` with an env twin on `A`: run `A_ENV=0 tool --B`, `A_ENV= tool --B`, `A_ENV=1 tool --B`, and `tool --A --B`. The first three must exit 0 and report `B` effective with `source: flag`; the last must exit 64.
- **Class:** deterministic + probe (an extension of the SEAM-08 binary probe). Algorithm: take every conflict pair from the surface dump, run the four cases in a sandbox (`env -i`), compare exit code and the `source` field of the provenance command (SEAM-14), report `tool <argv>: SEAM-29: <case> exit N`.

### SEAM-30 (new): usage errors honour the requested output mode

- **Rule:** When a parse fails, print the usage error in the requested output mode: take the mode from the recovered matches, else from one bounded scan of exact tokens `--json`, `--format json`, `--format=json` that stops at `--`; a missing or invalid `--format` value alone selects plain; exit with the family usage code (64), not the parser's 2 or 1.
- **Rationale:** clap and click lose a global `--json` that follows the first bad token and commander loses it after an invalid `--format`; an agent that writes `tool bogus --json` gets text it cannot parse.
- **Verification:** for each error class (unknown subcommand, unknown flag, missing required, invalid enum value, `--format` with no value), run both `tool <bad> --json` and `tool --json <bad>` and with `--format json`; stdout must be one valid JSON document with `schema_version`, stderr empty, exit 64. Run `tool <bad> --format=bad`: stdout must not start with `{`.
- **Class:** deterministic + probe. Algorithm: 5 error classes x 2 positions x 2 spellings (20 runs), `json.loads(stdout)`, check exit code. The static half is the existing SEAM-20 grep (argv literals outside argument declarations and tests) with an allow-list marker for the one scan helper.

### Optional supporting rule (routing only, not a new SEAM id)

- **Abbreviation guard (route to ARGS-CMD):** do not enable prefix matching of long flags (`allow_abbrev=False`; clap `infer_long_args` stays off). Verification: `tool --js x` must exit 64 and must not be read as `--json`. Class: deterministic + probe. Measured: argparse default resolves `--js` to `--json`.

## AI-agent angle

- **Biggest trap:** an agent adds `#[arg(env = "X", conflicts_with = "Y")]` or commander `.env().conflicts()` because both look declarative and correct. Both fail on `X=0`, which an agent writes to "turn it off". The probe in SEAM-29 catches it; SEAM-11's "no parser env binding" prevents it.
- **Habit transfer from click:** an agent assumes click's "empty is unset" and "unknown is false" are universal. The measured set differs in 6 ways (§2). When the agent writes the caller side, it must send one of the 8 literals only.
- **Habit transfer from argparse:** an agent builds `default=os.environ.get("X")` and loses conflict detection. Reading `env` into defaults before parsing is the same as a parser env binding.
- **Error-path JSON:** an agent that tests only `tool --json bogus` passes in clap and click. The failing shape is `tool bogus --json`, which agents write more often (gh habit). Add the 20-run grid.
- **Caller side:** to switch off a setting for one call, an agent should pass `--no-x` when the tool has it and otherwise `env -u X tool ...` or `env X=0 tool ...` only after `tool --help` shows the boolean grammar.
- **Reading list env from help:** the help line must name the separator, because the same value is read as 1 element or 2 by neighbouring parsers.

## Contested / evolving

- **click docs vs behaviour.** The 8.5.1 docs page says unknown boolean env values deactivate the flag. The measured behaviour is an error. The source of truth is the shipped version; a future click release may change this again. Re-run `clk.py` on each major bump (check script candidate).
- **clap and env-aware conflicts.** The uv fix removed clap-level conflicts instead of changing clap, and clap 4.6.10 still counts an env value as present. A future clap release could add a value-aware conflict mode; I found no issue for it in a standard web search (UNVERIFIED). The SEAM-08 probe stays valid either way.
- **Empty env: unset or value?** The usage spec says an empty value is a value (rejected by SEAM-07). click and viper say unset. clap and commander say value. The family keeps "unset" and adds the sentinel `none` (SEAM-07). This follow-up does not change that decision, only where it can be implemented (the resolver).
- **Where SEAM-30's scan is acceptable.** The seam file wanted no argv scan. A bounded scan on the error path only is the smallest deterministic pattern the measurements support; a human owner may still prefer an exemption-free "global flags must come first" rule (ARGS-CMD territory).
- **Not covered:** Windows list separators and `FParseErrWhitelist` in cobra (UNVERIFIED); grim and ocx binaries were not re-probed here.

## Sources

| # | Source | Type | Used for |
|---|---|---|---|
| 1 | Measured: clap 4.6.10 programs `clapt/src/main.rs`, `src/bin/recover.rs`, `prepass.rs`, `falsey.rs`, `neg.rs`, `neg2.rs` (scratch dir) | primary (measured) | §1-§5, SEAM-05..13, 20 |
| 2 | Measured: Python 3.14.10 argparse, `argp.py`, `argrec.py` | primary (measured) | §1, §3, §4, §5 |
| 3 | Measured: click 8.5.1, `clk.py`, `clkrec.py` | primary (measured) | §1-§5 |
| 4 | Measured: commander 15.1.0 on Node v26.13.1, `node/cmd.js`, `node/cmdrec.js` | primary (measured) | §1-§5 |
| 5 | Measured: Node v26.13.1 `util.parseArgs`, `node/pa.js` | primary (measured) | §3 |
| 6 | Measured: cobra v1.10.2 + pflag v1.0.10 + viper v1.21.0 (`gop/main.go`, built in `golang:1.24`) | primary (measured) | §1, §2, §4, §5 |
| 7 | https://docs.rs/clap/4.6.10/clap/struct.Arg.html | primary (docs) | `Arg::env`, `FalseyValueParser` |
| 8 | https://docs.rs/clap/4.6.10/clap/struct.Command.html | primary (docs) | `ignore_errors`, `try_get_matches_from` |
| 9 | https://github.com/astral-sh/uv/issues/3000 | primary (issue) | the env + conflict class, fix PR #3001 |
| 10 | https://click.palletsprojects.com/en/stable/options/ | primary (docs) | click boolean and list env rules |
| 11 | https://raw.githubusercontent.com/pallets/click/main/src/click/core.py | primary (source, partly read) | `auto_envvar_prefix` construction |
| 12 | https://docs.python.org/3/library/argparse.html | primary (docs) | `exit_on_error` (3.9), `allow_abbrev`, mutual exclusion |
| 13 | https://github.com/tj/commander.js/blob/master/Readme.md | primary (docs) | `.env()`, `exitOverride`, `conflicts()` |
| 14 | https://raw.githubusercontent.com/tj/commander.js/master/lib/command.js | primary (source) | `option.envVar in process.env`, conflict filter on source |
| 15 | https://github.com/spf13/viper/blob/master/README.md | primary (docs) | empty env is unset by default, `AllowEmptyEnv` |
| 16 | https://nodejs.org/api/util.html#utilparseargsconfig | primary (docs, fetch truncated before the section: UNVERIFIED) | parseArgs strict and error codes (behaviour taken from measurement) |
| 17 | Web search "clap-rs issue env conflicts_with environment variable counts as present" | secondary | found no dedicated clap issue; only uv #3000 and a changelog note that defaults do not count as present for conflicts (UNVERIFIED) |
