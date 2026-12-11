---
title: "Flag, env var and config key name mapping, and how env values parse"
topic: "Flag, env, config and JSON seam: how a flag, its environment variable, its config-file key and the JSON a command reads or writes name and override one another"
agent: research subagent (clijson program, flag-env-config-seam branch)
model: sonnet
date_researched: 2026-12-11
sources_count: 14 external (13 fetched pages + 1 GitHub issue) plus local measurements (ocx 0.6.8 and HEAD debug build, grim 0.16.0, source reads)
scope: |
  Covers: derivation flag -> env var -> config key; prefix rule; boolean, list and empty-value parsing of env values;
  precedence and "which value won" reporting; no- keys in config; env vars in help; a computed-name check over a surface dump.
  Measured: boolean probe of OCX_OFFLINE and GRIM_OFFLINE, ocx lint C05 numbers (from the clijson-audit dump), grim config key spelling.
  Not covered: secrets on argv or env (language sets), colour decision order beyond NO_COLOR/FORCE_COLOR presence semantics, JSON body design (other topics).
---

# Flag, env var and config key name mapping, and how env values parse

## Table of contents

1. Summary
2. Findings
   1. One derivation rule, three spellings
   2. Prefix rule
   3. What the ecosystem does (cargo, pip, npm, gcloud, AWS, clap, click, pydantic)
   4. Fleet measurements: ocx C05 and grim
   5. Boolean env parsing: ecosystem table
   6. Boolean env probe: ocx vs grim (measured)
   7. Empty means unset (and the NO_COLOR split)
   8. List values from env
   9. The uv #3000 class: env-sourced value tripping conflicts
   10. no- keys and double negatives
   11. Config key spelling vs flag spelling
   12. Env vars in help
   13. "Which value won" reporting
   14. Computed-name check over a surface dump
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Derive the env var from the long flag by one mechanical rule: `<PREFIX>_` + long flag uppercased, `-` to `_` (`--log-level` -> `OCX_LOG_LEVEL`). cargo, pip and clap derive all use exactly this shape.
- Derive the config key from the same stem, but use the file format's native case (TOML kebab or snake, one choice per tool); the env var is the upper-snake of the key, the key is never a third unrelated spelling.
- Every env var of a tool carries one tool prefix (`OCX_`, `GRIM_`); foreign standards (`NO_COLOR`, `CI`, `HTTP_PROXY`, `DO_NOT_TRACK`, `OTEL_*`) are the only unprefixed exceptions and are listed.
- Precedence is always flag > env > config file > default; every surveyed tool (cargo, pip, npm, gcloud, AWS) agrees. Report the winning layer in machine output (grim's `offline_source: "env"` is the model).
- Boolean env vars: accept the closed set `1 true yes on` / `0 false no off`, case-insensitive; empty means unset; anything else is a hard error (exit 78 in ocx). Silent "unknown = false" (click, grim) and silent "unknown = true" (clap FalseyValueParser) are both traps.
- Measured: ocx rejects `OCX_OFFLINE=banana` (exit 78) and `" 1"`; grim reads `GRIM_OFFLINE=banana` as false and `" 1"` as true; `y` is true in ocx and false in grim. Same family, two grammars.
- Empty string is unset for value and boolean vars (pip and ocx and grim agree); pip warns that an empty value is NOT false. Exception class: presence-semantics vars (`NO_COLOR`, `FORCE_COLOR`) where any non-empty value, `0` included, means on.
- Never invent `NO_` env vars that double-negate: `PIP_NO_CACHE_DIR=false` means "cache on". Prefer positive names; where a `--no-x` flag exists, its env var is `PREFIX_NO_X` and accepts the same boolean grammar, and the doc says `=0` re-enables.
- No `no-` keys in config files: the config key is the positive name (`cache = true`); the negative form exists only as a flag and as a kill-switch env var.
- List env vars have one separator per tool, declared per variable: whitespace (pip, click default), comma, or the OS path separator for path lists. A repeatable flag has no delimiter; state which env form it maps to.
- An env value must not trip `conflicts_with`: a set-but-false env var must behave as unset for conflict purposes (uv #3000, fixed April 2024 in #3001). Test every env-backed flag with its conflict partner passed on the command line.
- Show the env var in `--help` next to each env-backed flag (`[env: OCX_OFFLINE]` or one fixed prose phrase). Measured: grim 1 of 569 help rows; ocx prose "Equivalent env var" on 14 flags, clap `[env:]` rendering on 0.
- Env-backed flag set must be a single data table (ocx `ENV_FLAGS`), from which help, docs and lint are generated; hand-coded fallbacks drift (ocx `OCX_PATCHES` vs `OCX_PATCH_SNAPSHOT`, grim `--log-level` vs `GRIM_LOG`).
- Exceptions to derivation are legal only when listed in one exceptions file and when the name differs for a documented reason (different meaning, or a foreign convention like `AWS_REGION`).
- Run a computed-name check over a `--help` walk or `cli.json` dump: for every flag with an env var, `expected = PREFIX + upper(flag)`; report mismatches not in the exceptions list. This is the ocx lint C05.

## Findings

### 1. One derivation rule, three spellings

A flag, an env var and a config key name one setting. An agent that knows one must be able to compute the other two. The rule that every surveyed ecosystem converges on:

| Layer | Spelling | Example (`--log-level`) |
|---|---|---|
| Flag | `--` + kebab-case | `--log-level` |
| Env var | `PREFIX_` + SCREAMING_SNAKE(flag) | `OCX_LOG_LEVEL` |
| Config key | the file format's native case, same words | `log-level` (kebab TOML) or `log_level` (snake TOML/JSON) |

Correct: `--jobs` / `OCX_JOBS` / `jobs`. Incorrect: `--log-level` / `GRIM_LOG` / `options.log_level` (stem `log` vs `log-level`; the third spelling cannot be derived).

### 2. Prefix rule

Every tool-owned env var starts with one prefix equal to the upper-cased binary name plus `_`. ocx: 57 of 57 public env vars start `OCX_` ([ocx audit](../clijson-audit/ocx-argument-surface.md), section 11). cargo: `CARGO_` ([Cargo config](https://doc.rust-lang.org/cargo/reference/config.html)); pip: `PIP_` ([pip](https://pip.pypa.io/en/stable/topics/configuration/)); gcloud: `CLOUDSDK_` (the SDK name, not the binary `gcloud`, a historical exception) ([gcloud properties](https://docs.cloud.google.com/sdk/docs/properties)); npm: `npm_config_` (lowercase prefix, case-insensitive, [npm config](https://docs.npmjs.com/cli/v10/using-npm/config)). Foreign vars the tool honours (`NO_COLOR`, `DO_NOT_TRACK`, `OTEL_SDK_DISABLED`, `DOCKER_CONFIG`, `CI`) keep their own names; grim reads all of these in `grimoire/src/env.rs`.

### 3. What the ecosystem does

- **cargo** (stable docs, 2026): "For each configuration key of the form `foo.bar` the environment variable `CARGO_FOO_BAR` can also be used... Keys are converted to uppercase, dots and dashes are converted to underscores." Example `target.x86_64-unknown-linux-gnu.runner` -> `CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUNNER`. Precedence: `--config` > env > config files ([source](https://doc.rust-lang.org/cargo/reference/config.html)). Caveat: the mapping is lossy (`.` and `-` collapse), and cargo documents keys marked "Environment: not supported" (`paths`, `registry.index`, ...). Exceptions exist (`RUSTC`, `CARGO_TARGET_DIR` beside `CARGO_BUILD_TARGET_DIR`).
- **pip**: `PIP_<UPPER_LONG_NAME>`, "Dashes (`-`) have to be replaced with underscores"; precedence "Command line options override environment variables, which override the values in a configuration file" ([source](https://pip.pypa.io/en/stable/topics/configuration/)). The config-file key equals the long flag without dashes-to-underscores conversion (`no-cache-dir`).
- **npm**: any `npm_config_*` var is a config parameter, dashes become underscores, "Any environment configurations that are not given a value will be given the value of `true`" (so empty = true in npm, the opposite of pip). Precedence: flags > env > npmrc > defaults ([source](https://docs.npmjs.com/cli/v10/using-npm/config)).
- **gcloud**: `CLOUDSDK_SECTION_NAME_PROPERTY_NAME`, e.g. `CLOUDSDK_CORE_PROJECT`; env beats `gcloud config set`; flags beat properties ([source](https://docs.cloud.google.com/sdk/docs/properties)). The config key is `section/property` and the env var is a mechanical join: this is the strongest "derive one from the other" example.
- **AWS CLI**: `AWS_` + upper-snake of the config key (`AWS_PROFILE`, `AWS_CA_BUNDLE`, `AWS_MAX_ATTEMPTS`), with documented exceptions: `AWS_DEFAULT_REGION` (CLI-specific, legacy) vs `AWS_REGION` (SDK-compatible). `AWS_REGION` "overrides the values in the environment variable `AWS_DEFAULT_REGION` and the profile setting `region`"; the flag `--region` overrides both. Flag > env > profile ([source](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-envvars.html)). Lesson: two env names for one setting needs an explicit precedence line; avoid by never adding a second spelling. Some vars have no flag at all ("You can't specify the access key ID by using a command line option").
- **clap**: derive `#[arg(env)]` with no value "defaults to the case-converted field name" in `SCREAMING_SNAKE_CASE`, controlled by `rename_all_env`; it requires the `env` cargo feature ([clap derive reference](https://docs.rs/clap/latest/clap/_derive/index.html)). Note: clap's default has no prefix, so a derive user must write `env = "OCX_JOBS"` explicitly or set a prefix by hand: the prefix rule is the project's job. `Arg::env` reads the var "when argument is not present", splits by `Arg::value_delimiter`, and `hide_env` suppresses the `[env: NAME]` help fragment ([Arg docs](https://docs.rs/clap/latest/clap/struct.Arg.html)). The docs page does not state what a set-but-empty var does (not documented; probe per clap version).
- **click**: `envvar=` or `auto_envvar_prefix`; "If a list is passed to `envvar`, the first environment variable found is picked" ([Click options](https://click.palletsprojects.com/en/stable/options/)).
- **pydantic-settings**: default `env_prefix` is `''`; "By default, environment variable names are case-insensitive"; complex types (`list`, `dict`, sub-models) are parsed from env as JSON strings; nested models use `env_nested_delimiter` (conventionally `__`); `env_ignore_empty=True` makes empty vars unset ([pydantic-settings](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/)). This is the config-seam-to-JSON bridge: a list env var may be JSON in Python tools, whitespace-split in pip/click, path-separated in ocx.
- **git**: config key is `section.subsection.key`; "Section names are case-insensitive... variable names are case-insensitive, allow only alphanumeric characters and `-`". Env injection: `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_<n>`, `GIT_CONFIG_VALUE_<n>`, which "will override values in configuration files, but will be overridden by any explicit options passed via `git -c`". Git does not derive env from keys at all ([git-config](https://git-scm.com/docs/git-config)).

### 4. Fleet measurements: ocx C05 and grim

ocx lint `C05` ("env name is OCX_ + SCREAMING(long flag)", `crates/ocx_sdkgen/src/lint.rs:88`) is the working precedent. Numbers from the clijson-audit ([ocx-argument-surface.md](../clijson-audit/ocx-argument-surface.md), M9, section 11; HEAD debug build):

| Measure | Value |
|---|---|
| Flag names total | 170 |
| Flag names with an env var | 23 (13.5%); 11 linked in `cli.json` + 12 matching by name only |
| Flags without an env var | 147 (86%) |
| Public env vars | 57, all `OCX_` |
| Positive booleans `OCX_X` | 5 (`OFFLINE FROZEN REMOTE QUIET ALLOW_YANKED`) |
| Negative `OCX_NO_X` | 10 (5 are kill switches with no flag: `OCX_NO_CONFIG`, `OCX_NO_PROJECT`, `OCX_NO_CONFIG_REFRESH`, `OCX_NO_UPDATE_CHECK`, `OCX_NO_CODESIGN`) |
| Name drift | `OCX_PATCHES` vs `OCX_PATCH_SNAPSHOT`; `OCX_SIGNING_KEY` vs `--key`; `OCX_IDENTITY_TOKEN` vs `--identity-token-file/-stdin`; `OCX_DEFAULT_REGISTRY` (no flag) vs `--registry` |
| Env applied where | `ContextOptions`, not clap (rule IC-20), so help never renders `[env: ...]` |

The 12 flags that match by name only (`lazy-mode lazy-report managed-config no-completion no-consent no-hook no-modify-path no-verify records-dir records-name sigstore-trusted-root toolchain-activate`) show the opposite failure: the derivation holds, but no machine-readable link joins them, so `cli.json` cannot say the var exists. ocx fixes the 11 linked ones with a single table, `crates/ocx_cli/src/app/env_flags.rs` (`ENV_FLAGS: &[(&EnvVar, &str)]`), which is the pattern to copy.

grim ([grim-argument-surface.md](../clijson-audit/grim-argument-surface.md), 4.11): 0 clap `env =` attributes; hand-coded fallbacks in `grimoire/src/env.rs`; `--offline`->`GRIM_OFFLINE` and `--locked`->`GRIM_LOCKED` match; `--log-level`->`GRIM_LOG` (stem differs); `--config`->`GRIM_CONFIG` (same stem, different meaning: telemetry TOML list, path-separated); `--registry`->`GRIM_DEFAULT_REGISTRY` (documented as not equivalent); `--format --color --progress -g` have no env. 26 distinct `GRIM_*` identifiers in src, 12 in the docs table. Env named in help: 1 of 569 help rows (`--log-level` only).

Three-way drift in grim, measured with `grim config get -g options.search-min-relevance` (error lists valid keys): config keys are snake_case with dotted sections (`options.default_registry`, `options.search_min_relevance`, `options.tui.default_view`), flags are kebab (`--log-level`), env is `GRIM_`+UPPER. `options.default_registry` is the one setting that has all three spellings with three different stems: key `options.default_registry`, flag `--registry`, env `GRIM_DEFAULT_REGISTRY`.

ocx config keys (ocx.toml) are kebab (`lazy-mode`, `no-patches`), the same words as the flag `--lazy-mode`, and the env var is `OCX_LAZY_MODE` ([deferred-packages](../../../../../ocx-sh/ocx/website/src/content/docs/explanation/deferred-packages.mdx) lines 40-56 in the ocx repo): flag, key and env derive from each other. The ladder is flag > `[package."<id>"]` > `[group.<name>]` > toolchain key > `OCX_LAZY_MODE` > floor `never`: note env is the *lowest* rung here, below the file, because the file is project-specific. That inverts the global rule (see section 13).

### 5. Boolean env parsing: ecosystem table

| Tool | Truthy | Falsy | Unknown | Empty |
|---|---|---|---|---|
| click (env for bool option) | `true 1 yes on t y` | `false 0 no off f n` | "Any other value is interpreted as deactivating the flag" (silent false) | not listed |
| clap `FalseyValueParser` | everything else | `n no f false off 0` | true | not listed in docs |
| git `--type=bool` | `true yes on 1` and positive numbers | `false no off 0` and empty string | error | false |
| pip env | `yes true 1` family | `no false 0` | n/a | "will **not** be treated as false. Use `no`, `false` or `0` instead" |
| npm env | any value; no value = `true` | | | true |
| cargo env | `CARGO_INCREMENTAL=1` / `0` documented only | | not documented | not documented |
| NO_COLOR / FORCE_COLOR | any non-empty value (`0` included) | | | unset |
| ocx `BooleanString` | `1 y yes on true` | `0 n no off false` | hard error, exit 78 | unset |
| grim `is_truthy` | `1 true yes on` (trimmed, case-insensitive) | everything else | silently false | false / unset |

Sources: [Click options](https://click.palletsprojects.com/en/stable/options/); [clap Arg docs](https://docs.rs/clap/latest/clap/struct.Arg.html) (`FalseyValueParser`: "A `false` literal is `n`, `no`, `f`, `false`, `off` or `0`", anything else true); [git-config](https://git-scm.com/docs/git-config) ("Boolean false literals are `no`, `off`, `false`, `0` and the empty string"); [pip](https://pip.pypa.io/en/stable/topics/configuration/); [npm config](https://docs.npmjs.com/cli/v10/using-npm/config); [NO_COLOR](https://no-color.org/) ("when present and not an empty string (regardless of its value)"); [FORCE_COLOR](https://force-color.org/) (same wording); ocx `crates/ocx_env/src/boolean.rs:73-92`; grim `grimoire/src/env.rs:166`.

Observation: no two tools share the truthy set. The intersection that every one of click, git, pip, ocx and grim accepts is `1 true yes on` / `0 false no off`. Specify that closed set.

### 6. Boolean env probe: ocx vs grim (measured 2026-12-11)

Method: `OCX_OFFLINE=<v> target/debug/ocx package install example.invalid/x:1` (HEAD debug build; truthy shows "offline mode refused", falsy shows a network failure); `GRIM_OFFLINE=<v> grim context -g --format json` (grim 0.16.0; reads `offline` and `offline_source`). The `ocx` 0.6.8 release binary has the same command; HEAD was used for probing.

| Value | ocx `OCX_OFFLINE` | grim `GRIM_OFFLINE` |
|---|---|---|
| `1` | on | on (`offline_source: "env"`) |
| `0` | off | off (`offline_source: null`) |
| `true` | on | on |
| `false` | off | off |
| `yes` | on | on |
| `on` | on | on |
| `off` | off | off |
| `y` | on | **off** (not in the closed set) |
| `n` | off | off |
| `TRUE` | on | on |
| `" 1"` (leading space) | **error** | on (trimmed) |
| `""` (empty) | off (unset) | off (unset) |
| `banana` | **hard error, exit 78**: `environment variable 'OCX_OFFLINE' has an invalid value` | off, silent |

Further ocx probes: `OCX_OFFLINE=banana ocx --offline ...` still exits with the invalid-value error: the env var is validated even though the flag would win, so a poisoned ambient env breaks an explicit flag (defensible, fail-loud; document it). `OCX_OFFLINE=1 ocx --remote ...` -> the flag wins ("offline mode refused" absent from the winning branch; command reaches the remote branch). grim: `GRIM_OFFLINE=0 grim context -g --offline` -> `offline: true, offline_source: "flag"`.

Contrast, same fleet: `OCX_LAZY_MODE=banana` (an enum env var) does NOT error: exit 0, "An unrecognized value is ignored" ([deferred-packages](../../../../../ocx-sh/ocx/website/src/content/docs/explanation/deferred-packages.mdx) line ~56 in the ocx repo; probe rc 0). So ocx is strict for booleans and lenient for enums: pick one policy per tool.

### 7. Empty means unset (and the NO_COLOR split)

- ocx and grim: empty value = unset (probe above; `grim_home()` and `default_registry()` use `non_empty_var`, `grim_config` treats blank as unset).
- pip says the opposite risk explicitly: an empty env value "will **not** be treated as false". git treats the empty string as boolean false. npm treats a var with no value as `true`. pydantic-settings needs `env_ignore_empty=True` to treat empty as unset (default: not ignored). `GIT_CONFIG_COUNT` empty = 0.
- `NO_COLOR` / `FORCE_COLOR`: "present and not an empty string (regardless of its value)" ([no-color.org](https://no-color.org/), page last updated 2026-12-10, proposed 2017). Here `NO_COLOR=0` still disables colour. This is a deliberate presence class, not a boolean: do not parse it with the boolean grammar. An agent that sets `NO_COLOR=0` expecting colour on gets colour off.
- Decision: empty = unset for every var of the tool. Presence-class vars (`NO_COLOR`, `FORCE_COLOR`, kill switches the tool documents as presence) are the listed exception, and their docs must say "any non-empty value".

### 8. List values from env

| Tool | Env list grammar |
|---|---|
| pip | whitespace: `PIP_FIND_LINKS="http://m1 http://m2"` == flag twice |
| click | whitespace by default; File/Path types use `:` on Unix, `;` on Windows |
| clap | `value_delimiter`, e.g. `MY_FLAG_MULTI=env1,env2` with `.value_delimiter(',')` |
| pydantic-settings | JSON array string |
| npm | `noproxy` comma-delimited; arrays `ca[]` in npmrc |
| AWS | comma (`AWS_SIGV4A_SIGNING_REGION_SET`), `os.pathsep` for path lists (`AWS_DATA_PATH`) |
| cargo | `build.rustflags` "may be an array of strings or a space-separated string"; no general array rule |
| ocx | OS path separator for the 5 `path_list` vars (`OCX_BLOB_DIR`, `OCX_CONFIG`); matching flags repeat (audit M10: 27 repeat-only, 14 comma+repeat, 1 comma-string) |

Rule: a list env var uses one of three separators fixed by value type: OS path separator for path lists, comma for identifiers and enums, whitespace only where a value cannot contain whitespace. The flag form is always repeat (`--x a --x b`); a comma on the flag is optional sugar and, if provided, must work identically in the env var.

### 9. The uv #3000 class: env-sourced value tripping conflicts

[astral-sh/uv#3000](https://github.com/astral-sh/uv/issues/3000): `UV_SYSTEM_PYTHON=true` could not be overridden by `UV_SYSTEM_PYTHON=false`; `uv pip install --python .venv/bin/python ruff` still failed with "the argument '--python <PYTHON>' cannot be used with '--system'", also in a nox session running `uv venv`. The maintainer's diagnosis: clap treated `--system` as passed whenever the env var was set, even false, so the declarative conflict check fired. Fixed by PR #3001 "Remove some Clap-level conflicts in argument groups"; the issue was closed 2024-04-12. Lesson: an env value reaches the parser as "argument present"; a declarative `conflicts_with` cannot tell `FOO=false` from `--foo`. ocx documents the same shape, `--frozen` "Conflicts with `--remote`. Env var: `OCX_FROZEN`", so the class applies to the fleet (probe: `OCX_FROZEN=0 ocx --remote ...` must not error; not run here, flagged as a check to add).

### 10. no- keys and double negatives

pip: `--no-cache-dir`, `--no-compile`, `--no-warn-script-location` require "falsy values" to turn the *option* on: config `no-cache-dir = false` means "cache enabled"; "will not be treated as false" for empty. The env var `PIP_NO_CACHE_DIR` follows by the naming rule (the pip page itself documents only the config-file form). That is the canonical double negative: `NO_CACHE_DIR=false`. ocx has 10 `OCX_NO_X` vars vs 5 positive; the audit shows 5 of the 10 are pure kill switches with no flag, which is the defensible case (presence of an opt-out). Correct/incorrect:

```
# incorrect: config key negative, value negated again
[global]
no-cache-dir = false          # means "cache ON"; every reader must invert twice

# correct: positive config key; negative exists only as flag / kill-switch env
[global]
cache = true                  # or cache = false
# flag: --no-cache   env: PREFIX_NO_CACHE=1 (documented kill switch)
```

Rule: config files carry the positive key only; the `--no-x` flag is clap sugar (`overrides_with`) and the `PREFIX_NO_X` env var is allowed only as a documented opt-out whose truthy value means "disabled".

### 11. Config key spelling vs flag spelling

- Measured: ocx.toml kebab keys equal flag names (`lazy-mode`, `no-patches` is the one `no-` key found, in `[package]`, see candidates: it is an opt-out list, not a boolean). grim keys snake_case dotted (`options.search_min_relevance`); grim has kebab flags. cargo `config.toml` keys are kebab or snake as the key's own (`build.target-dir`, `build.jobs`); the env mapping flattens both.
- git: variable names allow only alphanumeric and `-`, so git keys are kebab-like without underscores ([git-config](https://git-scm.com/docs/git-config)).
- Rule for derivation to stay lossless: pick one case per format, never allow two keys that differ only in `-`/`_` (cargo's flattening makes `a-b` and `a_b` collide in env).
- JSON/TOML key case belongs to the JSON-design topic; here only the seam: a key that appears both as flag and as key must be word-for-word the same words.

### 12. Env vars in help

clap renders `[env: NAME=value]` automatically when `Arg::env` is used; `hide_env` suppresses the name, `hide_env_values` the value ([Arg docs](https://docs.rs/clap/latest/clap/struct.Arg.html)). Fleet: ocx applies env outside clap (IC-20), so it writes the sentence "Equivalent env var: `OCX_OFFLINE`." by hand on 14 flags (audit); grim names an env var in 1 of 569 help rows. Agents read `--help` (the only discovery path); a var not in help is not discoverable. Incorrect: 147 of 170 flags with no statement either way. Correct: every flag with an env var ends its help with one fixed sentence, `Env: OCX_OFFLINE.` (or clap's `[env: OCX_OFFLINE]`), and every flag without one says nothing; the sentence is generated from the same table that drives behaviour (`ENV_FLAGS`).

### 13. "Which value won" reporting

All surveyed docs agree on the order flag > env > file > default (cargo, pip, npm, gcloud, AWS, git `-c`). Two measured wrinkles:

- ocx `lazy-mode`: env is below the project file (rung 5 of 6), because the file is project-specific and the env is ambient. Fine, but then it must be stated in the var's doc, as ocx does.
- Reporting: grim `context` returns `offline` plus `offline_source` (`flag` | `env` | null) from the `OfflineSource` enum (`grimoire/src/api/context_report.rs`). ocx has `config why`. Both give an agent a way to ask which layer won; cargo has `cargo config get --show-origin`. No ecosystem tool exposes this for every setting; the minimum is one verb per tool that prints `{key, value, source}`.

### 14. Computed-name check over a surface dump

Input: a surface dump (ocx `cli.json`; or `<tool> --help` walked recursively) with, per flag: long name, optional env var. Algorithm (this is the ocx C05 rule generalised):

```
expected(flag) = PREFIX + "_" + upper(flag.lstrip("-")).replace("-", "_")
for each flag with env var E:
    if E != expected(flag) and (flag, E) not in EXCEPTIONS: report "C05 flag --x env E expected X"
for each public env var E not linked to any flag:
    if E has a flag with the same computed name: report "unlinked match" (the 12 name-only cases)
for each env var E: assert E.startswith(PREFIX + "_") or E in FOREIGN
```

Measured by the ocx lint: 23 of 170 flags have an env var; 12 of those are visible only via the by-name match. A grim equivalent would flag `GRIM_LOG` (expected `GRIM_LOG_LEVEL`), `GRIM_DEFAULT_REGISTRY` (expected `GRIM_REGISTRY`), `GRIM_CONFIG` (same stem, different meaning: meaning drift is not detectable by name alone, that part is judgment).

## Normative guidance candidates

1. **Env var is computed from the long flag.** Rule: `ENV = PREFIX_ + upper(long_flag)` with `-` -> `_`; exceptions only from a checked-in list. Why: an agent derives the spelling instead of guessing it. Verify: walk the surface dump, compute, compare. CHECK CLASS: deterministic. Probe: `--help` walk or `cli.json` diff; algorithm: collect `(flag, env)` pairs from `[env: X]` fragments or the `ENV_FLAGS` table, compute `expected`, report every pair not equal and not in the exceptions file (section 14).
2. **One prefix per tool.** Rule: every tool-owned env var starts with `<TOOLNAME>_`; foreign standard vars are an allowlist (`NO_COLOR`, `FORCE_COLOR`, `CI`, `DO_NOT_TRACK`, `OTEL_*`, `HTTP_PROXY`, `DOCKER_CONFIG`). Why: collision-free, greppable. Verify: grep source for env reads. CHECK CLASS: deterministic. Probe: static source parse (`rg -o 'env(::var(_os)?)?\("[A-Z_]+"'`, `env\s*=\s*"[A-Z_]+"`) and assert prefix or allowlist; ocx: 57/57 pass, grim: check the 26 `GRIM_*` plus foreign.
3. **Config key uses the same words as the flag.** Rule: key = flag name minus `--`, in the file's one case (kebab for TOML if flags are kebab). Why: an agent that knows `--lazy-mode` writes `lazy-mode`. Verify: diff the config schema's key list against the flag list for names that exist in both. CHECK CLASS: deterministic. Probe: schema diff; algorithm: for every key K in the config JSON Schema, normalise `-`/`_`, look for a flag with the same normalised name; if a flag exists and raw strings differ, report; exceptions list for deliberate renames.
4. **Case and separator of keys are one choice per tool.** Rule: no tool has both `a-b` and `a_b` keys, and a TOML tool whose flags are kebab uses kebab keys (grim's snake keys against kebab flags is the measured violation). Why: cargo-style env flattening collides; derivation needs a bijection. Verify: regex over key list. CHECK CLASS: deterministic. Probe: schema lint `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` per segment and normalised-collision set check.
5. **Precedence is flag > env > file > default, stated once and reported.** Rule: if a setting has a rung order that differs (ocx `lazy-mode` where env ranks below the project file), the variable's doc states the full ladder. Why: all surveyed tools share the default; deviations must be visible. Verify: read the reference page for each env var. CHECK CLASS: judgment. Heuristic "ladder statement": for each env var, find the sentence that places it relative to the flag and the config file; question: can the agent tell which of two conflicting values wins without running the tool?
6. **Offer a source report.** Rule: one command or JSON field per tool reports `{setting, value, source}` for env-backed settings, with `source` in `flag|env|file|default`. Why: grim `offline_source` is the proof of utility. Verify: run it with flag and env both set. CHECK CLASS: deterministic. Probe: black-box; `X_VAR=0 tool --x <cmd> --format json`, assert the reported source is `flag`; then unset the flag, assert `env`.
7. **Boolean env grammar is the closed set.** Rule: accept `1 true yes on` / `0 false no off`, ASCII case-insensitive; do not trim silently (ocx) or trim documented (grim), pick one and document; any other non-empty value fails loud (usage/config error, exit 78 where the language set uses it). Why: click silent-false and clap `FalseyValueParser` silent-true are opposite traps; measured: `y` and `banana` diverge between ocx and grim. Verify: run the probe table of section 6 for each boolean env var. CHECK CLASS: deterministic. Probe: for each env-backed boolean var V and each of `1 0 true false yes no on off "" banana`, run a cheap command that exposes the effect (or the source report of rule 6) and compare with the table; `banana` must exit non-zero with the var name in stderr.
8. **Empty means unset.** Rule: `VAR=` behaves exactly as `VAR` absent, for value, path and boolean vars; presence-class vars (`NO_COLOR`, `FORCE_COLOR`) are listed and documented as "any non-empty value". Why: `FOO=` from templated CI configs must not flip behaviour (pip warns it is not false). Verify: same probe with `""`. CHECK CLASS: deterministic. Probe: run once with `VAR=` and once with `VAR` unset; stdout and exit must be byte-identical (ignoring timing).
9. **A set-but-false env var must not trigger conflicts.** Rule: env-backed booleans are resolved to a value first; declarative `conflicts_with`/`requires` apply only to command-line presence, or the conflict check uses the resolved bool. Why: uv #3000. Verify: for each pair in a conflict group where one member has an env var, run `V=0 tool <other flag>`; must not report a conflict. CHECK CLASS: deterministic. Probe: from the `--help` dump pick every flag whose help says "Conflicts with"; set its env to the false literal and pass the partner; assert exit 0 on the usage layer.
10. **No double-negative booleans in the positive surface.** Rule: config key and primary env are positive; negative flag `--no-x` is sugar for `x=false`; `PREFIX_NO_X` is allowed only as a documented kill switch where truthy = disabled. Why: pip's `no-cache-dir = false`. Verify: grep keys and env names for `no[-_]`. CHECK CLASS: deterministic. Probe: schema key regex `(^|[-_.])no[-_]` must yield only entries in the allowlist (ocx `no-patches` is a per-package opt-out list, allowlisted with reason); env names `_NO_` must each have a "kill switch" tag in the table.
11. **No `no-` keys in config files.** Rule: a config file expresses a negation by `x = false`, never by `no-x = true`. Why: values `true/false` with a negative name need inversion by every reader, human and agent. Verify: as rule 10, schema key walk. CHECK CLASS: deterministic. Probe: schema walk emits keys matching `^no-`; non-empty result fails.
12. **List env vars declare their separator by type.** Rule: path lists use the OS path separator; identifier/enum lists use commas; whitespace only for tokens that cannot contain whitespace; the flag form is repeat; the help sentence names the separator. Why: three grammars (pip whitespace, cargo space, ocx path-sep) in the ecosystem. Verify: probe each list var with a two-element value in its documented separator and the wrong one. CHECK CLASS: deterministic. Probe: black-box; `V="a<sep>b" tool <cmd-that-echoes-resolved-list>` equals `--x a --x b`.
13. **Env flag pairs live in one table.** Rule: one data structure joins flag and env var (`ENV_FLAGS`); help text, docs and `cli.json` are generated from it; no hand-coded `std::env::var` fallback outside it. Why: grim 0 clap `env =` and ocx pre-table drift (`OCX_PATCHES`). Verify: grep. CHECK CLASS: deterministic. Probe: static source parse; count `env::var("PREFIX_...")` call sites outside the table module; expect 0 for flag-backed vars.
14. **Help states the env var for every env-backed flag, in a fixed phrase.** Rule: the flag's help ends with `[env: NAME]` or `Env: NAME.`; flags with no env state nothing. Why: help is the agent's only discovery path; grim 1/569, ocx 14 of 23. Verify: join `cli.json` env links against help rows. CHECK CLASS: deterministic. Probe: for each `(flag, env)` in the table, grep the flag's help block for the env name; report misses. Reverse check: any `PREFIX_[A-Z_]+` token in help whose var is not in the table.
15. **One name per setting; no second spelling.** Rule: no `FOO_DEFAULT_X` plus `FOO_X`; where a legacy alias exists it is a retired entry that errors naming the replacement (ocx `retired.rs:85-98`, exit 78) rather than a silent second source. Why: AWS `AWS_REGION` vs `AWS_DEFAULT_REGION` needs a documented precedence line forever. Verify: grep env names that normalise to the same flag. CHECK CLASS: deterministic. Probe: strip `DEFAULT_`, `_FILE`, `_DIR` suffix classes and look for two vars mapping to one flag.
16. **Same stem means same meaning.** Rule: if `PREFIX_X` exists beside `--x`, it sets that flag's value; a variable with a different meaning takes a different stem (grim `GRIM_CONFIG` is a telemetry list while `--config` is a file). Why: a derived name must be a correct name. Verify: read the two descriptions. CHECK CLASS: judgment. Heuristic "stem-twin read": for each flag/env pair with equal computed names, read both help sentences; question: does setting the var produce the same effect as passing the flag with that value?
17. **Env validation policy is uniform within a tool.** Rule: invalid boolean fails; invalid enum either fails everywhere or is ignored everywhere (ocx: boolean strict, `OCX_LAZY_MODE` lenient; one policy is better). Why: an agent otherwise cannot predict whether `FOO=typo` is an error. Verify: the section 6 probe applied to one enum var. CHECK CLASS: deterministic. Probe: for each env-backed enum var run with `banana`; assert exit equals the tool's boolean `banana` exit.
18. **Presence-class vars are listed and parsed separately.** Rule: `NO_COLOR`/`FORCE_COLOR` use "set and non-empty" semantics, never the boolean grammar; the boolean grammar never applies to them. Why: [no-color.org](https://no-color.org/): `NO_COLOR=0` still disables colour. Verify: code read. CHECK CLASS: deterministic. Probe: `NO_COLOR=0 tool <cmd>` output has no ANSI escape (`grep -c $'\x1b\['` = 0), and `NO_COLOR= tool <cmd>` is treated as unset.
19. **Document the exceptions in one file.** Rule: the exceptions list (`flag`, `env`, `reason`) is checked in beside the lint and each entry has a one-line reason (foreign convention, different meaning, legacy alias). Why: bounds judgment calls. Verify: file exists; every exception names a reason. CHECK CLASS: deterministic. Probe: lint config parse; entries without `reason` fail.

## AI-agent angle

When DESIGNING:
- Invents env names from prose, not from the flag (`GRIM_LOG` for `--log-level`, `OCX_SIGNING_KEY` for `--key`). Catch: rule 1 lint (computed-name check).
- Writes a negative env/config with a double negative (`NO_CACHE_DIR=false`). Catch: key/env regex `no[-_]` against the allowlist (rules 10-11).
- Copies another tool's boolean grammar (click: silent false; clap `FalseyValueParser`: unknown is true) into a tool that should be strict. Catch: the section 6 probe with `banana`.
- Uses clap `env` and `conflicts_with` together and reproduces uv #3000. Catch: rule 9 probe.
- Hand-codes `std::env::var` per flag instead of a table, so help never lists env (grim). Catch: rule 13 grep, rule 14 join.
- Parses `NO_COLOR` as a boolean (`NO_COLOR=0` -> colour). Catch: rule 18 probe.
- Treats `VAR=` as false or as a valid empty value. Catch: rule 8 probe.

When CALLING:
- Guesses `TOOL_FLAG_NAME` from a flag it saw; correct only if the tool follows rule 1, so the calling prompt should grep help for the var before using it. Catch: `tool --help | rg 'PREFIX_[A-Z_]+'` shows it exists.
- Sets `FOO=0` or `FOO=false` to "turn off" a presence var or a kill switch (`OCX_NO_CONFIG=0` is falsy and fine; `NO_COLOR=0` is not). Catch: read the var's doc line; if "any non-empty value" use `unset`, not `=0`.
- Assumes env beats the project file (it does not for `OCX_LAZY_MODE`). Catch: source-report field (rule 6) after the call.
- Passes `y`/`1 ` to a tool with a narrower set (grim: `y` false, ocx: ` 1` invalid). Catch: use `1`/`0` only, the intersection of every tool surveyed.
- Leaves an ambient poisoned env (`OCX_OFFLINE=banana`) while passing the flag; ocx still errors. Catch: env -i probe `env -i PATH=$PATH tool ...`.

## Contested / evolving

- **Case of the env prefix**: npm's `npm_config_` lowercase, case-insensitive; everyone else uppercase. Trend: uppercase, stable since 2020s; pydantic defaults to case-insensitive matching (as of the 2026 docs).
- **Strict vs lenient unknown boolean**: click (silent false), clap `FalseyValueParser` (unknown true), git (error), ocx (error), grim (silent false). Direction: strict, stated as the safer end for opt-out kill switches. Even ocx's telemetry gate comments that its truthy set is "Wider than the OpenTelemetry spec's `true`-only opt-out on purpose: it errs toward off" (`crates/ocx_telemetry/src/gate.rs:173`), i.e. the grammar is chosen by which error direction is safer, not by one rule. Evidence as of 2026-12.
- **Empty string**: pip says not false, git says false, npm says true, pydantic says opt-in `env_ignore_empty`, NO_COLOR says unset. No consensus; for a new tool, empty=unset is the only choice consistent with templated CI env (not documented as a standard anywhere I fetched).
- **Env on flag vs hand-coded**: clap's `env` feature gives automatic help and conflicts but triggers #3000-class bugs; ocx/uv teams moved to explicit resolution (ocx IC-20). Trend: resolve env in one layer, then validate, then show source.
- **Presence vs boolean for NO_COLOR/FORCE_COLOR**: the specs are presence-based ("regardless of its value") and widely implemented, yet many libraries parse `FORCE_COLOR=0` as off (Node-style); the force-color.org text says any non-empty value forces colour. Treat as contested; the colour order is owned by the language sets.
- **AWS dual region vars**: `AWS_REGION` (SDK) vs `AWS_DEFAULT_REGION` (CLI): era-specific, kept for compatibility; the page documents the precedence line. Not recommended for new tools.
- **Git style `GIT_CONFIG_COUNT/KEY/VALUE`**: a generic env injection for any config key avoids per-key env derivation entirely. Uncommon outside git; worth considering for a config-heavy tool, as of git 2.31+ (the fetched page does not state the version; unverified).
- **Info not verified**: clap's treatment of set-but-empty env vars (docs silent; the probe is cheap and should run per clap version), cargo's general bool/array env grammar (page says only integer, boolean, string and "some array" are supported).

## Sources

| URL | What it is | Date / era | Why worth reading |
|---|---|---|---|
| https://doc.rust-lang.org/cargo/reference/config.html | Cargo config reference (primary) | stable, 2026 | The canonical key-to-env rule ("`.` and `-` to `_`, uppercase"), the `--config` > env > file order, the "not supported" key list |
| https://pip.pypa.io/en/stable/topics/configuration/ | pip configuration (primary) | stable, 2026 | `PIP_<UPPER_LONG_NAME>`, the no-* double negative, "empty will not be treated as false", whitespace list env |
| https://docs.npmjs.com/cli/v10/using-npm/config | npm config (primary) | v10 docs | `npm_config_*`, valueless env = true, precedence ladder |
| https://docs.cloud.google.com/sdk/docs/properties | gcloud properties (primary) | 2026 (redirect from cloud.google.com) | `CLOUDSDK_<SECTION>_<PROPERTY>` mechanical join with flag > env > properties |
| https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-envvars.html | AWS CLI env vars (primary) | v2 | `AWS_REGION` vs `AWS_DEFAULT_REGION` precedence, env vs no flag, comma and pathsep lists |
| https://docs.rs/clap/latest/clap/struct.Arg.html | clap `Arg` docs (primary) | clap 4.6.x | `Arg::env`, `FalseyValueParser`, `hide_env`, value_delimiter on env |
| https://docs.rs/clap/latest/clap/_derive/index.html | clap derive reference (primary) | clap 4.x | `env` defaults to SCREAMING_SNAKE field name; `rename_all_env`; needs `env` feature |
| https://click.palletsprojects.com/en/stable/options/ | Click options (primary) | stable | Boolean env truthy/falsy list; unknown = false; whitespace split; File/Path pathsep |
| https://github.com/astral-sh/uv/issues/3000 | uv issue: `UV_SYSTEM_PYTHON=false` tripping `conflicts_with` | opened 2024, closed 2024-04-12 | Concrete env-trips-conflict failure and fix PR #3001 |
| https://no-color.org/ | NO_COLOR informal standard (primary) | proposed 2017, page updated 2026-12-10 | "present and not an empty string (regardless of its value)" presence class |
| https://force-color.org/ | FORCE_COLOR informal standard (primary) | 2020s | Same presence-class wording, mirror of NO_COLOR |
| https://git-scm.com/docs/git-config | git-config manual (primary) | git current | `--type=bool` literals (empty = false), section/key syntax, `GIT_CONFIG_COUNT/KEY_n/VALUE_n` |
| https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/ | pydantic-settings docs | 2026 | `env_nested_delimiter`, case-insensitive default, JSON for complex env, `env_ignore_empty` |
| /home/mherwig/dev/ocx-sh/ocx/crates/ocx_env/src/boolean.rs, crates/ocx_cli/src/app/env_flags.rs, crates/ocx_sdkgen/src/lint.rs | ocx source: boolean grammar, ENV_FLAGS table, lint C05 (local primary) | HEAD 2026-12 | The working derivation lint and boolean parser |
| /home/mherwig/dev/grimoire-rs/grimoire/src/env.rs, src/api/context_report.rs | grim source: `is_truthy`, `OfflineSource` (local primary) | grim 0.16.0 | The lenient boolean grammar and the "which layer won" field |
| /home/mherwig/dev/ocx-sh/grimoire-lore/.agents/research/clijson-audit/{ocx,grim}-argument-surface.md | Fleet audit dumps (local) | 2026-12 | The counts quoted in findings 4 and 12 |
