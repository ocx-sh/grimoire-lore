---
title: "Telemetry analysis: metric sets per use case, queries over exported telemetry, dashboards, alerts and SLOs"
topic: telemetry-analysis
model: claude-opus-5-5
date: 2026-12-04
consolidates:
  - .agents/research/telemetry-analysis/metric-sets.md
  - .agents/research/telemetry-analysis/query-recipes.md
  - .agents/research/telemetry-analysis/dashboards-and-alerts.md
  - .agents/research/telemetry-analysis/scratch/metric-sets/ (metrics.sql, run_sql.py, metrics.out, buckets.py, buckets.out, fetch_jobs.py, runs.tsv, run_attempts.tsv, raw/, bep.proto, genai-*.yaml)
  - .agents/research/telemetry-analysis/scratch/query-recipes/ (gen.py, collector.yaml, sql/, out/, lgtm/, scale.py, manifest.csv)
  - .agents/research/telemetry-analysis/scratch/dashboards-and-alerts/ (specs.py, emit*.py, dashboard_lint.py, burn_lint.py, verify*.py, rules/, dashboards/, *.log, *.tsv)
cross_references:
  - .agents/research/telemetry-correlation.md (TEL-CORR, TEL-CI; landed)
  - .agents/research/telemetry-usage.md (TEL-USE, TEL-PRIV; landed)
  - .agents/research/telemetry-schema.md (TEL-ATTR, TEL-SIG; landed, reviewed)
  - .agents/research/telemetry-runtime.md (TEL-RUN, TEL-CFG; in flight, cited by id only)
  - .agents/research/telemetry-use-cases/desktop-and-agent.md (wave 2 dive, cited for the test-run and agent tables only)
---

# Telemetry analysis

Rule ids `TEL-MET-*` (metric sets, temporality, histograms, definitions),
`TEL-QRY-*` (querying exported telemetry), `TEL-DASH-*` (dashboards as code,
alerts, SLOs). The map's separate `TEL-ALERT` prefix is folded into
`TEL-DASH` by this group's commission. The scratch root is
`.agents/research/telemetry-analysis/scratch/` (written `$S` below).

## Verdict

1. **Metrics are chosen per use case from a written table, never from habit.** RED plus USE serves services; a per-invocation record serves CLIs, build steps, CI steps and test runs; the SRE Workbook pipeline SLIs (freshness, coverage, correctness) plus a last-success timestamp serve batch jobs and scheduled pipelines. The nine tables in "Metric sets per use case" are the shipped decision ([metric-sets §1, §6](telemetry-analysis/metric-sets.md)).
2. **Short-lived processes keep no metric pipeline; the schema decision wins over the metric-sets dive.** `TEL-SIG-02` (landed) derives CLI, CI-step and test-run metrics in the Collector. The dive's "delta temporality for CLIs" therefore applies only where a meter legitimately exists (service, batch job, long-lived agent or desktop process), see `TEL-MET-03` and conflict C1.
3. **Bucket boundaries are a use-case decision.** The HTTP advised set, whose top boundary is 10 s, clamped measured CI p50 and p95 to 10.0 s against a true 43 s and 508 s. Three program bucket sets (`B_fast`, `B_long`, `B_queue`) or base-2 exponential at scale 3 replace it ([metric-sets §4](telemetry-analysis/metric-sets.md), `$S/metric-sets/buckets.out`).
4. **CI rates are computed per (run id, attempt) and name their denominator.** On 431 real `astral-sh/uv` runs, "latest" hid one fifth of first-attempt failures (19.49 % against 25.75 %), and the same data gave a "flake rate" of 6.5 %, 25 % or 65 % depending on the denominator ([metric-sets §5](telemetry-analysis/metric-sets.md)).
5. **Storage ladder: files plus an SQL engine first, a Prometheus/Loki/Tempo-class backend when the first alert or shared live dashboard is needed, a column store last.** DuckDB over Collector JSONL answered all 12 recipe questions; PromQL, LogQL and TraceQL each answered only part, and none could do critical path, commit regression, flake or manifest checks ([query-recipes §8, §9](telemetry-analysis/query-recipes.md)). The column store is the scale-up of the SQL path, not a prerequisite for alerting (conflict C6).
6. **Dashboards ship as Classic JSON rendered by a small generator from a committed data spec.** The data source is a variable. Every panel is linted offline and every panel query is executed against a loaded backend before merge. Classic was the only format every Grafana 13.3 ingress accepted. The v2 API returned 201 for a dangling reference, an unknown plugin and an unknown unit ([dashboards §2, §3](telemetry-analysis/dashboards-and-alerts.md)). The Foundation SDK is allowed only pinned, Perses is chosen for Prometheus-only shops, and a static DuckDB report serves teams without a backend.
7. **Alerts for CI, batch, CLI, build and agent are `ticket`, need a volume guard and a staleness alert, and read pushed gauges through `last_over_time(...[7d])`.** Only a user-facing service SLO pages, through Sloth-generated multiwindow burn rules with no `for:`. All of this was proven by `promtool test rules` ([dashboards §6](telemetry-analysis/dashboards-and-alerts.md), `$S/dashboards-and-alerts/promtool-test.log`).
8. **`telemetry-dashboards` ships as its own rule.** 20 `TEL-DASH` and `TEL-QRY` rows carry a check that passes or fails with no human step (strict count under "Rule placement"; at least 18 under the stricter reading), against the map's threshold of 10. Most need the lifted `checks/` scripts and pinned tools first. `TEL-MET` rows join `telemetry-quality`, because metric choice binds where instruments are written.
9. **The dashboards dive's metric vocabulary does not ship as written.** It used `cli.invocation.duration`, `cli.outcome`, `cli.version`, `build.type` and `job.last_success_timestamp`, which contradict `TEL-ATTR-04` (reverse-domain prefix), `TEL-ATTR-08` (`error.type`, not an outcome label) and the metric-set names. The generator spec is renamed and re-verified before lifting (conflict C2).

## Conflicts resolved

| # | Conflict | Side A | Side B | Decision and reason |
|---|---|---|---|---|
| C1 | Metrics in short-lived processes | metric-sets §3: delta temporality for CLI, CI step, build, agent run | schema `TEL-SIG-02` (landed): no in-process metric pipeline in a CLI, CI step or test run; derive in the Collector | `TEL-SIG-02` wins: it rests on the spec's single-writer rule and a measured failure. `TEL-MET-03` covers only processes that keep a meter. CLI-2 (startup) and CLI-7 (peak memory) become record fields, not instruments. |
| C2 | Metric names on dashboards | dashboards: `cli.invocation.duration` with `cli.command`, `cli.version`, `cli.outcome`, `os.type`; `build.duration` with `build.type`; `job.last_success_timestamp` | metric-sets: `<ns>.command.duration` with `<ns>.command.name` and `error.type`; `service.version` as a resource attribute; `<ns>.build.warmth`; `<ns>.job.last_success.timestamp`; schema `TEL-ATTR-04`, `TEL-ATTR-08` | metric-sets names win (landed schema rules). The author renames in `specs.py`, replaces `cli_outcome="error"` with `error_type!=""`, takes the version from the promoted `service_version`, re-renders, and re-runs `verify.py`. |
| C3 | CLI dashboard splits by OS and caller | dashboards: `$os` variable, OS-mix panel | `TEL-SIG-04` (landed): at most 100 series per instrument by design | Splits by OS and by caller (human, CI, agent) come from the record store (Q09, L9), not from metric dimensions. Command (≤ 16) × `error.type` (6) = 96 series per live version. |
| C4 | Attempt on CI metrics | metric-sets CI-1: `<ns>.cicd.attempt.kind` | correlation `TEL-CI-09` and schema `TEL-SIG-03` (both MUST, landed): attempt is never a metric dimension | The landed rules win, and the dimension is dropped from CI-1. A two-value kind would pass `TEL-CI-09`'s check, which greps only `*.ci.run.attempt`. That is a technicality, against the text of both rules. First-attempt failure rate comes from records or spans keyed by (run id, attempt) (Q07, M5). A closed `{first, retry}` kind needs an amendment to both landed rules (owner decision 5). |
| C5 | Totals over Prometheus counters | dashboards: `increase(...[$__range])` wrapped in `round()` | query-recipes: on sparse CLI series an instant selector is empty and `increase` gave 148.9 against a true 162 | Both are true on different data. The dashboards rig pushed every 15 s; the recipes rig had one point per invocation. `TEL-QRY-08`: no bare instant selector on series from short-lived processes. `increase` is labelled approximate. Exact counts come from records. |
| C6 | Order of the storage ladder | query-recipes §11: file, DuckDB, Parquet, ClickHouse, then LGTM or hosted | commission: files plus SQL, then a Prometheus-class backend, then a column store | The triggers differ: a capability trigger (alerting, a shared live panel) and a scale trigger (SQL over long history, many readers). Decision: SQL path first; add the Prometheus-class backend at the first alert; move the SQL path to a column store last. The ClickHouse threshold is unverified, so the rung is CONSIDER. |
| C7 | Agent duration metric | dashboards: `gen_ai.client.invoke_agent.duration` | metric-sets: `gen_ai.invoke_agent.duration` | Both exist in GenAI v0.1.0. Choose by role: in-process agent runtime emits `gen_ai.invoke_agent.duration`; a client calling a remote agent emits `gen_ai.client.invoke_agent.duration` (`TEL-MET-09`). |
| C8 | Series budget on HTTP server metrics | `TEL-SIG-04`: product ≤ 100 (SHOULD) | Stable HTTP semconv attribute set counted independently: method 5 × scheme 2 × route 10 × status 8 × `error.type` 5 = 4000 (800 without `error.type`), twice the SDK's 2000 backstop | The Stable names win; the independent product does not. A View drops `url.scheme` where one listener serves one scheme (×1). `error.type` is counted jointly with status: semconv sets it to the status code string on a 5xx, so the pair has ≤ 8 status values + 4 pre-response error types = 12 values. The bound is 5 × 10 × 12 = 600: a documented `TEL-SIG-04` waiver (SHOULD), below the backstop. Routes are capped at 10 by grouping. |
| C9 | Desktop offline metrics | metric-sets §6.7: queue deltas to disk, drop oldest | runtime `TEL-RUN-13` (in flight): interactive usage telemetry keeps no spool | Not decided here. The desktop table carries no offline rule. The wave-2 desktop-and-agent consolidation owns it. |
| C10 | Agent caller tagging | metric-sets rule 18 | usage `TEL-USE-10` (landed) | `TEL-USE-10` owns it. The only addition: a multi-agent match (.NET joins names with a comma) collapses to `multiple`. Never restated as a rule. |

## The ruleset

Verification commands use `grep -E -s`. `-s` stops the `Is a directory`
noise that submodule gitlinks cause (ocx, grimoire, grimoire-lore).
Pathspecs use `':(glob)**/<dir>/**'`, so nested trees are scanned. `**/` also
matches the repo root. A command that should print nothing passes on empty
output. `xargs` exits 123 when a batch matches nothing, so gate on output,
never on exit code. The second `xargs -r grep` stage reads newline-separated
names from `grep -l` and splits on blanks, so it breaks on paths with spaces.
No tracked telemetry path has one. Inside table cells `\|` is the Markdown
escape for `|`, so copy commands from the rendered view: rendered `|` is
alternation and rendered `\|` is a literal pipe.

Rows marked **[lift]** call `checks/*.py`, `promtool`, `pint`, `sloth` or
`duckdb`. None of these exists in a fleet repo or on the research host
(2026-12-04; `burn_lint.py` also fails without PyYAML). Those rows cannot run
until the scripts are lifted (see "Artifacts to lift") and the tools are
pinned in CI. Each **[lift]** CI step starts with `command -v <tool> || exit 1`,
so a missing tool fails loudly and does not pass silently.

### TEL-MET: metric sets, temporality, histograms, definitions

| ID | Rule | Rationale (failure prevented) | Verification | Severity |
|---|---|---|---|---|
| TEL-MET-01 | Before adding an instrument, write the metric-set row. Each row states the use case and method (RED+USE, per-invocation record, pipeline SLIs, DORA), the question, name, instrument, unit, dimensions with value counts (`TEL-SIG-04`), temporality, bucket set, the source signal, and whether the metric is new or derivable from records already emitted. | Prevents RED applied to a CLI, and dashboards built on data nobody emits. | Review: the tool's telemetry doc has a table whose header contains `Question`, `Source` and `New/derived`, in any column position: `git ls-files -z '*.md' \| xargs -0 -r grep -lsE '^\\|.*Question.*\\|.*Source.*\\|.*New/derived'` lists it. The catalogue tables below carry the source in `Temporality` (`derived` = from records or spans) and `Run in`. They gain explicit `Source` and `New/derived` columns when lifted to `metric-sets.md`. | SHOULD |
| TEL-MET-02 | One duration histogram per operation family carries count, error ratio and latency. Error ratio is `error.type` on that histogram (`TEL-ATTR-08`). Never add a counter, SDK or Collector `count` connector, that counts what the histogram's `_count` already counts. | Duplicate counters drift apart and double the series. A histogram without `error.type` forces a second counter (grim recipe). | `git ls-files -z '*.md' '*.y*ml' \| xargs -0 -r grep -lsE 'signal_to_metrics\|connectors:' \| xargs -r grep -nsE "^ *(- +name: *[\"']?)?[a-z0-9_.]+\.(invocations\|errors\|count\|total)[\"']?:? *$"` prints nothing. It catches the key form and the `- name:` form. Live: 2 hits in grimoire (`telemetry.md:461,467`, the violation under "Applied to the fleet"). Review: every derived duration histogram lists `error.type`. | SHOULD |
| TEL-MET-03 | Where a process keeps an in-process meter (`TEL-SIG-02` allows it for services and batch jobs), choose temporality by lifetime. Use cumulative for a long-running service. Use delta for batch jobs, task-scoped agent runs and per-run exporters. Put a Collector `delta_to_cumulative` processor in front of any Prometheus target. Never depend on Prometheus `otlp-native-delta-ingestion` ("very early stage", as of 2026-12). | A cumulative stream from a process that exits is a single point from zero. Native delta ingestion is experimental. | `git ls-files -z -- . ':!*.md' \| xargs -0 -r grep -nsE 'otlp-native-delta-ingestion'` prints nothing (covers scripts, units, Dockerfiles and code). Review: `git ls-files -z -- . ':!*.md' \| xargs -0 -r grep -nsE 'OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE'` shows `delta` for batch and agent launchers. 0 hits in the fleet: no meter exists yet. | SHOULD |
| TEL-MET-04 | Choose histogram boundaries per use case. Use `B_fast` (0.005 to 120 s) for CLI, library and dependency calls, `B_long` (1 s to 8 h) for CI jobs, builds, batch and agent tasks, and `B_queue` (0.5 s to 1 h) for waits. Use base-2 exponential at scale 3 only when every hop to the query engine keeps it. Never apply the HTTP advised set or the SDK default (unitless 0 to 10000) to a duration that can exceed 10 s. | Measured: the HTTP set reports CI p50 and p95 as 10.0 s against a true 43.0 s and 508.5 s; scale 3 errs about 4.3 % ([metric-sets §4](telemetry-analysis/metric-sets.md)). | Review-gated, no pass criterion: `git ls-files -z '*.md' '*.y*ml' '*.rs' '*.py' '*.ts' '*.go' '*.cs' \| xargs -0 -r grep -nsE 'ExplicitBucket\|explicit_bucket_boundaries\|with_boundaries\|boundaries *[:=]\|buckets: *\['` lists every declaration. For each hit, the top boundary is at least the table's maximum expected duration. | MUST (review) |
| TEL-MET-05 | Every threshold used by an SLO, alert or ratio panel (`le="X"`) is an explicit bucket boundary of that histogram. | A missing boundary returns an empty series (the panel or SLO shows no data), or interpolates silently (11.0 s against an exact 9.767 s). | Review: `git ls-files -z ':(glob)**/dashboards/**' ':(glob)**/rules/**' ':(glob)**/slo/**' \| xargs -0 -r grep -ohsE 'le=~?\\?"[0-9.]+' \| sort -u` lists every threshold, including regex matchers. Diff it against the metric-set row's bucket list. | MUST (review) |
| TEL-MET-06 | A batch job or scheduled pipeline exports its last-success Unix timestamp as a gauge, plus run duration, items by result, and the timestamp of its newest output. It exports timestamps, never ages, and is watched by `TEL-DASH-10`. The metric-set doc lists every batch job. | "The key metric of a batch job is the last time it succeeded" ([Prometheus](https://prometheus.io/docs/practices/instrumentation/)). An age frozen at export time is wrong at query time. | Review, list diff: compare `git ls-files -z \| xargs -0 -r grep -lsE 'last_success'` with the batch-job list in the metric-set doc. A job with no file is a miss. Ages: `git ls-files -z '*.rs' '*.py' '*.go' '*.ts' '*.y*ml' \| xargs -0 -r grep -nsE '[._]age(_seconds)?\b'` hits only values recomputed at query or scrape time. | SHOULD |
| TEL-MET-07 | Compute CI measures from the provider's job and attempt rows. Queue time is `started_at - created_at` over jobs with `conclusion IN ('success','failure')` only. Key runs by (run id, attempt) and jobs by (run id, attempt, job name). Never count raw rows of `filter=all`, and never take a failure rate from `filter=latest`. | Measured on 431 runs: skipped jobs carry negative durations; `all` multiplied 44 rerun runs into 79 failed rows; `latest` hid 27 of 111 first-attempt failures. | `git ls-files -z '*.sql' '*.py' \| xargs -0 -r grep -lsE 'created_at' \| xargs -r grep -LiE "conclusion *in *\( *['\"]success['\"] *, *['\"]failure['\"] *\)"` prints nothing. It accepts any case, spacing and quote style. `git ls-files -z '*.sql' \| xargs -0 -r grep -nsiE 'group by[^;]*run_id' \| grep -viE 'attempt'` prints nothing. Multi-line `GROUP BY` clauses stay a review item. | MUST |
| TEL-MET-08 | Every CI ratio names its denominator in its name: `rerun_rate_runs`, `retry_load_attempts`, `first_attempt_failure_rate`, `flake_cured_runs_share`, `first_failure_cure_share`. Flake is attempt-1 failure followed by final success on the same revision, keyed by run id, and reported as a lower bound. Attempt never appears on metrics (`TEL-CI-09`, `TEL-SIG-03`). First-attempt rates come from records or spans keyed by (run id, attempt) (Q07, M5; C4). | The same data gave 10.2 %, 14.8 %, 25 % and 65 %. An unnamed denominator makes every comparison wrong. | `git ls-files -z '*.sql' ':(glob)**/dashboards/**' ':(glob)**/rules/**' \| xargs -0 -r grep -ohsEi '[a-z_]*(flake\|rerun\|retry\|cure)[a-z_]*(rate\|ratio\|pct\|share)[a-z_]*' \| grep -vE '_(runs\|attempts\|failures?)(_\|$)\|rate_limit'` prints nothing. Checked: the five names above pass, and `flake_ratio` and `cure_share` are printed. | SHOULD |
| TEL-MET-09 | Use GenAI metric names from one pinned `semantic-conventions-genai` release (v0.1.0, 2026-11-21, every metric `development`, as of 2026-12). State that version in the metric table and in every dashboard description that queries `gen_ai_`. In-process agents emit `gen_ai.invoke_agent.duration`; clients of a remote agent emit `gen_ai.client.invoke_agent.duration`. Never write `gen_ai.client.token.usage` or `gen_ai.token.type`. Cost per task and turn latency are query-time derivations (token counters joined to a dated price table; spans). Never invent a `gen_ai.*cost*` or `gen_ai.*turn*` name. | v0.1.0 removed and renamed the token and duration metrics. No GenAI cost or turn metric exists (`grep -i cost` over both model YAMLs: no hit). | `git ls-files -z -- . ':!*.md' \| xargs -0 -r grep -nsE 'gen_ai[._]client[._]token[._]usage\|gen_ai\.token\.type\|gen_ai[a-z_.]*[._](cost\|turn)([._]\|$\|[^a-z])'` prints nothing. Markdown is excluded because research docs quote the banned names. Checked: `gen_ai.return_value` passes and `gen_ai.agent.turn.duration` is flagged. `git ls-files -z ':(glob)**/dashboards/**/*.json' \| xargs -0 -r grep -ls 'gen_ai_' \| xargs -r grep -L 'semantic-conventions-genai v'` prints nothing. | MUST |
| TEL-MET-10 | Label every usage-analytics result "opted-in cohort". Never claim totals, installs, market share, adoption of the whole user base, "nobody uses X" from absence, causes, trends across a change of consent default or wording, or anything about offline hosts. Public adoption claims route to `MKT-MEAS-14`. | Users who opt out never appear; counters show that something happens, not why ([Cox](https://research.swtch.com/telemetry-uses)). | Heuristic, scoped to usage reports, because a repo-wide grep was all noise (ocx 4, lore 21 hits, none usage reports): `git ls-files -z ':(glob)**/usage*/**/*.md' ':(glob)**/dashboards/**' \| xargs -0 -r grep -nsiE '(all\|total) users\|market share\|nobody uses'` prints nothing. `git ls-files -z ':(glob)**/usage*/**/*.md' \| xargs -0 -r grep -LsiE 'opted-in'` prints nothing. | CONSIDER |

### TEL-QRY: querying exported telemetry

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| TEL-QRY-01 | Climb the storage ladder only on a named trigger. Rung 1 is files plus an SQL engine (Collector file exporter JSONL read by DuckDB). Rung 2 adds a Prometheus/Loki/Tempo-class backend at the first alert rule or the first live dashboard shared by a team. Rung 3 moves the SQL path to Parquet when history exceeds days or a second reader appears, and to a column store (ClickHouse/ClickStack) for many concurrent users or retention in months. Keep the SQL rung for regression, flake, critical-path and manifest questions at every rung. Never run `grafana/otel-lgtm` as a production backend. | Only SQL answered Q04, Q06, Q07, Q10 and Q12. The first limit measured was the 100 MB per-file cap, not volume. The otel-lgtm README limits it to "development, demo, and testing". | Review against the trigger table under "Storage ladder". `git ls-files -z -- . ':!*.md' \| xargs -0 -r grep -ls 'grafana/otel-lgtm' \| grep -vE '(^\|/)(dev\|test\|tests\|docs)/'` prints nothing. | SHOULD |
| TEL-QRY-02 | Read Collector JSON with `read_json(..., format='newline_delimited', maximum_object_size=134217728, columns={...})`, where the explicit schema pins the three container levels and ends at `JSON[]`. Never auto-detect OTLP JSON (`read_json_auto`, `read_ndjson` without `columns`, `auto_detect=true`). | Auto-detect fails (`Could not find key "traceId" in struct`) once one optional field is absent. The default object cap is 16 MiB, and one line is one batch. | `git ls-files -z '*.sql' \| xargs -0 -r grep -nsE 'read_json_auto\(\|auto_detect *= *true'` prints nothing. `git ls-files -z '*.sql' \| xargs -0 -r grep -lsE 'read_(nd)?json\(' \| xargs -r grep -LE 'columns *='` prints nothing; the same with `maximum_object_size`. The check works per file: keep one `read_json` per views file, or per-call precision needs the lint. | MUST |
| TEL-QRY-03 | Prefix every dotted path given to `json_extract`, `json_extract_string` or `->`/`->>` path syntax with `$.`. Keep a bare string only for one literal key that contains dots (`attrs->>'cicd.pipeline.run.id'`), and mark that line with a trailing `-- literal-key` comment. | `json_extract(x,'histogram.aggregationTemporality')` returned NULL silently and emptied two views. | `git ls-files -z '*.sql' \| xargs -0 -r grep -nsE "json_extract(_string)?\(.*, *'[A-Za-z][A-Za-z0-9_]*\.[A-Za-z]\|->>?'[A-Za-z][A-Za-z0-9_]*\.[A-Za-z]" \| grep -v 'literal-key'` prints nothing. It covers a comma inside the first argument and the arrow forms. | MUST |
| TEL-QRY-04 | Use the DuckDB `otlp` extension's `read_otlp_*` only on files of at most 100 MB, set the file exporter's `rotation.max_megabytes` to 64 or less wherever the extension reads, and pin the extension's DuckDB version. The binary repository serves builds for 1.4.1 to 2.0.1 (measured); the docs matrix lists 1.5.5 to 2.0.1 (as of 2026-12). Above the cap, use `TEL-QRY-02`. | Reproduced: `File ... is too large (125721518 bytes). Maximum supported size is 100MB.` Documented: "File reads are capped at 100 MB each". The exporter rotates at 100 MB by default, so files sit exactly at the cap. | Only where `git ls-files -z '*.sql' \| xargs -0 -r grep -ls 'read_otlp_'` prints a file: `git ls-files -z '*.y*ml' \| xargs -0 -r grep -lsE '^ *file(/[A-Za-z0-9_-]+)?: *$\|fileexporter' \| xargs -r grep -L 'max_megabytes'` prints nothing. It skips `file:` keys that are not exporters, such as a workflow `file: docker/...` value. | MUST |
| TEL-QRY-05 | Deduplicate spans on `(trace_id, span_id)` before any count, sum or percentile. Only the duplicate check reads the raw view. Records use the `TEL-RUN-12` dedup key. | One retried batch turned 762 distinct spans into 782 rows. | `git ls-files -z '*.sql' \| xargs -0 -r grep -lns 'spans_raw' \| grep -vE '(^\|/)(views[^/]*\|q[0-9]+-dup[^/]*)\.sql$'` prints nothing. Adjust the allowlist to the lifted file names. | MUST |
| TEL-QRY-06 | Group reruns by run id, never by trace id. Each attempt is its own trace with a link (`TEL-CI-01`). | Grouping by trace id counts every rerun as an independent run, so flake reads zero. | `git ls-files -z '*.sql' \| xargs -0 -r grep -lsiE 'rerun\|flake' \| xargs -r grep -nsiE 'group by[^;]*trace_id'` prints nothing. Single-line clauses only; a multi-line `GROUP BY` is a review item. | MUST |
| TEL-QRY-07 | Label every percentile with its provenance: "exact" from records or spans (`quantile_cont`, LogQL `unwrap`, TraceQL `duration`), "interpolated" from buckets (`histogram_quantile`, Q11). Report no p95 from fewer than 10 samples. | Measured: `package pull` p95 9.767 s exact against 11.0 s from buckets. | `git ls-files -z '*.sql' \| xargs -0 -r grep -ls 'quantile_cont' \| xargs -r grep -LiE 'having +count\(\*\) *>= *10\|having +n *>= *10'` prints nothing. It matches either case and skips `min >= 10`. Review: legends of `histogram_quantile` panels say "buckets". | SHOULD |
| TEL-QRY-08 | On metrics that come from short-lived processes, never use a bare instant selector. Read since-start totals with `last_over_time(x[w])`. Treat `increase()` over a window as approximate, because it misses each series' first sample. Take exact counts from records. | Measured: the instant selector was empty 5 minutes after the last sample; `increase` gave 148.9 against a true 162. | `git ls-files -z '*.promql' ':(glob)**/dashboards/**' ':(glob)**/rules/**' \| xargs -0 -r grep -nsE '(ocx\|grim\|cli)_[a-z_]+_(count\|total)\b' \| grep -vE '\[\|last_over_time'` prints nothing (adapt the prefix to the tool). It catches `sum(x)`, plain selectors and JSON lines; docs are not scanned. | MUST |
| TEL-QRY-09 | Promote `service.version` and `deployment.environment.name` to labels at the OTLP receiver (Prometheus `promote_resource_attributes`) instead of joining `target_info`. Never join `target_info` on `job` for a tool whose metrics carry no `service.instance.id`, which `TEL-SIG-03` forbids for short-lived processes. `info()` needs `--enable-feature=promql-experimental-functions` (as of 2026-12). | Measured: HTTP 422 `found duplicate series for the match group {job="grim"}`; `info()` without the flag fails with `function "info" is not enabled`. | `git ls-files -z '*.promql' ':(glob)**/dashboards/**' ':(glob)**/rules/**' \| xargs -0 -r grep -ns 'target_info' \| grep -vE 'service_instance_id\|service\.instance\.id'` prints nothing. | MUST |
| TEL-QRY-10 | In LogQL, select OTLP events with a structured-metadata presence filter (`\| sh_ocx_command_name != ""`), never by event name. Compute ratios with `/ on () group_left`, never `scalar()`. Compute weighted means as `sum(sum_over_time(...)) / sum(count_over_time(...))`. | Measured in the rig, with no doc source: on Loki 3.7.10 (otel-lgtm 0.41.2) `eventName` was absent from structured metadata and the body was empty. The Loki OTLP page puts every LogRecord field except body and timestamps into structured metadata, which implies `eventName` is kept. Repro: `logcli query '{service_name="ocx"} \| event_name != ""'` against the recipes stack (`$S/query-recipes/run-stack.sh`); an empty result confirms the drop. `scalar()` was a parse error. `avg_over_time` returned 68 series. | `git ls-files -z '*.logql' \| xargs -0 -r grep -nsiE '\{ *event_?name *=\|scalar\(count_over_time'` prints nothing. **[lift]** LogQL in Markdown fences is checked by a lint, never by a grep over `*.md` (ocx 25, lore 18 hits, all GitHub Actions `event_name`). | SHOULD |
| TEL-QRY-11 | Ship a query recipe only with its fixture input, the exact command, the engine version and the observed output. CI re-runs every shipped recipe on the fixture and diffs it against the golden output, and does so again on every engine or Collector upgrade. | 4 of 12 recipes failed on first run (`Cannot mix aggregates`, an ambiguous column, `UNNEST` in `GROUP BY`, a silent NULL). The file exporter is Alpha and its field names may change. | `git ls-files -z ':(glob)**/queries/*.sql' \| xargs -0 -r -n1 sh -c 'e=$(dirname "$0")/expected/$(basename "$0" .sql).txt; head -n1 "$e" 2>/dev/null \| grep -qE "^-- duckdb [0-9]" \|\| echo "$0"'` prints nothing: every recipe has a sibling golden with a version header. **[lift]** The lifted runner (`run-duck.sh`, given a golden mode) diffs each output below the header against `expected/`. | MUST |

### TEL-DASH: dashboards as code, alerts, SLOs

Old lint labels in the scratch scripts map as follows: `dashboard_lint.py`
TEL-DASH-1 and -2 become TEL-DASH-03, -3 and -7 become TEL-DASH-02, -4 and
-5 become TEL-DASH-04, and -6 stays a lint row documented in the reference
skill (TEL-DASH-05 dropped). In `burn_lint.py`, TEL-ALERT-1 and -2 become
TEL-DASH-08, -3 becomes TEL-DASH-11, and -4 becomes TEL-DASH-09.

| ID | Rule | Rationale | Verification | Severity |
|---|---|---|---|---|
| TEL-DASH-01 | Ship dashboards as Classic JSON rendered from a committed data spec by a generator (Grafana 13.x). Set `schemaVersion` to the value the pinned Grafana writes on export: the generator writes 41, which 13.3.1 accepted. This is measured, not documented: the docs show 42 in the v1 resource example (as of 2026-12). Emit the v2 resource only as a second render, for teams on the resource APIs or Git Sync. Never hand-edit the JSON. Never author in Jsonnet or grafonnet. | Classic was the only format all three ingresses accepted on 13.3.1: UI Import refused v2 with HTTP 400, and the v2 API returned 201 for a dangling reference, an unknown plugin and an unknown unit (`$S/dashboards-and-alerts/grafana-route-negatives.log`). Hand-edited JSON churns `id`, `version` and `gridPos`. Grafonnet is "not officially supported" ([as-code](https://grafana.com/docs/grafana/latest/as-code/)). | **[lift]** CI runs the generator, then `git diff --exit-code` on the rendered dashboards directory. `git ls-files -z ':(glob)**/*.jsonnet' ':(glob)**/*.libsonnet'` prints nothing (0 hits in 5 repos). | MUST |
| TEL-DASH-02 | Make the data source a dashboard variable (`$ds`) and reference it from every panel and query. Never write a datasource uid and never leave an exported `${DS_*}` input. | The same file then loads in any Grafana. Exports carry `__inputs` and hard-coded uids. | **[lift]** `python3 checks/dashboard_lint.py` over every tracked dashboard JSON exits 0 (old rows 3 and 7). | MUST |
| TEL-DASH-03 | Give every panel a unit (`percentunit` for ratios, `s` for durations) and a `description` that states the one question the panel answers. | A unitless ratio reads `0.043` for 4.3 %. A panel with no question has no owner and rots. | **[lift]** `dashboard_lint.py` (old rows 1 and 2). It requires `percentunit` when the expression is a ratio, after the fix under "Artifacts to lift". Review: each description is one question (ends with `?`). | MUST |
| TEL-DASH-04 | Take quantiles only as `histogram_quantile(q, sum by (le, ...) (rate(x_bucket[...])))`. Without `le` the quantile is undefined, and an aggregate over quantiles is meaningless. | Copied single-series examples drop `sum by (le)`. Agents average quantiles (rank 4 under "AI-agent failure modes"). | `git ls-files -z ':(glob)**/dashboards/**' ':(glob)**/rules/**' \| xargs -0 -r grep -nsE '(avg\|sum\|min\|max\|quantile)(_over_time)?( +(by\|without) *\([^)]*\))? *\( *([0-9.]+ *, *)?histogram_quantile'` prints nothing (checked: 5 of 5 fixture violations, including nested dirs). **[lift]** `dashboard_lint.py` (old rows 4 and 5) after the `le` fix. | MUST |
| TEL-DASH-05 | *Dropped 2026-12-04 (ID kept as a gap).* `$__rate_interval` in panels is standard Grafana practice, not a project rule. It moves to `telemetry-dashboards-reference/dashboards.md` and stays a `dashboard_lint.py` row (old row 6). | n/a | n/a | n/a |
| TEL-DASH-06 | Before merge, load every dashboard into a throwaway backend fed by the fixture generator, and run every panel and variable query through `POST /api/ds/query`. Fail on any empty or error result. | Grafana v2 accepted a dangling element reference, an unknown plugin, an unknown unit and an unknown field with HTTP 201. Measured: 49 of 49 queries ok through Classic, v1 and v2; 32 of 32 through file provisioning. | **[lift]**, needs a live Grafana: `python3 checks/verify_dashboards.py` prints `ok N not-ok 0`, where N equals the panel plus variable count of the spec. It exits non-zero on N = 0, so an empty load cannot pass. | SHOULD |
| TEL-DASH-07 | If the Grafana Foundation SDK is used, pin it exactly (`grafana-foundation-sdk==0.0.22` as of 2026-12) and set the datasource variable on every query. | An unpinned `pip install` resolved to the epoch-versioned Grafana 10.1.0 bindings, which have no v2 builders. The SDK's `QueryV2` emitted no datasource reference. | `git ls-files -z ':(glob)**/*requirements*.txt' ':(glob)**/pyproject.toml' ':(glob)**/package.json' ':(glob)**/go.mod' \| xargs -0 -r grep -nsE 'grafana-foundation-sdk' \| grep -vE '==\|"[0-9]\|[ ]v[0-9]'` prints nothing. It accepts an exact Go `v0.0.x` and scans nested packages. | MUST |
| TEL-DASH-08 | A burn-rate alert joins a long and a short window with `and`, and sets no `for:`. | SRE Workbook: duration "does not scale with the severity of the incident", and "if the metric even momentarily returns to a level within SLO, the duration timer resets". With a 10-minute `for`, "a series of 100% error spikes lasting 5 minutes every 10 minutes never triggers an alert" ([alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)). | **[lift]** `pint --offline --config pint.hcl lint` over the rule files, with `rule/for` `max = "1s"` on `.*Burn.*`. Use `"1s"`, not `"0s"`: on pint v0.90.0, `"0s"` gave no finding. That is measured, not documented; the pint doc says only "If not set maximum `for` duration won't be enforced". **[lift]** `checks/burn_lint.py` (old rows 1 and 2). Stdlib review fallback: `git ls-files -z ':(glob)**/rules/**/*.yml' \| xargs -0 -r grep -nsE -A8 'alert: *[A-Za-z]*Burn' \| grep -E '^[^ ]*-? *for:'` prints nothing. | MUST |
| TEL-DASH-09 | A hand-written ratio alert for CI, batch, CLI or build carries a minimum-volume guard (`... and <runs>:increase6h >= 20`). Every scheduled job and pipeline also has a staleness or absence alert besides its failure alert. | Two failures and one success make a 67 % ratio. The guard kept it silent in the unit test. A failure alert says nothing when nothing runs. The Workbook gives no low-traffic recipe, so this is a project decision, tested. | Review: `git ls-files -z ':(glob)**/rules/**/*.yml' \| xargs -0 -r cat \| grep -cE 'alert: *[A-Za-z]*(Stale\|Silent\|Absent)'` prints one total. That total is at least the number of jobs in the metric-set doc's batch-job list (`TEL-MET-06`). **[lift]** `burn_lint.py` (old row 4) checks the volume guard. | SHOULD |
| TEL-DASH-10 | Compute last-success staleness as `time() - max by (job) (last_over_time(<ns>_job_last_success_timestamp_seconds[7d]))`, never on the raw gauge. | A pushed gauge vanishes after the 5-minute staleness lookback, so `time() - gauge` returns nothing and never fires. Measured: a gauge silent for 30 h fired only in the `last_over_time` form. | `git ls-files -z ':(glob)**/rules/**/*.yml' \| xargs -0 -r grep -nsE 'time\(\) *-[^>]*(timestamp\|last_success)' \| grep -v last_over_time` prints nothing. It catches the `max by (job)` form that the old pattern missed. A multi-line `expr` needs the `TEL-DASH-13` test. | MUST |
| TEL-DASH-11 | Use `severity: page` only for user-facing service SLOs, and `ticket` for everything else. Give every alert `summary` and `runbook_question` annotations. | CI, batch, CLI, build and agent signals do not need a 3 a.m. human. The runbook question is what the responder must answer first. | `git ls-files -z ':(glob)**/rules/**/*.yml' \| xargs -0 -r grep -ls 'severity: page' \| grep -v 'rules/generated/'` prints nothing. **[lift]** pint `alerts/annotation` and `rule/label` blocks (`pint-offline.hcl`); `burn_lint.py` requires `runbook_question` after the fix under "Artifacts to lift". | SHOULD |
| TEL-DASH-12 | Every rule file passes `promtool check rules --lint=all --lint-fatal` and `pint lint` with the policy config. CI also runs pint on a seeded violating fixture and requires it to fail. | promtool accepted an alert with `for: 5m` and no labels or annotations. Measured on pint v0.90.0, not documented: `max = "0s"` and `name = "/regex/"` produced no finding, so a config can look strict and check nothing (`$S/dashboards-and-alerts/pint-neg-for.log` shows the working `"1s"` form). The seeded negative is the real gate. | **[lift]** Preflight `command -v promtool pint \|\| exit 1`. Then `promtool check rules --lint=all --lint-fatal` over the rule files exits 0, `pint --offline --config pint.hcl lint` shows no Bug, and `pint ... lint checks/fixtures/neg*.rules.yml` exits non-zero. No grep fallback exists. | MUST |
| TEL-DASH-13 | Give every hand-written alert a `promtool test rules` case, including a low-traffic input and a series that ends early. | Staleness and volume-guard behaviour are provable only by test. All three cases passed in the rig (`promtool-test.log`: `SUCCESS`). | Review: `git ls-files -z ':(glob)**/tests.yml' ':(glob)**/*.rules.test.yml' \| xargs -0 -r grep -c 'alertname:'` is at least `git ls-files -z ':(glob)**/rules/**/*.yml' ':(exclude,glob)**/generated/**' \| xargs -0 -r cat \| grep -cE '^ *- alert:'`. **[lift]** `promtool test rules` on those test files exits 0. | SHOULD |
| TEL-DASH-14 | Write SLOs as Sloth specs, with the objective defined only there. Generate the rules and keep them reproducible. Build the SLO panels over `slo:*` series in the same dashboard spec. Do not panel `slo:period_error_budget_remaining:ratio` until the SLO period has full history. | One spec produced 34 rules with the Workbook multipliers and no `for:`. With 55 minutes of history the budget read `-6.2`. Sloth generates no dashboard. | **[lift]** Preflight `command -v sloth \|\| exit 1`, then run from `$(git rev-parse --show-toplevel)`: `sloth validate -i slo/` exits 0; `sloth generate -i slo/ -o rules/generated/` then `git diff --exit-code rules/generated/`. | SHOULD |

### Rule placement and the `telemetry-dashboards` decision

The map ships `telemetry-dashboards` only with at least ten rows that carry a
lint command. The count is strict: a row counts only if a command passes or
fails with no human step. Tool availability is ignored, because every
**[lift]** row runs once lifted.

- TEL-DASH, 9 strict: 01 (render+diff, jsonnet grep), 02 (lint), 04 (grep +
  lint), 07, 10 (grep), 08 (pint), 11 (grep), 12 (promtool, pint, seeded
  negative), 14 (sloth+diff). Not counted: 03 (description is review), 06
  (needs a live backend), 09 and 13 (count against a list or second count),
  05 (dropped).
- TEL-QRY, 11 strict: 01 to 11. 01's grep and 07's grep gate on output; the
  review halves are extra.
- Total 20 ≥ 10. Under the reviewer's stricter reading it is at least 18.
  **Decision unchanged: ship `rules/telemetry-dashboards.md`** carrying
  TEL-DASH and TEL-QRY, loading on `dashboards/**`, `**/*.rules.y*ml`,
  `slo/**`, `**/queries/**/*.sql`, `**/*.promql`, `**/*.logql`, with depth in
  `skills/telemetry-dashboards-reference/` (`dashboards.md`, `alerts.md`,
  `queries.md`, `checks/`).
- TEL-MET rows go into `telemetry-quality`. They bind where instruments are
  written, which is the paths that rule already loads on. Depth lives in
  `telemetry-quality-reference/metrics.md`, and the nine catalogue tables
  below go into `telemetry-analyze/references/metric-sets.md`, with explicit
  `Source` and `New/derived` columns (`TEL-MET-01`).

### Dated facts

| Fact | Value | URL | Source date |
|---|---|---|---|
| HTTP server/client request duration | Stable, `s`, advised buckets 0.005 to 10 s | https://opentelemetry.io/docs/specs/semconv/http/http-metrics/ | fetched 2026-12-04 |
| CI/CD metrics | `cicd.pipeline.run.duration`, `.active`, `.errors`, `cicd.worker.count`, `cicd.system.errors`: Release Candidate; no queue, retry or attempt metric or attribute | https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ | fetched 2026-12-04 |
| Process metrics | page banner Development, most metrics Release Candidate | https://opentelemetry.io/docs/specs/semconv/system/process-metrics/ | fetched 2026-12-04 |
| GenAI conventions | standalone repo, v0.1.0, all metrics `development`; `gen_ai.client.token.usage` removed | https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0 | 2026-11-21 |
| DORA | five metrics (rework rate added, MTTR replaced by failed deployment recovery time) | https://dora.dev/guides/dora-metrics/ | page updated 2026-01-05 |
| Prometheus native histograms | stable from v3.8.0; scrape needs `scrape_native_histograms` from v3.9 | https://prometheus.io/docs/specs/native_histograms/ | fetched 2026-12-04 |
| Prometheus delta ingestion | `otlp-native-delta-ingestion` "very early stage"; `otlp-deltatocumulative` separate flag | https://prometheus.io/docs/prometheus/latest/feature_flags/ | fetched 2026-12-04 |
| Prometheus `info()` | behind `promql-experimental-functions` (3.16.0) | https://prometheus.io/docs/guides/opentelemetry/ | measured 2026-12-04 |
| Collector file exporter | Alpha; one JSON line per batch; rotation default 100 MB | https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/fileexporter | fetched 2026-12-04 |
| Collector component names | 0.166.0 logged `"otlphttp" alias is deprecated; use "otlp_http" instead`. The rig used `delta_to_cumulative`, but no deprecation of `deltatocumulative` is evidenced. | measured in rig, no doc source (the v0.166.0 core release page does not mention it; the contrib changelog was not checked); [query-recipes §1](telemetry-analysis/query-recipes.md) | measured 2026-12-04 |
| DuckDB `otlp` extension | Docs matrix: 1.5.5, 1.5.6, 2.0.0, 2.0.1 (non-EOL releases only). The binary repository serves 1.4.1 to 2.0.1 (HTTP HEAD 200, measured; 1.4.0 and 1.3.2 return 404). Documented: "File reads are capped at 100 MB each". Transport: the page is inconsistent (`transport := 'grpc'` against "HTTP-only — no gRPC"). Rig: a gRPC listener ingested logs and metrics, one transport per listener (`$S/query-recipes/grpc-probe.out`). | https://duckdb.org/community_extensions/extensions/otlp | fetched and measured 2026-12-04 |
| DuckDB JSON | `maximum_object_size` default 16777216 (documented). On 2.0.1, `x -> ...` fails with `Deprecated lambda arrow (->) detected`; use `lambda x:` (measured in rig, no doc source checked). | https://duckdb.org/docs/2.0/data/json/loading_json.html (object size only) | fetched and measured 2026-12-04 |
| Loki | 3.7.10 (otel-lgtm 0.41.2): `eventName` not found as structured metadata, and the body was empty (measured in rig, no doc source). The docs say every LogRecord field except body and timestamps becomes structured metadata, which implies `eventName` is kept. Repro in `TEL-QRY-10`. | https://grafana.com/docs/loki/latest/send-data/otel/ | measured 2026-12-04 |
| Tempo | 3.1.1 in otel-lgtm 0.41.2: back-dated spans unsearchable for about 15 min; TraceQL metrics returned HTTP 500 | https://grafana.com/docs/tempo/latest/operations/traceql-metrics/ | measured 2026-12-04 |
| Grafana dashboards | Measured on 13.3.1: it served `v2`, `v2beta1`, `v2alpha1`, `v1`, `v1beta1`, `v0alpha1`. UI Import refused v2 (HTTP 400). The v2 API returned 201 for a dangling reference (`grafana-route-negatives.log`). Classic `schemaVersion` 41, as written by the generator, was accepted. That is measured, not documented: the page shows 42 in its v1 resource example and calls v2 "the current schema". Re-check the exported value on 13.3.2. | https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/ | measured 2026-12-04 |
| Grafana 13.0.0 | migration bug may lose dashboards and folders | https://grafana.com/docs/grafana/latest/whatsnew/whats-new-in-v13-0/ | 2026 |
| Grafana as code | grafonnet unsupported; Grizzly removed | https://grafana.com/docs/grafana/latest/as-code/ | fetched 2026-12-04 |
| pint `rule/for` | On v0.90.0, `max = "0s"` and `name = "/regex/"` produced no finding; `max = "1s"` flagged `for: 5m` (`pint-neg-for.log`). Measured, not documented: the doc says only "If not set maximum `for` duration won't be enforced". | https://cloudflare.github.io/pint/checks/rule/for.html | measured 2026-12-04 |
| Foundation SDK | `0.0.22` (2026-10-29), "public preview"; unpinned PyPI resolves to `10.1.0` epoch builds | https://pypi.org/pypi/grafana-foundation-sdk/json | 2026-10-29 |
| Tool versions used | Sloth v0.16.0 (2026-04-04), pint v0.90.0 (2026-11-11), Perses 0.55.1 (2026-11-02), Prometheus 3.16.0 (2026-11-05), otel-lgtm 0.41.2 (2026-11-27), Grafana 13.3.2 (2026-11-24) | GitHub release APIs (dashboards dive source 31) | 2026-12-04 |
| otel-lgtm scope | "development, demo, and testing environments" | https://github.com/grafana/docker-otel-lgtm | v0.41.2 |

## Metric sets per use case

Shared definitions for every table: `<ns>` is the owned reverse-domain prefix
(`TEL-ATTR-04`; `sh.ocx` for ocx). `error.type` is absent on success and
comes from a closed set with `_OTHER` (`TEL-ATTR-08`). Counted values include
"absent". Bucket sets (program choices, [metric-sets §4](telemetry-analysis/metric-sets.md)), in seconds:

- `B_fast` = 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 120
- `B_long` = 1, 5, 10, 30, 60, 120, 300, 600, 1200, 1800, 3600, 7200, 14400, 28800
- `B_queue` = 0.5, 1, 2, 5, 10, 30, 60, 120, 300, 600, 1800, 3600
- `HTTP+T` = HTTP advised 0.005 to 10 plus the SLO threshold
- `exp3` = base-2 exponential, scale 3, `MaxSize` 160

"Temporality" values: **derived** means Collector-derived from the record or
span (`signal_to_metrics`, `count`, `spanmetrics`; `TEL-SIG-02`), sent
cumulative to Prometheus through `delta_to_cumulative` where the connector
emits delta. The connector's output temporality is not verified (see Open
questions). **cum** = in-process cumulative, **delta** = in-process delta. "Run in" names the scratch evidence that
executed; "none" means the row is reasoned from sources only.

### CLI (wave 1; run in query-recipes and dashboards)

Per-version series: CLI-1 is 16 × 6 = 96 (`TEL-SIG-04`), multiplied by live
versions (≤ 3) through the promoted `service.version`.

| ID | Question | Metric | Instrument | Unit | Dimensions (value count) | Temporality | Buckets | Derived ratio = numerator / denominator | Run in |
|---|---|---|---|---|---|---|---|---|---|
| CLI-1 | How long do commands take, and which fail how? | `<ns>.command.duration` | Histogram | `s` | `<ns>.command.name` (≤ 16 incl. `_OTHER`), `error.type` (≤ 6) | derived | `B_fast` | error ratio = count{`error.type` present} / count; slow share = 1 − bucket{le=1} / count | Q02, Q03, Q11, P2, P2b, P3, L2, L3; dashboard CLI panels 2, 3, 7, 8 |
| CLI-2 | Does startup (and telemetry) cost user-visible time? | `<ns>.process.startup.duration` record field, histogram derived | Histogram (derived) | `s` | none | derived | `B_fast` | over-budget share = 1 − bucket{le=budget} / count | none |
| CLI-3 | Which remote calls are slow or failing? | `http.client.request.duration` (only with an SDK trace pipeline, from client spans) | Histogram | `s` | `http.request.method` (≤ 4), `server.address` (configured registries ≤ 4 + `_OTHER` = 5), `error.type` (≤ 5) | derived (`spanmetrics`) | `B_fast` | failed-call ratio = count{`error.type`} / count | none |
| CLI-4 | Do caches work? | `<ns>.cache.lookups` | Counter | `{lookup}` | `<ns>.cache.name` (≤ 4), `<ns>.cache.result` (2) | derived (`count`) | n/a | hit ratio = hit / (hit + miss) of that cache | Q08, P5, P5b, L5 |
| CLI-5 | How much data moves per command? | `<ns>.transfer.size` | Histogram | `By` | `<ns>.command.name` (≤ 16) | derived | `exp3`, or 1 KiB to 1 GiB in powers of 4 | none | none (L5b covers download time) |
| CLI-6 | Where inside a command does time go? | `<ns>.stage.duration` | Histogram | `s` | `<ns>.stage` (≤ 4: `resolve`, `download`, `extract`, `_OTHER`) | derived | `B_fast` | stage share = sum{stage} / sum(CLI-1) | L5b (download stage) |
| CLI-7 | Does it fit runner memory? | `<ns>.process.memory.peak` record field, histogram derived | Histogram (derived) | `By` | `<ns>.command.name` (≤ 16) | derived | `exp3` | none | none |
| CLI-8 | Which versions, OSes and callers (human, CI, agent) are active? | no instrument: `service.version` promoted label; OS and caller answered from records (C3) | n/a | n/a | `service.version` (≤ 3 live) | n/a | n/a | version share = commands{version} / commands (opted-in cohort, `TEL-MET-10`); CI share = CI commands / commands | Q01, Q09, P1a, P1f, P9, L1, L9 |

### CI pipeline (wave 1; run on 431 real runs, the recipes fixture and the dashboards rig)

| ID | Question | Metric | Instrument | Unit | Dimensions (value count) | Temporality | Buckets | Derived ratio = numerator / denominator | Run in |
|---|---|---|---|---|---|---|---|---|---|
| CI-1 | How long do pipelines take and how do they end? | `cicd.pipeline.run.duration` (RC) | Histogram | `s` | `cicd.pipeline.name` (≤ 8), `cicd.pipeline.result` (6) = 48; no attempt dimension (C4) | cum (server-side exporter) or derived (per-run exporter) | `B_long` | success ratio = result=success / finished runs; first-attempt failure rate comes from records keyed by (run id, attempt), never from this metric (Q07, M5; 25.75 % measured) | M3, M4; Q04, Q05; dashboard CI panels 1, 2, 5, 6, 7 |
| CI-2 | How long do jobs wait for a runner? | `<ns>.ci.job.queue.duration` | Histogram | `s` | `cicd.pipeline.name` (≤ 8), `<ns>.ci.runner.class` (≤ 4) | as CI-1 | `B_queue` | long-wait share = 1 − bucket{le=60} / count (p50 4 s, p95 32 s measured) | M3, M3b; Q04 `wait_before_s` |
| CI-3 | How long does each job take? | `<ns>.ci.job.duration` | Histogram | `s` | `cicd.pipeline.name` (≤ 8), `<ns>.ci.job.name` (job family, matrix suffix stripped, ≤ 6), result (2: success, failure) = 96 | as CI-1 | `B_long` | none; report success-only and all separately (p95 439.8 against 508.5 s) | M4, M4c; Q05, Q06 |
| CI-4 | How often are runs rerun? | `<ns>.ci.pipeline.run.retries` | Counter | `{retry}` | `cicd.pipeline.name` (≤ 8), `<ns>.ci.retry.cause` (3) | as CI-1 | n/a | `rerun_rate_runs` = runs with attempt > 1 / runs (10.21 %); `retry_load_attempts` = retry attempts / first attempts (14.8 %) | M0, M5b; Q07 |
| CI-5 | How often does a rerun cure a failure? | no instrument; exact form is a query keyed by run id | derived | `1` | n/a | n/a | n/a | `flake_cured_runs_share` = runs {attempt-1 failure, final success} / runs (6.5 %); `first_failure_cure_share` = cured / reruns after a failure (65 %); lower bound | M5c, M5d; Q07, T1, T3 |
| CI-6 | Are runners saturated? | `cicd.pipeline.run.active` {run}; `cicd.worker.count` {worker} (RC) | UpDownCounter | `{run}`, `{worker}` | `cicd.pipeline.run.state` (3) × pipeline (≤ 8); `cicd.worker.state` (3) | cum | n/a | busy share = workers{busy} / workers | dashboard CI panel 3 |
| CI-7 | What breaks in the CI system itself? | `cicd.pipeline.run.errors`, `cicd.system.errors` (RC) | Counter | `{error}` | pipeline (≤ 8) × `error.type` (≤ 5); `cicd.system.component` (3) | cum | n/a | none | dashboard CI panel 8 |
| CI-8 | Delivery performance (DORA five) | `<ns>.deploy.lead_time`, `<ns>.deploy.recovery.duration`; deploy count from `<ns>.deploy.duration` count | Histogram | `s` | `<ns>.deploy.environment` (≤ 3), `<ns>.deploy.outcome` (≤ 3) | cum or derived | `B_long` | change fail rate = failed deploys / deploys; rework rate = unplanned deploys / deploys | none |
| CI-9 | Has a scheduled pipeline run recently? | `<ns>.job.last_success.timestamp` (shared with BAT-1) | Gauge | `s` | `<ns>.job.name` (≤ 20) | last value, pushed | n/a | age = time() − last_over_time(ts[7d]) | `CiPipelineSilent`, `BatchJobStale`; promtool tests |

Delivery completeness (expected against received records, Q10, L10) is
`TEL-RUN-09`'s check, not a metric. Run id, attempt number and trace id stay
on spans and records (`TEL-CI-09`).

### Build tool (wave 1 sets; wave 2 build-bazel-cargo, build-gradle-maven and build-cmake-nix deepen it)

Bazel fields come from `$S/metric-sets/bep.proto` (`TimingMetrics.wall_time_in_ms`
:1233, `critical_path_time` :1249, `action_cache_statistics` :1124,
`actions_executed` :1086). The mapping for other tools is unverified.

| ID | Question | Metric | Instrument | Unit | Dimensions (value count) | Temporality | Buckets | Derived ratio = numerator / denominator | Run in |
|---|---|---|---|---|---|---|---|---|---|
| BLD-1 | How long does a build take, cold or warm? | `<ns>.build.duration` | Histogram | `s` | `<ns>.build.tool` (≤ 6), `<ns>.build.command` (2), result (3), `<ns>.build.warmth` (2) = 72 | derived from build trace or record | `B_long` | warm/cold p90 ratio; failure share = result=failure / builds | dashboard build panels 3, 4, 5, 7 (as `build_type`, renamed per C2) |
| BLD-2 | What bounds the build? | `<ns>.build.critical_path.duration` | Histogram | `s` | tool (≤ 6) | derived | `B_long` | parallel slack = critical path / wall time | Q04 (pipeline analogue) |
| BLD-3 | Which cache hits? | `<ns>.build.cache.requests` | Counter | `{request}` | `<ns>.build.cache.kind` (4), result (2), tool (≤ 6) = 48 | derived | n/a | hit ratio per kind = hit / (hit + miss) of that kind; never build-wide from deprecated `remote_cache_hits` (`BZL-CI-32`) | Q08 (Bazel half), T4; dashboard build panels 1, 6; `BuildCacheHitRatioLow` fired as designed |
| BLD-4 | How much work was done? | `<ns>.build.actions` | Counter | `{action}` | `<ns>.build.action.state` (2), tool (≤ 6) | derived | n/a | executed share = executed / created | none |
| BLD-5 | What parallelism was achieved? | `<ns>.build.parallelism` | Histogram | `1` | tool (≤ 6) | derived | 1, 2, 4, 8, 16, 32, 64 | cpu time / wall time, computed at export | none |
| BLD-6 | How much memory does the build host need? | `<ns>.build.memory.peak` | Histogram | `By` | tool (≤ 6) | derived | `exp3` | none | none |
| BLD-7 | What does remote caching cost on the network? | `<ns>.build.network.io` | Counter | `By` | `network.io.direction` (2) | derived | n/a | none | none |

### Batch job (wave 1; run in the dashboards rig's rules and tests)

Batch jobs keep an in-process meter (`TEL-SIG-02` exception), delta,
exported in the exit flush (`TEL-RUN-08`).

| ID | Question | Metric | Instrument | Unit | Dimensions (value count) | Temporality | Buckets | Derived ratio = numerator / denominator | Run in |
|---|---|---|---|---|---|---|---|---|---|
| BAT-1 | When did it last succeed? | `<ns>.job.last_success.timestamp` | Gauge | `s` (Unix) | `<ns>.job.name` (≤ 20) | last value, pushed | n/a | age = time() − last_over_time(ts[7d]) | `job:last_success_age:seconds` record, `BatchJobStale` and `BatchJobStaleFrequent`, promtool test 1, `slo-queries.log` |
| BAT-2 | How long did the run and each stage take? | `<ns>.job.duration`, `<ns>.job.stage.duration` | Histogram | `s` | job (≤ 20) × result (2); job (≤ 20) × `<ns>.job.stage` (≤ 5) | delta | `B_long` | none | none |
| BAT-3 | Did it cover enough input? | `<ns>.job.items` | Counter | `{item}` | job (≤ 20), `<ns>.item.result` (3) | delta | n/a | coverage = processed / (processed + failed + skipped) | none |
| BAT-4 | How fresh is the output? | `<ns>.job.output.timestamp` | Gauge | `s` (Unix) | job (≤ 20) | last value | n/a | freshness = time() − ts | none |
| BAT-5 | Were outputs valid? | `<ns>.job.validation.failures` | Counter | `{record}` | job (≤ 20), `<ns>.validation.rule` (≤ 5) | delta | n/a | correctness = 1 − failures / processed | none |
| BAT-6 | Did it retry itself into trouble? | `<ns>.job.attempts` | Counter | `{attempt}` | job (≤ 20), result (2) | delta | n/a | attempts per run = attempts / runs | none |

### Long-running service (reference set; run on synthetic data; wave 2 service-and-library deepens it)

| ID | Question | Metric | Instrument | Unit | Dimensions (value count) | Temporality | Buckets | Derived ratio = numerator / denominator | Run in |
|---|---|---|---|---|---|---|---|---|---|
| SVC-1 | Rate, errors and latency per route | `http.server.request.duration` (Stable) | Histogram | `s` | `http.request.method` (≤ 5), `http.route` (≤ 10, grouped), (`http.response.status_code`, `error.type`) jointly ≤ 12; `url.scheme` dropped by View = 600, a documented `TEL-SIG-04` waiver (C8) | cum | `HTTP+T` | 5xx ratio = 5xx / requests; latency SLI = bucket{le=0.5} / count | dashboard service panels 1-4, 6; Sloth `requests-availability` and `requests-latency` |
| SVC-2 | How many requests are in flight? | `http.server.active_requests` (Development, opt-in) | UpDownCounter | `{request}` | method (≤ 5), scheme (≤ 2) | cum | n/a | none | dashboard service panel 5 |
| SVC-3 | Is the CPU saturated? | `process.cpu.time` (RC) | Counter | `s` | `cpu.mode` (3) | cum | n/a | utilisation = rate / cores | none |
| SVC-4 | Is memory under pressure? | `process.memory.usage` (RC) | UpDownCounter | `By` | none | cum | n/a | none | none |
| SVC-5 | Are descriptors or threads running out? | `process.unix.file_descriptor.count`, `process.thread.count` (RC) | UpDownCounter | `{file_descriptor}`, `{thread}` | none | cum | n/a | fd use = count / limit | none |
| SVC-6 | Is work waiting? | `<ns>.queue.depth`, `<ns>.queue.wait.duration` | UpDownCounter; Histogram | `{item}`; `s` | `<ns>.queue.name` (≤ 5) | cum | `B_queue` | none | none |
| SVC-7 | Is a dependency the cause? | `http.client.request.duration` (Stable) | Histogram | `s` | `server.address` (closed ≤ 5), status code (≤ 8), `error.type` (≤ 5) | cum | `HTTP+T` | dependency error ratio | none |
| SVC-8 | Does it meet the SLO? | `slo:*` series generated by Sloth from SVC-1 | recording rules | `1` | `sloth_slo` | n/a | n/a | burn rate = error ratio / (1 − objective) | `slo-queries.log` (burn 7.2 and 1.9) |

### Library (reference set; no run; wave 2 service-and-library deepens it)

Inherits the host's temporality and pipeline. Emits only when the host opts
in (`CS-OBS-15`, `CS-OBS-22`, `PY-OBS-01`, `GO-OBS-02`).

| ID | Question | Metric | Instrument | Unit | Dimensions (value count) | Temporality | Buckets | Derived ratio = numerator / denominator | Run in |
|---|---|---|---|---|---|---|---|---|---|
| LIB-1 | How long do my public operations take, and how do they fail? | `<lib>.client.operation.duration` | Histogram | `s` (a shipped `ms` keeps its unit, `CS-OBS-22`) | `<lib>.operation` (≤ 10), `error.type` (≤ 6) = 60 | host's | `B_fast` | failure ratio = count{`error.type`} / count | none |
| LIB-2 | Do retries hide trouble? | `<lib>.client.operation.retries` | Counter | `{retry}` | `<lib>.operation` (≤ 10) | host's | n/a | retry share = retries / LIB-1 count | none |
| LIB-3 | Is the HTTP work healthy? | reuse `http.client.request.duration` from host instrumentation; never duplicate | n/a | n/a | n/a | n/a | n/a | n/a | none |

### Desktop app and editor extension (reference set; no run in this group; wave 2 desktop-and-agent deepens it)

Usage-telemetry rules apply (`TEL-USE-*`, `TEL-PRIV-*`). Installation id is
never a dimension. The offline rule is open (C9).

| ID | Question | Metric | Instrument | Unit | Dimensions (value count) | Temporality | Buckets | Derived ratio = numerator / denominator | Run in |
|---|---|---|---|---|---|---|---|---|---|
| DSK-1 | How fast does it start or activate? | `<ns>.app.startup.duration` | Histogram | `s` | `<ns>.app.start.type` (2) | delta | `B_fast` | none | none |
| DSK-2 | Are sessions crash-free? | `<ns>.app.sessions` | Counter | `{session}` | `<ns>.app.session.outcome` (3) | delta | n/a | crash-free = 1 − crashed / sessions | none |
| DSK-3 | Is the UI smooth? | `<ns>.app.jank.frames` | Counter | `{frame}` | `<ns>.app.screen` (≤ 10) | delta | n/a | jank share = jank frames / frames | none |
| DSK-4 | Which features are used? | `<ns>.app.feature.uses` | Counter | `{use}` | `<ns>.app.feature` (≤ 30, reviewed per release) | delta | n/a | feature share = uses{f} / sessions (opted-in cohort) | none |
| DSK-5 | How long do user operations take? | `<ns>.app.operation.duration` | Histogram | `s` | `<ns>.app.operation` (≤ 10), `error.type` (≤ 6) | delta | `B_fast` | failure ratio | none |

### AI agent (wave 1 set; run in the dashboards rig and the wave-2 stub loop; wave 2 desktop-and-agent deepens it)

All `gen_ai.*` names: GenAI v0.1.0, Development (`TEL-MET-09`).

| ID | Question | Metric | Instrument | Unit | Dimensions (value count) | Temporality | Buckets | Derived ratio = numerator / denominator | Run in |
|---|---|---|---|---|---|---|---|---|---|
| AGT-1 | Which agents drive my CLI? | no metric: caller tag on the CLI record (`TEL-USE-10`, `multiple` for comma-joined detections) | n/a | n/a | closed set (≤ 7) | n/a | n/a | agent share = agent commands / commands | Q09 (caller split pattern) |
| AGT-2 | How long does an agent invocation take? | `gen_ai.invoke_agent.duration` (in-process) or `gen_ai.client.invoke_agent.duration` (remote) (C7) | Histogram | `s` | `gen_ai.operation.name` (2), `gen_ai.agent.name` (≤ 10), `error.type` (≤ 5) = 100 | delta per task, cum for a server | `B_long` | error ratio = count{`error.type`} / count | dashboard agent panels 1-3; wave-2 `out/*/metrics.jsonl` |
| AGT-3 | How much model and tool work per invocation? | `gen_ai.invoke_agent.inference_calls`, `.tool_calls` | Histogram | `{inference_call}`, `{tool_call}` | `gen_ai.agent.name` (≤ 10) | as AGT-2 | 1, 2, 5, 10, 20, 50, 100, 200 (program choice) | none | wave-2 `out/*/metrics.jsonl` (`tool_calls`) |
| AGT-4 | Which tool is slow or failing? | `gen_ai.execute_tool.duration` | Histogram | `s` | `gen_ai.tool.name` (≤ 20, only if bounded), `error.type` (≤ 5) = 100 | as AGT-2 | `B_fast` | tool error ratio | dashboard agent panels 6, 7 |
| AGT-5 | How slow is the model? | `gen_ai.client.inference.duration`, `.time_to_first_chunk` | Histogram | `s` | `gen_ai.operation.name` (≤ 2), `gen_ai.provider.name` (≤ 2), `gen_ai.request.model` (≤ 5), `error.type` (≤ 5) = 100 | as AGT-2 | `B_fast` | none | wave-2 `out/*/metrics.jsonl` |
| AGT-6 | How many tokens (the cost driver)? | `gen_ai.client.inference.usage.input_tokens`, `.output_tokens`, `.cache_read.input_tokens`, `.cache_write.input_tokens`, `.reasoning.output_tokens` | Counter | `{token}` | `gen_ai.token.modality` (≤ 3), provider (≤ 2), model (≤ 5) = 30 | as AGT-2 | n/a | tokens per run = (input + output) / AGT-2 count (cache_read never added to input: subset relation unverified) | dashboard agent panels 4, 5; `AgentTokenSpendSpike` |
| AGT-7 | Token spread per call | `gen_ai.client.inference.operation.input_tokens`, `.output_tokens` | Histogram | `{token}` | as AGT-6 | as AGT-2 | `exp3` | none (never a cost source) | wave-2 `out/*/metrics.jsonl` |
| AGT-8 | Turn latency, prompt to answer | `<ns>.agent.turn.duration` | Histogram | `s` | `gen_ai.agent.name` (≤ 10), `<ns>.agent.turn.outcome` (≤ 4) | as AGT-2 | `B_long` | none | none |
| AGT-9 | Did the task succeed? | `<ns>.agent.task.outcome` | Counter | `{task}` | agent (≤ 10), `<ns>.task.result` (4) | as AGT-2 | n/a | task success ratio = success / tasks; cost per task = Σ AGT-6 × dated price / tasks (query only) | none |

### Test run (no run in this group; wave 2 desktop-and-agent owns it)

Per `TEL-SIG-02`, a test run keeps no in-process meter: metrics are derived
from per-attempt test spans with real timestamps (`TEL-SIG-09`). Case names
are unbounded and stay on spans. Attribute names come from the test registry
(Development), as summarised in [desktop-and-agent §2.6-2.7](telemetry-use-cases/desktop-and-agent.md).

| ID | Question | Metric | Instrument | Unit | Dimensions (value count) | Temporality | Buckets | Derived ratio = numerator / denominator | Run in |
|---|---|---|---|---|---|---|---|---|---|
| TST-1 | How long does each suite take? | `<ns>.test.suite.duration` | Histogram | `s` | `test.suite.name` (≤ 10), `test.suite.run.status` (≤ 5) | derived (`spanmetrics`) | `B_long` | none | none |
| TST-2 | How many cases pass or fail? | `<ns>.test.case.count` | Counter | `{test_case}` | `test.suite.name` (≤ 10), `test.case.result.status` (2), `<ns>.test.retry` (2) = 40 | derived (`count`) | n/a | pass ratio = pass / (pass + fail) on first attempts | none |
| TST-3 | Which tests flake? | no metric: query keyed by (suite, case, commit) across attempts and reruns | n/a | n/a | n/a | n/a | n/a | flaky share = cases with both pass and fail / executed cases | none |
| TST-4 | Did every result reach the backend? | no metric: `TEL-RUN-09` expected count from the JUnit report | n/a | n/a | n/a | n/a | n/a | landed spans / JUnit cases | none (Q10 is the pattern) |

## Query catalogue

Engines and versions: DuckDB 2.0.1 Python (extension build `003e855441`),
Prometheus 3.16.0, Loki 3.7.10, Tempo 3.1.1 (otel-lgtm 0.41.2), Collector
contrib 0.166.0. Paths relative to `$S/query-recipes/` unless stated.
"Verified" means the query ran and its output is stored. The ext/json
equality for Q01 to Q12 was re-checked for this consolidation on 2026-12-04
(golden outputs identical below the version header).

### SQL recipes (DuckDB, both variants)

| ID | Question answered | Engine | Scratch path (sql; golden ext / json) | Status |
|---|---|---|---|---|
| V-EXT | Canonical views `spans_raw`, `spans`, `logs`, `hist`, `sums` over `read_otlp_*` | DuckDB + `otlp` ext | `sql/views-ext.sql` | verified (≤ 100 MB per file) |
| V-JSON | Same views over plain `read_json` with an explicit schema | DuckDB | `sql/views-json.sql` | verified (126 MB in 4.9 s) |
| Q01 | Command count by tool version | DuckDB | `sql/q01-count-by-version.sql`; `out/q01-count-by-version.{ext,json}.txt` | verified |
| Q02 | Error rate by `error.type` | DuckDB | `sql/q02-error-rate.sql`; `out/q02-error-rate.*.txt` | verified |
| Q03 | Exact p50 and p95 per command (n ≥ 10) | DuckDB | `sql/q03-duration-percentiles.sql`; `out/q03-*.txt` | verified |
| Q04 | Critical path of one pipeline trace | DuckDB | `sql/q04-critical-path.sql`; `out/q04-*.txt` | verified; predecessor is heuristic without dependency links |
| Q05 | Slowest steps across runs | DuckDB | `sql/q05-slowest-steps.sql`; `out/q05-*.txt` | verified |
| Q06 | Step regression between two commits (IQR non-overlap, n ≥ 5) | DuckDB | `sql/q06-regression.sql`; `out/q06-*.txt` | verified; flags the +40 % step, misses the +12 % one (report `ratio` too) |
| Q07 | Rerun and flake rate by failing step | DuckDB | `sql/q07-rerun-flake.sql`; `out/q07-*.txt` | verified |
| Q08 | Cache hit against miss duration (ocx store, Bazel targets) | DuckDB | `sql/q08-cache-hit-vs-miss.sql`; `out/q08-*.txt` | verified; ocx half joins on timestamp and resource (fragile, needs `TEL-ATTR-03`) |
| Q09 | CI against human split, error rate, p50 | DuckDB | `sql/q09-ci-vs-human.sql`; `out/q09-*.txt` | verified; needs a `CASE` per tool (vocabulary split) |
| Q10 | Expected-count and duplicate check against `manifest.csv` | DuckDB | `sql/q10-expected-count.sql`; `out/q10-*.txt` | verified (found exactly the 21 withheld) |
| Q11 | p95 from delta histogram buckets (Prometheus-style interpolation) | DuckDB | `sql/q11-histogram-p95.sql`; `out/q11-*.txt` | verified (equals P3) |
| Q12 | Join CI spans to ocx records by run id and job, no trace id | DuckDB | `sql/q12-run-id-join.sql`; `out/q12-*.txt` | verified; attempt absent on the log side (`TEL-CI-06`) |
| M0-M6 | CI over the GitHub API: rerun rate, conclusions, queue, duration, attempt transitions, first-attempt against final failure, rerun lag | DuckDB | `$S/metric-sets/metrics.sql` via `run_sql.py`; output `metrics.out` | verified on 431 `astral-sh/uv` runs; job-level flake UNVERIFIED (HTTP 502 on attempt ≥ 2 job lists) |
| B1 | Bucket-set error against true percentiles | Python | `$S/metric-sets/buckets.py`; `buckets.out` | verified |
| S1-S4 | Static report: CLI invocations, error ratio, p95; version share; CI success and p90; daily runs | DuckDB | `$S/dashboards-and-alerts/static_report.py`; `static-report.html`, `static-report.log` | verified (20,900 rows, 2,275 bytes) |

### PromQL, LogQL, TraceQL (`lgtm/*.txt`, outputs `out/{promql,logql,traceql}.txt`)

| ID | Question answered | Engine | Status |
|---|---|---|---|
| P1a | Command count by version, `last_over_time(...[2h])` | PromQL | verified (162 / 374) |
| P1b | Same with `increase` | PromQL | runs; anti-pattern, undercounts (148.9) |
| P1c | Same as an instant selector | PromQL | anti-pattern, empty |
| P1d, P1d2, P1d3 | Join to `target_info` on `job` | PromQL | anti-pattern: empty, then HTTP 422 |
| P1e | `info()` enrichment | PromQL | fails without the feature flag |
| P1f | Count by promoted `service_version` | PromQL | verified, ship |
| P2, P2b | Error rate by `error.type`, overall | PromQL | verified (0.069) |
| P3, P3b | p95 and p50 per command from buckets | PromQL | verified (= Q11) |
| P5, P5b | Store hit against miss, hit ratio | PromQL | verified (0.6833) |
| P9 | CI against human | PromQL | verified |
| L1, L1b | Command count by version (ocx, grim) | LogQL | verified (= Q01) |
| L2, L2b | Error count and rate by `error.type` | LogQL | verified |
| L3, L3b | Exact p95 and p50 per command (`unwrap`) | LogQL | verified (= Q03) |
| L5, L5b | Records by `store_hit`; weighted mean download time | LogQL | verified (3.5301 s) |
| L9 | CI provider split | LogQL | verified |
| L10 | Received records per run id (expected-count received side) | LogQL | verified (sum 255) |
| T1 | Failed step spans | TraceQL search | verified (counts doubled by replay; one copy 6) |
| T2 | Steps slower than 150 s | TraceQL search | verified |
| T3 | Attempt-2 pipeline roots | TraceQL search | verified (one copy 6) |
| T4 | Bazel cache misses over 5 s | TraceQL search | verified |
| T5, T6, T7 | p50 by revision, p50 by cache hit, step error rate | TraceQL metrics | UNVERIFIED (HTTP 500 `end must be greater than start`) |
| D-panels | 37 panel and 12 variable queries of the five dashboards | PromQL via Grafana | verified 49/49 (Classic, v1, v2), 43/43 (Perses) |
| SLO | `slo:*` burn and budget series | PromQL | verified; budget negative until the period fills |

### What each engine can answer (decision input)

| Question class | SQL over files | PromQL | LogQL | TraceQL |
|---|---|---|---|---|
| Counts, error rate, version split | yes, exact | yes if label promoted; `increase` approximate | yes, exact | no |
| Percentiles | exact | interpolated | exact (`unwrap`) | exact (search); metrics UNVERIFIED |
| Critical path, regression between commits, flake | yes (Q04, Q06, Q07) | no | no | partial (finds roots and failures, cannot join attempts) |
| Join usage records to CI spans, manifest check | yes (Q10, Q12) | no | no | no |
| Live dashboard, alerting | no (static report and SQL assertion only) | yes | yes | search UI |

### Storage ladder (decision, C6)

| Rung | Store | Move up when | Evidence |
|---|---|---|---|
| 0 | Collector file exporter JSONL; `jq` | a question needs an aggregate, join or percentile | 605 requests = 605 lines |
| 1 | DuckDB over JSONL (`read_otlp_*` ≤ 100 MB per file, else `read_json`) | repeated scans exceed about 10 s (94 MB took 5.5 to 6.2 s), history beyond days, or a second reader | cap reproduced |
| 1b | Parquet (DuckDB `COPY`; `otlp2parquet` 0.8.2 not run) | as rung 3 below | scan of 80,546 rows in 4 ms |
| 2 | Prometheus/Loki/Tempo-class backend beside the SQL path | the first alert rule, or the first live dashboard a team shares; never for volume alone | P*, L*, T*; otel-lgtm is dev-only; production is hosted or operated |
| 3 | Column store (ClickHouse with the ClickStack schema) for the SQL path | several concurrent SQL users, retention in months, interactive dashboards over SQL | schema read, NOT run: threshold heuristic, CONSIDER |

The fleet sits on rung 1 today ([fleet-inventory:112](telemetry-audit/fleet-inventory.md)).

## Dashboard and alert catalogue

### Delivery route decision

| Route | When | Verified | Decision |
|---|---|---|---|
| Data spec + generator → Classic JSON (+ v2 render) | default | `specs.py` + `emit.py` rendered Classic, v1, v2; loaded via Import, resource API and provisioning; 49/49 | **ship** (`TEL-DASH-01`) |
| Grafana Foundation SDK | the team already codes in Go, TypeScript or Python | Python 0.0.22 v2 demo, 2/2 | allowed, pinned (`TEL-DASH-07`) |
| Perses (`percli`, CUE/Go DaC) | Prometheus-only shop that wants server-side validation and a small footprint | REST load 43/43; `percli lint --plugin.path` caught a bad unit; DaC build not run | alternative render (`emit_perses.py`) |
| Static DuckDB HTML report | no backend at all | 20,900 rows, 4 queries, one HTML file; cannot alert | ship as the no-backend route, paired with a CI SQL assertion |
| Grafonnet/Jsonnet, hand-written JSON, Grizzly | never | n/a | rejected |

### The five dashboards

All: `$ds` datasource variable, production default range 24 h, refresh 1 m, a
Text panel linking the runbook and naming the metric source, tags
`telemetry` plus the use case. Full PromQL per panel is in
[dashboards §5](telemetry-analysis/dashboards-and-alerts.md) and
`$S/dashboards-and-alerts/specs.py`. Names are shown after the C2 rename.

| Dashboard (uid) | Variables | Panels: title (unit, viz) | Metric set |
|---|---|---|---|
| CLI fleet usage (`tel-cli-usage`) | `$ds`, `$env`, `$command`, `$version` (`$os` removed per C3) | Invocations in range (short, stat); Error ratio (percentunit, stat, 5 %/10 %); Slow-run share > 1 s (percentunit, stat, 10 %/25 %); Version share (percentunit, bargauge); Invocations per minute by command (opm); Error ratio by command (percentunit); p95 by command (s); Latency heatmap (s). OS mix moves to the static report (Q09). | CLI-1, CLI-8 |
| CI pipeline health (`tel-ci-pipeline`) | `$ds`, `$env`, `$pipeline` | Success ratio (percentunit, stat, red < 90 %, green ≥ 95 %); Runs in range (short); Active runs (short); Seconds since last success (s, bargauge, 2 h/26 h); Runs per hour by result; Failed-run ratio by pipeline (10 %/25 %); Successful-run p50 and p90 (s); Errors by type (short) | CI-1, CI-6, CI-7, CI-9 |
| Build performance (`tel-build`) | `$ds`, `$env`, `$tool` | Cache hit ratio by tool (percentunit, red < 50 %, green ≥ 70 %); Build time by tool (s); Builds in range; Warm p90 by tool (s); Cold p90 by tool (s); Cache requests by result (reqps); Duration heatmap | BLD-1, BLD-3 |
| Service RED (`tel-service-red`) | `$ds`, `$env`, `$route` | Request rate (reqps); 5xx ratio (percentunit, 1 %/5 %); p50/p95/p99 (s); p95 by route (s); In flight (short); Latency heatmap; plus SLO panels over `slo:*` (`TEL-DASH-14`) | SVC-1, SVC-2, SVC-8 |
| AI agent (`tel-agent`) | `$ds`, `$env`, `$agent` | Runs per minute (opm); Error ratio (5 %/15 %); Run duration p50/p95 (s); Tokens per second by type; Tokens per run; Tool-call error ratio (5 %/15 %); Tool-call p95 (s); description names GenAI v0.1.0 | AGT-2, AGT-4, AGT-6 |

Thresholds are starting points from the synthetic rig. The owner sets
production values (Open questions).

### Alert rules and SLO specs that loaded

All 51 rules loaded healthy in Prometheus 3.16.0 (`rules-health.log`: 12
alerting, 39 recording). `promtool check rules --lint=all --lint-fatal`:
`SUCCESS` 9, 8 and 34 rules. pint offline: 0 Bug. `promtool test rules`:
`SUCCESS`.

| Alert | Expression (abridged) | Severity | Runbook question | Test or live evidence |
|---|---|---|---|---|
| `BatchJobStale` | `job:last_success_age:seconds{job_name="nightly-mirror"} > 26*3600` over `last_over_time(...[7d])` | ticket | Did the job run, fail, or not report? | promtool: silent at 20 h, fires at 30 h |
| `BatchJobStaleFrequent` | same record, `index-refresh > 2*3600` | ticket | same | loaded |
| `CiPipelineSilent` | `absent_over_time(cicd_pipeline_run_duration_seconds_count{cicd_pipeline_name="build"}[24h])` | ticket | Is CI idle, broken, or is the exporter silent? | fired on an empty Prometheus: deploy after 24 h of history |
| `CiPipelineFailureBurnFast` | failure ratio 30 m and 6 h > 6 × 0.05, `and` runs over 6 h ≥ 20 | ticket | Which change or runner started it, one `error.type`? | promtool: fires at 5 h on total failure; silent on 2 of 3 |
| `CiPipelineDurationRegression` | p90 over 6 h > 1.5 × p90 over 7 d, success runs | ticket | Which step grew; did cache hits drop? | loaded |
| `CliErrorRatioHigh` | error ratio over 1 h > 0.15 `and` invocations over 1 h ≥ 50 | ticket | Which command and OS; did a release precede it? | loaded |
| `BuildCacheHitRatioLow` | hit ratio over 1 h < 0.5 `and` requests ≥ 500 | ticket | Cache key change, remote fill, toolchain bump? | fired for `gradle` (45 % by design) |
| `AgentTokenSpendSpike` | output tokens over 1 h > 3 × same hour `offset 1d` | ticket | Which agent or tool loop; is it progressing? | loaded |
| `RegistryApiAvailabilityBurn` (Sloth) | 99.9 %; 5m/1h at 14.4×, 30m/6h at 6× (page); 2h/1d at 3×, 6h/3d at 1× (ticket) | page, ticket | Which route returns 5xx; did a deploy precede it? | ticket fired at 5× burn; page stayed quiet |
| `RegistryApiLatencyBurn` (Sloth) | 99 % under 0.5 s; same windows | page, ticket | Which route is slow; dependency saturated? | ticket fired |

Recording rules (`recording.rules.yml`): `job:last_success_age:seconds`,
`ci:pipeline_runs:increase1h`, `ci:pipeline_failure:ratio_rate30m`,
`ci:pipeline_failure:ratio_rate6h`, `ci:pipeline_runs:increase6h`,
`cli:invocation_error:ratio_rate1h`, `cli:invocations:increase1h`,
`build:cache_hit:ratio_rate1h`, `build:cache_requests:increase1h`. SLO spec:
`rules/slo-registry-api.sloth.yml` (two SLOs), generated into
`rules/generated/registry-api.rules.yml` (34 rules). After C2, the
`cli_version` label in `CliErrorRatioHigh` becomes `service_version`.

### Lint rows

| Check | Rows | Positive run | Negative run |
|---|---|---|---|
| `dashboard_lint.py` | TEL-DASH-02, -03, -04 (old row 6 kept as a reference-skill lint) | 0 findings on 5 dashboards × 3 formats (re-run 2026-12-04 on Classic: OK) | `fixtures/neg-classic.json`: 8 findings, exit 1 |
| `burn_lint.py` | TEL-DASH-08, -09, -11 | 0 on 8 hand-written + 34 Sloth rules | `neg2.rules.yml`: 3 findings |
| pint (`pint-offline.hcl`) | TEL-DASH-08, -11, -12 | 0 Bug, 12 Warning (`rule/dependency`, expected) | missing annotations and label: 3 Bug; `for: 5m` on `FooBurn`: flagged |
| promtool check | TEL-DASH-12 | exit 0 | accepts `neg.rules.yml` (shows why pint is required) |
| promtool test | TEL-DASH-10, -13 | `SUCCESS` | n/a |
| `percli lint --plugin.path` | Perses route | n/a | caught `spec.yAxis.format.kind: field not allowed` |
| `verify.py` | TEL-DASH-06 | 49/49, 32/32, 43/43 | n/a |

## Artifacts to lift

The author copies these from `$S/` (sizes in bytes, lines). Destinations
follow the map: `T-A` = `skills/telemetry-analyze/`, `T-DR` =
`skills/telemetry-dashboards-reference/`.

| Source (under `$S/`) | Bytes | Lines | Destination | Change required before lifting |
|---|---|---|---|---|
| `dashboards-and-alerts/specs.py` | 13,408 | 97 | `T-A/dashboards/specs.py` | rename vocabulary (C2, C3); add SLO panels over `slo:*` |
| `dashboards-and-alerts/emit.py` | 6,298 | 74 | `T-A/dashboards/emit.py` | none; CI renders and diffs (`TEL-DASH-01`) |
| `dashboards-and-alerts/emit_perses.py` | 2,985 | 30 | `T-A/dashboards/emit_perses.py` | optional render |
| `dashboards-and-alerts/dashboard_lint.py` | 2,903 | 37 | `T-DR/checks/dashboard_lint.py` | renumber ids; **fix the TEL-DASH-04 hole**: `"sum(" not in` lets `histogram_quantile(0.9, sum(rate(x_bucket[...])))` (no `le`) pass, reproduced 2026-12-04; accept only `sum\s+(by\|without)\s*\([^)]*\ble\b`. Require `percentunit` when the expression is a ratio (`/` or `ratio`) (TEL-DASH-03). Apply the `$__range` exemption of old row 6 only to `type == stat` panels. Add `--self-test` that requires exit 1 on `fixtures/neg-classic.json` |
| `dashboards-and-alerts/fixtures/neg-classic.json` | 8,929 | n/a | `T-DR/checks/fixtures/` | add a `sum(` without `le` panel, a ratio panel with a non-`percentunit` unit, and a fixed `[5m]` beside `$__range` in a time-series panel |
| `dashboards-and-alerts/burn_lint.py` | 1,605 | 20 | `T-DR/checks/burn_lint.py` | renumber ids. It imports PyYAML, which is absent from both the system Python 3.14.10 and the research venv (re-run failed 2026-12-04): declare the dependency or parse with stdlib. TEL-DASH-11 must require `runbook_question` (today `summary` alone passes). Add `--self-test` |
| `dashboards-and-alerts/verify.py`, `verify_perses.py`, `import_dash.py` | 4,303 / 1,901 / 1,587 | 54 / 24 / 23 | `T-DR/checks/verify_dashboards.py` (+ importer) | parametrise the URL; PUT with `resourceVersion` on 409; print `ok N not-ok M` and exit non-zero when N differs from the spec's panel plus variable count or is 0 (TEL-DASH-06) |
| `dashboards-and-alerts/gen_otlp.py` | 7,848 | 112 | `T-DR/checks/fixtures/gen_otlp.py` | rename metrics per C2 |
| `dashboards-and-alerts/static_report.py` | 2,732 | 20 | `T-A/report/static_report.py` | read JSONL through `views-json.sql` instead of synthetic rows |
| `dashboards-and-alerts/rules/recording.rules.yml`, `alerts.rules.yml`, `tests.yml` | 1,915 / 3,847 / 2,408 | 31 / 64 / 46 | `T-A/rules/` | rename labels (C2) |
| `dashboards-and-alerts/rules/slo-registry-api.sloth.yml` | 1,697 | 38 | `T-A/slo/` | none; regenerate rules in CI, do not copy `generated/` (18,269 B) |
| `dashboards-and-alerts/rules/pint-offline.hcl`, `pint-online.hcl` | 599 / 695 | 29 / 34 | `T-DR/checks/pint.hcl` (+ online) | none |
| `dashboards-and-alerts/rules/neg.rules.yml`, `neg2.rules.yml`, `neg3.rules.yml` | 237 / 208 / 396 | 8 / 8 / 11 | `T-DR/checks/fixtures/` | none |
| `dashboards-and-alerts/panel-tables.md` | 15,482 | 57 | `T-DR/dashboards.md` (source text) | regenerate from the renamed spec |
| `query-recipes/sql/views-ext.sql`, `views-json.sql` | 1,685 / 5,382 | 23 / 59 | `T-A/queries/` | replace hard-coded `data/*.jsonl` with a variable glob |
| `query-recipes/sql/q01…q12*.sql` | 459 to 1,524 each | 6 to 17 | `T-A/queries/` | Q04, Q08 marked optional; rename `x.*` placeholders to `TEL-CI-06` names |
| `query-recipes/out/q*.{ext,json}.txt` | 788 to 3,278 each | n/a | `T-A/queries/expected/<query>.txt` | golden outputs for `TEL-QRY-11`: rename each to the sibling of its `<query>.sql`, keeping the json variant, with first line `-- duckdb <version>` |
| `query-recipes/gen.py`, `collector.yaml`, `manifest.csv` | 16,809 / 852 / 539 | 307 / 23 / 31 | `T-A/queries/fixture/` | add `rotation.max_megabytes: 64` (`TEL-QRY-04`); never copy `data/*.jsonl` (1.7 MB), regenerate (seed 42) |
| `query-recipes/runq.py`, `run-duck.sh`, `run-stack.sh` | 771 / 546 / 491 | 13 / 10 / 8 | `T-A/queries/` | drop the hard-coded `~/.cache/research-lang/...` interpreter; `run-duck.sh` compares ext against json only: add a mode that diffs each output below the header against `expected/` (TEL-QRY-11) |
| `query-recipes/lgtm/promql.txt`, `promql2.txt`, `logql.txt`, `traceql.txt` | 1,861 / 468 / 1,797 / 737 | 12 / 3 / 10 / 7 | `T-A/queries/backends.md` | mark anti-patterns (P1b-P1e) and UNVERIFIED (T5-T7) |
| `metric-sets/metrics.sql`, `run_sql.py`, `fetch_jobs.py` | 7,057 / 698 / 1,134 | 49 / 16 / 22 | `T-A/queries/ci-github-api.sql` (+ fetcher) | none; never copy third-party `raw/` data |
| `metric-sets/buckets.py` | 2,213 | 37 | `T-A/references/buckets.py` | none |

## Applied to the fleet

| Rule | Status | Evidence |
|---|---|---|
| TEL-MET-02 (no duplicate counter) | **violated** | The grim collector recipe derives `grim.invocations` and `grim.errors` (`count`) beside the `grim.invocation.duration` histogram, which carries no `error.type`, so an error ratio per command cannot come from the histogram (`grimoire/docs/src/content/docs/telemetry.md:459-490`). |
| TEL-MET-04 (buckets) | satisfied | grim recipe buckets `[0.05 … 60]` cover CLI durations (`telemetry.md:489`); measured CLI p95 is below 12 s (Q03). |
| TEL-MET-01 (metric table) | partial | ocx documents every record field with unit and condition (`ocx/website/src/content/docs/reference/telemetry.md:34-62`). It has no method, question or derived-metric table. |
| TEL-MET-03 (temporality) | not applicable | no in-process meter in fleet product code (`fleet-inventory.md:121,229`); `TEL-SIG-02` satisfied |
| TEL-MET-06 (batch last success) | new commitment | mirror and indexbot runs are batch jobs; only exit code and `GITHUB_STEP_SUMMARY` exist (`invocation-chains.md:113,170-185`) |
| TEL-MET-07/08 (CI measures) | new commitment | no step timing, 0 `gh run rerun` (`invocation-chains.md:196`) |
| TEL-QRY-01 (ladder) | satisfied by position | ocx and grim send one OTLP/HTTP record per command: rung 1 (`fleet-inventory.md:112`) |
| TEL-QRY-05/06, Q08, Q12 | **blocked by violations owned elsewhere** | ocx `sh.ocx.package` and `sh.ocx.command` share no invocation key, so Q08 joins on timestamp (`TEL-ATTR-03` violated); log records carry no attempt, so Q12 sums attempts (`TEL-CI-06` violated); ocx `sh.ocx.ci.provider` against grim `grim.ci` forces a `CASE` in Q09 (`TEL-ATTR-04/05`) |
| TEL-DASH-01 to -14 (-05 dropped) | new commitment | no dashboard, alert rule or SLO spec committed in 20 repos (`invocation-chains.md:182`); a fleet-wide `git grep` for `histogram_quantile`, `- alert:` and `spanmetrics` on 2026-12-04 found none outside agent-config copies. The ocx benchmark `test/bench/dashboard/template.html` is a precedent for the static-report route (`invocation-chains.md:180`). |

## AI-agent failure modes

Ranked by how often each bit across the three dives.

| Rank | Class (mechanism) | Instances | Check that catches it |
|---|---|---|---|
| 1 | **Stale vocabulary from training data** | `gen_ai.client.token.usage`; `http.server.duration` in ms; `cicd.pipeline.run.attempt`; Collector `otlphttp` and `deltatocumulative`; DuckDB `x -> ...` lambdas; `duration` as a `read_otlp_traces` column; grafonnet and Grizzly | `TEL-MET-09` grep; schema `TEL-ATTR-06` Weaver; recipe golden run (`TEL-QRY-11`); `TEL-DASH-01` jsonnet grep |
| 2 | **Silent success** (the tool accepts and returns nothing or nonsense) | Grafana v2 HTTP 201 on a dangling reference; `json_extract` without `$.` returns NULL; instant selector empty; promtool passes policy violations; pint v0.90.0 ignored `max = "0s"` and `/regex/` (measured); an unpinned SDK installs Grafana 10 bindings | `TEL-DASH-06` query execution; `TEL-QRY-03`; `TEL-QRY-08`; `TEL-DASH-12` seeded negative; `TEL-DASH-07` pin grep |
| 3 | **Wrong denominator or key** | CI failure rate from `filter=latest`; raw `filter=all` rows; reruns grouped by trace id; spans counted before dedup; flake "rate" without denominator | `TEL-MET-07`, `TEL-MET-08`, `TEL-QRY-05`, `TEL-QRY-06` |
| 4 | **Copied single-instance examples** | `histogram_quantile(0.95, rate(x_bucket[5m]))` without `sum by (le)`; `avg` of quantiles; fixed `[5m]`; HTTP buckets on CI durations; `for: 5m` on a burn alert; `time() - gauge` on a pushed gauge | `dashboard_lint.py` (after the fix), `TEL-MET-04`, `TEL-DASH-08`, `TEL-DASH-10` |
| 5 | **Cardinality by convenience** | run id, OS or caller as metric labels "for debugging"; `target_info` join instead of promotion; per-test-case metrics | `TEL-SIG-03/04` (landed), `TEL-QRY-09`, C3 |
| 6 | **Overclaiming from opt-in data** | "N % of users"; "nobody uses X" | `TEL-MET-10` reading heuristic |
| 7 | **Rig contamination** | default ports shared with a sibling collector wrote foreign spans; a 24 h absence alert fires on an empty Prometheus | fixture asserts its `service.name` set; use ports above 30000; deploy absence alerts after 24 h of history |

## Open questions

### Needs an owner decision

1. **Does the fleet stand up a Prometheus-class backend (rung 2)?** The trigger is the first alert. The candidates are `BatchJobStale` for the nightly mirror and `CiPipelineSilent`. Without one, the static report plus a CI SQL assertion is the whole surface.
2. **Production thresholds and budgets.** These include the CLI startup budget (CLI-2), the error-ratio and cache thresholds, and the 26 h mirror staleness. The rig values are synthetic starting points.
3. **CLI OS and caller splits live only in the record store (C3).** Accept this, or record a `TEL-SIG-04` exception for a promoted `os.type`, which triples the series.
4. **grim's namespace for `<ns>`** (already open in the schema consolidation; every grim row here waits on it).
5. **A closed `<ns>.ci.attempt.kind {first, retry}` on CI metrics (C4).** The default is no: it is dropped, and first-attempt rates come from records. Allowing it means amending `TEL-CI-09` (correlation) and `TEL-SIG-03` (schema) in the same change. Both are landed MUSTs.

### Deserves another research round

- **telemetry-pipeline / collector-and-backends:** output temporality of the `count` and `signal_to_metrics` connectors (unverified here, and load-bearing for the "derived" column); ClickHouse rung thresholds; `otlp2parquet`; proto and zstd file-exporter output read by the extension; rotated-file globbing.
- **telemetry-use-cases / desktop-and-agent:** the test-run set has no scratch run (TST rows reasoned only); whether `cache_read` tokens are a subset of input tokens; the desktop offline queue against `TEL-RUN-13` (C9).
- **telemetry-use-cases / service-and-library:** a measured service set (only synthetic here), `db.client.*` pool metrics, the HTTP dimension budget (C8).
- **Measured-only claims to re-check:** Loki `eventName` (repro in `TEL-QRY-10`, against docs that imply it is kept); pint `"0s"` on a newer pint; the `deltatocumulative` deprecation (contrib changelog).
- **CI job-level flake:** attempt ≥ 2 job listings returned HTTP 502 for four large repos; retest on a smaller repository.
- **Grafana and Tempo:** the `schemaVersion` Grafana 13.3.2 writes on export (`TEL-DASH-01`); Git Sync with Classic files; dashboards over native histograms (no `sum by (le)`); TraceQL metrics on Tempo 3 beyond the first success.

## Sub-artifacts

- [metric-sets.md](telemetry-analysis/metric-sets.md): eight metric sets, temporality and bucket decisions, CI definitions measured on 431 real runs, GenAI v0.1.0 renames, opt-in claims.
- [query-recipes.md](telemetry-analysis/query-recipes.md): file exporter facts, DuckDB extension settled, 12 recipes in two variants, PromQL, LogQL and TraceQL ports, storage ladder.
- [dashboards-and-alerts.md](telemetry-analysis/dashboards-and-alerts.md): format and route comparison on Grafana 13.3, five dashboard specs, alert and SLO rules with promtool and pint evidence, tool choice.
- `telemetry-analysis/scratch/`: every runnable artifact listed under "Artifacts to lift".

## Key sources

1. https://sre.google/workbook/implementing-slos/ (pipeline SLIs; good/valid)
2. https://sre.google/workbook/alerting-on-slos/ (multiwindow burn rate; why no `for:`)
3. https://prometheus.io/docs/practices/instrumentation/ (batch last success, timestamps not ages)
4. https://prometheus.io/docs/practices/histograms/ (never average quantiles)
5. https://opentelemetry.io/docs/specs/semconv/http/http-metrics/ (Stable HTTP metrics, advised buckets)
6. https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ (CI/CD metrics, Release Candidate)
7. https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0 (GenAI renames)
8. https://opentelemetry.io/docs/specs/otel/metrics/sdk_exporters/otlp/ (temporality and histogram aggregation env vars)
9. https://docs.github.com/en/rest/actions/workflow-jobs (job fields, `filter=latest|all`)
10. https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/fileexporter (file exporter layout)
11. https://duckdb.org/community_extensions/extensions/otlp (OTLP extension, 100 MB cap)
12. https://prometheus.io/docs/guides/opentelemetry/ (OTLP translation, `target_info`, `info()`)
13. https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/ (Classic, v1, v2 schemas)
14. https://cloudflare.github.io/pint/checks/ (rule policy lint)
15. https://research.swtch.com/telemetry-uses (what opt-in counters can and cannot claim)

## Review log (2026-12-04)

Adversarial review of the ruleset, applied in place. Each finding was checked
before it was acted on. Web claims were re-fetched on 2026-12-04 (Grafana JSON
model, DuckDB `otlp` page, SRE Workbook, pint `rule/for`, Loki OTLP). The new
grep patterns were spot-checked on a scratch fixture. Scratch logs were re-read
for every "measured" claim. No rule was renumbered. TEL-DASH-05 is the only
gap.

| Rule | Finding | Action |
|---|---|---|
| C8 / SVC-1 (`TEL-SIG-04`) | "About 400" series is wrong. The independent product is 4000 (800 without `error.type`). | **Fixed.** 4000 is also above the SDK's 2000 backstop, so the waiver could not stand as written. Dropped `url.scheme` by View and counted (status, `error.type`) jointly (semconv sets `error.type` to the status string on a 5xx): ≤ 12 pairs. Bound 600, waiver stated with that number in C8 and SVC-1. |
| TEL-MET-08 / C4 / CI-1 | `<ns>.ci.attempt.kind` contradicts landed MUSTs `TEL-CI-09` and `TEL-SIG-03` and passes only on the check's technicality. | **Fixed by dropping the dimension.** Only this file may change, and the landed rules win. CI-1 is now 48 series, and first-attempt failure rate comes from records (Q07, M5). No dashboard or rule used the dimension (grep over `specs.py`, `rules/`). Amending both landed rules is owner decision 5. |
| TEL-DASH-01, dated facts (Grafana) | `schemaVersion` 41 is not on the cited page, which shows 42 and calls v2 current. | **Fixed.** The rule now names the export value of the pinned Grafana: 41 was written by the generator and accepted on 13.3.1, measured, not documented. The MUST is kept, because the 201-for-dangling-reference result is in `grafana-route-negatives.log` (also unknown plugin, unit and field: 201; Import of v2: 400). The 13.3.2 re-check is moved to research. |
| Dated facts (DuckDB `otlp`), TEL-QRY-04 | The matrix lists 1.5.5 to 2.0.1, not from 1.4.1. The page contradicts itself on gRPC. | **Fixed.** Both ranges are stated: docs 1.5.5 to 2.0.1; binary repo 1.4.1 to 2.0.1, from the measured HEAD 200 in query-recipes §3. Transport: the page is marked inconsistent. The rig result is `grpc-probe.out`: a gRPC listener ingested logs and metrics, and the traces client timed out. The 100 MB cap is now quoted from the docs. |
| TEL-DASH-08 rationale | The Workbook quote was paraphrased into words the page does not contain. | **Fixed.** The rationale now uses the three exact quotes (no scaling with severity, timer reset, "100% error spikes lasting 5 minutes every 10 minutes never triggers an alert" with a 10-minute `for`). |
| Dated facts (DuckDB JSON, Collector names, Loki) | The cited URLs do not support the lambda, alias-deprecation and `eventName` claims. | **Fixed.** Each row is relabelled "measured in rig, no doc source" and names its scratch evidence. The `deltatocumulative` deprecation is marked not evidenced: only the `otlphttp` warning was logged. For Loki, the docs imply `eventName` is kept; TEL-QRY-10 stays SHOULD and now carries a `logcli` repro command. |
| TEL-DASH-12, -08 (pint) | "`0s` reads as unset" has no doc source. | **Fixed.** Marked "measured on pint v0.90.0, not documented", quoting the doc's only sentence on unset values. The seeded-negative CI step is named as the real gate. A pint row is added to Dated facts. |
| TEL-DASH-04, -05, -02 | Generic Grafana and Prometheus knowledge dilutes the file. | **Partly accepted.** DASH-04 is cut to one line plus grep and lint. DASH-05 is dropped (gap noted) and moves to the reference skill and lint row 6. **DASH-02 is kept:** `$ds` everywhere is this program's portability decision (one file loads in any Grafana), not generic advice, and the lint enforces it. |
| Verdict 8 / rule placement | 23 is padded. | **Fixed.** Recounted strictly: 20 rows pass or fail with no human step (DASH 9, QRY 11), at least 18 under the reviewer's reading. The decision stands. |
| GLOBAL | Gitlink noise, root-only pathspecs, unquoted second stage, rc 123, tools absent. | **Fixed.** `-s` is on every grep stage, and `:(glob)**/…` pathspecs are used throughout (checked: `**/` matches root and nested). The blank-splitting limit is documented once. The rc rule is stated once. Every tool or `checks/` row is tagged **[lift]**, with a `command -v … \|\| exit 1` preflight. |
| TEL-MET-01 | Grep requires `Question` as the first column, ignores `New/derived`, and the doc fails its own rule. | **Fixed** with the reviewer's grep (literal pipe written `\\|` in the cell). The catalogue tables gain `Source` and `New/derived` columns on lift, noted under "Rule placement". |
| TEL-MET-02 | Misses the `- name:` form; `count` connector not triggered. | **Fixed** with the reviewer's pattern plus a `connectors:` trigger. Spot-checked: matches both forms. |
| TEL-MET-03 | YAML-only scan misses scripts, units, Dockerfiles. | **Fixed:** scans every tracked non-Markdown file. |
| TEL-MET-04 | Listing with no pass criterion, misses Rust and JS forms. | **Command replaced** with the reviewer's pattern. Marked "MUST (review)": the harm is measured, so the severity stays and the gate is review. |
| TEL-MET-05 | Root-only paths, misses `le=~`, eye comparison. | **Command replaced.** Marked "MUST (review)". |
| TEL-MET-06 | Absence is invisible; `\.age"` too narrow. | **Fixed.** Now a list diff against the batch-job list, which the rule text requires in the metric-set doc. Broader age pattern. |
| TEL-MET-07 | Trigger noisy, quote and case brittle, attempt grouping unchecked. | **Fixed** with the reviewer's filter. The trigger is simplified to `created_at`, since the reviewer's alternation reduced to it. The `GROUP BY … run_id` without attempt grep is added. |
| TEL-MET-08 | Misses `share` names, needs a human. | **Fixed.** The reviewer's filter itself flagged the rule's own `first_failure_cure_share` and `retry_rate_limit`. Corrected to `_(runs\|attempts\|failures?)(_\|$)\|rate_limit`; checked that the five canonical names pass and `flake_ratio` and `cure_share` are flagged. |
| TEL-MET-09 | `gen_ai.return_value` false positive; research Markdown hits; root-only dashboards. | **Fixed** with the reviewer's pattern, Markdown excluded. Spot-checked. |
| TEL-MET-10 | No command; repo-wide grep is pure noise. | **Fixed** with a scoped heuristic. The "opted-in" check is limited to `usage*/` reports (the reviewer's version would flag every CI dashboard). Stays CONSIDER. |
| TEL-QRY-01 | Location requirement not enforced. | **Fixed** with the reviewer's filter, also excluding Markdown so research docs do not trip it. |
| TEL-QRY-02 | File-level; misses `read_json_auto`, `read_ndjson`. | **Fixed:** auto-detect grep added and `read_(nd)?json` covered. The per-file limit is documented. |
| TEL-QRY-03 | Comma in first argument, arrow syntax, literal key false positive. | **Fixed:** reviewer's pattern, plus a `-- literal-key` marker added to the rule text. |
| TEL-QRY-04 | GNU `\|` BRE, `file:` false positives, precondition not in command. | **Fixed:** ERE pattern, and the `read_otlp_` precondition is stated as the gate. |
| TEL-QRY-05 | No allowlist. | **Fixed:** allowlist grep; names to match the lifted files. |
| TEL-QRY-06 | Line-based check flags compliant multi-line SQL and misses `trace_id, run_id`. | **Fixed:** now flags `group by … trace_id` in rerun and flake queries. The trigger drops `attempt` (column-name noise). |
| TEL-QRY-07 | Case-sensitive `HAVING`, `min >= 10` matches. | **Fixed** with the reviewer's pattern. |
| TEL-QRY-08 | Misses `sum(x)` without a space, JSON lines, plain selectors; `*.md` noise. | **Fixed** with the reviewer's pattern; Markdown dropped. |
| TEL-QRY-09 | `grep -v instance` too loose; root-only. | **Fixed** with the reviewer's pattern. |
| TEL-QRY-10 | `*.md` scope is nearly 100 % noise; misses `eventName=`. | **Fixed:** `*.logql` only, case-insensitive. Markdown LogQL is left to a **[lift]** lint. |
| TEL-QRY-11 | No runnable command; golden naming contradicts the lift table. | **Fixed:** the reviewer's sibling-golden command; lift-table goldens renamed to `expected/<query>.txt`. Partly rejected: `run-duck.sh` does exist (`$S/query-recipes/run-duck.sh`) but compares ext against json, not goldens, so a golden mode is listed as a lift change. |
| TEL-DASH-01 (check) | Generator absent; diff not runnable. | **Kept.** Tagged **[lift]**; jsonnet grep moved to glob pathspecs. |
| TEL-DASH-02/03 | Script absent; lint passes a wrong non-`none` unit. | **Fixed:** tagged **[lift]**. The lift table now requires a `percentunit`-on-ratio check and a `--self-test` against `neg-classic.json`. |
| TEL-DASH-04 | Grep misses `avg by`, `quantile(`, nested dirs; lint's `sum(` hatch passes no-`le`. | **Fixed:** the reviewer's grep (5 of 5 on fixture, spot-checked). The lift table replaces the `sum(` alternative with `sum\s+(by\|without)\s*\([^)]*\ble\b`. |
| TEL-DASH-05 | `$__range` exemption is too broad. | **Rule dropped** (finding 8). The lint fix (exempt only `type == stat`) is recorded in the lift table. |
| TEL-DASH-06 | Needs a live backend; `not-ok 0` passes vacuously. | **Fixed:** `ok N` must equal the spec count, and the script exits non-zero on N = 0. Stays SHOULD, **[lift]**. |
| TEL-DASH-07 | Root-only; `go.mod` `v0.0.5` false positive. | **Fixed** with the reviewer's command. |
| TEL-DASH-08 (check) | pint, PyYAML absent; no fallback. | **Fixed:** stdlib review grep added; PyYAML removal is already a lift change. |
| TEL-DASH-09 | Per-file counts incomparable; root-only. | **Fixed:** single total compared with the `TEL-MET-06` job list. |
| TEL-DASH-10 | Misses its own canonical `max by (job)` violation. | **Fixed** with the reviewer's pattern (spot-checked: flags `max by (job)`, passes the `last_over_time` form). |
| TEL-DASH-11 | Lister not enforced; root-only. | **Fixed:** the reviewer's "must print nothing" filter. The `runbook_question` lint fix is already in the lift table. |
| TEL-DASH-12 | Tools absent. | **Fixed:** preflight added; no grep fallback, as the reviewer notes. |
| TEL-DASH-13 | Hard-coded `rules/tests.yml` errors everywhere. | **Fixed:** glob-based counts, with Sloth output excluded via `:(exclude,glob)` (checked). Stays review because it compares two counts. |
| TEL-DASH-14 | sloth absent; root-relative. | **Fixed:** preflight, and the command runs from `git rev-parse --show-toplevel`. |
