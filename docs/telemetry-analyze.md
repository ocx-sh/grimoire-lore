# telemetry-analyze

Procedure for turning exported telemetry into answers: which metrics to track,
queries over Collector files, and dashboards, alerts and SLOs as code.

```sh
grim add ghcr.io/ocx-sh/lore/telemetry-analyze
```

Reach for it when you ask which telemetry metrics to track, for a dashboard or
alert on CLI usage, CI health, build cache hit rate, batch job freshness or agent
token spend, or to query OTLP or JSONL telemetry files. Also use it to compute a
p95, a flake rate or a rerun rate, or to set up burn-rate alerts or an SLO.

## The rule loads on an edit, so a question needs a trigger

`telemetry-dashboards` loads when an agent edits a dashboard, a rule file or a
query. Deciding what to measure, or answering a question from files nobody is
editing, needs a trigger someone can name. This skill is that trigger.

## Seven steps

It writes the questions first, then picks the metric set for the use case,
chooses the storage rung, writes the queries, builds the dashboards, writes the
alerts and SLOs, and reports. Every number in the report carries its provenance:
the query, the engine version and the data it ran on. The recipes, the generator
and the lints come from the two reference skills.

## It stops for the owner

Alert thresholds, burn-rate windows and SLO targets for production are never
invented. Retention and who may query the data are asked, and so is which
questions get a dashboard and which stay an ad-hoc recipe.

## What it owns

No rows. It cites the `TEL-DASH`, `TEL-QRY` and `TEL-MET` rows and never
restates them. A check that did not run is listed under `did not run:` with its
reason. `promtool`, pint and Sloth were in no package index that could pin them
as of 2026-12-04.

## What it does not cover

Emitting telemetry is `telemetry-instrument`. Reviewing an existing dashboard is
`telemetry-review`. Web, docs-site and campaign analytics are
`marketing-measurement` and `docs-instrument`.

## Siblings

`telemetry-quality-reference` and `telemetry-dashboards-reference` install with
it. Bundled as `telemetry-essentials`.
