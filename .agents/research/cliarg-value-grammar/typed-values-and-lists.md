---
title: "Flag value grammar: optional values, lists, maps, repeated scalars, enums, durations and sizes"
topic: "How a flag carries a non-boolean value, and which clap, argparse and commander settings enforce one grammar by construction"
agent: research worker (cliarg-value-grammar)
model: sonnet
date_researched: 2026-12-11
sources_count: 17
scope: >-
  Covers: optional-value flags, list values (comma versus repeat), map values (key=value), repeated scalars,
  enum value listing and case, durations, sizes and counts, with the exact clap 4.6.x, argparse (Python 3.15 docs)
  and commander settings. Measured on ocx 0.7.0 (debug build) and grim 0.17.1 (release build), plus the
  grimoire-lore Python checks. Not covered: "--" and "-" (sibling dive), boolean negation, flag naming, env and
  config precedence, JSON field naming for durations (JDOC-NAME reuses the standalone row in section N-DUR).
---

# Flag value grammar

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  - [1. Optional values: POSIX says avoid, GNU and clap allow, the swallow trap](#1-optional-values)
  - [2. Measured: grim swallows the next operand, ocx does not](#2-measured-grim-swallows-the-next-operand-ocx-does-not)
  - [3. Settings per library](#3-settings-per-library)
  - [4. Lists: comma, repeat, or both](#4-lists)
  - [5. Maps: split on the first =](#5-maps)
  - [6. Repeated scalars](#6-repeated-scalars)
  - [7. Enums: listing and case](#7-enums)
  - [8. Durations, sizes, counts](#8-durations-sizes-counts)
  - [9. Fleet measurements](#9-fleet-measurements)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- A flag value is exactly one argv element: `--flag value` or `--flag=value`. Optional option-arguments are the only grammar where the parser must guess; remove the guess.
- POSIX guideline 7 says "Option-arguments should not be optional"; where one exists, POSIX requires it to be attached to the option in the same argument string, and the next argument must not be treated as its value ([POSIX 12](https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html)).
- clap `num_args(0..=1)` (what `Option<Option<T>>` derives) does NOT attach the value: without `require_equals(true)` the next token is swallowed. Measured on grim 0.17.1: `grim export plugin --project example.com/x:1` took the reference as the project path and failed with an I/O error; `grim release --compression sk example.com/x:1` took `sk` as the compression value and exited 64.
- Rule: an optional-value flag is spelled `--flag[=VALUE]` with `num_args(0..=1)` + `require_equals(true)` + `default_missing_value(...)`; ocx complies 7 of 7 (measured), grim 0 of 3.
- Default is a ban: prefer two flags, or a real value word (`--compression=none|gzip`), over a flag whose bare form means something. Optional values are allowed only when the bare form is a documented, common case.
- One list grammar for the family: repeat the flag AND allow commas, via `ArgAction::Append` + `value_delimiter(',')` (clap), `action="extend"` + a comma split type (argparse), `<v...>` forbidden (commander). Never space-separated greedy values (`num_args(1..)`, `nargs="+"`) on a flag.
- Commas are forbidden as separators when a value can legitimately contain a comma: globs, regexes, free text, titles, descriptions, URLs with query strings, shell commands. Those flags are repeat-only and say so in help.
- Map values are `KEY=VALUE`, split on the FIRST `=` only, repeated per entry; the value may contain `=` (gcloud rule, [escaping](https://docs.cloud.google.com/sdk/gcloud/reference/topic/escaping)). A missing `=` is a usage error, never an implicit empty value.
- A repeated scalar is a usage error unless the flag is declared a list. Both ocx and grim already fail `--limit 1 --limit 2` with "cannot be used multiple times" (clap 4 default for `ArgAction::Set`); argparse silently keeps the last, so Python tools must set it explicitly.
- Enums: lowercase kebab or snake values, exact match, no `ignore_case`; the error lists the possible values; help lists them. ocx 39 of 39 choice flags are `[a-z0-9_]+`; both CLIs reject `JSON` and `NEVER`.
- Durations are `<integer><unit>` with units `ms s m h d` (case-sensitive, single unit, no fraction, no spaces), unit suffix mandatory in new flags, and no unit in the flag name. Existing unitless `--timeout` (5 scripts, float seconds) and `--budget-ms` violate it.
- Sizes are `<integer><unit>` with `B KiB MiB GiB` (binary, case-sensitive) or a bare integer meaning bytes; counts are plain non-negative integers with `0` documented (ocx `--jobs 0` = all cores).
- Never put units in the flag name unless the value is a bare integer of that unit AND the unit is the whole meaning (Azure: "DO NOT put units in argument names"); `--expires-in-days <DAYS>`, `--budget-ms`, `--margin-ms`, `--kill-after-s` are the fleet's violations.
- Invalid values fail loudly at parse time with exit 64 and the valid set. Env-var equivalents of a flag must fail the same way; ocx `OCX_UPDATE_CHECK_INTERVAL` silently ignores a bad value at debug log level (measured in source), which an agent cannot see.
- Mechanical enforcement is possible for 8 of the 9 rules below by walking `--help`, the clap `cli.json` golden, or `ast` over `add_argument`; the comma-forbidden-for-globs rule is the one judgment call.

## Findings

### 1. Optional values

**POSIX.** Utility Syntax Guideline 7: "Option-arguments should not be optional." Where the SYNOPSIS shows one anyway, the application "shall place any option-argument for that option directly adjacent to the option in the same argument string" and "shall not treat the next argument (if any) as the option-argument" ([POSIX Base Definitions ch. 12](https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html)). So the portable optional-value grammar is exactly `--flag=VALUE` or `-fVALUE`, never `--flag VALUE`.

**glibc getopt.** Two colons in the optstring is a "GNU extension": text in the same argv element goes to `optarg`, otherwise `optarg` is zero ([getopt(3), man-pages 6.19](https://man7.org/linux/man-pages/man3/getopt.3.html)). It follows the POSIX attached-value rule. getopt_long applies the same to `--flag=value` and does not swallow the next word.

**Library defaults diverge from POSIX.**

- clap: `num_args(0..=1)` "Flag/option hybrid"; with `default_missing_value("slow")` a bare `--mode` yields `slow` ([clap Arg docs, 4.6.10](https://docs.rs/clap/latest/clap/struct.Arg.html)). The `default_missing_value` docs state it "requires both `.num_args(0..N)` and `.require_equals(true)`" so clap can tell whether a value was supplied. The derive docs map `Option<Option<T>>` to `ArgAction::Set` + `num_args(0..=1)` and say nothing about `require_equals` ([clap derive reference](https://docs.rs/clap/latest/clap/_derive/index.html)), so the derive default is the unsafe one. `require_equals(true)`: `--config=file.conf` works, `--config file.conf` fails with `ErrorKind::NoEquals`.
- argparse: `nargs='?'` on an option consumes the next non-option token if present, otherwise yields `const` (`parse_args(['XX','--foo'])` gives `foo='c'`, but `['--foo','XX']` would swallow `XX`) ([argparse, Python 3.15](https://docs.python.org/3/library/argparse.html)). There is no `require_equals` equivalent; the only mechanical fix is not to use `nargs='?'` on flags.
- commander: `--cheese [type]` is an optional option-argument; it "will ignore arguments starting with a dash" but takes a following plain word; `.preset('20')` sets the bare value ([commander README](https://github.com/tj/commander.js/blob/master/Readme.md)). No `require_equals` exists either.
- clig.dev: "If a flag can accept an optional value, allow a special word like 'none'. Don't just use a blank value" ([CLI Guidelines](https://clig.dev/)). That is the ban variant: make the value always required and give it an explicit word.

**Correct and incorrect (clap derive).**

```rust
// WRONG: grim 0.17.1 export.rs:118-122 and publish.rs:142 (no require_equals).
#[arg(long, value_enum, num_args = 0..=1, default_missing_value = "gzip")]
compression: Option<Compression>,

// RIGHT: ocx env.rs:74-77 shape, 7 of 7 in ocx.
#[arg(long, value_enum, num_args = 0..=1, require_equals = true, default_missing_value = "gzip")]
compression: Option<Compression>,

// BEST for a new flag: no optional value at all.
#[arg(long, value_enum, default_value_t = Compression::None)]
compression: Compression,   // bare `--compression` is a usage error
```

### 2. Measured: grim swallows the next operand, ocx does not

All commands run 2026-12-11 in a scratch directory; binaries: grim 0.17.1 (`grimoire/target/release/grim`), ocx 0.7.0 (`ocx/target/debug/ocx`).

| Command | Result |
|---|---|
| `grim release --compression ./nothere example.com/x:1` | exit 64, `invalid value './nothere' for '--compression [<COMPRESSION>]'` (path swallowed as the value) |
| `grim release --compression sk example.com/x:1 --dry-run` (`sk` a valid skill dir) | exit 64, `invalid value 'sk'` (the required PATH is eaten; the user did nothing unusual) |
| `grim release sk example.com/x:1 --compression --dry-run` | exit 0, bare flag means gzip (works only because the flag is last) |
| `grim release --compression=gzip sk example.com/x:1 --dry-run` | exit 0 |
| `grim export plugin --project example.com/x:1` | exit 79, `example.com/x:1: I/O error: No such file or directory` (reference swallowed as the project path, silent mis-parse into a different error class) |
| `ocx env --shell sh` | exit 64, `unexpected argument 'sh' found` (not swallowed; `require_equals`) |

Result: the "0 of 3" audit claim holds (grim `num_args=0..=1` at `release.rs:137`, `publish.rs:142`, `export.rs:119`, none with `require_equals`). The failure is worst when the next operand is a valid value of a free-form type (path), because it parses and fails later with a misleading error. For an enum-typed value the failure is a parse error naming the wrong flag. Either way an agent that copies `--compression` from help text followed by a space gets the wrong parse. grim help prints `--compression [<COMPRESSION>]` (space-able) where ocx prints `--build-timestamp[=<BUILD_TIMESTAMP>]`, so the help form itself tells the reader which grammar applies; clap renders the `=` form only when `require_equals` is set.

The grim indexer (commander) has the same shape: `--host [addr]` at `indexer/src/cli/main.ts:198`. The Python checks in grimoire-lore have 0 optional-value flags (no `add_argument("-..", nargs="?")`).

### 3. Settings per library

| Need | clap 4.6.10 (derive) | argparse (3.9+) | commander (Node >= 22.12) |
|---|---|---|---|
| Required value, one token | default for `T`; `num_args(1)` | default | `--x <v>` |
| Optional value, safe | `Option<Option<T>>` + `num_args(0..=1)` + `require_equals(true)` + `default_missing_value` | not expressible; use two flags or a required value with a word | not expressible; use `--x <v>` with a `none`/`auto` word |
| Repeat + comma | `Vec<T>` + `value_delimiter(',')` (Vec derives `Append`) | `action="extend"` + `type=comma_list` | `.option("--x <v>", d, collect)` where `collect` splits and concatenates |
| Repeat, no comma | `Vec<T>` (no delimiter) | `action="append"` | custom `collect` without split |
| Forbid greedy values | never `num_args(1..)` on a flag; if used, `value_terminator` | never `nargs="+"`/`"*"` on a flag | never `<v...>` variadic on a flag |
| Scalar repeat is an error | default (`ArgAction::Set` conflicts with itself in 4.x; `args_override_self` opts out) | not default: last wins; no flag to forbid; check in `parse_args` | last wins by default |
| Enum, exact | `value_enum` + `ValueEnum` derive, no `ignore_case` | `choices=[...]` + explicit `metavar` | `.choices([...])` |
| Typed number | `value_parser!(u32)` or `value_parser!(u32).range(..)` | `type=int` plus range check function | `.argParser(parseIntStrict)` |
| Duration | `value_parser = parse_duration` (shared fn) | `type=duration` shared fn | `.argParser(parseDuration)` |

Source detail:

- clap `value_delimiter`: "Allow grouping of multiple values via a delimiter"; `--config=val1,val2,val3` yields three values. `default_missing_value` values are also split by it ([clap Arg](https://docs.rs/clap/latest/clap/struct.Arg.html)). clap 4.0.0 removed `require_value_delimiter` and deprecated `use_value_delimiter` in favour of `value_delimiter` ([clap CHANGELOG](https://raw.githubusercontent.com/clap-rs/clap/master/CHANGELOG.md)). Historical-only: any pre-4.0 snippet using `use_delimiter`, `multiple_values`, or `takes_value`.
- clap 4.0.0: `default_missing_value` requires `num_args(0..=N)`; `num_args(1)` no longer implies multiple values; `ArgAction::Set/SetTrue/SetFalse` conflict with themselves by default, so a repeated scalar errors unless `args_override_self(true)` ([clap CHANGELOG](https://raw.githubusercontent.com/clap-rs/clap/master/CHANGELOG.md)).
- clap greedy values: with `num_args(1..)` "clap will continue parsing values for that argument until it reaches another valid argument"; `value_terminator` is the stop sentinel and is "not stored as one of the values" ([clap Arg](https://docs.rs/clap/latest/clap/struct.Arg.html)). ocx uses `num_args = 0.., value_terminator = "--"` on trailing command positionals (`toolchain_exec.rs:76`, `package_test.rs:92`), not on flags.
- argparse: `action='extend'` since 3.8; with `nargs=None` "each character of the argument string will be appended", so a comma-split `type` must return a list ([argparse](https://docs.python.org/3/library/argparse.html)). `choices` are checked after `type` conversion; the docs do not say matching is case-sensitive (it is, by `in`). `type=bool` is a documented pitfall (`--verbose False` is True). `allow_abbrev=False` stops prefix abbreviation, relevant because an abbreviated `--comp` would silently bind.
- commander: variadic `<value...>` reads until the first dash-prefixed argument, so `--list a b operand` swallows `operand` ([commander README](https://github.com/tj/commander.js/blob/master/Readme.md)).
- oclif: `multiple: true` is greedy by default and takes space-separated values; `multipleNonGreedy` "Parse one value per flag to allow `-m val1 -m val2` but disallow `-m val1 val2`"; `delimiter` "Delimiter to separate the values for a multiple value flag" ([oclif flags](https://oclif.io/docs/flags/)). Use `multiple: true, multipleNonGreedy: true, delimiter: ','` for the family grammar.

### 4. Lists

**What the guidelines say.** POSIX guideline 8: multiple option-arguments after one option "should be presented as a single argument, using comma characters within that argument or blank characters". Guideline 11: if an option with option-arguments is repeated, the combinations "should be interpreted in the order specified" ([POSIX 12](https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html)). So POSIX endorses BOTH comma-in-one-argument and repeat, never greedy multi-token.

**Peers.** gcloud: list flags take `--list-flag=value1,value2,value3`; to carry commas start the value with `^DELIM^`: `--list-flag=^:^a,b:c,d` gives `['a,b','c,d']` ([gcloud escaping](https://docs.cloud.google.com/sdk/gcloud/reference/topic/escaping)). Helm `--set`: comma separates pairs, backslash escapes: `--set name=value1\,value2` ([Helm](https://helm.sh/docs/intro/using_helm/)). Both show the cost of comma lists: an escape mechanism you must then document, and shell quoting interacts with it (gcloud notes `^` needs `^^^^` in cmd.exe/PowerShell).

**Fleet measurement (this research, plus the audits).**

- ocx: comma+repeat 14 flags (`--group/-g` x11, `--tags` x3 via `value_delimiter(',')` at `update.rs:59`, `upgrade.rs:58`, `group_selection.rs:21`, `options/tags.rs:20`, `package_announce.rs:90`), repeat-only 27, comma-string 1 (`description push --keywords <KEYWORDS>`, "Comma-separated search keywords", a scalar string the program splits itself). `package announce` has `--tags` splitting and `--yank` not, in one command.
- grim: 3 conventions. `value_delimiter(',')` + `Append` (`--registry`, `options.rs:106`, `search.rs:133`; `search --kind`, `search.rs:88`); help-only comma claim with a plain `Vec<String>` (`--client`; a probe of `grim install --client claude,codex` stopped at "no grimoire.toml found" before any split was observable, so the split location remains untraced); deliberate no-comma (`--include`/`--exclude`, because globs contain commas, `config.rs:113-130`); plain Vec (`--only`, `--plugin`).
- ocx-mirror: `--version a,b` (`value_delimiter`, `package/options.rs:25`) beside repeated `--version` (`patch.rs:86`) and repeated `--platform` (`prepare.rs:57`).
- Python checks: repeat 34 (`action="append"`), comma string 6-8 (`.split(",")`), `nargs` 7 (`+` 4, `*` 3); no script combines delimiter and repeat; 0 uses of `action="extend"`.

**Rule derivation.** Comma+repeat is the superset: one-argument form for humans and agents typing quickly, repeated form for scripts that generate flags programmatically and for values that contain commas (the repeated form is the escape hatch, replacing gcloud's `^DELIM^` and Helm's backslash). It requires that no value in the flag's domain contains a comma. So: comma+repeat for identifiers, enum words, tags, registry names, groups, kinds; repeat-only for globs, regexes, paths (paths contain commas on all OSes), free text, commands, URLs, `KEY=VALUE` map entries (the value may contain commas). The help text of every list flag states `repeatable` and, if comma-split, `comma-separated`; the audit found this prose is "the only way to know" today.

```rust
// RIGHT: identifiers, comma+repeat, singular value name
#[arg(long, value_name = "KIND", value_delimiter = ',', action = ArgAction::Append)]
kind: Vec<Kind>,
// RIGHT: globs, repeat-only, no delimiter
#[arg(long, value_name = "GLOB")]
include: Vec<String>,
// WRONG: scalar string the program splits by hand (ocx --keywords)
#[arg(long)] keywords: Option<String>,   // then keywords.split(',') in the command body
```

```python
# RIGHT (argparse): comma + repeat via extend and a splitting type
def csv(s): return [p for p in s.split(",") if p]
p.add_argument("--only", action="extend", type=csv, default=[], metavar="ID")
# WRONG: greedy multi-token flag swallows the following positional
p.add_argument("--only", nargs="+"); p.add_argument("paths", nargs="*")
```

Python note: `action="extend"` with a default list mutates shared default in some patterns; use `default=None` and `or []` after parsing if the default list is shared. (Unverified in docs; the appended-default behaviour is documented for `append` only, see the `--foo` default `['0']` example.)

### 5. Maps

gcloud dict flags: comma-separated items, each `key=value`; "If more than one '=' is present, the first is used" ([gcloud escaping](https://docs.cloud.google.com/sdk/gcloud/reference/topic/escaping)). Helm `--set name=value` and nested `outer.inner=value` use the same first-`=` split ([Helm](https://helm.sh/docs/intro/using_helm/)). Docker `-e`, `--label`, and OCI annotations follow the same `KEY=VALUE` shape (not fetched here; treat as convention, not citation).

Decision for the family: one map entry per flag occurrence (`--annotation KEY=VALUE`, repeated), because values commonly contain commas (descriptions, URLs) and the comma-list convention then collides. Split on the first `=` with `str::split_once('=')` / `str.partition("=")`; the key must match a documented charset; the value is raw. Missing `=` is exit 64 naming the flag. Duplicate keys: last wins is the POSIX-11 reading ("interpreted in the order specified"), but the flag must say so; erroring on duplicates is safer for agents. Do not infer value types (Helm infers `null`, `[]`, numbers; that surprises agents); a map value is a string unless the flag documents a typed variant.

```rust
fn parse_kv(s: &str) -> Result<(String, String), String> {
    s.split_once('=').map(|(k, v)| (k.to_owned(), v.to_owned()))
        .ok_or_else(|| format!("expected KEY=VALUE, got `{s}`"))
}
#[arg(long, value_name = "KEY=VALUE", value_parser = parse_kv)]
annotation: Vec<(String, String)>,
```

### 6. Repeated scalars

Measured: `ocx --jobs 1 --jobs 2 about` and `ocx --log-level info --log-level debug about` both fail with `the argument '--jobs <N>' cannot be used multiple times`; `grim search --limit 1 --limit 2` fails the same way. (An unrelated `grim --jobs ...` attempt failed with `unexpected argument`: `--jobs` is on `search`, not global in grim.) The exit status is 64 (the `exit 0` in my transcript is `head`'s). This is clap 4's default ([clap CHANGELOG 4.0.0](https://raw.githubusercontent.com/clap-rs/clap/master/CHANGELOG.md)). It is the right default: POSIX 11 says repeated options-with-arguments are "interpreted in the order specified", which for a scalar has no meaning other than last-wins, and last-wins hides a wrapper-script bug where a default flag is prepended. argparse and commander use last-wins; the Python checks inherit it. Exception worth keeping: a wrapper-friendly "override" scalar (`--color` set by an alias) needs `args_override_self(true)` AND a documented statement in help.

### 7. Enums

Measured on both CLIs: `--format JSON` and `--color NEVER` are rejected with `invalid value 'JSON' for '--format <FORMAT>'` and `[possible values: plain, json]` (ocx order `json, plain`, grim `plain, json`: the value order differs between tools). `ocx --log-level INFO` is rejected. grim also prints a suggestion: `tip: a similar value exists: 'skill'` for `--kind Skill`. ocx audit: 39 of 39 choice flags have values matching `[a-z0-9_]+`.

- clap `ignore_case(true)` "Match[es] values against `PossibleValuesParser` without matching case"; unicode folding needs the `unicode` feature ([clap Arg](https://docs.rs/clap/latest/clap/struct.Arg.html)). `ValueEnum` derive defaults to kebab-case variant names and takes `rename_all` ([clap derive](https://docs.rs/clap/latest/clap/_derive/index.html)). `PossibleValue::alias` / `hide` give hidden aliases and hidden values ([PossibleValue](https://docs.rs/clap/latest/clap/builder/struct.PossibleValue.html)); ocx uses hidden aliases for `--shell=sh` (resolves to `dash`) and `--ci=github-actions`.
- argparse `choices` is exact and checked after `type`; a custom `metavar` is needed or the usage line prints the full list; "Use of `enum.Enum` is not recommended" for choices ([argparse](https://docs.python.org/3/library/argparse.html)).
- commander `.choices([...])` errors with the allowed list ([commander README](https://github.com/tj/commander.js/blob/master/Readme.md)).
- Decision: exact lowercase match, no `ignore_case` (case-insensitivity makes the accepted set larger than the documented set, and an agent that learns `JSON` works will emit it to a tool that rejects it), value charset `[a-z0-9]+(-[a-z0-9]+)*` (kebab; both ocx's `[a-z0-9_]+` and grim's lowercase pass `[a-z0-9_-]+` as the lint). Help must list the values; the error must list them. Aliases are allowed only hidden and only for renames.

### 8. Durations, sizes, counts

**Peers.**

- Go `time.ParseDuration`: "a possibly signed sequence of decimal numbers, each with optional fraction and a unit suffix", units `ns us (or µs) ms s m h`, combinable `2h45m`; no day unit ([Go time](https://pkg.go.dev/time#ParseDuration)). A unitless `"0"` is special-cased in the implementation (the doc page fetched does not say so; treat as unverified).
- Rust `humantime` 2.4.0 `parse_duration`: concatenated spans (`2h 37min`), many unit names, `d`, `w`, `M` = 30.44 days, `y` = 365.25 days, decimals (`4.2s`) ([humantime](https://docs.rs/humantime/latest/humantime/fn.parse_duration.html)). Its breadth (months and years are approximate) is a hazard for flags.
- systemd time spans: `us ms s min h d w M y`, spaces optional, "If no time unit is specified, generally seconds are assumed" with documented exceptions ([systemd.time](https://www.freedesktop.org/software/systemd/man/latest/systemd.time.html)).
- Azure CLI: "In general, DO NOT put units in argument names. ALWAYS put the expected units in the help text"; "Consider allowing a syntax that will let the user specify units" (`1h` or `60m`), "It is fine to assume a default (i.e. 60 = 60 minutes)"; exception when the unit is used like an enum ([Azure command_guidelines.md](https://raw.githubusercontent.com/Azure/azure-cli/dev/doc/command_guidelines.md)).
- Salesforce CLI's lint plugin has `sf-plugin/no-time-flags` ("Migrate time flags to Flags.duration", fixable, in the `migration` config) and `sf-plugin/flag-min-max-default` ("Enforce that flags with min/max values have a default value", warns in `migration` and `recommended`). The pages fetched carry only the titles, so the exact detection logic is not verified here ([no-time-flags](https://raw.githubusercontent.com/salesforcecli/eslint-plugin-sf-plugin/main/docs/rules/no-time-flags.md), [flag-min-max-default](https://raw.githubusercontent.com/salesforcecli/eslint-plugin-sf-plugin/main/docs/rules/flag-min-max-default.md)). The signal worth stealing: the time grammar is one shared typed flag, not per-command parsing, and a bounded numeric flag must have a default.

**Fleet inventory (measured).**

| Flag | Where | Grammar today | Unit in name | Verdict |
|---|---|---|---|---|
| `--pause <DURATION>` | `ocx config update` | `\d+[smhd]?`, max 7d, via `parse_pause_duration` over `parse_interval` (`config_update.rs:56`, `refresh.rs:94`); bare digits = seconds but help says only "e.g. `4h`, `3d`" | no | good shape; document bare digits or drop them |
| `OCX_UPDATE_CHECK_INTERVAL` | env | same `parse_interval`; invalid value ignored with a `log::debug!` (`update.rs:257-266`) | no | same grammar as `--pause` (good); silent failure (bad) |
| `--expires-in-days <DAYS>` | `ocx index sign` | integer 0-366, default 30, "`0` expires immediately" | yes (`-days`) | violates no-unit-in-name; would be `--expires-in <DURATION>` |
| `--jobs <N>` | ocx root; grim `search` | integer, `0` = all cores, env `OCX_JOBS` | n/a | count; ok |
| `--threads/-j <THREADS>` | `ocx package create` | integer, `0` = auto, default 0 | n/a | count; ok (`--jobs` vs `--threads` is a vocabulary issue, not grammar) |
| `--timeout` | 5 Python checks (`json_output_check`, `optout_matrix`, `canary_payload`, `carrier_continuity`, `header_sink`) | `type=float, default=30.0`, seconds, unit only in help | no | unitless float seconds; one parser, no `ms` |
| `--budget-ms`, `--margin-ms` | `exit_budget.py:227-228` | `type=int`, ms | yes | unit in name |
| `--kill-after-s` | `exit_budget.py:238` | `type=float`, seconds | yes | unit in name; a third spelling (`-s`) |
| `--threads-payload` | `mb_check` | str | n/a | count-like; unchecked |
| `--build-timestamp[=datetime\|date\|none]` | `ocx package push` | enum, optional value, `require_equals` | n/a | a format selector, not a duration; correct pattern |

Integer flags in the ocx golden: `depth`, `expires-in-days`, `jobs`, `keep-builds`, `shell-pid`, `strip-components`, `threads` (7; no `humantime` dependency, the duration parser is the hand-written `parse_interval`). No fleet flag takes a size. grim has no duration flag (0 `DURATION`/`humantime` hits in `src`).

**Decision (standalone row N-DUR).** Flag duration grammar: `^[0-9]+(ms|s|m|h|d)$`; unit REQUIRED for new flags (a bare integer is a usage error naming the accepted units); one unit only, no fraction, no sign, no spaces, no months/years/weeks; case-sensitive; no unit in the flag name; one shared parser per tool; value name `<DURATION>`; the same grammar for the env var equivalent and the JSON/TOML config field when the value is a string (JSON numeric durations are decided by JDOC-NAME). Bounds are stated in help (`max 7d`) and enforced at parse time. Why unit-required for new flags: ocx's bare-digits=seconds default is exactly the case Azure says is fine "assume a default", but it makes `--pause 30` ambiguous to an agent that thinks minutes, and `30` accepted in one flag and rejected in another is the inconsistency measured above. Why no fractions or compound spans: Go and humantime accept them, but one-unit integers are greppable and trivially validated by a regex; anything needing finer resolution uses a smaller unit (`1500ms`).
Size grammar: `^[0-9]+(B|KiB|MiB|GiB)?$`, bare integer = bytes, binary prefixes only, case-sensitive (this is a proposed grammar; no fleet flag takes a size yet, so there is nothing to migrate). Count: `^[0-9]+$` via `value_parser!(u32)`; `0` has one documented meaning (ocx: "all/auto"); negatives are rejected; a range goes in the parser (`value_parser!(u32).range(0..=366)`), and the default is printed in help (the lesson of `flag-min-max-default`).

### 9. Fleet measurements

| Measure | Result | Probe |
|---|---|---|
| ocx optional-value flags | 7, all `require_equals` (`env/package env --shell --ci`, `package push --build-timestamp --ci-annotations`, `self activate --shell`) | `jq` over golden `cli.json`: `num_args.min==0 and value.type!="switch"` then `.require_equals` |
| grim optional-value flags | 3, 0 with `require_equals`; swallow confirmed on 2 of 2 probed shapes | grep `num_args *= *\(?0\.\.` in `src/command`; section 2 |
| grim indexer optional-value flags | 1 (`--host [addr]`) | commander `[` in option string |
| Scripts optional-value flags | 0 | AST: `nargs="?"` on a `-`-prefixed `add_argument` |
| Repeated scalar rejected | ocx and grim yes (clap default); scripts no (argparse last-wins) | `--n 1 --n 2` probe |
| Enum wrong case rejected | ocx and grim yes | `--format JSON` |
| List grammar | ocx 14/27/1, grim 3-4 conventions, scripts 34/6-8/7 | section 4 |

## Normative guidance candidates

Numbering is stable; IDs `FV-n` are proposals for the catalog.

**FV-1. An optional-value flag is attached with `=` only; the space form is a parse error.**
- Rule: if a flag may be given without a value, the parser MUST require `--flag=VALUE` for the value. clap: `num_args(0..=1)` + `require_equals(true)` + `default_missing_value(..)`. argparse and commander cannot express it, so they MUST NOT declare optional-value flags (`nargs="?"`, `[value]`).
- Rationale: POSIX guideline 7 and the attached-value requirement; measured grim swallow of the next operand.
- Verify: reviewer runs the probe below; every hit is a finding.
- CHECK CLASS: deterministic. Probes: (a) static source parse, grep: `rg -n 'num_args *= *\(?0\.\.=?1' --glob '*.rs'` and for each match the enclosing `#[arg(...)]` attribute (balanced-paren scan from `#[arg(` to `)]`) must contain `require_equals = true`; also `rg -n 'Option<Option<' ` fields with `#[arg` must contain it. (b) python: `rg -n "add_argument\([\"']-[^)]*nargs=[\"']\?[\"']"` must be empty; (c) TypeScript: `rg -n "\.option\(\"-[^\"]*\[[a-z]+\]"` must be empty (or carry an inline `// optional-value: =-only` waiver and an `.argParser` that rejects space form is impossible, so no waiver). (d) Binary probe: from `--help`, every flag rendered `--x [<V>]` (clap form without `=`) is a violation; compliant clap renders `--x[=<V>]`. Algorithm: walk help via recursion on `Commands:`, regex `^\s+(-\w, )?--[a-z0-9-]+ \[<` -> fail. (e) Golden contract: `jq '[.. | objects | select(has("num_args") and .num_args.min==0 and .value.type!="switch" and (.require_equals|not))]|length'` must be 0 (ocx already has this JSON; C-rule candidate).

**FV-2. Prefer no optional value at all.**
- Rule: a new flag takes a value or is a switch. Where a bare form is wanted, give the value a word (`--compression=none|gzip`, default stated) or split into `--x` and `--x-mode <V>`. An optional-value flag needs a stated reason in its help ("bare = gzip").
- Rationale: clig.dev "allow a special word like 'none'. Don't just use a blank value"; removes the mis-parse class.
- Verify: count optional-value flags per tool; each beyond the existing set has a help sentence beginning "A bare `--x` means".
- CHECK CLASS: judgment. Heuristic: "bare form test". The reviewer answers: could a caller who types `--x` followed by any operand mean something other than "x with the default"? If the flag's bare form is not the overwhelmingly common case, reject.

**FV-3. One family list grammar: repeat AND comma for non-comma-bearing values; repeat-only otherwise.**
- Rule: every list flag accepts repeats; flags whose value domain cannot contain `,` also accept `a,b`. clap: `Vec<T>` + `value_delimiter(',')` (identifiers) or `Vec<T>` without delimiter (free-form). Never a scalar `String` the command splits itself (ocx `--keywords`). Help text states `repeatable` and, when split, `comma-separated`.
- Rationale: POSIX 8 and 11 allow both; superset serves humans and generators; fleet currently has 3 conventions.
- Verify: static parse for list flags without `value_delimiter` whose value name is in the identifier class; golden `cli.json` diff for `value_delimiter` presence once exported.
- CHECK CLASS: deterministic. Probe: static source parse of clap derive: every `Vec<T>` field with `#[arg(long...)]` has either `value_delimiter = ','` or a `// no-comma: <reason>` marker or value name in {GLOB, REGEX, PATH, TEXT, CMD, URL, KEY=VALUE}; every `Option<String>` whose help matches `comma[- ]separated` is a finding. Help walk: flag rows whose help contains `comma-separated` but not `repeat` (or vice versa) are findings. Python: `add_argument` with `action="append"` and `.split(",")` in the same file is a finding unless `action="extend"`.

**FV-4. Comma splitting is forbidden where the value domain contains commas.**
- Rule: globs, regexes, paths, free text, titles, descriptions, URLs, shell commands, and `KEY=VALUE` entries are repeat-only. No `value_delimiter` on them; the help says "repeatable; commas are literal".
- Rationale: a delimiter on a glob corrupts `{a,b}`; gcloud and Helm need escape syntaxes (`^DELIM^`, `\,`) as the price.
- Verify: for each `value_delimiter` use, ask whether any legal value contains a comma.
- CHECK CLASS: judgment (reading heuristic "comma-in-domain": the reviewer writes one realistic legal value containing a comma, e.g. `src/{a,b}/**`; if it exists, a delimiter is a defect). A deterministic backstop is a grep that flags `value_delimiter` on fields whose name or value name matches `glob|pattern|regex|path|url|text|title|description|message|cmd|command|annotation|label`.

**FV-5. No greedy multi-token flags.**
- Rule: a flag takes exactly one argv element per occurrence. No `num_args(1..)`/`num_args(2..)` (use `value_terminator` only on trailing positionals), no `nargs="+"|"*"|N>1` on a flag, no commander `<v...>`, no oclif `multiple` without `multipleNonGreedy`.
- Rationale: greedy flags swallow the next positional (commander `--letter -n 1 -n 2 3 -- operand`; clap "continue parsing values ... until another valid argument").
- Verify: grep.
- CHECK CLASS: deterministic. Probe: `rg -n 'num_args *= *\(?[1-9][0-9]*\.\.' --glob '*.rs'` (open-ended, minimum >= 1, on a `long` arg); python AST: `Call` to `add_argument` whose first arg starts with `-` and keyword `nargs` is `"+"`, `"*"`, or an int > 1 (the audit counts 7 such declarations; the 2 with `nargs=2` are the pairs case, accept only with a `metavar` tuple); TS: `rg '"--[a-z-]+ <[a-z-]+\.\.\.>"'`; oclif: `multiple: true` without `multipleNonGreedy: true`.

**FV-6. Map flags: `KEY=VALUE`, repeated, split on the first `=`.**
- Rule: one entry per occurrence, `--label KEY=VALUE`; split with `split_once('=')` / `partition('=')`; missing `=` is exit 64 naming the flag; the value is a raw string; duplicate keys either error or last-wins, stated in help. Value name `KEY=VALUE`.
- Rationale: gcloud "the first [=] is used"; values often contain `=` and `,`.
- Verify: unit test passes `a=b=c` and expects `("a","b=c")`; `a` fails with usage error.
- CHECK CLASS: deterministic. Probe: black-box: for each flag whose help value name matches `KEY=VALUE` or `K=V`, run `tool <cmd> --flag a=b=c --dry-run`-style probe if available, else static: grep the parser fn for `split_once('=')` or `partition("=")` and absence of `split('=')`/`.split("=")` with unbounded index. A script author implements: collect parser fns referenced by `value_parser =` on `KEY=VALUE` args; fail if the body lacks `split_once`.

**FV-7. A repeated scalar is a usage error.**
- Rule: a non-list flag given twice exits 64 with `cannot be used multiple times`. clap: leave the default (`ArgAction::Set`); never `args_override_self(true)` without a documented reason. argparse: wrap with a custom `Action` that errors if `dest` already set, or `parse_args` check on `argv` counts. commander: custom parse that throws `InvalidArgumentError` when `previous !== default`.
- Rationale: last-wins hides wrapper bugs; clap 4 default; ocx and grim already comply (measured).
- Verify: the black-box probe below.
- CHECK CLASS: deterministic. Probe: help walk; for each flag with a value, not rendered `...` and not described `repeatable`, run `tool <cmd path> --flag X --flag X --help`-free argv with a dummy valid value and require exit 64 and stderr matching `multiple times|more than once`. For static: `rg 'args_override_self *\( *true'` should be empty or waived.

**FV-8. Enums are exact, lowercase, kebab, and listed.**
- Rule: enum flags use `value_enum` (clap) / `choices` + `metavar` (argparse) / `.choices` (commander); no `ignore_case`; values match `^[a-z0-9]+(-[a-z0-9]+)*$` (snake legacy accepted: ocx `[a-z0-9_]+`, record as exemption); `--help` lists the values (`[possible values: ...]` or a list), and the parse error lists them.
- Rationale: accepted set equals documented set; agents copy the exact word.
- Verify: probe both properties.
- CHECK CLASS: deterministic. Probe: (a) golden or `--help` walk: for each choice flag every value matches the regex (ocx M4 does this with jq: 0 violations of 39). (b) `rg 'ignore_case *\( *true|ignore_case *= *true' --glob '*.rs'` empty. (c) black-box: pass the uppercased first possible value; expect exit 64 with `possible values`. (d) python AST: `choices=` present with `metavar=` when len(choices) > 5.

**FV-9 (row N-DUR, standalone, for JDOC-NAME reuse). Flag duration grammar.**
- Rule: a duration flag takes `<DURATION>` = `^[0-9]+(ms|s|m|h|d)$`: one integer, one unit, unit mandatory, lowercase, no fraction, no sign, no whitespace, no `w/M/y`. The flag name carries no unit (`--timeout`, `--pause`, `--expires-in`, `--budget`; never `--timeout-ms`, `--expires-in-days`, `--kill-after-s`). The accepted units, the bounds and one example are in help. The env var and config-file string forms use the same grammar; an invalid env var value is an error with exit 64 (or a stderr warning naming the variable at default verbosity), never a debug-log skip. One shared parser per tool (clap `value_parser = parse_duration`; argparse `type=duration`; commander `.argParser(parseDuration)`).
- Rationale: Azure: no units in names, accept `1h`/`60m`; a single grammar removes the three measured (`--pause` 4h, `--expires-in-days` integer, env bare seconds) and the unitless `--timeout`.
- Verify: static and help.
- CHECK CLASS: deterministic. Probe: (a) help walk: flag rows whose value name is `DURATION|SECONDS|SECS|MS|MILLIS|DAYS|HOURS|MINUTES` or whose flag name matches `-(ms|s|sec|secs|seconds|min|minutes|h|hours|d|days)$` are findings, unless on an exemption ledger. (b) python AST: `add_argument` for a flag whose name matches `timeout|interval|delay|ttl|expiry|expires|pause|wait|budget|margin|age` with `type=int|float` is a finding; require `type=` to be a function named `*duration*`. (c) clap golden: flag name matches the same words with `value.type` in `integer|number` is a finding. (d) Parser unit test: `"30"` rejected, `"30s"`, `"1500ms"`, `"7d"` accepted, `"1.5h"`, `"1h30m"`, `"-1s"`, `" 1s"`, `"1S"` rejected.
- Size and count companions: size `^[0-9]+(B|KiB|MiB|GiB)$` (unit mandatory for new flags, binary prefixes only), flag name carries no unit (`--max-size`, not `--max-size-mb`); count `^[0-9]+$` with `0` documented, range in the parser, default printed in help.

**FV-10. Every non-switch value flag has a typed parser and a default stated in help.**
- Rule: integers use a bounded numeric parser (`value_parser!(u32).range(a..=b)`, argparse `type=int` plus range check, commander `.argParser(parseIntStrict)`); never `type=bool`; a flag with min or max has a default shown (`[default: 30]`).
- Rationale: argparse docs warn `type=bool`; `flag-min-max-default` encodes the same lesson.
- Verify: grep and help.
- CHECK CLASS: deterministic. Probe: python AST: `type=bool` is a finding; `type=int|float` flags need `default=` or `required=True`; help walk: bounded numeric flags (help matches `0 to 366|between|at most|max`) must have `[default:`; golden: integer args with empty `default` and `required:false` are listed for review.

**FV-11. Value names are singular, uppercase in angle brackets, and say the grammar.**
- Rule: list flags use the singular element name (`<KIND>` not `<KINDS>`), maps `<KEY=VALUE>`, durations `<DURATION>`, sizes `<SIZE>`, counts `<N>`, enums `<KIND>` or `<WHEN>` with listed values. Same flag name = same value name across commands.
- Rationale: the value name is the only grammar hint a clap/argparse help line gives; grim `--plugin <PLUGINS>`, `--color <COLOR>` vs ocx `<WHEN>` drift.
- Verify: golden or help walk group by flag name; one value name per flag name.
- CHECK CLASS: deterministic. Probe: help walk -> `(flag, value name)` table; fail if any flag name has >1 value name within a tool, or a repeatable flag's value name ends in `S` (except allow-list). Cross-tool: join ocx and grim tables on flag name.

## AI-agent angle

**When DESIGNING (LLM writes the CLI):**
- Writes `Option<Option<T>>` or `nargs="?"` and calls it "optional value", never adds `require_equals`; derive docs do not mention it. Catch: FV-1 grep for `num_args = 0..=1` without `require_equals`.
- Writes `num_args = 1..` or `nargs="+"` for lists because the help renders as `<FILES>...`. Catch: FV-5 grep.
- Writes a comma list by `s.split(',')` in the command body and documents "comma-separated" in help only, as `--keywords` does. Catch: FV-3 `Option<String>` + `comma-separated` help.
- Puts units in names (`--timeout-ms`, `--delay-seconds`) because it is unambiguous to the writer. Catch: FV-9 name-regex over help walk.
- Uses `ignore_case` "to be friendly", widening the accepted set. Catch: `rg ignore_case`.
- Uses `type=bool` or `type=float` for a timeout. Catch: python AST.
- Reaches for `^DELIM^` or backslash escaping inside the tool when a comma conflicts, instead of making the flag repeat-only. Catch: FV-4 name-based grep.

**When CALLING (LLM runs the CLI):**
- Writes `--compression gzip` when help says `[<COMPRESSION>]`; on a require_equals tool it fails; on a non-require_equals tool the bare form silently eats the next operand. Smallest check: use the `--flag=value` form always for any flag with a value (always safe in clap, argparse, commander; POSIX-attached); never rely on space form for optional-value flags.
- Passes a space-separated list (`--client claude codex`), which parses `codex` as a positional or errors. Check: use repeated flags (`--client claude --client codex`), which every tool in the family accepts even where commas are not.
- Passes a bare number for a duration (`--pause 30`) assuming minutes. Check: always give the unit; run `--help` and read the value name.
- Passes uppercase enum values (`--format JSON`) copied from another tool's docs. Check: lowercase everything; both CLIs print the possible values on failure, so read stderr and retry once.
- Repeats a flag to "override" a default (`--limit 10 --limit 20`), which is an error here but a silent last-wins in the Python checks. Check: after parse, require one occurrence; if building commands programmatically, de-duplicate flags first.
- Assumes `a=b=c` is split at the last `=`. Check: unit test with two `=` in the value.

## Contested / evolving

- **Optional values: ban versus attach-only.** POSIX guideline 7 says avoid; clig.dev recommends a word instead of a blank; clap, commander, argparse, getopt all still ship the feature, and ocx uses it 7 times (shell, ci, build-timestamp). Trend as of 2026-12: attach-only for existing flags, ban for new ones (this document). Only clap can enforce attach-only; for argparse and commander the ban is the only mechanical option.
- **Comma versus repeat.** gcloud and Azure CLI lean comma (and an escape mechanism); Docker/kubectl-style tools lean repeat; oclif exposes both (`delimiter`, `multipleNonGreedy`). POSIX allows both. Trend: repeat is the agent-safe form (no escaping, no splitting ambiguity), comma is the human shortcut; the superset rule here holds for identifiers only. Unresolved: whether `value_delimiter` should be forbidden fleet-wide for simplicity (one grammar, always repeat); the measured 14 comma+repeat flags make migration costly, so the superset is kept.
- **Duration unit-required versus default unit.** Azure accepts a default unit ("It is fine to assume a default"); systemd defaults to seconds; Go requires units except `0`; ocx's env var accepts bare seconds. Here: unit mandatory for new flags, bare-digit acceptance in existing ones kept but documented. The fleet's `--pause` and `OCX_UPDATE_CHECK_INTERVAL` share one parser, so changing it changes both.
- **Case-insensitive enums.** clap supports `ignore_case`; Azure-style CLIs often accept any case. Trend among agent-facing tools: exact lowercase with a "similar value exists" suggestion (grim prints `tip: a similar value exists: 'skill'`), because it keeps the documented set closed.
- **clap 5.** The clap CHANGELOG lists 5.0.0 as "TBD" and behind `unstable-v5` (latest released 4.6.10, 2026-11-24); `Vec<Vec<T>>` grouping per occurrence is unstable. Re-check these settings when 5.0 ships.
- **Python 3.15 argparse.** The docs fetched are for 3.15; `BooleanOptionalAction` single-dash support is new there. `action="extend"` (3.8) and `exit_on_error` (3.9) are the relevant older anchors; the fleet's checks claim a 3.9+ floor only if declared in the repo (not verified here).
- **Historical-only.** clap 2/3 `takes_value`, `multiple`, `use_delimiter`, `require_delimiter`, `possible_values` on `Arg` (before `value_parser`); getopt-era `getopts` shell idioms; Go's lack of a day unit is a stable limit, not history.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html | POSIX Utility Conventions (guidelines 6-11, optional option-arguments) | POSIX.1-2024 (Issue 8) | Primary: guideline 7 (no optional option-arguments), 8 (comma lists), 11 (repeat order), attached-value rule |
| https://man7.org/linux/man-pages/man3/getopt.3.html | getopt(3), `::` optional argument | man-pages 6.19, 2026-02 | Primary: GNU `::` extension, optarg only from same argv element |
| https://docs.rs/clap/latest/clap/struct.Arg.html | clap `Arg` reference | clap 4.6.10 | Primary: `num_args`, `require_equals`, `default_missing_value`, `value_delimiter`, `value_terminator`, `ignore_case` |
| https://docs.rs/clap/latest/clap/_derive/index.html | clap derive reference | clap 4.6.x | Primary: `Option<Option<T>>` = `num_args(0..=1)`, `Vec<T>` = Append, `ValueEnum` |
| https://raw.githubusercontent.com/clap-rs/clap/master/CHANGELOG.md | clap changelog | through 4.6.10 (2026-11-24), 5.0 TBD | Primary: 4.0 changes to `default_missing_value`, delimiter methods, self-conflict default |
| https://docs.rs/clap/latest/clap/builder/struct.PossibleValue.html | clap `PossibleValue` | 4.6.x | Primary: hidden aliases, `ignore_case` matching |
| https://docs.python.org/3/library/argparse.html | Python argparse reference | Python 3.15 docs | Primary: `nargs`, `choices`, `type=bool` pitfall, `extend`, `allow_abbrev` |
| https://github.com/tj/commander.js/blob/master/Readme.md | commander README | current (Node >= 22.12) | Primary: optional `[value]` not greedy for dashes, variadic reads to next dash, `.choices`, `.preset`, `.argParser` |
| https://oclif.io/docs/flags/ | oclif flags | current | Primary: `multiple`, `multipleNonGreedy`, `delimiter`, `options` |
| https://docs.cloud.google.com/sdk/gcloud/reference/topic/escaping | gcloud list and dict flag escaping | current | Primary: first `=` splits dict items, `^DELIM^` alternate delimiter, Windows `^^^^` caveat |
| https://raw.githubusercontent.com/Azure/azure-cli/dev/doc/command_guidelines.md | Azure CLI command guidelines | dev branch, 2026 | Primary: "DO NOT put units in argument names", accept `1h`/`60m` |
| https://docs.rs/humantime/latest/humantime/fn.parse_duration.html | Rust humantime `parse_duration` | humantime 2.4.0 | Primary: unit table, `M`/`y` approximations, why not to copy its breadth |
| https://pkg.go.dev/time#ParseDuration | Go `time.ParseDuration` | current Go | Primary: signed, fractional, `ns..h`, no days |
| https://www.freedesktop.org/software/systemd/man/latest/systemd.time.html | systemd time spans | current | Peer grammar: units, optional spaces, bare = seconds |
| https://helm.sh/docs/intro/using_helm/ | Helm `--set` | Helm 3/4 docs | Peer: comma pairs, backslash escape, nested keys; cost of in-band escapes |
| https://clig.dev/ | Command Line Interface Guidelines | 2020-, living | Peer: optional value -> word like "none"; flags over args; secrets not in flags |
| https://raw.githubusercontent.com/salesforcecli/eslint-plugin-sf-plugin/main/docs/rules/no-time-flags.md and .../flag-min-max-default.md | Salesforce CLI lint rule pages | current | Rule names only (page bodies are stubs); existence proof of a lint for time and bounded flags |
| local: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/{ocx-argument-surface,grim-argument-surface,scripts-and-secondary-clis}.md` and the probes in section 2 | Fleet audits plus measured probes (grim 0.17.1, ocx 0.7.0) | 2026-12-09..11 | Fleet counts and swallow reproduction |
