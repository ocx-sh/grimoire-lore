---
name: telemetry-correlate
description: Procedure for carrying trace and run identity across processes, CI steps, jobs, reruns, dispatch hops, containers and machines with OpenTelemetry, covering TRACEPARENT and BAGGAGE through a per-child environment copy, the parent ladder, CI run, attempt and job ids, derived GitHub Actions trace ids, adopting GitLab, Buildkite and Jenkins context, the closing job, sampling that agrees across processes, and the continuity test. Use when someone asks to link CI steps or jobs into one trace, propagate TRACEPARENT or trace context to a subprocess, container or child tool, make reruns or workflow_dispatch hops show up as linked traces, tag telemetry with the CI run id or attempt, or asks why a child process starts a new trace. Not for adding telemetry to a tool that emits none, which is telemetry-instrument, and not for querying the result, which is telemetry-analyze.
license: Apache-2.0
metadata:
  summary: Maps every process and CI hop of a run, resolves each tool's parent, installs the derived-id step or the adopt step, picks one root emitter, and proves continuity with a stub child and a recomputed id
  keywords: telemetry,opentelemetry,traceparent,baggage,trace-context,propagation,ci,github-actions,gitlab,buildkite,jenkins,rerun,workflow-dispatch,closing-job,sampling,continuity,telemetry-correlate
  grim.requires.skills.telemetry-quality-reference: "./telemetry-quality-reference:0"
---

# telemetry-correlate

Contents: [Stop condition](#stop-condition) · [Before you start](#before-you-start) ·
[1 Map the hops](#1-map-the-hops) · [2 Resolve the parent](#2-resolve-each-tools-parent) ·
[3 CI identity](#3-ci-identity) · [4 Dispatch hops](#4-dispatch-and-trigger-hops) ·
[5 Trust](#5-trust) · [6 Sampling](#6-sampling) · [7 Prove it](#7-prove-it) ·
[8 Report](#8-report) · [Shipped files](#shipped-files) · [Ask the owner](#ask-the-owner) ·
[What agents get wrong here](#what-agents-get-wrong-here) · [Dates and versions](#dates-and-versions) ·
[Siblings](#siblings)

The `telemetry-quality` rule loads when an agent edits telemetry code or CI files. This skill is
the explicit trigger: link the processes and CI jobs of a run into traces that join, and show
that they joined. It cites rows (`TEL-CORR`, `TEL-CI`, `TEL-PIPE`) and never restates them. The
rows and their checks live in the `telemetry-quality-reference` skill.

## Stop condition

Stop for the owner on fork-pull-request and untrusted-parent trust, on any hop that would need a
secret to cross, and on the choice of root emitter (step 3). Done when every hop of the map has
one status from [step 8](#8-report) and the continuity check of [step 7](#7-prove-it) passes for
every tool that spawns a child. A check that did not execute goes under `did not run:` with the
reason. Never report a derivation as proven because the script ran: report what it was compared
with.

## Before you start

- `QUALITY` is the `telemetry-quality-reference` skill directory. Use
  `.claude/skills/telemetry-quality-reference`, or find it:
  `find . -path '*telemetry-quality-reference' -type d -not -path '*/node_modules/*'`. Under a global
  install it is `$CLAUDE_CONFIG_DIR/skills/telemetry-quality-reference`. `HERE` is this skill's
  directory. Tools: `python3` 3.11 or newer (standard library only) and `bash`.
- Read `QUALITY/correlation.md` (boundary decision table, parent ladder) and
  `QUALITY/ci-identity.md` (provider table, TEL-CI rows). Read `QUALITY/pipeline.md` only when a
  Collector or the closing job is in play, and the language file of each tool that spawns.
- The language file owns the extract and per-child inject snippet. This skill never writes one
  from memory: there is no SDK auto-pickup (TEL-CORR-01).

## 1. Map the hops

Input: the repository, its CI files and the tools that run in them. Output: one line per hop,
with the matching row of the decision table in `QUALITY/correlation.md`.

List every boundary a trace could cross: parent and child process, step to step, job to job,
matrix legs, reusable workflows, reruns, `workflow_dispatch` and `repository_dispatch` and
`workflow_run` hops, containers, `sudo`, `env -i`, ssh, services started from CI, and the usage
telemetry module (which crosses nothing, TEL-CORR-11). Find the CI sites:

```sh
git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflows/*.yml' ':(glob).github/actions/*/action.yml' '.gitlab-ci.yml' 'Jenkinsfile*' ':(glob).buildkite/*' ':(glob).circleci/*' 'azure-pipelines*.yml' | xargs -0 -r grep -H -n -E -e 'docker run' -e 'sudo ' -e 'ssh ' -e 'workflow run' -e 'repository_dispatch' -e 'workflow_run' --
```

Done: no spawn, container or dispatch site in the repository is missing from the map.

## 2. Resolve each tool's parent

Input: the map. Output: per tool, the ladder outcome and the language snippet in use.

Apply the five-step ladder of TEL-CORR-02: ignore switch, then a valid inherited `TRACEPARENT`,
then a valid provider-named context (`CI_TRACEPARENT` on GitLab, as of 2026-12), then CI derivation
(TEL-CI-02, TEL-CI-13), then a random root. A derived id never overrides a valid carrier.

- Extract once at startup, treat the value as untrusted (TEL-CORR-01); give the tool a documented
  ignore switch (TEL-CORR-09).
- Pass context to a child only through a per-child copy of the environment, with a fresh span
  context. Never write the carrier into the process's own environment (TEL-CORR-03). Keys are
  upper case (TEL-CORR-04). A wrapper never scrubs `TRACEPARENT`, `TRACESTATE`, `BAGGAGE` or
  `OTEL_RESOURCE_ATTRIBUTES` and never forwards its own `OTEL_SERVICE_NAME` (TEL-CORR-05).
- A long-running service links to its startup context and never parents to it (TEL-CORR-08).
- Pin the env-carrier package exactly, or write the carrier by hand in Rust (TEL-CORR-13).

Done: each tool has an extract site and an inject site, or a reason it has neither.

## 3. CI identity

Input: the provider of each CI file. Output: the derive or adopt step in each traced job.

Take the provider row from `QUALITY/ci-identity.md`, then:

- **GitHub: derive.** Install `HERE/templates/ci-trace-context.sh` as the first step of each
  traced job and pass `CI_JOB_CHECK_RUN_ID: ${{ job.check_run_id }}` (TEL-CI-02, 06, 11). It writes
  `TRACEPARENT`, `OTEL_RESOURCE_ATTRIBUTES` and `OTEL_TRACES_SAMPLER` to `$GITHUB_ENV`; the values
  are visible from the next step on, never in the writing step. Every job re-derives from the run
  id and attempt and never reads a minted id from job `outputs:` (TEL-CI-04).
- **GitLab: adopt.** Source `HERE/templates/gitlab-trace-context.sh` in each traced job. It copies
  `CI_TRACEPARENT` and `CI_TRACESTATE` unchanged (TEL-CI-05, as of 2026-12). Never re-derive or pad that id.
- **Buildkite and Jenkins: adopt.** The agent (v3.100 or later, tracing on) and the Jenkins plugin
  inject `TRACEPARENT` already. Add only the run attributes of TEL-CI-06.
- **CircleCI and Azure: derive from a seed** (TEL-CI-13). Print ids with
  `python3 -I HERE/checks/derive_ids.py circleci WORKFLOW_ID` or `azure COLLECTION_URI BUILD_ID`;
  the formula is a project choice, not an interop formula.
- Every CI process carries run id, task name, task run id and, where the provider has one, the
  attempt (TEL-CI-06). Key scratch files, caches and idempotency keys by attempt (TEL-CI-10).
- Run and attempt ids never become metric dimensions (TEL-CI-09).

Choose exactly one source for the spans that carry derived GitHub ids (TEL-CI-12):
the githubreceiver, or `HERE/templates/otel-close-run.yml` when no receiver exists (TEL-PIPE-18).
With the receiver, add the Collector transform of TEL-PIPE-16 and its webhook secret
(TEL-PIPE-15). Never both. In-step tools use a derived id only as a parent reference and never
export a span carrying it.

Done: each traced job has its step, one root source is named, and the owner has picked it.

## 4. Dispatch and trigger hops

A dispatch or trigger hop passes the dispatcher's `TRACEPARENT` as one input, payload field or
trigger variable named `parent_traceparent`. The child derives or adopts its own trace and puts a
**link** to that value on the first span it emits. It never exports the value as `TRACEPARENT`
(TEL-CI-07). For `workflow_run`, build the target from `github.event.workflow_run.id` and
`github.event.workflow_run.run_attempt`. GitLab parent-child pipelines share one trace: adopt, no
link. A rerun starts a new trace whose root links to the previous attempt's trace id, with no span
id on the link (TEL-CI-01). After "re-run failed jobs", a job that did not run again has no
attempt-N span; that is normal (TEL-CI-14).

Done: every dispatch site in the map passes `parent_traceparent`, and no hop parents across it.

## 5. Trust

- Exporter headers never cross a hop: not into a child in another trust domain, `$GITHUB_ENV`, a
  dotenv, meta-data, an Azure output variable, `docker run -e`, or a log (TEL-CORR-06).
- Baggage uses a fixed key allow-list and stays under 1 KiB (TEL-CORR-07).
- Crossing containers, ssh, `sudo` and `env -i` is explicit, and each crossing is tested
  (TEL-CORR-10).
- Usage telemetry never carries a trace id, a span id or a carrier (TEL-CORR-11).
- Fork pull requests and an untrusted inbound parent: ask the owner. Default: ignore the inbound
  value and start a new root.

## 6. Sampling

`parentbased_always_on` in every CI process, and one downsample at a Collector keyed by trace id
(TEL-CI-08). Never mix `TraceIdRatioBased` with a composite sampler across the processes of one
run. A derived id is a hash prefix with the random flag `-03` (TEL-CI-03); an adopted id keeps its
own flags.

## 7. Prove it

Run each, from the repository root. A tool that cannot run here goes under `did not run:`.

```sh
python3 -I "$HERE"/checks/derive_ids.py --self-test
python3 -I "$HERE"/checks/derive_ids.py --check-script .github/scripts/ci-trace-context.sh
python3 -I "$QUALITY"/checks/carrier_continuity.py --emits-span -- TOOL ARGS
```

1. `--self-test` checks the formulas against the receiver's own test ids (see
   [Shipped files](#shipped-files)). It proves the checker, not your workflow.
2. `--check-script` runs the installed step with three environments and compares its
   `$GITHUB_ENV` output with expected values: job span parent, root span parent, and a non-numeric
   GitHub run id that must write nothing. It also fails on any exporter header in the output. Run it on
   the copy in the repository, not on the template.
3. `carrier_continuity.py` runs once per tool that spawns children. Pass the tool's ignore switch
   with `--ignore-env` or `--ignore-arg` (TEL-CORR-09, 12).
4. One real run read back from the backend: one trace per attempt, one root per trace, a link from
   attempt N to attempt N-1, and the in-step spans under the job span. A recompute on the runner
   settles a doubt about the id:

```sh
test "$(printf %s "${TRACEPARENT}" | cut -c4-35)" = "$(printf %s "${GITHUB_RUN_ID}${GITHUB_RUN_ATTEMPT}t" | sha256sum | cut -c1-32)"
```

Done: items 2 and 3 pass, and item 4 ran or is named under `did not run:`.

## 8. Report

One line per hop, with exactly one status: **linked** (parent), **adopted** (CI context taken
unchanged), **linked by span link** (dispatch, service, rerun), **deliberate new root** (with the
reason and the row), or **not crossed** (with the reason). End with `ran:` and `did not run:`
lines and the owner decisions taken.

## Shipped files

| File | What it is |
|---|---|
| [templates/ci-trace-context.sh](templates/ci-trace-context.sh) | GitHub first-step: derive trace id, parent span, run attributes, sampler; writes `$GITHUB_ENV`; exits 0 on bad input |
| [templates/gitlab-trace-context.sh](templates/gitlab-trace-context.sh) | GitLab (as of 2026-12): adopt `CI_TRACEPARENT` and `CI_TRACESTATE`, add run and job-attempt attributes; source it |
| [templates/otel-close-run.yml](templates/otel-close-run.yml) | Closing job `otel-close-run`: one root span per attempt, attempt link, never fails the workflow |
| [checks/derive_ids.py](checks/derive_ids.py) | Derives GitHub, CircleCI and Azure ids; `--self-test`; `--check-script FILE` |
| [checks/fixtures/derive_ids/vectors.json](checks/fixtures/derive_ids/vectors.json) | Expected ids from the githubreceiver's golden files, plus the project vectors and script cases |

Set `DOMAIN` at the top of each shell template once, to your reverse domain; it names
`<domain>.ci.run.attempt` and `<domain>.ci.job.attempt`. The closing job writes the attempt as an
integer, `OTEL_RESOURCE_ATTRIBUTES` can only carry strings: a tool that needs the typed attribute
sets it in code. The shell templates use `sha256sum`, or `shasum -a 256` on macOS; the closing job
uses GNU `date -d` and runs on a Linux runner. Windows and macOS runs are not measured.

## Ask the owner

Do not decide these. State the safe default.

- Which root source: the githubreceiver or the closing job (TEL-CI-12). No default: ask.
- Trust of an inbound `TRACEPARENT` from a fork pull request or an unknown caller. Default: ignore.
- A hop that needs a secret to cross. Default: do not cross, start a new root, say so.
- Whether a cancelled run maps to span status ERROR in the closing job. Default: ERROR.
- One backend tenant per GitHub instance: the formula has no separator, so two instances can
  collide (TEL-CI-02).

## What agents get wrong here

1. **Assumed pickup**: expecting the SDK to read `TRACEPARENT`, expecting `docker run`, `sudo` or
   ssh to pass it, reading `$GITHUB_ENV` in the step that wrote it, expecting GitLab to set
   `TRACEPARENT` (TEL-CORR-01, 10, TEL-CI-05, 11).
2. **Carrying a minted id through job `outputs:`**, which re-run-failed-jobs then reuses
   (TEL-CI-04).
3. **Deriving where a CI context exists**: re-padding `CI_PIPELINE_ID`, or computing a GitLab id
   by the GitHub formula (TEL-CI-05, TEL-CI-02).
4. **Two root emitters**, or an in-step tool exporting the derived job span (TEL-CI-12).
5. **Parenting a dispatched run to its dispatcher**, or exporting `parent_traceparent` as
   `TRACEPARENT` (TEL-CI-07).
6. **A pasted formula**: hashing the job name, the GitHub check-run id for the trace, or inserting a
   separator. Run `derive_ids.py` and compare (TEL-CI-02).
7. **Headers in the carrier path**: `OTEL_EXPORTER_OTLP_HEADERS` in `$GITHUB_ENV`, dotenv or
   `docker run -e` (TEL-CORR-06).
8. **Run id as a metric label** or as the per-process id (TEL-CI-09, TEL-CORR-11).
9. **A green step with no read-back**: the script ran, but no trace was compared (step 7).

## Dates and versions

Read 2026-12-04. Re-check a row on the event named.

| Fact | Value | Source and date | Re-check when |
|---|---|---|---|
| githubreceiver id formula | trace `sha256("<run><attempt>t")[0:32]`, root `sha256("<run><attempt>s")[16:32]`, job `sha256("<check_run_id>-j")[16:32]` | contrib v0.166.0 `trace_event_handling.go` and golden files, fetched 2026-12-04 | the receiver version in use moves: re-fetch the golden files and update `vectors.json` |
| `UseCheckRunID` gate | on by default, beta since v0.151.0 | receiver README and `metadata.yaml` at v0.166.0 | the gate changes stage |
| GitLab `CI_TRACEPARENT` | set when the pipeline trace export is on (job span id once the `ci_traceparent_export_span_id` flag is on, fully enabled on gitlab.com 2026-10-19) | GitLab work item 631980 | each GitLab minor release |
| `CI_JOB_RETRY_COUNT` | variable from GitLab 19.3, 0 on the first run | GitLab docs, 2026-12-04 | each GitLab minor release |
| Buildkite and Jenkins context | agent v3.100 or later with tracing on; Jenkins plugin, sh, bat and powershell steps only | provider docs, 2026-12-04 | each agent or plugin release |

## Siblings

- `telemetry-quality` (rule) and `telemetry-quality-reference` own the rows, the language
  snippets and `carrier_continuity.py`.
- `telemetry-instrument` adds telemetry to a tool that emits none. `telemetry-analyze` queries
  the result. `telemetry-review` grades a change against the whole rule.
