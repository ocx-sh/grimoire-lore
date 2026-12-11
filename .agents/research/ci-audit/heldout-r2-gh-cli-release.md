---
title: Held-out validation r2, GitHub Rust and Go CLI release pipelines
round: 2
slice: gh-cli-release (Rust and Go command-line tools, tag-driven or main-driven releases, cross-compile matrices, attestations)
repos:
  - ajeetdsouza/zoxide@155acd3c836306a662b02983e4b77bcfe3a5e9dd
  - casey/just@c03e6340d3f31a789d3a7d7beb68a28130a35c26
  - atuinsh/atuin@3178f22733193bea401763189b08d3100a4803d1
  - getsops/sops@23ce5efa7f641259f5f81113f0caa5398f73000c
  - mikefarah/yq@e1e216a366b80f98dc8f905d56b13f2d8aad052d
date: 2026-12-11
artifact_set: rules/github-actions-quality.md, skills/github-actions-quality-reference/ (12 depth files, checks/), skills/ci-review/, skills/github-action-author/
tools: actionlint 1.7.12, zizmor 1.33.1 (online, GH_TOKEN from gh auth token), shellcheck 0.11.0, dash as sh, gawk, gh (read-only GET calls)
---

# Held-out validation r2: gh-cli-release

Scope: the artifacts, not the repositories. A repository defect appears only as evidence that a row fires, misfires or is silent.

Method notes:

- Disjointness: `github-exemplars.md`, `gitlab-exemplars.md` and `heldout-r1-*.md` were grepped for owner/name of the five repositories (and for ten spares). Zero hits. The r1 cli-release set was ripgrep, fd, nushell, cli/cli, goreleaser. None is in the fleet (`ocx-sh/*`, `grimoire-rs/*`). Candidates dropped for having no attestation or release workflow worth testing: dust, lsd, delta, difftastic, eza, lazygit, starship, zellij.
- Every `sh` fence of the 12 depth files (51 fences) was extracted verbatim and run as a whole block under `sh` (dash) from each tree's root with `CHECKS` set, a fresh process per block. Blocks that depend on an earlier block (`agents-in-workflows`, `run-control`) were re-run chained. 255 block runs plus 10 chained runs. Placeholders: `GH_TOKEN` set, `BASE=HEAD`, `WF_FILE` = a real workflow file; `GATE_LOG`, `BAD_SHA`, `AGENT_FILE` left unset on purpose to test the guards.
- The rule's Gate fence was extracted and run as written on each tree (`sh gate.sh`, root of the clone).
- All 11 `checks/` scripts and `selftest.sh` were run on each tree.
- ci-review was followed on `zoxide` and `atuin`. The author checklist was applied to one unit (`yq` Docker action `action.yml`), the only reuse unit among the five trees besides atuin's five composite wrappers.
- Clones were deleted at the end. No docker container was started. Only GET calls to the GitHub API were made.

## Repositories

| repo | CLI | workflows | release shape | attestation | lockfile | notes |
|---|---|---|---|---|---|---|
| ajeetdsouza/zoxide | Rust | 5 | `release.yml` on push to main + PR + dispatch, 12-leg matrix, release created per leg; `cd.yml` on `push: tags` publishes crates.io via OIDC; `winget.yml` on `release` | `actions/attest@v4` per leg | no | Tier S not followed: 23 tag pins |
| casey/just | Rust | 2 | `release.yaml` on `push: tags`, 10-leg matrix, then checksum and docker jobs | none | yes (Tier L, exact tags) | no root `permissions:` |
| atuinsh/atuin | Rust | 10 | cargo-dist generated `release.yml` on `push: tags` + PR, beta-release, docs, docker | `actions/attest-build-provenance@v4` | yes (Tier L, partial `@v7`, `--no-narrow`) | vendored trees under `vendor/` carry 3 workflow files |
| getsops/sops | Go | 5 | goreleaser on `push: tags`, SLSA generic and container provenance via reusable workflows | SLSA generator + cosign | no | SHA-pinned, root `contents: read` |
| mikefarah/yq | Go | 9 | `release.yml` on `push: tags` (`v4.*`, `draft-*`), cosign sign-blob, snap and docker on `release`; a Docker action (`action.yml`) | cosign bundle | no | SHA-pinned, root `permissions: {}` |

## Runs

### Gate (rule, steps 1 to 8), all five trees

Run as written. Step 1 prints the shellcheck path and version. Step 2 ends 123 on all five (findings). Step 3 ends 13 or 14 (zizmor findings). Step 5 prints `did not run: schema layer, no vendored github-action.json (GHA-GATE-15)` on all five (expected: no tree vendors the schema). Steps 6 and 8 print nothing on all five. Step 7 prints job lines.

| repo | actionlint | zizmor findings (error / warning / help) | step 4 (WARN lines) | step 7 MUST lines |
|---|---|---|---|---|
| zoxide | labels fine, shellcheck infos | 23 unpinned-uses, cache-poisoning, dangerous-triggers, 3 excessive-permissions; 7 archived-uses (actions-rs/*) | clean | 2 (`release.yml:14`, `winget.yml:6`) |
| just | shellcheck infos | unpinned-uses none (Tier L), excessive-permissions | **1 WARN, gate red** (lockfile text, D01) | 7 (root absent) |
| atuin | `$/` rejected 8 times, `depot-ubuntu-24.04` unknown | unpinned-uses, template-injection `release.yml:80`, cache-poisoning `release.yml:135`, unpinned-images `release.yml:111` | **1 WARN, gate red** (lockfile text, D01) | 3 printed, 4 expected (D02) |
| sops | shellcheck infos | 25 total, no error-level | clean | 0 |
| yq | shellcheck infos | 31 total | clean | 1 (`popular-prs.yml:27`, root write) |

Verdicts, step 7 and step 3: every `job_permissions.awk` line on zoxide, just, sops and yq is a TRUE finding with the right MUST/SHOULD severity (roots checked by hand). atuin is wrong, see D02.

### Depth-file fences, per file (hits, verdicts)

| fence | result on the five trees | verdict |
|---|---|---|
| untrusted-input 01 (run_expr + `${{` greps) | just `release.yaml:26,226,227,232` put `github.ref_name` into `run:` on a tag trigger; yq `docker-release.yml:54` reads `GITHUB_REF` (env, fine) | TRUE (just: GHA-SEC-01, ref_name is attacker-class on tag triggers). `args:` and `*cmd*` key hits in the GHA-SEC-02 grep (zoxide `args: --release ... ${{ matrix.target }}`) are noise: reading grep, said so |
| untrusted-input 02, 03 | just `release.yaml:27,29,237` GITHUB_OUTPUT writes, literals | TRUE read, passes |
| tokens 01 persist-credentials | zoxide cd/ci/release lack it; sops/yq/atuin partly | TRUE (GHA-SEC-09) |
| tokens 02 | job_permissions lines as above; credential-scope list | TRUE |
| tokens 04 (OIDC, environments) | `gh api .../actions/oidc/customization/sub` returned `{"use_default":true,...}`; no environment on zoxide/sops release | TRUE (GHA-TOK-05) |
| triggers 01 to 03 | no `pull_request_target` anywhere; yq codeql/scorecard/popular-prs and zoxide no-response scheduled without dispatch or alert job | TRUE per row, severity questionable (D10) |
| supply-chain 02 Tier S | zoxide 23 hits, sops 2 (`.release/Dockerfile:1 FROM debian:bookworm-slim`, `cli.yml:120 curl -O ...vault_...zip`), yq 9 | TRUE |
| supply-chain 02 Tier L | just: 0 hits. atuin: 42 lines | just TRUE-clean. atuin: 3 vendored workflow files false (D03), `github/gh-actions-lock@verify/v0.5.1` flagged but is the lockfile verifier (D05), partial `@v7` TRUE |
| supply-chain 03 | zoxide `dependabot.yml`: ecosystem 1, `default-days` 0; sops 4/0 | TRUE (cooldown absent) |
| cache 01, 02 | zoxide `release.yml:69` Swatinem/rust-cache in a job with `contents`, `id-token`, `attestations` write | TRUE (GHA-CACHE-01). atuin `release.yml` NOT listed although its jobs hold `id-token: write` (D02) |
| run-control 03, 04, 05 | no gate job in any tree (every file listed by the GHA-FLOW-01 grep); `rules/branches/main` length 0 (zoxide) and 1 (atuin) | TRUE. FLOW-09 regex gap D12 |
| run-control 06 | counts: just ci 4/0, release 5/0, yq release 1/0, zoxide all 1/0; `snap-release.yml` 0/0 | zoxide, just, yq TRUE. yq `snap-release.yml` is a false pass (D04) |
| run-control 07 | multi-line `run:` list; no task files | read, nothing |
| releases 02 (tag_release, FLOW-50, 51, 52) | just, sops, zoxide `cd.yml`, yq: no ancestry (TRUE); atuin `release.yml` silent (false negative D02); atuin `vendor/axoasset/...publish-crates.yml` flagged (D03) | see rows |
| releases 03, 04 | atuin `$/` and one `./` reusable-workflow caller; `gh release list` bare-major check empty; draft grep empty | TRUE-clean |
| actions 02 to 04 | yq `action.yml:9 required: true` (GHA-UNIT-03 TRUE); yq `github-action/entrypoint.sh:4 RESULT=$(eval "$1")` (GHA-UNIT-23 TRUE); atuin `./` caller (see D05 note) | TRUE |
| agents-in-workflows 01 to 05 | no agent action in any tree; octoscan absent, prints `did not run` | TRUE-clean. Block 02 alone prints `file_gate.awk: HAS is required` (D18) |
| lint-stack 02, 05, 06 | atuin: `allow-dirty = ["msi"]` in `dist-workspace.toml:17` (GHA-FLOW-55 TRUE); FLOW-54 first command lists `actions.lock` on just and atuin (D06) | see D06 |
| lint-stack 04 | `gh api .../code-scanning/default-setup` returns a 403 JSON body, exit 0 (D13) | cannot run as written with a normal token |
| lint-stack 03, supply-chain 04 | unset `GATE_LOG`, `BAD_SHA`: print the `:?` message, exit 2 | TRUE guard works |
| `checks/*` | `selftest.sh`: `selftest ok: 13 checks`. `docker_final_stage.sh` prints `did not run: no action.yml listed`, rc 2, on trees without one (matches doc). `local_actions.sh` clean everywhere | held. `copilot_setup.awk` run on non-copilot `action.yml` prints `jobs: 0 (want 1)`: out of contract use, not a defect |
| inline cells | `zizmor --offline --persona regular .` runs, 27 findings on atuin; `gh actions-lock --verify --fail-on-warning` | latter cannot run (D09) |

### ci-review (literal) on zoxide

```text
# CI review: ajeetdsouza/zoxide
scope: 6 files (GitHub 6, GitLab 0), 1 unit; generator flag: none
read: D1 clean, D3 findings, D4 findings, D5 findings, D6 findings, D9 findings, D10 not graded (no agent file), D11 findings

## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GHA-CACHE-01, GHA-TOK-02 | .github/workflows/release.yml:69 | a poisoned rust-cache entry (any PR run of the same workflow writes the same key space) runs inside the job that later signs and attests with id-token and contents write | check: `release.yml` listed by `file_gate.awk` (HAS id-token write, LACKS cache-mode none); read: `uses: Swatinem/rust-cache@v2.9.3` | set `cache-mode: none` and build in a job without write scopes |
| 2 | MUST | GHA-TOK-01 | .github/workflows/release.yml:14 | root grants contents, id-token and attestations write; the job has no block, so the PR leg also runs with them | check: `job release has no permissions block; root grant: write -> MUST` | root `permissions: {}`, per-job blocks |
| 3 | MUST | GHA-FLOW-50 | .github/workflows/cd.yml:3 | any contributor pushing a `v*.*.*` tag from a side branch publishes that commit to crates.io through the OIDC token | check: `cd.yml: no ancestry` and `no full fetch` | ancestry job with `fetch-depth: 0` before `publish-crates-io` |
| 4 | MUST | GHA-SEC-09 | cd.yml:14, ci.yml:24, release.yml:52 | checkout leaves the token in `.git/config`, readable by every later step including the cache restore | check: `file_gate.awk` lists the three files | `persist-credentials: false` |
| 5 | MUST | GHA-FLOW-12 | cd.yml, release.yml | a hung leg holds a write token for 6 h | grep: counts 1 runs-on, 0 timeout-minutes | `timeout-minutes` on every job |
| 6 | MUST | GHA-FLOW-09 | release.yml | two pushes to main both create a draft release | check: FLOW-09 block lists `release.yml` | concurrency group, `cancel-in-progress: false` |
| 7 | MUST | GHA-PIN-01 | release.yml:52-62 and 20 more | a moved tag of `actions-rs/*` (archived 2023-06-18) or `SebRollen/toml-action` runs inside the credential job | tool: 23 `error[unpinned-uses]`; 7 `warning[archived-uses]` (GHA-PIN-10) | SHA pins; replace archived actions |
| 8 | SHOULD | GHA-FLOW-32 | no-response.yml | cron alert goes to the last editor | check: FLOW-32 block lists it | alert job, or accept (see D10) |

ran: actionlint 1.7.12, zizmor 1.33.1 (pedantic, online=yes), shellcheck 0.11.0, 9 awk and sh checks, selftest ok 13
did not run: schema layer (no vendored schema); settings GHA-TOK-05 (no environments listed), GHA-FLOW-03 (rule list length 0); GHA-GATE-12 (403)
green does not cover: GHA-SEC-05, GHA-SEC-06, GHA-FLOW-06, GHA-FLOW-12 residual
Verdict: block
```

Refute step: finding 1 survives (release job also runs on `pull_request` per `release.yml:2-6`, guard `github.ref == 'refs/heads/main'` is on the attest step only, not on the cache). Finding 3 survives: no tag ruleset exists (`gh api .../rulesets` returned `[]`).

### ci-review (literal) on atuin

```text
# CI review: atuinsh/atuin
scope: 20 files, of which 3 are vendored workflow files under vendor/ (D17), generator flag: .github/workflows/release.yml ("autogenerated by dist")
read: D3 findings, D4 findings, D6 findings, D8 findings, D9 findings, D11 findings

## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GHA-FLOW-50 | .github/workflows/release.yml:41-45 (source: dist-workspace.toml) | a tag pushed from any branch builds, attests and publishes; `on:` includes `pull_request` | read: `push: tags:` + `"id-token": "write"` lines 116-118 and 341; check silent (D02) | route to the dist source; ancestry job |
| 2 | MUST | GHA-TOK-01 | docs-main.yml:21, docs-release.yml:16 and 33 | root `contents: write`, three jobs without block | check: root grant write -> MUST | per-job blocks, root `{}` |
| 3 | MUST (PLAUSIBLE) | GHA-PIN-03 | release.yml:59 and 30 more `@v7`/`@v8` | Tier L file contains partial majors, `AGENTS.md:107-110` documents `--no-narrow` as deliberate because `dist plan` fails on a rewritten file | grep: Tier L block prints 33 live lines | see D05: the row has no generator exception |
| 4 | MUST | GHA-PIN-04 | release.yml:111 | `container: ... image` unpinned in the build job | tool: `error[unpinned-images]` x2 | digest |
| 5 | MUST | GHA-CACHE-01 / zizmor cache-poisoning | release.yml:135 | `actions/setup-node` with cache in the job holding id-token | tool: `error[cache-poisoning]` | `cache: false` |
| 6 | MUST | GHA-SEC-01 | release.yml:80 | `github.ref_name` interpolated into a `run:` through `format()` | tool: `error[template-injection]`; check: run_expr lists it | env mapping |
| 7 | SHOULD | GHA-FLOW-55 | dist-workspace.toml:17 | `allow-dirty = ["msi"]` removes the generator drift guard for the MSI installer | grep: block GHA-FLOW-55 | dated reason + CODEOWNERS entry |

ran: actionlint 1.7.12, zizmor 1.33.1 (pedantic, online=yes), shellcheck 0.11.0, 9 checks
did not run: schema layer; settings (rulesets read: one branch ruleset, no tag ruleset); gh actions-lock --verify (extension absent, D09)
green does not cover: GHA-FLOW-06, GHA-SEC-05, GHA-SEC-06
Verdict: block
```

Refute step: finding 3 is kept PLAUSIBLE: the row's severity is MUST and the only guard that could hold (generated file, GHA-FLOW-56 routes the finding to the source) leaves the tier choice unresolved for generator-owned files. Finding 6: the format() expression reads `github.ref_name`, guarded by `!github.event.pull_request`, but a tag push still reaches it, so it stands.

### Author checklist on one unit: yq `action.yml` (Docker action)

| step of github-action-author | result |
|---|---|
| 1 kind | Docker, justified (needs Linux tool image). TRUE |
| 2 contract | `inputs.cmd.required: true` and nothing enforces it in `entrypoint.sh`: GHA-UNIT-03 finding. Output `result` has a description. No `pre/post`. Runtime `docker` fine |
| 2 entrypoint | `RESULT=$(eval "$1")` on `args: - ${{ inputs.cmd }}`: the skill's step says "No rule row owns this yet" (`github-action-author/SKILL.md:148`) while `actions.md:100` defines GHA-UNIT-23: stale (D08). The grep of step 5 does find it |
| 3 pin | `image: docker://mikefarah/yq:4-githubaction@sha256:...` pinned. TRUE |
| 5 gate | `docker_final_stage.sh` is quiet on `docker://` images; reproduced on a scratch repo with `image: Dockerfile` and yq's Dockerfile: prints `Dockerfile:7: USER in the final stage (MUST)` for `USER root` (D07) |

## Artifact defects

| id | file:line in the shipped artifact | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| D01 | `rules/github-actions-quality.md:42` (Gate step 4), `skills/github-actions-quality-reference/lint-stack.md:99` (GHA-GATE-08) | Step 4 fails the gate on any `WARN` line. zizmor 1.33.1 prints `WARN collect_inputs: ... one or more inputs uses a GitHub Actions workflow lockfile` on every repository that has `actions.lock`. The known-WARN list names five degradations and not this one, so every Tier L repository goes red with nothing to fix | just and atuin: `grep -n -E -e '^ *WARN ' "$ZERR"` prints line 2 (re-run outside the gate, same text). 2 of 5 trees | match only the known degradation texts, or `grep -v 'uses a GitHub Actions workflow lockfile'`; add the text to the benign list | false-positive |
| D02 | `checks/tag_release.awk:10-11` (credential regex), `checks/job_permissions.awk:11-15` (`inroot` key regex `[A-Za-z-]+:`), every `id-token:[[:space:]]*write` fence regex (`cache-and-artifacts.md` GHA-CACHE-01, `run-control.md` FLOW-09, `tokens-and-oidc.md` TOK-05) | All assume unquoted keys. cargo-dist output writes `"contents": "write"`, `"id-token": "write"`. Results on atuin `release.yml` (tag push, attests, id-token write on lines 116-118 and 341, no ancestry): `tag_release.awk` silent (false negative for GHA-FLOW-50), `job_permissions.awk` reads the root as `none` and prints SHOULD where the root is write (MUST), the CACHE-01 file gate does not list it | atuin `release.yml:17-18,116-118`; `gate.atuin.out`: `release.yml:49 ... root grant: none -> SHOULD` | accept `["']?` before and after each scope key and value (`["']?id-token["']?:[[:space:]]*["']?write`); add a quoted-key fixture twin | false-positive (inverse: false negative) |
| D03 | `releases.md:54`, `supply-chain.md:65-69`, `actions.md:71-100` and every fence using `':(glob)**/.github/workflows/*.yml'` | Depth fences glob `**/.github/workflows`, the Gate uses the root path. A vendored copy of another project's CI is read as live. atuin has `vendor/axoasset/.github/workflows/{publish-crates,rust}.yml` and `vendor/bash-preexec/.github/workflows/bats.yaml`: Tier L fence prints 13 vendored lines (`actions/checkout@v3`, `dtolnay/rust-toolchain@stable`), `tag_release.awk` prints `vendor/axoasset/...publish-crates.yml: no ancestry` and `no full fetch`. `tokens-and-oidc.md` GHA-TOK-06 alone excludes `**/vendor/**` | `gh-cli-release/atuin`: 46 tracked files under `vendor/` | use the root pathspec as the Gate does, or add `':(exclude,glob)**/vendor/**'` and `**/third_party/**` to the shared pathspec | false-positive |
| D04 | `run-control.md:166-168` (GHA-FLOW-12 and 28 counts), `:82` (FLOW-04), the `^    (strategy\|outputs):` fence of FLOW-15 | `grep -c '^    runs-on:'` and `^    timeout-minutes:` assume 2-space job indent. yq `snap-release.yml` indents jobs 4 spaces (`environment: snap`, `secrets.STORE_LOGIN`, publishes to the Snap store): counts 0 and 0, "equal", no finding, no timeout set | `out/yq/run-control.06.out`: `snap-release.yml:0` twice; file lines 11-14 | count `^ +runs-on:` and `^ +timeout-minutes:` and compare per job with awk, or note the indent limit like `run_expr.awk` does | false-positive (inverse: false negative) |
| D05 | `supply-chain.md:53` (GHA-PIN-03), Tier L regex `supply-chain.md:65`, `lint-stack.md:152` (FLOW-54) | (a) "never pass `--no-narrow`" and "write exact `vX.Y.Z`" have no exception for a generator-owned workflow. atuin's dist-generated `release.yml` fails `dist plan` when the tool narrows `@v7`, so the project documents `gh actions-lock --no-narrow` (`AGENTS.md:107-110`). The artifact's own FLOW-56 sends the fix to the generator source, which cannot take exact tags. (b) The Tier L regex flags `github/gh-actions-lock@verify/v0.5.1`, the platform's own lockfile verifier (`actions-lock.yml:26`), as a violation | atuin `AGENTS.md:107-110`, `actions-lock.yml:4-6,26`, Tier L fence output 33 live lines | add: a file with a generator marker may keep partial tags with `--no-narrow` when the generator rejects narrowing, recorded in the lockfile commit; allow-list `github/gh-actions-lock@verify/v*` in the Tier L regex; say what to do when both rows conflict | severity |
| D06 | `lint-stack.md:157-160` (GHA-FLOW-54 fence) | First command lists any `.github/workflows/*` file with `generated` in the first 5 lines: it lists `actions.lock` (header `This file is machine-generated by gh actions-lock`, just and atuin). Second command (drift guard) knows `git diff --exit-code`, `generate --check`, `check_integrity` and not cargo-dist's guard: `dist plan` in the `plan` job fails when `release.yml` is stale. A literal agent concludes "generated file, no guard" on atuin although the tool guards it | `gh-cli-release/just/.github/workflows/actions.lock:1-3`; atuin `release.yml:1`, `AGENTS.md:110` | exclude `actions.lock` from the first list; add `dist plan\|dist generate` to the guard regex or name dist as a guarded generator | false-positive |
| D07 | `checks/docker_final_stage.sh:27`, `actions.md:99` (GHA-UNIT-15) | Flags every final-stage `USER` as MUST, including `USER root`. GitHub's Dockerfile-support page recommends running as root, and `USER root` does not block `GITHUB_WORKSPACE`. yq's Dockerfile has `USER root` (comment cites the docs) | reproduced: scratch repo with `image: Dockerfile` and yq `github-action/Dockerfile`: `Dockerfile:7: USER in the final stage (MUST)`, rc 1 | flag only a `USER` other than `root`/`0`/`root:root`; add a `USER root` good fixture | false-positive |
| D08 | `skills/github-action-author/SKILL.md:148` | "No rule row owns this yet; step 5 greps for it" is stale: GHA-UNIT-23 (`actions.md:100`, listed in the rule index) owns the entrypoint-eval rule and block GHA-UNIT-23 exists. A reader is told no row exists and cites none | yq `github-action/entrypoint.sh:4` is exactly the GHA-UNIT-23 hit | replace the sentence with "GHA-UNIT-23 owns this" | fact |
| D09 | `supply-chain.md:53` (GHA-PIN-03 verification `gh actions-lock --verify --fail-on-warning`), `ci-review/references/github.md` PIN rows | The command is the row's only verification, and `gh` has no such command here: `unknown command "actions-lock" for "gh"`. No file in the set tells how to install the extension (grep `extension install`: none). The repository exists (`github/gh-actions-lock`, release v0.5.1) | run on just: error text above | add `gh extension install github/gh-actions-lock --pin v0.5.1` to the PIN-03 row and a `did not run: gh actions-lock` rule | cannot-run |
| D10 | `triggers.md:90` (GHA-FLOW-32, MUST) | "Every scheduled workflow gets an alert job that `needs:` every other job" is MUST with no scope. 4 of 4 scheduled housekeeping or scanner workflows in two trees break it: yq `codeql.yml`, `scorecard.yml` (GitHub starter templates, one job each, nothing to `needs:`), `popular-prs.yml`; zoxide `no-response.yml`. FLOW-33 (heartbeat) has the qualifier "whose silence is harmful", FLOW-32 does not | yq and zoxide FLOW-30/32 outputs (3 and 1 files) | SHOULD for scanner and housekeeping schedules; MUST where a missed run causes harm (release, publish, security sync), reuse the FLOW-33 qualifier | severity |
| D11 | `rules/github-actions-quality.md:75` (Non-Negotiable 19), `releases.md:46` (GHA-FLOW-50, MUST) | Ancestry job on every credentialed `push: tags` release is MUST. 5 of 5 good, attested projects omit it (zoxide, just, sops, yq, atuin), and none has a tag ruleset (`gh api .../rulesets` shows no `target=tag` row on any). No alternative control is accepted in the row. Not measured: whether any of them ever shipped an off-branch tag | `tag_release.awk` on the five trees; rulesets output | keep MUST where no tag ruleset restricts creation; accept an active tag ruleset limiting `v*` creation to maintainers as the equivalent (GHA-FLOW-53 is already in the set) and drop to SHOULD | severity |
| D12 | `run-control.md:133` (GHA-FLOW-09 block) | Publish-scope regex is `(id-token\|packages\|pages): *write`. The rule's credential-job definition (rule line 27) also names `contents` and `deployments`, and `run-control.md` GHA-FLOW-12 block uses all five. A workflow whose only write scope is `contents: write` (the common `softprops/action-gh-release` shape: just `release.yaml:255`, zoxide `winget`-style jobs) is not listed. Not demonstrated as a silent miss on a tree (just is listed through another job) | regex comparison; just `release.yaml:198,255` | use the FLOW-12 scope list | false-positive (inverse) |
| D13 | `lint-stack.md:137-138` (GHA-GATE-12 first command) | `gh api .../code-scanning/default-setup` with a standard token answers 403 and prints a JSON error body on stdout. The block neither detects it nor says `did not run`; the exit status is 0. A reader sees text, not a verdict. 5 of 5 trees | `out/*/lint-stack.04.out`: `{"message":"You are not authorized to read code scanning default setup."...}` | append `--jq .languages 2>&1`, test `.message`, print `did not run: GHA-GATE-12, <status>` | procedure |
| D14 | `supply-chain.md:84` (GHA-PIN-05 regex) and no other row | No row or regex for a floating toolchain selector in a release or signing job: `toolchain: stable` (zoxide `release.yml:64`, `ci.yml:32`, plus `dtolnay/rust-toolchain@stable` at `cd.yml:16`), `check-latest: true` with `go-version: '^1.20'` (yq `release.yml:19-21`, job holds `id-token: write` and signs with cosign), `go install ...@v2.17.1` and `apt-get install rhash` in the same job. PIN-05's `version:` key regex matches none of them | `supply-chain.02.out` has no line for these | new SHOULD row: pin the toolchain version in jobs that sign, attest or publish; extend the PIN-05 regex with `toolchain:`, `check-latest: true`, `go-version: .?[\^~>]` | missing-rule |
| D15 | none (no row names it) | Publish decision derived from commit-message text. zoxide: the attest and release steps run when `github.ref == 'refs/heads/main' && startsWith(github.event.head_commit.message, 'chore(release)')` (`release.yml:117-119,126-128`), in a workflow that also runs on `pull_request` and `workflow_dispatch` with root write. A squash merge takes the PR title, which a fork author chooses, so the release gate is a collaborator-or-attacker-class string. GHA-SEC-04 covers bot-actor gates only | zoxide `release.yml:2-6,118-128` | new MUST candidate: never authorise attest, release or publish by commit message, PR title or branch name; use a tag, an environment with policy, or a dispatch input checked against live permission | missing-rule |
| D16 | none (nearest: GHA-UNIT-19, units only) | Publish-before-verify and checksum-after-publish. just: each matrix leg publishes its archive with `draft: false` (`release.yaml:122-130`), then a separate `checksum` job re-downloads the already public assets with `gh release download` and publishes `SHA256SUMS` (`release.yaml:157-185`): the checksum covers whatever is on the release, not the build output, and the assets are public for the window in between. zoxide: each of 12 matrix legs calls `softprops/action-gh-release` on the same draft with `tag_name: ""` (`release.yml:126-137`) | just `release.yaml:122-185`, zoxide `release.yml:126-137` | new SHOULD candidate: build legs upload to a draft or an artifact; one job computes checksums and attests from the build output and publishes once | missing-rule |
| D17 | `skills/ci-review/SKILL.md:95` (step 1 list) | The GitHub file list uses `**/` globs, so vendored copies of other projects' workflows enter scope (atuin: 3 files in a 20-file scope). The skill says nothing about vendored trees, and step 3 runs the checks over the same list | atuin scope count 20, vendor lines 3 | exclude vendored paths in the list command and say so under `read:` | procedure |
| D18 | `agents-in-workflows.md:42` (AGENT_HAS defined in block 1; blocks 02 to 05 use it) | A later block run on its own prints `file_gate.awk: HAS is required` once per command (stderr). Intro says "same shell" but the blocks carry no guard like the `GATE_LOG:?` and `BAD_SHA:?` blocks do. Stderr noise reads as per-file errors | `out/atuin/agents-in-workflows.02.err`: 3 lines; `.03.err`: 4 lines | first line of each dependent block: `: "${AGENT_HAS:?run block 1 first}"` | procedure |

## Uncovered mechanisms

Hand reading of the five release paths against the rule set (grep of the depth files for the named terms first).

| # | mechanism | where | class |
|---|---|---|---|
| U1 | Release authorised by commit message prefix (`startsWith(head_commit.message, 'chore(release)')`) on a workflow that also builds on PRs with root write scopes | zoxide `release.yml:117-129` | **new failure class** (D15). Adjacent to GHA-SEC-04 (identity gates) but the gated value is content, not an actor |
| U2 | Per-leg publishing and checksum-after-publish: assets go public before verification; checksum computed from the published copy | just `release.yaml:122-185`; zoxide `release.yml:126-137` | **new failure class** (D16). GHA-UNIT-19 names the draft/publish order for units only |
| U3 | Floating toolchain and unpinned tool installs in a signing job (`toolchain: stable`, `check-latest: true`, `go install` then `apt-get install`) | zoxide `release.yml:64`; yq `release.yml:19-21,40-43` | instance of GHA-PIN-05 (regex gap) or a new row beside it (D14). GHA-TOK-02 (no install code in a credential job) is the covering rule for the install half |
| U4 | Quoted JSON-style YAML keys defeat the line-based checks | atuin `release.yml:17-18,116-118` | instance of the check-script blind spot already listed as "Block-style YAML only" in `tag_release.awk`; no row says the Gate is blind to quoted keys (D02) |
| U5 | Generator-owned workflow cannot satisfy Tier L exactness; project uses `--no-narrow` deliberately | atuin `AGENTS.md:107-110` | conflict between GHA-PIN-03 and GHA-FLOW-54/56 (D05); no new class |
| U6 | Archived third-party actions in the release job (`actions-rs/toolchain`, `actions-rs/cargo`, `actions-rs/install`; archived 2023-06-18) | zoxide `release.yml:62,74,79,86,91` | instance of GHA-PIN-10, detected by zizmor `archived-uses` (7 hits); held |
| U7 | `release` workflow also triggers on `pull_request` with root `contents: write`, `id-token: write`, `attestations: write` and the guard is only on later steps | zoxide `release.yml:2-12`; atuin `release.yml:41-43` | instance of GHA-TOK-01/GHA-TOK-02; no row says "a release workflow with a PR trigger holds no write scope on that leg" |
| U8 | `pull_request` run of the full release matrix burns the same cache key space the release leg later restores | zoxide `release.yml:66-70` (`key: ${{ matrix.target }}`, same on `ci.yml`) | instance of GHA-CACHE-01/GHA-CACHE-02 |

## What held

- Gate steps 1 to 8 ran as written under dash on five trees, no syntax error, no hang (zizmor 4 to 8 s each). The `workflow[s]` pathspec works.
- Step 7 (`job_permissions.awk`) gave the right MUST or SHOULD on zoxide (release write root), just (absent root, 7 MUST), sops and yq (read and `{}` roots).
- `tag_release.awk` found the real off-branch hazard on zoxide `cd.yml`, just, sops and yq `release.yml`, and the release-event variant on yq `docker-release.yml`, `snap-release.yml` and zoxide `winget.yml`.
- Canaries printed on empty lists; the `GATE_LOG:?` and `BAD_SHA:?` guards stopped with their message.
- GHA-UNIT-23 grep found `eval "$1"` in yq's entrypoint (`github-action/entrypoint.sh:4`); GHA-UNIT-03 found its `required: true`.
- GHA-SEC-01 `run_expr.awk` surfaced `github.ref_name` inside `run:` on a tag trigger (just `release.yaml:26,226-232`; atuin `release.yml:80`).
- Tier L fence returned 0 hits on just (a correct Tier L tree), and listed 33 live partial pins on atuin.
- actionlint rejected `uses: $/...` exactly as the rule predicted (atuin `docs-main.yml:31-33`, `docs-release.yml:27-48`), and the GHA-UNIT-09 two-ignore advice applies. Unknown label `depot-ubuntu-24.04` is the shim case of GHA-GATE-03.
- zizmor `archived-uses`, `cache-poisoning`, `template-injection` and `unpinned-images` fired where the rows say they will; online mode ran with no degradation WARN on the three Tier S trees.
- FLOW-55 grep found `allow-dirty = ["msi"]` in atuin's `dist-workspace.toml`.
- `selftest.sh`: `selftest ok: 13 checks`. `docker_final_stage.sh` and `local_actions.sh` follow their documented exit codes (2 with `did not run: no action.yml listed`).
- ci-review steps 1 to 7 are followable literally; the report format and refute step produced a usable block verdict on both trees. The `job_permissions` warning in "What agents get wrong" (one MUST per job) matched the roots measured (just 7 lines, all genuine because its root is absent).
