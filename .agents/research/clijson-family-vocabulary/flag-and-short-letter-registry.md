---
title: "Family flag and short-letter registry: one vocabulary for ocx, grim, their mirrors, indexers and check scripts"
topic: "Family flag and field glossary - which shared flag names, short letters, field names and domain terms make a tool family read as one vocabulary, and in what machine-readable form a repository pins it"
agent: sonnet worker (clijson program, family-vocabulary lane)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 20
scope: |
  Covers: the standard flag table (name, type, meaning, short letter, forbidden synonyms), reserved and forbidden short letters, same-name-different-meaning and same-concept-different-name measured across six tool surfaces, the family rows for usage-error and retired-spelling exit codes (PY-CLI-05 against EXIT-03), and the registry file format that `surface_lint` reads.
  Does not cover: verb taxonomy (ARGS-CMD), value grammar for lists, durations and booleans (ARGS-VAL), JSON field naming beyond the small field glossary in 1.9, and exit-code ownership (the language rule sets keep it).
  Measured, not cited: ocx golden `cli.json` (437 flags), a `grim` 0.17.2 `--help` walk (45 nodes), ocx-mirror `#[arg]` regex, indexer `.option()` regex, indexbot and 72 check scripts by AST. Extractors are in 1.1.
---

# Family flag and short-letter registry

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   - 1.1 Measurement method and totals
   - 1.2 What the published standards agree on, and where they split
   - 1.3 Short letters: what each tool binds and where the ecosystems disagree
   - 1.4 Same name, different meaning (measured)
   - 1.5 Same concept, different name (measured)
   - 1.6 `--force` is one meaning, not four
   - 1.7 Exit code per event across the fleet
   - 1.8 PY-CLI-05 against EXIT-03: proposed resolution
   - 1.9 Field and domain-term glossary
   - 1.10 Registry format: TOML authored, JSON derived
   - 1.11 The standard flag table
   - 1.12 How `surface_lint` reads the registry
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- The fleet is internally clean on spelling (kebab-case 342 of 342 in scripts, 0 underscore flags) and dirty on meaning: 11 names carry two or more meanings and 13 concepts carry two or more names across six surfaces (measured, 1.4 and 1.5).
- Pin the vocabulary in one TOML file per adopting repository, `flag-registry.toml`, that extends a catalog-shipped `family-flags.toml`. TOML wins over JSON because the entries need comments and reasons, ocx already authors its lint exemptions in TOML (`exemptions.toml`), and 35 check scripts already import `tomllib` (1.10).
- Emit a JSON derivative (`flag-registry.json`) from the TOML for runtimes without a TOML parser (the TypeScript indexer) and diff the two in CI; the TOML stays the only authored file.
- Reserve one meaning per short letter family-wide: `-h` help only, `-V` version, `-v` verbose (never version, never takes a value), `-q` quiet, `-o` output destination (never format), `-j` jobs, `-l` log level, `-c` tool config, `-g` global scope, `-n` dry-run, `-y` yes.
- Bind no short letter to `--force`. `-f` is unassigned family-wide (ocx binds it once in 6 uses; GNU, clig and kubectl disagree on its meaning), so an agent that guesses `-f` gets a parse error, not a destructive action.
- `-o` never means format. kubectl binds `-o` to output format; the family binds `--format` with no short and `-o` to a destination path. This is the single most likely agent copy error from outside the family.
- `--config` means the tool's own configuration file (ocx). grim's `--config` (project file) is renamed `--project` with `--config` kept as a deprecated alias for one minor, which removes the one opposite-scope collision and the `GRIM_CONFIG` soft collision.
- `--version` is the root boolean only at the root; a value-taking version flag below the root is allowed only when the type per command path is constant (grim `publish --version <VERSION>`), and a name never mixes boolean and value in one tool (grim `--description`: boolean on `fetch`, string on `export plugin`).
- Every `--force` in ocx (6) and grim (8) already fits the UX-ACT-17 definition "override a protective refusal"; the audits' "4 meanings" are 4 effects. The lint target is help-line shape (names what is lost, no consent words), not the flag name.
- One canonical spelling per concept, listed forbidden synonyms: `--jobs` (not `--threads`, `--concurrency`), `--output` (not `--out`, `--out-dir`, `--export-file`), `--root` for a tree (not `--repo` path, `--repo-root`, `--dir`), `--dry-run` (preview, exit 0) versus `--check` (read-only verify, non-zero on drift).
- `--locked` carries Cargo's semantics (lock must not change), `--frozen` means `--locked --offline` as in Cargo. ocx's `--frozen` (freeze tag resolution to the local index, network still reachable) is an exempted divergence until renamed; grim already matches Cargo with `--locked`.
- Usage error is a family class with two numbers: 64 for sysexits tools (ocx, grim, ocx-mirror, indexer; probe-confirmed for ocx and grim) and 2 for Python/argparse (indexbot and 58 scripts). Neither language rule changes; the registry records `usage = [2, 64]` per runtime and callers branch on the class.
- A retired flag or command is a usage-class exit (64 in `grim publish --tag` and `ocx package announce --out`, measured); a retired environment variable is 78 (ocx `retired.rs`, per the audit). The error text names the replacement.
- Gate polarity is one direction per script: `--must-only` narrows (9 scripts), `--strict` widens (2 scripts). A script declares at most one of the two, and the docstring states the default.
- Three scripts need renames before a lint can go green: `--repo` (path vs OWNER/REPO), `--baseline` (path vs float) and `--json` (input file; `--json` is reserved as the output alias, UX-AGENT-02).
- Short letters must be registered or absent: 78 of ocx's 437 flags carry one, grim 7 distinct letters, scripts 0. A lint that diffs shipped shorts against the registry catches the `-g` and `-n` style drift at the PR.

## Findings

### 1.1 Measurement method and totals

All numbers are from this session (2026-12-11). Extractors live in the session scratchpad; the AST extractor is the one in `clijson-audit/scripts-and-secondary-clis.md` Appendix, extended to also read short aliases.

| Surface | Extraction | Rows (long flags incl. globals repeated per node) | Distinct long names | Rows with a short |
|---|---|---|---|---|
| ocx 0.6.x | `crates/ocx_schema/tests/golden/cli.json`, every `args[].long` | 437 | 170 | 78 |
| grim 0.17.2 | recursive `--help` walk of `target/release/grim` (self-reports 0.17.2; installed lore toolchain is 0.16.0), 45 nodes | 579 (globals repeat on every node) | 78 | 98 (repeated globals) |
| ocx-mirror | regex over `#[arg(...)]` with `long` or `short` in `src/**/*.rs` | 56 | 31 | 2 |
| grim-indexer | regex over `.option(` and `new Option(` in `src/cli/main.ts` | 32 | 30 | 0 |
| indexbot | AST over `src/ocx_indexbot/cli/*.py` `add_argument` | 44 (aliases counted separately) | 37 | 0 |
| 72 check scripts | AST over `skills/*/checks/*.py`, `scripts/*.py`, `.claude/skills/*/scripts/*.py` | 342 | 209 | 0 |

Totals: 473 distinct long names across the six surfaces; 59 appear on two or more surfaces; 41 appear on two or more non-script tools. The mirror, indexer and indexbot counts are regex or AST rows and are about 10 percent off the audit's hand counts (62 `#[arg]`, 38 indexbot declarations) because the audit counted positionals and did not count aliases; the direction of every conclusion below is unchanged by that.

Reproduce: `jq '[.. | objects | select(.long?) | .long] | length' crates/ocx_schema/tests/golden/cli.json` (ocx); `grim <path> --help` recursively, matching `^\s+(?:(-\w),\s+)?(--[\w-]+)` under `Options:` (grim).

### 1.2 What the published standards agree on, and where they split

Agreement:

- Same name, same meaning, everywhere in the family. GNU: "users should be able to expect the 'verbose' option of any GNU program which has one, to be spelled precisely '--verbose'" and "One of the advantages of long-named options is that they can be consistent from program to program" ([GNU Standards, Command-Line Interfaces](https://www.gnu.org/prep/standards/html_node/Command_002dLine-Interfaces.html)). kubectl: "Flag names and short (single-character) flags should have the same meaning across all commands" and "Do not reuse flags for different semantic purposes, and do not use different flag names for the same semantic purpose" ([kubectl conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-cli/kubectl-conventions.md)). Fuchsia: "-c should not mean --config in one place and --command in another" ([Fuchsia CLI guidelines](https://fuchsia.dev/fuchsia-src/development/api/cli)). PowerShell: "Cmdlet parameter names should be consistent across the cmdlets that you design" ([PowerShell standard names](https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/standard-cmdlet-parameter-names-and-types?view=powershell-7.6)). Azure CLI: reuse names of similar commands to "take advantage of any aliasing that may already be in place" and avoid a bare `name` parameter because it "will often create aliasing conflicts" ([Azure CLI authoring](https://github.com/Azure/azure-cli/blob/dev/doc/authoring_command_modules/authoring_commands.md)).
- Lowercase kebab-case long names. kubectl enforces it in `hack/verify-cli-conventions.sh` and normalizes `_` to `-` with a warning; System.CommandLine: "Define names in lowercase only" and "Use kebab case" ([design guidance](https://learn.microsoft.com/en-us/dotnet/standard/commandline/design-guidance)); Fuchsia: "Do not use uppercase letters for options"; the Salesforce lint `flag-case` is "Enforce lowercase kebab-case flag names" ([sf plugin rules](https://github.com/salesforcecli/eslint-plugin-sf-plugin)).
- Use short letters sparingly. kubectl: "Use short flags sparingly, only for the most frequently used options" and "update this list when adding new short flags"; Fuchsia: "In general, UX recommends avoiding short flags" and irreversible commands should have long names only; System.CommandLine: "minimize the number of short-form option aliases".
- `-h` means help and nothing else. clig.dev: "This should only mean help" ([clig.dev](https://clig.dev/)); Salesforce `no-h-short-char` message: "-h is reserved for help. Choose a different short character" (source `src/rules/dash-h.ts`, [raw](https://raw.githubusercontent.com/salesforcecli/eslint-plugin-sf-plugin/main/src/rules/dash-h.ts)).
- Standard long names exist and are table-driven. GNU Option Table lists `--verbose`, `--quiet`/`--silent`, `--force`, `--output`, `--dry-run`, `--jobs`, `--recursive`, `--all`, `--version`, `--help` ([GNU Option Table](https://www.gnu.org/prep/standards/html_node/Option-Table.html)); kubectl keeps a 21-letter short-flag table with noted conflicts; PowerShell publishes 40-plus activity parameter names with types ([Activity parameters](https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/activity-parameters)); clig.dev lists 12 standard flags.

Splits that matter for the family:

| Letter or name | GNU | clig.dev | kubectl | Cargo | .NET | Fuchsia | Family decision |
|---|---|---|---|---|---|---|---|
| `-f` | `--force` (cp, ln, mv, rm) | `--force` | resource file (`--follow` conflict flagged) | none | `--framework` | none | unassigned (1.3) |
| `-n` | `--dry-run` (make) | `--dry-run` | namespace | none | none | none | `--dry-run` |
| `-o` | output file name | `--output` file | output format | none | `--output` | none | destination path, never format |
| `-v` | none (verbose long-only in table) | "can often mean either verbose or version" | verbose log level (takes a value) | verbose (repeatable) | `--verbosity` with bare `-v` = diagnostic | `-v, --verbose` | verbose, repeatable, no value |
| `-V` | version-control in cp/ln/mv | none | none | none | none | "Don't: -V, --verbose" | version, root only |
| `-p` | none | `--port` | previous (logs), `--patch`, `--port` | `--package` | `--property` | none | `--platform` (ocx, 32 uses); port is long-only |
| `-j` | `--jobs` (make) | none | none | `--jobs` | none | none | `--jobs` |
| `-q` | `--quiet` | `--quiet` | quiet | quiet | `-q` = `--verbosity quiet` | none | `--quiet` |
| `--quiet`/`--silent` | "should accept ... as a synonym" | `--quiet` only | quiet | quiet | Quiet; "existing apps sometimes use Silent" | none | `--quiet`; `--silent` forbidden |

Sources for the row cells: GNU Option Table; clig.dev "Standard flags"; kubectl conventions short-flag table; [Cargo build](https://doc.rust-lang.org/cargo/commands/cargo-build.html); [.NET design guidance](https://learn.microsoft.com/en-us/dotnet/standard/commandline/design-guidance); Fuchsia Do/Don't table.

Two historical-only points: POSIX utility syntax says each option is a single alphanumeric character and reserves `-W` for vendor options ([POSIX.1-2024 chapter 12](https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html)); that is the single-letter world, and the long-option vocabulary above is a GNU extension to it. And sysexits is "deprecated and is retained only for compatibility" per its man page ([sysexits(3)](https://man.freebsd.org/cgi/man.cgi?query=sysexits&sektion=3)), yet the fleet's Rust and TypeScript tools all use 64 and 65 from it; the family keeps them as a closed table, not as an open standard.

### 1.3 Short letters: what each tool binds and where the ecosystems disagree

Measured per tool (every bound short and its long name):

| Tool | Count | Letters |
|---|---|---|
| ocx | 15 | `-c` config, `-d` deselect, `-f` force (1 of 6), `-g` global AND group, `-i` identifier, `-j` threads, `-l` log-level, `-m` metadata, `-o` output, `-p` platform, `-q` quiet, `-r` remote, `-s` select, `-u` username, `-v` verbose |
| grim 0.17.2 | 7 | `-V` version, `-g` global, `-h` help, `-k` kind, `-n` name, `-o` output, `-u` username |
| ocx-mirror | 2 | `-l` log-level, `-v` verbose (on `version` only) |
| grim-indexer, indexbot, 72 scripts | 0 | none |

Cross-tool reading of those letters:

| Letter | ocx | grim | mirror | Conflict |
|---|---|---|---|---|
| `-g` | `--global` at root, `--group` below it (exempted C02) | `--global` everywhere | none | UX-CLI-12 forbids a short naming a different long below the root; ocx's own exemption is the violation |
| `-o` | `--output` x9, 4 value names | `--output` x2 | none | consistent letter; drift is in value type (file vs directory vs either) |
| `-u` | `--username` | `--username` | none | agree |
| `-l` | `--log-level` | none | `--log-level` | agree; grim has `--log-level` with no short |
| `-v` | `--verbose` x5, 4 effects | none | `--verbose` on `version` | grim lacks `-v`; grim `-V` is version, ocx `-V` is an error (`ocx -V` exits 64, probe) |
| `-n` | none | `--name` | none | `-n` is `--dry-run` in GNU make and clig.dev, namespace in kubectl |
| `-f` | `--force` once | none | none | ocx binds it for 1 of 6 `--force` flags: a letter that works on one command and fails on five |
| `-p` | `--platform` x32 | none | none | cargo `--package`, clig.dev `--port` |

Salesforce's lint set is the best precedent for making the table executable. Its `no-duplicate-short-characters` reports "Flags {{flag1}} and {{flag2}} share duplicate character {{char}}" and also alias collisions; `no-h-short-char` rejects `-h`; `dash-o` warns because "-o is usually used by target-org. For consistency, choose a different short character if you plan to connect to an org"; `no-json-flag` rejects declaring `--json` because "That flag is provided by sfCommand/oclif" (sources: `src/rules/dash-o.ts`, `dash-h.ts`, `no-duplicate-short-characters.ts`, `no-json-flag.ts` in [eslint-plugin-sf-plugin 3.0.4](https://github.com/salesforcecli/eslint-plugin-sf-plugin)). The rule pages in `docs/rules/*.md` are 3-line stubs; the reasons are only in the source messages. The pattern to copy: a family-owned base class owns the letter and the flag, and the lint forbids redeclaring it.

### 1.4 Same name, different meaning (measured)

Counts are command nodes (ocx, grim) or scripts. "Meanings" are distinct types or semantics found in the help text or source.

| Name | Where | Meanings | Evidence | Proposed resolution |
|---|---|---|---|---|
| `--force` | ocx 6, grim 8, mirror 1, indexer 1 | 1 under UX-ACT-17 (see 1.6) | ocx `cli.json` help, grim `--help` | keep name; lint the help-line shape |
| `--output` | ocx 9, grim 2 | file or dir (`package create`), dir only (`vendor`), file or `-` (`package sbom`), dir that must not exist (`package test`), dir or archive (`export`); value names `PATH` 3, `DIR` 2, `DIRECTORY` 2, `OUTPUT` 2 | ocx audit class 2 | one value name `PATH`; help says file/dir/either |
| `--verbose` | ocx 5, mirror 1 | list unmoved bindings, decode state, host digests, build provenance | ocx audit class 2 | additive detail only, same output shape |
| `--global`/`-g` | ocx 2 (+13 `--group` with `-g`), grim 45 | ocx root global toolchain; ocx `patch publish --global` = every base | ocx audit | `-g` is global only; `--group` loses its short |
| `--type` | ocx 3 | declare predicate type (`attest`) vs filter (`sbom`, `verify`) | ocx audit | rename the filter to `--only-type` or the declare to `--predicate-type` |
| `--registry` | ocx 3, grim 45, indexer 1 | bare host (ocx `index sign`), `HOST/PATH` (ocx `patch publish`), repeatable global (grim) | ocx and grim audits | value name `HOST` vs `HOST/PATH` are two flags: `--registry HOST`, `--repository HOST/PATH` |
| `--config` | ocx 1 (`-c`, tool config), grim 45 + 2 shadows (project config), scripts 4 (a baseline file) | opposite scope in ocx and grim; `GRIM_CONFIG` env = telemetry TOML list | grim audit section 5 | `--config` = tool config; grim `--config` -> `--project` |
| `--version` | grim 3 (root boolean `-V`; `publish` value; `export plugin` value), mirror 4, indexbot 1 | boolean vs value | grim audit 4.1 #10 | type constant per command path; root boolean reserved |
| `--vendor` | grim 4 | AI client name (`fetch`) vs distributing organization (`build`, `release`, `publish`) | grim audit | `fetch --client` (already exists on 3 commands) |
| `--description` | ocx 3, grim 2 | grim `fetch` boolean vs `export plugin` string | grim audit | one type per name: `fetch --with-description` |
| `--check` | ocx 6, grim 1, indexer 1, indexbot 2, mirror 1, scripts 2 | boolean drift check (ocx, indexer, indexbot, mirror: 5 of 5 boolean) vs valued BASELINE (2 scripts); grim `status --check` = live catalog re-check | scripts audit drift 1 | `--check` boolean always |
| `--update` | scripts 3 | valued BASELINE (2) vs boolean golden rewrite (1) | scripts audit | `--update` boolean; baseline via `--baseline PATH` |
| `--baseline` | scripts 2 | float conversion baseline vs file path | scripts audit | float -> `--baseline-rate` |
| `--repo` | scripts 4 | filesystem path (`boundary_check`, `yt_manifest_check`) vs `OWNER/REPO` slug (`community_check`, `repo_card_check`) | scripts audit | `--repo` = slug only, path = `--root` |
| `--json` | ocx 1 (alias of `--format json`), scripts 1 (input file) | output alias vs input | `repo_card_check.py:338`, UX-AGENT-02 | rename script flag `--from-json` |
| `--host` | scripts 2, indexer 1 | single bare host (`head_check`), repeat (`utm_check`), indexer `--host [addr]` optional-value bind address | scripts audit | `--host` = bare hostname, repeatable; bind address is `--listen` |
| `--strict` | scripts 2, indexbot 1 | widen the gate (`yt_manifest_check`) vs promote advisory to blocking (`interface_leak`) | scripts audit | one meaning: promote advisory findings to blocking (both are "widen"); `--must-only` narrows |

Eleven or more names with at least two meanings, matching the commission's list: ocx `--force --output --verbose --global --type --registry`; grim `--force --vendor --description --version`; scripts `--repo --baseline --update --check --json --host`; plus `--config` opposite scope across ocx and grim.

### 1.5 Same concept, different name (measured)

| Concept | Spellings found (count of nodes) | Canonical | Forbidden synonyms |
|---|---|---|---|
| Parallelism | `--jobs` (ocx root, 0 = all cores), `--threads -j` (ocx `package create`), `--concurrency` (indexer `enrich`) | `--jobs`, short `-j` | `--threads`, `--concurrency`, `--parallel`, `--workers` |
| Preview without writing | `--dry-run` (ocx 8, grim 4, mirror 5, indexbot 1), `--check` (ocx 6) | `--dry-run` for preview | `--what-if`, `--noop`, `--simulate` |
| Verify freshness | `--check` (ocx 6, indexer 1, indexbot 2, mirror 1, scripts 2) | `--check` | `--verify-only`, `--lint` |
| Output destination | `--output -o` (ocx 9, grim 2), `--out` (grim 1, indexbot 1), `--out-dir` (mirror 1, indexer 1), `--export-file` (ocx 2) | `--output -o` | `--out`, `--out-dir`, `--outdir`, `--export-file` for a primary result |
| Tree root | `--root` (scripts 18, indexer 1), `--repo` as path (2 scripts), `--repo-root` (mirror 1), `--dir` (indexbot 1), `--base-dir` (indexbot 1) | `--root PATH` | `--repo-root`, `--dir`, `--base-dir`, `--cwd`, `--workdir` for the tree root |
| Working directory | `--work-dir` (mirror 2), `--workdir` (script 1) | `--work-dir` | `--workdir`, `--tmp-dir` |
| Lock strictness | `--locked` (grim global, Cargo semantics), `--frozen` (ocx: freeze tag resolution, network still reachable) | `--locked` = lock must not change; `--frozen` = `--locked --offline` | ocx `--frozen` is exempted |
| Severity gate | `--must-only` (scripts 9, narrows), `--strict` (scripts 2, widens) | one direction per script | both in one script |
| Human format word | `text` (14 scripts), `plain` (ocx, grim, mirror) | `plain` | `text`, `human`, `pretty` as the default word |
| PR id | `--pr-number` (indexbot 2), `--pr` (indexbot 1) | `--pr-number` | `--pr` |
| Self-test | `--self-test` (51 scripts counted by AST; 63 by grep), `--selftest` (1) | `--self-test` | `--selftest`, `--test` |
| Which package | `--identifier -i` (ocx 6), positional IDENTIFIER, PACKAGE, PACKAGES, SOURCE (ocx audit class 1) | deferred to ARGS-CMD (positional vs flag is out of scope) | n/a |
| Manifest path | grim `--manifest`, `--marketplace`, `--config`, `--project`, positional (6 spellings) | `--manifest` for a publish manifest, `--project` for project config | `--config` for project config |

Net: 13 concepts with 2 to 6 spellings. 7 are fixable by renaming one outlier (jobs, output, root, work-dir, human word, PR id, self-test); the rest need a decision recorded in the registry first.

### 1.6 `--force` is one meaning, not four

The two audits count `--force` as "4 meanings" in both ocx and grim. Re-reading the 14 help lines (ocx `cli.json`, grim `--help` for `add`, `install`, `update`, `uninstall`, `release`, `publish`) shows every one is "do the thing despite a protective refusal":

- ocx: `clean` ignore the project registry and collect everything; `config setup`, `self setup` overwrite a managed fence with user edits; `direnv init` overwrite an existing `.envrc`; `package create` overwrite the output file; `package prune` delete tags the index does not mark ephemeral.
- grim: `add`, `install`, `update` overwrite a locally modified artifact; `uninstall` remove a managed entry that drifted; `release`, `publish` move an existing tag to a different digest.

That is UX-ACT-17's one meaning, "override a protective refusal". The effects differ, which is fine; the rule requires the help line to name what is lost. Two things remain lintable: (1) `-f` binds `--force` in 1 of 6 ocx nodes only, so the letter works on one command; (2) no help line may mention consent, trust, hooks or prompts (UX-ACT-17's own check prints 0). PowerShell's definition agrees and adds a limit worth copying: Force "does not allow security to be compromised" ([Activity parameters](https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/activity-parameters)); Fuchsia says commands with irreversible consequences "should have long names only" ([Fuchsia](https://fuchsia.dev/fuchsia-src/development/api/cli)).

Correct and incorrect, `grim`/`ocx` style:

```text
# correct: one flag, one meaning, effect named, no short
--force   Overwrite a locally modified artifact instead of refusing it
# incorrect: grants consent as a side effect, short letter on one command only
-f, --force   Overwrite files and skip the hook trust prompt
```

### 1.7 Exit code per event across the fleet

Measured by running each binary (`--bogus`, a retired spelling) or, where a binary was not available or newer than the installed one, from the audit.

| Event | ocx | grim 0.17.2 | ocx-mirror | grim-indexer | indexbot | 72 scripts |
|---|---|---|---|---|---|---|
| Unknown flag (usage) | 64 (probe `ocx --bogus`) | 64 (probe `grim --bogus`) | sysexits family, 64 (audit; binary not built) | 64 (`exit.ts`, audit) | 2 (argparse built-in, audit) | 2 (probe `cli_matrix.py --bogus`; 58 of 72 by docstring) |
| `--version` | 64 (`ocx --version`, `ocx -V` both rejected; probe) | 0 | n/a | n/a | n/a | n/a |
| Retired flag | 64 (`ocx package announce --out`, probe) | 64 (`grim publish --tag x`, probe: "--tag was removed; use --version 'x' instead") | n/a | n/a | n/a | n/a |
| Retired env var | 78 (`retired.rs`, audit M12, dev binary; the installed ocx here returned 0, i.e. predates it) | n/a | n/a | n/a | n/a | n/a |
| Data error / stale lock | 65 (`lock --check`) | 65 family | 65 | 65 | 65 | 1 (findings) |
| Temporary failure | 75 | 75 | n/a | n/a | 75 | none |

Usage is 2 in 58 scripts plus indexbot and 64 in ocx, grim, mirror, indexer plus 7 sysexits scripts: the commission's "2 in 58, 64 elsewhere" holds. The 7 scripts that use sysexits (`errors-run-lint`, `ci-pwsh-run-lint`, `ci-job-shell-lint`, `ci-win-task-lint`, `ci-gl-extract`, `ci-tf-extract`, `ps-enc-step-shell`) are shell-family linters and are the only Python in the catalog that disagrees with PY-CLI-05 in spirit (they hand-parse argv, so argparse never sees them).

### 1.8 PY-CLI-05 against EXIT-03: proposed resolution

The two rules, as shipped:

- EXIT-03 (rust-quality-reference): "Parse with `try_get_matches`/`try_parse`: `--help`/`--version` -> 0, every other clap error -> 64. clap's default exit 2 never escapes." EXIT-04 adds "Assign no application meaning to 1, 2, or anything >= 100."
- PY-CLI-05 (python-quality-reference): "`argparse`'s `2` for usage errors is kept as-is. Never subclass `ArgumentParser` to override `error()` ... and never emit `64`/`EX_USAGE` from Python." PY-CLI-01 pins the Python table to `0, 1, 2, 65, 75`.

They contradict only if read as one number. Read as a class they are compatible, because each runtime's rule makes the other's number meaningless: in Rust 2 has no application meaning (EXIT-04), in Python 64 is never emitted (PY-CLI-05). So the union `{2, 64}` is an unambiguous "usage error" class everywhere in the fleet.

Proposed resolution (language rules keep ownership, nothing is rewritten):

1. The registry records `[exit.usage] rust = 64, node = 64, python = 2` and a derived class `usage_class = [2, 64]`.
2. A caller (agent skill, CI wrapper, `cli_matrix.py`) treats any member of `usage_class` as "fix the invocation; never retry unchanged". `cli_matrix.py` already takes `--usage-code` (an `int` flag in the script table); it reads the registry value for the tool's runtime instead of a default.
3. Cross-tool wrappers never branch on the bare number 2 or 64 for anything other than usage.
4. A retired flag or subcommand returns the usage code of its runtime and the message names the replacement (grim and ocx do this today; probe above). A retired environment variable is a configuration problem: 78 in the sysexits runtimes; Python tools have no 78 in PY-CLI-01 so they exit 2 only if the retirement arrives as a flag and otherwise follow PY-CLI-01's append-only rule to add one row first.
5. Do not unify on one number. Making Python emit 64 needs `ArgumentParser.error()` subclassing that PY-CLI-05 forbids; making clap emit 2 conflicts with EXIT-03 and sysexits. Both are one-way doors for little gain.

Dissent worth recording: PY-CLI-05 is SHOULD and EXIT-03 is MUST; if the owner wants one number family-wide, the cheaper side to move would be Python (59 argparse programs, one published CLI, indexbot), but only by the `error()` override PY-CLI-05 forbids; that is an owner decision and is not proposed here.

### 1.9 Field and domain-term glossary

The commission asks for field names and domain terms as well as flags. Measured drift that belongs in the same registry:

| Term | Spellings measured | Canonical | Evidence |
|---|---|---|---|
| Location key in a finding | `path` (6), `page` (4), `where` (2), `file` (1) | `path` | scripts audit drift 4 |
| Schema version | `schema_version` in `cli.json` and the ocx error envelope; 0 of 14 script emitters | `schema_version` (integer) | ocx `cli.json` root key, scripts audit smell 1 |
| Rule id | `rule` near-universal | `rule` | scripts audit drift 4 |
| Human format word | `plain` / `text` | `plain` | 1.5 |
| Registry vs repository | ocx `--registry` host, `--repository` target; grim `--registry` repeatable | `registry` = host, `repository` = host/path | ocx and grim audits |
| Artifact kind vs client | grim `--kind`/`-k`, `--client`, `--vendor` | `kind` = skill/rule/agent/bundle, `client` = AI tool, `vendor` = publisher | grim audit 4.1 #6 and #3 |
| Package reference | `IDENTIFIER`, `PACKAGE`, `PACKAGES`, `SOURCE` | deferred to ARGS-CMD | ocx audit class 6 |

Field-name JSON rules (casing, null) are a different topic's job; the registry stores only the cross-tool terms above so one table answers "what do we call it".

### 1.10 Registry format: TOML authored, JSON derived

Decision: the authored file is TOML, `flag-registry.toml`, at the adopting repository root, extending a catalog-shipped `family-flags.toml` (`extends = "grimoire-lore:family-flags@1"`). A JSON file `flag-registry.json` is generated, never edited.

Why TOML:

- Each row needs a reason and a decision record. TOML has comments; JSON has none. ocx already does exactly this: `crates/ocx_schema/contract/exemptions.toml` entries carry `rule`, `document`, `pointer`, `reason`, `adr`, and its header says "Each cites the decision record that made it; a stale entry reds" (read from `ocx/crates/ocx_schema/contract/exemptions.toml`).
- Python 3.11+ reads it from the standard library; 35 check scripts in this catalog already `import tomllib` (`grep -rn tomllib skills/*/checks/*.py | wc -l` printed 35) and this machine runs Python 3.14.10.
- Rust (`toml` crate, already in ocx) reads it natively.

Why a JSON derivative: the TypeScript indexer (commander `^15`) has no TOML parser in the Node standard library, and a JSON copy lets a JSON Schema validate it with the same tools the catalog uses for other documents. CI does `surface_lint --emit-json | diff - flag-registry.json`; a mismatch reds. The cost is one generated file; the alternative (authoring JSON) loses the reason field's readability, which is the whole point of the file.

Schema (version 1). Top level keys, then three array tables:

```toml
schema_version = 1
family         = "ocx-lore"            # the family this repo belongs to
extends        = ["grimoire-lore:family-flags@1"]
tool           = "grim"                # this repo's binary or script family
runtime        = "rust"                # rust | node | python | go | swift | dotnet

[exit.usage]                            # per runtime, owned by the language rules
rust = 64
node = 64
python = 2
class = [2, 64]

[[flag]]                                # the standard flag table
name       = "--force"                  # canonical long name, ^--[a-z][a-z0-9]*(-[a-z0-9]+)*$
type       = "bool"                     # bool | string | path | int | float | enum | duration | list | count
short      = ""                         # "" = none; "v" = -v; reserved letters are in [[short]]
meaning    = "override a protective refusal; names what is lost; never grants consent"
scope      = "command"                  # root | global | command
env        = ""                         # OCX_FORCE style, "" = none
negatable  = false                      # --x/--no-x pair expected
forbid     = []                         # synonyms that must not appear
values     = []                         # enum values
value_name = ""                         # help placeholder, e.g. "PATH"
ref        = "UX-ACT-17"                # the rule or ADR the row came from

[[short]]
letter = "f"
policy = "unassigned"                   # bound | unassigned | forbidden
long   = ""                             # required when policy = "bound"
why    = "GNU/clig: force; kubectl: file; dotnet: framework. No family meaning."

[[exception]]                           # permanent, decided; stale entries red
rule    = "FAMV-04"
where   = "ocx package create --threads"
reason  = "..."
adr     = ".claude/artifacts/adr_....md#anchor"
expires = ""                            # optional ISO date; an expired entry reds

[[retired]]
spelling    = "--tag"
where       = "grim publish"
replacement = "--version"
since       = "0.15.0"
exit        = "usage"                   # usage | config
```

JSON Schema (draft 2020-12) constraints the lint enforces on the parsed document: `additionalProperties: false` on every table; `name` pattern above; `short` pattern `^[a-zA-Z]?$`; `policy` enum; `type` enum; `if policy == "bound" then required long`; unique `name`; unique `letter`; every `forbid` entry matches the long-name pattern; `exit.usage.class` equals the set of the per-runtime numbers (checked in code, not in schema).

### 1.11 The standard flag table

Types are the family's; value-name grammar and list syntax belong to ARGS-VAL. "Short" blank means none and `-x` is not to be added.

| Name | Type | Meaning | Short | Scope | Forbidden synonyms |
|---|---|---|---|---|---|
| `--help` | bool | print help and exit 0; means only help | `-h` | root and every command | `-?`, `/?`, `--usage` |
| `--version` | bool at root | one line `NAME SEMVER` (UX-CLI-08) | `-V` | root only | `-v` for version |
| `--verbose` | count | more detail on the same output, never a different shape | `-v` | global | `--debug` for verbosity, `--trace` |
| `--quiet` | bool | less output, errors still print | `-q` | global | `--silent` |
| `--log-level` | enum error\|warn\|info\|debug\|trace | diagnostic log threshold | `-l` | global | `--loglevel`, `--log` |
| `--format` | enum plain\|json | stdout report format; no short | none | global | `--output-format`, `--message-format`, `--machine`, `--porcelain` |
| `--json` | bool | alias of `--format json` (UX-AGENT-02) | none | global | `--json FILE` as an input (UX-AGENT-02) |
| `--color` | enum auto\|always\|never | colour policy | none | global | `--no-color` as the only form, `--colour` |
| `--output` | path | destination of the primary produced artifact: file or directory, documented per command | `-o` | command | `--out`, `--out-dir`, `--outdir` |
| `--force` | bool | override a protective refusal; names what is lost (UX-ACT-17) | none | command | `--yes` for a refusal; `-f` |
| `--yes` | bool | accept a prompt; exists only where a prompt exists (UX-ACT-17) | `-y` | command | `--assume-yes`, `--non-interactive`, `--confirm` |
| `--dry-run` | bool | compute and print the plan, write nothing, exit 0 | `-n` | command | `--what-if`, `--noop`, `--simulate` |
| `--check` | bool | read-only verify; non-zero when work is pending; never writes | none | command | `--verify-only` |
| `--offline` | bool | no network access | none | global | `--no-network` |
| `--locked` | bool | lock must not change; fail otherwise (Cargo semantics) | none | global | `--immutable` |
| `--frozen` | bool | `--locked` and `--offline` (Cargo semantics) | none | global | ocx's current meaning (exempted) |
| `--config` | path | the tool's own configuration file | `-c` | global | `--config` for a project file |
| `--project` | path | the project or workspace config file | none | global | `--manifest-path` for the same file |
| `--global` | bool | select the global scope over the project scope | `-g` | global | `--user`, `--system` |
| `--jobs` | int | parallel workers, 0 = all logical cores | `-j` | global or command | `--threads`, `--concurrency`, `--parallel`, `--workers` |
| `--timeout` | float seconds, suffix-free name | per-operation limit, unit in help (Azure: "ALWAYS put the expected units in the help text") | none | command | `--timeout-ms` unless the unit is the point |
| `--platform` | string `os/arch[/variant]` | target platform | `-p` | command | `--arch`, `--os` as a pair |
| `--root` | path | filesystem root of the tree to act on, default `.` | none | command | `--repo` as a path, `--repo-root`, `--dir`, `--base-dir`, `--cwd` |
| `--repo` | string `OWNER/REPO` | forge repository slug only | none | command | `--repository` for a slug |
| `--registry` | string `HOST` | registry host | none | global or command | `--registry HOST/PATH` |
| `--identifier` | string | package identifier | `-i` | command | `--id`, `--ref` |
| `--only` / `--skip` | list | select or drop named items; item namespace stated in help | none | command | `--include`/`--exclude` for item names |
| `--must-only` | bool | narrow the gate to MUST findings (scripts) | none | command | `--strict` in the same script |
| `--strict` | bool | promote advisory findings to blocking | none | command | `--must-only` in the same script |
| `--self-test` | bool | run the program over bundled fixtures | none | scripts | `--selftest`, `--test` |
| `--today` | `YYYY-MM-DD` | clock override for date-dependent checks | none | scripts | `--now`, `--date` |
| `--baseline` | path | golden file; `--update` rewrites it, `--check` compares | none | scripts | `--baseline` as a number |

Reserved short letters (the `[[short]]` rows): `-h` `-V` `-v` `-q` `-o` `-j` `-l` `-c` `-g` `-n` `-y` `-p` `-i` are bound as above. Unassigned family-wide (parse error if used): `-f` `-d` `-x` `-z` `-W`. Forbidden bindings: `-h` for anything but help; `-v` for version; `-V` for anything but version; `-o` for a format; `-?`. Tool-local registered letters (one meaning per tool, listed in that tool's registry): ocx `-m -r -s -u`, grim `-k -u`. `-W` follows POSIX (vendor-reserved).

Where this changes shipped surface (all additive or deprecate-then-remove):

| Tool | Change | Kind |
|---|---|---|
| ocx | `--group` loses `-g` below root; remove C02 exemption | breaking, deprecation window |
| ocx | `package create` drops `-f`; `--threads -j` -> `--jobs`; `--export-file` kept only as an auxiliary writer | breaking, window |
| ocx | add `--locked` (= `lock --check` semantics) globally; `--frozen` stays exempted | additive |
| ocx | `--version`/`-V` accepted at the root (already UX-CLI-08) | additive |
| grim | `--config` -> `--project`; `-n/--name` -> `--name` with no short, `-n` -> `--dry-run`; add `-v`, `-q`, `-l`, `-y`, `-j` where the long exists | mixed |
| grim | `fetch --description` -> `--with-description`; `fetch --vendor` -> `--client` | breaking, window |
| scripts | `--repo` path -> `--root`; float `--baseline` -> `--baseline-rate`; `--json FILE` -> `--from-json`; `--update`/`--check` booleans; `text` word accepted beside `plain` for one minor | breaking inside the catalog only |
| mirror, indexer, indexbot | `--out-dir` -> `--output`; `--concurrency` -> `--jobs`; `--pr` -> `--pr-number`; `--host [addr]` -> `--listen` | breaking, window |

### 1.12 How `surface_lint` reads the registry

`surface_lint` is the proposed checker. It never executes target tools with side effects; it consumes a normalized surface and the registry and prints one finding per violation with the rule id.

Surface extractors (one per runtime, same row shape `{tool, path, long, short, kind, type, scope, repeat, help}`):

- Rust clap: `<bin> --help` recursive walk (as measured in 1.1), or the `cli.json` golden if the tool ships one (ocx does: `schema_version: 1`, `args[]` with `long`, `short`, `value.type`, `global`, `conflicts`, `help`).
- Python argparse: AST walk of `add_argument` (the Appendix extractor).
- TypeScript commander: parse `.option(` and `new Option(`; or `<bin> --help` walk.

Algorithm (all checks are set operations, no heuristics):

```text
load registry R (tomllib) -> validate against schema; build maps byName, byShort
for each row r in surface:
  FAMV-01 r.long in R.forbid-of-any-flag          -> finding "use <canonical>"
  FAMV-02 r.long in byName and type(r) != R.type  -> finding (1.4 table)
  FAMV-03 r.short != "" and byShort[r.short].policy != "bound" or long differs -> finding
  FAMV-04 same name, two types inside one tool    -> finding unless [[exception]]
for each [[exception]]: if no row matches `where`, finding "stale exception"
for each [[retired]]: probe `<bin> <where> <spelling>`; exit must be in exit.usage.class
```

The retired probe is the only step that runs the tool, and only with an argument the tool must reject.

## Normative guidance candidates

Rule ids `FAMV-nn` are proposals; promote to the existing prefixes (`UX-CLI`, `UX-AGENT`) on adoption. Severity is a suggestion.

1. **FAMV-01 One registry file.** Every repository that ships a CLI pins its vocabulary in `flag-registry.toml` at the repository root with `schema_version = 1`.
   - Rationale: a table nobody can parse cannot gate a PR.
   - Verify: file exists, parses, validates against the schema in 1.10.
   - Class: deterministic. Probe: schema lint. Algorithm: `tomllib.load` -> JSON Schema 2020-12 validate with `additionalProperties:false`; check `[[flag]].name` unique and `[[short]].letter` unique; fail on any error. (MUST)

2. **FAMV-02 One meaning per long name across the family.** A long flag named in the family table has the registered type and meaning on every command of every tool.
   - Rationale: agents copy flags between tools (ocx `--config` vs grim `--config`).
   - Verify: surface diff against the registry.
   - Class: deterministic. Probe: static source parse or help walk. Algorithm: extract rows; for each row whose `long` is in `byName`, compare `type`; mismatch is a finding; same `long` with two types in one tool is a finding unless `[[exception]]`. (MUST)

3. **FAMV-03 Forbidden synonyms never appear.** None of the registered `forbid` spellings exists as a flag or hidden alias.
   - Rationale: two spellings for one concept double the surface an agent must guess among (`--threads`/`--jobs`).
   - Verify: grep over the extracted `long` column.
   - Class: deterministic. Probe: help walk. Algorithm: `set(row.long) & set(all forbid)` must be empty; retired spellings registered in `[[retired]]` are the only allowed hidden aliases. (MUST)

4. **FAMV-04 Short letters are registered or absent.** Every short flag in the surface appears in `[[short]]` with `policy = "bound"` and the same long name, or in the tool's local list with one meaning.
   - Rationale: `-g` meaning `--global` and `--group` is the measured failure (UX-CLI-12).
   - Verify: surface shorts minus registry.
   - Class: deterministic. Probe: help walk, `cli.json`. Algorithm: `for r in rows: if r.short: assert byShort[r.short].long == r.long or r in tool_local`. Also assert no two rows in one tool share a short with different longs (the `no-duplicate-short-characters` check). (MUST)

5. **FAMV-05 `-h` is help only, `-V` is version only, `-v` is never version.**
   - Rationale: GNU, clig.dev and Fuchsia agree `-h` is help; clig.dev calls `-v` ambiguous, so the family fixes it.
   - Verify: no row binds `-h` except `--help`, `-V` except `--version`, `-v` except `--verbose`.
   - Class: deterministic. Probe: help walk. Algorithm: three set lookups on the `short` column. (MUST)

6. **FAMV-06 No short on `--force`; `-f` is unassigned.**
   - Rationale: a destructive override should be spelled out (Fuchsia: irreversible commands long names only); ocx binds `-f` in 1 of 6.
   - Verify: no row `long == --force` has a short; no row binds `-f`.
   - Class: deterministic. Probe: help walk. Algorithm: filter rows. (SHOULD)

7. **FAMV-07 `-o` is a destination, never a format; format is `--format` with no short.**
   - Rationale: kubectl `-o json` is the dominant agent habit; binding `-o` to a path makes the wrong call fail loudly.
   - Verify: any row with `short == o` has `long == --output` and a path type.
   - Class: deterministic. Probe: help walk. Algorithm: assert `type(r) in {path}` and `long == --output`; assert `--format` has no short. (MUST)

8. **FAMV-08 One type per flag name inside a tool.** A name is never boolean on one command and valued on another (grim `--description`, `--version`).
   - Rationale: the caller cannot tell if the next token is an argument.
   - Verify: group rows by `(tool, long)`; at most one type, except root-scope `--version`.
   - Class: deterministic. Probe: help walk with `<VALUE>` detection. Algorithm: type set size > 1 is a finding. (MUST)

9. **FAMV-09 `--config` is the tool's configuration file; `--project` is the project file.**
   - Rationale: ocx and grim currently use `--config` with opposite scope, and grim's `GRIM_CONFIG` env means something else again.
   - Verify: `--config` help text and value file kind match the registry; env var stem equals flag stem and meaning.
   - Class: deterministic for the name and env stem (surface diff + env table); judgment for the meaning (see FAMV-30). (SHOULD)

10. **FAMV-10 `--json` is reserved as the output alias and never takes a value.**
    - Rationale: UX-AGENT-02; `repo_card_check.py:338` uses `--json FILE` as an input and agents pass nothing.
    - Verify: `--json` rows are boolean; `--json` prints the same stdout as `--format json`.
    - Class: deterministic. Probe: help walk plus byte diff. Algorithm: assert type bool; run both invocations on the same read-only command and `cmp`. (SHOULD)

11. **FAMV-11 `--format` enum word for the human format is `plain`.**
    - Rationale: ocx, grim, mirror use `plain`; 14 scripts use `text`.
    - Verify: `choices` of `--format` equals `{plain, json}` or accepts `text` as a documented alias for one minor.
    - Class: deterministic. Probe: AST `choices=`, `--help` possible values. Algorithm: compare the set to `R.flag("--format").values`. (SHOULD)

12. **FAMV-12 `--force` help names what is lost and never mentions consent.**
    - Rationale: UX-ACT-17; all 14 measured help lines already comply in meaning.
    - Verify: help line of every `--force` matches `\b(overwrite|replace|delete|remove|discard|move|ignore)\b` and contains none of `\b(prompt|consent|trust|confirm|hook|yes)\b`.
    - Class: deterministic for the pair of regexes; judgment for "names what is lost". (MUST)

13. **FAMV-13 `--yes` exists only where a prompt exists.** A command without a prompt declares no `--yes`.
    - Rationale: UX-ACT-17; a no-op `--yes` teaches agents that the flag is always safe to add.
    - Verify: commands with `--yes` in the surface are in the registry's `prompts` list or the inventory TSV (UX-ACT-12..17).
    - Class: deterministic. Probe: surface diff against the action inventory. Algorithm: `{cmd with --yes} - {cmd with a prompt}` empty. (SHOULD)

14. **FAMV-14 `--dry-run` previews and exits 0; `--check` verifies and exits non-zero on drift.** They are two names with two exit semantics.
    - Rationale: ocx `update --check` exits 65 when a pin would move; `--dry-run` never does.
    - Verify: run `<cmd> --dry-run` on a fixture: exit 0, no file written; `<cmd> --check` on a stale fixture: exit in the tool's data-error code.
    - Class: deterministic. Probe: fixture run with before/after `find -newer` or hash of the tree. Algorithm: hash tree, run, hash tree, assert equal and `rc` per flag. (MUST)

15. **FAMV-15 `--check` and `--update` are booleans; the file they act on is `--baseline PATH`.**
    - Rationale: `comment_census`, `linkage_check` bind `--update BASELINE`/`--check BASELINE` while 5 other tools use them as booleans.
    - Verify: rows named `--check`/`--update` have `type == bool`.
    - Class: deterministic. Probe: AST (`action=store_true` vs none). Algorithm: flag declarations with a value are findings. (MUST)

16. **FAMV-16 `--jobs` is the parallelism flag; `-j` is its short.**
    - Rationale: GNU make `-j`, Cargo `-j`; ocx binds `-j` to the narrower `--threads`.
    - Verify: no row named `--threads`, `--concurrency`, `--parallel`, `--workers`.
    - Class: deterministic (covered by FAMV-03, listed so the table row is not lost). (SHOULD)

17. **FAMV-17 `--output` for the primary result, `<noun>-dir` or `<noun>-file` for auxiliary ones.**
    - Rationale: `--out`, `--out-dir`, `--export-file` all name the primary destination in some tool.
    - Verify: rows ending `-dir`/`-file` name an auxiliary noun registered in the tool's list; `--out*` absent.
    - Class: deterministic for the forbidden set; judgment for "primary vs auxiliary" (reading heuristic: the flag whose absence makes the command print to stdout is the primary one). (SHOULD)

18. **FAMV-18 `--root PATH` is the tree root; `--repo` is a slug.**
    - Rationale: `--repo` is a path in 2 scripts and a slug in 2 more.
    - Verify: `--repo` default or metavar matches `OWNER/REPO`; `--root` is `type=Path`.
    - Class: deterministic. Probe: AST `metavar`/`type`. Algorithm: `--repo` metavar must equal `OWNER/REPO`; `--root` must be `Path`. Only 4 of 18 `--root` declarations are `Path` today. (SHOULD)

19. **FAMV-19 `--locked` = lock unchanged; `--frozen` = locked and offline.** Any divergence is an `[[exception]]` with an ADR.
    - Rationale: Cargo defines both; agents transfer them (`--frozen` "Equivalent to specifying both `--locked` and `--offline`").
    - Verify: help text of `--frozen` mentions both words, or an exception exists.
    - Class: deterministic for the exception presence; judgment for semantics (reading heuristic: does a run with `--frozen` still reach the network?). (SHOULD)

20. **FAMV-20 One gate direction per script.** A script declares `--must-only` or `--strict`, not both, and its docstring names the default.
    - Rationale: opposite polarity (scripts audit drift 2).
    - Verify: AST `add_argument` set intersection; docstring regex `fails on (MUST|MUST and SHOULD)`.
    - Class: deterministic. (SHOULD)

21. **FAMV-21 Retired spellings exit with the runtime's usage code and name the replacement.**
    - Rationale: an agent follows the error literally; both measured tools do it.
    - Verify: for each `[[retired]]`, run it; exit in `exit.usage.class`; stderr contains `replacement`.
    - Class: deterministic. Probe: invoke with the retired flag and a dummy value. Algorithm: `rc in R.exit.usage.class and R.replacement in stderr`. (MUST)

22. **FAMV-22 Usage exit is read as a class, never a bare number.** Wrappers compare against `exit.usage.class` from the registry.
    - Rationale: resolves PY-CLI-05 against EXIT-03 without editing either.
    - Verify: `grep -rn "== 64\|== 2" wrappers/` hits are justified by a registry read.
    - Class: deterministic (grep) with a judgment tail. (SHOULD)

23. **FAMV-23 Env var stem equals flag stem.** `GRIM_<FLAG>`/`OCX_<FLAG>` upper-snake of the long name; `NO_<X>` for negatives (IC-13).
    - Rationale: grim `--log-level` -> `GRIM_LOG`, `--config` -> `GRIM_CONFIG` with another meaning.
    - Verify: registry `env` column vs surface `env`.
    - Class: deterministic. Probe: `cli.json` `env` field or `#[arg(env)]`. (SHOULD)

24. **FAMV-24 Exceptions are permanent, decided and checked for staleness.** Every `[[exception]]` has `reason` and `adr`; an exception matching no surface row reds.
    - Rationale: ocx `exemptions.toml` already works this way.
    - Verify: schema + the staleness loop in 1.12.
    - Class: deterministic. (MUST)

25. **FAMV-25 Registry JSON derivative is in sync.** `flag-registry.json` equals `surface_lint --emit-json` output of the TOML.
    - Rationale: the TypeScript indexer reads JSON.
    - Verify: `diff`.
    - Class: deterministic. Probe: schema diff. (MUST)

26. **FAMV-26 Terms table: one canonical word per domain term.** The glossary rows in 1.9 (`path`, `schema_version`, `registry`, `repository`, `kind`, `client`, `vendor`) are the only spellings in flag names, JSON keys and help text.
    - Rationale: `page`/`where`/`file` for the location key.
    - Verify: grep of JSON samples for forbidden keys.
    - Class: deterministic for JSON keys (sample validation: object keys vs `[[term]].forbid`); judgment for prose. (SHOULD)

27. **FAMV-27 New short letter = registry PR first.** A diff adding a short must change `flag-registry.toml` in the same commit.
    - Rationale: kubectl: "update this list when adding new short flags".
    - Verify: `git diff` touches both.
    - Class: deterministic. Algorithm: `git diff --name-only base` intersects the CLI source and the registry; fail if only the former. (SHOULD)

28. **FAMV-28 Value names are SHOUTY_SNAKE and one per concept.** Path-typed values use `PATH` unless the help names a stricter kind (`DIR`).
    - Rationale: ocx path flags carry `PATH` 31, `FILE` 3, `DIRECTORY` 4, `DIR` 2.
    - Verify: `value_name` column against registry.
    - Class: deterministic. Defer grammar to ARGS-VAL. (SHOULD)

29. **FAMV-29 Reuse beats invention.** Before adding a flag, search the registry and a surface grep across sibling tools for the concept.
    - Rationale: Azure authoring ("reuse their names"), kubectl ("do not use different flag names for the same semantic purpose").
    - Verify: for a new `--x`, `grep -rn "\-\-<synonym>" <sibling repos>` over the registry's concept synonyms.
    - Class: judgment. Reading heuristic: "name the verb and noun of the new flag in two words; does a registered flag already carry that pair?" The reviewer answers yes/no with the registry row. (SHOULD)

30. **FAMV-30 Opposite-scope pairs get one name per scope.** Two flags selecting the tool's own settings and the project's settings are `--config` and `--project`, never the same word with a qualifier in help.
    - Rationale: ocx `--project` is grim `--config`.
    - Verify: read each scope-selecting flag and answer "whose file is this".
    - Class: judgment. Heuristic: the "whose file" question, answered `tool` or `project` for every file-path flag; any answer that differs for the same flag name across tools is a finding. (SHOULD)

## AI-agent angle

What an LLM gets wrong when designing the interface:

| Mistake | Why | Smallest mechanical check |
|---|---|---|
| Invents a new synonym (`--threads`, `--out`, `--workers`) because its training data has three tools that spell it three ways | The model averages across ecosystems; the family needs one | FAMV-03: `set(long) & forbid` is non-empty |
| Adds a short letter to every flag, usually `-f` for force, `-n` for name, `-p` for path | Short letters are cheap to type and the model mimics `git`/`rm -f` | FAMV-04 and FAMV-06 against `[[short]]` |
| Binds `-o` to format (`-o json`) | kubectl and `az -o` habit | FAMV-07 type assertion |
| Reuses `--version` or `--description` as a value flag on a subcommand | Natural English, ignores the root boolean | FAMV-08 type-set check |
| Declares `--yes` on a command with no prompt, or lets `--force` skip the prompt too | "Make it non-interactive" reflex | FAMV-13 against the prompt inventory; FAMV-12 regex |
| Writes `--json FILE` as an input | Reads the name as "JSON-related" | FAMV-10 asserts bool type |
| Declares `--config` for whatever file the command reads | `--config` is the most common word | FAMV-09 and FAMV-30 |

What an LLM gets wrong when calling:

| Mistake | Why | Smallest mechanical check |
|---|---|---|
| Copies a flag between tools (`ocx --frozen` meaning Cargo's, `grim --config` as ocx's) | Same name, different meaning | registry diff of the two tools' rows for that name; surface_lint reports any flag in both tools with different `type` or `meaning` |
| Tries `-v` for version, `-f` for force, `-n` for dry-run | Short letters guessed | `ocx -n` / `grim -f` returns the usage class; wrapper reads `exit.usage.class` |
| Treats 2 as "findings" or 64 as "bad data" | Reads the bare number from a different tool | FAMV-22 grep; the registry gives the class |
| Retries a retired spelling after a usage error | Reads the exit as transient | FAMV-21: stderr contains the replacement, and an agent skill tells it to apply the replacement before retrying |
| Passes `--format json` after the subcommand | Global-flag position (UX-CLI-12) | `cli_matrix.py --only global` |
| Assumes `--check` writes nothing and `--dry-run` fails on pending work | The two are swapped in some tools (ansible `--check` is a dry-run) | FAMV-14 fixture run asserts both |

## Contested / evolving

- **`--quiet` vs `--silent`.** GNU says each "should accept" the other as a synonym ([GNU Option Table](https://www.gnu.org/prep/standards/html_node/Option-Table.html)); clig.dev, kubectl, Cargo have `--quiet` only; .NET notes "existing apps sometimes use Silent". The family bans `--silent`. Trend: one name wins in new tools (as of 2026-12-11).
- **`-v` verbose vs version vs level.** clig.dev leaves it open ("can often mean either verbose or version"); kubectl `-v` takes a level; Cargo repeats it; .NET `-v` is `--verbosity` and bare `-v` is diagnostic. The family picks Cargo's repeatable boolean because both ocx and mirror already bind it as verbose; changing it later is breaking.
- **`-n` for dry-run.** clig.dev and make say dry-run; kubectl says namespace. The family follows clig.dev; the cost is that an agent trained on kubectl passes `-n staging` and gets an unknown-value error. The mitigation is a clear usage error, not a different letter.
- **`-y` for `--yes` against "long names for irreversible".** Fuchsia says avoid short aliases for irreversible commands; Azure CLI has `--yes/-y` implied by its `confirmation` argument. The family allows `-y` because `--yes` consents to a prompt, not an override. If a project's prompt guards a destructive action, drop the short.
- **TOML vs JSON for the registry.** ocx, Cargo and Python tooling all favour TOML for hand-authored config; JSON wins on non-Python/Rust runtimes. Trend (as of 2026): TOML authored plus generated JSON is the dominant shape (ocx `exemptions.toml` plus `cli.json`).
- **One usage code vs a class.** sysexits is "deprecated and retained only for compatibility" ([sysexits(3)](https://man.freebsd.org/cgi/man.cgi?query=sysexits&sektion=3)); Fuchsia says "Don't rely on specific non-zero values" beyond 0 and 1 ([Fuchsia](https://fuchsia.dev/fuchsia-src/development/api/cli)). The family keeps the sysexits table but reads usage as a class; if the language rules move to a single number, the registry's `class` collapses to one entry with no other edit.
- **`--jobs 0`.** ocx defines 0 as all logical cores ("GNU Parallel convention"); Cargo says "Should not be 0" and uses negative numbers for "cores plus N" ([Cargo build](https://doc.rust-lang.org/cargo/commands/cargo-build.html)). The registry records the ocx convention; copying a Cargo habit into an ocx tool needs a check that 0 is accepted.
- **ocx `--frozen`.** ocx's help says "Unlike `--offline` and Cargo's `--frozen`, the network stays reachable for known content". Renaming it breaks users; exempting it is the cheaper course until a rename is scheduled.
- **Era note.** The .NET pages cited were updated 2025-12-23 and 2026-01-27; older System.CommandLine tutorials predate the current `Recursive` global-option API and should be treated as historical.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://www.gnu.org/prep/standards/html_node/Option-Table.html | GNU Coding Standards, table of standard long option names | undated, current GNU standards | the oldest standard long-flag table; `--quiet`/`--silent`, `-f`, `-n`, `-j` |
| https://www.gnu.org/prep/standards/html_node/Command_002dLine-Interfaces.html | GNU Coding Standards, command-line interface rules | undated, current | "spelled precisely `--verbose`"; consistency across programs |
| https://github.com/kubernetes/community/blob/master/contributors/devel/sig-cli/kubectl-conventions.md | kubectl conventions: 21-letter short-flag table, naming rules | master branch, fetched 2026-12-11 | the only published short-letter table with noted conflicts and deprecations |
| https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/standard-cmdlet-parameter-names-and-types?view=powershell-7.6 | PowerShell standard parameter names hub | updated 2025-05-20 | states the consistency requirement |
| https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/activity-parameters | PowerShell activity parameters: Force, Quiet, Strict, Timeout, ... with types | updated 2025-05-20 | `Force` "does not allow security to be compromised" |
| https://clig.dev/ | Command Line Interface Guidelines, standard flags and precedence | living, fetched 2026-12-11 | the standard-flag list, "-h should only mean help", flag/env/config precedence |
| https://learn.microsoft.com/en-us/dotnet/standard/commandline/syntax | System.CommandLine syntax overview | updated 2025-12-23 | reserved help aliases, global options via `Recursive`, option/argument order |
| https://learn.microsoft.com/en-us/dotnet/standard/commandline/design-guidance | System.CommandLine design guidance | updated 2026-01-27 | short-form alias reservations (`-i -o -v`), `--verbosity` five levels, pluralization |
| https://fuchsia.dev/fuchsia-src/development/api/cli | Fuchsia CLI guidelines and rubric | living, fetched 2026-12-11 | "avoid short flags", aliases consistent across the CLI, exit codes |
| https://nix.dev/manual/nix/latest/development/cli-guideline | Nix CLI guideline | manual latest | noun-verb, no abbreviations; notes it gives no short-flag or standard-flag table |
| https://github.com/Azure/azure-cli/blob/dev/doc/authoring_command_modules/authoring_commands.md | Azure CLI authoring commands | dev branch | argument name reuse, avoid bare `name`, `--yes/-y`, `--no-wait` |
| https://github.com/Azure/azure-cli/blob/dev/doc/command_guidelines.md | Azure CLI command guidelines | dev branch | no units in argument names, avoid duplicate arguments for one thing |
| https://github.com/salesforcecli/eslint-plugin-sf-plugin | eslint-plugin-sf-plugin 3.0.4 rule list | 3.0.4, 2026 | 46 flag-lint rules; the executable form of a flag registry |
| https://raw.githubusercontent.com/salesforcecli/eslint-plugin-sf-plugin/main/src/rules/dash-o.ts | `dash-o` rule source | main, fetched 2026-12-11 | the only place the reason for the rule is written ("usually used by target-org") |
| https://raw.githubusercontent.com/salesforcecli/eslint-plugin-sf-plugin/main/src/rules/dash-h.ts | `no-h-short-char` rule source | main | "-h is reserved for help" |
| https://raw.githubusercontent.com/salesforcecli/eslint-plugin-sf-plugin/main/src/rules/no-json-flag.ts | `no-json-flag` rule source | main | base class owns `--json`; family forbids redeclaring it |
| https://pubs.opengroup.org/onlinepubs/9799919799/basedefs/V1_chap12.html | POSIX.1-2024 utility syntax guidelines | Issue 8, 2024 | single-character options, `-W` vendor reserved, `--`, `-` operand |
| https://doc.rust-lang.org/cargo/commands/cargo-build.html | Cargo build manual | current stable docs | `--locked`, `--frozen`, `--offline`, `-j`, `-v`, `-q`, `--message-format` |
| https://man.freebsd.org/cgi/man.cgi?query=sysexits&sektion=3 | sysexits(3) | FreeBSD man | codes 64, 65, 69, 75, 78 and the "deprecated" notice |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/ (scripts-and-secondary-clis.md, ocx-argument-surface.md, grim-argument-surface.md) and `crates/ocx_schema/tests/golden/cli.json`, `crates/ocx_schema/contract/exemptions.toml` in ocx | internal fleet audits and artefacts | 2026-12-09 to 2026-12-11 | the measured baselines this document extends |
