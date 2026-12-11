---
title: "Flag value grammar: the ARGS-VAL ruleset"
topic: "Flag value grammar - what value grammar every flag follows (switches and negation, optional, list, map, numeric, enum and instant values, -- and -), and which clap, argparse and commander settings enforce it by construction"
model: claude-opus-5-5
consolidates:
  - cliarg-value-grammar/booleans-and-negation.md
  - cliarg-value-grammar/typed-values-and-lists.md
  - cliarg-value-grammar/end-of-options-and-hyphen-values.md
  - cliarg-value-grammar/followup-end-of-options-and-maps.md
  - clijson-audit/ocx-argument-surface.md
  - clijson-audit/grim-argument-surface.md
  - clijson-audit/scripts-and-secondary-clis.md
  - clijson-topic-map.md (rows M001-M019, M110, M200; "Proposed artifact set")
  - clijson-heldout/cli-arguments.md (ARGS-VAL rows)
  - clijson-conflicts.md (G1, G2, X8, D2, D25, S18, S19, held-out CLI verdicts, MUST budget, "Instructions per topic" for ARGS-VAL)
date: 2026-12-11
revised: 2026-12-11
---

# Flag value grammar: the ARGS-VAL ruleset

**Scope (G1).** Every rule binds family tools: the fleet, plus an adopter that opts in through `vocabulary.toml`. A foreign tool audited with the same checks gets INFO lines, never findings. A surface whose grammar a third-party spec defines is exempt as a whole through one registry line naming the spec, never flag by flag.

Citation tags used below: **[BN]** [booleans-and-negation](cliarg-value-grammar/booleans-and-negation.md), **[TV]** [typed-values-and-lists](cliarg-value-grammar/typed-values-and-lists.md), **[EO]** [end-of-options-and-hyphen-values](cliarg-value-grammar/end-of-options-and-hyphen-values.md), **[FU]** [followup-end-of-options-and-maps](cliarg-value-grammar/followup-end-of-options-and-maps.md), **[OA]** [ocx audit](clijson-audit/ocx-argument-surface.md), **[GA]** [grim audit](clijson-audit/grim-argument-surface.md), **[SC]** [scripts and secondary CLIs audit](clijson-audit/scripts-and-secondary-clis.md), **[TM]** [topic map](clijson-topic-map.md), **[HC]** [held-out CLI report](clijson-heldout/cli-arguments.md), **[CF]** [wave-2 conflicts](clijson-conflicts.md). Fleet versions: ocx 0.7.0 HEAD fae8ca750 (installed 0.6.8), grim 0.17.1-dev (installed 0.16.0), Python 3.14.10, clap 4.6.x. Wave-2 parser versions [FU F1]: Python 3.12.3, 3.13.18, 3.14.7, 3.15.2; click 8.5.1; commander 15.1.0 on Node 26.13.1; cobra 1.10.2 / pflag 1.0.9; swift-argument-parser 1.8.2; git 2.43.0. Every fleet fact below carries the version its sub-artifact probed.

**Usage code.** Wherever a rule says a value is rejected, the exit is **the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05)** (G2). No row hardcodes 64.

## Verdict

1. **A flag occurrence consumes exactly one argv element, or none.** Switches take no value. An optional value attaches with `=` only. No flag is greedy. A valued flag never takes `--` (ARGS-VAL-29) or a declared flag (ARGS-VAL-23) as its value. This principle removes the silent mis-parses measured in the fleet and outside it: grim's `--compression sk <REF>` swallowing an operand, `--no-links true` turning `true` into a file path, argparse `nargs="+"` on flags, npm `ls --depth --json` printing a tree instead of JSON, and click, commander and cobra returning `opt="--"` [TV §2, BN §7, SC, HC W4, FU F2].
2. **The parser enforces the grammar wherever it can.** clap gets most rules free (`SetTrue`, `require_equals`, the self-conflict default, no prefix inference, `last`, `--` never a value). argparse needs `allow_abbrev=False` (UX-CLI-11), `BooleanOptionalAction` and `action="extend"`; PY-CLI-06 already bans `type=bool`. argparse and commander cannot express an attached-only optional value, so they **must not declare optional values at all**. click, commander, cobra and parseArgs non-strict accept `--` as a value by default, so a family tool on those parsers needs an explicit guard (ARGS-VAL-29).
3. **One negation spelling: `--no-<positive>`, always a switch.** Pair members are last-wins in both orders. A lone `--no-X` is allowed only as an off-switch for always-on behaviour, from an allowlist. Set and update commands get a tri-state pair. Two booleans with an invalid combination become one enum (the "third-state test") [BN].
4. **One list grammar and one map grammar.** Every list flag repeats. Flags whose values are identifiers also split on `,`. Comma-bearing domains (globs, paths, URLs, text, commands, `KEY=VALUE`) repeat only. A map flag takes one `KEY=VALUE` per occurrence, splits on the first `=` (9 of 9 surveyed map surfaces agree), keeps the value a raw string with no type inference and no `@file` magic, and is last-wins per key [TV §4-5, FU F11-F20].
5. **A repeated scalar is a usage error**, which is the clap default. This decision **rejects [BN] N4** ("accept `--force --force` via `args_override_self(true)`"), because that setting is command-wide and would silently make every scalar last-wins. Maps are the one exception: a repeated key merges by key, last wins (ARGS-VAL-30). The map duplicate-key question is **settled**: last-wins is pinned, because ocx `--env` ships it and 7 of 9 surveyed tools do the same [FU F11, F13]. An identity map (labels, annotations) may reject duplicates instead, marked in help.
6. **Durations carry the unit in the value (`30s`), never in the flag name.** The grammar is pinned to `^[0-9]+(ms|s|m|h|d)$`. This **overrides** the scripts audit's "unit suffix in names is a pattern worth encoding" [SC] and the JDOC-NAME draft's `--timeout-seconds 30` alternative. Two accepted grammars force an agent to read the flag name to know whether `30` is legal. JSON documents still carry the normalised integer (`pause_seconds`): that is JDOC-NAME-15's decision. An instant flag (`--since`, `--until`) takes RFC 3339 or a duration read as "ago", and an invalid filter value is a usage error, never an empty success (ARGS-VAL-33) [HC NC1].
7. **Enum values are exact and lowercase, with one separator per tool.** A CLI value and the JSON enum value it maps to differ at most by `-` against `_` (X8). This **replaces** wave 1's coupling of the CLI separator to the tool's JSON spelling: JSON enums are snake_case family-wide (JDOC-NAME-01), so grim's JSON enums migrate to snake while its CLI stays kebab without a CLI break. Wave 1's rejection of [TV] FV-8's fleet-wide kebab stands: it would fail all 39 of ocx's snake choice flags [OA M4].
8. **`--` is honoured everywhere. A passthrough command makes `--` mandatory (clap `last = true`), shows it in the Usage line, and forwards argv without the leading `--`.** This sides with clap and ocx `exec` against git, npm and docker's optional `--`, because agents cannot see parser state [EO]. npm `run x --foo` losing `--foo` with exit 0 is the measured cost [HC W3]. Outside passthrough, options are accepted on either side of operands (ARGS-VAL-34), because the mandatory `--` covers passthrough commands only [HC NC3].
9. **Only the attached form `--flag=-value` is portable.** All 8 measured parsers accept it. The spaced form `--flag -value` splits 4 to 4, so callers and generated examples use the attached form for any value that can begin with `-` (ARGS-VAL-28) [FU F2]. Prefix abbreviation is UX-CLI-11's rule, not this ruleset's (S19). A value from a caller never reaches a spawned child as an option (CWE-88).
10. **Usage exit code: the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05).** G2 settles wave 1's open question. [BN] N2 and [TV] FV-1 disagreed only on the number.

**Documented gaps** (research established that no answer exists yet; each rule below states what it can and cannot verify):
- **Swift passthrough.** swift-argument-parser 1.8.2 keeps `--` in `captureForPassthrough` and `allUnrecognized`, and its authors call `postTerminator` "surprising" and prefer `remaining`, which does not make `--` mandatory. No measured Swift strategy satisfies ARGS-VAL-22 cleanly [FU F8, Contested]. A Swift tool documents its choice in its exemption row until one is measured.
- **cobra cannot report `--` after `SetInterspersed(false)`.** `ArgsLenAtDash()` returns -1 once `--` follows the first operand [FU F7]. A cobra passthrough command cannot prove ARGS-VAL-22's "mandatory" clause from the library. Node `parseArgs` with `tokens:true` can (`option-terminator` token) [FU F6].
- **git `--end-of-options` coverage.** The notation arrived in git 2.24.0 (RelNotes). Its release date and the list of honouring subcommands beyond `rev-parse` and `log` are UNVERIFIED [FU F10]. ARGS-VAL-26 therefore falls back to rejecting a leading `-`.
- **grim has no map flag and no echo path.** ARGS-VAL-30 to 32 are n/a for grim, from a source grep only (UNVERIFIED) [FU F21].
- **Argv secrecy.** ARGS-VAL-32 routes secrets to a file because argv is visible to other local users. No primary source was read for that OS fact (UNVERIFIED) [FU F22].

## The ruleset

Severity: MUST / SHOULD / CONSIDER. **Pinned** means a house default an adopter may override once, with a cited decision in the FAM-GATE-05 exemption file. Check: **DET** means a probe decides (P1 to P4 in the next section). **JUDGE** means a named reading heuristic. A **retired** row keeps its number so the number is never reused. A **pointer** row is not a rule.

Counts: 34 rows. 9 MUST, 21 SHOULD, 1 CONSIDER, 2 retired, 1 pointer. Of the 31 rules: 25 DET, 2 JUDGE, 4 DET with a JUDGE part.

### Switches and negation

| ID | Rule | Rationale (failure prevented) | Verification | Check | Sev |
|---|---|---|---|---|---|
| ARGS-VAL-01 | Declare every boolean as a value-less switch (clap `SetTrue`; argparse `store_true` or `BooleanOptionalAction`, with `type=bool` banned by PY-CLI-06; commander `--x`/`--no-x`), so that `--x=true` and `--x=false` fail with the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05). `<cmd> --x false` on a command with no operand slot exits in the usage class. On a command with an operand slot it either does the same, or names `false` as an operand on stderr and exits non-zero; skipping `false` silently, or with only a warning at exit 0, is a finding. Help never renders a switch as `[=true\|false]`. | `--force=false` read as true (pflag, argparse `type=bool`). A bare `true` becomes an operand: `channels_check.py --no-links true` fails with ENOENT on `'true'` [BN §7]; git `status --short true` exits 0 with empty output because `true` became a pathspec [HC W5]. cobra/pflag accept `--x=false` by design and read `--x false` as on plus operand `false` [FU F7]. Held-out 2: `mdl --json true m.md` skips `true` without a word, and ruff warns and exits 0, so a probe limited to commands with no operand slot never ran where the defect lives. | `--sw=false` and `--sw=true` probe over every switch; `--sw false` on every command (P1 row 01); no `num_args(0..=1)` on a `bool` field. PY-CLI-06's grep covers `type=bool`. | DET P1, P2, P3 | MUST |
| ARGS-VAL-02 | Make both members of a `--X`/`--no-X` pair last-wins in either order, never a conflict error: clap `overrides_with` in both directions, argparse `BooleanOptionalAction` or a shared `dest`, commander declaring both. | Wrapper scripts append `--no-X` to override. Without `overrides_with`, clap sets both and the outcome depends on code order [BN N3]. git and npm comply [HC g03, n31]. | probe `--X --no-X` and `--no-X --X`; static check for mutual `overrides_with`. Proves parse only: the winning side is unobserved (Open questions). | DET P1, P2 | SHOULD |
| ARGS-VAL-03 | Spell negation only as `--no-<positive>`, where the positive names the feature. Never use `--disable-`, `--without-`, `--skip-`, `--enable/--disable` or `--no-skip-`. Use `--clear-X` only to empty a list or map flag, and declare it to conflict with `--X`. A flag named `--no-<x>` is a switch. It never takes a value. | Agents guess between vocabularies. grim has 3 negation styles (`--no-X`, `--clear-X`, `--remove`) [GA 4.5]. pip `--no-binary <format_control>` is a valued `--no-` flag that an agent reads as a switch [HC NC6]. | name regex over the surface dump; a `no-*` long flag that takes a value | DET P2 | SHOULD, pinned |
| ARGS-VAL-04 | Give every `--no-X` a `--X` on the same command, unless the flag is an off-switch for always-on behaviour that no config or env var can turn off, listed in `orphans.allow`. | A behaviour switched on by config or env with no CLI way back (uv #3000). Orphans that are no-ops get added "for symmetry". | dump diff against the allowlist | DET P2 | SHOULD, pinned (allowlist) |
| ARGS-VAL-05 | Give sibling commands that write the same field the same pair set. | grim `config registry add --no-insecure` exits 64 while `set` accepts it (0.16.0) [BN §5]. Callers copy flags between siblings. | map from flag to commands, diffed within each parent group | DET P2 | SHOULD |
| ARGS-VAL-06 | On set, update and edit commands, make a boolean a tri-state pair in which absent means "unchanged": clap `Option<bool>` folded from the pair, argparse `BooleanOptionalAction, default=None`. Declare no `default_value` on either member. | A plain `bool` cannot say "leave it alone" (PowerShell `Nullable<bool>` guideline). | field type of the pair on commands whose name matches `set\|update\|edit\|config` | DET P2 | SHOULD |
| ARGS-VAL-07 | Apply the **third-state test**: write the 2^n table for related switches. If any combination is invalid, or the switches encode 3 or more modes, replace them with one `--<noun> a\|b\|c` enum. | indexbot `--no-arm` plus `--arm-only` encode 3 modes, and the fourth combination is meaningless [BN §6]. No foreign tool follows this; it is a house row [HC FP, CF]. | Reviewer asks: "Can a caller pass two of these and get an error from us?" Machine hint: switch pairs joined by `conflicts_with` or `requires`. | JUDGE (hint P2) | SHOULD, pinned |
| ARGS-VAL-08 | State the default side of every pair exactly once with a `(default)` marker: for a pair rendered as one row (`--[no-]x`), that row states the default once; for two rows, exactly one of them does. Tri-state pairs say `(default: unchanged)`. | No clap schema carries a switch default (ocx golden: 0 switches default true). ocx 0.6.8 `--pull`/`--no-pull` states neither default [BN §4]. git renders a pair as one row, so "one member's help" had no referent [HC U1]. | help regex `\(default[: )]\|\[default:` per pair | DET P1 | SHOULD, pinned (marker) |
| ARGS-VAL-09 | retired: dropped as model common knowledge. "Never mark a switch `required`" is framework-level common sense, and no audit measured it [CF section 5]. | n/a | n/a | n/a | retired |

### Optional values

| ID | Rule | Rationale | Verification | Check | Sev |
|---|---|---|---|---|---|
| ARGS-VAL-10 | Attach an optional value with `=` only. clap: `num_args(0..=1)` + `require_equals(true)` + `default_missing_value`. argparse (`nargs="?"` on a flag) and commander (`--x [v]`) cannot enforce this, so they must not declare optional values. Existing flags that ship a space-separated optional value pass only through a FAM-GATE-05 exemption row. | POSIX guideline 7. clap derive `Option<Option<T>>` swallows the next operand. grim 0.17.1: `export plugin --project <REF>` took the reference as a path and exited 79; `release --compression sk <REF>` exited 64 [TV §2]. npm `ls --depth --json` took `--json` as the depth and printed a human tree, exit 0 [HC W4]. cargo `-p [<SPEC>]` is the documented space form, so it needs the exemption path, not a rule change [HC FP2]. | grep plus attribute parse; help renders `--x [<V>]`, not `--x[=<V>]`; golden `jq` | DET P1, P3 | MUST |
| ARGS-VAL-11 | Give a new flag either a value or no value. When a bare form is tempting, use a value word (`--compression=none\|gzip`) or two flags. An existing optional-value flag's help begins "A bare `--x` means ...". | clig.dev: "allow a special word like 'none'". This removes the mis-parse class instead of guarding it. | **bare-form test**: "Is `--x` followed by any operand always meant as x-with-default?" If not, reject. Probe hint for an existing free-text optional flag: run `--x=false`; storing the word as text is a finding (held-out 2: ruff 0.17.5 `--add-noqa=false` wrote `# noqa: F401 false` into the source). | JUDGE | SHOULD, pinned |

### Lists, maps and repeats

| ID | Rule | Rationale | Verification | Check | Sev |
|---|---|---|---|---|---|
| ARGS-VAL-12 | Make each flag occurrence consume exactly one argv element, except a fixed arity N>1 whose help line names every element, in any framework (argparse `nargs=2` with a tuple `metavar`; jq `--arg name value`). Forbidden: `num_args(1..)` on a flag, argparse `nargs="+"\|"*"` on an option, commander `<v...>`, oclif `multiple` without `multipleNonGreedy`. A list that can reach thousands of items (file names from `git diff` or `find`) is read from `--<noun>-from <PATH\|->`, one item per line, never from a variadic flag. | A greedy flag swallows the following operand (clap "continue parsing values until another valid argument"; commander variadic). The scripts carry 7 such flags [SC]. aws shorthand lists are the greedy counter-example [FU F19]. jq's named fixed pairs are not greedy [HC FP3]. Held-out 2: markdownlint-cli 0.50.1 `--disable <rules...>` ate `m.md` and printed usage at exit 0; pre-commit 4.7.0 `--files [FILES ...]` makes a terminator the only way to reach the hook operand. Their reason (thousands of files) is met by the `-from` route, so it is not an exception. | grep and AST | DET P3 | MUST |
| ARGS-VAL-13 | Make every list flag repeatable. When no legal value contains `,`, also split on `,`: clap `Vec<T>` + `value_delimiter = ','`, argparse `action="extend"` + a splitting `type`, commander a collecting `argParser`. Never declare a scalar `String` and split it in the command body. Help states `repeatable` and, when split, `comma-separated`. | One family grammar replaces 3 per tool (ocx 14 / 27 / 1; grim 3; scripts 34 / 6-8 / 7) [TV §4]. Repeating always works, so an agent that repeats is never wrong. | `Vec` fields without a delimiter or a waiver; `Option<String>` whose help says comma-separated | DET P3 | SHOULD, pinned |
| ARGS-VAL-14 | Never comma-split a flag whose domain can contain a comma: globs, regexes, paths, URLs, free text, commands and `KEY=VALUE` entries. These flags repeat only, and help says "commas are literal". `KEY=VALUE` flags never split on `,` and never offer a backslash escape; a tool that needs comma-separated pairs gets a file or a JSON-valued twin. | A delimiter corrupts `src/{a,b}/**` without an error. gcloud (`^DELIM^`) and Helm (`\,`) had to invent escape syntaxes [TV §4]. helm `--set a=x,y` fails loudly; pflag `StringToString` keeps `a=x,y` literal but splits `a=1,b=2` into two keys, depending on the count of `=` [FU F14, F20]. | **comma-in-domain**: write one realistic legal value that contains a comma. Grep backstop on field names. | JUDGE + DET P3 | MUST |
| ARGS-VAL-15 | Take a map flag as one `KEY=VALUE` per occurrence. Split on the first `=` (`split_once('=')`, `partition('=')`). The key follows the tool's key grammar and is validated at parse time: an empty key or a key containing a space is a usage error naming the flag. A missing `=` is a usage error naming the flag, unless help documents a bare `NAME` pass-through (ARGS-VAL-32). `KEY=` sets the empty string, distinct from unset. The value is a raw string (ARGS-VAL-31, 32). Help states the duplicate-key policy (ARGS-VAL-30). | Values contain `=` and `,`. 9 of 9 surveyed map surfaces split on the first `=`; none on the last [FU F11-F20]. docker accepts `-e 'A B=1'` and creates the variable `A B` [FU F12]. ocx `--env` already meets this text: `FOO=a=b`, `,` and `:` literal, `OCX_*` reserved, bad names exit 64 [FU F11]. | parser unit test `a=b=c` gives `("a","b=c")`; grep the parser body for `split_once`; P1 key-grammar echo probe | DET P1, P3 | SHOULD |
| ARGS-VAL-16 | Reject a repeated non-list valued flag (`--limit 1 --limit 2`) with the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05). clap: keep `ArgAction::Set` and never `args_override_self(true)`. argparse: a shared `Action` that errors when `dest` is already set. This applies to scalar flags only; a map flag's repeat merges by key (ARGS-VAL-30). | Last-wins hides a wrapper that prepends a default. ocx and grim already reject it; argparse silently keeps the last value [TV §6]. jq is first-wins for `--arg` and last-wins for `--indent` in one binary [HC W13]. No foreign tool but cargo follows this; it is a house row. | double-occurrence probe; grep `args_override_self` | DET P1, P3 | SHOULD, pinned |
| ARGS-VAL-30 | Within one map flag, let a later occurrence of a key replace the earlier one, and say so in help ("a later `--f` for the same key wins"). A map whose duplicate is almost surely a typo (an identity map: labels or annotations that identify a record) may reject duplicates instead, marked in help as `duplicate keys are an error`. | Wrapper layering needs override-by-appending. ocx `--env` ships last-wins and says so; docker, helm and cargo scalars, and pflag do the same. gh errors, the minority [FU F11-F20]. An agent that appends an override is never wrong under last-wins. | echo probe `--f K=1 --f K=2`; help text near the flag | DET P1 | SHOULD, pinned (last-wins) |
| ARGS-VAL-31 | Keep `KEY=VALUE` values raw strings. When a caller needs a number, boolean, null, list or object, offer a separate flag named for the type (`--set-json KEY=JSON`), never inference on the raw flag. A tool that already infers documents the inference table and ships the raw twin. A flag whose whole value domain is typed says so in its value name (`<KEY=TOML>`). | gh `-F n=007` sends `7`; helm `a=null` sends null while `a=1e3` stays a string [FU F14, F16]. Every tool that infers had to add a raw twin (`-f`, `--set-string`, `--form-string`, `--set-literal`). | echo probe with `K=true`, `L=007`, `M=null`. JUDGE fallback, the **type-flip test**: "Could this value be legal as text and silently change type?" | DET P1 + JUDGE | SHOULD |
| ARGS-VAL-32 | Put no magic in a map value: no `@file`, `<file`, `-` or escape language. Large, multi-line, secret or nested input goes through a separate `--<noun>-file PATH` (one `KEY=VALUE` per line, `#` comment lines only) or a JSON or TOML twin. Allow a bare `NAME` only where help says it copies the caller's value and adds nothing when unset (never the empty string). | `@` magic forced escape hatches in curl (`--form-string`) and gh (`-f`). docker `--label a` stores `""` while `-e a` skips: the bare-NAME ambiguity [FU F12, F16, F17]. Every surveyed tool ships a file twin [FU F22]. | probes `K=@/nonexistent/probe`, `K=-` and bare `KEY`. File twin, the **four-S test**: is the value spanning lines or bytes, secret, structured, or so many pairs (about 10, an UNVERIFIED threshold) that a reviewer cannot read the line? Any yes: the help example uses the file flag. | DET P1 + JUDGE | SHOULD |

### Typed values

| ID | Rule | Rationale | Verification | Check | Sev |
|---|---|---|---|---|---|
| ARGS-VAL-17 | Make enum values exact-match and lowercase, with one separator per tool. A CLI value and the JSON enum value it maps to differ at most by `-` against `_`. List the values in help and in the parse error. Never use `ignore_case`. Aliases only hidden and only for renames. A value containing a space is a finding, with no exemption path. | Case-insensitivity widens the accepted set beyond the documented one, and an agent then emits `JSON` to a stricter tool. grim `--log-level` is a free string beside 3 enum siblings [TM M017]. Coupling the CLI separator to the JSON spelling would force a CLI break when grim's JSON enums migrate to snake (X8). gh `--reason` accepts `not planned` [HC wording]. | value regex over the dump; uppercase probe; `rg ignore_case` | DET P1, P2, P4 | SHOULD, pinned (separator) |
| ARGS-VAL-18 | Take durations as `<DURATION>` = `^[0-9]+(ms\|s\|m\|h\|d)$`: unit required, no fraction, sign, space, `w`, `M` or `y`. Put no unit in the flag name. Parse with one shared parser per tool, also used for the env var and the config string. State bounds in help. Sizes use `^[0-9]+(B\|KiB\|MiB\|GiB)$` under the same name rule. | ocx has 3 duration grammars, and the scripts use unitless float `--timeout` beside `--budget-ms` and `--kill-after-s` [OA class 1, SC]. Azure: "DO NOT put units in argument names". No foreign tool follows this; it is a house row [HC FP, CF]. | name and value-name regex; parser unit test (`30` rejected, `1500ms` accepted, `1.5h` rejected) | DET P1, P3 | SHOULD, pinned |
| ARGS-VAL-19 | Parse every numeric flag with a typed, bounded parser (`value_parser!(u32).range(..)`, argparse `type=int` plus a range check). Document the meaning of `0`, and show the default for any bounded flag. | 82% of script flags are untyped strings [SC]. A bound without a default is a trap (sf-plugin `flag-min-max-default`). git `log --max-count=x` exits 0 empty; jq `--indent x` silently becomes 0 [HC W12]. | AST `type=` presence; help default regex `\(default[: )]\|\[default:` on bounded flags | DET P1, P3 | SHOULD |
| ARGS-VAL-20 | Give a list flag a singular value name (`<KIND>`). Maps use `<KEY=VALUE>` for raw values and `<KEY=JSON>` or `<KEY=TOML>` for a typed twin (ARGS-VAL-31). Durations use `<DURATION>`. One value name per flag across the family is FAM-VOC-12. | The value name is the only grammar hint in a help line. ocx has `GROUPS` x11; grim has `--plugin <PLUGINS>` [OA class 10, TV FV-11]. gh's `-F <key=value>` (typed) beside `-f <key=value>` (raw) shows why typed maps need their own name [FU AI angle]. | value-name table from the help walk | DET P1 | CONSIDER |
| ARGS-VAL-33 | Parse every filter, instant and pattern value before the query runs. An instant flag (`--since`, `--until`, `--before`, `--after`, `--expires`) accepts RFC 3339 (JDOC-NAME-12) or an ARGS-VAL-18 duration read as "ago", and nothing else. An invalid value exits with the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05) naming the flag. A valid filter that matches nothing exits 0 with an empty result (JDOC-SHAPE-12) and says so on stderr in plain mode. A selector that names members of a known set (rule codes, check names, hook ids) rejects an unknown member the same way. | git `log --since=banana` exits 0 with empty output, indistinguishable from "nothing found" [HC NC1]. An agent then reports "no commits" for a typo. Held-out 2: markdownlint-cli 0.50.1 `--enable NOSUCH` is accepted silently, so a typo disables nothing and enables nothing. | P1 probe: `--since=banana` gives the usage class with the flag named; `--since=2999-01-01T00:00:00Z` gives exit 0 and `items: []` | DET P1 | MUST, pinned (instant grammar) |

### Parser boundary

| ID | Rule | Rationale | Verification | Check | Sev |
|---|---|---|---|---|---|
| ARGS-VAL-21 | Make the first bare `--` end option parsing on every command that has an operand, and take every later token literally. The attached-form probe is ARGS-VAL-28's; a `--` taken as a flag value is ARGS-VAL-29's. | POSIX guideline 10 is the only portable way to pass a `-`-leading value. clap and argparse get it free; hand-rolled parsers and commander `allowUnknownOption` do not. All six held-out tools honour it [HC W14]. | probe `<cmd> -- -probe-value` | DET P1 | MUST |
| ARGS-VAL-22 | Make `--` mandatory on a passthrough command (forwarding argv to a child), and show it in Usage (`... -- <ARGV>...`) with one help example that passes a `-`-leading child flag. In clap, put `last = true` + `allow_hyphen_values = true` on the passthrough argument and `value_terminator = "--"` on a preceding variadic. Never use `trailing_var_arg` for new code. Where the parser keeps the `--` token in the captured list (argparse REMAINDER, commander `passThroughOptions`, click `allow_interspersed_args=False`, cobra `SetInterspersed(false)`, swift `captureForPassthrough`/`allUnrecognized`), the command removes exactly one leading `--` before forwarding. Never read `ArgsLenAtDash` in cobra `SetInterspersed(false)` mode: it is -1 after the first operand. | `allow_hyphen_values` without `last` makes `--` look optional, so wrapper and child flags mis-route. ocx `exec` complies; `package exec` does not [EO §7]. npm `run x --foo` drops `--foo` with exit 0 [HC W3]. Passthrough modes keep `--` while default modes drop it [FU F3-F8]. | attribute parse; Usage-line regex; probe without `--` must fail; echo-child probe | DET P1, P3 | MUST, pinned (mandatory) |
| ARGS-VAL-23 | Never let a value-taking flag consume a next argument that is a declared flag: `<cmd> --valued-flag --known-switch` is a usage error (clap default; getopt-style parsers must check). Grant hyphen-leading values per argument only: `allow_negative_numbers` for numerics, `allow_hyphen_values` only on the single passthrough argument. No command-wide leniency (commander `.allowUnknownOption()` or click `ignore_unknown_options` on a non-passthrough command, argparse `prefix_chars` changes). Exception: a flag whose documented purpose is to carry a value that may begin with `-` (a search pattern, a regex, a message) may take the next token whatever it is. Allow it on one flag per command, say so in help (`takes the next argument literally, even one starting with -`), and record it as a FAM-GATE-05 exemption row. | git `log --author --oneline` eats `--oneline` as the pattern and exits 0 empty; gh, jq, npm and pip do the same [HC U2, NC1]. ripgrep 14.1.1 `-e/--regexp` exists so that a pattern can start with `-` (held-out 2 FP1), which the exception covers. Command-wide leniency turns `--forma` into an operand without an error [EO rule 3, 7; FU F4, F5]. | P1 valued-then-switch probe; P3 counts per command | DET P1, P3 | SHOULD |
| ARGS-VAL-24 | pointer, not a rule: UX-CLI-11 owns this. Under argparse, set `allow_abbrev=False` on every `ArgumentParser(` and `add_parser(`; probe the shortest unique prefix of each long flag. | UX-CLI-11 already covers flags (S19). 0 of 58 check scripts set `allow_abbrev=False` [EO §7]; git `--shor` and pip `--outd` run [HC W7]. | findings report as UX-CLI-11 | DET P1, P3 (as UX-CLI-11) | pointer |
| ARGS-VAL-25 | retired: dropped as model common knowledge. "`-` means stdin, say so" is a POSIX convention that every model applies unprompted [CF section 5]. | n/a | n/a | n/a | retired |
| ARGS-VAL-26 | Before passing a caller-supplied value into a child's argv, do one of: put `--` (or git `--end-of-options` before a revision, which needs git ≥ 2.24.0; below that, reject a leading `-` instead) ahead of it, reject a leading `-` with the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05), or allowlist its shape (scheme, enum, leading alphanumeric). Use an argv array, never `sh -c`. Spawn git URLs with `-c protocol.ext.allow=never`. | CWE-88 and CVE-2022-30129 (`--upload-pack` through a URL). `^[\w-]+$` still admits `-x`. grim `git_cmd.rs` is the model [EO §2, §8]. git RelNotes 2.24.0 sources the notation [FU F10]. | screen spawn sites for non-literal args with no `"--"` ahead; confirm the value's origin | DET P3 + JUDGE | MUST |
| ARGS-VAL-27 | Pin `requires-python >= 3.13` when a command forwards argv after `--` through argparse, because 3.12 swallows a second `--` and fails on options interleaved between positional groups. Pin `>= 3.14` when negative-exponent numbers (`-1e3`) must parse as values. Never declare `nargs=argparse.REMAINDER` on a flag (changed in 3.15); a positional REMAINDER is stable across 3.12-3.15 but keeps `--` in the list. Prefer a positional `nargs='*'` behind a mandatory `--`. Catalog check scripts (FAM-GATE-23, Python 3.11 floor) avoid these features instead of raising `requires-python`. | Measured on 3.12.3, 3.13.18, 3.14.7 and 3.15.2: positional REMAINDER is identical on all four, which contradicts wave 1's "parses differently on 3.13, 3.14 and 3.15". The real breaks are 3.13 (`--` and interleaving), 3.14 (`-1e3`) and 3.15 (flag REMAINDER keeps `--`) [FU F3]. | grep for features against the PEP 723 or `pyproject` bound | DET P4 | SHOULD |
| ARGS-VAL-28 | When a value can begin with `-` (negative numbers, `-*` globs, child flags, option-like text), write it attached: `--flag=-5`, never `--flag -5`. Every valued flag accepts the attached form. Help examples and generated commands use the attached form for such values. | The spaced form is consumed by click, commander, cobra and parseArgs non-strict, and rejected by argparse (except negative lookalikes), clap, swift and parseArgs strict. The attached form worked in 8 of 8 parsers [FU F2]. gitcli recommends the stuck form for script input. | P1 attached-form probe; spaced-form acceptance is an INFO line | DET P1 | SHOULD |
| ARGS-VAL-29 | Treat `--` after a valued flag as the terminator, so the flag reports a missing value. A flag whose typed domain (integer, enum) rejects `--` in the usage class conforms; the finding is a string, path, pattern or free-text flag that accepts `--` and lets the run go on. Never configure a parser so that a valued flag takes `--` as its value; on click, commander, cobra and parseArgs `strict:false`, add a value parser that rejects `--`. | click, commander, cobra and parseArgs non-strict return `opt="--"` for `--opt -- cmd`, so a wrapper's `--opt "$EMPTY" -- cmd` silently loses its terminator and the child flag lands on the wrapper. clap, argparse, swift and parseArgs strict reject it [FU F2, F9]. | P1 probe `<cmd> --f -- <operand>`; parser unit test in Python and Node scaffolds | DET P1, P3 | MUST |
| ARGS-VAL-34 | Accept options before and after operands on every command, except after `--` and on a passthrough command (ARGS-VAL-22). Where the framework cannot, the Usage line shows the required order. | git `log f.txt -n 1` is fatal while `status f.txt --short` works [HC NC3]. argparse 3.12 fails on options interleaved between positional groups [FU F3]. Wave 1 dropped "options-before-operands" as subsumed by the mandatory `--`, which covers passthrough commands only. | P1 order-swap probe | DET P1 | SHOULD |

**Dropped as generic or out of scope:**
- [BN] N4 (repeat switch idempotent): conflicts with ARGS-VAL-16.
- [BN] N13 (env names): SEAM.
- [BN] N15 (short bundling in examples): M015 deferred.
- [EO] 11 (options-before-operands): still dropped. Held-out NC3 showed the mandatory `--` covers passthrough commands only, so ARGS-VAL-34 now asks every other command to accept both orders.
- [EO] 13 (clap pin): kept as a dated fact below.
- [EO] 14 (cross-tool passthrough Usage shape): merged into ARGS-VAL-22.
- [TV] FV-2: merged into ARGS-VAL-11.
- M001 (`--f v` and `--f=v` both accepted): clap and argparse do this by construction. Only the 11 hand-parsed scripts could fail it, and those are M203, deferred.
- ARGS-VAL-09 and ARGS-VAL-25: retired as model common knowledge [CF section 5].
- ARGS-VAL-24: now a pointer to UX-CLI-11 [CF S19, D25].
- The followup's MUST append to ARGS-VAL-21 ("every valued flag must accept the attached form"): not applied, because ARGS-VAL-28 owns it at SHOULD per the MUST budget.

**Dated parser facts the rules depend on** (re-check on upgrade):
- clap 4.0.0 (2022-09): `Set`/`SetTrue` conflict with themselves, and `default_missing_value` needs `num_args(0..=N)`.
- clap 4.5.30 (2025-02-24): allows the `SetTrue` + `num_args(0..=1)` hybrid, which ARGS-VAL-01 forbids.
- clap ≥ 4.5.57 is needed when `value_terminator` and `last` share a file. The source is an ocx source comment, and the upstream issue is unverified. ocx locks 4.6.7 and grim 4.6.10.
- clap 4.6.10 is the latest (2026-11-24); 5.0 is TBD. clap rejects `--opt --` (`a value is required`) and `--opt -5` (`unexpected argument`) [FU F9].
- argparse:
  - `allow_abbrev`: 3.5. Short grouping fixed: 3.8. `extend`: 3.8. `BooleanOptionalAction`: 3.9.
  - 3.12 to 3.13: 3.12 drops a second `--` when positionals are split across `--`, and rejects options interleaved between positional groups. 3.12.3 ignores `exit_on_error=False` for `unrecognized arguments` (raises `SystemExit`) [FU F3].
  - 3.14: scientific-notation negatives (`-1e3` accepted as a value; an error on 3.12.3 and 3.13.18), and `suggest_on_error` (default off).
  - 3.15: `suggest_on_error` defaults on; a **flag** with `nargs=REMAINDER` keeps `--` and what follows (measured on 3.15.2); positional REMAINDER is unchanged since 3.12; single-dash `BooleanOptionalAction`.
- click 8.5.1: `--opt --` sets `opt='--'` in every mode (undocumented, measured); `ignore_unknown_options` and `allow_interspersed_args=False` keep a later `--` [FU F4].
- commander 15.1.0: `--opt --` sets `opt='--'`; `passThroughOptions` keeps `--` and still errors on a first-token `-x` [FU F5]. The current README requires Node ≥ 22.12.
- cobra 1.10.2 / pflag 1.0.9: `ArgsLenAtDash()` is -1 after `SetInterspersed(false)`; `StringToString` splits by CSV only when the value holds two or more `=` [FU F7, F20].
- swift-argument-parser 1.8.2: `captureForPassthrough` and `allUnrecognized` keep `--`; `remaining` consumes the first one [FU F8].
- Node `util.parseArgs` (Node 26): strict mode rejects `--opt -val`; `tokens:true` reports an `option-terminator` token [FU F6].
- Click ≥ 8.3.3 when `default=True` and a boolean `flag_value` are combined.
- git `--end-of-options` arrived in 2.24.0 (RelNotes 2.24.0; release date UNVERIFIED). Measured on 2.43.0 with `rev-parse` and `log` [FU F10].
[BN §11, EO §5, TV §3, FU F1-F10]

## Deterministic checks

Every finding line has the form `<tool> <command path>: ARGS-VAL-NN: <fact>`. An example: `grim release: ARGS-VAL-10: --compression renders '--compression [<COMPRESSION>]' (space form accepted)`. A foreign tool's line starts `INFO` (G1). Planned home: `clijson-reference/checks/surface_dump.py` and `surface_lint.py` [TM proposed artifact set]. No rule in this topic needs a JSON sample lint, a schema lint or a schema diff, except the `items: []` read in ARGS-VAL-33.

**Shared caveat for every behavioural probe.** Decide "parse rejected" by the usage-class exit (the runtime's usage code, FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05) together with an empty stdout. The stderr pattern list only locates the flag or token that the rejection names: `unexpected (argument|value)`, `unrecognized arguments`, `ignored explicit argument`, `cannot be used multiple times`, `unknown option`, `invalid value`, `NoEquals`/`requires a value`, `unknown flag`, `unknown argument`, `no such option`, `does not take a value`, `takes no value`, `invalid argument`, `invalid choice`, `flag needs an argument`. A usage-class exit can still have a non-parse cause (ocx exits 64 for `no ocx.toml found` [BN §7]), so run in a scratch dir with a stub project file, `HOME`/`OCX_HOME` pointed there, `--offline` where it exists, and required operands stubbed with dummies.

**Echo path.** ARGS-VAL-15, 22 and 30 to 32 read the parsed value back. Use a command that shows it (ocx `exec -- /usr/bin/env`, a `--dry-run` or `--format json` echo). Without an echo path, the probe proves only "accepted or rejected" and prints `did-not-run: ARGS-VAL-NN (no echo path)` for the value assertion.

### P1: binary help walk and behavioural probes

Input: a binary, plus an optional normalised dump. Walk `<bin> <path> --help` recursively, using the per-framework help adapters of FAM-GATE-30; a help exit code is never a failure (FAM-GATE-28). Parse `Usage:` and each option row into (command, long, short, value name, rendered form, help text). Skip commands whose help is unavailable offline.

| Rule | Algorithm | Known false positives |
|---|---|---|
| 01 | For each switch: run `<cmd> --sw=true` and `--sw=false` with operands stubbed. Fail unless rejected (shared caveat). Then run `<cmd> --sw false`. On a command with no operand slot, fail unless rejected. On a command with an operand slot, fail when the exit is 0 or when stderr does not name `false`. Fail when help renders the switch as `[=true\|false]`. | Go/cobra tools accept `--x=false` by design: INFO under G1. |
| 02 | For each pair: run both orders. Fail on `cannot be used with`. The effect is not observable without a dry-run command, so this proves parse only. | Commands that cannot reach the parser offline. |
| 08 | For each pair, count `\(default[: )]\|\[default:`. A pair rendered as one row (`--[no-]x`) needs exactly 1 in that row. A pair rendered as two rows needs exactly 1 across both, or `unchanged`/`inherit` in both. | Prose that states the default in another sentence. |
| 10 | Fail any row matching `^\s+(-\w, )?--[a-z0-9-]+ \[<`. Compliant clap renders `--x[=<V>]`. Then probe `<cmd> --x <operand>` and fail if the operand was consumed (an `invalid value '<operand>'` error, or a later non-parse error). Rows with a FAM-GATE-05 exemption print `exempt:`. | A non-clap help formatter that prints `[=V]` differently. |
| 15 | For each map flag with an echo path, run `--f =x`, `--f 'A B=1'`, `--f 'K=a=b'`, `--f 'K=a,b'`, `--f 'K='`. Fail unless: the first two are rejected naming the flag; `K=a=b` echoes `a=b`; `K=a,b` echoes `a,b` with no second key; `K=` echoes the empty string, distinct from unset. | docker accepts `A B` (a real finding, INFO as foreign). |
| 16 | For each valued flag that is neither rendered `...` nor described `repeatable`, and is not a map flag: run `--f X --f X`. Fail unless rejected with `multiple times`. | Flags documented as overridable. |
| 17 | Uppercase the first possible value. Fail unless rejected and the error matches `possible values\|valid values\|choose from\|Must be one of`, or names at least two valid values. | Hidden aliases. |
| 18 | Fail on a flag name matching `-(ms\|s\|sec\|secs\|seconds\|min\|minutes\|h\|hours\|d\|days)$`, or a value name in `SECONDS\|SECS\|MS\|DAYS\|HOURS\|MINUTES`, unless it is on the exemption ledger. Probe `--f 30`: fail if accepted on a new `<DURATION>` flag. | `--width-px` and similar non-time units: restrict to the time-word set. |
| 19, 20 | Bounded numeric help (`between\|at most\|max\|0 to`) without `\(default[: )]\|\[default:`. Fail when a repeatable flag's value name ends in `S` (allowlist). The one-name-per-flag table is FAM-VOC-12's. | Value names like `ADDRESS`, `ARGS`. |
| 21 | For each command with an operand: run `<cmd> -- -probe-value`. Pass when the result or the error treats `-probe-value` as an operand (`does not exist`, `no hook with id`, `no match`, an enum value error). Fail when the error names it as an unknown option or flag, or the run acts on it as a flag. | none known |
| 22 | Classify a command as passthrough by an operand named `ARGV\|COMMAND\|CMD\|ARGS`, or by a manifest flag. Assert `\s--\s` before that slot in Usage. Probe `<cmd> <stub> prog --tool-flag` without `--`: it must be rejected and stderr must mention `--`. Echo-child probe: `<cmd> <stub> -- printf '[%s]' -x` must print exactly `[-x]` (a forwarded `--` fails or prints `[--]`). | A command that takes a command name as data, not passthrough (manifest it). |
| 23 | For each valued flag and one declared switch on the same command: run `<cmd> --valued-flag --known-switch`. Fail when the parse is accepted (the switch was eaten as the value). Rows with a literal-next-token exemption print `exempt:`. | The single passthrough argument. |
| 24 (pointer) | Report as UX-CLI-11. For each long flag, take its shortest unique prefix on that command and run it. Fail if accepted. Same for subcommands. | Declared aliases equal to the prefix. |
| 28 | For each valued flag with a free-text or numeric value: run `<cmd> --f=-probe-value`. Fail if the rejection names `-probe-value` as an unknown argument or option. An `invalid value` from an enum or typed parser is not a finding. On click, commander and cobra tools, also run `--f -probe-value` and print `INFO` when it is accepted. | Enum parsers. |
| 29 | For each valued flag: run `<cmd> --f -- <operand>`. Fail unless rejected and stderr matches `value is required\|expected one argument\|Missing value\|requires a value\|flag needs an argument`. On a typed flag (integer, enum), a usage-class rejection of `--` as an invalid value also passes. | The passthrough argument (ARGS-VAL-22, 23). |
| 30 | For each map flag with an echo path: run `--f K=1 --f K=2` and read `K`. Fail when the echo is not `2` and help does not say `duplicate keys are an error`. Without an echo path, fail when help near the flag lacks `later\|last\|overrides\|duplicate`. | Identity maps that error, marked in help. |
| 31 | Echo probe `--f K=true --f L=007 --f M=null`. Fail if `L` is not the string `007`, `K` not the string `true`, or `M` not the string `null`. | A flag whose value name declares a typed domain (`<KEY=TOML>`, `<KEY=JSON>`). |
| 32 | Run `--f K=@/nonexistent/probe` and `--f K=-` with stdin closed. Fail if stderr names the path (`no such file\|cannot open`) or stdin is read. Run `--f KEY` (no `=`): fail unless rejected naming the flag, or help matches `(copies\|passes\|inherits).*(caller\|environment\|host)` and the echo shows the value absent when unset and the caller's value when set. | none known |
| 33 | For each flag named `since\|until\|before\|after\|expires` or with value name `TIME\|DATE\|INSTANT\|WHEN`: run `--f=banana`. Fail unless rejected naming the flag. Then run `--since=2999-01-01T00:00:00Z` with `--format json`: fail unless exit 0 and `items: []`, and in plain mode stderr says nothing matched. For a regex-valued filter, run `--f='['` and expect a rejection. For a selector flag whose help lists or links a closed set (`--select`, `--enable`, `--disable`, `--hook`), run `--f=ZZNOSUCH` and expect a rejection naming the value. | A substring filter where every string is legal: no invalid value exists. |
| 34 | For each non-passthrough command with an operand and a switch: run `<cmd> <operand> --switch` and `<cmd> --switch <operand>`. Fail when the exits differ or one is rejected, unless Usage states the order. | Commands whose operand is free text that may legitimately begin `--` only after `--`. |

### P2: static surface lint (clap-exported JSON, `surface_dump.py` output, argparse introspection)

Input: one normalised dump per tool (ocx `crates/ocx_schema/tests/golden/cli.json` shape). Fleet caveat: ocx's exporter drops `overrides` for 10 pair members, so check rule 02 from source, not the golden [OA class 5].

| Rule | Algorithm | Known false positives |
|---|---|---|
| 01 | Fail if a switch has `num_args.max > 0`, or a boolean has a value type. | none known |
| 02 | For each `no-X` and `X` switch on one command: assert `X ∈ overrides(no-X)` and the reverse. | the exporter gap above |
| 03 | Fail any long switch matching `^(disable\|without\|skip\|enable\|dont\|not)-`, `^no-(skip\|disable\|without\|ignore\|omit)-`, or `^(clear\|remove\|reset\|unset)-` whose partner is a switch. A `clear-X` passes only if `X` is a list flag and `conflicts` contains it. Fail any `no-*` long flag that takes a value. | Verbs as commands (grim `rate --remove` is an action, not a negation): allowlist. |
| 04 | For each `no-X` with no `X` on the same command: fail unless the name is in `orphans.allow`. Baseline: ocx has 12 orphans with 5 names. | none |
| 05 | Group commands by parent. If any sibling has `no-X`, every sibling that has `X` must have `no-X`. | Pure create commands where `no-X` is the default: one-line allow entry. |
| 06 | On commands matching `set\|update\|edit\|config`: fail if a pair has a declared default. Source check: the field type is `bool` and not `Option<bool>`. | Config commands that are create-only. |
| 07 (hint) | List switch pairs joined by `conflicts_with` or `requires`. Each pair is a candidate for the reviewer, not a finding. | n/a |
| 17 | Every choice value must match `^[a-z0-9]+([-_][a-z0-9]+)*$`; a value with a space fails with no exemption path. Fail when one tool mixes `-` and `_`. Where a JSON schema names the mapped enum, fail when the CLI value with `-` replaced by `_` differs from the JSON value. | Borrowed external vocabularies (platform triples): one registry line (G1). |

### P3: source parse (Rust attribute bodies, Python `ast`, TypeScript grep)

Rust: balanced-parenthesis scan of each `#[arg(...)]`, `#[clap(...)]` or `Arg::new(..)...` body together with the field type. Python: walk `ast` over every `add_argument`, `ArgumentParser` and `add_parser` call. TypeScript: regex over `.option(` and `new Option(` strings.

| Rule | Algorithm | Known false positives |
|---|---|---|
| 01 | Rust: `bool` field with `num_args`. Python `type=bool` is reported under PY-CLI-06, not here. | none |
| 10 | Rust: a body with `num_args = 0..=1`, or an `Option<Option<` field, without `require_equals = true` is a finding. Python: an option with `nargs="?"`. TypeScript: `"--x [v]"`. Commands: `rg -n 'num_args *= *\(?0 *\.\.=? *1' -g '*.rs'`, `rg -n "add_argument\([\"']-[^)]*nargs=[\"']\?[\"']"`, `rg -n '\.option\("[^"]*\[[a-z]+\]'`. | A positional with `0..=1` (no `long`): restrict to `long` args. |
| 12 | Rust: `long` arg with `num_args = N..` where N ≥ 1. Python: option with `nargs` in `+`, `*`, or an int > 1 without a tuple `metavar`. TypeScript: `<v...>`. oclif: `multiple: true` without `multipleNonGreedy`. | A fixed arity whose help line names every element. |
| 13 | Rust: `Vec<T>` long field with neither `value_delimiter` nor a `// no-comma: <reason>` marker nor a value name in `GLOB\|REGEX\|PATH\|TEXT\|CMD\|URL\|KEY=VALUE`. `Option<String>` whose doc matches `comma[- ]separated`. Python: `action="append"` together with `.split(",")` on the same dest. | Domains decided by ARGS-VAL-14: the marker silences them. |
| 14 (backstop) | `value_delimiter` on a field or value name matching `glob\|pattern\|regex\|path\|url\|text\|title\|description\|message\|cmd\|command\|annotation\|label\|env\|KEY=`. | Fields named `path` holding identifiers. The reviewer confirms. |
| 15 | For `value_parser = f` on `KEY=VALUE` args: fail if `f`'s body lacks `split_once`/`partition`, or uses `split('=')` with an index. | Parsers delegated to a helper crate: follow one call level. |
| 16 | `args_override_self\(true\)` with no waiver comment. | none |
| 18 | Python: a flag named `timeout\|interval\|delay\|ttl\|expir\|pause\|wait\|budget\|margin\|age` with `type=int\|float` (requires a `*duration*` type function). Rust: a parser unit test must exist for the shared duration fn. | Counts named `--max-age-entries`. |
| 22 | Rust: every body with `allow_hyphen_values` must contain `last = true`, or carry a `file:line` allowlist entry. `trailing_var_arg` is a finding unless allowlisted (grim `consent.rs:51` hidden stub). Go: `ArgsLenAtDash` read in a command that calls `SetInterspersed(false)`. | none |
| 23 | More than one `allow_hyphen_values` per command. `allow_hyphen_values` on an int or float parser. TypeScript: `.allowUnknownOption(` without `.passThroughOptions()` in the same chain; `.passThroughOptions()` without `.enablePositionalOptions()` on a parent that has subcommands. Python click: `ignore_unknown_options` on a non-passthrough command. | none |
| 24 (pointer) | Report as UX-CLI-11. Python: every `ArgumentParser(`/`add_parser(` call needs keyword `allow_abbrev=False`; `add_parser` does not inherit it. Rust: `git grep -nE 'infer_long_args\|infer_subcommands'` must be empty. | Parsers built by a shared factory: follow the call. |
| 26 | Rust: `Command::new`/`.arg(s)` sites outside tests whose slice holds a non-literal with no `"--"`/`"--end-of-options"` earlier and no `starts_with('-')` within 15 lines above. Python: `subprocess.*` lists, same rule; `shell=True` is a finding. Each hit goes to JUDGE: "does the value come from outside the process?" | Values derived internally (grim `index_announce.rs:269` branch name); option values passed as `--opt=v`. |
| 29 | click, commander, cobra and parseArgs `strict:false` sources: every valued option needs a value callback that rejects `--`, or a parser unit test proving the rejection. Python and Node script scaffolds carry that unit test. | none |

### P4: grep and metadata

| Rule | Algorithm | Known false positives |
|---|---|---|
| 17 | `rg 'ignore_case *(=\|\() *true' -g '*.rs'` must be empty. | none |
| 27 | Any `add_argument\(['"]-[^)]*REMAINDER` is a finding. For each file, read `requires-python` (PEP 723 header or `pyproject.toml`). A positional `nargs=['"]?\*` or REMAINDER in a file that also handles `--` is a finding when the bound is below 3.13. In a catalog check script (FAM-GATE-23), any of these features is a finding regardless of the bound. | Scripts that pin through a wrapper. |

## Applied to the fleet

S = satisfies, **V = violates**, N = new commitment (nothing to measure yet, or the rule is new), ? = not measured.

| Rule | ocx (0.7.0 / 0.6.8) | grim (0.17.1 / 0.16.0) | check scripts and secondary CLIs | Evidence |
|---|---|---|---|---|
| 01 | S: `--no-pull=true` exits 64 `unexpected value` | S: `--insecure=true` exits 64 | S: argparse rejects `=true` (`ignored explicit argument`). `--no-links true` becomes an operand on a command with an operand slot: outside the MUST under the FP1 exception, a UX gap only | [BN §7, HC FP1] |
| 02 | S: `overrides_with` in `options/*.rs`, both orders parse | S: `options.rs:119-123` | indexer commander pairs ? | [BN §3, GA 4.5] |
| 03 | S: 46 pairs, one shape | **V**: `--clear-X` is legitimate, but `--no-relock` and `rate --remove` sit beside 3 styles | S: 1 `--no-*` | [OA class 5, GA 4.5] |
| 04 | S: 12 orphans with 5 names, all off-switches. N: `orphans.allow` file | **V?**: `--no-relock` has no positive and its default side is unclassified | S | [OA M10, BN §8] |
| 05 | ? | **V**: `config registry add` lacks `--no-insecure` | ? | [BN §5] |
| 06 | ? | S: `--trust-workspace` and `--insecure` on `set` are tri-state | indexbot n/a | [GA patterns 7] |
| 07 | S | S | **V**: indexbot `--no-arm` + `--arm-only` should become `--phase full\|gate\|arm` | [BN §6] |
| 08 | **V**: `--pull`/`--no-pull` state no default (0.6.8). `--keep-tag (default)` complies | S: `--install`, `--verify` say "(the default)" | n/a | [BN §4, GA 4.5] |
| 09 | retired | retired | retired | [CF section 5] |
| 10 | S: 7 of 7 `require_equals`, `refuse_spaced_enum_value` guard | **V**: 0 of 3 (`release.rs:137`, `publish.rs:142`, `export.rs:119`); swallow reproduced | **V**: indexer `--host [addr]` (`main.ts:198`). S: scripts have 0 | [TV §2, §9] |
| 11 | N: 7 existing flags kept | N: prefer `--compression=none\|gzip` | N | [TV FV-2] |
| 12 | S: greedy only on positionals with `value_terminator` | S | **V**: scripts have 7 `nargs` `+`/`*` on flags | [TV §3, SC] |
| 13 | **V**: `--keywords` comma string (`package_description_push.rs:54-56`); `package announce --tags` splits but `--yank` does not | **V**: `--client` claims commas with no delimiter (split site untraced); `--only` and `--plugin` are repeat-only identifiers | **V**: scripts hand-split 6, use `extend` 0. ocx-mirror `--version` comma in one command and repeat in another | [OA class 7, GA 4.6, SC 5] |
| 14 | S: `--env`, `--annotation` repeat only; `--env K=a,b` keeps `a,b` | S: `--include`/`--exclude` deliberately no-comma | ? | [GA 4.6, FU F11] |
| 15 | S: `--env NAME\|KEY[:TYPE[:SEP]]=VALUE` splits on the first `=` before the `:` qualifier; `,` and `:` literal; `FOO=` set and empty; bad names and `OCX_*` exit 64 | n/a: no map flag found (source grep only) | ?: `NAME=VALUE` vs `KEY=VALUE` metavars | [OA class 10, SC 1, FU F11, F21] |
| 16 | S: `--jobs 1 --jobs 2` exits 64 | S: `search --limit` | **V**: argparse last-wins in all scripts and indexbot | [TV §6] |
| 17 | S: exact, rejects `JSON`, snake 39/39 | S: exact, kebab. **V**: `--log-level` is a free string. N: JSON enums migrate to snake (JDOC-NAME-01); the CLI keeps kebab under the `-`/`_` map | S: indexer `.choices()` | [TV §7, OA M4, TM M017, CF X8] |
| 18 | **V**: `--expires-in-days`; `--pause` bare digits undocumented; `OCX_UPDATE_CHECK_INTERVAL` ignores an invalid value at debug level | S: no duration flags | **V**: `--timeout` float seconds x5; `--budget-ms`, `--margin-ms`, `--kill-after-s` | [TV §8, OA class 1, SC 11] |
| 19 | S: `--jobs 0` and `--threads 0` documented | ? | **V**: 82% untyped string flags | [SC method] |
| 20 | **V**: `GROUPS` x11, `TAGS` | **V**: `--plugin <PLUGINS>` | ? | [OA class 10, TV FV-11] |
| 21 | S: `exec -- true --format json` parses | S (clap) | S argparse. ?: the 11 hand-parsed scripts | [EO §7] |
| 22 | S: `exec` (`toolchain_exec.rs:84 last`). **V**: `package exec` (`exec.rs:97`, no `last`; Usage `<PACKAGES>... <COMMAND>...` without `--`) | S: `consent.rs:51` is a hidden removed-verb stub (allowlist) | n/a | [EO §4, §7] |
| 23 | S: 4 `allow_hyphen_values` sites, all passthrough; `exec --env -x=1` rejected | S: `search --limit -5 x` and `--limit -- x` rejected | S: argparse rejects a flag as a value (`expected one argument`). ?: indexer commander | [EO §7, FU F9] |
| 24 | pointer (UX-CLI-11): 0 `infer_*`; `--offl` rejected | pointer: `--versio` rejected | pointer: 0 of 58 `allow_abbrev=False`; `--toda`/`--self-t`/`--ro` accepted | [EO §7, TM measurements] |
| 25 | retired | retired | retired | [CF section 5] |
| 26 | S: argv is forwarded by design. `launcher` `pkg_root` validated | S: model (`git_cmd.rs`, `index_git.rs:87`, `protocol.ext.allow=never`). N: `rate.rs:623 --hostname <v>` should use `--hostname=<v>` | ? | [EO §7-8] |
| 27 | n/a | n/a | N: catalog scripts avoid the features (FAM-GATE-23); uses not counted | [EO rule 12, FU F3] |
| 28 | S: `exec --env=-x` reaches the key validator | S: `search --limit=-5` reaches the typed parser | S: argparse and commander accept the attached form by construction | [FU F2, F9] |
| 29 | S: `exec --env -- /usr/bin/env` gives `a value is required` | S: `search --limit -- x` gives `a value is required` | S: argparse. **V?**: indexer commander takes `--` as a value by framework default (measured on commander 15.1.0, the indexer itself not probed) | [FU F2, F5, F9] |
| 30 | S: `--env` last-wins, and help says "a later `--env` for the same key wins" | n/a | ? | [FU F11] |
| 31 | S: values stay raw; types come from an explicit key qualifier (`KEY:list:,`), never from inference | n/a | ? | [FU F11] |
| 32 | S: bare `NAME` documented as pass-through, adds nothing when unset. ?: `@` and `-` not probed | n/a | ? | [FU F11] |
| 33 | N: rule is new, not probed | N | N | [HC NC1] |
| 34 | ?: clap accepts both orders by default, not probed | ? | ?: argparse 3.12 rejects interleaving between positional groups | [HC NC3, FU F3] |

Net: ocx already enforces most of the grammar by construction, including the whole wave-2 map grammar. Its violations are lists, durations, value names, one Usage line and one help default. grim's one MUST violation is ARGS-VAL-10, a three-attribute fix. The catalog's own scripts fail ARGS-VAL-12 and 16 and UX-CLI-11 (`allow_abbrev`), and must be dogfooded first [TM frame 6]. The indexer's commander probably fails ARGS-VAL-29 by framework default and needs one probe.

## AI-agent failure modes

Ranked by how often each bites in this fleet. That ranking is a judgment from probe and audit frequency, not a measured incidence. Rows 13 to 16 come from the wave-2 measurements and are ranked after the wave-1 rows.

| Rank | Failure | Class (mechanism) | Caught by |
|---|---|---|---|
| 1 | Calling: omits `--` before child flags (`ocx exec tool --format json`), then "fixes" the error by dropping the child flag. | **Habit transfer** (git and npm make `--` optional) | ARGS-VAL-22 Usage line plus clap's `use '-- --format'` tip |
| 2 | Designing: writes `Option<Option<T>>` or `nargs="?"` and never adds `require_equals`. The derive docs do not mention it. | **Unsafe parser default** | ARGS-VAL-10 (P3 grep, P1 render) |
| 3 | Calling: `--compression gzip` with a space on a `[<V>]` flag, so the operand is swallowed. | **Unsafe parser default** (callee side) | ARGS-VAL-10. Calling rule: always write `--flag=value` |
| 4 | Calling: `--force=true`, `--x false`, Go and PowerShell boolean habits. | **Habit transfer** | ARGS-VAL-01 probe |
| 5 | Designing: leaves argparse at defaults (`allow_abbrev`, last-wins, `nargs="+"`). No template carries the settings. | **Unsafe parser default** | UX-CLI-11, ARGS-VAL-16, 12 (P3 AST). Fix at the script scaffold |
| 6 | Designing: splits commas in the command body (`--keywords`), or puts a delimiter on a glob flag. | **Hand-rolled grammar** | ARGS-VAL-13, 14 |
| 7 | Designing: puts units in names (`--timeout-ms`) or parses durations per command. Calling: `--pause 30` assumed to mean minutes. | **Hand-rolled grammar** | ARGS-VAL-18 |
| 8 | Calling: uppercase enum copied from other docs (`--format JSON`), or an abbreviation (`--forma`) that works on argparse tools and fails on clap tools. | **Habit transfer** | ARGS-VAL-17, UX-CLI-11 |
| 9 | Designing: invents `--disable-X`, adds no-op `--no-X` "for symmetry", uses two booleans where an enum belongs, uses a plain `bool` on a set command. | **Symmetry invention** | ARGS-VAL-03, 04, 07, 06 |
| 10 | Calling: copies `--no-insecure` from `set` to `add`. | **Sibling copy** | ARGS-VAL-05 |
| 11 | Designing: treats "argv array, no shell" as safe, validates with `^[\w-]+$`, assumes `--` means the same for every child. | **Boundary misbelief** | ARGS-VAL-26 |
| 12 | Designing: `allow_hyphen_values` without `last`, or `trailing_var_arg` from muscle memory. | **Unsafe parser default** | ARGS-VAL-22, 23 |
| 13 | Calling: writes `--opt -5` or `--opt "$EMPTY" -- cmd`, which works on click, commander and cobra and loses the value or the terminator elsewhere. | **Habit transfer** | ARGS-VAL-28, 29 |
| 14 | Calling or designing: a map value with `,`, `@`, `007` or a bare `KEY`, read as two pairs, a file, a number or an empty string depending on the tool. | **Hand-rolled grammar** | ARGS-VAL-14, 15, 30, 31, 32 |
| 15 | Calling: reads an empty result from `--since=banana` or a flag-eating `--author --oneline` as "nothing found". | **Silent acceptance** | ARGS-VAL-23, 33 |
| 16 | Calling: puts an option after an operand on a command that rejects it, then drops the option. | **Habit transfer** | ARGS-VAL-34 |

Each class has a remedy:
- **Habit transfer**: a uniform rejection across the fleet, so the error teaches; the attached form `--flag=value` as the one calling habit.
- **Unsafe parser default**: P3 static checks and scaffold templates.
- **Hand-rolled grammar**: one shared parser function per value kind.
- **Symmetry invention**: the P2 surface lint plus the third-state test.
- **Boundary misbelief**: the spawn screen plus a property test on the argv builder.
- **Silent acceptance**: parse every value before the work runs, and P1 probes with planted bad values.

## Open questions

Human decisions:
1. **Renames for ARGS-VAL-18 and 20** (`--expires-in-days`, `--budget-ms`, `--margin-ms`, `--kill-after-s`, `GROUPS`): exempt them as legacy through FAM-GATE-05 rows, or rename them through an ARGS-EVO deprecation window?
2. **Bare digits in ocx's shared `parse_interval`.** It serves `--pause` and `OCX_UPDATE_CHECK_INTERVAL`. Should bare digits become a usage error (ARGS-VAL-18), or stay accepted and documented as a pinned exemption? Changing the parser changes both.
3. **grim `--compression`**: add `require_equals` (minimal MUST fix), replace it with a required `--compression=none|gzip` (ARGS-VAL-11), or ship a FAM-GATE-05 exemption row (now allowed by ARGS-VAL-10, but the operand swallow is reproduced, so the row would record a known defect)?
4. **grim `--no-relock`**: is relock always-on (legitimate orphan) or config-controlled (needs `--relock`)?

Needs another research round:
- **booleans-and-negation, pair effect**: both orders of `--X --no-X` parse in ocx and grim, but no probe observed which side won (no side-effect-free command). A dry-run or `--format json` echo probe is needed before ARGS-VAL-02 counts as verified. Wave 2 did not cover it.
- **end-of-options, fleet residue**: the 11 hand-parsed `sys.argv` scripts (M203) and the indexer's own commander commands (ARGS-VAL-29) are unprobed. The clap 4.5.55 regression behind the 4.5.57 floor still has no upstream issue URL.
- **input acceptance breadth** ([CF] convergence item 1): ARGS-VAL-33 and 34 come from one held-out round. Probe instant and filter validation and option interleaving on kubectl, terraform, helm, rg, docker and gcloud, and on a commander and a click CLI, before the rows are treated as converged.

## Sub-artifacts

- [cliarg-value-grammar/booleans-and-negation.md](cliarg-value-grammar/booleans-and-negation.md): negation spelling, switch-with-value probes, pair order, orphans, tri-state, the third-state test, and the default marker in help.
- [cliarg-value-grammar/typed-values-and-lists.md](cliarg-value-grammar/typed-values-and-lists.md): optional values and the grim swallow probe, list, map and repeated-scalar grammar, enums, durations, sizes and counts, with a per-library settings table.
- [cliarg-value-grammar/end-of-options-and-hyphen-values.md](cliarg-value-grammar/end-of-options-and-hyphen-values.md): `--`, `-`, hyphen-leading values, prefix abbreviation, clap, argparse and commander boundary settings, and the CWE-88 spawn rule.
- [cliarg-value-grammar/followup-end-of-options-and-maps.md](cliarg-value-grammar/followup-end-of-options-and-maps.md): wave 2. Hyphen values, `--` and passthrough measured in 8 parsers; argparse 3.12 to 3.15; git `--end-of-options`; the `KEY=VALUE` map grammar across ocx, docker, helm, gh, curl, cargo and pflag.
- [clijson-audit/ocx-argument-surface.md](clijson-audit/ocx-argument-surface.md): ocx surface counts from the `cli.json` golden (pairs, orphans, list grammars, optional values).
- [clijson-audit/grim-argument-surface.md](clijson-audit/grim-argument-surface.md): grim negation styles, list conventions and optional-value flags.
- [clijson-audit/scripts-and-secondary-clis.md](clijson-audit/scripts-and-secondary-clis.md): argparse script AST counts, indexer, ocx-mirror and indexbot.
- [clijson-topic-map.md](clijson-topic-map.md): rows M001-M019, M110 and M200, and the proposed artifact set (`cli-arguments`, `clijson-reference/value-grammar.md`, `surface_lint.py`).
- [clijson-heldout/cli-arguments.md](clijson-heldout/cli-arguments.md): the ARGS-VAL rows applied to git, gh, jq, npm, pip and cargo.
- [clijson-conflicts.md](clijson-conflicts.md): the wave-2 decisions this revision applies.

## Key sources

- POSIX.1-2024 XBD ch. 12, Utility Syntax Guidelines 7, 8, 10, 11, 13: https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html
- git CLI conventions (`--no-`, `--end-of-options`, stuck form, spell options in full): https://git-scm.com/docs/gitcli
- git 2.24.0 release notes (`--end-of-options`): https://raw.githubusercontent.com/git/git/master/Documentation/RelNotes/2.24.0.adoc
- clap `Arg` (`require_equals`, `default_missing_value`, `value_delimiter`, `last`, `allow_hyphen_values`, `allow_negative_numbers`, `overrides_with`): https://docs.rs/clap/latest/clap/struct.Arg.html
- clap `ArgAction` (`SetTrue` takes no value, self-conflict): https://docs.rs/clap/latest/clap/enum.ArgAction.html
- clap changelog (4.0.0 defaults, 4.5.30 hybrid, 5.0 TBD): https://raw.githubusercontent.com/clap-rs/clap/master/CHANGELOG.md
- clap issue #1649, "flags do not take value": https://github.com/clap-rs/clap/issues/1649
- Python argparse 3.14 and 3.15 (`allow_abbrev`, `BooleanOptionalAction`, `extend`, `nargs`, `REMAINDER`, `suggest_on_error`): https://docs.python.org/3.14/library/argparse.html, https://docs.python.org/3.15/library/argparse.html
- click advanced patterns (`ignore_unknown_options`): https://click.palletsprojects.com/en/stable/advanced/
- commander README (negatable options, optional and variadic values, `passThroughOptions`): https://github.com/tj/commander.js/blob/master/Readme.md
- pflag `flag.go` (`ArgsLenAtDash`) and `string_to_string.go`: https://raw.githubusercontent.com/spf13/pflag/master/flag.go, https://raw.githubusercontent.com/spf13/pflag/master/string_to_string.go
- Docker `run` reference (`-e`, `--label`, `--env-file`): https://docs.docker.com/reference/cli/docker/container/run/
- Helm install reference (`--set` family): https://helm.sh/docs/helm/helm_install/
- GitHub CLI `gh api` manual (`-F` inference, `-f` raw): https://cli.github.com/manual/gh_api
- curl manpage (`--form-string`, `--data-urlencode`): https://curl.se/docs/manpage.html
- CWE-88 Argument Injection: https://cwe.mitre.org/data/definitions/88.html
- Sonar on CVE-2022-30129 (argument injection via `git clone`): https://www.sonarsource.com/blog/securing-developer-tools-argument-injection-in-vscode/
- gcloud list and dict escaping (first `=`, `^DELIM^`): https://docs.cloud.google.com/sdk/gcloud/reference/topic/escaping
- Azure CLI command guidelines (no units in argument names): https://raw.githubusercontent.com/Azure/azure-cli/dev/doc/command_guidelines.md
- PowerShell cmdlet guidelines (switch vs `Nullable<bool>` tri-state): https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/strongly-encouraged-development-guidelines?view=powershell-7.5
- uv issue #3000 (an env default that cannot be switched off): https://github.com/astral-sh/uv/issues/3000
- clig.dev (optional value: use a word like `none`): https://clig.dev/

## Revision log

2026-12-11, wave 2. Each line: what changed, which IDs, why.

- Added the Scope paragraph (G1) and the usage-code paragraph; all rules. Why: [CF] G1 and G2.
- Replaced every "usage code" and the hardcoded exit with the G2 phrase; ARGS-VAL-01, 16, 26, 33, Verdict 10, shared caveat. Why: [CF] X1, G2, instruction 18.
- Added the FP1 operand-slot exception, cited PY-CLI-06 for `type=bool`, and limited the `--sw true` probe to commands without an operand slot; ARGS-VAL-01. Why: [HC] FP1, D2; [CF] S18.
- Demoted MUST to SHOULD; ARGS-VAL-02. Why: [CF] MUST budget.
- Appended "a `--no-<x>` flag is a switch" and the P2 check for it; ARGS-VAL-03. Why: [HC] NC6.
- Replaced "first sentence of one member's help" with the one-row/two-row text and widened the default regex; ARGS-VAL-08, 19. Why: [HC] U1, D4.
- Retired, number kept; ARGS-VAL-09, 25. Why: [CF] section 5, model common knowledge.
- Added the FAM-GATE-05 exemption path for existing space-separated optional values; ARGS-VAL-10. Why: [HC] FP2.
- Widened the fixed-arity exception to any framework; ARGS-VAL-12. Why: [HC] FP3.
- Added "`KEY=VALUE` never comma-split, no backslash escape, file or JSON twin instead"; ARGS-VAL-14. Why: [FU] effect table (helm, pflag evidence).
- Replaced the map rule with the key-grammar, empty-value and bare-NAME text, pointing to 30 to 32; added the P1 key-grammar echo probe; ARGS-VAL-15. Why: [FU] effect table; ocx `--env` measured.
- Scoped the repeat rejection to scalars, with maps merging by key; ARGS-VAL-16. Why: [FU] effect table.
- Replaced the JSON-separator coupling with "CLI and JSON enum differ at most by `-`/`_`", added the space-is-a-finding sentence, widened the probe wording; ARGS-VAL-17, Verdict 7. Why: [CF] X8; [HC] wording, D6.
- Deleted the "one value name per flag" sentence and pointed to FAM-VOC-12; added the typed-map value names; ARGS-VAL-20. Why: [CF] D2; [FU] AI angle.
- Pointed the attached-form and `--`-as-value probes to their owners instead of the followup's MUST append; ARGS-VAL-21. Why: [CF] budget puts ARGS-VAL-28 at SHOULD, and two rules must not stand for one behaviour.
- Appended "remove exactly one leading `--`" and the cobra `ArgsLenAtDash` ban, plus an echo-child probe; ARGS-VAL-22, Verdict 8. Why: [FU] effect table, F3-F8.
- Replaced the rule text with the "valued flag never eats a declared flag" text, keeping the per-argument hyphen grant as its mechanism; added click `ignore_unknown_options` and the commander `passThroughOptions` P3 check; ARGS-VAL-23. Why: [HC] U2; [FU] effect table.
- Replaced the row with the UX-CLI-11 pointer and the shortest-unique-prefix probe; ARGS-VAL-24, Verdict 9. Why: [CF] S19, D25; [HC] D3.
- Added the git ≥ 2.24.0 minimum and its fallback; ARGS-VAL-26. Why: [FU] F10.
- Replaced the version rule (positional REMAINDER stable, real breaks at 3.13, 3.14, 3.15), appended the FAM-GATE-23 sentence, and rewrote the P4 algorithm; ARGS-VAL-27. Why: [FU] F3 contradicted the wave-1 text.
- Added the attached-form rule as SHOULD; ARGS-VAL-28. Why: [FU] candidate; [CF] instruction 15.
- Added the `--`-never-a-value rule as MUST; ARGS-VAL-29. Why: [FU] candidate; [CF] instruction 15.
- Added map last-wins (pinned), no type inference, and no value magic with a file twin, all SHOULD; ARGS-VAL-30, 31, 32, Verdict 4 and 5. Why: [FU] candidates; answers wave-1 Open question 5.
- Added the instant and filter validation rule as MUST; ARGS-VAL-33, Verdict 6. Why: [HC] NC1; [CF] held-out verdicts.
- Added the option-interleaving rule as SHOULD and re-described the dropped [EO] 11; ARGS-VAL-34, Verdict 8. Why: [HC] NC3.
- Marked the house rows that no foreign tool follows as pinned house rows; ARGS-VAL-07, 16, 18. Why: [CF] held-out CLI false positives, last row.
- Replaced the shared caveat: a rejection is the usage-class exit plus empty stdout, and the pattern list gains eight wordings and only names the flag; P1 uses the FAM-GATE-30 adapters and never fails on a help exit code. Why: [HC] D1, D5; [CF] instruction 17.
- Updated the dated parser facts (argparse 3.12 to 3.15, click, commander, cobra, swift, parseArgs, git 2.24.0). Why: [FU] F1-F10.
- Moved Swift passthrough, cobra `ArgsLenAtDash`, git `--end-of-options` coverage, grim's missing map flag and argv secrecy into the Verdict as documented gaps. Why: [FU] Contested; the research found no answer.
- Removed Open questions "usage exit code" (G2), "map duplicate keys" (ARGS-VAL-30), the ocx `--env` map-grammar round ([FU] F11) and the non-clap end-of-options round ([FU] F2-F10). Added the input-acceptance research round. Why: wave 2 answered them; [CF] convergence item 1.
- Updated the fleet table (rows 01, 09, 14, 15, 17, 20, 23 to 34), the failure modes (rows 13 to 16, new "silent acceptance" remedy), the sub-artifact list, key sources and frontmatter. Why: follows from the rule changes above.
- 2026-12-11 held-out 2: ARGS-VAL-01: rule, verification and P1 row 01 now probe `--sw false` on every command; on an operand-slot command it must exit non-zero and name `false`. Why: CLI-2 U2, D1 (mdl, ruff skipped `true`/`false` silently).
- 2026-12-11 held-out 2: ARGS-VAL-11: verification gains the `--x=false` text-storage probe hint. Why: CLI-2 rejected candidate (ruff `--add-noqa=false`).
- 2026-12-11 held-out 2: ARGS-VAL-12: false positive rejected; added the `--<noun>-from <PATH|->` route for long lists. Why: CLI-2 FP2 (pre-commit, markdownlint).
- 2026-12-11 held-out 2: ARGS-VAL-21: P1 row 21 pass and fail criteria replaced. Why: CLI-2 U4.
- 2026-12-11 held-out 2: ARGS-VAL-23: added the literal-next-token exception (one pattern or message flag per command, exemption row); P1 row 23 prints `exempt:`. Why: CLI-2 FP1 (rg `-e`). The row is SHOULD, so this was not a MUST false positive.
- 2026-12-11 held-out 2: ARGS-VAL-29: a typed domain that rejects `--` in the usage class conforms; P1 row 29 updated. Why: CLI-2 U3.
- 2026-12-11 held-out 2: ARGS-VAL-33: an unknown member of a known selector set is rejected; P1 row 33 adds the selector probe. Why: CLI-2 class-5 instance (mdl `--enable NOSUCH`).
