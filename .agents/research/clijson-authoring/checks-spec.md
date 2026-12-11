# clijson checks: build contract, version 0.1

Status: binding for every worker that builds a script under `skills/cli-json-reference/checks/`. Written 2026-12-11.

This file is the one interface contract for the check scripts of the cli-json program. Six workers build six scripts in parallel. Each worker reads this file, the research file its rules come from, and nothing else of the other scripts. Where this file and a research file disagree, this file wins; the deltas are listed in [Decisions that override the research](#decisions-that-override-the-research).

Shipped files this contract fixes:

| File | Status |
|---|---|
| `skills/cli-json-reference/checks/surface.schema.json` | written with this contract; JSON Schema 2020-12 for `surface.json` v1 |
| `skills/cli-json-reference/checks/vocabulary.toml` | written with this contract; the commented registry template |
| `skills/cli-json-reference/checks/{surface_dump,surface_lint,surface_diff,json_sample_lint,schema_lint,schema_diff}.py` | to build, one worker each |
| `skills/cli-json-reference/checks/fixtures/<script>/` | to build, by the script's worker |
| `tests/test_clijson_checks.py` | to build, by the integration worker (section [Repository integration](#repository-integration)) |

Sources read for this contract: `clijson-deterministic-checks.md` and its followups `followup-surface-extraction.md` and `followup-schema-diff-directions.md`, the "Deterministic checks" section of the nine other topic files, `clijson-family-vocabulary.md`, `clijson-conflicts.md`, the shipped exemplars `skills/ux-cli/checks/cli_matrix.py` and `skills/ux-agent-interfaces/checks/json_output_check.py`, `ruff.toml`, `taskfile.yml`, `.gitignore` and `tests/test_scripts.py`.

Contents: [Script set](#script-set) · [Shared command-line contract](#shared-command-line-contract) · [Finding record](#finding-record) · [surface.json](#surfacejson) · [vocabulary.toml](#vocabularytoml) · [Shared code](#shared-code) · [Self-test and fixtures](#self-test-and-fixtures) · [Out of scope for version 0.1](#out-of-scope-for-version-01) · [Repository integration](#repository-integration) · [Decisions that override the research](#decisions-that-override-the-research)

## Script set

Six scripts, as the research proposed, with one split: the research's `contract_diff.py` (subcommands `surface`, `schema`, `gate`, `rotate-check`, `replay`) becomes `surface_diff.py` and `schema_diff.py`. Reason: the two diffs share no input format and no change codes, and `gate` is the shared ledger join, a function both call, not a command. `rotate-check` and `replay` are deferred (see [Out of scope](#out-of-scope-for-version-01)). No script is merged: each one reads one input kind.

| Script | Reads | Writes | Decides |
|---|---|---|---|
| `surface_dump.py` | a binary's help text, or a Python argparse source file | one `surface.json` | nothing; it extracts. Its self-test proves the extractor rules FAM-GATE-25 (writer), 26, 28, 29, 30 |
| `surface_lint.py` | `surface.json` files, `vocabulary.toml`, `exemptions.toml` | findings | argument grammar, command shape, the flag-env seam on the surface, family vocabulary on flags, registry shape |
| `surface_diff.py` | a baseline `surface.json`, a current `surface.json`, `ledger.toml` | findings | argument-surface evolution (G, R and D01 codes) |
| `json_sample_lint.py` | captured JSON documents and JSON Lines streams, or `cases.toml` plus a binary to capture them | findings | emitted bytes, values, presence and the error envelope |
| `schema_lint.py` | JSON Schemas listed in `contract.toml` | findings | schema authoring, key naming and declarations in schemas |
| `schema_diff.py` | `contract.toml`, a `baseline/` directory, `ledger.toml` | findings | direction-aware document evolution (B, IN, U, C and D01 codes) |

Severity in every finding is the rule's severity. A CONSIDER rule never produces a finding: its hits print as `info:` notes. A rule's JUDGE half never produces a finding: a script that can name the candidates prints `unverified:` notes.

### surface_dump.py

**Purpose.** Build `surface.json` v1 for one tool, so that every argument rule reads one normalised input.

**Invocation.**

```text
surface_dump.py --extractor help [--layout auto|clap|argparse|cobra] [--help-flag FLAG]
                [--max-nodes N] [--timeout DURATION] [--vocabulary PATH]
                [--retirements PATH] [--tool NAME] [-o PATH] -- BIN [ARG...]
surface_dump.py --extractor argparse-ast [--retirements PATH] [--tool NAME] [-o PATH] FILE.py
surface_dump.py --self-test
```

**Inputs.**

- `--extractor help`: the binary after `--`, run as `BIN [ARG...] <path words> <help flag>` for every node, breadth first from the root. `--layout auto` (default) picks the profile from the root help: clap (`Usage:` with `Commands:` and `Options:`), argparse (`usage:` with `options:` or `optional arguments:`), cobra (`Usage:` with `Available Commands:` or `Flags:`). No profile matches: exit 2 with "pass --layout". `--help-flag` defaults to `--help`, never `-h` (one measured CLI truncates `-h` and drops all 9 env names). `--max-nodes` defaults to 400. `--timeout` is per invocation, `<DURATION>` grammar of ARGS-VAL-18, default `10s`.
- `--extractor argparse-ast`: one Python file, parsed with `ast`, never executed. It follows `ArgumentParser(`, `add_subparsers(` and `add_parser(` through simple assignments in one module. A non-literal name, `parents=`, or a loop that adds arguments puts the affected fields in `lost_fields` and adds a `dynamic` note to the dump; it never guesses.
- `--vocabulary PATH`: optional. A help-walk arg whose long equals a `[[flag]]` name gets that row's type as `value_type` with provenance `registry` (FAM-GATE-31). Without it, `value_type` stays in `lost_fields`.
- `--retirements PATH`: optional TOML file of `[[retirement]]` rows (format in [vocabulary.toml](#retirementstoml)), copied into the dump's `retirements` array after a shape check (ARGS-EVO-07 keeps the deprecation registry in its own file).
- `--tool NAME`: the dump's `tool`. Default: the binary's file name without extension, or the script's file name without `.py`.

**Child process environment** (help walk). Working directory: an empty temporary directory. Environment: `PATH` and, on Windows, `SYSTEMROOT` copied; `HOME` and `USERPROFILE` set to a second empty temporary directory; `NO_COLOR=1`, `TERM=dumb`, `PAGER=cat`, `COLUMNS=200`; nothing else. Stdin: `subprocess.DEVNULL`. Argv: a list, never a shell string. Record the exit code and the stream of every invocation in `help_probe` (FAM-GATE-28). A node counts as parsed when its help yields a section heading or a flag row, never because the exit code is 0.

**Help-walk parsing.**

- Option rows: accept a row only when its spec column holds a flag token `--?[A-Za-z][\w-]*` and its indent is at most the section's row indent plus 2 (FAM-GATE-26). Count dropped rows per class F1 (possible-value bullets), F2 (prose bullets at column 0), F3 (a description line starting with a flag) in `suspect.dropped_rows`.
- Expand `--[no-]x` into `--x` and `--no-x`. On every command where `--no-X` and `--X` both exist, set the negative's `negates` to the positive's id.
- Markers (FAM-GATE-29), backticks and a trailing `=` allowed: `[default: v]` and `(default v)` set `default_values` with provenance `help`; `[possible values: a, b]` and `(choices: a, b)` set `choices` with provenance `help`; `[aliases: a, b]` sets `aliases`; `[env: X]` sets `env` with provenance `help`; `[=<X>]` sets `value_optional` and `equals_required`; `<X>...` or `...` sets `repeatable`. A bare `{a,b}` is a choice list only in the argparse and cobra profiles. A bare `[a|b]` or `[x]` sets `choices` with provenance `heuristic`. A default read from prose sets provenance `prose`.
- Env names in prose: tokens `\b<PREFIX>_[A-Z0-9_]+\b` in `--help` text, where PREFIX comes from the tool's `[[tool]].env_prefix` (no registry: the upper-cased tool name). Each lands in `env_vars` with `source = "prose"`.
- Command rows: strip `,` and `:` from the name and keep the rest of the comma list as aliases. Recurse into every command row except `help`. Stop at `--max-nodes`; set `capped = true`.
- `recovered_fields` for the help route: `long, short, aliases, value_name, value_optional, equals_required, repeatable, position, default_values, choices, env, negates, summary, help`. `lost_fields`: `value_type` (unless the registry mapped it), `required, conflicts, requirements, overrides, delimiter, arity, hidden, deprecated, global, output_mode, hyphen_values_allowed, passthrough, config_key, stability` minus what the layout profile reads, and `exit_codes`. Never put a field in `recovered_fields` that the profile cannot read on every node. A switch default is never in help (clap, cobra and click print none), so rules that read a switch's `default_values` need a parser-model route.

**Writes.** The dump to `-o PATH` (default `-`, stdout), as JSON per [Finding record](#finding-record) byte rules (UTF-8, `ensure_ascii=False`, 2-space indent up to 64 KiB, one trailing newline). The fidelity line goes to stderr as the only stderr line of a successful run. The dump always validates against `surface.schema.json`; the script checks its own output with the shared `validate` before writing and exits 2 on a mismatch (a builder defect, never a silent bad dump).

**Exit codes.** 0: dump written. 1: dump written but incomplete: `capped = true`, or more than 10% of candidate option rows dropped (FAM-GATE-26). 2: usage error, the binary did not start, the root help did not parse, or the argparse file did not parse.

**Does not decide.** Any rule about the surface; `surface_lint.py` does that. Hidden flags (no completion merge in 0.1), constraint edges, switch defaults and value types on a help walk. No `--format`, `--must-only` or `--exemptions`: the script emits a document, not findings.

### surface_lint.py

**Purpose.** Decide every argument rule that a dump and the registry can decide, across one tool or the whole family.

**Invocation.**

```text
surface_lint.py [--vocabulary PATH] [--exemptions PATH] [--today YYYY-MM-DD]
                [--format plain|json] [--json] [--must-only] [DUMP...]
surface_lint.py --self-test
```

**Inputs.** Zero or more `surface.json` files (each read with the shared `load_surface`, so a dump that does not validate exits 2), the registry and the exemptions. Several dumps of one family are linted together: the cross-tool rules (FAM-VOC-02, 07, 12, 26) need them in one run. With no DUMP, only the registry rules run. With no DUMP and no `--vocabulary`, nothing runs: exit 2.

**Rule inputs.** A rule that needs a field runs only where that field is in `recovered_fields` or the route is a parser model; a field in `lost_fields` prints `did not run: <RULE> (field <name> lost)`, a field in neither list prints `(field <name> not looked at)`. A rule that needs a registry table prints `(registry)` without `--vocabulary`. A tool not listed in `[[tool]]` is foreign: its hits are `info:` notes (scope rule G1). The "switch" below is an arg with a long or short and no `value_name`.

| Rule | Decides |
|---|---|
| FAM-VOC-01 (registry) | Every `[[flag]]` with `short` has a `[[short]]` row with the same long; every bound or bound-weak `[[short]]` long names a `[[flag]]` row. |
| FAM-VOC-25 (registry) | A bound or bound-weak letter outside `h V v q j` has a non-empty `why`. |
| JDOC-NAME-02 (registry) | `[json]` declares `key_case`, `enum_case` and `discriminator`. |
| JDOC-SHAPE-05 (registry) | `[json.presence].policy` is declared, or every family `[[tool]]` row declares `presence`. |
| FAM-GATE-06 | `exemptions.toml` holds more than 3 `[[exemption]]` rows for one `(rule, tool)` with no `[[pin]]` for it. Needs `--exemptions`. |
| FAM-GATE-01 | A tool with `owned = true` has `extractor.kind` `help` or `help_completion`. |
| FAM-GATE-25 (dump check) | Every key of an arg or command object, except `id`, `path`, `args`, `commands`, `help_probe` and `provenance`, has a `provenance` entry; no key named in `lost_fields` appears in any object. |
| FAM-GATE-31 (provenance spot check) | A `value_type` in a help-route dump has provenance `registry`. |
| ARGS-VAL-01 (dump) | A switch has `arity.max > 0` or a `value_type` other than `bool` or `count`. |
| ARGS-VAL-02 | A `--no-X` switch with a `--X` switch on the same command does not list X's id in `overrides`, or the reverse. Needs `overrides`. |
| ARGS-VAL-03 | A long switch matches `^--(disable\|without\|skip\|enable\|dont\|not)-`, `^--no-(skip\|disable\|without\|ignore\|omit)-`, or `^--(clear\|remove\|reset\|unset)-` while `--X` is a switch; or a `--no-*` flag has a `value_name`. |
| ARGS-VAL-04 | A `--no-X` has no `--X` on the same command and is not in `orphans_allow`. |
| ARGS-VAL-05 | Among commands with one parent, one has `--no-X` and another has `--X` without `--no-X`. |
| ARGS-VAL-06 (dump) | On a command whose last word is `set`, `update`, `edit` or `config`, a `--X`/`--no-X` pair has `default_values`. Parser-model routes only. |
| ARGS-VAL-08 | A pair's help texts carry not exactly one default marker `\(default[: )]\|\[default:` (one row for `--[no-]x`: exactly one; two rows: exactly one across both, or both say `unchanged` or `inherit`). |
| ARGS-VAL-10 (dump) | A flag has `value_optional` true and `equals_required` not true. |
| ARGS-VAL-12 | A flag has `arity` with `max` absent or above 1 and `min` different from `max`. |
| ARGS-VAL-13 (dump) | A flag has a `delimiter` and is not `repeatable`. |
| ARGS-VAL-14 (dump) | `delimiter` `,` on `value_type` `path`, `glob`, `regex`, `url` or `key_value`. On `string`: an `unverified:` note, never a finding. |
| ARGS-VAL-17 (dump) | A choice value fails `^[a-z0-9]+([-_][a-z0-9]+)*$`, or one tool's choice values use both `-` and `_`. Choices with provenance `heuristic` are skipped and counted in an `info:` note. |
| ARGS-VAL-18 (dump) | A long ends in `-(ms\|s\|sec\|secs\|seconds\|min\|minutes\|h\|hours\|d\|days)`, or a `value_name` is `SECONDS`, `SECS`, `MS`, `DAYS`, `HOURS` or `MINUTES`. |
| ARGS-VAL-19 | A flag's help names a bound (`between\|at most\|at least\|max\|min\|0 to`) and carries no default marker and no `default_values`. |
| ARGS-VAL-20 (CONSIDER) | `info:` note for a repeatable flag whose `value_name` ends in `S` (not `SS`). |
| ARGS-VAL-23 (dump) | More than one arg with `hyphen_values_allowed` on one command, or `hyphen_values_allowed` on `value_type` `int`. |
| ARGS-CMD-01 (dump) | Operands (no long, no short, not `passthrough`) of one command have more than one kind (each non-repeatable id is a kind; all repeatable operands are one kind), and no `[[operand_pair]]` row with a valid `category` names them; or a `subject_placement` pair has a required second operand. |
| ARGS-CMD-02 | A concept key (lowercase, `-` and `_` removed, one trailing `s` removed, mapped through `[[concept]]` names) appears as an operand on one command and as a long flag on another of one tool; or a `dest.*` or `ctx.*` concept is an operand. |
| ARGS-CMD-03 | One concept key's operands differ across one tool in `value_name`, `position`, `required` or `repeatable`; or a `value_name` ending in `S` is not repeatable, or the reverse; or an operand `value_name` is `IDENTIFIER`, `STRING`, `VALUE`, `ARG`, `ARGS` or `INPUT`. |
| ARGS-CMD-04 (screen) | A required long flag named `identifier\|package\|source\|name\|spec\|root\|path\|repo\|host\|pr` sits on a command with no required non-passthrough operand and fewer than 2 repeatable operands. |
| ARGS-CMD-05 (dump) | A flag's help matches `cannot be (used\|combined) with\|mutually exclusive` and its `conflicts` is empty. Needs `conflicts`. |
| ARGS-CMD-06 | A leaf name is a forbidden synonym of a `[verbs]` entry and is not itself a verb. A leaf outside `[verbs]`, the tool's `local_verbs` and `noun_leaves` is an `info:` note. |
| ARGS-CMD-09 | The first word of a leaf's `summary`, lowercased, with a trailing `es` or `s` removed, is neither the leaf verb nor in its `gloss`. Noun leaves and unregistered leaves are skipped. |
| ARGS-CMD-10 | A group (a command with children) is named after a verb; a path is deeper than `[limits].depth`; or a group name ends in `s` and is not in `plural_ok`. |
| ARGS-CMD-11 (CONSIDER) | `info:` note when top-level commands exceed `[limits].top_level`, or a tool with a group has a top-level leaf `^[a-z]+-[a-z]+$` outside `local_verbs`. |
| ARGS-CMD-12 | A leaf whose verb has an `inverse` has no sibling named after the inverse, or the inverse's operand `value_name` list is not a prefix of its partner's. |
| ARGS-CMD-13 (dump) | An alias is not in `[aliases]`, or maps to another verb; a command has more than one alias; a hidden alias has no `retirements` row; or one leaf named v has alias a and another leaf named v lacks it. |
| ARGS-CMD-16 (flags) | Two leaves with one name under different groups share a long whose `(value_type, short, repeatable, arity, default_values, choices, equals_required)` differs. |
| ARGS-CMD-20 (dump) | A command with `--check` has a `--fix` or `--write` that does not list `--check`'s id in `conflicts`. |
| ARGS-EVO-07 (dump) | A deprecated arg or command, or a hidden one, has no `retirements` row whose `old` names it. |
| ARGS-EVO-13 | A deprecated arg or command is not hidden. |
| ARGS-EVO-15 (dump) | An arg or command with `stability = "experimental"` has a `help` or `summary` that does not start with `(experimental)`. |
| JDOC-SHAPE-04 (dump) | A leaf has no `output_mode`. |
| SEAM-01 | For each env var linked to a flag (`arg.env`, or an `env_vars` row with `flag`): it differs from `<env_prefix>_` plus the upper-cased `config_key`, else the long without dashes, with `-` and `.` turned into `_`, and no `[[env_exception]]` covers it. Also: an env var that neither starts with the prefix nor matches `foreign_env`; a public env var equal to a flag's expected name with no link; an `[[env_exception]]` row that matches no pair. Needs `env_prefix`. |
| SEAM-02 (dump) | Two env vars map to one flag after removing `DEFAULT_`, or an env var whose name derives from flag A is linked to flag B. |
| SEAM-16 (help) | An arg with `env` lacks `[env: <ENV>]` in its help; an arg with `config_key` lacks `[config: <key>]`; a `<PREFIX>_[A-Z0-9_]+` token in help names no known env var. |
| SEAM-20 (shape) | `--format` is defined anywhere but once at the root as `global`; a per-command `--format` or `--json` exists; a flag other than `--format`, `--progress` or `--message-format` lists `json` in `choices`. |
| SEAM-21 | The `choices` of `--format` are not exactly `plain` and `json`. |
| SEAM-22 (dump) | `--output` or `-o` has `choices`, or a `value_type` other than `path`; `--json` has a `value_name`. |
| SEAM-24 (dump) | A long is one of `--query`, `--jq`, `--filter`, `--template`, `--jsonpath`, `--go-template`, `--select`. |
| FAM-VOC-02 | Across family dumps, one long is a switch in one place and valued in another, or its `value_type` differs (where known), or it differs from its `[[flag]].type` (`count` counts as a switch). The root `--version` joins the group. |
| FAM-VOC-03 (flags) | A long or a flag alias is in the union of `[[flag]].forbid`. |
| FAM-VOC-04b | A family arg's short has no `[[short]]` row that is bound or bound-weak with the same long, or local for that tool and long; or an arg binds a `reserved` letter. |
| FAM-VOC-05 (dump) | `-v` is not a switch with long `--verbose`. |
| FAM-VOC-06 | `--force` has a short. |
| FAM-VOC-07 (dump) | The first help sentence of `--config` (and of `--project`), lowercased, with the value name and trailing period removed, differs across family tools; or either has a known `value_type` other than `path`. |
| FAM-VOC-09 (help) | The help of a `--frozen` does not mention both `locked` and `offline`. |
| FAM-VOC-12 | One long has more than one `value_name` within a tool or across the family; or a `value_name` is `STRING`, `INT`, `FILE` or `BOOL` (any case). |
| FAM-VOC-22 | A long is `--cwd`, `--chdir` or `--working-dir`; or a `-C` arg's long is not `--directory`. |
| FAM-VOC-23 (presence) | A command with `--yes` has no `--no-input`. |
| FAM-VOC-24 | A `--limit` has a known `value_type` other than `int`; a family tool ships `--profile` (meaning undeclared: exempt it with a decision). |
| FAM-VOC-26 | A family `--dry-run` has a `value_name`. |

**Does not decide.** Anything that needs the binary to run (the B rows of the [Assignment index](#assignment-index)), source parse of the product, `--help` wording beyond the regexes above, and change over time (`surface_diff.py`).

### surface_diff.py

**Purpose.** Classify every change between the last release's dump and the current one, and red each change that the ledger does not acknowledge.

**Invocation.**

```text
surface_diff.py --baseline DUMP [--ledger PATH] [--vocabulary PATH]
                [--format plain|json] [--json] [--must-only] CURRENT
surface_diff.py --self-test
```

**Inputs.** `--baseline` (required; the committed release dump) and one current dump of the same `tool` (a different tool exits 2). `--ledger` (optional; without it every non-INFO change is a finding). `--vocabulary` (optional; family membership and runtime). The ledger `document` name of a surface is `surface:<tool>`. Pointers are RFC 6901 pointers into the baseline dump for a removal or change, and into the current dump for an addition.

**Pairing.** Commands by `path`; flags by `(path, long)`, then by `(path, short)` for a short-only flag; operands by `(path, position)`; env vars by `name`; exit codes by `code`. A field is compared only when both dumps can supply it (recovered or parser-model on both sides); otherwise the codes that need it print `did not run: <RULE> (field <name> not comparable)`. A node whose baseline `stability` is `experimental` reports any change as INFO.

**Change codes.** Each change gets one code and a fixed verdict. INFO never gates. Every other verdict needs a ledger row whose `rule` is the code (`doc` for DOC; `semantic` acknowledges any code).

| Code | Change | Verdict | Rule of the finding |
|---|---|---|---|
| G01 | command removed, or hidden with no `retirements` row; hidden with a `window` row is WARN | BREAKING | ARGS-EVO-02 |
| G02 | long flag removed or renamed (an alias of the old name survives: SAFE) | BREAKING | ARGS-EVO-02 |
| G03 | short letter removed | BREAKING | ARGS-EVO-02 |
| G04 | required arg added, or an arg became required | BREAKING | ARGS-EVO-04 |
| G05 | choice removed | BREAKING | ARGS-EVO-01 |
| G06 | `value_type` changed, or a switch became valued, or the reverse | BREAKING | ARGS-EVO-04 |
| G07 | operand order, `arity` narrowed, or `passthrough` changed | BREAKING | ARGS-EVO-04 |
| G08 | flag no longer `global` | BREAKING | ARGS-EVO-01 |
| G09 | `default_values` changed | BREAKING | ARGS-EVO-03 |
| G10 | `requirements` or `conflicts` gained an entry | WARN | ARGS-EVO-01 |
| G11 | `equals_required` turned on, or `hyphen_values_allowed` turned off | BREAKING | ARGS-EVO-01 |
| G12 | `output_mode` changed or removed | BREAKING | ARGS-EVO-01 |
| G13 | env var removed or renamed with no `window` row | BREAKING | ARGS-EVO-02 |
| R01 | exit code removed | BREAKING | ARGS-EVO-01 |
| R02 | exit code kept, `name` changed | BREAKING | ARGS-EVO-01 |
| R03 | `name` kept, `code` changed | BREAKING | ARGS-EVO-01 |
| D01 | `help` or `summary` text changed | DOC | FAM-GATE-17 |
| (none) | command, flag, alias, choice, env var or exit code added; a flag made `global` | INFO | none |

G14 (env value type) and G15 (secret from stdin) are not in 0.1: `surface.json` v1 has no field for either.

| Rule | Decides |
|---|---|
| ARGS-EVO-01 (diff and ledger) | Codes G05, G08, G10, G11, G12, R01 to R03 without a ledger row. |
| ARGS-EVO-02 | Codes G01, G02, G03, G13 without a ledger row. |
| ARGS-EVO-03 | Code G09 without a ledger row. |
| ARGS-EVO-04 | Codes G04, G06, G07 without a ledger row. |
| ARGS-EVO-05 (baseline and retirements) | A long, short or command in the current dump equals an `old` that the baseline `retirements` lists as `removed`; or a short letter bound to long A in the baseline is bound to long B in the current dump. Never ledgerable (MUST NOT). |
| ARGS-EVO-09 (dump) | A G01, G02, G03 or G13 removal where the current `tool_version` is 1.0.0 or later and the baseline has no `window` row for that spelling. |
| ARGS-EVO-10 (version vs class) | A BREAKING change exists (acknowledged or not) and the current `tool_version` did not raise the major (1.0.0 or later) or the minor (before 1.0.0). Needs both `tool_version` values. |
| ARGS-EVO-22 | A `window` row new in the current dump names a `new` spelling the current dump does not have. |
| FAM-GATE-16 | Shared ledger join (section [Shared code](#shared-code)). |
| FAM-GATE-17 (surface) | Code D01 without a `doc` or `semantic` row. D01 is excluded from the UNDECIDABLE share. |
| FAM-GATE-21 (surface) | On a red run, `KNOWN-MISSES.md` is absent beside the baseline dump. On every red run, print `info: known misses: <path>`. |
| FAM-GATE-22 (corpus) | The self-test has a red case for every code above. |

The verdict note for a surface: `verdicts: document=surface:<tool> direction=input safe=<INFO count> breaking=<BREAKING and WARN count> undecidable=0 share=0%`.

**Does not decide.** Behaviour at an unchanged spelling, type and default (ARGS-EVO-17, JUDGE). Defaults or edges a route does not supply. Whether a G10 breaks a real invocation (the ledger reason says so). Release tags and the baseline rotation (FAM-GATE-12, a git block in `checks.md`).

### json_sample_lint.py

**Purpose.** Decide every rule that the bytes and values of an emitted document can decide.

**Invocation.**

```text
json_sample_lint.py [--tool NAME] [--vocabulary PATH] [--exemptions PATH] [--today YYYY-MM-DD]
                    [--format plain|json] [--json] [--must-only] SAMPLE...
json_sample_lint.py --cases PATH [--surface DUMP] [--vocabulary PATH] [--exemptions PATH]
                    [--today YYYY-MM-DD] [--format plain|json] [--json] [--must-only] -- BIN [ARG...]
json_sample_lint.py --self-test
```

**Inputs.**

- File mode: each SAMPLE is a `.json` file (one document) or a `.jsonl` file (a stream). `--tool` names the emitting tool for registry lookups and exemptions; without it, registry rows of a specific tool do not apply. The exit code is unknown in file mode, so exit-dependent halves print `did not run: <RULE> (exit code)`.
- Cases mode: `--cases cases.toml` (format in [vocabulary.toml](#casestoml)) and the binary after `--`. Each case runs once with the child environment of `surface_dump.py`, the case's `cwd` (relative to `cases.toml`) or an empty temporary directory, and the file's timeout. stdout bytes, stderr bytes and the exit code are kept in memory and linted. `--surface DUMP` adds the registration half of FAM-GATE-08.
- Every document is parsed with `strict_loads`. A `StrictJSONError` in a sample is a finding, never exit 2: `duplicate_key` is JDOC-NAME-27, `non_finite` is JDOC-NAME-20, `bom`, `encoding` and `surrogate` are JDOC-SHAPE-17, `syntax` and `limit` are JDOC-SHAPE-01 ("not one JSON document"). Empty stdout where a document is due is JDOC-SHAPE-01 with message `empty output`.
- A document whose path matches a `[json].mirrors` entry is skipped whole and listed under `skipped` with reason `borrowed: <spec>` (G1).

| Rule | Decides |
|---|---|
| JDOC-SHAPE-01 | The document is not exactly one JSON value, or its root is not an object. |
| JDOC-EVO-01 | A root object lacks `schema_version`, or its value is not an integer of 1 or more, or (key order `declaration`) it is not the first key. Stream: line 1 is checked. |
| JDOC-SHAPE-06 (omit policy) | Under `omit`, a `null` appears at a pointer that no `opaque_paths` pattern matches. Under `null`: `did not run: JDOC-SHAPE-06 (schema)`. No policy: `(registry)`. |
| JDOC-SHAPE-08 (sample) | A member named `items` or `warnings` is not an array. |
| JDOC-SHAPE-12 (cases) | An `empty` case does not exit 0 with `items == []`. |
| JDOC-SHAPE-17 (bytes) | A BOM; a missing final `\n` or a second one (`\n\n` at the end); a `\r`; for a document up to 65536 bytes with more than one line, line 2 does not start with exactly two spaces; a `\uXXXX` escape of a code point U+0020 or above. |
| JDOC-SHAPE-18 (sorted mode) | With key order `sorted`, an object's keys are not in code-point order. |
| JDOC-SHAPE-22 (stream) | A `.jsonl` stream: a blank line, a line that does not parse to an object, a record without a string `type`, line 1 not `type == "start"` with `schema_version`, more or fewer than one `type == "end"` record, an `end` record that is not last or lacks a boolean `ok`, a missing final `\n`. |
| JDOC-SHAPE-23 | A document with a `findings` member: `schema_version` not first or not an integer; `findings` not an array; a finding without string `path`, `rule`, `severity` or `message`; `severity` outside `must`, `should`; `line` or `column` not an integer of 1 or more; a key `page`, `file`, `where` or `location`; a `path` with `\` or a leading `./`; a `message` with `\n` or U+001B; a `skipped` item without string `path` and `reason`. |
| JDOC-SHAPE-24 | The findings are not sorted by `(path, line, rule, message)` in code-point order with line-less findings first. |
| JDOC-SHAPE-25 (sample) | A document with an `error` member lacks integer `schema_version`, string `command` or integer `exit_code`; `error` lacks string `kind`, string `message`, boolean `retryable` or object `context`; `error` has `exit` or `code`; any `null` in the document; in cases mode, `exit_code` differs from the process exit code. |
| JDOC-SHAPE-26 (sample) | `error.kind` is not a key of `[error_kinds]`; `error.kind` or `error.detail` fails snake case; in cases mode, one kind maps to two exit codes across the run (codes in `[exit.usage].class` count as one). |
| JDOC-SHAPE-27 (presence) | An error document lacks `error.retryable`. |
| JDOC-SHAPE-29 (sample) | Cases mode: a non-zero exit with stdout that is not exactly one document; a non-zero exit whose document has no `error` and whose command is not in the tool's `report_then_fail`; an exit 0 whose document has a root `error`. |
| JDOC-SHAPE-30 (cases) | A `usage` case does not exit with a code in `[exit.usage].class`, or its document's `error.kind` is not `usage_error`. |
| JDOC-NAME-12 (samples) | A string that starts `^\d{4}-\d{2}-\d{2}[T ]\d{2}:` fails `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{3}\|\.\d{6}\|\.\d{9})?Z$`, or its fraction digit count differs from `[json].timestamp_digits` (0 means no fraction). |
| JDOC-NAME-15 (sample) | A member whose key ends `_ms` is not a non-negative integer. |
| JDOC-NAME-17 (samples) | An integer whose absolute value exceeds 9007199254740991. |
| JDOC-NAME-20 (sample) | `strict_loads` code `non_finite`. |
| JDOC-NAME-21 | A number token (from `JFloat.token`) containing `.`, `e` or `E` at a pointer no `[json].float_paths` pattern matches. |
| JDOC-NAME-22 | A string under a key matching `(^\|_)digest$` fails `^(sha256:[0-9a-f]{64}\|sha384:[0-9a-f]{96}\|sha512:[0-9a-f]{128})$`. |
| JDOC-NAME-25 (portable class) | A string at a `[json].portable_paths` pointer starts with `/`, a drive letter `^[A-Za-z]:`, contains `\`, or has a `..` segment. |
| JDOC-NAME-27 | `strict_loads` code `duplicate_key`, or a number token `-0`, `-0.0` or `-0e...` (a `JInt` or `JFloat` whose token starts `-0` and whose value is zero). |
| JDOC-NAME-31 | Across all documents of one tool in the run, one key path (array indexes replaced by `*`) has more than one JSON type among object, array, string, integer, fractional number, boolean, null. |
| JDOC-EVO-29 (sample) | A `requires` member that is an empty array, or holds a string that is not lowercase snake case. |
| FAM-VOC-03 (sample keys) | A key matches a `[[term]].forbidden` regex. |
| FAM-VOC-15 | A string matching the JDOC-NAME-22 grammar sits under a key that does not match `(^\|_)digest$`. |
| FAM-VOC-16 | A string under a key `kind`, outside `/error/kind`, is not in `[kind].values`. |
| FAM-GATE-08 | Cases mode with `--surface`: a JSON-emitting leaf (an `output_mode` of `report`, `report_then_fail` or `stream`; every leaf when `output_mode` is not recovered) lacks one of the four case types and has no FAM-GATE-08 exemption for its command path; or a case names a command the dump does not have. |

**Does not decide.** Key case and enum case on samples (FAM-GATE-10: schema only; the script has no case rule). Required versus optional, enum membership, the meaning of `null`, cross-field rules, determinism across reruns (JDOC-SHAPE-19) and machine-local paths (JDOC-SHAPE-20).

### schema_lint.py

**Purpose.** Decide every rule that a JSON Schema and its manifest entry can decide without a validator.

**Invocation.**

```text
schema_lint.py [--contract PATH] [--vocabulary PATH] [--exemptions PATH] [--today YYYY-MM-DD]
               [--format plain|json] [--json] [--must-only] [SCHEMA...]
schema_lint.py --self-test
```

**Inputs.** `--contract contract.toml` (format in [vocabulary.toml](#contracttoml)): the manifest of every schema, its `document`, `tool`, `direction`, `class`, `role`, `reader`, `source_format`, `published` and `borrowed` keys. SCHEMA operands narrow the run to those files; with no operand, every manifest entry is linted. A SCHEMA operand outside the manifest runs only the rules that need no manifest key and prints `did not run: <RULE> (contract)` for the rest. With no `--contract` and no SCHEMA: exit 2. A `borrowed` schema runs JSCH-22 and JSCH-23 only and is listed under `skipped` for the rest (G1).

**Walk.** Visit every subschema reachable through `properties`, `patternProperties`, `additionalProperties`, `items`, `prefixItems`, `allOf`, `anyOf`, `oneOf`, `not`, `if`, `then`, `else`, `$defs`, `dependentSchemas`, `propertyNames` and `contains`. Resolve local `$ref` (`#/...`) with a memo; a relative file `$ref` resolves against the schema's directory. A property name rule skips keys under `patternProperties`, under `additionalProperties`, and under an object a `[json].map_paths` pattern matches. Properties under `if` and `not` are conditions, not declarations: name and description rules skip them.

| Rule | Decides |
|---|---|
| JSCH-01 | The root `$schema` is not `https://json-schema.org/draft/2020-12/schema`, unless the entry declares `dialect = "draft-07"` and `$schema` is `http://json-schema.org/draft-07/schema#`. |
| JSCH-02 (schema) | A `published` schema's `$id` fails `^https://[^/]+/schemas/<kind>/v[1-9][0-9]*\.json$`, where `<kind>` is `document` with `_` turned into `-`. |
| JSCH-08 (by class) | Class `input-strict`, `lock`, `wire` or `llm-portable`: an object node without `additionalProperties: false` or `unevaluatedProperties: false`. Class `output`, `extensible` or `input-fleet`: an object node closed, unless the entry declares `closed_by_bump = true`. Class `public-wire`: `did not run: JSCH-08 (reading heuristic)`. |
| JSCH-09 | An `allOf` branch (or a `$ref` target used as one) has `additionalProperties: false` while a sibling branch declares `properties` or a `$ref` to an object. |
| JSCH-10 | `source_format = "toml"`: `"null"` in a `type` array, a `{"type": "null"}` arm, or `default: null`. `source_format = "yaml"`: the same outside the entry's `null_paths`. |
| JSCH-11 | A `format` outside the 2020-12 registry (`date-time date time duration email idn-email hostname idn-hostname ipv4 ipv6 uri uri-reference iri iri-reference uuid uri-template json-pointer relative-json-pointer regex`) and outside `int32 int64 float double`. |
| JSCH-12 (key walk) | A keyword at a schema position that is not in the 2020-12 vocabulary list held by the script and fails `^x-[a-z0-9]+(-\|$)`. Keys inside `properties`, `$defs`, `enum`, `const`, `default` and `examples` are names or values, never keywords. |
| JSCH-14 | The root lacks `title` or `description`; a property, or a `oneOf`/`anyOf` member with `const` or `enum`, lacks a non-empty `description`; coverage (described over describable) is below the entry's `description_percent` (default 100). Prints `info: JSCH-14 coverage <n>%` per schema. |
| JSCH-18 (profile) | Class `llm-portable`: a keyword outside `type properties required additionalProperties items enum anyOf $defs $ref title description minItems format`; `additionalProperties` other than `false`; a root that is not `type: object` or has `anyOf`; a property missing from its object's `required`; a `null` type; `anyOf` beside `type` or `properties`; a `const`; `minItems` other than 0 or 1; `format` other than `date-time`, `date`, `time`; a non-local or recursive `$ref`; nesting deeper than 10. |
| JSCH-22 (static root) | The root has none of `type`, `properties`, `$ref`, `oneOf`, `anyOf`, and no root `$comment` naming its entry pointers. |
| JSCH-23 (local refs) | A local `$ref` that does not resolve, or a relative file `$ref` whose file is absent. An absolute `http(s)` `$ref` prints `did not run: JSCH-23 (network)`. |
| JSCH-24 | Two members of one `enum` are equal after lowercasing and removing `-`, `_` and spaces. |
| JDOC-NAME-01 (schema) | A property name, or a string `enum` or `const` value, fails `^[a-z][a-z0-9]*(_[a-z][a-z0-9]*)*$`. |
| JDOC-NAME-06 (schema) | A `oneOf` or `anyOf` whose arms are objects has an arm without a `type` property holding `const` (or a one-member `enum`) and listing `type` in `required`; or the arms discriminate on `kind`. |
| JDOC-NAME-08 (suffix) | An array property name ends `_list`, `_array`, `List` or `Array`. |
| JDOC-NAME-10 | A boolean property name starts `is_`, `has_`, `can_` or `should_`; or starts `no_` while `--no-<rest with - for _>` is neither a `[[flag]]` name nor in `orphans_allow`. |
| JDOC-NAME-13 | A property with `format: date-time` does not end `_at`; one with `format: date` does not end `_date`; a property ending `_at` is neither `format: date-time` nor a `$ref` to a node that is. |
| JDOC-NAME-14 (schema) | One schema file holds `format: date-time` on more than one node (properties must `$ref` the one timestamp definition). |
| JDOC-NAME-15 (schema) | A property ending `_ms` is not `type: integer` with `minimum` 0 or more; a string with `format: duration` in an `output` or `wire` class schema. |
| JDOC-NAME-16 | An integer or number property whose name ends in none of `_bytes _ms _seconds _days _count _bp _ppm _percent` and is not in `[json].unitless_keys`; or a name starting `num_`. |
| JDOC-NAME-18 | An integer node (including `["integer","null"]`) without `const`, `enum` or a `format` in `int8 int16 int32 uint8 uint16 uint32` has no `maximum` or `exclusiveMaximum` of 9007199254740991 or less, or no `minimum` of -9007199254740991 or more. |
| JDOC-NAME-23 | A property matching a `[[term]].canonical` pattern whose term has a `type_ref` is not a `$ref` to a definition named `type_ref`; or one key maps to two different `$ref` targets across the manifest. |
| JDOC-SHAPE-02 (schema) | A `role = "report"` root has exactly one array property, no other non-envelope property (envelope: `schema_version`, `truncated`, `total`, `total_exact`, `next_cursor`, `warnings`, `dry_run`), and that array is not named `items`. |
| JDOC-SHAPE-03 (CONSIDER) | `info:` note for a `command` property on a `role = "report"` root. |
| JDOC-SHAPE-08 (writer schema) | In a `wire` or `lock` class schema, an array property is not in `required`, or is nullable. |
| JDOC-SHAPE-09 (writer schema) | In a `wire` or `lock` class schema, a boolean or `_count` property is not in `required`. |
| JDOC-SHAPE-15 (schema) | A `next_cursor` property is not a string with `minLength` 1, or is nullable. |
| JDOC-SHAPE-16 (schema) | A root with a `dry_run` property also has a nested `dry_run` property. |
| JDOC-SHAPE-25 (schema) | A `role = "error"` schema has a `null` type or arm anywhere; or its `error` object does not declare `kind`, `message`, `retryable` and `context`, or declares `exit` or `code`. |
| JDOC-SHAPE-29 (schema) | A `role = "report"` root declares a property `error`. |
| JDOC-EVO-02 | A root with `schema_version` does not pin it as `{"type": "integer", "const": N}`; a `borrowed` schema may use a one-member `enum`. |
| JDOC-EVO-08 (marking) | `deprecated: true` without a description matching `(?i)^\[?deprecated\]?[:.]? .*(use\|instead)`, or such a description without `deprecated: true`. |
| JDOC-EVO-28 (schema) | A `capabilities` property is not an array of strings, or its items carry an `enum`. |
| SEAM-03 | A `role = "config"` schema has a property name that fails the snake regex, or two names that collide after lowercasing and removing `-` and `_`. |
| SEAM-04 (schema) | A `role = "config"` property name matches `(^\|[-_.])no[-_]` and its flag `--no-...` is not in `orphans_allow`. |
| FAM-VOC-03 (schema keys) | A property name matches a `[[term]].forbidden` regex. |
| FAM-VOC-20 | A `*_url` property lacks `format: uri`; a `*_ref` property is not `type: object`; a `*_path` or `*_dir` property is a bare `{"type": "string"}` instead of a `$ref`. |
| FAM-GATE-14 (manifest) | A `*.schema.json` file under the contract's directory that the manifest does not list and no `ignore` glob matches; or an `input` or `both` entry whose root is not closed and has no `reader`. |

**Does not decide.** Instance validity (no validator ships; JSCH-07, JSCH-17 and FAM-GATE-19 need a pinned external one), Ajv compilation (JSCH-12 second half), remote `$ref` resolution, generated-golden equality (JSCH-06), change over time (`schema_diff.py`).

### schema_diff.py

**Purpose.** Classify every change between the release baseline and the current schemas per direction, and red each change the ledger does not acknowledge.

**Invocation.**

```text
schema_diff.py --contract PATH --baseline DIR [--ledger PATH]
               [--format plain|json] [--json] [--must-only]
schema_diff.py --self-test
```

**Inputs.** `--contract` (required) lists the current schemas. `--baseline` (required) is the committed release directory: `contract.toml` plus each schema under the same relative path, and `RELEASE`. A missing baseline directory exits 2. A manifest entry with no baseline file is a new document: every change is INFO and JDOC-EVO-09 applies. The ledger `document` name is the entry's `document`. Pointers are RFC 6901 into the baseline schema for a removal or change, into the current schema for an addition.

**Algorithm.** Normalise first (FAM-GATE-32): pair `$ref` targets and memoise each pair; merge "property added" with "became required" into one change; when the current node wraps the baseline node as one arm of `oneOf` or `anyOf`, diff only the other arms, as additions. Pair `oneOf` and `anyOf` arms by `$ref` target, `const`, `enum`, or `type` plus property names (FAM-GATE-33). Walk only the allowlisted keywords (`type properties required additionalProperties unevaluatedProperties items prefixItems enum const oneOf anyOf allOf not $ref $defs minimum maximum exclusiveMinimum exclusiveMaximum minLength maxLength minItems maxItems pattern format uniqueItems propertyNames default deprecated description title examples $schema $id $comment`, and every `x-` keyword as an annotation); any other keyword is U01. Give each change a verdict per column: output `L(new) ⊆ L(old)` from Table 1 (rows O1 to O36) and input `L(old) ⊆ L(new)` from Table 2 (rows I1 to I31) of `clijson-deterministic-checks/followup-schema-diff-directions.md`; copy both tables into the script as data. A `both` entry takes the worse column per change (FAM-GATE-34). Attribute each change to every root that reaches the node (`subjects`).

| Code | Change | Column | Rule of the finding |
|---|---|---|---|
| B01 | root removed | output | JDOC-EVO-05 |
| B02 | property removed (deprecated in the baseline) | output | JDOC-EVO-05 |
| B02 | property removed (not deprecated in the baseline) | output | JDOC-EVO-08 |
| B03 | required became optional | output | JDOC-SHAPE-11 |
| B04 | type set widened, narrowed or made incomparable | output | JDOC-EVO-05 |
| B05 | enum value or `oneOf` arm removed (under `/error/kind` or `/error/detail`: JDOC-SHAPE-26) | output | JDOC-EVO-05 |
| B06 | bound loosened or tightened | output | JDOC-EVO-05 |
| B07 | opaque leaf became structured, or the reverse | output | JDOC-EVO-05 |
| B08 | enum entry renamed | output | JDOC-EVO-05 |
| B09 | enum value or union arm added to an output enum the baseline did not mark open (`x-extensible-enum: true` or `[json].enums_open`) | output | JDOC-EVO-16 |
| B10 | property added under a closed output node | output | JDOC-EVO-07 |
| B11 | `null` added to or removed from a type | both | JDOC-SHAPE-11 |
| B12 | `requires` property added | both | JDOC-EVO-29 |
| IN-01 | required property added, or optional became required, without `default` | input | JDOC-EVO-05 |
| IN-02 | property removed while the node is closed or `reader = "strict"` | input | JDOC-EVO-05 |
| IN-03 | type narrowed or changed incompatibly | input | JDOC-EVO-05 |
| IN-04 | enum value removed | input | JDOC-EVO-05 |
| IN-05 | bound tightened or added, or `pattern` added | input | JDOC-EVO-05 |
| IN-06 | `default` added, changed or removed | input | JDOC-EVO-05 |
| IN-07 | optional property added: SAFE when closed or strict; UNDECIDABLE when open with no `reader` | input | JDOC-EVO-05 |
| U01 | keyword outside the allowlist | both | FAM-GATE-15 |
| U02 | `pattern` changed | both | FAM-GATE-02 |
| U03 | `format` changed | both | FAM-GATE-02 |
| U04 | `additionalProperties` changed between boolean and schema | both | FAM-GATE-02 |
| U05 | unpairable arms, or a non-disjoint `oneOf` arm added on input | both | FAM-GATE-02 |
| U06 | `unevaluatedProperties` beside `allOf` or `$ref` changed | both | FAM-GATE-02 |
| U07 | `$schema` dialect changed | both | FAM-GATE-02 |
| C01 | the entry's `direction` or `reader` changed in `contract.toml` | n/a | FAM-GATE-14 |
| D01 | `description` or `title` changed | n/a | FAM-GATE-17 |

A change whose verdict is SAFE is counted and never reported. Rows B09 to B12, U02 to U07 and C01 are new in this contract; their verdicts come from the research tables and rules named in the last column.

| Rule | Decides |
|---|---|
| JDOC-EVO-05 | Per root: `current marker == baseline marker + 1` when a BREAKING change or a `semantic` ledger row hits the root, else `current == baseline`. Also every unacknowledged change in its rows above. |
| JDOC-EVO-07, JDOC-EVO-08 (removal), JDOC-EVO-16, JDOC-EVO-29 (diff), JDOC-SHAPE-11, JDOC-SHAPE-26 (diff), JDOC-SHAPE-31 | Unacknowledged changes of their codes above. JDOC-SHAPE-31: a B02 under `/error/context` of a `role = "error"` schema. |
| JDOC-EVO-09 | A new document's root marker is not 1. |
| JSCH-03 | A `published` schema with a BREAKING change keeps the `v<N>` of its `$id`, or one without changes others it. |
| FAM-GATE-02 (undecidable stays red) | U02 to U07 without a ledger row. |
| FAM-GATE-14 (direction change) | C01 without a ledger row. |
| FAM-GATE-15 | U01 without a ledger row; the self-test asserts keywords read equal the raw keyword count of both documents. |
| FAM-GATE-16 | Shared ledger join. |
| FAM-GATE-17 (schema) | D01 without a `doc` or `semantic` row. |
| FAM-GATE-21 (schema) | As in `surface_diff.py`, with `KNOWN-MISSES.md` in the baseline directory. |
| FAM-GATE-22 (corpus) | The self-test has a red case for every code and every UNDECIDABLE cause. |
| FAM-GATE-32, FAM-GATE-33, FAM-GATE-34 | Implemented as above; each has the self-test cases `wrap_in_oneof`, `shared_def_one_finding`, `required_added_one_finding`, an overlapping arm (UNDECIDABLE), a `const` arm (SAFE), and a closed `both` entry with an added optional property (BREAKING). |

One verdict note per document and column: `verdicts: document=<d> direction=<output|input> safe=N breaking=N undecidable=N share=P%`, where share is undecidable over all non-DOC changes, rounded down, and `0%` with no changes.

**Does not decide.** Whether a meaning changed at an unchanged type (JDOC-EVO-06, JUDGE), whether a reader fills a `default`, cross-field rules, and SEAM-27's config, provenance and output spelling join.

### Not scripted

Every rule half that no script decides carries one code. The [Assignment index](#assignment-index) gives the code per rule.

| Code | Meaning | Where it lives |
|---|---|---|
| B | Binary behaviour probe: runs the tool with crafted argv, env or files and reads its behaviour. | The research probe text; a later version or the shipped `cli_matrix.py` and `json_output_check.py` style probes. |
| S | Source parse of the product's code. | A reviewer step in `checks.md`, with a portable grep where one exists. |
| G | Grep or git over the repository. | A portable block in `checks.md` (`git ls-files -z ... \| xargs -0 -r grep -H -n -e ...`). |
| F | Fixture probe that runs the tool's own reader on a mutated document. | The tool's own test suite; the fixture recipe goes in `versioning.md`. |
| H | HTTP or MCP probe. | Out of scope for a stdlib, offline check. |
| V | Needs a pinned external validator (`check-jsonschema==0.40.0`, or Ajv). | A pinned command in `checks.md` (FAM-GATE-11). |
| T | Decided by the catalog's test suite over the check scripts themselves. | `tests/test_clijson_checks.py`. |
| J | JUDGE: a named reading heuristic. | The depth file of the rule; the report line is `unverified: reading heuristic <RULE>`. |
| P | A pointer or a process rule with nothing to compute. | The owning rule. |
| X | Scriptable, deferred past 0.1. | [Out of scope for version 0.1](#out-of-scope-for-version-01). |

### Assignment index

Every minted rule of the ten topics, except the rows the topic files retire, merge or reduce to a cross-reference (ARGS-VAL-09, 25; ARGS-CMD-21; ARGS-EVO-19; JDOC-NAME-03, 04, 07, 24, 28, 29; JDOC-SHAPE-07, 28, 33, 34; JDOC-EVO-15, 18, 25, 26; SEAM-19; FAM-VOC-04a, 08, 17, 21; FAM-GATE-09, 13, 24). A rule with two halves names each half once. No half has two owners.

**ARGS-VAL** (value grammar)

| Rule | Script | Not scripted |
|---|---|---|
| ARGS-VAL-01 | `surface_lint` (dump) | B (argv probe) |
| ARGS-VAL-02 | `surface_lint` | none |
| ARGS-VAL-03 | `surface_lint` | none |
| ARGS-VAL-04 | `surface_lint` | none |
| ARGS-VAL-05 | `surface_lint` | none |
| ARGS-VAL-06 | `surface_lint` (dump) | S (field type) |
| ARGS-VAL-07 | none | J |
| ARGS-VAL-08 | `surface_lint` | none |
| ARGS-VAL-10 | `surface_lint` (dump) | B (operand probe) |
| ARGS-VAL-11 | none | J |
| ARGS-VAL-12 | `surface_lint` | none |
| ARGS-VAL-13 | `surface_lint` (dump) | S (source) |
| ARGS-VAL-14 | `surface_lint` (dump) | J (string domain) |
| ARGS-VAL-15 | none | B |
| ARGS-VAL-16 | none | B |
| ARGS-VAL-17 | `surface_lint` (dump) | B (case probe), G (ignore_case grep) |
| ARGS-VAL-18 | `surface_lint` (dump) | B (bare-number probe) |
| ARGS-VAL-19 | `surface_lint` | none |
| ARGS-VAL-20 | `surface_lint` (CONSIDER, info only) | none |
| ARGS-VAL-21 | none | B |
| ARGS-VAL-22 | none | B |
| ARGS-VAL-23 | `surface_lint` (dump) | S (source) |
| ARGS-VAL-24 | none | P (pointer to UX-CLI-11) |
| ARGS-VAL-26 | none | S |
| ARGS-VAL-27 | none | G |
| ARGS-VAL-28 | none | B |
| ARGS-VAL-29 | none | B |
| ARGS-VAL-30 | none | B |
| ARGS-VAL-31 | none | B |
| ARGS-VAL-32 | none | B |
| ARGS-VAL-33 | none | B |
| ARGS-VAL-34 | none | B |

**ARGS-CMD** (command shape)

| Rule | Script | Not scripted |
|---|---|---|
| ARGS-CMD-01 | `surface_lint` (dump) | J (named role) |
| ARGS-CMD-02 | `surface_lint` | none |
| ARGS-CMD-03 | `surface_lint` | none |
| ARGS-CMD-04 | `surface_lint` (screen) | J (single operand) |
| ARGS-CMD-05 | `surface_lint` (dump) | S (hand-coded relations), B (relation error text) |
| ARGS-CMD-06 | `surface_lint` | none |
| ARGS-CMD-07 | none | J (pre-filter feeds the reading) |
| ARGS-CMD-08 | none | J (pre-filter feeds the reading) |
| ARGS-CMD-09 | `surface_lint` | none |
| ARGS-CMD-10 | `surface_lint` | none |
| ARGS-CMD-11 | `surface_lint` (CONSIDER, info only) | none |
| ARGS-CMD-12 | `surface_lint` | none |
| ARGS-CMD-13 | `surface_lint` (dump) | S (hidden alias discovery) |
| ARGS-CMD-14 | none | B (mode flag), J (verb change) |
| ARGS-CMD-15 | none | B |
| ARGS-CMD-16 | `surface_lint` (flags) | J (twin test) |
| ARGS-CMD-17 | none | B |
| ARGS-CMD-18 | none | B (gate exit), J (verdict purpose) |
| ARGS-CMD-19 | none | B |
| ARGS-CMD-20 | `surface_lint` (dump) | none |
| ARGS-CMD-22 | none | B |
| ARGS-CMD-23 | none | B |
| ARGS-CMD-24 | none | B |
| ARGS-CMD-25 | none | B |

**ARGS-EVO** (surface evolution)

| Rule | Script | Not scripted |
|---|---|---|
| ARGS-EVO-01 | `surface_diff` (diff and ledger) | G (commit marker) |
| ARGS-EVO-02 | `surface_diff` | none |
| ARGS-EVO-03 | `surface_diff` | none |
| ARGS-EVO-04 | `surface_diff` | none |
| ARGS-EVO-05 | `surface_diff` (baseline and retirements) | X (all tagged dumps) |
| ARGS-EVO-06 | none | B |
| ARGS-EVO-07 | `surface_lint` (dump) | S (source) |
| ARGS-EVO-08 | none | B |
| ARGS-EVO-09 | `surface_diff` (dump) | G (git tags), J (window exception) |
| ARGS-EVO-10 | `surface_diff` (version vs class) | G (policy text) |
| ARGS-EVO-11 | none | G |
| ARGS-EVO-12 | none | B |
| ARGS-EVO-13 | `surface_lint` | none |
| ARGS-EVO-14 | none | G |
| ARGS-EVO-15 | `surface_lint` (dump) | B (warning probe) |
| ARGS-EVO-16 | none | G |
| ARGS-EVO-17 | none | J |
| ARGS-EVO-18 | none | J |
| ARGS-EVO-20 | none | G |
| ARGS-EVO-21 | none | G |
| ARGS-EVO-22 | `surface_diff` | none |
| ARGS-EVO-23 | none | J |

**JDOC-NAME** (naming and encoding)

| Rule | Script | Not scripted |
|---|---|---|
| JDOC-NAME-01 | `schema_lint` (schema) | S (source) |
| JDOC-NAME-02 | `surface_lint` (registry) | G (ledger diff) |
| JDOC-NAME-05 | none | J |
| JDOC-NAME-06 | `schema_lint` (schema) | S (source) |
| JDOC-NAME-08 | `schema_lint` (suffix) | J (plurality) |
| JDOC-NAME-09 | none | J |
| JDOC-NAME-10 | `schema_lint` | none |
| JDOC-NAME-11 | none | J |
| JDOC-NAME-12 | `json_sample_lint` (samples) | G (committed JSON) |
| JDOC-NAME-13 | `schema_lint` | none |
| JDOC-NAME-14 | `schema_lint` (schema) | S (source) |
| JDOC-NAME-15 | `json_sample_lint` (sample), `schema_lint` (schema) | none |
| JDOC-NAME-16 | `schema_lint` | none |
| JDOC-NAME-17 | `json_sample_lint` (samples) | S (source) |
| JDOC-NAME-18 | `schema_lint` | none |
| JDOC-NAME-19 | none | J |
| JDOC-NAME-20 | `json_sample_lint` (sample) | S (allow_nan source) |
| JDOC-NAME-21 | `json_sample_lint` | none |
| JDOC-NAME-22 | `json_sample_lint` | none |
| JDOC-NAME-23 | `schema_lint` | none |
| JDOC-NAME-25 | `json_sample_lint` (portable class) | J (portability) |
| JDOC-NAME-26 | none | B |
| JDOC-NAME-27 | `json_sample_lint` | none |
| JDOC-NAME-30 | none | J |
| JDOC-NAME-31 | `json_sample_lint` | none |
| JDOC-NAME-32 | none | J (candidates only) |

**JDOC-SHAPE** (presence and document shape)

| Rule | Script | Not scripted |
|---|---|---|
| JDOC-SHAPE-01 | `json_sample_lint` | none |
| JDOC-SHAPE-02 | `schema_lint` (schema) | J (homogeneous sequence) |
| JDOC-SHAPE-03 | `schema_lint` (CONSIDER, info only) | none |
| JDOC-SHAPE-04 | `surface_lint` (dump) | J (stdout bytes) |
| JDOC-SHAPE-05 | `surface_lint` (registry) | none |
| JDOC-SHAPE-06 | `json_sample_lint` (omit policy) | S (serde attributes) |
| JDOC-SHAPE-08 | `json_sample_lint` (sample), `schema_lint` (writer schema) | none |
| JDOC-SHAPE-09 | `schema_lint` (writer schema) | S (source) |
| JDOC-SHAPE-10 | none | J |
| JDOC-SHAPE-11 | `schema_diff` | none |
| JDOC-SHAPE-12 | `json_sample_lint` (cases) | J (name or set) |
| JDOC-SHAPE-13 | none | B (partial result), J (empty or failed) |
| JDOC-SHAPE-14 | none | B |
| JDOC-SHAPE-15 | `schema_lint` (schema) | B (pagination walk) |
| JDOC-SHAPE-16 | `schema_lint` (schema) | B (pair run) |
| JDOC-SHAPE-17 | `json_sample_lint` (bytes) | B (pty) |
| JDOC-SHAPE-18 | `json_sample_lint` (sorted mode) | none |
| JDOC-SHAPE-19 | none | B |
| JDOC-SHAPE-20 | none | B |
| JDOC-SHAPE-21 | none | J |
| JDOC-SHAPE-22 | `json_sample_lint` (stream) | B (killed stream) |
| JDOC-SHAPE-23 | `json_sample_lint` | none |
| JDOC-SHAPE-24 | `json_sample_lint` | none |
| JDOC-SHAPE-25 | `json_sample_lint` (sample), `schema_lint` (schema) | none |
| JDOC-SHAPE-26 | `json_sample_lint` (sample), `schema_diff` (diff) | none |
| JDOC-SHAPE-27 | `json_sample_lint` (presence) | J (single source) |
| JDOC-SHAPE-29 | `json_sample_lint` (sample), `schema_lint` (schema) | none |
| JDOC-SHAPE-30 | `json_sample_lint` (cases) | none |
| JDOC-SHAPE-31 | `schema_diff` (context keys) | J (message) |
| JDOC-SHAPE-32 | none | H |
| JDOC-SHAPE-35 | none | J (who re-serializes), G (grep and ledger) |

**JDOC-EVO** (versioning and evolution)

| Rule | Script | Not scripted |
|---|---|---|
| JDOC-EVO-01 | `json_sample_lint` | none |
| JDOC-EVO-02 | `schema_lint` | none |
| JDOC-EVO-03 | none | J |
| JDOC-EVO-04 | none | B |
| JDOC-EVO-05 | `schema_diff` | none |
| JDOC-EVO-06 | none | J |
| JDOC-EVO-07 | `schema_diff` | none |
| JDOC-EVO-08 | `schema_lint` (marking), `schema_diff` (removal) | none |
| JDOC-EVO-09 | `schema_diff` | none |
| JDOC-EVO-10 | none | X |
| JDOC-EVO-11 | none | B |
| JDOC-EVO-12 | none | G |
| JDOC-EVO-13 | none | F |
| JDOC-EVO-14 | none | F |
| JDOC-EVO-16 | `schema_diff` | none |
| JDOC-EVO-17 | none | F |
| JDOC-EVO-19 | none | J |
| JDOC-EVO-20 | none | F |
| JDOC-EVO-21 | none | F |
| JDOC-EVO-22 | none | F |
| JDOC-EVO-23 | none | F |
| JDOC-EVO-24 | none | F |
| JDOC-EVO-27 | none | X |
| JDOC-EVO-28 | `schema_lint` (schema) | F (fixture) |
| JDOC-EVO-29 | `json_sample_lint` (sample), `schema_diff` (diff) | F (fixture) |
| JDOC-EVO-30 | none | J |
| JDOC-EVO-31 | none | F |

**JSCH** (schema authoring)

| Rule | Script | Not scripted |
|---|---|---|
| JSCH-01 | `schema_lint` | none |
| JSCH-02 | `schema_lint` (schema) | B (help walk) |
| JSCH-03 | `schema_diff` | none |
| JSCH-04 | none | H |
| JSCH-05 | none | S |
| JSCH-06 | none | X |
| JSCH-07 | none | V |
| JSCH-08 | `schema_lint` (by class) | J (class choice) |
| JSCH-09 | `schema_lint` | none |
| JSCH-10 | `schema_lint` | none |
| JSCH-11 | `schema_lint` | none |
| JSCH-12 | `schema_lint` (key walk) | V (Ajv compile) |
| JSCH-13 | none | B |
| JSCH-14 | `schema_lint` | none |
| JSCH-15 | none | P (pointer to SRF-03) |
| JSCH-16 | none | J |
| JSCH-17 | none | V |
| JSCH-18 | `schema_lint` (profile) | X (derived equality) |
| JSCH-19 | none | H |
| JSCH-22 | `schema_lint` (static root) | none |
| JSCH-23 | `schema_lint` (local refs) | H (remote refs) |
| JSCH-24 | `schema_lint` | none |
| JSCH-25 | none | S |

**SEAM** (flag, env and config seam)

| Rule | Script | Not scripted |
|---|---|---|
| SEAM-01 | `surface_lint` | none |
| SEAM-02 | `surface_lint` (dump) | J (stem-twin) |
| SEAM-03 | `schema_lint` | none |
| SEAM-04 | `schema_lint` (schema) | B (probe) |
| SEAM-05 | none | B |
| SEAM-06 | none | B |
| SEAM-07 | none | B |
| SEAM-08 | none | B |
| SEAM-09 | none | B |
| SEAM-10 | none | B |
| SEAM-11 | none | S |
| SEAM-12 | none | B |
| SEAM-13 | none | B |
| SEAM-14 | none | X |
| SEAM-15 | none | B |
| SEAM-16 | `surface_lint` (help) | S (source) |
| SEAM-17 | none | B |
| SEAM-18 | none | B |
| SEAM-20 | `surface_lint` (shape) | B (mode probe) |
| SEAM-21 | `surface_lint` | none |
| SEAM-22 | `surface_lint` (dump) | B (-o json probe) |
| SEAM-23 | none | B |
| SEAM-24 | `surface_lint` (dump) | B (--fields probe) |
| SEAM-25 | none | S (source), J (producer pipe) |
| SEAM-26 | none | B |
| SEAM-27 | none | X |
| SEAM-28 | none | B (probe), J (JSON counterpart) |

**FAM-VOC** (family vocabulary)

| Rule | Script | Not scripted |
|---|---|---|
| FAM-VOC-01 | `surface_lint` (registry) | none |
| FAM-VOC-02 | `surface_lint` | none |
| FAM-VOC-03 | `surface_lint` (flags), `json_sample_lint` (sample keys), `schema_lint` (schema keys) | none |
| FAM-VOC-04b | `surface_lint` | none |
| FAM-VOC-05 | `surface_lint` (dump) | B (-v probe) |
| FAM-VOC-06 | `surface_lint` | none |
| FAM-VOC-07 | `surface_lint` (dump) | J (whose file) |
| FAM-VOC-09 | `surface_lint` (help) | B (stale lock), J (lock meaning) |
| FAM-VOC-10 | none | B (rejection paths), G (wrapper grep) |
| FAM-VOC-11 | none | T |
| FAM-VOC-12 | `surface_lint` | none |
| FAM-VOC-13 | none | G (registry in the diff), J (same concept) |
| FAM-VOC-14 | none | X |
| FAM-VOC-15 | `json_sample_lint` | none |
| FAM-VOC-16 | `json_sample_lint` | none |
| FAM-VOC-18 | none | J |
| FAM-VOC-19 | none | P (covered by FAM-VOC-02 and 03), J (one concept) |
| FAM-VOC-20 | `schema_lint` | none |
| FAM-VOC-22 | `surface_lint` | none |
| FAM-VOC-23 | `surface_lint` (presence) | B (no-input probe) |
| FAM-VOC-24 | `surface_lint` | none |
| FAM-VOC-25 | `surface_lint` (registry) | J (letter census) |
| FAM-VOC-26 | `surface_lint` | none |

**FAM-GATE** (deterministic checks)

| Rule | Script | Not scripted |
|---|---|---|
| FAM-GATE-01 | `surface_lint` | none |
| FAM-GATE-02 | `schema_diff` (undecidable stays red) | T (output grammar) |
| FAM-GATE-03 | none | G |
| FAM-GATE-04 | none | P (CI wiring) |
| FAM-GATE-05 | `shared block` | none |
| FAM-GATE-06 | `surface_lint` | none |
| FAM-GATE-07 | `shared block` (strict_loads) | T (AST of gate sources) |
| FAM-GATE-08 | `json_sample_lint` | none |
| FAM-GATE-10 | none | T |
| FAM-GATE-11 | none | G |
| FAM-GATE-12 | none | G |
| FAM-GATE-14 | `schema_lint` (manifest), `schema_diff` (direction change) | none |
| FAM-GATE-15 | `schema_diff` | none |
| FAM-GATE-16 | `shared block` | none |
| FAM-GATE-17 | `surface_diff` (surface), `schema_diff` (schema) | none |
| FAM-GATE-18 | none | G |
| FAM-GATE-19 | none | V |
| FAM-GATE-20 | none | B |
| FAM-GATE-21 | `surface_diff` (surface), `schema_diff` (schema) | none |
| FAM-GATE-22 | `schema_diff` (corpus), `surface_diff` (corpus) | none |
| FAM-GATE-23 | none | T |
| FAM-GATE-25 | `surface_lint` (dump check), `surface_dump` (writer) | none |
| FAM-GATE-26 | `surface_dump` | none |
| FAM-GATE-27 | none | X |
| FAM-GATE-28 | `surface_dump` | none |
| FAM-GATE-29 | `surface_dump` | none |
| FAM-GATE-30 | `surface_dump` (help layouts and argparse AST) | X (captures) |
| FAM-GATE-31 | `surface_lint` (provenance spot check) | J (name-to-type) |
| FAM-GATE-32 | `schema_diff` | none |
| FAM-GATE-33 | `schema_diff` | none |
| FAM-GATE-34 | `schema_diff` | none |
| FAM-GATE-35 | none | J |

## Shared command-line contract

The scripts are a tool family of their own. They obey the rules they check: one spelling per flag (FAM-VOC-02), `--format plain|json` once (SEAM-20, SEAM-21), no abbreviations, one value per flag occurrence (ARGS-VAL-12), lowercase choices (ARGS-VAL-17), `<DURATION>` for time (ARGS-VAL-18), and the usage exit code 2 of the Python runtime row of `[exit.usage]`.

### Flags

Every check script (all but `surface_dump.py`) takes the shared flags through `add_common` from the shared block, and adds only its own flags after them.

| Flag | Value | Meaning |
|---|---|---|
| `--format FORMAT` | `plain` (default) or `json` | Report format. Defined once, never per subcommand. |
| `--json` | none | Exact alias of `--format json`. With `--format plain` it is a usage error. |
| `--must-only` | none | Report SHOULD findings, exit 1 only on a MUST finding. Never hides a finding. |
| `--vocabulary PATH` | file path | The family registry. Absent: registry rules print `did not run: <RULE> (registry)`, and every tool counts as family. |
| `--exemptions PATH` | file path | `exemptions.toml`. Absent: no finding is silenced and FAM-GATE-05 does not run. |
| `--today YYYY-MM-DD` | ISO date | Clock for `expires_on`. Default: the system date. A test passes it, so a fixture never expires. |
| `--self-test` | none | Run the bundled fixtures (section [Self-test and fixtures](#self-test-and-fixtures)) and ignore every other input. |

Script-specific flags in this contract and nowhere else:

| Flag | Scripts | Value |
|---|---|---|
| `--extractor KIND` | `surface_dump.py` | `help` or `argparse-ast`; written to the dump as `help` and `argparse_ast` (ARGS-VAL-17: the CLI spelling uses `-`, the JSON spelling `_`) |
| `--layout LAYOUT` | `surface_dump.py` | `auto` (default), `clap`, `argparse`, `cobra` |
| `--help-flag FLAG` | `surface_dump.py` | the help flag to send; default `--help` |
| `--max-nodes N` | `surface_dump.py` | integer 1 to 10000; default 400 |
| `--timeout DURATION` | `surface_dump.py`, `json_sample_lint.py` | `<n>ms`, `<n>s`, `<n>m`; default `10s`; a bare number is a usage error |
| `--retirements PATH` | `surface_dump.py` | `retirements.toml` |
| `--tool NAME` | `surface_dump.py`, `json_sample_lint.py` | the tool's name as in `[[tool]].name` |
| `-o, --output PATH` | `surface_dump.py` | `-` (default) is stdout |
| `--baseline PATH` | `surface_diff.py` (a dump file), `schema_diff.py` (a directory) | required |
| `--ledger PATH` | `surface_diff.py`, `schema_diff.py` | `ledger.toml` |
| `--contract PATH` | `schema_lint.py`, `schema_diff.py` | `contract.toml` |
| `--cases PATH` | `json_sample_lint.py` | `cases.toml` |
| `--surface PATH` | `json_sample_lint.py` | a `surface.json` for FAM-GATE-08 |

`surface_dump.py` takes `--vocabulary` and `--self-test` with the shared meaning, and no `--format`, `--json`, `--must-only`, `--exemptions` or `--today`: it writes one document and decides no rule.

### Parser settings

- Build the parser with the shared `Parser` class. It forces `allow_abbrev=False` (`--form` is never `--format`) and raises `Usage` instead of printing and exiting.
- Choices are lowercase and closed: `choices=(...)` on every enumerated flag.
- Operands are `nargs="*"` file paths (`type=pathlib.Path`), except the binary after `--`. A script that runs a binary takes it after `--` as `BIN [ARG...]` and passes the list unchanged as argv; it never joins it into a shell string.
- A flag value never starts with `-` by accident: no `allow_hyphen_values` anywhere.
- The module docstring is the help description. Its first line says what the script decides; it states "fails on MUST and SHOULD; --must-only fails on MUST only" (FAM-GATE-04). `--help` exits 0.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Clean: every rule that ran found nothing gating. `did not run` lines may still be present. |
| 1 | Findings: at least one MUST finding, or a SHOULD finding without `--must-only`. Stale exemptions and stale ledger rows are findings. `surface_dump.py`: the dump is written but capped or rows dropped. |
| 2 | Usage error, unreadable or broken input file (registry, exemptions, ledger, contract, dump, baseline), no rule ran at all, or a crash (error kind `internal`). |

A missing input is never a pass. A file operand that does not exist is exit 2. A rule whose input is absent prints in `did not run` and contributes nothing to the exit code, but when every rule of the script lacks its input, `Report.emit` raises `Usage` and the script exits 2. A crash never exits 1: `run` maps any exception to 2, so a bug in a check never reads as "findings".

### Streams

| Stream | Plain mode | JSON mode |
|---|---|---|
| stdout | the report (order below), or nothing on exit 2 | one findings document; on exit 2 the error document below |
| stderr | `<prog>: error: <message>` on exit 2, nothing else | the same line on exit 2, nothing else |

`surface_dump.py` writes the dump to stdout (or `-o`) and the fidelity line to stderr.

On exit 2 in JSON mode, stdout carries the family error document (JDOC-SHAPE-25). JSON mode after a parse failure is found by a bounded scan of argv for `--json`, `--format json` or `--format=json` that stops at `--` (SEAM-20).

```json
{
  "schema_version": 1,
  "command": "",
  "exit_code": 2,
  "error": {
    "kind": "usage_error",
    "message": "unrecognized arguments: --bogus",
    "retryable": false,
    "context": {}
  }
}
```

`error.kind` is `usage_error` for a bad invocation, `invalid_input` for a broken input file or "no rule ran", and `internal` for a crash.

### Report order (plain)

1. `fidelity: <line>`, one line per surface dump read, or one `extractor=files(<label>,-)` line for a run over plain files.
2. Findings, sorted (section [Finding record](#finding-record)).
3. Notes, in this order: `exempt:`, `acknowledged:`, `absent:`, `unverified:`, `info:`, `verdicts:`.
4. `skipped: <path> (<reason>)` for each input left out on purpose (a borrowed format).
5. `ran: <RULE>, <RULE>, ...` sorted, or `ran: none`.
6. `did not run: <RULE> (<input>); <RULE> (<input>)` sorted, or `did not run: none`.

The `ran` and `did not run` lines are always the last two lines, also on a clean run (FAM-GATE-02). A rule is in `ran` when it was evaluated over at least one input, with or without findings; call `Report.checked(rule)` at that point. A rule in `ran` never also appears in `did not run`. The input names in `did not run` are fixed words: `registry`, `exemptions`, `ledger`, `contract`, `baseline`, `cases`, `surface`, `exit code`, `field <name> lost`, `field <name> not looked at`, `field <name> not comparable`, `network`, `schema`.

The fidelity line grammar is the FAM-GATE-02 line, produced by `fidelity_line` from the dump's `extractor` object; it always matches `^fidelity: .* \| walked .* \| recovers=.* \| lost=.* \| suspect .* \| crosscheck=`. A script never writes this line by hand.

### Scope and notes

- **Family and foreign.** A tool listed in `[[tool]]` is family. A tool not listed is foreign: a hit becomes an `info:` note naming the tool, never a finding. Without `--vocabulary`, every tool is family.
- **CONSIDER rules** print `info:` notes only.
- **JUDGE halves** print `unverified: <RULE> <candidate>` notes when the script can name a candidate, otherwise nothing.
- **absent** notes name a rule input that the tool does not have at all, such as a tool with no `--format` for SEAM-21 (`absent: SEAM-21 mytool has no --format`).
- **Borrowed formats** (`[json].mirrors`, a contract entry with `borrowed`) are listed under `skipped` and checked for nothing but parse errors.

## Finding record

### Plain line

```text
<location>: <RULE> <SEVERITY>: <message>
```

| Part | Value |
|---|---|
| location, surface finding | `<tool> <command path>[ <flag>]`; a root flag is `<tool> <flag>` |
| location, document finding | `<path>[:<line>[:<column>]][#<pointer>]` |
| RULE | the rule ID, for example `FAM-VOC-05` |
| SEVERITY | `MUST` or `SHOULD`, uppercase |
| message | one line; control characters escaped as `\xNN` by `one_line` |

`path` is relative to the working directory when the file is inside it, `/`-separated on every platform, never with a leading `./` (`display_path`). A message names the observed value and the expected one; it never repeats the location.

### JSON document

One object, `schema_version` first, then `findings`, then `skipped` (only when non-empty), then `notes`. This is the JDOC-SHAPE-23 record, with four optional location keys added for surface and pointer findings.

| Key | Type | Presence |
|---|---|---|
| `schema_version` | integer, `1` | always, first |
| `findings` | array of finding objects | always, possibly empty |
| `findings[].path` | string, the input file | always |
| `findings[].line`, `column` | integer, 1-based | only when known |
| `findings[].tool` | string | surface findings |
| `findings[].command` | string, the command path joined with spaces, `""` for the root | surface findings |
| `findings[].flag` | string, the long or short spelling | surface findings on an arg |
| `findings[].pointer` | string, RFC 6901 | document, schema and diff findings |
| `findings[].rule` | string | always |
| `findings[].severity` | `must` or `should`, lowercase | always |
| `findings[].message` | string, one line | always |
| `skipped` | array of `{path, reason}` | only when non-empty |
| `notes` | array of note objects | always |
| `notes[].type` | `fidelity`, `ran`, `did_not_run`, `exempt`, `acknowledged`, `absent`, `unverified`, `info`, `verdicts` | always |
| `notes[].rule` | string | every type but `fidelity` |
| `notes[].input` | string | `did_not_run` only |
| `notes[].path` | string | when the note is about one file |
| `notes[].message` | string | every type but `ran` and `did_not_run` |

Keys appear in the order of the table. Absent values are omitted, never `null` (JDOC-SHAPE-06 under the `omit` policy).

**Order.** Findings sort by `(path, line or 0, rule, message, column or 0, tool, command, flag, pointer)` in code-point order (JDOC-SHAPE-24 plus tie-breakers, so two runs give the same bytes). Notes: `fidelity` in read order, `ran` sorted, `did_not_run` sorted, then the rest by `(type order above, rule, path, message)`.

**Bytes.** UTF-8, `ensure_ascii=False`, 2-space indent while the document is at most 65536 bytes, compact separators above that, exactly one trailing `\n`, no BOM (JDOC-SHAPE-17). Written through `sys.stdout.buffer`, so the bytes do not depend on the platform's console encoding.

### Complete example

`surface_lint.py --exemptions exemptions.toml surfaces/mytool.json surfaces/git.json` without `--vocabulary`. One MUST finding, one SHOULD finding, one exempted finding, one foreign-tool note, one rule without its input. Exit 1.

Plain:

```text
fidelity: extractor=help(clap,--help) version=1.4.0 | walked nodes=3 invocations=3 seconds=0.12 capped=false | recovers=long,short,aliases,value_name,value_optional,repeatable,position,default_values,choices,env,summary,help | lost=value_type,required,conflicts,requirements,overrides,delimiter,hidden,deprecated,output_mode,exit_codes | suspect rows_dropped=1 classes=F3 prose_defaults=0 heuristic_choices=0 | crosscheck=none:nodes=0,only_there=0,only_here=0
mytool -v: FAM-VOC-05 MUST: -v takes a value; expected a switch with long --verbose
mytool package push --identifier: FAM-VOC-12 SHOULD: value name IDENTIFIER here, PACKAGE on package pull
exempt: FAM-VOC-06 package delete --force -> DECISION.md
info: FAM-VOC-12 git: --tags has 2 value names (foreign tool)
ran: FAM-GATE-05, FAM-VOC-05, FAM-VOC-06, FAM-VOC-12
did not run: FAM-VOC-04b (registry)
```

The same run with `--format json`:

```json
{
  "schema_version": 1,
  "findings": [
    {
      "path": "surfaces/mytool.json",
      "tool": "mytool",
      "command": "",
      "flag": "-v",
      "rule": "FAM-VOC-05",
      "severity": "must",
      "message": "-v takes a value; expected a switch with long --verbose"
    },
    {
      "path": "surfaces/mytool.json",
      "tool": "mytool",
      "command": "package push",
      "flag": "--identifier",
      "rule": "FAM-VOC-12",
      "severity": "should",
      "message": "value name IDENTIFIER here, PACKAGE on package pull"
    }
  ],
  "notes": [
    {
      "type": "fidelity",
      "message": "extractor=help(clap,--help) version=1.4.0 | walked nodes=3 invocations=3 seconds=0.12 capped=false | recovers=long,short,aliases,value_name,value_optional,repeatable,position,default_values,choices,env,summary,help | lost=value_type,required,conflicts,requirements,overrides,delimiter,hidden,deprecated,output_mode,exit_codes | suspect rows_dropped=1 classes=F3 prose_defaults=0 heuristic_choices=0 | crosscheck=none:nodes=0,only_there=0,only_here=0"
    },
    {
      "type": "ran",
      "rule": "FAM-GATE-05"
    },
    {
      "type": "ran",
      "rule": "FAM-VOC-05"
    },
    {
      "type": "ran",
      "rule": "FAM-VOC-06"
    },
    {
      "type": "ran",
      "rule": "FAM-VOC-12"
    },
    {
      "type": "did_not_run",
      "rule": "FAM-VOC-04b",
      "input": "registry"
    },
    {
      "type": "exempt",
      "rule": "FAM-VOC-06",
      "message": "package delete --force -> DECISION.md"
    },
    {
      "type": "info",
      "rule": "FAM-VOC-12",
      "path": "surfaces/git.json",
      "message": "git: --tags has 2 value names (foreign tool)"
    }
  ]
}
```

## surface.json

The surface dump is the one input of every argument rule. Its schema is `skills/cli-json-reference/checks/surface.schema.json` (JSON Schema 2020-12, written with this contract, checked with `uvx check-jsonschema==0.40.0 --check-metaschema` on 2026-12-11). Every script reads a dump through `load_surface`, which validates it with the shared subset validator and exits 2 on the first five errors. The schema uses only the keywords in `SUBSET_KEYWORDS`; a change to the schema that needs another keyword changes the shared block too.

### Shape

| Object | Required keys | Optional keys |
|---|---|---|
| root | `schema_version` (const 1), `tool`, `extractor`, `root` | `tool_version` (semver), `env_vars`, `exit_codes`, `retirements` |
| `extractor` | `kind`, `framework`, `recovered_fields`, `lost_fields` | `framework_version`, `help_flag`, `node_count`, `invocation_count`, `elapsed_ms`, `capped`, `suspect`, `crosscheck`; `kind` `help` or `help_completion` requires `help_flag`, `node_count`, `invocation_count` |
| `extractor.suspect` | none | `dropped_rows {f1_count, f2_count, f3_count}`, `prose_default_count`, `heuristic_choice_count` |
| `extractor.crosscheck` | `kind` (`none` or `fish_completion`) | `completion_only_count`, `help_only_count`, `completion_gap_count` |
| command | `path` (array of words, `[]` for the root), `args`, `commands` | `summary`, `aliases`, `hidden`, `deprecated`, `stability`, `output_mode`, `help_probe {exit_code, stream}`, `provenance` |
| arg | `id` | `long`, `short`, `aliases`, `value_name`, `value_type`, `value_optional`, `equals_required`, `repeatable`, `delimiter`, `arity {min, max}`, `position`, `passthrough`, `required`, `global`, `hidden`, `deprecated`, `stability`, `default_values`, `choices`, `env`, `config_key`, `negates`, `conflicts`, `requirements`, `overrides`, `hyphen_values_allowed`, `help`, `provenance` |
| `env_vars[]` | `name`, `source` (`native`, `prose`) | `flag`, `key` (the config key the variable backs) |
| `exit_codes[]` | `code` (0 to 255), `name` | none |
| `retirements[]` | `old`, `status` (`window`, `removed`) | `new`, `since`, `removal` (both required when `window`), `reason` |
| alias | `name` | `hidden` |

| Enumeration | Values |
|---|---|
| `extractor.kind` | `clap`, `help`, `help_completion`, `argparse_ast`, `argparse_runtime`, `click_info`, `commander_capture`, `cobra` |
| `value_type` | `bool`, `count`, `int`, `string`, `path`, `glob`, `regex`, `url`, `key_value`, `duration`, `instant`, `enum`, `identifier`, `platform` |
| provenance route | `native` (parser model), `help`, `completion`, `capture`, `prose`, `heuristic`, `registry` |
| `stability` | `stable`, `experimental` |
| `output_mode` | `report`, `report_then_fail`, `empty`, `passthrough`, `stream` |
| `arity` | `{min, max}`; `max` absent means unbounded |

**Rules of the format.**

- An arg is an operand when it has neither `long` nor `short`. Its `position` is 0-based among the command's operands.
- A list flag is its element `value_type` plus `repeatable: true` (FAM-VOC-02's one vocabulary).
- `provenance` maps a field name to its route. Every field present on a command or arg, except `id`, `path`, `args`, `commands`, `help_probe` and `provenance`, has a provenance entry (FAM-GATE-25). Confidence is the route: a value guessed from a bracket is `heuristic`, never a separate flag.
- `recovered_fields` names the fields the extractor reads on every node; `lost_fields` names the fields it cannot read. A field in `lost_fields` never appears on any node. A field in neither list was not looked at. A check script reads only fields in `recovered_fields` or from a `native` route.
- Ids are snake case and unique within one command. `negates`, `conflicts`, `requirements` and `overrides` hold ids of the same command.
- Arrays keep the tool's declaration order: args in help order, commands in help order. A diff pairs by key, never by index.

### Example

The dump a help walk writes for a three-node clap tool with one retirement window. It validates against `surface.schema.json`. Its fidelity line:

```text
fidelity: extractor=help(clap,--help) version=1.4.0 | walked nodes=3 invocations=3 seconds=0.12 capped=false | recovers=long,short,aliases,value_name,value_optional,repeatable,position,default_values,choices,env,summary,help | lost=value_type,required,conflicts,requirements,overrides,delimiter,hidden,deprecated,output_mode,exit_codes | suspect rows_dropped=1 classes=F3 prose_defaults=0 heuristic_choices=0 | crosscheck=none:nodes=0,only_there=0,only_here=0
```

```json
{
  "schema_version": 1,
  "tool": "mytool",
  "tool_version": "1.4.0",
  "extractor": {
    "kind": "help",
    "framework": "clap",
    "help_flag": "--help",
    "node_count": 3,
    "invocation_count": 3,
    "elapsed_ms": 120,
    "capped": false,
    "recovered_fields": ["long", "short", "aliases", "value_name", "value_optional", "repeatable", "position", "default_values", "choices", "env", "summary", "help"],
    "lost_fields": ["value_type", "required", "conflicts", "requirements", "overrides", "delimiter", "hidden", "deprecated", "output_mode", "exit_codes"],
    "suspect": {
      "dropped_rows": {"f1_count": 0, "f2_count": 0, "f3_count": 1},
      "prose_default_count": 0,
      "heuristic_choice_count": 0
    },
    "crosscheck": {"kind": "none"}
  },
  "root": {
    "path": [],
    "summary": "Manage packages",
    "help_probe": {"exit_code": 0, "stream": "stdout"},
    "args": [
      {
        "id": "format",
        "long": "--format",
        "value_name": "FORMAT",
        "default_values": ["plain"],
        "choices": ["plain", "json"],
        "env": "MYTOOL_FORMAT",
        "help": "Output format [default: plain] [possible values: plain, json] [env: MYTOOL_FORMAT]",
        "provenance": {"long": "help", "value_name": "help", "default_values": "help", "choices": "help", "env": "help", "help": "help"}
      }
    ],
    "commands": [
      {
        "path": ["package"],
        "summary": "Work with packages",
        "help_probe": {"exit_code": 0, "stream": "stdout"},
        "args": [],
        "commands": [
          {
            "path": ["package", "push"],
            "summary": "Push packages to a registry",
            "help_probe": {"exit_code": 0, "stream": "stdout"},
            "args": [
              {
                "id": "packages",
                "value_name": "PACKAGE",
                "repeatable": true,
                "position": 0,
                "help": "Packages to push",
                "provenance": {"value_name": "help", "repeatable": "help", "position": "help", "help": "help"}
              },
              {
                "id": "dry_run",
                "long": "--dry-run",
                "short": "-n",
                "help": "Preview the push and write nothing",
                "provenance": {"long": "help", "short": "help", "help": "help"}
              }
            ],
            "commands": [],
            "provenance": {"summary": "help"}
          }
        ],
        "provenance": {"summary": "help"}
      }
    ],
    "provenance": {"summary": "help"}
  },
  "env_vars": [{"name": "MYTOOL_FORMAT", "flag": "--format", "source": "prose"}],
  "retirements": [{"old": "package upload", "new": "package push", "status": "window", "since": "1.2.0", "removal": "2.0.0"}]
}
```

## vocabulary.toml

The registry template is `skills/cli-json-reference/checks/vocabulary.toml`, written with this contract. It is commented line by line and carries the portable defaults of the FAM-VOC ruleset; a row marked **pinned** is a house default an adopter overrides once in their copy. `load_vocabulary` checks its shape. The template ends with the commented formats of the two companion files, `exemptions.toml` and `ledger.toml`.

### Registry tables

| Key | Kind | Required keys | Optional keys | Read by |
|---|---|---|---|---|
| `schema_version`, `family`, `key_order` | scalars | `schema_version` = 1 | `family`, `key_order` (`declaration` or `sorted`) | all |
| `noun_leaves`, `plural_ok`, `orphans_allow`, `foreign_env` | string arrays, at the top of the file | none | all | `surface_lint`, `schema_lint` |
| `[[tool]]` | array of tables | `name` | `runtime` (`rust`, `go`, `node`, `swift`, `python`), `owned`, `env_prefix`, `local_verbs`, `report_then_fail`, `key_order`, `presence` (`omit`, `null`) | all |
| `[[flag]]` | array of tables | `name`, `type` (a value type or `reserved`) | `short`, `meaning`, `scope` (`root`, `global`, `command`), `value_name`, `forbid`, `values`, `owner`, `repeatable` | `surface_lint` |
| `[[short]]` | array of tables | `letter`, `policy` (`bound`, `bound-weak`, `reserved`, `local`) | `long` (required unless `reserved`), `tool` (required for `local`), `why` | `surface_lint` |
| `[[term]]` | array of tables | `concept`, `canonical` | `flag`, `forbidden` (regexes), `type_ref` | all three linters |
| `[[env_exception]]` | array of tables | `tool`, `env`, `reason` | `flag`, `key` | `surface_lint` |
| `[[operand_pair]]` | array of tables | `tool`, `command`, `operands`, `category` | none | `surface_lint` |
| `[[concept]]` | array of tables | `key`, `names` | none | `surface_lint` |
| `[exit.usage]` | table | none | one integer per runtime, `class` (the set of those integers) | `json_sample_lint` |
| `[kind]` | table | none | `values` | `json_sample_lint` |
| `[verbs]` | table of inline tables | `effect` per verb | `inverse`, `gloss`, `forbidden` | `surface_lint` |
| `[aliases]` | table | none | alias = verb | `surface_lint` |
| `[error_kinds]` | table | none | kind = exit class | `json_sample_lint` |
| `[limits]` | table | none | `depth`, `top_level` | `surface_lint` |
| `[json]` | table | none | `key_case`, `enum_case`, `discriminator`, `timestamp_digits`, `enums_open`, `map_paths`, `float_paths`, `portable_paths`, `unitless_keys`, `mirrors`, `presence` | `json_sample_lint`, `schema_lint`, `schema_diff` |
| `[json.presence]` | table | none | `policy` (`omit`, `null`), `opaque_paths` | `json_sample_lint`, `surface_lint` |

Policy keys carry no default in the loader. `[json.presence].policy` missing is what JDOC-SHAPE-05 detects, so the loader must not fill it in. Pointer patterns in `[json]` lists are RFC 6901 pointers in which a segment `*` matches any one key or index.

### exemptions.toml

```toml
schema_version = 1

[[exemption]]
rule = "FAM-VOC-06"
tool = "mytool"
pointer = "package delete --force"
reason = "-f stays until 2.0; removal is in the 2.0 plan"
decision = "docs/decisions/force-short.md"
expires_on = "2027-06-30"

[[pin]]
rule = "JDOC-NAME-01"
tool = "mytool"
scope = "all"
decision = "docs/decisions/camel-case-keys.md"
reason = "keys mirror an upstream API"
```

| Key | Rule |
|---|---|
| `rule` | matches `RULE_RE` and is not in `NOT_EXEMPTIBLE` (ARGS-VAL-14, ARGS-EVO-05, JDOC-NAME-17, JDOC-NAME-20, JDOC-NAME-27, FAM-GATE-05, FAM-GATE-16) |
| `tool` | the finding's `tool`; `""` for a finding with no tool |
| `pointer` | surface finding: `<command path>[ <flag>]`, `<flag>` alone for a root flag; any other finding: its `pointer` |
| `scope` | `[[pin]]` only: `all`, or a command path prefix |
| `reason` | non-empty |
| `decision` | a file that exists, relative to the exemptions file; a `#fragment` is allowed |
| `expires_on` | optional ISO date; a date before `--today` is exit 2 |

Matching is exact on `(rule, tool, pointer)`; a pin matches every finding of `(rule, tool)` under its scope. A matched finding leaves the findings array and prints `exempt: <RULE> <pointer> -> <decision>`. Staleness: an entry whose rule ran in this run, for a tool among the run's inputs, that matched no finding is a FAM-GATE-05 MUST finding at the exemptions file. An entry for a rule that did not run is never stale, so a partial run never reds a good file.

### ledger.toml

```toml
schema_version = 1

[[break]]
document = "surface:mytool"
subjects = ["package push"]
rule = "G04"
pointer = "/root/commands/0/commands/0/args/0"
reason = "the package operand is now required; announced in the 1.9 release notes"
```

| Key | Rule |
|---|---|
| `document` | `surface:<tool>` for `surface_diff.py`; the contract `document` name for `schema_diff.py` |
| `subjects` | the commands (surface) or document roots (schema) the change reaches, or `["*"]` |
| `rule` | a change code, `doc` for a DOC verdict, or `semantic` |
| `pointer` | RFC 6901, into the baseline for a removal or change, into the current file for an addition |
| `reason` | non-empty |

A change is acknowledged when a row has its `(document, pointer)`, a `rule` equal to the code (or `doc` for D01, or `semantic`), and `subjects` that contain the change's subjects or are `["*"]`. An acknowledged change prints `acknowledged: <RULE> <code> <document>#<pointer> -> <reason>`. An unacknowledged non-INFO change is a finding `<code> <VERDICT>: <message>` under the code's rule. A row other than `semantic` that matches no change, for a document in this run, is a FAM-GATE-16 MUST finding. `semantic` rows are never stale: they record a meaning change the differ cannot see, and JDOC-EVO-05 counts them toward the marker bump. ARGS-EVO-05 findings never go through the ledger (MUST NOT).

### retirements.toml

Read by `surface_dump.py --retirements`; the rows are copied into the dump's `retirements` (schema `$defs/retirement`).

```toml
schema_version = 1

[[retirement]]
old = "package upload"
new = "package push"
status = "window"
since = "1.2.0"
removal = "2.0.0"
```

### contract.toml

One manifest for `schema_lint.py` and `schema_diff.py`. It replaces the research's separate `kinds.toml`.

```toml
schema_version = 1
ignore = ["tests/**"]

[[schema]]
path = "schemas/install-report.schema.json"
document = "install_report"
tool = "mytool"
direction = "output"
class = "output"
role = "report"
published = true
```

| Key | Values | Default |
|---|---|---|
| `path` | relative to `contract.toml` | required |
| `document` | snake case, unique | required |
| `tool` | a `[[tool]].name` | required |
| `direction` | `output`, `input`, `both` | required |
| `class` | `input-strict`, `input-fleet`, `lock`, `output`, `wire`, `public-wire`, `extensible`, `llm-portable` | required |
| `role` | `report`, `error`, `stream`, `findings`, `config`, `provenance`, `bundle`, `other` | `other` |
| `reader` | `strict`, `tolerant` | none; FAM-GATE-14 requires it for an open input |
| `published` | boolean | `false` |
| `source_format` | `json`, `toml`, `yaml` | `json` |
| `borrowed` | the spec name and version, for example `"SARIF 2.1.0"` | none |
| `dialect` | `draft-07` | none (2020-12) |
| `description_percent` | integer 0 to 100 | 100 |
| `closed_by_bump` | boolean | `false` |
| `null_paths` | pointer patterns, `yaml` only | `[]` |

A bundle (`role = "bundle"`) runs the role-dependent rules as `did not run: <RULE> (contract)`. Unknown keys are exit 2.

### cases.toml

Read by `json_sample_lint.py --cases`.

```toml
schema_version = 1
tool = "mytool"
timeout = "10s"

[[case]]
command = "package list"
type = "empty"
argv = ["package", "list", "--format", "json"]
cwd = "fixtures/empty-project"
```

| Key | Values |
|---|---|
| `command` | the command path, as in the dump |
| `type` | `success`, `empty`, `not_found`, `usage` |
| `argv` | the arguments after the binary, as a list |
| `cwd` | optional, relative to `cases.toml` |
| `timeout` | optional per case, `<DURATION>` |

## Shared code

Every script is one file, standard library only, Python 3.11 or later, run as `python3 -I <script>`. The block below is pasted verbatim into each of the five check scripts and into `surface_dump.py`, between its two marker lines, directly after the module docstring and `from __future__ import annotations`. A repository test compares the block byte for byte across the scripts. A change to the block is a change to this contract, applied to every script in one commit, with `SHARED_VERSION` raised.

Script skeleton around the block:

```python
#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""<one line: what the script decides>.

<synopsis lines>

Fails on MUST and SHOULD findings; --must-only fails on MUST only.
Exit 0 clean, 1 findings, 2 usage error or broken input.
"""

from __future__ import annotations

# --- shared v1 begin: ... (the block) ...
# --- shared v1 end ---

DECIDES = ("ARGS-VAL-01", "...")  # exactly the rules of this script's table in "Script set"


def main(argv: list[str]) -> int:
    parser = Parser(prog="surface_lint.py", description=__doc__.split("\n\n", 1)[0])
    add_common(parser)
    parser.add_argument("dumps", nargs="*", type=pathlib.Path, metavar="DUMP")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    fmt = output_format(args)
    vocabulary = load_vocabulary(args.vocabulary)
    exemptions = Exemptions(args.exemptions, args.today)
    report = Report(DECIDES)
    ...  # load inputs, call report.checked / finding / note / missing / skip
    exemptions.apply(report, tools_in_run)
    return report.emit(fmt, args.must_only)


if __name__ == "__main__":
    sys.exit(run(main, sys.argv[1:], "surface_lint.py"))
```

Helper reference:

| Name | Use |
|---|---|
| `Usage(message, kind)` | raise for exit 2; `kind` is `usage_error` (default), `invalid_input` or `internal` |
| `strict_loads(bytes)` | the only JSON parser in a script (FAM-GATE-07). Raises `StrictJSONError` with `code` in `bom`, `encoding`, `syntax`, `duplicate_key`, `non_finite`, `surrogate`, `limit`. Integers parse to `JInt`, fractions to `JFloat`; both carry `.token`, the source text |
| `read_json(path)`, `read_toml(path)` | read a tool input (registry, dump, schema, manifest); any failure is `Usage` (exit 2). A linted sample is read with `path.read_bytes()` and `strict_loads`, so its defects become findings |
| `display_path(path)` | the finding `path` |
| `one_line(text)` | applied to every message by `Report` |
| `load_vocabulary(path)` | the registry dict, shape-checked, missing tables filled with empty values; `None` without a path |
| `validate(value, schema, root)`, `load_surface(path)` | the dump check |
| `family_tool(vocabulary, tool)` | the `[[tool]]` row; `{}` without a registry; `None` for a foreign tool |
| `Report(DECIDES)` | `checked(rule)`, `finding(path, rule, severity, message, *, line, column, tool, command, flag, pointer)`, `note(type, message, *, rule, path)`, `missing(rule, input)`, `skip(path, reason)`, `fidelity` (list of lines), `emit(fmt, must_only)` |
| `fidelity_line(dump)`, `fidelity_line(None, label, files)` | the FAM-GATE-02 line for a dump, or for a run over files |
| `Exemptions(path, today)` | `apply(report, tools)` after all findings exist |
| `load_ledger(path)`, `ledger_gate(report, changes, ledger, ledger_path, documents)` | the diff scripts' FAM-GATE-16 join |
| `Parser`, `add_common`, `output_format`, `run` | the command line |

`Report.checked` raises `AssertionError` for a rule not in `DECIDES`, so a script never emits a rule it does not own. `severity` is the rule's severity in lowercase; a script never downgrades it.

The block, version 1, ruff-clean under the repository's `ruff.toml` (`ruff check` and `ruff format --check`, ruff 0.17.5, 2026-12-11):

```python
# --- shared v1 begin: paste verbatim; a repo test compares this block across scripts ---
import argparse
import datetime
import json
import os
import pathlib
import re
import sys
import tomllib

SHARED_VERSION = 1
EXIT_CLEAN, EXIT_FINDINGS, EXIT_USAGE = 0, 1, 2
MAX_SAFE_INT = 9007199254740991
RULE_RE = re.compile(
    r"^(ARGS-(VAL|CMD|EVO)|JDOC-(NAME|SHAPE|EVO)|JSCH|SEAM|FAM-VOC|FAM-GATE)-\d+[a-z]?$"
)
NOT_EXEMPTIBLE = frozenset(
    {
        "ARGS-VAL-14",
        "ARGS-EVO-05",
        "JDOC-NAME-17",
        "JDOC-NAME-20",
        "JDOC-NAME-27",
        "FAM-GATE-05",
        "FAM-GATE-16",
    }
)
NOTE_ORDER = ("exempt", "acknowledged", "absent", "unverified", "info", "verdicts")


class Usage(Exception):
    """Bad invocation or broken input. Exit 2, stdout empty in plain mode."""

    def __init__(self, message: str, kind: str = "usage_error") -> None:
        super().__init__(message)
        self.kind = kind


class StrictJSONError(ValueError):
    """JSON input that strict_loads refuses; code names the class of defect."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class JInt(int):
    """An int parsed by strict_loads; .token keeps the source text."""


class JFloat(float):
    """A float parsed by strict_loads; .token keeps the source text."""


def _jint(text: str) -> JInt:
    value = JInt(text)
    value.token = text
    return value


def _jfloat(text: str) -> JFloat:
    value = JFloat(text)
    if value in (float("inf"), float("-inf")):
        raise StrictJSONError("non_finite", f"number {text} overflows to a non-finite value")
    value.token = text
    return value


def _no_constant(text: str) -> None:
    raise StrictJSONError("non_finite", f"non-standard constant {text}")


def _pairs(pairs: list) -> dict:
    out: dict = {}
    for key, value in pairs:
        if key in out:
            raise StrictJSONError("duplicate_key", f"duplicate key {key!r}")
        out[key] = value
    return out


def strict_loads(data: bytes) -> object:
    """Parse one JSON document from bytes, refusing what RFC 8259 and I-JSON refuse."""
    if data.startswith(b"\xef\xbb\xbf"):
        raise StrictJSONError("bom", "byte order mark")
    if b"\x00" in data:
        raise StrictJSONError("encoding", "NUL byte (UTF-16 or UTF-32 input?)")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as err:
        raise StrictJSONError("encoding", f"not UTF-8 at byte {err.start}") from None
    try:
        doc = json.loads(
            text,
            object_pairs_hook=_pairs,
            parse_int=_jint,
            parse_float=_jfloat,
            parse_constant=_no_constant,
        )
    except StrictJSONError:
        raise
    except json.JSONDecodeError as err:
        raise StrictJSONError(
            "syntax", f"line {err.lineno} column {err.colno}: {err.msg}"
        ) from None
    except (ValueError, RecursionError) as err:
        raise StrictJSONError("limit", str(err)) from None
    stack = [doc]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            stack.extend(node.keys())
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, str) and any(0xD800 <= ord(c) <= 0xDFFF for c in node):
            raise StrictJSONError("surrogate", "lone surrogate in a string")
    return doc


def read_json(path: pathlib.Path) -> object:
    """Read and strictly parse a JSON file; a missing or broken file is exit 2."""
    try:
        return strict_loads(path.read_bytes())
    except OSError as err:
        raise Usage(f"{display_path(path)}: cannot read: {err.strerror}", "invalid_input") from None
    except StrictJSONError as err:
        raise Usage(f"{display_path(path)}: not strict JSON: {err}", "invalid_input") from None


def read_toml(path: pathlib.Path) -> dict:
    """Read a TOML file; a missing or broken file is exit 2."""
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except OSError as err:
        raise Usage(f"{display_path(path)}: cannot read: {err.strerror}", "invalid_input") from None
    except tomllib.TOMLDecodeError as err:
        raise Usage(f"{display_path(path)}: not TOML: {err}", "invalid_input") from None


def display_path(path: pathlib.Path | str) -> str:
    """The finding path: relative to the working directory when inside it, '/'-separated."""
    absolute = pathlib.Path(os.path.normpath(pathlib.Path(path).absolute()))
    try:
        return absolute.relative_to(pathlib.Path.cwd()).as_posix()
    except ValueError:
        return absolute.as_posix()


def one_line(text: str) -> str:
    """Escape control characters so a message is one line with no ANSI."""
    return "".join(c if c.isprintable() or c == " " else f"\\x{ord(c):02x}" for c in str(text))


def _check_table(where: str, row: object, required: set, optional: set) -> dict:
    if not isinstance(row, dict):
        raise Usage(f"{where}: expected a table", "invalid_input")
    missing = sorted(required - row.keys())
    unknown = sorted(row.keys() - required - optional)
    if missing:
        raise Usage(f"{where}: missing key {', '.join(missing)}", "invalid_input")
    if unknown:
        raise Usage(f"{where}: unknown key {', '.join(unknown)}", "invalid_input")
    return row


VALUE_TYPES = frozenset(
    {
        "bool",
        "count",
        "int",
        "string",
        "path",
        "glob",
        "regex",
        "url",
        "key_value",
        "duration",
        "instant",
        "enum",
        "identifier",
        "platform",
    }
)
VOCAB_ARRAYS = {
    "tool": (
        {"name"},
        {
            "runtime",
            "owned",
            "env_prefix",
            "local_verbs",
            "report_then_fail",
            "key_order",
            "presence",
        },
    ),
    "flag": (
        {"name", "type"},
        {"short", "meaning", "scope", "value_name", "forbid", "values", "owner", "repeatable"},
    ),
    "short": ({"letter", "policy"}, {"long", "tool", "why"}),
    "term": ({"concept", "canonical"}, {"flag", "forbidden", "type_ref"}),
    "env_exception": ({"tool", "env", "reason"}, {"flag", "key"}),
    "operand_pair": ({"tool", "command", "operands", "category"}, set()),
    "concept": ({"key", "names"}, set()),
}
VOCAB_TABLES = {
    "exit": {"usage"},
    "kind": {"values"},
    "limits": {"depth", "top_level"},
    "json": {
        "key_case",
        "enum_case",
        "discriminator",
        "timestamp_digits",
        "enums_open",
        "map_paths",
        "float_paths",
        "portable_paths",
        "unitless_keys",
        "mirrors",
        "presence",
    },
}
VOCAB_MAPS = {"verbs", "aliases", "error_kinds"}
VOCAB_LISTS = {"noun_leaves", "plural_ok", "orphans_allow", "foreign_env"}
VOCAB_SCALARS = {"schema_version", "family", "key_order"}
VOCAB_ENUMS = (
    ("tool", "runtime", {"rust", "go", "node", "swift", "python"}),
    ("tool", "key_order", {"declaration", "sorted"}),
    ("tool", "presence", {"omit", "null"}),
    ("flag", "type", VALUE_TYPES | {"reserved"}),
    ("flag", "scope", {"root", "global", "command"}),
    ("short", "policy", {"bound", "bound-weak", "reserved", "local"}),
)


def load_vocabulary(path: pathlib.Path | None) -> dict | None:
    """Load and shape-check vocabulary.toml; a shape error is exit 2. None without a path."""
    if path is None:
        return None
    raw = read_toml(path)
    where = display_path(path)

    def bad(message: str) -> Usage:
        return Usage(f"{where}: {message}", "invalid_input")

    if raw.get("schema_version") != 1:
        raise bad("schema_version must be 1")
    unknown = sorted(
        raw.keys()
        - VOCAB_SCALARS
        - VOCAB_LISTS
        - VOCAB_MAPS
        - VOCAB_TABLES.keys()
        - VOCAB_ARRAYS.keys()
    )
    if unknown:
        raise bad(f"unknown key {', '.join(unknown)}")
    if raw.setdefault("key_order", "declaration") not in ("declaration", "sorted"):
        raise bad("key_order must be declaration or sorted")
    for name, (required, optional) in VOCAB_ARRAYS.items():
        rows = raw.setdefault(name, [])
        if not isinstance(rows, list):
            raise bad(f"{name} must be an array of tables")
        for index, row in enumerate(rows):
            _check_table(f"{where}: {name}[{index}]", row, required, optional)
    for table, key, allowed in VOCAB_ENUMS:
        for index, row in enumerate(raw[table]):
            if key in row and row[key] not in allowed:
                raise bad(f"{table}[{index}].{key} {row[key]!r} is not one of {sorted(allowed)}")
    for table, key in (("tool", "name"), ("flag", "name"), ("short", "letter")):
        names = [row[key] for row in raw[table] if table != "short" or row["policy"] != "local"]
        if len(names) != len(set(names)):
            raise bad(f"{table} rows repeat a {key}")
    for index, row in enumerate(raw["short"]):
        if row["policy"] != "reserved" and "long" not in row:
            raise bad(f"short[{index}]: policy {row['policy']} needs long")
        if row["policy"] == "local" and "tool" not in row:
            raise bad(f"short[{index}]: policy local needs tool")
    for name, allowed in VOCAB_TABLES.items():
        _check_table(f"{where}: {name}", raw.setdefault(name, {}), set(), allowed)
    for name in VOCAB_LISTS:
        if not isinstance(raw.setdefault(name, []), list):
            raise bad(f"{name} must be an array")
    for name in VOCAB_MAPS:
        if not isinstance(raw.setdefault(name, {}), dict):
            raise bad(f"{name} must be a table")
    for verb, row in raw["verbs"].items():
        _check_table(f"{where}: verbs.{verb}", row, {"effect"}, {"inverse", "gloss", "forbidden"})
    presence = raw["json"].setdefault("presence", {})
    _check_table(f"{where}: json.presence", presence, set(), {"policy", "opaque_paths"})
    if presence.get("policy", "omit") not in ("omit", "null"):
        raise bad("json.presence.policy must be omit or null")
    usage = raw["exit"].get("usage", {})
    codes = {v for k, v in usage.items() if k != "class"}
    if usage and set(usage.get("class", [])) != codes:
        raise bad("exit.usage.class must equal the per-runtime codes")
    for index, row in enumerate(raw["term"]):
        for pattern in row.get("forbidden", []):
            try:
                re.compile(pattern)
            except re.error as err:
                raise bad(f"term[{index}] forbidden {pattern!r}: {err}") from None
    return raw


JSON_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, int | float) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}
SUBSET_KEYWORDS = frozenset(
    {
        "$schema",
        "$defs",
        "$ref",
        "title",
        "description",
        "type",
        "properties",
        "required",
        "additionalProperties",
        "propertyNames",
        "items",
        "enum",
        "const",
        "pattern",
        "minLength",
        "maxLength",
        "minimum",
        "maximum",
        "uniqueItems",
        "if",
        "then",
    }
)


def validate(value: object, schema: dict, root: dict, where: str = "") -> list[str]:
    """Validate against the JSON Schema subset that surface.schema.json uses; return errors."""
    unknown = schema.keys() - SUBSET_KEYWORDS
    if unknown:
        raise AssertionError(f"schema keyword outside the subset: {sorted(unknown)}")
    if "$ref" in schema:
        target = root
        for part in schema["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        return validate(value, target, root, where)
    at = where or "/"
    if "type" in schema and not JSON_TYPES[schema["type"]](value):
        return [f"{at}: expected {schema['type']}"]
    errors: list[str] = []
    if "const" in schema and value != schema["const"]:
        errors.append(f"{at}: expected {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{at}: {value!r} is not one of {schema['enum']}")
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{at}: {value!r} does not match {schema['pattern']}")
        if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", len(value)):
            errors.append(f"{at}: length out of range")
    number = isinstance(value, int) and not isinstance(value, bool)
    if number and not schema.get("minimum", value) <= value <= schema.get("maximum", value):
        errors.append(f"{at}: {value} out of range")
    if isinstance(value, list):
        distinct = {json.dumps(v, sort_keys=True) for v in value}
        if schema.get("uniqueItems") and len(distinct) != len(value):
            errors.append(f"{at}: items repeat")
        for index, item in enumerate(value):
            errors += validate(item, schema.get("items", {}), root, f"{where}/{index}")
    if isinstance(value, dict):
        errors += [f"{at}: missing {key}" for key in schema.get("required", []) if key not in value]
        properties = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for key, item in value.items():
            pointer = f"{where}/{key.replace('~', '~0').replace('/', '~1')}"
            if "propertyNames" in schema:
                errors += validate(key, schema["propertyNames"], root, pointer)
            if key in properties:
                errors += validate(item, properties[key], root, pointer)
            elif extra is False:
                errors.append(f"{pointer}: unexpected key")
            elif isinstance(extra, dict):
                errors += validate(item, extra, root, pointer)
    if "if" in schema and not validate(value, schema["if"], root, where):
        errors += validate(value, schema.get("then", {}), root, where)
    return errors


def load_surface(path: pathlib.Path) -> dict:
    """Read a surface.json and check it against the surface.schema.json beside this script."""
    dump = read_json(path)
    schema_path = pathlib.Path(__file__).with_name("surface.schema.json")
    schema = read_json(schema_path)
    errors = validate(dump, schema, schema)
    if errors:
        shown = "; ".join(errors[:5]) + (f"; and {len(errors) - 5} more" if len(errors) > 5 else "")
        raise Usage(f"{display_path(path)}: not a surface.json v1: {shown}", "invalid_input")
    return dump


def family_tool(vocabulary: dict | None, tool: str) -> dict | None:
    """The [[tool]] row of a family tool, {} without a registry, None for a foreign tool."""
    if vocabulary is None:
        return {}
    for row in vocabulary["tool"]:
        if row["name"] == tool:
            return row
    return None


class Report:
    """Collects findings and notes, prints them, and returns the exit code."""

    def __init__(self, decides: tuple[str, ...]) -> None:
        self.decides = decides
        self.findings: list[dict] = []
        self.notes: list[dict] = []
        self.skipped: list[dict] = []
        self.ran: set[str] = set()
        self.did_not_run: dict[str, str] = {}
        self.fidelity: list[str] = []

    def finding(  # noqa: PLR0913 - one keyword per optional record field
        self,
        path: str,
        rule: str,
        severity: str,
        message: str,
        *,
        line: int | None = None,
        column: int | None = None,
        tool: str | None = None,
        command: str | None = None,
        flag: str | None = None,
        pointer: str | None = None,
    ) -> None:
        self.checked(rule)
        record: dict = {"path": path}
        for key, value in (
            ("line", line),
            ("column", column),
            ("tool", tool),
            ("command", command),
            ("flag", flag),
            ("pointer", pointer),
        ):
            if value is not None:
                record[key] = value
        record.update(rule=rule, severity=severity, message=one_line(message))
        self.findings.append(record)

    def checked(self, rule: str) -> None:
        """Mark a rule as run; call it whenever a rule was evaluated, findings or not."""
        if rule not in self.decides:
            raise AssertionError(f"{rule} is not decided by this script")
        self.ran.add(rule)

    def note(
        self, type_: str, message: str, *, rule: str | None = None, path: str | None = None
    ) -> None:
        record: dict = {"type": type_}
        if rule is not None:
            record["rule"] = rule
        if path is not None:
            record["path"] = path
        record["message"] = one_line(message)
        self.notes.append(record)

    def missing(self, rule: str, input_: str) -> None:
        """Record that a rule could not run, naming the missing input (FAM-GATE-02)."""
        self.did_not_run.setdefault(rule, input_)

    def skip(self, path: str, reason: str) -> None:
        """Record an input file left out on purpose, such as a borrowed format (G1)."""
        self.skipped.append({"path": path, "reason": one_line(reason)})

    @staticmethod
    def _sort_key(f: dict) -> tuple:
        return (
            f["path"],
            f.get("line", 0),
            f["rule"],
            f["message"],
            f.get("column", 0),
            f.get("tool", ""),
            f.get("command", ""),
            f.get("flag", ""),
            f.get("pointer", ""),
        )

    @staticmethod
    def location(f: dict) -> str:
        if "command" in f or "flag" in f:
            parts = [f.get("tool", ""), f.get("command", ""), f.get("flag", "")]
            return " ".join(p for p in parts if p)
        loc = f["path"]
        if "line" in f:
            loc += f":{f['line']}" + (f":{f['column']}" if "column" in f else "")
        if "pointer" in f:
            loc += "#" + f["pointer"]
        return loc

    def document(self) -> dict:
        ran = sorted(self.ran)
        notes = [{"type": "fidelity", "message": line} for line in self.fidelity]
        notes += [{"type": "ran", "rule": r} for r in ran]
        notes += [
            {"type": "did_not_run", "rule": r, "input": self.did_not_run[r]}
            for r in sorted(self.did_not_run)
            if r not in self.ran
        ]
        notes += sorted(
            self.notes,
            key=lambda n: (
                NOTE_ORDER.index(n["type"]),
                n.get("rule", ""),
                n.get("path", ""),
                n["message"],
            ),
        )
        doc: dict = {"schema_version": 1, "findings": sorted(self.findings, key=self._sort_key)}
        if self.skipped:
            doc["skipped"] = sorted(self.skipped, key=lambda s: (s["path"], s["reason"]))
        doc["notes"] = notes
        return doc

    def emit(self, fmt: str, must_only: bool) -> int:
        if not self.ran:
            raise Usage("no rule ran: every input this script needs is missing", "invalid_input")
        doc = self.document()
        if fmt == "json":
            text = json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False)
            if len(text.encode("utf-8")) > 65536:
                text = json.dumps(doc, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
            write_stdout(text + "\n")
        else:
            lines = [f"fidelity: {line}" for line in self.fidelity]
            lines += [
                f"{self.location(f)}: {f['rule']} {f['severity'].upper()}: {f['message']}"
                for f in doc["findings"]
            ]
            for n in doc["notes"]:
                if n["type"] in NOTE_ORDER:
                    rule = f"{n['rule']} " if "rule" in n else ""
                    lines.append(f"{n['type']}: {rule}{n['message']}".rstrip())
            lines += [f"skipped: {s['path']} ({s['reason']})" for s in doc.get("skipped", [])]
            lines.append("ran: " + (", ".join(sorted(self.ran)) or "none"))
            missing = [
                f"{r} ({self.did_not_run[r]})"
                for r in sorted(self.did_not_run)
                if r not in self.ran
            ]
            lines.append("did not run: " + ("; ".join(missing) or "none"))
            write_stdout("\n".join(lines) + "\n")
        gate = [f for f in self.findings if f["severity"] == "must" or not must_only]
        return EXIT_FINDINGS if gate else EXIT_CLEAN


def write_stdout(text: str) -> None:
    sys.stdout.buffer.write(text.encode("utf-8", "backslashreplace"))
    sys.stdout.buffer.flush()


def fidelity_line(dump: dict | None, label: str = "files", files: int = 0) -> str:
    """The FAM-GATE-02 line body for one surface dump, or for a run over plain files."""
    e = dump["extractor"] if dump else {"kind": "files", "framework": label, "node_count": files}
    s = e.get("suspect", {})
    dropped = s.get("dropped_rows", {})
    c = e.get("crosscheck", {})
    classes = ",".join(k.split("_")[0].upper() for k, v in sorted(dropped.items()) if v)
    return (
        f"extractor={e['kind']}({e.get('framework', '-')},{e.get('help_flag', '-')}) "
        f"version={dump.get('tool_version', '-') if dump else '-'} "
        f"| walked nodes={e.get('node_count', 0)} invocations={e.get('invocation_count', 0)} "
        f"seconds={e.get('elapsed_ms', 0) / 1000:g} capped={str(e.get('capped', False)).lower()} "
        f"| recovers={','.join(e.get('recovered_fields', []))} "
        f"| lost={','.join(e.get('lost_fields', []))} "
        f"| suspect rows_dropped={sum(dropped.values())} classes={classes} "
        f"prose_defaults={s.get('prose_default_count', 0)} "
        f"heuristic_choices={s.get('heuristic_choice_count', 0)} "
        f"| crosscheck={c.get('kind', 'none')}:nodes={c.get('completion_gap_count', 0)},"
        f"only_there={c.get('completion_only_count', 0)},only_here={c.get('help_only_count', 0)}"
    )


EXEMPTION_KEYS = ({"rule", "tool", "pointer", "reason", "decision"}, {"expires_on"})
PIN_KEYS = ({"rule", "tool", "scope", "decision"}, {"reason"})


class Exemptions:
    """exemptions.toml: exact (rule, tool, pointer) matches, tool-wide pins, stale detection."""

    def __init__(self, path: pathlib.Path | None, today: datetime.date) -> None:
        self.path = display_path(path) if path else ""
        self.rows: list[dict] = []
        if path is None:
            return
        raw = read_toml(path)
        unknown = sorted(raw.keys() - {"schema_version", "exemption", "pin"})
        if unknown:
            raise Usage(f"{self.path}: unknown key {', '.join(unknown)}", "invalid_input")
        base = path.parent
        for table, keys in (("exemption", EXEMPTION_KEYS), ("pin", PIN_KEYS)):
            for index, row in enumerate(raw.get(table, [])):
                where = f"{self.path}: {table}[{index}]"
                _check_table(where, row, *keys)
                if not RULE_RE.match(row["rule"]) or row["rule"] in NOT_EXEMPTIBLE:
                    raise Usage(
                        f"{where}: rule {row['rule']} is not exemptible here", "invalid_input"
                    )
                if not str(row.get("reason", "x")).strip():
                    raise Usage(f"{where}: empty reason", "invalid_input")
                if not (base / row["decision"].split("#", 1)[0]).is_file():
                    raise Usage(
                        f"{where}: decision {row['decision']} does not exist", "invalid_input"
                    )
                expires = row.get("expires_on", "")
                if expires and datetime.date.fromisoformat(str(expires)) < today:
                    raise Usage(f"{where}: expired on {expires}", "invalid_input")
                self.rows.append(dict(row, table=table, used=False))

    def apply(self, report: Report, tools: set[str]) -> None:
        """Drop exempted findings, print exempt: notes, and report stale rows as findings."""
        if self.path:
            report.ran.add("FAM-GATE-05")
        kept = []
        for f in report.findings:
            if "command" in f or "flag" in f:
                pointer = " ".join(p for p in (f.get("command", ""), f.get("flag", "")) if p)
            else:
                pointer = f.get("pointer", "")
            row = self._match(f["rule"], f.get("tool", ""), pointer, f.get("command", ""))
            if row is None:
                kept.append(f)
                continue
            row["used"] = True
            report.note("exempt", f"{pointer or f['path']} -> {row['decision']}", rule=f["rule"])
        report.findings = kept
        for row in self.rows:
            if not row["used"] and row["rule"] in report.ran and row["tool"] in tools:
                label = row.get("pointer", row.get("scope", ""))
                report.findings.append(
                    {
                        "path": self.path,
                        "rule": "FAM-GATE-05",
                        "severity": "must",
                        "message": one_line(
                            f"stale: {row['table']} {row['rule']} "
                            f"{row['tool']} {label!r} matches no finding"
                        ),
                    }
                )

    def _match(self, rule: str, tool: str, pointer: str, command: str) -> dict | None:
        for row in self.rows:
            if row["rule"] != rule or row["tool"] != tool:
                continue
            if row["table"] == "exemption" and row["pointer"] == pointer:
                return row
            scope = row.get("scope")
            if row["table"] == "pin" and (
                scope in ("all", command) or command.startswith(scope + " ")
            ):
                return row
        return None


LEDGER_KEYS = ({"document", "subjects", "rule", "pointer", "reason"}, set())


def load_ledger(path: pathlib.Path | None) -> list[dict]:
    """ledger.toml [[break]] rows; unknown keys or an empty reason are exit 2."""
    if path is None:
        return []
    raw = read_toml(path)
    where = display_path(path)
    unknown = sorted(raw.keys() - {"schema_version", "break"})
    if unknown:
        raise Usage(f"{where}: unknown key {', '.join(unknown)}", "invalid_input")
    rows = []
    for index, row in enumerate(raw.get("break", [])):
        _check_table(f"{where}: break[{index}]", row, *LEDGER_KEYS)
        if not str(row["reason"]).strip():
            raise Usage(f"{where}: break[{index}]: empty reason", "invalid_input")
        rows.append(dict(row, used=False))
    return rows


def ledger_gate(
    report: Report, changes: list[dict], ledger: list[dict], ledger_path: str, documents: set[str]
) -> None:
    """Turn unacknowledged changes into findings; report stale ledger rows (FAM-GATE-16).

    A change is {document, code, pointer, subjects, rule, severity, verdict, message};
    verdict is BREAKING, UNDECIDABLE, WARN, DOC or INFO. INFO never gates.
    """
    for change in changes:
        report.checked(change["rule"])
        if change["verdict"] == "INFO":
            continue
        for row in ledger:
            if (row["document"], row["pointer"]) != (change["document"], change["pointer"]):
                continue
            wanted = "doc" if change["verdict"] == "DOC" else change["code"]
            if row["rule"] not in (wanted, "semantic"):
                continue
            if row["subjects"] != ["*"] and not set(change["subjects"]) <= set(row["subjects"]):
                continue
            row["used"] = True
            report.note(
                "acknowledged",
                f"{change['code']} {change['document']}#{change['pointer']} -> {row['reason']}",
                rule=change["rule"],
            )
            break
        else:
            report.finding(
                change["path"],
                change["rule"],
                change["severity"],
                f"{change['code']} {change['verdict']}: {change['message']}",
                pointer=change["pointer"],
            )
    for row in ledger:
        if not row["used"] and row["rule"] != "semantic" and row["document"] in documents:
            report.findings.append(
                {
                    "path": ledger_path,
                    "rule": "FAM-GATE-16",
                    "severity": "must",
                    "message": one_line(
                        f"stale: break {row['rule']} "
                        f"{row['document']}#{row['pointer']} matches no change"
                    ),
                }
            )
    if ledger_path:
        report.ran.add("FAM-GATE-16")


class Parser(argparse.ArgumentParser):
    """argparse with allow_abbrev=False and errors raised as Usage, never printed and exited."""

    def __init__(self, **kwargs) -> None:
        kwargs["allow_abbrev"] = False
        super().__init__(**kwargs)

    def error(self, message: str) -> None:
        raise Usage(message)


def add_common(parser: Parser) -> None:
    """The flags every check script shares (section "Shared command-line contract")."""
    parser.add_argument(
        "--format", choices=("plain", "json"), default=None, help="report format (default: plain)"
    )
    parser.add_argument("--json", action="store_true", help="exact alias of --format json")
    parser.add_argument(
        "--must-only", action="store_true", help="report SHOULD findings but fail only on MUST"
    )
    parser.add_argument(
        "--vocabulary",
        type=pathlib.Path,
        metavar="PATH",
        help="the family registry, vocabulary.toml",
    )
    parser.add_argument(
        "--exemptions", type=pathlib.Path, metavar="PATH", help="exemptions.toml (FAM-GATE-05)"
    )
    parser.add_argument(
        "--today",
        type=datetime.date.fromisoformat,
        metavar="YYYY-MM-DD",
        default=datetime.date.today(),
        help="clock override for expires_on",
    )
    parser.add_argument("--self-test", action="store_true", help="run over bundled fixtures")


def output_format(args: argparse.Namespace) -> str:
    """Resolve --format and --json; a contradiction is a usage error (SEAM-20)."""
    if args.json and args.format == "plain":
        raise Usage("--json contradicts --format plain")
    return "json" if args.json or args.format == "json" else "plain"


def scan_format(argv: list[str]) -> str:
    """Bounded scan for the output mode after a parse failure (SEAM-20)."""
    for index, arg in enumerate(argv):
        if arg == "--":
            break
        if arg in ("--json", "--format=json") or (
            arg == "--format" and argv[index + 1 : index + 2] == ["json"]
        ):
            return "json"
    return "plain"


def run(main, argv: list[str], prog: str) -> int:
    """Call main(argv); map Usage and crashes to exit 2 with the family error document."""
    try:
        return main(argv)
    except Usage as err:
        kind, message = err.kind, str(err)
    except Exception as err:  # a crash must not read as exit 1 (findings)
        kind, message = "internal", f"{type(err).__name__}: {err}"
    sys.stderr.write(f"{prog}: error: {one_line(message)}\n")
    if scan_format(argv) == "json":
        doc = {
            "schema_version": 1,
            "command": "",
            "exit_code": EXIT_USAGE,
            "error": {
                "kind": kind,
                "message": one_line(message),
                "retryable": False,
                "context": {},
            },
        }
        write_stdout(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    return EXIT_USAGE


# --- shared v1 end ---
```

## Self-test and fixtures

### Layout

```text
skills/cli-json-reference/checks/
  surface.schema.json
  vocabulary.toml
  surface_dump.py  surface_lint.py  surface_diff.py
  json_sample_lint.py  schema_lint.py  schema_diff.py
  fixtures/
    surface_dump/<case>/
    surface_lint/<case>/
    surface_diff/<case>/
    json_sample_lint/<case>/
    schema_lint/<case>/
    schema_diff/<case>/
```

One directory per case. A case directory holds `case.toml` and the case's inputs, referenced by relative paths.

```toml
# fixtures/surface_lint/fam-voc-05-red/case.toml
argv = ["--vocabulary", "vocabulary.toml", "surface.json"]
exit_code = 1
rules = ["FAM-VOC-05"]        # the exact set of rules with findings; [] on a green case
ran = ["FAM-VOC-05"]          # rules that must be in ran (green cases name their twin's rule)
did_not_run = []              # optional: rules that must be in did not run
```

| Key | Meaning |
|---|---|
| `argv` | arguments after the script, relative to the case directory; the self-test adds `--format json` and `--today 2026-12-11` |
| `exit_code` | expected exit code: 0, 1 or 2 |
| `rules` | the exact set of rule IDs that carry findings; a co-firing rule is listed, never ignored |
| `ran` | rule IDs that must appear in `ran` |
| `did_not_run` | optional; rule IDs that must appear in `did not run` |
| `stdout_contains` | optional; substrings the plain-mode stdout must contain (used by the plain-mode cases) |
| `plain` | optional boolean; run without `--format json` and check `stdout_contains` and the last two lines |

### Case naming

| Case | Name | Expectation |
|---|---|---|
| planted violation of one rule | `<rule-id-lowercase>-red`, for example `fam-voc-05-red` | `exit_code = 1`, `rules = ["FAM-VOC-05"]` |
| the clean twin: the same input with the one defect repaired | `<rule-id-lowercase>-green` | `exit_code = 0`, `rules = []`, `ran = ["FAM-VOC-05"]` |
| a change code (diff scripts) | `<code-lowercase>-red`, for example `g04-red`, `u03-red` | the code's rule in `rules`, the code in the message |
| a CONSIDER rule or a JUDGE candidate | `<rule>-info` | `exit_code = 0`, `stdout_contains = ["info: <RULE>"]` with `plain = true` |
| usage and broken input | `usage-<what>`, for example `usage-missing-dump`, `usage-abbrev` | `exit_code = 2` |
| plain output grammar | `plain-tail` | `plain = true`; checks the fidelity line first and `ran:` and `did not run:` last |

**Coverage rule.** Every rule in a script's `DECIDES` has at least one red case and one green twin. A green twin differs from its red case only in the planted defect. A red case for a rule split across scripts covers the half this script owns. `--self-test` fails when coverage is incomplete: it prints the rules without a red case or a green twin and exits 1. The diff scripts also need one red case per change code and per UNDECIDABLE cause (FAM-GATE-22); `schema_diff.py` also carries the six FAM-GATE-32 to 34 cases named in its table. Every script carries at least `usage-abbrev` (`--form json` is exit 2), `usage-missing-input` (a file operand that does not exist is exit 2), and `plain-tail`. `surface_lint.py` and `json_sample_lint.py` each carry one `fam-gate-05-red` case (a stale exemption) and `surface_diff.py` and `schema_diff.py` each one `fam-gate-16-red` case (a stale ledger row), so the shared block is exercised in every script that calls it.

**Self-test run.** `--self-test` ignores every other input. For each case directory in sorted order, it runs `sys.executable -I <this script> <argv>` with the case directory as the working directory, stdin closed and `NO_COLOR=1`, parses stdout with `strict_loads`, and compares exit code, finding rule set, `ran` and `did not run`. It never reads the network or the user's home. It prints one line per failing case (`FAIL <case>: <what differs>`) and, last, one summary line, then exits 0 when every case passed and coverage is complete, 1 otherwise:

```text
self-test: 118 cases passed, 59 of 59 rules covered
```

A self-test that finds no fixture directory exits 2 (a missing input is never a pass).

### Running a binary in a fixture

`surface_dump.py` and `json_sample_lint.py --cases` run a binary. Their fixtures never ship an executable. They run the stub below, a constant pasted verbatim into both scripts, as `-- <sys.executable> -I -c <STUB_CLI> <case directory>`. The stub answers from `stub.json` in the case directory, a list of `{"argv": [...], "stdout_file": "root.txt", "stderr": "...", "exit_code": 0}` rows matched on the exact argv after the case directory. The help text lives in plain `.txt` files, byte for byte as the real tool prints it.

```python
STUB_CLI = r"""
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
for row in json.loads((root / "stub.json").read_text(encoding="utf-8")):
    if row["argv"] == sys.argv[2:]:
        out = (root / row["stdout_file"]).read_bytes() if "stdout_file" in row else b""
        sys.stdout.buffer.write(out)
        sys.stderr.write(row.get("stderr", ""))
        sys.exit(row.get("exit_code", 0))
sys.stderr.write(f"stub: no row for {sys.argv[2:]!r}\n")
sys.exit(127)
"""
```

Help-walk fixtures capture real help shapes: one clap tree with `[default:]`, `[possible values:]`, `[env:]` and `[aliases:]` markers; one argparse tree with `{a,b}` choices and `options:`; one cobra tree with `Available Commands:` and `Flags:`; one tree with an F1, an F2 and an F3 row; one tree whose `--help` exits 2 on stderr (FAM-GATE-28); one tree over `--max-nodes`. Captured text from a real tool carries the tool name and version in a comment line of `stub.json`'s neighbour `SOURCE.txt`, never in a file the script parses.

### Names the fixtures must not use

A fixture lives in an adopter's repository after install, under that repository's ignore rules. A directory or file name a common ignore file matches would vanish from a clean clone, and the self-test would pass locally and fail in CI.

| Never name a fixture path | Reason |
|---|---|
| `dist`, `build`, `target`, `out`, `bin`, `obj` | build output in most ignore templates |
| `node_modules`, `vendor`, `.venv`, `venv`, `env` | dependency directories |
| `__pycache__`, `*.pyc`, `.pytest_cache`, `.ruff_cache` | Python caches |
| `.DS_Store`, `*.log`, `*.tmp`, `coverage` | tool litter |

Use case names from the table above and input names such as `surface.json`, `baseline.json`, `schema.json`, `sample.json`, `stream.jsonl`, `contract.toml`, `root.txt`. A fixture for a `cwd` gets a descriptive name, such as `empty-project`.

The argparse-AST fixtures are `.py` files with planted defects. Add `skills/cli-json-reference/checks/fixtures` to the `exclude` list of the repository's `ruff.toml`, as the other reference skills with planted fixtures do.

## Out of scope for version 0.1

Each item below is specified in the research and scriptable in principle. It ships later, or never, for the stated reason. A script prints nothing for these: they are not in its `DECIDES`, so the self-test and the report stay honest.

| Item | Rule | Reason |
|---|---|---|
| Completion-script merge (fish), recovering hidden flags | FAM-GATE-27 | Needs a completion generator per framework, its dialect, and a hidden-item rule for each; one measured CLI's fish script disagrees with its help on 3 items. The help walk ships first; `crosscheck.kind` stays `none`. |
| Runtime parser captures (argparse runtime, click `to_info_dict`, commander capture) | FAM-GATE-30 (captures) | They import or execute the target program. A check that runs untrusted code in an adopter's checkout is a security decision, not a 0.1 default. The argparse AST route covers Python without executing it. |
| git, cargo and npm help layouts; click and commander help layouts | FAM-GATE-30 | Each layout needs its own fixture corpus. clap, argparse and cobra cover the measured family; the rest print `did not run` through `--layout`. |
| Retired-spelling reuse across every tagged release | ARGS-EVO-05 (all tagged dumps) | Needs a dump per historic tag and a git walk. 0.1 checks the baseline's `retirements` only. |
| Rerun determinism of a sample | JDOC-SHAPE-19 | Needs two runs with controlled clocks and maps; a diff of two runs without that reports noise. |
| Machine-local paths in samples | JDOC-SHAPE-20 | Needs the run's home, temp and cwd to compare against; a regex alone flags every legitimate absolute path. |
| Key-set equality across the cases of one command | JDOC-SHAPE-01 (cases) | Depends on which keys are optional; without the schema it cannot tell an omitted optional key from a drift. |
| Required-key sample check | JDOC-SHAPE-09 (sample) | A sample cannot show that a key is always present; the schema half decides it. |
| Sample key case and enum case | FAM-GATE-10 (sample half) | 100% of schema-less key-case hits on one measured CLI were false positives (map keys). The schema decides case; a sample-side rule waits for `[json].map_paths` data from real adopters. |
| Joinable streams (marker on every record, resume cursor key) | JDOC-EVO-27 | No contract key says which streams are joinable yet, and the probe needs a captured joinable stream. Until then, exempt a joinable stream from JDOC-SHAPE-22 with an `[[exemption]]` row. |
| Generated-schema golden equality | JSCH-06 | Needs each language's schema generator to run in CI; a Python stdlib script cannot. |
| Derived-profile equality for LLM tool schemas | JSCH-18 (derived equality) | Needs the producing tool's derivation; 0.1 checks the profile keywords only. |
| Migration period for a document shipped without a marker | JDOC-EVO-10 | Four conditions, two of them about published doctrine text. The ledger row is the record; there is nothing to compute. |
| `config why` provenance probe and its layer enum | SEAM-14 | The probe runs the tool with a flag sentinel and an env sentinel; no `cases.toml` case type models that yet. The schema half (the `source.layer` enum) waits with it, so the rule ships whole. |
| Config, provenance and output spelling join | SEAM-27 | Needs a config schema, a provenance document and a surface for one tool, linked by key; no adopter has all three yet. |
| Package reference key `identifier` | FAM-VOC-14 | Domain-specific: only a family with package references has the concept. The template ships the `[[term]]` row for it commented out; once enabled, FAM-VOC-03 reports `package`, `pkg`, `ref` and `reference` keys. No separate check. |
| Env value type and secret-from-stdin diffs | G14, G15 | `surface.json` v1 has no field for either. |
| `rotate-check` and `replay` | FAM-GATE-12, FAM-GATE-21 replay | Baseline rotation is a git step (a block in `checks.md`); replay of known misses needs the misses corpus first. |
| Instance validation of documents against their schemas | JSCH-07, JSCH-17, FAM-GATE-19 | Needs a pinned external validator; `checks.md` gives the `uvx check-jsonschema==0.40.0` command (checked 2026-12-11). |

## Repository integration

Work outside the six scripts, owned by the integration worker.

| Change | Where |
|---|---|
| Self-test loop for the new set, as for the other reference skills | `taskfile.yml`, the CI task that loops `for s in skills/<set>/checks/*.py; do {{.PY}} "$s" --self-test \|\| exit 1; done` |
| Ruff exclude for the planted `.py` fixtures | `ruff.toml` `exclude`: `skills/cli-json-reference/checks/fixtures` |
| Test file `tests/test_clijson_checks.py` (stdlib `unittest`) | decides the T rows of the index, listed below |
| Leak scan over the new skill directory | the existing portability scan; the scripts and fixtures name no fleet tool |

`tests/test_clijson_checks.py` asserts:

| Test | Rule |
|---|---|
| The text between `# --- shared v1 begin` and `# --- shared v1 end ---` is byte-identical in all six scripts; `STUB_CLI` is identical in the two scripts that carry it. | this contract |
| AST: every `Parser(` or `ArgumentParser(` call, and every `add_parser(` call, gets `allow_abbrev=False` (the shared `Parser` sets it). | FAM-GATE-23, UX-CLI-11 |
| AST: imports are standard library only; the PEP 723 header says `requires-python = ">=3.11"`; no `ArgumentParser` keyword added after 3.11 (`suggest_on_error`, `color`). | FAM-GATE-23 |
| AST: no `json.load` or `json.loads` call outside `strict_loads`. | FAM-GATE-07 |
| Every check script declares `--must-only` and `--format` with choices `plain`, `json`; its docstring matches `fails on MUST and SHOULD`. | FAM-VOC-11, FAM-GATE-23 |
| Run each script's `plain-tail` case: the first line matches the fidelity regex, the last two lines start `ran: ` and `did not run: `. | FAM-GATE-02 |
| `json_sample_lint.py` has no rule that matches a key against a case regex. | FAM-GATE-10 |
| Every rule ID in a script's `DECIDES` appears in this contract's table for that script, and no ID appears in two scripts' `DECIDES` unless the index splits it into halves. | this contract |
| `vocabulary.toml` loads with `load_vocabulary`; `surface.schema.json` is valid 2020-12 and uses only `SUBSET_KEYWORDS`. | this contract |

## Decisions that override the research

| Research says | This contract says | Why |
|---|---|---|
| `did-not-run:` | `did not run:` | The shipped siblings print `did not run`; one spelling across the catalog (FAM-VOC-02 applied to report words). |
| One `contract_diff.py` with five subcommands | `surface_diff.py` and `schema_diff.py`; `gate` is the shared `ledger_gate`; `rotate-check` and `replay` deferred | Two input formats and two code tables share nothing but the ledger join, which is a shared function. |
| `kinds.toml` beside a schema list | one `contract.toml` | One manifest per document set; FAM-GATE-14 reads one file. |
| Dump fields `recovers`, `lost`, `env`, `retired`, `src`, `value{type,name,optional}`, `requires`, `require_equals`, `allow_hyphen_values`, `num_args`, `default{values}`, `possible`, `rows_dropped{F1..}`, `seconds`, `output` | `recovered_fields`, `lost_fields`, `env_vars`, `retirements`, `provenance`, `value_type`, `value_name`, `value_optional`, `requirements`, `equals_required`, `hyphen_values_allowed`, `arity{min,max}`, `default_values`, `choices`, `suspect.dropped_rows{f1_count,f2_count,f3_count}`, `elapsed_ms`, `output_mode` | The dump obeys the program's own JSON rules: snake case (JDOC-NAME-01), plural arrays without suffix (JDOC-NAME-08), boolean names (JDOC-NAME-10), unit suffixes (JDOC-NAME-15, 16), one glossary term (FAM-VOC-16). |
| Extractor kinds with `-` | snake case values (`help_completion`, `argparse_ast`) | JDOC-NAME-01 enum case; the CLI flag keeps `-` (ARGS-VAL-17). |
| A confidence value beside a heuristic field | the `heuristic` provenance route | One field carries one fact. |
| `surface_dump.py --format` | no `--format`: the dump is the output, the fidelity line goes to stderr | The script emits a document, not findings. |
| Surface diff codes G01 to G15 | G01 to G13, R01 to R03 (exit codes), D01 | G14 and G15 need fields v1 lacks; exit codes are part of the surface (ARGS-EVO-01). |
| Schema diff codes B01 to B08, IN-01 to IN-07, UNDECIDABLE as a verdict | adds B09 to B12, C01, D01, and U01 to U07 naming each UNDECIDABLE cause | A ledger row acknowledges one code; a cause without a code cannot be acknowledged precisely. |
| UNDECIDABLE on a surface field one side cannot supply | `did not run: <RULE> (field <name> not comparable)` | A field the extractor never read is a missing input, not an undecidable change (FAM-GATE-02). |
| Key case on samples | not in 0.1 | FAM-GATE-10: schema only, until map paths are known. |
