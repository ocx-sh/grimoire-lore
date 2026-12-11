---
title: "Family flag and field glossary: one vocabulary for ocx, grim, their mirrors, indexers and check scripts"
topic: "Family flag and field glossary - What shared glossary of flag names, short letters, field names and domain terms makes a family of tools (ocx, grim, their mirrors, indexers and check scripts) read as one vocabulary, and in what machine-readable form does a repository pin it?"
rule_prefix: FAM-VOC
model: claude-opus-5-5 (opus)
consolidates:
  - clijson-family-vocabulary/flag-and-short-letter-registry.md
  - clijson-family-vocabulary/field-and-term-glossary.md
  - clijson-family-vocabulary/followup-standard-flag-census.md (wave 2)
  - cliarg-command-shape/followup-mode-flags-and-externals.md (ARGS-CMD-21 candidate and probe P13, absorbed into FAM-VOC-09; wave 2)
  - clijson-conflicts.md ("Instructions per topic" for FAM-VOC, and X12, X13, X18, X20, D1 to D5, D11 to D13, D22, S21, S22, S23, S25; wave 2)
grounding:
  - clijson-audit/ocx-argument-surface.md
  - clijson-audit/grim-argument-surface.md
  - clijson-audit/scripts-and-secondary-clis.md
  - clijson-audit/json-output-contracts.md
  - clijson-audit/config-inventory.md
  - clijson-topic-map.md (section 9 and "Proposed artifact set")
  - cliarg-value-grammar.md, cliarg-surface-evolution.md, jsonspec-naming-and-encoding.md (sibling consolidations, read for boundary conflicts)
  - clijson-deterministic-checks/surface-extraction-and-lint.md (exemption contract)
  - clijson-heldout/cli-arguments.md (FP6 to FP10, U7, U8, NC4, NC5, W1, W6, FAM-VOC-12 wording)
  - clijson-heldout/json-schemas.md (FAM-VOC-03, 18, 20 cells on foreign schemas; D9 JUDGE reporting)
date: 2026-12-11
revised: 2026-12-11
---

# Family flag and field glossary

**Scope.** Every rule here binds family tools: the fleet (ocx, grim, ocx-mirror, grim-indexer, indexbot, the catalog check scripts) and any adopter that opts in through `vocabulary.toml`. A foreign tool audited with the same checks gets INFO lines, never findings, because its registered words are the natural words of another domain (cargo `--package`, git `grep --threads`, pip `--user`). A document or schema whose format a third-party spec defines (SARIF, SPDX, CycloneDX, `package.json`, OCI, rustc diagnostics, an upstream object model that a tool mirrors) is exempt as a whole through one whole-document line naming the spec in the JDOC-NAME declarations. It is never exempted key by key. Usage-class branching (FAM-VOC-10) applies to family binaries only.

Sub-artifact shorthand used in citations: **[REG]** = `flag-and-short-letter-registry.md`, **[GLO]** = `field-and-term-glossary.md`, **[CEN]** = `followup-standard-flag-census.md` (wave 2), **[OA]** ocx argument audit, **[GA]** grim argument audit, **[SC]** scripts and secondary CLIs audit, **[JO]** JSON output contracts audit, **[CI]** config inventory, **[TM]** topic map, **[VAL]** / **[EVO]** / **[NAME]** the sibling consolidations ARGS-VAL, ARGS-EVO and JDOC-NAME, **[GATE]** the FAM-GATE surface-extraction dive, **[CMDF]** the ARGS-CMD mode-flags followup, **[CRIT]** `clijson-conflicts.md`, **[HO-CLI]** / **[HO-SCH]** the held-out CLI and schema reports.

## Verdict

1. **The fleet's drift is in meaning, not spelling, so the fix is a registry, not a syntax lint.** Spelling is already clean (ocx 0 non-kebab of 437 flags, grim 0 of 68, scripts 342 of 342 kebab) [OA, GA, SC]. Meaning is not: 11+ long names carry two or more meanings and 13 concepts carry 2 to 6 spellings across six surfaces [REG 1.4, 1.5]; six JSON concepts (package identity, digest, discriminator, finding location, time, version) have several keys [GLO 2].
2. **One file per repository pins the vocabulary: `vocabulary.toml` at the repository root**, TOML, `schema_version = 1`, extending a catalog-shipped base (`extends = ["grimoire-lore:family-vocabulary@1"]`). It holds `[[flag]]`, `[[short]]`, `[[term]]`, `[kind]` and `[exit.usage]`, plus the sibling tables that [CRIT X18] assigns to it: `[json]`, `[json.presence]`, `key_order`, `[[env_exception]]` and `[output_mode]`. Exemptions, the ledger, baselines, `kinds.toml` and the deprecation registry stay in their own files, because each has its own change cadence [CRIT X18]. No JSON derivative is authored or generated.
3. **One long name has one type and one meaning on every command of every family tool.** A registered name carries its registered type. The root `--version` boolean is part of this rule, so no new subcommand declares a valued `--version`. That ban is a family choice, not an ecosystem consensus: cargo `install --version` and helm `install --version` are valued [CEN 19]. A family tool that copies such a foreign precedent records an exemption row; it never renames the root flag.
4. **Short letters are registered or absent, and the registry follows the agents' training priors, not the fleet's history.** Family-bound: `-h` help, `-V` version (root), `-v` verbose (count, no value), `-q` quiet, `-j` jobs, `-o` output path, `-g` global, `-y` yes, `-u` username, `-n` dry-run, `-C` directory. Bound-weak: `-c` tool config. Reserved (a guess is a parse error): `-f`, `-i`, `-l`, `-W`, `-?`. `-p` is no longer family-bound; ocx keeps it as a tool-local row. Every letter in the dangerous tier (`-n`, `-o`, `-i`, `-p`, `-c`, `-l`, `-A`, `-C`) carries a `why` naming its competing meanings [CEN 3].
5. **Canonical spellings with forbidden synonyms:** `--jobs` (0 = all logical cores), `--output` for the primary result, `--root PATH` for a tree, `--repo OWNER/REPO` for a forge slug, `-C/--directory` to change the working directory, `--config` = the tool's own config and `--project` = the project file, `--no-input` (never prompt) apart from `--yes` (answer a prompt), `--locked`/`--frozen` with Cargo semantics, `--self-test`, `--pr-number`. `--debug` is allowed as a trace boolean beside `--verbose`, never instead of it [CEN 4]. `--dry-run` behaviour is UX-ACT-13's and `--check` behaviour is ARGS-CMD-15's; FAM-VOC only registers both names.
6. **JSON keys follow the same table:** `identifier` for a package reference (typing per JDOC-NAME-23), `digest`/`<role>_digest` for a content address (grammar per JDOC-NAME-22), `type` for a variant tag (JDOC-NAME-06), `kind` only for the tool's one declared taxonomy and for `error.kind`, `status` for an outcome, and a qualified `version` wherever an object versions more than one thing. The finding location belongs to JDOC-SHAPE-23 and the shape marker to JDOC-EVO-01. Case, timestamps, durations and byte counts stay with JDOC-NAME.
7. **Usage exit is a class, `{2, 64}`, not a number.** Rust, Go, Node and Swift tools exit 64 (EXIT-03, GO-CLI-05, TS-CLI-01) and argparse exits 2 (PY-CLI-05). The registry records the code per runtime, every rejection path (unknown flag, bad flag value, unknown command, missing operand) exits it, and family callers branch on class membership. Sibling rules cite it with one phrase: "the runtime's usage code (FAM-VOC-10: 64, or 2 under argparse per PY-CLI-05)" [CRIT G2]. Neither language rule is edited.
8. **Divergence passes only through an `exemptions.toml` `[[exemption]]` row with the FAM-GATE-05 contract** (`rule`, `tool`, `pointer`, `reason`, `decision`, optional `expires_on`). A stale row fails, and a row that records migration debt sets `expires_on`. That file suppresses FAM-VOC findings, never UX-CLI, UX-ACT, UX-TEXT, UX-AGENT or language-set findings [CRIT S23]: ocx `-g` on `--group` is a UX-CLI-12 finding today and goes to ux-cli's owner list.
9. **Settled by wave 2** (detail in "Conflicts resolved" and the Revision log): the MUST budget drops from 9 to 3 (02, 03, 05); FAM-VOC-08 is retired in favour of UX-ACT-13 and ARGS-CMD-15; FAM-VOC-17 and FAM-VOC-04a are pointers; `kind` is legal in two places; the 7 hand-parsing Python linters that emit 64 move to argparse and exit 2 (PY-CLI-05 plus FAM-GATE-23, formerly open question 4); one usage number is not adopted (G2, formerly open question 5); ocx `-g` on `--group` is not tied to the globals change and is fixed through an ARGS-EVO-02 window (S22, formerly open question 6).
10. **Documented gaps** (research found no answer to adopt, so the family choice stands as a house decision):
    - **No ecosystem majority exists for `-f`, `-n`, `-o`, `-i`, `-p`, `-l` or `-c`.** `-f` splits 4:4 between force and file, `-n` has 15 meanings, and `-o` splits destination 5 against format 3 [CEN 2, 3]. The bindings in item 4 are house decisions, recorded as such in each `why`.
    - **No tool of 24 ships a machine registry of its own short letters**; kubectl's table is prose [CEN, FAM-VOC-01 row]. The family has no format to copy, so `vocabulary.toml` schema version 1 is its own.
    - **`--timeout` has no grammar majority**: duration string (kubectl, helm, terraform) against seconds (pip, aws, az, curl) [CEN 17]. ARGS-VAL's `30s` stands.
    - **Census blind spots**: GNU option-table rows for `dry-run`, `jobs`, `output`, `verbose`, `version` and `recursive`, gcloud's `-v`, and deno's letters were not verified [CEN contested]. No rule cites them.

### Conflicts resolved

| # | Conflict | Decision and reason |
|---|---|---|
| R1 | Registry file name: [REG] `flag-registry.toml`, [GLO] `family-vocabulary.toml`, [TM] and [NAME] `vocabulary.toml` | **`vocabulary.toml`.** [TM]'s proposed artifact set and the JDOC-NAME probes already read that name. Three names for the vocabulary file would be the very drift this topic forbids. The catalog base is called `family-vocabulary` only as the `extends` target. |
| R2 | [REG] FAMV-25 requires a generated `flag-registry.json` for the TypeScript indexer; [GLO] has no derivative | **No derivative.** The registry's readers are the catalog checkers, which are Python 3.11 stdlib (`tomllib`) per [TM]. No TypeScript program reads the registry, so the derivative adds a file and a sync check for no consumer. Revisit only if a non-Python checker appears. |
| R3 | Exception table: [REG] `[[exception]]` with `adr` and optional `expires`; [GLO] with mandatory `retire`; [GATE] `[[exemption]]` with `decision` and optional `expires_on` | **[GATE]'s `[[exemption]]` contract, unchanged, in `exemptions.toml`** (revised wave 2: wave 1 put the table inside `vocabulary.toml`; [CRIT X18] keeps it a separate file). FAM-GATE owns the exemption mechanism. [GLO]'s fear (the exception table becomes the vocabulary) is met by the stale-row ratchet plus `expires_on` on migration-debt rows. House decisions such as ocx `--frozen` do not expire. |
| R4 | `-f`: [GLO] rule 12 lists `-f` = `--force` as a family pair; [REG] leaves `-f` unassigned | **Reserved, unbound.** The census confirms the split: `-f` is force in cargo install, docker, git and ocx and file in docker, make, rg and tar, plus kubectl `--filename` and helm `--values` [CEN 6]. Fuchsia keeps irreversible actions long-only. A guessed `-f` must fail to parse. |
| R5 | `--project`: [REG] = path to the project file (global); [GLO] = boolean scope selector, path as `--project-dir` | **Path.** ocx ships `--project <PATH>` global with `OCX_PROJECT`/`OCX_NO_PROJECT` [OA class 11]. grim has no boolean `--project`: its only `--project` is `export plugin --project [<PATH>]`, a mode switch with an optional path (`src/command/export.rs:110-121`). Project is the default scope and `-g` already selects global, so a scope boolean would add nothing. |
| R6 | Valued `--version` below the root: [REG] allows it if the type is constant per command path; [GLO] forbids it (use `--package-version` or `name:version`) | **Forbidden for new flags; grim's two are exemptions.** Rule 02 is one type per name, and the root `-V/--version` boolean is the one agents probe. grim moved `publish --tag` to `--version` recently [GA 4.12]; renaming it again would churn callers twice, so the two grim rows (`publish`, `export plugin`) are exemption rows that cite that decision. Wave 2: cargo and helm show valued `--version` is established foreign practice [CEN 19, HO-CLI FP6]; the ban stays a family choice and foreign precedent is an exemption row, never a rename. |
| R7 | `--force`: the audits count 4 meanings in ocx and 4 in grim [OA class 2, GA 4.2]; [REG 1.6] reads all 14 help lines as one meaning | **One meaning, UX-ACT-17's "override a protective refusal"; the effects differ.** No rename. The help-line shape (names what is lost, no consent words) stays UX-ACT-17's rule; FAM-VOC adds only "no short letter" (06). |
| R8 | [REG] rebinds grim `-n` from `--name` to `--dry-run`; [EVO] ARGS-EVO-05 forbids reassigning a short letter within a major line, with all of 0.x as one line | **ARGS-EVO-05 wins.** grim keeps `-n/--name` (on `add` only) as a tool-local exemption until its next major line. The family meaning of `-n` applies to new tools, with a `why` that names no-cache (uv, ruff), namespace (kubectl, helm) and git's five meanings [CEN 7, HO-CLI W1]. |
| R9 | Retired spelling exit: [EVO] ARGS-EVO-08 says 64 for argv; [REG 1.8] says the runtime's usage code, 2 in Python | **The runtime's usage code, read as the `{2, 64}` class.** ARGS-VAL already defers the number to FAM-VOC [VAL verdict 10]. PY-CLI-05 forbids Python from emitting 64. The `[[retired]]` table and the retired-spelling probe in [REG] are dropped here: ARGS-EVO-07 and 08 own them. [CRIT X1/G2] adopted this family-wide. |
| R10 | `--timeout`: [REG 1.11] float seconds with a suffix-free name; [GLO] unit in the key; [VAL] verdict 6 unit in the value (`30s`) | **ARGS-VAL owns flags, JDOC-NAME owns keys.** The flag is `--timeout <DURATION>` with `^[0-9]+(ms|s|m|h|d)$`; the JSON key is `timeout_seconds` (integer). A legacy bare-seconds value documents its unit in help [CEN]. The five scripts' `--timeout 30.0` float is an ARGS-VAL finding. |
| R11 | Byte counts: [GLO] lists both `_size` and `_bytes`; [NAME] verdict 9 picks `_bytes` | **`_bytes`**, with ocx `size` a declared override (JDOC-NAME). Removed from FAM-VOC's suffix table. |
| R12 | `_date`: [GLO] forbids it for instants; [NAME] uses `_date` for a calendar day | **Both hold.** `_date` is legal only for a `YYYY-MM-DD` day; an instant is `_at`. |
| R13 | `--strict`: [SC] reads two meanings (widen MUST to SHOULD in `yt_manifest_check`; advisory scan becomes blocking in `interface_leak`) | **One meaning: promote advisory findings to blocking.** The family default for a check script is "fail on MUST and SHOULD", narrowed by `--must-only`. [CRIT X13] keeps this against ARGS-CMD-18: a verdict command or check script gates by default, and `--strict` selects severity, not a gate. |
| R14 | ocx `-g`: [REG] removes `-g` from `--group`; ocx exempts it ("position disambiguates", `exemptions.toml:5-9`) | **Revised wave 2: the ocx `-g` exemption is void; `--group` loses `-g` through an ARGS-EVO-02 window** [CRIT S22]. `-g` on `--group` violates UX-CLI-12 today, and `exemptions.toml` cannot suppress a UX-CLI finding (S23). |
| R15 | `--registry` value: ocx `index sign` bare host vs `patch publish HOST/PATH` [OA class 2] | **`--registry HOST`; a `HOST/PATH` value is `--repository`.** Matches [GLO 9] (`registry` = OCI host, `RegistryHost` `$def`). |
| R16 | Valued dry run: [CEN] FAM-VOC-02 sharpening spells a Kubernetes-style mode `--dry-run-mode`; [CEN] candidate FAM-VOC-26 allows `--dry-run=client\|server` in a Kubernetes-mirroring tool | **`--dry-run-mode`.** A valued `--dry-run` in one family tool and a boolean in the rest is a FAM-VOC-02 violation by definition. FAM-VOC-26 is minted with the `--dry-run-mode` spelling. |
| R17 | `-i`, `-p`, `-l`: wave 1 bound them to `--identifier`, `--platform`, `--log-level`; [CEN] finds no census support for any of them | **`-i` and `-l` reserved, `-p` unbound.** `-i` is interactive, include, ignore-case or index-url in 9 of 16 measured tools, and `-l` is label or selector in docker, gh, helm and kubectl [CEN 9, 10]. ocx keeps `-i` and `-l`, and ocx-mirror keeps `-l`, through exemption rows until their next major line (ARGS-EVO-05). `-p` has 10 meanings and no `--platform` binding anywhere [CEN 11], so ocx registers it as a tool-local row. |
| R18 | `--yes` forbade `--non-interactive` as a synonym; [CEN 16] and clig.dev treat "answer a prompt" and "never prompt" as two concepts | **Two flags.** `--yes` answers a prompt (UX-ACT-17); `--no-input` never prompts (FAM-VOC-23). `--non-interactive` moves to `--no-input`'s forbidden list. |
| R19 | `--debug`: wave 1 forbade it "for verbosity"; [CEN 4] finds it in 8 of 24 tools as a second, stronger level | **Allowed as a boolean that enables trace output**, distinct from `-v` (more detail) and `--log-level` (threshold). It never replaces `--verbose`. |

## The ruleset

Check class: **DET** names the probe (specs in the next section). **JUDGE** names the reading heuristic and reports `unverified: reading heuristic`, never a DET pass [HO-SCH D9]. **pinned** marks a house default that an adopter may override once, through `vocabulary.toml`. Rules owned elsewhere are not restated: `--json`, `--format` and `-o` destination-only (SEAM-20 to 22), env-name derivation (SEAM-01), retired and deprecated spellings (ARGS-EVO), value grammar (ARGS-VAL), key case, timestamps, durations, byte counts, digest grammar and `$ref` typing (JDOC-NAME), the finding record (JDOC-SHAPE-23), the shape marker (JDOC-EVO-01), the exemption mechanism (FAM-GATE-05), `--force` help text, `--yes` presence and `--dry-run` behaviour (UX-ACT-13, UX-ACT-17), `--check` exit (ARGS-CMD-15), `-h` and `-V` (UX-CLI-02, UX-CLI-08), and one letter per long name within a tool (UX-CLI-12).

| ID | Rule | Rationale (failure prevented) | Verification | Check | Sev |
|---|---|---|---|---|---|
| FAM-VOC-01 | **pinned** Pin the family vocabulary in one `vocabulary.toml` at the repository root with `schema_version = 1`, an `extends` pointing at the catalog base, and the tables `[[flag]]`, `[[short]]`, `[[term]]`, `[kind]` and `[exit.usage]`. The same file carries the sibling tables `[json]` (JDOC-NAME-02), `[json.presence]` (JDOC-SHAPE-05), `key_order` (JDOC-SHAPE-18), `[[env_exception]]` (SEAM-01, SEAM-10) and `[output_mode]` (JDOC-SHAPE-04). Keep exemptions, the ledger, baselines, `kinds.toml` and the deprecation registry in their own files. | A prose glossary cannot gate a PR; ocx's 19:14 `identifier`:`package` split grew with no gate [GLO 2]. No registry exists anywhere in the fleet today [NAME fleet table], and none of 24 surveyed tools ships one [CEN]. Three "one registry file" rules would produce three files [CRIT X18]. | The file exists, parses and validates against the schema below; names and letters are unique; every `forbidden` regex compiles; every `bound` or `bound-weak` letter outside the core set has a `why` (25). Exemption rows are validated by FAM-GATE-05's probe, not here. | DET: P5 registry validation | SHOULD |
| FAM-VOC-02 | Give one long flag name one value type and one meaning on every command of every family tool, and the registered type wherever the name is registered. Never declare a valued flag that reuses a root boolean's name (`--version`), and never declare a registered boolean (`--dry-run`) as valued. Foreign precedent (cargo `install --version`) is an exemption row, never a rename. | Agents copy flags between tools and commands: ocx `--config` (tool file) is grim's project file; `--index` is a directory in ocx and a locator in grim; grim `--description` is a boolean on `fetch` and a string on `export plugin` [REG 1.4, GLO 9]. The `--version` ban is a family choice (cargo and helm ship a valued one), kept because agents type `--version` as the root probe [CEN 19]. | Group surface rows by `long` across all family tools; more than one type (bool, or value-name class) is a finding unless exempted. Compare each registered name's type to its `[[flag]].type`. | DET: P1 surface lint | MUST |
| FAM-VOC-03 | Never use a registered forbidden synonym as a long flag, an alias (hidden included) or a JSON key in a family tool. Flag `forbid` lists are literal long names; key `forbidden` lists are anchored regexes. | Two spellings for one concept double what an agent must guess: `--threads`/`--jobs`, `--out`/`--out-dir`/`--output`, `pinned`/`digest` [REG 1.5, GLO 13]. Foreign tools use the same words for other concepts (rg and git `grep --threads`, npm `--silent`, pip `--user`), which G1 reports as INFO [HO-CLI FP7]. | Intersect the extracted long names and the sample and schema keys with the forbid lists. The first run on today's fleet hits `package` 14, `ref` 1, `reference` 5, `pinned` 7+8, `action` 9, `state` 4, `created` 2+118 [GLO 13]. | DET: P1 surface lint, P3 sample lint, P4 schema lint | MUST |
| FAM-VOC-04a | Pointer: UX-CLI-12 owns "no short letter names a different long flag below the root", and with it "no letter bound to two long names in one tool". Not restated. | Held-out W1: git `-n` means five things and gh `-t` two [HO-CLI W1]; ocx `-g` means `--global` and `--group` [OA class 3]. | UX-CLI-12's `global` matrix check. ocx `-g` on `--group` is that check's finding and is not exemptible in `exemptions.toml` [CRIT S23]. | pointer | pointer |
| FAM-VOC-04b | **pinned** In a family tool, bind a short letter only as `vocabulary.toml` lists it: a `bound` or `bound-weak` letter only to its registered long name, a `local` letter only to the one long name the tool registers, and a `reserved` letter (`-f`, `-i`, `-l`, `-W`, `-?`) never. Give every dangerous-tier letter (`-n`, `-o`, `-i`, `-p`, `-c`, `-l`, `-A`, `-C`) a one-line `why` that names its competing meanings. | 5 ocx letters exist on one command each (`-f -j -s -d -u`) and collide with any later use [OA class 3]. A family binding that contradicts the training prior costs a wrong call, not an error: `-i` and `-l` mean include or label in the tools agents know best [CEN 9, 10]. Foreign tools bind the letters differently by construction, so the rule binds family tools only [HO-CLI FP8]. | Every `short` in a family surface maps to a `[[short]]` row with policy `bound` or `bound-weak` and the same long name, or to a `local` row of that tool; no row binds a `reserved` letter; every dangerous-tier row has a non-empty `why`. | DET: P1 surface lint | SHOULD |
| FAM-VOC-05 | `-h` and `-V` follow UX-CLI-02 and UX-CLI-08: a missing `-V` is UX-CLI-08's SHOULD finding, not a finding here, while a `-h`, `-v` or `-V` bound to another meaning is. Bind `-v` only to a value-less, countable `--verbose`, never to `--version`. A family tool that binds no `-v` rejects it with the runtime's usage code and never prints the version. | `-v` prints the version in git, npm, docker and make [CEN 1.1]; `npm ls -v` returns `11.20.0` with exit 0 instead of a verbose listing [HO-CLI W6]. An agent guessing `-v` must get a parse error or verbose output, never a silent different meaning. | `-v` rows have long `--verbose` and no value. Probe `<bin> -v` and `<bin> <cmd> -v`: an rc of 0 with a `NAME SEMVER` line on stdout is a finding. | DET: P1 surface lint, P2 binary probe | MUST |
| FAM-VOC-06 | **pinned** Give `--force` no short letter. | A destructive override must be spelled out (Fuchsia: irreversible commands take long names only); ocx's `-f` works on 1 of 6 `--force` commands [OA class 2, REG 1.6]. House decision against practice: cargo install, docker, git and ocx bind `-f` to `--force`, and make, rg, tar and docker bind it to a file [CEN 6]. | No family row with `long == --force` has a short. | DET: P1 surface lint | SHOULD |
| FAM-VOC-07 | **pinned** Use `--config` only for the tool's own configuration file and `--project` only for the project file or directory, with the same meaning in every family tool. This row owns both names (SEAM-19 points here; SEAM-10 owns how `--config` layers). Before naming any file-path flag, apply the **"whose file?"** test: answer `tool` or `project`; a different answer for the same name in two tools is a finding. | ocx `--project` is grim `--config`, and grim's `GRIM_CONFIG` means a third thing (telemetry TOML list) [GA 5, GA 4.11]. Foreign counterexamples agents carry: docker `--config` is a directory of client configs, kubectl's file is `--kubeconfig` [CEN 1]. | Name and type: P1. Cross-tool: P1 compares the normalised first help sentence of `--config` and `--project` across family dumps and reports a difference with no "differs from" note (ex SEAM-19). Meaning: the reviewer writes `tool` or `project` next to each file-path flag in the registry row. | DET (P1) + JUDGE: "whose file?" | SHOULD |
| FAM-VOC-08 | retired: deleted as a shipped duplicate [CRIT D11, X20]. `--dry-run` follows UX-ACT-13 (a dry run refuses where the real run refuses, with the same code), and `--check` follows ARGS-CMD-15. The `vocabulary.toml` rows for both flags cite those owners. The number is not reused. | Wave 1's "exit 0 even when work is pending" was wrong in the refusal case UX-ACT-13 pins; git `commit --dry-run` exits 1 [HO-CLI FP9]. | none | none | retired |
| FAM-VOC-09 | **pinned** Give `--locked` Cargo's meaning: when the lock is missing or would change, write nothing and exit with the pending-work code (ARGS-CMD-15) or the error code; keep the network. Keep `--offline` independent of `--locked`. Ship `--frozen` only as Cargo's alias for `--locked --offline`, or not at all; never for "skip the freshness check" (uv) or "freeze resolution to the local index" (ocx). A shipped different meaning passes only through an exemption row. | `--frozen` has three meanings in the tools that carry it: cargo (`--locked` plus `--offline`), uv (`uv sync --frozen` exited 0 on a stale lock) and ocx (network still reachable) [CEN 15, CMDF 10]. An agent that has seen cargo reads `--frozen` as hermetic. | P2 (ex ARGS-CMD P13a): run each `--locked` command against a stale-lock fixture; require the pending-work or error code and an unchanged lockfile hash. P1 (P13b): every `--frozen` help line contains `locked` and `offline`, or an exemption row exists. JUDGE: "does a `--frozen` run still reach the network?" | DET (P1, P2) + JUDGE | SHOULD |
| FAM-VOC-10 | In family binaries, treat exit codes 2 and 64 as one usage class. Record `[exit.usage]` per runtime (`rust`, `go`, `node`, `swift` = 64; `python` = 2; `class = [2, 64]`). Make every rejection path (unknown flag, bad flag value, unknown command, missing operand) exit the runtime's usage code, and a bad env value exit it or the config-error code (78). Make every wrapper, CI step and agent skill branch on class membership ("fix the invocation, never retry unchanged"), never on the bare number. For a foreign tool, a wrapper keys on `(tool, code)` from a table. | PY-CLI-05 keeps argparse's 2; EXIT-03 maps clap errors to 64 [REG 1.8]. Each runtime gives the other number no meaning (EXIT-04; PY-CLI-05). Two validation layers in one tool answer differently: cargo exits 1, 101 and 101 for three rejections [HO-CLI NC4]. Foreign tools give 2 other meanings (git `diff --check` findings, pip crash) [HO-CLI NC5]. | P2: five rejection-path probes per family binary; each must exit `exit.usage[runtime]` (or 78 on the env path) with empty stdout. P6: grep wrappers for `== 2`, `== 64`, `returncode in` without a registry read. | DET: P2 + P6 | SHOULD |
| FAM-VOC-11 | **pinned** Make every check script fail on MUST and SHOULD findings by default, narrow with `--must-only`, and use `--strict` only to promote advisory findings to blocking. State the default in the docstring. A check script gates by default and needs no `--check` (ARGS-CMD-18 as amended by [CRIT X13]). | 9 scripts narrow with `--must-only`; `yt_manifest_check` fails on MUST only by default and widens with `--strict`, so an agent passing `--must-only` to it gets exit 2 [SC drift 2]. | AST: every script with a severity gate declares `--must-only`; a script declaring both flags has distinct help text for each; docstring regex `fails on MUST and SHOULD`. | DET: P1 (AST) | SHOULD |
| FAM-VOC-12 | Use one value name per flag name, within a tool and across the family (ARGS-VAL-20 points here for this clause), from a closed set per concept: `PATH` for a path unless the help names a stricter `DIR` or `FILE`, `WHEN` for `--color`, `N` for counts. Type-name value names (`string`, `int`, `file`) are allowed only for a tool whose framework cannot set a value name, recorded in its exemption row. ARGS-VAL-20 keeps the grammar names (`<KIND>`, `<KEY=VALUE>`, `<DURATION>`). | ocx `--output` shows `DIR`, `DIRECTORY`, `OUTPUT`, `PATH`; grim `--color <COLOR>` is ocx `--color <WHEN>`; grim `<NAME>` carries 5 meanings [OA class 10, GA 4.10]. pflag prints type names because it cannot set a metavar [HO-CLI wording]. | Map `long` to its set of value names within each tool and across tools; size above 1 is a finding. A type-name value name without an exemption row is a finding. | DET: P1 surface lint | SHOULD |
| FAM-VOC-13 | Before adding a flag, short letter or JSON key, run the **"same concept?"** test (noun lookup in the registry, the census table [CEN 5] and sibling tools; substitution: does saying the existing name lose information?; type: same value grammar?) and add or cite the registry row in the same change. | Synonyms enter one reasonable name at a time; no off-the-shelf linter checks cross-tool synonym agreement (buf and AIP linters check case and structure only) [GLO 10]. | P6: a surface or schema diff that adds a long, a short or a key outside the registry fails unless `vocabulary.toml` is in the same diff. The test itself is reviewer judgment. | DET (P6) + JUDGE: "same concept?" | SHOULD |
| FAM-VOC-14 | Key a package reference `identifier` or `<role>_identifier`. Never key it `package`, `pkg`, `ref` or `reference`, and do not let an AIP-style abbreviation lint rewrite `identifier` to `id`. Its `$ref` typing is JDOC-NAME-23's. | ocx has `identifier` 17 (typed) beside `package` 14 (10 untyped); grim spells it `name`, `ref`, `reference`, `source` [JO 1.2, 2.2]. Kubernetes gives `Ref` the meaning "an object pointing at another object" [GLO 3]. `id` is a system-assigned opaque id, a different concept. cargo's `id` and npm's `integrity` are borrowed formats under G1 [HO-CLI FP10]. | P4: forbidden property names. P3: a string leaf that parses as the package-reference grammar under a key not ending `identifier` is a finding. | DET: P3 + P4 | SHOULD |
| FAM-VOC-15 | Key a content address `digest` when the object is the addressed thing and `<role>_digest` when it points at another (`manifest_digest`, `subject_digest`, `layer_digest`). Any string leaf that matches the digest grammar (JDOC-NAME-22) under any other key is a finding. | grim spells one concept `pinned`, `digest`, `manifest_digest`, `layer_digest`, `sha256`, all plain strings; ocx has 43 of 43 typed [JO 2.2, GLO 4]. A name-only lint misses `pinned`; the value test catches it. | Walk samples; for each string matching JDOC-NAME-22's grammar, the owning key must match `(^|_)digest$`. | DET: P3 sample lint | SHOULD |
| FAM-VOC-16 | Use `type` for a variant tag (JDOC-NAME-06). Use `kind` in two places only: the one taxonomy of things the tool manages, declared in `vocabulary.toml` (`skill`, `rule`, `agent`, `bundle`, `mcp` for grim), and `error.kind` in the family error envelope (JDOC-SHAPE-25). Use `status` for an outcome. Never use `action`, `event` or `state` as the key for any of these. | grim uses `action`, `event`, `kind` and `state` for variant and lifecycle, and spends `kind` on artifacts and on `registries[].kind: registry\|index` in one `context` document [JO 3, GLO 5]. Without the `error.kind` carve-out every conforming error document fails the probe [CRIT X12]; cargo `targets[].kind` shows that "the artifact taxonomy" needs the tool's own declaration [HO-CLI U8]. | Forbidden scan (03); per tool, the values seen under `kind` (excluding `/error/kind`) must be a subset of `[kind].values`. No declaration: `did-not-run: FAM-VOC-16 (registry)`. | DET: P3 sample lint | SHOULD |
| FAM-VOC-17 | Pointer: JDOC-SHAPE-23 owns the finding record, including its location keys (`path` repo-relative plus `line`), the forbidden `page`, `file`, `where` and `location`, and `page_path` for a docs page [CRIT D4]. Not restated. | 13 finding-emitting scripts use `path`, `page`, `file` and `where` [SC drift 4]. | JDOC-SHAPE-23's probe. | pointer | pointer |
| FAM-VOC-18 | Use a bare `version` only when the object is the single versioned subject; otherwise qualify it (`tool_version`, `package_version`). Apply the **"which thing does this `version` version?"** test. The document-shape marker is JDOC-EVO-01's. | grim `context.version` is the tool version inside a multi-subject object; an agent reads it as the package version [JO 2.2, GLO 8]. | Reviewer answers the test for each bare `version` key in samples and schemas. The marker spellings `schema`, `schemaVersion`, `format_version` stay in the `[[term]]` forbidden list, which 03 scans. | JUDGE: "which thing does this `version` version?" | SHOULD |
| FAM-VOC-19 | **pinned** Give each domain term one concept: `registry` an OCI host, `repository` `HOST/PATH`, `index` a package-listing locator, `platform` an `os/arch[/variant]` target, `client` an AI tool target, `vendor` the publishing organisation, `scope` one of `global` or `project`. Never use `target` for any of them. | grim `fetch --vendor` means the AI client while `build --vendor` means the publisher; `--index` is a directory in ocx and a URL or git locator in grim [GA 4.2, GLO 9]. | Term rows carry `flag` and `type_ref`; P1 and P3 report a flag or key whose type differs from the term's `type_ref`. Prose use is reviewer judgment. | DET (P1, P3) + JUDGE | SHOULD |
| FAM-VOC-20 | Keep the suffix contract: `_id` is an opaque system-assigned id, `_name` a leaf label unique in a namespace, `_ref` an object that points at a record, `_identifier` a package reference, `_url` http(s) only, `_uri` any scheme, `_path` a file and `_dir` a directory. | A suffix is a type promise an agent relies on without opening the schema; AIP-140 splits `uri` from `url` [GLO 10]. 7 of 18 foreign schemas have `_url` properties without `format: uri` [HO-SCH], INFO under G1. | P4: `_url` needs `format: uri` and `^https?://`; `_ref` must be an object; `_path`/`_dir` must `$ref` a path `$def`. | DET: P4 schema lint | SHOULD |
| FAM-VOC-21 | not minted: the wave-2 candidate (`-o` destination only, with a `-o json` probe) belongs to SEAM-22 [CRIT D13]. The number is never used. | n/a | n/a | n/a | n/a |
| FAM-VOC-22 | **pinned** Where a tool exposes a working-directory change, spell it `--directory <DIR>` and bind `-C` to it unless `-C` is taken; never use `--cwd`, `--chdir`, `--working-dir` or a positional directory. A tool with no such flag is N/A, and a tool with `--directory` and a free `-C` is a finding. A tool that already binds `-C` to another flag (uv `--config-setting`) keeps the long name and records the letter in an exemption row. This row owns `-C/--directory` family-wide (SEAM-19 points here). It is distinct from `--root` (the tree acted on) and `--work-dir` (scratch space). | `-C`/`--directory`/`-chdir` appear in git, make, tar, go, cargo (nightly), uv and terraform (7 of 24); no measured tool uses `--cwd` [CEN 13]. The registry had no row, so each new tool would invent one. | P1: a row whose long is in `{--cwd, --chdir, --working-dir}` is a finding; a `-C` row must have long `--directory`; a `--directory` row with no short is a finding when no row on that command binds `-C`. | DET: P1 surface lint | SHOULD |
| FAM-VOC-23 | **pinned** Provide `--no-input` (bool, no short) on every command that can prompt. With it, the command never reads a prompt; when it needs an answer it exits with the runtime's usage code and names the flag that supplies the answer. `--yes` answers a prompt (UX-ACT-17); never merge or alias the two. This narrows CLI-09 and GO-CLI-09's "bypass" for family tools. | Agents run without a TTY, so a prompt is a hang. The concept has five spellings in five tools (pip `--no-input`, terraform `-input=false`, aws `--no-cli-auto-prompt`, az `--yes`, gcloud `--quiet`), and clig.dev lists `--no-input` apart from `--yes` [CEN 16]. | P1: a `--no-input` row exists wherever a `--yes` row exists. P2: run a prompt-capable command with stdin closed and `--no-input` under `timeout 5`; require a usage-class exit before the timeout. | DET: P1 + P2 | SHOULD |
| FAM-VOC-24 | **pinned** Register the remaining high-frequency concepts: `--limit N` (maximum items, integer, no `-n`), `--include` and `--exclude` (glob, repeatable, no short), `--tag` (a registry tag applied on publish or build, never a build profile), and `--profile` as reserved (no family meaning; a tool that ships it states which meaning in its registry row). grim's retired `--tag` stays retired in grim (ARGS-EVO). | `--exclude` 6 of 16, `--include` 5, `--limit` in gh, grim and gcloud, `--tag` 4; `--profile` has four unrelated meanings (cargo build profile, rustup toolchain profile, aws credentials, kubectl pprof) [CEN 1, 18]. | P1: `--limit` rows are integer-typed; `--profile` rows carry a registry `meaning`; the rest by 02. | DET: P1 surface lint | SHOULD |
| FAM-VOC-25 | Before binding a short letter outside the core set (`-h -V -v -q -j`), run the **"letter census"** reading: list the letter's meaning in git, curl, docker, kubectl, cargo and uv. If two of those six disagree with the proposed meaning, register the letter `reserved` or `local` with a `why`, never `bound`. | `-f -n -o -i -p -c -l -A -C -e -t -d -r` carry 4 to 10 meanings each; a bound letter that contradicts the agent's prior costs a wrong call, not an error [CEN 3]. | P5: every `bound` or `bound-weak` `[[short]]` row outside the core set has a non-empty `why`. JUDGE: "do two of the six reference tools disagree with this meaning?" | DET (P5) + JUDGE: "letter census" | SHOULD |
| FAM-VOC-26 | **pinned** Keep `--dry-run` boolean in every family tool. A tool that mirrors a Kubernetes API and needs kubectl's server or client mode spells it `--dry-run-mode <client\|server>`, never a valued `--dry-run`. | kubectl and helm type `--dry-run` as a string (`none\|server\|client`, `[=unset]`); the 9 other measured tools use a boolean [CEN 14]. Mixing the two across the family breaks 02. | P1: rows named `--dry-run` across family tools have one type, `bool`. | DET: P1 surface lint | SHOULD |

### The standard flag table (content of the catalog base, `family-vocabulary@1`)

Types are the family's; value grammar is ARGS-VAL's. A blank short means none, and adding one needs a registry change.

| Name | Type | Meaning | Short | Scope | Forbidden synonyms |
|---|---|---|---|---|---|
| `--help` | bool | print help, exit 0 (UX-CLI-02) | `-h` | every node | `--usage` |
| `--version` | bool | root only, `NAME SEMVER` (UX-CLI-08) | `-V` | root | a valued `--version` below the root |
| `--verbose` | count | more detail, same output shape | `-v` | global | `--debug` as its replacement |
| `--debug` | bool | enable diagnostic trace output; distinct from `-v` and `--log-level` | none | global | a valued `--debug` |
| `--quiet` | bool | less output, errors still print | `-q` | global | `--silent` (a hidden alias only where a tool already ships it, through an exemption row) |
| `--log-level` | enum | diagnostic threshold | none (`-l` reserved; ocx and ocx-mirror exempt) | global | `--loglevel`, `--log` |
| `--output` | path | destination of the primary result; `-o` is destination-only (SEAM-22) | `-o` | command | `--out`, `--out-dir`, `--outdir` |
| `--force` | bool | override a protective refusal (UX-ACT-17) | none | command | `-f` |
| `--yes` | bool | answer a prompt (UX-ACT-17) | `-y` | command | `--assume-yes` |
| `--no-input` | bool | never prompt; usage-class exit when an answer is needed (FAM-VOC-23) | none | command | `--non-interactive` |
| `--dry-run` | bool | preview, write nothing; refuse as the real run would (UX-ACT-13) | `-n` | command | `--what-if`, `--noop`, `--simulate`, a valued `--dry-run` |
| `--dry-run-mode` | enum `client\|server` | Kubernetes-mirroring tools only (FAM-VOC-26) | none | command | |
| `--check` | bool | read-only verify; pending-work exit per ARGS-CMD-15 | none | command | `--verify-only`, a valued `--check` |
| `--update` | bool | rewrite the baseline or golden | none | scripts | a valued `--update` |
| `--baseline` | path | golden file read by `--check`, written by `--update` | none | scripts | a numeric `--baseline` (use `--baseline-rate`) |
| `--offline` | bool | no network; independent of `--locked` | none | global | `--no-network` |
| `--locked` | bool | lock must not change; fail, write nothing, keep the network | none | global | `--immutable` |
| `--frozen` | bool | `--locked` + `--offline` (Cargo), or absent | none | global | |
| `--config` | path | the tool's own config file | `-c` (bound-weak) | global | `--config` for a project file |
| `--project` | path | the project file or directory | none | global | `--manifest-path` for the same file |
| `--directory` | path | run as if started in DIR | `-C` | global or command | `--cwd`, `--chdir`, `--working-dir` |
| `--global` | bool | global scope instead of project | `-g` | global | `--system` |
| `--jobs` | int | parallel workers, 0 = all logical cores; a bare `-j` means all cores only where help says so | `-j` | global or command | `--threads`, `--concurrency`, `--parallel`, `--workers` |
| `--timeout` | duration (ARGS-VAL) | per-operation limit; a legacy bare-seconds value names its unit in help | none | command | `--timeout-ms`, a float |
| `--platform` | string `os/arch[/variant]` | target platform | none (`-p` is tool-local in ocx) | command | `--arch` + `--os` as a pair |
| `--identifier` | string | package reference | none (`-i` reserved; ocx exempt) | command | `--id`, `--ref`, `--package` |
| `--username` | string | registry login name; `--user` (end-user identity elsewhere) is a different concept and unregistered | `-u` | command | |
| `--registry` | string `HOST` | OCI registry host | none | global or command | `--registry HOST/PATH` |
| `--repository` | string `HOST/PATH` | OCI repository | none | command | |
| `--root` | path | root of the tree to act on, default `.` | none | command | `--repo` (path), `--repo-root`, `--dir`, `--base-dir` |
| `--repo` | string `OWNER/REPO` | forge repository slug | none | command | `--repo` as a path |
| `--work-dir` | path | scratch working directory | none | command | `--workdir`, `--tmp-dir` |
| `--client` | list | AI tool targets | none | command | `--vendor` for a client |
| `--limit` | int | maximum items returned | none | command | `-n` for it |
| `--include` / `--exclude` | list (glob, repeatable) | select or drop paths by glob | none | command | |
| `--tag` | string | registry tag applied on publish or build | none | command | `--tag` for a build profile |
| `--profile` | reserved | no family meaning; a tool states its meaning in its row | none | command | |
| `--must-only` | bool | narrow a check to MUST findings | none | scripts | |
| `--strict` | bool | promote advisory findings to blocking | none | scripts | |
| `--self-test` | bool | run over bundled fixtures | none | scripts | `--selftest`, `--test` |
| `--today` | `YYYY-MM-DD` | clock override for date checks | none | scripts | `--now`, `--date` |
| `--pr-number` | int | pull-request number | none | command | `--pr` |

Short-letter policy (`[[short]] policy`): `bound` = `-h -V -v -q -j -o -g -y -u -n -C`; `bound-weak` = `-c` (the family meaning holds where bound, and a new tool should prefer leaving it unbound; `why`: constraint in pip and uv, `key=value` in git, context in docker); `reserved` = `-f`, `-i`, `-l`, `-W` (POSIX vendor), `-?`. The `why` for `-n` names no-cache (uv, ruff), namespace (kubectl, helm) and git's five meanings; for `-o`, format in kubectl, helm and az. Letters not listed are free for a `local` row after the FAM-VOC-25 reading (ocx `-m -r -s -d -p`, grim `-k`). `-k` stays local only for a non-security meaning, because curl's `-k` is `--insecure`.

### Registry template (schema version 1)

```toml
schema_version = 1
family    = "ocx-lore"
extends   = ["grimoire-lore:family-vocabulary@1"]   # shipped beside the checkers in clijson-reference
tool      = "grim"
runtime   = "rust"                                  # rust | node | python | go | swift | dotnet
key_order = "declaration"                           # declaration | sorted (JDOC-SHAPE-18)

[exit.usage]                                        # language rules own the numbers
rust   = 64
go     = 64
node   = 64
swift  = 64
python = 2
class  = [2, 64]

[exit]
pending   = 65                                   # ARGS-CMD-15: the declared pending-work code
match_bit = false                                   # true: grep-family contract, 1 = no match (JDOC-SHAPE-12)

[kind]                                              # FAM-VOC-16: the one managed taxonomy
values = ["skill", "rule", "agent", "bundle", "mcp"]

[[flag]]
name       = "--jobs"                               # ^--[a-z][a-z0-9]*(-[a-z0-9]+)*$
type       = "int"                                  # bool|count|string|path|int|enum|duration|list|reserved
short      = "j"
meaning    = "parallel workers; 0 = all logical cores"
scope      = "global"                               # root | global | command
value_name = "N"
forbid     = ["--threads", "--concurrency", "--parallel", "--workers"]   # literal long names
values     = []
owner      = ""                                     # rule that owns the behaviour, e.g. "UX-ACT-13" for --dry-run

[[short]]
letter = "n"
policy = "bound"                                    # bound | bound-weak | reserved | local
long   = "--dry-run"                                # required for bound, bound-weak and local
why    = "dry-run in git, cargo, make; no-cache in uv, ruff; namespace in kubectl, helm"

[[term]]
concept   = "digest"
canonical = ["digest", "*_digest"]
flag      = ""
forbidden = ['^pinned$', '^sha256$', '_hash$', '_checksum$']   # anchored regexes over keys
type_ref  = "Digest"

# Sibling tables, shapes owned by their topics: [json] (JDOC-NAME-02), [json.presence]
# (JDOC-SHAPE-05), [json.binary_slots] (JDOC-NAME-06), [[env_exception]] (SEAM-01, SEAM-10), [output_mode] (JDOC-SHAPE-04).
```

Exemptions live in `exemptions.toml` (FAM-GATE-05), for example:

```toml
[[exemption]]
rule       = "FAM-VOC-02"
tool       = "grim"
pointer    = "publish --version"
reason     = "valued --version replaced the retired --tag; a second rename churns callers twice"
decision   = "<path#anchor of the decision record; must exist>"
expires_on = ""                                     # set for migration debt; a past date fails
```

The JSON Schema for `vocabulary.toml` (draft 2020-12) sets `additionalProperties: false` on every FAM-VOC table, the name and letter patterns above, the `policy` and `type` enums, `long` required when `policy` is `bound`, `bound-weak` or `local`, and unique `name` and `letter`; the checker verifies that `exit.usage.class` equals the set of per-runtime codes.

## Deterministic checks

All probes are Python 3.11 stdlib, run with `python3 -I`, exit 0 clean, 1 findings, 2 usage, support `--self-test` over planted fixtures and `--format json` with `schema_version`, and apply `exemptions.toml` rows by exact `(rule, tool, pointer)` match, printing `exempt: <rule> <pointer> -> <decision>` (FAM-GATE-05). Finding line shape: `<path-or-tool>: FAM-VOC-NN <pointer>: <message>`. A foreign tool's hit prints `INFO`, never a finding (G1). A cell that needs the registry and has none prints `did-not-run: FAM-VOC-NN (registry)` (FAM-GATE-02). JUDGE halves print `unverified: reading heuristic`.

### P1. Surface lint (help walk, clap export or static parse): rules 02, 03 (flags), 04b, 05, 06, 07, 09 (help), 11, 12, 19 (flags), 22, 23 (presence), 24, 26

- **Inputs:** one normalised surface per tool in FAM-GATE's row shape `{tool, path, long, short, type, value_name, scope, hidden, help}`, from ocx `cli.json`, a recursive `--help` walk with the FAM-GATE-30 per-framework adapters (grim, ocx-mirror), an argparse AST walk (indexbot, check scripts; the extractor in [SC] Appendix), or a commander `.option()` parse (indexer); plus `vocabulary.toml`.
- **Algorithm:**
  - 02: group family rows by `long` across tools; collect `(tool, path, kind)` where kind is `bool` or the value-name class; a group with more than one kind is a finding. For registered names compare against `[[flag]].type`. The root `--version` row joins the group, so a valued `--version` anywhere collides.
  - 03: `{row.long, row.aliases} ∩ ⋃ flag.forbid`.
  - 04b: for each family row with a short, require a `[[short]]` row with `policy` `bound` or `bound-weak` and the same long, or a `local` row of that tool; no row binds a `reserved` letter; every dangerous-tier `[[short]]` row has a `why`.
  - 05: `-v` rows have long `--verbose` and no value. A `-h` row whose long is not `--help`, and a `-V` row whose long is not `--version`, are findings. A missing `-V` is not (UX-CLI-08).
  - 06: no row with long `--force` has a short.
  - 07: normalise the first help sentence of `--config` and `--project` (lowercase, strip the value name and trailing period) per family tool; two different sentences with no "differs from" note in the registry row are a finding. 07 and 19: rows named `--config`, `--project`, `--index`, `--registry`, `--client`, `--vendor` must have the term's `type_ref` class (path, locator, host, list).
  - 09: the help line of every `--frozen` matches both `locked` and `offline`, or an exemption row exists.
  - 11: for scripts with a severity gate, require `--must-only`; docstring regex `fails on MUST and SHOULD`.
  - 12: map `long` to its value-name set within each tool and across tools; size > 1 is a finding; a value name in `{string, int, file, bool}` needs an exemption row.
  - 22: a long in `{--cwd, --chdir, --working-dir}` is a finding; a `-C` row has long `--directory`; a `--directory` row with no short is a finding when no row on that command binds `-C`. A tool with neither is N/A.
  - 23: every command path with a `--yes` row also has a `--no-input` row.
  - 24: `--limit` rows are `int`; `--profile` rows carry a registry `meaning`.
  - 26: every family `--dry-run` row is `bool`.
- **Finding line:** `grim fetch: FAM-VOC-02 --description: bool here, DESCRIPTION on grim export plugin`.
- **Known false positives:** a help walk loses hidden flags, aliases, env links and defaults [GATE summary], so 03 over aliases needs a native extractor and the run prints a fidelity line marking it "did not run" otherwise. `<VALUE>` presence cannot tell `int` from `string`, so 02 compares only bool versus value-name class. argparse untyped values (82% of script flags [SC]) read as `string`, so `path` versus `string` mismatches are noise until scripts add `type=Path`. Clap flattened groups and grim's repeated globals duplicate rows; dedupe on `(tool, path, long)`. Shadowed globals (grim `search --config`) are real findings [GA 4.14]. Single-dash long flags (go `-n`, terraform `-out`) are out of scope; a walker must not read them as short letters [CEN 20].

### P2. Binary probe: rules 05, 09 (stale lock), 10, 23

- **Inputs:** the built binary with its version recorded, a scratch `HOME` (and `OCX_HOME`), `--offline` where the tool has it, a stale-lock fixture, and one prompt-capable command per tool.
- **Algorithm:**
  - 05: run `<bin> -v` and `<bin> <cmd> -v`; rc 0 with a `NAME SEMVER` line on stdout is a finding.
  - 09: hash the lockfile, run `<cmd> --locked` on the stale fixture, hash again; require equal hashes and rc equal to the declared pending-work code (ARGS-CMD-15) or an error code, never 0.
  - 10: five rejection paths: `<bin> --fam-voc-bogus`, `<bin> <cmd> --<enum-flag> zz-bogus`, `<bin> zz-bogus-cmd`, `<bin> <cmd>` with a required operand missing, and `<PREFIX>_<ENUM_VAR>=zz-bogus <bin> <cmd>`. Each must exit `exit.usage[runtime]` with empty stdout; the env path may exit 78 instead. Decide "rejected" by the usage-class exit plus empty stdout; the parse-error pattern list only locates the flag name (FAM-GATE shared probe library).
  - 23: `timeout 5 <bin> <prompting-cmd> --no-input </dev/null`; require a usage-class exit before the timeout.
- **Finding line:** `ocx: FAM-VOC-10 zz-bogus-cmd: rc=1 (want 64)`.
- **Known false positives:** commands that need a workspace or network exit with their own code (grim 79 without `grimoire.toml`) [EVO probe notes]; ocx returns 64 both for a parse error and for a missing `ocx.toml` [VAL], so the empty-stdout and stderr checks decide. A tool with no enum flag or no env table skips that path and prints `did-not-run`.

### P3. JSON sample lint: rules 03 (keys), 14, 15, 16, 19 (keys)

- **Inputs:** captured `--format json` documents per FAM-GATE's instance gate (success, empty and error paths), each check script's `--self-test --format json` output, and data files such as lore `index/**/metadata.json`; plus the registry.
- **Algorithm:** walk every object, emitting `(pointer, key, value)`. 03 and 19: test each key against every `[[term]].forbidden` regex. 15: test each string leaf against JDOC-NAME-22's digest grammar; a hit under a key not matching `(^|_)digest$` is a finding. 16: per tool, union the values under `kind`, excluding `/error/kind`; anything outside `[kind].values` is a finding. 14: a string leaf that parses as the package-reference grammar under a key not ending `identifier` is a finding.
- **Finding line:** `grim lock: FAM-VOC-15 /items/0/pinned: digest value under non-digest key`.
- **Known false positives:** data-map keys (package names, env names) under `additionalProperties`; skip pointers the registry or schema declares as maps [NAME probe 01]. Borrowed subtrees and whole borrowed documents are skipped by JDOC-NAME's declarations (G1). `ref` holding an object is a legitimate `_ref` (20), so 14 tests only string values. Digests inside free-text `message` strings are not whole-string leaves and are not matched.

### P4. Schema lint: rules 03 (keys), 14, 20

- **Inputs:** every schema the family publishes (ocx goldens, grim's 6 input schemas, the index metaschema) and the registry.
- **Algorithm:** walk `properties`, `$defs`, `items` and composition keywords; resolve `$ref`. Apply the forbidden-key regexes to property names (03, 14). Apply the suffix table (20): `*_url` needs `format: uri` and `^https?://`, `*_ref` must be `type: object`, `*_path`/`*_dir` must `$ref` a path `$def`. The `*identifier` and `*digest` typing checks run under JDOC-NAME-23 and JDOC-NAME-22, not here.
- **Finding line:** `reports.json: FAM-VOC-14 /$defs/DependencyEntry/properties/package: forbidden key for a package reference`.
- **Known false positives:** input-format schemas for TOML that legitimately use `name` as a leaf label; display-only `package` strings that are not references (rename them, or exempt).

### P5. Registry validation: rules 01, 25

- **Inputs:** `vocabulary.toml` and the catalog base it extends.
- **Algorithm:** `tomllib.load`; merge `extends` (base first, local rows override by `name`/`letter`/`concept`); validate against the schema above; compile every `forbidden` regex; check that `exit.usage.class` equals the set of per-runtime codes. 25: every `bound` or `bound-weak` `[[short]]` row whose letter is outside `{h, V, v, q, j}` has a non-empty `why`.
- **Finding line:** `vocabulary.toml: FAM-VOC-25 short[o]: bound letter outside the core set has no why`.
- **Known false positives:** none beyond a base version the checker does not ship (report as usage error, exit 2).

### P6. Grep and git: rules 10, 13

- **Inputs:** the repository and a base ref.
- **Algorithm:** 10: grep scripts, skills and CI files that invoke a family tool for `returncode == (2|64)`, `\$\? -eq (2|64)`, `exit_code == (2|64)`; a hit not adjacent to a read of `exit.usage` is a finding. 13: diff the surface dump and schema keys against the base; any new long, short or key that is not in the registry fails unless `vocabulary.toml` is in `git diff --name-only <base>`.
- **Finding line:** `skills/ux-cli/checks/cli_matrix.py:688: FAM-VOC-10 compares rc to 2 without the registry class`.
- **Known false positives:** comparisons for a foreign tool (`git`, `gh`), which key on `(tool, code)` by design (10); a new key that reuses an already registered term passes 13 correctly without a registry diff.

## Applied to the fleet

Versions: ocx HEAD fae8ca750 (0.7.0 pre-release; installed 0.6.8), grim 0.17.x source and 0.17.2 dev binary (installed 0.16.0), ocx-mirror f190a42b, indexer fbe4229, indexbot c94eb20, 72 catalog scripts. vscode, grim-gui, grim-mirror, index and website were not measured.

| Rule | ocx | grim | Scripts, mirror, indexer, indexbot |
|---|---|---|---|
| 01 registry | **new commitment**; partial precedent: `exemptions.toml` (12 rows) and C01-C09 lints [JO 1.4] | **new commitment**; no registry, no ledger | **new commitment**; the catalog ships the base and template |
| 02 one name, one type and meaning | type: **satisfied** (0 names with two value types [OA M3]); meaning: **violated** by `--output` (5 shapes), `--verbose` (4), `--type` (declare vs filter), `--registry` (host vs `HOST/PATH`) [OA class 2]; `--index` path vs grim locator | **violated**: `--description` bool/string, `--version` bool/value x2 (exempt, R6), `--vendor` client/publisher, `init --registry` seeds config [GA 4.2]; `--config` opposite to ocx | **violated**: `--repo` path/slug, `--baseline` float/path, `--update` and `--check` valued in 2 scripts, `--json FILE` input, `--host` 4 types [SC drift 1] |
| 03 forbidden synonyms | **violated**: `--threads` (`package create`), JSON key `package` 14 [OA class 1, JO 1.2] | **violated**: `fetch --out`, keys `pinned` 7, `ref` 4, `reference` 1, `action` 9, `state` 4 [GA 4.1, JO 2.2] | **violated**: `--selftest` (make-mark), `--workdir`, mirror `--out-dir` and `--repo-root`, indexer `--out-dir` and `--concurrency`, indexbot `--pr`, `--dir`, `--base-dir`; lore `metadata.json` `created` 118/118 [REG 1.5, GLO 7] |
| 04a (UX-CLI-12) | `-g` on `--group`: a UX-CLI-12 finding, fixed through an ARGS-EVO-02 window (R14) | satisfied (0 collisions [GA 4.3]) | satisfied |
| 04b shorts registered | **violated** until registered: `-j` on `--threads`, singleton `-f`; `-i` and `-l` need exemption rows (R17); `-p -m -r -s -d` register as local [OA class 3] | **satisfied** in shape; `-n --name` exempt (R8); `-k` registers as local | **satisfied**: scripts have 0 shorts; mirror `-l` needs an exemption row, `-v` matches |
| 05 `-v` verbose | **satisfied** (`-v` verbose); `-V` missing is UX-CLI-08's finding | **satisfied** (no `-v`; `grim -v` exits with a usage error [CEN 1.1]) | **satisfied** (mirror `-v` = verbose) |
| 06 no short on `--force` | **violated**: `package create -f` | **satisfied** | **satisfied** |
| 07 `--config`/`--project` | **satisfied** (`-c --config` tool file, `--project` project) | **violated**: global `--config` is the project file; `GRIM_CONFIG` a third meaning. Migration: `--config` to `--project` via an ARGS-EVO window, and `export plugin --project` needs its own mode-switch name | **violated**: 4 scripts use `--config` for a baseline or input file [SC table] |
| 08 | retired (UX-ACT-13, ARGS-CMD-15) | retired | retired |
| 09 `--locked`/`--frozen` | **violated** without a row: `--frozen` keeps the network; **new commitment** to add the exemption row (open question 3) | **needs probe**: `--locked` matches Cargo by help text; the stale-lock probe has not run | n/a |
| 10 usage class | unknown flag **satisfied** (64, probe); the four other rejection paths **need probe** | unknown flag **satisfied** (64, probe); four paths **need probe** | indexbot and 58 scripts 2, mirror and indexer 64: **satisfied** for unknown flag. **Violated**: 7 hand-parsing Python linters emit 64 against PY-CLI-05; they move to argparse and 2 (FAM-GATE-23). **New commitment**: `cli_matrix.py --usage-code` reads the registry |
| 11 gate polarity | n/a | n/a | **violated**: `yt_manifest_check` defaults to MUST only and widens with `--strict` [SC drift 2] |
| 12 value names | **violated**: `--output` 4 value names; path values `PATH` 31, `FILE` 3, `DIRECTORY` 4, `DIR` 2 [OA class 10] | **violated**: `--color <COLOR>` vs ocx `<WHEN>`; `<NAME>` 5 meanings [GA 4.10] | metavars on 38 of 342 flags only [SC]: **new commitment** |
| 13 same-concept test | **new commitment** | **new commitment** | **new commitment** |
| 14 `identifier` | **violated**: `package` 14 beside typed `identifier` 17 | **violated**: `name`, `ref`, `reference`, `source` | lore metadata `id`, `ref`, `name` in 118 files: **violated** |
| 15 digest key | **satisfied**: 43 of 43 typed | **violated**: `pinned`, `sha256`, untyped strings | n/a |
| 16 `kind`/`type`/`status` | **satisfied** (`type` on 15 unions; `error.kind` is now legal, no exemption needed) | **violated**: `action`, `event` (NDJSON), `state`, `registries[].kind` | lore `kind` 118 = artifact taxonomy: **satisfied** |
| 17 (JDOC-SHAPE-23) | see JDOC-SHAPE-23 | see JDOC-SHAPE-23 | `page` (4 docs scripts), `where` (2), `file` (1) are JDOC-SHAPE-23 findings [SC drift 4] |
| 18 bare `version` | **satisfied** | **violated**: `context.version` is the tool version in a multi-subject object | lore `schema` 118 is a 03 hit on the `[[term]]` list and a JDOC-EVO-01 finding |
| 19 domain terms | `--index` path: **open question 1** | `fetch --vendor` (client): **violated**; `config registry` holds index sources: **open question 2** | `--host [addr]` bind address in indexer: **violated** (`--listen`) |
| 20 suffixes | **satisfied** for `_at`, `_digest`, `_identifier`, `_path`/`_dir` via L11; `--identity-token-file` reads input under a writer suffix (ocx's own convention) [OA smell 10] | **new commitment**: no report schema exists (0 of 31) [JO 2.1] | **new commitment** |
| 22 `-C/--directory` | **satisfied** (no cwd flag) | **satisfied** (no cwd flag) | **satisfied**; `--workdir` (1 script) is a 03 hit |
| 23 `--no-input` | **needs probe** (prompt inventory, UX-ACT-12 to 17) | **violated**: `--yes` exists, `--no-input` does not [CEN 1] | n/a (no prompts) |
| 24 registered concepts | **new commitment** | `--limit` registers as is: **satisfied** | **new commitment** |
| 25 letter census | **new commitment** (`why` on every bound letter in the base) | **new commitment** | **new commitment** |
| 26 boolean `--dry-run` | **satisfied** (8 boolean) | **satisfied** (4 boolean) | **satisfied** (mirror 5, indexbot 1, all boolean) |

The cheapest first moves, in order: write the catalog base and the template (01, 25); register ocx's and grim's letters with the `-i`/`-l` exemption rows (04b); rename the script outliers inside the catalog (`--selftest`, `--repo` path, `--baseline` float, `--json FILE`, valued `--check`/`--update`), which breaks no external caller; add `--no-input` beside grim's `--yes` (23); then the cross-tool renames through ARGS-EVO windows (grim `--config`, `fetch --vendor`, `fetch --description`; ocx `--threads`, `package create -f`, `--group -g`).

## AI-agent failure modes

Ranked by how often each bites; each row names its mechanism class and the check that catches it.

| Rank | Class (mechanism) | Failure | Caught by |
|---|---|---|---|
| 1 | **Synonym invention** (designing): the model averages several ecosystems and coins a plausible new word because it never opens the sibling tool | `--threads`, `--out`, `--workers`, `--cwd`; JSON `package`, `ref`, `pinned`, `created` | 03 forbid scan (P1, P3), 13 registry-in-diff (P6) |
| 2 | **Cross-tool copy** (calling and designing): the model imports the meaning of the last tool it read | `grim --config` used as ocx's tool config; `ocx --frozen` assumed offline; `--index ./dir` passed to grim; a valued `--dry-run=client` copied from kubectl | 02 cross-tool type diff (P1), 07 "whose file?", 09 (P1, P2), 26 |
| 3 | **Short-letter guessing**: the model types the letter its training data binds most often | `-v` for version (git, npm, docker), `-f` for force, `-i` for interactive, `-l` for label, `-n` for namespace or no-verify (`git commit -n`) | 04b, 05, 06 (P1), 25; at run time a reserved letter fails to parse and the usage class (10) says "fix the call". `-o json` is SEAM-22's |
| 4 | **One name, two types**: the model reuses a natural English word as a valued flag | a valued `--version` or `--description` on a subcommand; `--update BASELINE`; `--json FILE` | 02 type-set check (P1) |
| 5 | **Prompt hang**: the model runs without a TTY and passes `--yes` where no answer is the safe default | the command waits on stdin until the harness kills it | 23 (P1 presence, P2 closed-stdin probe) |
| 6 | **Category-word overload**: Kubernetes-heavy training data puts `kind` and `version` everywhere | `kind` for artifact, registry entry and status in one document; bare `version` read as the package version | 16 value-set check (P3), 18 "which thing does this `version` version?" |
| 7 | **Exit-number misreading**: the model reads a bare number from another tool | 2 read as "findings", 64 as "bad data"; a usage error retried unchanged | 10 class branch (P2, P6) |
| 8 | **Polarity guessing**: the model learns a gate flag from nine scripts and applies it to the tenth | `--must-only` on `yt_manifest_check` exits 2 | 11 (P1 AST) |

## Open questions

1. **`--index` (owner decision).** ocx `--index <PATH>` overrides the local index home; grim `--index <INDEX>` is an http(s) or git locator. Recommendation: the term `index` keeps the locator type (`IndexLocator`), and ocx renames its flag to `--index-dir` through an ARGS-EVO window, because a directory-only value is a `_dir` under rule 20. The alternative is an `IndexLocator` that accepts a directory in both tools.
2. **grim's `config registry` group holds index sources** (`registries[].kind: registry|index`). Renaming the key to `type` is mechanical and required by 16; whether the group and the `--registry` global should be called "source" is a product decision for grim.
3. **ocx `--frozen`.** Keep it as a permanent exemption, or rename it (for example `--pinned-index`) and free `--frozen` for Cargo's meaning? 09 now says "Cargo's alias or not at all", and uv's third meaning [CEN 15] makes the agent trap more likely. Renaming breaks users; exempting leaves the trap in place.

Another research round:

- **Shared vocabulary `$defs` across tools** (subarea: field-and-term glossary). Question: can one published, versioned `vocabulary.schema.json` (`Digest`, `Timestamp`, `PackageRef`, `RegistryHost`, `IndexLocator`, `Platform`) be `$ref`ed by ocx's goldens and by grim's future report schemas, and how does a `$def` change version without breaking both? Nothing in the fleet does this yet [GLO contested]. Wave 2 did not address it.
- **Unmeasured surfaces** (subarea: flag registry). Question: which flags, letters and keys do vscode, grim-gui, grim-mirror, index and website introduce outside the table above? [TM] lists them as not measured.
- **Behavioural meaning probes** (subarea: flag registry). Question: across all fleet tools, do `--check`, `--offline`, `--locked` and `--no-input` behave as their registry rows say on real fixtures, and do the five rejection paths (10) exit one code? The census measured help text and root `--version` runs only [CEN method]; uv's `--frozen` is the one behaviour measured [CMDF].

## Revision log

Wave 2, 2026-12-11. One line per change: what, which IDs, why.

- Added the G1 Scope paragraph (FP7, FP10, NC5): foreign tools get INFO, borrowed formats are exempt as a whole. [CRIT G1, VOC item 1]
- FAM-VOC-01: MUST to SHOULD; the file carries the X18 sibling tables and `[kind]`; exemptions moved out to `exemptions.toml`. [CRIT X18, MUST budget]
- FAM-VOC-01 template and R3: removed the `[[exemption]]` table from `vocabulary.toml` (it lives in `exemptions.toml` per FAM-GATE-05); added `key_order`, `[kind]`, `owner`, `go`/`swift` usage codes and the `bound-weak` policy. [CRIT X18, G2]
- FAM-VOC-02: added the FP6 foreign-precedent sentence, the boolean `--dry-run` clause and the cargo/helm note on valued `--version`. [HO-CLI FP6, CEN]
- FAM-VOC-03: deleted `--user` from `--global`'s forbid list; `--silent` allowed only as a hidden alias where already shipped; `--debug` no longer forbidden; `--non-interactive` moved to `--no-input`; `page` hit moved to JDOC-SHAPE-23. [HO-CLI FP7, CEN, CRIT D4]
- FAM-VOC-04: split; 04a is a pointer to UX-CLI-12, 04b (family tools only) MUST to SHOULD with the dangerous-tier `why`. [CRIT S22, HO-CLI FP8]
- FAM-VOC-04b and flag table: unbound `-i` and `-l` (reserved; ocx and ocx-mirror exemption rows) and `-p` (tool-local in ocx); `-c` made bound-weak; `-C` bound to `--directory`; `-n` kept bound with a `why`. [CEN, CRIT VOC item 5 and 18; R17]
- FAM-VOC-05: replaced with the S21 text (`-h`/`-V` cite UX-CLI-02/08; `-v` only verbose); added the "no `-v` means usage error" probe. MUST kept. [CRIT S21, HO-CLI W6, CEN]
- FAM-VOC-06: recorded as a house decision against the 4:4 force/file split. [CEN]
- FAM-VOC-07: states ownership of `--config`/`--project`; took SEAM-19's cross-tool first-help-sentence probe; added docker and kubectl counterexamples. [CRIT D1, CEN]
- FAM-VOC-08: retired; `--dry-run` follows UX-ACT-13 and `--check` ARGS-CMD-15; flag-table rows cite them. [CRIT D11, X20, HO-CLI FP9, U7]
- FAM-VOC-09: absorbed ARGS-CMD-21 (`--offline` independence, `--frozen` as Cargo's alias or absent) and its P13 stale-lock probe. [CRIT D12, CMDF]
- FAM-VOC-10: probe extended to five rejection paths; scoped to family binaries with a `(tool, code)` table for foreign tools; G2 phrase recorded. [HO-CLI NC4, NC5, CRIT G2]
- FAM-VOC-11: kept `--strict`; cites the X13 amendment to ARGS-CMD-18. [CRIT X13]
- FAM-VOC-12: absorbed ARGS-VAL-20's "one value name within a tool"; added the type-name value-name exemption sentence. [CRIT D2, HO-CLI wording]
- FAM-VOC-13: the noun lookup includes the census table. [CEN]
- FAM-VOC-14: MUST to SHOULD; keeps the key name only, `$ref` typing goes to JDOC-NAME-23. [CRIT D22, MUST budget]
- FAM-VOC-15: MUST to SHOULD; the digest grammar is JDOC-NAME-22's. [CRIT VOC item 14, MUST budget]
- FAM-VOC-16: replaced with the X12 text (`kind` for the declared taxonomy and `error.kind`; probe excludes `/error/kind`); cites JDOC-NAME-06. [CRIT X12, D3, HO-CLI U8]
- FAM-VOC-17: became a pointer to JDOC-SHAPE-23. [CRIT D4]
- FAM-VOC-18: deleted the `schema_version` sentence (JDOC-EVO-01 owns the marker); now JUDGE only. [CRIT D5]
- FAM-VOC-21: not minted; the `-o json` probe goes to SEAM-22; number reserved. [CRIT D13]
- FAM-VOC-22 to 26: added as SHOULD (`-C/--directory`, `--no-input`, registered concepts, letter census, boolean `--dry-run` with `--dry-run-mode`). [CEN, CRIT VOC item 18, S25]
- FAM-VOC-26: reconciled the census candidate with its own FAM-VOC-02 sharpening; spelled the mode `--dry-run-mode`. [CEN; R16]
- Flag table: added `--debug`, `--no-input`, `--dry-run-mode`, `--directory`, `--limit`, `--include`/`--exclude`, `--tag`, `--profile`; dropped shorts from `--log-level`, `--platform`, `--identifier`; `--username` forbids nothing; `--jobs` and `--timeout` notes. [CEN, R17 to R19]
- R14: rewritten; the ocx `-g` exemption is void, and `--group` loses `-g` through ARGS-EVO-02. R9 kept. [CRIT S22]
- Conflicts table: added R16 to R19 for the wave-2 decisions.
- Verdict: removed old open questions 4, 5 and 6 as settled by G2, FAM-GATE-23 and S22; added documented gaps (no letter majority, no registry precedent, `--timeout` grammar, census blind spots).
- Deterministic checks: P1 to P6 re-scoped to the revised rules (08 and 17 removed; 05, 09, 10, 22 to 26 added); `exemptions.toml`, INFO, `did-not-run` and `unverified` reporting added.
- 2026-12-11 held-out 2: FAM-VOC-05: a missing `-V` is UX-CLI-08's SHOULD, not a finding here; P1 checks `-h` and `-V` meanings. Why: CLI-2 U7.
- 2026-12-11 held-out 2: FAM-VOC-22: applies only where a tool changes directory; `-C` binds to `--directory` unless taken; P1 updated. Why: CLI-2 U6.
- 2026-12-11 held-out 2: registry template gains `[exit] pending` (ARGS-CMD-15), `[exit] match_bit` (JDOC-SHAPE-12 grep-family exemption) and the `[json.binary_slots]` sibling (JDOC-NAME-06). Why: the held-out 2 exemptions need a declared registry key.

## Sub-artifacts

- [clijson-family-vocabulary/flag-and-short-letter-registry.md](clijson-family-vocabulary/flag-and-short-letter-registry.md): the cross-tool flag table measured over six surfaces, short letters per tool, same-name/same-concept tables, exit code per event, the PY-CLI-05 vs EXIT-03 resolution, and the registry format.
- [clijson-family-vocabulary/field-and-term-glossary.md](clijson-family-vocabulary/field-and-term-glossary.md): the concept-to-key map across ocx, grim, lore metadata and scripts, suffix semantics, domain terms, the "same concept?" test and the synonym lint.
- [clijson-family-vocabulary/followup-standard-flag-census.md](clijson-family-vocabulary/followup-standard-flag-census.md) (wave 2): 24 tools measured or read for concept spellings and short-letter meanings, the dangerous-letter ranking and the census-ranked glossary.

Grounding: [clijson-audit/ocx-argument-surface.md](clijson-audit/ocx-argument-surface.md), [clijson-audit/grim-argument-surface.md](clijson-audit/grim-argument-surface.md), [clijson-audit/scripts-and-secondary-clis.md](clijson-audit/scripts-and-secondary-clis.md), [clijson-audit/json-output-contracts.md](clijson-audit/json-output-contracts.md), [clijson-audit/config-inventory.md](clijson-audit/config-inventory.md), [clijson-topic-map.md](clijson-topic-map.md), [clijson-conflicts.md](clijson-conflicts.md), [clijson-heldout/cli-arguments.md](clijson-heldout/cli-arguments.md), [clijson-heldout/json-schemas.md](clijson-heldout/json-schemas.md).

## Key sources

| URL | Why |
|---|---|
| https://www.gnu.org/prep/standards/html_node/Option-Table.html | The oldest standard long-option table: `--quiet`/`--silent`, `--dry-run`, `--jobs`, `--force` |
| https://github.com/kubernetes/community/blob/master/contributors/devel/sig-cli/kubectl-conventions.md | Same meaning across commands; the only published short-flag table with conflicts; "update this list when adding new short flags" |
| https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/ | kubectl's `-f -l -n -o` bindings and the valued `--dry-run` that agents copy |
| https://helm.sh/docs/helm/helm_install/ | Valued `--version` and `--dry-run`, `-o` as format, `-l` as labels |
| https://pkg.go.dev/cmd/go | `-C dir` working-directory precedent; single-dash long flags |
| https://clig.dev/ | Standard flags; `-h` only means help; `-v` ambiguity; `--no-input` apart from `--yes` |
| https://fuchsia.dev/fuchsia-src/development/api/cli | Avoid short flags; irreversible commands long-only; `-c` must not mean two things |
| https://learn.microsoft.com/en-us/dotnet/standard/commandline/design-guidance | Reserved aliases, lowercase kebab, minimise short aliases |
| https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/activity-parameters | Standard parameter names with types; `Force` "does not allow security to be compromised" |
| https://github.com/salesforcecli/eslint-plugin-sf-plugin | The executable form of a flag registry: `no-h-short-char`, `no-duplicate-short-characters`, `dash-o`, `no-json-flag` |
| https://github.com/Azure/azure-cli/blob/dev/doc/authoring_command_modules/authoring_commands.md | Reuse argument names across commands; avoid a bare `name` |
| https://doc.rust-lang.org/cargo/commands/cargo-build.html | `--locked`, `--frozen`, `--offline`, `-j`, `-v`, `-q` semantics agents transfer |
| https://google.aip.dev/140 | Field-name rules; `uri` vs `url`; the abbreviation lint that would rewrite `identifier` |
| https://google.aip.dev/148 | Standard-field table and the `_name` caution |
| https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md | `kind` vs `type`, `{field}Ref`, units in names |
| https://raw.githubusercontent.com/microsoft/api-guidelines/vNext/azure/ConsiderationsForServiceDesign.md | "Same name for the same concept"; `At` and `Id` suffixes |
| https://github.com/opencontainers/image-spec/blob/main/descriptor.md | `digest` as the content identifier and the digest grammar |
| https://man.freebsd.org/cgi/man.cgi?query=sysexits&sektion=3 | Codes 64 and 65, and the "deprecated, retained for compatibility" notice behind the usage-class decision |
