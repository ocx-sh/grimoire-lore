---
title: Runnable queries over exported telemetry, tested on real data (query-recipes)
topic: telemetry-analysis / query-recipes
agent: telemetry deep-dive researcher (worker)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 20
scope: |
  Covers: a local OpenTelemetry Collector (file exporter) fed a deterministic synthetic dataset shaped like ocx `sh.ocx.command`, grim `grim.command`, a CI pipeline (jobs, steps, two attempts) and a Bazel-BEP-like build; 12 DuckDB recipes run through both the `otlp` community extension and plain `read_json`; PromQL, LogQL and TraceQL ports run on `grafana/otel-lgtm`; the storage ladder, the canonical OTLP-to-table mapping, and the query set for the `telemetry-analyze` skill.
  Not covered: dashboards and alerts (dashboards-and-alerts dive); metric selection per use case (metric-sets dive tables were not available, so each recipe states the measure it answers). ClickHouse and `otlp2parquet` were NOT executed (documentation only, marked UNVERIFIED); the DuckDB CLI binary was not obtainable, all runs use the Python 2.0.1 build.
---

# Runnable queries over exported telemetry, tested on real data

All numbers were produced on 2026-12-04 by commands recorded here. Files live in `.agents/research/telemetry-analysis/scratch/query-recipes/` (called `$S`). Re-run: `$S/run-stack.sh`, `python3 $S/gen.py http://127.0.0.1:38318`, `$S/run-duck.sh`.

## Table of contents

1. Summary
2. Findings: 1 experiment and versions; 2 file exporter facts; 3 conflict 18 settled; 4 plain `read_json`; 5 canonical column mapping; 6 DuckDB recipes Q01-Q12; 7 PromQL, LogQL, TraceQL; 8 engines compared; 9 what each language cannot answer; 10 scale and Parquet; 11 storage ladder; 12 query set for `telemetry-analyze`
3. Normative guidance candidates
4. AI-agent angle
5. Contested / evolving
6. Sources

## Summary

- Default analysis rung for CLI usage logs and CI traces is DuckDB over Collector file-exporter output; it answered all 12 recipe questions, PromQL, LogQL and TraceQL answer only parts (sections 8, 9).
- Use `read_otlp_*` (extension) only for files up to 100 MB; above that it errors `File ... is too large (125721518 bytes). Maximum supported size is 100MB.`
- Use plain `read_json` with an explicit three-level `columns` schema otherwise: no size cap (4.9 s on 126 MB), identical output for all 12 recipes.
- Never let `read_json` auto-detect OTLP: `Could not find key "traceId" in struct` appears as soon as one optional field is absent from the file.
- Dotted JSON paths need `$.`: `json_extract(x,'histogram.aggregationTemporality')` silently returns NULL.
- The `otlp` extension is published for DuckDB 1.4.1 to 2.0.1 (1.4.0 and 1.3.2: HTTP 404); its docs matrix (1.5.5+) and Get started ("2.0 or later") are stale.
- The extension does ingest gRPC (`otlp_serve(..., transport := 'grpc')`); one transport per listener, a mismatched client lands 0 rows.
- Deduplicate spans on `(trace_id, span_id)` before any statistic: one retried batch turned 762 distinct spans into 782 rows.
- Compare one count across signals as a loss detector: 536 ocx commands in metrics, 515 in logs; Q10 found exactly the 21 withheld.
- PromQL on sparse CLI series: instant selectors are empty after 5 minutes; use `last_over_time(x[2h])`; `increase` gave 148.9 against a true 162.
- Bucket percentiles are interpolated: `package pull` p95 is 9.767 s exact (DuckDB, LogQL) and 11.0 s from buckets (DuckDB Q11 = PromQL).
- LogQL equals DuckDB on counts (515; 157/358 by version) but cannot do critical path, commit regression, joins or manifest checks.
- Loki 3.7.10 drops the log record `eventName` and leaves the body empty; select events by a structured-metadata presence filter.
- Tempo 3.1.1 (otel-lgtm 0.41.2) did not return back-dated spans from search for about 15 minutes after ingest; TraceQL metrics returned a result once, then HTTP 500 `end must be greater than start`.
- Collector 0.166.0 deprecates `otlphttp` and `deltatocumulative`; write `otlp_http` and `delta_to_cumulative`.
- Ladder: file, DuckDB, Parquet, ClickHouse, LGTM or hosted; the first limit the fleet will hit is the 100 MB per-file cap, not data volume.

## Findings

### 1. The experiment: stack, data, versions

```
$S/run-stack.sh   # docker: grafana/otel-lgtm (38300 grafana, 38090 prometheus, 38100 loki, 38200 tempo, 38320 otlp-http) + otel/opentelemetry-collector-contrib (host network, 38317 grpc, 38318 http)
python3 $S/gen.py http://127.0.0.1:38318   # deterministic, random.Random(42), stdlib only
```

Observed (`$S/gen.out`): `{'traces': 42, 'traces_dup': 1, 'logs': 605, 'metrics': 626} lost 21`. Files: `logs.jsonl` 605 lines, `metrics.jsonl` 626, `traces.jsonl` 43. One line is one batch ([file exporter README](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/fileexporter)). A sibling dive's collector sent foreign spans to the default ports on the first attempt; the stack was torn down, ports moved to 38xxx and the data regenerated. Use unique ports for local collectors.

| Component | Version | Observed via |
|---|---|---|
| Collector contrib | 0.166.0 (image created 2026-11-25) | collector log |
| DuckDB (Python) | 2.0.1; 1.4.4 and 1.5.5 for the extension probe | `duckdb.__version__` |
| `otlp` extension build | `003e855441` (2.0.1), `9a9b96e` (1.4.4), `8e627d8` (1.5.5) | `duckdb_extensions()` |
| grafana/otel-lgtm | 0.41.2 | image label |
| Prometheus / Tempo / Loki | 3.16.0 / 3.1.1 / 3.7.10 | buildinfo, `--version`, `-version` |
| telemetrygen | `:latest` | gRPC probe only |

Collector config (`$S/collector.yaml`): OTLP receiver, three `file` exporters, an `otlp_http` exporter to otel-lgtm, and a second metrics pipeline with `delta_to_cumulative` before it (raw deltas go to the file, cumulative to Prometheus). Collector 0.166.0 warned `"otlphttp" alias is deprecated; use "otlp_http" instead`.

Dataset (ocx and grim attribute names are the real ones, [fleet-inventory](../telemetry-audit/fleet-inventory.md) lines 112, 180-181):

| Signal | Content |
|---|---|
| Logs | one OTLP request per CLI run: `sh.ocx.command` (+ `sh.ocx.package` on install and pull), `grim.command`; 515 ocx commands (255 in CI), 90 grim; 605 requests, 847 records |
| Metrics | delta histograms `ocx.command.duration`, `grim.command.duration` (unit `s`), delta sum `ocx.package.requests` |
| CI traces | 24 runs over commits `a1b2c3d` and `e4f5a6b`; jobs `lint`, `build`, `test`, `package`; 6 runs failed attempt 1 in `integration tests` and passed attempt 2 (new trace, span link to attempt 1); 30 traces |
| Build traces | 12 Bazel-BEP-like builds, 15 target spans each, `bazel.cache.hit` |
| Faults | 21 ocx CI command log records withheld (metrics still counted them); one trace batch posted twice |

`x.job`, `x.step`, `x.run.attempt`, `x.job.name` and `bazel.*` are placeholders, not semantic conventions. The registry defines `cicd.pipeline.run.id`, `cicd.pipeline.task.name`, `cicd.pipeline.task.run.id`, `cicd.pipeline.task.run.result`, `cicd.pipeline.result` (Release Candidate as of 2026-12) and no attempt attribute ([registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/), [spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/): pipeline-run span kind SERVER, task-run INTERNAL).

### 2. File exporter facts that decide the file layout

From the [README](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/fileexporter), read 2026-12:

- Stability: Alpha (traces, metrics, logs); field names "not guaranteed to stay stable". The [OTel file exporter spec](https://opentelemetry.io/docs/specs/otel/protocol/file-exporter/) is Development: JSON Lines, extension `jsonl`, one data type per file.
- `format: json` (default): one line per batch, not per record (observed 605 requests = 605 lines).
- `format: proto`: 4-byte big-endian length prefix; `compression: zstd` without the `exporter.file.nativeCompression` gate compresses per batch and cannot be read with `zstd -d`. UNVERIFIED: whether the extension reads that layout.
- Rotation is size based: `max_megabytes` default 100, `max_backups` default 100; names like `data-2022-09-14T05-02-14.173-size.json`; `append` and `rotation` cannot combine. Glob reading of rotated names was not run.
- Files are not fsynced; `sending_queue`, `retry_on_failure`, `timeout` are unsupported; the official image has no writable filesystem (this run mounted `$S/data` and ran as the host uid).

Consequence: default rotation (100 MB) equals the extension read cap; set `rotation.max_megabytes` to 64 or less when the extension reads the files.

### 3. Scout conflict 18 settled: the DuckDB `otlp` extension

| Source | Statement |
|---|---|
| [extension page](https://duckdb.org/community_extensions/extensions/otlp) | matrix lists DuckDB 1.5.5, 1.5.6, 2.0.0, 2.0.1, no minimum; "The live server is native-only and HTTP-only — no WASM, no gRPC." and also gRPC "with `transport := 'grpc'`" |
| [Get started](https://smithclay.github.io/duckdb-otlp/get-started/) | "DuckDB 2.0 or later"; HTTP ingest; no gRPC mention |
| [API reference](https://smithclay.github.io/duckdb-otlp/reference/api/) | "accepts live telemetry over HTTP or gRPC"; default HTTP; one gRPC port takes OTLP unary and OTAP streams |

Verdict, by experiment:

1. Minimum version: `curl -I http://community-extensions.duckdb.org/<ver>/linux_amd64/otlp.duckdb_extension.gz` returned v1.3.2 404, v1.4.0 404, v1.4.1 to v1.5.6 200, v2.0.0 and v2.0.1 200. `read_otlp_traces` returned 782 rows on DuckDB 1.4.4, 1.5.5 and 2.0.1. Floor of published builds: 1.4.1. Tested version: 2.0.1.
2. gRPC: `$S/grpc-probe.py <listener> <client>` (one `otlp_serve` per process; telemetrygen 5 traces, 5 logs, 5 metrics), output `$S/grpc-probe.out`:

```
grpc listener + grpc client -> landed: traces 2 (client timed out at 40 s), logs 5, gauge 5
http listener + http client -> landed: traces 10, logs 5, gauge 5
http listener + grpc client -> landed: 0 / 0 / 0 (telemetrygen logs, metrics exit 1)
grpc listener + http client -> landed: 0 / 0 / 0 (telemetrygen logs, metrics exit 1)
```

gRPC ingestion is real, one transport per listener. A second `otlp_serve` in one database fails: `OTLP server already exists for catalog '' schema 'main' ... pass every listen URI to one otlp_serve call instead`. Open: gRPC trace delivery timed out at 40 s with 2 rows landed; not diagnosed.
3. Cap: a 125.7 MB file fails (section 10). `otlp_stop()` returned `Stopped listening on otlp:127.0.0.1:24399`; the page warns a plain close drops buffered rows.
4. Columns of 2.0.1 (`describe`): traces `start_time_unix_nano` (TIMESTAMP_NS), `duration_time_unix_nano` (BIGINT), `trace_id`, `span_id`, `parent_span_id`, `name`, `kind`, `status_code`, `service_name`, `resource_attributes`, `span_attributes` (VARCHAR JSON), `links_json`, `events_json`; logs `time_unix_nano`, `event_name`, `body`, `log_attributes`; histogram `bucket_counts`, `explicit_bounds`, `metric_attributes`, `aggregation_temporality`. The page example column `duration` does not exist.

### 4. Is plain `read_json` viable? Yes, with three traps

The views in `$S/sql/views-json.sql` use only `read_json` plus JSON functions: same row counts (782 spans, 847 logs, 626 histogram points, 250 sum points) and identical recipe output. Traps hit in this run:

1. Auto-detect breaks on absent optional fields:

```sql
-- incorrect: Binder Error: Could not find key "traceId" in struct  Candidate Entries: "attributes", "severityNumber"
SELECT unnest(resourceLogs) rl FROM read_json('data/logs.jsonl', format='newline_delimited', sample_size=-1);
-- correct: explicit schema down to the record, records stay JSON
SELECT unnest(resourceLogs) rl FROM read_json('data/logs.jsonl', format='newline_delimited', maximum_object_size=134217728,
  columns={resourceLogs: 'STRUCT(resource STRUCT(attributes JSON), scopeLogs STRUCT(logRecords JSON[])[])[]'});
```

2. `json_extract(mt,'histogram.aggregationTemporality')` returned NULL and left two views empty; `'$.histogram.aggregationTemporality'` works ([JSON functions](https://duckdb.org/docs/2.0/data/json/json_functions.html): paths "always start with `$`"; a bare string is a literal key, which is why `attrs->>'cicd.pipeline.run.id'` works).
3. `maximum_object_size` defaults to 16777216 bytes ([loading JSON](https://duckdb.org/docs/2.0/data/json/loading_json.html)) and one line is one batch; the views set 134217728. Lambda arrows are deprecated in 2.0.1: `x -> ...` fails with `Deprecated lambda arrow (->) detected`; use `lambda x: ...`.

The Collector JSON writes `intValue` and nanosecond timestamps as strings (`"intValue":"3"`); the `attr_obj` macro converts them so `3` stays a number, like the extension's `span_attributes`.

### 5. Canonical column mapping: OTLP to query tables

All recipes read only these views (same names in `views-ext.sql` and `views-json.sql`).

| View | Column | OTLP source | Extension column | Notes |
|---|---|---|---|---|
| `spans_raw`, `spans` | `trace_id`, `span_id`, `parent_span_id` | `traceId`, `spanId`, `parentSpanId` | same | root: NULL (extension gives `''`, view applies `nullif`) |
| | `name`, `kind`, `status_code` | `name`, `kind`, `status.code` | same | 0 unset, 1 ok, 2 error (observed 764 ok, 18 error) |
| | `start_ts`, `end_ts`, `dur_s` | `startTimeUnixNano`, `endTimeUnixNano` | `start_time_unix_nano`, `duration_time_unix_nano` | seconds, DOUBLE |
| | `service_name`, `res`, `attrs`, `links` | resource `service.name`, resource attrs, span attrs, links | `service_name`, `resource_attributes`, `span_attributes`, `links_json` | JSON objects; read `attrs->>'key'` |
| `spans` | deduplicated | `DISTINCT ON (trace_id, span_id)` | | retried batches repeat ids |
| `logs` | `ts`, `event_name`, `body`, `trace_id`, `service_name`, `res`, `attrs` | `timeUnixNano`, `eventName`, `body`, `traceId`, resource, `attributes` | `time_unix_nano`, `event_name`, ..., `log_attributes` | events selected by `event_name` |
| `hist` | `ts`, `name`, `unit`, `count`, `sum`, `bucket_counts`, `bounds`, `temporality`, `res`, `attrs` | histogram points | `read_otlp_metrics_histogram` | delta (1) in the file |
| `sums` | `ts`, `name`, `value`, `is_monotonic`, `temporality`, `res`, `attrs` | sum points | `read_otlp_metrics_sum` | `coalesce(double_value, int_value)` |

Vocabulary split that changes query text: ocx puts the CI run on the resource (`cicd.pipeline.run.id`, `cicd.pipeline.task.name`, `sh.ocx.ci.provider`); grim has `grim.ci` per record and no run id, pid or parent pid ([fleet-inventory](../telemetry-audit/fleet-inventory.md) lines 180-181), so Q09 needs a `CASE` per tool.

ClickStack mapping ([schema](https://clickhouse.com/docs/use-cases/observability/clickstack/ingesting-data/schemas), not executed): `otel_traces(Timestamp DateTime64(9), TraceId, SpanId, ParentSpanId, SpanName, SpanKind, ServiceName, ResourceAttributes Map(LowCardinality(String),String), SpanAttributes Map, Duration UInt64, StatusCode, Events.*, Links.*)`; `otel_logs(Timestamp, TraceId, SpanId, SeverityText, SeverityNumber, ServiceName, Body, ResourceAttributes, ScopeAttributes, LogAttributes, EventName)`; metrics in `otel_metrics_gauge|sum|histogram|exponential_histogram|summary`. So `res->>'k'` becomes `ResourceAttributes['k']` and `dur_s` becomes `Duration / 1e9`.

### 6. DuckDB recipes (both variants, identical output)

Run (`$S/run-duck.sh` loops all of them; DuckDB Python 2.0.1, extension build `003e855441`):

```
~/.cache/research-lang/telemetry-tools/venv/bin/python $S/runq.py ext  $S/sql/<recipe>.sql   # -> $S/out/<recipe>.ext.txt
~/.cache/research-lang/telemetry-tools/venv/bin/python $S/runq.py json $S/sql/<recipe>.sql   # -> $S/out/<recipe>.json.txt
```

`run-duck.sh` printed `SAME` for q01 to q12 (output below the version header identical). Inputs: `$S/data/{logs,traces,metrics}.jsonl`, `$S/manifest.csv` (Q10). Extension view setup:

```sql
-- Canonical views over the otlp community extension. Parameters: set via SET VARIABLE or edit the globs.
INSTALL otlp FROM community; LOAD otlp;
-- spans_raw keeps retried deliveries; spans drops them (a retried batch repeats the same trace_id + span_id).
CREATE OR REPLACE VIEW spans_raw AS
SELECT trace_id, span_id, nullif(parent_span_id,'') AS parent_span_id, name, kind, status_code,
       start_time_unix_nano AS start_ts,
       start_time_unix_nano + to_microseconds(duration_time_unix_nano // 1000) AS end_ts,
       duration_time_unix_nano / 1e9 AS dur_s,
       service_name, resource_attributes::JSON AS res, span_attributes::JSON AS attrs, links_json::JSON AS links
FROM read_otlp_traces('data/traces.jsonl');
CREATE OR REPLACE VIEW spans AS SELECT DISTINCT ON (trace_id, span_id) * FROM spans_raw;
CREATE OR REPLACE VIEW logs AS
SELECT time_unix_nano AS ts, event_name, body, nullif(trace_id,'') AS trace_id, service_name,
       resource_attributes::JSON AS res, log_attributes::JSON AS attrs
FROM read_otlp_logs('data/logs.jsonl');
CREATE OR REPLACE VIEW hist AS
SELECT time_unix_nano AS ts, name, unit, count, sum, min, max, bucket_counts, explicit_bounds AS bounds,
       aggregation_temporality AS temporality, service_name, resource_attributes::JSON AS res, metric_attributes::JSON AS attrs
FROM read_otlp_metrics_histogram('data/metrics.jsonl');
CREATE OR REPLACE VIEW sums AS
SELECT time_unix_nano AS ts, name, unit, coalesce(double_value, int_value::DOUBLE) AS value, is_monotonic,
       aggregation_temporality AS temporality, service_name, resource_attributes::JSON AS res, metric_attributes::JSON AS attrs
FROM read_otlp_metrics_sum('data/metrics.jsonl');
```

The plain-JSON view setup follows in full.

```sql
-- Canonical views over plain read_json (no extension). Same column names as views-ext.sql.
-- An explicit `columns` schema pins only the three container levels; every record stays JSON, so a field
-- missing from the sample (traceId, intValue, ...) can never break binding (auto-detect does, see report).
CREATE OR REPLACE MACRO attr_list(a) AS from_json(a, '[{"key":"VARCHAR","value":"JSON"}]');
CREATE OR REPLACE MACRO attr_obj(a) AS
  coalesce(CAST(map_from_entries(list_transform(attr_list(a), lambda x: (x.key,
     coalesce(json_extract(x.value,'stringValue'),
              CASE WHEN json_extract(x.value,'intValue') IS NOT NULL THEN to_json(try_cast(json_extract_string(x.value,'intValue') AS BIGINT)) END,
              json_extract(x.value,'doubleValue'), json_extract(x.value,'boolValue'))))) AS JSON), '{}'::JSON);
CREATE OR REPLACE MACRO attr_get(a, k) AS (list_filter(attr_list(a), lambda x: x.key = k)[1].value.json_extract_string('stringValue'));
-- NB: a dotted path needs the '$.' prefix, otherwise DuckDB reads it as one literal key and returns NULL silently.
CREATE OR REPLACE MACRO jstr(j, p) AS json_extract_string(j, '$.' || p);
CREATE OR REPLACE MACRO jns(j, p) AS make_timestamp_ns(jstr(j, p)::BIGINT);
CREATE OR REPLACE VIEW spans_raw AS
WITH r AS (SELECT unnest(resourceSpans) rs FROM read_json('data/traces.jsonl', format='newline_delimited', maximum_object_size=134217728,
             columns={resourceSpans: 'STRUCT(resource STRUCT(attributes JSON), scopeSpans STRUCT(spans JSON[])[])[]'})),
     s AS (SELECT rs.resource.attributes AS ra, unnest(rs.scopeSpans) ss FROM r),
     p AS (SELECT ra, unnest(ss.spans) sp FROM s)
SELECT jstr(sp,'traceId') AS trace_id, jstr(sp,'spanId') AS span_id, nullif(jstr(sp,'parentSpanId'),'') AS parent_span_id, jstr(sp,'name') AS name,
       jstr(sp,'kind')::INTEGER AS kind, coalesce(jstr(sp,'status.code'),'0')::INTEGER AS status_code,
       jns(sp,'startTimeUnixNano') AS start_ts, jns(sp,'endTimeUnixNano') AS end_ts,
       (jstr(sp,'endTimeUnixNano')::BIGINT - jstr(sp,'startTimeUnixNano')::BIGINT) / 1e9 AS dur_s,
       attr_get(ra, 'service.name') AS service_name, attr_obj(ra) AS res, attr_obj(json_extract(sp,'attributes')) AS attrs,
       coalesce(json_extract(sp,'links'), '[]'::JSON) AS links
FROM p;
CREATE OR REPLACE VIEW spans AS SELECT DISTINCT ON (trace_id, span_id) * FROM spans_raw;
CREATE OR REPLACE VIEW logs AS
WITH r AS (SELECT unnest(resourceLogs) rl FROM read_json('data/logs.jsonl', format='newline_delimited', maximum_object_size=134217728,
             columns={resourceLogs: 'STRUCT(resource STRUCT(attributes JSON), scopeLogs STRUCT(logRecords JSON[])[])[]'})),
     s AS (SELECT rl.resource.attributes AS ra, unnest(rl.scopeLogs) sl FROM r),
     p AS (SELECT ra, unnest(sl.logRecords) lr FROM s)
SELECT jns(lr,'timeUnixNano') AS ts, jstr(lr,'eventName') AS event_name, jstr(lr,'body.stringValue') AS body, nullif(jstr(lr,'traceId'),'') AS trace_id,
       attr_get(ra, 'service.name') AS service_name, attr_obj(ra) AS res, attr_obj(json_extract(lr,'attributes')) AS attrs
FROM p;
CREATE OR REPLACE VIEW hist AS
WITH r AS (SELECT unnest(resourceMetrics) rm FROM read_json('data/metrics.jsonl', format='newline_delimited', maximum_object_size=134217728,
             columns={resourceMetrics: 'STRUCT(resource STRUCT(attributes JSON), scopeMetrics STRUCT(metrics JSON[])[])[]'})),
     s AS (SELECT rm.resource.attributes AS ra, unnest(rm.scopeMetrics) sm FROM r),
     m AS (SELECT ra, unnest(sm.metrics) mt FROM s WHERE true),
     d AS (SELECT ra, jstr(mt,'name') AS name, jstr(mt,'unit') AS unit, jstr(mt,'histogram.aggregationTemporality')::INTEGER AS temporality,
                  unnest(from_json(json_extract(mt,'$.histogram.dataPoints'), '["JSON"]')) AS dp
           FROM m WHERE json_extract(mt,'histogram') IS NOT NULL)
SELECT jns(dp,'timeUnixNano') AS ts, name, unit, jstr(dp,'count')::BIGINT AS count, jstr(dp,'sum')::DOUBLE AS sum,
       jstr(dp,'min')::DOUBLE AS min, jstr(dp,'max')::DOUBLE AS max,
       from_json(json_extract(dp,'bucketCounts'), '["BIGINT"]') AS bucket_counts, from_json(json_extract(dp,'explicitBounds'), '["DOUBLE"]') AS bounds,
       temporality, attr_get(ra, 'service.name') AS service_name, attr_obj(ra) AS res, attr_obj(json_extract(dp,'attributes')) AS attrs
FROM d;
CREATE OR REPLACE VIEW sums AS
WITH r AS (SELECT unnest(resourceMetrics) rm FROM read_json('data/metrics.jsonl', format='newline_delimited', maximum_object_size=134217728,
             columns={resourceMetrics: 'STRUCT(resource STRUCT(attributes JSON), scopeMetrics STRUCT(metrics JSON[])[])[]'})),
     s AS (SELECT rm.resource.attributes AS ra, unnest(rm.scopeMetrics) sm FROM r),
     m AS (SELECT ra, unnest(sm.metrics) mt FROM s),
     d AS (SELECT ra, jstr(mt,'name') AS name, jstr(mt,'unit') AS unit, jstr(mt,'sum.isMonotonic')::BOOLEAN AS is_monotonic,
                  jstr(mt,'sum.aggregationTemporality')::INTEGER AS temporality,
                  unnest(from_json(json_extract(mt,'$.sum.dataPoints'), '["JSON"]')) AS dp
           FROM m WHERE json_extract(mt,'sum') IS NOT NULL)
SELECT jns(dp,'timeUnixNano') AS ts, name, unit, coalesce(jstr(dp,'asDouble'), jstr(dp,'asInt'))::DOUBLE AS value, is_monotonic, temporality,
       attr_get(ra, 'service.name') AS service_name, attr_obj(ra) AS res, attr_obj(json_extract(dp,'attributes')) AS attrs
FROM d;
```

#### Q01 Command count by version
Measure: adoption of tool versions.
```sql
-- Q01 command count by tool version. Measure: adoption/rollout of versions. Input: logs view (events sh.ocx.command, grim.command).
SELECT service_name AS tool, res->>'service.version' AS version, count(*) AS commands,
       round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY service_name), 1) AS pct_of_tool
FROM logs
WHERE event_name IN ('sh.ocx.command', 'grim.command')
GROUP BY service_name, res->>'service.version' ORDER BY tool, version DESC;
```
```
-- duckdb 2.0.1 variant=ext
┌─────────┬─────────┬──────────┬─────────────┐
│  tool   │ version │ commands │ pct_of_tool │
│ varchar │ varchar │  int64   │   double    │
├─────────┼─────────┼──────────┼─────────────┤
│ grim    │ 0.15.0  │       56 │        62.2 │
│ grim    │ 0.14.2  │       34 │        37.8 │
│ ocx     │ 0.9.0   │      358 │        69.5 │
│ ocx     │ 0.8.0   │      157 │        30.5 │
└─────────┴─────────┴──────────┴─────────────┘
```

#### Q02 Error rate by `error.type`
Measure: share of invocations with non-zero exit, by cause.
```sql
-- Q02 error rate by error.type. Measure: failures per command invocation, split by cause. Error = exit code <> 0.
WITH c AS (
  SELECT service_name AS tool, coalesce(attrs->>'error.type', '(none)') AS error_type, (attrs->>'process.exit.code')::INT AS exit_code
  FROM logs WHERE event_name IN ('sh.ocx.command', 'grim.command')),
tot AS (SELECT tool, count(*) AS total, count(*) FILTER (exit_code <> 0) AS failed FROM c GROUP BY tool)
SELECT c.tool, c.error_type, count(*) AS n, round(100.0 * count(*) / any_value(tot.total), 2) AS pct_of_all_commands,
       any_value(tot.total) AS tool_total, round(100.0 * any_value(tot.failed) / any_value(tot.total), 2) AS tool_error_rate_pct
FROM c JOIN tot USING (tool)
WHERE c.error_type <> '(none)'
GROUP BY c.tool, c.error_type ORDER BY c.tool, n DESC, c.error_type;
```
```
-- duckdb 2.0.1 variant=ext
┌─────────┬─────────────────┬───────┬─────────────────────┬────────────┬─────────────────────┐
│  tool   │   error_type    │   n   │ pct_of_all_commands │ tool_total │ tool_error_rate_pct │
│ varchar │     varchar     │ int64 │       double        │   int64    │       double        │
├─────────┼─────────────────┼───────┼─────────────────────┼────────────┼─────────────────────┤
│ grim    │ not_found       │     3 │                3.33 │         90 │                10.0 │
│ grim    │ auth_failed     │     2 │                2.22 │         90 │                10.0 │
│ grim    │ digest_mismatch │     2 │                2.22 │         90 │                10.0 │
│ grim    │ network_timeout │     2 │                2.22 │         90 │                10.0 │
│ ocx     │ network_timeout │    11 │                2.14 │        515 │                 6.6 │
│ ocx     │ digest_mismatch │     8 │                1.55 │        515 │                 6.6 │
│ ocx     │ not_found       │     8 │                1.55 │        515 │                 6.6 │
│ ocx     │ auth_failed     │     7 │                1.36 │        515 │                 6.6 │
└─────────┴─────────────────┴───────┴─────────────────────┴────────────┴─────────────────────┘
```

#### Q03 Duration p50 and p95 per command
Measure: exact percentiles from event records; `n >= 10` guard.
```sql
-- Q03 duration p50 / p95 per command. Measure: exact percentiles from event records (not bucketed). n>=10 guard: p95 of fewer samples is noise.
WITH c AS (
  SELECT service_name AS tool,
         coalesce(attrs->>'sh.ocx.command.name', attrs->>'grim.command.name') AS command,
         coalesce(attrs->>'sh.ocx.command.duration', attrs->>'grim.command.duration')::DOUBLE AS dur_s
  FROM logs WHERE event_name IN ('sh.ocx.command', 'grim.command'))
SELECT tool, command, count(*) AS n, round(quantile_cont(dur_s, 0.5), 3) AS p50_s, round(quantile_cont(dur_s, 0.95), 3) AS p95_s, round(max(dur_s), 3) AS max_s
FROM c GROUP BY tool, command HAVING count(*) >= 10 ORDER BY tool, p95_s DESC;
```
```
-- duckdb 2.0.1 variant=ext
┌─────────┬─────────────────┬───────┬────────┬────────┬────────┐
│  tool   │     command     │   n   │ p50_s  │ p95_s  │ max_s  │
│ varchar │     varchar     │ int64 │ double │ double │ double │
├─────────┼─────────────────┼───────┼────────┼────────┼────────┤
│ grim    │ update          │    18 │  1.416 │  2.496 │  2.812 │
│ grim    │ install         │    33 │  1.062 │  1.854 │   4.24 │
│ grim    │ add             │    14 │  0.553 │    1.3 │  1.529 │
│ grim    │ search          │    10 │  0.295 │  0.468 │  0.478 │
│ grim    │ status          │    15 │   0.09 │  0.164 │  0.166 │
│ ocx     │ package pull    │    73 │  3.016 │  9.767 │ 11.159 │
│ ocx     │ package install │   140 │  1.786 │  8.288 │  9.709 │
│ ocx     │ index update    │    54 │  0.834 │  1.757 │  2.116 │
│ ocx     │ lock            │    47 │  0.502 │  1.099 │  1.377 │
│ ocx     │ clean           │    34 │  0.382 │  0.803 │  1.155 │
│ ocx     │ package remove  │    28 │  0.298 │  0.574 │  0.628 │
│ ocx     │ package find    │    49 │  0.199 │  0.449 │  0.531 │
│ ocx     │ env             │    90 │  0.066 │  0.178 │  0.284 │
└─────────┴─────────────────┴───────┴────────┴────────┴────────┘
  13 rows                                            6 columns
```

#### Q04 Critical path of one pipeline trace
Measure: which jobs set wall clock. No dependency edges are exported, so the predecessor is the job that finished last before this one started (heuristic; exact only with dependency links).
```sql
-- Q04 critical path of one pipeline trace. No dependency edges are exported, so the predecessor of a job is the job that
-- finished last before it started (heuristic; exact only if you emit needs-links). Trace = slowest successful attempt-1 run.
SET VARIABLE trace = (SELECT trace_id FROM spans WHERE parent_span_id IS NULL AND name = 'RUN ci'
                      AND attrs->>'cicd.pipeline.result' = 'success' AND attrs->>'x.run.attempt' = '1' ORDER BY dur_s DESC LIMIT 1);
WITH RECURSIVE jobs AS (
  SELECT span_id, name, start_ts, end_ts, dur_s FROM spans
  WHERE trace_id = getvariable('trace') AND attrs->>'x.job' = 'true'),
j2 AS (SELECT j.*, (SELECT p.span_id FROM jobs p WHERE p.end_ts <= j.start_ts ORDER BY p.end_ts DESC LIMIT 1) AS pred FROM jobs j),
cp AS (
  SELECT *, 1 AS hop FROM (SELECT * FROM j2 ORDER BY end_ts DESC LIMIT 1)
  UNION ALL SELECT j.*, cp.hop + 1 FROM j2 j JOIN cp ON j.span_id = cp.pred),
root AS (SELECT dur_s, start_ts FROM spans WHERE trace_id = getvariable('trace') AND parent_span_id IS NULL)
SELECT getvariable('trace') AS trace_id, cp.hop AS hop_from_end, cp.name AS job, round(cp.dur_s, 1) AS job_s,
       round(epoch(cp.start_ts) - epoch(coalesce((SELECT end_ts FROM jobs WHERE span_id = cp.pred), root.start_ts)), 1) AS wait_before_s,
       (SELECT s.name || ' (' || round(s.dur_s, 1) || ' s)' FROM spans s WHERE s.parent_span_id = cp.span_id ORDER BY s.dur_s DESC LIMIT 1) AS slowest_step,
       round(root.dur_s, 1) AS pipeline_s
FROM cp, root ORDER BY hop_from_end DESC;
```
```
-- duckdb 2.0.1 variant=ext
┌──────────────────────────────────┬──────────────┬─────────┬────────┬───────────────┬─────────────────────────────┬────────────┐
│             trace_id             │ hop_from_end │   job   │ job_s  │ wait_before_s │        slowest_step         │ pipeline_s │
│             varchar              │    int32     │ varchar │ double │    double     │           varchar           │   double   │
├──────────────────────────────────┼──────────────┼─────────┼────────┼───────────────┼─────────────────────────────┼────────────┤
│ 832920b7c143f426372f871a45ee432d │            3 │ build   │  193.6 │           3.2 │ cargo build (164.7 s)       │      543.2 │
│ 832920b7c143f426372f871a45ee432d │            2 │ test    │  280.3 │           2.7 │ integration tests (189.2 s) │      543.2 │
│ 832920b7c143f426372f871a45ee432d │            1 │ package │   61.8 │           1.6 │ publish (27.1 s)            │      543.2 │
└──────────────────────────────────┴──────────────┴─────────┴────────┴───────────────┴─────────────────────────────┴────────────┘
```
`lint` ran in parallel and is correctly off the path; `wait_before_s` is queue time.

#### Q05 Slowest steps
Measure: where pipeline time goes, successful steps only.
```sql
-- Q05 slowest steps. Measure: where wall-clock goes, per job/step, successful steps only, across all runs.
SELECT j.name AS job, s.name AS step, count(*) AS n, round(quantile_cont(s.dur_s, 0.5), 1) AS p50_s, round(quantile_cont(s.dur_s, 0.95), 1) AS p95_s,
       round(sum(s.dur_s) / 60, 1) AS total_min
FROM spans s JOIN spans j ON s.parent_span_id = j.span_id AND s.trace_id = j.trace_id
WHERE s.attrs->>'x.step' = 'true' AND s.status_code = 1
GROUP BY ALL ORDER BY p95_s DESC LIMIT 8;
```
```
-- duckdb 2.0.1 variant=ext
┌─────────┬───────────────────┬───────┬────────┬────────┬───────────┐
│   job   │       step        │   n   │ p50_s  │ p95_s  │ total_min │
│ varchar │      varchar      │ int64 │ double │ double │  double   │
├─────────┼───────────────────┼───────┼────────┼────────┼───────────┤
│ test    │ integration tests │    24 │  138.4 │  187.1 │      57.6 │
│ build   │ cargo build       │    30 │  150.1 │  172.4 │      64.0 │
│ test    │ unit tests        │    30 │   70.1 │   78.7 │      34.7 │
│ lint    │ clippy            │    30 │   55.7 │   62.9 │      27.7 │
│ package │ publish           │    24 │   24.8 │   27.8 │      10.0 │
│ package │ ocx package pull  │    24 │   21.0 │   22.8 │       8.2 │
│ build   │ setup             │    30 │   11.9 │   13.7 │       6.0 │
│ lint    │ setup             │    30 │   11.6 │   13.4 │       5.9 │
└─────────┴───────────────────┴───────┴────────┴────────┴───────────┘
```

#### Q06 Duration regression between two commits
Measure: step slowdown, base `a1b2c3d` versus head `e4f5a6b`. Generator slowed `integration tests` 40 percent and `cargo build` 12 percent; flag needs at least 5 samples a side and non-overlapping IQRs (head p25 above base p75): no distribution assumption on right-skewed durations.
```sql
-- Q06 duration regression between two commits. Flag only when both sides have >=5 samples and the interquartile ranges do not overlap
-- (head p25 > base p75): robust to the long tail, no distribution assumption. Parameters: the two revisions.
SET VARIABLE base = 'a1b2c3d'; SET VARIABLE head = 'e4f5a6b';
WITH st AS (
  SELECT s.res->>'vcs.ref.head.revision' AS rev, j.name AS job, s.name AS step, s.dur_s
  FROM spans s JOIN spans j ON s.parent_span_id = j.span_id AND s.trace_id = j.trace_id
  WHERE s.attrs->>'x.step' = 'true' AND s.status_code = 1 AND s.trace_id IN (SELECT trace_id FROM spans WHERE res->>'vcs.ref.head.revision' IN (getvariable('base'), getvariable('head'))) ),
agg AS (
  SELECT job, step,
    count(*) FILTER (rev = getvariable('base')) AS n_base, count(*) FILTER (rev = getvariable('head')) AS n_head,
    quantile_cont(dur_s, 0.5) FILTER (rev = getvariable('base')) AS p50_base, quantile_cont(dur_s, 0.5) FILTER (rev = getvariable('head')) AS p50_head,
    quantile_cont(dur_s, 0.75) FILTER (rev = getvariable('base')) AS p75_base, quantile_cont(dur_s, 0.25) FILTER (rev = getvariable('head')) AS p25_head
  FROM st GROUP BY job, step)
SELECT job, step, n_base, n_head, round(p50_base, 1) AS p50_base_s, round(p50_head, 1) AS p50_head_s,
       round(p50_head - p50_base, 1) AS delta_s, round(p50_head / p50_base, 2) AS ratio,
       (n_base >= 5 AND n_head >= 5 AND p25_head > p75_base) AS regression
FROM agg ORDER BY ratio DESC, job, step;
```
```
-- duckdb 2.0.1 variant=ext
┌─────────┬───────────────────┬────────┬────────┬────────────┬────────────┬─────────┬────────┬────────────┐
│   job   │       step        │ n_base │ n_head │ p50_base_s │ p50_head_s │ delta_s │ ratio  │ regression │
│ varchar │      varchar      │ int64  │ int64  │   double   │   double   │ double  │ double │  boolean   │
├─────────┼───────────────────┼────────┼────────┼────────────┼────────────┼─────────┼────────┼────────────┤
│ test    │ integration tests │     12 │     12 │      120.6 │      167.2 │    46.6 │   1.39 │ true       │
│ package │ download artifact │     12 │     12 │        7.6 │        8.5 │     1.0 │   1.13 │ false      │
│ build   │ cargo build       │     14 │     16 │      139.3 │      154.4 │    15.1 │   1.11 │ false      │
│ build   │ checkout          │     14 │     16 │        5.6 │        5.9 │     0.3 │   1.06 │ false      │
│ test    │ download artifact │     14 │     16 │        7.7 │        8.0 │     0.4 │   1.05 │ false      │
│ test    │ unit tests        │     14 │     16 │       67.4 │       71.1 │     3.7 │   1.05 │ false      │
│ build   │ upload artifact   │     14 │     16 │        9.1 │        9.4 │     0.3 │   1.04 │ false      │
│ package │ ocx package pull  │     12 │     12 │       20.4 │       21.1 │     0.8 │   1.04 │ false      │
│ lint    │ setup             │     14 │     16 │       11.5 │       11.7 │     0.2 │   1.02 │ false      │
│ test    │ checkout          │     14 │     16 │        6.1 │        6.2 │     0.1 │   1.02 │ false      │
│ build   │ setup             │     14 │     16 │       11.9 │       11.8 │    -0.0 │    1.0 │ false      │
│ lint    │ clippy            │     14 │     16 │       55.7 │       55.9 │     0.1 │    1.0 │ false      │
│ lint    │ checkout          │     14 │     16 │        6.1 │        6.0 │    -0.1 │   0.99 │ false      │
│ package │ checkout          │     12 │     12 │        6.2 │        5.8 │    -0.3 │   0.95 │ false      │
│ package │ publish           │     12 │     12 │       25.7 │       24.3 │    -1.3 │   0.95 │ false      │
└─────────┴───────────────────┴────────┴────────┴────────────┴────────────┴─────────┴────────┴────────────┘
  15 rows                                                                                       9 columns
```
`cargo build` (ratio 1.11) is real but not flagged; report the `ratio` column as well as the flag.

#### Q07 Rerun and flake rate
Measure: share of runs that failed first and passed on rerun of the same revision. A rerun is a new trace, so group by run id.
```sql
-- Q07 rerun and flake rate. A run id with a second attempt = rerun. Flake = attempt 1 failed, attempt 2 passed on the SAME revision.
-- Failing step = the error-status step span of attempt 1. Reruns are separate traces (linked): group by run id, never by trace id.
WITH r AS (
  SELECT attrs->>'cicd.pipeline.run.id' AS run_id, (attrs->>'x.run.attempt')::INT AS attempt, attrs->>'cicd.pipeline.result' AS result,
         res->>'vcs.ref.head.revision' AS rev, trace_id
  FROM spans WHERE parent_span_id IS NULL AND name = 'RUN ci'),
a AS (SELECT run_id, rev, max(attempt) AS attempts, bool_or(attempt = 1 AND result = 'failure') AS first_failed,
             bool_or(attempt > 1 AND result = 'success') AS passed_on_rerun FROM r GROUP BY run_id, rev),
f AS (SELECT r.run_id, s.name AS failing_step FROM r JOIN spans s ON s.trace_id = r.trace_id AND s.status_code = 2 AND s.attrs->>'x.step' = 'true' WHERE r.attempt = 1)
SELECT 'ALL' AS failing_step, count(*) AS runs, count(*) FILTER (attempts > 1) AS reruns, count(*) FILTER (first_failed) AS first_attempt_failed,
       count(*) FILTER (first_failed AND passed_on_rerun) AS flaked, round(100.0 * count(*) FILTER (first_failed AND passed_on_rerun) / count(*), 1) AS flake_pct_of_runs
FROM a
UNION ALL
SELECT f.failing_step, count(*), count(*) FILTER (attempts > 1), count(*), count(*) FILTER (passed_on_rerun), round(100.0 * count(*) FILTER (passed_on_rerun) / count(*), 1)
FROM f JOIN a USING (run_id) GROUP BY f.failing_step;
```
```
-- duckdb 2.0.1 variant=ext
┌───────────────────┬───────┬────────┬──────────────────────┬────────┬───────────────────┐
│   failing_step    │ runs  │ reruns │ first_attempt_failed │ flaked │ flake_pct_of_runs │
│      varchar      │ int64 │ int64  │        int64         │ int64  │      double       │
├───────────────────┼───────┼────────┼──────────────────────┼────────┼───────────────────┤
│ ALL               │    24 │      6 │                    6 │      6 │              25.0 │
│ integration tests │     6 │      6 │                    6 │      6 │             100.0 │
└───────────────────┴───────┴────────┴──────────────────────┴────────┴───────────────────┘
```

#### Q08 Cache hit versus miss duration
Measure: time saved by the cache. The ocx half joins package records to their command record on (timestamp, resource) because no invocation id exists today: fragile, and a schema finding. The Bazel half is a plain span query.
```sql
-- Q08 cache hit versus miss duration, two sources. (a) ocx package records joined to their command record: same resource and same
-- timestamp = same request (no invocation id exists today, which is why it is fragile; see report). (b) bazel target spans.
WITH pk AS (SELECT ts, res::VARCHAR AS rk, (attrs->>'sh.ocx.package.store_hit')::BOOLEAN AS store_hit FROM logs WHERE event_name = 'sh.ocx.package'),
cmd AS (SELECT ts, res::VARCHAR AS rk, (attrs->>'sh.ocx.command.duration')::DOUBLE AS dur_s FROM logs WHERE event_name = 'sh.ocx.command')
SELECT 'ocx package command' AS source, store_hit AS cache_hit, count(*) AS n, round(quantile_cont(dur_s, 0.5), 2) AS p50_s, round(quantile_cont(dur_s, 0.95), 2) AS p95_s
FROM pk JOIN cmd USING (ts, rk) GROUP BY store_hit
UNION ALL
SELECT 'bazel target', (attrs->>'bazel.cache.hit')::BOOLEAN, count(*), round(quantile_cont(dur_s, 0.5), 3), round(quantile_cont(dur_s, 0.95), 3)
FROM spans WHERE attrs->>'bazel.target' IS NOT NULL GROUP BY 2 ORDER BY 1, 2;
```
```
-- duckdb 2.0.1 variant=ext
┌─────────────────────┬───────────┬───────┬────────┬────────┐
│       source        │ cache_hit │   n   │ p50_s  │ p95_s  │
│       varchar       │  boolean  │ int64 │ double │ double │
├─────────────────────┼───────────┼───────┼────────┼────────┤
│ bazel target        │ false     │    84 │  4.987 │ 14.967 │
│ bazel target        │ true      │    96 │  0.033 │  0.057 │
│ ocx package command │ false     │    68 │   6.09 │   9.66 │
│ ocx package command │ true      │   145 │   1.69 │   3.85 │
└─────────────────────┴───────────┴───────┴────────┴────────┘
```

#### Q09 CI versus human split
Measure: who runs the tool and whether CI fails more. grim CI error rate comes from 24 commands: small sample.
```sql
-- Q09 CI versus human split. ocx: resource sh.ocx.ci.provider present = CI. grim: attribute grim.ci. Same question, two vocabularies (see report).
WITH c AS (
  SELECT service_name AS tool,
         CASE WHEN service_name = 'ocx' THEN res->>'sh.ocx.ci.provider' IS NOT NULL ELSE (attrs->>'grim.ci')::BOOLEAN END AS is_ci,
         (attrs->>'process.exit.code')::INT AS exit_code,
         coalesce(attrs->>'sh.ocx.command.duration', attrs->>'grim.command.duration')::DOUBLE AS dur_s
  FROM logs WHERE event_name IN ('sh.ocx.command', 'grim.command'))
SELECT tool, CASE WHEN is_ci THEN 'ci' ELSE 'human' END AS actor, count(*) AS commands,
       round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY tool), 1) AS pct_of_tool,
       round(100.0 * count(*) FILTER (exit_code <> 0) / count(*), 1) AS error_pct, round(quantile_cont(dur_s, 0.5), 2) AS p50_s
FROM c GROUP BY tool, is_ci ORDER BY tool, actor;
```
```
-- duckdb 2.0.1 variant=ext
┌─────────┬─────────┬──────────┬─────────────┬───────────┬────────┐
│  tool   │  actor  │ commands │ pct_of_tool │ error_pct │ p50_s  │
│ varchar │ varchar │  int64   │   double    │  double   │ double │
├─────────┼─────────┼──────────┼─────────────┼───────────┼────────┤
│ grim    │ ci      │       24 │        26.7 │      25.0 │   0.85 │
│ grim    │ human   │       66 │        73.3 │       4.5 │   0.71 │
│ ocx     │ ci      │      255 │        49.5 │       8.2 │   0.56 │
│ ocx     │ human   │      260 │        50.5 │       5.0 │   0.75 │
└─────────┴─────────┴──────────┴─────────────┴───────────┴────────┘
```

#### Q10 Expected-count and duplicate check
Measure: delivery completeness against `manifest.csv`, plus duplicate span rows.
```sql
-- Q10 expected-count check and duplicate check. manifest.csv = what the pipeline says it ran (ocx calls per run id and attempt).
-- received = ocx command records carrying that cicd.pipeline.run.id. Also: spans delivered twice (retry after timeout).
WITH exp AS (SELECT run_id::VARCHAR AS run_id, sum(expected_ocx_calls) AS expected FROM read_csv('manifest.csv') GROUP BY 1),
got AS (SELECT res->>'cicd.pipeline.run.id' AS run_id, count(*) AS received FROM logs WHERE event_name = 'sh.ocx.command' AND res->>'cicd.pipeline.run.id' IS NOT NULL GROUP BY 1)
SELECT count(*) AS runs, sum(expected) AS expected, sum(coalesce(received, 0)) AS received,
       sum(expected) - sum(coalesce(received, 0)) AS missing, round(100.0 * (sum(expected) - sum(coalesce(received, 0))) / sum(expected), 2) AS missing_pct,
       count(*) FILTER (coalesce(received, 0) < expected) AS runs_short, count(*) FILTER (coalesce(received, 0) > expected) AS runs_over
FROM exp LEFT JOIN got USING (run_id);
SELECT count(*) AS span_rows, count(DISTINCT (trace_id, span_id)) AS distinct_spans, count(*) - count(DISTINCT (trace_id, span_id)) AS duplicate_rows FROM spans_raw;
```
```
-- duckdb 2.0.1 variant=ext
┌───────┬──────────┬──────────┬─────────┬─────────────┬────────────┬───────────┐
│ runs  │ expected │ received │ missing │ missing_pct │ runs_short │ runs_over │
│ int64 │  int128  │  int128  │ int128  │   double    │   int64    │   int64   │
├───────┼──────────┼──────────┼─────────┼─────────────┼────────────┼───────────┤
│    24 │      276 │      255 │      21 │        7.61 │         14 │         0 │
└───────┴──────────┴──────────┴─────────┴─────────────┴────────────┴───────────┘

┌───────────┬────────────────┬────────────────┐
│ span_rows │ distinct_spans │ duplicate_rows │
│   int64   │     int64      │     int64      │
├───────────┼────────────────┼────────────────┤
│       782 │            762 │             20 │
└───────────┴────────────────┴────────────────┘
```
The 21 missing equal the 21 withheld records; 14 of 24 runs came up short, none over; 782 rows are 762 distinct spans.

#### Q11 p95 from delta histograms
Measure: what a metrics backend can know; compare with Q03.
```sql
-- Q11 p95 from delta histograms (what a metrics backend can know): merge bucket counts, interpolate like Prometheus histogram_quantile.
-- Compare with Q03 (exact). Error is bounded by bucket width; bounds here: 0.05,0.1,0.25,0.5,1,2.5,5,10,30,+Inf.
WITH raw AS (SELECT service_name AS tool, attrs->>(service_name || '.command.name') AS cmd, bounds, bucket_counts FROM hist WHERE name IN ('ocx.command.duration', 'grim.command.duration')),
b AS (SELECT tool, cmd, bounds, unnest(bucket_counts) AS c, unnest(range(len(bucket_counts))) AS i FROM raw),
m AS (SELECT tool, cmd, i, any_value(bounds) AS bounds, sum(c) AS c FROM b GROUP BY tool, cmd, i),
cum AS (SELECT *, sum(c) OVER (PARTITION BY tool, cmd ORDER BY i) AS cc, sum(c) OVER (PARTITION BY tool, cmd) AS total FROM m),
hit AS (SELECT *, row_number() OVER (PARTITION BY tool, cmd ORDER BY i) AS rn FROM cum WHERE cc >= 0.95 * total)
SELECT tool, cmd AS command, total AS n,
  round(CASE WHEN i >= len(bounds) THEN bounds[len(bounds)]
       ELSE coalesce(bounds[i], 0) + (bounds[i + 1] - coalesce(bounds[i], 0)) * (0.95 * total - (cc - c)) / c END, 3) AS p95_s_from_buckets
FROM hit WHERE rn = 1 AND total >= 10 ORDER BY tool, p95_s_from_buckets DESC;
```
```
-- duckdb 2.0.1 variant=ext
┌─────────┬─────────────────┬────────┬────────────────────┐
│  tool   │     command     │   n    │ p95_s_from_buckets │
│ varchar │     varchar     │ int128 │       double       │
├─────────┼─────────────────┼────────┼────────────────────┤
│ grim    │ update          │     18 │               2.75 │
│ grim    │ install         │     33 │              2.449 │
│ grim    │ add             │     14 │              1.975 │
│ grim    │ search          │     10 │              0.482 │
│ grim    │ status          │     15 │              0.228 │
│ ocx     │ package pull    │     76 │               11.0 │
│ ocx     │ package install │    146 │              8.926 │
│ ocx     │ index update    │     55 │              2.257 │
│ ocx     │ lock            │     48 │                1.6 │
│ ocx     │ clean           │     34 │              0.961 │
│ ocx     │ package remove  │     30 │              0.893 │
│ ocx     │ package find    │     51 │               0.49 │
│ ocx     │ env             │     96 │               0.22 │
└─────────┴─────────────────┴────────┴────────────────────┘
  13 rows                                       4 columns
```
`n` is larger than Q03 (76 against 73 for `package pull`): metrics counted the dropped records. `package pull` p95: 9.767 s exact, 11.0 s from buckets; `package install` 8.288 against 8.926.

#### Q12 Join CI spans to ocx usage records without a trace id
Measure: share of each job spent inside ocx commands, joined on the resource attributes ocx already emits (`cicd.pipeline.run.id`, `cicd.pipeline.task.name`). Attempt is absent on the log side, so per-run sums include both attempts.
```sql
-- Q12 join CI spans to ocx usage records WITHOUT a trace id: shared cicd.pipeline.run.id + job name (resource attrs on both sides).
-- Measure: how much of each job's wall time is spent inside ocx commands (sum of ocx command durations / job p50). Attempt is not on the log side, so
-- per-run sums cover both attempts; restrict to attempt-1 jobs for the denominator.
WITH jobs AS (SELECT attrs->>'cicd.pipeline.task.run.id' AS tid, split_part(attrs->>'cicd.pipeline.task.run.id', '-', 1) AS run_id, name AS job, dur_s
              FROM spans WHERE attrs->>'x.job' = 'true' AND split_part(attrs->>'cicd.pipeline.task.run.id', '-', 2) = '1'),
ocx AS (SELECT res->>'cicd.pipeline.run.id' AS run_id, res->>'cicd.pipeline.task.name' AS job, count(*) AS calls, sum((attrs->>'sh.ocx.command.duration')::DOUBLE) AS ocx_s
        FROM logs WHERE event_name = 'sh.ocx.command' AND res->>'cicd.pipeline.run.id' IS NOT NULL GROUP BY 1, 2)
SELECT job, count(*) AS job_runs, round(quantile_cont(dur_s, 0.5), 1) AS job_p50_s, round(avg(ocx_s), 1) AS avg_ocx_s_per_run, round(avg(calls), 1) AS avg_ocx_calls,
       round(100 * avg(ocx_s / dur_s), 1) AS ocx_pct_of_job
FROM jobs LEFT JOIN ocx USING (run_id, job) GROUP BY job ORDER BY ocx_pct_of_job DESC NULLS LAST;
```
```
-- duckdb 2.0.1 variant=ext
┌─────────┬──────────┬───────────┬───────────────────┬───────────────┬────────────────┐
│   job   │ job_runs │ job_p50_s │ avg_ocx_s_per_run │ avg_ocx_calls │ ocx_pct_of_job │
│ varchar │  int64   │  double   │      double       │    double     │     double     │
├─────────┼──────────┼───────────┼───────────────────┼───────────────┼────────────────┤
│ package │       18 │      60.2 │               4.6 │           3.7 │            7.6 │
│ lint    │       24 │      74.2 │               1.7 │           1.2 │            2.3 │
│ test    │       24 │     209.9 │               3.6 │           3.3 │            1.8 │
│ build   │       24 │     180.4 │               2.7 │           2.4 │            1.5 │
└─────────┴──────────┴───────────┴───────────────────┴───────────────┴────────────────┘
```

### 7. PromQL, LogQL, TraceQL ports on otel-lgtm

Commands: `python3 $S/lgtm/prom_run.py $S/lgtm/promql.txt`, `python3 $S/lgtm/loki_run.py $S/lgtm/logql.txt`, `python3 $S/lgtm/tempo_run.py $S/lgtm/traceql.txt`. Prometheus runs with `--web.enable-otlp-receiver` and promotes `service.name`, `service.version`, `host.name` (read from `/otel-lgtm/prometheus.yaml`). Behaviour matches the [Prometheus OTLP guide](https://prometheus.io/docs/guides/opentelemetry/): receiver off by default, `UnderscoreEscapingWithSuffixes` default, `target_info` only with `service.name` or `service.instance.id`, `info()` behind `--enable-feature=promql-experimental-functions`.

#### 7.1 PromQL (`ocx_command_duration_seconds_*`, `ocx_package_requests_total`)

```
### P1a: command count by version (last_over_time)
sum by (job, service_version) (last_over_time(ocx_command_duration_seconds_count[2h]))
   {"job": "ocx", "service_version": "0.8.0"} 162.0
   {"job": "ocx", "service_version": "0.9.0"} 374.0
### P1b: command count by version (increase, undercounts first sample per series)
sum by (job, service_version) (increase(ocx_command_duration_seconds_count[2h]))
   {"job": "ocx", "service_version": "0.8.0"} 148.9188
   {"job": "ocx", "service_version": "0.9.0"} 356.0
### P1c: instant query without range (stale series vanish after 5 min)
sum by (job, service_version) (ocx_command_duration_seconds_count)
   (empty result)
### P1d: join to target_info on job only (expect many-to-many error)
sum by (job) (last_over_time(ocx_command_duration_seconds_count[2h])) * on (job) group_left (service_version) target_info
   (empty result)
### P1e: info() enrichment (needs feature flag promql-experimental-functions)
sum by (job, service_version) (info(last_over_time(ocx_command_duration_seconds_count[2h]), {service_version=~".+"}))
   HTTP 400 invalid parameter "query": 1:32: parse error: function "info" is not enabled
### P2: error rate by error.type, ocx
sum by (error_type) (last_over_time(ocx_command_duration_seconds_count{error_type!=""}[2h])) / ignoring (error_type) group_left sum(last_over_time(ocx_command_duration_seconds_count[2h]))
   {"error_type": "auth_failed"} 0.0131
   {"error_type": "digest_mismatch"} 0.0168
   {"error_type": "network_timeout"} 0.0205
   {"error_type": "not_found"} 0.0187
### P2b: overall error rate, ocx
sum(last_over_time(ocx_command_duration_seconds_count{error_type!=""}[2h])) / sum(last_over_time(ocx_command_duration_seconds_count[2h]))
   {} 0.069
### P3: p95 per command from buckets, ocx
histogram_quantile(0.95, sum by (le, ocx_command_name) (last_over_time(ocx_command_duration_seconds_bucket[2h])))
   {"ocx_command_name": "clean"} 0.9611
   {"ocx_command_name": "env"} 0.22
   {"ocx_command_name": "index update"} 2.2574
   {"ocx_command_name": "lock"} 1.6
   {"ocx_command_name": "package find"} 0.4902
   {"ocx_command_name": "package install"} 8.9265
   {"ocx_command_name": "package pull"} 11.0
   {"ocx_command_name": "package remove"} 0.8929
### P3b: p50 per command from buckets, ocx
histogram_quantile(0.5, sum by (le, ocx_command_name) (last_over_time(ocx_command_duration_seconds_bucket[2h])))
   {"ocx_command_name": "clean"} 0.3971
   {"ocx_command_name": "env"} 0.0698
   {"ocx_command_name": "index update"} 0.825
   {"ocx_command_name": "lock"} 0.5238
   {"ocx_command_name": "package find"} 0.2068
   {"ocx_command_name": "package install"} 2.1
   {"ocx_command_name": "package pull"} 3.2609
   {"ocx_command_name": "package remove"} 0.3462
### P5: package store hit vs miss count (store_hit label)
sum by (store_hit) (last_over_time(ocx_package_requests_total[2h]))
   {"store_hit": "false"} 70.0
   {"store_hit": "true"} 151.0
### P5b: store hit ratio
sum(last_over_time(ocx_package_requests_total{store_hit="true"}[2h])) / sum(last_over_time(ocx_package_requests_total[2h]))
   {} 0.6833
### P9: CI vs human split, ocx (ci label)
sum by (ci) (last_over_time(ocx_command_duration_seconds_count[2h]))
   {"ci": "false"} 260.0
   {"ci": "true"} 276.0
### P1d2: join to target_info made non-stale; two target_info series share job=ocx
sum by (job) (last_over_time(ocx_command_duration_seconds_count[2h])) * on (job) group_left (service_version) last_over_time(target_info[2h])
   HTTP 422 found duplicate series for the match group {job="grim"} on the right hand-side of the operation: [{__name__="target_info", job="grim", service_name="grim", service_version="0.14.2"}, {__name__="target
### P1d3: target_info series as stored for ocx
last_over_time(target_info{job="ocx"}[2h])
   {"__name__": "target_info", "job": "ocx", "service_name": "ocx", "service_version": "0.8.0"} 1.0
   {"__name__": "target_info", "job": "ocx", "service_name": "ocx", "service_version": "0.9.0"} 1.0
### P1f: service_version is already a label here (lgtm promotes it): no join needed
count by (service_version) (last_over_time(ocx_command_duration_seconds_count[2h]))
   {"service_version": "0.8.0"} 29.0
   {"service_version": "0.9.0"} 37.0
```

- `P1c` instant selector is empty: series are stale 5 minutes after their last sample; wrap in `last_over_time`.
- `P1a` against `P1b`: 162 and 374 (sum 536, the true pushed count) against 148.9 and 356.0; `increase` cannot see the first sample of a delta-to-cumulative series.
- `P1d` (join `target_info` on `job`) is empty (stale); `P1d2` made non-stale fails 422 `found duplicate series for the match group {job="grim"} on the right hand-side`: two `target_info` series share `job`, differing only in `service_version` (no `service.instance.id`). `P1e`: `function "info" is not enabled`. Promote `service.version` to a label instead.
- `P3` equals Q11 to three decimals.

#### 7.2 LogQL (structured metadata)

```
### L1: command count by version
sum by (service_version) (count_over_time({service_name="ocx"} | sh_ocx_command_name != "" [2h]))
   {"service_version": "0.8.0"} 157.0
   {"service_version": "0.9.0"} 358.0
   series: 2 sum: 515.0
### L1b: same, grim
sum by (service_version) (count_over_time({service_name="grim"} | grim_command_name != "" [2h]))
   {"service_version": "0.14.2"} 34.0
   {"service_version": "0.15.0"} 56.0
   series: 2 sum: 90.0
### L2: error count by error.type, ocx
sum by (error_type) (count_over_time({service_name="ocx"} | sh_ocx_command_name != "" | error_type != "" [2h]))
   {"error_type": "auth_failed"} 7.0
   {"error_type": "digest_mismatch"} 8.0
   {"error_type": "network_timeout"} 11.0
   {"error_type": "not_found"} 8.0
   series: 4 sum: 34.0
### L2b: error rate by error.type, ocx (ratio of two metric queries)
sum by (error_type) (count_over_time({service_name="ocx"} | sh_ocx_command_name != "" | error_type != "" [2h])) / on () group_left sum(count_over_time({service_name="ocx"} | sh_ocx_command_name != "" [2h]))
   {"error_type": "auth_failed"} 0.0136
   {"error_type": "digest_mismatch"} 0.0155
   {"error_type": "network_timeout"} 0.0214
   {"error_type": "not_found"} 0.0155
   series: 4 sum: 0.066
### L3: p95 duration per command, ocx (unwrap structured metadata)
quantile_over_time(0.95, {service_name="ocx"} | sh_ocx_command_name != "" | unwrap sh_ocx_command_duration | __error__="" [2h]) by (sh_ocx_command_name)
   {"sh_ocx_command_name": "clean"} 0.8028
   {"sh_ocx_command_name": "env"} 0.1776
   {"sh_ocx_command_name": "index update"} 1.7572
   {"sh_ocx_command_name": "lock"} 1.0989
   {"sh_ocx_command_name": "package find"} 0.4485
   {"sh_ocx_command_name": "package install"} 8.2876
   {"sh_ocx_command_name": "package pull"} 9.7665
   {"sh_ocx_command_name": "package remove"} 0.5738
   series: 8 sum: 22.913
### L3b: p50 duration per command, ocx
quantile_over_time(0.5, {service_name="ocx"} | sh_ocx_command_name != "" | unwrap sh_ocx_command_duration | __error__="" [2h]) by (sh_ocx_command_name)
   {"sh_ocx_command_name": "clean"} 0.3821
   {"sh_ocx_command_name": "env"} 0.0655
   {"sh_ocx_command_name": "index update"} 0.8337
   {"sh_ocx_command_name": "lock"} 0.5022
   {"sh_ocx_command_name": "package find"} 0.199
   {"sh_ocx_command_name": "package install"} 1.7865
   {"sh_ocx_command_name": "package pull"} 3.0163
   {"sh_ocx_command_name": "package remove"} 0.2979
   series: 8 sum: 7.0834
### L5: package records by store_hit
sum by (sh_ocx_package_store_hit) (count_over_time({service_name="ocx"} | sh_ocx_package != "" [2h]))
   {"sh_ocx_package_store_hit": "false"} 68.0
   {"sh_ocx_package_store_hit": "true"} 145.0
   series: 2 sum: 213.0
### L5b: mean download duration on misses (weighted: sum / count)
sum(sum_over_time({service_name="ocx"} | sh_ocx_package != "" | unwrap sh_ocx_package_download_duration | __error__="" [2h])) / sum(count_over_time({service_name="ocx"} | sh_ocx_package != "" | sh_ocx_package_download_duration != "" [2h]))
   {} 3.5301
   series: 1 sum: 3.5301
### L9: CI provider split
sum by (sh_ocx_ci_provider) (count_over_time({service_name="ocx"} | sh_ocx_command_name != "" [2h]))
   {"sh_ocx_ci_provider": "github"} 255.0
   {} 260.0
   series: 2 sum: 515.0
### L10: expected-count check per run id (received side)
sum by (cicd_pipeline_run_id) (count_over_time({service_name="ocx"} | sh_ocx_command_name != "" | cicd_pipeline_run_id != "" [2h]))
   {"cicd_pipeline_run_id": "9000000001"} 15.0
   {"cicd_pipeline_run_id": "9000000002"} 9.0
   {"cicd_pipeline_run_id": "9000000003"} 10.0
   {"cicd_pipeline_run_id": "9000000004"} 8.0
   {"cicd_pipeline_run_id": "9000000005"} 10.0
   {"cicd_pipeline_run_id": "9000000006"} 10.0
   {"cicd_pipeline_run_id": "9000000007"} 10.0
   {"cicd_pipeline_run_id": "9000000008"} 16.0
   {"cicd_pipeline_run_id": "9000000009"} 10.0
   {"cicd_pipeline_run_id": "9000000010"} 10.0
   {"cicd_pipeline_run_id": "9000000011"} 9.0
   {"cicd_pipeline_run_id": "9000000012"} 9.0
   {"cicd_pipeline_run_id": "9000000013"} 10.0
   {"cicd_pipeline_run_id": "9000000014"} 10.0
   {"cicd_pipeline_run_id": "9000000015"} 15.0
   {"cicd_pipeline_run_id": "9000000016"} 9.0
   {"cicd_pipeline_run_id": "9000000017"} 10.0
   {"cicd_pipeline_run_id": "9000000018"} 13.0
   {"cicd_pipeline_run_id": "9000000019"} 8.0
   {"cicd_pipeline_run_id": "9000000020"} 15.0
   {"cicd_pipeline_run_id": "9000000021"} 7.0
   {"cicd_pipeline_run_id": "9000000022"} 9.0
   {"cicd_pipeline_run_id": "9000000023"} 8.0
   {"cicd_pipeline_run_id": "9000000024"} 15.0
   series: 24 sum: 255.0
```

- Counts equal DuckDB (515; 157/358; 34 errors; 213 package records, 68 miss and 145 hit; 255 in CI). `package pull` p95 9.7665 equals Q03 9.767 (exact `unwrap`).
- [Loki OTLP](https://grafana.com/docs/loki/latest/send-data/otel/): a default list of resource attributes becomes index labels, the rest structured metadata, dots become underscores. Observed: only `service_name` is a label; `sh.ocx.command.name` is `sh_ocx_command_name`; `eventName` is absent and the line body empty. Select events with `| sh_ocx_command_name != ""`.
- `L2b` needs `/ on () group_left`; `scalar()` is a parse error. `L5b` as bare `avg_over_time` returns 68 series; weighted mean is `sum(sum_over_time)/sum(count_over_time)` = 3.5301 s.

#### 7.3 TraceQL (Tempo 3.1.1)

```
### T1: failed step spans
{ span.x.step = true && status = error }
   traces: 12  matched spans: 12
### T2: slow steps over 150 s
{ span.x.step = true && duration > 150s }
   traces: 36  matched spans: 48
### T3: attempt-2 pipeline roots
{ name = "RUN ci" && span.x.run.attempt = 2 }
   traces: 12  matched spans: 12
### T4: bazel cache misses over 5 s
{ span.bazel.cache.hit = false && duration > 5s }
   traces: 16  matched spans: 84
### T5: p50 integration tests by revision
{ span.x.step = true && name = "integration tests" } | quantile_over_time(duration, .5) by (resource.vcs.ref.head.revision)
   HTTP 500 end must be greater than start

### T6: p50 bazel target by cache hit
{ span.bazel.target != nil } | quantile_over_time(duration, .5) by (span.bazel.cache.hit)
   HTTP 500 end must be greater than start

### T7: error rate of steps
100 * ({ span.x.step = true && status = error } | rate()) / ({ span.x.step = true } | rate())
   HTTP 500 end must be greater than start
```

- The otel-lgtm Tempo config (`query_backend_after: 15m0s`, `complete_block_timeout: 20m0s`, `block_builder consume_cycle_duration: 5m0s`) returned 0 traces for the back-dated data until the blocks aged: at 01:17 `{}` gave 0; the first block's `meta.json` had `startTime` 01:07:15 after `endTime` 00:56:27. The data was replayed (`lgtm/replay_traces.py`, timestamps shifted to now, trace ids re-hashed) and then both copies became searchable, which is why counts above are doubled (T1 12 = 6 failed steps x 2 copies; T3 12 = 6 reruns x 2). One copy: T1 6, T3 6.
- TraceQL metrics returned results once (`{ } | rate()` 0.00306 per second; p50 `integration tests` for `e4f5a6b` 8.59, with only recent data) and then HTTP 500 `end must be greater than start` for every window (T5 to T7 above). Per-commit regression by TraceQL metrics is therefore UNVERIFIED here.

### 8. Same question, four engines: which fits which situation

| Question | DuckDB (logs) | PromQL (metrics) | LogQL | TraceQL |
|---|---|---|---|---|
| ocx commands by version | 157 / 358 (Q01) | 162 / 374 | 157 / 358 | no |
| total ocx commands | 515 | 536 (includes 21 whose log record was lost) | 515 | no |
| `package pull` p95 | 9.767 s exact | 11.0 s (buckets) | 9.7665 s exact | no |
| critical path, commit regression, flake | Q04, Q06, Q07 | no | no | partial |
| join CI trace to usage by run id | Q12 | no | no | no |
| expected-count check | Q10 | no | no | no |

| Situation | Engine | Depends on |
|---|---|---|
| Ad hoc question about usage or one CI run, data is files | DuckDB over JSONL | files at most 100 MB for the extension; any size with `read_json` |
| Repeated analysis of weeks, shared | DuckDB over Parquet | more than a few GB or more than one reader |
| Live dashboard, alert on rate or percentile | PromQL | only low-cardinality labels; ids stay out of labels |
| Search recent logs by label plus numeric aggregate | LogQL | attribute is a label or structured metadata |
| Find the slow or failed span, view one trace tree | TraceQL | data older than the 15 minute backend poll in this image |
| Stats across runs, reruns, commits, joins, manifests | DuckDB | always |

### 9. What each language cannot answer

| Question | PromQL | LogQL | TraceQL |
|---|---|---|---|
| Q01 count by version | yes with promoted `service_version` (join to `target_info` fails for CLIs) | yes | no |
| Q02 error rate | yes if `error.type` is a metric attribute | yes | yes on spans with `error.type` |
| Q03 exact percentiles | no, bucket-interpolated | yes (`unwrap`) | yes, `quantile_over_time(duration, ...)` |
| Q04 critical path | no | no | partial: parent-child only, not "finished last before" |
| Q05 slowest steps | no | no | yes (T2) |
| Q06 regression between commits | needs a commit label: unbounded cardinality | no | metrics form UNVERIFIED (500), search form works |
| Q07 rerun and flake | no | no | partial: finds attempt-2 roots and failed steps (T1, T3), cannot join attempts |
| Q08 cache hit vs miss | yes via `store_hit` counts | yes | yes for Bazel spans (T4) |
| Q09 CI vs human | yes if `ci` is a label | yes | no |
| Q10 expected count | no | no | no |
| Q12 join by run id | no | no | no |

### 10. Scale, caps, and the Parquet step

`python3 $S/scale.py` (output `$S/out/scale.txt`) replicates `traces.jsonl` and times count, distinct trace, p95 duration on DuckDB 2.0.1:

```
== t50.jsonl 52.4 MB   ext: 1.33s   read_json: 4.24s   (80546 spans)
== t90.jsonl 94.2 MB   ext: 6.22s   read_json: 5.47s   (144670 spans)
== t120.jsonl 125.7 MB ext: ERROR IO Error: File scale/t120.jsonl is too large (125721518 bytes). Maximum supported size is 100MB.   read_json: 4.89s (193154 spans)
single-line batch of all 42 traces: 545629 bytes
```

Single runs on replicated data: order of magnitude only. `COPY ... TO 'scale/t50.parquet' (format parquet, compression zstd)` took 0.12 s and the scan of 80,546 rows 4 ms; the 0.1 MB file size reflects replication, not real data. The extension API note: "A file is decoded as a whole, so a single large file does not parallelize" ([API](https://smithclay.github.io/duckdb-otlp/reference/api/)). `otlp2parquet` 0.8.2 ([docs.rs](https://docs.rs/crate/otlp2parquet/0.8.2)): OTLP/HTTP only ("No gRPC support for now."), protobuf or JSON, gzip, Parquet with ClickHouse-compatible PascalCase columns, partitions `logs/{service}/year=.../hour=.../{ts}-{uuid}.parquet`, "Functional but evolving". Not executed: UNVERIFIED.

### 11. The storage ladder

| Rung | Store | Move up when | Evidence |
|---|---|---|---|
| 0 | Collector file exporter JSONL, `jq`, `grep` | a question needs an aggregate, join or percentile | 605 requests = 605 lines |
| 1 | DuckDB over the JSONL (extension or `read_json`) | one file passes 100 MB (extension), or repeated scans exceed about 10 s | cap reproduced; 94 MB in 5.5 to 6.2 s |
| 2 | Parquet (DuckDB `COPY`, or `otlp2parquet`) | history beyond days, more than one reader, files shared via object storage | scan 4 ms for 80k rows; `otlp2parquet` docs only |
| 3 | ClickHouse with the ClickStack schema | several concurrent users, retention in months, fast dashboards on every load | schema read, NOT run; thresholds are heuristics, UNVERIFIED |
| 4 | otel-lgtm (dev and demo) or a hosted backend (production) | alerting, live dashboards, trace UI for a team | [README](https://github.com/grafana/docker-otel-lgtm): "development, demo, and testing environments"; quirks in section 7 |

The fleet (ocx and grim send one OTLP/HTTP logs request per command, armed by `GRIM_TELEMETRY` or a config file; [fleet-inventory](../telemetry-audit/fleet-inventory.md) line 112) sits on rung 1. Prometheus is for rates and alerts; the questions that motivated this study (regression, flake, critical path) were answered only on rungs 1 to 3.

### 12. The query set that ships in `telemetry-analyze`

| Ships | Why |
|---|---|
| `views-ext.sql` and `views-json.sql` (section 5), one chosen by file size | every recipe depends on them |
| Q01, Q02, Q03, Q09 | usage questions in one scan |
| Q05, Q06, Q07 | CI regression and flake, only DuckDB answered fully |
| Q10 | the only loss check with a manifest |
| Q04, Q08, Q11, Q12 | optional; heuristics flagged in their comments |
| PromQL P1a, P2, P2b, P3, P5b; LogQL L1, L2, L3; TraceQL T1 to T4 | reference file for hosted backends |
| `gen.py`, `collector.yaml` | fixture: the skill can run its own recipes before trusting them |

## Normative guidance candidates

1. Rule: put `$.` before every dotted path given to `json_extract`, `json_extract_string`. Rationale: a bare dotted string is one literal key and returns NULL silently. Verify: `git ls-files -z '*.sql' | xargs -0 -r grep -nE "json_extract(_string)?\([^,]+, *'[A-Za-z][A-Za-z0-9_]*\.[A-Za-z]"` returns no hit.
2. Rule: read OTLP JSON with an explicit `columns={...}` schema ending at `JSON[]`, never auto-detect. Rationale: an absent optional field breaks binding. Verify: `git ls-files -z '*.sql' | xargs -0 -r grep -n "read_json("` and each statement has `columns=`.
3. Rule: set `maximum_object_size` to at least 134217728 on every `read_json` of Collector JSON. Rationale: one line is one batch, default 16 MiB. Verify: same grep, each hit has `maximum_object_size`.
4. Rule: use `read_otlp_*` only for files up to 100 MB and set exporter `rotation.max_megabytes` to 64 or less then. Rationale: reproduced cap error; default rotation is 100. Verify: `git ls-files -z '*.yaml' | xargs -0 -r grep -n "max_megabytes"` against the reader used.
5. Rule: deduplicate spans on `(trace_id, span_id)` before any count or percentile; only the duplicate check reads `spans_raw`. Rationale: 762 distinct against 782 rows. Verify: `git ls-files -z '*.sql' | xargs -0 -r grep -n "spans_raw"` lists only the duplicate check.
6. Rule: group reruns by run id, never by trace id. Rationale: a rerun is a new linked trace. Verify: the flake recipe contains `GROUP BY run_id`.
7. Rule: label percentiles from histogram buckets as interpolated; report exact ones from records. Rationale: 11.0 s against 9.767 s. Verify: any `histogram_quantile` use has "buckets" in its label.
8. Rule: wrap PromQL totals on sparse CLI series in `last_over_time(...[window])`. Rationale: empty instant result, `increase` 148.9 against 162. Verify: `git ls-files -z '*.promql' '*.md' | xargs -0 -r grep -nE "sum( by \([^)]*\))? \(ocx_[a-z_]+_(count|total)\)"` returns no hit.
9. Rule: never join metrics to `target_info` on `job` for tools without `service.instance.id`; promote `service.version` or use `info()` with `--enable-feature=promql-experimental-functions`. Rationale: 422 duplicate series. Verify: grep `target_info` in recipes; each also selects by `instance`.
10. Rule: select events in LogQL by a structured-metadata presence filter, not by event name. Rationale: Loki 3.7.10 dropped `eventName`. Verify: `git ls-files -z '*.logql' '*.md' | xargs -0 -r grep -n "event_name"` returns no LogQL hit.
11. Rule: carry one invocation id, or a trace id, on every record of a CLI run. Rationale: Q08 joins on timestamp and resource equality. Verify: schema review shows `sh.ocx.package` and `sh.ocx.command` share a key.
12. Rule: ship a recipe only with input file, command, tool version and observed output. Rationale: 4 of 12 recipes failed on first run (`Cannot mix aggregates`, ambiguous column, `UNNEST` in `GROUP BY`, silent NULL). Verify: each recipe block has an `-- duckdb <version>` header in its output.
13. Rule: compute one count from two signals and alert on a gap above 1 percent. Rationale: 536 against 515. Verify: the delivery check queries both.
14. Rule: write `otlp_http` and `delta_to_cumulative` in new Collector configs. Rationale: deprecation warnings in 0.166.0. Verify: `git ls-files -z '*.yaml' | xargs -0 -r grep -nE "otlphttp|deltatocumulative"` returns no hit.
15. Rule: use unique local ports for a test Collector and check `ss -ltn` first. Rationale: a sibling process wrote foreign spans into this run's files. Verify: the stack script uses ports above 30000 and the fixture's `service.name` set is asserted.

## AI-agent angle

| Mistake an LLM makes | Mechanical check |
|---|---|
| `read_json('traces.jsonl')` with defaults and `unnest(resourceSpans)` | check `maximum_object_size` and `columns=` |
| Pre-2.0 lambdas `list_transform(l, x -> ...)` | DuckDB 2.0.1 error `Deprecated lambda arrow`; grep `-> ` inside `list_` calls |
| Dotted JSON paths without `$.` | rule 1 grep |
| Treats `duration` as a `read_otlp_traces` column (docs example) | real column `duration_time_unix_nano` in ns |
| Instant selector on CLI metrics | rule 8 grep |
| `increase()` for totals on delta-to-cumulative | 148.9 against 162; rule 8 |
| `histogram_quantile` reported as exact | rule 7 |
| Joins `target_info` on `job` | rule 9 |
| LogQL `scalar()` or event-name matching | parse error; rule 10 |
| Says the extension is HTTP-only or gRPC-only | both, per listener (section 3) |
| Old Collector names `otlphttp`, `deltatocumulative` | rule 14 grep |
| Counts spans without dedupe | rule 5 grep |

## Contested / evolving

- `otlp` extension docs disagree (matrix 1.5.5 to 2.0.1, "2.0 or later", builds from 1.4.1); single-maintainer community extension; pin the version. As of 2026-12-04.
- File exporter is Alpha and the spec Development; re-run the recipes on every Collector upgrade.
- CI/CD semantic conventions are Release Candidate with no attempt attribute; `x.run.attempt` is a placeholder, the ci-run-identity dive owns the name.
- Tempo 3 live store versus backend: search of back-dated data lagged about 15 minutes in otel-lgtm 0.41.2, and TraceQL metrics errored; cause not isolated beyond `query_backend_after: 15m0s`. Re-test per minor release.
- Prometheus: `info()` and UTF-8 names remain flagged; delta temporality is read only through the experimental `otlp-deltatocumulative` flag, this study used the Collector processor.

## Sources

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/fileexporter | file exporter README (primary) | 2026-12, Alpha | formats, rotation, one line per batch |
| https://opentelemetry.io/docs/specs/otel/protocol/file-exporter/ | OTLP file exporter spec (primary) | Development | JSON Lines rules |
| https://duckdb.org/community_extensions/extensions/otlp | extension page (primary) | 2026-12 | functions, 100 MB cap, `otlp_stop` |
| https://smithclay.github.io/duckdb-otlp/get-started/ | extension Get started (primary) | 2026-12 | "2.0 or later" claim |
| https://smithclay.github.io/duckdb-otlp/reference/api/ | extension API (primary) | 2026-12 | gRPC and HTTP transports |
| https://duckdb.org/docs/2.0/data/json/loading_json.html | `read_json` options (primary) | DuckDB 2.0 | `maximum_object_size`, `columns` |
| https://duckdb.org/docs/2.0/data/json/json_functions.html | JSON functions (primary) | DuckDB 2.0 | `$` paths, `->>` |
| https://docs.rs/crate/otlp2parquet/0.8.2 | otlp2parquet docs (primary, not run) | 0.8.2 | OTLP to Parquet, no gRPC |
| https://prometheus.io/docs/guides/opentelemetry/ | Prometheus OTLP guide (primary) | Prometheus 3.x | translation, `target_info`, `info()` |
| https://grafana.com/docs/tempo/latest/traceql/construct-traceql-queries/ | TraceQL syntax (primary) | Tempo 3 | intrinsics, structural operators |
| https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-queries/ | TraceQL metrics functions (primary) | Tempo 3 | `quantile_over_time`, `rate` |
| https://grafana.com/docs/tempo/latest/operations/traceql-metrics/ | TraceQL metrics operations (primary) | Tempo 3 | `query_backend_after` 15m |
| https://grafana.com/docs/loki/latest/send-data/otel/ | Loki OTLP ingestion (primary) | Loki 3.x | index labels, structured metadata |
| https://grafana.com/docs/loki/latest/query/metric_queries/ | LogQL metric queries (primary) | Loki 3.x | `unwrap`, `quantile_over_time` |
| https://clickhouse.com/docs/use-cases/observability/clickstack/ingesting-data/schemas | ClickStack schema | 2026-12 | tables and columns |
| https://github.com/grafana/docker-otel-lgtm | otel-lgtm README (primary) | 2026-12 | ports, dev/demo scope |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/cicd/ | CI/CD registry (primary) | Release Candidate | `cicd.*`, no attempt |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | CI/CD spans (primary) | Release Candidate | span kinds |
| `.agents/research/telemetry-audit/fleet-inventory.md` lines 112, 180, 181 | fleet audit | 2026-12-03 | real ocx and grim attribute names |
| http://community-extensions.duckdb.org/v1.4.1/linux_amd64/otlp.duckdb_extension.gz (HTTP HEAD) | extension binary repository | 2026-12-04 | proves the 1.4.1 floor |

Not verified: ClickHouse and `otlp2parquet` execution; proto and zstd exporter files read by the extension; rotated-file globbing; DuckDB CLI (v2.0.1 download returned 404); TraceQL metrics after the first success.
