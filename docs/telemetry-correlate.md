# telemetry-correlate

Procedure for carrying trace and run identity across processes, CI steps, jobs,
reruns, dispatch hops, containers and machines.

```sh
grim add ghcr.io/ocx-sh/lore/telemetry-correlate
```

Reach for it when you ask to link CI steps or jobs into one trace, propagate
`TRACEPARENT` to a subprocess, container or child tool, make reruns or
`workflow_dispatch` hops show up as linked traces, or tag telemetry with the CI
run id or attempt. Also use it when a child process starts a new trace and you
want to know why.

## It maps before it changes anything

It lists every process and CI hop of a run and resolves each tool's parent with
the five-step ladder: the ignore switch, a valid inherited `TRACEPARENT`, a valid
provider-named context, the CI derivation, a random root. For GitHub Actions it
installs a step that derives trace ids from the run, attempt and job ids and
re-derives them in every job. For GitLab, Buildkite and Jenkins it adopts the
context the provider injects.

## It proves continuity

A stub child on `PATH` writes its environment to a file. The check asserts that
the child receives the same trace id and its own parent span id, that baggage
survives, and that exporter headers never arrive. A derived id is compared with
one recomputed from the formula, never reported as proven because the script ran.

## It stops for the owner

Which root source to use, the githubreceiver or the closing job, has no default.
Trust of an inbound `TRACEPARENT` from a fork pull request defaults to ignore. A
hop that needs a secret to cross defaults to a new root, and the report says so.

## What it ships

A GitHub derivation step, a GitLab context step, a closing-job workflow, a
script that derives and checks ids, and test vectors. It owns no rows. The rows
are `TEL-CORR` and `TEL-CI` in `telemetry-quality-reference`.

## What it does not cover

Adding telemetry to a tool that emits none is `telemetry-instrument`. Querying
the result is `telemetry-analyze`. Grading a change is `telemetry-review`.

## Siblings

`telemetry-quality-reference` installs with it. Bundled as
`telemetry-essentials`.
