---
title: "GitLab merge gating: what Pipelines must succeed, skipped pipelines, changes-filtered gates and manual jobs actually block"
topic: ci-gitlab-pipelines / merge gating (GL-FLOW-09, GL-FLOW-11, GitHub GHA-FLOW-01/02/04 equivalent)
agent: gl-required-checks
model: sonnet
date_researched: 2026-12-11
sources_count: 14
scope: |
  Covers the CE project merge checks `only_allow_merge_if_pipeline_succeeds` and `allow_merge_on_skipped_pipeline`
  against 16 pipeline shapes (skipped, empty, changes-filtered, allow_failure, manual, trigger children), measured on
  a local GitLab CE 19.6.3 with a docker runner, plus the docs for each. Does NOT cover Ultimate external status
  checks (not testable on CE: marked UNVERIFIED), merge trains, merged-results pipelines, protected-branch push rules,
  or group-level inheritance of the settings. Server gap: gitlab.com ran 19.7 on 2026-12-11; no 19.7 CE image existed on Docker Hub that day.
---

# GitLab merge gating

## Table of contents
1. Summary
2. Findings (1 Setup, 2 Docs, 3 Measured matrix, 4 Reading the matrix, 5 GitHub equivalence, 6 Verification with glab)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary
- GitLab has no "required check by name" in Free/Premium. The only merge gate on CI is the pipeline as a whole: "Pipelines must succeed" (`only_allow_merge_if_pipeline_succeeds`).
- With that setting off (default), every one of 16 shapes merged, including a failed pipeline. Turn it on or nothing is gated.
- With it on and "Skipped pipelines are considered successful" off, an MR with no pipeline (workflow:rules matched nothing, all jobs `changes`-filtered or `when: never`) is blocked: `ci_must_pass`, HTTP 405 on merge.
- A job removed by `rules:changes` is not a hole while another job remains: the pipeline is `success` and merges. The gating job is simply not required that time.
- If `changes` removes every job there is no pipeline and, with Pipelines must succeed on, the MR is wedged until a job exists. Always keep one job no `changes` rule can remove.
- "Skipped pipelines are considered successful" (`allow_merge_on_skipped_pipeline: true`) lets `[ci skip]` in a commit message or MR pipeline of only optional manual jobs merge. Keep it off.
- `allow_failure: true` jobs that fail leave the pipeline `success`; an all-allow-failure pipeline merges even with the setting on.
- A blocking manual job (`when: manual` + `allow_failure: false`, or a `rules:` entry with `when: manual`) gives pipeline status `manual`; merge is blocked under Pipelines must succeed (`ci_still_running`).
- A pipeline whose only job is an optional manual job (job-level `when: manual`) has status `skipped`: blocked by default, merges under the skipped setting.
- A `trigger:` job without `strategy: mirror` goes green when the child is created; a failing child does not block merge (measured, merged at setting S1). Use `strategy: mirror` for any child that gates merge.
- `strategy: mirror` propagates a child failure: parent `failed`, merge blocked.
- A child pipeline of an MR pipeline needs `rules: - if: $CI_PIPELINE_SOURCE == "parent_pipeline"` on each child job; jobs with no rules are dropped and the bridge fails `downstream_pipeline_creation_failed` ("The resulting pipeline would have been empty").
- Verdict: GL-FLOW-11 moves CONSIDER to MUST, rewritten as a settings-plus-always-job rule. GL-FLOW-09 stays SHOULD with new consequences.
- Verify settings with `glab api projects/:id --jq` and per-MR with `detailed_merge_status`.
- Status checks (`only_allow_merge_if_all_status_checks_passed`) are Ultimate-only; on CE the field is absent, the endpoint 404s and the PUT returns 400.

## Findings

### 1. Setup (experiment)
- GitLab CE `gitlab/gitlab-ce:19.6.3-ce.0`, digest `sha256:e77539eb7fdda954ae9abee29c893656b3e9978e123765bab4c409e742a1bc1e`; `GET /version` returned `"version":"19.6.3"`, `"plan":"free"`. Runner `gitlab/gitlab-runner:v19.6.0`, digest `sha256:fb454a097fd26ea329b0234d6d82b53ae25f672bd625c278eaaee683a00f2507`, docker executor, `alpine:3.20`, network mode `ci-w2-gl-required-checks`. Host had 51 GB available. Instance healthy in under 10 minutes. Everything removed afterwards (containers, 3 volumes, network).
- Docker Hub tag listing on 2026-12-11 stopped at `19.6.3-ce.0` for 19.x (query for `19.7` empty) ([Docker Hub tags API](https://registry.hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=100&name=19.)). Behavior on gitlab.com 19.7 is NOT MEASURED; experiment: rerun `scratch/gl-required-checks/run.py` and `measure.py` against a disposable gitlab.com group (forbidden here).
- One project per case; main has a trivial `.gitlab-ci.yml`; three MRs per project (`s0..s2` into `t0..t2`), one per setting, because a real `PUT .../merge` consumes the MR. Settings were flipped with `PUT /projects/:id`. Reading: `GET /projects/:id/merge_requests/:iid?with_merge_status_recheck=true` (`detailed_merge_status`, `head_pipeline.status`), then a real merge attempt. Scripts, configs and raw output: `.agents/research/ci-gitlab-pipelines/scratch/gl-required-checks/` (`run.py` holds every pipeline config; `results1.json`, `results2.json`, `measure1.log`, `measure2.log`, `m5.py`).
- Settings: S0 = both false (default); S1 = `only_allow_merge_if_pipeline_succeeds: true`, `allow_merge_on_skipped_pipeline: false`; S2 = both true.

### 2. What the docs say
- Pipelines must succeed "also prevents merge requests from merging if there is no pipeline"; "A merge request with no pipelines at all is not considered to have a successful pipeline, and cannot merge"; "When you set Pipelines must succeed for a project, skipped pipelines prevent merge requests from merging"; merge request pipelines take precedence over other pipeline types ([auto_merge](https://docs.gitlab.com/user/project/merge_requests/auto_merge/)). The page says nothing about `allow_failure` or manual jobs ([same, section](https://docs.gitlab.com/user/project/merge_requests/auto_merge/#require-a-successful-pipeline-for-merge)).
- API fields: `only_allow_merge_if_pipeline_succeeds` "Whether merges are allowed only if the pipeline succeeds"; `allow_merge_on_skipped_pipeline` "Whether merges are allowed when the pipeline is skipped"; `only_allow_merge_if_all_status_checks_passed` "Ultimate only" ([projects API](https://docs.gitlab.com/api/projects/); only the first 100k characters of the page were read, edit-project section not read).
- External status checks: Ultimate, statuses `pending`/`passed`/`failed`, not blocking unless "Status checks must succeed" is enabled ([status_checks](https://docs.gitlab.com/user/project/merge_requests/status_checks/)).
- `allow_failure` default `true` for manual jobs, `false` for `when: manual` inside `rules`, `false` otherwise; a failed `allow_failure: true` job leaves "the pipeline is successful"; `workflow:rules` with no match: "the pipeline does not run" ([YAML reference](https://docs.gitlab.com/ci/yaml/)). A blocking manual job: "The pipeline shows a status of blocked" ([job_control](https://docs.gitlab.com/ci/jobs/job_control/)); observed API status was `manual`, not `blocked` (section 3).
- Jobs with no `rules` default to `except: merge_requests` ([job_rules](https://docs.gitlab.com/ci/jobs/job_rules/)).
- `[ci skip]` gives status `skipped` and an empty pipeline is still created ([pipelines](https://docs.gitlab.com/ci/pipelines/#skip-a-pipeline)). Default trigger job is green when the downstream pipeline is created; `strategy: mirror` copies the child status ([downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)).
- Source: `CheckCiStatusService` accepts a skipped head pipeline only when the project allows merging on skipped pipelines, and is inactive unless the project requires a pipeline or auto-merge is set ([check_ci_status_service.rb](https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/services/merge_requests/mergeability/check_ci_status_service.rb), summarised by the fetch tool, not a verbatim read). `MergeRequest#only_allow_merge_if_pipeline_succeeds?` passes `inherit_group_setting: true` ([merge_request.rb](https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/models/merge_request.rb)): a group-level setting can apply (NOT MEASURED).
- The `detailed_merge_status` value list was not in the fetched part of [the MR API page](https://docs.gitlab.com/api/merge_requests/): values below are observed, not documented-by-quote.

### 3. Measured matrix (GitLab CE 19.6.3)
Merge allowed = a real `PUT /merge` returned 200. Blocked rows returned 405. Pipeline = `head_pipeline.status`.

| Case (MR pipeline config) | Pipeline | S0 default | S1 must succeed | S2 + skipped ok |
|---|---|---|---|---|
| `pass`: one passing job | success | yes | yes | yes |
| `fail`: one failing job | failed | yes | NO `ci_must_pass` | NO |
| `gate-changes-dropped`: `lint` always, `gate` (fails) `changes: src/**`, MR touches `docs/` only | success | yes | yes | yes |
| `gate-changes-hit`: same config, MR touches `src/` | failed | yes | NO | NO |
| `gate-changes-only`: only job is `changes`-filtered, no match | none (no pipeline) | yes | NO `ci_must_pass` | NO |
| `workflow-none`: `workflow:rules` matches nothing | none | yes | NO | NO |
| `when-never-all`: every rule `when: never` | none | yes | NO | NO |
| `branch-pipeline-only`: `workflow:rules` creates only `push` pipelines, MR open | success (push pipeline is head) | yes | yes | yes |
| `all-allow-failure`: only job fails with `allow_failure: true` | success | yes | yes | yes |
| `blocking-manual`: `when: manual`, `allow_failure: false` | manual | yes | NO `ci_still_running` | NO |
| `rules-manual-default`: `rules: - when: manual`, no allow_failure | manual | yes | NO `ci_still_running` | NO |
| `manual-then-later-stage`: blocking manual, later-stage job | manual | yes | NO | NO |
| `optional-manual`: only job is job-level `when: manual` | skipped | yes | NO `ci_must_pass` | yes |
| `ci-skip`: `[ci skip]` in commit message (MR and push pipelines both `skipped`) | skipped | yes | NO | yes |
| `mirror-fail`: `trigger` + `strategy: mirror`, child fails | failed | yes | NO | NO |
| `trigger-default-fail`: `trigger`, no strategy, child fails | success | yes | YES (merged, child `failed`) | yes |

Notes on the table:
- `mirror-fail` read `ci_still_running` once while the child was still running (first run, S2), then `ci_must_pass` on re-reads (`m4.py`: S1/S2/S1, MRs 2 and 3). Merge was blocked in every read; only the label is timing dependent.
- `trigger-default-fail` was proven twice: `measure2.log` (child of MR1 `failed`, parent `success`, merged) and a clean repeat, project 20 (`m5.py`: bridge `success`, downstream `failed`, S1 merge returned 200).
- First run of the child cases used a child config with no `rules`: every bridge failed `downstream_pipeline_creation_failed`; `downstream_errors` returned `["The resulting pipeline would have been empty. Review the rules configuration."]` (`results1.json`). Child jobs fixed with `rules: - if: $CI_PIPELINE_SOURCE == "parent_pipeline"` for the matrix above.
- A first `branch-pipeline-only` used `workflow:rules` `- if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS` `when: never`; the push pipeline was created after the MR existed and was suppressed: no pipeline at all, blocked. That row is a race, not a rule; the table row is the corrected v2 (`results2.json`). Treat `$CI_OPEN_MERGE_REQUESTS` in workflow rules as racy.
- Status check API on CE: `GET /projects/1/external_status_checks` returned 404, project JSON lacks `only_allow_merge_if_all_status_checks_passed`, `PUT` of it returned 400 (`m6.py`). The tier claim rests on the docs, not on a CE refusal message: UNVERIFIED beyond that.

### 4. Reading the matrix: answers to the commission
- Does Pipelines must succeed, with or without skipped-ok, pass an MR whose gating job `rules:changes` removed? Yes when any other job remains (`gate-changes-dropped`: merges at S1 and S2). No when it leaves the pipeline empty (`gate-changes-only`: blocked at S1 and S2; the skipped setting does not rescue a missing pipeline, only a pipeline in status `skipped`).
- `workflow:rules` creating no pipeline: blocked at S1 and S2, merges at S0. Pipeline of only `allow_failure: true` jobs: merges at every setting; a failing allow_failure job is invisible to the gate.
- Skipped setting: it rescues exactly two shapes here, `[ci skip]` and a manual-only (optional) pipeline. Both are bypasses a contributor can trigger from a commit message or config.
- Blocking manual job: API pipeline status `manual` (not `blocked`; the docs text says `blocked`, the UI label vs API value was not separated further), merge blocked at S1 and S2 with `ci_still_running`.
- Hole to close with `changes`: `changes` is safe as a filter on a gating job only if (a) some other job always exists and (b) the filter paths cover every input of that job, including the CI config file itself and lockfiles. A gate job that is dropped is treated as passing; no GitLab setting names or restores it.
- The default trigger strategy is the real hole: failing children do not fail the parent.

### 5. GitHub equivalence (GHA-FLOW-01/02/04)
- GitHub needs one aggregate required check (`if: always()` + `needs`) because skipped path-filtered workflows leave required checks pending and skipped jobs read as green. GitLab's single aggregate already exists: the pipeline status, enforced by Pipelines must succeed. No aggregate job is needed for jobs in one pipeline.
- What is still needed on GitLab: (1) the two project settings, (2) an always-present job so the pipeline exists, (3) `strategy: mirror` on gating triggers, (4) no reliance on `allow_failure: true` for anything that must block.
- Named required jobs (GitHub's required status checks list) exist on GitLab only as Ultimate external status checks ([status_checks](https://docs.gitlab.com/user/project/merge_requests/status_checks/)); not measured on CE.

### 6. Verifying settings with glab
`glab api` substitutes `:id` from the current repository and supports `--jq` ([glab api](https://docs.gitlab.com/cli/api/); `glab` was not installed locally; the same requests were made with the REST API directly, so `glab` itself is UNVERIFIED here).
```
glab api projects/:id --jq '[.only_allow_merge_if_pipeline_succeeds, .allow_merge_on_skipped_pipeline] == [true,false]'
glab api projects/:id/merge_requests/:iid --jq '[.detailed_merge_status, .head_pipeline.status]'
```
Group inheritance (`inherit_group_setting`) can make the project field differ from the effective value: NOT MEASURED; also read the group via `glab api groups/:id`.

## Normative guidance candidates
1. **GL-FLOW-11 (MUST, rewritten).** Set `only_allow_merge_if_pipeline_succeeds` to `true` and `allow_merge_on_skipped_pipeline` to `false` on every project whose pipeline gates merging; ensure every MR pipeline holds at least one job that no `changes`, `exists` or `when: never` rule can remove. Rationale: without the first setting all 16 shapes merged, including failed ones; without the always-present job a docs-only MR has no pipeline and is wedged. Verify: `glab api projects/:id --jq '.only_allow_merge_if_pipeline_succeeds'` prints `true`, `.allow_merge_on_skipped_pipeline` prints `false`; reading heuristic: list the jobs of an MR pipeline and confirm one has no `changes:` rule.
2. Filter a job with `changes` only when the paths list covers all its inputs, the CI config and its lockfiles. Rationale: a dropped job counts as passed (`gate-changes-dropped` merged). Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n -E "^[[:space:]-]*changes:"` and read each hit against the job's script.
3. Never enable `allow_merge_on_skipped_pipeline` to cure a wedged MR; add an always-present job instead. Rationale: `[ci skip]` merged at S2. Verify: rule 1 setting read.
4. Any `trigger:` job whose child result must gate merge sets `strategy: mirror`. Rationale: default trigger is green once the child is created; a failed child merged at S1. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n -E "^[[:space:]]*trigger:"` and check each hit's block for `strategy: mirror`.
5. Every child-pipeline job carries `rules: - if: $CI_PIPELINE_SOURCE == "parent_pipeline"` (or another explicit rule) when the parent runs in MR pipelines. Rationale: rule-less child jobs vanish, bridge fails `downstream_pipeline_creation_failed`. Verify: child pipeline creation errors in `glab api projects/:id/pipelines/:pid/bridges`.
6. **GL-FLOW-09 (SHOULD, confirmed, consequence added).** State `allow_failure:` on every `when: manual` job and rule. A blocking manual job in an MR pipeline blocks merge until played: use it only when that is the intent and comment it. Rationale: `rules: when: manual` defaults `allow_failure` to false and the pipeline sits at `manual`. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n -B2 -A2 -E "when:[[:space:]]*manual"` and check for `allow_failure`.
7. Never use `allow_failure: true` on a job whose failure must block merge. Rationale: a failed allow_failure job leaves the pipeline `success`. Verify: grep `allow_failure:[[:space:]]*true` and read each job.
8. Do not use `$CI_OPEN_MERGE_REQUESTS` in `workflow:rules` to deduplicate branch and MR pipelines. Rationale: observed race produced no pipeline. Prefer the documented `$CI_PIPELINE_SOURCE == "merge_request_event"` pattern. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n CI_OPEN_MERGE_REQUESTS`.
9. A reviewer who checks mergeability reads `detailed_merge_status` and `head_pipeline.status` together; `ci_must_pass` on a null head pipeline means "no pipeline", not "failed". Verify: the `glab api` query in section 6.
10. Treat a required named job (not whole pipeline) as an Ultimate-only feature (external status checks); do not promise it to Free/Premium consumers. Verify: tier check in the status_checks page.

## AI-agent angle
- Writes `rules: changes:` on the only job of a workflow and calls it a "required check": produces a wedged MR when no path matches. Check: rule 2 grep plus the always-present job reading.
- Ports GitHub's aggregate `needs`-job pattern to GitLab and adds a redundant gate job, while leaving Pipelines must succeed off. Check: the `glab api` settings read.
- Assumes `trigger:` fails the parent when the child fails. Check: rule 4 grep.
- Assumes `allow_failure: true` jobs show red and block. Check: rule 7 grep.
- Enables "Skipped pipelines are considered successful" to fix an empty-pipeline error, opening `[ci skip]`. Check: `allow_merge_on_skipped_pipeline` equals false.
- Writes child config without `rules` for an MR parent. Check: bridge `failure_reason`.
- Quotes `blocked` as the API pipeline status; observed `manual`. Check: read `head_pipeline.status`.

## Contested / evolving
- Whether "skipped counts as success" is safe depends on whether the project accepts `[ci skip]`/manual-only pipelines from contributors; as of 2026-12 the measured default (off) is the stricter, and nothing in the docs trends away from it.
- `strategy: depend` is "not recommended" in the docs in favor of `mirror` ([downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)); trending to `mirror` (docs as of 2026-12).
- Group-level inheritance of these settings is present in the model (`inherit_group_setting: true`), the effective value for a project under a group setting was not measured.
- gitlab.com is one minor ahead (19.7) of the measured CE (19.6.3): NOT MEASURED, minor-version drift in `detailed_merge_status` labels is possible.

## Sources
| URL | What | Date/era | Why |
|---|---|---|---|
| https://docs.gitlab.com/user/project/merge_requests/auto_merge/ | Pipelines must succeed, skipped, empty pipelines | docs 2026-12 | primary: stated rule for no/skipped pipelines |
| https://docs.gitlab.com/user/project/merge_requests/status_checks/ | external status checks | 2026-12 | primary: tier, statuses |
| https://docs.gitlab.com/api/projects/ | project merge-check fields | 2026-12 (first 100k chars read) | primary: field names |
| https://docs.gitlab.com/ci/yaml/ | allow_failure, workflow:rules | 2026-12 (partial) | primary: defaults |
| https://docs.gitlab.com/ci/jobs/job_control/ | blocked status, manual jobs | 2026-12 | primary: manual blocking claim |
| https://docs.gitlab.com/ci/jobs/job_rules/ | rule-less jobs in MR pipelines | 2026-12 | primary: except merge_requests default |
| https://docs.gitlab.com/ci/pipelines/ | skip a pipeline | 2026-12 | primary: skipped status |
| https://docs.gitlab.com/ci/pipelines/downstream_pipelines/ | trigger strategies | 2026-12 | primary: default vs mirror |
| https://docs.gitlab.com/api/merge_requests/ | MR API, head_pipeline | 2026-12 (value list not read) | primary: fields |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/services/merge_requests/mergeability/check_ci_status_service.rb | skipped-pipeline logic | master, 2026-12 | primary: enforcing code (summarised) |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/app/models/merge_request.rb | inherit_group_setting, mergeability tiers | master, 2026-12 | primary: group inheritance |
| https://docs.gitlab.com/cli/api/ | glab api usage | 2026-12 | verification command shape |
| https://registry.hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=100&name=19. | image tags | 2026-12-11 | version gap evidence |
| `.agents/research/ci-gitlab-pipelines.md` | existing consolidation | 2026-12-11 | GL-FLOW-09/11 baseline |
| local: `scratch/gl-required-checks/results1.json`, `results2.json`, `run.py` | CE 19.6.3 measurements | 2026-12-11 | primary experiment |
