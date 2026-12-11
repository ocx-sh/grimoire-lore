# cli-essentials

The command-line tool set in one install: the `ux-cli`, `ux-agent-interfaces`,
`cli-arguments`, `json-documents` and `cli-json-review` skills.

```sh
grim add ghcr.io/ocx-sh/lore/cli-essentials
```

| Member | Kind | Covers |
|---|---|---|
| `ux-cli` | skill | What a command-line tool prints and does above the language CLI contracts: help, version, typo suggestions, first run, colour and animation, error shape and destructive commands. A matrix script runs the binary |
| `ux-agent-interfaces` | skill | Interfaces whose caller is a program or an agent: JSON output and its envelope, MCP server tools, and approval of agent tool calls by consequence tier. Two scripts check a JSON mode and a saved MCP tool list |
| `cli-arguments` | skill | What a command line accepts and how it may change: flag value grammar, command shape, the flag, env and config seam, one vocabulary of names and short letters across a tool family, and deprecation windows. Scripts dump, lint and diff the argument surface |
| `json-documents` | skill | How JSON a program emits or reads is spelled, shaped, versioned and read: key and scalar encoding, root shape and empty results, the error document, `schema_version` and breaking changes, reader strictness, and JSON Schemas, including the profile an LLM API consumes |
| `cli-json-review` | skill | The explicit trigger for the argument and JSON rules: audits a tool, a release or a whole tool family, one pass per dimension, and reports cross-tool drift |

`ux-quality-reference` and `cli-json-reference` are not members. They carry the
depth files and checks scripts, and the skills require them, so grim installs
them with them.

## Why five skills and no rule

No file glob reaches every parser definition, a tool's source or every place a
JSON document is built. So each member is a skill that loads on the task, and
`cli-json-review` is the trigger someone can name.

## This bundle or `ux-essentials`

This is the command-line subset of `ux-essentials`. A repository that ships a
tool and no page installs this one. A repository that also has a page, an app
or an editor webview installs `ux-essentials` instead: it holds the same five
skills plus the `ux-quality` rule and the `ux-review` skill. Installing both
adds nothing.

The bundle names its members without a tag. It says these five belong together.
Your `grimoire.lock` is what freezes them.

## Siblings

- **`ux-essentials`**: the full interface set, with the rule for markup and
  stylesheets.
- **`shell-essentials`**: completion registration and shell integration.
- The language bundles, such as `rust-essentials` and `go-essentials`, own the
  per-language CLI contract rows these skills cite.
