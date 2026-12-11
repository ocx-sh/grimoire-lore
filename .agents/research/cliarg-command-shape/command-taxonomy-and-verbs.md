---
title: "Command taxonomy and the family verb registry"
topic: "Operands, verbs and command taxonomy: when an input is a positional or a flag, and how commands are named, ordered and nested so an agent can predict the call shape of a command it has never seen"
agent: "sonnet subagent, workflow program clijson, cliarg-command-shape step"
model: "claude-sonnet-5-5 (Sonnet 5.5)"
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers: verb vocabulary and its inverse pairs, noun-verb order and depth, alias policy, external-subcommand (plugin) dispatch, twin commands across tiers, mode flags that should be commands, and the positional-versus-flag split only as it bears on command shape.
  Measured on the fleet: ocx (golden cli.json at HEAD fae8ca750, binary built from it), grim 0.16.0 binary, ocx-mirror, indexer, indexbot (counts taken from the clijson-audit files).
  Not covered: help layout and typo text (ux-cli), flag naming and value syntax (other cliarg topics), JSON output shape.
---

# Command taxonomy and the family verb registry

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Outside practice: what the primary sources agree on](#1-outside-practice-what-the-primary-sources-agree-on)
   2. [Where the sources disagree with each other](#2-where-the-sources-disagree-with-each-other)
   3. [Fleet measurements: leaf verbs](#3-fleet-measurements-leaf-verbs)
   4. [Cross-tool pairs](#4-cross-tool-pairs)
   5. [Twin commands across tiers (ocx project vs package)](#5-twin-commands-across-tiers)
   6. [Mode flags that change the verb](#6-mode-flags-that-change-the-verb)
   7. [The external-subcommand catch-all, probed](#7-the-external-subcommand-catch-all-probed)
   8. [The cost of late renaming](#8-the-cost-of-late-renaming)
   9. [Proposed family verb registry](#9-proposed-family-verb-registry)
   10. [Depth and order](#10-depth-and-order)
   11. [Positional versus flag, as it shapes the call](#11-positional-versus-flag-as-it-shapes-the-call)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- One verb, one meaning, fleet-wide: a leaf name denotes one effect class in every group of every tool. The fleet fails this today: `update` has 4 meanings in ocx, `push` appears in 4 groups plus a `patch publish` beside `patch push`, and `describe` (grim) and `inspect` (ocx) name the same act.
- Ship the verb registry (section 9) as a table in the rule; a leaf-name check decides membership, a verb-semantics heuristic decides meaning.
- Every non-leaf node is a singular or plural noun, the leaf is a registry verb (Nix, Azure and Fuchsia all say noun-noun-verb); the one allowed exception is a closed list of read-only noun leaves (`status`, `version`, `about`, `context`, `schema`, `why`, `completions`).
- Maximum depth is 3 command tokens after the binary (`ocx package cascade check`, `grim config registry add`). ocx-mirror reaches 4 (`package pipeline generate ci`) and `generate ci` is verb-then-noun inside a noun path.
- Every verb with an inverse ships the inverse (add/remove, install/uninstall, login/logout, allow/revoke, select/deselect, export/import, sign/verify, push/pull, `lock` has no inverse). A removal verb is `remove` unless the registry names another.
- A removal-class command has exactly one canonical verb per effect class: grim has 7 removal spellings (`remove`, `uninstall`, `config unset`, `config registry rm`, `rate --remove`, `logout`, `consent revoke`); fleet policy keeps 4 effect classes (declaration, install, key/credential, consent), each with one verb.
- Alias policy: an alias is visible, listed in `--help`, drawn from a closed set (`rm`, `ls`, `x`), at most one per command, never for a name that is a registry verb of a different meaning, and never a hidden alias without a removal date. Aliases that shadow a built-in are forbidden (cargo, git and gh all refuse them).
- External-subcommand dispatch (cargo/git/kubectl/gh pattern) is allowed only if: built-ins always win, unknown names produce a typo suggestion before any "install this plugin" hint, and the hint never prints an install command built from user-typed text. ocx today prints `ocx --global add ocx.sh/ocx/<typed word>` for any typo and loses clap's did-you-mean.
- A leaf name reused in two groups is a twin; twins must share meaning, have identical specs for every shared flag name, differ only by input source (lock/manifest versus explicit identifiers), and say the tier word in the first help sentence.
- A mode flag becomes its own command when it changes any of: the output schema, the exit-code contract, the side-effect class (read-only vs writing), or which other flags are legal. `ocx self update --check` changes three of the four; `ocx update --check` changes exit code only (65 on drift) and is acceptable as a flag.
- `--check` has one fleet-wide exit contract or it is not allowed: 0 clean, 65 drift, 75 skipped. `ocx self update --check` exits 0 when an update is available, while `ocx update --check`, `lock --check`, `upgrade --check` and `package cascade check` exit 65 on drift.
- Positionals: at most one positional per leaf unless the argument is a repeated homogeneous list or the order is intrinsic (`copy SRC DST`); a second distinct positional becomes a flag (Heroku, Fuchsia, Nix agree).
- Rename late costs: keep the old spelling working as a visible deprecated alias for at least one minor series, with a removal version in the deprecation text (Docker 1.13 kept all old commands; git keeps `checkout` after 2.23).
- Help first-verb rule: the first word of a leaf's help summary is the leaf verb or a registry gloss of it. `ocx patch push` is summarised "Publish a patch rule document", which is the verb of its sibling `patch publish`.
- Cross-tool: when two fleet tools both implement an effect class, they use the same verb. Open pairs: `describe` vs `inspect`; `package create` vs `build`; `fetch` vs `pull`/`show`; `select` vs `use`.
- Agents invent verbs from other ecosystems (`ls`, `rm`, `get`, `run`, `delete`, `info`); the cheapest catch is a registry lookup of the leaf name plus a probe that the called command exists in `--help` before use.

## Findings

### 1. Outside practice: what the primary sources agree on

**1.1 Noun-verb path, verb at the leaf.** Nix: "Commands should follow a noun-verb dialogue", `GROUP` is a noun, `COMMAND` is a verb, both lowercase and singular ([Nix 2.25 CLI guideline](https://nix.dev/manual/nix/2.25/development/cli-guideline)). Fuchsia: "Paths on the ffx command tree should follow a noun noun ... verb structure"; subcommands are imperative verbs; hyphenated verb tools like `add-foo`/`remove-foo` are forbidden in favour of `foo add` / `foo remove` ([Fuchsia CLI rubric](https://fuchsia.dev/fuchsia-src/development/api/cli)). Azure: "Commands must follow a [noun] [noun] [verb] pattern" and every command name contains a verb ([Azure CLI command guidelines](https://github.com/Azure/azure-cli/blob/dev/doc/command_guidelines.md)). Heroku: "topics are plural nouns and commands are verbs" ([Heroku CLI style guide](https://devcenter.heroku.com/articles/cli-style-guide)). clig.dev: "Either noun verb or verb noun ordering works, but noun verb seems to be more common" and the verbs must be consistent "across different types of objects" ([Command Line Interface Guidelines](https://clig.dev/)). Four of five primary guides mandate noun-verb; the fifth tolerates either but demands consistency inside one tool.

Correct / incorrect:

```
ocx package cascade check      # noun noun verb          correct
grim config registry add       # noun noun verb          correct
grim export plugin             # verb noun  (inverted)   incorrect in a noun-first tree
ocx-mirror package pipeline generate ci   # 4 deep, verb then noun   incorrect
```

**1.2 One verb, one meaning, synonyms banned.** PowerShell's rule: "Don't use a synonym of an approved verb. For example, always use `Remove`, never use `Delete` or `Eliminate`", and "Use the verb to describe the general scope of the action, and use parameters to further refine" ([Approved Verbs, updated 2026-03-31](https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/approved-verbs-for-windows-powershell-commands)). The page has a "Synonyms to avoid" column and a section "Similar Verbs for Different Actions" that splits close pairs: `New` creates a resource, `Add` adds to a container, `Set` replaces or creates with data; `Get` obtains a resource handle, `Read` opens and extracts content; `Find` looks for an object, `Search` creates a reference to a resource in a container; `Invoke` is synchronous, `Start` asynchronous. Fuchsia lists the opposites to use: add/remove, start/stop, get/set/unset, enable/disable, connect/disconnect, create/delete, register/deregister, import/export.

Entries from the PowerShell table that matter to a CLI fleet (verb: synonyms to avoid):

| Verb | Synonyms to avoid (PowerShell 7.4-7.7, 2026-03-31) |
|---|---|
| Add | Append, Attach, Concatenate, Insert |
| Remove | Clear, Cut, Dispose, Discard, Erase |
| New | Create, Generate, Build, Make, Allocate |
| Get | Read, Open, Cat, Type, Dir, Obtain, Dump, Acquire, Examine, Find, Search |
| Set | Write, Reset, Assign, Configure, Update |
| Update | Refresh, Renew, Recalculate, Re-index |
| Sync | Replicate, Coerce, Match |
| Test | Diagnose, Analyze, Salvage, Verify |
| Publish | Deploy, Release, Install |
| Install | Setup |
| Initialize | Erase, Init, Renew, Rebuild, Reinitialize, Setup |
| Start | Launch, Initiate, Boot |
| Stop | End, Kill, Terminate, Cancel |
| Invoke | Run, Start |
| Connect | Join, Telnet, Login |
| Export | Extract, Backup |
| Import | BulkLoad, Load |

This table is historical-vocabulary, not a command-line norm: the CLI world settled on `init`, `login`, `run`, `build`, `list`, `rm`. Section 9 states each divergence on purpose instead of by accident.

**1.3 Standard verbs have precise effects (Azure).** `create` is idempotent and returns the created resource; `update` "should always be PATCH-like" (selective, preserves existing values); `set` replaces all properties and resets unspecified ones ("far more rare"); `show` returns exit code 3 on 404; `list` is a single command with arguments for variants; `delete` returns nothing on success; child collections pair create/delete and add/remove ([Azure CLI command guidelines](https://github.com/Azure/azure-cli/blob/dev/doc/command_guidelines.md)). Azure's `update` means "modify properties", PowerShell's `Update` means "bring up to date"; both are PATCH-like in effect but differ in the source of the new state (caller vs upstream). That is the root of the fleet's `update` ambiguity (finding 3.2).

**1.4 Depth is a cost.** Azure: prefer `keyvault create` to `keyvault vault create` because the extra subgroup "adds unnecessary depth to the tree", and fold single-command subgroups into the parent with a hyphenated name. Docker's 1.13 restructure existed because "the Docker CLI now has a lot of commands (40 at the time of writing)... The many top-level commands clutters help pages and makes tab-completion harder" ([Docker 1.13 post, Jan 2017](https://www.docker.com/blog/whats-new-in-docker-1-13/)). Both pull in opposite directions: group to cut top-level width, flatten to cut depth. Fleet top-level widths: ocx 26, grim 26 (clijson-audit).

**1.5 Flag-versus-positional shape.** Heroku: "Flags are preferred to args", with `heroku fork --from sourceapp --to destapp` replacing `heroku fork destapp -a sourceapp` because the old order was unreadable; a single obvious argument stays positional (`heroku access:add user@example.com --privileges deploy`). Fuchsia: avoid positionals; "never use more than one positional argument in the same command". Nix lists the costs of `ARGUMENTS`: remembered order, worse completion, worse error messages, but "We don't discourage the use of ARGUMENTS". The three converge on: one positional at most, the thing the command acts on; everything else keyed.

**1.6 Aliases and abbreviations.** clig.dev: "There's nothing wrong with aliases... but they should be explicit and remain stable", and arbitrary prefix abbreviation freezes the namespace: once users type `mycmd i` for `install`, "you can't add any more commands beginning with i". It also warns that an implied default subcommand ("now you can never add a subcommand named echo") blocks future names, and that `update` vs `upgrade` as two subcommands is "quite confusing" ([clig.dev](https://clig.dev/)). Fuchsia: short aliases "sparingly", never for irreversible commands. Nix: "never use acronyms or abbreviations unless they are commonly used in other tools" and shorten a name only past 10-12 characters.

**1.7 Built-ins always beat externals and aliases.** Every surveyed tool agrees:

- kubectl: "It is currently not possible to create plugins that overwrite existing kubectl commands or extend commands other than create"; `kubectl-version` "will cause that plugin to never be executed"; `kubectl plugin list` warns on shadowed names ([kubectl plugins](https://kubernetes.io/docs/tasks/extend-kubectl/kubectl-plugins/)). Longest-name-first matching: `kubectl foo bar baz arg1` tries `kubectl-foo-bar-baz-arg1`, then `kubectl-foo-bar-baz`.
- gh: "An extension cannot override any of the core gh commands"; collisions are reached through `gh extension exec <name>`; "Extensions are not verified, signed, or endorsed by GitHub" ([gh extension manual](https://cli.github.com/manual/gh_extension)).
- cargo: "Aliases are not allowed to redefine existing built-in commands" ([Cargo config, alias](https://doc.rust-lang.org/cargo/reference/config.html#alias)). Separately, an alias that shadows an external subcommand (`cargo-clippy`) has warned since Rust 1.58.0 (2022-01-13) with "This was previously accepted but is being phased out; it will become a hard error in a future release", and the hard-error step is still an open item in the deprecations tracking issue [rust-lang/cargo#13629](https://github.com/rust-lang/cargo/issues/13629), opened 2024-03-22, label changed to `S-needs-design` on 2026-10-20 (so not accepted as of today).
- git: aliases that hide an existing git command are ignored (git-config(1), checked against the man page of git 2.43.0 installed locally: "aliases that hide existing Git commands are ignored").
- ocx's own ADR (`.claude/artifacts/adr_cli_plugin_pattern.md`, status Proposed, 2026-05-28) tabulates cargo, git, kubectl, helm, gh, pixi: "built-ins always shadow plugins; no surveyed tool inverts this".

### 2. Where the sources disagree with each other

| Question | Position A | Position B |
|---|---|---|
| `list` as a subcommand | Azure, Fuchsia: `list` is a standard verb | Heroku: "Never create a `*:list` command such as `heroku config:list`"; the topic root lists |
| Read-one verb | Azure, Fuchsia: `show` | PowerShell: `Get` (and Fuchsia also lists `get`/`set`/`unset`) |
| Verb inside leaf | Fuchsia: no hyphenated verb tools | Azure: "Descriptive, hyphenated command names are often a better option than single verbs" for non-standard verbs |
| Noun leaves | Nix: command "should be a VERB" with documented exceptions (`init`, `repl`) | Heroku: the root of a topic is the noun and lists |
| Short aliases | Fuchsia: lowercase letters, sparingly | Cargo ships `b`, `c`, `d`, `t`, `r`, `rm` as built-ins |
| Names length | Fuchsia: 3+ characters, no `bt` | Nix/cargo ship `x`-style and 1-letter aliases |
| `update` meaning | Azure: modify properties of a resource | PowerShell: bring a resource up to date |

Fleet decision points follow in sections 9 and 10: `list` and `show` are verbs (Azure/Fuchsia side), noun leaves are a closed list, the alias set is closed.

### 3. Fleet measurements: leaf verbs

Measured with `jq` over `crates/ocx_schema/tests/golden/cli.json` (HEAD fae8ca750) and `target/debug/ocx -h` walks; grim from `grim -h` (0.16.0) and the audit (dev build 0.17.1).

**3.1 ocx inventory (re-run: `jq -r '[.root|recurse(.commands[])|select(.commands|length==0)|.path|last]|group_by(.)|map(select(length>1))|map("\(.[0]) \(length)")|.[]' cli.json`).** 88 command nodes, 77 leaves, 53 distinct leaf names, 16 reused names covering 40 leaves, max depth 3. Reuse counts: `push` 4, `update` 4, `exec` 3, `export` 3, `pull` 3, `test` 3, and `env`, `import`, `init`, `inspect`, `setup`, `sign`, `sync`, `upgrade`, `vendor`, `why` twice each. Reuse is not bad by itself; it is bad when the effect differs.

**3.2 `update` has four effect classes in ocx:**

| Command | What it changes | Writes |
|---|---|---|
| `ocx update [NAMES]` | re-resolve declared tags to new digests | `ocx.lock` |
| `ocx index update` | refresh a local copy of the remote index for named packages | index cache |
| `ocx config update` | refresh the managed-config snapshot | snapshot |
| `ocx self update` | replace the ocx binary | installation |

All four fit PowerShell's "brings a resource up-to-date" (fetch newer upstream state into local state within existing constraints), so the meaning is defensible as one effect class "pull newer upstream state, change no constraints". What breaks it: `ocx upgrade` ("Move declared tags in ocx.toml to the newest published release") changes the constraints, and `ocx config upgrade` ("Move this host to the successor its configuration names") does the same for config. clig.dev names exactly this pair as confusing. `ocx index sync` ("Refresh every package one or more registries' catalogs list") and `patch sync` ("Pin patch rule sets from the registry; refresh older descriptors") sit next to `index update` with an effect that only differs by breadth. Section 9 resolves: `update` = refresh within constraints, `upgrade` = rewrite constraints, `sync` = converge the whole declared set, and the help summary must say which.

**3.3 Upload verbs.** `config push`, `package push`, `package description push`, `patch push` (4 `push`), plus `patch publish` beside `patch push`. Both patch commands have the help summary "Publish a ... to the patch registry" (`patch publish`: "Publish a patch descriptor", `patch push`: "Publish a patch rule document"). Two verbs for two document types in one group: the verb says nothing about the noun, and the help text uses the other verb. Correct shape: one verb, two nouns, `patch descriptor push` and `patch rule push` (or one `push` with a typed positional). PowerShell would reserve `Publish` for "makes a resource available to others", `Push` is not in its table at all (a stack verb: "adds an item to the top of a stack").

**3.4 Project/package twins: 7.** `env`, `exec`, `pull`, `inspect`, `export`, `import`, `vendor` exist as a project-level top-level command and as `package <verb>`. Flag overlap (jq, long names): `env` 13 vs 11 flags, 7 shared; `inspect` 5 vs 4, 4 shared; `vendor` 7 vs 6, 6 shared; `import` 2 vs 1, 1 shared; the by-leaf-name pairing in my jq picked non-tier pairs for `exec`, `pull` and `export` (`launcher exec`, `package description pull`, `direnv export` have 0 shared flags and are not twins); the tier twins are `exec`/`package exec`, `pull`/`package pull`, `export`/`package export` and were compared by help text only. See section 5.

**3.5 grim.** 44 nodes, 39 leaves, 5 groups, 26 top-level (audit). Verb-first group: `export plugin`, `export marketplace` (the only one; `export` is the group, `plugin` the leaf, so a noun sits at the leaf). Removal spellings: 7. Read-one spellings: 7 (`config get`, `config registry show`, `describe`, `fetch`, `context`, `why`, `status`). Abbreviation `rm` appears once (`config registry rm`) while top-level uses `remove`; ocx has `remove` with alias `rm`. `grim hook [alias: consent]` in 0.16.0 became a separate `consent` command in 0.17.1-dev (an alias that changed class). Hidden aliases that still work silently: `hook allow`, `hook revoke`, `hook deny`, `consent deny` (audit, 4 distinct deprecation mechanisms, none carries a removal date in the output).

**3.6 ocx-mirror, indexer, indexbot.** ocx-mirror: `package {sync, check, validate, pipeline {generate ci, plan, prepare, push, notify, describe, announce, patch, cascade, sign, sbom}}`, `registry sync`, `dist sync`, `schema`, `version`; depth 4 and a `describe`, `check`, `validate` triple in one tool. indexer (commander): 12 flat commands `init, ci, build, dev, enrich, state-key, site, ratings, downloads, stats-seed, probe, validate`; mixed verbs and nouns (`site`, `ratings`, `downloads` are nouns, `state-key` is a hyphenated noun). indexbot (argparse): 14 flat commands `reconcile, validate, validate-pr, render, seed-import, classify-pr, governance-check, governance-gate, governance-poll, label-failed-run, stale, ci, workflows-check, schema`; hyphenated `verb-noun` (`validate-pr`, `classify-pr`) and `noun-verb` (`governance-check`, `workflows-check`) both appear. Flat-hyphen is Azure's non-standard-verb escape; Fuchsia forbids it.

### 4. Cross-tool pairs

Probed by running `-h` on both binaries:

| Effect | grim | ocx | Verdict |
|---|---|---|---|
| Report metadata of a ref without installing | `describe <REFERENCE>`: "Report an artifact's metadata (kind, annotations, tags) without downloading its content" | `inspect` / `package inspect`: "Inspect one or more package references (platforms, metadata, or resolution chain)" | same effect class, two verbs; agents copy the wrong one. Registry: `inspect` (ocx has depth of use; Docker/Nix precedent); grim keeps `describe` as a visible deprecated alias. Note ocx-mirror also has `pipeline describe` |
| Shell completion script | `grim completions` (top-level plural noun) | `ocx shell completion` (singular, under `shell`) | noun leaf, plural vs singular, depth 1 vs 2. Registry: `completions` is not a verb; Nix wants singular. Decision in section 9 |
| Move pins to newer | `grim update`: "Re-resolve floating tags and re-materialize changed artifacts" | `ocx update` (lock only, `--pull` to materialize) and `ocx upgrade` (rewrites `ocx.toml`) | grim's `update` re-materializes; ocx `update` does not unless `--pull`. Same verb, different side-effect class |
| Mark current/default | `grim config registry use` | `ocx package select` / `deselect` | same effect class, two verbs |
| Create archive from local dir | `grim build` ("Validate and pack a local skill/rule (no push)") | `ocx package create` ("Creates an archive from a local package directory") | PowerShell: `Build` creates an artifact from input files, `New`/`Create` creates a resource |
| Download without installing | `grim fetch`: "Print an artifact's content without installing it" | `ocx package pull`: "Downloads packages into the local object store without creating install symlinks" | `fetch` in git means download without merge; grim's prints content. Same word, opposite effect to the git reader |
| Consent | `grim hook allow|revoke` (0.16.0), `consent allow|revoke` (dev) | `ocx shell allow|revoke` | consistent: `allow`/`revoke` |
| Auth | `grim login|logout` | `ocx login|logout` | consistent |

grim vs ocx cross-tool drift: 17 of 24 compared rows disagree (audit); this topic owns the verb rows.

### 5. Twin commands across tiers

`ocx` has two tiers: project (driven by `ocx.toml` + `ocx.lock`, no explicit identifiers) and package (explicit identifiers, `ocx package ...`). Same leaf name in both tiers:

| Project tier | Package tier | Difference in help |
|---|---|---|
| `ocx exec` "Run a command with the composed environment from the project toolchain" | `ocx package exec` "Runs installed packages" | tier word present in one; verb person differs ("Run"/"Runs") |
| `ocx pull` "Pre-warm the object store, then render the project toolchain" | `ocx package pull` "Downloads packages into the local object store without creating install symlinks" | project `pull` does an extra step (render) the package one does not: effect class differs |
| `ocx inspect` "Inspect what the project toolchain resolves to, without installing" | `ocx package inspect` | 4 of 4 shared flags identical |
| `ocx export`, `import`, `vendor`, `env` | `ocx package export`, `import`, `vendor`, `env` | `vendor` shares 6 of 6 package flags; `env` shares 7 |

Good twins differ only in input source: lock/manifest versus explicit identifiers. A twin that adds a side effect (project `pull` renders) or uses a different verb person in help ("Runs" vs "Run") is a smell a script can see. The twin lint (rule CMD-14) compares every shared long flag across the pair; ocx already has C04/C06 for value type per flag name across all commands (`crates/ocx_sdkgen/src/lint.rs:84-92`), which covers shared flags but not shared meaning of the verb.

### 6. Mode flags that change the verb

ocx has 8 command instances with `--check` or `--dry-run` that change what the command does:

```
ocx lock --check          Verify ocx.lock is current; exit 0 or 65, 78 when absent
ocx update --check        Verify the candidate lock would match the predecessor; exits 65 when a pin would change
ocx upgrade --check       Report tags that would move; exits 0 up to date, 65 otherwise
ocx config update --check Report the managed-config tier's status without fetching or swapping
ocx config upgrade --check
ocx self update --check   Check for a newer OCX version without installing it
ocx package cascade check (a command, not a flag)  exits 0 agree / 65 disagree / 64 bad package
```

Source evidence (`crates/ocx_cli/src/command/self_group/update.rs`): `self update --check` returns a different data type (`UpdateCheckData` vs `SelfUpdateData`), a different report schema (`{"status":"update_available","identifier":...}`), and exit 0 for "update available" ("Finding an update is not a failure, as with rustup and cargo") and 75 for skipped, while `ocx update --check` exits 65 for drift (`update.rs:216-222`, "drift is the answer `--check` was asked for"). Same flag, two exit contracts; a CI script written against one misreads the other.

A mode flag stays a flag when it only suppresses writes (dry-run semantics: same output schema, same exit codes). It becomes its own command when any of these four holds:

1. different output schema (JSON shape or table columns);
2. different exit-code contract (a status becomes the answer instead of an error);
3. side-effect class flips (writing to read-only);
4. it makes other flags illegal or required (`--check` with `--pull`/`--purge`, which `ocx update --check` must reject).

`self update --check` meets 1, 2 and 3: it should be `ocx self check` (cf. `ocx package cascade check`, which is the fleet's existing precedent for a separate read-only check command with 0/65 exits). `ocx update --check` meets 2 (65) and 3 (no write) but keeps the same output schema, so it stays a flag only if the exit contract is the fleet-wide `--check` contract (rule CMD-17). From memory (not fetched): `rustup check` and `npm outdated` follow the separate-command model and `cargo fmt --check` the flag model, where the schema is the same and only the exit code differs. This split is exactly the line drawn above.

### 7. The external-subcommand catch-all, probed

`crates/ocx_cli/src/command.rs:500` declares `#[command(external_subcommand)] External(Vec<OsString>)`; dispatch is in `app::plugin_dispatch`; design in `.claude/artifacts/adr_cli_plugin_pattern.md` (Proposed, 2026-05-28): "Built-ins always win; unknown names dispatch to External". Probes on the HEAD binary:

```
$ ocx run ; echo $?
error: unknown subcommand 'run'; if `ocx-run` is an official OCX plugin, install it with `ocx --global add ocx.sh/ocx/run`, otherwise put an `ocx-run` binary on your PATH
64

$ ocx instal            # a typo of install
error: unknown subcommand 'instal'; if `ocx-instal` is an official OCX plugin, install it with `ocx --global add ocx.sh/ocx/instal`, otherwise put an `ocx-instal` binary on your PATH     (1 line, exit 64, no suggestion)

$ grim instal           # no catch-all
error: unrecognized subcommand 'instal'
  tip: some similar subcommands exist: 'init', 'uninstall', 'install'
```

Findings:

- (a) A removed verb (`run`, renamed to `exec` in commit fed200c6f "rename run to exec") gives a hint that tells an agent to run `ocx --global add ocx.sh/ocx/run`, which looks like a recovery step but installs nothing real (or whatever package ever claims that name). The hint never says "`run` was renamed to `exec`". The ADR's own reserved-name list still contains `run`.
- (b) Every typo gets the same install suggestion built from untrusted typed text: `ocx --global add ocx.sh/ocx/<anything>`. An agent follows instructions literally (ux-agent-interfaces); this is a supply-chain-shaped prompt injection of the tool's own making.
- (c) clap's did-you-mean is lost: `grim instal` suggests 3 commands, `ocx instal` suggests none. clap's `allow_external_subcommands` routes unmatched tokens to the external variant before suggestions run (clap_builder 4.6.7, `Command::allow_external_subcommands`).
- (d) Exit code is 64 (usage), which is right.

Compare (from memory of git and cargo behaviour, not fetched this session; verify before quoting): git and cargo print did-you-mean suggestions for an unknown command before or alongside any PATH search. kubectl and gh refuse to let a plugin override a built-in, and `kubectl plugin list` warns about shadowed names. The ocx rule set below is derived from those facts.

### 8. The cost of late renaming

- **Docker 1.13 (2017):** 40 top-level commands regrouped under objects (`docker container list`, `docker image history`). "The old command syntax is still supported, but we encourage everybody to adopt the new syntax" ([Docker 1.13 post](https://www.docker.com/blog/whats-new-in-docker-1-13/)). Whether the old Docker forms are still accepted today was not verified here; the fleet's "remove the old spelling in the next version" (ocx 0.7 removed everything deprecated in 0.6; commit a801397cf) is the opposite trade.
- **git 2.23 (2019):** `git checkout` did too much, so `git switch` and `git restore` split it; "marked as experimental" in the release highlights ([GitHub blog, highlights from git 2.23](https://blog.github.com/open-source/git/highlights-from-git-2-23/)). Seven years later `git checkout` still works and the git-restore manual (checked 2026-12-11, covers up to 2.56.1) carries no experimental banner, so the new pair graduated without the old one being removed. The lesson is that the new spelling must not add cognitive load to the person who learned the old one; for agents trained on years of `git checkout`, the old spelling wins in their output.
- **ocx baseline-to-golden churn (2026-11-18 to 2026-12-09):** removed `run`, `package info`, `package describe`; 10 commands added; 78 acknowledged breaks in `contract/ledger.toml`. Pre-1.0, a rename is cheap for humans and expensive for agents with stale memory of the old name.
- **grim `hook` to `consent` (0.16.0 to 0.17.1-dev):** an alias became a separate command while `hook allow/revoke/deny` remain as hidden working aliases.

Policy implication: a rename ships the old name as a visible, working, deprecated alias that prints one stderr line `deprecated: use <new>, removal in <version>` (exit unchanged), with the removal version fixed in the registry table; the removal release turns the old name into a guided usage error (exit 64, names the new command) for one more minor series before the name disappears.

### 9. Proposed family verb registry

Legend: **L** = decided by a leaf-name check (grep/parse the leaf name against the registry); **H** = needs the verb-semantics heuristic (reviewer reads the effect). "Forbidden" means "do not use as a leaf name for this meaning"; a forbidden word may still be a tool-local verb for a different, registered meaning.

| Verb | Meaning (effect class) | Inverse | Forbidden synonyms | Class | Fleet status |
|---|---|---|---|---|---|
| `add` | declare an entry in the project manifest and lock it; no install side effect beyond what the manifest implies | `remove` | `append`, `attach`, `insert`, `declare`, `require` | L+H | ocx, grim consistent |
| `remove` | undo `add`: delete the declaration | `add` | `delete`, `rm` (primary), `erase`, `drop`, `undeclare` | L | grim `config registry rm` violates; ocx has alias `rm` |
| `install` | materialize an artifact into the host or client | `uninstall` | `setup` (for artifacts), `deploy`, `apply` | L+H | grim `install` materializes locked, ocx `package install` installs identifiers |
| `uninstall` | undo `install`; delete files and install record | `install` | `purge` as a verb, `delete`, `destroy` | L+H | grim `uninstall` also undeclares: composite, document it |
| `list` | enumerate a collection; zero or scope arguments | none | `ls` (primary), `enumerate`, `catalog` (as verb) | L | `index catalog` lists repositories; `index list` lists versions: split by noun, not verb |
| `show` | read one entity record, structured | none | `info`, `display`, `view`, `print` | L+H | grim `config registry show`, ocx `package deps/receipt` as noun leaves |
| `get` / `set` / `unset` | read, write, delete one scalar key in a keyed store (config) | `set` / `unset` | `read`, `write`, `assign`, `configure` | L | grim `config` consistent |
| `inspect` | report metadata of a reference or resolution without installing or mutating | none | `describe`, `info`, `examine`, `probe` | L+H | grim `describe` conflicts (decision) |
| `search` | find entries by a query argument | none | `find`, `query`, `lookup` | L | grim, indexer fine |
| `init` | scaffold project files in the current directory (host-independent) | none | `new`, `scaffold`, `bootstrap`, `create` | L | fleet consistent; PowerShell lists `Init` as avoided, `init` stays (git, cargo, npm, Nix keep it) |
| `setup` | adopt or refresh host-level or user-level integration; idempotent | none | `configure`, `integrate` | H | ocx `config setup`, `self setup` consistent |
| `build` | produce a local artifact from local source; no network | none | `create`, `make`, `generate`, `pack` | L+H | grim `build`; ocx `package create` conflicts |
| `create` | make a new record in a stateful remote or local system | `delete` | `new`, `make`, `allocate` | L+H | not used by grim; ocx uses it as `build` |
| `push` | upload bytes to a remote store | `pull` | `upload`, `send`, `put` | L | 4 groups plus `patch publish` |
| `pull` | download into the local store, no activation | `push` | `fetch`, `download`, `get` (for download) | L+H | grim `fetch` prints content: conflict |
| `publish` | make a set or batch discoverable to consumers (push plus index, announce or tag cascade) | none | `release` (as a synonym), `deploy` | H | grim `publish` + `release` split by scope; `patch publish` vs `push` conflict |
| `export` | write to a portable offline bundle | `import` | `extract`, `backup`, `dump` | L | consistent in ocx; grim `export` is verb-first group |
| `import` | read a portable bundle into the local store, offline | `export` | `load`, `restore`, `ingest` | L | ocx consistent |
| `vendor` | write a relocatable self-contained tree | none | `bundle`, `freeze` (as synonym) | H | ocx `vendor` + `package vendor` |
| `exec` | run an external command in the composed environment | none | `run`, `invoke`, `launch`, `spawn` | L | ocx `run` removed; alias `x` |
| `env` | print the composed environment (noun leaf allowed) | none | `environment`, `vars` | L | ocx |
| `lock` | resolve and write pins; idempotent | none (`unlock` not required) | `freeze`, `pin` (as verb), `resolve` | L+H | `patch freeze` is an unflagged synonym |
| `update` | refresh local state from upstream within existing constraints | none | `refresh`, `renew`, `recalculate`, `reindex` | L+H | 4 meanings, one effect class |
| `upgrade` | rewrite the declared constraints to newer versions | none | `bump`, `upgrade-all` | L+H | ocx only |
| `sync` | converge a whole declared set to its source; safe to re-run | none | `replicate`, `mirror` (verb), `reconcile`, `coerce` | L+H | indexbot `reconcile` |
| `check` | compare state to the expected state and report drift via exit code, never write | none | `compare`, `diff` (as verb), `audit` | L+H | `package cascade check`, `lock --check` |
| `validate` | static check of an input document against a schema, offline, no state read | none | `lint` (reserved for style), `parse` | L+H | ocx-mirror, indexer, indexbot |
| `verify` | cryptographic or attestation check of a published artifact | `sign` / `attest` | `confirm`, `authenticate` | L | `package verify` |
| `test` | run a candidate locally before publishing, side effects discarded | none | `try`, `dry`, `preview` | L+H | `package/patch/config test` consistent |
| `sign` / `attest` | add a signature or attestation | `verify` | `stamp`, `notarize` | L | ocx |
| `login` / `logout` | store and remove registry credentials | `logout` | `auth` (as leaf), `signin`, `connect` | L | fleet consistent; PowerShell lists `Login` as synonym to avoid, `login` stays (docker, gh, cargo) |
| `allow` / `revoke` | grant and withdraw consent | `revoke` | `deny` (as inverse), `trust`, `approve` | L | grim `deny` hidden alias |
| `select` / `deselect` | mark one entry current among installed or declared entries | `deselect` | `use`, `default`, `switch` | L+H | grim `config registry use` conflicts; PowerShell defines `Select` as "locates a resource": deliberate divergence |
| `copy` | duplicate to another registry or location | none | `cp`, `clone`, `replicate`, `promote` | L | `package copy` |
| `clean` | remove unreferenced local data (garbage collection) | none | `gc`, `purge`, `tidy` | L+H | `ocx clean` |
| `prune` | delete remote or declared entries matching a staleness predicate, guarded by `--dry-run` | none | `trim`, `expire` | L+H | `package prune` |
| `why` | explain which declaration or rule caused a state; read-only | none | `explain`, `trace`, `provenance` | L | ocx `config why`, `patch why`, grim `why` consistent |
| `status` | report current state without resolving or contacting anything | none | `state`, `info`, `summary` | L | ocx and grim consistent; `shell state` is a noun (diverges) |

Closed list of noun leaves allowed without a verb (read-only reports): `status`, `version`, `about`, `context`, `schema`, `env`, `deps`, `receipt`, `which`, `completions` (grim) / `shell completion` (ocx). Anything not in the registry must be a tool-local verb declared in a `local verbs` table in that tool's CLI documentation with a one-line meaning, inverse and the nearest registry verb it is not (examples: `announce`, `claim`, `cascade`, `attest`, `rate`, `freeze`).

Open decisions encoded above, with the reason so a reviewer can overturn them:

- `inspect` over `describe`: ocx has `inspect` in two tiers (2 leaves) and ocx-mirror also has a `pipeline describe` leaf (its meaning was not probed), so `describe` is at least a second spelling inside the fleet.
- `select` over `use`: only `select` has a registered inverse in the fleet, `deselect`.
- `fetch` forbidden as "print content": git readers expect download-without-merge.
- `build` for local artifact production, `create` for stateful records: PowerShell and Azure give `New`/`create` that meaning and give `Build` the artifact-from-source meaning ("This verb was added in PowerShell 6").
- `release` is only a grim tool-local verb for pack+push+cascade-tags; PowerShell lists `Release` as a synonym to avoid for `Publish`. Keep `grim release` as a tool-local verb with the meaning stated, but do not extend it to ocx.

### 10. Depth and order

- Depth = number of command tokens after the binary name. Fleet measurement: ocx max 3 (`package cascade check`, `package description push`), grim max 3 (`config registry add`), ocx-mirror max 4 (`package pipeline generate ci`), indexer and indexbot 1.
- Rule: max 3. A fourth level means one of the nouns belongs one level up as an option or a flat hyphenated command (Azure: fold single-command subgroups) or the group is two products.
- Order: noun before verb at every level; the last token is a registry verb or a listed noun leaf. Inverted: `grim export plugin|marketplace` (verb group, noun leaves) and `ocx-mirror pipeline generate ci` (a verb node with a child). Correct: `grim package export --as plugin`, or `grim plugin export` / `grim marketplace export`.
- Top-level width: ocx and grim both have 26. Docker restructured at 40. Cap at 30 top-level commands; beyond that, group by object.
- Groups with one visible leaf are folded into the parent (Azure); `self` has 3 leaves, `direnv` 2: acceptable.
- Plural vs singular groups: ocx `package`, `index`, `patch`, `config`, `shell` are singular; Nix says singular, Heroku says plural topics. Fleet decision: singular, because all existing groups are singular (0 plural groups in ocx or grim at HEAD).

### 11. Positional versus flag, as it shapes the call

Fleet numbers (audit): ocx 67 positionals across 59 of 77 leaves (46 required, 38 repeatable); grim: release `<PATH> <REFERENCE>` is the only command with reference second, add/describe/fetch/rate take `<REFERENCE>` first (4 vs 1); registry subcommands take `<ALIAS>` as the only positional in 6 of 6. ocx-mirror `--spec` as a flag 10 times vs positional 6; indexer `[root]` positional in 9 commands vs `--root` once; scripts use flags for ~30 primary inputs and positional paths in 40+.

Rule of the three primary guides: a positional is the single thing the command acts on, a repeated list of the same kind, or the pair whose order is intrinsic (`copy SRC DST`). Everything else is a flag. Operationally for agents, a positional with a name that is not clear from `Usage:` (`<ALIAS>`, `<REFERENCE>`) has to be learned per command; an identically named flag works everywhere.

Correct / incorrect:

```
grim release <PATH> <REFERENCE>     two positionals, reversed relative to add/describe (reference first)    incorrect
grim release <REFERENCE> --path P   one positional, matches add/describe/fetch/rate                           correct
ocx-mirror ... --spec FILE          flag in 10 places, positional in 6                                         pick one per primary input
```

## Normative guidance candidates

Each rule: statement; rationale; how verified; CHECK CLASS. Rule ids CMD-nn are candidate ids and do not claim a number in the shipped catalog (`UX-CLI-nn` in the catalog already reaches 12; these extend, they do not restate them).

**CMD-01. Every leaf name is a registry verb or a listed noun leaf.**
Rationale: an agent that has seen one tool's `list` predicts every tool's `list`; a name outside the registry has no prior.
Verify: walk the tree from `--help`, collect leaf names, diff against the registry table (section 9) plus the tool's `local verbs` table plus the noun-leaf list.
CHECK CLASS: deterministic. Probe: binary `--help` walk. Algorithm: `walk(path)`: run `<bin> <path> -h`, parse the `Commands:` section (lines indented two spaces, first token, skip `help`); a node with no `Commands:` section is a leaf; collect `last(path)`; fail on any name not in `registry ∪ local ∪ noun_leaves`; for a clap tool the same set comes from `jq '[.root|recurse(.commands[])|select(.commands|length==0)|.path|last]' cli.json`.

**CMD-02. A forbidden synonym is never a leaf name.**
Rationale: `delete`, `rm`, `ls`, `info`, `run`, `get` for download are the invented-from-habit names; PowerShell's 2026 table and the fleet audit both show how fast they multiply (grim has 7 removal spellings).
Verify: same walk; fail if a leaf name appears in the `Forbidden synonyms` column of a different verb and is not registered as an alias of that verb.
CHECK CLASS: deterministic. Probe: the walk of CMD-01. Algorithm: load the registry as `{forbidden_word -> registry_verb}`; for each leaf name `n`, if `n` in the map and `n` is not the verb itself, report `n -> use <registry_verb>`.

**CMD-03. All non-leaf nodes are nouns; the last token is a verb (or a listed noun leaf). Order is noun before verb.**
Rationale: Nix, Fuchsia, Azure agree; it lets completion, help grouping and agent guessing be `<noun> <verb>`.
Verify: classify each node: a node with children is a group; a group name that is in the registry verb set is a violation (`export`, `update`, `sync` as a group), and a leaf name that is not a registry verb and not a noun leaf is a violation by CMD-01.
CHECK CLASS: deterministic. Probe: the walk; a group named by a registry verb (`grim export` with `plugin`, `marketplace` children, `ocx-mirror generate ci`) fails.

**CMD-04. Max depth is 3 command tokens.**
Rationale: Azure's depth cost; 3 already holds 100% of ocx and grim leaves; the ocx-mirror `package pipeline generate ci` shows what 4 looks like (a verb in the middle).
Verify: depth of the deepest leaf.
CHECK CLASS: deterministic. Probe: the walk; `max(len(path)) <= 3`.

**CMD-05. At most 30 top-level commands; a top-level command that is a flat hyphenated `verb-noun` or `noun-verb` pair is allowed only in single-purpose tools (no groups).**
Rationale: Docker 1.13 regrouped at 40; indexbot (14 flat hyphenated: `validate-pr`, `governance-check`) and indexer (12 flat) are single-purpose and stay flat; growing them past 20 forces groups.
Verify: count top-level commands; flag a tool that mixes group nodes and hyphenated multi-word leaves.
CHECK CLASS: deterministic. Probe: the walk. `len(top_level) <= 30`; in a tool with any group node, no top-level leaf name matches `^[a-z]+-[a-z]+$` unless in the local verbs table.

**CMD-06. Every registry verb with an inverse ships the inverse in the same group.**
Rationale: an agent that finds `add` guesses `remove`; a missing inverse means a guess fails (ocx has `select`/`deselect`; grim registry has `use` with no inverse).
Verify: for each group, for each leaf with an inverse in the registry, check that the sibling leaf exists.
CHECK CLASS: deterministic. Probe: the walk plus the registry `inverse` column. Algorithm: `for g in groups: for leaf in leaves(g): if inv(leaf) and inv(leaf) not in leaves(g): fail`. Exemptions go in an allow list with a reason (`login` has `logout`; `lock` has none by registry).

**CMD-07. One verb, one effect class: for each registry verb, the effect-class label in every help summary is the same.**
Rationale: `update` writing the lock, the index cache, the snapshot and the binary is only coherent because all fetch upstream within constraints; a fifth meaning ("update a record") would break it.
Verify: for each occurrence of a registry verb as a leaf, read its help summary and its `long_help`, and answer: does this command (a) fetch newer upstream into local state, (b) change declared constraints, (c) write a document the caller supplies, or (d) delete? The effect-class letter must equal the registry's for that verb.
CHECK CLASS: judgment. Reading heuristic "the effect-class test": for each occurrence, name the object that changes and the source of the new value; the registry fixes which source is allowed for the verb. Question: "if this leaf were renamed to its registry verb's inverse, would the pair still make sense?"

**CMD-08. The first verb of a leaf's help summary is the leaf name or one of its registry glosses.**
Rationale: `ocx patch push` is summarised "Publish a patch rule document to the patch registry", and `patch publish` uses the same verb; help text is what an agent reads when it chooses between two leaves.
Verify: take the first word of `-h` line 1, lowercase it, strip a trailing `s`/`es`; it must be in `{leaf_name} ∪ gloss(leaf_name)`.
CHECK CLASS: deterministic. Probe: the walk with `-h` first line. Gloss table is a column of the registry (for example `push -> {push, upload, send}`, `remove -> {remove, delete, undeclare}`); a mismatch such as leaf `push` with first word `publish` fails. False-positive rate is low (leaf verbs are usually imperatives); exemptions by allow list.

**CMD-09. A removal verb is `remove` unless the registry names another for that effect class.**
Rationale: 7 spellings in grim; the four effect classes (declaration `remove`, host `uninstall`, key `unset`, credential/consent `logout`/`revoke`) are the only registered ones.
Verify: list leaves whose help summary starts with `Remove|Delete|Undeclare|Withdraw|Drop|Erase`; each leaf name must be the registry's verb for that class.
CHECK CLASS: deterministic for the name part; judgment for "which effect class". Probe: walk plus first-word of help. Algorithm: `if first_word(help) in {remove,delete,undeclare,drop,erase} and leaf not in {remove,uninstall,unset,logout,revoke,prune,clean,deselect}: fail`.

**CMD-10. Aliases are a closed set and every alias is visible.**
Rationale: clig.dev "explicit and stable"; hidden aliases (grim: 4 hidden but working) cannot be discovered by an agent and cannot be removed safely.
Verify: for each command, aliases from `--help` (`[alias: x]` or golden file) must be in `{rm, ls, x}` (plus the deprecation alias of rule CMD-12); at most one alias per command; a hidden alias must be a deprecation alias with a removal version.
CHECK CLASS: deterministic. Probe: static source parse: `grep -rn 'visible_alias\|alias *=\|hide *= *true' src --include='*.rs'` (clap) or the golden `aliases` field; fail on hidden aliases without a registered removal date in the deprecations table.

**CMD-11. An alias never shadows a built-in command or flag and never names a registry verb with a different meaning.**
Rationale: cargo and git ignore or reject shadowing aliases; cargo#13629 shows the multi-year path from warning to error.
Verify: the alias set intersected with all leaf names and all group names of the tool and of the registry verbs.
CHECK CLASS: deterministic. Probe: walk plus alias list. `aliases ∩ (all_names ∪ registry_verbs) = ∅` except `rm -> remove`, `ls -> list`, `x -> exec` mapping to their own registry verb.

**CMD-12. A renamed command keeps its old name as a visible working alias for at least one minor series, prints one stderr line, and has a removal version in the deprecations table.**
Rationale: Docker 1.13 (old forms still supported), git (`checkout` still works). A rename with no overlap breaks agents with stale memory.
Verify: for every name in the previous release's golden command list that is missing now, require an alias or a guided-error entry in the deprecations table.
CHECK CLASS: deterministic. Probe: schema diff between the release baseline (`crates/ocx_schema/contract/baseline/cli.json`) and the current golden. Algorithm: `removed = names(baseline) - names(current)`; fail if any `removed` is absent from `deprecations.toml` with `until` set. ocx's ratchet already does the diff; the missing piece is the "name has an alias row" condition.

**CMD-13. External subcommands: built-ins win, an unknown name suggests built-ins first, and the hint never builds an install command from typed text.**
Rationale: ocx today prints `ocx --global add ocx.sh/ocx/<typed word>` for `ocx instal`, loses clap's did-you-mean, and does not name the rename for `ocx run`. kubectl/gh/cargo/git all keep built-ins on top.
Verify: three probes against the binary: (1) typo of a built-in prints a suggestion containing that built-in; (2) a removed verb names its replacement; (3) the unknown-subcommand message contains no `add`/`install` command built from the typed token unless the token is in a published plugin allow-list.
CHECK CLASS: deterministic. Probe: binary probe. Algorithm: for 5 sampled leaf names `n`, run `<bin> <n[:-1]>`; require stderr to contain `n` (suggestion) and not match `add .*<typed>`; run each removed name from the deprecations table; require stderr to contain its replacement; assert exit 64. Exit 64 in all cases.

**CMD-14. Twin commands: same leaf name in two groups means same effect class, identical specs for every shared flag name, and a tier word in the first help sentence.**
Rationale: project/package twins (7 in ocx) differ only by input source; `ocx pull` renders and `ocx package pull` does not, which an agent cannot see from the name.
Verify: group leaf names; for each name with two or more paths, compare shared long flags (value type, short, repeatable, default, choice set, require_equals) and compare effects.
CHECK CLASS: deterministic for the flag part; judgment for the effect part. Probe: `jq` over the golden `cli.json` (`group_by(.leaf)`, flag attribute tuple per long name across the twin pair; fail on any differing tuple). Judgment half: question "does the twin with fewer inputs do strictly the same, only from the lock/manifest instead of from identifiers?" Answered no for `pull`.

**CMD-15. Two leaves in one group never share a registry-verb meaning with different verbs, and never use two verbs for one noun type.**
Rationale: `patch push` (rule document) beside `patch publish` (descriptor) made the verb carry the noun; correct shape: one verb, nouns as subgroups (`patch rule push`, `patch descriptor push`) or one command with a typed positional.
Verify: in each group, list leaf verbs; two leaves whose help summaries share the same registry-verb gloss and the same destination noun are a violation; two leaves whose names differ only in a registry-verb pair that are not inverses (`push`/`publish`, `update`/`upgrade`, `sync`/`update`) require both help summaries to contain the discriminating word from the registry (constraints vs lock, named vs whole set).
CHECK CLASS: judgment. Heuristic: "the same-group sibling test": read the two summaries aloud; if you cannot say in one clause what differs without the noun, fail.

**CMD-16. `update` refreshes within constraints, `upgrade` rewrites constraints, `sync` converges the whole declared set; the help summary says which.**
Rationale: clig.dev flags update/upgrade as confusing; the fleet has both, so the line must be written down.
Verify: summaries for leaves named `update|upgrade|sync` contain one of `within`, `constraints`, `declared`, `lock`, `snapshot`, `cache`, `every`, `the whole` (a discriminator token); `upgrade` summaries mention the manifest file they edit.
CHECK CLASS: judgment (token presence is a deterministic pre-filter). Probe: grep of `-h` first line for the discriminator tokens; reading question: "after this command, did the file that declares constraints change?" Must be yes only for `upgrade`.

**CMD-17. `--check` has one exit contract fleet-wide: 0 clean, 65 drift or mismatch, 75 skipped (offline, throttled), 64 usage.**
Rationale: `ocx update --check`, `lock --check`, `upgrade --check` and `package cascade check` exit 65 on drift; `ocx self update --check` exits 0 on "update available" and 75 on skipped; a CI script written against one fails silently on the other.
Verify: for every command that declares `--check`, read the source doc comment or probe with a fixture where drift exists and assert exit 65 (or write the drift case in a golden test).
CHECK CLASS: deterministic. Probe: static source parse plus fixture. Algorithm: `grep -rn 'long *= *"check"\|--check' src`; for each hit, find the `exit_code_for_check`-style function and assert that the drift variant maps to `DataError`; or run the command against a fixture with known drift and assert exit 65. `ocx self update --check` fails today.

**CMD-18. A mode flag becomes its own command when it changes output schema, exit-code contract, side-effect class, or which flags are legal.**
Rationale: `self update --check` changes all but the legal-flag set; `ocx update --check` changes only the exit code. A command with a `--check` that has its own JSON schema is two commands in one clap struct.
Verify: for each command with `--check`, `--dry-run`, `--list`, `--only`, `--status`, compare the JSON output schema with and without the flag, the documented exit codes with and without, and whether the code path writes. Any one difference of the first three: split.
CHECK CLASS: deterministic for schema and exit code (schema diff: run both modes on a fixture and compare `schema` or keys of the JSON; exit code comparison); judgment for side-effect class (reader answers: "does the flagged path write anything the unflagged path writes?" if the flagged path is read-only and the unflagged path writes, it is two commands only if the schema or exit also differ, else a legitimate dry-run).

**CMD-19. One positional per leaf, except a homogeneous repeated list or an intrinsically ordered pair; the positional is the object acted on.**
Rationale: Heroku, Fuchsia, Nix agree; fleet: grim release is the one command with the reference second.
Verify: count positionals per leaf; leaves with two or more must be `[NAMES]...`-shaped or in a `ordered pairs` allow list (`copy SRC DST`, `config set KEY VALUE`).
CHECK CLASS: deterministic. Probe: golden `cli.json` `args[]` with no `long`. Algorithm: `positionals = [a for a in args if not a.long]`; fail if `len(distinct non-repeatable positionals) > 1` and the leaf is not in the allow list. The first positional name (`REFERENCE`, `ALIAS`, `PATH`) must equal the same name across leaves with the same registry verb.

**CMD-20. The same positional name appears in the same position across the registry-verb family.**
Rationale: `release <PATH> <REFERENCE>` vs `add|describe|fetch|rate <REFERENCE>`.
Verify: for each positional name, list the positions; a name that appears at index 0 in one leaf and 1 in another fails.
CHECK CLASS: deterministic. Probe: golden parse; group `(name, index)`.

**CMD-21. A noun leaf is read-only and listed.**
Rationale: `status`, `version`, `about`, `deps`, `receipt`, `which` read state; nothing noun-named may write.
Verify: for each leaf not in the registry verbs, check it is in the noun-leaf list and its declared output mode is read-only (ocx C09 declares an output mode per leaf; use the "writes" flag in the contract metadata).
CHECK CLASS: deterministic. Probe: the walk + contract metadata; fail on a non-registry leaf without a read-only declaration.

**CMD-22. Cross-tool: two tools of the family that implement the same effect class use the same verb; the registry is the arbiter.**
Rationale: `grim describe` vs `ocx inspect`, `grim fetch` vs `ocx package pull`, `grim build` vs `ocx package create`.
Verify: collect leaf names of all family tools into a single table keyed by help-summary effect; flag effect classes with more than one leaf name across tools.
CHECK CLASS: judgment, with a deterministic pre-filter: group leaves by the normalised first three words of the help summary (lowercase, strip articles) across tools; clusters with more than one distinct leaf name go to the reviewer. Question: "would an agent that learned this in tool A guess the name in tool B?"

**CMD-23. Singular group nouns, lowercase kebab-case, no abbreviations except a listed set (`rm`, `ls`, `x` as aliases only).**
Rationale: Nix; fleet is singular already (0 plural groups at HEAD).
Verify: regex on node names: `^[a-z][a-z0-9]*(-[a-z0-9]+)*$`, no trailing `s` on group names (a short allow list for `settings`, `status`).
CHECK CLASS: deterministic. Probe: the walk; `re.fullmatch` and a plural heuristic over group names only.

**CMD-24. A command that removes or replaces has a verb from `remove|uninstall|unset|logout|revoke|prune|clean|deselect`, never a verb that suggests creation; a command that adds has a verb from `add|install|create|build|init|import|push|pull|setup|allow|select`.**
Rationale: the leaf name is the only warning a caller gets before running it; ux-cli covers `--dry-run` and confirmations, this covers the name.
Verify: compare the leaf verb's registry effect class with the help text's first sentence and flags (`--purge`, `--force`).
CHECK CLASS: judgment. Heuristic: "name-versus-blast-radius": read the leaf name, then list what it deletes; the name must not understate it (`grim uninstall` deletes files, drops the install record and undeclares: say so in the name or the summary).

**CMD-25. External subcommands appear in `--help` or `plugin list` and are never invoked for a name that matches an alias, built-in or removed built-in.**
Rationale: an agent cannot find a plugin it cannot list; ADR deferred `plugin list` ("No ocx plugin list subcommand in v1").
Verify: `<bin> --help` or `<bin> plugin list` shows discovered externals; invoke a plugin named like a built-in and assert the built-in runs.
CHECK CLASS: deterministic. Probe: binary probe with a temp `PATH` containing `<bin>-<builtin>`; assert built-in runs (kubectl: "never executed"); assert listing exists.

## AI-agent angle

**Designing the interface (what an LLM writes wrong).**

| Mistake | Why | Smallest mechanical check |
|---|---|---|
| Invents a synonym from another ecosystem (`delete`, `ls`, `info`, `get`, `run`, `fetch`, `describe`) when adding a command | training mix of docker/kubectl/git/npm; no registry in context | CMD-02: grep leaf names against `Forbidden synonyms` |
| Adds a hyphenated `verb-noun` leaf (`validate-pr`) or a verb group (`generate ci`) instead of a noun group | copies flat script style; hyphenation is the cheapest edit | CMD-03/CMD-05 walk |
| Adds a verb without its inverse (`select` without `deselect`) | writes the feature, not the lifecycle | CMD-06 |
| Uses `update` for a new thing with a new effect (a fifth meaning) | name looks right | CMD-07 judgment: effect-class test; CMD-16 token filter |
| Splits one effect into two commands by noun type with different verbs (`push`/`publish`) | the two sources came from two prompts | CMD-15 |
| Adds a `--check` flag and invents a new exit-code contract (0 on available) | copying rustup/cargo precedent from memory | CMD-17 fixture probe |
| Renames a command and drops the old name | tidy-minded refactor | CMD-12 baseline diff |
| Adds external-subcommand support and an install-hint that interpolates the typed token | helpful-looking error message | CMD-13 typo probe |
| Makes the second argument positional because the first is | symmetry | CMD-19/CMD-20 |
| Adds short alias freely (`-p`, `ls`) | habit | CMD-10/CMD-11 |

**Calling the interface (what an LLM does wrong).**

| Mistake | Why | Smallest mechanical check |
|---|---|---|
| Calls `ocx run` (removed), `ocx package info`, `grim hook allow` (renamed) from memory of an earlier version | stale training data vs a fast-moving pre-1.0 tree; the catch-all error says "install ocx-run" instead of "use exec" | before calling, run `<bin> <group> -h` and read the `Commands:` section; CMD-13 fix makes the error name the replacement |
| Follows the "install this plugin" hint literally and runs `ocx --global add ocx.sh/ocx/<typo>` | agents follow output literally | CMD-13; also a sandbox rule: never run an install command from an error message without the registry allow-list |
| Copies `describe` into ocx or `inspect` into grim | cross-tool habit | CMD-22 and `command -v`-style existence probe: `<bin> <leaf> --help >/dev/null 2>&1` before use |
| Treats `--check` as "exit 0 means no update" everywhere | the contracts differ (CMD-17) | read the command's `--help` Exit status section; assert exit code table in help |
| Calls the project-tier twin when it means the package tier (`ocx pull` vs `ocx package pull`) | same leaf name, different noun | CMD-14 tier word in the help summary; check `Usage:` for `[NAMES]` vs `<IDENTIFIERS>` |
| Passes two positionals in the wrong order (`grim release REF PATH`) | CMD-20 inconsistency | read `Usage:` line each time; never infer position from another command |
| Uses `rm` or `ls` aliases in a tool that does not define them (`grim config registry ls` vs `list`) | alias set differs per command | CMD-10 closed set means the alias exists everywhere or nowhere; probe `-h` |

## Contested / evolving

- **`list` as a verb vs the noun root as list (Heroku `heroku config`).** Azure/Fuchsia/ocx/grim use `list`; Heroku forbids `*:list`. Direction as of 2026-12: `list` explicit wins in new multi-tool families because agents search for the verb; Heroku's form survives as a convenience (bare `grim config` could list). No change expected.
- **`show` vs `get` for read-one.** PowerShell `Get`, Azure/Fuchsia `show`, kubectl `get`/`describe`. Fleet uses `show` for records and `get` for scalars. Trending: nothing converging; the registry split by cardinality (record vs scalar) is a local choice, not an outside consensus.
- **`describe` vs `inspect` vs `show` (metadata without effect).** kubectl `describe`, docker `inspect`, git `show`. No convergence; ocx and grim are the only place the disagreement matters. As of 2026-12, `inspect` is a safe default because docker uses it (from memory) and ocx already ships it in two tiers.
- **Aliases that shadow external subcommands.** cargo warns since 1.58.0 (2022-01-13) and plans a hard error; [#13629](https://github.com/rust-lang/cargo/issues/13629) was relabeled `S-needs-design` on 2026-10-20, so the timeline moved back. Trend: stricter, but undated.
- **`git switch`/`git restore` experimental banner.** Release highlights of 2.23 (2019) marked them experimental; the 2.56.1 manual has no banner. Whether to prefer the new pair in agent-facing docs: agents still emit `git checkout` for both jobs, so a rule that depends on agents using switch/restore is out of reach; the lesson for command design is that splitting an overloaded verb costs years of dual vocabulary, so name it once.
- **Plural vs singular group nouns.** Nix and the fleet: singular; Heroku topics: plural. Fleet decision, not an industry one.
- **Verb-first groups.** `grim export plugin`, `cargo add`: single verb groups with a mode noun are common (`gh pr create`, `gh issue list` are noun-verb, `gh api` is noun). No pressure to change except consistency inside one tool.
- **Closed alias set.** cargo ships `b c d t r rm`; Fuchsia bans short aliases for irreversible commands and requires 3+ characters; clig.dev allows aliases. The fleet's `x` for `exec` collides with Fuchsia's rule (`x` is 1 character) and no other fleet tool has it; the set `{rm, ls, x}` is a pragmatic choice that lowers typing cost for humans and has no payoff for agents; it may shrink to `{rm, ls}` once `ocx x` usage is measured.
- **Mode flag vs own command for check/dry-run.** `cargo fmt --check` flag, `rustup check` and `npm outdated` commands (all from memory, unfetched); the dividing line (schema, exit, side-effect) is the fleet's reading; no outside source states it.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://learn.microsoft.com/en-us/powershell/scripting/developer/cmdlet/approved-verbs-for-windows-powershell-commands | PowerShell approved verbs, with Synonyms-to-avoid column and "Similar Verbs for Different Actions" (primary) | updated 2026-03-31; PowerShell 5.1, 7.4-7.7 | the only maintained, exhaustive verb registry with forbidden synonyms; the model for the registry table |
| https://github.com/Azure/azure-cli/blob/dev/doc/command_guidelines.md | Azure CLI command guidelines: create/update/set/show/list/delete semantics, noun-noun-verb, depth (primary) | dev branch, read 2026-12-11 | exact effect definitions per verb, including `update` PATCH-like vs `set` replace |
| https://fuchsia.dev/fuchsia-src/development/api/cli | Fuchsia CLI rubric: noun-noun-verb, verb opposites, at most one positional, no hyphenated tools (primary) | read 2026-12-11 | the strictest published rule set; agrees with Azure and Nix |
| https://nix.dev/manual/nix/2.25/development/cli-guideline | Nix 2.25 CLI guideline: noun-verb dialogue, singular lowercase, abbreviation limits, ARGUMENTS vs OPTIONS (primary) | Nix 2.25 manual | states noun-verb as a rule with documented exceptions (`init`, `repl`) |
| https://devcenter.heroku.com/articles/cli-style-guide | Heroku CLI style guide: topics are plural nouns, no `*:list`, flags preferred to args (primary) | read 2026-12-11 | the clearest argument for flags over positionals with a worked example |
| https://clig.dev/ | Command Line Interface Guidelines: consistency of verbs across objects, noun verb order, update vs upgrade, abbreviation freeze, catch-all danger | read 2026-12-11 | the cross-ecosystem synthesis the other primaries do not give |
| https://kubernetes.io/docs/tasks/extend-kubectl/kubectl-plugins/ | kubectl plugin docs: naming, longest-match, built-ins never overridden, `plugin list` warnings (primary) | Kubernetes docs, read 2026-12-11 | the exact precedence rule and its limitation text |
| https://kubernetes.io/docs/reference/kubectl/conventions/ | kubectl conventions: scripting-stability advice (fully qualified resource names, machine output) (primary) | Kubernetes docs, read 2026-12-11 | shows what kubectl guarantees for scripts and what it does not say about verbs; do not cite it for naming |
| https://cli.github.com/manual/gh_extension | gh extension manual: `gh-` prefix, cannot override core commands, `gh extension exec` (primary) | read 2026-12-11 | the escape hatch for a name collision and the trust warning |
| https://doc.rust-lang.org/cargo/reference/config.html#alias | Cargo config reference, `[alias]`: aliases cannot redefine built-ins (primary) | Cargo book, read 2026-12-11 | exact wording of the alias rule |
| https://github.com/rust-lang/cargo/issues/13629 | Cargo "Next step for deprecations": alias shadowing external subcommand to become a hard error (primary) | opened 2024-03-22; relabeled 2026-10-20; warning since Rust 1.58.0 (2022-01-13) | measured cost of letting aliases shadow externals: years of warning, no error yet |
| https://blog.github.com/open-source/git/highlights-from-git-2-23/ | GitHub blog, highlights from git 2.23: switch/restore split of checkout, "experimental" (primary) | 2019-08 | the canonical example of splitting an overloaded verb late |
| https://git-scm.com/docs/git-restore | git-restore manual, current: no experimental banner, covers through 2.56.1 (primary) | read 2026-12-11 | shows the split graduated without removing `checkout` |
| https://git-scm.com/docs/git-switch | git-switch manual: branch-only semantics (primary) | read 2026-12-11 | the narrower contract that replaced `checkout -b` |
| https://www.docker.com/blog/whats-new-in-docker-1-13/ | Docker 1.13 post: 40 commands regrouped under objects, old syntax kept (primary) | 2017-01 | the cost and mechanism of a management-command restructure |
| `/home/mherwig/dev/ocx-sh/ocx/crates/ocx_schema/tests/golden/cli.json` and `crates/ocx_cli/src/command.rs:500`, `command/self_group/update.rs`, `command/update.rs` | ocx golden CLI contract and source (primary, measured) | HEAD fae8ca750, 2026-12-09 | the numbers (77 leaves, 16 reused names, `--check` contracts) |
| `/home/mherwig/dev/ocx-sh/ocx/.claude/artifacts/adr_cli_plugin_pattern.md` | ocx ADR for the external-subcommand pattern with survey of cargo, git, kubectl, helm, gh, pixi (primary, measured) | 2026-05-28, status Proposed | states "built-ins always shadow plugins; no surveyed tool inverts this" |
| `/home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/{ocx,grim}-argument-surface.md`, `scripts-and-secondary-clis.md` | fleet audits (measured) | 2026-12-11 | the grim, ocx-mirror, indexer and indexbot counts used above |
