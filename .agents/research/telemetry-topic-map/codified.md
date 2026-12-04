---
title: Telemetry topic map - codified practice (enforced rules, lints, policies)
corpus: codified practice - semconv registry, Weaver, SDK env vars, Prometheus rules/lints, Collector policy processors, org standards, usage-telemetry policy, CI identity variables
agent: scout-codified (landscape scout)
model: claude-sonnet-5-5
date_researched: 2026-12-04
sources_count: 41 fetched OK (plus 3 search result pages); 9 attempted and failed or empty, listed under Sources
---

All version, stability and era claims below are dated "as of 2026-12-04" and come from the fetched pages. Stability words are what the fetched page says. Where a fetch summary did not show a fact, the row says "not read".

## What was surveyed

OpenTelemetry spec and semconv (fetched):
- [semconv index, version 1.45.0](https://opentelemetry.io/docs/specs/semconv/)
- [semconv attribute registry](https://opentelemetry.io/docs/specs/semconv/registry/attributes/)
- [naming rules](https://opentelemetry.io/docs/specs/semconv/general/naming/)
- [recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/)
- [CLI program spans](https://opentelemetry.io/docs/specs/semconv/cli/cli-spans/)
- [CI/CD spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/), [CI/CD metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/), [CI/CD resource](https://opentelemetry.io/docs/specs/semconv/resource/cicd/)
- [resource](https://opentelemetry.io/docs/specs/semconv/resource/), [service](https://opentelemetry.io/docs/specs/semconv/resource/service/)
- [HTTP spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/), [DB migration / opt-in env var](https://opentelemetry.io/docs/specs/semconv/non-normative/db-migration/)
- [SDK env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/), [OTLP exporter env vars](https://opentelemetry.io/docs/specs/otel/protocol/exporter/)
- [env-var context carriers](https://opentelemetry.io/docs/specs/otel/context/env-carriers/), [trace SDK (samplers, flush)](https://opentelemetry.io/docs/specs/otel/trace/sdk/)
- [telemetry schemas](https://opentelemetry.io/docs/specs/otel/schemas/), [Prometheus/OpenMetrics compatibility](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/)
- [semconv repo docs README](https://github.com/open-telemetry/semantic-conventions/blob/main/docs/README.md), [declarative config repo](https://github.com/open-telemetry/opentelemetry-configuration)
- [Weaver repo](https://github.com/open-telemetry/weaver), [Weaver usage.md](https://github.com/open-telemetry/weaver/blob/main/docs/usage.md)

Prometheus and rule linting: [naming](https://prometheus.io/docs/practices/naming/), [instrumentation](https://prometheus.io/docs/practices/instrumentation/), [pushing](https://prometheus.io/docs/practices/pushing/), [promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/), [pint check list](https://cloudflare.github.io/pint/checks/), [pint repo](https://github.com/cloudflare/pint).

Collector: [processor README (order)](https://github.com/open-telemetry/opentelemetry-collector/blob/main/processor/README.md), [memory_limiter](https://github.com/open-telemetry/opentelemetry-collector/blob/main/processor/memorylimiterprocessor/README.md), [redaction](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/redactionprocessor/README.md), [tail sampling](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/tailsamplingprocessor/README.md), [contrib processor dir](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor).

Org standards: [Google SRE monitoring chapter](https://sre.google/sre-book/monitoring-distributed-systems/), [Sentry server-side scrubbing](https://docs.sentry.io/security-legal-pii/scrubbing/server-side-scrubbing/), [Azure WAF observability](https://learn.microsoft.com/en-us/azure/well-architected/operational-excellence/observability), [CloudEvents](https://cloudevents.io/).

Usage-telemetry policy: [donottrack.sh](https://donottrack.sh/), [Go telemetry](https://go.dev/doc/telemetry), [.NET CLI telemetry](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry), [Homebrew analytics](https://docs.brew.sh/Analytics), [Next.js telemetry](https://nextjs.org/telemetry), [VS Code telemetry](https://code.visualstudio.com/docs/configure/telemetry), [Mozilla data collection](https://wiki.mozilla.org/Data_Collection), [LF telemetry policy](https://www.linuxfoundation.org/legal/telemetry-data-policy), [GDPR recital 30](https://gdpr-info.eu/recitals/no-30/).

CI identity variables: [GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/variables), [GitLab](https://docs.gitlab.com/ci/variables/predefined_variables/), [Buildkite](https://buildkite.com/docs/pipelines/configure/environment-variables) (last 10 KB unread), [CircleCI](https://circleci.com/docs/reference/variables/), [Azure Pipelines](https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables) (last 2 KB unread), [Jenkins](https://www.jenkins.io/doc/book/pipeline/jenkinsfile/#using-environment-variables).

Not obtained (do not cite as read): consoledonottrack.com (domain now serves unrelated spam), Apple required-reason docs (JS page, empty), AWS Well-Architected OPS page (empty), GitLab analytics handbook (auth redirect), Sourcegraph observability doc (404), ECS guidelines (404), EDPB Art 5(3) guidelines (404), EUR-Lex ePrivacy (empty), HTTP migration guide (404), Debian/Fedora/Nix policy (only search snippets).

## Candidate topics

Priority is for the project shape (Rust/Python/TS CLIs, CI pipelines of short invocations, SDKs wrapping a CLI, installers).

| slug | topic (question) | why it matters | source | covered? | prio |
|---|---|---|---|---|---|
| env-carrier-propagation | How does a short-lived tool read TRACEPARENT/TRACESTATE/BAGGAGE from its environment and hand them to children? | Stable spec for CI/CLI/batch, but names the keys only through propagators; normalizes to `^[A-Z_][A-Z0-9_]*$`; says read once at startup, copy env per child, no secrets | [env-carriers](https://opentelemetry.io/docs/specs/otel/context/env-carriers/) | no | high |
| cli-span-semconv | What does a CLI process span look like (name, exit code, error, kind INTERNAL vs CLIENT)? | `process.executable.name`, `process.exit.code`, `process.pid` Required (RC); error iff exit code != 0; whole doc Development; context propagation is a TODO | [cli-spans](https://opentelemetry.io/docs/specs/semconv/cli/cli-spans/) | no | high |
| command-args-redaction | Is `process.command_args` safe to record? | Spec says SHOULD NOT collect by default without sanitization; secrets land in argv | [cli-spans](https://opentelemetry.io/docs/specs/semconv/cli/cli-spans/) | no | high |
| cicd-run-identity | Which ids name a pipeline run, attempt, job and task across providers, and which OTel attributes carry them? | Providers disagree on re-run semantics (GitHub run id stable, attempt increments; Buildkite new retry count; GitLab job id new per retry); semconv `cicd.pipeline.task.run.id` is "unique within a run" | [GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/variables), [GitLab](https://docs.gitlab.com/ci/variables/predefined_variables/), [cicd-spans](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/) | no | high |
| cicd-semconv-stability | Which cicd.* attributes and metrics can be relied on? | Everything is Release Candidate except `error.type`; 5 metrics (`cicd.pipeline.run.duration` s, `.active`, `.errors`, `cicd.worker.count`, `cicd.system.errors`) all "recommended" | [cicd-metrics](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/) | no | high |
| cicd-worker-vs-run | How do worker identity (`cicd.worker.id`) and run identity differ in a multi-machine run? | One run spans many workers; worker.id Required in the resource spec; runner names can repeat (GitHub) | [cicd resource](https://opentelemetry.io/docs/specs/semconv/resource/cicd/) | no | medium |
| service-instance-id-short-lived | What is `service.instance.id` for a process that lives 200 ms? | Must be unique per (namespace,name); UUID v1/v4 advised, v5 if derived; a per-process random id creates one series per invocation | [service](https://opentelemetry.io/docs/specs/semconv/resource/service/) | no | high |
| service-name-default | What does a tool get if it forgets `service.name`? | SDK emits `unknown_service:<executable>`; silent mis-grouping | [service](https://opentelemetry.io/docs/specs/semconv/resource/service/) | no | medium |
| env-var-precedence | In what order do `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES`, per-signal and general OTLP vars, and `OTEL_CONFIG_FILE` win? | Service name beats resource attrs; per-signal beats general; config file makes all other env vars ignored except substituted ones; empty equals unset | [sdk env](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/), [otlp exporter](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) | no | high |
| env-var-parsing | How are booleans, enums and numbers parsed from OTEL_* vars? | Only case-insensitive "true" is true; unknown enum warns and is ignored; numbers fall back to unset | [sdk env](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/) | no | medium |
| env-var-inventory | Which OTEL_* variables must a rule set know, and which are deprecated or Development? | ~50 vars; Zipkin, `jaeger`/`ottrace` propagators, `logging` exporter, `OTEL_EXPERIMENTAL_CONFIG_FILE` deprecated; Prometheus exporter and `otlp/stdout` Development | [sdk env](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/) | no | medium |
| otlp-endpoint-defaults | What does an unconfigured SDK do with its endpoint, protocol and timeout? | Default `http://localhost:4318`, `http/protobuf`, 10 s timeout; general endpoint gets `/v1/traces` appended, per-signal is used as-is | [otlp exporter](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) | no | high |
| flush-on-exit | How does a short-lived process guarantee spans and metrics leave before exit? | Batch processor defaults: 5 s delay, queue 2048 (excess dropped), export timeout 30 s; ForceFlush/Shutdown "only when necessary" e.g. FaaS; process may exit first | [trace sdk](https://opentelemetry.io/docs/specs/otel/trace/sdk/) | no | high |
| exit-latency-budget | How much delay may telemetry add at exit and how is it bounded? | OTLP timeout covers all retries and is not reset; 10 s default is a long hang for a CLI | [otlp exporter](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) | no | high |
| sampling-consistency | How do N processes of one run make the same sampling decision? | ParentBased default `ParentBased(AlwaysOn)`; TraceIdRatioBased deprecated, not cross-SDK compatible, root only; ProbabilitySampler uses rightmost 7 bytes of TraceId, writes `th` to tracestate | [trace sdk](https://opentelemetry.io/docs/specs/otel/trace/sdk/) | no | high |
| trace-id-randomness | Are trace ids random enough for consistent probability sampling when a CI system supplies them? | Consistent sampling depends on R bits (7 rightmost bytes) or explicit randomness | [trace sdk](https://opentelemetry.io/docs/specs/otel/trace/sdk/) | no | medium |
| tail-sampling-topology | Is tail sampling feasible for CI/CLI fleets? | All spans of a trace must reach one collector (two-tier load-balancer), `decision_wait` 30 s, in-memory; trace-only beta | [tailsampling](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/tailsamplingprocessor/README.md) | no | medium |
| semconv-stability-map | Which semconv areas are Stable, RC or Development today, and what may rules cite? | Index shows no per-area stability; per-page: HTTP spans Stable (some Development), resource service/telemetry.sdk Stable, CLI/CI-CD RC or Development, error recording Development, exceptions-as-logs | [http-spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/), [resource](https://opentelemetry.io/docs/specs/semconv/resource/) | no | high |
| semconv-opt-in-env | How does `OTEL_SEMCONV_STABILITY_OPT_IN` migrate old to new names? | Comma list; `<area>` = new only, `<area>/dup` = both, dup wins; 6-month maintenance window; only for experimental-to-first-stable | [db-migration](https://opentelemetry.io/docs/specs/semconv/non-normative/db-migration/), [http-spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) | no | medium |
| attribute-naming-rules | What naming rules does a custom attribute or metric have to satisfy? | Lowercase, dot namespaces, snake_case, `otel.*` reserved, custom names need reverse-domain or app prefix, never reuse existing namespaces; printable ASCII, no consecutive delimiters | [naming](https://opentelemetry.io/docs/specs/semconv/general/naming/) | no | high |
| metric-naming-units | How are OTel metrics named and united (UCUM) vs Prometheus? | OTel: no unit in name, no `_total`, singular; Prometheus: base-unit suffix, `_total`; translation appends unit and `_total` | [naming](https://opentelemetry.io/docs/specs/semconv/general/naming/), [prom naming](https://prometheus.io/docs/practices/naming/), [compat](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/) | no | high |
| cardinality-budget | How many label values are too many, and which attributes are forbidden as metric dimensions? | Prometheus: most metrics no labels, <10 typical, >100 rethink, never user ids/emails; semconv `error.type` and `http.request.method` `_OTHER` fallback exist for this | [instrumentation](https://prometheus.io/docs/practices/instrumentation/), [http-spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) | no | high |
| error-type-discipline | What goes in `error.type`, span status and exceptions? | Low-cardinality, absent on success, same value on span and metric; record exceptions as logs once; handled/retried errors are not recorded | [recording-errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/) | no | high |
| batch-job-metrics | How do batch jobs and CLIs expose metrics given Prometheus scraping fails for them? | Pushgateway only for service-level batch jobs, never forgets series, loses `up`; node-exporter textfile for machine-level; jobs under ~15 min cadence should be daemons; key metric is last-success timestamp | [pushing](https://prometheus.io/docs/practices/pushing/), [instrumentation](https://prometheus.io/docs/practices/instrumentation/) | no | high |
| resource-to-prom-mapping | What happens to resource attributes when OTLP lands in Prometheus? | Only `target_info` (Development) plus job/instance; promotion is opt-in; scope becomes `otel_scope_*` labels; colliding keys joined with `;` | [compat](https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/) | no | medium |
| rule-lint-toolchain | What does a telemetry CI gate lint, and with which tool? | `promtool check metrics/rules/config` (lint modes all/none/duplicate-rules); pint has 36 named checks (e.g. promql/rate, promql/series, alerts/for, rule/owner, query/cost); Weaver `registry check`/`diff` for names | [promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/), [pint](https://cloudflare.github.io/pint/checks/) | no | medium |
| weaver-registry-gate | Can Weaver enforce the project's own attribute registry and live-check emitted telemetry? | `registry check` with Rego policies, `diff` vs baseline, `live-check` over OTLP with `--fail-on` and `--fail-on-coverage-below`, `generate` for typed constants | [weaver usage](https://github.com/open-telemetry/weaver/blob/main/docs/usage.md) | no | high |
| schema-url-evolution | How do renamed attributes stay readable across versions? | Schema URL ends in version; files immutable; rename transformation; OTLP `schema_url` on resource and scope; SDK emission still "work in progress" | [schemas](https://opentelemetry.io/docs/specs/otel/schemas/) | no | medium |
| declarative-config | Should the rule set recommend `OTEL_CONFIG_FILE` over env vars? | JSON-schema YAML config, env substitution only; when set it disables all other env vars; schema/stability level not stated on repo page (not read) | [env vars](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/), [repo](https://github.com/open-telemetry/opentelemetry-configuration) | no | medium |
| url-and-query-redaction | Which URL parts must be redacted before recording? | `url.full` credentials become `REDACTED:REDACTED`; Development list of query keys (X-Amz-Signature, sig, Signature ...); case-sensitive; override replaces defaults | [http-spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) | no | high |
| pii-scrub-pipeline | Where is PII scrubbed (SDK, Collector, backend) and what fails closed? | Redaction processor: empty `allowed_keys` = nothing passes; `blocked_values` regex; HMAC hash for low-entropy (IP); logs/metrics alpha, traces beta. Sentry scrubs password/secret/token/bearer + card numbers by default | [redaction](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/redactionprocessor/README.md), [Sentry](https://docs.sentry.io/security-legal-pii/scrubbing/server-side-scrubbing/) | no | high |
| collector-order | In what order do policy processors run? | memory_limiter first, then dropping/sampling, then context-dependent (k8sattributes), then enrich/transform, batch last | [processor README](https://github.com/open-telemetry/opentelemetry-collector/blob/main/processor/README.md) | no | low |
| optout-precedence | Which opt-out signals does a tool honour and in what order? | `DO_NOT_TRACK=1` (donottrack.sh), vendor vars (`DOTNET_CLI_TELEMETRY_OPTOUT`, `HOMEBREW_NO_ANALYTICS`, `NEXT_TELEMETRY_DISABLED`), command (`go telemetry off`, `next telemetry disable`), CI auto-detect; no spec of precedence exists | [donottrack](https://donottrack.sh/), [.NET](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry), [Homebrew](https://docs.brew.sh/Analytics), [Next.js](https://nextjs.org/telemetry), [Go](https://go.dev/doc/telemetry) | no | high |
| consent-model | Opt-in, opt-out or local-only default? | Go: `local` default, upload opt-in, approved-counter allowlist, sampled; LF policy: not by default, consent first, fully anonymized; Mozilla: category 1-2 default-on allowed, 3-4 off; .NET/Homebrew/Next.js: default on | [Go](https://go.dev/doc/telemetry), [LF](https://www.linuxfoundation.org/legal/telemetry-data-policy), [Mozilla](https://wiki.mozilla.org/Data_Collection) | no | high |
| data-allowlist-governance | How is "what may be collected" reviewed and versioned? | Go public proposal + chart config; Mozilla data steward + yearly review; VS Code `--telemetry` event dump; Next.js `NEXT_TELEMETRY_DEBUG=1` prints, sends nothing | [Go](https://go.dev/doc/telemetry), [Mozilla](https://wiki.mozilla.org/Data_Collection), [Next](https://nextjs.org/telemetry) | no | high |
| anon-id-and-ip | Are installation ids, hashed MACs and IPs personal data? | GDPR recital 30 names IP and cookie identifiers; .NET sends hashed MAC + 3-octet IP; VS Code hashed NIC id; Homebrew payload has no id or IP field. ePrivacy 5(3) and EDPB text not obtained | [recital 30](https://gdpr-info.eu/recitals/no-30/), [.NET](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry), [Homebrew](https://docs.brew.sh/Analytics) | no | high |
| crash-report-contents | What may a crash report contain? | .NET: exception type + stack of tool code only, but custom builds leak unhashed build paths; Go stack counters: function names and lines only | [.NET](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry), [Go](https://go.dev/doc/telemetry) | no | medium |
| silent-failure-detached-send | How is usage telemetry made unable to hurt the tool? | Homebrew: detached background process, short timeout, silent failure; Azure WAF: fire-and-forget, telemetry failure must not cascade | [Homebrew](https://docs.brew.sh/Analytics), [Azure WAF](https://learn.microsoft.com/en-us/azure/well-architected/operational-excellence/observability) | no | high |
| ci-and-agent-detection | How does a tool detect CI and AI-agent callers, and report them without leaking? | .NET checks TF_BUILD, GITHUB_ACTIONS, CI, JENKINS pair, etc. as boolean only; since SDK 10 also reports agent name from `CLAUDECODE`, `GITHUB_COPILOT_CLI_MODE`, `CURSOR_EDITOR`, `GEMINI_CLI` | [.NET](https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry) | no | high |
| offline-airgap | What happens with no network, proxy or blocked endpoint? | Go local-only counters are mmap files that survive crashes; OTLP timeout covers all retries; no source fetched states an air-gap rule | [Go](https://go.dev/doc/telemetry), [otlp](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) | no | medium |
| distro-phone-home | Will distros patch out or reject telemetry? | Debian keeps a PrivacyIssues wiki and patches phone-home out; Fedora and Nix have no written policy, only threads leaning opt-in (search snippets, policy text not read) | [search: Debian/Fedora/Nix](https://wiki.debian.org/PrivacyIssues), [Nix thread](https://discourse.nixos.org/t/should-commercial-actors-ship-telemetry-in-nixpkgs/60279) | no | medium |
| alerting-rules | Which alerting rules does a pipeline-health dashboard honour? | SRE: page on user-visible symptoms, four golden signals, histograms with ~3x buckets; Azure: alert on health-state transitions; Prometheus: last-success timestamp | [SRE](https://sre.google/sre-book/monitoring-distributed-systems/), [Azure WAF](https://learn.microsoft.com/en-us/azure/well-architected/operational-excellence/observability) | no | low |
| privacy-manifest-mobile | Do Apple privacy manifests apply to Swift SDKs? | Declared from memory only: PrivacyInfo.xcprivacy, five required-reason API categories; page not obtained, verify before use | [Apple doc](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api) | no | low |

## Surprises

- consoledonottrack.com, the expected home of DO_NOT_TRACK, now serves unrelated spam content. The live standard is at [donottrack.sh](https://donottrack.sh/): value `1`, no adopter list on the page, and it presents the vendor-specific variables as the problem. A search result relays an unverified claim that the creator called it a mistake.
- The env-var carrier spec is Stable but does not name TRACEPARENT, TRACESTATE or BAGGAGE. It leaves key names to propagators and only specifies normalization to uppercase. Its caveats section also contains a sentence that child processes "must not be spawned as part of this propagation" (as summarized by the fetch tool; re-read the page before authoring).
- The CLI-spans semconv is Development, has no trace-propagation guidance (open TODO), and the registry namespace list has no `cli` namespace. CI/CD conventions are only Release Candidate. Rules cannot claim these are stable.
- Semconv index is at 1.45.0 and Generative AI conventions moved to their own repository; the registry also now lists `mcp`, `test`, `mainframe`, `zos`, `telemetry`, `pprof` and `profile` namespaces (names only; stability not shown).
- `TraceIdRatioBased` is deprecated in favour of a new ProbabilitySampler, with "not before 2027-01-01" for removal. Sampler guidance in older docs is stale.
- Exceptions are now recorded as log records, not span events (recording-errors, Development).
- The Prometheus lint list is not documented on the promtool page; `check metrics --lint` only offers all/none. The individual checks live in source (the promlint source URL I tried returned 404).
- .NET SDK 10 reports which AI coding agent invoked it, by env var. This is directly relevant to a fleet of agent-driven CLIs, and is a precedent for reporting agent identity.
- Homebrew claims no user id and no IP field in its payload, yet keeps events 365 days; .NET sends a hashed MAC and 3-octet IP. The two defensible designs differ completely.
- GitLab's analytics handbook is now behind an auth redirect, so its instrumentation rules cannot be cited from a public URL.
- The memory_limiter doc says the limiter returns errors upstream and data is lost if the sender does not retry. Short-lived CLIs rarely retry.
- Re-run semantics differ per provider: GitHub keeps `GITHUB_RUN_ID` and increments `GITHUB_RUN_ATTEMPT`; Azure increments `System.JobAttempt`; Buildkite and GitLab expose a retry count (0 on first run); CircleCI docs say nothing about reruns. One normalization rule is needed.

## Sources

| URL | what it is | date/era |
|---|---|---|
| https://opentelemetry.io/docs/specs/semconv/ | semconv index, version 1.45.0 | 2026-12 fetch |
| https://opentelemetry.io/docs/specs/semconv/registry/attributes/ | attribute registry namespaces | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/general/naming/ | attribute/metric naming, units | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/general/recording-errors/ | error recording (Development) | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/cli/cli-spans/ | CLI process spans (Development) | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/ | CI/CD spans (RC) | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/cicd/cicd-metrics/ | CI/CD metrics (RC) | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/resource/cicd/ | CI/CD resource (RC) | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/resource/ | resource conventions | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/resource/service/ | service.* (Stable) | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/http/http-spans/ | HTTP spans, opt-in, url redaction | 2026-12 |
| https://opentelemetry.io/docs/specs/semconv/non-normative/db-migration/ | opt-in env var semantics | 2026-12 |
| https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/ | OTEL_* variables | 2026-12 |
| https://opentelemetry.io/docs/specs/otel/protocol/exporter/ | OTLP exporter env, retry | 2026-12 |
| https://opentelemetry.io/docs/specs/otel/context/env-carriers/ | env-var context carrier (Stable) | 2026-12 |
| https://opentelemetry.io/docs/specs/otel/trace/sdk/ | samplers, flush, processors | 2026-12 |
| https://opentelemetry.io/docs/specs/otel/schemas/ | telemetry schemas (Stable) | 2026-12 |
| https://opentelemetry.io/docs/specs/otel/compatibility/prometheus_and_openmetrics/ | OTLP to Prometheus | 2026-12 |
| https://github.com/open-telemetry/semantic-conventions/blob/main/docs/README.md | semconv area list | 2026-12 |
| https://github.com/open-telemetry/opentelemetry-configuration | declarative config repo | 2026-12 |
| https://github.com/open-telemetry/weaver | Weaver overview | 2026-12 |
| https://github.com/open-telemetry/weaver/blob/main/docs/usage.md | Weaver commands, policies | 2026-12 |
| https://prometheus.io/docs/practices/naming/ | metric/label naming | 2026-12 |
| https://prometheus.io/docs/practices/instrumentation/ | instrumentation rules | 2026-12 |
| https://prometheus.io/docs/practices/pushing/ | Pushgateway guidance | 2026-12 |
| https://prometheus.io/docs/prometheus/latest/command-line/promtool/ | promtool check subcommands | 2026-12 |
| https://cloudflare.github.io/pint/checks/ | 36 pint checks | 2026-12 |
| https://github.com/cloudflare/pint | pint repo | 2026-12 |
| https://github.com/open-telemetry/opentelemetry-collector/blob/main/processor/README.md | processor order | 2026-12 |
| https://github.com/open-telemetry/opentelemetry-collector/blob/main/processor/memorylimiterprocessor/README.md | memory limiter | 2026-12 |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/redactionprocessor/README.md | redaction | 2026-12 |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/tailsamplingprocessor/README.md | tail sampling | 2026-12 |
| https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor | contrib processors | 2026-12 |
| https://sre.google/sre-book/monitoring-distributed-systems/ | Google SRE monitoring | 2016 book, current page |
| https://docs.sentry.io/security-legal-pii/scrubbing/server-side-scrubbing/ | Sentry default scrubbing | 2026-12 |
| https://learn.microsoft.com/en-us/azure/well-architected/operational-excellence/observability | Azure WAF OE:07 | updated 2026-11-23 |
| https://cloudevents.io/ | CloudEvents v1.0.x, CNCF graduated 2024-01 | 2026-12 |
| https://donottrack.sh/ | DO_NOT_TRACK standard | 2026-12 |
| https://go.dev/doc/telemetry | Go telemetry | 2026-12 |
| https://learn.microsoft.com/en-us/dotnet/core/tools/telemetry | .NET CLI telemetry | updated 2026-10-02 |
| https://docs.brew.sh/Analytics | Homebrew analytics | 2026-12 |
| https://nextjs.org/telemetry | Next.js telemetry | 2026-12 |
| https://code.visualstudio.com/docs/configure/telemetry | VS Code telemetry | 2026-12 |
| https://wiki.mozilla.org/Data_Collection | Mozilla data categories | 2026-12 |
| https://www.linuxfoundation.org/legal/telemetry-data-policy | LF telemetry policy (2019 origin) | 2019, current page |
| https://gdpr-info.eu/recitals/no-30/ | GDPR recital 30 | 2016 text |
| https://docs.github.com/en/actions/reference/workflows-and-actions/variables | GitHub default vars | 2026-12 |
| https://docs.gitlab.com/ci/variables/predefined_variables/ | GitLab predefined vars | 2026-12 |
| https://buildkite.com/docs/pipelines/configure/environment-variables | Buildkite vars (partial) | 2026-12 |
| https://circleci.com/docs/reference/variables/ | CircleCI vars | 2026-12 |
| https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables | Azure Pipelines vars (partial) | 2026-12 |
| https://www.jenkins.io/doc/book/pipeline/jenkinsfile/#using-environment-variables | Jenkins vars | 2026-12 |
| https://wiki.debian.org/PrivacyIssues, https://discourse.nixos.org/t/should-commercial-actors-ship-telemetry-in-nixpkgs/60279 | search results only (snippets) | various |

CI identity comparison (from the pages above): GitHub `GITHUB_RUN_ID` (stable on re-run), `GITHUB_RUN_NUMBER`, `GITHUB_RUN_ATTEMPT`, `GITHUB_JOB`; GitLab `CI_PIPELINE_ID` (instance-wide), `CI_PIPELINE_IID` (project), `CI_JOB_ID`, `CI_JOB_RETRY_COUNT`; Buildkite `BUILDKITE_BUILD_ID` (UUID), `BUILDKITE_JOB_ID`, `BUILDKITE_RETRY_COUNT`, `BUILDKITE_PARALLEL_JOB`; CircleCI `CIRCLE_WORKFLOW_ID`, `CIRCLE_WORKFLOW_JOB_ID`, `CIRCLE_BUILD_NUM`, `CIRCLE_NODE_INDEX`; Azure `Build.BuildId`, `System.JobId`, `System.JobAttempt`, `System.StageAttempt`; Jenkins `BUILD_ID` (= `BUILD_NUMBER`), `BUILD_URL`, `JOB_NAME`, `NODE_NAME`.
