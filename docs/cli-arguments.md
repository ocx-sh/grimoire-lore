# cli-arguments

Argument-surface design for command-line tools and tool families. The skill
covers what a command line accepts and how it may change. It has 23
non-negotiables and lint scripts that read a dump of the tool's own argument
surface.

```sh
grim add ghcr.io/ocx-sh/lore/ux-essentials
```

Installed by the `ux-essentials` bundle. It is a skill and not a rule, because
no file glob reaches a CLI's argument definitions reliably. The agent loads it
when it adds, renames or removes a flag, subcommand, operand, environment
variable or config key. It also loads for a flag name or short letter, a
boolean or list flag, `--` and passthrough, precedence between flag, env and
config, and a deprecation.

## Three readers

A person types the command. A script runs it unchanged for years. An agent
copies spellings from every other tool it has seen. A lenient parser turns each
wrong guess into a wrong result at exit 0. The skill makes the surface reject
the guess loudly and keep one spelling per concept across a family.

It covers flag value grammar: switches and `--no-` pairs, optional values,
lists, `KEY=VALUE` maps, durations, instants and `--`. It covers command shape:
operand or flag, the verb registry, `--check` exits and external subcommands.
It also covers env and config binding, the family vocabulary of names and
short letters, and change over time through deprecation windows and
tombstones.

## What agents get wrong, ranked

The skill ranks failures by how often each class showed up across the measured
tools. First is habit transfer, such as `--x false`, `-o json` or
`--dry-run=client` copied from another tool. Then comes synonym invention:
`--threads` beside `--jobs`, `--cwd`, or a `delete` command where `remove`
is meant. Then comes
parser convenience over contract, such as an optional value that swallows the
next operand. Then comes a rename treated as a refactor, which deletes the old
spelling in the same change.

## The checks

`checks/surface_dump.py` extracts a tool's surface from its help or from an
argparse source file. `surface_lint.py` lints the dumps of a whole family
against one `vocabulary.toml` registry. `surface_diff.py` classifies every
change against the last release and requires a ledger row for each break. A
check that lacks its input prints under `did not run:` and is never a pass.

106 rows across five depth files hold the rationale and verification.

## What it does not cover

Help text, `--version`, typo suggestions, error wording, colour and
destructive-command confirmation belong to `ux-cli`. The shape, naming and
versioning of JSON output belong to `json-documents`. Exit-code tables and
stdout and stderr routing belong to the language rule sets.

## Siblings

`cli-json-reference` supplies the depth files and the scripts, and installs
with this skill. `cli-json-review` audits a tool or a tool family against it.
Bundled as `ux-essentials`.
