---
title: "JSON number consumers: does 'integers above 2^53 are strings' stay SHOULD or become MUST?"
topic: "JDOC-NAME-17/18/19/21 follow-up: measured behaviour of mainstream JSON parsers on big integers, long decimals, exponents, -0 and duplicate keys; which fleet documents and consumers are exposed; what the canon says"
agent: research follow-up worker (clijson wave 2)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 27
scope: "Parsers run where installed (Python 3.14.10, Node v26.13.1, jq 1.6 and 1.7, DuckDB 1.5.6, serde_json 1.0.157). Go, Java, .NET and PostgreSQL are not installed here: read from docs, not measured. Fleet: serde output/state types in ocx and grimoire crates, JS consumers in grimoire-rs/vscode, grim-gui, indexer, ocx-sh/website, indexbot."
---

# JSON number consumers (follow-up to JDOC-NAME)

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  - [1. Measured parser table](#1-measured-parser-table)
  - [2. Duplicate keys and negative zero](#2-duplicate-keys-and-negative-zero)
  - [3. TC39 source text access and the JS runtime](#3-tc39-source-text-access-and-the-js-runtime)
  - [4. Fleet documents that carry wide numbers](#4-fleet-documents-that-carry-wide-numbers)
  - [5. Fleet consumers that parse with JavaScript](#5-fleet-consumers-that-parse-with-javascript)
  - [6. What the canon says](#6-what-the-canon-says)
  - [7. Decision](#7-decision)
  - [8. Probe runs](#8-probe-runs)
- [Effect on the existing ruleset](#effect-on-the-existing-ruleset)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

1. **Decision: JDOC-NAME-18 (schema `maximum`) becomes MUST for schemas of emitted documents (reports, output, anything a JS consumer or `jq` may read). It stays SHOULD for input-only and Rust-private state schemas.** JDOC-NAME-17 stays MUST, unchanged in force.
2. The fleet has no field today that realistically exceeds 2^53-1. The rule is a guard against a silent, one-way failure, not a fix for a live bug. That asymmetry is why MUST costs almost nothing: a bound that is never hit never fires.
3. Plain `JSON.parse` rounds `9007199254740993` to `9007199254740992` (measured on Node v26.13.1). Python, jq 1.6, jq 1.7 arithmetic and `serde_json` `as_f64` do the same on any float path. No parser warns.
4. Parsers disagree about what survives, so no downstream consumer can be assumed to be exact: Python and `serde_json` keep big integers exactly; Node and jq 1.6 round; jq 1.7 preserves the literal on pass-through and rounds on arithmetic; DuckDB keeps `HUGEINT`.
5. `serde_json` without `arbitrary_precision` turns an integer above `u64::MAX` into a rounded `f64` and rejects `1e400` with `number out of range`. With the feature it round-trips both literally. The feature is not a contract, because the other end still rounds.
6. Duplicate keys are the worst divergence: Python, Node, jq and `serde_json::Value` keep the last, DuckDB `json_extract` returns the FIRST (measured: `1` for `{"a":1,"a":2}`), Go `encoding/json` v2 errors. RFC 7493 says MUST NOT. A sample lint must reject them.
7. `-0` is lost or kept depending on the parser: Python parses `-0` as int `0`, Node yields `-0` but prints `0` in `JSON.stringify`, `serde_json` default makes `-0.0`, jq 1.7 preserves the text. Emitters must never write `-0`.
8. A long decimal (more than 15 to 17 significant digits) survives only in Python (with `Decimal`), jq 1.7 pass-through, `serde_json` + `arbitrary_precision`, jsonb and DuckDB-as-text. Everywhere else it is cut to a double. Exact decimals therefore need to be strings (confirms JDOC-NAME-21).
9. TC39 JSON.parse source text access is **stage 4** per the proposal repo. `JSON.rawJSON` and the reviver `context.source` work in Node v26.13.1 (measured). MDN lists `JSON.rawJSON` as Baseline 2025 (since March 2025). It helps only a consumer that opts in with a reviver that reads `context.source`. A plain `JSON.parse(text)` is unchanged, and all fleet JS consumers use plain `JSON.parse` (grep, section 5).
10. So "consumers will use source-text access" is not a basis for letting emitters write wide numbers. The proposal makes a string-to-BigInt path cheap; it does not make a bare number safe.
11. Go: `encoding/json` v2 is no longer experimental and v1 is now backed by v2 (go1.27 notes, read). v2 rejects duplicate names and invalid UTF-8 by default. Large-number behaviour is not stated on either page: UNVERIFIED.
12. The canon splits cleanly. RFC 8259 and I-JSON set the 2^53-1 interoperability bound; protobuf, X (`id_str`), Kubernetes and Stripe's pattern all keep numbers inside the bound and use strings outside it. OpenAPI 3.1.1 `int64` is just "number" with no precision note, which is why a schema `maximum` has to carry the bound.
13. Kubernetes states the rule in both directions: values above 53 bits "should be serialized and accepted as strings", and `int64` fields "must be bounds-checked" to `-(2^53) < x < (2^53)`. This is the closest precedent for rules 17 and 18 together.
14. The realistic overflow candidates are non-quantity 64-bit identifiers: a Windows 64-bit file index or Linux inode (`BinEntryStamp.file_id: Option<u64>`, a Rust-only state file today), nanosecond epoch values (none emitted as integers in the fleet; 2026 epoch nanoseconds are already 1.797e18, above 2^53), and any future hash-derived id. Bytes cannot realistically exceed 8 PiB (`ByteSize::MAX`).
15. The identifier test (JDOC-NAME-19) is the right primary defence and should be sharpened to say "a value whose upstream domain is 64 bits wide is a string unless a bound is proven".
16. The schema probe is cheap and exact: on ocx `reports.json` it reports 45 integer nodes (through `type: ["integer","null"]`) with no `maximum`. The earlier consolidation counted 52; the 7-node gap is UNVERIFIED (different node-counting rule).
17. New deterministic rules: no duplicate keys (sample lint, MUST), no `-0` token (sample lint, SHOULD), no number token with more than 15 significant digits unless string (extension of 21). A probe runs in about 30 lines of Python.
18. Python emitters must also stop at `parse_int`: `json.loads` accepts any integer, so the lint must read tokens (`parse_int=`) and not rely on a float comparison. The probe uses `parse_int`, `parse_float`, `parse_constant`, `object_pairs_hook`.
19. Two parsers measured (jq 1.6 and 1.7) print different bytes for the same input on identity (`jq -c .`), so a "diff the jq output" golden test is parser-version dependent. Pin the jq version in family CI.

## Findings

### 1. Measured parser table

Input document, saved as `/tmp/claude-1000/s/645331188365/scratchpad/doc.json`:

```json
{"big":9007199254740993,"huge":123456789012345678901234567890,"dec":0.1234567890123456789012,"exp":1e400,"negz":-0,"negzf":-0.0,"expint":1E2,"dup":1,"dup":2}
```

Commands run: `python3 -I` with `json.loads`; `node -e 'JSON.parse(...)'` (Node v26.13.1); `jq -c . doc.json`, `jq -c '.big+0'` (jq 1.7) and the jq 1.6 release binary from [jqlang/jq jq-1.6](https://github.com/jqlang/jq/releases/download/jq-1.6/jq-linux64); `duckdb -c "select json_extract(...)"` (v1.5.6); a scratch `serde_json 1.0.157` crate built with and without `--features serde_json/arbitrary_precision`.

| Input | Python 3.14.10 `json` | Node v26.13.1 `JSON.parse` | jq 1.6 | jq 1.7 | serde_json default | serde_json `arbitrary_precision` | DuckDB 1.5.6 |
|---|---|---|---|---|---|---|---|
| `9007199254740993` | exact int `9007199254740993` | **`9007199254740992`** | **`9007199254740992`** on identity (measured `[9007199254740993,...]` -> first output `9007199254740992`) | exact on identity; `.big+0` -> **`9007199254740992`** | exact `u64`; `as_f64` = `9007199254740992.0` | exact; `as_f64` rounds the same | exact (`::BIGINT` = `9007199254740993`); via `::DOUBLE::BIGINT` -> `...992` |
| `123456789012345678901234567890` (above u64) | exact int | `1.2345678901234568e+29` | `1e+32` on a different test value (`100000000000000000000000000000001` -> `1e+32`) | literal preserved on identity; arithmetic -> `1e+32` | **rounded to f64** `1.2345678901234568e+29` | exact | exact as `HUGEINT` (`123456789012345678901234567890`) |
| `0.1234567890123456789012` | `0.12345678901234568` (float); exact only with `parse_float=Decimal` | `0.12345678901234568` | `0.12345678901234568` | literal preserved on identity; arithmetic -> `0.12345678901234568` | `0.12345678901234568` | exact literal | `::DOUBLE` -> `0.12345678901234568` |
| `1e400` | `inf` (float); `json.dumps` writes `Infinity` | `Infinity`; `JSON.stringify` writes `null` | `1.7976931348623157e+308` | literal `1E+400` on identity; `+0` -> `1.7976931348623157e+308` | **error** `number out of range` | accepted; re-emitted `1e+400` | `::DOUBLE` -> `inf` |
| `-0` | int `0` (sign lost) | `-0` (`Object.is`), `JSON.stringify` -> `0` | `-0` | `-0` preserved | `-0.0` (f64) | `-0`; `as_i64` -> `0` | `0.0` after `::DOUBLE`; text `-0` kept in JSON |
| `-0.0` | float `-0.0` | `-0`, stringified `0` | not run | `-0.0` preserved | `-0.0` | `-0.0` | not run |
| `1E2` | float `100.0` | `100` | not run | `1E+2` on identity | not run | not run | not run |
| `{"a":1,"a":2}` | last (`2`) | last | last (`{"a":2}`) | last (`{"a":2}`) | `Value`: last | `Value`: last | `::json` keeps both; `json_extract` returns **first** (`1`) |
| `1796983190123456789` (2026 epoch in ns) | exact | `1796983190123456800` | `1796983190123456800` | identity exact; `+0` -> `1796983190123456800` | exact `u64` | exact | not run |

Not measured on this machine (no runtime installed): Go, Java Jackson, .NET `System.Text.Json`, PostgreSQL. Documented behaviour only:

| Parser | Big integer | Long decimal / exponent | Duplicate keys | Source |
|---|---|---|---|---|
| Go `encoding/json` v1 into `any` | `float64`, so rounds; `Decoder.UseNumber()` keeps text; `,string` tag handles int64 as string | float64 | v1 "permits duplicate object names" | [pkg.go.dev](https://pkg.go.dev/encoding/json) |
| Go `encoding/json` v2 (and v1 now backed by v2 in Go 1.27) | not stated on fetched pages: UNVERIFIED | not stated: UNVERIFIED | v2 **errors** by default (`jsontext.AllowDuplicateNames` opts out) | [go1.27](https://go.dev/doc/go1.27), [jsonv2 blog](https://go.dev/blog/jsonv2-exp) |
| PostgreSQL `jsonb` | `numeric`, arbitrary precision; out-of-range numbers rejected (`json` accepts) | `E` notation re-printed without exponent; trailing fraction zeros preserved | last kept (`json` keeps all pairs, "last value is operative") | [PG datatype-json](https://www.postgresql.org/docs/current/datatype-json.html) |
| .NET `System.Text.Json` | quoted numbers are rejected unless `JsonNumberHandling.AllowReadingFromString` (ASP.NET Core web defaults allow them) | not stated in fetched text: UNVERIFIED | not stated in fetched text: UNVERIFIED | [MS Learn](https://learn.microsoft.com/en-us/dotnet/standard/serialization/system-text-json/migrate-from-newtonsoft) |
| Java Jackson | page does not document `USE_BIG_INTEGER_FOR_INTS` default: UNVERIFIED | UNVERIFIED | `STRICT_DUPLICATE_DETECTION` default `false` (so last wins or behaviour is by `Map` impl: UNVERIFIED) | [jackson-core wiki](https://github.com/FasterXML/jackson-core/wiki/JsonParser-Features) |

Reading: exactness for integers above 2^53 holds only in typed-target Rust, Python, jq 1.7 pass-through, jsonb and DuckDB. Every JavaScript consumer and every arithmetic path rounds.

### 2. Duplicate keys and negative zero

- [RFC 8259 s4](https://www.rfc-editor.org/rfc/rfc8259): names "SHOULD be unique"; behaviour of a receiver otherwise "is unpredictable". [RFC 7493 s2.3](https://www.rfc-editor.org/rfc/rfc7493): "Objects in I-JSON messages MUST NOT have members with duplicate names".
- Measured: five of six parsers agree on last-wins; DuckDB `json_extract` returns the first member (`select json_extract('{"a":1,"a":2}','$.a')` -> `1`). One duplicated key therefore means two readers see two values. This is a security-flavoured divergence (a validator reads one, a consumer reads the other) and the cheapest lint in this document.
- RFC 8259 never mentions `-0` (read s6). The number grammar allows `-0`. Measured results above show three outcomes (sign lost, sign kept internally but printed as `0`, sign kept). No emitter in the fleet needs `-0`; a `-0` token is always a bug in a signed-to-float path.

### 3. TC39 source text access and the JS runtime

- Proposal repo [tc39/proposal-json-parse-with-source](https://github.com/tc39/proposal-json-parse-with-source): "This proposal is at stage 4 of the TC39 Process." It adds `JSON.rawJSON`, `JSON.isRawJSON` and a third reviver argument `context` with `source` for primitives. The repo's Implementations list names JavaScriptCore, SpiderMonkey and V8 issues; those links do not confirm shipping versions.
- Measured on Node v26.13.1:

```
$ node -e 'console.log(typeof JSON.rawJSON, typeof JSON.isRawJSON)'
function function
$ node -e 'console.log(JSON.parse("[9007199254740993]",(k,v,c)=>c&&c.source?c.source:v))'
[ '9007199254740993' ]
$ node -e 'console.log(JSON.stringify({a:JSON.rawJSON("9007199254740993")}))'
{"a":9007199254740993}
```

- [MDN JSON.rawJSON](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/rawJSON): "Baseline 2025. Newly available. Since March 2025". The compatibility table itself was empty on the fetched page, so per-engine version numbers are UNVERIFIED. Inclusion in a named ECMAScript edition (ES2026?) is UNVERIFIED.
- Consequence: the runtime support is real but opt-in on the read side. `JSON.parse(text)` without a reviver that reads `context.source` still rounds. The proposal also makes an emitting JS tool able to write exact big integers, which is no help to a Rust or Python emitter.
- VS Code extension host Node version: UNVERIFIED (not looked up).

### 4. Fleet documents that carry wide numbers

Command: `grep -rnE '^\s*(pub(\([a-z]+\))? )?\w+:\s*(Option<)?(u64|i64|u128|i128|usize|isize)\b'` over `ocx-sh/ocx/crates` and `grimoire-rs/grimoire/crates` plus `src`, test files excluded, filtered to `api/data`, report, schema, lock, state, manifest, catalog, record paths.

| Field (file:line) | Type | Emitted where | Realistic maximum | Can exceed 2^53-1? |
|---|---|---|---|---|
| ocx `ClaimReport.id` (`ocx_cli/src/api/data/claim.rs:27`) | `u64` | `--format json` report | issue-tracker id (unverified generator) | Not today. UNVERIFIED whether ids are random 64-bit |
| ocx `pull_request_number` (`announce.rs:126`, `claim.rs:110`) | `Option<u64>` | report | GitHub PR numbers, millions | No |
| ocx `rekor_log_index`, `transparency_log_index`, `tlog_index` (`verification.rs:53`, `signature.rs:57`, `index_sign.rs:39`) | `Option<u64>` | report | Rekor log index, order 1e9 | No (counter) |
| ocx `RunSummary.duration_ms` (`script_run.rs:82`) | `u64` | report | milliseconds | No (2^53 ms = 285,000 years) |
| ocx counts (`total`, `present`, `component_count`, ...) | `usize` | report | object counts | No |
| ocx `BinEntryStamp.size` / `file_id` (`ocx_store/src/file_structure/state_store.rs:37,40`) | `u64`, `Option<u64>` | state file `render_stamp.v2.json`, Rust reader | `file_id` = inode (Unix) or file index (Windows) | **Plausible.** Windows file ID is a 64-bit "unique identifier" per [MS Learn](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/ns-fileapi-by_handle_file_information); that it spends its high 16 bits on a sequence number is UNVERIFIED (not read in a primary). Linux inode range on large filesystems: UNVERIFIED |
| ocx `ByteSize` (`ocx_util/src/size.rs:11-17`) | `u64` newtype | sizes | capped at 2^53-1 = 8 PiB, "serialising one above ByteSize::MAX is an error" | No by construction |
| ocx `SessionToken.started` (`ocx_config/src/exec_state/types.rs:409`) | `Option<u64>` | exec state | unit of the number not stated (UNVERIFIED) | Unknown |
| grim `generation` (`src/catalog/sync_state.rs:66`, `index_root.rs:35`) | `u64` | state / index root | monotone counter | No |
| grim `owner_id` (`src/catalog/index_announce.rs:86`) | `u64` | announce payload | forge user id (~1e9) | No for GitHub; other forges UNVERIFIED |
| grim `fork_project_id`, `upstream_project_id` (`forge.rs:441,444`) | `Option<u64>` | catalog | forge project ids | No for GitHub / GitLab (about 1e9) |
| grim `total`, `entries`, `path_count` | `u64` | reports | counts | No |
| grim `browse_sort` `downloads: Option<u64>`, `updated: Option<i64>` | numbers | internal sort row | download counts; epoch seconds or ms | No |
| grim `oci/manifest.rs:44` and `index_root.rs:27` `size` | `u64` | descriptor / root | bytes | No |

Reading: in 30 or more integer fields in two repositories, exactly one candidate (`file_id`) can plausibly exceed the bound, and it sits in a Rust-only state file. Nanosecond integers appear nowhere; instants are RFC 3339 strings (JDOC-NAME-12), which is correct. The fleet's exposure today is near zero; the rule protects future fields.

### 5. Fleet consumers that parse with JavaScript

Command: `grep -rnE 'JSON\.parse|\.json\(\)|BigInt|json-bigint|lossless|rawJSON|JSONbig'` over the five trees (node_modules, dist, target excluded).

| Consumer | Evidence | Wide-number handling |
|---|---|---|
| `grimoire-rs/vscode` | `src/grim.ts:642` `doc = JSON.parse(stdout)` of grim `--format json`; types `size: number`, `total: number`, `downloads.total: number` (`grim.ts:52,65,96,106`, `webview/model.ts:53-56`); `installer.ts:272,316` parses dist manifests | plain `JSON.parse`; no `BigInt`, no reviver; values are `number` |
| `grimoire-rs/indexer` | `src/enrich/index.ts:161,359`, `src/data/index.ts:193,204`, `src/renderer/*.ts`, `src/marketplace/read.ts:392,451`; `validate/core/metadata.ts:62` uses a reviver `(key, val)` that only blocks prototype-pollution keys | plain `JSON.parse`; reviver ignores `context.source` |
| `grimoire-rs/grim-gui` | `src/main.ts`, `src-tauri/src/bridge.rs` handle grim output. How the Tauri bridge serialises Rust `u64` into JS (IPC JSON then `number`) was not read: UNVERIFIED | UNVERIFIED |
| `ocx-sh/website` | `JSON.parse` only in `site/legacy-search.mjs:34`, `infra/**` scripts and tests | plain; what documents it reads at runtime: UNVERIFIED |
| `ocx-sh/indexbot`, `grimoire-rs/index` | no match | n/a |

So the answer to "which consumers use plain JSON.parse": all five JS surfaces that were found. The grim/ocx-to-vscode path is the live one: any `u64` in a report that crosses 2^53 would round silently in the extension.

### 6. What the canon says

| Source | Position | Quote or measure |
|---|---|---|
| [RFC 8259 s6](https://www.rfc-editor.org/rfc/rfc8259) | Interop advice, not a requirement | "good interoperability can be achieved by implementations that expect no more precision or range than" binary64 gives; integers in `[-(2**53)+1, (2**53)-1]` agree; `1E400` or long expansions "may indicate potential interoperability problems" |
| [RFC 7493 s2.2](https://www.rfc-editor.org/rfc/rfc7493) | Sender-side limit | senders "SHOULD NOT include numbers that express greater magnitude or precision than an IEEE 754 double precision number provides"; for exact larger values "it is RECOMMENDED to encode them in JSON string values" |
| [Protobuf JSON mapping](https://protobuf.dev/programming-guides/json/) | 64-bit integers are strings on the wire | `int64/uint64` JSON type is string; "Either numbers or strings are accepted"; exponent form `1e2` accepted in both; `NaN`/`Infinity` as special strings |
| [X (Twitter) ids](https://docs.x.com/resources/fundamentals/x-ids) | `id` number plus `id_str` | "In JavaScript, integers are limited to 53 bits"; recommends always using `id_str`; v2 returns ids as strings by default |
| [GitHub REST](https://docs.github.com/en/rest/using-the-rest-api/getting-started-with-the-rest-api) | Numeric ids, no stated rule | the fetched page does not address id size or strings; its example shows `"authorID": 10701255` as a number. This is "none found", not a policy |
| [Stripe balance transaction](https://docs.stripe.com/api/balance_transactions/object) | Bounded integers stay numbers | `amount`, `fee`, `net` are `integer` "in the smallest currency unit"; `created` is "seconds since the Unix epoch"; ids are strings (`txn_...`) |
| [Kubernetes API conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md) | Both rules | "any field which is expected to exceed that either in magnitude or in precision (e.g. integer values > 53 bits) should be serialized and accepted as strings"; "`int64` fields must be bounds-checked to be within the range of `-(2^53) < x < (2^53)`"; "Avoid floating-point values as much as possible, and never use them in spec" |
| [k8s `resource.Quantity`](https://raw.githubusercontent.com/kubernetes/apimachinery/master/pkg/api/resource/quantity.go) | Exact quantities are strings | "Before serializing, Quantity will be put in 'canonical form'"; internal `int64` or `inf.Dec` form; "The int64 accessors round and may overflow"; the JSON-as-string behaviour is not stated in the doc comment (UNVERIFIED) |
| [OpenAPI 3.1.1 s4.4.1](https://spec.openapis.org/oas/v3.1.1.html#data-types) | `int64` is a plain number | `int64` "signed 64 bits (a.k.a long)", type `number`; `format` "is treated as a non-validating annotation by default"; no precision note |

OpenAPI's silence is the argument for 18: `format: int64` promises nothing to a JS reader; only `maximum` does.

### 7. Decision

Question: should "integers above 2^53 must be strings" be SHOULD or MUST?

1. **Emitting side (17): MUST, as already written.** Evidence: every JS consumer in the fleet rounds silently; Kubernetes and I-JSON both state the same bound; the producer-side `ByteSize` pattern costs one newtype.
2. **Schema side (18): promote SHOULD to MUST for emitted-document schemas.** Reason: the schema is the only place a consumer or an agent learns the bound without reading Rust. With `maximum` absent, `uint64` reads as "any 64-bit value" (OpenAPI gives no precision note). The fix is one generator change in ocx (`ocx_schema`), so the cost is low, and 45 nodes are flagged today (measured).
3. **Input-only and Rust-private state schemas: SHOULD**, because no JS reader exists. `file_id` is the case: it may stay `u64` in `render_stamp.v2.json` when the schema declares `x-reader: rust-only`, or it becomes a string.
4. **The TC39 proposal does not change the decision.** It is stage 4 and shipped in Node v26.13.1 (measured), but nothing in the fleet's consumers uses it, a reviver is opt-in per call site, and Python/jq 1.6 consumers have no equivalent.
5. **"Must be strings" is wrong as a blanket.** Bounded quantities stay numbers (Stripe, Kubernetes counts, `ByteSize`). The rule is: a value whose domain can exceed the bound is a string; everything else is a number with a `maximum`.

### 8. Probe runs

Scratch probes: `/tmp/claude-1000/s/645331188365/scratchpad/probe_sample.py` and `probe_schema.py` (read-only; not in the repo). Specs are in the candidates section.

```
$ python3 -I probe_sample.py doc.json
doc.json: JDOC-NAME-17: int_range [9007199254740993]
doc.json: JDOC-NAME-17: int_range [123456789012345678901234567890]
doc.json: JDOC-NAME-17: precision_gt15_digits [0.1234567890123456789012]
doc.json: JDOC-NAME-17: exp_overflow [1e400]
doc.json: JDOC-NAME-17: neg_zero [-0.0]
doc.json: JDOC-NAME-17: dup [['dup']]
doc.json: JDOC-NAME-17: neg_zero [-0]
(exit 1)

$ python3 -I probe_schema.py s.json     # a: uint64 no max, b: uint32, c: int64 bounded
s.json:/properties/a: JDOC-NAME-18: integer lacks maximum within 2^53-1 [None]
(exit 1; b and c pass)

$ python3 -I probe_schema.py .../ocx_schema/contract/baseline/reports.json | wc -l
45
```

The schema probe on the real ocx `reports.json` flags 45 nodes. JDOC-NAME consolidation counted 52 (39 `uint` + 13 `uint64`); the gap is UNVERIFIED and likely the counting rule (a node-per-def versus node-per-property). The probe also treats `exponent` tokens as `float` (Python `parse_float`), so `1E2` as an integer-looking literal is not flagged by 17; rule 21 handles it.

## Effect on the existing ruleset

| Rule ID | Verdict | Proposed rule text | Evidence |
|---|---|---|---|
| JDOC-NAME-17 | SHARPENED (force unchanged, MUST) | "Never emit a JSON number whose absolute value exceeds 9007199254740991, and never emit one with more than 15 significant digits. A value whose domain can exceed that bound (64-bit identifiers, nanosecond epochs, hash-derived ids, `file_id`/inode) is a decimal string matching `^(0\|[1-9][0-9]*)$`. Wrap bounded 64-bit producer types in a type whose serialiser errors above 2^53-1. A consumer-side reviver or `arbitrary_precision` never substitutes for the bound." | Measured table (Node/jq 1.6/jq 1.7 arithmetic round); [RFC 7493 s2.2](https://www.rfc-editor.org/rfc/rfc7493); [k8s conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md); TC39 stage 4 is opt-in only |
| JDOC-NAME-18 | **CONTRADICTED** (SHOULD is too weak for emitted-document schemas) | "In every schema of an emitted document, give each integer node (including `type: [\"integer\",\"null\"]`) with a `format` outside `{int8,int16,int32,uint8,uint16,uint32}`, no `const` and no `enum` a `maximum` ≤ 9007199254740991 and, for signed or unformatted nodes, a `minimum` ≥ -9007199254740991. Rust-only state schemas are SHOULD and must declare their reader. **MUST** for emitted documents." | OpenAPI `int64` carries no precision ([spec](https://spec.openapis.org/oas/v3.1.1.html#data-types)); ocx 45 flagged nodes (measured); all JS consumers use plain `JSON.parse` |
| JDOC-NAME-19 | SHARPENED | "Apply the identifier test to every digits-only value; if its domain is a 64-bit space (inode, file index, hash-derived, snowflake, random id) emit a string unless a bound is proven and cited. Counters and sequence numbers bounded by construction stay numbers with a `maximum`." | X `id_str`, Kubernetes, `file_id` candidate; fleet counters (rekor index, generation) are bounded |
| JDOC-NAME-20 | CONFIRMED | unchanged | Measured: Python `json.dumps` emits `Infinity` for `1e400` parse; `serde_json` writes `null` for NaN (`to_string(&f64::NAN)` -> `null`); Node `JSON.stringify(1e400)` -> `null` |
| JDOC-NAME-21 | SHARPENED | "Keep fractional and exponent numbers out of output documents. A decimal with more than 15 significant digits is a string with a stated scale. Never write an exponent for an integer-typed field." | Measured: long decimal cut to double in Node, jq 1.6, serde default, DuckDB `::DOUBLE`; [RFC 8259 s6](https://www.rfc-editor.org/rfc/rfc8259) "long expansions may indicate potential interoperability problems"; protobuf accepts `1e2` for int64 |
| JDOC-NAME-02 | SHARPENED (per-object duplicate check) | "Never emit duplicate keys in one object, after escape processing." (adds to the case-fold collision test) | DuckDB first vs the rest last (measured); [RFC 7493 s2.3](https://www.rfc-editor.org/rfc/rfc7493); Go v2 rejects ([go1.27](https://go.dev/doc/go1.27)) |
| JDOC-NAME-27 (new) | NEW | see candidates | measured table |
| JDOC-NAME-28 (new) | NEW | see candidates | measured `-0` row |
| Open question "JS/TS consumer numeric reality" | CONFIRMED and answered | vscode and indexer use plain `JSON.parse`; no field rounds today; source-text access is stage 4 and shipped in Node but unused | sections 3, 4, 5 |
| JDOC-NAME-14 and others | not affected | n/a | n/a |

Net: one contradiction (18 SHOULD becomes MUST for emitted schemas), four sharpenings, two new rules.

## Normative guidance candidates

### NEW JDOC-NAME-27: no duplicate keys, no `-0`

- **Rule:** Emit each key at most once per object (compared after escape processing). Never write the token `-0` or `-0.0`; zero is `0`. MUST for duplicate keys; SHOULD for `-0`.
- **Rationale:** Parsers split on duplicates (DuckDB `json_extract` returns first, five others last, Go v2 errors, I-JSON forbids). `-0` is sign-lost in Python and Node-stringify, kept elsewhere.
- **Verification (deterministic + probe):** `json_sample_lint` with `object_pairs_hook` counting keys per object; token scan with `(?<![\w.])-0(?![\d.eE])` plus float `-0.0`. Pseudo:

```python
def pairs(p): ks=[k for k,_ in p]; dup = {k for k in ks if ks.count(k)>1}; ...; return dict(p)
json.loads(s, object_pairs_hook=pairs, parse_float=cf, parse_constant=reject)
```

  Finding line: `file:/ptr: JDOC-NAME-27: duplicate key [dup]`. Exit 1. Exact (no false positives) on strict JSON; the `-0` scan can hit `-0` inside a string, so scan the token stream (a `parse_int`/`parse_float` hook) rather than raw text.
- **Class:** deterministic + probe.

### NEW JDOC-NAME-28: tokens-not-values sample lint for numbers

- **Rule:** The sample lint reads number tokens (via `parse_int`, `parse_float`), never parsed Python values, and applies 17 (abs > 2^53-1), 17b (more than 15 significant digits) and 21 (exponent). Exponent tokens above double range (`1e400`) always fail.
- **Rationale:** Python parses `123456789012345678901234567890` exactly, so a `float` comparison lets it pass. Python also parses `1e400` as `inf`.
- **Verification:** probe above (`probe_sample.py`: `ci`, `cf` hooks). Fixture: `doc.json` yields 7 findings (exit 1); a clean fixture yields exit 0.
- **Class:** deterministic + probe. Replaces the sketch in the "JSON sample lint" table row 17, which says "raw token text" but not how.

### NEW JDOC-NAME-29: schema probe (the 18 check as an exact algorithm)

- **Rule:** see 18 above.
- **Verification:** walk all nodes; for every dict whose `type` is `integer` or a list containing `integer`, with no `const`/`enum` and `format` not in `{int8,int16,int32,uint8,uint16,uint32}`, require `maximum` (or `exclusiveMaximum`) ≤ 9007199254740991; for formats starting `int` require `minimum` ≥ -9007199254740991. Exit 1 with `file:/ptr: JDOC-NAME-18: integer lacks maximum within 2^53-1 [value]`. Measured: `uint64` without a bound flagged, `uint32` and bounded `int64` pass; 45 findings on ocx `reports.json`.
- **Class:** deterministic + probe.

### NEW JDOC-NAME-30: wide-identifier heuristic (judgment)

- **Rule:** "Before declaring an integer field, name its domain: counter, size, count, id from a sequence, id from a hash or random source, OS identity (inode, file index, pid start time), time in sub-microsecond units. The last four are strings unless a bound is proven in the description."
- **Rationale:** the only plausible fleet overflow is an OS identity (`file_id`); a counter or size is bounded by physical limits (2^53 B = 8 PiB).
- **Verification:** reading heuristic, applied per integer field when the schema or Rust struct is added: "What produces this number, and can that producer emit a value above 9e15?" The static-parse companion (the existing rule 17 grep for raw `u64`/`i64`/`u128`/`i128` in output structs) lists candidates; ledger those bounded by construction.
- **Class:** judgment + heuristic ("What produces this number?").

## AI-agent angle

- **The failure is silent and one-way.** An agent that reads `--format json` with `jq '.id + 0'` or Node `JSON.parse` loses digits and then copies the wrong id into a command. No parser raises. The lint and the bound are the only safety net.
- **jq version drift is a trap.** jq 1.6 rounds on `jq .`; jq 1.7 does not (measured). An agent that saw the right value on one machine will see the wrong value on another. The skill should say: treat any number above 9007199254740991 as a string and compare with `jq -r`/`tostring` only if the schema says string.
- **Schema `maximum` is machine-readable guidance.** An agent that reads the schema before scripting can decide "this is safe as a number" from the `maximum`. Without it an agent can only guess from the field name.
- **Do not suggest `arbitrary_precision`, `UseNumber` or a reviver as the fix** when an agent finds the bug. The right fix is on the emitter (string plus bound), and the agent should file it there.
- **Duplicate-key documents** are what a hand-merged JSON file or a naive concatenation produces; an agent editing JSON by string splice can create them. The lint is cheap and runs in CI.

## Contested / evolving

- **TC39 JSON.parse source text access.** Stage 4 per the repo; MDN says Baseline 2025 for `JSON.rawJSON`. Which ECMAScript edition includes it, and the Node/VS Code versions that ship it, are UNVERIFIED beyond the Node v26.13.1 measurement. If the VS Code extension host guarantees it, vscode could adopt a reviver and read 64-bit ids exactly; that would relax nothing for the emitter side.
- **Go `encoding/json` v2.** v2 is out of experiment and v1 is now backed by it (go1.27 notes). The pages do not state large-integer behaviour, and Go 1.27 duplicate-name behaviour for the v1 API surface is not stated either (the page says only that v1 callers can opt back to v1 semantics). Measure on a Go install before citing.
- **serde_json `arbitrary_precision`** changes `Value` internals and is known to interact badly with `#[serde(flatten)]` and untagged enums in places: UNVERIFIED here (not fetched). Do not enable it as a contract.
- **Windows file ID width.** 64-bit index on NTFS per the docs, 128-bit on ReFS (read). Whether `file_id: Option<u64>` can exceed 2^53 in practice depends on the NTFS sequence-number bits (not read) and on the ReFS fallback. Safe course: it is a Rust-only state file, so keep it `u64` and declare the reader.
- **Whether GitHub and similar APIs will move to string ids.** GitHub's page is silent (read); this document makes no claim.
- **Python `json` default integer cap.** CPython has an int/str conversion digit limit (default 4300 digits) for very long literals: not tested here and irrelevant to the 2^53 bound.

## Sources

| # | Source | Type | Read or run |
|---|---|---|---|
| 1 | [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259) s4, s6 | primary standard | fetched |
| 2 | [RFC 7493](https://www.rfc-editor.org/rfc/rfc7493) s2.2, s2.3 | primary standard | fetched |
| 3 | [Protobuf JSON mapping](https://protobuf.dev/programming-guides/json/) | primary spec | fetched |
| 4 | [tc39/proposal-json-parse-with-source](https://github.com/tc39/proposal-json-parse-with-source) | primary spec repo | fetched |
| 5 | [MDN JSON.rawJSON](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/rawJSON) | secondary reference | fetched; compat table empty |
| 6 | [Go encoding/json](https://pkg.go.dev/encoding/json) | primary docs | fetched |
| 7 | [Go json/v2 experiment blog](https://go.dev/blog/jsonv2-exp) | primary | fetched |
| 8 | [Go 1.27 release notes](https://go.dev/doc/go1.27) | primary | fetched |
| 9 | [PostgreSQL JSON types](https://www.postgresql.org/docs/current/datatype-json.html) | primary docs | fetched |
| 10 | [X ids](https://docs.x.com/resources/fundamentals/x-ids) | primary vendor | fetched |
| 11 | [GitHub REST getting started](https://docs.github.com/en/rest/using-the-rest-api/getting-started-with-the-rest-api) | primary vendor | fetched; silent on id size |
| 12 | [Stripe balance transaction object](https://docs.stripe.com/api/balance_transactions/object) | primary vendor | fetched |
| 13 | [Kubernetes API conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md) | primary | fetched (first 100k chars) |
| 14 | [k8s resource/quantity.go](https://raw.githubusercontent.com/kubernetes/apimachinery/master/pkg/api/resource/quantity.go) | primary source | fetched |
| 15 | [OpenAPI 3.1.1 data types](https://spec.openapis.org/oas/v3.1.1.html#data-types) | primary spec | fetched (first 100k chars) |
| 16 | [System.Text.Json migration](https://learn.microsoft.com/en-us/dotnet/standard/serialization/system-text-json/migrate-from-newtonsoft) | primary docs | fetched |
| 17 | [jackson-core JsonParser features](https://github.com/FasterXML/jackson-core/wiki/JsonParser-Features) | primary docs | fetched; sparse |
| 18 | [serde_json Number](https://docs.rs/serde_json/latest/serde_json/struct.Number.html) | primary docs | fetched |
| 19 | [BY_HANDLE_FILE_INFORMATION](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/ns-fileapi-by_handle_file_information) | primary docs | fetched |
| 20 | Python 3.14.10 `json` (`python3 -I`) | measured | run, section 1 |
| 21 | Node v26.13.1 `JSON.parse`, `JSON.rawJSON`, reviver source | measured | run, sections 1 and 3 |
| 22 | jq 1.7 (`/usr/bin/jq`) | measured | run, section 1 |
| 23 | jq 1.6 release binary ([jqlang/jq](https://github.com/jqlang/jq/releases/download/jq-1.6/jq-linux64)) | measured | run, section 1 |
| 24 | DuckDB 1.5.6 `json_extract` | measured | run, section 1 |
| 25 | serde_json 1.0.157, default and `arbitrary_precision` (scratch crate) | measured | run, section 1 |
| 26 | Fleet serde grep: `ocx-sh/ocx/crates`, `grimoire-rs/grimoire/{crates,src}` | measured | run, section 4 |
| 27 | Fleet JS consumer grep: vscode, indexer, grim-gui, website, indexbot, index; probes `probe_sample.py`, `probe_schema.py` on `ocx_schema/contract/baseline/reports.json` | measured | run, sections 5 and 8 |

Not confirmed in a primary: Java Jackson and .NET large-number defaults, Go large-number behaviour, PostgreSQL measured output, the Windows file-index layout, the ECMAScript edition of source text access, the VS Code Node version, grim-gui bridge serialisation. Each is marked UNVERIFIED above.
