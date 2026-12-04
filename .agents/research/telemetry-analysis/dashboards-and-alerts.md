---
title: "Dashboards and alerts for the telemetry set: formats, panel specs, alert rules, SLO tooling, built, loaded and linted"
topic: telemetry-analysis / dashboards-and-alerts
agent: deep-dive researcher (telemetry program, wave 1)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 36
scope: >
  Covers which dashboard artefact the set ships and how it is authored, imported, linted and kept;
  panel specs for five use cases (CLI fleet, CI pipeline, build, service RED, AI agent); an alert rule set for CI, batch, CLI, build, agent and one service SLO;
  and the SLO-as-code tool choice. All of it was built, loaded into a running backend and linted on 2026-12-04 (scratch: `scratch/dashboards-and-alerts/`).
  Not covered: Grafana-managed alert rules and notification routing, log and trace dashboards, Git Sync against a real GitHub repo, Perses DaC with a real Go/CUE toolchain, per-language instrumentation (other dives).
---

# Dashboards and alerts for the telemetry set

## Table of contents

1. [Summary](#summary)
2. [Findings](#findings)
   1. [What ran: the experiment rig](#1-what-ran-the-experiment-rig)
   2. [Which dashboard format imports and still travels](#2-which-dashboard-format-imports-and-still-travels)
   3. [Dashboard-as-code routes compared, and the recommendation](#3-dashboard-as-code-routes-compared-and-the-recommendation)
   4. [Design rules, and which are machine-checkable](#4-design-rules-and-which-are-machine-checkable)
   5. [Panel specs per use case](#5-panel-specs-per-use-case)
   6. [Alert rules for low-traffic CI, batch, CLI, build, agent](#6-alert-rules-for-low-traffic-ci-batch-cli-build-agent)
   7. [Linting alert and recording rules: promtool, pint, and the gap between them](#7-linting-alert-and-recording-rules-promtool-pint-and-the-gap-between-them)
   8. [SLO as code: Sloth, Pyrra, OpenSLO](#8-slo-as-code-sloth-pyrra-openslo)
   9. [Tool choice: Grafana, Perses, static DuckDB report](#9-tool-choice-grafana-perses-static-duckdb-report)
   10. [Semantic-convention status the panels depend on](#10-semantic-convention-status-the-panels-depend-on)
3. [Normative guidance candidates](#normative-guidance-candidates)
4. [AI-agent angle](#ai-agent-angle)
5. [Contested / evolving](#contested--evolving)
6. [Not verified](#not-verified)
7. [Sources](#sources)

## Summary

- Ship dashboards as **Classic JSON** (`schemaVersion` 41) generated from a data spec, with the data source as a variable. It is the only format all three Grafana ingresses took in the 13.3 test: UI Import (`/api/dashboards/import`), file provisioning, and the resource APIs. The same Import endpoint refuses a v2 resource with `dashboard appears to be in v2 format`.
- Grafana 13.3.1 serves `dashboard.grafana.app` versions `v2`, `v2beta1`, `v2alpha1`, `v1`, `v1beta1`, `v0alpha1`. `v2` is the current schema; `v2beta1` is only an API-path label, and a body whose `apiVersion` differs from the path is rejected (HTTP 400).
- The Grafana v2 API accepts a dashboard with a dangling element reference, an unknown plugin, an unknown unit and an unknown field (all HTTP 201). Add an offline lint; a 201 proves nothing about panel validity. Perses rejects the equivalent mistakes server-side with HTTP 400.
- Verify a loaded dashboard by running every panel and variable query through `POST /api/ds/query`. Result: 37 panels and 12 variables, 49 of 49 returned data through each of Classic, v1 and v2 imports, and 32 of 32 through file provisioning on a second Grafana.
- Author with a data spec rendered by a generator (verified: `specs.py` 97 lines plus `emit.py` 74 lines render Classic, v1 and v2; `emit_perses.py` renders Perses). Use the Foundation SDK only if the team already codes in Go, TypeScript or Python: `pip install grafana-foundation-sdk` resolves to **Grafana 10.1.0 bindings** because of epoch versions; pin `==0.0.22`.
- Grafonnet is officially unsupported and Grizzly is removed (Grafana as-code page, fetched 2026-12-04). Do not ship Jsonnet.
- Every panel carries one question (its `description`), a unit, a threshold only where a decision hangs on it, and aggregates histograms by `le` before `histogram_quantile`. `dashboard_lint.py` checks seven such rows offline; it gave 0 findings on the five shipped dashboards and 8 findings for six seeded defects.
- Never average a quantile; aggregate buckets (`sum by (le, ...)`) then take the quantile. Prometheus calls the average of quantiles "statistically nonsensical".
- A burn-rate alert has two windows joined by `and` and no `for:`. The SRE Workbook says `for:` neither scales with severity nor survives a metric returning briefly within SLO.
- Low-traffic CI and batch need three things the Workbook recipe does not give: a minimum-volume guard (`increase(...[6h]) >= 20`), a staleness alert on last success, and `last_over_time(...[7d])` on pushed gauges. Promtool unit tests proved all three: 2 of 3 failed runs stays silent, 100 percent failure over 5 h fires, a gauge silent for 30 h still fires.
- A pushed gauge disappears after Prometheus's 5 min staleness lookback; `time() - gauge` then returns nothing and the alert never fires. Use `last_over_time(job_last_success_timestamp_seconds[7d])`.
- `promtool check rules --lint=all --lint-fatal` passes an alert with `for: 5m` and no labels or annotations, plus a badly named record. It checks syntax and duplicates only. Add `pint` for policy: it caught missing annotations and labels, `for` above a maximum, and a mistyped metric name (online mode).
- Pint gotchas measured: `max = "0s"` in a `for` block is treated as unset (use `"1s"`); `match { name = ".*Burn.*" }` takes a bare regex, not `/.../`; `rate()` of a gauge was not flagged.
- Sloth v0.16.0 turns one YAML spec into 34 rules (SLI recordings over 5m to 30d, metadata, page and ticket burn alerts, no `for:`). It does not generate a dashboard from the spec: its README links a generic community dashboard (id 14348). Neither Pyrra nor OpenSLO closed that gap in what was fetched.
- A static DuckDB report needs one pip package and no server (20,900 rows, 4 queries, 2.3 KB of HTML); it cannot alert. Choose it for teams with no backend, Perses for Prometheus-only shops that want server-side validation, Grafana for everything else.
- The GenAI metric names changed between the page most agents remember and 2026-11: token usage is now `gen_ai.client.inference.usage.input_tokens` and siblings (counters), the spec moved to `semantic-conventions-genai` v0.1.0 (2026-11-21), stability Development. The AI-agent dashboard is therefore the most likely to need a rename pass.

## Findings

### 1. What ran: the experiment rig

| Piece | Version (read 2026-12-04) | Role |
|---|---|---|
| `grafana/otel-lgtm` | v0.41.2 ([release](https://github.com/grafana/docker-otel-lgtm)); inside: Grafana 13.3.1, Prometheus 3.16.0, collector-contrib 0.165.0 | backend with synthetic data; the README says it is "intended for development, demo, and testing environments" ([repo](https://github.com/grafana/docker-otel-lgtm)) |
| `grafana/grafana:latest` | 13.3.2 | second instance for file provisioning |
| `prom/prometheus:v3.16.0` | 3.16.0 | `promtool` and a rules-evaluating Prometheus with the OTLP receiver |
| `ghcr.io/slok/sloth:v0.16.0` | v0.16.0, 2026-04-04 ([releases](https://github.com/slok/sloth/releases)) | SLO to rules |
| `ghcr.io/cloudflare/pint` | v0.90.0, 2026-11-11 | rule policy lint |
| `persesdev/perses` and `percli` | 0.55.1, 2026-11-02 ([release](https://api.github.com/repos/perses/perses/releases/latest)) | comparison backend and CLI |
| `grafana-foundation-sdk` (PyPI) | 0.0.22, 2026-10-29 | SDK route |
| DuckDB (Python) | 2.0.1 | static report |

Data: `scratch/dashboards-and-alerts/gen_otlp.py` posts cumulative OTLP/HTTP JSON every 15 s (30 to 55 min of backfill, then live) for five resources: a CLI, a CI runner, a build farm, an HTTP service, an agent. 111 to 113 series. Counters and histograms use the metric names of Findings 10; the Prometheus names after OTLP translation were read back from `/api/v1/label/__name__/values` (for example `cli_invocation_duration_seconds_bucket`, `cicd_pipeline_run_duration_seconds_count`, `build_cache_requests_total`). The generator and the query-recipes dive are independent; no dependency on its data.

Fleet baseline: no dashboard is committed anywhere in the fleet and the only benchmark page is `ocx/test/bench/dashboard/template.html` (`.agents/research/telemetry-audit/invocation-chains.md:182`).

Containers started: `tel-lgtm`, `tel-prom-rules`, `tel-prom-rules2`, `tel-perses`, `tel-grafana-prov`. All removed; `docker ps -a` lists no `tel-` container. Generator processes killed.

### 2. Which dashboard format imports and still travels

**Documented model.** The Grafana JSON-model page names three schemas: V2 Resource ("the current schema, supporting new features such as advanced layouts and conditional rendering"), V1 Resource (the Classic model wrapped as `apiVersion: dashboard.grafana.app/v1`, `kind: Dashboard`, Classic in `spec`), and Classic ("a non-Kubernetes resource that was the default before Grafana v12.2.0"). V1 was the default between 12.2.0 and 13.0.0. Observability as Code "works with both V1 and Classic, but it's fully compatible with version 2". Classic can be exported as Classic or V2. The only `v2beta1` mention is the Swagger query parameter `api=dashboard.grafana.app-v2beta1`; the page does not present it as an `apiVersion` value ([JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/), fetched 2026-12-04). Grafana 13.0 makes dynamic dashboards (the new structure) and Git Sync generally available, migrating existing dashboards when opened, and warns that "a migration bug in Grafana v13.0.0 might cause dashboards and folders to be lost or reverted" ([what's new 13.0](https://grafana.com/docs/grafana/latest/whatsnew/whats-new-in-v13-0/)).

**Measured on 13.3.1** (`scratch/dashboards-and-alerts/import_dash.py`, `verify.py`, `grafana-route-negatives.log`):

| Ingress | Classic body | v1 resource | v2 resource |
|---|---|---|---|
| `POST /api/dashboards/db` | 200 | not tried | 200 (accepted; stored) |
| `POST /api/dashboards/import` (UI Import) | 200 | not tried | **400** `dashboard appears to be in v2 format. Please use the /apis/dashboard.grafana.app/v2 API` |
| `POST /apis/dashboard.grafana.app/v1/namespaces/default/dashboards` | n/a | 201 | n/a |
| `POST /apis/dashboard.grafana.app/v2/...` | n/a | n/a | 201 |
| File provisioning on 13.3.2 (one file per format: Classic, v1, v2) | loaded | loaded | loaded; all 3 dashboards, 32/32 queries ok |

- A dashboard stored by one route reads back through every other version path (`GET .../v1`, `.../v2`, `.../v2beta1`, `.../v1beta1`, and `/api/dashboards/uid/...`) with HTTP 200: Grafana converts on read. Storage format is therefore not a lock-in on 13.x.
- `GET /apis/dashboard.grafana.app` lists `v2`, `v2beta1`, `v2alpha1`, `v0alpha1`, `v1`, `v1beta1` on 13.3.1. Settles the brief's `v2beta1` label question: it is a served path version, still alive in 13.3, and `v2` is the plain current one.
- POST with `apiVersion: .../v2beta1` to the `/v2/` path: 400 `the API version in the data ... does not match the expected API version`.
- Re-POSTing an existing name returns 409; the importer must `PUT` with `metadata.resourceVersion`.

**Validation gap** (all on the `v2` path, each deleted afterwards): dangling `ElementReference` 201; unknown `vizConfig.group` 201; unknown top-level `spec` field 201; unit `not-a-unit` 201; missing title 400. The server checks very little. Hence the offline lint of Finding 4.

**Decision.** Ship Classic JSON. It is accepted by every ingress above, including the UI Import path people use to try a dashboard, and any 13.x install reads it. Generate it; do not hand edit. Emit the v2 resource as a second render only for a team on 13+ that uses the resource APIs or Git Sync. Whether Git Sync stores and reads Classic files was not tested (UNVERIFIED; needs a GitHub repo).

### 3. Dashboard-as-code routes compared, and the recommendation

| Route | Needs | Verified here | Verdict |
|---|---|---|---|
| Data spec plus a thin generator (`specs.py` 97 lines, `emit.py` 74 lines, `emit_perses.py`) | `python3` | rendered Classic, v1, v2, Perses; all loaded and queried | **Recommended default**: the spec is the reviewable artefact, one edit changes every renderer |
| Grafana Foundation SDK (Go, TypeScript, Python, Java, PHP) | language toolchain; Grafana >= 12 best | Python 0.0.22: v2 builders built a 2-panel dashboard, POST 201, 2/2 queries ok (`sdk_demo.py`, `verify-sdk-v2.tsv`) | **Recommended when the team already codes in one of those languages.** README: "public preview", "still is under active development" ([repo](https://github.com/grafana/grafana-foundation-sdk)). The as-code page names it the replacement for grafonnet. Classic builders were not run (UNVERIFIED) |
| Grafonnet / Jsonnet | jsonnet | not run | Do not ship. "Grafonnet is not officially supported by Grafana. Instead, use the Foundation SDK" ([as-code](https://grafana.com/docs/grafana/latest/as-code/)) |
| Terraform provider, `gcx` (Grizzly "has been removed") | Terraform / `gcx` | not run | Delivery tools, not authoring tools; use after the JSON exists |
| Git Sync (GA in 13.0) | GitHub repo, Grafana 13 | not run | Delivery. Mind the 13.0.0 migration warning |
| Hand-written Classic JSON | none | n/a | Reject: diffs are unreviewable and `id`, `version`, `gridPos` churn |
| Perses DaC (CUE or Go SDK) | `percli` >= 0.54.0, `cue` >= 0.15.0 or `go` | `percli lint`, `percli` against REST; the DaC build was **not** run (no `go`, `cue` locally) | Choose with Perses; see Finding 9 |

**SDK pitfall measured.** `pip install grafana-foundation-sdk` installed `1769699998!10.1.0`, and `pip index versions` lists 421 epoch-prefixed builds per Grafana version (10.1.0 to 11.6.0) beside the `0.0.x` line. An unpinned install silently gets a Grafana 10 binding. Only `==0.0.22` had `dashboardv2` and `dashboardv2beta1` builders (`builders/dashboardv2.py`). In the v2 builder, `GridItem` takes `.name("p1")`, not `.element(...)`; the `prometheus.QueryV2` builder emitted no datasource reference, so the panel binds the default data source rather than `${ds}` (a defect for the "data source is a variable" rule; the generator path does set it).

**Recommendation (as of 2026-12).** A data spec in the repo, rendered to Classic JSON by a small generator or by the Foundation SDK pinned to an exact version, committed under `dashboards/`, imported with the HTTP API or file provisioning, verified by `verify.py`-style panel queries and linted by `dashboard_lint.py`. Reason: it is the only route measured end to end here, its output is accepted everywhere, and nothing in it depends on a "public preview" SDK surviving a rename.

### 4. Design rules, and which are machine-checkable

The Grafana best-practices page ([fetched](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/)) gives: each dashboard answers a question; keep to the question; normalise axes (CPU as a percentage of cores); turn stacking off in most cases; make the data source a variable; use template variables instead of one dashboard per service; add a Text panel and a description to each panel; store JSON in version control; alert on symptoms from RED dashboards. It gives no numeric limits. The set turns these into rows a tool can check:

| Row | Rule | Checked by |
|---|---|---|
| TEL-DASH-1 | every panel has a non-`none` unit | `dashboard_lint.py` |
| TEL-DASH-2 | every panel has a `description` that is a question | `dashboard_lint.py` (presence only; question form is a reading check) |
| TEL-DASH-3 | no hard-coded data source uid | `dashboard_lint.py` |
| TEL-DASH-4 | no `avg` of a quantile | `dashboard_lint.py` |
| TEL-DASH-5 | `histogram_quantile` over `sum by (le, ...)` | `dashboard_lint.py` |
| TEL-DASH-6 | `rate`, `irate` and `increase` use `$__rate_interval`, not a fixed window | `dashboard_lint.py` |
| TEL-DASH-7 | the dashboard defines a data-source variable | `dashboard_lint.py` |

Run on the five generated dashboards in all three formats: 0 findings. Run on `fixtures/neg-classic.json` (six seeded defects, one panel carrying two): 8 findings, exit 1 (`dashboard-lint-pos.log`, `dashboard-lint-neg.log`). The lint reads Classic, v1 and v2 JSON.

Percentile rule, from the primary source: averaging quantiles "yields statistically nonsensical values"; classic buckets aggregate only "if the bucket boundaries don't change"; native histograms aggregate cleanly; prefer native, else classic with chosen buckets ([Prometheus histograms](https://prometheus.io/docs/practices/histograms/)). The OTLP data in the rig arrived as classic buckets; the LGTM Prometheus has `scrape_native_histograms: true` set.

Small additions measured: wrap stat counters in `round(...)` (`increase()` extrapolates; the first run showed `1670.856` invocations); heatmaps need `format: heatmap` and `sum by (le) (increase(..._bucket[$__rate_interval]))`.

### 5. Panel specs per use case

Datasource is the Prometheus data source chosen by the `$ds` variable on every panel. All queries below were executed through Grafana's `/api/ds/query`, with `$var` replaced by `.*`, `$__rate_interval` by `1m`, `$__range` by `25m`, against the synthetic data; every one returned data. Per-panel counts and last values are in `scratch/dashboards-and-alerts/verify-v2.tsv` (also `-classic`, `-v1`, `-provisioned-classic`). Perses ran 43 of the same queries through its datasource proxy, 43 ok (`verify-perses.tsv`).

Metric basis per use case:

| Use case | Metrics (OTel name, unit) | Status of the name |
|---|---|---|
| CLI fleet | `cli.invocation.duration` (s histogram; `cli.command`, `cli.version`, `os.type`, `cli.outcome`) | project vocabulary, not semconv |
| CI pipeline | `cicd.pipeline.run.duration` (s), `cicd.pipeline.run.errors` ({error}), `cicd.pipeline.run.active` ({run}); `job.last_success_timestamp` (s) | cicd.*: Release Candidate ([semconv](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/)); the gauge is project vocabulary |
| Build | `build.duration` (s), `build.cache.requests` ({request}; `build.cache.result`) | project vocabulary |
| Service RED | `http.server.request.duration` (s; advised buckets 0.005 to 10), `http.server.active_requests` | Stable ([semconv](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)) |
| AI agent | `gen_ai.client.invoke_agent.duration` (s), `gen_ai.client.inference.usage.{input,output,cache_read.input}_tokens` ({token} counters), `gen_ai.execute_tool.duration` (s) | Development, `semantic-conventions-genai` v0.1.0 ([repo](https://github.com/open-telemetry/semantic-conventions-genai)) |

Thresholds are starting points for the synthetic fleet, not norms; the rule is that a threshold exists only where someone acts on it. CLI error ratio 5 percent / 10 percent, slow-run share (over 1 s) 10 percent / 25 percent, CI success ratio below 90 percent red and 95 percent green, build cache hit ratio below 50 percent red and 70 percent green, 5xx ratio 1 percent / 5 percent, agent error ratio 5 percent / 15 percent, last-success age 2 h yellow and 26 h red.


The five dashboards (37 panels, 12 query variables, one data-source variable each) follow. They are the shipped specification; the same text is `specs.py`.

#### CLI fleet usage (`tel-cli-usage`)

Variables: `$ds` (datasource), `$env` (`label_values(cli_invocation_duration_seconds_count, deployment_environment_name)`), `$command` (`label_values(cli_invocation_duration_seconds_count, cli_command)`), `$version` (`label_values(cli_invocation_duration_seconds_count, cli_version)`), `$os` (`label_values(cli_invocation_duration_seconds_count, os_type)`). Default range 30 m (synthetic data); production default 24 h.

| # | Title | Question | Query (PromQL, Prometheus datasource `$ds`) | Unit | Viz | Thresholds |
|---|---|---|---|---|---|---|
| 1 | Invocations in range | How many CLI runs happened in the selected range? | `round(sum(increase(cli_invocation_duration_seconds_count{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os"}[$__range])))` | `short` | stat | none |
| 2 | Error ratio in range | What share of runs ended with outcome=error? | `sum(increase(cli_invocation_duration_seconds_count{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os",cli_outcome="error"}[$__range])) / sum(increase(cli_invocation_duration_seconds_count{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os"}[$__range]))` | `percentunit` | stat | green / yellow >= 0.05 / red >= 0.1 |
| 3 | Slow-run share (>1 s) | What share of runs took longer than 1 s? | `1 - sum(increase(cli_invocation_duration_seconds_bucket{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os",le="1"}[$__range])) / sum(increase(cli_invocation_duration_seconds_count{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os"}[$__range]))` | `percentunit` | stat | green / yellow >= 0.1 / red >= 0.25 |
| 4 | Latest versions share | Which share of runs is on each CLI version (is the fleet upgrading)? | `sum by (cli_version) (increase(cli_invocation_duration_seconds_count{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os"}[$__range])) / scalar(sum(increase(cli_invocation_duration_seconds_count{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os"}[$__range])))` | `percentunit` | bargauge | none |
| 5 | OS mix | Which operating systems run the CLI? | `sum by (os_type) (increase(cli_invocation_duration_seconds_count{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os"}[$__range]))` | `short` | bargauge | none |
| 6 | Invocations per minute by command | Which commands are used and is use growing? | `sum by (cli_command) (rate(cli_invocation_duration_seconds_count{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os"}[$__rate_interval])) * 60` | `opm` | timeseries | none |
| 7 | Error ratio by command | Which command fails most often? | `sum by (cli_command) (rate(cli_invocation_duration_seconds_count{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os",cli_outcome="error"}[$__rate_interval])) / sum by (cli_command) (rate(cli_invocation_duration_seconds_count{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os"}[$__rate_interval]))` | `percentunit` | timeseries | green / yellow >= 0.05 / red >= 0.1 |
| 8 | Latency p95 by command | How slow is the slowest 5% of runs of each command? | `histogram_quantile(0.95, sum by (le, cli_command) (rate(cli_invocation_duration_seconds_bucket{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os"}[$__rate_interval])))` | `s` | timeseries | none |
| 9 | Latency distribution | Is latency one hump or two (cold start versus warm)? | `sum by (le) (increase(cli_invocation_duration_seconds_bucket{deployment_environment_name=~"$env",cli_command=~"$command",cli_version=~"$version",os_type=~"$os"}[$__rate_interval]))` | `s` | heatmap | none |

#### CI pipeline health (`tel-ci-pipeline`)

Variables: `$ds` (datasource), `$env` (`label_values(cicd_pipeline_run_duration_seconds_count, deployment_environment_name)`), `$pipeline` (`label_values(cicd_pipeline_run_duration_seconds_count, cicd_pipeline_name)`). Default range 30 m (synthetic data); production default 24 h.

| # | Title | Question | Query (PromQL, Prometheus datasource `$ds`) | Unit | Viz | Thresholds |
|---|---|---|---|---|---|---|
| 1 | Success ratio in range | What share of finished runs succeeded? | `sum(increase(cicd_pipeline_run_duration_seconds_count{deployment_environment_name=~"$env",cicd_pipeline_name=~"$pipeline",cicd_pipeline_result="success"}[$__range])) / sum(increase(cicd_pipeline_run_duration_seconds_count{deployment_environment_name=~"$env",cicd_pipeline_name=~"$pipeline"}[$__range]))` | `percentunit` | stat | red / yellow >= 0.9 / green >= 0.95 |
| 2 | Runs in range | How many runs finished? | `round(sum(increase(cicd_pipeline_run_duration_seconds_count{deployment_environment_name=~"$env",cicd_pipeline_name=~"$pipeline"}[$__range])))` | `short` | stat | none |
| 3 | Active runs | How many runs are executing right now? | `sum by (cicd_pipeline_name) (cicd_pipeline_run_active{deployment_environment_name=~"$env",cicd_pipeline_name=~"$pipeline",cicd_pipeline_run_state="executing"})` | `short` | stat | none |
| 4 | Seconds since last success | Which scheduled job has not succeeded for too long? | `time() - max by (job_name) (job_last_success_timestamp_seconds{deployment_environment_name=~"$env"})` | `s` | bargauge | green / yellow >= 7200 / red >= 93600 |
| 5 | Runs per hour by result | Is the failure rate moving, or is the volume? | `sum by (cicd_pipeline_result) (rate(cicd_pipeline_run_duration_seconds_count{deployment_environment_name=~"$env",cicd_pipeline_name=~"$pipeline"}[$__rate_interval])) * 3600` | `short` | timeseries | none |
| 6 | Failed-run ratio by pipeline | Which pipeline fails most? | `sum by (cicd_pipeline_name) (rate(cicd_pipeline_run_duration_seconds_count{deployment_environment_name=~"$env",cicd_pipeline_name=~"$pipeline",cicd_pipeline_result!="success"}[$__rate_interval])) / sum by (cicd_pipeline_name) (rate(cicd_pipeline_run_duration_seconds_count{deployment_environment_name=~"$env",cicd_pipeline_name=~"$pipeline"}[$__rate_interval]))` | `percentunit` | timeseries | green / yellow >= 0.1 / red >= 0.25 |
| 7 | Successful-run duration p50 and p90 | Are healthy runs getting slower? | `histogram_quantile(0.5, sum by (le, cicd_pipeline_name) (rate(cicd_pipeline_run_duration_seconds_bucket{deployment_environment_name=~"$env",cicd_pipeline_name=~"$pipeline",cicd_pipeline_result="success"}[$__rate_interval])))`<br>`histogram_quantile(0.9, sum by (le, cicd_pipeline_name) (rate(cicd_pipeline_run_duration_seconds_bucket{deployment_environment_name=~"$env",cicd_pipeline_name=~"$pipeline",cicd_pipeline_result="success"}[$__rate_interval])))` | `s` | timeseries | none |
| 8 | Errors by type | What kind of errors dominate? | `sum by (error_type) (increase(cicd_pipeline_run_errors_total{deployment_environment_name=~"$env",cicd_pipeline_name=~"$pipeline"}[$__range]))` | `short` | bargauge | none |

#### Build performance (`tel-build`)

Variables: `$ds` (datasource), `$env` (`label_values(build_duration_seconds_count, deployment_environment_name)`), `$tool` (`label_values(build_duration_seconds_count, build_tool)`). Default range 30 m (synthetic data); production default 24 h.

| # | Title | Question | Query (PromQL, Prometheus datasource `$ds`) | Unit | Viz | Thresholds |
|---|---|---|---|---|---|---|
| 1 | Cache hit ratio by tool | Is the build cache earning its keep? | `sum by (build_tool) (increase(build_cache_requests_total{deployment_environment_name=~"$env",build_tool=~"$tool",build_cache_result="hit"}[$__range])) / sum by (build_tool) (increase(build_cache_requests_total{deployment_environment_name=~"$env",build_tool=~"$tool"}[$__range]))` | `percentunit` | bargauge | red / yellow >= 0.5 / green >= 0.7 |
| 2 | Build time spent by tool | Where does cumulative build time go? | `sum by (build_tool) (increase(build_duration_seconds_sum{deployment_environment_name=~"$env",build_tool=~"$tool"}[$__range]))` | `s` | bargauge | none |
| 3 | Builds in range | How many builds ran? | `round(sum(increase(build_duration_seconds_count{deployment_environment_name=~"$env",build_tool=~"$tool"}[$__range])))` | `short` | stat | none |
| 4 | Incremental build p90 by tool | How long does the edit-build loop take? | `histogram_quantile(0.9, sum by (le, build_tool) (rate(build_duration_seconds_bucket{deployment_environment_name=~"$env",build_tool=~"$tool",build_type="incremental"}[$__rate_interval])))` | `s` | timeseries | none |
| 5 | Clean build p90 by tool | How long does a from-scratch build take? | `histogram_quantile(0.9, sum by (le, build_tool) (rate(build_duration_seconds_bucket{deployment_environment_name=~"$env",build_tool=~"$tool",build_type="clean"}[$__rate_interval])))` | `s` | timeseries | none |
| 6 | Cache requests by result | Are misses rising? | `sum by (build_cache_result) (rate(build_cache_requests_total{deployment_environment_name=~"$env",build_tool=~"$tool"}[$__rate_interval]))` | `reqps` | timeseries | none |
| 7 | Build duration distribution | Do builds cluster (cached versus uncached)? | `sum by (le) (increase(build_duration_seconds_bucket{deployment_environment_name=~"$env",build_tool=~"$tool"}[$__rate_interval]))` | `s` | heatmap | none |

#### Service RED (`tel-service-red`)

Variables: `$ds` (datasource), `$env` (`label_values(http_server_request_duration_seconds_count, deployment_environment_name)`), `$route` (`label_values(http_server_request_duration_seconds_count, http_route)`). Default range 30 m (synthetic data); production default 24 h.

| # | Title | Question | Query (PromQL, Prometheus datasource `$ds`) | Unit | Viz | Thresholds |
|---|---|---|---|---|---|---|
| 1 | Request rate | How much traffic does each route get? | `sum by (http_route) (rate(http_server_request_duration_seconds_count{deployment_environment_name=~"$env",http_route=~"$route"}[$__rate_interval]))` | `reqps` | timeseries | none |
| 2 | 5xx ratio | What share of requests fail server-side? | `sum(rate(http_server_request_duration_seconds_count{deployment_environment_name=~"$env",http_route=~"$route",http_response_status_code=~"5.."}[$__rate_interval])) / sum(rate(http_server_request_duration_seconds_count{deployment_environment_name=~"$env",http_route=~"$route"}[$__rate_interval]))` | `percentunit` | timeseries | green / yellow >= 0.01 / red >= 0.05 |
| 3 | Latency p50 p95 p99 (aggregated buckets) | What do typical and slow requests experience? | `histogram_quantile(0.5, sum by (le) (rate(http_server_request_duration_seconds_bucket{deployment_environment_name=~"$env",http_route=~"$route"}[$__rate_interval])))`<br>`histogram_quantile(0.95, sum by (le) (rate(http_server_request_duration_seconds_bucket{deployment_environment_name=~"$env",http_route=~"$route"}[$__rate_interval])))`<br>`histogram_quantile(0.99, sum by (le) (rate(http_server_request_duration_seconds_bucket{deployment_environment_name=~"$env",http_route=~"$route"}[$__rate_interval])))` | `s` | timeseries | none |
| 4 | p95 latency by route | Which route is slow? | `histogram_quantile(0.95, sum by (le, http_route) (rate(http_server_request_duration_seconds_bucket{deployment_environment_name=~"$env",http_route=~"$route"}[$__rate_interval])))` | `s` | timeseries | none |
| 5 | Requests in flight | Is concurrency building up? | `sum(http_server_active_requests{deployment_environment_name=~"$env"})` | `short` | timeseries | none |
| 6 | Latency distribution | Is there a slow second hump? | `sum by (le) (increase(http_server_request_duration_seconds_bucket{deployment_environment_name=~"$env",http_route=~"$route"}[$__rate_interval]))` | `s` | heatmap | none |

#### AI agent (`tel-agent`)

Variables: `$ds` (datasource), `$env` (`label_values(gen_ai_client_invoke_agent_duration_seconds_count, deployment_environment_name)`), `$agent` (`label_values(gen_ai_client_invoke_agent_duration_seconds_count, gen_ai_agent_name)`). Default range 30 m (synthetic data); production default 24 h.

| # | Title | Question | Query (PromQL, Prometheus datasource `$ds`) | Unit | Viz | Thresholds |
|---|---|---|---|---|---|---|
| 1 | Agent runs per minute | How busy is each agent? | `sum by (gen_ai_agent_name) (rate(gen_ai_client_invoke_agent_duration_seconds_count{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__rate_interval])) * 60` | `opm` | timeseries | none |
| 2 | Agent error ratio | What share of agent runs end in error? | `sum by (gen_ai_agent_name) (rate(gen_ai_client_invoke_agent_duration_seconds_count{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent",error_type!=""}[$__rate_interval])) / sum by (gen_ai_agent_name) (rate(gen_ai_client_invoke_agent_duration_seconds_count{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__rate_interval]))` | `percentunit` | timeseries | green / yellow >= 0.05 / red >= 0.15 |
| 3 | Agent run duration p50 p95 | How long does a run take? | `histogram_quantile(0.5, sum by (le, gen_ai_agent_name) (rate(gen_ai_client_invoke_agent_duration_seconds_bucket{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__rate_interval])))`<br>`histogram_quantile(0.95, sum by (le, gen_ai_agent_name) (rate(gen_ai_client_invoke_agent_duration_seconds_bucket{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__rate_interval])))` | `s` | timeseries | none |
| 4 | Tokens per second by type | How many tokens do runs consume, by kind? | `sum(rate(gen_ai_client_inference_usage_input_tokens_total{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__rate_interval]))`<br>`sum(rate(gen_ai_client_inference_usage_output_tokens_total{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__rate_interval]))`<br>`sum(rate(gen_ai_client_inference_usage_cache_read_input_tokens_total{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__rate_interval]))` | `suffix: tok/s` | timeseries | none |
| 5 | Tokens per agent run | How heavy is one run (input plus output)? | `(sum(increase(gen_ai_client_inference_usage_input_tokens_total{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__range])) + sum(increase(gen_ai_client_inference_usage_output_tokens_total{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__range]))) / sum(increase(gen_ai_client_invoke_agent_duration_seconds_count{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__range]))` | `suffix: tok/run` | stat | none |
| 6 | Tool-call error ratio | Which tool fails most? | `sum by (gen_ai_tool_name) (rate(gen_ai_execute_tool_duration_seconds_count{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent",error_type!=""}[$__rate_interval])) / sum by (gen_ai_tool_name) (rate(gen_ai_execute_tool_duration_seconds_count{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__rate_interval]))` | `percentunit` | timeseries | green / yellow >= 0.05 / red >= 0.15 |
| 7 | Tool-call p95 by tool | Which tool is slow? | `histogram_quantile(0.95, sum by (le, gen_ai_tool_name) (rate(gen_ai_execute_tool_duration_seconds_bucket{deployment_environment_name=~"$env",gen_ai_agent_name=~"$agent"}[$__rate_interval])))` | `s` | timeseries | none |

Two reading notes. (1) Panels 1 to 5 of "CLI fleet usage" are instant stat or bar panels over `$__range`; the time-series panels use `$__rate_interval`. (2) The agent dashboard's "tokens per run" adds input and output tokens; whether `cache_read` is a subset of input tokens in the new convention was not verified, so the dashboard never adds it to input.

Dashboard-level rules the tables do not repeat: default time range 24 h in production (30 m in the rig because the data is 30 to 55 min old); refresh 1 m; a Text panel linking the runbook and naming the metrics source; tags `telemetry` plus the use case; folder per team.

### 6. Alert rules for low-traffic CI, batch, CLI, build, agent

Principles, each tied to a source or a test:

- **No `for:` on a burn-rate alert.** The SRE Workbook: duration "does not scale with severity" (a 100 percent outage and a 0.2 percent one take the same time to fire), and the timer resets when the metric briefly returns within SLO (a 5 minute 100 percent spike every 10 minutes "never alerted" while consuming 35 percent of the budget) ([Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)).
- **Burn rate needs traffic.** At 10 requests per hour one failure is a 1,000x burn rate. The Workbook offers synthetic traffic, grouping services, product changes, or a looser SLO. For CI and batch the cheap fix is a **minimum-volume guard** in the expression (`increase(...[6h]) >= 20`) plus a **staleness** alert, so silence is caught by a different alert than failure.
- **Silence is an alert, not an absence of one.** `time() - last_success` needs `last_over_time(...[7d])` or it vanishes with the series after the 5 minute lookback.
- **Page only on a user-facing service SLO.** CI, batch, CLI, build and agent alerts are `severity: ticket`.
- Every alert has `summary` and `runbook_question` (the question its runbook answers).

Rule set (`rules/recording.rules.yml`, `rules/alerts.rules.yml`; 9 recording, 8 alert rules, plus 34 from Sloth). All 51 loaded healthy (`rules-health.log`: 12 alerting ok, 39 recording ok).

| Alert | Expression (abridged) | Windows | Severity | Runbook question |
|---|---|---|---|---|
| `BatchJobStale` | `job:last_success_age:seconds{job_name="nightly-mirror"} > 26*3600` where the record is `time() - max by (job_name) (last_over_time(job_last_success_timestamp_seconds[7d]))` | 7 d lookback | ticket | Did the job run at all (scheduler), run and fail (logs), or run and not report (telemetry)? |
| `BatchJobStaleFrequent` | same record, `index-refresh > 2*3600` | 7 d | ticket | same |
| `CiPipelineSilent` | `absent_over_time(cicd_pipeline_run_duration_seconds_count{cicd_pipeline_name="build"}[24h])` | 24 h | ticket | Is CI idle, broken (runner down), or is the exporter silent? |
| `CiPipelineFailureBurnFast` | `ci:pipeline_failure:ratio_rate30m > 6*0.05 and ci:pipeline_failure:ratio_rate6h > 6*0.05 and ci:pipeline_runs:increase6h >= 20` (95 percent success objective) | 30 m and 6 h | ticket | Which change or runner started the failures, and is it one `error.type`? |
| `CiPipelineDurationRegression` | `histogram_quantile(0.9, ... [6h]) > 1.5 * histogram_quantile(0.9, ... [7d])`, success runs only | 6 h vs 7 d | ticket | Which step grew, and did the cache hit ratio drop? |
| `CliErrorRatioHigh` | `cli:invocation_error:ratio_rate1h > 0.15 and cli:invocations:increase1h >= 50` | 1 h | ticket | Which command and OS fail, and did a release precede it? |
| `BuildCacheHitRatioLow` | `build:cache_hit:ratio_rate1h < 0.5 and build:cache_requests:increase1h >= 500` | 1 h | ticket | Did the cache key change, the remote cache fill, or the toolchain bump? |
| `AgentTokenSpendSpike` | output tokens `increase[1h] > 3 *` same hour `offset 1d` | 1 h vs 1 d ago | ticket | Which agent or tool loop is consuming tokens, and is it making progress? |
| `RegistryApiAvailabilityBurn` (Sloth) | 99.9 percent; pairs 5m/1h at 14.4x and 30m/6h at 6x (page); 2h/1d at 3x and 6h/3d at 1x (ticket) | four pairs | page and ticket | Which route returns 5xx, and did a deploy precede it? |
| `RegistryApiLatencyBurn` (Sloth) | 99 percent under 0.5 s; same windows | same | page and ticket | Which route is slow, and is a dependency saturated? |

Live behaviour on the synthetic data (`alerts-firing.log`): `BuildCacheHitRatioLow` fired for `gradle` (45 percent hit by design), both Sloth ticket alerts fired (0.5 percent 5xx is a 5x burn; the page pair needs 6x so it stayed quiet). The 24 h `CiPipelineSilent` fired on the first evaluation of an empty Prometheus and cleared once data arrived; deploy it only after 24 h of history exists.

**Unit tests** (`rules/tests.yml`, `promtool test rules`, Prometheus 3.16.0, output `promtool-test.log` = `SUCCESS`):

1. Gauge samples for 10 min then silence: at 20 h `BatchJobStale` is silent, at 30 h it fires with `summary` "nightly-mirror has not succeeded for 1d 6h 0m 0s". The 20 h silence is correct (threshold 26 h).
2. 100 percent failure at one run per minute: `CiPipelineFailureBurnFast` fires at 5 h.
3. Two failures and one success in the 6 h window (a 67 percent ratio): the recorded run count is 3 and the alert stays silent at 2 h. The ratio alone would have fired; the volume guard is what keeps it silent.

The Workbook's own recipe, for reference (99.9 percent, 30 days): page at 1 h/5 m and 14.4x (2 percent of budget), page at 6 h/30 m and 6x (5 percent), ticket at 3 d/6 h and 1x (10 percent); the short window is about one twelfth of the long one. For a 90 percent objective a total outage consumes only 1.4 percent of the budget in an hour, so the 2 percent page "could never fire": loose objectives need their own windows.

### 7. Linting alert and recording rules: promtool, pint, and the gap between them

- `promtool check rules` accepts `--lint` (`all`, `duplicate-rules`, `none`; default `duplicate-rules`) and `--lint-fatal` (exit 3 on lint errors) ([promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)). Run: `promtool check rules --lint=all --lint-fatal recording.rules.yml alerts.rules.yml generated/registry-api.rules.yml` printed `SUCCESS: 9`, `8`, `34 rules found`, exit 0 (`promtool-check.log`).
- The same command also accepts `neg.rules.yml`: an alert with `for: 5m`, a record named `bad_name`, and a comparison inside a record. Promtool is a syntax and duplicate check, not a policy check.
- `pint` has 36 checks (`alerts/*`, `promql/*`, `rule/*`, `query/cost` ...) ([checks](https://cloudflare.github.io/pint/checks/)). Offline mode runs with `--offline` or a config with no `prometheus` block; online mode adds series and retention checks ([docs](https://cloudflare.github.io/pint/)). Offline over the 51 rules with the policy config `rules/pint-offline.hcl`: 0 Bug, 12 Warning (`rule/dependency`: a Sloth rule reads a record from another group; harmless, but expect it). Online against the rules Prometheus: 0 Bug, 39 Warning before duplicate hiding, 24 shown (17 `promql/range_query` and 1 `promql/offset` because I set a 2 h retention, 6 `rule/dependency`).
- Policy config used: `alerts/annotation` requires `summary` and `runbook_question`; `rule/label` requires `severity` in `(page|ticket)`; `rule/for` with `max` on names matching `.*Burn.*`. Negative runs: missing annotations and label reported as Bug (3 Bug, exit 1); a `for: 5m` on `FooBurn` reported `duration too long (rule/for)` (`pint-neg-for.log`); a mistyped metric reported `query on nonexistent series (promql/series)` online (`pint-online-neg.log`).
- Gotchas measured: `max = "0s"` produced no finding for `for: 5m` (zero reads as unset; use `"1s"`); `match { name = "/.*Burn.*/" }` also produced nothing (the value is a bare regex, not slash-delimited); `rate(http_server_active_requests[5m])` on a gauge produced no finding.
- `burn_lint.py` (in scratch) adds the two shape rows pint cannot express: two windows joined by `and`, and a volume guard on hand-written burn alerts. Positive: 0 findings on my 8 and Sloth's 34; negative: `FooBurn` yields TEL-ALERT-1, -2 and -4.
- Test every alert: `promtool test rules` takes a `--junit` output; Sloth output is generated, so test the generation (`sloth validate`) rather than its rules.

### 8. SLO as code: Sloth, Pyrra, OpenSLO

| Tool | Input | Generates | Dashboard | Status (fetched 2026-12-04) |
|---|---|---|---|---|
| Sloth v0.16.0 | `version: "prometheus/v1"` spec, Kubernetes CRD, or OpenSLO (README badge `v1alpha`) | SLI recordings (windows 5m to 30d), metadata, page and ticket multi-window multi-burn alerts | none from the spec; README links a generic dashboard, grafana.com id 14348 | v0.16.0 on 2026-04-04, repo pushed 2026-10-28; adds a `server` UI, `validate` now flags duplicates; maintainers plan "upcoming changes to how SLOs are generated" |
| Pyrra | `ServiceLevelObjective` (`pyrra.dev/v1alpha1`), Kubernetes or files | recordings, four multi-burn alerts, web UI | Grafana examples; `--generic-rules` (not run) | README says maintained "in our free time"; no release or date shown by the fetch (UNVERIFIED activity) |
| OpenSLO | YAML spec (`v1`, `v2alpha`, `v1alpha`; kinds SLO, SLI, Service, AlertPolicy, DataSource ...) | nothing; spec only. `oslo` CLI v0.13.0 (2025-06-29) validates | none | spec repo pushed 2026-11-17 |

Answer to "which SLO-as-code tool generates rules and a dashboard from one spec": none in what was verified. Sloth generates rules from one spec (ran: `sloth validate` then `sloth generate`, 34 rules, promtool and pint clean, all loaded and healthy in Prometheus 3.16.0), and a dashboard that reads its `slo:*` series is separate. The series are real: with 55 min of data `slo:sli_error:ratio_rate5m{sloth_slo="requests-availability"}` returned 0.0072, `slo:current_burn_rate:ratio` 7.2 and 1.9 (`slo-queries.log`). `slo:period_error_budget_remaining:ratio` returned `-6.2` and `-0.94` because the 30 day period had only 55 minutes of history; do not panel it as a gauge until the history exists. Decision: Sloth for rules and an SLO panel set of our own over `slo:*` (budget remaining, current burn rate, 5m and 1h error ratio per SLO), written in the same spec table as the other dashboards; keep the Sloth spec as the single source for objectives.

Generated burn alerts carry no `for:` (checked: `grep -n "for:"` in the generated file returns nothing) and use the Workbook windows with the multipliers 14.4, 6, 3, 1. Sloth writes the budget as `0.0009999999999999432` (floating point); harmless but visible in diffs.

### 9. Tool choice: Grafana, Perses, static DuckDB report

| | Grafana (otel-lgtm 0.41.2) | Perses 0.55.1 | Static report (DuckDB 2.0.1) |
|---|---|---|---|
| To run | image 3.83 GB, one container; Grafana 13.3.1 needed more than 90 s to report healthy on first start; the README marks it dev, demo, test only | image 390 MB, one container with a file database; plugins bundled (Prometheus, Tempo, Loki, Pyroscope, ClickHouse ...); healthy within 8 s | `pip install duckdb`; no server |
| To keep running | a Grafana plus a Prometheus-compatible store you operate; database (SQLite default); upgrades: 13.0.0 had a data-loss migration warning | a Perses plus a data source; DaC needs `percli` plus `go` or `cue` | a scheduled job that regenerates one HTML file |
| Dashboards as code | Classic, v1, v2, SDK, Terraform, Git Sync | JSON/YAML via `percli apply`; CUE and Go SDKs | SQL files and an HTML template |
| Server-side validation | very weak on v2 (Finding 2) | strict: 400 on bad unit (`spec.format.kind: field not allowed`) | n/a |
| Offline lint | none official; `dashboard_lint.py` | `percli lint -f x.json` said "your resources look good" for a bad unit; `percli lint --plugin.path <plugins-archive> -f x.json` caught it (`invalid panel p8: spec.yAxis.format.kind: field not allowed`) | SQL errors at run time |
| Alerting | Grafana-managed or Prometheus rules | none in scope; Prometheus rules | none |
| Query load test | 49 of 49 | 43 of 43 | 4 of 4 SQL queries, 20,900 rows, 27 s (insert via `executemany` dominated; use `read_json_auto` on real exports) |

- Perses lines: its DaC page requires `percli` v0.54.0 or later, `cue` v0.15.0 or later or `go`, `percli dac build -f main.go -ojson` then `percli apply -f built/x.json`; a Go program "must not print to stdout" ([DaC](https://perses.dev/perses/docs/dac/getting-started/)). The docs are version 0.55. `percli` ships inside the release tarball `perses_0.55.1_linux_amd64.tar.gz`. DaC itself was not run (UNVERIFIED).
- Choose Grafana when the team already has it or needs logs, traces and alerts beside metrics; Perses when the stack is Prometheus-compatible and the team wants strict server-side validation and a smaller footprint; the static report when there is no backend at all: nightly CI job, `duckdb` reads the exported JSONL or Parquet, writes one HTML artefact. The static route cannot alert; pair it with a CI failure on a SQL assertion.

### 10. Semantic-convention status the panels depend on

- `cicd.pipeline.run.duration` (histogram, `s`), `cicd.pipeline.run.active` (UpDownCounter, `{run}`), `cicd.pipeline.run.errors` (Counter, `{error}`): Release Candidate; `cicd.pipeline.run.state` enum `executing`, `finalizing`, `pending`; `cicd.pipeline.result` enum `cancellation`, `error`, `failure`, `skip`, `success`, `timeout` ([cicd metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/)). My duration metric uses `result` values `success`, `failure`, `timeout` from that enum.
- `http.server.request.duration`: Stable, `s`, advised buckets `[0.005 ... 10]`, required `http.request.method`, `url.scheme` ([http metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)).
- GenAI conventions moved: the old `semconv/gen-ai/gen-ai-metrics/` page says they "have moved to the OpenTelemetry GenAI semantic conventions repository". In `semantic-conventions-genai` v0.1.0 (2026-11-21) the model files list `gen_ai.client.operation.duration` (with a note that it SHOULD NOT be reported for inference, embeddings, execute tool, invoke agent or retrieval), `gen_ai.client.inference.duration`, `gen_ai.client.invoke_agent.duration`, `gen_ai.execute_tool.duration`, and the token counters `gen_ai.client.inference.usage.input_tokens`, `.output_tokens`, `.cache_read.input_tokens`, `.cache_write.input_tokens`, `.reasoning.output_tokens` ({token}), all `stability: development` ([metrics.yaml](https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/model/gen-ai/metrics.yaml), [token-metrics.yaml](https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/model/gen-ai/token-metrics.yaml)). The agent dashboard uses these; whether the pre-move `gen_ai.client.token.usage` histogram is still emitted by SDKs was not verified.
- Prometheus names after OTLP translation (Prometheus 3.16.0, LGTM promote list): dots to underscores, unit suffix `_seconds`, counters `_total`, histograms `_bucket`/`_count`/`_sum`; resource attributes `service.name`, `deployment.environment.name` promoted to labels (`service_name`, `deployment_environment_name`), the rest remain in `target_info`. `job` equals `service.name`. These names are what every PromQL string above uses; changing a promotion list or the translation strategy renames the panels.

## Normative guidance candidates

Paths assume dashboards under `dashboards/` and rules under `rules/` (`*.rules.yml`). Lint tools: `dashboard_lint.py` and `burn_lint.py` (scratch, to ship in the skill `checks/`), `promtool`, `pint`.

1. **Ship dashboards as generated Classic JSON.** Rationale: the only format every Grafana ingress accepted in 13.3 (Finding 2). Verify: `git ls-files -z -- 'dashboards/*.json' | xargs -0 -r grep -L '"schemaVersion"'` prints nothing; no hand edits (the file header or commit shows the generator).
2. **Keep a data spec as the source; render, do not edit.** Rationale: one edit then reaches Classic, v2 and Perses. Verify: a `specs.*` (or SDK program) file exists next to the JSON, and CI re-renders and `git diff --exit-code dashboards/`.
3. **The data source is a variable, never a uid.** Rationale: the same file loads in any Grafana (best practices page). Verify: `python3 dashboard_lint.py dashboards/*.json` exits 0 (rows TEL-DASH-3, -7).
4. **Every panel sets a unit.** Rationale: a unitless panel reads `0.043` for 4.3 percent. Verify: `dashboard_lint.py` row TEL-DASH-1; grep heuristic `git ls-files -z -- 'dashboards/*.json' | xargs -0 -r grep -c '"unit"'` is at least the panel count.
5. **Every panel has a `description` that is the question it answers.** Rationale: Grafana's guidance: each dashboard, and by extension each panel, answers a question; the description shows on hover. Verify: TEL-DASH-2; reading heuristic: the description ends with `?`; `grep -c '"description": "[^"]*?"'` per file equals the panel count.
6. **Never average a quantile.** Rationale: Prometheus calls it "statistically nonsensical". Verify: `git ls-files -z -- 'dashboards/*.json' 'rules/*.yml' | xargs -0 -r grep -E 'avg(_over_time)? *\( *histogram_quantile'` prints nothing; TEL-DASH-4.
7. **Quantiles come from aggregated buckets: `histogram_quantile(q, sum by (le, ...) (rate(..._bucket[...])))`.** Rationale: classic buckets aggregate only with `le` kept. Verify: TEL-DASH-5; grep `histogram_quantile\([^,]*, *rate\(` finds nothing.
8. **Rate windows are `$__rate_interval` on dashboards.** Rationale: a fixed `[5m]` ignores scrape interval and zoom. Verify: TEL-DASH-6; `grep -E '(rate|irate|increase)\([^)]*\[[0-9]+[smhd]\]'` hits only inside `rules/`.
9. **Thresholds exist only where someone acts, and ratio panels use `percentunit`.** Rationale: colour without action is decoration. Verify: reading heuristic; for each `percentunit` panel in the spec, a thresholds entry or a stated reason.
10. **Wrap count stats in `round(...)`.** Rationale: `increase()` extrapolates (1670.856 runs observed). Verify: `grep -E 'increase\(' dashboards/*.json` hits on `stat` panels sit inside `round(`; reading check.
11. **Load every dashboard and run each panel query before merge.** Rationale: Grafana v2 returned 201 for unknown plugin, unit and field. Verify: the CI job logs `not-ok 0` from the verify step (`POST /api/ds/query` per panel and variable).
12. **Pin the Foundation SDK exactly.** Rationale: unpinned `pip install grafana-foundation-sdk` resolves to Grafana 10.1.0 bindings (epoch versions). Verify: `git ls-files -z -- '*requirements*.txt' 'pyproject.toml' | xargs -0 -r grep -E 'grafana-foundation-sdk'` every hit contains `==` and a `0.0.` or per-Grafana version.
13. **No Jsonnet or grafonnet.** Rationale: "not officially supported". Verify: `git ls-files -z -- '*.jsonnet' '*.libsonnet'` prints nothing.
14. **A burn-rate alert has no `for:`.** Rationale: SRE Workbook (duration does not scale with severity; timer resets). Verify: `pint --config pint.hcl lint rules/` with a `rule/for` block `max = "1s"` on `.*Burn.*` (not `"0s"`); `burn_lint.py` TEL-ALERT-1.
15. **A burn-rate alert joins two windows with `and`.** Rationale: the short window ends the alert quickly after recovery. Verify: `burn_lint.py` TEL-ALERT-2.
16. **A hand-written ratio alert for CI, batch, CLI or build carries a minimum-volume guard.** Rationale: one failure at 3 runs per 6 h is a 67 percent ratio. Verify: `burn_lint.py` TEL-ALERT-4 for burn alerts; reading heuristic otherwise (`increase...>= N` in the expression); a `promtool test rules` case with the low-traffic input exists.
17. **Last-success staleness uses `last_over_time(...[7d])`.** Rationale: a pushed gauge vanishes after 5 min of silence, so the naive form never fires. Verify: `git ls-files -z -- 'rules/*.yml' | xargs -0 -r grep -E 'time\(\) *- *[a-z_:]*(timestamp|last_success)'` hits are inside `last_over_time(` (or a record built from it); a unit test with a series that ends early passes.
18. **Every scheduled job and pipeline has a staleness or absence alert besides its failure alert.** Rationale: failure alerts are silent when nothing runs. Verify: for each job in the spec, an alert matching `Stale|Silent|Absent`; reading check.
19. **Only service SLO alerts use `severity: page`.** Rationale: CI, batch, CLI, build and agent signals do not need a 3 a.m. human. Verify: `git ls-files -z -- 'rules/*.yml' | xargs -0 -r grep -l 'severity: page'` lists only generated SLO files.
20. **Every alert has `summary` and `runbook_question`; severity is `page` or `ticket`.** Rationale: the runbook question is what the responder must answer first. Verify: pint `alerts/annotation` and `rule/label` blocks (Finding 7); `burn_lint.py` TEL-ALERT-3.
21. **Every rule file passes `promtool check rules --lint=all --lint-fatal` and `pint lint`.** Rationale: promtool alone accepted a policy-violating rule. Verify: `docker run --rm -v "$PWD/rules:/r" -w /r --entrypoint promtool prom/prometheus:v3.16.0 check rules --lint=all --lint-fatal *.rules.yml` exit 0 and `pint --offline --config pint.hcl lint rules/` with no Bug.
22. **Each hand-written alert has a `promtool test rules` case.** Rationale: staleness and low-traffic behaviour are only provable by test. Verify: `grep -c 'alertname:' rules/tests.yml` is at least the number of hand-written alerts.
23. **SLOs are Sloth specs; generated rules are reproducible.** Rationale: one spec, 34 rules, no hand-edited multipliers. Verify: `sloth validate -i slo/` exits 0 and `sloth generate -i slo/ -o rules/generated/` leaves `git diff --exit-code rules/generated/`.
24. **Dashboards that read Development-stability metrics name the convention version.** Rationale: the GenAI names changed between the old page and v0.1.0. Verify: `grep -E 'semantic-conventions-genai v[0-9]'` finds the dashboard description of any dashboard that queries `gen_ai_`.
25. **Do not ship the `otel-lgtm` image as a production backend.** Rationale: its README limits it to development, demo and testing. Verify: `git ls-files -z | xargs -0 -r grep -l 'grafana/otel-lgtm'` hits sit under `dev/`, `test/` or docs.

## AI-agent angle

| Characteristic mistake | Why it happens | Smallest mechanical check |
|---|---|---|
| `pip install grafana-foundation-sdk` unpinned, then writes v2 builders | epoch-versioned PyPI releases make "latest" Grafana 10.1.0; the v2 builders exist only in `0.0.x` | `pip index versions` shows the epoch; require `==0.0.22` or newer in requirements; `python -c "import grafana_foundation_sdk.builders.dashboardv2"` |
| Emits a v2 resource and tries the UI Import endpoint | training data predates v2; the endpoint rejects it | the import step posts to `/apis/dashboard.grafana.app/<ver>/...`, not `/api/dashboards/import`, for resources |
| Treats HTTP 201 from the v2 API as "valid" | the server accepted a dangling reference and an unknown plugin | the verify step runs every panel through `/api/ds/query` |
| `avg(histogram_quantile(...))` or averaging `p95` series across instances | looks like a reasonable aggregation | TEL-DASH-4 grep |
| `histogram_quantile(0.95, rate(x_bucket[5m]))` without `sum by (le)` | copy of a single-instance example | TEL-DASH-5 |
| Hard-coded `"uid": "prometheus"` or leaves `${DS_PROMETHEUS}` from an export | exported dashboards carry `__inputs` | TEL-DASH-3 and -7 |
| `rate(x[5m])` with a fixed window in panels | habit | TEL-DASH-6 |
| Old GenAI names: `gen_ai.client.token.usage` with `gen_ai.token.type`, `gen_ai_client_operation_duration` for agents | the page agents remember moved; names changed in v0.1.0 | grep for `gen_ai_client_token_usage`; compare with `model/gen-ai/*.yaml` of the pinned release |
| Adds `for: 5m` or `for: 10m` to a burn alert "to avoid flapping" | common alert advice | pint `rule/for` with `max = "1s"` on `.*Burn.*`; TEL-ALERT-1 |
| `time() - job_last_success_timestamp_seconds > N` on a pushed gauge | works in a pull setup | TEL-ALERT rule 17 grep; the `promtool test rules` stale-series case |
| One alert with one 5 minute window for CI failures, no volume guard | single-window threshold is the usual example | TEL-ALERT-2 and -4 |
| Writes `max = "0s"` or `name = "/regex/"` in pint config and trusts silence | both look valid; both are silently ignored | run pint on a seeded negative (`neg2.rules.yml`) in CI so the config proves it can fail |
| Recommends grafonnet or Grizzly | older docs | grep for `jsonnet`, `grizzly`; as-code page says both are gone or unsupported |
| Treats `promtool check rules` success as policy compliance | it passed an alert with `for: 5m` and no labels or annotations | require pint in the same CI step |
| Assumes `otel-lgtm` port or version defaults from memory | image changed (Grafana 13.3.1, Prometheus 3.16.0, v0.41.2) | `docker exec ... grafana --version` in the job log |

## Contested / evolving

- **Classic versus v1 versus v2** (as of 2026-12): v2 is the "current schema" and v1 was the 12.2.0 to 13.0.0 default; Classic is the only format the UI Import path takes. Trend: v2 plus Git Sync and dynamic dashboards (GA in 13.0). Revisit when Import accepts v2 or Grafana announces a Classic deprecation. A 13.0.0 migration bug that lost dashboards and folders is documented; do not run 13.0.0.
- **Foundation SDK status**: "public preview" in the repo README; recent releases 0.0.17 (2026-06-09) to 0.0.22 (2026-10-29), epoch-numbered per-Grafana-version builds stopped at 11.6.0. Trend: converging on `0.0.x` with v2 builders; API still moves (`GridItem.name`, `QueryV2.range(bool)`).
- **Perses**: 0.55.1, still 0.x, DaC SDKs ship in `0.54+`. Server-side validation is stricter than Grafana's. Whether it displaces Grafana for Prometheus-only shops is open; the fleet has no Perses today.
- **SLO tools**: Sloth shipped v0.16.0 in 2026-04 and says its generation model will change; Pyrra describes itself as maintained in free time; OpenSLO has three schema versions live (`v1`, `v2alpha`, `v1alpha`) and the Sloth README badge shows `v1alpha`. Trend: Sloth plus plain YAML now; re-check OpenSLO v1 support.
- **GenAI metrics**: moved to a separate repository, v0.1.0 on 2026-11-21, every metric `development`. Expect renames; dashboards on these names are the most fragile in the set.
- **CI/CD metrics**: Release Candidate, enum `cicd.pipeline.result` still changing; `vcs.change.time_to_*` is Development.
- **Native histograms versus classic**: Prometheus recommends native when available; the rig used classic because OTLP explicit buckets arrive classic. Dashboards written for classic need `sum by (le)`; for native they do not. A dashboard cannot serve both without two queries.
- **Burn-rate for low traffic**: no consensus recipe. The Workbook lists synthetic traffic, grouping and looser objectives; this dive's volume guard plus staleness alert is a project decision, tested but not from a primary source.

## Not verified

- Git Sync round trip with a real GitHub repo; whether it reads Classic files (the as-code page says Git Sync is GA and syncs "dashboard files").
- Foundation SDK Classic builders (only v2 was built and loaded); the SDK v2 `description` and datasource-variable support beyond the demo.
- Perses DaC `percli dac build` with Go or CUE (no toolchain locally; `percli` lint and API paths were run).
- Pyrra activity, release and its dashboard generation (`--generic-rules`); the community Sloth dashboard 14348 was not opened.
- Grafana Import behaviour on versions older than 13.3 and the Classic `schemaVersion` floor.
- Whether `gen_ai.client.inference.usage.cache_read.input_tokens` counts inside the input total.
- `histogram_quantile` over native histograms (the rig only sent explicit buckets).
- Grafana-managed alert rule provisioning; alert delivery to a real receiver (rules were evaluated, none routed).

## Sources

Primary = vendor or spec owner documentation, source or API read directly. All fetched 2026-12-04.

| # | URL | What it is | Date / era | Why worth reading |
|---|---|---|---|---|
| 1 | https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/ (primary) | Grafana JSON model: V2 Resource, V1 Resource, Classic | Grafana 13.x docs | Names the three schemas, V1 as default 12.2.0 to 13.0.0, the `v2beta1` Swagger label |
| 2 | https://grafana.com/docs/grafana/latest/as-code/ (primary) | Observability-as-code overview | 13.x | Foundation SDK, Git Sync, Terraform, `gcx`; "Grafonnet is not officially supported"; "Grizzly has been removed" |
| 3 | https://grafana.com/docs/grafana/latest/whatsnew/whats-new-in-v13-0/ (primary) | Grafana 13.0 what's new | 2026 | Dynamic dashboards and Git Sync GA; the 13.0.0 migration-bug warning |
| 4 | https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/ (primary) | Dashboard best practices | 13.x | RED/USE, data source as variable, one question, no numeric limits |
| 5 | https://perses.dev/perses/docs/dac/getting-started/ (primary) | Perses dashboard-as-code getting started | docs v0.55 | `percli` 0.54+, CUE 0.15+, Go, build/watch/apply commands |
| 6 | https://perses.dev/perses/docs/api/dashboard/ (primary) | Perses dashboard REST API | 0.55 | `POST /api/v1/projects/<p>/dashboards` shape |
| 7 | https://github.com/grafana/docker-otel-lgtm (primary) | `grafana/otel-lgtm` README | v0.41.2, 2026-11-27 | Ports, env vars, provisioning path, "development, demo, and testing" limit |
| 8 | https://sre.google/workbook/alerting-on-slos/ (primary) | SRE Workbook, Alerting on SLOs | book (2018), still the reference | Burn-rate windows, low-traffic options, why `for:` fails |
| 9 | https://github.com/slok/sloth (primary) | Sloth README | v0.16.0 | Spec formats, outputs, dashboard link, OpenSLO badge |
| 10 | https://github.com/slok/sloth/releases (primary) | Sloth releases | v0.16.0, 2026-04-04 | `server` command, `validate` changes |
| 11 | https://raw.githubusercontent.com/slok/sloth/main/README.md (primary) | Sloth raw README | main, 2026-12 | Dashboard id 14348, OpenSLO `v1alpha`, "Page and warning" alerts |
| 12 | https://github.com/pyrra-dev/pyrra (primary) | Pyrra README | 2026 | CRD `pyrra.dev/v1alpha1`, four burn alerts, UI, backends |
| 13 | https://github.com/OpenSLO/OpenSLO (primary) | OpenSLO spec repo | pushed 2026-11-17 | Spec scope |
| 14 | https://openslo.com/ | OpenSLO site | 2026 | Schema versions `v1`, `v2alpha`, `v1alpha`; kinds; `oslo` CLI |
| 15 | https://cloudflare.github.io/pint/ (primary) | pint overview | v0.90.0 era | Offline mode, Docker usage, config name `.pint.hcl` |
| 16 | https://cloudflare.github.io/pint/checks/ (primary) | pint check list | v0.90.0 | 36 check names |
| 17 | https://cloudflare.github.io/pint/checks/rule/for.html (primary) | `rule/for` | v0.90.0 | `min` and `max` syntax |
| 18 | https://cloudflare.github.io/pint/checks/alerts/annotation.html (primary) | `alerts/annotation` | v0.90.0 | Required annotation syntax |
| 19 | https://cloudflare.github.io/pint/checks/rule/label.html (primary) | `rule/label` | v0.90.0 | Required label syntax |
| 20 | https://prometheus.io/docs/prometheus/latest/command-line/promtool/ (primary) | promtool reference | 3.x | `--lint`, `--lint-fatal` exit 3, `test rules` flags |
| 21 | https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ (primary) | CI/CD metrics semconv | RC | `cicd.pipeline.run.*` names, units, enums |
| 22 | https://opentelemetry.io/docs/specs/semconv/http/http-metrics/ (primary) | HTTP metrics semconv | Stable | `http.server.request.duration` buckets and attributes |
| 23 | https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-metrics/ (primary) | GenAI metrics notice | 2026 | Says the conventions moved |
| 24 | https://github.com/open-telemetry/semantic-conventions-genai (primary) | GenAI semconv repo | v0.1.0, 2026-11-21 | New home and layout |
| 25 | https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/model/gen-ai/metrics.yaml (primary) | GenAI metric definitions | v0.1.0 | Exact metric names, `development` |
| 26 | https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/model/gen-ai/token-metrics.yaml (primary) | GenAI token metric definitions | v0.1.0 | Token counters replace the old histogram shape |
| 27 | https://prometheus.io/docs/practices/histograms/ (primary) | Prometheus histograms and summaries | 3.x | Averaging quantiles is nonsensical; aggregate buckets |
| 28 | https://github.com/grafana/grafana-foundation-sdk | Foundation SDK README | 2026 | "public preview", languages, "Grafana >= 12" |
| 29 | https://pypi.org/pypi/grafana-foundation-sdk/json | PyPI metadata | releases to 0.0.22, 2026-10-29 | Release dates; `requires_python >=3.11` |
| 30 | https://api.github.com/repos/perses/perses/releases/latest (primary) | Perses latest release | v0.55.1, 2026-11-02 | Release assets include `percli` in the tarball |
| 31 | https://api.github.com/repos/slok/sloth/releases/latest, `.../cloudflare/pint/...`, `.../grafana/grafana/...`, `.../grafana/docker-otel-lgtm/...`, `.../prometheus/prometheus/...`, `.../open-telemetry/semantic-conventions-genai/...` (primary) | GitHub release APIs | Sloth v0.16.0 (2026-04-04), pint v0.90.0 (2026-11-11), Grafana v13.3.2 (2026-11-24), otel-lgtm v0.41.2 (2026-11-27), Prometheus v3.16.0 (2026-11-05), genai v0.1.0 (2026-11-21) | Version and date pins |

Local primary evidence (this dive, `scratch/dashboards-and-alerts/`): `verify-*.tsv`, `grafana-route-negatives.log`, `promtool-*.log`, `pint-*.log`, `dashboard-lint-*.log`, `burn-lint-*.log`, `alerts-firing.log`, `slo-queries.log`, `perses-lint-*.log`.
