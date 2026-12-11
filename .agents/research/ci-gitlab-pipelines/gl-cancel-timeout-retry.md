---
title: "GitLab cancel, deploy safety, timeout and retry: interruptible, auto_cancel, resource_group, timeout, retry:when (as of 2026-12)"
topic: ci-gitlab-pipelines
agent: gl-cancel-timeout-retry (wave 2 deep dive)
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 16
scope: |
  Covers which keywords cancel superseded work without cancelling a deploy half way, how `resource_group` queues and interacts with auto-cancel and the GL-FLOW-03 modes, which timeout wins, and which `retry:when` values are safe. Measured on a throwaway GitLab CE 19.6.3 plus runner 19.6.0 (docker executor); everything not run there is marked UNVERIFIED or NOT MEASURED.
  Not covered: downstream pipelines (`trigger`), merge trains, Premium-only features (protected environments, approval), runner autoscaler timeouts, GitLab.com shared-runner limits (19.7 as of 2026-12, never touched).
---

# GitLab cancel, deploy safety, timeout and retry (as of 2026-12)

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Method and versions](#1-method-and-versions)
   2. [Defaults, settled](#2-defaults-settled)
   3. [Auto-cancel experiments A, B, C, I](#3-auto-cancel-experiments)
   4. [resource_group, queueing and process modes](#4-resource_group-queueing-and-process-modes)
   5. [resource_group versus the GL-FLOW-03 modes (D, E2)](#5-resource_group-versus-the-gl-flow-03-modes)
   6. [Timeout precedence (F)](#6-timeout-precedence)
   7. [retry: what matches what (G)](#7-retry-what-matches-what)
   8. [Deprecations: confirmed and corrected](#8-deprecations-confirmed-and-corrected)
   9. [What gitlab-ci-local ignores](#9-what-gitlab-ci-local-ignores)
   10. [on_job_failure](#10-on_job_failure)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Not measured](#not-measured)
7. [Sources](#sources)

## Summary

- `interruptible` defaults to `false`; `workflow:auto_cancel:on_new_commit` defaults to `conservative`. Both measured on 19.6.3: a job with no `interruptible:` that had started was never cancelled by a newer commit.
- Under `conservative`, one started non-interruptible job freezes the whole pipeline: its remaining interruptible jobs run to the end. Measured (experiment A): superseded pipeline finished every job.
- Under `conservative`, a pipeline whose non-interruptible job has NOT started is cancelled whole, including a queued deploy. Measured (C, H): deploy ended `canceled` without ever running.
- Under `on_new_commit: interruptible`, only `interruptible: true` jobs are cancelled and a started deploy runs to success. Measured (B). It also cancels the interruptible jobs that follow a started deploy, such as a post-deploy smoke test.
- Prescribe `conservative`, written out, plus `default: interruptible: true` for CI jobs and an explicit `interruptible: false` on every deploy-class job. `conservative` keeps the deploy safe even if a later job is mislabelled.
- `resource_group` serialises; it never cancels. Cancelling comes only from auto-cancel. With `conservative` on one ref the queue holds at most one waiting deploy: four commits 4 s apart gave 2 deploys (first and last), 3 pipelines cancelled (H).
- Process modes (`unordered`, `oldest_first`, `newest_first`, `newest_ready_first`) are set only through the REST API, not YAML. With auto-cancel on one ref the mode barely matters; use `oldest_first` for tag or release deploys, where no version may be skipped.
- Rules that let both a push and an MR pipeline exist run the deploy twice for one SHA, serialised by the group (D). The GL-FLOW-03 block gives one pipeline per commit (E2). Add a default-branch or tag `rules:` guard to every deploy job anyway: an MR pipeline otherwise deploys MR code (E2 MR pipelines ran deploy).
- Timeout: effective limit is `min(runner maximum_timeout, job timeout if set else project timeout)`. A job `timeout` BEATS a shorter project timeout (job with 70 s ran 71 s under a 40 s project timeout); a runner `maximum_timeout` caps both (F).
- Project timeout: default 60 min, minimum 10 min, maximum below one month; runner `maximum_timeout` minimum 600 s. Pending jobs are dropped after 24 h; a job silent for 1 h is dropped (docs).
- A runner-detected timeout on runner 19.6.0 records `failure_reason: job_execution_timeout`, NOT `server_timeout_running` (G, F). The 19.0 split only renamed server-side enforcement.
- Consequence: `retry:when: [server_timeout_running]` did NOT retry a runner-detected timeout; `job_execution_timeout` did. Do not retry timeouts at all.
- `retry: N` retries every failure type: `exit 1` ran 3 times with `retry: 2`, 3 times with `when: script_failure`. A bad image tag (`runner_configuration_error`) was retried by bare `retry: 1` and not by `when: runner_system_failure`.
- Allow-list for `retry:when`: `runner_system_failure`, `runner_interrupted`, `runner_external_dependency_failure`, `scheduler_failure`, `api_failure`; `max` 1 or 2; never on deploy jobs. No value outside the list matches a test failure; none of the five could be provoked locally (UNVERIFIED positive match).
- `stuck_or_timeout_failure` and `job_execution_timeout` are deprecated in 19.1, removal in 20.0 (confirmed); the CI Lint API returns a non-blocking warning for them (measured). No `interruptible` or `resource_group` deprecation exists on the deprecations page.
- `retry: 3` and unknown `when` values are rejected by CI Lint (`retry config must be less than or equal to 2`, `retry when contains unknown values`), so `max` above 2 is a lint error.
- gitlab-ci-local 4.78.0 ignores `timeout` (ran 20 s under `timeout: 5 seconds`) and `retry` (one attempt); extends GL-GATE-11.

## Findings

### 1. Method and versions

- Instance: `gitlab/gitlab-ce:19.6.3-ce.0`, digest `sha256:e77539eb7fdda954ae9abee29c893656b3e9978e123765bab4c409e742a1bc1e`, latest 19.6 tag on Docker Hub on 2026-12-11 ([tags](https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=25&name=19.), fetched). Runner `gitlab/gitlab-runner:v19.6.0`, digest `sha256:fb454a097fd26ea329b0234d6d82b53ae25f672bd625c278eaaee683a00f2507`, docker executor, `--docker-network-mode ci-w2-gl-cancel-timeout-retry`, `concurrent = 24`. `GET /api/v4/version` returned `19.6.3`. Healthy about 6 minutes after start (`--memory 6g --shm-size 256m`, `puma['worker_processes']=0`, `sidekiq['concurrency']=5`, `prometheus_monitoring['enable']=false`). Image `alpine:3.20`.
- Commits were created through `POST /projects/1/repository/commits` (source `push`), two to four seconds apart; state read from `GET /projects/1/pipelines/:id/jobs?include_retried=true`. Scripts, fixtures and raw logs: `.agents/research/ci-gitlab-pipelines/scratch/gl-cancel-timeout-retry/` (`drv.py`, `expABC.py`, `expDGH.py`, `expE2.py`, `expF.py`, `expIJ.py`, `fixture/`, `out-*.log`, `pipelines-all.txt`).
- The instance carries the 19.6 line; GitLab.com runs 19.7 (per brief). Docs below were read from the raw source of `docs.gitlab.com` at `master` (next release, 19.7 era, read 2026-12-11), so a statement can describe 19.7 behaviour that 19.6.3 lacks. Where a measurement contradicts docs, the measurement is stated as 19.6.3.
- Instance, runner, volumes and network were removed afterwards. Three anonymous volumes of another session may remain; none of mine does.

### 2. Defaults, settled

| Question | Answer | Evidence |
|---|---|---|
| `interruptible` default | `false` | docs: "`true` or `false` (default)" ([yaml](https://docs.gitlab.com/ci/yaml/#interruptible)); measured I: `plain` job without the keyword, started, not cancelled by the next commit |
| `workflow:auto_cancel:on_new_commit` default | `conservative` | docs: "`conservative`: Cancel the pipeline, but only if no jobs with `interruptible: false` have started yet. Default when not defined." ([yaml](https://docs.gitlab.com/ci/yaml/#workflowauto_cancelon_new_commit)); measured A (no `workflow:auto_cancel` effect differs from written `conservative`) |
| `on_new_commit` values | `conservative`, `interruptible`, `none` | same |
| `on_job_failure` values | `all`, `none`; default `none` | [yaml](https://docs.gitlab.com/ci/yaml/#workflowauto_cancelon_job_failure); measured J |
| Project "Auto-cancel redundant pipelines" | `auto_cancel_pending_pipelines: enabled` on a new 19.6.3 project | `GET /projects/1`; docs [settings](https://docs.gitlab.com/ci/pipelines/settings/#auto-cancel-redundant-pipelines). `interruptible` "has no effect" when the feature is disabled |
| Does a started non-interruptible job block cancel for the whole pipeline? | Yes, under `conservative` | docs: "After a job with `interruptible: false` starts, the entire pipeline is no longer considered interruptible."; measured A |
| A job that has not started | counts as `interruptible: true` under `conservative` | docs: "A job that has not started yet is always considered `interruptible: true`, regardless of the job's configuration."; measured C |
| Pipeline rerun for the same commit | keyword has no effect | docs `interruptible` |

Documented, not measured: an optional manual `interruptible: false` job in the first stage lets a human pin a pipeline against auto-cancel (docs `interruptible`, Additional details). A trigger job's `interruptible` has no effect under `conservative` (same).

### 3. Auto-cancel experiments

Fixture (`fixture/.gitlab-ci.yml`): `workflow:` push-only rules; `unit` (`interruptible: true`, `sleep 90`); `slow` (`timeout: 1 minute 10 seconds`, sleeps 200, `allow_failure`); `retry-allow` and `retry-bare` (exit 1); `deploy` (`interruptible: false`, `needs: []`, `resource_group: prod-<x>`, sleep 120). Commit 1 pushed, wait until `deploy` is `running`, commit 2 pushed. Output: `out-A.log`, `out-B.log`, `out-C.log`.

**A: `on_new_commit: conservative`, deploy running when commit 2 lands.** At T+25 s:

```text
P1 (c1) running   unit running, slow running, deploy running
P4 (c2) running   unit pending, ..., deploy waiting_for_resource
```

T+260 s: P1 `success` (unit success 103 s, deploy success), P4 `success`, both deploys ran, one after the other. P1 was not cancelled although `unit` and `slow` are interruptible: the started deploy froze the pipeline. Cost: the superseded pipeline's full test run.

**B: `on_new_commit: interruptible`.** Same push timing. T+260 s:

```text
P3 (c1) canceled  unit canceled (65 s), slow canceled, retry-bare(retry attempt) canceled,
                  deploy success (129 s)      <- not interrupted
P6 (c2) success   deploy waited (waiting_for_resource) then ran
```

The deploy finished although the pipeline status reads `canceled`. A job that follows the deploy and is `interruptible: true` would be cancelled here; under `conservative` it would not.

**C: `conservative`, deploy in a later stage (not started when commit 2 lands).** P2 (c1): `unit canceled`, `slow canceled`, `deploy canceled` with 0 s, never started. P5 (c2) ran everything. So a deploy that is merely queued costs nothing: the whole old pipeline is cancelled.

**I: default `interruptible` (keyword absent).** `plain` job, `sleep 45`; commit 2 sent while it ran: P33 stayed `running` and ended `success` (`out-IJ.log`). Confirms the `false` default.

Correct versus incorrect:

```yaml
# WRONG: deploy inherits the default; if `default:` sets interruptible: true it is cancellable.
default:
  interruptible: true
deploy:
  script: ./deploy.sh
  resource_group: production
```

```yaml
# RIGHT
workflow:
  auto_cancel:
    on_new_commit: conservative
default:
  interruptible: true
deploy:
  interruptible: false
  resource_group: production
  script: ./deploy.sh
```

A deploy that inherited `interruptible: true` and was cancelled while running was not run here (docs-only: "Running pipelines are only canceled if all running jobs are configured with `interruptible: true`", [yaml](https://docs.gitlab.com/ci/yaml/#interruptible)). The docs state it plainly: "Deployment jobs usually shouldn't be canceled, to prevent partial deployments."

### 4. resource_group, queueing and process modes

- `resource_group` makes a job "mutually exclusive across different pipelines for the same project"; others "wait until the `resource_group` is free" ([yaml](https://docs.gitlab.com/ci/yaml/#resource_group)). Allowed characters: letters, digits, `-`, `_`, `/`, `$`, `{`, `}`, `.`, spaces; variables are supported. Free, Premium and Ultimate ([resource groups](https://docs.gitlab.com/ci/resource_groups/)).
- Measured: the second pipeline's deploy shows `waiting_for_resource` until the first deploy ends (A, B, D, E2, H).
- Process mode default `unordered`; set only via API: `PUT /projects/:id/resource_groups/:key` with `process_mode` ([API](https://docs.gitlab.com/api/resource_groups/)). Measured: `PUT /projects/1/resource_groups/prod-H -d process_mode=newest_ready_first` returned `{"key":"prod-H","process_mode":"newest_ready_first"}`; the group exists only after the first job that uses it has been created.
- Docs semantics (not order-measured here): `oldest_first` runs the lowest pipeline id first, "safer for continuous deployments"; `newest_first` and `newest_ready_first` run the newest first and "Each job must be idempotent"; `newest_ready_first` only considers jobs that are ready, so it is faster than `newest_first`. A parent and child pipeline that need the same group deadlock under `oldest_first`: put `resource_group` on the parent's `trigger` job and set `trigger:strategy: mirror` ([resource groups](https://docs.gitlab.com/ci/resource_groups/#pipeline-level-concurrency-control-with-cross-projectparent-child-pipelines)).
- Experiment H (`newest_ready_first`, `conservative`): commits c0 then c1..c4 four seconds apart on one branch. Result: P8 (c0) deploy ran; P16 (c1), P18 (c2), P23 (c3) `canceled` with deploy `canceled` and never started; P24 (c4) deploy waited then ran. Two deploys, newest wins, no ordering race, because auto-cancel removes superseded waiters before the mode picks among them.
- Interaction rule: auto-cancel handles superseded pipelines on the same ref; `resource_group` handles concurrency across refs, manual reruns and tags. A tag pipeline is another ref, so it is never auto-cancelled by a branch push; it only queues behind the branch deploy.
- Related: "Prevent outdated deployment jobs" (project setting): an older deployment job that starts after a newer one fails with `failed outdated deployment job`; job age is by start time ([deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/), [settings](https://docs.gitlab.com/ci/pipelines/settings/#prevent-outdated-deployment-jobs)). Retries of failed outdated deployment jobs are blocked behind feature flag `ci_prevent_unsuccessful_outdated_deployment_retries` in 19.7, off by default. UNVERIFIED locally; the setting needs `environment:` jobs.

### 5. resource_group versus the GL-FLOW-03 modes

GL-FLOW-03 wants one pipeline per push ([consolidation](../ci-gitlab-pipelines.md)). Duplicate pipelines are the failure it prevents ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/#avoid-duplicate-pipelines)). Experiment: MR created after commit 1, then commits 2 and 3 eight seconds apart; `unit` interruptible, `deploy` non-interruptible in `resource_group`, `conservative`.

**D: `workflow:rules` = `$CI_COMMIT_BRANCH` and `merge_request_event`, no dedupe** (`out-D.log`). Commit 3 (`6134fd8`) produced two pipelines, P19 `push` and P21 `merge_request_event`. Both ran `deploy`:

```text
P19 push  6134fd8  deploy success  (51 s)
P21 mr    6134fd8  deploy waiting_for_resource -> running (32 s at t+160) -> success
```

The group serialised them; it did not drop the second. One SHA deployed twice. Earlier commits' pipelines (P12, P13, P15) were `canceled`, deploy never started. The first pipeline's deploy P9 was already running when commit 2 arrived, so it finished (`success`).

**E2: GL-FLOW-03 MR-mode block** (`merge_request_event`; `$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` with `when: never`; `$CI_COMMIT_BRANCH`) (`out-E2.log`). Commit 1 (before the MR existed): one `push` pipeline, deploy success. MR creation added one `merge_request_event` pipeline (P26, cancelled by the next commit). Commits 2 and 3: exactly one pipeline each (P27, P28), source `merge_request_event`. P28's deploy queued behind P25's, then ran. No duplicate.

Two lessons:

1. Even with one pipeline per commit, the MR pipelines ran `deploy`. A deploy job with no `rules:` runs from MR code. Guard it: `rules: [{if: $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH}]` (and `$CI_COMMIT_TAG` for tag releases).
2. The first push to a new branch always makes a branch pipeline before any MR exists (docs: [settings, skip branch pipelines](https://docs.gitlab.com/ci/pipelines/settings/#skip-branch-pipelines-for-merge-requests), beta since 19.2; not run here). Auto-cancel then cancels it when the MR pipeline arrives only if that deploy has not started; a started deploy stays.

Buggy first run kept as evidence: `out-E-buggy-RG-replace.log`. A `str.replace("RG", ...)` in my script turned `CI_OPEN_MERGE_REQUESTS` into `CI_OPEN_MEEE_REQUESTS`, so the guard never matched and push plus MR pipelines both ran. Both runs say the same thing: a misspelled variable is not an error on GitLab; it evaluates empty and the rule is skipped.

### 6. Timeout precedence

Experiment F (`expF.py`, `out-F.log`): two jobs, `job-70` (`timeout: 70 seconds`) and `job-none` (no job timeout), both `sleep 200`. Project `build_timeout` and runner `maximum_timeout` set with `gitlab-rails runner` (`update_column`, which bypasses the 10-minute minimum so a short run was possible; this is an out-of-band edit, noted):

| Case | project | runner max | `job-70` | `job-none` |
|---|---|---|---|---|
| S1 | 3600 s | none | failed `job_execution_timeout`, 71 s | not ended by a timeout; cancelled by me at 210 s (inconclusive beyond "not under 3600 s") |
| S2 | 40 s | none | failed `job_execution_timeout`, **71 s** | failed `job_execution_timeout`, 41 s |
| S3 | 3600 s | 30 s | failed, **31 s** | failed, 31 s |
| S4 | 40 s | 30 s | failed, 31 s | failed, 31 s |

Reading: job `timeout` replaces the project timeout (even when longer); a runner `maximum_timeout` caps whatever the job asks for. Effective timeout = `min(runner maximum_timeout, job timeout or project timeout)`.

Docs agree: "The job-level timeout can be longer than the project timeout, but can't be longer than the runner's timeout" ([yaml](https://docs.gitlab.com/ci/yaml/#timeout)); runner table "Runner 30 minutes, project 2 hours: job times out after 30 minutes" ([configure runners](https://docs.gitlab.com/ci/runners/configure_runners/#set-the-maximum-job-timeout)); the settings page says "the lower value takes precedence" for project versus runner. `maximum_timeout` is set per runner through `PUT /runners/:id` or the Admin UI (minimum 600 s), and is not documented in the runner repository's `advanced-configuration` page (fetched and searched: no match).

Other limits (docs, not measured): project timeout "Must be 10 minutes or more, and less than one month. Default is 60 minutes. Pending jobs are dropped after 24 hours of inactivity." Jobs without output for one hour are dropped regardless ([settings](https://docs.gitlab.com/ci/pipelines/settings/#set-a-limit-for-how-long-jobs-can-run)). `RUNNER_SCRIPT_TIMEOUT` and `RUNNER_AFTER_SCRIPT_TIMEOUT` (default after_script 5 minutes) bound `script` so artifacts and cache still upload before the job timeout ([configure runners](https://docs.gitlab.com/ci/runners/configure_runners/#set-script-and-after_script-timeouts)).

Syntax: natural language, `3 hours 30 minutes`, `3h 30m`, `60 minutes`, `3600 seconds`. `default: timeout:` sets all jobs; jobs that define their own use theirs ([yaml](https://docs.gitlab.com/ci/yaml/#timeout)).

### 7. retry: what matches what

`retry` default `0`; `max` is 0, 1 or 2; "By default, all failure types cause the job to be retried" ([yaml retry](https://docs.gitlab.com/ci/yaml/#retry)). Fixture `fixture/retry-matrix.gitlab-ci.yml` (pipeline 7) and fixtures A to C; counts include the first run:

| Job | `retry` | Failure | Runs | Reading |
|---|---|---|---|---|
| `retry-bare` (A, B, C) | `2` | `exit 1` | 3 | bare `retry` retries script failures |
| `retry-allow` (A, B, C) | `{max: 2, when: [runner_system_failure, stuck_or_timeout_failure]}` | `exit 1` | 1 | allow-list does not retry a test failure |
| `r-script-failure` | `{max: 2, when: [script_failure]}` | `exit 1` | 3 | `script_failure` is the test-failure value |
| `r-exitcode-hit` | `{max: 2, exit_codes: [42]}` | `exit 42` | 3 | `exit_codes` matches |
| `r-exitcode-miss` | `{max: 2, exit_codes: [42]}` | `exit 1` | 1 | does not match |
| `r-timeout-legacy` | `{max: 1, when: [job_execution_timeout]}` | `timeout: 15 s`, sleep 100 | 2 | runner timeout recorded as `job_execution_timeout` |
| `r-timeout-new` | `{max: 1, when: [server_timeout_running]}` | same | **1** | new value does NOT match a runner-detected timeout |
| `r-timeout-stuck` | `{max: 1, when: [stuck_or_timeout_failure]}` | same | **1** | old stuck alias does not match it either |
| `r-badimage` | `{max: 1, when: [runner_system_failure]}` | image `alpine:no-such-tag-xyz` | 1 | reason is `runner_configuration_error` |
| `r-badimage-always` | `1` | same | 2 | bare retry repeats a deterministic failure |
| `r-killed` | `{max: 1, when: [runner_system_failure, runner_interrupted, runner_external_dependency_failure, runner_configuration_error]}` | `docker kill` of the build container | 1 | recorded as `script_failure`; infrastructure reasons NOT provoked |

Failure reasons observed on 19.6.3: `script_failure`, `job_execution_timeout`, `runner_configuration_error`. Since 19.1 "some failures are changed from `script_failure` to the more accurate `runner_configuration_error`", and some from `runner_system_failure` to `runner_external_dependency_failure` or `runner_interrupted` ([yaml retry:when](https://docs.gitlab.com/ci/yaml/#retrywhen)). Image-pull failure appears under `script_failure` in the docs text; the measured 19.6.3 value for an unknown tag is `runner_configuration_error` (docs text is stale on this point).

Value list by class (docs):

- Infrastructure: `runner_system_failure`, `runner_interrupted`, `runner_external_dependency_failure` (network or DNS to a registry), `runner_unsupported`, `scheduler_failure`, `api_failure`, `data_integrity_failure`, `unmet_prerequisites`, `archived_failure`, `stale_schedule`.
- Stuck or silent: `stuck_pending_with_matching_runners`, `stuck_pending_no_matching_runners`, `no_updates_running`, `no_updates_canceling`.
- Timeout: `job_execution_timeout` (deprecated 19.1), `server_timeout_running`, `server_timeout_canceling`.
- Deterministic or test: `script_failure`, `runner_configuration_error`, `unknown_failure`, `always` (default, everything).

CI Lint (`POST /projects/1/ci/lint`, `lint.out`):

```json
{"valid": false,
 "errors": ["retry when contains unknown values: bogus_reason",
            "retry config must be less than or equal to 2"],
 "warnings": ["retry uses deprecated `when` value(s): stuck_or_timeout_failure, job_execution_timeout. These match the more specific failure reasons that replaced them; migrate to those reasons. See https://docs.gitlab.com/ci/yaml/#retrywhen"]}
```

### 8. Deprecations: confirmed and corrected

- Confirmed: "Legacy `retry:when` failure reasons `stuck_or_timeout_failure` and `job_execution_timeout` are deprecated. Announced in GitLab 19.1. Removal in GitLab 20.0 (breaking change)" ([deprecations](https://docs.gitlab.com/update/deprecations/), raw source `doc/update/deprecations.md`, entry at line 274). 20.0 is May 2027 per the Docker Machine entry on the same page.
- Correction to the map's one-line summary: the 19.0 split changed what new builds record ("New builds are no longer recorded with the old reasons"), 19.1 deprecated the config values and added the lint warning. Until removal "GitLab treats them as aliases that match the full set of specific reasons". Replacements: `stuck_or_timeout_failure` becomes some of `stuck_pending_with_matching_runners`, `stuck_pending_no_matching_runners`, `no_updates_running`, `no_updates_canceling`; `job_execution_timeout` becomes `server_timeout_running` and/or `server_timeout_canceling` ([issue 602133](https://gitlab.com/gitlab-org/gitlab/-/issues/602133), closed 2026-06-04).
- Correction found by experiment: on runner 19.6.0 a runner-detected timeout still records `job_execution_timeout`; the replacement `server_timeout_*` fires for server-side enforcement. Migrating that value mechanically (as the docs advise) would silently stop retrying runner-side timeouts. The recommended fix is to stop retrying timeouts (rule 9), not to migrate.
- No deprecation or removal entry for `interruptible`, `workflow:auto_cancel`, `resource_group`, `timeout` or plain `retry` exists on the page (searched `interruptible`, `auto_cancel`, `resource_group`: no match in `dep.md`).
- `retry:exit_codes` is GA since 17.5 ([yaml](https://docs.gitlab.com/ci/yaml/#retryexit_codes)).

### 9. What gitlab-ci-local ignores

gitlab-ci-local 4.78.0 (`~/.cache/research-lang/ci-tools/glcl`), `glcl-mini.out`: job `slow` with `timeout: 5 seconds` and `sleep 15` printed `finished past timeout` and `PASS` after 20 s; `retry-bare` (`retry: 2`, `exit 1`) ran one attempt (`WARN`, allowed failure) and `retry-allow` the same. The full fixture (with `resource_group`, `interruptible: false`) parsed and ran `deploy` alone in 1.66 min with `--needs`. It does no pipeline-to-pipeline queueing or auto-cancel (one local process, no server). Extends GL-GATE-11: add `retry` and `interruptible` to the list, and `auto_cancel`. The README text names none of these ([README](https://github.com/firecow/gitlab-ci-local), fetched, searched for `timeout`, `retry`, `resource_group`, `interruptible`: no match).

### 10. on_job_failure

`workflow:auto_cancel:on_job_failure: all` (measured J): `fail-fast` failed in stage `a` at 8 s; sibling `sibling` went `canceling` then `canceled` (64 s), later-stage `late` `canceled`. Whether it also cancels a running deploy in the same pipeline was not run. UNVERIFIED; do not combine with deploy jobs that need to finish.

## Normative guidance candidates

Provisional ids `CTR-nn`; renumber to GL-FLOW at consolidation. Awk helper `glcheck.awk` and fixtures `fx/wrong.gitlab-ci.yml` / `fx/right.gitlab-ci.yml` are in the scratch directory; checked there (wrong: 6 hits; right: 0 hits).

**CTR-01 (MUST).** State `workflow: auto_cancel: on_new_commit: conservative` in the root `.gitlab-ci.yml` of every project with a deploy-class job. Never `none` without a written reason; use `interruptible` only when every job after the deploy is `interruptible: false`.
- Why: `conservative` freezes the pipeline once a non-interruptible job starts, so no mislabelled later job can be cancelled after a deploy began (A, B, C).
- Verify: `awk '/^workflow:/{f=1;next} /^[^[:space:]#]/{f=0} f' .gitlab-ci.yml | grep -c -E 'on_new_commit:[[:space:]]*conservative'` returns 1. Project setting: `curl -s -H "PRIVATE-TOKEN: $T" $GL/api/v4/projects/$ID | grep -o '"auto_cancel_pending_pipelines":"[a-z]*"'` shows `enabled`.

**CTR-02 (MUST).** Every job that deploys, publishes, pushes to a registry, or has `resource_group:` or `environment:` sets `interruptible: false` explicitly. Never rely on the default or on `default: interruptible`.
- Why: a deploy that inherits `true` is cancellable mid-run; the docs warn about partial deployments.
- Verify: `git ls-files -z '*.yml' | xargs -0 -r awk -f glcheck.awk | grep -c deploy-job-without-interruptible-false` returns 0 (the helper reads top-level job blocks; it assumes two-space job indentation, so read files that use `extends:` or `!reference`).

**CTR-03 (SHOULD).** Put `interruptible: true` under `default:` for CI jobs (build, lint, test) and nothing else. A job unmarked is non-interruptible.
- Why: the default is `false`; one started unmarked lint job freezes the pipeline and disables all saving (I).
- Verify: `awk '/^default:/{f=1;next} /^[^[:space:]#]/{f=0} f' .gitlab-ci.yml | grep -c -E '^[[:space:]]+interruptible:[[:space:]]*true'` returns 1; reviewer reads CTR-02 for the deploy exceptions.

**CTR-04 (MUST).** Give each deploy target one `resource_group:` string, shared by every job and pipeline that touches that target. Never a per-branch value such as `$CI_COMMIT_REF_SLUG` for a shared target.
- Why: the group serialises across pipelines; a per-ref name gives each ref its own lock and two deploys run at once.
- Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n -E '^[[:space:]]+resource_group:[[:space:]]*.*(CI_COMMIT_REF|CI_COMMIT_BRANCH|CI_MERGE_REQUEST|CI_PIPELINE_ID|CI_JOB_ID)'` finds nothing.

**CTR-05 (MUST).** Guard every `resource_group` job with `rules:` that admit only the default branch and/or tags (`$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH`, `$CI_COMMIT_TAG`). Never rely on `workflow:rules` to keep MR pipelines out of a deploy.
- Why: E2's MR pipelines ran `deploy`; D deployed one SHA twice.
- Verify: `... | grep -c resource_group-job-without-default-branch-or-tag-rule` returns 0; behavioural check: the GL-FLOW-19 context matrix shows no `deploy` row in an MR context.

**CTR-06 (SHOULD).** Set `process_mode` through the API: `oldest_first` for tag or release deploys (no version skipped); keep `unordered` or choose `newest_ready_first` for idempotent branch deploys. Record the choice in the repository README.
- Why: with `conservative` on one ref the queue holds one waiter (H), so the mode only matters across refs, tags and manual reruns; `newest_*` modes require idempotent jobs.
- Verify: `curl -s -H "PRIVATE-TOKEN: $T" $GL/api/v4/projects/$ID/resource_groups` lists `process_mode` per `key`.

**CTR-07 (MUST).** Set `timeout` on every job: `default: timeout:` plus overrides. Starting values, mirroring GHA-FLOW-12: lint or gate 10 minutes, unit tests 30, multi-OS or multi-arch leg 45, deploy 15; a value over 60 carries a comment naming the measured p95. Set `timeout` about twice the p95 of recent green runs.
- Why: a job `timeout` is the only per-job bound; it beats a shorter project timeout (F S2) and is capped by the runner (S3). The project default of 60 minutes lets a hung deploy hold its `resource_group` for an hour.
- Verify: `awk '/^default:/{f=1;next} /^[^[:space:]#]/{f=0} f&&/^  timeout:/{n++} END{exit n?0:1}' .gitlab-ci.yml` exits 0 (checked on the fixtures: wrong exits 1, right exits 0); deploy jobs: `git ls-files -z '*.yml' | xargs -0 -r grep -c -E '^  timeout:'` at least one per deploy job.

**CTR-08 (SHOULD).** On a shared or self-managed runner fleet, set `maximum_timeout` per runner (Admin, `PUT /runners/:id`, minimum 600 s) as the ceiling, and treat the project timeout as the fallback for jobs without `timeout`.
- Why: the runner value wins over every job `timeout` (F S3, S4) and is the only guard against a job asking for a month.
- Verify: `curl -s -H "PRIVATE-TOKEN: $T" $GL/api/v4/runners/all | grep -o '"maximum_timeout":[0-9a-z]*'` shows a number for every runner; project: `GET /projects/$ID` field `build_timeout` at most 3600.

**CTR-09 (MUST).** Write `retry` only as the map `{max: 1|2, when: [...]}` with values drawn from: `runner_system_failure`, `runner_interrupted`, `runner_external_dependency_failure`, `scheduler_failure`, `api_failure`. Never write bare `retry: N`, `when: always`, `script_failure`, `unknown_failure`, `runner_configuration_error`, any timeout or stuck value, or `max` above 2.
- Why: bare `retry: 2` ran `exit 1` three times (A) and a bad image twice (G); retrying a timeout doubles the burn and the migrated `server_timeout_*` does not match runner timeouts (G); `max` 3 is a lint error. The five values are infrastructure failures by their documented text; no positive match was provoked locally.
- Verify: `git ls-files -z '*.yml' | xargs -0 -r awk -f glcheck.awk | grep -c -E 'bare-retry|retry-when-not-allowed|retry-max-over-2'` returns 0.

**CTR-10 (MUST).** Never put `retry` on a deploy or publish job. If a deploy flakes, fix idempotence and rerun by hand.
- Why: an automatic second attempt re-enters a half-applied deployment. UNVERIFIED on a server (reasoning from docs: "Each job must be idempotent" is stated for newest-first process modes only).
- Verify: `git ls-files -z '*.yml' | xargs -0 -r awk` over job blocks with `resource_group` or `environment:` and `retry:`; the helper flags `bare-retry` only, so use `grep -n -B8 -E '^  retry:'` and read the preceding keys.

**CTR-11 (MUST).** Never write `stuck_or_timeout_failure` or `job_execution_timeout` in `retry:when`. Removal is 20.0.
- Why: deprecated 19.1, removed 20.0 (breaking); CI Lint already warns.
- Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n -E 'stuck_or_timeout_failure|job_execution_timeout'` finds nothing; or `POST /projects/:id/ci/lint` and read `.warnings`.

**CTR-12 (SHOULD).** Use `workflow:auto_cancel:on_job_failure: all` only in pipelines without deploy jobs (build and test pipelines on branches and MRs).
- Why: measured J cancels running siblings and later stages; effect on a running deploy not measured.
- Verify: if `on_job_failure` appears, `grep -c -E 'resource_group:|environment:'` over the same file returns 0.

**CTR-13 (CONSIDER).** Enable the project setting "Prevent outdated deployment jobs" for projects with `environment:` jobs.
- Why: fails an older deployment job that starts after a newer one; complements `resource_group` (docs only; behaviour and flag state in 19.6.3 not run).
- Verify: `GET /projects/$ID` field for the setting (name UNVERIFIED), or the UI under Settings, CI/CD, General pipelines.

**CTR-14 (MUST).** Never claim gitlab-ci-local verified `timeout`, `retry`, `interruptible`, `auto_cancel` or `resource_group` (extends GL-GATE-11).
- Why: measured: 20 s run under `timeout: 5 seconds`; one attempt under `retry: 2`.
- Verify: a review note citing these keywords names a hosted pipeline id or a CI Lint run, never a `gitlab-ci-local` log.

## AI-agent angle

| Mistake an LLM makes | Why it is wrong | Smallest mechanical check |
|---|---|---|
| `retry: 2` on test jobs "for flakiness", `retry: {max: 2, when: always}` | retries real failures, hides flaky tests, triples cost (A) | CTR-09 awk helper `bare-retry` |
| Copying the old doc example `when: [runner_system_failure, stuck_or_timeout_failure]` | deprecated 19.1, removed 20.0 | `grep -E 'stuck_or_timeout_failure\|job_execution_timeout'`; CI Lint warning |
| "Migrating" to `server_timeout_running` to keep retrying timeouts | does not match runner-detected timeouts (G); and retrying timeouts is banned | `grep -E 'server_timeout_'` |
| Writing a GitHub-style `concurrency:` or `cancel-in-progress:` key | not a GitLab keyword; CI Lint error | `POST /ci/lint` `.errors` |
| Adding `interruptible: true` to deploy jobs to "save runner minutes" | cancels a deploy mid-run | CTR-02 awk `deploy-job-without-interruptible-false` |
| Believing `resource_group` cancels the older deploy | it only queues; cancelling is auto-cancel (D, H) | read `waiting_for_resource` in the jobs API |
| Putting no `rules:` on a deploy because "workflow:rules keeps MRs out" | MR pipelines ran the deploy (E2) | CTR-05 helper |
| Setting only the project timeout and calling the job bounded | job `timeout` beats it; runner caps both (F) | CTR-07 grep |
| Writing `timeout: 3600` as a bare number | natural language expected, e.g. `60 minutes`; bare number UNVERIFIED | CI Lint |
| `retry: 3` | CI Lint: "retry config must be less than or equal to 2" | `grep -E 'max:[[:space:]]*[3-9]'` |
| Treating a misspelled `$CI_OPEN_MERGE_REQUESTS` as an error | evaluates empty, rule skipped, duplicate pipelines (E) | GL-FLOW-19 context matrix |

## Contested / evolving

- **`conservative` versus `interruptible` mode.** GitLab's own docs example uses `interruptible` mode to cancel more. As of 2026-12 `conservative` stays the default and this dive prescribes it because it cannot cancel after a deploy start. Trend: no change announced.
- **Retry reason taxonomy.** The 19.0 split and 19.1 deprecation are recent; the runner side still reports `job_execution_timeout` on 19.6.0, so the server-side `server_timeout_*` values and runner-reported ones diverge. A later runner may move to the new reasons; retest at 19.7 and 20.0. The docs text for `script_failure` (mentions image-pull failure) is stale against 19.6.3.
- **Process modes in YAML.** Still API-only ([resource groups](https://docs.gitlab.com/ci/resource_groups/)); trend unknown.
- **Branch pipelines for MRs.** "Skip branch pipelines for merge requests" is beta since 19.2 and reaches the projects API in 19.4 ([settings](https://docs.gitlab.com/ci/pipelines/settings/#skip-branch-pipelines-for-merge-requests)); it may replace the GL-FLOW-03 `workflow:rules` block for push-created pipelines. Not run here.
- **Outdated-deployment retries.** Feature flag `ci_prevent_unsuccessful_outdated_deployment_retries` in 19.7, disabled by default ([deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/)).
- **Removal date 20.0** is May 2027 per the same deprecations page; GitLab may move items.

## Not measured

- A positive match for `runner_system_failure`, `runner_interrupted`, `runner_external_dependency_failure`, `scheduler_failure`, `api_failure`: killing the build container gave `script_failure`; settling it needs a runner process kill or a registry outage mid-pull. The allow-list rests on the docs' value text.
- Order of execution under `unordered`, `oldest_first`, `newest_first`: auto-cancel emptied the queue before the mode mattered. Settling experiment: `on_new_commit: none`, three pushes while the first deploy sleeps, read `started_at` of the waiting deploys per mode.
- A started deploy that inherits `interruptible: true` (cancelled mid-run in docs only): experiment: `default: interruptible: true`, no explicit `false` on `deploy`, push twice, read the deploy `status`.
- `on_job_failure: all` against a running deploy; `Prevent outdated deployment jobs` behaviour; `skip branch pipelines for merge requests`.
- Server-side `server_timeout_running` and `no_updates_running` (needs a runner that vanishes).
- Hosted GitLab.com behaviour (19.7) and shared-runner timeout limits: no hosted run was made. Experiment: the same fixture on a scratch project with one runner `maximum_timeout`.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/ci/yaml/ (raw `doc/ci/yaml/_index.md`) | keyword reference: `interruptible`, `workflow:auto_cancel`, `resource_group`, `timeout`, `retry` (primary) | 19.7-dev master, 2026-12-11 | defaults, value lists, deprecated markers |
| https://docs.gitlab.com/ci/resource_groups/ | process modes, deadlock, pipeline-level groups (primary) | 2026-12-11 | mode table, `strategy: mirror` |
| https://docs.gitlab.com/ci/pipelines/settings/ | auto-cancel setting, project timeout, outdated deployment, skip branch pipelines (primary) | 2026-12-11 | 60 min default, 10 min minimum, 19.2 beta |
| https://docs.gitlab.com/ci/runners/configure_runners/ | runner maximum job timeout, `RUNNER_SCRIPT_TIMEOUT` (primary) | 2026-12-11 | precedence table, 600 s minimum |
| https://docs.gitlab.com/update/deprecations/ | deprecations and removals (primary) | 2026-12-11 | 19.1 announce, 20.0 removal, alias text |
| https://gitlab.com/gitlab-org/gitlab/-/issues/602133 | deprecation issue (primary, read-only API) | closed 2026-06-04 | table old reason to new reasons |
| https://docs.gitlab.com/ci/environments/deployment_safety/ | deployment safety, outdated jobs (primary) | 2026-12-11 | 19.7 flag |
| https://docs.gitlab.com/ci/jobs/job_rules/#avoid-duplicate-pipelines | duplicate pipelines (primary) | 2026-12-11 | link to GL-FLOW-03 |
| https://docs.gitlab.com/api/resource_groups/ | resource group API (primary) | 2026-12-11 | `process_mode` update |
| https://docs.gitlab.com/api/projects/ | project fields `build_timeout`, `auto_cancel_pending_pipelines` (primary) | 2026-12-11 | API verification |
| https://docs.gitlab.com/api/jobs/ | job fields incl. `failure_reason` (primary) | 2026-12-11 | note: examples still show `stuck_or_timeout_failure` |
| https://gitlab.com/gitlab-org/gitlab-runner/-/raw/main/docs/configuration/advanced-configuration.md | runner config reference (primary) | 2026-12-11 | searched, no `maximum_timeout` there |
| https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=25&name=19. | CE tag list | 2026-12-11 | latest 19.6.3-ce.0 |
| https://github.com/firecow/gitlab-ci-local | local runner README | 4.78.0 era | no mention of the keywords it ignores |
| .agents/research/ci-gitlab-pipelines.md | GL-FLOW consolidation (internal) | 2026-12-11 | GL-FLOW-03 text |
| .agents/research/ci-gha-workflow.md | GHA-FLOW-08/09/12/28 (internal) | 2026-12-11 | timeout table mirrored |
| .agents/research/ci-testing.md | GL-GATE-11 (internal) | 2026-12-11 | extended here |
