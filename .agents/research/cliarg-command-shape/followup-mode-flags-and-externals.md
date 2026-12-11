---
title: "Follow-up to ARGS-CMD: mode-flag exit contracts and external-subcommand dispatch"
topic: "Measured exit contracts of --check, --dry-run, --diff, --fix, --write, --locked, --frozen, --offline and --quiet across installed tools, and the lookup, shadowing, reservation, listing, help, completion and security rules of external subcommands (git-foo, cargo-foo, kubectl, gh, docker, ocx)"
agent: "clijson wave 2, follow-up researcher (cliarg-command-shape)"
model: "claude-sonnet-5-5 (Sonnet 5.5)"
date_researched: 2026-12-11
sources_count: 22
scope: "Attaches to ARGS-CMD-14, 15 and 17 in cliarg-command-shape.md. Tools measured here: git 2.43.0, cargo 1.100.1 (rustfmt), ruff 0.17.5, uv 0.13.9, npm, GNU grep 3.11, diff, gh 2.105.0, docker 29.10.0, ocx 0.6.8 (installed) and 0.7.0 HEAD fae8ca750 (debug build), grim 0.16.0. Not installed, so docs only: black, prettier, terraform, gofmt, shellcheck, kubectl. Out of scope: indexer, indexbot, ocx-mirror drift codes (unmeasured, still open)."
---

# Mode flags and external subcommands: measured contracts

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  - [A. Mode flags and exit contracts](#a-mode-flags-and-exit-contracts)
  - [B. External subcommands](#b-external-subcommands)
- [Effect on the existing ruleset](#effect-on-the-existing-ruleset)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

1. **ARGS-CMD-14 is contradicted in one clause.** It says a flag that changes "the exit-code contract" must be its own command. Every surveyed gate (`git diff --exit-code`, `ruff format --check`, `cargo fmt --check`, `black --check`, `prettier --check`, `terraform plan -detailed-exitcode`, `uv lock --check`) is a flag that changes the exit contract, and ARGS-CMD-15 itself presupposes a `--check` flag. The command split is justified only by a changed output schema or a changed side-effect class.
2. **A gate is a flag named `--check`; a report command exits 0 on success regardless of findings.** Plain `git diff` exits 0 with a diff on screen (measured). Gating is opt-in, never the default of a report.
3. **The error code must differ from the drift code.** Four tools collapse them: `cargo fmt --check` and `rustfmt --check` exit 1 for both drift and a syntax error, `ruff check` exits 1 for a violation and for a missing file (`E902`), and `uv lock --check` exits 1 for both drift and a missing lockfile. ocx already separates them (65 drift, 78 lock missing).
4. **Two numbering camps exist.** Camp A: 0 clean, 1 drift, 2 or more error (`diff`, `grep`, `ruff format`, `prettier`, `shellcheck`, `black` with 123). Camp B: 0 clean, 1 error, 2 drift (`terraform plan -detailed-exitcode`). The fleet's 65-for-drift sysexits pin belongs to neither, and that is fine, because the invariant is "drift is not error", not the number.
5. **Pin the drift code per tool family, never per command.** sysexits tools (ocx, grim) use 65 for drift. 0/1/2 tools use 1 for drift and 2 or more for error. This confirms the ARGS-CMD-15 pin and adds the missing half.
6. **`--quiet` removes stdout payload only.** `git diff --quiet` printed 0 bytes, exited 1 on drift and still printed `fatal:` to stderr with exit 128 on error (measured). `grep -q` is the one documented exception that also masks errors: with a hit and a missing second file GNU grep exits 0 (measured), as POSIX specifies. A gate must not copy that.
7. **`--diff` is an output form, not a gate.** `black --diff` does not imply a failing exit. `ruff format --diff` exits 1 when files differ (measured), and `ruff check --diff` exits 0 only when there are no diffs. Pin: `--diff` never changes the exit code, and `--check` does. Ruff is the outlier.
8. **`--check` and `--fix`/`--write` must be declared mutually exclusive.** Ruff's `--fix --exit-non-zero-on-fix` exits 1 after a successful fix (measured), a hook workaround that produces a non-zero exit for a clean end state. Do not copy it.
9. **`--locked` is the one lock flag all tools agree on.** cargo, uv and grim: error when the lock is missing or would change, write nothing. `--offline` is independent.
10. **`--frozen` has three incompatible meanings.** cargo: `--locked` plus `--offline`. uv: skip the freshness check and use the lock as-is (`uv sync --frozen` exited 0 on a stale lock, measured). ocx: freeze tag resolution to the local index while the network stays open for known content (its own help says "Unlike `--offline` and Cargo's `--frozen`"). A family flag name needs one meaning, so ocx `--frozen` is a FAM-VOC collision.
11. **`--dry-run` keeps the real run's exit contract.** Measured only on `npm ci`: with the preconditions unmet, `--dry-run` and the real run both exit 1 with the same error. The wider claim is UNVERIFIED beyond that case.
12. **External dispatch order is builtin, then external, then alias** (git manual quote, measured: an `alias.foo` lost to `git-foo`; an `alias.status` could not hide the builtin). Every surveyed tool lets builtins win.
13. **No surveyed tool reserves retired built-in names.** Measured on ocx HEAD 0.7.0: `ocx run hello` printed `EXTERNAL ocx-run args=hello` with exit 0. Installed ocx 0.6.8 kept `run` as a hidden deprecated builtin, so the deprecation window works while it lasts. The gap opens at the removal release.
14. **gh and docker do not use PATH.** gh dispatches only installed extensions, and a `gh-foo` on PATH gave `unknown command "foo"`. docker scans plugin directories and requires a metadata handshake. git, cargo, kubectl and ocx scan PATH. The no-PATH tools are the ones with a trust story.
15. **Listing differs.** `git help -a` has an "External commands" section, `cargo --list` lists `foo` with no description, `docker --help` lists `foo*  my foo`, and `kubectl plugin list` warns on non-executable files and shadowed names. ocx has no listing, and its ADR defers one.
16. **`--help` reaches the external in cargo, docker and ocx, and never in git.** `git foo --help` tried `man git-foo` and printed "No manual entry for git-foo". Pin: forward `--help` verbatim and define `<bin> help <name>` as `<bin>-<name> --help`.
17. **PATH lookup honours `.` and an empty PATH entry in git, cargo and ocx** (measured: `PATH=.:$PATH` and `PATH=:$PATH` both ran a planted `*-zed` from the cwd). An agent that `cd`s into a hostile checkout runs the checkout's binary.
18. **The install hint built from typed text exists in cargo too.** `cargo stauts` suggests `cargo search cargo-stauts`, the same pattern as ocx's `ocx --global add ocx.sh/ocx/stauts`. UX-CLI-10 already forbids it, and cargo now serves as a second example.
19. **Completion for externals has one documented convention.** kubectl runs `kubectl_complete-<plugin>` from PATH and falls back to file completion. No other surveyed tool documents one, and none is measured here.

## Findings

### A. Mode flags and exit contracts

All "measured" rows come from the tool installed on this machine on 2026-12-11, run in scratch fixtures. "stdout/stderr" are the byte counts of each stream.

**A1. Measured exit table.**

| Command | clean | would change | error | stream of the payload | Evidence |
|---|---|---|---|---|---|
| `git diff --exit-code` | 0 | 1 (diff on stdout) | 128 (`fatal:` on stderr) | stdout | measured: `git diff --exit-code nonexist_rev..` printed `fatal: ambiguous argument` and exited 128 |
| `git diff --quiet` | 0, 0 B | 1, 0 B | 128, stderr kept | none | measured |
| `git diff` (no flag) | 0 | 0 (diff on stdout) | 128 | stdout | measured: exit 0 with 101 B of diff |
| `diff a b` | 0 | 1 | 2 (`diff: nonexist: No such file or directory`) | stdout / stderr | measured, matches [POSIX diff](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/diff.html) |
| `/usr/bin/grep -q` | 1 = no match | 0 = match | 2 | none | measured with GNU grep 3.11: hit plus missing second file exited 0, per [POSIX grep](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/grep.html) ("exit status shall be zero if an input line is selected, even if an error was detected") |
| `rustfmt --check` | 0 | 1 (diff on stdout) | **1** (syntax error and missing file on stderr) | stdout | measured |
| `cargo fmt --check` | 0 | 1 | **1** (syntax error) | stdout | measured; [rustfmt README](https://github.com/rust-lang/rustfmt) documents only 0 and 1 |
| `ruff check` | 0 (`All checks passed!` on stdout) | 1 (findings on stdout) | 1 for a missing file (`E902`), 1 for a syntax error, 2 for abnormal termination (docs) | stdout | measured; [ruff docs](https://docs.astral.sh/ruff/linter/) |
| `ruff check --exit-zero` | 0 | **0** | 2 per docs | stdout | measured exit 0 with findings printed |
| `ruff check --fix` | 0 | 0 after fixing (`Found 1 error (1 fixed, 0 remaining).`) | 1 or 2 | stdout | measured |
| `ruff check --fix --exit-non-zero-on-fix` | 0 | **1 even though 0 remain** | | stdout | measured |
| `ruff format --check` | 0 (`1 file already formatted`) | 1 (`1 file would be reformatted`) | 2 for syntax error and for a missing file | stdout | measured |
| `ruff format --diff` | 0 | 1 (diff on stdout, summary on stderr) | 2 | stdout + stderr | measured |
| `uv lock --check` | 0 | 1 (`error: The lockfile at uv.lock needs to be updated`, stderr) | **1** (`Unable to find lockfile ... --check was provided`) | stderr | measured |
| `uv lock --locked` / `uv sync --locked` | 0 | 1 | 1 | stderr | measured |
| `uv sync --frozen` | 0 | **0 on a stale lock** | 1 on a missing lock | stderr | measured |
| `cargo build --locked` | 0 | 101 (`cannot update the lock file ... because --locked was passed`) | 101 for everything | stderr | measured, same code for drift and missing lock |
| `cargo build --frozen` | 0 | 101 | 101 | stderr | measured |
| `npm ci` | 0 | 1 (never rewrites the lock) | 1 (`EUSAGE`, no lock) | stderr | measured with no lockfile: exit 1, `npm ci --dry-run` also exit 1; [npm docs](https://docs.npmjs.com/cli/v11/commands/npm-ci) |
| `ocx lock --check` | 0 | 65 | **78** when `ocx.lock` is absent | stderr | measured exit 78 on a fresh `ocx init`; 65 per `--help` |
| `ocx self update --check` | 0 | **0** (`update_available`) | 75 (check skipped) | stdout | per its `--help` text. `--offline` was rejected after `self update`, so 75 was not run. UNVERIFIED by run. |
| `grim status --check` | live re-check | | | | `--help` only. The drift exit is undocumented. |

**A2. Documented-only contracts (tools not installed here).**

- [black](https://black.readthedocs.io/en/stable/usage_and_configuration/the_basics.html): `--check` exits 0 if nothing would change, 1 if some files would be reformatted, and 123 for an internal error. `--check --quiet` returns only the exit code. `--diff` writes to stdout. A separate error code, camp A.
- [prettier](https://prettier.io/docs/cli): 0 formatted, 1 not formatted, 2 "something's wrong with Prettier". `--check` prints a human summary to stdout. The docs do not say which stream carries the file list. UNVERIFIED.
- [terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan): `-detailed-exitcode` gives 0 empty diff, **1 error, 2 non-empty diff**. Camp B, and an opt-in flag on a report command.
- [shellcheck](https://github.com/koalaman/shellcheck/blob/master/shellcheck.1.md): 0 clean, 1 issues, 2 files could not be processed, 3 bad syntax, 4 bad options. The finest split of the set.
- [gofmt](https://pkg.go.dev/cmd/gofmt): `-l` lists differing files on stdout, `-d` diffs on stdout, `-w` rewrites. The page states no exit status. UNVERIFIED. The commonly told "exits 0 even when `-l` lists files" is not in the page.
- [git diff](https://git-scm.com/docs/git-diff): `--exit-code` "exits with 1 if there were differences and 0 means no differences"; `--quiet` "implies `--exit-code`". Matches the measurement.
- [cargo build](https://doc.rust-lang.org/cargo/commands/cargo-build.html): `--locked` errors when the lock is missing or would change, `--offline` forbids network, and `--frozen` is "equivalent to specifying both `--locked` and `--offline`".
- [uv](https://docs.astral.sh/uv/concepts/projects/sync/): `--locked` raises an error if the lock is not up to date, `--frozen` uses the lockfile "without checking if it is up-to-date", and `uv lock --check` "is equivalent to the `--locked` flag for other commands".
- The wave-1 `rustup check` and `npm outdated` precedents were not re-fetched. UNVERIFIED here, so drop them from the rationale of ARGS-CMD-14 and use the measured set above.

**A3. What the table shows.**

1. *Flag, not command, for the exit contract.* Seven independent tools gate with a flag. The wave-1 clause "changes the exit-code contract" cannot be right as a standalone trigger.
2. *The ocx `self update --check` problem is a schema problem.* Its JSON key set differs (`status`, `identifier`, `skipped_reason`), it consults the network, and its exit 0 on "update available" is the wrong gate polarity. That justifies the command split on the schema clause and on ARGS-CMD-15, and not on the exit-code clause.
3. *Where the payload goes.* Diff, finding and file-list payloads go to stdout (git, rustfmt, ruff, diff, black, gofmt). Lockfile and package-manager verdicts go to stderr (uv, npm, cargo). The fleet rule (data on stdout, diagnostics on stderr, UX-CLI) gives the answer: a drift *report* is data, so it goes to stdout. A verdict sentence is a diagnostic, so it goes to stderr, and only when the exit code did not already say it.
4. *Collisions of drift and error are real.* They sit in the most-used Rust and Python toolchain commands. An agent that reads exit 1 as "format me" on a syntax error loops on a failure that formatting cannot fix. This is why ARGS-CMD-15 needs the second half.
5. *Quiet.* `-q` on a predicate command (`grep -q`, `test`) is the answer itself. `--quiet` on a gate command must keep errors on stderr (measured on `git diff --quiet`, exit 128 with text). Black documents the same: with `--quiet` "only the exit code will be returned, unless there was an internal error".
6. *`--fix` after `--check`.* Ruff's `--exit-non-zero-on-fix` exists for pre-commit hooks that must fail the commit when files change. It makes "exit 1" mean "I changed files", a third meaning beside drift and error. A family should answer it with a two-step (`--fix`, then `--check`), not a flag.
7. *Lockfile policy.* `--locked` (never write, fail on drift) is common to cargo, uv and grim ("nothing is written. A command's own edit still updates the lock", grim `--help`). `npm ci` makes the same policy the default of a dedicated command. `--frozen` diverges three ways (summary 10). ocx's own help acknowledges the clash.

### B. External subcommands

All probes used scratch executables `<bin>-foo` that print `EXTERNAL <name> args=...`, placed first on PATH.

**B1. Dispatch order and shadowing.**

| Tool | Order | Built-in shadowed by a same-named external? | Alias vs external | Evidence |
|---|---|---|---|---|
| git | builtin, then `git-<cmd>` in exec-path or PATH, then alias | no: `git-status` on PATH ignored, `git status` ran the builtin | external beats alias: `git -c alias.foo='!echo ALIAS' foo a` ran `git-foo`. An alias cannot hide a builtin: `git -c alias.status='!echo ALIAS' status` ran the real status | measured; [git manual](https://git-scm.com/docs/git): "git finds command foo (either a core Git program ... or a custom one in a directory on PATH), before trying foo as an alias" |
| cargo | builtin, then `cargo-<cmd>` (`$CARGO_HOME/bin` before PATH) | no: `cargo-build` ignored | a user alias that shadows an external warns, and is "being phased out; it will become a hard error" | measured; [cargo external tools](https://doc.rust-lang.org/cargo/reference/external-tools.html); [cargo#13629](https://github.com/rust-lang/cargo/issues/13629) (open, relabelled `S-needs-design` 2026-10-20) |
| kubectl | longest-match `kubectl-foo-bar-baz`, extends `create` only | no: "creating a plugin `kubectl-version` will cause that plugin to never be executed" | n/a | [kubectl plugins](https://kubernetes.io/docs/tasks/extend-kubectl/kubectl-plugins/); the binary is not installed, so unmeasured |
| gh | installed extensions only | no: "An extension cannot override any of the core gh commands", escape hatch `gh extension exec <extname>` | n/a | [gh extension](https://cli.github.com/manual/gh_extension); measured: `gh-foo` on PATH gave `unknown command "foo"` |
| docker | plugin dirs, first directory wins, later duplicates kept as `ShadowedPaths` | no: a `docker-ps` plugin in `cliPluginsExtraDirs` printed the builtin `ps` table | n/a | measured; [manager.go](https://github.com/docker/cli/blob/master/cli-plugins/manager/manager.go): "The rootcmd argument is referenced to determine the set of builtin commands in order to detect conflicts" |
| ocx 0.7.0 HEAD | builtin, then `ocx-<cmd>` in PATH | no for live builtins: `ocx status` ran the builtin | n/a | measured |

**B2. Reserving removed built-ins.**

- ocx HEAD fae8ca750 (0.7.0): `ocx run hello` printed `EXTERNAL ocx-run args=hello`, exit 0. Re-measured here, which confirms the wave-1 probe.
- Installed ocx 0.6.8: `ocx run -- echo hi` printed `warning: \`ocx run\` is renamed to \`ocx exec\` and is removed in 0.7`. The deprecated name is a hidden builtin and wins over a PATH `ocx-run`. The window protects until the removal release, then drops the protection.
- git, cargo, kubectl, gh and docker: none documents a reserved-retired list in the pages fetched. Whether any silently dispatches a retired name was not probed. Treat "ocx would be the first to reserve" as UNVERIFIED.
- Only the tool's own tombstone table can close the gap. ARGS-EVO already has a `retired` table, so the dispatcher can consult it at no new cost.

**B3. Listing in help.**

- git: `git help -a` printed an "External commands" section containing `foo` (measured). `--list-cmds=others` names "all other commands in `$PATH` that have git- prefix" ([git manual](https://git-scm.com/docs/git)).
- cargo: `cargo --list` printed `    foo` with no description (measured).
- docker: `docker --help` printed `foo*  my foo` in the management list. `docker info` printed `Plugins:` with name, vendor, version and path (measured). This is possible because every plugin must answer `docker-cli-plugin-metadata` with JSON (`SchemaVersion`, `Vendor`, `Version`, `ShortDescription`), measured on `docker-compose`.
- kubectl: `kubectl plugin list` lists in PATH order and warns on "not executable", "overshadowed by a similarly named plugin" and "overwrites existing command" (strings from [plugin.go](https://github.com/kubernetes/kubectl/blob/master/pkg/cmd/plugin/plugin.go)).
- ocx: no listing, and root `--help` does not show externals (measured: `grep -i foo` on the help matched nothing). The ADR defers `ocx plugin list`.

**B4. `--help` and argv.**

| Tool | `<bin> foo --help` | argv the external receives | Evidence |
|---|---|---|---|
| git | `man git-foo` is tried: "No manual entry for git-foo" | arguments after the name, "as-is" | measured; git manual |
| cargo | forwarded: `cargo-foo foo --help` | name plus args; `cargo help foo` is `cargo-foo foo --help` | measured; [cargo external tools](https://doc.rust-lang.org/cargo/reference/external-tools.html) |
| docker | forwarded, with the global flags | the plugin sees `--config dcfg foo --help` | measured |
| ocx | forwarded: `args=--help` | args only, name excluded | measured |

**B5. Completion.** kubectl's [KEP-2379](https://www.kubernetes.dev/resources/keps/2379/) defines an optional `kubectl_complete-<plugin>` executable on PATH. kubectl runs it "passing it the command-line that needs to be completed as multiple arguments", and "will instead default to file completion" when absent. No other tool's completion for externals was verified. git, cargo and gh are UNVERIFIED, and ocx's `completion` command does not exist at HEAD (`unknown subcommand 'completion'`, measured, which then fell into the external catch-all and printed the install hint).

**B6. Security of PATH lookup.**

- *Measured:* with `PATH=.:$PATH` or `PATH=:$PATH`, `git zed`, `cargo zed` and `ocx zed` each executed a planted `./*-zed` and exited 0. A relative or empty PATH entry hands dispatch to the current directory.
- *Measured:* `ocx stauts` and `cargo stauts` print an install suggestion derived from the typed token (`ocx --global add ocx.sh/ocx/stauts`, `cargo search cargo-stauts`). Combined with PATH dispatch, an agent can be steered into installing a squatted name.
- gh and docker avoid ambient PATH. gh states "Extensions are not verified, signed, or endorsed by GitHub... you are trusting its publisher". docker needs a directory plus the metadata handshake. kubectl says plugins from Krew "are not audited for security ... arbitrary programs running on your machine" ([kubectl plugins](https://kubernetes.io/docs/tasks/extend-kubectl/kubectl-plugins/)).
- Windows searches the cwd first by default. [Advisories against git wrappers and the gh CLI](https://www.rapid7.com/db/vulnerabilities/cve-2023-40590/) turn on exactly that. This was found through search and read as a summary, so the exact advisory wording is UNVERIFIED.
- A dispatched external inherits the caller's environment. This was not measured here. Whether credentials in the environment reach the external is UNVERIFIED.

## Effect on the existing ruleset

| Rule ID | Verdict | Proposed rule text | Evidence |
|---|---|---|---|
| ARGS-CMD-14 | CONTRADICTED (exit clause), SHARPENED | Make a mode flag its own command when it changes the **output schema** or the **side-effect class beyond withholding writes**. A flag that only suppresses writes (`--dry-run`), only turns drift into an exit code (`--check`), or only changes the rendering of the same document (`--diff`) stays a flag. | 7 tools gate with a flag (A1). ARGS-CMD-15 presupposes a `--check` flag. `ocx self update --check` still splits, on the schema clause. |
| ARGS-CMD-15 | SHARPENED, CONFIRMED | Give every `--check` in a tool one exit contract: **0** nothing would change, the **drift code** when something would, and a **different code** for every error, including a missing input such as an absent lockfile. **pinned:** drift 65 in sysexits tools, 1 in 0/1/2 tools. Error is then 64, 66, 74, 78 and so on, or 2 and above. Never exit 0 for "a change is available". | ocx `lock --check` 65 vs 78 (measured, conforms). Collisions measured: `cargo fmt --check`, `rustfmt --check`, `uv lock --check`, `ruff check`. |
| ARGS-CMD-17 | SHARPENED, CONFIRMED (HEAD) | Dispatch to an external subcommand only for a name that is not a built-in, an alias, a hidden deprecated name, or a name in the `retired` table. A reserved name resolves to its builtin or its tombstone and the PATH is never consulted for it. List the discovered externals with path and shadow warnings, forward `--help` verbatim, and never print an install hint built from the typed token. | B1 to B6. ocx HEAD dispatches retired `run` (measured twice). |
| ARGS-CMD-06 (verb registry, `check`) | SHARPENED | Add to the registry row: the `check` verb names a command, and `--check` names the gate flag on a mutating command. Both obey ARGS-CMD-15. | Same contract in `ocx lock --check` and a separate `check` verb. |
| Open question 2 (`ocx self update --check` to `ocx self check`) | CONFIRMED | Rename. The command reports a schema (`update_available`) and exits 0 on "available". | `--help` text, B-section A1 row. |
| Wave-1 rationale "rustup check, npm outdated, cargo fmt --check from memory" | SHARPENED | Replace with the measured table in this file. Drop `rustup` and `npm outdated`, which were not re-fetched. | A1, A2. |
| NEW ARGS-CMD-18 | NEW | See candidates (gate vs report). | A1: `git diff` vs `--exit-code`, terraform. |
| NEW ARGS-CMD-19 | NEW | See candidates (`--quiet`). | git, black, grep. |
| NEW ARGS-CMD-20 | NEW | See candidates (`--diff`, `--dry-run`, `--fix`, `--write`). | ruff, black, npm. |
| NEW ARGS-CMD-21 | NEW | See candidates (lock policy flags). | cargo, uv, grim, ocx. |
| NEW ARGS-CMD-22 | NEW | See candidates (external help, listing, argv). | B3, B4. |
| NEW ARGS-CMD-23 | NEW | See candidates (PATH hygiene). | B6. |

## Normative guidance candidates

All are new rules. IDs continue ARGS-CMD. Check class: DET = deterministic with a probe, JUDGE = named heuristic.

**ARGS-CMD-18. A gate is a `--check` flag, a report is exit 0.** A command that reports differences (diff, plan, lint) exits 0 when it ran to completion. Gating is the single flag `--check`. Never add `--exit-code`, `-detailed-exitcode`, `--strict` or `--exit-zero` as a second spelling.
- Rationale: a report whose default exit is non-zero (ruff check, shellcheck) is unusable in a pipeline without `|| true`. A report with three gate spellings makes the agent learn each.
- Verification, **DET probe P11:** on a drift fixture run `<cmd>` and `<cmd> --check`. Require exit 0 and exit equal to the pinned drift code. Flag any flag name matching `exit-code|detailed-exitcode|exit-zero|fail-on|strict-exit`.
- Check class: DET, with a JUDGE fallback ("does this command's purpose conclude with a verdict?") for report-or-gate commands.
- Existing conflict: ocx and grim have no second spelling, so the rule is clean today.

**ARGS-CMD-19. `--quiet` removes the stdout payload and nothing else.** Errors stay on stderr with their normal exit code. Only a predicate command (`has`, `contains`) may mean "status only" by name, never a gate command.
- Rationale: `grep -q` with a hit and a bad path exits 0 (measured), which hides errors. `git diff --quiet` shows the correct shape (0 B stdout, exit 128 with text on error).
- Verification, **DET probe P12:** run `<cmd> --check --quiet` on clean, drift and error fixtures. Require stdout empty in all three, the same exit codes as without `--quiet`, and stderr non-empty on error.
- Check class: DET.

**ARGS-CMD-20. `--diff`, `--dry-run`, `--fix` and `--write` have one meaning each.**
- `--diff` prints the would-be change as a unified diff on stdout and never changes the exit code.
- `--dry-run` performs the work up to the first write, prints the plan, writes nothing, and exits as the real run would.
- `--fix` and `--write` apply changes, exit 0 when the end state is clean, and are declared `conflicts_with` `--check` in the parser (ARGS-CMD-05).
- Do not add an "exit non-zero after fixing" flag. Use `--fix` then `--check`.
- Rationale: ruff makes `--diff` imply a gate in `format` and `check` but not in black's, and ships `--exit-non-zero-on-fix`, which produces exit 1 on a clean end state (measured).
- Verification, **DET probes P11 and P5:** declared relations, plus run `--diff` on the drift fixture and require the clean-run exit code, and run `--fix` on the drift fixture and require exit 0 and an unchanged tree on the second run. `--dry-run` parity is measured only for `npm ci`. Treat the broader claim as UNVERIFIED and require each tool to pin one fixture.
- Check class: DET plus JUDGE for "does `--dry-run` exit as the real run would".

**ARGS-CMD-21. Lock policy flags: `--locked` and `--offline` are independent, and a bare `--frozen` is reserved.**
- `--locked`: error (the drift or the missing-input code) when the lock is missing or would change, write nothing, keep the network.
- `--offline`: no network, independent of `--locked`.
- `--frozen`: only as cargo's alias for `--locked --offline`, or not at all. Do not use it for "skip the freshness check" (uv) or "freeze resolution to the local index" (ocx).
- Rationale: three meanings for one flag (summary 10). The agent that has seen cargo reads `--frozen` as hermetic and gets different behaviour from `uv` and `ocx`.
- Verification, **DET probe P13:** (a) for each tool that declares `--locked`, run it against a stale-lock fixture and require the drift or error code and an unchanged lockfile hash. (b) A surface-dump query reports any `--frozen` whose help text does not contain "locked" and "offline". ocx `--frozen` fails (b).
- Check class: DET. A rename for ocx `--frozen` is a human decision, see Contested.

**ARGS-CMD-22. Externals are listed, forwarded verbatim and documented by one contract.**
- Listing: `<bin> --help` or `<bin> plugin list` names every discovered `<bin>-<name>` with its resolved path. It warns on a non-executable file, on a file shadowed by a builtin or retired name, and on two PATH entries for one name (the kubectl warnings).
- `--help` after the external name reaches the external unchanged. `<bin> help <name>` equals `<bin>-<name> --help`.
- argv: the external receives the user's arguments after the name, without the name (ocx and git shape, not cargo's).
- Verification, **DET probe P10 extended:** plant `<bin>-zed`. Require that the root help or listing names it, that `<bin> zed --help` prints the external's stdout, and that argv equals the user's tail.
- Check class: DET. Whether to add a completion hook is CONSIDER and unmeasured (kubectl convention).

**ARGS-CMD-23. PATH hygiene for external dispatch.**
- Resolve externals only from absolute PATH entries. Skip empty and relative entries (`.`, `./bin`).
- Resolve the path once, and print it in the listing and under `--verbose`.
- Never print an install or search hint built from the typed token (UX-CLI-10 holds here as well, and cargo violates it too).
- Rationale: measured, git, cargo and ocx all execute `./<bin>-zed` from `PATH=.:$PATH` and `PATH=:$PATH`. For an agent that changes directory into an untrusted checkout, that is arbitrary code execution under a plausible name.
- Verification, **DET probe P14:** run the planted-binary test with `PATH` set to `.` and to the empty entry. The planted binary must not run, and the stderr must not suggest an install command.
- Check class: DET. Dispatch hygiene is a security rule, so it is MUST for ocx and CONSIDER for adopters.

**Surface-dump additions for the P9 probe.** Add to `vocabulary.toml [fixtures]` a `check_error` fixture (missing input or syntax error) beside the drift fixture. P9 then asserts `exit(check_error) not in {0, drift}`. Without it ARGS-CMD-15 cannot see the cargo/uv class of collision.

## AI-agent angle

- **The gate answer is the exit code.** An agent that reads exit 1 as "drift, run the formatter" loops forever on `cargo fmt --check` with a syntax error (measured, exit 1 both). The tool is the only place that can separate the two, because the agent cannot distinguish them without parsing stderr.
- **Agents copy flags across ecosystems.** `--frozen` from cargo, `--locked` from uv, `--check` from ruff. A flag that means something else in the local tool (ocx `--frozen`) fails silently. This is the same class as `ocx run` and `grim describe` in the ARGS-CMD failure table.
- **`-q` hides errors on a predicate.** The agent will copy `grep -q` shape into a gate and miss stderr. ARGS-CMD-19 keeps the failure visible.
- **PATH dispatch is a prompt-injection amplifier.** An agent working in a repository that plants `ocx-foo` and then lets an error message tell it to "put an `ocx-foo` binary on your PATH" has a short path to a code-execution loop. Remove the hint and the dot entry, and reserve retired names.
- **Reading habit for agents.** Before relying on a gate, run it on a clean and a broken input, and note both exit codes. The tool's `--help` states them only in some tools (ocx does, cargo does not).

## Contested / evolving

- **Drift code: 1 or 2.** Terraform's camp B (error 1, drift 2) is opposite to `diff`, `ruff format`, `prettier` and `black`. The fleet pin (65) avoids the conflict inside sysexits tools. 0/1/2 tools in the family (check scripts) still need a decision. Recommendation: camp A (1 = drift, 2 = error), matching Python `argparse`'s usage code 2.
- **`ruff --diff` implies a gate, `black --diff` does not.** Both are maintained, and ruff documents the choice. Pin: no implication.
- **`cargo --frozen` vs `uv --frozen` vs `ocx --frozen`.** Cargo's meaning is the oldest and documented in the cargo manual. A rename of ocx `--frozen` (for example to a name that says "index-only") is a breaking change that needs an ARGS-EVO window. Human decision.
- **Argv with or without the name.** cargo passes the name as argv[1]. git and ocx do not. A shared plugin author across the fleet wants one contract. Chosen here: without. UNVERIFIED that any ocx plugin exists yet that depends on either.
- **Cargo alias shadowing is still only a warning.** The hard-error proposal in [cargo#13629](https://github.com/rust-lang/cargo/issues/13629) was relabelled `S-needs-design` on 2026-10-20, so the direction is unsettled.
- **Completion for externals.** Only kubectl documents a convention, and it is a KEP. No measurement was possible here (kubectl not installed).
- **Whether other tools reserve retired names.** Not probed. If any does, it supersedes the "no surveyed tool" claim in B2.
- **Open from wave 1, still open.** `--check` drift codes of indexer, indexbot and ocx-mirror are unmeasured. The `grim status --check` drift exit is undocumented. `ocx self update --check --offline` (exit 75) was not run, because the flag order was rejected.

## Sources

Primary means official documentation, a manual page, source code, or a command run on this machine.

| # | Source | Type | Used for |
|---|---|---|---|
| 1 | Measured: git 2.43.0 `diff --exit-code/--quiet`, externals, alias order, `help -a`, `PATH=.` (scratch repo) | primary, measured | A1, B1 to B4, B6 |
| 2 | Measured: GNU `diff`, `/usr/bin/grep -q`, `rustfmt --check`, `cargo fmt --check` (cargo 1.100.1) | primary, measured | A1 |
| 3 | Measured: ruff 0.17.5 `check`, `check --fix`, `--exit-zero`, `--exit-non-zero-on-fix`, `format --check/--diff` | primary, measured | A1 |
| 4 | Measured: uv 0.13.9 `lock --check/--locked`, `sync --locked/--frozen`; npm `ci`; `cargo build --locked/--frozen` | primary, measured | A1 |
| 5 | Measured: ocx 0.6.8 and 0.7.0 HEAD fae8ca750 (`run`, `foo`, `stauts`, `lock --check`, `--help` text); grim 0.16.0 `--help` | primary, measured | A1, B2, B6, summary 10, 13 |
| 6 | Measured: docker 29.10.0 plugin dirs, metadata handshake, `ps` shadow, `info`; gh 2.105.0 `gh-foo` on PATH; cargo `--list`, `stauts` | primary, measured | B1, B3, B4, B6 |
| 7 | [git-diff](https://git-scm.com/docs/git-diff) | primary, docs | A2 |
| 8 | [git(1) manual, PATH and `--list-cmds`](https://git-scm.com/docs/git) | primary, docs | B1, B3 |
| 9 | [Ruff linter docs, exit codes](https://docs.astral.sh/ruff/linter/) | primary, docs | A1, A2 |
| 10 | [Black, the basics](https://black.readthedocs.io/en/stable/usage_and_configuration/the_basics.html) | primary, docs | A2 |
| 11 | [Prettier CLI](https://prettier.io/docs/cli) | primary, docs | A2 |
| 12 | [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan) | primary, docs | A2 |
| 13 | [rustfmt README](https://github.com/rust-lang/rustfmt) | primary, docs | A1 |
| 14 | [gofmt](https://pkg.go.dev/cmd/gofmt) | primary, docs | A2 (exit status not stated) |
| 15 | [uv sync concepts](https://docs.astral.sh/uv/concepts/projects/sync/) | primary, docs | A2 |
| 16 | [npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci) | primary, docs | A1 |
| 17 | [cargo build, `--locked/--offline/--frozen`](https://doc.rust-lang.org/cargo/commands/cargo-build.html) | primary, docs | A2 |
| 18 | [POSIX grep](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/grep.html) and [POSIX diff](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/diff.html) | primary, standard | A1 |
| 19 | [shellcheck manual](https://github.com/koalaman/shellcheck/blob/master/shellcheck.1.md) | primary, docs | A2 |
| 20 | [kubectl plugins](https://kubernetes.io/docs/tasks/extend-kubectl/kubectl-plugins/), [plugin.go](https://github.com/kubernetes/kubectl/blob/master/pkg/cmd/plugin/plugin.go), [KEP-2379](https://www.kubernetes.dev/resources/keps/2379/) | primary, docs and code | B1, B3, B5 |
| 21 | [gh extension](https://cli.github.com/manual/gh_extension), [cargo external tools](https://doc.rust-lang.org/cargo/reference/external-tools.html), [docker cli-plugins manager.go](https://github.com/docker/cli/blob/master/cli-plugins/manager/manager.go) | primary, docs and code | B1, B4 |
| 22 | [cargo#13629](https://github.com/rust-lang/cargo/issues/13629); [CVE-2023-40590 summary](https://www.rapid7.com/db/vulnerabilities/cve-2023-40590/) | secondary (issue tracker; search-derived advisory) | B1, B6 |

Not fetched: the docker "CLI plugins" docs page (HTTP 404 on `docs.docker.com/engine/extend/cli_plugins/`), and the git-config `alias.*` text (the pasted page was truncated). The alias claims rest on the git manual quote and the measurement.
