---
title: "ocx CLI argument surface audit (numbers first)"
agent: "sonnet subagent, workflow program clijson, audit step 1"
model: "claude-sonnet-5-5 (Sonnet 5.5)"
date: 2026-12-11
scope: "ocx CLI (Rust, clap) at /home/mherwig/dev/ocx-sh/ocx, HEAD fae8ca750 (v0.7.0 pre-release, 152 commits after v0.6.8). Argument surface only: commands, flags, positionals, env vars that stand in for flags, deprecation. Not the JSON reports. Not the other fleet tools."
method: |
  Three sources, cross-checked. (1) Machine contract: crates/ocx_schema/tests/golden/cli.json (generated from the clap tree, 88 command nodes, 504 args, 154 env entries), parsed with a python3 -I script (flat tables below). (2) Live binaries, run read-only in /tmp: the installed ocx 0.6.8 (`ocx version`) and the repo debug build target/debug/ocx 0.7.0 (built 2026-12-09 20:03, 85 min before the commit that added --layers-from; so 2 flags in the golden are missing from its help). (3) clap source under crates/ocx_cli/src. Exact commands are inline next to every result in "Measurements". Work dir for scripts: the session scratchpad; no repo file was written except this report.
---

# ocx CLI argument surface audit

Authoritative order when sources disagree: golden `crates/ocx_schema/tests/golden/cli.json` (generated from clap, byte-tested) > clap source > website reference `website/src/content/docs/reference/command-line/*.md` (generated from help, gated by `task website:reference:check`) > `.claude/rules/*.md` prose > installed `ocx` 0.6.8 (stale: 10 commands fewer than HEAD, and help text differs, e.g. `--config` in `ocx --help` vs `reference/command-line/index.md`). In practice the golden wins because a test fails when it drifts (`.claude/rules/subsystem-interface-contract.md:51-61` counterpart table).

## Verdict on the hypothesis

The requester's diagnosis ("arguments are inconsistent and need rules") is **mostly contradicted for ocx**. Evidence:

- 170 distinct long flag names across 437 flag instances. 82 names are used in more than one command, covering 349 instances (79.9%). Of those 82, **72 are identical in every attribute** (value type, choice set, short letter, value name, repeatable, arg arity, default, require_equals). Zero names have two value types. (M3)
- 100% of long flags are kebab-case (0 violations of 437). 100% of choice values are lowercase `[a-z0-9_]+` (0 violations across 39 choice flags). 100% of the 57 public env vars start `OCX_`. (M4)
- Nine machine rules already run in `task verify` over `cli.json` (C01-C09, `crates/ocx_sdkgen/src/lint.rs:84-92`), with 9 permanent CLI exemptions (1 x C02, 8 x C08; `crates/ocx_schema/contract/exemptions.toml`). A ratchet reds on stale exemptions.
- Optional-value flags (7) all use the same grammar: `require_equals=true`, `0..1` args. 46 `--X`/`--no-X` pairs follow one convention (`.claude/rules/subsystem-cli.md:99`).

Where the hypothesis **holds** (concentrated, not diffuse): (a) the 15 root flags are rejected after the subcommand, (b) `--version` does not exist, (c) a few flag names are semantically overloaded (`--force`, `--output`, `--verbose`, `--global`), (d) verb vocabulary collides across the project tier and the `package` tier, (e) value-name and positional-name spelling drifts, (f) three list-value grammars. Counts below.

Both (a) and (b) contradict **shipped catalog rules**: `skills/ux-cli/SKILL.md:49` (UX-CLI-08, `--version`) and `:52` (UX-CLI-12, global flags before and after, no short letter changing meaning below root). The fleet's reference tool would fail its own catalog; the catalog rule needs a stated exemption mechanism (ocx has one for `-g`: `exemptions.toml:5-9`) or the rule is not portable as written.

## Counts (HEAD fae8ca750, from golden cli.json unless noted)

| Metric | Value | Command / source |
|---|---|---|
| Command nodes | 88 = root + 87 commands | M1 |
| Visible commands | 84 (26 top-level) | M1, `target/debug/ocx -h` walk |
| Hidden commands | 3 (`launcher`, `launcher exec`, `launcher shim`) | `crates/ocx_cli/src/command/launcher.rs:23`, `command.rs:343-345` |
| Group nodes (non-root) | 10 (9 visible) | M1 |
| Leaf commands | 77 (75 visible) | M1 |
| Max depth | 3 (`package cascade check`) | M1 |
| Flags (long, per command instance) | 437 (428 visible, 8 hidden + 1 on hidden `launcher shim`) | M2 |
| Distinct long names | 170 | M3 |
| Switches (no value) | 207 (47.4%) | M2 |
| Value-taking | 230 (string 87, path 54, choice 39, platform 32, identifier 11, integer 7) | M2 |
| Optional-value flags | 7 (all `require_equals`) | M5 |
| Repeatable flags | 41 instances; 38 repeatable positionals | M2 |
| Short flags | 78 instances, 15 letters, 17.8% of flags | M6 |
| Root flags | 15, **0 declared `global`** | M7 |
| Positionals | 67 across 59 commands (46 required, 38 repeatable) | M8 |
| Required flags (must be given) | 12 | M2 |
| Flags with a value default in cli.json | 10 of 230 valued | M2 |
| Flags with an env var | 11 linked in cli.json (`flag` field) + 12 more by name (34 instances) = 23 flag names of 170 | M9 |
| Env vars | 154 entries: 57 public, 93 foreign, 4 plumbing | M9 |
| Median flags per leaf | 4 (mean 5.5, max 21 `package push`) | M2 |
| Installed 0.6.8 | 74 commands, 345 flags | M1 |
| Delta HEAD vs 0.6.8 | +10 commands: `config upgrade`, `config why`, `export`, `import`, `index sign`, `package export`, `package import`, `package vendor`, `patch push`, `vendor` | M1 |

## Full command tree (HEAD, `target/debug/ocx`, from `-h`)

- env (leaf) - Compose and print the toolchain environment
- add (leaf) - Add one or more package bindings to ocx.toml
- clean (leaf) - Remove unreferenced objects, stale temp directories and the entry-point directories of oth
- config (group) - Manage the corporate managed-configuration tier
  - setup (leaf) - Adopt (or clear) the corporate managed-config tier
  - update (leaf) - Refresh the managed-config snapshot from the registry
  - upgrade (leaf) - Move this host to the successor its configuration names
  - why (leaf) - Explain where the configuration comes from and which layer decided each key
  - test (leaf) - Check a config file and preview the configuration it would produce
  - push (leaf) - Publish a config file as a `config.v2` document
- direnv (group) - direnv integration (init writes .envrc; export emits the env block)
  - init (leaf) - Write a `.envrc` wiring `ocx direnv export` into direnv
  - export (leaf) - Print stateless shell exports for the project toolchain (direnv entry point)
- index (group) - Inspect the package index and refresh the local copy
  - catalog (leaf) - List available repositories in the registry
  - list (leaf) - List available versions of a package
  - update (leaf) - Refresh the local index for one or more packages
  - sync (leaf) - Refresh every package one or more registries' catalogs list
  - regenerate (leaf) - Rebuild a local index source's catalog from the root documents on disk
  - sign (leaf) - Sign a local index catalog
- about (leaf) - Print OCX version, registry, platform, shell, and home directory
- init (leaf) - Create a minimal ocx.toml in the current directory
- lock (leaf) - Resolve package tags to digests and write ocx.lock
- login (leaf) - Authenticate to a registry and persist credentials
- logout (leaf) - Remove credentials for a registry
- update (leaf) - Re-resolve declared tags against the registry; the default group or a subset
- upgrade (leaf) - Move declared tags in ocx.toml to the newest published release
- vendor (leaf) - Write the project's tools, entry points and a manifest to a relocatable directory
- package (group) - Operations related to packages (e.g. bundling or deploying)
  - announce (leaf) - Observe an owner-curated set of registry tags and publish the rebuilt entry into the index
  - attest (leaf) - Attach an in-toto attestation to a published package manifest
  - cascade (group) - Audit and repair the rolling tags a published package cascades into
    - check (leaf) - Report where a package's rolling tags disagree with its versions
    - repair (leaf) - Re-point a package's rolling tags at the content its versions imply
  - claim (leaf) - Claim a package in the index so its tags can be announced
  - copy (leaf) - Promote an already-published package to another registry or repository
  - create (leaf) - Creates an archive from a local package directory
  - description (group) - Publish or fetch a package repository's catalog description
    - push (leaf) - Push or update description metadata for a package repository
    - pull (leaf) - Show description metadata (title, description, keywords) for one or more packages
  - deps (leaf) - Show the dependency tree for one or more installed packages
  - env (leaf) - Print the resolved environment variables for one or more installed packages
  - export (leaf) - Write packages and their blobs to a directory or archive file for offline transfer
  - import (leaf) - Import packages from an export directory or archive without network access
  - inspect (leaf) - Inspect one or more package references (platforms, metadata, or resolution chain)
  - install (leaf) - Install packages from a local or remote index (no `ocx.toml` touched)
  - prune (leaf) - Delete tags from a package's registry repository, guarded by the index
  - pull (leaf) - Downloads packages into the local object store without creating install symlinks
  - push (leaf) - Publish a package's layers and metadata to a registry
  - receipt (leaf) - Print the build receipt `ocx package create` wrote beside a bundle
  - sbom (leaf) - List or extract the SBOM attestations a published package carries
  - select (leaf) - Set the current version of one or more packages
  - deselect (leaf) - Remove the current-version symlink for one or more packages
  - sign (leaf) - Sign a published package's manifest (keyless Sigstore, via OCI Referrers)
  - test (leaf) - Materialize a package locally (no registry round-trip) and run a command in its env
  - vendor (leaf) - Write packages, launchers and a manifest to a relocatable directory
  - verify (leaf) - Verify a published package's Sigstore signature (keyless, via OCI Referrers)
  - exec (leaf) - Runs installed packages
  - uninstall (leaf) - Remove an installed candidate for one or more packages
  - which (leaf) - Resolve installed packages and print their package-root (or, with `--candidate`/`--current
- patch (group) - Manage patch overlays for a project
  - freeze (leaf) - Freeze companion package digests to a snapshot for reproducible builds
  - sync (leaf) - Pin patch rule sets from the registry; refresh older descriptors
  - publish (leaf) - Publish a patch descriptor to the patch registry
  - push (leaf) - Publish a patch rule document to the patch registry
  - test (leaf) - Compose a patch rule document onto a base locally, without publishing
  - why (leaf) - Show which companion contributes each patched env var to a base, and by which rule
- pull (leaf) - Pre-warm the object store, then render the project toolchain
- remove (leaf) - Remove one or more package bindings from ocx.toml
- exec (leaf) - Run a command with the composed environment from the project toolchain
- export (leaf) - Write every package the project lock pins to a directory or archive file
- import (leaf) - Assemble the project lock's packages from an export directory or archive, offline
- shell (group) - Open your shell inside the project environment
  - allow (leaf) - Consent to a project's shell activation
  - completion (leaf) - Generate shell completion scripts
  - revoke (leaf) - Withdraw a project's consent stamp
  - state (leaf) - Report the shell integration's state, and why it is inert when it is
- self (group) - Manage the OCX installation itself (PATH activation, completions, self-update)
  - activate (leaf) - Sourced from `$OCX_HOME/env.sh` at shell startup to activate OCX in the current shell. Pre
  - setup (leaf) - Create or refresh OCX shell integration
  - update (leaf) - Update OCX itself to the latest released version. Without `--check`, downloads the newest 
- status (leaf) - Show what ocx.toml and ocx.lock declare, without resolving anything
- inspect (leaf) - Inspect what the project toolchain resolves to, without installing
- version (leaf) - Print the version of OCX
- launcher (hidden group): launcher exec, launcher shim (hidden, internal)

Aliases (visible): `remove` = `rm` (`command.rs:395`), `exec` = `x` (`command.rs:422`), `package exec` = `x` (`command/package.rs:498`), `index list` = `ls` (`command/index.rs:31`). 4 aliases on 4 commands, 3 distinct spellings; `package uninstall`, `package list`-style commands have none. Choice-value aliases: `--shell=sh` resolves to `dash`, `--ci=github-actions`/`gitlab-ci` (`.claude/rules/subsystem-cli.md:97,145`).
Hidden group: `launcher` (generated entry-point launchers; `launcher.rs:23`).

## Measurements (every number re-runnable)

`G=/home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/tests/golden/cli.json`, `B=/home/mherwig/dev/ocx-sh/ocx/target/debug/ocx`.
`F='[.root | recurse(.commands[]) | . as $n | .args[] | select(.long) | .+{cmd:($n.path|join(" "))}]'` flattens every long flag with its command path. Positionals are args with no `.long`.
`walk.sh` recursion (bash; zsh does not word-split, so run it with `bash`):
`walk(){ local p="$*"; echo "$p"; for c in $($B $p -h 2>/dev/null | awk '/^Commands:/{f=1;next} /^[A-Za-z]/{f=0} f&&/^  [a-z]/&&$1!="help"{print $1}'); do walk $p $c; done; }; walk`

| # | What | Command | Result |
|---|---|---|---|
| M1 | Command nodes | `jq '[.root\|recurse(.commands[])]\|length' $G` | 88 |
| M1 | Leaves | `jq '[.root\|recurse(.commands[])\|select(.commands\|length==0)]\|length' $G` | 77 |
| M1 | Visible nodes by help walk | `bash walk.sh $B \| wc -l` (counts root) | 85 (84 commands) |
| M1 | Installed 0.6.8 walk | `bash walk.sh ocx \| wc -l` | 75 (74 commands) |
| M1 | Delta HEAD vs 0.6.8 | diff of the two walks | 10 paths, listed in Counts |
| M1 | Visible flag lines, HEAD / 0.6.8 | per node `$B $p -h \| awk '/^Options:/{f=1;next} /^[A-Za-z]/{f=0} f&&/^ {2,6}-/' \| grep -vc -- --help`, summed | 425 / 344 (python parse of the same text: 426 / 345; the grep drops one flag whose help mentions `--help`) |
| M1 | HEAD help vs golden flags | set diff per node | only `package push --layers-from`, `package test --layers-from` missing from the binary (stale build); golden is HEAD |
| M2 | Flags | `jq "$F\|length" $G` | 437 |
| M2 | Switches | `jq "$F\|map(select(.value.type==\"switch\"))\|length" $G` | 207 |
| M2 | Hidden flags | `jq "$F\|map(select(.hidden))\|length" $G` | 8 |
| M2 | Repeatable | `jq "$F\|map(select(.repeatable))\|length" $G` | 41 |
| M2 | Required flags | `jq "$F\|map(select(.required))\|length" $G` | 12 (`config push --identifier`, `index sign --registry`, `vendor/export/package export/package vendor --output`, `package attest --predicate --type`, `package claim --repository`, `package test --identifier`, `patch publish --descriptor`, `patch push --identifier`) |
| M2 | Positionals | `jq '[.root\|recurse(.commands[])\|.args[]\|select(.long\|not)]\|length' $G` | 67 (4 on hidden `launcher`) |
| M3 | Distinct long names | `jq "$F\|map(.long)\|unique\|length" $G` | 170 |
| M3 | Multi-use names / instances | `jq -c "$F\|group_by(.long)\|map(select(length>1))\|[length,(map(length)\|add)]" $G` | [82,349] |
| M3 | Multi-use names identical in value type, short, repeatable, arity, default, require_equals | `jq "$F\|group_by(.long)\|map(select(length>1 and ((map({t:.value,s:.short,v:.repeatable,n:.num_args,d:.default,r:.require_equals})\|unique\|length)==1)))\|length" $G` | 77 of 82; adding value name (from `-h` text, python regex `<NAME>` after the long) gives 72 of 82 |
| M3 | Names that differ, by attribute | python over the flat table | short: `force`, `global`; value name: `group`, `registry`, `output`, `tags`, `script`, `descriptor`; repeatable: `group`, `platform`; arity: `shell`; value type: none |
| M4 | Non-kebab long flags | `jq "$F\|map(.long\|select(test(\"^[a-z][a-z0-9]*(-[a-z0-9]+)*\$\")\|not))\|length" $G` | 0 |
| M4 | Choice values outside `[a-z0-9_]+` | `jq '[.root\|recurse(.commands[])\|.args[]\|.value\|select(.type=="choice")\|.choices[].value\|select(test("^[a-z0-9_]+$")\|not)]\|length' $G` | 0 (of 39 choice flags) |
| M4 | Public env not `OCX_` | `jq '[.env[]\|select(.visibility=="public" and (.name\|startswith("OCX_")\|not))]\|length' $G` | 0 of 57 |
| M5 | Optional-value flags | `jq "$F\|map(select(.value.type!=\"switch\" and .num_args.min==0))\|length" $G` | 7: `env/package env --shell --ci`, `package push --build-timestamp --ci-annotations`, `self activate --shell`; all `require_equals` (`jq "$F\|map(select(.require_equals))\|length" $G` = 7) |
| M6 | Short flags | `jq "$F\|map(select(.short))\|length" $G` | 78: p 32, g 14, o 9, i 6, v 5, m 3, and c r q l u f j s d once each |
| M7 | Root flags / global | `jq '[.root.args[]\|select(.global)]\|length' $G`; `jq '.root.args\|length' $G` | 0 global of 15 |
| M7 | Root flag after subcommand | `for f in "--config /x" "--project ." --global --remote --offline --frozen "--format json" --json --quiet "--jobs 1" "--index /x" "--blob-dir /x" "--blob-cache-dir /x" "--log-level info" "--color never"; do $B about $f; done` and `-c -g -r -q -l` | all 20 spellings exit 64 `unexpected argument` (run on `about`; every command parses the same way, golden `global:false` x15); before the subcommand (`$B --format json about`) exit 0 |
| M7 | Docs state the rule | `website/src/content/docs/reference/command-line/index.md:6` | "Options before the command name apply to every command." |
| M8 | Positional shapes | flat table, see Positionals | 67; names in section 6 |
| M9 | Env entries | `jq '.env\|length' $G` | 154 (57 public, 93 foreign, 4 plumbing) |
| M9 | Env linked to a flag in cli.json | `jq '[.env[]\|select(.flag)]\|length' $G` | 11, all root flags (`crates/ocx_cli/src/app/env_flags.rs:9-21`) |
| M9 | Env that matches `OCX_`+SCREAMING(flag) by name only | python | 12 flag names, 34 instances: `lazy-mode lazy-report managed-config no-completion no-consent no-hook no-modify-path no-verify records-dir records-name sigstore-trusted-root toolchain-activate` |
| M10 | `--X`/`--no-X` pairs | `jq "$F\|group_by(.cmd)\|map(map(.long) as \$s\|map(select(.long\|startswith(\"no-\"))\|.long[3:]\|select(. as \$x\|\$s\|index(\$x)))\|length)\|add" $G` | 46 pairs; 58 `no-` flags total |
| M10 | Orphan `--no-X` | same, minus pairs | 12 flags, 5 names: `no-tty` 5, `no-cache` 4, `no-libc-lint`, `no-default-annotations`, `no-modify-path` (all off-switches for a default-on behaviour; no positive twin exists or is needed) |
| M11 | Shared leaf names | `jq '[.root\|recurse(.commands[])\|select(.commands\|length==0)\|.path\|last]\|group_by(.)\|map(select(length>1))\|length' $G` | 16 of 53 distinct leaf names; 40 of 77 leaves carry one |
| M12 | Retired spellings | `jq -c .retired $G`; `OCX_LOG=x $B about; echo $?` | 2 (`OCX_NO_COMPLETIONS`, `OCX_LOG`), both `removed`; use exits 78 with `error: OCX_LOG is no longer read; set OCX_LOG_LEVEL instead` |
| M13 | Churn, baseline (2026-11-18) vs golden (2026-12-09) | python set diff of `crates/ocx_schema/contract/baseline/cli.json` vs golden | removed: `run`, `package info`, `package describe`; added 10 commands; flags removed 25, added 83; `contract/ledger.toml` holds 78 acknowledged breaks (`grep -c '^\[\[' ledger.toml`) |

## Documented conventions and what enforces them

| Convention | Source | Enforced by |
|---|---|---|
| One meaning per short letter (IC-11) | `.claude/rules/subsystem-interface-contract.md:38` | lint C02 (`lint.rs:85`); 1 exemption `-g` (`exemptions.toml:5-9`, `context_options.rs:43-47`) |
| One value type per flag name; `--output`/`-o` for destinations (IC-12) | `:39` | C04, C06 |
| Env name = `OCX_` + SCREAMING(flag); `OCX_NO_X` for negatives (IC-13) | `:40` | C05 |
| Defaults are literals; env applied in `ContextOptions`, not clap (IC-20) | `:47` | C07 |
| Secrets never on argv (`--key` names a reference) | `exemptions.toml:25-` | C08, 8 exemptions for `--key` |
| Every leaf declares an output mode | `:48` | C09 |
| `-file`/`-path` suffix only for flags that write | `.claude/rules/subsystem-cli.md:84-88`, `quality-cli-help.md` Warn tier | by hand only (no lint) |
| `--X`/`--no-X` via `options/<name>.rs` structs with `overrides_with` | `.claude/rules/subsystem-cli.md:99-107` | by convention; 36 shared option files under `crates/ocx_cli/src/options/` |
| Optional-value flags `require_equals` | `subsystem-cli.md:90-97` | by convention (7/7 comply, M5) |
| Help text ASCII, no internal references | `quality-cli-help.md` | tests `cli_help_text_is_ascii`, `cli_help_text_has_no_internal_references` |

Not machine-enforced anywhere (no C rule, no test): positional names and order, value-name spelling, verb vocabulary, `-f`/short-letter coverage, list-value grammar, duration grammar, root-flag position, `--version`. Every smell below falls in that set.

## Inconsistency classes, counted

Class counts use the golden (437 flags) and `-h` text for value names. "Count" = instances unless stated.

### 1. Same concept under different flag names

| Concept | Spellings | Count | Evidence |
|---|---|---|---|
| Parallelism, `0` = auto | `--jobs <N>` (root, no short) vs `--threads -j <THREADS>` (`package create`) | 2 names; `-j` (the make/ninja letter) bound to the less general one | `context_options.rs:108`, `package_create.rs:62` |
| Don't-write preview | `--dry-run` 8 uses; `--check` 6 uses (`lock`, `update`, `upgrade`, `config update`, `config upgrade`, `self update`) | 2 names, 14 uses. `--check` also changes exit code on `update` (65 when a pin would move) | M2 + help of `update --check` |
| Output sink | `--output -o` 9; `--export-file` 2 (`env`, `package env`); `--save-readme`/`--save-logo` (`package description pull`); `--junit` (`package test`); `--tags-file` writer (`package push`, `package cascade repair`, `package prune`) | 5 spellings | `subsystem-cli.md:86-88` explains the `-file` carve-out |
| Which package a command targets | flag `--identifier -i` (6: `config push`, `package copy/create/push/test`, `patch push`) vs positional `<IDENTIFIER>` (5 in `package`: `attest`, `description push`, `sbom`, `sign`, `verify`) vs positional `<PACKAGE>` (3: `announce`, `claim`, `prune`) vs `<SOURCE>` (`copy`) vs `--to` (`copy`) vs `--repository` (`claim`) | 6 spellings; 3 of the flag uses make it a **required flag** (`config push`, `package test`, `patch push`) | Positionals table; M2 |
| Registry | `--registry` (3, value `REGISTRY` or `HOST/PATH`), `--to <REGISTRY>`, `--index-repo`, positional `<REGISTRY>` (`login`, `logout`, `index catalog/sync/regenerate`) | 4 spellings, 2 value shapes | help of `index sign`, `patch publish`, `package copy` |
| Link write mode | `--link-mode`, `--symlink-mode`, `--hardlink-mode` (`vendor`, `package vendor`) vs `--link <PATH>` (4 commands) vs `--select`/`--candidate`/`--current` | 3 families | `subsystem-interface-contract.md:61` |
| Projects' groups | `-g/--group` repeatable+comma (11), single (`add`), single (`remove`) | see class 8 | M3 |
| Duration/time units | `--pause <DURATION>` (`4h`, `3d`), `--expires-in-days <DAYS>` (integer, 0-366), env `OCX_UPDATE_CHECK_INTERVAL` (`\d+[smhd]?`, bare digits = seconds) | 3 grammars for 3 inputs; `--pause` and the env var both want a duration but accept different forms (bare digits are seconds in the env var and not documented for `--pause`) | `package_*`, `reference/environment.md` |

### 2. Same flag name, different meaning

| Name | Uses | Meanings | Evidence |
|---|---|---|---|
| `--force` | 6 | (a) ignore the registry, collect everything (`clean`); (b) overwrite a user-edited managed block (`config setup`, `self setup`); (c) overwrite an existing file (`direnv init`, `package create`); (d) delete tags the index does not mark ephemeral (`package prune`) | M2 help text. 4 meanings in 6 uses. Only `package create` has `-f` (1 of 6) |
| `--output -o` | 9 | file or directory (`package create`), directory only (`vendor`, `package vendor`, `package announce/claim` "rendered entry"), file or `-` stdout (`package sbom`), dir that must not exist (`package test`), directory or archive file (`export`, `package export`) | value names `DIR` 2, `DIRECTORY` 2, `OUTPUT` 2, `PATH` 3 |
| `--verbose -v` | 5 | 4 meanings: list unmoved bindings (`update`, `upgrade`); decode state (`shell state`); host digests (`status`); build provenance (`version`) | M2 |
| `--global` / `-g` | 2 + 13 | root: select the global toolchain; `patch publish --global`: publish descriptor for every base (no short); `-g` after subcommand: `--group` | exempted C02 |
| `--type` | 3 | `package attest`: declare predicate type; `package sbom`, `package verify`: filter | M2 |
| `--registry` | 3 | bare host (`index sign`) vs `HOST/PATH` (`patch publish`, `patch test`) | M2 |
| `--self` | 6 | public/private env surface; `patch test/why`: the base's own surface vs consumers' | help text |
| `--shell` | 4 flags + 1 command | flag `--shell[=NAME]` (emit shell code) vs `shell completion --shell SHELL` (required) vs command `ocx shell` | M3 `shell` arity 0..1 vs 1..1 |

Count: **6 names with two or more meanings** (`--force`, `--output`, `--verbose`, `--global`, `--type`, `--registry`); `--self` and `--shell` are near-misses.

### 3. Short letters that change meaning

1 letter: `-g` (root `--global`, below root `--group`), documented, exempted, linted (`exemptions.toml:5-9`). Singleton letters bound to one command only: `-f` (`package create --force`), `-j` (`package create --threads`), `-s` (`package install --select`), `-d` (`package uninstall --deselect`), `-u` (`login --username`): 5 letters; each would collide with a later use. Of 82 multi-use names only `force` has the short on a subset (1 of 6). Coverage: 78 of 437 flags (17.8%) carry a short.

### 4. Root flags: position

15 root flags, 0 `global`. Rejected after the subcommand: all (M7). Docs say so (`website/src/content/docs/reference/command-line/index.md:6`). `--json` after the subcommand prints a plain-text error; `--format json` after the subcommand prints a JSON error document (exit 64, `kind: usage_error`), so the CLI scans argv for `--format json` but not for `--json`:
`$B about --json` -> plain `error: unexpected argument '--json' found`; `$B about --format json` -> JSON document with `"exit_code": 64`. IC-01 (`subsystem-interface-contract.md:28`) says usage errors are JSON under `--format json`; the `--json` shorthand is the gap.

### 5. Booleans and negation

207 switches. 46 `--X/--no-X` pairs (92 flags) in 14 families (`verify` 8, `purge` 6, `rekor-upload` 6, `pull` 5, `consent` 4, `pinned` 3, `referrers` 3, `keep-tag` 2, `interactive` 2 hidden, `completion` 2, `hook` 2, `bin-scan`, `dependencies`, `profile`). 12 orphan `--no-X` (off-switches, 5 names). 103 positive-only switches. No switch defaults to true in cli.json (all default `false`; "default on" is documented in help prose, e.g. `--keep-tag ... (default)`). Pair members show an empty `overrides` in the golden for 10 flags (`config push`, `package push`, `patch push` `rekor-upload`; `exec` `pinned`, `consent`) although the source declares `overrides_with` (`options/rekor_upload.rs:14,23`, `options/consent.rs:17,25`): an exporter gap, not a CLI defect; the source is authoritative.

### 6. Positionals

67 positionals. Names of the package reference in the `package` group: `PACKAGES` (repeatable) 14 (`cascade check/repair`, `description pull`, `deps`, `env`, `export`, `inspect`, `install`, `pull`, `select`, `deselect`, `vendor`, `exec`, `uninstall`, `which`), `PACKAGE` 3, `IDENTIFIER` 5, `SOURCE` 1: 4 spellings for one concept, 8 single-target sites split 3 vs 5. Project tier: `NAMES` 6 (`update`, `upgrade`, `vendor`, `pull`, `exec`, `inspect`), `IDENTIFIERS` 2 (`add`, `remove`; type `string`). Last positional: `COMMAND` 3 (`package exec`, `package test`, `patch test`) vs `ARGV` 3 (`exec`, `launcher exec/shim`); all need `--` first (`ocx exec true` -> `required arguments ... <ARGV>...`). Swapped order between siblings: **0**. Required-vs-optional mismatch between siblings: 2 (`patch publish [BASE-ID]` vs `patch test/why <BASE-ID>`; `index catalog [REGISTRY]...` vs `index sync/regenerate <REGISTRY>...`). Project-tier positionals are typed `string` (`add`, `remove`, `NAMES` x6); OCI-tier ones are `identifier`.
Plural/singular: repeatable flags are singular 38 of 41 (`--tags` x3 plural; `--env`, `--group`, `--platform`, `--annotation`, `--with`, `--yank`). Value names for the same: `GROUPS` 11 vs `GROUP` vs `NAME`; `TAGS` 1 vs `TAG` 3 (`--tags` uses both).

### 7. List-valued flags: three grammars

- comma-delimited AND repeatable: `--group` x11 (`group_selection.rs:21`, `update.rs:59`, `upgrade.rs:58`), `--tags` x3 (`options/tags.rs:20`, `package_announce.rs:90`): 14 instances.
- repeat only, no delimiter: 27 instances (`--env` 10, `--platform` 5, `--with` 3, `--annotation` 2, `--yank`, `--unyank`, `--owner`, `--fact`, `--companion-archive`, `--profile`, `--blob-dir`).
- comma string split in code: `--keywords` x1 (`crates/ocx_cli/src/command/package_description_push.rs:54-56`, a `String`).
- file lists: `--tags-file` comma or newline (`conventions.rs:1041,1079`; docs say newline since the `package prune` change).
Inside one command (`package announce`): `--tags` takes comma+repeat, `--yank`/`--unyank` repeat only.
Env list vars use the OS path separator (`OCX_BLOB_DIR`, `OCX_CONFIG`, 5 `path_list` vars) while the matching flags repeat; the docs state it (`reference/command-line/index.md`, `--blob-dir`, `--config`).

### 8. Optional-value flags

7, all `require_equals=true` with `default_missing_value` (M5). 0 of 7 are ambiguous with a following positional because of that. `refuse_spaced_enum_value` guards 3 of them (`conventions.rs:317`; named in `.claude/rules/subsystem-cli.md` CI Env Export section). Consistent.

### 9. Verb/noun order, plural/singular, antonyms

- Grammar is `noun verb` below a group (`package push`, `index list`, `patch sync`). 26 visible top-level commands: 7 groups (`config`, `direnv`, `index`, `package`, `patch`, `shell`, `self`) and 19 leaves, most of them project-tier verbs (`add`, `remove`, `lock`, `update`, `upgrade`, `pull`, `exec`...). Group nouns are all singular.
- 11 visible leaves are nouns, not verbs: `env` x2, `about`, `status`, `version`, `catalog`, `deps`, `receipt`, `sbom`, `completion`, `state`.
- 16 of 53 leaf names appear under more than one parent (M11): `update` 4, `push` 4, `test` 3, `export` 3, `exec` 3 (one hidden), `pull` 3, and ten more at 2. `update` means four different things (`ocx update` re-resolves the lock, `index update` refreshes the local index, `config update` fetches managed config, `self update` replaces the binary).
- 7 project-tier/OCI-tier twins: `pull`, `exec`, `env`, `inspect`, `export`, `import`, `vendor`; plus `add`/`remove` vs `package install`/`uninstall`. Twin positionals differ (`NAMES` vs `PACKAGES`).
- Antonym pairs: `add`/`remove`, `install`/`uninstall`, `select`/`deselect`, `login`/`logout`, `allow`/`revoke`: 5 pairs, 4 schemes (lexical, `un-`, `de-`, `log-`).
- `patch` has both `publish` and `push` as sibling verbs, and `config push`, `package push`, `package description push` also exist: 4 `push`, 1 extra `publish`.
- Removed names fail with clap text only: `ocx run` (a top-level typo) -> `unknown subcommand 'run'; if ocx-run is an official OCX plugin, install it with ocx --global add ocx.sh/ocx/run ...` (no suggestion); nested typo `ocx package pul` -> `tip: some similar subcommands exist: 'push', 'pull'`; removed `ocx package describe` -> tip suggests `description` (a group, not its successor).

### 10. Value-name casing and spelling

56 distinct value names. 16 flags use a non-`SHOUTY_SNAKE` name; all are grammars (`NAME|KEY[:TYPE[:SEP]]=VALUE` x10, `KEY=VALUE` x2, `NAME=VALUE`, `HOST/PATH` x2, `PATH|-`). Hyphenated: 1 (`PATH|-`). Positional ids use `BASE-ID` (hyphen) in usage while flag value names use underscores (`LOG_LEVEL`, `COMPRESSION_LEVEL`, `SAVE_README`, `BUILD_TIMESTAMP`). Drift on one concept: path-typed flags carry `PATH` 31, `FILE` 3, `DIRECTORY` 4, `DIR` 2, `OUTPUT` 2, `METADATA`, `README`, `LOGO`, `SCRIPT`, `DESCRIPTOR` (value name = the flag's own name) 6. `--platform` always `PLATFORM`, `--identifier` always `IDENTIFIER`, `--url` flags always `URL` (17): consistent.

### 11. Env var naming

57 public: all `OCX_`. Positive `OCX_X` 5 booleans (`OFFLINE FROZEN REMOTE QUIET ALLOW_YANKED`), negative `OCX_NO_X` 10. `OCX_NO_CONFIG`, `OCX_NO_PROJECT`, `OCX_NO_CONFIG_REFRESH`, `OCX_NO_UPDATE_CHECK`, `OCX_NO_CODESIGN` have no flag (kill switches; the flag form is `--config`/`--project`). Name drift: `OCX_PATCHES` vs `OCX_PATCH_SNAPSHOT`; `OCX_SIGNING_KEY` vs flag `--key`; `OCX_IDENTITY_TOKEN` vs `--identity-token-file/-stdin`; `OCX_DEFAULT_REGISTRY` (no flag) vs `--registry`. 1 retired rename family is policed (`retired.rs:85-98`). 147 of 170 flag names (86%) have no env var; by IC-20 the env layer is applied in `ContextOptions`, not clap (`context_options.rs:176`), so help does not render `[env: ...]`; the prose says "Equivalent env var" for 14 flags (M9).
Defaults: 19 valued flags mention "default" in help prose with an empty `default` in cli.json (e.g. `--format`, `--group`, `--signature-format` x4, `--platform` x4, `--depth`, `--metadata`), by IC-20.

### 12. Hidden and deprecated

Hidden: 8 flags (`login --auth-type` reserved for v2 OIDC `login.rs:45-46`; `--interactive/--no-interactive` on `shell completion`, `self activate` `options/interactive.rs:9,13`; `self activate --reconcile` `activate.rs:83`, `--shell-pid` `activate.rs:91`; `self setup --handoff` `setup.rs:146`) plus 1 hidden group (3 nodes). None is a deprecation; all are plumbing for generated shell hooks.
Deprecated: **0 in flight**. `crates/ocx_cli/src/command/deprecated.rs` does not exist; `RenamedFlag`/`RenamedCommand` have no definition in `crates/` (grep: no hits) although `AGENTS.md:25` specifies them. Two env renames exist, both `Status::Removed` (`retired.rs:85-98`), and fail hard (exit 78) naming the replacement. Commands and flags are renamed by hard break: 3 commands removed and 25 flags removed in the 3 weeks between the baseline and the golden (M13), each recorded as a ledger break; e.g. `package announce --out` is gone, the error carries a clap tip: `a similar argument exists: '--output'`. Policy "no migration prose in user docs" (`AGENTS.md:25`). Specified window rules (`AGENTS.md:25`): hidden old spelling, one stderr warning, never stdout, removal release named, one window per release pair; no instance exists today to measure.

### 13. Version flag

`ocx --version` and `ocx -V` -> exit 64 `unexpected argument`; `ocx version` works, `ocx version -v` adds provenance (`--version` is not declared; `command.rs:497`). Violates `skills/ux-cli/SKILL.md:49` (UX-CLI-08) as written.

## Positionals (67)

| Command | Pos | Id | Type | Req | Repeat | Notes |
|---|---|---|---|---|---|---|
| add | 1 | identifiers | string | req | y |  |
| config update | 1 | version | string | opt |  |  |
| config why | 1 | key | string | opt |  |  |
| config test | 1 | config | path | req |  |  |
| config push | 1 | config | path | req |  |  |
| index catalog | 1 | registries | string | opt | y |  |
| index list | 1 | packages | identifier | req | y |  |
| index update | 1 | packages | identifier | req | y |  |
| index sync | 1 | registries | string | req | y |  |
| index regenerate | 1 | registries | string | req | y |  |
| index sign | 1 | dir | path | req |  |  |
| login | 1 | registry | string | opt |  |  |
| logout | 1 | registry | string | opt |  |  |
| update | 1 | names | string | opt | y |  |
| upgrade | 1 | names | string | opt | y |  |
| vendor | 1 | names | string | opt | y |  |
| launcher exec | 1 | pkg_root | path | req |  |  |
| launcher exec | 2 | argv | string | req | y | after `--` |
| launcher shim | 1 | identifier | identifier | req |  |  |
| launcher shim | 2 | argv | string | req | y | after `--` |
| package announce | 1 | package | identifier | req |  |  |
| package attest | 1 | identifier | identifier | req |  |  |
| package cascade check | 1 | packages | identifier | req | y |  |
| package cascade repair | 1 | packages | identifier | req | y |  |
| package claim | 1 | package | identifier | req |  |  |
| package copy | 1 | source | identifier | req |  |  |
| package create | 1 | path | path | req |  |  |
| package description push | 1 | identifier | identifier | req |  |  |
| package description pull | 1 | packages | identifier | req | y |  |
| package deps | 1 | packages | identifier | req | y |  |
| package env | 1 | packages | identifier | req | y |  |
| package export | 1 | packages | identifier | req | y |  |
| package import | 1 | input | path | req |  |  |
| package import | 2 | packages | identifier | opt | y |  |
| package inspect | 1 | packages | identifier | req | y |  |
| package install | 1 | packages | identifier | req | y |  |
| package prune | 1 | package | identifier | req |  |  |
| package prune | 2 | tags | string | opt | y |  |
| package pull | 1 | packages | identifier | req | y |  |
| package push | 1 | layers | string | opt | y |  |
| package receipt | 1 | bundle | path | req |  |  |
| package sbom | 1 | identifier | identifier | req |  |  |
| package select | 1 | packages | identifier | req | y |  |
| package deselect | 1 | packages | identifier | req | y |  |
| package sign | 1 | identifier | identifier | req |  |  |
| package test | 1 | layers | string | opt | y |  term `--` |
| package test | 2 | command | string | opt | y | after `--` |
| package vendor | 1 | packages | identifier | req | y |  |
| package verify | 1 | identifier | identifier | req |  |  |
| package exec | 1 | packages | identifier | req | y |  term `--` |
| package exec | 2 | command | string | req | y |  |
| package uninstall | 1 | packages | identifier | req | y |  |
| package which | 1 | packages | identifier | req | y |  |
| patch publish | 1 | base | identifier | opt |  |  |
| patch push | 1 | file | path | req |  |  |
| patch test | 1 | base | identifier | req |  |  |
| patch test | 2 | command | string | opt | y | after `--` |
| patch why | 1 | base | identifier | req |  |  |
| pull | 1 | names | string | opt | y |  |
| remove | 1 | identifiers | string | req | y |  |
| exec | 1 | names | string | opt | y |  term `--` |
| exec | 2 | argv | string | req | y | after `--` |
| import | 1 | input | path | req |  |  |
| shell allow | 1 | path | path | opt |  |  |
| shell revoke | 1 | path | path | opt |  |  |
| self setup | 1 | version | string | opt |  |  |
| inspect | 1 | names | string | opt | y |  |

## Every flag (437)

Columns: command | long | short | value name (type) | takes value (`yes`, `no` = switch, `opt` = optional `=value`) | repeatable | default (cli.json literal; env/config defaults are not in clap by IC-20) | env var (`OCX_X` = linked in cli.json; `OCX_X*` = matches `OCX_`+SCREAMING(flag) by name, listed as a public env var) | global (clap `global=true`; `n` on every row, root flags are position-bound). Value names come from `-h` text of the repo build (hidden flags have none). Source: golden cli.json.

| Command | Long | Short | Value (type) | Takes value | Rep | Default | Env | Global |
|---|---|---|---|---|---|---|---|---|
| (root) | --config | -c | FILE (path) | yes |  |  | OCX_CONFIG | n |
| (root) | --project |  | PATH (path) | yes |  |  | OCX_PROJECT | n |
| (root) | --global | -g |  | no |  |  |  | n |
| (root) | --remote | -r |  | no |  |  | OCX_REMOTE | n |
| (root) | --offline |  |  | no |  |  | OCX_OFFLINE | n |
| (root) | --frozen |  |  | no |  |  | OCX_FROZEN | n |
| (root) | --format |  | FORMAT (choice:json|plain) | yes |  |  |  | n |
| (root) | --json |  |  | no |  |  |  | n |
| (root) | --quiet | -q |  | no |  |  | OCX_QUIET | n |
| (root) | --jobs |  | N (integer) | yes |  |  | OCX_JOBS | n |
| (root) | --index |  | PATH (path) | yes |  |  | OCX_INDEX | n |
| (root) | --blob-dir |  | PATH (path) | yes | y |  | OCX_BLOB_DIR | n |
| (root) | --blob-cache-dir |  | PATH (path) | yes |  |  | OCX_BLOB_CACHE_DIR | n |
| (root) | --log-level | -l | LOG_LEVEL (choice:trace|debug|info|warn|error|off) | yes |  |  | OCX_LOG_LEVEL | n |
| (root) | --color |  | WHEN (choice:auto|always|never) | yes |  | auto |  | n |
| env | --group | -g | GROUPS (string) | yes | y |  |  | n |
| env | --env |  | NAME|KEY[:TYPE[:SEP]]=VALUE (string) | yes | y |  |  | n |
| env | --shell |  | SHELL (choice:ash|ksh|dash|bash|elvish|fish|batch|powershell|zsh|nushell) | opt |  |  |  | n |
| env | --ci |  | PROVIDER (choice:github|gitlab) | opt |  |  |  | n |
| env | --export-file |  | PATH (path) | yes |  |  |  | n |
| env | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| env | --pull |  |  | no |  |  |  | n |
| env | --no-pull |  |  | no |  |  |  | n |
| env | --with |  | IDENTIFIER (identifier) | yes | y |  |  | n |
| env | --lazy-mode |  | MODE (choice:never|always) | yes |  |  | OCX_LAZY_MODE* | n |
| env | --pinned |  |  | no |  |  |  | n |
| env | --no-pinned |  |  | no |  |  |  | n |
| env | --show-patches |  |  | no |  |  |  | n |
| add | --group | -g | GROUP (string) | yes |  |  |  | n |
| add | --pull |  |  | no |  |  |  | n |
| add | --no-pull |  |  | no |  |  |  | n |
| add | --purge |  |  | no |  |  |  | n |
| add | --no-purge |  |  | no |  |  |  | n |
| add | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| clean | --dry-run |  |  | no |  |  |  | n |
| clean | --force |  |  | no |  |  |  | n |
| config setup | --managed-config |  | REF (string) | yes |  |  | OCX_MANAGED_CONFIG* | n |
| config setup | --dry-run |  |  | no |  |  |  | n |
| config setup | --force |  |  | no |  |  |  | n |
| config update | --check |  |  | no |  |  |  | n |
| config update | --pause |  | DURATION (string) | yes |  |  |  | n |
| config update | --resume |  |  | no |  |  |  | n |
| config upgrade | --check |  |  | no |  |  |  | n |
| config upgrade | --revert |  |  | no |  |  |  | n |
| config test | --legacy-package |  |  | no |  |  |  | n |
| config push | --identifier | -i | IDENTIFIER (identifier) | yes |  |  |  | n |
| config push | --cascade |  |  | no |  |  |  | n |
| config push | --legacy-package |  |  | no |  |  |  | n |
| config push | --deny-notices |  |  | no |  |  |  | n |
| config push | --sign |  |  | no |  |  |  | n |
| config push | --fulcio-url |  | URL (string) | yes |  |  |  | n |
| config push | --rekor-url |  | URL (string) | yes |  |  |  | n |
| config push | --identity-token-file |  | PATH (path) | yes |  |  |  | n |
| config push | --identity-token-stdin |  |  | no |  |  |  | n |
| config push | --no-tty |  |  | no |  |  |  | n |
| config push | --signature-format |  | FORMAT (choice:bundle|simplesigning|both) | yes |  |  |  | n |
| config push | --key |  | REF (string) | yes |  |  |  | n |
| config push | --rekor-upload |  |  | no |  |  |  | n |
| config push | --no-rekor-upload |  |  | no |  |  |  | n |
| config push | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| direnv init | --force |  |  | no |  |  |  | n |
| direnv export | --group | -g | GROUPS (string) | yes | y |  |  | n |
| direnv export | --env |  | NAME|KEY[:TYPE[:SEP]]=VALUE (string) | yes | y |  |  | n |
| direnv export | --pull |  |  | no |  |  |  | n |
| direnv export | --no-pull |  |  | no |  |  |  | n |
| direnv export | --lazy-mode |  | MODE (choice:never|always) | yes |  |  | OCX_LAZY_MODE* | n |
| index catalog | --with-tags |  |  | no |  |  |  | n |
| index catalog | --verify |  |  | no |  |  |  | n |
| index catalog | --no-verify |  |  | no |  |  | OCX_NO_VERIFY* | n |
| index list | --platforms |  |  | no |  |  |  | n |
| index list | --variants |  |  | no |  |  |  | n |
| index list | --verify |  |  | no |  |  |  | n |
| index list | --no-verify |  |  | no |  |  | OCX_NO_VERIFY* | n |
| index update | --verify |  |  | no |  |  |  | n |
| index update | --no-verify |  |  | no |  |  | OCX_NO_VERIFY* | n |
| index sync | --dry-run |  |  | no |  |  |  | n |
| index sync | --verify |  |  | no |  |  |  | n |
| index sync | --no-verify |  |  | no |  |  | OCX_NO_VERIFY* | n |
| index sign | --registry |  | REGISTRY (string) | yes |  |  |  | n |
| index sign | --expires-in-days |  | DAYS (integer) | yes |  | 30 |  | n |
| index sign | --fulcio-url |  | URL (string) | yes |  |  |  | n |
| index sign | --rekor-url |  | URL (string) | yes |  |  |  | n |
| index sign | --identity-token-file |  | PATH (path) | yes |  |  |  | n |
| index sign | --identity-token-stdin |  |  | no |  |  |  | n |
| index sign | --no-tty |  |  | no |  |  |  | n |
| index sign | --key |  | REF (string) | yes |  |  |  | n |
| index sign | --rekor-upload |  |  | no |  |  |  | n |
| index sign | --no-rekor-upload |  |  | no |  |  |  | n |
| init | --consent |  |  | no |  |  |  | n |
| init | --no-consent |  |  | no |  |  | OCX_NO_CONSENT* | n |
| lock | --check |  |  | no |  |  |  | n |
| lock | --pull |  |  | no |  |  |  | n |
| lock | --no-pull |  |  | no |  |  |  | n |
| lock | --purge |  |  | no |  |  |  | n |
| lock | --no-purge |  |  | no |  |  |  | n |
| lock | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| login | --username | -u | USERNAME (string) | yes |  |  |  | n |
| login | --password-stdin |  |  | no |  |  |  | n |
| login | --allow-insecure-store |  |  | no |  |  |  | n |
| login | --auth-type (hidden) |  | ? (string) | yes |  |  |  | n |
| login | --verify |  |  | no |  |  |  | n |
| login | --no-verify |  |  | no |  |  | OCX_NO_VERIFY* | n |
| update | --check |  |  | no |  |  |  | n |
| update | --verbose | -v |  | no |  |  |  | n |
| update | --pull |  |  | no |  |  |  | n |
| update | --no-pull |  |  | no |  |  |  | n |
| update | --purge |  |  | no |  |  |  | n |
| update | --no-purge |  |  | no |  |  |  | n |
| update | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| update | --group | -g | GROUPS (string) | yes | y |  |  | n |
| upgrade | --check |  |  | no |  |  |  | n |
| upgrade | --major |  |  | no |  |  |  | n |
| upgrade | --verbose | -v |  | no |  |  |  | n |
| upgrade | --group | -g | GROUPS (string) | yes | y |  |  | n |
| upgrade | --purge |  |  | no |  |  |  | n |
| upgrade | --no-purge |  |  | no |  |  |  | n |
| vendor | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| vendor | --group | -g | GROUPS (string) | yes | y |  |  | n |
| vendor | --output | -o | DIR (path) | yes |  |  |  | n |
| vendor | --manifest-only |  |  | no |  |  |  | n |
| vendor | --link-mode |  | MODE (choice:keep|copy|skip) | yes |  | keep |  | n |
| vendor | --symlink-mode |  | MODE (choice:keep|copy|skip) | yes |  |  |  | n |
| vendor | --hardlink-mode |  | MODE (choice:keep|copy|skip) | yes |  |  |  | n |
| launcher shim | --lazy-report |  | ? (choice:silent|progress) | yes |  |  | OCX_LAZY_REPORT* | n |
| package announce | --tags |  | TAGS (string) | yes | y |  |  | n |
| package announce | --tags-file |  | PATH (path) | yes |  |  |  | n |
| package announce | --tags-from-registry |  |  | no |  |  |  | n |
| package announce | --refresh |  |  | no |  |  |  | n |
| package announce | --ephemeral |  |  | no |  |  |  | n |
| package announce | --index-repo |  | REPOSITORY (string) | yes |  | ocx-sh/index |  | n |
| package announce | --forge |  | FORGE (choice:github|gitlab) | yes |  |  |  | n |
| package announce | --transport |  | TRANSPORT (choice:api|git) | yes |  | api |  | n |
| package announce | --fork |  | REPOSITORY (string) | yes |  |  |  | n |
| package announce | --output | -o | DIRECTORY (path) | yes |  |  |  | n |
| package announce | --yank |  | TAG (string) | yes | y |  |  | n |
| package announce | --unyank |  | TAG (string) | yes | y |  |  | n |
| package announce | --yank-reason |  | TEXT (string) | yes |  |  |  | n |
| package attest | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package attest | --predicate |  | PATH (path) | yes |  |  |  | n |
| package attest | --type |  | TYPE (string) | yes |  |  |  | n |
| package attest | --fulcio-url |  | URL (string) | yes |  |  |  | n |
| package attest | --rekor-url |  | URL (string) | yes |  |  |  | n |
| package attest | --identity-token-file |  | PATH (path) | yes |  |  |  | n |
| package attest | --identity-token-stdin |  |  | no |  |  |  | n |
| package attest | --no-tty |  |  | no |  |  |  | n |
| package attest | --no-cache |  |  | no |  |  |  | n |
| package attest | --signature-format |  | FORMAT (choice:bundle|simplesigning|both) | yes |  |  |  | n |
| package attest | --key |  | REF (string) | yes |  |  |  | n |
| package attest | --rekor-upload |  |  | no |  |  |  | n |
| package attest | --no-rekor-upload |  |  | no |  |  |  | n |
| package attest | --tags |  | TAG (string) | yes | y |  |  | n |
| package attest | --tags-file |  | PATH (path) | yes |  |  |  | n |
| package cascade repair | --dry-run |  |  | no |  |  |  | n |
| package cascade repair | --tags-file |  | PATH (path) | yes |  |  |  | n |
| package claim | --index-repo |  | REPOSITORY (string) | yes |  | ocx-sh/index |  | n |
| package claim | --forge |  | FORGE (choice:github|gitlab) | yes |  |  |  | n |
| package claim | --transport |  | TRANSPORT (choice:api|git) | yes |  | api |  | n |
| package claim | --fork |  | REPOSITORY (string) | yes |  |  |  | n |
| package claim | --output | -o | DIRECTORY (path) | yes |  |  |  | n |
| package claim | --repository |  | REPOSITORY (string) | yes |  |  |  | n |
| package claim | --owner |  | OWNER (string) | yes | y |  |  | n |
| package claim | --upstream-org |  | ORGANIZATION (string) | yes |  |  |  | n |
| package claim | --upstream-repository-url |  | URL (string) | yes |  |  |  | n |
| package claim | --upstream-disclaimer |  | TEXT (string) | yes |  |  |  | n |
| package copy | --to |  | REGISTRY (string) | yes |  |  |  | n |
| package copy | --identifier | -i | IDENTIFIER (identifier) | yes |  |  |  | n |
| package copy | --platform | -p | PLATFORM (platform) | yes | y |  |  | n |
| package copy | --cascade |  |  | no |  |  |  | n |
| package copy | --keep-tag |  |  | no |  |  |  | n |
| package copy | --no-keep-tag |  |  | no |  |  |  | n |
| package copy | --referrers |  |  | no |  |  |  | n |
| package copy | --no-referrers |  |  | no |  |  |  | n |
| package copy | --with-description |  |  | no |  |  |  | n |
| package copy | --annotation |  | KEY=VALUE (string) | yes | y |  |  | n |
| package copy | --dry-run |  |  | no |  |  |  | n |
| package create | --identifier | -i | IDENTIFIER (identifier) | yes |  |  |  | n |
| package create | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package create | --output | -o | OUTPUT (path) | yes |  |  |  | n |
| package create | --force | -f |  | no |  |  |  | n |
| package create | --metadata | -m | METADATA (path) | yes |  |  |  | n |
| package create | --compression-level |  | COMPRESSION_LEVEL (choice:fast|best|default) | yes |  | default |  | n |
| package create | --threads | -j | THREADS (integer) | yes |  | 0 |  | n |
| package create | --bin-scan |  |  | no |  |  |  | n |
| package create | --no-bin-scan |  |  | no |  |  |  | n |
| package create | --no-libc-lint |  |  | no |  |  |  | n |
| package create | --extract |  |  | no |  |  |  | n |
| package create | --strip-components |  | N (integer) | yes |  |  |  | n |
| package description push | --from |  | SOURCE (identifier) | yes |  |  |  | n |
| package description push | --readme |  | README (path) | yes |  |  |  | n |
| package description push | --logo |  | LOGO (path) | yes |  |  |  | n |
| package description push | --title |  | TITLE (string) | yes |  |  |  | n |
| package description push | --description |  | DESCRIPTION (string) | yes |  |  |  | n |
| package description push | --keywords |  | KEYWORDS (string) | yes |  |  |  | n |
| package description pull | --save-readme |  | SAVE_README (path) | yes |  |  |  | n |
| package description pull | --save-logo |  | SAVE_LOGO (path) | yes |  |  |  | n |
| package deps | --self |  |  | no |  |  |  | n |
| package deps | --flat |  |  | no |  |  |  | n |
| package deps | --why |  | DEP (identifier) | yes |  |  |  | n |
| package deps | --depth |  | N (integer) | yes |  |  |  | n |
| package deps | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package env | --self |  |  | no |  |  |  | n |
| package env | --env |  | NAME|KEY[:TYPE[:SEP]]=VALUE (string) | yes | y |  |  | n |
| package env | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package env | --candidate |  |  | no |  |  |  | n |
| package env | --current |  |  | no |  |  |  | n |
| package env | --link |  | PATH (path) | yes |  |  |  | n |
| package env | --lazy-mode |  | MODE (choice:never|always) | yes |  |  | OCX_LAZY_MODE* | n |
| package env | --shell |  | SHELL (choice:ash|ksh|dash|bash|elvish|fish|batch|powershell|zsh|nushell) | opt |  |  |  | n |
| package env | --ci |  | PROVIDER (choice:github|gitlab) | opt |  |  |  | n |
| package env | --export-file |  | PATH (path) | yes |  |  |  | n |
| package env | --show-patches |  |  | no |  |  |  | n |
| package export | --output | -o | PATH (path) | yes |  |  |  | n |
| package export | --archive |  |  | no |  |  |  | n |
| package export | --platform | -p | PLATFORM (platform) | yes | y |  |  | n |
| package export | --referrers |  |  | no |  |  |  | n |
| package export | --no-referrers |  |  | no |  |  |  | n |
| package import | --platform | -p | PLATFORM (platform) | yes | y |  |  | n |
| package inspect | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package inspect | --env |  | NAME|KEY[:TYPE[:SEP]]=VALUE (string) | yes | y |  |  | n |
| package inspect | --resolve |  |  | no |  |  |  | n |
| package inspect | --closure |  |  | no |  |  |  | n |
| package install | --select | -s |  | no |  |  |  | n |
| package install | --link |  | PATH (path) | yes |  |  |  | n |
| package install | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package install | --verify |  |  | no |  |  |  | n |
| package install | --no-verify |  |  | no |  |  | OCX_NO_VERIFY* | n |
| package prune | --prerelease |  | VERSION (string) | yes |  |  |  | n |
| package prune | --keep-builds |  | N (integer) | yes |  |  |  | n |
| package prune | --force |  |  | no |  |  |  | n |
| package prune | --tags-file |  | PATH (path) | yes |  |  |  | n |
| package prune | --forge |  | FORGE (choice:github|gitlab) | yes |  |  |  | n |
| package prune | --dry-run |  |  | no |  |  |  | n |
| package pull | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package pull | --verify |  |  | no |  |  |  | n |
| package pull | --no-verify |  |  | no |  |  | OCX_NO_VERIFY* | n |
| package push | --cascade |  |  | no |  |  |  | n |
| package push | --default |  |  | no |  |  |  | n |
| package push | --no-keep-tag |  |  | no |  |  |  | n |
| package push | --build-timestamp |  | BUILD_TIMESTAMP (choice:datetime|date|none) | opt |  |  |  | n |
| package push | --metadata | -m | METADATA (path) | yes |  |  |  | n |
| package push | --annotation |  | KEY=VALUE (string) | yes | y |  |  | n |
| package push | --no-default-annotations |  |  | no |  |  |  | n |
| package push | --ci-annotations |  | PROVIDER (choice:github|gitlab) | opt |  |  |  | n |
| package push | --tags-file |  | PATH (path) | yes |  |  |  | n |
| package push | --sbom |  | PATH (path) | yes |  |  |  | n |
| package push | --sign |  |  | no |  |  |  | n |
| package push | --fulcio-url |  | URL (string) | yes |  |  |  | n |
| package push | --rekor-url |  | URL (string) | yes |  |  |  | n |
| package push | --signature-format |  | FORMAT (choice:bundle|simplesigning|both) | yes |  |  |  | n |
| package push | --key |  | REF (string) | yes |  |  |  | n |
| package push | --rekor-upload |  |  | no |  |  |  | n |
| package push | --no-rekor-upload |  |  | no |  |  |  | n |
| package push | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package push | --identifier | -i | IDENTIFIER (identifier) | yes |  |  |  | n |
| package push | --layers-from |  | ? (path) | yes |  |  |  | n |
| package push | --keep-tag |  |  | no |  |  |  | n |
| package sbom | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package sbom | --output | -o | PATH (path) | yes |  |  |  | n |
| package sbom | --summary |  |  | no |  |  |  | n |
| package sbom | --type |  | TYPE (string) | yes |  |  |  | n |
| package sbom | --certificate-identity |  | IDENTITY (string) | yes |  |  |  | n |
| package sbom | --certificate-oidc-issuer |  | URL (string) | yes |  |  |  | n |
| package sbom | --sigstore |  | AUTHORITY (string) | yes |  |  |  | n |
| package sbom | --dependencies |  |  | no |  |  |  | n |
| package sbom | --no-dependencies |  |  | no |  |  |  | n |
| package sbom | --key |  | REF (string) | yes |  |  |  | n |
| package sbom | --sigstore-trusted-root |  | PATH (path) | yes |  |  | OCX_SIGSTORE_TRUSTED_ROOT* | n |
| package sbom | --rekor-url |  | URL (string) | yes |  |  |  | n |
| package sbom | --no-cache |  |  | no |  |  |  | n |
| package sbom | --verify |  |  | no |  |  |  | n |
| package sbom | --no-verify |  |  | no |  |  | OCX_NO_VERIFY* | n |
| package sbom | --signature-format |  | FORMAT (choice:bundle|simplesigning|both) | yes |  |  |  | n |
| package select | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package sign | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package sign | --fulcio-url |  | URL (string) | yes |  |  |  | n |
| package sign | --rekor-url |  | URL (string) | yes |  |  |  | n |
| package sign | --identity-token-file |  | PATH (path) | yes |  |  |  | n |
| package sign | --identity-token-stdin |  |  | no |  |  |  | n |
| package sign | --no-tty |  |  | no |  |  |  | n |
| package sign | --no-cache |  |  | no |  |  |  | n |
| package sign | --signature-format |  | FORMAT (choice:bundle|simplesigning|both) | yes |  |  |  | n |
| package sign | --key |  | REF (string) | yes |  |  |  | n |
| package sign | --rekor-upload |  |  | no |  |  |  | n |
| package sign | --no-rekor-upload |  |  | no |  |  |  | n |
| package sign | --tags |  | TAG (string) | yes | y |  |  | n |
| package sign | --tags-file |  | PATH (path) | yes |  |  |  | n |
| package test | --metadata | -m | METADATA (path) | yes |  |  |  | n |
| package test | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package test | --output | -o | OUTPUT (path) | yes |  |  |  | n |
| package test | --keep |  |  | no |  |  |  | n |
| package test | --self |  |  | no |  |  |  | n |
| package test | --isolate |  |  | no |  |  |  | n |
| package test | --clean |  |  | no |  |  |  | n |
| package test | --env |  | NAME|KEY[:TYPE[:SEP]]=VALUE (string) | yes | y |  |  | n |
| package test | --identifier | -i | IDENTIFIER (identifier) | yes |  |  |  | n |
| package test | --layers-from |  | ? (path) | yes |  |  |  | n |
| package test | --script |  | PATH|- (path) | yes |  |  |  | n |
| package test | --junit |  | PATH (path) | yes |  |  |  | n |
| package vendor | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package vendor | --output | -o | DIR (path) | yes |  |  |  | n |
| package vendor | --manifest-only |  |  | no |  |  |  | n |
| package vendor | --link-mode |  | MODE (choice:keep|copy|skip) | yes |  | keep |  | n |
| package vendor | --symlink-mode |  | MODE (choice:keep|copy|skip) | yes |  |  |  | n |
| package vendor | --hardlink-mode |  | MODE (choice:keep|copy|skip) | yes |  |  |  | n |
| package verify | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package verify | --certificate-identity |  | IDENTITY (string) | yes |  |  |  | n |
| package verify | --certificate-oidc-issuer |  | URL (string) | yes |  |  |  | n |
| package verify | --sigstore |  | AUTHORITY (string) | yes |  |  |  | n |
| package verify | --key |  | REF (string) | yes |  |  |  | n |
| package verify | --rekor-url |  | URL (string) | yes |  |  |  | n |
| package verify | --attestation |  |  | no |  |  |  | n |
| package verify | --type |  | TYPE (string) | yes |  |  |  | n |
| package verify | --allow-unlogged-signature |  |  | no |  |  |  | n |
| package verify | --no-cache |  |  | no |  |  |  | n |
| package verify | --sigstore-trusted-root |  | PATH (path) | yes |  |  | OCX_SIGSTORE_TRUSTED_ROOT* | n |
| package verify | --signature-format |  | FORMAT (choice:bundle|simplesigning|both) | yes |  |  |  | n |
| package exec | --isolate |  |  | no |  |  |  | n |
| package exec | --clean |  |  | no |  |  |  | n |
| package exec | --self |  |  | no |  |  |  | n |
| package exec | --rm |  |  | no |  |  |  | n |
| package exec | --env |  | NAME|KEY[:TYPE[:SEP]]=VALUE (string) | yes | y |  |  | n |
| package exec | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package exec | --candidate |  |  | no |  |  |  | n |
| package exec | --current |  |  | no |  |  |  | n |
| package exec | --link |  | PATH (path) | yes |  |  |  | n |
| package exec | --lazy-mode |  | MODE (choice:never|always) | yes |  |  | OCX_LAZY_MODE* | n |
| package exec | --records-dir |  | DIRECTORY (path) | yes |  |  | OCX_RECORDS_DIR* | n |
| package exec | --records-name |  | TEMPLATE (string) | yes |  |  | OCX_RECORDS_NAME* | n |
| package uninstall | --deselect | -d |  | no |  |  |  | n |
| package uninstall | --purge |  |  | no |  |  |  | n |
| package uninstall | --no-purge |  |  | no |  |  |  | n |
| package which | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| package which | --candidate |  |  | no |  |  |  | n |
| package which | --current |  |  | no |  |  |  | n |
| package which | --link |  | PATH (path) | yes |  |  |  | n |
| package which | --lazy-mode |  | MODE (choice:never|always) | yes |  |  | OCX_LAZY_MODE* | n |
| patch sync | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| patch publish | --descriptor |  | DESCRIPTOR (path) | yes |  |  |  | n |
| patch publish | --global |  |  | no |  |  |  | n |
| patch publish | --registry |  | HOST/PATH (string) | yes |  |  |  | n |
| patch push | --identifier | -i | IDENTIFIER (identifier) | yes |  |  |  | n |
| patch push | --cascade |  |  | no |  |  |  | n |
| patch push | --sign |  |  | no |  |  |  | n |
| patch push | --fulcio-url |  | URL (string) | yes |  |  |  | n |
| patch push | --rekor-url |  | URL (string) | yes |  |  |  | n |
| patch push | --identity-token-file |  | PATH (path) | yes |  |  |  | n |
| patch push | --identity-token-stdin |  |  | no |  |  |  | n |
| patch push | --no-tty |  |  | no |  |  |  | n |
| patch push | --signature-format |  | FORMAT (choice:bundle|simplesigning|both) | yes |  |  |  | n |
| patch push | --key |  | REF (string) | yes |  |  |  | n |
| patch push | --rekor-upload |  |  | no |  |  |  | n |
| patch push | --no-rekor-upload |  |  | no |  |  |  | n |
| patch test | --descriptor |  | FILE (path) | yes |  |  |  | n |
| patch test | --rules |  | FILE (path) | yes |  |  |  | n |
| patch test | --fact |  | NAME=VALUE (string) | yes | y |  |  | n |
| patch test | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| patch test | --self |  |  | no |  |  |  | n |
| patch test | --companion-archive |  | PATH (path) | yes | y |  |  | n |
| patch test | --registry |  | HOST/PATH (string) | yes |  |  |  | n |
| patch test | --script |  | SCRIPT (path) | yes |  |  |  | n |
| patch test | --isolate |  |  | no |  |  |  | n |
| patch test | --clean |  |  | no |  |  |  | n |
| patch test | --env |  | NAME|KEY[:TYPE[:SEP]]=VALUE (string) | yes | y |  |  | n |
| patch why | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| patch why | --self |  |  | no |  |  |  | n |
| pull | --dry-run |  |  | no |  |  |  | n |
| pull | --group | -g | GROUPS (string) | yes | y |  |  | n |
| pull | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| pull | --lazy-mode |  | MODE (choice:never|always) | yes |  |  | OCX_LAZY_MODE* | n |
| pull | --consent |  |  | no |  |  |  | n |
| pull | --no-consent |  |  | no |  |  | OCX_NO_CONSENT* | n |
| remove | --group | -g | NAME (string) | yes |  |  |  | n |
| remove | --purge |  |  | no |  |  |  | n |
| remove | --no-purge |  |  | no |  |  |  | n |
| exec | --group | -g | GROUPS (string) | yes | y |  |  | n |
| exec | --isolate |  |  | no |  |  |  | n |
| exec | --clean |  |  | no |  |  |  | n |
| exec | --env |  | NAME|KEY[:TYPE[:SEP]]=VALUE (string) | yes | y |  |  | n |
| exec | --lazy-mode |  | MODE (choice:never|always) | yes |  |  | OCX_LAZY_MODE* | n |
| exec | --pinned |  |  | no |  |  |  | n |
| exec | --no-pinned |  |  | no |  |  |  | n |
| exec | --records-dir |  | DIRECTORY (path) | yes |  |  | OCX_RECORDS_DIR* | n |
| exec | --records-name |  | TEMPLATE (string) | yes |  |  | OCX_RECORDS_NAME* | n |
| exec | --with |  | IDENTIFIER (identifier) | yes | y |  |  | n |
| exec | --consent |  |  | no |  |  |  | n |
| exec | --no-consent |  |  | no |  |  | OCX_NO_CONSENT* | n |
| export | --output | -o | PATH (path) | yes |  |  |  | n |
| export | --archive |  |  | no |  |  |  | n |
| export | --group | -g | GROUPS (string) | yes | y |  |  | n |
| export | --platform | -p | PLATFORM (platform) | yes | y |  |  | n |
| export | --referrers |  |  | no |  |  |  | n |
| export | --no-referrers |  |  | no |  |  |  | n |
| import | --group | -g | GROUPS (string) | yes | y |  |  | n |
| import | --platform | -p | PLATFORM (platform) | yes | y |  |  | n |
| shell | --group | -g | GROUPS (string) | yes | y |  |  | n |
| shell | --env |  | NAME|KEY[:TYPE[:SEP]]=VALUE (string) | yes | y |  |  | n |
| shell | --pinned |  |  | no |  |  |  | n |
| shell | --no-pinned |  |  | no |  |  |  | n |
| shell | --isolate |  |  | no |  |  |  | n |
| shell | --clean |  |  | no |  |  |  | n |
| shell | --consent |  |  | no |  |  |  | n |
| shell | --no-consent |  |  | no |  |  | OCX_NO_CONSENT* | n |
| shell | --with |  | IDENTIFIER (identifier) | yes | y |  |  | n |
| shell completion | --if-enabled |  |  | no |  |  |  | n |
| shell completion | --shell |  | SHELL (choice:ash|ksh|dash|bash|elvish|fish|batch|powershell|zsh|nushell) | yes |  |  |  | n |
| shell completion | --interactive (hidden) |  |  | no |  |  |  | n |
| shell completion | --no-interactive (hidden) |  |  | no |  |  |  | n |
| shell state | --verbose | -v |  | no |  |  |  | n |
| self activate | --shell |  | SHELL (choice:ash|ksh|dash|bash|elvish|fish|batch|powershell|zsh|nushell) | opt |  |  |  | n |
| self activate | --completion |  |  | no |  |  |  | n |
| self activate | --no-completion |  |  | no |  |  | OCX_NO_COMPLETION* | n |
| self activate | --hook |  |  | no |  |  |  | n |
| self activate | --no-hook |  |  | no |  |  | OCX_NO_HOOK* | n |
| self activate | --interactive (hidden) |  |  | no |  |  |  | n |
| self activate | --no-interactive (hidden) |  |  | no |  |  |  | n |
| self activate | --reconcile (hidden) |  |  | no |  |  |  | n |
| self activate | --shell-pid (hidden) |  | ? (integer) | yes |  |  |  | n |
| self setup | --hook |  |  | no |  |  |  | n |
| self setup | --no-hook |  |  | no |  |  | OCX_NO_HOOK* | n |
| self setup | --completion |  |  | no |  |  |  | n |
| self setup | --no-completion |  |  | no |  |  | OCX_NO_COMPLETION* | n |
| self setup | --toolchain-activate |  | MODE (choice:env|bin|none) | yes |  |  | OCX_TOOLCHAIN_ACTIVATE* | n |
| self setup | --no-modify-path |  |  | no |  |  | OCX_NO_MODIFY_PATH* | n |
| self setup | --profile |  | PATH (path) | yes | y |  |  | n |
| self setup | --no-profile |  |  | no |  |  |  | n |
| self setup | --dry-run |  |  | no |  |  |  | n |
| self setup | --force |  |  | no |  |  |  | n |
| self setup | --managed-config |  | REF (string) | yes |  |  | OCX_MANAGED_CONFIG* | n |
| self setup | --handoff (hidden) |  |  | no |  |  |  | n |
| self update | --check |  |  | no |  |  |  | n |
| status | --verbose | -v |  | no |  |  |  | n |
| inspect | --group | -g | GROUPS (string) | yes | y |  |  | n |
| inspect | --platform | -p | PLATFORM (platform) | yes |  |  |  | n |
| inspect | --env |  | NAME|KEY[:TYPE[:SEP]]=VALUE (string) | yes | y |  |  | n |
| inspect | --resolve |  |  | no |  |  |  | n |
| inspect | --closure |  |  | no |  |  |  | n |
| version | --verbose | -v |  | no |  |  |  | n |

## Top smells (ranked by blast radius for a caller who copies flags)

1. **Root flags only before the subcommand: 15 flags, 0 global, 20 of 20 tested spellings rejected after it (exit 64).** `--json`, `--format`, `--offline`, `--quiet`, `--color`, `-q`, `-c`, `-r`, `-l` copied from `kubectl`/`gh`/`cargo` habits all fail; `--json` after the subcommand returns plain text, not JSON. Documented (`reference/command-line/index.md:6`) but contradicts shipped UX-CLI-12. (M7, class 4)
2. **No `--version` / `-V`: 2 spellings rejected.** `ocx version` only. Contradicts UX-CLI-08. (class 13)
3. **Same name, several meanings: 6 names** (`--force` 6 uses/4 meanings, `--output` 9/5 shapes, `--verbose` 5/4, `--global` 2/3 with `-g`, `--type` 3/2, `--registry` 3/2). Short letter `-f` exists on 1 of 6 `--force`. (class 2)
4. **Verb collisions across tiers: 16 of 53 leaf names are reused (40 of 77 leaves); `update` x4 with four meanings; 7 project-tier/OCI-tier twin commands with `NAMES` vs `PACKAGES`.** (M11, class 9)
5. **Package-reference spelling: 4 positional names (`PACKAGES` 14, `IDENTIFIER` 5, `PACKAGE` 3, `SOURCE` 1) plus `--identifier` as a flag in 6 commands (3 of them required).** An agent cannot predict whether the target is a flag or a positional. (class 1, class 6)
6. **Three list-value grammars: comma+repeat 14, repeat-only 27, comma-string 1; plus env path-lists.** Inside `package announce` `--tags` splits commas, `--yank` does not. (class 7)
7. **Value-name drift: 6 flag names carry 2-4 value names; `--output` has `DIR` 2, `DIRECTORY` 2, `OUTPUT` 2, `PATH` 3.** Cosmetic for a script; real for completion and docs. (class 10)
8. **Same job, different flag: `--jobs` vs `--threads -j` (0 = auto both); `--dry-run` 8 vs `--check` 6; three duration grammars; five output-sink spellings.** (class 1)
9. **Thin short flags: 78 of 437 (17.8%), 5 singleton letters (`-f -j -s -d -u`) one command each; `-g` is the one meaning-changing letter, linted and exempted.** (class 3)
10. **Own-convention breach: `--identity-token-file` x5 reads input but carries the `-file` suffix reserved for writers (`quality-cli-help.md` Warn tier; not linted).** (M2, `options/sign_endpoints.rs:38`)
11. **Typo suggestions missing at the top level (external-subcommand plugin text) but present nested; removed names get no migration hint (0 deprecation windows in flight; 3 commands and 25 flags removed in 3 weeks).** (class 9, class 12)
12. **Defaults live in prose: 19 valued flags say "default" in help with `default: []` in cli.json; only 10 flags publish a default.** By design (IC-20), costs agents a parse. (class 11)

Not smells (hypothesis contradicted): value-type conflicts 0; non-kebab flags 0; non-snake choice values 0; non-`OCX_` public env 0; swapped positional order 0; optional-value grammar drift 0; negation grammar drift 0 (46 pairs one shape, 12 orphans all off-switches).

## Patterns worth encoding (what the fleet leader already does consistently)

1. **One machine-readable contract of the whole argument surface, committed and byte-tested** (`cli.json`: path, arity, value type, choices, defaults, env, hidden, `output` per leaf, a per-command `version`), plus a baseline and a break ledger. Encode: "export the clap tree to JSON, lint it, diff it against a baseline in CI". Generalises to any CLI.
2. **Deterministic lint over that JSON** (C01-C09): help on every arg, one short letter one meaning, kebab long flags and snake choice values, one value type per flag name, `--output/-o` for sinks, env = prefix + SCREAMING(flag), literal defaults, no secrets on argv, an output mode per leaf. Each has an exemption file entry citing a decision record; stale exemptions fail. Encode as a portable checker over any `--help` tree or clap/argparse dump.
3. **Shared option structs** (36 files under `options/`) make a flag identical everywhere: 72 of 82 multi-use names are byte-identical. Encode: "a flag used twice is one definition".
4. **Paired toggles `--X`/`--no-X` with last-wins** and an `Option<bool>`/enum resolver instead of raw booleans (46 pairs). Encode as the one negation grammar; add: off-switches for default-on behaviour are single `--no-X`.
5. **Optional values only via `require_equals`** (7 of 7), plus a guard against swallowing a positional. Encode as a rule with a grep-able test: `num_args(0..=1)` implies `require_equals`.
6. **`--`/`-` handling**: `value_terminator = "--"` on `exec`/`package exec`, `-` for stdin on `package push/test` layers and `package sbom --output`, `*-stdin` switches for secrets (6) with `stdin_secret` in the contract. Encode: secret input via `--X-stdin` or a file flag, never a value.
7. **Env var grammar**: `OCX_` prefix on 57 of 57, `OCX_NO_X` for negatives (10), foreign vars classified (93), plumbing `__OCX_*` hidden from users, a typed registry with visibility/propagation/secret flags, retired names that fail loudly naming the replacement (exit 78). Encode: env name derived from flag name; retired names error, never silently ignored.
8. **Deprecation machinery specified before need** (hidden old spelling, one stderr warning, named removal release, swept by a repo lint), and a rule "hard break plus ledger" otherwise. Encode the window rules; flag that no window exists to verify them.
9. **Two-tier help**: short <= ~70 chars imperative, long after a blank line; ASCII-only and no-internal-references tests walk the clap tree (`app::tests::cli_help_text_is_ascii`). Encode the two tests as checks that walk `--help`.
10. **Docs generated from the contract and gated** (`task website:reference:check`): the website reference is regenerated from help, so docs and code cannot disagree on flags. The only code/docs drift found is the stale installed binary, not the repo.

Era notes (2026-12-11): ocx 0.7.0 is unreleased; the installed 0.6.8 lacks 10 commands and its `--help` wording differs. Any rule citing ocx flags must pin the version. The `OCX_LOG`/`OCX_NO_COMPLETIONS` removals and the `run`, `package info`, `package describe` removals are 0.7 changes. Two flags (`--layers-from` x2) postdate the local debug build.

Caveats: value names rely on parsing `-h` text (not in cli.json); hidden/`launcher` nodes excluded from "visible" counts; "meaning" classes in class 2 are read from help text, a judgment, whereas all other classes are counted mechanically; the clap `overrides` gaps in the golden (class 5) were checked in source only for `rekor-upload` and `consent`.
