---
title: "Second held-out test of the JSON document rulesets: convergence round on fresh emitters"
agent: "clijson wave 2, held-out round 2 (json-documents-2)"
model: claude-sonnet-5-5
date: 2026-12-11
tools:
  docker: "29.10.0 (build fdd4b8e), local daemon; subcommands system df, volume, stats, image ls, compose ls, network inspect, events, context inspect"
  ripgrep: "14.1.1 (rev 61d7353012), --json"
  bandit: "1.9.4, -f json"
  mypy: "2.4.1, --output json"
  pytest: "9.2.0 with pytest-json-report 1.5.0"
  pipdeptree: "4.2.19, --json and --json-tree"
  pip-audit: "2.10.1, -f json"
  npm: "11.20.0 (node v26.13.1); outdated, search, pack, explain, query, fund, ping, sbom, ls PKG, pkg get, config get, view"
  uv: "0.13.9; python list, self version, tool list, version"
  ruff: "0.17.5; check --statistics, --fix --diff, format --check, analyze graph, rule, linter, config"
  cargo: "1.100.1; locate-project, verify-project, clippy, check --message-format variants, test --message-format json"
  cargo-nextest: "0.9.152, list --message-format json"
  cargo-deny: "0.20.2, list and check with --format json"
  gh: "2.105.0 (2026-11-17), authenticated; release, search, run, label, repo, api (plain, --paginate, graphql), auth status"
  jq: "1.7 (installed; consumer only, emits no document of its own, so no row applies)"
  python: "3.14.7 venv under the scratchpad for the five Python emitters"
method: "Captured about 160 invocations (515 files incl. stderr and rc) from 12 emitter groups in /tmp/claude-1000/s/645331188365/scratchpad/heldout2/cap: success, empty and error case per tool, plus flag-on/flag-off pairs. Rows applied literally from the revised JDOC-NAME, JDOC-SHAPE, JDOC-EVO and the SEAM output rows. DET rows ran as a strict loader (duplicate keys, NaN hook) plus key, instant, digest, float, string-boolean and string-number scans (lint.py), a per-key type table, a per-array key-set table, a pty versus pipe cmp through script(1), two-run compares, and 0/1/N and flag-on/flag-off fixtures. JUDGE rows read by the named heuristic. Source-parse, schema, baseline and ledger rows are not applicable to installed binaries. Read-only except throwaway fixtures under the scratchpad. Under G1 every foreign hit is an INFO line in the family gate; the cells below record the literal verdict so the rulesets can be measured."
---

# Second held-out test: JDOC-NAME, JDOC-SHAPE, JDOC-EVO and the SEAM output rows on 12 fresh emitter groups

Scope: the revised rulesets, read in full, plus `## Convergence` of `clijson-conflicts.md`. Prior round: `json-documents.md` (cargo metadata and build, pip, uv pip list, npm ls and view, ruff check and rule, gh repo and issue and pr, docker ps and info and version and images). This round uses emitters or subcommands that round did not capture. Evidence: `/tmp/claude-1000/s/645331188365/scratchpad/heldout2/cap/*.out|err|rc|json`, lint script `lint.py`, table generator `table.py`, pty probe `tty.sh`.

## Counts (answer first)

| # | Question | Count |
|---|---|---|
| 1 | New failure classes | **2** (both low severity: one is a single instance) |
| 2 | New MUST candidates | **0** |
| 3 | False positives among MUST rules | **3** (2 with no exception clause today) |
| 4 | Unclear rules and dead checks | **11** (7 dead or misfiring checks, 4 unclear texts), each with replacement text |

Verdict on convergence: **close, not yet at the stop condition.** No new MUST and no change of a Convergence-table class. Two low-severity classes and two MUST rows without an exception clause (NAME-06 for binary-safe unions, SHAPE-12 for the grep exit contract) remain. The class this round was told to hammer (shape varies with data or flags) found 14 more instances (section 1, second table) and every one falls under class 17, 19 or an existing row (section 1 lists them so they are not re-counted). Verdict tally over 64 row lines and 12 tool columns (768 cells): PASS 148, VIOLATES 207, UNCLEAR 3, NOT APPLICABLE 410. MUST rows only (17 rows, 204 cells): PASS 86, VIOLATES 88, UNCLEAR 3, NOT APPLICABLE 39.

## Commands behind the evidence

Fixtures: `fx/py/bad.py` (unused import, bad types, `eval`, `shell=True`), `fx/py/good.py`, `fx/tests/test_a.py` (one pass, one fail), `fx/js/package.json` (left-pad 1.0.0), `fx/rs` (crate with a warning and one failing test). Each row is success / empty / error.

| Tool | Success | Empty | Error |
|---|---|---|---|
| bandit | `bandit -f json bad.py` rc 1, 4 results | `good.py`: `results: []`, rc 0 | `nonexist.py`: rc 0, `errors[0].reason`, metrics holds only `_totals` |
| mypy | `mypy --output json bad.py` rc 1, one JSON Lines record | `good.py`: stdout is one `\n`, rc 0 | `nonexist.py`: rc 2, stdout is the text `Found 1 error in 1 file ...` |
| pytest-json-report | `--json-report --json-report-file=PATH` on a pass-and-fail file | empty directory (rc 5, summary `{total:0,collected:0}`); `--collect-only` (summary `{total:0,collected:3}`) | missing file: rc 4, doc without `collectors` |
| pipdeptree | `--json`, `--json-tree` | `-p zzznone`: 0 bytes, rc 0 | none |
| pip-audit | `-f json -l` (108 deps, 6 vulns, rc 1) | `-s osv` unknown package: `vulns: []` | `-r` missing file: rc 1, 0 bytes; unpinned requirement: rc 1, 0 bytes; unknown package under PyPI: entry `{name, skip_reason}` |
| ripgrep | `rg --json hello a.txt c.txt b.bin n.bin` | `zzznomatch`: summary record only, rc 1 | missing file: rc 2, summary on stdout, error on stderr only; bad regex: rc 2, 0 bytes stdout; `--json --files`, `--json -c`: plain text |
| docker | `system df --format json` (4 records), `system df -v --format json` (1 object), `volume ls`, `stats --no-stream`, `image ls`, `network inspect`, `events`, `compose ls` | `volume ls --filter name=zz`: 0 bytes; `image ls zz`: 0 bytes; `plugin ls`: 0 bytes | `volume inspect zz`, `image inspect x:zz`: `[]`, rc 1, error on stderr; `stats zz`: 0 bytes, rc 1; `ps -q --format json`: bare ids plus a stderr warning |
| npm | `outdated`, `search`, `pack --dry-run`, `explain`, `query`, `ping`, `sbom`, `ls left-pad`, `pkg get`, `view dist` | `outdated` in an empty dir: `{}`; `search zz`: `[]`; `query '#zz'`: `[]`; `fund` | `explain zz` (error doc without `code`), `whoami` (error doc with `code`), `view left-pad@999`, `ls zz` (rc 1, no error key), `config get registry --json` (plain text) |
| uv | `python list --output-format json`, `--only-installed`, `self version --output-format json` | `python list zzzz`: `[]` | `uv version --output-format json` outside a project rc 2 text; `python find --json` rc 2 text; `tool list --output-format` rc 2 text |
| ruff | `check --output-format json`, `--statistics`, `format --check --output-format json`, `analyze graph`, `rule --all`, `rule F401`, `linter` | clean file with `--statistics`: 0 bytes; `analyze graph` on an empty tree: 0 bytes | `--fix --diff --output-format json`: plain diff; `rule ZZ999` rc 2 text; `config nonexist` rc 2 text |
| cargo | `locate-project`, `verify-project`, `clippy`/`check`/`test --no-run --message-format json`, `nextest list --message-format json`, `deny list --format json` | `nextest list -E 'test(zzzz)'`: full document | `locate-project --manifest-path /nonexistent`: rc 101 text; `verify-project` bad path: rc 1 `{"invalid":...}`; `deny --format json check`: rc 4, stdout empty, JSON on stderr |
| gh | `release list --json`, `release view --json`, `search repos --json`, `run list --json`, `label list`, `repo list`, `issue view`, `api rate_limit`, `api graphql`, `auth status --json hosts` | `search repos zz --json`: `[]`; `api .../issues/1/labels`: `[]` | `release view zzqq --json`: rc 1, 0 bytes; `api repos/cli/zz`: `{message,documentation_url,status:"404"}`; graphql `{errors:[...]}` |

Pty versus pipe (SEAM-23, `script -qec` against a redirect): ruff, bandit, mypy, pipdeptree, `docker system df`, npm outdated and search, cargo verify-project, pip-audit and rg are byte-equal apart from volatile fields; `gh --json` on a pty adds 8 ESC colour sequences and a 2-space indent (pipe: 48 bytes, pty: 211 bytes).

## 1. New failure classes (no row catches them): 2

| # | Mechanism | Instances | Failure scenario | Proposed row |
|---|---|---|---|---|
| N1 | **In-band meta member inside a data-keyed map.** A summary or sentinel key shares an object with entries whose keys the data chooses. | bandit `metrics`: keys are the scanned file names plus the fixed key `_totals` (`{"./bad.py": {...}, "_totals": {...}}`). With no file scanned, the map holds only `_totals`. | A file named `_totals` overwrites or is overwritten by the aggregate. A consumer that iterates `metrics` as "one entry per file" counts the aggregate as a file, and `jq '.metrics | length'` is off by one. NAME-09 only chooses map or array by key characters (`/`, `.`), so a map with safe keys and an in-band aggregate passes it. | JDOC-NAME-33 (SHOULD, JUDGE): "Keep a data-keyed map free of fixed members. Put an aggregate or metadata in a sibling key, never inside the map." Check: for each map pointer in the registry, assert every key matches the data domain; candidate heuristic: a key starting `_` or equal to `total`, `totals`, `summary` inside an object whose other keys contain `/` or `.`. |
| N2 | **Presentation formatting stored in a machine field.** A display formatter (`units.HumanSize`, percent, relative time, `a / b` pair) writes the value. | docker: `Size "12.8MB"`, `UniqueSize "11.92kB"`, `Reclaimable "7.393GB (57%)"`, `CPUPerc "0.00%"`, `MemUsage "26.43MiB / 62.72GiB"`, `NetIO "102MB / 25.2MB"`, `CreatedSince "37 minutes ago"`, `RunningFor`, `LastUsedSince` (9 keys, 4 commands); ripgrep `elapsed.human "0.000015s"` beside numeric `nanos`. | `Size` sorts wrong as a string, `"12.8MB"` loses precision (a 12.84 MB image rounds), and a relative-time string changes between two runs with no input change, so no byte compare is stable. `CreatedSince` is the only machine-readable age and it has no unit key. NAME-15 forbids `"30s"` only under keys on its word list (`since`, `ago`, `running_for` are not there); NAME-16 types only integer and number properties, so a string quantity escapes; NAME-31 matches `^\d+$` under count-named keys, and `"12.8MB"` is neither; NAME-12 shape trigger needs a date. | JDOC-NAME-33 or a new NAME-34 (SHOULD, DET): "Emit a quantity, ratio, percentage or age as a number under a unit-suffixed key (`_bytes`, `_percent`, `_ms`). Never emit `12.8MB`, `37 minutes ago`, `0.00%` or `a / b` in a document. A human column belongs to the plain output." Check: a string value matching `^\d+(\.\d+)?\s?(B\|[kKMGT]i?B\|%)$`, `\bago$` or `^\S+ / \S+$` under any key. |

Instances found this round that are **not** new (listed so they are not re-counted):

| Instance | Class and catching row |
|---|---|
| `docker system df --format json` is 4 JSON Lines records, `-v` is one object with 4 array keys | 17; SHAPE-01, ARGS-CMD-14 |
| `ruff check --statistics`: element schema changes (findings to `{code,name,count,fixable,fixable_count}`) and a clean run is 0 bytes instead of `[]` | 17, 3; SHAPE-08, CMD-14 |
| `pipdeptree --json` vs `--json-tree`: same array root, elements are `{package,dependencies[]}` against `{key,package_name,...,dependencies}` | 17; CMD-14 ("record type") |
| `pip-audit` dependency element is `{name,version,vulns}` or `{name,skip_reason}`; `vulns[]` loses `description` under `--desc off` | 17; NAME-06, SHAPE-08, CMD-14 |
| `pytest-json-report` `summary` omits `passed` and `failed` at 0; `collectors` absent on a collection error; `total` is 0 under `--collect-only` | 4; SHAPE-09 (omitted zero) |
| `npm ls left-pad` has `dependencies`, `npm ls zzqq` drops the key and exits 1 with no error | 17, 11; SHAPE-01, SHAPE-12 |
| `cargo verify-project`: `{"success":"true"}` against `{"invalid":"..."}` (key picks the arm, boolean as string) | 17, 18; SHAPE-01, NAME-06, NAME-31 |
| `gh api --paginate`: an array endpoint is one merged array, an object endpoint (`search/repositories`, 2 pages) is two concatenated documents `}{` and fails `json.loads` (1 page parses) | 17; SHAPE-01 0/1/N through the strict loader |
| `--json` silently ignored when another flag wins: `rg --json --files` and `--json -c` print text rc 0, `ruff --output-format json --fix --diff` prints a diff, `docker ps -q --format json` prints ids with a stderr warning, `npm config get registry --json` prints text, `cargo deny --format json check` leaves stdout empty and sends JSON to stderr | 17 and 19 plus UX-AGENT-03; ARGS-CMD-14's differential catches it, but the wording only names "a removed key" (unclear 1) |
| `pip-audit` `aliases` and docker `Networks` change order between two identical runs | 8; SHAPE-18, SHAPE-19 |
| `rg --json` summary record is code-point sorted (`data` before `type`), begin, match and end are `type` first | 8; SHAPE-18 (unclear 8) |
| rg `lines` is `{"text":...}` or `{"bytes":<base64>}` by data; ruff `status` is `{"Stable":{...}}` or `{"Preview":{...}}` | 18, 1; NAME-06 (FP 1) |
| docker `Digest` is `""` in `system df -v` and `<none>` in `image ls`; `SharedSize` is `N/A` or `12.76MB` | 18; NAME-31, SHAPE-10 |
| docker `<none>` escapes, gh pty colour bytes | 3, 13; SHAPE-17, SEAM-23 |
| `--json-report-file=-` writes a file named `-` | existing `-` convention (SEAM-22, SEAM-25 family) |

## 2. New MUST candidates: none

Every severity-bearing gap above has an owner row at SHOULD or lower, and no failure scenario here produced silent wrong data that a MUST row did not already name. N2 would take the presentation case to SHOULD; none of its instances breaks a reader silently the way a boolean string does (NAME-31 already is MUST for that).

## 3. False positives among MUST rules (respected tools violating on purpose): 3

| # | Row | Tool and defensible reason | Exception clause today? | Proposed text |
|---|---|---|---|---|
| FP1 | JDOC-NAME-06 (MUST: tag every union with `type`) | ripgrep encodes any string that may be non-UTF-8 as `{"text": s}` or `{"bytes": <base64>}`. The documented purpose is a lossless round trip of arbitrary file bytes, which a JSON string cannot carry. The key name is the discriminator, as in JSON-RPC `result` or `error`. | None. NAME-26 asks for a typed error instead, which loses the match. | Append to NAME-06: "Exempt: a binary-safe string slot encoded as exactly `{text}` or `{bytes}` (RFC 4648 base64, standard alphabet), declared once in `vocabulary.toml [json.binary_slots]`. The exemption covers no other union." |
| FP2 | JDOC-SHAPE-12 (MUST: a filter or glob with no matches exits 0 with `items: []`) | ripgrep exits 1 when nothing matches. The grep exit contract (0 match, 1 no match, 2 error) is an operator convention since POSIX grep, and rg still prints a complete summary record. | None. | Append to SHAPE-12: "Exempt: a tool whose documented exit contract carries the match bit (grep family: 1 means no match, 2 means error), provided exit 1 never comes with an error document and stdout still holds the complete empty result." |
| FP3 | JDOC-NAME-22 (MUST: digests are `sha256:<hex>`) | npm `integrity` is `sha512-<base64>` (W3C Subresource Integrity, the lockfile and registry format) and `shasum` is a bare 40-hex SHA-1 (registry protocol field). Both are protocol fields that npm cannot change. | Only via a whole-document mirror line, which `npm pack --json` and `npm view --json` do not get (they are tool-authored projections of the registry document). | Extend the G1 mirror sentence: "A field whose grammar a published protocol fixes (SRI `integrity`, registry `shasum`) is exempt by a ledger entry naming the spec, never by key." |

Not counted as false positives: gh camelCase, SARIF and nextest kebab keys (G1 mirror lines cover them); docker `+01:00` offsets (Go object model mirror); foreign selectors for SEAM-20 (INFO under G1).

## 4. Unclear rules and dead checks: 11

Dead or misfiring checks (7), then unclear texts (4). Every replacement is exact text for the cell.

| # | Row and cell | Defect with evidence | Replacement text |
|---|---|---|---|
| D1 | NAME-31, probe 1 row 31 | The type table needs two types to fire. docker `stats` `PIDs: "18"`, `system df` `Active: "15"`, `TotalCount: "32"`, `Containers: "0"` are always strings, so the table never sees a second type. The count-key list (`*_count`, `count`, `total`, `size`, `*_bytes`) is snake_case and misses `PIDs`, `Active`, `TotalCount`. `Size: "12.8MB"` matches neither the list nor `^\d+$`. 0 of 6 docker string counts fire as written (checked by reading lint.py output against the key list). | "Match key names case-insensitively after splitting camelCase. A string value `true`, `false`, `N/A`, `--` or `^-?\d+$` under a key not named `id`, `*_id`, `tag`, `version`, `name`, `digest`, `ref` or `port` is a candidate; JUDGE confirms with: Is this a count, flag or measurement? A value of one key that is a string in every sample is a finding when its candidate list matches." |
| D2 | NAME-06, sample lint row 06 | Row 06 checks only JSON Lines streams. A union in a single document is checked "by the schema lint", which does not exist for an installed foreign tool or a tool with no published schema. pip-audit `dependencies[]` has two key sets and ruff `rule --all` has an externally tagged `status`; both pass the sample lint. | "For each array path `p[]` and each object path, collect the key sets of all elements across samples. When two or more key sets differ by more than `null`-valued keys, and the elements share no `type` property, emit `NAME-06 candidate` with the two key sets. For an object whose only key is one of `{Stable, Preview, Removed}`-style capitalised names across samples, emit the same candidate. JUDGE confirms." |
| D3 | NAME-01, probe row 01 enum list | Enum values are checked only under keys named exactly `type`, `kind`, `status`, `state`, `code`, `reason`, `level`, `severity`. bandit `issue_severity: "HIGH"` and `issue_confidence: "LOW"` and gh `state: "MERGED"` pass (the latter by luck). Whole-key matching misses suffixes. | "Enum values: values of keys whose last `_`- or camelCase-segment is one of `type`, `kind`, `status`, `state`, `code`, `reason`, `level`, `severity`, `confidence`, `outcome`, `conclusion`, `action`, `phase`, `mode` must match the grammar." |
| D4 | NAME-22, probe 22 second clause | "any string matching `^[0-9a-fA-F]{40,128}$` ... whatever its key" fires on identifiers: docker volume `Name` (64 random hex), `stats` `Container`, `events` `Actor.ID`, git `commit.sha`. 1,073 of 1,076 bare-hex hits in the captures are identifiers (docker `Name` 252, `ID` 112, label hashes 96, `execID` 96, `Container` 16) or git SHAs (gh `sha` 435, image `revision` 60); only `shasum` (2) and one CycloneDX `content` are digests. | "A bare hex string of 40 to 128 characters is a digest candidate only under a key matching `(^\|_)(digest\|sha\d*\|shasum\|hash\|checksum\|integrity)$`. Anywhere else it is a digest candidate only with the prefix `sha\d+[:=-]`. Keys named `id`, `*_id`, `name`, `container`, `commit`, `revision`, `sha` (git) are allow-listed." |
| D5 | SEAM-24 denylist probe | The denylist `query jq filter template jsonpath go-template select` fires on ruff `--select` (it picks rule IDs, not a query) and on docker `--filter key=value` (a bounded, documented filter). Neither is a second query language. | "Denylist on long names: `query jq template jsonpath go-template`. Flag `--filter` and `--select` are findings only when their value is a free-form expression (the help shows an expression or a language name, not an enumerated key or a rule code list)." |
| D6 | NAME-12 probe row 12 versus NAME-15 on a numeric `time` | Key trigger `time` selects npm `ping` `time: 202` (milliseconds) and asks it to match an RFC 3339 regex. A number cannot match, so the cell reads as an instant violation when the value is a duration; NAME-13 bans the bare `time` key, so the finding is right and the message is wrong. Epoch numbers under `created` (pytest `1796986997.61`) and `reset` (gh `1796988332`) also reach the regex only by accident. | "A number under a key-trigger key: an integer from 100000000 to 99999999999 or any float at least 1e9 is `instant as epoch number` (NAME-12). Any other number under a bare `time` is routed to NAME-15, which asks for `_ms` or `_seconds`." |
| D7 | NAME-15, probe row 15 word list | `(timeout\|ttl\|duration\|elapsed\|delay\|interval\|latency\|expires_in\|retry_after\|pause\|wait)` misses `since`, `ago`, `running_for`, `uptime` (docker `CreatedSince "37 minutes ago"`, `RunningFor`). Rust `Duration` as `{secs, nanos}` is found only because the key is `elapsed`. | "Add `since`, `ago`, `running_for`, `uptime`, `age`, `lifetime`. A value that is an object with `secs` and `nanos` under any key is a finding (Rust `Duration` default)." |
| U1 | ARGS-CMD-14 (flag-on/flag-off differential) | "A removed, nulled or retyped key is a finding" does not say what a flag that replaces the JSON document with non-JSON bytes is (rg `--json --files`, ruff `--fix --diff`, docker `-q`, npm `config get`). Three of four tools reach exit 0. | Append: "A flag that replaces the format selector's output with bytes that do not parse as one JSON document, or that moves the document to stderr, is a finding on the flag. Either make the combination a usage error (FAM-VOC-10) or keep the document on stdout. A silent override with exit 0 is never allowed." |
| U2 | SHAPE-01 (0/1/N probe) | "Run each list command on 0-, 1- and N-match fixtures" does not say N must cross a page. `gh api --paginate` is valid for 1 page and for an array endpoint but two documents for 2 pages of an object endpoint. | Append: "N is larger than one page. Parse stdout once with the strict loader. A second document (`Extra data`) is a finding. A stream tool names each page in its records instead." |
| U3 | SHAPE-18 (key order, no declaration) | "Emit fixed keys in declaration order, or in code-point order when `vocabulary.toml` declares `key_order = sorted`." A foreign tool has no declaration, so the cell cannot decide. rg orders `begin`, `match`, `end` by `type` first and the `summary` by code-point (`data` before `type`). | Append: "With no declaration, infer the order per record `type` from the first sample. Within one command, an object type that is code-point sorted while its sibling types are not, or an object whose order changes between two samples, is a finding." |
| U4 | SHAPE-12 (exact versus set, JUDGE) | `rg PATTERN FILE` has an exact file operand and a pattern. The row's heuristic ("exact name or version, or a set?") does not classify a pattern argument, and `bandit nonexist.py`, `pip-audit -r missing` and `pytest tests/nonexist.py` are exact operands answered with rc 0, empty stdout and rc 4 text respectively. | Append: "A regex, glob or substring operand is a filter. A path or file operand is an exact name; a missing exact path exits non-zero with `not_found` and names the path, whether the document is a report or an error." |

## Rules that proved their worth this round (not counted above)

| Row | Real defect found |
|---|---|
| SHAPE-01 and the strict loader | `gh api --paginate` concatenated objects; mypy and docker 0-byte or 1-byte empty output |
| SHAPE-09 / NAME-31 | docker `InUse "false"` and `Shared "true"`; `cargo verify-project {"success":"true"}` |
| SHAPE-18, SHAPE-19 | pip-audit `aliases` order flip, docker `Networks` order flip: both need `sorted` |
| SEAM-23 | `gh --json` colours and indents on a pty |
| NAME-12 shape trigger | docker `2026-12-11 11:26:52 +0100 CET`, `0001-01-01 00:53:28 +0053 LMT` (a zero time as stand-in with a nonsense zone), Go `+01:00` |
| SHAPE-12 | bandit rc 0 on a missing file with zero totals; pipdeptree `-p zzznone` rc 0 and 0 bytes |

## Per-rule table

Columns: B bandit, M mypy, P pytest-json-report, T pipdeptree, A pip-audit, R ripgrep, D docker, N npm, U uv, F ruff, C cargo (plus nextest and deny), G gh. P = PASS, V = VIOLATES, `·` = NOT APPLICABLE, `?` = RULE UNCLEAR. Last column counts P/V/?/N-A across the 12 tools. NAME-03, 04, 07, 24, 28, 29 and SHAPE-07, 28, 33, 34 are retired. NAME-14, 18, 23 (source or schema) and SHAPE-11, 14, 15, 24, 26, 31 (baseline, pagination, no fixture) are not applicable to installed binaries. EVO rows other than 01 and 08 need a baseline, a ledger or a reader implementation and are one grouped row.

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

### Cell notes (the cells that need a reason)

| Cell | Evidence |
|---|---|
| NAME-01 B V | bandit keys `CONFIDENCE.HIGH`, `SEVERITY.LOW` (dotted, upper) and enum values `HIGH`/`LOW` |
| NAME-01 F V | `ruff rule --all` `status: {"Stable":{"since":"v0.0.271"}}`, `Preview`, `Removed` keys and tags |
| NAME-06 R V | `lines: {"bytes":"Ymlu/yBkYXRhIGhlbGxvCg=="}` vs `{"text":"hello world\n"}`; `path` the same (FP1) |
| NAME-06 A V | `{"name":"requests","version":"2.0.0","vulns":[...]}` and `{"name":"zzzznonexistpkg","skip_reason":"Dependency not found on PyPI..."}` in one array |
| NAME-06 C V | cargo stream tags by `reason`; `verify-project` picks the arm by key (`success` or `invalid`) |
| NAME-09 B V | `metrics` keyed `./bad.py` beside `_totals` (class N1) |
| NAME-12 P V | `created: 1796986997.6111505` (float epoch) |
| NAME-15 R V | `elapsed: {"secs":0,"nanos":14640,"human":"0.000015s"}` and `elapsed_total` |
| NAME-15 N V | `npm ping --json` `time: 202` (unit missing, bare `time` also fails NAME-13) |
| NAME-21 P V | `created`, `duration`, `tests[].call.duration` floats |
| NAME-22 N V | `shasum` bare 40-hex, `integrity: sha512-cqfPHr...` (FP3) |
| NAME-25 F V | `ruff check` was passed `bad.py` and printed `filename` as an absolute path, under a key not ending `_path` |
| NAME-26 R V | non-UTF-8 line: `{"bytes": base64}`, lossless; the row asks for a typed error (a defensible deviation, SHOULD) |
| NAME-31 D V | `Containers "0"`, `PIDs "18"`, `InUse "false"`, `Digest ""` against `"<none>"`, `SharedSize "N/A"` |
| NAME-31 G V | gh api error `status: "404"` (an HTTP code as a string) |
| NAME-31 T ? | `required_version` is `Any`, `==0.0.1`, `>=0.0` in one key: a grammar mix or a sentinel? JUDGE; unclear whether `Any` is a stand-in (SHAPE-10) or a legal specifier |
| NAME-32 D V | `Labels "com.docker.compose.config-hash=...,..."`, `Networks "a,b"` (order flips), `Ports`, `ConfigFiles` |
| SHAPE-01 M V | JSON Lines, 1 byte on a clean run, plain text on a read error |
| SHAPE-01 T V | bare array root; `-p zzznone` empty |
| SHAPE-01 N V | bare arrays (`search`, `pack`, `explain`, `query`), bare string (`view deprecated`), `ls zzqq` drops the `dependencies` key |
| SHAPE-06 M V | `"hint": null` in every record; R `binary_offset: null`; G `digest: null`, `milestone: null` |
| SHAPE-08 A V | skip entries omit `vulns` |
| SHAPE-09 P V | `summary` `{"total":0,"collected":3}` with no `passed` and no `failed` key at 0 |
| SHAPE-12 R ? | no-match exit 1 with a full summary: grep contract (FP2) |
| SHAPE-13 B P | in-document `errors: [{filename, reason}]` but exit 0 (the exit is a SHAPE-12 problem) |
| SHAPE-13 R V | `rg: nonexist.txt: No such file or directory` appears on stderr only, stdout has the summary |
| SHAPE-17 | all single-document emitters except npm's indent-2 outputs are compact or 4-space; npm `search` and `search zz` start with a blank line and end with `\n\n` |
| SHAPE-25 C V | `{"invalid":"manifest path ... does not exist"}`; npm explain error `{error:{summary,detail:""}}` has no `code` where `whoami` has one |
| SHAPE-29 D V | `volume inspect zz` prints `[]` on stdout, rc 1, error on stderr only |
| JEVO-08 N V | `npm query` emits `_id: "scr@1.0.0"` and `pkgid: "scr@1.0.0"`; T V `key` and `package_name` equal in 94 of 108 elements |
| SEAM-22 M V | mypy `--output json` takes a format, not a path (gh `--json FIELDS` is INFO) |
| SEAM-22 P V | `--json-report-file=-` wrote a file named `-` into the cwd |
| SEAM-24 D V and F V | misfire cases (D5) |
| SEAM-23 G V | `gh release list --json tagName` on a pty is 211 bytes with ESC sequences and indent; on a pipe 48 bytes |

## Not checked

| Item | Why |
|---|---|
| uv `tool list`, `uv python find` JSON | The commands have no JSON mode (rc 2 with the flag), so only the error cell exists |
| `semgrep` (installed in the venv by the same `uv pip install`) | Not run: it needs a rule download that is network-heavy and adds no new mechanism |
| `jq` | A consumer; emits no JSON document of its own |
| gh `pr list --json statusCheckRollup` mixed-type union | Already covered by round 1 (`__typename`) |
| JSCH, schema-lint and static-source rows | No schemas and no sources for installed binaries |
| `-n auto` style repeated runs beyond two per tool | Not needed; every flap found came from set order or wall clock |
