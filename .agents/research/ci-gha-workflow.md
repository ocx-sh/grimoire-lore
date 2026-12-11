---
title: "GitHub Actions run control: gates, required checks, concurrency, timeouts, matrix, runner labels, expressions and YAML (consolidated)"
topic: ci-gha-workflow
model: claude-opus-5-5
date: 2026-12-11
rule_prefix: GHA-FLOW
consolidates:
  - .agents/research/ci-gha-workflow/gha-run-gates.md
  - .agents/research/ci-gha-workflow/gha-concurrency-cost.md
  - .agents/research/ci-gha-workflow/gha-expressions-yaml.md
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
- Rationale: a workflow skipped by a filter or a skip keyword leaves its checks "Pending" and blocks merging. A job skipped by a conditional reports "Success" ([troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)). Path filters also stop matching beyond the 3,000-file diff cap ([git diff comparisons](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#git-diff-comparisons)).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E -A6 '^  (pull_request|merge_group):' | grep -E -- '[:-] +(paths|paths-ignore|branches|branches-ignore):'` lists filter candidates under the two events. No hit may sit in a file that contains a required gate. Read each hit: the 6-line window can reach into a following `push:` block, whose filters are allowed. `tags` filters do not apply to these events. Then run `git ls-files -z WF | xargs -0 -r grep -n -i -E '\[(skip ci|ci skip|no ci|skip actions|actions skip)\]|skip-checks'`.

**GHA-FLOW-05 (MUST)**: When a merge queue is on, every workflow that produces a required check lists `merge_group:`. Its jobs never read `github.event.pull_request.*` without a fallback.
- Rationale: without `merge_group`, the queue never receives the check and the merge fails ([merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)). The `merge_group` payload has no `pull_request`.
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

**GHA-FLOW-10 (SHOULD)**: Use `queue: max` only when every queued run must execute in order, such as ordered migrations or per-commit deploys. Never combine it with `cancel-in-progress: true`. As of 2026-12, the default `queue: single` keeps one pending run, and each newer pending run replaces the older one.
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

**GHA-FLOW-16 (SHOULD)**: Pin an exact runner label on release, publish, deploy and signing jobs, and on every job whose toolchain matters (`ubuntu-26.04`, `windows-2025`, `macos-26` as of 2026-12). Allow `-latest` only on jobs that use no OS toolchain, and on one scheduled canary that runs the main test job on all three `-latest` labels. Bump a pin before its image's brownout dates. Never use a retired label.
- Rationale: as of 2026-12, `ubuntu-latest` moved from 24.04 to 26.04 between 2026-10-19 and 2026-11-19, and the default Java changed from 17 to 25 ([changelog](https://blog.github.com/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/), [#14748](https://github.com/actions/runner-images/issues/14748)). The image README advises pinning, and a flip on a random day breaks a release ([runner-images](https://github.com/actions/runner-images)).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E '(ubuntu|windows|macos)-latest'`: each hit must be the canary or a toolchain-free job. The pattern has no `runs-on:` prefix, so it also catches `runs-on: [ubuntu-latest]` and matrix values such as `os: [ubuntu-latest]`. `git ls-files -z WF | xargs -0 -r grep -n -E 'macos-14|ubuntu-20\.04'` prints nothing. `ubuntu-22.04` and `macos-15` hits carry a dated retirement comment.
- Supersedes: CS-CI-02 and SH-CI-15's label policy point here.

**GHA-FLOW-17 (SHOULD)**: Never declare `background` or `parallel` steps inside a composite action. Read a background step's outputs only after a `wait` or `wait-all` that includes it. Never put `if:` on `wait`, `wait-all` or `cancel`.
- Rationale: as of 2026-12, workflow-syntax documents these restrictions: "You cannot use `background` on steps inside a composite action", "You cannot use `parallel` inside a composite action", and a `wait`, `wait-all` or `cancel` step "always runs and does not support the `if` conditional" ([workflow-syntax](https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/workflow-syntax.md)). `wait`, `wait-all` and `cancel` inside a composite are not documented as banned; with no background step to target they are pointless. These keywords are new in 2026, so models do not know them.
- Verification: `git ls-files -z '*action.yml' '*action.yaml' | xargs -0 -r grep -n -E '^( +- +| {6,})(background|parallel):'` prints nothing in composite actions. The pattern matches step keys only, so an input named `wait` or `parallel` at 2-space indentation does not hit.

### Expressions

**GHA-FLOW-18 (MUST)**: Never use a string-valued reference as a bare condition. This covers step and job outputs, `env.*`, `github.event.inputs.*` and composite-action inputs. Compare them with `== 'true'` or parse them with `fromJSON()`. One exception: an output whose producer documents it as either empty or `'true'` (for example release-please's `release_created`) may be tested bare. Test a typed `inputs.<bool>` as a boolean (`!inputs.x`, `inputs.x == true`), and never compare it with `'true'` or `'false'`. Never write `github.event.inputs.x == false`.
- Rationale: `'false'` is truthy. When types differ, both sides are coerced to numbers, and `'false'` becomes NaN, so the comparison is constantly false ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions); [inputs note](https://github.com/github/docs/blob/main/data/reusables/actions/inputs-vs-github-event-inputs.md)). Neither linter catches it (t03, t18).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E 'if: *(\$\{\{ *)?(needs|steps)\.[A-Za-z0-9_-]+\.outputs\.[A-Za-z0-9_-]+ *(\}\})? *$'` and `git ls-files -z WF | xargs -0 -r grep -n -E "github\.event\.inputs\.[A-Za-z0-9_-]+ *(==|!=) *(true|false)|inputs\.[A-Za-z0-9_-]+ *(==|!=) *'(true|false)'"` print nothing. A hit on the first pattern is allowed only when its producer documents an empty-or-`'true'` output. The second pattern gives false positives in composite actions, where `== 'true'` is correct.

**GHA-FLOW-19 (MUST)**: Write every `if:` as a bare expression or as one `${{ … }}` with nothing around it. Never put `${{ }}` inside an `if: |` block scalar (use `|-`). Wrap any condition that starts with `!` in `${{ }}`.
- Rationale: text around `${{ }}`, including a block scalar's trailing newline, turns the condition into a string that is always true. A bare `!` is a YAML tag ([actionlint if-cond](https://github.com/rhysd/actionlint/blob/main/docs/checks.md#if-cond-constant); [zizmor unsound-condition](https://docs.zizmor.sh/audits/#unsound-condition)).
- Verification: `actionlint` reports no `if-cond` or `syntax-check` finding. `git ls-files -z WF | xargs -0 -r grep -n -E 'if: *!|if: *\$\{\{.*\}\} *(&&|\|\|)'` prints nothing.

**GHA-FLOW-20 (MUST)**: Test `steps.<id>.outcome` to learn whether a `continue-on-error` step failed. `conclusion` reports the status after `continue-on-error` was applied.
- Rationale: on a failed `continue-on-error` step, `conclusion` is `success`, so a `conclusion == 'failure'` test never fires ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)). No linter catches it (t10).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E "steps\.[A-Za-z0-9_-]+\.conclusion *== *'failure'"`: each hit's step must lack `continue-on-error`.

**GHA-FLOW-21 (MUST)**: Test membership against an array: `contains(fromJSON('["a","b"]'), x)`, never `contains('a,b', x)`. Never write `cond && <falsy> || other`, where the falsy value is `''`, `0`, `false` or `null`. Use `case(cond, a, b)` instead (github.com and GHEC as of 2026-12), or make the true arm non-falsy.
- Rationale: a string `contains` is a substring test, so a security gate can be bypassed. A falsy true arm silently falls through to `other` ([zizmor unsound-contains, unsound-ternary](https://docs.zizmor.sh/audits/); [case() changelog](https://blog.github.com/changelog/2026-01-29-github-actions-smarter-editing-clearer-debugging-and-a-new-case-function/)).
- Verification: `zizmor` reports no `unsound-contains` or `unsound-ternary`. Fallback: `git ls-files -z WF | xargs -0 -r grep -n -E "contains\('|&& *('' *|0 *|false *|null *)\|\|"`.

**GHA-FLOW-22 (MUST)**: Keep every workflow clean of actionlint `expression` and `syntax-check` findings for context availability. Never reference `secrets` in `if:`: compute `HAS_X: ${{ secrets.X != '' }}` in job `env:` and test `env.HAS_X == 'true'`. Job-level `if:` sees only `github`, `needs`, `vars` and `inputs`. `hashFiles` works only in step keys. A `uses:` call job takes no `runs-on` and no `timeout-minutes`. Step outputs are read as `steps.<id>.outputs` (plural).
- Rationale: these are parse errors, or empty values that fail late. The plural typo `output` expands to an empty string inside `path:`, and files are silently not uploaded ([contexts availability](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)).
- Verification: `actionlint` prints no `[expression]` finding. `git ls-files -z WF | xargs -0 -r grep -n -E 'steps\.[A-Za-z0-9_-]+\.output[^s]'` prints nothing.

### YAML and filters

**GHA-FLOW-23 (MUST)**: Single-quote every `paths`, `branches` and `tags` pattern. Use `**` wherever depth is intended (`'release/**'`, `'**/*.md'`). Never combine `branches` with `branches-ignore`, or `paths` with `paths-ignore`, on one event: use `!` negation instead.
- Rationale: an unquoted leading `*`, `!` or `[` is a parse error that disables the whole workflow. `*` does not match `/`, so `'release/*'` silently misses `release/1.2/hotfix` ([filter cheat sheet](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#filter-pattern-cheat-sheet)).
- Verification: `actionlint` reports no `syntax-check` or `events` finding. `git ls-files -z WF | xargs -0 -r grep -n -E "^ *- +[*!\[]"` lists candidates: read each hit, because a `- *alias` item (allowed by GHA-FLOW-25) and a flow-list item also match. For depth, read every single-`*` pattern.

**GHA-FLOW-24 (MUST)**: Quote version-like scalars (`'3.10'`, `'22.10'`, `'1.20'`). Write scripts with `run: |`, never `run: >`. Quote or block any plain scalar that contains `: ` or ` #`.
- Rationale: YAML reads `3.10` as the float 3.1, and the matrix silently tests the wrong version. `>` folds lines into one command. `: ` breaks the parse. Only the last of these is caught by a linter (t12, t13, t20).
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E -- "(-version: *|^ *- +)[0-9]+\.[0-9]*0 *(#.*)?$|[[ ,][0-9]+\.[0-9]*0 *[],]|run: *>-?$"` prints nothing. It matches an unquoted two-part version ending in `0` as a `*-version:` value, a block-list item or a flow-list item under any key, and stays quiet on three-part versions such as `1.21.0` and `20.10.0`, which YAML keeps as strings. `actionlint` reports no "could not parse as YAML".

**GHA-FLOW-25 (SHOULD)**: Use YAML anchors and aliases in hand-written workflows only (supported since 2025-09-18). Never use merge keys `<<:` and never leave an anchor unused. A generator emits fully expanded YAML.
- Rationale: GitHub rejects `<<:` ([anchors changelog](https://blog.github.com/changelog/2025-09-18-actions-yaml-anchors-and-non-public-workflow-templates/); staff statements in [discussion 185877](https://github.com/orgs/community/discussions/185877)). grep-based checks and many tools do not resolve aliases.
- Verification: `git ls-files -z WF | xargs -0 -r grep -n -E '<<:'` prints nothing. `actionlint` reports no anchor `syntax-check` finding.

**GHA-FLOW-26 (CONSIDER)**: Parse workflow files in your own tooling with a YAML 1.2 loader (Go `yaml.v3`, `yq` v4, `ruamel.yaml`). Configure yamllint with `truthy: {check-keys: false}` rather than rewriting `on:` to `"on":`.
- Rationale: PyYAML, a 1.1 loader, reads `on` as `True` and `3.10` as 3.1 (measured, gha-expressions-yaml §7).
- Verification: `git ls-files -z '*.py' | xargs -0 -r grep -l -E 'yaml\.(safe_)?load'` lists files to read. Read each one that loads a workflow.

**GHA-FLOW-27 (MUST)**: Never delete, rename or downgrade a documented keyword, label or function to silence a stale linter. Add new runner labels under `self-hosted-runner.labels` in `.github/actionlint.yaml`. Record any other keyword rejection as a dated `ignore:` pattern. As of 2026-12, the affected names are `ubuntu-26.04`, `concurrency.queue`, `background`/`wait`, `cache-mode` and `$/`.
- Rationale: actionlint 1.7.12 (2026-03-30) is still the latest release. The `ubuntu-26.04` label fix (#742) has been closed since 2026-09-24 but is unreleased. In exemplar repositories, 85 % of actionlint findings come from tool staleness ([ghx] §8).
- Verification: diff review for removed keys. `git ls-files -z '.github/actionlint.yaml' '.github/actionlint.yml' | xargs -0 -r grep -n -E 'labels:|ignore:'` shows the documented exceptions.
- Ownership: the gate's versions and ordering live in `GHA-GATE`.

### Dated facts

| Fact | Value | URL | Source date |
|---|---|---|---|
| Job `timeout-minutes` default | 360 min; at timeout GitHub "automatically cancels" the job | https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | docs main, read 2026-12-11 |
| Hosted job and run caps | job 6 h; run 35 d; matrix 256 jobs; macOS concurrency 5 (Free/Pro/Team), 50 (Enterprise) | https://docs.github.com/en/actions/reference/limits | 2026-12 |
| `GITHUB_TOKEN` lifetime | ends with the job, at most 24 h | https://github.com/github/docs/blob/main/data/reusables/actions/github-token-expiration.md | 2026-12 |
| `ubuntu-slim` | container, 1 vCPU, 5 GB, jobs capped at 15 min, no Docker-in-Docker | https://docs.github.com/en/actions/reference/runners/github-hosted-runners | 2026-12 |
| `concurrency.queue` | `single` (default, 1 pending) or `max` (100 pending, FIFO); `max` with `cancel-in-progress: true` is a validation error; GA date not found | https://github.com/github/docs/blob/main/data/reusables/actions/actions-group-concurrency.md | docs main 2026-12 |
| `ubuntu-latest` | Ubuntu 26.04; rollout 2026-10-19 to 2026-11-19; README moved 2026-11-24 (PR 15381); larger runners still on 24.04 (#15505, open) | https://blog.github.com/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/ | 2026-09-17 / 2026-12-10 |
| `windows-latest` | Windows Server 2025 with VS 2026 (rollout 2026-06-08 to 06-15) | https://blog.github.com/changelog/2026-05-14-github-actions-upcoming-image-migrations/ | 2026-05-14 |
| `macos-latest` | macOS 26 arm64 (migration from 2026-06-15) | same | 2026-05-14 |
| `macos-14` | retired 2026-11-02 | https://github.com/actions/runner-images/issues/13518 | 2026-11 |
| `ubuntu-22.04` | retires 2027-04-17; brownouts 2027-03-23, 03-30, 04-06, 04-13 | https://github.com/actions/runner-images/issues/14254 | 2026-09-17 |
| `macos-15` | retires 2027-11-29; brownouts 2027-11-01 to 11-24 | https://github.com/actions/runner-images/issues/15456 | 2026-12 |
| Background steps | `background`/`wait`/`wait-all`/`cancel`/`parallel`; max 10 concurrent per job; not declarable inside a composite; GA date and minimum runner version not found | https://github.com/github/docs/blob/main/content/actions/reference/workflows-and-actions/workflow-syntax.md | docs main 2026-12 |
| `case()` expression function | added 2026-01-29; docs gate it to github.com and GHEC | https://blog.github.com/changelog/2026-01-29-github-actions-smarter-editing-clearer-debugging-and-a-new-case-function/ | 2026-01-29 |
| YAML anchors | supported since 2025-09-18; merge keys `<<:` unsupported | https://blog.github.com/changelog/2025-09-18-actions-yaml-anchors-and-non-public-workflow-templates/ | 2025-09-18 |
| Path-filter diff caps | push with over 1,000 commits, or a diff timeout: always runs; matches beyond the first 3,000 files: does not run (300 on GHES) | https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#git-diff-comparisons | 2026-12 |
| `GITHUB_TOKEN`-made PR | `pull_request` runs (`opened`, `synchronize`, `reopened`) are created but need approval by a write-access user; other token events start no run except `workflow_dispatch`, `repository_dispatch`; `workflow_dispatch` checks never satisfy a required check | https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | docs main, read 2026-12-11 |
| GitHub Actions app id for `integration_id` | 15368 (observed on `ocx-sh/website` ruleset `basic-gate`; not stated in docs) | https://docs.github.com/en/rest/repos/rules | observed 2026-12-11 |
| actionlint | latest v1.7.12 (2026-03-30); #742 (ubuntu-26.04 labels) closed 2026-09-24, unreleased; rejects `queue`, `background`, `cache-mode`, `$/`, `ubuntu-26.04` | https://github.com/rhysd/actionlint/releases | 2026-12-11 |
| zizmor | latest v1.33.1 (2026-11-22); `concurrency-limits` pedantic-only; flags a missing `concurrency` block or a block without `cancel-in-progress` (workflow and job level); ignores an explicit `cancel-in-progress: false` and reusable-only workflows | https://docs.zizmor.sh/audits/ | 2026-11-22 |
| WFX Phantom | forged required-check statuses via stolen tokens, 2026-11-10 to 11-12 | https://semgrep.dev/blog/2026/seconds-from-disaster-wfx-phantom-and-the-ci-pipeline-nobody-was-watching/ | 2026-11 |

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
| 12, 28 | **violated** | 409 of 522 core jobs (78 %) and 1,789 of 2,229 contrib jobs have no `timeout-minutes` (shape:118, :225). The audit does not split these by job class, so the rule-12 (publish, deploy, write-token) share is not counted. Mirror `test` legs run upstream binaries on the 360-minute default (posture:121). `website/.../verify-basic.yml` sets 0 timeouts across 4 `runs-on` jobs (rule 28). |
| 14 | satisfied | `fail-fast: false` on 88 of 91 core jobs and 300 of 300 contrib (shape:122). |
| 16 | **violated** | 435 of 522 core jobs float `ubuntu-latest`, including release jobs; 28 are pinned (shape:136). 8 jobs pin `ubuntu-22.04` without a 2027-04-17 retirement note. No canary on `-latest` exists. The existing `canary.yml` files are release canaries, not image canaries. |
| 18-21, 23-25 | satisfied | Fleet greps over 1,443 files found 0 hits for `contains('`, `&& '' \|\|`, `if: !`, `<<:`, unquoted version floats or `${{ }} &&` mixing. The 18 `.outcome` uses are all correct (gha-expressions-yaml §11). |
| 22 | **violated** | `grimoire-rs/grimoire/.github/workflows/release.yml:242` reads `steps.cargo-cyclonedx.output.paths`. The typo expands to empty, so the SBOMs are silently not uploaded. actionlint flags it today. |
| 27 | satisfied in spirit, gate red | The generated workflows keep `cache-mode`, which actionlint 1.7.12 rejects 9 times (shape:160, :224). The fleet gate then either fails or is ignored. The fix belongs in a dated actionlint `ignore:`, never in removing the key. |

New commitments for an adopter that matches the fleet:
- the image canary (16);
- app-bound required checks (03);
- the timeout table (12, 28);
- a concurrency group on every publish workflow (09).

## AI-agent failure modes

Ranked by how often each class bites, using fleet counts and planted-fixture results.

1. **Trusting implicit defaults.** The agent omits `timeout-minutes` (360 by default), writes a gate with no status function (skipped means green), writes `needs.x.result == 'failure'` without `!cancelled()` (implicit `success()`), relies on `fail-fast` defaulting to true, and believes `cancel-in-progress: false` queues every run. The fleet shows this most: 78 % of jobs have no timeout. **Check:** rules 12, 28, 01, 06, 14, 10. These are greps and count comparisons, because no linter flags any of them.
2. **Template copy across job classes.** The agent copies `cancel-in-progress: true` from a CI template onto a deploy, puts `if: always()` on every follow-up job including publishes (the mirror `push` job ×110), gives the caller and callee the same `${{ github.workflow }}` group, or uses `head_ref` with no fallback. **Check:** rules 09, 06, 11, 08. Read the job that each grep hit sits in.
3. **Stale-era knowledge.** The agent assumes `ubuntu-latest` means 22.04 or 24.04, writes retired labels (`macos-14`), invents `max-queued`, `queue: fifo` or `concurrency.max-pending`, does not know `case()`, `background` or anchors, and "fixes" actionlint errors on `queue`, `ubuntu-26.04` or `cache-mode` by deleting them. **Check:** rule 27 (diff review for removed keys), rule 16 grep, and the Dated facts table.
4. **Stringly-typed expressions.** The agent uses `if: ${{ needs.a.outputs.flag }}` (`'false'` is truthy), mixes `github.event.inputs` with typed `inputs`, uses `contains('a,b', x)`, writes `cond && '' || y`, tests `conclusion` instead of `outcome`, or writes `steps.x.output`. **Check:** rules 18 and 20 (greps, since neither linter catches them), rule 21 (zizmor), rule 22 (actionlint).
5. **Blindness to platform settings.** The agent adds `paths:` to a required workflow "to save minutes", requires matrix legs, renames the gate, forgets `merge_group`, expects a `GITHUB_TOKEN` PR to run CI or a dispatched run to satisfy a required check, or assumes the check name proves its source. **Check:** rules 04, 02, 05, 07 by grep, and rules 02, 03 by `gh api` against the ruleset.
6. **The YAML layer.** The agent writes `${{ }}` inside `if: |`, uses unquoted `**/*.md` or `!docs/x`, writes `python: [3.9, 3.10]`, folds a script with `run: >`, uses a `<<:` merge key, or rewrites `on:` as `"on":`. **Check:** actionlint `syntax-check` and `if-cond` for the parse failures; rules 23 and 24 greps for the silent ones (`*` depth, floats, `>`).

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

### Deserves another research round

- **gha-run-gates.** What does the check of a `!cancelled()` gate show after a manual cancel: Pending, skipped (green) or absent? This needs a live run on a scratch repository, which no wave-1 worker could do. The answer decides whether `!cancelled()` gates are fail-open. Rule 01 avoids the question for now.
- **gha-run-gates.** Is `paths:` silently ignored on `merge_group`? This is UNVERIFIED. Rule 04 forbids relying on it either way.
- **gha-concurrency-cost.** What are the GA dates, minimum runner versions and GHES availability for `concurrency.queue` and the background-step keywords? Both sit behind a docs feature gate (`actions-nga`). The same question applies to `case()` on GHES.
- **gha-concurrency-cost.** What does `-latest` resolve to on larger runners (#15505, open)?
- **gha-expressions-yaml.** Does `fromJSON('')` fail at evaluation on live GitHub? The dive's rule 22 was left out of the ruleset until this is known.
- **Deferred rows that this group feeds:**
  - `gha-schedule`: silent cron death and the 60-day disable; 150 fleet scheduled workflows.
  - `gha-generated-workflows`: 65 % of fleet workflow files are generated and skip lint.
  - `ci-diagnose-signals`: per-job conclusions versus the run conclusion (gha-run-gates rule 15).

## Sub-artifacts

- [gha-run-gates.md](ci-gha-workflow/gha-run-gates.md): `needs` and status functions, the aggregate gate (act experiment), path filters versus required checks, `merge_group`, `GITHUB_TOKEN` non-retrigger, app binding and WFX Phantom.
- [gha-concurrency-cost.md](ci-gha-workflow/gha-concurrency-cost.md): concurrency and `queue`, caller and callee groups, timeouts and caps, matrix semantics, runner labels with dated image facts, background steps, and actionlint and zizmor staleness.
- [gha-expressions-yaml.md](ci-gha-workflow/gha-expressions-yaml.md): coercion and truthiness, unsound `if:` forms, context availability, `outcome` versus `conclusion`, `case()`, YAML and filter-glob traps, anchors. Includes a 23-trap linter matrix on planted fixtures.

## Key sources

- https://docs.github.com/en/actions/reference/workflows-and-actions/expressions
- https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
- https://docs.github.com/en/actions/reference/workflows-and-actions/contexts
- https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks
- https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/troubleshooting-rules
- https://docs.github.com/en/rest/repos/rules
- https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue
- https://docs.github.com/en/actions/concepts/security/github_token
- https://github.com/github/docs/blob/main/data/reusables/actions/actions-group-concurrency.md
- https://docs.github.com/en/actions/reference/limits
- https://github.com/actions/runner-images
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
