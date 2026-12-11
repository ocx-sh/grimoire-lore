---
title: "grim argument surface: measured audit (CLI argument design, clijson program)"
agent: sonnet worker, clijson-audit / grim-argument-surface
model: claude-sonnet-5-5 (sonnet)
date: 2026-12-11
scope: >-
  Complete argument surface of the grim CLI as installed in grimoire-lore (grim 0.16.0 binary), with a delta
  against a 0.17.1-dev binary built from /home/mherwig/dev/grimoire-rs/grimoire HEAD (9d4f4462, v0.17.1-22-g9d4f4462),
  the clap definitions in that checkout (src/**, there is no crates/ clap code: crates/ holds only grim-hook and
  grimoire-hook-core), and a vocabulary comparison against ocx 0.6.8. Argument grammar only; JSON output specs are not measured here.
method: >-
  All numbers are re-runnable. Binary A = /home/mherwig/dev/ocx-sh/grimoire-lore/.ocx/toolchain/links/default/cli/content/bin/grim
  (0.16.0). Binary B = /home/mherwig/dev/grimoire-rs/grimoire/target/release/grim (self-reports 0.17.1, built from the tree after the
  0.17.1 tag). ocx = `ocx` on PATH (0.6.8, `ocx version`). Tree walk: a shell function ran `<bin> <path> --help` and recursed on every
  entry under `Commands:` except `help` (walk.sh, run from /tmp, saved to a scratchpad). Flags were parsed from the `Options:` and
  `Arguments:` sections of each saved help text by a small Python script (regex on `  -x, --long <VAL>` lines, `[default: ..]`
  and `[possible values: ..]` markers). Source cross-checks used `rtk proxy grep -rn <pattern> src --include='*.rs'` in the grimoire
  checkout (pattern per claim is inlined below). Nothing was executed except `--help`, `--version` and `version`. Nothing outside this file was written.
---

# grim argument surface: measured audit

Verdict first. The hypothesis "the fleet's arguments are inconsistent" is **partly contradicted for grammar mechanics and
supported for vocabulary**. grim's mechanics are very uniform (10 global flags identical on 44 of 44 nodes, 0 naming-charset
violations, 0 short-letter collisions, 0 value-name casing drift, 0 clap `env =` attributes). The inconsistencies are
semantic: the same flag name meaning different things (5 strict cases), one concept spelled many ways (6 spellings for "the
manifest path"), kind passed as positional in 3 commands and as flag in 6, three negation styles, env vars that do not follow flag names,
and four different deprecation mechanisms. Across tools (ocx vs grim) the drift is larger than within grim: same `--config`
name with opposite meaning, `-g` meaning two things, `--locked` versus `--frozen`.

## 0. Which grim, and which source is authoritative

| Source | Version | Evidence |
|---|---|---|
| Installed binary A (what the lore toolchain runs) | 0.16.0 | `grim --version` -> `grim 0.16.0` |
| Dev binary B (target/release) | self-reports 0.17.1, contains post-tag commits | `target/release/grim --version` -> `grim 0.17.1`; `git describe --tags` -> `v0.17.1-22-g9d4f4462`; Cargo.toml:12 `version = "0.17.1"` |
| Source + docs (HEAD) | 0.17.1-dev | docs/src/content/docs/commands.md:2531 "Through 0.17.1 these were `grim hook allow` and `grim hook revoke`" |

Diff between A and B (walk of both trees, `diff tree.txt tree2.txt`): exactly one structural change. A has `hook allow` and
`hook revoke` (hook is shown with `[alias: consent]`); B has a new top-level `consent` with `allow` and `revoke`, and `hook` only has `list`. Flag sets are
otherwise identical (set difference of (command, long) pairs shows only the moved commands' own rows). 
**Authoritative in practice:** the binary for what agents actually run (0.16.0 is two minors behind 0.17.1); the source for what ships next; docs agree with
source (commands.md `## grim consent` at line 2489, `## grim hook` at 2471). Where numbers below differ by version I give the 0.16.0 figure and flag the delta.
The checked-in `grim` shipped to the lore toolchain therefore teaches `grim hook allow`, while docs teach `grim consent allow`: a live docs-versus-binary disagreement an agent will hit.

## 1. Command tree (0.16.0)

Command: `bash walk.sh $G` (recursive `--help`), 44 nodes including the root.

- Nodes: **44** = 1 root + 43 commands. Group nodes (have subcommands, no action of their own): **5** (root, `config`, `config registry`, `export`, `hook`). Leaf commands: **39**.
- Top-level commands: **26**. Verb-like **17** (init, lock, install, update, build, release, publish, add, remove, uninstall, search, rate, fetch, describe, export, login, logout); noun-like **9** (config, context, status, why, schema, completions, tui, mcp, hook).
- Depth: max 3 (`config registry add`). Depth-2 commands: 10. Depth-3: 7.
- 0.17.1-dev: nodes 45 (+`consent`, `consent allow`, `consent revoke`, -`hook allow`, -`hook revoke` = 44 -2 +3 = 45), top-level 27.

```
grim [global flags]
|- config {get set unset list registry{add set rm use show list fields}}
|- context  init  lock  install  update  status
|- build  release  publish  add  remove  uninstall
|- search  rate  fetch  describe  why
|- export {plugin marketplace}
|- schema  completions  tui  mcp
|- hook {list allow revoke}          # 0.17.1-dev: hook {list}; consent {allow revoke}
|- login  logout
```

Tree source for the count: `rtk proxy grep -n 'enum Command' -A50 src/main.rs` (src/main.rs:95-147).

## 2. Counts

Command (flag rows): Python parse of all 44 saved help files -> 569 flag rows, 31 positional rows (0.16.0; 579 rows in 0.17.1-dev).

| Measure | Count | Note |
|---|---|---|
| Global flag definitions (options.rs:61-108) | 9 + `--help`/`-h` | `--format --color --progress --offline --locked --log-level --config -g/--global --registry`; root also `-V/--version` |
| Flag rows printed across all `--help` | 569 | 440 of them (77%) are the 10 global flags repeated on each of 44 nodes |
| Local flag definitions (non-global) | 128 | 68 unique long names |
| Local booleans / value-taking | 36 / 33 unique names (63 / 65 definitions) | `--description` is both (bool on fetch, string on export plugin) |
| Short flags in use | 7 distinct: `-g -h -V -k -n -o -u` | 11 definitions |
| Commands defining >=1 local flag | 23 of 43 | 20 have none (all pure-global, includes the 4 group nodes below root) |
| Heaviest | publish 19, release 17, export plugin 11, build 9, config registry set 9, add 8 | publish.rs/release.rs/build.rs share a flattened provenance group |
| Positionals | 31 across 26 nodes | 8 optional, 3 variadic (`[NAMES]...`, `[REFS]...`, `[QUERY]...`) |
| Env vars declared via clap `env =` | **0** | `rtk proxy grep -rn 'env *= *"' src --include='*.rs'` -> no hits |
| Hidden surfaces (source HEAD) | 7 items | see 4.12 |

## 3. Every flag

Legend: command "(all 44 nodes)" = declared once in options.rs and inherited by every node. "SHADOWS global" = a command redeclares a global
name locally with different help text (6 cases). `repeatable` is from help text plus source (`value_delimiter`, `ArgAction::Append`, `Vec<String>`).
`env` is from docs/configuration.md:1495-1506 and `rtk proxy grep -rhoE 'GRIM_[A-Z_]+' src`: **no help text mentions an env var except `--log-level` -> `GRIM_LOG`**.
Provenance group (`--git --no-git --license --repository --authors --vendor --url --documentation`) appears on build, release and publish verbatim (build.rs:70 flatten).
Command: `python3 gen.py` over `flags.json`.

| command | long | short | value name | takes value | repeatable | default | env (docs/code, not in --help) | global? |
|---|---|---|---|---|---|---|---|---|
| (all 44 nodes) | `--format` |  | `<FORMAT>` | yes | no | plain |  | yes (`global = true`) |
| (all 44 nodes) | `--color` |  | `<COLOR>` | yes | no | auto |  | yes (`global = true`) |
| (all 44 nodes) | `--progress` |  | `<PROGRESS>` | yes | no | auto |  | yes (`global = true`) |
| (all 44 nodes) | `--offline` |  |  | no | no |  | GRIM_OFFLINE | yes (`global = true`) |
| (all 44 nodes) | `--locked` |  |  | no | no |  | GRIM_LOCKED | yes (`global = true`) |
| (all 44 nodes) | `--log-level` |  | `<LOG_LEVEL>` | yes | no |  | GRIM_LOG | yes (`global = true`) |
| (all 44 nodes) | `--config` |  | `<CONFIG>` | yes | no |  | GRIM_CONFIG (different meaning) | yes (`global = true`) |
| (all 44 nodes) | `--global` | `-g` |  | no | no |  |  | yes (`global = true`) |
| (all 44 nodes) | `--registry` |  | `<REGISTRY>` | yes | yes, comma+repeat |  | GRIM_DEFAULT_REGISTRY (not equivalent) | yes (`global = true`) |
| (all 44 nodes) | `--help` | `-h` |  | no | no |  |  | help |
| (all 44 nodes) | `--version` | `-V` |  | no | no |  |  | root only |
| add | `--kind` | `-k` | `<KIND>` | yes | no |  |  | no |
| add | `--name` | `-n` | `<NAME>` | yes | no |  |  | no |
| add | `--force` |  |  | no | no |  |  | no |
| add | `--trust-workspace` |  |  | no | no |  |  | no |
| add | `--no-trust-workspace` |  |  | no | no |  |  | no |
| add | `--allow-downgrade` |  |  | no | no |  |  | no |
| add | `--install` |  |  | no | no |  |  | no |
| add | `--no-install` |  |  | no | no |  |  | no |
| build | `--kind` |  | `<KIND>` | yes | no |  |  | no |
| build | `--git` |  |  | no | no |  |  | no |
| build | `--no-git` |  |  | no | no |  |  | no |
| build | `--license` |  | `<SPDX>` | yes | no |  |  | no |
| build | `--repository` |  | `<URL>` | yes | no |  |  | no |
| build | `--authors` |  | `<WHO>` | yes | no |  |  | no |
| build | `--vendor` |  | `<NAME>` | yes | no |  |  | no |
| build | `--url` |  | `<URL>` | yes | no |  |  | no |
| build | `--documentation` |  | `<URL>` | yes | no |  |  | no |
| config list | `--all` |  |  | no | no |  |  | no |
| config registry add | `--oci` |  | `<OCI>` | yes | no |  |  | no |
| config registry add | `--index` |  | `<INDEX>` | yes | no |  |  | no |
| config registry add | `--include` |  | `<INCLUDE>` | yes | yes, never comma |  |  | no |
| config registry add | `--exclude` |  | `<EXCLUDE>` | yes | yes, never comma |  |  | no |
| config registry add | `--default` |  |  | no | no |  |  | no |
| config registry add | `--insecure` |  |  | no | no |  | GRIM_INSECURE_REGISTRIES (global, not per flag) | no |
| config registry set | `--oci` |  | `<OCI>` | yes | no |  |  | no |
| config registry set | `--index` |  | `<INDEX>` | yes | no |  |  | no |
| config registry set | `--include` |  | `<INCLUDE>` | yes | yes, never comma |  |  | no |
| config registry set | `--exclude` |  | `<EXCLUDE>` | yes | yes, never comma |  |  | no |
| config registry set | `--clear-include` |  |  | no | no |  |  | no |
| config registry set | `--clear-exclude` |  |  | no | no |  |  | no |
| config registry set | `--default` |  |  | no | no |  |  | no |
| config registry set | `--insecure` |  |  | no | no |  | GRIM_INSECURE_REGISTRIES (global, not per flag) | no |
| config registry set | `--no-insecure` |  |  | no | no |  |  | no |
| config set | `--dry-run` |  |  | no | no |  |  | no |
| export marketplace | `--marketplace` |  | `<PATH>` | yes | no | (prose: ./marketplace.toml) |  | no |
| export marketplace | `--output` | `-o` | `<DIR>` | yes | no | (prose: manifest dir) |  | no |
| export marketplace | `--force` |  |  | no | no |  |  | no |
| export plugin | `--name` |  | `<NAME>` | yes | no |  |  | no |
| export plugin | `--project` |  | `[<PATH>]` | yes | no |  |  | no |
| export plugin | `--plugin` |  | `<PLUGINS>` | yes | yes, repeat |  |  | no |
| export plugin | `--marketplace` |  | `<PATH>` | yes | no | (prose: ./marketplace.toml) |  | no |
| export plugin | `--client` |  | `<CLIENT>` | yes | yes, comma+repeat |  |  | no |
| export plugin | `--zip` |  |  | no | no |  |  | no |
| export plugin | `--output` | `-o` | `<DIR>` | yes | no | . |  | no |
| export plugin | `--version` |  | `<VERSION>` | yes | no |  |  | no |
| export plugin | `--description` |  | `<DESCRIPTION>` | yes | no |  |  | no |
| export plugin | `--logo` |  | `<PATH>` | yes | no |  |  | no |
| export plugin | `--force` |  |  | no | no |  |  | no |
| fetch | `--vendor` |  | `<VENDOR>` | yes | no |  |  | no |
| fetch | `--path` |  | `<PATH>` | yes | no |  |  | no |
| fetch | `--description` |  |  | no | no |  |  | no |
| fetch | `--digest-only` |  |  | no | no |  |  | no |
| fetch | `--out` |  | `<OUT>` | yes | no |  |  | no |
| init | `--registry` |  | `<REGISTRY>` | yes | no |  | GRIM_DEFAULT_REGISTRY (not equivalent) | SHADOWS global |
| install | `--kind` | `-k` | `<KIND>` | yes | no |  |  | no |
| install | `--force` |  |  | no | no |  |  | no |
| install | `--client` |  | `<CLIENT>` | yes | yes, comma+repeat |  |  | no |
| install | `--trust-workspace` |  |  | no | no |  |  | no |
| install | `--no-trust-workspace` |  |  | no | no |  |  | no |
| lock | `--allow-downgrade` |  |  | no | no |  |  | no |
| login | `--username` | `-u` | `<USERNAME>` | yes | no |  |  | no |
| login | `--password-stdin` |  |  | no | no |  |  | no |
| login | `--allow-insecure-store` |  |  | no | no |  |  | no |
| login | `--verify` |  |  | no | no |  |  | no |
| login | `--no-verify` |  |  | no | no |  |  | no |
| mcp | `--allow-writes` |  |  | no | no |  |  | no |
| publish | `--manifest` |  | `<PATH>` | yes | no | ./publish.toml |  | no |
| publish | `--only` |  | `<NAME>` | yes | yes, repeat |  |  | no |
| publish | `--version` |  | `<VERSION>` | yes | no |  |  | no |
| publish | `--cascade` |  |  | no | no |  |  | no |
| publish | `--no-cascade` |  |  | no | no |  |  | no |
| publish | `--dry-run` |  |  | no | no |  |  | no |
| publish | `--force` |  |  | no | no |  |  | no |
| publish | `--git` |  |  | no | no |  |  | no |
| publish | `--no-git` |  |  | no | no |  |  | no |
| publish | `--license` |  | `<SPDX>` | yes | no |  |  | no |
| publish | `--repository` |  | `<URL>` | yes | no |  |  | no |
| publish | `--authors` |  | `<WHO>` | yes | no |  |  | no |
| publish | `--vendor` |  | `<NAME>` | yes | no |  |  | no |
| publish | `--url` |  | `<URL>` | yes | no |  |  | no |
| publish | `--documentation` |  | `<URL>` | yes | no |  |  | no |
| publish | `--announce` |  |  | no | no |  | GRIM_ANNOUNCE_TOKEN | no |
| publish | `--announce-repo` |  | `<REPO_URL>` | yes | no |  |  | no |
| publish | `--push-registry` |  | `<HOST[/PREFIX]>` | yes | no |  |  | no |
| publish | `--compression` |  | `[<COMPRESSION>]` | yes | no | (none; inherits publish.toml; bare flag = gzip) |  | no |
| rate | `--up` |  |  | no | no |  |  | no |
| rate | `--remove` |  |  | no | no |  |  | no |
| rate | `--yes` |  |  | no | no |  |  | no |
| rate | `--dry-run` |  |  | no | no |  |  | no |
| rate | `--token-stdin` |  |  | no | no |  | GRIM_RATE_TOKEN | no |
| rate | `--token-host` |  | `<HOST>` | yes | no |  |  | no |
| release | `--kind` |  | `<KIND>` | yes | no |  |  | no |
| release | `--dry-run` |  |  | no | no |  |  | no |
| release | `--force` |  |  | no | no |  |  | no |
| release | `--skip-existing` |  |  | no | no |  |  | no |
| release | `--pin` |  |  | no | no |  |  | no |
| release | `--cascade` |  |  | no | no |  |  | no |
| release | `--no-cascade` |  |  | no | no |  |  | no |
| release | `--git` |  |  | no | no |  |  | no |
| release | `--no-git` |  |  | no | no |  |  | no |
| release | `--license` |  | `<SPDX>` | yes | no |  |  | no |
| release | `--repository` |  | `<URL>` | yes | no |  |  | no |
| release | `--authors` |  | `<WHO>` | yes | no |  |  | no |
| release | `--vendor` |  | `<NAME>` | yes | no |  |  | no |
| release | `--url` |  | `<URL>` | yes | no |  |  | no |
| release | `--documentation` |  | `<URL>` | yes | no |  |  | no |
| release | `--push-registry` |  | `<HOST[/PREFIX]>` | yes | no |  |  | no |
| release | `--compression` |  | `[<COMPRESSION>]` | yes | no | none; bare flag = gzip |  | no |
| remove | `--no-relock` |  |  | no | no |  |  | no |
| schema | `--kind` |  | `<KIND>` | yes | no |  |  | no |
| search | `--kind` | `-k` | `<KIND>` | yes | yes, comma+repeat |  |  | no |
| search | `--sort` |  | `<ORDER>` | yes | no |  |  | no |
| search | `--limit` |  | `<N>` | yes | no |  |  | no |
| search | `--offset` |  | `<N>` | yes | no | 0 |  | no |
| search | `--refresh` |  |  | no | no |  |  | no |
| search | `--show-deprecated` |  |  | no | no |  |  | no |
| search | `--registry` |  | `<REGISTRY>` | yes | yes, comma+repeat |  | GRIM_DEFAULT_REGISTRY (not equivalent) | SHADOWS global |
| search | `--global` | `-g` |  | no | no |  |  | SHADOWS global |
| search | `--config` |  | `<CONFIG>` | yes | no |  | GRIM_CONFIG (different meaning) | SHADOWS global |
| status | `--global` | `-g` |  | no | no |  |  | SHADOWS global |
| status | `--config` |  | `<CONFIG>` | yes | no |  | GRIM_CONFIG (different meaning) | SHADOWS global |
| status | `--check` |  |  | no | no |  |  | no |
| tui | `--refresh` |  |  | no | no |  |  | no |
| tui | `--show-deprecated` |  |  | no | no |  |  | no |
| tui | `--sort` |  | `<ORDER>` | yes | no |  |  | no |
| tui | `--theme` |  | `<NAME>` | yes | no |  |  | no |
| uninstall | `--force` |  |  | no | no |  |  | no |
| uninstall | `--no-relock` |  |  | no | no |  |  | no |
| update | `--force` |  |  | no | no |  |  | no |
| update | `--client` |  | `<CLIENT>` | yes | yes, comma+repeat |  |  | no |
| update | `--marketplace` |  | `<PATH>` | yes | no |  |  | no |
| update | `--trust-workspace` |  |  | no | no |  |  | no |
| update | `--no-trust-workspace` |  |  | no | no |  |  | no |
| update | `--allow-downgrade` |  |  | no | no |  |  | no |

### 3.1 Positionals

| command | positional | required | variadic |
|---|---|---|---|
| add | `<REFERENCE>` | yes | no |
| build | `<PATH>` | yes | no |
| completions | `<SHELL>` | yes | no |
| config get | `<KEY>` | yes | no |
| config registry add | `<ALIAS>` | yes | no |
| config registry rm | `<ALIAS>` | yes | no |
| config registry set | `<ALIAS>` | yes | no |
| config registry show | `<ALIAS>` | yes | no |
| config registry use | `<ALIAS>` | yes | no |
| config set | `<KEY>` | yes | no |
| config set | `<VALUE>` | yes | no |
| config unset | `<KEY>` | yes | no |
| describe | `<REFERENCE>` | yes | no |
| export plugin | `[REFS]...` | no | yes |
| fetch | `<REFERENCE>` | yes | no |
| hook allow | `[PATH]` | no | no |
| hook revoke | `[PATH]` | no | no |
| install | `[PATH]` | no | no |
| login | `[HOST]` | no | no |
| logout | `[HOST]` | no | no |
| rate | `<REFERENCE>` | yes | no |
| release | `<PATH>` | yes | no |
| release | `<REFERENCE>` | yes | no |
| remove | `<KIND>` | yes | no |
| remove | `<NAME>` | yes | no |
| search | `[QUERY]...` | no | yes |
| uninstall | `<KIND>` | yes | no |
| uninstall | `<NAME>` | yes | no |
| update | `[NAMES]...` | no | yes |
| why | `<KIND>` | yes | no |
| why | `<NAME>` | yes | no |

## 4. Inconsistencies

Each class lists a count, the command that produced it, and the citations.

### 4.1 Same concept, different flag names (13 classes)

| # | Concept | Spellings (count) | Evidence |
|---|---|---|---|
| 1 | Path of the manifest to act on | `--manifest <PATH>` (publish), `--marketplace <PATH>` (export marketplace, export plugin, update), `--config <CONFIG>` (global project config), `--project [<PATH>]` (export plugin), positional `<PATH>` (build, release) (6 spellings) | publish.rs:45, export.rs:58,131, update.rs:107-108, options.rs:92-94, export.rs:118-122 |
| 2 | Select a subset by name | `--only <NAME>` (publish), `--plugin <PLUGINS>` (export plugin), positional `[NAMES]...` (update), `[REFS]...` (export plugin) (4) | publish.rs:50-51, export.rs:126-127, update.rs:90, export.rs:103 |
| 3 | Which AI client | `--client <CLIENT>` (install, update, export plugin), `--vendor <VENDOR>` (fetch) (2) | install.rs:60, fetch.rs:42 |
| 4 | Output location | `-o, --output <DIR>` (export x2), `--out <OUT>` (fetch) (2) | export.rs:63,146, fetch.rs:65 |
| 5 | Secret from stdin | `--password-stdin` (login), `--token-stdin` (rate) (2) | login.rs:45, rate.rs:139 |
| 6 | Artifact kind | positional `<KIND>` (remove, uninstall, why), `-k, --kind` (add, install, search), `--kind` without short (build, release, schema) (3 forms, 9 commands) | remove.rs:49, uninstall.rs:50, why.rs:39; add.rs:92, install.rs:48, search.rs:88-89; build.rs:54, release.rs:69, schema.rs:81 |
| 7 | Registry / host | global `--registry <REGISTRY>`, `login [HOST]`, `--push-registry <HOST[/PREFIX]>`, `--token-host <HOST>`, `--oci <OCI>`, `--announce-repo <REPO_URL>` (6) | options.rs:106, login.rs:70, release.rs:131, rate.rs:144, config.rs:105, publish.rs:125. login.rs documents why it is not named `registry`: it would collide with the global flag |
| 8 | Remove an entry | verbs `remove`, `uninstall`, `config unset`, `config registry rm`, `rate --remove`, `logout`, `consent revoke` (7 spellings; only `rm` is abbreviated) | tree |
| 9 | Read one thing | `config get`, `config registry show`, `describe`, `fetch`, `context`, `why`, `status` (7) | tree |
| 10 | Version of the release | positional ref `registry/repo:version` (release), `--version <VERSION>` (publish), `--version <VERSION>` (export plugin), `-V/--version` bool (root) (3 kinds) | release.rs:62, publish.rs:62, export.rs:153 |
| 11 | Pre-flight / preview | `--dry-run` (4 commands), `--check` (status; a different thing), no equivalent on 18 mutating nodes | see 4.13 |
| 12 | Clear a list | `--clear-include`, `--clear-exclude` (config registry set), vs `--no-X` elsewhere | config.rs:171-177 |
| 13 | Kind vocabulary | install: skill,rule,agent (3); add/search/build/release/remove/why: 7 kinds; uninstall: 6 (no bundle); schema `--kind`: config,publish,lock,mcp,hook,settings (a different vocabulary under the same flag name) | install.rs:48 `value_parser`, help outputs |

### 4.2 Same flag name, different meaning (strict: 5; soft: 4)

Command: `python3` grouping of (long -> help text) over `flags.json`.

| Flag | Meanings | Evidence |
|---|---|---|
| `--force` (8 definitions) | 4 semantics: overwrite locally modified artifact (add, install, update); remove a managed MCP/settings entry even if it drifted (uninstall); move an existing exact-version tag (release, publish); adopt foreign paths / replace outputs (export marketplace, export plugin) | add.rs:103, install.rs:53, update.rs:96, uninstall.rs:63, release.rs:78, publish.rs:93, export.rs:70 |
| `--vendor` (4) | client name projection (fetch) vs distributing organization (build, release, publish); value names `<VENDOR>` vs `<NAME>` | fetch.rs:42 vs build.rs:106 |
| `--description` (2) | boolean "fetch the description companion" (fetch) vs string override (export plugin) | fetch.rs:54, export.rs:160 |
| `--version` (3 kinds) | root boolean -V; value on publish; value on export plugin | see 4.1 #10 |
| `--registry` (4 definitions) | global: Vec, comma+repeat override; `init`: single Option<String> that *seeds* config (different action); `search`, `status`: redeclared locally | init.rs:43-46 vs options.rs:106 vs search.rs:133 |
| soft: `--config` | global = project config file; `GRIM_CONFIG` env = list of telemetry TOML files | options.rs:92, configuration.md:1502 |
| soft: `--remove` | `rate --remove` retracts a vote; `grim remove` undeclares | rate.rs:112 |
| soft: `--check` | status --check does a live catalog re-check | status.rs:222 |
| soft: `--path` | fetch --path = a file inside the artifact tree; every other `<PATH>` = a path on disk | fetch (help) |

### 4.3 Short-flag letters that change meaning between commands: **0**

Command: `python3` over parsed rows. Letters: `-g` (global, 1 meaning, inherited everywhere), `-k` (kind, 3 commands), `-n` (name, add only), `-o` (output, export x2), `-u` (username, login), `-V` (root only), `-h` (help). No letter has two meanings. The inconsistency is **availability**: `-k` exists on 3 of 6 `--kind` uses; `-n` on 1 of 2 `--name`; `-o` on 2 of 3 output flags (fetch `--out` has none). 7 distinct letters over 128+11 definitions: the fleet is conservative.

### 4.4 Positional-order differences between siblings

- remove, uninstall, why: `<KIND> <NAME>` (3 of 3 identical). Consistent.
- add `<REFERENCE>` (kind is `--kind`) vs remove `<KIND> <NAME>`: the add/remove pair is asymmetric (add takes a reference plus optional flag; its inverse takes a mandatory kind positional plus a binding name). 1 asymmetric pair.
- release `<PATH> <REFERENCE>` is the only command with reference second; add/describe/fetch/rate take `<REFERENCE>` first (4 vs 1).
- config set `<KEY> <VALUE>`; registry subcommands `<ALIAS>` first then flags. consistent (6 of 6 take `<ALIAS>` only as positional).
- `[PATH]` optional positional: install (dev-install source), hook allow/revoke (workspace dir), vs `<PATH>` required on build/release (artifact source). Same name, 2 meanings (source artifact vs workspace root).
- Count of positional-order inconsistencies: **3** (add/remove, release, [PATH]).

### 4.5 Booleans with and without negation

Command: `python3` over unique local boolean names -> 36 unique booleans.

- Positive/negative pairs: **6** (`--cascade/--no-cascade`, `--git/--no-git`, `--verify/--no-verify`, `--install/--no-install`, `--trust-workspace/--no-trust-workspace`, `--insecure/--no-insecure`). The last exists on `config registry set` only; `config registry add` has `--insecure` without a negation (config.rs:134-181).
- Orphan negation: `--no-relock` (remove, uninstall) has no positive spelling.
- Three negation styles for "turn it off / empty it": `--no-X` (6), `--clear-X` (2: `--clear-include/--clear-exclude`), `--remove` (1, rate). 
- `--default` exists on `config registry add/set` but cannot be negated (documented in help: "this flag cannot unset one").
- Booleans that default on: `--install`, `--verify`; the help states "(the default)". The two-flag pair is clap `overrides_with` in both directions (options.rs:119-123), "last wins".
- 24 unique booleans have no negation partner (36 minus the 12 members of the 6 pairs; this includes the orphan `--no-relock`).

### 4.6 List-valued flags: separators and repeat rules

| Flag | Repeatable | Comma split | Mechanism |
|---|---|---|---|
| `--registry` (global, search, status) | yes | yes | `value_delimiter=','` + `Append` (options.rs:106, search.rs:133) |
| `--client` (install, update, export plugin) | yes | yes | help says comma-separated, repeatable; field is a plain `Vec<String>` with no clap delimiter (install.rs:60-61); where the comma split happens was not traced |
| `search --kind` | yes | yes | `value_delimiter=','` (search.rs:88) |
| `--include`, `--exclude` (registry add/set) | yes | **no, deliberately** | globs contain commas (config.rs:113-130) |
| `--only` (publish), `--plugin` (export plugin) | yes | no | plain `Vec<String>` |
| `[NAMES]...`, `[REFS]...`, `[QUERY]...` | variadic positionals | n/a | |

Count: 3 distinct list conventions (comma+repeat: 4 flag groups; repeat-only: 2; deliberate no-comma: 2). The rule "comma yes/no" is stated in prose for every flag and is the only way to know. Singular flag names for list values: 7 (`--client --kind --registry --include --exclude --only --plugin`).

### 4.7 Optional-value flags: **3**

`--project [<PATH>]` (export.rs:118-122, `num_args=0..=1`), `--compression [<COMPRESSION>]` on release (release.rs:137) and publish (publish.rs:142, `default_missing_value = "gzip"`). Bare flag means gzip on both; the no-flag default differs: release `none`, publish "inherit publish.toml" (publish.rs:138-141). Parse ambiguity with trailing positionals was not tested.

### 4.8 Verb/noun order and naming drift

- Noun-first groups: `config get/set`, `config registry add`, `hook list`, `consent allow` (4 groups).
- Verb-first group: `export plugin`, `export marketplace` (1 group), the only group where the first token is a verb and the second a noun.
- `config` nests a `registry` group inside (3-level) while `login`/`logout` act on registries at the top level: registries are managed in 3 places (config registry, login/logout, global --registry).
- Subcommand name vocabulary: `rm` (1, config registry rm) is the only abbreviation; every other removal verb is spelled out.
- Both `list` verbs: `config list`, `config registry list`, `hook list` (3 consistent). `config registry fields` is a noun used as a verb (1).
- `grim hook [alias: consent]` in 0.16.0: an alias that became a separate command in 0.17.1-dev: **1 alias that changed class**.

### 4.9 Plural/singular drift

- Command names: 25 of 26 top-level singular; `completions` is plural (ocx uses `shell completion`, singular).
- `config registry` (singular) writes `[[registries]]` (plural TOML table, toml table name vs command name).
- Flags: `--authors` is the only plural flag name but takes one string (`<WHO>`); 7 list-valued flags are singular.
- Value names: `--plugin <PLUGINS>` (singular flag, plural value), `[NAMES]...`, `[REFS]...` (plural, abbreviates `<REFERENCE>`), `[QUERY]...` (singular for multi). `<REFS>` vs `<REFERENCE>` : 1 abbreviation drift.
- Total: **6** plural/singular inconsistencies.

### 4.10 Value-name casing and naming drift

- Casing: **0** violations. All 25 distinct value names are UPPER_SNAKE in angle brackets; all 68 long flags match `--[a-z]+(-[a-z]+)*`. (ocx: same, 0.)
- Auto-derived vs explicit: ~25 of 65 value-taking definitions set `value_name` explicitly (`rtk proxy grep -rn 'value_name' src/command`), the rest derive from the Rust field, so the displayed name is a side effect of the field name (`<OCI>`, `<INDEX>`, `<OUT>`, `<INCLUDE>`).
- Semantic drift in value names: path-like values appear as `<PATH>` (7, incl. `[<PATH>]`), `<DIR>` (2), `<OUT>` (1), `<CONFIG>` (1): 4 names for 11 path-ish values. URL-like: `<URL>` (9), `<OCI>`, `<INDEX>`, `<REPO_URL>`, `<HOST>`, `<HOST[/PREFIX]>` (2). `<NAME>` (7) means binding name, plugin name, publish entry, organisation (x3), theme: 5 meanings.
- `--color <COLOR>` (grim) vs `--color <WHEN>` (ocx).

### 4.11 Env var naming drift

Command: `rtk proxy grep -rhoE '\bGRIM_[A-Z][A-Z_]+' src --include='*.rs' | sort | uniq -c`; docs: configuration.md:1495-1506.

- `env =` attributes in clap: **0**. Env fallbacks are hand-coded, so `grim --help` never mentions them (except one prose mention on `--log-level`).
- Flag-to-env mapping: `--offline`->`GRIM_OFFLINE`, `--locked`->`GRIM_LOCKED` (match). `--log-level`->`GRIM_LOG` (stem differs). `--config`->`GRIM_CONFIG` (same stem, **different meaning**: telemetry TOML list, `:`-joined). `--registry`->`GRIM_DEFAULT_REGISTRY` (docs say the two do not mean the same, configuration.md:324). `--format --color --progress -g`: no env (color follows `NO_COLOR`/`CLICOLOR` instead).
- Token vars: `GRIM_RATE_TOKEN` (src; commands.md:2986), `GRIM_ANNOUNCE_TOKEN`, and `GRIM_RATINGS_TOKEN` (ratings.md:232, self-hosted-gitlab.md:98; zero hits in src for the latter, so it is a different component's variable but one letter apart from `GRIM_RATE_TOKEN`). `GRIM_RATING_HOST` was removed (changelog.md:980).
- Removed/forbidden env vars still mentioned in code: `GRIM_ALLOW_HOOKS`, `GRIM_TRUST_HOOKS`, `GRIM_TRUST_WORKSPACE` (options.rs:148-151 explains: env-form consent is deliberately absent, CWE-426).
- Scale: 26 distinct `GRIM_*` identifiers in src (incl. internal and test ones); 12 are in the configuration.md table. Flag-to-env families: same stem (2: offline, locked), different stem (1: log), same stem different meaning (1: config), related but not equivalent (1: registry).

### 4.12 Hidden and deprecated surface and how deprecation is signalled

Command: `rtk proxy grep -rn 'hide *= *true\|visible_alias\|alias *=' src/command src/cli --include='*.rs'`.

| Item | Mechanism | Citation |
|---|---|---|
| `publish --tag` (replaced by `--version`) | hidden flag, accepted, fails with a migration error | publish.rs:64-70 |
| `config registry add --url` (-> `--oci`) | hidden alias, still works silently, "pre-0.7.0" | config.rs:105 |
| `hook allow`, `hook revoke`, `hook deny`, `consent list` (0.17.1-dev) | hidden subcommands, accept and ignore args, exit 64 naming the new command, "delete with 1.0.0" | hook.rs:48-53, consent.rs:40-51, commands.md:2531-2535 |
| `--trust-hooks`, `--no-trust-hooks` | **visible** alias, works silently | options.rs:164,173 |
| `consent revoke` alias `deny` | hidden alias, works | consent.rs:40 |
| `GRIM_ALLOW_HOOKS` | removed env var (not a hidden item) | options.rs:148-151 |

Counts: 7 hidden items (`--tag`, `--url`, `hook allow`, `hook revoke`, `hook deny`, `consent list`, `consent deny`), 4 distinct deprecation mechanisms (hidden-erroring flag, hidden-working alias, visible-working alias, hidden-erroring command). **None of the 7 hidden items prints a warning and proceeds**; removed spellings fail with exit 64 and name the replacement. That is a coherent policy but it is **undocumented as a rule** and is mixed with silently working aliases.

### 4.13 Safety flags: coverage

Mutating nodes (init, lock, install, update, add, remove, uninstall, config set/unset, config registry add/set/rm/use, release, publish, export plugin, export marketplace, login, logout, rate, hook allow, hook revoke = 22). `--dry-run` on **4** (config set, release, publish, rate): 18%. `--force` on 8. `--yes` on **1** (rate). So the ux-cli rule "destructive commands need --dry-run/--force/typed confirmation" is met by 0 of the 4 remove-like commands (`remove`, `uninstall`, `config unset`, `config registry rm`): none has `--dry-run` or `--yes`. (uninstall has `--force`, meaning something else.) Source: help texts above.

### 4.14 Shadowed global flags and help noise

- 3 commands redeclare globals: `init --registry`, `search --registry/--global/--config`, `status --registry/--global/--config` (6 text-changed shadows; status `--registry` repeats global text). docs/commands.md:14-16 says the globals "apply to every subcommand" without noting shadows.
- 77% of all flag rows in help are repeated global flags. `--format json` and the other 9 globals are shown on `completions`, `mcp`, `tui`, and on group nodes (`config`, `export`, `hook`) where they have no effect (not executed; from help listing).
- Global flags position: global=true, so before or after the subcommand both parse (options.rs:63-106).
- `--log-level` takes a free `String` (options.rs:90), the three sibling presentation flags are enums with possible-values listing: 1 of 4 presentation flags loses `[possible values]`.

## 5. Cross-tool drift: grim vs ocx 0.6.8

Commands: `ocx --help` and recursive walk (walko.sh) -> 75 nodes, 54 positionals, 413 flag rows, 325 local flag definitions (130 unique names, 156 boolean/169 value). ocx declares its 14 global flags at the root only; subcommand help shows local flags only (no root flag is repeated on any subcommand). grim repeats globals on every node.

| Concept | grim | ocx | Drift |
|---|---|---|---|
| Explicit config file | `--config <CONFIG>` = **project** config file | `-c, --config <FILE>` = **ocx tool** config; project file is `--project <PATH>` | same name, opposite scope (ocx `--project` is grim `--config`) |
| `-g` | `-g, --global` everywhere | `-g` = `--global` before the subcommand, `--group` after it | same letter, 2 meanings in ocx (documented in `ocx --help`) vs 1 in grim |
| Lock strictness | `--locked` (global; Cargo semantic) | `--frozen` (global), `lock --check`, `update --check`; no `--locked` (`ocx --locked` -> unexpected argument) | different word; help says "Unlike ... Cargo's --frozen" |
| Offline | `--offline`, `GRIM_OFFLINE` | `--offline`, `OCX_OFFLINE`, plus `--remote`, `--frozen` | same name |
| Output format | `--format <FORMAT>` plain\|json | `--format <FORMAT>` plain\|json plus `--json` shorthand, `-q/--quiet` | grim lacks `--json`/`--quiet`; the progress concept is `--progress auto\|json\|none` vs `--quiet` |
| Color | `--color <COLOR>` | `--color <WHEN>` | value name |
| Log level | `--log-level` (free string), no short, `GRIM_LOG` | `-l, --log-level` enum, `OCX_LOG_LEVEL` | short, env stem, enum |
| Version | `-V, --version` flag; no `version` command | `ocx version` command; `ocx -V` and `--version` -> error | opposite idioms |
| Env documented in help | 1 of 569 rows | 59 of 338 non-help rows mention an `OCX_*` env var (`Can also be set via ...`) | ocx documents env in the flag help |
| Registry | global `--registry` multi-valued | `--registry <HOST/PATH>` on 2 patch commands only; `--index <PATH>` global = a local directory | `--index` is a URL/git locator in grim (`config registry add --index`) and a directory in ocx |
| Dry run | `--dry-run` on 4 nodes | 8 nodes | similar word |
| `--force` | 8 nodes, 4 meanings | 6 nodes (+ `-f` on package create) | same pattern in both |
| Verify | `--verify/--no-verify` (login) | `--verify/--no-verify` on 4 nodes | same pair |
| Cascade | `--cascade/--no-cascade` (release, publish) | `--cascade` on 3 (no negation) | grim has the negation |
| Output path | `-o, --output <DIR>`, `--out <OUT>` | `-o, --output` with 4 value names (`<PATH>`, `<OUTPUT>`, `<DIRECTORY>`) | value name drift in both |
| `--check` | status --check = live catalog re-check | read-only verify mode on 5 nodes | different semantics |
| Subcommand `config` | read/write settings | managed-config tier | same noun, different object |
| `remove` | no `rm` alias at top level | `remove [alias: rm]` | |
| `update` / `upgrade` | `update` only | `update` (re-resolve) + `upgrade` (move tags) | grim `update` is ocx `update` |
| Consent verbs | `consent allow|revoke` (`deny` hidden alias) | `shell allow|revoke` | same vocabulary (shared direnv model): consistent |
| Completions | `grim completions <SHELL>` (plural, positional) | `ocx shell completion` (singular, subcommand) | |
| Inspect | `describe`, `context`, `why`, `status` | `inspect`, `about`, `status`, `package inspect` | `describe` vs `inspect` |
| Short flags | 7 distinct | 16 distinct (`-c -g -r -q -l -h` at root, `-p -i -u -o -f -m -j -s -d -v` local) | ocx has 2.3x the letters |
| Value-name casing, flag charset | UPPER, kebab: 0 violations | UPPER, kebab: 0 violations | consistent |

Cross-tool drift count (rows above with a real disagreement): 17 of 24; the 7 consistent or informational rows are offline, dry-run, force pattern, verify, consent verbs, charset and short-letter count. The three that would bite an agent copying flags between tools: `--config` meaning, `-g` meaning, `--locked`/`--frozen`.

## 6. Where the hypothesis fails

- Within grim: argument grammar is already mechanically consistent (counts in section 2). A lint for casing/charset/short collisions would have **zero findings** today; it can only guard against regression.
- Rules that would produce findings today are the semantic ones: strict same-name conflicts (5), 13 concept classes, 3 negation styles, 4 deprecation mechanisms, 18% dry-run coverage, 0 env in help.
- Docs versus code: docs match source on every checked point (consent, aliases, hidden flags). The binary on the toolchain path disagrees with docs on one point (`hook allow` vs `consent allow`).
- I did not measure the indexer, grim-gui, vscode or Python argparse tools; this file is grim only. ocx coverage is vocabulary-level, not exhaustive.

## Top smells (ranked, with counts)

1. Same flag name, different meaning: `--force` x4 meanings over 8 definitions, `--vendor` x2, `--description` x2 (bool vs string), `--version` x3, `--registry` on `init` (5 strict cases).
2. Cross-tool collisions: `--config` (grim project file vs ocx tool config), `-g` (global vs group in ocx), `--locked` vs `--frozen` (3 high-impact; 17 of 24 compared concepts drift).
3. Manifest path spelled 6 ways (`--manifest`, `--marketplace`, `--config`, `--project`, positional `<PATH>`, `--path`-style) and subset-select spelled 4 ways.
4. Artifact kind: 3 forms (positional x3, `-k` x3, `--kind` without short x3) and 4 vocabularies (3, 6, 7 kinds, plus schema's format list).
5. Env vars not in `--help` (1 of 569 rows), 0 clap `env =`, stems that do not follow flags (`GRIM_LOG`, `GRIM_CONFIG` meaning differs, `GRIM_DEFAULT_REGISTRY`).
6. Safety flags: `--dry-run` on 4 of 22 mutating nodes (18%), `--yes` on 1, none on the 4 remove-like commands.
7. Four deprecation mechanisms, 7 hidden items, rule not written down; one binary/docs gap (`hook allow` vs `consent allow`).
8. Negation styles: `--no-X` (6 pairs), `--clear-X` (2), `--remove`, orphan `--no-relock`; `config registry add --insecure` has no negation while `set` has.
9. Help noise: 77% of flag rows are repeated globals; 3 commands shadow globals (6 shadows).
10. List-value conventions: 3 variants (comma+repeat, repeat-only, deliberate no-comma), 7 list flags with singular names.
11. Optional-value flags: 3 (`--project`, `--compression` x2) with different no-flag defaults.
12. Value-name drift: `<NAME>` x5 meanings, path-like values under 4 names, `<REFS>` vs `<REFERENCE>`.

## Patterns worth encoding (what the fleet already does well)

1. One flattened `GlobalOptions` struct, `global = true`, identical on 44 of 44 nodes, parsable before or after the subcommand (options.rs:56-108).
2. Shared flattened groups give byte-identical help for repeated concepts: provenance group on build/release/publish (8 flags x 3), `--allow-downgrade` on lock/update/add (3), `--trust-workspace` pair on add/install/update (3).
3. Presentation enums are real enums with `[possible values]` and `[default: ..]` (`--format`, `--color`, `--progress`, `--kind`, `--sort`, `--theme`).
4. Naming charset: 68 of 68 long flags `--[a-z]+(-[a-z]+)*`; 0 short-letter collisions; 7 shorts; UPPER value names.
5. Paired boolean flags use clap `overrides_with` in both directions, "last wins" (options.rs:114-177): a stated rule.
6. Prose rules for lists are written per flag, including the surprising one (include/exclude never comma-separated because globs contain commas).
7. Tri-state flags are explicit (`--trust-workspace` pair, "neither typed" is a third answer, options.rs:139-192).
8. Removal of spellings is a guided usage error (exit 64, names the new command), never a silent behavior change; scheduled "delete with 1.0.0".
9. Env-var consent is deliberately absent for security (CWE-426, options.rs:148-151); the rule is recorded next to the code.
10. Secrets never go on argv: `--password-stdin`, `--token-stdin` ("There is no `--token VALUE` flag") (login.rs:45, rate.rs:139).
11. Verb vocabulary shared with ocx where they overlap: add, remove, update, lock, init, login, logout, status, allow/revoke.
12. A usage error maps to exit 64 and help/version to 0 in main (main.rs:170-175), for all 44 nodes alike.
