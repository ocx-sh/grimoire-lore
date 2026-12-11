---
title: Family error envelope reconciliation (ocx, grim, catalog)
topic: Null policy, envelopes and determinism - what a success, error and empty document look like across a tool family
agent: research subagent (clijson program, error-envelope commission)
model: sonnet
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers: one error document for the tool family (field names, class-slug case, which flags exist and whether false is sent, exit vs exit_code, required fields), the RFC 9457 mapping for HTTP surfaces, migration for ocx and grim, and exact edits to UX-AGENT-09, CLI-04, SW-CLI-29, CS-JSON-19 and the UX-AGENT-08 gap.
  Not covered: success/empty-result document shape, null-versus-absent for report fields, byte determinism of reports (other commissions), the exit-code table itself (EXIT-01 to 11 stay as pinned), MCP error shapes.
  Measured 2026-12-11 with ocx (installed build, no --version flag) and grim 0.16.0 on this machine; fleet counts come from clijson-audit/json-output-contracts.md.
---

# Family error envelope reconciliation

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. The catalog contradicts itself in three places
   2. What the two live documents really are
   3. Measured: the catalog's own checker fails both tools
   4. What the primary specs say
   5. Decision: the family envelope
   6. Presence rules: why `retryable` is always sent and `hint` is not
   7. RFC 9457 mapping for HTTP surfaces
   8. Parse errors and report-then-fail
   9. Migration: ocx
   10. Migration: grim
   11. Exact catalog edits
   12. UX-AGENT-08
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Adopt the ocx top-level shape as the family envelope: `{schema_version, command, exit_code, error{kind, detail?, message, context, retryable, ...}}`. It is the only one with a schema, a 78-entry break ledger and two SDK bindings (Swift SW-CLI-29, C# CS-JSON-19).
- Class key is `kind`, snake_case. `code` is dropped as the class key because Azure, Stripe and OCI use `code` for the fine-grained identifier, which here is `detail`.
- Class values are snake_case (`temp_fail`, `not_found`). Kebab (`temp-fail`, grim today) fails the catalog's own checker regex `[a-z][a-z0-9_]*`.
- `retryable` is a required boolean on every error document, `false` included. Measured: ocx sends none, grim sends it only as `true`. Both fail UX-AGENT-09 today.
- Presence rule: booleans and `context` are always sent; optional strings and numbers (`hint`, `retry_after_seconds`) are omitted when there is no value; null is never sent.
- `forceable` is a tool-optional extension under an always-or-never rule: if a tool's schema declares it, every error document of that tool carries it, `false` included.
- `exit_code` lives at the top level only. `error.exit` (grim) is a deprecated alias for one minor release, then removed. `exit_code` must equal the process exit.
- `schema_version` and `command` are required on every error document. grim has neither today.
- `detail` is a snake_case slug, never prose. This collides with RFC 9457 `detail` (prose, consumers SHOULD NOT parse). Keep the name for ocx (581 slugs, ledger); map in the HTTP projection.
- `kind` is a function of the exit code (exit determines kind), so one exit never yields two kinds across binaries. Today ocx exit 81 renders `permission_denied`; grim renders `offline-blocked`; the catalog table calls 81 `policy`. One ledger decision is needed.
- Clap parse errors must render the JSON error document in every binary: `kind: usage_error`, exit 64, `detail` from the clap `ErrorKind`. grim prints plain usage on stderr and nothing on stdout.
- ocx leaks a clap artifact: `command: "external"` for an unknown subcommand. `command` must be the resolved subcommand path, empty string if none.
- Report-then-fail (ocx 18 leaves, grim 3 commands) is one document: a report with no top-level `error` key. The discriminator is the `error` key, and no report root may define a member named `error`.
- UX-AGENT-08 stays retired. Add a tombstone row so `grep UX-AGENT-08` finds the reason; give the new report-then-fail rule the next free ID, UX-AGENT-27.
- HTTP surfaces serve RFC 9457 `application/problem+json`: `type` = `<base>/errors/<detail or kind>`, `title` from `kind`, `status` from a fixed kind table, RFC `detail` = our `message`, extensions `kind`, `detail_slug`, `retryable`, `context` (finding 7). Clients ignore unknown members.
- The context keys of a `(kind, detail)` pair never disappear once shipped (AIP-193 metadata rule); this stops the "lost argument name in `context: {}`" failure.

## Findings

### 1. The catalog contradicts itself in three places

1. **Presence of `retryable`.** UX-AGENT-09(c) says `retryable` "sent as `false` too" and the rationale "Rust CLI-04 requires `retryable`" (skills/ux-agent-interfaces/references/machine-output.md line 78). The Documented Gaps say "Rust CLI-04 requires the field, and every binary sends it, `false` too" (line ~191). Measured: grim sends it only when `true` (`error_document` in grim `src/main.rs`: "never a bare `false`, so a consumer's presence check alone answers the question"), ocx never. The rule documents a fleet that does not exist.
2. **Field spelling.** UX-AGENT-09 says "Spelling (`code` or `kind`, `exit` or `exit_code`) follows the language set's pinned envelope" and the Documented Gaps bless "two shipped spellings". CLI-04 pins `error.code`/`error.exit`; SW-CLI-29 pins top-level `exit_code` plus `error.kind`; CS-JSON-19 requires `schema_version, command, exit_code, error` and `kind, message, context` as required members. A caller that copies a field from one skill to another gets it wrong; the Python/Go/TS sets pin nothing. The checker `check_error_doc` accepts both spellings (`err.get("code", err.get("kind"))`), so no tool ever notices drift.
3. **Vocabulary.** UX-AGENT-09(a) requires a closed class vocabulary covering `invalid_input, not_found, unauthorized, conflict, rate_limited, timeout, unavailable, policy, internal`. Neither fleet vocabulary is that list: ocx has `usage_error config_error data_error auth_error permission_denied not_found unavailable temp_fail unsupported io_error internal` (11), grim has 11 kebab exit slugs. Both are exit-code categories, not agent classes. The rule's class column and the shipped tools cannot both be right.

Also: CLI-04 says "Adding `schema_version` ... is additive". That holds for grim, but CLI-04's snapshot test `jq -e '(.schema_version|type=="number") and (.error.retryable|type=="boolean")'` is a test no fleet binary passes.

### 2. What the two live documents really are

Live, 2026-12-11 (ocx `--offline --format json bogus`, grim `--offline --format json describe nope/x:1`):

```json
{"schema_version":1,"command":"external","exit_code":64,
 "error":{"kind":"usage_error","detail":"usage","message":"unknown subcommand 'bogus'; ...","context":{}}}
```
```json
{"error":{"code":"offline-blocked","exit":81,"message":"ghcr.io/grimoire-rs/nope/x:1: offline mode blocked a required network operation"}}
```

| Axis | ocx | grim | Family choice |
|---|---|---|---|
| Top-level | `schema_version, command, exit_code, error` | `error` only | ocx |
| Class key | `kind` (11 snake values) | `code` (11 kebab values) | `kind`, snake |
| Fine slug | `detail`, 581 open slugs | `reason`, 12 documented, optional | `detail` |
| Exit | top-level `exit_code` | `error.exit` | top-level `exit_code` |
| `retryable` | none (derived from `kind`; `error_document.rs:364`) | `true` only | required boolean |
| `forceable` | none | `true` only | optional extension, always-or-never |
| `hint` | none | optional string | optional string, omitted when none |
| `context` | always present, often `{}` | none | always present object |
| Clap parse error | JSON | plain stderr, stdout empty | JSON |
| Schema | `errors.json` golden, `required: [schema_version, command, exit_code, error]` | none | schema per tool |

Facts from the audit (clijson-audit/json-output-contracts.md): ocx errors.json types `schema_version` as `integer, uint32, minimum 0` while reports pin `const` (drift); 13 golden schemas, 78 acknowledged breaks in `contract/ledger.toml`; grim documents the error shape in `json-interface.md` only, 82 `from_slice/from_str` unit hits, no schema.

Grim slug set (src/cli/exit_code.rs `slug()`): `success failure usage data unavailable io temp-fail no-permission config not-found auth offline-blocked`; a unit test locks them as "a 1.0 contract". grim is 0.16.0, so the lock has not yet bound a stable release: this is the cheapest moment to change case.

### 3. Measured: the catalog's own checker fails both tools

`python3 -I skills/ux-agent-interfaces/checks/json_output_check.py --not-found 'describe nope/x:1' --usage bogus -- grim --offline`:

```
UX-AGENT-04 MUST: [not_found] no integer `schema_version`
UX-AGENT-09 MUST: [not_found] error class (`code` or `kind`) is not a lower-case slug
UX-AGENT-09 MUST: [not_found] `retryable` is absent (send it as false too)
UX-AGENT-03 MUST: [usage] stdout ... is not exactly one JSON object
```

Same run for ocx reports `retryable is absent` for both cases. So the checker already enforces the strict reading of UX-AGENT-09 and both fleet CLIs fail it; the contradiction is only in prose (CLI-04 snake-case-only claim vs grim's kebab code). The `--rust-cli04` flag is documented "accepted and ignored", so it is dead surface: remove it from the doc string after the merge or keep as no-op alias.

### 4. What the primary specs say

- **RFC 9457** (July 2023, obsoletes RFC 7807): members `type` (URI reference, default `about:blank`), `title` (same for every occurrence of a type), `status` ("only advisory"; generator must still send the same HTTP status), `detail` (occurrence-specific prose; "Consumers SHOULD NOT parse the detail member"), `instance` (occurrence URI, may be opaque). Extension members are allowed and "Clients ... MUST ignore any such extensions that they don't recognize" ([RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html)). Takeaway: the class identifier machine consumers branch on is `type`, not `detail`.
- **AIP-193** (Google): every error carries `ErrorInfo` with `reason` UPPER_SNAKE_CASE (at most 63 chars) and `domain`; the pair identifies the error. Metadata keys are lowerCamelCase, and "Once a key has appeared for a (reason, domain) pair, it must keep appearing, though its value may be empty. New keys may be added." Request-specific values belong in metadata, not in the message ([AIP-193](https://google.aip.dev/193)). Takeaway: stable context keys per fine slug.
- **AIP-194**: retry is decided by status code (only `UNAVAILABLE` is generally retryable) and by whether "repeated runs would not cause unintended state changes"; there is no `retryable` flag ([AIP-194](https://google.aip.dev/194)). Takeaway: a flag is our addition for agents that will not read a table; the flag must be derived from one source of truth per `(kind, detail)`.
- **Azure REST guidelines**: `{"error":{"code","message","target?","details?","innererror?"}}`; the top-level `code` equals the `x-ms-error-code` header, codes are contract and "cannot change in the future"; `target`, `details`, `innererror` are not contract ([Azure guidelines](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md)). Takeaway: separate the frozen class/slug from best-effort fields.
- **JSON:API errors**: `errors` array, members `id, links, status (string), code, title, detail, source, meta`; `data` and `errors` MUST NOT coexist ([JSON:API](https://jsonapi.org/format/#errors)). Takeaway: exclusivity of success and error content is a spec-level rule, the origin of the report-then-fail guard.
- **JSON-RPC 2.0**: exactly one of `result` or `error` per response; `error{code:int, message, data?}` ([JSON-RPC](https://www.jsonrpc.org/specification#error_object)).
- **Stripe**: `type` (4-value closed enum), `code` (string, nullable), `message`, `param`, `doc_url`, all nullable ([Stripe errors](https://docs.stripe.com/api/errors)). Counter-example to our rule: nullable-everything forces consumers to test both absent and null; the family forbids null.
- **OCI Distribution Spec**: `{"errors":[{"code":"UPPER_SNAKE","message","detail"}]}`; `detail` is arbitrary JSON; 429 SHOULD carry `Retry-After` ([OCI distribution-spec](https://github.com/opencontainers/distribution-spec/blob/main/spec.md)). Both fleet CLIs sit on registry traffic, so their `upstream_code` field (UX-AGENT-14) carries these uppercase values verbatim while our own slugs are lowercase.
- **sysexits(3)** defines 64 EX_USAGE, 65 EX_DATAERR, 69 EX_UNAVAILABLE, 70 EX_SOFTWARE, 74 EX_IOERR, 75 EX_TEMPFAIL ("should be retried later"), 77 EX_NOPERM, 78 EX_CONFIG and calls the interface deprecated and not portable ([sysexits](https://man.freebsd.org/cgi/man.cgi?query=sysexits&sektion=3)). 79 to 81 are the catalog's own extension (EXIT-xx), not sysexits.
- **clap** (`ErrorKind`, `#[non_exhaustive]`): `InvalidValue, UnknownArgument, InvalidSubcommand, MissingRequiredArgument, MissingSubcommand, ArgumentConflict, TooManyValues, TooFewValues, WrongNumberOfValues, ValueValidation, NoEquals, InvalidUtf8, Io, Format` are errors; `DisplayHelp` and `DisplayVersion` "are not true errors" and print to stdout ([clap ErrorKind](https://docs.rs/clap/latest/clap/error/enum.ErrorKind.html)). Mapping needs a wildcard arm.

### 5. Decision: the family envelope

Correct:

```json
{"schema_version":1,"command":"package info","exit_code":79,
 "error":{"kind":"not_found","detail":"package_not_found","message":"package ocx.sh/x:1 not found in registry ocx.sh",
          "retryable":false,"context":{"package":"ocx.sh/x:1","registry":"ocx.sh"}}}
```
```json
{"schema_version":1,"command":"fetch","exit_code":75,
 "error":{"kind":"temp_fail","detail":"rate_limited","message":"registry example.com answered 429 for fetch a/b:1",
          "retryable":true,"retry_after_seconds":30,"hint":"Wait 30 seconds, then rerun the same command.",
          "context":{"registry":"example.com","upstream_code":"TOOMANYREQUESTS"}}}
```

Incorrect (each fails a rule below):

```json
{"error":{"code":"offline-blocked","exit":81,"message":"..."}}                       // N1,N2,N3,N4,N5
{"schema_version":1,"command":"x","exit_code":75,"error":{"kind":"temp_fail","message":"..","context":{}}}  // N6 (no retryable)
{"schema_version":1,"command":"x","exit_code":75,"error":{"kind":"temp_fail","message":"..","retryable":true,"hint":null,"context":{}}}  // N9 (null)
{"error":"request failed"}                                                           // not an object
```

Field set:

| Field | Where | Required | Type | Rule |
|---|---|---|---|---|
| `schema_version` | top | yes | integer, `const` in schema | same as reports; not `uint32 min 0` |
| `command` | top | yes | string | resolved subcommand path, space-joined, `""` if none resolved |
| `exit_code` | top | yes | integer | equals the process exit |
| `error.kind` | error | yes | string enum, snake_case | closed, append-only, function of `exit_code` |
| `error.detail` | error | no | string, snake_case slug | open set, additive; present for every error a tool can classify finer |
| `error.message` | error | yes | non-empty string | names the offending input; no raw upstream body |
| `error.context` | error | yes | object, string values | `{}` allowed; keys stable per `(kind, detail)` |
| `error.retryable` | error | yes | boolean | `false` sent too |
| `error.forceable` | error | tool-optional | boolean | always-or-never per tool |
| `error.hint` | error | no | string | omitted when no safe next step |
| `error.retry_after_seconds` | error | no | non-negative number | omitted unless upstream stated one |

Why top-level `exit_code` and not `error.exit`: a document of a failed run answers "what exit" at the same level as "which command"; the exit is a property of the run, not of the error object, and it also exists on report-then-fail outputs where there is no error object. Why `kind` over `code`: in Azure, Stripe and OCI `code` is the fine identifier the caller matches on; here that is `detail`, and a coarse class named `code` makes the same word mean different things across tools an agent copies from.

### 6. Presence rules: why `retryable` is always sent and `hint` is not

Two different absences exist and must not share a spelling:

- Absent **because the question has a yes/no answer** (`retryable`, `forceable`): absence is indistinguishable from "this build never computed it" (the grim comment even states the design aim as "a consumer's presence check alone answers the question", which an agent that treats missing as false and one that treats missing as unknown read differently). Send the boolean.
- Absent **because there is no value** (`hint`, `retry_after_seconds`, `detail` for an unclassified error): omit the key. A value that is a string or number has an honest "none" in absence, and null adds a third state. ocx's own lint (27 rules, includes no null, per the audit) already forbids null.

`forceable` always-or-never: grim sends it for 2 reasons (`local_modified`, `untracked_destination`) and the containment refusal must be explicit `false` so an agent does not offer an override that cannot work (grim `src/error.rs` comment: "`--force` never bypasses containment").

`retryable` single source of truth: keyed on `(kind, detail)`, never on the exit code (grim documents `AuthError::Helper::Timeout` exits 75 with no reason; a caller keyed on exit would wrongly retry). In the family, `temp_fail` with `retryable: false` is legal and is meaningful (exit 75 with a retry that cannot help, e.g. a lock held by a stale process); this is why the rule "exit 75 implies true" in UX-AGENT-10 needs the word "unless the document says false".

### 7. RFC 9457 mapping for HTTP surfaces

Applies where a tool exposes HTTP (a registry proxy, indexbot, a website API), never to CLI stdout. Media type `application/problem+json`.

| RFC 9457 member | Source | Rule |
|---|---|---|
| `type` | `https://<tool-domain>/errors/<detail>` or `/<kind>` when `detail` absent | URI is the machine key; documented page per slug; not dereferenced by clients |
| `title` | fixed text per `kind` | must not vary per occurrence |
| `status` | table below | must equal the HTTP status actually sent |
| `detail` | `error.message` | prose; clients MUST NOT parse |
| `instance` | request id URI or omitted | opaque ok |
| extensions | `kind`, `detail_slug`, `retryable`, `retry_after_seconds`, `context` | unknown extensions ignored by clients per RFC |

Note the name inversion: family `detail` (slug) becomes extension `detail_slug` because RFC `detail` is prose. This rename exists only on the HTTP projection. `Retry-After` header carries the same value as `retry_after_seconds` (OCI 429 rule).

| `kind` | HTTP `status` |
|---|---|
| `usage_error` | 400 |
| `data_error` | 422 |
| `auth_error` | 401 |
| `permission_denied` | 403 |
| `not_found` | 404 |
| `unsupported` | 501 |
| `config_error`, `io_error`, `internal` | 500 |
| `unavailable` | 503 |
| `temp_fail` | 503, or 429 when `retry_after_seconds` is present |

The catalog's `conflict` and `rate_limited` classes have no `kind` in either fleet. Treat them as `detail` slugs (`conflict` under `data_error`, 409 on HTTP; `rate_limited` under `temp_fail`, 429). Do not add kinds without an EXIT-table decision.

### 8. Parse errors and report-then-fail

**Parse errors.** `Cli::command().try_get_matches()` already returns `clap::Error` in grim's `parse_cli`. Rule: if the format is JSON (pre-scan argv for `--format json`/`--json` and the env var, because a parse failure means the flag may not be parsed yet), map `ErrorKind::DisplayHelp`/`DisplayVersion` to exit 0 with normal output, every other kind to `usage_error`, `detail` = snake_case of the kind (`unknown_argument`, `missing_required_argument`, `invalid_value`, `argument_conflict`), exit 64, one document on stdout. ocx already does this; grim prints plain text (measured: `grim --offline --format json why x/y` rc 64, stdout empty). `command: "external"` in ocx output is the external-subcommand clap placeholder leaking: the unknown name is the offender, not a command.

**Report-then-fail.** A command may produce a full report and still exit non-zero (ocx 18 leaves, e.g. `self update --check` prints `status: skipped`, exit 75; grim 3 commands). Both fleets guard against two documents (ocx `reported` flag, `api.rs:165-170,187-189`). Family rule: the stdout is exactly one document; it is the error document iff it has a top-level `error` object; otherwise it is the report and the exit code is the only failure signal. C# CS-JSON-21 already codifies the classifier (error object plus numeric `exit_code`). Required additions: (1) the list of report-then-fail roots is a published, diffed table; (2) no report root may define a member named `error` (otherwise the discriminator breaks; CS schema-diff class `root-looks-like-error-document` guards this in C# only); (3) a report-then-fail report SHOULD carry its own `status` member so a caller needs not infer failure from the exit alone. This pattern is the same exclusivity as JSON:API (`data` and `errors` never together) and JSON-RPC (`result` xor `error`) and is the reason why the family rejects a combined `{report, error}` document.

### 9. Migration: ocx

ocx already conforms except for four deltas. All additive except 5.

1. Add `retryable` (required boolean) to `ErrorBody`, derived from `(kind, detail)`; `temp_fail` and `unavailable` default true except documented details. Additive; ledger entry `error-body-required` for SDK consumers (C# CS-JSON-19 lists the required set and must grow).
2. Pin `schema_version` as `const` in `errors.json` (currently `uint32, min 0`).
3. Fix `command` for external-subcommand parse errors: `""` instead of `"external"`.
4. Add optional `hint` and `retry_after_seconds` where known.
5. Decide exit 81 kind (see 10); if ocx renames, it is a ledger break. Prefer no ocx change: keep `permission_denied` for 81 and have grim follow.

No rename of `kind`, `detail`, `exit_code`, `context`; no change to the 581 slugs.

### 10. Migration: grim (0.16.0, pre-1.0)

Dual-emit for one minor (e.g. 0.17), then drop the legacy keys before 1.0 freezes the locked slug test.

```json
{"schema_version":1,"command":"describe","exit_code":81,
 "error":{"kind":"permission_denied","detail":"offline_blocked","message":"...","retryable":false,"forceable":false,"context":{},
          "code":"offline-blocked","exit":81}}
```

`code`, `exit`, `reason` are legacy for the dual-emit minor, then removed. Slug mapping:

| grim `code` (legacy) | family `kind` |
|---|---|
| `usage` | `usage_error` |
| `data` | `data_error` |
| `unavailable` | `unavailable` |
| `io` | `io_error` |
| `temp-fail` | `temp_fail` |
| `no-permission` | `permission_denied` |
| `config` | `config_error` |
| `not-found` | `not_found` |
| `auth` | `auth_error` |
| `offline-blocked` | `permission_denied` + `detail: offline_blocked` (matches ocx's 81 rendering; catalog calls 81 `policy`, see edit E5) |
| `failure` (exit 1) | `internal` (needs owner confirmation: ocx `internal` exit is separate) |

`reason` kebab values (12) become `detail` snake_case (`stale-lock` to `stale_lock`). The `settings`, `pieces`, `settings_changes` extras inside `error` (grim `attach_settings`) are valid extension members only if they are declared in the grim schema; undeclared keys must move into `context`. Also add: render clap errors as JSON (section 8) and add `grim schema --kind error` to publish the schema (audit: grim has no report or error schema).

### 11. Exact catalog edits

All edits propose text for the owning rows only; other rows untouched.

**E1. UX-AGENT-09 (machine-output.md line 78).** Replace the rule cell with:

> Every machine-mode error is one JSON document `{"schema_version": <int>, "command": <string>, "exit_code": <int>, "error": {...}}`. `exit_code` equals the process exit. `error` carries: (a) `kind`, a snake_case class from the tool's closed, documented, append-only list, where the exit code determines the kind; (b) `message`, non-empty, naming the offending input; (c) `retryable`, a boolean, sent as `false` too; (d) `context`, an object, `{}` allowed; and optionally (e) `detail`, a snake_case slug for the finer cause, (f) `hint`, (g) `retry_after_seconds`, sent only when they have a value. Never send `null`. A boolean extension such as `forceable` is sent on every error of a tool or on none.

Replace the rationale's last sentence "Rust CLI-04 requires `retryable`." with "Every language set pins this same envelope (CLI-04, SW-CLI-29, CS-JSON-19)." Replace the verification cell with: `json_output_check.py` on not-found and usage cases: top-level `schema_version`, `command`, `exit_code` equal to the process exit, `error.kind` matching `^[a-z][a-z0-9_]*$` and in `--classes`, boolean `retryable`, non-empty `message`, object `context`, no `null` anywhere. Delete the class vocabulary table's reliance on the nine agent-class names: re-key it by `kind` with columns `exit`, `default retryable`; keep `rate_limited`, `timeout`, `conflict` as example `detail` slugs. In Documented Gaps delete the bullets "The error envelope has two shipped spellings" and "`retryable` is authoritative, and the exit code is only a fallback" ... keep the second but drop its last sentence ("every binary sends it, `false` too") until the fleet does; replace the first with "The error envelope is single-spelling (D1 closed)."

**E2. CLI-04 (rust-quality-reference/cli-contract.md line 137).** Replace the envelope literal with:

> Structured errors use the family envelope on stdout: `{"schema_version": <int>, "command": <str>, "exit_code": <int>, "error": {"kind": <snake_case slug>, "message": …, "retryable": <bool>, "context": {…}, "detail"?, "hint"?, "retry_after_seconds"?}}`. `retryable` is required and sent as `false` too. Slugs are stable; changing one is breaking. A parse error from clap renders the same document with `kind: usage_error` and exit 64; `DisplayHelp` and `DisplayVersion` are not errors. A top-level `error` object is the discriminator, so no report root defines a member `error`.

Verification: `jq -e '(.schema_version|type=="number") and (.exit_code|type=="number") and (.error.kind|test("^[a-z][a-z0-9_]*$")) and (.error.retryable|type=="boolean") and (.error.context|type=="object")'` exits 0 per exit code snapshot. Add to the rationale: "grim (0.16.0) emitted `error.code`/`error.exit` kebab; see migration".

**E3. SW-CLI-29 (swift-quality-reference/cli-contract.md line 215).** Replace the literal with `{"schema_version":1,"command":"fail","exit_code":65,"error":{"kind":"data_error","message":"...","retryable":false,"context":{}}}` and change the tail "Follow the public `ocx` envelope, which also carries `detail` and `context` (default, the adopter may override)" to "This is the family envelope (UX-AGENT-09): `retryable` and `context` are required, `detail` optional, and the adopter may add extension members but not rename these." Keep SHOULD only if no tool has shipped; change to MUST once a Swift CLI is in the fleet.

**E4. CS-JSON-19 (csharp-quality-reference/json.md line 211).** Change "`required` set is exactly the schema's: ... `kind`, `message`, `context` on the body" to "... `kind`, `message`, `context`, `retryable` on the body", and add the sentence: "`Retryable` is `bool`, never `bool?`: a document without it fails the schema, so an old ocx binary needs a schema version check, not a nullable." Add one verification class `error-body-retryable-missing` to the schema-diff list. Consequence: the C# SDK hard-requires the ocx migration step 1; gate on `schema_version` and mark the member `required` only when the ocx baseline includes it, otherwise the SDK throws on every pre-migration error (this is the "naive model" CS-JSON-19 itself warns about).

**E5. EXIT/kind table note** (owner: UX-AGENT-10 and the exit table in machine-output.md line 26). The catalog calls 81 `policy`; ocx renders `permission_denied`. Decide once: write "exit 81 renders `kind: permission_denied`, `detail: offline_blocked`" in the table and drop the word `policy` from the class vocabulary, or add `policy` to every tool's kind enum. Recommended: the first (no ocx break).

**E6. UX-AGENT-10** needs one clause: "`retryable: true` pairs with exit 75, but exit 75 with `retryable: false` is allowed when the cause is stable (the document wins, per the Documented Gap)."

**E7. Checker `json_output_check.py`.** Replace `err.get("code", err.get("kind"))` with `err.get("kind")` and add the `--legacy-code` escape for one release; read exit only from `doc["exit_code"]`; require `command` string, `context` object; walk the document and flag any `None`. The `--rust-cli04` flag becomes a no-op alias printed as deprecated.

### 12. UX-AGENT-08

The numbering is `UX-AGENT-01..07, 09..` and the file text says "UX-AGENT-08 is retired and its number is not reused". The audit (config-inventory.md 3.5) still reports it as a gap because `grep -E '^\| *UX-AGENT-08'` finds nothing. Decision: keep it retired. Add the tombstone row `| UX-AGENT-08 | (retired, do not reuse) | | | |` before UX-AGENT-09; the check script and the audit grep then find the ID. The new report-then-fail/exclusivity rule takes UX-AGENT-27 (highest present is 26). Never renumber 09 to 08.

## Normative guidance candidates

N1. **Rule:** Every machine-mode error is one document with required `schema_version` (integer), `command` (string), `exit_code` (integer) and `error` (object). Rationale: one shape across tools lets an agent copy no field wrongly. Verify: run the not-found and usage cases, validate with the family schema. CHECK CLASS: deterministic. Probe: JSON sample validation. Algorithm: run `CLI --format json <not-found-args>`; parse stdout with `json.JSONDecoder().raw_decode`, assert one document and that `{schema_version, command, exit_code, error}` are the keys and types; repeat for a usage case.

N2. **Rule:** `exit_code` is a top-level integer equal to the process exit; no `error.exit` and no `exit` key (legacy alias allowed only during a declared dual-emit minor). Rationale: the exit is a property of the run; two names for it drift. Verify: compare to `$?`. CHECK CLASS: deterministic. Probe: JSON sample vs process exit. Algorithm: capture `rc` and stdout; assert `doc["exit_code"] == rc` and `"exit" not in doc["error"]` unless `--legacy-code`.

N3. **Rule:** The class key is `error.kind`, a snake_case slug matching `^[a-z][a-z0-9_]*$` from a closed, documented, append-only list; the exit code determines the kind and the same exit never yields two kinds across binaries. Rationale: kebab and snake mixing already splits the fleet (`temp-fail` vs `temp_fail`). Verify: regex, membership, cross-binary table diff. CHECK CLASS: deterministic. Probe: schema diff plus sample validation. Algorithm: extract `error.kind.enum` from each tool's error schema; assert regex on every value; build `{exit -> kind}` from the samples of all tools and assert it is a function.

N4. **Rule:** `error.retryable` is a required boolean on every error document and is sent as `false` too. Rationale: absence is indistinguishable from "not computed" (measured: ocx never sends it, grim only as `true`). Verify: schema requires it; sample check. CHECK CLASS: deterministic. Probe: static source parse plus sample. Algorithm: `grep -n "retryable" src/` must find no `if ... { error["retryable"] = ...}` guarded insert; or JSON schema `error.required` contains `retryable`; replay one sample per `(kind)` with `jq -e '.error.retryable|type=="boolean"'`.

N5. **Rule:** Optional strings and numbers (`hint`, `retry_after_seconds`, `detail`) are omitted when there is no value; `null` never appears anywhere in an error document. Rationale: null adds a third state next to absent and a value. Verify: recursive scan. CHECK CLASS: deterministic. Probe: JSON sample scan and schema lint. Algorithm: walk the parsed document, flag any `None`; in the schema, flag `"type": "null"`, `nullable: true` and `anyOf` containing null.

N6. **Rule:** A boolean extension (`forceable` or any tool-specific boolean) is declared in the schema and appears in every error document of that tool, or in none. Rationale: a flag present only on some errors forces presence-as-meaning reads. Verify: schema and a sample per `(kind, detail)`. CHECK CLASS: deterministic. Probe: schema diff. Algorithm: for each boolean property under `error.properties` that is not in the core set, assert it is in `error.required`.

N7. **Rule:** `error.context` is a required object with string values; for a given `(kind, detail)` pair each key that shipped keeps appearing in later versions, and a message never carries a value that is absent from `context`. Rationale: AIP-193's metadata rule; stops a missing-argument name lost in `{}`. Verify: schema diff against the baseline per slug; message check. CHECK CLASS: deterministic for the diff (probe: schema/baseline diff: key set of `context` per slug may only grow), judgment for the message half (reading heuristic: does every quoted value in `message` also exist in `context`?).

N8. **Rule:** Under `--format json`, a clap parse error renders the family document with `kind: usage_error`, `exit_code: 64`, `detail` the snake_case clap `ErrorKind`; `--help` and `--version` stay exit 0 on stdout; `command` is the resolved subcommand path or `""`, never a clap placeholder such as `external`. Rationale: the mistyped call is when the agent most needs the document. Verify: sample. CHECK CLASS: deterministic. Probe: binary walk. Algorithm: for every subcommand from `--help` walk, run with an unknown flag `--zz-no-such`; assert rc 64, stdout is one document with `kind == "usage_error"`, and `command != "external"`.

N9. **Rule:** Stdout on a non-zero exit is exactly one document: the error document (top-level `error` object) or a listed report-then-fail report; never both. No report root has a top-level member named `error`. The report-then-fail list is published and diffed. Rationale: exclusivity (JSON:API `data`/`errors`, JSON-RPC `result`/`error`); C# CS-JSON-21's classifier depends on it. Verify: schema root scan and sample. CHECK CLASS: deterministic. Probe: schema lint plus sample. Algorithm: for every report root in the schema, fail when `properties` contains `error`; for each listed report-then-fail command, assert stdout is one document with no `error` key and rc != 0; for each unlisted failing case assert the `error` key exists.

N10. **Rule:** `error.message` is non-empty prose that names the offending input and never echoes an upstream body, credential, stack trace or path-with-secrets. Rationale: UX-AGENT-14 and the lost argument name. Verify: sentinel grep (existing) and a required-argument probe. CHECK CLASS: deterministic. Probe: grep. Algorithm: run UX-AGENT-09's `contains($a)` jq probe and the UX-AGENT-14 sentinel grep.

N11. **Rule:** `error.detail` is a snake_case slug (never prose, never a sentence, no spaces); the set is open and additive; removing or renaming a shipped slug is a documented break. Rationale: a prose `detail` is what RFC 9457 defines and agents assume; here it is machine-keyed. Verify: regex and baseline diff. CHECK CLASS: deterministic. Probe: schema diff. Algorithm: every `detail` value in samples matches `^[a-z][a-z0-9_]*$`; the slug enum of the new schema is a superset of the baseline enum.

N12. **Rule:** On an HTTP surface the error body is RFC 9457 `application/problem+json`: `type` is a URI built from `detail` (or `kind`), `title` fixed per `kind`, `status` equal to the HTTP status sent and taken from the kind table, RFC `detail` is `message`, and family fields travel as extensions (`kind`, `detail_slug`, `retryable`, `context`). `Retry-After` is sent whenever `retry_after_seconds` is. Rationale: standard clients branch on `type`; the name inversion is intentional. Verify: HTTP sample. CHECK CLASS: deterministic. Probe: HTTP sample validation. Algorithm: replay one request per kind; assert `Content-Type` starts with `application/problem+json`, body `status` equals the response status, `type` parses as a URI, and `Retry-After` presence iff `retry_after_seconds`.

N13. **Rule:** Every tool in the family publishes an error schema and a golden sample per kind; a change to `kind`, `required`, or a type is checked by a baseline diff with an acknowledged ledger. Rationale: ocx has this (78 ledger entries); grim has none. Verify: schema command and diff. CHECK CLASS: deterministic. Probe: schema diff. Algorithm: `TOOL schema --kind error` exits 0; diff against the committed baseline; fail on removed enum value, new `required` member, or type change not in the ledger.

N14. **Rule:** `retryable` derives from one function keyed on `(kind, detail)`, not on the exit code, and a document with exit 75 and `retryable: false` is legal. Rationale: a lock or stale-state cause can exit 75 yet never succeed on rerun (grim comment; UX-AGENT-10 gap). Verify: unit test table. CHECK CLASS: judgment. Heuristic: "single source of truth". Question: is there exactly one place that computes `retryable` and does it read the detail rather than `exit`?

N15. **Rule:** Every error `kind` and `detail` a command can emit is reachable by a fixture, and every fixture round-trips through the schema. Rationale: 581 ocx slugs are only trustworthy if each is exercised. Verify: coverage count. CHECK CLASS: deterministic. Probe: static source parse and test list. Algorithm: extract slug literals from source; assert each appears in a captured or synthetic conformance sample.

N16. **Rule:** Naming collisions with outside vocabulary are documented: `detail` here is a slug; a skill or doc that says "problem details" says which. Rationale: agents trained on RFC 9457 parse `detail` as prose. Verify: read the tool's error docs. CHECK CLASS: judgment. Heuristic: "name-collision read". Question: would a reader who knows RFC 9457 or AIP-193 misread any member name in this document?

## AI-agent angle

**Designing**
- Copies the "standard" shape from training (RFC 9457 `type/title/status/detail`, or `{"error":"msg"}`) instead of the family's. Catch: N1 sample validation against the family schema.
- Invents `kind` values per command (`network_error`, `invalid_argument`) that are not a function of the exit code. Catch: N3 exit-to-kind function over all samples, plus enum membership.
- Writes `if retryable { insert }` (grim's code did exactly this by design). Catch: N4 grep for a guarded insert, plus required-in-schema.
- Mixes kebab and snake (grim code `temp-fail` next to field `retry_after_seconds`). Catch: N3 regex on every slug.
- Puts `null` for "unknown" (`"hint": null`, Stripe style). Catch: N5 recursive scan.
- Prints help text or a clap usage block on stdout under `--format json`. Catch: N8 unknown-flag walk.
- Embeds an upstream registry body in `message`. Catch: UX-AGENT-14 sentinel and `{"errors"` grep.

**Calling**
- Parses `error.message` to decide what to do. Catch: tests that mutate the message and assert the caller unchanged (UX-AGENT-05); grep for `message` regex in consumer code.
- Reads `detail` as prose (RFC habit) and shows or parses it. Catch: N16 doc note plus a consumer lint for `detail` used in a string-format call.
- Decides retry from exit 75 alone. Catch: consumer test with `exit_code: 75, retryable: false` expects no retry (N14).
- Treats a missing `retryable` as `false` (or as `true`). Catch: after migration, a document without it fails the schema; consumer rejects it as a contract error.
- Assumes non-zero exit means error document (C# naive case). Catch: CS-JSON-21 classification test on a report-then-fail sample.
- Copies the flag from another tool (`--json` vs `--format json`) or reads `error.code` on ocx. Catch: a consumer that reads only `error.kind` fails loudly on grim 0.16 until migrated.

## Contested / evolving

- **`kind`/`detail` versus `code`/`reason`.** Industry leaders split: Azure, Stripe, OCI use `code` as the fine id; AIP-193 uses `reason`; RFC 9457 uses a URI `type` and prose `detail`. No family choice avoids a collision. Chosen: cost-minimal (ocx wins). Trend as of 2026-12: RFC 9457 `type` URI is the standard for HTTP; CLI JSON has no standard.
- **`retryable` as a flag.** AIP-194 and RFC 9110 derive retry from the code; the flag is an agent-era addition with no spec. Practice as of 2026-12 is spreading it (UX-AGENT-09, grim, many agent tool results), but it is the catalog's own convention, not a standard.
- **Exit code in the document.** Many tools omit it. The family keeps it for agents that see only stdout; the process exit stays authoritative (CS-JSON-20).
- **Null in errors.** Stripe and Azure allow nullable members; ocx lint and this family forbid null. Both work; mixing in one family does not.
- **Report-then-fail as separate shapes versus one envelope with both `report` and `error`.** The family follows exclusivity (JSON:API, JSON-RPC); some CLIs (kubectl-style `Status` inside list) combine. Not resolved: needs a fleet owner decision if a command ever needs a report and an error cause together.
- **exit 81 `policy` vs `permission_denied`.** Open until E5 is accepted.
- **Pre-1.0 window.** grim 0.16.0 can still rename. After 1.0 (its slug test says "1.0 contract") the same change costs a ledger break.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://www.rfc-editor.org/rfc/rfc9457.html | RFC 9457 Problem Details for HTTP APIs (primary) | July 2023; obsoletes RFC 7807 | Defines `type/title/status/detail/instance`, extension rule, `about:blank` |
| https://google.aip.dev/193 | AIP-193 Errors (primary) | current 2026 | `ErrorInfo.reason`, domain, metadata keys never removed |
| https://google.aip.dev/194 | AIP-194 Automatic retry (primary) | current 2026 | Retry decided by code, not a flag |
| https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md | Azure REST guidelines (primary) | vNext 2026 | `error.code` equals header, codes frozen, other fields not contract |
| https://jsonapi.org/format/#errors | JSON:API errors (primary) | v1.1 | Error object members, `data`/`errors` exclusivity |
| https://www.jsonrpc.org/specification#error_object | JSON-RPC 2.0 spec (primary) | 2010, stable | `result` xor `error` model |
| https://docs.stripe.com/api/errors | Stripe API errors (primary, vendor) | 2026 | Nullable-field style as counter-example |
| https://github.com/opencontainers/distribution-spec/blob/main/spec.md | OCI Distribution Spec (primary) | main 2026 | Upstream error shape the fleet's registry calls sit on; `Retry-After` |
| https://docs.rs/clap/latest/clap/error/enum.ErrorKind.html | clap `ErrorKind` (primary) | clap 4.x | The parse-error variants and `DisplayHelp`/`DisplayVersion` not errors |
| https://man.freebsd.org/cgi/man.cgi?query=sysexits&sektion=3 | sysexits(3) (primary) | BSD, deprecated interface | Origin of 64 to 78 exit codes |
| /home/mherwig/dev/ocx-sh/grimoire-lore/skills/ux-agent-interfaces/references/machine-output.md | Shipped UX-AGENT-03, 09, 10 and Documented Gaps | catalog at 59a7a47 | The contradiction |
| /home/mherwig/dev/ocx-sh/grimoire-lore/skills/rust-quality-reference/cli-contract.md | CLI-04 | catalog at 59a7a47 | Pins `code`/`exit`/`retryable` |
| /home/mherwig/dev/ocx-sh/grimoire-lore/skills/swift-quality-reference/cli-contract.md | SW-CLI-29 | catalog at 59a7a47 | Pins `kind`/`exit_code` |
| /home/mherwig/dev/ocx-sh/grimoire-lore/skills/csharp-quality-reference/json.md | CS-JSON-19 to 21 | catalog at 59a7a47 | Required set and the report-then-fail classifier |
| /home/mherwig/dev/ocx-sh/grimoire-lore/skills/ux-agent-interfaces/checks/json_output_check.py | Checker, `check_error_doc` | catalog at 59a7a47 | Measured to fail both fleet CLIs |
| /home/mherwig/dev/grimoire-rs/grimoire/src/main.rs (`error_document`, lines ~255-336) and src/cli/exit_code.rs | grim error emission and slug lock | 0.16.0 | Omit-when-false by design; 11 kebab slugs |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/tests/golden/errors.json and crates/ocx_cli/src/error_document.rs | ocx error schema and emitter | ocx at 2026-12-11 | `required` set, 11 kinds, 581 details |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-output-contracts.md | Fleet audit | 2026-12 | Counts: 18 leaves, 3 commands, 78 ledger entries |
