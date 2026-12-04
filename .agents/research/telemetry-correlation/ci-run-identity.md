---
title: "CI run, attempt and job identity mapped onto traces"
topic: ci-run-identity
agent: sonnet worker (telemetry program, wave 1 deep dive)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 30
scope: >
  How a CI run's identity (run, attempt, job, matrix leg) reaches every process on every machine, across
  reruns and dispatch hops, and which one scheme a rule can mandate. Covers GitHub Actions in depth
  (the fleet's only CI), a provider variable table for GitLab, Buildkite, CircleCI, Azure Pipelines and
  Jenkins, the cicd/vcs semantic conventions, the githubreceiver and gitlabreceiver id formulas, the random
  trace-id flag and sampling consistency, and a local experiment (Python SDK 1.45.3, Collector contrib
  0.166.0, DuckDB 2.0.1). Not covered: the env-var carrier status (dive `env-carrier`), metric design
  (dive `cardinality`), collector deployment (wave 2), non-Python SDK behaviour (only the spec and the Python
  SDK were exercised).
---

# CI run, attempt and job identity mapped onto traces

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [Provider identity table](#1-provider-identity-table)
   2. [Semantic conventions: what exists and what does not](#2-semantic-conventions-what-exists-and-what-does-not)
   3. [Receiver source: the two id formulas, settled](#3-receiver-source-the-two-id-formulas-settled)
   4. [One trace per run or per attempt](#4-one-trace-per-run-or-per-attempt)
   5. [Derived versus minted trace ids](#5-derived-versus-minted-trace-ids)
   6. [Randomness, the W3C flag and sampling](#6-randomness-the-w3c-flag-and-sampling)
   7. [Handoff channels](#7-handoff-channels)
   8. [Parent versus link](#8-parent-versus-link)
   9. [The decided scheme and the GitHub Actions recipe](#9-the-decided-scheme-and-the-github-actions-recipe)
   10. [Run ids and metrics](#10-run-ids-and-metrics)
   11. [Fleet evidence and the owner finding](#11-fleet-evidence-and-the-owner-finding)
   12. [Local experiment](#12-local-experiment)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Sources](#sources)

## Summary

- Run-level "attempt" exists only on GitHub Actions (`GITHUB_RUN_ATTEMPT`); every other provider fetched models a rerun as a new build/pipeline (Buildkite rebuild, Jenkins) or as a job-level retry counter (Azure `System.JobAttempt`, Buildkite `BUILDKITE_RETRY_COUNT`, GitLab `CI_JOB_RETRY_COUNT`).
- `cicd.pipeline.run.id` exists in the registry (Release Candidate, string, example `120912`) and as the identifying attribute of the `cicd.pipeline.run` entity; the pipeline-run SPAN table does not list it. Both scout camps were half right.
- No attempt or retry attribute exists anywhere in the cicd registry, span tables, entities or metrics (all fetched 2026-12-04). An attempt attribute must be a named project extension.
- githubreceiver `main` derives the trace id as `sha256("%d%dt" % (run_id, run_attempt))[:32]` (no separator), so each attempt is its own trace, and the root span carries a span link to the attempt N-1 trace. The check-run id feeds job, queue and step span ids only, never the trace id.
- gitlabreceiver derives the trace id from pipeline id plus `finishedAt` (not computable inside a running job), sets no links and handles no retries; GitLab ids therefore cannot be derived in-step and must be minted and carried.
- Decision: one trace per ATTEMPT; on GitHub the trace id is DERIVED with the receiver's exact formula so no carrier is needed and in-step spans join the receiver's trace; elsewhere it is MINTED at the root job and carried.
- Decision: run attributes are `cicd.pipeline.run.id` (string), project extension `<reverse-domain>.ci.run.attempt` (int), `cicd.pipeline.task.name`, `cicd.pipeline.task.run.id`. `cicd.pipeline.task.run.id` on GitHub needs `${{ job.check_run_id }}`, which is not an environment variable.
- Decision: a dispatched run gets its own derived trace and a span LINK (never a parent) to the dispatcher's job span, passed as one `parent_traceparent` input or payload field.
- A minted id in a job `outputs:` value is unsafe under "re-run failed jobs": jobs not re-run keep their outputs from the previous attempt, so a re-run job would join the attempt-1 trace. Derived ids have no such failure.
- A SHA-256 prefix qualifies as the W3C `random-trace-id` (uniform low 7 bytes): measured sampled fractions 0.496 to 0.501 at a 50 percent sampler. A left-padded run id does not: it sampled 100 percent under the 64-bit legacy sampler and 0 percent under the 56-bit composite sampler.
- Three independent processes with an identical sampler configuration and a derived id agree 100 percent (identical decision digests, 33 of 33 complete traces); with differing ratios (.5/.25/.75) derived ids gave 102 partial traces of 153, whereas a minted carrier plus `ParentBased` gave 0 partial of 114.
- The legacy `TraceIdRatioBased` (deprecated, no behaviour change before 2027-01-01) and the composite ProbabilitySampler disagree on 2450 of 5000 derived ids: never mix them across processes of one run.
- Mandate in CI: processes export with `parentbased_always_on` (carrier or derived parent says sampled) and downsample once at the Collector keyed by trace id; per-step ratio samplers make partial traces whenever configuration drifts.
- Receiver formula weakness: no separator, so `(1234567890, 12)` and `(12345678901, 2)` hash identical input (verified). Real-world likelihood UNVERIFIED; keep the formula for interop and record the caveat.
- Run id and attempt are never metric dimensions: the cicd metrics page lists none, and states that associating the run entity with metrics causes high cardinality and is opt-in.
- Owner finding: `ocx_telemetry/src/ci.rs:56-80` emits `cicd.pipeline.run.id` without attempt and `cicd.pipeline.task.run.id` only for GitLab; it must add an attempt attribute and derive (not mint) the trace id when no `TRACEPARENT` is present in CI.

## Findings

### 1. Provider identity table

All values fetched 2026-12-04. "Rerun" column states what the docs say, or UNVERIFIED where the fetched page was silent.

| Provider | Run | Attempt (run level) | Job | Job attempt | Matrix / parallel index | Rerun semantics |
|---|---|---|---|---|---|---|
| GitHub Actions | `GITHUB_RUN_ID` "A unique number for each workflow run within a repository" ([variables](https://docs.github.com/en/actions/reference/workflows-and-actions/variables)) | `GITHUB_RUN_ATTEMPT` "A unique number for each attempt of a particular workflow run" (same page); starts at 1, incremented per re-run ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)) | `GITHUB_JOB` is the `job_id` string only (variables page); numeric id only via the `job.check_run_id` context ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)) | none separate: attempt is run-wide | `matrix` context; `strategy.job-index` UNVERIFIED (page truncated) | `run_id` and `run_number` stay, `run_attempt` increments ([contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)); "re-run failed jobs": unselected jobs "keep their outputs from the previous attempt"; max 50 re-runs, within 30 days ([re-run](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)) |
| GitLab CI | `CI_PIPELINE_ID` (instance-unique), `CI_PIPELINE_IID` (project-unique) ([predefined](https://docs.gitlab.com/ci/variables/predefined_variables/)) | none; whether a pipeline retry keeps `CI_PIPELINE_ID`: page silent, UNVERIFIED | `CI_JOB_ID` (instance-unique) | `CI_JOB_RETRY_COUNT`, "0 on the first run", documented as introduced in GitLab 19.3 (as fetched) | `CI_NODE_INDEX` / `CI_NODE_TOTAL` (only with `parallel`) | Upstream links: `CI_UPSTREAM_PIPELINE_ID`, `CI_UPSTREAM_JOB_ID`; new job id on retry: page silent, UNVERIFIED |
| Buildkite | `BUILDKITE_BUILD_ID` (UUID), `BUILDKITE_BUILD_NUMBER` ([env vars](https://buildkite.com/docs/pipelines/configure/environment-variables)) | none; a rebuild is a NEW build with `BUILDKITE_REBUILT_FROM_BUILD_ID` | `BUILDKITE_JOB_ID` (UUID), `BUILDKITE_STEP_ID`, `BUILDKITE_STEP_KEY` | `BUILDKITE_RETRY_COUNT` | `BUILDKITE_PARALLEL_JOB` (from 0) / `BUILDKITE_PARALLEL_JOB_COUNT` | `BUILDKITE_TRIGGERED_FROM_BUILD_ID` names the triggering build |
| CircleCI | `CIRCLE_WORKFLOW_ID`, `CIRCLE_PIPELINE_ID` ([variables](https://circleci.com/docs/reference/variables/)) | none documented | `CIRCLE_WORKFLOW_JOB_ID`, `CIRCLE_BUILD_NUM` (per job) | none documented | `CIRCLE_NODE_INDEX` (0-based) / `CIRCLE_NODE_TOTAL` | page does not say whether a workflow rerun keeps `CIRCLE_WORKFLOW_ID`: UNVERIFIED |
| Azure Pipelines | `Build.BuildId`, `System.PlanId` ("a single pipeline run") ([variables](https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables?view=azure-devops)) | none at run level | `System.JobId` "a single attempt of a single job" (new id per retry); `System.JobName` stable across retries | `System.JobAttempt`, `System.StageAttempt`, `System.PhaseAttempt` start at 1; env form `SYSTEM_JOBATTEMPT` | `System.PhaseAttempt` distinct from job only in matrix | whole-pipeline rerun ids: page silent, UNVERIFIED |
| Jenkins (OTel plugin) | `ci.pipeline.run.number` (build number) and `ci.pipeline.run.url`; "no separate run ID attribute" ([job-traces](https://raw.githubusercontent.com/jenkinsci/opentelemetry-plugin/main/docs/job-traces.md)) | none; each build is a trace | step spans `jenkins.pipeline.step.*` | none | matrix axis attributes on the root span | retries not covered on the page; env `TRACEPARENT`, `TRACESTATE`, `TRACE_ID`, `SPAN_ID` exposed to shell steps |

Reading of the table: only GitHub has a run-level attempt. For every other provider a rerun is either a new run id or a job-level counter, so "trace per run-level execution, attempt as a span attribute on jobs" is the provider-neutral form; GitHub's run attempt is the one place where the run id alone is ambiguous.

Buildkite also traces on its own: the agent exports OTLP, passes trace context to child processes as `TRACEPARENT`/`TRACESTATE` (plus Jaeger, B3, X-Ray forms) from v3.100, and names the job span `organization/pipeline/step-key` with `buildkite.job_id` ([agent tracing](https://buildkite.com/docs/agent/self-hosted/monitoring-and-observability/tracing)). The page does not say whether a trace spans a build or a job. A rule must therefore say: when the CI system already injects `TRACEPARENT`, use it as the parent and do not derive (Buildkite, Jenkins).

### 2. Semantic conventions: what exists and what does not

Settled scout conflict 4 (all pages fetched 2026-12-04).

- The registry lists 16 `cicd.*` attributes, all type string, all Release Candidate, including `cicd.pipeline.run.id` ("The unique identifier of a pipeline run within a CI/CD system", example `120912`), `cicd.pipeline.run.state`, `cicd.pipeline.run.url.full`, `cicd.pipeline.task.name`, `cicd.pipeline.task.run.id`, `cicd.pipeline.task.run.url.full`, `cicd.worker.id` ([registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/)). Correlation scout: correct.
- The pipeline-run span table lists exactly three attributes: `cicd.pipeline.result` (Required), `error.type` (Conditionally Required), `cicd.pipeline.action.name` (Opt-In). The page states the run span is `SERVER` kind, the task run span `INTERNAL`, both Release Candidate ([spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/)). Practitioner and shifts scouts: correct about the span table.
- The reconciliation is the entity model: `cicd.pipeline.run` is an entity whose identifying attribute is `cicd.pipeline.run.id` (Required) with `cicd.pipeline.run.url.full` Recommended; `cicd.pipeline` is identified by `cicd.pipeline.name`; `cicd.worker` by `cicd.worker.id`; all three Release Candidate ([entities](https://opentelemetry.io/docs/specs/semconv/registry/entities/cicd/)). The span page only says "Any resources of the CI/CD and VCS resource conventions that apply SHOULD be used". So the run id reaches a span as a RESOURCE attribute, which is exactly how `ocx_telemetry` emits it (finding 11).
- The task-run span carries `cicd.pipeline.task.run.id` as Required, and "MUST be unique within that run"; across runs of one pipeline it MAY repeat ([spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/)).
- Attempt: the registry, the span tables, the entity page and the metrics page contain no attempt or retry attribute. The absence is directly observed on four fetched pages.
- Span name guidance: `{action} {pipeline}` when a low-cardinality pipeline name exists, else `{action}` ([spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/)).
- Type divergence: the registry types `cicd.pipeline.run.id` as string; gitlabreceiver writes it with `attrs.PutInt` ([gitlab source](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/receiver/gitlabreceiver/traces_event_handling.go)). A backend joining GitLab and GitHub data on that key sees int versus string. Rule: always string.

```text
# correct (registry type is string)       # incorrect (gitlabreceiver today)
cicd.pipeline.run.id = "9876543210"        cicd.pipeline.run.id = 9876543210   (int)
```

### 3. Receiver source: the two id formulas, settled

Settled scout conflict 5. Source: `receiver/githubreceiver/trace_event_handling.go` on `main`, fetched 2026-12-04 ([source](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/receiver/githubreceiver/trace_event_handling.go)); the latest contrib release is v0.166.0, 24 Nov 2026 ([releases](https://github.com/open-telemetry/opentelemetry-collector-contrib/releases/latest)).

```go
// as read (fetch tool paraphrased the surrounding code; the format strings are quoted)
input := fmt.Sprintf("%d%dt", runID, runAttempt)   // newTraceID: sha256, first 32 hex chars
input := fmt.Sprintf("%d%ds", runID, runAttempt)   // newParentSpanID: root span, hex chars [16:32]
input := fmt.Sprintf("%d-j",  checkRunID)          // job span id when UseCheckRunID is on
input := fmt.Sprintf("%d-q",  checkRunID)          // queue span id
input := fmt.Sprintf("%d-%s-s", checkRunID, step)  // step span id
// legacy (gate off): "%d%d%s" run, attempt, jobName  and  "%d%d%s%s%d" run, attempt, job, step, number
```

- Trace id = run id + attempt. The exemplar audit's reading (`sha256(run, attempt, 't')`) is right; the scouts' "run id and check-run id" is only true of job, queue and step span ids (and of the CNCF post's wording, finding below).
- Rerun handling is in code, not in the README: `createRootSpan` adds a span link when `GetPreviousAttemptURL() != ""` and `GetRunAttempt() > 1`, with the trace id recomputed as `newTraceID(runID, attempt-1)`; the link sets only a trace id (no span id, no attributes). The exemplar audit is right; the scouts' "undocumented reruns" is right for the README, which "doesn't describe rerun behavior" ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/receiver/githubreceiver/README.md)).
- The run id and attempt are NOT written as span attributes by this file; they are hash inputs only (the attribute builders `getWorkflowRunAttrs` and `getWorkflowJobAttrs` were not in the fetched excerpt, so whether the receiver puts `cicd.pipeline.run.id` on its resource is UNVERIFIED).
- Span kinds: root `SERVER`, job/step/queue `INTERNAL`. The job span's parent is the root (same `newParentSpanID`), so the tree is root, jobs, steps and queue spans.
- Feature gate `receiver.githubreceiver.UseCheckRunID` is on by default per the README; disabling restores the legacy scheme that needs unique job names. Traces and metrics are alpha ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/receiver/githubreceiver/README.md)).
- Deterministic by design: "Each Trace and Span ID is deterministic", so a tool inside a step can emit correlated telemetry; the README shows a shell helper `otel_github_traceparent` for this ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/receiver/githubreceiver/README.md)).
- gitlabreceiver: trace id `sha256("%dt%s" % (pipelineID, finishedAt))`, job span id from job id plus `startedAt`, no links, no retry handling ([gitlab source](https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/receiver/gitlabreceiver/traces_event_handling.go)). The `finishedAt` input exists only after the pipeline ends, so no in-flight process can compute it.
- Formula weakness, measured: no separator between run id and attempt. `sha256("123456789012t")` is the input for both `(1234567890, 12)` and `(12345678901, 2)`; the experiment printed `True` and the same trace id `4984f7ef3e25378ba131ff4fd2696e9a` (`scratch/ci-run-identity/out/sample_bias.txt`). Practical collision likelihood UNVERIFIED (depends on whether run ids of different magnitude share a receiver and whether a re-run count lines up).
- The receiver formula carries no repository or server namespace, so two GHES instances feeding one backend could collide: UNVERIFIED whether run ids are globally unique on github.com.
- Settled conflict 6 (CNCF article): both URLs exist. `.../2026/09/08/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file/` is dated 8 September 2026 ([post 1](https://www.cncf.io/blog/2026/09/08/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file/)); `.../2026/10/21/...-file-2/` is dated 21 October 2026, same author (George Sims), same title, listed as a Member Post, with no republish note ([post 2](https://www.cncf.io/blog/2026/10/21/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file-2/)). Practitioner and shifts scouts each cited a different one; both are real. Neither mentions reruns, and both say ids are "hashed from the workflow's run ID and each job's check run ID", which is loose wording versus the code (trace id uses run id and attempt). Cite the code, not the post.

### 4. One trace per run or per attempt

Decision: one trace per ATTEMPT on GitHub; a rerun starts a new trace linked to the previous attempt.

- The receiver does exactly that (finding 3), so an out-of-band exporter and in-step spans share one convention.
- A re-run happens up to 30 days later and up to 50 times ([re-run](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)). A trace per run would put spans weeks apart in one trace with overlapping job names; most backends cap trace window or span count, and the same job name would appear several times with no ordering signal besides time.
- "Re-run failed jobs" executes only failed jobs and their dependents with `run_attempt` N+1; the others are not executed at all ([re-run](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)). Attempt N+1 therefore is a partial trace by nature; the link points to the full attempt-1 trace. Say so in the dashboard: attempt 2 is not a complete run.
- Non-GitHub providers: no run-level attempt, so "attempt" degenerates to 1 and a job-level retry is a span attribute (`<reverse-domain>.ci.job.attempt`) on the task-run span, whose `cicd.pipeline.task.run.id` is new per attempt on Azure (`System.JobId` is per attempt).

### 5. Derived versus minted trace ids

| Property | Derived (GitHub: receiver formula) | Minted at root job and carried |
|---|---|---|
| Needs a carrier | no: `GITHUB_RUN_ID` and `GITHUB_RUN_ATTEMPT` are injected into every step of every job | yes: `GITHUB_ENV` inside a job, job `outputs:` across jobs, inputs across runs |
| Same id on another machine, in a reusable or composite workflow, in a matrix leg | yes | only if the carrier reached it |
| Rerun failed jobs only | each re-run job lands in attempt N+1 automatically | a value in `outputs:` of an un-re-run job is "kept from the previous attempt", so re-run jobs read the attempt-1 id and join the wrong trace |
| Out-of-band exporter (webhook receiver) joins | yes, by construction | no |
| Collision risk | formula flaws (finding 3) | none (random) |
| Works where the id depends on the finished run (GitLab) | no | yes |

Evidence: the experiment reproduced the receiver trace id from the shell and from Python identically (`ci-trace-context.out`: `TRACE_ID=416fc0ce6d61cb128b288e983f594864` for run `9876543210`, attempt 1; the exported spans carry the same id, `out/analysis.txt`). Minted ids were also correct, in a three-process run with a carrier file, one trace per attempt and the attempt-2 root linking to the attempt-1 trace.

Decision: derive on GitHub with the receiver's exact formula (interop outweighs the separator flaw); mint and carry everywhere the provider has no receiver convention or the provider already injects `TRACEPARENT`. Do not invent a third derivation.

### 6. Randomness, the W3C flag and sampling

- W3C Trace Context Level 2 (Candidate Recommendation Draft, 28 March 2024): when the `random-trace-id` flag (bit 1, 0x02) is set, "at least the right-most 7 bytes of the `trace-id` MUST be selected randomly" and uniform over 0 to 2^56-1; a deterministic or hashed id is allowed if the flag stays 0 unless the rightmost 7 bytes are uniformly random; left-padded shorter identifiers must carry flag 0 ([trace-context-2](https://www.w3.org/TR/trace-context-2/)). The document does not define hashed ids explicitly; the reading above follows its flag rules.
- SHA-256 output is pseudo-random and uniform, so a hash-derived id qualifies as "random or pseudo-random"; a counter, timestamp or padded run id does not. Measured: sampled fraction 0.501 (formula A) and 0.490 to 0.496 (formula B) at 50 percent; the padded id `(run << 8) | attempt` sampled 1.000 under legacy `TraceIdRatioBased` (which compares the low 64 bits, `TRACE_ID_LIMIT = (1<<64)-1`) and 0.000 under the 56-bit composite sampler (`out/sample_bias.txt`).
- Sampling rules: the ProbabilitySampler (Development) uses R and T, "if R >= T ... RECORD_AND_SAMPLE"; R is typically the rightmost 7 bytes of the trace id; samplers "SHOULD presume" Level 2 randomness unless `rv` is present; an `rv` in tracestate carries explicit randomness when the id is not random ([SDK spec](https://opentelemetry.io/docs/specs/otel/trace/sdk/), [probability sampling](https://opentelemetry.io/docs/specs/otel/trace/tracestate-probability-sampling/); the latter is "Development" and references spec v1.63.0).
- `TraceIdRatioBased` is Stable and deprecated in favour of the composable ProbabilitySampler; its algorithm is unspecified and cross-SDK incompatible, and the spec forbids changing its behaviour before 1 January 2027 ([SDK spec](https://opentelemetry.io/docs/specs/otel/trace/sdk/)). Measured here: legacy and composite agree on only 2550 of 5000 derived ids at 50 percent (`out/sampler_mix.txt`), so processes of one run must not mix them.
- `ParentBased` defaults: remote sampled, AlwaysOn; remote not sampled, AlwaysOff ([SDK spec](https://opentelemetry.io/docs/specs/otel/trace/sdk/)). An inherited unsampled flag is therefore obeyed by `ParentBased` and ignored by a bare ratio sampler.
- Python SDK 1.45.3: `IdGenerator.is_trace_id_random()` defaults to False for custom generators, and the SDK sets the 0x02 flag only when it is True or the parent carried it (`opentelemetry/sdk/trace/__init__.py:1180-1185` in the installed package). A derived-id generator must override it to claim the flag; the experiment deliberately left it False (honest default) and set 0x02 manually on the synthetic remote parent.
- Experiment (50 percent, 60 runs per scenario, 3 processes each; `out/analysis.txt`):

| Scenario | complete traces | partial traces |
|---|---|---|
| same ratio, derived id, `ParentBased` | 33 | 0 |
| same ratio, derived id, bare ratio | 34 | 0 |
| same ratio, minted + carrier, `ParentBased` | 33 | 0 |
| same ratio, minted + carrier, bare ratio | 32 | 0 |
| DRIFT .5/.25/.75, derived, bare ratio | 51 | 102 |
| DRIFT, derived, `ParentBased` | 42 | 111 |
| DRIFT, minted + carrier, bare ratio | 48 | 94 |
| DRIFT, minted + carrier, `ParentBased` | 114 | 0 |

Reading: with the same id and the same ratio any process agrees, because the decision is a pure function of the id; agreement breaks on configuration drift. Only a minted carrier with `ParentBased` makes the first sampler's decision binding. A derived id cannot carry a decision, so derived mode needs one configuration source (or no per-process sampling, finding 9). What breaks if the id is not random: biased or all-or-nothing sampling (padded id: 100 percent or 0 percent depending on SDK), and unequal weights when the adjusted count assumes uniform randomness.

### 7. Handoff channels

| Channel | Scope | Fetched facts | Verdict |
|---|---|---|---|
| derived from `GITHUB_RUN_ID`/`GITHUB_RUN_ATTEMPT` | every step, job, machine, composite and reusable workflow of the run | injected by the runner ([variables](https://docs.github.com/en/actions/reference/workflows-and-actions/variables)) | default; no carrier |
| `GITHUB_ENV` | later steps of the SAME job | not visible to the step that writes it; cannot overwrite `GITHUB_*`/`RUNNER_*`; `NODE_OPTIONS` blocked; multiline needs a delimiter ([workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands)) | use to publish `TRACEPARENT` to later steps |
| job `outputs:` plus `needs.<job>.outputs.*` | dependent jobs | mechanism per [pass job outputs](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/pass-job-outputs); size limits and matrix behaviour not on the fetched pages (UNVERIFIED) | never for a minted id (re-run staleness); acceptable for a derived `traceparent` string |
| artifacts / carrier file | any later job or run with API access | not fetched | last resort; needs a name keyed by run id and attempt, as `release-ocx/action.yml:147` already does for a scratch file |
| `workflow_dispatch` inputs | the dispatched run | at most 25 top-level inputs and 65,535 characters ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), [syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)); the create-dispatch API response includes `workflow_run_id`, `run_url`, `html_url` ([REST](https://docs.github.com/en/rest/actions/workflows?apiVersion=2022-11-28#create-a-workflow-dispatch-event)) | one input, `parent_traceparent` |
| `repository_dispatch` `client_payload` | the dispatched run | max 10 top-level properties, under 64KB, `event_type` at most 100 characters, response `204 No Content` (no run id) ([REST](https://docs.github.com/en/rest/repos/repos#create-a-repository-dispatch-event)) | one payload field, `parent_traceparent`; the caller cannot learn the child run id |
| `workflow_run` trigger | follow-up run | the page shows `github.event.workflow_run.id` in an example; `run_attempt` not on the page, UNVERIFIED ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)) | derive the parent from the event payload; no input is needed |

What `GITHUB_RUN_ID` is inside a dispatched run: the page "doesn't say" ([events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)); the fleet audit's observation is that dispatch starts a new run with its own id, and the API returning a new `workflow_run_id` supports this. Treat as: a dispatched run is a NEW run.

### 8. Parent versus link

- The spec: a child shares its parent's trace id; links relate spans "from the same or a different trace"; links added at creation "may be considered by Samplers", later links "may not" ([trace API](https://opentelemetry.io/docs/specs/otel/trace/api/#link)). The page gives no retry or fan-in guidance (UNVERIFIED anywhere in the primary spec).
- Decision table:

| Relation | Mechanism | Why |
|---|---|---|
| step or process inside a job | parent = job span (derived from `check_run_id`, or `TRACEPARENT`) | same attempt, same trace |
| job to job in one run (needs, fan-in, matrix) | all children of the run root, same trace; no cross-job parent | the receiver's tree is flat jobs under the root; fan-in is a shared trace, not a link |
| rerun attempt N to N-1 | link on the root span to attempt N-1's root, created at span creation | matches the receiver; a new trace per attempt |
| dispatched run to dispatcher | link on the child's root to the dispatcher's job span; child has its own derived trace | child is a separate run, rerunnable independently, may start long after the parent ended |
| external tool (Bazel, junit2otlp) inside a job | parent = job span via `TRACEPARENT` | one job, one trace |

### 9. The decided scheme and the GitHub Actions recipe

Decision:

1. One trace per attempt. Trace id (GitHub) = first 32 hex characters of `sha256(UTF-8 of "<GITHUB_RUN_ID><GITHUB_RUN_ATTEMPT>t")`, decimal digits, no separator, exactly the receiver. Elsewhere: mint (random 128 bit) at the root job and carry.
2. Root span id = hex characters 16 to 32 of `sha256("<run><attempt>s")`; job span id = hex characters 16 to 32 of `sha256("<check_run_id>-j")`.
3. Resource attributes on every process: `cicd.pipeline.run.id` (string), `<reverse-domain>.ci.run.attempt` (int, project extension; no semconv attribute exists), `cicd.pipeline.task.name` (`GITHUB_JOB`), `cicd.pipeline.task.run.id` (string `check_run_id`), `cicd.pipeline.name`, plus `<reverse-domain>.ci.provider` (the fleet's `sh.ocx.ci.provider`).
4. `traceparent` flags: `03` (sampled + random) because the id is a SHA-256 prefix.
5. Samplers in CI processes: `parentbased_always_on`; any downsampling happens once at the Collector keyed by trace id.
6. Dispatch hop: the dispatcher passes `parent_traceparent` (its job's derived traceparent) as one input or payload field; the child links to it and derives its own trace.

Scripts (tested; `ci-trace-context.sh` output equals Python's `hashlib` for run `9876543210`, attempt 1, check run `555`):

```yaml
# .github/actions/ci-trace-context/action.yml (composite) - first step of every job
- shell: bash
  env:
    CI_JOB_CHECK_RUN_ID: ${{ job.check_run_id }}   # not an env var by default
  run: |
    set -euo pipefail
    h() { printf '%s' "$1" | sha256sum | cut -d' ' -f1; }
    trace=$(h "${GITHUB_RUN_ID}${GITHUB_RUN_ATTEMPT}t" | cut -c1-32)
    job=$(h "${CI_JOB_CHECK_RUN_ID}-j" | cut -c17-32)
    {
      echo "TRACEPARENT=00-${trace}-${job}-03"
      echo "OTEL_RESOURCE_ATTRIBUTES=cicd.pipeline.run.id=${GITHUB_RUN_ID},acme.ci.run.attempt=${GITHUB_RUN_ATTEMPT},cicd.pipeline.task.name=${GITHUB_JOB},cicd.pipeline.task.run.id=${CI_JOB_CHECK_RUN_ID}"
      echo "OTEL_TRACES_SAMPLER=parentbased_always_on"
    } >> "$GITHUB_ENV"
```

```yaml
# dispatching a run: pass the link target, never a parent
- run: gh workflow run release.yml -f parent_traceparent="$TRACEPARENT"
# repository_dispatch: one payload field (max 10 top-level properties)
- run: gh api repos/$GITHUB_REPOSITORY/dispatches -f event_type=dist-updated -f 'client_payload[parent_traceparent]'="$TRACEPARENT"
```

Caveat: `OTEL_RESOURCE_ATTRIBUTES` values are `,`/`=` restricted and percent-encoded per the env spec; the fleet action comment already notes the junit2otlp restriction (`ocx/.github/actions/test-telemetry/action.yml:117-120`). Whether `TRACEPARENT` env is read by each SDK is the `env-carrier` dive's question; this recipe only mandates the value. Reading `job.check_run_id` requires the expression in YAML, so a composite action must receive it from the caller or use `${{ job.check_run_id }}` itself (composite actions run inside the job, so the context is available; UNVERIFIED whether the `job` context is exposed inside composite steps).

### 10. Run ids and metrics

- The cicd metrics page (status "Mixed", metrics Release Candidate) lists `cicd.pipeline.run.duration` (Histogram, `s`), `cicd.pipeline.run.active`, `cicd.pipeline.run.errors`, `cicd.worker.count`, `cicd.system.errors`. Their dimensions are `cicd.pipeline.name`, `cicd.pipeline.run.state`, `cicd.pipeline.result`, `error.type`, `cicd.worker.state`, `cicd.system.component`. No metric carries run id or attempt, and the page states that associating the `cicd.pipeline.run` entity with metrics causes high cardinality, so it is opt-in ([metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/)).
- Rule: run id, attempt, check-run id, commit and trace id are span, resource and log attributes only; a metric exported from a CI process must drop the run-entity resource attributes (Collector `resource` processor or SDK view) before export. Closed-set dimensions only.

### 11. Fleet evidence and the owner finding

- `ocx/crates/ocx_telemetry/src/ci.rs:56-80` (path in the commission shortened; the file lives at `/home/mherwig/dev/ocx-sh/ocx/crates/ocx_telemetry/src/ci.rs`): `attributes()` emits `sh.ocx.ci.provider`, then `cicd.pipeline.run.id` (GitHub `GITHUB_RUN_ID`; GitLab `CI_PIPELINE_ID`), `cicd.pipeline.task.name` (`GITHUB_JOB` or `CI_JOB_NAME`), `cicd.pipeline.task.run.id` (GitLab `CI_JOB_ID` only; GitHub passes `&None`). No attempt.
- `ocx/.github/actions/test-telemetry/action.yml:125-132`: attributes string uses `ocx.ci.run_id=${GITHUB_RUN_ID}` and `ocx.ci.job=${GITHUB_JOB}`; no attempt; the vocabulary differs from `ci.rs` (`cicd.pipeline.run.id`).
- `ocx/scripts/bep_to_otlp.py:577-593`: trace id from the Bazel invocation UUID (hash fallback), span ids `sha256(build_id\0suffix)[:16]`; unrelated to the run, so Bazel spans cannot join the CI job.
- `grimoire/.github/actions/release-ocx/action.yml:147`: the only use of `GITHUB_RUN_ATTEMPT` fleet-wide (`announce-tags-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}.txt`).
- Invocation-chains audit: 16 `gh workflow run` and 5 `repository_dispatch` hops, none passing a parent id or traceparent ([invocation-chains](../telemetry-audit/invocation-chains.md): sections on run-to-run hops and smells 1 to 3; its line 168 notes GitHub docs were not fetched there, now fetched above).

OWNER FINDING (ocx): yes, `cicd.pipeline.run.id` without attempt must change. Required changes, in order: (1) read `GITHUB_RUN_ATTEMPT` in `ci.rs` and emit the attempt extension attribute (`sh.ocx.ci.run.attempt`, int); keep the run id as string; (2) when in GitHub Actions and no valid `TRACEPARENT` is present, derive the trace id with the finding-5 formula instead of minting; (3) pass `${{ job.check_run_id }}` into a step env so `cicd.pipeline.task.run.id` exists on GitHub too; (4) retire `ocx.ci.run_id`/`ocx.ci.job` in favour of the `cicd.*` names, and add the attempt, in the copies of the push action (`ocx`, `ocx-mirror`, `conventions`); (5) hand the job's traceparent to `bep_to_otlp.py` and make the Bazel trace a child of the job span; (6) add `parent_traceparent` to the 16 + 5 hops.

### 12. Local experiment

Environment (recorded 2026-12-04): Python 3.14.10; `opentelemetry-sdk` 1.45.3, `opentelemetry-exporter-otlp-proto-http` 1.45.3; `otel/opentelemetry-collector-contrib` `otelcol-contrib version 0.166.0` with the `file` exporter; DuckDB (Python package) 2.0.1. All files under `.agents/research/telemetry-correlation/scratch/ci-run-identity/`: `ids.py` (formulas A receiver, B namespaced, C padded anti-pattern), `emit.py` (one CI process), `run_experiment.sh` (starts and removes the container), `analyze.py` (DuckDB), `sample_bias.py`, `ci-trace-context.sh`, `collector.yaml`, outputs in `out/`.

```sh
./run_experiment.sh                     # 3 separate processes per scenario, then the container is removed
~/.cache/research-lang/telemetry-tools/ciid-venv/bin/python analyze.py
```

Observed (`out/analysis.txt`): six (run, attempt) pairs gave six traces, each with three spans from three processes; the attempt-2 root of every run carries one link whose trace id equals the attempt-1 trace:

```text
run_id     | attempt | trace_id                         | spans | processes
9876543210 | 1       | 416fc0ce6d61cb128b288e983f594864 | 3     | 3
9876543210 | 2       | 8a2c36946160dc1c6273465677d1ebe2 | 3     | 3
...
link_points_to_attempt1: True (derived A, derived B, minted)
receiver formula check: sha256('98765432101t')[:32] = 416fc0ce... matches exported: 3 spans
```

Sampling results are in finding 6; the id-quality runs (`out/sample_bias.txt`) show identical decision digests across three processes for A and B and C, and divergent digests for per-process random ids (`8ed1e621f6`, `bccb45ee69`, `7202a08fd5`). Limits: only the Python SDK was exercised; the Collector file exporter, not the githubreceiver, produced the files (the receiver formula was reimplemented from source); port 4318 was occupied by another process, so the container used a Docker-assigned port; the container was stopped and removed.

## Normative guidance candidates

1. Rule: In CI, one trace represents one run ATTEMPT; a rerun MUST start a new trace and link to the previous attempt. Rationale: reruns happen weeks later and partially; one trace per run mixes them. Verify: grep the CI trace code for `previous` link creation, and inspect a rerun in the backend for two trace ids.
2. Rule: On GitHub Actions derive the trace id as the first 32 hex characters of `sha256` over the ASCII string `GITHUB_RUN_ID` immediately followed by `GITHUB_RUN_ATTEMPT` and `t`. Rationale: identical to githubreceiver, so in-step and webhook spans join without a carrier. Verify: `git ls-files -z | xargs -0 -r grep -E 'RUN_ATTEMPT'` finds the derivation in every telemetry-emitting action; run `ci-trace-context.sh` and compare with the exported trace id.
3. Rule: Do not mint a trace id for a CI run on GitHub and pass it through job `outputs:`. Rationale: re-run-failed-jobs keeps previous outputs, so re-run jobs join attempt N-1. Verify: `git ls-files -z '*.yml' '*.yaml' | xargs -0 -r grep -E 'outputs:' -A3 | grep -i traceparent` returns nothing.
4. Rule: When the CI system or a caller already provides a valid `TRACEPARENT` (Buildkite agent, Jenkins plugin, an enclosing step), use it as the parent and do not derive. Rationale: precedence of an explicit carrier over a derivation avoids splitting a trace. Verify: unit test with `TRACEPARENT` set expects the trace id from it.
5. Rule: Emit `cicd.pipeline.run.id` as a string, as a resource attribute, never as an int. Rationale: registry type is string; gitlabreceiver's int breaks joins. Verify: grep for `cicd.pipeline.run.id` with integer setters (`PutInt`, `int_value`, `with_attribute(.*i64`).
6. Rule: Every CI process emits an attempt attribute named with the organisation's reverse-domain prefix (`<domain>.ci.run.attempt`, int), never an un-prefixed `cicd.pipeline.run.attempt`. Rationale: the cicd namespace has no attempt attribute; squatting it risks a clash with a future convention. Verify: `grep -E 'cicd\.pipeline\.run\.attempt'` returns nothing outside a migration note.
7. Rule: `cicd.pipeline.task.run.id` is the check-run id on GitHub, passed through `${{ job.check_run_id }}`. Rationale: the numeric job id is not an environment variable. Verify: grep actions for `job.check_run_id`.
8. Rule: A dispatched run derives its own trace and links to the dispatcher via one `parent_traceparent` input or `client_payload` field; it must not adopt the dispatcher's trace id as its own. Rationale: separate run, independently rerunnable, async start. Verify: each `gh workflow run` and `repository_dispatch` site passes `parent_traceparent`: `git ls-files -z | xargs -0 -r grep -E 'gh workflow run|dispatches' ` and check the argument.
9. Rule: CI processes use `parentbased_always_on` and downsample once at a Collector keyed by trace id; per-process ratio samplers are forbidden in CI. Rationale: drift made 102 of 153 traces partial in the experiment. Verify: `grep -E 'OTEL_TRACES_SAMPLER(_ARG)?'` shows only `parentbased_always_on` in workflows.
10. Rule: Never mix `TraceIdRatioBased` and a ProbabilitySampler/composite sampler in processes of one run. Rationale: they agreed on 2550 of 5000 ids. Verify: one sampler name across `OTEL_TRACES_SAMPLER` settings.
11. Rule: A derived trace id must be a cryptographic-hash prefix, never a counter, timestamp or left-padded id. Rationale: padded ids sampled 100 percent or 0 percent. Verify: reviewer reads the id generator; a unit test checks the sampled fraction of 5000 consecutive run ids is within 0.45 to 0.55.
12. Rule: Set the W3C random flag (`03` instead of `01`) only for ids that are hash prefixes or SDK-random. Rationale: Level 2 requires uniform low 7 bytes when set. Verify: grep traceparent writers for `-03` against the id source.
13. Rule: Run id, attempt, check-run id, commit sha and trace id are never metric dimensions or metric resource attributes. Rationale: the semconv metrics page lists none and warns on cardinality. Verify: dump metric attribute keys in the CI smoke test and assert none of `cicd.pipeline.run.id`, `*.ci.run.attempt`, `cicd.pipeline.task.run.id` appear.
14. Rule: In job-to-job relations inside one run use the shared trace (children of the run root); do not create links between jobs. Rationale: links are for cross-trace causality; a flat tree matches the receiver. Verify: span-link count within one trace is 0 in the backend query.
15. Rule: Anywhere a scratch file, cache key or idempotency key is run-scoped, include the attempt: `${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}`. Rationale: the runner reuses directories across attempts (comment at `release-ocx/action.yml:142-146`). Verify: `git ls-files -z | xargs -0 -r grep -E 'GITHUB_RUN_ID' | grep -v RUN_ATTEMPT` shows only labels and URLs.
16. Rule: For providers without a receiver convention (GitLab, Azure, CircleCI) mint at the root job and carry via the provider's job-to-job channel; do not derive from a finish time. Rationale: gitlabreceiver's `finishedAt` input is unknowable mid-run. Verify: reviewer checks the carrier channel is documented per provider.

## AI-agent angle

| Typical mistake | Why it compiles but is wrong | Smallest mechanical check |
|---|---|---|
| Uses `GITHUB_RUN_ID` alone as the trace identity | rerun merges into attempt 1 | `grep -E 'GITHUB_RUN_ID' file` must co-occur with `GITHUB_RUN_ATTEMPT` in any telemetry code |
| Invents `cicd.pipeline.run.attempt` (or `cicd.pipeline.run.number`) as if it were semconv | plausible name, not in the 2026-12 registry | grep for `cicd\.pipeline\.run\.attempt` |
| Left-pads the run id into 128 bits as the trace id | non-uniform; sampling 100 or 0 percent | unit test: sampled fraction over 5000 consecutive ids |
| Concatenates run and attempt without a separator in a NEW scheme | `(1234567890,12)` equals `(12345678901,2)` | require a delimiter in any non-receiver derivation |
| Writes `echo "TRACEPARENT=..." >> $GITHUB_ENV` and reads it in the same step | `GITHUB_ENV` is visible to later steps only | step order lint: reader step index greater than writer |
| Passes a minted `traceparent` via job `outputs:` | stale after re-run failed jobs | grep `outputs:` blocks for `traceparent` |
| Dispatches with the parent's traceparent and uses it as the child's PARENT | child shares the parent's trace; reruns of the child pollute the parent | child root span must have a link, not a parent, from `parent_traceparent` |
| Reads `GITHUB_JOB` as a numeric job id | it is the `job_id` string; the numeric id is `job.check_run_id` | check `cicd.pipeline.task.run.id` is numeric in a CI smoke test |
| Adds run id as a label on a metric | unbounded series | metric attribute-key allowlist test |
| Sets `TraceIdRatioBased` per step "to keep volume low" | disagrees with other steps on drift, deprecated | grep `TraceIdRatioBased`, `traceidratio` in workflows |
| Trusts `GITHUB_RUN_ID` inside `repository_dispatch` to be the caller's | a dispatched run is a new run | rule 8 check |

## Contested / evolving

- cicd semantic conventions are Release Candidate everywhere fetched (attributes, entities, spans); the metrics page is "Mixed". An attempt attribute may still arrive; trend: the entity model (`cicd.pipeline.run`) is where it would land. Check the registry before every release of the rule. As of 2026-12.
- Sampling: ProbabilitySampler and the `th`/`rv` rules are Development; `TraceIdRatioBased` is deprecated with a no-change freeze until 1 January 2027. W3C Level 2 is still a Candidate Recommendation Draft (28 March 2024). Trend: composable samplers become the default; SDK coverage is uneven (Python ships them under `_sampling_experimental`).
- githubreceiver is alpha; the gate `UseCheckRunID` is documented as on by default, but the v0.166.0 release notes fetched did not mention it (UNVERIFIED whether it was promoted or removed). A future change of formula would silently split in-step traces from receiver traces: pin by test.
- GitLab: `CI_JOB_RETRY_COUNT` documented as introduced in 19.3 on the fetched page (as fetched, not independently confirmed); whether a retry gets a new job id is undocumented there.
- Whether a dispatch hop should be a parent or a link is a design choice the spec does not settle (fetched trace API page has no guidance); this dive picks "link" for independent rerunnability. Messaging semantic conventions might offer prior art; not fetched.
- Whether a derived id should carry the random flag: the W3C text does not address hashed ids; the reading here (uniform low 7 bytes suffice) is an interpretation. Downstream samplers presume randomness anyway ([SDK spec](https://opentelemetry.io/docs/specs/otel/trace/sdk/)).

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://docs.github.com/en/actions/reference/workflows-and-actions/variables | GitHub default environment variables (primary) | fetched 2026-12-04 | `GITHUB_RUN_ID`, `GITHUB_RUN_ATTEMPT`, `GITHUB_JOB` definitions |
| https://docs.github.com/en/actions/reference/workflows-and-actions/contexts | GitHub contexts (primary) | 2026-12-04 | `run_attempt` stays/increments, `job.check_run_id` |
| https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs | Re-run semantics (primary) | 2026-12-04 | failed-jobs outputs retained, 30 days, 50 re-runs |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands | `GITHUB_ENV`/`GITHUB_OUTPUT` (primary) | 2026-12-04 | handoff limits |
| https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/pass-job-outputs | Job outputs (primary) | 2026-12-04 | cross-job channel |
| https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | Trigger events (primary) | 2026-12-04 | dispatch input limits, `workflow_run` |
| https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax | Workflow syntax (primary, page truncated) | 2026-12-04 | `workflow_dispatch` input limits |
| https://docs.github.com/en/rest/actions/workflows?apiVersion=2022-11-28#create-a-workflow-dispatch-event | REST: dispatch (primary) | 2026-12-04 | returns `workflow_run_id` |
| https://docs.github.com/en/rest/repos/repos#create-a-repository-dispatch-event | REST: repository dispatch (primary) | 2026-12-04 | payload limits, 204 no run id |
| https://docs.gitlab.com/ci/variables/predefined_variables/ | GitLab predefined variables (primary) | 2026-12-04 | pipeline/job ids, retry count, upstream ids |
| https://buildkite.com/docs/pipelines/configure/environment-variables | Buildkite env vars (primary) | 2026-12-04 | retry count, rebuilt-from |
| https://buildkite.com/docs/agent/self-hosted/monitoring-and-observability/tracing | Buildkite agent tracing (primary) | 2026-12-04 | `TRACEPARENT` into jobs from v3.100 |
| https://circleci.com/docs/reference/variables/ | CircleCI variables (primary) | 2026-12-04 | workflow and job ids; rerun gap |
| https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables?view=azure-devops | Azure Pipelines variables (primary) | 2026-12-04 | job/stage/phase attempt |
| https://raw.githubusercontent.com/jenkinsci/opentelemetry-plugin/main/docs/job-traces.md | Jenkins OTel plugin traces (primary) | 2026-12-04 | `ci.pipeline.run.number`, env propagation |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | cicd span conventions (primary) | RC, 2026-12-04 | run span table has no run id |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/ | cicd attribute registry (primary) | RC, 2026-12-04 | `cicd.pipeline.run.id` entry |
| https://opentelemetry.io/docs/specs/semconv/registry/entities/cicd/ | cicd entity registry (primary) | RC, 2026-12-04 | run entity identity |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ | cicd metrics (primary) | Mixed/RC, 2026-12-04 | no run-id dimension, cardinality warning |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/receiver/githubreceiver/trace_event_handling.go | githubreceiver source at `main` (primary) | alpha, 2026-12-04 | exact formulas, attempt link |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/receiver/gitlabreceiver/traces_event_handling.go | gitlabreceiver source (primary) | 2026-12-04 | `finishedAt` derivation, int run id |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector-contrib/main/receiver/githubreceiver/README.md | githubreceiver README (primary) | 2026-12-04 | determinism claim, gate, helper |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/releases/latest | contrib release page | v0.166.0, 24 Nov 2026 | version anchor |
| https://opentelemetry.io/docs/specs/otel/trace/sdk/ | Trace SDK spec (primary) | 2026-12-04 | samplers, deprecation of `TraceIdRatioBased` |
| https://opentelemetry.io/docs/specs/otel/trace/tracestate-probability-sampling/ | Probability sampling (primary) | Development, 2026-12-04 | `th`, `rv`, randomness |
| https://opentelemetry.io/docs/specs/otel/trace/api/#link | Trace API link rules (primary) | Stable, 2026-12-04 | links at creation |
| https://www.w3.org/TR/trace-context-2/ | W3C Trace Context Level 2 (primary) | CRD 28 Mar 2024 | random flag |
| https://www.cncf.io/blog/2026/09/08/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file/ | CNCF member post | 2026-09-08 | scout conflict 6 |
| https://www.cncf.io/blog/2026/10/21/distributed-tracing-for-ci-pipelines-without-touching-a-single-workflow-file-2/ | CNCF member post (second) | 2026-10-21 | scout conflict 6 |
| https://opentelemetry.io/blog/2025/otel-cicd-sig/ | OTel blog on the CI/CD SIG (search result only, not fetched) | 2025 | UNVERIFIED context, listed for completeness |
