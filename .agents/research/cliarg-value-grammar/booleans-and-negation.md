---
title: "Switches, negation and the third state: boolean flag grammar for CLI argument design"
topic: "Flag value grammar - booleans, negation, tri-state (FAM-VAL slice)"
agent: sonnet research worker (clijson program)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 18
scope: |
  Covers how a switch is spelled, negated, repeated and given a third state; whether a switch may take a value; last-wins; when a mode enum replaces two booleans; how help shows the default side.
  Includes fleet measurements (ocx cli.json golden, grim, 60+ argparse scripts) and live probes of ocx 0.6.8, grim 0.16.0, uv 0.13.9, argparse (CPython 3.14.10).
  NOT covered: env-var boolean parsing (SEAM), flag names (FAM-VOC), list/map/numeric/enum value grammar (sibling files). NOTE: the installed binaries were ocx 0.6.8 and grim 0.16.0, not the 0.7/0.17 named in the commission; re-run the probes on the target versions.
---

# Switches, negation and the third state

## Table of contents
1. Summary
2. Findings
   1. Standards: POSIX and GNU say nothing about negation
   2. De facto spelling: `--no-X` (git, GNU table, argparse, Click, commander, Swift)
   3. Parser mechanics: clap, argparse, Click, commander, pflag/cobra, Swift
   4. Fleet measurement: ocx pairs and orphans
   5. Fleet measurement: grim's three negation styles and the `--insecure` asymmetry
   6. Fleet measurement: argparse scripts, `--no-arm` / `--arm-only`
   7. Probe matrix: value on a switch, both orders, exit codes
   8. Orphan `--no-X`: when it is legitimate
   9. The third state and the third-state test
   10. Showing the default side in help
   11. Era-specific notes
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- Spell negation exactly one way: `--no-<positive-name>`; never `--disable-X`, `--without-X`, `--skip-X`, `--clear-X` or `--X=false` for a boolean (git, Click, argparse, commander and Swift's default inversion all converge on `--no-`).
- POSIX.1-2024 ch.12 and the GNU option table define no negation form; `--no-` is convention, not standard, so a rule must be stated by the catalog, not cited as "the standard".
- A switch takes NO value: `--force=true`, `--force=false` must exit 2 (argparse, uv) or 64 (ocx/grim usage code), never be silently accepted; probes confirmed all four tools reject it.
- A switch followed by a bare word must not swallow it: `--no-links true` made a check script treat `true` as a file path (exit 2, ENOENT), so the failure is the positional, not the flag.
- When both members of a `--X`/`--no-X` pair appear, the last one wins; declare it with clap `overrides_with` both ways or argparse `BooleanOptionalAction`, and never exit with a conflict error.
- clap `ArgAction::SetTrue` errors on a repeated plain flag unless `args_override_self(true)`; a repeated `--force --force` is a usage error in clap and fine in argparse (probe it, do not assume).
- Allow an orphan `--no-X` only when X is an always-on behavior with no flag, i.e. commander's rule: a lone `--no-X` means "default true". In ocx the 12 orphans (`--no-tty` 5, `--no-cache` 4, 3 others) fit this; `--no-relock` in grim does not document its positive.
- Pair a flag whenever a config file, env var or profile can turn the behavior ON by default; otherwise the caller cannot override it (`uv` issue 3000 is the env-var form of this failure).
- Use a tri-state (flag absent = inherit) for update/set commands: a pair where neither flag emits a value; clap `Option<bool>` over the pair, argparse `BooleanOptionalAction` with `default=None`, Click `--x/--no-x` with `default=None`, PowerShell `Nullable[bool]`.
- Third-state test: if more than two outcomes of the command differ in behavior, or two booleans have an invalid combination, replace them with one value enum (`--mode a|b|c`); `--no-arm` + `--arm-only` in indexbot is the worked example.
- Do not invent a third negation vocabulary per command: grim uses `--no-X`, `--clear-X` (empties a list) and `--remove` (rate); `--clear-X` is legitimate only for lists/maps (empty is a value), never for a boolean.
- Help must say which side is the default: a trailing `(default)` on exactly one member of a pair, or `[default: on]`; ocx's golden has 0 switches whose `default` is true, so the default lives only in prose.
- Asymmetric command siblings are a defect: grim `config registry set` has `--insecure`/`--no-insecure`, `add` has only `--insecure`; the pair set must be identical on sibling commands that write the same field.
- Never bundle a switch with a value-taking short flag in agent-facing examples (`-fvalue`); git's scripting guidance prefers `-a -b` over `-ab`.
- Optional-value flags (`--color[=WHEN]`) are a separate grammar: require `=` (`require_equals`), never space-separated, and document `--color=never` as the off form.
- Scripts and agents must spell options in full; unique-prefix abbreviation (argparse `allow_abbrev=True` default, git enhanced parser) breaks when a later version adds a sibling name.

## Findings

### 1. Standards: POSIX and GNU say nothing about negation
- POSIX.1-2024 XBD 12.2 gives 14 guidelines; none covers long options or negation. Guideline 3: each option is a single alphanumeric character; guideline 10: the first `--` ends option processing; guideline 11: order of different options should not matter and repeated options with option-arguments are interpreted in command-line order; guideline 13: `-` as operand means stdin/stdout ([POSIX.1-2024 ch.12](https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html)). 12.1 notes repeating an option without option-arguments has undefined results unless the utility says otherwise (same source). Consequence: "repeated switch" and "both pair members" behavior must be specified by the tool.
- The GNU Coding Standards option table lists many `no-*` long options (`no-create`, `no-dereference`, `no-warn`, `no-wait`...) but states no rule; the table is "surely incomplete" and exists for compatibility ([GNU option table](https://www.gnu.org/prep/standards/html_node/Option-Table.html)). Note several `no-*` entries are orphans mapped to a short flag (`-c` in touch) - orphan negations are historical GNU practice.
- Git is the de facto specification: "Options with long option names can be negated by prefixing `--no-`. For example, `git branch` has the option `--track` which is on by default. You can use `--no-track` to override that behaviour" ([gitcli](https://git-scm.com/docs/gitcli)). Git also states command-line options override config and environment (same page).
- clig.dev lists `--no-color` but defines no boolean/negation rule ([clig.dev](https://clig.dev/)); do not cite it as a source for negation.

### 2. Cross-ecosystem spelling
Correct, incorrect:
```
ocx exec --no-pinned -- tool          # correct: --no-<positive>, positive --pinned exists
grim install --no-trust-workspace     # correct
tool --disable-pinned                 # incorrect: second vocabulary
tool --pinned=false                   # incorrect: value on a switch
tool --skip-verify  /  --without-verify  /  --unverified   # incorrect: invented forms
```
- argparse `BooleanOptionalAction` (added 3.9): `add_argument('--foo', action=BooleanOptionalAction)` creates `--foo` and `--no-foo`; changed in 3.15: single-dash (`-foo`/`-nofoo`) and alternate `prefix_chars`; no negative is generated for short options like `-f` ([argparse docs, 3.15.3](https://docs.python.org/3/library/argparse.html)).
- Click: declare `--shout/--no-shout` and Click sets `is_flag=True`; `default=None` gives the function `None` when neither is passed - "the three-state pattern" ([Click options](https://click.palletsprojects.com/en/stable/options/)).
- commander: "You can define a boolean option long name with a leading `no-` to set the option value to `false`... Defined alone without a matching positive option, this also makes the option `true` by default" ([commander Readme](https://github.com/tj/commander.js/blob/master/Readme.md)). This is the only source that states the orphan rule explicitly.
- Swift ArgumentParser: `inversion: .prefixedNo` yields `--index`/`--no-index`; `.prefixedEnableDisable` yields `--enable-x`/`--disable-x`; `default: nil` makes the user supply one of the two, error "Missing one of: ..." ([swift-argument-parser docs, 0.x-era revision](https://github.com/apple/swift-argument-parser/blob/ac24dc6cafcc9cff9ec628df654bbae4123a84e4/Documentation/02%20Arguments%2C%20Options%2C%20and%20Flags.md)). The `default:` syntax shown is pre-1.0; re-check names against 1.8.x. `.prefixedEnableDisable` is the one mainstream parser-level alternative to `--no-`; reject it for the fleet to keep one spelling.
- PowerShell: "If your parameter takes only true and false, define the parameter as type SwitchParameter... Do not define Boolean parameters"; if you need `$true`, `$false` and unspecified, use `Nullable<bool>`, where unspecified means "do not change the current value" ([PowerShell cmdlet guidelines, 7.5/7.6](https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/strongly-encouraged-development-guidelines?view=powershell-7.5)). This is the clearest statement of the tri-state-for-set-commands rule.
- Cobra/pflag: bool flags get `NoOptDefVal="true"`, so `--flag`, `-f=true` and `--flag=false` all parse ([pflag README](https://chromium.googlesource.com/external/github.com/spf13/pflag/+show/master/README.md)); no built-in `--no-X` exists. The Cobra user guide has no "name booleans positively" advice ([cobra user guide](https://github.com/spf13/cobra/blob/main/site/content/user_guide.md)); the commission's premise could not be confirmed in a primary source and is dropped. Go is therefore the one ecosystem where `--flag=false` is legal by construction; a Go tool needs an explicit rule, see Contested.

### 3. Parser mechanics
- clap 4 `ArgAction::SetTrue`: "No value is allowed", default `false` when no `default_value`; if seen twice it causes an `ArgumentConflict` unless `Command::args_override_self(true)` ([clap ArgAction](https://docs.rs/clap/latest/clap/enum.ArgAction.html)). `SetFalse` is the inverse (default `true`) - avoid it for pair members; use two `SetTrue` flags.
- clap `Arg::overrides_with`: "whichever argument was specified at runtime last wins"; an overridden argument is "as if it never was used"; the pair must name each other for symmetric last-wins ([clap Arg](https://docs.rs/clap/latest/clap/struct.Arg.html)). Probe confirmation: ocx `lock --pull --no-pull` and `--no-pull --pull` both parse (see 7).
- clap issue 1649 ("Allow boolean literals as values for flags", opened 2020-01-31, closed 2022-06-15): maintainers said "flags do not take value in clap, period"; the resolved pattern is an option with `num_args(0..=1)`, `require_equals(true)`, `default_missing_value("true")`, `ArgAction::Set` ([clap #1649](https://github.com/clap-rs/clap/issues/1649)). That is a deliberate third grammar (value-optional boolean), not a switch.
- clap 4.5.30 (2025-02-24), Fixes: "(assert) Allow `num_args(0..=1)` to be used with `SetTrue`" ([clap CHANGELOG](https://raw.githubusercontent.com/clap-rs/clap/master/CHANGELOG.md)). Meaning: before 4.5.30 the debug assertion rejected the hybrid; with it, `SetTrue` can accept `--x` / `--x=false`. Pin clap >= 4.5.30 only if you use the hybrid; it is not recommended (see rule N5).
- clap `require_equals` + `default_missing_value` is the POSIX-style optional-argument form (`--color` = `always`, `--color=never`); `default_missing_value` requires `num_args(0..N)` and `require_equals(true)` ([clap Arg](https://docs.rs/clap/latest/clap/struct.Arg.html)). Matches gitcli: optional-value switches need the stuck form ([gitcli](https://git-scm.com/docs/gitcli)).
- argparse: `store_true` defaults to `False`; `BooleanOptionalAction` leaves the attribute `None` when neither flag is passed unless `default=` is given (verified: probe on 3.14.10, see 7). `allow_abbrev=True` is the default ([argparse docs](https://docs.python.org/3/library/argparse.html)); parse errors exit 2 (same page).
- Click 8.2.0 (2025-05-10) through 8.4.0 (2026-05-17) reworked `flag_value`/`default` interplay: 8.3.0 (2025-09-17) "default value is passed through unchanged" and `default` may be `bool` or `None`; 8.3.3 (2026-04-20) fixes `default=True` with a boolean `flag_value`; 8.4.0 (2026-05-17) fixes feature-switch groups dropping an explicit `default` ([Click changes](https://click.palletsprojects.com/en/stable/changes/)). The `--x/--no-x` form itself did not change; the risk is `is_flag` + `flag_value` combos. Pin Click >= 8.3.3 when `default=True` and `flag_value` are both used.

### 4. Fleet: ocx pairs and orphans
Measured from `crates/ocx_schema/tests/golden/cli.json` (a script matched every zero-value switch named `no-*` and checked whether the stripped name exists on the same command):
```
pairs = 46   orphans = 12   {no-tty:5, no-cache:4, no-libc-lint:1, no-default-annotations:1, no-modify-path:1}
```
This reproduces the audit counts ([ocx-argument-surface.md](../clijson-audit/ocx-argument-surface.md) section 5). Facts:
- Families: `verify` 8, `purge` 6, `rekor-upload` 6, `pull` 5, `consent` 4 ... 14 families.
- The golden shows no switch with `default: true`; the "on by default" side exists only in help prose, so a script cannot tell which side is default from the surface dump.
- 10 pair members show empty `overrides` in the golden though source declares `overrides_with`; the exporter gap means a script must not infer "no last-wins" from empty `overrides` (audit section 5).
- Help text pair, from the installed ocx 0.6.8: `--pull` "Materialize resolved packages..." and `--no-pull` "Skip materialization..."; neither states a default. Which default applies is not discoverable.

### 5. Fleet: grim
- Three negation styles: `--no-X` (6 pairs: cascade, git, verify, install, trust-workspace, insecure), `--clear-include`/`--clear-exclude` (empty a list), `rate --remove` ([grim-argument-surface.md](../clijson-audit/grim-argument-surface.md) section 4.5).
- Asymmetry, verified on grim 0.16.0: `config registry set --help` lists `--insecure` and `--no-insecure`; `config registry add --no-insecure` exits 64 `unexpected argument '--no-insecure' found` with the tip "a similar argument exists: '--insecure'". The set help prose admits the design: "Absent, the entry's current setting is left alone; unlike `--default` this one can be turned back off".
- `--default` on `config registry set` cannot be negated; help states "this flag cannot unset one, because the default has to live somewhere" - a legitimate no-negation switch (a singleton selection; the negation is "choose another").
- `--clear-X` on lists is defensible because "empty" is a value; but it needs `conflicts_with` the list flag, which grim documents ("Conflicts with `--include`").

### 6. Fleet: argparse scripts
- Skill check scripts under `skills/*/checks`: 53 files, 95 `store_true` declarations (grep `store_true`), 0 `BooleanOptionalAction`, one `--no-links` (channel-publishing `channels_check.py:318`) with no positive. The audit counted 97 across the wider script set ([scripts-and-secondary-clis.md](../clijson-audit/scripts-and-secondary-clis.md)).
- indexbot `governance-gate`: `--no-arm` and `--arm-only` (docs `docs/guide/ci.md`: "one decision, two jobs"). `--no-arm` = classify, label, gate, publish, skip the auto-merge write; `--arm-only` = do only the arm and require `--disposition` and `--head-sha`. Three states (full, no-arm, arm-only) over two booleans, with a fourth combination (`--no-arm --arm-only`) that is meaningless. This is the third-state-test positive case; target form is `--phase full|gate|arm`.

### 7. Probe matrix
All run 2026-12-11 from WSL. `ocx --offline lock` was run in an empty directory: a parse failure exits 64 before the project lookup; an accepted parse reaches `error: no ocx.toml found` (also 64, so distinguish by message). `grim config registry add/set` against a nonexistent `GRIM_CONFIG` reaches exit 79 only after a successful parse.

| Tool | Command | Exit | Effect |
|---|---|---|---|
| ocx 0.6.8 | `lock --no-pull=true` | 64 | `unexpected value 'true' for '--no-pull' found; no more were expected` |
| ocx 0.6.8 | `lock --pull=false` / `--pull=true` | 64 | same message; value rejected |
| ocx 0.6.8 | `lock --no-pull true` | 64 | `unexpected argument 'true' found` |
| ocx 0.6.8 | `lock --pull --no-pull` | 64 | parse accepted (reaches "no ocx.toml") |
| ocx 0.6.8 | `lock --no-pull --pull` | 64 | parse accepted (reaches "no ocx.toml") |
| grim 0.16.0 | `config registry add r --oci h/x --insecure=true` | 64 | `unexpected value 'true' for '--insecure'` |
| grim 0.16.0 | `... --insecure true` | 64 | `unexpected argument 'true' found` |
| grim 0.16.0 | `config registry set r --insecure=false` | 64 | rejected |
| grim 0.16.0 | `config registry set r --insecure --no-insecure` and reversed | 79 | parse accepted (79 = config unreadable) |
| grim 0.16.0 | `config registry add r --oci h/x --no-insecure` | 64 | `unexpected argument '--no-insecure'`: the asymmetry |
| uv 0.13.9 | `--offline=false`, `--no-offline=true` | 2 | `unexpected value ... found; no more were expected` |
| uv 0.13.9 | `--offline --no-offline`, reversed | 2 | parse accepted (fails later: no pyproject.toml) |
| channels_check.py | `--no-links=true`, `--self-test=true` | 2 | `ignored explicit argument 'true'` |
| channels_check.py | `--no-links true` | 2 | accepted as switch; `true` became the positional file: `No such file or directory: 'true'` |
| channels_check.py | `--self-test --self-test` | 0 | repeat of a `store_true` is silently fine |
| argparse BooleanOptionalAction (3.14.10) | `--x`, `--no-x`, `--x --no-x`, `--no-x --x`, none, `--x=true`, `--no-x=1` | -, -, -, -, -, 2, 2 | True, False, False (last wins), True (last wins), None, error, error |

Gaps: the ocx/grim probes proved the parser accepts both orders but did not observe the effect (no side-effect-free command); last-wins for clap pairs rests on the documented `overrides_with` semantics plus the audit's `options.rs:119-123` citation. The fleet tools use a usage exit code of 64 for parse errors and Python scripts use 2 (argparse); rule N2 therefore requires "non-zero usage code", with the per-language value set by the language rule set, not here.

### 8. Orphan `--no-X`
Three distinct legitimate cases, drawn from the 12 ocx orphans and commander's rule:
1. The negation of an always-on behavior with no config path: `--no-cache` (4), `--no-tty` (5). A positive `--cache` would be a no-op.
2. The positive name is a different flag (`--no-verify` vs a `--verify-X`): not an orphan.
3. Compatibility with a GNU-style name (`--no-dereference`).
Not legitimate: an orphan whose behavior is OFF by default (then `--no-X` is a no-op) or ON by a config/env default (caller cannot reverse the config choice). `--no-relock` (grim `remove`, `uninstall`) needs the audit to establish which; it has no positive spelling.

### 9. The third state and the third-state test
- Where the third state is needed: update/set commands where "absent" must mean "leave unchanged" (grim `config registry set --insecure`); commands where config supplies the default and the CLI should override only when given; PowerShell calls this `Nullable<bool>` ([PowerShell guidelines](https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/strongly-encouraged-development-guidelines?view=powershell-7.5)).
- Pattern per parser:
  - clap: two `SetTrue` flags with mutual `overrides_with`; fold to `Option<bool>` (`Some(true)`, `Some(false)`, `None`).
  - argparse: `BooleanOptionalAction, default=None`.
  - Click: `--x/--no-x` with `default=None`.
  - commander: define both `--x` and `--no-x`, no default; commander only defaults to true when `--no-x` is defined alone.
- Third-state test (question for the reviewer): for every pair of booleans (A, B) on one command, list the 4 combinations. If any combination is invalid, or the command's behaviors form 3 or more named modes, replace with one enum (`--mode`). If the pair is `--X`/`--no-X` of the same concept, the third state is "absent" and the pair stays. Concrete: `--no-arm` + `--arm-only` -> 3 modes + 1 invalid combination -> one enum; `--verify`/`--no-verify` -> same concept -> keep pair.
- Correct/incorrect:
```
# incorrect: two booleans, one invalid combination
gate --no-arm --arm-only
# correct: one enum
gate --phase full|gate|arm
# incorrect for set commands: no way to say "leave alone"
registry set r --insecure bool-with-default-false
# correct: pair, absent = unchanged
registry set r [--insecure | --no-insecure]
```

### 10. Showing the default side
- argparse help prints `[--x | --no-x]` in usage and `--x, --no-x` in the option list (verified from the probe, usage `[--x | --no-x]`); it does not mark the default.
- clap prints each member separately; the fleet puts "(default)" in prose (ocx `--keep-tag ... (default)`; grim "(the default)"). No machine-readable marker exists in the clap schema: cli.json `default` is `[]` for all switches.
- Rule: exactly one side of each pair says `(default)` in the first sentence of its help line, and the other side does not; for tri-state pairs, say `(default: inherit from <source>)`.

### 11. Era-specific
- argparse `BooleanOptionalAction`: 3.9 (2020-10); single-dash/prefix_chars support: 3.15 (docs page labelled 3.15.3).
- clap `SetTrue`/`SetFalse`: 4.0 (2022-09); `num_args(0..=1)` + `SetTrue` allowed 4.5.30 (2025-02-24).
- Click flag_value rework 8.2.0-8.4.0 (2025-05 to 2026-05).
- Swift `.prefixedNo` docs seen are the pre-1.0 revision; syntax changed since.

## Normative guidance candidates

N1. **One negation spelling: `--no-<positive>`.** Rationale: git, GNU, argparse, Click, commander, Swift default converge; a second vocabulary forces agents to guess. Verify: every long switch whose name starts with a negation word. CHECK CLASS: deterministic. Probe: binary `--help` walk. Algorithm: enumerate `--[a-z-]+` switches per command; flag any matching `^--(disable|without|skip|no[a-z]|not-|dont-|un[a-z]+)` other than `--no-`; flag any `--enable-X`/`--disable-X` pair; report pairs `X` / `Y` where Y matches the antonym list (`quiet/verbose` excluded by allowlist). Source-level equivalents: clap `long = "no-` grep; argparse `add_argument("--no-`.

N2. **A switch takes no value; `--X=value` and `--X value`-as-value must fail with the tool's usage exit code, never be swallowed.** Rationale: accepting `--force=false` as true is the most common silent inversion (pflag accepts it; clap issue 1649). Verify: probe. CHECK CLASS: deterministic. Algorithm: from the surface dump list every switch; for each run `<cmd> --switch=true` and `<cmd> --switch=false` with all required args stubbed; assert exit code equals the tool's documented usage code (64/2) and stderr contains `unexpected value` or `ignored explicit argument`; any exit 0 is a finding. Go/Cobra tools are exempt only if they declare the `--flag=false` grammar in docs (see Contested).

N3. **Pair members: last wins, no conflict error.** Rationale: wrapper scripts append `--no-X` after user args; a conflict error breaks the override chain (POSIX 11, git `--no-` as override). Verify: static source parse + probe. CHECK CLASS: deterministic. Algorithm: static - for each clap `no_X` field assert `overrides_with = "X"` and the reverse; for argparse require `BooleanOptionalAction` or `dest=` shared with `store_true`/`store_false`. Probe - run `<cmd> --X --no-X` and `<cmd> --no-X --X`; both must pass the parser (assert not exit 64/2 with "cannot be used with"). Source over golden because the exporter gap hides `overrides` (audit section 5).

N4. **A repeated plain switch (`--force --force`) is accepted idempotently unless the switch is a counter.** Rationale: wrapper scripts and aliases append flags; clap errors on repeat by default (ArgAction doc). Verify: probe `<cmd> --sw --sw` expecting parse success. CHECK CLASS: deterministic. Algorithm: for each switch run it twice; exit must not be a usage error; in clap require `args_override_self(true)` on the command or `ArgAction::Count`.

N5. **Do not use the hybrid `--x[=BOOL]` for plain switches** (clap `num_args(0..=1)` + `SetTrue`/`Set`, Cobra `NoOptDefVal`). Allowed only for an optional-value flag (`--color[=WHEN]`) and then only with `require_equals`. Rationale: `--x false` becomes `--x` plus a positional `false`. Verify: static source parse. CHECK CLASS: deterministic. Algorithm: grep `num_args\(0\.\.=1\)` and `default_missing_value`; assert the same arg declares `require_equals(true)`; assert the arg's name is not in the pair/switch set. For Python: assert `nargs="?"` options have `const=` and are documented as `--x=VALUE` only.

N6. **Every `--no-X` has a positive spelling `--X` on the same command, unless it is a documented always-on orphan.** Rationale: a config/env that turns the behavior on must be reversible (uv issue 3000). Verify: surface dump. CHECK CLASS: deterministic. Algorithm: group switches by command; for each `--no-X` check `--X` on the same command; remaining orphans must appear in `orphans.allow` (name list `no-tty`, `no-cache`, ...) or fail; reports from ocx golden give 12 orphans / 5 names baseline.

N7. **Sibling commands that write the same field expose the same pair set.** Rationale: grim `registry add` lacks `--no-insecure` while `set` has it; callers copy flags between siblings. Verify: surface dump diff. CHECK CLASS: deterministic. Algorithm: map flag name -> set of commands that carry it; for every name `X` on a command, find sibling commands (same parent group) carrying `--X` but lacking `--no-X` where another sibling has `--no-X`; fail on the difference unless the lacking command is a pure create (document in a one-line allow entry).

N8. **`--clear-X` is only for list/map-valued flags and conflicts with `--X`; never use it (or `--remove`, `--reset`) as a boolean negation.** Rationale: grim's three styles; empty is a value only for collections. Verify: surface dump. CHECK CLASS: deterministic. Algorithm: for each `--clear-X` assert `--X` exists, is repeatable or list-valued, and the dump has `conflicts` containing it; for each switch matching `^--(clear|remove|reset|unset)-` whose partner is a switch, flag.

N9. **A tri-state is a pair whose absent state means "inherit/unchanged", never a pair with `default_value`.** Rationale: a default on the CLI hides whether the user chose. Verify: static source parse. CHECK CLASS: deterministic. Algorithm: for update/set/edit commands (name regex `set|update|edit|config`), each `--X`/`--no-X` pair must map to `Option<bool>` (clap) or `default=None` (argparse); fail if the field type is plain `bool`; fail if a `default_value` is declared on either member.

N10. **Third-state test: replace two or more booleans with one enum when the combination count of valid states is not 2^n.** Rationale: `--no-arm`/`--arm-only` encode 3 modes in 2 flags with 1 invalid combination. Verify: judgment. CHECK CLASS: judgment. Reading heuristic: "valid-combination table". For every command with two or more mutually related switches (shared prefix, shared help noun, `conflicts_with` between them), write the 2^n table, mark each combination valid / invalid / meaningless; if any is not valid, or `conflicts_with` links them, require `--<noun> a|b|c`. Reviewer question: "Can a user ever pass two of these and get an error from us?" Yes -> enum. Machine aid (deterministic hint): a script lists switch pairs with `conflicts_with` or `requires` between them; each hit is a candidate.

N11. **Help states the default side of every pair, once, as `(default)` at the end of the first sentence of exactly one member; tri-state pairs say `(default: inherit)`.** Rationale: ocx's schema carries no default for switches (0 true defaults), agents read help literally. Verify: binary `--help` walk. CHECK CLASS: deterministic. Algorithm: for each pair, take help text of both members; count occurrences of `\(default[:)]` or `default:`; fail unless exactly one for plain pairs, or both contain `inherit`/`unchanged` for tri-state; fail if both have it.

N12. **Positive-name rule: the positive flag names the feature, not the absence (`--verify` not `--skip-verification`; `--no-verify` is its negation).** Rationale: double negatives (`--no-skip`) are unreadable and agents misparse them. Verify: static grep. CHECK CLASS: deterministic. Algorithm: fail any long switch matching `no-(skip|disable|without|ignore|omit)` and any switch matching `^(skip|disable|without)-` that has a `--no-` partner.

N13. **`--no-` is not repeated in `OCX`-style env names; the env var for a negation uses the same stem (SEAM rule applies).** Out of scope here; owner: SEAM.

N14. **Scripts and agent examples spell options in full; the tool sets `allow_abbrev=False` (argparse) and the docs forbid prefixes.** Rationale: git warns abbreviations break when a new option shares the prefix; argparse default `allow_abbrev=True`. Verify: static source parse. CHECK CLASS: deterministic. Algorithm: grep every `ArgumentParser(` call in checks for `allow_abbrev=False`; for clap, assert no `infer_long_args(true)`.

N15. **Do not bundle a switch cluster with a value-taking short flag in documentation or agent prompts (`-fvalue`, `-ab`).** Rationale: git's scripting rules; unreliable across parsers. Verify: judgment. CHECK CLASS: judgment. Heuristic: "examples with spaced shorts". Reviewer question: does every example in `--help`/docs separate short flags?

## AI-agent angle

Designing (what LLMs get wrong):
- Invent `--disable-X`, `--no-X` as separate `store_false`, or `--X true|false` as the boolean form because Go and PowerShell habits leak (`--flag=false`). Check: N1 and N2 probes.
- Add `--no-X` for every switch "for symmetry", producing orphans that are no-ops. Check: N6 diff plus a default-value assertion (a pair whose positive side equals the default needs the default documented).
- Make a boolean a `store_true` with `default=True` (always true). Check: grep `store_true` with `default=True` (nonsense combination).
- Use two booleans where an enum is correct (indexbot). Check: N10 hint script.
- Forget `overrides_with`/`BooleanOptionalAction` so both members error. Check: N3 probe.
- Put the tri-state in a plain `bool` on a set command. Check: N9 type check.

Calling:
- Pass `--force=true` or `--x false` (swallowed as a positional; seen with `--no-links true` -> ENOENT `'true'`). Check: N2 probe plus requiring the "unexpected value" exit.
- Copy a flag from a sibling command that lacks it (`--no-insecure` on `add`). Check: N7 diff; the usage error tip is the recovery path.
- Append `--no-X` to override and get a conflict error. Check: N3 probe.
- Spell abbreviations (`--no-ver`) that resolve today and break after upgrade. Check: N14.
- Assume the default side from the flag name; help in ocx 0.6.8 does not say. Check: N11.

## Contested / evolving
- `--flag=false`: Go/pflag, clap hybrid pattern (issue 1649) and Swift's `Bool` option accept it; POSIX-derived, git, argparse and the fleet reject it. Practice is split by language; as of 2026-12 the pair form is what tools that must be called by agents across languages use. Trend: clap 4.5.30 (Feb 2025) made the hybrid easier, so more clap tools may adopt it; the catalog should keep rejecting it for plain switches because agents copy across tools.
- `--no-X` vs `--enable/--disable`: Swift offers both; Click/argparse/commander only `--no-`. Trend toward `--no-` only; the one holdout is feature toggles named for subsystems (SwiftPM). Rule N1 picks `--no-`.
- Orphans: commander treats a lone `--no-X` as default-on; GNU has orphans inherited from short flags; ocx has 12. The rule here (N6 allowlist) is a catalog choice, not an industry rule.
- Click 8.2-8.4 reworked flag defaults across five releases in 12 months; behavior of `default=True` with `flag_value` changed twice (8.3.0, 8.3.3). Pin and re-test.
- Python 3.15 adds single-dash `BooleanOptionalAction` (`-foo`/`-nofoo`); single-dash long flags are discouraged in this catalog; do not adopt.
- Not verified: Cobra "name booleans positively" advice; swift-argument-parser 1.x current names; the effect of `--X --no-X` order in ocx/grim (parse accepted, effect not observed).

## Sources
| URL | What | Date/era | Why |
|---|---|---|---|
| https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html | POSIX.1-2024 utility syntax guidelines | 2024 | primary: no negation, repetition and `--` rules |
| https://www.gnu.org/prep/standards/html_node/Option-Table.html | GNU long option table | current | primary: `--no-*` entries, no rule |
| https://git-scm.com/docs/gitcli | git CLI conventions | current | primary: de facto `--no-` rule, stuck optional values, abbreviations |
| https://docs.rs/clap/latest/clap/enum.ArgAction.html | clap ArgAction | clap 4.x | primary: SetTrue no value, repeat conflict |
| https://docs.rs/clap/latest/clap/struct.Arg.html | clap Arg methods | clap 4.x | primary: overrides_with, require_equals, default_missing_value |
| https://github.com/clap-rs/clap/issues/1649 | boolean literals as flag values | 2020-2024 | primary: why clap flags take no value, hybrid pattern |
| https://raw.githubusercontent.com/clap-rs/clap/master/CHANGELOG.md | clap changelog | 4.5.30, 2025-02-24 | primary: SetTrue + num_args(0..=1) assertion fix |
| https://docs.python.org/3/library/argparse.html | argparse docs | 3.15.3 | primary: BooleanOptionalAction 3.9 / 3.15 |
| https://click.palletsprojects.com/en/stable/options/ | Click boolean flags | 8.x | primary: `--x/--no-x`, three-state `default=None` |
| https://click.palletsprojects.com/en/stable/changes/ | Click changelog | 8.2.0 to 8.4.2 | primary: flag_value/default rework dates |
| https://github.com/tj/commander.js/blob/master/Readme.md | commander negatable options | current | primary: lone `--no-X` defaults true |
| https://github.com/apple/swift-argument-parser/blob/ac24dc6cafcc9cff9ec628df654bbae4123a84e4/Documentation/02%20Arguments%2C%20Options%2C%20and%20Flags.md | swift-argument-parser flags | pre-1.0 revision | primary: prefixedNo / prefixedEnableDisable, `default: nil` |
| https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/strongly-encouraged-development-guidelines?view=powershell-7.5 | PowerShell cmdlet guidelines | updated 2026-04-08 | primary: switch vs Nullable<bool> |
| https://chromium.googlesource.com/external/github.com/spf13/pflag/+show/master/README.md | pflag README | current | primary: bool `NoOptDefVal`, `-f=true` |
| https://github.com/spf13/cobra/blob/main/site/content/user_guide.md | Cobra user guide | current | negative result: no negation advice |
| https://github.com/astral-sh/uv/issues/3000 | uv env var cannot be switched off | 2024-04 | primary: why pairs are needed with env defaults |
| https://clig.dev/ | Command Line Interface Guidelines | current | secondary: `--no-color`, full-length flags, optional values |
| ../clijson-audit/ocx-argument-surface.md, grim-argument-surface.md, scripts-and-secondary-clis.md; /home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/tests/golden/cli.json | fleet audits and golden | 2026-12 | measured evidence (re-measured counts 46 / 12) |
