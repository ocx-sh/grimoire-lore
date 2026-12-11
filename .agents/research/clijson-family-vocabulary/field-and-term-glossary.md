---
title: Family flag and field glossary - one vocabulary across ocx, grim, mirrors, indexers and check scripts
topic: What shared glossary of flag names, short letters, field names and domain terms makes a family of tools read as one vocabulary, and in what machine-readable form a repository pins it (field and term half; the flag-spelling half is the sibling dive)
agent: research worker (clijson, family-vocabulary)
model: sonnet
date_researched: 2026-12-11
sources_count: 19 external (11 primary) + 9 fleet files measured
scope: |
  Covers the concept-to-key glossary (identity, digest, discriminator, finding location, time, shape version vs tool version, scope/registry/index/platform terms), suffix semantics (_id, _name, _ref, _at, _digest, _url/_uri, _path/_dir, _ms), the "same concept?" heuristic, and the lint that flags a synonym, as a machine-readable registry.
  Measured against the live ocx baseline schema, grim report structs, grim and ocx --help walks, the lore index metadata and the check scripts. Not covered: case grammar and suffix grammar (JDOC-NAME), envelope shape, versioning mechanics, flag value grammar.
  Counts are property-name occurrences in a schema or struct dump (shared *Root copies inflate them); they rank drift, they are not unique-field counts.
---

# Family flag and field glossary

## Contents
1. [Summary](#summary)
2. [Findings](#findings)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- One concept, one key, family-wide. Every API-guideline corpus read (Azure, Google AIP, Kubernetes) says this in one form or another; the fleet breaks it for six concepts (package identity, digest, discriminator, finding location, time, version).
- Pin the glossary in one machine-readable file (`family-vocabulary.toml`) with `concept`, `canonical`, `flag`, `forbidden` (regex list), `type_ref`, `exceptions[]`; a 40-line script reads it. Prose glossaries drift; ocx already proves the pattern works for types (vocabulary `$defs` + L11/L12) and for flags (C02, C04, C06).
- Package identity: canonical key `identifier`, typed `$ref` PackageRef or PinnedPackageRef; forbidden synonyms `package`, `ref`, `reference`, `pkg`, `spec`. Measured: ocx `identifier` 19 vs `package` 14; grim `name` 16, `reference` 5, `source` 2, `ref` 1.
- `name` means a leaf label unique inside a namespace (alias, dependency name, entrypoint name), never an OCI reference. AIP-122 reserves `name` for the full resource name; the fleet inverts that, so the glossary must say which meaning wins (leaf label) and why.
- Digest: key is `digest` or `<role>_digest` with a role noun (`manifest_digest`, `subject_digest`), always `$ref Digest`. Forbidden: `pinned` (as a digest value), `sha256`, `hash`, `checksum`, `*_hash`. ocx: 43 typed digest fields, 0 untyped; grim: `pinned` 7, `digest` 2, `manifest_digest` 1, `layer_digest` 1, `sha256` 1, all plain strings.
- Discriminator: `type` tags a union arm or sub-category (Kubernetes rule), `kind` is reserved for the artifact taxonomy (skill/rule/agent/bundle), `status` is outcome, `action` / `event` / `state` are forbidden as tag keys. ocx `type` 75 uses; grim `kind` 18, `action` 9, `status` 8, `state` 4.
- grim's `context` object spends `kind` on two meanings (registry entry `kind: registry|index` in `registries[]`, artifact `kind` elsewhere). Rename the registry one to `type`; that is a wire change, so it needs a schema_version bump or an alias period.
- Finding location is `path` + `line` (+ `column`); forbid `page`, `file`, `where`, `location` for it. Measured in the lore check scripts: `line` 32, `rule` 16, `page` 9, `path` 8, `file` 3, `where` 1 across 13 scripts.
- Time: `<verb>_at` with the `Timestamp` $def (RFC 3339, UTC `Z`); forbid bare `created`, `updated`, `*_time`, `*_date`, `*_timestamp`. Lore index `metadata.json` has `created` in 118/118 files and writes `+02:00` offsets, which the ocx `Timestamp` pattern (`Z` only) rejects.
- Durations: unit in the name, `_seconds` by default and `_ms` for sub-second; no unitless `timeout`/`duration` number. (k8s `timeoutSeconds`, Azure `ttlSeconds`, AIP-142 legacy `_millis`.)
- Shape version vs tool version: `schema_version` is the shape (ocx 56 uses), bare `version` is only legal when the enclosing object IS the versioned thing; inside a multi-subject object qualify it (`tool_version`, `package_version`). Lore index uses `schema`, OCI uses `schemaVersion`: three spellings of one idea.
- Suffix semantics are a contract: `_id` opaque string identity assigned by a system, `_name` leaf label, `_ref` a reference to a record, `_identifier` an OCI reference, `_digest` content address, `_at` instant, `_path`/`_dir` filesystem, `_url` http(s) only, `_uri` any scheme.
- Same flag name, same value type, same value-name across the family. Measured conflicts: `--index` is a PATH in ocx and an INDEX url/git locator in grim; `--project` is a bool in grim and `<PATH>` in ocx; `--version` is a bool (tool) and a `VERSION` value (package) inside grim; `--output` has four value names in ocx (DIR, DIRECTORY, OUTPUT, PATH); `--registry` is `HOST/PATH` in one ocx command and `REGISTRY` elsewhere.
- `registry` = an OCI endpoint host; `index` = a package-listing source; `platform` = os/arch triple (ocx `Platform` $def); `client` = AI tool target (grim). Never use `platform` for a client target, never `registry` for an index.
- The "same concept?" heuristic is a three-question test run before adding any key: (1) does the glossary or a sibling tool already have a key for this noun, (2) would a reader substituting the existing key lose information, (3) does the value type match. Yes/no/yes means reuse.
- A synonym lint is a grep over three surfaces (schema property names, `--help` flag names, check-script JSON keys) against the registry's `forbidden` regexes, with an exceptions table that demands a reason, the same form as ocx `exemptions.toml`.

## Findings

### 1. What the guideline corpora agree on (and where they split)

**Agree: same concept, same name.** Azure: "use the same name for the same concept and different names for different concepts wherever possible" ([Azure considerations](https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md)). Google's JSON guide: reserved names such as `kind`, `items`, `error.code`, `error.message` must not be reused "for other purposes" ([Google JSON guide](https://google.github.io/styleguide/jsoncguide.html)). AIP-148 pins a standard-field table (`name`, `display_name`, `title`, `create_time`, `update_time`, `delete_time`, `expire_time`, `purge_time`, `uid`, `annotations`) ([AIP-148](https://google.aip.dev/148)).

**Split on suffixes and time.** The corpora disagree and a family must pick one set:

| Concern | AIP (Google) | Azure | Kubernetes | OCI | Fleet decision (this dive) |
|---|---|---|---|---|---|
| timestamp | `_time` ([AIP-142](https://google.aip.dev/142)) | `At` suffix: `createdAt` ([Azure](https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md)) | `creationTimestamp`, `lastTransitionTime` ([k8s](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)) | annotation `created` ([OCI annotations](https://github.com/opencontainers/image-spec/blob/main/annotations.md)) | `_at` (already ocx IC-08) |
| resource id | `uid` (UUID4), `*_id` only when ID alone suffices ([AIP-122](https://google.aip.dev/122), [AIP-148](https://google.aip.dev/148)) | `Id` suffix for the identifier ([Azure](https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md)) | `uid`, `name` | `digest` is the identity | `identifier` for OCI references, `_id` only for system-assigned opaque ids |
| reference to another record | field named after the target, `_name` only if needed, `_id` if ID suffices ([AIP-122](https://google.aip.dev/122)) | not specified (the doc says no rule covers references) | `{field}Ref`, `{field}Refs` ([k8s](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)) | descriptor by `digest` | `<role>_digest` for content, `<role>_identifier` for packages, `_ref` only for a structured ref object |
| discriminator | not in AIP-148 | `kind` ([Azure](https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md)) | `kind` = top-level API type, `type` = sub-category ([k8s](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)) | `mediaType`, `artifactType` | `type` (variant tag), `kind` (artifact taxonomy only) |
| duration | `Duration` type; legacy int with `_seconds`/`_millis`/`_micros`/`_nanos` ([AIP-142](https://google.aip.dev/142)) | unit in name: `ttlSeconds` ([Azure](https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md)) | `timeoutSeconds` ([k8s](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)) | none | `_seconds`, `_ms` |

The Azure doc as fetched has no rule for references to other resources and no rule for `name`; do not cite Azure for `_name` semantics. The page was fetched in full for the considerations document but the main Guidelines.md was not, so "Azure has no rule" holds for the document read only.

AIP-148 on `name`: it is "the resource name" and "should be the first field"; AIP-122 says other fields "need a more specific name, such as `display_name`" ([AIP-122](https://google.aip.dev/122)). AIP-148 also says `_name` "should not be used to describe other kinds of names, unless this AIP covers that case" ([AIP-148](https://google.aip.dev/148)).

AIP-140 line: `identifier` is a long form the abbreviations rule flags in favour of `id` ([linter abbreviations](https://linter.aip.dev/140/abbreviations)); the same rule flags `configuration`, `information`, `specification`, `statistics`. The fleet deliberately uses `identifier` for OCI references (see Finding 3), so any adopted AIP-style lint must carve this out.

**Historical-only:** Google's JSON style guide describes a 2010s `data`/`error` envelope with `apiVersion`, `selfLink`, `currentItemCount` ([Google JSON guide](https://google.github.io/styleguide/jsoncguide.html)); treat its reserved-name list as precedent, not a template. Its camelCase rule is irrelevant to the snake_case fleet (JDOC-NAME owns case).

### 2. Measured concept-to-key map (the fleet, as of 2026-12-11)

Method: property names counted from `ocx/crates/ocx_schema/contract/baseline/reports.json` (368 distinct names), `grimoire/src/api/*.rs` `pub` fields (152 distinct), `jq`/regex over `metadata.json` in grimoire-lore `index/` (118 files), and a regex over `skills/*/checks/*.py` (13 scripts emit findings). Flags from a recursive `--help` walk of the debug binaries: grim 45 commands, ocx 85 commands. Counts include `*Root` schema copies, so they rank, not census.

| Concept | ocx reports | grim reports | index / lore metadata | check scripts | Verdict |
|---|---|---|---|---|---|
| package identity | `identifier` 19, `package` 14, `pinned_identifier` 1 | `name` 16, `reference` 5, `alias` 5, `key` 5, `source` 2, `ref` 1, `repository` 2, `package` 2 | `id`, `ref`, `name`, `repository` 46 files | n/a | key `identifier`; split drift 19:14 in ocx, ~16:5:2 in grim |
| digest | `digest` 14, `referrer_digest` 8, `subject_digest` 7, `manifest_digest` 5, `sidecar_digest` 3, `bundle_digest` 2, + 6 singles; `pinned` 8 (see note) | `pinned` 7, `digest` 2, `manifest_digest` 1, `layer_digest` 1, `sha256` 1 | n/a | n/a | key `digest` / `<role>_digest`; `pinned` and `sha256` forbidden |
| discriminator | `type` 75, `kind` 13, `status` 31 | `kind` 18, `action` 9, `status` 8, `state` 4 | `kind` 118, `schema` 118 | `kind` 5, `type` 5 | `type` = tag; `kind` = artifact taxonomy; `status` = outcome |
| finding location | `path` 13, `location` 2, `file` 1, `line` 1 | `path` 7, `file` 2 | n/a | `line` 32, `page` 9, `path` 8, `file` 3, `where` 1 | `path` + `line`; `page`/`file`/`where`/`location` forbidden |
| time | `signed_at` 4, `stamp_written_at` 4, `fetched_at` 2, `pause_ends_at` 2, `generated_at` 1, `modified_at` 1 | `created` 2 | `created` 118 (with `+02:00`) | `--today` 5 flags | `_at`, Z-only |
| shape vs tool version | `schema_version` 56, `version` 10 | `version` 7 | `schema` 118 | n/a | `schema_version`; qualify bare `version` |

Notes on the table:
- The ocx digest note: `pinned` (8) in ocx is a reference-state field, not necessarily a digest; I did not open each ocx struct. The grim audit row reads `pinned` as a digest in 6 report rows ([clijson-audit/json-output-contracts.md](file:///home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-output-contracts.md)), and I confirm the field name only. The lint must therefore key on the type (`$ref Digest`), not only on the name.
- ocx already enforces the digest and time rows by suffix: `vocabulary_for` in `ocx_sdkgen/src/lint.rs` maps `*identifier` to `PackageRef|PinnedPackageRef`, `*digest` to `Digest`, `*_at` to `Timestamp`, `*size` to `ByteSize`, `*_path|*_dir|*home` to `AbsolutePath|RelativePath`, `platform(s)` to `Platform`, `registry` to `RegistryHost`. L11 reports a property with that name that is not a `$ref` to the expected `$def`; L12 reports a vocabulary `pattern` or `format` re-spelled outside its `$def` (`/home/mherwig/dev/ocx-sh/ocx/crates/ocx_sdkgen/src/lint.rs`, lines 76-77, 709-730). That is a name-implies-type lint, and it does NOT catch synonyms (`pinned`, `package`, `created`): a synonym has no vocabulary entry, so it passes silently. The registry here adds the missing half, forbidden-name.
- The four ocx vocabulary $defs, verbatim from the baseline: `Digest` `^sha(256|384|512):[0-9a-f]+$`; `Timestamp` `format: date-time` plus `^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$`; `DependencyName` and `EntrypointName` both `^[a-z0-9][a-z0-9_-]*$`, `maxLength 64`.
- Two $defs with identical patterns (`DependencyName`, `EntrypointName`) is deliberate type-per-role but invisible to a name-only lint; keep them distinct by role name.

**Compare to the standard:** the OCI digest grammar is `algorithm ":" encoded`, registered `sha256`, `sha512`, `blake3`; implementations SHOULD accept unrecognized algorithms matching the grammar ([OCI descriptor](https://github.com/opencontainers/image-spec/blob/main/descriptor.md)). The ocx `Digest` pattern accepts only `sha256|sha384|sha512` hex, and not `blake3`. This is a wire-vocabulary narrowing, fine for output, wrong for a validator of foreign input. State it in the registry's `type_ref` notes.

### 3. Package identity

Evidence: ocx `identifier` 19 (17 typed per the audit, `PackageRef` 14, `PinnedPackageRef` 3) beside `package` 14 (10 plain `string`); grim `name` 16, `reference` 5, `ref` 1, `source` 2 (audit: grim `name`+`source`+`ref|reference` at 4:1 `ref`:`reference`); lore `metadata.json` has `id`, `ref`, `name` in all 118 files.

Incorrect (one ocx tool, two spellings):
```json
{"identifier": "ocx.sh/cmake:3.28", "dependencies": [{"package": "ocx.sh/ninja:1"}]}
```
Correct:
```json
{"identifier": "ocx.sh/cmake:3.28", "dependencies": [{"identifier": "ocx.sh/ninja:1"}]}
```

Decision and why:
- `identifier` (typed PackageRef / PinnedPackageRef) is the key for "an OCI package reference". It is already the typed majority in ocx, and `--identifier/-i` is already the ocx flag for it, so key and flag agree.
- `name` is the leaf label only. AIP-122's `name` is the full resource name ([AIP-122](https://google.aip.dev/122)); here the roles are inverted deliberately because OCI uses `name` for the repository path in the distribution API and the fleet needs the full form to be called out as `identifier`. This is a recorded deviation, with `exceptions[]` entry, not an oversight.
- `id` means a system-assigned opaque id (AIP `uid`, Azure `Id`: "use Id suffix for the name of the identifier of a resource" ([Azure](https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md))). The AIP-140 abbreviations rule would rewrite `identifier` to `id` ([linter abbreviations](https://linter.aip.dev/140/abbreviations)); do not adopt it blind: `id` and `identifier` would then collapse two concepts (opaque id vs structured reference).
- `ref` / `reference` is forbidden as a key because Kubernetes gives `Ref` a precise meaning, an object that points at another object (`secretRef`, `{field}Refs`) ([k8s conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)); a string OCI reference is not that.

### 4. Digest

OCI's own vocabulary: descriptor properties `mediaType`, `digest`, `size`, `urls`, `annotations`, `data`, `artifactType`, `platform`; `digest` is "the content identifier" ([OCI descriptor](https://github.com/opencontainers/image-spec/blob/main/descriptor.md)); the annotations `base.digest` and `base.name` ([OCI annotations](https://github.com/opencontainers/image-spec/blob/main/annotations.md)) show the role-prefix pattern (`base.` + `digest`). The referrers model names the pointed-at manifest `subject` ([OCI manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md), [OCI 1.1 post](https://opencontainers.org/posts/blog/2024-03-13-image-and-distribution-1-1/)), which is where ocx's `subject_digest` and `referrer_digest` come from.

Rule shape: `digest` when the object IS the thing addressed; `<role>_digest` when the object points at another thing, role being a noun the OCI spec or the domain already uses (`manifest`, `subject`, `referrer`, `config`, `layer`, `bundle`).

Incorrect (grim today, plain strings, 4 spellings in one tool):
```json
{"pinned": "sha256:ab12...", "layer_digest": "sha256:cd34..."}
```
Correct:
```json
{"digest": "sha256:ab12...", "layer_digest": "sha256:cd34..."}
```
`pinned` states a status, not a thing; if the field means "this identifier has been pinned" it is a boolean named `pinned`; if it holds a digest it is `digest`. The lint must not accept one name for both.

### 5. Discriminator: type, kind, action, event, status, state

- Kubernetes: "`kind` is reserved for top-level API types; `type` should be used for distinguishing sub-categories within objects or subobjects" ([k8s conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)).
- Azure: discriminator "named `kind`", extensible enum, not patchable ([Azure considerations](https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md)). Azure and Kubernetes disagree; Google's reserved `kind` "identifies the type of object" ([Google JSON guide](https://google.github.io/styleguide/jsoncguide.html)).
- The fleet's own L05 forbids a payload property named `type` inside a tagged union (the tag IS the discriminator), and 15 union arms use `type` (audit) with `type` 75 times in the baseline.

Fleet reality: ocx error `kind` (11 closed values: `usage_error` ... `internal`), artifact `kind` (grim 18, lore 118, `com.grimoire.kind` in the manifest per `publish.toml`), grim `registries[].kind` (`registry|index`, `context_report.rs:19,65`), `action` 9, `state` 4. So `kind` carries at least three meanings across the family, plus error class.

Decision (smallest consistent set):
1. `type` = tag on a variant (union arm tag, event type, config-report action). Replace `action`, `event`.
2. `kind` = artifact taxonomy (skill | rule | agent | bundle | mcp) only; it is the OCI manifest annotation `com.grimoire.kind` and the lore index key; one meaning.
3. `status` = outcome/lifecycle value of one operation; `state` forbidden as synonym.
4. grim `registries[].kind` becomes `type`; ocx error `kind` stays as an exception because it is shipped wire (error document) and the class is a different axis (a closed error class); record it as an exception with a reason and a retire-by-schema-bump date.

Incorrect (one grim context object, two meanings):
```json
{"artifacts":[{"kind":"skill"}], "registries":[{"alias":"lore","kind":"index"}]}
```
Correct:
```json
{"artifacts":[{"kind":"skill"}], "registries":[{"alias":"lore","type":"index"}]}
```

### 6. Finding location

Check-script findings (13 scripts): `line` 32, `rule` 16, `page` 9, `path` 8, `file` 3, `where` 1. A representative finding is `{"page": str(page), "line": line, "rule": rule, "message": message}` from several scripts, while others emit `file`/`path`. Google's reserved error trio is `location` + `locationType` + `domain/reason` ([Google JSON guide](https://google.github.io/styleguide/jsoncguide.html)), where `location` is typed by `locationType`; an untyped bare `location` that holds sometimes a path and sometimes a field pointer is the failure the Google guide guards against.

Decision: a finding is `{"rule": "<id>", "path": "<repo-relative, / separators>", "line": N, "message": "..."}` (`column` optional); `severity` only when it takes values from a closed set. `page` is allowed only as a domain term in a docs-specific tool (a documentation page is not a file path), and then as `page_path`. `where` and bare `file` are forbidden.

### 7. Time and duration

- `_at` for instants: Azure "use an At suffix in names of date-time values", `createdAt` not `created` ([Azure](https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md)); ocx IC-08 and L11 enforce `_at` -> `Timestamp` (`.claude/rules/subsystem-interface-contract.md` IC-08; `lint.rs:717`). AIP-142 chooses `_time` and requires the imperative form: `publish_time`, not `published_time` ([AIP-142](https://google.aip.dev/142)). The fleet takes Azure's `_at` with the AIP imperative: `created_at`, `signed_at`, `fetched_at`.
- Value: RFC 3339 (Azure, k8s, OCI annotations all agree) ([OCI annotations](https://github.com/opencontainers/image-spec/blob/main/annotations.md)); the ocx `Timestamp` is stricter: UTC `Z`, no offset, no fraction.
- Drift: lore `index/**/metadata.json` `"created": "2026-10-11T15:14:40+02:00"` (118/118) violates both the bare-name rule and the Z-only pattern. grim `created` 2 in reports.
- Durations: unit in the name ("include the time unit in the property name", `ttlSeconds`) ([Azure](https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md); [k8s](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md); AIP-142 legacy units `seconds|millis|micros|nanos`). Fleet: `_seconds` default, `_ms` for sub-second (grim `duration_ms` 1 is already this); never a bare number named `timeout`.
- Time-valued flags: `--timeout <SECONDS>` in check scripts (5 scripts) must document the unit in help; flag `--today` (5 scripts) is a test-only clock override, keep it but document as such.

Incorrect: `{"created": "2026-10-11T15:14:40+02:00", "timeout": 30}`
Correct: `{"created_at": "2026-10-11T13:14:40Z", "timeout_seconds": 30}`

### 8. Shape version vs tool version

OCI: `schemaVersion` "specifies the image manifest schema version", fixed `2`, "identifies the structural format of the manifest, not the version of the image's contents" ([OCI manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md)). Also OCI annotation `org.opencontainers.image.version` is the packaged software's version ([OCI annotations](https://github.com/opencontainers/image-spec/blob/main/annotations.md)). Google's `apiVersion` is "separate from data versioning" ([Google JSON guide](https://google.github.io/styleguide/jsoncguide.html)). So standards keep the two apart by qualified names.

Fleet: ocx `schema_version` 56 (shape), ocx `version` 10 (about, version roots: the tool), grim `version` 7 (grim context: the tool; also the package version in `grim --version <VERSION>`), lore `schema` 118. `grim` also reuses `--version` as a boolean at the root (the tool) and as a `VERSION` value inside a subcommand (a package pin): same flag, two meanings, in one binary (`/tmp` walk; `grim_flags.txt`: `--version ['-', 'VERSION']`).

Decision: shape = `schema_version`; the shipped tool = `tool_version` when it shares an object with anything else versioned; `version` bare is legal only where the object is the single versioned thing. Flag `-V/--version` stays the tool-version flag only; a package-version flag is `--package-version` or a positional `identifier:tag`.

### 9. Domain terms: registry, index, config, global, project, scope, platform, client

Measured flags (recursive `--help` walk):

| Flag | ocx | grim | Conflict |
|---|---|---|---|
| `--index` | `<PATH>`, "Overrides the local index home directory", env `OCX_INDEX` (baseline `cli.json`: `value.type path`) | `<INDEX>`, "Package-index locator (http(s):// static base, or a git repository)" (`grim config add --index`, `src/command/config.rs:99-110`) | same name, directory vs locator |
| `--index-repo` | `<REPOSITORY>` | not present | |
| `--project` | `<PATH>` | bool | value type differs |
| `--global`/`-g` | bool | bool | `-g` also `--group` in ocx; C02 exemption "position disambiguates" |
| `--output` | value names DIR, DIRECTORY, OUTPUT, PATH | `<DIR>` | value-name drift (C06 pins the spelling, not the value name) |
| `--registry` | `HOST/PATH` and `REGISTRY` | `<REGISTRY>` | value-name drift |
| `--version` | tool flag | tool flag AND `VERSION` value | one flag two meanings |
| `--config` | `<FILE>` | `<CONFIG>` | value-name drift |
| `--platform/-p` | `<PLATFORM>` (26 commands) | absent; AI target is `--client` (9 keys) | different concept, different word: keep |
| `--kind/-k`, `--name/-n` | absent | present | grim-only |

Vocabulary decisions:
- **registry**: an OCI endpoint (`ghcr.io`), `RegistryHost` $def in ocx, key `registry`. **index**: a listing source of packages that may point at several registries ("index entries carry their own registry refs", grim `config add` help). Never use one for the other.
- **`--index`**: a locator that is either an `https://` base, a git URL, or a directory; value name `<LOCATOR>`; type `IndexLocator` $def. ocx's `--index <PATH>` is a local home directory, which its own IC-08 would call `_dir`; the clean fix is `--index-dir` in ocx with `--index` kept as hidden alias for one release, or `--index` accepting a locator in both tools. Which one is a product decision (owner); the glossary only records that today the same flag has two types, which an `--index` cross-tool probe reports.
- **global / project / scope**: a scope has the closed values `global` and `project` (grim `scope` key, 4 uses). Flags `--global/-g` and `--project`. A flag that carries a path to a project is `--project-dir`; a bare `--project` is the bool selecting project scope. `config` = the settings file/layer; `--config <FILE>`, key `config_path`.
- **platform** = os/arch(/variant) triple, `Platform` $def, flag `-p/--platform`. **client** = an AI tool target (claude, cursor, ...), flag `--client`. The `target` key (grim 1) is forbidden because it means both.
- **identifier vs source**: ocx `--identifier/-i`; grim takes the same noun positionally. The glossary pins the key and the flag, not the positional rule.

### 10. Suffix semantics (the contract each suffix signs)

| Suffix | Means | Value type | Not |
|---|---|---|---|
| `_id` | system-assigned opaque string; never parsed by a client | string (UUID/ULID/int-as-string) | not an OCI reference, not a human label |
| `_name` | leaf label unique in a namespace, user- or tool-chosen | pattern-typed string (`DependencyName`) | not a path or full reference |
| `_ref` | an object that points at another record (k8s `{field}Ref`) | object | not a bare string (use `_identifier`) |
| `_identifier` | an OCI package reference | `PackageRef`/`PinnedPackageRef` | not `package`/`ref` |
| `_digest` | content address `alg:hex` | `Digest` | not `_hash`, `_sha256`, `_checksum` |
| `_at` | instant | `Timestamp` (UTC `Z`) | not `_time`, `_date`, `_timestamp`, bare `created` |
| `_seconds`, `_ms` | duration | non-negative number | not unitless |
| `_path`, `_dir` | filesystem location (file / directory) | `AbsolutePath`/`RelativePath` | not a URL |
| `_url` / `_uri` | `_url` http(s) only, `_uri` any scheme (AIP-140: "Use `uri` for arbitrary URIs and `url` for URL-only fields") ([AIP-140](https://google.aip.dev/140)) | string, format `uri` | |
| `_size`, `_bytes` | byte count | `ByteSize` | `_bytes` is raw count in a carrier object (ocx `carrier_bytes` 4) |
| `_count` | number of items | integer | not `total` without a collection |
| `_code` | standardized code: `language_code` BCP-47, `region_code` CLDR, `currency_code` ISO-4217 ([AIP-143](https://google.aip.dev/143)) | string | |

AIP-143 requires `string`, not enum, for these and canonical case on output ([AIP-143](https://google.aip.dev/143)). AIP-140 also bans prepositions (`written_by`, `reason_for_error`), puts adjectives first (`collected_items`), and drops `is_` from booleans except for reserved words ([AIP-140](https://google.aip.dev/140), [rule](https://raw.githubusercontent.com/googleapis/api-linter/main/docs/rules/0140/prepositions.md)). Those are JDOC-NAME territory; they are cited here only because they decide synonyms (`author` vs `written_by`).

AIP linter rules that bear on the glossary, by name: `core::0148::use-uid` (a resource message must use `uid`, not `id`: incorrect `string id = 2;` correct `string uid = 2;`) ([rule](https://raw.githubusercontent.com/googleapis/api-linter/main/docs/rules/0148/use-uid.md)); the AIP-148 index also lists `declarative-friendly-fields`, `field-behavior`, `human-names`, `ip-address-format`, `uid-format` ([linter 148](https://linter.aip.dev/148/)); AIP-140 rules `abbreviations`, `base64`, `lower-snake`, `numbers`, `prepositions`, `reserved-words`, `underscores`, `uri` ([linter 140](https://linter.aip.dev/140/)). The buf `STANDARD` category adds `FIELD_LOWER_SNAKE_CASE`, `ENUM_VALUE_PREFIX`, `ENUM_ZERO_VALUE_SUFFIX`, `RPC_REQUEST_STANDARD_NAME`, but none of buf's lint rules checks vocabulary (synonym) agreement ([buf lint rules](https://buf.build/docs/lint/rules)). Conclusion: no off-the-shelf linter checks a family glossary; the closest in kind is the ocx L11/L12 name-to-type table, so the glossary must ship its own checker.

### 11. The "same concept?" heuristic for new names (judgment, three questions)

Before adding a key or flag `X`:
1. **Noun lookup.** Is there a glossary row whose concept, canonical or forbidden list matches `X`'s noun after stripping the suffix (`created_at` -> `created`)? If yes, use the canonical key. If no, continue.
2. **Substitution test.** Replace `X` by the nearest existing key in one sentence of the docs. Does the sentence lose information (a different role, a different cardinality, a different unit)? No loss means synonym: reuse.
3. **Type test.** Same value grammar as the existing key (same `$def`, same pattern, same unit)? Different type means a different concept and needs a different NAME, never the same name with a different type (the `--index`, `--project`, `--version` failures above are same-name-different-type).
If it survives all three, add a glossary row in the same change that adds the key.

### 12. Machine-readable form

One file, TOML, per repository fleet, versioned with the tools (sibling-dive registry file; merge the `[[term]]` array into it). Schema:

```toml
[[term]]
concept   = "digest"
canonical = ["digest", "*_digest"]          # key or suffix
flag      = ""                               # canonical flag spelling, "" if none
forbidden = ['^pinned$', '^sha256$', '_hash$', '_checksum$']   # regexes over key names
type_ref  = "Digest"                         # $def or JSON Schema pattern name
note      = "role noun before _digest"

[[term]]
concept = "package identity"
canonical = ["identifier", "*_identifier"]
flag = "--identifier"
forbidden = ['^package$', '^pkg$', '^ref$', '^reference$']
type_ref = "PackageRef|PinnedPackageRef"

[[exception]]
tool   = "ocx"
match  = "error.kind"
reason = "shipped wire; error class is a different axis than artifact kind"
retire = "next schema_version bump"
```

Why TOML and not JSON Schema: JSON Schema (draft 2020-12) cannot express "this property name is forbidden" without a `propertyNames` `not` pattern per $def, and it cannot span `--help` flags. The file is the single source for both the schema lint and the flag lint. ocx's existing `exemptions.toml` (fields `rule`, `document`, `pointer`, `reason`, `adr`) is the precedent for the exception table: every exception names a reason and a decision record.

### 13. The synonym lint (algorithm)

Three surfaces, one registry:
- **Schema keys:** `jq -r '.. | objects | select(has("properties")) | .properties | keys[]'` over each published schema or a captured sample (`jq -r 'paths|map(tostring)|last'`) -> set of key names.
- **Flags:** recursive `--help` walk (regex `^\s+(-\w, )?(--[a-z0-9-]+)( <([A-Z_/]+)>)?`) -> set of (flag, value_name) pairs.
- **Script findings:** JSON keys in the output of `--self-test`/`--format json` runs.

For each key, `grep -E` each `forbidden` regex; each hit is a finding unless an `[[exception]]` matches (tool + key + a non-empty reason). Cross-tool check on flags: group `(flag)` by tool; report a flag whose `value_name` or boolean-ness differs between two tools (`--index`: PATH/INDEX, `--project`: PATH/bool). A one-liner for the forbidden-key pass over a captured sample:
```
jq -r '.. | objects | keys[]' sample.json | sort -u | grep -E -f <(tomlq -r '.term[].forbidden[]' family-vocabulary.toml)
```
Measured on the current fleet, the forbidden lists above would hit (keys): `package` 14 (ocx), `ref` 1, `reference` 5, `pinned` 7+8, `sha256` 1, `action` 9, `state` 4, `page` 9, `file` 4+, `where` 1, bare `created` 2+118. That is the first-run baseline a migration plan starts from.

## Normative guidance candidates

Each rule: rule; rationale; verification; CHECK CLASS.

1. **Pin the glossary as `family-vocabulary.toml` with `[[term]]` (concept, canonical, flag, forbidden[], type_ref) and `[[exception]]` (tool, match, reason, retire).** Rationale: a prose glossary cannot be linted and drifts (19:14 `identifier`:`package` in ocx today). Verify: the file parses, every `forbidden` regex compiles, every exception has a non-empty `reason` and `retire`. CHECK CLASS: deterministic. Probe: static TOML parse. Algorithm: `tomllib.load`; for each term `re.compile` every forbidden; for each exception assert `reason` and `retire` are non-empty strings; exit 65 otherwise.

2. **A key in a forbidden list is a defect unless an exception names it.** Rationale: one concept, one name ([Azure](https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md)). Verify: run the synonym lint on schemas, samples and flags. CHECK CLASS: deterministic. Probe: schema/sample key scan. Algorithm: collect keys via `jq '.. | objects | keys[]'` over each `--format json` sample and each published schema `.properties`; for each key and each forbidden regex report hits not covered by an `[[exception]]` (tool + match).

3. **Package references use `identifier` / `*_identifier`, typed `$ref PackageRef|PinnedPackageRef`; `package`, `pkg`, `ref`, `reference` are forbidden keys.** Rationale: ocx 19 vs 14, grim `reference` 5; `Ref` has a k8s meaning ([k8s](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md)). Verify: schema lint L11 plus the forbidden scan. CHECK CLASS: deterministic. Probe: schema lint. Algorithm: every property named `identifier` or ending `_identifier` must `$ref` the identifier $defs (existing `lint.rs:713`); every property matching `^(package|pkg|ref|reference)$` is a finding.

4. **Digest keys are `digest` or `<role>_digest` and `$ref Digest`; `pinned`, `sha256`, `*_hash`, `*_checksum` are forbidden as digest holders.** Rationale: 4 spellings in grim, 43/43 typed in ocx. Verify: schema lint plus sample regex. CHECK CLASS: deterministic. Probe: JSON sample validation. Algorithm: in each sample, for every string value matching `^sha(256|384|512):[0-9a-f]+$` the key must match `(^|_)digest$`; keys matching the forbidden regexes with such values fail.

5. **A string that matches the digest grammar under a non-digest key fails (value-driven check).** Rationale: catches `pinned` and `sha256` even when the registry omits them. Verify: as above. CHECK CLASS: deterministic. Probe: sample scan. Algorithm: walk every sample JSON, test every string leaf against `^[a-z0-9]+([+._-][a-z0-9]+)*:[a-zA-Z0-9=_-]+$` with algorithm in {sha256,sha512,blake3}; the owning key must end `digest`. ([OCI digest grammar](https://github.com/opencontainers/image-spec/blob/main/descriptor.md))

6. **`type` is the variant tag; `kind` is the artifact taxonomy only; `action`, `event`, `state` are forbidden as keys.** Rationale: k8s `kind`/`type` split; grim `kind` carries 3 meanings. Verify: forbidden scan plus a per-tool count of distinct `kind` value sets. CHECK CLASS: deterministic. Probe: sample scan. Algorithm: collect the set of values seen under every `kind` key across all samples of one tool; fail if the set mixes artifact kinds (`skill|rule|agent|bundle`) with anything else, or if a sibling key in the same object also carries a `kind`.

7. **A finding is `{rule, path, line, message}`; `page`, `where`, bare `file`, bare `location` are forbidden.** Rationale: measured `page` 9, `path` 8, `file` 3, `where` 1 in 13 scripts; scripts' output is fed to agents. Verify: run each check script with `--self-test --format json` and key-scan. CHECK CLASS: deterministic. Probe: JSON sample validation against a `finding.schema.json` with `required: [rule, path, line, message]`, then the forbidden scan.

8. **Instants end `_at` and are `$ref Timestamp` (UTC `Z`); bare `created`/`updated`, `_time`, `_date`, `_timestamp` are forbidden.** Rationale: Azure `At` ([Azure](https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md)), ocx IC-08; lore `created` 118/118 with `+02:00`. Verify: schema lint L11 (`_at`) plus a sample value test. CHECK CLASS: deterministic. Probe: JSON sample validation. Algorithm: every string leaf matching RFC 3339 must (a) sit under a key ending `_at` and (b) match `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$`.

9. **Durations carry a unit suffix `_seconds` or `_ms`; a numeric key named `timeout`, `duration`, `ttl`, `delay` without a unit is forbidden.** Rationale: k8s/Azure/AIP all put the unit in the name. Verify: key scan; flag help text names the unit. CHECK CLASS: deterministic. Probe: key regex `^(timeout|duration|ttl|delay|interval)$` on number-typed leaves; and for flags, `--help` default line must contain `seconds|ms`.

10. **`version` bare is legal only when the object is the single versioned subject; shape version is `schema_version` and appears on every root.** Rationale: ocx `schema_version` 56, lore `schema`, OCI `schemaVersion` show three spellings; tool vs package version collide in grim context. Verify: for each sample object with a `version` key, count keys ending `_version`/`version` and nested versioned objects. CHECK CLASS: judgment. Heuristic: "reading-aloud test": read the object as a sentence; if "the version" can mean two things, qualify it. Reviewer question: which thing does this `version` version?

11. **One flag name has one value type and one value-name across the family.** Rationale: `--index` PATH vs INDEX, `--project` PATH vs bool, `--version` bool vs VERSION, `--output` 4 value names, `--registry` 2. Verify: recursive `--help` walk of every binary in the family. CHECK CLASS: deterministic. Probe: binary `--help` walk. Algorithm: BFS the `Commands:` section, parse `(short?, --long, <VALUE>?)` per line, build `{long: {(tool, value_name or '-')}}`; fail if a long maps to more than one value_name or both bool and valued, after dropping exceptions. Measured today: 6 flags fail.

12. **A short letter keeps one meaning per tool, and the same letter-to-flag pairs hold across tools (`-o` output, `-g` global, `-f` force, `-q` quiet, `-v` verbose, `-V` version, `-u` username).** Rationale: agents copy flags between tools. Verify: same walk. CHECK CLASS: deterministic. Algorithm: build `{short: {long}}` per tool and union across tools; fail where a letter maps to two longs in the union (ocx `-g`: `--global`, `--group`, exempt by C02 with a reason).

13. **`registry` = OCI host, `index` = package-listing locator, `platform` = os/arch, `client` = AI tool target; each word has one concept and one `$def`.** Rationale: `--index` is a path in ocx and a locator in grim; `platform` vs `client` already separate. Verify: key/flag scan against `type_ref`: `registry` -> `RegistryHost`, `platform` -> `Platform`, `index` -> `IndexLocator`. CHECK CLASS: deterministic. Probe: schema lint L11 (`vocabulary_for` already has `registry`, `platform`; add `index`, `client`). Judgment fallback when a new term arrives: rule 15.

14. **Suffix semantics: `_id` opaque, `_name` leaf label, `_ref` object, `_url` http(s) only, `_uri` any scheme, `_path`/`_dir` filesystem, `_digest` content address, `_size` bytes.** Rationale: a suffix is a type promise a reader and an agent rely on without opening the schema. Verify: schema lint: `_url` has `format: uri` and pattern `^https?://`; `_path` refs a path $def; `_id` not matching the identifier or digest grammar. CHECK CLASS: deterministic. Probe: schema lint. Algorithm: suffix -> required `$ref`/`format` table (the generalization of `vocabulary_for`), failure when a property with the suffix lacks it.

15. **Before adding a key or flag, run the three-question same-concept test (noun lookup, substitution, type), and add the glossary row in the same change.** Rationale: synonyms enter one reasonable name at a time. Verify: the diff that adds a new key under `properties` or a new `long` flag also touches `family-vocabulary.toml` or cites the existing term. CHECK CLASS: judgment. Heuristic: the "substitution test": say the new name where the old one fits in the docs; reviewer answers "does the sentence lose information?".

16. **Every exception names a reason and a retire-by marker.** Rationale: ocx `exemptions.toml` demands `reason` and `adr`; an exception table without a clock becomes the vocabulary. Verify: rule 1's parse. CHECK CLASS: deterministic. Probe: TOML parse; fail on empty `reason`, missing `retire`, or a `retire` date before 2026-12-11 when run today.

17. **Do not adopt AIP `identifier -> id` (`core::0140::abbreviations`) blindly; record it as an exception.** Rationale: the rule rewrites `identifier` to `id` ([linter abbreviations](https://linter.aip.dev/140/abbreviations)) and would merge reference and opaque id. Verify: any AIP-derived lint config in the repo disables or scopes that rule with `aip.dev/not-precedent` note ([rule text](https://linter.aip.dev/140/abbreviations)). CHECK CLASS: judgment. Question: does the reviewer's lint config lose the identifier/id distinction?

## AI-agent angle

**Designing:**
- Invents a fresh synonym from the local sentence (`package`, `ref`, `pinned`, `created`) because it never opens a sibling tool's schema. Mechanical check: the forbidden scan (rule 2) in CI, one failed key per run.
- Writes `kind` for every kind of category (artifact, registry, error), because the training data is full of Kubernetes. Check: rule 6 distinct-value-set test.
- Adds `--project` as a path (copied from ocx) in a tool where it is a bool. Check: rule 11 cross-tool walk.
- Picks `created`/`updated` (GitHub/Google JSON guide `updated`) and an offset timestamp. Check: rule 8 sample test.
- Reaches for `id` (AIP/Azure habit) where the family means `identifier`. Check: rule 3 forbidden `^id$` on package-valued keys is not possible by name alone; use the type test, a string leaf that parses as a PackageRef under a key not ending `identifier`.

**Calling:**
- Copies a flag from tool A into tool B, with the A value type (`--index ./dir` into grim, which expects a locator). Check: rule 11 shows the mismatch before the call; at runtime exit 64 with the usage error.
- Reads `pinned` as boolean in one tool and digest in another and builds a filter on it. Check: rule 5 value-driven scan flags it in samples.
- Treats bare `version` as the package version and compares it to a tag. Check: rule 10 and the `tool_version` qualification.
- Takes `page` as a path join key when `path` is expected, and silently gets no findings. Check: the finding schema (rule 7) with `required: [path]`.

## Contested / evolving

- **`_at` vs `_time` vs `Timestamp`** (as of 2026-12-11, no convergence): Google keeps `_time` ([AIP-142](https://google.aip.dev/142)), Azure `At`, Kubernetes `...Timestamp`/`...Time`. Direction: `_at` in JSON-native, `_time` in protobuf-native. Choose by whether the schema is also a `.proto`; the fleet is JSON-native, so `_at`.
- **`kind` vs `type` as discriminator**: Azure/Google `kind`, Kubernetes `kind` for API types and `type` for sub-categories. Trend: `type` as the tag in new JSON Schema `oneOf` designs. The fleet's L05 already bans a payload property named `type` inside a tagged arm.
- **`identifier` vs `id` vs `uid`**: AIP-148 now stresses `uid` (UUID4) and AIP-122's 2025-03-10 changelog dropped the "user IDs should not be UUIDs" guidance ([AIP-122](https://google.aip.dev/122)). OCI uses digest as identity. No consensus on a name for a structured reference; this dive keeps `identifier`.
- **`name` semantics**: AIP: full resource name; Kubernetes: unique within a namespace; fleet: leaf label. The three are incompatible; whichever a family picks, record it as a deviation.
- **Embedded vs referenced vocabulary**: ocx pins vocabulary as `$defs` (L11/L12). A shared remote `$id` vocabulary schema would let grim reuse them without copying; grim's reports have no schema at all today (`grim schema --kind` serves 6 TOML-input schemas only, audit). Not yet done anywhere in the fleet.
- **Digest algorithms**: OCI registers `sha256`, `sha512`, `blake3` and says unknown algorithms matching the grammar SHOULD be accepted ([OCI descriptor](https://github.com/opencontainers/image-spec/blob/main/descriptor.md)); ocx's `Digest` pattern is narrower (no `blake3`). Revisit when a registry serves blake3.
- **Era note:** the Google JSON style guide, k8s `Ref` form and Azure `At` suffix are guidance documents with no machine-checked rule names for vocabulary; only AIP has a linter (`api-linter`, rules under `core::0140`, `core::0148`), and no linter checks cross-API synonym agreement (buf lint included).

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://google.aip.dev/148 | AIP-148 standard fields (primary) | live 2026 | `name`, `uid`, `*_time`, `display_name` table; `_name` caution |
| https://google.aip.dev/140 | AIP-140 field names (primary) | live 2026 | no prepositions, adjective first, `uri` vs `url`, no `is_` |
| https://google.aip.dev/143 | AIP-143 standardized codes (primary) | live 2026 | `language_code`, `region_code`, `currency_code`, `time_zone` as strings |
| https://google.aip.dev/142 | AIP-142 time and duration (primary) | live 2026 | `_time`, imperative form, `_offset`, legacy unit suffixes |
| https://google.aip.dev/122 | AIP-122 resource names (primary) | live 2026, changelog 2025-03-10 | reference fields: `_name` only if needed, `_id` if ID suffices; `uid` |
| https://linter.aip.dev/148/ | AIP-148 linter rule index (primary) | live 2026 | rule names incl. `use-uid`, `uid-format`, `human-names` |
| https://linter.aip.dev/140/ | AIP-140 linter rule index (primary) | live 2026 | rule names: `abbreviations`, `prepositions`, `uri`, ... |
| https://linter.aip.dev/140/abbreviations | one AIP-140 rule (primary) | live 2026 | `identifier`->`id`, and its opt-out comment |
| https://raw.githubusercontent.com/googleapis/api-linter/main/docs/rules/0148/use-uid.md | rule doc (primary) | main, 2026 | exact incorrect/correct example |
| https://raw.githubusercontent.com/googleapis/api-linter/main/docs/rules/0140/prepositions.md | rule doc (primary) | main, 2026 | `written_by` -> `author`; `order_by`, `group_by` exempt |
| https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md | Kubernetes API conventions (primary; first 100,000 of 127,564 chars read) | master, 2026 | `{field}Ref`, `kind` vs `type`, units in names, metadata fields |
| https://google.github.io/styleguide/jsoncguide.html | Google JSON Style Guide (primary) | 2010s, still served | reserved names (`kind`, `items`, `error.code`, `location`/`locationType`); historical-flavoured |
| https://github.com/opencontainers/image-spec/blob/main/descriptor.md | OCI descriptor spec (primary) | main, 2026 | `digest`, `mediaType`, `artifactType`, digest grammar |
| https://github.com/opencontainers/image-spec/blob/main/annotations.md | OCI annotation keys (primary) | main, 2026 | `created` (RFC 3339), `version`, `base.digest`/`base.name` role-prefix pattern |
| https://github.com/opencontainers/image-spec/blob/main/manifest.md | OCI manifest spec (primary) | main, 2026 | `schemaVersion` as shape version, `subject` |
| https://opencontainers.org/posts/blog/2024-03-13-image-and-distribution-1-1/ | OCI 1.1 announcement | 2024-03 | `artifactType`, `subject`, referrers vocabulary |
| https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md | Azure API guidelines, naming sections | vNext, 2026 | `At` suffix, `Id` suffix, `kind`, "same name for the same concept" |
| https://buf.build/docs/lint/rules | buf lint rule categories | 2026 | proves naming lints cover case and structure, not vocabulary |
| https://docs.github.com/en/rest/guides/using-pagination-in-the-rest-api | GitHub REST guide (probe only) | 2026 | checked and found it names no field-naming rules; not relied on |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_sdkgen/src/lint.rs | ocx lint source (fleet) | working tree, 2026-12-11 | L11/L12 text and `vocabulary_for` |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/contract/baseline/reports.json, cli.json, exemptions.toml | ocx contract baseline (fleet) | working tree | vocabulary `$defs` verbatim, `--index` type, C02 exemption |
| /home/mherwig/dev/ocx-sh/ocx/.claude/rules/subsystem-interface-contract.md | ocx IC rules (fleet) | working tree | IC-07, IC-08 suffix rules |
| /home/mherwig/dev/grimoire-rs/grimoire/src/api/*.rs, src/command/config.rs, target/release/grim --help | grim report structs and flags (fleet) | working tree | grim key counts, `--index` locator, `--version` double meaning |
| /home/mherwig/dev/ocx-sh/grimoire-lore/index/**/metadata.json, skills/*/checks/*.py, publish.toml | lore index and check scripts (fleet) | working tree | `created`+offset (118), finding keys, `com.grimoire.kind` |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/json-output-contracts.md | fleet audit | 2026-12 | row-level evidence for digest/identifier spellings |

Caveats: the first Google JSON guide URL variants (`jsoncstyleguide.xml/.html`) returned 404; the content was read from `jsoncguide.html`. The Kubernetes page was read only to character 100,000; the remaining 27,564 characters were not read. `Azure Guidelines.md` returned 404 at the path tried, so Azure claims rest on `ConsiderationsForServiceDesign.md` only. Measurements used the debug-build binaries present on disk; a release build could differ.
