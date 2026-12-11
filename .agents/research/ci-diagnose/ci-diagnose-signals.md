---
title: Diagnosing GitHub Actions runs - signals, logs, classification and re-run semantics
topic: ci-diagnose (GitHub half), input to the `ci-diagnose` skill (`references/github.md`)
agent: ci-diagnose-signals (wave 2 deep dive, CI program)
model: sonnet
date_researched: 2026-12-11
sources_count: 22
scope: >
  Covers classifying a red, skipped, stuck, slow or never-started GitHub Actions run from
  `status` / `conclusion` values, the `gh` and REST calls that retrieve the evidence, what a
  re-run re-executes, debug logging, and where `act` and actionlint stop. Evidence is 1,600 runs
  sampled read-only (5 fleet repos, 3 public exemplars). Does NOT cover GitLab (sibling dive
  `ci-diagnose-signals-gitlab`), run identity and trace context (route to
  `skills/telemetry-correlate/`), or fixing causes (owner rules named per row).
---

# Diagnosing GitHub Actions runs: signals, logs, classification, re-run semantics

Tool versions: gh 2.105.0 (2026-11-17), actionlint 1.7.12, act 0.2.99 (`~/.cache/research-lang/ci-tools/act/act`), docker present. All hosted-side facts "as of 2026-12-11".

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Status and conclusion vocabulary](#1-status-and-conclusion-vocabulary)
   2. [Retrieval commands](#2-retrieval-commands-and-their-traps)
   3. [Classification table](#3-classification-table)
   4. [What a re-run re-executes](#4-what-a-re-run-re-executes)
   5. [Measured conclusion distribution](#5-measured-conclusion-distribution-1600-runs)
   6. [One log per failure class](#6-one-log-per-failure-class)
   7. [Slow runs](#7-slow-runs)
   8. [Local reproduction: actionlint and act](#8-local-reproduction-actionlint-and-act)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Classify first by the pair (run `status`, run `conclusion`), then by whether the run has jobs: a run with zero jobs is `startup_failure` (file problem) or `action_required` (fork approval), never a test failure.
- `startup_failure` has no jobs and no logs: `gh run view --log-failed` answers `failed to get run log: log not found`; the only evidence is the workflow file at the run's SHA plus `actionlint`. Measured: cli/cli run 48474408068.
- `action_required` is a fork-approval hold: 0 jobs, conclusion `action_required`; only a write-access maintainer can approve; unapproved runs expire after 30 days and are marked failed.
- A run `skipped` means every job's `if:` was false, not that a check failed. It is 247 of 1,600 sampled runs (15%), 116 of 200 in one repo; never count it as red or as evidence of health.
- `gh run view <id> --log-failed` prints every failed job, including aggregator "gate" jobs; the real cause is the first `##[error]` line in the non-gate job. Measured: 2,423 lines from 4 jobs for one root cause on one line.
- Look for a job whose conclusion is `failure` but whose steps stop at `in_progress` with null conclusions: this is a lost runner ("The hosted runner lost communication with the server"), `--log-failed` says `log not found: <job id>`, and it is infrastructure.
- Annotations are the cheapest signal: `gh api repos/O/R/check-runs/<job id>/annotations` returned the exit code and the failing `task` line without a log download.
- A re-run keeps the same `GITHUB_SHA`, `GITHUB_REF` and the original actor's privileges; the workflow file is read at the original SHA (the docs page is silent on the file, see Finding 4).
- `gh run list` shows only the LATEST attempt's conclusion; a flake fixed by re-run hides in `attempt > 1` and `previous_attempt_url`. Use `gh run view <id> --attempt 1`.
- At most 50 re-runs per run, only within 30 days, never on a disabled workflow.
- `--failed` and `--job` re-run the dependencies of the selected job too; a re-run is one more observation of the same SHA, not a fix.
- A re-run passing proves nothing about the cause; it classifies the failure as nondeterministic. Quote both attempts' failing line before calling it a flake.
- Re-run with `--debug` (`gh run rerun <id> --failed --debug`) when the failed step's log is silent; it turns on runner diagnostic and step-debug logging for that attempt only.
- `act` reproduced a red step (`exit 3`), but ran a "succeeded" job for a typo'd context (`github.evnt.name`), and skipped an unknown runner label with a warning: it never emulates `startup_failure`.
- The docs disagree on the timeout conclusion ("terminated and fails" versus "cancelled"); no timeout occurred in 1,600 sampled runs. Treat the timed-out conclusion as NOT MEASURED; classify by duration equal to `timeout-minutes` plus the annotation text.
- Slow is a jobs-API question: `started_at - created_at` is queue time, `completed_at - started_at` run time, and `steps[].started_at/completed_at` locate the long step. One test job: 2,101 s, of which one step `Run task ci:test` took 2,066 s.
- Every diagnosis quotes: run id and attempt, head SHA, workflow file, job name and id, the first failing line verbatim, and the annotation or `log not found` text.

## Findings

### 1. Status and conclusion vocabulary

Run `status`: the REST list-runs filter accepts "`completed`, `action_required`, `cancelled`, `failure`, `neutral`, `skipped`, `stale`, `success`, `timed_out`, `in_progress`, `queued`, `requested`, `waiting`, `pending`" ([workflow-runs REST](https://docs.github.com/en/rest/actions/workflow-runs)). The page does not list `startup_failure`, yet the run object of cli/cli run 48474408068 returned `"conclusion":"startup_failure","status":"completed"` (`startup_failure.txt`). `gh run list --status` does list it: "{queued|completed|in_progress|requested|waiting|pending|action_required|cancelled|failure|neutral|skipped|stale|startup_failure|success|timed_out}" ([gh run list](https://cli.github.com/manual/gh_run_list)). Rely on the gh list, not the REST page.

Job `status`: `queued`, `in_progress`, `completed`, `waiting`, `requested`, `pending`. Job `conclusion`: `success`, `failure`, `neutral`, `cancelled`, `skipped`, `timed_out`, `action_required`, `null`. Step status is `queued|in_progress|completed`; the page lists no step conclusion enum ([workflow-jobs REST](https://docs.github.com/en/rest/actions/workflow-jobs)). Observed step conclusions in 217 failed/cancelled jobs: `failure`, `cancelled`, `null` (`jobs_scan.txt`).

Meanings (from docs and measurement):

| value | meaning | evidence |
|---|---|---|
| `pending` (run/job) | held by a concurrency group: "At most one job or workflow run can be `pending`"; a newer run cancels the older pending one ([concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)) | docs |
| `waiting` | awaiting environment approval; waits up to 30 days ([limits](https://docs.github.com/en/actions/reference/actions-limits)) | docs |
| `queued` | no runner has taken it yet | docs |
| `action_required` | fork PR run awaiting maintainer "Approve workflows to run"; unapproved for 30 days it expires and is marked failed ([approve runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/approve-runs-from-forks)) | measured: 8 runs, 0 jobs |
| `startup_failure` | run rejected before any job exists | measured, 0 jobs, no log |
| `skipped` (run) | all jobs skipped by `if:` or by a skipped/failed `needs` | measured |
| `cancelled` | concurrency cancel, manual cancel, 5-minute force cancel, or a limit | measured; see below |
| `stale` | listed in the filter; no sample and no definition on any page read: UNVERIFIED meaning | none |
| `neutral` | listed; none in 1,600 runs: UNVERIFIED in practice | none |

Step conclusion in expressions: `steps.<id>.outcome` is "the result of a completed step before continue-on-error is applied"; `conclusion` is "after continue-on-error is applied" ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)). `needs.<job_id>.result` is `success`, `failure`, `cancelled` or `skipped` (same page). "If a job fails or is skipped, all jobs that need it are skipped unless the jobs use a conditional expression" ([workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). Status functions: "A default status check of `success()` is applied unless you include one of these functions"; `always()` "returns `true`, even when canceled"; `cancelled()` "Returns `true` if the workflow was canceled" ([expressions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)).

### 2. Retrieval commands and their traps

All verbatim from [gh run view](https://cli.github.com/manual/gh_run_view): `gh run view [<run-id>]` with `-a/--attempt <uint>` ("The attempt number of the workflow run"), `-j/--job` ("View a specific job ID from a run"), `--log` ("View full log for either a run or specific job"), `--log-failed` ("View the log for any failed steps in a run or specific job"), `--exit-status`, `--json <fields>`, `-v/--verbose` ("Show job steps"). `gh run list` fields: "attempt, conclusion, createdAt, databaseId, displayTitle, event, headBranch, headSha, name, number, startedAt, status, updatedAt, url, workflowDatabaseId, workflowName", default `-L 20` ([gh run list](https://cli.github.com/manual/gh_run_list)). `gh run watch` polls (default 3 s), takes `--compact` and `--exit-status`, and "doesn't work with fine-grained personal access tokens, because those can't be granted the `checks:read` permission" ([gh run watch](https://cli.github.com/manual/gh_run_watch)).

Command ladder (each step cheaper than the next):

```bash
gh run list -R O/R -L 50 --json databaseId,workflowName,event,status,conclusion,attempt,headSha
gh run view <run> -R O/R                        # jobs, per-job conclusion; "likely failed because of a workflow file issue" for startup_failure
gh run view <run> -R O/R -v --attempt 1         # steps; attempt 1 survives a green re-run
gh api repos/O/R/actions/runs/<run>/attempts/1/jobs --jq '.jobs[]|{id,name,conclusion,runner_name}'
gh api repos/O/R/check-runs/<job id>/annotations --jq '.[]|{annotation_level,title,message}'
gh run view <run> -R O/R --attempt 1 --log-failed > evidence.log   # always to a file
```

Observed traps (all in `scratch/ci-diagnose-signals/`):

1. **`--log-failed` is a flood, and the step column is `UNKNOWN STEP`.** For ocx-sh/ocx-mirror run 46936336436 attempt 1: 2,423 lines from 4 jobs (`lint` 1,519, `Acceptance (shard-0-of-1)` 583, `Acceptance (merged)` 257, `basic-gate` 64), every line prefixed `<job>\tUNKNOWN STEP\t<timestamp>` (`lf_full.txt`; gh 2.105.0). The cause sat on 2 lines. Find it with `grep -n '##\[error\]' evidence.log`.
2. **The gate job is a symptom.** `basic-gate` printed `lint: failure ... repo: failure` then `##[error]Process completed with exit code 1.` The first error in a non-gate job is the cause.
3. **Exit code 201 is a task-runner wrapper**, not the program's code: `task: Failed to run task "grim:check": exit status 80` then `Process completed with exit code 201` (`lint_signal.txt`). Quote the inner `exit status`.
4. **`gh run list` reports only the latest attempt.** Run 46936336436 shows `conclusion: success`, `run_attempt: 2`, `previous_attempt_url: .../attempts/1`; attempt 1 was `failure` for the same `head_sha` (`flaky.txt`). A failure rate computed from `gh run list` undercounts re-run flakes.
5. **`--job` takes the API job id**, not the number in the browser URL; get it with `gh run view <run> --json jobs --jq '.jobs[] | {name, databaseId}'` ([gh run rerun](https://cli.github.com/manual/gh_run_rerun)).
6. **Log zip links expire**: `GET /repos/{o}/{r}/actions/runs/{id}/attempts/{n}/logs` returns a 302 whose link "expires after 1 minute" ([workflow-runs REST](https://docs.github.com/en/rest/actions/workflow-runs)). A partially re-run archive "only includes the jobs that were re-run" ([use workflow run logs](https://docs.github.com/en/actions/how-tos/monitor-workflows/use-workflow-run-logs)).
7. **For a skipped condition, read the log's `system.txt`**: download the archive, open `JOB-NAME/system.txt`, read the `Evaluating`, `Expanded` and `Result` lines; "The `Expanded` line shows the actual runtime values that were substituted into your `if` condition" ([troubleshoot workflows](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows)). `gh run view --log` did not need it for ordinary failures; NOT MEASURED for `system.txt` (a skipped job has `steps: 0` and no log in the sampled run 48468629121, so the condition must be read from the workflow file at the run SHA).
8. **Debug logging**: set `ACTIONS_RUNNER_DEBUG` and `ACTIONS_STEP_DEBUG` to `true` as secret or variable; "the value of the secret takes precedence over the variable"; any user who can run a workflow can enable both for a re-run, and the archive gains a `runner-diagnostic-logs` folder with the runner and worker process logs ([enable debug logging](https://docs.github.com/en/actions/how-tos/monitor-workflows/enable-debug-logging)). `::debug::` lines show only with step debug on ([workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands)).

### 3. Classification table

"Owner rule" names the catalog rule that, once violated, produces the symptom (rules in `.agents/research/ci-gha-workflow.md` and `ci-testing.md`).

| # | symptom | signal (observed or documented) | first command | likely owner rule |
|---|---|---|---|---|
| 1 | workflow never ran, no run listed | no run for the SHA; trigger filter, `paths` limited to first 3,000 files, merge conflict on `pull_request`, commit-message skip, default-branch-only events ([troubleshoot](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows), [events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)) | `gh run list -R O/R -c <sha> --all`, then `gh workflow list --all` | GHA-FLOW (triggers/filters) |
| 2 | workflow disabled | state `disabled_manually`, `disabled_inactivity`, `disabled_fork` ([workflows REST](https://docs.github.com/en/rest/actions/workflows)); no re-run possible while disabled ([re-run](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)) | `gh workflow list --all` | none (settings) |
| 3 | fork PR, nothing runs | run conclusion `action_required`, 0 jobs, `head_repository` differs (checkout run 47815618872) | `gh api repos/O/R/actions/runs/<id> --jq '{conclusion,head_repository:.head_repository.full_name}'` | policy, GHA-TRIG |
| 4 | YAML/schema error | `startup_failure`, 0 jobs, `log not found`; `gh run view` prints "likely failed because of a workflow file issue" | `actionlint <file>` at the run SHA | GHA-GATE (lint) |
| 5 | queued forever, unknown label | job `queued`, `runner_name: null`; lint says `label "x" is unknown` [runner-label]; hosted jobs have no documented queue limit, self-hosted "can be in the queue for 24 hours before it is automatically cancelled" ([limits](https://docs.github.com/en/actions/reference/actions-limits)) | `actionlint`; `gh api repos/O/R/actions/runs/<id>/jobs --jq '.jobs[]\|{name,status,labels,runner_name}'` | runner/label rule |
| 6 | queued, concurrency held | run `pending`; "At most one job or workflow run can be `pending`" and a stuck run "can continue blocking later runs in the same concurrency group" ([troubleshoot](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows)) | `gh run list -w <wf> -s in_progress` and `-s pending`; read the `concurrency.group` expression | GHA-FLOW-09 |
| 7 | waiting for review | job `waiting`; rejection "the workflow will fail" ([review deployments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments)) | `gh api repos/O/R/actions/runs/<id>/pending_deployments` (read) | environments rule |
| 8 | red step, exit code | job `failure`, step `failure`, annotation `Process completed with exit code N.` (ocx-mirror lint) | `gh api repos/O/R/check-runs/<job id>/annotations`, then `gh run view <id> --attempt N --log-failed > f.log; grep -n '##\[error\]' f.log` | owner of the tool |
| 9 | runner lost | job `failure`, a step stuck `in_progress` with null conclusions, annotation "The hosted runner lost communication with the server...", `log not found: <job id>` (ocx-mirror job 145586031229, 4,010 s) | same annotations call | infra: GHA-FLOW-12 caps the wait |
| 10 | timeout | duration equals `timeout-minutes`, annotation text on `exceeded the maximum execution time`; conclusion `cancelled` or `failure`: NOT MEASURED (docs disagree: "terminated and fails" versus "will get cancelled", [limits](https://docs.github.com/en/actions/reference/actions-limits)) | `gh api .../jobs --jq` compute `completed_at - started_at` | GHA-FLOW-12, -28 |
| 11 | cancelled by concurrency | run `cancelled`, a newer run of the same group exists, steps `cancelled`; uv: 26 of 200 | `gh run list -b <branch> -w <wf>`: is a later run `in_progress`? | GHA-FLOW-09 |
| 12 | cancelled by hand or 5-minute force cancel | "the server will forcibly terminate all jobs and steps marked for cancellation that are still running" after 5 minutes; SIGINT, 7500 ms, then SIGTERM ([workflow cancellation](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-cancellation)) | annotations, actor in `gh api .../runs/<id> --jq .triggering_actor.login` | GHA-FLOW-06 |
| 13 | skipped job | job `skipped`, `steps: 0` (grimoire run 48468629121); parent `needs` failed or `if:` false | read the job's `if:` at the run SHA; the `needs` results in the gate job's log | GHA-FLOW-06 |
| 14 | required check "Expected - Waiting for status to be reported" | required workflow skipped by path filter ("Avoid requiring workflows that can be skipped"); a check run created with `GITHUB_TOKEN` through the API can attach to an older suite; a job skipped by `if:` reports Success ([troubleshooting required checks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks)) | `gh pr checks <n>`; `gh run list -c <sha>` | GHA-FLOW-01 (gate job) |
| 15 | flaky | same `head_sha` fails attempt 1, passes attempt N (ocx-mirror 46936336436: `ghcr.io/...: registry authentication failed: Not authorized`) | `gh run view <id> --attempt 1 --log-failed` and `--attempt 2` | external dependency |
| 16 | slow | long `completed_at - started_at`, or large `started_at - created_at` | jobs API, see Finding 7 | GHA-FLOW (cache, matrix) |

### 4. What a re-run re-executes

Quoted from [re-run workflows and jobs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs):

- "Re-runs use the privileges of the actor who initially triggered the workflow."
- "The workflow will also use the same `GITHUB_SHA` (commit SHA) and `GITHUB_REF` (git ref)" of the original event.
- Limit: re-run "up to 30 days after its initial run"; "A workflow run can be re-run a maximum of 50 times" (also in [limits](https://docs.github.com/en/actions/reference/actions-limits)).
- "You can't re-run a workflow run, or any of its jobs, while the workflow is disabled."
- Failed-jobs re-run: "GitHub also re-runs the jobs that depend on them." `gh run rerun --failed` is "Rerun only failed jobs, including dependencies"; `--job` is "including dependencies"; `-d/--debug` is "Rerun with debug logging" ([gh run rerun](https://cli.github.com/manual/gh_run_rerun)).
- The page does NOT say whether the workflow file is read at the original SHA; the same-SHA statement implies it for push/pull_request events, but the sentence is not quoted. UNVERIFIED for edited-since workflows; the settling experiment (hosted, not allowed here): push a scratch branch workflow, edit the file on the branch tip, re-run attempt 1, read the log's workflow-file ref.

Measured effects:

- Attempt 2 of run 46936336436 kept `head_sha: 07ecf541...` and the same job set; only `lint` passed on a different runner (`GitHub Actions 1000101426` then `...1527`) (`flaky.txt`, `rerun_stats.txt`).
- `GET .../runs/{id}/jobs` defaults to `filter=latest`: "returns jobs from the most recent execution"; `filter=all` returns old executions ([workflow-jobs REST](https://docs.github.com/en/rest/actions/workflow-jobs)). The attempt-scoped path `.../attempts/{n}/jobs` is the reliable way to read attempt 1.
- Of 31 runs with `attempt > 1` across the 1,600 sampled runs: 23 ended `success`, 7 `failure`, 1 `cancelled`; 27 stopped at attempt 2, 3 at attempt 3, 1 at attempt 4 (`rerun_stats.txt`). That is 1.9% of runs. A re-run succeeded 74% of the time, so re-run is a cheap probe, and 26% of the time it is not a flake.

### 5. Measured conclusion distribution (1,600 runs)

Command: `gh run list -R <repo> -L 200 --json databaseId,workflowName,event,status,conclusion,attempt,createdAt,startedAt,updatedAt,headSha,displayTitle`, aggregated by `dist.py` (`dist.txt`). Read calls only. Conclusion is the latest attempt.

| repo | kind | success | failure | cancelled | skipped | action_required | startup_failure | window |
|---|---|---|---|---|---|---|---|---|
| ocx-sh/ocx | fleet | 109 | 3 | 1 | 87 | 0 | 0 | 2026-12-08..12-11 |
| ocx-sh/ocx-mirror | fleet | 182 | 18 | 0 | 0 | 0 | 0 | 2026-11-28..12-10 |
| grimoire-rs/grimoire | fleet | 75 | 9 | 0 | 116 | 0 | 0 | 2026-11-24..12-11 |
| ocx-sh/conventions | fleet | 167 | 33 | 0 | 0 | 0 | 0 | 2026-10-30..12-11 |
| ocx-sh/website | fleet | 175 | 9 | 2 | 14 | 0 | 0 | 2026-11-10..12-10 |
| actions/checkout | exemplar | 119 | 73 | 0 | 0 | 8 | 0 | 2026-09-14..12-07 |
| astral-sh/uv | exemplar | 111 | 42 | 26 | 21 | 0 | 0 | 2026-12-10..12-11 |
| cli/cli | exemplar | 185 | 5 | 0 | 9 | 0 | 1 | 2026-12-10..12-11 |
| total | | 1,123 | 192 | 29 | 247 | 8 | 1 | |

Readings:

- `skipped` is the second most common conclusion (15%). In ocx it is 49 `Discord Notifications` (`workflow_run`) + 24 (`deployment_status`) runs; in grimoire it is 93 `Claude Code` (`issues`) + 23 (`issue_comment`) runs whose single job has `if:` false. These runs are noise: filter them with `gh run list --json conclusion --jq 'map(select(.conclusion != "skipped"))'` before computing a pass rate.
- 33 of 200 conventions runs are `failure`, 32 of them `verify-deep` (scheduled and dispatched). A failure rate per repo is not meaningful without the workflow dimension.
- actions/checkout: 73 failures in 200 runs, concentrated on 3 days; `startup_failure` and `action_required` are rare (1 and 8) but have zero jobs and need different handling from the 192 red runs.
- `timed_out` as a run conclusion: 0 occurrences. No job in the 247 cancelled-job sample hit a `timeout-minutes` value: NOT MEASURED. Settling experiment: a scratch workflow on a scratch branch with `timeout-minutes: 1` and `sleep 120`, read `conclusion` of job and step.
- Cancelled run causes in the sample: uv (7 of 30 jobs cancelled in run 48772459713: sibling failure with fail-fast or concurrency), ocx run 48371911469 (4 Windows acceptance jobs cancelled after 407 s inside `Run Acceptance Tests`, attempt 2).

### 6. One log per failure class

Stored under `scratch/ci-diagnose-signals/`; commands read-only.

| class | repo, run | what the signal looks like |
|---|---|---|
| startup_failure | cli/cli 48474408068, `PR Triaging`, `pull_request_target` | `gh run view`: `X This run likely failed because of a workflow file issue.`; `--log-failed`: `failed to get run log: log not found`; `/jobs` `total_count` 0; check suite `{"conclusion":"startup_failure","status":"completed"}` (`startup_failure.txt`). The cause is not reported by the API: UNVERIFIED which defect it was; the file `.github/workflows/triage-pull-requests.yml` at the run SHA is the only lead. |
| action_required | actions/checkout 47815618872, fork `antoineco/actions-checkout` | `conclusion: action_required`, 0 jobs, `gh run view` shows the run with an empty JOBS list, `pending_deployments` returns `[]` (`action_required.txt`). 8 runs in 4 workflows from two PR pushes. |
| red step | ocx-mirror 46936336436 attempt 1, job `lint` | step `Run task lock:check` `failure`, later steps `-` (skipped); annotation `Task 'lock:check' failed` / `task: Failed to run task "grim:check": exit status 80`; log line `registry authentication failed: Not authorized: url https://ghcr.io/v2/...` (`annotations.txt`, `lint_signal.txt`) |
| flaky | same run, attempt 2 | `lint` passed in 9m33s on a different runner; same SHA (`flaky.txt`) |
| runner lost | ocx-mirror 47491804621, job 145586031229 | step `Build` `in_progress` with null conclusion, 4,010 s, annotation "The hosted runner lost communication with the server. Anything in your workflow that terminates the runner process, starves it for CPU/Memory, or blocks its network access can cause this error."; `--log-failed` says `log not found` (`lost_runner.txt`) |
| skipped | grimoire 48468629121, job `claude` | `conclusion: skipped`, `steps: 0`, `runner_name: null` (`skipped_cancelled.txt`) |
| cancelled | uv 48772459713 | jobs: 22 success, 7 cancelled, 1 skipped; one `X review \| security` after 2m46s (`skipped_cancelled.txt`) |

### 7. Slow runs

Jobs API fields: `created_at`, `started_at`, `completed_at`, `runner_name`, `labels`, per-step `started_at`/`completed_at` ([workflow-jobs REST](https://docs.github.com/en/rest/actions/workflow-jobs)). Queue time is `started_at - created_at`; run time is `completed_at - started_at`.

```bash
gh api repos/O/R/actions/runs/<id>/attempts/1/jobs --jq '.jobs[]|[.name,.created_at,.started_at,.completed_at,.labels[0]]|@tsv'
```

Observed (run 46936336436 attempt 1, `slow_jobs.txt`): queue 2-3 s for all 11 jobs; run time `test` 2,101 s, `build` 905 s, `lint` 575 s, `Acceptance (Bazel)` 502 s; inside `test` the step `Run task ci:test` took 2,066 s and the next longest step 13 s. So: queue was not the problem; one step was. Cache misses are NOT measured here: the signal is a step log line (for `actions/cache`, "Cache not found for input keys") and the step's duration; a hosted check would grep `--log` for it. A job with `runner_name: null` and `status: queued` for minutes is a queue problem (row 5), not slow code.

### 8. Local reproduction: actionlint and act

Fixtures (planted wrong, kept): `scratch/ci-diagnose-signals/fixtures/.github/workflows/s1..s7`. Outputs: `actionlint_out.txt`, `act_out.txt`.

| fixture | defect | actionlint 1.7.12 | act 0.2.99 |
|---|---|---|---|
| s1 | `stepz:` instead of `steps:` | 2 errors: `"steps" section is missing in job "a" [syntax-check]` and `unexpected key "stepz" for "job" section` | `Error: workflow is not valid ... Unknown Property stepz` (schema check) |
| s2 | `needs: [ghost]` | `job "a" needs job "ghost" which does not exist in this workflow [job-needs]` | `unable to build dependency graph`, `Could not find any stages to run` |
| s3 | `${{ github.evnt.name }}`, `matrix` without strategy | `property "evnt" is not defined in object type {...} [expression]`, `property "os" is not defined in object type {} [expression]` | ran `Job succeeded`, printed an empty string |
| s4/s5 | caller passes `nope`, omits required `real` (run at a git root) | `input "real" is required by "./.github/workflows/s5-callee.yml" reusable workflow [workflow-call]`; `input "nope" is not defined` | not run |
| s6 | `runs-on: ubuntu-24.04-armm` | `label "ubuntu-24.04-armm" is unknown ... [runner-label]` | `Skipping unsupported platform -- Try running with -P ubuntu-24.04-armm=...` (job not run, exit looks clean) |
| s7 | step `exit 3` then `always()` step | clean (exit 0) | step `exit status 3`, `if: always()` step ran, `Job failed`; correct |

Facts: actionlint resolves a local reusable `uses: ./...` from the git root, so run it at the repository root (from a subdirectory of a worktree it reported `could not read reusable workflow file ... no such file or directory [workflow-call]`). Which of s1-s4 hosted GitHub turns into `startup_failure` is UNVERIFIED (hosted run needed; the brief forbids pushing). Evidence for which defects do: the sibling research [GHA-GATE-13] and the cli/cli sample show the class exists, not its cause. Settling experiment: push each fixture to a scratch branch of a throwaway repo, read `conclusion` and `jobs total_count`.

What `act` cannot reproduce (GHA-GATE-13): `permissions`, `GITHUB_TOKEN` scope, OIDC, `concurrency` (including `pending` and cancel-in-progress), `timeout-minutes` (s7 sets it to 1 and act did not enforce it in a 10 ms run: NOT MEASURED with a long sleep), `continue-on-error`, environment secrets and approval, runner-image tooling, `startup_failure` itself, fork approval, lost runners, hosted queueing. The act run above also executed on the host (`-P ubuntu-latest=-self-hosted`), not in an Ubuntu 24.04 image.

## Normative guidance candidates

Rule ids are proposals for the `ci-diagnose` skill; they reference existing catalog ids where the cause is owned elsewhere.

1. **DIAG-GHA-01: Classify by (status, conclusion, job count) before opening any log.** Rationale: zero-job runs (`startup_failure`, `action_required`) have no log; the log ladder wastes minutes. Verify: the diagnosis names status, conclusion and `.jobs | length` (`gh api repos/O/R/actions/runs/<id>/jobs --jq .total_count`).
2. **DIAG-GHA-02: For `startup_failure`, run `actionlint` on the workflow file at the run's SHA and quote its first error; never claim a cause without it.** Rationale: API gives no reason (`log not found`, 0 jobs). Verify: a quoted `[syntax-check]`, `[job-needs]`, `[workflow-call]` or `[runner-label]` line, or the sentence "cause not determinable from the API".
3. **DIAG-GHA-03: For `action_required`, do not re-run and do not push a fix; the action is a maintainer approval.** Rationale: re-run is also blocked for unapproved fork runs and the run expires at 30 days. Verify: diagnosis cites `head_repository` differing from the repo.
4. **DIAG-GHA-04: Retrieve evidence in this order: annotations, `gh run view <id> -v`, `--log-failed` redirected to a file, then grep `##\[error\]`.** Rationale: `--log-failed` returned 2,423 lines for a 2-line cause. Verify: reviewer greps the transcript for `--log-failed` without a redirect or `grep`/`head`.
5. **DIAG-GHA-05: Skip the aggregator job; the cause is the first `##[error]` in a non-gate job.** Rationale: gate jobs only echo `needs.*.result`. Verify: the quoted line comes from a job that is not the gate named in GHA-FLOW-01.
6. **DIAG-GHA-06: Quote the inner exit status, not a task-runner wrapper code.** Rationale: `Process completed with exit code 201` wrapped `exit status 80`. Verify: the quote includes the tool's own message line.
7. **DIAG-GHA-07: A job with a failed conclusion, an `in_progress` step with null conclusion, and the annotation "lost communication with the server" is infrastructure; re-run once, then investigate memory or runner pressure.** Rationale: no log exists. Verify: the annotation text is quoted.
8. **DIAG-GHA-08: Read attempt 1 explicitly (`--attempt 1`, `.../attempts/1/jobs`) whenever `attempt > 1` or `previous_attempt_url` is not null.** Rationale: `gh run list` and `filter=latest` show only the last attempt. Verify: both attempts' conclusions appear in the diagnosis.
9. **DIAG-GHA-09: A re-run is evidence only when the SHA is unchanged and both attempts' first failing lines are quoted; a pass on re-run classifies "nondeterministic", never "fixed".** Rationale: re-run keeps `GITHUB_SHA`/`GITHUB_REF`, so the same code passing is the flake signature, and 26% of re-runs in the sample did not pass. Verify: `head_sha` equal for both attempts (`gh api .../attempts/N --jq .head_sha`).
10. **DIAG-GHA-10: Re-run an infrastructure-class failure (network, registry, lost runner, runner image) at most once per job per SHA, with `gh run rerun <id> --failed`; a second red is a real failure.** Rationale: matches the standing CI delegation; `--failed` re-runs dependents too. Verify: `gh run list -c <sha> --json attempt` shows attempt <= 2 for that job.
11. **DIAG-GHA-11: Never re-run to "get a green" on a deterministic failure (exit code, lint, test assertion).** Rationale: hides the defect; a re-run reuses the same SHA. Verify: the diagnosis names a non-deterministic signal (auth, 5xx, lost runner, cache restore) for every re-run.
12. **DIAG-GHA-12: Re-run with `--debug` only when a step fails silently (no error line); remember it applies to that attempt only, requires write-level trigger access, and may print more of the environment.** Rationale: debug logs include runner diagnostics; secrets are still masked. Verify: command line contains `--debug` with a stated reason.
13. **DIAG-GHA-13: Count skipped runs separately: never compute a pass rate over runs with `conclusion` `skipped`.** Rationale: 15% of sampled runs were skipped placeholders (116 of 200 in one repo). Verify: jq filter excludes `skipped`.
14. **DIAG-GHA-14: For a skipped job, quote the `if:` and the `needs.*.result` values; if the log has `system.txt`, quote the `Expanded` line.** Rationale: only the expanded condition shows why. Verify: diagnosis cites file:line of the `if:`.
15. **DIAG-GHA-15: For a never-started run, check in order: `gh run list -c <sha> --all` (no run), `gh workflow list --all` (disabled), fork `action_required`, `actionlint`.** Rationale: each has a distinct cheap signal. Verify: the four checks appear in order.
16. **DIAG-GHA-16: Treat the timeout conclusion as unknown until measured: identify a timeout by duration equal to `timeout-minutes` (or 360 min on hosted) plus the annotation text, not by `conclusion == "timed_out"`.** Rationale: docs disagree; 0 timeouts in 1,600 runs. Verify: diagnosis shows `completed_at - started_at` and the configured value (GHA-FLOW-12).
17. **DIAG-GHA-17: For slow runs, quote queue time, run time and the longest step from `jobs` API timestamps.** Rationale: distinguishes capacity (queue) from workload. Verify: three numbers in the diagnosis.
18. **DIAG-GHA-18: `act` results never satisfy a hosted claim about `permissions`, `GITHUB_TOKEN`, OIDC, `concurrency`, `timeout-minutes`, `continue-on-error`, environments or runner tooling.** Rationale: GHA-GATE-13; act ran a typo'd context green and did not enforce timeouts. Verify: a hosted run id on the same SHA appears for any such claim.
19. **DIAG-GHA-19: Run `actionlint` at the repository root before `act`.** Rationale: actionlint caught all six static defects (s1-s6); act caught two (s1, s2) and warned on one; local `uses: ./` resolves from the git root. Verify: `actionlint` exit status in the transcript before any `act` call.
20. **DIAG-GHA-20: Minimum evidence block: run id, attempt, `head_sha`, workflow file, job name and id, first failing line verbatim, annotation or `log not found` text, and the re-run history.** Rationale: lets the next reader verify without a re-fetch. Verify: reviewer checks that all eight items are present; route run identity and trace correlation to `skills/telemetry-correlate/`.
21. **DIAG-GHA-21: Reproduce locally only when the cause is a lintable file defect or a tool-level step failure that does not depend on the hosted environment; otherwise reproduce on a hosted scratch branch.** Rationale: the reproduction order is lint, `act`, hosted debug re-run, hosted scratch branch (GHA-GATE-13). Verify: the diagnosis states which step of the ladder reproduced it.
22. **DIAG-GHA-22: Diagnose with read-only calls: `gh run view/list/watch`, `gh api` GET. Never `rerun`, `cancel`, `workflow run` or `PUT/POST/DELETE` without the owner's grant.** Rationale: diagnosis must not change the evidence (the 50-re-run cap and attempt numbering). Verify: `git ls-files -z .github | xargs -0 -r grep -E 'gh run (rerun|cancel)'` finds none in diagnosis scripts; transcript review for `-X POST|PUT|DELETE`.

## AI-agent angle

| characteristic mistake | cause | smallest check |
|---|---|---|
| Reads `gh run list` conclusion `success` as "never failed" | list shows the latest attempt only | compare `attempt` and `previous_attempt_url` |
| Calls `gh run view <id> --log-failed` unfiltered and pastes the thousands of lines, or treats the gate job as the cause | flood; gate echoes `needs` results | `grep -n '##\[error\]'` and ignore the gate job |
| Calls a re-run "the fix" or loops `gh run rerun` until green | re-run reuses the SHA; hides deterministic defects; 50 cap | `head_sha` equal across attempts, attempt <= 2 for infrastructure |
| Searches the log for a `startup_failure` | run has 0 jobs, `log not found` | `.jobs | length == 0` then `actionlint` |
| Calls `skipped` "passed" or "failed" | it means no job ran | read the `if:` |
| Expects `conclusion: timed_out` for a timeout | docs and measurements do not support it | duration versus `timeout-minutes` |
| Passes `--job` the number from the browser URL | wrong id (404) | use `databaseId` from `--json jobs` |
| Trusts `act` green as proof the workflow is valid or secure | act ran `github.evnt.name` as an empty string and ignores `timeout-minutes`, `concurrency`, `permissions` | `actionlint` exit 0 plus a hosted run id |
| Uses removed or invented flags (`gh run view --log-failed --step`, `gh run logs`) | not in the manual | `gh run view --help` equals the manual's flag list |
| Treats `Process completed with exit code 201` as the program's own exit code | task-runner wrapper | quote the inner `exit status` |
| Assumes REST `status=startup_failure` is a valid filter | missing from the REST page, present in gh | use `gh run list --status startup_failure` |

## Contested / evolving

- Timeout conclusion: [limits](https://docs.github.com/en/actions/reference/actions-limits) says both "terminated and fails" and "the workflow/job will get cancelled"; the sampled data has no timeout. Not settled; settle with one scratch-branch run.
- `startup_failure` documentation: none found on docs.github.com in this dive; community and blog posts attribute it to invalid YAML, unknown keys, bad expressions, billing, or platform incidents ([status incident](https://www.githubstatus.com/incidents/mrpx4trfk45z), [community thread](https://github.community/t/startup-failure/157012)). Treat all causes as UNVERIFIED unless actionlint or the incident page confirms one.
- `gh run watch` and `gh event listen`: the manual now points at `gh event listen` (event `com.github.pull_request.check_suite.status.changed.v1`) for waiting without polling; first-seen date UNVERIFIED, no adoption data. Poll with `gh run watch --exit-status --compact` until then.
- Workflow `queue: max` for concurrency appears in workflow syntax ("The combination of `queue: max` and `cancel-in-progress: true` is not allowed") and changes what `pending` runs mean (older pending runs may no longer be cancelled); not measured here, not owned by this dive ([workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)).
- The REST docs page `workflow-runs` lists no `startup_failure` filter value while gh does; the gh list is newer. Trending toward more filter values.
- Usage endpoints (`/timing`, workflows usage) are "in the process of closing down" ([workflows REST](https://docs.github.com/en/rest/actions/workflows)); use jobs timestamps (Finding 7).

## Sources

| URL | what it is | date/era | why worth reading |
|---|---|---|---|
| https://cli.github.com/manual/gh_run_view | gh manual, primary | gh 2.105 (2026-11) | `--log-failed`, `--attempt`, `--job` definitions |
| https://cli.github.com/manual/gh_run_list | gh manual, primary | 2026-11 | status filter values incl. `startup_failure`, JSON fields |
| https://cli.github.com/manual/gh_run_rerun | gh manual, primary | 2026-11 | `--failed`, `--job` including dependencies, `--debug` |
| https://cli.github.com/manual/gh_run_watch | gh manual, primary | 2026-11 | polling, token caveat, `gh event listen` |
| https://docs.github.com/en/rest/actions/workflow-runs | REST reference, primary | 2026-12 | status values, attempts logs 302, rerun-failed-jobs |
| https://docs.github.com/en/rest/actions/workflow-jobs | REST reference, primary | 2026-12 | job and step status/conclusion, `filter`, timestamps |
| https://docs.github.com/en/rest/actions/workflows | REST reference, primary | 2026-12 | workflow `state` values; usage endpoint closing |
| https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs | docs how-to, primary | 2026-12 | same SHA/REF, actor privileges, 30 days, 50 re-runs |
| https://docs.github.com/en/actions/how-tos/monitor-workflows/enable-debug-logging | docs how-to, primary | 2026-12 | debug variables, secret precedence, diagnostic archive |
| https://docs.github.com/en/actions/how-tos/troubleshoot-workflows | docs how-to, primary | 2026-12 | not-triggered causes, `system.txt` Expanded line, stuck runs |
| https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks | docs, primary | 2026-12 | required check "Expected" causes |
| https://docs.github.com/en/actions/reference/actions-limits | docs reference, primary | 2026-12 | 6 h / 5 d / 24 h / 35 d / 50 re-runs / 256 matrix |
| https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency | docs how-to, primary | 2026-12 | `pending`, cancellation of pending |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-cancellation | docs reference, primary | 2026-12 | SIGINT 7500 ms, 5-minute force cancel |
| https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | docs reference, primary | 2026-12 | `needs.*.result`, `steps.*.outcome` vs `conclusion` |
| https://docs.github.com/en/actions/reference/workflows-and-actions/expressions | docs reference, primary | 2026-12 | status functions, default `success()` |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | docs reference, primary | 2026-12 | needs skip rule, `queue: max` |
| https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | docs reference, primary | 2026-12 | default-branch-only events, merge conflicts, `GITHUB_TOKEN` events |
| https://docs.github.com/en/actions/how-tos/manage-workflow-runs/approve-runs-from-forks | docs how-to, primary | 2026-12 | fork approval, 30-day expiry |
| https://docs.github.com/en/actions/how-tos/monitor-workflows/use-workflow-run-logs | docs how-to, primary | 2026-12 | log archive, partial re-run archive |
| https://github.community/t/startup-failure/157012 | community thread (secondary) | 2020s | reported `startup_failure` causes, unverified |
| https://www.githubstatus.com/incidents/mrpx4trfk45z | GitHub status incident (secondary) | 2020s | platform-side start failures exist |

Experiments and raw evidence: `.agents/research/ci-diagnose/scratch/ci-diagnose-signals/` (`runs_*.json`, `dist.txt`, `jobs_scan.txt`, `lf_full.txt`, `fixtures/`, `actionlint_out.txt`, `act_out.txt`).
