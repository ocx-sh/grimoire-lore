---
title: "JSON versioning and reader strictness (JDOC-EVO): consolidated ruleset"
topic: "JSON versioning and reader strictness - how a JSON document declares its shape version, which changes force a bump, and how readers treat unknown fields and unknown enum values so that additive change stays additive"
model: opus
consolidates:
  - jsonspec-versioning-and-evolution/version-marker-and-bump-policy.md
  - jsonspec-versioning-and-evolution/reader-strictness-and-open-enums.md
  - jsonspec-versioning-and-evolution/followup-streams-and-must-understand.md
  - clijson-conflicts.md (G1, G2, X2, X11, X17, D7, D14, D15, S9, S10, S32, S33, S34, held-out verdicts, MUST budget, "Instructions per topic" for JDOC-EVO)
  - clijson-heldout/json-documents.md (JDOC-EVO rows, F4, U13, C4, W6, W7)
  - clijson-heldout/json-schemas.md (JDOC-EVO rows, FP5, FP11, U12, U18, new class 4)
grounding:
  - clijson-audit/json-output-contracts.md
  - clijson-audit/json-file-formats-and-schemas.md
  - clijson-audit/config-inventory.md
  - clijson-audit/scripts-and-secondary-clis.md
  - clijson-topic-map.md (section 6 JDOC-EVO, Proposed artifact set)
date: 2026-12-11
revised: 2026-12-11
---

# JSON versioning and reader strictness (JDOC-EVO)

**Scope.** Every rule binds family tools: the fleet, plus an adopter that opts in through `vocabulary.toml`. A foreign tool audited with the same checks gets INFO lines, never findings. A document or schema whose format a third-party spec defines (SARIF, SPDX, CycloneDX, `package.json`, OCI, an upstream object model that a tool mirrors) is exempt as a whole through one registry line naming the spec. It is never exempted key by key (clijson-conflicts G1).

Rule prefix `JDOC-EVO`. Destination per the topic map's Proposed artifact set: the MUST list goes into `skills/json-documents`, the depth into `skills/clijson-reference/versioning.md`, and the probes into `clijson-reference/checks/` (`json_sample_lint.py`, `schema_lint.py`, `schema_diff.py`). This file builds on UX-AGENT-04 (integer `schema_version`, bump on break) and UX-AGENT-05 (consumers ignore unknown fields). It does not restate them. It adds the mechanics those two rows leave open. Exit codes follow the sysexits names: 78 is the config error (EX_CONFIG), and the usage exit is "the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05)" (clijson-conflicts X2, G2).

## Verdict

1. **One marker.** Every new machine-written document carries `schema_version`, a JSON integer >= 1. Name and type are MUST. Position is a pinned SHOULD: first key in declaration-order mode, and exempt when `vocabulary.toml` declares `key_order = "sorted"`. Consumers find the marker by name, never by position. A hand-written document is classified by JDOC-EVO-19 and carries a marker only if it falls in class B. No `"1.0"` string (Terraform), no date (Stripe, GitHub), no semver. Existing markers (`lock_version`, `format_version`, `schema`, `version`) are not renamed in place, because a rename is itself a break. Borrowed standards keep their own spelling (OCI `schemaVersion`). In Rust, the DATA-FMT-01 `version` struct field carries `#[serde(rename = "schema_version")]`, so the shipped rule and this one both hold (S32). The DATA-FMT-01 edit proposed in wave 1 (C3) is withdrawn.
2. **Granularity.** A tool with more than one report root versions each root, as ocx does. It also prints the map of supported versions on its `version --format json`. A one-document tool uses one number.
3. **Bump rule.** Bump only on a BREAKING change, and always on one. The direction- and class-aware table in "Deterministic checks" decides what is breaking. A schema differ against the last release, plus a ledger of acknowledged breaks, enforces it in both directions. Meaning, unit and identifier-format changes that leave the schema unchanged are BREAKING by a named judgment test. A class B document bumps `schema_version` when an older reader would refuse or misread it. When its reader round-trips unknown members, an added member is additive, and at most an informational `revision` counter moves (uv model).
4. **Reader strictness is a property of the document class, not of the language or the tool.** There are five classes: A (human-written, one version), A' (human-written, many versions), B (tool-written, tool-rewritten), C (tool output read by callers) and D (wire file read by many fleet versions). Classes A and B are strict. Classes A', C and D are tolerant. Closure lives where the document is made, and openness lives where an unknown version consumes it. Schema closure per class is owned by JSCH-08 (D14).
5. **Enums follow direction.** Enums that the tool emits are open, including stream record `type` values: the reader keeps the raw value in an explicit unknown arm and never treats it as success. Enums that a human or caller supplies are closed; ARGS-VAL-17 (flags) and SEAM-05 (env and file values) own that half (D15). Adding an output enum value is additive only if the previous release declared that enum open.
6. **Decided conflicts.** (a) A published output schema is never closed; JSCH-08 owns the rule. (b) An unmarked document is a migration exemption to UX-AGENT-04 for one period with four conditions, never a standing alternative, and it never licenses a new unmarked document (S9). (c) A class B document bumps on an added member unless its reader round-trips unknown members (JDOC-EVO-07, -31). Reasons are under "Conflicts resolved" below.
7. **Deferred on purpose.** No `--format-version` pin flag until a tool can emit two shapes and a consumer cannot upgrade in lockstep. Then the ocx trigger applies.
8. **Streams.** JDOC-SHAPE-22 owns stream framing: a `start` record with `schema_version` on line 1, one `end` record with `ok` last, `\n` after every record, and the truncation report (X11). JDOC-EVO adds the joinable case, where the marker moves onto every record (JDOC-EVO-27), and feature detection through a `capabilities` array on the `start` record (JDOC-EVO-28).
9. **Must-understand gates.** Tolerance is the default. A gate is allowed only when skipping a member changes effects, loses data on rewrite, breaks a signature or hash, or narrows a policy (JDOC-EVO-30). It takes one shape: the marker plus a `requires` list, omitted when empty, checked first (JDOC-EVO-29). A reader that writes a document back preserves unknown members or refuses them; it never drops them silently (JDOC-EVO-31). Measured: `cargo add` dropped an unknown `[zz_future]` table from `Cargo.lock` with no error.
10. **Documented gaps** (wave 2 found no answer; the rules above take the safe side):
    - (a) *Re-derivable documents.* npm reads `lockfileVersion: 99`, keeps writing 99 and reports a clean `npm audit` it never performed (held-out DOC W6). It defends this as best-effort on an advisory cache. No class covers re-derivable files, so JDOC-EVO-13 refuses in every class. The fleet's locks pin digests and are not re-derivable.
    - (b) *Class B cost.* Nobody has measured how often a fleet lock meets a newer writer. So the choice between a strict reader that always bumps and a preserving reader that skips the bump has no data. Both are allowed (JDOC-EVO-07).
    - (c) *Bounded against joinable streams.* The split between a header and a per-record marker is inferred from Terraform and the Kubernetes watch design. No source states it as a rule. ECS per-line `ecs.version` is UNVERIFIED.
    - (d) *Terminal record strictness.* Claude Code can emit a record after `result`, and cargo nightly test JSON can follow `build-finished`. "Exactly one `end`, last" is stricter than current practice. JDOC-SHAPE-22 owns that decision.
    - (e) *Gate failure wording.* git's required index-extension path prints a misleading `index file corrupt`. This was read in master source only and is UNVERIFIED on current releases.
    - (f) *Routed, not answered.* The index `root.schema.json` question moves to JSCH-08's class assignment: closed wire writer schema against `public-wire` (D14).

### Conflicts resolved

| # | Conflict | Decision | Reason |
|---|---|---|---|
| C1 | Sub-file 1 rule 7 says output schemas never set `additionalProperties:false`. Sub-file 2 rule 8 says class C/D writers publish a closed schema, and that every output object carries it. | The published output schema stays open. Writer closure is the golden diff of a schema generated from the writer's types. A handwritten writer-only validator (index `root.schema.json`) may stay closed, provided its readers are code that ignores unknown members. Wave 2: JSCH-08 owns this rule, and JDOC-EVO-15 is a pointer (D14). | Consumers validate with the published schema. A closed one turns every additive release into a break, which is the Terraform consumer rule, ocx IC-18 and the SchemaStore default. The ocx golden diff already fails on any undeclared member, so a second closure adds nothing. |
| C2 | Sub-file 1 says adding an enum value is additive (cargo). Sub-file 2 rule 12 says it is breaking unless the enum was marked extensible. | Additive only if the **baseline** declared the enum open: a per-enum `x-<vendor>-enum` or `x-extensible-enum`, or a tool-wide "readers MUST treat unknown values as unknown" sentence in the registry. Otherwise it is BREAKING (JDOC-EVO-16). | cargo publishes that sentence. oasdiff and swagger-spec-compatibility classify an unmarked response-enum addition as breaking. RFC 9413 says tolerance must be a declared extension rule, not an assumption. |
| C3 | Sub-file 1 picks `schema_version`. The shipped Rust rule DATA-FMT-01 mandates a field named `version`. Locks use `lock_version`. | New documents use `schema_version`. Existing markers are grandfathered. Wave 2: the proposed DATA-FMT-01 edit is **withdrawn**. DATA-FMT-01's struct field `version` carries `#[serde(rename = "schema_version")]`, so the struct name and the wire key are separate names (S32). | There are 7 spellings across 30 schemas, so agents copy the neighbour's key. `version` collides with domain fields (package version, tool version in grim `context`). Renaming a live marker breaks every older reader. A serde rename satisfies both rules with no shipped edit. |
| C4 | Sub-file 1 rule 19 says a legacy unmarked document that gains a marker starts at 2. | It starts at 1 if its shape is otherwise unchanged, and at 2 only if the same release also breaks the shape (JDOC-EVO-09). | Adding a key is additive per the bump table. An unmarked legacy document is implicitly shape 1, and adding the marker leaves that shape unchanged. The ocx "starts at 2" cases are roots whose layout changed when they were wrapped. |
| C5 | Sub-file 1 rule 17 says the on-disk lock marker must equal the schema `$id` major, and cites `ocx.lock` (3) vs `$id` v4 as drift. | Rule dropped. Wave 2 confirms it: JSCH-03 now validates each file against the schema of its own marker (X9). | `ocx_project/src/lock.rs:36-42,71` deliberately reads both V3 and V4, and writes V3 only when re-saving a V3 lock. The repo's `ocx.lock` at 3 is a supported legacy file, not drift. `$id` grammar belongs to JSCH. |
| C6 | Sub-file 2 says the ocx lock reader does not probe the version first. | Superseded at HEAD: `lock.rs:59-79,568-577` peeks `lock_version` and says "written by a newer ocx". Sub-file 2 measured the 0.6.8 binary with an unknown member at the current version. That case takes the strict-refusal path, which is correct for class B. | Code at HEAD is authoritative. Only the "unknown member, same version" message stays generic (JDOC-EVO-23 note). |
| C7 | Sub-file 1's table says an added optional member and a removed member are additive for an input document. Sub-file 2 says class A and B readers are strict. | The bump table gains class columns. For a strict reader, removing an accepted key makes old files fail. For class B with a strict reader, adding any member makes older readers refuse. Both are BREAKING for those classes (JDOC-EVO-07). | Sub-file 1's input column silently assumed a tolerant reader. ocx already acts on this: the lock went V3 to V4 when entries gained `declared` (`lock.rs:37-41`). |
| C8 | UX-AGENT-04 (MUST: every document versioned) against grim's unversioned additive-only doctrine, which sub-file 1 calls "a valid fallback". | UX-AGENT-04 stands. Wave 2 (S9): an unmarked document that shipped before its tool adopted UX-AGENT-04 may stay unmarked for one migration period, recorded in the ledger with a removal release, if all four conditions of JDOC-EVO-10 hold. It never licenses a new unmarked document. grim misses condition 3 (no gate) and has no ledger entry, so it is in violation today. | Without a marker, the doctrine and the gate are the whole contract. grim's audit shows shapes pinned only by example tests, so a retype is caught only if a test happens to read the field. A standing exemption would make the MUST optional. |
| C9 | Pin flag: cargo ships `--format-version` with one value from day one. ocx deferred it. | Defer (JDOC-EVO-11, CONSIDER). | A local binary emits one shape. The per-root `contract` map is the handshake until a consumer cannot upgrade in lockstep, which is the ocx ADR trigger. Held-out: cargo's `--format-version 2` exits 1, not the usage code. That is INFO under G1. |
| C10 | Integer marker (cargo, pip, ocx) against a `major.minor` string (Terraform). | Integer, with no minor. A class B `revision` counter (JDOC-EVO-07) is not a minor. It is informational and never gates a read. | Presence of a field replaces minor-sniffing. A minor that moves every release forces consumers to compare ranges instead of testing equality. uv older readers accept any `revision` (measured: `revision = 99` loads). |
| C11 | Followup mints JDOC-EVO-25 (`stream_start` header) and JDOC-EVO-26 (`stream_end` with `success`). JDOC-SHAPE-22 pins `end` with `ok`. | JDOC-SHAPE-22 owns stream framing. 25 and 26 are never minted, and their numbers stay reserved. JDOC-EVO-28 puts `capabilities` on SHAPE-22's `start` record (X11). | Two spellings of one terminal record is the drift these rules exist to stop. `ok` matches SHAPE-13's per-source `ok`. |
| C12 | JDOC-EVO-20 and -23 say "data-error exit (78 on this fleet)". sysexits and UX-AGENT name 65 the data error. | Label 78 as the config-error exit (78, EX_CONFIG). The measured exits are unchanged (X2). | One phrase naming two codes makes an agent branch on the wrong one. |
| C13 | JDOC-EVO-01 makes "first key" a MUST. ruff, gh, docker, Swift `sortedKeys`, `jq -S`, JCS and shipped SW-CLI-29 sort keys. | Name and integer type stay MUST. Position is a pinned SHOULD, exempt under `key_order = "sorted"` (X17). | Position carries no meaning in JSON (RFC 8259). A position MUST fails every sorted serializer. |

## The ruleset

Check class: **DET** means a probe decides with no judgment, and the probe is named. **JUDGE** means a named reading heuristic. A JUDGE row reports `unverified: reading heuristic` and never counts toward a DET pass rate. **pinned** means a house default an adopter may override once, through `vocabulary.toml` or `exemptions.toml`. Document classes are defined in JDOC-EVO-19. A **pointer** row keeps its number but states no rule of its own. A **retired** row reserves a number that is never reused.

| ID | Rule | Rationale (failure prevented) | Verification | Check | Sev |
|---|---|---|---|---|---|
| JDOC-EVO-01 | Name the shape-version marker `schema_version` and make it a JSON integer >= 1 in every machine-written document the tool emits or another program reads. A hand-written document is classified by JDOC-EVO-19 and carries a marker only in class B. Put the marker first when keys are in declaration order; `key_order = "sorted"` in `vocabulary.toml` exempts the position. In a family stream, the JDOC-SHAPE-22 `start` record is the root, and later records repeat the marker only in a joinable stream (JDOC-EVO-27). In Rust, a DATA-FMT-01 `version` field carries `#[serde(rename = "schema_version")]`. Keep borrowed-standard spellings and never rename an existing marker in place. | 7 spellings and 11 of 30 schemas without a marker. Agents copy the neighbour's key (Terraform's `ui: "1.0"` stream header is the most visible bad precedent), and bare-array roots cannot carry a marker. | Captured sample: root is an object with key `schema_version` whose value is an integer. In declaration-order mode, it is the first key. Stream: line 1 is checked. Schema: `properties.schema_version` exists. A rename-lookalike grep runs on new schemas only. | DET: JSON sample lint + schema lint | MUST (name, type); SHOULD, pinned (position) |
| JDOC-EVO-02 | Pin the marker in the schema as `{"type":"integer","const":N}`, never as `minimum`, `format: uint32` or an unpinned string. A borrowed standard may instead pin its own published value, by `const` (draft-06 and later), by a one-member `enum`, or, on draft-04, by equal `minimum` and `maximum`. | A validator cannot reject an unknown major from an unpinned schema (ocx `errors.json`, execution-record `"1"`). Borrowed standards (SARIF `"2.1.0"` on draft-04, CycloneDX, SPDX) cannot meet an integer `const`. | Schema property resolves to integer plus a positive integer `const`. A registry-declared borrowed standard passes with its published value in a `const` or a one-member `enum`. | DET: schema lint | SHOULD |
| JDOC-EVO-03 | Keep the marker a shape version: never put the tool release in it, and never choose a parser by the tool's `--version`. | Version sniffing breaks on every release and misses breaks. grim `context.version` is the tool version, and a consumer has no shape signal. Claude Code's `claude_code_version` sits beside a `capabilities` array for this reason. | Producer side: JDOC-EVO-01/02 reject semver strings. Consumer side: read the branch that selects a parser. | JUDGE: "version sniffing". Does this branch pick a shape by tool release instead of `schema_version`, field presence or a capability? | SHOULD |
| JDOC-EVO-04 | When a tool emits more than one report root, version each root on its own. Print the supported map as `contract: {<root or command>: N}` in `<tool> version --format json`. | A document-wide bump refuses every command for one root's break (ocx ADR). Without the map, an SDK cannot refuse before it spawns the tool. | Sample of `version --format json` has `contract`. Every `--format`-capable command from the help walk appears in it, and each value equals that command's sample marker. N/A for a tool that publishes no machine-readable description; the family gate requires one before the tool joins the family. | DET: binary help walk + JSON sample lint | SHOULD, pinned |
| JDOC-EVO-05 | Bump a root's marker exactly when the schema diff against the **last release baseline** shows a BREAKING finding for that root, or the ledger holds a `semantic` entry for it. Never bump on an additive change. A ledger entry with no matching finding is red. | Agents bump on every added field, or never bump after a rename. A one-way gate lets the ledger rot. | `expected = baseline + (1 if breaking or semantic else 0)` and `current == expected` for every root. Stale ledger entries fail. | DET: schema diff | MUST |
| JDOC-EVO-06 | Classify a change of meaning, unit, identifier format or enum-value meaning behind an unchanged key and type as BREAKING, and record it as a `semantic` ledger entry. | A consumer written against the prior version gets a wrong answer instead of an error. No differ can see this. cargo changed the meaning of `package_id` in its message stream in 1.77 with no version to carry it. | Reviewer applies the heuristic to every changed `description`, `pattern`, or serializer and formatter body in the diff. | JUDGE: "same key, same bytes, same meaning". Could a consumer of the prior version compute a wrong answer, not an error, from this output? | MUST |
| JDOC-EVO-07 | In a class B (tool-written, tool-rewritten) document, bump `schema_version` when an older reader would refuse or misread the document. When the reader round-trips unknown members (JDOC-EVO-31), a member that older readers may skip is additive, and at most an informational `revision` counter moves. In a class A document, treat removal or tightening of an accepted key as BREAKING. | Strict readers turn additions (B) and removals (A) into refusals. Without a bump, an older tool says "unknown field" instead of "upgrade". uv refuses `version = 99` and accepts `revision = 99`. cargo reads an unknown table and drops it on rewrite, so tolerance without preservation does not qualify. | Schema diff run with the document's class and its FAM-GATE-14 `reader` declaration. In B with `reader = "strict"`, an added property requires a bump. In B with `reader = "tolerant"`, it is additive, and the JDOC-EVO-31 round-trip fixture must pass. In A, a removed property requires a bump. | DET: schema diff (class-aware) + fixture probe | SHOULD |
| JDOC-EVO-08 | Retire an output field by keeping it emitted with `"deprecated": true` and a `description` that names the replacement. Remove it only at the next bump of that root. Never reuse a removed key or enum value with a new meaning. A description that opens with a deprecation marker requires `deprecated: true`, and the reverse. Never emit a legacy key beside its replacement without marking the legacy one deprecated. | Silent removal in a minor release. Reuse feeds stale readers wrong data (protobuf "never reuse a tag"). Held-out: 75 `deprecated:true` nodes in 7 foreign schemas use 4 prefix spellings, and 20 nodes say "deprecated" only in prose. pip emits `archive_info.hash` beside `archive_info.hashes.sha256` with no marker. | `deprecated: true` requires a description matching `(?i)^\[?deprecated\]?[:.]? .*(use\|instead)`. A description matching `(?i)^\[?deprecated\]?[:.]?\s` requires `deprecated: true`. A key removed since the baseline was deprecated there, or the root bumped. An added key or value found in the ledger's removed list fails. Sibling keys whose sample values are equal after normalisation (strip an `algorithm=` prefix, case and separators) fail unless one carries `deprecated: true`. | DET: schema lint + schema diff + JSON sample lint | SHOULD |
| JDOC-EVO-09 | Start every new root at 1. Start a legacy unmarked document that gains the marker at 1, or at 2 only if the same release breaks its shape. | Reusing 1 for a different shape, or a gratuitous 2 that breaks consumers who treat a missing marker as 1. | A root absent from the baseline has `const == 1`. A root present without a marker has `const == 1`, or 2 with a breaking finding. | DET: schema diff | SHOULD, pinned |
| JDOC-EVO-10 | A document that shipped without a marker before its tool adopted UX-AGENT-04 may stay unmarked for one migration period, recorded in the ledger with a removal release, if all four conditions hold. (1) The tool publishes an additive-only doctrine that lists what is frozen. (2) Breaks happen only as a new key or command. (3) A golden-schema diff fails CI on any BREAKING finding. (4) The doc says how a consumer detects an older tool. It never licenses a new unmarked document. A legacy bare-array root takes the same path. | With no marker, the first unavoidable break has no channel, and only the gate stops a silent retype. Thousands of `jq '.[]'` scripts depend on legacy bare-array roots (pip list, gh), so changing the root is itself a break. | The ledger has an entry with a removal release for each unmarked document. The gate job exists and fails on a planted retype. Doc completeness is read. N/A for a tool that publishes no machine-readable description; the family gate requires one before the tool joins the family. | DET for the ledger entry and the gate (schema diff, no version arithmetic). JUDGE for the doc: "can a consumer tell from this page which keys are frozen and how to detect an older tool?" | SHOULD |
| JDOC-EVO-11 | Do not ship an output pin flag before the tool can emit two shapes. Once shipped, name it `--format-version <N>` (N equals the marker), make an unsupported N exit with the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05) and the supported set, and never use `--schema-version` or `--api-version`. | Agents invent lookalike flags. A pin that selects nothing is a false promise. | Help walk: a flag is present only together with two-shape support. `--format-version 999` gives the usage-class exit plus a JSON error listing the supported set. Lookalike names fail. | DET: binary help walk | CONSIDER, pinned |
| JDOC-EVO-12 | State in the stability doc that JSON documents and exit codes are the contract, and that text, help, log lines and progress are not. Name every experimental surface, or say there are none. | Hyrum's law: callers scrape text that was never promised. | The doc page has a sentence matching `exit codes?.*JSON` or the reverse, and an `experimental` section or the word "none". | DET: grep | SHOULD |
| JDOC-EVO-13 | Make every consumer look up `schema_version` by name, never by position, and check it before reading any other key. It refuses a value outside its supported set with an error naming the value, the supported set and an upgrade or removal step, and never parses best-effort. | Terraform: "Reject any input which reports an unsupported major version". pip: tools "must check". A renamed field becomes a silent null in an agent loop. uv's refusal names the number, the supported set and two remedies. npm's best-effort read of `lockfileVersion: 99` reported a clean audit it never ran. | Feeding a captured sample with the marker set to `current + 1` makes the consumer exit non-zero, with both numbers and an `upgrade` or `downgrade` word in its message. | DET: fixture probe | MUST |
| JDOC-EVO-14 | UX-AGENT-05 covers class C readers. Make class D (multi-version wire) readers ignore unknown members too: no `deny_unknown_fields`, `extra="forbid"`, `JsonUnmappedMemberHandling.Disallow` or closed validation on those reader types. The exception is a class D document with a must-understand gate (JDOC-EVO-29). A gate is allowed only in the four cases of JDOC-EVO-30. | The reader cannot know the writer's version. Strict reading bricks older binaries on the next additive release (ocx `ocx_config/src/lib.rs:83-84`). | Static grep of files that hold class D reader types finds no strict switch. A fixture with `zz_future` added at every object level decodes. The same probe, run on class C reader types, reports under UX-AGENT-05. | DET: static parse + fixture probe | MUST |
| JDOC-EVO-15 | Pointer: JSCH-08 owns schema closure, including "never publish a closed output schema" and the golden-diff writer closure (D14). | - | See JSCH-08. | pointer | - |
| JDOC-EVO-16 | Treat adding a value to an output enum or union tag as additive only if the baseline declared that enum open: per-enum `x-<vendor>-enum` or `x-extensible-enum`, or a tool-wide open-enum sentence in the registry. Otherwise the addition is BREAKING. Exempt: a document whose marker bumps on every additive change and whose schema declares an extension slot. | Exhaustive readers crash on a value the contract never warned about. Held-out: SARIF and CycloneDX close their enums but bump the marker on every addition and offer `properties` slots, so their consumers never meet an unannounced value. | A new value in the diff requires the marker on the baseline node or the registry declaration. If neither exists, the finding is BREAKING. A registry entry `marker_bumps_on_additive = true` plus a declared extension-slot pointer exempts the document. | DET: schema diff | MUST |
| JDOC-EVO-17 | Make readers decode an unknown output enum value or union tag into an explicit unknown arm that keeps the raw string. Never crash on it, and never let it reach a success branch: the exit code decides success. This includes stream record `type` values: a consumer counts and skips an unknown record type, or passes its `message` through, and never aborts the stream. | `#[serde(other)]` and default-to-first-variant drop the value. An exhaustive `match` or `if/elif/else assert` crashes. ocx ADR: unknown status fails closed. Terraform tells consumers to show `@message` for unknown types. `cargo_metadata::Message` is `#[non_exhaustive]` with a `TextLine` catch-all. | A captured sample with each enum path set to `zz_future_value` decodes, keeps the raw string, and does not report success (ocx `synthetic_unknown_enum_value` pattern). A captured stream with one record's `type` set to `zz_future` completes. | DET: fixture probe (mutated sample) | MUST |
| JDOC-EVO-18 | Pointer: ARGS-VAL-17 owns closed flag value enums, and SEAM-05 owns closed env and config-file values (D15). The direction asymmetry with JDOC-EVO-17 stands. | - | See ARGS-VAL-17 and SEAM-05. | pointer | - |
| JDOC-EVO-19 | Classify every document the tool reads as A, A', B, C or D with the document-class test. Record the class and a skew sentence (who writes, who reads, how far apart their versions can be) in the spec or on the reader type. In Rust, DATA-FMT-04 (strict or tolerant, declared per type) is the mechanism of this decision. | Strictness chosen per attribute by reflex. A refactor removes a deliberate tolerance ban that has no stated reason. | Every document row in the spec, or every reader type, carries `class:` plus the skew sentence. | JUDGE: "document-class test". Who rewrites it? Can a newer writer reach an older reader? Who fixes a mistake? | SHOULD |
| JDOC-EVO-20 | Make class A readers reject an unknown member with the config-error exit (78, EX_CONFIG), naming the key, file and line. | A typo in a hand-written config that silently does nothing. | A fixture with one key renamed to `<key>x` exits 78, and stderr has `<key>x` and `:\d+`. | DET: fixture probe | MUST |
| JDOC-EVO-21 | Make the class A unknown-member error name the nearest valid key ("did you mean `clients`") when one is within edit distance 2. Otherwise list the valid keys. | A dump of 20 keys makes people and agents guess the repair. Both fleet tools dump the full list today, and so does ruff. | The typo fixture's stderr matches `did you mean .?<intended>`. | DET: fixture probe | SHOULD |
| JDOC-EVO-22 | Make class A' readers (human-written, read by several tool versions) ignore unknown members, warn once per key on stderr, and ship a strict lint (`<tool> config check --strict` or similar) that fails on them. | A' trades typo safety for fleet safety. Without the warning, the typo is silent (ocx `config.toml`, exit 0 on `defualt`). cargo's `unused manifest key` warning is the foreign precedent. | A fixture with `zz_future = 1` exits 0 and stderr matches `unknown .*zz_future`. The lint run exits non-zero. | DET: fixture probe | SHOULD |
| JDOC-EVO-23 | DATA-FMT-02/03 own the probe-first read and the newer-version refusal in Rust. Apply the same in every language: make class B readers probe the marker before parsing the rest, and refuse a newer marker with the config-error exit (78, EX_CONFIG) and "written by <tool> <ver>; upgrade <tool>". Unknown members at the current marker follow JDOC-EVO-31: refuse them, or round-trip them. | A version gate placed after the field parse reports "unknown field" instead of "upgrade". | A lock fixture at `current+1` exits 78, and stderr matches `newer\|upgrade`. | DET: fixture probe | SHOULD |
| JDOC-EVO-24 | Every other reader of authored or untrusted JSON uses the FAM-GATE-07 loader (`strict_loads` in `skills/clijson-reference/checks/`). Load every golden sample with it too. | RFC 8259 leaves duplicates undefined. Python, Node and jq keep the last value, while Go parsers keep the first (Bishop Fox). A schema validator never sees duplicates. npm silently takes the second `version` key in `package.json`. | Feeding `{"a":1,"a":2}` makes each reader exit non-zero with `duplicate`. A grep finds `json.load(`/`json.loads(` on authored input in a file that does not use the FAM-GATE-07 loader. | DET: fixture probe + grep | SHOULD |
| JDOC-EVO-25 | retired: never minted. The followup's `stream_start` header is JDOC-SHAPE-22's `start` record (X11). | - | - | - | - |
| JDOC-EVO-26 | retired: never minted. The followup's `stream_end` terminal record and truncation rule are JDOC-SHAPE-22's `end` record (X11). | - | - | - | - |
| JDOC-EVO-27 | Make a stream that a consumer may join mid-way (watch, follow, tail, event feed) put `schema_version` on every record and declare a resume cursor key in its schema. Such a stream is exempt from JDOC-SHAPE-22's `start` and `end` records. Treat a `--follow` run of a finite job as the joinable form. | A late joiner never sees a header. Kubernetes carries the shape in each object's `apiVersion` and the resume point in `resourceVersion` bookmarks. | Start the stream, drop the first line, and feed the rest to the consumer: it parses every record and refuses a record whose marker is outside its supported set. The stream's schema declares a cursor property. | DET: fixture probe + schema lint | SHOULD |
| JDOC-EVO-28 | When a family stream gains optional behaviour (new record types, resumability), name it in a `capabilities` array of strings on the JDOC-SHAPE-22 `start` record. Consumers feature-test the array and ignore unknown names. Keep `schema_version` for breaks only. | Claude Code's stream docs: "Check it to feature-detect instead of comparing version strings, and ignore values you don't recognize". LSP negotiates capabilities with no version handshake. | Schema lint: `capabilities` is `array` of `string` with no closed `enum`. Fixture: add `zz_future` to a captured `start` record's `capabilities`, and the consumer still succeeds. | DET: schema lint + fixture probe | SHOULD |
| JDOC-EVO-29 | Shape a must-understand gate as the `schema_version` integer plus a `requires` array of lowercase feature names, omitted when empty. Introducing `requires` into a document bumps `schema_version` once. In a signed or hashed document, `requires` is inside the protected content. A reader checks `requires` right after the marker and before any other key. An unknown entry exits with the config-error exit (78, EX_CONFIG), names every unknown entry and says `upgrade <tool>`. Keep an existing spelling (grim `requires-features`). | git ignores `extensions.zzfuture` at `repositoryformatversion=0` and is fatal at 1, so a fine gate needs the coarse bump that turns it on. JOSE `crit` must be in the protected header, and `[]` is forbidden. A late check reports "unknown field" instead of "upgrade". | Fixture `requires: ["zz_future"]` at the current marker: exit 78, stderr has `zz_future` and `upgrade`. A sample with `requires: []` fails the sample lint. Schema diff: a newly added `requires` property is BREAKING and needs a bump. A fixture with no `requires` and a `zz_future` member still decodes (JDOC-EVO-14). | DET: fixture probe + JSON sample lint + schema diff | SHOULD, pinned (`requires`) |
| JDOC-EVO-30 | Add a must-understand gate only when skipping a member would (1) change effects (writes, installs, permissions), not display, (2) lose the member on a rewrite that cannot preserve it, (3) break a signature or hash over the members, or (4) narrow a security or policy decision. In every other case the member is plain additive, and a gate is a defect. | Over-gating forces upgrades for skippable data: git advises version 0 when no extension is used. Under-gating loses data (git: "actually losing data") or misapplies policy. | Reviewer applies the heuristic to every `requires` entry and to every class D reader that is not tolerant. | JUDGE: "skip test". Suppose an old reader skips this member and carries on. Can you name one concrete wrong result (file written wrong, permission widened, signature accepted for content it did not cover, member lost on save)? If yes, gate it. If the only loss is a display line, do not. | SHOULD |
| JDOC-EVO-31 | Make a reader that writes the document back either preserve unknown members (a flatten-into-map or `toml_edit`-style document model) or refuse them. Never drop one silently. A signed or hashed document always preserves. | Measured: `cargo add` dropped an unknown `[zz_future]` table from `Cargo.lock` with no error. TUF requires unknown data to be preserved and hashed. | Load and save a fixture with `zz_future` added, with no semantic change. Compare input and output as parsed values, not bytes. An empty diff passes. A non-empty diff passes only if the load exited non-zero. | DET: fixture probe (round trip) | SHOULD |

Dropped or routed during the merges:
- JSON Lines header versioning (sub-file 1 rule 4) went to JDOC-SHAPE in wave 1 for lack of a primary source. The followup found one (Terraform machine-readable UI). JDOC-SHAPE-22 owns the framing (X11), and JDOC-EVO keeps only 27 and 28.
- `$id` carries the major (sub-file 1 rule 18) is routed to JSCH (M171).
- The CLI flag deprecation window and stderr warning (sub-file 1 rule 14) are routed to ARGS-EVO.
- The serde `flatten` plus `deny_unknown_fields` rule (sub-file 2 rule 15) is already owned by DATA-FMT-04.
- `#[serde(other)]` usage (sub-file 2 rule 11) becomes an implementation note under JDOC-EVO-17.
- The per-class fixture set (sub-file 2 rule 16) is folded into the verification of 20-23.
- The policy comment (sub-file 2 rule 17) is folded into 19.
- Schema closure as a judgment (sub-file 2 rule 18) is folded into JSCH-08 (D14) and 19.
- The lock-marker-equals-`$id` rule (sub-file 1 rule 17) is dropped (C5).
- Reader-side "ignore unknown fields" for class C consumers is UX-AGENT-05. JDOC-EVO-14 adds the class D scope and the source-level probe (S10).
- Wave 2: JDOC-EVO-15 is a pointer to JSCH-08 (D14). JDOC-EVO-18 is a pointer to ARGS-VAL-17 and SEAM-05 (D15). The followup's JDOC-EVO-25 and -26 are never minted (X11). The duplicate-key loader belongs to FAM-GATE-07 (D7).

## Deterministic checks

Inputs common to all probes:
- `vocabulary.toml` (X18): declared document classes, `key_order`, the open-enum declaration, `marker_bumps_on_additive` with an extension-slot pointer, the borrowed-standard allowlist, and output modes.
- `exemptions.toml` (FAM-GATE-05) for JDOC-EVO findings, the FAM-GATE-14 contract manifest (`direction`, `reader = "strict" | "tolerant"`), and `ledger.toml` (`[[break]]` entries with `kind = breaking|semantic|doc`, plus unmarked-document entries with a removal release).
- Captured samples: `<tool> <cmd> --format json` stdout, including empty and error paths, and captured streams.
- Published schemas, and the last-release baseline schema directory.

Every probe loads JSON through the FAM-GATE-07 loader. A finding line uses the family format `path[:line]: JDOC-EVO-NN (SEV): message`. In JSON mode it is a finding record inside a `{schema_version, findings}` document. A foreign tool's hit is an INFO line (G1). A cell that needs a registry the tool lacks prints `did-not-run: JDOC-EVO-NN (registry)` (FAM-GATE-02).

### The classification table `schema_diff.py` implements

| Change | OUT (class C, D) | IN, tolerant reader (A') | IN, strict class A | IN, class B |
|---|---|---|---|---|
| Add optional member | additive | additive | additive | BREAKING with `reader = "strict"` (bump, EVO-07); additive with `reader = "tolerant"` and a passing EVO-31 round trip |
| Add required member | additive | BREAKING | BREAKING | BREAKING |
| Add `requires` (gate) property | BREAKING (EVO-29: bump once) | BREAKING | BREAKING | BREAKING |
| Add enum value or union tag | additive iff declared open in baseline, or the document is exempt (EVO-16), else BREAKING | additive | additive | BREAKING |
| Remove member | BREAKING | additive | BREAKING (old files refused) | BREAKING |
| Rename, or move between objects or union arms | BREAKING | BREAKING | BREAKING | BREAKING |
| Retype, or narrow an integer width | BREAKING | BREAKING | BREAKING | BREAKING |
| Widen type (integer to number) | BREAKING (typed consumers) | additive | additive | additive |
| Key now omitted where always present | BREAKING | n/a | n/a | n/a |
| Key now emitted where omitted | additive | n/a | n/a | n/a |
| `null` to absent, or the reverse | BREAKING | BREAKING | BREAKING | BREAKING |
| Enum value removed | BREAKING | BREAKING | BREAKING | BREAKING |
| Change a default of an input member | n/a | BREAKING (AIP-180) | BREAKING | BREAKING |
| Tighten a constraint (`pattern`, `minimum`, `maxLength`) | additive | BREAKING | BREAKING | BREAKING |
| Widen a constraint | BREAKING if consumers relied on the bound | additive | additive | additive |
| Meaning, unit or id-format change, same schema | BREAKING via `semantic` ledger entry (EVO-06, judgment) | same | same | same |
| `description` reworded, meaning kept | none (`doc` ledger line optional) | none | none | none |
| New root or command | additive, `const == 1` (EVO-09) | - | - | - |
| Removed root or command | BREAKING (nothing to bump: ledger entry required) | - | - | - |
| Content under an opaque marker (`x-ocx-opaque`) | not compared | - | - | - |

Sources: [AIP-180](https://google.aip.dev/180), [cargo metadata](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html), [pip report](https://pip.pypa.io/en/stable/reference/installation-report/), [Kubernetes deprecation policy](https://kubernetes.io/docs/reference/using-api/deprecation-policy/), [protobuf dos and don'ts](https://protobuf.dev/best-practices/dos-donts/), [uv lock source](https://github.com/astral-sh/uv/blob/main/crates/uv-lock/src/lock/mod.rs), [git repository-version](https://git-scm.com/docs/repository-version), the ocx ADR "Versioning and the bump rule", and conflicts C2 and C7.

### Group 1: JSON sample lint (`json_sample_lint.py`)

**JDOC-EVO-01 (marker presence, type, position)**
- Inputs: captured samples and streams, `key_order`, the document classes, and the borrowed-standard allowlist from `vocabulary.toml`.
- Algorithm: parse with `object_pairs_hook=list` (stream: line 1 only, or every line when the registry marks the stream joinable). Fail (MUST) if the top level is not an object, if `schema_version` is absent, or if its value is not an `int` (a `bool` also fails) or is below 1. Then, unless `key_order = "sorted"`, fail (SHOULD) if `pairs[0][0] != "schema_version"`. Skip documents the registry marks class A or A'.
- Findings: `out/status.json: JDOC-EVO-01 (MUST): schema_version is "1" (string), expected integer`. `out/status.json: JDOC-EVO-01 (SHOULD): root key 1 is "items", expected "schema_version"`.
- Known false positives: documents of a borrowed standard (OCI manifests) and grandfathered markers. Suppress both through the allowlist, never inline. Commands with output mode `empty`, `passthrough` or `shell_stream` print no document and are skipped by output mode.

**JDOC-EVO-04 (contract map)**
- Inputs: `<tool> version --format json`, plus the command list from the help walk.
- Algorithm: assert `contract` is an object. Every command that accepts `--format` is a key of `contract.commands`, or its root is a key of `contract.reports`. Each value equals that command's sample `schema_version`.
- Finding: `contract.commands: JDOC-EVO-04 (SHOULD): "search" emits schema_version 2, map says 1`.
- Known false positives: a command that never emits a report (output mode `empty`) is listed by the help walk. Skip it by output mode. A tool with no machine-readable description gets N/A, plus the family-admission finding.

**JDOC-EVO-08 (undeclared dual emit)**
- Algorithm: within each object of each sample, normalise sibling string values (strip a leading `<algo>=` prefix, lowercase, remove `-`, `_`, `:` and spaces). Fail on two sibling keys, or a key and a nested `<key>.<algo>` leaf, with equal normalised values when neither key is `deprecated: true` in the schema.
- Finding: `out/inspect.json#/installed/0/archive_info: JDOC-EVO-08 (SHOULD): "hash" and "hashes.sha256" carry one value; mark one deprecated`.
- Known false positives: two keys that are equal by coincidence (`name` and `display_name` on a simple package). Exempt per key pair in `exemptions.toml`.

**JDOC-EVO-29 (gate list never empty)**
- Algorithm: fail when a sample carries `requires` (or the registry's grandfathered spelling) as an empty array.

### Group 2: schema lint (`schema_lint.py`)

**JDOC-EVO-02 (const pin)**
- Algorithm: resolve `properties.schema_version`, following `$ref` and wrapper `allOf`. Fail unless `type == "integer"` and `const` is an integer >= 1. Fail on `format`, `minimum`, or a string type. For a registry-declared borrowed standard, resolve the standard's own marker key instead and pass on a `const`, a one-member `enum`, or (draft-04, which has no `const`) equal `minimum` and `maximum` (OCI image manifest `schemaVersion`).
- Finding: `errors.json: JDOC-EVO-02 (SHOULD): schema_version is {"type":"integer","format":"uint32","minimum":0}; pin with const`.
- Known false positives: a schema shared by several versions on purpose (a reader schema that accepts V3 and V4) carries `enum: [3,4]`. Accept an integer `enum` when the registry marks the document class B.

**JDOC-EVO-08 (deprecation marking, both directions)**
- Algorithm: every property with `deprecated: true` needs a `description` matching `(?i)^\[?deprecated\]?[:.]? .*(use|instead)`. Every property whose `description` matches `(?i)^\[?deprecated\]?[:.]?\s` needs `deprecated: true`.
- Known false positives: a field deprecated with no replacement. Accept `Deprecated: no replacement (<reason>)` through an exemption row.

**JDOC-EVO-15**: pointer. The closure walk runs under JSCH-08.

**JDOC-EVO-27 (resume cursor)**
- Algorithm: a stream schema the registry marks joinable declares a cursor property named in `vocabulary.toml`. Fail when it is absent.

**JDOC-EVO-28 (capabilities open)**
- Algorithm: if the `start` record's schema declares `capabilities`, it is `{"type":"array","items":{"type":"string"}}` with no `enum` on the items.

### Group 3: schema diff (`schema_diff.py`)

- Inputs: the baseline (last release tag, not main), the head schema, the ledger, the registry classes and the FAM-GATE-14 manifest (`reader`).

**JDOC-EVO-05, 07, 09, 10, 16, 29 (classification and bump arithmetic)**
- Algorithm:
  1. Pair roots by name. Walk properties and classify each finding with the table above, using the document's class column and, for class B, its declared `reader`.
  2. For each root, `expected = baseline_const + (1 if any BREAKING finding or a semantic ledger entry for it)`. Fail if `head_const != expected`.
  3. Fail on a BREAKING finding without a ledger entry. Fail on a ledger entry without a finding (stale).
  4. For an unmarked document (EVO-10), require a ledger entry with a removal release, skip the arithmetic, and fail on any BREAKING finding not ledgered as an intentional new-key replacement. Fail when head is at or past the removal release and the document is still unmarked. Fail on a new root that has no marker.
  5. EVO-16: a new enum value is additive only if the baseline node carries the open marker, the registry has `open_enums = true`, or the registry declares `marker_bumps_on_additive = true` with an extension slot.
  6. EVO-09: a new root needs `const == 1`. A root that gains a marker needs 1, or 2 if a BREAKING finding exists.
  7. EVO-07: a class B root with `reader = "tolerant"` classifies an added optional member as additive only when the EVO-31 round-trip fixture for that document exists and passes.
  8. EVO-29: an added `requires` property is BREAKING.
- Finding: `reports.json#/$defs/StatusRoot: JDOC-EVO-05 (MUST): BREAKING (retype status: string->object) without bump; baseline 1, head 1`.
- Known false positives and misses: semantic changes are invisible (EVO-06 covers them). A rename shows as one removal plus one addition, which is correct. A schemars or generator upgrade that rewrites structure without changing instances: answer it with a `doc` ledger entry. Reordered `oneOf` arms produce noise. Pair arms by their `type` const, not by index.

**JDOC-EVO-08 (removal and reuse)**
- Algorithm: a property removed since the baseline must have been `deprecated: true` there, or the root must bump. Build `removed[]` from ledger breaks of the removal class. Fail when an added property or enum value is in `removed[]`.

### Group 4: binary help walk (`surface_dump.py` output, read by the lint)

**JDOC-EVO-11 (pin flag)**
- Algorithm: if the surface contains `--format-version`, run `<cmd> --format json --format-version 999`. Assert an exit in the usage class (FAM-VOC-10) and an error document naming the supported set. Fail on the lookalikes `--schema-version`, `--api-version` and `--json-version` anywhere.
- Known false positives: a tool that pins an input format (`--format-version` on an import command). Exempt it by registry entry.

**JDOC-EVO-18**: pointer. The `zz_bad` flag probe runs under ARGS-VAL-17, and the env and file probe under SEAM-05.

### Group 5: fixture probes (run the reader on planted documents)

- The probes generate fixtures from one real document of the class, which the registry points to. Each probe declares the exit code it expects.

| Rule | Planted mutation | Pass condition |
|---|---|---|
| JDOC-EVO-13 | `schema_version` set to `current+1` in a captured sample | consumer exits non-zero, and stderr has both numbers plus `upgrade` or `downgrade` |
| JDOC-EVO-14 | key `zz_future` added in every object (class D; class C reports under UX-AGENT-05) | decode succeeds, same branch as the unmutated sample |
| JDOC-EVO-17 | every enum path from the schema set to `zz_future_value`; in a stream, one record's `type` set to `zz_future` | decode succeeds, raw value kept, result not reported as success; the stream consumer reaches `end` |
| JDOC-EVO-20 | first key renamed to `<key>x` (class A) | exit 78, `<key>x` and `:\d+` in stderr |
| JDOC-EVO-21 | same fixture, with a known intended key | `did you mean .?<key>` in stderr |
| JDOC-EVO-22 | `zz_future = 1` (class A') | exit 0, one `unknown .*zz_future` warning on stderr. The strict lint exits non-zero |
| JDOC-EVO-23 | marker `current+1` (class B) | exit 78, `newer\|upgrade` in stderr |
| JDOC-EVO-24 | `{"a":1,"a":2}` at the root of an authored JSON input | non-zero exit, `duplicate` in stderr. Every golden loads under the FAM-GATE-07 loader |
| JDOC-EVO-27 | first line of a captured joinable stream dropped; one record's marker set to `current+1` | every other record parses; the out-of-set record is refused with both numbers |
| JDOC-EVO-28 | `zz_future` appended to `capabilities` on the `start` record | consumer succeeds, same branch |
| JDOC-EVO-29 | `requires: ["zz_future"]` at the current marker | exit 78, stderr has `zz_future` and `upgrade`, and no other key was acted on |
| JDOC-EVO-31 | `zz_future` member added (class B, and every signed document); load then save | parsed-value diff empty, or the load exited non-zero |

Finding: `fixtures/ocx.lock+zz: JDOC-EVO-23 (SHOULD): exit 78 but stderr lacks newer|upgrade`.

Known false positives:
- A TOML reader that rejects a duplicate key through the parser, not through the tool, is a pass.
- A diagnostic command (ocx `status`) may exit 0 while reporting the failure in JSON (`lock.error`). Declare such commands in the registry and check the JSON field instead.
- JDOC-EVO-31 on a canonicalising writer: key reordering is not a diff, because values are compared parsed.

### Group 6: grep and static parse

**JDOC-EVO-14**
- Inputs: the files that hold class D reader types (class C reader types for UX-AGENT-05). A type is tagged by a `class: C|D` doc line, or listed in the registry.
- Algorithm: grep for these patterns:
  - `deny_unknown_fields`
  - `extra\s*=\s*['"]forbid`
  - `JsonUnmappedMemberHandling\.Disallow|UnmappedMemberHandling\s*=`
  - `additionalProperties"?\s*:\s*false` inside reader-model code
- Any hit fails unless the same type documents a must-understand gate (JDOC-EVO-29).
- Known false positives: test-only strict instruments (CS-JSON-13 uses `Disallow` in tests on purpose). Exclude `tests/`. The ocx `config_why` style seeds are in-memory types with no class.

**JDOC-EVO-24**
- Algorithm: in Python, `json\.loads?\(` in a file that reads authored or untrusted input and does not import the FAM-GATE-07 `strict_loads`.
- Known false positives: parsing the tool's own trusted subprocess output (class C), where last-wins is harmless. Exempt through the class.

**JDOC-EVO-12**
- Algorithm: the stability page contains `(?i)exit codes?.{0,80}JSON|JSON.{0,80}exit codes?`, and a heading or sentence matching `(?i)experimental`.
- Known false positives: a tool that states the contract in its README instead. Point the registry at the right page.

## Applied to the fleet

Evidence comes from the grounding audits (2026-12-11; ocx HEAD `fae8ca750`, grimoire HEAD `9d4f4462`) unless a file path is given. "Scripts" means the catalog's `skills/*/checks/*.py`.

| Rule | ocx | grim | Scripts and other fleet tools | Verdict |
|---|---|---|---|---|
| 01 marker | Satisfies: 62/62 report roots led by `schema_version` (json-output-contracts 1.2). Violates in execution-record: `schemaVersion: "1"` is a string (json-file-formats 3b) | **Violates:** 0/31 reports carry a marker. `context.version` is the tool version | **Violates:** scripts emit `schema_version` in 0/14 JSON emitters and print a bare array in 10 (scripts-and-secondary-clis smell 3). indexer mixes `schema` (6 sites) and `schema_version` (2). index `format_version` and lock `lock_version` are grandfathered | violated |
| 02 const pin | Satisfies on 62 report roots. **Violates** in `errors.json`: `integer, uint32, minimum 0` | n/a (no report schema) | url-index and plan: not measured | violated (now SHOULD) |
| 03 shape vs tool version | Satisfies: consumers use the `contract` map (CS-JSON-10, ocx-mirror) | **At risk:** the only version a consumer can see is `context.version` (tool release) | - | new commitment |
| 04 per-root plus map | Satisfies: `ocx version` prints `contract: {errors, commands, reports}` | No map. Becomes due once grim adopts markers | ocx-mirror `plan` at v5 is a single root, so per-document is fine | satisfied (ocx) |
| 05 two-way bump gate | Satisfies: `compat_gate.rs` with 78 `[[break]]` entries, and stale entries fail | **Violates:** no differ. Shapes are pinned by example tests only (json-output-contracts 2.4) | Scripts: none. index: fixture validation only, no differ | violated |
| 06 semantic test | Satisfies by mechanism: ledger kind `semantic` | No ledger | - | new commitment (grim) |
| 07 class B bump or preserve | Satisfies: the lock went V3 to V4 when entries gained `declared` (`ocx_project/src/lock.rs:36-42`), and the reader is strict | Unmeasured: `grimoire.lock` is at 1 and its strict reader refuses added members, so each added member needs a bump | - | new commitment |
| 08 deprecation marking | No `deprecated` field instance (topic map M162) | none | none | new commitment |
| 09 start values | Satisfies (ocx convention) | Due on adoption: start at 1 unless shapes break (C4) | Scripts start at 1 | new commitment |
| 10 unmarked migration period | n/a | **Violates:** no ledger entry with a removal release, and condition 3 fails: the doctrine exists (`stability.md:100-135`) and consumers detect older tools by always-present `null`, but no golden-schema gate exists | indexer `views/types.ts:89` "additive-only" without a gate also violates | violated |
| 11 pin flag | Satisfies: deferred deliberately with a recorded trigger (ADR) | Not shipped | No `--schema-version` or `--api-version` anywhere | satisfied |
| 12 stability statement | Satisfies: ADR scope says plain text is outside the contract | Satisfies: `stability.md` about line 683, with hooks and NDJSON named experimental | Scripts: no statement | new commitment (scripts) |
| 13 consumer refuses major | Satisfies: ocx-mirror spawns ocx at 6 sites with a lockstep gate. CS-JSON-10 handshake | Consumers (vscode, grim-gui) not measured | Catalog consumers of tool JSON not measured | new commitment |
| 14 tolerant D readers | Satisfies: `ocx_config/src/lib.rs:83-84`, `ocx_index/src/wire.rs:72`, conformance `synthetic_unknown_property` | Satisfies for registry data: `catalog/index_source.rs:51-55` and `catalog/registry_catalog.rs:82` are lenient with skew comments. The packed `mod.toml` is strict by design, behind a `requires-features` must-understand gate (`oci/mod_manifest.rs:7-14`), which is the allowed exception | index Rust reader tolerant | satisfied |
| 15 | pointer (JSCH-08 fleet row) | - | - | - |
| 16 enum addition needs a baseline declaration | Satisfies: 54 `x-ocx-enum` markers plus 15 `x-ocx-unknown-variant` arms | Partial: per-enum prose ("a later grim may add a slug", json-interface.md:821, 938) but no machine marker, so the differ cannot decide | - | violated (grim, machine-checkable form) |
| 17 unknown-arm readers | Satisfies: `Unknown(String)` arms, conformance `synthetic_unknown_enum_value` and `synthetic_unknown_union_tag` | grim emits enums and has 0 catch-alls, which is fine for a writer. Its own consumers are not measured | - | new commitment (consumers) |
| 18 | pointer (ARGS-VAL-17, SEAM-05 fleet rows) | - | - | - |
| 19 class declaration | Partial: skew comments on `ocx_config` and `ocx_index`, but no class table | Partial: skew comments on catalog readers | none | new commitment |
| 20 class A strict | Satisfies: `ocx.toml` exits 78 on `[toosl]` (sub-file 2, experiment table) | Satisfies: `grimoire.toml` exits 78 on `clinets` | - | satisfied |
| 21 nearest-key suggestion | **Violates:** `expected one of ...` dump | **Violates:** dump plus generic "check for a typo" | - | violated |
| 22 class A' warning and lint | **Violates:** `config.toml` typo is silent with exit 0 (the source comment admits the cost) | n/a (no A' file) | - | violated |
| 23 class B probe first and upgrade hint | Satisfies at HEAD: `lock.rs:59-79,568-577` (C6). An unknown member at the current version reports a generic "invalid TOML" | Satisfies: "this lock needs a newer grim ... written by grim 0.17.1" | - | satisfied |
| 24 strict loader | TOML readers reject duplicates (exit 78) | TOML readers reject duplicates (exit 78) | **Violates:** 26 check scripts call `json.load`/`json.loads`, and 0 use `object_pairs_hook` or the FAM-GATE-07 loader (`git grep`, 2026-12-11) | violated |
| 25, 26 | retired | - | - | - |
| 27 joinable streams | No joinable JSON stream found | NDJSON progress events are experimental. Not measured | - | not measured |
| 28 stream capabilities | No stream | Not measured | - | not measured |
| 29 gate shape | n/a (no gate) | Partial: `mod.toml` `requires-features` is the gate (grandfathered spelling). Its refusal wording and whether its introduction bumped a marker are not measured | - | not measured |
| 30 skip test | n/a | `mod.toml` gate covers install layout, which is case (1) | - | satisfied by reading |
| 31 preserve or refuse | Satisfies by refusal: `ocx.lock` reader is strict | Satisfies by refusal: `grimoire.lock` reader is strict | Foreign contrast: cargo drops `[zz_future]` on `cargo add` | satisfied |

Net:
- **ocx** is the reference implementation. It has three small violations: the `errors.json` const pin (now SHOULD), the execution-record string marker, and the silent A' typo.
- **grim** has a correct reader-strictness design. It violates the versioning half: no marker, no ledger entry for the unmarked period, no gate, and no machine-readable enum openness. S9 removes the option of staying unmarked for good.
- **The catalog's own scripts** fail the basics: marker, object root and duplicate-safe loading. The topic map already requires them to dogfood before the skills ship.

## AI-agent failure modes

Ranked by how often they bite. The rank combines the fleet evidence count with how reliably an unprompted agent produces the mistake.

| Rank | Class (mechanism) | Typical mistakes | Caught by |
|---|---|---|---|
| 1 | **Strictness by reflex.** "Strict is safer" applied per attribute. | `deny_unknown_fields` or `extra="forbid"` on every model. `additionalProperties:false` because it looks tidy. An exhaustive typed model generated from the schema for a consumer. Reading a closed schema as "the reader is strict". | EVO-14 grep plus the `zz_future` fixture. JSCH-08 schema lint |
| 2 | **Version by imitation.** The marker is copied from the neighbouring tool. | `version`, `schemaVersion`, `format_version` or `schema`. The string `"1"`. Terraform's `ui: "1.0"` stream header. A nested marker. A bare-array root. The tool's semver written into the marker. | EVO-01 sample lint. EVO-02 schema lint |
| 3 | **Unchecked consumer.** The output is parsed as though it never changes. | No marker check (the cargo `jq .packages` habit). Finding the marker by position in a sorted document. Branching on `--version` text. Scraping text tables instead of `--format json`. | EVO-13 marker+1 fixture. EVO-03 judgment. EVO-12 statement |
| 4 | **Bump miscalibration.** No model of which change is breaking. | A bump on every added field. An in-place rename "for consistency". A retype from scalar to object. Removing a deprecated field in a minor release. Changing a unit and keeping the key. Emitting a new key beside the old one with no deprecation mark. | EVO-05 differ. EVO-08 baseline check and dual-emit probe. EVO-06 "same key, same bytes, same meaning" |
| 5 | **Enum direction inverted.** One enum policy applied to both directions. | An exhaustive `match` or `if/elif/else assert` over a status or a stream record `type`, which crashes on a new value. `#[serde(other)]` called open, which loses the value. An unknown status mapped to success. An "open" input enum that swallows typos. | EVO-17 mutated sample. EVO-16 differ. ARGS-VAL-17 flag probe |
| 6 | **Lossy tolerant rewrite.** A tolerant reader on a file the tool writes back. | serde defaults on a lock reader, then a rewrite that drops a newer member (cargo does this). Hand-editing `ocx.lock` or `grimoire.lock` instead of regenerating. Treating exit 0 from `ocx status` as "lock fine" while `lock.error` is set. | EVO-31 round-trip fixture. EVO-23 fixture. EVO-07 bump |
| 7 | **Gate by reflex, or gate removed as clutter.** No model of when must-understand applies. | A `requires` list on display-only data. An empty `requires: []`. Removing a gate key during a cleanup. Adding `requires` with no marker bump, so older readers ignore it (git v0). | EVO-30 skip test. EVO-29 fixture, sample lint and schema diff |
| 8 | **Parser trust.** The parser is assumed to be the contract. | `json.loads` on authored JSON: duplicates collapse to the last value. Treating the schema as a duplicate-key defence. | EVO-24 fixture plus grep (FAM-GATE-07 loader) |
| 9 | **Contract overclaim or leak.** | A stability doc that promises text output. A deprecation warning written into the stdout JSON. A spec line "readers should be lenient" with no MUST-ignore rule. | EVO-12 grep. The stdout single-document rule (ux-agent-interfaces). A grep of the spec for `lenient\|liberal` without `MUST ignore` |

Stream truncation (a `for line in proc.stdout` loop that treats a clean exit as success, and `jq` printing a prefix before its one parse error) is owned by JDOC-SHAPE-22's `end` record and truncation probe.

## Open questions

Decisions for a human:
1. **grim migration release.** S9 settles the direction: grim adopts `schema_version: 1` on all 31 reports, which is additive under C4 and needs no shape change. Until then, the unmarked reports need a ledger entry with a removal release and the golden-schema gate (EVO-10 condition 3). That gate first needs report schemas, because the `JsonSchema` derive count in `src/api/` is 0. The grim owner picks the removal release.
2. **ocx `config.toml` (A').** Should it gain a stderr warning per unknown key and a `config check --strict` lint (EVO-22), or should the silent-typo cost stay accepted, with an exemption?
3. **The ocx execution-record marker** is a string `"1"` under `schemaVersion`. Fix it at the next bump of that kind, or declare the document a borrowed ECS/OTel format (G1, JDOC-EVO-02 borrowed clause)? The ECS spec read so far defines no such marker, so the borrowed reading is weak.

Subareas that deserve another research round: none for this topic. Wave 2 answered the must-understand and stream questions, and the open points are recorded as documented gaps in Verdict item 10.

## Sub-artifacts

- [version-marker-and-bump-policy.md](jsonspec-versioning-and-evolution/version-marker-and-bump-policy.md): marker name, type, position and granularity; the bump classification table; consumer algorithm; pin flag; unversioned tools; deprecation; stability statement; fleet marker measurements.
- [reader-strictness-and-open-enums.md](jsonspec-versioning-and-evolution/reader-strictness-and-open-enums.md): document-class test and table; tolerant vs strict doctrines (RFC 9413, Fowler, I-JSON); open vs closed enums; duplicate keys; library switches; measured reader reactions of ocx 0.6.8 and grim 0.16.0.
- [followup-streams-and-must-understand.md](jsonspec-versioning-and-evolution/followup-streams-and-must-understand.md): survey of 14 JSON Lines streams (version signal, end record, truncation); measured truncation with `jq` and `json.loads`; must-understand gates in PNG, JOSE `crit`, git, OCI, TUF, Cargo.lock, uv.lock and npm, with measured gate probes.
- Wave 2 decisions: [clijson-conflicts.md](clijson-conflicts.md), section "Instructions per topic" › JDOC-EVO. Held-out evidence: [clijson-heldout/json-documents.md](clijson-heldout/json-documents.md), [clijson-heldout/json-schemas.md](clijson-heldout/json-schemas.md).
- Grounding: [clijson-audit/json-output-contracts.md](clijson-audit/json-output-contracts.md), [clijson-audit/json-file-formats-and-schemas.md](clijson-audit/json-file-formats-and-schemas.md), [clijson-audit/config-inventory.md](clijson-audit/config-inventory.md), [clijson-audit/scripts-and-secondary-clis.md](clijson-audit/scripts-and-secondary-clis.md), [clijson-topic-map.md](clijson-topic-map.md).

## Key sources

- https://developer.hashicorp.com/terraform/internals/json-format: Terraform `format_version` and the two-sentence consumer rule (ignore unknown properties, reject an unsupported major).
- https://developer.hashicorp.com/terraform/internals/machine-readable-ui: the only surveyed stream with a version header record; `@message` fallback for unknown types.
- https://doc.rust-lang.org/cargo/commands/cargo-metadata.html: cargo `--format-version` and its published list of non-breaking changes (fields, enum values).
- https://pip.pypa.io/en/stable/reference/installation-report/: pip report `version`, bumped only on incompatible change; "tools must check".
- https://google.aip.dev/180: AIP-180 backwards compatibility (rename = remove + add, default change, no new required input fields, oneof moves).
- https://kubernetes.io/docs/reference/using-api/deprecation-policy/: field and enum-value retention until the version is removed; deprecation warnings.
- https://kubernetes.io/docs/reference/using-api/api-concepts/: watch resume through `resourceVersion` and bookmarks; `fieldValidation` Ignore/Warn/Strict.
- https://protobuf.dev/best-practices/dos-donts/: never reuse a removed tag; reserve removed names.
- https://protobuf.dev/programming-guides/enum/: open vs closed enum semantics and why closed enums misbehave.
- https://www.rfc-editor.org/rfc/rfc9413.html: RFC 9413 (2023): tolerance only as a specified extension rule; protocol decay.
- https://www.rfc-editor.org/rfc/rfc7493.html: I-JSON: MUST ignore unrecognised members; MUST NOT duplicate names.
- https://www.rfc-editor.org/rfc/rfc7515#section-4.1.11: JOSE `crit`: protected, never empty, mandatory to implement.
- https://www.rfc-editor.org/rfc/rfc8259.html#section-4: duplicate-name behaviour is "unpredictable".
- https://git-scm.com/docs/repository-version: version 1 turns on `extensions.*`; an unknown extension "MUST NOT proceed".
- https://github.com/astral-sh/uv/blob/main/crates/uv-lock/src/lock/mod.rs: uv `version` (breaking) against `revision` (additive, never gates).
- https://theupdateframework.github.io/specification/latest/: TUF: preserve unknown data and include it when hashing.
- https://code.claude.com/docs/en/headless: stream-json `capabilities` feature detection and the `result` terminal record.
- https://bishopfox.com/blog/json-interoperability-vulnerabilities: first-key vs last-key parsers as an exploit class (2021).
- https://github.com/SchemaStore/schemastore/blob/master/CONTRIBUTING.md: no default `additionalProperties:false` on shared schemas.
- https://raw.githubusercontent.com/oasdiff/oasdiff/main/docs/EXTENSIBLE-ENUM.md: `x-extensible-enum`; response-enum additions are safe only when marked.
- https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html: open vs closed content model decides the compatibility direction.
- https://serde.rs/container-attrs.html: `deny_unknown_fields` cannot be combined with `flatten` (serde 1.x, as of 2026-12).

## Revision log

2026-12-11, wave 2. Sources: clijson-conflicts.md (critic), the streams and must-understand followup, and the held-out DOC and SCH reports.

- Added the G1 Scope paragraph and the exit-label sentence (G1, G2, X2).
- JDOC-EVO-01: name and integer type stay MUST, and position becomes a pinned SHOULD with a `key_order = "sorted"` exemption (X17). Added the machine-written scope (SCH U12), the serde rename sentence (S32) and the stream `start`-record clause (followup sharpening, under X11).
- JDOC-EVO-02: MUST to SHOULD (MUST budget). Added the borrowed-standard `const` or one-member `enum` clause (SCH FP11, D5).
- JDOC-EVO-03: rationale cites Claude Code's version-plus-capabilities split (followup). Rule unchanged.
- JDOC-EVO-04 and -10: added the N/A clause for tools with no machine-readable description (DOC U13).
- JDOC-EVO-06: rationale adds cargo's `package_id` meaning change (followup F3). Rule unchanged.
- JDOC-EVO-07: replaced the class B clause. Bump on refusal or misreading. A round-tripping reader makes an added member additive, with an optional `revision` (followup sharpening, uv and cargo measurements). The probe now reads the FAM-GATE-14 `reader` declaration.
- JDOC-EVO-08: the prefix check is now the SCH U18 regex. Added the reverse direction (SCH new class 4) and the dual-emit sample probe (DOC C4).
- JDOC-EVO-10: replaced with the S9 migration-period text. It never licenses a new unmarked document, and it now covers legacy bare-array roots (DOC F4).
- JDOC-EVO-11: usage exit rewritten with the G2 phrase.
- JDOC-EVO-13: look the marker up by name, not by position (X17). The error now names a remedy (followup).
- JDOC-EVO-14: now opens "UX-AGENT-05 covers class C readers" and binds class D (S10). The exception now cites -29 and -30 (followup).
- JDOC-EVO-15: now a pointer to JSCH-08 (D14). Probe removed from group 2.
- JDOC-EVO-16: added the exemption for a marker that bumps on every addition plus an extension slot (SCH FP5).
- JDOC-EVO-17: extended to stream record `type` values (followup).
- JDOC-EVO-18: now a pointer to ARGS-VAL-17 and SEAM-05 (D15). Probe removed from group 4.
- JDOC-EVO-19: MUST to SHOULD (MUST budget). Cites DATA-FMT-04 (S34).
- JDOC-EVO-20: "data-error exit (78 on this fleet)" becomes "config-error exit (78, EX_CONFIG)" (X2).
- JDOC-EVO-23: MUST to SHOULD (MUST budget). Cites DATA-FMT-02/03 (S33) and uses the X2 wording. The unknown-member clause moves to -31.
- JDOC-EVO-24: replaced with the FAM-GATE-07 loader pointer sentence (D7).
- JDOC-EVO-25, -26: rows reserve the numbers as retired and never minted. JDOC-SHAPE-22 owns stream framing (X11).
- JDOC-EVO-27 (SHOULD), -28 (SHOULD, `capabilities` on the SHAPE-22 `start` record), -29 (SHOULD, pinned, X2 wording, plus the coarse-bump clause from followup F10/F12), -30 (JUDGE, SHOULD) and -31 (SHOULD): new, from the followup.
- Conflict C3: the DATA-FMT-01 edit is withdrawn (S32). C1, C5, C8, C9 and C10 are annotated with their wave-2 decisions. Added C11 to C13 (X11, X2, X17).
- Verdict: items 1, 3, 4, 5 and 6 updated. Added item 8 (streams), item 9 (gates) and item 10 (documented gaps: re-derivable class, class B cost, stream split, terminal strictness, git wording, index schema routed to JSCH-08).
- Deterministic checks: the inputs now name the X18 registry files. The classification table gains class B reader-awareness and a `requires` row. Probes added for -08 dual emit, -27, -28, -29 and -31. The -02, -08, -11 and -14 probes were revised. The -15 and -18 probes moved to their owners.
- Open questions: removed DATA-FMT-01 (answered by S32), the index `root.schema.json` question (routed to JSCH-08), and the three research subareas (answered by the followup, with the rest recorded as gaps). The grim question is narrowed to picking the removal release (S9).
- 2026-12-11 held-out 2: JDOC-EVO-02: a draft-04 borrowed standard may pin by equal `minimum` and `maximum`. Why: SCH-2 U7 (OCI image manifest).
