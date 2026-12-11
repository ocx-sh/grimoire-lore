---
title: "Held-out round 2: the revised schema rulesets (JSCH, JDOC-EVO schema rows, FAM-GATE schema lint) applied to 21 fresh schemas"
agent: claude-code subagent (clijson wave 2 second held-out round, schemas lane)
model: sonnet (claude-sonnet-5-5)
date: 2026-12-11
program: clijson
tools:
  schemas_fetched_2026-12-11:
    - "SchemaStore (https://json.schemastore.org/<name>.json, 301 to https://www.schemastore.org): eslintrc, prettierrc, babelrc, dependabot-2.0, chart (Helm Chart.yaml), kustomization, pre-commit-config. SchemaStore markdownlint.json and taskfile.json are 118-byte and 49-byte stubs holding one absolute $ref each; the targets were fetched instead: DavidAnson/markdownlint main schema/markdownlint-config-schema.json (its $id says v0.42.2) and https://taskfile.dev/schema.json. SchemaStore gitlab-ci.json and cspell.json answered 404 or HTML, so the owner copies were used: gitlab-org/gitlab app/assets/javascripts/editor/schema/ci.json and streetsidesoftware/cspell main cspell.schema.json."
    - "Standards: OpenAPI 3.0 (https://spec.openapis.org/oas/3.0/schema/2021-09-28), JSON Resume (jsonresume/resume-schema master schema.json), GeoJSON (https://geojson.org/schema/GeoJSON.json), Frictionless data-package (https://specs.frictionlessdata.io/schemas/data-package.json), W3C VC JSON Schema credential schema (https://www.w3.org/ns/credentials/json-schema/v2.json), OCI image manifest and config (opencontainers/image-spec main schema/image-manifest-schema.json and config-schema.json)."
    - "Generated from public repositories: oxlint configuration_schema.json (oxc-project/oxc main, schemars), pixi schema/schema.json (prefix-dev/pixi main, pydantic model_json_schema), plus mise schema/mise.json (jdx/mise main, partly generated from settings.toml) as the 21st."
  runtime: "python 3.14.10 (stdlib, -I) and python-jsonschema 4.26.0 in a throwaway venv (spec-compliant draft-07 cross-check); node v26.13.1; ajv 8.20.0, ajv-formats 3.0.1, ajv-draft-04 1.0.0; curl 8.5.0; gh 2.105.0"
method: "Fetched 21 schemas and saved them under the scratchpad. One node linter (lint.js, extra.js, extra2.js, open.js, drift.js, drift2.js, logc.js) implements the Algorithm line of each revised schema row literally, with the Ajv invocation that JSCH-12 prescribes (dialect-matched class, ajv-formats, strictTypes and strictRequired off, a register-and-retry loop). curl -sSL of every $id with a body-equality check. One spec-compliant cross-validator run for the one finding that depends on validator semantics. Source greps through gh and curl for generator call sites and fixtures. Read-only toward the repository; the only file written there is this one."
scratchpad: /tmp/claude-1000/s/645331188365/scratchpad/heldout2
schemas_dir: /tmp/claude-1000/s/645331188365/scratchpad/heldout2/schemas
---

# Held-out round 2: schema rules against 21 fresh schemas

Counts: **1 new failure class** (SHOULD-level), **0 new MUST candidates**, **1 MUST row with a false positive** (JSCH-08, free-form and map objects), **13 unclear rules or dead checks** with replacement text (section 4). Matrix: 25 rule rows x 21 tools = 525 cells, 183 PASS, 150 VIOLATES, 2 RULE UNCLEAR, 190 NOT APPLICABLE. Section 5 gives the convergence verdict.

Round-1 fixes held: JSCH-09 fired 0 times on 148 `allOf` nodes (round 1: 63 false hits). JSCH-10 (TOML half) found 0 nulls in the two TOML schemas, with no false hit on YAML. The JSCH-12 Ajv invocation compiled 16 of 21 schemas (round 1: 2 of 18). JSCH-04 with `-L` produced no redirect false alarm.

Legend: P = PASS, V = VIOLATES, ? = RULE UNCLEAR, - = NOT APPLICABLE (includes `did-not-run`, foreign INFO under G1, and rows that need a baseline, a registry or a binary that the foreign tool does not offer). Codes: esl eslintrc, prt prettierrc, bab babelrc, dep dependabot-2.0, gl gitlab-ci, hlm Helm chart, kus kustomization, mdl markdownlint, pcc pre-commit-config, tsk Taskfile, csp cspell, oas OpenAPI 3.0, res JSON Resume, geo GeoJSON, fri Frictionless, vc W3C VC JSON Schema credential schema, oim OCI image manifest, ocf OCI image config, oxl oxlint (schemars), pix pixi (pydantic), mis mise.

## Subjects

Dialect, schema nodes, property description coverage (JSCH-14), self-validation (JSCH-17: checked / failing).

| Code | Dialect | Nodes | Description % | Defaults, examples, consts checked / failing | Class label (mine) |
|---|---|---|---|---|---|
| esl | draft-07 | 380 | 90.8 | 0 / 0 (did not run: unresolved `$ref`) | input-fleet |
| prt | draft-07 | 98 | 100 | 76 / 1 | input-fleet |
| bab | draft-07 | 130 | 58.0 | 12 / 1 | input-fleet |
| dep | draft-07 | 203 | 85.4 | 17 / 0 | input-strict (one hosted reader) |
| gl | draft-07 | 756 | 38.2 | 59 / 1 | input-strict (one hosted reader) |
| hlm | draft-07 | 61 | 91.1 | 2 / 0 | input-fleet |
| kus | draft-07 | 250 | 52.1 | 2 / 0 | input-strict |
| mdl | draft-07 | 892 | 100 | 494 / 0 | input-strict |
| pcc | draft-07 | 67 | 82.4 | 0 / 0 (did not run: unresolved `$ref`) | input-fleet |
| tsk | draft-07 | 225 | 92.4 | 12 / 0 | input-strict |
| csp | draft-07 | 511 | 100 | 84 / 0 | input-fleet |
| oas | draft-04 | 410 | 0.0 | 29 / 0 | public-wire |
| res | draft-07 | 112 | 88.9 | 0 / 0 | extensible |
| geo | draft-07 | 318 | 0.0 | 0 / 0 | extensible |
| fri | draft-04 | 62 | 97.8 | 62 / 39 | extensible |
| vc | 2020-12 | 9 | 0.0 | 4 / 0 | public-wire |
| oim | draft-04 | 9 | 42.9 | 0 / 0 | extensible |
| ocf | draft-04 | 42 | 0.0 | 0 / 0 | extensible |
| oxl | draft-07 | 4375 | 45.1 | 697 / 37 | input-strict |
| pix | draft-07 | 887 | 100 | 134 / 8 | input-strict |
| mis | 2020-12 | 3032 | 79.5 | 410 / 1 | input-fleet |

Class labels are my judgment (the JUDGE half of JSCH-08). Under other labels the JSCH-08 row moves by at most 4 cells (dep, gl, mis, hlm).

## Per-rule table

| Rule | esl | prt | bab | dep | gl | hlm | kus | mdl | pcc | tsk | csp | oas | res | geo | fri | vc | oim | ocf | oxl | pix | mis | P | V | ? | n/a |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| JSCH-01 | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | P | V | V | V | V | P | 2 | 19 | 0 | 0 |
| JSCH-02 | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | 0 | 21 | 0 | 0 |
| JSCH-03 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | 0 | 0 | 0 | 21 |
| JSCH-04 | - | P | - | - | V | - | - | P | - | - | - | P | V | P | - | P | V | V | - | - | V | 5 | 5 | 0 | 11 |
| JSCH-05 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | V | V | - | 0 | 2 | 0 | 19 |
| JSCH-06 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | V | - | - | 0 | 1 | 0 | 20 |
| JSCH-07 | V | V | V | V | - | V | V | - | V | - | - | - | - | - | - | - | - | - | - | V | - | 0 | 8 | 0 | 13 |
| JSCH-08 | V | V | P | V | V | V | V | P | P | V | V | - | P | P | P | - | P | P | V | ? | V | 8 | 10 | 1 | 2 |
| JSCH-09 | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | 21 | 0 | 0 | 0 |
| JSCH-10 | - | - | - | P | - | P | P | - | P | - | - | - | - | - | - | - | - | - | - | P | P | 6 | 0 | 0 | 15 |
| JSCH-11 | P | P | P | P | P | P | P | P | P | P | P | P | P | P | V | P | P | P | V | P | P | 19 | 2 | 0 | 0 |
| JSCH-12 | P | P | P | P | V | P | P | P | P | P | V | P | P | P | V | P | P | P | V | V | P | 16 | 5 | 0 | 0 |
| JSCH-13 | P | P | P | - | - | - | - | P | - | - | P | - | - | - | - | - | - | - | P | - | - | 6 | 0 | 0 | 15 |
| JSCH-14 | V | V | V | P | V | V | V | V | V | P | V | V | V | V | P | V | V | V | P | P | P | 6 | 15 | 0 | 0 |
| JSCH-15 | P | P | P | P | P | P | P | P | P | P | V | P | P | P | P | P | P | P | V | P | P | 19 | 2 | 0 | 0 |
| JSCH-16 | - | V | P | - | V | - | - | - | - | - | P | - | - | - | - | - | - | - | - | - | V | 2 | 3 | 0 | 16 |
| JSCH-17 (self-validation) | - | V | V | P | V | P | P | P | - | P | P | P | P | P | V | P | P | P | V | V | V | 12 | 7 | 0 | 2 |
| JSCH-17 (root examples) | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | V | 0 | 21 | 0 | 0 |
| JSCH-22 | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | 21 | 0 | 0 | 0 |
| JSCH-23 | V | P | P | P | P | P | P | P | V | P | P | P | P | P | P | P | V | V | P | P | P | 17 | 4 | 0 | 0 |
| JSCH-24 | P | P | P | V | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | P | 20 | 1 | 0 | 0 |
| JDOC-EVO-02 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | ? | - | - | - | - | 0 | 0 | 1 | 20 |
| JDOC-EVO-08 | - | - | - | - | V | - | V | - | - | - | V | - | - | - | - | - | - | - | V | V | V | 0 | 6 | 0 | 15 |
| JDOC-NAME-01 (FAM-GATE-10) | V | V | V | V | V | V | V | V | V | P | V | V | V | P | P | V | V | V | V | V | V | 3 | 18 | 0 | 0 |
| JSCH-18/19/25 | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | 0 | 0 | 0 | 21 |

JSCH-17 is split in two rows because its clauses differ: the new self-validation clause and the older root-examples clause. JSCH-18, 19, 25 are NOT APPLICABLE for all 21 (no LLM-facing schema, no OpenAI tool definition). JSCH-20 and JSCH-21 are retired. Rows that decide on a binary, a ledger, a reader or an emitted sample (ARGS-*, JDOC-SHAPE-*, SEAM-*, FAM-VOC-*, FAM-GATE machinery) are NOT APPLICABLE to a published schema alone.

### Evidence per row (command and output)

Everything ran in `/tmp/claude-1000/s/645331188365/scratchpad/heldout2`. The linter walks schema positions only (name maps are skipped).

- **JSCH-01** `root["$schema"] == "https://json-schema.org/draft/2020-12/schema"`: P for vc and mis. V for 19: 15 draft-07, 4 draft-04 (fri, oim, ocf, oas). SchemaStore hosts 11 of them; the registry-profile clause needs `vocabulary.toml`, which a foreign schema lacks, so the cell is V with an INFO note.
- **JSCH-02** regex `^https://[^/#]+/schemas/<kind>/v<N>.json$`: 0 of 21 match. 4 have no `$id` (csp, fri, oxl, tsk). res ships the generator template `$id` `http://example.com/example.json`.
- **JSCH-03** needs a baseline release: did-not-run for all 21.
- **JSCH-04** `curl -sSL -o body -w '%{http_code} %{url_effective}' "$id"` and `jq -S` equality. P (200, same URL, body equal): oas, geo, vc, mdl (`$id` is the v0.42.2 raw URL), prt. V: oim and ocf (`https://opencontainers.org/schema/image/manifest` and `/config` answer 404), gl (`https://gitlab.com/.gitlab-ci.yml` answers 403 and a `users/sign_in` redirect), res (`http://example.com/example.json` 404), mis (200, but the body differs from the repository file by 179 bytes: the served schema is older than main). 7 redirect to a different host with a final 200 and an equal body (json.schemastore.org to www.schemastore.org for esl, bab, dep, hlm, kus, pcc; pixi.sh to pixi.prefix.dev for pix): a registry line is required, foreign gets INFO, counted n/a. Identity tokens: pix `$id` v0.86.0 equals the served path and the latest release tag v0.86.0 (`gh api repos/prefix-dev/pixi/releases/latest`).
- **JSCH-05** `grep` of generator sources. oxl: `tasks/website_linter/src/json_schema.rs:54` has `schema_for!(Oxlintrc)` with no named dialect (V). pix: `schema/model.py:1787` `PixiTomlManifest.model_json_schema()` with no `mode=` (V). The other 19 are handwritten or their generator was not inspected: n/a.
- **JSCH-06** oxl: `tasks/website_linter/src/json_schema.rs` `test_schema_json` compares `existing_json.trim().replace("\r\n","\n")` with the regenerated text, so a missing trailing newline passes (V under "compare bytes including the trailing newline"). pix: no committed-vs-regenerated test found (the test file validates fixtures only): did-not-run.
- **JSCH-07** `gh api repos/SchemaStore/schemastore/git/trees/master?recursive=1`, counts of `src/test/<name>/` and `src/negative_test/<name>/`: esl 7/0, prt 2/1, bab 6/1, dep 46/216, hlm 4/2, kus 18/1, pcc 2/4. No file anywhere records the failing `(keyword, instancePath)` reason, so the reason clause fails for all 7; esl has no invalid fixture at all. pix `schema/examples/{valid 5, invalid 12}`, asserted only with `pytest.raises(ValidationError)`: V. gl, mdl, tsk, csp: no SchemaStore fixtures, owner repos not inspected: n/a.
- **JSCH-08** counts per tool in the table below. Open objects split into three kinds, which is why pix is `?`.
- **JSCH-09** walk of every `allOf` (148 nodes over the 21), local `$ref` resolved: 0 findings.
- **JSCH-10** nodes with `null` in `type`, a null arm, or `default: null`. TOML: pix 0, mis 0 (P). YAML: dep, hlm, kus, pcc 0 (P); gl 19 and tsk 1 need `vocabulary.toml` pointers: did-not-run (registry). The 13 JSON-source schemas are out of scope.
- **JSCH-11** non-registry `format`: fri `textarea` 2; oxl `uint32` 42, `uint64` 3, `uint8` 3, `uint` 2. 19 pass. No safety-listed format lacks a pattern (no registry).
- **JSCH-12** key walk against the declared dialect: csp `allowTrailingCommas`, `markdownDescription` 329, `since` 49, `deprecationMessage` 4, `scope`; fri `propertyOrder` 28, `context` 20, `examples` 42 (draft-04 has none), `options` 5; gl `markdownDescription` 130; oxl `allowComments`, `allowTrailingCommas`, `markdownDescription` 1035; pix `$defs` in draft-07. Ajv compile with unknown keywords and formats registered one by one: 16 of 21 compile; esl, pcc, oim, ocf stop on an unresolved `$ref` (JSCH-23 owns it); res stops on `additionalItems` beside a non-tuple `items` (section 4 D1).
- **JSCH-13** JSON-source configs: root declares `$schema` or stays open for bab, csp, esl, mdl, oxl, prt: P. pix and mis need `pixi`/`mise` binaries (absent here): did-not-run. Others are not configs.
- **JSCH-14** root `title` and `description` both present: dep, fri, mis, oxl, pix, tsk. The others V. No `ratchet.toml`, so only the root clause and the 100% target are checkable.
- **JSCH-15** regex ``\[`[^`\]]*`\](?!\()|crate::|non_exhaustive|#\[(derive|serde|schemars)``: csp 10, oxl 2, others 0.
- **JSCH-16** JUDGE on 5 properties only: P csp `maxNumberOfProblems` (default 10000 and a sentence), bab `moduleIds` ("By default, all modules are anonymous"); V mis `min_version` (no absence meaning), gl `parallel` (default 0 beside `minimum: 1`), prt `rangeEnd` (default null, no sentence on absence). `unverified: reading heuristic`.
- **JSCH-17** per-node validation with `default`/`examples` stripped and `const` checked against siblings, Ajv `strict:false`. V: bab `Options.moduleIds` default `false` on a `string`; gl `parallel` default `0` below `minimum: 1`; mis `settings.ci` default `"false"` on a `boolean`; prt `rangeEnd` default `null` on `integer`; oxl 37 of 697 (`default: null` on array or enum nodes, e.g. `/properties/plugins`); pix 8 of 134 (`examples` that hold one element of an array property: `scripts` examples `"activate.sh"`, `find-links` examples `["https://pypi.org/simple"]` on a `no-binary` node typed otherwise); fri 39 of 62 (`examples` holds JSON text such as `"{\n  \"name\": \"my-nice-name\"\n}\n"` on a `string` property). Root `examples`: 0 of 21.
- **JSCH-22** three instances `null`, `"x"`, `{"zz":1}` against the root: none of the 21 accepts all three. 4 schemas needed unresolved refs stubbed to `{}`; esl accepts only `{zz:1}`, pcc and ocf reject all. prt accepts `"x"` and `{zz:1}` (its root is a `oneOf` of string and object): fine, not all three.
- **JSCH-23** `$ref` resolved offline against `$id`: local pointers 0 broken in 21 schemas (4,897 local refs). Relative non-fragment refs: esl `partial-eslint-plugins.json`; pcc `pre-commit-hooks.json`; ocf `defs.json`; oim `defs-descriptor.json`, `content-descriptor.json`. Absolute: vc `https://json-schema.org/draft/2020-12/schema` answers 200.
- **JSCH-24** dep: 3 collisions: `Etc/GMT-0`|`Etc/GMT0`, `GMT-0`|`GMT0` (distinct IANA link names), and the branch-name `separator` enum `["-","_","/"]` where `-` and `_` both normalise to the empty string (a false hit, section 3).
- **JDOC-EVO-02** only oim carries a pinned integer marker: `schemaVersion` `{"type":"integer","minimum":2,"maximum":2}` on draft-04. By the letter ("never as `minimum`") V, in effect an exact pin: `?`.
- **JDOC-EVO-08** `deprecated: true` nodes: mis 75 (61 without a replacement in the description), pix 5 (4), csp 6 (6). Prose-only deprecation: gl 5, kus 2, oxl 1. Others have none.
- **JDOC-NAME-01 / FAM-GATE-10** property names off snake_case: 18 of 21 (esl 287 of 346, oxl 1459 of 1738). Foreign vocabularies are INFO by G1; P for fri, geo, tsk.

### JSCH-08 closure detail

Objects = nodes with `properties` or `type: object` and no `additionalProperties` schema. Closed = `additionalProperties:false` or `unevaluatedProperties:false`. Open objects are split by kind: has `properties` and open (real hole), `patternProperties` only, bare `{type:object}`, explicit `additionalProperties:true`.

| Code | closed | open with `properties` | open `patternProperties` only | open bare `{type:object}` | open `additionalProperties:true` |
|---|---|---|---|---|---|
| bab | 0 | 2 | 0 | 5 | 0 |
| csp | 27 | 0 | 0 | 1 | 0 |
| dep | 11 | 24 | 0 | 0 | 0 |
| esl | 1 | 12 | 0 | 1 | 0 |
| fri | 0 | 7 | 0 | 0 | 0 |
| geo | 0 | 42 | 0 | 2 | 0 |
| gl | 73 | 30 | 7 | 2 | 2 |
| hlm | 4 | 3 | 0 | 0 | 0 |
| res | 0 | 0 | 0 | 0 | 16 |
| kus | 30 | 5 | 8 | 0 | 1 |
| mdl | 108 | 0 | 0 | 0 | 0 |
| mis | 184 | 140 | 0 | 21 | 20 |
| ocf | 0 | 4 | 0 | 0 | 0 |
| oim | 0 | 1 | 0 | 0 | 0 |
| oas | 32 | 7 | 10 | 0 | 0 |
| oxl | 325 | 11 | 0 | 0 | 0 |
| pix | 47 | 0 | 7 | 0 | 3 |
| pcc | 0 | 8 | 0 | 1 | 0 |
| prt | 1 | 2 | 0 | 1 | 0 |
| tsk | 18 | 2 | 3 | 1 | 1 |
| vc | 0 | 3 | 0 | 0 | 0 |

## 1. New failure classes (1)

Instances of classes 14 to 20 of the Convergence table, and instances that an existing row catches, are excluded.

**1. Keyword context the declared dialect ignores (mechanism: a constraint is written but the validator does not read it the way the author does).**
- **Instance, verdict flip.** pcc, `/definitions/local_repo/properties/hooks/items`: `{"$ref":"#/definitions/hook_definition","type":"object","properties":{"id":{},"name":{},"entry":{},"language":{}},"required":["id","name","entry","language"]}`. Draft-07 says siblings of `$ref` are ignored. Same schema, same document `{"repos":[{"repo":"local","hooks":[{"name":"x"}]}]}`:
  - `python-jsonschema 4.26.0 Draft7Validator`: `errors []` (valid).
  - `ajv 8.20.0`: invalid, `must have required property 'id'`.
  - Command: `pv/bin/python -I ref.py` and `node ref.js` in the scratchpad. Both load `aux/pre-commit-hooks.json` for the relative `$ref`.
- **Instance, inert keyword.** res: 20 `additionalItems` beside an `items` that is one schema (Ajv: `strict mode: "additionalItems" is ignored when "items" is not an array of schemas`, 20 lines under `strictSchema:'log'`). oxl: 4 more. The author meant "no extra items", and the keyword does nothing.
- **Instance, benign.** prt `overrides.items.properties.options` (`$ref` plus `type`), oim `annotations` (`$ref` plus `id`; in draft-04 a nested `id` also shifts the base URI that the relative `$ref` resolves against). 5 of 21 schemas show some form (pcc, res, oxl real; prt, oim benign).
- **Why no row catches it.** JSCH-09 handles `additionalProperties:false` inside `allOf` only. JSCH-12's compile filters to unknown keywords, and its flags do not select these messages (they come from `strictSchema`, section 4 D1). JSCH-22 passes because the flip happens inside an inner node.
- **Failure scenario.** An agent validates a pre-commit config with one validator, gets a verdict, and CI with another validator gives the opposite. A local hook with no `id` is accepted by the spec-compliant tool and rejected by SchemaStore's own CI.
- **Proposed row (SHOULD).** "JSCH-26: In a schema whose `$schema` is draft-04, -06 or -07, a node that has `$ref` carries no sibling keyword other than `title`, `description`, `default`, `examples`, `$comment` and `x-<owner>` annotations; wrap the rest in `allOf`. Write `additionalItems` only beside an `items` array. Verification: key walk; JUDGE-free. Confirm one hand-built violating instance gives the same verdict under Ajv and under a spec-compliant draft validator." In 2020-12 siblings of `$ref` are ordinary keywords and all validators agree, so the row binds only registry-profile draft copies.

Considered and not counted (each has a row that catches it, or no failure scenario):

| Observation | Count | Why not a new class |
|---|---|---|
| `required` name declared nowhere on the node, its ancestors, sibling branches or one `$ref` hop | 0 real (mis 2, oas 11, tsk 1 are all `not: {required}` or `if/then` exclusion idioms) | no instance |
| `enum` member violating the node's own `type`, duplicate enum member, `minimum > maximum`, invalid `pattern` regex, pure `$ref` cycle, keyword outside its `type` | 0 in 21 | no instance |
| `default` or `examples` that fail their own node | 7 of 21 tools, 86 values | JSCH-17 |
| unresolvable relative `$ref` | 4 | JSCH-23 |
| placeholder `$id` `http://example.com/example.json` (res), `$id` that 404s (oim, ocf) | 3 | JSCH-02, JSCH-04 |
| unreferenced `$defs` | oxl 24 of 538, mis 0, oas 0 | `Eqeqeq`, `Curly` and 22 more are orphan copies; the live rule config is inlined in `DummyRuleMap` (probe: `rules.eqeqeq = ["error","bogus"]` is rejected, `["error","always"]` accepted), so no validation is lost |
| duplicated definitions that differ | 12 groups with equal property sets and unequal bodies over 21 schemas: 8 annotation-only, 4 structural | the structural ones are legitimate variants (cspell `CostMapDef*`), except mis `daemon_port.oneOf[2]` (`required: ["auto"]`) against its inline copy under `daemons.ports` (`required: ["auto","base"]`), whose description says `base` is required for custom daemons: deliberate. No confirmed drift defect |
| SchemaStore stubs `markdownlint.json` and `taskfile.json`: one absolute `$ref` to a moving branch (`.../main/...`) or an unversioned URL | 2 | the stub root has a `$ref`, so JSCH-22 passes; JSCH-03's `$comment` range clause and JSCH-23 cover it, with a wording gap (section 4 U10) |

## 2. New MUST candidates

**None.** The one new class is a SHOULD. A MUST would need a failure in the house default dialect: 2020-12 evaluates `$ref` siblings uniformly, and schemars' draft-07 emitter already wraps with `allOf`. The failure only appears in a derived draft-07 SchemaStore copy.

## 3. False positives among MUST rows (1)

1. **JSCH-08 (MUST, pinned), objects with no `properties`.** Tools: pix (all 10 of its open objects: 7 `patternProperties`-only maps, 3 `additionalProperties:true`), gl (11 of its 41 open objects), kus (9), tsk (5), mis (41, mostly `env`-style free-form maps), oas (10 `^x-` extension maps), bab (5 bare `{type:object}`). Reason: opaque user data (environment maps, matrix values, `x-` extension slots) cannot be closed. The rule exempts a map with an `additionalProperties` schema and the `x-ocx-opaque` marker, and nothing else. The check as written marks 35 `patternProperties`-only, 35 bare and 43 `additionalProperties:true` objects in 21 schemas. Change: section 4 U1.

Checked and clean for MUST rows: JSCH-09 (0 hits in 148 `allOf`), JSCH-10 (no YAML or JSON false hit), JSCH-22 (a root made only of `$ref`, the SchemaStore stubs, passes through its target; no deliberate any-value root found). JSCH-01 and JSCH-02 draw 40 V by letter, but every one falls under G1 (foreign INFO) or the borrowed-spec registry line (7 tools define a third-party format: oas, res, geo, fri, vc, oim, ocf), so they are not false positives. JSCH-06 on oxl stays V: the rule's CRLF clause covers `replace("\r\n","\n")` but not `trim()`.

Also respected but SHOULD: JSCH-24 on dep (U6).

## 4. Unclear rules and dead checks (13), with replacement text

**U1 JSCH-08 (MUST), open objects without `properties` (evidence: section 3).** Replace the Algorithm's first bullet with: "Walk every node that has `properties`, or that has `type:"object"` together with `required`. An object with no `properties` is a map: skip it when it has an `additionalProperties` schema, an explicit `additionalProperties:true`, no `patternProperties`, or an `x-<owner>-opaque` marker. A node with `patternProperties` and no `properties` is closed by `additionalProperties:false` in class `input-strict|lock|wire`, and is otherwise skipped."

**U2 JSCH-12 key walk and compile disagree on draft-07 vocabulary (dead cell).** csp (6) and pix (5 `deprecated`, 1 `$defs`) fail the key walk while Ajv's draft-07 metadata vocabulary accepts both, and JDOC-EVO-08 requires `deprecated: true`. Replace the key-walk sentence with: "A key outside the vocabulary of the declared `$schema` dialect, plus `deprecated`, `$defs`, `readOnly`, `writeOnly`, `examples` and `$comment` in draft-06 and draft-07, that does not match `^x-[a-z0-9]+(-|$)` is a finding."

**D1 JSCH-12 compile cell cannot report "unknown keywords only".** The flags `strictTypes:false, strictRequired:false` leave `strictSchema` on, and `strictSchema` also throws on `additionalItems` beside a non-tuple `items` (res, 20 lines) and on 1-tuples (oxl). res stops at the first throw (compile fails: 1 of 21), and the register-and-retry loop for `unknown keyword` and `unknown format` is not in the text. Replace the compile bullet with: "Use the Ajv class of the declared dialect with `{strict:true, strictSchema:'log', strictTypes:false, strictRequired:false, strictTuples:false}`, ajv-formats added and a logger that collects every message. On a thrown `unknown format "<f>"`, register `<f>` and recompile. Report the logged lines that begin `unknown keyword` and each registered format. Treat every other strict line as input for JSCH-26. A throw for any other reason is `did-not-run: JSCH-12 (<message>)`." Result with this invocation: 16 of 21 compile, esl, pcc, oim and ocf stop on a relative `$ref`.

**D2 JSCH-17 self-validation cell under the pinned strict invocation.** A node is compiled by pointer inside the strict schema, so any unknown keyword aborts it: 80 of 84 values in csp and 695 of 697 in oxl were `unchecked` until the compile was `strict:false`. Replace with: "Compile the schema once with `strict:false`, `validateFormats:false`, `default` and `examples` stripped at schema positions, then validate each value against `<root>#<json-pointer>`. A schema that does not compile for a `$ref` reason is `did-not-run: JSCH-17 (JSCH-23)`."

**D3 JSCH-22 probe under the same strict invocation.** 10 of 21 schemas throw before the three instances run (csp, dep, esl, fri, gl, res, ocf, oim, oxl, pcc). Replace with: "Compile with `strict:false`. Replace each unresolvable `$ref` by `{}` and print `stubbed N refs`. Then run the three instances."

**U3 JSCH-04 redirect to another host with no registry.** 7 of 21 end at a different host with an equal body. Replace the clause with: "When the final URL differs from `$id` and no registry line names the canonical host, print `INFO JSCH-04 <id> -> <final host>`, require the final status 200 and body equality, and count the cell as pass."

**U4 JSCH-06 compare.** Replace "compare bytes, including the trailing newline" with: "convert CRLF to LF in both sides, then compare the remaining bytes, including the trailing newline. A `trim()` of either side is a finding." oxl compares `.trim()` text.

**U5 JSCH-08 class label for a hosted reader.** dep, gl and the Helm and kustomize files are read by one service at one version, and SchemaStore is only the editor copy. Replace the class sentence with: "A schema for a file that one service reads at one version is `input-strict`, even when a catalog serves it to editors. `input-fleet` needs two reader versions that a user can run at once."

**U6 JSCH-24 (SHOULD) single-character members.** dep `pull-request-branch-name.separator` is `["-","_","/"]`: `-` and `_` both normalise to the empty string and collide. Replace the Algorithm with: "...Skip members whose normalised form is empty, and compare those exactly."

**U7 JDOC-EVO-02 (SHOULD) draft-04 pin.** oim pins `schemaVersion` with `minimum: 2, maximum: 2`. Replace the pin sentence with: "A borrowed standard may pin its own published value by `const` (draft-06 and later), by a one-member `enum`, or, on draft-04, by equal `minimum` and `maximum`."

**U8 JSCH-17 root examples vs required examples.** 0 of 21 carry root `examples`, and the per-node clause (a pattern, `_id` or format property needs an example) cannot be satisfied by a foreign schema. Replace the Verification cell's last clause with: "required-example check reports `INFO` for a foreign schema and fails only a family schema".

**U9 JSCH-14 `markdownDescription` only.** gl has 130 nodes with `markdownDescription` and no `description` (coverage 38.2%); the rule counts them undescribed, which is right for LLM and MCP readers but unstated. Add to the Algorithm: "A node with `markdownDescription` and no `description` counts as undescribed, and the finding names the pair."

**U10 JSCH-23 mutable absolute `$ref`.** The SchemaStore stubs for markdownlint and taskfile pass JSCH-23 (200) while naming `main` and an unversioned URL. Add to the rule: "An absolute `$ref` in a published schema names a tag or a version path, never `main`, `master`, `HEAD` or `latest`."

Items with no replacement needed: JSCH-03 (needs a baseline), JSCH-13 and JSCH-05 (a binary or source is needed; answered per tool).

## 5. Convergence verdict

**Not converged, narrowly.** The stop condition asks for no new class and no MUST row with an uncovered false positive. This round has 1 new class (SHOULD) and 1 uncovered MUST false positive (JSCH-08 maps and opaque objects). The class-20 mechanisms (self-inconsistency) themselves held: 21 fresh schemas produced 7 default/example failures and 4 unresolvable refs, all caught by JSCH-17 and JSCH-23, 0 vacuous roots, 0 required-name defects, 0 enum or type disagreements. Next round, after U1, D1 to D3 and JSCH-26 land: another set of at least 10 draft-07 and draft-04 schemas, with the Ajv invocation of D1 and a second validator as a standing cross-check. That round must add no class and no MUST, and draw no false positive on a MUST row, to stop.

## Limits

- JSCH-03, JSCH-13 (TOML), JSCH-06 (pix) did not run: no baseline, no `mise` or `pixi` binary, no regenerate test found.
- Class labels and the 5-property JSCH-16 sample are my judgment.
- The `required`-absent walk resolves one `$ref` hop and sibling `allOf`/`anyOf`/`oneOf` branches only.
- SchemaStore fixture counts come from one `master` tree listing on 2026-12-11.
