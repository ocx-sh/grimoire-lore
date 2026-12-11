---
title: "Child and multi-project pipelines: sources, strategy, status and variables"
topic: ci-gitlab-pipelines / gl-downstream
agent: gl-downstream
model: sonnet
date_researched: 2026-12-11
sources_count: 12
scope: |
  Covers how a parent pipeline triggers parent-child, dynamic-child, component-child and multi-project pipelines, which `trigger:strategy` to prescribe, what the child needs in `rules`/`workflow:rules`, variable forwarding defaults, `needs:pipeline:job`, and the nesting limit. Measured on a local GitLab CE 19.6.3 (60-cell matrix plus 16 extra triggers).
  Does not cover masked-value leakage (GL-SEC-13), trigger tokens, `CI_JOB_TOKEN` allowlist setup beyond a pointer, or Functions/Steps. gitlab.com runs 19.7 (per brief); no hosted run was made, so any gap to 19.7 is NOT MEASURED.
---

# Child and multi-project pipelines

## Contents
1. Summary
2. Findings (1 Doc facts, 2 Experiment setup, 3 Strategy matrix, 4 Components in triggers, 5 Child rules and workflow, 6 Variables, 7 needs:pipeline:job, 8 Depth, 9 Gaps)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Always set `trigger:strategy: mirror` on a trigger job whose result must gate the parent. Without a strategy the bridge is `success` the moment the child is created, even when the child fails (12 of 12 failing cells measured).
- `depend` is "not recommended", not deprecated, and carries no version note on the docs page. In 19.6.3 it matched `mirror` in 3 of 4 scenarios and differed only for a blocking manual job.
- A child with a blocking manual job (`when: manual`, `allow_failure: false`) leaves the bridge `manual` under `mirror` and `running` forever under `depend`; both hold the parent open. Never put such a job in a self-test child.
- `trigger:include:component: $CI_SERVER_FQDN/$CI_PROJECT_PATH/<name>@$CI_COMMIT_SHA` resolves and runs, and so does a child file that itself includes the component at `@$CI_COMMIT_SHA` (measured on 19.6.3).
- The file-per-variant self-test form is not needed: one trigger job per variant with `trigger:include:inputs` (or a generated dynamic child) covers every variant. GL-CAT-02/03 may drop it, keeping one trigger job per variant.
- A child whose rules drop every job does not create an empty pipeline. The trigger job fails with `downstream_pipeline_creation_failed` under every strategy (15 of 15 cells).
- A child does not inherit the parent's `workflow:rules`; a child's own `workflow:rules` or `rules` that test `merge_request_event` drop all its jobs, because `CI_PIPELINE_SOURCE` is `parent_pipeline`. Gate on `$CI_MERGE_REQUEST_ID` instead.
- `trigger:forward:yaml_variables` defaults `true`, `pipeline_variables` defaults `false`. Measured: API-supplied pipeline variable reached neither child nor multi-project pipeline by default.
- `forward: {yaml_variables: false}` also drops the trigger job's own `variables:`; `inherit: {variables: false}` drops only the global ones.
- `needs:pipeline:job` works in a child when the parent passes its id via a trigger variable (`$CI_PIPELINE_ID`); it cannot be used on a trigger job and cannot fetch from multi-project pipelines.
- Child depth is capped at two levels; the third level's trigger job fails with `reached_max_descendant_pipelines_depth`, and without a strategy the ancestors still report `success`.
- Multi-project pipelines have no depth limit and report `CI_PIPELINE_SOURCE == "pipeline"`; children report `parent_pipeline` (both confirmed in jobs).
- `GET /projects/:id/pipelines/:id/bridges` still answered on 19.6.3 but the docs mark it deprecated since 19.2 in favour of `trigger_jobs` (not exercised).

## Findings

### 1. What the docs say (fetched 2026-12-11)

Pages were read through a fetch tool that returns excerpts; wording is quoted only where the excerpt gave it.

- Strategy. "With `strategy: mirror`, the trigger job always has the same status as the downstream pipeline." and "`strategy: depend` is not recommended, because the trigger job status does not always match the" downstream status ([downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)). The page has no history note for either value. The `trigger:strategy` keyword section says `depend` is not recommended in favour of `mirror`, that `mirror` was introduced in GitLab 18.2, and that the default makes the trigger job succeed as soon as the downstream pipeline exists ([CI YAML reference](https://docs.gitlab.com/ci/yaml/#trigger)). Verdict for conflict 29: discouraged, not deprecated; `mirror` is the replacement from 18.2.
- Sources. `CI_PIPELINE_SOURCE`: `parent_pipeline` = "For child pipelines triggered by a parent pipeline.", `pipeline` = "For multi-project pipelines." ([job rules](https://docs.gitlab.com/ci/jobs/job_rules/)). The predefined-variables page only links there ([predefined variables](https://docs.gitlab.com/ci/variables/predefined_variables/)).
- MR rule. "In child pipelines, `$CI_PIPELINE_SOURCE` always has a value of `parent_pipeline`"; use `if: $CI_MERGE_REQUEST_ID`; the parent's `CI_MERGE_REQUEST_*` variables reach child jobs ([downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)).
- Depth. "Parent and child pipelines have a maximum depth of two levels of child pipelines." Multi-project pipelines "are independent, so there are no nesting limits." Hierarchy cap of 1000 downstream pipelines (same page).
- Forward. `yaml_variables`: `true` (default); `pipeline_variables`: `false` (default). Forwarded variables are trigger variables with highest precedence ([CI YAML reference](https://docs.gitlab.com/ci/yaml/#trigger), [downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)).
- Component. "Use `trigger:include:component` to trigger a child pipeline with a CI/CD component as its configuration." Added in 15.9 behind a flag, flag removed in 16.3. `trigger:include:inputs` and `trigger:inputs` (multi-project) arrived in 17.11 ([CI YAML reference](https://docs.gitlab.com/ci/yaml/#trigger), [inputs](https://docs.gitlab.com/ci/inputs/)). The components page recommends testing with `$CI_SERVER_FQDN/$CI_PROJECT_PATH/my-component@$CI_COMMIT_SHA` but does not mention triggers ([components](https://docs.gitlab.com/ci/components/)).
- Not documented: manual or `allow_failure: false` child jobs under `mirror`; empty-child behaviour; `workflow:rules` inheritance. Hence the experiment.
- Masked values: the downstream page says not to use trigger variables for them. Rule text lives in GL-SEC-13; not restated.
- API. The `bridges` route is "deprecated in GitLab 19.2. Use `trigger_jobs` instead." ([jobs API](https://docs.gitlab.com/api/jobs/)).
- MR pipelines. Rules that satisfy `merge_request_event` must sit in `.gitlab-ci.yml` itself; rules from `include:component` do not count ([MR pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)).

### 2. Experiment setup

- Instance: `gitlab/gitlab-ce:19.6.3-ce.0` (`sha256:e77539eb7fdda954ae9abee29c893656b3e9978e123765bab4c409e742a1bc1e`; newest 19.x tag on 2026-12-11 per [Docker Hub CE tags](https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=50&name=19.)); runner `gitlab/gitlab-runner:v19.6.2` (`sha256:0fa41ece7e48be5c2d3fc59339c172f85b0096dd7712d286045bf9cde116c2de`; no 19.6.3 runner tag existed, [Docker Hub runner tags](https://hub.docker.com/v2/repositories/gitlab/gitlab-runner/tags?page_size=100&name=v19.6)), docker executor, `alpine:3.21`, concurrent 8, bound to `127.0.0.1:18929`. Containers, volumes and network were removed afterwards.
- Gap: gitlab.com is 19.7 (brief); behaviour on 19.7 NOT MEASURED. Re-run with the scratch fixtures on a 19.7 instance.
- Fixtures and outputs: `.agents/research/ci-gitlab-pipelines/scratch/gl-downstream/` (`gen.py` generates `fx/comp/.gitlab-ci.yml`; `matrix-bridges.json`, `matrix-summary.txt`, `ext-*.txt`, `fwd-traces.txt`, `nesting.txt`, `mr-parent-80.txt`, `play-manual.txt`, `versions.txt`).
- Matrix project `root/comp` (the component lives in the same project, so `@$CI_COMMIT_SHA` is the pushed commit). 5 trigger types x 3 strategies x 4 child scenarios = 60 trigger jobs: static (`include: child.yml`), dynamic (`include: artifact: dyn.yml, job: generate`), component (`include: component: $CI_SERVER_FQDN/root/comp/job@$CI_COMMIT_SHA` with `inputs`), component-via-wrapper (local file containing that `include: component`), multi-project (`project: root/down, branch: main`). Scenarios: `ok`, `fail` (`exit 1`), `manual` (`when: manual`, `allow_failure: false`), `dropped` (no rule matches).

### 3. Bridge status matrix (read via `GET /projects/1/pipelines/1/bridges`)

Result was identical for all 5 trigger types in every cell (60/60, script in `matrix-summary.txt`).

| strategy | child ok | child fail | child blocking manual | child all jobs dropped |
|---|---|---|---|---|
| none | success | **success** (child failed) | **success** (child manual) | failed `downstream_pipeline_creation_failed`, no child |
| depend | success | failed | **running** (never ends) | failed `downstream_pipeline_creation_failed` |
| mirror | success | failed | **manual** (mirrors child) | failed `downstream_pipeline_creation_failed` |

- After `POST /jobs/:id/play` on the child manual job, both `depend` and `mirror` bridges became `success` (`play-manual.txt`).
- Parent pipeline stayed `running` while any `depend` bridge was `running` or `mirror` bridge `manual`.
- Extra cells (project `root/ext`, `ext-api-49.txt`): child with `allow_failure: true` failing job, and child with `when: manual, allow_failure: true`: bridge `success`, child `success` under both `depend` and `mirror`. So `depend` and `mirror` differ only for a blocking manual job.

Wrong:

```yaml
selftest:
  trigger:
    include: tests/child.yml     # no strategy: parent is green when the child is red
```

Right:

```yaml
selftest:
  trigger:
    include: tests/child.yml
    strategy: mirror             # GitLab 18.2+; bridge status == child status
```

### 4. Components and triggers (queued by ci-gitlab-components)

Question 1: does `trigger:include:component` at `@$CI_COMMIT_SHA` resolve? Yes. Cells `t-comp-*` (direct) and `t-compwrap-*` (a child file holding `include: component: $CI_SERVER_FQDN/root/comp/job@$CI_COMMIT_SHA`) created children with source `parent_pipeline` and ran the template jobs. Evidence: `matrix-bridges.json` (e.g. `t-comp-none-ok` -> pipeline 5 success; `t-compwrap-mirror-ok` -> 19 success).

Right (direct, per-variant inputs, no per-variant file):

```yaml
selftest-fail:
  trigger:
    include:
      - component: $CI_SERVER_FQDN/$CI_PROJECT_PATH/job@$CI_COMMIT_SHA
        inputs: { scen: fail }
    strategy: mirror
```

Question 2: does `mirror` propagate a blocking manual job? Yes: the bridge becomes `manual`, the parent stays open (Section 3). So blocking manual jobs cannot appear in a self-test child; a self-test that wants a negative case must use a failing job, not a manual gate.

Conclusion for GL-CAT-02/03: the file-per-variant form can be dropped. One trigger job per variant with inline `inputs` works, including the dynamic-child form. `trigger:` with `parallel:matrix` over inputs: the yaml page lists `parallel` among trigger-job keywords but it was NOT MEASURED; marked UNVERIFIED. Regression note: a variant that matches no job in the component fails the trigger, which is the desired signal.

### 5. Child `rules` and `workflow:rules`

- The parent's `workflow:rules` (push and api only) did not block a child whose source is `parent_pipeline`: `t-src` created a child and printed `SRC=parent_pipeline` (`fwd-traces.txt`). So the child does not inherit the parent's `workflow:rules`; it is evaluated on its own.
- Child with MR-only job rules (`if: $CI_PIPELINE_SOURCE == "merge_request_event"`): trigger failed `downstream_pipeline_creation_failed` (`t-mrrules`, in MR parent `t-mrsrc`, `mr-parent-80.txt`). The child had zero jobs, so no pipeline.
- Child with its own `workflow: rules: [{if: '$CI_PIPELINE_SOURCE == "merge_request_event"'}]`: same failure (`t-wf`, both api and push parents).
- Child with `rules: [{if: '$CI_MERGE_REQUEST_ID'}]` under a merge-request parent: created and ran, printing `MRID=1 SRC=parent_pipeline` (`t-mrid`, pipeline 81).

Wrong (never runs in a child):

```yaml
job:
  rules: [{ if: '$CI_PIPELINE_SOURCE == "merge_request_event"' }]
```

Right:

```yaml
job:
  rules: [{ if: '$CI_MERGE_REQUEST_ID' }]       # parent's CI_MERGE_REQUEST_* reach the child
```

Required child shape: no `workflow:rules` unless it must run in a source not handled by the parent; at least one job that matches every trigger-variable combination the parent can send; MR logic via `$CI_MERGE_REQUEST_ID`. The parent must itself create an MR pipeline (rules in `.gitlab-ci.yml`, not only in an included component) ([MR pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)).

### 6. Variable hand-off

Measured on child pipelines and on a multi-project downstream (`root/extdown`). Parent: global `PARENT_YAML=yv`, trigger-job `JOBVAR=jv`, pipeline variable `PIPE_VAR=pv` supplied through the pipelines API. Child prints `YV PV SRC JV` (`fwd-traces.txt`):

| trigger config | child | multi-project |
|---|---|---|
| default | `YV=[yv] PV=[] JV=[jv]` | `YV=[yv] PV=[] JV=[jv]` |
| `forward: {yaml_variables: false}` | `YV=[] PV=[] JV=[]` | same |
| `forward: {pipeline_variables: true}` | `YV=[yv] PV=[pv] JV=[jv]` | same |
| `inherit: {variables: false}` | `YV=[] PV=[] JV=[jv]` | not run |

Hand-off rule: pass the minimum by name through the trigger job's `variables:` (or, preferred by the docs, `spec:inputs` via `trigger:include:inputs` / `trigger:inputs`, introduced 17.11, [inputs](https://docs.gitlab.com/ci/inputs/)); set `inherit: {variables: false}` so global variables do not leak; leave `pipeline_variables` at `false`. `yaml_variables: false` removes the job's own variables too, so it is not a way to pass "only these". Child gets `CI_PIPELINE_SOURCE=pipeline` across projects and `parent_pipeline` inside one project. Masked values: see GL-SEC-13. Precedence: trigger variables (pipeline-level) beat project variables and YAML variables ([variables](https://docs.gitlab.com/ci/variables/)). The 19.6.3 instance had no pipeline-variable restriction setting exercised; whether restricted-variable instances reject `pipeline_variables: true` is NOT MEASURED. Multi-project triggers need the triggering user to be allowed in the target project; the job-token allowlist applies when the token calls other endpoints ([job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)); as root the experiment did not hit it, so denial behaviour is NOT MEASURED.

### 7. `needs:pipeline:job` artifact passing

A child job `needs: [{pipeline: $PARENT_PIPELINE_ID, job: gen}]` with `PARENT_PIPELINE_ID: $CI_PIPELINE_ID` set in the trigger job's `variables:` downloaded the parent's artifact and `cat art.txt` printed `artifact-from-parent` (`t-need`, pipeline 71). Docs add: source job must be `success`; the `pipeline` value must be in the same parent-child hierarchy; not usable on a trigger job nor for multi-project pipelines (use `needs:project` there); `optional` arrived in 19.5 ([CI YAML reference](https://docs.gitlab.com/ci/yaml/#needs)). Trigger job ordering matters: the producing job must finish first (stage order `gen` before `test`).

### 8. Nesting depth

Chain parent -> `t-nest` (l1, pipeline 72) -> `l1-next` (l2, pipeline 79) -> `l2-next` (l3): the l3 trigger job failed with `failure_reason: reached_max_descendant_pipelines_depth`, no pipeline created (`nesting.txt`). With no `strategy`, `t-nest` and the l1 pipeline were still `success`. Two child levels allowed; use `mirror` on every level or the failure is invisible above it.

### 9. Not measured

- Merged-results/merge-train parents; gitlab.com 19.7; `trigger_jobs` endpoint; `parallel:matrix` on trigger jobs; denied job-token/permission cases; `trigger:forward` under restricted pipeline variables; `CI_PIPELINE_SOURCE` for a child under a scheduled parent.

## Normative guidance candidates

1. **Rule:** Every `trigger:` job whose result matters declares `strategy: mirror`. **Why:** none lets a red child leave a green parent. **Verify:** count of `trigger:` lines equals count of `strategy: *mirror` lines per file: `git ls-files -z '*.yml' | xargs -0 -r grep -c -E '^ +trigger:'` against `... grep -c -E 'strategy: *mirror'` (differences need a read).
2. **Rule:** Do not write `strategy: depend` in new config; migrate on GitLab 18.2+. **Why:** documented as not recommended; hangs `running` on a blocking manual child. **Verify:** `git ls-files -z | xargs -0 -r grep -n -E 'strategy: *depend'` returns nothing.
3. **Rule:** Self-test children contain no `when: manual` job with `allow_failure: false`. **Why:** bridge stays `manual` (mirror) or `running` (depend); the parent never completes. **Verify:** `git ls-files -z '*.yml' | xargs -0 -r grep -n -B2 -A2 'when: *manual'` read each for `allow_failure: false`.
4. **Rule:** Every trigger variable combination maps to at least one job in the child. **Why:** an all-dropped child fails with `downstream_pipeline_creation_failed`. **Verify:** per-variant dry run: a pipeline in which every trigger job is `success` after pushing (bridges via `GET /projects/:id/pipelines/:id/trigger_jobs`).
5. **Rule:** Never test `merge_request_event` (job `rules`, child `workflow:rules`) in a child file; use `$CI_MERGE_REQUEST_ID`. **Why:** child source is `parent_pipeline`. **Verify:** `git ls-files -z '*.yml' | xargs -0 -r grep -n 'merge_request_event'` and read each hit that a `trigger:include` file reaches.
6. **Rule:** Child files carry no `workflow:rules` unless a job-level rule cannot express the condition. **Why:** the parent's workflow is not inherited, so a copied workflow block drops every job. **Verify:** `git ls-files -z '*.yml' | xargs -0 -r grep -n '^workflow:'` and read hits that appear under a `trigger:include`.
7. **Rule:** Component self-tests trigger the component at `@$CI_COMMIT_SHA` with per-variant `inputs`; do not add one file per variant. **Why:** measured to resolve and to report status faithfully. **Verify:** `git ls-files -z '*.yml' | xargs -0 -r grep -n -E 'component:.*@(main|~latest|\$CI_DEFAULT_BRANCH)'` returns nothing in self-test files.
8. **Rule:** Pass downstream values only by name in the trigger job's `variables:` or as `inputs`; set `inherit: {variables: false}` on trigger jobs; never `forward: {pipeline_variables: true}`. **Why:** defaults forward every global and trigger-job variable (`yaml_variables: true`); pipeline variables are high-precedence and attacker-suppliable. Masking: GL-SEC-13. **Verify:** `git ls-files -z '*.yml' | xargs -0 -r grep -n -E 'pipeline_variables: *true'` returns nothing; every `trigger:` block has `inherit:` nearby (read).
9. **Rule:** Never use `forward: {yaml_variables: false}` to pass a reduced set. **Why:** it also drops the trigger job's own `variables:`. **Verify:** `git ls-files -z '*.yml' | xargs -0 -r grep -n 'yaml_variables: *false'` hits need a read.
10. **Rule:** Artifacts to a child use `needs: [{pipeline: $PARENT_PIPELINE_ID, job: <name>}]` with `PARENT_PIPELINE_ID: $CI_PIPELINE_ID` in the trigger job; multi-project downstream uses `needs:project`. **Why:** `$CI_PIPELINE_ID` is not accepted inside the same pipeline, and `needs:pipeline:job` cannot fetch from multi-project pipelines. **Verify:** `git ls-files -z '*.yml' | xargs -0 -r grep -n -E 'pipeline: *\$CI_PIPELINE_ID'` returns nothing.
11. **Rule:** At most two levels of child pipelines. **Why:** third level fails with `reached_max_descendant_pipelines_depth`. **Verify:** read `trigger:include` chains; a file reached after two hops must not contain `trigger:`.
12. **Rule:** Name the downstream branch for multi-project triggers (`branch:`) and the strategy in the same block. **Why:** default branch is the implicit target; status reporting needs `mirror`. **Verify:** `git ls-files -z '*.yml' | xargs -0 -r grep -n -A3 'project:' | grep -L branch` read.
13. **Rule (GL-FLOW-10 confirmed, extend):** allowed `CI_PIPELINE_SOURCE` literals include `parent_pipeline` and `pipeline`; a rule that names `parent_pipeline` belongs only in a file a `trigger:include` pulls in. **Why:** both values confirmed in jobs. **Verify:** existing GL-FLOW-10 grep; plus `grep -n parent_pipeline` hits sit in child files.
14. **Rule:** Poll bridge status through `trigger_jobs`, not `bridges`. **Why:** `bridges` deprecated 19.2. **Verify:** `git ls-files -z | xargs -0 -r grep -n '/bridges'` returns nothing.

## AI-agent angle

- Omits `strategy`, producing a green parent over a red child. Check: rule 1 grep.
- Writes `strategy: depend` from older tutorials. Check: rule 2 grep.
- Copies parent `workflow:rules` or `merge_request_event` conditions into the child file, which drops every job. Check: rules 5 and 6.
- Assumes `forward:` needs enabling for variables (they flow by default) or that `pipeline_variables: true` is safe. Check: rules 8 and 9.
- Uses `needs: [{pipeline: $CI_PIPELINE_ID}]` or `needs:pipeline:job` toward a multi-project downstream. Check: rule 10.
- Creates three nested levels of `trigger:include`. Check: rule 11.
- Writes one child file per component variant because it believes components cannot be triggered at `@$CI_COMMIT_SHA`. Check: component self-test files hold inputs inline (rule 7).
- Believes a child with no matching jobs is a silent no-op. Check: rule 4.

## Contested / evolving

- `depend` versus `mirror`: docs say not recommended; ruby/markdownlint/opentofu component tests in the fleet's GitLab exemplars still use `depend`. Direction: toward `mirror` since 18.2, no removal announced as of 2026-12. Settled for authoring: `mirror`.
- Pipeline variables: docs push inputs over variables and say to disable pipeline variables when using inputs (17.7+, 17.11 for pipeline inputs). Direction: `trigger:inputs` and `include:inputs` replace `variables:` for hand-off.
- `bridges` endpoint renamed `trigger_jobs` (deprecated 19.2); older tutorials still show `bridges`.
- Behaviour was measured on 19.6.3; gitlab.com is 19.7 and may differ (NOT MEASURED).

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/ci/pipelines/downstream_pipelines/ | Official downstream pipelines page | fetched 2026-12-11 | strategy, depth, `parent_pipeline`, MR advice |
| https://docs.gitlab.com/ci/yaml/ (`#trigger`, `#needs`) | CI/CD YAML reference | 2026-12 | forward defaults, mirror 18.2, trigger keys, needs:pipeline:job |
| https://docs.gitlab.com/ci/jobs/job_rules/ | `CI_PIPELINE_SOURCE` value table | 2026-12 | exact documented values |
| https://docs.gitlab.com/ci/variables/predefined_variables/ | Predefined variables | 2026-12 | links source values |
| https://docs.gitlab.com/ci/components/ | Components docs | 2026-12 | SHA test pattern |
| https://docs.gitlab.com/ci/inputs/ | Inputs | 17.0 GA, 17.11 pipeline inputs | downstream inputs, security stance |
| https://docs.gitlab.com/ci/variables/ | CI/CD variables | 2026-12 | precedence, trigger inheritance |
| https://docs.gitlab.com/ci/jobs/ci_job_token/ | Job token | 2026-12 | cross-project permissions |
| https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/ | MR pipelines | 2026-12 | rules must be in `.gitlab-ci.yml` |
| https://docs.gitlab.com/api/jobs/ | Jobs API | 2026-12 | `bridges` deprecated 19.2, `trigger_jobs` |
| https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=50&name=19. | CE tag list | 2026-12-11 | newest 19.x: 19.6.3-ce.0 |
| https://hub.docker.com/v2/repositories/gitlab/gitlab-runner/tags?page_size=100&name=v19.6 | Runner tag list | 2026-12-11 | runner v19.6.2 |
| local GitLab CE 19.6.3 (scratch dir above) | Own 60-cell experiment | 2026-12-11 | measured status, rules, forward, depth |
