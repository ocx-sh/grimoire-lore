---
title: "Diagnosing GitLab pipelines: statuses, failure reasons, glab retrieval and retry semantics"
topic: ci-diagnose (GitLab half; GitHub twin is ci-diagnose-signals)
agent: ci-diagnose-signals-gitlab
model: claude-sonnet-5-5
date_researched: 2026-12-11
sources_count: 22
scope: |
  Covers: pipeline and job statuses, job and pipeline `failure_reason` values, how a pipeline fails to be created, the `glab`
  and API calls that return the evidence, retry and rerun semantics, `CI_DEBUG_TRACE`, and what gitlab-ci-local can and cannot reproduce.
  Measured on a throwaway GitLab CE 19.6.3 plus runner 19.6.2 (docker executor). Not covered: Functions (`run:`), components,
  merge trains, runner fleet operations, GitLab.com behaviour (gitlab.com is 19.7 as of 2026-12 per the brief; NOT MEASURED, no hosted tokens).
---

# Diagnosing GitLab pipelines

## Contents

1. Summary
2. Findings (1 experiment setup, 2 statuses, 3 failure reasons, 4 never-created pipelines, 5 stuck and waiting, 6 red, timeout, downstream, 7 manual gates, 8 glab retrieval, 9 retry semantics, 10 debug trace, 11 local reproduction, 12 classification table)
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- A pipeline that "was never created" has no pipeline row to read: `workflow:rules` and all-jobs-filtered drops (`filtered_by_workflow_rules`, `filtered_by_rules`) are not persisted. Prove it with `glab ci lint --dry-run --ref <ref>` or `GET /projects/:id/ci/lint?ref=<ref>&dry_run=true`, never with `glab ci status`.
- A pipeline that failed at creation (`config_error`) is a real pipeline with `status: failed`, zero jobs and `yaml_errors: null` in REST. The message lives only in GraphQL `pipeline.errorMessages` or in the lint call. An empty job list is the signature.
- `glab ci lint <file>` without `--dry-run --ref` said "valid" for a `needs:` on a rule-removed job and for a `workflow:rules` that drops the pipeline. Only the dry run catches both.
- Classify a failed job by its `failure_reason`, not by the log. `glab ci get -d` prints the column; the plain REST jobs list carries it too. The 19.6.3 enum holds 58 reasons (see 3); `stuck_or_timeout_failure` is historical data only.
- A pending job with no matching runner shows `pending` and `stuck: true` (GraphQL only) for an hour, then becomes `failed` with `stuck_pending_no_matching_runners`. REST and `glab` show no stuck flag. Read `tags:` against `GET /runners`.
- `waiting_for_resource` is a job status, not a failure. The pipeline stays `running`. Name the holder with `GET /projects/:id/resource_groups/:key/upcoming_jobs` and the running job in the same group.
- `when: manual` outside `rules:` defaults to `allow_failure: true`: the pipeline reports `success` with the gate unrun. Only `allow_failure: false` gives pipeline status `manual` and holds later stages `created`.
- A `trigger:` job (bridge) with `strategy: mirror` fails with `failure_reason: unknown_failure` on 19.6.3. Go down: `GET /pipelines/:id/bridges`, then the `downstream_pipeline.id`, then that pipeline's jobs. `glab ci get` on the parent prints an empty job table.
- `glab ci view` needs a TTY and refuses to run otherwise. Agents use `glab ci status`, `glab ci get -d`, `glab ci trace <job-id>`.
- `glab ci status` exits 1 on a failed pipeline. `--fail-on-manual blocking` exits 1 only for a blocking manual job that did not run. `all` exits 1 even on a green pipeline with an optional manual job.
- A job retry (`glab ci retry`, `POST /jobs/:id/retry`) stays in the same pipeline, on the same SHA, with the same pipeline variables and the config snapshot of that pipeline. It does NOT pick up a fix commit. Only a new pipeline does.
- Retry is evidence only for infrastructure reasons (`runner_*`, `stuck_*`, `no_updates_*`, `server_timeout_*`, `api_failure`, `scheduler_failure`). Never retry `script_failure`, `job_execution_timeout` or `config_error` expecting a different result. At most once per job per SHA.
- Retrying a bridge job creates a new downstream pipeline that replaces the old one in the graph (observed: downstream 9 replaced by 19).
- `CI_DEBUG_TRACE: "true"` dumped an unmasked project variable verbatim into the trace; masked values stayed `[MASKED]`. A Reporter got 403 on that job's trace. Forbid it (GL-SEC-09) except in a throwaway project on a private log.
- gitlab-ci-local 4.78.0 reproduced the script failure and a YAML syntax error. It did not reproduce the `needs` creation failure (`--list` and a run both passed), the `workflow:rules` drop, the 1-minute `timeout`, tag matching, or `resource_group` (GL-GATE-11). `--validate-dependency-chain` alone caught the `needs` defect.
- Minimum evidence for a diagnosis: pipeline id and URL, SHA, `source`, the status pair (pipeline, job), the exact `failure_reason`, and the last 20 trace lines or the lint error. Anything else is opinion.

## Findings

### 1. Experiment setup (measured)

Docs read and observations dated 2026-12-11. Instance: `gitlab/gitlab-ce:19.6.3-ce.0`, digest `sha256:e77539eb7fdda954ae9abee29c893656b3e9978e123765bab4c409e742a1bc1e` (the highest 19.x tag on the Docker Hub tags API that day, [tags](https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=25&name=19.)). Runner `gitlab/gitlab-runner:v19.6.2` digest `sha256:0fa41ece7e48be5c2d3fc59339c172f85b0096dd7712d286045bf9cde116c2de`, docker executor, default image `alpine:3.20` (`sha256:d9e853e87e55526f6b2917df91a2115c36dd7c696a35be12163d44e6e2a4b6bc`), network mode set to the throwaway network, `concurrent = 4`. Same minor as the server (19.6). `glab 1.138.0`, `gitlab-ci-local 4.78.0`, Docker 29.10.0. Server booted with the brief's `GITLAB_OMNIBUS_CONFIG` (puma 0 workers, sidekiq 5, prometheus off), bound to `127.0.0.1` only, healthy in about 8 minutes. Gap to gitlab.com (19.7 as of 2026-12): NOT MEASURED. The runner is 19.6.2, one patch behind the server.

All containers, volumes and the network were removed at the end. Planted fixtures, API dumps and traces: `.agents/research/ci-diagnose/scratch/ci-diagnose-signals-gitlab/` (`fixtures/`, `out/`, `docs/`, `glcl/`).

### 2. Pipeline and job statuses

Pipeline `status` values per the [Pipelines API](https://docs.gitlab.com/api/pipelines/): `created`, `waiting_for_resource`, `preparing`, `waiting_for_callback`, `pending`, `running`, `success`, `failed`, `canceling`, `canceled`, `skipped`, `manual`, `scheduled`. Job statuses ([Jobs API](https://docs.gitlab.com/api/jobs/)):

| Status | Official meaning | Seen locally |
|---|---|---|
| `created` | "Job has been created but not yet processed." | `ship` job behind a blocking manual (pipeline 11) |
| `pending` | "Job is in the queue waiting for a runner." | job on tag `nomatch-gpu` (pipeline 3) |
| `preparing` | "Runner is preparing the execution environment." | not provoked (needs secrets or an environment prepare step) |
| `waiting_for_resource` | "Job is waiting for resources to become available." | `deploy-b` (pipeline 18) while `deploy-a` ran |
| `waiting_for_callback` | "Job is waiting for a callback from an external service." | not provoked |
| `manual` | "Job requires manual action to start." | `approve` (pipelines 7 and 11) |
| `scheduled` | "Job has been scheduled but execution hasn't started." | not provoked (`when: delayed`) |
| `canceling` | "Job is being canceled but `after_script` is running." | not provoked |
| `skipped` | "Job was skipped due to conditions or dependencies." | not seen: rule-removed jobs are never created |

Pipeline-level quirks measured on 19.6.3:

- Pipeline status is `manual` ("waiting for manual action") only while a blocking manual job holds the pipeline (pipeline 11). With a plain `when: manual` job the pipeline was `success` and the later stage ran (pipeline 7, `ship` success, `approve` still `manual`).
- A pipeline created by `POST /projects/:id/pipeline` has `source: api` and begins at `created`. Child pipelines have `source: parent_pipeline` ([API: "To return child pipelines, set `source` to `parent_pipeline`"](https://docs.gitlab.com/api/pipelines/)).
- A pipeline with no jobs because of a skip directive is `skipped` ([pipelines docs: "The pipeline status is **Skipped** in the UI, and `skipped` in the API"](https://docs.gitlab.com/ci/pipelines/)). Not provoked here.

### 3. Failure reasons (job and pipeline)

The jobs API page does not define `failure_reason`; it only shows `script_failure` and `stuck_or_timeout_failure` in samples ([Jobs API](https://docs.gitlab.com/api/jobs/)). The authoritative list is the server enum. I read it from the 19.6.3 image: `app/models/concerns/enums/ci/commit_status.rb` (copy: `scratch/.../out/commit_status_enum.rb`). The documented subset a user may target is the [`retry:when` list](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md).

Job `failure_reason` values grouped by owner of the fix (19.6.3 enum, `unknown_failure` is stored as null):

| Group | Values | Meaning for a diagnosis |
|---|---|---|
| Your script or config | `script_failure`, `missing_dependency_failure`, `rules_parse_failure`, `runner_configuration_error` (new in 19.1: invalid image, tag or pull policy) | change the repo |
| Timeouts | `job_execution_timeout` (runner side, seen), `job_execution_server_timeout`, `server_timeout_running`, `server_timeout_canceling` | job `timeout:` or runner limit; the docs mark `job_execution_timeout` in `retry:when` as deprecated in 19.1 |
| Never got a runner | `stuck_pending_with_matching_runners`, `stuck_pending_no_matching_runners`, `no_matching_runner`; legacy `stuck_or_timeout_failure` | runner tags, capacity, protection |
| Hung while running | `no_updates_running`, `no_updates_canceling` | runner lost or script silent for 30 min |
| Infrastructure | `runner_system_failure`, `runner_external_dependency_failure` (seen: image pull DNS failure), `runner_interrupted`, `runner_unsupported`, `api_failure`, `scheduler_failure`, `data_integrity_failure`, `unmet_prerequisites`, `stale_schedule`, `archived_failure`, `runtime_environment_unavailable` | retry once, then escalate to the runner or instance owner |
| Policy or limits | `ci_quota_exceeded`, `user_blocked`, `project_deleted`, `pipeline_loop_detected`, `trace_size_exceeded`, `builds_disabled`, `ip_restriction_failure`, `job_token_expired`, `id_token_burned_project_path`, `protected_environment_failure`, `deployment_rejected`, `failed_outdated_deployment_job`, `environment_creation_failure`, `forward_deployment_failure` (deprecated) | settings or permissions, not code |
| Bridge (trigger job) only | `insufficient_bridge_permissions`, `downstream_bridge_project_not_found`, `invalid_bridge_trigger`, `downstream_pipeline_creation_failed`, `reached_max_descendant_pipelines_depth`, `reached_max_pipeline_hierarchy_size`, `reached_downstream_pipeline_trigger_rate_limit`, `downstream_project_trigger_resolved_to_empty`, `insufficient_upstream_permissions`, `upstream_bridge_project_not_found` | trigger definition |
| Secrets and others | `secrets_provider_not_found`, `secrets_manager_access_denied`, `secrets_manager_source_not_accessible`, `pipeline_variables_file_missing`, `job_router_failure`, `duo_workflow_*` | provider or settings |

Legacy aliasing: the 19.6.3 source comment says a legacy reason "behaves as an alias" for the reasons that replaced it in `retry:when`, while new jobs are written with the specific value. The docs say `stuck_or_timeout_failure` is "preserved for historical data only" in 19.0 and later, and `job_execution_timeout` is deprecated for `retry:when` in 19.1 in favour of `server_timeout_running` and `server_timeout_canceling` ([YAML reference, retry:when](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md)). Measured: a runner-enforced timeout on 19.6.3 still wrote `job_execution_timeout` (job 2). A server-side drop writes `server_timeout_running` (docs; NOT MEASURED, needs a job that stops reporting for timeout plus 15 minutes).

Pipeline `failure_reason` (server enum `app/models/concerns/enums/ci/pipeline.rb`, 19.6.3): `unknown_failure`, `config_error`, `external_validation_failure`, `user_not_verified`, `size_limit_exceeded`, `job_activity_limit_exceeded`, `deployments_limit_exceeded`, `project_deleted`, `filtered_by_rules`, `filtered_by_workflow_rules`, `composite_identity_forbidden`, `pipeline_ref_creation_failure`, `filtered_by_no_pipeline`, `gitaly_unavailable`, `seed_timeout`. The same file's `persistable_failure_reasons` removes `filtered_by_rules`, `filtered_by_workflow_rules`, `filtered_by_no_pipeline` and `gitaly_unavailable`: those pipelines are never stored (see 4).

### 4. Pipeline not created, or created dead

Three different things look alike ("my push shows no green check"). Each was planted and measured.

| Plant | Pipeline row | REST `status` / `yaml_errors` | Where the reason lives |
|---|---|---|---|
| `needs:` on a job whose `rules` removed it (pipeline 4, branch `needs-removed`) | exists, 0 jobs, `started_at: null`, `finished_at == created_at` | `failed` / `null` | GraphQL `failureReason: "The pipeline failed due to an error on the CI/CD configuration file."` and `errorMessages.nodes[].content: "'test' job needs 'build' job, but 'build' does not exist in the pipeline. ... use needs:optional."` |
| invalid YAML (pipeline 5) | exists, 0 jobs | `failed` / `null` | `errorMessages`: `.gitlab-ci.yml: (): did not find expected key while parsing a block mapping at line 2 column 3` |
| `workflow:rules` matches nothing (branch `workflow-none`) | none: `GET /pipelines?ref=workflow-none` is empty | none | `GET /ci/lint?ref=workflow-none&dry_run=true` returns `"The pipeline did not run. Review the workflow:rules configuration for the pipeline."` |

Commands that produced this (scratch `out/graphql-p4.json`, `out/lint-*.json`):

```bash
# creation failure: REST hides the message, GraphQL has it
curl -s -H "PRIVATE-TOKEN: $T" -H 'Content-Type: application/json' $HOST/api/graphql \
  -d '{"query":"{ project(fullPath:\"root/diag\"){ pipeline(iid:\"4\"){ status failureReason errorMessages{nodes{content}} } } }"}'
# never created: dry-run the ref
curl -s -H "PRIVATE-TOKEN: $T" "$HOST/api/v4/projects/1/ci/lint?ref=workflow-none&dry_run=true"
glab ci lint .gitlab-ci.yml --dry-run --ref workflow-none        # exit 1, same message
```

Wrong versus right lint (measured, `out/glab-api-lint*.txt`):

```text
WRONG  glab ci lint fixtures/needs-removed.yml                   -> "CI/CD YAML is valid!"  exit 0
WRONG  glab ci lint fixtures/workflow-none.yml                   -> "CI/CD YAML is valid!"  exit 0
RIGHT  glab ci lint fixtures/needs-removed.yml --dry-run --ref needs-removed
       -> "'test' job needs 'build' job, but 'build' does not exist ..."  exit 1
RIGHT  glab ci lint fixtures/workflow-none.yml --dry-run --ref workflow-none
       -> "The pipeline did not run. Review the workflow:rules configuration ..."  exit 1
```

`glab ci status -b workflow-none` and `glab ci get -b workflow-none` fail with "no pipeline found for branch workflow-none and failed to find associated merge request" (exit 1). That text means "no row", it does not say why. The [debugging page](https://docs.gitlab.com/ci/debugging/) gives the same two causes: "If a pipeline did not run, it's likely that all the jobs had `rules` or `only/except` that blocked them" and "your `workflow: rules` configuration blocked the pipeline". It also says "The pipeline shows a `yaml invalid` badge and does not start running if any syntax or formatting problems are found". On 19.6.3 the API status is `failed`, not a separate value.

A skipped pipeline by commit message: the pipeline row exists with status `skipped` ([docs](https://docs.gitlab.com/ci/pipelines/)). Not provoked here.

### 5. Stuck and waiting

Pending with no matching runner (branch `stuck-tags`, job `tags: [nomatch-gpu]`, pipeline 3): REST job `status: pending`, `runner: null`, `failure_reason: null`. GraphQL `jobs.nodes[].stuck` returned `true` (`out/graphql-stuck.json`). The UI message and the `stuck` flag are absent from REST and from `glab`. Drop thresholds from the [job troubleshooting page](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/jobs/job_troubleshooting.md): pending 24 h with matching runners (`stuck_pending_with_matching_runners`), pending 1 h with no matching runner (`stuck_pending_no_matching_runners`), running or canceling 30 minutes with no updates (`no_updates_running`, `no_updates_canceling`), configured `timeout` plus 15 minutes (`server_timeout_running`, `server_timeout_canceling`).

I did not wait an hour. I backdated the pending-queue row on the throwaway instance and ran the server's own sweeper:

```bash
docker exec $GL gitlab-rails runner "Ci::PendingBuild.where(build_id: 3).update_all(created_at: 2.hours.ago); \
  Ci::StuckBuilds::DropPendingService.new.execute; b=Ci::Build.find(3); puts b.status, b.failure_reason"
# -> failed / stuck_pending_no_matching_runners      (SIMULATED clock, real service code, out/stuck-drop.txt)
```

Afterwards pipeline 3 was `failed` and `glab ci trace` printed an empty log: a job that never ran has no trace. Backdating `created_at` on the build alone did nothing; the 1 h branch reads `Ci::PendingBuild.created_at` (source: `drop_pending_service.rb` in the image).

`resource_group` wait (pipeline 18, `deploy-a` and `deploy-b` in group `prod`): `deploy-b` showed `waiting_for_resource`, pipeline stayed `running`, `glab ci get -d` and `glab ci status` printed the status verbatim. `GET /projects/1/resource_groups` listed `{"key":"prod","process_mode":"unordered"}` and `GET /resource_groups/prod/upcoming_jobs` listed job 26. Nothing in the job trace says who holds the resource: the holder is the other running job of the group (`out/glab-rg-waiting.txt`). The docs' recovery for a held group is an administrator rails console snippet ([job troubleshooting, "Job using `resource_group` gets stuck"](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/jobs/job_troubleshooting.md)); an agent must not run it.

### 6. Red, timeout, image pull, downstream

| Plant | Job status | `failure_reason` | Trace tell |
|---|---|---|---|
| `exit 3` (pipeline 1) | `failed` | `script_failure` | `$ exit 3`; the closing line is `ERROR: Job failed: exit code N` (N=1 seen on the retry-probe job; this trace was cut before it) |
| `timeout: 1 minute`, `sleep 150` (pipeline 2) | `failed` after 62.8 s | `job_execution_timeout` | trace text not captured (UNVERIFIED); the API reason is the signal |
| `image: registry.invalid/...` (pipeline 16) | `failed` | `runner_external_dependency_failure` | `ERROR: Job failed: failed to pull image ... no such host`; three pull attempts, 2 s apart |
| child pipeline fails under `strategy: mirror` (pipeline 8) | bridge `child-trigger` `failed` | `unknown_failure` | none: the bridge has no trace |

The image-pull row confirms the 19.1 change: the docs say some failures moved "from `script_failure` to the more accurate `runner_configuration_error`" and "from `runner_system_failure` to ... `runner_external_dependency_failure`" ([retry:when](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md)). An old retry rule written `when: runner_system_failure` no longer catches a registry DNS failure on 19.6.

Downstream pipelines. Both strategies produced the same bridge `failure_reason: unknown_failure` and `failed` status when the child job failed (`depend-trigger` and `child-trigger`, `out/third-dump.txt`). The bridge never carries the root cause. Procedure: `GET /projects/:id/pipelines/:id/bridges` (field `downstream_pipeline.id`), then `GET /pipelines/<downstream>/jobs`. `glab ci get -b mirror-child -d` printed an empty `# Jobs:` table for the parent, because bridges are not listed. The docs: `mirror` "mirrors the status of the downstream pipeline exactly"; `depend` is "Not recommended"; with `depend` an `allow_failure: true` failed downstream job shows the trigger as `success` ([trigger:strategy](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md); [downstream pipelines](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/pipelines/downstream_pipelines.md)).

Trace retrieval: `glab ci trace <job-id>` streams a finished job's whole log with no TTY (seen on job 1, exit 0, runner timestamps and `section_start` lines). `GET /projects/:id/jobs/:id/trace` returns the same text; 404 if the job has no log ([Jobs API](https://docs.gitlab.com/api/jobs/)).

### 7. Manual gates and `allow_failure`

Rules from the [YAML reference](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md): "The default value for `allow_failure` is `true` with `when: manual`. The default value changes to `false` with `rules:when: manual`." Measured both sides:

```yaml
# WRONG if the gate must stop the release: pipeline ends `success`, ship runs (pipeline 7)
approve:
  stage: gate
  when: manual
  script: [echo approved]
# RIGHT: blocking. Pipeline status `manual`, ship stays `created` (pipeline 11)
approve:
  stage: gate
  when: manual
  allow_failure: false
  script: [echo approved]
```

`glab ci status` for pipeline 11: `Pipeline state: manual`, exit 0. With `--fail-on-manual blocking` it printed `Manual jobs that did not run: • approve [gate] (blocking)` and exited 1 ([glab ci status](https://docs.gitlab.com/cli/ci/status/): "`blocking` (a blocking manual job did not run)", "`all` (any manual job did not run)"). On pipeline 7 (green, optional gate) `--fail-on-manual all` also exited 1. A manual-held pipeline is not a failure and not a flake; the next step is a human decision (GL-FLOW-09).

### 8. glab retrieval (glab 1.138.0)

Command pages read: [glab ci](https://docs.gitlab.com/cli/ci/), [view](https://docs.gitlab.com/cli/ci/view/), [get](https://docs.gitlab.com/cli/ci/get/), [status](https://docs.gitlab.com/cli/ci/status/), [trace](https://docs.gitlab.com/cli/ci/trace/), [retry](https://docs.gitlab.com/cli/ci/retry/). Setup for a non-default host, measured: `GITLAB_HOST=host:port GITLAB_TOKEN=... API_PROTOCOL=http` plus `-R group/project`. Without `API_PROTOCOL=http`, glab used `https://` against a plain-HTTP server and every call failed with `tls: first record does not look like a TLS handshake`.

| Need | Command (measured) | Output and exit |
|---|---|---|
| Pipeline state of a branch | `glab ci status -b <ref> -R g/p` | job lines, `Pipeline state: failed`, exit 1 when failed |
| One-shot full detail | `glab ci get -b <ref> -d` (or `-p <id>`) | header with `source`, `sha`, then `ID Name Stage Status Duration Failure reason URL`; `yaml Errors:` is blank even for a `config_error` pipeline |
| Machine form | `glab ci get -b <ref> -F json` / `--jq` | the pipeline object |
| Log of a job | `glab ci trace <job-id>` | whole log; `-b`/`-p` select by branch or pipeline; a job name is accepted in the docs |
| Retry one job | `glab ci retry <job-id>` | `Retried job (ID: 21), status: pending, ref: retry-probe` |
| New pipeline on a ref | `glab ci run -b <ref>` | `Created pipeline (id: 15), status: created` (latest SHA of the ref) |
| Lint | `glab ci lint [file] --dry-run --ref <ref>` | exit 1 and the server message |
| Anything else | `glab api projects/<id>/pipelines/<pid>/bridges` | raw JSON; `glab api` has no `--jq` flag in 1.138.0 (`unknown flag: --jq`), pipe to `jq` |
| Interactive graph | `glab ci view` | "ci view requires an interactive terminal (TTY)"; do not use headless |

Gaps `glab` leaves, each needing the API: the config-error message (GraphQL), the stuck flag (GraphQL), bridges and downstream pipelines (`/bridges`), resource-group holder (`/resource_groups/:key/upcoming_jobs`), `include_retried` job history (`GET /pipelines/:id/jobs?include_retried=true`). Pipeline list filter: `GET /projects/:id/pipelines?ref=&status=&source=` ([API](https://docs.gitlab.com/api/pipelines/)). `glab ci get --with-variables` "Requires the Maintainer role" ([get](https://docs.gitlab.com/cli/ci/get/)); do not print variables into a report.

### 9. Retry semantics (measured)

Fixture `retry-probe`: job prints `$CI_COMMIT_SHA`, `$FOO`, a config marker `v1`, then `test -f marker.txt` (fails). Pipeline 13 was created through `POST /pipeline` with variable `FOO=one`. A fix commit (adds `marker.txt`, bumps the marker to `v2`) was pushed to the branch, then the failed job was retried (`out/retry-job19-trace.txt`, `out/retry-pipeline-dump.txt`):

| Action | Pipeline | SHA run | `FOO` | Config marker | Result |
|---|---|---|---|---|---|
| original job 17 | 13 | `3a3a17da` | `one` | v1 | failed |
| `POST /jobs/17/retry` (new job 19) | 13 (same) | `3a3a17da` | `one` | v1 | failed again |
| `POST /pipelines/13/retry` (new job 20) | 13 (same) | `3a3a17da` | `one` | v1 | failed again |
| `glab ci retry 20` (new job 21) | 13 (same) | same | `one` | v1 | same (job created; not re-awaited) |
| push of the fix commit | 14 (new, `source: push`) | `03da65b8` | empty | v2 | passed |
| `glab ci run -b retry-probe` | 15 (new, `source: api`) | `03da65b8` | empty | v2 | passed |

Conclusions: a retry reuses the pipeline's commit, its stored job definition (not the branch tip) and its pipeline variables, and appends a job row (old rows remain with `include_retried=true`). `POST /pipelines/:id/retry` "Retries failed or canceled jobs in a pipeline" and "If there are no failed or canceled jobs in the pipeline, calling this endpoint has no effect" ([Pipelines API](https://docs.gitlab.com/api/pipelines/)); it is therefore useless on a `config_error` pipeline (docs-only claim, NOT MEASURED). A new pipeline on the ref does not inherit variables; pass them again with `POST /pipeline` `variables` (pipeline variables may be restricted by GL-SEC-10). A manual job retried with variables can keep or change them ([job control](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/jobs/job_control.md)). Who the retried job runs as: UNVERIFIED (not read from a response; the retried job's `user` field was not compared).

Bridge retry: `POST /jobs/9/retry` on the `child-trigger` bridge returned 201 with a new bridge (27) and a new downstream pipeline 19; the old downstream 9 dropped out of the parent's bridge list ([docs: "You can recreate a downstream pipeline by retrying its corresponding trigger job. The newly created downstream pipeline replaces the current downstream pipeline"](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/pipelines/downstream_pipelines.md)).

Automatic retry keyword: `retry: 0|1|2`, "By default, all failure types cause the job to be retried"; narrow it with `retry:when` and `retry:exit_codes` ([YAML reference](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md)). `CI_JOB_RETRY_COUNT` appears in the job environment (seen in the debug trace). A green job after `retry:` hides the first failure from the pipeline badge; read `include_retried=true` before calling a pipeline "never failed".

Flaky: GitLab has no run-attempt counter like GitHub's. The evidence is several job rows with the same `name` in one pipeline (same SHA), some failed and one passed, through `include_retried=true`. Same SHA, same reason, different outcome is a flake candidate; `script_failure` twice is not.

### 10. Debug logging (`CI_DEBUG_TRACE`)

The current docs live at `variables_troubleshooting` (not under the `/ci/variables/` anchor the brief cites, which no longer has the section): "Debug logging can be a serious security risk. The output contains the content of all variables available to the job", and it is "visible in job logs" ([Enable debug logging](https://docs.gitlab.com/ci/variables/variables_troubleshooting/#enable-debug-logging); [raw](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/variables/variables_troubleshooting.md)). Access is limited to Developer, Maintainer or Owner when the variable comes from `.gitlab-ci.yml` or the UI, but "If you add `CI_DEBUG_TRACE` as a local variable to runners, debug logs generate and are visible to all users with access to job logs. The permission levels are not checked by the runner".

Measured (job 24, fixture `debug-trace`, project variables `FAKE_PLAIN` unmasked and `FAKE_MASKED` masked, both invented values):

- Trace grew to 1,190 lines. `FAKE_PLAIN=plain-demo-value-123` appeared in clear, many times (`out/debug-trace-full.txt`). `FAKE_MASKED`, `CI_JOB_TOKEN`, `CI_REGISTRY_PASSWORD` stayed `[MASKED]` because the runner masks the exact string (GL-SEC-09 rationale: transforms leak).
- A Reporter-role user got `403 {"message":"403 Forbidden"}` on `GET /jobs/24/trace`, and `200` on the trace of an ordinary job.

Rule for a diagnosing agent: forbidden by default (GL-SEC-09 already lists `CI_DEBUG_TRACE` and `CI_DEBUG_SERVICES`). Allowed only when all hold: private project, log viewers are all members who may already see the secrets, the trace is deleted afterwards ([docs: delete job logs with debug output](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/variables/variables_troubleshooting.md)), and the human who owns the project approved the exact retry. It never goes into the committed `.gitlab-ci.yml`; set it on the retry or on a throwaway branch.

### 11. What gitlab-ci-local reproduces (4.78.0, `scratch/.../glcl/`, `out/glcl-*.txt`)

| Class | gitlab-ci-local result | Platform result | Verdict |
|---|---|---|---|
| script failure | `fail finished in 10 ms FAIL 3` | `script_failure` | reproduces |
| invalid YAML | `YAMLException: bad indentation of a mapping entry (4:4)` | `config_error`, different message | reproduces the failure, not the text |
| `needs:` on rule-removed job | `--list` shows `test` with needs `[build]`; `gitlab-ci-local test` printed `PASS` | pipeline `failed`, no jobs | does NOT reproduce; `--validate-dependency-chain` printed `build is when:never, but its needed by test` |
| `workflow:rules` drop | `--list` lists `job` | no pipeline | does NOT reproduce (GL-GATE-11) |
| `timeout: 1 minute` | job still running at 79 s; killed only by my wall cap, printed `PASS` | `job_execution_timeout` at 62.8 s | does NOT reproduce (GL-GATE-11) |
| unmatched `tags:` | job listed and runnable | pending, stuck | does NOT reproduce (no runner matching) |
| `resource_group` | not exercised | `waiting_for_resource` | does NOT reproduce (GL-GATE-11) |
| blocking manual | `--list` shows `approve manual`, `allow_failure false` | pipeline `manual` | listing only |
| `trigger:` with `strategy: mirror` | not run; GL-GATE-06 applies only to `run:` | bridge `failed` | NOT MEASURED |

GL-GATE-11 ([ci-testing.md](../ci-testing.md)) bans claiming gitlab-ci-local verified `workflow:rules` suppression, `resource_group`, `timeout`, `id_tokens`, `CI_JOB_TOKEN` scope, protected refs, masking or undeclared inputs; the table confirms three of those. The server-side ladder stays: CI Lint dry run, then gitlab-ci-local for script logic, then a retry on a private log, then a scratch project or MR (the order in GL-GATE-11). Setup traps (GL-GATE-12 owns them): without `git remote set-head`, gitlab-ci-local prints `Unable to retrieve default remote branch`; harmless but noisy.

### 12. Classification table (aligned row for row with the GitHub twin)

The GitHub twin's classes are: workflow never ran, job queued forever, red step, timed out versus cancelled, skipped, flaky, slow. Row ids G1 to G10 below map to those; `ci-diagnose` keeps one procedure and swaps the command column.

| Id | Symptom | Status or `failure_reason` | First command | Likely owner rule |
|---|---|---|---|---|
| G1 | push shows no pipeline at all | no row; `filtered_by_workflow_rules` or `filtered_by_rules` (not stored) | `glab ci lint --dry-run --ref <ref>`; list `GET /pipelines?ref=` empty | GL-FLOW-03, GL-FLOW-06, GL-FLOW-19 |
| G2 | pipeline red, zero jobs | pipeline `failed`, `config_error`, `errorMessages` | GraphQL `pipeline(iid){ errorMessages{nodes{content}} }` or lint dry run | needs on removed job: GL-FLOW-15; YAML: GL-GATE-01, GL-GATE-02; component body: GL-GATE-03 |
| G3 | job pending, never starts | job `pending`, GraphQL `stuck: true`; later `stuck_pending_no_matching_runners` (1 h) or `stuck_pending_with_matching_runners` (24 h) | `glab ci get -p <id> -d` then compare `tags:` with `GET /runners` | GL-SEC-20, runner owner |
| G4 | job waits for a lock | job `waiting_for_resource`, pipeline `running` | `glab ci get -d`; `GET /resource_groups/<key>/upcoming_jobs` | none; GL-GATE-11 (cannot reproduce locally) |
| G5 | red step | job `failed`, `script_failure` | `glab ci trace <job-id>`; last 20 lines | shell rules (SH-CI); GL-GATE-01 for local replay |
| G6 | timed out | `job_execution_timeout` (runner), `server_timeout_running`, `no_updates_running` | `glab ci get -d`; compare `timeout:` with duration | GL-GATE-11 (no local reproduction); no owner row for `timeout:` |
| G7 | image or runner setup failed | `runner_external_dependency_failure`, `runner_configuration_error`, `runner_system_failure`, `runner_interrupted` | `glab ci trace <job-id>` | GL-SEC-18, GL-SEC-19 (image pins), runner owner |
| G8 | pipeline waiting, later stages `created` | pipeline `manual`; or `success` with a skipped optional gate | `glab ci status --fail-on-manual blocking` | GL-FLOW-09 |
| G9 | parent red, root cause absent | bridge `failed`, `unknown_failure` (seen) or a bridge-only reason | `GET /pipelines/<id>/bridges` then `/pipelines/<downstream>/jobs`; `glab ci trace <child-job-id>` | GL-CAT-03 |
| G10 | flaky | same name, several rows in one pipeline, different results | `GET /pipelines/<id>/jobs?include_retried=true`; same SHA | retry policy below; infra reasons go to the runner owner |
| G11 | slow | `duration`, `queued_duration` on pipeline and job JSON (seen as fields on pipelines and jobs) | `glab ci get -F json --jq` or the jobs API; cache hits via the trace | GL-SEC-17 (cache keys); not measured further |
| G12 | skipped | job absent (rule-removed jobs are never created); job `skipped` (dependency); pipeline `skipped` (skip directive) | `glab ci get -d`; lint dry run for the ref and `source` | GL-FLOW-02, GL-FLOW-06 |

Retry decision per row: G1, G2, G5 and G6 never; G3 only after the runner owner changes tags or capacity; G7 and the infrastructure reasons once; G4 never (wait or release the holder); G8 run the gate through a human; G9 retry the bridge only when the downstream reason was infrastructure; G10 only the diagnosis of the rows, not a fix.

## Normative guidance candidates

1. **Classify by `failure_reason` first.** Quote the exact job `failure_reason` from `glab ci get -d` or the jobs API before any theory. Rationale: the log can mislead (timeouts and pulls both end in `ERROR: Job failed`). Verify: the diagnosis text contains one literal value from the 19.x enum; reject a diagnosis with only "failed".
2. **Treat a red pipeline with zero jobs as a creation failure.** Read `errorMessages` through GraphQL (`pipeline(iid:"N"){ errorMessages{nodes{content}} }`) or run the lint dry run; never read `yaml_errors` in REST (null). Rationale: REST hides the cause (measured). Verify: grep the diagnosis for the message text; `GET /pipelines/:id/jobs` returned `[]`.
3. **Prove "no pipeline" with a dry run.** Use `glab ci lint .gitlab-ci.yml --dry-run --ref <ref>` or `GET /projects/:id/ci/lint?ref=<ref>&dry_run=true`. Never conclude "valid" from `glab ci lint` without `--dry-run --ref`. Rationale: static lint printed valid for both measured creation failures. Verify: `git ls-files -z '*.md' '*.sh' '*.yml' | xargs -0 -r grep -n -E 'glab ci lint' | grep -v -E -- '--dry-run'` is empty in scripts and docs.
4. **Never use `glab ci view` headless.** Use `glab ci status`, `glab ci get -d`, `glab ci trace <job-id>`. Rationale: `ci view requires an interactive terminal (TTY)`. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'glab ci view'` hits only prose that says it needs a TTY.
5. **Set `API_PROTOCOL` and `-R` for a non-default host.** For a self-managed HTTP instance export `GITLAB_HOST`, `GITLAB_TOKEN`, `API_PROTOCOL=http`. Rationale: otherwise TLS handshake errors hide the real status. Verify: reading heuristic; a diagnosis that quotes a `tls: first record does not look like a TLS handshake` error has the wrong protocol.
6. **Find a downstream failure through `/bridges`.** For `trigger:` jobs, call `GET /projects/:id/pipelines/:id/bridges`, follow `downstream_pipeline.id`, then read that pipeline's jobs. Rationale: bridges carry `unknown_failure` and `glab ci get` omits them. Verify: the diagnosis names a child job id and its `failure_reason`, not the bridge's.
7. **Say "stuck" only with `stuck: true` plus the tag comparison.** Pending for less than 1 h is queueing, not a defect. Compare job `tags:` with `GET /runners`. Rationale: the drop sweeper acts at 1 h and 24 h. Verify: quote both lists.
8. **Name the resource-group holder.** A `waiting_for_resource` diagnosis quotes the running job in the same group (`GET /resource_groups/<key>/upcoming_jobs` plus the pipeline jobs). Never run the admin rails snippet. Rationale: the status is not a fault; the holder is the cause. Verify: holder job id in the report.
9. **Give every gating manual job an explicit `allow_failure`.** `when: manual` outside `rules` defaults to `true`, inside `rules` to `false`. Rationale: measured green pipeline with the gate unrun. Verify (GL-FLOW-09): `git ls-files -z '*.yml' | xargs -0 -r grep -n -B2 -A3 -E 'when:[[:space:]]*manual'` and check an `allow_failure:` line nearby.
10. **Read `--fail-on-manual` before calling a pipeline done.** In a release or verification script use `glab ci status --fail-on-manual blocking` and treat exit 1 as "waiting for a human", not as a fault. Rationale: exit 0 with pipeline `manual` otherwise. Verify: grep scripts for `glab ci status` and require the flag when the pipeline has a manual job.
11. **A retry is evidence about infrastructure only.** Retry once per job per SHA, and only for `runner_*`, `stuck_*`, `no_updates_*`, `server_timeout_*`, `api_failure`, `scheduler_failure`. A second red is a real failure. Rationale: same SHA, same stored config, same variables (measured). Verify: the diagnosis shows the reason of the first failure and the attempt count from `include_retried=true`.
12. **Never expect a retry to pick up a fix.** After a fix, create a new pipeline (push, or `glab ci run -b <ref>`) and compare the new SHA. Rationale: retry ran SHA `3a3a17da` with the old script after the fix `03da65b8`. Verify: the diagnosis states both SHAs.
13. **Re-pass pipeline variables explicitly on a new pipeline.** A fresh pipeline does not inherit them. Never print them. Rationale: `FOO` was empty in pipeline 14 and 15. Verify: the command shows `--variables` or `variables` in the API call, and the report omits values.
14. **Do not write `retry:when` with legacy reasons on 19.1 or later.** Use `server_timeout_running`, `server_timeout_canceling`, `stuck_pending_no_matching_runners`, `stuck_pending_with_matching_runners`, `no_updates_running`, `no_updates_canceling`, `runner_external_dependency_failure`, `runner_interrupted`, `runner_configuration_error`. Rationale: the docs mark `stuck_or_timeout_failure` and `job_execution_timeout` deprecated and a registry failure is no longer `runner_system_failure`. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n -E 'stuck_or_timeout_failure|job_execution_timeout'` returns nothing without a version comment.
15. **Never enable `CI_DEBUG_TRACE` or `CI_DEBUG_SERVICES` in committed config.** The throwaway-retry exception needs a private project, a human approval and log deletion afterwards. Rationale: the trace printed an unmasked variable in clear. Verify (GL-SEC-09): `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -n -E 'CI_DEBUG_(TRACE|SERVICES)'` is empty.
16. **Never cite gitlab-ci-local for a platform-only class.** `workflow:rules`, `needs` on removed jobs (except `--validate-dependency-chain`), `timeout`, tags and `resource_group` need a hosted pipeline id or a lint dry run. Rationale: measured non-reproduction (GL-GATE-11). Verify: the report cites a pipeline URL or a lint output for these classes.
17. **Quote minimum evidence.** A GitLab diagnosis quotes: pipeline URL and id, `sha`, `source`, pipeline `status`, job `status`, exact `failure_reason`, and either the last 20 trace lines or the lint or GraphQL message. Rationale: these five fields classified every measured class. Verify: reading heuristic against the list.
18. **State the server version.** Quote `GET /version` (or `CI_SERVER_VERSION`) in a diagnosis that depends on a failure reason. Rationale: reasons were split in 19.1; a 18.x server writes `stuck_or_timeout_failure`. Verify: the report line `server: 19.x.y`.

## AI-agent angle

| Typical mistake | Why it appears | Smallest mechanical check |
|---|---|---|
| Runs `glab ci view` and hangs or errors | training data shows it as the CLI "status" command | `ci view requires an interactive terminal`; use `glab ci status`/`get -d` |
| Reports "pipeline passed" for status `success` with an unrun `when: manual` job | old rule: `allow_failure` default | `glab ci status --fail-on-manual all` exit code, or read the jobs list for `manual` |
| Concludes the YAML is valid because `glab ci lint` said so | static lint misses `rules`/`needs`/`workflow` effects | require `--dry-run --ref` |
| Reads `yaml_errors` from REST and says "no config error" | the field exists but stays `null` on 19.6.3 | require a GraphQL `errorMessages` or lint result |
| Retries a failed job after pushing a fix and calls it a flake | retry reuses SHA and config | compare `sha` before and after |
| Writes `retry: when: [stuck_or_timeout_failure]` or `runner_system_failure` for a registry outage | pre-19.1 documentation | grep the legacy names |
| Declares a `strategy: mirror` bridge's `unknown_failure` the root cause | the bridge is the only failed object in the parent view | descend through `/bridges` |
| Calls a hung `pending` job "stuck" after two minutes | no threshold | wait or quote `stuck: true` plus tags |
| Adds `CI_DEBUG_TRACE: "true"` to a committed job to diagnose | common forum advice | GL-SEC-09 grep |
| Says "gitlab-ci-local passed, so the platform will pass" | tool prints PASS on `needs` and `timeout` defects | GL-GATE-11 and `--validate-dependency-chain` |
| Uses `https://` for a local CE | glab default protocol | `API_PROTOCOL=http` |

## Contested / evolving

- Failure-reason split (19.0 to 19.1): `stuck_or_timeout_failure` historical only; `job_execution_timeout` deprecated in `retry:when`; image-pull failures moved to `runner_external_dependency_failure` or `runner_configuration_error` ([retry:when, as of 2026-12](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md)). The local server (19.6.3) behaved as documented for the image-pull row and still wrote `job_execution_timeout` for a runner-enforced timeout. Trend: more granular reasons; expect further splits. Check the enum file of the target server before writing a reason list.
- The REST API cannot show the creation-error message or the stuck flag while GraphQL can; a REST `failure_reason` field for pipelines may arrive. UNVERIFIED for 19.7 (not measured).
- Doc location drift: the brief's `/ci/variables/#enable-debug-logging` no longer holds the section; it moved to `variables_troubleshooting` (as of 2026-12). Cite the new path.
- `strategy: depend` is "no longer recommended", `mirror` since 18.2; both showed `unknown_failure` on the bridge on 19.6.3. Whether a later release writes a specific reason on the bridge: NOT MEASURED.
- glab 1.138.0 `ci get` still omits bridges and prints no config error; both are plausible upstream fixes. Re-check on a glab upgrade.
- gitlab.com is 19.7 as of 2026-12 (brief); every measured behaviour here is 19.6.3 CE. Differences in `workflow:rules` messages, stuck thresholds or enum values are NOT MEASURED.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.gitlab.com/api/pipelines/ | Pipelines API: status list, retry, create | as of 2026-12 | exact status values and retry no-op rule |
| https://docs.gitlab.com/api/jobs/ | Jobs API: job statuses, trace endpoint | as of 2026-12 | job status definitions; shows `failure_reason` is undocumented there |
| https://docs.gitlab.com/ci/debugging/ | CI debugging page | as of 2026-12 | "pipeline did not run" causes, `yaml invalid` |
| https://docs.gitlab.com/ci/variables/variables_troubleshooting/ | variables troubleshooting incl. Enable debug logging | as of 2026-12 | `CI_DEBUG_TRACE` risk and access rule |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/variables/variables_troubleshooting.md | raw source of the same page | master, 2026-12 | exact warning text, runner-local variable caveat |
| https://docs.gitlab.com/cli/ci/ | glab ci index | glab 1.138.0 era | subcommand list |
| https://docs.gitlab.com/cli/ci/view/ | glab ci view | same | flags |
| https://docs.gitlab.com/cli/ci/get/ | glab ci get | same | `-d`, `-F json`, `--with-variables` |
| https://docs.gitlab.com/cli/ci/status/ | glab ci status | same | `--fail-on-manual` semantics |
| https://docs.gitlab.com/cli/ci/trace/ | glab ci trace | same | job id or name, streaming |
| https://docs.gitlab.com/cli/ci/retry/ | glab ci retry | same | job-level retry |
| https://docs.gitlab.com/ci/pipelines/ | Pipelines overview | as of 2026-12 | skipped pipeline status |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/yaml/_index.md | CI/CD YAML reference (raw master) | master, 2026-12 | `retry:when` list and 19.1 split, `timeout`, `trigger:strategy`, manual defaults |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/jobs/job_troubleshooting.md | job troubleshooting (raw master) | master, 2026-12 | stuck and timeout drop thresholds, resource-group recovery |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/pipelines/downstream_pipelines.md | downstream pipelines (raw master) | master, 2026-12 | retry of bridges, `mirror` and `depend` |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/jobs/job_control.md | job control (raw master) | master, 2026-12 | manual job retry with variables |
| gitlab/gitlab-ce:19.6.3-ce.0 image, `app/models/concerns/enums/ci/commit_status.rb` and `pipeline.rb`, `app/services/ci/stuck_builds/drop_pending_service.rb` | server source read inside the container | 19.6.3, 2026-12 | the authoritative enum and sweep rules |
| https://hub.docker.com/v2/repositories/gitlab/gitlab-ce/tags?page_size=25&name=19. | Docker Hub tag list | 2026-12-11 | picked the newest 19.x CE tag |
| https://www.npmjs.com/package/gitlab-ci-local | gitlab-ci-local 4.78.0 package | 2026-12 | version used for the local runs |
| [.agents/research/ci-testing.md](../ci-testing.md) | GL-GATE-01 to GL-GATE-12 | 2026-12 | local-reproduction limits, owner rule ids |
| [.agents/research/ci-gitlab-pipelines.md](../ci-gitlab-pipelines.md) | GL-FLOW rules | 2026-12 | owner ids for filtering, needs, manual |
| [.agents/research/ci-gitlab-security.md](../ci-gitlab-security.md) | GL-SEC rules | 2026-12 | GL-SEC-09/10/18/19/20 owner ids |
| Throwaway CE 19.6.3 plus runner 19.6.2 measurements | this dive, `scratch/ci-diagnose-signals-gitlab/out/` | 2026-12-11 | every "measured" row above |
