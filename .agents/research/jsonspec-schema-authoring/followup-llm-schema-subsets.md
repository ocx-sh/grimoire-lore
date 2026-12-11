---
title: "Follow-up: JSON Schema subsets accepted by LLM structured-output and tool-input surfaces, and the llm-portable profile"
topic: jsonspec-schema-authoring
agent: sonnet research worker (clijson wave 2)
model: sonnet
date_researched: 2026-12-11
sources_count: 13
scope: OpenAI structured outputs and strict function calling; Anthropic structured outputs, strict tool use, and non-strict tool input_schema; Gemini structured output and function declarations; MCP tools inputSchema/outputSchema in 2025-11-25 and the current 2026-07-28 revision. Attaches to JSCH-18, JSCH-19, JSCH-20, JSCH-21 in jsonspec-schema-authoring.md.
---

# Follow-up: LLM schema subsets

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
- [Effect on the existing ruleset](#effect-on-the-existing-ruleset)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

All pages were fetched on 2026-12-11 as markdown with `curl -sSL <url>.md` (OpenAI, Anthropic, MCP) or `.md.txt` (Gemini) and read from the saved text, not from search snippets. Facts the pages do not state are marked UNVERIFIED.

## Summary

1. **OpenAI now accepts value constraints; wave 1 listed them as stripped.** `minLength`, `maxLength`, `pattern`, `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`, `multipleOf`, `minItems`, `maxItems` and nine `format`s are documented as supported. Fine-tuned models lack them. The portable profile still omits them, because Anthropic rejects them.
2. **Anthropic's raw API rejects (400) numeric and string constraints. Only its SDK helpers strip them.** Wave 1 said "strip". A hand-built request with `minimum` fails. Only the SDK moves the constraint into `description`.
3. **Anthropic does not require all-required.** It accepts optional properties, capped at 24 optional parameters per request. Only OpenAI strict demands every property in `required`. The portable profile's all-required rule stays, but its reason is OpenAI alone.
4. **Anthropic caps are confirmed:** 20 strict tools, 24 optional parameters, 16 union-typed parameters, a 180 s compile timeout, and a 400 "Schema is too complex for compilation" error. The page's example header is `anthropic-version: 2026-10-21`.
5. **A `["string","null"]` type array counts as a union against Anthropic's 16-parameter cap.** The doc names it explicitly.
6. **OpenAI limits are 5000 object properties, 10 nesting levels, 1000 enum values, 120,000 name/enum/const characters, and 15,000 characters for one enum above 250 values.** Gemini publishes no numbers (UNVERIFIED).
7. **The `format` intersection is smaller than wave 1 implied.** OpenAI and Anthropic share nine: `date-time`, `time`, `date`, `duration`, `email`, `hostname`, `ipv4`, `ipv6`, `uuid`. `uri` is Anthropic-only. Gemini names only `date-time`, `date`, `time` ("such as"). The confirmed three-vendor allowlist is `date-time`, `date`, `time`.
8. **Gemini silently strips** `minLength`, `maxLength`, `minProperties`, `maxProperties`, `uniqueItems`, `contains`, `minContains` and `maxContains`. It enforces `minItems`, `maxItems`, `minimum`, `maximum`. Silent stripping is the worst failure mode for a lint that assumes a constraint holds.
9. **Gemini accepts `additionalProperties` as a boolean or a schema (maps work). OpenAI and Anthropic require `false`.** Maps are therefore not portable. Use `{key,value}` arrays.
10. **Recursion splits the vendors.** OpenAI and Gemini accept it (Gemini advises making the recursive reference optional or nullable). Anthropic rejects it. Recursion stays out of the profile.
11. **Composition splits the vendors.** Anthropic accepts restricted `allOf`; OpenAI rejects `allOf`, `not`, `if/then/else` and `dependent*`; the Anthropic page rejects `oneOf` and `not`. OpenAI says nothing about `oneOf` (UNVERIFIED). Only non-root `anyOf` is common to all three.
12. **OpenAI rejects a root `anyOf` and needs an object root.** Anthropic and Gemini statements on the root are UNVERIFIED. Wave 1 did not have this rule.
13. **OpenAI's Responses API silently degrades.** With `strict` omitted, it tries to normalize the schema and falls back to non-strict best-effort calling. The tool then reports `strict: false`. With `strict: true` it returns an error. The lint must therefore require an explicit `strict: true`.
14. **Anthropic's enum casing caveat is unchanged:** output may differ from an enum value in capitalization only. The response completes with no error.
15. **MCP's current revision is 2026-07-28, not 2025-11-25.** JSCH-20 cites the older one. In 2026-07-28, `structuredContent` can be any JSON value, `description` is optional, and `x-mcp-header` is a new reserved annotation. The 2020-12 default, the no-parameter form and `MUST conform to outputSchema` are unchanged.
16. **MCP 2026-07-28 forbids automatic network dereference of `$ref`.** An unresolved external `$ref` SHOULD be rejected. An MCP schema is therefore self-contained.
17. **JSCH-21's `enum` to `const` rewrite must not run on the llm-portable profile.** Only Anthropic's page documents `const`. OpenAI's own discriminator examples use one-value `enum`. Gemini does not mention `const` (UNVERIFIED).
18. **Re-check every 90 days, and on any vendor model or API-version bump.** Wave 1's picture was already out of date at read time: OpenAI's constraint support had changed.

## Findings

### 1. OpenAI structured outputs and strict function calling

1. Supported types: `string`, `number`, `boolean`, `integer`, `object`, `array`, `enum`, `anyOf` ([OpenAI SO, Supported schemas](https://developers.openai.com/api/docs/guides/structured-outputs.md)). `null` is not in the list, but every optional example uses `"type": ["string","null"]` with `enum: ["F","C",null]`.
2. Supported constraints:
   - Strings: `minLength`, `maxLength`, `pattern`, `format` in {`date-time`, `time`, `date`, `duration`, `email`, `hostname`, `ipv4`, `ipv6`, `uuid`}.
   - Numbers: `multipleOf`, `maximum`, `exclusiveMaximum`, `minimum`, `exclusiveMinimum`.
   - Arrays: `minItems`, `maxItems`.
   - Fine-tuned models support none of the string, number or array constraints and not `patternProperties`.
3. Documented as unsupported: `allOf`, `not`, `dependentRequired`, `dependentSchemas`, `if`, `then`, `else`. `oneOf`, `const`, `default` and `examples` are not mentioned: UNVERIFIED.
4. `additionalProperties: false` is required on every object. In strict function calling, every property must also be in `required`. An optional value is expressed as `"null"` in the `type` array (and `null` in `enum`). A bare `["string","null"]` also admits `""` ([function calling, Strict mode](https://developers.openai.com/api/docs/guides/function-calling.md)).
5. Limits: 5000 object properties and 10 nesting levels; 1000 enum values; 120,000 characters across property names, definition names, enum values and `const` values; 15,000 characters for a single string enum above 250 values.
6. `$defs` references and recursion (`#` or explicit) are supported. A root `anyOf` is rejected and the root must be an object (error `invalid_json_schema`, HTTP 400).
7. Unsupported schema with `strict: true` gives an error "with details". With `strict` omitted, Responses normalizes or silently falls back to non-strict; Chat Completions stays non-strict by default.
8. Key ordering follows the schema as the model receives it, and may differ from the request in the Agents API.

### 2. Anthropic structured outputs, strict tool use, and non-strict tools

1. Supported ([Anthropic SO, JSON Schema limitations](https://platform.claude.com/docs/en/build-with-claude/structured-outputs.md)):
   - All basic types including `null`.
   - `enum` and `const` (scalars only).
   - `anyOf` and `allOf` (restricted).
   - `$ref`, `$defs`, `definitions`.
   - `default`.
   - `required`, and `additionalProperties` set to `false`.
   - `format` in {`date-time`, `time`, `date`, `duration`, `email`, `hostname`, `uri`, `ipv4`, `ipv6`, `uuid`}.
   - `minItems` with only 0 or 1.
2. Not supported:
   - Recursion, `oneOf`, `not`.
   - `anyOf` beside `type` or `properties` (annotations are fine).
   - Conflicting `allOf`, or `allOf` of two or more schemas where one directly contains `$ref`, `anyOf` or `allOf`.
   - Complex enum members, external `$ref`.
   - `minimum`, `maximum`, `multipleOf`, `minLength`, `maxLength`.
   - Array constraints beyond `minItems` 0 or 1.
   - `additionalProperties` other than `false`.
3. On an unsupported feature: "you'll receive a 400 error with details". SDK helpers transform instead: strip constraints, append them to `description`, add `additionalProperties:false`, filter `format`, then validate client-side.
4. Regex: full or partial match, quantifiers, `[]`, `.`, `\d\w\s`, groups. Unsupported: backreferences, lookaround, `\b`, large `{n,m}`. "Complex patterns might result in 400 errors."
5. Maps: an object with empty or missing `properties` compiles but Claude can return only `{}`. Use a `{key,value}` array.
6. Limits table: strict tools per request 20; optional parameters 24 (parameters not in `required`); parameters with union types 16 (`anyOf` or type arrays such as `["string","null"]`), "especially expensive because they create exponential compilation cost". There are additional internal grammar-size limits (400 "Schema is too complex for compilation") and a 180 s compile timeout. Compiled grammars are cached for 24 hours.
7. Property order: required properties are emitted first, then optional ones.
8. Enum casing: capitalization of enum and const strings is not guaranteed and no error is raised.
9. Non-strict tools take any JSON Schema as `input_schema` with no enforcement ([define-tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools.md)). `input_examples` are validated against the schema, with a skip for schemas that use `pattern`. [Strict tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use.md) defers to the same limitations list.

### 3. Gemini structured output and function declarations

1. Types: `string`, `number`, `integer`, `boolean`, `object`, `array`, `null` (via `"null"` in the type array). Descriptive: `title`, `description` ([Gemini SO](https://ai.google.dev/gemini-api/docs/structured-output), read as `.md.txt`; the URL 301s to aistudio.google.com).
2. Object: `properties`, `required`, `additionalProperties` (boolean or schema). `minProperties` and `maxProperties` are ignored.
3. String: `enum`, `format` ("such as `date-time`, `date`, `time`"). `minLength` and `maxLength` are ignored. `pattern`, `const` and `oneOf` are not mentioned: UNVERIFIED.
4. Number: `enum`, `minimum`, `maximum`. Array: `items`, `prefixItems`, `minItems`, `maxItems` are enforced. `uniqueItems`, `contains`, `minContains` and `maxContains` are ignored.
5. The Limitations section says the keywords above (and their snake_case variants) are "automatically strip[ped] and ignore[d] during request normalization rather than returning an error". Over-complex schemas return `400 INVALID_ARGUMENT`. The state-count, branching and depth limits are not published as numbers: UNVERIFIED.
6. `anyOf`, `$defs` and `$ref` (including `"$ref": "#"` recursion) appear in the doc's examples and advice, not in a keyword list. The advice is to make the recursive reference optional or nullable and to avoid recursion through required properties or `minItems` above 0.
7. Function declarations ([function calling](https://ai.google.dev/gemini-api/docs/function-calling.md.txt), [API reference](https://ai.google.dev/api/caching)) have two fields. `parameters` takes a "subset of the OpenAPI schema" and `parametersJsonSchema` takes JSON Schema (mutually exclusive). `responseJsonSchema` mirrors this. In the OpenAPI `Schema`, `default` is accepted and ignored ("so that developers ... don't get unknown-field errors"). Behaviour on an unknown JSON Schema keyword inside `parametersJsonSchema` is not documented: UNVERIFIED. Function declarations also have a `validated` function-calling mode.

### 4. MCP

1. 2025-11-25 ([tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools.md)): `inputSchema` MUST be a valid JSON Schema object (not null). The default dialect is 2020-12 when `$schema` is absent. The no-parameter forms are `{type:object, additionalProperties:false}` (recommended) or `{type:object}`. `outputSchema` is optional. If it is given, servers MUST conform and clients SHOULD validate. Input validation errors belong in `isError: true` results.
2. The current revision is **2026-07-28** ([versioning](https://modelcontextprotocol.io/specification/versioning.md)). [Its tools page](https://modelcontextprotocol.io/specification/2026-07-28/server/tools.md) keeps all of the above and changes:
   - `structuredContent` "can be any JSON value" conforming to `outputSchema`. Earlier it was an object.
   - `description` is optional.
   - `inputSchema` properties MAY carry `x-mcp-header`. The value must be a valid HTTP token, case-insensitively unique, and only on integer, string or boolean parameters. Streamable HTTP clients MUST exclude a tool that violates this.
3. [Basic, JSON Schema Usage (2026-07-28)](https://modelcontextprotocol.io/specification/2026-07-28/basic.md):
   - Implementations MUST support 2020-12 and MUST validate by the declared or default dialect.
   - They MUST NOT auto-dereference a `$ref` that resolves to a network URI. Unresolved external `$ref` SHOULD be rejected.
   - They SHOULD bound composition-keyword cost (`anyOf`, `oneOf`, `allOf`, `if/then/else`, `$defs`).
   - MCP imposes no LLM subset. MCP clients decide what to forward to a vendor, so a vendor subset still applies downstream.

### 5. The intersection

A keyword is in the profile only if all three vendors document it (or, for the lint's purposes, document it for at least strict mode on two vendors and tolerate it on the third).

| Keyword or feature | OpenAI strict | Anthropic strict | Gemini | In llm-portable |
|---|---|---|---|---|
| `type` object/array/string/integer/number/boolean | yes | yes | yes | allow |
| `type` array with `"null"` | yes (the optional idiom) | yes (counts as union) | yes | forbid (null policy, union cap) |
| `properties`, `items` | yes | yes | yes | allow |
| `required` | all properties | optional allowed | optional allowed | allow, all properties listed |
| `additionalProperties` | must be `false` | must be `false` | bool or schema | allow only `false`, on every object |
| `enum` | yes | scalars only | string/number | allow, scalars, unique ignoring case |
| `const` | UNVERIFIED | yes | UNVERIFIED | forbid (use one-value `enum`) |
| `anyOf` | non-root | not beside `type`/`properties` | examples only | allow, non-root, as sole structural keyword |
| `oneOf` | UNVERIFIED | no | UNVERIFIED | forbid |
| `allOf`, `not`, `if`, `dependent*` | no | `allOf` restricted; `not` no | UNVERIFIED | forbid |
| `$defs` + local `$ref` | yes | yes | yes (by example) | allow, non-recursive |
| recursion | yes | no | yes, with advice | forbid |
| external `$ref` | UNVERIFIED | no | UNVERIFIED | forbid |
| `pattern` | yes | yes (restricted regex) | UNVERIFIED | forbid |
| `format` | 9 values | 10 values | 3 named, "such as" | allow `date-time`, `date`, `time` |
| `minLength`, `maxLength` | yes | 400 | ignored | forbid |
| `minimum`, `maximum` | yes | 400 | yes | forbid |
| `exclusive*`, `multipleOf` | yes | 400 | UNVERIFIED | forbid |
| `minItems` | yes | 0 or 1 only | yes | allow 0 or 1 |
| `maxItems` | yes | 400 | yes | forbid |
| `minProperties`, `maxProperties`, `uniqueItems`, `contains` | UNVERIFIED | UNVERIFIED | ignored | forbid |
| `default` | UNVERIFIED | yes | ignored | forbid |
| `title`, `description` | yes (examples) | yes | yes | allow |
| `examples`, `$comment` | UNVERIFIED | UNVERIFIED | UNVERIFIED | strip in derivation |
| `$schema`, `$id` | UNVERIFIED | UNVERIFIED | UNVERIFIED | strip in derivation |
| root | object, not `anyOf` | UNVERIFIED | UNVERIFIED | object |
| depth / properties | 10 / 5000 | UNVERIFIED | UNVERIFIED | depth at most 10, at most 5000 properties |
| enum values | 1000 total, 120,000 chars | UNVERIFIED | UNVERIFIED | at most 1000 total, at most 250 per enum |

Caps carried by the profile: depth 10, properties 5000, enum values 1000 (OpenAI); strict tools 20, optional parameters 0 (all required), union parameters 0 (Anthropic).

## Effect on the existing ruleset

| Rule ID | Status | Exact new rule text proposed | Evidence |
|---|---|---|---|
| JSCH-18 (closed objects, all required, no null unions, no `oneOf/allOf/not/if`, no recursion, no external `$ref`) | CONFIRMED | No text change to those clauses. | Findings 1.4, 2.2, 3.4, 5 |
| JSCH-18 ("no numeric or length constraints"; "stripped constraint restated in `description`") | SHARPENED | "The profile contains none of `minimum`, `maximum`, `exclusive*`, `multipleOf`, `minLength`, `maxLength`, `maxItems`, `pattern`, `minProperties`, `maxProperties`, `uniqueItems`, `contains`, `default`. The reason differs per vendor: Anthropic returns 400, Gemini ignores silently, OpenAI accepts them but fine-tuned models do not. Each removed constraint is restated in `description` and enforced server-side." | 1.2, 2.2-2.3, 3.5 |
| JSCH-18 (`format` "from the vendor list") | SHARPENED | "`format` is one of `date-time`, `date`, `time`. The OpenAI and Anthropic nine-value list is a vendor-specific profile. `uri` is Anthropic-only." | 1.2, 2.1, 3.3 |
| JSCH-18 (enum values unique ignoring case) | CONFIRMED | Unchanged. | 2.8 |
| JSCH-18 (`minItems` only 0 or 1) | CONFIRMED | Unchanged. It is an Anthropic limit, and the other two vendors accept those values. | 2.1 |
| JSCH-18 (depth above 10) | SHARPENED | "At most 10 nesting levels, 5000 object properties, 1000 enum values in total, and 120,000 characters across names, enum and const values. These are OpenAI's numbers. Anthropic and Gemini publish no equivalent (UNVERIFIED), so the profile adopts the OpenAI numbers as the floor." | 1.5 |
| JSCH-18 | NEW | "The profile root is `type: object` with no root `anyOf`." | 1.6 |
| JSCH-18 | NEW | "`$schema`, `$id`, `$comment`, `examples` and `default` are removed from the derived profile. No vendor documents them for strict mode (UNVERIFIED), and Anthropic's `default` is the only documented one." | 5 (table) |
| JSCH-18 (enum values and `const`) | NEW | "Single-valued fixed fields use a one-element `enum`, never `const`." | 2.1 (`const` documented for Anthropic only), 1.3, 3.3 |
| JSCH-18 ("maps become `{key,value}` arrays") | CONFIRMED | Unchanged. Gemini alone accepts map schemas. | 2.5, 3.2 |
| JSCH-18 (reason for "all required") | SHARPENED | "All properties are required because OpenAI strict mode demands it; Anthropic and Gemini do not." | 1.4, 2.1, 3.2 |
| JSCH-19 (20 / 24 / 16 caps, 180 s timeout) | CONFIRMED | No numeric change. Change the era note to "as read 2026-12-11, example header `anthropic-version: 2026-10-21`". Add: "a `type` array with `"null"` counts as a union parameter." | 2.6 |
| JSCH-19 (scope) | SHARPENED | "Caps are Anthropic's. OpenAI and Gemini document different limits (see JSCH-18 sharpened depth rule), so the counter reports each vendor's number separately." | 1.5, 3.5 |
| JSCH-20 (MCP 2025-11-25) | SHARPENED | "MCP revision cited is the current 2026-07-28. `structuredContent` may be any JSON value, so a tool whose `outputSchema` is not an object must still validate. The 2020-12 default and the no-parameter form are unchanged." | 4.1-4.2 |
| JSCH-21 (single-value `enum` becomes `const`) | CONTRADICTED (for the llm-portable profile) | "The `enum` to `const` rewrite applies to the published `wire` schema only. In the `llm-portable` profile a single-valued field uses a one-element `enum`." | 1.3, 2.1, 3.3 |
| JSCH-12 (`x-<owner>-` prefix) | SHARPENED | "MCP's reserved `x-mcp-header` is registered as a known keyword in the lint; it is annotation-only for non-HTTP transports." | 4.2 |
| UX-AGENT-20 / JSCH new | NEW | "An MCP `inputSchema` or `outputSchema` contains no network `$ref`." See candidate N3. | 4.3 |
| JDOC-SHAPE null-absent rule 12 (OpenAI form) | CONFIRMED as a vendor-specific profile | The OpenAI null-union form stays allowed only in a vendor-specific profile. Anthropic's doc confirms the union cap of 16 counts the form. | 1.4, 2.6 |

## Normative guidance candidates

### N1. Pin the keyword allowlist of the llm-portable profile

- **Rule.** A schema labeled `profile = llm-portable` may contain only these keywords: `type` (object, array, string, integer, number, boolean), `properties`, `required`, `additionalProperties` (only `false`), `items`, `enum`, `anyOf`, `$defs`, `$ref` (local, non-recursive), `title`, `description`, `minItems` (0 or 1), `format` (`date-time`, `date`, `time`). Anything else is a finding.
- **Rationale.** The allowlist form fails closed. Each vendor either rejects or silently drops anything outside it.
- **Verification.** Walk every schema position (not `properties` name maps), compare key sets, and check the numeric caps: depth at most 10, properties at most 5000, enum values at most 1000 total and at most 250 per enum, every object closed and fully required.
- **Class.** Deterministic, schema lint plus profile file. The per-vendor numbers live in `profiles/llm-portable.toml`.

### N2. Refuse implicit strictness

- **Rule.** A tool or response format built for OpenAI sets `strict: true` explicitly. A lint that sees a function schema without `strict` reports it.
- **Rationale.** Omitted `strict` in Responses means silent fallback to best-effort (finding 1.7).
- **Verification.** Grep or AST pass over function-tool definitions for a missing or false `strict`.
- **Class.** Deterministic, static parse.

### N3. MCP schemas are self-contained

- **Rule.** An MCP `inputSchema` or `outputSchema` has no `$ref` whose value is an absolute URI, and no `$ref` to a missing local target.
- **Rationale.** MCP 2026-07-28 forbids automatic network dereference and lets clients reject such schemas (finding 4.3).
- **Verification.** Resolve every `$ref` against the schema's own `$defs` and `$id` base.
- **Class.** Deterministic, `tools/list` probe plus schema lint.

### N4. Constraint-stripping must be visible

- **Rule.** For every key removed by the profile transform, record the removed value and keep its literal in the property's `description`. A transform that removes a key without that record fails its own golden.
- **Rationale.** Gemini strips silently, Anthropic's SDK rewrites descriptions, and the owner then cannot tell what the model saw.
- **Verification.** Run the transform with a recorded diff (`removed.json`), then compare each entry against `description`.
- **Class.** Deterministic, schema diff. This extends the existing "restated in description" check of JSCH-18 equality.

### N5. Read-the-vendor-doc staleness judgment

- **Rule.** Treat the vendor profile table as dated evidence. A check that asserts a vendor limit carries a `read_on` date and warns when it is older than 90 days.
- **Rationale.** This research found a documented change since the previous round (OpenAI constraint support).
- **Verification.** Judgment: "Does the profile file's `read_on` date predate the vendor's last published changelog entry?" The reader compares the two dates.
- **Class.** Judgment with a named heuristic (staleness read). The date comparison itself is deterministic.

### Per-vendor deviation table (read 2026-12-11)

| Surface | Deviation from the portable profile | Unsupported keyword behavior | Read on |
|---|---|---|---|
| OpenAI strict (Structured Outputs and function calling) | Adds `pattern`, `minLength`/`maxLength`, `minimum`/`maximum`, `exclusive*`, `multipleOf`, `maxItems`, nine `format`s, recursion, null unions, `const`/`oneOf`/`default` UNVERIFIED. Not on fine-tuned models. | Error with `strict: true`. Responses with `strict` omitted silently degrades to non-strict. | 2026-12-11 |
| Anthropic strict (Structured Outputs, strict tools) | Adds `const`, `allOf` (restricted), `default`, `pattern` (restricted regex), `uri`, `duration`/`email`/`hostname`/`ipv4`/`ipv6`/`uuid`, optional properties. Caps 20/24/16, 180 s. | HTTP 400 with details on the raw API. SDK helpers strip and restate in `description`. | 2026-12-11 |
| Anthropic non-strict tool `input_schema` | Any JSON Schema. No enforcement. | Not enforced, no error. | 2026-12-11 |
| Gemini structured output | Adds `additionalProperties` as schema, `prefixItems`, `minimum`/`maximum`, `maxItems`, recursion with caveat. | Ignored and stripped silently for the eight listed keywords. 400 `INVALID_ARGUMENT` when too complex. Unknown keywords UNVERIFIED. | 2026-12-11 |
| Gemini function declarations | `parameters` is an OpenAPI subset; `parametersJsonSchema` is JSON Schema. `default` ignored. | Unknown JSON Schema keywords UNVERIFIED. | 2026-12-11 |
| MCP 2025-11-25 | None for the LLM subset. | Not applicable. | 2026-12-11 |
| MCP 2026-07-28 (current) | `structuredContent` any JSON value; `x-mcp-header`; no network `$ref` deref. | Unresolved external `$ref` SHOULD be rejected. | 2026-12-11 |

Re-check interval: **90 days**, and at once when OpenAI, Anthropic or Google publish a new model family or API version, when the Anthropic example header moves past `2026-10-21`, or when MCP publishes a revision after 2026-07-28.

## AI-agent angle

- **Agents trust the generator.** They hand the published `wire` schema to a vendor, see 200 from OpenAI or Gemini, and conclude it is portable. Only Anthropic's 400 teaches the agent. Gemini's silent strip and OpenAI's silent fallback hide the failure until a value is wrong.
- **Agents assume "supported on one vendor" means "supported".** OpenAI's wider constraint set encourages `minimum` and `pattern`, which then break on Anthropic. The allowlist table is the fix, and it needs the `UNVERIFIED` cells visible so an agent does not read an empty cell as "yes".
- **Agents copy the documented example idiom** (`["string","null"]`, `const` discriminators). Both idioms are traps against the 16-union cap and against vendors that never documented `const`.
- **Agents read vendor docs from training data.** Wave 1 already missed OpenAI's constraint change. A dated profile file and a staleness warning (N5) give the agent a reason to re-fetch.

## Contested / evolving

- **Does Anthropic reject or strip unsupported constraints?** The page says "400 error", while SDK helpers strip. Both are right for their layer. Wave 1 recorded only the second. Resolved above, but a hand-rolled HTTP client and an SDK client behave differently.
- **OpenAI `oneOf`, `const`, `default`, `examples`, `$schema`.** Not stated on the pages read. Only a live API probe could settle them, and none was run (no API credentials in scope). UNVERIFIED.
- **Gemini keyword coverage.** The structured-output page documents "such as" lists, not an exhaustive grammar. `pattern`, `const`, `oneOf`, `$defs`, external `$ref` and the numeric limits are UNVERIFIED. The docs also push complexity limits onto the user without publishing them.
- **Anthropic nesting depth, root restriction, total-property cap.** Not published in the section read (the internal limits are described only qualitatively). UNVERIFIED.
- **Gemini `parameters` versus `parametersJsonSchema`.** Which of the two a given SDK sends, and how the OpenAPI subset treats `anyOf`, is not documented on the pages read. UNVERIFIED.
- **JSON Schema "stable" release.** Not re-checked here; see the parent file's Dated-facts watch.
- **MCP 2026-07-28 limit on `outputSchema` type.** The page says `structuredContent` may be any JSON value but does not state that `outputSchema` may be non-object. The relaxation is inferred, UNVERIFIED.

## Sources

| # | Source | Type | URL | Read on |
|---|---|---|---|---|
| 1 | OpenAI, Structured outputs (Supported schemas) | primary | https://developers.openai.com/api/docs/guides/structured-outputs | 2026-12-11 |
| 2 | OpenAI, Function calling (Strict mode) | primary | https://developers.openai.com/api/docs/guides/function-calling | 2026-12-11 |
| 3 | Anthropic, Structured outputs (JSON Schema limitations, complexity limits) | primary | https://platform.claude.com/docs/en/build-with-claude/structured-outputs | 2026-12-11 |
| 4 | Anthropic, Strict tool use | primary | https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use | 2026-12-11 |
| 5 | Anthropic, Define tools (non-strict `input_schema`) | primary | https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools | 2026-12-11 |
| 6 | Google, Gemini structured outputs | primary | https://ai.google.dev/gemini-api/docs/structured-output | 2026-12-11 |
| 7 | Google, Gemini function calling | primary | https://ai.google.dev/gemini-api/docs/function-calling | 2026-12-11 |
| 8 | Google, Gemini API reference (FunctionDeclaration, `parametersJsonSchema`) | primary | https://ai.google.dev/api/caching | 2026-12-11 |
| 9 | MCP specification, Tools, revision 2025-11-25 | primary | https://modelcontextprotocol.io/specification/2025-11-25/server/tools | 2026-12-11 |
| 10 | MCP specification, Tools, current revision 2026-07-28 | primary | https://modelcontextprotocol.io/specification/2026-07-28/server/tools | 2026-12-11 |
| 11 | MCP specification, Basic, JSON Schema Usage, 2026-07-28 | primary | https://modelcontextprotocol.io/specification/2026-07-28/basic | 2026-12-11 |
| 12 | MCP specification, Basic, JSON Schema Usage, 2025-11-25 | primary | https://modelcontextprotocol.io/specification/2025-11-25/basic | 2026-12-11 |
| 13 | MCP specification, Versioning (names 2026-07-28 as current) | primary | https://modelcontextprotocol.io/specification/versioning | 2026-12-11 |
| 14 | Measured: `curl -sSL <url>.md` of sources 1 to 8 into the scratchpad, then `sed`/`grep` over the saved text; no live API request was made | measured | scratchpad `dl/` | 2026-12-11 |
