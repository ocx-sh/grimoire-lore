---
title: "JSON Lines stream versioning, truncation, and must-understand extensions (JDOC-EVO follow-up)"
topic: "How a JSON Lines stream signals its shape version, its end, and a cut-off final line; how formats let a writer force an old reader to stop; when a tolerant reader is wrong"
agent: research follow-up worker for program clijson wave 2
model: sonnet
date_researched: 2026-12-11
sources_count: 26
scope: "Answers the two Open questions of jsonspec-versioning-and-evolution.md (stream versioning; must-understand extensions). Attaches to JDOC-EVO-01, 07, 13, 14, 17, 23. Does not restate UX-AGENT-04/05."
---

# JSON Lines stream versioning, truncation, and must-understand extensions

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
3. [Effect on the existing ruleset](#effect-on-the-existing-ruleset)
4. [Normative guidance candidates](#normative-guidance-candidates)
5. [AI-agent angle](#ai-agent-angle)
6. [Contested / evolving](#contested--evolving)
7. [Sources](#sources)

## Summary

1. No surveyed stream is both versioned and terminated. Terraform versions (first record) but has no end record. Cargo ends (`build-finished`) but has no version. Claude Code stream-json ends (`result`) and feature-flags (`capabilities`) but has no shape version. A new stream spec must supply both.
2. Version a bounded stream with a header record: line 1 is an object whose first key is `schema_version` (integer, per JDOC-EVO-01) and which names itself with `type`. Terraform is the only fleet-relevant precedent, and it uses the string `"1.0"` under `ui`, which the fleet must not copy.
3. A header is lost when a consumer joins mid-stream (`tail -f`, a watch resumed from a bookmark). Where a stream is joinable, put `schema_version` on every record instead. No surveyed tool does this for shape versions in what I could read. ECS per-line `ecs.version` is UNVERIFIED.
4. Never negotiate by per-line sniffing of the tool release. Claude Code's `claude_code_version` in `system/init` is the tool version. Its `capabilities` array is the right feature-detect mechanism, and the docs say "ignore values you don't recognize".
5. Make every record type an open enum. Terraform tells consumers to show `@message` for unknown types. `cargo_metadata::Message` is `#[non_exhaustive]` with a `TextLine` catch-all. This confirms JDOC-EVO-17 for streams.
6. End a bounded stream with a terminal record that carries the outcome (`build-finished` has `success`; Claude's `result` has `subtype`). EOF without the terminal record means truncated, whatever the exit code says.
7. Terminate every record with `\n`, including the last. JSON Lines says the final newline is "strongly recommended but not required". That is too weak for streams, because a missing final `\n` is the only syntactic truncation signal for a record that happens to parse.
8. Measured: a cargo stream cut at byte 300 leaves a final line that fails `json.loads` (JSONDecodeError) and makes `jq` print `Unfinished string at EOF`. jq prints earlier complete records first, so a naive `jq` pipeline in an agent loop silently keeps a prefix. Consumers must count the failure, not swallow it.
9. A consumer MUST discard a final line that lacks `\n`, even if it parses, and report `truncated`. A partial record is never "most of an event".
10. Tolerance is the default (JDOC-EVO-14), and a must-understand gate is the exception. The gate is needed when ignoring an unknown member changes what the reader does to the world (layout, permissions, security policy, what is signed or hashed), or when the reader rewrites the file and would destroy the member.
11. Two gate mechanisms exist, and good formats use both. Coarse: a version integer that older readers refuse (Cargo.lock `version`, uv `version`, git `repositoryformatversion=1`). Fine: a named list or flag that only blocks readers that lack that one feature (git `extensions.*`, JOSE `crit`, PNG chunk case bit, git index signature case, grim `requires-features`).
12. A fine-grained gate needs a coarse trigger or it is bypassed. Git measured: with `repositoryformatversion=0`, `extensions.zzfuture=true` is ignored. With `=1` it is fatal. The extension list is only enforced when the version says to look.
13. A gate list that is empty must be absent. JOSE says producers MUST NOT use `"crit": []`. Git advises keeping version 0 when no extension is used because version 1 "makes the repository incompatible with older implementations".
14. Split "breaking" from "additive and ignorable" with two counters, as uv does: `version` (breaking) and `revision` (older uv "will be able to read lockfiles with a revision greater than 1 (though they may ignore newer fields)"). Measured: uv accepts `revision = 99` and refuses `version = 99`.
15. A tolerant reader that rewrites the file is lossy. Measured: `cargo add` on a `Cargo.lock` with an unknown `[zz_future]` table dropped the table (0 occurrences after). Cargo reads it without error but does not round-trip it. JDOC-EVO-23's round-trip test is therefore necessary, not paranoid.
16. Best-effort on an unknown version is a documented but dangerous choice. npm: "will always attempt to get whatever data it can out of a lockfile". Measured: npm 11.20.0 read `lockfileVersion: 99` and kept writing 99. That is JDOC-EVO-13 violated in the wild, and it is acceptable only because npm lockfiles are advisory caches.
17. Signed or hashed documents invert the rule. TUF says unknown fields MUST be preserved and included when hashing and verifying. Ignore-and-drop is wrong there, so a "tolerant" reader must also be a "preserving" reader.
18. The gate message must name the unknown feature(s) and say what to do. Git: `fatal: unknown repository extension found: zzfuture`. Cargo: "lock file version `99` was found, but this version of Cargo does not understand this lock file, perhaps Cargo needs to be updated?". Both name the offender, but only Cargo names the remedy.

## Findings

### Part 1: JSON Lines streams

**F1. The base format says nothing about versions or truncation.** jsonlines.org requires UTF-8, no BOM, `\n` separators, one valid JSON value per line, and a final newline "strongly recommended but not required" ([jsonlines.org](https://jsonlines.org/)). It does not address partial lines or versioning, and its MIME type "is not yet standardized". So every tool invents its own convention.

**F2. Survey table.** "Version" is the shape-version signal. "End" is how a consumer knows the stream is complete. Cells marked UNVERIFIED could not be confirmed in a primary source or by running the tool.

| Stream | Version signal | End of stream | Partial final line | Source |
|---|---|---|---|---|
| Terraform `-json` | First record `type: version`, key `ui` (string `"1.0"` as of 1.1.0) plus `terraform` (tool release) | None documented: "doesn't cover" end or truncation (the page was queried for it) | Not documented | [machine-readable-ui](https://developer.hashicorp.com/terraform/internals/machine-readable-ui) |
| `cargo --message-format json` | None. Measured: first record keys are `reason, package_id, manifest_path, target, profile, features, filenames, executable, fresh` | `build-finished` with `success`: "can be helpful for tools to know when to stop reading". Output after it may be non-JSON | Not documented. Docs advise "only interpret a line as JSON if it starts with `{`" | [external-tools](https://doc.rust-lang.org/cargo/reference/external-tools.html), measured below |
| `go test -json` | None. "Every JSON stream begins with a `start` event" (no version key) | None global. Per-package `pass`/`fail` | Not documented. "Concatenation of the Output fields ... is the exact output" | [test2json](https://pkg.go.dev/cmd/test2json) |
| `docker events --format json` | None. Measured: first record is an event object (`Type`, `Action`, `Actor`, `scope`, `time`, `timeNano`) | None: unbounded | Not measured | measured below |
| `kubectl get -w -o json` / API watch | None per record. The API object carries `apiVersion`/`kind`. `BOOKMARK` event carries `resourceVersion` only | Server or client closes. Client resumes "from the last returned `resourceVersion`", or relists on `410 Gone` | Disconnect is normal. The resume cursor is the recovery. kubectl not installed here, so kubectl output is UNVERIFIED | [api-concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/) |
| `ruff check --output-format json-lines` | None. Measured: each line is one diagnostic with `cell, code, end_location, filename, fix, ...` | None. Zero diagnostics means empty output | Not measured | measured below |
| pytest reporters | UNVERIFIED. pytest is not installed and no primary page was read | UNVERIFIED | UNVERIFIED | none |
| `gh --json` | Not a stream. One JSON document per call (gh 2.105.0) | EOF | n/a | measured (`gh api /rate_limit` returns one object) |
| LSP / JSON-RPC | No version handshake: "There is no version handshake in version 3.0x"; capabilities are exchanged in `initialize` | `exit` notification | Framing is `Content-Length` headers, so a short body is detectable. Truncation handling is not described | [LSP 3.17](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/) |
| CloudEvents JSON | `specversion` per event (`"1.0"` in examples). Batch is a JSON array, not JSON Lines | Closing `]` | The page does not say what a receiver does with an unknown `specversion` or unknown attribute | [json-format](https://github.com/cloudevents/spec/blob/main/cloudevents/formats/json-format.md) |
| OTel file exporter | Only: "This defines the first version of the serialization scheme". No version key. One file holds one signal type | None; no ordering guarantee | Not addressed | [file-exporter](https://opentelemetry.io/docs/specs/otel/protocol/file-exporter/) |
| Elastic ECS logging | UNVERIFIED. The overview page read does not mention `ecs.version`. It only fixes the first three fields (`@timestamp`, `log.level`, `message`) | n/a | n/a | [ECS logging intro](https://www.elastic.co/guide/en/ecs-logging/overview/current/intro.html) |
| MCP stdio | Negotiated in `initialize`; HTTP carries `MCP-Protocol-Version`. No per-line marker. Messages "MUST NOT contain embedded newlines" | Client "Close stdin, terminate subprocess" | Not addressed. Server "MUST NOT write anything to its stdout that is not a valid MCP message" | [MCP transports 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports) |
| Claude Code `stream-json` | `system/init` first (after hook events), with `claude_code_version` (tool release) and `capabilities` array: "Check it to feature-detect instead of comparing version strings, and ignore values you don't recognize". No shape integer | `result` message, with caveat "a message such as a task notification can follow a result and start another turn". Find results by `type` | Not documented. SIGTERM: "records no result for it" and exit 143, so a missing `result` means the run was cut | [headless docs](https://code.claude.com/docs/en/headless), measured below |

**F3. Measured stream shapes (2026-12-11).**

```
$ cargo build --message-format json | head -c ... (cargo 1.100.1)
{"reason":"compiler-artifact","package_id":"path+file:///.../p#0.1.0","manifest_path":...}
{"reason":"build-finished","success":true}
```
First-record keys: `['reason','package_id','manifest_path','target','profile','features','filenames','executable','fresh']`. No version key, and the last line is the terminal record. Note that `package_id` changed meaning in MSRV 1.77 ("Before that, it was opaque", [external-tools](https://doc.rust-lang.org/cargo/reference/external-tools.html)). This is a semantic change under an unchanged key, with no stream version to carry it (JDOC-EVO-06 territory).

```
$ claude -p "say hi" --output-format stream-json --verbose   (Claude Code 2.1.345)
init keys: [..., 'capabilities', 'claude_code_version', ..., 'subtype', 'type', 'uuid', 'written_at']
last record: type=result subtype=success
```
There is a `claude_code_version` and a `capabilities` array, and the terminal record is `result`. Before `init` came `system/hook_started` and `hook_response` lines, so "first record" is not "init" ([headless docs](https://code.claude.com/docs/en/headless): "the first event in the stream unless startup events precede it"). A header-record rule must say the header is first, with no exceptions.

```
$ ruff check --output-format json-lines a.py   (ruff 0.17.5)
{"cell":null,"code":"F401","end_location":{"column":10,"row":1},"filename":".../a.py","fix":{...},...}
```
No header, no terminal record. An empty result and a killed process are indistinguishable from the stream alone.

```
$ docker events --format '{{json .}}'   (Docker 29.10.0)
{"Type":"container","Action":"exec_create: ...","Actor":{"ID":...,"Attributes":{...}},"scope":"local","time":...,"timeNano":...}
```
No header. Unbounded. (Output elided: it contained local container data.) Note that `Action` is a free-form string that embeds the command line, so the "unknown value" policy has to be open.

**F4. Truncation measured.** The cargo stream above is 767 bytes. Cut at 300 bytes:
- Python `json.loads` on the last line: `JSONDecodeError`, line did not end with `\n`.
- `jq -c .`: prints complete earlier records, then `jq: parse error: Unfinished string at EOF at line 1, column 300`.
A consumer that treats a parse error on the last line as "skip it" or lets `jq` exit non-zero be ignored in a pipeline keeps a prefix and calls it a result. Cargo's own consumers can detect this through the missing `build-finished` record, and Claude's through the missing `result`.

**F5. Terraform is the only stream with a version header, and its rules match the fleet's.** "A machine-readable UI command output will always begin with a `version` message." The consumer rule is: "Reject any input which reports an unsupported major version" and "Ignore any object properties with unrecognized names" ([machine-readable-ui](https://developer.hashicorp.com/terraform/internals/machine-readable-ui)). The rule for unknown types is "handle unexpected message types by presenting at least the `@message` field". Its weaknesses for the fleet are the `"1.0"` string (violates JDOC-EVO-01/02 and C10) and a missing end-of-stream record.

**F6. A header cannot serve a joinable stream.** `kubectl get -w`, `docker events` and `tail -f` start where the reader joins. The Kubernetes watch design is the counter-model: no header, but a resumable cursor (`resourceVersion`) and `BOOKMARK` events, with the guidance "you shouldn't assume bookmarks are returned at any specific interval" ([api-concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/)). Its shape version is carried by `apiVersion` on each object, which is a per-record marker in effect.

**F7. Disconnect is not completion.** MCP says over HTTP "Disconnection SHOULD NOT be interpreted as the client cancelling its request" and offers `Last-Event-ID` resume ([MCP transports](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports)). Kubernetes says clients "must be able to tolerate `410 (Gone)`". Both treat a cut stream as an expected event with a defined recovery. Cargo, Terraform and Go define neither.

### Part 2: must-understand extensions

**F8. PNG: the case of a letter in the chunk name is the gate.** "bit 5 ... 0 (uppercase) = critical, 1 (lowercase) = ancillary". A decoder meeting an unknown critical chunk must "indicate to the user that the image contains information it cannot safely interpret". An unknown ancillary chunk it "can safely ignore". A second bit (safe-to-copy) governs editors that rewrite the file ([PNG spec](https://www.w3.org/TR/png/#5Chunk-naming-conventions)). This is the cleanest statement of the two questions: may a reader ignore it, and may a rewriter drop it. Those are separate bits.

**F9. JOSE `crit`: a protected list of names.** "If any of the listed extension Header Parameters are not understood and supported by the recipient, then the JWS is invalid." Rules: it MUST be in the protected header (integrity protected), producers MUST NOT send `[]`, MUST NOT list names the base specs define, and implementations MUST understand `crit` itself ([RFC 7515 4.1.11](https://www.rfc-editor.org/rfc/rfc7515#section-4.1.11)). Three details carry over: the gate must be inside the integrity scope, must not be vacuous, and the gating mechanism must itself be mandatory-to-implement.

**F10. Git repository format: version gates the extension list.** Version 1 repositories: "If a version-1 repository specifies any `extensions.*` keys that the running git has not implemented, the operation MUST NOT proceed", because doing otherwise "risks not only producing wrong results, but actually losing data" ([repository-version](https://git-scm.com/docs/repository-version)). The page also says to keep version 0 when no extensions are set. Measured (git 2.43.0): with `core.repositoryformatversion=1` and `extensions.zzfuture=true`, `git status` prints `fatal: unknown repository extension found: zzfuture`. After setting the version to `0` in the config file, the same key is ignored and `git status` works. The version integer is the switch that turns the fine-grained list on.

**F11. Git index extensions: signature case is the gate.** "If the first byte is 'A'..'Z' the extension is optional and can be ignored" ([index-format](https://git-scm.com/docs/index-format)). Lowercase is required (`link` for split index, `sdir` for sparse). The page does not say what happens on a required one. The source does: `read_index_extension()` for an unknown signature does `if (*ext < 'A' || 'Z' < *ext) return error("index uses %.4s extension, which we do not understand")`, otherwise prints `ignoring %.4s extension`, and the caller then dies with `index file corrupt` ([read-cache.c](https://raw.githubusercontent.com/git/git/master/read-cache.c)). A message naming the extension is followed by a misleading "corrupt". UNVERIFIED on the current release: only the master branch was read.

**F12. OCI image spec: unknown values are stored, not rejected, and not parsed.** "Implementations MUST NOT attempt to parse the referenced content if this media type is unknown", and "Implementations storing or copying image manifests MUST NOT error on encountering a value that is unknown to the implementation" ([OCI manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md)). `schemaVersion` is fixed at 2 for Docker compatibility. This is a must-not-interpret rule, with no must-understand gate. The same page says nothing about unknown JSON fields. Registries that copy artifacts (the fleet's case) must preserve them.

**F13. TUF: preserve, do not ignore.** "clients MUST verify that `spec_version` matches the expected version number", and unknown data must be included "when calculating hashes or verifying signatures" and preserved "when re-serializing". The page has neither "MUST ignore" nor "ignore unrecognized fields" ([TUF spec](https://theupdateframework.github.io/specification/latest/)). For signed documents tolerance means pass-through.

**F14. Cargo.lock: integer version, conservative default, and a tolerant-but-lossy reader.** The enum comment says new lockfiles use the default version, "If an old version of lockfile already exists, it will stay as-is", and a new version must not become the default "until *at least* the support for the version is in the stable release of Rust" ([cargo resolve.rs](https://github.com/rust-lang/cargo/blob/master/src/resolver/resolve.rs)). `[metadata]` keeps unrecognized data "preserved for forwards compatibility". Measured (cargo 1.100.1): `version = 99` gives `lock file version 99 was found, but this version of Cargo does not understand this lock file, perhaps Cargo needs to be updated?`. An unknown top-level `[zz_future]` table is accepted, but after `cargo add` rewrote the lock, `grep -c zz_future Cargo.lock` printed `0`. So the table is read tolerantly and lost on rewrite. Rollout rule: bump only when readers are ready, ship the reader one release before the writer defaults to it.

**F15. uv.lock: version for breaks, revision for additions.** Source comment: "Changes to the revision indicate backwards-compatible changes to the lockfile format. In other words, versions of uv that only support revision 1 will be able to read lockfiles with a revision greater than 1 (though they may ignore newer fields)." A missing `revision` reads as 0 ([uv lock/mod.rs](https://github.com/astral-sh/uv/blob/main/crates/uv-lock/src/lock/mod.rs), read through the GitHub contents API). Measured (uv 0.13.9): `version = 99` gives `uses an unsupported schema version (v99, but only v1 is supported). Downgrade to a compatible uv version, or remove the uv.lock`. `revision = 99` is accepted and kept. The uv message is the best fleet model: it names the number, the supported set and two remedies.

**F16. package-lock: best effort by design.** `lockfileVersion` 2 is "Backwards compatible to v1", 3 "Backwards compatible to npm v7", and "npm will always attempt to get whatever data it can out of a lockfile" ([npm docs](https://docs.npmjs.com/cli/v11/configuring-npm/package-lock-json)). Measured (npm 11.20.0): a lockfile with `lockfileVersion: 99` loads, `npm install` succeeds, and the file keeps `99`. Hidden lockfiles are written at version 3 because older npm "ignore them and don't need the compatibility features". The design trades safety for availability, and it is defensible only because the lock is re-derivable from `package.json`.

**F17. pnpm: version format only.** `lockfileVersion` is "A ComVer starting with the major number 9" ([pnpm lockfile spec](https://raw.githubusercontent.com/pnpm/spec/master/lockfile/9.0.md)). ComVer means a major (break) and a minor (additive). The page has no compatibility or unknown-field rule. UNVERIFIED beyond that: no pnpm binary here.

**F18. Kubernetes: strictness is a per-request caller choice.** "Possible levels of validation are `Ignore`, `Warn` (default), and `Strict`", set by the `fieldValidation` query parameter. `Strict` rejects "with a 400 Bad Request error when it detects any unknown or duplicate fields" ([api-concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/)). This is the opposite end from must-understand. The reader defaults to warn-and-continue, and the writer who knows the field matters can opt into strict. It only helps when the writer is the one who sets the flag.

**F19. Decision on the stream rule.** For a bounded command that runs to completion (the fleet's `--format json` event modes), line 1 is a header record: `{"schema_version":1,"type":"stream_start", ...}`. The last line is a terminal record `{"type":"stream_end","success":bool,...}`. Reasons: Terraform proves the header works; cargo and Claude prove the terminal record works; the combination is absent everywhere, and the header-less, terminal-less ruff shape is the one that cannot distinguish "no findings" from "killed". For an unbounded or joinable stream (watch, tail), no header is reliable, so each record carries `schema_version` (the Kubernetes `apiVersion` model) and the terminal record does not apply. A per-line marker on a bounded stream costs bytes and buys nothing, so it is not required there.

**F20. Decision on the truncation rule.** Each record ends with `\n`. A consumer that reaches EOF without a terminal record, or with a final line that lacks `\n` or does not parse, reports `truncated` with the count of complete records and treats the run as failed. It never discards the failure silently. A final line that lacks `\n` is dropped even if it parses. JSON Lines' "not required" final newline is overridden for streams (F1), since the newline is the only completeness mark that works for records that are scalars or short objects that can be valid prefixes.

**F21. Decision on when a tolerant reader is wrong.** The tolerant default is wrong in exactly four cases, each shown by a surveyed format:
1. The unknown member changes effects on the world, not display: git extensions (data loss, F10), PNG critical chunks (cannot display correctly, F8), OCI layer media types (must not parse, F12).
2. The reader rewrites the file: Cargo drops `[zz_future]` (F14). PNG's safe-to-copy bit is the same case. TUF requires preserving (F13).
3. The document is integrity-protected, signed or hashed: JOSE `crit` is inside the protected header (F9), and TUF hashes unknown data (F13).
4. The document encodes policy: security, permissions, install layout. UX-AGENT-05 and JDOC-EVO-14 do not cover this. Fleet instance: grim `mod.toml` `requires-features` (cited in JDOC-EVO-14's table).
Otherwise, a gate is overhead: it forces an upgrade for a field the old reader could have skipped (git advises version 0 for exactly this reason).

**F22. Gate shape.** Combine the coarse and fine mechanisms (F10, F15): the `schema_version` integer breaks old readers when the layout changes; a `requires` list (array of lowercase feature names) blocks only readers lacking a named feature. A reader that sees `requires` entries it does not know exits with the data-error code (78), names every unknown entry, and says to upgrade. The list is omitted when empty (F9). It must be in the integrity scope of the document it protects (F9).

## Effect on the existing ruleset

| Rule ID | Verdict | Exact new rule text proposed | Evidence |
|---|---|---|---|
| JDOC-EVO-01 | SHARPENED | Append: "For a JSON Lines stream, the header record (line 1) is the root: its first key is `schema_version`. Records after it do not repeat the marker, unless the stream is joinable (JDOC-EVO-27)." | F2, F5, F19. Terraform `ui: "1.0"` is the counter-example (string) |
| JDOC-EVO-07 | SHARPENED | Replace the class B clause with: "In a class B document bump the **breaking** counter (`schema_version`) when an older reader would misread or refuse the document. A member that older readers may skip and a rewrite preserves bumps only a second counter (`revision`), or none. Prove preservation with the load-save round-trip diff of JDOC-EVO-23." | F15: uv accepts revision 99 and refuses version 99. F14: Cargo reads an unknown table but drops it on rewrite, so "tolerant" alone is unsafe |
| JDOC-EVO-13 | CONFIRMED | No change. Add the remedy to the message: "names the value, the supported set and an upgrade or removal step". | Cargo, uv refuse unknown versions (measured). npm is the counter-model (F16) and is contested below |
| JDOC-EVO-14 | SHARPENED | Replace the exception sentence with: "The exception is a class D document with a must-understand gate (JDOC-EVO-29). A gate is allowed only in the four cases of JDOC-EVO-30." | F21, F22 |
| JDOC-EVO-17 | CONFIRMED | Add: "Applies to stream record `type` values. A consumer that meets an unknown record type passes through its `message` text, or counts and skips it, and never aborts the stream." | F5 (Terraform), F2 (cargo `#[non_exhaustive]`), Claude docs "ignore values you don't recognize" |
| JDOC-EVO-23 | CONFIRMED | No change to text. The round-trip test is now evidenced. | F14: `[zz_future]` dropped on `cargo add`; Cargo reads with no error |
| JDOC-EVO-25..30 | NEW | See next section | F1 to F22 |
| Dropped item "JSON Lines header versioning (sub-file 1 rule 4)" | CONTRADICTED (its "no primary source") | Reinstate as JDOC-EVO-25. Primary source: Terraform machine-readable UI | F5 |

## Normative guidance candidates

Check class: **DET** = a deterministic probe decides. **JUDGE** = named reading heuristic. Severity in brackets.

### JDOC-EVO-25 (MUST): bounded stream header record

- Rule: A command that prints a JSON Lines stream and then exits writes a header record as line 1: an object whose first key is `schema_version` (integer >= 1) and whose `type` is `stream_start`. No record, including logs or hook output, precedes it.
- Rationale: Terraform's version-first stream is the only precedent. Claude's `hook_started` lines before `init` show how a header gets displaced (F3).
- Verification: DET fixture probe. Run the command with `--format json` in its stream mode on a trivial input, read stdout line by line. Pass: line 1 parses, `list(obj)[0]=="schema_version"`, `isinstance(v,int) and not bool and v>=1`, `obj["type"]=="stream_start"`. Add the probe `schema_version` set to current+1 in a captured stream: the consumer exits non-zero naming both numbers (reuses JDOC-EVO-13).
- False positives: third-party streams the tool relays verbatim (`cargo --message-format json` passthrough). Exempt by `output mode = passthrough` in the registry.

### JDOC-EVO-26 (MUST): terminal record and truncation

- Rule: A bounded stream ends with exactly one terminal record `{"type":"stream_end","success":<bool>,...}`. Every record, the last included, ends with `\n`. A consumer that reaches EOF without a terminal record, or with a final line lacking `\n`, or with a final line that fails to parse, reports `truncated (N complete records)`, exits non-zero, and does not use the partial record.
- Rationale: Cargo's `build-finished` and Claude's `result` end streams. Ruff's stream has no end, and a killed ruff is indistinguishable from a clean empty run (F3, F4). `jq` prints the prefix and fails only on the last line.
- Verification: DET fixture probe. (1) Producer: run, assert last line has `type == "stream_end"` and the raw bytes end with `\n`; assert exactly one `stream_end`. (2) Consumer: for a captured stream generate three mutations (drop the last line; cut the last line at its midpoint; strip the final `\n` of a complete stream). Each must make the consumer exit non-zero and print `truncated`.
- False positives: a stream with a deliberately open end (watch). Declare it `unbounded` in the registry and require JDOC-EVO-27 instead.

### JDOC-EVO-27 (SHOULD): joinable streams carry the marker per record

- Rule: A stream a consumer may join mid-way (watch, follow, tail, event feeds) puts `schema_version` on every record and defines a resume cursor (`id` or `resource_version`), and drops the header and terminal record requirements of 25 and 26.
- Rationale: A header is not seen by a late joiner (F6). Kubernetes carries the shape in each object and the cursor in each bookmark.
- Verification: DET fixture probe. Start the stream, drop the first line, feed the rest to the consumer: it still parses every record and refuses a record with `schema_version` outside the supported set. A grep checks the presence of a cursor key in the schema.
- False positives: bounded streams that are also followed (`--follow` on a finite job). Treat `--follow` as the unbounded form.

### JDOC-EVO-28 (SHOULD): feature detection beats version sniffing for stream capabilities

- Rule: When a stream gains optional behaviour (new record types, resumability), publish it as a named entry in a `capabilities` array on the header record. Consumers feature-test the array and ignore unknown names.
- Rationale: Claude's docs: "Check it to feature-detect instead of comparing version strings, and ignore values you don't recognize". LSP has no handshake and uses capabilities (F2). This keeps `schema_version` for breaks only (JDOC-EVO-05).
- Verification: DET schema lint. The header's schema has `capabilities` typed `array` of `string` and does not set `additionalItems:false`/`enum` closed. Fixture probe: add `zz_future` to the capabilities of a captured stream, the consumer still succeeds.
- False positives: none known. Tools that never add optional behaviour need not emit it.

### JDOC-EVO-29 (MUST where a gate exists): shape of a must-understand gate

- Rule: A document that needs a must-understand gate carries (a) a coarse `schema_version` and (b) a `requires` array of lowercase feature names, omitted when empty. Within the document's integrity scope (signed, hashed or protected section) the array is part of the protected content. A reader that meets an unknown `requires` entry exits with the data-error code (78), names every unknown entry, and says "upgrade <tool>". The reader must check `requires` before interpreting any other key.
- Rationale: Git needs the version to enforce the list (F10). JOSE needs the list inside the protected header and forbids the empty form (F9). A late check reports "unknown field" instead of "upgrade" (JDOC-EVO-23 reasoning).
- Verification: DET fixture probe. A fixture with `requires: ["zz_future"]` at current version: exit 78, stderr contains `zz_future` and `upgrade`. Fixture with `requires: []`: schema lint fails (empty list). A fixture with `requires` absent and a `zz_future` member: tolerant reader succeeds (JDOC-EVO-14 probe), proving the gate did not leak into the default.
- False positives: a gate list that names an `x-` vendor feature the reader handles. Handled by the reader's own known list.

### JDOC-EVO-30 (JUDGE, MUST): when a gate is allowed

- Rule: Add a must-understand gate only if one of these holds: (1) ignoring the member changes effects (writes, installs, permissions, policy), not display; (2) the reader rewrites the document and would drop the member and cannot preserve it; (3) the document is signed or hashed over its members; (4) the member narrows a security or policy decision. In every other case the member is plain additive and a gate is a defect.
- Rationale: Over-gating forces upgrades for skippable data; git advises version 0 when no extension is used (F10). Under-gating loses data (git, "actually losing data") or misapplies policy.
- Verification: JUDGE heuristic "skip test": Suppose an old reader skips this member and carries on. Name one concrete wrong result (file written wrong, permission widened, signature accepted for content it did not cover, member lost on save). If you can name one, gate it. If the only consequence is a missing display line, do not.
- Evidence of the four cases: F8, F9, F10, F12, F13, F14.

### JDOC-EVO-31 (SHOULD): preserve unknown members on rewrite for signed or class B documents

- Rule: A reader that writes the file back either preserves unknown members byte-for-byte (a flatten-into-map, `toml_edit`-style document model) or refuses unknown members. Dropping silently is forbidden. A signed document must always preserve.
- Rationale: Measured loss in Cargo.lock (F14). TUF requires preservation (F13). This is the mechanical half of JDOC-EVO-23.
- Verification: DET fixture probe: load, save with no semantic change, diff against the input with `zz_future` added. Empty diff passes. Non-empty diff passes only if the reader exited non-zero on load.
- False positives: a canonicalising writer legitimately reorders keys. Compare as parsed JSON/TOML values, not bytes.

## AI-agent angle

- Agents write consumers with `for line in proc.stdout: json.loads(line)` and treat a clean loop exit as success. Without a terminal record (F3, F4), killed and empty look the same. JDOC-EVO-26 gives them one thing to check.
- Agents copy the neighbour's header. Terraform's `ui: "1.0"` is the most visible precedent and would be copied into a string marker. The sample lint of JDOC-EVO-01 catches it on the header record.
- Agents add a `deny_unknown_fields` on the reader because "strict is safer" (JDOC-EVO-14, rank 1 mode). The must-understand rule gives them the opposite instruction and a four-case test, so they stop applying a gate by reflex or removing one as clutter.
- Agents parse stream output with `jq`. Measured: `jq` prints a prefix and one error on stderr, which many agent harnesses merge into "success with warnings". The truncation probe checks the consumer, not the producer.
- Claude-style streams contain startup events before `init` (F3). An agent that reads "the first line is the version" breaks. The rule is about the header the tool defines, and the probe checks the first line literally.
- In a hostile or lossy transport the agent can be the one truncating (output cap, timeout). A capped agent tool-output makes a cut stream the common case, not the rare one.

## Contested / evolving

- **Header record versus per-line marker.** No source states a rule for choosing. The split in JDOC-EVO-25/27 (bounded vs joinable) is inferred from Terraform and the Kubernetes watch design. Neither is a stated guideline. ECS `ecs.version` per line is UNVERIFIED, and could be the per-line precedent.
- **Terminal record.** Cargo says `build-finished` is "helpful for tools to know when to stop" and notes experimental nightly test JSON can arrive after it. Claude's docs warn a `result` can be followed by another turn. So "exactly one terminal record, last" is stricter than the surveyed practice. A consumer should accept one terminal record and treat later records as a new run, or the tool must guarantee it.
- **Best-effort on unknown version (npm).** JDOC-EVO-13 says refuse. npm's explicit "always attempt" is the counter-position for advisory, re-derivable files. The fleet's locks are not re-derivable (ocx.lock, grimoire.lock pin digests), so refuse. For re-derivable caches best-effort may be fine. Unresolved: no class table row for "re-derivable".
- **Git's required-extension behaviour.** The index-format page is silent on the failure mode, the source comes from master only, and the `index file corrupt` wording hides the cause. UNVERIFIED on current releases.
- **Per-feature gates may be bypassed.** Git v0 ignores unknown `extensions.*` (measured), so the fine gate depends on writers setting the coarse version. A writer that forgets the bump gives silent misreads. No surveyed format mechanically enforces the pairing. A schema check could (a document with non-empty `requires` MUST have `schema_version` >= first version that defined `requires`). UNVERIFIED as a practice.
- **TUF / OCI / pnpm detail.** OCI says nothing about unknown JSON fields on the page read. pnpm's spec says only "ComVer". TUF has no "MUST ignore" text. These sources are silent, not permissive.
- **Not covered.** Kubernetes `ERROR` watch events (the page read does not mention them), pytest reporters, `kubectl` output, Go test output (no `go` here), and the ECS `ecs.version` rule are UNVERIFIED or only doc-read.

## Sources

| # | Source | Kind | What it gave |
|---|---|---|---|
| 1 | [Terraform machine-readable UI](https://developer.hashicorp.com/terraform/internals/machine-readable-ui) | primary (spec) | Version message, consumer rules, no end record |
| 2 | [Cargo external tools, JSON messages](https://doc.rust-lang.org/cargo/reference/external-tools.html) | primary (spec) | `build-finished`, JSON-per-line, `{` filter, `package_id` MSRV note |
| 3 | [cargo_metadata `Message`](https://docs.rs/cargo_metadata/latest/cargo_metadata/enum.Message.html) | primary (library docs) | `#[non_exhaustive]`, `TextLine` |
| 4 | [Go cmd/test2json](https://pkg.go.dev/cmd/test2json) | primary (spec) | `start` event, Actions, no version |
| 5 | [jsonlines.org](https://jsonlines.org/) | primary (format spec) | Final newline "not required", no partial/version rules |
| 6 | [MCP transports 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports) | primary (spec) | stdio framing, version header, disconnect semantics |
| 7 | [LSP 3.17 base protocol](https://microsoft.github.io/language-server-protocol/specifications/lsp/3.17/specification/) | primary (spec) | `Content-Length`, no version handshake |
| 8 | [CloudEvents JSON format](https://github.com/cloudevents/spec/blob/main/cloudevents/formats/json-format.md) | primary (spec) | `specversion`, batch is an array |
| 9 | [OpenTelemetry file exporter](https://opentelemetry.io/docs/specs/otel/protocol/file-exporter/) | primary (spec) | JSON Lines, "first version", no markers |
| 10 | [Elastic ECS logging overview](https://www.elastic.co/guide/en/ecs-logging/overview/current/intro.html) | secondary | Field ordering only; `ecs.version` UNVERIFIED |
| 11 | [Claude Code headless / stream-json docs](https://code.claude.com/docs/en/headless) | primary (vendor docs) | `system/init`, `capabilities`, `result`, SIGTERM, `api_retry` |
| 12 | [Kubernetes API concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/) | primary (spec) | Watch, bookmarks, 410, `fieldValidation` |
| 13 | [PNG spec (W3C) chunk naming](https://www.w3.org/TR/png/#5Chunk-naming-conventions) | primary (spec) | Critical/ancillary and safe-to-copy bits |
| 14 | [RFC 7515 section 4.1.11 `crit`](https://www.rfc-editor.org/rfc/rfc7515#section-4.1.11) | primary (RFC) | Must-understand list rules |
| 15 | [Git repository-version](https://git-scm.com/docs/repository-version) | primary (spec) | v0/v1, `extensions.*` MUST NOT proceed |
| 16 | [Git index-format](https://git-scm.com/docs/index-format) | primary (spec) | Uppercase signature = optional |
| 17 | [git read-cache.c](https://raw.githubusercontent.com/git/git/master/read-cache.c) | primary (source, master branch) | Unknown extension handling in code |
| 18 | [OCI image-spec manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md) | primary (spec) | Unknown media type and value rules |
| 19 | [TUF specification](https://theupdateframework.github.io/specification/latest/) | primary (spec) | `spec_version` match, preserve unknown data |
| 20 | [cargo `src/resolver/resolve.rs`](https://github.com/rust-lang/cargo/blob/master/src/resolver/resolve.rs) | primary (source) | `ResolveVersion` V1..V5 policy comments |
| 21 | [uv `crates/uv-lock/src/lock/mod.rs`](https://github.com/astral-sh/uv/blob/main/crates/uv-lock/src/lock/mod.rs) | primary (source) | `REVISION` vs version semantics |
| 22 | [npm package-lock.json docs](https://docs.npmjs.com/cli/v11/configuring-npm/package-lock-json) | primary (docs) | `lockfileVersion` compat, "always attempt" |
| 23 | [pnpm lockfile spec 9.0](https://raw.githubusercontent.com/pnpm/spec/master/lockfile/9.0.md) | primary (spec) | ComVer only |
| 24 | Measured: `cargo build --message-format json`, truncation with `head -c 300`, `jq -c`, Python `json.loads` (cargo 1.100.1, jq on PATH) | primary (measured) | Stream shape, truncation behaviour |
| 25 | Measured: `claude -p ... --output-format stream-json --verbose` (Claude Code 2.1.345); `ruff check --output-format json-lines` (0.17.5); `docker events --format '{{json .}}'` (29.10.0) | primary (measured) | Header-less / terminal-less shapes |
| 26 | Measured gate probes: git 2.43.0 (`extensions.zzfuture` at v1 vs v0), cargo 1.100.1 (`version = 99`, `[zz_future]` drop on rewrite), uv 0.13.9 (`version = 99`, `revision = 99`), npm 11.20.0 (`lockfileVersion: 99`) | primary (measured) | All gate behaviour claims in F10, F14, F15, F16 |

Not obtained: kubectl, go, pytest, terraform and pnpm binaries (not installed), so their live outputs are UNVERIFIED. Scratch work lives under `/tmp/claude-1000/s/645331188365/scratchpad/m/`.
