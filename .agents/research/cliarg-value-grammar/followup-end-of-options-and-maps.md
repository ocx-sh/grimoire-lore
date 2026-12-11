---
title: "Follow-up: end-of-options and passthrough in non-clap parsers; KEY=VALUE and map-valued flags"
topic: "ARGS-VAL follow-up - how argparse, click, commander, Node parseArgs, cobra/pflag, swift-argument-parser and clap treat hyphen values, negative numbers and repeated `--`; git --end-of-options; the KEY=VALUE map-flag grammar across docker, kubectl, helm, terraform, gh, curl, cargo, aws, pflag and ocx"
agent: research follow-up worker (wave 2, clijson)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 33
scope: "Open questions 'end-of-options, non-clap parsers' and 'typed-values-and-lists, map grammar' in cliarg-value-grammar.md, plus Open question 5 (map duplicate keys). Measured on this machine (Linux, WSL2). Not measured: kubectl, terraform, aws (not installed; docs only, marked)."
---

# Follow-up: end-of-options and maps

Attaches to [cliarg-value-grammar.md](../cliarg-value-grammar.md) (ARGS-VAL-01..27). Scratch programs and raw output: `/tmp/claude-1000/s/645331188365/scratchpad/end-of-options/` (not part of the repo).

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   - A. End-of-options and passthrough (F1-F10)
   - B. KEY=VALUE and map flags (F11-F22)
3. [Effect on the existing ruleset](#effect-on-the-existing-ruleset)
4. [Normative guidance candidates](#normative-guidance-candidates)
5. [AI-agent angle](#ai-agent-angle)
6. [Contested / evolving](#contested--evolving)
7. [Sources](#sources)

## Summary

1. **Contradiction: positional `nargs=REMAINDER` does not change across Python 3.12-3.15.** ARGS-VAL-27 says the same argv "parses differently on 3.13, 3.14 and 3.15" and its P4 probe flags any `REMAINDER` under a 3.15 bound. Measured: positional REMAINDER output is identical on 3.12.3, 3.13.18, 3.14.7 and 3.15.2. Only an **optional (flag) REMAINDER** changed, in 3.15.
2. **The real argparse version breaks are different from the ruleset's:** 3.12 to 3.13 (a second `--` is swallowed when positionals are split across `--`, and options interleaved between positional groups fail); 3.14 (`-1e3` accepted as a negative-number lookalike); 3.15 (flag REMAINDER keeps `--`). 3.13 and 3.14 are identical on every case measured except `-1e3`.
3. **Only the attached form `--flag=-value` is portable.** It is accepted by all 8 parsers measured. The spaced form `--flag -value` splits 4 to 4: click, commander, cobra/pflag and parseArgs (non-strict) consume it; argparse, clap, swift-argument-parser and parseArgs strict reject it.
4. **Three parsers swallow the terminator as an option value.** `--opt --` yields `opt="--"` in click, commander, cobra/pflag and parseArgs (non-strict). argparse, clap, swift and parseArgs strict raise an error. A wrapper that builds `--opt "$EMPTY" -- cmd` therefore silently loses its `--` on the first group.
5. **A negative-number operand needs `--` almost everywhere.** `-5` alone is an operand only in argparse and commander. It is an error in click, cobra, parseArgs and swift. A negative number as an option value (`--n -5`) is accepted by argparse, click, commander and cobra, and rejected by clap, swift and parseArgs strict.
6. **Passthrough strategies disagree about whether `--` survives.** Default modes drop the first `--` and keep a second. Passthrough modes (argparse REMAINDER, commander `passThroughOptions` after the first operand, click `allow_interspersed_args=False` after the first operand, cobra `SetInterspersed(false)`, swift `captureForPassthrough`/`allUnrecognized`) **keep it**. A command that forwards argv must remove exactly one leading `--` itself.
7. **cobra's `ArgsLenAtDash()` returns -1 after `SetInterspersed(false)` when `--` follows the first operand** (`a -- b`), so "was `--` given" cannot be read from it in that mode.
8. **commander `passThroughOptions` is asymmetric.** `-x` as the first token is `commander.unknownOption`; `a -x` passes through. `allowUnknownOption` alone turns `-x` into an operand command-wide (ARGS-VAL-23 confirmed).
9. **git `--end-of-options` arrived in 2.24.0** (release notes: "The command line parser learned "--end-of-options" notation"). Git 2.43.0 measured: after it `-1` is "must come before non-option arguments". The exact release date and the list of supporting commands are UNVERIFIED.
10. **ocx `--env` already satisfies the map grammar of ARGS-VAL-15.** Measured on `ocx 0.7.0`: `FOO=a=b` gives `a=b`; `,` and `:` in values are literal; `FOO=` is set-and-empty; a bare `FOO` copies the caller's value or adds nothing; a duplicate key is **last-wins**, which answers Open question 5 for the fleet's only shipped map flag.
11. **Split on the first `=`: 9 of 9 map surfaces measured or read agree** (docker, helm, gh, curl `--data-urlencode`, cargo TOML, pflag, ocx, kubectl `--from-literal` by example, aws shorthand). No surveyed tool splits on the last `=`.
12. **Empty versus unset has three conventions.** `KEY=` always means empty string. `KEY` alone means "copy from the caller's environment, skip when unset" (docker `-e`, `--build-arg`, ocx `--env`), "empty" (docker `--label a`, measured `{'a': ''}`), or an error (helm `--set a`, gh `-F novalue`, pflag). Only the error and the documented pass-through are safe for a caller.
13. **Duplicate-key behaviour is last-wins in 7 of 9 tools** (docker env and label, helm scalars, cargo scalars, pflag, ocx, curl `-d` keeps both). **gh errors** (`unexpected override existing field under "a"`). Terraform errors inside one file and orders across sources. cargo **merges arrays** across repeats (`["-Cx","-Cy"]`).
14. **Typed inference is where map flags hurt.** gh `-F n=007` sends the number `7`. helm `--set a=null` sends null, `a=1e3` and `a=0123` stay strings, `a=1` is a number. Every tool that infers also ships a raw twin (`-f`, `--set-string`, `--form-string`, `--set-literal`).
15. **Comma handling is the sharpest hazard.** helm `--set a=x,y` is a loud error (`key "y" has no value`). pflag `StringToString` is silent and depends on the count of `=`: `a=x,y` keeps `x,y`, but `a=1,b=2` becomes two keys, and `a=u=v,w` errors. This confirms ARGS-VAL-14 and forbids any "split on `,` unless" rule for maps.
16. **`@` file magic in the value is a trap.** curl `-F k=@f` uploads a file, gh `-F c=@f` reads one. Both needed an escape hatch (`--form-string`, `-f`). Keep maps free of `@` magic and give a separate file flag.
17. **A map flag gives way to a file when** the value is multi-line, a secret, nested or typed, or the count of pairs grows. Every surveyed tool ships the file twin (`--env-file`, `--from-env-file`, `-var-file`, `--set-file`, `@=`, `--config path`).
18. **Validate the key at parse time.** docker accepts `-e 'A B=1'` (measured: the variable `A B` appears) and rejects only an empty key. ocx validates the grammar and reserves `OCX_*`.
19. **The ruleset's dated claim "git `--end-of-options` arrived in 2.24 (UNVERIFIED)" is now sourced** (RelNotes 2.24.0), with the release date still UNVERIFIED.
20. **The ARGS-VAL-01 probe's known false positive is confirmed:** cobra/pflag treats `--flag=false` as false and `--flag false` as flag-on plus operand `false` (measured), so the P1 `--sw=false` probe correctly exempts only tools that declare it.

## Findings

### A. End-of-options and passthrough

**F1. Measurement setup.** Same 15 to 16 argv lists run through minimal programs with a switch `--flag`, a valued `--opt`, and a variadic operand. Versions: Python 3.12.3 (`/usr/bin/python3.12`), 3.13.18, 3.14.7, 3.15.2 (uv-installed into the scratch dir); click 8.5.1; commander 15.1.0 on Node v26.13.1 (also `node:util.parseArgs`); cobra v1.10.2 / pflag v1.0.9 on Go 1.25 (docker `golang:1.25-alpine`); swift-argument-parser 1.8.2 on Swift 6.1 (docker `swift:6.1`); clap via the real `ocx 0.7.0` and `grim 0.16.0` binaries. Programs are `ap.py`, `ap2.py`, `ap3.py`, `ck.py`, `node/cm.mjs`, `node/pa.mjs`, `go/main.go`, `go2/main.go`, `sw/Sources/t/main.swift` in the scratch directory.

**F2. Summary matrix (default, non-passthrough mode).** `E` = parse error. `v` = consumed as the option value or operand as written.

| Argv | argparse 3.14 | click 8.5.1 | commander 15.1 | parseArgs (strict) | cobra/pflag | swift 1.8.2 | clap (ocx, grim) |
|---|---|---|---|---|---|---|---|
| `--opt -val` | E (expected one argument) | v `-val` | v `-val` | E | v `-val` | E (Missing value) | E (`unexpected argument '-x'`) |
| `--opt=-val` | v | v | v | v | v | v | v (`--env=-x` reaches the value check) |
| `--opt -5` | v (no numeric options in parser) | v | v | E | v | E | E (`grim search --limit -5 x`: `unexpected argument '-5'`) |
| `-5` alone | operand | E `No such option '-5'` | operand | E | E `unknown shorthand flag: '5'` | E | not measured |
| `--opt --` | E | **v `--`** | **v `--`** | E | **v `--`** | E | E (`a value is required`) |
| `-- -5` | operand | operand | operand | operand | operand | operand | (documented, ARGS-VAL-21) |
| `-- a -- b` | `a`,`--`,`b` | `a`,`--`,`b` | `a`,`--`,`b` | `a`,`--`,`b` | `a`,`--`,`b` | `a`,`--`,`b` | not measured |
| `a -- -- b` | `a`,`--`,`b` | `a`,`--`,`b` | `a`,`--`,`b` | `a`,`--`,`b` | `a`,`--`,`b` | `a`,`--`,`b` | not measured |
| `a --flag` | flag on | flag on | flag on | flag on | flag on | flag on | flag on |
| `--flag -- --flag` | flag on, operand `--flag` | same | same | same | same | same | same |

Raw outputs: `ap_14.txt`, `ck.py` run, `cm.mjs`, `pa.mjs`, `go/main.go`, `sw` in the scratch dir. Sources for the claim that `--opt=-val` is the portable form are these measurements; no vendor document states it, and gitcli recommends the stuck form for script input ([gitcli](https://git-scm.com/docs/gitcli): "use the _stuck_ form ... `git foo --long-opt=Arg`").

**F3. argparse across 3.12 to 3.15 (measured).**
- Positional `nargs=REMAINDER` (`cmd` + `rest`): output identical on 3.12.3, 3.13.18, 3.14.7 and 3.15.2 for 7 argv lists, including `-- a -- b` (`rest=['--','b']`) and `a --flag b` (`rest=['--flag','b']`, `flag=False`). With REMAINDER as the only positional, `-- -5` gives `['--','-5']` on every version (the `--` is kept), matching the [3.14 docs](https://docs.python.org/3.14/library/argparse.html): "Any `--` consumed by the remainder is retained".
- **Optional REMAINDER changed in 3.15.** `--forward a -- b` gives `forward=['a'], pos=['b']` on 3.12.3 and 3.14.7, and `forward=['a','--','b'], pos=[]` on 3.15.2. This matches the docs note: "Changed in version 3.15: Optional arguments with `nargs=argparse.REMAINDER` consume `--` and subsequent arguments instead of stopping at `--`." The ruleset's "3.15: optional REMAINDER consumes `--`" is therefore **CONFIRMED**, but only for a flag, not for a positional.
- **3.12 vs 3.13 differences (new).** With `cmd` + `rest nargs='*'`: `['--','a','--','b']` gives `rest=['b']` on 3.12.3 and `rest=['--','b']` on 3.13+; `['a','--flag','b']` is a hard error (`unrecognized arguments: b`) on 3.12.3 and parses (`flag=True, rest=['b']`) on 3.13+. With `cmd` + `rest nargs='?'`, `a b -- c` errors on both, but `a --flag b` errors only on 3.12.
- 3.12.3 ignores `exit_on_error=False` for `unrecognized arguments` (raises `SystemExit`); 3.13+ raises `ArgumentError`. This breaks probes that catch `ArgumentError`.
- Negative numbers: [docs](https://docs.python.org/3.14/library/argparse.html) say positionals and option values may start with `-` only if they look like a negative number and the parser has no numeric-looking options. 3.14 widened the match ("scientific notation (`-2.5e-6`), numbers containing underscores, complex numbers"). Measured: `--opt -1e3` is an error on 3.12.3/3.13.18 and a value on 3.14.7/3.15.2.
- `parse_known_args` follows the same `--` rules as `parse_args`: `['a','--','b']` gives `pos=['a','b']`; unknown `-x` goes to the leftover list. Prefix matching still applies (see the docs warning; ARGS-VAL-24).

**F4. click 8.5.1 (measured, `ck.py`).**
- Default: `--opt -val`, `--opt -5`, `--opt -1e3` are values; operand `-5` is `No such option '-5'` (exit 2); first `--` stripped, second kept (`['a','--','b']`).
- `ignore_unknown_options=True` turns any unknown `-x` and `-5` into an operand, command-wide (matches [click advanced](https://click.palletsprojects.com/en/stable/advanced/): "collect all unknown options and ... put them to the leftover argument"). `type=UNPROCESSED` made no difference to these argv lists.
- `allow_interspersed_args=False`: after the first operand everything is an operand, and **a following `--` is kept** (`a -- b` gives `['a','--','b']`). A first-token `-5` still errors; the docs call this "not allow arguments and options to be mixed".
- `--opt --` sets `opt='--'` in every mode. The docs do not mention `--` at all: UNVERIFIED as documented behaviour, measured only.

**F5. commander 15.1.0 (measured, `node/cm.mjs`).**
- Default: `--opt -val` and `--opt -5` values; operand `-5` accepted (README: "Negative numbers are special and are accepted as an option-argument"); `-x` is `commander.unknownOption`; `--opt --` gives `opt='--'`.
- `.passThroughOptions()`: `a --flag` gives `args=['a','--flag']` (flag off); `a -- b` gives `['a','--','b']` (kept); `-- a -- b` strips the first. **First-token `-x` still errors** while `a -x` passes. README: "To only process options that come before the command-arguments, use `.passThroughOptions()`."
- `.allowUnknownOption()` alone: `-x` becomes an operand (command-wide). Combined with `passThroughOptions` the behaviour equals passThroughOptions plus unknown-first tolerance.
- `.enablePositionalOptions()`: program options are parsed only before the subcommand (`sub --flag` is `unknownOption`); `--flag sub -- --flag` forwards `--flag` to `sub` unparsed. With `passThroughOptions` on the subcommand, `sub x -- --sflag` keeps the `--` in `args`.

**F6. Node 26 `util.parseArgs` (measured, `node/pa.mjs`).** Strict mode (default): `--opt -val` and `--opt -5` are `ERR_PARSE_ARGS_INVALID_OPTION_VALUE`; `-5` is `ERR_PARSE_ARGS_UNKNOWN_OPTION`; `--opt=-val` works; first `--` is dropped, later `--` kept as a positional. `strict:false` turns `-5` into a boolean option named `5` (`values: {"5": true}`), takes `--opt -val` as a value and `--opt --` as `opt='--'`. `tokens:true` reports an `option-terminator` token, so a wrapper can detect `--` reliably. With `allowPositionals:false`, any operand, including everything after `--`, is `ERR_PARSE_ARGS_UNEXPECTED_POSITIONAL`.

**F7. cobra v1.10.2 / pflag v1.0.9 (measured, `go/main.go`).**
- Default: `--opt -val`, `--opt -5` values; `-5` alone is `unknown shorthand flag: '5' in -5`; `a -- b` gives `args=[a b]`, `ArgsLenAtDash()=1`; `-- a -- b` gives `[a -- b]`, dash 0. pflag source: "`--` terminates the flags"; `ArgsLenAtDash` "will return the length of f.Args at the moment when a -- was found" ([flag.go](https://raw.githubusercontent.com/spf13/pflag/master/flag.go)).
- **`SetInterspersed(false)`:** `a -- b` gives `args=[a -- b]` and **`ArgsLenAtDash()=-1`** (the `--` is an ordinary token after the first operand); `a --flag` gives `[a --flag]`. First-token `-x` still errors.
- `TraverseChildren=true`: `--flag sub x` parses `--flag` on the root and runs `sub`; `sub --flag x` is `unknown flag: --flag`. Without it a root-local flag before the subcommand is `unknown flag`.
- Booleans: `--flag=false` is false, `--flag false` is true plus operand `false` (ARGS-VAL-01 false positive confirmed).

**F8. swift-argument-parser 1.8.2 (measured, `sw/`; semantics from the checked-out `Argument.swift` doc comments).**
- Default `[String]`: first `--` stripped; `--opt -val`, `--opt -5`, `--n -5` (Int) are `Missing value`; `--opt=-val` works; `-5` is `Unknown option`.
- `.captureForPassthrough`: "the parser stops parsing flags and options as soon as it encounters a positional argument or an unrecognized flag, and captures all remaining inputs"; **`--` is kept** (`-- a -- b` gives `['--','a','--','b']`); `-x` first is captured, not an error; `--flag -- --flag` still sets the flag.
- `.allUnrecognized`: captures unrecognized inputs including `--`; `a --flag` still sets the flag (unlike capture).
- `.postTerminator`: "capture all inputs that follow the `--` terminator" before options are parsed; `a -- -- b` gives `post=['--','b']`. The doc comment warns it "changes the behavior of the `--` terminator. Prefer `remaining` whenever possible."
- `.remaining` (in the test `first` + `rest`): first `--` consumed; `-- a -- b` gives `first='a', rest=['--','b']`; unknown `-x` still errors.
- Declaring two array arguments (`@Argument var pre: [String]` + `postTerminator`) compiled but crashed the harness silently with no output (exit 0 from `sh`). UNVERIFIED cause; use one array argument per command.

**F9. clap (measured on ocx 0.7.0 and grim 0.16.0).** `ocx exec --env -- /usr/bin/env` gives `a value is required for '--env ...' but none was supplied` (terminator not swallowed). `ocx exec --env -x=1` gives `unexpected argument '-x' found` while `--env=-x` reaches the key validator. `grim search --limit -- x` gives `a value is required`; `--limit=-5` reaches the typed parser (`invalid digit`); `--limit -5 x` gives `unexpected argument '-5'`. clap therefore sits with argparse, swift and parseArgs-strict.

**F10. git `--end-of-options`.** Introduced in **git 2.24.0**: [RelNotes 2.24.0](https://raw.githubusercontent.com/git/git/master/Documentation/RelNotes/2.24.0.adoc) lists "The command line parser learned "--end-of-options" notation" (the page says no more; the commit, the author and the 2019 release date are UNVERIFIED). [gitcli](https://git-scm.com/docs/gitcli): "Because `--` disambiguates revisions and paths in some commands, it cannot be used for those commands to separate options and revisions. You can use `--end-of-options` for this (it also works for commands that do not distinguish between revisions in paths, in which case it is simply an alias for `--`)", and "When writing a script that is expected to handle random user-input, it is a good practice to make it explicit which arguments are which by placing disambiguating `--` at appropriate places." gitcli also says "You SHOULD give dashed options first and then arguments"; commands "may accept dashed options after you have already given non-option arguments". Measured on git 2.43.0 in a scratch repo: `git rev-parse --verify --end-of-options HEAD` prints the hash; `git log --oneline --end-of-options -1` gives `fatal: option '-1' must come before non-option arguments`; `git rev-parse --end-of-options --foo` echoes `--end-of-options` and `--foo` verbatim (not an error). The ruleset's ARGS-VAL-26 text already prescribes `--end-of-options` ahead of a revision; this follow-up only supplies the minimum version (2.24.0).

### B. KEY=VALUE and map flags

**F11. ocx `--env` (read + measured).** Source: [env_override.rs](file:///home/mherwig/dev/ocx-sh/ocx/crates/ocx_cli/src/options/env_override.rs) at ocx HEAD fae8ca750; binary `ocx 0.7.0` debug build, run as `ocx --offline exec --clean --env ... -- /usr/bin/env` in a scratch project (empty `ocx.toml` and `ocx.lock`).

| Input | Result (measured) |
|---|---|
| `FOO=a=b` | `FOO=a=b` (first `=` splits) |
| `FOO=a,b;c` | `FOO=a,b;c` (no delimiter) |
| `FOO2=x:y=z` | `FOO2=x:y=z` (key split on first `=` BEFORE the first `:` qualifier, so `:` in a value is literal) |
| `FOO=` | `FOO=` set and empty |
| `FOO` (host `FOO=hostval`) | `FOO=hostval` (pass-through by name; unset adds nothing, no warning) |
| `FOO:path` (no `=`) | exit 64, `is not KEY[:TYPE[:SEP]]=VALUE; only a bare NAME passes the invoking process's value through` |
| `--env FOO=1 --env FOO=2` | `FOO=2` (**last-wins**; help says "a later `--env` for the same key wins") |
| `--env FOO= --env FOO:default=z` | `FOO=` (an empty value counts as set for `:default`) |
| `--env L:list:,=a --env L:list:,=b` | `L=a,b` |
| `OCX_X=1` | exit 64, `reserved; OCX_* and __OCX_* keys cannot be set` |
| `1BAD=x`, `=x`, `FOO =x` | exit 64, `not a valid environment variable name` |

Unit tests in the same file pin the first-`=` split (`env_override_splits_on_first_equals_only`). The `--env` grammar thus implements ARGS-VAL-15 and ARGS-VAL-14; its one divergence from the ruleset text is the duplicate-key policy (last-wins) and the allowed bare `NAME`.

**F12. docker (measured on 29.10.0, `docker run --entrypoint env nginx:alpine`; docs read).** `-e X=a=b` gives `X=a=b`; `-e E=` gives `E=`; `-e 'S=a,b c'` is literal; `-e DUP=1 -e DUP=2` gives `DUP=2`; `-e HOSTV` copies the host value (`fromhost`) and, when unexported on the host, adds **nothing** (grep count 0), as [docs](https://docs.docker.com/reference/cli/docker/container/run/) say: "If no `=` is provided and that variable isn't exported in your local environment, the variable is unset in the container." `-e =x` is `invalid environment variable: =x`, but `-e 'A B=1'` is accepted (variable `A B` present). `--label a --label b=1 --label b=2 --label 'c=x=y,z'` stored `{'a': '', 'b': '2', 'c': 'x=y,z'}` (docs: "the label defaults to an empty string"; "each subsequent value overwrites the previous"). `--env-file`: "`#` appearing anywhere else in a line is treated as part of the variable value" (docs). `docker buildx build --build-arg KEY` "propagates the value from the local environment" and "You must add `--build-arg` for each build argument" ([buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/)). The buildx page says `--secret` is the way to expose credentials, not `--build-arg`: it "doesn't persist ... like `ENV`" but is visible to the build.

**F13. kubectl (docs only; not installed).** [`create configmap`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_configmap/): `--from-literal` "Specify a key and literal value to insert in configmap (i.e. mykey=somevalue)"; `--from-file` takes a path or `key=path` (the `key=VALUE` shape carries a **path**, so `@`-style magic is not needed); `--from-env-file` "Specify the path to a file to read lines of key=val pairs". The page does not address duplicate keys: UNVERIFIED. `-l` is **not** a map: it is a selector query language (`environment=production,tier!=frontend`, `in`/`notin`, comma = AND, no OR) per the [labels docs](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/). Reusing a `KEY=VALUE`-looking flag for a query is a grammar clash; name it `--selector`/`--filter`, never a map.

**F14. helm (measured on helm v4.3.3 via `alpine/helm`, `helm template` of a chart that prints `.Values` as JSON).**

| `--set` input | `.Values` | Note |
|---|---|---|
| `a=b=c` | `"b=c"` | first `=` |
| `a=1,b=2` | `a:1, b:2` | comma separates pairs |
| `a=x,y` | **error** `key "y" has no value` | loud failure |
| `a=x\,y` | `"x,y"` | backslash escape |
| `a=true` / `a=null` | `true` / `null` | type inference |
| `a=0123`, `a=1e3`, `a=12345678901234567890` | strings | inference is partial |
| `a=` | `""` | empty, not null |
| `a` | **error** `key "a" has no value` | |
| `a.b=1,a.c=2` | nested map | dots nest; `a.b\.c=1` gives key `b.c` |
| `a={x,y}` | `["x","y"]` | braces make a list |
| `a[0]=x --set a[2]=z` | `["x",null,"z"]` | sparse index fills null |
| `--set a=1 --set a=2` | `2` | last-wins |
| `--set a=1 --set-string a=2` | `"2"` | later flag wins, type from the later flag |
| `--set a=b --set a.c=d` | **error** (`interface {} is string, not map`) | type conflict on a path |
| `--set-json 'a={"k":[1,2]}'` | object | typed twin |
| `--set-literal 'a=x,y=z'` | `"x,y=z"` | raw twin: no splitting |

The [usage doc](https://helm.sh/docs/intro/using_helm/) states "Deeply nested data structures can be difficult to express using `--set`", `--set` is "merged into `--values` with higher precedence", and a literal comma needs a backslash. The [install reference](https://helm.sh/docs/helm/helm_install/) lists `--set`, `--set-string`, `--set-json`, `--set-file`, `--set-literal` (five map flags for one concept).

**F15. terraform (docs only; not installed).** [Variables](https://developer.hashicorp.com/terraform/language/values/variables): `-var="instance_type=t3.medium"`; complex values `-var='subnet_ids=["subnet-12345","subnet-67890"]'` (the value is HCL, so shell quoting and HCL quoting both apply); `-var-file` for files; precedence "Any `-var` and `-var-file` options on the command line in the order provided" beats `*.auto.tfvars`, then `terraform.tfvars`, then `TF_VAR_`, then defaults. "Once you assign a value to a variable, you cannot reassign that variable within the same file." The page does not say which of two `-var` for the same name wins: UNVERIFIED (not measured).

**F16. gh `api` (measured on gh 2.105.0 with `GH_DEBUG=api` against a local listener; [manual](https://cli.github.com/manual/gh_api) read).**

| Input | JSON body sent |
|---|---|
| `-F n=12 -F t=true -F z=null -F s=abc -f s2=12 -f t2=true` | `{"n":12,"s":"abc","s2":"12","t":true,"t2":"true","z":null}` |
| `-F n=007 -F f=1.5 -F neg=-5 -F big=12345678901234567890 -F e=a=b=c -F em=` | `{"big":"12345678901234567890","e":"a=b=c","em":"","f":"1.5","n":7,"neg":-5}` |
| `-F o[k]=1 -F o[j]=2 -F l[]=1 -F l[]=2` | `{"l":[1,2],"o":{"j":2,"k":1}}` |
| `-F c=@f.txt` (file `hello\nworld\n`) | `{"c":"hello\nworld\n"}` |
| `-f a=1 -f a=2` | error `unexpected override existing field under "a"` |
| `-f o[k]=1 -F o=2` | same error |
| `-F novalue` | error `invalid key: "novalue"` |
| `-F k=@nonexist` | error `error parsing "k" value: open nonexist: no such file or directory` |

Manual: `-F` "literal values `true`, `false`, `null`, and integer numbers get converted"; `@<path>`/`@-` read a file; `-f` is a string parameter. Hazards measured: `n=007` loses its leading zeros; floats stay strings; adding any field flips the method to POST.

**F17. curl 8.5.0 (measured against a local echo server; [manpage](https://curl.se/docs/manpage.html) read).**
- `-d a=1 -d a=2 -d 'b=x y&z'` sends `a=1&a=2&b=x y&z` (joined with `&`, **not encoded**; duplicates kept; the user owns the encoding).
- `--data-urlencode 'k=a b&c=d,e'` sends `k=a+b%26c%3Dd%2Ce`; `'=a=b'` sends `a%3Db`; `'a=b=c'` sends `a=b%3Dc` (name before the first `=`, value encoded). Manpage: "Note that the name part is expected to be URL-encoded already."
- `--data-urlencode 'k@f.txt'` keeps the newline (`%0A`); `-d @f.txt` **strips** newlines (`a bc=d`): two file forms, two byte results. Manpage: "carriage returns, newlines and null bytes are stripped out"; use `--data-binary` to keep them.
- `-F 'k=@f.txt;type=text/plain'` uploads a file part; `-F 'k=@nonexist'` exits 26; `--form-string 'k=@f.txt'` sends the literal text `@f.txt`. Manpage: use `--form-string` "if there is any possibility that the string value may accidentally trigger the @ or < features". `-F 'k=a,b;c'` sent `a,b;c` literally here; the manpage says a filename with `,` or `;` "must be quoted by double-quotes".

**F18. cargo `--config` (measured on cargo 1.100.1 with `-Zunstable-options config get`; [reference](https://doc.rust-lang.org/cargo/reference/config.html) read).** The value is TOML, not a raw string. `--config build.jobs=1 --config build.jobs=2` gives `2`; arrays **merge**: `--config 'build.rustflags=["-Cx"]' --config 'build.rustflags=["-Cy"]'` gives `["-Cx", "-Cy"]`; `http.user-agent=hello` is a parse error (`failed to parse value from --config argument ... as a dotted key expression`) while `http.user-agent="hello"` works; `"a=b,c"` inside quotes is literal; `build.jobs=abc` and `net.retry=1=2` are TOML errors. Docs: "values are merged in left-to-right order"; precedence over environment variables; "provided as a path to an extra configuration file" (the file twin, on the same flag, distinguished by the argument not parsing as `KEY=VALUE`).

**F19. aws shorthand (docs only; not installed).** [Shorthand](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-shorthand.html): "The format is a comma-separated list of key-value pairs", "There must be no white space between each comma-separated key-value pair"; lists are space-separated (`--instance-ids i-1 i-2 i-3`, a greedy multi-value flag); `key@=file://x` loads a file for one value. Measured behaviour (escaping, duplicates, `=` in value) is UNVERIFIED. It violates ARGS-VAL-12 (greedy) and ARGS-VAL-14 (comma split) by design; use as a counter-example.

**F20. pflag `StringToString` (cobra's map flag; code read and measured, `go2/main.go`).** [string_to_string.go](https://raw.githubusercontent.com/spf13/pflag/master/string_to_string.go): zero `=` is `must be formatted as key=value`; exactly one `=` skips CSV parsing (surrounding quotes trimmed, commas kept); two or more `=` go through a CSV reader and then `SplitN(pair, "=", 2)`. Measured: `--m=a=x,y` gives `{a: "x,y"}`; `--m=a=1,b=2` gives two keys; `--m=a=u=v,w` is an error; `--m=a=1 --m=b=2 --m=a=3` merges to `{a:3, b:2}`; first `Set` clears defaults; a failed `Set` leaves the map unchanged. The same flag therefore reads one value as literal or as a list depending on how many `=` it contains.

**F21. Deterministic probes that exist.** (a) Parser unit test (`a=b=c` gives `("a","b=c")`): runs in-process, needs source. (b) Black-box echo probe: only where a command echoes the parsed map (ocx `exec` with `/usr/bin/env`, docker `run --entrypoint env`, helm `template`, gh `api` with `GH_DEBUG=api`, `cargo config get`); the probe sends the 6 argv lists in the Normative candidates and compares. (c) Without an echo path, the probe can only prove "parse accepted or rejected" from stderr (the shared caveat in ARGS-VAL). Each tool in this survey has such an echo path or a dry-run, so the black-box probe is usually available; grim does not have one for its `KEY=VALUE` surfaces (UNVERIFIED: only `grep` of source done, no map flag found in `grim --help`).

**F22. When a map flag must give way to a file (synthesis of F12 to F19).** Every surveyed tool ships a file twin and the triggers recur: docker `--env-file`/`--label-file`; kubectl `--from-env-file`/`--from-file key=path`; helm `--values`, `--set-file`, docs "deeply nested data structures can be difficult"; terraform `-var-file`; gh `-F k=@file`; curl `@file`/`name@file`; cargo `--config path`; aws `@=file://`. Triggers: (1) value spans lines or has binary content (curl `-d @file` newline stripping shows the byte-level hazard), (2) the value is a secret (argv is visible to other local users; UNVERIFIED in a primary source, general OS fact), (3) the structure is nested or typed (helm, terraform HCL, aws shorthand cannot nest), (4) more than about 10 pairs (UNVERIFIED threshold, judgment), (5) the value must be reproducible (a checked-in file).

## Effect on the existing ruleset

| Rule ID | Status | Exact new rule text proposed | Evidence |
|---|---|---|---|
| ARGS-VAL-21 | SHARPENED | Append: "The probe set also runs `<cmd> --flag=-probe-value`. Every valued flag must accept the attached form with a leading `-`; callers always write `--flag=VALUE` when a value can begin with `-`." | F2: 8 of 8 parsers accept the attached form; spaced form splits 4/4 |
| ARGS-VAL-22 | SHARPENED | Append: "Where the parser keeps the `--` token in the captured list (argparse REMAINDER, commander `passThroughOptions`, click `allow_interspersed_args=False`, cobra `SetInterspersed(false)`, swift `captureForPassthrough`/`allUnrecognized`), the command removes exactly one leading `--` before forwarding. Never read `ArgsLenAtDash` in cobra `SetInterspersed(false)` mode: it is -1 after the first operand." | F3, F4, F5, F7, F8 |
| ARGS-VAL-23 | CONFIRMED | (unchanged; add evidence) commander `allowUnknownOption` alone turns `-x` into an operand command-wide; click `ignore_unknown_options` does the same. Add to the P3 TypeScript check: `.passThroughOptions()` without `.enablePositionalOptions()` on a command that has subcommands is a finding. | F4, F5 |
| ARGS-VAL-24 | CONFIRMED | (unchanged) | F9 and ruleset audits; argparse prefix matching also applies to `parse_known_args` (docs warning) |
| ARGS-VAL-27 | **CONTRADICTED** (version detail) and SHARPENED | Replace with: "Pin `requires-python >= 3.13` when a command forwards argv after `--` through argparse, because 3.12 swallows a second `--` and fails on options interleaved between positional groups. Pin `>= 3.14` when negative-exponent numbers (`-1e3`) must parse as values. Never declare `nargs=argparse.REMAINDER` on a flag (changed in 3.15); a positional REMAINDER is stable across 3.12-3.15 but keeps `--` in the list. Prefer a positional `nargs='*'` behind a mandatory `--`." P4 algorithm: flag `add_argument\(['"]-[^)]*REMAINDER` under any bound below 3.15; flag a positional `nargs=['"]?\*` or REMAINDER under a bound below 3.13 when the file also handles `--`. | F3 measured on 3.12.3, 3.13.18, 3.14.7, 3.15.2; docs "Changed in version 3.15" |
| ARGS-VAL-26 | SHARPENED | Add the minimum version: "git `--end-of-options` needs git >= 2.24.0; below that, reject a leading `-` instead." | F10 RelNotes 2.24.0 |
| ARGS-VAL-01 | CONFIRMED | (unchanged) Known false positive confirmed: cobra/pflag accepts `--x=false`. | F7 |
| ARGS-VAL-12 | CONFIRMED | (unchanged) aws shorthand lists and `nargs` flags are the greedy counter-examples. | F19 |
| ARGS-VAL-14 | CONFIRMED | Strengthen: "`KEY=VALUE` flags never split on `,` and never offer a backslash escape; a tool that needs comma-separated pairs gets a file or a JSON-valued twin." | F14 (`a=x,y` loud error), F20 (silent, count-of-`=`-dependent), F19 |
| ARGS-VAL-15 | SHARPENED | Replace with the five-part grammar in candidates ARGS-VAL-28 to 32 below; text: "Take a map flag as one `KEY=VALUE` per occurrence. Split on the first `=`. The key follows the tool's key grammar and is validated at parse time; an empty key is a usage error. A missing `=` is a usage error naming the flag, unless the help documents 'a bare NAME copies the caller's value, and adds nothing when unset'. `KEY=` sets the empty string. The value is a raw string: no type inference, no `@file`, no escapes. Help states the duplicate-key policy." | F11, F12, F14, F16, F17, F20 |
| ARGS-VAL-16 | CONFIRMED, scope clarified | Add: "ARGS-VAL-16 applies to scalar flags only. A map flag's repeat is merge-by-key (ARGS-VAL-30)." | F11 (ocx `--jobs` errors, `--env` merges) |
| ARGS-VAL-28 | NEW | See candidates. | F2, F4, F5 |
| ARGS-VAL-29 | NEW | See candidates. | F2 row `--opt --` |
| ARGS-VAL-30 | NEW | See candidates (answers Open question 5). | F11, F12, F14, F16, F18, F20 |
| ARGS-VAL-31 | NEW | See candidates. | F14, F16, F17 |
| ARGS-VAL-32 | NEW | See candidates. | F12, F16, F17, F22 |

## Normative guidance candidates

Check classes: **DET+probe** means a script decides; **JUDGE+heuristic** means a named reading test. All probes follow the shared stderr caveat of ARGS-VAL (decide from stderr text, not the exit code).

### ARGS-VAL-28: attached form for hyphen-leading values (MUST for callers and generated examples; SHOULD for tools)

- **Rule:** When a value can begin with `-` (negative numbers, globs like `-*`, child flags, option-like text), write it attached: `--flag=-5`, never `--flag -5`. Every valued flag must accept the attached form. Help examples and generated commands use the attached form for such values.
- **Rationale:** The spaced form is consumed by click, commander, cobra and parseArgs non-strict, and rejected by argparse (except negative lookalikes), clap, swift and parseArgs strict (F2). The attached form worked in 8 of 8.
- **Verification (DET+probe, P1):** for every valued flag with free-text or numeric value: run `<cmd> --f=-probe-value`; fail if stderr matches `unexpected argument '-probe-value'` or `unknown (option|flag)` naming the flag itself. Enum and typed flags are expected to fail with `invalid value`: not a finding. For tool authors using click, commander, cobra: run `<cmd> --f -probe-value` and report that it is **accepted**, as an informational line, since callers cannot rely on it elsewhere.
- **False positives:** enum parsers; `--f=` forms for flags with `require_equals` absent are fine.

### ARGS-VAL-29: a valued flag never accepts the token `--` as its value (MUST)

- **Rule:** `--` after a valued flag is the terminator, so the flag reports "a value is required". Parser settings that treat `--` as a value are a finding.
- **Rationale:** click, commander, cobra and parseArgs non-strict return `opt="--"` for `--opt -- cmd` (F2), silently losing the terminator and sending the rest of the line to the wrong parser. clap, argparse, swift, parseArgs strict error out.
- **Verification (DET+probe, P1):** for each valued flag run `<cmd> --f -- <operand>`; fail unless stderr matches `value is required|expected one argument|Missing value|requires a value`. For Python and Node script scaffolds, a unit test on the command's parser asserts the same.
- **False positives:** none known (a flag with `allow_hyphen_values` for passthrough is exempt by ARGS-VAL-23).

### ARGS-VAL-30: map duplicate keys are last-wins, and stated (SHOULD, pinned)

- **Rule:** Within one map flag, a later occurrence of a key replaces the earlier one. Help states "a later `--f` for the same key wins". A scalar flag still rejects a repeat (ARGS-VAL-16). A map whose duplicate is almost surely a typo (identity maps: labels, annotations that identify a record) may reject duplicates instead; mark the choice in help as `duplicate keys are an error`.
- **Rationale:** Wrapper layering needs override-by-appending (ocx `--env` is "applied last"; docker, helm, cargo scalars and pflag do the same, F11, F12, F14, F18, F20). gh errors (`unexpected override existing field`, F16), the minority. An agent that appends an override is never wrong under last-wins.
- **Verification (DET+probe):** run `<cmd> --f K=1 --f K=2` with an echo path; read the result; fail if the help text does not contain `later`, `last`, `overrides` or `duplicate` near the flag. Where no echo path exists: only the help-text part runs.
- **Open:** resolves Open question 5 as last-wins for override maps; the human may still pin "error" fleet-wide (see Contested).

### ARGS-VAL-31: a map flag does not infer types; typed values use a twin (SHOULD)

- **Rule:** `KEY=VALUE` values are raw strings. When a caller needs a number, boolean, null, list or object, offer a separate flag named for the type (`--set-json KEY=JSON`), never inference on the raw flag. A tool that already infers (gh `-F`, helm `--set`) documents the inference table and ships the raw twin.
- **Rationale:** gh `-F n=007` sends `7`; helm `a=null` sends null while `a=1e3` stays a string (F14, F16). Inference is surprising in both directions, and every tool that infers had to add a raw twin.
- **Verification (DET+probe):** run `<cmd> --f K=true --f L=007 --f M=null` with an echo path; fail if the echoed `L` is not the string `007` or `K` is not the string `true`. JUDGE fallback: "Could this value be legal as text and silently change type?" (heuristic: the **type-flip test**).
- **False positives:** map flags whose entire value domain is typed (cargo `--config` TOML) are exempt; they must say so in the flag name or value name (`<KEY=TOML>`).

### ARGS-VAL-32: no magic in the value; file input is a separate flag (SHOULD)

- **Rule:** Values carry no `@file`, `<file`, `-` or escape language. Large, multi-line, secret or nested input goes through a separate `--<noun>-file PATH` (one `KEY=VALUE` per line, `#` comment lines only) or a JSON/TOML twin. Bare `NAME` pass-through is allowed only where the help says so and means "copy from caller; add nothing when unset" (never an empty string).
- **Rationale:** `@` magic needed escape hatches in curl (`--form-string`) and gh (`-f`) (F16, F17). docker `--label a` storing `""` while `-e a` skips shows the bare-NAME ambiguity (F12).
- **Verification (DET+probe):** run `<cmd> --f K=@/nonexistent/probe` and `--f K=-`; fail if stderr matches `no such file|cannot open|No such file` naming the path or stdin is read. Run `<cmd> --f KEY` (no `=`): fail unless it is a usage error naming the flag, or the help text contains `(copies|passes|inherits).*(caller|environment|host)` and the echo shows the value absent when unset and the caller's value when set.
- **File-twin triggers (JUDGE, heuristic: the **four-S test**):** is the value *spanning lines or bytes*, a *secret*, *structured* (nested, typed), or *so many* (about 10 pairs or more) that a reviewer cannot read the command line? Any yes: the example in help uses the file flag. The 10-pair threshold is UNVERIFIED, a judgment.

### Probe for the key grammar (extends ARGS-VAL-15, DET+probe)

For each map flag: `--f =x`, `--f 'A B=1'`, `--f 'K=a=b'`, `--f 'K=a,b'`, `--f 'K='`. Expected: empty key and a key with a space are usage errors naming the flag (docker accepts `A B`, a finding); `K=a=b` echoes `a=b`; `K=a,b` echoes `a,b` with no second key and no `must be formatted` error (helm and pflag fail this in their own ways); `K=` echoes the empty string, distinct from unset.

## AI-agent angle

- **Habit transfer is real and measured.** A caller who learned click or commander writes `--opt -5` and `--opt --`; both work there and fail on clap tools (the fleet), argparse, swift. A caller who learned argparse writes `-5` as an operand and it works on argparse and commander, but errors in click, cobra, parseArgs, swift. The uniform advice that survives all eight parsers is: **attached form for hyphen values, `--` before any operand that might start with `-`**.
- **`--opt --` is silent damage.** In the three swallowing parsers an agent's generated `tool --opt "$VAL" -- cmd` with an empty `$VAL` loses the terminator and the child flag lands on the wrapper. The error appears later and far from the cause.
- **Maps are the flag most often typed by hand and embedded in templates.** The failure modes ranked by agent cost: (1) comma inside a value (`a=x,y`) treated as two pairs or as literal depending on the tool, (2) `@` in a value read as a file, (3) type flip (`007` to `7`), (4) bare `KEY` meaning empty versus unset, (5) duplicate-key policy unknown. The probes above test (1) to (5) in under ten calls per flag.
- **Echo paths turn the grammar into a verifiable contract.** Where a command shows the parsed map (`env`, `template`, `config get`, `GH_DEBUG=api`), an agent can verify its quoting before the real action. Recommending a `--dry-run` or `--format json` echo for any command with a map flag is the cheapest agent-facing fix.
- **Reading cue for calling agents:** a value placeholder spelled `<KEY=VALUE>` means "raw string, first `=` splits, repeat the flag". A placeholder spelled `<KEY=JSON>` or `<KEY=TOML>` means typed. Mixing the two in one name (gh `-F <key=value>` is typed, `-f <key=value>` is raw) is the confusing case; ARGS-VAL-20's value-name rule should distinguish them.

## Contested / evolving

- **Duplicate keys: last-wins versus error.** gh and terraform-in-a-file error; seven tools are last-wins. Last-wins serves wrapper layering and is what ocx ships; error serves typo detection and matches ARGS-VAL-16's spirit for scalars. The recommendation (last-wins for override maps, optional error for identity maps) is a judgment, and Open question 5 stays a human decision for identity maps.
- **cobra/pflag `StringToString`.** The single-`=` versus multi-`=` split is a long-standing quirk of the library (code read, measured); a fix would change existing tools' behaviour. UNVERIFIED whether an upstream issue exists.
- **argparse 3.15 is prerelease-to-release in this window.** Measured on 3.15.2; the `REMAINDER` flag change is in the docs as "Changed in version 3.15". Re-run `ap3.py` when 3.16 lands.
- **swift `postTerminator` and `captureForPassthrough`** are flagged by their authors as "can be surprising"; the documented preferred strategy is `remaining`. Hard to design a mandatory-`--` command in swift without them: UNVERIFIED which is correct for ARGS-VAL-22.
- **git `--end-of-options` coverage.** Documented as an alias for `--` where `--` does not disambiguate; which subcommands honour it is UNVERIFIED beyond `rev-parse` and `log`. Release date of 2.24.0 UNVERIFIED in the pages read.
- **terraform duplicate `-var` and aws shorthand edge cases** were not measured (tools not installed).
- **Secrets in argv.** The follow-up recommends a file for secrets; the OS-level reason (process listing) was not sourced to a primary page: UNVERIFIED.
- **Version drift in click.** `ignore_unknown_options` semantics are measured on click 8.5.1 only; the click docs do not describe `--` handling.

## Sources

Primary = measured command or vendor document / source read. Secondary = anything else.

| # | Source | Kind | Primary | What it supplied |
|---|---|---|---|---|
| 1 | Measured: argparse on Python 3.12.3, 3.13.18, 3.14.7, 3.15.2 (`ap.py`, `ap2.py`, `ap3.py`) | measurement | yes | F3 version matrix |
| 2 | Measured: click 8.5.1 (`ck.py`) | measurement | yes | F4 |
| 3 | Measured: commander 15.1.0 on Node v26.13.1 (`node/cm.mjs`) | measurement | yes | F5 |
| 4 | Measured: `node:util.parseArgs` (`node/pa.mjs`) | measurement | yes | F6 |
| 5 | Measured: cobra v1.10.2 / pflag v1.0.9 on Go 1.25 (`go/main.go`, `go2/main.go`) | measurement | yes | F7, F20 |
| 6 | Measured: swift-argument-parser 1.8.2 on Swift 6.1 (`sw/`) | measurement | yes | F8 |
| 7 | Measured: clap via `ocx 0.7.0` and `grim 0.16.0` | measurement | yes | F9, F11 |
| 8 | Measured: git 2.43.0 `rev-parse`, `log` with `--end-of-options` | measurement | yes | F10 |
| 9 | Measured: docker 29.10.0 `run -e`, `--label`, `create` | measurement | yes | F12 |
| 10 | Measured: curl 8.5.0 against a local echo server | measurement | yes | F17 |
| 11 | Measured: cargo 1.100.1 `--config` with `-Zunstable-options config get` | measurement | yes | F18 |
| 12 | Measured: gh 2.105.0 `api` with `GH_DEBUG=api` | measurement | yes | F16 |
| 13 | Measured: helm v4.3.3 (`alpine/helm`) `template` | measurement | yes | F14 |
| 14 | ocx source: `crates/ocx_cli/src/options/env_override.rs` at fae8ca750 | source read | yes | F11 |
| 15 | Git CLI conventions (gitcli): https://git-scm.com/docs/gitcli | vendor doc | yes | F10 |
| 16 | Git 2.24.0 release notes: https://raw.githubusercontent.com/git/git/master/Documentation/RelNotes/2.24.0.adoc | vendor doc | yes | F10 |
| 17 | Python argparse (3.14 docs): https://docs.python.org/3.14/library/argparse.html | vendor doc | yes | F3 |
| 18 | click advanced patterns: https://click.palletsprojects.com/en/stable/advanced/ | vendor doc | yes | F4 |
| 19 | commander README: https://raw.githubusercontent.com/tj/commander.js/master/Readme.md | vendor doc | yes | F5 |
| 20 | pflag `flag.go`: https://raw.githubusercontent.com/spf13/pflag/master/flag.go | source read | yes | F7 |
| 21 | pflag `string_to_string.go`: https://raw.githubusercontent.com/spf13/pflag/master/string_to_string.go | source read | yes | F20 |
| 22 | swift-argument-parser `Argument.swift` doc comments (checked-out 1.8.2 source) | source read | yes | F8 |
| 23 | Docker `run` reference: https://docs.docker.com/reference/cli/docker/container/run/ | vendor doc | yes | F12 |
| 24 | Docker `buildx build` reference: https://docs.docker.com/reference/cli/docker/buildx/build/ | vendor doc | yes | F12 |
| 25 | kubectl `create configmap`: https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_configmap/ | vendor doc | yes | F13 |
| 26 | Kubernetes labels and selectors: https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/ | vendor doc | yes | F13 |
| 27 | Helm using Helm: https://helm.sh/docs/intro/using_helm/ | vendor doc | yes | F14 |
| 28 | Helm install reference: https://helm.sh/docs/helm/helm_install/ | vendor doc | yes | F14 |
| 29 | Terraform variables: https://developer.hashicorp.com/terraform/language/values/variables | vendor doc | yes | F15 |
| 30 | GitHub CLI `gh api` manual: https://cli.github.com/manual/gh_api | vendor doc | yes | F16 |
| 31 | curl manpage: https://curl.se/docs/manpage.html (first 100000 chars read) | vendor doc | yes | F17 |
| 32 | Cargo configuration reference: https://doc.rust-lang.org/cargo/reference/config.html | vendor doc | yes | F18 |
| 33 | AWS CLI shorthand syntax: https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-shorthand.html | vendor doc | yes | F19 |
| 34 | cliarg-value-grammar.md (the ruleset this attaches to; not counted) | internal | no | rule IDs, Open questions |

