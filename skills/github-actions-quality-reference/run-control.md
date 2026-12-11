---
title: GitHub Actions Run Control Rules
summary: The GHA-FLOW rows for the aggregate gate and required checks, path filters, bot tokens, concurrency groups, job and step timeouts, matrix legs, runner labels, broken-run signals and the task-runner seam
---

# Run Control Rules

Owns what decides whether a run starts, what it blocks, and how it ends: the gate job and required checks, concurrency, timeouts, matrix legs, runner labels, the signal for a broken run, and the line between workflow YAML and a task runner. Expressions, YAML syntax and keyword availability are the GHA-FLOW-18 to 27, 40 and 41 rows. Triggers, schedules and event payloads are GHA-FLOW-29 to 39 and the GHA-SEC rows. Release triggers are GHA-FLOW-50 to 53. The lint gate is the GHA-GATE rows.

Contents: [Dates and Versions](#dates-and-versions) · [Running the Commands](#running-the-commands) ·
[Gates and Required Checks](#gates-and-required-checks) · [Broken-Run Signals](#broken-run-signals) ·
[Concurrency](#concurrency) · [Timeouts, Matrix and Runners](#timeouts-matrix-and-runners) ·
[Task Runner Seam](#task-runner-seam) · [Wrong and Right](#wrong-and-right) ·
[What Agents Get Wrong Here](#what-agents-get-wrong-here)

## Dates and Versions

Read 2026-12-11. Facts are cited as `[GHA-Fnn]`; their values live in [references/facts.md](references/facts.md). Re-check a row when GitHub changes a runner image, when actionlint ships a release, or after 3 months.

| Fact | Value (as of 2026-12) | Source and source date | Rows |
|---|---|---|---|
| Job timeout | default 360 minutes, the hosted cap. A job that hits `timeout-minutes` concludes `cancelled` with the annotation "The job has exceeded the maximum execution time"; `timed_out` was never seen in 15 of 15 sampled timeouts [GHA-F27] [GHA-F28] | [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), 2026-12-11 | 12, 28, 60 |
| Hosted caps | job 6 h; run 35 d; matrix 256 jobs; macOS concurrency 5 (Free, Pro, Team) or 50 (Enterprise) | [limits](https://docs.github.com/en/actions/reference/limits), 2026-12 | 12 |
| `ubuntu-slim` | container runner, 1 vCPU, 5 GB, jobs capped at 15 minutes, no Docker-in-Docker | [hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), 2026-12 | 12 |
| `concurrency.queue` | `single` (default, one pending run) or `max` (100 pending, first in first out); `max` with `cancel-in-progress: true` is a validation error; github.com and GHEC only [GHA-F31] | [changelog](https://github.blog/changelog/2026-05-07-github-actions-concurrency-groups-now-allow-larger-queues), 2026-05-07 | 09, 10 |
| Runner labels | Ubuntu 26.04 labels `ubuntu-26.04` and `ubuntu-26.04-arm` [GHA-F29]; `ubuntu-latest` moved from 24.04 to 26.04 between 2026-10-19 and 2026-11-19, and the image README followed on 2026-11-24; `windows-latest` is Windows Server 2025 with VS 2026 (rollout 2026-06-08 to 06-15); `macos-latest` is macOS 26 arm64 (migration from 2026-06-15) | [changelog](https://blog.github.com/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/), 2026-09-17 | 16 |
| Retirements | `macos-14` retired 2026-11-02. `ubuntu-22.04` retires 2027-04-17 with brownouts on 2027-03-23, 03-30, 04-06 and 04-13 [GHA-F30]. `macos-15` retires 2027-11-29 with brownouts 2027-11-01 to 11-24 | [runner-images 13518](https://github.com/actions/runner-images/issues/13518), [14254](https://github.com/actions/runner-images/issues/14254), [15456](https://github.com/actions/runner-images/issues/15456), 2026-12 | 16 |
| Larger runners | the image is picked per runner. `ubuntu-latest` on larger runners had not moved off 24.04 for the reporter, and two GitHub pages disagree on `macos-latest-large` | [runner-images 15505](https://github.com/actions/runner-images/issues/15505), open on 2026-12-11 | 16 |
| Path-filter caps | a diff of more than 3,000 files stops matching a path filter, so the workflow does not run [GHA-F39]. `paths` is documented for `push`, `pull_request` and `pull_request_target` only, not for `merge_group` | [workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#git-diff-comparisons), 2026-12-11 | 04 |
| `GITHUB_TOKEN`-made PR | its `pull_request` runs (`opened`, `synchronize`, `reopened`) are created but wait for approval by a user with write access. Other events made with the token start no run, except `workflow_dispatch` and `repository_dispatch`. A `workflow_dispatch` run never satisfies a required check | [events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), read 2026-12-11 | 07 |
| GitHub Actions app id | 15368, observed on a live ruleset; the docs do not state it | [REST rules](https://docs.github.com/en/rest/repos/rules), observed 2026-12-11 | 03 |
| Forged required statuses | WFX Phantom, 2026-11-10 to 11-12: forged success statuses accepted by name-only matching | [Semgrep](https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/), 2026-11 | 03 |
| actionlint and zizmor | actionlint 1.7.12 [GHA-F01] rejects `ubuntu-26.04` and `cache-mode` [GHA-F03]. zizmor 1.33.1 [GHA-F04]: `concurrency-limits` is pedantic-only, flags a missing `concurrency` block or a block without `cancel-in-progress`, and ignores an explicit `cancel-in-progress: false` and reusable-only workflows | [zizmor audits](https://docs.zizmor.sh/audits/), 2026-11-22 | 01, 08, 09 |
| Task output | Task 3.53.1 adds `::error title=Task '...' failed::` itself when `GITHUB_ACTIONS=true`. A `::warning` line echoed by hand prints literally on GitLab, which has no step summary | [Task output](https://taskfile.dev/docs/guide/output), 2026-12-11 | 58 |

Numbering. This file holds GHA-FLOW-01 to 16, 28, 57, 58, 59 and 60. GHA-FLOW-17 to 27, 29 to 41 and 50 to 56 live in other depth files, and the rule index routes them. No rule sits between GHA-FLOW-41 and GHA-FLOW-50. The gate's versions and ordering are the GHA-GATE rows.

Not measured (2026-12-11): the check state of a gate that uses `!cancelled()` after a manual cancel (GHA-FLOW-01 uses `always()`, so the answer does not change the rule); what `paths` on `merge_group` does at run time (GHA-FLOW-04 forbids the filter either way).

## Running the Commands

Run every command from the repository root. `git ls-files` prints paths relative to the current directory. A list that comes back empty prints nothing, which reads as a pass, so run the canary first. `CHECKS` points at the checks directory of this skill: use the path the rule index gives for your install.

```sh
CHECKS=.claude/skills/github-actions-quality-reference/checks
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | awk 'END { if (NR == 0) print "canary: no workflow file listed" }'
```

A block labelled `GHA-FLOW-NN` holds the commands of that row. A comment line says what a hit means. Where a row says "Reading heuristic", the command seeds a read and its output is never a pass by itself.

## Gates and Required Checks

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-FLOW-01 | Give every workflow that feeds branch protection one aggregate gate job. Its `needs:` lists every other job, it runs on `if: always()`, and its body fails unless every `needs.*.result` is `success` or `skipped`. | A status function alone leaves the gate green over a red job. A gate with no `if:` is skipped on failure, and a skipped job counts as green. `always()` plus the result check fails closed on cancel. The gate has no checkout, so the docs' warning that `always()` can hang until the timeout does not apply. GitHub's own page says "Use always() with needs for required checks" ([troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)). A timed-out leg concludes `cancelled` [GHA-F28], so a `contains(needs.*.result, 'failure')` gate passes it. | See block GHA-FLOW-01. The first command lists workflows with no gate: each one listed must produce no required check. The second prints nothing: a `contains(needs.*.result, ...)` gate must test `cancelled` too. Reading heuristic: compare each gate's `needs:` with the job keys in its file, and treat a gate job with no `if:` line as a violation. | MUST |
| GHA-FLOW-02 | Require only gate checks. Never require a matrix leg, a job that `needs` others, or a job that is cancelled by design. Keep the gate's job name unique across the repository and constant. Update the ruleset in the same change that renames it. A gate inside a reusable workflow is named `<caller job> / <callee job>`. | Required checks match by name and ignore workflow, matrix and event ([troubleshooting rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/troubleshooting-rules)). A renamed gate waits forever. A required dependent job skips to green. | See block GHA-FLOW-02 (settings: needs `gh` and a token). The first command prints gate names only. For each printed name set `C` and run the second: exactly one line means one producer. Zero lines means no producer in this repository, or a `<caller> / <callee>` name that you read by hand. Two lines or more means the name is not unique. | MUST |
| GHA-FLOW-03 | Bind every required check to the app that produces it (`integration_id` in rulesets, `checks[].app_id` in classic protection). Never use "any source" or `-1`. Keep every push-capable bot out of the bypass list. | In the WFX Phantom incident attackers posted forged success statuses, and name-only matching accepted them ([Semgrep](https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/)). The REST docs for [rulesets](https://docs.github.com/en/rest/repos/rules) name `integration_id`. The [branch protection](https://docs.github.com/en/rest/branches/branch-protection) page says "Pass -1 to explicitly allow any app to set the status". | See block GHA-FLOW-03 (settings): prints nothing. As of 2026-12 the GitHub Actions app id is 15368 (Dates and Versions). | SHOULD, settings |
| GHA-FLOW-04 | A workflow that produces a required check has no `paths`, `paths-ignore`, `branches` or `branches-ignore` filter on `pull_request` or `merge_group`. Filter inside the workflow instead: a `changes` job computes flags, jobs carry `if:` on those flags, and the gate accepts `skipped`. No bot writes a `[skip ci]` keyword or a `skip-checks:` trailer onto a PR branch. | A workflow skipped by a filter or a skip keyword leaves its checks "Pending" and blocks the merge. A job skipped by `if:` reports "Success" ([troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)). Path filters also stop matching past the 3,000-file diff cap [GHA-F39]. The docs list `paths` for `push`, `pull_request` and `pull_request_target` only. | Reading heuristic: see block GHA-FLOW-04. No hit under `pull_request` or `merge_group` may sit in a file that holds a required gate. A `push` filter is allowed. actionlint reports `"paths" filter is not available for merge_group` as an `[events]` error [GHA-F01]. | MUST |
| GHA-FLOW-05 | When a merge queue is on, every workflow that produces a required check lists `merge_group:`. Its jobs never read `github.event.pull_request.*` without a fallback. | Without `merge_group` the queue never receives the check, and the merge fails ([merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)). The `merge_group` payload has no `pull_request` object, so `github.event.pull_request.number` reads empty there. | See block GHA-FLOW-05 (settings for the first command). If it prints `merge_queue`, the second command lists no gate-bearing file, and you read every hit of the third. | MUST |
| GHA-FLOW-06 | Give every `if:` that must run after a failed or skipped dependency an explicit status function. Use `!cancelled()` on work jobs and steps. Use `always()` only on the GHA-FLOW-01 gate, on log or report uploads, and on cleanup. Put a one-line reason beside each `always()`. Never put `always()` on a checkout, setup, publish or deploy job. | An `if:` with no status function is ANDed with an implicit `success()`, so `if: needs.a.result == 'failure'` never runs ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)). `always()` also runs after a cancel, and the docs warn that it can hang until the timeout. A job killed by its own `timeout-minutes` is cancelled [GHA-F28], so `always()` on a publish job publishes after a timeout cancel. | See block GHA-FLOW-06. The first command lists candidates: each hit must contain a status function. The second lists the `always()` uses: each must be a gate, an upload or cleanup, and carry a reason. | MUST |
| GHA-FLOW-07 | A bot that opens or pushes to a PR whose required gate must pass uses a GitHub App installation token (or a PAT), so that the `pull_request` event fires. A `GITHUB_TOKEN` push followed by `gh workflow run` (`workflow_dispatch`) only validates the commit: a dispatched run never satisfies a required check. Run an automated merge as `gh pr merge --match-head-commit` with the judged SHA, and only after a gate that ran on `pull_request` or `merge_group` passed. Tags: see GHA-FLOW-51. | Events made with `GITHUB_TOKEN` start no workflow run, except `workflow_dispatch` and `repository_dispatch`. As of 2026-12 the `pull_request` runs of a `GITHUB_TOKEN`-made PR are created but wait for approval by a user with write access ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), [GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token)). Checks from a `workflow_dispatch` run "do not satisfy a required status check in a branch ruleset" ([troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)). Without this, a release PR waits forever for checks, and a bot merge deploys nothing. | See block GHA-FLOW-07. The first command lists the sites that create or push: read which token each uses. The second lists dispatch sites: in a repository with a required gate, none may stand in for the PR's checks. The third prints nothing. | MUST |

```sh
# GHA-FLOW-01: workflows with no gate. Each one listed must produce no required check
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -L -E -e 'toJSON\(needs\)' -e 'needs\.\*\.result' --
# GHA-FLOW-01: a contains(needs.*.result ...) gate that never tests cancelled. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | HAS='contains\(needs\.\*\.result' LACKS='cancelled' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-FLOW-02: step 1, the required contexts. Prints gate names only
gh api "repos/{owner}/{repo}/rules/branches/main" --jq '.[]|select(.type=="required_status_checks").parameters.required_status_checks[].context'
# GHA-FLOW-02: step 2, set C to one printed name. Exactly one line is one producer
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E -e "^  $C:" -e "^    name: *['\"]?$C['\"]? *\$" --
# GHA-FLOW-03: required checks with no app binding. Prints nothing
gh api "repos/{owner}/{repo}/rules/branches/main" --jq '.[]|select(.type=="required_status_checks").parameters.required_status_checks[]|select(.integration_id==null)'
# GHA-FLOW-04: every event-level filter key. Read the event above each hit: pull_request and merge_group hits in a gate file are findings
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E '^    (paths|paths-ignore|branches|branches-ignore):' --
# GHA-FLOW-04: skip keywords. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -i -E '\[(skip ci|ci skip|no ci|skip actions|actions skip)\]|skip-checks' --
# GHA-FLOW-05: a merge queue exists when this prints merge_queue
gh api "repos/{owner}/{repo}/rules/branches/main" --jq '.[].type'
# GHA-FLOW-05: workflows without merge_group. With a queue, no gate-bearing file may be listed
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -L -E '^ +merge_group:' --
# GHA-FLOW-05: pull_request reads in those files. Read each hit for a fallback
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'github\.event\.pull_request\.' --
# GHA-FLOW-06: needs results in a condition. Each hit must contain a status function
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'if:.*needs\.[A-Za-z0-9_-]+\.result' --
# GHA-FLOW-06: every always(). Each must be a gate, an upload or cleanup, with a reason
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'if: *(\$\{\{ *)?always\(\)' --
# GHA-FLOW-07: sites that create a PR or push. Read the token of each
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'gh pr create|create-pull-request|git push' --
# GHA-FLOW-07: dispatch sites. None may stand in for a PR's checks
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'gh workflow run' --
# GHA-FLOW-07: a merge without the head-commit guard. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'gh pr merge' -- | grep -v -F -e '--match-head-commit'
```

## Broken-Run Signals

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-FLOW-60 | Never use `timed_out` as the signal for a timeout. Any `workflow_run` consumer, gate or alert that reacts to a broken run or job treats `cancelled` as broken. Alternatively it compares against `success` and `skipped` (`!= 'success' && != 'skipped'`, or the GHA-FLOW-01 jq form). A consumer that must not page on concurrency cancels reads the job annotations for "exceeded the maximum execution time" instead of dropping `cancelled`. | As of 2026-12 a job that hits `timeout-minutes` concludes `cancelled` (15 of 15 on a public repository), and its run concludes `cancelled` unless another job failed (13 of 15) [GHA-F28]. `timed_out` occurred 0 times in 1,600 sampled runs and in six large repositories. An alert on `failure` or `timed_out` is silent for every run where the timeout was the only failure. A `contains(needs.*.result, 'failure')` gate passes a timed-out leg. The docs agree: the job "will get cancelled" ([limits](https://docs.github.com/en/actions/reference/limits)). | See block GHA-FLOW-60: prints nothing, or every hit carries a comment that accepts missing timeouts. Watched red on a planted `workflow_run` alert and a planted `contains` gate, and quiet on the right file. | MUST |

```sh
# GHA-FLOW-60: a result or conclusion test on failure or timed_out that never names cancelled. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E "(workflow_run\.conclusion|needs\.[^ ]*\.result)[^|&]*(==|, *) *'(failure|timed_out)'" -- | grep -v -F 'cancelled'
```

## Concurrency

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-FLOW-08 | Give a workflow that runs on `pull_request` a top-level `concurrency` group keyed by workflow and PR, with a run-id fallback for every other event, and `cancel-in-progress: true` (see Wrong and Right). A file that serves both PRs and the default branch sets `cancel-in-progress` to `github.event_name == 'pull_request'`. | `github.head_ref` exists only on `pull_request`. Without the fallback every push run shares one group, and the runs cancel each other. Group names are case-insensitive and repository-wide ([concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)). | See block GHA-FLOW-08. The first command prints nothing. The second lists `pull_request` workflows with no top-level `concurrency`: each needs a reason. | SHOULD |
| GHA-FLOW-09 | Give every deploy, publish, release, pages or registry-push workflow or job a concurrency group with `cancel-in-progress: false`, or with `queue: max`. Never use `true`. Use one fixed group string per target, shared by every workflow that touches that target. | A cancelled half-finished publish leaves partial state behind. A separate group per workflow lets two writers race. | See block GHA-FLOW-09. The first command lists every `true`: no hit may sit in a job that publishes or deploys (reading heuristic). The second prints nothing: every workflow that holds `id-token: write`, `packages: write` or `pages: write` has a `concurrency:` line. | MUST |
| GHA-FLOW-10 | Use `queue: max` only when every queued run must execute in order, such as ordered migrations or per-commit deploys. Never combine it with `cancel-in-progress: true`. A workflow that must also run on GHES uses `cancel-in-progress: false` alone (GHA-FLOW-40). | "`cancel-in-progress: false` queues everything" is a common belief and it is wrong: with the default `queue: single`, one run is pending and each newer pending run replaces the older one. The combination `queue: max` plus `cancel-in-progress: true` is a validation error ([concurrency reusable](https://github.com/github/docs/blob/main/data/reusables/actions/actions-group-concurrency.md)). Only `single` and `max` exist. As of 2026-12 `queue` exists on github.com and GHEC only, since 2026-05-07 [GHA-F31]. | See block GHA-FLOW-10. The first command lists files that hold both keys: read the block of each. The second prints nothing. | SHOULD |
| GHA-FLOW-11 | Never give a reusable workflow and its caller the same concurrency group value. Leave the callee's `concurrency` unset, or give it a distinct literal prefix. | The callee sees the caller's name in `github.workflow`, so a shared group cancels the caller ([reusing workflow configurations](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/reusing-workflow-configurations.md)). | See block GHA-FLOW-11. It lists each reusable workflow that sets a group: compare the group string with those of its callers. | MUST |

```sh
# GHA-FLOW-08: a head_ref read with no fallback. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'head_ref' -- | grep -v -E 'head_ref *\|\|'
# GHA-FLOW-08: pull_request workflows with no top-level concurrency. Each needs a reason
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | HAS='^  pull_request:' LACKS='^concurrency:' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-FLOW-09: every cancel-in-progress true. None may sit in a publish or deploy job
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'cancel-in-progress: *true' --
# GHA-FLOW-09: workflows that hold a publish scope and no concurrency line. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | HAS='(id-token|packages|pages): *write' LACKS='^ *concurrency:' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-FLOW-10: files that hold both queue max and cancel-in-progress true. Read each block
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | HAS='queue: *max' ALSO='cancel-in-progress: *true' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-FLOW-10: invented queue keys. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'max-queued|queue: *(fifo|[0-9])' --
# GHA-FLOW-11: reusable workflows that set a group. Compare with the callers' groups
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | HAS='^  workflow_call:' ALSO='^ *group:' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
```

## Timeouts, Matrix and Runners

Starting values for GHA-FLOW-12 and GHA-FLOW-28. Use about twice the p95 of recent green runs once you have it.

| Job kind | Minutes |
|---|---|
| lint and gate | 10 |
| unit tests | 30 |
| multi-OS leg | 45 |
| deploy | 15 |

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-FLOW-12 | Give every job that has `runs-on:` in a release, publish or deploy workflow, every job on a self-hosted runner, and every job that holds a write-scoped token or an `environment:` an explicit `timeout-minutes` of about twice the p95 of recent green runs. A value over 60 carries a comment that names the measured p95. Jobs on `ubuntu-slim` stay at 15 or less. A job that only `uses:` a reusable workflow is exempt, because the callee sets the timeout. GHA-FLOW-28 extends this to every other job. | As of 2026-12 the default is 360 minutes, the hosted cap [GHA-F27] ([limits](https://docs.github.com/en/actions/reference/limits)). A hung publish holds its `cancel-in-progress: false` group (GHA-FLOW-09) and a self-hosted machine for six hours. | Reading heuristic: see block GHA-FLOW-12. The first command lists the files in scope. For each, the two counts must be equal: they assume 2-space indentation and `-H` keeps the file name when one file is listed. Read a file when the counts differ. A workflow named `release`, `publish` or `deploy` that the scope pattern misses is read by hand. | MUST |
| GHA-FLOW-28 | Give every other job that has `runs-on:` an explicit `timeout-minutes`, using the table above. | The same 360-minute default applies. This is SHOULD, not MUST: 4 of 5 well-run public exemplar projects set no timeout on CI jobs (measured 2026-12-11), and a hung test job costs minutes, not partial state. | See block GHA-FLOW-28: the two counts are equal per file. | SHOULD |
| GHA-FLOW-13 | Give steps that wait on a network, a server or a polling loop their own `timeout-minutes`. | One hung step otherwise consumes the whole job budget. | Reading heuristic: see block GHA-FLOW-13 for the seed, then read each hit for a step timeout. | SHOULD |
| GHA-FLOW-14 | Set `strategy.fail-fast: false` on every test matrix. `fail-fast: true` needs a comment that explains why one failure makes the other legs worthless. | The default is `true`, which cancels sibling legs and hides their verdicts ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). | See block GHA-FLOW-14: prints nothing. | SHOULD |
| GHA-FLOW-15 | Never read a matrix job's output as if it held one value. Give each leg a unique output name, or aggregate the legs in a downstream job through an artifact. | With a shared name, "the last matrix job that runs and sets the output will override the output value". An empty value is not set at all ([outputs](https://github.com/github/docs/blob/main/data/reusables/actions/jobs/section-defining-outputs-for-jobs.md)). | Reading heuristic: see block GHA-FLOW-15. Read any job that has both keys. | MUST |
| GHA-FLOW-16 | Pin an exact runner label on release, publish, deploy and signing jobs, and on every job whose toolchain matters (`ubuntu-26.04`, `windows-2025`, `macos-26` as of 2026-12 [GHA-F29]). Allow `-latest` only on jobs that use no OS toolchain, and on one scheduled canary that runs the main test job on all three `-latest` labels. Bump a pin before its image's brownout dates. Never use a retired label. A larger runner's label is a name its owner chose: never infer the OS from a `-latest` in that name. Record the image in the runner settings, or use a pinned platform label. | As of 2026-12 `ubuntu-latest` moved from 24.04 to 26.04 between 2026-10-19 and 2026-11-19, and the default Java changed from 17 to 25 ([changelog](https://blog.github.com/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/), [runner-images 14748](https://github.com/actions/runner-images/issues/14748)). The image README advises pinning, and a flip on a random day breaks a release ([runner-images](https://github.com/actions/runner-images)). Larger runners did not follow that move, and their image is picked per runner ([manage larger runners](https://raw.githubusercontent.com/github/docs/main/content/actions/how-tos/manage-runners/larger-runners/manage-larger-runners.md)). Retirement dates: Dates and Versions. | See block GHA-FLOW-16. The first command lists `-latest` uses: each hit must be the canary or a toolchain-free job. The pattern has no `runs-on:` prefix, so it also catches `runs-on: [ubuntu-latest]` and matrix values. The second prints nothing. The third hits carry a dated retirement comment. | SHOULD |

```sh
# GHA-FLOW-12: files in scope (publish scope, environment or self-hosted). Prints them
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | HAS='id-token: *write|packages: *write|pages: *write|contents: *write|deployments: *write|environment:|self-hosted' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-FLOW-12 and GHA-FLOW-28: job counts per file. The two outputs must give equal counts per file
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -c -E '^    runs-on:' --
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -c -E '^    timeout-minutes:' --
# GHA-FLOW-13: steps that wait. Read each hit for a step timeout
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'curl |wait-for|until |sleep |docker compose up' --
# GHA-FLOW-14: matrix files with no fail-fast line. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | HAS='^ +matrix:' LACKS='fail-fast:' xargs -0 -r awk -f "$CHECKS"/file_gate.awk --
# GHA-FLOW-15: jobs that declare strategy or outputs. Read any job that has both
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E '^    (strategy|outputs):' --
# GHA-FLOW-16: every -latest label. Each must be the canary or a toolchain-free job
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E '(ubuntu|windows|macos)-latest' --
# GHA-FLOW-16: retired labels. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'macos-14|ubuntu-20\.04' --
# GHA-FLOW-16: labels that retire soon. Each hit needs a dated retirement comment
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'ubuntu-22\.04|macos-15' --
```

## Task Runner Seam

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| GHA-FLOW-57 | Put every command a developer must be able to run locally (lint, test, build, package, generate, report production) in the task runner. A CI step calls it as `task <target>` with at most one `env:` block, and a shell body longer than 5 lines moves into a task. Keep in the workflow what only the platform provides: triggers, `permissions`, secret mapping, cache keys and restore, artifact upload, `services`, matrix fan-out, `concurrency`, environments, timeouts and runner selection. | One task layer serves both platforms and the developer shell. The boundary rests on runner documentation and on argument, not on a measured failure, so it ships as CONSIDER. The measured parts are GHA-FLOW-58 and GHA-FLOW-59. | Reading heuristic: see block GHA-FLOW-57. Count the body lines of each hit. | CONSIDER |
| GHA-FLOW-58 | A task runs with no CI variables and no credentials. Secrets enter as environment variables that the workflow step maps, and the task skips or degrades when they are absent. A task reads a platform variable only with a local default (`${RUNNER_TEMP:-/tmp}`), never branches its logic on `GITHUB_ACTIONS` or `GITLAB_CI`, and never mints a token, uploads an artifact or calls a platform API. Service endpoints come from the environment, not from hard-coded service names. A task that another platform also runs never echoes `::` workflow commands by hand: it uses Task's own `output: group` markers, or writes `$GITHUB_STEP_SUMMARY` only when that variable is set. | A fork-triggered run receives no secrets except `GITHUB_TOKEN`, and GitLab protected variables reach only protected refs ([using secrets](https://docs.github.com/en/actions/how-tos/security-for-github-actions/security-guides/using-secrets-in-github-actions), [GitLab variables](https://docs.gitlab.com/ci/variables/)). A `::warning` line printed literally on GitLab, which has no step summary (measured under a local GitLab runner emulator). Task adds `::error` itself only when `GITHUB_ACTIONS=true` (Dates and Versions). | See block GHA-FLOW-58: prints nothing. A `${VAR:-default}` read is allowed and is not matched. Read any other hit. Run the task once with no CI variables set. | SHOULD |
| GHA-FLOW-59 | Never count on Task's `sources` and `generates` up-to-date skip in CI unless the workflow restores `.task/` and the `generates` paths through `actions/cache`. | The fingerprint lives in `.task/` inside the workspace. A fresh runner has none, so the task always runs: `Task "package" is up to date` on the second local run, then a rebuild after `rm -rf .task` (measured). The cache key belongs to the workflow (GHA-CACHE rows). | See block GHA-FLOW-59: when the first command lists a file, the second must list a workflow. Otherwise no step or review claim may rely on the skip. | SHOULD |

```sh
# GHA-FLOW-57: multi-line run bodies. Count the lines of each; over 5 is a candidate for a task
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E 'run: *[|>]' --
# GHA-FLOW-58: task files that read CI context, mint tokens or echo workflow commands. Prints nothing
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/[Tt]askfile*.y*ml' ':(glob)**/*.taskfile.y*ml' ':(glob)**/taskfiles/**' ':(glob)**/[Jj]ustfile' ':(glob)**/mise.toml' ':(glob)**/.mise.toml' | xargs -0 -r grep -H -n -E 'secrets\.|ACTIONS_ID_TOKEN|id_tokens|upload-artifact|gh api|glab |echo[^#]*::(error|warning|notice|group)|(GITHUB_ACTIONS|GITLAB_CI)[^:-]|\$(GITHUB|RUNNER|CI_PROJECT)_[A-Z_]+([^:A-Z_-]|$)|\$\{(GITHUB|RUNNER|CI_PROJECT)_[A-Z_]+\}' --
# GHA-FLOW-59: task files that declare sources or generates
git ls-files -z --cached --others --exclude-standard -- ':(glob)**/[Tt]askfile*.y*ml' ':(glob)**/*.taskfile.y*ml' ':(glob)**/taskfiles/**' | xargs -0 -r grep -l -E '^[[:space:]]+(sources|generates):' --
# GHA-FLOW-59: workflows that restore .task. Must list a file when the command above did
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' | xargs -0 -r grep -H -n -E '(^|[[:space:]/-])\.task(/|[[:space:]]|$)' --
```

## Wrong and Right

The ruleset requires a matrix leg, and the workflow has no gate. Require one `gate` job and feed `jq` through `printf`, so that the step also runs under `shell: sh` (GHA-FLOW-01, GHA-FLOW-02).

```yaml
# wrong: the ruleset requires the check "test (ubuntu-26.04)"; rename or skip that leg and the merge waits or passes
jobs:
  test:
    strategy:
      matrix: { os: [ubuntu-26.04, windows-2025] }
    runs-on: ${{ matrix.os }}
    timeout-minutes: 30
    steps: [{ run: task test }]
```

```yaml
# right: ruleset requires "gate" only
jobs:
  test:
    strategy:
      fail-fast: false
      matrix: { os: [ubuntu-26.04, windows-2025] }
    runs-on: ${{ matrix.os }}
    timeout-minutes: 30
    steps: [{ run: task test }]
  gate:
    if: always()
    needs: [test]                       # every job; add a job, add it here
    runs-on: ubuntu-26.04
    permissions: {}
    timeout-minutes: 10
    steps:
      - env:
          NEEDS: ${{ toJSON(needs) }}
        run: printf '%s' "$NEEDS" | jq -e 'all(.[]; .result == "success" or .result == "skipped")'
```

As of 2026-12, actionlint 1.7.12 [GHA-F01] reports `label "ubuntu-26.04" is unknown` [GHA-F03]. A copy of this body needs `self-hosted-runner.labels: [ubuntu-26.04]` in `.github/actionlint.yaml` until actionlint releases the label (GHA-FLOW-27).

A path filter on a required workflow stays Pending when it skips. Filter inside (GHA-FLOW-04).

```yaml
# wrong
on:
  pull_request:
    paths: ['src/**']
```

```yaml
# right: no filter on the trigger. A changes job sets a flag, jobs test it, the gate accepts skipped
on:
  pull_request:
jobs:
  changes:
    # computes outputs.src ('true' or 'false') by diffing the PR against its base
  build:
    needs: changes
    if: needs.changes.outputs.src == 'true'
```

A PR group with no run-id fallback makes every push run share one group (GHA-FLOW-08).

```yaml
# wrong
concurrency:
  group: ${{ github.workflow }}-${{ github.head_ref }}
  cancel-in-progress: true
```

```yaml
# right
concurrency:
  group: ${{ github.workflow }}-${{ github.head_ref || github.run_id }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
```

A deploy that cancels in progress leaves partial state. Queue instead (GHA-FLOW-09).

```yaml
# wrong
concurrency:
  group: deploy-production
  cancel-in-progress: true
```

```yaml
# right
concurrency:
  group: deploy-production
  cancel-in-progress: false
```

A release job with no timeout waits 360 minutes on a hung publish. State one (GHA-FLOW-12).

```yaml
# wrong
publish:
  runs-on: ubuntu-26.04
  environment: release
```

```yaml
# right
publish:
  runs-on: ubuntu-26.04
  environment: release
  timeout-minutes: 15
```

An alert on `timed_out` never fires, because a timeout concludes `cancelled`. Alert on anything that is not a pass (GHA-FLOW-60).

```yaml
# wrong
if: github.event.workflow_run.conclusion == 'failure' || github.event.workflow_run.conclusion == 'timed_out'
```

```yaml
# right
if: github.event.workflow_run.conclusion != 'success' && github.event.workflow_run.conclusion != 'skipped'
```

A task that echoes a workflow command prints it literally on GitLab. Use Task's own grouping (GHA-FLOW-58).

```yaml
# wrong: Taskfile.yml
version: '3'
tasks:
  lint:
    cmds:
      - echo "::warning::lint found issues"
      - ./scripts/lint.sh
```

```yaml
# right: Taskfile.yml
version: '3'
output: group
tasks:
  lint:
    cmds:
      - ./scripts/lint.sh
```

## What Agents Get Wrong Here

1. **Trusting implicit defaults.** The agent omits `timeout-minutes` (360 by default), writes a gate with no status function (skipped means green), writes `needs.x.result == 'failure'` without `!cancelled()` (the implicit `success()`), relies on `fail-fast` defaulting to true, and believes `cancel-in-progress: false` queues every run. This bites most, and no linter flags any of it. Check: GHA-FLOW-12, 28, 01, 06, 14, 10 by the greps and count comparisons above.
2. **Template copy across job classes.** The agent copies `cancel-in-progress: true` from a CI template onto a deploy, puts `if: always()` on every follow-up job including publishes, gives a caller and its callee the same `${{ github.workflow }}` group, or uses `head_ref` with no fallback. Check: GHA-FLOW-09, 06, 11, 08. Read the job that each hit sits in.
3. **Blindness to platform settings.** The agent adds `paths:` to a required workflow "to save minutes", requires matrix legs, renames the gate, forgets `merge_group`, expects a `GITHUB_TOKEN` PR to run CI or a dispatched run to satisfy a required check, or assumes a check name proves its source. Check: GHA-FLOW-04, 02, 05, 07 by grep, and GHA-FLOW-02, 03 by `gh api` against the ruleset.
4. **Stale-era knowledge.** The agent assumes `ubuntu-latest` means 22.04 or 24.04 (as of 2026-12 it is 26.04 [GHA-F29]), writes retired labels such as `macos-14`, invents `max-queued`, `queue: fifo` or `concurrency.max-pending`, and "fixes" an actionlint error on `queue` or `ubuntu-26.04` by deleting the key. Check: GHA-FLOW-16 and GHA-FLOW-10 greps, and the Dates and Versions table.
5. **Expecting `timed_out`.** The agent writes an alert or a gate that tests `failure` and `timed_out` and leaves out `cancelled`, so the one failure that a timeout produces passes silently. Check: GHA-FLOW-60 grep, and the `cancelled` clause of GHA-FLOW-01.
6. **Portability by detection.** The agent branches a task on `GITHUB_ACTIONS`, reads `GITHUB_WORKSPACE`, puts `${{ secrets.X }}` in a Taskfile, echoes `::error::` in a task that another platform also runs, or declares `sources` and `generates` and expects CI to skip the rebuild. Check: GHA-FLOW-58 grep and one run of the task with no CI variables set, then GHA-FLOW-59.
