---
title: Success document envelope, null policy, pagination, JSON Lines and byte determinism
topic: "Null policy, envelopes and determinism - what a success, empty and paged result looks like across a tool family, null vs absent vs empty, and what makes the bytes deterministic"
agent: sonnet subagent (workflow clijson, jsonspec-presence-and-document-shape)
model: sonnet
date_researched: 2026-12-11
sources_count: 17 external + 9 local measurements
scope: >
  Covers the success document (flat envelope, collection key, empty and zero-result shape, pagination and end
  signal, dry-run shape), the finding record for check scripts, pretty vs compact, trailing newline, ordering,
  rerun check, and when JSON Lines replaces one document. Builds on UX-AGENT-03/04/06/07 without restating them.
  Not covered: the error document (sibling dive), JSON Schema authoring, field naming, number and timestamp
  formats. Measurements: ocx 0.6.8 and grim 0.16.0 installed binaries (repos 0.7.0 / 0.17.1 read for source).
---

# Success document envelope, null policy, pagination, JSON Lines and byte determinism

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  - [1. Measured state of the fleet](#1-measured-state-of-the-fleet)
  - [2. Top-level type and the flat envelope](#2-top-level-type-and-the-flat-envelope)
  - [3. Collection key](#3-collection-key)
  - [4. Null vs absent vs empty](#4-null-vs-absent-vs-empty)
  - [5. Zero results vs not-found](#5-zero-results-vs-not-found)
  - [6. Pagination and the end signal](#6-pagination-and-the-end-signal)
  - [7. Dry-run document shape](#7-dry-run-document-shape)
  - [8. Finding record for check scripts](#8-finding-record-for-check-scripts)
  - [9. Pretty vs compact, trailing newline](#9-pretty-vs-compact-trailing-newline)
  - [10. Ordering and the rerun check](#10-ordering-and-the-rerun-check)
  - [11. JSON Lines: when, and the terminal record](#11-json-lines-when-and-the-terminal-record)
  - [12. Passthrough commands](#12-passthrough-commands)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- A success document is one flat JSON object: `schema_version` first, then the payload fields. Never a bare array or scalar. Measured: ocx 62/62 roots are objects, grim 0 bare arrays; the catalog check scripts diverge: 9 of 13 classified scripts emit a bare array root.
- `command` is not required on a success document (ocx: 0 of 62 roots carry it; it appears only on the error document). The caller knows what it ran. Add it only to JSON Lines records that get interleaved or logged.
- The collection key is `items`. Google, Kubernetes, grim (11 commands) and ocx (18 roots) agree; Azure `value` and JSON:API `data` are the minority.
- A collection field is always present and `[]` when empty. Kubernetes, JSON:API, SARIF 3.14.23 and grim agree; no source endorses omitting an empty collection.
- Optional scalars: omit when absent (Azure, Google "consider removing", ocx 169/172). `null` only as a documented tri-state. grim's always-`null` policy is a declared fork: match the tool you are editing, never mix inside one tool.
- Zero results of a filter or search are `exit 0` with `"items": []`. A named positional that resolves to nothing is an error with a not-found class, not an empty list. `ocx index list nonesuch/x` exits 0 with `tags: []` and a stderr-only warning: an agent cannot tell absent from empty.
- Every list with a `--limit` carries `truncated` (bool, always present). Cursor paging uses an opaque `next` string that is absent on the last page and never `null` or `""`.
- The end of a cursor sequence is one signal only. A page can be empty and still not the last (AIP-158), so loop on the cursor, never on `len(items)`.
- `--dry-run` returns the same schema as the real run plus a root-level `dry_run` boolean that is always present on commands that accept the flag. ocx `clean` puts `dry_run` per item, so an empty dry run is byte-identical to an empty real run (measured).
- Finding record for check scripts: `{"schema_version":1,"findings":[{path,line,rule,severity,message}]}`. Location key is `path` (repo-root-relative, `/`-separated), `line` 1-based, `severity` in `must|should`. Measured location keys across the catalog: `path` 5, `page` 4, `file` 1, `where` 2.
- Single documents are pretty-printed with 2-space indent and exactly one trailing `\n`, independent of TTY. Both fleet CLIs do this. JSON Lines is compact, one record per line.
- Determinism: fixed struct field order for fixed keys, sorted keys for dynamic maps, sorted arrays that are sets, no absolute paths, no wall-clock or pid in the document. Check: run twice and `cmp`, then run once more from another cwd with `PYTHONHASHSEED=random`. 17 of 17 read-only ocx and grim JSON commands were byte-identical across two runs.
- Replace a single document by JSON Lines only when output is unbounded, long-running or useful before completion. The stream starts with a record carrying `schema_version` and ends with a terminal record carrying `ok`, because JSON Lines has no end-of-stream marker and a killed process looks like a short success.
- A `--format json` command that wraps a child process (`ocx exec`) is `passthrough`: child stdout flows to stdout unwrapped (measured). Declare it; do not promise a document.
- Use `type` as the record discriminator (ocx 15 unions, Terraform). cargo uses `reason`, grim uses `action`/`event`/`kind`: three spellings is the drift to avoid.

## Findings

### 1. Measured state of the fleet

All numbers below are mine, with the command. Grounding audit: `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-output-contracts.md`.

| Measurement | Result | How |
|---|---|---|
| ocx top-level type | 62/62 report roots are objects; `schema_version` 62/62 | `python3 -I` over `crates/ocx_schema/tests/golden/reports.json` `$defs` |
| ocx collection key | `items` on 18 of 62 roots; 44 name their arrays (`config_layers` 4, `rule_sets` 3, `packages` 3, ...) | same walk, `type == array` properties |
| ocx `items` siblings | 14 of 18 `items` roots have only `schema_version` + `items`; 4 add siblings (`dry_run`/`tags_file`, `advisories`/`binaries`/..., `rule_sets`...) | same walk |
| ocx `command` on success | 0 of 62 roots (only `Entrypoint.command`, unrelated) | property-name search in `$defs` |
| ocx pagination fields | no `next`, `cursor`, `limit`, `page`; `truncated` on 2 defs, `total` on 1 (`ListingSummary`) | property-name search |
| ocx `dry_run` | 5 defs: root on `PackageCascadeRepairRoot`, `PruneOutcomeRoot`; **per item** on `CleanEntry` | same; `crates/ocx_cli/src/api/data/clean.rs:55` |
| grim top-level | 11 commands `{"items":[...], ...siblings}`; never bare; `fetch` has 3 untagged shapes | audit 2.2; live `grim --format json search foo`, `status`, `config list` |
| grim empty | `{"items":[]}`, `{"items":[],"checked":false}`; `search` adds `sources`, `total`, `truncated` | live runs, empty project |
| Byte determinism | 17 of 17 commands byte-identical across two consecutive runs (ocx: `version about index list index catalog package describe config list env status self update --check`; grim: `context config list config registry list search describe config get schema --kind lock completions bash`); every output ends in `0x0a` | `a=$(cmd; echo rc=$?); b=$(cmd; echo rc=$?); [ "$a" = "$b" ]`, `xxd` of last byte |
| Environment sensitivity | `ocx about` is 1038 bytes under a zsh parent and 1039 under bash (`shell` is read from the environment, serialized as `"Zsh"`, a Debug-cased value in a tool whose enums are snake_case) | two probe runs |
| Passthrough | `ocx --format json exec -- sh -c 'echo child-out; echo child-err >&2; exit 3'` -> stdout `child-out`, stderr `child-err`, rc 3; output identical under `--format plain` | live, project with empty `ocx.lock` |
| Zero vs not-found | `ocx --offline --format json index list nonesuch/x` -> rc 0, stdout `{"schema_version":1,"items":[{"package":"nonesuch/x","tags":[]}]}`, stderr `warning: Package ... not found in the index.` | live |
| Catalog scripts | 13 of 14 `--format json` scripts classified by static read of `skills/*/checks/*.py`: bare array 9 (`cleanup_check`, `comment_census`, `guard_recogniser`, `interface_leak`, `doc_declaration`, `doc_examples`, `nav_depth`, `strip_prose`, `focus_outline`), object 4 (`linkage_check` `{findings}`, `links_raw` `{findings,skipped}`, `actions_scan` `{findings,notes}`, `page_structure` `{pages,findings}`); `landing_check` not classified | `grep -n json.dump` per file |
| Catalog location key | `path` 5 (`comment_census`, `guard_recogniser`, `interface_leak`, `linkage_check`, plus `cleanup_check` unverified), `page` 4, `file` 1 (`actions_scan`), `where` 2 (`page_structure`, `focus_outline`) | same grep |
| Catalog indent | 1 (`cleanup_check`, `guard_recogniser`, `linkage_check`, `comment_census` json mode, `focus_outline`), 2 (8 scripts), `interface_leak` has a width option | same grep |
| Catalog `sort_keys` | only in baseline-file writers (`comment_census.py:1231`, `linkage_check.py:568` via `sorted(...)`), never on report stdout; findings rows are sorted by `(path, line[, rule])` in 3 scripts | grep |

Differences from the commission's prior counts: I count 9 bare arrays (not 10) and find `sort_keys` on baselines only; the finding-sort rule is where the catalog already converges.

### 2. Top-level type and the flat envelope

[RFC 7493 section 4.1](https://datatracker.ietf.org/doc/html/rfc7493) says protocol designers "SHOULD NOT use top-level JSON texts that are neither objects nor arrays" and 4.2 says unrecognised members MUST be ignored. RFC 7493 does not forbid arrays; the argument against a bare array is evolution, not the RFC: [Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md) says adding paging to a list later is a breaking change, and a bare array has no place for `truncated`, `warnings` or `schema_version`. Every large producer wraps: Google (`data.items`), Azure (`value`), Kubernetes (`kind: PodList`, `items`), JSON:API (`data`).

Flat vs nested envelope: Google's guide wraps payload under `data` with `apiVersion` beside it ([guide](https://github.com/google/styleguide/blob/gh-pages/jsoncguide.md), written for 2010s Google web APIs; treat as historical for the wrapper, still good for naming). ocx and grim go flat: `schema_version` and payload fields share one object. Flat costs one reserved name (`schema_version`) and saves a `.data` hop in every `jq` filter, which matters because agents follow output literally.

```json
// correct (ocx style, empty collection)
{"schema_version": 1, "items": []}
// incorrect (cannot grow: where does `truncated` go?)
[]
```

Required keys of the success envelope, decided: `schema_version` (integer, first key) for tools that own a versioned contract (ocx; grim lacks it, additive-only, see Contested); the collection key if the command lists; nothing else. `command` and `warnings` are not required (section 5 explains `warnings`).

### 3. Collection key

[Google](https://github.com/google/styleguide/blob/gh-pages/jsoncguide.md): "The property name `items` is reserved to represent an array of items"; the reason given is that generic pagination can "know to page on the `items` array", and arrays take plural names. [Kubernetes](https://kubernetes.io/docs/reference/using-api/api-concepts/) lists use `"kind": "PodList"` with `"items": [...]`. [Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md): use `value` "unless a more appropriate name is available", for OData compatibility. [JSON:API](https://jsonapi.org/format/): collections live in `data`.

For CLIs the fleet already chose `items`. The measured problem is the other 44 ocx roots that name their arrays (`packages`, `config_layers`): those are not wrong when the document is a single record with a sub-list, but a command whose purpose is "list things" and that is not `items` forces an agent to learn a key per command.

Correct vs incorrect:

```json
// list command: generic key
{"schema_version": 1, "items": [{"name": "cmake", "version": "3.31"}]}
// single record with one sub-list: named key is fine
{"schema_version": 1, "package": "cmake", "tags": ["3.31", "3.30"]}
// incorrect: a list command with a one-off key
{"schema_version": 1, "results": [...]}
```

Test for "is this a list command": the document's job is N parallel records of one type. Then `items`, with siblings only for envelope metadata (`truncated`, `next`, `total`, `warnings`).

### 4. Null vs absent vs empty

Three layers, each with a source:

1. **Arrays and objects that are part of the contract: always present, `[]` / `{}` when empty.** [SARIF 2.1.0 3.14.23](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html): when the tool ran and found nothing, `results` "SHALL be an empty array"; `null` is reserved for "the tool failed to start". That is the one place a spec gives `[]` and `null` different meanings, and it is the model for a tri-state: `[]` = ran, found none; absent/`null` = did not run. [JSON:API](https://jsonapi.org/format/): "A logical collection of resources MUST be represented as an array, even if it only contains one item or is empty"; `null` only for a single resource that points to nothing. grim states the same (`{"items":[]}`, always-present arrays).
2. **Optional scalars and objects: omit.** [Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md): "DO NOT" send fields with null, omit them; services treat missing and null as identical. [Google](https://github.com/google/styleguide/blob/gh-pages/jsoncguide.md): "consider dropping the property", except where `0` means something. ocx: 169 of 172 `Option` fields use `skip_serializing_if`, 0 `null` in the schema (lint L03).
3. **`null`: only a documented tri-state, or a whole-policy choice.** grim serializes all 70 `Option` fields as `null` and bans `skip_serializing_if` in `src/api/`. Its reasoning (stable key set, no "absent" state) is coherent; the fleet problem is the fork, not either side.

```json
// ocx policy: absent field = not applicable
{"schema_version":1,"name":"cmake"}
// grim policy: explicit null, key set fixed
{"key":"options.clients","value":null,"set":false,"scope":"project"}
// incorrect in ocx (L03), incorrect in grim (missing key): mixing
```

Booleans are never omitted-means-false: `{"set": false}` over absent `set`. Azure's sentence that missing and null "are identical" is a service rule for consumers that treat both as unset; it does not apply to booleans, whose absence an agent reads as unknown.

Also: [RFC 7493 2.3](https://datatracker.ietf.org/doc/html/rfc7493) forbids duplicate member names and says member order has no meaning. Order stability is therefore an agreement the family adds on top (section 10), not something JSON gives.

### 5. Zero results vs not-found

Kubernetes returns `404` for a get of a named object and `200` with `items: []` for a list. [AIP-158](https://google.aip.dev/158) defines the empty case only for `skip`: unfulfillable skip "must" be `200 OK` with an empty result set, with no `next_page_token`. Same line for a CLI:

- Query, filter or search (`grim search foo`, `ocx index catalog`): `exit 0`, `"items": []`.
- Positional names a specific entity and it does not exist: error document, not-found class, non-zero exit.
- Several positionals (ocx `index list <PACKAGE>...`): one row per input, and a not-found row carries a closed `status` (`found|not_found`) instead of `tags: []`, because a batch cannot fail wholesale for one miss.

Measured failure: `ocx index list nonesuch/x` printed `{"items":[{"package":"nonesuch/x","tags":[]}]}`, rc 0; the only signal is a stderr warning. A caller that reads stdout alone sees a package with zero tags, identical to a real package whose tags were all pruned.

Warnings: partial success (grim `search` with one source down) is already carried in `sources[].ok/error` and in a `capped` flag. Decision: a command that can degrade carries `warnings` as an always-present array (`[]`) of objects `{code, message}`; a command that cannot degrade omits the key entirely (an always-present empty `warnings` on every command is noise in 60 roots). Warnings that exist only on stderr (ocx today) are invisible to `--format json` callers that discard stderr.

### 6. Pagination and the end signal

Four sources, three different end signals:

| Source | Cursor | End signal | Total |
|---|---|---|---|
| [AIP-158](https://google.aip.dev/158) | `next_page_token` | empty string: "the _only_ way to communicate end-of-collection"; token must be opaque | `total_size` optional, may be an estimate |
| [Kubernetes](https://kubernetes.io/docs/reference/using-api/api-concepts/) | `metadata.continue` | `"continue": ""` on the last page | `remainingItemCount` optional |
| [Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md) | `nextLink` (absolute URL) | key absent: "DO NOT return the `nextLink` field at all" on the last page, never `null` | do not return a total `count` (may be expensive) |
| [JSON:API](https://jsonapi.org/format/) | `links.next` | key "omitted or have a `null` value" | `meta` |

grim's CLI shape is offset-based (`--offset`/`--limit`) with `total` and `truncated` as always-present siblings of `items`; ocx has no pagination at all (0 cursor fields in 62 roots).

Decision for the family:
- Offset/limit commands (bounded by a flag, deterministic order): `truncated` always present. `total` present only when exact; when it is a lower bound (a source failed) omit it or document the lower-bound case with a separate field. grim says `total` is a lower bound when sources are missing; that belongs in a boolean (`total_exact`) rather than prose.
- Cursor commands: `next` opaque string, **absent** on the last page. Absent beats `""` because a shell `jq -e '.next'` exits 1 for `null`/absent but 0 for `""`, and beats `null` because Azure bans it and `//empty` handling differs. The two spellings that both appear in the wild (`""` in Google/k8s, absent in Azure/JSON:API) are mutually unsafe: pick one per family.
- A page can be empty or short and not be last ([AIP-158](https://google.aip.dev/158): pages may contain fewer results than requested, "including zero"). Loop on the cursor.
- The same sort and filter apply on every page ([Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md)); a changed filter with a stale cursor is an error, not a silent reset ([AIP-158](https://google.aip.dev/158): other arguments must match, else `INVALID_ARGUMENT`).
- Decide before shipping: "Adding paging later is a breaking change" ([Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md)). Any list that can grow past a few hundred rows ships with `truncated` on day one.

```json
// page 1 of a cursor list
{"schema_version":1,"items":[{"name":"a"},{"name":"b"}],"truncated":true,"next":"c3RhcnQ"}
// last page: no "next"
{"schema_version":1,"items":[{"name":"c"}],"truncated":false}
// incorrect: three end signals at once
{"items":[],"next":"","has_more":false,"next_page":null}
```

### 7. Dry-run document shape

[Kubernetes dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/): "The response body for the request is as close as possible to a non-dry-run response", and no side effects. ocx and grim implement dry-run four different ways (measured from source):

| Command | Where the dry-run fact lives |
|---|---|
| `ocx clean` | per item: `CleanEntry.dry_run` (`clean.rs:55`); root has only `items` |
| `ocx package prune`, `package cascade repair` | root `dry_run` boolean |
| `ocx package copy` | root `status`: `copied` vs `planned` (`package_copy.rs:70`) |
| `grim config set` | root `dry_run` boolean (`config_report.rs:190`); `grim publish` per-item `status: dry-run`; `grim release` `pushed: false` |

Live proof of the first row: `ocx --offline --format json clean --dry-run` and `clean` both print `{"schema_version":1,"items":[]}`. With nothing to clean, the dry run and the real run are byte-identical, so an agent that asked for a dry run cannot verify it got one.

Decision: same schema as the real run; root-level `dry_run` boolean, always present on every command that accepts `--dry-run` (so `false` appears on real runs); item verbs keep the real run's vocabulary (`removed`, not `would_remove`) because the root flag says which tense applies; exit code identical to the real run's would-be code where the outcome is knowable. Per-item `dry_run` is redundant once the root has it; keep it only if a legacy contract forces it.

### 8. Finding record for check scripts

Prior art for the record:

| Tool | Shape | Location | Severity |
|---|---|---|---|
| [ESLint json formatter](https://eslint.org/docs/latest/use/formatters/) | top-level **array** of files, `messages[]` | `filePath` + `line`, `column` | numeric `severity` 1/2, `ruleId` |
| [ShellCheck json1](https://raw.githubusercontent.com/koalaman/shellcheck/master/shellcheck.1.md) | `{"comments":[...]}`; legacy `json` is the bare array | `file`, `line`, `endLine`, `column`, `endColumn` | `level` string (`error|warning|info|style`), numeric `code` |
| [SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) | `runs[].results[]` | `locations[].physicalLocation.artifactLocation.uri` (relative, `uriBaseId`) | `ruleId`, `level` |
| [Ruff](https://docs.astral.sh/ruff/settings/#output-format) | `output-format` `json` among 9 values | (page excerpt does not show the shape; not relied on) | |

ShellCheck is the instructive case: it shipped a bare array (`json`), then had to add `json1` with a wrapper, with 8-column tab stops fixed to 1. That is a worked example of the bare-array cost.

The catalog's scripts converge on `{path|page|file|where, line, rule, message[, severity]}`; 4 key names for one concept means a downstream aggregator needs 4 branches. Decision:

```json
{
  "schema_version": 1,
  "findings": [
    {"path": "skills/x/SKILL.md", "line": 12, "rule": "LEN-03", "severity": "must", "message": "..."}
  ],
  "summary": {"files": 41, "must": 1, "should": 0}
}
```

- `path`: repo-root-relative, `/`-separated, never absolute (SARIF Appendix F.4 on absolute paths, section 10). A built-site check uses the page path under the dist root, still `path`.
- `line`: integer >= 1, omitted when the finding has no line; never `0`, never `null`.
- `rule`: stable ID, `^[A-Z][A-Z0-9]*-[0-9]{2}$`-style or kebab slug, one spelling per catalog; never the message text.
- `severity`: `must` | `should` (the catalog's RFC 2119 vocabulary; map `must`->SARIF `error`, `should`->`warning`).
- `message`: one line, no ANSI.
- Findings sorted by `(path, line, rule, message)`, code-point order; `line` absent sorts first.
- A clean run: `findings: []`, exit 0. Skipped inputs go in `skipped: [{path, reason}]`, notes in `notes: []`, both always-present when the script can skip.
- The exit code, not the document, signals "findings exist" (script-specific; do not put `ok` in the document, it duplicates the exit code and can drift).

### 9. Pretty vs compact, trailing newline

Fleet today: ocx `serde_json::to_string_pretty` 2-space (`ocx_console/src/data_interface.rs:155-163`), grim `write_json_pretty` 2-space, colour only on a colour terminal; every measured output ends in `0x0a`. Catalog scripts: indent 1 or 2, one case configurable.

Reasoning for pretty single documents: goldens and diffs in the fleet are line-oriented; byte output must not depend on TTY (otherwise piping changes the bytes, breaking the rerun check in section 10); size matters less than determinism for documents of this scale. Reasoning against: tokens (agents read the bytes); pretty adds roughly whitespace overhead, an inline-array style that `serde_json` pretty does not offer. Compact for bulk and streamed output, see section 11.

Trailing newline: exactly one `\n` after the closing brace. [jsonlines.org](https://jsonlines.org/) makes the terminator "strongly recommended but not required" for files; for a single document the newline is what keeps the shell prompt off the last line and makes `cmp` against a golden insensitive to editors that add one.

```python
# correct
sys.stdout.write(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
# incorrect: print() of dumps adds the newline, + "\n" doubles it; and sort_keys/indent drift per script
print(json.dumps(doc, indent=1))
```

`ensure_ascii`: choose one per family (`False` keeps non-ASCII readable and bytes UTF-8; `True` escapes). RFC 7493 requires UTF-8 for I-JSON messages ([RFC 7493 2.1](https://datatracker.ietf.org/doc/html/rfc7493), not fetched in full: relied on only for the duplicate-name and order text I read; verify the encoding clause before citing it).

### 10. Ordering and the rerun check

Three ordering classes:

1. **Object member order**: [RFC 7493 2.3](https://datatracker.ietf.org/doc/html/rfc7493) says order "does not change the meaning". So order is a stability convenience. For fixed keys use declaration order (serde struct order; Python dict insertion order) with `schema_version` first: no sorting needed and the header reads naturally. For dynamic maps (keys are user data: package names, digests) sort. ocx does so: 69 `BTreeMap` vs 26 `HashMap` hits in `api/data`, every `HashMap` an input sorted into the serialized type, with unit tests that fail on hash order. [serde_json](https://docs.rs/serde_json/latest/serde_json/map/index.html): by default `Map` is a `BTreeMap`; `preserve_order` switches to `IndexMap`: a feature flag enabled transitively by another crate changes your bytes, so pin the choice in a test.
2. **Array order**: arrays of records carry a documented sort key (grim's `search` sort keys are a contract); arrays that are sets (tags, platforms) are sorted. [SARIF Appendix F.3](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) suggests sorting results "first alphabetically by analysis target URI, then numerically by line number, then by column number, then alphabetically by rule id" because parallel analysis yields any order.
3. **Canonical form** (hash and sign): [RFC 8785 JCS](https://www.rfc-editor.org/rfc/rfc8785) sorts members recursively by raw name, never reorders arrays. Not needed for display output; needed if a document is hashed or signed.

Nondeterminism sources, from [SARIF Appendix F.2-F.4](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html): process id, start/end time, machine, account, working directory, environment variables, console capture, GUIDs, absolute paths, memory addresses. SARIF's remedy is relative paths with `uriBaseId` and an opt-in `--deterministic` switch; for a CLI whose JSON is always consumed by machines, the document should be deterministic by default and carry timing only in a field that is documented as volatile.

Measured: 17 of 17 read-only commands identical on two consecutive runs. Not measured: variation of cwd, `HOME`, locale, `TZ`, hash seed. The one environment dependence found: `ocx about` varies with the parent shell. That is legitimate content (it reports the shell) but demonstrates that "same command, same bytes" holds only for the same environment, so the rerun check must hold the environment fixed and then vary exactly the variables the document claims not to depend on.

Rerun check, concrete:

```sh
a=$(cmd --format json 2>/dev/null); b=$(cmd --format json 2>/dev/null)
[ "$a" = "$b" ] || echo NONDETERMINISTIC
# vary what must not matter
c=$(cd "$(mktemp -d)" && PYTHONHASHSEED=random TZ=Pacific/Auckland LC_ALL=C cmd --format json 2>/dev/null)
```

### 11. JSON Lines: when, and the terminal record

Specs:

- [jsonlines.org](https://jsonlines.org/): UTF-8, no BOM, each line one valid JSON value, `\n` terminator (`\r\n` tolerated), blank line invalid, terminator after the last record "strongly recommended", media type `application/jsonl` "not yet standardized", extension `.jsonl`.
- [NDJSON spec 1.0.0](https://github.com/ndjson/ndjson-spec) (2014): each text MUST NOT contain newlines; a parser "SHOULD raise an error" on an unparseable line and "MAY silently ignore empty lines"; media type `application/x-ndjson`, extension `.ndjson`. Caution: the domain `ndjson.org` redirected to a page carrying gambling spam when fetched on 2026-12-11; cite the GitHub repo only.
- [RFC 7464 JSON text sequences](https://www.rfc-editor.org/rfc/rfc7464): `application/json-seq`, each text prefixed with RS (0x1E) and ended with LF, built for truncation detection of top-level numbers; parsers continue after a malformed element. Different wire format from JSON Lines: a consumer written for one will not read the other.
- Key operational fact: none of the three defines an end-of-stream marker. [RFC 7464 2.3](https://www.rfc-editor.org/rfc/rfc7464) discusses exactly this: appended data truncated by a crash. A killed producer is indistinguishable from a finished one.

Prior art for records and the terminal record:

- [cargo](https://doc.rust-lang.org/cargo/reference/external-tools.html): `--message-format=json` writes "JSON object per line" to stdout, discriminator key `reason`, terminal record `{"reason":"build-finished","success":true}` which "can be helpful for tools to know when to stop reading JSON messages". Limits stated by cargo itself: the flag cannot control other tools' output, `cargo run` mixes the program's output after `build-finished`; the workaround is "only interpret a line as JSON if it starts with `{`". Cargo does not promise stability of these messages the way it does for `cargo metadata`.
- [Terraform](https://developer.hashicorp.com/terraform/internals/machine-readable-ui): "The first message output has type `version`", with `terraform` and `ui` (schema version); minor bumps add, consumers "Ignore any object properties with unrecognized names", majors: "Reject any input which reports an unsupported major version"; every record has `@level`, `@message`, `@module`, `@timestamp`, `type`; unknown message types: show `@message`; terminal info in `change_summary`.
- grim `--progress json`: NDJSON on stderr, events `start|advance|finish`, discriminator `event`, `json!`-built, unversioned, experimental (`src/cli/progress.rs:62-103`).

When JSON Lines replaces a single document, decided: (a) the output is unbounded or has no useful size limit, (b) the process is long-running and records are useful before it ends, (c) a consumer should be able to act on the first record while the rest streams. If the whole result fits in one bounded list, one document; do not stream a 12-row result because streaming looks modern.

Stream contract:
- First record: `{"type":"start","schema_version":1}` (Terraform's `version`-first idea; the record names the contract before any payload).
- Every record: compact single line, `type` discriminator, snake_case; `"\n"` terminator including after the last.
- Last record: `{"type":"end","ok":true}` plus counts. `ok` is a boolean that does not replace the exit code; it exists so a reader can tell "finished" from "cut". A stream with no `end` record is an error to the consumer.
- Unknown `type`: ignore, optionally show `message` (Terraform).
- Diagnostics go to stderr, records to stdout, one stream per purpose. grim writing progress records to stderr and cargo writing build records to stdout are both valid; document which and keep it fixed per command.

```jsonl
{"type":"start","schema_version":1}
{"type":"item","name":"a"}
{"type":"item","name":"b"}
{"type":"end","ok":true,"count":2}
```

### 12. Passthrough commands

ocx declares `passthrough` as an output mode in its typed registry (6 leaves, `crates/ocx_schema/tests/golden/cli.json`): `ocx exec` hands the child its stdio. Measured: `--format json` does not change that; child stdout reaches stdout raw (rc 3 propagated), child stderr reaches stderr. If ocx itself fails before spawning, the error document is printed on stdout (measured earlier: `exec` with a missing lock prints a JSON error, rc 78). A caller must therefore branch on exit code and, for a passthrough command, never assume the stdout is a document. This is the cargo limitation restated ([cargo](https://doc.rust-lang.org/cargo/reference/external-tools.html): `cargo run --message-format=json` cannot control the program's output).

Rule shape: every command's output mode is one of `report | empty | passthrough | stream`, declared in machine-readable help; only `report` promises a document.

## Normative guidance candidates

Check class legend: **D** = deterministic (script decides), **J** = judgment.

1. **Rule:** A `--format json` success document is one JSON object whose first key is `schema_version` (integer), never a bare array, string or number.
   - Rationale: a bare array cannot gain `truncated`, `warnings` or a version without a breaking change ([Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md)); ShellCheck had to add `json1` for this reason.
   - Verify: run each documented command with `--format json`, parse stdout, assert `type(doc) is dict` and `next(iter(doc)) == "schema_version"`.
   - **D**: JSON sample validation. Algorithm: walk the CLI via `--help` to enumerate leaves marked as reports; run each with fixtures; `json.loads(stdout)`; assert dict and first key. For catalog scripts: static parse for `json.dumps(<List>`/`json.dump([`  at the emit site, flag any list root.
   - Applies to tools with a contract version; a tool that has declared an additive-only policy without `schema_version` (grim) exempts the second clause via its policy file, not silently.

2. **Rule:** The collection key of a list command is `items`; sibling keys of `items` are only envelope metadata (`truncated`, `next`, `total`, `warnings`, `dry_run`).
   - Rationale: a generic consumer pages on one key ([Google](https://github.com/google/styleguide/blob/gh-pages/jsoncguide.md)); 44 of 62 ocx roots name arrays ad hoc.
   - Verify: for commands whose help text says "List"/"Show all", the root has an array property named `items`.
   - **D** (schema lint): from the published report schema, for every root with a top-level array property, assert the name is `items` unless the root also has a non-collection payload field (then it is a record with a sub-list and exempt). **J** for whether a root "is a list command": answer "is its job N parallel records of one type?"

3. **Rule:** A collection field is always present and `[]` when empty; it is never omitted and never `null`.
   - Rationale: [JSON:API](https://jsonapi.org/format/), [SARIF 3.14.23](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html), grim all say so; `jq '.items[]'` must not branch.
   - Verify: run each list command against an empty fixture; assert `doc["items"] == []`.
   - **D** (JSON sample validation on an empty fixture; schema lint: every `array` property is in `required`, never `nullable`).

4. **Rule:** One null policy per tool, declared in the tool's contract file. Omit-style: no `null` anywhere in the output schema; optional scalars carry `skip_serializing_if`. Null-style: every optional field is serialized as `null`; `skip_serializing_if` is banned in the report types. New tools use omit-style.
   - Rationale: ocx 169/172 omit vs grim 70/70 null; an agent copying across forks produces both violations.
   - Verify: static parse of the report structs (Rust: every `Option<_>` pub field has `skip_serializing_if = "Option::is_none"` or none does; Python: one `if x is not None` pattern) plus a JSON sample scan for `null`.
   - **D**: grep. Algorithm: `rg -c 'skip_serializing_if' src/api` vs `rg -c 'Option<'`; the ratio must be 0 or 1 (modulo a ledger of exemptions); schema lint L03 style `null` scan for omit-style tools.

5. **Rule:** Booleans and counts are never omitted to mean false or zero; absence is reserved for "not applicable".
   - Rationale: an agent reads absence as unknown; Google keeps `balance: 0` because zero means something ([guide](https://github.com/google/styleguide/blob/gh-pages/jsoncguide.md)).
   - Verify: no `bool`/integer field is `Option` with `skip_serializing_if`.
   - **D**: static parse for `Option<bool>`/`Option<u*>` with `skip_serializing_if`; flag each for ledger or justification.

6. **Rule:** A query, search or filter with no matches exits 0 with `"items": []`. A command given a positional that names one entity, where the entity does not exist, exits non-zero with a not-found error document. A multi-positional batch returns one row per input with a closed `status`.
   - Rationale: Kubernetes list vs get; measured `ocx index list nonesuch/x` returns rc 0 and `tags: []`, stderr-only warning.
   - Verify: run the command with a deliberately absent name and capture stdout, stderr and rc.
   - **D** (behavioral probe): run `cmd nonesuch/x`; fail when rc is 0 and stdout contains the name with an empty array value. **J** for non-obvious cases: "does the caller name the thing, or describe a set?"

7. **Rule:** Every command with `--limit`, `--offset` or a cursor emits `truncated` (boolean, always present) as a sibling of `items`. `total` is present only if exact.
   - Rationale: without it a clipped list reads as the whole truth.
   - Verify: run with `--limit 1` on a fixture of 2 items; assert `truncated == true`; run with a limit above the size; assert `false`.
   - **D** (JSON sample validation).

8. **Rule:** Cursor pagination returns an opaque string `next` that is absent on the last page; never `""`, never `null`. Consumers terminate on absence of `next`, never on an empty `items`.
   - Rationale: three spellings of "end" exist across [AIP-158](https://google.aip.dev/158) (`""`), [Azure](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md) (absent) and JSON:API (absent or `null`); a family needs exactly one; pages may be empty before the end.
   - Verify: walk a 3-page fixture; the last document has no `next` key; an intermediate empty page (if producible) still has `next`.
   - **D**: pagination walk test; schema lint: `next` type is `string` with `minLength: 1`, not in `required`.

9. **Rule:** Every command that accepts `--dry-run` emits the real-run schema plus a root-level `dry_run` boolean that is always present (`false` on a real run). Item verbs do not change between dry and real runs.
   - Rationale: [Kubernetes](https://kubernetes.io/docs/reference/using-api/api-concepts/) dry-run bodies are "as close as possible" to real ones; measured `ocx clean --dry-run` on empty state is byte-identical to `clean`.
   - Verify: run with and without `--dry-run` on an empty and a non-empty fixture; assert both have `dry_run` at root, values differ, and key sets are equal.
   - **D** (JSON sample diff): `keys(real) == keys(dry)`, `real["dry_run"] is False`, `dry["dry_run"] is True`; schema lint: no `dry_run` property on item definitions when the root has one.

10. **Rule:** A check script's `--format json` output is `{"schema_version":1,"findings":[...]}`; each finding has `path`, `rule`, `severity` (`must|should`), `message`, and `line` (integer >= 1, omitted when unknown). No bare array, no `page`/`file`/`where` location keys.
    - Rationale: catalog today has four location keys for one concept and 9 of 13 bare arrays; one aggregator should read all.
    - Verify: run each script with `--format json` on its failing fixture; validate against one shared JSON Schema.
    - **D** (JSON sample validation + schema lint over a vendored `finding.schema.json`). Algorithm: for each `skills/*/checks/*.py` containing `--format`, run on `fixtures/fail*`; `jsonschema.validate`; fail on unknown location key. A grep for `json.dumps(\[` / `json.dump(\[` at the emit site is the cheap precheck.

11. **Rule:** Findings are sorted by `(path, line, rule, message)` in code-point order, `line` absent first, before emission; a clean run emits `"findings": []` and exits 0.
    - Rationale: checks run in parallel or over a filesystem walk; unsorted output makes a golden and a reviewer's diff flap ([SARIF F.3](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html)).
    - Verify: run on a fixture with at least two files and two rules; assert `findings == sorted(findings, key=...)`.
    - **D** (JSON sample check).

12. **Rule:** A single JSON document is written 2-space indented, UTF-8, with exactly one trailing `\n`, and the same bytes whether stdout is a TTY or a pipe.
    - Rationale: byte stability across callers; fleet CLIs already do it.
    - Verify: capture stdout; assert `out.endswith(b"}\n") and not out.endswith(b"\n\n")`; second line starts with two spaces; compare `script -qec` TTY capture (colour stripped) to piped capture.
    - **D** (byte probe). Colour is the only permitted TTY difference and only when colour is enabled by the caller's decision order.

13. **Rule:** Fixed keys are emitted in declaration order with `schema_version` first; dynamic-key maps are emitted sorted; arrays that are sets are sorted; arrays of records declare their sort key in the schema description.
    - Rationale: [RFC 7493](https://datatracker.ietf.org/doc/html/rfc7493) gives order no meaning, so a family must give it a rule; hash-ordered maps are the main source of flapping bytes.
    - Verify: static parse for `HashMap`/`set` on serialized types (Rust) or `set`/unsorted `dict` from iteration over a filesystem in emitting code (Python); plus rule 14.
    - **D** (static source parse). Algorithm: list serializable structs; flag any field typed `HashMap`/`HashSet`/Python `set` unless the serializer is sorted by a test; flag `os.listdir`/`glob`/`Path.iterdir` results flowing to output without `sorted(`.

14. **Rule (rerun check):** Running a read-only JSON command twice in the same environment gives byte-identical stdout; running it again from a different cwd, with `TZ`, `LC_ALL` and `PYTHONHASHSEED` changed, gives the same bytes unless the document declares the dependency.
    - Rationale: [SARIF Appendix F](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) on rerunnable, cacheable output; measured 17/17 pass the simple half, the environment half is untested, and `ocx about` shows a legitimate dependency.
    - Verify: the three-line shell probe in section 10.
    - **D** (`cmp` of two or three runs).

15. **Rule:** A document contains no absolute filesystem path, no process id, no wall-clock time and no random identifier unless the field is documented as volatile and exempt from rule 14; check scripts use repo-relative paths only.
    - Rationale: [SARIF F.2/F.4](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) list these as the determinism killers; absolute paths differ per machine.
    - Verify: run the command in two different temp directories; grep stdout for the temp directory prefix and for `^/` path values.
    - **D** (grep). Algorithm: `cmd | jq -r '..|strings' | grep -E '^(/|[A-Za-z]:\\)'` must be empty for check scripts; for tools that report project paths, the field is on a ledger (ocx `status.project` is an absolute path today).

16. **Rule:** Each command's output mode is declared in machine-readable help as one of `report | empty | passthrough | stream`; only `report` and `stream` promise JSON, `passthrough` promises the child's bytes.
    - Rationale: measured: `ocx exec --format json` prints the child's stdout raw; an agent that pipes it to `jq` fails.
    - Verify: the help JSON (or the command registry) has an `output` field for every leaf; a `passthrough` command's docs state that `--format json` affects only failures before spawn.
    - **D** (`--help` walk or schema lint on the CLI description); **J** for unclassified third-party CLIs: "does stdout contain bytes this tool did not author?"

17. **Rule:** JSON Lines replaces a single document only when output is unbounded, the process is long-running, or records are useful before completion. Otherwise emit one document.
    - Rationale: streaming costs a terminal-record protocol; a bounded 12-row result gains nothing.
    - Verify: reviewer reads the command's stated result bound and runtime.
    - **J**. Heuristic "what if the process is killed at record N?": if a consumer has acted on the first N records and must know whether N was all, you need a stream with an end record; if the consumer needs all rows before acting, you need one document. Question answered: "can a consumer do something useful with half the output?"

18. **Rule:** A JSON Lines stream starts with a record carrying `schema_version` and ends with a record `{"type":"end","ok":<bool>}`; every record is one compact line with a `type` discriminator and ends in `\n`. A stream without the `end` record is treated as failed by consumers and by the check.
    - Rationale: no JSON Lines spec defines end-of-stream ([RFC 7464 2.3](https://www.rfc-editor.org/rfc/rfc7464)); cargo's `build-finished` and Terraform's `version` first message are the working precedents.
    - Verify: run the streaming command; split stdout on `\n`; each line `json.loads`; first has `schema_version`; last has `type == "end"`; no blank lines; output ends with `\n`.
    - **D** (stream parse). Additionally kill the process mid-run (`timeout 1`) and assert the consumer reports "truncated".

19. **Rule:** The record discriminator is `type`; unknown `type` values are ignored by consumers; unknown object members are ignored ([RFC 7493 4.2](https://datatracker.ietf.org/doc/html/rfc7493), [Terraform](https://developer.hashicorp.com/terraform/internals/machine-readable-ui)).
    - Rationale: ocx uses `type` on 15 unions, grim `action`/`event`/`kind`; cargo `reason`. One name per family.
    - Verify: grep emitted records for the discriminator key.
    - **D** (schema lint on `oneOf` tagged unions: discriminator property named `type`; grep for `"event"`, `"reason"`, `"action"` as record discriminators).

20. **Rule:** Diagnostics and progress go to stderr; the JSON document or stream goes to stdout; a `--format json` run never interleaves non-JSON text on stdout (except `passthrough`).
    - Rationale: cargo notes `cargo run` mixes program output into the stream; agents capture stdout.
    - Verify: run with `2>/dev/null`; every line of stdout parses (stream) or the whole parses (document).
    - **D** (JSON sample validation); already partly covered by the language rule sets, restated here for the document case.

21. **Rule:** `command` appears on a success document only inside JSON Lines records or when a tool merges several documents into one log; single success documents omit it.
    - Rationale: 0 of 62 ocx roots carry it; the caller knows the command; it only costs tokens.
    - Verify: schema lint.
    - **D** (schema lint: no `command` property on a `report` root, allowed on `stream` records).

22. **Rule:** A `warnings` array is present (possibly `[]`) on every document of a command that can return partial results, with objects `{code, message}`; it is absent on commands that cannot degrade; no warning text exists only on stderr when `--format json` is set.
    - Rationale: `ocx index list` warns on stderr only; agents often discard stderr.
    - Verify: run a degrading scenario (one source down); stdout must carry it.
    - **J**: "can this command succeed with part of the data missing?" If yes, `warnings`. **D** half: the stderr-only check, by running the probe with `2>/dev/null` and asserting a degraded scenario still shows in stdout.

## AI-agent angle

What an LLM gets wrong when **designing**:

| Mistake | Why | Smallest mechanical check |
|---|---|---|
| Emits a bare array from a script (9 of 13 catalog scripts did) | Shortest code, `json.dumps(findings)` | grep emit site for `json.dumps(\[`/`json.dumps(findings`; or `type(json.loads(out)) is list` on the fixture |
| Per-item `dry_run`, `"would_*"` verbs | Mirrors the CLI help text, not a shared shape | diff key sets of dry and real runs; assert root `dry_run` |
| `null` for "none" in a tool whose policy is omit (or the reverse) | Copies from another tool in context | scan stdout for `null`; compare against the tool's declared policy |
| Returns an empty-looking success for a missing name (`tags: []`) | "Graceful" instinct | run with an absent name; rc 0 plus empty array fails |
| Unsorted output from `glob`, `set`, `HashMap` | Never thinks about the second run | run twice with `PYTHONHASHSEED=random`; `cmp` |
| Adds a timestamp, pid or absolute path "for debugging" | Debug habit | grep `^/` strings and ISO timestamps in stdout, rerun check |
| `print(json.dumps(doc, indent=2))` plus manual `\n`, or no newline | Inconsistent endings | `tail -c2 | xxd` equals `}\n` |
| Streams a small result as JSON Lines, no end record | Tutorial pattern | parse last line for `type == "end"` |
| Invents `has_more`, `next_page`, `nextToken` and `next_cursor` | No family vocabulary in context | grep emitted keys against the allowed set `{items, truncated, next, total}` |

What an LLM gets wrong when **calling**:

| Mistake | Smallest mechanical check |
|---|---|
| Pipes a `passthrough` command (`ocx exec`) into `jq` | read the output mode from help before piping; reject `passthrough` leaves in the "JSON-callable" list |
| Treats `items: []` as "does not exist" or the reverse | check rc and the error document before reading `items` |
| Loops until `items` is empty instead of until `next` is absent | pagination walk test with an empty intermediate page |
| Assumes `command` or `schema_version` exists on every tool (grim has no `schema_version`) | `jq -e 'has("schema_version")'` guarded by the tool's declared policy |
| Assumes a missing key is `null` and a `null` key is absent | read the tool's null policy from its contract; `jq '.x // empty'` hides the difference |
| Reads a stream without waiting for the `end` record, or without handling its absence | consumer requires `type == "end"` before success |
| Copies a flag/shape from cargo (`reason`) or Terraform (`@message`) into ocx/grim | key-name allowlist check |

## Contested / evolving

- **Null vs omit.** Azure and Google lean omit; grim chose always-`null` for a fixed key set; SARIF and JSON:API give `[]`/`null` distinct meanings in specific places. Trend as of 2026-12: omit for new HTTP/JSON APIs, plus typed schemas that mark optional vs nullable separately (JSON Schema 2020-12). Unresolved for CLIs: both fleet tools are self-consistent. Depends on whether consumers are generated from a schema (omit works) or pattern-match on a fixed key set (null helps).
- **Pretty vs compact.** Fleet is pretty; token-conscious agent tooling prefers compact. No source in this set endorses either for CLI documents; Terraform and cargo use compact only because they stream. Decision here is pretty for single documents (byte determinism, golden diffs), revisit if token cost dominates; a compact switch must not be TTY-dependent.
- **End-of-page signal.** `""` (Google, Kubernetes), absent (Azure, JSON:API), `null` (JSON:API allows). Not converging; a family picks one.
- **`items` vs `value` vs `data`.** `items` is the CLI and Kubernetes majority; Azure keeps `value` for OData; JSON:API `data`. Not expected to converge.
- **JSON Lines vs NDJSON vs json-seq.** jsonlines.org and the 2014 NDJSON spec are near-identical in practice (media types differ: `application/jsonl` unstandardized vs `application/x-ndjson`); RFC 7464 is the only standardized one and is rarely used by CLIs. The `ndjson.org` domain serving spam on 2026-12-11 is a reason to cite GitHub. Trend: JSON Lines for CLIs.
- **Terminal record.** cargo and Terraform have one in effect; grim `--progress json` has `finish` per task but no stream-level end and is "experimental through 1.0". There is no standard; the `type:"end"` rule here is a family convention.
- **SARIF as the finding format.** SARIF 2.1.0 is the interchange standard for static-analysis results and has a full determinism appendix; it is heavier than the 5-field record in section 8. Trend: emit the light record by default and offer `--format sarif` only where a platform (code scanning upload) needs it. Verify the current SARIF version before relying on 2.1.0 as latest; this research read 2.1.0 only.
- **Google JSON Style Guide era.** The `data`/`apiVersion` wrapper is a 2010s convention; AIP-158 (current Google guidance) uses flat resource lists with `next_page_token`. Treat the wrapper as historical; keep its naming advice.
- **Version in the document.** ocx pins `schema_version` per root; Terraform uses a `ui` semver in the first record; grim relies on additive-only plus the tool version. Stronger compatibility checking favors the explicit integer; the cost is a policy for when to bump.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://datatracker.ietf.org/doc/html/rfc7493 | I-JSON profile (RFC 7493): top-level texts, duplicate names, order, must-ignore | 2015 | Only IETF text on member order and unknown-member handling for protocol JSON |
| https://www.rfc-editor.org/rfc/rfc8785 | JSON Canonicalization Scheme (RFC 8785) | 2020 | Recursive key sort, arrays untouched: the canonical-bytes reference |
| https://www.rfc-editor.org/rfc/rfc7464 | JSON text sequences (`application/json-seq`) | 2015 | Truncation detection and why streams lack an end marker |
| https://jsonlines.org/ | JSON Lines format | living, undated | Line terminator, UTF-8, no BOM, blank-line rule |
| https://github.com/ndjson/ndjson-spec | NDJSON spec 1.0.0 | 2014 (v1.0.0) | MUST NOT contain newlines; parser error behaviour; media type |
| https://github.com/google/styleguide/blob/gh-pages/jsoncguide.md | Google JSON Style Guide | 2010s, not maintained | `items`, plural arrays, "consider removing empty or null", reserved names; old `data` wrapper is historical |
| https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md | Azure REST API guidelines | current vNext branch | `value`, `nextLink` absent on last page, omit nulls, paging cannot be added later |
| https://google.aip.dev/158 | AIP-158 pagination | current | Empty token as sole end signal, empty pages before the end, opaque tokens |
| https://kubernetes.io/docs/reference/using-api/api-concepts/ | Kubernetes API concepts | current docs (fetched 2026-12-11) | `PodList`/`items`, `continue`, `remainingItemCount`, dry-run "as close as possible" |
| https://jsonapi.org/format/ | JSON:API 1.x format | current | `data` array even when empty, `null` only for singular, link omission or `null` |
| https://doc.rust-lang.org/cargo/reference/external-tools.html | cargo external tools: `--message-format=json` | current | `reason` discriminator, `build-finished.success`, passthrough limits, `{`-prefix workaround |
| https://developer.hashicorp.com/terraform/internals/machine-readable-ui | Terraform machine-readable UI | current | Version-first stream, must-ignore unknown keys, major bump rejection, `type` records |
| https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html | SARIF 2.1.0 (OASIS) incl. Appendix F "Producing deterministic SARIF log files" | 2020 | `results` empty array vs `null` semantics; the determinism checklist |
| https://raw.githubusercontent.com/koalaman/shellcheck/master/shellcheck.1.md | ShellCheck manual: `json` vs `json1` | current | Worked example of migrating from a bare array to a wrapped object |
| https://eslint.org/docs/latest/use/formatters/ | ESLint formatters: json | current | Array-of-files root, numeric severity, `ruleId`, absolute `filePath` |
| https://docs.astral.sh/ruff/settings/#output-format | Ruff output formats | current | Only the list of formats was read (shape not read); noted, not relied on |
| https://docs.rs/serde_json/latest/serde_json/map/index.html | serde_json `Map` | current docs | `BTreeMap` default, `preserve_order` swaps to `IndexMap` |

Local evidence (read or measured 2026-12-11): `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-output-contracts.md`; `/home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/tests/golden/reports.json` and `cli.json`; `/home/mherwig/dev/ocx-sh/ocx/crates/ocx_cli/src/api/data/clean.rs`, `package_copy.rs`; `/home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/json-interface.md`; `/home/mherwig/dev/ocx-sh/grimoire-lore/skills/*/checks/*.py`; installed `ocx` 0.6.8 and `grim` 0.16.0 (live runs in a scratch project).
