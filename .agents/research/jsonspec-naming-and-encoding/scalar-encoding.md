---
title: "Scalar encoding in JSON documents: time, duration, quantities, big integers, floats, identifiers, digests, binary, paths"
topic: "JSON key, enum and scalar encoding - scalar values only (naming of concepts is FAM-VOC)"
agent: sonnet research subagent (clijson program, jsonspec-naming-and-encoding)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 15
scope: |
  Covers how scalar values are spelled inside JSON documents a tool emits or reads: timestamps, durations, quantities, 64-bit integers, floats and NaN, identifiers, digests, binary, paths. Each decision has a regex or schema check.
  Does not cover key or enum naming and concept names (FAM-VOC), envelopes, pagination, errors, versioning. The flag-side duration grammar belongs to ARGS-VAL/typed-values-and-lists; section 2.2 states the JSON side and the reconciliation, which that file must confirm.
---

# Scalar encoding in JSON documents

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   - 2.1 What the standards actually require
   - 2.2 Time: one timestamp, date-only, offsets
   - 2.3 Duration and the flag grammar
   - 2.4 Integers and the 2^53 rule
   - 2.5 Floats, NaN, decimals
   - 2.6 Identifier test: opaque string or quantity
   - 2.7 Digests and binary
   - 2.8 Paths
   - 2.9 Fleet measurements
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Every instant is one string: RFC 3339, UTC, uppercase `T` and `Z`, whole seconds, regex `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$`, key ends `_at`.
- Date-only `YYYY-MM-DD` is allowed only for a civil calendar date (release date, valid-until day), key ends `_date`; never for "when did this happen" (an instant).
- No local offsets (`+01:00`) in machine documents: an offset adds a zone fact nobody reads and breaks string-equality and sort.
- Sub-second precision is opt-in: exactly 3, 6 or 9 fraction digits (protobuf generator rule), never a variable count; whole seconds is the default and the only form for stored or diffed files.
- A duration is a non-negative integer with the unit in the key: `_ms` or `_seconds` (and `_days` for calendar-scale values); never `"30s"` strings, never float seconds, never ISO 8601 `PT30S` in output.
- Flags and env vars may accept `30s`/`5m`/`4h`/`1d` (grammar `^\d+(ms|s|m|h|d)$`); JSON fields always normalise to the integer-plus-suffix form. The flag grammar never appears in a document.
- Any integer a consumer might read in JavaScript, jq 1.6, or Python-to-JS must be in [-(2^53-1), 2^53-1] = ±9007199254740991, enforced by the producer (serialisation error, not silent rounding) and declared as `maximum` in the schema.
- Values that fail the identifier test (nobody adds, subtracts or averages them) are strings, even when digits-only; quantities are numbers.
- Floats are banned from output documents by default; fractions are integers in a smaller unit (`_ms`, basis points `_bp`, `_ppm`); money and exact decimals are strings with a stated scale.
- NaN, Infinity and -Infinity never appear in any JSON text. Python emitters must pass `allow_nan=False`; Rust `serde_json` silently writes `null` for non-finite f64, so use a finite-only type.
- A digest is one lowercase `algorithm:hex` string, regex `^(sha256:[0-9a-f]{64}|sha384:[0-9a-f]{96}|sha512:[0-9a-f]{128})$`; the same `$defs` type is referenced by every digest field in the family.
- Binary data is avoided; when unavoidable, base64url (RFC 4648 s5) without padding in a `_b64` key. Hashes are hex digests, not base64.
- Paths are strings with key suffix `_path`/`_dir`; the document states the base: absolute native paths only in runtime-local reports, otherwise `/`-separated relative paths with an explicit base key. Non-UTF-8 paths fail loudly or go in a lossless sidecar field; never lossy-replaced.
- The ocx wire `Timestamp` type (whole-second `Z`) is the template to copy; its two plain-string leaks (nanosecond `version` commit time) are the failure to lint for.

## Findings

### 2.1 What the standards actually require

**RFC 8259 s6.** Infinity and NaN "are not permitted" in JSON numbers, and good interoperability is only achieved by implementations that expect no more range or precision than IEEE 754 double ([RFC 8259](https://www.rfc-editor.org/rfc/rfc8259)). Strings must be UTF-8 for exchange outside a closed ecosystem, no BOM (same page, s8.1). So RFC 8259 only warns; it does not cap integers.

**RFC 7493 (I-JSON).** The recommended-profile text that most agents should treat as the portable ceiling ([RFC 7493](https://www.rfc-editor.org/rfc/rfc7493)):

- s2.2: senders SHOULD NOT emit numbers beyond IEEE 754 double magnitude or precision; a receiver cannot be expected to treat integers outside [-(2^53)+1, (2^53)-1] exactly; "it is RECOMMENDED to encode them in JSON string values".
- s4.3: time data RECOMMENDED as RFC 3339 strings with additional restrictions: uppercase letters, timezone included not defaulted, trailing seconds included even when `00`; durations RECOMMENDED to conform to the RFC 3339 `duration` production.
- s4.4: binary RECOMMENDED as base64url strings.
- Note: these are SHOULD/RECOMMENDED, not MUST; the project turns them into MUST because the callers include agents with no human to notice rounding.

**RFC 3339.** The grammar allows lowercase `t`/`z` and any `time-secfrac = "." 1*DIGIT` ([RFC 3339](https://www.rfc-editor.org/rfc/rfc3339)); it also allows leap second `60`. A permissive parser accepts all that, so a family needs a narrower profile: that is what the I-JSON restrictions and the regex below provide. RFC 3339 s4.3 defines `-00:00` as "UTC known, local offset unknown".

**RFC 9557** redefines the meaning: `Z` now says "UTC time known, local offset unknown", the old `-00:00` semantics, while `+00:00` still says UTC is the preferred reference ([RFC 9557](https://www.rfc-editor.org/rfc/rfc9557)). It also adds optional suffixes such as `[Europe/Paris]` and `[u-ca=hebrew]`. Consequence for tools: `Z` is exactly right for a machine-recorded instant (we know UTC, we do not claim a local zone); `+00:00` is a different claim. Never emit `+00:00` and never emit the `[...]` suffix in a family document; reject both in lint.

**Google AIP** ([AIP-141](https://google.aip.dev/141), [AIP-142](https://google.aip.dev/142)): units are the field-name suffix (`distance_miles`, `energy_kwh`, `speed_miles_per_hour`, not `mph`); counts end `_count`, not `num_`; no unsigned types; timestamps are `google.protobuf.Timestamp` named `_time` (imperative, `publish_time`), durations `google.protobuf.Duration`; when a compatibility reason forces an integer, a unit suffix from `seconds|millis|micros|nanos` is the final suffix and a string form needs a documented format. Divergence: AIP names instants `_time`, ocx names them `_at` (also Zalando #235 allows `_at`); the family decision is `_at` and FAM-VOC owns the rename cost.

**Kubernetes API conventions** ([api-conventions.md](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)): "All dates should be serialized as RFC3339 strings"; durations are integer fields with units in the name (`fooSeconds`) and the project deliberately does not use a Duration string type, because that "would require clients to implement go-compatible parsing"; "Avoid floating-point values as much as possible, and never use them in spec"; `int64` fields "must be bounds-checked" to `-(2^53) < x < (2^53)` and larger values are "serialized and accepted as strings". This is the strongest real-world precedent for the integer-with-suffix duration and the bounded-integer rule.

**Protobuf JSON mapping** ([protobuf.dev](https://protobuf.dev/programming-guides/json/)): int64/uint64 are emitted as decimal strings (parsers accept both); Duration is a string like `"3.5s"` with 0, 3, 6 or 9 fraction digits and suffix `s`; Timestamp is Z-normalised RFC 3339 with 0, 3, 6 or 9 fraction digits; float/double are numbers or the strings `"NaN"`, `"Infinity"`, `"-Infinity"`; bytes are standard base64 with padding (parsers also accept URL-safe); enums are the proto name. This is the opposite resolution to Kubernetes for duration and 64-bit ints; the protobuf choice is acceptable only when a typed generator sits on both ends. For agents reading raw JSON, the Kubernetes form is easier to follow literally.

**Zalando guidelines** ([restful-api-guidelines](https://opensource.zalando.com/restful-api-guidelines/)): #169 date/time properties MUST use the string formats `date`, `time`, `date-time`, `duration`, `period` from JSON Schema; #127 durations and intervals SHOULD be standard-format strings; #171 every `number`/`integer` MUST declare a format (`int32`, `int64`, `bigint`, `float`, `double`, `decimal`); #235 date/time properties SHOULD end `_at` or contain a type indicator like `date`, `time`, `timestamp`; #144 identifiers should be string, not number; #173 money is a common closed object. (Rule texts as fetched from the first 100000 characters of the guideline page.) The family should adopt #171 in spirit: an integer without a bounded `maximum` is an undeclared range.

**SARIF 2.1.0 s3.9** ([OASIS SARIF](https://docs.oasis-open.org/sarif/sarif/v2.1.0/errata01/os/sarif-v2.1.0-errata01-os-complete.html)): `date-time` is ISO 8601 `date [ "T" time "Z" ]` including date-only and minute-only forms, and "the time component of every date/time-valued property SHALL be expressed in" UTC; names ending `Utc` signal it; producers SHOULD record at least whole seconds. SARIF is a precedent for "UTC only, `Z` only, whole seconds"; it also shows the cost of allowing a date-only or minute-only alternative inside one `format`: consumers must handle three shapes. Locations are `uri` with `uriBaseId` when relative, and `uriBaseId` "SHALL be absent" when the URI is absolute: the precedent for explicit path bases (2.8).

**MDN** ([Number.MAX_SAFE_INTEGER](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/MAX_SAFE_INTEGER)): 9007199254740991; `MAX_SAFE_INTEGER + 1 === MAX_SAFE_INTEGER + 2` is `true`; larger integers need `BigInt`. `JSON.parse` has no BigInt path by default, so any JS caller (VS Code extensions, web UIs, grim-gui) rounds silently.

**Library behaviour**, each measured here where possible:

- `serde_json` ([Number](https://docs.rs/serde_json/latest/serde_json/struct.Number.html)): `Number::from_f64` returns `None` for NaN/Infinity; integers beyond u64/i64 need the `arbitrary_precision` feature, which changes numeric representation for all consumers of the crate in a build (feature unification), so do not rely on it for the 2^53 problem. Measured in the local crate source: `serde_json/src/ser.rs:1022` and `:1043` check `!value.is_finite()` and write `null`. So `f64::NAN` serialises to `null` with no error.
- Python ([json docs](https://docs.python.org/3/library/json.html)): `allow_nan=True` is the default and emits the non-JSON tokens `NaN`, `Infinity`, `-Infinity`; `allow_nan=False` raises `ValueError`; `parse_constant` can reject them on read, `parse_float=decimal.Decimal` avoids precision loss on read. Measured: `json.dumps(float('nan'))` gives `NaN`; `json.dumps(2**63)` gives `9223372036854775808` (Python ints are exact, so Python never warns that a JS consumer will round it).
- jq ([manual](https://jqlang.org/manual/), checked against local jq 1.7): numbers are IEEE 754 doubles internally but a parsed literal's original text is preserved until arithmetic touches it. Measured on jq-1.7: `echo '{"a":12345678901234567890}' | jq -c '.a, (.a+0)'` prints `12345678901234567890` then `12345678901234567000`. So `jq .id` looks fine, `jq '.id + 0'` or `jq 'map(.id) | add'` loses digits. jq 1.6 and earlier always converted (era-specific; 1.7 added literal preservation). The fetched manual page was the 1.8 edition.

### 2.2 Time: one timestamp, date-only, offsets

**Decision.** One instant format:

```
^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$           # default, whole seconds
^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.(\d{3}|\d{6}|\d{9})Z$   # sub-second, opt-in per field
```

- Precision: whole seconds, because stored documents are diffed and hashed and a value must equal its own round trip (the ocx `Timestamp` doc comment says exactly this, `crates/ocx_util/src/time.rs:10`). Sub-second only where ordering within a second matters (event streams, traces), exactly 3, 6 or 9 digits: variable fraction length breaks lexicographic sort (`.5Z` vs `.45Z`); fixed lengths of one family sort correctly as strings.
- Zone: `Z` only (RFC 9557 meaning: UTC known, local offset not claimed). No `+hh:mm`, no `-00:00`, no lowercase, no `[zone]` suffix.
- Name: instants end `_at` (`created_at`, `generated_at`); durations never end `_at`; dates end `_date`. A bare `created`, `timestamp`, `time` or `date` key is a lint hit because the type cannot be read from the name.
- Date-only: allowed when the value is a calendar day with no instant meaning (a release date, an advisory "valid until" day, a deprecation sunset day): `^\d{4}-\d{2}-\d{2}$`, key ends `_date`. It is forbidden for "something happened at a time" because the reader cannot order two events on the same day or convert across zones. A key may not accept both shapes (the SARIF `date-time` union is the anti-pattern).

Correct and incorrect side by side:

```json
{ "generated_at": "2026-12-11T08:15:30Z", "sunset_date": "2027-03-01", "elapsed_ms": 1840 }
```
```json
{ "generated_at": "2026-12-11T09:15:30+01:00",
  "created": "2026-12-11",
  "commit_timestamp": "2026-12-11T08:15:30.000000000Z",
  "ttl": "30s" }
```

Fleet measurements (from the audit and re-checked in source):

| Document | Shape found | Count | Verdict |
|---|---|---|---|
| grim index root `created` | `YYYY-MM-DD` | 152 of 152 | instant semantics in a date-only shape and a bare key: rename `created_at`, widen to full instant (or rename `created_date` if the day is truly all that is meant) |
| lore `metadata.json` `created` | `YYYY-MM-DDTHH:MM:SS+01:00` | 118 of 118 | local offset leaks the author machine zone; same instant as `...Z`; breaks string sort across authors in different zones |
| `generated_at` in `ocx.lock`, `grimoire.lock` | `YYYY-MM-DDTHH:MM:SSZ` | 2 lockfiles | the target shape |
| ocx `version --verbose` commit timestamp | `2026-...T22:21:36.000000000Z` (9 digits) | emitted live; 2 of 20 ocx timestamp fields are plain `string` (`CommitInfo.timestamp`, `BuildInfo.timestamp`) | contradicts its own whole-second `Timestamp` type; 18 of 20 are typed |
| grim reports | 0 timestamp fields, 0 duration fields | n/a | nothing to fix; freshness has no field |

Source for the type: `crates/ocx_util/src/time.rs:10-14` declares "An instant at whole-second precision, so a value equals its own round-trip" with `trunc_subsecs(0)` and `SecondsFormat::Secs` with `Z`; its `FromStr` "accepts any RFC 3339 offset and normalises it to UTC whole seconds". That asymmetry (liberal in, strict out) is the right shape for readers of hand-edited files; the check below applies to what is emitted.

### 2.3 Duration and the flag grammar

**Decision.** In JSON a duration is a non-negative integer, unit in the key:

| Key suffix | Unit | Use for |
|---|---|---|
| `_ms` | milliseconds | measured elapsed time, timeouts under a minute |
| `_seconds` | seconds | timeouts, retry-after, TTLs, sleeps |
| `_days` | 86400 s calendar-scale days | expiry windows, retention (the unit is "days", not "24 h"; do not mix with timezone-aware calendar days) |

Only these three. `_ns`/`_us` need an explicit reason (profiling); `_minutes`/`_hours` are written as `_seconds` (one fewer unit for the agent to convert; this is the Kubernetes `fooSeconds` convention and AIP-142 integer form). ISO 8601 `PT30S`/`P1D` and `"3.5s"` strings are not emitted: RFC 7493 s4.3 recommends the RFC 3339 `duration` production, but Kubernetes rejects string durations because clients must implement the parser, and protobuf's `"3.5s"` needs a bespoke parser too. A plain integer needs no parser.

Reconciliation with the flag grammar (ARGS-VAL/typed-values-and-lists must confirm the flag side): flags and env vars accept the human form `^\d+(ms|s|m|h|d)$` (`30s`, `5m`, `4h`, `1d`); a bare integer with no suffix is rejected unless the flag name carries the unit (`--timeout-seconds 30`, `--budget-ms 500`). JSON is always the normalised integer: the report for `--pause 4h` carries `pause_seconds: 14400`. A flag value never round-trips as a string into a document. The topic-map records the current disagreement: ocx has 3 duration grammars (`--pause 4h`, `--expires-in-days`, env `\d+[smhd]?` with bare digits as seconds) and the scripts take `--timeout` as unitless float seconds in 5 of 5 emitters beside `--budget-ms` (`clijson-topic-map.md` M018, M122).

```json
{ "pause_seconds": 14400, "elapsed_ms": 1840, "retry_after_seconds": 30 }
```
```json
{ "pause": "4h", "elapsed": 1.84, "retry_after": "PT30S", "timeout": 30 }
```

Fleet: ocx has exactly 1 duration field in 63 reporting leaves (`RunSummary.duration_ms`, integer, suffixed), 0 `Duration` types in serialised structs; grim has 0. The `retry_after_seconds` key is already fixed by the shipped skill ux-agent-interfaces (UX-AGENT-09), consistent with this decision. Note grim `timeout`/`timeout_sec` appear as unsuffixed `u64` in non-report structs (`src/oci/hook.rs:398`, `src/oci/mcp.rs:160`, `src/install/codex_trust.rs:39` is `timeout_sec`): config-file keys with the same ambiguity; the check applies to input documents too.

### 2.4 Integers and the 2^53 rule

**Decision.** Two kinds of integer, decided by the identifier test in 2.6:

1. Quantities (counts, sizes, durations, offsets): JSON number, producer-bounded to [0, 2^53-1] (signed: ±(2^53-1)), schema carries `"maximum": 9007199254740991`. Serialisation of a larger value is an error, never a rounded number. The ocx `ByteSize` type is the reference implementation: `pub const MAX: u64 = (1 << 53) - 1;` and `serialize` returns `Err("byte size ... exceeds 2^53 - 1")` (`crates/ocx_util/src/size.rs:11-34`), and its deserialiser rejects the same range.
2. Identifiers and anything that can exceed 2^53 (64-bit hashes, snowflake ids, nanosecond epochs, log indices of uncontrolled magnitude): JSON string of decimal digits, `^(0|[1-9][0-9]*)$`. This matches Kubernetes ("serialized and accepted as strings"), I-JSON s2.2 and protobuf int64.

Do not use `arbitrary_precision` or a `BigInt` reviver as the contract; they fix one consumer, not the document. Do not use unsigned types in the schema vocabulary beyond `minimum: 0` (AIP-141 prohibits unsigned types; in JSON Schema this is `integer` + `minimum`).

Correct and incorrect:

```json
{ "written_size": 52428800, "referrer_count": 3, "owner_id": "9223372036854775807" }
```
```json
{ "written_size": 18446744073709551615, "owner_id": 9223372036854775807 }
```

Fleet: ocx has 132 integer leaves (`uint` 39, `uint64` 13, `uint32` 11, `int32` 3, `uint8` 2); only 1 carries `maximum: 9007199254740991` (`ByteSize`). Eight `uint64` report fields are unbounded: `pull_request_number` (announce.rs:126, claim.rs:110), `transparency_log_index` (attestation.rs:68, signature.rs:57), `tlog_index` (index_sign.rs:39), `rekor_log_index` (verification.rs:53), claim `id` (claim.rs:27), `duration_ms` (script_run.rs:82). grim has 7 `u64` report fields (`path_count`, `total` x4, `generation`, `owner_id`, ...; `grep` of `src/api` and `src/catalog`) and no bound anywhere; grim also carries `owner_id: u64` and `generation: u64` in on-disk documents. Real-world magnitude risk is zero today for most (PR numbers, counts); the reason to bound is that a lint can then prove it, and a consumer needs no reasoning.

### 2.5 Floats, NaN, decimals

**Decision.**

- Output and spec documents contain no JSON number with a fraction or exponent unless a measured ratio genuinely requires it. Prefer an integer in a smaller unit: `elapsed_ms`, `ratio_bp` (basis points), `size_bytes`. Kubernetes: "never use them in spec"; this fleet: floats 0 in ocx (`grep -c 'f64\|f32'` = 0) and 0 in grim reports, so the rule costs nothing today.
- If a float is unavoidable: it is finite, it is documented as `number` with `minimum`/`maximum`, it has no exact-equality contract, and the producer type cannot hold NaN or Infinity.
- NaN, Infinity, -Infinity are never emitted as tokens (RFC 8259 s6) and never as magic strings (the protobuf mapping does this; it is parseable only by protobuf-aware readers). A missing or non-computable value is an absent key (omit-when-unknown), consistent with the family rule not to emit null.
- Money and exact decimals: string with a stated scale (`"12.50"`), or a `{units, nanos}` pair as Zalando #173 / `google.type.Money`; never a float.
- Python emitters: every `json.dump`/`json.dumps` passes `allow_nan=False`. Measured: 27 files under `skills/*/checks` call `json.dump(s)` (45 call sites); `allow_nan` appears 0 times; 8 sites pass `sort_keys` or `ensure_ascii` (not the same thing). The brief's figure of 20 Python emitters and 0 `allow_nan` matches or understates; either way coverage is 0.
- Rust emitters: `serde_json` turns non-finite f64 into `null` without error (ser.rs:1022). Because the family also forbids null, a `NaN` becomes an invisible null. Use a `Finite` newtype that errors on serialisation, or avoid `f64` in report structs.

```python
json.dumps(report, allow_nan=False, sort_keys=True)     # correct
json.dumps(report)                                      # emits NaN token on bad input
```

jq caveat applies to consumers: a float or large integer that goes through arithmetic in jq loses digits (measured above), so documents should not make arithmetic on 64-bit values necessary.

### 2.6 Identifier test: opaque string or quantity

An identifier is a value you compare for equality or look up, never compute with. A quantity is a value you add, subtract, average, convert or compare by magnitude. Applied to the same digits:

| Value | Question: would a caller add, subtract, average, scale or order by magnitude it? | Encoding |
|---|---|---|
| `written_size`, `blob_count`, `elapsed_ms` | yes | number, bounded |
| `pull_request_number`, `owner_id`, claim `id`, `tlog_index`, `rekor_log_index` | no (looked up, compared for equality, put in URLs) | decimal string `"42"` |
| `generation` (monotonic revision) | compared (`>`) but never summed | number if the producer bounds it; otherwise string with documented "compare numerically" note |
| package reference, version, tag, digest, UUID | no | string, typed `$defs` |
| exit code | yes (small) | number |

If the upstream protocol fixes the type (Rekor log index is an integer in Rekor's own API; GitHub PR numbers are numbers), a document may keep the upstream number only with `maximum: 9007199254740991` in its schema and the bounded-type serialiser; otherwise stringify. The rule that decides is "can the value ever exceed 2^53-1 and is arithmetic on it meaningless": stringify. Zalando #144 states the same instinct for ids: "always use string rather than number type for identifiers".

Typing of reference-shaped strings: the same concept uses one `$defs` type in every document. Fleet: ocx `identifier` is typed 17 of 17 (`PackageRef` 14, `PinnedPackageRef` 3); `package` is a plain `string` in 10 of 14 fields and typed in 4 (`PackageRef` 2, `OciIdentifier` 1, `PinnedPackageRef` 1) (audit json-output-contracts.md smell 2). The same package concept under two key names, one typed and one not, is the failure; FAM-VOC decides the name, this file decides that whatever the name, a reference-shaped field has a `$ref` to one definition with a `pattern`, never a bare `{"type":"string"}`.

### 2.7 Digests and binary

**Digest.** One string `algorithm:hex`, lowercase. OCI descriptor grammar: `digest ::= algorithm ":" encoded`; `sha256` is `[a-f0-9]{64}` and `sha512` is `[a-f0-9]{128}`, uppercase not permitted ([OCI image spec descriptor.md](https://github.com/opencontainers/image-spec/blob/main/descriptor.md)). The general `encoded` rule is wider (`[a-zA-Z0-9=_-]+`), which is why a family schema pins the per-algorithm form. The ocx `Digest` `$def` already does it: `^sha(256|384|512):[0-9a-f]+$` (looser than length-exact; tighten to the lengths below). Key naming is FAM-VOC. The encoding rule:

```
^(sha256:[0-9a-f]{64}|sha384:[0-9a-f]{96}|sha512:[0-9a-f]{128})$
```

Incorrect: bare hex without algorithm (`"3a7bd3..."`), uppercase hex, `sha256=...`, `SHA256:...`, base64 digests, and `{"algorithm":"sha256","hex":"..."}` objects (two readings of one fact, and unmatched by a single `pattern`).

Fleet: ocx 43 digest fields (17 `digest`, 26 `*_digest`) are all `$ref Digest`, 0 free strings. grim has 4 spellings of the same fact in plain `String`s: `pinned` (6 rows: add x2, export, lock, status), `digest` (publish x2), `manifest_digest` (release), `layer_digest` (build) (`add_report.rs:54,63`), none with a pattern. Disk schemas use 13 digest-name variants per the ocx ADR (`digest` 29x, `referrer_digest` 8, `manifest_digest` 8, `subject_digest` 7, `hash` 2, `sha256` 2). Encoding fix is mechanical; the naming fix is FAM-VOC's.

**Binary.** Prefer to never put binary in JSON; reference it by digest and carry it as a file or OCI blob. When unavoidable (signature, public key, small nonce): RFC 4648 s5 base64url, no padding, key suffix `_b64`, regex `^[A-Za-z0-9_-]*$`. Rationale: I-JSON s4.4 recommends base64url; no `+`, `/`, `=` means it is safe in URLs and filenames and an agent does not have to guess padding. This differs from the protobuf JSON mapping (standard base64 with padding on output) and from Sigstore/DSSE payloads (standard base64): the rule is for new family-owned fields; fields that mirror an upstream wire format keep the upstream alphabet and say so in the schema `description`. A hash is never base64; it is a hex digest (above).

### 2.8 Paths

A path is a string; the question is which path, relative to what, with which separator.

**Decision.**

- Key ends `_path` (file or dir) or `_dir`; FAM-VOC owns the exact word. Schema type `string`, `minLength: 1`.
- Class A, runtime-local report (what the tool did on this machine, e.g. `grim context --format json`): absolute, native separators, because the caller will open them on the same machine. This is legitimate. Fleet: grim `context` emits `workspace`, `config_path`, `lock_path`, `state_path` as `PathBuf` (context_report.rs:125-141), absolute by construction; the caveat is that such a document must not be committed, cached across machines, or diffed in CI without normalisation, and the report should say it is machine-local in its description.
- Class B, portable document (lockfile, manifest, index, config in a repo, anything another machine reads): forward-slash `/` separated, relative, no leading `/`, no drive letter, no `..` segment, no empty segment, relative to a base the document states or that is fixed by definition ("relative to the file containing this key" or a named `base`/`uriBaseId`-style key). SARIF's rule is the precedent: `uri` is relative with `uriBaseId`, and when the URI is absolute `uriBaseId` "SHALL be absent".
- Non-UTF-8 paths: JSON strings are Unicode (RFC 8259 s8.1). Measured: `serde`'s `Path::serialize` returns `Err("path contains invalid UTF-8 characters")` (serde `ser/impls.rs:966`); Python `os.fsdecode(b'a/\xff')` gives a lone surrogate, `json.dumps` writes `"a/\udcff"` (valid text to Python, an unpaired surrogate to every strict reader: I-JSON forbids it) and `.encode()` of the `ensure_ascii=False` form raises `UnicodeEncodeError`. Policy: fail with a typed error naming the item (Rust default is already correct); do not use `to_string_lossy` (U+FFFD collisions make two files look like one). If a tool must carry such names, add a sibling `<key>_bytes_b64` field, rarely needed.
- Windows: `C:\x` in a Class A document must be JSON-escaped (`"C:\\x"`); a Class B document must never contain a backslash (lint). Windows verbatim prefixes (`\\?\C:\...`) must not leak into any document; strip them.

```json
{ "lock_path": "/home/u/proj/grimoire.lock" }          // Class A, machine-local report
{ "files": [ { "path": "skills/ux-cli/SKILL.md" } ] }  // Class B, relative, /
```
```json
{ "files": [ { "path": "skills\\ux-cli\\SKILL.md" }, { "path": "/home/u/proj/skills/ux-cli/SKILL.md" }, { "path": "../x" } ] }
```

### 2.9 Fleet measurement recap

| Probe | ocx | grim | Python checks | Verdict |
|---|---|---|---|---|
| timestamps typed whole-second `Z` | 18 of 20 | 0 fields | n/a | fix the 2 leaks |
| timestamp shapes on disk | `Z` | date-only (152/152), `+01:00` (118/118 lore), `Z` (lock) | n/a | 3 shapes in one family |
| durations | 1 field `duration_ms` | 0 | `--timeout` float unitless x5 | OK in output; unitless in flags/config |
| integers above 2^53 unbounded | 8 `uint64` unbounded, 1 bounded | 7 `u64` unbounded | n/a | stringify identifiers; bound quantities |
| floats | 0 | 0 | float flags yes (16 float-typed flags) but no float in emitted JSON found | rule is free |
| `allow_nan=False` | n/a | n/a | 0 of 27 emitter files | add |
| digest typing | 43 of 43 typed | 4 spellings, untyped | n/a | add `Digest` `$def` to grim |
| identifier typing | `identifier` 17 of 17; `package` 4 of 14 typed | n/a | n/a | one `$ref` per concept |
| paths | typed in schemas as plain string | context emits absolute | n/a | state Class A or B |

## Normative guidance candidates

Numbering is local to this file; the consolidator assigns final IDs. "Schema" means the JSON Schema generated from or shipped with the tool (ocx and grim both generate with `schemars`).

1. **Rule:** Every instant is a string matching `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` (sub-second opt-in: `\.(\d{3}|\d{6}|\d{9})` before the `Z`).
   **Rationale:** one parseable, sortable, zone-free shape (RFC 3339 profile with the I-JSON restrictions).
   **Verify:** run the tool with `--format json` on each sample or read each file; apply the regex to every value whose key matches `_at$`; also reject any string value that matches `\d{4}-\d{2}-\d{2}T` but fails the regex.
   **CHECK CLASS:** deterministic. Probe: JSON sample validation. Algorithm: walk the parsed JSON recursively; for each (key, string value) pair, if key ends `_at` require the full regex; if the value contains `\d{4}-\d{2}-\d{2}T` require the regex regardless of key; report path, key, value.

2. **Rule:** Timestamp keys end `_at`; date-only keys end `_date`; no bare `time`, `timestamp`, `date`, `created`, `updated`, `modified` key holds a date or instant.
   **Rationale:** the name tells the agent which of the two shapes to expect without reading a value.
   **Verify:** key scan.
   **CHECK CLASS:** deterministic. Probe: schema lint. Algorithm: collect every `properties` key in the schemas (or every key in samples); flag keys in the set {`time`,`timestamp`,`date`,`created`,`updated`,`modified`,`expires`} not ending `_at`/`_date`; flag `_at` keys whose schema `pattern`/`format` is date-only and `_date` keys with a time component.

3. **Rule:** Date-only values (`^\d{4}-\d{2}-\d{2}$`) appear only under `_date` keys; a `_date` key never accepts a time component, and one key never accepts both shapes.
   **Rationale:** no union types for one key (SARIF shows the cost).
   **Verify:** sample plus schema (`oneOf` of two patterns on one property is a failure).
   **CHECK CLASS:** deterministic. Probe: JSON sample validation + schema lint. Algorithm: (a) values matching the date-only regex whose key does not end `_date` fail; (b) schema property with `anyOf`/`oneOf` containing both `format: date` and `format: date-time` fails.

4. **Rule:** No timestamp string carries an offset other than `Z`: reject `[+-]\d{2}:\d{2}$`, lowercase `t`/`z`, and `[...]` RFC 9557 suffixes in any emitted or committed document.
   **Rationale:** `+01:00` makes the same instant spell differently per author and breaks string comparison; RFC 9557 `Z` already carries the correct "UTC known, local zone not claimed" meaning.
   **Verify:** grep committed JSON files.
   **CHECK CLASS:** deterministic. Probe: grep. Algorithm: `grep -rE '"[^"]*": *"[0-9]{4}-[0-9]{2}-[0-9]{2}T[^"]*([+-][0-9]{2}:[0-9]{2}|\[[^"]+\])"' --include='*.json'` must be empty; also `grep -E '[0-9]t[0-9]|[0-9]z"'` for lowercase.

5. **Rule:** A Rust or Python type that serialises as a timestamp truncates to the family precision at construction, so a value equals its own round trip; a plain `String` field is never used for a timestamp.
   **Rationale:** ocx leaks nanoseconds through 2 plain-string fields against its own whole-second contract.
   **Verify:** static source parse of report structs.
   **CHECK CLASS:** deterministic. Probe: static source parse + schema diff. Algorithm: for each struct field whose name ends `_at`, `timestamp` or `time`, require the declared type is the family timestamp type (`Timestamp`); for each generated schema property under a `_at`/`timestamp` key require `$ref` to the `Timestamp` `$def` (not `{"type":"string"}`).

6. **Rule:** A duration key is `<meaning>_ms`, `<meaning>_seconds` or `<meaning>_days`, the value is an integer with `minimum: 0`; a key named like a duration without one of the three suffixes fails.
   **Rationale:** unit in the name (Kubernetes `fooSeconds`, AIP-141/142) so no value needs a parser and no agent guesses seconds versus milliseconds.
   **Verify:** key scan.
   **CHECK CLASS:** deterministic. Probe: schema lint. Algorithm: for each property key matching `(?i)(timeout|ttl|duration|elapsed|delay|interval|expires_in|retry_after|pause|wait|age|latency)` require `_(ms|seconds|days)$` and schema `type: integer`, `minimum: 0`; flag `type: number` or `type: string` there.

7. **Rule:** No duration is emitted as a string (`"30s"`, `"PT30S"`, `"3.5s"`) or a float in a JSON document; the flag form `^\d+(ms|s|m|h|d)$` is accepted only at the command-line and environment boundary.
   **Rationale:** one parsing story for agents; avoids a Go-compatible duration parser (Kubernetes) and avoids float-second rounding.
   **Verify:** sample scan.
   **CHECK CLASS:** deterministic. Probe: JSON sample validation. Algorithm: for every key matching rule 6's name set, fail if the value is a string or a non-integer number; fail any string value matching `^(P(T)?\d.*|\d+(\.\d+)?(ms|s|m|h|d))$` under a duration-named key.

8. **Rule:** Flag duration grammar and JSON duration agree: a flag taking a duration accepts `^\d+(ms|s|m|h|d)$` (or carries the unit in its name and accepts a bare integer), and the JSON field that echoes it is the normalised integer with a unit-suffix key. A bare integer on a flag with no unit in its name is rejected.
   **Rationale:** the fleet has 3 flag grammars (ocx) and unitless `--timeout` floats in 5 scripts; an agent copying `--timeout 30` between tools gets different units.
   **Verify:** binary `--help` walk + probe.
   **CHECK CLASS:** deterministic. Probe: binary `--help` walk. Algorithm: list flags whose name matches the rule-6 word set; for each, run the tool with `30` and `30s` (against a harmless subcommand or `--dry-run`/`help` parse mode); require that `30` is rejected unless the flag name ends `-ms`/`-seconds`/`-secs`/`-days`, and that `30s` is accepted otherwise. Needs the final ARGS-VAL grammar confirmed.

9. **Rule:** Every integer property in a schema declares `minimum` and `maximum`, and `maximum <= 9007199254740991`; a property that can exceed that is `type: string` with `pattern: ^(0|[1-9][0-9]*)$`.
   **Rationale:** values above 2^53-1 round silently in JavaScript `JSON.parse` and in jq arithmetic; the producer, not the consumer, must hold the line.
   **Verify:** schema scan.
   **CHECK CLASS:** deterministic. Probe: schema lint. Algorithm: walk `type: integer` nodes (resolving `$ref`); fail if `maximum` is absent or `> 9007199254740991`, or `minimum < -9007199254740991`; for `type: string` named like an id, require the digit pattern.

10. **Rule:** A 64-bit producer type serialised as a JSON number (`u64`, `i64`, `usize`) is wrapped in a bounded type that returns a serialisation error above 2^53-1 (the ocx `ByteSize` pattern); a raw `u64`/`i64` field in a report or config struct is a finding.
   **Rationale:** silent rounding is the worst failure; an error is detectable.
   **Verify:** static source parse.
   **CHECK CLASS:** deterministic. Probe: static source parse. Algorithm: in files that derive `Serialize` and live in report/config modules (`src/api`, `api/data`, `catalog`), regex `pub\s+\w+:\s*(Option<)?(u64|i64|u128|i128)` outside `#[serde(with=...)]`/wrapper types; any hit is a finding; `usize` counts are accepted when the schema bound is declared by rule 9.

11. **Rule:** Identifier test: a digits-only value nobody adds, subtracts, averages or converts is an opaque string, not a number.
   **Rationale:** an id that is a number invites arithmetic and precision loss; as a string it is compared by equality and costs nothing.
   **Verify:** reviewer applies the test to every integer property: "would any caller compute with this value (sum, difference, mean, unit conversion)?" no leads to string; yes leads to bounded number.
   **CHECK CLASS:** judgment. Reading heuristic: the identifier test. Question the reviewer answers per integer field: "What does a caller do with this value other than print it or look it up?" Seed list for the candidate set: keys ending `_id`, `_number`, `_index`, `id`, `generation`; tools may ship a name-based pre-filter (deterministic) that proposes the set.

12. **Rule:** No JSON number contains a fraction or exponent in a family output or spec document unless the schema marks the property `type: number` with a documented reason in `description`; ratios are integers in a smaller unit (`_bp`, `_ppm`, `_ms`).
   **Rationale:** floats do not round-trip across languages, make diffs noisy, and Kubernetes forbids them in spec.
   **Verify:** sample scan plus source grep.
   **CHECK CLASS:** deterministic. Probe: JSON sample validation. Algorithm: walk values; a number whose raw text matches `[.eE]` fails unless its schema path is on the documented float allow-list; in source, `grep -rnE 'pub\s+\w+:\s*(Option<)?f(32|64)'` in report and config modules must be empty (fleet: 0 today).

13. **Rule:** NaN, Infinity and -Infinity never appear: Python emitters call `json.dump`/`json.dumps` with `allow_nan=False`, Rust report structs use no raw `f64` (or a finite-only newtype), and readers of untrusted JSON pass `parse_constant` that raises.
   **Rationale:** Python defaults to emitting the non-JSON token `NaN`; `serde_json` silently writes `null` for non-finite f64.
   **Verify:** AST or grep.
   **CHECK CLASS:** deterministic. Probe: static source parse. Algorithm: Python `ast` walk for `Call` nodes of `json.dump`/`json.dumps` and require a keyword `allow_nan` constant `False` (45 call sites today, 0 pass it); output sample must not match `\b(NaN|-?Infinity)\b` outside strings.

14. **Rule:** Every digest string matches `^(sha256:[0-9a-f]{64}|sha384:[0-9a-f]{96}|sha512:[0-9a-f]{128})$` and every digest-valued property is a `$ref` to one shared `Digest` definition; a bare hex string, an uppercase digest, or an object `{algorithm, hex}` is a finding.
   **Rationale:** OCI-grammar digests are self-describing; one definition prevents the four grim spellings.
   **Verify:** schema scan plus sample scan.
   **CHECK CLASS:** deterministic. Probe: schema lint + JSON sample validation. Algorithm: (a) schema: any string property whose key matches `(^|_)digest$|^pinned$|hash$` must `$ref` the `Digest` `$def` and not carry its own `pattern`; (b) samples: any string matching `^[0-9a-f]{64}$` or `^sha\d+:` that fails the regex above is a finding.

15. **Rule:** A reference-shaped field (package identifier, digest, version, name) is typed in the schema by a shared `$defs` entry with a `pattern`; a plain `{"type": "string"}` with no `$ref` or `pattern` under such a key is a finding. The same concept uses the same definition in every document of the family.
   **Rationale:** ocx: `identifier` typed 17 of 17 but `package` typed 4 of 14; an untyped string gives an agent nothing to validate against.
   **Verify:** schema diff across tools.
   **CHECK CLASS:** deterministic. Probe: schema lint + schema diff. Algorithm: build a map key to `$ref` target across all schemas; any key mapped to two or more distinct targets, or to a bare string in one and a `$ref` in another, fails; maintain an allow-list of keys expected to be refs (`identifier`, `package`, `digest`, `*_digest`).

16. **Rule:** Binary data is not embedded when a digest reference suffices; if embedded, it is base64url without padding under a `_b64` key (`^[A-Za-z0-9_-]*$`); a hash is always a hex digest (rule 14), never base64.
   **Rationale:** I-JSON s4.4 base64url; no `+/=` characters; one alphabet in the family.
   **Verify:** schema and sample scan.
   **CHECK CLASS:** deterministic. Probe: JSON sample validation. Algorithm: keys ending `_b64` must match the regex; any string value of 40+ characters matching `^[A-Za-z0-9+/]+={0,2}$` and containing `+` or `/` or ending `=` under a key not allow-listed as upstream-mirrored is a finding.

17. **Rule:** Every path property declares its class: Class A (machine-local report, absolute, native separator, schema description says "machine-local") or Class B (portable document: relative, `/` separator, no `..`, no leading `/`, no drive letter, no backslash).
   **Rationale:** an agent copying a Class A path into a portable file breaks on another machine; the SARIF `uriBaseId` model makes the base explicit.
   **Verify:** sample scan for Class B documents; schema scan for the declaration.
   **CHECK CLASS:** deterministic for Class B, judgment for classification. Probe: JSON sample validation. Algorithm: for any file in the set of committed/portable documents (lock, manifest, index, config), every value under a `*_path|*_dir|path` key must match `^(?!/)(?![A-Za-z]:)(?!.*\\)(?!.*(^|/)\.\.(/|$))[^\0]+$`. Classification judgment: the reviewer asks "can another machine, a CI runner or a cache read this document?" yes means Class B.

18. **Rule:** A path that is not valid UTF-8 produces a typed error naming the item; no `to_string_lossy` or replacement character in any serialiser of a path-valued field; no lone surrogate escapes (`\\ud[89a-f][0-9a-f]{2}` not part of a valid pair) in emitted text.
   **Rationale:** lossy mapping makes two distinct files one; lone surrogates are invalid for strict readers (I-JSON).
   **Verify:** grep source; validate sample.
   **CHECK CLASS:** deterministic. Probe: grep + JSON sample validation. Algorithm: `grep -rn 'to_string_lossy' src | grep -v test` near serialisation sites must be empty; Python: parse emitted bytes with `json.loads(text.encode('utf-8'))` strictly, and fail if `re.search(r'\\ud[89a-f][0-9a-f]{2}(?!\\ud[c-f])', text, re.I)`.

19. **Rule:** Quantity keys carry the unit as the final suffix (`_bytes`, `_ms`, `_seconds`, `_percent`/`_bp`, `_count`); counts end `_count` not prefix `num_`; no compound units that need splitting (`speed_miles_per_hour`, never `mph`).
   **Rationale:** AIP-141: unit in the field name, readable without a manual.
   **Verify:** key scan.
   **CHECK CLASS:** deterministic. Probe: schema lint. Algorithm: for integer/number properties, require key to end in a member of the unit list `{_bytes,_ms,_seconds,_days,_count,_bp,_ppm,_percent}` or be on a documented-exception list (`exit_code`, `line`, `column`, `index`, `total`); `^num_` prefix fails. Fleet: ocx `written_size` is a quantity with no unit suffix (the ByteSize type carries the unit, the key does not) and `total`, `present`, `mounted` are bare counts; the lint should list them as accepted exceptions or rename (FAM-VOC owns the rename).

20. **Rule:** Documents are UTF-8 with no BOM, and the emitter fails rather than writing lone surrogates; Python emitters write bytes explicitly encoded as UTF-8.
   **Rationale:** RFC 8259 s8.1.
   **Verify:** byte check.
   **CHECK CLASS:** deterministic. Probe: JSON sample validation. Algorithm: `head -c3 file | xxd` must not equal `efbbbf`; `python -I -c 'import json,sys;json.loads(open(sys.argv[1],"rb").read().decode("utf-8"), parse_constant=lambda c:1/0)' file` must succeed.

21. **Rule:** A document that must be diffed or hashed uses whole-second timestamps, sorted object keys, and the same rounding rule on every platform: values come from a typed constructor, never from `now()` formatted ad hoc.
   **Rationale:** stored documents must equal their round-trip; ad hoc formatting is where the 9-digit leak came from.
   **Verify:** reviewer reads the construction site.
   **CHECK CLASS:** judgment. Reading heuristic: "round-trip". Question: "If this value is parsed and re-emitted by this tool, are the bytes identical?"

## AI-agent angle

| Mistake | When | Why an LLM does it | Smallest mechanical check |
|---|---|---|---|
| Emits `"created": "2026-12-11"` or a local offset such as `+01:00` | designing | training data is full of ISO 8601 variants; date-only feels like enough | rule 1 and 4 regex over sample output |
| Writes duration as `"30s"`, `"PT30S"`, `30` with no unit, or float seconds `1.5` | designing and calling | Go, protobuf and ISO 8601 conventions all appear; `--timeout 30` is copied from other tools | rule 6 and 7 key and type lint; rule 8 probe with `30` and `30s` |
| Passes `--timeout 30` assuming seconds to a tool whose unit is milliseconds, or the reverse | calling | agents copy flags across tools (the fleet has unitless `--timeout` x5 beside `--budget-ms`) | rule 8 `--help` walk, flag name must carry a unit or the value must |
| Uses `u64` ids and sizes as bare JSON numbers | designing | Rust and Python integers are exact, so nothing signals the 2^53 limit | rule 9 schema `maximum`, rule 10 source regex |
| Parses a JSON id with jq arithmetic or JavaScript and gets rounded digits, then reports the wrong id | calling | `jq '.id'` looks right (1.7 preserves literals); `.id + 0` and `map(.id)|add` do not | rule 11 (string ids) plus a sample test that round-trips `9007199254740993` |
| Uses `float('nan')` for "no value" or writes `null` for it | designing | Python default `allow_nan=True` emits `NaN`; serde_json writes `null` | rule 13 AST check for `allow_nan=False`; absent key instead |
| Hand-writes a digest as bare hex, upper-case, or `sha256=` | designing and calling | formats vary by ecosystem (Docker, npm, Nix) | rule 14 regex |
| Embeds a path with backslashes or an absolute home directory in a committed file | designing | the sample was generated on the author machine | rule 17 regex on committed documents |
| Reads a Class A absolute path from `grim context` and writes it into a file another machine reads | calling | "follow output literally" | rule 17 classification question in review; schema `description` flags it machine-local |
| Names the key `timestamp` or `created` and picks the format per output | designing | one example in context sets the format for the document | rule 2 key lint |
| Treats `Z` and `+00:00` as the same | designing | true in RFC 3339 pre-2024; RFC 9557 makes them differ | rule 4 forbids `+00:00` rather than reasoning |

## Contested / evolving

- **Duration as string versus integer.** Protobuf (`"3.5s"`), Zalando #127 (standard-format string) and I-JSON (RFC 3339 `duration` production) prefer a string; Kubernetes and AIP-142's integer form prefer an integer plus unit suffix. Trend as of 2026-12-11: no convergence. This file picks the integer form because it needs no parser for an agent; revisit only if a family tool needs sub-unit mixed durations such as `1h30m`.
- **int64 as string versus bounded number.** Protobuf and Kubernetes (for values beyond 2^53) stringify; Zalando #171 asks for `int64` format on a number. The two-class rule here (quantity bounded, identifier string) is a synthesis, not a standard. Trend: JSON-over-HTTP APIs default to string for ids; reading libraries still do not default to `BigInt` (JavaScript `JSON.parse` has no BigInt mode as of the MDN page; a proposal for source-text access `JSON.parse` reviver context exists but this research did not fetch it, so treat any "native BigInt JSON" claim as unverified).
- **Binary alphabet.** I-JSON recommends base64url; protobuf JSON emits standard padded base64 and accepts url-safe; Sigstore, DSSE and JWS vary (JWS uses base64url without padding). The rule here follows I-JSON and JWS for new fields; upstream mirrors keep their alphabet.
- **`Z` semantics.** RFC 9557 (2024) redefines `Z` as "UTC known, local offset not known"; older libraries and docs still say `Z` equals `+00:00`. In practice both parse to the same instant; the family chooses `Z` so the semantics fit machine-recorded times. No practical break expected; historical-only guidance: any text that tells you `-00:00` is the way to say unknown offset is superseded.
- **Precision of timestamps.** Protobuf allows 0, 3, 6, 9 digits; this family default is 0 with 3, 6, 9 as opt-in. Trend in observability (OpenTelemetry uses integer nanoseconds since epoch on the wire for OTLP/JSON as strings) is toward integer-nanosecond strings for traces; not fetched here, so unverified for this report.
- **jq number handling is version-specific.** jq 1.7 preserves integer literals until arithmetic; jq 1.6 converts on parse (measured only on 1.7 here; the 1.6 claim is the project knowledge, not re-verified). The manual fetched was the 1.8 edition. Any check that depends on a jq run must pin the version.
- **`serde_json` `arbitrary_precision`** is a crate-wide feature flag, so one dependency enabling it changes number handling for the whole build; era: serde_json 1.x. Do not rely on it as a contract.
- **Name `_at` versus `_time`.** AIP-142 prefers `_time`; Zalando #235 and ocx prefer `_at`. Settled for this family by IC-08 in ocx; FAM-VOC confirms.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://www.rfc-editor.org/rfc/rfc7493 | I-JSON, a restricted JSON profile (primary) | RFC 7493, 2015 | s2.2 2^53 limit and string recommendation, s4.3 time, s4.4 base64url |
| https://www.rfc-editor.org/rfc/rfc8259 | JSON grammar and interoperability (primary) | RFC 8259, 2017 | s6 NaN/Infinity not permitted, s8.1 UTF-8 and no BOM |
| https://www.rfc-editor.org/rfc/rfc3339 | Date and time on the Internet (primary) | RFC 3339, 2002 | ABNF, lowercase allowed, `-00:00`, leap seconds, fraction grammar |
| https://www.rfc-editor.org/rfc/rfc9557 | Date and time with additional info (primary) | RFC 9557, 2024 | redefines `Z`, `[zone]` and `[u-ca=]` suffixes |
| https://google.aip.dev/141 | AIP-141 Quantities (primary) | Google API Improvement Proposals, current | units as suffix, `_count`, no unsigned types |
| https://google.aip.dev/142 | AIP-142 Time and duration (primary) | current | `_time` suffix, Timestamp/Duration, integer unit suffixes for legacy |
| https://protobuf.dev/programming-guides/json/ | Protobuf JSON mapping (primary) | current | int64 string, Duration `"3.5s"`, Timestamp digits, NaN strings, bytes base64 |
| https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md | Kubernetes API conventions (primary) | current | `fooSeconds`, no floats, 2^53 bound, RFC 3339 |
| https://opensource.zalando.com/restful-api-guidelines/ | Zalando REST API guidelines (#127, #144, #169, #171, #173, #235, #238) | current | company-scale rules for date/time formats, number formats, `_at` |
| https://docs.oasis-open.org/sarif/sarif/v2.1.0/errata01/os/sarif-v2.1.0-errata01-os-complete.html | SARIF 2.1.0 errata 01 (primary) | OASIS standard, 2020 | UTC-only date-time grammar, uri plus `uriBaseId` model |
| https://github.com/opencontainers/image-spec/blob/main/descriptor.md | OCI image spec descriptor and digest grammar (primary) | current | `algorithm:encoded`, sha256 `[a-f0-9]{64}` lowercase |
| https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/MAX_SAFE_INTEGER | MDN Number.MAX_SAFE_INTEGER (primary) | current | the exact limit and a precision-loss demonstration |
| https://docs.rs/serde_json/latest/serde_json/struct.Number.html | serde_json Number API | serde_json 1.x | `from_f64` None for non-finite, `arbitrary_precision` caveat |
| https://docs.python.org/3/library/json.html | Python json module | Python 3.x | `allow_nan`, `parse_constant`, `parse_float` |
| https://jqlang.org/manual/ | jq manual (1.8 edition fetched; 1.7 behaviour measured locally) | jq 1.7 to 1.8 | literal preservation versus arithmetic precision loss |
| Local: `/home/mherwig/dev/ocx-sh/ocx/crates/ocx_util/src/time.rs`, `size.rs`; `~/.cargo/registry/src/*/serde_json-1*/src/ser.rs`, `serde-1*/src/ser/impls.rs`; `.agents/research/clijson-audit/json-output-contracts.md`, `json-file-formats-and-schemas.md` | Fleet source and audit evidence | 2026-12 | reference implementations (`Timestamp`, `ByteSize`) and measured counts |
