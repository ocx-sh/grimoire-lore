---
title: "ARGS-CMD consolidation: operands, verbs and command taxonomy"
topic: "Operands, verbs and command taxonomy: when an input is a positional operand and when a flag, and how commands are named, ordered and nested so an agent can predict the call shape of a command it has never seen"
model: "claude-opus-5-5 (Opus 5.5)"
consolidates:
  - cliarg-command-shape/operands-versus-flags.md
  - cliarg-command-shape/command-taxonomy-and-verbs.md
  - cliarg-command-shape/followup-mode-flags-and-externals.md (wave 2: measured gate exit contracts, mode flags, external-subcommand dispatch)
  - clijson-conflicts.md (wave 2 critic: G1, G2, X13, X16, X20, D10, D11, D12, S20, S23, S38, S39, held-out CLI verdicts, MUST budget, "Instructions per topic" for ARGS-CMD)
  - clijson-heldout/cli-arguments.md (wave 2 held-out: FP4, FP5, U3 to U7, NC2, NC7, D5, D7, D8, W14, ARGS-CMD-06 wording)
  - clijson-heldout/json-documents.md (wave 2 held-out: C6 flag-conditional key set)
  - clijson-audit/ocx-argument-surface.md (grounding)
  - clijson-audit/grim-argument-surface.md (grounding)
  - clijson-audit/scripts-and-secondary-clis.md (grounding)
  - clijson-audit/config-inventory.md (grounding: UX-CLI-07, 09, 10, 11 boundaries)
  - clijson-topic-map.md (rows M020 to M032, Proposed artifact set)
date: 2026-12-11
revised: 2026-12-11
rule_prefix: ARGS-CMD
---

# ARGS-CMD: operands, verbs and command taxonomy

**Scope.** Every rule binds family tools: the fleet, plus an adopter that opts in through `vocabulary.toml`. A foreign tool audited with the same checks gets INFO lines, never findings. A document or schema whose format a third-party spec defines (SARIF, SPDX, CycloneDX, `package.json`, OCI, an upstream object model a tool mirrors) is exempt as a whole through one registry line naming the spec, never key by key (clijson-conflicts G1).

## Verdict

1. **The subject of the verb is an operand. Everything else is a flag.** A command takes at most one operand kind. A repeated list of one kind counts as one kind. A `--`-delimited passthrough argv does not count. The only other exceptions are the pinned operand-pair categories: an intrinsic pair (`copy SRC DST`, `set KEY VALUE`), program plus inputs (jq `<filter> [file...]`), subject plus optional placement (gh `repo clone <repository> [<directory>]`), and revision then pathspec behind `--` (git `log [<rev>] [--] <path>...`). The fleet keeps subject operands and rejects the "named parameters only" style of Azure and Alpic. The fleet has 67 ocx and 31 grim operands. What breaks agents is inconsistency between siblings, not operands themselves.
2. **A concept has one form per tool, keyed by role.** The roles are subject (what the verb acts on), destination (where the result goes) and context (which repository, project or profile the verb runs in). The subject is an operand; destination and context are flags, in every command. Keyed that way, ocx's "6 spellings of the package target" resolve: the subject is an operand and the destination is `--identifier`. ocx then fails only on name drift and on one destination operand (`package description push <IDENTIFIER>`). grim fails on `kind`. **Decision:** `kind` becomes `--kind` in every grim command, because 6 of 9 commands already use a flag and kind is an "as what" qualifier, not the subject.
3. **A family verb registry decides leaf names.** It is a pinned table of verb, effect class, inverse, summary gloss and forbidden synonyms. A leaf-name check decides membership. The "effect-class test" decides meaning. It extends UX-CLI-07 (one verb per meaning per level) from one level to the whole family, at UX-CLI-07's SHOULD strength. A forbidden synonym on a new leaf fails the gate through the baseline diff; a first-run leaf outside the registry is INFO, because domain verbs (`commit`, `rebase`, `yank`) do not fit a closed registry (held-out: 22 to 76 outside-registry leaves per foreign tool).
4. **Cross-tool verb conflicts, decided.** Each loser is renamed through an ARGS-EVO deprecation:
   - `inspect` beats `describe`.
   - `select`/`deselect` beats `use`.
   - `build` beats `create` for producing a local artifact.
   - `pull` means download into the store, and `fetch` is a forbidden synonym of `pull`.
   - grim `fetch` prints content, so it becomes `show` (the name is flagged by ARGS-CMD-06, the target is chosen by the ARGS-CMD-07 effect-class test).
5. **The four ocx `update` commands are one effect class**, not four meanings: refresh local state from upstream within the existing constraints. This overturns the audit's "4 meanings" headline. The condition is that each help summary names its target (ARGS-CMD-08). `upgrade` rewrites constraints. `sync` converges a whole declared set.
6. **Tree shape.** Groups are singular nouns (UX-CLI-07 owns "groups are nouns"). Leaves are registry verbs or listed read-only noun leaves. Depth is at most 3 tokens. A verb-named group is a defect (grim `export plugin`, ocx-mirror `pipeline generate ci`).
7. **A mode flag is its own command only when it changes what the command is.** The triggers are the record type or top-level key set beyond serialisation, the side-effect class beyond withholding writes, how operands are read, and the exit contract. Format selectors are exempt, and `--check`, `--diff` and `--dry-run` stay flags: seven measured tools gate with a flag (`git diff --exit-code`, `ruff format --check`, `cargo fmt --check`, `black --check`, `prettier --check`, `terraform plan -detailed-exitcode`, `uv lock --check`). **Confirmed:** `ocx self update --check` becomes `ocx self check`. Its key set differs (`status`, `identifier`, `skipped_reason`), and it exits 0 on "update available".
8. **One gate contract per tool.** A gate exits 0 when nothing would change, the declared pending-work code when something would (pinned: 65 in sysexits tools, 1 in 0/1/2 tools), and a third code for any error. Measured collisions of drift and error: `cargo fmt --check` and `rustfmt --check` (1 for both), `uv lock --check` (1 for drift and a missing lockfile), `ruff check` (1 for findings and a missing file). ocx `lock --check` conforms (65 drift, 78 lock absent). A report command exits 0 after running; only `--check` makes it a gate, and a command named for a verdict (`check`, `validate`, `verify`, `test`) gates by default. `--quiet` never hides an error, `--diff` never changes the exit code, and `--fix` never exits non-zero on a clean end state.
9. **External subcommands never take a name the tool owns or once owned, and never come from the current directory.** Measured: with an `ocx-run` on PATH, `ocx run hello` executes the PATH binary with exit 0 at HEAD; `run` was a built-in until 0.7, and 0.6.8 still protected it as a hidden deprecated built-in, so the gap opens at the removal release. Measured: with `PATH=.:$PATH` or `PATH=:$PATH`, git, cargo and ocx each run a planted `./<bin>-zed`. gh and docker do not dispatch from PATH. Every surveyed tool lets built-ins win over externals.
10. **Every command declares its operand arity.** A surplus operand is a usage error naming the token. clap and argparse reject by default; commander needs `.allowExcessArguments(false)`. Held-out: `pip list extra` lists everything with exit 0.
11. **Corrected sub-artifact claim.** "Flag relations are declared in only 1 fleet site" is wrong. ocx_cli declares about 145 relation attributes in 36 files, and grim about 77. ARGS-CMD-05 stays as a regression guard plus a hand-coded residue check.
12. **MUST budget.** 6 MUST rows remain: 01, 15, 17, 23, 24, 25. Each guards a silent wrong call, a gate that lies, or code execution through dispatch. 25 (stdin state never selects the request) came from held-out round 2. 02, 06 and 07 dropped to SHOULD (clijson-conflicts, MUST budget).
13. **Routed, not restated:**
    - required booleans, `--` and `-`: ARGS-VAL
    - variadic-last and the parser self-test: FAM-GATE
    - renames, tombstones and hidden deprecation variants: ARGS-EVO (ARGS-EVO-08 owns the tombstone text that ARGS-CMD-17 resolves to)
    - typo suggestions and install hints built from a typo: UX-CLI-09 and 10
    - prefix abbreviation of commands and flags: UX-CLI-11
    - `--dry-run` exit and output: UX-ACT-13
    - flag-name meanings (`--force` x4, `--quiet` spelling, `--check` and `--dry-run` registry rows): FAM-VOC
    - `--locked`, `--offline` and `--frozen` lock policy, with its stale-lock probe and the ocx `--frozen` collision: FAM-VOC-09 (the followup's ARGS-CMD-21 is not minted)
14. **Documented gaps (researched, not answered):**
    - The `--check` drift codes of indexer, indexbot and ocx-mirror are unmeasured. The `grim status --check` drift exit is undocumented. `ocx self update --check` exit 75 (check skipped) was not run, because the `--offline` flag order was rejected.
    - No surveyed tool documents a reserved list of retired built-in names. Whether any silently dispatches a retired name was not probed, so "ocx would be the first to reserve" is unverified.
    - Completion for externals has one documented convention (kubectl KEP-2379, `kubectl_complete-<plugin>`), unmeasured. No rule is minted for it.
    - Whether a dispatched external inherits credentials from the caller's environment is unmeasured.
    - Operand arity under commander (indexer) is unmeasured.

## The ruleset

Severity: MUST, SHOULD or CONSIDER. Check: DET means a probe decides with no judgment. JUDGE means a named reading heuristic. **pinned** marks a house default that an adopter may override once, in `vocabulary.toml`. A retired row keeps its number, which is never reused.

| ID | Rule | Rationale (failure prevented) | Verification | Check | Sev |
|---|---|---|---|---|---|
| ARGS-CMD-01 | Give a command at most one operand kind, the subject of its verb, and pass every other input (destination, context, role, mode, filter) as a named flag. **pinned:** the operand-pair categories: intrinsic pair (`copy SRC DST`, `set KEY VALUE`), program plus inputs (the first operand is text the tool interprets, such as a jq filter, a search pattern or a script, and the rest are the data it runs over: `rg PATTERN [PATH ...]`), subject plus optional placement, revision then pathspec behind `--`. Each allowlisted command names its category. | An agent swaps two positionals that still parse, and the call silently does the wrong thing (`grim release REF PATH`). | Count distinct non-passthrough operand kinds per leaf. An `[operand_pairs]` entry with a category exempts; "subject plus optional placement" requires the second operand to be optional. The named-role test decides which input is the subject. | DET (surface walk, probe P1) + JUDGE "named-role test" | MUST |
| ARGS-CMD-02 | Pass each concept in one form across a tool, keyed by its role: subject (what the verb acts on), destination (where the result goes) or context (which repository, project or profile the verb runs in). The subject is an operand. Destination and context are flags, in every command. Never pass one role of one concept in both forms. | An agent copies the shape from a sibling (`grim remove --kind skill x`) and gets a usage error, or a wrong parse. | Build concept keys from the role-keyed synonym map (`subject.*`, `dest.*`, `ctx.*`). Fail on any key that has both forms. | DET (P2) | SHOULD |
| ARGS-CMD-03 | Give one concept the same operand name, position, requiredness and plurality across siblings (plural if and only if repeatable), and name it by its role, not its type. | `PACKAGES`, `IDENTIFIER`, `PACKAGE` and `SOURCE` for one concept make each command a separate lesson. | Compare `(name, index, required, repeatable)` per concept key. A type-word deny list covers `IDENTIFIER`, `STRING`, `VALUE`, `ARG` and `INPUT`. | DET (P3) | SHOULD |
| ARGS-CMD-04 | Make a flag required only when it carries a valued role (destination, context, type, predicate) with no sensible default. Never require the subject as a flag while the command has a free operand slot. | A subject passed as a required flag doubles the typing, defeats `xargs`, and splits the tool's shape. | Screen required flags with subject-shaped names. Exempt any command whose operand slots are taken, or that has 2 or more variadic slots. | DET screen (P4) + JUDGE "could this be the single operand?" | SHOULD |
| ARGS-CMD-05 | Declare flag relations (conflicts, requires, exactly-one) in the parser, so that help, completion and the surface dump see them and the error names both flags. Never hand-check a flag-only relation in the handler. | A hand-coded `bail!("invalid combination")` names neither flag. It is also invisible to `--help` and to agents reading the dump. | Grep for hand-coded combination errors. Probe each declared pair and require both spellings on stderr. Without a native dump, P6 prints `did-not-run: ARGS-CMD-05 (relations)`. | DET (P5 static, P6 binary) | SHOULD |
| ARGS-CMD-06 | Name every leaf with a registry verb, a verb from the tool's `local verbs` table (one-line meaning plus the nearest registry verb it is not), or a listed read-only noun leaf. Never use a forbidden synonym. A forbidden synonym on a leaf absent from the FAM-GATE-12 baseline fails the gate (FAM-GATE-04); an existing one reports as a SHOULD finding; a first-run leaf outside the registry, local table and noun list is INFO. **pinned:** the registry and the noun-leaf list. | Agents invent `delete`, `rm`, `ls`, `info`, `get` and `run` from other ecosystems. A name outside the registry has no prior, so the agent cannot predict it. | Leaf names minus (registry ∪ local ∪ noun leaves) = INFO. A forbidden word maps to `use <verb>`; a new one is red. | DET (P1) | SHOULD |
| ARGS-CMD-07 | Use one verb for one effect class across every group and every tool of the family. Never split one effect across two verbs by noun type (put the noun in the path). UX-CLI-07 owns the per-level rule; this row extends it to the family. | grim `describe` vs ocx `inspect`. `patch push` beside `patch publish`. The agent carries the wrong verb from one tool to the other. | Cluster leaves across tools by normalised help summary. A reviewer applies the effect-class test to each multi-name cluster and to each verb with several occurrences. | JUDGE "effect-class test" + DET pre-filter (P7) | SHOULD |
| ARGS-CMD-08 | Use `update` to refresh within the declared constraints, `upgrade` to rewrite the constraints, and `sync` to converge a whole declared set. Each help summary names its target and its scope. **pinned.** | clig.dev calls update/upgrade "quite confusing". Without the stated line, a fifth `update` meaning slips in unnoticed. | Token pre-filter on the summaries. Reading question: "after this command, did the file that declares constraints change?" The answer is yes only for `upgrade`. | JUDGE + DET pre-filter (P8) | SHOULD |
| ARGS-CMD-09 | Start each leaf's help summary with its leaf verb or a word from the leaf verb's `gloss` column in the registry. | Help is what the agent reads to choose between two leaves. `patch push` summarised as "Publish..." points it at `patch publish`. | First word, lowercased with `s`/`es` stripped, must be in {leaf} ∪ gloss(leaf). | DET (P1) | SHOULD |
| ARGS-CMD-10 | Name every group with a singular noun, never a registry verb, and keep every leaf at most 3 command tokens below the binary. UX-CLI-07 owns "groups are nouns". **pinned:** depth 3, singular. | A verb group (`export plugin`, `generate ci`) breaks `<noun> <verb>` guessing. A fourth level means a noun belongs in a flag. | Walk the tree. A group name that is a registry verb is a finding. Fail when `len(path) > 3`. Run a plural heuristic on group names. | DET (P1) | SHOULD |
| ARGS-CMD-11 | Keep at most 30 top-level commands. Use flat hyphenated `verb-noun` leaves only in tools that have no groups. **pinned:** 30. A house convention: 4 of 5 held-out foreign tools exceed it, which is not evidence against it. | A tool that mixes groups and hyphenated leaves has two grammars. A wide root clutters help and completion (Docker regrouped at 40). | Count top-level commands. In a tool with any group, report top-level `^[a-z]+-[a-z]+$` leaves that are not in the local table. | DET (P1) | CONSIDER |
| ARGS-CMD-12 | Ship the registry inverse of every verb that has one, in the same group. The inverse's operands are a prefix of its partner's operands: same names, same order. Extra partner operands are creation data. | The agent that finds `add` guesses `remove` with the same argument. grim `add <REFERENCE>` vs `remove <KIND> <NAME>` breaks the guess, and `config registry use` has no inverse. | For each leaf with an inverse, check that the sibling exists and that the inverse's operand ids are a prefix of the partner's. Exemptions need a reason. | DET (P1, P3) | SHOULD |
| ARGS-CMD-13 | Give a command at most one convenience alias. It must be visible in help, come from the pinned set (`rm`→`remove`, `ls`→`list`, `x`→`exec`), appear on every leaf with that verb, and never shadow a built-in. Hidden working aliases exist only as ARGS-EVO deprecation rows. **pinned:** the alias set. | Hidden or per-command aliases cannot be discovered and cannot be retired safely. grim has 4 hidden working aliases. | Alias discovery is source-parse only (P5); a help walk cannot see hidden aliases. Check set membership, the uniform-per-verb condition and shadowing. Every hidden alias must map to a deprecation row. A tool that publishes an alias list also gets a probe that runs every listed alias. | DET (P1, P5) | SHOULD |
| ARGS-CMD-14 | Make a mode flag its own command when it changes the record type or the top-level key set beyond serialisation, the exit-code contract, the side-effect class beyond withholding writes, or how operands are read (jq `-f`, `--args`). A format selector (`--format`, `--json`, `--message-format`) is exempt, and `--check`, `--diff` and `--dry-run` stay flags. Another flag may add optional keys to the output. It never removes, nulls or retypes a key that the default run emits. A flag that replaces the format selector's output with bytes that do not parse as one JSON document, or moves the document to stderr, is a finding on that flag: make the combination a usage error (FAM-VOC-10) or keep the document on stdout. An operand slot has one grammar: when a value can be a name, a path, a URL or a glob, each branch gets its own flag or a required marker (`./`, `file:`), and a value that matches no branch (a missing path read as a glob) is an error naming the value, never an empty match. | `ocx self update --check` is a different command inside one clap struct: a script written against one mode misreads the other. A flag that drops a key or re-types an operand breaks a caller that learned the default shape. Held-out 2: `rg --json --files`, `ruff --output-format json --fix --diff` and `docker ps -q --format json` print non-JSON at exit 0. uv 0.13.9 `pip install req.txt` resolves a package `req-txt`; markdownlint-cli 0.50.1 skips a missing `nonexist.md` operand as a glob that matches nothing, exit 0. | Run default and flagged modes on a fixture. Diff record type, top-level key set and exit-code set. Differential run: `cmd` against `cmd <flag>` for every non-format flag; a removed, nulled or retyped key, or stdout that no longer parses as one JSON document, is a finding. Operand grammar: for each slot whose help names two or more kinds (`file\|directory\|glob`, `NAME\|ID`), pass `zz-no-such-path` and `./zz-no-such-path`; exit 0 with no stderr line naming the value is a finding. Operand re-type pre-filter (P9). A reviewer judges the side-effect class and confirms re-type hits. | DET (P9) + JUDGE "does the flag change the verb?" | SHOULD |
| ARGS-CMD-15 | Give every `--check` flag and every `check` command in a tool one exit contract: 0 when nothing would change, the code the stability document declares for pending work when something would, and an error code that is neither 0 nor the pending code for every error, a missing input such as an absent lockfile included. Never exit 0 for "a change is available". A tool that declares no pending-work code gets a finding on the missing declaration, not on the number. **pinned:** pending work is 65 in sysexits tools and 1 in 0/1/2 tools; usage keeps the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05). | CI gates and agents read the exit code. ocx `update`, `lock` and `upgrade --check` exit 65 on drift, while `self update --check` exits 0, so the gate passes silently. `cargo fmt --check` exits 1 for drift and for a syntax error, so an agent loops reformatting a file that formatting cannot fix. | Run each gate against a clean, a drift and a `check_error` fixture. Require 0, the declared pending code, and a code outside {0, pending}. | DET (P9) | MUST |
| ARGS-CMD-16 | Give two leaves with the same verb in two tiers the same effect class and identical specs for every shared flag. Let them differ only in input source (manifest or lock vs explicit identifiers), and name the tier in the first help sentence. | ocx `pull` renders and `package pull` does not. The agent cannot see that from the name. | Compare the attribute tuple of each shared long flag across the twin pair. The reader asks: "does the twin do strictly the same work, only from another input source?" | DET (P1) + JUDGE "twin test" | SHOULD |
| ARGS-CMD-17 | Dispatch to an external subcommand only for a name that is not a built-in, an alias, a hidden deprecated name or a name in the ARGS-EVO `retired` table. A reserved name resolves to its built-in or its tombstone (ARGS-EVO-08), and PATH is never consulted for it. | A PATH binary named after a removed command (`ocx-run`) silently takes over a call an agent remembers. This is supply-chain-shaped. | Put `<bin>-<name>` on a temp PATH for one built-in, one alias, one hidden deprecated name and each retired name. The built-in or alias must run; the retired name must give the tombstone, not the external. | DET (P10) | MUST |
| ARGS-CMD-18 | Exit 0 from a report command (diff, plan, status, inspect) that ran to completion, whatever it found. A command named for a verdict (`check`, `lint`, `verify`, `test`, and the registry's `validate`) and every catalog check script (FAM-GATE-23) gates by default and needs no `--check`. Any other command gates only through the single flag `--check` (ARGS-CMD-15). Never add `--exit-code`, `--detailed-exitcode` or `--exit-zero` as a second spelling. | A report whose default exit is non-zero is unusable in a pipeline without `\|\| true`. Three gate spellings make the agent learn each tool separately. | P11 on a drift fixture: a report exits 0 and `--check` exits the pending code; a verdict command exits the pending code with no flag. Flag names matching the gate-spelling regex are findings. | DET (P11) + JUDGE "does this command's purpose conclude with a verdict?" for leaves outside the verdict list | SHOULD |
| ARGS-CMD-19 | Make `--quiet` remove the stdout payload and nothing else: errors stay on stderr with their normal exit code, and every exit code equals the run without `--quiet`. Only a predicate command (`has`, `contains`), whose answer is its exit status, may print nothing by design; a gate never masks an error. FAM-VOC owns the `--quiet` spelling. | `grep -q` with a hit and a missing second file exits 0 (measured, POSIX-specified): an agent that copies that shape into a gate misses the error. `git diff --quiet` shows the correct shape (0 B stdout, exit 128 with text on error). | P12: run `<cmd> --check --quiet` on clean, drift and error fixtures. Require empty stdout in all three, the exit codes of the run without `--quiet`, and non-empty stderr on error. | DET (P12) | SHOULD |
| ARGS-CMD-20 | Give `--diff`, `--fix` and `--write` one meaning each. `--diff` prints the would-be change as a unified diff on stdout and alone never changes the exit code (with `--check`, ARGS-CMD-15 decides it). `--fix` and `--write` apply the change, exit 0 when the end state is clean, and are declared `conflicts_with` `--check` in the parser (ARGS-CMD-05). Never add an "exit non-zero after fixing" flag: run `--fix`, then `--check`. `--dry-run` follows UX-ACT-13. | `ruff format --diff` exits 1 when files differ while `black --diff` does not. `ruff check --fix --exit-non-zero-on-fix` exits 1 on a clean end state (measured), a third meaning of exit 1 beside drift and error. | P5: the `--fix`/`--check` relation is declared. P11: `--diff` on the drift fixture exits as the same run without `--diff`; `--fix` on the drift fixture exits 0 and a following `--check` exits 0. | DET (P5, P11) | SHOULD |
| ARGS-CMD-21 | retired: not minted. The followup's lock-policy rule (`--locked` and `--offline` independent, bare `--frozen` reserved) and its P13 stale-lock probe moved to FAM-VOC-09, which owns `--locked`/`--frozen` (clijson-conflicts D12). | n/a | n/a | n/a | retired |
| ARGS-CMD-22 | List every discovered external in the root `--help` or in `<bin> plugin list`, with its resolved path, and warn on a non-executable file, on a name shadowed by a built-in or reserved name, and on two PATH entries for one name. Forward `--help` after the external's name to the external unchanged, and make `<bin> help <name>` equal `<bin>-<name> --help`. Pass the external the user's arguments after the name, without the name. | An agent cannot find a plugin it cannot list. `git foo --help` looks for a man page and fails while cargo, docker and ocx forward it. Two argv conventions (cargo passes the name, git and ocx do not) break a plugin shared across the family. | P10 extended: plant `<bin>-zed`. Require the root help or listing to name it with its path, `<bin> zed --help` to print the external's output, and argv to equal the user's tail. | DET (P10) | SHOULD |
| ARGS-CMD-23 | Resolve an external subcommand only from absolute PATH entries; skip empty and relative entries (`.`, `./bin`). Resolve the path once, and print it in the ARGS-CMD-22 listing and under `--verbose`. Never print an install or search hint built from the typed token (UX-CLI-10 owns that clause; P14 checks it here too). Binds family tools that dispatch externals. | Measured: git, cargo and ocx execute a planted `./<bin>-zed` under `PATH=.:$PATH` and `PATH=:$PATH`. An agent that changes directory into an untrusted checkout runs the checkout's binary under a plausible name. | P14: run the planted-binary test with PATH holding `.` and an empty entry. The planted binary must not run, and stderr must not suggest an install command. | DET (P14) | MUST |
| ARGS-CMD-24 | Declare every command's operand arity. A command with no operand rejects any operand, and a command with at most N operands rejects operand N+1, with the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05) and a message naming the surplus token (commander `.allowExcessArguments(false)`; clap and argparse reject by default). Passthrough argv after `--` is exempt. | A surplus operand that is silently dropped turns a wrong call into a plausible success (`pip list extra` lists everything, exit 0). | P15: `<cmd> zz-surplus` (after any required operands) exits in the usage class with empty stdout, and stderr contains `zz-surplus`. On a variadic tail, P15 runs the ARGS-CMD-14 missing-path probe instead. | DET (P15) | MUST |
| ARGS-CMD-25 | Decide the request from argv, env and config only. Never choose the verb, the method, the target set or the accepted operands from whether stdin is a terminal, a pipe, an empty file or closed. Read stdin as data only when an operand or flag says `-`, or when the command is documented as a filter that reads stdin whenever no input operand is given. Stdin's terminal state may gate a prompt and nothing else (CLI-09, SW-CLI-31); colour and animation follow the output streams (UX-CLI-20, UX-CLI-21). | An agent always runs with a non-terminal stdin, so it gets the branch that the docs and examples do not show. httpie 3.2.4 `http example.org` sends POST, not GET, when stdin is `/dev/null` or a pipe, and then rejects `hello=world` with `cannot be mixed`. ripgrep 14.1.1 `rg foo` searches the working directory under `/dev/null` and stdin under a pipe (held-out 2, NC8). `if not sys.stdin.isatty(): body = sys.stdin.read()` is the shape agents copy. | P16: run each command that takes an operand or mutates three times, with stdin `/dev/null`, `printf x \|` and a pty. Diff verb, targets and exit code. Static: a stdin terminal test (`isatty`, `is_terminal`, `IsTerminal`) outside a prompt gate is a candidate. | DET (P16) + static grep | MUST |

### Pinned verb registry (ARGS-CMD-06, 07, 08, 09, 12)

"Forbidden" means "never a leaf name for this effect". "Gloss" lists the words, besides the verb, that may open the leaf's help summary (ARGS-CMD-09); a gloss word may be a forbidden leaf name, because the gloss constrains summaries, not names. Source: [command-taxonomy-and-verbs.md](cliarg-command-shape/command-taxonomy-and-verbs.md) section 9, with the decisions from the Verdict applied.

| Verb | Effect class | Inverse | Gloss | Forbidden synonyms |
|---|---|---|---|---|
| `add` / `remove` | declare / undeclare an entry in the project manifest | each other | declare / undeclare, delete | `append`, `insert`, `require` / `delete`, `rm`, `erase`, `drop` |
| `install` / `uninstall` | materialize into the host or client / delete the files and the install record | each other | materialize / remove, delete | `setup` (artifacts), `deploy` / `purge`, `destroy` |
| `list` | enumerate a collection | none | enumerate, show | `ls`, `enumerate`, `catalog` |
| `show` | read one entity record, or its content | none | print, display, read | `info`, `display`, `view`, `print` |
| `get` / `set` / `unset` | read, write or delete one scalar key in a keyed store | `set`↔`unset` | print, read / write / remove, clear | `read`, `write`, `assign`, `configure` |
| `inspect` | report the metadata or resolution of a reference without mutating | none | report, describe | `describe`, `examine`, `probe` |
| `search` | find entries by a query | none | find, query | `find`, `query`, `lookup` |
| `init` | scaffold project files in the current directory | none | create, scaffold, initialize | `new`, `scaffold`, `bootstrap` |
| `setup` | adopt or refresh host-level integration, idempotent | none | set, configure, adopt | `configure`, `integrate` |
| `build` | produce a local artifact from local source, no network | none | compile, assemble, produce, pack, create | `create`, `make`, `pack`, `generate` |
| `create` / `delete` | make / destroy a record in a stateful system | each other | make, register / destroy, remove | `new`, `allocate` |
| `push` / `pull` | upload bytes to a remote store / download into the local store without activating | each other | upload, send / download, fetch | `upload`, `put` / `fetch`, `download` |
| `publish` | make a set discoverable (push plus index, announce or cascade) | none | release, announce | `release` (outside grim), `deploy` |
| `export` / `import` | write / read a portable offline bundle | each other | write, bundle / load, read | `dump`, `backup` / `load`, `restore` |
| `vendor` | write a relocatable self-contained tree | none | write, copy | `bundle`, `freeze` |
| `exec` | run an external command in the composed environment | none | run, execute | `run`, `invoke`, `launch` |
| `lock` | resolve and write pins | none | resolve, pin, write | `freeze`, `pin`, `resolve` |
| `update` / `upgrade` / `sync` | see ARGS-CMD-08 | none | refresh, re-resolve / move, bump / converge, refresh, mirror | `refresh`, `renew` / `bump` / `reconcile`, `mirror` |
| `check` / `validate` / `verify` / `test` | drift vs expected state, never writes / static schema check / crypto or attestation check / run a candidate locally. The `check` verb names a command, and `--check` names the gate flag on a mutating command; both obey ARGS-CMD-15, and all four gate by default (ARGS-CMD-18). | `verify`↔`sign` | verify, compare / check / check / run, try | `diff`, `audit` / `lint`, `parse` / `confirm` / `try`, `preview` |
| `sign` / `attest` | add a signature or attestation | `verify` | stamp / sign, record | `stamp`, `notarize` |
| `login` / `logout` | store / remove registry credentials | each other | log, store, authenticate / log, remove | `auth`, `signin` |
| `allow` / `revoke` | grant / withdraw consent | each other | grant, trust / withdraw | `deny`, `trust`, `approve` |
| `select` / `deselect` | mark one entry current | each other | mark, use / unmark, clear | `use`, `default`, `switch` |
| `copy` | duplicate to another registry or location | none | duplicate | `cp`, `clone`, `promote` |
| `clean` / `prune` | garbage-collect unreferenced local data / delete entries matching a staleness predicate (needs `--dry-run`) | none | remove, collect / delete, remove | `gc`, `purge`, `tidy` / `trim`, `expire` |
| `why` | explain which declaration or rule caused a state, read-only | none | explain, show, trace | `explain`, `trace` |

**Noun leaves** (read-only reports, closed list): `status`, `version`, `about`, `context`, `schema`, `env`, `deps`, `receipt`, `which`, `completion`, `tui`, `mcp`. ARGS-CMD-09 skips them.

**Scope decision.** A *single-verb tool* (a check script whose name carries the verb, for example `cleanup_check.py`) may name its subcommands after the object checked. The registry binds multi-verb tools only.

## Deterministic checks

All probes read one normalised **surface dump**: `surface_dump.py` (FAM-GATE) builds it from a clap-exported JSON (ocx `cli.json` shape), a recursive help walk, argparse introspection or a commander walk. Help walks use the per-framework adapters of FAM-GATE-30 (clap `Commands:`, cobra `CORE COMMANDS`, cargo `--list`, git `help -a`), and a walker never treats a help exit code as failure (FAM-GATE-28: git `-h` exits 129, npm `--help` exits 1). Each node carries `path[]`, `summary`, `aliases[] {name, visible}`, `hidden`, and `args[] {long, short, id, value_name, required, repeatable, value.type, hidden, passthrough}`. An arg with no `long` is an operand. `passthrough` is true for anything after `--` (`last = true`, `trailing_var_arg`, `value_terminator`).

Finding line, text form: `<tool> <cmd path>: ARGS-CMD-NN: <message> [fix: <suggestion>]`. JSON form: the FAM-GATE finding record (`rule`, `severity`, `tool`, `path`, `message`, `fix`). Exemptions come from `exemptions.toml` (FAM-GATE-05) with a cited decision; they suppress ARGS-CMD findings only, never a UX-CLI, UX-ACT or language-set finding. Stale exemptions fail. A foreign tool's hit prints as INFO (Scope). A JUDGE row reports `unverified: reading heuristic` and never counts toward a DET pass rate.

### Group A: surface walk (dump only)

**P1 tree and leaf lint** (rules 01, 06, 09, 10, 11, 12, 13, 16).
- Inputs: the dump, plus `vocabulary.toml` sections `[verbs]` (verb, gloss[], inverse, forbidden[]), `[noun_leaves]`, `[local_verbs]`, `[operand_pairs]` (path, operand ids, category), `[aliases]`, `[limits] depth=3 top_level=30`, and the FAM-GATE-12 baseline dump for rule 06.
- Algorithm, one bullet per rule:
  - 01: `ops = [a for a in args if not a.long and not a.passthrough]`. Fail if `len({a.id for a in ops if not a.repeatable} ∪ {kind of repeatable}) > 1` and `(path, [a.id])` has no `[operand_pairs]` entry. The entry's category must be one of `intrinsic_pair`, `program_inputs`, `subject_placement`, `revision_pathspec`. Fail a `subject_placement` entry whose second operand is required.
  - 06: `leaf = path[-1]`. If `leaf ∈ forbidden_of(v)`: the message is `use <v>, or the verb of its actual effect class (ARGS-CMD-07)`, red when the leaf path is absent from the baseline, SHOULD otherwise. Else if `leaf ∉ verbs ∪ local_verbs ∪ noun_leaves`: INFO.
  - 09: `w = summary.split()[0].lower()`, stripped of `es`/`s`. Fail if `w ∉ {leaf} ∪ gloss(leaf)`. Skip noun leaves.
  - 10: fail if a group name ∈ verbs, or if `len(path) > depth`. Warn on a group name ending in `s` that is not in `[plural_ok]`.
  - 11: fail if `len(top_level) > 30`. Fail in a tool with a group node when a top-level leaf matches `^[a-z]+-[a-z]+$` and is not in `local_verbs`.
  - 12: for each group, for each leaf with `inverse(leaf)`: fail if the sibling is missing. Fail if the inverse's operand id list is not a prefix of its partner's (the shorter of the pair is the inverse when the registry names no direction: `remove` of `add`, `uninstall` of `install`, `unset` of `set`).
  - 13: an alias ∉ `[aliases]`, or mapped to a verb other than its own, or more than 1 per node, or hidden without a deprecation row is a finding. If one leaf with verb v has alias a, every leaf with verb v must have it. The alias inputs come from P5; the dump's `aliases[]` only adds visible ones.
  - 16: group leaves by name across groups. For each pair, compare the `(value.type, short, repeatable, num_args, default, choices, require_equals)` tuple per shared long flag. Any difference is a finding.
- Known false positives:
  - 01: a repeatable filter after a subject (`package prune <PACKAGE> [TAGS]...`, `package import <INPUT> [PACKAGES]...`) is reported. Allowlist it with a category or convert it.
  - 09: verb person (`Runs`) strips correctly. A summary that opens with a gloss-less word (`Pre-warm`) is a true finding, fixed by rewording, not by growing the gloss.
  - 06: `local_verbs` grows on first adoption. ocx needs about 15 entries. A foreign tool's outside-registry count (22 to 76 leaves) is INFO by design.
  - 16: twins that truly differ by input source report operand-name differences (`NAMES` vs `PACKAGES`). Compare flags only, not operands.

**P2 one concept, one form** (rule 02).
- Inputs: the dump and `[concepts]`, a role-keyed synonym map, for example `subject.package = [packages, package, identifier, source]`, `dest.package = [identifier, to]` and `ctx.repo = [repo]`.
- Algorithm: key each operand id and each long flag name: lowercase, strip `-`/`_`, strip a trailing `s`, map through `[concepts]` with the role taken from the arg's position (an operand is the subject; a flag uses the map entry, `dest` or `ctx`). Fail on any key that has both `flag` and `operand` forms in one tool. Fail a `dest.*` or `ctx.*` key that appears as an operand.
- Finding: `grim remove: ARGS-CMD-02: concept 'kind' is an operand here and a flag in add, install, search, build, release, schema`.
- False positives: an unmapped name used with two roles, for example `registry` as the login subject and as the `index sign` destination. Mapping it as two concepts silences the finding.

**P3 sibling operand drift** (rules 03, 12).
- Algorithm: group by concept key across the tool. Compare `(value_name, index, required, repeatable)`. A plural `value_name` with `repeatable=false`, or the reverse, is a finding. A type-word `value_name` (`IDENTIFIER`, `STRING`, `VALUE`, `ARG`, `ARGS`, `INPUT`) is a finding unless allowlisted.
- False positives: a deliberate singular command (`package claim <PACKAGE>`) beside plural siblings is correct. Only the name and the plural/repeatable agreement are checked.

**P4 required-flag screen** (rule 04).
- Algorithm: `select(.long and .required)`. A name that matches `identifier|package|source|name|spec|root|path|repo|host|pr` gets a finding when the node has no required non-passthrough operand **and** fewer than 2 variadic slots.
- False positives: a destination role named `--identifier` on a push-shaped command that already has a content operand (`config push <CONFIG> --identifier`). Those pass the screen because the operand slot is taken.

### Group B: static parse (source)

**P5 hand-coded relations and alias discovery** (rules 05, 13, 20).
- Rust: `rg -n 'cannot be (used|combined) with|mutually exclusive|requires .--' --glob '*.rs'` in command and option modules. Drop doc comments, `#[arg(help...)]` strings and test assertions. Each remaining `bail!`/`Err` site needs a matching `conflicts_with`/`requires`/`ArgGroup`, or `// allow-handcoded: <reason>`.
- Python: `parser.error(` outside an `add_mutually_exclusive_group`.
- Go: every `cobra.Command{` literal with `Run`/`RunE` must have `Args:`. Hand-coded exclusivity in `PreRunE` gets a finding.
- Rule 20: every declared `--fix` or `--write` has `conflicts_with` `check` (or an `ArgGroup` holding both).
- Aliases (rule 13): this is the only alias detector. A help walk sees clap's `[aliases: ...]`, cobra's `ALIASES` block and cargo's `alias:` rows, but never a hidden alias (npm's `isntall`). Collect `alias *=|aliases *=|visible_alias|hide *= *true|MarkHidden` hits; each hidden one must map to a deprecation row or carry `// internal:`. For a tool that publishes an alias list, run every listed alias with `--help` and require exit 0.
- False positives: a relation that crosses the env or config layer cannot be declared in clap, for example ocx `--frozen` vs `OCX_REMOTE` (`app/context.rs:1665`). It is allowed with the comment.

### Group C: binary probes

**P6 relation error text** (rule 05).
- Algorithm: for each declared pair in a native dump (`conflicts_with`, `requires`), run `<bin> <cmd> --a [v] --b [v] 2>&1`.
- Require the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05), and require stderr to match both long spellings. Match the spellings by regex, not the full string, because clap wording drifts between 4.x minors.
- A help-walk dump carries no relation edges. Without a native dump, print `did-not-run: ARGS-CMD-05 (relations)` (FAM-GATE-02) and stop; never report a pass.

**P9 mode-flag and gate contract** (rules 14, 15).
- Inputs: per command, three fixture directories declared in `vocabulary.toml [fixtures]`: `clean`, `drift` (known pending work) and `check_error` (a missing input, such as an absent lockfile, or a syntax error). The pending-work code comes from `vocabulary.toml [exit] pending`, which mirrors the tool's stability document.
- Algorithm:
  - 15: no `[exit] pending` declared is one finding on the tool, and the numeric checks are skipped. Otherwise, for every `--check` flag and every `check` leaf: `clean` must exit 0, `drift` must exit the pending code, and `check_error` must exit a code outside {0, pending}.
  - 14 key set: run `<cmd> --format json` and `<cmd> <flag> --format json` on `clean` and `drift` for every flag except format selectors, `--check`, `--diff` and `--dry-run`. A record type or top-level key that the default run emits and the flagged run removes, nulls or retypes is a finding. An exit-code set beyond {0, pending, the default run's codes} is a finding.
  - 14 non-JSON override: for every flag, a `<cmd> <flag> --format json` run whose stdout fails the FAM-GATE-07 loader, or is empty while stderr parses as JSON, is a finding.
  - 14 operand grammar: for each operand slot whose help names two or more kinds, run `<cmd> zz-no-such-path` and `<cmd> ./zz-no-such-path`. Exit 0 with no stderr line naming the value is a finding.
  - 14 operand re-type pre-filter: for every flag, run `<cmd> zz-literal` and `<cmd> <flag> zz-literal`. A pair where one run reports `zz-literal` as a file to open (`No such file`, `ENOENT`, `cannot open`) and the other does not, or where only one run exits in the usage class, goes to the reviewer (jq `-f`, `--args`).
- Static fallback without fixtures: grep the `--check` doc comments for `exits? (0|65|1)` and compare with `[exit] pending`.
- False positives: a tool without JSON output falls back to exit-code comparison only.

**P10 external-subcommand precedence and listing** (rules 17, 22).
- Algorithm, rule 17:
  - Make a temp dir holding `<bin>-<builtin>`, `<bin>-<alias>`, `<bin>-<hidden-deprecated>` and `<bin>-<retired>`, each `echo EXTERNAL`.
  - Run `PATH=tmp:$PATH <bin> <name> --help` for the built-in and the alias, and `PATH=tmp:$PATH <bin> <name>` for the hidden and retired names.
  - Fail if stdout contains `EXTERNAL` for any of them. The retired name must print the ARGS-EVO-08 tombstone.
- Algorithm, rule 22: plant `<bin>-zed` printing its argv. Require the root `--help` or `<bin> plugin list` to name `zed` with its resolved path, `<bin> zed --help` to print the external's output, `<bin> help zed` to print the same, and the external's argv to equal the user's tail without `zed`.
- Retired names come from the ARGS-EVO `retired` table, or from the baseline-minus-current dump diff.
- Measured on ocx HEAD fae8ca750 (0.7.0): `ocx run hello` printed `EXTERNAL ocx-run args=hello` with exit 0 (twice, wave 1 and wave 2). `ocx status` ran the built-in. `ocx zed --help` forwarded `--help`, argv excluded the name, and root help listed no external.

**P11 gate versus report** (rules 18, 20).
- Inputs: the P9 fixtures, and the verdict list `{check, lint, validate, verify, test}` plus catalog check scripts.
- Algorithm:
  - 18: on `drift`, a leaf outside the verdict list must exit 0 without flags and the pending code with `--check`. A verdict leaf must exit the pending code with no flag. Any long flag matching `exit-code|detailed-exitcode|exit-zero|fail-on|strict-exit` is a finding. A leaf outside the verdict list whose default run exits non-zero on `drift` goes to the reviewer ("does this command's purpose conclude with a verdict?").
  - 20: on `drift`, `<cmd> --diff` must exit as `<cmd>` does. `<cmd> --fix` (or `--write`) must exit 0, and a following `<cmd> --check` must exit 0.
- False positives: `--strict` is not a gate spelling here; FAM-VOC-11 uses it to promote advisory findings.

**P12 quiet** (rule 19).
- Algorithm: run `<cmd> --check` and `<cmd> --check --quiet` on `clean`, `drift` and `check_error`. Require empty stdout for every `--quiet` run, equal exit codes per fixture, and non-empty stderr on `check_error`.

**P13** is not an ARGS-CMD probe. The followup's stale-lock probe moved with its rule to FAM-VOC-09.

**P14 PATH hygiene** (rule 23).
- Algorithm: in a scratch directory, create an executable `./<bin>-zed` that prints `PLANTED`. Run `PATH=.:$PATH <bin> zed` and `PATH=:$PATH <bin> zed` from that directory. Fail if stdout contains `PLANTED`. Fail if stderr matches `install|add .*zed|search .*zed` with the typed token.
- Measured: git 2.43.0, cargo 1.100.1 and ocx 0.7.0 HEAD each ran the planted binary under both PATH forms and exited 0.

**P15 operand arity** (rule 24).
- Algorithm: for every leaf, fill its required operands from `[fixtures]` (or a placeholder), then append `zz-surplus` before any `--`. Require the usage class (FAM-VOC-10), empty stdout, and `zz-surplus` on stderr.
- Variadic tail: for a leaf whose last operand is repeatable, `zz-surplus` is a legal operand. Append `zz-no-such-path` instead when the operand is path-typed, and require a non-zero exit or a stderr line that names `zz-no-such-path`.
- Static fallback: commander sources must call `.allowExcessArguments(false)` on the root program; cobra commands must set `Args:` (P5).

**P16 stdin-state invariance** (rule 25).
- Algorithm: for every leaf with an operand or a mutating verb, run the same argv three times: `<cmd> ... </dev/null`, `printf x | <cmd> ...`, and `timeout 30 script -qec '<cmd> ... 2>/dev/null' /dev/null` (stdin a pty). Observe the effect through `--dry-run`, an offline or echo mode, or a recording fixture (a local HTTP listener, a scratch tree). Fail when the verb, the method, the target set or the exit code differs. A timeout under the pipe run is a finding (the command waited on stdin it was not told to read).
- Static: grep `isatty\(0\)|stdin\(\)\.is_terminal|sys\.stdin\.isatty|IsTerminal\(.*Stdin`. Each hit that is not followed by a prompt call or a colour decision goes to the reviewer.
- Known false positives: a documented filter with no input operand reads stdin in all three runs; the pipe run then differs in content only, which is not a finding.

**P7, P8 cluster and token pre-filters** (rules 07, 08). These do not decide; they only feed JUDGE.
- P7 normalises the summary (lowercase, articles stripped, first 3 content words) across all family dumps and emits clusters that have more than 1 distinct leaf name.
- P8 greps `update|upgrade|sync` summaries for a discriminator token: `lock`, `snapshot`, `cache`, `index`, `binary`, `manifest`, `constraints`, `every`, `whole`. Summaries without one go to the reviewer.

## Applied to the fleet

Versions: ocx HEAD fae8ca750 (0.7.0 pre-release) and ocx 0.6.8 installed, grim 0.16.0 installed (0.17.1-dev source), scripts at the working tree. Evidence is cited by audit section or by the wave-2 followup (FU).

| Rule | ocx | grim | check scripts and secondary CLIs |
|---|---|---|---|
| 01 subject operand | **Satisfies** except 2 to review: `package import <INPUT> [PACKAGES]...` and `package prune <PACKAGE> [TAGS]...` (ocx audit, Positionals); neither fits a pinned category. Passthrough after `--` on `exec`, `package exec`, `package test` and `patch test` is correct. | **Violates, 4:** `release <PATH> <REFERENCE>` (probed; both required, so not "optional placement"), and `remove`/`uninstall`/`why <KIND> <NAME>` (grim audit 3.1, 4.4). `config set <KEY> <VALUE>` is an intrinsic pair. | Scripts mostly satisfy (one homogeneous `paths`/`files` list, scripts audit). |
| 02 one form | Role-keyed: **satisfies** for the subject package. Destination is `--identifier` on `config push`, `patch push`, `package push`, `package create` and `package test`. **Violates, 1:** `package description push <IDENTIFIER>` passes the push destination as an operand. | **Violates:** `kind` is an operand on 3 commands and a flag on 6 (grim audit 4.1 #6). Manifest path has 6 spellings (4.1 #1; owned by FAM-VOC). | **Violates:** ocx-mirror `--spec` is a flag on 10 commands and an operand on 6. indexer `[root]` is an operand on 9 commands and `--root` on 1 (scripts audit #6); `--root` is context, so the operand form is the finding. |
| 03 sibling names | **Violates:** subject package has 4 names (`PACKAGES` 14, `IDENTIFIER` 5, `PACKAGE` 3, `SOURCE` 1). Project tier uses `NAMES` 6 vs `IDENTIFIERS` 2. 2 required/optional mismatches (`patch publish [BASE-ID]`, `index catalog [REGISTRY]...`) (ocx audit class 6). | **Violates:** `<REFS>` vs `<REFERENCE>`. `[PATH]` has 2 meanings (grim audit 4.4, 4.9). | Unmeasured beyond names (`files` 13, `paths` 11). |
| 04 required flags | **Satisfies** on a role reading of all 12 required flags. The 3 `--identifier` are destinations with the content operand taken, and `package test` has 2 variadic slots. | **Satisfies** (no required flags in the audit). | **Violates:** 12 `required=True` in scripts, subject-shaped ones included (`boundary_check --repo`, `utm_check --host`). indexbot has 7 required flags, all flags (`--pr-number`). The required boolean in ocx-mirror `patch.rs:77` is routed to ARGS-VAL. |
| 05 declared relations | **Mostly satisfies:** about 145 relation attributes in 36 files of `ocx_cli` (measured). Hand-coded residue: `options/forge_write.rs:91,97`, `conventions.rs:157`, `app/context.rs:1648,1665`. The last two cross the env layer and are legitimate. | **Satisfies:** about 77 declared attributes. The `config.rs` "mutually exclusive" hits are test assertions. | ocx-mirror `sbom.rs:57-77` is declared. Scripts: 3 of 60 use `add_mutually_exclusive_group`; `parser.error` residue is unmeasured. |
| 06 registry membership | **New commitment:** needs a `local verbs` table (`announce`, `attest`, `claim`, `repair`, `regenerate`, `activate`, `cascade`...). **Existing forbidden synonyms (SHOULD):** `package create` (should be `build`), `patch freeze` (`lock` synonym). Noun leaves outside the list (`index catalog`, `package sbom`, `shell state`) are INFO. | **Existing forbidden synonyms (SHOULD):** `config registry rm` (should be `remove`), `fetch` (forbidden under `pull`; its effect is `show`), `describe` (should be `inspect`), `config registry use` (should be `select`). `completions` (should be `completion`) and noun leaf `config registry fields` are INFO. | indexer noun leaves (`site`, `ratings`, `downloads`, `state-key`) are INFO. Check scripts are exempt as single-verb tools. |
| 07 one verb, one effect | **Violates:** `patch push` beside `patch publish` (ocx audit class 9). **Satisfies:** `update` x4 as one effect class (Verdict 5). | **Violates:** 7 removal spellings and 7 read spellings (grim audit 4.1 #8, #9). | **Violates:** cross-tool, `describe` vs `inspect`, `fetch` vs `pull`, `build` vs `package create`, `use` vs `select` (taxonomy section 4). ocx-mirror has `check`, `validate` and `describe` in one tool, unprobed. |
| 08 update/upgrade/sync | **Satisfies** in substance, but `index sync` vs `index update` differ only in breadth, and the summaries must say "every" vs "named". | `update` only: satisfies. | indexbot `reconcile` would be `sync`. |
| 09 summary first verb | **Violates:** `patch push` "Publish..."; `pull` "Pre-warm...". `update` "Re-resolve..." passes through the gloss. | Unmeasured; `build` "Validate and pack..." would fail. | n/a |
| 10 tree shape | **Satisfies:** depth 3, all groups singular (ocx audit class 9). | **Violates:** `export plugin`/`export marketplace` is a verb group (grim audit 4.8). Depth 3 is fine. | **Violates:** ocx-mirror depth 4 `package pipeline generate ci`. |
| 11 width | **Satisfies** (26). | **Satisfies** (26, 27 in dev). | indexbot and indexer are flat, which is allowed (no groups). |
| 12 inverses | **Satisfies** (add/remove, install/uninstall, select/deselect, login/logout, allow/revoke; ocx audit class 9). | **Violates:** `config registry use` has no inverse. `remove <KIND> <NAME>` is not a prefix of `add <REFERENCE>`. `rate --remove` puts the inverse in a flag. | n/a |
| 13 aliases | **Satisfies:** 4 visible aliases (`rm`, `x` x2, `ls`). `index list` has `ls`, and no other `list` leaf exists. Hidden aliases need the P5 source parse to confirm none exist. | **Violates:** hidden working `consent deny` and `--url` (grim audit 4.12). The `hook [alias: consent]` class change happened in 0.17. | n/a |
| 14 mode flags | **Violates:** `self update --check` changes the key set (`status`, `identifier`, `skipped_reason`) and consults the network (source `self_group/update.rs`, FU A3). `update --check` passes (a gate flag). | **Violates:** `rate --remove` flips the effect (vote to retract). `status --check` is a live re-check: review. | Scripts' `--check BASELINE` (valued) vs boolean `--check` is a FAM-VOC name clash. |
| 15 gate contract | **Violates:** `self update --check` exits 0 on "update_available" (per `--help`; exit 75 unrun). **Conforms elsewhere:** `lock --check` exits 65 on drift and 78 when `ocx.lock` is absent (measured, FU A1); `update` and `upgrade --check` exit 65. | **Finding on the missing declaration:** single `--check`, no declared pending code. | Check scripts: 1 findings, 2 usage (FAM-GATE-23) conforms. indexer, indexbot and ocx-mirror pending codes unmeasured (Verdict 14). |
| 16 twins | **Violates:** `pull` (project tier renders, package tier does not). `exec` "Run" vs "Runs". Shared-flag identity is unmeasured beyond C04/C06 (one type per name). | n/a | n/a |
| 17 externals | **Violates:** retired `run` dispatches to a PATH `ocx-run` (measured twice at HEAD). 0.6.8 kept `run` as a hidden deprecated built-in, which won. Built-ins win (probed `status`). | Satisfies: no catch-all. | n/a |
| 18 gate vs report | **Satisfies:** no second gate spelling; `package cascade check` gates by default (0/65/64). | **Satisfies:** no second gate spelling. | Check scripts gate by default (FAM-GATE-23). ocx-mirror `check` and `validate` unmeasured. |
| 19 quiet | Unmeasured. | Unmeasured. | Unmeasured. |
| 20 diff/fix/write | Unmeasured; no `--fix` or `--diff` gate found in the audits. | Unmeasured. | Unmeasured. |
| 21 | retired | retired | retired |
| 22 external listing | **Violates:** root help lists no external (measured), and the ADR defers `ocx plugin list`. **Satisfies:** `--help` is forwarded and argv excludes the name (measured). | n/a (no catch-all). | n/a |
| 23 PATH hygiene | **Violates:** a planted `./ocx-zed` ran under `PATH=.:$PATH` and `PATH=:$PATH` (measured, FU B6). `ocx stauts` prints `ocx --global add ocx.sh/ocx/stauts` (also UX-CLI-10). | n/a (no catch-all). | n/a |
| 24 operand arity | Satisfies by clap default (unprobed per command). | Satisfies by clap default (unprobed per command). | argparse scripts satisfy by default. indexer (commander) unmeasured. |

Of the MUST rules, ocx fails 15, 17 and 23, and grim fails 01 and 15 (missing declaration). The fleet leader's argument mechanics are sound. Its gate contract and its external dispatch are what fail.

## AI-agent failure modes

Ranked by how often they bite: calling errors first, because every session makes calls and only some design commands.

| Rank | Failure class (mechanism) | Instances | Caught by |
|---|---|---|---|
| 1 | **Stale or foreign vocabulary**: the agent calls a verb from training memory or from a sibling tool. | `ocx run`, `ocx package info`, `grim hook allow`, `describe` in ocx, `inspect` in grim, `ls`/`rm` where undefined. | 06, 07, 13. ARGS-EVO tombstones. Pre-call habit: `<bin> <group> -h` and read the command list. |
| 2 | **Shape copying across siblings**: the agent assumes flag vs operand, order or name from the last command it saw. | `grim remove --kind skill x`, `grim release REF PATH`, `--identifier` vs `<PACKAGE>`. | 01, 02, 03, 12. Read the `Usage:` line every time: a `<UPPER>` token is an operand. |
| 3 | **Literal obedience to output and environment**: the agent runs a remedy printed by the tool, or a binary its working directory supplies. | `ocx --global add ocx.sh/ocx/<typo>`. A PATH `ocx-run` executes for a retired name. A checkout's `./ocx-foo` runs under `PATH=.`. | 17, 22, 23, plus UX-CLI-10. Sandbox rule: never run an install command taken from an error message. |
| 4 | **Exit-contract misread**: the agent assumes `--check` exit 0 means clean everywhere, reads exit 1 as "drift" when it was an error, or copies `grep -q` into a gate. | `ocx self update --check`; `cargo fmt --check` on a syntax error (exit 1, a reformat loop). | 15, 18, 19, 14. Before relying on a gate, run it on a clean and a broken input and note both codes. |
| 5 | **Silent acceptance**: a surplus operand or a re-typed operand produces a plausible success. | `pip list extra`; jq `-f` reading the program as a file name. | 24, 14. |
| 6 | **Synonym invention when designing**: the agent picks the verb from the prompt or its training mix. | `delete`, `info`, `get` for download, a fifth `update`, `push` plus `publish`. | 06 (deterministic on new leaves), 07, 08. |
| 7 | **Tier confusion**: the agent calls the twin in the wrong tier. | `ocx pull` vs `ocx package pull`. | 16 (tier word in the summary). |
| 8 | **Convenience over contract when designing**: the agent adds a second positional "because the first one is", makes the subject a required flag "because named is clearer", hand-codes a conflict, adds `--exit-code` beside `--check`, or a `--fix` that exits 1. | `rename OLD NEW KIND`, Alpic-style rewrites, `if a && b { bail! }`, `--exit-non-zero-on-fix`. | 01, 04, 05, 18, 20. |
| 9 | **Lifecycle gaps**: the agent writes the feature but not the inverse, or nests a verb group. | `use` without an inverse, `generate ci`. | 12, 10. |

## Open questions

Human decisions:
1. **grim `kind` becomes a flag.** `grim remove <NAME> [--kind K]` with kind required only when the name is ambiguous. This is a breaking change for 3 commands and needs an ARGS-EVO window. Confirm, or allowlist `<KIND> <NAME>` as an intrinsic pair and accept the add/remove asymmetry instead.
2. **Rename schedule** for `grim describe`→`inspect`, `grim fetch`→`show`, `grim config registry use`→`select`, `grim completions`→`completion`, `ocx package create`→`package build`, `ocx patch push|publish`→`patch rule push` / `patch descriptor push`, and `ocx self update --check`→`ocx self check` (the target is confirmed, Verdict 7). All are pre-1.0. Decide whether to batch them in one minor.
3. **`update` side effect across tools.** grim `update` re-materializes. ocx `update` writes the lock only unless `--pull`. Both are the same effect class under ARGS-CMD-08, but an agent moving between the tools will be surprised. Decide whether `update` materializes family-wide.
4. **Alias `x`.** Keep it (shipped, maps to `exec`) or shrink the set to `{rm, ls}`. Fuchsia forbids 1-character names. Agents gain nothing from it.
5. **ocx-mirror depth 4** (`package pipeline generate ci`). Restructure it, or exempt it as an internal CI tool.
6. **ocx external dispatch fix order.** ARGS-CMD-17 and 23 (MUST) need a reserved-name check and absolute-only PATH resolution in `app::plugin_dispatch`; ARGS-CMD-22 needs the listing the ADR deferred. Decide whether the listing ships with the two MUST fixes or after.

Another research round:
- **Effect-class test calibration** (ARGS-CMD-07). Run the heuristic with two independent reviewers over the full ocx+grim leaf set and measure agreement. The gloss column now exists; measure its ARGS-CMD-09 false-positive rate on the fleet.
- **Subject operand vs named-only for agent callers.** Revisit with transcript data: count agent call errors by operand shape. Alpic (2026) claims agents fail on positionals, and the fleet has no measurement.

## Sub-artifacts

- [cliarg-command-shape/operands-versus-flags.md](cliarg-command-shape/operands-versus-flags.md): the subject-only operand rule, the named-role test, required flags, one concept one form, declared relations, and the surface-dump queries.
- [cliarg-command-shape/command-taxonomy-and-verbs.md](cliarg-command-shape/command-taxonomy-and-verbs.md): the family verb registry, noun-verb order and depth, aliases, externals, twins, mode flags, and the measured cross-tool pairs.
- [cliarg-command-shape/followup-mode-flags-and-externals.md](cliarg-command-shape/followup-mode-flags-and-externals.md): measured exit contracts of `--check`, `--diff`, `--fix`, `--quiet` and lock flags across 15 tools, and the dispatch, reservation, listing, help and PATH-security behaviour of external subcommands (wave 2).
- [clijson-conflicts.md](clijson-conflicts.md): the wave-2 critic's cross-topic decisions, the MUST budget and the ARGS-CMD instruction list.
- [clijson-heldout/cli-arguments.md](clijson-heldout/cli-arguments.md): ARGS-CMD applied to git, gh, jq, npm, pip and cargo; false positives, unclear rows, new failure classes and dead checks.
- [clijson-audit/ocx-argument-surface.md](clijson-audit/ocx-argument-surface.md): ocx tree, 67 positionals, 12 required flags, verb reuse (grounding).
- [clijson-audit/grim-argument-surface.md](clijson-audit/grim-argument-surface.md): grim tree, `kind` forms, removal and read spellings, deprecation mechanisms (grounding).
- [clijson-audit/scripts-and-secondary-clis.md](clijson-audit/scripts-and-secondary-clis.md): scripts, ocx-mirror, indexer and indexbot primary-input forms and required flags (grounding).
- [clijson-topic-map.md](clijson-topic-map.md): rows M020 to M032 and the proposed `cli-arguments` / `clijson-reference` placement.

## Key sources

- https://clig.dev/ : prefer flags to args, verb consistency across objects, the update/upgrade confusion, abbreviation freeze.
- https://devcenter.heroku.com/articles/cli-style-guide : required role flags (`fork --from --to`), one obvious argument.
- https://fuchsia.dev/fuchsia-src/development/api/cli : noun-noun-verb, at most one positional, verb opposites.
- https://nix.dev/manual/nix/2.25/development/cli-guideline : noun-verb dialogue, singular lowercase groups.
- https://github.com/Azure/azure-cli/blob/dev/doc/command_guidelines.md : per-verb effect semantics, depth cost, one argument per concept.
- https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/approved-verbs-for-windows-powershell-commands : the only maintained verb registry with forbidden synonyms (updated 2026-03-31).
- https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/V1_chap12.html : POSIX guidelines 9, 10, 12, 13 and required options in a synopsis.
- https://pubs.opengroup.org/onlinepubs/9699919799/utilities/grep.html and https://pubs.opengroup.org/onlinepubs/9699919799/utilities/diff.html : `grep -q` exits 0 on a hit despite an error; `diff` 0/1/2.
- https://git-scm.com/docs/git-diff and https://git-scm.com/docs/git : `--exit-code` and `--quiet`; dispatch order builtin, external, alias; `--list-cmds=others`.
- https://docs.astral.sh/ruff/linter/ : ruff exit codes, `--exit-zero`, `--exit-non-zero-on-fix`.
- https://black.readthedocs.io/en/stable/usage_and_configuration/the_basics.html : `--check` 0/1/123, `--diff` without a gate, `--quiet` keeps internal errors.
- https://developer.hashicorp.com/terraform/cli/commands/plan : `-detailed-exitcode` 0/1/2 (error 1, diff 2).
- https://docs.astral.sh/uv/concepts/projects/sync/ and https://doc.rust-lang.org/cargo/commands/cargo-build.html : `--locked`, `--frozen`, `--offline` (routed to FAM-VOC-09).
- https://kubernetes.io/docs/tasks/extend-kubectl/kubectl-plugins/ and https://github.com/kubernetes/kubectl/blob/master/pkg/cmd/plugin/plugin.go : built-ins are never overridden, longest-match dispatch, `plugin list` shadow warnings.
- https://www.kubernetes.dev/resources/keps/2379/ : `kubectl_complete-<plugin>`, the one documented external-completion convention.
- https://cli.github.com/manual/gh_extension : extensions cannot override core commands; no PATH dispatch.
- https://github.com/docker/cli/blob/master/cli-plugins/manager/manager.go : plugin directories, builtin conflict detection, metadata handshake.
- https://doc.rust-lang.org/cargo/reference/external-tools.html and https://doc.rust-lang.org/cargo/reference/config.html#alias : cargo external dispatch, `cargo help foo`, aliases cannot redefine built-ins.
- https://github.com/rust-lang/cargo/issues/13629 : alias shadowing has warned since 1.58 and is still not an error (relabelled `S-needs-design` 2026-10-20).
- https://docs.rs/clap/latest/clap/struct.ArgGroup.html : declarative relations (clap 4.6.10).
- https://github.com/spf13/cobra/blob/main/site/content/user_guide.md : `Args` validators and `MarkFlags*` groups.
- https://www.docker.com/blog/whats-new-in-docker-1-13/ : regrouping 40 top-level commands while keeping the old syntax.
- https://alpic.ai/blog/agents-should-be-first-class-citizens-of-your-cli : the named-only counter-position (2026; the page metadata dates conflict).

## Revision log

2026-12-11, wave 2. One line per change: what, which IDs, why.

- Added the Scope paragraph (all rows): clijson-conflicts G1, foreign tools are INFO.
- ARGS-CMD-01: added the three operand-pair categories and a category field per allowlist entry; stays MUST. Held-out CLI FP4 (git, gh, jq).
- ARGS-CMD-02: MUST to SHOULD; rule keyed by subject, destination and context roles; P2 gained `ctx.*`. MUST budget; held-out CLI U3.
- ARGS-CMD-04: "context" added to the valued roles, so it reads consistently with the revised ARGS-CMD-02.
- ARGS-CMD-05: P6 prints `did-not-run: ARGS-CMD-05 (relations)` without a native dump; usage code uses the G2 phrase. Held-out CLI D8; G2.
- ARGS-CMD-06: MUST to SHOULD; new forbidden synonyms red through the baseline diff, existing ones SHOULD, outside-registry first-run leaves INFO; `fetch` removed from `show`'s forbidden list. Held-out CLI FP5 and the ARGS-CMD-06 wording note.
- ARGS-CMD-07: MUST to SHOULD, cites UX-CLI-07 as the per-level owner. clijson-conflicts S20.
- ARGS-CMD-09: rule now names the registry `gloss` column; the registry gained it. Held-out CLI U4.
- ARGS-CMD-10: cites UX-CLI-07 for "groups are nouns" instead of restating it. Shipped-owner rule.
- ARGS-CMD-11: marked a house convention that foreign tools do not follow; severity unchanged. Held-out CLI "eight SHOULDs" verdict.
- ARGS-CMD-12: operand-symmetry clause replaced with the prefix rule; P1 rule 12 updated. Held-out CLI U5 (`git remote add <name> <url>` vs `remove <name>`).
- ARGS-CMD-13: alias discovery is source-parse only (P5), plus a run-every-listed-alias probe. Held-out CLI D7.
- ARGS-CMD-14: rule text replaced with the X16 text; verification gained the flag-on/flag-off key-set differential and the operand re-type pre-filter. X16, held-out CLI U6 and NC7, held-out DOC C6. The followup's proposal to delete the exit-code clause is overridden by X16, which keeps it but exempts `--check`, `--diff` and `--dry-run`.
- ARGS-CMD-14 rationale: dropped the unfetched `rustup check` and `npm outdated` precedents in favour of the measured gate table. Followup A2.
- ARGS-CMD-15: "the tool's drift code" became the declared pending-work code, with a finding on a missing declaration; added the distinct error code and the `check_error` fixture; extended to `check` commands; usage named by the G2 phrase. Held-out CLI U7, followup A1 and A3, D10, D11, S39.
- ARGS-CMD-17: sharpened to reserve hidden deprecated names and the `retired` table, and to resolve them to the built-in or the ARGS-EVO-08 tombstone; the listing clause moved to ARGS-CMD-22 so one requirement has one row. Followup B1 and B2.
- ARGS-CMD-18 (new, SHOULD): gate vs report, with the X13 verdict-command insertion; `--strict` removed from the forbidden spellings; `lint` dropped from the report examples and `validate` added to the verdict list so the two lists do not overlap. Followup candidate, X13.
- ARGS-CMD-19 (new, SHOULD): `--quiet` removes the stdout payload only; cites FAM-VOC for the spelling. Followup candidate.
- ARGS-CMD-20 (new, SHOULD): `--diff`, `--fix`, `--write` meanings; `--dry-run` follows UX-ACT-13; "alone" added so `--check --diff` stays governed by ARGS-CMD-15. Followup candidate, X20.
- ARGS-CMD-21: retired row, never minted; text and stale-lock probe handed to FAM-VOC-09. clijson-conflicts D12.
- ARGS-CMD-22 (new, SHOULD): external listing, `--help` forwarding and argv without the name; completion hook left as a documented gap. Followup candidate.
- ARGS-CMD-23 (new, MUST for family tools that dispatch externals): PATH hygiene; keeps the UX-CLI-10 citation. Followup candidate, S38, MUST budget.
- ARGS-CMD-24 (new, MUST): operand arity, surplus operand is a usage error. Held-out CLI NC2, MUST budget.
- Registry: added the `gloss` column; `check` row states that the `check` command and the `--check` flag both obey ARGS-CMD-15 and that verdict verbs gate by default. Held-out CLI U4, followup sharpening of the registry row, X13.
- Deterministic checks: help walks use the FAM-GATE-30 adapters and never fail on a help exit code; exemptions moved from `vocabulary.toml [[exemption]]` to `exemptions.toml` and exclude shipped-owner findings; JUDGE rows report `unverified: reading heuristic`. Held-out CLI D5, X18, S23, held-out SCH D9.
- Deterministic checks: P5 gained the `--fix`/`--check` relation and the alias-list run; P9 gained the `check_error` fixture, the `[exit] pending` declaration, the key-set differential and the re-type pre-filter; P10 gained alias, hidden-name and listing probes; new P11, P12, P14, P15; P13 marked as moved.
- Verdict: added the role triple, the gate contract, the command-split triggers, PATH hygiene, operand arity, the MUST budget, the routing of lock flags, `--dry-run` and abbreviation, and the documented gaps; confirmed `ocx self check`.
- Applied to the fleet: rows 06, 09, 12, 14, 15 and 17 updated for the revised rules; rows 18 to 24 added; MUST summary recomputed for the new MUST set.
- AI-agent failure modes: added PATH-supplied binaries, gate error/drift collision and silent acceptance; renumbered ranks.
- Open questions: removed the two answered research rounds (mode flags and `--check`, external dispatch), moved their residue into Verdict 14 as gaps, noted the confirmed `self check` target in question 2, and added question 6 (ocx dispatch fix order).
- 2026-12-11 held-out 2: ARGS-CMD-01: defined the "program plus inputs" category. Why: CLI-2 U1.
- 2026-12-11 held-out 2: ARGS-CMD-14: a flag that turns JSON output into non-JSON or moves it to stderr is a finding; one grammar per operand slot, with a missing-path probe; P9 gains both bullets. Why: DOC-2 U1; CLI-2 NC9 (accepted as an instance of class 19).
- 2026-12-11 held-out 2: ARGS-CMD-24, P15: a variadic tail runs the missing-path probe instead of being skipped. Why: CLI-2 D2.
- 2026-12-11 held-out 2: ARGS-CMD-25 (new, MUST): stdin state never selects the request; P16 probe and static grep added; Verdict 12 MUST count 5 to 6. Why: CLI-2 NC8, new class 21.
