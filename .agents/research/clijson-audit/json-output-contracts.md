---
title: JSON output contracts of the ocx and grim CLIs - measured audit
agent: sonnet subagent (workflow clijson, audit step)
model: sonnet
date: 2026-12-11
scope: >
  Documents EMITTED by `ocx` (/home/mherwig/dev/ocx-sh/ocx, repo 0.7.0 @ fae8ca750; installed binary 0.6.8)
  and `grim` (/home/mherwig/dev/grimoire-rs/grimoire, repo 0.17.1 @ 9d4f4462; installed binary 0.16.0)
  under `--format json`, plus grim's `--progress json` NDJSON. Not covered: the indexer, ocx-mirror, indexbot,
  MCP tool payloads, TOML/lock file formats grim publishes schemas for.
method: >
  Static counts with grep/python over serde types and the ocx published-schema goldens; live runs of the
  installed binaries in empty temp dirs with `--offline` and `HOME`/`OCX_HOME` pointed at the scratchpad
  (read-only commands only; `init` wrote one file in the temp dir). Every number below has its command inline.
  Caveat: installed binaries lag the repos (ocx 0.6.8 vs 0.7.0, grim 0.16.0 vs 0.17.1); live samples were
  cross-checked against repo source and docs. Offline + empty project means most live `items` arrays are empty;
  field-level counts therefore come from the source/schema, live runs confirm envelope and error shape only.
---

# Verdict on the hypothesis

The hypothesis "fleet JSON is inconsistent and needs rules" is **contradicted within each tool and confirmed between the two tools**.

- **ocx** is near-uniform and machine-enforced: 62/62 report roots carry `schema_version`, 0 `null` in the published schema, 1395/1397 field names snake_case (the 2 exceptions are borrowed OCI spec keys, exempted by ledger), 67/67 enum values snake_case, a 27-rule contract lint plus baseline differ in CI. Remaining smells are small (section 3).
- **grim** is uniform by a *documented, different* policy: `items` envelope, always-present `null`, kebab-case enum values, no `schema_version`, additive-only evolution. It is internally consistent except 4-5 small drifts, and has no machine-readable report schema.
- The inconsistency is the **policy fork** between them (null vs omit, versioned vs additive, snake vs kebab, error-document shape). An agent copying a field convention from one tool into the other gets it wrong on 6 axes (table in section 4). Rules that matter are cross-tool rules, not "make each tool consistent".

Docs vs code: for both tools the **code is authoritative** and the docs mostly agree. Exceptions found: grim `src/api.rs:1-8` module doc says `print_json` "emits a pretty JSON array ... with no wrapper", which is stale (live `grim status` returns `{"items": [], "checked": false}`; json-interface.md:58-85 is right); grim `test/tests/test_json_interface.py:5` cites `docs/src/json-interface.md` but the file is `docs/src/content/docs/json-interface.md`.

# 1. ocx (62 report roots)

## 1.1 Mechanism (single choke point)

| Fact | Evidence |
|---|---|
| One trait, every report goes through it; a root without `SCHEMA_VERSION` or `ROOT` does not compile (`compile_fail` doctests) | `crates/ocx_cli/src/api.rs:60-67` (`trait Printable`), doctests `:14-58` |
| JSON = `{"schema_version": N, ...root fields}` via `#[serde(flatten)]` wrapper | `api.rs:72-76` (`struct Versioned`) |
| Registered roots = 62, asserted in a test | `api.rs:84` (`visit_report_roots`), `api.rs:345` (`assert_eq!(versions.len(), 62)`) |
| Pretty JSON, 2-space, via `serde_json::to_string_pretty`; ANSI colour only when stdout is a colour terminal | `crates/ocx_console/src/data_interface.rs:155-163` |
| Global `--format <plain\|json>`, "there is no per-command --format" | `ocx --help` (`--format` block) |
| Every leaf command declares its output mode in a typed registry (`report`, `report_then_fail`, `empty`, `passthrough`, `shell_stream`, `raw_document`) | `crates/ocx_schema/tests/golden/cli.json` `.root.commands[].output` |

Command: `python3` over `crates/ocx_schema/tests/golden/cli.json` (walk `.commands`):
- 88 commands, 77 leaves, 1 hidden. Leaf output-mode tally: report 74, report_then_fail 18, empty 9, passthrough 6, shell_stream 5, raw_document 1.
- 63 of 77 leaves emit a report; 14 do not (`direnv init/export`, `index update`, `init`, `launcher exec/shim`, `package create`, `package description push`, `package exec`, `exec`, `shell allow/revoke/completion`, `self activate`). Live: `ocx --offline --format json init` prints nothing to stdout, rc 0 (stderr: `created .../ocx.toml`), matching its `empty` mode.
- 62 distinct report roots referenced by leaves = 62 registered roots (no orphan, no unregistered root).

## 1.2 Measurements on the published report schema

Source: `crates/ocx_schema/tests/golden/reports.json` (draft 2020-12, 351 `$defs`, of which 62 `*Root` wrappers and 289 payload defs). Command: python3 walk of `$defs` properties.

| Dimension | Count | Notes |
|---|---|---|
| Top-level shape | 62/62 object | wrapper requires an object schema (`crates/ocx_schema/src/reports.rs`, `wrapper()` panics otherwise) |
| `schema_version` present | 62/62 | `const` per root |
| Roots with an `items` array | 18/62 | other 44 are flat objects or named collections (`packages` 4, `paths` 4, `groups`...) |
| Object defs / fields | 190 / 846 | 527 required, 319 optional (a field is optional iff serde may omit it) |
| Field names not snake_case | 2 of 1395 | `Platform.os.version`, `Platform.os.features`: OCI image-spec keys, ledger-exempt (`contract/exemptions.toml`, rule L06) |
| `null` anywhere in the schema | 0 | lint L03 `no null outside opaque leaves` |
| Options that omit when None | 169/172 `Option<_>` pub fields have `skip_serializing_if` (regex over `crates/ocx_cli/src/api/data/*.rs`); the 3 others are `config_why.rs` `seed/chain/fallback`, documented as omitted at `config_why.rs:143` (my regex missed a multi-line attribute) | `grep -c skip_serializing_if` over that dir = 250 occurrences |
| Scalar enums | 67 defs via the `x-ocx-enum` form; 67/67 values snake_case | serde: 38 `rename_all = "snake_case"`, 4 `"lowercase"` (single-word values: `sbom.rs:37`, `clean.rs:16`, `removed.rs:14`, `path_kind.rs:13`) |
| Tagged unions | 15 `oneOf` unions, all discriminated by the key `type`, each with one unknown arm | `serde(tag = "type")`: 6 in `api/data`; lint L05. 1 `untagged` hit in `api/data` is a comment match, not a type |
| Number types | integer 132 (`uint` 39, `uint64` 13, `uint32` 11, `int32` 3, `uint8` 2); floats 0 (`grep -c 'f64\|f32'` = 0) | |
| Safe-integer bound | 1 `maximum: 9007199254740991` (ByteSize); 8 other `uint64` fields unbounded (`pull_request_number`, `transparency_log_index`, `tlog_index`, `rekor_log_index`, owner `id`, `duration_ms`) | `crates/ocx_util/src/size.rs:79` |
| Timestamps | 20 fields (incl. `*Root` copies): 18 typed `Timestamp` (`^YYYY-MM-DDTHH:MM:SSZ$`, whole seconds, UTC), **2 plain `string`** | see smell 2 |
| Durations | 1 (`RunSummary.duration_ms`, integer ms, suffix-named) | no `Duration` type in serialized structs (`grep -c Duration` = 0) |
| Digests | 17 `digest` + 26 `*_digest` fields (43), all `$ref Digest` (`^sha(256\|384\|512):[0-9a-f]+$`) | 0 free-string digests |
| Identifiers | `identifier` 17/17 typed (`PackageRef` 14, `PinnedPackageRef` 3); `package` 10/14 plain `string` | see smell 5 |
| Maps vs arrays | 28 `additionalProperties` maps (14 distinct, rest are `*Root` copies), all keyed by a name or digest string | collections of records are arrays (`items`) |
| Ordering | 69 `BTreeMap` vs 26 `HashMap` hits in `api/data`; every `HashMap` is an input parameter that is sorted into the serialized type (`catalog.rs:47,108-128`, `tag.rs:61-79,174-193`, `install.rs:40,88-112` each carry a test that fails on HashMap order) | 0 `IndexMap` |
| Pretty vs compact | pretty only | `data_interface.rs:160` |
| JSON Lines | none on stdout | `grep -rln "ndjson\|jsonl"` hits only `ocx_shell/src/ci/gitlab_flavor.rs` and `conventions.rs`, neither a report |
| Vocabulary `$defs` (pattern/format) | 4: `Digest`, `Timestamp`, `DependencyName`, `EntrypointName` | lint L11/L12 forbid re-spelling them |

## 1.3 Error document (ocx)

Schema: `crates/ocx_schema/tests/golden/errors.json`; code `crates/ocx_cli/src/error_document.rs:88`. Live (`ocx --offline --format json bogus`, rc 64, stdout):

```json
{"schema_version":1,"command":"external","exit_code":64,
 "error":{"kind":"usage_error","detail":"usage","message":"...","context":{}}}
```

- `kind`: 11 closed values (`usage_error config_error data_error auth_error permission_denied not_found unavailable temp_fail unsupported io_error internal`); `exit_code`: 13 values (0,1,64,65,69,74,75,77,78,79,80,81,82); `detail`: **581** open slugs (`python3` over `errors.json` `$defs.ErrorDetail`).
- Emitted on stdout, human text on stderr, **including clap parse failures** (`ocx --offline --format json package describe pull nonesuch/x` -> JSON `invalid_command_line`, rc 64).
- No `retryable` / `forceable` flag; retry guidance is derived from `kind` (`temp_fail`, `unavailable`). `error_document.rs:364` states the exit code and `kind` say what to do next.
- `errors.json` types `schema_version` as `integer, format uint32, minimum 0`, while every report root pins `const` (minor drift).
- report-then-fail (18 leaves) never prints two documents: a shared `reported` flag suppresses the error doc (`api.rs:165-170,187-189`, `app.rs:214-227`). Live: `ocx --offline --format json self update --check` prints a report (`status: skipped`) and exits 75.

## 1.4 Test pinning (ocx): every document shape is pinned, four layers

1. Published JSON Schemas regenerated and diffed against goldens: 13 files in `crates/ocx_schema/tests/golden/` (`reports.json`, `errors.json`, `cli.json`, config, lock, ...); `crates/ocx_schema/tests/golden_schemas.rs` (100 lines).
2. Contract lint: 27 rules (L01-L18 schema, C01-C09 CLI), `crates/ocx_sdkgen/src/lint.rs:66-95`, tested in `crates/ocx_sdkgen/tests/contract_lint.rs` (869 lines); 12 permanent exemptions, `contract/exemptions.toml` (`grep -c '^\[\[exemption\]\]'` = 12: 8x C08 `--key`, 2x L06, 1x C02 `-g`, 1x L11).
3. Compat gate against a rotated baseline (`contract/baseline/{reports,errors,cli}.json`) with a break ledger: 78 acknowledged breaks (`grep -c '^\[\[break\]\]' contract/ledger.toml`), `crates/ocx_sdkgen/tests/compat_gate.rs` (769 lines).
4. Instance conformance: 25 `captured_*` real outputs, 9 `synthetic_*` edge cases (unknown enum value, unknown union tag, unknown property, version mismatch, max-safe-integer, report-then-fail), `crates/ocx_schema/contract/conformance/`; plus 80 acceptance-test files that invoke `--format json` and assert `schema_version` (`grep -rln` over `test/`).

# 2. grim (31 report types)

## 2.1 Mechanism (per-type, hand-wired)

| Fact | Evidence |
|---|---|
| `trait Printable { print_plain; print_json }`; each type implements `print_json` itself (21 of 23 files in `src/api/`), nearly all by `write_json_pretty(w, self)` | `src/cli/printer.rs:46-54`, `:82-85`; `grep -c "fn print_json" src/api/*.rs` |
| 31 `impl Printable for` | `grep -rn "impl Printable for" src \| wc -l` = 31 |
| Pretty JSON, 2-space; colour through `colored_json` when `--color` resolves on | `printer.rs:58-68` |
| Global `--format <plain\|json>` (also repeated in every subcommand's help) | `grim --help` |
| No registry of roots, no schema for report shapes; `grim schema --kind` serves 6 schemas, all for TOML inputs (`config publish lock mcp hook settings`) | `grim schema --help`; live `grim schema --kind lock` -> `$id https://grimoire.rs/schemas/grimoire-lock.schema.json` |
| `JsonSchema` derive count in `src/api/` | 0 (`grep -rn JsonSchema src/api`) |

## 2.2 Measurements

| Dimension | Count | Evidence |
|---|---|---|
| Top-level shape | 11 commands emit `{"items":[...], ...siblings}`; the rest a flat object; fetch has 3 untagged shapes; never a bare array or scalar | `docs/src/content/docs/json-interface.md:58-85`; live `status`, `lock`, `install`, `update`, `search`, `config list`, `config registry list` all object-with-`items` |
| `schema_version` in reports | **0/31** (the 4 `schema_version` hits in `src/` belong to the index stats sidecar and vote store, not CLI reports); `context` carries `"version": "0.16.0"` which is the grim version | `grep -rn schema_version src/api` = 0; live `grim context` |
| Deliberate no-discriminator rule | "Reports carry no type discriminator", versioning is additive-only | `json-interface.md:1421-1430`, `stability.md:100-135` |
| Field naming | all snake_case; 0 struct-level `rename_all`; 6 field renames, 4 of them to `ref` | `grep -c 'rename = "' src/api/*.rs`; `publish_report.rs:146,170`, `rate_report.rs:32`, `release_report.rs:89`, plus `config_report.rs:528,844` -> `type` |
| Null policy | **70/70** `Option<_>` pub fields in `src/api/` serialize as explicit `null`; 0 use `skip_serializing_if`. The attribute is *banned* in `src/api/` and says why (`install_report.rs:33`, `rate_report.rs:18`, `context_report.rs:454`, `config_report.rs:197`) | regex scan identical to the ocx one; policy text `json-interface.md:1311-1335` |
| Null-policy exceptions | `fetch` (3 untagged shapes omit empty fields, `json-interface.md:1040-1052`) and the error document's `reason/retryable/forceable/hint` | 209 `skip_serializing_if` occurrences exist in `src/` outside `src/api/` (shared fetch core, error types) |
| Lists | always present, `[]` for empty | `json-interface.md:1320-1326`; live `{"items":[]}`, `"include":[]` |
| Enums | 24 enums: 14 `rename_all = "lowercase"`, 10 `"kebab-case"` (e.g. `not-armed`, `untracked-destination`); 0 snake_case | `grep -A1 rename_all src/api/*.rs`; `artifact_status.rs:18-25` explains the kebab choice |
| Tagged unions | 1 internally tagged (`config_report.rs:322`, key `action`), 1 untagged (`config_report.rs:338`) | |
| Number types | `usize` 16, `u64` 7, floats 0; no safe-integer bound anywhere | `grep -c` on `src/api` |
| Timestamps / durations | **0** timestamp fields and 0 duration fields in any report | `grep -rn "_at\b\|timestamp" src/api/*.rs \| grep "pub "` empty |
| Digests | 4 spellings in one tool: `pinned` (6 rows: add x2, export, lock, status...), `digest` (publish x2), `manifest_digest` (release), `layer_digest` (build); all plain `String`, no vocabulary type | `add_report.rs:54,63`, `lock_report.rs:28`, `publish_report.rs:151,176`, `release_report.rs:92`, `build_report.rs:48` |
| Reference spelling | Rust field `reference` is JSON key `ref` in 4 places, JSON key `reference` in 1 (`MovedNestedBundle`) | `status_report.rs:181` vs the four renames above |
| Ordering | 2 `BTreeMap` hits, 0 `HashMap`, 0 `IndexMap`; row order is documented per command (`search` sort keys are a contract, `stability.md:685-689`) | |
| JSON Lines | `--progress json`: NDJSON on **stderr**, 3 event kinds (`start`, `advance`, `finish`), discriminator key `event`, hand-built with `json!`, declared experimental through 1.0 | `src/cli/progress.rs:62-103`; `stability.md:690-697` |
| Reports that exit non-zero with a full document | 3 commands documented | `json-interface.md:1336-1358` ("exit-interplay"); live `grim config get options.clients` (unset key) returns the report with rc 1 |

## 2.3 Error document (grim)

Documented `json-interface.md:1110-1260`, confirmed live (`grim --offline --format json describe nonesuch/x`, rc 81, stdout):

```json
{"error":{"code":"offline-blocked","exit":81,"message":"..."}}
```

- No `schema_version`, no `command` field; consumers detect it by a top-level `error` key (`json-interface.md:1128`).
- `code`: 11 closed kebab-case classes (`failure usage data unavailable io temp-fail no-permission config not-found auth offline-blocked`), `exit` mirrors the process code.
- Open, optional, omit-when-absent extras: `reason` (kebab-case subtype, 12 documented), `retryable: true`, `forceable: true`, `hint`. This is richer agent affordance than ocx's, which has no retry/force flag.
- **Clap parse failures emit no JSON at all**: plain usage text on stderr, rc 64, empty stdout (documented `json-interface.md:20-26`; live `grim --offline --format json why x/y` -> rc 64, no stdout). ocx emits the JSON error doc for the same class.

## 2.4 Test pinning (grim)

- No schema, snapshot or baseline diff for reports. Pinning is behavioural: 21 of 23 `src/api/` files carry unit tests that parse their own output (82 `from_slice/from_str` hits), `test/tests/test_json_interface.py` (591 lines, 19 tests: error document x10, `items` envelope, empty case, `config get` unset, `search` null `kind`, `describe`, `fetch` tri-shape, MCP parity), and 61 acceptance files that use `--format json` (`grep -rln "format.*json" test/tests \| wc -l`).
- Docs-as-contract: `stability.md` lists the JSON reports as frozen with additive growth; no mechanical check ties docs to code, so a stale module doc (see Verdict) survives.
- Net: shapes are pinned by example, not by schema; a removed or retyped field is caught only if a test happens to read it. ocx catches it structurally.

# 3. Inconsistency classes (counted)

Within ocx (small):
1. Timestamp vocabulary leak: `CommitInfo.timestamp` and `BuildInfo.timestamp` are plain `string` ("ISO-8601", `crates/ocx_cli/src/app/build_info.rs:46-70`); every other timestamp (18) is the whole-second `Timestamp` type (`crates/ocx_util/src/time.rs:10-14`). Live `ocx version` emits `"2026-11-15T22:24:25.935214523Z"` (9 fractional digits) which violates the vocabulary pattern. Reaches 3 roots (`VersionData`, `VerboseVersionData`, `About`).
2. `package` is a plain `string` in 10 of 14 fields, a typed ref in 4 (`PackageRef` 2, `OciIdentifier` 1, `PinnedPackageRef` 1), while `identifier` is typed 17/17. Two names for the package concept (`identifier` 17, `package` 14) coexist in one tool.
3. 8 `uint64` fields without the 2^53-1 bound that `ByteSize` has (JS consumers lose precision above it).
4. `errors.json` `schema_version` unpinned (uint32, min 0) vs `const` on reports.
5. `about.shell` serialized as `"Zsh"` (Debug-cased value) in a tool whose enums are snake_case (live `ocx about`); not a modelled enum.
6. `ocx index list nonesuch/x` -> rc 0, empty `tags`, warning only on stderr: absent package indistinguishable from empty in the JSON.

Within grim (small):
1. 4 spellings for "a digest" across reports (`pinned`, `digest`, `manifest_digest`, `layer_digest`), plain strings, no format pattern.
2. `ref` vs `reference` (4 vs 1).
3. Three different discriminator keys for "which variant": `action` (`config_report.rs:322`), `event` (NDJSON), `kind` (artifact kind; `status`/`state` for lifecycle). ocx uses `type` everywhere.
4. `context.version` is the tool version, not a shape version; a consumer cannot tell a report's shape generation.
5. Reports never carry a timestamp, so freshness-bearing data (`search` downloads, ratings) has none in the CLI documents.
6. Module doc `src/api.rs:1-8` contradicts behaviour (docs vs code).
7. No machine-readable schema for any report (0 of 31).

Across ocx and grim (large, 8 classes):

| # | Axis | ocx | grim |
|---|---|---|---|
| 1 | Optional field | omitted (169/172) | explicit `null` (70/70), omit is banned |
| 2 | Shape version in document | `schema_version` 62/62 | none 0/31; additive-only |
| 3 | Enum value spelling | snake_case 67/67 | lowercase 14 enums, kebab-case 10 enums |
| 4 | Error document | `{schema_version, command, exit_code, error{kind, detail, message, context}}` | `{error{code, exit, reason?, retryable?, forceable?, hint?, message}}` |
| 5 | Error class spelling | `not_found`, `temp_fail` | `not-found`, `temp-fail` |
| 6 | Clap parse error under `--format json` | JSON document | no JSON (plain stderr) |
| 7 | Collection envelope | `items` on 18/62 roots, other collections named | `items` on 11 commands, `sources`/`total`/`truncated` as siblings |
| 8 | Contract machinery | schema + lint + differ + ledger | prose docs + tests |

Same concept, different key: package identity (`identifier`/`package` vs `name`+`source`+`ref`/`reference`), digest (`digest`/`*_digest` typed vs `pinned`/`digest` untyped), discriminator (`type` vs `action`/`event`), tool-version field (`version` in ocx `about`/`version` roots, `version` in grim `context`).

# 4. What an agent gets wrong if it copies across (consequences)

An agent that adds a field to a grim report using ocx habits (`skip_serializing_if`) violates the grim null policy; the reverse leaves `null`s that ocx lint L03 forbids. An agent adding a `schema_version` to a grim report would break the grim "additive, no version" doctrine, and omitting it in ocx fails to compile (`Printable`). These are the cross-tool traps worth a rule.

# Top smells (ranked, with counts)

1. **Null-vs-omit policy fork between tools**: ocx 169/172 optional fields omitted; grim 70/70 null, `skip_serializing_if` banned in `src/api/`. Same rule needs an explicit "match the tool's declared policy" check.
2. **No versioned or schema-checked report contract in grim**: 0/31 reports carry `schema_version`; 0 JSON Schemas for reports (6 for TOML inputs); shapes pinned only by example tests. ocx: 62/62 and 13 goldens.
3. **Error document divergence**: 2 shapes, 2 spellings of the class slug (`temp_fail` vs `temp-fail`), `exit_code` vs `exit`, `kind/detail` vs `code/reason`, and clap parse errors JSON in ocx (1 class) vs plain in grim (documented hole).
4. **Enum-value case split**: ocx 67/67 snake_case; grim 10 kebab-case + 14 single-word lowercase enums.
5. **ocx timestamp vocabulary leak**: 2 of 20 timestamp fields untyped and live-emitting nanoseconds against a whole-second contract (3 roots).
6. **Identity vocabulary drift**: ocx `identifier` (17, typed) vs `package` (14, 10 untyped); grim digest in 4 spellings, `ref` vs `reference` 4:1.
7. **Unbounded 64-bit integers**: 8 ocx `uint64` + 7 grim `u64` report fields with no safe-integer note (1 bounded type out of 9 candidates in ocx).
8. **Discriminator key drift**: ocx `type` (15 unions) vs grim `action`/`event`/`kind`.
9. **Stale docs**: grim `src/api.rs:1-8`; `test_json_interface.py:5` wrong doc path.
10. **No stdout JSON Lines contract in either tool**: grim NDJSON on stderr, experimental, `json!`-built, unversioned; ocx none (so no precedent for streaming reports; `ux-agent-interfaces` already covers JSONL events generically).

# Patterns worth encoding (already done well, consistently)

1. **Global `--format plain|json`, one document per invocation on stdout, logs and warnings on stderr** (both tools; grim `json-interface.md:15-35`, ocx `--help`). Count: 100% of report-producing commands.
2. **Object root always, never a bare array**: ocx 62/62 (lint L09/L13), grim 0 bare arrays. Collections are `items` (ocx 18, grim 11) so siblings can be added.
3. **`items` always present, `[]` when empty** (both tools; live ocx `clean`, `lock`, `index catalog`; grim `status`, `lock`, `config list`).
4. **snake_case field names** (ocx 1393/1395, grim all). Deviations are only borrowed spec keys and carry a written exemption.
5. **One choke-point type per tool** so a report cannot skip the envelope: ocx `Printable` with `SCHEMA_VERSION` + `ROOT` as required consts, `compile_fail` doctests.
6. **Typed vocabularies instead of free strings**: ocx `Digest`, `Timestamp`, `DependencyName`, `EntrypointName` `$defs` plus lint L11/L12 forbidding re-spelling; ocx digests 43/43 typed.
7. **Deterministic key order**: ocx converts every `HashMap` input to a sorted `BTreeMap`/`Vec` and pins it with a test that fails on hash order (`catalog.rs`, `tag.rs`, `install.rs`); no `IndexMap`, no floats in either tool.
8. **Error document on stdout, human text on stderr, class slug + exit code** (both); grim adds the omit-when-absent `reason` / `retryable` / `forceable` / `hint` triplet that tells an agent what to do next without parsing prose.
9. **Closed enum with one unknown arm and an additive rule**: ocx `x-ocx-enum` form + tagged unions with an unknown arm (15 unions, `synthetic_unknown_*` conformance cases); grim "readers must ignore unknown fields" (`json-interface.md:1329`).
10. **Mechanical contract gates**: ocx lint (27 rules, 12 exemptions) + baseline differ (78 ledger entries) + captured-instance conformance; the rule list at `crates/ocx_sdkgen/src/lint.rs:66-95` is directly portable as a deterministic checklist (no anyOf, no type array, no null, snake_case props and enums, description on every property, `schema_version` wrapper, no top-level `error`, vocabulary `$ref`s, no `additionalProperties:false`).
11. **Documented non-zero-with-report set** (ocx `report_then_fail` 18 leaves, grim 3 commands) with a guard that stops two documents reaching stdout (`reported` flag, ocx `api.rs:165-170,187-189`).
12. **Documented evolution rule**: grim adds fields only, keeps always-present semantics so "null" means not applicable and "absent" means older tool (`json-interface.md:1311-1316`); ocx bumps `schema_version` per root on breaking change with a ledger (`contract/ledger.toml` header).

# Open questions for the authoring pass

- Which policy does the catalog encode as the default for a **new** tool: ocx (omit + `schema_version` + published schema) or grim (null + additive)? Both are internally defensible; the measurable rule is "pick one per tool, declare it in a doc, enforce it with a test". A portable rule can only say "match the adopting repo's declared policy; if none, use the ocx form" and give a grep for each form.
- grim has no report schema to lint against; any deterministic check for grim today is a grep over `src/api/` (`skip_serializing_if` present => violation; `Option<` pub field without null-documentation).
