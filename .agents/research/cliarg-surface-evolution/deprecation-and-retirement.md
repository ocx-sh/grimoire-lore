---
title: "Argument surface evolution: deprecating and retiring commands, flags and env vars"
topic: "Argument surface evolution and deprecation (what breaks a command line; how to rename or retire a spelling without breaking scripts and agents)"
agent: research subagent (clijson program, cliarg-surface-evolution)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers: what counts as a breaking change to a CLI surface; the one deprecation mechanism; minimum window; retired-spelling
  exit code and message; a warnings-as-errors switch; hard-break-plus-ledger before 1.0; measured state of ocx (0.6.x line) and grim 0.17.2.
  Not covered: snapshot/diff machinery (FAM-GATE), JSON field deprecation (JDOC-EVO), help layout and typo suggestions (ux-cli).
---

# Argument surface evolution: deprecating and retiring spellings

## Table of contents
- [Summary](#summary)
- [Findings](#findings)
  - [1. What counts as a breaking change](#1-what-counts-as-a-breaking-change)
  - [2. Library mechanics: what each framework really does](#2-library-mechanics-what-each-framework-really-does)
  - [3. Policy windows in the wild](#3-policy-windows-in-the-wild)
  - [4. The warning problem: invisible in CI, fatal when promoted](#4-the-warning-problem-invisible-in-ci-fatal-when-promoted)
  - [5. Measured: ocx](#5-measured-ocx)
  - [6. Measured: grim 0.17.2](#6-measured-grim-0172)
  - [7. Decisions](#7-decisions)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary
- A surface change is breaking if any published script can observe it: command, flag (long or short), operand order, env var, default value, exit code, or value meaning. Removing, renaming, tightening validation and changing a default all count ([Azure CLI list](https://raw.githubusercontent.com/Azure/azure-cli/dev/doc/how_to_introduce_breaking_changes.md)).
- Adding a new spelling is not breaking; removing or re-meaning an old one is. A changed default is breaking even when no spelling changes (AWS CLI v2 changed pager, timestamp format and exit codes, all listed as breaking, [AWS](https://docs.aws.amazon.com/cli/latest/userguide/cliv2-migration-changes.html)).
- One mechanism for a rename: a hidden variant of the old spelling that still works, prints exactly one `warning:` line on stderr naming the replacement and the removal version, never on stdout.
- Library flags do not give that line for free: cobra/pflag print a message without a removal version, clap has no per-arg deprecation (aliases are silent), argparse 3.13+ prints a bare warning and keeps the item in help, oclif and click need explicit options.
- Minimum window: 2 releases AND 90 days for 0.x tools; 2 releases AND 12 months after 1.0 (Kubernetes rule 5a for user-facing CLIs is 12 months or 2 releases, whichever longer).
- A deprecation must name its replacement, and the replacement must be at least as stable (Kubernetes rule 5c).
- A retired spelling is not deleted silently: it fails with `error: <old> was removed in <ver>; use <new>`, exit 64 for argv spellings, exit 78 for env or config spellings, stdout empty.
- Never let a retired env var be silently ignored: grim ignores `GRIM_ALLOW_HOOKS` with exit 0 and no message (measured); ocx exits 78 with a tombstone (measured). The silent form changes behaviour without telling anyone.
- Warnings are invisible in CI unless promotable: Cargo issue 13629 says "people hardly noticed Cargo warnings" because they could not be denied. Ship a promote switch: `<TOOL>_DEPRECATIONS=deny`.
- Under `deny`, a deprecated spelling behaves exactly like a retired one (same message, same exit), so CI can rehearse the removal.
- A hard break with a ledger entry is acceptable before 1.0 only if: spelling released in 0.x only, the repo sweep finds zero uses in own docs/CI/installers, a tombstone with replacement stays for 2 releases, and the break is recorded machine-readably.
- ocx currently fails the tombstone condition for 3 removed commands: `ocx run`, `ocx package info`, `ocx package describe` exit 64 with a generic unknown-subcommand message and no replacement (measured).
- `RenamedFlag`/`RenamedCommand`, specified in ocx AGENTS.md:25, have no definition anywhere in the tree; the window machinery is documentation only (measured).
- Hiding is not deprecating: `MarkHidden`/`hide=true` removes the spelling from help but does not tell the caller anything; use it only after the warning has run its window.
- Docs and `--help` for a deprecated spelling must carry the marker in-band (uv: `(Deprecated: use --index instead)`), because agents read help, not changelogs.

## Findings

### 1. What counts as a breaking change
Azure CLI's own list of breaking changes, written for a CLI team: "Modifying the names of parameters/commands", "Modifying the input logic of parameters", "Modifying the format or properties of result output", "Modifying the current behavior model", "Adding additional verification that changes CLI behavior" ([Azure how-to](https://raw.githubusercontent.com/Azure/azure-cli/dev/doc/how_to_introduce_breaking_changes.md)). Kubernetes: "CLI elements are effectively part of the API to the system" ([k8s](https://kubernetes.io/docs/reference/using-api/deprecation-policy/)). AWS CLI v2 shows the hard cases: default pager on, timestamps standardised to ISO 8601, binary params as base64, empty CloudFormation changeset now exits 0, exit codes 252/253/254 added, hidden aliases like `s-3-bucket` dropped, `ecr get-login` removed for `get-login-password` ([AWS](https://docs.aws.amazon.com/cli/latest/userguide/cliv2-migration-changes.html)). Each had an opt-back switch (`--cli-binary-format`, `cli_timestamp_format`, `--fail-on-empty-changeset`), the general pattern for a changed default.

Surface inventory a reviewer must treat as API: command path, aliases, long and short flags, flag value grammar and enums, operand order, env var names and meanings, config keys, defaults, exit codes, stdout and stderr contents.

| Change | Breaking? |
|---|---|
| Add a flag, command, enum value | no (callers parsing enums may still break; see JDOC-EVO for JSON) |
| Remove or rename flag/command/env var | yes |
| Change a default, or make an optional flag required | yes |
| Add validation that rejects previously accepted input | yes (Azure list) |
| Reassign a short flag (`-i` from A to B) | yes, and silent: worst class |
| Change an exit code | yes |

### 2. Library mechanics: what each framework really does
Read from source or docs fetched 2026-12-11.

| Library | Deprecate | What the caller sees | Gap |
|---|---|---|---|
| cobra `Command.Deprecated` ([command.go](https://raw.githubusercontent.com/spf13/cobra/main/command.go)) | string field | `Command %q is deprecated, <msg>` via `c.Printf`, which writes to `OutOrStderr()` (stderr unless the program called `SetOut`) | message is free text; no removal version unless you write it; hidden from help automatically (`Deprecated != ""` makes `IsAvailableCommand` false) |
| pflag `MarkDeprecated(name, msg)` ([flag.go](https://raw.githubusercontent.com/spf13/pflag/master/flag.go), [pkg docs](https://pkg.go.dev/github.com/spf13/pflag#FlagSet.MarkDeprecated)) | per flag; empty message is an error | `Flag --x has been deprecated, <msg>`; flag hidden from help | printed on use, to `f.Output()`; no removal version; once per use |
| pflag `MarkShorthandDeprecated` | short only | `Flag shorthand -n has been deprecated, <msg>`; long keeps working | message "essential" per docs |
| pflag `MarkHidden` | hide | nothing printed; works silently | pure hide, no signal |
| Python argparse 3.13+ ([docs](https://docs.python.org/3/library/argparse.html)) | `add_argument(deprecated=True)`, `add_parser(name, deprecated=True)` | stderr `prog: warning: option '--legs' is deprecated` | no replacement name; **still listed in `--help`** (probed on Python 3.14.10: `--old OLD` and `{fly}` both shown) |
| Click 8.2 ([API](https://click.palletsprojects.com/en/stable/api/)) | `Command(deprecated=bool or str)` | "highlights its deprecation in --help"; 8.2 allows a custom message string | docs fetched did not state the stream or Option-level behaviour: verify by probe |
| oclif ([flags](https://oclif.io/docs/flags)) | `deprecated: true`, `deprecateAliases: true`, `aliases`, `charAliases` | warning when an alias is used (exact text not documented) | no removal version |
| clap 4.x ([Arg docs](https://docs.rs/clap/latest/clap/struct.Arg.html)) | none per arg; `Arg::alias` is "a hidden long flag", `visible_alias` visible | nothing: alias use is undetectable at parse time | needs its own hidden variant to warn; library-API deprecations sit behind the `deprecated` Cargo feature since 3.2.3 ([CHANGELOG](https://raw.githubusercontent.com/clap-rs/clap/master/CHANGELOG.md)) |
| Azure CLI `deprecate_info` ([authoring](https://github.com/Azure/azure-cli/blob/dev/doc/authoring_command_modules/authoring_commands.md)) | `redirect`, `hide`, `expiration` | `Option --resource-id has been deprecated and will be removed in version 2.1.0. Use --resource instead.` | the only one that carries all three facts: replacement, hide, removal version |

Correct (Azure shape, all three facts) vs incorrect (pflag default shape, no version):
```
warning: --resource-id is deprecated and will be removed in 2.1.0; use --resource      # ok
Flag --resource-id has been deprecated, use --resource                                  # no removal version, no "warning:" prefix
```
Click/cobra/argparse help behaviour differs (cobra hides, argparse lists, uv lists with a prefix), so help is not a reliable cross-tool channel. The stderr line is.

### 3. Policy windows in the wild
- Kubernetes rule 5a, user-facing CLI (kubectl) GA: "no less than 12 months or 2 releases (whichever is longer)"; beta 3 months or 1 release; alpha 0. Rule 5b admin-facing GA: 6 months or 1 release. Rule 5c: a CLI element cannot be deprecated in favour of a less stable one. Rule 6: "Deprecated CLI elements must emit warnings (optionally disable) when used." ([k8s policy](https://kubernetes.io/docs/reference/using-api/deprecation-policy/)).
- Azure CLI: breaking changes only in two bundled releases a year; every breaking change must be pre-announced at least 30 days earlier through a warning log while executing, plus an auto-generated upcoming-breaking-changes page ([Azure how-to](https://raw.githubusercontent.com/Azure/azure-cli/dev/doc/how_to_introduce_breaking_changes.md)). 30 days is a floor for a platform with a published bundle schedule, not a general window.
- uv (0.x, pre-1.0) keeps deprecated index flags listed with a description prefix: `uv run --extra-index-url`: "(Deprecated: use `--index` instead)", `--index-url`: "(Deprecated: use `--default-index` instead)", and the value `if-necessary-or-explicit` is a "Deprecated alias for `if-necessary`"; env vars such as `UV_INDEX_URL` still shown ([uv CLI reference](https://docs.astral.sh/uv/reference/cli/)). Page was truncated at ~100k of 727k characters: only 4 flag markers read; treat as a sample.
- Cargo: deprecations land as warnings, later hard errors on an edition boundary or independently; issue 13629 ("Next step for deprecations in Cargo", opened 2024-03-22, still open, `S-needs-design` added 2026-10-20) records the `--all` alias where runtime warnings were rejected "due to widespread use" ([cargo#13629](https://github.com/rust-lang/cargo/issues/13629)).
- Derived fleet window (decision, section 7): 0.x: 2 releases and 90 days; 1.x+: 12 months and 2 releases (K8s 5a). Where "whichever is longer" is the rule, use it, because a fast release cadence otherwise shortens the window to days.

### 4. The warning problem: invisible in CI, fatal when promoted
- Cargo #13629: "Unlike rustc and clippy lints, people hardly noticed Cargo warnings", because they could not be set to deny; the stated risk of promotion is that "CI automation might fail" ([cargo#13629](https://github.com/rust-lang/cargo/issues/13629)).
- Cargo now has `build.warnings = "deny"` / `CARGO_BUILD_WARNINGS=deny` (levels `warn` default, `allow`, `deny`; "MSRV: Respected as of 1.97") but it only covers lints, not CLI deprecations ([Cargo config](https://doc.rust-lang.org/cargo/reference/config.html)).
- Ed Page's Cargo vision (2026-08-06): clap's deprecations sit "behind a `deprecated` feature flag" because "many people turn warnings into errors, including deprecations"; this "dramatically simplifies migration guides to 'enable a feature and do what it says'"; and Cargo should clarify signals "by not being so overly verbose" ([vision](https://epage.github.io/blog/2026/08/cargo-vision)). Lesson: a warning stream that is both unseen in CI and fatal under `-D warnings` needs an explicit, separate promote switch, not an overload of general warning levels.
- Kubernetes rule 6 says "optionally disable": a silence switch is expected too.

### 5. Measured: ocx
Binary: `target/debug/ocx` in `/home/mherwig/dev/ocx-sh/ocx` at HEAD `fae8ca750` (2026-12-10 era). Baseline `contract/baseline/cli.json` (RELEASE v0.6.8, last committed 2026-11-18), golden `crates/ocx_schema/tests/golden/cli.json` (modified 2026-12-10).

| Probe | Result |
|---|---|
| `jq '.root\|recurse(.commands[]?)'` command and arg ids, baseline vs golden | baseline 525 rows, golden 592. Commands removed: **`run`, `package describe`, `package info`**. Their args vanish with them (26 rows). 7 further arg ids vanished from surviving commands (`config push`/`package copy`/`package push` `deprecated_c`, `package create` `deprecated_l`, `package announce` and `package claim` `out`, `index catalog` `tags`): ids, not necessarily user spellings. 67 rows added (e.g. `export`, `import`, `index sign` flags). |
| Env table length | 125 in baseline, 154 in golden |
| `retired` array | baseline: 3 rows, all `status:"window"`, `removal:"0.7.0"` (`OCX_NO_COMPLETIONS`, `OCX_LOG`, `OCX_GLOBAL`). Golden: 2 rows, `status:"removed"` (`OCX_GLOBAL` row dropped). `deprecated` field: absent in both (jq `null`). |
| `grep -c '^\[\[break\]\]' crates/ocx_schema/contract/ledger.toml` | **78** entries; rules: 46 `doc`, 16 `semantic`, 7 `G10`, 5 `B02/B05`, others single. No entry matches `run`, `package info` or `package describe` (`grep 'run\|info\|describe'` returns 0 lines): the three command removals have no ledger entry in this file; the ledger gate result was not run. |
| `RenamedFlag` / `RenamedCommand` | named in AGENTS.md:25, `.claude/rules/subsystem-cli-commands.md:232` and artifacts; `crates/ocx_cli/src/command/deprecated.rs` does not exist; **zero hits in `crates/` and `test/`**. The spec text itself says the file "exists only while a window is open", so absence is consistent, but no type definition survives either, so the first window must write it from the plan. |
| `OCX_LOG=x ocx about` | stderr `error: OCX_LOG is no longer read; set OCX_LOG_LEVEL instead`, **exit 78**, stdout empty. Same for `OCX_NO_COMPLETIONS`. Good tombstone: names the replacement; lacks the removal version. |
| `ocx run` / `ocx package info` / `ocx package describe` | exit **64**. `run`: `error: unknown subcommand 'run'; if 'ocx-run' is an official OCX plugin, install it with ...`; `package info`: `error: unrecognized subcommand 'info'`. No replacement named. |
| `ocx --version` | `error: unexpected argument '--version' found`, exit 64 (version is a subcommand; covered by ux-cli, noted because agents will try it). |

Reading: the AGENTS.md policy ("Even interfaces break pre-1.0 ... no dual-form parsing, no warning schedule") plus the batched-window carve-out is sound, but the tombstone half is only implemented for env vars; removed commands fall into clap's generic error.

### 6. Measured: grim 0.17.2
Binary `/home/mherwig/dev/grimoire-rs/grimoire/target/release/grim` (reports `grim 0.17.2`, repo HEAD `f485aac7`, 2026-12-11). The `grim` on PATH is 0.16.0 and must not be used for these probes.

| Mechanism | Probe | Result |
|---|---|---|
| `publish --tag` hidden, erroring | `grim publish --tag x` | exit **64**, stderr `--tag was removed; use --version 'x' instead (a non-semver value is a movable channel tag, a semver value cascades)`. No `error:` prefix. Interpolates the caller's value. Best tombstone seen. |
| `config registry add --url` hidden, working | `--help` shows `--oci`/`--index` only; `grim config registry add foo --url localhost:5000` | parses, proceeds to workspace lookup (exit 79 without a grimoire.toml): works, **silent** (no warning, no removal version). A hidden alias without the warning is the clap default and the common mistake. |
| `--trust-hooks` visible, working | `grim install --help` | shows `[alias: --trust-hooks]` under the replacement flag; silent. |
| `hook allow` hidden, exiting 64 | `grim hook allow` | exit **64**, stderr ``grim hook allow` moved to `grim consent allow` ``. |
| Removed env `GRIM_ALLOW_HOOKS=1 grim --help` | exit **0**, stderr empty | **silently ignored**: contrast ocx's exit 78 for the same class. |

Four mechanisms, two exit-64 tombstones with different wording, two silent ones. The retired argv spelling exit code matches ocx's unknown-subcommand (64) but ocx's retired env exit (78) differs from grim's env behaviour (0).

### 7. Decisions
**D1 mechanism.** Hidden old spelling that works and prints exactly one stderr line: `warning: <old> is deprecated and will be removed in <X.Y.Z>; use <new>`. One line per invocation per old spelling (not per use in a loop). Never stdout. Implementation per library: clap needs a separate hidden variant or arg (alias cannot warn, [clap Arg docs](https://docs.rs/clap/latest/clap/struct.Arg.html)); cobra/pflag `MarkDeprecated` with the message `use <new>; removed in <X.Y.Z>` (then the prefix differs, see rule 4: accept pflag's built-in prefix only if the removal version is inside the message); argparse 3.13+ `deprecated=True` plus a custom `action` for the replacement name since the built-in line lacks it.

**D2 window.** 0.x: at least 2 minor releases and 90 days from the first release that warns. 1.x and later: at least 12 months and 2 releases, whichever is longer (K8s 5a). Removal release named when the window opens. One window per release pair so the sweep stays small (ocx AGENTS.md carve-out).

**D3 retired spelling.** `error: <old> was removed in <X.Y.Z>; use <new>` on stderr, nothing on stdout. Exit **64** for argv spellings (command, flag, value) and **78** for env/config spellings. This is the fleet's existing split (ocx env 78; ocx and grim argv 64) so adopting it breaks nothing; grim's silent env ignore is the outlier to fix. A spelling with no successor: `error: <old> was removed in <X.Y.Z>; no replacement (<one-line reason>)`.

**D4 warnings-as-errors.** Env `<TOOL>_DEPRECATIONS` with values `allow | warn | deny` (default `warn`), e.g. `OCX_DEPRECATIONS=deny`, `GRIM_DEPRECATIONS=deny`. Levels deliberately mirror Cargo's `build.warnings` (`allow/warn/deny`, [Cargo config](https://doc.rust-lang.org/cargo/reference/config.html)). Under `deny` a deprecated spelling is handled as retired (D3 message, exit 64/78). `allow` silences the line (K8s "optionally disable"). Env only; no flag (a flag is itself surface). If a tool already has a global `--warnings`, reuse it instead of adding a second.

**D5 hard break pre-1.0.** Acceptable if all hold: (a) spelling shipped only in 0.x releases; (b) repo sweep (docs, CI, installers, skills, examples) finds zero uses of the old spelling; (c) a tombstone per D3 stays for at least 2 releases; (d) the break is recorded machine-readably (ledger or `retired` list) and in the `!` commit subject; (e) no dual-form parsing. If (b) or (c) fails, use the window (D1/D2). ocx removal of `run`, `package info`, `package describe` fails (c) today.

## Normative guidance candidates

1. **Rule:** A renamed flag, command or value keeps working as a hidden variant during a window and emits one `warning: <old> is deprecated and will be removed in <X.Y.Z>; use <new>` line on stderr per invocation. **Rationale:** scripts keep running; humans and agents see what to change and by when. **Verify:** run old spelling; assert stderr matches the regex, stdout empty or identical to new spelling's stdout, exit code equal to new spelling's. **CHECK CLASS: deterministic.** Probe: binary run against a `deprecated` table. Algorithm: read the tool's published `deprecated` list (`cli.json`-style `{old,new,removal}`); for each row, run `<tool> <old...> --help` or the tool's own cheapest safe invocation with `<TOOL>_DEPRECATIONS=warn`; match `^warning: .+ is deprecated and will be removed in \d+\.\d+\.\d+; use .+$`; assert `stdout` has no `warning:`.

2. **Rule:** The warning names the replacement and the removal version; a message without both is a defect. **Rationale:** pflag/argparse default lines carry neither; the caller cannot act. **Verify:** grep the warning text. **CHECK CLASS: deterministic.** Probe: source parse. Algorithm: grep the codebase for `MarkDeprecated(`, `deprecated=True`, `Deprecated:` fields and `.hide(true)` with an adjacent comment; for each, extract the message literal and require the regexes `use ` and `\d+\.\d+` in it; flag `Deprecated: ""` or empty strings.

3. **Rule:** Every deprecated spelling is a row in one machine-readable list (`old`, `new`, `removal`, `status: window|removed`) published beside the command schema (`cli.json` `deprecated`/`retired` in ocx). **Rationale:** a spelling that is not a row cannot be swept or enforced (ocx AGENTS.md:25). **Verify:** hidden-alias scan equals the list. **CHECK CLASS: deterministic.** Probe: binary `--help` walk plus schema diff. Algorithm: walk every command's `--help` and the schema export; collect hidden args and aliases from the schema (`hidden:true`, `aliases`); every hidden item that is not documented as internal must appear in the `deprecated` list; fail on orphans (ocx has 8 hidden flags and 3 hidden commands, grim 7 hidden items: each must classify as internal or deprecated).

4. **Rule:** Minimum window is 2 releases and 90 days for 0.x, 2 releases and 12 months at 1.x+, whichever is longer; `removal` must be at least window-end. **Rationale:** K8s 5a; a fast cadence otherwise collapses the window. **Verify:** compute from the list and release tags. **CHECK CLASS: deterministic.** Probe: JSON sample validation plus `git tag`. Algorithm: for each `window` row find the tag date of the first release containing the warning (`git log -S'<old>' --tags`), count releases and days to `removal`; fail if under thresholds.

5. **Rule:** A retired spelling exits 64 (argv) or 78 (env/config) with `error: <old> was removed in <X.Y.Z>; use <new>` on stderr and nothing on stdout; it never falls through to the generic parser error and is never silently ignored. **Rationale:** a typo-like generic error gives no path; silent ignore changes behaviour unseen (grim `GRIM_ALLOW_HOOKS` exit 0). **Verify:** probe each `status:removed` row. **CHECK CLASS: deterministic.** Probe: binary run. Algorithm: for each retired row run old spelling (env row: `<NAME>=1 <tool> <cheap command>`); assert exit in {64 argv, 78 env}, stderr matches `^error: .+ was removed in .+; (use .+|no replacement.*)$`, stdout empty.

6. **Rule:** `<TOOL>_DEPRECATIONS=deny` makes every deprecated spelling behave as retired; `allow` silences the warning; default `warn`. **Rationale:** Cargo #13629 and Ed Page: warnings are unseen in CI and fatal when promoted; give an explicit switch. **Verify:** run a `window` row with `deny`. **CHECK CLASS: deterministic.** Probe: binary run. Algorithm: for each `window` row run with `<TOOL>_DEPRECATIONS=deny` and assert the rule-5 message/exit; with `allow` assert stderr empty and exit equals new spelling's.

7. **Rule:** Deprecation marker also appears in help of the old spelling when it is visible: description prefix `(Deprecated: use <new>)`; once hidden, the `deprecated` list is the only record. **Rationale:** agents read help (uv shows the prefix, [uv ref](https://docs.astral.sh/uv/reference/cli/)). **Verify:** grep `--help`. **CHECK CLASS: deterministic.** Probe: `--help` walk. Algorithm: for each visible row in `deprecated`, find the arg's help line in the command's `--help`; require `^\(Deprecated: use `. Rows with `hidden:true` skip.

8. **Rule:** No removal inside a window; no removal without a prior release carrying the warning, except under D5 (hard break pre-1.0, all five conditions). **Rationale:** K8s 5a; Azure pre-announce (30 days). **Verify:** the removing change must show a prior release with the old spelling's warning, or all D5 conditions. **CHECK CLASS: judgment.** Heuristic: "Window-or-tombstone test". Question: does a past release warn about this spelling, or does D5 (a)-(e) hold? A reviewer who cannot answer yes to one is blocking.

9. **Rule:** Replacement must be at least as stable as the deprecated element (no `--x` deprecated in favour of an experimental `--y`). **Rationale:** K8s 5c. **Verify:** replacement not marked experimental/unstable in help or schema. **CHECK CLASS: deterministic.** Probe: schema parse. Algorithm: for each `deprecated` row, look up `new` in the schema; fail if its help matches `experimental|unstable|alpha|beta` or its metadata flags it.

10. **Rule:** Changing a default, a short flag meaning, an exit code, or validation strictness is a breaking change and goes through the same ledger or window; reassigning a short flag to a different meaning needs a full window with the old short flag erroring before reuse. **Rationale:** these break silently (Azure list, AWS v2 pager/exit-code changes). **Verify:** schema diff. **CHECK CLASS: deterministic.** Probe: schema diff of baseline vs current `cli.json`. Algorithm: compare `args[].default`, `short`, `required`, `num_args`, `value.type`/enum members per command id; any change without a matching ledger or `deprecated` row fails. Short reuse: flag when a baseline `short` maps to a different `long` in current.

11. **Rule:** Each removal of a command or flag leaves a tombstone for 2 releases, and the first release after removal adds the retired row. **Rationale:** ocx's `run`, `package info`, `package describe` give a generic error (measured). **Verify:** probe the baseline-minus-golden set. **CHECK CLASS: deterministic.** Probe: schema diff plus binary. Algorithm: compute commands and flag spellings in baseline but not golden; run each; require rule-5 message; fail on `unknown subcommand`/`unexpected argument`.

12. **Rule:** A hidden alias with no warning is not deprecation; do not ship one for more than the same release. **Rationale:** grim `config registry add --url` is hidden and silent (measured); no signal, no end date. **Verify:** each hidden alias has a row (rule 3). **CHECK CLASS: deterministic.** Probe: static source parse. Algorithm: grep `alias *=|hide *= *true|visible_alias|MarkHidden|aliases=` in source; each hit must map to a `deprecated` row or carry `// internal:`.

13. **Rule:** A retired env var, config key or manifest field is rejected loudly, not ignored. **Rationale:** same as rule 5, class "silent behaviour change". **Verify:** probe. **CHECK CLASS: deterministic.** Algorithm: list retired env names from the schema; set each to `1` and run the cheapest command; assert exit 78 and the tombstone message.

14. **Rule:** Warning is emitted once per invocation per spelling and only on stderr; never inside machine output (`--format json` stdout stays valid). **Rationale:** rule 6 (K8s), agents parse stdout. **Verify:** pipe stdout through `jq`. **CHECK CLASS: deterministic.** Algorithm: run old spelling with `--format json`; `jq -e . <stdout`; count `warning:` lines in stderr equals 1.

15. **Rule:** Whether a rename qualifies for a window or a hard break is judged by reach: if only this repo can observe it, break; if a published artifact or someone's script can observe it, weigh and then record. **Rationale:** ocx AGENTS.md "practical test". **Verify:** reviewer reads the diff and the sweep. **CHECK CLASS: judgment.** Heuristic: "Who can observe it". Question: does any released artifact, doc snippet, installer line or skill use the old spelling?

## AI-agent angle
**When designing.**
- Adds a hidden clap `alias` and calls it deprecation. Catch: rule 12 grep (`alias =`, `hide = true`) vs `deprecated` list.
- Writes `MarkDeprecated("x", "use y")` and omits the removal version. Catch: rule 2 regex.
- Deletes a flag outright and writes no tombstone because "the changelog says so". Catch: rule 11 probe (baseline-minus-golden diff then run each).
- Reuses a freed short flag for a new meaning in the same release. Catch: rule 10 short-reuse diff.
- Prints the warning with `println!`/`print()` (stdout). Catch: rule 14 `jq -e .` on stdout.
- Documents the migration in prose only. Catch: rule 3 (row exists in the schema) — prose is not machine-visible.
- Ignores a removed env var instead of erroring (grim `GRIM_ALLOW_HOOKS`). Catch: rule 13.

**When calling.**
- Copies a flag from another tool or old docs (the model's training data lags: `--tag` for `publish`, `--url` for registry add). Catch: run with `<TOOL>_DEPRECATIONS=deny` in agent harnesses so a deprecated spelling fails fast with the replacement in the message.
- Treats a warning on stderr as noise and keeps the old spelling in generated scripts. Catch: the deny switch; also, agent instruction: on any `warning:` line, rewrite the command with the named replacement before continuing.
- Reads a hidden-then-removed command as a plugin or typo (ocx `run` message points to a plugin). Catch: tombstone with replacement (rule 11).
- Assumes `--version`/`-V` exists (ocx errors). Catch: `<tool> --help` first; covered by ux-cli.

## Contested / evolving
- **Window length.** K8s 12 months/2 releases (user-facing GA) vs Azure 30 days pre-announce inside a bundled twice-yearly release vs Cargo "edition" boundaries. Depends on cadence and user base: a tool with a published bundle schedule can use 30 days, a fast-moving 0.x tool cannot. Trend: longer windows plus machine-readable notices (Azure upcoming-breaking-changes page, uv `(Deprecated: ...)` markers). As of 2026-12.
- **Warn at runtime or only in docs.** Cargo rejected runtime warnings for `--all` because of "widespread use" ([cargo#13629](https://github.com/rust-lang/cargo/issues/13629)); K8s rule 6 and Azure require them. Resolved here by a promote/silence switch (D4). Cargo is still `S-needs-design` as of 2026-10-20.
- **Hidden vs visible deprecated spellings.** cobra/pflag hide on deprecation; uv and argparse keep them visible with a marker; AWS dropped hidden aliases entirely in v2 ("Hidden alias support removed"). Trend for agent-facing tools: keep visible with marker for one window (agents read help), hide after.
- **Feature-flag or env-driven deprecation promotion.** clap moved library deprecations behind a Cargo feature; Ed Page endorses it because many users `-D warnings`. For runtime CLI spellings there is no cross-tool name yet: `<TOOL>_DEPRECATIONS` is a proposal derived from Cargo's `build.warnings` levels, not an established convention.
- **argparse `deprecated=` and Click 8.2.** Both new (3.13, 8.2); behaviour for options in Click not verified from fetched docs; verify by probe before relying on it.
- **Hard break before 1.0.** ocx policy says yes; Kubernetes does not distinguish pre-1.0 (alpha rule 0 releases only for alpha). The condition set D5 is this document's synthesis, not a published standard.
- **Date caveats.** Cargo `build.warnings` is MSRV 1.97 and later; uv reference page is a snapshot of a moving 0.x CLI; grim and ocx measurements are at the HEADs named in sections 5 and 6.

## Sources
| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://kubernetes.io/docs/reference/using-api/deprecation-policy/ | Kubernetes deprecation policy, "Deprecating a flag or CLI" (rules 5a-5c, 6) | current (2026-12 fetch) | Only formal numeric CLI window plus stability and warning rules (primary) |
| https://github.com/rust-lang/cargo/issues/13629 | "Next step for deprecations in Cargo" | opened 2024-03-22, label change 2026-10-20 | Why warnings go unseen and the CI-risk of promoting them (primary) |
| https://epage.github.io/blog/2026/08/cargo-vision | Ed Page, "A vision for Cargo" | 2026-08-06 | Deprecation behind a feature, "many people turn warnings into errors" (primary) |
| https://doc.rust-lang.org/cargo/reference/config.html | Cargo config reference, `build.warnings` | MSRV 1.97+ | `allow/warn/deny` model for the promote switch (primary) |
| https://docs.python.org/3/library/argparse.html | argparse `deprecated` (3.13) | Python 3.13+ | Exact stderr format; verified by probe on 3.14.10 (primary) |
| https://click.palletsprojects.com/en/stable/api/ | Click API, `Command(deprecated=)` | Click 8.2+ | str-valued deprecation; Option-level text not read |
| https://oclif.io/docs/flags | oclif flag options `deprecated`, `deprecateAliases` | current | Alias-deprecation option names |
| https://raw.githubusercontent.com/spf13/cobra/main/command.go | cobra source, `Deprecated` field and `Printf` stream | main branch, fetched 2026-12-11 | Confirms stderr default and hide behaviour (primary) |
| https://raw.githubusercontent.com/spf13/pflag/master/flag.go | pflag source, `MarkDeprecated`, `MarkShorthandDeprecated` | master, 2026-12-11 | Exact warning strings (primary) |
| https://pkg.go.dev/github.com/spf13/pflag#FlagSet.MarkDeprecated | pflag docs | current | Hide-vs-deprecate semantics |
| https://docs.rs/clap/latest/clap/struct.Arg.html | clap `Arg::alias`/`visible_alias` | clap 4.x | Aliases are silent, no per-arg deprecation (primary) |
| https://raw.githubusercontent.com/clap-rs/clap/master/CHANGELOG.md | clap changelog, `deprecated` feature | 3.2.3 (2022-06-14) onward | When library deprecations went behind a feature |
| https://github.com/Azure/azure-cli/blob/dev/doc/authoring_command_modules/authoring_commands.md | Azure CLI `deprecate_info` (redirect, hide, expiration) | current | Only framework carrying replacement, hide and removal version (primary) |
| https://raw.githubusercontent.com/Azure/azure-cli/dev/doc/how_to_introduce_breaking_changes.md | Azure CLI breaking change process | current | 30-day pre-announce, bundled releases, breaking-change list (primary) |
| https://docs.astral.sh/uv/reference/cli/ | uv CLI reference | uv 0.x, 2026 | `(Deprecated: use X)` marker shape; page read only to ~100k of 727k characters |
| https://docs.aws.amazon.com/cli/latest/userguide/cliv2-migration-changes.html | AWS CLI v1 to v2 breaking changes | v2 era | Changed defaults, dropped hidden aliases, opt-back switches |
| `/home/mherwig/dev/ocx-sh/ocx` (AGENTS.md:25, `crates/ocx_schema/contract/{baseline,ledger.toml}`, golden `cli.json`) and `/home/mherwig/dev/grimoire-rs/grimoire` (grim 0.17.2 binary) | Local measured evidence | HEAD 2026-12-10 / 2026-12-11 | Probe results in sections 5 and 6 (primary, measured) |
