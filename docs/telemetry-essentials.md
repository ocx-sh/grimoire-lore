# telemetry-essentials

The telemetry set in one install: the `telemetry-quality` and
`telemetry-dashboards` rules, and the `telemetry-instrument`,
`telemetry-correlate`, `telemetry-analyze` and `telemetry-review` skills.

```sh
grim add ghcr.io/ocx-sh/lore/telemetry-essentials
```

| Member | Kind | Covers |
|---|---|---|
| `telemetry-quality` | rule | A gate and 21 non-negotiables across twenty-six depth files: consent and opt-out, payload privacy, crash reporting, exit and flush behaviour, `OTEL_*` configuration, trace context across processes and CI runs, attribute and metric naming, Collector configs, build tools, and eleven languages. Loads on telemetry paths, CI files and two build-tool files |
| `telemetry-dashboards` | rule | A gate and ten non-negotiables for dashboards as code, Prometheus alert rules, Sloth SLOs and queries over exported files. Loads on dashboard JSON, rule files, SLO specs and query files |
| `telemetry-instrument` | skill | Adds telemetry to a tool in nine steps, with a stop for the owner's consent, destination and data decisions before any code |
| `telemetry-correlate` | skill | Carries run identity across processes, CI jobs, reruns and dispatch hops, and proves continuity with a stub child |
| `telemetry-analyze` | skill | Turns exported telemetry into a metric set, queries, dashboards and alerts, with every number reported with its provenance |
| `telemetry-review` | skill | The explicit trigger: grades a diff, a payload or a Collector config and lists what no tool decides |

`telemetry-quality-reference` and `telemetry-dashboards-reference` are not
members. They carry the depth files, checks scripts, templates, generator and
recipes, and the rules and skills require them, so grim installs them with them.

## Why two rules and four skills

The two rules bind on different files. `telemetry-quality` loads on
instrumentation and CI files, `telemetry-dashboards` on dashboards, rule files
and queries. One rule would load both halves on every match and pay twice.

Most instrumentation code has no name a glob can rely on, so
`telemetry-instrument` and `telemetry-correlate` are skills that load on the
task. `telemetry-analyze` does the same for analysis. `telemetry-review` exists
because a rule only loads on an edit, and grading a branch nobody is touching
needs a trigger someone can name.

The skills define no rows. They cite the rule IDs and never restate them.

## Relation to the language sets

Each language set owns logging and stream discipline: which stream carries the
answer, what a catch keeps, what a library configures. Exporting telemetry is
this set. The Rust, Python, TypeScript, Go and C# observability files carry a
one-line pointer here. The Rust, C# and Go rows that touched OpenTelemetry
keep only their crate or package gate and name the rows here for the mechanics.

## What is not in it

Web, docs-site and campaign analytics belong to `marketing-measurement` and
`docs-instrument`, which decide whether an analytics script may exist at all.
This set takes over at consent and opt-out for CLI and tool telemetry.
Windows, macOS and PowerShell 5.1 behaviour was not measured.

The bundle names its members without a tag. It says these six belong together.
Your `grimoire.lock` is what freezes them.

## Siblings

- **`ux-essentials`**: the CLI and interface set. A CLI's help and first run are
  there, and its telemetry notice is here.
- **`product-essentials`**: the marketing rule and the channel skills for a
  repository with a public pitch.
