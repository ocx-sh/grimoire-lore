---
title: "clijson wave 2: cross-topic conflicts, shipped collisions, held-out verdicts and MUST budget"
program: clijson
wave: 2
role: cross-topic critic
date: 2026-12-11
inputs:
  - the ten consolidated rulesets (ARGS-VAL, ARGS-CMD, ARGS-EVO, JDOC-NAME, JDOC-SHAPE, JDOC-EVO, JSCH, SEAM, FAM-VOC, FAM-GATE)
  - clijson-heldout/cli-arguments.md, json-documents.md, json-schemas.md
  - the "Effect on the existing ruleset" and candidate sections of the eleven 2026-12-11 followups under the ten topic directories
  - shipped owners: skills/ux-cli (SKILL.md, references/*.md), skills/ux-agent-interfaces (SKILL.md, references/machine-output.md, references/mcp-servers.md), rules/* and skills/*-quality-reference CLI and JSON rows
---

# clijson wave 2: cross-topic conflicts

This file decides every collision between the ten wave-1 rulesets, their 2026-12-11 followups, the three held-out reports and the shipped catalog rows. Every item ends in one decision. The topic revisers apply section 7. The shipped-file edits in section 3 are the only edits outside `.agents/research/`, and the owner of each shipped skill lands them.

Abbreviations: VAL = ARGS-VAL, CMD = ARGS-CMD, AEVO = ARGS-EVO, NAME = JDOC-NAME, SHAPE = JDOC-SHAPE, JEVO = JDOC-EVO, VOC = FAM-VOC, GATE = FAM-GATE. "Followup" means the topic's 2026-12-11 followup file. "Held-out CLI", "held-out DOC" and "held-out SCH" are the three reports in `clijson-heldout/`.

Two decisions cut across all sections and are referenced by ID:

- **G1. Scope.** Every new rule binds family tools (the fleet, plus an adopter that opts in through `vocabulary.toml`). A foreign tool audited with the same checks gets INFO lines, never findings. A document or schema whose format a third-party spec defines (SARIF, SPDX, CycloneDX, `package.json`, OCI, an upstream object model that a tool mirrors) is exempt as a whole through one registry line naming the spec. It is never exempted key by key. Each topic file states this once, in a "Scope" paragraph directly under its title.
- **G2. Usage exit class.** The usage exit is the runtime's usage code: 64 for Rust, Go, Node and Swift (EXIT-03, GO-CLI-05, TS-CLI-01) and 2 for argparse (PY-CLI-05), read as the class `{2, 64}` (VOC-10). No new rule hardcodes `64`. Every place that did is rewritten with the phrase **"the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05)"**.

## Contradictions between new rulesets

Twenty pairs or groups that cannot all be obeyed, or that pin different spellings, defaults or exit codes for one concept.

### X1. Usage exit: hardcoded 64 against the runtime usage class

- **AEVO-08:** "...exit 64 (argv) or 78 (env or config)". **AEVO-15:** "exit 64 when the offending token is in argv". **SEAM-20:** "exit 64 when the spellings contradict each other". **SEAM-24:** "an unknown name exiting 64". **SEAM-29 (followup):** "the last must exit 64". **SEAM-30 (followup):** "exit with the family usage code (64), not the parser's 2 or 1". **SHAPE-30:** "`kind: usage_error`, exit 64".
- **VOC-10 and VOC R9:** "Treat exit codes 2 and 64 as one usage class... `python = 2`"; R9: "The runtime's usage code, read as the `{2, 64}` class... PY-CLI-05 forbids Python from emitting 64."
- **Decision: VOC-10 stands (G2).** In every listed row, replace the literal `64` (and "the family usage code (64)") with "the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05)". In SEAM-30's text, delete "not the parser's 2 or 1" and write "never 1".
- **Reason:** PY-CLI-05 is a shipped MUST that forbids Python from emitting 64. A rule that demands 64 from an argparse check script cannot be obeyed alongside it.

### X2. "Data-error code" names two numbers

- **JEVO-20:** "reject an unknown member with the data-error exit (78 on this fleet)". **JEVO-23 verification:** "exits 78". **JEVO-29 (followup):** "exits with the data-error code (78)".
- **CMD-15:** "the tool's drift code... 65 in sysexits tools". **VOC-08:** "`--check`... exit with the tool's data-error code". **UX-AGENT exit table:** "65 data".
- **Decision: sysexits names stand.** 65 is the data error (EX_DATAERR), and 78 is the config error (EX_CONFIG). In JEVO-20, 23 and 29, replace "data-error exit (78 on this fleet)" and "data-error code (78)" with "config-error exit (78, EX_CONFIG)". The measured exit (ocx exits 78 on an unknown `ocx.toml` key and on a newer lock) is unchanged.
- **Reason:** one phrase naming two codes makes an agent branch on the wrong one. The measured behaviour is already 78. Only the label was wrong.

### X3. Colour inside JSON on a pty

- **SHAPE-17:** "Write the same bytes to a pipe and to a TTY; colour is the only allowed difference, and only under the colour decision order."
- **SEAM-23:** "Emit the same `--format json` stdout bytes on a pty and on a pipe, with no ESC byte unless `--color always` is given."
- **Decision: SEAM-23 stands.** In SHAPE-17, replace the sentence "Write the same bytes to a pipe and to a TTY; colour is the only allowed difference, and only under the colour decision order." with "Write the same bytes to a pipe and to a TTY (SEAM-23 owns the no-colour rule for JSON)."
- **Reason:** held-out DOC W3 measured gh: colourised JSON on a pty fails `json.loads`, and agent harnesses allocate ptys. Held-out CLI W14 found that jq, npm, pip and cargo all emit byte-equal JSON on a pty, so the rule costs nothing.

### X4. Paths in documents: never absolute, always absolute, or by declared class

- **SHAPE-20:** "Keep absolute paths... out of documents unless the field is declared volatile; check scripts report repo-relative `/`-separated paths only."
- **SEAM-17:** "...and emit only absolute paths in JSON."
- **NAME-25:** "Declare every path-valued property as machine-local (absolute, native separator...) or portable."
- **Decision: NAME-25 owns path classes.** Replace SEAM-17's clause "and emit only absolute paths in JSON" with "and emit each path in the class JDOC-NAME-25 declares for its field: absolute in a machine-local field, base-relative in a portable one." Replace SHAPE-20's first clause with "Keep pids, wall-clock times and random IDs out of documents unless the field is declared volatile. A machine-local path (JDOC-NAME-25) is a declared volatile field. A portable path is relative to a base the document declares, or absolute only when the caller passed an absolute argument." Delete "(MUST for check scripts)" from SHAPE-20's severity, because SHAPE-23 already pins the finding record's `path` as repo-relative.
- **Reason:** held-out DOC U10 found cargo, npm, ruff and docker passing SEAM-17 and failing SHAPE-20 on the same fields. Held-out DOC F3 found ruff's absolute-because-asked path to be correct. Only a declared class decides the case.

### X5. Duration keys in echoed settings

- **NAME-15:** "Emit every duration as a non-negative integer under a key ending `_ms`, `_seconds` or `_days`."
- **SEAM-27:** "Spell a setting or field the same in the config file, provenance output, the JSON output that echoes it..."
- **Decision: both stand, with a boundary.** Append to NAME-15: "A document that lists settings by name (provenance, `config list`) carries the setting name as a value (`{\"key\": \"timeout\", \"value\": \"30s\"}`), so this rule does not apply to it, and the value keeps the input grammar. A report that embeds a setting as a JSON property uses the suffixed integer key." Append to SEAM-27: "Words are compared after removing a JDOC-NAME-15 or -16 unit suffix (`timeout` matches `timeout_ms`)."
- **Reason:** held-out DOC F5/U12 (npm `fetch-timeout`). A keys-as-values document is not keyed by the setting, so both rules hold.

### X6. `--json` with a value

- **SEAM-22:** "make `--json` a no-value switch meaning 'emit JSON', never an input flag".
- **SEAM-24:** "allow only a bounded `--fields` with the names listed in help".
- **Held-out CLI FP15** proposes "`--json` may take a value when it is a closed field list". **Held-out DOC F6** proposes "field selection is `--fields`".
- **Decision: held-out DOC F6 stands.** Replace SEAM-22's clause with "make `--json` a no-value switch meaning 'emit JSON'. Field selection, when offered, is `--fields <list>` (SEAM-24). A foreign tool's `--json <fields>` (gh) is INFO under G1." Reject FP15's exception.
- **Reason:** a valued `--json` in the family would break UX-AGENT-02's alias (`--json` equals `--format json`). One spelling with one meaning is the purpose of the row.

### X7. Config key for a `--no-x` flag

- **SEAM-03:** "Spell each config key with the same words as its flag". **SEAM-04:** "Express a negation in a config file as `x = false`, never as a `no-x` key".
- **Decision:** append to SEAM-04: "unless the flag itself is spelled `--no-x` with no positive twin (an ARGS-VAL-04 off-switch). Then the key follows SEAM-03 (`no_x`), and the env table records the inversion. A `_NO_` env var set to `0` is falsy and leaves the feature on."
- **Reason:** held-out SCH U15 (uv's 25 `no-` keys). Held-out CLI W2 measured pip `PIP_NO_CACHE_DIR=0` disabling the cache.

### X8. CLI enum separator tied to the JSON enum spelling

- **VAL-17:** "one separator per tool equal to that tool's JSON enum spelling". VAL verdict 7: "grim stays kebab, ocx stays snake".
- **NAME-03:** every JSON enum value is snake_case family-wide. grim's JSON enums migrate through NAME-05.
- **Decision: NAME-03 (merged into NAME-01, see section 7) stands for JSON.** In VAL-17, replace "with one separator per tool equal to that tool's JSON enum spelling" with "with one separator per tool. A CLI value and the JSON enum value it maps to differ at most by `-` against `_`."
- **Reason:** the coupling would force a CLI break (AEVO-02) whenever grim's JSON enums migrate to snake. A mechanical `-`/`_` map keeps both stable.

### X9. In-band marker against the `$id` major

- **JSCH-03:** "keep the document's in-band version marker equal to `N`". Its example: "ocx `ocx.lock` on disk says `lock_version = 3` while its `$id` is `v4`".
- **JEVO C5:** "Rule dropped... The repo's `ocx.lock` at 3 is a supported legacy file, not drift."
- **Decision: JEVO C5 stands.** Replace JSCH-03's last clause with "and validate a document against `v<M>.json`, where M is its own in-band marker (the major component, for a borrowed marker). A reader that accepts several majors keeps every one of them served. A file at an older supported major is not drift." Delete the `ocx.lock` example from JSCH-03 and from its fleet table.
- **Reason:** `lock.rs` reads V3 and V4 by design. The marker selects the schema, so the two must agree only per file.

### X10. Single-value enum against the LLM profile

- **JSCH-21:** "single-value `enum` becomes `const`". **JSCH-18 / followup N1:** the llm-portable allowlist has no `const`, and the followup says "one-element enum not const".
- **Decision: delete JSCH-21** (also dropped as common knowledge, see section 5). JSCH-18 states: "A single allowed value is a one-element `enum`."
- **Reason:** `const` is outside the portable allowlist. The rest of JSCH-21 ("constraints in keywords, not prose") is general schema practice.

### X11. Stream header and terminal record

- **SHAPE-22:** "Make the first record carry `schema_version`. Make the last record `{\"type\":\"end\",\"ok\":<bool>,...}`."
- **JEVO-25 (followup):** a dedicated header with `type` `stream_start`. **JEVO-26 (followup):** the terminal record `{"type":"stream_end","success":<bool>}`.
- **Decision: SHAPE-22 owns stream framing.** JEVO-25 and JEVO-26 are not minted. Replace SHAPE-22's rule text with: "Make a family stream compact, one record per `\n`-terminated line, discriminated by `type` (JDOC-NAME-06). Line 1 is `{\"schema_version\":N,\"type\":\"start\",...}`, and no record (log, hook output) precedes it. The last line is exactly one `{\"type\":\"end\",\"ok\":<bool>,...}`. A consumer that reaches EOF without `end`, or whose final line lacks `\n` or does not parse, reports `truncated (N complete records)`, exits non-zero and does not use the partial record. A joinable stream (watch, follow) follows JDOC-EVO-27 instead. (pinned: `type`, `start`, `end`, `ok`)"
- **Reason:** two spellings of one terminal record is the drift these rules exist to stop. `ok` matches SHAPE-13's per-source `ok`. The header record carries JEVO-28's `capabilities`.

### X12. `kind` as an artifact taxonomy and as the error class

- **VOC-16:** "`kind` only for the artifact taxonomy (`skill`, `rule`, `agent`, `bundle`, `mcp`)... per tool, the set of values seen under `kind` must be a subset of the taxonomy".
- **SHAPE-25/26:** `error.kind` is the error class (`usage_error`, `not_found`, ...).
- **Decision:** replace VOC-16 with: "Use `type` for a variant tag (JDOC-NAME-06). Use `kind` in two places only: the one taxonomy of things the tool manages, declared in `vocabulary.toml` (`skill`, `rule`, `agent`, `bundle`, `mcp` for grim), and `error.kind` in the family error envelope (JDOC-SHAPE-25). Use `status` for an outcome. Never use `action`, `event` or `state` as the key for any of these. The value-subset probe excludes `/error/kind`."
- **Reason:** without the carve-out, every conforming error document fails VOC-16's probe. Held-out CLI U8 asks for the same "single declared taxonomy" wording.

### X13. Report exit against check-script exit

- **CMD-18 (followup):** "A command that reports differences (diff, plan, lint) exits 0 when it ran to completion. Gating is the single flag `--check`. Never add `--exit-code`... `--strict`..."
- **VOC-11:** "Make every check script fail on MUST and SHOULD findings by default... use `--strict` only to promote advisory findings". **GATE-23:** "exit 0 clean / 1 findings / 2 usage". Shipped `cli_matrix.py` and `json_output_check.py` behave the same way.
- **Decision: VOC-11 and GATE-23 stand for verdict commands.** Insert after CMD-18's first sentence: "A command named for a verdict (`check`, `lint`, `verify`, `test`) and every catalog check script (FAM-GATE-23) gates by default and needs no `--check`." Remove `--strict` from CMD-18's list. Its regex already omits it, and VOC-11's `--strict` selects severity, not a gate.
- **Reason:** the catalog's own checks, shipped and new, exit 1 on findings. CMD-18's JUDGE fallback ("does this command's purpose conclude with a verdict?") already points to this split.

### X14. FAM-GATE-24 to 28 minted twice

- The surface-extraction followup mints GATE-24 (fidelity grammar), 25, 26, 27, 28 (help exit code), 29, 30 and 31. The schema-diff followup mints GATE-24 (reader declared), 25 (three verdicts), 26 (normalise), 27 (pair arms) and 28 (worst verdict).
- **Decision:** the surface-extraction followup keeps 25 to 31. GATE-24 is not minted, because its grammar folds into GATE-02. From the schema-diff followup: 24 folds into GATE-14 and 25 folds into GATE-02, then 26 becomes **GATE-32**, 27 **GATE-33**, 28 **GATE-34** and the reader-closure judgment **GATE-35**.
- **Reason:** one ID must name one rule.

### X15. Machine mode after a parse failure

- **SEAM-20:** "reach the error path through the parser and not by scanning argv". **SEAM-30 (followup):** "else from one bounded scan of exact tokens `--json`, `--format json`, `--format=json` that stops at `--`".
- **Decision: SEAM-30 is not minted, and SEAM-20 takes its scan.** Section 7 gives the SEAM-20 replacement text.
- **Reason:** the followup measured that clap and click lose a global `--json` that follows the first bad token. Only a bounded scan recovers it.

### X16. Mode flags against format selectors

- **CMD-14:** "Make a mode flag its own command when it changes the output schema". **SEAM-20:** `--format` and `--json` are parser-level globals that change the serialisation of every command.
- **Decision:** replace CMD-14 with: "Make a mode flag its own command when it changes the record type or the top-level key set beyond serialisation, the exit-code contract, the side-effect class beyond withholding writes, or how operands are read (jq `-f`, `--args`). A format selector (`--format`, `--json`, `--message-format`) is exempt, and `--check`, `--diff` and `--dry-run` stay flags. Another flag may add optional keys to the output. It never removes, nulls or retypes a key that the default run emits."
- **Reason:** held-out CLI U6. The added clauses absorb held-out CLI NC7 (re-typed operands) and held-out DOC C6 (flag-conditional key set), so they need no new rule.

### X17. `schema_version` as the first key against sorted-key serializers

- **JEVO-01 / SHAPE-01:** "`schema_version`... the first key of an object root". **SHAPE-18:** "fixed keys in declaration order with `schema_version` first". **NAME-07** (CONSIDER) and its "waive if `sort_keys`" lint note.
- **Held-out DOC U5:** ruff, gh and docker emit alphabetically. Swift `JSONEncoder.sortedKeys`, `jq -S` and JCS cannot put `schema_version` first.
- **Decision:** the name and integer type of the marker stay MUST (JEVO-01). Its position is a pinned SHOULD: first in declaration-order mode, and exempt when the registry declares `key_order = "sorted"`. Consumers find the marker by name, never by position (JEVO-13). SHAPE-18's replacement text: "Emit fixed keys in declaration order, or in code-point order when `vocabulary.toml` declares `key_order = \"sorted\"`. In declaration order, `schema_version` is first. Sort dynamic-key maps and set-like arrays. Give every array of records a documented sort key. DATA-DET-03's `.sort_keys()` applies to `Value` maps, never to a struct-serialized root." NAME-07 is deleted.
- **Reason:** position carries no meaning in JSON (RFC 8259). A MUST on position fails every sorted serializer, including the shipped SW-CLI-29 ("with sorted keys").

### X18. Three "one registry file" rules

- **NAME-02:** "Declare the family's key case, enum case, discriminator key and suffix overrides in one registry file." **SHAPE-05:** "Declare the tool's presence policy once... in one file the checks read". **VOC-01:** "Pin the family vocabulary in one `vocabulary.toml`". SEAM keeps an "exceptions file", and AEVO-07 a deprecation registry.
- **Decision:** `vocabulary.toml` (VOC-01, VOC R1) is the one registry for pinned declarations. It holds the tables `[json]` (NAME-02), `[json.presence]` (SHAPE-05), `key_order` (X17), `[[env_exception]]` (SEAM-01, SEAM-10) and `[output_mode]` (SHAPE-04). `exemptions.toml`, `ledger.toml`, `baseline/`, `kinds.toml` and the AEVO-07 deprecation registry stay separate files, because each has its own change cadence and is diffed per release (GATE-05, 12, 16, JSCH-08).
- **Reason:** three "one file" rules produce three files.

### X19. Sentinel for "unset" in the LLM profile

- **SHAPE-10:** "Never use `\"\"`, `0`, `-1` or `\"none\"` as a stand-in for 'no value'." **JSCH verdict 7 / JSCH-18:** "'Unset' is expressed by a documented sentinel" in the all-required llm-portable profile.
- **Decision:** append to SHAPE-10: "The derived `llm-portable` profile (JSCH-18) is exempt. Its transform maps the documented sentinel back to absence before the value re-enters a family document."
- **Reason:** the profile is a derived wire contract with an LLM API, not a family document. Both vendors' optional-field rules intersect only at "all required, no nulls".

### X20. `--dry-run` exit code when the real run would refuse

- **VOC-08:** "Make `--dry-run` compute and print the plan, write nothing and exit 0 even when work is pending." **CMD-20 (followup):** "`--dry-run`... exits as the real run would". Shipped **UX-ACT-13** (MUST): "Where the real run would refuse... the dry run refuses too, with the same exit code."
- **Decision: UX-ACT-13 stands** (section 3, S24). VOC-08 is deleted as a rule (section 2, D11). In CMD-20, replace the `--dry-run` bullet with "`--dry-run` follows UX-ACT-13."
- **Reason:** VOC-08's "exit 0 even when pending" is wrong exactly in the refusal case that UX-ACT-13 pins. Held-out CLI FP9 (git `commit --dry-run` exits 1) points the same way.

## Duplicates

Each row names the single owner and the ID that becomes a pointer. "Not minted" means the followup's candidate ID is never created.

| # | Rules saying the same thing | Owner | Becomes a pointer or merge |
|---|---|---|---|
| D1 | VOC-07 `--config`/`--project`; VOC-22 (followup) `-C/--directory`; SEAM-19 (all three flags) | VOC-07 for `--config` and `--project`, VOC-22 for `-C` | SEAM-19 becomes a pointer: "See FAM-VOC-07 and FAM-VOC-22." Its cross-tool first-sentence probe moves to VOC-07. |
| D2 | VAL-20 "Within a tool, one flag name has one value name"; VOC-12 one value name per flag across the family | VOC-12 | VAL-20 keeps the grammar names (`<KIND>` singular, `<KEY=VALUE>`, `<DURATION>`) and its last sentence is deleted. |
| D3 | NAME-06 discriminator `type`; SHAPE-22 "discriminated by `type`"; VOC-16 "`type` for a variant tag" | NAME-06 | SHAPE-22 and VOC-16 cite NAME-06 and do not restate it. |
| D4 | SHAPE-23 finding record (`path`, `line`); VOC-17 finding location `path` | SHAPE-23 | VOC-17 becomes a pointer. Its forbidden keys (`page`, `file`, `where`, `location`) and the `page_path` spelling move into SHAPE-23. |
| D5 | JEVO-01 marker name, type and position; SHAPE-01 "first key is the integer `schema_version`"; VOC-18 "Key document shape `schema_version`" | JEVO-01 | SHAPE-01 keeps the object-root rule and cites JEVO-01 for the marker. VOC-18 keeps only the bare-`version` test. |
| D6 | NAME-27 (followup) "Emit each key at most once"; SHAPE-01 "never a duplicate member name" | NAME-27 | SHAPE-01's duplicate clause is deleted. |
| D7 | GATE-07 strict loader; JEVO-24 duplicate-rejecting loader; SHAPE-34 (followup) vendored `strict_loads` | GATE-07 (loader specification, MUST for gates and conformance checkers) | SHAPE-34 not minted. Its `strict_loads` path (`skills/clijson-reference/checks/`) and 12 planted cases go into GATE-07. JEVO-24 becomes: "Every other reader of authored or untrusted JSON uses the FAM-GATE-07 loader" (SHOULD). |
| D8 | SHAPE-33 (followup) strict-readable emission; NAME-20 no NaN; NAME-26 no lone surrogate | NAME-20 (non-finite numbers), NAME-26 (non-UTF-8 text), SHAPE-17 (`ensure_ascii=False`, no optional escapes) | SHAPE-33 not minted. Its emitter recipe (`ensure_ascii=False, allow_nan=False`; `os.fsdecode(p).encode("utf-8","backslashreplace").decode()`) and its `bad\xff.md` fixture split across the three owners. |
| D9 | SHAPE-30 usage error as a JSON document; SEAM-30 (followup) usage error in the requested mode; GATE-08 four-case gate including usage | SHAPE-30 (document content), SEAM-20 (how the mode is recovered), GATE-08 (gate harness) | SEAM-30 not minted. GATE-08 cites UX-AGENT-03 and SHAPE-30 and restates neither. |
| D10 | CMD-15 `--check` exit contract; VOC-08 `--check` "data-error code" | CMD-15 | See D11. |
| D11 | VOC-08 (`--dry-run` versus `--check`); UX-ACT-13; CMD-15; CMD-20 | UX-ACT-13 (shipped) for `--dry-run`, CMD-15 for `--check` | VOC-08 is deleted as a rule. The `vocabulary.toml` flag rows for `--dry-run` and `--check` cite UX-ACT-13 and ARGS-CMD-15. |
| D12 | VOC-09 `--locked`/`--frozen` Cargo meanings; CMD-21 (followup) lock policy flags | VOC-09 | CMD-21 not minted. Its `--offline` independence sentence, its "`--frozen` only as Cargo's alias or not at all" clause and its P13 stale-lock probe move into VOC-09. |
| D13 | SEAM-22 `-o/--output` destination only; VOC-21 (followup) `-o` destination only | SEAM-22 | VOC-21 not minted. Its `-o json` probe and message ("`-o` is a file path; use `--format json`") move into SEAM-22's verification. |
| D14 | JSCH-08 published output schemas open; JEVO-15 never publish a closed output schema | JSCH-08 | JEVO-15 becomes a pointer. |
| D15 | JEVO-18 closed input enums for flags and config; VAL-17 enum values listed in help and error; SEAM-05 invalid env or file value rejected | VAL-17 (flag values), SEAM-05 (env and file values) | JEVO-18 becomes a pointer. |
| D16 | SEAM-08 env before conflict check; SEAM-29 (followup) same-layer conflicts | SEAM-08 | SEAM-29 not minted. Its four-case probe and the sentence "a lower-layer value is displaced by its partner, not reported as a conflict" are appended to SEAM-08. |
| D17 | AEVO-06 deprecated spelling prints one stderr line; AEVO-19 (followup) warning in every output mode | AEVO-06 | AEVO-19 not minted. Appended to AEVO-06: "in every output mode; a JSON run neither drops it nor puts it on stdout, unless the document schema defines `warnings`." |
| D18 | NAME-01 snake keys; NAME-03 snake enum values; SHAPE-26 "`error.kind` a snake_case value (`^[a-z][a-z0-9_]*$`)" | NAME-01 (keys and enum values, merged) | NAME-03 merges into NAME-01. SHAPE-26's regex clause becomes "per JDOC-NAME-01". |
| D19 | SHAPE-06 (omit tools) and SHAPE-07 (null tools) | SHAPE-06 | SHAPE-07 merges into SHAPE-06 as "follow the declared presence policy". |
| D20 | SHAPE-25 error envelope; SHAPE-28 no `null` in error documents | SHAPE-25 | SHAPE-28 merges into SHAPE-25. |
| D21 | GATE-02 + GATE-24 (surface followup, fidelity grammar) + schema-diff GATE-25 (UNDECIDABLE is red); GATE-08 + GATE-09; GATE-12 + GATE-13; GATE-14 + schema-diff GATE-24 (`reader = strict\|tolerant`) | GATE-02, GATE-08, GATE-12, GATE-14 | Merged as listed. No new IDs. |
| D22 | NAME-23 typed `$ref` for reference-shaped fields; VOC-14 "typed as the family's package-reference `$def`" | NAME-23 | VOC-14 keeps only the key name (`identifier`, `<role>_identifier`). |
| D23 | NAME-17 2^53 bound; NAME-28 (followup) token-level number lint; NAME-18 schema bound; NAME-29 (followup) schema probe | NAME-17 (sample side), NAME-18 (schema side) | NAME-28 and NAME-29 not minted. Their algorithms become the verification cells of 17 and 18. |
| D24 | JSCH-23 (new, external `$ref` resolution); followup N3 (MCP schemas contain no network `$ref`) | JSCH-23 | N3 merges into JSCH-23. |
| D25 | VAL-24 abbreviation off; GATE-23 `allow_abbrev=False`; SEAM followup "abbreviation guard (route to ARGS-CMD)" | UX-CLI-11 (shipped) | Section 3, S19. |

## Collisions with shipped rules

Policy: the shipped row stands, and the new rule is rewritten to cite it, unless wave-1 or wave-2 evidence measured the shipped row wrong. Five edit items pass that test (S1 to S4, S16). They touch five shipped files. Every other collision is decided by rewriting the new rule.

### Shipped-file edits (evidence measured the shipped row wrong)

**S1. CLI-04 against SHAPE-25 (error envelope spelling).**
- Path: `skills/rust-quality-reference/cli-contract.md`, row **CLI-04**.
- Old text (rule cell, first sentence): ``Structured errors use the pinned envelope on stdout: `{"schema_version": <int>, "error": {"code": <slug>, "exit": <int>, "message": …, "retryable": <bool>, "reason"?, "forceable"?}}`.``
- New text: ``Structured errors use the family envelope on stdout: `{"schema_version": <int>, "command": <str>, "exit_code": <int>, "error": {"kind": <snake_case slug>, "message": …, "retryable": <bool>, "context": {…}, "detail"?, "hint"?, "retry_after_seconds"?, "forceable"?}}`.``
- Old text (same cell): ``` `schema_version` is an integer beside `error`.``` New text: ``` `schema_version` and `exit_code` are integers beside `error`; `exit_code` equals the process exit.```
- Old text (verification cell): ``jq -e '(.schema_version|type=="number") and (.error.retryable|type=="boolean")'`` New text: ``jq -e '(.schema_version|type=="number") and (.exit_code|type=="number") and (.error.kind|type=="string") and (.error.retryable|type=="boolean")'``
- Evidence: no fleet binary passes CLI-04's own snapshot test (error-envelope-reconciliation §1, §3). The fleet's main Rust CLI, ocx, ships `kind` and a top-level `exit_code` across 13 golden schemas, and the shipped C# SDK rows CS-JSON-19 and CS-JSON-21 bind exactly that shape. CLI-04's spelling is shipped only by grim, which lacks `schema_version` and sends `retryable` only as `true`. Making ocx follow CLI-04 would break the shipped C# binding. Changing CLI-04 breaks no consumer.

**S2. UX-AGENT-09 and Documented Gaps against SHAPE-25 (D1 closes).**
- Path: `skills/ux-agent-interfaces/references/machine-output.md`.
- Row **UX-AGENT-09**, old: ``Spelling (`code` or `kind`, `exit` or `exit_code`) follows the language set's pinned envelope.`` New: ``Spelling follows the family envelope that the language sets pin (CLI-04, SW-CLI-29): `kind`, and `exit_code` beside `error`.``
- Row **UX-AGENT-09**, verification cell, old: ``a slug, an `exit` equal to the process exit`` New: ``a `kind` slug, an `exit_code` equal to the process exit``
- Passing-example block under UX-AGENT-09, old: ``{"schema_version": 1, "error": {"code": "rate_limited", "exit": 75, "retryable": true, "retry_after_seconds": 30,`` New: ``{"schema_version": 1, "command": "describe", "exit_code": 75, "error": {"kind": "rate_limited", "retryable": true, "retry_after_seconds": 30, "context": {},``
- Documented Gaps, first bullet, old: ``**The error envelope has two shipped spellings** and no third is proposed: Rust CLI-04 pins `{"schema_version","error":{"code","exit","retryable",…}}` and Swift SW-CLI-29 pins `{"schema_version","command","exit_code","error":{"kind",…}}`. UX-AGENT-09 fixes the fields, never the spelling (D1).`` New: ``**The error envelope has one family spelling** (D1 decided 2026-12-11): CLI-04 and SW-CLI-29 both pin `{"schema_version","command","exit_code","error":{"kind","message","retryable","context",…}}`. A tool that still emits `error.code` and `error.exit` migrates through one dual-emit minor release.``
- Documented Gaps, second bullet, old: ``Rust CLI-04 requires the field, and every binary sends it, `false` too.`` New: ``Rust CLI-04 requires the field. Measured 2026-12-11: ocx never sends it and grim sends it only as `true`, so both fail UX-AGENT-09(c) until they migrate.``
- Path: `skills/ux-agent-interfaces/SKILL.md`, Open Decisions row **D1**, Recommendation cell. Old: ``Keep both spellings and add the missing fields. The fields are the contract, never the spelling`` New: ``Decided 2026-12-11: one spelling, the SW-CLI-29 shape, which CLI-04 now pins too``
- Evidence: the "every binary sends it" sentence is measured false (`json_output_check.py` reports `retryable is absent` for ocx, and grim omits it unless true). The two-spelling allowance rests on CLI-04, which S1 corrects.

**S3. SW-CLI-29 literal against UX-AGENT-09(c).**
- Path: `skills/swift-quality-reference/cli-contract.md`, row **SW-CLI-29**.
- Old: ``{"schema_version":1,"command":"fail","exit_code":65,"error":{"kind":"data_error","message":"..."}}`` New: ``{"schema_version":1,"command":"fail","exit_code":65,"error":{"kind":"data_error","message":"...","retryable":false,"context":{}}}``
- Evidence: the shipped `json_output_check.py` fails a document built from this literal (`retryable is absent`), so two shipped rows contradict each other. "With sorted keys" stays: X17 exempts sorted serializers from the first-key position.

**S4. SW-CLI-28 `text` against SEAM-21 `plain`.**
- Path: `skills/swift-quality-reference/cli-contract.md`, row **SW-CLI-28**.
- Old: ``Declare `--format` (`text` or `json`)`` New: ``Declare `--format` (`plain` or `json`)``
- Evidence: every fleet CLI ships `plain` (SEAM audit: ocx, grim). `text` names three different formats across aws and gcloud. No Swift CLI has shipped, so the edit breaks nothing.

**S16. Consequential edit to a shipped check.**
- Path: `skills/ux-agent-interfaces/checks/json_output_check.py`.
- Old: `err.get("code", err.get("kind"))`, with the exit read from `err["exit"]`. New: read `err["kind"]` and `doc["exit_code"]`, and accept `code`/`exit` only under a new `--legacy-code` flag, which is documented as removed after one release. Also require a `command` string and a `context` object, and flag any `null` in the error document.
- Evidence: S1 and S2. Accepting both spellings is why neither tool ever noticed drift (error-envelope-reconciliation §1.2).

**S40.** No other shipped file changes. CS-JSON-19 is deliberately left alone (S5).

### Collisions decided by rewriting the new rule (shipped row stands)

| # | Shipped row | New rule | Decision |
|---|---|---|---|
| S5 | CS-JSON-19 required set `kind, message, context` | SHAPE-25 makes `retryable` required | No edit now. CS-JSON-19 binds "exactly the schema's" required set. Edit its enumerated list in the same change that adds `retryable` to ocx `errors.json`. Proposal E4 is withdrawn until then. |
| S6 | UX-AGENT-10 (`retryable: true` with exit 75) | SHAPE-27 / proposal E6 "exit 75 may carry `retryable: false`" | No edit. The Documented Gap already makes `retryable` authoritative. SHAPE-27 cites that gap and drops E6. |
| S7 | UX-AGENT-09(a) class vocabulary, UX-AGENT-11 (class `timeout`), UX-AGENT-13 (class `conflict`, "not `data`"), D2 | SHAPE-26 "exit code determining the kind", and EER §7 putting `conflict`, `rate_limited` and `timeout` in `detail` | Shipped rows stand, because the vocabulary is an overridable pinned default. SHAPE-26 replacement: "`error.kind` comes from the tool's closed, append-only list, declared in `vocabulary.toml` with a map to the UX-AGENT-09 default classes. `conflict`, `rate_limited` and `timeout` are kinds (UX-AGENT-11, 13), on the exits the shipped table names (65, 75, 75) until D2 decides. Each kind has one exit code across the family (the probe asserts `kind -> exit` is a function). `detail` is an open snake_case slug, never prose." |
| S8 | UX-AGENT-09(c) `retryable` boolean, `false` too | SHAPE-27 restates it | SHAPE-27's first sentence becomes "UX-AGENT-09(c) applies." It keeps, as SHOULD: "computed by one function of `(kind, detail)`, never of the exit code; a tool-specific boolean (`forceable`) appears on every error of that tool or on none." |
| S9 | UX-AGENT-04 (MUST: every document has `schema_version`) | JEVO-10 "A tool whose documents stay unversioned (an exemption to UX-AGENT-04)" | Replace JEVO-10's opening with: "A document that shipped without a marker before its tool adopted UX-AGENT-04 may stay unmarked for one migration period, recorded in the ledger with a removal release, if all four conditions hold..." Add: "It never licenses a new unmarked document." This also covers held-out DOC F4 (legacy bare-array roots). |
| S10 | UX-AGENT-05 (consumers ignore unknown fields) | JEVO-14 restates it for class C | JEVO-14 begins "UX-AGENT-05 covers class C readers." Its rule text applies to class D and keeps the static grep and `zz_future` fixture. It stays MUST, because it extends a shipped MUST. |
| S11 | UX-AGENT-07 (discriminator `type`, `event` or `reason`; terminal event; SHOULD) | NAME-06, SHAPE-22 pin `type` and `end` for family streams | Compatible narrowing for family-authored streams. Cite UX-AGENT-07. No edit. |
| S12 | UX-AGENT-01 (flag before and after), UX-AGENT-02 (`--json` alias), CLI-10 (one flattened global struct) | SEAM-20 restates them | SEAM-20 cites all three and keeps only the contradiction exit and the bounded scan (section 7). |
| S13 | UX-AGENT-03 (one document on every exit path, usage included) | SHAPE-30, GATE-08 | Both cite UX-AGENT-03. SHAPE-30 owns only the content (`kind: usage_error`, `detail`). |
| S14 | UX-AGENT-20 (no-parameter tool form), UX-AGENT-21 (`outputSchema`) | JSCH-20 restates both | Delete JSCH-20. Generation from the producing type is JSCH-05. |
| S15 | UX-AGENT-14 (no secrets in model-facing output) | SEAM-15 (redact in config dumps) | SEAM-15 stays MUST as the config-dump specialisation (measured: ocx `config why` printed a URL password) and cites UX-AGENT-14. |
| S17 | PY-CLI-05 (argparse keeps 2, never 64) | AEVO-08, AEVO-15, SEAM-20, SEAM-24, SEAM-29, SEAM-30, SHAPE-30 | Rewritten per X1/G2. SHAPE-30 adds: "under argparse, render the document via `exit_on_error=False` and keep exit 2. Never remap the code (PY-CLI-05)." |
| S18 | PY-CLI-06 (`type=bool` forbidden) | VAL-01 "argparse `store_true`... never `type=bool`" | VAL-01 cites PY-CLI-06 for the argparse clause. |
| S19 | UX-CLI-11 ("Keep clap's `infer_subcommands` and `infer_long_args` off"; prefix-matched command or flag) | VAL-24 claims to "extend UX-CLI-11 from commands to flags"; GATE-23 `allow_abbrev=False`; SEAM followup abbreviation guard | UX-CLI-11 already covers flags. VAL-24 is retired as a rule. Its row becomes "UX-CLI-11 owns this. Under argparse, set `allow_abbrev=False` on every `ArgumentParser(` and `add_parser(`; probe the shortest unique prefix of each long flag." GATE-23 cites UX-CLI-11. |
| S20 | UX-CLI-07 (one verb per meaning per level, SHOULD) | CMD-07 (MUST, family-wide) | CMD-07 drops to SHOULD and cites UX-CLI-07. A family-wide extension of a SHOULD row cannot be stricter than its base. |
| S21 | UX-CLI-02 (`-h` never another flag), UX-CLI-08 (`-V` SHOULD) | VOC-05 restates both | VOC-05 becomes: "`-h` and `-V` follow UX-CLI-02 and UX-CLI-08. Bind `-v` only to a value-less, countable `--verbose`, never to `--version`." It stays MUST (held-out CLI W6: npm `ls -v` prints the version). |
| S22 | UX-CLI-12 ("No short flag names a different long flag below the root") | VOC-04 tool-local half; VOC R14 keeps ocx `-g` exempt while ocx root flags are root-only | VOC-04a becomes a pointer to UX-CLI-12. R14's exemption is void: `-g` on `--group` is a UX-CLI-12 finding today, and its fix follows AEVO-02. |
| S23 | UX-CLI-08 (`--version` flag), UX-CLI-12 (globals after the subcommand), with no exemption path in ux-cli | GATE-05/06 offers `[[pin]]` rows for "no `--version` flag, root-only global flags" | Shipped rows stand. Append to GATE-05: "`exemptions.toml` suppresses findings of the ARGS, JDOC, JSCH, SEAM, FAM-VOC and FAM-GATE prefixes only. A UX-CLI, UX-ACT, UX-TEXT, UX-AGENT or language-set finding is not exemptible here; it goes to that skill's 'Ask the owner' list." Remove the two ux-cli examples from GATE-06. ocx's missing `--version` and root-only globals remain findings. |
| S24 | UX-ACT-13 (dry run refuses with the real run's code; `would VERB TARGET`) | VOC-08, CMD-20 | Per X20 and D11. |
| S25 | CLI-09 / GO-CLI-09 (bypass `--yes`/`--no-input`), UX-ACT-17 (`--yes` only where a command prompts) | VOC-23 (followup: `--no-input` on every prompting command, never merged with `--yes`) | Compatible narrowing. VOC-23 enters as SHOULD and cites CLI-09, GO-CLI-09 and UX-ACT-17. No shipped edit. |
| S26 | UX-TEXT-05 (`error: WHAT`, then `note:` lines, last line `help:`) | AEVO-08 "`error: <old> was removed in <X.Y.Z>; use <new>`" | Rewrite AEVO-08 (section 7): `error: <old> was removed in <X.Y.Z>`, then a last line `help: use <new>` or `help: no replacement (<reason>)`. The AEVO-06 `warning:` line is not a diagnostic and stays one line. |
| S27 | UX-TEXT-12 (never invent an error code) | SHAPE-26 `detail` slugs (581 in ocx) | Compatible. Append to SHAPE-26: "A `detail` slug is a machine field. It is never printed as a code in human-mode text (UX-TEXT-12)." |
| S28 | CLI-07 / UX-CLI-20 (colour decided per stream), CLI-08 (no progress in machine mode) | SEAM-23 (no ESC in JSON unless `--color always`) | Compatible: machine mode resolves `auto` to off, as CLI-08 does for progress. SEAM-23 cites CLI-07. |
| S29 | CLI-13 / GO-CLI-14 (tool env vars prefixed) | SEAM-01 | SEAM-01 cites both and owns only the derivation rule. |
| S30 | CLI-15 / GO-CLI-15 (flags > env > project > user > system, SHOULD) | SEAM-10 (MUST, adds the explicit-file layer) | SEAM-10 drops to SHOULD, cites CLI-15 and GO-CLI-15, and owns only the explicit-file layer, the exceptions table and provenance. |
| S31 | CLI-15 (layer config values in before clap parses) | SEAM-11 (no parser default, no parser env binding, one resolver) | Compatible on outcome. Append to SEAM-11: "Whichever mechanism CLI-15 uses, no flag with a conflict partner carries a parser `env =` binding (SEAM-08)." |
| S32 | DATA-FMT-01 (on-disk struct's literal first field `version`) | JEVO-01 marker `schema_version`; proposed edit C3 to DATA-FMT-01 | No shipped edit, and C3 is withdrawn. JEVO-01 adds: "In Rust, the DATA-FMT-01 `version` field carries `#[serde(rename = \"schema_version\")]`." The struct field and the wire key are separate names, so both rules hold. |
| S33 | DATA-FMT-02/03 (probe the version first; refuse a newer one, naming it and saying upgrade) | JEVO-23 restates the probe | JEVO-23 cites DATA-FMT-02/03 and keeps, as SHOULD, the unknown-member clause (refuse unless the reader round-trips it). |
| S34 | DATA-FMT-04 (strict or tolerant, declared per type) | JEVO-19 (document classes) | JEVO-19 cites DATA-FMT-04 as the Rust mechanism of its class decision. |
| S35 | DATA-DET-03 (`.sort_keys()`), SW-CLI-29 ("with sorted keys") | SHAPE-18, JEVO-01 "`schema_version` first" | Per X17. No shipped edit. |
| S36 | DATA-DET-01/04 | SHAPE-05, SHAPE-18 | Already cited. No change. |
| S37 | code-docs SRF-03 (what text rendering into tool lists and schemas may contain) | JSCH-15 restates it for schema descriptions | JSCH-15 becomes a pointer: "SRF-03 applies to every `description`." The schema lint runs SRF-03 over descriptions with held-out SCH D3's regex. |
| S38 | UX-CLI-10 (no install hint from a typo) | CMD-23 (followup) repeats the clause | CMD-23 already cites it. No change. |
| S39 | EXIT-04 (1 only as the fall-through) | CMD-15 "1 in 0/1/2 tools" | Compatible: the 1 applies only to Python scripts on the 0/1/2 table (GATE-23). No change. |

## Held-out verdicts

Each item is addressed to its owning topic. "Replace" gives the exact text. Items marked "adopt" take the held-out report's proposed text verbatim.

### Held-out CLI (cli-arguments.md)

False positives:

| Item | Rule | Decision |
|---|---|---|
| FP1 | VAL-01 | Add exception: "The `--x false` form is a MUST only on a command with no free operand slot; elsewhere help must not render the switch as `[=true\|false]`." |
| FP2 | VAL-10 | Keep. Add: "Existing flags that ship a space-separated optional value pass only through a FAM-GATE-05 exemption row." |
| FP3 | VAL-12 | Add exception: "or a fixed arity N>1 whose help line names every element, in any framework." |
| FP4 | CMD-01 | Add exception: the pinned intrinsic-pair categories gain "program plus inputs", "subject plus optional placement" and "revision then pathspec behind `--`". |
| FP5 | CMD-06 | Soften to SHOULD. A forbidden synonym on a new leaf is red through the GATE-04 baseline diff. A first-run leaf outside the registry is INFO. |
| FP6 | VOC-02 | Keep. Add: "Foreign precedent (cargo `install --version`) is an exemption row, never a rename." |
| FP7 | VOC-03 | Scope per G1. Delete `--user` from `--global`'s forbid list. |
| FP8 | VOC-04 | Split: 04a becomes a pointer to UX-CLI-12 (S22). 04b (registry binding) becomes SHOULD, family tools only. |
| FP9 | VOC-08 | Delete the rule (D11). UX-ACT-13 already gives the dry run the real run's code. |
| FP10 | VOC-14, 15, 17 | Scope per G1. Borrowed formats go to the JDOC-NAME ledger as one whole-document line. |
| FP11 | SEAM-01 | Adopt U10 (below). |
| FP12 | SEAM-05 | Adopt U9 (below), which lists presence-class variables with their documented semantics. |
| FP13 | SEAM-10 | Keep the order as a pinned house decision. Cargo's `--config` ranking is recorded as a foreign deviation, not a defect. |
| FP14 | SEAM-20 | Scope per G1. A foreign tool's hit is INFO. |
| FP15 | SEAM-22 | Rejected in favour of X6. A foreign `--json <fields>` is INFO under G1. |
| Eight SHOULDs that no tool follows (VAL-07, 16, 18; CMD-11; SEAM-06, 14, 16, 18) | various | Keep them as pinned house rows at their current severity. Skill text cites no industry practice for them. A new rule that no foreign tool follows yet is expected, not evidence against the rule. |

Unclear rules:

| Item | Rule | Decision |
|---|---|---|
| U1 | VAL-08 | Replace "in the first sentence of one member's help" with "for a pair rendered as one row (`--[no-]x`), that row states the default once; for two rows, exactly one of them does." |
| U2 | VAL-23 | Adopt as the replacement rule text: "A value-taking flag must not consume a next argument that is a declared flag (clap default; getopt-style parsers must check). Probe: `<cmd> --valued-flag --known-switch`; fail when the switch is eaten as the value and no usage error follows." |
| U3 | CMD-02 | Adopt the roles text (subject, destination, context). The row drops to SHOULD (section 5). |
| U4 | CMD-09 | Adopt: add a `gloss` column to the verb registry, and use the first-word test as written. |
| U5 | CMD-12 | Adopt: "The inverse's operands are a prefix of its partner's operands: same names, same order. Extra partner operands are creation data." |
| U6 | CMD-14 | Replace per X16. |
| U7 | CMD-15 / VOC-08 | Replace "the tool's drift code" in CMD-15 with "the code the stability document declares for pending work (pinned: 65 in sysexits tools, 1 otherwise). A tool that declares none gets a finding on the missing declaration, not on the number." VOC-08 is deleted. |
| U8 | VOC-16 | Replace per X12. |
| U9 | SEAM-05 | Adopt: "Every env var in the env table. Boolean and enum vars fail on an unknown value. List, path and spec vars fail on a malformed value by the same rule (non-zero exit naming the variable). A presence-class var is allowed only when listed with its documented semantics." |
| U10 | SEAM-01 | Adopt: "Derive from the config key path when the tool has sectioned config (`term.color` becomes `PREFIX_TERM_COLOR`); otherwise from the long flag. List both flag-to-key and key-to-env deviations." |
| Wording: VAL-01 | VAL-01 | Covered by FP1. |
| Wording: VAL-17 | VAL-17 | Add: "A value containing a space is a finding, with no exemption path." |
| Wording: SEAM-04/06 | SEAM-04, 06 | Add: "`0` on a `_NO_` variable is falsy and leaves the feature on." |
| Wording: VOC-12 | VOC-12 | Add: "Type-name value names (`string`, `int`, `file`) are allowed only for a tool whose framework cannot set a value name, recorded in its exemption row." |
| Wording: CMD-06 `fetch` | CMD-06 registry | Delete `fetch` from `show`'s forbidden list. It stays under `push`/`pull` ("download"). |

New failure classes:

| Item | Decision |
|---|---|
| NC1 invalid or unmatched filter gives an empty success | New rule **ARGS-VAL-33 (MUST)**: "Parse every filter, instant and pattern value before the query runs. An instant flag (`--since`, `--until`, `--before`, `--after`, `--expires`) accepts RFC 3339 (JDOC-NAME-12) or an ARGS-VAL-18 duration read as 'ago', and nothing else. An invalid value exits with the runtime's usage code naming the flag. A valid filter that matches nothing exits 0 with an empty result (JDOC-SHAPE-12) and says so on stderr in plain mode." Probe: `--since=banana` gives the usage class with the flag named; `--since=2999-01-01T00:00:00Z` gives exit 0 and `items: []`. |
| NC2 surplus operands ignored | New rule **ARGS-CMD-24 (MUST)**: "Declare every command's operand arity. A command with no operand rejects any operand, and a command with N operands rejects operand N+1, with the runtime's usage code and a message naming the surplus token (commander `.allowExcessArguments(false)`; clap and argparse reject by default)." Probe: `<cmd> zz-surplus` gives the usage class, and stderr contains `zz-surplus`. |
| NC3 option and operand interleaving varies | New rule **ARGS-VAL-34 (SHOULD)**: "Accept options before and after operands on every command, except after `--` and on a passthrough command (ARGS-VAL-22). Where the framework cannot, the Usage line shows the required order." Probe: `<cmd> <operand> --switch` and `<cmd> --switch <operand>` give the same outcome. |
| NC4 one rejection class, several exit codes | Extend VOC-10's probe to five rejection paths (unknown flag, bad flag value, bad env value, unknown command, missing operand). All must exit one usage-class code, or the config-error code for the env path. Not a new rule (UX-AGENT-10 already says "same cause, same class and exit"). |
| NC5 usage numbers mean other things in foreign tools | Add to VOC-10: "Class branching applies to family binaries. For a foreign tool, a wrapper keys on `(tool, code)` from a table." |
| NC6 `--no-` prefix on a valued flag | Add to VAL-03: "A flag named `--no-<x>` is a switch. It never takes a value." |
| NC7 flags re-type operands | Absorbed into CMD-14 (X16, "how operands are read"). |

Dead checks:

| Item | Decision |
|---|---|
| D1 parse-error pattern list | Replace the ARGS-VAL shared caveat: a rejection is the usage-class exit with an empty stdout. The pattern list only locates the flag name, and it gains the eight wordings the report lists. |
| D2 VAL-01 `--sw true` probe | Run the third form only on commands with no operand slot (FP1). |
| D3 VAL-24 drop-last-char probe | Probe the shortest unique prefix of each long flag. The probe moves under the UX-CLI-11 pointer (S19). |
| D4 default regex | Replace with `\(default[: )]\|\[default:` in VAL-08 and VAL-19. |
| D5 `Commands:` walk | Per-framework help adapters belong to GATE-30. A walker never treats a help exit code as failure (GATE-28). |
| D6 possible-values wording | VAL-17's probe matches `possible values\|valid values\|choose from\|Must be one of`, or any error naming at least two valid values. |
| D7 alias discovery | State in CMD-13 and AEVO-07/13 that alias discovery is source-parse only (P5). Tools that publish an alias list also get a "run every listed alias" probe. |
| D8 CMD-05 P6 | Without a native dump, print `did-not-run: ARGS-CMD-05 (relations)` per GATE-02. |
| D9 SEAM-14/18/20 probes | Add an `absent` verdict: INFO for a foreign tool, and a finding for a family tool whose registry lists the surface. |
| D10 AEVO diff rows | GATE-12 gains an audit mode `--old-bin <path>` that dumps a second binary as the baseline. |

### Held-out DOC (json-documents.md)

False positives:

| Item | Rule | Decision |
|---|---|---|
| F1 | SHAPE-17 | SHAPE-17 drops to SHOULD (section 5). Replace the indentation clause with "2-space indented for a document up to 64 KiB; compact allowed above, chosen by size, never by TTY." The trailing newline and no-BOM clauses stay, and GATE-08 checks them. |
| F2 | NAME-01/03 | G1: a document declared in `vocabulary.toml` as a mirror of an upstream model is exempt as a whole. |
| F3 | SHAPE-20 | Replace per X4. |
| F4 | SHAPE-01 | Scope to new documents. A legacy bare-array root follows JEVO-10 as rewritten in S9. |
| F5 | NAME-15 | Replace per X5. |
| F6 | SEAM-22 | Replace per X6. |
| F7 | SEAM-23 | SEAM-23 stands per X3. |

Unclear rules:

| Item | Rule | Decision |
|---|---|---|
| U1 | NAME-01 | Adopt U1's replacement text (data-map pointers from the registry or schema; map-key candidates reported, not failed). |
| U2 | NAME-09 | Adopt U2's replacement text (keys that can contain `/`, `.`, `@` or `~` become an array of objects with `name`). |
| U3 | SHAPE-09 / NAME-10 | Adopt: "Emit every boolean as the JSON literal `true` or `false`, never as the strings `\"true\"`/`\"false\"` or as 0/1." NAME-31 (below) enforces it. |
| U4 | SHAPE-17 / SEAM-23 | Decided by X3. |
| U5 | SHAPE-18 / NAME-07 | Decided by X17. |
| U6 | SHAPE-19 | Adopt U6's replacement text ("with no input change between the runs"; cache-state fields volatile). |
| U7 | SHAPE-02 | Adopt: "A command whose output mode is `report` and whose primary result is one homogeneous sequence of records." |
| U8 | NAME-25 | Adopt: "declared machine-local in the schema description, or in the `vocabulary.toml` entry for the document when no schema is published." |
| U9 | SHAPE-12 | Adopt: "An exact name or exact version names an entity; a range, glob or filter describes a set, and an empty set is `items: []` exit 0." |
| U10 | SHAPE-20 / SEAM-17 / NAME-25 | Decided by X4. |
| U11 | SHAPE-10 | Adopt U11's replacement text (a legitimately empty value is a value), plus X19. |
| U12 | NAME-15 / SEAM-27 | Decided by X5. |
| U13 | SHAPE-04, 05, JEVO-04, 10 | Adopt: "N/A for a tool that publishes no machine-readable description. The family gate requires one before the tool joins the family." |
| U14 | SEAM-22 / 24 | Decided by X6, plus "`-o` is reserved for `--output <path>`; a tool that cannot spend it says so in `vocabulary.toml`." |

New failure classes:

| Item | Decision |
|---|---|
| C1 root type depends on the match count | Already forbidden by SHAPE-01 (object root) together with SHAPE-02 (`items`). Add to SHAPE-01's verification: run each list or lookup command with 0-, 1- and N-match fixtures, and compare root type and key set. No new rule. |
| C2 scalar type coercion; one key with two types | New rule **JDOC-NAME-31 (MUST)**: "Give each key one JSON type and one value grammar in every document of the tool. A boolean is the literal `true` or `false`, a count is an integer, and neither is ever the string `\"true\"`, `\"0\"` or `\"N/A\"`. A reference-shaped value matches its one `$def` pattern (JDOC-NAME-23) in every sample, with no shorthand that depends on context (cwd, directory name, uniqueness)." Verification: build a type table per key path across all captured samples, where a size above 1 is a finding, and check each reference-shaped key's values against its pattern. Needs held-out DOC C5's fixture pair. |
| C3 composite value packed in a string | New rule **JDOC-NAME-32 (SHOULD)**: "Never encode a map, list or record inside a delimited string (`k=v,k=v`, `name <email>`, `a, b`). Use an object or array." Verification: held-out DOC C3's two regexes, plus the JUDGE "would a value containing the delimiter break this?" |
| C4 undeclared dual emit | JEVO-08 owns retiring a key. Add to its verification: sibling keys whose values are equal after normalisation (strip an `algorithm=` prefix, case, separators) are a finding unless one carries `deprecated: true`. No new rule. |
| C5 one field, two grammars by hidden state | Folded into JDOC-NAME-31. |
| C6 flag-conditional key set | Folded into CMD-14 (X16). Add held-out DOC C6's differential run (`cmd` against `cmd <flag>`, compare key sets) to CMD-14's verification. |
| C7 optional escapes | Add to SHAPE-17: "Escape only `\"`, `\\` and control characters; `<`, `>`, `&` and non-ASCII appear literally (`ensure_ascii=False`; Go `SetEscapeHTML(false)`)." |

Dead checks:

| Item | Decision |
|---|---|
| D1 NAME-15 unanchored regex | Adopt held-out DOC D1's segment-anchored regex. |
| D2 NAME-12 instant detection | Adopt held-out DOC D2's key and shape triggers. |
| D3 NAME-02 normalisation | Strip `.` too. |
| D4 NAME-24/22 `sha512-` | NAME-24 is dropped (section 5). Add `^sha\d+-` to NAME-22's reject list. |
| D5 NAME-22 key trigger | Add the key trigger `(^\|_)(sha\d*\|shasum\|hash\|checksum\|integrity)$`, so the key name decides, not the hex length. |
| D6 cells needing a CLI description | Generate a fallback surface dump from `--help` (GATE-01). Otherwise N/A per U13. |
| D7 NAME-26 U+FFFD | Also flag U+FFFD in any string value. |
| D8 SHAPE-19 three-run probe | Touch an input between runs, or declare cache-state fields volatile. |
| D9 `script` probe hangs | Every pty probe (SHAPE-17, SEAM-23) runs `timeout 30 script -qec '<cmd> 2>/dev/null' /dev/null </dev/null` with `GH_PAGER=cat PAGER=cat`. A timeout is a SEAM-23 finding. |
| D10 SHAPE-08 probe crashes on empty stdout | Parse first. Empty or non-JSON stdout is the finding "empty output" (SHAPE-01, SHAPE-08). |

### Held-out SCH (json-schemas.md)

False positives:

| Item | Rule | Decision |
|---|---|---|
| FP1 | JSCH-01 | Add exception: "A schema bound to a registry that requires another draft (SchemaStore: draft-07) is exempt when `vocabulary.toml` records the profile. The 2020-12 primary exists only if the owner publishes both." |
| FP2 | JSCH-02 | Scope to schemas the adopter publishes (G1). The rationale line states that borrowed schemas are exempt through the registry. |
| FP3 | JSCH-03 | Add: "Class A and A' editor schemas keep their URL and record the supported tool-release range in `$comment`." |
| FP4 | JSCH-08 | Split authored input into `input-strict` (one reader version, closed) and `input-fleet` (an editor schema read across versions: open, with strictness from a separate lint profile; class A', JEVO-22). |
| FP5 | JSCH-08, JEVO-15, JEVO-16 | Add to JSCH-08 (owner, D14) and JEVO-16: "exempt when the marker bumps on every additive change and the schema declares an extension slot." |
| FP6 | JSCH-09 | Replace the finding condition with: "a branch with `additionalProperties:false` is a finding when another branch of the same `allOf` declares `properties` or a `$ref` to an object." |
| FP7 | JSCH-10 | Replace with: "TOML sources contain no null. YAML sources contain null only at pointers `vocabulary.toml` lists. The generator post-pass strips `default: null` together with the null arm." |
| FP8 | JSCH-11 | Drops to SHOULD. Apply (a) inert formats are only `uint*` and invented values, while OpenAPI numeric formats that Ajv enforces are allowed; (b) the pattern check runs only for formats on the registry's `safety` list; (c) registry values the pinned validator cannot compile are marked unsupported. |
| FP9 | JSCH-13 | Drops to SHOULD. Replace with: "The scaffolder writes `#:schema`. If the loader rejects a `$schema` key, never write it (MUST NOT); if the loader ignores it, do not write it (SHOULD NOT)." |
| FP10 | NAME-01/03 | Per G1 and F2. |
| FP11 | JEVO-02 | Drops to SHOULD. Add: "or the borrowed standard's own published value, pinned by `const` (draft-06 and later) or a one-member `enum`." |
| FP12 | SHAPE-08/09 | Add: "required in the writer (closed) schema, or on the ledger. The published reader schema may keep it optional." |

Unclear rules:

| Item | Rule | Decision |
|---|---|---|
| 1 | JSCH-08 public-wire | Adopt: a protocol schema published for third-party implementers is class `public-wire`, open at extension slots and closed elsewhere. |
| 2 | JSCH-08 class A' | Decided by FP4. |
| 3 | JSCH-02 kind without a registry | Adopt: "`<kind>` equals the registry kind; with no registry, the lowercase hyphenated document name." |
| 4 | JSCH-03 borrowed marker | Folded into X9's "major component" clause. |
| 5 | JSCH-10 YAML | Decided by FP7. |
| 6 | JSCH-11 lint against rule text | Decided by FP8(b). |
| 7 | JSCH-12 prefix regex and vocabulary | Adopt the regex `^x-[a-z0-9]+(-\|$)`, and "the vocabulary of the declared `$schema` dialect". |
| 8 | JSCH-12 Ajv flags | Adopt: "Ajv `strict:true` of the declared dialect with ajv-formats added, and `strictTypes`/`strictRequired` set to `false`; the check reports unknown keywords only." |
| 9 | JSCH-13 `init` | Adopt: "run the scaffolder if the tool has one; else assert only that the loader's reaction to a `$schema` key is documented." |
| 10 | JSCH-14 flat enum | Adopt: "every property, and every `oneOf`/`anyOf` member that carries `const` or `enum`; a flat `enum` is described by its property." |
| 11 | JSCH-16 | Adopt: "with the description plus the `default`, `minimum`, `maximum`, `format` and `enum` keywords of the node." |
| 12 | JEVO-01 hand-written configs | Adopt: "every machine-written document; a hand-written config is classified by JDOC-EVO-19 and carries a marker only in class B." |
| 13 | NAME-08 plurality | Adopt: the DET cell is the suffix regex `(_list\|_array\|List\|Array)$`, and plurality moves to JUDGE. |
| 14 | SHAPE-08 | Decided by FP12. |
| 15 | SEAM-03 against SEAM-04 | Decided by X7. |
| 16 | JSCH-09 | Decided by FP6. |
| 17 | JSCH-04 redirects | Adopt: "follow redirects with `-L`; require the final status 200 and, when the final URL differs from `$id`, a registry line naming the canonical host." |
| 18 | JEVO-08 deprecation prefix | Adopt: "`deprecated: true` plus a description matching `(?i)^\[?deprecated\]?[:.]? .*(use\|instead)`." |

New failure classes:

| Item | Decision |
|---|---|
| 1 default or const contradicts its node | Extend JSCH-17: "Every `default`, `const` and example validates against its own node." Not a new rule. |
| 2 vacuous root | New rule **JSCH-22 (MUST)**: "A published schema's root constrains the instance. It has `type`, `properties`, `$ref`, or a `oneOf`/`anyOf`. A definitions-only file names its entry pointers in a root `$comment` and is never used as a root schema." Verification: validate `null`, `\"x\"` and `{\"zz\":1}` against the root. All three passing is a finding. |
| 3 unresolvable external `$ref` | New rule **JSCH-23 (SHOULD)**: "Every `$ref` resolves without the publisher's private resolver: local, an absolute URI answering 200 under `-L`, or bundled at build. An MCP `inputSchema` or `outputSchema` contains no absolute-URI `$ref` (MCP 2026-07-28)." This absorbs followup N3. |
| 4 deprecation in prose only | Extend JEVO-08 in the reverse direction: "a description that starts with a deprecation marker requires `deprecated: true`." Not a new rule. |
| 5 enum members equal after normalisation | New rule **JSCH-24 (SHOULD)**: "No two members of one `enum` are equal after lowercasing and removing `-`, `_` and spaces, unless `vocabulary.toml` records the alias pair." |
| 6 identity fields disagree | Extend JSCH-04: "The version token in `title`, `$id`, the served path and the marker's `const` agree." Not a new rule. |

Dead checks:

| Item | Decision |
|---|---|
| D1 JSCH-12 Ajv cell | Replace with the U8 invocation, matched to the declared dialect. |
| D2 JSCH-04 curl without `-L` | Add `-L` (U17). |
| D3 JSCH-15 regex | JSCH-15 becomes a pointer to SRF-03 (S37). The schema-description run uses the regex ``\[`[^`\]]*`\](?!\()\|crate::\|non_exhaustive\|#\[(derive\|serde\|schemars)``. |
| D4 JSCH-09 cell | Replace per FP6. |
| D5 JEVO-02 on draft-04 | Covered by FP11's one-member `enum` branch. |
| D6 JSCH-13 `init` | Replace per U9. |
| D7 JSCH-05 grep | Add `SchemaSettings::draft07\(` and `into_root_schema_for` to the grep. |
| D8 registry-dependent cells | Print `did-not-run: <RULE> (registry)` per GATE-02 when a foreign schema has no registry. |
| D9 judgment cells without a threshold | A JUDGE row reports `unverified: reading heuristic` (the ux-cli and ux-agent-interfaces convention) and never counts toward a DET pass rate. |

## MUST budget

Counted as MUST: any row whose severity is MUST, including "MUST, pinned" and "MUST where ...". Before = wave-1 rulesets. Followup = MUST candidates the 2026-12-11 followups proposed. After = this file's decisions, including the held-out additions.

| Topic | Wave 1 | Followup MUST candidates | After | Kept as MUST (after) | Demoted to SHOULD, merged or pointer |
|---|---|---|---|---|---|
| ARGS-VAL | 9 | 2 (VAL-28, VAL-29) | 9 | 01, 10, 12, 14, 21, 22, 26, 29, 33 (new) | 02 SHOULD; 24 pointer to UX-CLI-11; 28 enters as SHOULD |
| ARGS-CMD | 6 | 1 (CMD-23) | 5 | 01, 15, 17, 23, 24 (new) | 02, 06, 07 SHOULD |
| ARGS-EVO | 9 | 0 | 8 | 01, 02, 03, 04, 05, 06, 08, 09 | 07 SHOULD |
| JDOC-NAME | 9 | 2 (NAME-18 raise, NAME-27) | 9 | 01 (with 03 merged), 06, 12, 15, 17, 20, 22, 27, 31 (new) | 02 SHOULD; 03 merged; 18 stays SHOULD (raise refused, 17 already bounds samples) |
| JDOC-SHAPE | 19 | 3 (33, 34, 35) | 8 | 01, 06 (with 07 merged), 09, 12, 22, 23, 25 (with 28 merged), 29 | 05, 08, 11, 15, 17, 18, 19, 26 SHOULD; 20 loses its MUST clause; 27 pointer plus SHOULD remainder; 33 and 34 not minted; 35 enters as SHOULD |
| JDOC-EVO | 12 | 4 (25, 26, 29, 30) | 8 | 01, 05, 06, 13, 14, 16, 17, 20 | 02, 19, 23 SHOULD; 15 pointer; 25 and 26 not minted; 29 and 30 enter as SHOULD |
| JSCH | 13 | 0 | 9 | 01, 02, 03, 06, 08, 09, 10, 18, 22 (new) | 04, 05, 07, 11, 13 SHOULD |
| SEAM | 9 | 0 (SEAM-29/30 unlabelled, not minted) | 8 | 01, 05, 08, 15, 20, 22, 23, 26 | 10 SHOULD |
| FAM-VOC | 9 | 0 (21 to 26 unlabelled, entered as SHOULD) | 3 | 02, 03, 05 | 01, 04b, 14, 15 SHOULD; 04a, 08, 17 pointers |
| FAM-GATE | 15 | 6 (surface 24, 26, 28; schema-diff 24, 25, 28) | 8 | 02, 05, 07, 10, 12 (with 13 merged), 14, 16, 23 | 03, 04, 08 (with 09 merged), 11, 18 SHOULD; surface 24 and schema-diff 24/25 merged; surface 26 and 28 and schema-diff 28 (now 34) SHOULD |
| **Total** | **110** | **18 (128 proposed)** | **75** | | |

Each MUST kept above is a correctness rule (argv consumption, silent wrong results, numeric precision, refusal paths), a security rule (VAL-26 child argv, CMD-17/23 external dispatch, SEAM-15 redaction, SEAM-26 exact bytes) or a pinned contract that agents get wrong by copying a neighbour (envelope, marker, `$id`, gates). The demoted rules are consistency, infrastructure or byte-form conventions. Their checks still run and still report. They only stop blocking a merge.

Dropped as model common knowledge (deleted, numbers retired, not reused):

| ID | Reason |
|---|---|
| ARGS-VAL-09 | "Never mark a switch `required`" is framework-level common sense, and no audit measured it. |
| ARGS-VAL-25 | "`-` means stdin, say so" is a POSIX convention that every model applies unprompted. |
| JDOC-NAME-04 | `#[serde(rename_all = ...)]` is the standard serde mechanism behind NAME-01. It is kept as a one-line note there. |
| JDOC-NAME-07 | Discriminator first (CONSIDER) has no consumer value and conflicts with sorted serializers (X17). |
| JDOC-NAME-24 | base64url for embedded binary (CONSIDER) is generic RFC 4648 practice. |
| JSCH-21 | "Constraints in keywords, not prose" is generic schema practice, and it contradicted JSCH-18 (X10). |

Also deleted as a shipped duplicate, not as common knowledge: JSCH-20 (S14) and FAM-VOC-08 (D11).

## Convergence

Failure classes by mechanism across all ten topics. "New" marks a class that the held-out round surfaced and that no wave-1 row caught.

| # | Class | Mechanism | Rules | Check |
|---|---|---|---|---|
| 1 | Cross-tool convention copy | The agent imports the last tool's spelling (`event` tag, kebab enum, `-o json`, `text`, `--project` as `--config`) | NAME-01, 06, 16; SEAM-03, 21, 22; VOC-02, 03, 07, 16; VAL-17; SHAPE-25 | `surface_lint.py` P1 against `vocabulary.toml`; `json_sample_lint.py` and `schema_lint.py` case and key lint |
| 2 | Trusted framework default | clap exit 2, argparse abbreviation, serde `null`, `ensure_ascii=True`, Go nil slices, `type=bool`, commander excess arguments | VAL-01, 10; UX-CLI-11; SHAPE-06; NAME-20, 26; CMD-24 | static parse plus `--self-test` planted fixtures |
| 3 | Shortest-code emission | Bare arrays, indent and newline drift, ad hoc finding keys | SHAPE-01, 17, 23; GATE-23 | byte probe; shared `finding.schema.json` |
| 4 | Presence as meaning | Boolean omitted when false, null against absent, `""` sentinel | SHAPE-06, 09, 10; UX-AGENT-09(c) | sample lint; guarded-insert grep |
| 5 | Silent acceptance of invalid input | Env `banana`, unparsed filter, surplus operand, typo key, repeated scalar | SEAM-05; JEVO-20; VAL-16, 19, 33 (new rule); CMD-24 (new rule) | binary probes with planted bad values |
| 6 | Greedy or ambiguous argv consumption | Optional value eats the operand, multi-value flags, `--` taken as a value, a value eats a declared flag | VAL-10, 12, 21, 22, 23, 29 | P1 argv probes |
| 7 | Literal obedience to printed output | The agent runs a hint, an install line or a PATH external | UX-CLI-10; UX-AGENT-13; CMD-17, 23 | planted-binary and `PATH=.` probes |
| 8 | Second-run blindness | Hash order, filesystem walk, timestamps, absolute paths | SHAPE-18, 19, 20; DATA-DET-01 | three-run `cmp` probe; static parse |
| 9 | Silent evolution | Rename without a window, missed bump, enum added to a closed set, meaning change, undeclared dual emit | AEVO-01 to 06, 08, 09; JEVO-05, 06, 08, 16; GATE-12, 16 | baseline diff plus ledger |
| 10 | Reader strictness by reflex | `deny_unknown_fields` on output readers, a tolerant read of authored input | JEVO-14, 17, 20; JSCH-08 | static parse plus `zz_future` fixtures |
| 11 | Mode confusion | Passthrough piped to `jq`, a stream with no end record, report-then-fail misread | SHAPE-04, 22, 29; CMD-14 | killed-stream probe; shape classifier |
| 12 | Layer and precedence confusion | Env `false` counted as present, a private layer order, wrong relative-path base | SEAM-08, 10, 17 | layer-subset matrix probe |
| 13 | Secret and byte leakage | Secrets in config dumps, hashing re-serialised bytes | SEAM-15, 26; UX-AGENT-14; SHAPE-35 | canary probe; digest round-trip |
| 14 | Schema-as-contract drift | draft-07 copied, unversioned `$id`, null in TOML schemas, `allOf` closure trap, unportable LLM schema | JSCH-01 to 03, 06, 08 to 10, 18 | `schema_lint.py`; golden diff |
| 15 | A check that cannot fail | Validator exit 0 read as a verdict, did-not-run reported as pass, raw-sample case regex | GATE-02, 07, 10 | `--self-test` with known-bad inputs |
| 16 | Numeric and temporal encoding | Above 2^53, NaN, `-0`, unitless durations, offsets other than `Z` | NAME-12, 15, 17, 20, 27 | token-level sample lint |
| 17 | **New:** shape depends on data or flags | Root type or key set changes with the match count or with an innocuous flag | SHAPE-01, 02; CMD-14 (extended) | 0/1/N fixtures; flag-on/flag-off key-set diff |
| 18 | **New:** value type or grammar instability | Booleans and counts as strings, one key with two types, context-dependent shorthand, packed composites | NAME-31 (new MUST), NAME-32 (new SHOULD) | per-key type table across samples; per-key pattern check |
| 19 | **New:** operand grammar changed by position or flag | Interleaving rules differ per command; `-f` and `--args` re-type operands | VAL-34 (new); CMD-14 (extended) | order-swap probe; operand re-type probe |
| 20 | **New:** schema self-inconsistency | Default or const invalid against its own node, vacuous root, unresolvable `$ref`, aliased enum members, disagreeing identity fields | JSCH-04, 17 (extended); JSCH-22 (new MUST); JSCH-23, 24 (new SHOULD) | self-validation of annotations; three-instance vacuity probe; offline `$ref` resolution |

**Verdict: not converged.** The held-out round added 4 new failure classes (17 to 20) and 4 new MUST rules: ARGS-VAL-33, ARGS-CMD-24, JDOC-NAME-31 and JSCH-22. It also put two existing classes (5 and 9) on instances that no wave-1 row caught.

A further round must cover:

1. **Input acceptance breadth (classes 5 and 19).** Operand arity, filter and instant validation, option interleaving and operand re-typing, probed on held-out tools not used so far (kubectl, terraform, helm, rg, docker, gcloud), and on a commander CLI and a click CLI.
2. **Output type stability (classes 17 and 18).** A per-key type table across commands and fixtures (0/1/N matches, every flag on and off) for the fleet and at least five foreign JSON emitters.
3. **Schema self-consistency (class 20).** Annotation self-validation, vacuous roots, offline `$ref` resolution and identity agreement, over the fleet's generated schemas and at least ten SchemaStore and standards schemas not used in this round.
4. **Stop condition.** The program has converged when a held-out round on a fresh tool set adds no failure class and no MUST rule, and when no MUST row draws a false positive that G1 or an exception clause does not already cover.

## Instructions per topic

Each list is the complete set of edits that the topic's reviser applies to its consolidated file. Apply the followup's own "Effect on the existing ruleset" sharpenings as written, except where this list overrides them. Every topic adds a "Scope" paragraph under its title stating G1.

### cliarg-value-grammar.md (ARGS-VAL)

1. Add the G1 Scope paragraph.
2. VAL-01: add the FP1 exception. Cite PY-CLI-06 for the argparse `type=bool` clause instead of restating it. The P1 `--sw true` probe runs only on commands with no operand slot.
3. VAL-02: severity MUST to SHOULD.
4. VAL-03: append "A flag named `--no-<x>` is a switch. It never takes a value." (NC6)
5. VAL-08: apply the U1 replacement. Default regex becomes `\(default[: )]|\[default:` (also in VAL-19).
6. VAL-09: delete (section 5). Retire the number.
7. VAL-10: add the FP2 exemption sentence.
8. VAL-12: add the FP3 exception.
9. VAL-17: apply the X8 replacement. Add "A value containing a space is a finding, with no exemption path." The probe wording follows CLI D6.
10. VAL-20: delete its last sentence. Add "One value name per flag across the family is FAM-VOC-12."
11. VAL-23: replace the rule text with the U2 text.
12. VAL-24: replace the row with the S19 pointer text. It no longer counts as a rule or a MUST.
13. VAL-25: delete (section 5).
14. VAL-27: apply the followup replacement. Append "Catalog check scripts (FAM-GATE-23, Python 3.11 floor) avoid these features instead of raising `requires-python`."
15. Add VAL-28 (SHOULD for tools, and its example clause as SHOULD), VAL-29 (MUST), VAL-30, 31 and 32 (SHOULD) from the followup.
16. Add VAL-33 (MUST) and VAL-34 (SHOULD) with the texts in "Held-out verdicts".
17. Shared caveat: decide a rejection by the usage-class exit plus empty stdout. The pattern list only names the flag and gains the eight wordings from CLI D1.
18. Verdict 10 and every exit mention: use the G2 phrase.

### cliarg-command-shape.md (ARGS-CMD)

1. Add the G1 Scope paragraph.
2. CMD-01: add the FP4 categories to the pinned intrinsic-pair allowlist.
3. CMD-02: severity MUST to SHOULD. Apply the U3 roles text.
4. CMD-06: severity MUST to SHOULD. A forbidden synonym on a new leaf is red through the GATE-04 baseline diff. An outside-registry first-run hit is INFO. Delete `fetch` from `show`'s forbidden list.
5. CMD-07: severity MUST to SHOULD. Cite UX-CLI-07 as the per-level owner.
6. CMD-09: add the `gloss` column to the verb registry (U4).
7. CMD-12: apply the U5 text.
8. CMD-13: state that alias discovery is source-parse only (CLI D7).
9. CMD-14: replace with the X16 text. Add the DOC C6 differential run and the NC7 operand re-type probe to its verification.
10. CMD-15: apply the U7 text, and apply the followup (an error code differs from the drift code; add the `check_error` fixture).
11. CMD-18: add from the followup with the X13 insertion. Remove `--strict` from its list.
12. CMD-19, 20, 22: add as SHOULD. In CMD-20, replace the `--dry-run` bullet with "`--dry-run` follows UX-ACT-13." (X20)
13. CMD-21: do not mint. Hand its text and P13 probe to FAM-VOC-09 (D12).
14. CMD-23: add as MUST for family tools that dispatch externals. Keep its UX-CLI-10 citation.
15. CMD-24: add as MUST with the NC2 text.
16. P6: print `did-not-run: ARGS-CMD-05 (relations)` without a native dump (CLI D8). The help-walk probes use the GATE-30 adapters (CLI D5).
17. Do not add the SEAM followup's abbreviation guard. UX-CLI-11 owns it (S19).

### cliarg-surface-evolution.md (ARGS-EVO)

1. Add the G1 Scope paragraph.
2. AEVO-06: append the AEVO-19 clause (D17). Do not mint AEVO-19.
3. AEVO-07: severity MUST to SHOULD. Note that alias discovery is source-parse only (CLI D7).
4. AEVO-08: replace the rule text with "Make a retired spelling print `error: <old> was removed in <X.Y.Z>` and a last line `help: use <new>` (or `help: no replacement (<reason>)`) on stderr (UX-TEXT-05), with empty stdout. Exit the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05) for argv, or the config-error code (78) for env or config. Resolve it before typo suggestion and before plugin or external-subcommand dispatch, and keep it for at least 2 releases."
5. AEVO-11: apply the followup (120 days on 0.x; admin tier).
6. AEVO-12 and 13: apply the followup sharpenings.
7. AEVO-15: replace "exit 64 when the offending token is in argv, 78 when it is in env or config" with "the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05) when the offending token is in argv, the config-error code (78) when it is in env or config".
8. Add AEVO-20, 21 and 22 (SHOULD) and AEVO-23 (JUDGE, SHOULD) from the followup.
9. The diff-based rows name GATE-12's `--old-bin` audit mode as their foreign-tool probe (CLI D10).

### jsonspec-naming-and-encoding.md (JDOC-NAME)

1. Add the G1 Scope paragraph, including the whole-document mirror exemption (DOC F2, SCH FP10).
2. NAME-01: merge NAME-03 into it (keys and enum values). Apply the DOC U1 replacement. The verification decides case on schemas per GATE-10. Add a one-line note on `rename_all` (from the dropped NAME-04).
3. NAME-02: severity MUST to SHOULD. The registry is the `[json]` table of `vocabulary.toml` (X18). Normalisation strips `.` too (DOC D3).
4. NAME-03: removed (merged into 01).
5. NAME-04, NAME-07 and NAME-24: delete (section 5).
6. NAME-06: state it is the single owner of the discriminator. SHAPE-22 and FAM-VOC-16 point here.
7. NAME-08: the DET cell becomes the suffix regex `(_list|_array|List|Array)$`, and plurality is JUDGE (SCH U13).
8. NAME-09: apply the DOC U2 replacement.
9. NAME-10: add the DOC U3 clause (JSON literal booleans).
10. NAME-12: apply the DOC D2 detection triggers.
11. NAME-15: append the X5 clause. Use the DOC D1 anchored regex.
12. NAME-17: apply the followup sharpening. The NAME-28 token method becomes its verification (do not mint NAME-28).
13. NAME-18: stays SHOULD. The NAME-29 algorithm becomes its verification (do not mint NAME-29).
14. NAME-20: add the followup's Python emitter recipe and the strict-readable fixture (from SHAPE-33, D8).
15. NAME-22: add `^sha\d+-` to the reject list (DOC D4) and the key trigger (DOC D5).
16. NAME-23: state it owns `$ref` typing for package references (D22).
17. NAME-25: state it owns path classes (X4). Apply the DOC U8 text.
18. NAME-26: also flag U+FFFD (DOC D7). Add the `fsdecode(...).encode("utf-8","backslashreplace")` recipe (from SHAPE-33).
19. Add NAME-27 (MUST for duplicate keys, SHOULD for `-0`) and NAME-30 (JUDGE, SHOULD) from the followup.
20. Add NAME-31 (MUST) and NAME-32 (SHOULD) with the texts in "Held-out verdicts".

### jsonspec-presence-and-document-shape.md (JDOC-SHAPE)

1. Add the G1 Scope paragraph.
2. SHAPE-01: delete the first-key and duplicate-key clauses (pointers to JDOC-EVO-01 and JDOC-NAME-27). Scope to new documents; legacy roots follow JDOC-EVO-10 (S9). Add the 0/1/N fixture to its verification (DOC C1).
3. SHAPE-02: apply the DOC U7 text.
4. SHAPE-04: add the DOC U13 N/A clause. The output modes live in `vocabulary.toml [output_mode]`.
5. SHAPE-05: severity MUST to SHOULD. The declaration is `vocabulary.toml [json.presence]` (X18). Add the U13 clause.
6. SHAPE-06: merge SHAPE-07 into it ("follow the declared presence policy" for both forms).
7. SHAPE-08: severity MUST to SHOULD. Add the SCH FP12 clause. Its probe reports empty or non-JSON stdout as "empty output" (DOC D10).
8. SHAPE-09: add the DOC U3 clause and the SCH FP12 clause.
9. SHAPE-10: apply the DOC U11 text, plus the X19 clause.
10. SHAPE-11: severity MUST to SHOULD. Cite JDOC-EVO-05's bump table.
11. SHAPE-12: apply the DOC U9 text.
12. SHAPE-15: severity MUST to SHOULD.
13. SHAPE-17: severity MUST to SHOULD. Apply the X3 deletion, the DOC F1 size rule, the DOC C7 escape clause and the D8 `ensure_ascii=False` clause. Use the DOC D9 pty probe wrapper.
14. SHAPE-18: severity MUST to SHOULD. Replace with the X17 text.
15. SHAPE-19: severity MUST to SHOULD. Apply the DOC U6 text, the D8 input-touch step and the followup environment matrix.
16. SHAPE-20: apply the X4 replacement and drop "(MUST for check scripts)".
17. SHAPE-22: replace with the X11 text.
18. SHAPE-23: absorb FAM-VOC-17's forbidden location keys and `page_path` (D4).
19. SHAPE-25: merge SHAPE-28 (no `null`). Cite UX-AGENT-09 and the edited CLI-04 and SW-CLI-29 (S1 to S3).
20. SHAPE-26: severity MUST to SHOULD. Replace with the S7 text. Add the S27 sentence. The regex clause cites JDOC-NAME-01.
21. SHAPE-27: becomes "UX-AGENT-09(c) applies" plus the SHOULD remainder (S8). Drop proposal E6.
22. SHAPE-30: apply the G2 phrase and the S17 argparse sentence. Cite UX-AGENT-03.
23. Do not mint SHAPE-33 or SHAPE-34 (D7, D8). Add SHAPE-35 as SHOULD. The "MUST when security-relevant" clause becomes "the ledger names each security-relevant hash site".
24. Replace the "Catalog edits" list (E1 to E7, UX-AGENT-08) with a pointer to section 3 of this file: E1 becomes S2, E2 becomes S1, E3 becomes S3, E4 is deferred (S5), E5 is replaced by the S7 vocabulary map, E6 is dropped (S6), E7 becomes S16, and UX-AGENT-08 gets no edit.

### jsonspec-versioning-and-evolution.md (JDOC-EVO)

1. Add the G1 Scope paragraph.
2. JEVO-01: the name and integer type stay MUST. Position is first in declaration-order mode and exempt under `key_order = "sorted"` (X17). Add the S32 serde rename sentence and the SCH U12 "machine-written" scope.
3. JEVO-02: severity MUST to SHOULD. Add the SCH FP11 borrowed-marker clause.
4. JEVO-08: add the reverse direction (SCH new class 4), the SCH U18 regex and the DOC C4 dual-emit probe.
5. JEVO-10: apply the S9 replacement.
6. JEVO-14: begin "UX-AGENT-05 covers class C readers"; the rule applies to class D (S10).
7. JEVO-15: becomes a pointer to JSCH-08 (D14).
8. JEVO-16: add the SCH FP5 exception.
9. JEVO-18: becomes a pointer to ARGS-VAL-17 and SEAM-05 (D15).
10. JEVO-19: severity MUST to SHOULD. Cite DATA-FMT-04 (S34).
11. JEVO-20: replace "data-error exit (78 on this fleet)" with "config-error exit (78, EX_CONFIG)" (X2).
12. JEVO-23: severity MUST to SHOULD. Cite DATA-FMT-02/03 (S33). Use the 78 wording from X2.
13. JEVO-24: replace with "Every other reader of authored or untrusted JSON uses the FAM-GATE-07 loader" (SHOULD, D7).
14. Do not mint JEVO-25 or 26 (X11). Add JEVO-27 and 28 as SHOULD, with 28's `capabilities` on SHAPE-22's `start` record. Add JEVO-29 as SHOULD, with the X2 wording, and JEVO-30 (JUDGE) and JEVO-31 as SHOULD.
15. Withdraw conflict C3's proposed DATA-FMT-01 edit (S32).

### jsonspec-schema-authoring.md (JSCH)

1. Add the G1 Scope paragraph (schemas the adopter publishes; borrowed schemas exempt by registry line).
2. JSCH-01: add the SCH FP1 exception.
3. JSCH-02: apply the SCH FP2 scope and the U3 kind fallback.
4. JSCH-03: apply the X9 replacement and the SCH FP3 clause. Delete the `ocx.lock` example from the rule and the fleet table.
5. JSCH-04: severity MUST to SHOULD. Add `-L` (U17) and the identity-agreement clause (SCH new class 6).
6. JSCH-05: severity MUST to SHOULD. Extend the grep (SCH D7).
7. JSCH-07: severity MUST to SHOULD.
8. JSCH-08: apply the SCH FP4 split, the U1 `public-wire` class and the FP5 exception. State that it owns the closure rule that JDOC-EVO-15 used to state.
9. JSCH-09: apply the SCH FP6 condition.
10. JSCH-10: apply the SCH FP7 text.
11. JSCH-11: severity MUST to SHOULD. Apply SCH FP8 (a) to (c).
12. JSCH-12: apply the SCH U7 regex and dialect wording and the U8 Ajv invocation (also replaces D1).
13. JSCH-13: severity MUST to SHOULD. Apply the SCH FP9 and U9 texts.
14. JSCH-14: apply the SCH U10 text.
15. JSCH-15: becomes the S37 pointer to SRF-03, with the SCH D3 regex.
16. JSCH-16: apply the SCH U11 text. It reports as `unverified: reading heuristic` (SCH D9).
17. JSCH-17: extend to `default` and `const` (SCH new class 1).
18. JSCH-18: add the followup N1 allowlist and N4 recorded strip. Add "A single allowed value is a one-element `enum`."
19. JSCH-19: add the followup N5 `read_on` date and the 90-day re-check, plus the vendor deviation table.
20. JSCH-20 and JSCH-21: delete (S14, section 5). Retire the numbers.
21. Add JSCH-22 (MUST), JSCH-23 (SHOULD, absorbing N3) and JSCH-24 (SHOULD) with the texts in "Held-out verdicts". Add followup N2 as JSCH-25 (SHOULD): "A tool or response format built for OpenAI sets `strict: true` explicitly."

### clijson-flag-env-config-seam.md (SEAM)

1. Add the G1 Scope paragraph.
2. SEAM-01: apply the CLI U10 text. Cite CLI-13 and GO-CLI-14 (S29).
3. SEAM-04: add the X7 exception and the `0`-is-falsy sentence.
4. SEAM-05: apply the CLI U9 text (covers FP12).
5. SEAM-06: add the `0`-on-`_NO_` sentence.
6. SEAM-07, 09: apply the followup resolver sharpenings.
7. SEAM-08: append the SEAM-29 sentence and four-case probe. The conflict exit uses the G2 phrase. Do not mint SEAM-29.
8. SEAM-10: severity MUST to SHOULD. Cite CLI-15 and GO-CLI-15. Record cargo's `--config` ranking as a foreign deviation (FP13).
9. SEAM-11: apply the followup, and append the S31 sentence.
10. SEAM-13: apply the followup correction (the clap `overrides_with` hint is contradicted).
11. SEAM-14, 18, 20: add the `absent` verdict (CLI D9).
12. SEAM-15: cite UX-AGENT-14.
13. SEAM-17: apply the X4 replacement.
14. SEAM-19: becomes a pointer to FAM-VOC-07 and FAM-VOC-22 (D1).
15. SEAM-20: replace with "Declare `--format <plain|json>` as the one global per UX-AGENT-01, UX-AGENT-02 and CLI-10, with `--json` as its exact alias. When the spellings contradict each other (`--json --format plain`), exit with the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05). When parsing fails, take the output mode from the recovered matches, else from one bounded scan of the exact tokens `--json`, `--format json` and `--format=json` that stops at `--`, never from any other argv scan. A missing or invalid `--format` value alone selects plain. A foreign tool is INFO (G1)." Do not mint SEAM-30.
16. SEAM-22: apply the X6 text. Add the VOC-21 `-o json` probe and message (D13). Add "`-o` is reserved for `--output <path>`" (DOC U14).
17. SEAM-23: state the X3 decision, cite CLI-07 and UX-CLI-20, and use the DOC D9 probe wrapper.
18. SEAM-24: apply the G2 phrase for the unknown-field exit.
19. SEAM-27: append the X5 sentence.

### clijson-family-vocabulary.md (FAM-VOC)

1. Add the G1 Scope paragraph (covers FP7, FP10 and NC5).
2. VOC-01: severity MUST to SHOULD. `vocabulary.toml` holds the X18 tables.
3. VOC-02: add the FP6 sentence.
4. VOC-03: delete `--user` from `--global`'s forbid list.
5. VOC-04: split. 04a becomes a pointer to UX-CLI-12. 04b (registry binding, family tools only) becomes SHOULD. Apply the followup unbinding of `-i`, `-p` and `-l` (ocx keeps `-l` as an exemption row), with `-c` bound-weak.
6. VOC-05: replace with the S21 text (MUST).
7. VOC-07: state it owns `--config` and `--project` and takes SEAM-19's probe (D1).
8. VOC-08: delete the rule. The `--dry-run` and `--check` flag rows cite UX-ACT-13 and ARGS-CMD-15 (D11, X20).
9. VOC-09: absorb CMD-21's text and P13 probe (D12).
10. VOC-10: extend the probe to five rejection paths (NC4). Add the NC5 scope sentence.
11. VOC-11: keep `--strict` (X13).
12. VOC-12: absorb VAL-20's "one value name" clause (D2). Add the type-name sentence (CLI wording fix).
13. VOC-14: severity MUST to SHOULD. Keep only the key name, and cite JDOC-NAME-23 for typing (D22).
14. VOC-15: severity MUST to SHOULD. The value grammar is JDOC-NAME-22.
15. VOC-16: replace with the X12 text.
16. VOC-17: becomes a pointer to JDOC-SHAPE-23 (D4).
17. VOC-18: delete the `schema_version` sentence (pointer to JDOC-EVO-01). Keep the bare-`version` test.
18. Followup: do not mint VOC-21 (D13). Add VOC-22 (owner of `-C/--directory`), VOC-23 (citing CLI-09, GO-CLI-09 and UX-ACT-17), and VOC-24, 25 and 26, all SHOULD. Apply the `--debug`, `--silent`, `-c` and `-n` registry edits as written.
19. R14: rewrite to "the ocx `-g` exemption is void; `--group` loses `-g` through an ARGS-EVO-02 window" (S22). R9 stays.

### clijson-deterministic-checks.md (FAM-GATE)

1. GATE-02: absorb the surface-extraction GATE-24 fidelity-line grammar and the schema-diff GATE-25 rule (UNDECIDABLE is red until ledgered, with the share printed). Add the `absent` verdict for foreign tools (CLI D9) and `did-not-run: <RULE> (registry)` for registry-dependent cells (SCH D8).
2. GATE-03 and GATE-04: severity MUST to SHOULD.
3. GATE-05: append the S23 sentence restricting `exemptions.toml` to the new prefixes.
4. GATE-06: delete the two ux-cli examples (no `--version` flag, root-only globals) (S23).
5. GATE-07: absorb SHAPE-34 (the vendored `strict_loads` in `skills/clijson-reference/checks/` and its 12 planted cases). It is the loader that JDOC-EVO-24 points to (D7).
6. GATE-08: severity MUST to SHOULD. Merge GATE-09. Cite UX-AGENT-03 and JDOC-SHAPE-30.
7. GATE-10: keep MUST. JDOC-NAME-01's verification cites it.
8. GATE-11: severity MUST to SHOULD. The Ajv flags follow JSCH-12.
9. GATE-12: merge GATE-13. Add the `--old-bin` audit mode (CLI D10).
10. GATE-14: absorb schema-diff GATE-24 (`reader = "strict" | "tolerant"`, MUST, pinned).
11. GATE-18: severity MUST to SHOULD.
12. GATE-23: cite UX-CLI-11 (not ARGS-VAL-24) for `allow_abbrev=False`. Add "`--format plain|json` (SEAM-21)", which makes the 14 scripts that use `text` findings.
13. IDs: do not mint GATE-24. Surface-extraction 25 to 31 enter as SHOULD (31 JUDGE), with 26 and 28 demoted from MUST. Schema-diff 26, 27 and 28 become GATE-32, 33 and 34 (SHOULD), and the reader-closure judgment becomes GATE-35 (X14).
14. Shared probe library: the parse-error decision uses the usage-class exit plus empty stdout (CLI D1). Per-framework help adapters live in GATE-30 (CLI D5), and help exit codes are recorded per GATE-28.
