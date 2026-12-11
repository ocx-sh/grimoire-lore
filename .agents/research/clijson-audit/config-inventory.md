---
title: "clijson config inventory: what the catalog already decides about CLI arguments and JSON documents"
agent: sonnet worker (workflow clijson, step config-inventory)
model: sonnet
date: 2026-12-11
scope: >-
  skills/ux-cli, skills/ux-agent-interfaces, every rules/*.md and skills/*-reference file that names
  flags, argv parsers or JSON design; artifact conventions; rule-ID prefix census; a light read-only
  probe of the two installed fleet CLIs (ocx 0.6.8, grim 0.16.0) to test the "fleet is inconsistent"
  hypothesis. Not in scope: a full fleet audit (other tools untouched).
method: >-
  Every number below carries the command that produced it, inline. Repo root is
  /home/mherwig/dev/ocx-sh/grimoire-lore (HEAD 59a7a47). File lists come from `git ls-files`/`git grep`.
  Fleet probes ran the installed binaries with `HOME=<empty tmp dir> NO_COLOR=1`, closed to the repo
  (read-only commands only: --help, -h, --version, about, version, context, status, search --limit
  --offline). Installed binaries lag source HEAD: ocx 0.6.8 vs source v0.6.8-152 (2026-12-11), grim 0.16.0 vs
  source v0.17.1-22 (2026-12-10). Where they could differ I grepped source HEAD too and say so.
---

# 1. Verdict on the hypothesis

The hypothesis holds, and is stronger than stated. Measured on two binaries:

- The two Rust CLIs emit **different JSON error envelopes** and neither matches what the catalog pins (section 5.2).
- `ocx` machine-output flags are root-only; `grim` has them global (section 5.1).
- The catalog **contradicts itself** on the envelope (Rust CLI-04 vs Swift SW-CLI-29 / C# CS-JSON-19) and on the usage exit code (Python PY-CLI-05 vs all others) (section 3.4).
- The catalog's own 14 `--format json` check scripts violate its own `schema_version` rule (section 5.4).

Where the measurement does NOT support the diagnosis: flag naming inside the catalog's own scripts is consistent (0 underscore flags), `--format`/`--color`/`--offline`/`--log-level`/`-g` recur with the same names across `ocx` and `grim`, and both exit 64 on a bad flag. Section 6 lists these.

# 2. Inventory of what exists (path, size, activation, normative digest)

Sizes are bytes: `wc -c <path>`. Activation is the rule `paths:` glob or the skill `description` trigger.
Counts of IDs: `grep -E '^\| *<PREFIX>' <file> | wc -l`. Severity from the last table column.

## 2.1 ux-cli (skill, `claude.user-invocable: "false"`, requires ux-quality-reference)

Path `skills/ux-cli/SKILL.md` 15517 B, 158 lines. Activation: description trigger ("help text, usage or error message, version flag, typo suggestion, progress spinner, NO_COLOR ..., install script output, or a command that deletes, overwrites or publishes"). Explicitly excludes exit-code tables, stream routing, JSON output.
References (each rows `ID | rule | rationale | verification | severity`):

| File | Bytes | IDs (severity) |
|---|---|---|
| references/help-and-recovery.md | 19552 | UX-CLI-01 MUST bare invocation prints usage, no REPL/stdin/network; UX-CLI-02 MUST help needs no config, `-h` never another flag; UX-CLI-03 SHOULD group with no subcommand behaves like missing required arg; UX-CLI-04 SHOULD headline command in first 5 rows; UX-CLI-05 SHOULD Examples block 2-5 root lines; UX-CLI-06 SHOULD root `-h` <= 60 lines; **UX-CLI-07 SHOULD one verb per meaning per level (never `update`+`upgrade`, `remove`/`delete`/`rm`, `create`/`new`, `list`/`ls` without stated difference; groups are nouns, leaves verbs)**; UX-CLI-28 SHOULD bare = `-h` on stdout exit 0; UX-CLI-08 MUST `--version` one line `NAME SEMVER`, exit 0, no stderr, no network; UX-CLI-09 MUST unknown command prints 1-3 nearest names, exit USAGE; UX-CLI-10 MUST dispatcher never prints install hint from a typo; UX-CLI-11 MUST never run a guessed/prefix-matched command (keep clap `infer_subcommands`/`infer_long_args` off); **UX-CLI-12 MUST every documented global flag works before and after the subcommand with the same meaning; no short flag names a different long flag below the root**; UX-CLI-13 MUST one completion generator, stdout script only; UX-CLI-30 SHOULD completion registration per `shell-integration` |
| references/first-run.md | 13282 | UX-CLI-14 MUST installer last line = headline command; UX-CLI-15 MUST missing config message names what/where/fix; UX-CLI-16 MUST every printed command line pinned by a test that appends `-h`; UX-CLI-17 SHOULD one next-step line; UX-CLI-18 SHOULD actionable condition on success path is a `warning:` line; UX-CLI-19 SHOULD first-run script with budgets; UX-CLI-31 SHOULD cargo-dist `install-success-msg` |
| references/terminal-output.md | 18372 | UX-CLI-20 MUST logs/parser output share colour decision; UX-CLI-21 MUST animate only on TTY; UX-CLI-29 SHOULD one animation opt-out; UX-CLI-27 CONSIDER `FORCE_COLOR`; UX-CLI-22 MUST state colour = 16 ANSI slots; UX-CLI-23 SHOULD colour never alone; UX-CLI-26 MUST no accessibility claim without screen-reader test; UX-CLI-24 MUST TUI action = subcommand; UX-CLI-25 SHOULD linear TUI mode; **UX-TEXT-05 MUST one error shape `error:` / `note:` / `help:`**; UX-TEXT-07 MUST no timestamp/level/module path/stack at default verbosity; UX-TEXT-12 MUST never invent an error code; UX-TEXT-23 SHOULD ASCII punctuation |
| references/destructive-commands.md | 16962 | UX-ACT-12 MUST T1/T2 refuse by default with `Try:`/`Override:`; UX-ACT-13 MUST `--dry-run` writes nothing, same refusal; UX-ACT-14 MUST T3 typed name or `--confirm=NAME`; UX-ACT-15 MUST one line per changed item; UX-ACT-16 MUST (new commands) idempotent; **UX-ACT-17 MUST `--force` means only "override a protective refusal"; `--yes` is the prompt skip; consent has its own flag** |
| checks/cli_matrix.py | 30039 | options: `--bin --usage-code --only --headline --forwarding --flag-values --completion-cmd --log-cmd --anim-cmd --anim-optout --probe --decorative-allow --inventory --workdir --must-only --self-test`; checks `bare help groups shape version typo global completion color anim palette net act`. Command: `python3 -I skills/ux-cli/checks/cli_matrix.py --help`. Matrix does not run UX-CLI-14 to 19, 23 to 27. |

Totals: 31 UX-CLI + 4 UX-TEXT + 6 UX-ACT rows = 41 (`grep -E '^\| *UX-(CLI|TEXT|ACT)-[0-9]+' skills/ux-cli/references/*.md | wc -l`). SKILL.md pins: root `-h` <= 60 lines, prefixes `error:`/`note:`/`help:`/`warning:`/`next:`/`Try: `/`Override: `, project files `flag-values.tsv`, `decorative-colour.allow`, `no-next-step.txt`. Of the 41 rows, only UX-CLI-07, 09, 11, 12 and UX-ACT-17 touch argument vocabulary or grammar. **The skill decides about 5 argument-design questions in 41 rows.**

## 2.2 ux-agent-interfaces (skill, requires ux-quality-reference)

Path `skills/ux-agent-interfaces/SKILL.md` 16041 B, 134 lines. Activation: description ("building or reviewing an MCP server or tool, a CLI's JSON output mode, an SDK or editor extension that parses a CLI's JSON ...").

| File | Bytes | IDs |
|---|---|---|
| references/machine-output.md | 23582 | UX-AGENT-01 MUST format flag works before/after subcommand, byte-identical (clap `global = true`); UX-AGENT-02 SHOULD `--format json` canonical, `--json` alias on every command; UX-AGENT-03 MUST exactly one JSON document on stdout on every exit path, usage errors included; **UX-AGENT-04 MUST top-level integer `schema_version` on success AND error, JSON Schema per report, non-additive change bumps it**; UX-AGENT-05 MUST consumers ignore unknown fields; UX-AGENT-06 MUST list bounded by default with `total`, `truncated`, continuation as fields; UX-AGENT-07 SHOULD JSON Lines with discriminator (`type`/`event`/`reason`) and terminal event; (UX-AGENT-08 does not exist: ID gap); **UX-AGENT-09 MUST error has class slug (closed vocab: `invalid_input not_found unauthorized conflict rate_limited timeout unavailable policy internal`), exit code, `retryable` boolean sent as false too, `retry_after_seconds`, `message`, `hint`; spelling follows the language set's envelope**; UX-AGENT-10 MUST retryable only when unchanged rerun can succeed (exit 75 vs 69); UX-AGENT-11 MUST network deadline, class `timeout`; UX-AGENT-12 MUST not-found vs unauthorized separate; UX-AGENT-13 MUST conflict own class, runnable hints, destructive remedy labelled "requires the owner's approval"; UX-AGENT-14 MUST no secrets/stack/raw upstream body |
| references/mcp-servers.md | 24626 | UX-AGENT-15 MUST `isError: true`; 16, 17 SHOULD; UX-AGENT-18 MUST tool names `[a-z0-9_]` 1-128; 19 SHOULD; UX-AGENT-20 MUST input schema description/required/enum/`additionalProperties:false`; 21 to 24, 26 SHOULD |
| references/tool-approval.md | 27859 | UX-ACT-18 to 26, 28 MUST; UX-ACT-27, UX-AGENT-25 SHOULD |
| checks/json_output_check.py | 12100 | options: `--success --not-found --usage --format-flag --alias-flag --timeout --classes --rust-cli04 --sentinel --must-only` + positional `cli`. Covers UX-AGENT-01, 02, 03, 04, 09, 11, 14. Command: `python3 -I skills/ux-agent-interfaces/checks/json_output_check.py --help` |
| checks/mcp_tools_check.py | 16599 | subcommands `tools`, `result`; covers UX-AGENT-15 to 22, 26; UX-ACT-20 |

Totals: 13 + 11 + 12 = 36 rows (`grep -E '^\| *UX-(AGENT|ACT)-[0-9]+' references/*.md | wc -l`). Only UX-AGENT-01 to 14 are about a CLI's JSON; **none decides a field-level question** (case, null, enum casing, timestamps, numbers, ID shape, envelope of a success document, top-level type, pagination style beyond `total/truncated`). `--rust-cli04` is a flag in the check: the check already special-cases the Rust CLI-04 envelope.

## 2.3 Language CLI-contract and data-format files (rule index + `-reference` skill)

Activation for every row is the language rule's glob (`**/*.rs`, `**/*.py`+`.pyi`, `**/*.go`, `**/*.swift`, `**/*.ts`...), reached by the routing table in the rule ("Anything that ends a process, picks an exit status, parses argv, or writes to stdout" in rules/rust-quality.md:93, rules/python-quality.md:124, rules/typescript-quality.md:124; rules/go-quality.md:146; rules/swift-quality.md:158). C# has no argv rule (it is an SDK/wrapper language here).

| Path | Bytes | Prefix: IDs relevant to argument grammar or JSON |
|---|---|---|
| skills/rust-quality-reference/cli-contract.md | 17018 | EXIT-01 to 11 (exit table, 64 usage via `try_get_matches`, EXIT-03 MUST); CLI-02 MUST under `--format json` stdout only payload; **CLI-04 MUST pinned error envelope `{"schema_version":<int>,"error":{"code":<slug>,"exit":<int>,"message":..,"retryable":<bool>,"reason"?,"forceable"?}}`, `retryable` sent as false too**; CLI-07 MUST `--color auto/always/never`; CLI-09 MUST `--yes`/`--no-input`; **CLI-10 MUST global flags (`--color --quiet --log-level --format`) in one `#[derive(Args)]` struct flattened into every subcommand**; CLI-11 MUST no secret in flag value; CLI-12 MUST `///` help text rules; CLI-13 MUST config paths from `ProjectDirs`, env vars prefixed (`OCX_`/`GRIM_`) and documented next to the flag; CLI-14 SHOULD completions generated from the same `clap::Command`; **CLI-15 SHOULD precedence flags > env > project > user > system** |
| skills/rust-quality-reference/data-and-formats.md | 19303 | DATA-FMT-01 MUST on-disk struct has literal first field `version` (closed `#[repr(u8)]` enum); DATA-FMT-02/03 MUST probe-then-dispatch; DATA-FMT-04 MUST declared strict vs tolerant per type (`deny_unknown_fields`); DATA-FMT-05 MUST no `serde(default)` on semantic fields; DATA-FMT-06 to 09 SHOULD (`non_exhaustive`, enum tagging, doc marker, fixture per version); DATA-DET-01 MUST no `HashMap` into serialization; DATA-DET-03 MUST no reliance on `serde_json` key order; **DATA-DET-04 MUST one canonicalization policy per output format covering key order, `None` omit-vs-null, empty collections omit-vs-`[]`**; DATA-DET-05/06 MUST reproducible archives; DATA-DIG-01 to 04 MUST digest format `algorithm:lowercase-hex`, reject uppercase. **Rust-only: it names serde and `#[repr]`.** |
| skills/go-quality-reference/cli-contract.md | 32482 | GO-CLI-01 to 21: 05 classify to ExitCode; 06 `SilenceErrors`/`SilenceUsage`; **GO-CLI-17 MUST global flags as root `PersistentFlags`, `TraverseChildren` unset**; GO-CLI-21 MUST every group command runnable, returns `*UsageError`; GO-CLI-16 SHOULD cobra+pflag; GO-CLI-14 MUST env var prefixed; GO-CLI-15 SHOULD precedence flags > env > project > user > system; GO-CLI-03 MUST `--format json` parse test |
| skills/python-quality-reference/cli-contract.md | 16378 | PY-CLI-01 pinned status table; **PY-CLI-05 SHOULD keep argparse exit 2 for usage errors; never subclass `ArgumentParser.error()` to remap; never emit 64/EX_USAGE from Python**; PY-CLI-06 MUST no `argparse type=bool`; PY-CLI-02 stdout = result |
| skills/typescript-quality-reference/cli-contract.md | 14099 | TS-CLI-01 table 0/1/64/65/69; TS-CLI-04 MUST `commander` `.exitOverride()` mapped to table; TS-CLI-05 MUST nonzero on `-h/--version` where exit is an authorization; TS-CLI-07 MUST machine-output flag = exactly one parseable document; TS-CLI-09 CONSIDER add machine mode |
| skills/swift-quality-reference/cli-contract.md | 58297 | SW-CLI-01 Status enum; SW-CLI-12 SHOULD exit 64 for usage via hook; **SW-CLI-28 MUST (driven CLI) `--format` (text or json), `--color`, `-q/--quiet`, `--log-level` once in `GlobalOptions: ParsableArguments`**; SW-CLI-17 MUST precedence flag, env, project, user, system, default; **SW-CLI-29 SHOULD under `--format json` envelope `{"schema_version":1,"command":"fail","exit_code":65,"error":{"kind":"data_error","message":..}}`** |
| skills/csharp-quality-reference/json.md | 51678 | CS-JSON-01 to 22 (consumer side of the ocx wire contract in `System.Text.Json`): CS-JSON-05 MUST open enum = readonly record struct (producer's `x-ocx-enum`); CS-JSON-06 allow-list success predicates; CS-JSON-08 MUST schema-required key = `required`, optional = nullable; CS-JSON-10 MUST handshake on contract integer; **CS-JSON-19 MUST error document `required` set exactly `schema_version`, `command`, `exit_code`, `error`**; CS-JSON-20 exit code authoritative over document; CS-JSON-21 classify non-zero stdout by shape (top-level `error` object + numeric `exit_code`). C#-only, consumer-only. |
| skills/code-docs-reference/surfaces.md | 18404 | SRF-01 to 03: help/schema/tool text states user contract only; SRF-03 test walks `clap`/`argparse` model and scans every rendered help text. Covers help *content hygiene*, not argument design. |
| skills/shell-integration/SKILL.md | 37218 | SH-EMIT-33 to 39 completion registration per shell (cited by UX-CLI-30) |
| skills/ux-quality-reference/actions.md | n/a | UX-ACT-01 inventory of consequential actions; UX-ACT-02 `Consequence: ` line in long help of T2/T3 |

Other JSON appearances (not design rules): rules/typescript-packaging.md (21836 B, package.json), rules/dotnet-build.md (63219 B, global.json), skills/java-quality-reference/api-and-evolution.md (JAVA-API; library API evolution, not wire JSON). They consume JSON config; none designs a document.

Counts: `git grep -c -i -E 'argparse|clap|cobra|click|System\.CommandLine|ArgumentParser|subcommand|positional|kebab' -- rules skills` top files: go cli-contract 36, help-and-recovery 23, code-docs interface_leak.py 20, surfaces.md 19, destructive-commands 15, swift cli-contract 12. JSON terms (`schema_version|serde|additionalProperties|JSON Schema|deny_unknown_fields|omitempty|RFC 3339|NDJSON|...`): csharp json.md 30, csharp language.md 28, rust data-and-formats 23, java api-and-evolution 11, machine-output.md 9.

## 2.4 Findings from the inventory

1. **No rule decides** flag spelling, short-flag allocation, boolean negation, list-value syntax, option-vs-positional, `--` and `-`, flag deprecation, or a shared vocabulary across a tool family. UX-CLI-07 (verbs) and UX-CLI-12 (global flag position, short flag stability) are the only grammar rules.
2. **No rule decides** a JSON field-level convention. DATA-DET-04 requires *a* policy but picks none; CS-JSON is consumer-only; UX-AGENT decides envelope and versioning only.
3. All argument/JSON rules live either in two non-language skills (language-neutral, binary-probed) or in language files that name `clap`, `cobra`, `serde`, `System.Text.Json`. A language-neutral argument-grammar and JSON-design pair does not exist.
4. Triggering: the UX skills are skills, not rules, because "no rule glob can reach a CLI's source" (bundles/ux-essentials.toml comment). A new pair must follow that (skill, task trigger) or ship a rule on `**/*.json`/`**/*.schema.json`-style globs, which the distillation guide warns about (section 4.2).

# 3. Conflicts inside the catalog

| # | Conflict | Evidence |
|---|---|---|
| 3.1 | Usage exit code: 64 everywhere except Python | PY-CLI-05 (`skills/python-quality-reference/cli-contract.md`) "keep 2, never 64" vs EXIT-03, GO-CLI-05/06, TS-CLI-04, SW-CLI-12, ux-cli `--usage-code 64`. The catalog's own argparse scripts exit 2 for usage (cli_matrix.py `--help`: "Exit codes: 0 clean, 1 findings, 2 usage"). |
| 3.2 | Error envelope: two pinned families | Rust CLI-04: `error.{code,exit,message,retryable}`. Swift SW-CLI-29 and C# CS-JSON-19: top-level `command`, `exit_code`, `error.kind`. UX-AGENT-09 resolves nothing ("spelling follows the language set's pinned envelope"). |
| 3.3 | `retryable` | UX-AGENT-09, CLI-04: always present, `false` included. grim source: "never a bare false" (grimoire `src/main.rs:267-336`). |
| 3.4 | Field name for class | `code` (Rust, grim) vs `kind` (Swift, C#, ocx) vs UX-AGENT-09 "class slug". |
| 3.5 | `UX-AGENT-08` missing | `grep -E '^\| *UX-AGENT-08' skills/ux-agent-interfaces/references/*.md` finds nothing; IDs run 07, 09. Never renumber: reserve or document. |

# 4. Artifact conventions for a new member

Sources: `.claude/skills/research-lang/references/rule-distillation.md` (15386 B), `publish.toml` (29 `[rules.*]`, 73 `[skills.*]`, 16 `[bundles.*]`: `grep -c '^\[rules\.' publish.toml` etc.), `bundles/ux-essentials.toml`.

## 4.1 Naming and layout

- Flat namespace `ghcr.io/ocx-sh/lore/<name>`; names unique across kinds (`repository_prefix = "ocx-sh/lore"`, publish.toml:19). A rule's support skill is `<name>-reference`, never `<name>`.
- Rule `rules/<set>-quality.md` (or `-build`, `-packaging`, `-theming`); support skill `skills/<set>-quality-reference/` (thin `SKILL.md` file list, `claude.user-invocable: "false"`, depth files, `checks/`); workflow skills `skills/<set>-<verb>/` (`-adopt -diagnose -review -release -upgrade -instrument -plan`); bundle `bundles/<set>-essentials.toml`.
- UX set precedent (publish.toml:625-653): `ux-quality` rule + `ux-quality-reference` + skills `ux-cli`, `ux-agent-interfaces`, `ux-review` + bundle `ux-essentials`. Rule `ux-quality` globs web files only.
- Every entry also needs `docs/<name>.md` readme and logo (`assets/lore-<set>.svg`) in `description = { readme = "docs/<name>.md", logo = "assets/lore-<set>.svg" }`, and its own `version` (no catalog-wide version; publish.toml:32-41). Bump only entries whose content changed; a bundle bumps when its member SET changes.

## 4.2 Frontmatter

- Rule: `paths` (extension globs preferred), `summary`, `keywords`, `license: Apache-2.0`, `repository: https://github.com/ocx-sh/grimoire-lore`, `metadata.grim.requires.skills.<ref>: "./<ref>:0"` (rules/rust-quality.md:1-11). `:0` claims `<1.0.0`.
- Skill: `name`, `description` (trigger sentence "Use when ..." plus "Not for ..."), `license`, `metadata.summary`, `metadata.keywords`, `metadata.claude.user-invocable: "false"` for support/reference skills (never `disable-model-invocation`), `metadata.grim.requires.skills.*` (skills/ux-cli/SKILL.md:1-11).
- Rule index under 200 lines (rules/rust-quality.md 130 lines, ux-quality.md 162). Depth files carry no `paths`. Index links `../skills/<set>-reference/x.md` and also names the literal path `.claude/skills/<set>-reference/<file>`.
- Narrow globs only when structurally guaranteed (distillation, "Narrow the Glob Only When It Cannot Miss"): `**/*.json` is an extension glob but over-matches every JSON file; `**/*.schema.json` is a naming convention, not a structural guarantee. This is why the UX CLI/agent guidance ships as skills.

## 4.3 Bundle

`bundles/<set>-essentials.toml`: top keys `summary`, `keywords` (comma string), `description`, `license`, `repository`; tables `[rules] name = "./name"`, `[skills] name = "./name"`; members carry **no tag**; no nested bundles; no `--pin`; support skills reachable through `requires` are NOT listed (bundles/ux-essentials.toml: "ux-quality-reference ... is not a member"). `ux-essentials` members: rule `ux-quality`; skills `ux-cli`, `ux-agent-interfaces`, `ux-review`. A new argument/JSON set either joins `ux-essentials` (member set change bumps the bundle, 0.1.0) or becomes its own bundle; no umbrella over two bundles.

## 4.4 Rule anatomy and verification dialect (distillation guide)

- Row: `ID | Rule (one imperative sentence) | Rationale (failure prevented) | Verification (exact command) | Severity MUST/SHOULD/CONSIDER`. IDs are topic-prefixed, 2-digit, never renumbered. No verification, no rule (exception: pinned project decisions, marked).
- Verification cells: portable POSIX dialect: `git ls-files -z ... ':(glob)...' | xargs -0 -r grep -H -n -e ... --`; grep options limited to `-E -F -e -H -n -l -L -c -o -q -s -v -w -x -i --`; no `rg`, no `$(...)`, no backticks, no `|` in a table cell (use a fenced `sh` block labelled with the ID); multi-line logic in a POSIX awk script under `checks/`; canary for empty file list. Every cell must go red on a planted file, green on its clean twin, GNU and busybox.
- Check scripts in this catalog: Python 3.11 stdlib, run `python3 -I`, exit 0 clean / 1 findings / 2 usage, `--self-test` over planted fixtures, `--must-only`.
- Portability: strip project paths and internal types; a pinned decision that survives export is a default the adopter may override; date volatile claims.
- Gate: `task ci` = lint, format:check, test, selftest, `.claude/skills/research-lang/scripts/check-artifacts.py` (taskfile.yml:52-60, 410-420); `task verify` adds `grim publish --dry-run`.

## 4.5 Rule-ID prefixes in use

Command (the task's regex, restricted to shipped files): `git grep -o -h -E '\b[A-Z]+(-[A-Z]+)+-[0-9]+' -- rules skills | sed -E 's/-[0-9]+$//' | sort -u | wc -l` gives 251 hyphenated prefixes (355 over the whole repo). Single-word prefixes (the Rust set) need a second census: `git grep -o -h -E '(^|[^A-Za-z0-9-])[A-Z]{2,12}-[0-9]{2,3}\b' -- rules skills | sed -E 's/^[^A-Z]//; s/-[0-9]+$//' | sort | uniq -c | sort -rn`.

Families (each prefix has numbered rows; first entry = family):

- UX: UX-CLI UX-TEXT UX-ACT UX-AGENT UX-AI UX-STATE UX-VERIFY (a11y rows `UX-A11Y` are cited in descriptions) ; CSS-API CSS-CAS CSS-GATE CSS-TOK CSS-VAR
- Languages: GO-API GO-CLI GO-CONC GO-CORE GO-ERR GO-GATE GO-IO GO-LANG GO-MOD GO-NET GO-OBS GO-REL GO-SEC GO-TEST; PY-ASYNC PY-CLI PY-CORE PY-GATE PY-HTTP PY-MODEL PY-OBS PY-PKG PY-PROC PY-SEC PY-SOLO PY-SURF PY-TEST PY-TYP; TS-ASYNC TS-CFG TS-CLI TS-CORE TS-ERR TS-GATE TS-HOST TS-MOD TS-OBS TS-PKG TS-RES TS-SEC TS-TEST TS-TOOL TS-TYP TS-WEB; SW-API SW-APPLE SW-CLI SW-CONC SW-CORE SW-ERR SW-GATE SW-IO SW-LANG SW-NET SW-PKG SW-REL SW-SEC SW-TEST; CS-API CS-ASYNC CS-BIN CS-BUILD CS-CI CS-CORE CS-ERR **CS-JSON** CS-LANG CS-OBS CS-PERF CS-PKG CS-PROC CS-SEC CS-TEST CS-XP; JAVA-API JAVA-CONC JAVA-CORE JAVA-DATA JAVA-ERR JAVA-LINT JAVA-NULL JAVA-PLAT JAVA-SEC JAVA-TEST; KT-API KT-COMP KT-CORE KT-CORO KT-ERR KT-INTEROP KT-LINT KT-TEST; PS-COMPAT PS-CORE PS-ENC PS-ERR PS-GATE PS-NATIVE PS-SEC; SH-CI SH-CORE SH-DIAL SH-ELV SH-EMIT SH-ERR SH-EXP SH-FISH SH-GATE SH-INST SH-NU SH-SEC SH-TEST SH-USER SH-ZSH; NIX-* (CORE FLK GATE GEN INP LANG MOD PKG REL SEC); DN-DIAG DN-REL DN-RULE DN-UPG
- Rust (single-word, bare): LEN LNK CLN PLAT TEST GRD SEC ARCH RTE STATE ERR OBS PKG PERF ASYNC LINT TUI **CLI** DOC SRF **API** FLK DEP IDIOM **EXIT** REL CI LANG RUL JSR TOOL GOV CRASH EVO CPP BUILD, plus two-part **DATA-FMT DATA-DET DATA-DIG**
- Build: BZL-ARCH/CACHE/CC/CI/CORE/FLAG/GO/HERM/JAVA/JS/LARK/MOD/PY/RUST/SWIFT/TEST; CMK-*; CPP; GRADLE-*; MVN-*
- Docs, marketing, telemetry: DOC-AGENT/DISC/EX/NAV/OBS/PLAIN/TYPE; CH-COM/CORE/GH/LAUNCH/LI/MB/VID/YT; MKT-CLAIM/MEAS/PAGE/POS/REL/SEO/VOICE; TEL-* (30 suffixes)

Collision check for new prefixes (`git grep -h -o -E "(^|[^A-Za-z0-9])<P>-[A-Z0-9-]*[0-9]+"`): bare `ARG`, `FLG`, `OPT`, `CMD`, `JSN`, `WIRE`, `SPEC`, `ARGV`, `ENV`, `TAX` are unused; `FLAG` and `JSON` occur only as suffixes (`BZL-FLAG-`, `CS-JSON-`), not as a bare family; bare `CLI`, `API`, `DATA`, `ERR`, `DOC`, `STATE` are taken by the Rust set; `SCH`, `CFG`, `NAME`, `JS` match only suffix forms (`TS-CFG`, `TEL-CFG`, `BZL-JS`). Safe new families: `ARGS-` (argument grammar), `JDOC-` or `JSON-` (document design; prefer `JDOC-` to avoid reading as `CS-JSON`), `FAM-` (tool-family vocabulary), `JSCH-` (JSON Schema authoring). Avoid `CLI-`, `UX-CLI-`, `API-`, `DATA-`.

# 5. Fleet probe (hypothesis test)

All probes: `cd $(mktemp -d); export HOME=$PWD NO_COLOR=1`; O=`~/.ocx/symlinks/ocx.sh/ocx/cli/current/content/bin/ocx` (0.6.8); G=`grimoire-lore/.ocx/toolchain/links/default/cli/content/bin/grim` (0.16.0).

## 5.1 Argument grammar

| Probe | ocx 0.6.8 | grim 0.16.0 |
|---|---|---|
| `--version` | `error: unexpected argument '--version'`, exit 64; only a `version` subcommand (`ocx version` prints `0.6.8`). Violates UX-CLI-08. | `grim 0.16.0`, `-V` also works |
| `--bogus` exit | 64 | 64 |
| bare exit | 0 | 0 |
| `--format json` after subcommand | `ocx about --format json` exit 64; `ocx about --json` exit 64; only `ocx --json about` exit 0. Source HEAD: `grep -c 'global *= *true' crates/ocx_cli/src` returns 0 matches (root-only by construction). Violates UX-AGENT-01, UX-AGENT-02, UX-CLI-12 | global; flattened into every subcommand's option list (`grim add -h`, `lock -h`, `search -h` each list `--format --color --progress --offline --locked --log-level --config -g --registry`) |
| `--json` alias | root only | **absent**: `grim --json context` exit 64 (UX-AGENT-02 SHOULD) |
| short flag `-g` | **two meanings**: root `-g, --global`; below root `-g, --group` (`ocx add -h`, `update -h`; `--help` text itself says "Before the subcommand `-g` means `--global`; after it, `-g` means `--group`"). 4 `short = 'g', long = "group"` definitions in `crates/ocx_cli/src/command/{upgrade,update,remove}.rs`, `app/group_selection.rs`. Violates UX-CLI-12 MUST, and the CLI documents the violation. | `-g, --global` only |
| `--config` | `-c, --config <FILE>` | `--config <CONFIG>` (no short) |
| `--log-level` | `-l, --log-level <LOG_LEVEL>` | `--log-level <LOG_LEVEL>` (no short) |
| placeholder naming | `<WHEN>` for `--color` | `<COLOR>` for `--color` |
| `--color` values | present (`<WHEN>`) | `auto always never` |
| quiet | `-q, --quiet` | absent at root (`--progress none`) |
| `-v` | `ocx update -v/--verbose` = "list bindings that did not move" (local meaning, not a verbosity ladder) | none |
| shared vocabulary across the family | `--offline --format --color --log-level -g` recur | same, plus `--registry`, `--locked`; ocx has `--index`, `--frozen`, `--remote`, `-r` |
| boolean negation | pairs `--pull/--no-pull`, `--purge/--no-purge` (default stated in help: "The default" on `--no-purge`) | pairs `--install/--no-install`, `--trust-workspace/--no-trust-workspace` with alias `--trust-hooks` |
| list values | `-g, --group` `value_delimiter = ','` | `--registry` "repeatable and comma-separated"; `--client` "comma-separated, repeatable" |
| short-flag census (ocx source) | `git grep -n -E "short *= *'"` in `crates/ocx_cli/src`: `-p` platform in 8 files, `-o` output in 5 (`-o` also an unrelated option in `package_test.rs`), `-i` identifier in 4, `-g` in 4 plus root, `-j`, `-d`, `-s`, `-u`, `-r` single | grim: `-g -k -n -h -V` only |
| verbs | root has both `update` and `upgrade` (descriptions differ, allowed by UX-CLI-07), `remove [alias: rm]` plus `package uninstall`; aliases `x`, `rm`, `ls` | root has `remove` and `uninstall` (descriptions differ), `hook [alias: consent]` |
| root command count | 22 (`ocx --help`) | 26 including `help` |

## 5.2 JSON documents

| Probe | ocx | grim |
|---|---|---|
| success document envelope | flat object with `schema_version: 1` first (`ocx --format json about`, `version`) | **no `schema_version`** on `context`, `status`, `search` (`grim --format json context/status/search`); search document `{items:[...]}` with `total`/`truncated` documented in `--limit` help |
| error document, runtime failure | `{schema_version, command, exit_code, error:{kind, detail, message, context}}` | `{error:{code, exit, message, reason}}` (no `schema_version`, no `command`) |
| class field | `error.kind` = `usage_error` (snake) | `error.code` = `not-found` (kebab), `reason` = `no-config` (kebab) |
| usage error under `--format json` | document printed (exit 64) after the human `error:` text | **no JSON at all** on stdout (`grim --format json --bogus` prints only human text, exit 64): violates UX-AGENT-03 |
| `retryable` | absent from `ocx` error object | omit-when-false by design (main.rs:267-336) |
| case style | snake_case keys, but `platforms[].os.features` is a dotted key inside a snake_case object (about) | snake_case keys; `kind` field means artifact kind in `items[]` and registry kind in `registries[]` |
| null vs absent | n/a measured | **both in one document**: `context` emits `"lock_error": null`, `"offline_source": null`; `status` emits `deprecated: null`, `replaced_by: null`, `update_available: null`; yet `error.retryable`/`hint`/`reason` are omit-when-absent |
| timestamps | `commit.timestamp: "2026-11-15T22:21:36.000000000Z"` (9 fractional digits, Z) | `catalog.built_at: "2026-12-09T18:05:34Z"` (no fraction, Z) vs `created: "2026-11-30T11:26:12+01:00"` (offset) in the same command family |
| versioning | `ocx version` lists `contract: {errors: 1, commands: {<name>: 1...}, reports: {...}}`: per-report integer versions (66 commands, 56 report types counted by eye in the output); published schema `https://ocx.sh/schemas/reports/v1.json` | `grim schema --kind <grimoire.toml\|publish.toml\|grimoire.lock\|...>` publishes config-file schemas; no output-report schema |
| JSON Lines | n/a | `--progress json` emits NDJSON on stderr: `{"event":"start","total":N}`, `advance`, `finish` (src/cli/progress.rs:93-103); discriminator `event`, terminal event `finish` |
| stderr noise | ocx plain error + document (both) | `2026-12-11T09:02:58Z  WARN grim::command::search: ...` timestamp + level + module path on stderr at default verbosity: violates UX-TEXT-07 |

Docs vs code, which is authoritative: grim's source doc comment (`src/main.rs:267`) and the pinned `docs/src/content/docs/json-interface.md` it cites describe the omit-when-false behaviour; the code does exactly that, and it contradicts the catalog's UX-AGENT-09 / CLI-04 ("sent as false too"). For `ocx`, the `--help` text, source and binary agree that flags are root-only; the catalog's UX-AGENT-01 is the document that disagrees. In practice the shipped binary wins for what callers meet today, and the catalog rule is the target the fleet should reach. Installed binaries lag HEAD by 152 (ocx) and 22 (grim) commits: re-run before citing numbers as current.

## 5.3 Catalog's own check scripts (argparse, `skills/*/checks`)

- `git ls-files 'skills/*/checks/*.py' | wc -l` = 105 scripts; `git grep -l argparse -- '*.py' | wc -l` = 69 argparse users.
- Flag naming: `git grep -h -o -E "add_argument\(\s*['\"]--[a-z0-9]+_[a-z0-9_]+" -- '*.py'` = 0 underscore flags. All kebab-case. **Consistent.**
- `--self-test`: 61 files spell it so (`git grep -l -E "['\"]--self-test['\"]" -- '*.py' | wc -l`); 1 file spells `--selftest` (`scripts/make-mark.py`, a build helper, not a check). 43 add_argument sites in the census output (`git grep -h -o ... | sort | uniq -c` top entry `43 --self-test`).
- `--root` 15, `--format` 14, `--must-only` 9, `--out` 7, `--only` 5, `--timeout` 5. `--format` choices are `text|json` in all 14 (`git grep -l -E "add_argument\(\s*['\"]--format['\"]" -- '*.py' | wc -l` = 14).
- JSON output of those 14: `git grep -l schema_version -- <those 14>` = **0**: none emits `schema_version`. 5 use `indent=1`, 9 use `indent=2`. Several print a bare top-level array (`json.dumps(findings, indent=2)`, `json.dumps(rows, indent=1)`), which UX-AGENT-04 does not forbid but cannot version.
- Exit codes: 0 clean / 1 findings / 2 usage, documented in the matrix help text; 56 scripts contain a `2`-return path (`git grep -c -E 'sys.exit\(2\)|return 2|exit\(2\)|exit_code = 2'`), consistent with PY-CLI-05.
- 41 of 105 checks have no `--self-test` (loop over `git ls-files 'skills/*/checks/*.py'` + `grep -q -E 'self-test|selftest'`); some are fixtures.

# 6. Gap tables

Feasibility: D = deterministic (script, grep, binary probe decides); H = named reading heuristic; C = pinned convention (a default the adopter overrides). "Fleet evidence" is a count or file from section 5.

## 6.1 Domain A: argument grammar and vocabulary, no existing rule decides

| # | Design question | Existing coverage | Feasibility | Fleet evidence |
|---|---|---|---|---|
| A1 | Flag spelling: long flags lowercase kebab-case, no underscores, no camelCase, no uppercase | none | D (parse `--help`, regex `^--[a-z0-9]+(-[a-z0-9]+)*$`) | catalog scripts 0 underscore of ~200 flags; ocx/grim all kebab |
| A2 | Every flag has a long form; short flags reserved for a stated set | UX-CLI-12 only forbids below-root meaning change | D | ocx 12 distinct short letters, `-g` double meaning |
| A3 | Short-flag registry per family (`-h -V -q -v -o -p -g -f -n -y` meanings fixed) | none | C + D (flag-values.tsv extended to a family registry) | ocx `-g` global vs group; `-o` output vs other; `-v` local meaning; grim has no `-q` |
| A4 | One concept, one flag name across commands and across tools in a family (`--config`, `--registry`/`--index`, `--platform`, `--identifier`) | none | D across `--help` dumps | ocx `-c/--config` vs grim `--config`; ocx `--index` vs grim `--registry`; ocx `-l` vs grim none |
| A5 | `--format` vs `--json` vs `--output`: one selector for report format; `--output`/`-o` only for destination path | UX-AGENT-02 (`--format json` + `--json` alias) | D | ocx `-o` = destination in 5 files while root `--format` = report format (ok); grim lacks `--json` |
| A6 | Boolean flags: presence-only; negation spelling `--no-X`; which side is the default and how help states it; no `--flag=false` | none | D + H | ocx `--pull/--no-pull`, `--purge/--no-purge`; grim `--install/--no-install`, `--trust-workspace/--no-trust-workspace` + alias `--trust-hooks` (both spellings present, shows pattern is shared) |
| A7 | Value syntax: `--flag value` and `--flag=value` both accepted; optional-value flags (`--shell[=NAME]`) only with `=`; no space-separated optional values | none | D | ocx `--shell[=NAME]` documented in `--format` help |
| A8 | Repeated and list values: choose repeat-flag vs comma list vs both; delimiter, escaping, order significance, dedup | none | D | ocx `value_delimiter=','`; grim `--registry`/`--client` both repeat and comma |
| A9 | Positional vs flag: what may be positional (the subject), what must be a flag (modifiers); required flags as an anti-pattern; max positional count; variadic last | none | H (+ D for "required flag") | ocx `package push -i/--identifier required = true` vs `ocx add <[NAME=]IDENTIFIER>...` |
| A10 | `--` end-of-options, `-` for stdin/stdout, and commands that forward arguments | UX-CLI-02 mentions `--` in usage line only | D (probe `-- --x`, `-` ) | ocx `package test -i` uses `value_terminator = "--"` |
| A11 | Env var names: `TOOL_` prefix, flag-to-env derivation (`--log-level` to `TOOL_LOG_LEVEL`), documented in help | CLI-13 / GO-CLI-14 (prefix, Rust/Go only) | D (help contains `env:` for each flag) | ocx help documents `OCX_CONFIG`, `OCX_OFFLINE`, `OCX_FROZEN` per flag; grim documents `GRIM_LOG` for one |
| A12 | Precedence flag > env > project > user > system and how a layer is shown | CLI-15, GO-CLI-15, SW-CLI-17 (per language, SHOULD) | D (probe: env beats config, flag beats env) | language-specific only; no neutral rule |
| A13 | Defaults: stated in help; same default for the same flag across commands; no default that is destructive | UX-ACT-12 | D | grim `[default: plain]` stated per flag, ocx "The default" prose |
| A14 | Value placeholder names (`<FILE>`, `<PATH>`, `<N>`, `<WHEN>`) and enum-value listing in help | none | D | ocx `<WHEN>`, grim `<COLOR>` for same flag; ocx `<FILE>`/`<PATH>`/`<N>` |
| A15 | Mutually exclusive / conflicting flags: declared in the parser, error names both flags | none | D (probe a pair) | ocx `--project` vs `-g`, `--frozen` vs `--remote` documented |
| A16 | Numeric flag semantics: range, zero meaning, units in name or value (`--timeout 30s`), `--limit` minimum | none | D + H | grim `--limit` min 1, ocx `--jobs` (0 = auto in `package create -j`) |
| A17 | Subcommand taxonomy: depth cap, noun-verb order, group naming, which verbs are standard (`add remove list show get set`), alias policy (`rm`, `ls`, `x`) | UX-CLI-07 (synonyms, noun groups, verb leaves) | D partly (parse `--help` tree) + H | ocx `package` has 22 subcommands and depth 3 (`package cascade check`); grim depth 2 |
| A18 | Same verb same meaning across groups (`install`, `pull`, `select`, `remove` vs `uninstall`) | UX-CLI-07 "one verb per meaning at each level" | D + H | ocx top `remove` (bindings) vs `package uninstall` (installs); grim `remove` (undeclare) vs `uninstall` (files) |
| A19 | Hidden, experimental and deprecated flags/commands: marker text, `hide`, warning on use, removal window, alias lifecycle | UX-CLI-07 only "propose a deprecation window" | D (probe: deprecated alias warns once on stderr, exit 0) + C | grim `--progress ... (experimental)`, `--trust-hooks` alias, `hook [alias: consent]` |
| A20 | Compatibility of the argument surface: what is a breaking change (rename, removal, default change, new required flag), semver mapping, golden `--help` snapshot diff | none | D (snapshot diff of `--help` tree vs previous release) | none in either repo found in this pass |
| A21 | Dry-run/check/frozen/locked vocabulary: `--dry-run` vs `--check` vs `--locked` vs `--frozen` vs `--offline` precise meaning and exit codes | UX-ACT-13 (`--dry-run`); `--check` not covered | C + D | ocx `--check` (`update` exits 65 if pin changes), `lock --check`; ocx `--frozen` vs grim `--locked`; both have `--offline` |
| A22 | `-q/--quiet` and `-v/--verbose` ladder: what each silences, interaction with `--format json` and `--log-level` | CLI-08 (progress), SW-CLI-28 lists `-q` | D | ocx `-q` root only; `update -v` is a local meaning |
| A23 | Config file keys mirror flag names (`--log-level` to `log_level`) and one spelling | none | D (diff schema keys vs `--help`) | grim `config set <dotted key>`; ocx `ocx.toml` |
| A24 | Usage exit code unified (64 vs argparse 2) and `-h`/`--help` exit | EXIT-03 vs PY-CLI-05 conflict | D | section 3.1 |
| A25 | Parser-error message shape: names flag, shows nearest flag, prints `Usage:` (UX-CLI-09 is for commands; flags SHOULD) | UX-CLI-09, UX-TEXT-05 | D | both emit clap text `error: unexpected argument ... Usage:` |
| A26 | Cross-tool family glossary: one table of shared terms (`registry`, `index`, `scope`, `project`, `global`, `platform`, `kind`) | none | H + C (owner glossary file checked by grep over help) | `--registry` (grim) vs `--index` (ocx); `kind` overloaded |
| A27 | Secrets, prompts, `--yes`/`--no-input` | CLI-09, CLI-11, GO-CLI-09, SW-CLI-31 | covered, per language | n/a |
| A28 | Completions and man pages generated from the parser | UX-CLI-13, CLI-14 | covered | n/a |
| A29 | Help text content hygiene | SRF-01 to 03, CLI-12 | covered | n/a |

## 6.2 Domain B: JSON document design, no existing rule decides

| # | Design question | Existing coverage | Feasibility | Fleet evidence |
|---|---|---|---|---|
| B1 | Top-level type: always an object, never an array or scalar (so it can grow a version) | none | D (`jq type`) | 14 catalog scripts print bare arrays or lists |
| B2 | Field name case: snake_case everywhere; no dotted or hyphenated keys; acronyms lowercased | none (UX-AGENT-09 spells snake in examples only) | D (`jq` key walk, regex) | ocx `os.features` dotted key in `about.platforms[]`; keys otherwise snake in both CLIs |
| B3 | Enum value case: one case for class slugs and enums (`not_found` vs `not-found` vs `NotFound`) | UX-AGENT-09 slugs shown snake | D | grim `code: "not-found"`, `reason: "no-config"` kebab; ocx `kind: "usage_error"` snake: **mixed across the fleet** |
| B4 | Null versus absent versus empty: one policy; never both for the same optional field | DATA-DET-04 requires a policy exists, Rust-only, picks none | D (compare two runs, grep null-valued keys) | grim `context` emits `null` fields; grim `error.retryable` omits; `ocx` n/a |
| B5 | Booleans: positive names, no `is_` noise or double negatives; absent-means-false forbidden for verdicts | UX-AGENT-09 `retryable` false must be sent | D + H | grim `config_exists`, `lock_exists`, `direct`, `offline` mix of prefix styles |
| B6 | Enums: closed vs open, how a new value is added, `unknown` handling, documented in schema `enum` | CS-JSON-05 (consumer), UX-AGENT-20 (MCP input) | D (schema diff) + H | grim `state` values undocumented in help |
| B7 | Identifiers: stable ids vs display names, digests `algorithm:hex`, references as full string, no composite parse | DATA-DIG-01 to 04 (Rust) | D (regex per field) | grim `items[].repo` full ref vs `name`; `kind` overloaded |
| B8 | Numbers: integers vs floats, no 64-bit ids as JSON numbers over 2^53, sizes in bytes with `_bytes` suffix, no locale formatting, no NaN | none | D (jq range test) + H | not measured |
| B9 | Timestamps: RFC 3339 UTC with `Z`, fixed fractional precision, field suffix `_at`; no local offsets | none | D (regex over all string values) | grim `created` has `+01:00` and `built_at` has `Z` in one family; ocx 9-digit fractions |
| B10 | Durations and sizes: integer plus unit in name (`_seconds`, `_ms`, `_bytes`), never `"5m"` strings | UX-AGENT-09 `retry_after_seconds`, UX-AGENT-11 | D (field-name regex) | n/a |
| B11 | Success envelope: flat object with `schema_version` and `command`, vs `data` wrapper; one choice per family | none (UX-AGENT-04 mandates only `schema_version`) | D | ocx flat + `command`; grim flat without either |
| B12 | Error object shape and field names (one envelope for the family) | UX-AGENT-09 abstract, CLI-04 vs SW-CLI-29 conflict | D (`json_output_check.py --rust-cli04` covers one family) | section 5.2: two shapes |
| B13 | Pagination: offset/limit vs cursor, `total`, `truncated`, `next` link, ordering stable across pages | UX-AGENT-06 (fields named, style open) | D | grim `--limit/--offset` + `total`/`truncated`; ocx none seen |
| B14 | Versioning mechanics: integer vs semver, per-document vs per-command vs per-report map, who bumps, consumer handshake, deprecation of fields | UX-AGENT-04 (integer, bump rule), DATA-FMT-01, CS-JSON-10 | D (schema diff gate) | ocx `contract` map per command (a pattern), grim none |
| B15 | Evolution rules: additive only, field removal window, `deprecated` marker, rename = add + deprecate, enum growth | UX-AGENT-04 one sentence | D (schema diff classifier) | none measured |
| B16 | JSON Schema authoring: draft (2020-12), `$schema`, stable `$id` URL, `additionalProperties` policy per object, `required` matches non-null fields, `description` on every property, examples validated in CI | UX-AGENT-20 (MCP input schemas only), CS-JSON-11 (diff test) | D (meta-validate, lint) | ocx publishes `https://ocx.sh/schemas/reports/v1.json` via `schemars`; grim ships `grim schema --kind` for config files only |
| B17 | Unknown-field policy for documents a tool reads (config, manifests): strict, tolerant, `$schema` key allowed | DATA-FMT-04 (Rust), CS-JSON-13 (test) | D | not measured |
| B18 | JSON Lines: one discriminator name family-wide, terminal event, which stream, ordering, `seq` | UX-AGENT-07 (SHOULD, name open) | D | grim `event`; cargo uses `reason` |
| B19 | Canonical form: key order, 2-space indent for human, compact for wire, trailing newline, UTF-8, no BOM, stable list order, sorted keys for lock files | DATA-DET-01 to 06 (Rust only) | D (run twice, diff bytes) | catalog scripts: 5 `indent=1`, 9 `indent=2`; grim pretty-printed 2 |
| B20 | Paths in JSON: absolute vs relative, separators, encoding of non-UTF-8, no secrets in paths | none | D | grim `context` emits absolute paths |
| B21 | Config and manifest files as JSON/TOML/JSONC: format choice, comments, `$schema` pointer, key naming vs CLI flags, include/exclude lists | none (TS/dotnet rules consume JSON config) | H + D | grim `grimoire.toml`/`publish.toml` with `grim schema`; ocx `ocx.toml` |
| B22 | Binary and large data: base64, size caps, streaming vs document, `truncated` marker | UX-AGENT-06 for lists only | D | n/a |
| B23 | Secret and PII fields never serialized; redaction marker | UX-AGENT-14 | covered | n/a |
| B24 | Localization: keys and enums never localized; message free text may be | none | H | n/a |
| B25 | Field naming for collections: plural noun, arrays of objects not parallel arrays, maps vs arrays-of-pairs, no heterogeneous arrays | none | D + H | grim `items`; ocx `platforms`, `features`, `libc` parallel strings |
| B26 | Overloaded or ambiguous field names (`kind`, `type`, `name`) within one document | none | H | grim `kind` in `items[]` and `registries[]` |
| B27 | Discriminated unions: tag field name, tag-first, closed set | CS-JSON-07 (consumer), DATA-FMT-07 (serde) | D | n/a |
| B28 | JSON Schema for plain `--help` output? (n/a) Exit-code/document agreement (exit equals `error.exit`) | CS-JSON-20, UX-AGENT-09(b) | D (covered by `json_output_check.py`) | grim `error.exit` present; ocx `exit_code` present |

# 7. Top smells (ranked, with counts)

1. **Two incompatible error envelopes in one fleet, and a third family pinned in the catalog.** ocx `{schema_version, command, exit_code, error:{kind, detail, message, context}}` vs grim `{error:{code, exit, message, reason}}` vs Rust CLI-04 (`code/exit/retryable`) vs Swift/C# (`kind/exit_code`): 4 shapes, 2 observed running (section 5.2, 3.2).
2. **grim success documents carry no `schema_version`** in 3 of 3 probed commands (`context`, `status`, `search`), contradicting UX-AGENT-04 MUST and its sibling ocx (2 of 2 probed have it).
3. **ocx `--format`/`--json` root-only**: 3 of 3 post-subcommand spellings fail (`about --format json`, `about --json`, plus `-g` below) with exit 64; `global = true` appears 0 times in `crates/ocx_cli/src`. Violates UX-AGENT-01/02 and UX-CLI-12.
4. **`-g` means two flags in ocx** (`--global` at root, `--group` in 4 files), documented in `--help` itself. UX-CLI-12 MUST violation, accepted knowingly.
5. **Catalog's own 14 `--format json` check scripts emit 0 `schema_version`**, 5 use indent 1 and 9 indent 2, several print top-level arrays.
6. **Catalog contradicts itself**: usage exit 64 (Rust, Go, TS, Swift, UX) vs 2 (PY-CLI-05); `retryable` always sent vs omit-when-false (grim); ID gap UX-AGENT-08.
7. **Mixed enum/slug casing in the fleet**: grim kebab (`not-found`, `no-config`) vs ocx snake (`usage_error`). 2 of 2 CLIs, 0 shared convention.
8. **Null and omit mixed in one grim document family** (`context`/`status` emit `null` in 5+ fields; `error` omits optional keys).
9. **Timestamp format drift**: 3 formats observed (`...Z`, `+01:00` offset, 9-digit nanosecond `Z`).
10. **ocx has no `--version` flag** on 0.6.8 (1 probe, exit 64): UX-CLI-08 MUST.
11. **grim prints timestamped tracing `WARN` on stderr at default verbosity** (1 observed in `search`): UX-TEXT-07 MUST.
12. **grim ignores JSON for a usage error** (1 of 1 probed): UX-AGENT-03 MUST; ocx passes.
13. **26 of 29 listed argument questions and 26 of 28 JSON questions have no (or only a one-language, partial) rule** (section 6; fully covered: A27-A29, B23, B28).

# 8. Patterns worth encoding (measured as already good and consistent)

1. **Kebab-case flags everywhere**: 0 underscore flags in ~69 argparse tools of the catalog, 0 observed in ocx/grim `--help`. Encode as deterministic A1.
2. **Shared global option vocabulary**: `--format`, `--color`, `--offline`, `--log-level`, `-g/--global` appear in both Rust CLIs with the same names and meanings at root. Encode a family glossary (A4, A26).
3. **`--format plain|json` with `--format json` stdout-only payload and 64 on bad flags** in both CLIs (exit 64 for `--bogus`, exit 0 on bare invocation): matches UX-CLI-01, 28, EXIT-03.
4. **ocx `contract` map**: per-command and per-report integer versions under `ocx version` plus a published schema URL (`https://ocx.sh/schemas/reports/v1.json`, produced with `schemars`): the best versioning pattern seen; encode it as a CONSIDER on B14/B16.
5. **grim `--limit/--offset` with `total` and `truncated`** documented in help (UX-AGENT-06 realized); `--offline` for page stability noted in help.
6. **Flag and env pairing in help text** (ocx: `OCX_CONFIG`, `OCX_OFFLINE`, `OCX_FROZEN`, `OCX_REMOTE`): encode "every global flag names its env var in help" (A11).
7. **Boolean negation as paired flags with stated default** in both CLIs (`--pull/--no-pull`, `--install/--no-install`): consistent pattern, encode as A6 default.
8. **Argparse check scripts**: exit 0/1/2, `--self-test` (61 of 105), `--format text|json` (14 same choices), `--must-only`, `--root`: the catalog's tool-family pattern; encode as the reference implementation of a family convention, after fixing its `schema_version` hole.
9. **Documented omit-when-absent decision in code** (grim `error_document` comment) and a documented, tested flag-position quirk (ocx `-g`): both disagree with a rule but are written down; a rule can pin the decision with an owner override instead of leaving it implicit.
10. **JSON Lines progress with discriminator and terminal event** (`event: start/advance/finish`): matches UX-AGENT-07.

# 9. What was not measured

- ocx-mirror, indexbot, index, website, vscode, grim-gui, grim-mirror, the indexer: not probed (task scope was the catalog inventory; fleet probe limited to the two CLIs).
- Installed binaries lag source HEAD; the root-only `--format` claim for ocx was cross-checked against HEAD (`global = true` count 0), the grim error shape against HEAD `src/main.rs`; the other probe results are from the installed binaries only.
- Number precision, JSON key-ordering stability and `--` handling were not probed.
- No planted-file red/green runs were done for any proposed deterministic check; section 6 feasibility labels are expectations, not verified.
