# telemetry-dashboards

Standards for dashboards, alert rules, SLOs and queries over exported telemetry:
the gate, ten merge-blocking non-negotiables, and three depth files routed to by
task.

```sh
grim add ghcr.io/ocx-sh/lore/telemetry-dashboards
```

Loads on dashboard JSON, Prometheus rule files, Sloth specs, pint config,
`.promql`, `.logql` and `.traceql` files, dashboard generator scripts, and SQL
under a `telemetry*/queries/` path. The depth files, the generator, the shipped
rules and the recipes ship in the `telemetry-dashboards-reference` skill, which
the rule requires.

## Why a second rule

`telemetry-quality` binds on instrumentation code and CI files. This rule binds
on the files an analyst edits. A separate glob means an instrumentation edit
does not also load the dashboard rows, and a dashboard edit does not load the
consent and privacy rows. The SQL glob is bound to `telemetry*/queries/` on
purpose: a bare `queries/` directory is also where sqlc, Rails and dbt keep
unrelated SQL.

## It starts from what generated analysis code does by default

A quantile averaged across routes. A ratio panel in `short`. A burn alert with
`for: 5m`, which resets on every dip. `time() - gauge` on a pushed metric,
which reads a stale series as a fresh one. `read_json_auto` over Collector
files. A dashboard Grafana accepted that no panel ever rendered.

## The gate

Seven steps: the dashboard lint, the alert lint, `promtool check rules`, pint
with the policy and once on a seeded fixture that must fail, `promtool test
rules`, the recipes against their golden output, and a live import into a
throwaway Grafana. `promtool`, pint and Sloth were in no package index that
could pin them as of 2026-12-04, so steps 3 to 5 usually report `did not run:`
with that reason. A missing tool is never a pass.

## What is in it

Ten non-negotiables in the index and 24 rows across the depth files, 16 of them
MUST. They cover the delivery route and the spec-and-render generator, units
and descriptions, quantile shape, burn-rate alerts, staleness, severities,
rule tests, the storage ladder, reading Collector JSON, deduplication, reruns,
and goldens. What to measure is `telemetry-quality`'s `metrics.md` and
`metric-sets.md`, which this rule also requires.

## What it does not cover

Instrumentation, consent, the Collector pipeline and trace context are
`telemetry-quality`. Web and campaign analytics are `marketing-measurement`.

## Siblings

`telemetry-analyze` is the guided procedure and `telemetry-review` the review,
and both cite these row IDs. Bundled as `telemetry-essentials`.
