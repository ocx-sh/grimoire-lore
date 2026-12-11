---
title: Held-out validation round 2, GitHub monorepos and large projects
round: 2
slice: gh-monorepo
repos:
  - rust-lang/rust @ e8d2d8e4cd2c190e0fe469aa8dbb5644dbf275ef
  - bevyengine/bevy @ a9abe93e56020054d6af1ac1d080b4fc38f24b91
  - apache/airflow @ 697a24c2b7fed77c83b7bac877ca919fe0f1e592
  - grafana/grafana @ 49fd90e64b785b0b36802812cd16084d9608dd92
  - pytorch/pytorch @ 5be9a4b7f6c949c42cc41b60204b77ce72db44c1
date: 2026-12-11
---

# Held-out round 2: gh-monorepo

Deliverable is defects in the shipped CI artifacts, not in the repositories. Tools: actionlint 1.7.12, zizmor 1.33.1 (online, `GH_TOKEN` from `gh auth token`), shellcheck 0.11.0, check-jsonschema, gawk, mawk and busybox awk. zizmor and shellcheck were installed into `~/.cache/research-lang/ci-tools/pyvenv` (they were missing). `act` and `octoscan` were not installed, so their cells are `did not run`. Only GET calls were made to GitHub. The `releases.md` sh blocks of this round hold no mutating command (the r1 `git push --force` block is gone); I grepped every block for `push`, `tag -f`, `release create`, `-X` before running anything.

No repository of this round appears in `github-exemplars.md`, `gitlab-exemplars.md` or `heldout-r1-*.md` (listed and grepped first: the r1 set was ripgrep, fd, nushell, cli, goreleaser, structlog, pydantic, axios, prettier, query, deno, next.js, home-assistant, uv, workers-sdk and the privileged/unit sets).

## Repositories

| Repo | Why it fits | CI shape |
|---|---|---|
| rust-lang/rust | merge by an external bot (bors), dynamic matrix from `jobs.yml` via a Rust tool, `push` to bot branches, scheduled mirror, OIDC publish | 3 root workflows plus 53 nested copies under subtree dirs (inert), 6 action manifests, `permissions` root with `id-token: write` |
| bevyengine/bevy | merge queue (`merge_group`), `$/` self-repository syntax, `workflow_run` PR comment bot, 13 individually required checks | 14 workflows, 2 local actions |
| apache/airflow | path-filter-driven selective checks, reusable workflows with a trusted second checkout (`path: workflow-version`), 68 workflows, schedules, S3 publish | 68 workflows, 15 manifests |
| grafana/grafana | 107 workflows, `concurrency.queue`, node20 local actions, `./` self-references, release PR flow, renovate approver agent | 107 workflows, 19 manifests |
| pytorch/pytorch | 162 workflows, 6 `@generated` files, `push: tags: ciflow/*` PR-trigger tags, `secrets: inherit` (273), Bedrock agent jobs on `workflow_run` | 162 workflows, 28 manifests |

## Runs

Commands: the Gate fence of `rules/github-actions-quality.md` copied step by step (steps 1 to 8, output saved per step, zizmor stderr to a file outside the tree); then all 51 `sh` blocks of the 12 depth files extracted verbatim and run with POSIX `sh` (dash) per repository; `checks/selftest.sh`; the two checks no block calls (`local_actions.sh`, `docker_final_stage.sh`); every awk check under gawk, mawk and busybox awk (outputs identical on all five trees). Blocks that say "set once" were also run with their setup block prepended. Settings cells ran as GET calls with `gh`.

### rust-lang/rust

| Step | Result | Verdict |
|---|---|---|
| Gate 1 | shellcheck 0.11.0 present | held |
| Gate 2 actionlint (3 files) | 16 findings: 11 `shellcheck`, 5 `runner-label` (`ubuntu-26.04`, `ubuntu-26.04-arm`) | runner-label is the documented staleness the shim fixes; shellcheck hits TRUE style findings |
| Gate 3 zizmor | exit 14; 7 template-injection, 3 artipacked, 2 excessive-permissions error, 2 undocumented-permissions | `excessive-permissions` TRUE: root `permissions: id-token: write, packages: write` (ci.yml:21-24) on a workflow that runs PR code; GHA-TOK-01 |
| Gate 4 | no WARN | held |
| Gate 5, 6 | 5 did not run (no vendored schema); 6 nothing | after vendoring the schema in scratch: 6 manifests ok |
| Gate 7 | 3 MUST (jobs `calculate_matrix`, `job`, `outcome`, root grant write) | TRUE, root is wide |
| Gate 8 | nothing | TRUE negative (no agent) |
| `tag_release.awk` | nothing | TRUE negative (no tag release) |
| `local_actions.sh` | nothing | held |
| `docker_final_stage.sh` | `src/tools/rust-analyzer/.github/actions/github-release/Dockerfile:4: WORKDIR in the final stage (SHOULD)` | TRUE (the action has `runs.image: Dockerfile`) |
| `run_expr.awk` | 1 hit, `ghcr.yml:37: ${{ secrets.GITHUB_TOKEN }}` | a secret in a script body: read, not injection; the hit is a candidate only (held) |
| supply-chain-2 (pin cells) | 204 lines, 131 of them in nested `.github/workflows` dirs, 107 are Dockerfile `FROM` lines of product images | FALSE positive volume, see A04, A09 |
| settings | `rules/branches/main`: 0 required-check rules; classic `required_status_checks`: 404; environments `bors` and `publish-crates-io` both with a custom branch policy; `sha_pinning_required`: 403 | 0 is not a finding here (bors gates), see A02, A03 |

### bevyengine/bevy

| Step | Result | Verdict |
|---|---|---|
| Gate 2 | 156 findings: 100 shellcheck, 52 `[action]` and 4 `[workflow-call]` all `$/...` | `$/` messages are exactly what the shim's two regexes cover (held); shellcheck TRUE |
| Gate 3 | exit 14: 24 template-injection, 10 undocumented-permissions, 7 concurrency-limits, 2 error dangerous-triggers (`ci-comment-failures.yml`, `workflow_run`) | dangerous-triggers is a candidate: the workflow comments "must not checkout a PR", downloads an artifact and unzips it into the workspace (GHA-SEC-07 reading); TRUE-ish |
| Gate 7 | 1 MUST (`docs.yml`, root write), 46 SHOULD (root read) | held: severity split matches the file's root |
| `run_expr.awk` | 16 hits: 6 are `${{ fromJSON(inputs.alsa) && 'libasound2-dev' \|\| '' }}` in `install-linux-deps/action.yml:54-59`, 2 `github.event.number` | FALSE positives: the expression yields a literal or an integer, see A06 |
| `local_actions.sh`, `tag_release.awk`, `docker_final_stage.sh` | nothing | held |
| settings | `rules/branches/main`: 0 rules and classic `required_status_checks`: 404, but `repos/.../branches/main` shows `protection.required_status_checks` with 13 contexts bound to app 15368 | the settings cell reads "no required check" on a protected branch, see A02 |

### apache/airflow

| Step | Result | Verdict |
|---|---|---|
| Gate 2 | 272 findings: 167 shellcheck, 103 `[expression]` (`input "push-image" is typed as string by reusable workflow ... bool value cannot be assigned`), 2 `[events]` | the typed-string message is the one `templates/actionlint.yaml` says is not shimmed (quote the value): TRUE finding, held |
| Gate 3 | exit 14: 135 undocumented-permissions, 20 concurrency-limits, 18 template-injection, 17 excessive-permissions error, 16 dependabot-cooldown | TRUE (permissions); dependabot-cooldown TRUE per GHA-PIN-07 |
| Gate 4 | 10 lines, all `WARN audit ... github_env: couldn't determine shell type` | FALSE positive of the step, see A01 |
| Gate 7 | 12 MUST, 106 SHOULD | held; the 12 MUST jobs sit under root `permissions: write` TRUE |
| `local_actions.sh` | 9 hits, all `uses: ./workflow-version/.github/actions/...` | FALSE positive: `workflow-version` is a second `actions/checkout` `path:`, see A05 |
| `tag_release.awk` | nothing | TRUE negative |
| agents blocks, unscoped | 450 lines in block 3, 47 in block 2, 0 agent files | FALSE positive volume, see A07 |

### grafana/grafana

| Step | Result | Verdict |
|---|---|---|
| Gate 2 | 4 findings: 3 shellcheck, 1 syntax-check `unexpected key "queue" for "concurrency"` (`release-npm.yml:6`) | `queue` is shimmed in the template (held) |
| Gate 3 | 226 `self-repository` help, 131 undocumented-permissions, 51+4 template-injection, 69 ref-version-mismatch, 18 excessive-permissions, 3 dangerous-triggers | self-repository is 226 of about 560 findings at SHOULD, see A10 |
| Gate 6 | `.github/actions/changelog/action.yml:26: using: 'node20'`, `report-go-cache-sizes/action.yml:5: using: node20` | TRUE (GHA-UNIT-10 / rule 20); regex handled both quoted and bare |
| Gate 5 after vendoring the schema | `build-go` and `build-targz` inputs `os`, `arch` lack `description`; others | TRUE (GitHub requires `description` on inputs) |
| `local_actions.sh` | 10 hits | 8 FALSE (`./pr/...`, `./.grafana-main/...` checkout paths); 1 TRUE: `deploy-storybook.yml:88 uses ./.github/actions/yarn-install`, directory absent from the tree (dangling reference) |
| `run_expr.awk` | 85 hits, 19 are `${{ matrix.name }}` | `matrix.name` of a literal include is a candidate; read: held |
| agents | `renovate-approve.yml` uses `anthropics/claude-code-action` | selector found it (held); AGENT-04/10 hit lines read as TRUE |

### pytorch/pytorch

| Step | Result | Verdict |
|---|---|---|
| Gate 2 | 17 findings: 13 shellcheck, 4 `[action]` `could not parse action metadata ... unexpected key "type" for definition of input` | TRUE: `type:` is not an action-input key; GitHub ignores it |
| Gate 3 | exit 14: 438 self-repository, 273 secrets-inherit, 201 unpinned-uses error, 169 undocumented-permissions, 136+87 excessive-permissions, 66 artipacked, 46 unpinned-images, 45 template-injection error, 12 github-env error, 2 cache-poisoning, 1 unsafe-checkout | TRUE on pins (first-party `@main` self calls), secrets-inherit |
| Gate 4 | 23 WARN: 1 `failed to validate .../update_pytorch_labels.yml as workflow`, 22 `github_env` shell type | the first is a TRUE degraded-zizmor line (a file dropped from the scan); the 22 are FALSE (A01) |
| Gate 7 | 474 MUST (root absent), 39 SHOULD | TRUE |
| `tag_release.awk` | 129 lines: 65 `no ancestry`, 64 `no full fetch` | 129 FALSE positives of the intent: the `push: tags` globs are `ciflow/...` PR-trigger tags, not releases, see A03 |
| agent selector | 2 files: `claude-autorevert-advisor.yml`, `hardened-pr-review-run.yml` | held |
| `agent_prompt.awk` (Gate 8) | nothing | FALSE negative: `claude-autorevert-advisor.yml` puts `${{ inputs.suspect_commit }}`, `${{ inputs.pr_number }}` and `${{ inputs.signal_pattern }}` (JSON of CI log and test data) in `prompt:` with `--allowedTools "Bash,Read,Glob,Grep,WebFetch"`, see A08 |
| `local_actions.sh` | nothing | held |
| generated scan | 8 hits, 6 real `@generated` files; `slow.yml:4` matches a URL `generated-stats` | FALSE (A11) |

### ci-review run (literal) on rust-lang/rust and pytorch (agent files)

I followed `skills/ci-review/SKILL.md` steps 1 to 7 literally on the rust tree (whole setup: 3 root workflows, 6 manifests, plus the 53 nested files the step 1 pathspec returns) and on the two pytorch agent workflows. Scope step: the `**/.github/workflows/*.yml` pathspec returned 56 workflow files for rust, of which 53 are inert (A09). Generator scan: one hit, `src/tools/rust-analyzer/.github/workflows/update-generated.yml:1` (`name: Update generated code`), a false hit, while `ci.yml` itself is "calculated by citool from jobs.yml" with no marker (a generator of the matrix, not of the file; read by hand). Gates: the fence ran as written. Checks: `selftest.sh` printed `selftest ok: 13 checks`; awk checks as above. Dimensions read by hand on rust:

- D1: none; `COMMIT_MESSAGE: ${{ github.event.head_commit.message }}` under `env:` (ci.yml:63) is the compliant mapping.
- D3: `ci.yml` root `id-token: write` and `packages: write`, no job block on the 3 jobs (MUST by GHA-TOK-01); `TOOLSTATE_REPO_ACCESS_TOKEN: ${{ secrets... }}` in root `env:` (ci.yml:38), GHA-TOK-04 (SHOULD); AWS keys and `DATADOG_API_KEY` are mapped per step (held). `actions/checkout` without `persist-credentials: false` in ci.yml (3 uses; zizmor artipacked) while the job holds `packages: write` (GHA-SEC-09 MUST). `environment:` is an expression that yields `''` for PR runs: a dynamic environment, which GHA-TOK-05 does not describe.
- D4: `ghcr.yml:48` downloads `crane` from a versioned URL with `curl | tar` and no digest, in a job with `packages: write` and a registry login (GHA-PIN-05 MUST).
- D6: no gate job (`outcome` is a toolstate publisher), no `merge_group`; merge is by an external bot on `automation/bors/auto`. GHA-FLOW-01, -04, -05 do not describe it (A03).
- D9: `post-merge.yml` `publish` holds `id-token: write` with an `environment:` and a checked-out repo; push to `main` only, no tag release; ancestry n/a.
- Settings (step 5): required-check rule count 0 (`did not run` truth: bors is the gate), environments both with a custom branch policy (held), `sha_pinning_required` 403 (`did not run: GHA-PIN-11, 403`).
- Verdict: block (GHA-TOK-01 MUST, GHA-SEC-09 MUST, GHA-PIN-05 MUST). Output format of step 7 was followable; the report fits the template.

pytorch agent files (D10): `claude-autorevert-advisor.yml` has `environment: bedrock` and `id-token: write`, `--allowedTools "Bash,..."` (bare `Bash`, block `agents-in-workflows-4` printed it: TRUE), a prompt built from dispatch inputs (A08), `allowed_bots: "pytorch-auto-revert[bot],pytorch-bot[bot]"` (an explicit bot list, held). `hardened-pr-review-run.yml` is a `workflow_run` consumer that gates on `workflow_run.event == 'pull_request_target'` and `workflow.path`, root `permissions: {}`, a separate untrusted-review job with its own environment and no network/Bash: it satisfies GHA-SEC-07 and GHA-AGENT-02, -04, -05, -06 on reading. Settings call returned 403 for `actions/permissions`.

### github-action-author checklist on one unit

Unit: `grafana/.github/actions/setup-go` (composite) and `build-go`. Walking steps 1 to 5 literally:
- Contract: `build-go` inputs `os` and `arch` have no `description` (checklist "Inputs. Give each a description"): TRUE, and the schema layer prints it only after vendoring the schema.
- Cache: `setup-go` exposes `cache` and `cache-build` switches: the checklist item "a unit that restores a cache exposes an input that switches it off" held.
- Pins: `actions/setup-go@v6.5.0` and `actions/cache@v4` tag pins with no lockfile (GHA-PIN-01 MUST; `v4` is a moving major).
- Runtime: `changelog` declares `node20` (checklist: `node24`): TRUE.
- Step 5 of the skill needs `.github/schemas/github-action.json`, which the skill copies in "Before you start" with `curl`; the URL and the `git hash-object` recorded value (`659b89cf`) are not checkable offline. Followed without dead end otherwise.

## Artifact defects

| id | file:line in the shipped artifact | defect | evidence | proposed fix | kind |
|---|---|---|---|---|---|
| A01 | `rules/github-actions-quality.md:42` (Gate step 4) and `lint-stack.md` GHA-GATE-08 | `grep -E '^ *WARN '` fails the gate on any WARN, including zizmor's per-step `github_env: couldn't determine shell type`, which is not a degraded run (zizmor audited the file, one step skipped) | airflow 10, pytorch 22 such lines; the genuine degradation in the same log (pytorch `failed to validate update_pytorch_labels.yml`) is 1 line. A literal reader cannot clear the 32 lines by fixing anything but the workflow's `shell:` | split the grep: fail on the four known texts (`offline mode`, `failed to validate`, `failed to parse input`, `no commit matching`) and `^fatal`, and print other WARN lines under a read-only `note:`; add `github_env ... shell type` to the known-benign list with the `shell:` fix | false-positive |
| A02 | `skills/ci-review/references/github.md:250-256` (settings block) | two wrong claims: "a 404 means no classic protection" and "0 required_status_checks rules is a GHA-FLOW-01/02 finding, never bound". A 404 also answers a token without admin rights, and classic protection counts nothing in `rules/branches` | bevy: `rules/branches/main` has 0 rules, `.../protection/required_status_checks` returns 404, yet `gh api repos/bevyengine/bevy/branches/main --jq .protection.required_status_checks` lists 13 contexts bound to app 15368. rust: 0 rules because bors is the gate | add the public read `gh api "repos/$REPO/branches/$BRANCH" --jq '.protection.required_status_checks'` (works without admin, shows `checks[].app_id`); rewrite: rules count 0 and `protection` empty and 404 means `did not run: GHA-FLOW-03, cannot read protection`, finding only when `protection.required_status_checks.checks` is empty | procedure |
| A03 | `rules/github-actions-quality.md` row 11 and 12; `run-control.md` GHA-FLOW-01, -04, -05 | no row for a merge done by an external bot (bors, rust-bors, homu, mergify queue): workflows trigger on `push: branches: automation/bors/auto`, there is no `merge_group`, no gate job, and the bot's own status is the required check. Rows 11 and 12 read as a finding on a correct setup, and the concurrency exception for `try` branches (group keyed by `github.sha`) matches no row | rust ci.yml:11-17 and 33-34 (`group: ... ((github.ref == '.../try-perf' \|\| ...) && github.sha) \|\| github.ref`) | add a CONSIDER row: with an external merge bot the bot's branch list replaces `merge_group`, the bot's status replaces the gate job, the concurrency group keys try builds by SHA | missing-rule |
| A04 | `skills/github-actions-quality-reference/checks/tag_release.awk:11-13` and `releases.md` block GHA-FLOW-50 | the check treats every `push: tags:` workflow with a credential as a release and prints `no ancestry` and `no full fetch`. Tag patterns such as `ciflow/op-benchmark/*` are PR-trigger tags: the tag points at an unmerged PR head, so ancestry on the default branch can never hold | pytorch: 129 lines from 65 workflows, 0 releases among them | skip a workflow whose every tag pattern contains a `/` namespace without a version glob, and print a `read: tag namespace` line instead; document the ciflow shape (see Uncovered mechanisms U1) | false-positive |
| A05 | `skills/github-actions-quality-reference/checks/local_actions.sh:1-8` (GHA-PIN-06) | a `uses: ./<dir>/.github/actions/x` where `<dir>` is the `path:` of a second `actions/checkout` is a valid local action but prints `names no tracked action` | airflow 9 of 9 hits (`./workflow-version/...`), grafana 8 of 10 (`./pr/...`, `./.grafana-main/...`); the only TRUE hit is `grafana deploy-storybook.yml:88 ./.github/actions/yarn-install` (directory absent) | collect each `path:` value of a checkout step in the same file and skip a `uses:` whose first segment equals one, printing `read: checkout path` instead | false-positive |
| A06 | `skills/github-actions-quality-reference/checks/run_expr.awk:3` | the platform-value exception omits `github.event.number` (an integer, not `OBJECT.number`), `github.event.pull_request.head.repo.fork` (boolean) and a `fromJSON(...) && 'literal' \|\| ''` ternary whose result is a literal | bevy 8 of 16 hits (6 ternary at `install-linux-deps/action.yml:54-59`, 2 `github.event.number`), grafana 2 `head.repo.fork` | add `github.event.number`, the boolean `.fork` and ternaries whose both arms are quoted literals to the exception list | false-positive |
| A07 | `skills/github-actions-quality-reference/agents-in-workflows.md:87-98` (blocks GHA-AGENT-04 wildcard line, GHA-AGENT-06 head reads, GHA-AGENT-07 cache, GHA-AGENT-08 step outputs) | the comments say "in an agent job" or "read each hit in an agent file" but the commands scan every workflow, not the agent file list | airflow block 3 prints 450 lines with 0 agent files; pytorch 408, grafana 359 (agent files: 2 and 1). A literal reader who does not look at the agent file list reads hundreds of unrelated lines; `ci-review` SKILL step 4.2 already warns about the volume | prefix each block with the agent file list as input: `... \| HAS="$AGENT_HAS" xargs -0 -r awk -f "$CHECKS"/file_gate.awk -- \| tr '\n' '\0' \| xargs -0 -r grep ...` and print `did not run: no agent file` when empty | procedure |
| A08 | `skills/github-actions-quality-reference/checks/agent_prompt.awk:20-27` (Gate step 8, GHA-AGENT-01) | denies only `github.event.*`, `github.head_ref`, `toJSON`; passes `${{ inputs.* }}`, `${{ needs.*.outputs.* }}` and `${{ env.* }}` in a prompt. A `workflow_dispatch` input is collaborator-class (rule row 1) and here carries CI log and test data written by PR authors | pytorch `claude-autorevert-advisor.yml` `prompt:` lines `**Suspect commit:** ${{ inputs.suspect_commit }}` and a JSON fence `${{ inputs.signal_pattern }}` (free-text test names and log URLs from PR-authored tests), agent runs `Bash`; Gate step 8 printed nothing | print `FILE:LINE: dispatch or call input in agent step, read its producer: EXPR` for `inputs.` (identifier-shaped names ending `_number`, `_sha`, `_id` excepted); make the GHA-AGENT-01 row name `inputs.*` of a free-text type | missing-rule |
| A09 | `skills/ci-review/SKILL.md:95-96,118` and `releases.md` block GHA-FLOW-50 to 61, `supply-chain.md` Tier S block (`**/.github/workflows/*.yml`) versus Gate step 2 (root only) | the `**/` pathspec includes nested `.github/workflows` directories that GitHub never runs (subtree copies), while the Gate lints only the root: the two disagree on what is in scope | rust: 3 root workflows, 53 nested; Tier S pin block printed 131 of its 204 lines for nested inert files (`compiler/rustc_codegen_cranelift/.github/workflows/abi-cafe.yml:46 actions/checkout@v6`) | use `:(glob).github/workflow[s]/*.yml` (root) in every block; list nested composite actions separately (they run when a root workflow references them with `./path`) | false-positive |
| A10 | `rules/github-actions-quality.md:43` (Gate step 3, `--persona=pedantic --min-severity=low`) and GHA-GATE-07 | the self-repository audit emits one `help` per local `uses: ./`, a SHOULD row that the same set says actionlint 1.7.12 and GHES cannot satisfy; it is the largest audit line count on the two biggest trees and buries the MUST audits in a log of hundreds of findings | pytorch 438 of about 1,640 findings, grafana 226 of about 560 | print `zizmor ... \| sort \| uniq -c` per audit id first, or add a documented `--min-severity=medium` split with the pedantic run for SHOULD rows only | severity |
| A11 | `skills/ci-review/SKILL.md:118` (generator scan `tolower($0) ~ /generated\|do not edit/`) | matches the word anywhere in the first 5 lines: a URL, a workflow `name:`; and misses a generator that leaves no marker (rust `ci.yml` "calculated by citool") | pytorch `slow.yml:4` (`.../generated-stats/stats/slow-tests.json`), grafana 2 hits, rust `update-generated.yml:1 name: Update generated code`; 6 of 8 pytorch hits real | anchor to a comment: `/^[[:space:]]*#.*(@generated\|DO NOT EDIT\|auto-?generated by)/` | false-positive |
| A12 | `skills/github-actions-quality-reference/agents-in-workflows.md:42-44`, `run-control.md:52`, `triggers.md:107-108`, `lint-stack.md:166`, `supply-chain.md` GHA-PIN block with `$BAD_SHA` | blocks depend on a variable set by an earlier block (`AGENT_HAS`, `BRANCH`, `WF_FILE`, `BASE`), while `ci-review` SKILL.md:77-79 says a shell may start fresh and step 4.2 says run one block at a time. A reader who runs block 2 alone gets `file_gate.awk: HAS is required` once per file batch; `$BRANCH` empty queries `rules/branches/` | run on 5 trees: agents blocks 2-4 print 3 to 6 stderr lines each, run-control block 3 queries an empty branch (rc 1, 17 lines vs 26 with the prefix) | start each dependent block with `: "${AGENT_HAS:?run the set-once block first}"` (same for BRANCH, WF_FILE, BASE, BAD_SHA, GATE_LOG), as `lint-stack-3` and `supply-chain-4` already do | procedure |
| A13 | `skills/github-actions-quality-reference/supply-chain.md` block GHA-PIN-04 (Dockerfile line) | comment says "the FROM line of runs.image: Dockerfile" but the glob is every `**/Dockerfile*` in the repository | rust 107 of 204 lines, pytorch 56, grafana 47, airflow 37, all product or test-image Dockerfiles | restrict to the Dockerfile an `action.yml` `runs.image` names (reuse the list `docker_final_stage.sh` builds) and keep a separate CONSIDER cell for CI image Dockerfiles | false-positive |
| A14 | `skills/ci-review/SKILL.md:159-160` and Gate step 5 (`.github/schemas/github-action.json` absent: `did not run`) | the schema layer, which found the only metadata defects on grafana (missing input `description`) and pytorch (`type:` key, numeric default `200`), does not run in a review because the reviewed repo does not vendor the schema; the review skill never fetches it into `$SCRATCH` | grafana, pytorch printed `did not run` in step 5; after vendoring `https://json.schemastore.org/github-action.json` into scratch, `check-jsonschema` printed errors on both and `ok` on airflow, rust, bevy | in ci-review step 2.1: when absent, fetch the schema into `$SCRATCH` and run step 5 against it, labelled `schema fetched, blob hash X, not vendored` | procedure |
| A15 | `skills/ci-review/references/github.md:248` | `REPO=example-org/example-repo` is a literal assignment that a literal reader runs; the depth files use `{owner}/{repo}` placeholders resolved by `gh` from the git remote, so two conventions exist and the review skill's own list (SKILL.md:278) names `$REPO` | literal run: `gh api repos/example-org/example-repo` returns 404, `BRANCH` empty, the `:?` aborts: loud, but a dead end until the reader edits | `REPO=$(gh repo view --json nameWithOwner --jq .nameWithOwner)` | procedure |
| A16 | `skills/github-actions-quality-reference/lint-stack.md` block GHA-GATE-12 (`gh api .../code-scanning/default-setup`) and `run-control.md` GHA-PIN-11 call | needs `admin:repo_hook` / Actions-policy rights; on every public tree not owned by the reviewer it answers 403 | all 5 trees; the skills already say `did not run: <row>, <status>` for ci-review, but the depth-file cell prints a bare `gh:` error with no marker | wrap each settings cell in `gh api ... \|\| echo 'did not run: GHA-GATE-12, no admin token'` | procedure |
| A17 | `skills/ci-review/SKILL.md:161-165` | claims `actionlint` hung on large trees and prescribes batches of 10 above 100 workflow files; not reproduced | pytorch 162 files in one `xargs -0 -r timeout 300 actionlint` call returned (exit 1, 17 findings) well under the timeout | keep the `timeout 300` and the `exit 124` line; mark the batching as "if it hangs", not "above 100 files" | fact |

## Uncovered mechanisms

| id | mechanism | where | class |
|---|---|---|---|
| U1 | **Tag push as a PR execution channel.** A bot pushes `ciflow/<suite>/<pr>` tags that point at an unmerged PR head; 78 workflow files name `ciflow/` (several trigger on `push: tags: ciflow/...`) and run PR code with `secrets: inherit` and `id-token: write` (`attention_op_microbenchmark.yml:3-17,53`). The only guard is who may push the tag, a tag ruleset, which is GHA-FLOW-53 territory, but the rule treats tag pushes only as releases | pytorch | new class (instance of GHA-SEC-05/06 intent: PR code under a privileged trigger; no row names `push: tags` as one) |
| U2 | **External merge bot instead of a merge queue** (bors): trigger on bot-owned branches, no gate job, try-build concurrency keyed by SHA | rust ci.yml | new class (adjacent to GHA-FLOW-04, -05; see A03) |
| U3 | **Dynamic `environment:` expression** that resolves to `''` on PR runs and to a protected environment on bot branches, so one job is both unprivileged and privileged | rust ci.yml:68-71 | instance of GHA-TOK-05, but the verification cell (`gh api environments`) cannot see it; the row says "names an environment" |
| U4 | **Subtree-synced inert workflow copies** (53 files) that look like CI to every glob-based reader | rust | new class (scope, see A09); no ID owns "GitHub only runs root `.github/workflows`" |
| U5 | **Trusted-second-checkout pattern** (`path: workflow-version`, `uses: ./workflow-version/.github/actions/...`) to run the workflow's own revision of local actions beside the target tree | airflow `ci-image-build.yml:172-185` | instance of GHA-SEC-06 and GHA-PIN-06; the PIN-06 check misfires on it (A05) and no row blesses it |
| U6 | **Dangling local action reference** `uses: ./.github/actions/yarn-install` with the directory deleted, only reachable on one `if:` branch | grafana `deploy-storybook.yml:88` | instance of GHA-PIN-06 (the check caught it) |
| U7 | **PR comment bot unzips an artifact into the workspace and reads `./NR` into a shell variable and an API path** | bevy `ci-comment-failures.yml:48-60` | instance of GHA-SEC-07 (artifact extracted outside `RUNNER_TEMP`) and GHA-SEC-03 |
| U8 | **Action input key `type:`** (a `workflow_call` keyword written in `action.yml`) silently ignored by GitHub | pytorch 4 manifests | instance of GHA-UNIT-02/03 (the schema layer and actionlint both catch it, but only when run) |
| U9 | **Unverified tool download in a `packages: write` job** (`curl -sL ... \| tar -xzf -` of `crane`, versioned URL, no digest) | rust `ghcr.yml:48` | instance of GHA-PIN-05 (held, TRUE) |
| U10 | **Root `id-token: write` + `packages: write` on a workflow that builds fork PR code** | rust ci.yml:21-24 | instance of GHA-TOK-01 and GHA-TOK-02 (held, TRUE) |

## What held

- Gate fence ran as written on all five trees with no syntax error under dash; `xargs` exit 123 and the clean `grep` exit 1 are documented and matched what I saw.
- `selftest.sh`: `selftest ok: 13 checks` under POSIX sh.
- All awk checks produced byte-identical output under gawk, mawk and busybox awk on pytorch, airflow and grafana (and gawk versus mawk on all five).
- `job_permissions.awk` severity split followed the root: rust and bevy MUST on write roots, airflow 12 MUST / 106 SHOULD, pytorch 474 MUST where the root is absent. Each MUST I read was correct.
- Gate step 6 caught both `node20` declarations in grafana, quoted and bare.
- Gate step 4 caught the one real degraded-zizmor line (pytorch `failed to validate`).
- The actionlint shim template covers every staleness message seen (`$/` x56, `queue`, `ubuntu-26.04`); the unshimmed `typed as string ... bool value` message on airflow is a real error, as the template says.
- `local_actions.sh` found a real dangling reference (grafana `yarn-install`); `docker_final_stage.sh` found a real final-stage `WORKDIR`.
- Rule row 5 (permissions), row 9 (pins), row 15 and the agent rows named every real problem I found by reading rust ci.yml and the pytorch agent workflows, except the items in the table above.
- `github-action-author`: the cache-switch checklist item matched grafana's `setup-go` design; the contract section found missing input descriptions once the schema layer ran.
- `ci-review` step 7 template, the `did not run:` discipline and the "never run a Wrong/Right block" warning (no mutating command ran this round).

No clones are kept: the shallow clones under `~/.cache/research-lang/exemplars/ci/heldout-r2/gh-monorepo/` are deleted.
