# cli-json-review

On-demand audit of a command-line tool, a release or a whole family of tools
against the `cli-arguments` and `json-documents` rule sets. It covers flag
grammar, command shape, the shared vocabulary, deprecation, the flag, env and
config seam, JSON document shape, key naming and encoding, `schema_version`
and breaking changes, and JSON Schemas.

```sh
grim add ghcr.io/ocx-sh/lore/cli-json-review
```

Reach for it when you ask to review or audit a CLI's flags, subcommands, env
vars or config keys, its JSON output or schemas, a release for breaking
changes, or several tools for consistent spelling.

## The skills load on a change, so a review needs a trigger

`cli-arguments` and `json-documents` load when an agent adds a flag or changes
a document. Auditing a tool nobody is touching, or a release before it ships,
needs a trigger someone can name. This skill is that trigger.

## Scripts first, then one pass per dimension

It runs the six check scripts first: a dump of the tool's argument surface, a
lint over it, a diff against the last release tag, and the schema and sample
lints. Then it reads the target in nine passes, one per dimension, each with
only that dimension's depth file loaded. A single pass over everything finds
spelling nits and misses the removed flag.

Given several tools, it lints every tool's dump in one call against one
`vocabulary.toml` and reports a drift table: each concept two tools spell
differently, with the rule and the spelling the registry pins.

## It reports, and it never self-approves

Every finding names a command path, a file and line or a JSON pointer, the
rule ID, a concrete failure scenario and the evidence. Severity comes from the
rule, never from the reviewer. Before it reports, the skill tries to refute
each finding. A reading-heuristic result goes to Needs human review, and a
rename, a break or an exemption goes to Needs the owner.

It never writes an exemption, a ledger row or a new baseline to turn a run
green, and it never reports a check that did not run as a pass. The report ends
with `ran:` and `did not run:`. It refuses a diff over 2,000 changed lines or a
surface too large for one pass, and asks for a split.

## What it does not cover

It does not fix findings unless asked. Help text, error wording, colour and
destructive-command confirmation are `ux-review`. Whether a CLI has a JSON mode
at all, and MCP tools, are `ux-agent-interfaces`.

## Siblings

`cli-json-reference` installs with it and holds every script it runs.
`cli-arguments` and `json-documents` own the rules it grades. Bundled as
`ux-essentials`.
