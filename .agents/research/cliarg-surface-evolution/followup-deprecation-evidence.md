---
title: "Deprecation windows in practice: policies, measured windows and warning text for CLI flags and commands"
topic: "ARGS-EVO follow-up - evidence for EVO-11 (window length), EVO-06/08/12/13 (warning text, stream, machine consumers)"
agent: research follow-up worker (clijson wave 2)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 22
scope: "Kubernetes, Docker, cargo, npm, gh, terraform, AWS CLI v1->v2, Azure CLI, gcloud, Salesforce CLI, Python (PEP 387, argparse), Click, oclif, cobra/pflag, clap, System.CommandLine, uv, ruff, semver. Measured on this machine against uv 0.13.9, ruff 0.17.5, cargo 1.100.1, npm 11.20.0, gh 2.105.0, Python 3.14.10 argparse, Click 8.5.1. Not covered: pnpm, deno, bun, Terraform runtime text, gcloud formal policy page."
attaches_to: cliarg-surface-evolution.md (ARGS-EVO-05, 06, 08, 10, 11, 12, 13)
---

# Deprecation windows in practice

## Table of contents

- [Summary](#summary)
- [Findings](#findings)
  - [F1 Written policies](#f1-written-policies)
  - [F2 Measured windows](#f2-measured-windows)
  - [F3 Warning text and stream per framework](#f3-warning-text-and-stream-per-framework)
  - [F4 Do warnings break machine consumers](#f4-do-warnings-break-machine-consumers)
  - [F5 Removal behaviour (tombstones)](#f5-removal-behaviour-tombstones)
  - [F6 Recommended window and its evidence](#f6-recommended-window-and-its-evidence)
- [Effect on the existing ruleset](#effect-on-the-existing-ruleset)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

1. **The post-1.0 window in EVO-11 is confirmed by a primary source.** Kubernetes rule 5a says user-facing CLI elements must keep working "GA: 12 months or 2 releases (whichever is longer)" after announcement. EVO-11's post-1.0 text is the same rule.
2. **The pre-1.0 "90 days" has no primary source and is below every measured peer.** No policy was found that names 90 days. The shortest written window is Salesforce CLI's 4 months; the shortest ruff CLI removal measured was 119 days.
3. **Recommend 2 minor releases and 120 days (4 months) pre-1.0.** Evidence: Salesforce minimum 4 months (primary), ruff CLI removals at 119 and 147 days over 3 minors (measured), Docker CLI-flag removals never under 175 days (measured, n=16). 120 is still a house default; the evidence only shows 90 is shorter than all of it.
4. **Docker, measured over 48 table rows, has a median window of 500 days.** Over the 16 CLI-surface rows the median is 506 days and the minimum is 175. 4 of 48 rows (all engine/API fields, none a CLI flag) were under 90 days.
5. **Open-ended deprecation is common and is the failure mode of "no removal version".** uv `--isolated` was deprecated 2024-07-30 and still works with a warning on 2026-12-11 (864 days). uv `--index-url` is at 785 days. cargo `--all` has been "(deprecated)" in help with no runtime warning and no removal.
6. **Real tools skip the removal version in the warning more often than they include it.** argparse, Click, ruff, cargo and uv `--isolated` name no version. Only Azure `deprecate_info`, oclif `deprecated.version` and Salesforce state one. EVO-06's version requirement is stricter than practice; keep it, and call it a house rule.
7. **Framework defaults are incomplete.** argparse 3.13 prints `snake.py: warning: option '--legs' is deprecated` (no replacement, no version). Click prints `DeprecationWarning: The option 'old' is deprecated.` pflag prints `Flag --%s has been deprecated, %s`. clap 4.6.10 has no deprecation attribute (its `alias` is a hidden flag that prints nothing). A rule must require the message, not the flag.
8. **Warnings go to stderr in every framework measured, and exit stays 0.** Measured: argparse flag and subcommand, Click option, uv, npm, cargo `[project]`. So a pure stdout parser is unharmed. Harm comes from `2>&1`, warnings-as-errors CI and consumers that treat any stderr as failure.
9. **oclif suppresses its deprecation warning when JSON output is on** (`warn()` is a no-op if `jsonEnabled()`), and Salesforce moves it into a JSON property. Both are bad for an agent that always passes `--json`: the signal vanishes or pollutes the document. Recommend a stderr line in every mode, plus a registry for machines.
10. **Help-listing behaviour is not uniform, so EVO-13 needs sharpening.** pflag `MarkDeprecated` hides the flag; cobra excludes deprecated commands from help; argparse 3.13 and uv's clap-based help keep them listed; Click appends `(DEPRECATED)` to the help line; uv uses a prefix `(Deprecated: use `--default-index` instead)`. Measured argparse help shows no marker at all.
11. **After removal, the default error is misleading.** Measured `ruff check --show-source` (removed in 0.5.0, 2024-06-27): `error: unexpected argument '--show-source' found` plus `tip: a similar argument exists: '--show-files'`. The tip points at an unrelated flag. This supports EVO-08's tombstone-before-typo-suggestion rule with a real instance.
12. **semver.org item 7 makes marking something deprecated a MINOR bump; ruff treats it as a patch.** EVO-10's pre-1.0 mapping ("additive or fix is patch") is compatible with ruff and with semver item 4 ("Anything MAY change at any time"), but a post-1.0 stability doc must say deprecate = minor, remove = major.
13. **Audience tiers are a real, primary-sourced distinction.** Kubernetes gives user-facing CLIs 12 months or 2 releases, admin-facing (kubelet) 6 months or 1 release, beta 3 months or 1 release, alpha 0. The fleet can adopt the tiers for `ocx-mirror`, `indexer` and `indexbot` (admin-facing) versus `ocx` and `grim` (user-facing). That mapping is a house choice.
14. **Replacement-first ordering is practiced.** AWS CLI v1 gained `ecr get-login-password` in 1.17.10 while `ecr get-login` was removed only in v2. Kubernetes rule 5c forbids deprecating toward a less stable element. Neither gives a number of releases; "replacement ships at or before the warning" is safe.
15. **Not confirmed in a primary source here:** pnpm, gh (no written deprecation policy found), gcloud formal policy page, Google Cloud's 12-month terms page (fetch returned truncated text), and Click's and cobra's documented default help text beyond source. These stay UNVERIFIED.

## Findings

### F1 Written policies

| # | Source | Rule (verbatim where quoted) | Applies to |
|---|---|---|---|
| 1.1 | [Kubernetes deprecation policy](https://kubernetes.io/docs/reference/using-api/deprecation-policy/) (fetched 2026-12-11) | Rule 5a user-facing CLI: "GA: 12 months or 2 releases (whichever is longer); Beta: 3 months or 1 release (whichever is longer); Alpha: 0 releases". Rule 5b admin-facing: "GA: 6 months or 1 release (whichever is longer)". Rule 5c: CLI elements cannot be deprecated in favour of less stable ones. Rule 6: "Deprecated CLI elements must emit warnings (optionally disable) when used." | kubectl, kubelet |
| 1.2 | [Salesforce CLI deprecation policy](https://developer.salesforce.com/docs/platform/salesforce-cli-reference/guide/cli_reference_deprecation.html) | "Salesforce can deprecate a command or flag at any time." Warning for "a minimum of 4 months"; removal "4 months, or more, after the deprecation warning first appears". Warning goes "in stderr in the human-readable output. If you specify JSON output, the warning is presented as a property. The message includes the plugin version in which we plan to remove the command or flag." | sf CLI |
| 1.3 | [Azure CLI breaking-change guide](https://raw.githubusercontent.com/Azure/azure-cli/dev/doc/how_to_introduce_breaking_changes.md) | "bi-annual breaking change releases" (May Build, November Ignite). "All breaking changes must be pre-announced 30 days ... ahead Release." "must be pre-announced through Warning Log while executing." Extensions are not bound by the window. | az core |
| 1.4 | [Python PEP 387](https://peps.python.org/pep-0387/) | "the deprecation period must last at least two years", i.e. "at least two minor Python versions"; "preferred ... 5 years". Warning should name the release it becomes default and link an issue. | Python, argparse stdlib |
| 1.5 | [semver 2.0.0](https://semver.org/spec/v2.0.0.html) | Item 4: "Major version zero (0.y.z) is for initial development. Anything MAY change at any time." Item 7: minor "MUST be incremented if any public API functionality is marked as deprecated." FAQ: ship at least one minor release carrying the deprecation before removing in a major. | any |
| 1.6 | [Terraform v1 compatibility promises](https://developer.hashicorp.com/terraform/language/v1-compatibility-promises) | Listed workflow commands are protected; deprecated features "keep working but emit warnings"; "Those deprecation cycles will end in a future v1.x release". No fixed duration. | terraform |
| 1.7 | [uv versioning policy](https://docs.astral.sh/uv/reference/policies/versioning/) | "the minor version number is bumped for breaking changes"; no deprecation window stated on the page. | uv 0.x |
| 1.8 | [ruff versioning](https://docs.astral.sh/ruff/versioning/) | Deprecating an option is a patch change; removing it is a minor change; new rules stay in preview "at least one minor release". No duration for deprecations. | ruff 0.x |
| 1.9 | [AWS CLI v2 migration](https://docs.aws.amazon.com/cli/latest/userguide/cliv2-migration-changes.html) | Removals ride the v1 to v2 major boundary. 21 hidden aliases removed (table rows counted). `get-login-password` "is available in the AWS CLI version 1.17.10 and later" while `get-login` "is still available in the AWS CLI version 1". | aws |
| 1.10 | [gcloud release notes](https://docs.cloud.google.com/sdk/docs/release-notes) (first 100000 of 1.7M characters read) | No formal policy statement found. Dated examples in F2. | gcloud |
| 1.11 | [cargo issue 13629](https://github.com/rust-lang/cargo/issues/13629) | `--all` and `.cargo/config` listed with "No further steps". Reason: "Not doing runtime warning because of pervasive use by people who really like it for brevity." Also: "people hardly noticed Cargo warnings becuase because there was no way to set `-D` on them." | cargo |
| 1.12 | [npm config docs](https://docs.npmjs.com/cli/v11/using-npm/config) | 18 deprecated config keys each name a replacement ("DEPRECATED: Use `--omit=dev` instead."). No removal date or window on the page. Measured runtime text in F3. | npm |
| 1.13 | [System.CommandLine syntax](https://learn.microsoft.com/en-us/dotnet/standard/commandline/syntax) | The page documents aliases and says automatic prefix aliases are not supported; it documents no deprecation attribute. UNVERIFIED beyond this page. | .NET |

### F2 Measured windows

All dates are tag or release dates read by command. Window is days between the first release carrying the deprecation and the first release with the removal. Reproduction scripts and tag files were kept in the scratchpad.

| Tool | Spelling | Deprecated in (date) | Removed in (date) | Window | Source |
|---|---|---|---|---|---|
| ruff | `--show-source`, `--no-show-source`, `--output-format text` | 0.2.0 (2024-02-01) | 0.5.0 (2024-06-27) | 147 days, 3 minors | [0.2.x](https://raw.githubusercontent.com/astral-sh/ruff/main/changelogs/0.2.x.md), [0.5.x](https://raw.githubusercontent.com/astral-sh/ruff/main/changelogs/0.5.x.md), `gh api repos/astral-sh/ruff/releases` |
| ruff | `ruff <path>`, `ruff --clean`, `--generate-shell-completion`, `--explain` | 0.3.0 (2024-02-29) | 0.5.0 (2024-06-27) | 119 days, 2 minors | [0.3.x](https://raw.githubusercontent.com/astral-sh/ruff/main/changelogs/0.3.x.md), 0.5.x |
| ruff | macOS `~/Library/Application Support` config fallback | 0.5.0 (2024-06-27) | 0.13.0 (2025-09-10) | 440 days, 8 minors | [0.13.x](https://raw.githubusercontent.com/astral-sh/ruff/main/changelogs/0.13.x.md) |
| uv | `--isolated` | 0.2.32 (2024-07-30) | still working with warning at 0.13.9 (2026-11-17) | open, at least 840 days | [0.2.x](https://raw.githubusercontent.com/astral-sh/uv/main/changelogs/0.2.x.md), measured below |
| uv | `--index-url`, `--extra-index-url` | 0.4.23 (2024-10-17) | still listed `(Deprecated: use ...)` at 0.13.9 | open, 785 days to 2026-12-11 | [0.4.x](https://raw.githubusercontent.com/astral-sh/uv/main/changelogs/0.4.x.md), `uv run --help` |
| uv | `--native-tls`, `UV_NATIVE_TLS` | 0.11.0 (2026-03-23) | not removed at 2026-12-11 | open, 263 days | [0.11.x](https://raw.githubusercontent.com/astral-sh/uv/main/changelogs/0.11.x.md) |
| Docker (CLI-surface subset, n=16) | e.g. `-g/--graph`, `-h`, `-e/--email`, `docker daemon`, `docker engine` | per table | per table | min 175, p25 421, median 506, max 2100 days; none under 90 | [docker deprecated table](https://docs.docker.com/engine/deprecated/) plus tag dates from `gh api graphql` over docker/cli and moby/moby tags |
| Docker (all 48 rows with both dates) | engine, API, drivers, CLI | per table | per table | min 61, p25 194, median 500, p75 984, max 2137 days; 4 rows under 90, 12 under 180, 20 under 365 | same |
| gcloud | `anywhere-caches pause` | 584.0.0 (2026-09-09) | 587.0.0 (2026-09-29) | 20 days | [release notes](https://docs.cloud.google.com/sdk/docs/release-notes) |
| gcloud | `gcloud-man-pages` component | 586.0.0 (2026-09-22) | removal 590.0.0 (2026-10-20) | 28 days | same |
| gcloud | `firebase test` | 592.0.0 (2026-11-03) | announced shutdown 2027-09-30 | 331 days (planned) | same |
| gcloud | Skaffold component | 589.0.0 (2026-10-13) | "after January 15, 2027" | 94 days (planned) | same |
| gcloud | Minikube component | 584.0.0 (2026-09-09) | "after January 31, 2027" | 144 days (planned) | same |
| cargo | `--all` | before 2026 (date UNVERIFIED) | never | open | `cargo build --help` line `--all  Alias for --workspace (deprecated)`; issue 13629 |
| AWS CLI | `ecr get-login`, 21 hidden aliases | n/a (no warning window) | v2 major | whole v1 lifetime | cliv2-migration page; v2 GA date UNVERIFIED |

Docker window computation: the first `X.Y.0` (or `.1`) tag date of the deprecated-in version to that of the removed-in version, from `gh api graphql` over refs of docker/cli and moby/moby. Version-to-date mapping is approximate by up to one point release. Docker rows with "-" for removed (for example cgroup v1, `--time` on `docker stop`) were excluded. Rows deprecated in 1.x versions take dates from moby/moby tags.

Measured commands (read-only, scratch HOME not needed):

```
$ uv --version; ruff --version; cargo --version
uv 0.13.9 ...   ruff 0.17.5   cargo 1.100.1
$ uv --native-tls pip list 2>e; echo exit $?; head -1 e
exit 0
warning: The `--native-tls` flag is deprecated and will be removed in a future release. Use `--system-certs` instead.
$ uv --isolated pip list 2>&1 | head -1
warning: The `--isolated` flag is deprecated. Instead, use `--no-config` to prevent uv from discovering configuration files.
$ uv run --help | grep -n Deprecated
(Deprecated: use `--default-index` instead) The URL of the Python package index ...
(Deprecated: use `--index` instead) Extra URLs of package indexes ...
$ ruff check --show-source a.py ; echo $?
error: unexpected argument '--show-source' found
  tip: a similar argument exists: '--show-files'
2
$ cargo build --all   # stderr
(no warning; exit 0)
$ cargo build   # Cargo.toml with [project]
warning: Cargo.toml: `[project]` is deprecated in favor of `[package]`
$ npm install --foo-bar-x --dry-run
npm warn Unknown cli config "--foo-bar-x". This will stop working in the next major version of npm.
```

### F3 Warning text and stream per framework

Measured = run here with stdout and stderr captured separately. Source = read in the library source or docs.

| Framework / tool | Spelling kind | Exact text | Stream | Names replacement | Names removal version | How known |
|---|---|---|---|---|---|---|
| argparse 3.13+ ([docs](https://docs.python.org/3/library/argparse.html)) | option | `snake.py: warning: option '--legs' is deprecated` | stderr (docs say `sys.stderr`; measured stdout empty) | no | no | measured, Python 3.14.10 |
| argparse 3.13+ | subcommand | `snake.py: warning: command 'fly' is deprecated` | stderr | no | no | measured; docs do not state stream |
| argparse help | option | listed unchanged: `--legs LEGS` | n/a | no marker | n/a | measured |
| Click 8.5.1 ([core.py](https://raw.githubusercontent.com/pallets/click/main/src/click/core.py) lines 1844, 3362) | option, `deprecated=True` | `DeprecationWarning: The option 'old' is deprecated.` | stderr | no | no | measured |
| Click | option, `deprecated='use --new'` | `DeprecationWarning: The option 'old2' is deprecated. use --new` | stderr | free text | no | measured |
| Click | command | `DeprecationWarning: The command 'main' is deprecated.` | stderr | no | no | measured |
| Click help | option | `--old TEXT  x (DEPRECATED)`, `--old2 TEXT  (DEPRECATED: use --new)` | n/a | free text | no | measured |
| pflag ([flag.go](https://raw.githubusercontent.com/spf13/pflag/master/flag.go) lines 570, 1214) | flag | `Flag --%s has been deprecated, %s` | `f.Output()`, stderr unless redirected | via message | via message | source |
| pflag | shorthand | `Flag shorthand -%s has been deprecated, %s` | same | via message | via message | source |
| pflag help | flag | `MarkDeprecated` sets `Hidden = true`; `MarkShorthandDeprecated` hides only the letter and leaves the long flag listed | n/a | n/a | n/a | source |
| cobra ([command.go](https://raw.githubusercontent.com/spf13/cobra/main/command.go) line 911, 1608) | command | `Command %q is deprecated, %s` | `OutOrStderr` (stderr unless `SetOut`) | via message | via message | source |
| cobra | flag set inside a cobra command | pflag writes into `c.flagErrorBuf` (line 1694); whether it is flushed to stderr was not found in the source read | UNVERIFIED | | | source only |
| cobra help | command | `IsAvailableCommand` returns false for deprecated or hidden commands | n/a | | | source |
| oclif ([help/util.ts](https://raw.githubusercontent.com/oclif/core/main/src/help/util.ts)) | flag | `The "<flag>" flag has been deprecated and will be removed in version <v>. Use "<to>" instead.` (version and `to` optional; `message` overrides) | stderr via `Errors.warn`, but `Command.warn` is a no-op when `jsonEnabled()` | optional | optional | source |
| oclif | command | `The "<cmd>" command has been deprecated and will be removed in version <v>. Use "<to>" instead.` | same | optional | optional | source |
| clap 4.6.10 ([Arg docs](https://docs.rs/clap/latest/clap/builder/struct.Arg.html)) | none | no deprecation attribute; the page text has one unrelated occurrence of "deprecated". `alias` is "a hidden long flag"; a warning needs your own code | n/a | n/a | n/a | docs; whole-page absence confirmed by `grep -c`, one hit not contextualised, so UNVERIFIED for private APIs |
| System.CommandLine | none documented | see 1.13 | n/a | n/a | n/a | UNVERIFIED |
| uv (clap) | flag | `warning: The `--native-tls` flag is deprecated and will be removed in a future release. Use `--system-certs` instead.` | stderr | yes | "a future release" | measured |
| uv | flag, older | `warning: The `--isolated` flag is deprecated. Instead, use `--no-config` ...` | stderr (merged in my capture; stream split of `--native-tls` run measured) | yes | no | measured |
| uv help | flag | prefix `(Deprecated: use `--default-index` instead) ...`, flag stays listed | n/a | yes | no | measured |
| Azure ([authoring doc](https://raw.githubusercontent.com/Azure/azure-cli/dev/doc/authoring_command_modules/authoring_commands.md)) | command | `This command has been deprecated and will be removed in version 2.1.0. Use `test show` instead.` | UNVERIFIED (doc says "Warning Log") | yes | yes | docs |
| Azure | argument | ``Argument `--junk-flag` has been deprecated and will be removed in version 2.1.0.`` | same | `redirect` | `expiration` | docs |
| Salesforce | flag or command | plugin version of planned removal is in the message | stderr, or a JSON property under `--json` | yes where possible | yes | [policy](https://developer.salesforce.com/docs/platform/salesforce-cli-reference/guide/cli_reference_deprecation.html) |
| npm 11.20.0 | unknown or deprecated config | `npm warn Unknown cli config "--foo-bar-x". This will stop working in the next major version of npm.` | stderr | no | "next major" | measured |
| cargo 1.100.1 | manifest key | ``warning: Cargo.toml: `[project]` is deprecated in favor of `[package]` `` | stderr | yes | no | measured |
| cargo | `--all` | none | n/a | help says "(deprecated)" | no | measured |
| gh 2.105.0 | env var | `DEBUG (deprecated): set to 1, true, or yes ...` in `gh help environment`; no deprecated flag found in the help of 14 command groups | n/a | n/a | n/a | measured; flag text for gh UNVERIFIED |

### F4 Do warnings break machine consumers

- **Exit code:** every measured deprecation (argparse option and subcommand, Click, uv, npm, cargo) exited 0. Measured: `exit 0` in each run above.
- **stdout:** empty of the warning in every framework measured with split streams (argparse, Click, uv `--native-tls`). The one hazard is a consumer that merges streams or reads stderr as an error signal.
- **Merged streams:** my own capture of `uv --isolated ... 2>&1` shows the warning as the first line of merged output, which would break a line-oriented parser.
- **JSON modes:** oclif drops the warning when `jsonEnabled()` ([command.ts](https://raw.githubusercontent.com/oclif/core/main/src/command.ts) `warn`). Salesforce puts it in a property. The first loses the signal; the second changes the document shape.
- **Warnings promoted to errors:** cargo issue 13629 reports that Cargo warnings were "hardly noticed", and proposes errors on a timeline. Whether a given CI turns warnings fatal is outside the tool's control. The ruleset's `<TOOL>_DEPRECATIONS=deny` answers it, and no measured tool offers an equivalent switch; Kubernetes rule 6 says "(optionally disable)".
- **One warning per invocation:** observed with Click 8.5.1: a run with two deprecated options (`--old=1 --old2=2`) printed the `old` warning and the command warning but no `old2` line. Cause not investigated, UNVERIFIED. It does show that one-line-per-spelling cannot be assumed from a framework.

### F5 Removal behaviour (tombstones)

- ruff after removal: generic clap parse error, exit 2, with a wrong "similar argument" tip (measured above).
- AWS CLI v2: the removed spellings are documented in a table, not tombstoned; `ecr get-login` exists as a command in v1 only.
- Docker: the table lists removals; per-flag runtime text not measured.
- uv, cargo: no removal reached, so no tombstone to measure.

### F6 Recommended window and its evidence

| Tier | Recommended minimum | Evidence | Status |
|---|---|---|---|
| Stable, user-facing CLI, version >= 1.0 | 2 releases and 12 months, whichever is longer | Kubernetes rule 5a (primary) | Sourced |
| Stable, admin-facing / daemon, >= 1.0 | 1 release and 6 months, whichever is longer | Kubernetes rule 5b | Sourced; the mapping of fleet tools to "admin-facing" is a house choice |
| Beta / experimental surface | 1 release and 3 months | Kubernetes rule 5a beta; rule 5c | Sourced numbers |
| 0.x, user-facing | **2 minor releases and 120 days** | Salesforce 4 months minimum (primary); ruff 119 and 147 days, 2 to 3 minors (measured); Docker CLI-flag minimum 175 days (measured) | **House default**; 120 is a rounding of "4 months", not a number any policy states for 0.x |
| 0.x, 90 days (current EVO-11) | not recommended | No source. Shorter than every written or measured CLI window except gcloud component examples (20 to 28 days, which are components, not flags) | House default, evidence-free |
| Any tier, hard break without window | only under EVO-09 | semver item 4 "Anything MAY change" | Existing rule |

Plainly: **no source states a number for pre-1.0 CLI deprecation.** semver says anything may change, uv and ruff publish no window, and PEP 387 and Kubernetes are post-1.0 policies. The 0.x number stays a house default whatever value the owner picks; the measured data bound it below at about 4 months for tools that remove at all, and show that some tools never remove (uv `--isolated`, cargo `--all`).

## Effect on the existing ruleset

| Rule ID | Verdict | Exact new rule text proposed | Evidence |
|---|---|---|---|
| ARGS-EVO-11 (post-1.0 half) | CONFIRMED | (no change) "... at least 2 releases and 12 months at 1.0 and later, whichever is longer." Add cite: Kubernetes rule 5a. | F1.1 |
| ARGS-EVO-11 (0.x half) | SHARPENED | "**pinned** Name the removal release when the window opens, and keep the window open for at least 2 minor releases and 120 days on 0.x (4 months), or at least 2 releases and 12 months at 1.0 and later, whichever is longer. Admin-facing components (daemons, mirrors, bots) may use 1 release and 6 months at 1.0 and later. A row with no removal release 12 months after its warning first shipped is a finding." | F1.1, F1.2, F2 (ruff 119/147 days, Docker CLI min 175, uv open-ended rows) |
| ARGS-EVO-06 | SHARPENED | "... prints exactly one stderr line per invocation per deprecated spelling: `warning: <old> is deprecated and will be removed in <X.Y.Z>; use <new>`. It never prints to stdout, and it is printed in every output mode including `--format json`." Keep the version token; note that no measured framework default emits it. | F3 (argparse, Click, pflag defaults omit the version; oclif/Salesforce/Azure include it) |
| ARGS-EVO-08 | CONFIRMED | (no change) The measured ruff `--show-source` run shows the failure mode: a wrong `similar argument` tip with exit 2. Add as instance. | F2 measured |
| ARGS-EVO-10 | SHARPENED | "... post-1.0: **marking a spelling deprecated is a minor change**, removing it is major, docs-only is patch; pre-1.0: removal is minor, deprecation and additive or fix is patch or minor." | semver items 4 and 7 (F1.5); ruff patch-for-deprecation (F1.8) |
| ARGS-EVO-12 | SHARPENED | "... Reuse an existing global warnings switch if the tool already has one. The `deny` and `allow` switch never changes stdout, and a JSON mode does not suppress the stderr warning." | F4, oclif `jsonEnabled()` suppression; Kubernetes rule 6 "(optionally disable)" |
| ARGS-EVO-13 | SHARPENED | "A deprecated spelling is either hidden from help (pflag `MarkDeprecated`, cobra) or, where the framework keeps it listed (argparse 3.13, clap, Click), its help line starts with `(Deprecated: use <new>)`. argparse and clap do not add the marker; the author must." | F3: argparse help measured unmarked; uv prefix measured; Click suffix measured |
| ARGS-EVO-05 | CONFIRMED | (no change) | semver item 4: 0.x freedom makes reuse risky; no counter-evidence |
| ARGS-EVO-09 | CONFIRMED | (no change) ruff removed `ruff <path>` after two minors; uv keeps rows for 2+ years: both are consistent with "hard break only if" gates. | F2 |
| Verdict item 6 text | SHARPENED | Replace "at least 2 minor releases and 90 days" with "at least 2 minor releases and 120 days" and say it is a house default. | F6 |
| Open question 4 ("90-day floor") | SHARPENED | Replace with "Confirm 120 days (4 months, Salesforce minimum) for 0.x, or keep 90 as a house default with no source." | F6 |
| C8 (runtime warnings vs Cargo) | CONFIRMED | (no change) Cargo issue 13629 quote and measured silent `--all` back it. | F1.11, F2 |

Contradictions found: none of the ruleset's cited sources is contradicted. The one unsourced number (90 days) is below every measurement. The ruleset's UNVERIFIED Click and oclif text is now measured (Click) and read in source (oclif).

## Normative guidance candidates

New rules only. Check class: DET (probe or algorithm decides) or JUDGE (heuristic).

| ID | Rule | Rationale | Verification | Class |
|---|---|---|---|---|
| ARGS-EVO-19 | A deprecation warning is written to stderr in every output mode. A `--json` or `--format json` run neither drops it nor puts it in stdout, unless the JSON schema defines a `warnings` array (JDOC owns that). | oclif drops the warning when JSON is on; Salesforce moves it into a property. An agent that always passes `--json` then never sees the deprecation, or gets a changed document. | For each `window` row run the old spelling with the JSON flag; assert stderr matches the EVO-06 regex and `jq -e .` passes on stdout with unchanged keys. | DET: binary probe |
| ARGS-EVO-20 | A registry row in status `window` carries a `removal` release or `permanent`. A `window` row whose first-warning tag is older than 12 months with no removal release and no `permanent` marker is a finding. | uv `--isolated` is at 864 days, `--index-url` at 785, cargo `--all` open. An open window is a silent alias in practice. | Compute days from `git log -S'<old>' --tags` first tag to today; compare with the registry. Fail over 365 days without `removal` or `permanent`. | DET: git tags plus registry |
| ARGS-EVO-21 | The stability document names each fleet component's audience tier (user-facing, admin-facing, experimental) and the window it takes from EVO-11. | Kubernetes defines three tiers with different windows; the fleet mixes `ocx`/`grim` with daemons. | Grep the stability doc for the tier table; check that each registry row's window meets its component's tier. | DET: grep plus registry |
| ARGS-EVO-22 | The replacement spelling ships in the same release as, or before, the first warning. | AWS shipped `get-login-password` in v1.17.10 before removing `get-login` in v2; Kubernetes 5c forbids deprecating toward a less stable element. No source gives a lead time in releases, so this stays a house rule. | For each `window` row, check that `new` appears in the dump of the tag that first carried the warning. | DET: schema diff over tagged dumps |
| ARGS-EVO-23 | Judge whether the warning text lets a caller act without reading docs: it names the replacement, the removal release, and what to run instead of the old spelling. Use the "can an agent rewrite the call from this line alone?" test. | argparse and Click defaults name none of these; pflag names what the author wrote. | Reviewer reads the stderr line from the EVO-06 probe. | JUDGE: "rewrite from this line alone" |

## AI-agent angle

- **Where agents learn deprecations:** from stderr of a run that succeeded. All measured frameworks exit 0, so an agent that checks only the exit code never sees the warning. Agent instruction: after any run, read stderr for lines matching `deprecated`, and rewrite the call with the named replacement before continuing.
- **Open-ended deprecations teach the wrong spelling:** uv `--isolated`, `--index-url` and cargo `--all` persist for years, so training data contains both spellings and the agent cannot tell which is live. EVO-20 turns each into a decision.
- **JSON-mode silence is the biggest agent hazard:** an agent running `--json` through oclif sees no warning at all. EVO-19 closes this.
- **Wrong typo hints after removal:** ruff's `tip: a similar argument exists: '--show-files'` can lead an agent to a different flag. EVO-08 tombstones win over typo suggestion.
- **Default to `deny` in agent harnesses:** the fleet's `<TOOL>_DEPRECATIONS=deny` is the only mechanism that turns the soft signal into a hard one; none of the measured tools ships it.

## Contested / evolving

- **Whether to warn at runtime at all.** Cargo declined for `--all`, citing brevity-loving users; Kubernetes rule 6 mandates warnings. The ruleset sides with Kubernetes plus an off switch.
- **Whether a deprecation is a minor or a patch.** semver item 7 says minor; ruff says patch. Unresolved; EVO-10 now gives post-1.0 minor.
- **Window length is a tradeoff against release cadence.** ruff shipped 3 minors in 147 days; "Releases and days, whichever is longer" is the only way both hold; neither number is universal.
- **Open-ended deprecation as a valid choice.** uv and cargo keep rows indefinitely. EVO-20 forbids it without a `permanent` tag; a project may prefer permanent aliases.
- **cobra flag-deprecation stream** and **Click multi-warning behaviour** were not resolved by reading source (UNVERIFIED, see F3 and F4).
- **Release dates for Docker windows** use first tag of the version, not release announcement; error up to a few weeks.

## Sources

Primary = official policy page, source code, changelog or a command run here.

| # | Source | Kind | Primary |
|---|---|---|---|
| 1 | https://kubernetes.io/docs/reference/using-api/deprecation-policy/ (rules 5a to 6; fetched in two parts, second from offset 100000) | policy | yes |
| 2 | https://docs.docker.com/engine/deprecated/ (table) plus `gh api graphql` tag dates of docker/cli and moby/moby | policy + measured | yes |
| 3 | https://developer.salesforce.com/docs/platform/salesforce-cli-reference/guide/cli_reference_deprecation.html | policy | yes |
| 4 | https://raw.githubusercontent.com/Azure/azure-cli/dev/doc/how_to_introduce_breaking_changes.md and https://raw.githubusercontent.com/Azure/azure-cli/dev/doc/authoring_command_modules/authoring_commands.md | policy | yes |
| 5 | https://peps.python.org/pep-0387/ | policy | yes |
| 6 | https://docs.python.org/3/library/argparse.html and `python3 a.py --legs 4`, `python3 a.py fly` (Python 3.14.10) | docs + measured | yes |
| 7 | Click 8.5.1 run (`c.py`) and https://raw.githubusercontent.com/pallets/click/main/src/click/core.py | measured + source | yes |
| 8 | https://raw.githubusercontent.com/spf13/pflag/master/flag.go and https://raw.githubusercontent.com/spf13/cobra/main/command.go | source | yes |
| 9 | https://raw.githubusercontent.com/oclif/core/main/src/help/util.ts, `.../src/command.ts`, `.../src/errors/warn.ts` | source | yes |
| 10 | uv 0.13.9 runs (`--native-tls`, `--isolated`, `run --help`) and https://raw.githubusercontent.com/astral-sh/uv/main/changelogs/*.md, `gh api repos/astral-sh/uv/releases` | measured + changelog | yes |
| 11 | ruff 0.17.5 run (`check --show-source`) and https://raw.githubusercontent.com/astral-sh/ruff/main/changelogs/*.md, `gh api repos/astral-sh/ruff/releases` | measured + changelog | yes |
| 12 | cargo 1.100.1 runs (`build --all`, `[project]` manifest, `build --help`) | measured | yes |
| 13 | npm 11.20.0 run (`install --foo-bar-x`) and https://docs.npmjs.com/cli/v11/using-npm/config | measured + docs | yes |
| 14 | gh 2.105.0 `gh help environment` and 14 `--help` greps | measured | yes |
| 15 | https://semver.org/spec/v2.0.0.html | spec | yes |
| 16 | https://docs.astral.sh/uv/reference/policies/versioning/ and https://docs.astral.sh/ruff/versioning/ | policy | yes |
| 17 | https://developer.hashicorp.com/terraform/language/v1-compatibility-promises | policy | yes |
| 18 | https://docs.aws.amazon.com/cli/latest/userguide/cliv2-migration-changes.html | docs | yes |
| 19 | https://docs.cloud.google.com/sdk/docs/release-notes | changelog (first 100000 of 1.7M characters) | yes |
| 20 | https://github.com/rust-lang/cargo/issues/13629 | issue | secondary (maintainer text) |
| 21 | https://docs.rs/clap/latest/clap/builder/struct.Arg.html | docs | yes |
| 22 | https://learn.microsoft.com/en-us/dotnet/standard/commandline/syntax | docs | yes |

UNVERIFIED, not read in a primary source: pnpm, deno, bun, Google Cloud's 12-month terms page, gcloud policy page, gh deprecation policy, AWS CLI v2 GA date, Azure runtime warning stream, cobra-wrapped flag deprecation stream, `cargo --all` deprecation date, the Ed Page 2026-08 post cited by the ruleset (not re-fetched).
