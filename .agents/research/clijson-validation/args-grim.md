---
title: Phase 8 validation, cli-arguments skill run against the grim CLI
agent: adopter's agent, sole input /skills/cli-arguments/SKILL.md plus the depth files it routes to
model: claude-sonnet-5-5
date: 2026-12-11
target: grim 0.16.0 (installed binary under .ocx/toolchain; source checkout is at tag v0.17.1, so the binary lags the source by a minor)
---

# Task

"Add a flag `--timeout` to the install command and rename `--url` to `--registry-url`. Do it by the rules." Design only, no source edits. Work dir `/tmp/claude-1000/s/645331188365/scratchpad/validate/args-grim/`. `CHECKS` = the catalog's `skills/cli-json-reference/checks`.

Premise problem found first: `grim install` has no `--url` (probe: `grim install --url x` exits 64, unexpected argument). `--url` exists in three places with two meanings: `config registry add --url` (hidden alias of `--oci`, silent, since 0.6.x) and `publish --url` / `release --url` (project home page). The task was run as: add `--timeout` to `install`; retire the hidden `config registry add --url`, replacement name `--registry-url` as asked, then judge that name.

# Steps

All commands run with `HOME` set to an empty dir, stdin from `/dev/null`, `NO_COLOR=1`. `BIN` = `.ocx/toolchain/links/default/cli/content/bin/grim`.

1. Classify (SKILL.md Procedure 1). Surfaces: new valued flag (duration) -> value-grammar.md; rename/removal of a spelling -> surface-evolution.md; new flag name and `-` letters -> family-vocabulary.md; env var and config key for the new setting -> flag-env-config.md; set-up -> checks.md. Done condition met by reading the routing table. Read five depth files in full (about 1060 lines).
2. Setup. `cp "$CHECKS"/vocabulary.toml vocabulary.toml`, set `family = "grim"`, `[[tool]] name="grim" runtime="rust" owned=true env_prefix="GRIM"`; `retirements.toml` = `schema_version = 1`; `exemptions.toml`, `ledger.toml` likewise. exit 0.
3. Dump: `python3 -I $CHECKS/surface_dump.py --extractor help --vocabulary vocabulary.toml --retirements retirements.toml -o surface.json -- $BIN` -> exit 0, 0.28 s, 44 nodes, `lost=required,conflicts,requirements,overrides,delimiter,arity,hidden,deprecated,global,output_mode,hyphen_values_allowed,passthrough,config_key,stability,exit_codes`.
4. Lint: `surface_lint.py --vocabulary vocabulary.toml --exemptions exemptions.toml surface.json` -> exit 1, 0.13 s, 73 lines: 17 rule IDs, 5 ARGS-CMD-01 MUST, 3 FAM-VOC-02 MUST, 1 FAM-VOC-03 MUST, 1 SEAM-01 MUST, rest SHOULD. `did not run:` line lists 17 rows (ARGS-VAL-01, 12, 13, 14, 23; ARGS-EVO-07, 13, 15; SEAM-20, 22, ...).
5. `surface_lint.py --self-test` -> exit 0, 9.1 s ("127 cases passed, 60 of 60 rules covered"). Other five self-tests exit 0 in 2.2 to 5.7 s.
6. Diff as written: `surface_diff.py --baseline baseline/surface.json ...` -> exit 2, `cannot read: No such file or directory` (no baseline exists; the skill says "when a baseline exists", so correct, but see Friction 4).
7. Diff with a hand-built baseline and the design planted into a copy of the dump:
   - baseline = current dump plus hidden `--url` on `config registry add` (the help walk cannot see it); design dump = plus `install --timeout DURATION` and `config registry add --registry-url URL`, `--url` gone: exit 1, `ARGS-EVO-02 MUST: G02 BREAKING: '--url' removed`, plus FAM-GATE-21 SHOULD (no `KNOWN-MISSES.md` beside the baseline).
   - window stage (design dump keeps `--url`, carries `[[retirement]] old="config registry add --url" new="config registry add --registry-url" status="window" since="0.17.0" removal="0.19.0"`): exit 0.
   - removal stage (baseline holds the window row, current lacks `--url`, current row `status="removed"`): still exit 1 G02 (see Friction 9). A `[[break]]` ledger row with `rule="G02"`, pointer into the baseline, `subjects=["config registry add"]` -> `acknowledged:`, exit 0.
   - red demo from checks.md: exit 1 as required.
8. `schema_lint.py` as written: exit 2, `contract.toml: cannot read`. Built a `contract.toml` over `grim schema --kind config` (29 KB) with `direction="input" class="input-strict" role="config" reader="strict"`: exit 1, 0.09 s, 18 lines (2 MUST JDOC-NAME-01 kebab theme names x9, JDOC-NAME-16 x2). No `timeout` key exists in the config schema yet.
9. Argv probes (value-grammar.md blocks) with `SUB=install`, `SW=force`, `FLAG=kind`, from a scratch dir after `grim init`/`grim lock --offline`:
   - ARGS-VAL-01: `--force=true` exit 64, `--force=false` exit 64, `--force false` exit 64 (consumed as a path, message "'false' is not a path source"). Pass.
   - ARGS-VAL-21: `install -- -probe-value --offline` exit 64: `--offline` after `--` treated as an operand, as designed. Pass.
   - ARGS-VAL-28: `--kind=-probe-value` exit 64 naming the value, not an unknown option. Pass.
   - ARGS-VAL-29: `--kind -- --offline` exit 64, "a value is required". Pass.
   - ARGS-VAL-23: `--kind --force` exit 64 missing value. Pass.
   - ARGS-VAL-16: `--kind skill --kind rule` exit 64 "cannot be used multiple times". Pass.
   - ARGS-VAL-17: `--format JSON` exit 64, valid values listed. Pass.
   - ARGS-VAL-18 (`--timeout=30`, `--timeout=1500ms`): cannot run, the flag does not exist yet (`unexpected argument '--timeout'`). `did not run: ARGS-VAL-18 (flag not built)`.
   - ARGS-CMD-24: `install ./x ./y` exit 64 naming `./y`. Pass.
10. Env probes (flag-env-config.md block SEAM-05/06) with `BOOL_ENV=GRIM_OFFLINE`, `SUB=context --format json` (`offline` key is the echo path): banana exit 0 resolves false; `y` exit 0 false; `" 1"` exit 0 true (trimmed); `""` exit 0 false. All five are SEAM-05/06 failures. `GRIM_LOCKED=banana install` exit 0. `GRIM_LOG=banana` exit 0 with a note that it "is read as a log target".
11. Output probes (SEAM-20, 22, 23): `--json` rejected (exit 64, unexpected argument), `-o`, `--fields` rejected; `install --bogus --format json` exit 64 with empty stdout and a text stderr (no JSON document); `zz-no-such-command --format=bad` same; pty and pipe bytes equal, 0 ESC bytes.
12. ARGS-EVO-06 probe on the hidden alias: `config registry add oldx --url ghcr.io/example` exit 0, stderr empty (0 warning lines), stdout equal to the `--oci` run apart from the alias name. `--format json` run: stderr 0 `warning:` lines. `GRIM_DEPRECATIONS=deny` ignored (exit 0).
13. Source sweeps (read-only grep, `grimoire-rs/grimoire`): ARGS-EVO-07 block 132 hits; `config.rs:105 #[arg(long, alias = "url")] oci`; `declaration.rs:523 serde alias = "url"` (config key). ARGS-EVO-14 sweep of the old invocation: hits in `docs/.../commands.md:223`, `test/tests/test_config_registry.py:103`, two ADRs and a plan. ARGS-VAL-10 block: `export.rs:119-122 Option<Option<PathBuf>> num_args=0..=1`, `publish.rs:142`, `release.rs:137` (those two have `default_missing_value`, no `require_equals`). ARGS-VAL-22: `consent.rs:51 trailing_var_arg = true`. ARGS-VAL-26: `Command::new("/bin/sh") -c line` at `pipeline.rs:1256-1257` (hook runner, origin test needed).
14. json_sample_lint over `grim context --format json` and `grim install --format json`: exit 1, 0.08 s; with `cases.toml` (3 cases for install) and `--surface`: exit 1, 0.17 s, 49 findings, of which FAM-GATE-08 = 39.
15. `grimoire.lock` in the catalog repo: unchanged (`git status --short grimoire.lock` empty).

# Friction

Items 1 to 14 are count-of-record (14 items).

1. `--url` on `install` does not exist, and the skill has no step for "the premise of the request is wrong". The probe step ("probe `$BIN SUB --help` before first use") is only in the caller paragraph at the bottom, not in the Procedure. An agent must find `--url` by grepping every help page.
2. Classify (step 1) lists "a name or letter" but gives no step to find existing uses of the old name across the tool (which commands carry `--url`, with which meaning). FAM-VOC-13 "look it up in sibling tools' help" has no command; the registry has `--timeout` but no `--url` or `--registry` row, so a lookup finds nothing.
3. `owned = true` is the template default and the skill wants a parser-model dump for owned tools, but no script or exporter for clap ships (only the help walk and argparse-ast). For a clap tool an adopter cannot follow "dump from the parser model" with anything in `CHECKS`. Result: FAM-GATE-01 SHOULD on every run, and 17 `did not run` rows including the headline MUST rows ARGS-VAL-01/12/14/23 that nothing here executes.
4. The loop of `surface_diff.py` needs `baseline/surface.json` "at the last release tag, never main". The skill never says what to do when the only binary available is an installed release that lags (here 0.16.0 vs source tag v0.17.1; the dump carries `version=-`). The help walk cannot set `tool_version`, there is no `--tool-version` flag, so ARGS-EVO-09 and 10 are permanently `did not run`.
5. The design cannot be checked without building it: the skill offers no way to dump a planned surface. I had to hand-edit `surface.json` (and know its internal shape: `root.commands[].args[]` with `provenance`) to run the diff on the design. `surface.schema.json` is not routed from the SKILL.md.
6. `retirements.toml` row format for a flag: the skill shows only `old = "package upload"`. For a flag I guessed `old = "config registry add --url"`; the diff's `has_window` wants that exact `<command path> <flag>` form (diagnosed by reading `surface_diff.py` after four variants all printed G02). Not stated.
7. Surface-evolution row ARGS-EVO-02 says "a removal with a `window` row passes" but on 0.x (`tool_version` absent or below 1.0.0) G02 is raised regardless, and only a `[[break]]` row clears it. Same row in the current dump with `status="removed"` also does not clear it. The two statements (ARGS-EVO-02 and ARGS-EVO-09 "at 1.0.0 or later") need reconciling in the text, and the example for "ledger pointer" must be hand-derived from the first red output.
8. `exemptions.toml` `pointer`: the row says "exactly as the finding prints it" but a finding prints `grim publish --version` while the matching pointer is `publish --version` (tool prefix dropped). First attempt produced a stale-exemption MUST finding instead of a match.
9. Rule IDs with no row: surface_lint prints ARGS-VAL-08 (11 findings) and ARGS-VAL-19 (2) and lists ARGS-VAL-20 as ran. value-grammar.md says 08, 19 and 20 "did not pass the selection bar" and are "not reused", and SKILL.md's script table lists neither. An adopter gets a SHOULD finding with no rationale, no fix and no pin path.
10. `schema_lint.py` is in the unconditional command list; with no config schema it exits 2 with "contract.toml: cannot read". The skill does not say to skip it when the change adds no config key, nor how to produce a schema for a tool that has one (`grim schema --kind config` is tool-specific knowledge).
11. `--timeout` design needs an env var and a config key (SEAM-01 says every setting backed by env is `PREFIX_<KEY>`) but no step says whether a flag must have an env or config twin. flag-env-config.md rows only constrain it if it exists. Ask-the-owner list does not cover "does this setting get an env var".
12. SKILL.md step 4 "run the depth file's shell block for every touched MUST row" is not machine-parsable into one task: the blocks need a dozen variables (`SW`, `FLAG`, `MAP`, `DUR`, `STUB`, `BOOL_ENV`, `ENUM_ENV`, `LIST_ENV`, `SUB` with different meanings per file: in value-grammar `SUB` is a command name, in flag-env-config `SUB` must be a command whose `--format json` shows the resolved value). `SUB` is defined in two files with two meanings.
13. The step "Watch a probe fail once on a known-bad build before trusting its pass" has no known-bad build provided, and no fixture to derive one. I satisfied it for diff via the red demo only.
14. The probe environment (SKILL.md "Before you start") says to stub operands and use the tool's offline flag, but the tool needs a project file, a lock file and an installed client: three extra scratch setup steps (`grim init`, `grim lock --offline`) that exit 79 until done. The skill says only "a usage exit with another cause is not a rejection" and does not name the exit codes (grim uses 79 for no project and 78 for config).

# False positives

Count: 8 classes. Exceptions record: the exemption row worked (after the pointer fix), the `[[operand_pair]]` and `local_verbs` registry rows worked, nothing else did.

1. ARGS-CMD-01 MUST `config set VALUE`: `KEY VALUE` is an intrinsic pair (git config, npm config). Recording it worked: `[[operand_pair]] tool="grim" command="config set" operands=["KEY","VALUE"] category="intrinsic_pair"` removed the finding. Left `ARGS-CMD-03 SHOULD: operand name VALUE is generic` (a fair nit).
2. ARGS-CMD-06 SHOULD x5 (`fetch` "synonym of pull", `release` of `publish`, `describe` of `inspect`, `rm` of `remove`, `use` of `select`): grim's verbs are its documented vocabulary and `release`/`publish` are two different commands in grim (single versus batch). The registry is the template's, not grim's. `local_verbs = [...]` in the `[[tool]]` row cleared them; but the skill lists `local_verbs` under "Ask the owner", so an agent would stop here rather than apply it.
3. FAM-VOC-02 MUST `export plugin --description` "switch in one place and valued in another": the dump's second site is `publish --description`? No: both valued; the "switch" half comes from the template registry or a help walk mis-typing (no `value_type` on a help dump). Not verified further; treat as noise until FAM-GATE-31 reading is applied. The skill gave no instruction to reconcile it. Exemption row not attempted for it.
4. FAM-VOC-04b SHOULD `-k`/`-n` has no short row: the skill's own template registry pins no `-k`; a grim-specific registry row is the correct recording (a `[[short]]` row). Not a false positive of the tool, but 4 findings that are resolved by one registry edit.
5. ARGS-VAL-08 SHOULD x11 "pair states 0 default markers": the pair is a documented switch pair; a maintainer cannot act, no row. Reject until the row exists.
6. ARGS-CMD-12 SHOULD x6 "operands of add and remove are not a prefix of each other": `grim add REFERENCE` against `grim remove KIND NAME`; true observation (see True findings 4), noisy on `install`/`uninstall`.
7. JDOC-NAME-01 MUST x9 on `TuiTheme` const values `catppuccin-frappe`, `gruvbox-dark`, `tokyo-night` ...: enum values are the upstream palette names. The skill's mirror exemption (`[json].mirrors`, `borrowed`) is for whole third-party documents, not for an enum of upstream names; no per-value waiver path exists. A maintainer would reject.
8. JDOC-NAME-16 SHOULD `expand_levels` and `search_min_relevance`: a count and a ratio, not a quantity needing a unit. No waiver path other than an exemption row on a JSON-pointer pointer.

# Floods

Rule IDs with more than 20 findings on this tool:

- FAM-GATE-08 (39) from `json_sample_lint.py --cases cases.toml --surface surface.json`. Examples: `grim add: no success, empty, not_found, usage case`, `grim build: ...`, `grim completions: ...`. Judgment: real in the sense that the tool has no `cases.toml`, but the task wrote cases for one command, and the remaining 38 leaves are unrelated to `install`/`--timeout`; completions is not a JSON emitter at all (shell script output), so at least that leaf is a false positive. Needs per-leaf scoping or a `--only` flag; none exists.

No other rule exceeds 20. Largest others: ARGS-VAL-08 (11), ARGS-CMD-02/03 (9 each).

# Misses

Real defects visible on the tool that no check or row caught (or that a script said nothing about although the row is MUST).

1. ARGS-VAL-10 (MUST), the skill's own headline example, is not detected. `export plugin --project [<PATH>]`, `publish --compression [<COMPRESSION>]` and `release --compression [<COMPRESSION>]` are optional-value flags rendered `--x [<V>]` (no `require_equals`). The dump stores the value name as `<PATH>`/`<COMPRESSION>` with brackets and leaves `value_optional` unset, so `surface_lint.py` reports 0 ARGS-VAL-10 findings while listing the row under `ran:`. Source confirms `Option<Option<PathBuf>>`, `num_args = 0..=1` without `require_equals`. A green run says the row passed.
2. SEAM-20 (MUST) `--json` as exact alias of `--format json` is absent on every command (`grim context --json` exits 64). `surface_lint.py` prints `did not run: SEAM-20 (field global lost)` and `SEAM-21` ran with no finding. Only the probe found it.
3. UX-AGENT-03 / SEAM-20 recover-after-failed-parse: `grim install --bogus --format json` exits 64 with empty stdout and plain-text stderr. json_sample_lint only sees it when a `usage` case is authored (JDOC-SHAPE-29 MUST, found).
4. SEAM-05 and SEAM-06 (MUST/SHOULD): `GRIM_OFFLINE=banana`, `GRIM_OFFLINE=y` and `GRIM_LOCKED=banana` are accepted at exit 0; `GRIM_OFFLINE=" 1"` reads as true. No script touches env value grammar; found only with the probe block.
5. ARGS-EVO-06 (MUST): the silent hidden alias `--url` (clap `alias = "url"`, the skill's "wrong" example). The dump cannot see hidden flags, ARGS-EVO-07 says `did not run (field hidden lost)`, so the alias is invisible to every script; only a source grep and the probe found it. The config key alias `url` (`serde(alias = "url")`) is a second silent alias with no row to cover a config key rename in the surface scripts at all.
6. ARGS-VAL-22 (MUST) `hook consent` `trailing_var_arg = true, allow_hyphen_values = true` hidden command: found by source grep only.
7. `grim remove KIND NAME` and `grim why KIND NAME`: the dump found them (ARGS-CMD-01), good. But `install --kind` has `[possible values: skill, rule, agent]` while `remove/why` KIND takes seven kinds including `bundle, mcp, hook, settings`: enum drift between commands; ARGS-VAL-17 does not compare enum sets across commands.
8. `--client claude,,codex` accepts an empty list element silently (exit 0). No row addresses empty list items (SEAM-07 covers only empty env).
9. `GRIM_LOG=banana` and `--log-level=banana` exit 0 after a note (falls through to default): SEAM-05 "never fall through" violated; the probe block names `ENUM_ENV` but a log-level setting is not obviously an "enum env" to the agent.

# True findings

Top five, with the concrete failure scenario each.

1. **The task's own rename target is a silent alias.** `config registry add --url` is clap `alias = "url"` with no warning, no `retirements.toml` row, no `GRIM_DEPRECATIONS` switch. Scenario: an agent edits the attribute to `alias = "registry-url"` as a "rename", deletes `--url`, and every script and doc (`commands.md:223`, `test_config_registry.py:103`, ADRs) that still passes `--url` fails with a generic clap error at exit 64 with no replacement named (ARGS-EVO-02, 06, 08; classification G02, one ledger row required). Correct plan below.
2. **`--registry-url` is the wrong target name.** The concept "registry locator" already has three spellings: global `--registry <REGISTRY>` (host), `config registry add --oci` (ref), `--index` (URL). A fourth name breaks FAM-VOC-13 and FAM-VOC-03 spirit, and `--url` also means "project home page" on `publish`/`release`, so after the change `--url` would be retired on one command and live on two others (FAM-VOC-02 one name one meaning, ARGS-EVO-05 "never give a retired name a new meaning" is not triggered but a caller guess `config registry add --url` now errors, `publish --url` works). Propose: retire the hidden `--url` toward the existing `--oci`, not toward a new name, and ask the owner.
3. **`--timeout` registry row already exists (duration, `DURATION`, scope command)**: declare it `#[arg(long, value_name = "DURATION", value_parser = parse_duration)]` using the one shared parser for flag, `GRIM_TIMEOUT` and config key `timeout` (ARGS-VAL-18, SEAM-01, 02, 05). Scenario avoided: `--timeout 30` reads as 30 s on one command and 30 ms on another; `GRIM_TIMEOUT=banana` is silently ignored the way `GRIM_OFFLINE=banana` is today.
4. **ARGS-CMD-01 MUST on `remove KIND NAME`, `uninstall`, `why`, `release PATH REFERENCE`.** Two required positionals of different kinds; `release PATH REFERENCE` is the skill's own failure example. Scenario: `grim release registry/repo:1.0 ./skill` swaps the order and fails at exit 64 only after the path check. Any new flag added next to them (like `--timeout` on install) inherits the shape; install itself has one optional operand and is clean.
5. **Env values accepted silently (SEAM-05/06).** `GRIM_OFFLINE=banana` runs online, `GRIM_OFFLINE=y` runs online, `GRIM_LOCKED=banana` is ignored. Scenario: a CI file sets `GRIM_OFFLINE=true` as `yes please` or `y` expecting a hermetic run and fetches from the network. Adding `GRIM_TIMEOUT` the same way would repeat the defect.

Further real findings from the lint: `fetch --out` forbidden synonym of `--output` (FAM-VOC-03 MUST, exit class real); `publish --version` valued while the family registers `--version` a switch (FAM-VOC-02 MUST, resolved by one exemption row); `export plugin --project [<PATH>]` optional-value swallow (Misses 1).

# Design output (what the agent would hand the owner)

Clap attributes:

```rust
// install: new flag, shared duration parser, env via the resolver (SEAM-01, 11), not clap env =
/// Per-operation network limit as <DURATION> (30s, 1500ms, 5m). Env: GRIM_TIMEOUT. Config: timeout.
#[arg(long, value_name = "DURATION", value_parser = parse_duration)]
timeout: Option<Duration>,

// config registry add: hidden old spelling that warns then forwards (ARGS-EVO-06, 13, 07)
#[arg(long = "url", hide = true, value_name = "OCI")]
url_deprecated: Option<String>,
// after parse:
// eprintln!("warning: --url is deprecated and will be removed in 0.19.0; use --oci");
// oci.get_or_insert(url_deprecated.take()...)
```

If the owner insists on `--registry-url`: add it as a second `#[arg(long, conflicts_with = "oci")]`, same forward and warning text naming `--registry-url`; do not use `alias`.

Deprecation plan (0.x: 2 minors and 120 days, ARGS-EVO-11): open the window in 0.17.2 or 0.18.0; `removal = "0.20.0"`; at 0.20.0 the row becomes `status = "removed"` with `error: --url was removed in 0.20.0` and `help: use --oci` on stderr, exit 64, empty stdout (ARGS-EVO-08); breaking marker commit `feat(cli)!:` (ARGS-EVO-01); ledger `[[break]]` G02 row naming the callers to change; keep config key alias `url` under its own row (exit 78 tombstone for config).

Registry rows (every one needs owner approval per SKILL.md "Ask the owner"):

```toml
# retirements.toml
schema_version = 1
[[retirement]]
old = "config registry add --url"
new = "config registry add --oci"
status = "window"
since = "0.17.2"
removal = "0.20.0"

# vocabulary.toml additions
[[operand_pair]]
tool = "grim"
command = "config set"
operands = ["KEY", "VALUE"]
category = "intrinsic_pair"
# [[tool]] local_verbs = ["fetch", "release", "describe", "use", "rm"]   (owner decision)
# [[env_exception]] none needed: GRIM_TIMEOUT derives from --timeout
```

Exemption: `FAM-VOC-02`, tool `grim`, pointer `publish --version`, decision file required (draft kept at `decisions/version.md` in the work dir).

# Crashes

None. No script took more than 9.1 s (`surface_lint.py --self-test`); every real run was under 0.3 s. Exit codes: 0 clean, 1 findings, 2 usage or unreadable input (baseline missing, contract missing). Expected, no tracebacks. Unreadable-input messages name the file.

# Verdict: could an agent with only this skill finish the task? partly

It finishes the mechanical part (dump, lint, diff, ledger, retirement rows, the tombstone and warning text, the exemption and operand-pair recording) and gets two real MUST findings, the silent alias and the ARGS-CMD-01 shapes, from the scripts. It stalls or goes wrong in six places: (1) it cannot learn that the task premise is wrong without grepping every help page, and cannot see the hidden `--url` at all in any dump; (2) the headline MUST row ARGS-VAL-10 passes silently on three real violations because the help walk reads `[<V>]` as a plain value; (3) nothing exercises a design before it is built, so the diff step needs hand-edited JSON; (4) the diff rule text ("window row passes") disagrees with the script's 0.x behaviour, and the retirement row format for a flag and the exemption pointer form are guessed; (5) findings for ARGS-VAL-08 and 19 have no row; (6) env, `--json` and usage-JSON rows (SEAM-05, 06, 20) are decided only by probe blocks needing a dozen hand-set variables, which the agent had to improvise. A careful agent reaches a correct design; a hurried one trusts the green `ran:` line and ships `alias = "registry-url"`.
