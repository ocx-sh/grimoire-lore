---
title: "Held-out test of the JSON document rulesets against tools outside the fleet"
agent: "clijson wave 2, held-out round (json-documents)"
model: claude-sonnet-5-5
date: 2026-12-11
tools:
  cargo: "1.100.1 (3acc79c0c 2026-11-05)"
  pip: "26.3 (python 3.14)"
  uv: "0.13.9"
  npm: "11.20.0 (node v26.13.1)"
  ruff: "0.17.5"
  gh: "2.105.0 (2026-11-17), authenticated, network on"
  docker: "29.10.0 (build fdd4b8e), local daemon 29.10.0"
method: "Captured 54 JSON documents (62 non-empty outputs, 75 invocations) from 7 tools in /tmp/claude-1000/s/645331188365/scratchpad/cap: success, empty and error cases per tool. Rows applied literally. DET rows run as scripts (strict parse with duplicate/NaN hooks, key regex, instant/duration/digest/float/path scans, raw-byte checks); behavioural rows run as probes (triple run with TZ/LC_ALL/cwd changed, pty versus pipe through script(1), contradictory flags, unknown flags, future-version fixtures). JUDGE rows read by the named heuristic. Source rows (static parse) and baseline rows (two versions) are N/A for installed binaries. Only read-only commands; every artifact lives under the scratchpad."
---

# Held-out test: JDOC-NAME, JDOC-SHAPE, JDOC-EVO, SEAM output rows on 7 outside tools

Scope: JDOC-NAME (26 rows), JDOC-SHAPE (32), JDOC-EVO (24), SEAM (28; only the output-selection rows 17, 20 to 25, 15, 27 are applicable), JSCH (21; all not applicable). Documents come from cargo, pip, uv, npm, ruff, gh and docker. Evidence files: `/tmp/claude-1000/s/645331188365/scratchpad/cap/*.out|err|rc`, lint script `/tmp/claude-1000/s/645331188365/scratchpad/lint.py`.

Result in one line: the rules found real defects in outside tools (section 5) but also show 7 MUST rows that need an exception clause (section 1), 14 ambiguous cells (section 2), 7 uncovered failure classes (section 3) and 10 checks that are dead or misfire (section 4). Counts: S1 = 7, S2 = 14, S3 = 7, S4 = 10, S5 = 8.

Verdict tally over the 94 non-JSCH table rows (SEAM-01..19 collapsed to one row; the 21 JSCH rows are all n/a and excluded): PASS 122, VIOLATES 162, UNCLEAR 11, NOT APPLICABLE 363 (of 658 tool-cells). Per tool VIOLATES / PASS: cargo 19/26, pip 16/18, uv 13/15, npm 34/16, ruff 22/20, gh 26/16, docker 32/11. Tool-cells with no JSON surface for the row count as n/a.

## Commands behind the evidence

Success / empty / error per tool (all under `cap/`):

| Tool | Success | Empty | Error |
|---|---|---|---|
| cargo | `cargo metadata --format-version 1 --manifest-path crate/Cargo.toml --offline`; `cargo build --message-format json` (ok, noop, after `touch`) | `--no-deps` (no `resolve`) | `cargo metadata ... nonexist/Cargo.toml` rc 101 text; `cargo build --message-format json` on a type error, rc 101, JSON on stdout, text on stderr |
| pip | `pip list --format json`, `pip list --outdated --format json`, `pip inspect`, `pip install --dry-run --report -` | `pip --python <empty venv> list --format json` gives `[]` | `pip show nonexistentpkgzz` rc 1 text; `pip install --dry-run --report - nonexistentpkgzz` rc 1 text |
| uv | `uv pip list --format json` | `uv pip list --format json --python <empty venv>` gives `[]` | `--python /nonexistent/py` rc 2 text |
| npm | `npm ls --json`, `--all --long`, `npm view left-pad --json`, `npm config list --json`, `npm install --dry-run --json` | `npm ls --json` on an empty project; on a dir with no package.json gives `{}` | `npm ls` with a missing dep (rc 1, report + error), `npm view nonexistentpkgzz-qq9 --json` (E404), `npm audit --json` without lockfile (ENOLOCK) |
| ruff | `ruff check --output-format json` (bad.py), `--output-format json-lines`, `ruff version/rule/config --output-format json` | good.py gives `[]` | syntax error (3 findings), nonexistent file (`E902` finding, rc 1), `--select ZZZ` rc 2 text, `--output-format jsonx` rc 2 text |
| gh | `gh repo view cli/cli --json ...`, `gh issue list --json ...`, `gh pr list --json ...` (with `statusCheckRollup`), `gh api repos/cli/cli/releases/latest` | `gh issue list --search <no match> --json number` gives `[]` | `gh repo view cli/nonexistent-zz --json name` rc 1 stderr only; `gh api repos/cli/nonexistent-zz` rc 1 JSON `{message,documentation_url,status}` on stdout |
| docker | `docker version --format json`, `docker info --format json`, `docker ps -a --format json`, `docker images`, `network ls`, `context ls`, `buildx ls` | `docker ps -a --filter name=zzqqnone --format json` gives 0 bytes | `docker inspect zzqqnone` rc 1 stdout `[]`; `docker version --format badfmt` rc 0 prints `badfmt` |

Legend for the table: tool columns are C = cargo, P = pip, U = uv, N = npm, R = ruff, G = gh, D = docker, in that order. PASS = P, VIOLATES = V, NOT APPLICABLE = `·`, RULE UNCLEAR = `?`. Each of the 131 rule rows has a row except SEAM-01..19 (one row) and JSCH, where every JSCH row is listed.

## 1. False positives (MUST rows that respected tools violate on purpose): 7

| # | Rule | Tools | The tool's reason | Proposed change |
|---|---|---|---|---|
| F1 | JDOC-SHAPE-17 (MUST: 2-space indent) | cargo, pip, uv, docker, gh (piped) all compact | Size and speed for machine consumers: `cargo metadata` on a large workspace is tens of MB; pip/uv/docker are piped by definition. Only npm indents. | Keep the one-trailing-`\n` and no-BOM halves MUST. Make indentation MUST for documents under a size budget the family states (for example 64 KiB), SHOULD above it, and require pty and pipe bytes to match. |
| F2 | JDOC-NAME-01 / NAME-03 (MUST: snake keys and enum values, per-key ledger) | docker (20 of 20 keys, 93 of 96 in `info`), gh (8 of 13), npm (`dist-tags`, `devDependencies`) | The document mirrors an upstream object model whose names are a public contract: docker `--format '{{.ID}}'` templates and `--format json` must share field names; gh `--json` field names are GraphQL names; npm keys are the `package.json` spec. | Add an exception clause: a document declared as a mirror of an upstream model (registry entry names the upstream spec) is exempt as a whole, not per key. The ledger cannot scale to 93 keys. |
| F3 | JDOC-SHAPE-20 (MUST for check scripts: repo-relative paths only) | ruff `filename` absolute even when invoked with a relative path | Editors and CI annotators open the file from any cwd. | Replace with "paths are relative to a base the document declares (`uriBaseId`), or absolute only when the caller passed an absolute argument". Absolute-always is the defect; absolute-because-asked is not. |
| F4 | JDOC-SHAPE-01 (MUST: object root, first key `schema_version`, never a bare array) | pip list, uv pip list, ruff, gh issue/pr list | Legacy roots that thousands of `jq '.[]'` scripts depend on; changing the root is a breaking change (JDOC-EVO). | Scope SHAPE-01 to new documents. Legacy bare-array roots go through the EVO-10 exemption (additive-only doctrine plus golden-diff gate) instead of failing outright. |
| F5 | JDOC-NAME-15 (MUST: duration key ends `_ms`/`_seconds`/`_days`, integer) | npm `config list --json`: `fetch-timeout: 300000` | The key must equal the flag (`--fetch-timeout`) and the env name, which SEAM-27 and ARGS-VAL (no units in flag names) require. The unit lives in the docs. | State that NAME-15 applies to report documents; a document that echoes a setting under its flag-derived key keeps that key and the input grammar. Resolve the SEAM-27 conflict in the rule text. |
| F6 | SEAM-22 (MUST: `--json` is a no-value switch, never an input flag) | gh `--json <fields>` | The flag selects output fields, which SEAM-24 explicitly allows as a bounded `--fields`. gh's `--json` is that bounded list under another name. | Resolve the 22/24 overlap: "`--json` is a no-value switch; field selection, if offered, is `--fields <list>`". gh then fails by name only, and the ruling should say that is acceptable for outside tools. |
| F7 | JDOC-SEAM-23 (MUST: no ESC byte unless `--color always`) | gh on a pty: colourised JSON | JDOC-SHAPE-17 itself allows colour "under the colour decision order", and the decision order enables colour on a TTY. gh follows that. The two rows contradict each other. | Pick one: JSON is never coloured unless `--color always` (then SHAPE-17's colour clause is deleted), or colour on a TTY is allowed (then SEAM-23's "no ESC byte unless" is softened to the decision order). gh also pretty-prints on the pty and queries the terminal, which neither row allows and should stay forbidden. |

Not counted as false positives, because the rule already contains the exit clause: borrowed upstream enum codes (`MERGEABLE`, `E404`, `F401`: ledger, NAME-03), and absolute paths in machine-local documents (NAME-25 machine-local class).

## 2. Unclear rules (could not apply literally): 14

| # | Row | Ambiguous words (quoted) | Problem | Replacement text |
|---|---|---|---|---|
| U1 | NAME-01 | "data map keys that the schema declares with `additionalProperties`/`propertyNames`" | Outside tools publish no schema. A schema-less lint cannot separate data keys from record keys: npm view fails 29 of 76 distinct keys, 27 of them version numbers. | "...except ledger keys and keys of an object the registry or schema lists by JSON Pointer as a data map. Without either, report object keys that match `^\d+(\.\d+)*$` or contain `/` or `@` as map-key candidates, not findings." |
| U2 | NAME-09 | "Keys chosen by data or users at runtime: an object map with `propertyNames`" versus "path-like keys: an array of objects with `name`/`id`" | npm `dependencies` keyed `@types/node` is both. The rule gives two answers. | "Keys chosen by data: an object map, unless a key can contain `/`, `.`, `@` or `~`, in which case an array of objects with `name`." |
| U3 | SHAPE-09 / NAME-10 | "Always emit a boolean as `true` or `false`" | docker emits `"true"`, `"false"` as strings. Is the string a boolean? | "Emit every boolean as the JSON literal `true` or `false`, never as the strings `\"true\"`/`\"false\"` or as 0/1." |
| U4 | SHAPE-17 versus SEAM-23 | "colour is the only allowed difference, and only under the colour decision order" versus "no ESC byte unless `--color always` is given" | Direct contradiction on a pty (see F7). | SEAM-23: "JSON on stdout never carries an ESC byte unless `--color always` is given. SHAPE-17's colour clause applies to plain output only." Delete the colour clause from SHAPE-17. |
| U5 | SHAPE-18 versus NAME-07 | "Emit fixed keys in declaration order with `schema_version` first" versus "Waive per family if `sort_keys` is the declared determinism policy" | ruff, gh, docker emit alphabetically. The waiver exists only in NAME-07's lint notes. | SHAPE-18: "...in declaration order, or in code-point order when the registry declares `key_order = \"sorted\"`; `schema_version` is first in both." |
| U6 | SHAPE-19 | "A read-only JSON command run twice in one environment" | `cargo build --message-format json` is not read-only, yet emits `fresh: false` then `fresh: true` for identical invocations. The row does not say whether builds are in scope. | "A JSON command run twice in one environment, with no input change between the runs, produces identical stdout. Cache-state fields (`fresh`, `cached`) are declared volatile pointers or removed." |
| U7 | SHAPE-02 | "the collection of a list command" | `npm ls` (tree), `cargo metadata` (graph), `pip inspect` (inventory): which are list commands? | "A command whose output mode is `report` and whose primary result is one homogeneous sequence of records." |
| U8 | NAME-25 | "schema description says \"machine-local\"" | Schema-less tools cannot declare. | "...declared machine-local in the schema description, or in the registry entry for the document when no schema is published." |
| U9 | SHAPE-12 | "a positional that names one entity" / "does the caller name a thing or describe a set?" | `npm view left-pad@9` names a range (a set) yet returns E404; `left-pad@1` returns an array, `left-pad@1.3.0` an object. | "An exact name or exact version names an entity; a range, glob or filter describes a set, and an empty set is `items: []` exit 0." |
| U10 | SHAPE-20 versus SEAM-17 versus NAME-25 | "Keep absolute paths ... out of documents" versus "emit only absolute paths in JSON" | cargo, npm, ruff, docker pass SEAM-17 and fail SHAPE-20 on the same fields. | SHAPE-20: "...unless the document is machine-local (NAME-25) and the field is declared; then SEAM-17 applies (absolute only)." |
| U11 | SHAPE-10 | "Never use `\"\"`, `0`, `-1` or `\"none\"` as a stand-in for \"no value\"" | ruff `edits[].content: ""` is a real empty replacement; npm `init-author-email: ""` is a default. A scan cannot tell. | "`\"\"` is a stand-in only where the consumer treats it and absence as the same state. A legitimately empty text value, or an empty string that is the documented default of a string setting, is a value." |
| U12 | NAME-15 versus SEAM-27 | "under the key that mirrors the flag" versus "ends `_ms`" | See F5. | See F5. |
| U13 | SHAPE-04, SHAPE-05, EVO-04, EVO-10 | "Declare each leaf command's output mode in machine-readable help" | The verification cell needs a CLI description file. Outside tools have none, so the row is VIOLATES for every tool by construction. | Add "N/A for tools that publish no machine-readable description; the family gate then requires one before the tool joins the family." |
| U14 | SEAM-22 versus SEAM-24 | "`--json` a no-value switch meaning \"emit JSON\", never an input flag" versus "a bounded `--fields`" | See F6. pip also uses `-o` for `--outdated`; the row does not say whether `-o` may be anything else. | See F6, plus "`-o` is reserved for `--output <path>`; a tool that cannot spend it says so in the registry." |

## 3. New failure classes (no row catches them): 7

| # | Mechanism | Instances observed | Failure scenario | Proposed row |
|---|---|---|---|---|
| C1 | **Root type depends on how many entities matched or on field selection.** | `npm view left-pad@1 version --json` prints an array of 9 strings; `npm view left-pad@1.3.0 version --json` prints the object; `npm view left-pad version --json` prints a bare string `"1.3.0"`; `npm pkg get name --json` gives `"scratch"`, `npm pkg get name version` gives an object, `npm pkg get nonexist` gives `{}`; `npm ls --json` is `{}` for no project, an object without `dependencies` for an empty one. | A script written with `jq '.[]'` against a range works until the range narrows to one version, then dies on an object. SHAPE-01 only demands an object root; SHAPE-08 only covers empty collections. | "The root type and key set depend on the command and its flags only, never on the number of matches or on which fields were selected. A single match is a one-element `items`." Check: DET differential run with a 1-match and an n-match fixture, compare `type` of root and key set. |
| C2 | **Scalar type coercion: a boolean, count or identifier carried as a string, or one key with two types across commands of one tool.** | docker network `IPv4: "true"`, `Internal: "false"`; docker version `Experimental: "false"`; docker images `Containers: "0"`, `SharedSize: "N/A"` while `docker info` has `Containers: 17` (integer). | `jq 'select(.IPv4)'` selects every network because the string `"false"` is truthy in jq, JS and Python. | "A field's JSON type follows its meaning (boolean, integer, string); no sentinel strings (`N/A`, `<none>`); one key name has one type across every document of the tool." Check: DET sample lint, value `^(true\|false)$` as string, `^\d+$` under count-named keys, type table per key across samples. |
| C3 | **Composite value serialised into one string.** | docker ps `Labels`: `"com.docker.compose.config-hash=8565...,com.docker.compose.container-number=1,..."`; npm view `author: "sebmck <sebmck@gmail.com>"`, `maintainers: ["name <email>", ...]`; docker ps `Ports`: `"0.0.0.0:3000->3000/tcp, [::]:3000->3000/tcp"`. | A label value containing a comma splits into wrong pairs; an email-in-angle-brackets parse breaks on names with `<`. JDOC-NAME-09 only chooses map versus list; nothing forbids encoding either inside a string. | "Never encode a map, list or record inside a string with a delimiter. Use an object or array." Check: DET sample lint, string values matching `^[^=,]+=[^,]*(,[^=,]+=[^,]*)+$` or `^.+ <[^>]+@[^>]+>$`; plus JUDGE "would a value containing the delimiter break this?" |
| C4 | **Undeclared dual emit: a legacy key and its replacement live side by side with no deprecation marker.** | pip inspect `archive_info.hash: "sha256=<hex>"` beside `archive_info.hashes.sha256: "<hex>"` (same fact, two keys, two grammars); npm config `init-author-email` and `init.author.email`. | An agent reads `hash`, another reads `hashes`; a mirror that rewrites one and not the other disagrees. NAME-02's collision check normalises `_`/`-` only and compares keys, not values; EVO-08 describes how to retire a key but cannot detect an unmarked pair. | "Within one object, no two keys may carry the same value after normalisation (strip `algorithm=`, case, separators) unless one has `deprecated: true`." Check: DET value-equality probe over sibling keys, plus the key-name probe extended to `.`. |
| C5 | **One field, two value grammars chosen by hidden state.** | cargo metadata package `id`: `path+file:///.../crate#scratch@0.1.0` when the directory name differs from the package name, `path+file:///.../c2#0.1.0` when it equals it (both captured). | An agent that parses ids with `#(.+)@(.+)` fails on the short form for packages whose directory is named like the package, the common case. NAME-23 requires one `$defs` entry per concept but a schema cannot express a grammar chosen by directory naming. | "A reference-shaped field has one grammar. A shorthand form that depends on context (cwd, directory name, uniqueness among siblings) is forbidden in machine output." Check: DET sample lint, group values by key, assert one regex matches all values in all samples; needs a fixture pair that triggers the shorthand. |
| C6 | **Flag-conditional key set.** | `cargo metadata --no-deps`: `resolve: null` where the default run has an object; `npm ls --long`/`--all`: adds `_id`, `path`, `_dependencies`, `extraneous`; `pip list --outdated`: adds `latest_version`, `latest_filetype`. | An agent builds a type from the default run, adds an innocuous flag, and a required key vanishes or turns null. SHAPE-16 covers only `--dry-run`; SHAPE-11 covers version flips. | "A flag that adds or removes keys must keep the key set stable by emitting `null`/`[]` for the omitted ones (null tools) or be listed in the registry as a shape-changing flag." Check: DET differential run of `cmd` against `cmd <flag>` over the help-walk flag list, compare key sets. |
| C7 | **Equivalent-escape byte instability.** | docker (Go `encoding/json`) emits `<`, `>`, `&` as `<`, `>`, `&`: `Digest` is `"<none>"` in the raw bytes. | `grep -F '"<none>"'` and any byte-level comparison miss the value, while parsers decode it fine. | "Emit strings without optional escapes: only `\"`, `\\` and control characters are escaped; `<`, `>`, `&` and non-ASCII appear literally." Check: DET raw scan for `\\u00[0-7][0-9a-f]` outside the mandatory control range. Severity: low. |

## 4. Dead checks (cannot run as written, or pass a violating tool): 10

| # | Row | Defect | Evidence | Fix |
|---|---|---|---|---|
| D1 | NAME-15 sample lint | Key regex `(?i)(timeout\|ttl\|duration\|elapsed\|delay\|interval\|expires_in\|retry_after\|pause\|wait\|age\|latency)` is an unanchored substring match. 29 of 794 distinct keys fire, 5 are real (`fetch-timeout`, `fetch-retry-mintimeout`, `fetch-retry-maxtimeout`, `keepDuration`, `min-release-age`), 24 are noise: `message`, `package`, `packages`, `homepage`, `usage`, `Image`, `Images`, `RemoteManagers`, `primaryLanguage`, `diskUsage`, `include-staged`, `user-agent`, `ContainersPaused`. Precision about 17%. | `lint.py` over 41 docs | Match whole segments: `(^\|[_-]\|(?<=[a-z])(?=[A-Z]))(timeout\|ttl\|duration\|elapsed\|delay\|interval\|latency)($\|[_-]\|(?=[A-Z]))`, and `age` only as the whole key or a `_age` suffix. |
| D2 | NAME-12 sample lint | Detects instants only by `^\d{4}-\d{2}-\d{2}T`. Misses `2026-12-07 20:36:22 +0100 CET` (docker ps `CreatedAt`, 3 containers) and `Mon Nov 16 11:00:49 2026` (docker version `BuildTime`). The lint reports 0 instants in docker ps and passes it. | docker_ps.out, docker_version.out | Also scan keys matching `(?i)(created\|updated\|modified\|time\|date\|at)$` and shapes `^\d{4}-\d{2}-\d{2}[ T]\d`, `^[A-Z][a-z]{2} [A-Z][a-z]{2} \d`. |
| D3 | NAME-02 normalisation | "lowercase, strip `_` and `-`" does not strip `.`, so `init.author.email` and `init-author-email` (npm config, 6 pairs) do not collide. | npm_config.out | Strip `.` too. |
| D4 | NAME-24 and NAME-22 regexes | `dist.integrity` is `sha512-<base64 with +/ and ==>`. NAME-24 requires `^[A-Za-z0-9+/]+={0,2}$` and the `sha512-` prefix has a `-`, so the value never matches. NAME-22's `^sha\d+[:=]` does not match `sha512-` either. A real non-conforming digest passes both. | npm_view.out | Strip a leading `sha\d+-` before the base64 test and add `^sha\d+-` to NAME-22's reject list. |
| D5 | NAME-22 bare-hex clause | Only `^[0-9a-fA-F]{64}$` is flagged; the false-positive note excludes 40-hex git SHAs. npm `dist.shasum` is a bare 40-hex sha1 digest and passes. | npm_view.out | Add a key trigger `(^\|_)(sha\d*\|shasum\|hash\|checksum\|integrity)$` so key name decides, not hex length. |
| D6 | SHAPE-04, SHAPE-05, EVO-04, EVO-10, NAME-10 (`no_*`), SHAPE-30 | Cells call for a "CLI description", "surface dump", "help walk" of leaves. None of the 7 outside tools exposes one, so the cell cannot be executed; it fails the tool by construction. | all 7 | Allow a generated surface dump from `--help` text as the fallback, or mark N/A (see U13). |
| D7 | NAME-26 sample scan | Looks for lone surrogate escapes `\ud8xx`. The commonest real outcome of `to_string_lossy` is U+FFFD, which the scan does not look for. ruff emitted `/ub/�.py` and passes the scan. | `ruff check --output-format json ub` | Also flag U+FFFD in any string value. |
| D8 | SHAPE-19 three-run `cmp` | Passes `cargo build --message-format json` when run twice back to back (`fresh: true` both times) and fails it only after a source change, so a probe that does not touch sources certifies a violating tool. | cargo_build_ok/noop/after-touch | Add a step that invalidates the cache (touch an input) between runs, or declare `fresh` volatile (U6). |
| D9 | SHAPE-17 / SEAM-23 `script -qec` probe | Hung for the full 120 s tool timeout on `gh`: gh sends `OSC 11` and `ESC[6n` terminal queries and waits for a reply, and `script` stdin was not a terminal. The cell does not mention `timeout`, `GH_PAGER=cat`, or that stderr is merged into the pty (uv's `Using Python` line appeared as a false stdout difference until `2>/dev/null` was placed inside the `script` command). | gh_repo run | "Run `timeout 30 script -qec '<cmd> 2>/dev/null' /dev/null </dev/null`; treat a timeout as a SEAM-23 finding." |
| D10 | SHAPE-08 behavioural probe | "assert `doc[\"items\"] == []`" crashes with a JSON parse error on `docker ps` with no match (0 bytes), so the probe reports an error instead of the finding. | docker_ps_empty.out | Probe: parse; on empty or non-JSON stdout, emit SHAPE-08/SHAPE-22 finding "empty output". |

## 5. Rules that proved their worth (real defects, concrete scenarios): 8

| # | Rule | Defect | Failure scenario |
|---|---|---|---|
| W1 | NAME-26 | ruff renders a non-UTF-8 file name `\xff.py` as `.../ub/�.py`. | Two files `\xff.py` and `\xfe.py` appear as the same path. An agent applying `fix.edits` by path edits the wrong file or none. |
| W2 | SHAPE-17 | ruff JSON ends without a trailing newline (`...}\n]` then EOF; `[]` is two bytes). | `ruff check --output-format json a >> report.txt; ruff check --output-format json b >> report.txt` yields `[][]`; a bash `while read` loop silently drops the last unterminated line. |
| W3 | SEAM-23 + SHAPE-17 | gh `--json` pretty-prints with colour on a pty and sends terminal queries (`OSC 11`, `ESC[6n`); piped it is compact and clean. | Agent harnesses allocate ptys: `json.loads` on the output fails on the escape bytes, and the unanswered terminal query hung the probe for 120 s. |
| W4 | SHAPE-12 + SHAPE-22 | `docker ps --format json` with no match writes 0 bytes; `docker inspect missing` writes `[]` and exits 1 with the error only on stderr. | `json.loads("")` raises for "no containers"; `docker inspect x \| jq length` prints 0 for a missing object and the pipeline's rc is jq's 0. |
| W5 | SHAPE-30 | `npm ls --json --prefx /path` (typo) exits 0 and prints `{}` with a stderr warning. | The agent reads "project with no dependencies" and proceeds; the typo'd prefix was ignored. |
| W6 | EVO-23 | npm accepts `package-lock.json` `lockfileVersion: 99`: `npm ls --json` rc 0, `npm audit --json` rc 0 with `vulnerabilities: {}`. (cargo and uv refuse correctly.) | An older npm reading a lockfile written by a newer one reports a clean audit it did not perform. |
| W7 | EVO-24 | npm `package.json` with duplicate `version` keys: `npm ls --json` silently prints the last (2.0.0). | A first-wins parser elsewhere in the pipeline reads 1.0.0; two tools disagree about the same package. |
| W8 | SHAPE-29 + NAME-12 + SHAPE-19 | `npm ls` with problems returns the dependency tree and a top-level `error` in one document at rc 1 (consumer that tests `has("error")` discards the tree). docker `CreatedAt` is local time with a zone abbreviation: `2026-12-07 20:36:22 +0100 CET` becomes `2026-12-08 04:36:22 +0900 JST` under `TZ=Asia/Tokyo`. | A CI runner in UTC and a laptop in CET sort the same containers differently, and `datetime.fromisoformat` rejects both strings. |

## Full per-rule table

Tool columns in order: C P U N R G D. `·` is NOT APPLICABLE.

| Rule | Subject | C P U N R G D | Evidence (command and observed output) |
|---|---|---|---|
| JDOC-NAME-01 | snake_case keys, ledger for borrowed | V P P V V V V | cargo build `$message_type`; npm view 29 of 76 distinct keys fail (27 are version-number map keys; real: `dist-tags`, `_id`, `devDependencies`); ruff config dotted/kebab keys; gh 8 of 13 camelCase; docker version 20 of 20 and info 93 of 96 PascalCase. pip/uv/ruff-check clean. |
| JDOC-NAME-02 | registry+ledger; never two spellings of one key | P P P V P P P | npm `config list --json` emits `init-author-email` and `init.author.email` side by side (registry half N/A: no tool has one). pip inspect has `hash` and `hashes` (different key names, see class C4). |
| JDOC-NAME-03 | enum/const values snake grammar | V · · V V V P | cargo `reason`: `compiler-artifact`, `build-finished`; npm `code`: `E404`, `ELSPROBLEMS`; ruff `code`: `F401`; gh `MERGEABLE`, `CHANGES_REQUESTED`, `CheckRun` (upstream codes, ledger-eligible); docker `bridge`, `local`, `none` pass. |
| JDOC-NAME-04 | serde rename_all on Serialize enums | · · · · · · · | source not read (static source parse) |
| JDOC-NAME-05 | migrate-or-declare test | · · · · · · · | no family; judge row |
| JDOC-NAME-06 | `type` discriminator on unions and JSONL records | V · · · V V V | cargo tag is `reason`; ruff `json-lines` records untagged; gh `statusCheckRollup` arms tagged `__typename`; docker NDJSON untagged. |
| JDOC-NAME-07 | discriminator first key | P · · · · P · | cargo `reason` first (but wrong name). gh `__typename` first only because keys are sorted. |
| JDOC-NAME-08 | array keys plural nouns | V V · V P V V | cargo `kind: ["bin"]`, `text`; pip inspect `classifier`, `project_url`, `license_file`; npm config `noproxy`; gh `statusCheckRollup`; docker info `Plugins.Log/Network/Volume`. ruff `edits`, `spans` pass. |
| JDOC-NAME-09 | map vs record vs named list (judge) | P P · ? · · V | npm `ls` `dependencies` is a map keyed `@types/node` (data-chosen and path-like: rule text gives both answers, see U2). docker `Labels` is a map flattened into one comma-joined string (class C3). |
| JDOC-NAME-10 | bare-predicate booleans | P P · P · V P | gh `isDraft`, `isPrivate` carry `is`. docker names pass but values are strings (class C2). |
| JDOC-NAME-11 | third-state test (judge) | · · · · · · · | no boolean with a hidden third state observed |
| JDOC-NAME-12 | RFC 3339 UTC, `Z`, whole seconds | · · · P · P V | docker info `SystemTime` `2026-12-11T11:06:42.574529979+01:00`; docker ps `CreatedAt` `2026-12-07 20:36:22 +0100 CET`; docker version Client `BuildTime` `Mon Nov 16 11:00:49 2026` vs Server `2026-11-16T11:01:38.000000000+00:00`. gh `2019-10-03T15:24:53Z` and npm `time` `2018-04-09T01:10:45.796Z` pass. |
| JDOC-NAME-13 | `_at` / `_date` suffixes | · · · V · V V | npm bare `time`; gh `createdAt`, `pushedAt`; docker `CreatedAt`, `BuildTime`, `SystemTime`. |
| JDOC-NAME-14 | one Timestamp type | · · · · · · · | source/schema not available |
| JDOC-NAME-15 | durations: integer, `_ms`/`_seconds`/`_days` | · · · V · · · | npm config `fetch-timeout: 300000`, `fetch-retry-mintimeout: 10000` unitless (key mirrors flag; conflict with SEAM-27, see U12). |
| JDOC-NAME-16 | unit suffix on quantities | P · · V P V V | npm view `unpackedSize`, `fileCount`; gh `diskUsage` (KB, unstated); docker info `MemTotal`, `NCPU`. |
| JDOC-NAME-17 | no number beyond 2^53-1 | P P P P P P P | raw-token scan of 41 linted docs: 0 hits; largest `MemTotal` 67348230144. |
| JDOC-NAME-18 | schema `maximum` on wide integers | · · · · · · · | no published schemas |
| JDOC-NAME-19 | identifier test (judge) | · · · · · P P | gh `number` looked up not computed; `id` opaque string; docker `ID` string. |
| JDOC-NAME-20 | no NaN/Infinity | P P P P P P P | `parse_constant=raise` strict parse of every doc succeeded |
| JDOC-NAME-21 | no fractional/exponent numbers | P P P P P P P | 0 float tokens in all captured docs |
| JDOC-NAME-22 | digest grammar `sha256:<64 hex>` | · V · V · · V | pip inspect `direct_url.archive_info.hash` `sha256=f3b6...` plus `hashes.sha256` bare hex; npm `dist.shasum` bare sha1 hex (not caught, see D5) and `dist.integrity` `sha512-<base64>` (not caught, see D4); docker images `Digest` `<none>` (escaped `\u003cnone\u003e`). |
| JDOC-NAME-23 | shared `$defs` for references | · · · · · · · | no schemas; cross-document drift seen instead (class C2: docker `Containers` int in `info`, string in `images`) |
| JDOC-NAME-24 | binary as base64url `_b64` | · · · V · · · | npm `dist.integrity` standard-alphabet padded base64 (`...==`) under a non-`_b64` key; check regex does not match (D4). |
| JDOC-NAME-25 | declare path class machine-local/portable | ? ? · ? ? · ? | abs paths: cargo metadata 10, npm config 16, docker ps 24, ruff `filename`; no schema to declare in (U8). |
| JDOC-NAME-26 | non-UTF-8 path: typed error, no lossy | · · · · V · · | fixture file named `\xff.py`: `ruff check --output-format json ub` exits 1 and prints `.../ub/�.py` (U+FFFD). Two files `\xff.py` and `\xfe.py` would collide. |
| JDOC-SHAPE-01 | object root, first key `schema_version`, no dup keys | V V V V V V V | cargo metadata first key `packages`, `version: 1` last; pip list/uv/ruff/gh are bare arrays; pip inspect `version: "1"` (string); docker no marker; npm `ls` `{}`, `view ... version` bare string `"1.3.0"`. No duplicate keys in any doc. |
| JDOC-SHAPE-02 | list collection named `items` | · V V V V V V | pip/uv/ruff/gh bare arrays; npm `dependencies` map; docker NDJSON |
| JDOC-SHAPE-03 | `command` only on errors/records | P P P P P P P | no report root has `command` |
| JDOC-SHAPE-04 | output mode in machine-readable help | V V V V V V V | none of the 7 publishes a machine-readable CLI description (only `--help` text) |
| JDOC-SHAPE-05 | presence policy declared once | V V V V V V V | no declaration; npm mixes policies (`ls` omits, `config list` nulls 41 keys) |
| JDOC-SHAPE-06 | omit tool: no nulls | V P P V V V V | cargo `license: null` (14 nulls in metadata); ruff `cell: null`, `fix: null` (12 nulls in syntax-error doc); gh `mergedAt: null`, `milestone: null`; docker info `Warnings: null`, `RemoteManagers: null`; npm config 41 nulls. |
| JDOC-SHAPE-07 | null tool: emit every key | P · · V P P P | cargo/ruff/gh/docker consistently emit declared keys with null. npm `ls` omits (V). |
| JDOC-SHAPE-08 | empty collection `[]`, never null/omitted | P P P V P P V | npm `ls` empty project: no `dependencies` key; no project dir: `{}`. docker `ps` with no match: 0 bytes. docker info `RemoteManagers: null`. |
| JDOC-SHAPE-09 | booleans true/false, counts numbers | P P · P · P V | docker `IPv4: "true"`, `Internal: "false"`, `Experimental: "false"` strings; `Containers: "0"` string (rule wording ambiguous, U3). |
| JDOC-SHAPE-10 | no `""`/0/-1/"none" stand-ins | P · · V P V V | npm config 11 empty strings (`init-author-email: ""`), `allow-scripts: [""]`; gh `licenseInfo.nickname: ""`; docker `HealthStatus: "none"`, `SharedSize: "N/A"`, `Labels: ""`. ruff `edits[].content: ""` is a real empty replacement (pass, see U13). |
| JDOC-SHAPE-11 | presence flip is breaking | · · · · · · · | needs two versions of one tool |
| JDOC-SHAPE-12 | empty query = exit 0 + `items: []`; absent name = non-zero not_found doc | V V V V V V V | empty half passes for pip/uv/gh/ruff (`[]` rc 0); absent half fails everywhere: `pip show` rc 1 text; `gh repo view cli/nonexistent-zz` rc 1 stderr only; `docker inspect zzqqnone` stdout `[]` rc 1; `ruff check nonexist.py` rc 1 with finding `E902`; `npm view` rc 1 JSON `E404` (kind not `not_found`). |
| JDOC-SHAPE-13 | partial results carry `warnings` | · · · V · · V | npm `ls` `problems` only when present; docker info `Warnings: null`. |
| JDOC-SHAPE-14 | `total` only when exact | · · · · · · · | no `total` anywhere |
| JDOC-SHAPE-15 | `next_cursor` absent on last page | · · · · · · · | no cursor in captured commands |
| JDOC-SHAPE-16 | `--dry-run` adds root `dry_run` | · V · V · · · | `pip install --dry-run --report -` keys `version,pip_version,install,environment`; `npm install --dry-run --json` has `add,added,audited,...`: no `dry_run` in either. |
| JDOC-SHAPE-17 | 2-space, UTF-8, one trailing `\n`, same bytes on pty and pipe | V V V P V V V | compact single-line: cargo, pip, uv, gh (piped), docker. ruff: output ends `]` / `}` with no trailing newline (`xxd` tail `7d0a5d`, `5b5d`). gh on a pty: pretty + colour + terminal queries (380 B vs 145 B). npm passes. |
| JDOC-SHAPE-18 | fixed keys in declaration order, sort maps | P P P P ? ? ? | ruff/gh/docker emit alphabetical keys (waiver conflict, U5). |
| JDOC-SHAPE-19 | read-only command: 3 identical runs | ? P P P P P V | docker ps `CreatedAt` changes with `TZ=Asia/Tokyo` (`+0100 CET` to `+0900 JST`); docker info `SystemTime` volatile; cargo build `fresh` flips false/true after `touch` (build is not read-only, U6). |
| JDOC-SHAPE-20 | no abs paths/pids/wall-clock | V V P V V P V | cargo `manifest_path`, `src_path`, `id`; ruff `filename` always absolute even for relative args; pip inspect `file:///build/...`; npm `--long` `path`; docker ps Labels hold compose `working_dir` of other projects. Conflicts with SEAM-17 (U14). |
| JDOC-SHAPE-21 | JSONL only when unbounded/long/streamy | P · · · P · V | cargo build stream P; ruff `json-lines` optional P; docker `ps`/`images`/`network ls` NDJSON for bounded small lists V. |
| JDOC-SHAPE-22 | stream: compact, `type`, first `schema_version`, last `end` | V · · · V · V | cargo build last record `{"reason":"build-finished","success":true}` (end by another name), no marker; ruff jsonl no end; docker ps no end, empty = 0 bytes. |
| JDOC-SHAPE-23 | check-script output shape | · · · · V · · | ruff: bare array, `filename` not `path`, `location.row`, `code` not `rule`, `severity: error` not must/should, absolute path, no `skipped`. |
| JDOC-SHAPE-24 | findings sorted by (path,line,rule,message) | · · · · V · · | ruff bad.py: `I001` (col 1) before `F401` (col 8): sorted by location, rule order inverted vs the literal key. Clean run `[]` rc 0 passes. |
| JDOC-SHAPE-25 | error doc `{schema_version,command,exit_code,error{kind,...}}` | V V V V V V V | text stderr: cargo rc 101/1, pip rc 1/2, uv rc 2, ruff rc 2, gh rc 1, docker rc 1/125. JSON but off-shape: npm `{error:{code,summary,detail}}`; `gh api` `{message,documentation_url,status}`. |
| JDOC-SHAPE-26 | `error.kind` snake closed; `detail` slug | · · · V · V · | npm `code: ELSPROBLEMS`, `detail` prose with `\n`; gh api `message` prose. |
| JDOC-SHAPE-27 | `error.retryable` boolean always | · · · V · V · | absent in both JSON error shapes |
| JDOC-SHAPE-28 | no null in error docs | · · · P · P · | npm and gh api errors carry no null |
| JDOC-SHAPE-29 | one doc on non-zero exit, report XOR error | P · · V P P V | `npm ls` with a missing dep: rc 1, one doc holding the dependency tree AND `error{code: ELSPROBLEMS}`; docker inspect missing: stdout `[]` with error text only on stderr. |
| JDOC-SHAPE-30 | parse error = family error doc, exit 64 | V V V V V V V | `--zz` exit codes: cargo 1, pip 2, uv 2, ruff 2, gh 1, docker 125, npm 0 (`npm ls --json --zz` prints `{}` rc 0 with a stderr warning). |
| JDOC-SHAPE-31 | `context` keys only grow | · · · · · · · | needs baselines |
| JDOC-SHAPE-32 | HTTP surface problem+json | · · · · · · · | no HTTP surface (gh api relays GitHub bodies verbatim) |
| JDOC-EVO-01 | `schema_version` integer first key | V V V V V V V | cargo `version: 1` last; pip inspect/report `version: "1"` string first; npm `version` is the package version |
| JDOC-EVO-02 | marker pinned `const` in schema | · · · · · · · | no schema |
| JDOC-EVO-03 | marker is shape version, not tool release | P P · · · · · | cargo `1`, pip `"1"` are shape versions; `ruff version` JSON is a tool version but not used as marker |
| JDOC-EVO-04 | `contract` map in `version --format json` | V V V V V V V | `docker version --format json` and `ruff version --output-format json` have no `contract`; cargo/pip/uv/npm/gh have no JSON version command |
| JDOC-EVO-05 | bump only on BREAKING finding | · · · · · · · | needs baseline |
| JDOC-EVO-06 | semantic change = BREAKING | · · · · · · · | needs baseline |
| JDOC-EVO-07 | class B/A bump rules | · · · · · · · | needs baseline |
| JDOC-EVO-08 | deprecate by keeping `deprecated: true` | · · · · · · · | needs baseline (see class C4: pip `hash` kept beside `hashes` unmarked) |
| JDOC-EVO-09 | new roots start at 1 | P P · · · · · | cargo 1, pip "1" |
| JDOC-EVO-10 | unversioned-tool exemption conditions | · · · · · · · | doctrine docs not in the binary (U14) |
| JDOC-EVO-11 | pin flag `--format-version <N>` | V · · · · · · | cargo uses the exact name; `--format-version 2` rc 1 and lists `[possible values: 1]` (name passes, exit code is 1 not usage), but ships the flag with one shape, which the rule says not to do (CONSIDER). |
| JDOC-EVO-12 | stability doc states JSON+exit codes are contract | · · · · · · · | docs not read |
| JDOC-EVO-13 | consumer reads `schema_version` first | · · · · · · · | none of these tools consumes its own JSON |
| JDOC-EVO-14 | class C/D readers ignore unknown members | P · · P · · · | cargo `Cargo.lock` with `zz_future`, `zzz` loads; npm `package.json` with `zz_future` loads |
| JDOC-EVO-15 | no `additionalProperties:false` in output schemas | · · · · · · · | no schema |
| JDOC-EVO-16 | enum additions need open-enum declaration | · · · · · · · | needs baseline |
| JDOC-EVO-17 | unknown enum value decodes to unknown arm | · · · · · · · | consumer side |
| JDOC-EVO-18 | human-supplied enums closed, list valid values | P P P V P P V | pass: cargo `--message-format zz`, pip `--format zz`, uv, ruff `--output-format jsonx` (even suggests `json`), gh `--json zz` lists fields. npm `--install-strategy zz` warns and exits 0; docker `version --format badfmt` prints `badfmt` rc 0. |
| JDOC-EVO-19 | classify every document read A/A'/B/C/D | · · · · · · · | no tool publishes classes (docs) |
| JDOC-EVO-20 | class A: unknown member = data-error exit naming key/file/line | · · · · P · · | `ruff.toml` `selectt`: rc 2, names key, file, `line 2, column 1`; exit 2 not 78 (family code). |
| JDOC-EVO-21 | class A error names nearest key | · · · · V · · | ruff `selectt` (distance 1 from `select`): lists all valid keys, no `did you mean`. |
| JDOC-EVO-22 | class A': ignore unknown, warn once, strict lint | P · V V · · · | cargo check warns `unused manifest key: package.nmae` (strict-lint half not checked); `cargo metadata` stays silent; npm silent; uv lock silent on `[project] zz_future`. |
| JDOC-EVO-23 | class B: refuse newer marker, name tool+version | P · P V · · · | cargo: `lock file version 99 was found, but this version of Cargo does not understand this lock file`; uv: `unsupported schema version (v99, but only v1 is supported)`. npm: `package-lock.json` `lockfileVersion: 99` accepted, `npm ls` rc 0, `npm audit --json` rc 0 with `vulnerabilities: {}`. |
| JDOC-EVO-24 | reject duplicate keys in authored JSON | P · · V P · · | npm `package.json` `{"version":"1.0.0","version":"2.0.0"}`: `npm ls --json` silently prints 2.0.0. TOML dup keys rejected by cargo and ruff. |
| SEAM-01..19 | env/flag/config layering, names, merge, `config why`, `--no-config` | · · · · · · · | NOT APPLICABLE to document emission (rows 15 and 17 below are the output-facing ones) |
| SEAM-15 | redact secrets in config dumps | · · · · · · · | `npm config list --json --//registry.example.com/:_authToken=SECRETCANARY123`: canary not echoed (0 hits); redaction vs omission not distinguishable |
| SEAM-17 | emit only absolute paths in JSON | P · · P P · P | cargo, npm, ruff, docker emit absolute paths (pass here, fail JDOC-SHAPE-20 on the same fields) |
| SEAM-20 | `--format <plain|json>` + `--json` alias, contradiction exit 64 | V V V V V V V | cargo two flags (`--format-version`, `--message-format`); `--message-format json --message-format human` rc 101; pip last wins; uv/ruff reject repeats rc 2; docker last wins; npm `--json=false` last wins; none has `--json` alias plus `--format` |
| SEAM-21 | human value named `plain` | V V V · V · V | cargo `human`, pip/uv `columns`, ruff `concise`/`full`, docker `table`; npm and gh have no `--format` |
| SEAM-22 | `-o/--output` = path; `--json` no-value switch | · ? · P · V · | pip `-o` = `--outdated` flag; npm `--json` is a no-value switch; gh `--json <fields>` takes a value |
| SEAM-23 | same bytes pty vs pipe, no ESC | P P P P P V P | gh on a pty: ESC colour codes plus OSC-11 and DSR terminal queries; a bare `script -qec` probe hung 120 s until `GH_PAGER=cat` and `timeout` were added |
| SEAM-24 | no embedded query/template flag | P P P P P V V | gh `--jq`, `--template`; docker `--format` Go template (`docker ps --format '{{.Names}}'`) |
| SEAM-25 | document flags take PATH, `-` stdin, no `@file` | · · · · · V · | `gh api -F key=@<path>`; `--input -` passes |
| SEAM-26 | hash exactly the bytes read | · · · · · · · | no embed/hash flag exercised |
| SEAM-27 | same spelling across config, output, input | · · · V P · · | npm `init-author-email` (flag-style) vs `init.author.email`; ruff `config` output keys equal `pyproject` keys |
| SEAM-28 | CI channel as machine output | · · · · · · · | not exercised |
| JSCH-01 | `$schema` 2020-12 | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-02 | `$id` pattern | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-03 | breaking = new `v<N+1>.json` | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-04 | publish every kind at `$id` | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-05 | generate schema from types | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-06 | byte-equal golden per kind | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-07 | valid/invalid fixtures | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-08 | closure by document class | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-09 | `unevaluatedProperties` in compositions | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-10 | no null in TOML/YAML schemas | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-11 | 2020-12 `format` + pattern | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-12 | `x-<owner>-` keywords | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-13 | `#:schema` TOML binding | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-14 | title/description coverage | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-15 | descriptions about user contract | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-16 | optional-property descriptions | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-17 | `examples` | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-18 | LLM-portable profile | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-19 | strict-tool budgets | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-20 | `outputSchema` for MCP tools | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |
| JSCH-21 | constraints in keywords | · · · · · · · | NOT APPLICABLE: none of the 7 tools publishes a JSON Schema for its output |

## Not checked

Source-parse rows (NAME-04, 14, 18, 23; EVO-13, 17), baseline rows (SHAPE-11, 31; EVO-05 to 08, 16) and doc-reading rows (EVO-12, 19) cannot run against installed binaries and are marked n/a. gh, docker and npm were queried live; their output reflects 2026-12-11. SEAM-01 to 19 (env, config layering) are outside the output-selection scope and are collapsed into one row.
