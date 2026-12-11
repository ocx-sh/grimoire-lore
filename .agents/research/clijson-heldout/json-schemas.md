---
title: "Held-out round: the schema rulesets (JSCH, JDOC-EVO schema rows, FAM-GATE schema lint) applied to 18 schemas outside the fleet"
agent: claude-code subagent (clijson wave 2 held-out round, schemas lane)
model: sonnet (claude-sonnet-5-5)
date: 2026-12-11
program: clijson
tools:
  schemas_fetched_2026-12-11:
    - "package.json, tsconfig, github-workflow, pyproject, cargo: SchemaStore, https://json.schemastore.org/<name> (301 to https://www.schemastore.org/<name>)"
    - "renovate: https://docs.renovatebot.com/renovate-schema.json"
    - "biome: https://biomejs.dev/schemas/latest/schema.json"
    - "compose-spec: compose-spec/compose-spec main, schema/compose-spec.json"
    - "SARIF 2.1.0: oasis-tcs/sarif-spec main, sarif-2.1/schema/sarif-schema-2.1.0.json"
    - "MCP 2025-11-25: modelcontextprotocol/modelcontextprotocol main, schema/2025-11-25/schema.json"
    - "OpenAPI 3.1 meta-schema: https://spec.openapis.org/oas/3.1/schema/2022-10-07"
    - "CloudEvents: cloudevents/spec main, cloudevents/formats/cloudevents.json"
    - "CycloneDX 1.6: CycloneDX/specification master, schema/bom-1.6.schema.json"
    - "SPDX 2.3(.1): spdx/spdx-spec branch support/v2.3, schemas/spdx-schema.json (the development/v2.3.1 path is 404)"
    - "ruff.schema.json (astral-sh/ruff main), uv.schema.json (astral-sh/uv main), config.schema.json (openai/codex main, codex-rs/core): schemars"
    - "yutto schemas/config.json (yutto-dev/yutto main): pydantic model_json_schema()"
  runtime: "python 3.14.10 (stdlib, -I); node v26.13.1; ajv 8.20.0 (+ ajv-draft-04); ajv-formats 3.0.1; ruff 0.17.7; uv 0.13.14; cargo 1.100.1; curl; gh"
method: "One stdlib linter (lint.py, extra.py, extra2.py, matrix.py in the scratchpad) implements the Algorithm line of each schema-lint row literally. Ajv strict compiles, curl of every $id, and binary probes (ruff, uv, cargo with a $schema key) run the Verification cells that need a tool. Source-repo greps (gh api) for generator call sites and fixtures. A judgment sample of 9 properties for JSCH-16. Nothing in the repository was modified."
scratchpad: /tmp/claude-1000/s/645331188365/scratchpad/held-schemas
---

# Held-out result: schema rules against 18 foreign schemas

Counts: **15 MUST rows with defensible violations** (section 1), **18 unclear rows** (section 2), **6 new failure classes** (section 3), **9 dead or misleading checks** (section 4), **9 rules that found real defects** (section 5). Matrix totals: 38 rows x 18 tools = 684 cells, 273 VIOLATES, 136 PASS, 39 RULE UNCLEAR, 236 NOT APPLICABLE.

Legend for every table: P = PASS, V = VIOLATES, ? = RULE UNCLEAR, - = NOT APPLICABLE. Tool codes: pkg package.json, tsc tsconfig, gha github-workflow, pyp pyproject, ruff ruff (schemars), bio biome, cgo cargo, ren renovate, cmp compose-spec, sar SARIF 2.1.0, mcp MCP 2025-11-25, oas OpenAPI 3.1, ce CloudEvents, cdx CycloneDX 1.6, spdx SPDX 2.3, uv uv (schemars), cod codex config (schemars), yut yutto (pydantic).

## Subjects and class labels

Class is the JSCH-08 label I assigned (the rule needs a registry; none exists for foreign schemas, see U2). Columns: closed objects / all objects (JSCH-08), null-union nodes (JSCH-10), non-registry `format` values (JSCH-11), property description coverage (JSCH-14), description hits of the JSCH-15 regex.

| Code | Schema | class/source format | dialect | closed/objects | null nodes | bad formats | descr. | JSCH-15 hits |
|---|---|---|---|---|---|---|---|---|
| pkg | package.json | input/json | draft-07/schema# | 15/50 | 2 | 0 | 80.5% | 0 |
| tsc | tsconfig | input/json | draft-07/schema# | 0/22 | 330 | 0 | 98.9% | 41 |
| gha | github-workflow | input/yaml | draft-07/schema# | 30/80 | 52 | 0 | 81.7% | 0 |
| pyp | pyproject | input/toml | draft-07/schema# | 13/30 | 0 | 0 | 82.4% | 0 |
| ruff | ruff (schemars) | input/toml | draft-07/schema# | 33/48 | 343 | 21 | 95.6% | 72 |
| bio | biome | input/json | draft/2020-12/schema | 1862/1874 | 3283 | 31 | 49.7% | 1 |
| cgo | cargo | input/toml | draft-07/schema# | 7/47 | 0 | 3 | 82.2% | 35 |
| ren | renovate | input/json | draft-07/schema# | 56/351 | 28 | 0 | 100.0% | 5 |
| cmp | compose-spec | input/yaml | draft/2020-12/schema | 67/81 | 15 | 0 | 99.4% | 0 |
| sar | SARIF 2.1.0 | output/json | draft-04/schema# | 52/69 | 1 | 0 | 100.0% | 0 |
| mcp | MCP 2025-11-25 | wire/json | draft/2020-12/schema | 0/236 | 1 | 3 | 69.7% | 0 |
| oas | OpenAPI 3.1 | input/yaml | draft/2020-12/schema | 28/89 | 0 | 2 | 0.0% | 0 |
| ce | CloudEvents | wire/json | draft-07/schema# | 0/2 | 6 | 0 | 100.0% | 0 |
| cdx | CycloneDX 1.6 | output/json | draft-07/schema# | 114/117 | 0 | 0 | 99.8% | 0 |
| spdx | SPDX 2.3 | output/json | draft/2019-09/schema | 22/23 | 0 | 0 | 87.3% | 0 |
| uv | uv (schemars) | input/toml | draft-07/schema# | 22/41 | 276 | 3 | 89.1% | 18 |
| cod | codex config (schemars) | input/toml | draft-07/schema# | 132/201 | 0 | 98 | 45.2% | 3 |
| yut | yutto (pydantic) | input/toml | - | 0/7 | 18 | 0 | 0.0% | 0 |

`tsc`, `bio`, `ren` null counts are JSON-source schemas, so JSCH-10 does not apply to them (n/a in the matrix). Yutto has no `$schema` at all (pydantic does not emit one).

## Per-rule table

Rows: every JSCH row, every JDOC-EVO row whose cell reads a schema, and the schema-readable rows of JDOC-NAME, JDOC-SHAPE, SEAM and FAM-VOC. The four right columns count P, V, ?, n/a.

| Rule | pkg | tsc | gha | pyp | ruff | bio | cgo | ren | cmp | sar | mcp | oas | ce | cdx | spdx | uv | cod | yut | P | V | ? | n/a |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| JSCH-01 | V | V | V | V | V | P | V | V | P | V | P | P | V | V | V | V | V | V | 4 | 14 | 0 | 0 |
| JSCH-02 | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | 0 | 18 | 0 | 0 |
| JSCH-03 | V | V | V | V | V | V | V | V | V | ? | ? | ? | V | ? | ? | V | V | V | 0 | 13 | 5 | 0 |
| JSCH-04 | V | V | V | V | - | - | P | P | - | V | - | V | - | V | V | - | - | - | 2 | 8 | 0 | 8 |
| JSCH-05 | - | - | - | - | V | - | - | - | - | - | - | - | - | - | - | V | ? | V | 0 | 3 | 1 | 14 |
| JSCH-06 | - | - | - | - | P | - | - | - | - | - | - | - | - | - | - | P | V | ? | 2 | 1 | 1 | 14 |
| JSCH-07 | P | P | P | P | - | - | P | - | - | - | - | - | - | - | - | - | - | - | 5 | 0 | 0 | 13 |
| JSCH-08 | V | V | V | V | P | V | V | V | V | V | ? | V | P | V | V | V | V | V | 2 | 15 | 1 | 0 |
| JSCH-09 | P | P | V | P | P | P | P | P | P | P | P | P | P | P | P | V | V | P | 15 | 3 | 0 | 0 |
| JSCH-10 | - | - | V | P | V | - | P | - | V | - | - | P | - | - | - | V | P | V | 4 | 5 | 0 | 9 |
| JSCH-11 | V | P | P | V | V | V | V | P | P | V | V | V | V | V | P | V | V | P | 6 | 12 | 0 | 0 |
| JSCH-12 | V | V | V | V | V | V | V | V | V | V | P | V | V | V | V | V | V | P | 2 | 16 | 0 | 0 |
| JSCH-13 | P | P | - | - | P | P | V | P | - | P | P | - | P | P | P | V | - | - | 10 | 2 | 0 | 6 |
| JSCH-14 | V | V | V | V | V | V | V | V | V | P | V | V | V | V | V | V | V | V | 1 | 17 | 0 | 0 |
| JSCH-15 | P | V | P | P | V | V | V | V | P | P | P | P | P | P | P | V | V | P | 11 | 7 | 0 | 0 |
| JSCH-16 | V | - | - | - | P | P | - | P | P | V | V | - | - | - | - | P | P | - | 6 | 3 | 0 | 9 |
| JSCH-17 | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | 0 | 18 | 0 | 0 |
| JSCH-18 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | 0 | 0 | 0 | 18 |
| JSCH-19 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | 0 | 0 | 0 | 18 |
| JSCH-20 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | 0 | 0 | 0 | 18 |
| JSCH-21 | V | P | V | P | V | V | V | V | V | V | P | P | P | V | P | P | V | P | 8 | 10 | 0 | 0 |
| JDOC-NAME-01 | V | V | V | V | V | V | V | V | P | V | V | V | P | V | V | V | V | P | 3 | 15 | 0 | 0 |
| JDOC-NAME-03 | V | V | V | V | V | V | V | V | V | V | V | V | - | V | V | V | V | P | 1 | 16 | 0 | 1 |
| JDOC-NAME-18 | - | - | - | - | V | V | V | V | V | V | V | - | - | V | V | V | V | V | 0 | 12 | 0 | 6 |
| JDOC-EVO-01 | ? | ? | ? | ? | ? | ? | ? | ? | ? | V | V | ? | V | V | V | ? | ? | ? | 0 | 5 | 13 | 0 |
| JDOC-EVO-02 | - | - | - | - | - | - | - | - | V | V | - | - | V | V | V | - | - | - | 0 | 5 | 0 | 13 |
| JDOC-EVO-08 | - | - | - | V | V | - | V | - | V | - | - | - | - | V | V | V | - | - | 0 | 7 | 0 | 11 |
| JDOC-EVO-15 | - | - | - | - | - | - | - | - | - | V | P | - | P | V | V | - | - | - | 2 | 3 | 0 | 13 |
| JDOC-EVO-16 | - | - | - | - | - | - | - | - | - | V | V | - | - | V | V | - | - | - | 0 | 4 | 0 | 14 |
| SEAM-03 | P | P | P | P | P | P | V | V | P | - | - | P | - | - | - | P | P | P | 11 | 2 | 0 | 5 |
| SEAM-04 | P | P | P | P | V | P | P | P | V | - | - | P | - | - | - | V | P | V | 9 | 4 | 0 | 5 |
| JDOC-SHAPE-08 | - | - | - | - | - | - | - | - | - | V | V | - | - | V | V | - | - | - | 0 | 4 | 0 | 14 |
| JDOC-SHAPE-09 | - | - | - | - | - | - | - | - | - | V | V | - | - | V | V | - | - | - | 0 | 4 | 0 | 14 |
| FAM-VOC-03 | P | P | P | P | P | P | V | V | V | V | V | P | P | V | V | V | V | P | 9 | 9 | 0 | 0 |
| FAM-VOC-18 | P | P | P | P | P | P | P | P | P | V | P | V | P | P | P | P | P | P | 16 | 2 | 0 | 0 |
| FAM-VOC-20 | - | V | - | - | - | V | - | V | - | - | V | V | - | - | - | V | V | - | 0 | 7 | 0 | 11 |
| JDOC-NAME-08 | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | 0 | 0 | 18 | 0 |
| JDOC-NAME-23 | V | - | P | P | P | P | V | P | V | V | V | V | P | V | V | P | V | - | 7 | 9 | 0 | 2 |

### Evidence per row (command and output)

All commands ran under `/tmp/claude-1000/s/645331188365/scratchpad/held-schemas`. `lint.py` walks schema positions only (name maps such as `properties` are skipped, as JSCH-11 asks), so a property named `format` is not misread.

- **JSCH-01** `python3 -I -c 'root["$schema"] == "https://json-schema.org/draft/2020-12/schema"'`: P for bio, cmp, mcp, oas (4). V for 14: draft-07 x 11, draft-04 (sar), 2019-09 (spdx), missing (yut).
- **JSCH-02** regex `^https://[^/#]+/schemas/([a-z0-9]+(-[a-z0-9]+)*)/v([1-9][0-9]*)\.json$`: 0 of 18 match. 7 have no `$id` (ruff, bio, mcp, ce, uv, cod, yut), `cmp` has the relative `compose_spec.json`, `spdx` and `cdx` use `http://`.
- **JSCH-03** needs a baseline; I applied the URL-can-express-a-break reading. V x13 (one moving URL), ? x5 (sar `v2.1.0/errata01` path, cdx `bom-1.6`, spdx `/2.3`, oas date `2022-10-07`, mcp dated directory: a version in the URL, but not `vN`).
- **JSCH-04** `curl -sS -o body -w '%{http_code}' "$id"` (no `-L`, as written): `package`, `tsconfig`, `github-workflow`, `pyproject` -> `301 https://www.schemastore.org/<name>`; `cdx` -> `301 https://cyclonedx.org/...`; `spdx` -> `301`, then 404 after redirect (`http://spdx.org/rdf/terms/2.3`). `cargo`, `renovate`, `sarif`, `oas` -> 200 with a body equal to the fetched file. 7 schemas have no resolvable `$id`: n/a.
- **JSCH-05** `gh api repos/astral-sh/ruff/contents/crates/ruff_dev/src/generate_json_schema.rs`: `SchemaSettings::draft07()` then `into_root_schema_for::<Options>()` (dialect named, contract not named: V). uv: same call (line 94). codex: `use schemars::r#gen::SchemaSettings` in `codex-rs/config/src/schema.rs`, contract not inspected (?). yutto: `YuttoSettings.model_json_schema()` with no `mode=` (V, the grep catches it). Other 14: n/a, the generator was not inspected.
- **JSCH-06** ruff and uv ship `Mode::Check` (text compare of the regenerated file against the committed one): P. codex `config_schema_matches_fixture` parses both sides to `serde_json::Value` and trims one trailing newline, so it is not byte-equal: V. yutto: the script only writes; no check seen (?).
- **JSCH-07** `gh api repos/SchemaStore/schemastore/git/trees/master?recursive=1`: `src/test/` and `src/negative_test/` hold fixtures for package (49/17), tsconfig (20/5), github-workflow (44/25), pyproject (74/58), cargo (12/5): P for fixtures. No `expected-reasons` file was found in the listing, so the reason-binding half of the rule is unverified. The other 13 were not inspected: n/a.
- **JSCH-08** counts above. Input class: only ruff has 0 open objects (P). bio has 2 open of 1874. Output class: sar 52/69, cdx 114/117, spdx 22/23 closed (V, deliberate, see FP4). ce open (P). mcp is open at 164 objects with 72 declared maps and 0 closed: ? (U1).
- **JSCH-09** walk of every `allOf`, resolving local `$ref`: gha 3, uv 1, cod 59 hits. All 63 are harmless (single-branch wrapper, or the siblings are `not: required` branches). FP5.
- **JSCH-10** nodes with `null` in `type` or a `{type:null}` arm: ruff 343, uv 276, yut 18 (real). gha 52 and cmp 15 are YAML (FP6). cod 0, cgo 0, pyp 0.
- **JSCH-11** unregistered: ruff `uint` 15, `uint8` 1, `uint16` 2, `int` 1, `int64` 1, `double` 1; bio `uint8` 11, `uint16` 18, `uint32` 1, `uint64` 1; cgo `uint32`, `semver`, `semver-requirement`; uv `uint` 3; cod 98 (`uint` 34, `uint64` 19, `int64` 17, `uint32` 7, `double` 7, `uint16` 9, `uint8` 4, `int32` 1); mcp `byte` 3; oas `media-range` 2. Registered `email`/`uri-reference`/`idn-email` without an anchored `pattern`: pkg 2, pyp 1, sar 1, oas 4, ce 1, cdx 2.
- **JSCH-12** key walk against the 2020-12 vocabulary at schema positions: `definitions` 1 in every draft-07 schema, tsc `markdownDescription` 127 + `allowTrailingCommas`, ren `markdownDescription` 391, cdx `meta:enum` 32, `x-taplo` 142 (cgo) and 27 (pyp) fail `^x-<owner>-`. Ajv2020 `strict:true`: see section 4 D1.
- **JSCH-13** probes: `ruff check --config ruff.toml` with `"$schema" = "..."` as line 1 -> `Failed to parse ... TOML parse error at line 1, column 1` (P, trap confirmed); with `#:schema ...` -> `All checks passed!`. `uv pip list --config-file uv.toml` -> `warning: Ignoring unknown setting "$schema" in uv.toml`, rc 0 (V by the cell, FP8). `cargo metadata` on a `Cargo.toml` with a `"$schema"` key -> valid metadata, no warning (V by the cell). JSON-source schemas: root open or `$schema` declared: P.
- **JSCH-14** property coverage in the table above; root `title`+`description` present only for bio, cgo, cmp, sar, uv, cod; only sar reaches 100% with both. oas 0/161 (the meta-schema documents through `$comment`/spec text), yut 0/62.
- **JSCH-15** literal regex hits 173 on the `[`` alternative. Only 14 are bare intra-doc links (`[`LineEnding::Lf`]`, `[`crate::types::Notice`]`); 159 are markdown links `[`x`](url)`. Real leaks: ruff `[`crate::DebugText`]`, codex "Raw MCP config shape used for deserialization ... exhaustively destructuring this struct". See D3.
- **JSCH-16** judged on 9 properties with the "default-and-unit read" (U9): P x6 (ruff `line-length`, bio `lineWidth` "1 through 320, defaults to 80", ren `prHourlyLimit` "0 means no limit", cmp healthcheck `interval` "Default: 30s", uv `concurrent-builds`, cod `max_bytes` "If set"), V x3 (mcp `ttl` has the unit but no absence meaning, sar `rank` carries `default:-1.0` only in a keyword, pkg `version` no absence meaning).
- **JSCH-17** root `examples`: 0 of 18. Properties that need examples (pattern, uri/date-time, `_id|_at|...`): oas 0/19, ren 0/127, sar 0/36, cdx 2/28, pyp 2/5.
- **JSCH-18, 19, 20** n/a: none of the 18 files is handed to an LLM API or is an MCP server. The MCP `Tool.inputSchema` requires `type: "object"` and allows `$schema`; `outputSchema` exists in the spec.
- **JSCH-21** prose "valid values|must be one of" without keyword: pkg 1, cgo 1, bio 2, cod 2, cdx 1. Single-value `enum`: cod 74 (schemars draft-07 emits `oneOf` of single-value enums with a description each), cgo 8, cdx 4, gha 3, sar 2, ruff 1, cmp 1, ren 1.
- **JDOC-NAME-01, -03** key and enum regex over schema positions: 15 and 16 violators. P: cmp, ce, yut (keys); yut (values). Examples of bad values: SPDX `Apache-2.0`, `SHA1`, tsconfig `ES2022`, MCP `tools/call`.
- **JDOC-NAME-18** integer nodes with no narrow format (int8/16/32, uint8/16/32), no `const`, and not bounded on both sides: 12 tools violate (sar 42/42, cod 56/70, cmp 26/29, ren 20/20).
- **JDOC-EVO-01** `properties.schema_version` at the root: 0 of 18. Version-like markers: sar `version` (`enum:["2.1.0"]`), cdx `specVersion`+`version`, spdx `spdxVersion`, ce `specversion` (`$ref` to `{type:string,minLength:1}`), cmp `version`, pkg `version` (package version, not a marker).
- **JDOC-EVO-02** pinned integer `const`: sar string `enum`, cdx string, spdx string, ce string `minLength:1`, cmp string: 0 of 5 pass.
- **JDOC-EVO-08** 75 `deprecated:true` nodes (ruff 53, cgo 5, cmp 4, cdx 4, spdx 4, uv 3, pyp 2); 0 have a description starting `Deprecated: use`. Spellings seen: `[Deprecated] ...`, `DEPRECATED: ...`, `"default_features" is deprecated. Use ...`, empty.
- **JDOC-EVO-15, -16** applied to the 5 output/wire schemas (sar, cdx, spdx, ce, mcp). Closure: sar, cdx, spdx V. Open-enum markers: 0 of 77 enums in sar/cdx/spdx/mcp carry one (V).
- **SEAM-03** collisions after stripping `-`/`_`/case: cgo 7 (`dev-dependencies`/`dev_dependencies`, `build-dependencies`/`build_dependencies`, `default-features`/`default_features`, ...), ren 1 (`pip-tools`/`pipTools`).
- **SEAM-04** `no-` keys: uv 25 (`no-binary`, `no-build-isolation`, ...), cmp 2 (`no_cache`, `no_cache_filter`), ruff 2, yut 2.
- **JDOC-SHAPE-08, -09** `required` membership of array and boolean properties on the output/wire schemas: arrays sar 6/98, cdx 4/168, spdx 3/31, mcp 18/37; booleans sar 1/4, cdx 0/8, spdx 0/4, mcp 0/14.
- **FAM-VOC-03** forbidden keys `package|ref|reference|pinned|action|state|page|created`: V x9 (cgo `package`, cdx `ref`/`created`/`state`, spdx `reference`/`created`, mcp `ref`/`action`, ...). FAM-VOC-18 forbidden `schema|schemaVersion|format_version`: sar `schema`, oas `schema` x3. FAM-VOC-20 `_url`/`Url` properties without `format:uri` and `^https?://`: 7 tools.
- **JDOC-NAME-08** "plural nouns" is not decidable without a word list: `_list|_array|List|Array` suffix hits are 0 on all 18 (the deterministic half passes), the plural half is U13.
- **JDOC-NAME-23** bare `{type:string}` for `digest|version|ref` properties: 9 V (ren 0/1174 because `version` there is not a bare string).

### Rows not applied (n/a by class)

These rows decide on a binary, a sample, a reader, a ledger or source code, none of which a published schema carries. NOT APPLICABLE for all 18 tools:
- ARGS-VAL-01..27, ARGS-CMD-01..17, ARGS-EVO-01..18 (CLI surface).
- JDOC-NAME-02, -04..-07, -09..-17, -19..-22, -24..-26 (sample bytes, timestamps, JSON Lines; -09 and -14 name a schema cell but need a family type).
- JDOC-SHAPE-01..07, -10..-32 except -08 and -09 (output samples and error documents; -02, -03 and -11 name schema cells but need an emitting command or a baseline).
- JDOC-EVO-03, -04..-07, -09..-14, -17..-24 (reader behaviour, ledger, baseline, fixtures; -05, -07, -09 need a baseline diff, which a single published revision cannot give).
- SEAM-01, -02, -05..-26, -28 (flag, env, config precedence, `config why`).
- FAM-VOC-01, -02, -04..-17, -19 (family registry).
- FAM-GATE-01..23: all describe the checker machinery. The schema-lint rows (-10, -14) reduce to JDOC-NAME-01/-03 above and to a contract manifest that foreign schemas lack. -11 and -18 pin validators and differs: no schema carries them.

## 1. False positives: MUST rows that respected tools violate on purpose (15 rows)

Each entry: tools, their reason, proposed change. "Pinned" rows are house defaults, but their rationale text claims a failure the foreign tool does not have.

1. **JSCH-01 (MUST, pinned)**, 14 of 18 not 2020-12. Reason: SchemaStore CONTRIBUTING says "We recommend using the `draft-07` JSON schema version. Later versions ... are not yet recommended ... until IDE and language support improves". ruff (`scripts/update_schemastore.py`) and uv name `SchemaSettings::draft07()` for that reason. sar is a 2019 OASIS standard on draft-04; cdx/ce publish draft-07. Change: add the exception clause "a schema bound to a registry that requires another draft (SchemaStore: draft-07) is exempt when the profile is recorded; the 2020-12 primary exists only if the owner publishes both".
2. **JSCH-02 (MUST, pinned)**, 0 of 18. Reason: foreign registries own their URL shape (SchemaStore `<name>.json`, standards `v2.1.0/errata01/os/...`, `bom-1.6.schema.json`, OpenAPI date `2022-10-07`). No foreign schema can match `/schemas/<kind>/v<N>.json` without breaking its own consumers. Change: scope the MUST to schemas the adopter publishes, and let a foreign vocabulary pass with a cited decision (the rule already says "borrowed third-party schemas (OCI image-index) are exempt by the registry"; the rationale line should say so).
3. **JSCH-03 (MUST)**, 13 V. Reason: a SchemaStore schema describes the current input of a moving tool, not a document version. It keeps the URL on purpose (CONTRIBUTING "Preserving schema names": the old name must keep resolving, via a `$ref` stub). Change: exempt class A/A' editor schemas from the `v<N+1>` requirement; require instead the tool-release range in a `$comment`.
4. **JSCH-08 (MUST, pinned), authored input closed**, 13 of 14 input schemas have open objects. Reason (SchemaStore): "Do not blindly add `additionalProperties: false`: new properties that are supported by a new tool version ... should not error; the schema may be extended by a tool that you have no knowledge of", and the same for enums. Only ruff closes everything (its reader is strict). The rule has no class A' (JDOC-EVO-22). Change: split `input` into `input-strict` (one reader version, closed) and `input-fleet` (editor schema read across versions, open; strictness by a separate lint profile).
5. **JSCH-08 and JDOC-EVO-15 (MUST, pinned), output schemas open; JDOC-EVO-16 (MUST), enum additions breaking unless marked open.** sar closes 52/69 objects, cdx 114/117, spdx 22/23, with enumerations closed. Reason: every additive change in these standards publishes a new schema and a new marker value (SARIF 2.1.0 -> 2.2.0, CycloneDX 1.5 -> 1.6, which adds enum members), consumers pin the marker, and extension has a declared slot (SARIF `PropertyBag`, CycloneDX `properties`/`externalReferences`). The rule's failure ("every additive release breaks closed validators") needs an unversioned output. Change: "exempt when the marker bumps on every additive change AND the schema declares an extension slot".
6. **JSCH-09 (MUST)**, 63 hits, 0 real. gha: `allOf` of `[closed object, {not:{required:[a,b]}}, ...]` (mutually-exclusive keys, no sibling properties). uv/cod: schemars draft-07 wraps `$ref` plus a description in `allOf:[{$ref}]` (59 in codex). Reason: the trap exists only when another branch contributes properties. Change: "A branch with `additionalProperties:false` is a finding when another branch of the same `allOf` declares `properties` or a `$ref` to an object."
7. **JSCH-10 (MUST), YAML half**, gha 52 and cmp 15 null nodes. Reason: YAML has null: `on: {push: }` and compose `networks: {default: }`, `environment: {KEY: }` (compose `list_or_dict` text: "Value for the key, which can be a string, number, boolean, or null"). Change: "TOML only. A YAML schema keeps `null` only where the reader accepts an empty value; list the pointers in the registry". The TOML half is right (ruff 343, uv 276).
8. **JSCH-11 (MUST)**, three separate over-reaches. (a) `int32`, `int64`, `float`, `double`, `byte`, `password` are OpenAPI-registered formats that Ajv + ajv-formats 3.0.1 compile and enforce (`int32` rejects 2^40, probed); the rationale says such formats are "inert". Only `uint*` and invented values are inert. (b) the lint demands an anchored `pattern` for every `email`/`uri-reference`/`idn-*`, 11 nodes in 6 tools (pkg, pyp, sar, oas, ce, cdx), while the rule text asks it only for formats "a safety or routing decision depends on". (c) the registry list includes `iri-reference`, `idn-email`, which Ajv strict cannot compile (cdx fails: `unknown format "iri-reference"`). Change: (a) split inert `uint*` from enforced numeric formats, (b) lint only formats on a registry `safety` list, (c) mark registry values unsupported by the pinned validator.
9. **JSCH-13 (MUST)**, uv and cargo tolerate the `$schema` key (uv: `warning: Ignoring unknown setting`, rc 0; cargo: silent). The cell requires the loader to reject it. Reason: tolerant loaders make the key harmless; ruff rejects. Change: "assert the scaffolder writes `#:schema`; if the loader rejects `$schema`, the rule is MUST NOT write it; if it ignores it, SHOULD NOT".
10. **JDOC-NAME-01 and -03 (MUST)**, 15 and 16 of 18 violate. Reason: the keys are the file format's public vocabulary and are read by existing consumers: `devDependencies`, `build-system` (PEP 621), `working-directory`, SARIF `inlineExternalProperties`, MCP `mimeType`; values are external registries (SPDX license ids, SPDX checksum algorithms `SHA1`, TypeScript `target` values `ES2022`, JSON-RPC method names `tools/call`). Only the exemption ledger can carry these today. Change: scope to "documents this tool owns; a format defined by a third-party spec is exempt as a whole by one registry line", not per-key ledger rows.
11. **JDOC-EVO-02 (MUST)**, 0 of 5 marker-bearing schemas pass. Reason: borrowed standards pin the marker as a string (`"2.1.0"`, `"1.6"`, `SPDX-2.3`); JDOC-EVO-01 allows borrowed spellings, JDOC-EVO-02 has no such carve-out. SARIF is draft-04, which has no `const`, so the check "integer plus positive integer const" cannot be satisfied there at all. Change: add "or the borrowed standard's own published value, pinned by `const` (draft-06+) or a one-member `enum`".
12. **JDOC-SHAPE-08 and -09 (MUST)**, arrays 31/334 and booleans 1/30 required in the output schemas of sar, cdx, spdx, mcp. Reason: the cell conflates schema requiredness with emission. A published reader schema keeps old-version documents valid; SARIF additionally gives an absent array a different meaning from `[]` for some properties. Change: "required in the writer (closed copy) schema, or on the ledger; the published reader schema may stay optional".

That is 12 numbered entries covering 15 rows (JSCH-01, -02, -03, -08, -09, -10, -11, -13; JDOC-NAME-01, -03; JDOC-EVO-02, -15, -16; JDOC-SHAPE-08, -09).

Not counted as false positives: FAM-VOC-03 (9 V on `package`, `ref`, `state`, `action`) is a family-scope rule; it does not claim foreign vocabularies. JSCH-12, -14, -15, -17, -21 are SHOULD or CONSIDER.

## 2. Unclear rules (18)

Each: the ambiguous words, why I could not apply them literally, replacement text.

1. **JSCH-08** "wire files that many reader versions read are closed in the writer/CI schema while their readers stay tolerant". MCP publishes one schema for third-party implementers; is it the "writer/CI schema"? Replace: "A schema published for third-party implementers of a protocol (class `public-wire`) stays open at every object that has an extension slot and is closed elsewhere; the closed writer copy is derived in the implementer's own CI."
2. **JSCH-08** class assignment "authored input closed". Which class is a SchemaStore schema read by editors and by 5 tool versions? JDOC-EVO-22 calls it A', JSCH-08 has no A'. Replace as in FP4.
3. **JSCH-02** "`<kind>` equals the generator or CLI kind" and the verification "Regex over `$id` plus a kind-name cross-check". Foreign schemas have no kind registry (`kinds.toml` is the fleet's own). Replace: "`<kind>` equals the registry kind; with no registry, the lowercase hyphenated document name".
4. **JSCH-03** "keep the document's in-band version marker equal to `N`". For a marker such as `"2.1.0"` or a date, N is undefined. Replace: "equals the integer `N`, or for a borrowed marker, the major component of its published value".
5. **JSCH-10** "Keep `null` out of any schema whose source format is TOML or YAML". YAML has null. Replace: "TOML sources contain no null; YAML sources contain null only at pointers the registry lists".
6. **JSCH-11** "Back every `format` that a safety or routing decision depends on with an anchored pattern" versus the lint "require a sibling `pattern` ... for `email`, `uri-reference`, `idn-*`, `relative-json-pointer`". Which governs? Replace the lint line with "for each `format` named in the registry's `safety` list".
7. **JSCH-12** "`x-<owner>-`": `x-taplo` (169 uses in 2 schemas) names an owner with no trailing hyphen, `x-intellij-html-description` has two. Replace the regex with `^x-[a-z0-9]+(-|$)`. Also "any key outside the 2020-12 vocabulary" flags `definitions`, `dependencies`, `additionalItems`, `id` in 12 draft-07/04 schemas; replace "2020-12 vocabulary" with "the vocabulary of the declared `$schema` dialect".
8. **JSCH-12** "Ajv2020 strict:true with only the owner's keywords registered" never names `ajv-formats`, `allowUnionTypes`, or which strict sub-flags (`strictTypes`, `strictRequired`) count. Replace: "Ajv `strict:true` of the declared dialect with ajv-formats added, and `strictTypes`/`strictRequired` set to `false`; the check reports unknown keywords only".
9. **JSCH-13** "run `<tool> init`". ruff has no `init`; `uv init` and `cargo init` exist, and I did not run them, so whether they write `#:schema` is unmeasured. Replace: "run the scaffolder if the tool has one; else assert only that the loader's reaction to a `$schema` key is documented".
10. **JSCH-14** "every enum or `const` arm a non-empty description". A flat `enum: [a,b]` has no arms. Replace: "every property, and every `oneOf`/`anyOf` member that carries `const` or `enum`; a flat `enum` is described by its property".
11. **JSCH-16** "with only this string, could a caller decide to omit the property". `default`, `minimum`, `maximum` keywords on the same node supply the default (sar `rank` has `default:-1.0` and a range, with no default in the text). Replace: "with the description plus the `default`, `minimum`, `maximum`, `format` and `enum` keywords of the node".
12. **JDOC-EVO-01** "in every new document the tool emits or another program reads". Is a hand-written `tsconfig.json` such a document? 13 of 18 are `?`. Replace: "every machine-written document; a hand-written config is classified by JDOC-EVO-19 and carries a marker only in class B".
13. **JDOC-NAME-08** "Name array-valued keys as plural nouns". Plurality of `data`, `series`, `bin`, `news` is not decidable. Replace the DET cell with the suffix regex `(_list|_array|List|Array)$` and move plurality to JUDGE.
14. **JDOC-SHAPE-08** "every array property is in `required` or on the ledger" (see FP12). Replace as there.
15. **SEAM-03 versus SEAM-04**: uv ships flags `--no-cache`, `--no-binary`; SEAM-03 asks the key to carry the flag's words (`no-cache`), SEAM-04 forbids `no-x` keys. Neither row says which wins; 25 uv keys and `no_cache` in compose. Replace SEAM-04 with: "unless the flag itself is spelled `--no-x`; then the key follows SEAM-03 and the table records the inversion".
16. **JSCH-09** verification "A branch with `additionalProperties:false` is a finding". Replace as in FP6.
17. **JSCH-04** "Require 200". `curl` without `-L` as written; a redirect to the canonical host is normal at SchemaStore. Replace: "follow redirects with `-L`; require the final status 200 and, when the final URL differs from `$id`, a registry line naming the canonical host".
18. **JDOC-EVO-08** "starts `Deprecated: use <key>`". 75 `deprecated:true` nodes: 0 conform, and SchemaStore documents `DEPRECATED.` as its own prefix for draft-07 because "IDEs and language servers may not use" `deprecated`. Replace: "`deprecated: true` plus a description matching `(?i)^\\[?deprecated\\]?[:.]? .*(use|instead)`".

## 3. New failure classes, grouped by mechanism (6)

Defects seen in these tools that no row catches. Instances of existing classes are excluded (for example unknown `format`, null unions in TOML, `uint*`).

1. **A default or example contradicts its own node (mechanism: value and schema drift apart).** codex: 49 of 206 `default` values violate their node, for example `History.max_bytes` is `{"default": null, "type": "integer", "format": "uint", "minimum": 0}` and `ConfigProfile.features` is `{"default": null, "type": "object"}`. The null arm was stripped from `type` (the JSCH-10 post-pass) but the `default: null` stayed. sar: `stackFrame.parameters.items` is `{"type":"string","default":[]}`. Failure scenario: an editor that inserts defaults writes `max_bytes = null` into a TOML file, which TOML cannot express. JSCH-17 validates `examples` only, and JSCH-10 would produce this class when applied literally. Proposed row: "every `default` and `const` validates against its own node; the JSCH-10 post-pass strips `default: null` too".
2. **Vacuous root (mechanism: the file looks like a schema and constrains nothing).** MCP `schema.json` has only `$schema` and `$defs` at the root: Ajv2020 accepts `{jsonrpc:'nope',id:{},method:42}`, `null` and `'x'` at the root (`true true true`), and rejects the same object through `#/$defs/JSONRPCRequest`. Anyone who runs `check-jsonschema --schemafile schema.json message.json` gets a pass for every message. JSCH-14 sees only the missing title. Proposed row: "the root has `type`, `properties`, `$ref` or a `oneOf`/`anyOf`, or the file's `$comment` names the required entry pointer".
3. **Unresolvable external references (mechanism: published schema is not self-contained).** pyproject 29 distinct relative `$ref` files (`partial-black.json` ...), package.json 9 (`eslintrc.json`), cargo 5, cdx 2 (`spdx.schema.json`, `jsf-0.82.schema.json`). Ajv fails with `can't resolve reference eslintrc.json from id https://json.schemastore.org/package.json` and `can't resolve reference partial-black.json ...`. The schema compiles only inside the registry's own resolver. JSCH-18 bans external `$ref` for the LLM profile only; JSCH-04 checks only `$id`. Proposed row: "every non-local `$ref` is absolute, answers 200, or the build bundles it".
4. **Deprecation in prose only (mechanism: machine and human channel disagree).** 20 nodes in 5 schemas mark deprecation in text and not in `deprecated:true`: package.json `licenses` ("DEPRECATED: Instead, use SPDX expressions"), tsconfig 5 ("Deprecated setting. Use `outFile` instead."), codex 7 ("Deprecated: `friendly` and `pragmatic` no longer select a style."), cdx 4, pyproject 1. JDOC-EVO-08 checks only the direction `deprecated:true` -> text. Failure: an editor strikes through nothing and an agent keeps writing the field. Proposed row: "a description that starts with a deprecation marker requires `deprecated: true`, and the reverse".
5. **Enum members that are equal after normalisation (mechanism: aliasing inside one enum).** SPDX 2.3 lists both `PERSISTENT-ID` and `PERSISTENT_ID`, and both `PACKAGE-MANAGER` and `PACKAGE_MANAGER`; compose has `Z` and `z` (SELinux labels, deliberate, but opaque to an agent). JSCH-18 checks case collisions only inside the LLM profile. Failure: a reader that compares normalised strings treats two enum values as one, a reader that compares exactly treats them as two. Proposed row: "no two members of one `enum` equal after lowercasing and removing `-`, `_`, space, unless a registry line records the alias pair".
6. **Identity fields disagree (mechanism: the schema names itself three ways).** SPDX: `title` "SPDX 2.3.1", `$id` `http://spdx.org/rdf/terms/2.3`, the file lives at `support/v2.3`, the `$id` answers 301 then 404; its `$schema` property says "Reference the SPDX 2.3.1 JSON schema". Also tsconfig `$id` ends without `.json`, and the four SchemaStore `$id`s on `json.schemastore.org` redirect to `www.schemastore.org` (cargo's `$id` already uses `www`). JSCH-04 catches the 404 but not that `title`, `$id`, path and in-band marker name different revisions. Proposed row: "the version token in `title`, `$id`, the served path and the marker's `const` are equal".

## 4. Dead checks (9)

Verification cells that cannot be run as written, or that pass on a violating tool.

- **D1 JSCH-12 Ajv cell passes 2 of 18 and never for the stated reason.** Ajv2020 as written: 12 schemas throw `no schema with key or ref "http://json-schema.org/draft-07/schema#"` (or draft-04, 2019-09); of the six 2020-12 or unmarked, only mcp and yut compile. `strict:true` without `ajv-formats` throws on every registered `format` (`uri`, `date-time`); with ajv-formats 3.0.1 it still throws on `iri-reference` (cdx), `idn-email`, `media-range` (oas). Dialect-matched `strict:'log'` counts: tsconfig 957 `unknown keyword`, renovate 19034 + 113 `strictRequired`, compose 111 `strictTypes` + 2, oas 11 + 6, sar 14 `strictRequired`. Those are strict-mode complaints about valid schemas, not about missing `x-<owner>-` prefixes.
- **D2 JSCH-04 curl cell** (`curl -sS -o body -w '%{http_code}'`, no `-L`) returns 301 for the `$id` of 4 SchemaStore schemas and cdx, so it reds 6 of the 10 absolute `$id`s (4 SchemaStore, cdx, spdx), 5 of them healthy; with `-L` the SPDX `$id` is a 404 that the same cell then reports correctly.
- **D3 JSCH-15 regex** `\[`|crate::|#\[|non_exhaustive|\bserde\b|\bstruct\b|\bimpl\b|\bself\.`: precision about 8% on the `[`` alternative (14 real of 173), and `\bstruct\b` hits docs.rs URLs (`glob/struct.Pattern.html` in cargo and uv), `\bserde\b` hits `https://serde.rs/` in cargo, `#\[` hits TOML table samples. `crate::` is the only clean alternative (ruff 1, codex 1). Replacement: `\[`[^`\]]*`\](?!\()|crate::|non_exhaustive|#\[(derive|serde|schemars)`.
- **D4 JSCH-09 cell** fires 63 of 63 on harmless wrappers (see FP6) and so trains the owner to ignore it.
- **D5 JDOC-EVO-02 cell** "integer plus positive integer `const`" cannot hold on draft-04 (no `const`); 0 of 5.
- **D6 JSCH-13 cell** "run `<tool> init` and assert line 1 starts with `#:schema`": ruff has no `init`; `uv init` and `cargo init` were not run. The cell cannot run for ruff, and the loader half fails for uv and cargo.
- **D7 JSCH-05 grep passes on a violating tool.** The pattern `schema_for!(` does not match ruff's or uv's `SchemaSettings::draft07()` + `into_root_schema_for::<T>()`; they pass the grep and generate the dialect JSCH-01 forbids. The `model_json_schema()` grep is the working half (yutto is caught).
- **D8 JSCH-02 "kind-name cross-check" and JSCH-14 `ratchet.toml`, JSCH-08 `kinds.toml` class**: each depends on a fleet registry file. For a foreign schema the cell cannot run, so the verdict cannot be reproduced.
- **D9 JSCH-16 and JDOC-NAME-08 plurality**: judgment cells with no stated pass threshold, so two reviewers differ (I judged 9 properties, P x6, V x3, with U11 deciding the split).

## 5. Rules that proved their worth

Real defects found by a literal run, each with a failure scenario.

1. **JSCH-11** finds invented formats `semver` and `semver-requirement` in the cargo schema (the rationale even names `semver` as the agent habit) and 150+ `uint*`/`int64`/`double` nodes in ruff, uv, codex, biome. Scenario: `new Ajv2020({strict:true})` + ajv-formats throws `unknown format "semver" ignored in schema` on the cargo schema and `unknown format "uint"` on ruff, uv, codex, and biome (`uint8`); a CI that validates with strict mode cannot load them.
2. **JSCH-10 (TOML half)** finds 343 null nodes in ruff and 276 in uv. Scenario: an editor offers `null` for `line-length`; TOML has no null literal, so the offered value cannot be written (not probed against ruff). codex shows the remedy works (0 nulls) and also its side effect (new class 1).
3. **JSCH-13** confirmed on ruff: `"$schema" = "..."` as line 1 fails (`TOML parse error at line 1, column 1`); `#:schema` loads. Scenario: an agent copies the JSON habit into ruff.toml and ruff refuses to start.
4. **JSCH-04** finds the SPDX `$id` that answers 301 then 404 and the same pattern at 4 SchemaStore ids (redirect). Scenario: a resolver that follows `$ref` by `$id` fails for SPDX.
5. **JSCH-14** finds OpenAPI meta-schema 0 of 161 property descriptions and yutto 0 of 62 (pydantic with no `Field(description=...)`); renovate 100% shows the rule is reachable. Scenario: an LLM or editor reading yutto's schema has no text to decide which of 62 settings to set.
6. **JSCH-15** (the `crate::` alternative) finds ruff `[`crate::DebugText`]` and codex "Raw MCP config shape used for deserialization ..." in served descriptions. Scenario: editor hover shows Rust crate internals to a user of a TOML file.
7. **SEAM-03** finds cargo's 7 key pairs that differ only in `-`/`_` (`dev-dependencies`/`dev_dependencies`, `default-features`/`default_features`). Scenario: an agent writes `dev_dependencies`, the schema accepts it, and Cargo warns that the form is deprecated.
8. **JDOC-EVO-08** (partially) shows 75 deprecated nodes in 7 schemas and 0 that use the prescribed `Deprecated: use` form; 4 spellings occur (`[Deprecated]`, `DEPRECATED:`, `... is deprecated. Use ...`, empty). Scenario: an agent must parse prose to find the replacement key.
9. **JSCH-17 and JSCH-01** show on yutto that a pydantic-generated schema declares no dialect and no `examples`; `model_json_schema()` without `mode=` is caught by the JSCH-05 grep. Scenario: a consumer cannot tell whether `anyOf [string, null]` should be read as draft-07 or 2020-12.

## Method notes and limits

- Third-party schemas were fetched with `curl -sSL` from the primary locations above on 2026-12-11; SPDX 2.3 had to come from the `support/v2.3` branch. The CloudEvents file is the single-event JSON format schema from the spec repo, not an SDK copy.
- `lint.py` implements each Algorithm line; it walks schema positions only. Counts for JSCH-14 include definition reuse (renovate 21,097 property nodes).
- The class label for JSCH-08 and the JSCH-16 judgments are mine; the matrix would move by at most 3 cells under other labels (mcp, ce, cod).
- Not done: JSCH-03 and JDOC-EVO-05/07/09 need two releases and were not diffed; JSCH-07 reason files were not located for SchemaStore; codex generator settings were not read beyond the import; JSCH-18/19/20 are n/a because no subject is an LLM-facing tool list.
