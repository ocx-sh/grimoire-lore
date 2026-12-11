---
title: "Argument-surface extraction and the lint rules a surface decides"
topic: "Deterministic surface and JSON gates: help walker, static parsers, normalised surface JSON, lint rule list, exemption contract"
agent: "sonnet worker, clijson-deterministic-checks / surface-extraction-and-lint"
model: claude-sonnet-5-5 (sonnet)
date_researched: 2026-12-11
sources_count: 17
scope: >-
  Covers: how to extract a CLI argument surface (--help walk, clap, argparse, commander, cobra, swift-argument-parser), what each
  extractor loses (measured on ocx 0.6.8 vs its cli.json, grim 0.16.0 and 0.17.1-dev, 58 argparse scripts), the normalised surface
  format decision, the lint rule list, and the exemption-file contract. Does NOT cover JSON samples, schema lint or diffs (sibling dives).
  Versions note: the task named grim 0.17 and ocx 0.7; installed binaries are ocx 0.6.8 and grim 0.16.0, plus a grim 0.17.1-dev build at
  grimoire-rs/grimoire/target/release/grim. No ocx 0.7 binary exists on this machine; all ocx numbers are 0.6.8.
---

# Argument-surface extraction and lint

## Table of contents

1. Summary
2. Findings
   1. What the fleet already has (measured)
   2. Extractors and what each recovers
   3. Measured loss of the --help walker (ocx 0.6.8, grim)
   4. clap introspection and debug_assert
   5. argparse, commander, cobra, swift
   6. Normalised surface format decision
   7. Lint rules a surface decides
   8. Exemption-file contract
   9. Smallest portable CI set
   10. Prior art lint lists (kubectl, Salesforce)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Ship one checker, `surface_lint.py`, that reads a normalised `surface.json` and applies 9 rules; extractors are separate and swappable.
- Pick the extractor by what the target can give: clap or cobra tree walk in-process (full fidelity), else `--help` walk (lossy), else AST (static scripts only).
- A `--help` walk lost 0 visible flags on ocx 0.6.8 but lost all 6 hidden commands, all 13 hidden flags, all 9 flag-to-env links, 179 switch defaults and 187 of 195 default values; it cannot support rules on env, defaults, hidden or constraints.
- Rules decidable from a help walk alone: charset, short-letter collision, one-name-one-type (value names), optional-value `=` syntax (from `[=<X>]`), negation pair presence, missing help text.
- Rules that need a native extractor: env derivation, declared constraints (requires/conflicts), defaults, hidden, deprecated, value type (path vs string), repeatable.
- Do not adopt `usage` KDL or OpenCLI v0.1 as the canonical format; use a minimal own JSON shape modelled on ocx `cli.json` arg fields, and give an exporter to usage for completions/docs.
- Every checker run must print an extraction fidelity line (what the extractor could not see) and mark dependent rules "did not run", never "pass". The arXiv 2609.11957 result (all false positives come from incomplete help coverage) is why.
- `Command::debug_assert` is a free, zero-dependency gate for any clap repo: 1 test line. Present in ocx (1), absent in grim (0) and ocx-mirror (0). It does not cover `ArgMatches` reads.
- argparse extraction over 58 scripts via `ast` recovered 419 `add_argument` calls with 0 dynamic names and 0 parse errors; static parse is reliable for this fleet but blind to `parents=` and loops.
- Exemptions: TOML `[[exemption]]` with `rule`, `document`, `pointer`, `reason`, `adr`; red on a stale entry (entry matches no finding). Port that contract unchanged; add `expires_on` optional.
- A catalog MUST becomes pass-with-exemption only if the entry cites a decision path that exists; stale check is deterministic.
- A surface with `-g` meaning two things (ocx) is acceptable only through a pointer-keyed exemption, not a rule weakening.
- kubectl's own check set is 3 command checks + 1 global; the Salesforce plugin ships 20+ flag rules. Real-world linters are mostly charset, duplicate short, builtin collisions, and required summaries; the planned list is a superset.
- Verb registry and "consistent across tools" rules need a cross-tool input (fleet vocabulary file), not a single surface.
- OpenCLI v0.1 is a "proposal" with no env, default, short or negation fields in its Option object; do not depend on it as of 2026-12.

## Findings

### 1. What the fleet already has (measured)

- ocx emits a first-class machine surface: `crates/ocx_schema/contract/baseline/cli.json`, 488,587 bytes, top-level keys `schema_version, root, env, retired`. Measured: 81 command nodes (incl. root), 445 args (379 with a long flag, 66 positionals), 125 `env` rows, 9 args with an `env` link, 17 hidden args, 4 hidden commands (`launcher`, `package describe`, `package info`, `run`), 72 repeatable, 187 non-empty defaults, 107 `conflicts`, 16 `requires`, 68 `overrides`, 7 `require_equals`. Arg key set (union): `allow_hyphen_values, conflicts, default, deprecated, env, global, help, hidden, id, last, long, num_args, overrides, position, repeatable, require_equals, required, required_unless, requires, short, stdin_secret, trailing_var_arg, value, value_terminator`. Value types: switch 179, string 102, path 56, identifier 43, choice 33, platform 26, integer 6. Node keys: `args, commands, deprecated, external_subcommands, groups, hidden, output, path, summary, version`.
- The 9 C-rules live at `crates/ocx_sdkgen/src/lint.rs:84-92`: C01 help on every non-hidden command/arg; C02 a short letter has one meaning; C03 long flags kebab-case, choice values snake_case; C04 a flag name has one value type; C05 env name is `OCX_` + SCREAMING(long flag); C06 output destinations spell `--output/-o`; C07 defaults identical under hermetic and populated env; C08 secrets never on argv; C09 every leaf declares an output mode. C02 is implemented by grouping `(short -> set of meanings)` and flagging sets of size > 1 (lint.rs:922-930); C05 builds `OCX_` + `long.to_uppercase().replace('-', "_")` and compares (lint.rs:962-970).
- `contract/exemptions.toml` has 12 `[[exemption]]` entries (C08 x8, L06 x2, C02 x1, L11 x1). Each has `rule`, `document`, `pointer`, `reason`, `adr`. The header says "Each cites the decision record that made it; a stale entry reds." The report struct carries `stale_exemptions` and is green only when that list is empty (lint.rs:1074-1091). Example: `rule = "C02"`, `pointer = "-g {global,group}"`, reason "position disambiguates", adr `.claude/artifacts/adr_ocx_interface_contract.md#open-questions`.
- Gap: the C-rules lint a document ocx generates from clap itself (full fidelity). No other fleet tool has one. grim has no `debug_assert` call in `src/` and no surface export; ocx-mirror has none of its own (hits only in a vendored `external/ocx` worktree copy).
- Catalog side: `skills/ux-cli/checks/cli_matrix.py` is a black-box behavioural matrix that "runs the binary and never reads its source" and "reads the clap and cobra help layout by shape (a Commands heading and indented rows), with no depth cap"; a check lacking input is listed under "did not run", never a pass. That pattern is the model for fidelity reporting here.
- 70 `.py` files under `skills/*/checks/`; 58 build an `ArgumentParser`; AST scan: 419 `add_argument` calls, 0 with non-literal names, 0 parse errors, 10 `add_subparsers`, 3 groups, 0 short flags, 0 non-kebab long names, 0 `BooleanOptionalAction`, kwargs used: help 160, action 127, default 115, type 86, nargs 61, metavar 37, choices 26, required 11. Top names: `--self-test` 50, `--root` 17, `--format` 14, `--must-only` 9.

### 2. Extractors and what each recovers

Fidelity legend: Y recovered, P partial, N lost.

| Field | `--help` walk | clap getters | argparse AST | argparse runtime (`_actions`) | commander runtime | cobra tree walk | swift dump-help |
|---|---|---|---|---|---|---|---|
| command tree | Y (visible) | Y | P (`add_subparsers` literal) | Y | Y | Y | Y |
| hidden commands | N | Y | Y | Y | P | Y | P (`shouldDisplay`) |
| long/short names | Y (visible) | Y | Y | Y | Y | Y | Y |
| hidden flags | N | Y | Y | Y | P | Y | P |
| value name | Y (`<X>`) | Y | Y (`metavar`) | Y | Y | P | Y (`valueName`) |
| value type (path vs string) | N | P (`value_parser`) | P (`type=`) | P | N | P | N |
| default | P (clap hides `false`) | Y | Y | Y | Y | Y | Y (`defaultValue`) |
| env link | N (clap shows `[env: X]` only if `Arg::env`; ocx uses prose) | Y | N | N | P | N | N |
| possible values | Y (partial) | Y | Y (`choices`) | Y | Y | P | Y |
| repeatable | P (`...`) | Y | P (`action`, `nargs`) | Y | P | P | Y (`isRepeating`) |
| requires/conflicts | N | P (see clap note) | P (groups only) | P | P | P | N |
| deprecated | N | P | N | N | N | Y (`Deprecated`) | N |

Sources for the columns: clap getters and limits [clap Command docs](https://docs.rs/clap/latest/clap/struct.Command.html) and [clap_usage notes](https://usage.jdx.dev/spec/integrations/clap); argparse [docs](https://docs.python.org/3/library/argparse.html); swift [ToolInfo.swift](https://github.com/apple/swift-argument-parser/blob/main/Sources/ArgumentParserToolInfo/ToolInfo.swift); cobra [doc package](https://pkg.go.dev/github.com/spf13/cobra/doc) and [usage cobra integration](https://usage.jdx.dev/spec/integrations/cobra). Cells for commander and swift hidden/deprecated are inferred from field lists, not from a probe; mark "P" until measured.

### 3. Measured loss of the --help walker

Method: `/tmp/.../walk.py` ran `<bin> <path> --help` recursively over every entry under `Commands:` (excluding `help`), parsed `Options:` lines with a regex `^\s+(?:(-\w),\s+)?(--[\w-]+)(?:[ =](\S+))?`, then compared with ocx `cli.json`.

| Measure | ocx 0.6.8 | grim 0.16.0 | grim 0.17.1-dev |
|---|---|---|---|
| nodes found by walk | 75 | 44 | 45 |
| nodes in cli.json | 81 | n/a | n/a |
| flag rows parsed | 421 | 569 | 579 |
| `[env:` markers in help | 0 | 0 | 0 |
| `[default:` markers | 8 | 136 | 139 |
| `[possible values` markers | 27 | 9 | 9 |

Compared to ocx `cli.json` (ground truth):
- Visible long flags missed: 0. Extra flags invented: 0. A shape-based clap parser is reliable for names.
- Nodes lost: 6 (all hidden or deprecated: `launcher`, `launcher exec`, `launcher shim`, `package describe`, `package info`, `run`).
- Hidden flags lost: 13 of 13 (e.g. `index catalog --tags`, `login --auth-type`, `package announce --out`, `package claim --out`, `package copy --description`). A walker cannot tell a hidden flag from a nonexistent one, so a rule such as "every deprecated flag has a replacement" cannot run.
- Env links lost: 9 of 9 flag-to-env links, and all 125 `env` rows; ocx documents env only in prose, so C05 cannot run from help.
- Defaults: 187 non-empty defaults in cli.json, 8 `[default:` markers in help; 179 switch defaults are `["false"]` and clap does not print them. A walker cannot decide "default of a switch is false" except by assumption.
- Choice enums: 33 `choice` args in cli.json, 27 `[possible values` markers (6 lost, probably hidden-value or long-help-only forms).
- Value type: help shows only `<VALUE_NAME>`; cli.json distinguishes `path`, `identifier`, `platform`, `integer`. The walker saw 52 distinct value names; they collapse typed identity.
- Constraints: `conflicts` 107, `requires` 16, `overrides` 68 in cli.json; the help text contains 4 prose mentions. All lost.
- Position: ocx `--help` prints long help; the walker needs `--help` not `-h` for the long form, else descriptions truncate.

Consequence: a walker is a fallback extractor with fixed `unavailable` fields. [arXiv 2609.11957](https://arxiv.org/abs/2609.11957) (submitted 2026-08-09) measured a static shell-command verifier over 9,930 commands on 482 tools and found "the flag check is bounded only by help-text coverage and accounts for every false positive" (about 10% false-positive rate overall); selective grounding reached 0.958 recall at 7.0% false positives. Lesson for this program: any rule built on help coverage must abstain when coverage is missing.

### 4. clap introspection and debug_assert

- `Command::debug_assert` exists to "catch problems earlier in the development cycle"; the docs example calls `cmd().debug_assert();` in a `#[test]`. The docs state it "will not help with asserts in ArgMatches, those will need exhaustive testing of your CLI" ([docs.rs](https://docs.rs/clap/latest/clap/struct.Command.html)). It validates the definition only: duplicate arg ids, conflicting short or long names, invalid requires targets, etc. It never checks that a handler reads an id that exists. That is the limit to cite.
- The sidebar of the same page lists `get_arguments`, `get_opts`, `get_positionals`, `get_subcommands`, `get_groups`, `is_hide_set`. I could not read the per-method docs (page truncated at 100k of 274,727 characters); treat getter semantics as "listed, not quoted".
- `clap_usage` states the real limit: "The spec is produced by reading a `clap::Command` back, so it can only carry what clap exposes a getter for." `requires`, `requires_if`, `requires_ifs`, `requires_all` are setters with no readers, and `Arg::default_value_if` is lost ([usage clap integration](https://usage.jdx.dev/spec/integrations/clap)). ocx `cli.json` does carry `requires` (16), so ocx reads constraints through its own derive-side path, not getters alone; do not assume a generic clap walker recovers them.
- Fleet presence: ocx `crates/ocx_cli/src/app.rs:819` `super::Cli::command().debug_assert();` (comment at 809). grim: 0. ocx-mirror: 0.

Correct (1 test, any clap repo):

```rust
#[test]
fn cli_definition_is_valid() {
    use clap::CommandFactory;
    Cli::command().debug_assert();
}
```

Incorrect: relying on `cargo run -- --help` in CI. Debug asserts fire only in debug builds at parse time and only for the path exercised.

### 5. argparse, commander, cobra, swift

- argparse: the docs describe `add_argument()` as returning an `Action` and list `Action` attributes (`dest`, `option_strings`, `default`, `type`, `required`, `help`) but document no way to enumerate a parser's actions; `parser._actions` is private and not documented ([argparse docs](https://docs.python.org/3/library/argparse.html)). Static AST (`ast.walk`, match `Call.func.attr == "add_argument"`) is stable across Python versions and was error-free here. `BooleanOptionalAction` (added 3.9) auto-creates `--foo` and `--no-foo`; 3.15 adds single-dash and alternate-prefix support. `allow_abbrev` defaults to `True`, so `--ver` silently matches `--verbose`: a surface lint should require `allow_abbrev=False` for CLIs that agents call.
- commander: the README documents `.opts()`, `.optsWithGlobals()`, `.helpInformation()` and `.name()` but not the `commands`/`options` arrays or Option properties; those live in typings and `docs/help-in-depth.md` ([commander README](https://github.com/tj/commander.js/blob/master/Readme.md)). Unverified here: treat the object-walk extractor as "needs a probe on the target commander version".
- cobra: `GenYaml(cmd, w)`, `GenYamlTree(cmd, dir)`, `GenMarkdownTree`, `GenManTree` exist ([cobra/doc](https://pkg.go.dev/github.com/spf13/cobra/doc)); the YAML dump carries name, synopsis, options, inherited options with default values. Programmatic walk (`cmd.Commands()`, `cmd.Flags().VisitAll`) is better than YAML and recovers `Hidden` and `Deprecated`. The `usage` cobra exporter notes: bool flags get no `arg` child, count flags use `count=#true var=#true`, `ValidArgs` maps to `choices` on the first argument only, `Example` becomes one free-form block ([usage cobra](https://usage.jdx.dev/spec/integrations/cobra)).
- swift-argument-parser: `ArgumentInfoV0` has `kind` (`positional|option|flag`), `shouldDisplay`, `isOptional`, `isRepeating`, `parsingStrategy`, `names`, `preferredName`, `valueName`, `defaultValue`, `allValueStrings`, `completionKind`; `ToolInfoV0.serializationVersion` is 0 ([ToolInfo.swift](https://github.com/apple/swift-argument-parser/blob/main/Sources/ArgumentParserToolInfo/ToolInfo.swift)). The `--experimental-dump-help` flag name appears in the program brief and this repo's topic map; I could not fetch the doc page (404), so the exact invocation is unverified here. Experimental: the V0 naming signals the shape may change.

### 6. Normalised surface format decision

Decision: a minimal own JSON shape, `surface.json`, `schema_version: 1`, not usage KDL and not OpenCLI.

Why not usage ([spec](https://usage.jdx.dev/spec/), [flag reference](https://usage.jdx.dev/spec/reference/flag)):
- Rich: flag props include `env`, `default`, `negate`, `count`, `var`, `choices`, `conflicts`, `requires`, `deprecated`, `hide`, `global`, `require_equals`, `value_optional`. Best fit of the existing formats, with `usage lint` and a clap exporter (`clap_usage`, crate v5) and a cobra exporter (`github.com/jdx/usage/integrations/cobra`, labelled "development preview" for Go).
- But: the spec page states no spec version (nav shows Usage v7.6.0 for the CLI); the clap exporter drops `requires*` and `default_if`; KDL needs a KDL parser, so a portable stdlib-only Python checker cannot read it (JSON export exists only through `GenerateJSON` in the Go integration). Supplier lock-in and era risk.
- Use it as an optional export target for completions and docs, not as the gate input.

Why not OpenCLI ([opencli.org](https://opencli.org/)): version 0.1, "for now just a proposal"; Option object has `name, required, aliases, arguments, group, description, recursive, hidden, metadata` and no env, default, short, negation or repeat fields; Document requires `opencli`, `command`, `info`. Insufficient for env derivation, negation, and defaults. Secondary sources show forked variants (`0.1-block.1`, `1.0.0-alpha.7`) ([search result set](https://pkg.go.dev/github.com/bcdxn/opencli/oclispec)). Re-evaluate when it leaves "proposal".

Minimal shape (derived from ocx cli.json; only fields a rule reads):

```json
{
  "schema_version": 1,
  "tool": "ocx",
  "extractor": {"kind": "clap|help|argparse|commander|cobra", "version": "...", "lost": ["env","hidden","constraints"]},
  "root": {"path": [], "hidden": false, "summary": "", "args": [], "commands": []},
  "env": [{"name": "OCX_OFFLINE", "flag": "--offline"}]
}
```

Arg: `{id, long, short, aliases[], value:{type,name,optional}, repeatable, required, default[], env, hidden, global, deprecated, negates, requires[], conflicts[], require_equals, help}`. Any field the extractor cannot see is absent and listed in `extractor.lost`; the linter derives "did not run" from that list. A rule never treats an absent field as a pass.

Era note: as of 2026-12-11 no cross-framework argument-surface standard has stable status; usage is the most complete and most adopted, OpenCLI is a proposal, swift dump is V0 experimental. Own shape with exporters is the stable choice; revisit annually.

### 7. Lint rules a surface decides

Concrete list (id, input fields, minimum extractor):

| Id | Rule | Fields | Min extractor |
|---|---|---|---|
| S01 | long flag matches `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` (kubectl uses `^[a-z]+[a-z\-]*$`) | long | help |
| S02 | a short letter has one meaning per tool (C02 form) | short, value.name, long | help |
| S03 | one flag name has one value type and value name across commands (C04 form) | long, value | help (name only), clap (type) |
| S04 | optional-value flag (`--x[=V]`) uses `require_equals` | value.optional, require_equals | help (`[=<V>]`), clap |
| S05 | a boolean `--x` has a `--no-x` pair OR `negates`, never a second spelling | long, negates | help or clap |
| S06 | list grammar: a repeatable flag takes one value per occurrence, delimiter documented | repeatable, delimiter | clap, argparse |
| S07 | env var name derives from the long flag (`PREFIX_` + upper snake) when a flag-env link exists (C05 form) | env, long | clap, argparse AST only if `os.environ` read is parsed |
| S08 | declared constraints exist for mutually exclusive pairs and reference existing ids | requires, conflicts | clap derive |
| S09 | first verb of a command path is in the verb registry (fleet vocabulary file) | path | any |
| S10 | every non-hidden command and arg has help (C01) | help, hidden | help |
| S11 | no flag named `-h`/`--help` redefined; `-V` or `--version` per project decision | short, long | help |
| S12 | argparse: `allow_abbrev=False` | AST | argparse AST |

Facts for S01-S02: kubectl's `CheckFlags` enforces `^[a-z]+[a-z\-]*$` on local and persistent flags and does not check short collisions ([cmd_sanity.go](https://raw.githubusercontent.com/kubernetes/kubectl/master/pkg/cmd/util/sanity/cmd_sanity.go)); the Salesforce plugin ships `flag-case` (lowercase kebab), `no-duplicate-short-characters`, `no-h-short-char`, `no-json-flag`, `no-hyphens-aliases`, `no-unnecessary-aliases`, `flag-cross-references`, `flag-summary`, `dash-o` ([eslint-plugin-sf-plugin](https://github.com/salesforcecli/eslint-plugin-sf-plugin)). `no-json-flag` shows a project-level pin decided by lint.

### 8. Exemption-file contract

Port of `ocx_schema/contract/exemptions.toml`:

```toml
[[exemption]]
rule     = "S02"
tool     = "ocx"
pointer  = "-g {global,group}"          # stable key of the finding, exactly as the linter prints it
reason   = "`-g` is `--global` before the subcommand and `--group` after it."
decision = ".claude/artifacts/adr_ocx_interface_contract.md#open-questions"   # path#anchor must exist
```

Contract:
1. A finding is suppressed only by an entry matching `(rule, tool, pointer)` exactly. No wildcards.
2. `decision` must resolve to a file in the repo (and the anchor must exist if given). A missing target is an error.
3. An entry that suppresses nothing is stale and fails the run (ratchet: the file can only shrink as decisions land). ocx implements this as `stale_exemptions`.
4. A catalog MUST can be exempted; a catalog MUST NOT is not exemptible (e.g. secrets on argv, S11 `--help` redefinition).
5. The linter prints `exempt: <rule> <pointer> -> <decision>` so the review sees the pin.
6. Project pins that are not per-finding (root-only flags, no `--version` because `ocx version` exists) are a `[pin]` table: `version_command = "subcommand"` flips S11's version check. Exempt by rule, not by listing every node.

Measured shape: 12 ocx entries, 8 of 12 are the same rule (C08 `--key` names a key reference, not a key), which shows pointer-per-node exemptions grow; add an optional `scope = "all --key"` only if an ADR is cited.

### 9. Smallest portable CI set

1. Native gate in the tool's language: `Command::debug_assert` test (clap), `cobra` doc generation test, or `parser.error` smoke.
2. `surface_extract.py`: one of `help`, `argparse-ast` (and `clap-json` via the tool's own `--dump-surface`, optional).
3. `surface_lint.py surface.json exemptions.toml`: S01-S12, prints fidelity line and `did not run` list.
4. (Sibling dive) JSON compat diff: out of scope here.
5. All stdlib; Python >=3.11 (`tomllib`). Exit 0 clean, 1 findings, 2 usage, as in `cli_matrix.py`.

### 10. Prior-art lint lists

See the S-rule table above. kubectl: 3 command checks (`CheckLongDesc`, `CheckExamples`, `CheckFlags`) + 1 global (`CheckGlobalVarFlags`). The `hack/verify-cli-conventions.sh` just builds `cmd/clicheck` with `GOPROXY=off go install ./cmd/clicheck`, runs it, and fails with "FAILURE: CLI is not following one or more required conventions" ([verify-cli-conventions.sh](https://raw.githubusercontent.com/kubernetes/kubernetes/master/hack/verify-cli-conventions.sh), [clicheck](https://raw.githubusercontent.com/kubernetes/kubernetes/master/pkg/kubectl/cmd/util/../../../../cmd/clicheck/check_cli_conventions.go)). The point: a small, stable, deterministic list in CI beats a large one.

## Normative guidance candidates

1. Rule: A CLI repository MUST run a surface lint in CI that reads a normalised `surface.json` and prints which fields its extractor could not see.
   Rationale: incomplete help coverage produces all false positives ([arXiv 2609.11957](https://arxiv.org/abs/2609.11957)).
   Verify: run `surface_lint.py`; output has an `extractor.lost` line.
   CHECK CLASS: deterministic. Probe: schema validation of `surface.json`. Algorithm: load JSON; require `extractor.kind`; for each rule listing a field in `lost`, emit `did not run`, not `pass`.

2. Rule: Every long flag MUST match `^[a-z][a-z0-9]*(-[a-z0-9]+)*$`.
   Rationale: agents copy flags between tools; mixed case and underscores break guesses. kubectl and Salesforce already enforce.
   Verify: regex over `long` and `aliases`.
   CHECK CLASS: deterministic. Probe: binary --help walk or surface file. Algorithm: for each flag row, `re.fullmatch`; report node path and name.

3. Rule: A short letter MUST mean one thing per tool; two meanings need an exemption entry citing a decision.
   Rationale: `-g` as `--global` and `--group` (ocx) is the known case.
   Verify: map `short -> set(long)` across all nodes; any set of size > 1 is a finding.
   CHECK CLASS: deterministic. Probe: help walk. Algorithm: group flag rows by `short`; flag where distinct `long` > 1; subtract exemptions.

4. Rule: One long flag name MUST carry one value name (and type, when the extractor knows it) across the tool.
   Rationale: same name, different meaning is the most common drift (grim audit: 5 strict cases).
   Verify: group by `long`; compare `value.name`/`value.type`.
   CHECK CLASS: deterministic. Probe: help walk (names) / clap (types). Algorithm: `{long: {value spec}}`, flag size > 1.

5. Rule: A flag with an optional value (`--shell[=SHELL]`) MUST set `require_equals`.
   Rationale: otherwise `--shell bash` can be parsed as a positional (ocx help states "needs the equals form so an unquoted positional token cannot inject shell").
   Verify: help usage line shows `[=<X>]` and the help text says it needs `=`; clap `require_equals` true.
   CHECK CLASS: deterministic. Probe: help walk regex `--[\w-]+\[=<[^>]+>\]` + clap getter. Algorithm: for each hit, assert the `require_equals` bit or the phrase "equals".

6. Rule: A boolean flag whose default is on MUST ship a `--no-<name>` pair; one with default off MUST NOT ship a `--no-` pair unless it overrides an env or config.
   Rationale: ocx pairs `--pull`/`--no-pull` with `overrides`; grim has three negation styles.
   Verify: for each `--no-X` flag, `--X` exists; flag the three spelling styles (`--no-`, `--disable-`, `--skip-`).
   CHECK CLASS: deterministic. Probe: surface file. Algorithm: build set of longs; for each starting `no-`, check `long[3:]` exists; scan for `disable-`/`skip-`/`without-` prefixes.

7. Rule: A flag with a documented env link MUST be named `<PREFIX>_<UPPER_SNAKE(long)>`.
   Rationale: ocx C05; agents derive env names from flag names.
   Verify: compare `env` to derived name.
   CHECK CLASS: deterministic. Probe: clap getter or surface `env[].flag`. Algorithm: `expected = PREFIX + long.upper().replace('-','_')`; mismatch is a finding. Not decidable from `--help` (0 `[env:` markers on ocx).

8. Rule: A repeatable flag MUST document its list grammar (one value per use; delimiter or none) and MUST NOT be both repeatable and comma-split without a `delimiter` field.
   Rationale: ocx `-g ci,lint -g release` accepts both; agents guess one.
   Verify: surface `repeatable` true requires `delimiter` field present (may be null).
   CHECK CLASS: deterministic for presence, judgment for wording. Probe: surface file. Algorithm: if `repeatable` and `delimiter` key absent, finding.

9. Rule: Flags that cannot be combined MUST be declared (`conflicts`), not documented only in prose.
   Rationale: ocx `--global` vs `--project`: declared; undeclared pairs fail at runtime.
   Verify: help text containing "cannot be used with" or "mutually exclusive" while `conflicts` is empty.
   CHECK CLASS: deterministic (grep + field). Algorithm: scan help for phrase; require `conflicts` on at least one side; abstain on `help`-only extractors.

10. Rule: Command path first segments MUST come from the fleet verb registry `verbs.toml` (add, remove, list, show, ...).
    Rationale: consistency across tools; grim has 17 verbs, 9 nouns.
    Verify: segment membership.
    CHECK CLASS: deterministic. Algorithm: `path[0]` in registry or in `nouns` list; exempt entries cite a decision.

11. Rule: Every command and every non-hidden arg MUST have non-empty help (C01).
    Rationale: agents read help; empty help yields guesses.
    Verify: help text length > 0.
    CHECK CLASS: deterministic. Probe: help walk. Algorithm: for each flag row, description column non-empty.

12. Rule: Clap projects MUST have a test that calls `Command::debug_assert`; argparse projects MUST pass `allow_abbrev=False` to `ArgumentParser`.
    Rationale: catches duplicate names/shorts; abbreviations silently re-bind flags.
    Verify: grep `debug_assert()` in `tests/` or `src/`; AST on `ArgumentParser` keywords.
    CHECK CLASS: deterministic. Probe: grep / AST. Algorithm: `rg 'debug_assert\(\)'` count >= 1; AST `Call` to `ArgumentParser` with `allow_abbrev=False`.

13. Rule: A project-pinned deviation (ocx `-g`, root-only flags, no `--version`) MUST appear in `exemptions.toml` with `rule`, `pointer`, `reason`, `decision`, and the decision path MUST exist; an entry matching no finding MUST fail the run.
    Rationale: pinned decisions pass a catalog MUST without weakening the rule; stale entries rot.
    Verify: run linter; stale list empty; decision path resolves.
    CHECK CLASS: deterministic. Probe: schema lint of TOML + path exists. Algorithm: subtract entries from findings, collect unused entries, fail on any; `os.path.exists(decision.split('#')[0])`.

14. Rule: Extractors MUST not guess hidden state; hidden flags and commands appear in `surface.json` only when extracted natively.
    Rationale: help walk lost 13 of 13 hidden flags and 6 hidden nodes on ocx.
    Verify: `extractor.lost` contains `hidden` for kind `help`.
    CHECK CLASS: deterministic (field check).

15. Rule: A flag that takes a secret MUST NOT be a plain value flag (C08): it takes a file, an env name, or a reference.
    Rationale: argv leaks into process lists; ocx has 8 exempted `--key` cases that name a reference.
    Verify: grep long names against `token|password|secret|key` and check value type is a reference.
    CHECK CLASS: judgment. Reading heuristic: "does the value contain the secret itself, or a pointer to it?" The reviewer answers that question for each hit.

16. Rule: Output-destination flags SHOULD spell `--output`/`-o`; the `-o` letter belongs to output.
    Rationale: ocx C06; Salesforce `dash-o` warns on misuse.
    Verify: grep `--out`, `--outfile`, `--dest`, `--to` against the registry.
    CHECK CLASS: deterministic for spelling (synonym list), judgment for "is this an output destination?".

## AI-agent angle

Designing mistakes:
- Invents a new spelling for a flag the fleet already has (`--config-file` vs `--config`, `--no-color` vs `--color=never`). Check: S03/S04 against the fleet vocabulary file (grep).
- Gives optional-value flags without `require_equals`, then docs say "needs `=`" in prose. Check: S04.
- Documents env as "mirrors --x" but names it differently. Check: S07.
- Adds `--no-x` without `overrides`, so `--x --no-x` order is undefined. Check: S05 plus `overrides` presence.
- Writes `add_argument` in a loop, so AST extraction misses flags. Check: AST reports dynamic-name calls; require 0.
- Uses `-h` for something else. Check: S11.

Calling mistakes:
- Passes a flag that exists only on another tool (copies `--locked` for `--frozen`; grim and ocx differ). Check: verify against `surface.json` before executing (arXiv 2609.11957 style); abstain when `extractor.lost` includes the flag family.
- Passes a hidden or deprecated flag it saw in older help. Check: compare `deprecated` field and the `retired` table.
- Assumes `--flag value` for an `=`-only flag. Check: S04 field `require_equals`.
- Splits a list on commas when the flag is repeatable-only. Check: S06.
- Treats a help-only verifier "unknown flag" as an error when the flag is hidden. Check: fidelity line lists hidden lost; abstain.

## Contested / evolving

- Canonical surface format: usage (KDL, v7.6.0 as of 2026-12 per its nav) is the richest and has two exporters; OpenCLI v0.1 is a proposal; swift dump is V0 experimental. Trend: tools export a native machine surface; no convergence yet.
- Should the checker prefer a runtime native extractor (needs build) or the help walk (works on any binary)? Depends on whether the repository owns the tool. Owned tool: native. Third-party tool: walk with `lost` list.
- Short flag registry: `-o` output, `-f` format vs force varies by tool. The ocx contract picks pointer-keyed exemptions, Salesforce picks bans (`no-h-short-char`). Trend: bans for a short list, registry for the rest.
- `--no-x` pairs: `BooleanOptionalAction` (3.9) is standard in Python; clap uses `overrides_with`. Both are deterministic to read, but clap hides the link from getters except via `overrides`.
- Python 3.15 changes to `BooleanOptionalAction` (single-dash, prefix_chars) come from the 3.15 docs on the fetched page; era-specific.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://usage.jdx.dev/spec/ | usage spec overview (KDL, effects, precedence) | v7.6.0 nav, 2026 | Candidate canonical format; states no spec version |
| https://usage.jdx.dev/spec/reference/flag | flag node reference | 2026 | Full property list: env, negate, var, deprecated, require_equals |
| https://usage.jdx.dev/cli/ | usage CLI (generate, lint) | v7.6.0 | `usage lint`, generators |
| https://usage.jdx.dev/spec/integrations/clap | clap_usage integration | clap_usage v5, 2026 | Documents what clap getters cannot export |
| https://usage.jdx.dev/spec/integrations/cobra | cobra exporter | Go dev preview | Cobra mapping limits |
| https://opencli.org/ | OpenCLI spec | v0.1 proposal | Option/argument fields; proves gap on env/default |
| https://pkg.go.dev/github.com/bcdxn/opencli/oclispec | Go implementation of OpenCLI | variant versions | Shows version fragmentation |
| https://docs.rs/clap/latest/clap/struct.Command.html | clap Command API incl. `debug_assert` | clap current, 2026 | Documented limit on `ArgMatches` |
| https://docs.python.org/3/library/argparse.html | argparse reference | 3.15 notes | No public action enumeration; `allow_abbrev`, `BooleanOptionalAction` |
| https://github.com/tj/commander.js/blob/master/Readme.md | commander README | current | `.opts()`, `.helpInformation()`; introspection arrays undocumented |
| https://pkg.go.dev/github.com/spf13/cobra/doc | cobra doc generators | current | `GenYaml*`, `GenMarkdown*`, `GenMan*` |
| https://github.com/apple/swift-argument-parser/blob/main/Sources/ArgumentParserToolInfo/ToolInfo.swift | ToolInfoV0 / ArgumentInfoV0 | main, 2026 | Fields of the dump; V0 versioning |
| https://raw.githubusercontent.com/kubernetes/kubectl/master/pkg/cmd/util/sanity/cmd_sanity.go | kubectl sanity checks | current | The only 3+1 check list that runs in kubectl CI |
| https://raw.githubusercontent.com/kubernetes/kubernetes/master/hack/verify-cli-conventions.sh | kubectl conventions verify script | current | Shows how the check is wired into CI |
| https://github.com/salesforcecli/eslint-plugin-sf-plugin | Salesforce CLI ESLint rules | current | 20+ flag lint rule names |
| https://arxiv.org/abs/2609.11957 | Pre-action verification for LLM agents | submitted 2026-08-09 | Help coverage is the source of all false positives |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/contract/baseline/cli.json | ocx surface document | ocx 0.6.8 | Ground truth for what a native surface carries |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_sdkgen/src/lint.rs | ocx C01-C09 and exemption/stale logic | ocx 0.6.8 | Working implementation to port |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/contract/exemptions.toml | 12 pinned exemptions | ocx 0.6.8 | Contract shape and ratchet |
| /home/mherwig/dev/ocx-sh/grimoire-lore/skills/ux-cli/checks/cli_matrix.py | catalog behavioural matrix | catalog HEAD | Did-not-run semantics and walker precedent |
