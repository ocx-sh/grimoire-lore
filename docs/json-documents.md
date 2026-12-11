# json-documents

Design rules for JSON that a program emits or reads: reports, error documents,
config, manifest, lock and state files, JSON Lines streams, and the JSON Schemas
that describe them. The skill has 24 non-negotiables, 21 named reading tests and
stdlib scripts that lint schemas, captured output and the diff against the last
release.

```sh
grim add ghcr.io/ocx-sh/lore/ux-essentials
```

Installed by the `ux-essentials` bundle. It is a skill and not a rule, because
no file glob reaches every place a document is built. The agent loads it when
it adds or renames a field, chooses `null` or an omitted key, adds a timestamp,
duration, size or id, decides what an empty result returns, bumps a version,
writes a reader, or writes or generates a JSON Schema, including one for an LLM
tool or structured output.

## Three readers

A person opens a document once. A script parses it on every run. An agent
copies the spelling of the last tool it read. The skill makes every document of
a tool family predictable from the others, so the agent's guess is right.

That means snake_case keys and a `type` discriminator, RFC 3339 UTC instants,
integer durations with a unit suffix, no number past 2^53-1 and no `NaN`. It means
one object root, a declared policy for `null` against absent, an empty list for
an empty set and an error for a missing item, and one error document. It covers
the `schema_version` marker, when a change breaks, how readers treat unknown
fields, and how a schema is closed, versioned and published.

## What agents get wrong, ranked

First is copying a spelling from another tool: `createdAt`, `not-found`, a
`version` marker, `-o json`. Then come language and generator defaults shipped
unread, such as serde writing `null`, Python writing `NaN`, and a schema
generator putting `null` into a TOML schema. Then comes strictness by reflex,
where every reader rejects unknown fields and every output schema is closed.

## The checks

`schema_lint.py` reads the schemas a project lists in `contract.toml`.
`json_sample_lint.py` runs the binary once per case, or reads saved output, and
lints the bytes and values. `schema_diff.py` compares the schemas against the
last release and fails on a break that no ledger row acknowledges. A check that
lacks its input prints under `did not run:` and is never a pass. Every
house default, such as snake_case or whole-second timestamps, can be overridden
once, in `vocabulary.toml` or as one `[[pin]]` row in `exemptions.toml`.

## What it does not cover

Whether a CLI has a JSON mode at all, and MCP tool names, descriptions and
approval, belong to `ux-agent-interfaces`. Flag grammar, command shape and env
names belong to `cli-arguments`. Human-readable help and error text belong to
`ux-cli`.

## Siblings

`cli-json-reference` supplies the depth files and the scripts, and installs
with this skill. `cli-arguments` covers the argument side of the same tools.
`cli-json-review` audits a tool or a family against both. Bundled as
`ux-essentials`.
