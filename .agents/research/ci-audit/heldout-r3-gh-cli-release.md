---
title: Held-out validation r3, GitHub Rust and Go CLI release pipelines
round: 3
slice: gh-cli-release (Rust and Go command-line tools, tag-driven releases, cross-compile matrices, attestations)
repos:
  - cargo-bins/cargo-binstall@444ecfb44aeead7d85db200271f6954450a1f074
  - sigstore/cosign@0958676c7dda55b65384b38942fa787780d22e15
  - gitleaks/gitleaks@5f6ec56cfa6f8c67648d863582c7ae2f206d5c1c
  - golangci/golangci-lint@d83bed39bbd1605e9a85a8d6e082be4600afd851
  - helix-editor/helix@ffcec2edeb996a0169ca50e5d3e707cf1a1fb4b4
date: 2026-12-11
artifact_set: rules/github-actions-quality.md, skills/github-actions-quality-reference/ (12 depth files, checks/), skills/ci-review/, skills/github-action-author/
tools: actionlint 1.7.12, zizmor 1.33.1 (online, GH_TOKEN from gh auth token), shellcheck 0.11.0, check-jsonschema 0.40.0 (builtin vendor.github-actions), dash as sh, gawk and mawk, gh (read-only GET calls)
---

# Held-out validation r3: gh-cli-release

Scope: the artifacts, not the repositories. A repository defect appears only as evidence that a row fires, misfires or is silent.

Method notes:

- Disjointness: the five repositories were grepped (owner/name) in `github-exemplars.md`, `gitlab-exemplars.md` and every `heldout-r1-*`/`heldout-r2-*` report: 0 hits. Used in r1/r2: ripgrep, fd, nushell, cli/cli, goreleaser, zoxide, just, atuin, sops, yq. Candidates dropped after a clone showed no attestation or no release workflow: sharkdp/bat, orhun/git-cliff, derailed/k9s, starship, yazi. None of the five is in the fleet. gitleaks has no attestation step (goreleaser Docker image on `release: published`); it stays for the Go tag-release shape.
- Gate: the fence of `rules/github-actions-quality.md` was extracted and run as written on each tree root, with `CHECKS` set from the prose line above the fence (the fence itself does not set it). A second copy with an `echo` marker per step gave per-step output.
- Depth files: all 51 `sh` fences of the 12 depth files were extracted verbatim and each run in a fresh `sh` (dash) from every tree root (255 runs) with `CHECKS`, `GH_TOKEN`, `BASE=HEAD`, `WF_FILE` (first workflow path, later corrected to a bare file name), `BRANCH` set. `agents-in-workflows` 02-05 were re-run chained after 01. `run-control-03` was re-run with `BRANCH` from the doc's own `gh repo view` line. The verification cells of the tables are "See block ..." pointers, so the fences are the cells.
- All 11 `checks/` scripts, `selftest.sh` (awk, mawk, gawk: `selftest ok: 14 checks` each) and the author skill's step 5 commands were run.
- ci-review was followed literally (scope, gates, checks, dimensions, settings GET calls, refute, report) on golangci-lint and helix. The author checklist was applied to one unit (helix `.github/actions/rust-setup`) and to the shipped composite and self-test templates in a scratch repository.
- No docker container was started by this run. Only GET calls were made. Clones are deleted at the end.

## Repositories

| repo | CLI | workflows | release shape | attestation | tier | notes |
|---|---|---|---|---|---|---|
| cargo-bins/cargo-binstall | Rust | 11 + root `action.yml` + 1 local composite | `release.yml` on `pull_request: closed` (merged release PR) calls `release-cli.yml` then `release-packages.yml`; draft release, crates.io OIDC publish, `actions/attest` | `actions/attest@v4.2.2` | S | has `.github/zizmor.yml` (disables `artipacked`, `self-repository`), `tests-pass` gate jobs |
| sigstore/cosign | Go | 19 | `cut-release.yml` dispatch, calls `sigstore/community/.../reusable-release.yml@main`; `validate-release.yml` on PR | cosign verify jobs, `kind-verify-attestation.yaml` | S | `ubuntu-26.04-arm` in 2 matrices; 5 MUST from the permissions check |
| gitleaks/gitleaks | Go | 3 | `release.yml` on `release: published`, Docker build and push to ghcr and Docker Hub; goreleaser runs outside CI | none | S | tag ruleset "Protect semver release tags" |
| golangci/golangci-lint | Go | 9 | `release.yml` on `push: tags: v*`, goreleaser (`version: latest`), snap, AUR, `actions/attest` twice; `post-release.yml` on `release: published` | `actions/attest@v4.2.2` x2 | S | tag ruleset "Tag protections" (`~ALL`, creation, update, deletion); no gate job, required checks are matrix legs |
| helix-editor/helix | Rust | 4 + 1 local composite | `release.yml` on `push: tags` and on PRs touching the file (preview mode), 6-leg matrix, `publish` job attests and uploads | `actions/attest-build-provenance@v4` | S | first-party actions at `@v7`, third party SHA-pinned |

## Runs

Counts below come from the Gate output unless named otherwise. "TRUE" = the hit is the defect the row names. "FP" = the pattern misfires.

### cargo-binstall

- Gate: shellcheck 0.11.0 printed. actionlint: 8 lines (3 not shellcheck): `ci.yml:10` required input with default (TRUE, GHA-UNIT-02 shape), `gh-action.yml:24` `inputs.additional_key` not defined (TRUE, a concurrency group that always ends in an empty string), `release-packages.yml:95` local action without `description` (TRUE; also schema step 5 `'description' is a required property`, TRUE). zizmor 20: 10 template-injection (all `matrix.*`/`github.workspace`/`github.repository`: low-value, TRUE by the row, FP as exploit), 5 concurrency-limits and 5 undocumented-permissions (the repo has a `zizmor.yml` that does not disable them: TRUE). Step 7: 27 SHOULD lines (read root `contents: read`, jobs without a block), 0 MUST. Steps 4, 6, 8: nothing.
- Depth fences with hits and verdicts:
  - `run_expr.awk`/untrusted-input-01: 7 hits, all `matrix.arch|container|target` from literal matrices: FP (D08).
  - `local_actions.sh` and releases-03/actions-03: `uses: ./` at `gh-action.yml:72` and `release-cli.yml:61` reported "names no tracked action", root `action.yml` is tracked: FP, bug (D01).
  - expressions-02 FLOW-41: 6 `fromJSON(inputs.info).x` hits on a `required: true` string input: FP (D15).
  - actions-04: UNIT-23 `sh -c` at `e2e-tests/artifactory-mirror.sh:40,46` printed twice: TRUE read (docker exec of a literal log path), duplicate output is D12.
  - cache-and-artifacts-01/02: 18 lines each; `release-packages.yml` restores caches only when `cache` input is true (`cache: fromJSON(inputs.info).is-release != 'true'`): the repo's own guard passes GHA-CACHE-01 in the release path, the grep lists the files: FP as finding, TRUE as read list.
  - FLOW-12/28 `job_missing.awk`: 35 lines, TRUE (no `timeout-minutes` anywhere in the tree).
  - tokens-and-oidc-04: `release-cli.yml`, `release-plz.yml`, `release.yml` listed as `id-token: write` with no environment: TRUE for the crates.io trusted-publishing job (real federation).
  - TOK-02 reading: `publish` in `release-cli.yml` holds `id-token: write` and runs `uses: ./` (a local action that installs binaries), `cargo binstall -y --force rsign2`, `cargo publish`: TRUE (no check flags it; zizmor does not either; found by the TOK-02 build/install grep, block tokens-and-oidc-02).
  - GATE-06 (lint-stack-02): zizmor-action without `persona`: TRUE; `zizmor.yml` disables `artipacked` and `self-repository`: TRUE hits against the three allowed names.
- Cannot run as written: none besides placeholders (`GATE_LOG`, `BAD_SHA`, `AGENT_FILE`, `C`), which print `did not run`.

### cosign

- Gate: actionlint 71 lines, 2 not shellcheck: `e2e-with-binary.yml:41` label `ubuntu-26.04-arm` unknown (the documented GHA-F03 stale-linter FP; the shim in the rule is the answer), `tests.yaml:39` the same. 69 SC2086 `info` lines (TRUE, noise of `info` severity). zizmor 47: 3 `unpinned-uses` errors, 3 `cache-poisoning` errors, 1 `unpinned-images`, 1 `excessive-permissions` error (all TRUE). Step 7: 5 MUST, 3 SHOULD. Step 8 nothing.
- `cut-release.yml:40`: `uses: sigstore/community/.github/workflows/reusable-release.yml@main` in a job that holds `id-token: write` (GHA-PIN-01, TRUE; zizmor `unpinned-uses` agrees).
- `e2e-with-binary.yml:73`: `--certificate-identity-regexp ".*"` in a cosign verify (tokens-and-oidc-05 hit, TRUE as a wildcard identity read by the GHA-TOK-06 grep; it is test code verifying a README, so the severity reading is SHOULD at best).
- `run_expr.awk`: 2 hits, `matrix.environment` literal: FP (D08).
- Other blocks: expected hits, no misfire beyond D06 family.

### gitleaks

- Gate: actionlint 0 findings. zizmor 14: 5 excessive-permissions (3 workflows with no permissions block), 3 artipacked, 3 concurrency-limits, 2 dependabot-cooldown, 1 undocumented-permissions (TRUE all). Step 7: `gitleaks.yml:6` and `test.yml:12` MUST (root absent); `release.yml` SHOULD ("root permissions absent, every job has a block"). Schema step: not run (no `action.yml`; printed the note line).
- `tag_release.awk`: `release.yml: no ancestry (release event, release: line 4, credential line 16)`: TRUE by FLOW-62, SHOULD there, but Non-Negotiable 19 reads it as a block (D04). releases-02 printed the ruleset "Protect semver release tags" next to it: a tag ruleset exists, FLOW-62 still fires.
- supply-chain-02: `go install gotest.tools/gotestsum@latest` in `test.yml:30` (TRUE, GHA-PIN-14 reading, not a credential job so SHOULD); `gitleaks-action@... # v3` moving-major comment (TRUE, GHA-PIN-02).

### golangci-lint

- Gate: actionlint 5 lines (all SC2086 info). zizmor 20 incl. 2 `excessive-permissions` errors (`close-blank-issue.yml:10`, `new-linter-checklist.yml:12`: workflow-root `issues: write`/`pull-requests: write`; TRUE). Step 7: 2 MUST (the same two files), 13 SHOULD.
- `tag_release.awk`: `release.yml: no ancestry` (tag push `v*`; job has `contents: write`, `id-token: write`, `attestations: write`), `post-release.yml: no ancestry (release event ...)`: TRUE by FLOW-50 and FLOW-62. The ruleset "Tag protections" (`~ALL`, creation, update, deletion) is printed by the same block (D03).
- run-control-03 with the real branch: required checks are `tests-on-macos`, `tests-on-windows`, `go-mod`, `golangci-lint`, `Installation script (local) (macos-latest)`...: matrix legs and no gate job. TRUE for GHA-FLOW-02 (platform class).
- GHA-TOK-02: `release.yml` runs goreleaser (build, snap install, push) with `contents`, `id-token`, `attestations` write and Docker Hub and AUR secrets in one job: TRUE; `post-release.yml` runs `make assets/github-action-config.json` with `RELEASER_TOKEN` in step env: TRUE (build code beside a PAT).
- supply-chain-02: 7 hits. `release.yml:64` snap install (TRUE), `:85` and `pr-tests.yml:53` `version: latest` (TRUE), `release.yml:57` is inside a commented-out block (FP), `pr-checks.yml:55` `cat ./install.sh | sh` and `post-release.yml:93` `curl .../install.sh | sh` are the project testing its own installer (FP as a supply-chain finding) (D06).
- dependabot: `default-days: 0` with a comment that says it may not work: TRUE for PIN-07/08; zizmor `dependabot-cooldown` agrees.
- ci-review run below.

### helix

- Gate: actionlint 23 lines (SC2086 info only). zizmor 50 (16 `unpinned-uses` errors: every first-party action at `@v7`/`@v8`; `cache-poisoning` error at `release.yml:40`; `template-injection` error at `gh-pages.yml:35`; 4 `ref-version-mismatch`; 9 artipacked): TRUE. Step 5 schema: `ok`. Step 7: 7 SHOULD, 0 MUST (root `contents: read`).
- `tag_release.awk`: `release.yml: no ancestry`, `no full fetch`; `gh-pages.yml: no ancestry`, `no full fetch`. `release.yml` TRUE (tag push with `contents`/`id-token`/`attestations` write in `publish`). `gh-pages.yml` is a docs deploy on `tags: '*'` with `contents: write` for a gh-pages push: TRUE by the letter, doubtful as MUST (D05).
- `gh-pages.yml:35`: `OUTDIR=$(basename ${{ github.ref }})` in a `run:` of a job holding `contents: write`: TRUE GHA-SEC-01 (a tag name is collaborator-class, `$(...)` is a legal tag name).
- GHA-CACHE-01: `release.yml:40` `Swatinem/rust-cache` in `fetch-grammars`, whose artifact feeds the published binaries (TRUE, zizmor agrees); the `rust-setup` composite caches with no off switch (TRUE, author skill "Cache" bullet).
- GHA-FLOW-29: `build.yml:9` `cron: "00 01 * * *"`: TRUE (minute 0); GHA-FLOW-33 read with the file name: the last runs started 01:10, 01:11 and 01:05 UTC (a measured 5 to 11 minute drift).
- GHA-PIN-05: `curl -Lo linuxdeploy-x86_64.AppImage .../releases/download/continuous/...` then run, in the `dist` job (`release.yml:162`): not printed by the PIN-05 block (block lists `curl .* | sh` shapes and installers, this is `curl -L -o` + `chmod +x` + exec): regex gap, instance of GHA-PIN-05 (D09).
- Release-in-preview mode: `release.yml` also triggers on `pull_request` (paths) and on `push: branches: patch/ci-release-*`; the only guard of the publish steps is `if: env.preview == 'false'` with `preview: ${{ !startsWith(github.ref, 'refs/tags/') || github.repository != 'helix-editor/helix' }}`. No row (U7 of r2, see Uncovered).

### ci-review, golangci-lint (literal run)

Steps 0 to 7 followed. Scope: 11 files (9 workflows, `dependabot.yml`, root `zizmor.yml`), platform GitHub, no generator marker, Tier S. Gate: as above. Checks: `selftest ok: 14 checks`; `job_permissions.awk`, `tag_release.awk`, `job_missing.awk` ran. Settings: ruleset, environment and required-checks GETs ran; `branches/<default>` classic protection answered 403 (`did not run: GHA-FLOW-03, classic protection unreadable`).

```text
# CI review: golangci/golangci-lint@d83bed3
scope: 11 files (GitHub 11), 1 unit
read: D1 clean, D2 clean, D3 findings, D4 findings, D5 findings, D6 findings, D7 findings, D8 not touched, D9 findings, D10 not graded (no agent file), D11 findings

## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
| 1 | MUST | GHA-FLOW-50 | .github/workflows/release.yml:3 | any writer pushes tag `v9.9.9` on an unmerged commit and the job signs, attests and publishes it | check: `release.yml: no ancestry` (tag ruleset exists, restricts who tags, not which commit) | add an ancestry job before `release` |
| 2 | MUST | GHA-TOK-01 | .github/workflows/close-blank-issue.yml:10 | root `issues: write` is inherited by every job | check: `job no-blank-issue has no permissions block; root grant: write` | root `permissions: {}`, block on the job |
| 3 | MUST | GHA-TOK-01 | .github/workflows/new-linter-checklist.yml:12 | same, `pull-requests: write` root | check: same shape; tool: zizmor `excessive-permissions` | same |
| 4 | MUST | GHA-TOK-02 | .github/workflows/release.yml:20 | goreleaser, `snap install`, Docker login and AUR key run in the job that holds `id-token: write`, `contents: write`, `attestations: write` | read: `uses: goreleaser/goreleaser-action ... args: release --clean` | split build from publish, or record the SHOULD carve-out (builder contract) |
| 5 | MUST | GHA-FLOW-02 | settings | required checks are matrix legs (`tests-on-macos`, `Installation script (local) (macos-latest)`), no gate job | platform: `rules/branches/main` required contexts | add a gate job, require only it |
| 6 | SHOULD | GHA-PIN-14 | .github/workflows/release.yml:85 | `version: latest` of goreleaser in a signing job | grep: `version: latest` | pin the goreleaser version |
| 7 | SHOULD | GHA-FLOW-12 | 18 jobs | a hung job holds a runner for 360 minutes | check: `job_missing.awk` 18 lines | set `timeout-minutes` |
| 8 | SHOULD | GHA-PIN-07 | .github/dependabot.yml:11 | `default-days: 0` takes a fresh malicious release at once | tool: zizmor `dependabot-cooldown` | set a cooldown, or keep with the stated reason |

ran: actionlint 1.7.12, zizmor 1.33.1 (pedantic, online=yes), shellcheck 0.11.0, check-jsonschema 0.40.0 builtin, 5 awk checks, selftest
did not run: GHA-FLOW-03 classic protection (403); GHA-PIN-11; GHA-GATE-12 (403); agent checks (no agent file)
green does not cover: GHA-SEC-05, GHA-SEC-06, GHA-FLOW-06, GHA-FLOW-12, GHA-TOK-02
Verdict: block
```

Follow-the-skill friction in this run: step 2.2 says read by output (done); step 4.2 says run verification blocks "only for the dimension in hand, capped": the PIN-05 block returned 3 false positives (D06); the `claim scan` of step 7 ran clean. No dead end.

### ci-review, helix (literal run)

Scope: 6 files (4 workflows, 1 local action, `dependabot.yml`), Tier S, no generator marker. Gate and checks as above; settings GETs ran (environment `github-pages` null policy and no rules, ruleset read, 403 on classic protection).

```text
# CI review: helix-editor/helix@ffcec2e
scope: 6 files (GitHub 6), 1 unit
read: D1 findings, D2 findings, D3 findings, D4 findings, D5 findings, D6 findings, D7 clean, D8 findings, D9 findings, D10 not graded (no agent file), D11 not touched

## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
| 1 | MUST | GHA-SEC-01 | .github/workflows/gh-pages.yml:35 | a tag named `$(curl${IFS}x|sh)` runs in a job with `contents: write` | tool: zizmor `template-injection` error; check: `run_expr.awk` `${{ github.ref }}` | map to `env:` |
| 2 | MUST | GHA-CACHE-01, GHA-TOK-02 | .github/workflows/release.yml:40 | a poisoned `rust-cache` entry runs in `fetch-grammars`, whose artifact is bundled into the signed release | tool: zizmor `cache-poisoning` error | `cache: false` on the release path |
| 3 | MUST | GHA-FLOW-50 | .github/workflows/release.yml:4 | an off-branch tag reaches `publish` (`contents`, `id-token`, `attestations` write) | check: `no ancestry`, `no full fetch` | ancestry job |
| 4 | MUST | GHA-PIN-01 | .github/workflows/release.yml:33 | first-party `actions/checkout@v7` in the release workflow moves with the tag | tool: zizmor `unpinned-uses` x16 | SHA pin with exact version comment |
| 5 | SHOULD | GHA-PIN-05 | .github/workflows/release.yml:158 | `linuxdeploy` AppImage fetched from `releases/download/continuous` and executed | read: `curl -Lo linuxdeploy-x86_64.AppImage ...` | versioned URL plus digest |
| 6 | SHOULD | GHA-FLOW-29 | .github/workflows/build.yml:9 | cron minute 0 | grep: `cron: "00 01 * * *"` | minute 17 |
| 7 | SHOULD | GHA-FLOW-12 | 8 jobs | no timeout on the release `publish` job | check: `job_missing.awk` | set timeouts |

ran: actionlint 1.7.12, zizmor 1.33.1 (pedantic, online=yes), shellcheck 0.11.0, check-jsonschema 0.40.0 builtin (ok), 5 awk checks, selftest
did not run: GHA-FLOW-03 classic protection (403); GHA-PIN-11; GHA-GATE-12 (403); agent checks (no agent file)
green does not cover: GHA-SEC-05, GHA-SEC-06, GHA-FLOW-06, GHA-FLOW-12
Verdict: block
```

Not written as findings because no row fits (see Uncovered): the preview-mode publish guard on a PR-triggered release workflow (U1), `overwrite: true` on release assets (U2).

### Author checklist, unit helix `rust-setup` (composite) plus shipped templates

Steps 1 to 5 applied to `.github/actions/rust-setup/action.yml`: kind composite (correct); inputs `toolchain`, `cache-key` `required: true` with no code-side check (GHA-UNIT-03, TRUE; the actions-02 fence printed both lines); `cache-grammars` default `'false'` quoted (held); cache with no off switch (author "Cache" bullet, TRUE); `actions/cache@v5` tag pin, `dtolnay/rust-toolchain@... # master` (GHA-PIN-01/02, TRUE); no outputs (composite_outputs.awk silent, correct); no pre/post (silent, correct). Step 5 commands on the unit alone: all silent (correct). Dead ends found while following the skill: the `.git/info/exclude` command (D02) and `local_actions.sh` on the shipped self-test template (D01).

## Artifact defects

| id | file:line in the shipped artifact | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| D01 | `skills/github-actions-quality-reference/checks/local_actions.sh` (`refs()` prints `LINE<TAB>PATH<TAB>KIND<TAB>REPO`, `check_files` reads with `IFS=<tab>`) | A bare `uses: ./` has an empty PATH field. A tab is IFS whitespace, so `read` collapses the empty field: PATH becomes `-`, and the message is `uses ./- names no tracked action or workflow`. The documented rule ("A bare uses: ./ names the root action") is dead. The shipped self-test template for an action is exactly `uses: ./`, so the author skill step 5 goes red on the shipped templates. `selftest.sh` does not cover a bare `./` | cargo-binstall (tracked root `action.yml`): `gh-action.yml:72` and `release-cli.yml:61` printed `uses ./- names no tracked action or workflow`. Scratch repo with `templates/composite/action.yml` as root `action.yml` and `templates/self-test-action.yaml`: `self-test.yml:38: uses ./- names no tracked action or workflow`, rc=1 | emit a non-whitespace sentinel for an empty path (`.`) in `refs()` and map it back, or split with `awk -F'\t'`; add a bare `./` fixture to `fixtures/local_actions/` | false-positive |
| D02 | `skills/github-action-author/SKILL.md:59` | `printf ... >> .git/info/exclude` cannot run in a linked worktree or a submodule: `.git` is a file there. The skill tells the reader to run it before the first Gate run and never to commit the install | in this worktree: `.git` holds `gitdir: /home/mherwig/dev/ocx-sh/grimoire-lore/.git/worktrees/ocx-lore-duo`; the command prints `not a directory: .git/info/exclude`. The reader who ignores the error then has the installed skill read as the unit's files | `printf '%s\n' '.claude/skills/' >> "$(git rev-parse --git-path info/exclude)"` | cannot-run |
| D03 | `skills/github-actions-quality-reference/releases.md:46` (GHA-FLOW-50 severity and its last sentence), `rules/github-actions-quality.md:75` (row 19) | The row keeps MUST "where [a tag ruleset] exists" and cites 5 of 5 omitting. Three more trees omit the ancestry job, two of them with an active tag ruleset: golangci-lint `release.yml` (tag push, `contents`/`id-token`/`attestations` write; ruleset "Tag protections": `~ALL`, creation, update, deletion) and helix `release.yml` (tag push, attests), and gitleaks `release.yml` (release event). Cumulative with r2: 7 of 7 attested tag-push releases omit the job. MUST on every credentialed tag push makes the rule fail every well-run project it has met | `tag_release.awk` output per tree; `releases-02` block printed the two rulesets | split: MUST when no tag ruleset restricts creation, SHOULD when one does and the ancestry check is missing; or keep MUST and say the measured base rate. Update the "5 of 5" sentence | severity |
| D04 | `rules/github-actions-quality.md:75` (row 19) and `skills/ci-review/SKILL.md:417` | Row 19 puts `a release: published publish, GHA-FLOW-62` under "Every line below blocks a merge", while `releases.md:51` gives GHA-FLOW-62 severity SHOULD and says a docs-only or PR-opening release-event workflow is SHOULD at most. A reader of the rule alone blocks gitleaks `release.yml` (Docker push on `release: published`, tag ruleset present) | gitleaks: `release.yml: no ancestry (release event, release: line 4, credential line 16)` | move FLOW-62 out of row 19, or add "(SHOULD)" after it, in the rule and in the ci-review copy | severity |
| D05 | `skills/github-actions-quality-reference/checks/tag_release.awk`, `releases.md:46` (FLOW-50) | The docs-deploy carve-out exists for FLOW-62 (`fastify website.yml`) and not for FLOW-50. helix `gh-pages.yml` (`push: tags: '*'` and `master`; one job with `contents: write` for `peaceiris/actions-gh-pages`) prints `no ancestry` and `no full fetch`, both MUST. A docs push is not a release a consumer installs | helix `gh-pages.yml:5-18` | carry the FLOW-62 sentence into FLOW-50, or scope the credential regex to release uploads, registry pushes, `id-token` and `environment:` | severity |
| D06 | `skills/github-actions-quality-reference/supply-chain.md` (GHA-PIN-05 block, `# GHA-PIN-05: installer and download smells`) | The grep reads comment lines and the project's own installer self-tests: 3 of 7 hits on golangci-lint are FP. `release.yml:57` is a commented-out `wget ... \| tar` (the block says "not docs"); `pr-checks.yml:55` `cat ./install.sh \| sh` and `post-release.yml:93` `curl https://golangci-lint.run/install.sh \| sh` test the product's own installer | `golangci-lint.supply-chain-02.out` lines 1, 2, 4 | append `\| grep -v -E '^[^:]*:[0-9]+:[[:space:]]*#'`; add one reading sentence: a job whose purpose is to test the repository's own installer is not a PIN-05 finding | false-positive |
| D07 | `skills/github-actions-quality-reference/tokens-and-oidc.md` (GHA-TOK-05 block, "files that federate with id-token: write and name no environment") and rule row 8 | The row says "federates to a registry or cloud". The block lists every `id-token: write` file, so attest-only jobs (helix `publish`, golangci-lint `release`: the token is for Sigstore provenance) print as MUST with the real crates.io trusted-publishing job of cargo-binstall. Nothing says whether an attest-only job needs an `environment:` | helix `release.yml`, golangci-lint `release.yml`, cargo-binstall `release-cli.yml`, `release-plz.yml` in `tokens-and-oidc-04` output | say in TOK-05 whether attestation signing counts; if it does, say what the environment protects (the signature identity `sub` then carries the environment) | severity |
| D08 | `skills/github-actions-quality-reference/checks/run_expr.awk` (exception list), `untrusted-input.md:41` | Exempts `matrix.os` only. Every other `matrix.*` expression in `run:` prints. 17 hits on 5 trees, 16 are literal matrices or a literal `env:` (cargo-binstall 7: `matrix.arch|target|container`, helix 7, cosign 2: `matrix.environment`), 1 is TRUE (helix `github.ref`). The row's own text says a literal producer passes | `run_expr` counts 7, 2, 0, 0, 8 | print `matrix.*` only when the file's `matrix:` block holds `fromJSON` or an `${{` value; otherwise print a count line, not each hit | false-positive |
| D09 | `skills/github-actions-quality-reference/supply-chain.md` (GHA-PIN-05 block regex) | Misses a download that is saved and executed in steps: helix `release.yml` `curl -Lo linuxdeploy-x86_64.AppImage https://github.com/linuxdeploy/linuxdeploy/releases/download/continuous/...` then `chmod +x` and run, in the job that builds the signed artifacts. The `continuous` tag is mutable. Same family as r2 D14 | block output for helix does not list `release.yml:162` | extend the regex with `curl[^|;]*(-o|-O|-Lo)` plus `releases/download/(latest|continuous|nightly)` and `wget -O` | missing-rule |
| D10 | `rules/github-actions-quality.md` (Gate prose, "copy the template first") | The Gate asks the reader to copy `templates/zizmor.yaml` before the run but gives no destination and no `--config` form. `ci-review/references/github.md:289` says never copy into the tree under review. The two instructions collide for a reviewer who has read only the rule | `zizmor --persona=pedantic ... --config $CHECKS/../templates/zizmor.yaml .` on gitleaks removes `concurrency-limits` and `undocumented-permissions` without touching the tree (verified: 3 other audit ids remain) | Gate step 3: `[ -e .github/zizmor.yml ] \|\| ZCFG="--config $CHECKS/../templates/zizmor.yaml"` and pass `$ZCFG` | procedure |
| D11 | `skills/github-actions-quality-reference/agents-in-workflows.md` blocks 02-05 (guard line `did not run: no agent file listed`) | On a tree with no agent file the five blocks print `did not run: no agent file listed`, five times. The Gate's third line `did not run:` is a list of absent layers; a repository that has nothing to check is not a missing layer. ci-review step 4.7 wants `not graded (no agent file)` instead | 5 of 5 trees, `agents-chain.out` 6 lines | print `not applicable: no agent file` (a distinct word) and let the end line name only tools and settings | procedure |
| D12 | `skills/github-actions-quality-reference/actions.md` fence at `actions.md:104` (actions-04) | The fence carries the commands twice: `GHA-UNIT-14 drift guard` and `GHA-UNIT-23` appear scoped (directories holding an `action.yml` with `runs:`) and again unscoped over every `*.sh`. Output is duplicated and the unscoped half contradicts the scoped one | cargo-binstall `artifactory-mirror.sh:40,46` printed twice; gitleaks `test.yml:37` twice; golangci-lint `pr-tests.yml:31,32` twice | delete the second copy of each of the two commands | procedure |
| D13 | `skills/github-actions-quality-reference/expressions-and-yaml.md` GHA-FLOW-41 block (`fromJSON(...)` with no `\|\|`) | The regex matches `fromJSON(inputs.info).is-release` (a `required: true` string input of a `workflow_call`), and `fromJSON(steps.goreleaser.outputs.metadata).version` (goreleaser always emits `metadata`). 7 of 7 hits FP. The risk the row names is an empty string from a skipped producer | cargo-binstall 6 hits, golangci-lint 1 | exclude `inputs.` with `required: true` and add the producer sentence to the row reading | false-positive |
| D14 | `skills/github-actions-quality-reference/checks/job_permissions.awk` output volume, Gate step 7 | Under a `contents: read` root every job without a block prints a SHOULD line: cargo-binstall 27, golangci-lint 13. With rule row 5 saying "a warning" this is correct, but the Gate wants each line read and the end report needs one verdict. No count summary is printed | step 7 output | print one summary line `N SHOULD jobs under root R` after the list | procedure |

## Uncovered mechanisms

| id | mechanism | evidence | class |
|---|---|---|---|
| U1 | A release workflow that also runs on `pull_request` (path-filtered) and on a branch push, with the publish steps guarded only by a computed `preview` flag (`if: env.preview == 'false'`; `preview: !startsWith(github.ref, 'refs/tags/') \|\| github.repository != ...`). The job holds `contents`, `id-token`, `attestations` write on the PR event too (same-repository branches), and a wrong flag expression publishes from a branch | helix `release.yml:2-25,246-275`; r2 zoxide `release.yml`, atuin `release.yml` (U7 there) | NEW CLASS candidate (second and third tree). Nearest GHA-TOK-01/02, GHA-FLOW-50; no row says "a release workflow does not run on PR or branch events, or the credential job has an `if:` on the job, not on later steps". Proposed row: MUST, credential job carries the event guard in its own `if:` |
| U2 | `overwrite: true` on release upload (`svenstaro/upload-release-action`): a re-run or a second tag push replaces published assets and their checksums | helix `release.yml:281`; attestation of the replaced files is created again, so provenance stays valid for the new bytes | NEW CLASS candidate beside GHA-FLOW-65 and GHA-UNIT-19 (immutable releases cover units only) |
| U3 | Indirect release authorisation: the publish decision is an output of a third-party action that parses `toJSON(github.event)` of a merged PR (`is-release` from `cargo-bins/release-meta`) and gates `publish`, `attest` and `gh release create` | cargo-binstall `release.yml:20-38`, `release-cli.yml:84-134`; GHA-FLOW-64 grep only sees `if:` lines that name `head_commit.message`, `pull_request.title`, `head_ref`, `ref_name` | INSTANCE of GHA-FLOW-64 (regex gap: the field arrives through a step output). The same job also holds `id-token: write` over `cargo binstall` and `cargo publish`: INSTANCE of GHA-TOK-02 |
| U4 | A reusable workflow from another repository at `@main` in the job that holds `id-token: write` and a KMS key name as inputs | cosign `cut-release.yml:40-48` | INSTANCE of GHA-PIN-01; the callee's own ancestry and dispatch-branch guard (GHA-FLOW-52) cannot be read from the caller. No row says how a review grades a delegated release |
| U5 | `workflow_dispatch` input declared and never read (`user: Who are you?`), used as an audit trail by the maintainers | golangci-lint `post-release.yml:3-8` | not a defect; noted because an agent following GHA-UNIT-02 "required inputs" would remove it |
| U6 | Tag name used as a path (`OUTDIR=$(basename ${{ github.ref }})` then `>> $GITHUB_ENV`) in a docs deploy with `contents: write` | helix `gh-pages.yml:34-36` | INSTANCE of GHA-SEC-01 and GHA-SEC-03 (tag name is collaborator-class; the row lists `github.ref_name`, and `github.ref` is not named in rule row 1) |
| U7 | `actions/attest` with `github-token: ${{ secrets.GITHUB_TOKEN }}` on a job that already has the token implicitly; the subject is a checksums file of goreleaser output (`subject-checksums`) | golangci-lint `release.yml:93-100` | not a defect; held |

## What held

- Gate fence: runs as written on all five trees in `sh` (dash) with no syntax error; steps 4 and 4b printed nothing on any tree (no degraded zizmor); step 5 caught cargo-binstall's missing `description` that actionlint also found; step 6 and step 8 stayed silent where right; the `note: schema layer ran from the check-jsonschema builtin copy` line printed on every tree without a vendored schema; the shellcheck banner proves the tool ran.
- `job_permissions.awk` severity split followed the root grant correctly (gitleaks MUST under absent root; helix SHOULD under `contents: read`; golangci-lint `permissions: {}` jobs SHOULD).
- `tag_release.awk` distinguished the tag push (golangci-lint, helix), the release event (gitleaks, golangci `post-release.yml`) and the dispatch release (cosign: silent) correctly, and named the credential line for the release event.
- The documented stale-linter case fired exactly as the rule predicts: cosign `ubuntu-26.04-arm` rejected by actionlint 1.7.12 (GHA-F03), answered by the shim row.
- `selftest.sh` passed under awk, mawk and gawk. Every depth fence ran under dash with no syntax error. The only runtime errors were unset placeholders and a `gh api` 404/403, each followed by a `did not run:` line.
- run-control: the `BRANCH` line of the doc (`gh repo view --json defaultBranchRef`) gave `master` for gitleaks and helix and `main` for the rest, and the required-check reads then worked (golangci-lint matrix legs found).
- GHA-FLOW-33: the GET call returned real start times (helix 01:05 to 01:11 for `00 01`), so the 5 to 10 minute drift claim has a measured case.
- ci-review: the scope fence (vendor excludes, inert-copy rule), the three-line report, the `did not run:` discipline, and "never copy the zizmor template into the tree under review" (references/github.md:289) all worked; no step dead-ended. The pre-existing r2 defects D01 (lockfile WARN), D07 (`USER root`), D08 (stale "no row owns this"), D17 (vendored scope) are fixed in the tree.
- The author skill's Cache bullet ("a unit that caches exposes an off switch") described helix `rust-setup` exactly.
