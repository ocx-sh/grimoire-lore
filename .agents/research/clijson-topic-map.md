---
title: CLI arguments and JSON spec design - topic map and wave selection
program: clijson
date: 2026-12-11
model: opus
---

# CLI arguments and JSON spec design: topic map and wave selection

This map merges the 11 landscape scouts in `.agents/research/clijson-topic-map/` with the 6 grounding audits in `.agents/research/clijson-audit/`. It deduplicates their candidates into rows M001 to M204, selects 10 topics (24 dives) for this wave, records the deferred backlog, and proposes the artifact set. Each selected topic is a question.

## How to read this map

Scout and audit references use these prefixes. A scout reference is the row number in that file's candidate table.

| Prefix | Source file |
|---|---|
| CC | `clijson-topic-map/cli-canonical.md` |
| CX | `clijson-topic-map/cli-codified.md` |
| CF | `clijson-topic-map/cli-failure.md` |
| CP | `clijson-topic-map/cli-practitioner.md` |
| CR | `clijson-topic-map/cli-recent-shifts.md` |
| CK | `clijson-topic-map/consistency-and-checkability.md` |
| JC | `clijson-topic-map/json-canonical.md` |
| JX | `clijson-topic-map/json-codified.md` |
| JF | `clijson-topic-map/json-failure.md` |
| JP | `clijson-topic-map/json-practitioner-shifts.md` |
| SM | `clijson-topic-map/seam-cli-json-config.md` |
| OA | audit `clijson-audit/ocx-argument-surface.md` (class number) |
| GA | audit `clijson-audit/grim-argument-surface.md` (section number) |
| CI | audit `clijson-audit/config-inventory.md` (gap-table ID A1-A29, B1-B28, or section) |
| JO | audit `clijson-audit/json-output-contracts.md` |
| JS | audit `clijson-audit/json-file-formats-and-schemas.md` |
| SC | audit `clijson-audit/scripts-and-secondary-clis.md` (drift class) |

Columns:

- **Dom**: A = argument design, B = JSON document design, S = the seam where flags, env vars, config files and JSON meet, F = family-wide (both domains).
- **Coverage** is measured against the shipped catalog, naming the owner: `uncovered`, `partial: <owner IDs>`, or `covered: <owner IDs>`. Owners: `ux-cli` (UX-CLI, UX-TEXT, UX-ACT rows), `ux-agent-interfaces` (UX-AGENT rows), `rust-quality-reference` (CLI, EXIT, DATA-FMT, DATA-DET, DATA-DIG), `go-quality-reference` (GO-CLI), `python-quality-reference` (PY-CLI), `swift-quality-reference` (SW-CLI), `csharp-quality-reference` (CS-JSON), `code-docs-reference` (SRF).
- **Check**: `D:` deterministic, with the probe, lint or grep that decides it. `J:` judgment, with the named reading heuristic.
- **Pri**: high, medium or low for this fleet. The "Why" column justifies it against measured drift, not against CLIs in general.
- **Disposition**: the selected `<topic prefix> / <dive>` that owns the row, `deferred`, or `routed: <owner>` for rows an existing artifact already decides.

## Frame

### The two domains

- **A. CLI argument design.** The grammar and vocabulary of a command line: subcommand taxonomy, flags versus positionals, flag names, short letters, value syntax, booleans and negation, list values, `--` and `-`, environment and config precedence, defaults, deprecation, and consistency across commands and tools.
- **B. JSON spec design.** Any JSON a program emits or reads: report documents, error documents, config and manifest files, lock and state files, wire files read by many versions, JSON Lines streams, and the JSON Schemas that describe them.

The seam between them (flag, env var, config key and document key naming one another; output selection; JSON taken as input through an argument) is treated as its own topic, because both scouts and audits found the sharpest cross-tool traps there.

### Adopting codebases

| Codebase | Language and parser | Audited in this program |
|---|---|---|
| ocx CLI (`ocx-sh/ocx`, HEAD fae8ca750, 0.7.0 pre-release; installed 0.6.8) | Rust, clap 4 derive; exported surface `crates/ocx_schema/tests/golden/cli.json` | full: arguments, reports, errors, schemas |
| grim CLI (`grimoire-rs/grimoire`, HEAD 9d4f4462, 0.17.1-dev; installed 0.16.0) | Rust, clap 4 derive; no exported surface | full |
| ocx-mirror | Rust, clap | source only (62 `#[arg]`) |
| grim indexer (`grimoire-rs/indexer`) | TypeScript, commander 15 | source only (32 options) |
| indexbot | Python, argparse | source only (38 flags) |
| grimoire-lore check scripts (`skills/*/checks/*.py`) | Python, argparse in 60 of 72 | full (AST) |
| index, website, vscode, grim-gui, grim-mirror | JSON files and schemas only, or not measured | schemas only; vscode, grim-gui, grim-mirror argument and JSON surfaces were not measured |

### Where the audits contradict the premise

The premise was "the fleet's arguments and JSON are inconsistent and need rules". The audits support a narrower and different diagnosis.

1. **Mechanics are already consistent inside each tool.** ocx: 0 non-kebab long flags of 437, 0 non-snake choice values of 39 flags, 72 of 82 multi-use flag names identical in every attribute, 9 CLI lint rules (C01 to C09) already in `task verify` (OA verdict). grim: 0 casing violations, 0 short-letter collisions, 10 global flags identical on 44 of 44 nodes (GA verdict). Scripts: 342 of 342 flags kebab, 0 short flags (SC). A charset or casing lint finds nothing today. It is a regression guard, not a fix.
2. **The drift is semantic and cross-tool.** One name with several meanings (`--force` has 4 meanings in ocx and 4 in grim; ocx `--output` has 5 value shapes; `--config` is the tool config in ocx and the project file in grim; scripts use `--json` for an input file). One concept with several names (`--jobs` and `--threads -j`; `--dry-run` and `--check`; `--frozen` and `--locked`; 6 spellings of "the manifest path" in grim; 6 spellings of "tree root" in scripts). One concept as a flag in one command and a positional in its sibling (ocx package target, 6 spellings; grim artifact kind, 3 forms). Rules that pay off are vocabulary and meaning rules with a registry, not syntax rules.
3. **ocx's JSON is not inconsistent; the fleet has a policy fork.** ocx: 62 of 62 report roots versioned, 0 `null` in the published schema, 1393 of 1395 keys snake_case, 27 contract lints, a baseline differ and a break ledger (JO). grim is uniform by a different, documented policy: explicit `null` on 70 of 70 optional fields with `skip_serializing_if` banned, no `schema_version` on 31 reports by an additive-only doctrine, kebab-case enum values. A rule that says "omit null" or "always version" breaks one tool's documented contract. The portable rule is "declare the policy in one place and enforce it with a check", plus a default for new tools.
4. **The fleet's reference tool fails shipped catalog MUST rules, knowingly.** ocx has no `--version` (UX-CLI-08), its 15 root flags are rejected after the subcommand (UX-CLI-12, UX-AGENT-01), and `-g` means `--global` at the root and `--group` below it, with a documented exemption (`contract/exemptions.toml:5-9`). The catalog has no exemption mechanism, so these rules are not portable as written. The selection includes the mechanism (FAM-GATE).
5. **The catalog contradicts itself.** The error envelope is pinned four ways (Rust CLI-04, Swift SW-CLI-29 and C# CS-JSON-19, ocx live, grim live) and UX-AGENT-09 defers spelling to "the language set". UX-AGENT-09 says `retryable` is sent as `false` too; grim omits it when false by design. Usage exit code is 64 everywhere except PY-CLI-05, which mandates argparse's 2. UX-AGENT-08 is an ID gap. The selection includes the reconciliation (JDOC-SHAPE / error-envelope-reconciliation).
6. **The catalog's own check scripts fail the catalog's own rule.** 14 scripts offer `--format json`, 0 emit `schema_version` (UX-AGENT-04), 10 print a bare top-level array, and they use 4 different location keys. 58 of 72 have no machine output at all (SC). Any rule set the program ships must be dogfooded on these scripts first.
7. **The best existing rules are not portable.** ocx's IC-01 to IC-22, lints C01 to C09 and L01 to L18, the `cli.json` surface export, the conformance corpus and the ledger are the strongest material in the fleet, and they name `OCX_*`, `ocx_sdkgen` and `reports/v1`. Much of this wave is porting and generalising a working system, not inventing one.
8. **Versions on disk lag source.** Installed ocx 0.6.8 lacks 10 commands of HEAD; installed grim 0.16.0 teaches `grim hook allow` while docs teach `grim consent allow`. Any rule that cites a fleet flag must carry a version.

## Measurements made for this map

The audits did not measure parser settings that decide several rows. These counts were taken on 2026-12-11.

| Fact | Value | Command (run under `bash`; zsh aborts on the unmatched glob) |
|---|---|---|
| argparse scripts that disable prefix abbreviation | 0 of 60 | `git grep -l -E 'ArgumentParser\(' -- 'skills/*/checks/*.py' 'scripts/*.py' '.claude/skills/*/scripts/*.py' \| wc -l` = 60; `git grep -l 'allow_abbrev *= *False' -- '*.py' \| wc -l` = 0 |
| Python JSON emitters that refuse NaN | 0 | `git grep -l 'allow_nan' -- '*.py' \| wc -l` = 0 |
| Check scripts that sort keys | 2 | `git grep -l 'sort_keys' -- 'skills/*/checks/*.py' \| wc -l` |
| grim optional-value flags with `require_equals` | 0 of 3 | `grep -rnE 'num_args *(=\|\() *0 *\.\.=? *1' grimoire/src --include='*.rs' \| wc -l` = 3; `grep -rn require_equals grimoire/src --include='*.rs' \| wc -l` = 0 |
| ocx optional-value flags with `require_equals` | 7 of 7 | OA M5 |
| `Command::debug_assert()` test | ocx 1 (`crates/ocx_cli/src/app.rs:819`), grim 0, ocx-mirror 0 | `grep -rn 'debug_assert()' <src> --include='*.rs'` |
| clap `infer_subcommands` / `infer_long_args` | 0 in ocx, grim, ocx-mirror | `grep -rnE 'infer_(subcommands\|long_args)' <src> --include='*.rs'` |
| ocx external-subcommand catch-all | 1 (`crates/ocx_cli/src/command.rs:500`) | `grep -rn external_subcommand crates --include='*.rs'` |
| `allow_hyphen_values` sites | ocx 20, grim 1, ocx-mirror 0 | `grep -rn allow_hyphen_values <src> --include='*.rs' \| wc -l` |
| `value_terminator`, `trailing_var_arg`, `last = true` | ocx 23, grim 2, ocx-mirror 0 | `grep -rnE 'value_terminator\|trailing_var_arg\|last *= *true' <src> --include='*.rs' \| wc -l` |
| New rule-ID prefixes free | `ARGS`, `JDOC`, `JSCH`, `SEAM`, `FAM`: 0 bare uses each | `git grep -h -o -E '(^\|[^A-Za-z0-9-])P-[0-9]{2,3}\b' -- rules skills .agents/research \| wc -l` per prefix P. `JSON-`, `CFG-`, `SURF-` are taken in research files; `CLI`, `API`, `DATA`, `LINT` are taken by the Rust set |

## The map

### A. Value grammar

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M001 | Does every valued flag accept `--f v` and `--f=v`, and do docs and skills show the attached form for scripts? | CC1, CX17, CP30, CK34 | A | uncovered | D: probe both forms per flag from a surface dump; grep docs code blocks | low | clap and argparse accept both; only doc form drifts | ARGS-VAL / typed-values-and-lists |
| M002 | Must an optional-value flag attach its value with `=`, so it never consumes the next word? | CC2, CF5, CP4, CR16, CX17 | A | uncovered | D: grep `num_args(0..=1)` without `require_equals`, argparse `nargs='?'` on an option; probe `--opt operand` | high | grim 0 of 3 optional-value flags set `require_equals` (`--project [<PATH>]`, `--compression` x2); ocx 7 of 7 do | ARGS-VAL / typed-values-and-lists |
| M003 | Does an optional value use a named sentinel (`none`, `auto`) rather than an empty string? | CC3 | A | uncovered | J: "can the value be empty?" | low | no fleet instance | ARGS-VAL / typed-values-and-lists |
| M004 | Is negation one scheme (`--x` / `--no-x`, positive names, last-wins), with an orphan `--no-x` allowed only as an off-switch for default-on behaviour? | CC13, CX7, CF8, CP3, CR1, CK9, CI A6 | A | partial: ux-cli colour flags only | D: every `--no-X` in the dump has a positive twin or is a declared off-switch; probe `--x --no-x` in both orders | high | ocx 46 pairs plus 12 orphans in one shape; grim 3 negation styles (`--no-X`, `--clear-X`, `rate --remove`) and `--insecure` negatable on `set` only | ARGS-VAL / booleans-and-negation |
| M005 | Does a switch reject a value (`--flag=false`, `--flag false`) with a usage error? | CC14, CX8, CF7, CK9 | A | uncovered | D: probe `--switch=false` | high | agents write `--force=true`; behaviour across clap, argparse and commander not measured | ARGS-VAL / booleans-and-negation |
| M006 | Can "leave unchanged" be told apart from false (pair with no default, `Option<bool>`, an enum)? | CX9, CP17, GA 4.5 | A | uncovered | J: "third-state test" on update and set commands; D: `Option<bool>` in argument structs | medium | grim `--trust-workspace` pair has a documented third answer; indexbot `--no-arm` / `--arm-only` where one enum would do | ARGS-VAL / booleans-and-negation |
| M007 | Is a boolean ever declared required? | SC (ocx-mirror `patch.rs:77`) | A | uncovered | D: grep `required` on a `SetTrue` arg | low | 1 instance | ARGS-VAL / booleans-and-negation |
| M008 | Is a list flag repeatable, comma-delimited or both, by one family rule, with no greedy multi-value option before an operand? | CC16, CX10, CX11, CF6, CP29, CR17, CI A8 | A | uncovered | D: dump shows `Append` XOR `value_delimiter`; probe `--x a b operand` | high | ocx 3 grammars (comma+repeat 14, repeat 27, comma-string 1); grim 3; scripts repeat 34, comma 6-8, nargs 7; ocx `package announce` splits `--tags` and not `--yank` | ARGS-VAL / typed-values-and-lists |
| M009 | Does a `KEY=VALUE` flag split on the first `=` only, so the value may hold `=` and `,`? | CX12 | A | uncovered | D: fixture `--env a=b=c` | medium | ocx `--env` grammar on 10 commands, `--annotation`; scripts mix `NAME=VALUE` and `KEY=VALUE` metavars | ARGS-VAL / typed-values-and-lists |
| M010 | Is a repeated scalar flag last-wins, append or an error, stated and tested? | CC15, CF34, CR17 | A | uncovered | D: probe `--n 1 --n 2` | medium | clap errors, argparse takes the last: the fleet's answer depends on the framework | ARGS-VAL / typed-values-and-lists |
| M011 | Does `--` end option parsing on every command, including commands that pass arguments to a child? | CC4, CF2, CF15, CP5, CR15, CX16, CK34 | A | partial: UX-CLI-02 (`--` in usage line) | D: probe `tool cmd -- --not-a-flag` | high | ocx `exec` needs `--` before its argv; 23 terminator sites in ocx | ARGS-VAL / end-of-options-and-hyphen-values |
| M012 | Is `-` stdin or stdout on every file operand, documented, and never a default value? | CC5, CF17, CP7, CR14, SM14 | A | uncovered | D: `echo x \| tool cmd -`; grep help | medium | ocx `-` on 3 inputs and `sbom --output`; 15 scripts read stdin; no rule | ARGS-VAL / end-of-options-and-hyphen-values |
| M013 | Do negative numbers and hyphen-leading values work through `=`, with `allow_hyphen_values` set per argument and never command-wide? | CC34, CF13, CF14, CP6 | A | uncovered | D: grep placement; probe `--offset -1` | medium | 20 `allow_hyphen_values` sites in ocx, all on passthrough commands | ARGS-VAL / end-of-options-and-hyphen-values |
| M014 | Are prefix abbreviations of long flags and subcommands disabled? | CC17, CC18, CF4, CP1, CR2, CX18 | A | partial: UX-CLI-11 (subcommands) | D: grep `allow_abbrev=False`; probe `--verb` for `--verbose` | high | 0 of 60 argparse scripts disable it (measured), so every check script accepts prefixes; clap `infer_*` 0 | ARGS-VAL / end-of-options-and-hyphen-values |
| M015 | Is short-flag bundling (`-abc`, `-ofile`, `-vv`) allowed or refused? | CC21, CR33 | A | uncovered | D: probe | low | the fleet has few short letters; scripts have none | deferred |
| M016 | Are response files (`@file`) supported or refused, and can a literal `@` be passed? | CC38, CF28, CR32 | A | uncovered | D: probe `tool @x` | low | no fleet tool supports them | deferred |
| M017 | Are enum values listed in help, matched with a stated case rule, and listed again in the error? | CC36, CX37, CP28, CR24, CF33 | A | partial: UX-CLI-09 (commands only) | D: probe `--format bogus`, `--format JSON` | medium | grim `--log-level` is a free string while its 3 sibling presentation flags are enums | ARGS-VAL / typed-values-and-lists |
| M018 | Do duration, size and count values use one grammar (`30s`) or carry the unit in the flag name, with `0` meaning stated? | CC35, CX22, CK10, CF30, CF33, CI A16 | A | uncovered | D: name regex; probe `30` and `30s` | high | ocx 3 duration grammars (`--pause 4h`, `--expires-in-days`, env `\d+[smhd]?` with bare digits as seconds); scripts `--timeout` unitless x5 beside `--budget-ms` | ARGS-VAL / typed-values-and-lists |
| M019 | May options follow operands (permutation), or only precede them? | CC37, CF16, CP31 | A | partial: UX-CLI-12 (global flags) | D: probe permutations | low | clap and argparse permute; no drift | deferred |

### B. Operands and command shape

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M020 | What may be an operand (the subject) and what must be a flag, and is a concept never an operand in one command and a flag in its sibling? | CC6, CC7, CP8, CP9, CR13, CI A9 | A | uncovered | D: dump positional names per concept; J: "named-role test" | high | ocx package target has 6 spellings (flag `--identifier` x6, `IDENTIFIER` x5, `PACKAGE` x3, `PACKAGES` x14, `SOURCE`); grim kind is positional x3 and a flag x6; ocx-mirror `--spec` flag x10, positional x6; indexer `[root]` x9 vs `--root` x1 | ARGS-CMD / operands-versus-flags |
| M021 | When is a required flag acceptable, and is it never the primary subject? | CC30, CP9, OA M2 | A | uncovered | D: count required flags; J: named-role test | high | ocx 12 required flags, 3 of them the target package; ocx-mirror 6; indexbot 7; scripts 12 | ARGS-CMD / operands-versus-flags |
| M022 | Does a command take at most one operand kind, with the output always a flag? | CC6, CC7, CP8 | A | uncovered | D: parse usage lines | medium | grim `release <PATH> <REFERENCE>` is the only reference-second command | ARGS-CMD / operands-versus-flags |
| M023 | Are operand names and plurality the same across sibling commands? | OA class 6, GA 4.9 | A | uncovered | D: dump value names | medium | ocx project tier `NAMES` vs package tier `PACKAGES` on 7 twin commands; grim `<REFS>` vs `<REFERENCE>` | ARGS-CMD / operands-versus-flags |
| M024 | Do positional ordering rules hold (required before optional, one variadic last), checked by the parser's own self-test? | CX5, CX6, CK23 | A | uncovered | D: grep `Command::debug_assert` in tests | medium | ocx 1, grim 0, ocx-mirror 0 (measured) | FAM-GATE / surface-extraction-and-lint |
| M025 | Is the grammar noun-verb or verb-noun, with a depth cap and singular group nouns? | CC10, CX26, CP20, CR11 | A | partial: UX-CLI-07 (groups nouns, leaves verbs) | D: tree depth; J: order | medium | ocx depth 3 and 11 noun leaves; grim `export plugin` is the one verb-first group | ARGS-CMD / command-taxonomy-and-verbs |
| M026 | Is there a family verb registry with meanings, inverses and forbidden synonyms? | CC11, CC12, CX26, CX27, CK4, CF21, CI A17, CI A18 | A | partial: UX-CLI-07 (no unexplained synonyms per level) | D: leaf verbs against the registry; J: verb semantics table | high | ocx `update` has 4 meanings, 16 of 53 leaf names reused, `patch publish` beside 4 `push`; grim 7 removal verbs and 7 read verbs; grim `describe` vs ocx `inspect` | ARGS-CMD / command-taxonomy-and-verbs |
| M027 | Are subcommand aliases explicit, documented and budgeted? | CC18, CX29, CP38, CF26 | A | partial: UX-CLI-11 | D: alias list from the dump | low | ocx 4 aliases; grim `hook [alias: consent]` became a separate command | ARGS-CMD / command-taxonomy-and-verbs |
| M028 | Do built-ins win over external subcommands, with no catch-all and overlaps reported? | CP2, CF25, CF26 | A | partial: UX-CLI-10 | D: grep `external_subcommand`; probe an unknown word | medium | ocx catch-all (`command.rs:500`) answers `ocx run` with plugin install text | ARGS-CMD / command-taxonomy-and-verbs |
| M029 | Does a flag ever change the verb (mode flag), or does one command do two jobs by argument shape? | CP21, CP22 | A | uncovered | J: "does the flag change the verb?" | low | ocx `update --check` turns an update into a probe that exits 65 | ARGS-CMD / command-taxonomy-and-verbs |
| M030 | Do twin commands across tiers (project vs package) share a verb only when they share a meaning? | OA class 9 | A | uncovered | J | medium | 7 project and package twins in ocx with different operands | ARGS-CMD / command-taxonomy-and-verbs |
| M031 | Are flag relations (conflicts, requires, exactly-one) declared in the parser, with an error naming both flags? | CX24, CX25, CI A15 | A | uncovered | D: grep handler code for "cannot be used with"; probe a conflicting pair | medium | ocx-mirror `sbom.rs:57-77` is the only declared site found | ARGS-CMD / operands-versus-flags |
| M032 | Is one argument used per concept, not `--x-url`, `--x-path` and `--x-file` siblings? | CX24, CK12 | A | uncovered | D: sibling-suffix detection | low | ocx `--identity-token-file` / `--identity-token-stdin` | ARGS-CMD / operands-versus-flags |
| M033 | Is there an idempotency vocabulary (`--if-exists`, `ensure`, `apply`)? | CP33, JP34 | A | partial: UX-ACT-16 | D: run twice | low | no fleet instance | deferred |
| M034 | Does a long-running command block or return a handle plus a status command? | CR28 | A | uncovered | J | low | no fleet instance | deferred |
| M035 | Is the working directory implicit state, and is "change directory" kept apart from "locate project"? | CR38, CP32 | S | uncovered | D: probe from two directories; J | medium | grim `--config` is the project file; ocx `--project` vs `-g` | SEAM / precedence-and-provenance |

### C. Flag vocabulary and short letters

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M036 | Does one concept have one long name across commands and tools? | CC22, CX3, CP10, CR12, CK2, CF22, CI A4 | F | partial: UX-ACT-17 (`--force`, `--yes`), UX-AGENT-02 (`--format json`) | D: synonym table over surface dumps; J: new concepts | high | ocx 5 output-sink spellings, `--jobs` vs `--threads -j`; grim manifest path x6, `--client` vs `--vendor`, `--output` vs `--out`; scripts tree root x6 | FAM-VOC / flag-and-short-letter-registry |
| M037 | Does one long name have one meaning and one value type everywhere? | CK2, CF22, CX3, OA class 2, GA 4.2, SC drift 1 | F | partial: UX-ACT-17 (`--force` only) | D: name to (type, short, value name) conflict table; J: meaning | high | ocx 6 names with 2+ meanings, grim 5, scripts `--repo`, `--baseline`, `--update`, `--check`, `--json` (input), `--host` (4 types); `--config` opposite scope across ocx and grim | FAM-VOC / flag-and-short-letter-registry |
| M038 | Is there a short-letter registry (`-h -V -v -q -o -f -n -y -g -p`) with `-v` decided between verbose and version? | CC19, CX2, CP11, CR34, CK5, CI A3 | F | partial: UX-CLI-12 (no meaning change below root), UX-CLI-08 | D: short to long map across tools | high | ocx `-g` is global at root and group below (exempted); grim `-g` is global only; ocx-mirror `-v` is verbose on `version` | FAM-VOC / flag-and-short-letter-registry |
| M039 | Does every short letter have a long form, and no destructive command a short letter? | CC20, CP12 | A | partial: UX-ACT-12 to 17 | D | low | ocx `-f` only on `package create --force` | FAM-VOC / flag-and-short-letter-registry |
| M040 | Do check scripts gate severity with one polarity (`--must-only` narrows vs `--strict` widens)? | SC drift 2 | F | uncovered | D: grep | high | 9 scripts `--must-only`, 2 `--strict` with two meanings; `--must-only` passed to `yt_manifest_check` exits 2 | FAM-VOC / flag-and-short-letter-registry |
| M041 | Are cross-cutting flags defined once in a shared module? | CK29, OA pattern 3, GA pattern 2 | A | partial: rust-quality-reference CLI-10 (global flags struct) | D: long name defined in more than one module; dump attribute equality | medium | ocx 36 shared option files give 72 of 82 identical names; grim flattened provenance group | FAM-GATE / surface-extraction-and-lint |
| M042 | What do `--dry-run`, `--check`, `--frozen`, `--locked` and `--offline` each mean, and with which exit codes? | CI A21, CX36, CK30 | F | partial: UX-ACT-13 (`--dry-run`) | D + J | high | ocx `--check` x6 (exit 65 on `update`), ocx `--frozen` vs grim `--locked`; grim `status --check` is a live re-check; scripts `--check BASELINE` valued vs boolean in indexer and indexbot | FAM-VOC / flag-and-short-letter-registry |
| M043 | Is there one quiet and verbosity ladder (`-q`, `-v`, `--log-level`)? | CC23, CC24, CP37, CI A22 | F | partial: SW-CLI-28, rust-quality-reference CLI-08 | D: probe | medium | ocx `-v` has 4 local meanings; grim has no `-q`; scripts have none | FAM-VOC / flag-and-short-letter-registry |
| M044 | Are global flags accepted before and after the subcommand? | CX34, CP31 | A | covered: UX-CLI-12, UX-AGENT-01 | D: `cli_matrix.py` | high | ocx 15 root flags, 0 global, 20 of 20 spellings rejected after the subcommand; indexer has no globals by a security decision | routed: ux-cli (exemption mechanism in FAM-GATE / surface-extraction-and-lint) |
| M045 | Is `--version` a flag? | CI 5.1, OA class 13 | A | covered: UX-CLI-08 | D | high | ocx exits 64 on `--version` | routed: ux-cli (exemption mechanism in FAM-GATE) |
| M046 | Do subcommands shadow global flags with a different meaning? | GA 4.14 | A | uncovered | D: dump | low | grim 3 commands, 6 shadows | FAM-VOC / flag-and-short-letter-registry |
| M047 | Do value placeholders (`<PATH>`, `<FILE>`, `<DIR>`, `<WHEN>`) come from a closed vocabulary? | CX39, CI A14, OA class 10, GA 4.10 | A | uncovered | D: dump value names | low | ocx `--output` has 4 value names; grim `<NAME>` has 5 meanings | FAM-VOC / flag-and-short-letter-registry |
| M048 | Are repeatable flag names singular or plural by one rule? | CC9, CX28, GA 4.9 | A | uncovered | D | low | ocx 38 of 41 singular; grim `--authors` plural with one value | FAM-VOC / flag-and-short-letter-registry |
| M049 | Is there a domain-term glossary across tools (registry, index, scope, project, global, platform, kind, config)? | CI A26 | F | uncovered | J + D: glossary file grepped over help and keys | high | ocx `--index` is a directory, grim `--index` a URL; `--kind` has 3 value vocabularies in grim | FAM-VOC / field-and-term-glossary |
| M050 | Do long flags match `^--[a-z][a-z0-9]*(-[a-z0-9]+)*$`? | CC8, CX1, CK1, CI A1 | A | uncovered (ocx lint C03 is repository-local) | D | medium | 0 violations in ocx 437, grim 68, scripts 342: a regression guard | FAM-GATE / surface-extraction-and-lint |
| M051 | Is help text machine-extractable and clean? | CC39, CF24, CX40, CK24 | A | partial: UX-CLI-04 to 06, SRF-01 to 03, CLI-12 | D | low | extraction quality decides every dump-based check | FAM-GATE / surface-extraction-and-lint |
| M052 | Does help list env vars and examples per leaf? | CR23, CP27 | S | partial: UX-CLI-05 (root examples) | D | medium | grim names an env var in 1 of 569 help rows; ocx in 59 of 338 | SEAM / name-mapping-and-env-values |

### D. Surface evolution

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M053 | Does a deprecated flag, command or env var still parse, warn once on stderr naming its replacement and removal version, and stay out of help? | CC31, CX30, CF18, CF19, CP23, CR3, CK8, CI A19 | A | uncovered (UX-CLI-07 says "propose a window") | D: probe the old spelling, exit 0 plus one stderr line | high | ocx: 0 in flight, 3 commands and 25 flags removed in 3 weeks by hard break, `RenamedFlag` specified in `AGENTS.md:25` but absent; grim: 4 mechanisms over 7 hidden items, none warns and proceeds | ARGS-EVO / deprecation-and-retirement |
| M054 | Does a retired spelling fail with the replacement named and one stable exit code? | OA class 12, GA 4.12 | A | uncovered | D: probe | medium | ocx retired env exits 78, grim retired command exits 64: one event, two codes | ARGS-EVO / deprecation-and-retirement |
| M055 | How long is the window, and can deprecation warnings be made errors in CI? | CF18, CF36, CR3 | A | uncovered | D: probe a deny-warnings switch | medium | no window exists in either tool | ARGS-EVO / deprecation-and-retirement |
| M056 | Which argument-surface changes are breaking (rename, removal, default change, new required flag or operand, enum value removal, exit-code change, env rename), and how do they map to semver? | CX31, CK7, CC32, CI A20 | A | uncovered | D: snapshot diff; J: behaviour change with the same surface | high | ocx ledger holds 78 acknowledged breaks; grim records none | ARGS-EVO / breaking-change-policy-and-stability-tiers |
| M057 | How is experimental surface marked and gated? | CX33 | A | uncovered | D: probe without the gate | medium | grim `--progress json` is experimental through 1.0 with no gate | ARGS-EVO / breaking-change-policy-and-stability-tiers |
| M058 | How does guidance cite a tool version when installed binaries lag docs? | GA 0, CI 5.2 | A | uncovered | D: compare dumps of installed and documented versions | medium | grim 0.16.0 installed vs 0.17.1 docs; ocx 0.6.8 lacks 10 commands of HEAD | ARGS-EVO / breaking-change-policy-and-stability-tiers |
| M059 | Is a golden argv corpus run when the parser framework is upgraded? | CF31, CR35, CR8, CR9, CR40 | A | uncovered | D: argv matrix test | medium | 60 argparse scripts inherit 3.14 help colour and 3.15 `suggest_on_error` defaults | FAM-GATE / surface-extraction-and-lint |
| M060 | Is argument-surface growth ratcheted? | CP39 | A | uncovered | D | low | `package push` has 21 flags | deferred |
| M061 | May a tool add aliases for flags agents commonly hallucinate? | CP38 (HN) | A | uncovered | J | low | no fleet evidence | deferred |

### E. Surface description and introspection

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M062 | Does each tool export its argument surface as committed, machine-readable JSON that CI diffs? | CC40, CP24, CP26, CR4, CR5, CR22, CK6, CK36, SM32, SM33 | A | partial: UX-CLI-13 (completion generator) | D | high | ocx `cli.json` (88 nodes, 504 args) is byte-tested and linted; grim, ocx-mirror, indexer and scripts have none | FAM-GATE / surface-extraction-and-lint |
| M063 | Does the surface description carry an effect annotation (read, write, destructive)? | CR29, SM34 | A | partial: UX-ACT-01, UX-ACT-02 | D | medium | ocx records an output mode per leaf, no effect | FAM-GATE / surface-extraction-and-lint |
| M064 | Does a registration test prove every advertised flag (`--format json`) works on every command that claims it? | CP25, CR20 | F | partial: UX-AGENT-01 | D | high | ocx `--json` after the subcommand gives plain text; grim usage errors under `--format json` give no JSON | FAM-GATE / json-sample-and-instance-gates |
| M065 | Is the agent-facing skill or AGENTS.md section generated from the surface spec? | CR37 | A | uncovered | J; D: staleness diff | low | no fleet instance | deferred |
| M066 | Is help output snapshotted and diffed? | CP24, CK22 | A | uncovered | D | medium | ocx website reference is regenerated and gated; others none | FAM-GATE / compat-differs |

### F. Flag, environment and config seam

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M067 | Is precedence flag > env > project > user > system > default, in one resolver, documented once? | CC25, CX19, CF11, CP16, CR18, SM15, CI A12 | S | partial: rust-quality-reference CLI-15, GO-CLI-15, SW-CLI-17 (per language, SHOULD) | D: one setting set in every layer | high | ocx applies env outside clap (IC-20); grim hand-codes fallbacks with 0 clap `env =` | SEAM / precedence-and-provenance |
| M068 | Can the effective value and its origin be printed? | SM16, SM45, CF11, CP16 | S | uncovered | D: probe | high | ocx has `config why`; grim has nothing equivalent | SEAM / precedence-and-provenance |
| M069 | Do list settings append or replace across layers, in which order? | SM17 | S | uncovered | D: two-layer fixture | medium | ocx `--blob-dir` repeats while `OCX_BLOB_DIR` is a path list | SEAM / precedence-and-provenance |
| M070 | Are relative paths in config resolved against the file's directory or the cwd? | SM25 | S | uncovered | D: run from another cwd | medium | not measured | SEAM / precedence-and-provenance |
| M071 | How do config `include` and `extends` work (base, cycles, optional)? | SM26 | S | uncovered | D | low | no fleet instance | deferred |
| M072 | Can a run be made hermetic (`--no-config`, `TOOL_NO_CONFIG`, `--config-file`)? | SM27 | S | partial: ocx `OCX_NO_CONFIG` | D | medium | ocx has `OCX_NO_CONFIG` and `OCX_NO_PROJECT`; grim has none found | SEAM / precedence-and-provenance |
| M073 | Does an unknown config key error, warn or pass, with a suggestion? | SM28, JF11, JP2 | S | uncovered | D: probe with a typo key | high | ocx project file strict, ocx config tolerant by design; grim strict at 66 sites | JDOC-EVO / reader-strictness-and-open-enums |
| M074 | Does a config file carry a version, and what happens when it is newer than the tool? | SM29 | S | uncovered | D: future-version fixture | medium | grim `state.json` refuses newer with "upgrade grim"; 11 of 30 schemas have no in-band version | JDOC-EVO / version-marker-and-bump-policy |
| M075 | Is the env var name derived mechanically from the flag (`--log-level` to `TOOL_LOG_LEVEL`), with exceptions listed? | CC26, CX20, CP18, CK28, SM18, CI A11 | S | partial: rust-quality-reference CLI-13, GO-CLI-14 (prefix only) | D: computed name against declared env | high | ocx lints it (C05); grim `--log-level` maps to `GRIM_LOG`, `--config` to a `GRIM_CONFIG` with another meaning, `--registry` to `GRIM_DEFAULT_REGISTRY` | SEAM / name-mapping-and-env-values |
| M076 | Which strings does a boolean env var accept, is empty the same as unset, and does an env-sourced value trip flag conflicts? | CF9, CF10, CF12, CP18, CR36, SM23 | S | uncovered | D: env matrix `1 0 true false yes "" banana` | high | ocx has 5 positive and 10 `OCX_NO_X` booleans with no documented parse table | SEAM / name-mapping-and-env-values |
| M077 | How are lists and maps written in env vars? | SM22, OA class 7 | S | uncovered | D | medium | ocx path-list vars use the OS separator while the flags repeat | SEAM / name-mapping-and-env-values |
| M078 | Which delimiter maps nested keys into env names, and do two keys ever collide? | SM21 | S | uncovered | D: round-trip mapping | low | not measured | SEAM / name-mapping-and-env-values |
| M079 | Are env prefixes collision-free across tools? | SM20 | S | uncovered | D | low | `OCX_` and `GRIM_` do not overlap | deferred |
| M080 | Do config keys mirror flag names, and are `no-` keys forbidden in config? | SM19, SM24, CI A23 | S | uncovered | D: diff schema keys against flags | high | `ocx.toml` has kebab `lazy-mode`, `no-patches` beside snake `config.toml`; grim uses dotted keys | SEAM / name-mapping-and-env-values |
| M081 | Is each flag's env var shown in its help line? | CI A11, GA 4.11 | S | partial: rust-quality-reference CLI-13 | D | medium | grim 1 of 569 rows; ocx 14 flags in prose, 0 clap `[env:]` | SEAM / name-mapping-and-env-values |
| M082 | Are standard env vars honoured (NO_COLOR, FORCE_COLOR, XDG, proxies, PAGER)? | CC28, CR6, CR7 | S | partial: ux-cli UX-CLI-20, UX-CLI-27, language colour rows | D | low | owned by existing colour rows | routed: ux-cli and language cli-contract sets |
| M083 | Are XDG locations used, with relative `XDG_*` values ignored? | CC29, CR19 | S | partial: rust-quality-reference CLI-13 | D | low | not measured | deferred |
| M084 | Are secrets kept off argv and out of config dumps? | CC27, CP19, CR30, SM42 | S | covered: rust-quality-reference CLI-11, ocx C08 | D | medium | ocx 8 `--key` exemptions; grim `--password-stdin` | routed: language cli-contract sets (dump redaction is checked in SEAM / precedence-and-provenance) |
| M085 | Which settings are env-only and which file-only? | SM43 | S | uncovered | J | low | no fleet evidence | deferred |
| M086 | Are named profiles used instead of layered files? | SM44 | S | uncovered | D | low | no fleet instance | deferred |

### G. Output selection and JSON input

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M087 | Does one flag select machine output fleet-wide, with one human value word (`plain` or `text`)? | SM1, CK13, CR20, SC drift 8 | S | partial: UX-AGENT-01, UX-AGENT-02 | D | high | scripts `text` x14 vs ocx and ocx-mirror `plain`; ocx `--json` is hand-parsed before clap and order-dependent with `--format plain`; grim has no `--json`; indexer and indexbot have no format flag | SEAM / output-selection-and-json-input |
| M088 | Is `-o` / `--output` reserved for a destination, never a format? | SM2, CI A5 | S | uncovered | D | high | fleet uses `-o` as a path everywhere; the risk is agents copying `kubectl -o json` | SEAM / output-selection-and-json-input |
| M089 | Is the output shape independent of whether stdout is a TTY? | SM3, CR21 | S | partial: colour rows only | D: pty vs pipe diff | medium | not measured | SEAM / output-selection-and-json-input |
| M090 | Is field projection offered (`--fields`, `--json FIELDS`, `--jq`), and is an unknown field a usage error? | SM4, SM5, JX43, JF39, JP24 | S | partial: UX-AGENT-06 | D | low | no fleet tool projects fields | SEAM / output-selection-and-json-input |
| M091 | How does a flag take a JSON document (`@file`, `-`, `file://`, inline), read byte-exact? | SM10, SM11, CX13, CX14, CX15 | S | uncovered | D: probe each spelling | medium | ocx `--script PATH\|-`, `--predicate`, `--tags-file`; `repo_card_check --json FILE\|-` | SEAM / output-selection-and-json-input |
| M092 | Are input document keys the same as output keys, with a skeleton generator and flag-over-file precedence? | SM12, SM13 | S | uncovered | D | low | no fleet instance | SEAM / output-selection-and-json-input |
| M093 | Does a dry-run emit the same document shape as the real run, with a marker? | SM35 | B | partial: UX-ACT-13 | D: key-set comparison | medium | ocx `--dry-run` on 8 commands; shapes not measured | JDOC-SHAPE / document-envelope-and-determinism |
| M094 | Are plan documents separately versioned and replayable? | SM36 | B | uncovered | J | low | no fleet instance | deferred |
| M095 | Can the caller pin the output format version (`--format-version`)? | JX16, SM37, SM46 | S | uncovered | D | medium | ocx publishes a per-report `contract` map; no caller pin exists | JDOC-EVO / version-marker-and-bump-policy |
| M096 | Is text output declared unstable and JSON the contract, in help? | SM9, JF38 | B | partial | J | low | neither tool states it in help | JDOC-EVO / version-marker-and-bump-policy |
| M097 | Do wrapper commands (`exec`, `run`, `test`) keep child output off the JSON stdout? | SM40, JX22, JF30 | S | partial: rust-quality-reference CLI-02 | D: probe | high | ocx has 6 `passthrough` leaves | JDOC-SHAPE / document-envelope-and-determinism |
| M098 | Do documented examples survive pwsh and cmd quoting? | SM41, CF27 | S | partial: platform rules | D: run under pwsh | low | not measured | deferred |
| M099 | Does a mutating command return a stable result object? | CX35 | B | partial: UX-ACT-15 | D | medium | not measured | JDOC-SHAPE / document-envelope-and-determinism |

### H. Exit codes and interaction (owned elsewhere)

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M100 | Is the usage exit code the same across the family (2 or 64)? | CC33, CP35, CR25, CX38, CI A24, SC drift 9 | F | covered but contradicted: EXIT-03 vs PY-CLI-05 | D | high | usage is 2 in 58 scripts and indexbot, 64 in ocx, grim, ocx-mirror, indexer and 7 scripts | FAM-VOC / flag-and-short-letter-registry (records the family row and proposes the PY-CLI-05 resolution; language rules keep ownership) |
| M101 | Is there one name for "never prompt" (`--no-input`), and does non-TTY stdin fail fast? | CC42, CP14, CP15, CR27 | A | covered: rust-quality-reference CLI-09, GO-CLI, SW-CLI | D | medium | name only goes to the registry | routed: language cli-contract sets |
| M102 | Do `--force` and `--yes` stay distinct? | CP13 | A | covered: UX-ACT-17 | D | medium | violations are counted in M037 | routed: ux-cli |
| M103 | Does an unknown flag exit with the usage code and a suggestion? | CF23, CR26 | A | covered: UX-CLI-09, clap built-in | D | low | both Rust CLIs comply | routed: ux-cli |
| M104 | What does a bare group invocation print and exit? | CC41, CR10 | A | covered: UX-CLI-01, 03, 28 | D | low | | routed: ux-cli |
| M105 | Are completions generated from the parser? | CF32, CR31 | A | covered: UX-CLI-13, CLI-14 | D | low | | routed: ux-cli |
| M106 | Is list output streamed and the pager off when not a TTY? | CX42 | A | partial | D | low | not measured | deferred |
| M107 | Does behaviour branch on a peer's version string? | CX21 | A | uncovered | J | low | no fleet instance | deferred |
| M108 | Do generated flag names keep tokens like `s3`, `sha256` intact? | CX41 | A | uncovered | D | low | no generated CLIs | deferred |
| M109 | How do single-dash long options (Terraform style) map onto `--` tools? | CX disagreements | A | uncovered | J | low | no fleet instance | deferred |

### I. Argument-boundary security

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M110 | When a tool spawns a child with a caller-supplied value, does it put `--` first or reject a leading `-` (CWE-88)? | CF1, CF3, CF35, CP40 | A | uncovered | D: grep spawns with non-literal args and no `"--"`; probe with `-x` | high | ocx `exec`, `package exec`, `package test`, launchers forward argv that agents build | ARGS-VAL / end-of-options-and-hyphen-values |
| M111 | Are control and invisible characters rejected in argument values? | CP40, JC6 | A | uncovered | D | low | not measured | deferred |
| M112 | Does argv quoting survive Windows children and `.cmd` shims? | CF27 | A | partial: platform rules | D: wintest | medium | belongs with platform rules | deferred |
| M113 | Is glob expansion owned by the shell or the tool? | CF29 | A | uncovered | D | low | not measured | deferred |

### J. JSON names and encodings

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M114 | Is there one key case and charset per family, with an exemption for borrowed vocabularies? | JC21, JC22, JX1, JP36, CK18, CI B2 | B | partial: DATA-* (Rust), CS-JSON (consumer) | D: key regex over samples and schemas | high | ocx 1393 of 1395 snake (2 OCI keys exempted); execution-record camelCase 13; catalog.config camelCase 14; `ocx.toml` kebab 3; dotted key `os.features` | JDOC-NAME / key-and-enum-naming |
| M115 | Is there one enum value case per family? | JC23, JX2, JF14, CI B3 | B | uncovered | D | high | ocx 67 of 67 snake; grim 10 kebab and 14 lowercase; `not_found` vs `not-found` | JDOC-NAME / key-and-enum-naming |
| M116 | Is the variant discriminator always present, first, string-valued, and never inferred from shape? | JX31, JF16, JF17, JO 3, CI B27 | B | partial: UX-AGENT-07 (streams), DATA-FMT-07 (Rust) | D: grep `untagged`; schema `oneOf` branches with `const` | high | ocx `type` on 15 unions; grim `action`, `event`, and untagged unions (fetch 3 shapes, `config_report.rs:338`) | JDOC-NAME / key-and-enum-naming |
| M117 | Are collections plural arrays of objects, never parallel arrays, with maps only for dictionaries? | JC20, JX13, JF18, JP32, CI B25 | B | uncovered | D + J: "dictionary or record?" | medium | ocx 28 maps keyed by name or digest; ocx `about` parallel strings | JDOC-NAME / key-and-enum-naming |
| M118 | Are booleans named without `is_`, verbs or negatives, and replaced by enums when a third state is possible? | JX12, JF15, JP5, CI B5 | B | uncovered | D + J: third-state test | medium | grim `config_exists`, `lock_exists`, `direct`, `offline` mix styles | JDOC-NAME / key-and-enum-naming |
| M119 | Does one key name ever mean two things inside one document? | CI B26 | B | uncovered | J | medium | grim `kind` means artifact kind and registry kind in one `context` | FAM-VOC / field-and-term-glossary |
| M120 | Are timestamps RFC 3339 UTC with `Z`, one precision, an `_at` suffix, and never date-only? | JC7, JC8, JX8, JF5, JP7, CI B9 | B | uncovered | D: value regex and key suffix | high | 4 shapes: index `created` date-only 152 of 152, lore metadata `+01:00` 118 of 118, lock `Z`, ocx `version` 9-digit nanoseconds against its own whole-second type | JDOC-NAME / scalar-encoding |
| M121 | When does a timestamp need an RFC 9557 zone suffix; are leap seconds handled? | JC9, JC11, JP8 | B | uncovered | J: "instant or civil time?" | low | no future-scheduled times in the fleet | deferred |
| M122 | Are durations integers with a unit suffix, ISO 8601 strings, or `"3.5s"`? | JC10, JX9, JF7, CI B10 | B | partial: UX-AGENT-09 (`retry_after_seconds`) | D: key-suffix lint | high | ocx 1 field (`duration_ms`); grim 0; flag side has 3 grammars (M018) | JDOC-NAME / scalar-encoding |
| M123 | Does every quantity key carry its unit, and are counts named one way? | JX10, JX11, JP35 | B | uncovered | D | medium | ocx IC-08 `size` convention is repository-local | JDOC-NAME / scalar-encoding |
| M124 | Are integers that can exceed 2^53-1 strings, or bounded by `maximum`? | JC2, JX5, JF1, JP9, CI B8 | B | uncovered | D: schema `maximum`; sample scan | high | ocx 8 unbounded `uint64` and 1 bounded; grim 7 `u64` unbounded | JDOC-NAME / scalar-encoding |
| M125 | Are floats kept out of contracts, and NaN, Infinity and -0 never emitted? | JC4, JX6, JX7, JF3, JF4, JP13 | B | uncovered | D: strict parse; grep `allow_nan=False` | medium | 0 floats in ocx and grim; 0 of 20 Python emitters set `allow_nan` (measured) | JDOC-NAME / scalar-encoding |
| M126 | Are identifiers opaque strings with a stated charset and length? | JC3, JX27, JF33, JP10, SM39, CI B7 | B | partial: DATA-DIG (Rust digests) | D: `*_id` typed string | medium | ocx `identifier` typed 17 of 17, `package` plain string 10 of 14 | JDOC-NAME / scalar-encoding |
| M127 | Is binary and digest encoding fixed (`algo:hex`, base64url, `contentEncoding`)? | JC12, JX40, JF35 | B | partial: DATA-DIG-01 to 04 (Rust) | D: regex | medium | ocx 43 of 43 digests typed; grim 4 untyped spellings (names counted in M161) | JDOC-NAME / scalar-encoding |
| M128 | Are paths in JSON relative to a stated base, with one separator and a rule for non-UTF-8? | JX29, JF34, JC6, CI B20 | B | uncovered | D | medium | grim `context` emits absolute paths | JDOC-NAME / scalar-encoding |
| M129 | Are standard codes (`_code`, BCP-47, ISO 4217) used? | JX41 | B | uncovered | D | low | no fleet instance | deferred |
| M130 | Are keys and enum values never localised? | CI B24 | B | uncovered | J | low | no localisation in the fleet | deferred |
| M131 | Should linked-data (`@context`) or hypermedia links appear? | JC43, JC44 | B | uncovered | J | low | no fleet instance | deferred |

### K. Presence, document shape and determinism

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M132 | Is "no value" encoded one way (absent, null or empty), declared per tool, with a default for new tools? | JC14, JX3, JX4, JF8, JF10, JP6, CK21, CI B4 | B | partial: DATA-DET-04 (Rust: a policy must exist, none picked) | D: null scan of samples; serde attribute grep; schema `null` count | high | ocx omits 169 of 172, 0 null in schema (L03); grim null 70 of 70 with omission banned; index requires `deprecated_message: null` 152 of 152 | JDOC-SHAPE / null-absent-empty |
| M133 | Is an empty collection `[]`, never null or absent? | JF9, JX13 | B | uncovered | D | medium | both tools emit `[]`: consistent, guard only | JDOC-SHAPE / null-absent-empty |
| M134 | Does optionality survive LLM structured-output profiles (all required plus null union)? | JF10, JP19 | B | uncovered | D | medium | `grim mcp` exposes tool schemas | JSCH / generated-schemas-and-llm-subsets |
| M135 | Do config updates follow merge-patch semantics (null deletes)? | JC15, JX39 | B | uncovered | J | low | no patch-style updates in the fleet | deferred |
| M136 | Is the top-level value always an object? | JC16, JF19, CK31, CI B1 | B | partial: UX-AGENT-04, UX-AGENT-06 | D: `jq type` | high | ocx 62 of 62, grim 0 bare arrays, scripts 10 of 14 bare arrays | JDOC-SHAPE / document-envelope-and-determinism |
| M137 | What is the success envelope (flat with `schema_version` and `command`, a fixed collection key, siblings)? | JC37, JX25, CI B11, SC drift 3, SC drift 4 | B | partial: UX-AGENT-04, UX-AGENT-06 | D | high | ocx flat with `schema_version`; grim `items`; scripts 3 shapes in one file and 4 location keys (`path`, `page`, `file`, `where`) | JDOC-SHAPE / document-envelope-and-determinism |
| M138 | Which pagination fields and end signal? | JC38, JX26, CP34, CI B13 | B | partial: UX-AGENT-06 (`total`, `truncated`) | D | medium | grim `--limit` / `--offset` with `total`, `truncated`; ocx none | JDOC-SHAPE / document-envelope-and-determinism |
| M139 | Is a zero-result answer distinguishable from "not found"? | SM7 | B | uncovered | D | medium | `ocx index list nonesuch/x` exits 0 with empty tags | JDOC-SHAPE / document-envelope-and-determinism |
| M140 | Are output bytes deterministic (key order, documented array order, no hash-map order)? | JC17, JX28, JF28, JP11, SM8, CI B19 | B | partial: DATA-DET-01, DATA-DET-03 (Rust) | D: run twice and diff | high | ocx sorts and pins by test; scripts sort keys in 2 files, indent 1, 2 or none | JDOC-SHAPE / document-envelope-and-determinism |
| M141 | Pretty or compact, trailing newline, UTF-8, no BOM? | JC5, JF30, JP25, CI B19 | B | partial | D | medium | both tools pretty 2-space; scripts 3 indent styles | JDOC-SHAPE / document-envelope-and-determinism |
| M142 | Is emitted JSON I-JSON (no duplicate keys, no lone surrogates)? | JC1, JC6, JX20, JF2, JF34, JP13 | B | uncovered | D: strict parse | medium | not measured | JDOC-SHAPE / document-envelope-and-determinism |
| M143 | Is canonical JSON (JCS) used wherever bytes are hashed or signed? | JC18, JC19, JF29, JP12 | B | uncovered | D | low | OCI manifests are hashed over verbatim bytes; no JCS use | deferred |
| M144 | Can a success document carry warnings without changing exit semantics? | JF37 | B | uncovered | D | medium | ocx warnings go to stderr only | JDOC-SHAPE / document-envelope-and-determinism |
| M145 | Does a non-zero exit with a full report print exactly one document? | JO 1.3, JO 2.2, CI B28 | B | partial: UX-AGENT-03 | D | medium | ocx 18 `report_then_fail` leaves with a guard; grim 3 commands | JDOC-SHAPE / error-envelope-reconciliation |
| M146 | Are nesting depth and width bounded? | JC48, JP39 | B | uncovered | D | low | not measured | deferred |
| M147 | Is JSON safe to embed in HTML or JS (U+2028)? | JC49 | B | uncovered | D | low | website and webview only | deferred |
| M148 | Are strings compared after a declared Unicode normalisation? | JC50 | B | uncovered | J | low | not measured | deferred |
| M149 | When does a command emit JSON Lines instead of one document, with which framing and terminal record? | JC27, JC28, JX21, JF31, JF32, JP14, SM6, CI B18 | B | partial: UX-AGENT-07 | D: every line parses, no blank line, last record terminal | medium | grim NDJSON on stderr, experimental, `event` key; no product JSON Lines format exists | JDOC-SHAPE / document-envelope-and-determinism |
| M150 | Should streamed events follow CloudEvents attributes? | JC45 | B | uncovered | J | low | no fleet event bus | deferred |

### L. Error documents

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M151 | Is there one family error envelope (`code` or `kind`, `exit` or `exit_code`, `command`, `schema_version`)? | JX23, JC24, CI B12, JO class 4 | B | partial and contradicted: UX-AGENT-09 defers; CLI-04 vs SW-CLI-29 and CS-JSON-19 | D: `json_output_check.py` | high | 4 shapes; ocx `kind` x11 snake plus 581 `detail` slugs; grim `code` x11 kebab plus `reason` | JDOC-SHAPE / error-envelope-reconciliation |
| M152 | Is `retryable: false` sent or omitted? | CI 3.3 | B | covered and contradicted: UX-AGENT-09, CLI-04 | D | high | grim omits when false by design; ocx has no `retryable` and derives retry from `kind` | JDOC-SHAPE / error-envelope-reconciliation |
| M153 | Do usage errors under `--format json` emit the error document? | CI 5.2 | B | covered: UX-AGENT-03 | D | high | grim emits none (documented hole); ocx emits, except after `--json` below the root | routed: ux-agent-interfaces (reconciled in JDOC-SHAPE / error-envelope-reconciliation) |
| M154 | Does the error type align with RFC 9457 (`type` URI, `title`, `status`, `detail`)? | JC24, JC25, JC26, JP15 | B | partial | J | medium | slug model in both tools; only HTTP surfaces would need `type` URIs | JDOC-SHAPE / error-envelope-reconciliation |
| M155 | Are variable details structured fields, with the message never parsed? | JX24, JP16 | B | partial: UX-AGENT-09 (`hint`) | D | medium | ocx `context` object; grim `reason` | JDOC-SHAPE / error-envelope-reconciliation |
| M156 | Are sensitive values omitted from error and output documents? | JF36 | B | covered: UX-AGENT-14 | D | medium | | routed: ux-agent-interfaces |

### M. Versioning and evolution

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M157 | Which field name, type and position carry the shape version, per document or as a per-report map? | JX15, JF20, JP28, SM37, CI B14, JS 3b | B | partial: UX-AGENT-04 (integer `schema_version`), DATA-FMT-01 (Rust `version`) | D | high | 7 spellings (`schema_version`, `schemaVersion` string, `version`, `api`, `format_version`, `schema`, `lock_version`); 11 of 30 schemas have none; grim 0 of 31 reports | JDOC-EVO / version-marker-and-bump-policy |
| M158 | What bumps the version, and what is the consumer algorithm (reject unknown major, ignore unknown fields)? | JX15, JP29, SM37, SM38 | B | partial: UX-AGENT-04, UX-AGENT-05 | D | high | grim additive-only without a version vs ocx per-root bump with a ledger | JDOC-EVO / version-marker-and-bump-policy |
| M159 | Which JSON changes are breaking (rename, retype, new required, default-emission flip, enum add or remove, null to absent, id format)? | JC36, JX17, JF21, JP3, CK15, CK21, CI B15 | B | partial: UX-AGENT-04 (one sentence) | D: schema diff; J for behaviour | high | ocx 78 ledger breaks behind a differ; grim has no differ | JDOC-EVO / version-marker-and-bump-policy |
| M160 | Do readers treat unknown members by document class (strict for human-written config, tolerant for tool output and fleet-read wire files)? | JC13, JX18, JX19, JF11, JF12, JP1, JP2, JP37, CI B17 | B | partial: DATA-FMT-04 (Rust, per type) | D: grep `deny_unknown_fields`, `extra="forbid"`; fixture with an added field | high | ocx tolerant by design for fleet-read files, strict for project and lock; grim strict at 66 sites including the lock; index writer-strict, reader-tolerant | JDOC-EVO / reader-strictness-and-open-enums |
| M161 | Are output enums declared open, with a consumer fallback and an extensibility marker? | JC23, JX14, JF13, JP4, CK17, SM38, CI B6 | B | partial: CS-JSON-05 (consumer) | D | high | ocx `x-ocx-enum` plus an unknown arm on 15 unions with conformance cases; grim enums have no catch-all | JDOC-EVO / reader-strictness-and-open-enums |
| M162 | How are deprecated fields marked, replaced and removed? | JX36 | B | uncovered | D | medium | no fleet instance | JDOC-EVO / version-marker-and-bump-policy |
| M163 | Is an experimental subtree marked inside a document? | JX37 | B | uncovered | D | low | grim NDJSON is experimental by prose only | JDOC-EVO / version-marker-and-bump-policy |
| M164 | Do readers reject duplicate keys? | JX20, JF2 | B | uncovered | D: `{"a":1,"a":2}` fixture | medium | not measured | JDOC-EVO / reader-strictness-and-open-enums |
| M165 | Do readers pass JSONTestSuite and bound depth? | JF40 | B | uncovered | D | low | not measured | deferred |
| M166 | Is JSONC or JSON5 used, and is it declared by extension? | JC41, JF41, JP30, CI B21 | B | uncovered | D | low | 0 product JSONC; all product JSON is strict | deferred |
| M167 | Are field behaviours (read-only, output-only, immutable) annotated? | JX38, JP33 | B | uncovered | D | low | lock files are tool-written | deferred |
| M168 | Is external JSON parsed once at the boundary into a typed value? | JP38 | B | uncovered | D | low | owned by language rule sets | deferred |
| M169 | Are serde_json features (`arbitrary_precision`, `preserve_order`) pinned deliberately? | JF42 | B | uncovered | D | low | not measured | deferred |

### N. JSON Schema authoring

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M170 | Is the dialect pinned (2020-12) and `$schema` always present? | JC29, JX33, JF23, JP17 | B | uncovered | D | medium | 30 of 30 schemas use 2020-12: regression guard | JSCH / dialect-identity-and-closure |
| M171 | Is `$id` absolute, with the version in the URL? | JC29, CI B16, JS 3a | B | uncovered | D | high | 5 `$id` styles, 12 unversioned, 2 absent, one unpinned CDN path | JSCH / dialect-identity-and-closure |
| M172 | Is closure expressed without the `additionalProperties` plus `allOf` trap? | JC31, JF25, SM31, CK16 | B | uncovered | D | medium | grim 79% closed objects, its hook schema 22 of 23 open | JSCH / dialect-identity-and-closure |
| M173 | Is `format` treated as an annotation or an assertion, and are unregistered formats avoided? | JC30, JF24, JP40, JS smell 10 | B | uncovered | D | medium | 69 `uintN` formats in ocx reports that validators ignore | JSCH / dialect-identity-and-closure |
| M174 | Are `pattern`s anchored and in a portable regex subset? | JC33 | B | uncovered | D | low | not measured | JSCH / dialect-identity-and-closure |
| M175 | May an integer field hold `1.0`? | JC32 | B | uncovered | D | low | no floats emitted | deferred |
| M176 | Are custom keywords `x-` prefixed? | JP18, JS aggregates | B | uncovered | D | medium | ocx `x-ocx-*` complies; schemars extra keys are the risk | JSCH / dialect-identity-and-closure |
| M177 | Do schemas meet description and example minimums, with examples validated? | JC34, JX35, JS smells 7 and 12 | B | uncovered | D | medium | 74% description coverage; 5 handwritten schemas under 60%; 7 examples in 30 files | JSCH / generated-schemas-and-llm-subsets |
| M178 | Is enum hygiene linted (no duplicates, typed, single value as `const`)? | JX34 | B | uncovered | D: Spectral, sourcemeta rules | low | not measured | JSCH / dialect-identity-and-closure |
| M179 | Are schemas generated from types, regenerated and diffed, with the generator mode right for output? | JP26, JP27, JS 6 | B | uncovered | D | high | ocx and grim generate with schemars and goldens; 4 handwritten schemas have no test; 164 and 105 `null` unions in schemas for TOML | JSCH / generated-schemas-and-llm-subsets |
| M180 | Are machine-generated documents marked in the schema? | JS pattern 10 | B | uncovered | D | low | ocx project-lock and execution-record carry `$comment` | JSCH / generated-schemas-and-llm-subsets |
| M181 | Do schemas consumed by LLMs fit a portable subset (MCP `outputSchema`, OpenAI and Anthropic structured outputs)? | JF27, JP19, JP20, JP21, JP22, JP23 | B | partial: UX-AGENT-20 (MCP input schemas) | D: schema walker | medium | the two vendor subsets are incompatible in both directions | JSCH / generated-schemas-and-llm-subsets |
| M182 | Is every schema kind the CLI serves published at its `$id`? | JC35, JS smell 9 | B | uncovered | D | medium | grim `hook` has no published URL; stale local artifacts carry wrong `$id`s | JSCH / dialect-identity-and-closure |
| M183 | Does a config file's `$schema` key load in strict readers? | JC42, SM30 | S | uncovered | D: probe | medium | grim readers deny unknown fields; not measured | JSCH / dialect-identity-and-closure |
| M184 | Should another schema language (CDDL, JTD) be used? | JC46 | B | uncovered | J | low | the fleet is on JSON Schema | deferred |
| M185 | Are error locations JSON Pointers? | JC39 | B | uncovered | D | low | no fleet instance | deferred |
| M186 | Should a JSONPath dialect be exposed? | JC40 | B | uncovered | D | low | decided against in M090's dive | deferred |
| M187 | Are HTTP media types declared? | JC47 | B | uncovered | D | low | indexer API only | deferred |

### O. Deterministic checking machinery

| ID | Candidate | Sources | Dom | Coverage | Check | Pri | Why (fleet) | Disposition |
|---|---|---|---|---|---|---|---|---|
| M188 | Does every JSON-emitting command's sample, including empty and error paths, validate against its schema in CI? | CK14, JX35, JF22 | B | partial: `json_output_check.py` (envelope only) | D | high | ocx 25 captured and 9 synthetic conformance cases; grim example tests only | FAM-GATE / json-sample-and-instance-gates |
| M189 | What can a schema-less sample linter decide (key case, null, timestamps, 2^53, top-level object)? | CI B feasibility column | B | uncovered | D | high | grim and the scripts have no report schemas | FAM-GATE / json-sample-and-instance-gates |
| M190 | Must invalid fixtures fail for a recorded reason? | JS pattern 6 | B | uncovered | D | medium | index `expected-reasons.txt` pattern | FAM-GATE / json-sample-and-instance-gates |
| M191 | Is there a CLI surface snapshot differ with rule IDs and ERR, WARN and INFO severities? | CK6, CK7, CK27, CK33, CX32 | A | uncovered | D | high | only ocx has baseline, ledger and 74 corpus cases | FAM-GATE / compat-differs |
| M192 | Is there a direction-aware schema compatibility differ? | CK15, CK16, JX17, JF21 | B | uncovered | D | high | ocx `compat_gate.rs`; others none | FAM-GATE / compat-differs |
| M193 | Do lints have tiers and an exemption file that cites a decision and fails when stale? | CK25, CK26, OA pattern 2 | F | uncovered | D | high | ocx `exemptions.toml` (12 entries, stale entries fail); the catalog has no exemption path for UX-CLI-08 and UX-CLI-12 | FAM-GATE / surface-extraction-and-lint |
| M194 | Does each check state its known blind spots? | CK26 | F | uncovered | J | low | | FAM-GATE / compat-differs |
| M195 | Does a breaking-change report require a witness replay? | CK27 | F | uncovered | D | medium | | FAM-GATE / compat-differs |
| M196 | Are doc generators deterministic (no timestamps)? | CK35 | A | uncovered | D | low | | deferred |
| M197 | Are probe toolchains pinned (rustdoc JSON nightly)? | CK32 | F | uncovered | D | low | | deferred |
| M198 | Can an agent pre-check a command line against a machine-readable surface? | CF23, CF24 | A | partial | D | medium | supports M062 | FAM-GATE / surface-extraction-and-lint |
| M199 | Do the catalog's own JSON-emitting scripts follow the catalog's envelope? | SC drift 3, CI 5.3 | F | contradicted: UX-AGENT-04 | D | high | 0 of 14 emit `schema_version`; 10 print a bare array | JDOC-SHAPE / document-envelope-and-determinism |
| M200 | Do argparse scripts pin interpreter-dependent defaults (`suggest_on_error`, help colour)? | CR8, CR9, CR40 | A | uncovered | D: grep | medium | 60 argparse scripts | ARGS-VAL / end-of-options-and-hyphen-values |
| M201 | Are Node `parseArgs` and commander defaults guarded? | CR39 | A | uncovered | D | low | indexer uses commander 15 | deferred |
| M202 | Does the indexbot `$GITHUB_OUTPUT` result-line channel count as machine output? | SC indexbot | S | uncovered | J | low | a third machine-output style | SEAM / output-selection-and-json-input |
| M203 | Do the 11 hand-parsed `sys.argv` scripts follow the family grammar? | SC method | A | uncovered | D | low | 8 of them lack `--self-test` | deferred |
| M204 | Does a parser self-check run in tests for every CLI crate and script? | CX4, CX5, CK23 | A | uncovered | D | medium | duplicate of M024 at family scope | FAM-GATE / surface-extraction-and-lint |

## Selected for this wave

Selection order: uncovered ground first, then measured drift in this fleet, then "agents demonstrably get it wrong" (copying flags across tools, optional values that swallow an operand, `--x=false`, adding `skip_serializing_if` to grim or a `null` to ocx), then "a script could check it". Ten topics are selected with 24 dives: three argument topics, four JSON topics, one seam topic and two family-wide topics (vocabulary, deterministic checks).

Boundaries between topics, so no question is answered twice:

| Shared question | Owner | Others |
|---|---|---|
| Duration grammar | ARGS-VAL / typed-values-and-lists for flags | JDOC-NAME / scalar-encoding for JSON fields, cross-referencing the flag decision |
| Case, charset and suffix grammar of names | JDOC-NAME / key-and-enum-naming | FAM-VOC / field-and-term-glossary chooses which word names which concept |
| Flag names and meanings | FAM-VOC / flag-and-short-letter-registry | ARGS-VAL owns value grammar; ARGS-CMD owns verbs |
| What counts as breaking | ARGS-EVO (argument surface), JDOC-EVO (JSON) | FAM-GATE / compat-differs implements both tables |
| Reader strictness | JDOC-EVO / reader-strictness-and-open-enums decides policy per document class | JSCH / dialect-identity-and-closure decides how a schema expresses it |
| Instance validation in CI | FAM-GATE / json-sample-and-instance-gates | JSCH decides what a good schema is |
| Error document | JDOC-SHAPE / error-envelope-reconciliation | proposes edits to ux-agent-interfaces and the language sets; does not restate them |

Shared probes, so no measurement runs twice:

| Probe | Owning dive |
|---|---|
| Normalised surface dumps of ocx 0.7 (from `cli.json`), grim 0.17, ocx-mirror, indexer and the argparse scripts | FAM-VOC / flag-and-short-letter-registry builds the cross-tool table; FAM-GATE / surface-extraction-and-lint compares extraction methods on the same tools |
| Switch-with-value and pair-order probes | ARGS-VAL / booleans-and-negation |
| Boolean env-value matrix | SEAM / name-mapping-and-env-values |
| Live error documents of both tools | JDOC-SHAPE / error-envelope-reconciliation |
| Rerun byte comparison of read-only JSON commands | JDOC-SHAPE / document-envelope-and-determinism |
| Unknown-key, added-field and duplicate-key fixtures against config and lock readers | JDOC-EVO / reader-strictness-and-open-enums |
| `$schema` key in a config file | JSCH / dialect-identity-and-closure |
| Prototype sample linter over live output and script output | FAM-GATE / json-sample-and-instance-gates |

Hard limits for every dive, on top of the output contract:

- Fetch primary sources; never write from search snippets. Mark a claim UNVERIFIED when the primary page could not be read.
- Never build, rebuild, commit or write inside a fleet repository. Use the existing binaries (`ocx-sh/ocx/target/debug/ocx` 0.7.0, `grimoire-rs/grimoire/target/release/grim` 0.17.1-dev, the installed `ocx` 0.6.8 and `grim` 0.16.0), run them in a scratch directory with `HOME` and `OCX_HOME` pointed at it, and name the version of every binary you probe.
- Every measurement carries its command inline. Run `grep` loops under `bash`.
- Date every version-specific fact (parser versions, Python 3.14 and 3.15 defaults, JSON Schema status, vendor structured-output limits) with the date read.
- Every normative candidate names its verification: a probe, a lint over a surface dump or JSON sample, a grep, or a named reading heuristic. A candidate with none is commentary.

### 1. ARGS-VAL: cliarg-value-grammar

**Question:** What value grammar must every flag follow (switches and negation, optional, list, map, numeric and enum values, `--` and `-`), and which parser settings in clap, argparse and commander enforce it by construction?

Why now: rows M001 to M019, M110 and M200. Uncovered by the catalog; grim has 3 optional-value flags that can swallow an operand, the fleet has 3 list grammars per tool, and 0 of 60 argparse scripts disable prefix abbreviation.

#### cliarg-value-grammar / booleans-and-negation

Investigate how a switch is spelled, negated and given a third state, so an agent can turn any default off without guessing.
Primary sources to fetch:
- POSIX.1-2024 XBD chapter 12 and the GNU Coding Standards option table (the `no-` prefix);
- clap 4 docs for `ArgAction::SetTrue` and `overrides_with`, clap issue #1649 ("flags do not take value"), and the clap 4.5.30 changelog entry allowing `num_args(0..=1)` with `SetTrue`;
- argparse `BooleanOptionalAction` (3.9, single-dash in 3.15), Click options (`--x/--no-x`) and the Click 8.2 to 8.4 `flag_value` rework, commander negatable options, swift-argument-parser `.prefixedNo` and `.prefixedEnableDisable`;
- PowerShell strongly-encouraged guidelines (switch, nullable bool for tri-state), the cobra flags how-to ("name booleans positively"), uv issue #3000.
Measure, do not cite:
- from `ocx-sh/ocx/crates/ocx_schema/tests/golden/cli.json`, list every `--no-X` and classify it as pair or orphan (the audit counts 46 pairs and 12 orphans);
- in grim source (`src/cli/options.rs`, `src/command/config.rs`, `src/command/rate.rs`) list the three negation styles and the `--insecure` asymmetry between `config registry add` and `set`;
- count `store_true` and any negation in the 60 argparse scripts and in indexbot (`--no-arm` with `--arm-only`);
- probe `--force=true`, `--force false`, `--x --no-x` and `--no-x --x` on ocx 0.7, grim 0.17 and two check scripts, and record exit code and effect.
The deliverable must decide:
- the one negation spelling, and when an orphan `--no-X` is allowed;
- whether a switch may ever take a value, and the exit code when given one;
- last-wins between pair members;
- the tri-state pattern for update and set commands, and when one mode enum replaces two booleans (the "third-state test");
- how help states which side is the default.
Out of scope: env-var boolean parsing (SEAM / name-mapping-and-env-values) and flag names (FAM-VOC).

#### cliarg-value-grammar / typed-values-and-lists

Investigate how a flag carries a non-boolean value: optional values, lists, maps, repeated scalars, enums, and numbers with units.
Primary sources to fetch:
- POSIX guidelines 7, 8 and 11 (option-arguments not optional; comma lists; repeated options in order) and glibc getopt `::`;
- clap docs for `num_args`, `require_equals`, `default_missing_value`, `value_delimiter`, `ArgAction::Append`, `ignore_case`, `value_parser!`;
- argparse `nargs`, `choices`, `type`; gcloud `topic/escaping` (split on the first `=`, `^DELIM^`); oclif flags (`delimiter`, `multipleNonGreedy`);
- Azure CLI `doc/command_guidelines.md` (no units in argument names) and the salesforce `eslint-plugin-sf-plugin` rules `no-time-flags` and `flag-min-max-default`;
- the duration grammars of Rust `humantime` and Go `time.ParseDuration`.
Measure, do not cite:
- grim's 3 optional-value flags (`export plugin --project`, `release --compression`, `publish --compression`) have `num_args = 0..=1` and no `require_equals`: probe `grim export plugin --project somepath` and similar, and report whether an operand is swallowed; confirm ocx 7 of 7 set `require_equals`;
- tabulate list grammars per tool (ocx 14 comma+repeat, 27 repeat-only, 1 comma-string `--keywords`; grim 3 conventions including deliberate no-comma globs; ocx-mirror `--version a,b` beside repeated `--version`; scripts repeat 34, comma 6 to 8, nargs 7);
- list every duration, size and count flag across ocx, grim, ocx-mirror and the scripts with its accepted grammar (`--pause`, `--expires-in-days`, `OCX_UPDATE_CHECK_INTERVAL`, `--timeout`, `--budget-ms`, `--jobs`, `--threads`).
The deliverable must decide:
- the optional-value rule (attach with `=` only, or ban), with the clap and argparse settings that enforce it;
- one list grammar for the family, and when comma splitting is forbidden;
- the map-value split rule and the repeated-scalar rule;
- enum listing and case sensitivity;
- one duration and size grammar for flags, and whether the unit lives in the name or the value. JDOC-NAME / scalar-encoding reconciles JSON fields to this decision, so state it as a standalone row.
Out of scope: `--` and `-` (sibling dive).

#### cliarg-value-grammar / end-of-options-and-hyphen-values

Investigate the parser boundary: `--`, `-`, hyphen-leading values, prefix abbreviation, and argument injection when a tool forwards argv to a child.
Primary sources to fetch:
- POSIX guidelines 10 and 13; git `gitcli` (`--end-of-options`); nullprogram "Conventions for Command Line Options" (2020-08-01);
- CWE-88; the Sonar write-up of VS Code CVE-2022-30129; the git 2.14.1 security release (CVE-2017-1000117); npm `run-script` on `--`;
- clap `allow_hyphen_values`, `allow_negative_numbers`, `last`, `trailing_var_arg`, `value_terminator`, `infer_long_args`, `infer_subcommands`;
- argparse `allow_abbrev`, the 3.14 negative-number change, the 3.15 `REMAINDER` and `suggest_on_error` changes; Click "Why Click" on abbreviation.
Measure, do not cite:
- 0 of 60 argparse scripts set `allow_abbrev=False` (`git grep -l 'allow_abbrev *= *False' -- '*.py'`): probe two scripts with a unique prefix of a long flag and record acceptance;
- list ocx's 20 `allow_hyphen_values` and 23 terminator sites per command; probe `ocx exec -- tool --format json`, `ocx package exec <pkg> -- -x`, and the same without `--`;
- list which ocx and grim commands spawn children with caller-supplied values (`exec`, `package exec`, `package test`, `patch test`, launchers), and whether a leading-`-` value can reach a child's option parser.
The deliverable must decide:
- `--` on every command, and how passthrough commands document it;
- what `-` means and where it must be documented;
- the per-argument hyphen-value policy;
- abbreviation off, with the exact argparse, clap and commander settings and a grep that finds a parser without them;
- the spawn rule (separator, reject a leading `-`, or allowlist) with its static grep;
- interpreter and framework versions that change parsing, as dated facts.
Out of scope: secrets on argv (rust-quality-reference CLI-11 and the language sets).

### 2. ARGS-CMD: cliarg-command-shape

**Question:** When is an input a positional operand and when a flag, and how are commands named, ordered and nested so an agent can predict the call shape of a command it has never seen?

Why now: rows M020 to M032. The package target in ocx has 6 spellings and is a required flag in 3 commands; `update` has 4 meanings; UX-CLI-07 forbids synonyms but ships no verb registry.

#### cliarg-command-shape / operands-versus-flags

Investigate the boundary between operands and flags, and when a required flag is acceptable.
Primary sources to fetch:
- clig.dev (arguments and flags), the Heroku CLI style guide, "12 Factor CLI Apps" (jdxcode; the charlesreid1 mirror), the Fuchsia CLI rubric, the GNU CLI standards (`-o` for output);
- Simon Willison "Things I've learned about building CLI tools in Python" (2023), the Alpic 2026 agent-CLI write-up (named parameters only);
- Azure CLI command guidelines (one argument per concept), cobra flag groups and `Args` validators, clap `ArgGroup`, `conflicts_with` and `requires`, kubectl conventions.
Measure, do not cite:
- from ocx `cli.json`, list every command whose target package is a flag or an operand (`--identifier` on 6 commands and required on 3; operand `IDENTIFIER` 5, `PACKAGE` 3, `PACKAGES` 14, `SOURCE` 1);
- grim artifact kind as an operand (`remove`, `uninstall`, `why`) vs `-k/--kind` (`add`, `install`, `search`) vs `--kind` (`build`, `release`, `schema`);
- ocx-mirror `--spec` flag on 10 commands vs operand on 6; indexer `[root]` on 9 commands vs `--root` on `validate`;
- required-flag counts (ocx 12, ocx-mirror 6 including a required boolean, indexbot 7, scripts 12) and declared vs hand-coded flag constraints (ocx-mirror `sbom.rs:57-77` is the only declared site found).
The deliverable must decide:
- the operand rule (the subject only, one kind, obvious order) and the wording of the "named-role test" heuristic;
- when a required flag is acceptable;
- that a concept is an operand everywhere or a flag everywhere within a tool, with sibling-consistent names and plurality;
- declared flag constraints, with an error naming both flags.
Give the surface-dump query that detects each violation.
Out of scope: verb choice (sibling dive) and flag spellings (FAM-VOC).

#### cliarg-command-shape / command-taxonomy-and-verbs

Investigate how command trees are named so a verb means one thing across groups and across tools. Build on UX-CLI-07, 09, 10 and 11; do not restate them.
Primary sources to fetch:
- PowerShell approved verbs (updated 2026-03-31, `Get-Verb`, the "synonyms to avoid" column);
- Azure CLI command guidelines (create, update, set, show, list, delete semantics), kubectl conventions, the Fuchsia CLI rubric (noun-noun-verb), the Heroku style guide (`*:list` ban), the Nix 2.25 CLI guideline;
- the Docker 1.13 management-command restructure and the git 2.23 `switch`/`restore` split (the cost of late renaming); cargo issue #13629 (aliases shadowing external subcommands); kubectl plugins (built-ins win).
Measure, do not cite:
- the leaf-verb inventory across ocx (77 leaves; `update` x4 meanings; 16 of 53 leaf names reused; `patch publish` beside 4 `push`; 7 project and package twins), grim (7 removal verbs, 7 read verbs, `export plugin` verb-first), ocx-mirror, indexer (12 commands) and indexbot (14);
- cross-tool pairs (grim `describe` vs ocx `inspect`, `completions` vs `shell completion`, grim `update` vs ocx `update` and `upgrade`);
- ocx's external-subcommand catch-all (`crates/ocx_cli/src/command.rs:500`) on `ocx run` and on a typo.
The deliverable must decide:
- the family verb registry as a shippable table (verb, meaning, inverse, forbidden synonyms);
- noun-verb order and maximum depth;
- the alias policy and the external-subcommand rule;
- how twin commands across tiers must differ.
Mark which entries a leaf-name check decides and which need the verb-semantics heuristic.
Out of scope: help layout and typo text (ux-cli).

### 3. ARGS-EVO: cliarg-surface-evolution

**Question:** What counts as a breaking change to a command-line surface (commands, flags, operands, env vars, defaults), and how does a tool rename or retire a spelling without breaking scripts and agents?

Why now: rows M053 to M058. ocx removed 3 commands and 25 flags in 3 weeks by hard break with no deprecation in flight; grim has 4 deprecation mechanisms and none warns and proceeds.

#### cliarg-surface-evolution / deprecation-and-retirement

Investigate the mechanics of renaming and retiring a flag, command or env var.
Primary sources to fetch:
- the Kubernetes deprecation policy (rules 5a to 5c and 6 for CLI elements);
- cobra `MarkDeprecated` and `MarkHidden`, argparse `deprecated=` (3.13), Click 8.2 `deprecated`, oclif `deprecateAliases`, Azure CLI `deprecate_info` (redirect, hide, expiration);
- cargo issue #13629 (warnings invisible in CI), Ed Page "A vision for Cargo" (2026-08), the uv CLI reference "(Deprecated: use X)" markers, the AWS CLI v2 migration page.
Measure, do not cite:
- ocx: diff `crates/ocx_schema/contract/baseline/cli.json` (2026-11-18) against the golden (2026-12-09) and list removed commands and flags; count `[[break]]` entries in `contract/ledger.toml`; confirm `RenamedFlag` and `RenamedCommand` (specified in `AGENTS.md:25`) have no definition; probe the retired `OCX_LOG` (exit 78);
- grim: probe each of the 4 mechanisms on 0.17 (`publish --tag` hidden and erroring, `config registry add --url` hidden and working, `--trust-hooks` visible and working, `hook allow` hidden and erroring with exit 64).
The deliverable must decide:
- the one deprecation mechanism (a hidden alias that works, one stderr `warning:` naming the replacement and the removal version, never on stdout);
- the minimum window, and the exit code and message for a retired spelling, the same across tools;
- the name of a warnings-as-errors switch;
- whether a hard break plus ledger is acceptable before 1.0, and on what condition.
Give probe-based verifications.
Out of scope: snapshot and diff machinery (FAM-GATE / compat-differs) and JSON field deprecation (JDOC-EVO).

#### cliarg-surface-evolution / breaking-change-policy-and-stability-tiers

Investigate which surface changes break callers, how unstable surface is marked, and how guidance names versions.
Primary sources to fetch:
- AIP-180 and AIP-181; the AWS CLI v2 migration changes page as the empirical catalogue (pager default, base64, timestamps, removed hidden aliases, exit codes 252 to 254);
- cargo `-Z unstable-options` and the `[unstable]` config asymmetry; kubectl `alpha` commands; the Heroku "no output change after GA" rule; semver 2.0.0; clig.dev "future-proofing"; Hyrum's law.
Measure, do not cite:
- ocx 0.6.8 installed vs 0.7.0 golden (+10 commands, 345 to 437 flags) and the change kinds recorded in `contract/ledger.toml`;
- grim 0.16.0 installed vs 0.17.1 (`hook allow` to `consent allow`; docs teach the newer spelling);
- grim `--progress json`, marked experimental through 1.0 with no gate.
The deliverable must decide:
- a closed classification table for argument-surface changes (change kind, breaking, additive or needs-review, semver level), including default changes, a new required flag or operand, enum value removal, exit-code change, env var rename and help-text change;
- how experimental surface is marked and gated;
- how a rule or skill cites a tool version so guidance does not drift with installed binaries.
FAM-GATE / compat-differs implements your table; make every row decidable from two surface dumps or say why not.

### 4. JDOC-NAME: jsonspec-naming-and-encoding

**Question:** How are JSON keys, enum values and scalar values (time, duration, quantities, big integers, identifiers, digests, paths) spelled, so every document in a tool family reads the same way to an agent?

Why now: rows M114 to M128. Enum case is snake in ocx and kebab in grim; timestamps come in 4 shapes; 15 unbounded 64-bit fields across the two tools; no catalog rule decides any field-level question.

#### jsonspec-naming-and-encoding / key-and-enum-naming

Investigate the grammar of names: key case and charset, enum value case, discriminator keys, collections and booleans.
Primary sources to fetch:
- the Google JSON Style Guide (`jsoncguide.html`), AIP-140 and AIP-144, the Zalando RESTful API guidelines rules #118 and #240, the Azure API guidelines (vNext), the Kubernetes API conventions;
- RFC 9457 extension-member naming, JSON:API 1.1 member names, RFC 6901 (keys holding `/` and `~`), buf lint naming rules, the protobuf JSON mapping;
- serde `rename_all` and schemars output for enums.
Measure, do not cite:
- a key-case census per document family: ocx reports (1393 of 1395 snake, 2 OCI keys exempted by ledger), ocx execution-record (camelCase, by design for ECS and OTel), `ocx.toml` (kebab) vs `config.toml` (snake), catalog.config (camelCase), grim reports (snake), index and lore metadata;
- enum value case (ocx 67 of 67 snake; grim 10 kebab and 14 lowercase, with the reason at `artifact_status.rs:18-25`);
- discriminator keys (ocx `type` on 15 unions; grim `action`, `event` and the untagged unions);
- dotted keys (`os.features`), parallel arrays (ocx `about`), boolean names in grim `context`.
The deliverable must decide:
- the key case and charset regex, and the exemption rule for borrowed vocabularies;
- the enum value case, and whether it must differ from the key case;
- discriminator rules (always present, first, never untagged);
- plural collection names, arrays of objects vs maps, boolean naming, and the "third-state test" for booleans that should be enums.
For each, give the sample or schema regex that decides it, and say what a tool with a different documented convention (grim kebab enums) must do: migrate, or declare and exempt.
Out of scope: which word names which concept (FAM-VOC / field-and-term-glossary).

#### jsonspec-naming-and-encoding / scalar-encoding

Investigate how scalar values are encoded: time, duration, quantities, large integers, floats, identifiers, digests and paths.
Primary sources to fetch:
- RFC 8259 section 6, RFC 7493 (I-JSON) sections 2.2, 4.3 and 4.4, RFC 3339, RFC 9557 (which redefines `Z`);
- AIP-141 and AIP-142, the Kubernetes API conventions (units in names, no floats, large integers as strings), the protobuf JSON mapping (int64 as string, Duration `"3.5s"`, NaN as strings), Zalando rules #127, #169 and #235, SARIF 2.1.0 timestamp rules;
- MDN `Number.MAX_SAFE_INTEGER`, serde_json `Number` and `arbitrary_precision`, Python `json.dumps(allow_nan=...)`, jq 1.7 number handling.
Measure, do not cite:
- timestamp shapes (index `created` date-only 152 of 152; lore metadata `+01:00` 118 of 118; lock `generated_at` with `Z`; ocx `version` 9-digit nanoseconds against its own whole-second type in `crates/ocx_util/src/time.rs:10-14`);
- integers at risk above 2^53 (ocx 8 unbounded `uint64`, 1 bounded `ByteSize`; grim 7 `u64`); floats (0 in both); `allow_nan` in the 20 Python JSON emitters (0);
- identifier typing (ocx `identifier` typed 17 of 17, `package` plain string 10 of 14); digest formats (ocx 43 typed, grim 4 untyped spellings); paths (grim `context` absolute paths).
The deliverable must decide:
- one timestamp format (precision, `Z`, the `_at` suffix);
- one duration encoding, reconciled with the flag duration grammar from ARGS-VAL / typed-values-and-lists, and the unit-suffix list;
- the 2^53 rule (string, or a bounded `maximum`) and the float and NaN policy;
- identifier, digest and binary encodings, and path encoding (base, separator, non-UTF-8).
Each with a regex or schema check.
Out of scope: the names for these concepts (FAM-VOC).

### 5. JDOC-SHAPE: jsonspec-presence-and-document-shape

**Question:** What do a success document, an error document and an empty result look like across a tool family, when is a field null versus absent versus empty, and what makes the bytes deterministic?

Why now: rows M093, M097, M099, M132, M133, M136 to M145, M149, M151 to M155 and M199. The null policy forks between ocx and grim; the error envelope exists in 4 shapes, and the catalog contradicts itself; the catalog's own 14 JSON-emitting scripts fail UX-AGENT-04.

#### jsonspec-presence-and-document-shape / null-absent-empty

Investigate how "no value" is encoded, and how a portable rule can speak to two tools with opposite documented policies.
Primary sources to fetch:
- RFC 7396 (null deletes), the CloudEvents JSON format (null equals absent), JSON:API PATCH semantics, RFC 9535 (Nothing vs null);
- the Azure API guidelines (never send null), Zalando rules #122 to #124, Kubernetes `+optional` and `+nullable`, AIP-149 (presence) and AIP-180 (flipping emission of a default-valued field is breaking);
- Go `encoding/json` v1 vs v2 (nil slice), serde `skip_serializing_if`, schemars `Option<T>` mapping, pydantic `exclude_none`, the OpenAI and Anthropic structured-output optionality rules.
Measure, do not cite:
- ocx: 169 of 172 `Option` fields omitted, 0 `null` in `reports.json` (lint L03);
- grim: 70 of 70 explicit `null` with `skip_serializing_if` banned in `src/api/`; read the reasons at `install_report.rs:33`, `context_report.rs:454` and `docs/src/content/docs/json-interface.md:1311-1335`; the omit-when-absent extras on grim's error document;
- index root files requiring `deprecated_message: null` (152 of 152); empty-collection output in both tools.
The deliverable must decide:
- the default policy for a new tool;
- the rule that an existing tool declares its policy in one place and a check enforces it (give the grep for each form);
- the meaning of null, absent, `[]` and `""`;
- whether optional means "the key may vanish" or "required but nullable", and how that maps to schemas for LLM structured outputs.
State exactly what a portable rule tells an agent editing grim and an agent editing ocx.
Out of scope: version fields (JDOC-EVO) and schema keywords (JSCH).

#### jsonspec-presence-and-document-shape / document-envelope-and-determinism

Investigate the success document's shape, empty and paged results, streams, and byte determinism. Build on UX-AGENT-03, 04, 06 and 07; do not restate them.
Primary sources to fetch:
- RFC 7493 section 4.1 (top-level object), the Google JSON Style Guide (`data`, `items`, property order), the Azure guidelines (`value`, `nextLink`), AIP-158 (pagination), Kubernetes list kinds, JSON:API (`data` and `errors` exclusive);
- the cargo external-tools page (`--message-format=json`, stdout contamination, `build-finished`), the Terraform machine-readable UI page, jsonlines.org, the ndjson spec, RFC 7464;
- SARIF 2.1.0 (deterministic URIs) and RFC 8785 only where bytes are hashed.
Measure, do not cite:
- top-level type and collection key across ocx (62 roots, `items` on 18), grim (11 `items` commands; fetch with 3 untagged shapes) and the 14 `--format json` scripts (10 bare arrays; location key `path`, `page`, `file` or `where`; indent 1, 2 or none; `sort_keys` in 2 files);
- run each read-only ocx and grim JSON command twice and byte-compare;
- check passthrough commands (`ocx exec`, `ocx package test`) for child output on stdout under `--format json`;
- compare the dry-run and real document shapes of one ocx command that has `--dry-run`.
The deliverable must decide:
- the success envelope (flat with `schema_version`, and which of `command`, `items`, `warnings` are required);
- the collection key, pagination fields and end signal, and the zero-result shape;
- the finding-record shape for check scripts (location key, `rule`, `severity`), which the catalog's own scripts then adopt;
- pretty or compact output, trailing newline, ordering rule and the rerun check;
- when JSON Lines replaces one document, and its terminal record;
- the dry-run document shape.
Out of scope: the error document (sibling dive).

#### jsonspec-presence-and-document-shape / error-envelope-reconciliation

Investigate the catalog's contradiction and the fleet's two error documents, and produce one family error shape.
Primary sources to fetch:
- RFC 9457 (`type`, `title`, `status`, `detail`, `instance`, extension members), AIP-193 (ErrorInfo `reason`, metadata keys never removed), the Azure error shape, JSON:API errors;
- the shipped catalog: `skills/ux-agent-interfaces/references/machine-output.md` (UX-AGENT-03, 09, 10), `skills/rust-quality-reference/cli-contract.md` (CLI-04), `skills/swift-quality-reference/cli-contract.md` (SW-CLI-29), `skills/csharp-quality-reference/json.md` (CS-JSON-19 to 21), and `skills/ux-agent-interfaces/checks/json_output_check.py --rust-cli04`.
Measure, do not cite:
- live ocx error documents (`{schema_version, command, exit_code, error{kind, detail, message, context}}`, 11 `kind` values, 581 `detail` slugs, clap parse errors as JSON) and live grim (`{error{code, exit, message, reason?, retryable?, forceable?, hint?}}`, 11 kebab codes, clap parse errors not as JSON);
- `retryable` omit-when-false in grim (`src/main.rs:267-336`) against UX-AGENT-09 ("sent as false too");
- the report-then-fail guards (ocx 18 leaves, grim 3 commands) and the UX-AGENT-08 ID gap.
The deliverable must decide:
- one family envelope with field names and class-slug case;
- which of `retryable`, `forceable`, `hint` and `reason` exist, and whether `false` is sent;
- `exit` vs `exit_code`, and whether `schema_version` and `command` are required on errors;
- the mapping to RFC 9457 `type` for HTTP surfaces;
- the migration path for each tool;
- the exact edits UX-AGENT-09, CLI-04, SW-CLI-29 and CS-JSON-19 need so the catalog stops contradicting itself, and what to do with UX-AGENT-08.
The deliverable proposes edits to those owners; it does not restate their other rows.

### 6. JDOC-EVO: jsonspec-versioning-and-evolution

**Question:** How does a JSON document declare its shape version, which changes force a bump, and how do readers treat unknown fields and unknown enum values so that additive change stays additive?

Why now: rows M073, M074, M095, M096 and M157 to M164. Seven spellings of the version field; grim's whole report surface is unversioned by doctrine; ocx and grim apply opposite unknown-field policies to similar files.

#### jsonspec-versioning-and-evolution / version-marker-and-bump-policy

Investigate how documents carry and bump a shape version.
Primary sources to fetch:
- the Terraform JSON output format page (`format_version`, consumer rule), `cargo metadata` (`--format-version` and `version`), the pip installation report (`version: "1"`);
- Stripe "APIs as infrastructure: future-proofing Stripe with versioning" (2017) and the Stripe upgrades page; GitHub REST API versions (date header, 24-month window);
- AIP-180, AIP-181, the Kubernetes deprecation policy (enum values included), protobuf dos and don'ts, Hyrum's law;
- ocx `adr_ocx_interface_contract.md` and the `contract/ledger.toml` header, as the fleet's reference design.
Measure, do not cite:
- the 7 version-field spellings across the 30 schemas and their instances, and the 11 schemas with none (audit `json-file-formats-and-schemas.md` section 3);
- ocx per-root integer versions (62 roots: 52 const 1, 10 const 2) and the `contract` map printed by `ocx version`; the `errors.json` uint32 vs `const` drift; ocx-mirror `plan` at v5;
- grim's additive-only doctrine (`docs/src/content/docs/stability.md:100-135`) and its 0 of 31 versioned reports.
The deliverable must decide:
- field name, type and position, and per-document vs a per-report map;
- what bumps the version, as a JSON classification table (rename, retype, new required, default-emission flip, enum removal, null to absent, id format) that FAM-GATE / compat-differs implements;
- whether a tool may stay unversioned and additive-only, and what it must document instead;
- the consumer algorithm (reject unknown major, ignore unknown fields) and a caller pin flag (`--format-version`);
- deprecated-field marking and window, and the stability statement for text vs JSON output.
Out of scope: reader strictness and enums (sibling dive).

#### jsonspec-versioning-and-evolution / reader-strictness-and-open-enums

Investigate how readers treat unknown members, unknown enum values and duplicate keys, by document class.
Primary sources to fetch:
- RFC 9413 (Maintaining Robust Protocols), Martin Fowler "Tolerant Reader", Alexis King "Parse, don't validate", RFC 7493 must-ignore;
- SchemaStore CONTRIBUTING (no default `additionalProperties:false`), Confluent Schema Registry compatibility modes (open vs closed content model), oasdiff `x-extensible-enum`, AIP-126, protobuf open and closed enums;
- serde container attributes (`deny_unknown_fields` incompatible with `flatten`), `#[serde(other)]`, `#[non_exhaustive]`, System.Text.Json `JsonUnmappedMemberHandling` (.NET 8), pydantic `extra=`, Bishop Fox "An Exploration of JSON Interoperability Vulnerabilities" (2021).
Measure, do not cite:
- `deny_unknown_fields` counts (ocx 36, ocx-mirror 50, grim 66, grim-mirror 5) and the policy comments (`ocx_config/src/lib.rs:83-84`, `ocx_index/src/wire.rs:72`);
- the index writer-strict, reader-tolerant split (`index/schema/root.schema.json:99` vs `wire.rs:72`);
- with fixtures in a scratch directory: a grim lock and an ocx lock each with one added field, a config file with a typo key, and a config file with a duplicate key; record what each reader does;
- ocx `x-ocx-enum` plus the unknown arm (15 unions, `synthetic_unknown_*` conformance cases) vs grim enums without a catch-all.
The deliverable must decide a document-class table (human-written config or manifest; tool-written lock or state; tool output read by agents; fleet-wide wire files read by many versions) giving, per class:
- the policy for unknown members, unknown enum values and duplicate keys;
- the typo-suggestion requirement for strict classes;
- the language-neutral checks (grep and fixture).
Out of scope: how a schema expresses closure (JSCH / dialect-identity-and-closure).

### 7. JSCH: jsonspec-schema-authoring

**Question:** What makes a published JSON Schema correct, referenceable and evolvable, and how do schemas generated from code stay honest about what the program emits and what an LLM can consume?

Why now: rows M134 and M170 to M183. Thirty fleet schemas, five `$id` styles, 69 non-standard formats ignored by validators, 4 handwritten schemas with no test, and two incompatible LLM schema subsets.

#### jsonspec-schema-authoring / dialect-identity-and-closure

Investigate dialect, identity, closure, formats and publishing.
Primary sources to fetch:
- JSON Schema 2020-12 core and validation (`$id`, `$ref`, `$defs`, `unevaluatedProperties`, `format` as annotation), the json-schema.org post "Moving toward a stable spec" (2025-01: unknown keywords disallowed, `x-` prefix, `format` validates) and the 2026 blog index;
- Understanding JSON Schema, object reference (`additionalProperties` vs `allOf`), the 2019-09 release notes, SchemaStore CONTRIBUTING (draft-07 still required there, `fileMatch`);
- Ajv strict mode, the sourcemeta `jsonschema lint` rules (`enum_with_type`, `enum_to_const`), Spectral `typed-enum`, `check-jsonschema --check-metaschema`.
Measure, do not cite:
- across the 30 fleet schemas (audit `json-file-formats-and-schemas.md`): `$id` styles (12 unversioned, 2 absent, an unpinned CDN path, `schema` vs `schemas`), closed objects (ocx 2%, grim 79%, grim hook 22 of 23 open), 69 `uintN` formats, `x-ocx-*` keywords;
- published-set drift (grim `hook` has no URL; the stale `vendor-manifest/v2.json` with a v1 `$id`);
- whether a config file with a `$schema` key loads in grim and ocx strict readers (probe in a scratch directory).
The deliverable must decide:
- the dialect pin, with an era note;
- the `$id` grammar with the version in the URL, and what bumps it;
- closure per document class (taking JDOC-EVO's table) and the composition rule (`unevaluatedProperties`);
- the `format` policy (assert, or back with `pattern`), the extension keyword prefix, and the `$schema` key in config schemas;
- the publishing rule (every kind the CLI serves has a URL).
Each with a linter or command.
Out of scope: instance validation in CI (FAM-GATE / json-sample-and-instance-gates).

#### jsonspec-schema-authoring / generated-schemas-and-llm-subsets

Investigate schemas generated from code, coverage of descriptions and examples, and schemas an LLM consumes. Build on UX-AGENT-15 to 22; do not restate them.
Primary sources to fetch:
- schemars 1.x docs (the default dialect "could change", `Option` mapping, structure changes between versions), pydantic v2 JSON Schema (validation vs serialization mode), zod 4 `z.toJSONSchema` (`io`);
- the OpenAI Structured Outputs supported-schemas page, the Anthropic structured outputs docs (no `oneOf`, no recursion, stripped constraints, 24 optional and 16 union caps, required-first key order, enum case);
- MCP specification 2025-06-18 tools (`outputSchema`, `structuredContent`) and the 2025-11-25 changelog (2020-12 default, input validation as a tool error).
Measure, do not cite:
- the generated vs handwritten split (ocx 12 and grim 7 via schemars with goldens; nav, legacy, glossary and drift handwritten with no test);
- the 164 (ocx) and 105 (grim) `null` unions in schemas that describe TOML;
- description coverage (74% overall; nav 8 of 43, legacy 0 of 7, drift 0 of 13, index root 20 of 31, catalog 26 of 55) and examples (7 in 30 files);
- `grim mcp` tool schemas walked against both vendor subsets.
The deliverable must decide:
- when to generate and when to hand-write, the regenerate-and-diff requirement and the generator version pin;
- the generator mode for output documents, and how to handle `null` unions in schemas for TOML;
- description and example minimums;
- a portable LLM subset, or two named profiles, with a walker check.
Out of scope: MCP tool naming and approval (ux-agent-interfaces).

### 8. SEAM: clijson-flag-env-config-seam

**Question:** How do a flag, its environment variable, its config-file key and the JSON a command reads or writes name and override one another, so an agent can derive one spelling from another and know which value won?

Why now: rows M035, M052 and M067 to M092 and M202. The same `--config` means opposite things in ocx and grim; grim's env names do not follow its flags; precedence lives only in per-language SHOULD rows; the human format word is `text` in 14 scripts and `plain` in the CLIs.

#### clijson-flag-env-config-seam / precedence-and-provenance

Investigate layer order, list merging, path bases, provenance and hermetic runs. Build on rust-quality-reference CLI-15, GO-CLI-15 and SW-CLI-17; write the language-neutral version.
Primary sources to fetch:
- clig.dev configuration; the cargo config reference (precedence, array join order, relative-path bases, `include`); uv configuration files (project-first concatenation, `--no-config`, unknown keys warn);
- git-config (scopes, `--show-origin`, `--show-scope`), npm config (`npm config ls -l`), pip configuration (`pip config debug`), figment (per-value metadata), pydantic-settings, the usage spec precedence statement, XDG Base Directory 0.8.
Measure, do not cite:
- ocx's layer model (`ContextOptions`, IC-20 literal defaults, `OCX_NO_CONFIG`, `OCX_NO_PROJECT`, `ocx config why`) and grim's (hand-coded fallbacks, `--config` as the project file, `GRIM_CONFIG` as a telemetry TOML list);
- set one setting in every layer for each tool and record the winner; list-merge behaviour for one list setting per tool (`--blob-dir` vs `OCX_BLOB_DIR`); the relative-path base of each config file; hermetic switches in both.
The deliverable must decide:
- the order and the one-resolver rule;
- the provenance command contract (what it prints, with secrets redacted);
- the list-merge rule and the relative-path base;
- hermetic switch names, and how help shows a default and its source.
Give probe-based checks.
Out of scope: unknown keys in config files (JDOC-EVO / reader-strictness-and-open-enums).

#### clijson-flag-env-config-seam / name-mapping-and-env-values

Investigate how flag, env and config-key names derive from one another, and how env values parse.
Primary sources to fetch:
- clap derive `env` (SCREAMING_SNAKE), cargo env naming (`.` and `-` to `_`), pip `PIP_<LONG_NAME>` and its `no-*` double negatives, npm `npm_config_*`, gcloud `CLOUDSDK_<SECTION>_<PROP>`, AWS `AWS_REGION` vs `AWS_DEFAULT_REGION`;
- the Click options page (boolean env table), uv issue #3000 (an env-sourced value tripping `conflicts_with`), no-color.org and force-color.org (presence and empty), git `--type=bool`, pydantic-settings nested delimiter.
Measure, do not cite:
- ocx lint C05 (`crates/ocx_sdkgen/src/lint.rs`), 23 of 170 flag names with an env var, 12 matching by name only, 10 `OCX_NO_X` and 5 positive booleans, drift (`OCX_PATCHES` vs `OCX_PATCH_SNAPSHOT`, `OCX_SIGNING_KEY` vs `--key`);
- grim: 0 clap `env =`, `--log-level` to `GRIM_LOG`, `--config` vs `GRIM_CONFIG`, `--registry` vs `GRIM_DEFAULT_REGISTRY`, env named in 1 of 569 help rows;
- config keys against flag names (`ocx.toml` kebab `lazy-mode`, `no-patches`; grim dotted keys);
- the boolean env values `1 0 true false yes "" banana` against one boolean in each tool.
The deliverable must decide:
- the derivation rule flag to env to config key, with an exceptions list, and the prefix rule;
- the boolean and list parsing tables, and empty-means-unset;
- no `no-` keys in config files;
- env shown in help, and a computed-name check over a surface dump.
Out of scope: secrets (rust-quality-reference CLI-11 and the language sets).

#### clijson-flag-env-config-seam / output-selection-and-json-input

Investigate how a caller selects machine output and how a flag takes a JSON document. Build on UX-AGENT-01 and 02; do not restate them.
Primary sources to fetch:
- gh `help formatting` (`--json FIELDS`, `--jq`), az `--query` (JMESPath, the ordering disclaimer), gcloud `--format` and `--filter` projections, kubectl `-o` and `-f -`, docker `--format`;
- the curl manpage (`@file`, `@-`, `--data-binary` vs `--data`), AWS `--cli-input-json`, `--generate-cli-skeleton` and `file://`, cargo `--message-format`, the salesforce `no-json-flag` lint rule.
Measure, do not cite:
- ocx `--json`: hand-parsed before clap, order-dependent with `--format plain` (the tests pin it), plain text after the subcommand while `--format json` gives a JSON error;
- ocx-mirror per-command `--format` with the root fold (`command.rs:25-31`);
- the human format word (`text` in 14 scripts, `plain` in ocx, ocx-mirror and grim); `repo_card_check.py --json FILE` as an input; indexer and indexbot with no machine output, and indexbot's `$GITHUB_OUTPUT` result lines;
- `-o` as a destination in every fleet tool; every flag that reads a document (`--script PATH|-`, `--predicate`, `--metadata`, `--tags-file`) and its stdin and `@` support.
The deliverable must decide:
- one machine-output selector, its alias rule and the human value word;
- `-o` / `--output` reserved for destinations;
- an output shape independent of the TTY;
- field projection yes or no, and no embedded query language;
- how a flag takes a JSON document (path, `-`, inline only when small), byte-exact reads, and input keys equal to output keys.
Out of scope: the documents themselves (JDOC topics).

### 9. FAM-VOC: clijson-family-vocabulary

**Question:** What shared glossary of flag names, short letters, field names and domain terms makes a family of tools (ocx, grim, their mirrors, indexers and check scripts) read as one vocabulary, and in what machine-readable form does a repository pin it?

Why now: rows M036 to M040, M042, M043, M046 to M049, M100 and M119. The drift the audits found is in meaning and naming across tools, which only a shared registry can decide.

#### clijson-family-vocabulary / flag-and-short-letter-registry

Investigate the standard flag table and the reserved short letters for a tool family. UX-ACT-17 (`--force` vs `--yes`), UX-CLI-12 and UX-AGENT-02 are fixed points.
Primary sources to fetch:
- the GNU Coding Standards option table, the kubectl conventions short-flag table, PowerShell standard parameter names, clig.dev standard flags;
- System.CommandLine design guidance (reserved aliases), the Fuchsia CLI rubric, Azure CLI authoring (reuse argument names), the salesforce `eslint-plugin-sf-plugin` rules (`no-h-short-char`, `no-duplicate-short-characters`, `dash-o`), the Nix CLI guideline.
Measure, do not cite:
- build one cross-tool table from ocx `cli.json`, a grim 0.17 help walk, ocx-mirror `#[arg]`, indexer `.option()`, indexbot and the 60 argparse scripts (reuse the AST extractor in `clijson-audit/scripts-and-secondary-clis.md`);
- from it, list same-name-different-meaning (ocx `--force`, `--output`, `--verbose`, `--global`, `--type`, `--registry`; grim `--force`, `--vendor`, `--description`, `--version`; scripts `--repo`, `--baseline`, `--update`, `--check`, `--json`, `--host`) and same-concept-different-name (`--jobs`/`--threads`, `--dry-run`/`--check`, `--output`/`--out`/`--export-file`, `--root`/`--repo`/`--dir`, `--frozen`/`--locked`, `--must-only`/`--strict`);
- short letters per tool and the exit code per event (usage, retired spelling) across tools.
The deliverable must decide:
- the standard flag table (name, type, meaning, short letter or none, forbidden synonyms) and the reserved short letters, including `-v` and `-V`;
- the family row for the usage exit code and the retired-spelling exit code, with a proposed resolution of PY-CLI-05 against EXIT-03 (language rules keep ownership);
- the registry file format (TOML or JSON) that a lint reads.
Out of scope: verbs (ARGS-CMD) and value grammar (ARGS-VAL).

#### clijson-family-vocabulary / field-and-term-glossary

Investigate the shared lexicon for JSON fields and domain terms.
Primary sources to fetch:
- AIP-148 standard fields (with linter assertions), AIP-140, AIP-143, the Kubernetes `{x}Ref` and metadata conventions, the Google JSON Style Guide reserved names;
- the OCI image-spec vocabulary (`digest`, `mediaType`), the Azure `-id` suffix rule vs AIP `_name`, buf lint naming;
- ocx's vocabulary `$defs` (`Digest`, `Timestamp`, `DependencyName`, `EntrypointName`) and lints L11 and L12, as the fleet's reference.
Measure, do not cite a concept-to-key map across ocx reports, grim reports, index files, lore metadata and the check scripts:
- package identity (`identifier` 17, `package` 14; grim `name`, `source`, `ref` and `reference` 4 to 1);
- digest (`digest` and `*_digest` 43 typed vs grim `pinned`, `digest`, `manifest_digest`, `layer_digest`);
- discriminator (`type` vs `action`, `event`, `kind`), finding location (`path`, `page`, `file`, `where`), time (`created` vs `_at`), tool version vs shape version (`version`), the overloaded `kind`;
- domain terms: registry vs index (`--index` a directory in ocx, a URL in grim), `config`, `global`, `project`, `scope`, `platform`.
The deliverable must decide:
- the glossary (concept, canonical key, canonical flag spelling where one exists, forbidden synonyms, type reference), in the same registry file as the sibling dive;
- the suffix semantics (`_id`, `_name`, `_ref`, `_at`, `_digest`);
- the grep or sample lint that flags a synonym.
Out of scope: case and suffix grammar (JDOC-NAME).

### 10. FAM-GATE: clijson-deterministic-checks

**Question:** Which argument and JSON rules can a binary `--help` walker, a static parser check, a JSON sample or schema linter and a compatibility differ each decide, and what is the smallest portable checker set an adopting repository runs in CI?

Why now: rows M024, M041, M050, M051, M059, M062 to M064, M066, M188 to M195, M198 and M204. ocx proves the approach (`cli.json`, 27 lints, differ, ledger, conformance corpus); no other fleet tool and no catalog artifact has it; the catalog's MUST rules have no exemption path.

#### clijson-deterministic-checks / surface-extraction-and-lint

Investigate how to extract an argument surface and which rules a lint over it decides.
Primary sources to fetch:
- clap `Command` introspection (`get_arguments`, `get_subcommands`, `debug_assert`) and its documented limit (no `ArgMatches` checks), argparse `parser._actions`, commander and cobra tree walks, cobra docgen YAML, swift-argument-parser `--experimental-dump-help`;
- the usage spec (usage.jdx.dev, v7.6, clap and cobra exporters), OpenCLI v0.1, kubectl `hack/verify-cli-conventions.sh`, the salesforce `eslint-plugin-sf-plugin` rule list;
- arXiv 2609.11957 (pre-action verification of agent shell commands; incomplete help extraction causes its false positives), and `skills/ux-cli/checks/cli_matrix.py`.
Measure, do not cite:
- ocx `cli.json` (schema and fields) and the 9 C-rules (`crates/ocx_sdkgen/src/lint.rs:84-92`) with `contract/exemptions.toml` (12 entries, stale-exemption ratchet);
- run a `--help` walker on grim 0.17 and ocx 0.7, and compare its extraction with `cli.json`: which value names, defaults, env links and hidden flags scraping loses;
- `debug_assert` presence (ocx 1 at `crates/ocx_cli/src/app.rs:819`, grim 0, ocx-mirror 0) and AST extraction over the argparse scripts.
The deliverable must decide:
- the normalised surface JSON format (adopt usage or OpenCLI, or a minimal own shape, with an era note);
- the extractors (binary help walker, clap introspection, argparse introspection, commander) and which fields each can and cannot recover;
- the lint rule list (charset, short-letter registry, one name one type, optional value requires `=`, negation pairs, list grammar, env derivation, declared constraints);
- the exemption-file contract that lets a pinned project decision (ocx `-g`, root-only flags, no `--version`) pass a catalog MUST with a cited decision and a stale check.
Out of scope: JSON samples and diffs (sibling dives).

#### clijson-deterministic-checks / json-sample-and-instance-gates

Investigate what a JSON sample linter and an instance gate decide, with and without a schema.
Primary sources to fetch:
- `check-jsonschema`, sourcemeta `jsonschema` (`validate`, `test`, `lint`), Ajv strict mode, jq, Python `json` with `object_pairs_hook` and `parse_constant`, JSONTestSuite (`y_`, `n_`, `i_`), snapbox and trycmd redactions;
- the catalog's `skills/ux-agent-interfaces/checks/json_output_check.py`; the ocx conformance corpus (`crates/ocx_schema/contract/conformance/`, 25 captured and 9 synthetic cases); `index/taskfile.yml:49-100` with `expected-reasons.txt`; the catalog `schema-agreement.test.ts`.
Measure, do not cite:
- which documents have a schema and an instance check today (ocx 4 layers; grim example tests only and 0 report schemas; index metaschema plus 14 valid and 38 invalid fixtures; 4 handwritten schemas untested; 14 script emitters none);
- run a prototype sample linter over live ocx and grim output and over the scripts' JSON output, and report findings per rule (key case, enum case, null policy, timestamp regex, 2^53, top-level object, duplicate keys, NaN, rerun determinism).
The deliverable must decide:
- what a schema-less sample linter decides and what needs a schema;
- the instance-gate recipe (every JSON-emitting command, including empty and error paths);
- the invalid-fixture-with-reason pattern;
- the registration test for `--format json` on every command that claims it;
- the conventions the catalog's own new checks follow (Python 3.11 stdlib, `python3 -I`, exit 0, 1, 2, `--self-test`, `--format json` with `schema_version`).
Out of scope: schema authoring (JSCH) and diffs (sibling dive).

#### clijson-deterministic-checks / compat-differs

Investigate how a surface snapshot differ and a schema compatibility differ classify changes.
Primary sources to fetch:
- buf breaking rule categories (FILE, PACKAGE, WIRE_JSON, WIRE), oasdiff `BREAKING-CHANGES.md` and `CHECKS.md` (ERR, WARN, INFO; request vs response; `x-extensible-enum`), Confluent Schema Registry compatibility modes;
- cargo-semver-checks (witness, documented misses), cargo-public-api snapshots, AIP-180;
- at least two JSON Schema diff tools that exist as of 2026-12, named and evaluated;
- the classification tables from ARGS-EVO and JDOC-EVO, as inputs.
Measure, do not cite:
- `crates/ocx_sdkgen/tests/compat_gate.rs` (baseline in `contract/baseline/`, 78 ledger breaks, 74 compat-corpus cases): which change kinds it detects, and the `task contract:rotate` workflow;
- replay the ocx baseline-to-golden change through it and through one external schema differ, and compare;
- check whether any grim or ocx-mirror schema change in the last 3 months would have been caught.
The deliverable must decide:
- the surface-diff rules (IDs, severity, direction) and the schema-diff rules for output vs input documents;
- the baseline choice (the last release, not main);
- the acknowledgement ledger mechanism;
- witness replay of recorded invocations;
- the known-misses statement each differ ships with.
Out of scope: deciding what is breaking (ARGS-EVO and JDOC-EVO decide; this dive implements).

## Deferred

Grouped by theme, with the reason each group waits. Row IDs refer to the map.

- **Parser exotica** (M015, M016, M019, M201, M203): bundling, response files, permutation, Node `parseArgs` and hand-parsed `sys.argv` scripts. No fleet tool supports response files or relies on bundling; the 11 hand-parsed scripts are fixed by migrating them to argparse, which the FAM-GATE checks will force.
- **Command lifecycle extras** (M033, M034, M060, M061, M065): idempotency vocabulary, long-running handles, growth ratchets, hallucination aliases, generated agent docs. Real for agents, but no fleet evidence and no checkable rule yet. Idempotency should lead the next wave if `publish` or `push` retries become a problem.
- **Config extras** (M071, M079, M083, M085, M086): includes, env prefix collisions, XDG, env-only settings, profiles. No fleet tool uses includes or profiles.
- **Interaction rows not owned here** (M094, M098, M106, M107, M108, M109): plan documents, Windows quoting of examples, pagers, version branching, generated names, single-dash styles.
- **Argument-boundary hardening** (M111, M112, M113): control characters, Windows argv quoting, glob ownership. The spawn rule (M110) is taken now; these belong with platform and security rules.
- **Rare JSON encodings** (M121, M129, M130, M131, M135, M143, M146, M147, M148, M150): zone suffixes, standard codes, localisation, linked data, merge patch, JCS, depth limits, HTML embedding, normalisation, CloudEvents. The fleet has no instance; JCS should be revisited if anything signs JSON rather than OCI bytes.
- **Reader and format hygiene** (M165, M166, M167, M168, M169): JSONTestSuite, JSONC, field behaviour annotations, parse at the boundary, serde features. All product JSON is strict; boundary parsing is owned by the language rule sets.
- **Schema exotica** (M175, M184, M185, M186, M187): integer `1.0`, CDDL and JTD, JSON Pointer locations, JSONPath, HTTP media types.
- **Checker plumbing** (M196, M197): deterministic doc generators and pinned probe toolchains. They become relevant when FAM-GATE's checks are built.

Routed rather than deferred, so the next wave does not pick them up: M044, M045 and M102 to M105 (ux-cli), M082, M084 and M101 (language cli-contract sets and ux-cli colour rows), M153 and M156 (ux-agent-interfaces). M044 and M045 still feed FAM-GATE's exemption mechanism, because the fleet's reference tool violates them by decision.

## Proposed artifact set

### Placement

No new glob-scoped rule. Argument definitions live in `*.rs`, `*.py`, `*.ts` and `*.go` files whose names are not structural (`options/`, `command/`, `main.ts`), and JSON documents are defined in source types, TOML, JSON and schemas whose names are conventions (`*.schema.json` is a convention, not a guarantee). Per the distillation guide, a narrower glob would silently fail to load. The existing language rule indexes already load on the extension glob that cannot miss, and each has a "parses argv or writes to stdout" routing row (`rules/rust-quality.md:93`, `rules/python-quality.md:124`, `rules/typescript-quality.md:124`, `rules/go-quality.md:146`, `rules/swift-quality.md:158`). Each gains one subject-worded pointer: "adding or renaming a flag, subcommand, env var or config key, or changing a JSON document or schema: read `cli-arguments` or `json-documents`".

| Artifact | Kind | What loads it | Contents |
|---|---|---|---|
| `skills/cli-arguments` | skill, model-invocable | Description trigger: adding, renaming or removing a flag, subcommand, operand, env var or config key; choosing a flag name or short letter; deprecating a spelling. "Not for help text, errors, `--version` or destructive-command UX (ux-cli)" | Short index: the MUST list from ARGS-VAL, ARGS-CMD, ARGS-EVO, SEAM and FAM-VOC, the verification commands, and a task-routed table into the reference files. Requires `clijson-reference` |
| `skills/json-documents` | skill, model-invocable | Description trigger: designing or changing a JSON document a program emits or reads, a config, manifest, lock or state format, an error document or a JSON Schema. "Not for MCP tool naming or approval (ux-agent-interfaces)" | Short index: the MUST list from JDOC-NAME, JDOC-SHAPE, JDOC-EVO and JSCH, the policy-declaration rule (null and versioning), verification commands, routing table. Requires `clijson-reference` |
| `skills/clijson-reference` | support skill, `claude.user-invocable: "false"` | Required by both skills | Depth files, one topic each: `value-grammar.md` (ARGS-VAL), `command-shape.md` (ARGS-CMD), `surface-evolution.md` (ARGS-EVO), `naming-and-encoding.md` (JDOC-NAME), `document-shape.md` (JDOC-SHAPE, including the reconciled error envelope), `versioning.md` (JDOC-EVO), `json-schema.md` (JSCH), `flag-env-config.md` (SEAM), `family-vocabulary.md` (FAM-VOC, with the registry template), `checks.md` (FAM-GATE: what each check decides and misses), and `dated-facts.md` (parser, Python, JSON Schema and vendor-limit facts with re-check dates). `checks/` holds the scripts below |
| `skills/clijson-review` | skill, user-invocable | Invoked to audit a tool or a tool family | Runs the checks over every CLI and JSON emitter in a repository (or several), groups findings by dimension (grammar, vocabulary, evolution, documents, schemas), cites rule IDs, applies the registry and exemption files, and lists what needs human review |
| Pointer rows in `rules/<lang>-quality.md` | rule edit | Existing extension globs | One routing row each, as above |
| `bundles/ux-essentials` | bundle edit | Adopters | Adds `cli-arguments`, `json-documents` and `clijson-review` as members (member-set change: bump the bundle). The support skill is reached through `requires` and is not listed |

Scripts in `clijson-reference/checks/` (Python 3.11 stdlib, `python3 -I`, exit 0 clean, 1 findings, 2 usage, `--self-test` over planted fixtures, `--must-only`, `--format json` with `schema_version`):

| Script | Decides |
|---|---|
| `surface_dump.py` | Normalises a surface from a binary `--help` walk, a clap-exported JSON (ocx `cli.json` shape), argparse introspection, or a commander walk, into one JSON format |
| `surface_lint.py` | Over a dump plus the registry: charset, one name one type and meaning, short-letter registry, optional value requires `=`, negation pairs, one list grammar, env-name derivation, operand-vs-flag consistency per concept, verb registry, declared constraints. Reads the exemption file and fails on stale entries |
| `surface_diff.py` | Two dumps: the ARGS-EVO classification table with ERR, WARN, INFO and rule IDs, plus an acknowledgement ledger |
| `json_sample_lint.py` | Over captured samples, schema-less: top-level object, key and enum case, declared null policy, timestamp and duration shapes, 2^53, NaN, duplicate keys, rerun determinism |
| `schema_lint.py` | Over schemas: dialect, `$id` grammar, closure and composition trap, `format` and `x-` keywords, description and example minimums, the LLM-portable profiles |
| `schema_diff.py` | Two schemas, direction-aware (input vs output), applying the JDOC-EVO table |
| `vocabulary.toml` (template) | The family registry the lints read: standard flags, short letters, verbs, field glossary, exit-code rows, env prefix, declared null and versioning policy, exemptions with cited decisions |

### Beside ux-cli and ux-agent-interfaces, without restating them

- **ux-cli** keeps help, errors, `--version`, typo recovery, global flag position, completions, first run, colour and destructive-command UX. `cli-arguments` cites UX-CLI-07, 08, 11 and 12 and UX-ACT-13 and 17 by ID and adds only grammar, vocabulary and evolution. The FAM-GATE exemption contract is offered to ux-cli as a revision, so a pinned project decision (ocx root-only flags, no `--version`) can pass UX-CLI-08 and UX-CLI-12 with a cited decision instead of failing silently or being ignored.
- **ux-agent-interfaces** keeps `--format json` presence, one document per run, `schema_version` presence, bounded lists, JSON Lines events, the error class vocabulary and retry verdict, and MCP. `json-documents` owns field-level design, versioning mechanics, reader strictness and schema authoring. The error-envelope dive produces edits to UX-AGENT-09 (spelling, `retryable` when false), to CLI-04, SW-CLI-29 and CS-JSON-19, and a decision on the UX-AGENT-08 gap. Those edits land in their owners; `json-documents` links to them.
- **Language rule sets** keep exit-code tables, stream routing, TTY detection, prompts, secrets and precedence rows. The SEAM topic writes the language-neutral precedence and naming rules; the language rows become pointers or stay as language-specific implementation notes. The PY-CLI-05 vs EXIT-03 conflict gets a proposed resolution from FAM-VOC; the python set owns the edit.
- **Dogfooding.** The catalog's own 14 JSON-emitting check scripts adopt the JDOC-SHAPE finding record and `schema_version` before the skills ship, and the new scripts follow it from the start.

### Rule-ID prefixes

All measured free (0 bare uses in `rules`, `skills` and `.agents/research`): `ARGS-VAL`, `ARGS-CMD`, `ARGS-EVO`, `JDOC-NAME`, `JDOC-SHAPE`, `JDOC-EVO`, `JSCH`, `SEAM`, `FAM-VOC`, `FAM-GATE`. Avoided: `CLI-`, `UX-CLI-`, `API-`, `DATA-`, `LINT-` (Rust set), `JSON-`, `CFG-`, `SURF-` (used in research files), and `CS-JSON`.

### Deterministic gates and judgment rules

- **Deterministic (a script decides):** value grammar (optional `=`, negation pairs, list grammar, abbreviation off, `--` probe), charset, one name one type, short-letter registry, env derivation, operand-vs-flag consistency per concept, verb registry membership, deprecation probes, surface diff; top-level object, key and enum case, declared null policy, timestamp, duration and 2^53 checks, rerun determinism, error-envelope shape, `schema_version` presence and bump, reader strictness fixtures, schema dialect, `$id`, closure trap, formats, schema diff, instance validation, registration test.
- **Judgment (a named heuristic):** the "named-role test" (operand or flag), verb semantics against the registry table, the "third-state test" (boolean or enum), the "document-class test" (strict or tolerant reader), the "identifier test" (opaque string or quantity), "dictionary or record" (map or array of objects), "same concept?" for new flag and field names not yet in the registry, and the breaking-change classification of behaviour changes with an unchanged surface.
- The MUST tier stays short: optional values attach with `=`; one name one meaning within a family (registry-checked); `--` honoured; a spawned child never receives a caller value as an option; deprecation keeps the old spelling working with a stderr warning; one declared null policy per tool; versioned documents bump on a breaking change; the top-level value is an object; integers above 2^53 never appear as JSON numbers; and pinned project decisions pass only through the exemption file.
