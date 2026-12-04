---
title: "CI systems beyond GitHub, GitHub gaps, env-key case on Windows, and child-process continuity probes"
topic: telemetry-correlation (wave 2 closure of the consolidation's "another round" list)
agent: ci-systems-and-probes (deep-dive researcher)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 40
scope: |
  Covers run, attempt and job identity, rerun semantics, injected trace context and job-to-job channels for GitLab, Buildkite, CircleCI, Azure Pipelines and Jenkins (Tekton and Argo only as pointers); GitHub gaps (composite `job` context, `workflow_run` payload, partial re-run attempts, reusable workflows and matrix); a Rust (opentelemetry 0.33.1) hand-written env carrier; docker, sudo and ssh env boundaries.
  Does not cover: the Windows probe (this host is native Linux, not WSL2, so no `cmd.exe` exists: only documented behaviour is reported, flagged UNVERIFIED), sudo with a real policy (`sudo -n` needs a password here), a live ssh hop, and any workflow trigger or write to a repository.
---

# CI systems and probes

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [GitLab](#1-gitlab)
   2. [Buildkite](#2-buildkite)
   3. [CircleCI](#3-circleci)
   4. [Azure Pipelines](#4-azure-pipelines)
   5. [Jenkins](#5-jenkins)
   6. [Tekton and Argo pointers](#6-tekton-and-argo-pointers)
   7. [Per-system rows for TEL-CI-05](#7-per-system-rows-for-tel-ci-05)
   8. [GitHub specifics](#8-github-specifics)
   9. [Windows env-key case](#9-windows-env-key-case)
   10. [Rust child-process continuity](#10-rust-child-process-continuity)
   11. [docker, sudo, ssh and other boundaries](#11-docker-sudo-ssh-and-other-boundaries)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- The wave-1 premise behind `TEL-CI-05` is false for GitLab as of 2026-12. GitLab ships the predefined variables `CI_TRACEPARENT` and `CI_TRACESTATE` (docs commit 2026-06-17); a GitLab job must adopt `CI_TRACEPARENT`, not mint a root.
- `CI_TRACEPARENT` is NOT named `TRACEPARENT`. A tool that only reads `TRACEPARENT` misses it. Add it to the precedence ladder as step 2b: `TRACEPARENT`, then `CI_TRACEPARENT` (GitLab), then derivation, then random root.
- GitLab trace id = root pipeline id, zero-padded to 32 hex characters, shared by parent and child pipelines; span id = a hash of root pipeline id, job id and span kind. A job retry creates a new job id, so it gets a new span in the SAME trace. One GitLab trace is one pipeline, not one attempt.
- The padded GitLab trace id is not random. It carries flag `-01`, never `-03`, and is safe only under `parentbased_*` samplers. Under a root `TraceIdRatioBased` sampler wave-1 measured 100% sampling for a left-padded id, and 0% under the 56-bit composite sampler.
- Buildkite agent v3.100 and later writes `TRACEPARENT`, `TRACESTATE`, `UBER_TRACE_ID`, `X_B3_*` and `X_AMZN_TRACE_ID` into every job environment when agent tracing is on. It cannot be derived by the tool; adopt it. A job retry is a new job (new `BUILDKITE_JOB_ID`) in the same build and trace; a rebuild is a new build.
- CircleCI injects nothing, but a rerun creates a NEW workflow id ("The ID of the newly-created workflow"). So `CIRCLE_WORKFLOW_ID` (a UUID) is a stable per-attempt seed that every job in the workflow can hash: derive, never carry. The "pipeline id stays on rerun" half is UNVERIFIED.
- Azure Pipelines has no injected context and no run-level attempt, but `Build.BuildId` is constant while `System.JobAttempt` and `System.StageAttempt` count retries. Derive one trace per run from the collection URI and build id; model retries as attributes. Output variables reach only the next downstream job, so a carried id breaks on fan-in: another reason to derive.
- The Jenkins OpenTelemetry plugin (3.1605.v37c3e29857e5, released 2026-11-14) writes `TRACEPARENT`, `TRACESTATE`, `TRACE_ID` and `SPAN_ID` into shell, bat and PowerShell steps only. With the "Export OpenTelemetry configuration as environment variables" checkbox it also exports `OTEL_EXPORTER_OTLP_HEADERS`, a credential (`TEL-CORR-06` territory).
- Every non-GitHub system models a rerun as a new run id (GitLab new pipeline, Buildkite rebuild, CircleCI new workflow, Jenkins new build number) or as a job-level counter. Only GitHub has a run-level `run_attempt`. The `<domain>.ci.run.attempt` attribute is therefore `1` everywhere else.
- Secret-safety of job-to-job channels: GitLab dotenv is readable by pipeline users (5 KB, default 20 variables on self-managed); Buildkite meta-data is build-scoped, 100 KB, with no documented encryption; Azure outputs can be `isSecret` but are only masked in logs. A trace id is public pipeline metadata, so this is acceptable for ids and never for OTLP headers.
- GitHub: composite actions can use `${{ job.check_run_id }}` in a step `env:`. Three published actions do (lychee-action, check-spelling, eco-ci-energy-estimation). The docs availability table lists the `job` context for step `env`, and for `with`, but is silent on composite actions. The value is not run-verified here.
- GitHub: the `workflow_run` webhook schema requires `run_attempt` and carries `previous_attempt_url` (octokit schema, not the GitHub docs prose). Build the link target from `github.event.workflow_run.id` and `.run_attempt`.
- GitHub "re-run failed jobs": the attempt-2 job listing holds ALL jobs, each with a NEW job id and `run_attempt=2`, but the jobs that did not execute keep attempt-1 `started_at` timestamps (observed on ocx-sh/ocx run 47172039629: 32 jobs in both attempts, 2 really re-run). A process never runs for a carried-over job, so no env reader is affected; a collector that replays the job list sees phantom jobs.
- Windows env-key case could not be probed (no Windows host here). Documented facts: Win32 lookup is case-insensitive, Python `os.environ` upper-cases keys on Windows, Rust `Command::env` is case-insensitive on Windows, the spec warns that `traceparent` may match `TRACEPARENT`. Treat "both cases present" on Windows as undefined and write only the upper-case key.
- Rust has no env carrier crate, and a 25-line hand-written one works with `opentelemetry` and `opentelemetry_sdk` 0.33.1: extract once, start a span, inject into a per-child `Command::env`, never `set_var`. The one trap: the propagator asks the carrier for lower-case names, so an extractor that does not normalise keys reads nothing and starts a new trace silently.
- Probed on this host: `docker run` drops `TRACEPARENT` and `BAGGAGE` unless `-e` names them; `docker inspect` prints `-e` values, so `OTEL_EXPORTER_OTLP_HEADERS` leaks there; `env -i` drops all; `setsid`, `timeout`, `xargs` and `bash -l` keep it. `sudo -n` cannot run here, and `AcceptEnv`/`SendEnv` default to nothing, so ssh hops need an explicit carrier.

## Findings

### 1. GitLab

**Identity variables (fetched 2026-12-04, [predefined variables raw](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/variables/predefined_variables.md)):**

| Variable | Meaning, verbatim or near-verbatim | Use |
|---|---|---|
| `CI_PIPELINE_ID` | "unique across all projects on the GitLab instance" | run id |
| `CI_PIPELINE_IID` | "unique only in the current project" | display only |
| `CI_JOB_ID` | "unique across all jobs in the GitLab instance" | task run id |
| `CI_JOB_RETRY_COUNT` | "The number of times the job has been retried in the current pipeline. `0` on the first run, and increases by one with each retry. Introduced in GitLab 19.3." | job attempt |
| `CI_UPSTREAM_PIPELINE_ID` | upstream pipeline in a multi-project or parent-child pipeline, introduced in 18.9 | dispatch link target |
| `CI_TRACEPARENT`, `CI_TRACESTATE` | see below | trace context |

**Retry semantics.** [Job retry](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/jobs/_index.md): "A new job instance is created with a new job ID." The pipeline is unchanged, so `CI_PIPELINE_ID` is unchanged (inferred: the page describes retry inside the pipeline and never says the pipeline id changes; it does say retrying a trigger job "generates a new downstream pipeline"). A new full pipeline (the "New pipeline" action) has a new id. So GitLab "attempt" lives at job level only, exactly as `TEL-CI-05` modelled it.

**Built-in tracing: shipped, and unknown to wave 1.** The docs table has:

> `CI_TRACEPARENT` (job-only): "A W3C Trace Context `traceparent` header value for the job, in the format `00-<trace_id>-<span_id>-01`. The `trace_id` is the root pipeline ID as a zero-padded 32-character hex string, shared by all jobs in the same pipeline hierarchy, including parent and child pipelines. The `span_id` is a deterministic hash derived from the root pipeline ID and job ID, unique per job."

`CI_TRACESTATE` has the form `gitlab=pipeline:<pipeline_id>;job:<job_id>`. The docs commit is "Add TRACEPARENT and TRACESTATE predefined CI/CD variables", dated 2026-06-17 ([commit diff via API](https://gitlab.com/api/v4/projects/gitlab-org%2Fgitlab/repository/commits/086c28dc/diff)); the variable names in the shipped docs are `CI_TRACEPARENT` and `CI_TRACESTATE`. The release that first shipped them is UNVERIFIED (the commit does not name one), so self-managed instances older than the docs may lack them.

Details from the feature-flag tracker ([work item 631980](https://gitlab.com/gitlab-org/gitlab/-/work_items/631980), update of 2026-10-29): flag `ci_traceparent_export_span_id` switches the span id in `CI_TRACEPARENT` to the span id of the job span in GitLab's own CI observability export, so spans a script creates "nest under that job span instead of being orphaned". It was fully enabled on gprd on 2026-10-19, with flag removal not yet done. For child pipelines, the exporter matches the variable only when flag `ci_pipeline_otlp_trace_correlation` is on; with it off, "both trace ID and span ID differ". The design item ([doc 84](https://gitlab.com/gitlab-org/embody-team/experimental-observability/documentation/-/work_items/84)) lists the span id as "SHA-256 of `root_pipeline_id:job_id:kind`, truncated to 16 hex characters", says retries should "include attempt number", and plans span links for retries only as a low-priority later phase. Treat that design page as intent, not shipped behaviour: it still calls the variables `TRACEPARENT` and `TRACESTATE` and says they are "not available" today.

**The padding detail is ambiguous.** The docs say "zero-padded 32-character hex string". The design item's example for pipeline 42 is `00000000000000000000000000000042`, which is the decimal digits padded, while hex of 42 is `2a`. Which one ships is UNVERIFIED. A tool must never re-derive the id; it must read the variable. See [scratch/ci-systems-and-probes/exp-derive.txt](scratch/ci-systems-and-probes/exp-derive.txt).

**Sampling consequence.** This id is padded, not hashed, and `-01` correctly omits the random flag. Wave-1 measured that a left-padded id sampled 100% under legacy `TraceIdRatioBased` and 0% under the 56-bit composite sampler ([correlation, TEL-CI-03](../telemetry-correlation.md)). Under `parentbased_always_on` the parent flag decides and the padding is harmless. Hence `TEL-CI-08` already covers it, and GitLab makes the rule load-bearing.

**Not an env var named `TRACEPARENT`.** Nothing in the fetched pages says GitLab exports `TRACEPARENT`. A tool that honours `TRACEPARENT` misses it. In job scripts, the safe shape is `export TRACEPARENT="$CI_TRACEPARENT"` followed by the tool. Whether `variables: TRACEPARENT: $CI_TRACEPARENT` in `.gitlab-ci.yml` expands a "job-only" variable is UNVERIFIED (job-only variables exist only once the job runs).

**Parent-child and multi-project.** [Downstream pipelines](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/pipelines/downstream_pipelines.md): child pipelines run in the same project, ref and commit as the parent, `CI_PIPELINE_SOURCE` is `parent_pipeline` in them, and retrying a trigger job creates a new downstream pipeline that "replaces" the current one in the graph. Per the tracker, parent and child share the trace id (root pipeline), but multi-project pipelines get a separate trace under the recommended option, so a multi-project hop needs a link (`CI_UPSTREAM_PIPELINE_ID` gives the target pipeline id).

**Job-to-job channel.** [dotenv](https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/variables/dotenv_variables.md): an artifact; "Pipeline users can access dotenv file contents" and credentials must not go there; maximum file size 5 KB; default 20 inherited variables on self-managed; restrict with `dependencies`, `needs` with `artifacts: false`, or `artifacts:access`. Not secret-safe, but a trace id needs no secrecy. With `CI_TRACEPARENT` the carrier is unnecessary inside one pipeline hierarchy.

### 2. Buildkite

**Identity variables ([env vars](https://buildkite.com/docs/pipelines/configure/environment-variables)):** `BUILDKITE_BUILD_ID` ("The UUID of the build"), `BUILDKITE_BUILD_NUMBER` (unique within a pipeline), `BUILDKITE_JOB_ID` ("The internal UUID Buildkite uses for this job"), `BUILDKITE_RETRY_COUNT` ("How many times this job has been retried"), `BUILDKITE_REBUILT_FROM_BUILD_ID` ("`""` if not a rebuild"), `BUILDKITE_TRIGGERED_FROM_BUILD_ID` (empty unless triggered by another build), `BUILDKITE_PARALLEL_JOB` (0-based index).

**Retry and rebuild.** [Retry docs](https://raw.githubusercontent.com/buildkite/docs/main/pages/pipelines/configure/retry.md): "If you retry a job, the information about the failed job(s) remains, and a new job is created." So a retry is a new `BUILDKITE_JOB_ID` in the same build. The control-plane trace carries `buildkite.job.retries_count` (0 for the original), `buildkite.job.retry_source.job_id` and `retry_source.retry_type` (`manual` or `automatic`) ([OTel integration](https://raw.githubusercontent.com/buildkite/docs/main/pages/pipelines/integrations/observability/opentelemetry.md)). A rebuild is a new build, hence a new trace.

**Built-in tracing ([agent tracing](https://raw.githubusercontent.com/buildkite/docs/main/pages/agent/self_hosted/monitoring_and_observability/tracing.md), fetched 2026-12-04):** enable with `buildkite-agent start --opentelemetry-tracing` (v4) or `--tracing-backend=opentelemetry` (v3). "Starting from Buildkite agent version v3.100, when a Buildkite agent executes a command (build script, hook, plugin, and so on), the current trace context is automatically propagated to the child process using environment variables": `TRACEPARENT`, `TRACESTATE`, `UBER_TRACE_ID`, `X_B3_TRACEID`, `X_B3_SPANID`, `X_B3_SAMPLED`, `X_AMZN_TRACE_ID`. The service name defaults to `buildkite-agent`. Agent default endpoint is `localhost:4317` (OTLP/gRPC with TLS); `OTEL_EXPORTER_OTLP_HEADERS` carries credentials for the agent itself.

**Joining the control plane.** Agent spans join the control-plane trace only if a notification service matches the pipeline and branch; v3 agents also need `--tracing-propagate-traceparent` ([integration page](https://raw.githubusercontent.com/buildkite/docs/main/pages/pipelines/integrations/observability/opentelemetry.md)). A trigger step gets an injected `TRACEPARENT` by this precedence: trigger step `env:` override, then an inherited valid `TRACEPARENT`, then "a `TRACEPARENT` is derived from the parent build's UUID". The derivation formula is not documented, so a tool cannot reproduce it: UNVERIFIED and not needed. Setting `TRACEPARENT` in a pipeline's top-level `env:` "has no effect on propagation".

**Rule consequence.** Because the agent injects several carriers at once (W3C, Jaeger, B3, X-Ray), `TEL-CORR-04` applies: read `UBER_TRACE_ID` and `X_B3_*` only when `OTEL_PROPAGATORS` names them; the default `tracecontext,baggage` reads `TRACEPARENT` only.

**Job-to-job channel.** [meta-data](https://buildkite.com/docs/agent/v3/cli/reference/meta-data): build-scoped (`--job` defaults to `$BUILDKITE_JOB_ID` to identify the build), "works across build steps and build agents, no matter the machine or network", values at most 100 kilobytes, keys and values over 1 KB discouraged; the page states no encryption. When the agent injects `TRACEPARENT`, no carrier is needed; when agent tracing is off, mint at the first step and `meta-data set traceparent <value>`.

### 3. CircleCI

**Identity ([variables](https://circleci.com/docs/reference/variables/)):** `CIRCLE_WORKFLOW_ID` ("A unique identifier for the workflow instance of the current job"; the page's second sentence says it is shared by every job in the workflow instance, per the fetch summary), `CIRCLE_PIPELINE_ID` ("A unique identifier for the current pipeline"), `CIRCLE_WORKFLOW_JOB_ID` ("A unique identifier for the current job"), `CIRCLE_BUILD_NUM` (per job), `CIRCLE_NODE_INDEX` (parallelism index, 0-based). `pipeline.id` is "A globally unique identifier for the pipeline" and `pipeline.number` is project-scoped ([pipeline values](https://circleci.com/docs/guides/orchestrate/pipeline-variables/)).

**Rerun.** The API [Rerun a workflow](https://circleci.com/docs/api/v2/operations/rerunWorkflow.md) (`POST /workflow/{id}/rerun`, body `from_failed`, `jobs`, `enable_ssh`, `sparse_tree`) answers `202` with `workflow_id`, "The ID of the newly-created workflow." So a rerun gets a NEW workflow id. Workflows have a rerun limit of 100 that "includes reruns of reruns" ([workflows](https://circleci.com/docs/guides/orchestrate/workflows/)). Whether the pipeline id stays the same across a rerun is UNVERIFIED: the docs fetched do not say, and the rerun response returns only the workflow id.

**Consequence: derive.** Every job of a workflow can read the same `CIRCLE_WORKFLOW_ID`, and a rerun changes it, so `trace = first 32 hex of sha256("<workflow id>t")` yields one trace per attempt, with no carrier. A proposal with the same shape as `TEL-CI-02`, but interop with any collector is not applicable (no CircleCI receiver is known to this dive: UNVERIFIED that none exists). Example from [scratch/…/derive.sh](scratch/ci-systems-and-probes/derive.sh): key `circleci:cc:5034460f-c7c4-4c43-9457-de07e2029e7b` gives trace `e3ad42af3fd48df9a2e556f37bfd6ce7`.

**Channels.** Within a job: `$BASH_ENV`, which CircleCI "automatically sources ... at the start of each new step" ([env var doc](https://circleci.com/docs/guides/security/set-environment-variable/)). Between jobs the fetched pages describe no variable channel besides contexts (secrets, not state) and workspaces (not fetched this round: UNVERIFIED). Deriving avoids the need.

### 4. Azure Pipelines

**Identity ([variables](https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables)):** `Build.BuildId` ("The ID of the record for the completed build"), `System.PlanId` ("A string-based identifier for a single pipeline run"), `System.JobId` ("A unique identifier for a single attempt of a single job. The value is unique to the current pipeline."), `System.JobAttempt` ("Set to 1 the first time this job is attempted, and increments every time the job is retried"), `System.StageAttempt` (same for stages), `System.PhaseAttempt`, `System.CollectionUri`, `System.DefinitionId`. In YAML pipelines these are environment variables with the dots turned to underscores and upper-cased: the page gives the example `Build.ArtifactStagingDirectory` to `BUILD_ARTIFACTSTAGINGDIRECTORY`, so `BUILD_BUILDID`, `SYSTEM_JOBATTEMPT`, `SYSTEM_STAGEATTEMPT`, `SYSTEM_COLLECTIONURI`.

**Rerun.** There is no run-level attempt. "Re-run failed jobs" behaviour (same `Build.BuildId`, `System.JobAttempt` incremented) is implied by the attempt variables' definitions but the rerun page itself was not found: the keeps-`BuildId` half is UNVERIFIED as a direct statement.

**Consequence: derive from the run.** `System.CollectionUri` plus `Build.BuildId` is stable across all jobs and stages of a run, so a seeded hash (proposal: `sha256("azdo:<collection uri><build id>t")`, example in `exp-derive.txt`) gives one trace per run; retries become `...ci.job.attempt` on the task span from `SYSTEM_JOBATTEMPT`, and `cicd.pipeline.task.run.id` = `SYSTEM_JOBID` (new per attempt, as defined).

**Why not carry.** [Output variables](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/set-variables-scripts): "Output variables are only available in the next downstream job" and "Future stages or jobs can only access output variables if they depend on the stage or job where the variable was set". A carried trace id therefore needs a `dependsOn` edge into every consumer, which fan-in and independent jobs lack. `isSecret=true` only masks logs ("Azure Pipelines makes an effort to mask secrets"). Each step is its own process and "environment variables aren't preserved between steps"; `##vso[task.setvariable]` is the in-job channel ([runs](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/runs)).

### 5. Jenkins

**Plugin ([plugin page](https://plugins.jenkins.io/opentelemetry/), [job-traces.md](https://raw.githubusercontent.com/jenkinsci/opentelemetry-plugin/main/docs/job-traces.md), [release 3.1605.v37c3e29857e5](https://api.github.com/repos/jenkinsci/opentelemetry-plugin/releases/latest), 2026-11-14).** "The trace context is exposed as environment variables in shell/bat/powershell steps": `TRACEPARENT`, `TRACESTATE`, `TRACE_ID` ("the trace id of the job / pipeline build") and `SPAN_ID` ("the id of the pipeline shell/bat/powershell step span"). Only with the option "Export OpenTelemetry configuration as environment variables" are `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_INSECURE`, `OTEL_EXPORTER_OTLP_HEADERS` ("Usually used to pass credentials"), `OTEL_EXPORTER_OTLP_TIMEOUT` and `OTEL_EXPORTER_OTLP_CERTIFICATE` exported. That option puts an OTLP credential in every step environment: it conflicts with `TEL-CORR-06` unless the collector accepts an unauthenticated local endpoint. The plugin page states no defaults for either.

**Identity.** The build span carries `ci.pipeline.run.number` (build number) and `ci.pipeline.run.url`; there is no separate run id attribute. Jenkins built-ins: `BUILD_NUMBER`, `BUILD_ID` ("identical to BUILD_NUMBER for builds created in Jenkins versions 1.597+"), `BUILD_TAG` (`jenkins-${JOB_NAME}-${BUILD_NUMBER}`), `BUILD_URL`, `JOB_NAME`, `JENKINS_URL` ([Jenkinsfile docs](https://www.jenkins.io/doc/book/pipeline/jenkinsfile/)). A rerun or replay is a new build, so a new number and a new trace. The plugin mints the trace id (random; the fetched docs give no derivation), so a tool inside a build adopts `TRACEPARENT` and does not derive. A Jenkins without the plugin has no context; a derivation from `JENKINS_URL`, `JOB_NAME` and `BUILD_NUMBER` is possible but is a proposal only, untested.

**Credentials.** Jenkins masks credential bindings in logs ("only returns the value `****`") and says plainly it "does not prevent a malicious user from capturing the credential value" ([same page](https://www.jenkins.io/doc/book/pipeline/jenkinsfile/)). That is the same failure shape as `OTEL_EXPORTER_OTLP_HEADERS` in `env`.

### 6. Tekton and Argo pointers

Not researched this round. Both are Kubernetes-native: each run is a CRD object (`PipelineRun`, `Workflow`) with a unique name/UID, retries create new task/pod attempts, and nothing crosses a Pod boundary implicitly, so `TEL-CORR-10` applies: pass `TRACEPARENT` as an explicit env or parameter. Treat the specifics as UNVERIFIED and a candidate for a later round.

### 7. Per-system rows for TEL-CI-05

"Carry" is replaced here by three verbs: **adopt** (the CI hands the tool a trace context), **derive** (every job hashes the same seed), **mint and carry** (last resort). The attempt column says where a rerun is visible.

| System | Run id | Attempt / retry | Trace context from CI | Verdict for TEL-CI-05 | Channel and its secret-safety | Can it be MUST? |
|---|---|---|---|---|---|---|
| GitHub | `GITHUB_RUN_ID` | run-level `GITHUB_RUN_ATTEMPT` (new trace per attempt) | none; receiver derives | derive (TEL-CI-02) | none needed | already MUST |
| GitLab | `CI_PIPELINE_ID` (instance-unique) | job retry = new `CI_JOB_ID`, `CI_JOB_RETRY_COUNT` (19.3 per docs); pipeline unchanged | `CI_TRACEPARENT`, `CI_TRACESTATE` (docs 2026-06) | adopt `CI_TRACEPARENT` when set; else mint and carry | dotenv artifact: readable by pipeline users, 5 KB; fine for an id, never for headers | MUST adopt on instances that expose it; SHOULD elsewhere (release version UNVERIFIED) |
| Buildkite | `BUILDKITE_BUILD_ID` (UUID) | job retry = new `BUILDKITE_JOB_ID`, `BUILDKITE_RETRY_COUNT`; rebuild = new build | `TRACEPARENT` (+ others) from agent v3.100 when agent tracing is on | adopt; if agent tracing is off, mint and carry in meta-data | meta-data: build-scoped, 100 KB, no documented encryption | MUST adopt (already TEL-CORR-02); mint-and-carry SHOULD |
| CircleCI | `CIRCLE_WORKFLOW_ID` (UUID) | rerun = new workflow id; no job counter documented | none | derive from the workflow id | none needed | SHOULD (derivation is a proposal, workflow-id behaviour on rerun taken from the API doc, env behaviour unprobed) |
| Azure Pipelines | `Build.BuildId` + `System.CollectionUri` | `System.JobAttempt`, `System.StageAttempt`; no run-level attempt | none | derive from run | outputs: next downstream job only; masked in logs only | SHOULD |
| Jenkins | `JENKINS_URL` + `JOB_NAME` + `BUILD_NUMBER` | rerun/replay = new build number | `TRACEPARENT` in sh/bat/powershell steps, with the plugin | adopt; without plugin derive (proposal) | env of the step; plugin can export OTLP headers (credential) | MUST adopt; derivation SHOULD |
| Tekton, Argo | CRD name/UID | pod retry | none known | explicit param/env | n/a | UNVERIFIED |

So `TEL-CI-05` as written ("mint at the root job and carry through the provider's channel for GitLab, CircleCI, Azure") should be replaced by this table. Minting and carrying is now needed only for Buildkite with agent tracing off, GitLab instances without `CI_TRACEPARENT`, and Jenkins without the plugin.

### 8. GitHub specifics

**8.1 Composite actions can read `job.check_run_id`.** Docs: the `job` context has `job.check_run_id` ("The check run ID of the current job") and is available in `jobs.<job_id>.steps.env`, `run`, `with`, `if` and `name`, but not in `jobs.<job_id>.if`/`name` ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)); the page does not say whether composite action steps may use it. Production usage: [lychee-action](https://github.com/lycheeverse/lychee-action/blob/master/action.yml) (`using: "composite"`, step env `SUMMARY_URL: ...#summary-${{ job.check_run_id }}`, release v2.9.0, last commit 2026-07-09), [check-spelling](https://github.com/check-spelling/check-spelling/blob/main/action.yml) (composite, `JOB_CHECK_RUN_ID: ${{ job.check_run_id }}`), and eco-ci-energy-estimation (an input default `${{ job.check_run_id }}`). Parsing and use in published composites is observed; a non-empty value inside a composite was NOT observed (a workflow trigger was out of scope). The `secrets` context, by contrast, "is not available for composite actions".

**8.2 `workflow_run` carries `run_attempt`.** The GitHub docs prose for the event does not list payload fields ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)); the octokit webhook schema lists `run_attempt` (integer, "Attempt number of the run, 1 for first attempt and higher if the workflow was re-run"), `previous_attempt_url`, `id`, `run_number`, `check_suite_id`, `head_sha`, and marks `run_attempt` and `previous_attempt_url` in `required` ([common/workflow-run.schema.json](https://raw.githubusercontent.com/octokit/webhooks/main/payload-schemas/api.github.com/common/workflow-run.schema.json)). The same page says "The `requested` activity type does not occur when a workflow is re-run." Whether `completed` fires for each re-run attempt is not stated (UNVERIFIED). This settles wave-1's open question: use `github.event.workflow_run.id` and `github.event.workflow_run.run_attempt` for the link target; the target is that run's own root span id (TEL-CI-02).

**8.3 What reusable workflows and matrix legs see.** "The `github` context is always associated with the caller workflow" and `github.workflow` is the caller's name ([reuse](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)); env set at the caller's workflow level is "not propagated to the called workflow". The docs do not mention `run_id` for called workflows. Observed on ocx-sh/ocx run 47172039629 ([exp-gh-partial-rerun.txt](scratch/ci-systems-and-probes/exp-gh-partial-rerun.txt)): jobs from reusable workflows and matrix shards (for example five `repo / Acceptance (Linux) / Acceptance (ubuntu-latest, shard-N-of-4)`) are separate jobs, each with its own job id, and the job id equals the last path segment of `check_run_url` (the check-run id) for all five inspected. So each matrix leg and reusable-workflow job gets its own `job.check_run_id`, all under one run id and attempt. This matches `TEL-CI-11`: every job derives the same trace id and its own job span.

**8.4 `GITHUB_RUN_ATTEMPT` on "re-run failed jobs".** Docs: `github.run_id` and `run_number` "do not change if you re-run"; `run_attempt` is "A unique number for each attempt"; re-run keeps the same `GITHUB_SHA` and `GITHUB_REF` and "Jobs that aren't included keep their outputs from the previous attempt" ([variables](https://docs.github.com/en/actions/reference/workflows-and-actions/variables), [re-run](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)); re-runs use the privileges of the actor who triggered the original run, and `GITHUB_TRIGGERING_ACTOR` "may differ from `github.actor`". The docs say nothing about jobs that did not re-run. Observed (public API, read-only, 2026-12-04, `gh api repos/ocx-sh/ocx/actions/runs/47172039629/attempts/{1,2}/jobs`): attempt 1 had 32 jobs (`basic-gate` and `docs` failed); attempt 2 has 32 jobs, all reporting `run_attempt=2` with NEW job ids; only `docs` (started 2026-12-03T18:41:40Z) and `basic-gate` (18:53:44Z) have new timestamps. The other 30 keep the attempt-1 `started_at` values (for example `build` 18:17:09Z). Conclusion: in attempt 2, unselected jobs are carried-over copies; no process runs for them, so no `GITHUB_RUN_ATTEMPT` is ever read for those jobs. The attempt-2 trace therefore holds real spans only for the re-run jobs; a backend query must not read "no span for job X in attempt 2" as a failure. Whether the receiver emits spans for the copies is UNVERIFIED. An earlier probe of `uv` run 47227244466 hit HTTP 502 on the jobs endpoint and was dropped.

### 9. Windows env-key case

**Result: not probed.** This host is native Linux (Ubuntu, kernel 6.8.0-149), `/mnt` is empty and neither `cmd.exe`, `powershell.exe` nor `wine` exists, contradicting the commission's WSL2 assumption. Nothing below is measured.

**Documented facts that bound the answer:**
- The spec text ([env-carriers.md, Key Name Normalization](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md)): `Set` MUST write the normalised (upper-case) name; `Get` MUST normalise the key and use it; and "On platforms with case-insensitive environment variable lookup, such as Windows, the platform lookup performed by `Get` may match an environment variable whose name differs from the normalized key only by case. For example, if a Windows process environment contains `traceparent`, reading the normalized key `TRACEPARENT` may return the value of `traceparent`."
- Win32: an environment block is `Var1=Value1\0...\0\0` and "The name of an environment variable cannot include an equal sign" ([env vars](https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables)); `CreateProcessW` takes any block the caller builds and says the system "uses a sorted environment" ([CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw)). The fetched pages do NOT say how `GetEnvironmentVariable` picks between two names that differ only by case when a block holds both; that is the exact case the commission wanted measured, and it stays UNVERIFIED.
- Python on Windows: "the keys are converted to uppercase. This also applies when getting, setting, or deleting an item" ([os.environ](https://docs.python.org/3/library/os.html#os.environ)), so two names that differ by case collapse into one key at startup; which value survives is UNVERIFIED.
- Rust: "environment variable names are case-insensitive (but case-preserving) on Windows and case-sensitive on all other platforms" ([Command::env](https://doc.rust-lang.org/std/process/struct.Command.html#method.env)).
- cmd and PowerShell behaviour is not documented in a page this dive fetched: UNVERIFIED.

**Operational rule that follows without a probe:** write only the upper-case key into a child environment, remove any lower-case variant of the three carrier keys from the per-child copy (so no block holds both), and read through the platform lookup only after normalising. The Linux half is probed in [section 10](#10-rust-child-process-continuity): lower-case `traceparent` is ignored there. A Windows probe is still owed; the harness script shape is: a Python parent builds an `env` dict holding `traceparent` and `TRACEPARENT` with different values, spawns child `cmd /c echo %TRACEPARENT%`, `powershell -c $env:TRACEPARENT`, `python -c os.environ`, and the Rust probe below, and prints each child's view.

### 10. Rust child-process continuity

`opentelemetry` and `opentelemetry_sdk` are at 0.33.1 (crates.io, 2026-10-09), `opentelemetry-stdout` 0.33.2 (2026-12-01) ([crates.io API](https://crates.io/api/v1/crates/opentelemetry)). The probe ([rustprobe.main.rs](scratch/ci-systems-and-probes/rustprobe.main.rs), [Cargo.toml](scratch/ci-systems-and-probes/rustprobe.Cargo.toml)) has no SDK env carrier: a 20-line `EnvCarrier(HashMap<String,String>)` implements `Extractor` and `Injector`. In 0.33 the composite propagator is `opentelemetry::propagation::TextMapCompositePropagator`; `TraceContextPropagator` and `BaggagePropagator` live in `opentelemetry_sdk::propagation`; the tracer provider is `SdkTracerProvider`.

```rust
// correct: normalise to the env key; read env once; per-child copy only
impl Extractor for EnvCarrier {
    fn get(&self, key: &str) -> Option<&str> {
        let k = key.to_ascii_uppercase().replace('-', "_");
        self.0.get(&k).map(String::as_str)
    }
    fn keys(&self) -> Vec<&str> { self.0.keys().map(String::as_str).collect() }
}
// ... prop.inject_context(&cx, &mut out); for (k, v) in &out.0 { cmd.env(k, v); }

// incorrect: the propagator asks for "traceparent"; env holds "TRACEPARENT"
fn get(&self, key: &str) -> Option<&str> { self.0.get(key).map(String::as_str) }
// incorrect: process-wide, races with concurrent spawns (TEL-CORR-03)
unsafe { std::env::set_var("TRACEPARENT", &tp) };
```

Observed (output in [exp-rust-env-carrier.txt](scratch/ci-systems-and-probes/exp-rust-env-carrier.txt), run with `env -i` so only the listed variables exist):

| Case | Input env | Extracted | Child saw `TRACEPARENT` |
|---|---|---|---|
| A valid, sampled, with tracestate and baggage | `00-4bf9…4736-00f067aa0ba902b7-01`, `BAGGAGE=k=v` | valid, remote, sampled, baggage_len 1 | `00-4bf9…4736-892357e8fed378e0-01`: same trace id, NEW span id; `TRACESTATE=vendor=x`, `BAGGAGE=k=v` unchanged |
| B none | none | invalid | new random root, `-01` |
| C lower case `traceparent` (Linux) | `traceparent=…` | invalid | new random trace; silent |
| D not sampled | `…-00` | valid, `sampled=false` | `…-00`: the child inherits not-sampled, spans silently dropped |
| E garbage / F all-zero trace id | invalid | invalid | new random root; no crash |
| G naive extractor (no key normalisation) | valid `TRACEPARENT` | invalid, new trace | n/a (this is the silent failure) |

The own process environment is unchanged after spawning (`own_env_after TRACEPARENT=Some("00-…00f067aa0ba902b7-01")` in case A and `None` in B): `Command::env` touches the child only. Limits: this proves extract and inject with the SDK default `ParentBased(AlwaysOn)` sampler and a provider with no exporter; nothing was exported. Case G ended in a harmless broken-pipe panic from `head`; the output above it is intact.

### 11. docker, sudo, ssh and other boundaries

Probed on this host with [boundary-probe.sh](scratch/ci-systems-and-probes/boundary-probe.sh) (image `eclipse-temurin:21`, containers named `tel-w2-ci-systems-and-probes-*`, all removed; output in [exp-boundaries.txt](scratch/ci-systems-and-probes/exp-boundaries.txt)):

| Boundary | Result |
|---|---|
| plain child, `setsid -w`, `timeout`, `xargs`, `bash -lc` | keep `TRACEPARENT` |
| `env -i` | `<unset>` |
| `env -i TRACEPARENT="$TRACEPARENT"` | kept (explicit) |
| `docker run` (no `-e`) | `<unset>` |
| `docker run -e TRACEPARENT` | kept; `BAGGAGE` was `<unset>` because `-e BAGGAGE` was not given |
| `docker run -e OTEL_EXPORTER_OTLP_HEADERS` | container sees `authorization=CANARY` |
| `docker inspect -f '{{range .Config.Env}}…'` | prints `OTEL_EXPORTER_OTLP_HEADERS=authorization=CANARY` |
| `docker run --env-file /dev/null` | `<unset>` |
| `sudo -n true` | `sudo: a password is required`: cannot probe; no prompt was shown |

Docs for the rest: `sudoers` "env_reset" is on by default and runs the command "in a minimal environment containing the `TERM`, `PATH`, `HOME`, `MAIL`," plus variables listed in `env_keep`; `SETENV` lets a user disable `env_reset` with `-E`, and "only trusted users should be allowed to set variables in this manner" ([sudoers](https://www.sudo.ws/docs/man/sudoers.man/)). The page fetched did not contain a separate rule for `--preserve-env=list`, so wave-1's `sudo --preserve-env=TRACEPARENT,…` cite is UNVERIFIED on that page. sshd: `AcceptEnv` "The default is not to accept any environment variables" and accepts only listed names ([sshd_config](https://man.openbsd.org/sshd_config#AcceptEnv)); the client `SendEnv` default is also nothing, and "the server must be configured to accept these environment variables" ([ssh_config](https://man.openbsd.org/ssh_config#SendEnv)). `AcceptEnv TRACEPARENT TRACESTATE BAGGAGE` plus `SendEnv` or `ssh -o SetEnv=TRACEPARENT=…` is the explicit path; baggage values may exceed what an admin wants in sshd. No live ssh hop was run.

## Normative guidance candidates

1. **Extend the precedence ladder with provider-supplied context.** After an inherited valid `TRACEPARENT`, a tool on GitLab reads `CI_TRACEPARENT` (and `CI_TRACESTATE`) as the parent, before any derivation. Rationale: GitLab hands a ready trace context under a different name, so a `TRACEPARENT`-only reader starts a new root. Verify: unit test with env `CI_TRACEPARENT=00-<32hex>-<16hex>-01` and no `TRACEPARENT` asserts the exported `trace_id` equals the variable's id; `git ls-files -z | xargs -0 -r grep -n -E 'CI_TRACEPARENT'` finds the read, a documented one.
2. **Never derive or reformat a GitLab trace id.** Read `CI_TRACEPARENT` as given, and never guess the padding (decimal versus hex is UNVERIFIED). Rationale: re-deriving gives a different id and orphans the receiver's spans. Verify: `git ls-files -z | xargs -0 -r grep -n -E 'CI_PIPELINE_ID' | grep -i -E 'trace|%032|zfill|:0>32'` prints nothing.
3. **Treat a padded or hand-derived trace id as non-random: flag `-01`, never `-03`, and sample with `parentbased_*` only.** Rationale: a left-padded id sampled 100% under legacy ratio samplers and 0% under the 56-bit composite sampler (wave-1 measurement). Verify: reuse `TEL-CI-03` and `TEL-CI-08`: the sampler grep and a unit test over 5000 padded ids.
4. **Model a rerun by system.** GitHub: new trace per `GITHUB_RUN_ATTEMPT`, link to attempt N-1. GitLab, Buildkite, Jenkins: one trace per pipeline or build; a job retry is a new task span in it with the retry count as `<domain>.ci.job.attempt`, taken from `CI_JOB_RETRY_COUNT` or `BUILDKITE_RETRY_COUNT`. CircleCI: a rerun is a new workflow, hence a new trace. Rationale: each system's own id changes at a different level. Verify: per-provider unit test asserting the trace id changes (or not) across a simulated retry.
5. **On Buildkite, adopt the agent's `TRACEPARENT`; do not read `X_B3_*`, `UBER_TRACE_ID` or `X_AMZN_TRACE_ID` unless `OTEL_PROPAGATORS` names them.** Rationale: the agent sets five carrier formats at once. Verify: `TEL-CORR-04` grep; a test with all five set and the default propagators uses only `TRACEPARENT`.
6. **On CircleCI and Azure Pipelines, derive the trace id from the run seed in every job; never carry it.** Seeds: `CIRCLE_WORKFLOW_ID`; `SYSTEM_COLLECTIONURI` plus `BUILD_BUILDID`. Use the `TEL-CI-02` shape (`sha256("<provider>:<seed>t")[:32]`, span `sha256("…s")` hex 17-32) and flag `-03`. Rationale: Azure outputs reach only the next dependent job; no CircleCI variable channel between jobs was found. Verify: two jobs of one run print equal ids in a test; `git ls-files -z '*.yml' | xargs -0 -r grep -n -E 'isOutput=true' | grep -i -E 'trace'` prints nothing.
7. **Never export `OTEL_EXPORTER_OTLP_HEADERS` into build steps.** On Jenkins leave "Export OpenTelemetry configuration as environment variables" off or keep the collector credential-free on a private network; on Buildkite the agent's own headers must not be forwarded to jobs; GitLab dotenv, Buildkite meta-data and Azure outputs never carry them. Rationale: all three channels are readable by anyone who can read the pipeline; Jenkins masks only logs. Verify: `TEL-CORR-06` canary test, and `git ls-files -z '*.yml' '*.yaml' '*.groovy' 'Jenkinsfile*' | xargs -0 -r grep -n -E 'OTEL_EXPORTER_OTLP_[A-Z_]*HEADERS'` prints only reviewed secret-store references.
8. **Carry an id between jobs only through the provider's explicit channel, and only a trace id.** Allowed: GitLab dotenv (5 KB), Buildkite meta-data (100 KB), Azure `isOutput` with `dependsOn`, `$BASH_ENV` within a CircleCI job. Rationale: these are the documented channels; none is secret-safe. Verify: reviewer reads the pipeline template: the carried key is `traceparent` or `trace_id`, nothing else.
9. **A composite action that needs the job span id takes `${{ job.check_run_id }}` in a step `env:` or as an input default.** Never rely on `GITHUB_JOB` (job key, not numeric). Rationale: published composites do exactly this; no env var holds the check-run id. Verify: `git ls-files -z '*.yml' | xargs -0 -r grep -n 'job\.check_run_id'` hits the writer step; an acceptance run prints a numeric value (the owner must run that once: not observed here).
10. **A `workflow_run` consumer reads `github.event.workflow_run.id` and `.run_attempt` and links to the dispatching run's root span.** Rationale: the webhook schema requires `run_attempt`. Verify: `git ls-files -z '.github/workflows/*.yml' | xargs -0 -r grep -n -E 'workflow_run\.id' | grep -v run_attempt` lists nothing that builds a trace link without the attempt.
11. **After "re-run failed jobs", count a missing attempt-N span as normal, not as a failure.** Rationale: attempt 2 lists every job, with carried-over copies that keep attempt-1 timestamps and no process. Verify: dashboard queries select by span `status` and `start_time` within the attempt's run window, not by job-name presence.
12. **Write only upper-case carrier keys into a child environment, and strip any lower-case `traceparent`, `tracestate`, `baggage` from the per-child copy.** Rationale: Windows lookup is case-insensitive and Linux is not; a block holding both names is undefined. Verify: the `TEL-CORR-04` grep plus a unit test that the per-child map has exactly one key per carrier name.
13. **A hand-written carrier lowercases nothing and uppercases everything it reads.** The propagator requests `traceparent`; the carrier maps it to `TRACEPARENT`. Rationale: case G above. Verify: a test starting the tool with `TRACEPARENT` set and asserting the exported trace id.
14. **Pass context into a container with `docker run -e TRACEPARENT -e TRACESTATE -e BAGGAGE`, and never `-e OTEL_EXPORTER_OTLP_HEADERS`.** Rationale: `docker run` drops it by default and `docker inspect` prints `-e` values. Verify: `git ls-files -z '*.yml' '*.yaml' '*.sh' | xargs -0 -r grep -n -E 'docker run' | grep -v -E '\-e TRACEPARENT|--env-file'` is reviewed; the same grep for `OTLP_[A-Z_]*HEADERS` prints nothing.
15. **For ssh and sudo, name the variables on both sides or use a file carrier.** `AcceptEnv`/`SendEnv`/`SetEnv` for ssh, `env_keep` or an explicit `sudo` env assignment per the policy for sudo. Rationale: defaults pass nothing. Verify: stub-child test (`TEL-CORR-12`) across the hop.
16. **Date every provider fact.** `CI_TRACEPARENT` (docs 2026-06-17), `CI_JOB_RETRY_COUNT` (19.3), Buildkite v3.100 and v3.135, Jenkins plugin 3.1605.v37c3e29857e5 (2026-11-14). Rationale: all of these moved within 2026. Verify: `git ls-files -z '*.md' | xargs -0 -r grep -n -E 'CI_TRACEPARENT|BUILDKITE_RETRY_COUNT'` hits carry an "as of" date.

## AI-agent angle

| Mistake an LLM makes | Why | Smallest mechanical check |
|---|---|---|
| Says "GitLab, CircleCI and Azure inject no trace context, mint and carry" | trained before `CI_TRACEPARENT` (2026-06) | grep the pipeline for `CI_TRACEPARENT`; the test in rule 1 |
| Reads `TRACEPARENT` on GitLab and expects the platform to set it | the variable is `CI_TRACEPARENT` | `printenv TRACEPARENT CI_TRACEPARENT` in a job: only the second is set |
| Re-derives a GitLab trace id from `CI_PIPELINE_ID` | looks like GitHub's recipe | rule 2 grep |
| Treats `GITHUB_JOB` as the job id, or invents `GITHUB_JOB_ID` / `GITHUB_CHECK_RUN_ID` | no such env var exists; only `job.check_run_id` | grep for those names |
| Carries the trace id in Azure output variables or GitLab dotenv across all jobs | works for the happy path, misses fan-in and retries | rule 6 grep; a two-job test without `dependsOn` |
| Assumes CircleCI keeps the workflow id on rerun | GitHub's run id behaves that way | API doc: rerun returns "newly-created workflow" |
| Expects the Rust `opentelemetry-env-carrier` crate or `opentelemetry::propagation::EnvCarrier` | invented; none exists as of 2026-12 | `cargo tree`; wave-1 `TEL-CORR-13` grep |
| Writes a Rust `Extractor::get` that does `map.get(key)` | HTTP-header habit; the propagator asks lower-case | case G test |
| Imports `TextMapCompositePropagator` from `opentelemetry_sdk::propagation` | it is in `opentelemetry::propagation` in 0.33.1 | `cargo check` (it failed with E0432 here) |
| Calls `std::env::set_var` before spawning | easy, wrong under threads, `unsafe` in edition 2024 | `TEL-CORR-03` grep |
| Exports `OTEL_EXPORTER_OTLP_HEADERS` "so child tools can export" or ticks the Jenkins export box | convenience | rule 7 grep and canary test |
| Believes `docker run` or `sudo` inherits `TRACEPARENT` | works in a bare shell | the boundary probe above |

## Contested / evolving

- **GitLab `CI_TRACEPARENT`**: shipped in docs, still being aligned. The export-span flag was fully enabled on gprd 2026-10-19 with cleanup pending; child-pipeline correlation needs a second flag. Which release first contains the variable is UNVERIFIED. Trend: more CI systems expose a context; `TEL-CI-05` shrinks toward "adopt what the system gives". As of 2026-12-04.
- **Padding versus hashing of a trace id**: GitLab pads a number, GitHub's receiver hashes; neither sets the W3C random flag the same way. Sampler behaviour depends on the SDK's sampler generation (`TraceIdRatioBased` is deprecated, behaviour frozen until 2027-01-01 per wave-1).
- **Run-level attempt**: only GitHub has it; the cicd semconv has no attempt attribute (wave-1). A system-neutral attribute would help; no proposal was found.
- **Env carrier auto-extraction**: still spec issue 5398 (wave-1); GitLab and Jenkins expose differently named variables, which makes a universal auto-reader harder.
- **Composite `job` context**: works in the field, not stated in the docs. Docs could change; re-check when the contexts page changes.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/variables/predefined_variables.md | GitLab predefined variables (primary) | master, read 2026-12-04 | `CI_TRACEPARENT`, `CI_TRACESTATE`, `CI_JOB_RETRY_COUNT` |
| https://docs.gitlab.com/ci/variables/predefined_variables/ | Rendered GitLab page (primary) | 2026-12-04 | confirms the same table |
| https://gitlab.com/api/v4/projects/gitlab-org%2Fgitlab/repository/commits/086c28dc/diff | Docs commit adding the trace variables (primary) | 2026-06-17 | dates the feature |
| https://gitlab.com/gitlab-org/gitlab/-/work_items/631980 | Feature-flag tracker for the span id (primary) | update 2026-10-29 | rollout, child-pipeline caveat |
| https://gitlab.com/gitlab-org/embody-team/experimental-observability/documentation/-/work_items/84 | GitLab design plan (primary, intent only) | undated | span id formula, retry plans |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/jobs/_index.md | GitLab job retry docs (primary) | 2026-12-04 | new job id on retry |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/variables/dotenv_variables.md | dotenv channel (primary) | 2026-12-04 | 5 KB, user-readable |
| https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/pipelines/downstream_pipelines.md | parent-child and multi-project (primary) | 2026-12-04 | trigger retry recreates downstream |
| https://buildkite.com/docs/pipelines/configure/environment-variables | Buildkite env vars (primary) | 2026-12-04 | job, build, retry, rebuilt-from |
| https://raw.githubusercontent.com/buildkite/docs/main/pages/agent/self_hosted/monitoring_and_observability/tracing.md | Buildkite agent tracing (primary) | v3.100+, v3.135, 2026-12-04 | injected carriers |
| https://raw.githubusercontent.com/buildkite/docs/main/pages/pipelines/integrations/observability/opentelemetry.md | Buildkite control-plane tracing (primary) | 2026-12-04 | trigger-step precedence, retry attributes |
| https://raw.githubusercontent.com/buildkite/docs/main/pages/pipelines/configure/retry.md | Buildkite retry docs (primary) | 2026-12-04 | new job per retry |
| https://buildkite.com/docs/agent/v3/cli/reference/meta-data | Buildkite meta-data (primary) | 2026-12-04 | job-to-job channel, limits |
| https://circleci.com/docs/reference/variables/ | CircleCI variables (primary) | 2026-12-04 | workflow, pipeline, job ids |
| https://circleci.com/docs/api/v2/operations/rerunWorkflow.md | CircleCI rerun API (primary) | 2026-12-04 | new workflow id on rerun |
| https://circleci.com/docs/guides/orchestrate/workflows/ | CircleCI workflows (primary) | 2026-12-04 | rerun limit 100 |
| https://circleci.com/docs/guides/orchestrate/pipeline-variables/ | CircleCI pipeline values (primary) | 2026-12-04 | `pipeline.id` |
| https://circleci.com/docs/guides/security/set-environment-variable/ | CircleCI env vars and `BASH_ENV` (primary) | 2026-12-04 | in-job channel |
| https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables | Azure predefined variables (primary) | 2026 | attempt variables, env mapping |
| https://learn.microsoft.com/en-us/azure/devops/pipelines/process/set-variables-scripts | Azure output variables (primary) | updated 2025-10-27 | channel limits |
| https://learn.microsoft.com/en-us/azure/devops/pipelines/process/runs | Azure run process (primary) | updated 2026-05-07 | per-step process, env not preserved |
| https://plugins.jenkins.io/opentelemetry/ | Jenkins plugin page (primary) | 2026-12-04 | env export option |
| https://raw.githubusercontent.com/jenkinsci/opentelemetry-plugin/main/docs/job-traces.md | Jenkins plugin trace docs (primary) | 2026-12-04 | injected variables |
| https://api.github.com/repos/jenkinsci/opentelemetry-plugin/releases/latest | Jenkins plugin release (primary) | 2026-11-14 | version date |
| https://www.jenkins.io/doc/book/pipeline/jenkinsfile/ | Jenkins built-in env vars (primary) | 2026-12-04 | `BUILD_NUMBER`, masking limits |
| https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | GitHub contexts (primary) | 2026-12-04 | `job.check_run_id`, availability |
| https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | GitHub events (primary) | 2026-12-04 | `workflow_run` limits, dispatch limits |
| https://docs.github.com/en/actions/reference/workflows-and-actions/variables | GitHub default env vars (primary) | 2026-12-04 | `GITHUB_RUN_ATTEMPT` |
| https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs | GitHub re-run docs (primary) | 2026-12-04 | outputs kept, 30 days, 50 re-runs |
| https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations | GitHub reusable workflows (primary) | 2026-12-04 | caller `github` context |
| https://raw.githubusercontent.com/octokit/webhooks/main/payload-schemas/api.github.com/common/workflow-run.schema.json | Webhook payload schema (primary-ish, community maintained) | 2026-12-04 | `run_attempt` in `workflow_run` |
| https://github.com/lycheeverse/lychee-action/blob/master/action.yml | Composite action using `job.check_run_id` | v2.9.0, 2026-07 | field evidence |
| https://github.com/check-spelling/check-spelling/blob/main/action.yml | Composite action using `job.check_run_id` | 2026-12-04 | field evidence |
| https://api.github.com/repos/ocx-sh/ocx/actions/runs/47172039629 | Public run API (observed) | 2026-12-03 | partial re-run job listing |
| https://crates.io/api/v1/crates/opentelemetry | crates.io metadata (primary) | 0.33.1, 2026-10-09 | Rust versions |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md | Env-carrier spec (primary) | Stable, 1.63.0 | key normalisation, Windows note |
| https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables | Win32 environment blocks (primary) | 2025-07 | block format |
| https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw | CreateProcessW (primary) | 2025-07 | `lpEnvironment` |
| https://docs.python.org/3/library/os.html#os.environ | Python `os.environ` (primary) | 3.14 era | Windows upper-casing |
| https://doc.rust-lang.org/std/process/struct.Command.html#method.env | Rust `Command::env` (primary) | 1.100 era | Windows case-insensitivity |
| https://man.openbsd.org/sshd_config#AcceptEnv | sshd `AcceptEnv` (primary) | 2026-12-04 | default accepts nothing |
| https://man.openbsd.org/ssh_config#SendEnv | ssh `SendEnv`/`SetEnv` (primary) | 2026-12-04 | client side |
| https://www.sudo.ws/docs/man/sudoers.man/ | sudoers `env_reset` (primary) | 2026-12-04 | default env strip |

Scratch files (all under `.agents/research/telemetry-correlation/scratch/ci-systems-and-probes/`): `boundary-probe.sh`, `exp-boundaries.txt`, `exp-rust-env-carrier.txt`, `exp-gh-partial-rerun.txt`, `exp-derive.txt`, `derive.sh`, `rustprobe.main.rs`, `rustprobe.Cargo.toml`. Raw fetched pages and the Rust build live in `~/.cache/research-lang/telemetry-tools/ci-systems-and-probes/`. No containers or background processes remain.

## Spot-check (independent, 2026-12-04)

| claim | verdict | source URL | correction |
|---|---|---|---|
| GitLab `CI_TRACEPARENT`/`CI_TRACESTATE` are job-only, format `00-<trace_id>-<span_id>-01`, `gitlab=pipeline:<id>;job:<id>`; no plain `TRACEPARENT` | confirmed | https://gitlab.com/gitlab-org/gitlab/-/raw/master/doc/ci/variables/predefined_variables.md | none; the page names no introduction release (consistent with the dive's UNVERIFIED) |
| `CI_JOB_RETRY_COUNT` introduced in GitLab 19.3 | confirmed | same | none |
| `CI_UPSTREAM_PIPELINE_ID` introduced in 18.9 | confirmed | same | none; it is "pre-pipeline" availability |
| Buildkite agent v3.100+ injects `TRACEPARENT`, `TRACESTATE`, `UBER_TRACE_ID`, `X_B3_*`, `X_AMZN_TRACE_ID`; flags v4 `--opentelemetry-tracing`, v3 `--tracing-backend=opentelemetry`; default `localhost:4317` | confirmed | https://raw.githubusercontent.com/buildkite/docs/main/pages/agent/self_hosted/monitoring_and_observability/tracing.md | none |
| CircleCI rerun returns "The ID of the newly-created workflow"; body fields `from_failed`, `jobs`, `enable_ssh`, `sparse_tree` | confirmed | https://circleci.com/docs/api/v2/operations/rerunWorkflow.md | none; extra: `enable_ssh` requires `jobs` and excludes `from_failed` |
| Azure `System.JobAttempt`/`StageAttempt` increment on retry; `System.JobId` per attempt; env mapping `Build.X` to `BUILD_X` | confirmed | https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables | page gives only one example (`Build.ArtifactStagingDirectory`); the general rule is inference, as the dive already words it. The page was read to char 100000 of ~101900 |
| Jenkins plugin exposes `TRACEPARENT`, `TRACESTATE`, `TRACE_ID`, `SPAN_ID` in shell/bat/powershell steps | confirmed | https://raw.githubusercontent.com/jenkinsci/opentelemetry-plugin/main/docs/job-traces.md | none; release date 2026-11-14 and the OTLP-headers export option were not re-fetched |
| `opentelemetry` crate 0.33.1 released 2026-10-09 | confirmed | https://crates.io/api/v1/crates/opentelemetry | none; the `TextMapCompositePropagator` module path and 0.33.2 for stdout were not re-fetched |
| sshd `AcceptEnv` default accepts nothing | corrected (minor) | https://man.openbsd.org/sshd_config | man page: "The default is not to accept any environment variables", but `TERM` is "always accepted whenever the client requests a pseudo-terminal". Irrelevant to carrier keys |
| octokit `workflow_run` schema requires `run_attempt` and `previous_attempt_url` | confirmed | https://raw.githubusercontent.com/octokit/webhooks/main/payload-schemas/api.github.com/common/workflow-run.schema.json | none |

Totals: 9 rows checked, 8 confirmed, 1 corrected (minor), 0 unverifiable.
