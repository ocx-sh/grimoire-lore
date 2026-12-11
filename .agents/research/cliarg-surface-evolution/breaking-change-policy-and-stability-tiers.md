---
title: "Breaking-change policy and stability tiers for a command-line argument surface"
topic: "Argument surface evolution and deprecation: what counts as a breaking change to commands, flags, operands, env vars and defaults; how unstable surface is marked and gated; how guidance cites tool versions"
agent: "research subagent (clijson program, cliarg-surface-evolution dive)"
model: "claude-sonnet-5-5"
date_researched: 2026-12-11
sources_count: 17
scope: |
  Covers: a closed classification table of argument-surface change kinds (breaking / additive / needs-review plus semver level),
  each row marked decidable-from-two-surface-dumps or not; stability tiers and how experimental surface is marked and gated;
  how a rule or skill cites a tool version. Evidence is measured on ocx 0.6.8 vs 0.7.0 golden, grim 0.16.0 vs 0.17.1, and the AWS CLI v2 catalogue.
  Not covered: deprecation mechanics (warning text, windows, alias plumbing; sibling dive), JSON report schema evolution
  (only touched where a CLI contract couples to it), exit-code table design (covered by the language rule sets).
---

# Breaking-change policy and stability tiers for a command-line argument surface

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [The surface is bigger than the flags](#f1)
   2. [What the primary sources call breaking](#f2)
   3. [The AWS CLI v2 catalogue as empirical evidence](#f3)
   4. [The ocx contract differ: a working closed taxonomy (G01-G15)](#f4)
   5. [Measured: ocx 0.6.8 vs 0.7.0](#f5)
   6. [Measured: grim 0.16.0 vs 0.17.1 and the hook-to-consent move](#f6)
   7. [Closed classification table](#f7)
   8. [Stability tiers and how experimental surface is marked and gated](#f8)
   9. [Measured: grim `--progress json`, marked but not gated](#f9)
   10. [Citing a tool version without drift](#f10)
3. [Normative guidance candidates](#normative)
4. [AI-agent angle](#agent)
5. [Contested / evolving](#contested)
6. [Sources](#sources)

## Summary

- The compatibility surface is every spelling a caller can type or read: command paths, long flags, short letters, aliases (hidden ones included), positional order and arity, defaults, choice sets, env vars, config keys, exit codes and the stdout/stderr contract. Hyrum's law says anything observable will be depended on.
- Removing or renaming any spelling is breaking; a rename is "remove and add" and the old name must keep working through a window (AIP-180).
- Changing a default is breaking, with no exception for "better defaults" (AIP-180; AWS CLI v2 shipped pager, base64, timestamp and S3 endpoint default changes as a major bump).
- A new required flag or operand, or an existing optional argument made required, is breaking. A new optional flag, new command, new choice value on an input, or new env var is additive.
- Removing a choice value is breaking; adding one is additive for inputs and needs-review for outputs (callers that switch on the value must have been told to tolerate unknown values).
- An exit-code change is breaking when a code is removed, renumbered, or its category changes; adding a new code that refines a previous catch-all is needs-review (AWS v2 added 252-254 and called it a documented change).
- A short-letter change or removal is breaking (G03 in ocx); help-text-only edits are additive unless they change a documented contract sentence, in which case they are needs-review.
- Two surface dumps decide 12 of 15 change kinds mechanically (ocx G01-G15 prove it). Changed meaning with an unchanged spelling (same flag, same type, different semantics) is not decidable from dumps; the dump must carry a version or hash field per command so a reviewer is forced to look.
- Semver level: post-1.0, breaking = major, additive = minor, help text only = patch. Pre-1.0, semver 2.0.0 allows anything in 0.y.z, so a repo must publish its own rule; the useful convention is breaking = minor bump, additive = patch (Cargo's reading).
- Experimental surface needs three markers at once: a visible help label, a gate a caller must act on deliberately (config key or flag), and a stated exemption in the stability document. A help label alone (grim `--progress json`) is not a gate.
- Cargo shows the safest asymmetry: CLI `-Z` flags hard-fail on stable, but the `[unstable]` config table is silently ignored on stable. A gate that is silently ignored is unsafe for agents that follow files literally.
- Do not let a stable element be deprecated in favour of a less stable one (Kubernetes Rule 5c, AIP-181 tier ordering).
- Cite tool versions as a minimum plus a probe, never as "latest" or as the installed version: "grim >= 0.17.0: `grim consent allow`; probe: `grim consent --help` exits 0". Guidance names the surface it needs, with an `introduced_in` and a re-verified date.
- Human-readable output may change; machine output (`--format json`, exit codes) may only grow (clig.dev, Heroku rule). Treat any parseable text that is not marked as plain as machine output for an agent caller.
- Env var meaning changes are invisible to a command-tree diff. ocx records them in `cli.json` fields and the commit subject; a gate must at minimum diff the env registry by name, type, choices and invalid-value behaviour (G13, G14).
- Every surface change that is breaking should be a `!` commit or equivalent signal so a changelog generator can pick it up; the ocx ledger holds 78 acknowledged breaks between baseline 0.6.8 and the 0.7.0 golden.

## Findings

### 1. The surface is bigger than the flags {#f1}

clig.dev lists "Subcommands, arguments, flags, configuration files, environment variables: these are all interfaces" and says changing any of them needs "a long, well-documented deprecation process" ([clig.dev future-proofing](https://clig.dev/#future-proofing)). It adds three design rules that shrink future breakage: keep changes additive (add a flag rather than change a flag), do not allow a catch-all default subcommand (it blocks ever adding a subcommand named like the catch-all's first argument), and do not accept arbitrary unambiguous prefixes of subcommands, since users will bake in `i` for `install` and block every other command starting with `i`. Explicit aliases are fine.

Hyrum's law states why this matters beyond what is documented: "all observable behaviors of your system will be depended on by somebody" ([hyrumslaw.com](https://www.hyrumslaw.com/)). For a CLI, observable behaviour includes the hidden alias. AWS CLI v1 had hidden aliases such as `s-3-bucket` for `s3-bucket`, produced by a word-splitting bug; they were removed in v2 and listed in the migration guide ([AWS CLI v2 migration](https://docs.aws.amazon.com/cli/latest/userguide/cliv2-migration-changes.html)). A caller who copied one of them had a script that broke in a major release, the only place the break was acceptable.

The surface for this program is therefore: commands (path + aliases), flags (long, short, aliases, hidden or visible, arity, value type, choices, default, requires/conflicts, global scope), operands (position, arity, required), env vars (name, type, choices, invalid-value behaviour, secret), exit codes, and the output-mode contract of each command (see ocx G12).

### 2. What the primary sources call breaking {#f2}

**AIP-180** (Google API compatibility), same-major rules: new components, fields, enums and enum values are allowed; removing or renaming is not ("Renaming is semantically equivalent to remove and add"); "New required fields must not be added to existing request messages"; field types must not change; and changing a default "is considered breaking and must not be done" ([AIP-180](https://google.aip.dev/180)). It also forbids changing the default serialization: adding a field to output that was previously omitted at its default. For response enums, adding a value is allowed but "should document this" and callers need caution.

**AIP-181** defines three tiers: alpha (users "must be tolerant of change", no stability), beta (complete and public, backward-incompatible changes only after a deprecation period "defined at the time of being marked beta", about 90 days suggested, time-boxed), stable (no breaking changes within a major version; an in-place breaking change must be treated "with equal or greater gravity as creating a new major version") ([AIP-181](https://google.aip.dev/181)).

**GitHub REST API versioning** gives a concrete list that maps onto flags directly: breaking = removing an operation, removing or renaming a parameter, adding a new required parameter, changing a parameter or response field type, removing enum values; non-breaking = adding an operation, an optional parameter, a response field or an enum value; versions supported 24 months after a successor ([GitHub API versions](https://docs.github.com/en/rest/about-the-rest-api/api-versions)).

**Semver 2.0.0**: software must declare a public API; 0.y.z "is for initial development" and "anything may change at any time"; adding a deprecation requires at least a minor bump; a pre-release marks instability ([semver 2.0.0](https://semver.org/spec/v2.0.0.html)). Semver says nothing about what a CLI's public API is. A repo must declare it. Cargo's own semver chapter adds a useful third bucket, "possibly-breaking", for changes that some projects count as major and some as minor, and says its impact "should be considered carefully" ([Cargo SemVer compatibility](https://doc.rust-lang.org/cargo/reference/semver.html)). That bucket is exactly the needs-review column used below.

**Heroku CLI style guide**: commands should not "change their inputs and stdout after general availability in ways that will break current scripts. Generally this means additional information is OK, but modifying existing output is problematic" ([Heroku CLI style guide](https://devcenter.heroku.com/articles/cli-style-guide)). The guide itself lists `heroku fork` losing its positional app name for `--from`/`--to` as a past break it regrets. clig.dev agrees: "Changing output for humans is usually OK", with `--plain` or `--json` as the stable channel.

### 3. The AWS CLI v2 migration page as the empirical catalogue {#f3}

The page lists 17 behavioural changes shipped as one major bump ([AWS CLI v2 migration](https://docs.aws.amazon.com/cli/latest/userguide/cliv2-migration-changes.html)). Each maps to a change kind:

| v2 change | Change kind | Escape hatch provided |
|---|---|---|
| Pager used for all output by default (`less`/`more`) | default changed (output channel) | `--no-cli-pager`, `AWS_PAGER=""`, `cli_pager=` ([pagination](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-pagination.html)) |
| Binary params are base64 strings by default | default changed (value syntax) | `--cli-binary-format`, `cli_binary_format` |
| Timestamps standardised to ISO 8601 | output format changed | `cli_timestamp_format = wire` |
| Hidden aliases removed (21 table rows) | alias removed | none; use the documented spelling |
| `http://` `https://` URL params no longer fetched | value syntax semantics changed | `curl` then `file://` |
| `ecr get-login` removed for `get-login-password` | command removed, replaced | none (v1 keeps it) |
| Empty CloudFormation changeset exits 0 | exit-code semantic changed | `--fail-on-empty-changeset` |
| S3 `us-east-1` uses regional endpoint; STS regional endpoints default | default changed | `aws-global`, setting |
| More consistent return codes plus new 252, 253, 254 | exit codes added/changed | read the returncodes table |
| Pagination off regardless of how params are given | behaviour consistency fix | none |
| CRC64NVME checksum by default for S3 uploads (v2 2.23.0+) | default changed | `--checksum-algorithm` |
| Plugins "completely provisional", no guarantee | declared experimental | pin the version |
| `api_versions` config, Sigv2 signing removed | config key removed | none |

Two lessons carry over. First, most were defaults, not removals: a script that never passed a flag broke. Second, every default change shipped with a flag or setting that restores the old behaviour, and the page names it. The exit-code table from the returncodes page is the target state: 0, 1 (S3 only), 2 (parse failure; S3 skipped files), 130, 252 (invalid syntax), 253 (invalid environment), 254 (service error), 255 (generic) ([AWS return codes](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-returncodes.html)). Note v2 gave code 2 two meanings by command, which is a design smell this program's exit-code rule sets already avoid.

AWS applied a major bump (v1 to v2) to ship all of this. No source reviewed ships a default change in a minor.

### 4. The ocx contract differ: a working closed taxonomy (G01-G15) {#f4}

ocx already implements the thing FAM-GATE/compat-differs must implement. The differ lives in `crates/ocx_sdkgen/src/compat.rs` and classifies findings between a `baseline/cli.json` and the current golden. Measured codes (quoted from the source, `compat.rs` lines 43-57):

| Code | Meaning |
|---|---|
| G01 | command removed, or hidden without a deprecation |
| G02 | long flag removed or renamed outside a deprecation window |
| G03 | short letter removed or changed |
| G04 | required argument added, or an argument became required |
| G05 | choice removed |
| G06 | value type changed |
| G07 | positional order, narrowed arity, or last/trailing/terminator semantics changed |
| G08 | flag no longer global |
| G09 | default changed |
| G10 | requires or conflicts added, or a group made required |
| G11 | `require_equals` turned on, or `allow_hyphen_values` turned off |
| G12 | output mode removed or changed |
| G13 | public env variable removed or renamed without a retirement window |
| G14 | public env value type changed, choice removed, or invalid values now refused |
| G15 | `stdin_secret` changed |

Companion codes: R01 exit code removed or renumbered, R02 exit code category changed, R03 slug removed or its exit code changed, D01 description changed (needs a `doc` or `semantic` entry). Per the ADR, an additive change (new command, new optional flag, widened input constraint, new public env, new enum value) needs no ledger entry and no bump; a breaking finding needs a ledger entry and bumps the affected command's version by one; a description change is a ledger line `doc` (no bump) or `semantic` (bump) ([ocx interface-contract ADR](/home/mherwig/dev/ocx-sh/ocx/.claude/artifacts/adr_ocx_interface_contract.md), local file read 2026-12-11).

Two findings from the ADR matter for the table below:

- G10 is broader than people expect. Ledger entries show it firing for "`--output` now also conflicts with the new `--dependencies`" and the author wrote "no existing invocation is affected". The differ flags first and a human downgrades with a reason; that is the needs-review pattern. The ledger records these as `G10` with a reason, rather than letting the differ guess.
- Env var meaning changes are not gated. Owner decision of 2026-11-23: "a change in meaning of an `OCX_*` variable is recorded in `cli.json` and in the commit subject, not in the ledger", because a variable has no version to bump. The differ checks only G13 and G14; it does not check `accepts_reference`, `secret`, `propagation`, `summary`, or an added choice. This is a recorded gap and the ADR states revisit triggers.
- Retirement rule for env: "within a rename window the old name warns once (name only) and is honoured; after the removal release it exits 78 naming the replacement; never silently ignored. A polarity change never rides an alias".

### 5. Measured: ocx 0.6.8 vs 0.7.0 {#f5}

Measurements from the fleet audit (`clijson-audit/ocx-argument-surface.md`, M1, M2, M13) and my own reads of the ledger:

| Item | Measured |
|---|---|
| Installed `ocx` (`ocx version`) | 0.6.8; 74 commands, 345 flags |
| Golden `cli.json` at HEAD fae8ca750 (v0.7.0 pre-release, 152 commits after v0.6.8) | 88 command nodes, 437 flag instances, 504 args, 154 env entries |
| Delta | +10 commands (plus the removed `run`, `package info`, `package describe`), flags removed 25, added 83 |
| `ledger.toml` | 574 lines; 78 acknowledged breaks (`grep -c '^\[\['`) |
| Ledger rule histogram (`rule =`) | 46 `doc`, 16 `semantic`, 7 `G10`, 3 `B05`, 1 each of `G02`, `G04`, `G09`, `G13`, `G14`, `B02` |
| Ledger documents | `cli` 28, `reports` 25, `errors` 25 |

Reading the CLI-side entries:

- The single `G02` removal is a hidden flag, `--package` on one command ("the hidden `--package` flag, never published as deprecated, is removed; the package positional replaces it"), which also produced a paired `G04` ("the package positional is required now that the hidden `--package` flag ... is removed"). A removal of an alternate spelling plus a required-operand change are two findings from one edit. A classifier must emit both.
- `G09` default changed: "`--platform` no longer defaults to `any`: a `config.v2` document has no platform, so the flag now needs `--legacy-package`" together with a `G10` for the new requirement. That is a default change and a new requires edge in one commit.
- `G14`: `OCX_CONFIG` "is now a path list ... instead of one path; a value holding the separator is split into several files". A type widening of an env var that still counts as breaking, because a value holding the separator changes meaning.
- `G13`: `OCX_GLOBAL` "withdrawn in favour of the `--global` flag ... a set value is ignored". The ADR's own retirement rule says never silently ignore, so this row shows the rule and the shipped behaviour were reconciled by ledger entry, not by code.
- 46 of 78 entries are `doc`: description rewording that the differ must see but does not bump. The cost of making help text part of the contract is 59% of the ledger. That argues for a separate `doc` class below, not a ban.

The measured count of hidden or removed items that never printed a warning is in the audit: none of ocx's retired spellings warn and proceed in the grim analysis; ocx env names warn once within a window by ADR.

### 6. Measured: grim 0.16.0 vs 0.17.1 {#f6}

Commands run: `grim --version` printed `grim 0.16.0` (the lore toolchain binary). The audit (`clijson-audit/grim-argument-surface.md`) compared that binary with a 0.17.1-dev build:

- 0.16.0: `grim hook {list, allow, revoke}` with `hook` carrying `[alias: consent]`; 44 nodes; 569 flag rows.
- 0.17.1-dev: top-level `consent {allow, revoke}` (45 nodes), `hook` only `list`; 579 flag rows. `hook allow`, `hook revoke`, `hook deny`, `consent list` remain as hidden subcommands that "accept and ignore args, exit 64 naming the new command, delete with 1.0.0" (hook.rs:48-53, consent.rs:40-51).
- Consequence for guidance: the grim docs already teach `grim consent allow` (`commands.md` "Through 0.17.1 these were `grim hook allow` and `grim hook revoke`"), while the binary an agent will probably have installed (0.16.0) rejects the new spelling. Guidance written from the docs is wrong for the installed binary for a window of at least one minor.
- Classification under the table below: an alias that became its own command, with the old spelling now hidden and erroring (exit 64 plus the replacement name), is G01-equivalent (command hidden) and breaking. grim handles it correctly by policy, but the removal is not a warn-and-proceed path; scripts break at once, not after a window.

grim's stability document is the best in-fleet statement of tiers. Quote: "Breaking any guarantee below is a major-version change, not a minor one", with a "Frozen at 1.0" table (CLI surface: "Subcommand names, arguments, flags ... and the documented exit codes") and an "Unstable: may change in any minor" section that names the exceptions ([grim stability.md](/home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/stability.md), local read 2026-12-11).

### 7. Closed classification table {#f7}

Column "Decide from two dumps" means a script can classify from two `--help`-walk or `cli.json`-style surface dumps (old and new) without executing the tool. "Y" = decidable, "P" = decidable only if the dump carries the field named, "N" = needs a human; the reason is given. Semver level is for a project at or past 1.0; pre-1.0 apply the shift in rule 14 (breaking: minor, additive: patch).

| # | Change kind | Class | Semver (>=1.0) | Decide from two dumps |
|---|---|---|---|---|
| 1 | Command removed | breaking | major | Y: path in old, not in new (ocx G01) |
| 2 | Command renamed, old name kept as working alias for a window | additive for callers; needs-review for window | minor | Y: new path appears; old path now `alias`/`hidden` flag |
| 3 | Command renamed, old name hidden and erroring (grim `hook allow`) | breaking | major | Y: old path `hidden=true` and exit != 0; need the "erroring" field, else P |
| 4 | New command added | additive | minor | Y |
| 5 | Command moved under a new parent (path change) | breaking (same as rename, row 3) | major | Y as remove+add; pairing needs a hint, so report both |
| 6 | Alias removed (hidden or visible) | breaking | major | P: dump must list aliases, including hidden ones (AWS v2 hidden-alias removal, clap `Arg::alias` is hidden) |
| 7 | Long flag removed | breaking | major | Y (G02) |
| 8 | Long flag renamed, old spelling kept as alias | additive | minor | Y: new name present, old in `aliases` |
| 9 | Long flag renamed, old dropped | breaking | major | Y (G02) |
| 10 | New optional flag | additive | minor | Y |
| 11 | New flag with `requires`/`conflicts` edge to existing flags | needs-review (G10 fires on conflicts with existing; breaks only if some existing invocation uses both) | minor if reviewed safe | Y detects, N decides: ocx ledger shows 6 of 7 G10 entries downgraded "no existing invocation is affected" |
| 12 | New required flag or operand (any argument newly required, or existing optional made required) | breaking | major | Y (G04) |
| 13 | New optional operand appended after existing operands | additive | minor | Y: trailing position, `required=false` |
| 14 | Operand order changed, arity narrowed, or `--`/trailing semantics changed | breaking | major | Y (G07) |
| 15 | Operand arity widened (one to many) | additive | minor | Y |
| 16 | Short letter removed | breaking | major | Y (G03) |
| 17 | Short letter reassigned to a different flag | breaking (silent misbehaviour; worse than removal) | major | Y (G03: same letter, different long name) |
| 18 | Short letter added | additive | minor | Y |
| 19 | Value type narrowed (int to enum, string to path-must-exist), or changed | breaking | major | P: dump needs `value_type` (G06) |
| 20 | Value type widened (accepts a superset) | additive | minor | P: needs type lattice; else needs-review |
| 21 | Choice value removed (enum input) | breaking | major | Y (G05) |
| 22 | Choice value added (enum input) | additive | minor | Y |
| 23 | Choice value added to a flag whose value the tool also emits (enum in output) | needs-review (additive only if the stability doc says consumers must tolerate unknown values; ocx enum policy) | minor | Y detects; N decides |
| 24 | Default value changed | breaking | major | P: dump needs `default` (G09) |
| 25 | Default added where none existed, behaviour of omission unchanged | additive | minor | N: not provable from dumps |
| 26 | `require_equals` turned on, `allow_hyphen_values` turned off | breaking | major | P (G11) |
| 27 | Flag no longer global / global flag position changed | breaking | major | P: dump needs `global` (G08) |
| 28 | Flag made hidden (still works, undocumented) | needs-review | patch | Y detects (`hidden` false to true); decision depends on whether a deprecation notice was published |
| 29 | Flag/command behaviour changed with identical spelling and type | breaking if observable | major | N: invisible to dumps; require a per-command version field or a changelog `!` line |
| 30 | Env var removed or renamed outside a window | breaking | major | Y (G13) |
| 31 | Env var renamed with old honoured plus warning for a window | additive | minor | P: needs a `retired`/`aliases` registry |
| 32 | Env var type changed, choice removed, invalid values now refused | breaking | major | P (G14) |
| 33 | Env var added | additive | minor | Y |
| 34 | Env var meaning changed, spelling unchanged | breaking | major | N for most; P for `accepts_reference`, `secret`, `propagation` if dumped (ocx gap) |
| 35 | Exit code removed or renumbered | breaking | major | P: dump needs the exit-code registry (ocx R01) |
| 36 | Exit-code category changed (retryable to terminal; usage to runtime) | breaking | major | P (R02) |
| 37 | New exit code added, refining an existing catch-all (255 to 254) | needs-review (breaking for `case`/`if` scripts that tested the catch-all) | minor | P (registry diff) |
| 38 | New exit code added for a new command or new condition | additive | minor | P |
| 39 | Success/failure semantics changed for a condition with the same code (AWS empty changeset: fail to 0) | breaking | major | N: behaviour, not dumpable |
| 40 | Output mode removed or changed (json report to text) | breaking | major | P: dump needs per-command `output_mode` (G12) |
| 41 | Stdout machine output: field/key removed or type changed | breaking | major | P: needs the JSON schema diff (sibling dive on JSON evolution) |
| 42 | Stdout machine output: field added | additive | minor | P |
| 43 | Human-readable output text changed | additive (clig.dev: "usually OK") | patch | N: free text; tool must declare which stream is machine output |
| 44 | Help text changed, same grammar | additive | patch | Y detects (D01); N for whether it rewords a contract sentence |
| 45 | Help text changed in a sentence that states a rule (default, range, unit) | needs-review | patch or major per content | Y detects, N decides; ocx files these as `doc` (46) or `semantic` (16) |
| 46 | Pager, colour, progress or interactivity default changed on a TTY | needs-review: breaking for humans' muscle memory, not for pipes if only applied when stdout is a TTY | minor | N: depends on TTY gating (AWS v2 pager applied even to output piped? the page says "all output") |
| 47 | Config-file key removed or renamed | breaking | major | P: needs config schema dump |
| 48 | Precedence order between flag, env, config changed | breaking | major | N: behaviour; require a documented table and a version bump |
| 49 | Flag or command promoted from experimental to stable (label removed) | additive | minor | Y: label or gate field changed |
| 50 | Anything under an experimental label or gate | exempt: may change in any minor (needs the stability doc to say so) | patch or minor | Y: dump carries `stability` field per node |

The 50-row list is the closed vocabulary. Rows 1-24, 26-28, 30, 32-33 and 44 can be decided mechanically if the surface dump carries: command path, aliases, hidden flag, args with long, short, aliases, required, default, value type, choices, arity, position, global, requires/conflicts, plus the env registry. That means the dump format, not the differ, is the limiting factor. ocx's `cli.json` carries all of those; a plain `--help` walk (no machine dump) cannot see aliases of hidden args, types, defaults in some tools, `requires`/`conflicts` or exit codes, so a help-walk differ decides only rows 1, 4, 7, 9, 10, 12 (partly), 16, 18, 21, 22, 33 and 44 (detect only).

**Needs-review rule:** a row marked needs-review must be resolved in the change record by a one-line reason, as the ocx ledger does (`reason = "no existing invocation is affected"`), never by silence. A stale entry (reason with no finding) should fail too, as in ocx.

### 8. Stability tiers and how experimental surface is marked and gated {#f8}

Practice across the sources:

| System | Tiers | Mark | Gate | Post-deprecation guarantee |
|---|---|---|---|---|
| Cargo | stable / nightly-only | CLI flag listed only in the Unstable Book; `-Z` flags | `-Z unstable-options` for new CLI flags and subcommands; `cargo-features` key in `Cargo.toml`; `-Z <flag>`; `[unstable]` table in config; `-Zallow-features=` allowlist | none for unstable ([Cargo unstable](https://doc.rust-lang.org/cargo/reference/unstable.html)) |
| Kubernetes | alpha / beta / GA (GA unless a flag is "explicitly prefixed or documented as alpha or beta") | prefix or doc | feature gate, `kubectl alpha` command group (described as features "not enabled in clusters by default" in the kubectl command table; currently `kubectl alpha kuberc`) | CLI: GA 12 months or 2 releases; beta 3 months or 1 release; alpha 0; deprecated CLI elements "must emit warnings" (Rule 6); no deprecation in favour of a less stable element (Rule 5c) ([K8s deprecation policy](https://kubernetes.io/docs/reference/using-api/deprecation-policy/)) |
| Google AIP-181 | alpha / beta / stable | version suffix (`v1alpha`, `v1beta`) | allowlisted users for alpha (beta must not be allowlisted) | beta: period set when marked beta, ~90 days; stable: none until next major |
| AWS CLI v2 | plugin interface "completely provisional" | prose | enable a `[plugins]` section in `~/.aws/config` | "no guarantees" |
| grim 0.17.x | frozen at 1.0 / unstable | help label "(experimental)", docs "Hooks (experimental)" | `[options.experimental] hooks|settings|native_keys` in config, plus workspace consent | "may change in any minor" |
| ocx 0.7.0 | contract documents gated by baseline; hidden `launcher` commands (3) | `hide = true` | none beyond hidden | breaking findings need a ledger entry |

The asymmetry in Cargo is the key design lesson. A CLI `-Z` flag is rejected on stable (a loud failure). The `[unstable]` config table "is ignored by stable": "stable Cargo will silently ignore the unstable option" for some keys and "only emits an unknown config warning" for others ([Cargo unstable](https://doc.rust-lang.org/cargo/reference/unstable.html)). A file-based gate therefore silently changes behaviour between channels. For this program: a gate in a config file must produce an error or a warning on the channel that does not honour it, and the gate state should be visible in `--version --verbose` or equivalent.

kubectl keeps the gated group as a place name (`kubectl alpha ...`). The place is itself the label, and moving a command out of `alpha` is the promotion event; the old `alpha` path then follows the deprecation row for the tier it had (alpha: 0 releases). The `kubectl alpha` page 404'd on one URL; the group and its single current subcommand `kubectl alpha kuberc` were confirmed through the kubectl reference search result ([kubectl reference](https://kubernetes.io/docs/reference/kubectl/_print), not directly fetched; treat the membership as era-specific to Kubernetes v1.33-v1.35 documentation).

Hidden is not a stability tier. A `hide = true` argument still works and is still called by anyone who saw it. clap's own docs call an alias "a hidden long flag" ([clap `Arg`](https://docs.rs/clap/latest/clap/struct.Arg.html)). ocx's `--package` was a hidden flag "never published as deprecated"; removing it needed G02 and G04 ledger entries anyway.

Recommended mapping for this fleet (three tiers, each with an explicit mark and gate):

| Tier | Mark | Gate | Change policy |
|---|---|---|---|
| stable | none | none | table in section 7 applies; breaking only on major |
| experimental | `(experimental)` first word of the help line of every node, and an entry in the stability doc | a config key `[options.experimental] <name>` or an env var `<TOOL>_EXPERIMENTAL=<name>` that errors (exit 64 or 78) naming the key when unset | any minor may change; changes listed in the changelog |
| hidden / internal | `hide = true`, never in docs | none; not a promise | may disappear any release; callers must not use it |

### 9. Measured: grim `--progress json`, marked but not gated {#f9}

Commands: `grim --help` output contains, for `--progress`, "Progress rendering for long-running passes (experimental): `auto` = tty-gated stderr bar, `json` = NDJSON events on stderr, `none` = silent" with `[default: auto]`; `grim --progress json --help` exits 0. The stability doc says: "NDJSON progress events (`--progress json`) stay **experimental through 1.0**, deliberately. The event shapes evolve additively ... but the surface itself is not frozen by the 1.0 release ... Anything you script against it today may move" ([grim stability.md](/home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/stability.md), lines 690-697).

Findings:
1. The marker is the word "experimental" inside a help sentence. It sits in the middle of a one-line description, after the flag name, on a flag that is `global = true` on all 44 nodes. An agent that takes the flag from `--help` and uses it sees one word of warning.
2. There is no gate. Compare grim's own hook/settings/mod kinds, which require `[options.experimental] <kind>` plus workspace consent. The same project uses two different mechanisms for "experimental".
3. The frozen table says CLI surface "flags" are frozen at 1.0, and the "Four exceptions sit inside these rows" paragraph names hooks, settings, mods and telemetry; `--progress json` is a fifth item listed lower in the Unstable section. A reader of the top of the page sees four exceptions, not five.
4. A mechanical check can find all three defects from a `--help` walk: help line contains `experimental` but no gate key named; stability doc exception count not equal to the list; the flag exists with value `json` under a `global` flag.

### 10. Citing a tool version without drift {#f10}

Evidence that drift is the normal case:

- grim 0.16.0 installed vs 0.17.1 docs: the docs teach `consent allow` and the binary rejects it (section 6).
- ocx 0.6.8 installed vs 0.7.0 golden: 10 fewer commands, 83 flags added, the `run` command removed (section 5).
- Cargo's unstable book itself records version-pinned events: `lockfile-path` stabilised in Rust 1.97.0; `build-dir-new-layout` stabilised in 1.100.0; `update-breaking` removed in 1.99-nightly ([Cargo unstable](https://doc.rust-lang.org/cargo/reference/unstable.html)). These dates give a pattern for how to cite: feature name, event, version.
- git's own manual carries a "Changes in the git-switch manual" table keyed by version and date (2.23.0, 2019-08-16, to 2.55.0, 2026-06-29), which shows the per-page changelog pattern ([git-switch](https://git-scm.com/docs/git-switch)).

Citation convention for rules and skills in this catalog (to be adopted, one line each):

1. Name the surface, not the binary: "`grim consent allow` (introduced in 0.17.1)". Never write "the current grim".
2. Give a minimum version as `>= X.Y.Z` plus a probe that proves presence, since versions lie across dev builds (grim 0.17.1-22-g9d4f4462 self-reports 0.17.1): `grim consent --help >/dev/null 2>&1`.
3. When the old and new spelling coexist for a window, state both with the version boundary: "`grim hook allow` through 0.16.x; `grim consent allow` from 0.17.1".
4. Carry a `verified: 2026-12-11 against grim 0.17.1` stamp on rule text that quotes a flag, so a reviewer can find stale rules by date.
5. Prefer instructing the agent to probe (`<tool> <cmd> --help`) over copying the flag set into the rule; copy only the stable spine.
6. Pre-1.0 tools get a banner: "0.y.z; any minor may break (semver 2.0.0 item 4)".

## Normative guidance candidates

1. **Rule: keep a machine-readable surface dump and diff it on every release.** The dump has, per command: path, aliases (hidden flagged), args (long, short, aliases, hidden, required, default, value type, choices, arity, position, global, requires, conflicts), exit-code registry, env registry, output mode. Rationale: a help walk cannot see half the contract. Verify: the repo contains a checked-in dump and a test that regenerates and byte-compares it. CHECK CLASS: deterministic. Probe: surface dump + schema diff. Algorithm: generate `dump.json` from the binary (clap `Command::get_arguments()` walk or `--help` walk); compare with `baseline/dump.json` committed at the last tag; any diff not covered by an entry in a change ledger fails CI.

2. **Rule: classify every surface diff with the closed table (section 7), never ad hoc.** A diff with a row-1 to row-50 label gets the listed class and semver level; a label of needs-review requires a one-line reason in a ledger. Rationale: ocx's 78 acknowledged breaks show hand classification works only when each entry names a code. Verify: each ledger or changelog entry carries a code from the table and a reason; a stale entry (no matching finding) fails. CHECK CLASS: deterministic. Probe: schema diff. Algorithm: diff old and new dump into findings `(code, pointer)`; read the ledger of `(code, pointer, reason)`; fail on a finding without an entry, an entry without a finding (except `semantic`), and a bump (version field) without an entry.

3. **Rule: removing or renaming a command, flag, short letter, alias or env var is breaking and needs a major bump (or minor pre-1.0), unless the old spelling stays as a working alias for the documented window.** Rationale: AIP-180 "Renaming is semantically equivalent to remove and add". Verify: in old dump, every long/short/alias/command path/env name appears in the new dump as a visible or hidden spelling, or is in a `retired` registry with a `removed_in` version. CHECK CLASS: deterministic. Probe: surface dump diff. Algorithm: `old_spellings - new_spellings - retired_names` must be empty on a non-major release.

4. **Rule: a short letter must never be reassigned.** Even after a removal window, a letter that meant X must not mean Y in any later release of the same major line. Rationale: a reassigned letter turns an error into silent wrong behaviour, worse than removal (table row 17). Verify: for each letter in old dump, new dump either has the same long name or no use of the letter. CHECK CLASS: deterministic. Probe: dump diff. Algorithm: map `(command_path, short)` to long name in both dumps; any key present in both with different long names fails.

5. **Rule: a new required flag or operand, or an optional one made required, is breaking; add new input as optional with the old behaviour as the default.** Rationale: AIP-180, GitHub API versions list "Adding a new required parameter". Verify: dump diff shows no arg with `required=true` that was absent or `required=false`. CHECK CLASS: deterministic. Probe: dump diff (ocx G04). Algorithm: for each arg key in both dumps, `old.required == false and new.required == true` fails; for each arg only in new, `new.required` fails unless the command is new. Also fails for an operand added before an existing one (position shift, G07).

6. **Rule: never change a default value in a minor or patch release.** If the new default is better, add the new behaviour behind an opt-in flag and flip it in the next major with the old behaviour available as a flag, as AWS v2 did (`--no-cli-pager`, `--cli-binary-format`, `--fail-on-empty-changeset`). Rationale: AIP-180 "considered breaking and must not be done"; AWS v2 shipped 7 default changes in one major. Verify: dump diff shows no `default` change on non-major releases; for a major, the changelog lists each default and the restoring switch. CHECK CLASS: deterministic. Probe: dump diff (G09). Algorithm: compare `default` field per arg and per env var; a difference outside a major bump fails.

7. **Rule: removing a choice value from an input enum is breaking; adding a value to an input enum is additive; adding a value to an enum the tool emits is additive only if the stability document states consumers must tolerate unknown values.** Rationale: ocx enum policy; AIP-180 response-enum caution; GitHub lists removing enum values as breaking. Verify: dump diff for choices; for emitted enums, grep the stability doc for the tolerance sentence. CHECK CLASS: deterministic for removal (G05); judgment for the tolerance statement. Judgment heuristic: "Does the doc tell a caller what to do on an unknown value, and is the safe default failure?" 

8. **Rule: the exit-code table is part of the contract; never renumber, remove or change the category of a code; a new code that splits an existing one is needs-review.** Rationale: AWS v2 introduced 252-254 and documented them; scripts using `case $?` break. Verify: exit-code registry diff. CHECK CLASS: deterministic. Probe: registry diff (ocx R01, R02). Algorithm: `old_codes - new_codes` must be empty; for each code in both, category equal; new codes whose parent is an existing catch-all (255, 1) get a ledger reason.

9. **Rule: an env var rename keeps the old name working and warning once, naming the replacement, for a stated window; after the window the old name exits non-zero naming the replacement; never silently ignore. A change of polarity or meaning never rides an alias: retire the old name to an error at once.** Rationale: ocx env contract ("never silently ignored", exit 78); clig.dev warn-before-break. Verify: dump `retired` registry has `{old, new, removed_in}`; a probe `OLD=1 tool --version` produces the warning or error. CHECK CLASS: deterministic. Probe: binary probe + registry diff. Algorithm: for each retired name, run `env OLD=x tool <cmd>` and check stderr names the replacement and (after the window) exit code is the config-error code.

10. **Rule: a help-text change that restates a default, a range, a unit, an exit code or a required-ness is a contract change; one that only rewords is not.** Rationale: ocx 46 `doc` and 16 `semantic` ledger entries show the split is needed and happens often. Verify: reviewer reads the diff of help lines. CHECK CLASS: judgment. Heuristic: "Would a caller who read only the old sentence do something different after the new one?" yes = `semantic` (bump), no = `doc`. Detect step is deterministic (diff of help strings; D01).

11. **Rule: human-readable output may change in any release; anything a script is told to parse (`--format json`, `--json`, `--plain`, exit codes, machine-readable stderr events) may only grow.** Rationale: clig.dev and Heroku. Verify: the docs name the stable channel per command; a sample diff on JSON output against a schema shows only additions. CHECK CLASS: deterministic for the JSON half. Probe: JSON schema diff. Algorithm: validate old sample against new schema and new sample against old schema with unknown properties allowed; removed required property or changed type fails.

12. **Rule: every experimental flag, command or artifact kind carries three markers: `(experimental)` as the first token of its help line, a gate that errors when unset (config key `[options.experimental] <name>` or env `<TOOL>_EXPERIMENTAL`), and a named entry in the stability doc.** Rationale: grim `--progress json` has only the help word; Cargo's file-gate is silent on stable. Verify: walk help for the word `experimental`; for each hit, check a gate key exists in the config schema and the stability doc names it. CHECK CLASS: deterministic. Probe: binary `--help` walk + grep. Algorithm: `grep -il experimental` over every node's help; for each node, assert the config schema has `options.experimental.<name>` and `grep -F '<name>' STABILITY.md`; also run the node without the gate and assert a non-zero exit naming the key. (A gate that merely warns fails the third assertion.)

13. **Rule: a config-file gate for unstable behaviour must fail or warn on every build that does not honour it.** Rationale: Cargo's `[unstable]` is silently ignored on stable, so one file means different behaviour per channel. Verify: probe a build without the feature with the config set. CHECK CLASS: deterministic. Probe: binary run. Algorithm: write a config with the gate key, run `tool <cmd>` on the stable build, require non-zero exit or a stderr line containing the key name.

14. **Rule: publish a version policy in the stability document: post-1.0, breaking = major, additive = minor, help/docs only = patch; pre-1.0, breaking = minor, additive and fixes = patch.** State it, because semver 2.0.0 item 4 says anything may change in 0.y.z and gives no rule. Rationale: callers need to know whether `^0.7` is safe. Verify: grep the stability doc for a table with these four rows and a pre-1.0 clause. CHECK CLASS: deterministic. Probe: grep. Algorithm: `grep -E '(breaking|major)' STABILITY.md` and the presence of the strings "0." and "minor" in one paragraph; for the release gate, compare the bump (old tag vs new tag) with the highest class in the finding list: finding class breaking requires major (or minor pre-1.0).

15. **Rule: never deprecate a stable element in favour of a less stable one.** Rationale: Kubernetes Rule 5c. Verify: for each retired or deprecated entry, its replacement node has `stability >= old.stability`. CHECK CLASS: deterministic. Probe: dump with a `stability` field per node (`stable|experimental|hidden`). Algorithm: for each `(old, new)` pair in the retired registry, rank `stable > experimental > hidden`, fail if `rank(new) < rank(old)`.

16. **Rule: when a project cites a tool version in a rule or skill, cite the surface plus `>= version` plus a probe command, and carry a `verified` date.** Rationale: grim 0.16.0 installed vs docs teaching 0.17.1 (section 6). Verify: grep every rule for a fenced tool command and require the sentence to contain a `>=`/`since`/`through` version token and a probe line or `verified:` stamp. CHECK CLASS: deterministic for the grep; judgment for whether the stated version is right. Algorithm: extract `grim <verb>` or `ocx <verb>` spellings from rule text; run each `<tool> <verb> --help` against the pinned toolchain; fail if exit != 0 and no `since` clause explains it.

17. **Rule: when a spelling is renamed, the docs and the rules switch to the new spelling only after the minimum supported installed version has it, or state both spellings with their version boundary.** Rationale: grim docs already teach `consent allow` while the lore toolchain pins 0.16.0, so agents following docs fail. Verify: probe each documented command against the version the catalog installs. CHECK CLASS: deterministic. Probe: `--help` walk of the pinned binary. Algorithm: extract documented command paths from rule files; resolve against the pinned binary's help tree; any path not found must be accompanied by a version clause in the same paragraph.

18. **Rule: changes to hidden surface are recorded like public surface.** Hidden is not unpublished; Hyrum's law applies. Verify: the dump includes hidden nodes with `hidden=true`, and the diff reports them. CHECK CLASS: deterministic. Probe: dump diff. Algorithm: include hidden args and commands in the dump; treat removal of a hidden spelling as G01/G02 unless an `internal=true` marker (set only in a documented list) exempts it.

19. **Rule: a diff that touches the surface must carry a breaking marker in the commit or changelog (a `!` conventional commit or `BREAKING CHANGE:` footer) iff the classifier reports a breaking row.** Rationale: ocx records env meaning changes in the commit subject because the ledger has no row for them. Verify: for each commit that changes the dump, parse the subject. CHECK CLASS: deterministic. Probe: git log + dump diff. Algorithm: `git log --format=%s base..HEAD`; if any finding is breaking and no subject matches `^[a-z]+(\(.+\))?!:` or body has `BREAKING CHANGE:`, fail.

20. **Rule: a behaviour change with an unchanged spelling (rows 29, 34, 39, 48) must bump a per-command version field in the dump.** Rationale: dumps cannot see it; a version field forces the diff to light up (ocx `version` per command). Verify: reviewer asks whether the same input now produces different observable behaviour. CHECK CLASS: judgment. Heuristic: "Take three recorded invocations from the tests; run them on old and new; does stdout, exit code or side effect differ?" A deterministic helper is a golden-invocation replay (record `argv -> exit code + stdout hash`; replay on the new build).

## AI-agent angle

**When designing the interface (what an LLM gets wrong):**

| Mistake | Smallest mechanical check |
|---|---|
| Treats a rename as a free refactor: drops the old spelling in the same change | Dump diff on `old_spellings - new_spellings` (rule 3) |
| "Improves" a default in a minor release (for example flipping a boolean's default to the safer value) | Default diff per arg (rule 6) |
| Adds a short letter by taking the next free letter, then reuses one that was removed | Reassigned-letter check (rule 4) |
| Adds a new required flag to fix a bug, rather than defaulting | Required-ness diff (rule 5) |
| Marks something experimental in prose only, with no gate, or gates in a file that stable ignores | Rules 12-13 probe |
| Writes docs for the spelling it just added while the pinned binary lacks it | Rule 17 probe against the pinned binary |
| Declares help rewording "docs only" when it changed a stated default | Help-line diff plus rule 10 question |
| Reuses an exit code for a new meaning (AWS code 2 means two things by command) | Exit-code registry diff plus uniqueness check (one meaning per code) |
| Hides a flag to "deprecate" it without a notice | Dump diff row 28 requires a retired entry with `removed_in` |

**When calling it:**

| Mistake | Smallest mechanical check |
|---|---|
| Copies a flag from another tool or from training data that existed in an older version (for example `grim hook allow`) | Run `<tool> <path> --help` before first use in a session; exit != 0 means the spelling is stale |
| Uses a hidden alias or hidden flag it saw in source or an old transcript | Probe the visible `--help`; if the spelling is absent there, do not use it |
| Uses a flag marked "(experimental)" in a script it writes to disk | `grep -i experimental` over the help of each flag used; reject in committed scripts unless a gate is enabled in the repo config |
| Assumes defaults from an older version (pager on, base64 binary) | Always pass the explicit flag whose default changed (`--no-cli-pager`), since explicit is stable across versions |
| Parses human text instead of `--format json` | Lint committed scripts for pipes from the tool into `grep`/`awk` when a `--format json` exists |
| Tests `$?` against a literal code remembered from another tool (AWS `252`) | Take codes from the tool's own registry or `--help`, never from memory |
| Follows a deprecation warning "after the fact": ignores stderr from a successful run | Treat stderr containing `deprecated` as a failure in CI for agent runs |

## Contested / evolving

- **Whether a default change is ever acceptable in a minor.** AIP-180 says never. AWS CLI v2 says yes in a major with a restoring switch. Cargo changes defaults across editions (a third mechanism: the opt-in epoch). Trend as of 2026-12: major bump plus restoring switch for CLIs; editions/opt-in epoch for toolchains. This program takes the strict line (rule 6).
- **Pre-1.0 convention.** Semver 2.0.0 allows anything in 0.y.z; Cargo treats a 0.y bump as the breaking boundary; grim and ocx both say "may change in any minor" for experimental and make stronger promises at 1.0. As of 2026-12 the dominant practice is: breaking in the minor, with a changelog; the fleet's stability docs should say so explicitly (rule 14).
- **Where the experimental gate lives.** Cargo uses CLI `-Z` (hard fail) and a config table (silent ignore on stable); kubectl uses a command group name (`alpha`); grim uses a config key plus workspace consent for artifact kinds and nothing for `--progress json`. No consensus; the safest for unattended agents is a gate that fails loudly (rules 12, 13). Trend: kubectl's `alpha kuberc` shows the group still in use as of Kubernetes v1.33-v1.35 docs.
- **Alpha/beta windows are long in Kubernetes (GA CLI: 12 months or 2 releases) and short in AIP-181 (beta about 90 days).** CLI-tool guidance in the catalog should not copy either number into a rule as a default; the sibling deprecation dive owns window length.
- **OpenCLI and similar machine-readable CLI descriptions** are still draft per the ocx ADR ("OpenCLI is still a draft"); until one is standard, the dump format is project-private, which limits cross-tool differs. Revisit in 2027.
- **Env var contracts.** ocx decided on 2026-11-23 not to put env meaning changes in the ledger, with explicit revisit triggers; this is an open gap, not settled practice.
- **Help-text-as-contract.** ocx treats every description change as a finding (46 `doc` entries of 78). Heroku and clig.dev treat human output as free to change. The two positions disagree on where help text sits; this dive resolves it with row 45 (contract sentences vs rewording), which is a judgment call.
- **Era caveat:** AWS CLI v2 migration data covers v2 releases up to 2.23.0+ (CRC64NVME change) in the page fetched 2026-12-11; Kubernetes data is from the current docs; Cargo stabilisation versions (1.97 to 1.100) are as listed on the fetched Unstable Book page.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| [https://google.aip.dev/180](https://google.aip.dev/180) | AIP-180 backwards compatibility | current as fetched 2026-12-11 | The clearest primary list of breaking vs allowed changes, including defaults and renames |
| [https://google.aip.dev/181](https://google.aip.dev/181) | AIP-181 stability levels | current | Alpha/beta/stable semantics and the deprecation-period-at-marking rule |
| [https://docs.aws.amazon.com/cli/latest/userguide/cliv2-migration-changes.html](https://docs.aws.amazon.com/cli/latest/userguide/cliv2-migration-changes.html) | AWS CLI v2 breaking changes | v2, includes 2.23.0 checksum change | Empirical catalogue of 17 change kinds shipped in one major |
| [https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-returncodes.html](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-returncodes.html) | AWS CLI return codes | v2 | Exit codes 0,1,2,130,252,253,254,255 and the double meaning of 2 |
| [https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-pagination.html](https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-pagination.html) | AWS client-side pager | v2 | Default pager and its three off switches (`--no-cli-pager`, `AWS_PAGER`, `cli_pager`) |
| [https://doc.rust-lang.org/cargo/reference/unstable.html](https://doc.rust-lang.org/cargo/reference/unstable.html) | Cargo Unstable Features | tracks to Rust 1.100 | Gate mechanisms and the `[unstable]` config vs CLI asymmetry |
| [https://doc.rust-lang.org/cargo/reference/semver.html](https://doc.rust-lang.org/cargo/reference/semver.html) | Cargo SemVer compatibility | current | The "possibly-breaking" third bucket |
| [https://kubernetes.io/docs/reference/using-api/deprecation-policy/](https://kubernetes.io/docs/reference/using-api/deprecation-policy/) | Kubernetes deprecation policy | current (v1.33-35 era) | Rules 5a-5c, 6: per-tier CLI windows, warnings, no deprecation toward less-stable |
| [https://kubernetes.io/docs/reference/kubectl/_print](https://kubernetes.io/docs/reference/kubectl/_print) | kubectl reference (via search result; `kubectl_alpha` page returned 404) | v1.33-35 | `kubectl alpha` as a gated command group, `kuberc` the only current member |
| [https://devcenter.heroku.com/articles/cli-style-guide](https://devcenter.heroku.com/articles/cli-style-guide) | Heroku CLI style guide | current | "additional information is OK, but modifying existing output is problematic" |
| [https://semver.org/spec/v2.0.0.html](https://semver.org/spec/v2.0.0.html) | Semantic Versioning 2.0.0 | 2013, still current | Items 1, 4, 7, 9: declare a public API, 0.y.z, deprecation bump, pre-release |
| [https://clig.dev/#future-proofing](https://clig.dev/#future-proofing) | Command Line Interface Guidelines | 2020, maintained | Additive changes, warn before break, no catch-all subcommand, no arbitrary abbreviations |
| [https://www.hyrumslaw.com/](https://www.hyrumslaw.com/) | Hyrum's law statement | current | Why hidden and undocumented behaviour counts |
| [https://docs.github.com/en/rest/about-the-rest-api/api-versions](https://docs.github.com/en/rest/about-the-rest-api/api-versions) | GitHub REST API versioning | current | A concrete breaking vs non-breaking list and a 24-month support window |
| [https://docs.rs/clap/latest/clap/struct.Arg.html](https://docs.rs/clap/latest/clap/struct.Arg.html) | clap `Arg` docs | clap 4.x, docs.rs latest | `alias` = hidden long flag, `visible_alias`, `short_alias`, `global` semantics |
| [https://git-scm.com/docs/git-switch](https://git-scm.com/docs/git-switch) | git-switch manual | git 2.55 era, page changelog 2019-2026 | Per-version manual changelog pattern; shows no experimental label is present now |
| /home/mherwig/dev/ocx-sh/ocx/.claude/artifacts/adr_ocx_interface_contract.md and /home/mherwig/dev/ocx-sh/ocx/crates/ocx_sdkgen/src/compat.rs and crates/ocx_schema/contract/ledger.toml | ocx contract ADR, differ source, acknowledged-break ledger (primary, measured) | ocx HEAD fae8ca750, 2026-12-09 | A working G01-G15 taxonomy and 78 real acknowledged breaks |
| /home/mherwig/dev/grimoire-rs/grimoire/docs/src/content/docs/stability.md | grim stability document (primary, measured) | grim 0.17.1-dev | Frozen vs Unstable tables; `--progress json` exception |
