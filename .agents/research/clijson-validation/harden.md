# Phase 8 hardening of the cli-json-reference check scripts

Date 2026-12-11. Scope: `skills/cli-json-reference/` only. Nothing committed.

## Verdict

All six scripts and `_common.py` self-test green (the 382 original cases are now 389, plus 7 in `_common.py`), `--help` exits 0, ruff check and format clean, `check-artifacts.py` clean, `grim build` built (lock file unchanged). Items a to g are fixed except the open ones in the last section.

## What changed

1. Deduplicated. The 830-line shared block is `checks/_common.py`. Each script starts with `sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))` and `sys.dont_write_bytecode = True`, then imports only the names it uses. The second line is an addition to the two the brief named: without it every run under `python3 -I` writes `checks/__pycache__/` into the adopter repository. `_common.py` runs `--self-test` (7 strict_loads cases) and `--help`; anything else is exit 2. `SKILL.md` lists it; `checks.md` sentence and the FAM-GATE-07 pointer now name it.
2. 2a. `surface_diff.py --help` has its own description and usage text. Case `help-own`.
3. 2b. `surface_diff.py` and `schema_diff.py` refuse `--exemptions`: exit 2, "a break is acknowledged only by a ledger row (--ledger), never silenced by an exemption". The flag stays registered but hidden, so the message is ours rather than argparse's. `surface_diff.py` no longer builds or applies `Exemptions`. Cases `usage-exemptions` in both (a planted exemptions.toml beside a real break). `checks.md` script rows updated.
4. 2c. `verdicts:` line has no rule ID before `document=`. `plain-tail` now asserts `verdicts: document=`.
5. 2d. `elapsed_ms` is gone from the dump and from `surface.schema.json`. Seconds print on stderr in the fidelity line (`fidelity_line(..., seconds=)`); the four reading scripts print `seconds=-`. The `sed` workaround is removed from the CI block, which now does a plain `diff`. Self-test runs two dumps of one binary and compares bytes. Confirmed live: two `gh` dumps are `cmp`-identical.
6. 2e. A BIN containing a path separator is made absolute before the walk changes directory. Self-test builds a shebang wrapper and walks `./tool` (skipped on Windows). The pre-change script fails this with "cannot start ./tool".
7. 2f. `generic` layout (see table). Also fixed on the way:
   - Trailing unindented note after a command list ("See 'x help <command>' ...") made `base` indent 0 and dropped every command row. This hit every clap CLI that prints such a note: `cargo` went from 1 node to 17, `docker` from 58 to 163. Case `layout-clap-trailer`.
   - `--flag[=true|false]` (gh) lexed as long name `--flag[`; it now lexes `--flag` with an optional value.
   - Long-only rows indented 4 past the short column (gh) are accepted under `generic`.
   - A failing root help (a shim, an error text) now says what it began with and to name the real binary instead of "no layout profile matches".
8. 2g. AST route (see count). Case `ast-shapes`, `ast-attr`.

Fixture cases added: surface_dump +4 (`layout-generic`, `layout-clap-trailer`, `ast-shapes`, `ast-attr`), surface_diff +2, schema_diff +1.

## Extraction table (2f), real trees, 2026-12-11

Walk: `--max-nodes 400`, empty HOME, one run per tool. Dropped share is dropped rows over candidate option rows.

| Tool | Layout | Help flag | Nodes | Args | Dropped share | Note |
|---|---|---|---|---|---|---|
| cargo 1.x (real toolchain binary) | clap | --help | 17 | 316 | 0.7% (2 of 307) | before: 1 node |
| gh | generic | --help | 242 | 1433 | 0.1% (1 of 1434) | before: no profile; 40.7% dropped until the long-only indent fix |
| ruff | clap | --help | 11 | 88 | 6.7% (6 of 89) | unchanged |
| uv | clap | --help | 61 | 2185 | 0.0% | unchanged, not capped |
| git | generic | -h | 23 | 965 | 0.2% (1 of 566) | root and 22 listed commands only; exit 129 nodes counted by content |
| docker | clap | --help | 163 | 1047 | 2.8% (30 of 1077) | before: 58 nodes |
| npm | none | --help | 0 | 0 | n/a | exit 2, root help does not parse |

`gh` and `git` dumps lint without a crash (`surface_lint.py` prints `extractor=help(generic,...)` first).

## AST coverage (2g)

Over 78 files (`skills/*/checks/*.py` and `.claude/skills/*/scripts/*.py`):

| | before | after |
|---|---|---|
| dump written, exit 0 | 57 | 61 |
| dump written, exit 1 (over 10% dropped rows, reported) | 2 | 5 |
| exit 2, no ArgumentParser | 19 | 12 |

Fixed misses: an `ArgumentParser` subclass (own file, or imported from a sibling module read as source), a parser held on an attribute (`self.parser`), a parser built in one function and returned, `p = build()` aliasing, `parents=` (the parent's arguments are copied), the first non-bare parser as root (a `add_help=False` parent was picked as root), `sub.add_parser("x").add_argument(...)` chains, and a helper function that takes the parser (inlined at each call; a sibling module's helper too). Anything it cannot follow is a dropped row, never silent: an add_argument on a receiver it never saw built, an imported helper handed a parser, a helper no call fed, a loop, a non-literal subcommand name.

The 12 remaining exit 2: `_common.py` (no parser) and 11 scripts that parse `sys.argv` by hand (docs-quality 2, powershell 2, shell 5, telemetry-dashboards 2). Not fixable without a different extractor; the message now says so. The 5 exit 1 are loop-built subparsers with computed names (`draft_check`, `boundary_check`, `linkage_check`, `report_check`, `positioning_check`), reported at 2 to 6 dropped rows each.

## Not fixed

- npm: root help is prose plus a comma-wrapped command list with no description column; the generic profile requires a description, so it parses nothing. Needs a prose-list profile or `--layout`-less manual input.
- git: only the commands in the root list are walked; `git remote add`, `git stash push` style nested verbs print as `or:` usage lines, not rows.
- Version-manager shims (rustup `cargo`, `ocx`/asdf trampolines) fail under the empty HOME the walk uses by design. The error now says to name the real binary. A `--pass-env` flag was not added.
- `--help-flag -h` is rejected by argparse (it reads `-h` as a flag); write `--help-flag=-h`. Not documented in `--help` text.
- `/home/mherwig/dev/ocx-sh/grimoire-lore/taskfile.yml` loops `skills/cli-json-reference/checks/*.py --self-test`; it now also runs `_common.py`, which accepts `--self-test` and exits 0, so the loop stays green. Outside this step's files.
- Under `generic`, gh's `--all[=true|false]` is a valued optional flag, so `surface_lint.py` raises ARGS-VAL findings on it that a switch-aware reading would not. Lower fidelity, as the fidelity line says.
