---
title: "Python and TypeScript/JavaScript telemetry: SDKs, initialisation, shutdown and env carriers (as of 2026-12)"
topic: telemetry-languages / lang-python-js
agent: deep-dive researcher (telemetry program, wave 1)
model: sonnet (claude-sonnet-5-5)
date_researched: 2026-12-04
sources_count: 27
scope: |
  Covers the OpenTelemetry Python SDK 1.45.x and JS SDK (sdk-node 0.302 / stable 3.1), Deno 2.9 built-in OTel,
  VS Code extension telemetry API, env-var carrier read/write in each, loss points, and measured smoke tests
  (uv Python, Node, Deno, stdlib-only JSON emitter, Python fork tests). Bun, Go/Rust/shell, backend choice,
  consent defaults (consent-and-optout dive) and carrier spec design (env-carrier dive) are NOT covered.
---

# Python and TypeScript/JavaScript telemetry (2026-12)

## Contents

- [Summary](#summary)
- [Findings](#findings)
  - [1. Packages, versions, stability](#1-packages-versions-stability)
  - [2. Python: short-lived script / CLI](#2-python-short-lived-script--cli)
  - [3. Python: service, fork, metrics reader (conflict 10)](#3-python-service-fork-metrics-reader-conflict-10)
  - [4. Python: timeout unit, default endpoint, protocol (conflict 8)](#4-python-timeout-unit-default-endpoint-protocol-conflict-8)
  - [5. Python: transport, proxy, logs, zero-code and uv](#5-python-transport-proxy-logs-zero-code-and-uv)
  - [6. JS/TS: init, shutdown, context manager, stdout pollution](#6-jsts-init-shutdown-context-manager-stdout-pollution)
  - [7. JS/TS: logs stability (conflict 9) and the stale compatibility table](#7-jsts-logs-stability-conflict-9-and-the-stale-compatibility-table)
  - [8. Deno and Bun](#8-deno-and-bun)
  - [9. Env carrier in both languages](#9-env-carrier-in-both-languages)
  - [10. Stdlib-only OTLP/HTTP JSON emitter](#10-stdlib-only-otlphttp-json-emitter)
  - [11. VS Code extension](#11-vs-code-extension)
  - [12. Smoke-test record](#12-smoke-test-record)
  - [13. Fleet sites](#13-fleet-sites)
- [Normative guidance candidates](#normative-guidance-candidates)
- [AI-agent angle](#ai-agent-angle)
- [Contested / evolving](#contested--evolving)
- [Sources](#sources)

## Summary

- Python: pin `opentelemetry-sdk`, `-api`, `-exporter-otlp-proto-http` to one `1.45.x` (latest 1.45.3, 2026-12-01) and contrib/semconv to the paired `0.66bN`; never mix minors.
- Python traces and metrics are Stable; logs are Development and still under `opentelemetry.sdk._logs` (underscore module); the SDK's own `LoggingHandler` is deprecated, use `opentelemetry.instrumentation.logging.handler.LoggingHandler`.
- A short-lived Python step: explicit `TracerProvider` + `BatchSpanProcessor` + `OTLPSpanExporter` and `provider.shutdown()` in `finally`. The `atexit` hook flushes when you forget, but not after `os._exit()` (multiprocessing children) or a kill.
- Python reads the OTLP timeout env var in SECONDS (`float(raw)`), the spec says integer MILLISECONDS: `OTEL_EXPORTER_OTLP_TIMEOUT=10000` means 10 000 s. Measured: `=2` blocks shutdown 2.01 s, default 10.05 s, `=2000` did not return in 25 s. Never put this variable in a shared cross-language env block.
- `OTEL_BSP_EXPORT_TIMEOUT` / `OTEL_BLRP_EXPORT_TIMEOUT` do nothing in Python (issue 4555, still open; code comment confirms); measured shutdown stayed 10.05 s with `OTEL_BSP_EXPORT_TIMEOUT=1000`. `BatchSpanProcessor.shutdown()` takes no timeout argument.
- Fork conflict settled: in 1.45.3 `BatchProcessor` and `PeriodicExportingMetricReader` DO re-create lock, event, queue (cleared) and worker thread after fork via `os.register_at_fork`. Measured: no deadlock, no duplicate of the parent's queued span, child metrics exported. Remaining hazard: the `requests` session and its pooled TCP socket are shared across fork (same client port seen in parent and child); init post-fork anyway.
- Python 1.45.3 default OTLP/HTTP endpoint is `http://localhost:4318` (+ `/v1/traces`), default timeout 10; gRPC exporter defaults `localhost:4317`; `opentelemetry-distro` forces `OTEL_EXPORTER_OTLP_PROTOCOL=grpc` via `setdefault`, so zero-code runs on gRPC unless you override.
- Python HTTPS_PROXY: 1.45.0 switched the default HTTP backend to urllib3 (proxy env ignored); 1.45.1 restored `requests`. Probe: requests honours `HTTP_PROXY`, the urllib3 transport ignores it. Exclude 1.45.0.
- Neither SDK reads `TRACEPARENT` by itself (probed: Python new trace id, Node empty context, Deno "none"). Read it at startup with an env getter and write it into a COPY of the environment for each child.
- Python env carrier: `opentelemetry.propagators._envcarrier.EnvironmentGetter/EnvironmentSetter` (private underscore module in 1.45.3, added to the API in 1.40.0 (#4609) and changed in 1.44.0 (#5366) so the getter takes the mapping explicitly). JS: `@opentelemetry/propagator-env-carrier` 0.302.0 (experimental). Both normalise names to upper case, so `traceparent` -> `TRACEPARENT`.
- JS: `@opentelemetry/sdk-node` 0.302.0 pairs with stable 3.1.2 and `@opentelemetry/api` 1.10.x; Node >= 22.15.0; the root README compatibility table stops at 2.0.x/0.200.x and is stale. `sdk-trace-base`/`sdk-trace-node` are gone in 3.x, replaced by `@opentelemetry/sdk-trace`.
- JS: `startNodeSdk()` is the new entry point (`new NodeSDK()` is the transition path). `await sdk.shutdown()` is required on every exit path: `process.exit()` skips `beforeExit` and loses the span (measured 0 requests); `shutdown()` REJECTS when the export fails, so wrap it in try/catch or the tool exits 1 (measured).
- JS: `startNodeSdk()` prints SDK diagnostics at INFO level to STDOUT by default (80 bytes on stdout in a run with no errors). Set `OTEL_LOG_LEVEL=none` (or `logLevel`) in any CLI whose stdout is data.
- JS logs conflict settled: `@opentelemetry/sdk-logs` 3.1.2 is marked stable (3.0.0, 2026-10-20) and the README says Stable, but the Logs API package `@opentelemetry/api-logs` is still 0.223.0 and the docs status page says Development. Treat logs as Development for rules.
- Deno 2.9.6 has built-in OTel (`OTEL_DENO=true`), exports spans at exit (measured), does not read `TRACEPARENT`, and exports `console.*` as logs. Bun is not installed here: UNVERIFIED.
- A stdlib-only OTLP/HTTP JSON emitter is sanctioned only for single-span step emitters under 8 conditions (finding 10). Verified against Collector `otel/opentelemetry-collector-contrib:0.166.0`; the official `opentelemetry-exporter-otlp-json-http` 0.66b3 (Beta) now exists as the dependency-bearing alternative.
- VS Code extensions: a custom sender is allowed only if it honours `vscode.env.isTelemetryEnabled` and `onDidChangeTelemetryEnabled`; do not rely on the `telemetry.telemetryLevel` setting alone. When the extension spawns a CLI it must pass the editor's decision down explicitly (finding 11).

## Findings

### 1. Packages, versions, stability

Versions fetched 2026-12-04; full installed list in `scratch/lang-python-js/out/versions.txt`.

| Item | Version / state | Evidence |
|---|---|---|
| `opentelemetry-sdk` / `-api` / `-exporter-otlp-proto-http` / `-grpc` | 1.45.3 (released 2026-12-01); 1.45.2 (2026-10-29), 1.45.1 (2026-10-06), 1.45.0 (2026-09-25) | [Python CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md), [PyPI sdk](https://pypi.org/pypi/opentelemetry-sdk/json) |
| Contrib / semconv / distro | `0.66b3` (distro, instrumentation-*, semantic-conventions) | same changelog heading "Version 1.45.3/0.66b3" |
| New helper packages in 1.45.x | `opentelemetry-exporter-otlp-common`, `opentelemetry-exporter-http-transport` (0.66b3), `opentelemetry-exporter-otlp-json-http` (0.66b3, classifier "4 - Beta") | [PyPI json-http](https://pypi.org/pypi/opentelemetry-exporter-otlp-json-http/json); changelog 1.45.0 "#5374", "#5389" |
| Python support | 3.10+ ; SDK `requires_python >=3.10` | [Python status page](https://opentelemetry.io/docs/languages/python/), PyPI JSON |
| Python signal status | Traces Stable, Metrics Stable, Logs Development | [Python status page](https://opentelemetry.io/docs/languages/python/); CHANGELOG banner: "We are working on stabilizing the Log signal that would require making deprecations and breaking changes" |
| JS `@opentelemetry/sdk-node`, exporters, `propagator-env-carrier`, `api-config` | 0.302.0 (2026-12-02) | `npm view`, [experimental CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/CHANGELOG.md) |
| JS stable packages (`core`, `resources`, `sdk-trace`, `sdk-logs`, `sdk-metrics`) | 3.1.2 (3.0.0 on 2026-10-20) | `npm view`, [JS CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/CHANGELOG.md) |
| JS API | `@opentelemetry/api` 1.10.0; stable packages that use `core` need `>=1.10.0` | JS CHANGELOG 3.1.0 |
| JS Node floor | `>=22.15.0` | CHANGELOG 3.0.0 ("bump minimum node.js version"); `sdk-node` `engines` |
| JS status page | Traces Stable, Metrics Stable, Logs Development | [JS status page](https://opentelemetry.io/docs/languages/js/) |

Package renames that break copied code (3.x): `@opentelemetry/sdk-trace-base`, `sdk-trace-web`, `sdk-trace-node` are removed and replaced by `@opentelemetry/sdk-trace`; Jaeger exporter/propagator and `shim-opentracing` are removed; deep imports into `build/` fail because every package now has an `exports` map; `@opentelemetry/configuration` became `@opentelemetry/sdk-config` in 0.302.0 ([JS CHANGELOG 3.0.0](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/CHANGELOG.md), [experimental CHANGELOG 0.302.0](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/CHANGELOG.md)). Installing `@opentelemetry/sdk-trace-node` next to 3.x fails with an npm `ERESOLVE` (observed in `~/.cache/research-lang/telemetry-tools/js`).

### 2. Python: short-lived script / CLI

Correct (run and verified, `scratch/lang-python-js/emit.py`, PEP 723 header, `uv run --script`):

```python
# /// script
# requires-python = ">=3.10"
# dependencies = ["opentelemetry-sdk==1.45.3", "opentelemetry-exporter-otlp-proto-http==1.45.3"]
# ///
provider = TracerProvider(resource=Resource.create({"service.name": "smoke-py"}))
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))   # endpoint from OTEL_EXPORTER_OTLP_ENDPOINT
tracer = provider.get_tracer("smoke")
try:
    with tracer.start_as_current_span("py.step", context=parent_ctx):
        ...
finally:
    provider.shutdown()   # flushes; bounded only by the exporter timeout (default 10 s)
```

Incorrect (compiles, loses or blocks):

```python
trace.set_tracer_provider(TracerProvider())          # no processor, nothing exported
os._exit(0)                                          # skips atexit: spans lost
OTEL_EXPORTER_OTLP_TIMEOUT=10000  # means 10000 SECONDS in Python (finding 4)
```

Facts, each from running code or source:

- `TracerProvider(shutdown_on_exit=True)` registers `atexit.register(self.shutdown)` (installed `opentelemetry/sdk/trace/__init__.py:1283-1284`). Probe `SMOKE_NOSHUT=1`: batch span still arrived (1 request). Probe in the fork test: a child leaving via `os._exit()` (multiprocessing) lost its span (`mp-fork-noflush`: only the parent's span reached the collector). The same atexit design also covers `LoggerProvider` and `MeterProvider` (`shutdown_on_exit`).
- `BatchSpanProcessor` defaults: `OTEL_BSP_SCHEDULE_DELAY` 5000 ms, max batch 512, queue 2048 ([SDK source](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/export/__init__.py), spec table in [sdk-environment-variables.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md) lines 159-162). The spec lists `OTEL_BSP_EXPORT_TIMEOUT` default 30000 ms; Python ignores it (finding 4).
- Cost: import of `opentelemetry.sdk.trace` + OTLP/HTTP exporter (pulls `requests`) took 300 ms min-of-6 versus 31 ms for `python -I -c pass`; stdlib `urllib.request`+`json` import took 69 ms (machine was loaded; ratios are what matter). A 1-span step ran 0.25-0.6 s wall including interpreter start; every run exited under 1 s. Raw: `out/versions.txt` and the table in finding 12.
- `uv run --script emit.py` (warm cache) ran in 0.25-0.45 s wall; first run printed `Installed 16 packages`. env vars set before `uv run` reached the script unchanged in every chain run.

### 3. Python: service, fork, metrics reader (conflict 10)

Settlement. The failure scout is right for 1.45.3; the languages scout's "not fork-safe, build post-fork" is stale as a hard statement but right as a conservative rule.

Source (installed 1.45.3, same logic on [main](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-sdk/src/opentelemetry/sdk/_shared_internal/__init__.py)):

```python
# opentelemetry/sdk/_shared_internal/__init__.py  (BatchProcessor, used by BatchSpanProcessor and BatchLogRecordProcessor)
if hasattr(os, "register_at_fork"):
    weak_reinit = weakref.WeakMethod(self._at_fork_reinit)
    def _after_in_child() -> None: ...
    os.register_at_fork(after_in_child=_after_in_child)
def _at_fork_reinit(self):
    self._export_lock = threading.Lock(); self._worker_awaken = threading.Event()
    self._queue.clear()                         # the child does NOT re-export the parent's queued spans
    self._worker_thread = threading.Thread(...); self._worker_thread.start()
```

`PeriodicExportingMetricReader` has the same pattern (`sdk/metrics/_internal/export/__init__.py:531-548`, restarts the `_ticker` thread); `TracerProvider`'s multi-span-processor re-creates its executor (`sdk/trace/__init__.py:244-254`); `MeterProvider` and `LoggerProvider` have `_handle_fork`. The changelog records the fixes: "Make batch processor fork aware and reinit when needed", "Make ConcurrentMultiSpanProcessor fork safe", and in 1.45.0 "fix `TypeError` in `os.fork()` when a `BatchProcessor` or `PeriodicExportingMetricReader` is garbage collected (#5453)" ([CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md)). The official troubleshooting page still recommends init after fork and says metrics break with `--workers > 1` ([zero-code troubleshooting](https://opentelemetry.io/docs/zero-code/python/troubleshooting/)); since SDK 1.44.0 each forked child also gets a fresh `service.instance.id` (same page; I verified two different UUIDs, parent `e5e933b3...`, child `cd449ce5...`).

Fork test (`scratch/lang-python-js/forktest.py`, `forktest_metrics.py`; collector `bin/collector.py`; SDK 1.45.3, Python 3.14.7), observed:

| Scenario | Observed | Meaning |
|---|---|---|
| `os-fork`: parent queues span A (60 s schedule delay), forks, child emits B and `force_flush()`, `os._exit(0)`; parent shuts down | child request carried only B; parent request carried only A (one each) | queue cleared in child: no duplicate of A |
| `keepalive`: parent exports once, then forks | parent and child requests came from the SAME client port (34792) | the `requests` session socket is shared across fork; concurrent use can interleave bytes (corruption not observed, UNVERIFIED) |
| `midexport`: collector delays replies 2 s, fork while parent is inside `force_flush` | child exported 2 spans on a new connection, no deadlock, total 2.95 s | fresh export lock works |
| `mp-fork` (`multiprocessing` fork context, child calls `force_flush`) | child span arrived | explicit flush is the contract |
| `mp-fork-noflush` | child span LOST | `multiprocessing` children exit with `os._exit`, no atexit |
| `exit-child-atexit` (child `sys.exit(0)`) | child span arrived | inherited atexit hook flushed |
| metrics reader (`forktest_metrics.py`, 1 s interval) | child's reader exported after fork, but its payload ALSO contained the parent's inherited datapoint (`who=parent`) | issue [#2767](https://github.com/open-telemetry/opentelemetry-python/issues/2767) "Fork process models for metric batch reader do not work" is still open (updated 2026-07-19), but the thread re-creation works; the cumulative state is duplicated across writers |

Python also emits `DeprecationWarning: This process is multi-threaded, use of fork() may lead to deadlocks in the child` as soon as the SDK worker thread exists (seen in every `os.fork` run). Rule that survives both views: initialise the SDK in the process that uses it (post-fork worker hook, or after `multiprocessing` `spawn`), and call `force_flush()`/`shutdown()` before any `os._exit`.

### 4. Python: timeout unit, default endpoint, protocol (conflict 8)

Settlement. Spec: timeouts "MUST be an integer representing a number of milliseconds" ([common.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/common.md), line 92), OTLP exporter default 10 s, default endpoint `http://localhost:4318` for HTTP and `http://localhost:4317` for gRPC, default protocol `http/protobuf` ([exporter.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/protocol/exporter.md) lines 27-32, 66-72, 86). Python docs and code say seconds. The Python docs are right about Python, and Python diverges from the spec.

Code (`exporter/otlp/proto/http/_common/__init__.py`, [main](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/exporter/opentelemetry-exporter-otlp-proto-http/src/opentelemetry/exporter/otlp/proto/http/_common/__init__.py)):

```python
_DEFAULT_ENDPOINT = "http://localhost:4318"; _DEFAULT_TIMEOUT = 10
raw = os.environ.get(timeout_env_var) or os.environ.get(OTEL_EXPORTER_OTLP_TIMEOUT) or _DEFAULT_TIMEOUT
return float(raw)                                   # seconds, no ms conversion
```

and the SDK env-var docstring: "maximum time (in seconds) the OTLP exporter will wait for each batch export. Default: 10" (`sdk/environment_variables/__init__.py:315`). Probe (`timeout_probe.py` against `bin/blackhole.py`, accepts connections and never answers; `shutdown()` wall time):

| Setting | Observed |
|---|---|
| nothing | 10.05 s |
| `OTEL_EXPORTER_OTLP_TIMEOUT=2` | 2.01 s |
| `OTEL_EXPORTER_OTLP_TIMEOUT=2000` (spec: 2 s) | did not return before the 25 s `timeout` kill |
| `OTEL_BSP_EXPORT_TIMEOUT=1000` | 10.05 s (no effect) |
| `BatchSpanProcessor.shutdown(timeout_millis=1000)` | `TypeError: BatchSpanProcessor.shutdown() got an unexpected keyword argument 'timeout_millis'` (`out/timeout_bspshutdown.txt`) |

Constructor kwarg `OTLPSpanExporter(timeout=...)` is documented as seconds. In the same file the exported-count probe shows `exporter._endpoint == "http://localhost:4318/v1/traces"` and `exporter._client._timeout == 10.0` with no env; the gRPC exporter shows `localhost:4317`. JS reads the same variable as milliseconds: `OTEL_EXPORTER_OTLP_TIMEOUT=1500` ended a blackholed export in about 1.5 s (`shut_probe.mjs`: "shutdown REJECTED after 1547 ms"). So one env block cannot be correct for both runtimes.

`OTEL_BSP_EXPORT_TIMEOUT` doing nothing: source comment "# Not used. No way currently to pass timeout to export. TODO(https://github.com/open-telemetry/opentelemetry-python/issues/4555)" in `BatchProcessor.__init__`; issue 4555 "OTEL_*_EXPORT_TIMEOUT should do something" open, last updated 2026-10-11 ([issue](https://github.com/open-telemetry/opentelemetry-python/issues/4555)). The same applies to `OTEL_BLRP_EXPORT_TIMEOUT` because logs share `BatchProcessor`.

Protocol default: the SDK configurator maps protocol to exporter (`sdk/_configuration`, `_EXPORTER_BY_OTLP_PROTOCOL`), and `opentelemetry-distro` 0.66b3 `OpenTelemetryDistro._configure` does `os.environ.setdefault(OTEL_EXPORTER_OTLP_PROTOCOL, "grpc")` plus `setdefault` of the three exporters to `otlp`. So a zero-code run goes to gRPC 4317 unless `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` is set, contrary to the spec default.

### 5. Python: transport, proxy, logs, zero-code and uv

- Transport history: 1.45.0 "refactor to use shared opentelemetry-exporter-otlp-common and opentelemetry-exporter-http-transport packages and switch default HTTP backend to urllib3 (#5389)"; 1.45.1 "restore `requests` as the default HTTP transport so proxy environment variables such as `HTTPS_PROXY` are honored again (#5714)" ([CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md)). 1.45.3 `_build_transport` returns `RequestsHTTPTransport`. Probe (`proxy_probe.py`, `HTTP_PROXY=http://127.0.0.1:38318`, endpoint `http://otlp.proxytest.invalid:4318`): the requests transport sent the POST to the proxy as absolute URI; the urllib3 transport tried DNS for the invalid host and the proxy saw nothing. 1.45.0 itself was not installed; its behaviour rests on the changelog (UNVERIFIED by run).
- A custom `requests.Session` can be supplied (`session=` kwarg) or via the credential-provider entry points; both need `requests`.
- Logs: `opentelemetry.sdk._logs.LoggingHandler` still works but emits `DeprecationWarning: "LoggingHandler in opentelemetry-sdk is deprecated. Use the handler from opentelemetry-instrumentation-logging instead."`. Probe `logs_probe.py`: both handlers delivered the record to `/v1/logs`; only the old one warned. New import: `from opentelemetry.instrumentation.logging.handler import LoggingHandler` (package `opentelemetry-instrumentation-logging` 0.66b3). Attach it only in applications, never in a library (PY-OBS-01). The SDK logs types stay under `opentelemetry.sdk._logs` until the Log signal stabilises.
- Zero-code: `opentelemetry-instrument` + `opentelemetry-distro` + bootstrap. Under uv, `opentelemetry-bootstrap -a install` "may result in errored or unexpected dependency setups"; the official workaround is `uv add opentelemetry-distro opentelemetry-exporter-otlp`, then `uv run opentelemetry-bootstrap -a requirements | uv add --requirement -`, then `uv run opentelemetry-instrument python myapp.py`, and "you have to reinstall the auto instrumentation every time you run `uv sync` or update existing packages" ([troubleshooting, Bootstrap using uv](https://opentelemetry.io/docs/zero-code/python/troubleshooting/)). `opentelemetry-instrument` replaces the process with `execl` after editing `PYTHONPATH` (installed `instrumentation/auto_instrumentation/__init__.py:83-108`), so the env it sets (`OTEL_*` defaults from the distro) is inherited by every child process you spawn from the instrumented program.
- Standalone Python probe: with `TRACEPARENT` set, `TracerProvider().get_tracer("x").start_span("a")` produced a NEW trace id (`c9d0baa0...`, parent `None`): no auto-extraction.
- Span `flags`: the Python OTLP encoder sets only the `HAS_IS_REMOTE`/`IS_REMOTE` bits (`_span_flags`, flags 768 in all probes) and omits the low 8 W3C trace-flag bits, whereas JS and Deno emitted 769/257 (sampled bit set). The `traceparent` carried to children stayed `...-01` (sampled), so context propagation is unaffected; only the exported `flags` field differs. Observed, not investigated further.

### 6. JS/TS: init, shutdown, context manager, stdout pollution

Correct for a short-lived script (`scratch/lang-python-js/emit.mjs`, sdk-node 0.302.0, [README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/packages/opentelemetry-sdk-node/README.md)):

```js
import { startNodeSdk } from '@opentelemetry/sdk-node';
const sdk = startNodeSdk({ resourceAttributes: { 'service.name': 'smoke-js' } });
try { /* spans */ } finally {
  try { await sdk.shutdown(); } catch { /* telemetry must not change the exit code */ }
}
```

Incorrect, each measured with `exit_probe.mjs` / `shut_probe.mjs`:

| Pattern | Result |
|---|---|
| no `shutdown()` at all, natural exit | 0 requests received: span lost (`SMOKE_NOSHUT=1`) |
| `process.once('beforeExit', ...shutdown)` then `process.exit(0)` | 0 requests: `exit()` never fires `beforeExit` |
| `beforeExit` hook, natural drain | span + child span delivered |
| `process.on('SIGTERM', async () => { await sdk.shutdown(); process.exit(143) })`, `kill(SIGTERM)` | both spans delivered, exit 143 |
| `await sdk.shutdown()` then `process.exit(3)` | delivered, exit 3 |
| `await sdk.shutdown()` with a dead collector, no try/catch | shutdown rejects with `Error: Request timed out` after 1547 ms (with `OTEL_EXPORTER_OTLP_TIMEOUT=1500`), unhandled, process exit code 1 |

- Context manager: `startNodeSdk` registers an async-local-storage context manager; verified that a span started after `await sleep(20)` inside `context.with(trace.setSpan(...))` kept the outer span as parent. In 3.x the old `AsyncHooksContextManager` class is removed; `AsyncLocalStorageContextManager` (`@opentelemetry/context-async-hooks` 3.1.2) is the only one ([CHANGELOG 3.0.0](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/CHANGELOG.md)).
- Init before imports: instrumentation only patches modules loaded after the SDK starts. Use `node --import ./telemetry.mjs app.js` (ESM) or `node --require ./telemetry.cjs app.js` (CJS); ESM applications also need `--experimental-loader=@opentelemetry/instrumentation/hook.mjs`; the doc says the loader recommendation will change to `module.register` later ([esm-support.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/doc/esm-support.md)). A script that creates only manual spans (like the smoke test) does not need preloading.
- Declarative config: `startNodeSdk()` honours `OTEL_CONFIG_FILE`; when set, "none of the `OTEL_*` environment variables are used" (README). `new NodeSDK()` does not support it. Do not set `OTEL_CONFIG_FILE` in a shared env block unless every consumer expects that.
- Stdout pollution: `startNodeSdk` default diagnostic level is INFO ("With `NodeSDK()` ... effectively NONE"). With `OTEL_METRICS_EXPORTER=none` it prints `OTEL_METRICS_EXPORTER contains "none". Metric provider will not be initialized.` to STDOUT: `node emit.mjs root >o.txt 2>e.txt` put 80 bytes in `o.txt`. `OTEL_LOG_LEVEL=none` and `=error` both gave 0 bytes. A CLI whose stdout is a data contract (TS-CLI rules) must set the level.
- Cost: `node -e 0` 44 ms, `import '@opentelemetry/sdk-node'` 433 ms (min-of-6, loaded machine); a full smoke step 0.25-0.7 s wall. Load the SDK with a dynamic `await import()` only after the consent/opt-in check, so a user with telemetry off pays nothing.
- The SDK sets the User-Agent `OTel-OTLP-Exporter-JavaScript/0.302.0` and sends `Transfer-Encoding: chunked` bodies with `Content-Type: application/x-protobuf` over `http/protobuf`; a hand-written receiver or proxy must handle chunked requests (my first collector read 0 bytes).

### 7. JS/TS: logs stability (conflict 9) and the stale compatibility table

Settlement from package metadata: `@opentelemetry/sdk-logs` is version 3.1.2 on the stable line, and 3.0.0 lists "chore(sdk-logs): mark `@opentelemetry/sdk-logs` as stable (#7143)" (CHANGELOG); the root README feature table says Logs "Stable/Stable" ([README](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/README.md) lines 231-237). Against that, `@opentelemetry/api-logs` is `0.223.0` (`npm view`, published 2026-10-06), `@opentelemetry/exporter-logs-otlp-http` is `0.302.0`, and the docs status page says Logs "Development" ([JS status](https://opentelemetry.io/docs/languages/js/)). The SDK package is stable; the API and exporters and the signal as a whole are not. For rule purposes: Development.

README compatibility table: the table in the root README ends at "2.0.x / 0.200.x" ([README lines 183-191](https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/README.md)). Real pairing as installed: `sdk-node` 0.302.0 depends on `core` 3.1.2, `sdk-trace` 3.1.2, `sdk-logs` 3.1.2, `sdk-metrics` 3.1.2, `otlp-exporter-base` 0.302.0, peer `@opentelemetry/api >=1.10.0 <1.11.0`. Rule of thumb as of 2026-12: stable `3.N` pairs with experimental `0.30N` ("3.1.x" with "0.301/0.302"), and api 1.10.x; do not read the table.

### 8. Deno and Bun

- Deno 2.9.6 (installed via npm `deno` in `~/.cache/research-lang/telemetry-tools/deno`). Docs: integration "in development"; enable with `OTEL_DENO=true`; default `http/protobuf` to `localhost:4318`; `OTEL_EXPORTER_OTLP_PROTOCOL` accepts `http/protobuf`, `http/json`, `grpc` (2.8+), `console`; default propagators `tracecontext,baggage`; exports traces (`Deno.serve`, `fetch`, `node:http2`, `Deno.cron`), metrics and logs (`console.*`); synchronous metrics flush at exit, observable metrics do not ([Deno OTel](https://docs.deno.com/runtime/fundamentals/open_telemetry/)). The page does not mention `TRACEPARENT`.
- Probed (`emit.deno.ts`, run from `~/.cache/.../deno` with `deno.json` `{"nodeModulesDir":"auto"}`; from inside the repo Deno found a `package.json` and failed to resolve `npm:` specifiers): `OTEL_DENO=true OTEL_SERVICE_NAME=smoke-deno deno run -A emit.deno.ts root` printed `auto-extracted parent: none`, exported `deno.root` with the parent from `EnvironmentGetter` on exit (warm wall 0.52 s; the first run 5.97 s incl. npm install), exported with User-Agent `OTel-OTLP-Exporter-Rust/0.32.0`, and ALSO exported `console.error` output and an error as OTLP logs plus `v8js.gc.duration` metrics. Deno -> Python leaf chain kept the trace id and parent (span `deno.d1` `5ccc7a1e...` is the parent of `py.leaf`).
- Bun: not installed; no primary source fetched. A web search returned vendor and third-party notes that `@opentelemetry/sdk-node` runs on Bun with gaps (async-hooks promise hooks not called, no `diagnostics_channel` fetch events). UNVERIFIED; do not write rules for Bun beyond "test the context manager explicitly".

### 9. Env carrier in both languages

Spec (raw page, [env-carriers.md](https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md)): line 3 `**Status**: [Stable]`; line 63 "Language implementations MUST NOT spawn child processes as part of environment variable context propagation." (that is about the SDK's own behaviour, not about applications spawning children); "Process Spawning": copy the environment, modify the copy, inject into it; extraction happens at child-process startup. Conflicts 1-2 belong to the env-carrier dive; this dive only confirms both quotes are in the raw file.

Python (1.45.3): `opentelemetry/propagators/_envcarrier.py`; class docstring "Use `EnvironmentGetter` with the environment mapping to extract from, usually `os.environ`"; keys normalised by `re.sub(r"[^A-Za-z0-9_]", "_", key).upper()`, a leading digit gets `_`. The module name starts with an underscore: not a public path in 1.45.3. History: "Add environment variable carriers to API (#4609)" (1.40.0, 2026-03-04) and, in 1.44.0 (2026-07-16), "remove env carrier environment snapshot caching, you now have to pass explicitly the mapping where to get the environment variables from as the `EnvironmentGetter.get` first argument (#5366)" ([CHANGELOG](https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md)). Verified usage:

```python
prop = TraceContextTextMapPropagator()
parent_ctx = prop.extract(os.environ, getter=EnvironmentGetter())      # carrier is the mapping itself
env = os.environ.copy()                                                # never write TRACEPARENT into os.environ
prop.inject(env, context=None, setter=EnvironmentSetter())             # current span -> env["TRACEPARENT"]
subprocess.run(argv, env=env, check=True)
```

JS: `@opentelemetry/propagator-env-carrier` 0.302.0, "experimental", format-agnostic: `EnvironmentGetter` reads the live `process.env` on each call (carrier argument `undefined`), `EnvironmentSetter(env)` writes only to the map passed to its constructor, never `process.env` ([README](https://registry.npmjs.org/@opentelemetry/propagator-env-carrier) text read from the installed package; changelog entries `#6774`, `#6827`, `#6853`). Verified usage in `emit.mjs`:

```js
const parent = new W3CTraceContextPropagator().extract(ROOT_CONTEXT, undefined, new EnvironmentGetter());
const env = { ...process.env };                                   // copy
prop.inject(context.active(), undefined, new EnvironmentSetter(env));
spawnSync(cmd, args, { env, stdio: 'inherit' });
```

Cross-language chains run (collector decodes each request): `uv run py1 -> node js1 -> uv run leaf` kept one trace id `0af7651916cd43dd8448eb211c80319c`, parent links `b7ad6b71...` (shell) -> `py1 251b80aa...` -> `js1 f3acf146...` -> `leaf 43b0fb75...`; `deno d1 -> py leaf` and `stdlib s1 -> node js2` (against a real Collector) also linked correctly. Neither SDK extracts `TRACEPARENT` on its own (conflict 3, Python/JS/Deno side): all three probes started a new or empty context. `TRACESTATE` and `BAGGAGE` are separate variables set by their propagators; a child must not inherit a stale `TRACESTATE` when `TRACEPARENT` changes (the stdlib emitter drops it).

### 10. Stdlib-only OTLP/HTTP JSON emitter

Decision: SANCTIONED for a step emitter, FORBIDDEN as a general exporter. Grounds:

- The OTLP spec allows `http/json` as one of three protocols; the JSON mapping differs from Protobuf JSON: `traceId`/`spanId` are case-insensitive HEX (not base64), 64-bit integers (`startTimeUnixNano`) are decimal STRINGS, keys are lowerCamelCase, `Content-Type: application/json` required ([OTLP spec](https://raw.githubusercontent.com/open-telemetry/opentelemetry-proto/main/docs/specification.md) lines 450-490). Python's MessageToDict output base64-encodes ids; a hand emitter must not copy it.
- The fleet already ships one: `ocx/scripts/bep_to_otlp.py` (1,812 lines) resolves `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`/`_ENDPOINT`/`_HEADERS` (`:728-746`), posts with a 30 s timeout (`:787`), and has a `_NoRedirect` opener because `urllib.request`'s default redirect handler would replay the `Authorization` header to another host (its docstring cites CWE-200). It ignores `OTEL_EXPORTER_OTLP_PROTOCOL`, `_TIMEOUT`, `_COMPRESSION`, `OTEL_SDK_DISABLED`; that divergence is the cost of a hand-rolled exporter (conflict named in the map as "two fleet exporters reimplement and diverge").
- Verified emitter (`scratch/lang-python-js/emit_stdlib.py`, ~45 lines, `python3 -I`, no dependencies): parses `TRACEPARENT` strictly (version `00`, 32/16/2 lower-case hex, non-zero ids), generates a span id with `secrets.token_hex(8)`, runs the child with an env COPY carrying `00-<trace>-<span>-<flags>` and without `TRACESTATE`, POSTs `application/json` with a 2 s timeout through a no-redirect opener, swallows transport errors, honours `OTEL_SDK_DISABLED=true`. Run against `otel/opentelemetry-collector-contrib:0.166.0` with the `debug` exporter: Collector logged `Trace ID 0af7651916cd43dd8448eb211c80319c`, `Parent ID b7ad6b7169203331`, `ID 21d352fe59bd27db`, `Name stdlib.s1`, and the Node child `js.js2` had `Parent ID 21d352fe59bd27db`. Solo wall time 0.32-0.47 s (interpreter start dominates); with the endpoint down: `lost: Connection refused`, exit 0, 0.39 s; `OTEL_SDK_DISABLED=true`: `disabled`.
- Official alternative: `opentelemetry-exporter-otlp-json-http` 0.66b3 (Beta, introduced in 1.45.0 via #5374) for projects that already depend on the SDK; it pulls `urllib3`, `opentelemetry-proto-json` and the SDK.

The 8 conditions are encoded in Normative rule P11. The decision on the Python depth file: it documents the SDK path first and the stdlib emitter as a bounded second path.

### 11. VS Code extension

API facts from [`vscode.d.ts`](https://raw.githubusercontent.com/microsoft/vscode/main/src/vscode-dts/vscode.d.ts) (lines 10806-10832, 19762-19880): `env.isTelemetryEnabled` ("Can be observed to determine if the extension should send telemetry"), `env.onDidChangeTelemetryEnabled: Event<boolean>`, `env.createTelemetryLogger(sender, options?)`; `TelemetryLogger` has `isUsageEnabled`, `isErrorsEnabled`, `onDidChangeEnableStates`, `logUsage`, `logError`; `logError` "will log the event if the telemetry setting is Error+"; `TelemetrySender` has `sendEventData`, `sendErrorData`, optional `flush`; options `ignoreBuiltInCommonProperties`, `ignoreUnhandledErrors`, `additionalCommonProperties` (all default false/undefined). Guide ([telemetry.md](https://raw.githubusercontent.com/microsoft/vscode-docs/main/api/extension-guides/telemetry.md) lines 26-51): custom solutions must "respect the user's choice by utilizing the `isTelemetryEnabled` and `onDidChangeTelemetryEnabled` API"; a custom setting "is not an exemption"; tag it `telemetry` and `usesOnlineServices`; Don't "Use just the `telemetry.telemetryLevel` setting, as it can sometimes be incorrect compared to `isTelemetryEnabled`"; don't introduce collection "that does not ask for user consent"; include a `telemetry.json` to appear in `code --telemetry`. The guide does not mention OpenTelemetry or spawned processes (fetched guide, grep for "process", "spawn": none).

Fleet gap: `grimoire-rs/vscode/src/grim.ts:914` spawns `grim` with `env: { ...process.env, ...options.env }`, `extension.ts:126` creates `createOutputChannel('Grimoire', { log: true })`, and neither file nor `package.json` mentions `isTelemetryEnabled`, `onDidChangeTelemetryEnabled` or `createTelemetryLogger` (0 hits; `package.json` grep for "telemetry": 0). Consequence: a developer's `GRIM_TELEMETRY=1` reaches every extension-driven `grim` call even when the editor says telemetry is off, and the editor-off state cannot reach the CLI.

What an extension that spawns a CLI must pass (decision): (1) if `!vscode.env.isTelemetryEnabled`, the spawn env sets the CLI's opt-out (`DO_NOT_TRACK=1` plus the tool's own off switch, last word on precedence belongs to consent-and-optout) and removes the tool's opt-in variable; (2) when enabled the extension adds nothing automatically, the user's own opt-in still decides (editor telemetry on is permission, not consent for a CLI); (3) trace context: pass `TRACEPARENT` only for an extension-created parent span, in a copy of the env, and only when both the editor setting and the tool's own setting allow telemetry; (4) re-evaluate on `onDidChangeTelemetryEnabled` for long-lived children (restart or send nothing: UNVERIFIED how the CLI would learn mid-run, so pass the decision at spawn time and spawn per command); (5) the extension's own usage events go through `createTelemetryLogger` so the editor applies the user's level and echo UI.

### 12. Smoke-test record

All in `scratch/lang-python-js/`; versions: Python 3.14.7 venv (SDK 1.45.3), uv 0.13.9, Node v26.13.1 (sdk-node 0.302.0), Deno 2.9.6, Collector 0.166.0 container (stopped; no container, collector or blackhole process left running). Local capture server `bin/collector.py` (HTTP/1.1, decodes protobuf and JSON).

| Test | Command | Observed |
|---|---|---|
| Python step, parent from env | `TRACEPARENT=00-0af7...-b7ad...-01 uv run --script emit.py root` | 1 request, `Exporter-Python/1.45.3`, span `py.root`, parent `b7ad6b71...`; wall 0.25-0.6 s |
| Node step | `node emit.mjs root` with `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf`, `OTEL_METRICS_EXPORTER=none` | 1 request, chunked, 1111 bytes, parent link correct; wall 0.25-0.7 s |
| Chain | `uv run --script emit.py py1 node emit.mjs js1 uv run --script emit.py leaf` | 3 spans, one trace id, parents chain py1 -> js1 -> leaf; whole chain 1.05 s |
| Deno | `OTEL_DENO=true ... deno run -A emit.deno.ts d1 uv run --script emit.py leaf` | `deno.d1` parent `b7ad...`; `py.leaf` parent `5ccc7a1e...`; warm 0.52 s |
| Stdlib JSON | `python3 -I emit_stdlib.py s1 node emit.mjs js2` -> Collector 0.166.0 | accepted (200); parent chain verified in Collector `debug` log |
| No-shutdown matrix | `SMOKE_NOSHUT=1` Python batch / Node | Python 1 request (atexit); Node 0 requests |
| Fork tests | `forktest.py {os-fork,keepalive,midexport,mp-fork,mp-fork-noflush,exit-child-atexit}`, `forktest_metrics.py` | table in finding 3 |
| Timeout probes | `timeout_probe.py`, `shut_probe.mjs` against blackhole | finding 4 and finding 6 |

Wall times came from a machine shared with other agents; treat them as upper bounds. Every single step exited in under 1 s except probes that deliberately blocked on a dead endpoint.

### 13. Fleet sites

- `ocx-mirror-sdk` `sbom/syft.py:99`: `env = {**os.environ, "SYFT_CHECK_FOR_APP_UPDATE": "false"}` then `subprocess.run(argv, ..., env=env)`. The pattern is correct (a copy), and the natural place to add the carrier: inject `TRACEPARENT` into that copy from an active span (UNVERIFIED that `ocx-mirror-sdk` would take an OTel API dependency; as a library it should emit through the API only, PY-OBS-01).
- `grimoire-rs/vscode/src/grim.ts:914`: `env: { ...process.env, ...options.env }` (copy, good) with no editor-telemetry pass-through; `extension.ts:126` creates a log channel and never uses levels.
- `ocx/scripts/bep_to_otlp.py`: the stdlib JSON exporter above; sanctioned by this dive subject to condition P11.
- Catalog: PY-OBS-01..06 and TS-OBS-01..04 contain no OTel rule ([catalog inventory](../telemetry-audit/catalog-inventory.md) lines 157-158). TS-OBS-02 bans a logging library in a CLI; it should say explicitly that the OpenTelemetry SDK is not a logging library but is still opt-in and lazily imported, and that diagnostics must not reach stdout.

## Normative guidance candidates

Each: rule; rationale; verification. File searches use `git ls-files -z ... | xargs -0 -r grep -E ...`.

**Python**

P1. Pin `opentelemetry-api`, `opentelemetry-sdk` and every `opentelemetry-exporter-otlp-proto-*` to the same `1.N.x`, and `opentelemetry-instrumentation-*`/`-distro`/`-semantic-conventions` to the matching `0.(N+21)bX`, never `1.45.0`. Rationale: split minors fail at import; 1.45.0 loses `HTTPS_PROXY`. Verify: `git ls-files -z '*pyproject.toml' '*requirements*.txt' '*uv.lock' | xargs -0 -r grep -nE 'opentelemetry-(api|sdk|exporter-otlp-proto-http)[ =~<>]*1\.(4[0-4]|45\.0)'` returns nothing and the versions of the three packages in `uv.lock` are equal.

P2. A short-lived process builds an explicit `TracerProvider` with a `BatchSpanProcessor` (or `SimpleSpanProcessor` for at most a handful of spans) and calls `provider.shutdown()` in a `finally`. Rationale: atexit is a fallback that `os._exit` and kills bypass. Verify: every file matching `TracerProvider\(` also matches `\.shutdown\(\)|force_flush\(`: `git ls-files -z '*.py' | xargs -0 -r grep -lE 'TracerProvider\(' | xargs -r grep -LE 'shutdown\(\)|force_flush\('` is empty.

P3. Use the HTTP exporter (`opentelemetry-exporter-otlp-proto-http`) in CLIs, steps and scripts; do not add `opentelemetry-distro` or `opentelemetry-instrument` to a CLI or script. Rationale: distro defaults the protocol to gRPC and re-bootstraps on every `uv sync`; the zero-code path is for services. Verify: `git ls-files -z '*pyproject.toml' '*.py' | xargs -0 -r grep -nE 'opentelemetry-distro|opentelemetry-instrument|otlp-proto-grpc'` has hits only in service directories named in the project config.

P4. Never set `OTEL_EXPORTER_OTLP_TIMEOUT`, `OTEL_EXPORTER_OTLP_{TRACES,METRICS,LOGS}_TIMEOUT` in any file that is inherited across languages (CI workflow env, taskfile env, `.env`); set the Python value by `OTLPSpanExporter(timeout=<seconds>)` with a unit comment. Rationale: Python reads seconds, JS/Rust/spec read milliseconds. Verify: `git ls-files -z | xargs -0 -r grep -nE 'OTEL_EXPORTER_OTLP_(TRACES_|METRICS_|LOGS_)?TIMEOUT'` shows only per-language files with `# seconds` or `// ms` on the same line.

P5. Do not rely on `OTEL_BSP_EXPORT_TIMEOUT` or `OTEL_BLRP_EXPORT_TIMEOUT` in Python to bound exit time; bound it with the exporter timeout and cap retry budgets by that. Rationale: issue 4555. Verify: `grep -nE 'OTEL_B(SP|LRP)_EXPORT_TIMEOUT'` in Python-run env files has no hit without a comment citing the exporter timeout.

P6. Read the carrier once at startup with `EnvironmentGetter` over the explicit mapping, write it only into `os.environ.copy()` handed to `subprocess` via `env=`; never assign `os.environ["TRACEPARENT"]` for a child. Isolate the private `opentelemetry.propagators._envcarrier` import in one helper module. Rationale: mutating the parent environment leaks one child's context into the next; the module is underscore-private in 1.45.3. Verify: `git ls-files -z '*.py' | xargs -0 -r grep -nE 'os\.environ\[.(TRACEPARENT|TRACESTATE|BAGGAGE).\]\s*='` is empty; `grep -nE '_envcarrier'` hits exactly one file.

P7. Every `subprocess.*`/`asyncio.create_subprocess_*` call inside a traced step passes `env=` built from a copy and carries the current span's `TRACEPARENT`. Rationale: without it the child starts a new trace (no SDK auto-reads it; syft.py:99 pattern). Verify: reading heuristic for the reviewer: each `subprocess.run(` in a file that imports `opentelemetry` has `env=`; `git ls-files -z '*.py' | xargs -0 -r grep -lE 'import opentelemetry|from opentelemetry' | xargs -r grep -nE 'subprocess\.(run|Popen|check_(call|output))\('` lines each contain or are followed within 6 lines by `env=`.

P8. Initialise the SDK in the process that uses it: pre-fork servers in the post-fork worker hook; `multiprocessing` with `spawn`; any child that ends with `os._exit` calls `provider.force_flush()` first. Rationale: 1.45.3 re-creates threads but the exporter's HTTP session and metric cumulative state are shared; `os._exit` skips atexit. Verify: `git ls-files -z '*.py' | xargs -0 -r grep -nE 'os\._exit\(|get_context\(.fork.\)|os\.fork\('` hits are in files that also contain `force_flush(` or `shutdown(`.

P9. Logs: attach `opentelemetry.instrumentation.logging.handler.LoggingHandler` only in application entry points; import nothing from `opentelemetry.sdk._logs` besides provider/processor types; treat the logs API as Development. Rationale: SDK `LoggingHandler` deprecated; logs unstable. Verify: `git ls-files -z '*.py' | xargs -0 -r grep -nE 'from opentelemetry\.sdk\._logs import .*LoggingHandler'` is empty; libraries (`src/*/` packages) contain no `LoggingHandler`.

P10. Python HTTP transport stays the default `requests` backend; never pass a urllib3 transport object where `HTTPS_PROXY` matters. Rationale: probe shows urllib3 transport ignores proxy env. Verify: `grep -nE '_transport=|http\.transport\._urllib3|_load_http_transport_factory'` has no hit outside tests.

P11. Hand-rolled stdlib OTLP/HTTP JSON emitters (only for single-step span emitters in tools that may not depend on the SDK) MUST: (a) hex ids, decimal-string nanosecond fields, lowerCamelCase keys, `Content-Type: application/json`; (b) a no-redirect opener (Authorization must not follow a 3xx); (c) a short timeout (at most 2-5 s) and never raise: telemetry failure never changes the exit code; (d) honour `OTEL_SDK_DISABLED`, the endpoint and header env vars exactly as the spec resolves them (signal endpoint wins, base gets `/v1/traces`); (e) parse `TRACEPARENT` strictly and propagate with an env copy (and drop stale `TRACESTATE`); (f) emit only closed-set attribute values (no argv, no env); (g) ship a test that posts to a local receiver and a Collector `debug` run in the acceptance suite; (h) carry a comment naming the SDK path as the upgrade when more than one span, metrics or logs are needed. Rationale: bep_to_otlp.py ignores protocol/timeout/compression; the Authorization-redirect leak is real. Verify: reading heuristic plus `grep -nE 'HTTPRedirectHandler|redirect_request'` in the file, `grep -nE 'timeout=[0-9]'`, and a test file exists that mentions `traceId`.

**TypeScript / JavaScript**

T1. Use matching lines: `@opentelemetry/sdk-node` `0.30N.x` with stable `3.N.x` packages and `@opentelemetry/api` `^1.10`; Node `>=22.15.0`; import tracer provider types from `@opentelemetry/sdk-trace`, never `sdk-trace-base`/`sdk-trace-node`. Rationale: removed in 3.0.0; the README table is stale. Verify: `git ls-files -z '*package.json' | xargs -0 -r grep -nE '@opentelemetry/(sdk-trace-base|sdk-trace-node|sdk-trace-web|exporter-jaeger|propagator-jaeger)'` is empty; `npm ls @opentelemetry/api` shows one 1.10.x.

T2. Start the SDK with `startNodeSdk()` for new code; `new NodeSDK()` only for existing code being migrated. Rationale: `startNodeSdk` is the documented direction and the only path with declarative config. Verify: `git ls-files -z '*.ts' '*.mjs' '*.js' | xargs -0 -r grep -nE 'new NodeSDK\('` shows only files tagged for migration.

T3. Every exit path of a process that started the SDK `await`s `sdk.shutdown()` inside try/catch before `process.exit()`; SIGTERM handler does the same and exits `128+15`. Rationale: `process.exit` skips `beforeExit`; `shutdown()` rejects on export failure and would turn into exit 1. Verify: `git ls-files -z '*.ts' '*.mjs' '*.js' | xargs -0 -r grep -lE 'startNodeSdk|new NodeSDK' | xargs -r grep -nE 'process\.exit\('` each hit is preceded within 8 lines by `shutdown(`; and `grep -nE 'await [a-zA-Z.]*sdk\.shutdown\(\)'` hits are inside a `try`.

T4. A CLI sets `OTEL_LOG_LEVEL=none` (or `logLevel: 'none'`, or `error`) before `startNodeSdk`. Rationale: default INFO diagnostics print to stdout. Verify: run the CLI with telemetry on, `cmd >out.txt 2>err.txt`, `out.txt` contains no `OTEL_` text: `grep -c 'OTEL_' out.txt` is 0.

T5. Load the SDK lazily: `await import('@opentelemetry/sdk-node')` only after the opt-in check passes. Rationale: 0.4 s import cost for users with telemetry off. Verify: `git ls-files -z '*.ts' '*.mjs' | xargs -0 -r grep -nE "^import .* from '@opentelemetry/(sdk-node|exporter-)"` has no hit in CLI entry modules.

T6. Instrumented services preload the SDK: `node --import ./telemetry.mjs` (ESM) or `--require` (CJS), plus `--experimental-loader=@opentelemetry/instrumentation/hook.mjs` for ESM; the preload file contains no application imports. Rationale: modules imported before the SDK are not patched. Verify: `grep -nE 'node .*(--import|--require)'` in the service start script/Dockerfile; the preload file's imports are all `@opentelemetry/*` or `node:*`.

T7. Read the carrier with `@opentelemetry/propagator-env-carrier` `EnvironmentGetter` (carrier `undefined`), write with `EnvironmentSetter(copy)` where `copy = { ...process.env }`, pass `copy` as `env` to `spawn`/`execFile`; never assign `process.env.TRACEPARENT`. Rationale: spec flow "copy, modify copy, inject"; the package is experimental, pin it exactly. Verify: `git ls-files -z '*.ts' '*.mjs' '*.js' | xargs -0 -r grep -nE 'process\.env\.(TRACEPARENT|TRACESTATE|BAGGAGE)\s*='` is empty; `grep -nE 'propagator-env-carrier'` in package.json uses an exact version (no `^`).

T8. Treat OTel logs as Development in JS: no dependency on `@opentelemetry/api-logs` in library code; keep TS-OBS-02 (no logging library in a CLI) unchanged and do not route `console.*` through OTel logs. Rationale: `api-logs` is `0.223.0`; Deno exports `console.*` as logs automatically. Verify: `grep -nE '@opentelemetry/(api-logs|sdk-logs)'` only in service packages.

T9. Deno: set `OTEL_DENO=true` only for services; for a CLI step read the carrier explicitly (Deno does not) and set `OTEL_EXPORTER_OTLP_PROTOCOL`; never rely on observable metrics at exit. Rationale: probes. Verify: `grep -nE 'OTEL_DENO'` appears only in service task files.

**VS Code**

V1. An extension that sends any telemetry (own endpoint, OTLP, CLI pass-through) must gate on `vscode.env.isTelemetryEnabled` and re-gate on `vscode.env.onDidChangeTelemetryEnabled`; do not read `telemetry.telemetryLevel` alone. Verify: `git ls-files -z '*.ts' | xargs -0 -r grep -lE 'telemetry|otlp|OTEL_'` each file or its importer matches `isTelemetryEnabled`.

V2. The extension's own usage events use `vscode.env.createTelemetryLogger(sender)` with a `flush()` implementation; custom settings are tagged `telemetry` and `usesOnlineServices`. Verify: `package.json` `contributes.configuration` entries containing `telemetry` have `"tags": ["telemetry", "usesOnlineServices"]`; `grep -n createTelemetryLogger` hits.

V3. A spawned CLI receives the editor decision at spawn time: when `!isTelemetryEnabled`, spawn env sets the tool's opt-out and removes its opt-in variable; the extension never forwards `TRACEPARENT` unless both editor and tool allow it. Verify: the spawn helper (grim.ts-like) contains `isTelemetryEnabled` within 30 lines of the `env:` construction; a test spawns with a fake `isTelemetryEnabled=false` and asserts the child env has no opt-in variable.

## AI-agent angle

What an LLM typically gets wrong here, and the smallest mechanical check:

| Mistake (trained-on idiom) | Why wrong in 2026-12 | Check |
|---|---|---|
| `from opentelemetry.sdk._logs import LoggingHandler` | deprecated, warns | P9 grep |
| `OTEL_EXPORTER_OTLP_TIMEOUT=10000` for "10 seconds" in a Python tool | 10 000 seconds | P4 grep; probe in finding 4 |
| `opentelemetry-instrument python app.py` for a CLI / `opentelemetry-bootstrap -a install` under uv | gRPC default, uv sync wipes bootstrap | P3 grep |
| `import { NodeSDK } from '@opentelemetry/sdk-node'` plus `@opentelemetry/sdk-trace-node` / `sdk-trace-base` | removed in 3.x, `ERESOLVE` | T1 grep |
| Trusting the root README table (`2.0.x / 0.200.x`) or `@opentelemetry/semantic-conventions` auto-pairing | stale | T1 `npm ls` |
| `process.on('exit', () => sdk.shutdown())` | async work in `exit` handler never completes | T3 grep (`on\('exit'`) |
| `await sdk.shutdown()` without try/catch | rejection turns telemetry failure into exit 1 | T3 |
| `os.environ["TRACEPARENT"] = ...` before `subprocess.run` | mutates parent; leaks to later children | P6 grep |
| Expecting `TRACEPARENT` to be picked up automatically (Python, Node, Deno) | none of them does | probe; P7/T7 |
| Assuming a library's `BatchSpanProcessor` is fork-safe or that `OTEL_BSP_EXPORT_TIMEOUT` bounds exit | partly, see findings 3 and 4 | P5, P8 |
| Using `mp.Process` and returning from the child without flush | `os._exit`, span lost | P8 grep |
| Copying `base64` ids from `MessageToDict` into a hand-written JSON body | ids must be hex | P11(a); Collector accepts only valid ids |
| Python 3 `http.client`/`urllib` POST without a redirect guard in an exporter with `Authorization` | credential replay on 3xx | P11(b) grep |
| Using `OTEL_EXPORTER_OTLP_ENDPOINT=localhost:4317` for HTTP exporters | gRPC port, no scheme | grep `:4317` next to `http` exporter |
| VS Code: reading `workspace.getConfiguration('telemetry').get('telemetryLevel')` | guide says that can disagree with `isTelemetryEnabled` | V1 grep |

## Contested / evolving

- Python logs API/SDK: under active breaking-change work (CHANGELOG banner, 2026-12); expect `LoggingHandler` and module paths to move again. Trend: stabilisation in 2027.
- Python OTLP timeout unit: spec says milliseconds, Python reads seconds, issue 4555 open since 2025-04; no fix visible in 1.45.3. Whether it will be changed to ms (a breaking change) or documented: UNVERIFIED.
- Python fork: the code now handles fork, the docs still recommend init-after-fork, and issue 2767 is open. Practice leans on "init post-fork" for servers; trend toward SDK-managed.
- Python env carrier: lives in a private module; #5366 (1.44.0) already changed `EnvironmentGetter.get`. Trend toward a public path once the spec status lands; UNVERIFIED timing.
- JS: `startNodeSdk()` is replacing `NodeSDK`; 0.302.0 renamed `@opentelemetry/configuration` to `sdk-config`; experimental packages change every release. Pin exact versions of `0.30x` packages.
- JS ESM loading: `--experimental-loader` hook is documented as temporary, `module.register` is the stated direction (esm-support.md).
- Env-var carrier spec: raw file says Stable (spec 1.63 per the map); the env-carrier dive owns the status dispute. JS and Python carrier packages are experimental/private regardless.
- Deno OTel: "in development", features arrive per minor (`grpc` 2.8, HTTP/2 tracing 2.9).
- Stdlib JSON vs SDK: the new official JSON exporter (Beta) narrows the case for hand-rolled emitters; trend is toward fewer sanctioned hand-rolled exporters as 1.45.x matures.

## Sources

Primary = official spec, project repos/changelogs, package registries and code I ran.

| URL | What it is | Date/era | Why worth reading |
|---|---|---|---|
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/CHANGELOG.md | Python release notes (primary) | 1.45.3 2026-12-01 | transport switch/restore, env carrier history, fork fixes |
| https://pypi.org/pypi/opentelemetry-sdk/json | PyPI metadata (primary) | 1.45.3 | version, `requires_python`, classifiers |
| https://pypi.org/pypi/opentelemetry-exporter-otlp-json-http/json | PyPI metadata (primary) | 0.66b3 | official JSON exporter, Beta, dependencies |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-sdk/src/opentelemetry/sdk/_shared_internal/__init__.py | `BatchProcessor` source (primary) | main, 2026-12 | `register_at_fork`, unused export timeout (issue 4555) |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/exporter/opentelemetry-exporter-otlp-proto-http/src/opentelemetry/exporter/otlp/proto/http/_common/__init__.py | OTLP/HTTP endpoint, timeout, transport resolution (primary) | main | seconds vs ms, default endpoint |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-api/src/opentelemetry/propagators/_envcarrier.py | Python env carrier (primary) | main | normalisation, private module |
| https://github.com/open-telemetry/opentelemetry-python/issues/4555 | issue: `OTEL_*_EXPORT_TIMEOUT` does nothing (primary) | open, updated 2026-10-11 | confirms the gap |
| https://github.com/open-telemetry/opentelemetry-python/issues/2767 | issue: fork and metric reader (primary) | open, updated 2026-07-19 | context for fork behaviour |
| https://opentelemetry.io/docs/zero-code/python/troubleshooting/ | Python troubleshooting incl. uv and fork (primary docs) | 2026 | uv bootstrap workaround, post-fork init, `service.instance.id` |
| https://opentelemetry.io/docs/languages/python/ | Python status table | 2026-12 | Logs Development |
| https://opentelemetry.io/docs/languages/js/ | JS status table | 2026-12 | Logs Development, Node support |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/CHANGELOG.md | JS stable-package release notes (primary) | 3.1.2 2026-12-02 | removals, logs stable, Node floor |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/CHANGELOG.md | JS experimental release notes (primary) | 0.302.0 2026-12-02 | `startNodeSdk`, env-carrier entries |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/experimental/packages/opentelemetry-sdk-node/README.md | sdk-node README (primary) | 0.302.0 | `startNodeSdk`, `OTEL_LOG_LEVEL`, shutdown example |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/README.md | JS repo README (primary) | main | stale compatibility table, logs "Stable" |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-js/main/doc/esm-support.md | JS ESM/init-order guide (primary) | main | `--import`, `--require`, loader hook |
| https://registry.npmjs.org/@opentelemetry/propagator-env-carrier | npm package README (primary) | 0.302.0 | JS env carrier usage |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/protocol/exporter.md | OTLP exporter spec (primary) | main | defaults 4318/4317, 10 s, protocol |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/common.md | spec: timeout type (primary) | main | "MUST be ... milliseconds" |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/configuration/sdk-environment-variables.md | spec: SDK env vars (primary) | main | `OTEL_BSP_*`, `OTEL_BLRP_*` ms defaults |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-specification/main/specification/context/env-carriers.md | spec: env carriers (primary) | main, Status Stable | process spawning flow, "MUST NOT spawn" sentence |
| https://raw.githubusercontent.com/open-telemetry/opentelemetry-proto/main/docs/specification.md | OTLP spec incl. JSON mapping (primary) | main | hex ids, int64 as strings |
| https://docs.deno.com/runtime/fundamentals/open_telemetry/ | Deno OTel docs (primary) | Deno 2.9 | `OTEL_DENO`, protocols, flush limits |
| https://raw.githubusercontent.com/microsoft/vscode/main/src/vscode-dts/vscode.d.ts | VS Code API typings (primary) | main | exact telemetry API signatures |
| https://raw.githubusercontent.com/microsoft/vscode-docs/main/api/extension-guides/telemetry.md | VS Code telemetry guide (primary) | main | do/don't list |
| https://opentelemetry.io/docs/languages/python/exporters/ | Python exporters docs | 2026 | background on exporter docs (not relied on for the unit claim; code and probes were) |
| https://oneuptime.com/blog/post/2026-02-06-troubleshoot-python-otel-uv-sync/view | third-party write-up (secondary) | 2026-02 | corroborates uv sync issue; not relied on |
| web search: Bun and OpenTelemetry (Datadog, oneuptime, Bun docs results) | secondary, snippets only | 2026 | Bun not verified; marked UNVERIFIED |

Fleet references (read-only): `/home/mherwig/dev/ocx-sh/ocx-mirror-sdk/src/ocx_mirror_sdk/sbom/syft.py:99`, `/home/mherwig/dev/ocx-sh/ocx/scripts/bep_to_otlp.py:728-787`, `/home/mherwig/dev/grimoire-rs/vscode/src/grim.ts:914`, `/home/mherwig/dev/grimoire-rs/vscode/src/extension.ts:126`, audits under `.agents/research/telemetry-audit/`.
