---
title: "Flag, env, config and JSON seam: layer order, one resolver, provenance, list merge, path base, hermetic runs"
topic: "How a flag, its environment variable, its config-file key and the JSON a command reads or writes name and override one another, so an agent can derive one spelling from another and know which value won"
agent: research-worker (clijson program)
model: sonnet (claude-sonnet-5-5)
date_researched: 2026-12-11
sources_count: 19
scope: |
  Covers: layer order, the one-resolver rule, provenance command contract (incl. secret redaction), list-merge rule, relative-path base, hermetic switch names, help text for default and source, "change directory" versus "locate project". Language-neutral restatement of rust-quality-reference CLI-15, GO-CLI-15, SW-CLI-17.
  Measured on this machine (2026-12-11): ocx 0.7.0 dev build (/home/mherwig/dev/ocx-sh/ocx/target/debug/ocx; the installed ocx 0.6.8 has no `config why`), grim 0.16.0, git 2.43.0. Sandboxed HOME / OCX_HOME / GRIM_HOME under the scratchpad.
  Not covered: unknown config keys (JDOC-EVO), JSON field naming, TUI. "IC-20 literal defaults" was not located in the ocx checkout (grep of crates/ and website/ found no IC-20 token), so it is not measured here.
---

# Flag, env, config and JSON seam

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Precedence statements in the field](#1-precedence-statements-in-the-field)
   2. [Measured: ocx layer model](#2-measured-ocx-layer-model)
   3. [Measured: grim layer model](#3-measured-grim-layer-model)
   4. [Fleet divergences](#4-fleet-divergences)
   5. [The one-resolver rule, language-neutral](#5-the-one-resolver-rule-language-neutral)
   6. [Provenance command contract](#6-provenance-command-contract)
   7. [List merge](#7-list-merge)
   8. [Relative-path base](#8-relative-path-base)
   9. [Hermetic switches](#9-hermetic-switches)
   10. [Help shows default and source](#10-help-shows-default-and-source)
   11. [Change directory versus locate project](#11-change-directory-versus-locate-project)
   12. [Flag, env and key spelling derivation](#12-flag-env-and-key-spelling-derivation)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Fixed order, highest first: flag, env var, explicit file (`--config` / `TOOL_CONFIG`), project file, user file, system file, built-in default. Every surveyed tool with a stated order agrees on flag > env > files ([npm](https://docs.npmjs.com/cli/v11/using-npm/config), [pip](https://pip.pypa.io/en/stable/topics/configuration/), [uv](https://docs.astral.sh/uv/concepts/configuration-files/), [usage spec](https://usage.jdx.dev/spec/resolution), [clig.dev](https://clig.dev/#configuration)).
- Resolve each setting in exactly one function that returns `(value, source)`. The flag type is `Option<T>` with no declared default; the default is applied once, inside the resolver, as the lowest layer.
- The default is a layer, not a fallback: `ocx config why` lists `compiled-in default` as the source of `registries.ocx.sh.index` (measured). Provenance must be able to say "default".
- Every flag that has an env twin or config key says so in its own `--help` entry, in one fixed phrase. grim has no env named in `--help` for most flags (0 `env=` in clap); ocx names them in prose.
- Env name derives mechanically from the flag: `--blob-dir` to `TOOL_BLOB_DIR`. Do not reuse one spelling for a different thing: grim `--config` is the project file while `GRIM_CONFIG` is a list of telemetry TOML files (measured, docs).
- An invalid env or file value fails loud and never falls through to a lower layer. ocx: `OCX_OFFLINE=banana` errors; grim: `GRIM_OFFLINE=banana` is silently `false` (both measured).
- Provide a provenance command (`tool config why [KEY]`, or `config list --show-origin`) that covers the flag and env layers too. ocx `config why` ignored `OCX_BLOB_DIR` and `--blob-dir` (measured); grim `config list` printed no rows at all with a global default set (measured).
- Provenance output names, per key: effective value, source layer from a closed slug set, source path, and the shadowed values. Secrets print as `<redacted>`; URL userinfo too. ocx redacted a header but printed `https://user:pw123@...` (measured); git prints a credential-bearing `insteadOf` URL verbatim (measured).
- A list setting declares its merge mode: `replace` (default) or `append`, same mode in flag, env and file. Cargo and uv concatenate across files ([cargo](https://doc.rust-lang.org/cargo/reference/config.html), [uv](https://docs.astral.sh/uv/concepts/configuration-files/)); ocx `blobs.dirs` replaces whole (measured). Pick per setting, say it in help, test it.
- Env list syntax is the platform `PATH` separator; flag list syntax is the repeated flag; the two are the same list. Do not invent comma lists unless the flag documents them (grim `--registry a,b`).
- Relative paths: from a file, relative to the directory of the file that declares them; from env or flag, relative to the cwd. Emit absolute paths in JSON. grim `context --config proj/grimoire.toml` echoed `"config_path": "proj/grimoire.toml"` (measured).
- Hermetic run = `--no-config` plus `TOOL_NO_CONFIG=1`, and `--no-project` plus `TOOL_NO_PROJECT=1`. Explicit files still load under no-config (ocx, uv `--config-file`); that is the point. ocx has the env but no flag twin; grim has neither (measured).
- A boolean flag with an env twin needs a negation (`--no-offline`) or the env can never be overridden down. ocx and grim both reject `--offline=false` (measured).
- Keep three things apart: `-C/--directory` changes the cwd (all relative paths follow), `--project` only locates the project (other relative paths stay cwd-based), `--config` names a config file ([uv](https://docs.astral.sh/uv/reference/cli/), [git](https://git-scm.com/docs/git)). ocx has `--project`, no `-C`; grim has no project locator at all, only `--config` (measured).
- XDG: ignore a relative `XDG_CONFIG_HOME`; an empty value counts as unset ([XDG 0.8](http://specifications.freedesktop.org/basedir/latest/)).
- Empty env value: pick one meaning and state it. Recommended: empty equals unset (ocx, SW-CLI-17); the usage spec says the opposite ("an empty value is a value").
- Gate: a subset test over all layers (2^N cases) is the one check that catches a mis-ordered resolver (SW-CLI-17: naive `flag ?? env ?? file` failed 31 of 32).

## Findings

### 1. Precedence statements in the field

| Tool | Stated order (high to low) | Source |
|---|---|---|
| clig.dev | flags, shell env, project config (`.env`), user config, system config | [clig.dev](https://clig.dev/#configuration) |
| cargo | `--config KEY=VALUE`, env (`CARGO_FOO_BAR`), config files (deepest dir first, `$CARGO_HOME` last) | [cargo config](https://doc.rust-lang.org/cargo/reference/config.html) |
| uv | CLI, env, project `uv.toml`/`pyproject.toml`, user, system | [uv](https://docs.astral.sh/uv/concepts/configuration-files/) |
| git | `-c`, `GIT_CONFIG_COUNT/KEY_n/VALUE_n`, worktree, local, global, system (file order, last wins) | [git-config](https://git-scm.com/docs/git-config), [git](https://git-scm.com/docs/git) |
| npm | flags, `npm_config_*` env, `.npmrc` (project, user, global, builtin), defaults | [npm config](https://docs.npmjs.com/cli/v11/using-npm/config) |
| pip | CLI, env `PIP_*`, command section, `[global]` | [pip](https://pip.pypa.io/en/stable/topics/configuration/) |
| usage spec | command line, environment, config files nearest first, other, declared default; "the order is not negotiable" | [usage resolution](https://usage.jdx.dev/spec/resolution) |
| pydantic-settings | CLI topmost by default, init kwargs, env, dotenv, secrets dir, defaults; reorderable via `settings_customise_sources` | [pydantic-settings](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/) |

Agreement: flag > env > file > default. One real split: cargo ranks `--config <file-or-KEY=VALUE>` above env, because it is a flag; the other tools rank an explicit file with the files. The file tier order (nearest project wins) is universal.

Note the usage-spec statement "A layer that sets no value does not override lower layers" and "defaults are the bottom layer and take part in merging, rather than filling gaps afterward" ([usage resolution](https://usage.jdx.dev/spec/resolution)). That is the one-resolver rule in a spec sentence.

### 2. Measured: ocx layer model

Build: ocx 0.7.0 (`target/debug/ocx`), sandboxed `HOME`, `XDG_CONFIG_HOME`, `OCX_HOME`. Setting: `[blobs] dirs`.

File tiers, lowest first, from [ocx configuration reference](file:///home/mherwig/dev/ocx-sh/ocx/website/src/content/docs/reference/configuration.md): system, user, `$OCX_HOME/config.toml`, explicit (`OCX_CONFIG` list, then `--config`). Help text says `--config` "layers on top of the discovered system, user and `$OCX_HOME` files and of the managed tier; it does not replace them".

| Probe (cwd `proj/`) | `ocx config why blobs.dirs` result |
|---|---|
| user file `["u"]` + `$OCX_HOME` file `["h"]` | `["h"]` from `$OCX_HOME/config.toml`; JSON `shadowed: [{"value":"[\"u\"]","from":"user config.toml"}]`. Replace, not concat. |
| `OCX_CONFIG=e.toml` (`["edir"]`) | `["edir"]` from `OCX_CONFIG` |
| `--config c.toml` (abs path) | `["cdir"]` from `--config`; value shown raw, not resolved |
| `OCX_BLOB_DIR=a:b` set | `why` still prints `["h"]`: env layer absent from provenance |
| `--blob-dir f1 --blob-dir f2` | no `why` row; the flag is validated (`blob directory '...' does not exist ... (--blob-dir)`) and, per help, "any flag given replaces `OCX_BLOB_DIR` and `[blobs] dirs` whole" |
| `OCX_NO_CONFIG=1 ocx config why` | only `registries.ocx.sh.index ... compiled-in default` |
| `OCX_NO_CONFIG=1 ocx --config c.toml` | explicit file still loads (documented: "every file `--config` and `OCX_CONFIG` name still loads") |

Other measured facts:
- Invalid bool env: `OCX_OFFLINE=banana` prints `error: environment variable 'OCX_OFFLINE' has an invalid value`. Empty `OCX_OFFLINE=` is treated as unset. `--offline=false` is rejected (`unexpected value 'false' for '--offline'`); no `--no-offline` exists.
- `--config ../c/c.toml` (relative path, file holds `dirs=["cdir"]`) fails: `error: [blobs] path ../c/cdir is relative; the managed tier accepts absolute paths only`. The cause is a relative `--config` path, the message blames the "managed tier" and prints a cwd-relative join. The same file passed by absolute path loads.
- Redaction in `ocx config why`: `[telemetry.otlp.headers] authorization = "Bearer SECRET-TOKEN-XYZ"` prints `"<redacted>"`. `endpoint = "https://user:pw123@otel.example/v1"` prints verbatim, although the reference says the URL must have "no user information".
- Project: `ocx status` from `pp/sub` finds `pp/ocx.toml` by walking up. `OCX_NO_PROJECT=1` gives `error: no ocx.toml found in .../pp/sub or any parent`. `--project ../nope` errors with the joined path `.../pp/sub/../nope (check --project or OCX_PROJECT)`. Docs: `OCX_NO_PROJECT` is "Env-only: no `--no-project` flag"; `OCX_NO_CONFIG` is also env-only. No `-C`/`--cwd` flag in `ocx --help`.
- `ocx config why --format json` shape: `{schema_version, source_kind, config_layers[], deduplicated[], pins[], keys:[{key, value (TOML inline text, string), from, shadowed:[{value,from}]}], facts[], patch_sources[], dropped_policies[]}`.
- Help prose of every global flag ends "Equivalent env var: `OCX_X`" (hand-written; ocx `--help` for `--color` documents an explicit flag outranking `NO_COLOR`).

### 3. Measured: grim layer model

Build: grim 0.16.0. Setting: default registry (`--registry` > `GRIM_DEFAULT_REGISTRY` > project `[options].default_registry` / `[[registries]]` > global > built-in `ghcr.io/grimoire-rs`, per the shipped [grim-usage registries reference](file:///home/mherwig/dev/grimoire-rs/grimoire/catalog/skills/grim-usage/references/registries.md)).

| Probe | `grim --format json context` -> `default_registry` |
|---|---|
| nothing set | `ghcr.io/grimoire-rs` |
| project file `default_registry="proj.example"` | `proj.example` |
| plus `GRIM_DEFAULT_REGISTRY=env.example` | `env.example` |
| plus `--registry flag.example` | `flag.example` (flag > env > project, confirmed) |
| `--registry a.example,b.example` | `a.example` default, two registries listed; collapses the browse set |
| from `proj/sub` | project file found by walk-up; `workspace` = `proj` |
| from `other/` with `--config <abs>` | project file taken from `--config`; `workspace` = its dir |
| project lacks it, `$GRIM_HOME/grimoire.toml` sets `global.example` | `global.example` (global layer feeds project scope) |
| `grim -g` | `scope: global`, `config_path` under `$GRIM_HOME` |

Provenance:
- `context` has `offline` plus `offline_source` (`null`, `"env"`, `"flag"`; `GRIM_OFFLINE=0 --offline` gives `"flag"`). No other setting has a `_source`; `default_registry` shows only the winner.
- `grim config list` printed an empty `Key Value` table while the effective default registry came from the global file; it lists file keys, not effective values.
- Booleans: `GRIM_OFFLINE=banana` gives `offline:false`, `offline_source:null` with no diagnostic; `GRIM_OFFLINE=` is unset; `--offline=false` is rejected.
- Hermetic: `grim --help` has no `--no-config`, `--isolated` or `--hermetic`; the shipped docs name no `GRIM_NO_*` switch. The only isolation is `GRIM_HOME` (a data root) and `--config` (which selects the project file, not a hermetic override).
- Relative path base: `grim context --config proj/grimoire.toml` from the parent returned `"config_path": "proj/grimoire.toml"`, not absolute; other JSON paths in `context` are absolute.
- `GRIM_CONFIG` is not the env twin of `--config`: "`GRIM_CONFIG` lists absolute TOML files, joined with the platform path separator. Grim reads only their `[telemetry]` table" ([telemetry reference](file:///home/mherwig/dev/grimoire-rs/grimoire/catalog/skills/grim-usage/references/telemetry.md)). An unusable file warns once and does not change the exit code. `--log-level` is documented as "Wins over `GRIM_LOG`": the env name is not derived from the flag.

### 4. Fleet divergences

| Concern | ocx | grim | Mismatch |
|---|---|---|---|
| `--config` | additional file layered on top of the chain | the project file (replaces discovery) | same flag, opposite semantics; an agent copying between tools gets it wrong |
| env twin of `--config` | `OCX_CONFIG`, path list, loads before `--config` | `GRIM_CONFIG`, telemetry-only TOML list | grim twin does not mean "same as the flag" |
| list across layers | replace whole | n/a measured (`--registry` flag replaces/collapses) | cargo, uv: concatenate |
| invalid bool env | hard error | silent false | decide once |
| provenance | `config why` (file layers + default; no env/flag) | `context.offline_source` only | neither covers every layer |
| hermetic | `OCX_NO_CONFIG`, `OCX_NO_PROJECT` env-only | none | no flag twin / no switch |
| project locator | `--project <dir or file>`, `OCX_PROJECT`, walk-up, `OCX_NO_PROJECT` | walk-up, `--config` | grim cannot name the project without naming the config |
| `-C` / `--cwd` | absent | absent | fine, but then `--project` must not move relative args |

Source for the grim and ocx argument surfaces: [clijson-audit](file:///home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/config-inventory.md) row A12 ("language-specific only; no neutral rule").

### 5. The one-resolver rule, language-neutral

Existing rules (language-specific): CLI-15 "Layer config-file values in before clap parses ... `#[arg(env = ...)]` alone silently drops two tiers"; GO-CLI-15 "explicit highest-first walk over named layers"; SW-CLI-17 "Resolve configuration in one function ... participating `@Option` is optional with no default ... the resolver applies the default once and returns the winning layer ... An unparsable value in a layer throws ... and never falls through ... enumerates all subsets of the layers (2^5 = 32 cases)".

Neutral form:

```
resolve(setting, flag: Option<T>, env: Option<Raw>, files: [Layer], default: T) -> (T, Source)
  for layer in [flag, env, explicit_file, project, user, system, default]:   # fixed order
      if layer has a value:            # empty env counts as "no value"
          return (parse_or_fail(layer.value), layer.name)   # parse failure = exit 78, never next layer
```

Wrong (default declared at the parser, the flag is "always present"):

```rust
#[arg(long, default_value_t = 30)] timeout: u32,   // env and file can never win
```

Correct:

```rust
#[arg(long)] timeout: Option<u32>,                  // resolver applies 30 once
```

Why it fails in practice: with a declared default the parser reports the flag as present, so a lower layer never wins (SW-CLI-17: "A defaulted `@Option` makes the flag always present, so the environment never wins"). Parsers that bundle env (clap `env=`, cobra via viper) cover two tiers and silently drop project/user/system.

Library notes: figment 0.10.19 tags "All values extracted from a figment ... with the originating Metadata and Profile", preserved "across merges, joins, and errors" ([figment](https://docs.rs/figment/latest/figment/)), and `Figment::find_metadata(key)` returns the metadata for a key path ([Figment](https://docs.rs/figment/0.10.19/figment/struct.Figment.html)). That is per-value provenance for free; hand-rolled resolvers must build it. pydantic-settings leaves the order to `settings_customise_sources` and says env beats dotenv beats secrets dir ([pydantic-settings](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/)).

### 6. Provenance command contract

Prior art: `git config --show-origin --show-scope` annotates every value with origin (file, standard input, blob, command line) and scope (worktree, local, global, system, command) ([git-config](https://git-scm.com/docs/git-config)); measured: `global file:.../.gitconfig a`, `local file:.git/config b`, `command c` for `git -c`. `pip config debug` lists config files and values defined under each ([pip config](https://pip.pypa.io/en/stable/cli/pip_config/)). `cargo config get` exists but is behind `-Zunstable-options` on nightly, tracking issue 9301 ([cargo unstable](https://doc.rust-lang.org/cargo/reference/unstable.html)). `npm config ls -l` shows defaults but the docs do not say it shows sources ([npm config](https://docs.npmjs.com/cli/v11/using-npm/config)). ocx `config why` is the most complete measured: value, `From`, shadowed values, default layer.

Gaps found by measurement: git prints credentials verbatim (`url.https://x:SECRETTOK@h.example/.insteadof=h:` shown by `git config --list --show-origin`); ocx `why` omits flag and env; grim has none.

Contract:

```
tool config why [KEY] [--format json]      # read-only, no network, exit 0
```
Rows, one per key, always the full chain:

```json
{"schema_version":1,
 "keys":[{"key":"blobs.dirs",
          "value":["/abs/h"],               // effective, typed, paths resolved absolute
          "declared":"[\"h\"]",             // text as written, optional
          "source":{"layer":"user","path":"/home/u/.config/tool/config.toml"},
          "shadowed":[{"layer":"system","path":"/etc/tool/config.toml","value":["/abs/s"]}]}]}
```
- `layer` is a closed enum: `flag`, `env`, `explicit-file`, `project`, `user`, `system`, `managed`, `default`. `path` present for file layers; `name` (`--blob-dir`, `TOOL_BLOB_DIR`) present for flag and env.
- Flag and env layers appear when the invocation set them; `why` is run with the same global flags as the command it explains.
- Redaction: a key whose name matches `(?i)(token|secret|password|passwd|key|authorization|credential|cookie)` or whose schema marks it secret prints `"<redacted>"` in value and shadowed values; any URL value prints with userinfo and query stripped (`https://otel.example/v1`). The shadow list also redacts.
- Plain output: `KEY  VALUE  FROM` aligned, `FROM` printing the layer and path.

### 7. List merge

| Tool | List across files | Order | Flag/env vs file |
|---|---|---|---|
| cargo | arrays joined | "higher precedence items being placed later" | env and `--config` supported for "some array values" |
| uv | arrays concatenated | project-level entries first | env/CLI override |
| git | "all values of a key from all files will be used"; scalars last wins; `get` returns last, `--all` all | file order | `-c` overrides |
| pip | multi-line values appended in order; env var is space-separated string, equal to repeating the flag | | |
| usage spec | per setting `replace` (default), `union` (lowest first, `set` dedups), `deep` | | empty value is a value |
| ocx | `blobs.dirs`: later tier replaces whole; `--blob-dir` repeated replaces env and file whole; `OCX_BLOB_DIR` = PATH-separated list, max 32 (exit 78) | | |
| pydantic-settings | env list must be JSON (`NUMBERS=[1,2,3]`); `1,2,3` raises `SettingsError`; `NoDecode` to parse yourself | | |
| grim | `--registry` repeatable and comma-separated; collapses the set | | |

Sources: [cargo](https://doc.rust-lang.org/cargo/reference/config.html), [uv](https://docs.astral.sh/uv/concepts/configuration-files/), [git-config](https://git-scm.com/docs/git-config), [pip](https://pip.pypa.io/en/stable/topics/configuration/), [usage resolution](https://usage.jdx.dev/spec/resolution), [pydantic-settings](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/).

Decision for new tools: lists of search locations (blob dirs, index dirs, include paths) are `replace`; lists that accumulate policy (extra CA certs, allow-lists, include globs) are `append` with project entries ordered by the tool's documented direction. Whatever the choice, flag, env and file share it. Env spelling is the platform path-list separator (`:` Unix, `;` Windows) for path lists, because a child process that inherits the env and the flag must parse the same list; ocx rejects a flag path that contains the separator for that reason (`--blob-dir` help, exit 78).

### 8. Relative-path base

- Cargo: "For environment variables, paths are relative to the current working directory"; same for `--config KEY=VALUE`; "For config files, paths are relative to the parent directory of the directory where the config files were defined" (`.cargo/config.toml` in `/my/project/.cargo/` resolves `vendor` to `/my/project/vendor`); the `--config <path>` file also resolves two levels up "by design"; `include` paths are "relative to the configuration file that includes them" ([cargo](https://doc.rust-lang.org/cargo/reference/config.html)).
- Git: a relative `include.path` is "relative to the configuration file in which the include directive was found"; `~` is expanded for `--type=path` ([git-config](https://git-scm.com/docs/git-config)).
- ocx: "A relative path resolves against the directory of the `config.toml` that declared it" (`blobs.cache_dir`, `blobs.dirs`, `extra_ca_certs`); the managed tier accepts absolute paths only. Measured: a relative flag path `--blob-dir rel` resolved to `<cwd>/rel` in the error text.
- XDG: "All paths set in these environment variables must be absolute"; a relative path is invalid and ignored ([XDG 0.8](http://specifications.freedesktop.org/basedir/latest/)).
- uv: `--directory` "Relative paths are resolved with the given directory as the base"; `--project` leaves them cwd-based ([uv CLI](https://docs.astral.sh/uv/reference/cli/)).

Rule shape: base = the declaring file's directory for file values; cwd (after any `-C`) for flag and env values; normalise to absolute at load time, before provenance and before JSON emit. The `cargo` quirk (parent of `.cargo/`) is historical; a new tool should use the file's own directory.

Right and wrong:

```
# /repo/.tool/config.toml:   cache = "out"
cwd=/repo/sub:   resolved = /repo/.tool/out       # correct: file dir
                 resolved = /repo/sub/out         # wrong:   cwd leaks into a file value
$ tool --config proj/cfg.toml context --format json   {"config_path":"proj/cfg.toml"}   # wrong, relative in JSON
                                                      {"config_path":"/work/proj/cfg.toml"}   # correct
```

### 9. Hermetic switches

| Tool | Switch | Effect |
|---|---|---|
| uv | `--no-config` / `UV_NO_CONFIG`: avoid discovering `pyproject.toml`, `uv.toml`; `--config-file` / `UV_CONFIG_FILE` use that file in place of discovered ones | flag and env twins ([uv CLI](https://docs.astral.sh/uv/reference/cli/)) |
| git | `GIT_CONFIG_NOSYSTEM`, `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_SYSTEM`; "predictable environment for a picky script" | env only ([git](https://git-scm.com/docs/git)) |
| pip | `PIP_CONFIG_FILE=os.devnull` disables all config files | env ([pip](https://pip.pypa.io/en/stable/topics/configuration/)) |
| npm | `--userconfig`, `--globalconfig`, `npm_config_userconfig` redirect files | no named hermetic switch ([npm config](https://docs.npmjs.com/cli/v11/using-npm/config)) |
| ocx | `OCX_NO_CONFIG=1` (explicit files still load, system-tier lock survives), `OCX_NO_PROJECT=1` (explicit `--project` still loads), both forwarded to child ocx; "Env-only: no `--no-project` flag" | env only, measured |
| grim | none | measured |

Names: `--no-config` and `TOOL_NO_CONFIG`; `--no-project` and `TOOL_NO_PROJECT`; explicit selectors (`--config-file`/`--config`, `--project`) still load, giving the hermetic pattern from ocx docs `OCX_NO_PROJECT=1 ocx --project /ci/ocx.toml exec -- ...`. Forward the no-switch to child processes of the same tool (ocx does).

Boolean env twins need an escape: `OCX_OFFLINE=1 ocx --offline=false` fails; with `OFFLINE=1` exported in a shell profile an agent cannot turn it off for one call except by `env -u`. Provide `--no-offline` (clap: `ArgAction::SetTrue` plus a `--no-offline` that `overrides_with`).

### 10. Help shows default and source

- clap renders `[env: NAME=value]` and `[default: x]` automatically when `env=` and `default_value` are declared; those declarations conflict with the one-resolver rule (see 5). ocx therefore writes "Equivalent env var: `OCX_X`" and "Default `info`" in prose; grim writes a default in `[default: plain]` for enums but names only `GRIM_LOG` for one flag.
- Cargo documents the mapping rule once ("`foo.bar` to `CARGO_FOO_BAR`") and per key ([cargo](https://doc.rust-lang.org/cargo/reference/config.html)); pip documents `PIP_<UPPER_LONG_NAME>` once.
- Proposed single line per option, last paragraph of the long help: `Env: TOOL_BLOB_DIR (path list). Config: blobs.dirs. Default: none. Merge: replace.` Only declared items appear; `Merge` only for list settings.
- The default shown in help must be the resolver's literal, not a second copy. Deterministic check: the help default equals `config why KEY` with every other layer empty, `layer: default`.

### 11. Change directory versus locate project

- git: `-C <path>` runs "as if git was started in <path>"; `--git-dir` and `--work-tree` are interpreted relative to the `-C` result; `-C ""` leaves cwd unchanged ([git](https://git-scm.com/docs/git)).
- uv: `--directory` ("Change to the given directory prior to running the command"; relative paths use it as base; env `UV_WORKING_DIR`), `--project` ("Discover a project in the given directory"; other relative paths "resolved relative to the current working directory"; env `UV_PROJECT`) ([uv CLI](https://docs.astral.sh/uv/reference/cli/)).
- ocx `--project <dir|file>` (env `OCX_PROJECT`), "like Cargo `--manifest-path`"; a bad relative path is joined to the cwd in the error (measured).
- grim: `--config` is the only locator (measured), so "which config file" and "which project" are one question.

Rule: three flags, three jobs. `-C/--directory` mutates the cwd for the whole run including relative `--config` values; `--project` locates only; `--config` loads a file. A tool with a `--project` flag must also accept the directory form and file form (as ocx does) and must treat all other relative args as cwd-based.

### 12. Flag, env and key spelling derivation

Mechanical map: flag `--blob-cache-dir` -> env `TOOL_BLOB_CACHE_DIR` (upper, dashes to underscores) -> config key `blobs.cache_dir` (section dot, underscores) or `blob-cache-dir`. Cargo: "Keys are converted to uppercase, dots and dashes are converted to underscores" ([cargo](https://doc.rust-lang.org/cargo/reference/config.html)); npm: "Use underscores in place of dashes" for `npm_config_` ([npm config](https://docs.npmjs.com/cli/v11/using-npm/config)); pip `PIP_<UPPER_LONG_NAME>` ([pip](https://pip.pypa.io/en/stable/topics/configuration/)). npm adds a trap: underscores in `.npmrc` keys cannot be overridden from env because npm converts underscores to hyphens. ocx follows the map for flags (`--blob-dir` -> `OCX_BLOB_DIR`), the config key differs by design (`[blobs] dirs`). grim breaks it for `--log-level` -> `GRIM_LOG`. clig.dev: env names "uppercase letters, numbers, and underscores", do not reuse widely adopted names; "Do not read secrets from environment variables" ([clig.dev](https://clig.dev/#configuration)). Counterweight: grim's `GRIM_TELEMETRY_OTLP_HEADERS` carries a token in env ("Prefer it over a file only when the file cannot hold secrets", telemetry reference), against clig.dev's advice.

JSON seam: a tool that emits the resolved settings (grim `context`) and reads the same names in a config file should use the same key names in both, with the `source` as a sibling field (`offline` + `offline_source`) rather than an enum-valued field nested in a different shape per setting. Prefer one `sources` object keyed by setting, or the provenance command; per-setting `x_source` fields do not scale.

## Normative guidance candidates

IDs are proposals (family `SEAM-`; check collision with `git grep -h -o -E "SEAM-[A-Z0-9-]*[0-9]+"` before adoption).

1. **SEAM-01 Layer order is fixed and named.** Highest first: flag, env, explicit file (`--config`, `TOOL_CONFIG`), project file, user file, system file, built-in default; document it once in the tool's configuration page and in `tool config why --help`.
   - Rationale: every surveyed tool with a stated order agrees; an agent cannot guess a private order.
   - Verify: subset test (below) plus the doc contains the seven names in order.
   - CHECK CLASS: deterministic. Probe: layer-subset test. Algorithm: choose one scalar setting present in all layers; for each non-empty subset S of layers (2^N-1), build a sandbox (`HOME`, `XDG_CONFIG_HOME`, tool home pointed at a temp dir; files written only for layers in S, env and flag only if in S), give each layer a distinct sentinel; run `tool config why KEY --format json` (or the command that echoes the value); assert effective value equals the sentinel of the highest layer in S and `source.layer` matches. N=7 gives 127 cases; N=5 gives 31.

2. **SEAM-02 One resolver per setting; the parser carries no default.** Flag types are optional with no default and no bundled env; the resolver applies the default once as the lowest layer.
   - Rationale: a declared default makes the flag always present (SW-CLI-17); parser `env=` covers two tiers (CLI-15).
   - Verify: grep and subset test.
   - CHECK CLASS: deterministic. Probe: static source parse + help walk. Algorithm: for every option whose help names an env or config key, assert the source declares it without `default_value`/`default_value_t`/`default:`/`@Option var x = <literal>` and without the framework's env binding; flag any hit. Language specifics stay in the language rule sets.

3. **SEAM-03 An invalid value in any layer is an error, never a fall-through.** Env or file value that does not parse exits 78 (config) naming the variable or file; booleans accept `1/true/yes/on` and `0/false/no/off`, any other non-empty value fails.
   - Rationale: ocx fails (`invalid value`), grim silently treats `banana` as false (measured); a typo in a CI env silently disables the setting.
   - Verify: probe.
   - CHECK CLASS: deterministic. Algorithm: for each boolean env var found by the help walk, run `tool <readonly-cmd>` with `VAR=banana`; assert exit 78 and stderr names `VAR`. Repeat with `VAR=` and assert it behaves as unset (decision SEAM-04).

4. **SEAM-04 Empty env value means unset.** State it in the configuration page.
   - Rationale: ocx and SW-CLI-17 agree; the usage spec says the opposite ("An empty value is a value"), pip refuses empty as false, so unstated behaviour surprises.
   - Verify: probe (`VAR=` equals unset for output of `config why`).
   - CHECK CLASS: deterministic (same sandbox as SEAM-01, compare outputs of `VAR=` vs unset).

5. **SEAM-05 Every option with an env twin or config key names it in its own help.** One fixed trailing line: `Env: TOOL_X. Config: a.b. Default: v. Merge: replace|append.` (only declared items).
   - Rationale: agents copy flags and read help literally; today ocx writes prose, grim often nothing.
   - Verify: help walk.
   - CHECK CLASS: deterministic. Algorithm: walk `tool --help` and each `tool <sub> --help` (recursively); collect options; set A = options with an env var found in `docs/environment` or `printenv` diff; assert each option in A has a `Env:` line whose value equals `TOOL_` + upper(flag with `-` to `_`) unless a listed exception. For every `Default:` value assert it equals `config why KEY` source `default` in a clean sandbox.

6. **SEAM-06 Env name derives from the flag; deviations are listed.** `--foo-bar` to `TOOL_FOO_BAR`; env of the same name must have the same type, list separator and meaning as the flag.
   - Rationale: `GRIM_CONFIG` (telemetry file list) vs `--config` (project file); `--log-level` vs `GRIM_LOG`.
   - Verify: help walk plus manual review of the exception list.
   - CHECK CLASS: deterministic. Algorithm: for each option compute the derived env name; scan the tool's env reference table; report (a) env documented that no flag explains, (b) a flag whose env twin differs from the derived name, (c) any env whose description does not contain "Same as"/the flag name.

7. **SEAM-07 One flag name means one thing across the tool family.** `--config` loads a config file, `--project` names the project, `-C/--directory` changes cwd. Across tools of one family the same flag has the same layer meaning; ocx and grim currently disagree on `--config` (additional file vs project file).
   - Rationale: agents transfer flags between sibling tools.
   - Verify: cross-tool help diff.
   - CHECK CLASS: deterministic for the name match; judgment for the meaning. Algorithm: collect `--config`/`--project`/`--directory` descriptions from each family tool; fail when the same flag exists with differing first sentence (normalised) and no "differs from" note. Judgment reading: "if an agent used this flag as it works in the sibling, would it load the same thing?"

8. **SEAM-08 Ship a provenance command: `tool config why [KEY]`** (alias `config list --show-origin` acceptable if the global config subcommand family exists). It covers all layers: flag, env, files, default; read-only, offline, exit 0; `--format json` per section 6.
   - Rationale: git `--show-origin/--show-scope`, ocx `config why`, pip `config debug`; cargo's equivalent is still unstable.
   - Verify: subset test reuses it as oracle; schema check on the JSON.
   - CHECK CLASS: deterministic. Algorithm: run `tool config why --format json`; validate against the JSON Schema (`keys[].key`, `value`, `source.layer` in the closed enum, `shadowed[]`); assert `source.layer == "default"` appears for a setting with no other layer; run with `--flag value` and `ENV=value` and assert layers `flag`/`env` appear (ocx fails this today).

9. **SEAM-09 Layer slugs are a closed enum.** `flag|env|explicit-file|project|user|system|managed|default` (plus an `x-` prefix for tool-specific). Plain output prints the same words.
   - Rationale: an agent parsing "user config.toml" vs "$OCX_HOME/config.toml" free text cannot branch.
   - Verify: schema lint.
   - CHECK CLASS: deterministic (JSON Schema `enum` on `source.layer`; schema diff flags a removed value).

10. **SEAM-10 Provenance and every config dump redact secrets.** Values of keys matching `(?i)token|secret|password|passwd|key|authorization|credential|cookie`, schema-marked secrets, and URL userinfo/query print `<redacted>` (URL: scheme, host, path only). Applies to `shadowed` too, and to `--format json`, `config list`, `context`, and debug logs.
    - Rationale: ocx redacts headers but printed `https://user:pw123@...`; git prints `insteadOf` credentials verbatim (both measured); clig.dev: don't read secrets from env.
    - Verify: canary probe.
    - CHECK CLASS: deterministic. Algorithm: write a file layer with canaries `CANARY-TOKEN-7f3a` in a header value, a `password`/`token` key, a URL `https://u:CANARY-PW@h/x?token=CANARY-Q`; run every command that prints config (`config why`, `config list`, `context`, `config get`, `-l trace about`) in plain and JSON; `grep -c CANARY` must be 0 in stdout and stderr.

11. **SEAM-11 List settings declare a merge mode and use it in all three forms.** `replace` (default) or `append`; help and config reference state it; flag repetition, env list and file array produce the same effective list.
    - Rationale: cargo/uv/git concatenate, ocx replaces; undocumented mode silently drops a lower layer.
    - Verify: probe.
    - CHECK CLASS: deterministic. Algorithm: pick a list setting; file layer A=[a], file layer B=[b]; expect `[b]` (replace) or `[a,b]`/`[b,a]` per the documented order; then env `a:b` and flag `--x a --x b` and assert all three equal `[a,b]`; then flag plus env both set: flag replaces env (or documented append).

12. **SEAM-12 Env list syntax is the platform path-list separator** (`:` Unix, `;` Windows) for path settings; non-path lists use the same delimiter as the flag documents. A flag value containing the separator is refused when forwarded to a child of the same tool.
    - Rationale: env is inherited by children; both must parse the same (ocx exits 78).
    - Verify: probe: `--x "a:b"` expect exit 78 (or documented split).
    - CHECK CLASS: deterministic.

13. **SEAM-13 Relative-path base is fixed.** File values are relative to the declaring file's directory; flag and env values relative to the cwd after `-C`. Relative env roots (`XDG_*`) are ignored.
    - Rationale: cargo, git, ocx, XDG agree on file-relative; cargo's parent-of-`.cargo` rule is historical.
    - Verify: probe from a second cwd.
    - CHECK CLASS: deterministic. Algorithm: write config at `$T/proj/cfg.toml` with `dir="d"` (exists at `$T/proj/d`); run from `$T/other` with `--config $T/proj/cfg.toml`; assert provenance `value` is `$T/proj/d`. Then pass `--x rel` with `rel` existing only under cwd; assert `$cwd/rel`.

14. **SEAM-14 JSON emits absolute paths only** (never what the user typed). Probe: `tool ... --config rel/path --format json`; every string field whose key ends `path|dir|file|home|root` starts with `/` or a drive letter. (grim `config_path` fails this.)
    - CHECK CLASS: deterministic (JSON walk with key-suffix match).

15. **SEAM-15 Error for a wrong path names the real cause.** A relative `--config` path inside a file-relative rule must not print "managed tier accepts absolute paths only" (ocx measured). Error: names the key, the declaring file, the resolved absolute path, the layer.
    - CHECK CLASS: judgment. Reading heuristic "error provenance": the reviewer reads the message and answers "can I fix this without opening the source?".

16. **SEAM-16 Hermetic pair.** Provide `--no-config`/`TOOL_NO_CONFIG` and `--no-project`/`TOOL_NO_PROJECT`; explicit `--config`, `TOOL_CONFIG`, `--project` still load; forward both to child processes of the tool; the tool's help names them with a worked line.
    - Rationale: uv has flag plus env twins; ocx env-only; grim none. CI and agents need one call to ignore the host.
    - Verify: probe.
    - CHECK CLASS: deterministic. Algorithm: sandbox with a user file setting `K=user`; run `tool --no-config config why K` and with `TOOL_NO_CONFIG=1`; assert source `default`; then add `--config explicit.toml` and assert source `explicit-file`; run a child-spawning command with `TOOL_NO_CONFIG=1` and assert the child reports the same.

17. **SEAM-17 A boolean with an env twin has a negation.** `--no-X` (or `--X=false`) exists for each env-backed boolean.
    - Rationale: `OCX_OFFLINE=1`/`GRIM_OFFLINE=1` cannot be undone per call (measured, both reject `--offline=false`).
    - Verify: probe: `VAR=1 tool cmd --no-X` expect value false, `source: flag`.
    - CHECK CLASS: deterministic.

18. **SEAM-18 `-C/--directory` changes cwd; `--project` locates only.** `--project` accepts a directory (resolves to the project file in it) or the file; relative arguments elsewhere stay cwd-based; a tool with `-C` applies it before any relative resolution and before file discovery.
    - Rationale: git `-C`, uv `--directory` vs `--project`.
    - Verify: probe.
    - CHECK CLASS: deterministic. Algorithm: from `$T/other` run `tool --project ../proj <cmd taking a relative path arg ./x>`; assert the arg resolved under `$T/other`; then `-C ../proj` assert under `$T/proj`.

19. **SEAM-19 Config-dump JSON uses the tool's own setting names.** The key in provenance equals the key in the config file and the key in the JSON output of commands that echo it (`default_registry` appears under the same name); `source` belongs next to it in a single `sources` map keyed by setting, not as ad hoc `x_source` fields.
    - Rationale: grim `offline_source` pattern does not scale.
    - Verify: schema diff of `config why` keys against the config JSON Schema (`grim schema grimoire.toml`, `ocx` reports schema).
    - CHECK CLASS: deterministic. Algorithm: collect key paths from the config schema; assert each `keys[].key` in `config why --all` is in that set.

20. **SEAM-20 Keep secrets out of env twins by default.** A secret setting takes a file (path) or stdin, not a plain env/flag value; if an env is allowed it is documented as "visible to child processes".
    - Rationale: clig.dev "Do not read secrets from environment variables"; CLI-11 already bars secrets in flag values.
    - Verify: help walk for options whose name matches the secret regex.
    - CHECK CLASS: deterministic (name-regex over `--help` options and env table; any hit needs a `--*-file` twin).

## AI-agent angle

When DESIGNING:
- Declares `#[arg(long, env = "TOOL_X", default_value = "...")]` and calls it done. The default makes the flag always present; the env and file never win and provenance cannot say "default". Check: SEAM-01 subset test (fails for every layer below the flag).
- Invents a precedence list from memory (often puts file above env, or env above flag). Check: SEAM-01 sentinel test.
- Adds a `config list` that prints file keys only. Check: SEAM-08 with env and flag set.
- Resolves a relative path against cwd for every layer. Check: SEAM-13 from a second cwd.
- Concatenates list values across layers without saying so, or splits env on commas. Check: SEAM-11 and SEAM-12 sandbox.
- Names the env of a different thing with the flag's name (`GRIM_CONFIG`). Check: SEAM-06 table diff.
- Redacts by key name only and misses URL userinfo. Check: SEAM-10 canary grep.
- Treats `OFFLINE=banana` as false. Check: SEAM-03.

When CALLING:
- Copies `--config` from one family tool to another and gets "additional file" in one and "project file" in the other. Check: `tool --help | grep -A3 -- --config` before use; SEAM-07 diff.
- Sets `FOO_X=1` in the shell and later cannot override it per call; tries `--offline=false` (parse error in both ocx and grim). Check: `env | grep -E '^(OCX|GRIM)_'` at session start; SEAM-17.
- Assumes `--project` also moves relative path args (it does not, and ocx has no `-C`). Check: pass absolute paths.
- Trusts the printed provenance when `why` ignores env. Check: run `config why` with the same env and flags.
- Relies on `--format json` path being absolute; passes a relative `--config` and gets a relative `config_path` in grim. Check: pass absolute paths.
- Forgets `OCX_NO_CONFIG` leaves `--config` and `OCX_CONFIG` files loading, so "hermetic" still reads an exported `OCX_CONFIG`. Check: `ocx config why` under the hermetic env before the real call.

## Contested / evolving

- **Explicit file vs env.** Cargo puts `--config` (file or `KEY=VALUE`) above env; uv, ocx, pip place a named file with the files (below env). Trend: new tools follow the usage-spec order; as of 2026-12 no source has moved ([cargo](https://doc.rust-lang.org/cargo/reference/config.html), [usage](https://usage.jdx.dev/spec/resolution)).
- **List merge default.** Concatenate (cargo, uv, git) versus replace (ocx, usage default `replace`). The usage spec models it per setting; trend toward a per-setting declaration. Depends on whether the list is a search path (replace) or policy (append).
- **Empty env value.** "Empty is unset" (ocx, SW-CLI-17) versus "An empty value is a value" (usage spec, `HK_EXCLUDE=` turns off a default). Depends on whether the tool needs a way to clear a default from env; if yes, use an explicit sentinel (`none`) and keep empty = unset.
- **Provenance maturity.** `git config --show-origin --show-scope` is stable; `cargo config get` is still unstable (nightly, `-Zunstable-options`, tracking issue 9301, per the page read 2026-12-11); `ocx config why` exists in 0.7.0 only (installed 0.6.8 lacks it). Trend: dedicated `why`/`origin` commands; figment-style per-value metadata in libraries.
- **Env list syntax.** PATH separator (ocx), space-separated (pip), JSON (pydantic-settings), comma (grim `--registry`). No convergence; choose PATH-style for paths.
- **`.env` files.** clig.dev lists a project `.env` as a layer but warns it is not a replacement for a config file ([clig.dev](https://clig.dev/#configuration)). Most CLIs skip it.
- **XDG.** The page read at `specifications.freedesktop.org/basedir/latest/` identifies Version 0.8 (2021); macOS and Windows tools use native dirs (ocx user tier: `~/Library/Application Support/ocx`, `%APPDATA%\ocx`; uv `~/.config/uv` on macOS and Linux). Era-specific: not every tool honors XDG on macOS.
- **uv `--config-file` replaces discovery; ocx `--config` layers on top.** Two defensible semantics; a family must choose one and name the flags differently.
- **Secrets in env.** clig.dev says not to read them from env; npm, cargo (`CARGO_REGISTRY_TOKEN`), grim (`GRIM_TELEMETRY_OTLP_HEADERS`) do. Practice is ahead of the guidance; the safe compromise is a file twin.

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://clig.dev/#configuration | Command Line Interface Guidelines: Configuration and Environment variables | living, 2020+ | Canonical precedence list, XDG, no secrets in env |
| https://doc.rust-lang.org/cargo/reference/config.html | Cargo config reference | living (read 2026-12-11) | Array join order, relative-path rules, `include`, `--config` override, env mapping |
| https://doc.rust-lang.org/cargo/reference/unstable.html | Cargo unstable features (`cargo config get`) | living, tracking issue 9301 | Provenance command still unstable |
| https://docs.astral.sh/uv/concepts/configuration-files/ | uv configuration files | living | Project-first discovery, array concatenation, `--no-config`, unknown-key warning |
| https://docs.astral.sh/uv/reference/cli/ | uv CLI reference (global options) | living | `--directory` vs `--project`, `UV_NO_CONFIG`, `UV_CONFIG_FILE`, `UV_WORKING_DIR` |
| https://git-scm.com/docs/git-config | git-config manual | git 2.4x era | `--show-origin`, `--show-scope`, multi-valued, include path base, env overrides |
| https://git-scm.com/docs/git | git manual | git 2.4x era | `-C`, `--git-dir`, `-c`, `GIT_CONFIG_NOSYSTEM/GLOBAL/SYSTEM` hermetic pattern |
| http://specifications.freedesktop.org/basedir/latest/ | XDG Base Directory spec, version 0.8 (2021-05-08) | 2021 | Defaults, relative paths ignored, importance order |
| https://usage.jdx.dev/spec/resolution | usage spec: configuration resolution | living | Fixed order, replace/union/deep, empty value semantics |
| https://usage.jdx.dev/spec/reference/flag | usage spec: flag reference (env precedence) | living | Flag, env, fallbacks, deprecated alias order |
| https://docs.rs/figment/latest/figment/ | figment 0.10.19 crate docs | 0.10.19 | Per-value Metadata and merge vs join |
| https://docs.rs/figment/0.10.19/figment/struct.Figment.html | figment `Figment` methods | 0.10.19 | `find_metadata(key)`, `metadata()` |
| https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/ | pydantic-settings docs | 2.x era | Source order, `settings_customise_sources`, env lists as JSON, secrets dir |
| https://docs.npmjs.com/cli/v11/using-npm/config | npm config (v11) | npm 11 | Priority list, `npm_config_` mapping, underscore trap |
| https://docs.npmjs.com/cli/v11/commands/npm-config | npm config command (v11) | npm 11 | `ls -l` shows defaults; `--location` |
| https://pip.pypa.io/en/stable/topics/configuration/ | pip configuration | pip stable | File order, env/option precedence, `PIP_CONFIG_FILE=os.devnull`, list env syntax |
| https://pip.pypa.io/en/stable/cli/pip_config/ | `pip config` command | pip stable | `debug` and `list` provenance |
| file:///home/mherwig/dev/ocx-sh/ocx/website/src/content/docs/reference/configuration.md and environment.md | ocx config and env reference (measured against 0.7.0 dev build) | 2026-12 | Tiers, `OCX_NO_CONFIG`, `OCX_NO_PROJECT`, path bases |
| file:///home/mherwig/dev/grimoire-rs/grimoire/catalog/skills/grim-usage/references/registries.md and telemetry.md | grim env and registry resolution (measured against grim 0.16.0) | 2026-12 | Registry order, `GRIM_CONFIG` telemetry list |
| file:///home/mherwig/dev/ocx-sh/grimoire-lore/skills/{rust,go,swift}-quality-reference/cli-contract.md | CLI-15, GO-CLI-15, SW-CLI-17 | 2026-10 | The rules this document neutralises; SW-CLI-17's 2^5 subset test |
