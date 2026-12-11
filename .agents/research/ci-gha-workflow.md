---
title: "GitHub Actions run control: gates, required checks, concurrency, timeouts, matrix, runner labels, expressions, YAML, schedules, event payloads and keyword availability (consolidated)"
topic: ci-gha-workflow
model: claude-opus-5-5
date: 2026-12-11
rule_prefix: GHA-FLOW
consolidates:
  - .agents/research/ci-gha-workflow/gha-run-gates.md
  - .agents/research/ci-gha-workflow/gha-concurrency-cost.md
  - .agents/research/ci-gha-workflow/gha-expressions-yaml.md
  - .agents/research/ci-gha-workflow/gha-schedule.md            # wave 2
  - .agents/research/ci-gha-workflow/gha-event-payloads.md      # wave 2
  - .agents/research/ci-gha-workflow/gha-keyword-availability.md # wave 2
grounding:
  - .agents/research/ci-audit/fleet-github-shape.md
  - .agents/research/ci-audit/fleet-github-posture.md
  - .agents/research/ci-audit/github-exemplars.md
  - .agents/research/ci-audit/catalog-inventory.md
  - .agents/research/ci-topic-map.md (scout conflicts 13, 18; ID prefixes)
  - .agents/research/ci-frame.md
consolidator_checks: |
  Settled during consolidation (2026-12-11), read-only:
  - workflow-syntax.md and expressions.md and workflow-cancellation.md and troubleshooting-required-status-checks.md
    fetched raw from github/docs main (job timeout "automatically cancels"; always() for logs on cancel;
    "Use always() with needs for required checks").
  - gh api repos/rhysd/actionlint/releases: latest v1.7.12 (2026-03-30); issue #742 closed 2026-09-24, unreleased.
  - gh api repos/zizmorcore/zizmor/releases: latest v1.33.1 (2026-11-22).
  - gh api repos/<r>/rules/branches/main over the 38 non-archived ocx-sh and grimoire-rs repos:
    2 carry a required_status_checks rule (ocx-sh/website, grimoire-rs/e2e-marketplace).
  Wave 2 (2026-12-11), read-only:
  - gh api repos/<r>/actions/workflows/<file>/runs?event=schedule over 6 fleet workflows: schedule start lag
    measured (ocx-sh/ocx verify-deep.yml, cron "11 3 * * *" unchanged since 2026-11-16: 28 of 30 runs
    between 2026-11-10 and 2026-12-10 created 7 to 18 h late, and 2026-12-02 has no run; ocx-sh/conventions renovate.yml,
    cron "17 * * * 1-5": about 2 runs a day instead of 24).
  - gh api .../docker-publish.yml/runs?event=schedule: 22 schedule runs of a file that also declares
    workflow_call, so such a schedule fires standalone (settles gha-schedule S3's UNVERIFIED inference).
  - Fleet greps over 1,377 tracked workflow files in ocx-sh, grimoire-rs and ocx-contrib (schedule shape,
    payload reads, fromJSON, release and closed types); every new grep run on the wave-2 planted fixtures plus
    a planted wrong/right pair (scratchpad copy), red on wrong and quiet on right.
  - pull_request_target github.sha/github.ref conflict in gha-event-payloads settled from ci-gha-security.md
    Dated facts (changelog 2025-11-07: default branch, effective 2025-12-08).
---

# GitHub Actions run control (GHA-FLOW), consolidated

## Verdict

1. **One aggregate gate per workflow is the only required check, and it runs on `if: always()`.** Both dives recommended `!cancelled()` for the gate. This consolidation overrides that, for one reason. With `always()`, the gate still runs when the run is cancelled, sees `cancelled` in `needs`, and fails, so it fails closed. With `!cancelled()`, the gate is skipped on cancel, and the dive could not show whether a skipped gate reports Pending or Success (gha-run-gates §2, UNVERIFIED). GitHub's own required-check page says "Use `always()` with `needs` for required checks" ([troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)). The gate has no checkout, so the docs' warning about `always()` hangs does not apply to it.
2. **Everywhere else the default is `!cancelled()`.** `always()` is allowed only for the gate, for log or report uploads, and for cleanup. A job killed by its own `timeout-minutes` is *cancelled* ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idtimeout-minutes)), and the docs name "send logs even when a job is canceled" as the use for `always()` ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions#always)). So PY-TEST-08 and this rule agree.
3. **A required workflow is never filtered at the trigger.** Filter inside it: a skipped workflow stays Pending forever, while a job skipped by `if:` reports Success.
4. **Deploys never cancel in progress. PR checks do.** Every release, publish, deploy and self-hosted job must state `timeout-minutes`, and every other job should, because the 360-minute default is never a decision.
5. **Runner labels:** release, publish, deploy and toolchain-sensitive jobs pin an exact label. `-latest` is allowed only on toolchain-free jobs and on a scheduled canary. This settles CS-CI-02 against SH-CI-15.
6. **Expressions are stringly typed.** A rule must cover the silent cases that no linter catches: `'false'` is truthy, `outcome` and `conclusion` differ, a missing status function hides the condition, `3.10` becomes a float, and `*` does not cross `/`. Nine of the 23 traps planted in gha-expressions-yaml §10 were silent in both actionlint and zizmor.
7. **A stale linter never overrules the platform.** As of 2026-12, actionlint 1.7.12 is the latest release and rejects real keywords and labels. Never delete a documented keyword or label to make it pass. The lint gate itself belongs to `GHA-GATE` (ci-testing).
8. **Branch protection is part of the pipeline.** The settings rules (02, 03, 05) are verified with `gh api`, not grep. In the adopting fleet, 36 of 38 repositories have no required check at all, so their gate jobs gate nothing.
9. **A schedule is a best-effort request, and its failure is silent.** Every scheduled workflow carries a `failure()` job that files an issue (rule 32), because GitHub mails only the last cron editor. Anything whose silence is harmful also carries an independent heartbeat (rule 33), because a delayed, dropped or disabled run produces no failure at all. Measured on the fleet (as of 2026-12): a daily cron starts 7 to 18 hours late, and an hourly cron fires about twice a day. So no job with a deadline under a day relies on `schedule` (rule 29). The dive's six MUST candidates are mostly SHOULD here: only the failure signal is doc-backed and silent enough to be MUST.
10. **Payload reads depend on the event, and no linter checks them.** A field the event does not define evaluates to `''`, so a checkout falls back to the default branch and passes. Neither actionlint 1.7.12 nor zizmor 1.33.1 flagged any of the 14 planted wrong-event reads. Rule 35 ships the event-to-field table as its payload. The dive's `pull_request_target` conflict (default branch versus base branch) is settled for the default branch, effective 2025-12-08 (ci-gha-security Dated facts).
11. **The 2025-2026 keywords are github.com and GHEC only, and self-hosted runners need floors.** `queue`, the background family, `case()`, `cache-mode`, `$/` and anchors are documented for neither GHES 3.19 nor any later release up to 3.23. Rule 40 gates them. `fromJSON('')` throws on the runner, which settles the dive question that wave 1 left open (rule 41).

Documented gaps. These cannot be closed without a hosted run or a GitHub statement, so the rules are built to hold either way:
- The check state of a `!cancelled()` gate after a manual cancel is still unmeasured. Rule 01 uses `always()`, so the answer does not matter.
- `fromJSON('')` in service-side contexts (`strategy.matrix`, job `if:`) is NOT MEASURED. That is why rule 41 is SHOULD.
- `-latest` on a larger runner is the runner's name, and its image is picked per runner. [#15505](https://github.com/actions/runner-images/issues/15505) is still open, and two GitHub pages disagree on `macos-latest-large`. Rule 16 never infers the OS from that name.
- The docs never define "repository activity" for the 60-day disable. Whether `gh workflow enable` resets the counter is also unverified. That is why rule 34 is CONSIDER.
- The docs never list `paths` for `merge_group`, and actionlint rejects it. Its runtime behaviour is moot, because rule 04 forbids the filter.
- The claim that `workflow_run.pull_requests` is empty for fork PRs rests on a closed docs issue and the `check_suite` note. That is why rule 36 is SHOULD.

## The ruleset

All file searches run from the repository root. `WF` in a command stands for the literal pathspecs `'.github/workflows/*.yml' '.github/workflows/*.yaml'`. Write them out in full: `git ls-files -z '.github/workflows/*.yml' '.github/workflows/*.yaml'`.

### Gates and required checks

**GHA-FLOW-01 (MUST)**: Give every workflow that feeds branch protection one aggregate gate job. Its `needs:` lists every other job, it runs on `if: always()`, and its body fails unless every `needs.*.result` is `success` or `skipped`.
- Rationale: a status function alone leaves the gate green over a red job (act experiment, gha-run-gates §1). A gate with no `if:` is skipped on failure, and a skipped job counts as green. `always()` plus the result check fails closed on cancel.
- Canonical body:
  ```yaml
  gate:
    if: always()
    needs: [lint, test, build]        # every job; add a job, add it here
    runs-on: ubuntu-26.04
    permissions: {}
    timeout-minutes: 10
    steps:
      - env: { NEEDS: "${{ toJSON(needs) }}" }
        run: jq -e 'all(.[]; .result == "success" or .result == "skipped")' <<<"$NEEDS"
  ```
  As of 2026-12, actionlint 1.7.12 reports `label "ubuntu-26.04" is unknown`. A copy of this body needs `self-hosted-runner.labels: [ubuntu-26.04]` in `.github/actionlint.yaml` until actionlint releases the label (GHA-FLOW-27).
- Verification: `git ls-files -z WF | xargs -0 -r grep -L -E 'toJSON\(needs\)|needs\.\*\.result'` lists the workflows with no gate. Each one it lists must produce no required check. This accepts both the jq form and the `contains(needs.*.result, …)` form. For each gate, compare its `needs:` against the job keys in the file (reading heuristic). A gate job without an `if:` line is a violation.

**GHA-FLOW-02 (MUST)**: Require only gate checks. Never require a matrix leg, a job that `needs` others, or a job that is cancelled by design. Keep the gate's job name unique across the repository and constant. If you rename it, update the ruleset in the same change. A gate inside a reusable workflow is named `<caller job> / <callee job>`.
- Rationale: required checks match by name and ignore workflow, matrix and event ([troubleshooting rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/troubleshooting-rules)). A renamed gate waits forever. A required dependent job skips to green.
- Verification: `gh api repos/{o}/{r}/rules/branches/main --jq '.[]|select(.type=="required_status_checks").parameters.required_status_checks[].context'` prints gate names only. Then pipe the same `gh api` output into `while read -r c; do printf '%s %s\n' "$(git ls-files -z WF | xargs -0 -r cat | grep -c -E "^  ${c}:|^    name: *['\"]?${c}['\"]? *\$")" "$c"; done`. Every line must start with `1`: `0` means the check has no producer in this repository (or is a `<caller> / <callee>` name, which is read by hand), and `2` or more means the name is not unique.

**GHA-FLOW-03 (SHOULD)**: Bind every required check to the app that produces it (`integration_id` in rulesets, `checks[].app_id` in classic protection). Never use "any source" or `-1`. Keep every push-capable bot out of the bypass list.
- Rationale: in WFX Phantom (2026-11), attackers posted forged success statuses, and name-only matching accepted them ([Semgrep](https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/); [REST rules](https://docs.github.com/en/rest/repos/rules) for `integration_id`; [REST branch protection](https://docs.github.com/en/rest/branches/branch-protection) for `checks[].app_id`: "Pass -1 to explicitly allow any app to set the status").
- Verification: `gh api repos/{o}/{r}/rules/branches/main --jq '.[]|select(.type=="required_status_checks").parameters.required_status_checks[]|select(.integration_id==null)'` prints nothing. As of 2026-12, the GitHub Actions app id is 15368, observed on a live ruleset (see Dated facts).
- Severity: SHOULD, because this is a settings rule and not a file rule.

**GHA-FLOW-04 (MUST)**: A workflow that produces a required check has no `paths`, `paths-ignore` or `branches` filter on `pull_request` or `merge_group`. Filter inside the workflow instead: a `changes` job computes flags, jobs carry `if:` on those flags, and the gate accepts `skipped`. No bot writes `[skip ci]`-family keywords or a `skip-checks:` trailer onto a PR branch.
- Rationale: a workflow skipped by a filter or a skip keyword leaves its checks "Pending" and blocks merging. A job skipped by a conditional reports "Success" ([troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)). Path filters also stop matching beyond the 3,000-file diff cap ([git diff comparisons](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#git-diff-comparisons)). For `merge_group`, the docs list only `branches` and `branches-ignore`. `paths` is documented for `push`, `pull_request` and `pull_request_target` only (gha-keyword-availability §7).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E -A6 '^  (pull_request|merge_group):' | grep -E -- '[:-] +(paths|paths-ignore|branches|branches-ignore):'` lists filter candidates under the two events. No hit may sit in a file that contains a required gate. Read each hit: the 6-line window can reach into a following `push:` block, whose filters are allowed. `tags` filters do not apply to these events. Then run `git ls-files -z WF | xargs -0 -r grep -n -i -E '\[(skip ci|ci skip|no ci|skip actions|actions skip)\]|skip-checks'`. `actionlint` reports `"paths" filter is not available for merge_group event` as an `[events]` error (1.7.12, fixture f12).

**GHA-FLOW-05 (MUST)**: When a merge queue is on, every workflow that produces a required check lists `merge_group:`. Its jobs never read `github.event.pull_request.*` without a fallback.
- Rationale: without `merge_group`, the queue never receives the check and the merge fails ([merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)). The `merge_group` payload has no `pull_request`: `github.event.pull_request.number` reads empty there (gha-event-payloads t08). Rule 35 covers payload reads in general.
- Verification: if `gh api repos/{o}/{r}/rules/branches/main --jq '.[].type'` prints `merge_queue`, then `git ls-files -z WF | xargs -0 -r grep -L -E '^ +merge_group:'` lists no gate-bearing file. Read every `github\.event\.pull_request\.` hit in those files.

**GHA-FLOW-06 (MUST)**: Give every `if:` that must run after a failed or skipped dependency an explicit status function. Use `!cancelled()` on work jobs and steps. Use `always()` only on the GHA-FLOW-01 gate, on log or report uploads, and on cleanup. Put a one-line reason beside each `always()`. Never put `always()` on a checkout, setup, publish or deploy job.
- Rationale: an `if:` with no status function is ANDed with an implicit `success()`, so `if: needs.a.result == 'failure'` never runs ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)). `always()` also runs after a cancel, and the docs warn that it can hang until the timeout.
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E 'if:.*needs\.[A-Za-z0-9_-]+\.result'` lists candidates: each hit must contain a status function. `git ls-files -z WF | xargs -0 -r grep -n -E 'if: *(\$\{\{ *)?always\(\)'` lists the `always()` uses: each must be a gate, an upload or cleanup, and carry a reason.
- Supersedes: this rule absorbs PY-TEST-08's upload case.

**GHA-FLOW-07 (MUST)**: A bot that opens or pushes to a PR whose required gate must pass uses a GitHub App installation token (or a PAT), so that the `pull_request` event fires. A `GITHUB_TOKEN` push followed by `gh workflow run` (`workflow_dispatch`) only validates the commit: a dispatched run never satisfies a required check. Run an automated merge as `gh pr merge --match-head-commit <judged-sha>`, and only after a gate that ran on `pull_request` or `merge_group` passed.
- Rationale: events made with `GITHUB_TOKEN` start no workflow run, except `workflow_dispatch` and `repository_dispatch`. As of 2026-12, a `GITHUB_TOKEN`-made PR's `pull_request` runs are created but wait for approval by a user with write access ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows); [GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token)). Checks from a `workflow_dispatch` run "do not satisfy a required status check in a branch ruleset" ([troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)). Without this, a release PR waits forever for checks, and a bot merge deploys nothing.
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E 'gh pr create|create-pull-request|git push'` lists the sites: read which token each one uses. `git ls-files -z WF | xargs -0 -r grep -n -E 'gh workflow run'` lists dispatch sites: in a repository with a required gate, none may stand in for the PR's checks. `git ls-files -z WF | xargs -0 -r grep -n -E 'gh pr merge' | grep -v -e '--match-head-commit'` prints nothing.

### Concurrency

**GHA-FLOW-08 (SHOULD)**: Give a workflow that runs on `pull_request` a top-level `concurrency` group keyed by workflow and PR. Use `group: ${{ github.workflow }}-${{ github.head_ref || github.run_id }}` and `cancel-in-progress: true`. A file that serves both PRs and the default branch uses `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`.
- Rationale: `github.head_ref` exists only on `pull_request`. Without the fallback, every push run shares one group and the runs cancel each other. Group names are case-insensitive and repository-wide ([concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E 'head_ref' | grep -v -E 'head_ref *\|\|'` prints nothing. `git ls-files -z WF | xargs -0 -r grep -L -E '^concurrency:'`: read each listed file that has a `pull_request` trigger.

**GHA-FLOW-09 (MUST)**: Give every deploy, publish, release, pages or registry-push workflow or job a concurrency group with `cancel-in-progress: false`, or with `queue: max`. Never use `true`. Use one fixed group string per target, shared by every workflow that touches that target.
- Rationale: a cancelled half-finished publish leaves partial state behind. A separate group per workflow lets two writers race.
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E 'cancel-in-progress: *true'`: no hit may sit in a job that publishes or deploys (reading heuristic). Every workflow holding `id-token: write`, `packages: write` or `pages: write` matches `^ *concurrency:`.

**GHA-FLOW-10 (SHOULD)**: Use `queue: max` only when every queued run must execute in order, such as ordered migrations or per-commit deploys. Never combine it with `cancel-in-progress: true`. As of 2026-12, the default `queue: single` keeps one pending run, and each newer pending run replaces the older one. As of 2026-12, `queue` exists on github.com and GHEC only (since 2026-05-07). A workflow that must also run on GHES uses `cancel-in-progress: false` alone (GHA-FLOW-40).
- Rationale: "`cancel-in-progress: false` queues everything" is a common belief, and it is wrong: intermediate runs vanish. The combination `queue: max` plus `cancel-in-progress: true` is a validation error ([concurrency reusable](https://github.com/github/docs/blob/main/data/reusables/actions/actions-group-concurrency.md)). Only `single` and `max` exist.
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E -A2 'queue: *max'` shows no `cancel-in-progress: true` in the same block. `git ls-files -z WF | xargs -0 -r grep -n -E 'max-queued|queue: *(fifo|[0-9])'` prints nothing.

**GHA-FLOW-11 (MUST)**: Never give a reusable workflow and its caller the same concurrency group value. Leave the callee's `concurrency` unset, or give it a distinct literal prefix.
- Rationale: the callee sees the caller's name in `github.workflow`, so the shared group cancels the caller ([reusing workflow configurations](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/reusing-workflow-configurations.md)).
- Verification: `git ls-files -z WF | xargs -0 -r grep -l -E '^  workflow_call:' | tr '\n' '\0' | xargs -0 -r grep -n -E 'group:'`. Compare each hit with the group strings in the callers.

### Timeouts, matrix, runners

**GHA-FLOW-12 (MUST)**: Give every job that has `runs-on:` in a release, publish or deploy workflow, every job on a self-hosted runner, and every job that holds a write-scoped token or an `environment:` an explicit `timeout-minutes` of about twice the p95 of recent green runs. GHA-FLOW-28 extends this to all other jobs as SHOULD. Starting defaults:

| Job kind | Minutes |
|---|---|
| lint and gate | 10 |
| unit tests | 30 |
| multi-OS leg | 45 |
| deploy | 15 |

  A value over 60 carries a comment that names the measured p95. Jobs on `ubuntu-slim` stay at 15 or less. A job that only `uses:` a reusable workflow is exempt, because the callee sets the timeout.
- Rationale: as of 2026-12, the default is 360 minutes, the hosted cap ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax); [limits](https://docs.github.com/en/actions/reference/limits)). A hung publish holds its `cancel-in-progress: false` group (GHA-FLOW-09) and a self-hosted machine for six hours.
- Verification: for each `K` in `runs-on` and `timeout-minutes`, run `git ls-files -z WF | xargs -0 -r grep -l -E 'id-token: *write|packages: *write|pages: *write|contents: *write|deployments: *write|environment:|self-hosted' | tr '\n' '\0' | xargs -0 -r grep -H -c -E "^    K:"`. The two runs must give equal counts per file. This assumes 2-space indentation and needs `-H` so that one file still prints its name: read the file when the counts differ. Workflows named `release`, `publish` or `deploy` that the scope grep misses are read by hand.
- Supersedes: PY-TEST-07 and the numbers in CS-CI-03 point here.

**GHA-FLOW-28 (SHOULD)**: Give every other job that has `runs-on:` an explicit `timeout-minutes`, using the GHA-FLOW-12 table.
- Rationale: the same 360-minute default applies. This is SHOULD, not MUST, because 4 of 5 well-run exemplar projects set no timeout on CI jobs (gh-checkout 12 jobs vs 0 timeouts, gh-harden-runner 14 vs 0, gh-publish-immutable-action 6 vs 0, gh-setup-uv 55 vs 0; refute-checks, 2026-12-11), and a hung test job costs minutes, not partial state.
- Verification: `git ls-files -z WF | xargs -0 -r grep -H -c -E '^    runs-on:'` and `git ls-files -z WF | xargs -0 -r grep -H -c -E '^    timeout-minutes:'` give equal counts per file.

**GHA-FLOW-13 (SHOULD)**: Give steps that wait on a network, a server or a polling loop their own `timeout-minutes`.
- Rationale: one hung step otherwise consumes the whole job budget.
- Verification: reading heuristic on `curl`, `wait-for`, `until`/`sleep` loops and `docker compose up` steps.

**GHA-FLOW-14 (SHOULD)**: Set `strategy.fail-fast: false` on every test matrix. `fail-fast: true` needs a comment explaining why a single failure makes the other legs worthless.
- Rationale: the default is `true`, which cancels sibling legs and hides their verdicts ([workflow-syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)).
- Verification: `git ls-files -z WF | xargs -0 -r grep -l -E '^ +matrix:' | tr '\n' '\0' | xargs -0 -r grep -L -E 'fail-fast:'` prints nothing.

**GHA-FLOW-15 (MUST)**: Never read a matrix job's output as if it held one value. Give each leg a unique output name, or aggregate the legs in a downstream job through an artifact.
- Rationale: with a shared name, "the last matrix job that runs and sets the output will override the output value". An empty value is not set at all ([outputs reusable](https://github.com/github/docs/blob/main/data/reusables/actions/jobs/section-defining-outputs-for-jobs.md)).
- Verification: reading heuristic. `git ls-files -z WF | xargs -0 -r grep -n -E '^    (strategy|outputs):'`: any job with both keys is read.

**GHA-FLOW-16 (SHOULD)**: Pin an exact runner label on release, publish, deploy and signing jobs, and on every job whose toolchain matters (`ubuntu-26.04`, `windows-2025`, `macos-26` as of 2026-12). Allow `-latest` only on jobs that use no OS toolchain, and on one scheduled canary that runs the main test job on all three `-latest` labels. Bump a pin before its image's brownout dates. Never use a retired label. A larger runner's label is a name its owner chose. Never infer the OS from a `-latest` in that name: record the image in the runner settings, or use a pinned platform label.
- Rationale: as of 2026-12, `ubuntu-latest` moved from 24.04 to 26.04 between 2026-10-19 and 2026-11-19, and the default Java changed from 17 to 25 ([changelog](https://blog.github.com/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/), [#14748](https://github.com/actions/runner-images/issues/14748)). The image README advises pinning, and a flip on a random day breaks a release ([runner-images](https://github.com/actions/runner-images)). Larger runners did not follow that move: [#15505](https://github.com/actions/runner-images/issues/15505) is open as of 2026-12-11. Their image is picked per runner ([manage larger runners](https://raw.githubusercontent.com/github/docs/main/content/actions/how-tos/manage-runners/larger-runners/manage-larger-runners.md)), and the GHEC larger-runner page and the image README disagree on what `macos-latest-large` means (gha-keyword-availability §4).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E '(ubuntu|windows|macos)-latest'`: each hit must be the canary or a toolchain-free job. The pattern has no `runs-on:` prefix, so it also catches `runs-on: [ubuntu-latest]` and matrix values such as `os: [ubuntu-latest]`. `git ls-files -z WF | xargs -0 -r grep -n -E 'macos-14|ubuntu-20\.04'` prints nothing. `ubuntu-22.04` and `macos-15` hits carry a dated retirement comment.
- Supersedes: CS-CI-02 and SH-CI-15's label policy point here.

**GHA-FLOW-17 (SHOULD)**: Never declare `background` or `parallel` steps inside a composite action. Read a background step's outputs only after a `wait` or `wait-all` that includes it. Never put `if:` on `wait`, `wait-all` or `cancel`.
- Rationale: as of 2026-12, workflow-syntax documents these restrictions: "You cannot use `background` on steps inside a composite action", "You cannot use `parallel` inside a composite action", and a `wait`, `wait-all` or `cancel` step "always runs and does not support the `if` conditional" ([workflow-syntax](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/workflow-syntax.md)). `wait`, `wait-all` and `cancel` inside a composite are not documented as banned; with no background step to target they are pointless. These keywords are new in 2026, so models do not know them. As of 2026-12, the family is on github.com and GHEC only (changelog 2026-06-25). A self-hosted runner needs v2.335.0, which added the engine, and v2.336.0 is the advised floor because it fixed "Canceled background steps should not impact job result" ([runner releases](https://github.com/actions/runner/releases); GHA-FLOW-40).
- Verification: `git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E '^( +- +| {6,})(background|parallel):'` prints nothing in composite actions. The pattern matches step keys only, so an input named `wait` or `parallel` at 2-space indentation does not hit.

### Expressions

**GHA-FLOW-18 (MUST)**: Never use a string-valued reference as a bare condition. This covers step and job outputs, `env.*`, `github.event.inputs.*` and composite-action inputs. Compare them with `== 'true'` or parse them with `fromJSON()`. One exception: an output whose producer documents it as either empty or `'true'` (for example release-please's `release_created`) may be tested bare. Test a typed `inputs.<bool>` as a boolean (`!inputs.x`, `inputs.x == true`), and never compare it with `'true'` or `'false'`. Never write `github.event.inputs.x == false`.
- Rationale: `'false'` is truthy. When types differ, both sides are coerced to numbers, and `'false'` becomes NaN, so the comparison is constantly false ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions); [inputs note](https://github.com/github/docs/blob/main/data/reusables/actions/inputs-vs-github-event-inputs.md)). Neither linter catches it (t03, t18). In act v0.2.99, `github.event.inputs.flag` set to `"false"` evaluated truthy while `inputs.flag` evaluated falsy (gha-event-payloads t06c).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E 'if: *(\$\{\{ *)?(needs|steps)\.[A-Za-z0-9_-]+\.outputs\.[A-Za-z0-9_-]+ *(\}\})? *$'` and `git ls-files -z WF | xargs -0 -r grep -n -E "github\.event\.inputs\.[A-Za-z0-9_-]+ *(==|!=) *(true|false)|inputs\.[A-Za-z0-9_-]+ *(==|!=) *'(true|false)'"` print nothing. A hit on the first pattern is allowed only when its producer documents an empty-or-`'true'` output. The second pattern gives false positives in composite actions, where `== 'true'` is correct.

**GHA-FLOW-19 (MUST)**: Write every `if:` as a bare expression or as one `${{ … }}` with nothing around it. Never put `${{ }}` inside an `if: |` block scalar (use `|-`). Wrap any condition that starts with `!` in `${{ }}`.
- Rationale: text around `${{ }}`, including a block scalar's trailing newline, turns the condition into a string that is always true. A bare `!` is a YAML tag ([actionlint if-cond](https://github.com/rhysd/actionlint/blob/main/docs/checks.md#if-cond-constant); [zizmor unsound-condition](https://docs.zizmor.sh/audits/#unsound-condition)).
- Verification: `actionlint` reports no `if-cond` or `syntax-check` finding. `git ls-files -z WF | xargs -0 -r grep -n -E 'if: *!|if: *\$\{\{.*\}\} *(&&|\|\|)'` prints nothing.

**GHA-FLOW-20 (MUST)**: Test `steps.<id>.outcome` to learn whether a `continue-on-error` step failed. `conclusion` reports the status after `continue-on-error` was applied.
- Rationale: on a failed `continue-on-error` step, `conclusion` is `success`, so a `conclusion == 'failure'` test never fires ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)). No linter catches it (t10).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E "steps\.[A-Za-z0-9_-]+\.conclusion *== *'failure'"`: each hit's step must lack `continue-on-error`.

**GHA-FLOW-21 (MUST)**: Test membership against an array: `contains(fromJSON('["a","b"]'), x)`, never `contains('a,b', x)`. Never write `cond && <falsy> || other`, where the falsy value is `''`, `0`, `false` or `null`. Use `case(cond, a, b)` instead (github.com and GHEC as of 2026-12; a self-hosted runner needs v2.331.0 for step-level expressions), or make the true arm non-falsy.
- Rationale: a string `contains` is a substring test, so a security gate can be bypassed. A falsy true arm silently falls through to `other` ([zizmor unsound-contains, unsound-ternary](https://docs.zizmor.sh/audits/); [case() changelog](https://blog.github.com/changelog/2026-01-29-github-actions-smarter-editing-clearer-debugging-and-a-new-case-function/)). `case()` takes at least three arguments: a predicate, a value and a default (`AddFunction<Case>("case", 3, Byte.MaxValue)` in runner `ExpressionConstants.cs:12`, v2.331.0; gha-keyword-availability §2).
- Verification: `zizmor` reports no `unsound-contains` or `unsound-ternary`. Fallback: `git ls-files -z WF | xargs -0 -r grep -n -E "contains\('|&& *('' *|0 *|false *|null *)\|\|"`.

**GHA-FLOW-22 (MUST)**: Keep every workflow clean of actionlint `expression` and `syntax-check` findings for context availability. Never reference `secrets` in `if:`: compute `HAS_X: ${{ secrets.X != '' }}` in job `env:` and test `env.HAS_X == 'true'`. Job-level `if:` sees only `github`, `needs`, `vars` and `inputs`. `hashFiles` works only in step keys. A `uses:` call job takes no `runs-on` and no `timeout-minutes`. Step outputs are read as `steps.<id>.outputs` (plural).
- Rationale: these are parse errors, or empty values that fail late. The plural typo `output` expands to an empty string inside `path:`, and files are silently not uploaded ([contexts availability](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)).
- Verification: `actionlint` prints no `[expression]` finding. `git ls-files -z WF | xargs -0 -r grep -n -E 'steps\.[A-Za-z0-9_-]+\.output[^s]'` prints nothing.

**GHA-FLOW-41 (SHOULD)**: Never pass a value that can be empty to `fromJSON()`. Give the producer a non-empty default (`'[]'`, `'{}'`), write `fromJSON(x || '<default>')`, or skip the consuming job with an `if:` on a companion flag that is set only when the value is non-empty.
- Rationale: as of 2026-12, runner v2.339.0 parses with no empty-string guard (`FromJson.cs:16-22`; `StrictJsonParsing` defaults to false). An empty or whitespace string throws `JsonReaderException: Error reading JToken from JsonReader`, and a condition that throws fails the step (`StepsRunnerL0.cs:398-399`; reproduced with Newtonsoft.Json 13.0.3, gha-keyword-availability §6). `''` is falsy, so `x || '[]'` substitutes the default. This settles the wave-1 question for the runner side. Service-side contexts (`strategy.matrix`, job `if:`) are NOT MEASURED, so the rule is SHOULD. GHA-FLOW-18 recommends `fromJSON()` for parsing, and this rule covers the empty case of that advice.
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -i -E "fromJSON\((needs|steps|env|inputs|github|vars)[^|]*\)" | grep -v -F '||'` lists unguarded calls. Read each call's producer, or the companion `if:` on its job. `actionlint` catches only the literal `fromJSON('')` (`[expression]`).

### YAML and filters

**GHA-FLOW-23 (MUST)**: Single-quote every `paths`, `branches` and `tags` pattern. Use `**` wherever depth is intended (`'release/**'`, `'**/*.md'`). Never combine `branches` with `branches-ignore`, or `paths` with `paths-ignore`, on one event: use `!` negation instead.
- Rationale: an unquoted leading `*`, `!` or `[` is a parse error that disables the whole workflow. `*` does not match `/`, so `'release/*'` silently misses `release/1.2/hotfix` ([filter cheat sheet](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#filter-pattern-cheat-sheet)).
- Verification: `actionlint` reports no `syntax-check` or `events` finding. `git ls-files -z WF | xargs -0 -r grep -n -E "^ *- +[*!\[]"` lists candidates: read each hit, because a `- *alias` item (allowed by GHA-FLOW-25) and a flow-list item also match. For depth, read every single-`*` pattern.

**GHA-FLOW-24 (MUST)**: Quote version-like scalars (`'3.10'`, `'22.10'`, `'1.20'`). Write scripts with `run: |`, never `run: >`. Quote or block any plain scalar that contains `: ` or ` #`.
- Rationale: YAML reads `3.10` as the float 3.1, and the matrix silently tests the wrong version. `>` folds lines into one command. `: ` breaks the parse. Only the last of these is caught by a linter (t12, t13, t20).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E -- "(-version: *|^ *- +)[0-9]+\.[0-9]*0 *(#.*)?$|[[ ,][0-9]+\.[0-9]*0 *[],]|run: *>-?$"` prints nothing. It matches an unquoted two-part version ending in `0` as a `*-version:` value, a block-list item or a flow-list item under any key, and stays quiet on three-part versions such as `1.21.0` and `20.10.0`, which YAML keeps as strings. `actionlint` reports no "could not parse as YAML".

**GHA-FLOW-25 (SHOULD)**: Use YAML anchors and aliases in hand-written workflows only (supported since 2025-09-18; as of 2026-12 documented for github.com and GHEC only). Never use merge keys `<<:` and never leave an anchor unused. A generator emits fully expanded YAML.
- Rationale: GitHub rejects `<<:` ([anchors changelog](https://blog.github.com/changelog/2025-09-18-actions-yaml-anchors-and-non-public-workflow-templates/); staff statements in [discussion 185877](https://github.com/orgs/community/discussions/185877)). grep-based checks and many tools do not resolve aliases. The anchors section of the docs sits inside `{% ifversion fpt or ghec %}`, and zizmor 1.33.1 warns that its anchor support is experimental (gha-keyword-availability §1, §5).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E '<<:'` prints nothing. `actionlint` reports no anchor `syntax-check` finding.

**GHA-FLOW-26 (CONSIDER)**: Parse workflow files in your own tooling with a YAML 1.2 loader (Go `yaml.v3`, `yq` v4, `ruamel.yaml`). Configure yamllint with `truthy: {check-keys: false}` rather than rewriting `on:` to `"on":`.
- Rationale: PyYAML, a 1.1 loader, reads `on` as `True` and `3.10` as 3.1 (measured, gha-expressions-yaml §7).
- Verification: `git ls-files -z '*.py' | xargs -0 -r grep -l -E 'yaml\.(safe_)?load'` lists files to read. Read each one that loads a workflow.

**GHA-FLOW-27 (MUST)**: Never delete, rename or downgrade a documented keyword, label or function to silence a stale linter. Add new runner labels under `self-hosted-runner.labels` in `.github/actionlint.yaml`. Record any other keyword rejection as a dated `ignore:` pattern. As of 2026-12, the affected names are exactly these: the labels `ubuntu-26.04` and `ubuntu-26.04-arm`; `concurrency.queue`; the step keys `background`, `parallel`, `wait`, `wait-all` and `cancel`; `cache-mode` at workflow and job level; and `$/` in step and reusable-workflow `uses:`. `case()` and anchors need no exception. Scope the background-family ignores to `.github/workflows/**`, because inside a composite `action.yml` `background` and `parallel` are real errors (GHA-FLOW-17).
- Rationale: actionlint 1.7.12 (2026-03-30) is still the latest release. The `ubuntu-26.04` label fix (#742) has been closed since 2026-09-24 but is unreleased. In exemplar repositories, 85 % of actionlint findings come from tool staleness ([ghx] §8). On one fixture per keyword, the scoped shim turned every keyword fixture clean. It still reported the three real defects: a `<<:` merge key, `paths` on `merge_group`, and `fromJSON('')` (gha-keyword-availability §5). The message `step must run script with "run" section or run action with "uses" section` is generic. Ignore it only in files that use the background family.
- Verification: diff review for removed keys. `git ls-files -z '.github/actionlint.yaml' '.github/actionlint.yml' | xargs -0 -r grep -n -E 'labels:|ignore:'` shows the documented exceptions.
- Ownership: the gate's versions and ordering live in `GHA-GATE`.

### Scheduled workflows

`S` in a command stands for the scheduled files: `git ls-files -z WF | xargs -0 -r grep -l -E '^[[:space:]]*schedule:' | tr '\n' '\0'`.

**GHA-FLOW-29 (SHOULD)**: Treat `schedule` as a best-effort request. Give every cron a fixed minute other than `0`, and prefer one that is not `15`, `30` or `45`. Never use a `*/N` minute step. A job that must run within hours of an event gets an event trigger (`workflow_dispatch` from the event, `push`, or an external scheduler), and the schedule is only its backstop.
- Rationale: "High load times include the start of every hour", runs "can be delayed", and "some queued jobs may be dropped" with no run and no error ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)). Every `*/N` step fires at minute 0. Measured on the fleet as of 2026-12, the delay is hours, not minutes. `ocx-sh/ocx` `verify-deep.yml` (`11 3 * * *`) was created 7 to 18 hours late on 28 of 30 runs (2026-11-10 to 2026-12-10), and 2026-12-02 has no run. An hourly weekday cron fired about twice a day. A `*/15` cron fired 8 times in 11.2 hours, with gaps of 61 to 222 minutes (`ocx-sh/index/.github/workflows/render-deploy.yml:20-28`). That repository moved its deploy to an event trigger and kept the schedule as backstop (`:13-17`). Avoiding `15`, `30` and `45` rests on human clustering and is argued, not documented. As of 2026-12, `timezone:` takes an IANA name (since 2026-03-19, [changelog](https://blog.github.com/changelog/2026-03-19-github-actions-late-march-2026-updates/)); the default is still UTC.
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E "cron:[[:space:]]*['\"]?(0|00|15|30|45|\*)[[:space:],/-]"` lists minute `0`, the quarter hours, every-minute and step forms. Minute `0` and `*/N` hits are violations. A `15`, `30` or `45` hit needs a comment. `actionlint` reports an invalid cron, an interval under 5 minutes, `@daily` descriptors and a non-IANA `timezone` (gha-schedule §7). Deadlines: reading heuristic.

**GHA-FLOW-30 (SHOULD)**: Give every workflow that has `schedule:` a `workflow_dispatch:` trigger as well.
- Rationale: dispatch is the only way to run a schedule on demand, for a test or after a fix, without waiting for the next tick. Agents add `schedule:` alone.
- Verification: `S | xargs -0 -r grep -L -E '^[[:space:]]*workflow_dispatch:'` prints nothing (fixture w4 red, r1 quiet).

**GHA-FLOW-31 (SHOULD)**: Keep `schedule:` out of a file that declares `workflow_call:`. Put the schedule in a thin caller. If one file must serve both, every `inputs.*` read handles the empty value a scheduled run gets, and the file says so in a comment.
- Rationale: as of 2026-12, such a schedule fires on its own. `ocx-sh/ocx/.github/workflows/docker-publish.yml` has 22 runs with event `schedule` (gh api, 2026-12-11). In those runs `inputs.*` is unset, including an input the callers must pass (`required: true`). The docs are silent on this case ([reuse workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)).
- Verification: `S | xargs -0 -r grep -l -E '^[[:space:]]*workflow_call:'` lists the dual-use files (fixture w10 red). Read every `inputs.` use in each listed file for an empty-value branch.

**GHA-FLOW-32 (MUST)**: Give every scheduled workflow an alert job that runs on `if: failure() && github.event_name == 'schedule'`, `needs:` every other job, and opens or comments on one issue that names the run URL, or posts to a channel the team monitors. Never address that alert to `github.actor`.
- Rationale: "Notifications for scheduled workflows are sent to the user who last modified the cron syntax in the workflow file" ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)). That person may have left: removing a user from the org does not stop the schedule (gha-schedule §4). Without the alert, a red scheduled run reaches no one. Neither actionlint nor zizmor has a schedule audit (gha-schedule §7).
- Verification: `S | xargs -0 -r grep -L -E 'failure\(\)'` prints nothing (fixtures w1 to w10 red, r1 quiet). Read each `failure()` job: it needs every scheduled job, holds `issues: write` or a webhook secret, and does not use `github.actor` as its recipient.

**GHA-FLOW-33 (SHOULD)**: Give any scheduled job whose silence is harmful a heartbeat. The job writes a freshness marker (a release, tag, published artifact, cache entry or external dead-man's-switch ping). A separate check fails when the marker is older than both two periods and the worst start lag of the last 30 scheduled runs. That check runs in a different workflow on a non-schedule trigger, or in an external monitor.
- Rationale: a delayed, dropped or disabled run produces no run and therefore no failure, so GHA-FLOW-32 cannot fire. A schedule cannot watch itself, because if it is disabled, so is its watcher. The measured lags in GHA-FLOW-29 (up to 18 hours on a daily cron) make a two-period threshold on a short cron raise false alarms.
- Verification: reading heuristic. Find the marker producer and the checker, and confirm the checker's trigger. Size the threshold from `gh api 'repos/{o}/{r}/actions/workflows/<file>/runs?event=schedule&per_page=30' --jq '.workflow_runs[].created_at'`.

**GHA-FLOW-34 (CONSIDER)**: In a public repository expected to sit idle for more than 60 days, add a monthly keepalive that runs `gh workflow enable` for each scheduled workflow. Never commit only to reset the timer, and add no keepalive to an active repository.
- Rationale: "In a public repository, scheduled workflows are automatically disabled when no repository activity has occurred in 60 days" ([disable and enable](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows)). The docs do not define activity. Whether the enable call resets the counter, and whether `GITHUB_TOKEN` may make it, are UNVERIFIED. GitHub's terms neither allow nor forbid keepalives, and a dummy-commit loop risks the "disproportionate burden" clause (gha-schedule §3).
- Verification: `gh api repos/{o}/{r}/actions/workflows --jq '.workflows[]|select(.state=="disabled_inactivity")|.path'` prints nothing.

### Event payloads

**GHA-FLOW-35 (MUST)**: Read the commit, branch and pull request from the field that the triggering event defines (table below). On any path a non-PR event can reach, never read `github.event.pull_request.*`, `github.head_ref` or `github.base_ref` without a `github.event_name` guard or a `||` fallback. Under `issue_comment`, `workflow_run`, `schedule`, `repository_dispatch`, `check_suite` and `pull_request_target`, never treat `github.sha` or `github.ref` as the PR head or as the triggering run's commit.

| Event | Commit to build or report on | Branch or tag name | `github.sha` and `github.ref` are |
|---|---|---|---|
| `pull_request` | head: `github.event.pull_request.head.sha`; the merge commit is `github.sha` | `github.head_ref` | the merge commit, `refs/pull/<n>/merge` |
| `pull_request_review` | as `pull_request` | `github.event.pull_request.head.ref` (`head_ref` is empty) | as `pull_request` |
| `pull_request_target` | `github.event.pull_request.head.sha` (untrusted: GHA-SEC-05, -06) | `github.head_ref` | the default branch (since 2025-12-08) |
| `issue_comment` | not in the payload: test `github.event.issue.pull_request`, resolve `gh api repos/$R/pulls/$N --jq .head.sha` once, and pin that SHA (authorise first: GHA-SEC-08) | `.head.ref` from the same call | the default branch |
| `workflow_run` | `github.event.workflow_run.head_sha` | `github.event.workflow_run.head_branch` | the default branch |
| `push` | `github.sha` | `github.ref_name` | the pushed tip; on a branch delete, the default branch |
| `merge_group` | `github.sha` (no `pull_request` object) | `github.ref` | the merge group SHA and ref |
| `release` | `github.sha` | `github.event.release.tag_name` | the tagged commit, `refs/tags/<tag>` |
| `workflow_dispatch` | `github.sha` | `github.ref_name` | the dispatched ref |
| `schedule`, `repository_dispatch`, `check_suite`, `delete` | none | none | the default branch |

- Rationale: a field the event does not define evaluates to `''`. `ref: ''` on a checkout falls back to the default branch, so the job tests the wrong commit and passes. The SHA and ref columns quote the events reference ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)). `head_ref` "is only available when the event … is either `pull_request` or `pull_request_target`" ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)). act v0.2.99 printed empty values for `pull_request.head.sha` under `issue_comment`, `pull_request.number` under `merge_group` and `head_ref` under `push`. actionlint 1.7.12 and zizmor 1.33.1 flagged none of the 14 planted reads (gha-event-payloads §2). The dive found a conflict for `pull_request_target`: the events doc says default branch, while a reusable says base branch. It is settled for the default branch by the [2025-11-07 changelog](https://blog.github.com/changelog/2025-11-07-actions-pull_request_target-and-environment-branch-protections-changes/) (ci-gha-security Dated facts). Hosted values for `github.sha` and `github.ref` were not measured. The rule holds either way, because neither value is the PR head.
- Verification: two candidate lists, read against each file's `on:`. A hit is allowed under an `event_name` guard, behind a `||` fallback, or when the default-branch value is what the job means.
  - `git ls-files -z WF | xargs -0 -r grep -l -E '^ *(issue_comment|workflow_run|merge_group|schedule|repository_dispatch|push|workflow_dispatch|release):|^on:.*(issue_comment|workflow_run|merge_group|schedule|repository_dispatch|push|workflow_dispatch|release)' | tr '\n' '\0' | xargs -0 -r grep -n -E 'github\.event\.pull_request\.|github\.(head|base)_ref'`
  - `git ls-files -z WF | xargs -0 -r grep -l -E '^ *(issue_comment|workflow_run|schedule|repository_dispatch|check_suite|pull_request_target):|^on:.*(issue_comment|workflow_run|schedule|repository_dispatch|check_suite|pull_request_target)' | tr '\n' '\0' | xargs -0 -r grep -n -E 'github\.(sha|ref)([^_a-z]|$)|GITHUB_(SHA|REF)([^_A-Z]|$)'`
  - Fixtures t01, t02a, t08 and t09 hit the first list. A planted `git checkout ${{ github.sha }}` under `issue_comment` hits the second.

**GHA-FLOW-36 (SHOULD)**: In a `workflow_run` consumer, never rely on `github.event.workflow_run.pull_requests[0]` alone. Fall back to a lookup by `head_sha` and `head_repository` when the array is empty.
- Rationale: the array is empty for runs from fork PRs ([github/docs#22501](https://github.com/github/docs/issues/22501), closed 2023-10-31; the `check_suite` payload documents the same). The `workflow_run` webhook page does not say so, which is why this rule is SHOULD. An in-repo test passes, and the first fork PR gets no comment or label.
- Verification: `git ls-files -z WF | xargs -0 -r grep -n 'workflow_run\.pull_requests'` lists the reads (fixture t03). Each hit needs an empty-value fallback in the same job.

**GHA-FLOW-37 (SHOULD)**: Before reading `github.event.before`, guard on `!github.event.created`. Before reading `github.event.head_commit.*`, guard on `!github.event.deleted`.
- Rationale: `head_commit` is documented as "object or null", and `created` and `deleted` are required booleans ([webhooks](https://docs.github.com/en/webhooks/webhook-events-and-payloads)). On a new branch, `before` is the all-zero SHA, so `git diff "$BEFORE"..HEAD` fails with an unknown revision. That value is common knowledge, and the dive's payload was hand-built, so it is not independently measured. On a delete, `github.sha` reverts to the default branch ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)).
- Verification: `git ls-files -z WF | xargs -0 -r grep -l -E 'event\.before' | tr '\n' '\0' | xargs -0 -r grep -L -E 'event\.created'` and `git ls-files -z WF | xargs -0 -r grep -l -E 'event\.head_commit' | tr '\n' '\0' | xargs -0 -r grep -L -E 'event\.deleted'` print nothing (fixtures t04a and t04b red).

**GHA-FLOW-38 (MUST)**: Give every job or step that deploys, tags, publishes or announces on `pull_request` or `pull_request_target` type `closed` the condition `github.event.pull_request.merged == true`.
- Rationale: `closed` also fires for a PR closed without merging. The docs prescribe "the `closed` event type along with a conditional that checks the `merged` value", and "If merged is false … the pull request was closed with unmerged commits" ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows); [webhooks](https://docs.github.com/en/webhooks/webhook-events-and-payloads)).
- Verification: `git ls-files -z WF | xargs -0 -r grep -l -E 'types:.*[[ ,]closed|^ *- *closed *$' | tr '\n' '\0' | xargs -0 -r grep -L -E 'pull_request\.merged'` prints nothing. An `issues: closed` file is a false positive: read it. A planted `types: [closed]` file without a guard goes red, and the right twin, which uses a block list, stays quiet.

**GHA-FLOW-39 (SHOULD)**: Trigger a release-publishing workflow on `release: types: [published]`, and branch on `github.event.release.prerelease`. Any other type, and a bare `on: release`, needs a comment that gives the reason.
- Rationale: "The `prereleased` type will not trigger for pre-releases published from draft releases, but the `published` type will trigger". `created` fires on a draft save and skips releases that were saved as drafts first ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows); [webhooks](https://docs.github.com/en/webhooks/webhook-events-and-payloads)). A bare `on: release` runs on every activity type, so the workflow publishes more than once.
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E -A3 '^  release:' | grep -E 'created|prereleased|released'` lists the non-`published` types: each needs a comment (a planted `types: [created]` goes red). `git ls-files -z WF | xargs -0 -r grep -n -E '^on:[^#]*release'` lists the bare form: read each hit.

### Keyword availability

**GHA-FLOW-40 (SHOULD)**: Never use `concurrency.queue`, the background-step family, `case()`, `cache-mode`, `$/` or YAML anchors in a workflow or action that must run on GHES. On self-hosted runners, use them only at or above the runner floor in the Dated facts. State the floor in a comment beside the first use.
- Rationale: as of 2026-12, every one of them is documented for github.com and GHEC only. `queue` and the background family sit behind the docs flag `actions-nga` (`fpt`, `ghec`). `cache-mode`'s flag file says "dotcom-only". `case()` and anchors sit inside `ifversion fpt or ghec`. The docs say "The `$/` syntax is not available in GitHub Enterprise Server". The rendered GHES 3.19, 3.22 and 3.23 docs and 64 release-note files for 3.19 to 3.23 name none of them (gha-keyword-availability §1, §3). The flag is a docs flag, not a product switch, so this rule is SHOULD. Agents copy the syntax into GHES repositories because it looks plain. Owner rules: `$/` is GHA-UNIT-09 and `cache-mode` is GHA-CACHE-01/02. This rule adds only the deployment gate.
- Verification: in a GHES-targeted repository, `git ls-files -z WF '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E '^ *(- +)?(queue|cache-mode|background|parallel|wait|wait-all|cancel):|case\(|uses: *\$/|[:-] +&[A-Za-z0-9_-]+ *$'` prints nothing. Read each hit, because an input named `wait` also matches (fixtures f01 to f10 hit; f14, the control, stays quiet). On self-hosted runners, compare the runner version with the floors (reading heuristic).

### Dated facts

| Fact | Value | URL | Source date |
|---|---|---|---|
| Job `timeout-minutes` default | 360 min; at timeout GitHub "automatically cancels" the job | https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | docs main, read 2026-12-11 |
| Hosted job and run caps | job 6 h; run 35 d; matrix 256 jobs; macOS concurrency 5 (Free/Pro/Team), 50 (Enterprise) | https://docs.github.com/en/actions/reference/limits | 2026-12 |
| `GITHUB_TOKEN` lifetime | ends with the job, at most 24 h | https://github.com/github/docs/blob/main/data/reusables/actions/github-token-expiration.md | 2026-12 |
| `ubuntu-slim` | container, 1 vCPU, 5 GB, jobs capped at 15 min, no Docker-in-Docker | https://docs.github.com/en/actions/reference/runners/github-hosted-runners | 2026-12 |
| `concurrency.queue` | `single` (default, 1 pending) or `max` (100 pending, FIFO); `max` with `cancel-in-progress: true` is a validation error; on github.com since 2026-05-07; github.com and GHEC only (docs flag `actions-nga`); evaluated by the service, so there is no runner floor | https://github.blog/changelog/2026-05-07-github-actions-concurrency-groups-now-allow-larger-queues | 2026-05-07 / docs main 2026-12 |
| `ubuntu-latest` | Ubuntu 26.04; rollout 2026-10-19 to 2026-11-19; README moved 2026-11-24 (PR 15381); larger runners still on 24.04 (#15505, open) | https://blog.github.com/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/ | 2026-09-17 / 2026-12-10 |
| `windows-latest` | Windows Server 2025 with VS 2026 (rollout 2026-06-08 to 06-15) | https://blog.github.com/changelog/2026-05-14-github-actions-upcoming-image-migrations/ | 2026-05-14 |
| `macos-latest` | macOS 26 arm64 (migration from 2026-06-15) | same | 2026-05-14 |
| `macos-14` | retired 2026-11-02 | https://github.com/actions/runner-images/issues/13518 | 2026-11 |
| `ubuntu-22.04` | retires 2027-04-17; brownouts 2027-03-23, 03-30, 04-06, 04-13 | https://github.com/actions/runner-images/issues/14254 | 2026-09-17 |
| `macos-15` | retires 2027-11-29; brownouts 2027-11-01 to 11-24 | https://github.com/actions/runner-images/issues/15456 | 2026-12 |
| Background steps | `background`/`wait`/`wait-all`/`cancel`/`parallel`; max 10 concurrent per job; not declarable inside a composite; on github.com since 2026-06-25; github.com and GHEC only; runner floor v2.335.0 (engine), v2.336.0 advised (cancel fix) | https://github.blog/changelog/2026-06-25-actions-steps-can-now-be-run-in-parallel | 2026-06-25 / runner v2.335.0 2026-06-08 |
| `case()` expression function | added 2026-01-29; docs gate it to github.com and GHEC; runner v2.331.0 (2026-01-09) for step-level expressions; at least 3 arguments | https://blog.github.com/changelog/2026-01-29-github-actions-smarter-editing-clearer-debugging-and-a-new-case-function/ | 2026-01-29 |
| YAML anchors | supported since 2025-09-18; merge keys `<<:` unsupported; docs gate to github.com and GHEC; resolved at parse time, no runner floor | https://blog.github.com/changelog/2025-09-18-actions-yaml-anchors-and-non-public-workflow-templates/ | 2025-09-18 |
| Path-filter diff caps | push with over 1,000 commits, or a diff timeout: always runs; matches beyond the first 3,000 files: does not run (300 on GHES) | https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#git-diff-comparisons | 2026-12 |
| `GITHUB_TOKEN`-made PR | `pull_request` runs (`opened`, `synchronize`, `reopened`) are created but need approval by a write-access user; other token events start no run except `workflow_dispatch`, `repository_dispatch`; `workflow_dispatch` checks never satisfy a required check | https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | docs main, read 2026-12-11 |
| GitHub Actions app id for `integration_id` | 15368 (observed on `ocx-sh/website` ruleset `basic-gate`; not stated in docs) | https://docs.github.com/en/rest/repos/rules | observed 2026-12-11 |
| actionlint | latest v1.7.12 (2026-03-30); #742 (ubuntu-26.04 labels) closed 2026-09-24, unreleased; rejects `queue`, `background`, `parallel`, `wait`, `wait-all`, `cancel`, `cache-mode`, `$/` (step and reusable `uses:`), `ubuntu-26.04`, `ubuntu-26.04-arm`; accepts `case()`, anchors and `timezone`; flags `paths` on `merge_group` (`[events]`) and literal `fromJSON('')`; no payload-read or schedule-policy check | https://github.com/rhysd/actionlint/releases | 2026-12-11 |
| zizmor | latest v1.33.1 (2026-11-22); `concurrency-limits` pedantic-only; flags a missing `concurrency` block or a block without `cancel-in-progress` (workflow and job level); ignores an explicit `cancel-in-progress: false` and reusable-only workflows; WARN "experimental" on `parallel` steps and anchors; no schedule audit; no wrong-event payload audit (only `dangerous-triggers`) | https://docs.zizmor.sh/audits/ | 2026-11-22 |
| WFX Phantom | forged required-check statuses via stolen tokens, 2026-11-10 to 11-12 | https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/ | 2026-11 |
| `cache-mode` | `read`/`write`/`write-only`/`none`; on github.com, all plans, since 2026-09-10; "dotcom-only" (not GHES); runner v2.336.0 exposes `ACTIONS_CACHE_MODE`; owned by GHA-CACHE | https://github.blog/changelog/2026-09-10-control-github-actions-cache-access-with-cache-mode | 2026-09-10 |
| `$/` self-repository `uses:` | since 2026-07-30; runner v2.336.0 in workflow steps, v2.338.0 in composite `action.yml` (inferred from PR titles); "not available in GitHub Enterprise Server"; owned by GHA-UNIT-09 | https://github.blog/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax | 2026-07-30 |
| GHES releases | supported 3.19 to 3.23; 3.23 GA 2026-12-10 with minimum runner 2.337.0; none documents the keywords above; 3.24 RC planned 2027-02-23 | https://raw.githubusercontent.com/github/docs/main/src/ghes-releases/lib/enterprise-dates.json | 2026-12-10 |
| Actions runner | latest v2.339.0 (2026-12-10) | https://github.com/actions/runner/releases | 2026-12-10 |
| `fromJSON('')` on the runner | throws `JsonReaderException` (no empty guard; `StrictJsonParsing` off by default); a throwing step condition fails the step; service-side contexts NOT MEASURED | https://github.com/actions/runner/blob/main/src/Sdk/DTExpressions2/Expressions2/Sdk/Functions/FromJson.cs | runner v2.339.0 |
| `ubuntu-26.04` labels | `ubuntu-26.04`, `ubuntu-26.04-arm` GA 2026-09-17 (public preview from 2026-06-11, by search result only) | https://blog.github.com/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/ | 2026-09-17 |
| Larger runners and `-latest` | the image is picked per runner; `ubuntu-latest` larger runners still on 24.04 for the reporter (#15505 open); GHEC page and README disagree on `macos-latest-large` | https://github.com/actions/runner-images/issues/15505 | 2026-12-10 |
| `schedule` platform rules | default branch only, latest commit; shortest interval 5 min; delays at high load, "start of every hour"; queued runs may be dropped; mail goes to the last cron editor | https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | docs, read 2026-12-11 |
| `schedule` observed lag | daily cron 7 to 18 h late on 28 of 30 runs; hourly weekday cron about 2 runs a day; `*/15` cron 8 runs in 11.2 h (gaps 61 to 222 min, 2026-07-26) | gh api `repos/ocx-sh/ocx/actions/workflows/verify-deep.yml/runs?event=schedule`; `ocx-sh/index/.github/workflows/render-deploy.yml:20-28` | observed 2026-11-10 to 2026-12-10 |
| `on.schedule[].timezone` | IANA name; default UTC; spring-forward skipped hours advance to the next valid time | https://blog.github.com/changelog/2026-03-19-github-actions-late-march-2026-updates/ | 2026-03-19 |
| 60-day schedule disable | public repositories, "no repository activity" in 60 days (activity undefined); state `disabled_inactivity`; re-enable with `gh workflow enable` | https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows | docs, read 2026-12-11 |
| `pull_request_target` `github.sha`/`github.ref` | the default branch, effective 2025-12-08 | https://blog.github.com/changelog/2025-11-07-actions-pull_request_target-and-environment-branch-protections-changes/ | 2025-11-07 |

## Applied to the fleet

The fleet (`ocx-sh/*`, `grimoire-rs/*`, `ocx-contrib/*` mirrors) is read-only. Rows marked *violated* are findings for the owner.

| Rule | Status | Evidence |
|---|---|---|
| 01 | satisfied (shape) | `ocx-sh/conventions/.github/workflows/verify-basic.yml:68-79` and `ocx-sh/website/.github/workflows/verify-basic.yml:90-96`: `basic-gate`, `if: always()`, jq over `toJSON(needs)`, `permissions: {}`. This is exactly the decided form. The gate has no `timeout-minutes` (rule 28). |
| 02 | **violated (platform)** | Only 2 of 38 non-archived `ocx-sh` and `grimoire-rs` repositories carry a `required_status_checks` rule (`gh api repos/<r>/rules/branches/main`, 2026-12-11). `ocx-sh/grimoire-lore`, `ocx-sh/ocx`, `grimoire-rs/grimoire` and `grimoire-rs/index` have neither a ruleset check nor classic protection (HTTP 404). Their gate jobs gate nothing. |
| 03 | **violated** in 1 of 2 | `ocx-sh/website` binds `basic-gate` to `integration_id=15368` (satisfied). `grimoire-rs/e2e-marketplace` requires `verify` with `integration_id=null`. |
| 04 | not applicable today | The path-filtered `ocx-sh/grimoire-lore/.github/workflows/python.yml` ([cat]:79) is not required, because the repository has no required checks. It becomes a violation the moment rule 02 is applied there. |
| 05 | satisfied | 7 workflows declare `merge_group` (shape:59,162). `ocx-sh/website/.../verify-basic.yml:8`. |
| 06 | **violated** | The mirror template's `push` job publishes on `if: always() && needs.discover.outputs.has_new == 'true'` (`ocx-contrib/mirror-age/.github/workflows/mirror-age.yml:439`), so it still starts publishing after a cancel. This repeats ×110. It needs `!cancelled() &&`. Fleet-wide, `always()` outnumbers `!cancelled()` 44:18 at job level and 112:60 at step level; contrib has 0 `!cancelled()` (shape:140). Uploads such as `mirror-age.yml:426` are the allowed case. Good case: `ocx-sh/index/.github/workflows/governance.yml` withdraws on `!cancelled()` (posture:57). |
| 07 | satisfied today, conditional | `grimoire-rs/index/.github/workflows/validate.yml:184-219` uses `GITHUB_TOKEN` plus explicit `gh workflow run` and `--match-head-commit`. That holds only because `grimoire-rs/index` requires no check (row 02). Once its gate is required, the dispatched run cannot satisfy it and the bot PR blocks: it then needs an App token. Satisfied outright: a PAT-opened PR so that checks run (`ocx-sh/rules_ocx/.github/workflows/update-dist.yml:46`, posture §2). |
| 08 | partial | 122 of 201 core workflows set top-level `concurrency` (shape:114). The fleet form `verify-basic-${{ github.event.pull_request.number \|\| github.ref }}` (`website/.../verify-basic.yml:14`) meets the intent. |
| 09 | **violated** in 11 | No deploy uses `cancel-in-progress: true` (posture:157, satisfied). But 11 of 49 core publish-type workflows have no concurrency group at all: `grimoire/release.yml`, `indexer/release.yml`, `vscode/release.yml`, `catalog/release.yml`, `conventions/publish.yml`, `rules_ocx/{release.yml,publish.yaml}`, `www-setup/release.yml`, `arcana/release.yml`, `index/refresh.yml`, `ocx/sdkgen-publish.yml` (posture:157). |
| 10 | new commitment | `queue` is used 0 times (shape:114). |
| 12, 28 | **violated** | 409 of 522 core jobs (78 %) and 1,789 of 2,229 contrib jobs have no `timeout-minutes` (shape:118, :225). The audit does not split these by job class, so the rule-12 (publish, deploy, write-token) share is not counted. Mirror `test` legs run upstream binaries on the 360-minute default (posture:121). `website/.../verify-basic.yml` sets 0 timeouts across 4 `runs-on` jobs (rule 28). In 24 of 32 core and all 150 contrib scheduled workflows, at least one job has no timeout (gha-schedule §6). |
| 14 | satisfied | `fail-fast: false` on 88 of 91 core jobs and 300 of 300 contrib (shape:122). |
| 16 | **violated** | 435 of 522 core jobs float `ubuntu-latest`, including release jobs; 28 are pinned (shape:136). 8 jobs pin `ubuntu-22.04` without a 2027-04-17 retirement note. No canary on `-latest` exists. The existing `canary.yml` files are release canaries, not image canaries. |
| 18-21, 23-25 | satisfied | Fleet greps over 1,443 files found 0 hits for `contains('`, `&& '' \|\|`, `if: !`, `<<:`, unquoted version floats or `${{ }} &&` mixing. The 18 `.outcome` uses are all correct (gha-expressions-yaml §11). 0 `github.event.inputs` reads in 1,377 tracked files (wave 2). |
| 22 | **violated** | `grimoire-rs/grimoire/.github/workflows/release.yml:242` reads `steps.cargo-cyclonedx.output.paths`. The typo expands to empty, so the SBOMs are silently not uploaded. actionlint flags it today. |
| 27 | satisfied in spirit, gate red | The generated workflows keep `cache-mode`, which actionlint 1.7.12 rejects 9 times (shape:160, :224). The fleet gate then either fails or is ignored. The fix belongs in a dated actionlint `ignore:`, never in removing the key. |
| 04 (`merge_group`) | satisfied | None of the 117 fleet files that declare `merge_group` puts `paths` under it (fleet grep, 2026-12-11). |
| 29 | **violated** | 5 tracked core files use minute `0`: `ocx-sh/index/.github/workflows/ci.yml:13`, `index/.../stale.yml:32`, `indexbot/.../audit.yml:7`, `indexbot/.../mutmut.yml:5`, `ocx/.../docker-publish.yml:24`. A sixth, `index/.../render-deploy.yml:44`, uses `*/15`. That file is also the good case: it measured the lag and kept the schedule only as backstop (`:6-28`). Contrib: 15 of 150 are on a quarter hour, and 3 use minute `0` (gha-schedule §6; generated, so the fix belongs in `ocx-mirror`). |
| 30 | **violated** in 1 | `ocx-sh/index/.github/workflows/ci.yml` has `schedule:` without `workflow_dispatch:`. The dive counted 2 of 32, including untracked files. Contrib: 0 of 150. |
| 31 | satisfied by reading | 8 core files declare both triggers: `verify-deep.yml` in 7 repositories, plus `ocx-sh/ocx/.github/workflows/docker-publish.yml`. The 7 `verify-deep.yml` files have only `required: false` inputs. `docker-publish.yml:19` requires `tag`, and the job handles the empty scheduled value at `:55-62`. All 8 fire standalone: 22 `schedule` runs of `docker-publish.yml`, 58 of `ocx/verify-deep.yml`. |
| 32 | **violated** | 0 of 29 tracked core scheduled files and 0 of 150 contrib files contain `failure()` (fleet grep, 2026-12-11). The contrib `notify` job runs only when `has_new == 'true'` (`ocx-contrib/mirror-age/.github/workflows/mirror-age.yml:560-565`), so a failed `discover` reaches no one. |
| 33 | new commitment | No heartbeat or staleness check exists. `render-deploy.yml`'s `guard` job compares its own runs, which is not independent. |
| 34 | satisfied today | 0 of 1,493 workflows are `disabled_inactivity` (gha-schedule §3; `states*.txt`). |
| 35 | satisfied | Every fleet `github.event.pull_request.*` read in a non-PR-trigger file sits under an `event_name` guard (`ocx-sh/ocx/.github/workflows/claude.yml:41,77-78,108-109`) or behind `\|\|` (`verify-basic.yml:14`). `.head.repo.fork == true` at `verify-basic.yml:76` is false off PR events, which is intended. The `github.sha`/`github.ref` hits are deliberate default-branch checks, for example `ocx-sh/ocx/.github/workflows/prune.yml:66` and `index/.../render-deploy.yml:81` under `schedule`. |
| 36 | satisfied | `ocx-sh/website/.github/workflows/lighthouse-comment.yml:37` reads `pull_requests[0]`, and `:43-53` falls back to `commits/$HEAD_SHA/pulls` for forks. That is exactly the rule. |
| 37 | not applicable | 0 fleet reads of `github.event.before` or `head_commit`. |
| 38 | satisfied | The one `closed` consumer, `ocx-sh/ocx/.github/workflows/notify-discord.yml:72`, guards `github.event.pull_request.merged`. |
| 39 | satisfied | The one `release:` trigger uses `types: [published]` (`notify-discord.yml:11`). |
| 40 | not applicable | The fleet is github.com with hosted runners only (0 `self-hosted` `runs-on`). |
| 41 | candidates, not graded | 175 `fromJSON` calls on a context value have no `\|\|` default. 150 are generated contrib matrices behind a `has_new == 'true'` job `if:` (`mirror-age.yml:84-90`), which is the companion-flag form. Core examples, such as `ocx-sh/conventions/.github/workflows/renovate.yml:63`, need a read of their producer. |

New commitments for an adopter that matches the fleet:
- the image canary (16);
- app-bound required checks (03);
- the timeout table (12, 28);
- a concurrency group on every publish workflow (09).
- a `failure()` alert job on every scheduled workflow (32), fixed in the `ocx-mirror` generator for contrib;
- a heartbeat for schedules whose silence matters, such as the index deploy backstop and the mirror refresh (33).

## AI-agent failure modes

Ranked by how often each class bites, using fleet counts and planted-fixture results. Wave 2 (2026-12-11) added two new classes, 2 and 6. Each one has its own mechanism: an event that never happens, and a field that the event does not define. Wave 2 also added instances to classes 1, 4 and 5. Every other class is unchanged.

1. **Trusting implicit defaults.** The agent omits `timeout-minutes` (360 by default), writes a gate with no status function (skipped means green), writes `needs.x.result == 'failure'` without `!cancelled()` (implicit `success()`), relies on `fail-fast` defaulting to true, and believes `cancel-in-progress: false` queues every run. Wave 2 instances: it writes `cron: '0 * * * *'` or `'0 0 * * *'` as the default, and it adds `schedule:` without `workflow_dispatch:`. The fleet shows this most: 78 % of jobs have no timeout. **Check:** rules 12, 28, 01, 06, 14, 10, 29, 30. These are greps and count comparisons, because no linter flags any of them.
2. **Silence read as health (new, wave 2).** The agent assumes a scheduled run always happens and that its failure reaches the team. In fact the failure mail goes to the last cron editor. A delayed, dropped or 60-day-disabled run leaves no trace. A cron in a `workflow_call` file fires on its own with empty inputs, and a keepalive "fixes" the disable with dummy commits. Fleet: 0 of 179 scheduled files have a `failure()` alert, and measured starts run 7 to 18 hours late. **Check:** rule 32 grep, rule 33 reading, rule 31 grep plus reading, rule 34 `gh api`.
3. **Template copy across job classes.** The agent copies `cancel-in-progress: true` from a CI template onto a deploy, puts `if: always()` on every follow-up job including publishes (the mirror `push` job ×110), gives the caller and callee the same `${{ github.workflow }}` group, or uses `head_ref` with no fallback. **Check:** rules 09, 06, 11, 08. Read the job that each grep hit sits in.
4. **Stale-era knowledge.** The agent assumes `ubuntu-latest` means 22.04 or 24.04, writes retired labels (`macos-14`), invents `max-queued`, `queue: fifo` or `concurrency.max-pending`, does not know `case()`, `background` or anchors, and "fixes" actionlint errors on `queue`, `ubuntu-26.04` or `cache-mode` by deleting them. Wave 2 instances, from the same mechanism seen from the other side: knowing the new keywords, the agent copies them into a GHES repository or onto an old self-hosted runner. It reads the OS from a larger runner's `-latest` name, and it converts a local time to UTC by hand because "there is no timezone". **Check:** rule 27 (diff review for removed keys), rule 16 grep, rule 40 grep, and the Dated facts table.
5. **Stringly-typed expressions.** The agent uses `if: ${{ needs.a.outputs.flag }}` (`'false'` is truthy), mixes `github.event.inputs` with typed `inputs`, uses `contains('a,b', x)`, writes `cond && '' || y`, tests `conclusion` instead of `outcome`, or writes `steps.x.output`. Wave 2 instance: it passes a possibly empty output to `fromJSON()`, which throws on the runner. **Check:** rules 18 and 20 (greps, since neither linter catches them), rule 21 (zizmor), rule 22 (actionlint), rule 41 grep.
6. **Cross-event payload transfer (new, wave 2).** The agent copies a field that is valid under one event into a workflow triggered by another. Examples: `github.event.pull_request.head.sha` under `issue_comment` or `workflow_run`, `github.sha` taken as the PR head, `workflow_run.pull_requests[0]` (empty for forks), `github.event.before` on a new branch, `types: [closed]` with no `merged` check, and `release: types: [created]`. Everything compiles and reads `''` at runtime. All 14 planted reads were silent in both linters. The fleet mostly guards these reads, so this class bites agents more than it bites this fleet. **Check:** rules 35 to 39, as greps plus reading against each file's `on:`.
7. **Blindness to platform settings.** The agent adds `paths:` to a required workflow "to save minutes", requires matrix legs, renames the gate, forgets `merge_group`, expects a `GITHUB_TOKEN` PR to run CI or a dispatched run to satisfy a required check, or assumes the check name proves its source. **Check:** rules 04, 02, 05, 07 by grep, and rules 02, 03 by `gh api` against the ruleset.
8. **The YAML layer.** The agent writes `${{ }}` inside `if: |`, uses unquoted `**/*.md` or `!docs/x`, writes `python: [3.9, 3.10]`, folds a script with `run: >`, uses a `<<:` merge key, or rewrites `on:` as `"on":`. **Check:** actionlint `syntax-check` and `if-cond` for the parse failures; rules 23 and 24 greps for the silent ones (`*` depth, floats, `>`).

## Open questions

### Needs an owner decision

- **Required checks across the fleet.** Only 2 of 38 repositories require a check. Should the fleet bind each repository's gate as a required, app-bound check (rules 02 and 03)? This is a settings change in other repositories, so the owner decides.
- **Fates of existing catalog rows.** These edit other sets, so the owner must consent:
  - CS-CI-02 → pointer to GHA-FLOW-16.
  - CS-CI-03 → pointer to GHA-FLOW-01, 12, 14. Its `ci-ok` with `if: always()` already agrees.
  - PY-TEST-07 → pointer to GHA-FLOW-12.
  - PY-TEST-08 → keep the Python-specific `PYTHONUNBUFFERED` half and cite GHA-FLOW-06 for the upload guard.
  - SH-CI-15 → correct "since 2026-11-24" (that is the README date; the rollout ran 2026-10-19 to 11-19) and point to GHA-FLOW-16 for the label policy.
- **Fixed timeout numbers in a published rule.** Should GHA-FLOW-12 and GHA-FLOW-28 ship the class table as normative defaults, or only "explicit, about 2× p95"? This consolidation keeps the table as starting defaults.
- **Hosted-run experiments.** Should one scratch repository be allowed to run hosted workflows? Without it, these questions stay open (see Verdict, Documented gaps):
  - the check state of a `!cancelled()` gate after a manual cancel;
  - `fromJSON('')` in `strategy.matrix` and job `if:`;
  - `github.sha` and `github.ref` per event;
  - whether `gh workflow enable` with `GITHUB_TOKEN` resets the 60-day counter;
  - `paths` on `merge_group` at runtime.
  None of these blocks a rule today.
- **Schedule alert channel.** Rule 32 allows either an issue or a monitored channel. Should the fleet standardise on one issue per workflow, given that contrib `notify` already posts to Discord? The fix lands in the `ocx-mirror` generator.

### Deserves another research round

- **gha-event-payloads.** Check the `merge_group` payload's property names (`head_sha`, `head_ref`, `base_sha`) and the `issue.pull_request` stub against the full webhook reference or a captured delivery. The dive read the page only as far as the group description. Rule 35 therefore names `github.sha` for `merge_group`, not a payload field.
- **gha-keyword-availability, refresh.** Re-read the GHES 3.24 docs render at its release candidate (planned 2027-02-23), and re-check actionlint at its next release. Each shim entry in rule 27 then either drops out or stays.
- **Cross-set routing.** These consolidations are not this file's to edit:
  - `ci-testing`, GHA-GATE-03: adopt the full rule-27 name list (`parallel`, `wait`, `wait-all`, `cancel`, `ubuntu-26.04-arm`). Scope the background-family ignores to `.github/workflows/**`. That reconciles its "do not ignore `background`" with gha-keyword-availability §5, because a composite `action.yml` keeps the error.
  - `ci-gha-reuse`, GHA-UNIT-09: add the `uses: *\$/[^ ]*@` grep (an `@ref` after `$/` is invalid; gha-keyword-availability candidate 6).
- **Deferred rows that this group feeds:**
  - `gha-generated-workflows` (ci-structure): 65 % of fleet workflow files are generated and skip lint. Its checkable rows continue at **GHA-FLOW-42**, because 29 to 41 are taken here.
  - `ci-diagnose-signals`: per-job conclusions versus the run conclusion (gha-run-gates rule 15).

## Sub-artifacts

- [gha-run-gates.md](ci-gha-workflow/gha-run-gates.md): `needs` and status functions, the aggregate gate (act experiment), path filters versus required checks, `merge_group`, `GITHUB_TOKEN` non-retrigger, app binding and WFX Phantom.
- [gha-concurrency-cost.md](ci-gha-workflow/gha-concurrency-cost.md): concurrency and `queue`, caller and callee groups, timeouts and caps, matrix semantics, runner labels with dated image facts, background steps, and actionlint and zizmor staleness.
- [gha-expressions-yaml.md](ci-gha-workflow/gha-expressions-yaml.md): coercion and truthiness, unsound `if:` forms, context availability, `outcome` versus `conclusion`, `case()`, YAML and filter-glob traps, anchors. Includes a 23-trap linter matrix on planted fixtures.
- [gha-schedule.md](ci-gha-workflow/gha-schedule.md): wave 2. Scheduled workflows: default-branch-only, delay and drop, the 60-day disable, `timezone`, the actor, `workflow_call` files, fleet counts over 182 scheduled files, and a lint experiment on 12 planted fixtures.
- [gha-event-payloads.md](ci-gha-workflow/gha-event-payloads.md): wave 2. Which `github.*` and `github.event.*` reads are empty or wrong under each event, with an act experiment and an actionlint and zizmor pass over 14 planted reads (all silent).
- [gha-keyword-availability.md](ci-gha-workflow/gha-keyword-availability.md): wave 2. github.com dates, runner floors and GHES status of `queue`, the background family, `case()`, `cache-mode`, anchors and `$/`; the `ubuntu-26.04` and larger-runner mapping; `fromJSON('')` in runner source; `paths` on `merge_group`; and the exact actionlint shim.

## Key sources

- https://docs.github.com/en/actions/reference/workflows-and-actions/expressions
- https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
- https://docs.github.com/en/actions/reference/workflows-and-actions/contexts
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
- https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows
- https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks
- https://docs.github.com/en/rest/repos/rules
- https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue
- https://github.com/github/docs/blob/main/data/reusables/actions/actions-group-concurrency.md
- https://github.com/actions/runner-images
- https://github.com/actions/runner/releases
- https://blog.github.com/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/
- https://github.com/rhysd/actionlint/blob/main/docs/checks.md
- https://docs.zizmor.sh/audits/
- https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/

## Revision log

2026-12-11. Inputs: `ci-gha-workflow/refute-facts.md` (FACT lens) and `ci-gha-workflow/refute-checks.md` (verification lens). Evidence re-read from the refuters' raw docs copies (`scratch/refute-facts/`: `ts.md`, `ws.md`, `ev.md`, `conc.md`). The branch-protection REST page was re-fetched. Every new or changed grep was run on a planted wrong repository and a right twin (`1.21.0`/`20.10.0` versions, an input named `wait`, a `contains(needs.*.result…)` gate, a push-only `branches:` filter). Each went red on the wrong repository and stayed quiet on the right one. No rule ID was renumbered or retired. One ID is new: GHA-FLOW-28.

FACT lens:
- **GHA-FLOW-07, dispatch escape hatch: accepted.** `ts.md:64` says `workflow_dispatch` checks "do not satisfy a required status check". `ev.md:526` adds that a `GITHUB_TOKEN`-made PR's `pull_request` runs need write-access approval. The rule now requires an App token or a PAT for any PR whose required gate must pass. A dispatch only validates the commit. The merge waits on a gate from `pull_request` or `merge_group`. The rationale, the verification (`gh workflow run` sites) and a Dated facts row were added. Fleet row 07 was re-graded to "satisfied today, conditional": `grimoire-rs/index` requires no check.
- **GHA-FLOW-17, composite ban on `wait`/`wait-all`/`cancel`: accepted.** Docs ban only `background` (`ws.md:1101`) and `parallel` (`ws.md:1214`) in composites. The rule, the rationale (now quotes the docs) and the regex are narrowed to those two. The `if:` ban on `wait`, `wait-all` and `cancel` stays: it is documented.
- **Path-filter caps URL (Dated facts row, GHA-FLOW-04 rationale): accepted.** Both now cite workflow-syntax `#git-diff-comparisons`. The row says the 1,000-commit and timeout cases are push cases.
- **zizmor `concurrency-limits` row: accepted.** It now says the audit also flags a block without `cancel-in-progress`, and ignores an explicit `false` and reusable-only workflows.
- **GHA-FLOW-01 vs 12 vs 27 inconsistency: accepted.** The canonical gate's `timeout-minutes` is now 10, matching the table. A note names the `self-hosted-runner.labels: [ubuntu-26.04]` entry needed until actionlint ships the label.
- **Could-not-verify, GHA-FLOW-03 (`app_id`, `-1`): accepted as a citation gap.** The REST branch-protection page was fetched: "Pass -1 to explicitly allow any app to set the status." It is now cited. The rule stays SHOULD. 15368 stays marked as observed, not documented.
- **Could-not-verify, `queue` "FIFO" wording: rejected.** `conc.md:26` says runs are "processed in first-in-first-out (FIFO) order according to the time each one started waiting". The row is correct as written.
- **Could-not-verify, macOS year and Java 17 to 25 source: no change.** The refuter confirmed both through the cited sources.

Verification lens:
- **GHA-FLOW-24, float grep false positives: accepted.** The regex is replaced. It matches unquoted two-part versions ending in `0` in `*-version:` values, block-list items and flow-list items under any key, so it now also catches `python: [3.9, 3.10]`. It is quiet on `1.21.0`, `20.10.0` and `3.13.1t`.
- **GHA-FLOW-17, input named `wait`: accepted.** The regex now matches step keys only (`- key:` or 6+ spaces of indentation).
- **GHA-FLOW-04, `branches` unchecked: accepted.** The verification greps `paths`, `paths-ignore`, `branches` and `branches-ignore` in the 6 lines after `pull_request:` or `merge_group:`. It is marked as a candidate list, because the window can reach into a following `push:` block.
- **GHA-FLOW-02, gate-name check: accepted.** The suffix grep is replaced by a per-context count: each required context from `gh api` must be defined exactly once, as a job key or job `name:`. This detects both a missing producer and a duplicate.
- **GHA-FLOW-01, "no gate" grep: accepted.** It now also accepts `needs.*.result`, the `contains(...)` gate form.
- **GHA-FLOW-18, MUST too broad: accepted as an exception, MUST kept.** An output whose producer documents it as empty-or-`'true'` (release-please `release_created`) may be tested bare. A grep hit must name such a producer. The failure for every other output is still silent and undetected by either linter, so MUST stands.
- **GHA-FLOW-12, MUST contradicted by exemplars: accepted as a split.** GHA-FLOW-12 stays MUST but is scoped to release, publish and deploy workflows, self-hosted jobs, and jobs holding a write token or `environment:`. A hung job there holds a non-cancelling concurrency group and partial state. New **GHA-FLOW-28 (SHOULD)** covers all other jobs. The count check now uses `grep -H -c`, so a single file prints its name. Verdict 4, fleet row and failure mode 1 were updated.
- **Weak, GHA-FLOW-16 `-latest` grep: accepted.** The `runs-on:` prefix is dropped, so list forms and matrix values hit.
- **Weak, GHA-FLOW-23 `- *alias` false positive: accepted.** The grep is now a candidate list to read.
- **Weak, GHA-FLOW-19 block-scalar `if: |` missed by grep: rejected, no change.** actionlint `[if-cond]` catches it (refuter confirmed), and the rule already pairs both checks.
- **Weak, GHA-FLOW-01 `ubuntu-26.04` lint: accepted.** This is covered by the FACT-lens entry above.

### Wave 2 (2026-12-11)

Inputs: `gha-schedule.md`, `gha-event-payloads.md` and `gha-keyword-availability.md`. The consolidator also ran read-only `gh api` schedule-run queries and fleet greps over 1,377 tracked files, and tested every new grep on the wave-2 fixtures plus a planted wrong/right pair. Each went red on the wrong file and stayed quiet on the right one. No rule ID was renumbered or retired. New IDs: GHA-FLOW-29 to 41. ci-structure's checkable rows now start at GHA-FLOW-42.

Failure classes: two new classes, "Silence read as health" (2) and "Cross-event payload transfer" (6). New instances went into classes 1, 4 and 5. The classes were renumbered by rank. Class numbers carry no ID contract.

- **GHA-FLOW-29 (new, SHOULD):** best-effort schedule, fixed minute other than 0, no `*/N`, and no deadline under a day. From gha-schedule S1. The dive's MUST was downgraded, because avoiding 15, 30 and 45 is argued, not documented. A consolidator lag measurement was added.
- **GHA-FLOW-30 (new, SHOULD):** `workflow_dispatch` beside every `schedule` (S2). MUST was downgraded, because a missing dispatch is inconvenient, not silent.
- **GHA-FLOW-31 (new, SHOULD):** no `schedule` in a `workflow_call` file, or empty-input handling (S3). The dive's UNVERIFIED inference that it fires standalone is settled by 22 live `schedule` runs. The rule was narrowed to empty-input handling, because the fleet's deliberate dual-use files handle it.
- **GHA-FLOW-32 (new, MUST):** a `failure()` alert job on every schedule (S5 and the S11 actor clause). Docs-backed and silent, so MUST stands.
- **GHA-FLOW-33 (new, SHOULD):** heartbeat with an independent checker (S7). The threshold changed from "2 periods" to "both 2 periods and the worst observed lag", after the 7 to 18 hour measurement.
- **GHA-FLOW-34 (new, CONSIDER):** keepalive only for dormant public repositories (S8). Downgraded from SHOULD, because the counter reset and the `GITHUB_TOKEN` scope are UNVERIFIED.
- **Dropped: S4** (actionlint on schedules), owned by GHA-GATE; **S6** (timeouts), covered by GHA-FLOW-12 and 28 with no meaning change, and the fleet row 12/28 now cites the scheduled-workflow counts; **S9** (fork guard), a community inference with low yield, because forks start with `disabled_fork`; **S10** (timezone), which actionlint catches, so it moved to the rule-29 rationale and Dated facts.
- **GHA-FLOW-35 (new, MUST):** the event-to-field table. Merges event-payloads candidates 1, 2, 3, 10 and 11. The security part of `issue_comment` routes to GHA-SEC-05, -06 and -08. The `merge_group` row names `github.sha`, because the payload field names are UNVERIFIED.
- **Conflict resolved, `pull_request_target` `github.sha`/`github.ref`:** default branch, not base branch. The 2025-11-07 changelog already cited in ci-gha-security wins over the stale `ref-description` reusable.
- **GHA-FLOW-36 (new, SHOULD):** `workflow_run.pull_requests[0]` needs a fallback (candidate 4). Kept below MUST, because the fork claim is UNVERIFIED on the `workflow_run` page. The fleet's `lighthouse-comment.yml` already has the fallback.
- **GHA-FLOW-37 (new, SHOULD):** guard `before` and `head_commit` (candidate 5). SHOULD, because the all-zero value came from a hand-built payload.
- **GHA-FLOW-38 (new, MUST):** `closed` plus `merged == true` (candidate 6). The docs prescribe it. The grep was widened to block-list `- closed` and to `.merged` without `== true`.
- **GHA-FLOW-39 (new, SHOULD):** `release: types: [published]` (candidate 8). A bare `on: release` check was added, after fixture t07 showed the form.
- **Candidates 7, 9 and 12, no new rule:** 7 is already GHA-FLOW-18, whose rationale gains the t06c evidence. 9 is already GHA-FLOW-05, whose rationale gains t08. 12 ("no tool catches these") went into Verdict 10.
- **GHA-FLOW-40 (new, SHOULD):** the GHES and runner-floor gate for the 2025-2026 keywords (keyword-availability candidate 11). SHOULD, because `actions-nga` is a docs flag, not a product switch.
- **GHA-FLOW-41 (new, SHOULD):** no possibly-empty `fromJSON()` (candidate 9). This settles wave-1 open question "fromJSON('')" on the runner side. The service side stays a documented gap. A `vars` context and case-insensitive matching were added to the grep, and a companion-flag `if:` is accepted as a guard, after reading the fleet's 150 contrib matrices.
- **Keyword-availability candidate 6 (GHA-FLOW-29 for `$/`): rejected as a duplicate** of GHA-UNIT-09, which already carries the same floors. The `@ref` grep is routed to ci-gha-reuse.
- **Candidate 5 (`cache-mode` row): rejected here**, because GHA-CACHE-01 and 02 own it. Only the availability fact is kept, in Dated facts.
- **GHA-FLOW-04 (changed, meaning unchanged):** the rationale states that `paths` is not documented for `merge_group`, and the verification names actionlint's `[events]` error (candidate 8). This closes the wave-1 open question.
- **GHA-FLOW-05 (changed, evidence only):** t08 cited.
- **GHA-FLOW-10, 17, 21, 25 (changed, meaning unchanged):** each now carries its as-of-2026-12 availability: github.com and GHEC only, plus the runner floor where one exists (candidates 1 to 4). Rule 21 also gains the `case()` arity.
- **GHA-FLOW-16 (changed, refined):** never infer the OS from a larger runner's `-latest` name (candidate 7; #15505).
- **GHA-FLOW-27 (changed in place, contradicted in detail):** the affected-name list was incomplete. It now names exactly the labels `ubuntu-26.04` and `ubuntu-26.04-arm`, `queue`, `background`, `parallel`, `wait`, `wait-all`, `cancel`, `cache-mode` and `$/`. The background ignores are scoped to `.github/workflows/**` (candidate 10). Conflict with GHA-GATE-03's "do not ignore `background`": resolved by that scope, and routed to ci-testing.
- **Dated facts:** the `queue`, background, `case()`, anchors, actionlint and zizmor rows were updated. Rows were added for `cache-mode`, `$/`, GHES releases, the runner, `fromJSON('')`, `ubuntu-26.04` labels, larger runners, `schedule` rules, observed `schedule` lag, `timezone`, the 60-day disable and `pull_request_target` SHA and ref.
- **Verdict:** items 9 to 11 were added, plus a "Documented gaps" list.
- **Open questions:** removed as answered: queue and background GA dates and runner floors; `case()` on GHES; `paths` on `merge_group`; `fromJSON('')` on the runner; the deferred `gha-schedule` row. Moved to Documented gaps: the `!cancelled()` gate state, `-latest` on larger runners, and service-side `fromJSON('')`. Added: an owner decision on hosted-run experiments, an owner decision on the schedule alert channel, the `merge_group` payload-name round, the GHES 3.24 refresh, and cross-set routing to GHA-GATE-03 and GHA-UNIT-09.
- **Applied to the fleet:** rows were added for 04 (`merge_group`) and for 29 to 41, and rows 12/28 and 18-21 were extended. Four rules are violated: 29, 30, 32 and, already before, 12/28 on schedules. Two new commitments were added: alert jobs and heartbeats.

Validation round 1 (2026-12-11). GHA-FLOW-02 matrix-suffix note; GHA-FLOW-03 count cell; GHA-FLOW-08 group greps restricted to `group:` lines, a "group names no workflow" grep and `github.workflow` prefix guidance; GHA-FLOW-09 the next.js branch-plus-tag incident; GHA-FLOW-12 counts caveat; GHA-FLOW-13 curl pattern `curl[^|]*(--retry|--max-time)`; GHA-FLOW-18 string-typed input caveat; GHA-FLOW-19 covers `if: >` with an awk block-scalar cell; GHA-FLOW-21 `contains(inputs.x, ...)`; GHA-FLOW-24 splits `run: >` (MUST for versions and `: `, SHOULD for a folded multi-command body); GHA-FLOW-26 file list restricted to `.github`, `scripts` and `tools`; GHA-FLOW-27 follows GHA-F03 (job-context properties, custom labels, the two non-shimmed messages); GHA-FLOW-29 forbids routing jobs by comparing `github.event.schedule` with the cron text and catches comma lists; GHA-FLOW-60 an auto-retry reruns `failure` only. Every new cell went red on a plant and quiet on its twin. New GHA-FLOW-61 (SHOULD, ripgrep only: a publish command never carries `|| true`) lives in `releases.md`.

Validation round 2 (2026-12-11). GHA-FLOW-01 to 05: the settings read adds classic protection through `branches/$BRANCH` (`.protection.required_status_checks`, readable without admin; the classic endpoint answers 404 to a token without admin rights, reproduced on bevy 2026-12-11), every settings cell ends in `did not run:`, and GHA-FLOW-04 allows a `branches` filter equal to the protected set (pytest, flask; rule row 12 follows). GHA-FLOW-07 accepts the draft-PR plus `ready_for_review` alternative (pytest). GHA-FLOW-09 and 12 scope regexes read quoted keys and the full publish scope list; GHA-FLOW-12 and 28 use the new `job_missing.awk` at any job indent (yq's 4-space snap workflow gave 0 and 0). GHA-FLOW-29's regex matches a single minute field, lists are read by hand (nixpkgs). GHA-FLOW-32 is SHOULD for scanner and housekeeping schedules (4 of 4 in two trees). GHA-FLOW-36 allows a same-repository `if:` (vscode). GHA-FLOW-50 and 62: `tag_release.awk` reads quoted keys, prints `read: tag namespace only` for `ciflow/*`, and names the trigger and credential lines of a release-event hit; the tag-ruleset downgrade of the five attested CLIs is rejected (a ruleset limits who tags, not which commit). New rows: GHA-FLOW-63 (SHOULD, merge-triggered release; undici, zoxide), GHA-FLOW-64 (SHOULD, no release authorisation by commit message, PR title or branch name; zoxide), GHA-FLOW-65 (SHOULD, publish once after verification; just, zoxide), GHA-FLOW-66 (SHOULD, an event name used as a payload key collapses a concurrency group; flask) and GHA-FLOW-67 (CONSIDER, external merge bot; rust). The GHA-FLOW-51 row accepts a deploy-key bypass creator (zod).

Validation round 3, fixer gha (2026-12-11). GHA-FLOW-50 severity split: MUST, SHOULD where an active tag ruleset restricts creation (4 of 7 attested tag-push release workflows omitting the job had one), docs-only tag deploys dropped, a protected release branch accepted as the ancestry target, a delegated release read at the callee's pinned ref; `tag_release.awk` no longer reads `tags-ignore:` as a tag trigger or an `environment:` with `deployment: false` as a credential. GHA-FLOW-51 names the release event; GHA-FLOW-61 names a fail-open version step; GHA-FLOW-64 cell drops bare `ref_name`, adds the indirect form (commit subject or release-meta output) and says a negated skip authorises nothing; GHA-FLOW-65 forbids `overwrite: true`. New rows: GHA-FLOW-68 (SHOULD, release workflow on a PR or branch event keeps the event guard in the credential job's own `if:`; helix, zoxide, atuin) and GHA-FLOW-69 (SHOULD, no label-controlled skip of a gate's `needs`; langchain, otel). GHA-FLOW-01 and 02 read the required contexts first and name the skipped-by-failed-needs hole; GHA-FLOW-06 `!failure()` on a credential job; GHA-FLOW-38 and 60 cells accept `action != 'closed'` and a positive `success` list; GHA-FLOW-24, 40, 41 cells stop printing quoted prose, `with:` inputs and capped reading lists. Rejected: C-10 (compliant form, no defect), U7 held.
