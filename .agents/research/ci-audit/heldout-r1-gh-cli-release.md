---
title: Held-out validation r1, GitHub Rust and Go CLI release pipelines
round: 1
slice: gh-cli-release (Rust and Go command-line tools, tag- or dispatch-driven releases, cross-compile matrices, attestations)
repos:
  - BurntSushi/ripgrep@3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f
  - sharkdp/fd@5c8c8050820e7d52294023dacbf1b93b8be119ca
  - nushell/nushell@35d6997908746e435c2cc4d5d1e6f56b26a34787
  - cli/cli@402901daf95f1035868ff9b3ca73ed4e5a9c9e5c
  - goreleaser/goreleaser@6c40150d9d0b9c01294a51a69abe35f0a865f5f4
date: 2026-12-11
artifact_set: rules/github-actions-quality.md, skills/github-actions-quality-reference/, skills/ci-review/, skills/github-action-author/
tools: actionlint 1.7.12, shellcheck 0.11.0 (pip shellcheck-py, and the official binary), zizmor 1.33.1 online, check-jsonschema, gawk 5.2.1, mawk, busybox awk 1.36.1, dash as /bin/sh
---

# Held-out validation r1: gh-cli-release

Scope of the test: the artifacts, not the repositories. Every verdict below is about a shipped command, row or procedure. A repository defect appears only as evidence that a row fires, or as a mechanism no row names.

Method notes that change how to read the numbers:

- No earlier `heldout-r*-*.md` existed. None of the five repositories appears in `github-exemplars.md` or `gitlab-exemplars.md` (grep on owner/name) and none is in the fleet.
- Every `sh` block of the 12 depth files was extracted verbatim (54 blocks, 49 after skipping the five "wrong / right" example blocks, see D17) and run statement by statement under `sh -c` (dash) from each tree's root. 221 statements per tree, 1105 runs. The per-block `CHECKS=.claude/skills/...` line was replaced by the catalog path, as the prose instructs (see D01).
- The Gate fence of the rule was extracted from the rule and run line by line with `GH_TOKEN` from `gh auth token` (read-only API use).
- actionlint 1.7.12 hung intermittently (D04). For the runs I wrapped it in a retry-with-timeout shim on PATH. The shim never changed a result, it only turned a hang into a re-run.
- Disclosure: my first extraction included `releases.md:157`, which holds `git tag -f v0 && git push --force origin v0`. It ran in each clone. GitHub answered `ERROR: Permission to <repo>.git denied to michael-herwig` five times, so no remote state changed, and `git ls-remote --tags origin v0` showed nothing. `gh release create "" --generate-notes` also ran and failed. This is D17. The scratchpad directory was shared with sibling validators: a Python pass that stripped `CHECKS=` lines from `*.sh` in the shared `blocks/` directory may have edited their block files. Their `CHECKS=` line in any GitLab block should be re-checked.

## Repositories

| Repo | SHA | Default branch | Lang | Workflows | Release shape | Attestation |
|---|---|---|---|---|---|---|
| BurntSushi/ripgrep | 3e85c6c148fd | master | Rust | 3 (`ci`, `release`, `publish`) | tag push `[0-9]+.[0-9]+.[0-9]+` or dispatch, 14-leg matrix, cross, draft release | `actions/attest-build-provenance` v3.0.0, per leg |
| sharkdp/fd | 5c8c8050820e | master | Rust | 1 (`CICD.yml`) | tag push `'*'`, matrix with cross, `softprops/action-gh-release`, winget | `actions/attest` v4 |
| nushell/nushell | 35d6997908746 | main | Rust | 12 | tag push `[0-9]+.[0-9]+.[0-9]+*` or dispatch, 13-target matrix, MSI, nightly repo, winget | `actions/attest-build-provenance` v4.2.2 |
| cli/cli | 402901daf95f | trunk | Go | 16 incl. 2 gh-aw lock files; one local composite action; one reusable-workflow call chain | dispatch only, platform jobs, signing, GPG, apt/rpm repo | `actions/attest` v4.2.2 |
| goreleaser/goreleaser | 6c40150d9d0b | main | Go | 15 | push to main and tag `v*`, GoReleaser Pro, snap, flatpak, docker, cosign | `actions/attest` v4.2.2 (checksums, digests) |

## Runs

Legend for verdicts: TRUE = a real defect of the repo that the row meant to catch. FP = the pattern misfires. CANNOT = fails to run as written. READ = the cell is a reading aid, every hit needs a human, so it is neither.

### Gate fence, step by step (the rule's own 8 lines, run as written)

Exit statuses are those of the line as run by `sh -c`. `xargs` turns any child status 1 to 125 into 123.

| Step | ripgrep | fd | nushell | cli | goreleaser |
|---|---|---|---|---|---|
| 1 shellcheck present | 0 | 0 | 0 | 0 | 0 |
| 2 actionlint (output lines) | 123 (104) | 123 (60) | 123 (72) | 123 (60) | 123 (24) |
| 3 zizmor pedantic online (output lines) | 14 (1019) | 14 (133) | 14 (1008) | 14 (1025) | 14 (748) |
| 4 grep zizmor.err | 1 (0 lines) | 1 | 1 | 1 | 1 |
| 5 check-jsonschema | 0, no action.yml | 0 | 0 | 123, FileNotFoundError traceback | 0 |
| 6 `::set-output` / node20 grep | 0 | 0 | 0 | 123, 0 lines | 0 |
| 7 job_permissions.awk (hits) | 9 | 5 | 13 | 12 | 9 |
| 8 agent_prompt.awk (hits) | 0 | 0 | 0 | 0 | 0 |

zizmor totals: ripgrep 105 findings (25 high), fd 17 (9 high), nushell 101 (16 high), cli 166 (11 high), goreleaser 115 (8 high). Real catches by tool: actionlint found a real expression bug in fd (`CICD.yml:244`, `needs.crate_metadata.version` has no `.outputs`, so `DPKG_VERSION` is empty). zizmor found ripgrep `release.yml:32` template injection (`inputs.version || github.ref_name` in `run:`), nushell `release.yml:143` (`github.ref_name` in `run: >-`), cache-poisoning in cli `deployment.yml:60,104,210`, goreleaser `release.yml:62,106`, dangerous-triggers on 4 non-checkout `pull_request_target` files, and `github-app` on cli `deployment.yml:332`.

Closing lines a literal agent would print for cli/cli:

```text
ran: actionlint 1.7.12 + shellcheck 0.11.0 (16 workflow files), zizmor 1.33.1 persona=pedantic online=yes, job_permissions.awk, agent_prompt.awk, 8 of 8 Gate lines executed
did not run: check-jsonschema (schema .github/schemas/github-action.json absent, D03); zizmor.err grep exit status inverted (D02)
green does not cover: GHA-FLOW-06, GHA-FLOW-12, GHA-FLOW-09, GHA-TOK-01, GHA-SEC-05, GHA-SEC-06, GHA-CACHE-02, GHA-AGENT-01
```

Gate verdicts: step 2 TRUE on fd (real bug) and on cli (4 `copilot-requests` and 3 `queue` rejections plus 2 `job.workflow_ref` rejections are the stale-linter class GHA-F03 predicted, so TRUE-as-documented, and the repo ships no shim). Step 2 also prints 14 to 104 `SC2086` info lines per tree (ripgrep 24 info, goreleaser 10 info), which are real but low-value (D25). Step 4 is CANNOT-as-read (D02). Step 5 CANNOT on cli (D03).

### Verification cells, per tree (hit counts, then verdicts)

Counts are output lines of each statement. IDs are the row IDs of the statement's own label.

| Row / cell | ripgrep | fd | nushell | cli | goreleaser | Verdict |
|---|---|---|---|---|---|---|
| UNIT-03 `required: true` | 0 | 0 | 0 | 1 (`.github/actions/setup-go/action.yml:12`) | 0 | TRUE (mandatory `cache-key-prefix`, no first-step check; only a cache key degrades) |
| UNIT-05/10/11/12/13/14, FLOW-17 | 0 | 0 | 0 | 0 | 0 | held |
| UNIT-09 `uses: ./` | 0 | 0 | 0 | 2 (`go.yml:24,57`) | 0 | TRUE, informational |
| UNIT-09 `actionlint -ignore ...` | 104 | 60 | 72 | 84 | 24 | FP: a bare demonstration command that lints the whole repo (D16) |
| AGENT agent-file selector | 0 | 0 | 0 | 0 | 0 | false negative on cli and goreleaser (D14) |
| AGENT-05 id-token + comments | 71 | 6 | 79 | 293 | 44 | FP: prints every comment line (D07) |
| AGENT-07 cache steps | 0 | 0 | 1 | 4 | 7 | READ, no agent file selected so none applies |
| AGENT-13 gh-aw `min-integrity` | 0 | 0 | 0 | 1 (`issue-triage.md:103`: `min-integrity: none`) | 0 | TRUE if a reason is absent; the line has none adjacent |
| AGENT-14 octoscan | rc 127 | rc 127 | rc 127 | rc 127 | rc 127 | CANNOT (D30) |
| CACHE-01 credential file, no `cache-mode: none` | 2 | 1 | 4 | 3 | 5 | TRUE, 15 of 15 (no repo uses `cache-mode`) |
| CACHE-01 setup/cache steps | 0 | 0 | 1 | 23 | 14 | TRUE where in credential jobs: goreleaser `release.yml:62,106`, cli `deployment.yml:60,104,210` (setup-go default cache) |
| CACHE-02 low-trust files | 0 | 0 | 3 | 4 | 2 | READ, none calls a cached reusable workflow with write mode |
| CACHE-04 key with run id or sha | 0 | 0 | 0 | 3 | 3 | cli TRUE (`agentics-maintenance.yml:423` run_id suffix), goreleaser TRUE (`release.yml:68,112` `key: ${{ github.sha }}`: no OS or toolchain) |
| CACHE-06 `path: .` | 0 | 0 | 0 | 2 | 1 (`grype.yml:22`) | TRUE |
| FLOW-18 bare string output | 0 | 3 | 0 | 0 | 0 | fd hits are the producer-allowed shape: `IS_RELEASE` is empty or `'true'` (`CICD.yml:268`). FP against the row, TRUE against rule row 16, which omits the exception (D26) |
| FLOW-21 substring contains | 0 | 0 | 0 | 0 | 0 | FALSE NEGATIVE: cli `deployment.yml:54,98,204` use `contains(inputs.platforms, 'linux')` (D22) |
| FLOW-23 bare `*` item | 0 | 0 | 15 | 0 | 0 | FP: YAML aliases `- *step_checkout_repo` (the row text admits it) |
| FLOW-24 folded `run: >` | 0 | 0 | 8 | 0 | 0 | single-command folds, safe, no multi-command body (D10) |
| FLOW-40 anchors | 0 | 0 | 16 | 3 (`queue: max`) | 0 | TRUE as keyword listing |
| FLOW-41 fromJSON no default | 0 | 0 | 2 | 0 | 1 | nushell `ci.yml:136,137`: `fromJSON(env.OS_NAMES)[runner.os]`, producers are literal env, FP |
| GATE-01..07 | 0 | 0 | 0 | 0 | 0 on 01..04; cli GATE-06 6 | GATE-01 empty on all five = TRUE finding (no repo runs both tools); cli GATE-06 6 hits are `# zizmor: ignore[...]` comments, FP |
| GATE-05 recursive walk | 0 | 0 | 0 | 1 | 0 | FP: `.github/workflows/scripts/spam-detection/eval-prompts.yml:4502` is a data file (D12) |
| GATE-08 | 0 | 0 | 0 | 3 | 0 | FP: files that merely say `zizmor` in an ignore comment (D12) |
| GATE-09 markers | 2 | 0 | 1 | 60 | 8 | FP on all but the workflow files (D12) |
| GATE-11 counts | 1 each | | | | | `GATE_LOG=/dev/null`, counts from an empty log print 1 line each from `grep -c` ("0"); reading "at least 1" literally passes on an empty log: pass is not distinguishable (D27) |
| GATE-12 `code-scanning/default-setup` | 403 | 403 | 403 | 403 | 403 | CANNOT with a read-only token, correctly listed under `did not run` |
| FLOW-54 generated files | 0 | 0 | 0 | 4 | 1 | cli TRUE: 2 gh-aw lock files and `agentics-maintenance.yml`, no drift guard (the fourth hit, `deployment.yml`, is prose). goreleaser `generate.yml` is a generator job |
| FLOW-50 tag_release.awk | 2 | 2 | 2 | 0 | 4 | TRUE on 4 of 5 (ripgrep, fd, nushell `release.yml`, goreleaser `release.yml`, `gitleaks.yml`, `grype.yml`). cli is dispatch only |
| FLOW-51 release/tag tools | 2 | 0 | 1 | 1 | 0 | READ. nushell `nightly-build.yml:109` pushes tags and force-pushes `main` of the nightly repo |
| FLOW-52 dispatch release without `refs/heads/main` | 2 | 1 | 4 | 4 | 4 | ripgrep `release.yml`, `publish.yml`: TRUE. fd: no dispatch release (`'*'` tags). cli `deployment.yml`: TRUE. cli `codeql.yml` FP (word `release` in a comment). Also unusable on master and trunk (D05) |
| FLOW-53 tag ruleset | none | none | none | none | none | `gh api rulesets/$RULESET_ID` ran with an empty var and answered 404 (D23) |
| FLOW-01 no gate | 3 | 1 | 12 | 15 | 15 | TRUE, 46 of 46 workflows have no gate job |
| FLOW-02 required contexts | none | none | none | 0 on trunk | 5 (`test (windows-latest)`, `test (ubuntu-latest)`, `license-check`, `dependency-review`, `lint`) | goreleaser TRUE: matrix legs required directly. Step 2 cannot resolve those names (D06) |
| FLOW-03 unbound checks | 0 | 0 | 0 | 0 | 0 | on cli `rules/branches/main` is the wrong branch: silent empty, false pass (D05) |
| FLOW-04 filters | 1 | 1 | 5 | 8 | 11 | mostly FP: `branches:` under `push:` (ripgrep `ci.yml:5`, fd `CICD.yml:11`, all goreleaser). goreleaser `docs.yml:7,11` `paths:` TRUE if docs is required |
| FLOW-05 merge queue | none | none | none | `copilot_code_review` only | `merge_queue` present | goreleaser: 12 workflows lack `merge_group`; `build.yml` and `codeql.yml` have it. TRUE only for gate-bearing files, READ |
| FLOW-06 always() | 0 | 0 | 0 | 98 | 5 | cli: gh-aw generated. goreleaser: `release.yml:168,172` attest `if: always()` (instance, see Uncovered) |
| FLOW-08 head_ref | 0 | 0 | 3 | 4 | 0 | FP both (D09) |
| FLOW-08 no concurrency | 1 | 1 | 1 | 3 | 4 | TRUE, READ |
| FLOW-09 `cancel-in-progress: true` | 0 | 0 | 3 | 1 | 3 | cli `deployment.yml:6` TRUE (MUST: release workflow); nushell and goreleaser hits are CI workflows |
| FLOW-09 publish scope, no concurrency | 2 | 1 | 3 | 0 | 3 | TRUE: ripgrep, fd, nushell, goreleaser `release.yml` |
| FLOW-12 jobs with `runs-on` vs `timeout-minutes` (grep -c over all workflows) | 10 vs 0 | 6 vs 0 | 20 vs 0 | 38 vs 11 | 23 vs 0 | TRUE: four of five trees set no timeout anywhere; cli `release` job `deployment.yml:319` has none (deployment.yml: 5 jobs, 3 timeouts) |
| FLOW-13 steps that wait | 2 | 0 | 1 | 3 | 2 | FP for ripgrep (downloads, not waits) (D08) |
| FLOW-14 fail-fast | 0 | 0 | 1 | 0 | 1 | READ |
| FLOW-16 `-latest` | 44 | 3 | 21 | 25 | 35 | READ (the row asks the canary exception) |
| FLOW-16 soon-retired | 0 | 2 | 20 | 0 | 0 | nushell: 20 `ubuntu-22.04` uses, none with a dated comment: TRUE per row |
| FLOW-57 multi-line run | 29 | 8 | 20 | 90 | 18 | READ |
| FLOW-58 task files | 0 | 0 | 0 | 0 | 1 (`Taskfile.yml:323` reads `$GITHUB_REF`) | TRUE |
| PIN-01 | 20 | 13 | 1 | 3 | 2 | TRUE: ripgrep tags and `@master`; fd tags (`checkout@v7.0.1`, `rust-toolchain@stable`); nushell `winget-releaser@SHA # latest`; cli `deployment.yml:130` no version comment (resolves to v0.0.3), `issue-triage.lock.yml:2262` none; goreleaser `# master`, `# v3` |
| PIN-02 resolution (ci-review step 6, `gh api commits/TAG`) | | | | | | 62 of 64 pins resolve to the SHA named; the 2 misses are comments that are not tags (`# latest`, a zizmor comment) |
| PIN-04 images | 0 | 0 | 0 | 0 | 0 | held (ripgrep `ghcr.io/cross-rs/...:$CROSS_VERSION` is a `${{ }}`-free shell var in `run:`, outside the grep) |
| PIN-05 smells | 0 | 0 | 0 | 11 | 7 | FN on the unpinned downloads, FP on producers and docs (D13) |
| PIN-07/08 updater | 0 hits (TRUE: no updater) | 1 | 1 | 1 | 1 | PIN-08 cli and nushell zizmor `dependabot-cooldown` warnings agree |
| SEC-01 reading grep | 56 | 29 | 71 | 527 | 23 | TRUE hits are in the noise: ripgrep `release.yml:32` and 3x `version="${{ needs.create-release.outputs.version }}"`; nushell `release.yml:143`. cli 445 of 527 hits are in generated lock files (D28) |
| SEC-03 `GITHUB_ENV/PATH/OUTPUT` | 20 | 13 | 7 | 26 | 10 | READ |
| SEC-05/06 privileged trigger | 0 | 0 | 3 | 1 | 1 | nushell `labels.yml`, `milestone.yml`, `friendly-config-reminder.yml`, goreleaser `milestone.yml`, cli `triage-pull-requests.yml`: all data-only (no checkout, label or comment). Rows demand a reason comment and root `{}`: TRUE by the row, but see D19 |
| SEC-09 persist-credentials | 2 | 0 | 8 | 6 | 9 | TRUE (fd already sets it everywhere, ripgrep `ci.yml` and `release.yml` do not) |
| TOK-01 root `{}` | 3 missing | 1 | 12 | 11 | 15 | TRUE under the row; see D11 for severity |
| TOK-01 job blocks | 9 | 5 | 13 | 12 | 9 | same |
| TOK-01 `read-all` | 0 | 0 | 0 | 0 | 4 (`codeql.yml:11`, `generate.yml:9`, `sbom-scan.yml:6`, `scorecard.yml:9`) | TRUE by the row, the OpenSSF scorecard template itself uses it |
| TOK-02 credential and build | 4 | 2 | 3 | 12 | 7 | TRUE ripgrep `release.yml` (root `contents: write` + `id-token: write` over `cargo build`), fd `CICD.yml:90-93` (job-level write + `make completions`), cli `deployment.yml` (root write, `script/release`), goreleaser `release.yml:73-75` (`go build .`, snap, flatpak) |
| TOK-05 environment | 2 | 1 | 2 | 6 | 1 | cli `production`: `required_reviewers`, `policy: null`, the cell passes it, the row text fails it (D34). fd and goreleaser `id-token: write` with no `environment:`: TRUE |
| TOK-06 sub customization | 1 | 1 | 1 | 1 (`include_claim_keys: repository_owner_id, repository_id, context`) | 1 | READ |
| TOK-07 underscore scopes | 0 | 0 | 0 | 0 | 0 | held |
| GATE-12, FLOW-33/34 | n/a | | | | | n/a without admin token |

Checks scripts (every `checks/` script on every tree): `selftest.sh` printed `selftest ok: 11 checks`. `job_permissions.awk`, `agent_prompt.awk`, `tag_release.awk`, `composite_outputs.awk`, `composite_prepost.awk` gave byte-identical output under gawk 5.2.1, mawk, and busybox awk on all five trees. `local_actions.sh` exit 0 on all five (cli: 2 `uses: ./.github/actions/setup-go`, resolves). `docker_final_stage.sh` printed `canary: no action.yml listed` and exited 0 on four trees (D18); on cli it printed nothing. `copilot_setup.awk` printed nothing on cli's `copilot-setup-steps.yml`.

### ci-review, run literally on cli/cli and goreleaser

Both ran SKILL.md steps 1 to 7. Resolution of `GHA_REF` by the `export` block worked with the catalog path. `SCRATCH=$(mktemp -d)` and `env.sh` worked. Step 1 (`git diff --name-only --merge-base origin/HEAD`) returned nothing on a clean shallow clone and `numstat` printed `0`, then the whole-setup branch applied. Step 5 settings: `rules/branches/$BRANCH` with `BRANCH=trunk` printed nothing; `protection/required_status_checks` 404; tag rulesets none; environments printed; `actions/permissions` 403, listed under `did not run`.

```text
# CI review: cli/cli @ 402901daf95f (trunk)
scope: 19 GitHub files (16 workflows, 1 composite action, 2 gh-aw sources), 0 GitLab, 3 generated files
read: D1 findings, D2 findings, D3 findings, D4 findings, D5 findings, D6 findings, D7 clean, D8 findings, D9 findings, D10 not graded (selector finds no agent file, 2 gh-aw lock files read by hand), D11 findings

## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GHA-FLOW-09 | .github/workflows/deployment.yml:6 | a second dispatch for the same ref cancels the first while `gh release create` or `git push` of the site is mid-flight, leaving a half-published release and apt repo | grep: `cancel-in-progress: true` | `cancel-in-progress: false` |
| 2 | MUST | GHA-TOK-01 | .github/workflows/deployment.yml:8-11 | root grants `attestations`, `contents`, `id-token` write to all 5 jobs including `validate-tag-name` and the build jobs that run `script/release` | check: `deployment.yml:38,50,94,200,319: job ... has no permissions block` | root `permissions: {}`, per-job blocks |
| 3 | MUST | GHA-CACHE-01 | .github/workflows/deployment.yml:60,104,210 | setup-go restores a cache into jobs that hold `id-token: write` | tool: zizmor `cache-poisoning` x3 | `cache: false` on `actions/setup-go` |
| 4 | MUST | GHA-PIN-01 | .github/workflows/deployment.yml:130 | `nodeselector/setup-apple-codesign@6b2173bd...` carries no version comment in the job that receives the App Store Connect key | grep: line 130 | add `# v0.0.3`, the tag resolves to that SHA |
| 5 | MUST | GHA-SEC-09 | .github/workflows/deployment.yml:52 | 6 workflow files check out without `persist-credentials: false` | check: per-file count | set it |
| 6 | MUST | GHA-FLOW-52 | .github/workflows/deployment.yml:14,438 | dispatch from any branch builds and releases `--target "$GITHUB_SHA"` of that branch (validate job checks only the tag regex) | read | refuse unless `GITHUB_REF == refs/heads/trunk` and the tag does not exist |
| 7 | MUST | GHA-FLOW-12 | .github/workflows/deployment.yml:319 | `release` job has no `timeout-minutes` and runs apt, rpm signing, push | check: 5 `runs-on` vs 3 `timeout-minutes` in the file | add it |
| 8 | MUST | GHA-FLOW-54 | .github/workflows/agentics-maintenance.yml:1 | 3 generated workflows, no drift guard step | grep | add a `gh aw compile` diff check |
| 9 | SHOULD | GHA-UNIT-03 | .github/actions/setup-go/action.yml:12 | `required: true` is not enforced | grep | enforce in the first step |
| 10 | MUST (PLAUSIBLE) | GHA-FLOW-21 | .github/workflows/deployment.yml:54 | `contains(inputs.platforms, 'linux')` is a substring test on a user string | read | `contains(fromJSON(...), 'linux')` |
| 11 | MUST | GHA-GATE-03 | .github/actionlint.yaml (absent) | 9 stale-linter findings (`queue`, `copilot-requests`, `workflow_ref`) and no shim, so the gate is permanently red | tool: actionlint | ship the shim |

ran: actionlint 1.7.12, shellcheck 0.11.0, zizmor 1.33.1 (pedantic, online=yes), job_permissions.awk, agent_prompt.awk, tag_release.awk, local_actions.sh, composite_outputs.awk, composite_prepost.awk, copilot_setup.awk; selftest ok: 11 checks
did not run: check-jsonschema (schema not vendored); GHA-PIN-11 (403); GHA-GATE-12 (403); GHA-FLOW-02/03 (no required_status_checks on trunk through the rules API; classic protection 404)
green does not cover: GHA-FLOW-06, GHA-FLOW-12, GHA-SEC-05, GHA-SEC-06, GHA-CACHE-02
Verdict: block
```

Refute step (6): `GHA-FLOW-09` has no guard (the `validate-tag-name` job does not serialise). `GHA-TOK-01` kept: the environment `production` has reviewers, which does not reduce the token. `GHA-FLOW-21` marked PLAUSIBLE: the dispatcher is a maintainer. The claim scan (`grep -n -E -i ...`) on this text printed nothing.

```text
# CI review: goreleaser/goreleaser @ 6c40150d9d0b (main)
scope: 15 GitHub files, 0 GitLab; D10 selector finds none, `moderator.yml` (github/ai-moderator on issue_comment) read by hand
read: D2 findings, D3 findings, D4 findings, D5 findings, D6 findings, D9 findings, D10 findings, D11 findings

## Findings
| # | Sev | ID | File:line | Failure scenario | Evidence | Fix |
|---|---|---|---|---|---|---|
| 1 | MUST | GHA-FLOW-01, GHA-FLOW-02 | .github/workflows/build.yml:28 | the ruleset requires `test (windows-latest)` and `test (ubuntu-latest)`, so a retired or renamed matrix leg blocks every merge | platform: required contexts list; grep: no gate job | one gate job, require only it |
| 2 | MUST | GHA-CACHE-01, GHA-TOK-02 | .github/workflows/release.yml:62,106 | a job with `contents`, `id-token`, `packages`, `attestations` write restores `./dist/*.deb` by `key: ${{ github.sha }}` before signing and publishing | tool: zizmor `cache-poisoning` | pass artifacts, not a cache |
| 3 | MUST | GHA-FLOW-50 | .github/workflows/release.yml:4 | `push: tags v*` runs `goreleaser` (publish credentials) with no ancestry job | check: `release.yml: no ancestry` | add the ancestry job |
| 4 | MUST | GHA-TOK-05 | .github/workflows/release.yml:74 | `id-token: write` publish job names no `environment:` | check | name one, with a tag policy |
| 5 | MUST | GHA-PIN-05 | .github/workflows/release.yml:139 | `version: nightly` for GoReleaser Pro and `sudo snap install snapcraft --classic` inside the publish job | read | pin versions |
| 6 | MUST | GHA-TOK-01 | .github/workflows/codeql.yml:11 | `permissions: read-all` in 4 files | grep | per-job scopes |
| 7 | MUST | GHA-FLOW-06 | .github/workflows/release.yml:168,172 | `actions/attest` with `if: ${{ always() }}` attests `dist/checksums.txt` after a failed build | grep | `if: success()` or `!cancelled()` with a result test |
| 8 | MUST | GHA-FLOW-12 | .github/workflows/release.yml:71 | no `timeout-minutes` on the publish job | check | add it |
| 9 | SHOULD | GHA-SEC-05 | .github/workflows/milestone.yml:6 | `pull_request_target` without the zizmor ignore reason | check | add the reason line |
| 10 | MUST (PLAUSIBLE) | GHA-AGENT-02 | .github/workflows/moderator.yml:5 | `github/ai-moderator` on `issue_comment`, `issues: write`, not an agent file by the selector, no live-permission authorisation read | read | extend selector, add the permission API check |

ran: actionlint 1.7.12, shellcheck 0.11.0, zizmor 1.33.1 (pedantic, online=yes), 5 awk checks
did not run: GHA-PIN-11 (403), GHA-GATE-12 (403), GHA-FLOW-53 (no tag ruleset found)
green does not cover: GHA-FLOW-06, GHA-FLOW-12, GHA-SEC-05, GHA-SEC-06, GHA-CACHE-02
Verdict: block
```

Reading the steps literally also produced three dead ends: the `BRANCH` variable of the settings block is never set (D23, D05), the `ci-review` GitHub dimension D10 says "not graded" while the repository's dominant CI is agentic (D14), and the Dimension row "D3 ... check: job_permissions.awk" fires on 9 to 13 jobs of every tree, which makes `Verdict: block` certain for any real tree.

### github-action-author checklist against `cli/cli/.github/actions/setup-go/action.yml`

| Step | Result |
|---|---|
| 1 Pick the kind | composite is right (no `post`, no Windows exclusion, single job). Passes. |
| 2 Contract | one input `cache-key-prefix`, `required: true`, no first-step check: GHA-UNIT-03. No `outputs`. Inputs reach the shell through `env: PREFIX` (GHA-SEC-01 held). No `pre`/`post`. |
| 3 Pin | 3 `uses:` all SHA plus exact `# v7.1.0`, `# v5.1.0`: GHA-PIN-01 held. The placeholder scan (`@0{40}|sha256:0{64}`) printed nothing. |
| 4 Self-test | no self-test workflow: `go.yml:24,57` consume it with `./` after checkout (GHA-UNIT-16 satisfied only by use), no assertion step, no OS list. The skill's "done" rule (green on every claimed OS) cannot be applied because the unit makes no OS claim. |
| 5 Gate | `composite_outputs.awk`, `composite_prepost.awk`, `local_actions.sh` all silent, as the checklist predicts. |
| 6 Release | not applicable (in-repo action). The skill has no branch for a private unit that is never released: step 6 says "Ask first" and the stop condition requires a self-test, so a literal reader stalls. |
| Gap | the action silently restores and saves caches whenever called, and a caller cannot turn that off (no input). A unit that caches will be called from a credential job one day (GHA-CACHE-01), and the author checklist has no row that makes the unit expose an off switch. See Uncovered mechanisms U6. |

## Artifact defects

| id | file:line | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| D01 | skills/github-actions-quality-reference/actions.md:35, releases.md:37, run-control.md:45, supply-chain.md:41, reusable-workflows.md:31 | five blocks start with `CHECKS=.claude/skills/github-actions-quality-reference/checks`, overwriting a `CHECKS` the caller set from the catalog or global path. In any tree without a project install every following `awk -f "$CHECKS"/...` fails | first run, unmodified blocks: `awk: fatal: cannot open source file '.claude/skills/github-actions-quality-reference/checks/file_gate.awk' for reading` (9 times, 3 trees); no result until the line was removed | write `: "${CHECKS:=.claude/skills/github-actions-quality-reference/checks}"` in all five, and name the same default in the other seven depth files | cannot-run |
| D02 | rules/github-actions-quality.md:41 (Gate step 4), also :42-43 | step 4 `grep ... zizmor.err` exits 1 when clean and 0 when degraded, the prose says "any line fails the gate". Steps 2, 5, 6 end in `xargs`, which maps child status 1 to 123, so a clean step 6 exits 123 and a finding also exits 123 | all 5 trees: step 4 exit=1 with 0 lines; cli step 6 exit=123 with 0 lines; every step 2 exit=123 | state once that the Gate is read by output, never by exit status; write step 4 as `! grep -q ...` or `grep -q ... && exit 1` | procedure |
| D03 | rules/github-actions-quality.md:42 (Gate step 5), :48 | step 5 needs `.github/schemas/github-action.json`, "vendored" with a recorded blob hash, but the Gate never says how to vendor it nor what to print when absent. On cli/cli, the only tree with an `action.yml`, the line dies with a traceback | `FileNotFoundError: ... cli__cli/.github/schemas/github-action.json` ... `Unexpected Error building schema validator`, exit 123 | guard: `test -f .github/schemas/github-action.json \|\| echo "did not run: schema not vendored"` and link the vendoring command in lint-stack.md | cannot-run |
| D04 | rules/github-actions-quality.md:39 (Gate step 2), skills/github-actions-quality-reference/actions.md:76 | `actionlint 1.7.12` with shellcheck present deadlocks intermittently: no child process, 21 threads on `futex_wait`. On cli/cli with `timeout 10`, 4 of 8 runs hung with `shellcheck-py` 0.11.0 and a further run hung with the official 0.11.0 binary after 4 clean ones; 0 of 6 hung with `-shellcheck=`. Cap-less Gate or block waits forever. It also hung the bare `actionlint -ignore ...` line | `ps`: `actionlint ... S futex_wait_queue`; timings `293ms 274ms 306ms 10009ms 331ms 10020ms 10015ms 10014ms` | add `timeout 300` to Gate step 2 (and a one-retry note), record the hang as a fact row with the observation count, keep the "no shellcheck is a fail" rule | cannot-run |
| D05 | skills/github-actions-quality-reference/run-control.md:69,73,79; releases.md:48 (FLOW-52 row) and :58-60; skills/ci-review/references/github.md:218-220 | the default branch is hard-coded as `main`. Of five real repos two use `master` and one `trunk`. `gh api repos/{owner}/{repo}/rules/branches/main` returns an answer for a branch that does not exist, so "prints nothing" reads as pass. FLOW-52 demands `refs/heads/main`, which cannot hold on master or trunk | cli `rules/branches/main` printed `copilot_code_review` only; ripgrep and fd (master) and cli (trunk) get no usable output from FLOW-02/03/05 | resolve `DEFAULT_BRANCH=$(gh api repos/{owner}/{repo} --jq .default_branch)` once and use it in FLOW-02/03/05/52 and in the settings block; write FLOW-52 as "the default branch" | procedure |
| D06 | skills/github-actions-quality-reference/run-control.md:70 (FLOW-02 step 2) | step 2 searches `^  $C:` and `name: $C` for a required context, but a required check is a check-run name. For matrix jobs it is `test (windows-latest)`; no job key equals it. Parentheses are also regex metacharacters | goreleaser step 1 printed `test (windows-latest)`, `test (ubuntu-latest)`, `license-check`, `dependency-review`, `lint`; step 2 with any of the matrix names finds nothing | tell the reader to strip the ` (...)` matrix suffix, use `grep -F`, and treat a name with a suffix as "a matrix leg is required" = finding GHA-FLOW-01 | procedure |
| D07 | skills/github-actions-quality-reference/agents-in-workflows.md:69 (AGENT-05) | the grep `'id-token:[[:space:]]*write\|^[[:space:]]*#'` prints every comment line of every workflow, "beside" the id-token line only by accident. The cell cannot be read | 71 lines ripgrep, 6 fd, 79 nushell, 293 cli, 44 goreleaser, almost none near an `id-token` line | print an `id-token: write` line only if no comment sits within 2 lines above or beside it (awk), or print the line with its 2 preceding lines | false-positive |
| D08 | skills/github-actions-quality-reference/run-control.md:159 (FLOW-13) | the pattern `curl \|wait-for\|until \|sleep \|docker compose up` flags downloads. `curl -LO .../cross-...tar.gz` is not a wait | ripgrep `ci.yml:152`, `release.yml:181` | drop bare `curl `; keep `curl[^|]*(--retry\|--max-time\|until)` and loops | false-positive |
| D09 | skills/github-actions-quality-reference/run-control.md:117 (FLOW-08) | `head_ref` grep minus `head_ref *\|\|` flags (a) `GITHUB_HEAD_REF: ${{ github.head_ref }}` env mappings and (b) the correct idiom `${{ github.head_ref && github.ref \|\| github.run_id }}` that carries its fallback after `&&` | nushell `ci.yml:21`, `beta-test.yml:23`, `pre-release-checkup.yml:14`; cli lock files x4 | limit the grep to `group:` lines and accept `head_ref &&` | false-positive |
| D10 | rules/github-actions-quality.md:72 (row 17), skills/github-actions-quality-reference/expressions-and-yaml.md:84,91 | MUST "never `run: >`". Eight nushell steps use `run: >-` to wrap one long command (`cargo ... build ... --profile`, `gh release download ... --pattern`), correct and intentional; no step uses it for two commands. The rationale ("folds lines into one command") only bites a multi-command body | nushell `ci.yml:80,88,96,183,228`, `nightly-build.yml:248`, `release-msi.yml:92`, `release.yml:142`; zizmor reports no harm | make it SHOULD, and flag only a folded body containing `&&`, `;`, `\|` or a second command word, or keep MUST and add "single command" as the stated exception | severity |
| D11 | rules/github-actions-quality.md:60 (row 5), skills/github-actions-quality-reference/tokens-and-oidc.md:60 | MUST: root `permissions: {}` plus a block on every job, and never `read-all`. 42 of 46 workflows lack the root `{}` and 48 jobs lack a block. Several roots are `contents: read` (ripgrep `ci.yml`, fd `CICD.yml`), where an unlisted job inherits read only. Four goreleaser files use root `read-all` with job-level scopes, the shape the OpenSSF Scorecard template ships (`scorecard.yml:9`). The rationale "a job with no block inherits the repository default, write in many repositories" is false when a root block exists | gate step 7: 9, 5, 13, 12, 9 jobs; check TOK-01 `read-all` 4 hits | split: MUST when the root block is absent or grants write; SHOULD (job block) when the root is `contents: read` and the job needs no more; state that `read-all` plus job blocks is acceptable only when every job narrows | severity |
| D12 | skills/github-actions-quality-reference/lint-stack.md:77,95,113 (GATE-05, GATE-08, GATE-09, GATE-06) | the gate-file selection `:(glob).github/**` plus `**/*.sh` pulls prose and data. `generated\|do not edit` matches prose in `.md` and `.cjs`; the recursive-walk grep matches a YAML data file; the zizmor greps match the word in `# zizmor: ignore` comments | cli: GATE-09 60 hits, none a workflow generator marker; GATE-05 `.github/workflows/scripts/spam-detection/eval-prompts.yml:4502`; GATE-08 3 and GATE-06 6 hits all `# zizmor: ignore[...]` comments | restrict to `.github/workflows/*.y*ml`, `Taskfile*`, `Makefile`, `*.mk`, `scripts/**/*.sh`; skip comment lines | false-positive |
| D13 | skills/github-actions-quality-reference/supply-chain.md:70 (PIN-05) | the smell grep misses the failure it names (a versioned URL with no digest) and flags producers and docs. It also misses setup-action `version:` inputs and package-manager installs in release jobs | misses: ripgrep `ci.yml:152`, `release.yml:181` (`curl -LO .../cross-...tar.gz; tar xf`, version var, no digest), goreleaser `release.yml:92,139` (`sudo snap install snapcraft --classic`, `version: nightly`), `go-task/setup-task version: 3.x`. False hits: cli `CONTRIBUTING.md:83,87` (`free-pro-team@latest`), `deployment.yml:432` (`shasum ... > checksums.txt`, a producer), goreleaser `release.yml:26-36` (consumer verifying a cosign bundle) | add `version:[[:space:]]*(latest\|nightly\|stable\|main\|master\|[0-9]+\.x)`, `(snap\|brew\|apt(-get)?) install`, `curl[^\|]*\.(tar\|zip)` with no `sha256sum\|shasum` within 5 lines; limit files to workflows and action manifests; drop `checksums?\.txt` or require a `checksums.txt` that is *downloaded*, not produced | false-positive |
| D14 | skills/github-actions-quality-reference/agents-in-workflows.md:40 (AGENT_ACTIONS), :41 selector; skills/ci-review/references/github.md agent-file selector; rules/github-actions-quality.md:46 (Gate step 8) | the agent selector is a closed list of five vendors. It matches nothing on cli/cli (two gh-aw agentic workflows with `.lock.yml`, `github/gh-aw-actions/setup`, the Copilot engine, `copilot-setup-steps.yml`) and nothing on goreleaser (`github/ai-moderator`, `issues: write`, `models: read`, on `issue_comment`). AGENT-01..11 and Gate step 8 are all silent there, which a literal reader scores as green | statements AGENT-01 to 11 all 0 hits on cli and goreleaser; AGENT-13 found 1 hit only through the `.md` glob | extend the list (`github/gh-aw-actions`, `github/ai-moderator`, `github/copilot`), add a second selector: any workflow carrying `gh-aw` or a `.lock.yml` generator header, any workflow with `models: read` | missing-rule |
| D15 | rules/github-actions-quality.md:5 (frontmatter `paths`), skills/ci-review/SKILL.md step 1 glob | `**/.github/workflows/*.md` and the list in step 1 do not match `.github/workflows/shared/*.md`, which gh-aw `imports:` pulls into the agent prompt, nor `.github/workflows/scripts/**` | cli `issue-triage.md:25` `imports: - shared/spam-criteria.md`; `shared/dependabot-triage-security.md` | use `**/.github/workflows/**/*.md` and scan `workflows/scripts/**` for AGENT rows | missing-rule |
| D16 | skills/github-actions-quality-reference/actions.md:74-76 (UNIT-09 ignores) | the line is documentation of two `-ignore` flags but sits in the run block as a bare `actionlint -ignore ... -ignore ...`. Run, it lints the whole repository and prints unrelated findings under the label of a GHA-UNIT-09 check | 104, 60, 72, 84, 24 output lines; hung on cli (D04) | mark it a comment, or add the target file argument and `# example` | procedure |
| D17 | skills/github-actions-quality-reference/releases.md:149-157; lint-stack.md:195-250 | "Wrong / Right" examples are in executable ```` ```sh ```` fences, including `git tag -f v0 && git push --force origin v0`, `gh release create "$TAG" --generate-notes`, `gh release edit "$TAG" --draft=false`, `act pull_request`. The rule tells agents to run the verification blocks; a literal run executes a force-push and a release | `ERROR: Permission to cli/cli.git denied to michael-herwig` (x5); `gh release create` with empty `TAG` printed its help. Denied by permissions only | use ```` ```text ```` or comment every line of a wrong example; add "never run" in the fence info | procedure |
| D18 | skills/github-actions-quality-reference/untrusted-input.md:53; SKILL.md:33; checks/docker_final_stage.sh | (a) the canary comment says "both lists must print nothing", while the action canary prints `canary: no action manifests listed (fine ...)` on four of five trees. (b) `docker_final_stage.sh` prints `canary: no action.yml listed` and exits 0 on four trees, while SKILL.md says a `.sh` check exits 2 and prints `did not run:` when it did not run, and ci-review says a check that read no file goes under `did not run:` | ripgrep, fd, nushell, goreleaser | exit 2 with `did not run: no action.yml` or define canary lines as informational | procedure |
| D19 | skills/github-actions-quality-reference/triggers.md:45 and :59-66 (SEC-05 cells) | SEC-05 MUST requires root `permissions: {}`, an inline `zizmor: ignore[dangerous-triggers] <reason>` and "no cache" for any `pull_request_target`. Five real files are data-only (labeler, milestone, config-reminder comment; no checkout of PR code, scoped job token) and fire the first two cells. The cells cannot tell a label bot from a pwn request, so the finding fires at the same MUST weight on both. zizmor 1.33.1 itself ships the same error for them | nushell `labels.yml:6`, `milestone.yml:9`, `friendly-config-reminder.yml:3`; goreleaser `milestone.yml:6`; cli `triage-pull-requests.yml:3` | keep MUST when a checkout, `run:` of PR content or a `uses: ./` exists under the trigger; make the reason comment SHOULD when none does; add a cell that lists PRT files with a checkout | severity |
| D20 | rules/github-actions-quality.md (Non-Negotiables, no row), skills/github-actions-quality-reference/tokens-and-oidc.md | zizmor's `github-app` audit errors in the Gate itself, with no row to cite. GitHub App tokens minted without `permission-*` narrowing carry the whole installation | cli `deployment.yml:332` (`actions/create-github-app-token`, `owner: github`, `repositories: cli.github.com`, no `permission-contents`), also `acceptance.yml:48-52` ignored with a reason | new row (see U1) | missing-rule |
| D21 | skills/github-actions-quality-reference/ (no row) | no row says a publish loop must not swallow its own failure | ripgrep `publish.yml`: `cargo publish -p $crate \|\| true` over 10 crates | new row (see U2) | missing-rule |
| D22 | skills/github-actions-quality-reference/expressions-and-yaml.md:71 (FLOW-21 grep) | the fallback grep matches only `contains('`, a literal first argument. A string-typed input as first argument, `contains(inputs.platforms, 'linux')`, is the same substring bug, and zizmor 1.33.1 did not report it either | cli `deployment.yml:54,98,204`, nothing from the grep, zizmor, or actionlint | add `contains\\([A-Za-z_.]*(inputs\|vars\|env\|github\\.event\\.inputs)[A-Za-z_.]*,` | false-positive (false negative) |
| D23 | skills/github-actions-quality-reference/releases.md:61-62; skills/ci-review/references/github.md:218-224 | the settings blocks use `$RULESET_ID` and `$BRANCH` that nothing sets. With the first command empty the second asks `rulesets/` and answers 404 | cli, all trees: `"message": "Not Found" ... "status": "404"` | guard on a non-empty first result; define `BRANCH` once (D05) | procedure |
| D24 | rules/github-actions-quality.md:35-45 (Gate preamble) | the Gate writes `zizmor.err` into the repository root and never deletes it, then lists `--others` files. A commit sweeps it in. ci-review deletes it by hand, the rule does not | `git status` showed `zizmor.err` after each gate run (I removed it) | write it under `${TMPDIR:-/tmp}` and read it from there | procedure |
| D25 | rules/github-actions-quality.md:39-40 | the Gate prints 24 to 104 actionlint lines and 748 to 1498 zizmor lines per run, about 80 percent `SC2086` info and `help[...]` noise, and no step says which part decides the verdict | gate output per repo in Runs | print the counts: `actionlint ... \| grep -c`, zizmor `--format=plain` summary line only, and the finding list at `--min-severity=medium` for the log | procedure |
| D26 | rules/github-actions-quality.md:71 (row 16) | the Non-Negotiable says "never a string output as a bare condition". The depth row GHA-FLOW-18 allows an output whose producer documents it as empty-or-`'true'`. fd uses exactly that shape (`IS_RELEASE`) | fd `CICD.yml:268,273,281` | add the exception to row 16 | severity |
| D27 | skills/github-actions-quality-reference/lint-stack.md:116-119 (GATE-11) | "each count must be at least 1" is read on `grep -c`, whose count is `0` for an empty `$GATE_LOG`; a literal agent compares "0" as a line of output | with `GATE_LOG=/dev/null`, output `0` x4 | print the failure condition: `[ "$(grep -c ...)" -ge 1 ] \|\| echo FAIL` | procedure |
| D28 | skills/github-actions-quality-reference/untrusted-input.md:56 (SEC-01) | the reading grep matches `matrix.*` and `env.*` with static values and every generated lock file. 56, 29, 71, 527, 23 hits; on cli 445 are in `.lock.yml`. The true hits (ripgrep `release.yml:32`, 3 `needs.create-release.outputs.version` in `run:`) are in the first 56 lines but not marked | counts in Runs | print only expressions inside `run:` bodies (awk), exclude files whose first 5 lines carry a generator marker, and keep `matrix.` only when the matrix has `include:` entries from inputs | false-positive |
| D29 | skills/github-actions-quality-reference/supply-chain.md:51 (PIN-01) | holds, but the row says an exact `# vX.Y.Z` comment and the cell's regex accepts any `v?N(.x)+`. fd comments `# v7`, `# v4`, `# v2` are caught, and `vedantmgoyal9/winget-releaser@SHA # v2` resolves while a moved tag would too: step 6 of ci-review ("the SHA resolves at the comment version") passes for a floating major | `gh api repos/.../commits/v7` returned the pinned SHA today | in ci-review step 6, require the comment to be an exact tag that is not a moving major | procedure |
| D30 | skills/github-actions-quality-reference/agents-in-workflows.md:~126 (AGENT-14) | `octoscan scan "$AGENT_FILE" --enable-rules prompt-injection` runs with an unset `AGENT_FILE` and a tool nothing installs; the prose pins HEAD `e14a93f` only | `sh: 3: octoscan: not found`, rc 127, on 5 of 5 trees | add the pinned install command and a `test -n "$AGENT_FILE"` guard, or list it under `did not run` explicitly | cannot-run |
| D31 | skills/github-actions-quality-reference/tokens-and-oidc.md:108 vs :112 | TOK-05 demands a deployment branch or tag policy. Its cell says only "empty rules and a null policy fails", so `required_reviewers` with `policy: null` passes the cell and fails the row. cli `production` is that shape | `{"name":"production","policy":null,"rules":["required_reviewers"]}` | make the cell fail when `policy` is null, regardless of rules | severity |
| D32 | skills/github-actions-quality-reference/run-control.md:156-158 (FLOW-12 count) | the two `grep -c` outputs compare `runs-on:` against `timeout-minutes:`; reusable-call jobs have no `runs-on`, and `runs-on:` inside a gh-aw heredoc or a matrix include string also counts. The counts differ by file for reasons unrelated to timeouts | cli: 15 `runs-on` vs 5 `timeout-minutes`, gh-aw lock files dominate | exclude generated files (first-five-lines marker) and call jobs | false-positive |

## Uncovered mechanisms

| id | mechanism | evidence | class |
|---|---|---|---|
| U1 | An App token minted by `actions/create-github-app-token` with no `permission-*` inputs carries every permission of the installation, for as long as the job lives and in every later step of the job. The Gate's own zizmor run reports it (`github-app`) with no row to cite | cli `deployment.yml:332-337`: owner `github`, repositories `cli.github.com`, no permission narrowing; used to push to the site repository | NEW CLASS, MUST candidate `GHA-TOK-08`: every App token names `permission-<scope>` for each scope it needs, plus `repositories:` |
| U2 | A publish step that swallows its own error. A multi-crate `cargo publish` loop with `|| true` leaves the registry with a partial set, the run green, and no alert | ripgrep `publish.yml`: `cargo publish -p $crate || true` (10 crates, `environment: publish`, trusted-publishing token) | NEW CLASS, MUST candidate `GHA-FLOW-61`: a publish, upload or release command is never followed by `|| true`, `; true`, `continue-on-error: true`, and a loop publishes with `set -e` plus a pre-existing-version skip test |
| U3 | A draft release that nothing publishes. `gh release create ... --draft` followed by uploads, and no job flips `isDraft`; the release depends on a human step the pipeline never names | ripgrep `release.yml:48,53` (`--draft`), no `gh release edit --draft=false` in any workflow | INSTANCE of GHA-UNIT-19's draft rule, but UNIT-19 is scoped to shared units. Candidate: extend the draft/publish check to application releases |
| U4 | A dispatch workflow that creates the tag locally (`git tag "$TAG_NAME"`) only to embed a version, then releases `--target "$GITHUB_SHA"` from whatever branch was dispatched. The tag never exists remotely before the release; the version string and the commit are caller-chosen | cli `deployment.yml:60-66,436-440`; `validate-tag-name` checks the regex only | INSTANCE of GHA-FLOW-52 (no default-branch refusal, no existing-tag refusal) |
| U5 | `if: always()` on a signing or attestation step. After a failed build the step attests whatever is in `dist/`, including stale or partial artifacts | goreleaser `release.yml:168-172` (`actions/attest` with `if: ${{ always() }}` over `dist/checksums.txt`, `dist/digests.txt`) | INSTANCE of GHA-FLOW-06 (each `always()` must be a gate, an upload or a cleanup), but the cell [GHA-FLOW-06] lists 5 `always()` lines and does not tell the reader that an attest step is none of the three |
| U6 | A composite action that restores and saves a cache with no input to switch it off will run its restore inside a credential job on the day someone calls it there | cli `.github/actions/setup-go/action.yml:44-62`; `deployment.yml` avoids it only by not using the action | NEW CLASS for `github-action-author`: a unit that caches exposes an input (default `true` or `false` by trust) and documents the credential-job caveat; instance of GHA-CACHE-01 for consumers, new for authors |
| U7 | A shared concurrency group that names no workflow. `group: ${{ github.head_ref \|\| github.ref_name }}` with `cancel-in-progress: true` collides with any other workflow in the repo that uses the same bare string, so one workflow cancels another | goreleaser `build.yml:3`; the rows say "never give a reusable workflow and its caller the same group" (FLOW-11) and "one fixed group per target" (FLOW-09) but nothing says every group string starts with `${{ github.workflow }}` unless it is a deliberate shared target | NEW CLASS, SHOULD candidate for FLOW-08: a group is `${{ github.workflow }}-...` unless the workflow is a deliberate shared-target writer |
| U8 | Release assets built under a different identity than the one that publishes: `actions/cache` as the artifact channel between the build job and the credentialed job, keyed by `github.sha` only | goreleaser `release.yml:62-68,106-112` | INSTANCE of GHA-CACHE-01 and GHA-CACHE-04 (key without OS or toolchain); but the mechanism "cache used as an artifact bus across a trust boundary" is not named, and GHA-CACHE-05/06 only treat artifacts |
| U9 | Unpinned toolchain installers and distribution channels inside the credential job: `sudo snap install snapcraft --classic`, `flatpak install flathub ...`, `dtolnay/rust-toolchain@master`, `version: nightly` for the release tool | goreleaser `release.yml:92-110,139`; ripgrep `release.yml:134,181` | INSTANCE of GHA-PIN-05 and GHA-PIN-01; the PIN-05 cell cannot see it (D13) |
| U10 | Version comment slot already taken by a `zizmor: ignore` comment: the line carries no version, so PIN-01 fails the same line the ignore needs | cli `acceptance.yml:48` | INSTANCE of GHA-PIN-01; the rule should say `# vX.Y.Z # zizmor: ignore[...]` is the order (the PIN-01 regex accepts it) |

## What held

- All 11 selftests of `checks/selftest.sh` ran green under dash; the five awk checks gave byte-identical output on five real trees under gawk, mawk and busybox awk, and `local_actions.sh` and `job_permissions.awk` handled cli's 4-space and reusable-call jobs correctly.
- `job_permissions.awk` (GHA-TOK-01) found 48 jobs without a block across the five trees and had no false positive in the 12 files hand-read.
- `tag_release.awk` (GHA-FLOW-50) found the missing ancestry job in 4 of 4 tag-triggered release workflows and printed nothing on cli (dispatch only).
- The pin cell (GHA-PIN-01) caught every non-SHA form: `@v7`, `@master`, `@stable`, `# latest`, `# master`, and the version-less comment on cli `deployment.yml:130`. 62 of 64 pins in these trees resolved to the version their comment named (ci-review step 6 command `gh api repos/OWNER/REPO/commits/TAG`), so the resolution procedure ran as written.
- actionlint (as wired in Gate step 2) found a real bug in fd that no human review had caught (`needs.crate_metadata.version`). The GHA-F03 fact held: all stale-linter rejections that appeared (`concurrency.queue`, `copilot-requests`, `job.workflow_ref`, custom runner label) are in the shim list or the label shim (`incredibuild-ubuntu-2204` is a custom self-hosted label the template shim covers).
- zizmor 1.33.1 pedantic online behaved as GHA-F04/F05 say: exit 14 on high findings, no offline notice on stderr, `zizmor.err` empty.
- FLOW-01/02 found the exact named mistake: goreleaser requires matrix legs `test (windows-latest)` and `test (ubuntu-latest)` directly with no gate job.
- FLOW-09 found cli's `cancel-in-progress: true` on the release dispatch; FLOW-50 found ripgrep, fd, nushell and goreleaser tag releases with no ancestry job; CACHE-01 found the cache restored into goreleaser's and cli's credential jobs, matching zizmor's `cache-poisoning`; TOK-02 found ripgrep's root `contents: write` + `id-token: write` over `cargo build`; SEC-01's grep contained the ripgrep and nushell injections that zizmor confirmed.
- The settings reads degrade as designed: 403/404 on `actions/permissions`, `code-scanning/default-setup`, `protection/required_status_checks` listed under `did not run:` with the status.
- The Gate's "a degraded zizmor is not a green one" check worked as a guard: with the token set, the offline/validation messages never appeared.
- The author checklist's step 5 commands (placeholder scan, `composite_outputs.awk`, `composite_prepost.awk`, `local_actions.sh`) ran silent on cli's composite action, as predicted.
- The ci-review report format and the claim scan produced a well-formed report for both trees; `Verdict: block` followed the stated rule (a surviving MUST).
