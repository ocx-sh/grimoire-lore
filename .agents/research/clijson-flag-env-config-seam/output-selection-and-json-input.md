---
title: Output selection and JSON input - one machine-output selector, destination flags, and how a flag takes a JSON document
topic: Flag, env, config and JSON seam (clijson program, domain A+B seam)
agent: research subagent (clijson-flag-env-config-seam)
model: sonnet
date_researched: 2026-12-11
sources_count: 14
scope: |
  Covers how a caller selects machine output (selector name, alias, human value word, projection, TTY independence,
  CI side channels) and how a flag takes a JSON document (path, stdin, inline, byte-exactness, key symmetry).
  Builds on UX-AGENT-01/02 (--format json basics, schema_version, error envelope) without restating them.
  Does NOT cover the documents themselves (JDOC topics), env/config precedence beyond the format selector, or exit codes.
---

# Output selection and JSON input

## Table of contents

1. Summary
2. Findings
   1. How the reference CLIs select machine output
   2. Field projection and embedded query languages
   3. The human value word: `text`, `plain`, `table`
   4. `-o` / `--output`: destination or format
   5. Measured fleet state
   6. TTY versus pipe
   7. A flag that takes a JSON document: path, `-`, `@`, `file://`, inline
   8. Byte-exact reads, size caps, symlinks
   9. Input keys equal output keys; skeleton and round trip
   10. Streaming selector and CI channels
   11. Lint precedent: salesforce `no-json-flag`
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- One selector: `--format <plain|json>`, declared once at the root as a global flag; `--json` is an exact alias for `--format json` and nothing else.
- The alias and the selector must be declared in the parser (clap), never hand-scanned from argv; ocx's pre-clap scan is the cautionary example.
- Result is independent of flag position and order: `tool --json cmd` equals `tool cmd --json`; conflicting spellings are a usage error, never "last wins".
- The human value word is `plain`. Avoid `text`: AWS `text` is tab-separated and gcloud `text` is flattened key:value, so agents will guess wrong.
- `-o` and `--output` are reserved for a destination (file or directory). Never use them to pick a format (az and aws do; do not copy them).
- Output shape and bytes do not change between pty and pipe. Colour or highlighting inside JSON on stdout only under explicit `--color always`.
- No embedded query language (`--query`, `--jq`, `--filter`, `--template`, JMESPath, Go templates). Callers pipe to `jq`. The document is the contract; a query language is a second one.
- A closed `--fields a,b` allowlist is acceptable only where a payload is expensive to compute; names are top-level output keys, never paths or expressions.
- A flag that takes a JSON document takes a PATH, with `-` meaning stdin. No `@file` prefix, no `file://`, no inline JSON by default.
- Inline JSON only when the document is under about 1 KiB and the flag is named `--<thing>-json`; otherwise a quoting error on Windows is the likely outcome.
- Read documents as bytes: no trim, no newline stripping, no re-serialisation. curl `-d @file` strips CR/LF; `--data-binary` and `--json` do not.
- Document the size cap and symlink policy on the flag (ocx `--predicate`: 15 MiB, exit 65 `predicate_too_large`, symlink refused).
- Input keys equal output keys. Anything a command prints must be accepted back by the command that consumes it; unknown input keys are an error.
- Ship a skeleton generator or schema command for every JSON-input flag; AWS skeletons use API names that differ from flag names, which is the anti-pattern.
- Name input flags for the thing (`--input`, `--from`, `--predicate`), never `--json FILE`; `--json` always means "emit JSON".
- A separate selector (`--message-format`, `--progress json`) is correct for event streams; keep `--format` for the final result document.
- CI channels (`$GITHUB_OUTPUT`, dotenv reports) are machine output: closed key set, tested, derived from the same data as `--format json`, and a no-op when the env var is unset.
- Lint the selector: exactly one `--format` definition at the root; per-command `--format` or `--json` definitions fail (salesforce `no-json-flag` precedent).

## Findings

### 1. How the reference CLIs select machine output

| Tool | Selector | Default | Notes |
|---|---|---|---|
| gh | `--json FIELDS` (field list), `--jq`, `--template` | human text | "Some commands support passing the `--json` flag, which converts the output to JSON format"; omitting the field list prints the available fields; `--jq` and `--template` require `--json` plus field names ([gh help formatting](https://cli.github.com/manual/gh_help_formatting)) |
| az | `-o/--output {json,jsonc,table,tsv,yaml,none}` + `--query` | json | query runs client-side on the JSON result "before any display formatting" ([az query](https://learn.microsoft.com/en-us/cli/azure/query-azure-cli)) |
| aws v2 | `--output {json,yaml,yaml-stream,text,table,off}`, config key `output`, env `AWS_DEFAULT_OUTPUT` | json | flag beats env beats config file ([aws output](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-output-format.html)) |
| gcloud | `--format=NAME[ATTR...](PROJECTION)` | yaml-ish `default` | formats: json, yaml, csv, table, value, text (alias of `flattened`), none, get ([gcloud formats](https://docs.cloud.google.com/sdk/gcloud/reference/topic/formats)) |
| kubectl | `-o json|yaml|name|wide|jsonpath|go-template|custom-columns...` | table | one flag mixes formats and embedded query languages ([kubectl get](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_get/)) |
| docker | `--format '{{json .}}'` Go template; `table ...` prefix | table | no bare `--format json` on the formatting page; `{{json .}}` is the documented debug form ([docker formatting](https://docs.docker.com/engine/cli/formatting/)) |
| cargo | `--message-format human|short|json|json-diagnostic-short|json-diagnostic-rendered-ansi|json-render-diagnostics` | human | JSON Lines stream, `reason` discriminator ([cargo external tools](https://doc.rust-lang.org/cargo/reference/external-tools.html)) |
| clig.dev | `--json`, `--plain` | n/a | "`--json`: Display output as formatted JSON"; "`--plain`... one record per line" for grep/awk ([clig.dev](https://clig.dev/#output)) |

Reading: the field has three families. (1) boolean-style `--json` (gh, clig, salesforce); (2) enumerated `--output/--format` (az, aws, gcloud, kubectl); (3) template languages (docker, kubectl, gh `--template`). Only the enumerated family has a value space an agent can list from `--help` and a script can validate. The boolean `--json` is the cheapest to guess. The fleet's ocx/grim/mirror already combine both (`--format plain|json` plus `--json` alias in ocx; grim has only `--format`, measured: `grim --json` is `unexpected argument`).

Correct (both accepted, identical result, any position):

```sh
tool --format json list
tool list --format json
tool --json list
```

Incorrect (measured on ocx, `target/debug/ocx`, version 0.7.0, unknown-subcommand probe `bogus`; the same order dependence is pinned by unit tests at `ocx/crates/ocx_cli/src/app.rs:1377-1383`):

```sh
ocx --json --format plain bogus   # plain text error   (last spelling wins)
ocx --format plain --json bogus   # JSON error document (same two flags, other order)
ocx bogus --json                  # plain text error, because the pre-clap scan reads the root only
ocx bogus --format json           # plain text error as well
ocx --format json bogus           # JSON error document
```

An agent that appends `--json` to the end of a command line (the habit from gh/clig) gets text from an error path, which is the path where a parseable document matters most.

### 2. Field projection and embedded query languages

- az: `--query` is JMESPath, executed on the JSON result first; the docs warn "There's no guarantee CLI output is ordered, so avoid using indexing unless you're sure of the order" and require shell-specific escaping, with PowerShell passing through "two rounds of parsing" ([az query](https://learn.microsoft.com/en-us/cli/azure/query-azure-cli)). Quote-escape rules differ per shell, so the same query string is not portable across the callers (bash, cmd, PowerShell) that call the same CLI.
- aws: with `--output text`, `--query` runs once per page and "includes the first matching element on each page which can result in unexpected extra output"; the page strongly recommends always pairing `text` with `--query` because columns sort alphabetically by key and "resources might have key-value elements added or removed in future updates, altering the column ordering" ([aws output](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-output-format.html)). Moral: a format whose shape depends on projection cannot be stable without the projection.
- gh: field list is a closed enumeration discoverable from the command (`--json` with no argument); `--jq` and `--template` require `--json` plus fields ([gh help formatting](https://cli.github.com/manual/gh_help_formatting)). This is the least harmful form: names, not expressions.
- gcloud: projection language inside `--format` (`table(name, value.x:sort=1)`), `--filter`, `--flatten`; docs make no stability statement ([gcloud formats](https://docs.cloud.google.com/sdk/gcloud/reference/topic/formats)).
- kubectl: `jsonpath`, `go-template`, `custom-columns` plus `-file` variants, and `--allow-missing-template-keys` default `true`, so a typo in a template silently yields empty output ([kubectl get](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_get/)).

Decision for the fleet: no embedded query language. Reasons that can be verified: (a) every query language is a second public contract with its own versioning and quoting rules; (b) agents have `jq` in their toolbelt and write it fluently; (c) silent-empty failure modes (`--allow-missing-template-keys=true`, az indexing on unordered arrays). Where a payload is expensive (SBOM, catalogs), offer a bounded `--fields name,version` allowlist as gh does, and document that omitted fields are absent rather than null only if the document policy says so (JDOC topic).

### 3. The human value word: `text`, `plain`, `table`

- aws: `text` = "multiple lines of tab-separated string values", columns alphabetical by key; `table` = ASCII art, "not as programmatically useful" ([aws output](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-output-format.html)).
- gcloud: `text` is "an alias for `flattened`", one `key: value` pair per line ([gcloud formats](https://docs.cloud.google.com/sdk/gcloud/reference/topic/formats)).
- clig.dev: `--plain` means line-oriented, grep/awk-friendly ([clig.dev](https://clig.dev/#output)).
- Fleet (measured): `plain` in ocx, ocx-mirror, grim; `text` in 14 of the grimoire-lore check scripts (`grep -rn 'add_argument("--format"' skills/*/checks/*.py` returns 14 files, all `choices` containing `text` and `json`; for example `comment_census.py:1356` `default="text", choices=["text","json"]`).

Because the same word means different things across the two largest cloud CLIs, `text` carries no portable meaning. `plain` is already fleet-majority in the Rust CLIs and matches clig.dev. Decision: human value word is `plain`; scripts migrate (`text` stays accepted as a deprecated alias for one release if consumers exist). `plain` promises "for humans, may change"; it is not a parseable format, which is why `json` is the only machine value.

### 4. `-o` / `--output`: destination or format

- az uses `-o` for the format (`-o json|table|tsv`); aws uses `--output` for the format; kubectl uses `-o` for the format; curl uses `-o/--output` for a destination file and treats `-` as stdout ([curl manpage](https://curl.se/docs/manpage.html)); clig.dev lists `-o, --output` as "Output file" ([clig.dev](https://clig.dev/#output)).
- Fleet (measured, `grep -rn --include='*.rs' "short = 'o'"` over ocx, plus the audit): every `-o` in ocx and grim is a destination: `ocx package export -o PATH` (`package_export.rs:17`), `export.rs:22`, `vendor -o DIR` (`options/vendor_output.rs:15`), `package sbom -o PATH` (`package_sbom.rs:59`), `package announce/claim -o DIRECTORY`, `package create -o OUTPUT`; grim `export marketplace|plugin -o DIR`. Zero fleet uses of `-o` select a format.

Two ecosystems, two meanings; an agent trained on both guesses. Decision: in this fleet `-o/--output` is reserved for a destination path. The format flag is `--format` (global). A lint can enforce both halves (section 3, rule 4).

Value-name drift in the audit (`PATH`, `OUTPUT`, `DIRECTORY`, `DIR` for the same concept; ocx `-o` 9 occurrences) belongs to the vocabulary topic, but note that `-` as a value for `-o` should mean stdout, as in curl, and ocx already supports it on `package sbom --output` (audit line 838).

### 5. Measured fleet state

| Item | Measurement |
|---|---|
| ocx selector | `--format plain|json` and `--json`, both root-global; resolved by a hand-written scan `json_requested` (`ocx_cli/src/app.rs:281-299`) run before clap so that a clap failure can still be printed as a JSON document. Rules: last spelling wins; the scan stops at `--`; only the root position is seen. Pinned by tests at `app.rs:1377-1384`. |
| ocx error path | `ocx bogus --json` prints the plain text error; `ocx --json bogus` prints a document with `schema_version: 1`, `command: "external"` (measured). |
| ocx env | `OCX_FORMAT=json ocx version` prints `0.7.0` (measured): no env spelling of the selector exists. Consistent with grim (`--format`, `--color`, `--progress`, `-g` have no env; audit `grim-argument-surface.md:386`). |
| ocx-mirror | Root `--format/--json` (borrowed from `ocx_console`) folded into per-command `--format` by `Command::apply_format` (`ocx-mirror/src/command.rs:41-66`, `with_global` at `:82-87`). Rule: JSON wins if either asks for it; root `plain` never overrides a per-command `json`. This is order-independent, unlike ocx's last-wins; the two tools of one family disagree. |
| grim | `--format plain|json` only; `--json` rejected (measured: `unexpected argument '--json' found`). `--progress auto|json|none` is a separate NDJSON event stream on stderr. |
| scripts | 14 check scripts take `--format text|json`; 58 of 72 scripts (81%) have no machine output at all (audit `scripts-and-secondary-clis.md:335`). |
| `repo_card_check.py` | `--json FILE` is an INPUT flag ("gh repo view --json output, or - for stdin", `skills/github-presence/checks/repo_card_check.py:338`), the only `--json` among scripts; it collides with the family meaning "emit JSON". |
| indexer, indexbot | No machine output flag. indexbot publishes results as `name=value` lines to `$GITHUB_OUTPUT` (GitHub Actions heredoc form) or `$INDEXBOT_OUTPUT` (GitLab dotenv) via `write_ci_output` (`indexbot/src/ocx_indexbot/cli/_common.py:43-74`); it raises `RuntimeError("neither GITHUB_OUTPUT nor INDEXBOT_OUTPUT is set")` when neither exists. |
| `-o` | Destination in every fleet tool (section 4). |
| Document-reading flags (ocx) | `--predicate PATH` (`package_attest.rs:55`, JSON, 15 MiB cap, exit 65 `predicate_too_large`, symlink refused on Unix); `--metadata/-m PATH` (`package create`, `package push`); `--tags-file PATH` (announce, attest, cascade repair, prune, push); `--layers-from` accepts `-` (`options/layers_from.rs:32`) and `package test --script` accepts `-` (`package_test.rs:177`, with a guard that both cannot read stdin). `grep` for `strip_prefix('@')` / `starts_with('@')` over ocx and grim crates: 0 hits, so no flag accepts an `@file` prefix. Secrets use `--*-stdin` switches (6). |
| Pty versus pipe | See section 6. |

### 6. TTY versus pipe

Measured with `script -qc` as the pty and a redirect as the pipe:

- `ocx --format plain version` and `ocx --format json version`: the plain output is byte-identical; the JSON output is NOT. On the pty each token carries ANSI SGR sequences (`ESC[1;34m"schema_version"...`, strings in green, braces bold); piped it is the plain 158-line pretty document. Shape (keys, order, values) is identical after stripping ANSI; bytes are not. A caller that allocates a pty (an agent harness using `script`, `docker run -t`, an IDE terminal) and pipes through `jq` gets a parse error.
- `grim --format json` and ocx error paths: `grim` colourises clap errors on a pty (`ESC[1m ESC[31merror:`), plain when piped. Errors on stderr, so not a machine-output concern, but the same colour gate.
- gh documents the same split: with `--jq` "When connected to a terminal, the output is automatically pretty-printed" and `autocolor` "only emits color to terminals" ([gh help formatting](https://cli.github.com/manual/gh_help_formatting)). gh is the contested precedent (section Contested).
- clig.dev: TTY detection is "the most simple and straightforward heuristic" for human-vs-machine; colour is disabled when stdout is not a TTY ([clig.dev](https://clig.dev/#output)).

Principle: TTY state may select only things a human sees on stderr or in `plain`; it must not alter stdout bytes of `--format json`. Colour inside JSON is a presentation choice requested by `--color always`, not by tty detection.

### 7. A flag that takes a JSON document: path, `-`, `@`, `file://`, inline

| Spelling | Used by | Properties |
|---|---|---|
| `@file`, `@-` | curl `-d`, `--data-binary`, `--json` (added in 7.82.0, shortcut for `--data-binary`, `Content-Type: application/json`, `Accept: application/json`) ([curl manpage](https://curl.se/docs/manpage.html)) | A literal value starting with `@` is ambiguous with a file; `-d` strips CR/LF/NUL from file input, `--data-binary` does not. |
| `file://path` | aws `--cli-input-json file://x.json`, `--cli-input-yaml` ([aws skeleton](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-skeleton.html)) | The same flag accepts inline JSON; path is relative to cwd; command-line parameters combine with the file. |
| `-f FILE|DIR|URL` and `-f -` | kubectl `apply/create/get -f` ([kubectl quick reference](https://kubernetes.io/docs/reference/kubectl/quick-reference/)) | `-f -` plus heredoc is the documented agent-friendly path; accepts directories and URLs (more surface). |
| `--flag PATH`, `-` = stdin | clig.dev: "If input or output is a file, support `-` to read from `stdin` or write to `stdout`" ([clig.dev](https://clig.dev/#output)); ocx `--layers-from`, `--script`; `repo_card_check.py --json FILE|-` | One grammar, no prefix magic, no scheme. |
| inline `--data '{...}'` | curl, many | Needs shell quoting; az docs show two quoting rounds on Windows ([az query](https://learn.microsoft.com/en-us/cli/azure/query-azure-cli)). |

Decision: PATH or `-`. No `@` prefix (ambiguity), no `file://` (adds a scheme parser plus relative-path footgun), no inline JSON by default (quoting). If inline is unavoidable (a tiny object like a label set), name the flag `--<thing>-json` and cap at about 1 KiB.

Correct / incorrect:

```sh
tool attest --predicate predicate.json        # path
generate | tool attest --predicate -          # stdin
tool attest --predicate '{"a":1}'             # incorrect: not a path; fails with "No such file" and teaches nothing
tool attest --predicate @predicate.json       # incorrect: @ prefix not supported (curl habit)
tool attest --predicate file://predicate.json # incorrect: aws habit
```

Stdin conflict: only one flag may read stdin per invocation. ocx guards this (`package_test.rs:177`: both `--layers-from -` and `--script -` is refused). Secrets never go on argv: `--password-stdin`, `--identity-token-stdin` (6 in ocx) match clig.dev "Do not read secrets directly from flags" ([clig.dev](https://clig.dev/#output)).

### 8. Byte-exact reads, size caps, symlinks

- curl: `-d @file` strips carriage returns, newlines and NUL; `--data-binary` posts "exactly as specified with no extra processing whatsoever"; `--json` is documented as a shortcut for `--data-binary` plus the two JSON headers ([curl manpage](https://curl.se/docs/manpage.html)). The same file posted with `-d` and `--data-binary` differs in bytes; with a signed or hashed payload the signature breaks silently.
- ocx `--predicate`: the document is embedded, signed and published to an append-only log, so the file is read as bytes, capped at 15 MiB with exit 65 `predicate_too_large`, read "before any network call, so a bad path costs no round-trip", and on Unix opened without following symlinks (`package_attest.rs:48-55`).

Rules derived: (1) read the file as bytes; if the tool must parse, parse a copy and retain the original bytes for hashing, signing and digesting; (2) no trimming, no CRLF normalisation, no BOM stripping unless the format says so; (3) validate before any side effect; (4) document the cap and the exit code on the flag help; (5) decide symlink policy explicitly and say it; (6) `-` reads stdin to EOF in binary mode (on Windows set binary mode on the stream or CRLF is injected).

### 9. Input keys equal output keys; skeleton and round trip

- aws: skeleton keys are API names ("an AWS CLI parameter named `user-name` might map to the AWS service's API parameter named `UserName`"), differing from flag names; the page tells callers to use `--generate-cli-skeleton` rather than guess; `--generate-cli-skeleton input|yaml-input|output`; the same input file can be combined with flags ([aws skeleton](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-skeleton.html)). Three spellings of one concept (flag, skeleton key, response key) means an agent cannot derive one from another.
- kubectl: `kubectl get -o yaml | kubectl apply -f -` works because output and input are one schema ([kubectl quick reference](https://kubernetes.io/docs/reference/kubectl/quick-reference/)); still, server-populated fields (managedFields) are hidden by default and `--show-managed-fields` re-adds them ([kubectl get](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_get/)).

Rule: a JSON-input document uses the same field names, casing and value spellings as the output document of the corresponding command, and its flag-derived names follow the same derivation (`--max-count` is `max_count`). Provide a generator (`tool X --print-input-schema` or `schema` subcommand) rather than prose. Reject unknown keys (Rust: `#[serde(deny_unknown_fields)]`) so a misspelt key is not silently ignored.

### 10. Streaming selector and CI channels

- cargo: `--message-format` selects an event stream ("the JSON object per line format", `reason` discriminator), separate from the human result. Caveat the docs spell out: it "only controls Cargo and Rustc's output", other tools' output can interleave, so "only interpret a line as JSON if it starts with `{`"; and `build-finished` does not end all stdout. Messages carry no schema version; parsers must "tolerate unknown `reason` values and extra fields" ([cargo external tools](https://doc.rust-lang.org/cargo/reference/external-tools.html)).
- grim: `--progress auto|json|none` is its streaming selector; `json` emits "NDJSON progress events on stderr (one JSON object per line)" (measured help text). Good split: stdout = one result document selected by `--format`; stderr = event stream selected by `--progress`.
- CI channels: `$GITHUB_OUTPUT` takes `name=value` or heredoc lines (multiline delimiter form is mandatory for values with newlines); indexbot generates a random 128-bit delimiter and rejects it if present in the value (`_common.py:43-60`). These are machine output: another program (the workflow) reads them, and a changed key breaks the workflow. They are not selected by `--format`; the runner's env var selects them.

Decision: CI channels count as machine output for stability and test purposes (closed key set, documented, a golden test), but they do not take a `--format` value. Writing is a no-op when the env var is unset (indexbot raising `RuntimeError` makes a laptop run fail after the work is done). The values written should be derivable from the same typed result as `--format json`, so the three surfaces cannot diverge.

### 11. Lint precedent: salesforce `no-json-flag`

`eslint-plugin-sf-plugin` ships `no-json-flag` ("Do not allow creation of json flag"), enabled in both `migration` and `recommended`, no autofix. The reason is that the framework supplies `--json` as a global flag on every command, so a command defining its own is a conflict. Siblings in the same plugin that show the shape of enforceable flag lint: `flag-case` ("Enforce lowercase kebab-case flag names", autofixable), `no-hyphens-aliases`, `no-duplicate-short-characters`, `no-h-short-char` (reserve `-h`), `flag-summary` ([eslint-plugin-sf-plugin](https://github.com/salesforcecli/eslint-plugin-sf-plugin)). Salesforce documents its `--json` and the `SF_CONTENT_TYPE` env spelling in search results (page itself returned 403 to the fetcher, so only the plugin README is cited here). Fleet analogue: a clap lint "no command-level `format`/`json`/`output`-as-format args"; ocx-mirror per-command `--format` is the live violation (kept for compatibility, `command.rs:44`).

## Normative guidance candidates

Each rule: text; rationale; verification; check class.

1. **One selector, `--format <plain|json>`, global at the root.** Rationale: one place an agent looks; `--help` lists values. Verify: walk `tool --help` and every `tool <path> --help`; every node that produces a result lists exactly the root `--format` with `[possible values: plain, json]`; no other flag with value set containing `json`. CHECK CLASS: deterministic (binary `--help` walk). Algorithm: recurse subcommands from `--help`; collect flag lines; regex `--format\s+<[A-Z_]+>`; fail if a node defines `--format` with a value list differing from the root's or if any flag other than `--format`/`--message-format`/`--progress` lists `json` among possible values. With clap, equally from the `clap_complete`/generated command tree: `arg.get_possible_values()`.

2. **`--json` is an exact alias of `--format json`, accepted at the same positions, same result.** Rationale: gh/clig habit; agents append it. Verify: for each result-producing command C and sample args A, run `tool --json C A`, `tool C A --json`, `tool --format json C A`, `tool C A --format json`; the four stdout byte strings must be equal. CHECK CLASS: deterministic (differential run). Algorithm: pick 3 commands that run offline (version, status, a failing usage error); compare with `cmp`. The ocx cases `ocx bogus --json` (text) versus `ocx --json bogus` (JSON) fail this probe today.

3. **No hand-parsed argv for the selector; usage errors honour the selector from the declared parser.** Rationale: the pre-clap `json_requested` scan (`app.rs:281`) duplicates the grammar and drifts (root-only, `--` handling, `=` form). Verify: static source parse for `std::env::args`/`argv.iter()` comparisons against the literals `"--json"`, `"--format"` outside the parser module; CHECK CLASS: deterministic (grep). Algorithm: `rg -n '"--(json|format)"' --glob '!*test*' crates/` and allow only `#[arg]`/`Arg::new` declarations and tests; each other hit is a finding. Replacement (judgment-free): retry with `try_get_matches_from` and a lenient pass (clap `ignore_errors(true)`) to recover the global flag from the partial match, or accept a flag after the subcommand through `global = true` (clap) and read it from the matches.

4. **Flags, env and config for the selector do not conflict: if both `--json` and `--format plain` are given, exit 64 with a usage error; never "last wins" and never "JSON wins".** Rationale: order-dependence (`ocx` last-wins) and tie-break (`ocx-mirror` JSON-wins) disagree within one family; conflict is the only rule an agent can predict. Verify: run `tool --json --format plain version` and `tool --format plain --json version`; both exit 64 with the same stderr; CHECK CLASS: deterministic. Note `--format json --json` (same value twice) is allowed.

5. **The human value word is `plain`; `text` is not used.** Rationale: `text` is tab-separated in aws and key:value in gcloud; `plain` is fleet-majority and clig.dev's term. Verify: `rg -n 'choices=.*"text"|\["text", *"json"\]|value\(.text.\)'` in scripts and Rust; also `--help` walk: the possible values of `--format` equal `{plain, json}` exactly (additional value words for tables need a tool-level ADR). CHECK CLASS: deterministic (grep + help walk). A tolerated deprecated alias `text` must print a one-line stderr warning.

6. **`-o` and `--output` name a destination (file or directory), never a format; `-` means stdout.** Rationale: curl/clig meaning, 100% fleet usage today; az/aws/kubectl habit makes agents try `-o json`. Verify: help walk; for every flag named `-o` or `--output`, value name is one of `PATH|FILE|DIR` and possible values list is empty; additionally `tool <cmd> -o json` must not output JSON to stdout (it creates a file named `json`, or fails because the value is a directory). CHECK CLASS: deterministic. Algorithm: parse clap tree (`ocx_schema` golden `cli.json` style): for each arg with long `output` or short `o`, assert `possible_values == []` and `value_name` in the allowed set.

7. **A `--format json` stdout is byte-identical on a pty and on a pipe.** Rationale: harnesses and IDE terminals allocate ptys; ocx emits ANSI-highlighted JSON on a pty (measured: `ESC[1;34m"schema_version"`). Colour in JSON requires explicit `--color always`; `--color auto` never colours a JSON document. Verify: run under `script -qc` and with redirect for 3 commands; `cmp` equal; additionally grep stdout for `\x1b[`. CHECK CLASS: deterministic. Algorithm: `script -qc "tool --format json status" /dev/null | tr -d '\r' > a; tool --format json status > b; cmp a b`. (Windows: ConPTY via `winpty`/pywinpty; same assertion.)

8. **`--format json` output contains no ANSI escape (U+001B) and no progress text on stdout under any `--color` except `always`.** Rationale: stdout must parse. Verify: `tool --format json --color auto C | python -c 'import json,sys; json.load(sys.stdin)'` exits 0 for every command and `--color never`. CHECK CLASS: deterministic (JSON sample validation). Algorithm: loop commands from the help walk that run offline; `json.load` all stdout.

9. **No embedded query language: no `--query`, `--jq`, `--filter`, `--template`, `--jsonpath`, `--go-template`, `--select` flags.** Rationale: second contract, quoting, silent-empty failures (kubectl `--allow-missing-template-keys` default true; az unordered-array indexing). Verify: help walk for those long names; CHECK CLASS: deterministic (name denylist). A bounded `--fields a,b,c` is permitted when the possible names are enumerated in `--help` and unknown names are exit 64; verify by running with `--fields nope` expecting exit 64. CHECK CLASS: deterministic.

10. **`--json` means "emit JSON" in every tool; input flags are named for the thing (`--input`, `--from`, `--predicate`, `--metadata`), not `--json`.** Rationale: `repo_card_check.py --json FILE` is an input flag and the only `--json` in 72 scripts; an agent that guesses `--json` for output passes a JSON flag a filename. Verify: static parse of `add_argument("--json"` and `#[arg(long = "json")]`: if the argument takes a value (metavar/value_name present, nargs, `action != store_true`), fail. CHECK CLASS: deterministic. Algorithm: python `ast` walk for `add_argument` calls whose first positional starts with `--json` and which have a `metavar` or a non-`store_true` action.

11. **Every flag that reads a JSON document takes `PATH`, with `-` meaning stdin; no `@` prefix, no `file://`.** Rationale: one grammar; `@` ambiguous (curl), `file://` adds a scheme (aws). Verify: help text of each flag with value name `PATH|FILE` states "or `-` for stdin" where stdin is supported; static grep for `strip_prefix('@')`, `starts_with("file://")` in argument-handling code (0 hits today in ocx and grim). CHECK CLASS: deterministic (grep). A flag that reads a document but cannot take `-` needs a stated reason (it needs seeking, it is a signed local file); otherwise judgment (see 12).

12. **Stdin support is offered for documents a pipeline produces (predicates, manifests, layer lists, scripts, tags); only one flag per invocation may read stdin, and the conflict is a usage error naming both flags.** Rationale: `--predicate`, `--metadata`, `--tags-file` are path-only in ocx while `--script`/`--layers-from` accept `-`; an agent composing `generate | tool push --metadata -` hits a file named `-`. Verify: list every PATH-typed document flag (audit: `--predicate`, `--metadata -m`, `--tags-file` x6); ask: could a producer plausibly pipe it? Run `echo '{}' | tool X --flag -` and compare to a file path run. CHECK CLASS: judgment. Heuristic: "producer-pipe test": if the document is generated by another tool in the common workflow, stdin is required; if hand-authored and versioned, path-only is fine. Question: "Would I write a temp file to use this flag in a CI one-liner?" Mechanical half: deterministic differential run of `--flag path` versus `--flag -` for flags that claim stdin support.

13. **Byte-exact reads: the bytes read from the file or stdin are the bytes hashed, signed, digested or embedded; no trim, no newline stripping, no re-serialisation.** Rationale: curl `-d` vs `--data-binary`; signed documents. Verify: round trip test with a document with trailing newline, CRLF line endings and non-canonical key order; assert the stored/signed digest equals `sha256` of the original file. CHECK CLASS: deterministic (digest equality). Algorithm: `printf '{"b":1,\r\n"a":2}\r\n' > d.json; tool X --flag d.json --print-digest` (or inspect the produced blob) and compare to `sha256sum d.json`.

14. **Every document flag documents on its help line: format, size cap, exit code on exceeding it, symlink policy.** Rationale: ocx `--predicate` is the model (15 MiB, 65 `predicate_too_large`, symlink refused). Verify: help text regex for `at most [0-9]+ (KiB|MiB)` on document flags; exit-code table has the named error. CHECK CLASS: deterministic (help regex + exit-code probe with an oversize file; expect 65 or the tool's data-error code, no network call).

15. **Input keys equal output keys: a document printed by command A under `--format json` is accepted by the consuming command B; shared structs, one schema.** Rationale: kubectl `get -o yaml | apply -f -`; aws's three spellings. Verify: schema diff: the JSON Schema of the input document of B must be a subset of (or equal to) the schema of the output of A, key by key; and unknown keys rejected. CHECK CLASS: deterministic (schema diff). Algorithm: emit both schemas (`tool schema`), flatten property names recursively, assert every input property name exists in the output property set with equal type, and `additionalProperties: false` on the input; flag aliases (`#[serde(alias)]`) as findings. Judgment fallback for where output has extra server-populated fields: "Is every extra output field read-only and documented as ignored-on-input?"

16. **Every JSON-input flag has a generator: `tool <cmd> --print-input-schema` (or a documented `schema` subcommand) that prints the JSON Schema; optional `--print-skeleton`.** Rationale: aws skeleton precedent; an agent cannot guess a document, and prose rots. Verify: for each document flag, `tool schema <name>` exits 0 and prints valid JSON Schema; the schema validates the documented example. CHECK CLASS: deterministic (schema lint: `check-jsonschema --check-metaschema`).

17. **Command-line flags and the input document combine with a stated precedence: flag beats document beats env beats config default; the conflict is reported, not silently resolved.** Rationale: aws allows the combination without an error contract in the page; agents guess. Verify: `tool X --flag-x 1 --input doc.json` where doc has `x: 2` yields 1 and prints a stderr note `flag overrides document key x` in verbose mode (or exit 64 if the tool bans mixing); CHECK CLASS: deterministic (differential run).

18. **An event-stream selector is separate from `--format`; `--format json` emits exactly one JSON document on stdout, event streams go to stderr or to a flag-named stream (`--progress json`, `--message-format json`) as JSON Lines with a `type`/`reason` discriminator.** Rationale: cargo and grim splits; mixing document and stream on stdout forces `starts_with('{')` heuristics. Verify: `tool --format json C | jq -s 'length'` equals 1 for every non-streaming command. CHECK CLASS: deterministic.

19. **CI channels are machine output: documented closed key set, golden-tested, derived from the same typed result as `--format json`, and a no-op (not an error) when the env var is unset.** Rationale: indexbot writes `result=` lines that workflows parse; it raises when neither env is set. Verify: golden test of the lines for each subcommand; run with env unset and expect exit 0 with no file written. CHECK CLASS: deterministic. Judgment half: "does a value written to `$GITHUB_OUTPUT` have a counterpart key in the JSON document?"

20. **Lint: the selector flags are defined exactly once in the program (the root), and per-command redefinitions of `--format`, `--json` or `-o`-as-format fail CI.** Rationale: salesforce `no-json-flag`; ocx-mirror per-command `--format` is the standing violation. Verify: static source parse (`rg -n 'long = "format"|long = "json"'` grouped by file; expect 1 definition file per binary) or clap tree walk asserting `global = true` on `format` and absence on subcommands except those listed in an allowlist file with a removal date. CHECK CLASS: deterministic.

21. **Projection by `--fields` only where payload cost justifies; names are top-level keys of the output document, listed in `--help`.** Rationale: gh `--json FIELDS` is the closest to a closed vocabulary. Verify: see rule 9; CHECK CLASS: judgment for "does the cost justify". Question: "Does the command compute data per field (network, hashing) so that omission saves work, or does it only trim a response?" If the latter, reject the flag.

22. **Derive spellings mechanically: long flag `--max-count` ⇄ env `TOOL_MAX_COUNT` ⇄ config key `max-count`/`max_count` ⇄ JSON output key `max_count`; the selector is exempt from env (no `TOOL_FORMAT`) unless added for all tools of the family at once.** Rationale: the topic question; fleet pattern (`--offline`→`OCX_OFFLINE`, `--log-level`→`OCX_LOG` is a stem mismatch the audit flags). Verify: help walk emits flag/env pairs; assert env == uppercase(prefix + flag with `-`→`_`) except entries in an exemption list. CHECK CLASS: deterministic.

## AI-agent angle

What an LLM gets wrong when DESIGNING the interface:

| Mistake | Smallest mechanical check |
|---|---|
| Adds `--json` per command or `--output json` (az/aws/kubectl habit) | Help walk: reject `json` as a possible value of any flag except `--format`; reject `-o` with possible values (rules 1, 6, 20) |
| Adds `--query`/`--jq`/templating "for convenience" | Name denylist on flags (rule 9) |
| Hand-scans argv for `--json` to render usage errors | `rg '"--json"'` outside the parser (rule 3) |
| Uses `text` as the human word | grep for `choices=.*text` (rule 5) |
| Reads a JSON flag with `read_to_string` then `trim()` / re-serialises | Digest-equality round trip test (rule 13) |
| Parses `@file` or `file://` because curl and aws do | grep `strip_prefix('@')` (rule 11) |
| Names an input flag `--json FILE` | `ast` walk (rule 10) |
| Invents input keys that differ from output keys (`maxCount` vs `max_count`) | Schema key diff (rule 15) |
| Ships JSON-input flag without a schema/skeleton command | Probe `tool schema <name>` exits 0 (rule 16) |
| Colours JSON on TTY because "pretty" | pty-vs-pipe `cmp` (rule 7) |
| Writes CI result with `println!("::set-output ...")` (deprecated) or raises when env is unset | Golden test with env unset (rule 19); `rg '::set-output'` |

What an LLM gets wrong when CALLING:

| Mistake | Smallest mechanical check |
|---|---|
| Appends `--json` at the end; the tool honours root position only (ocx) | Differential run (rule 2); caller side: always put `--format json` before the subcommand until the tool passes rule 2 |
| Uses `-o json` expecting a format (writes a file named `json`) | Rule 6 probe; caller side: `tool --help` first |
| Passes `--predicate '{...}'` or `@file` | Fails with `No such file`; fix is `-` or path. Smallest check: print the flag's `value_name`; `PATH` means no inline |
| Pipes JSON to a flag that only accepts a path (`--metadata -`) | Help line lacks "or `-`"; check by grep for `stdin` in the flag help |
| Parses pty output as JSON (harness allocates a pty) | Run `... \| cat -v \| head -c 200` once; rule 7 removes the issue; caller: set `--color never` |
| Assumes the plain format is stable and greps it | Treat `plain` as unstable; only `json` is parsed |
| Assumes `--format json` reaches the error path | Check the exit code first, then parse; stderr for text errors until rule 3 holds |
| Treats `$GITHUB_OUTPUT` text as JSON | Read the key set from the docs; do not parse stdout |

## Contested / evolving

- **TTY-dependent JSON presentation.** gh pretty-prints and colours JSON on a terminal ([gh help formatting](https://cli.github.com/manual/gh_help_formatting)); ocx colours JSON on a pty (measured, 2026-12-11); clig.dev says disable colour when stdout is not a TTY, which allows colour on a TTY. This research sides with byte-identical output because agent harnesses allocate ptys (trend since about 2024 with coding agents running in terminals). Colour opt-in via `--color always`. Disagrees with gh.
- **Boolean `--json` versus `--format json`.** gh, clig.dev, Salesforce use `--json`; az, aws, gcloud, kubectl use a value flag. Trend (as of 2026-12): `--json` as an alias and `--format` as the primary; curl added `--json` in 7.82.0 (March 2022) for a different meaning (request body), showing the word can mean input. Keep the alias strictly for output.
- **Query languages.** Cloud CLIs invested in JMESPath/jsonpath/Go templates and keep them; new tools (gh `--jq` is an embedded gojq, no external binary needed) show the middle path: embed a well-known engine. This research rejects the embedded engine for the fleet because every caller already has `jq`; if an agent environment without `jq` becomes the norm, revisit. Evolving.
- **`@file` versus `-` versus `file://`.** curl is entrenched with `@`; aws with `file://`; kubectl with `-f`. No convergence. Fleet picks PATH/`-`.
- **Human value word.** `text` (aws, gcloud, many scripts), `table` (az, aws, kubectl wide), `plain` (clig.dev, ocx, grim). No convergence; fleet picks `plain`.
- **AWS CLI v1 is in maintenance mode** ([aws skeleton v1 page](https://docs.aws.amazon.com/cli/v1/userguide/cli-usage-skeleton.html)); cite only v2 behaviour. v2 added `yaml-stream` and `off` formats (page current as of this fetch), meaning even mature tools keep widening the format value set, so keep the enumerated space closed and extension by ADR.
- **ocx pre-clap scan** exists so a clap failure can print JSON. Whether clap can serve that need natively (lenient pre-pass over declared globals) was not verified in this research; rule 3 states the requirement, not the mechanism. Era note: clap 4.x behaviour.
- **Salesforce page for `--json`/`SF_CONTENT_TYPE`** returned 403 to the fetcher; only the plugin README is cited.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://cli.github.com/manual/gh_help_formatting | gh formatting manual: `--json FIELDS`, `--jq`, `--template` | current as of 2026-12 | Closed field-list projection; TTY pretty-print note |
| https://learn.microsoft.com/en-us/cli/azure/query-azure-cli | Azure CLI `--query` guide (JMESPath) | updated 2025-08-26 | Unordered-output disclaimer; double quoting on Windows |
| https://docs.cloud.google.com/sdk/gcloud/reference/topic/formats | gcloud `--format` reference | current | `text` = flattened; projection language; no stability promise |
| https://kubernetes.io/docs/reference/kubectl/generated/kubectl_get/ | kubectl get reference | current | `-o` value list; `--allow-missing-template-keys` default true; `--show-managed-fields` |
| https://kubernetes.io/docs/reference/kubectl/quick-reference/ | kubectl quick reference | current | `apply -f -` heredoc; `-f` file/dir/URL |
| https://docs.docker.com/engine/cli/formatting/ | Docker format-command output | current | Go template, `json` function, `table` prefix; no stability statement |
| https://curl.se/docs/manpage.html | curl manpage (curl 8.24.1) | 2026 | `-d` strips CR/LF; `--data-binary` exact; `--json` since 7.82.0; `-o` is a destination |
| https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-skeleton.html | AWS CLI v2 skeletons and `--cli-input-json` | current (v2) | API-name skeleton keys vs flag names; `file://`; flags combine with file |
| https://docs.aws.amazon.com/cli/v1/userguide/cli-usage-skeleton.html | AWS CLI v1 version of the same page | v1, maintenance mode | Shows v1 maintenance status; JSON-only skeleton |
| https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-output-format.html | AWS CLI output formats | current (v2) | `--output`, `AWS_DEFAULT_OUTPUT`, config `output` precedence; `text` + `--query` warning; `off` |
| https://doc.rust-lang.org/cargo/reference/external-tools.html | Cargo external tools, `--message-format json` | current | JSON Lines, `reason`, parse caveat `starts_with('{')`, tolerate unknown fields |
| https://github.com/salesforcecli/eslint-plugin-sf-plugin | Salesforce CLI plugin lint rules | current | `no-json-flag`, `flag-case`, `no-h-short-char`: enforceable flag lint precedent |
| https://clig.dev/#output | Command Line Interface Guidelines, output section | living doc | `--json`, `--plain`, `-o` as file, `-` for stdin, TTY heuristic |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_cli/src/app.rs (lines 281-299, 1377-1384) | ocx selector scan and its pinning tests | repo state 2026-12-11 | Primary fleet evidence for order dependence |
| /home/mherwig/dev/ocx-sh/ocx-mirror/src/command.rs (lines 41-87) | ocx-mirror root-fold of `--format` | repo state 2026-12-11 | JSON-wins fold, disagrees with ocx last-wins |
| /home/mherwig/dev/ocx-sh/indexbot/src/ocx_indexbot/cli/_common.py (lines 43-74) | indexbot CI output writer | repo state 2026-12-11 | CI channel contract, raises when env unset |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/ (ocx-argument-surface.md, grim-argument-surface.md, scripts-and-secondary-clis.md) | Grounding fleet audits | 2026-12 | Flag counts, `-o` usage, 81% scripts without machine output |
