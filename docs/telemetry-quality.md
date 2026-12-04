# telemetry-quality

Standards for writing and reviewing telemetry: the gate, twenty
merge-blocking non-negotiables, and twenty-six depth files routed to by task.

```sh
grim add ghcr.io/ocx-sh/lore/telemetry-quality
```

The index is short and always present when it loads. A depth file is read
only when the work calls for it. The depth files, checks scripts and templates
ship in the `telemetry-quality-reference` skill, which the rule requires and
grim installs with it.

## What loads where, and what it costs

Instrumentation code has no file extension of its own, so the rule loads by
file name. These globs bind it:

- A path containing `telemetry`, `otlp`, or `otel` at the start of a name
  (`otel*`, `*_otel*`, `*-otel*`, `Otel*`, with their `/**` forms), and
  `TELEMETRY.md`.
- `analytics` directories and `analytics.*` files, and `*tracing*` names: CLI
  usage telemetry and tracing code that names itself that way (Homebrew,
  Angular CLI, Buildkite agent, Pulumi). Lower-case only: a capital `Tracing`
  matched benchmark data in swift-distributed-tracing.
- `instrumentation.ts` and `instrumentation.js`, Weaver's
  `registry_manifest.yaml`, and Collector configs named `*collector*.yaml`.
- CI files: GitHub and GitLab workflows, composite actions, Buildkite, Jenkins,
  Azure Pipelines and CircleCI.
- `.bazelrc` and `.mvn/extensions.xml`, the two build-tool files a trace
  converter reads.

The `otel` globs are left-bounded on purpose. A substring `*otel*` matches
`hotel`, `motel` and `notelist`. Measured 2026-12-04 over three repositories
that carry `otel` in paths, the left-bounded forms kept all 35 of 35 substring
hits. The false-positive rate on a travel or booking codebase is argued from the
words and not measured.

Measured 2026-12-04 on two codebases that emit telemetry, files that import an
SDK or read `OTEL_*`, `TRACEPARENT` or `DO_NOT_TRACK` were 31 and 18. A path
glob caught 22 and 12 of them, 69 percent overall. Every exporter module
matched. The misses were tests and tables of environment variables.

The cost is stated in the rule:

- Instrumentation kept in `main.rs` or `app.py` gets no rule on that edit. The
  Rust, Python, TypeScript, Go and C# observability files carry a one-line
  pointer to this set, and the four workflow skills load the depth on task.
- A CI workflow edit loads the index even when the workflow emits nothing. The
  set is meant for repositories that emit telemetry, and identity, header leaks
  and the closing job all bind in CI files.

## The pinned layout convention

Keep instrumentation, the attribute constants module and the gate under a path
containing `telemetry`, `otel` or `otlp`. The rule loads by that name. An
adopter whose layout differs overrides this once, in its own layout note. The
language pointers and the workflow skills still apply.

## The gate

Six steps, run after a change to instrumentation, an exporter, a Collector
config or a CI file that carries trace context:

1. A lint over names, signals, cardinality, units and clocks.
2. An exit budget: with the endpoint dead, same exit code and stdout, bounded
   wall time.
3. An opt-out matrix: every off source opens no connection and writes no id.
4. A canary payload: planted secrets appear in no exported byte.
5. A carrier continuity test for a tool that spawns children.
6. A count check for a bulk exporter.

Steps 2 to 6 apply by use case. The report lists each step under `ran:` or
`did not run:` with the reason. A green gate proves six contracts on the
commands run and nothing about a field nobody planted a canary in.

## What is in it

Rows with an ID, a rationale, a runnable verification and a severity, about half
of them MUST. They cover correlation, CI identity, consent, privacy, crash and
governance, runtime, configuration, vocabulary, signals, time, the Collector
pipeline, build tools, services, libraries, desktop apps and agents, and eleven
languages. A 79-row facts file holds backend and CI-surface facts with refresh
intervals.

## What it does not cover

Dashboards, alert rules and queries are `telemetry-dashboards`. Web, docs-site
and campaign analytics are `marketing-measurement` and `docs-instrument`.
Windows, macOS and PowerShell 5.1 behaviour is recorded as not measured.

## Siblings

`telemetry-instrument`, `telemetry-correlate`, `telemetry-analyze` and `telemetry-review` cite these
row IDs and never restate them. Bundled as `telemetry-essentials`.
